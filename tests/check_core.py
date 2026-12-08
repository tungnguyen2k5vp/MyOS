"""python -B tests/check_core.py — local HTTP integration, retained unique fixtures."""
from contextlib import closing
import hashlib
from http.client import HTTPConnection
from http.cookies import SimpleCookie
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import sqlite3
import sys
import threading
import time
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Registry, confine, discover
from server import Handler, Hub

base = Path(__file__).parent / "artifacts" / ("core-" + str(uuid4()))
workspace, data = base / "workspace", base / "data"
sources = []
for name in ["Dự án có dấu cách", "fixture-two"]:
    project = workspace / name
    project.mkdir(parents=True)
    source = project / "package.json"
    source.write_text(json.dumps({"name": "fixture", "scripts": {"danger": "never execute"}}), encoding="utf-8")
    sources.append(source)
before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}
hub = Hub(workspace, data)
assert hub.operations.thread is None, "Fixture must not start scheduler/network jobs"
server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
server.daemon_threads = True
server.hub = hub
thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .05}, daemon=True)
thread.start()
origin = f"http://127.0.0.1:{server.server_port}"
cookie, csrf = "", ""
observed = []


def request(path, method="GET", body=None, *, expected=200, auth=True, anti=True, host=None, origin_header=None):
    headers = {"Host": host or f"127.0.0.1:{server.server_port}", "Connection": "close"}
    if auth and cookie:
        headers["Cookie"] = cookie
    if method == "POST" or origin_header:
        headers["Origin"] = origin if origin_header is None else origin_header
    if method == "POST" and anti:
        headers["X-TungOS-CSRF"] = csrf
    raw = json.dumps(body if body is not None else {}).encode() if method == "POST" else None
    if raw is not None:
        headers["Content-Type"] = "application/json"
    with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=10)) as connection:
        connection.request(method, path, raw, headers)
        response = connection.getresponse()
        content = response.read()
        result = json.loads(content)
        assert response.status == expected, f"{method} {path}: HTTP {response.status}, expected {expected}"
        assert hub.pair_secret.encode() not in content, "Pairing secret leaked into HTTP response"
        observed.append({"method": method, "path": path, "status": response.status})
        return result, response.getheader("Set-Cookie")


