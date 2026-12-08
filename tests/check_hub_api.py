"""Run with python -X utf8 -B tests/check_hub_api.py; all fixtures retained."""
from contextlib import closing
from http.client import HTTPConnection
from http.cookies import SimpleCookie
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading
import time
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import discover, now
from server import Handler, Hub

base = Path(__file__).resolve().parent / "artifacts" / ("hub-api-" + uuid4().hex)
workspace = base / "workspace"
project = workspace / "sample"
project.mkdir(parents=True)
(project / "package.json").write_text('{"name":"retained-api-fixture"}', encoding="utf-8")
hub = Hub(workspace, base / "data")
identity = hub.registry.register(discover(workspace))[0]["id"]
hub.registry.save_object("notifications", {"id": "notice-test", "read": False, "severity": "error", "project_id": identity, "message": "Fixture only", "created_at": now()})
httpd = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
httpd.hub = hub
thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": .05}, daemon=True)
thread.start()
origin = f"http://127.0.0.1:{httpd.server_port}"
cookie = csrf = ""
requests = []


def request(path, body=None, status=200, auth=True):
    headers = {"Connection": "close"}
    if auth:
        headers["Cookie"] = cookie
    raw = None
    if body is not None:
        raw = json.dumps(body)
        headers.update({"Content-Type": "application/json", "Origin": origin, "X-TungOS-CSRF": csrf})
    with closing(HTTPConnection("127.0.0.1", httpd.server_port, timeout=8)) as connection:
        connection.request("POST" if raw is not None else "GET", path, raw, headers)
        response = connection.getresponse()
        content = response.read()
        result = json.loads(content)
        assert response.status == status, (path, response.status, result)
        assert hub.pair_secret.encode() not in content
        requests.append({"path": path, "status": response.status})
        return result, response.getheader("Set-Cookie")


try:
    request("/api/overview", status=403, auth=False)
    session, header = request("/api/session", {"pairing_secret": hub.pair_secret}, auth=False)
    cookie = "tungos_session=" + SimpleCookie(header)["tungos_session"].value
    csrf = session["csrf"]
    overview = request("/api/overview")[0]
    assert overview["counts"]["projects"] == 1
    assert overview["counts"]["unread_notifications"] == 1
    assert overview["counts"]["running_services"] == 0
    assert request("/api/health")[0]["database"]["status"] == "ready"
    assert len(request("/api/notifications")[0]) == 1  # Existing contract stays an array.
    assert request("/api/notifications/inbox?unread=true&severity=error")[0]["total"] == 1
    assert request("/api/notifications/inbox?unread=false")[0]["total"] == 1
    request("/api/notifications/inbox?unread=invalid", status=400)
    request("/api/notifications/notice-test/read", {"read": "yes"}, status=400)
    assert request("/api/notifications/notice-test/read", {"read": True})[0]["unread_count"] == 0
    request("/api/notifications/notice-test/read", {"read": False})
    assert request("/api/notifications/read-all", {})[0]["unread_count"] == 0
    request("/api/notifications/missing/read", {}, status=404)
    assert request("/api/services")[0] == []
    request(f"/api/projects/{identity}/services", {"recipe_id": "unreviewed"}, status=400)
    request(f"/api/projects/{identity}/extra/path", status=404)
    request(f"/api/projects/{identity}/diff", {"path": "../secret"}, status=400)
    request(f"/api/projects/{identity}/diff", {"path": ".env"}, status=400)
    schedule = request("/api/schedules", {"action": "dependency_check", "target_id": identity, "interval_seconds": 60})[0]
    assert schedule["enabled"] is False
    request(f"/api/schedules/{schedule['id']}/toggle", {"enabled": False})
    assert request("/api/schedule-runs")[0] == []
    workflow = request("/api/workflows", {"name": "Local fixture check", "steps": [{"action": "dependency_check", "target_id": identity}]})[0]
    started = time.monotonic()
    run = request(f"/api/workflows/{workflow['id']}/run", {})[0]
    assert time.monotonic() - started < 3, "Workflow HTTP must return before long steps finish"
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        runs = request("/api/workflow-runs")[0]
        final = next(item for item in runs if item["id"] == run["id"])
        if final["status"] not in {"queued", "running"}:
            break
        time.sleep(.02)
    assert final["status"] == "succeeded", final
    operation_runs = request("/api/schedule-runs")[0]
    steps = [item for item in operation_runs if item["action"] == "dependency_check"]
    owners = [item for item in operation_runs if item["action"] == "workflow"]
    assert len(steps) == 1 and steps[0]["status"] == "succeeded", operation_runs
    assert len(owners) == 1 and owners[0]["id"] == run["id"], operation_runs
    assert request("/api/disk/history")[0] == []
    assert request("/api/disk/overview")[0]["volumes"]
    assert request("/api/backups")[0] == []
    backup = request("/api/backup", {})[0]
    assert set(backup["integrity"]) == {"core.sqlite3", "tasks.sqlite3", "education.sqlite3"}
    assert len(request("/api/backups")[0]) == 1
    assert (project / "package.json").read_text(encoding="utf-8") == '{"name":"retained-api-fixture"}'
    (base / "result.json").write_text(json.dumps({"status": "PASSED", "requests": requests, "fixture_only": True, "source_preserved": True}, indent=2), encoding="utf-8")
    print("PASS: authenticated overview/health, notification state/filtering, async workflow, service scope, diff boundary, history, three-DB backup")
    print("Retained fixtures:", base)
finally:
    httpd.shutdown()
    thread.join(timeout=5)
    httpd.server_close()
    hub.close()
