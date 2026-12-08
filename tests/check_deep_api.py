"""Core integration/orchestrator boundaries; retained isolated fixture, no app launch."""
from contextlib import closing
from http.client import HTTPConnection
from http.cookies import SimpleCookie
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import inspect_project
from server import Hub, Handler
from productivity_transfer import ProductivityTransfer
from core import Registry

base = Path(__file__).resolve().parent / "artifacts" / ("deep-api-" + uuid4().hex)
workspace = base / "workspace"
project = workspace / "AI Knowledge Assistant"
project.mkdir(parents=True)
(project / "package.json").write_text("{}", encoding="utf-8")
hub = Hub(workspace, base / "data")
identity = hub.registry.register([inspect_project(project, workspace)])[0]["id"]
httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
httpd.hub = hub
thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": .05}, daemon=True)
thread.start()
origin = f"http://127.0.0.1:{httpd.server_port}"
cookie = csrf = ""


def request(path, body=None, expected=200, auth=True, anti=True):
    headers = {"Connection": "close"}
    if auth:
        headers["Cookie"] = cookie
    if body is not None:
        headers.update({"Content-Type": "application/json", "Origin": origin})
        if anti:
            headers["X-TungOS-CSRF"] = csrf
    with closing(HTTPConnection("127.0.0.1", httpd.server_port, timeout=5)) as connection:
        connection.request("GET" if body is None else "POST", path, None if body is None else json.dumps(body), headers)
        response = connection.getresponse()
        raw = response.read()
        value = json.loads(raw)
        assert response.status == expected, (path, response.status, value)
        assert hub.pair_secret.encode() not in raw
        return value, response.getheader("Set-Cookie")


try:
    for path in ("/api/apps", "/api/integrations"):
        request(path, expected=403, auth=False)
    session, header = request("/api/session", {"pairing_secret": hub.pair_secret}, auth=False)
    csrf = session["csrf"]
    cookie = "tungos_session=" + SimpleCookie(header)["tungos_session"].value
    assert request("/api/integrations")[0] == []
    profile = request("/api/apps")[0]["profiles"][0]
    assert profile["approval"] == "NEEDS_REVIEW" and profile["services"] == []
    request(f"/api/apps/{identity}/start", {}, expected=403, anti=False)
    request(f"/api/apps/{identity}/start", {"command": "arbitrary shell"}, expected=400)
    request("/api/integrations", {"project_id": identity, "base_url": "https://example.com", "token": "x" * 40}, expected=400)
    request("/api/integrations", {"project_id": identity, "base_url": "http://127.0.0.1:15186", "token": "x\r\ny"}, expected=400)
    assert request("/api/integrations")[0] == []
    assert request("/api/search?q=Knowledge&connected=true")[0]["sources"] == []
    preview = request("/api/schedules/preview", {"action": "health", "target_id": identity, "type": "weekly", "at": "09:00", "weekday": 0})[0]
    assert preview["next_run_at"] and request("/api/schedules")[0] == []
    request("/api/schedules/preview", {"action": "health", "target_id": identity, "type": "cron"}, expected=400)
    assert request("/api/education/queue?limit=30")[0]["total"] == 0
    request("/api/education/queue?limit=10000", expected=400)
    request("/api/education/queue?errors=not-bool", expected=400)
    request("/api/education/exports/../../secret", expected=404)
    request("/api/education/exports/invalid", expected=400)
    source = Registry(base / "transfer-source", workspace)
    note = source.productivity_save({"kind": "note", "title": "Isolated transfer fixture", "content": "Synthetic content only"})
    pack = ProductivityTransfer(source).export()
    preview = request("/api/productivity/import-preview", {"pack": pack})[0]
    assert preview["counts"]["CREATE"] == 1 and request("/api/productivity")[0] == []
    request("/api/productivity/import", {"pack": pack, "expected_preview_hash": preview["preview_hash"]}, expected=403, anti=False)
    receipt = request("/api/productivity/import", {"pack": pack, "expected_preview_hash": preview["preview_hash"]})[0]
    imported = request("/api/productivity")[0]
    assert len(imported) == 1 and imported[0]["id"] != note["id"]
    replay = request("/api/productivity/import-preview", {"pack": pack})[0]
    assert replay["counts"]["SKIP"] == 1
    assert request("/api/productivity/import", {"pack": pack, "expected_preview_hash": replay["preview_hash"]})[0]["id"] == receipt["id"]
    assert request("/api/productivity/export")[0]["items"][0]["title"] == note["title"]
    assert note["content"] in request("/api/productivity/export-markdown?kind=note")[0]["text"]
    artifact_folder = workspace / "TungOS/tests/artifacts"
    artifact_folder.mkdir(parents=True)
    sentinel = artifact_folder / "retained.txt"
    sentinel.write_bytes(b"Retained artifact metadata fixture")
    measured = request("/api/storage/artifacts")[0]
    assert measured["groups"][0]["logical_bytes"] == sentinel.stat().st_size
    assert measured["groups"][0]["deletion_allowed"] is False
    assert measured["groups"][0]["estimated_reclaimable_bytes"] is None
    assert sentinel.read_bytes() == b"Retained artifact metadata fixture"
    assert request("/api/runs")[0] == []
    (base / "result.json").write_text(json.dumps({"status": "PASSED", "auth_csrf": True, "unreviewed_app_blocked": True, "ssrf_and_header_input_blocked": True, "zero_runs_and_grants": True}, indent=2), encoding="utf-8")
    print("PASS deep API auth/CSRF, unreviewed launch blocked, input boundaries, no grants/runs:", base)
finally:
    httpd.shutdown()
    thread.join(timeout=5)
    httpd.server_close()
    hub.close()