try:
    request("/api/projects", expected=403, auth=False)
    request("/health", expected=403, host="evil.example")
    request("/api/session", "POST", {"pairing_secret": hub.pair_secret}, expected=403, origin_header="https://evil.example")
    result, set_cookie = request("/api/session", "POST", {"pairing_secret": hub.pair_secret}, auth=False)
    parsed = SimpleCookie(set_cookie)
    morsel = parsed["tungos_session"]
    assert morsel["httponly"] and morsel["samesite"] == "Strict" and morsel["path"] == "/"
    cookie, csrf = "tungos_session=" + morsel.value, result["csrf"]
    assert request("/api/session")[0] == {"csrf": csrf}, "CSRF must be exact for this session"
    request("/api/projects", expected=403, origin_header="https://evil.example")
    request("/api/discovery", "POST", expected=403, anti=False)
    original_csrf = csrf
    csrf += "wrong"
    request("/api/discovery", "POST", expected=403)
    csrf = original_csrf

    def scan_register():
        request("/api/discovery", "POST", {"root": "outside; shell", "command": "never execute"})
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            scan = request("/api/discovery")[0]
            if scan["status"] != "running":
                break
            time.sleep(.02)
        assert scan["status"] == "succeeded", "Discovery did not complete successfully"
        assert {p["root"] for p in scan["projects"]} == {str(p.parent.resolve()) for p in sources}
        return request("/api/discovery/register", "POST", {"preview_id": scan["id"]})[0]

    projects = scan_register()
    ids = {p["root"]: p["id"] for p in projects}
    assert len(ids) == 2 and all(p["health"]["status"] == "not_configured" for p in projects)
    identity = projects[0]["id"]
    route = "/api/projects/" + identity
    for url in ["https://evil.example", "http://127.0.0.1:15173\\evil", "http://127.0.0.1:15173\r\nInjected:1", "file:///C:/private"]:
        request(route + "/configure", "POST", {"app_url": url}, expected=400)
    sentinel = base / "shell-was-executed"
    request("/api/run", "POST", {"command": "shell", "path": str(sentinel)}, expected=404)
    request(route + "/run", "POST", {"recipe_id": "shell", "command": "shell"}, expected=400)
    assert request("/api/runs")[0] == [], "Unreviewed input created a task"
    saved = request(route + "/configure", "POST", {"app_url": origin + "/health", "root": "C:/outside; injection", "command": "never execute"})[0]
    assert saved["root"] == projects[0]["root"] and not sentinel.exists()
    healthy = request(route + "/health", "POST")[0]["health"]
    assert healthy["status"] == "ready" and healthy["http_status"] == 200
    assert "DB/worker" in healthy["scope"] and healthy["observed_at"], "HTTP liveness must not claim DB/worker readiness"
    request("/api/settings", "POST", {"timezone": "UTC", "workspace_roots": ["C:/outside"], "data_root": "C:/outside"})
    settings = request("/api/settings")[0]
    assert settings["workspace_roots"] == [str(workspace.resolve())] and settings["data_root"] == str(data.resolve())
    assert {p["root"]: p["id"] for p in scan_register()} == ids, "Repeated registration changed identity or duplicated projects"
    reopened = Registry(data, workspace)
    assert reopened.settings()["timezone"] == "UTC" and len(reopened.projects()) == 2
    assert reopened.project(identity)["app_url"] == origin + "/health"
    missing = dict(projects[0], id=str(uuid4()), root=str(workspace / "never-created-history"))
    reopened.save_project(missing)
    reopened.register(discover(workspace))
    assert reopened.project(missing["id"])["root_status"] == "missing", "Missing roots must retain history"
    try:
        confine(workspace / "..", [workspace])
    except ValueError:
        pass
    else:
        raise AssertionError("Path traversal escaped workspace")
    education_source = workspace / "EnglishFlow/public/content/ielts-tests.json"
    education_source.parent.mkdir(parents=True)
    education_source.write_text(json.dumps({"tests": [{"license": "CC BY 4.0", "sections": [{"questions": []}]}]}), encoding="utf-8")
    education_rights = workspace / "EnglishFlow/docs/data-sources-and-licenses.md"
    education_rights.parent.mkdir(parents=True)
    education_rights.write_text("Isolated technical fixture; no real learning content.", encoding="utf-8")
    registered_source = hub.education.register_source({"catalog_id": "englishflow-ielts"})
    from education_store import Education
    assert Education(data, workspace).source(registered_source["id"])["version_id"] == registered_source["version_id"]
    backup = request("/api/backup", "POST")[0]
    assert backup["integrity"] == {"core.sqlite3": "ok", "tasks.sqlite3": "ok", "education.sqlite3": "ok"}
    backup_root = Path(backup["path"])
    assert not (backup_root / "pairing-secret.txt").exists()
    for artifact in backup_root.iterdir():
        content = artifact.read_bytes()
        assert all(secret.encode() not in content for secret in [hub.pair_secret, morsel.value, csrf]), "Secret entered backup"
    with closing(sqlite3.connect(backup_root / "core.sqlite3")) as db:
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert db.execute("SELECT count(*) FROM projects").fetchone()[0] == 3
    with closing(sqlite3.connect(backup_root / "education.sqlite3")) as db:
        assert db.execute("SELECT COUNT(*) FROM edu_sources").fetchone()[0] == 1
        assert db.execute("SELECT id FROM edu_versions").fetchone()[0] == registered_source["version_id"]
    assert before == {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in sources}, "Source fixture changed"
    assert hub.pair_secret not in json.dumps(settings), "Pairing secret leaked into settings"
    (base / "result.json").write_text(json.dumps({"status": "PASSED", "fixture": True, "requests": observed, "projects": len(ids), "retained_missing_history": True, "source_hashes_unchanged": before, "backup_integrity": backup["integrity"], "scope": "Isolated fixture only; no existing app DB or external service"}, indent=2), encoding="utf-8")
    print("PASS: HTTP auth/Host/Origin/CSRF, bounded recipe/path contracts, discovery IDs, persistence/missing history, loopback health scope, SQLite backup integrity, secret exclusion, source hashes unchanged")
    print("Retained fixtures:", base)
finally:
    server.shutdown()
    thread.join(timeout=5)
    server.server_close()
    hub.close()
