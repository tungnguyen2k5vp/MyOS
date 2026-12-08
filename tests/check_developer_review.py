"""One retained, offline check for context boundaries, observed quality and OpenAPI policy."""
import json
import os
import subprocess
from pathlib import Path
import sys
from types import SimpleNamespace
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Registry, discover
from developer_review import DeveloperReview, selected_read
import developer_review

base = Path(__file__).parent / "artifacts" / ("developer-review-" + uuid4().hex)
root = base / "workspace" / "sample"
root.mkdir(parents=True)
(root / "package.json").write_text('{"name":"sample","scripts":{"test":"do-not-execute"}}', encoding="utf-8")
(root / "README.md").write_text("# Synthetic sample\nReview locally.\n", encoding="utf-8")
(root / "AGENTS.md").write_text("Preserve data. No automatic scripts.\n", encoding="utf-8")
(root / "test.py").write_text('api_key = "sk-abcdefghijklmnopqrstuv"\nprint("safe")\n', encoding="utf-8")
(root / ".env").write_text("PASSWORD=NEVER_EXPORT_ENV", encoding="utf-8")
(root / "history.json").write_text('{"private":"NEVER_EXPORT_CHAT"}', encoding="utf-8")
(root / "binary.txt").write_bytes(b"hello\x00private")
(root / "large.md").write_bytes(b"x" * 131073)
registry = Registry(base / "data", base / "workspace")
registry.register(discover(base / "workspace"))
project = registry.projects()[0]
runner = SimpleNamespace(list_runs=lambda: [], recipes=lambda path: [{"id": "manifest.check", "kind": "task"}])
review = DeveloperReview(registry, runner)
body = {"files": ["README.md", "test.py"], "purpose": "testing", "acceptance": "SYNTHETIC local checks"}
preview = review.context_preview(project["id"], body)
assert [f["path"] for f in preview["files"]] == ["README.md", "test.py", "AGENTS.md"]
assert next(f for f in preview["files"] if f["path"] == "test.py")["redacted"]
pack = review.context_export(project["id"], {**body, "manifest": preview["files"]})
assert "NEVER_EXPORT_ENV" not in pack["markdown"] and "sk-abcdefghijklmnopqrstuv" not in pack["markdown"]
assert "print" in pack["markdown"] and "Preserve data" in pack["markdown"]
(root / "README.md").write_text("Changed after preview", encoding="utf-8")
def denied(action):
    try:
        action()
    except (ValueError, OSError, KeyError):
        return
    raise AssertionError("Unsafe input accepted")
denied(lambda: review.context_export(project["id"], {**body, "manifest": preview["files"]}))
for value in [".env", "history.json", "../outside.md", "/outside.md", "README.md:stream", "binary.txt", "large.md", "a\\b.md"]:
    denied(lambda value=value: selected_read(root.resolve(), value))
for files in [[{}], [], ["README.md", "README.md"]]:
    denied(lambda files=files: review.context_preview(project["id"], {"files": files}))
outside = base / "outside.md"
outside.write_text("NEVER_EXPORT_LINK", encoding="utf-8")
os.link(outside, root / "hardlink.md")
denied(lambda: selected_read(root.resolve(), "hardlink.md"))
symlink_checked = False
try:
    os.symlink(outside.resolve(), root / "symlink.md")
    denied(lambda: selected_read(root.resolve(), "symlink.md"))
    symlink_checked = True
except OSError:
    pass
junction_checked = False
if os.name == "nt":
    outside_dir = base / "outside-directory"
    outside_dir.mkdir()
    (outside_dir / "README.md").write_text("NEVER_EXPORT_JUNCTION", encoding="utf-8")
    made = subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str((root / "junction").resolve()), str(outside_dir.resolve())], capture_output=True, text=True, creationflags=0x08000000)
    (base / "junction-check.txt").write_text(made.stdout + made.stderr, encoding="utf-8")
    assert made.returncode == 0, "Cannot create retained junction fixture"
    denied(lambda: selected_read(root.resolve(), "junction/README.md"))
    junction_checked = True
quality = review.quality(project["id"])
assert all(r["status"] == "NOT_RUN" for r in quality["checks"])
runner.list_runs = lambda: [{"project_root": None}, {}, {"project_root": "\x00bad"}]
assert all(r["status"] == "NOT_RUN" for r in review.quality(project["id"])["checks"])
runner.list_runs = lambda: [{"id": "observed-run", "project_root": project["root"], "recipe_id": "web.test", "status": "failed", "created_at": "2026-12-08", "exit_code": 1}]
assert next(r for r in review.quality(project["id"])["checks"] if r["kind"] == "test")["status"] == "failed"
schema = {"openapi": "3.1.0", "security": [{"cookie": []}], "paths": {"/api/health": {"get": {"summary": "Readiness", "security": []}}, "/delete-everything": {"get": {}}, "/api/items": {"post": {}}}, "components": {"schemas": {"Item": {"type": "object", "properties": {"id": {"type": "string"}}}}}}
(root / "openapi.json").write_text(json.dumps(schema), encoding="utf-8")
document = review.openapi_register(project["id"], {"path": "openapi.json"})
assert review.openapi_document(project["id"], document["id"])["text"] == json.dumps(schema)
assert len(document["endpoints"]) == 3 and document["schemas"][0]["properties"][0]["name"] == "id"
assert document["endpoints"][0]["authentication"] == "anonymous"
assert not document["endpoints"][1]["safe_probe"]
project["app_url"] = "http://127.0.0.1:18181"
registry.save_project(project)
calls = []
class Connection:
    def __init__(self, *args, **kwargs):
        pass
    def request(self, method, path, headers):
        calls.append((method, path, headers))
    def getresponse(self):
        return SimpleNamespace(status=302, read=lambda size: b"sensitive response deliberately discarded")
    def close(self):
        pass
developer_review.http.client.HTTPConnection = Connection
assert review.openapi_probe(project["id"], document["id"], {"path": "/api/health"})["http_status"] == 302
assert len(calls) == 1 and calls[0][0] == "GET" and "Authorization" not in calls[0][2]
denied(lambda: review.openapi_probe(project["id"], document["id"], {"path": "/delete-everything"}))
denied(lambda: review.openapi_probe(project["id"], document["id"], {"path": "/api/health?token=secret"}))
(root / "openapi.json").write_text(json.dumps({**schema, "info": {"title": "changed"}}), encoding="utf-8")
denied(lambda: review.openapi_probe(project["id"], document["id"], {"path": "/api/health"}))
assert len(DeveloperReview(registry, runner).openapi_list(project["id"])) == 1
denied(lambda: review.openapi_document(project["id"], document["id"]))
with registry.db() as db:
    for index in range(99):
        db.execute("INSERT INTO api_documents VALUES(?,?,?)", ("fixture-" + str(index), project["id"], json.dumps(document)))
denied(lambda: review.openapi_register(project["id"], {"path": "openapi.json"}))
from contextlib import nullcontext
port_calls = []
developer_review.socket.create_connection = lambda target, timeout: (port_calls.append(target) or nullcontext())
ports = review.ports()
assert len(ports["items"]) == 1 and port_calls == [("127.0.0.1", 18181)]
(base / "result.json").write_text(json.dumps({"status": "PASS", "hardlink": "denied", "symlink_test": symlink_checked, "junction_test": junction_checked, "no_network": True, "no_repository_execution": True}, indent=2), encoding="utf-8")
print("PASS developer review:", base)
