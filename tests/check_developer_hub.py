"""Independent F7/F8 authenticated Hub boundaries plus rendered flows; fixtures retained."""
from contextlib import closing
from http.client import HTTPConnection
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import discover, now
from server import Handler, Hub

base = ROOT / "tests" / "artifacts" / ("developer-hub-" + uuid4().hex)
project = base / "workspace" / "sample"
project.mkdir(parents=True)
(project / "package.json").write_text('{"name":"SYNTHETIC sample"}', encoding="utf-8")
(project / "README.md").write_text('# SYNTHETIC developer fixture\napi_key = "SYNTHETIC_API_SECRET_MUST_NOT_EXPORT"\n', encoding="utf-8")
(project / "AGENTS.md").write_text("Keep source and user data. Do not execute unreviewed commands.", encoding="utf-8")
(project / ".env").write_text("PASSWORD=SYNTHETIC_ENV_MUST_NOT_EXPORT", encoding="utf-8")
(project / "openapi.json").write_text(json.dumps({"openapi": "3.1.0", "info": {"title": "SYNTHETIC docs"}, "paths": {"/api/health": {"get": {"summary": "Health <img src=x onerror=alert(1)>"}}, "/dangerous-get": {"get": {}}, "/api/items": {"post": {}}}, "components": {"schemas": {"Item": {"type": "object", "properties": {"id": {"type": "string"}}}}}}), encoding="utf-8")
fixture_calls = []
class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        fixture_calls.append(self.path)
        self.send_response(200 if self.path == "/api/health" else 404)
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"OK")
    def log_message(self, *_):
        pass
fixture = ThreadingHTTPServer(("127.0.0.1", 0), Fixture)
hub = Hub(base / "workspace", base / "data")
identity = hub.registry.register(discover(base / "workspace"))[0]["id"]
hub.registry.configure_project(identity, {"app_url": f"http://127.0.0.1:{fixture.server_port}"})
item = hub.registry.project(identity)
item["remote"] = "https://github.com/example/sample"
hub.registry.save_project(item)
repo = hub.operations.radar_add("https://github.com/example/sample")
repo.update(metadata={"full_name": "example/sample", "stargazers_count": 12, "forks_count": 2, "language": "Python", "license": {"spdx_id": "MIT"}}, checked_at=now(), status="ready")
hub.registry.save_object("radar", repo)
hub.operations._github_request = lambda *args: (_ for _ in ()).throw(AssertionError("No remote request allowed"))
def github_refresh(repo):
    assert repo["repo"] == "another-fixture-repository-with-a-long-unbroken-name"
    return 429, {"retry-after": "120"}, b"{}"
hub.operations._github = github_refresh
server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
server.hub = hub
for service in (server, fixture):
    threading.Thread(target=service.serve_forever, daemon=True).start()
origin = f"http://127.0.0.1:{server.server_port}"
cookie = csrf = ""
checks = []
def request(path, body=None, expected=200, auth=True, override=None):
    headers = {"Connection": "close"}
    if auth:
        headers["Cookie"] = cookie
    raw = json.dumps(body) if body is not None else None
    if raw is not None:
        headers.update({"Content-Type": "application/json", "Origin": origin, "X-TungOS-CSRF": csrf})
    headers.update(override or {})
    with closing(HTTPConnection("127.0.0.1", server.server_port, timeout=10)) as connection:
        connection.request("POST" if raw is not None else "GET", path, raw, headers)
        response = connection.getresponse()
        content = response.read()
        value = json.loads(content)
        assert response.status == expected, (path, response.status, value)
        assert hub.pair_secret.encode() not in content
        assert b"SYNTHETIC_API_SECRET_MUST_NOT_EXPORT" not in content and b"SYNTHETIC_ENV_MUST_NOT_EXPORT" not in content
        checks.append({"path": path, "status": response.status})
        return value, response.getheader("Set-Cookie")
try:
    api = f"/api/projects/{identity}"
    request(api + "/quality", expected=403, auth=False)
    session, header = request("/api/session", {"pairing_secret": hub.pair_secret}, auth=False)
    cookie = "tungos_session=" + SimpleCookie(header)["tungos_session"].value
    csrf = session["csrf"]
    for path in [api + "/quality", api + "/api-documents", "/api/research/repositories", "/api/developer/ports"]:
        request(path, expected=403, override={"Host": "evil.invalid"})
        request(path, expected=403, override={"Origin": "https://evil.invalid"})
        request(path, expected=403, override={"Sec-Fetch-Site": "cross-site"})
    body = {"files": ["README.md"], "purpose": "testing"}
    request(api + "/context-preview", body, expected=403, override={"X-TungOS-CSRF": "wrong"})
    request(api + "/context-preview", body, expected=403, override={"Origin": "https://evil.invalid"})
    request(api + "/context-preview", {"files": ["../outside.md"]}, expected=400)
    request(api + "/context-preview", {"files": [".env"]}, expected=400)
    preview = request(api + "/context-preview", body)[0]
    exported = request(api + "/context-export", {**body, "manifest": preview["files"]})[0]
    assert "AGENTS.md" in exported["markdown"] and "[REDACTED" in exported["markdown"]
    request(api + "/context-export", body, expected=400)
    assert all(row["status"] == "NOT_RUN" for row in request(api + "/quality")[0]["checks"])
    request(api + "/api-documents", {"path": "../openapi.json"}, expected=400)
    document = request(api + "/api-documents", {"path": "openapi.json"})[0]
    docpath = api + "/api-documents/" + document["id"]
    request(docpath, expected=403, auth=False)
    assert request(docpath)[0]["sha256"] == document["sha256"]
    request(docpath + "/probe", {"path": "/dangerous-get"}, expected=400)
    request(docpath + "/probe", {"path": "/api/items"}, expected=400)
    assert request(docpath + "/probe", {"path": "/api/health"})[0]["http_status"] == 200
    researchpath = "/api/research/repositories/" + repo["id"]
    annotation = {"revision": 0, "tags": ["SYNTHETIC"], "collections": ["Fixture"], "notes": "SYNTHETIC saved note", "recommendation": "needs_review"}
    request(researchpath, annotation, expected=403, override={"X-TungOS-CSRF": "wrong"})
    assert request(researchpath, annotation)[0]["revision"] == 1
    request(researchpath, annotation, expected=409)
    request("/api/research/compare", {"ids": [repo["id"]]})
    request("/api/research/compare", {"ids": []}, expected=400)
    assert "SYNTHETIC saved note" in request("/api/research/export", {"ids": [repo["id"]]})[0]["markdown"]
    env = {**os.environ, "TUNGOS_URL": origin, "TUNGOS_DATA_ROOT": str(base / "data"), "TUNGOS_FLOW_ARTIFACT": str(base), "TUNGOS_PROJECT_ID": identity, "TUNGOS_REPO_ID": repo["id"]}
    subprocess.run(["node", str(ROOT / "tests" / "check_developer_hub.cjs")], cwd=ROOT, env=env, check=True)
    assert all(path == "/api/health" for path in fixture_calls)
    (base / "api-result.json").write_text(json.dumps({"status": "PASS", "checks": checks, "fixture_calls": fixture_calls, "main_runtime_untouched": True}, indent=2), encoding="utf-8")
    print("PASS independent developer Hub/API/UI:", base)
finally:
    for service in (server, fixture):
        service.shutdown()
        service.server_close()
    hub.close()
