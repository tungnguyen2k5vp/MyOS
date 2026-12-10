"""HTTP education/productivity boundary check; all artifacts are retained."""
import http.client
import json
from pathlib import Path
import sys
import threading
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import Handler, Hub, ThreadingHTTPServer


def main():
    root = Path(__file__).resolve().parent / "artifacts" / ("api-education-" + uuid.uuid4().hex)
    workspace, data = root / "workspace", root / "data"
    workspace.mkdir(parents=True)
    data.mkdir()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.hub = Hub(workspace, data)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    cookie, csrf = "", ""

    def request(path, body=None, authenticated=True):
        connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=10)
        headers = {"Origin": f"http://127.0.0.1:{server.server_port}"}
        if authenticated:
            headers.update({"Cookie": cookie, "X-TungOS-CSRF": csrf})
        if body is not None:
            headers["Content-Type"] = "application/json"
        connection.request("POST" if body is not None else "GET", path, json.dumps(body) if body is not None else None, headers)
        response = connection.getresponse()
        result = response.status, json.loads(response.read()), response.getheader("Set-Cookie")
        connection.close()
        return result

    try:
        assert request("/api/education/items", authenticated=False)[0] == 403
        assert request("/api/education/exports", authenticated=False)[0] == 403
        status, session, cookie = request("/api/session", {"pairing_secret": server.hub.pair_secret}, False)
        assert status == 200
        csrf = session["csrf"]
        assert request("/api/education/catalog")[0] == 200
        assert request("/api/education/sources")[1] == []
        assert request("/api/education/exports")[1] == {"items": [], "total": 0, "limit": 20, "offset": 0}
        for query in ("limit=0", "limit=101", "offset=-1", "limit=x", "offset=" + "9" * 40):
            assert request("/api/education/exports?" + query)[0] == 400
        assert request("/api/education/items?limit=1&offset=0")[1] == []
        assert request("/api/education/items?limit=0")[0] == 400
        assert request("/api/education/sources", {"catalog_id": "unknown"})[0] == 400
        for path, body in [("/api/education/stage", {}), ("/api/education/export", {}), ("/api/education/import", {})]:
            assert request(path, body)[0] == 400, path
        assert request("/api/education/items/missing")[0] == 400
        for action in ["validate", "edit", "review"]:
            assert request("/api/education/items/missing/" + action, {})[0] == 400
        assert request("/api/education/items/missing/duplicates")[0] == 400
        status, item, _ = request("/api/productivity", {"kind": "note", "title": "Retained HTTP check", "content": "version one"})
        assert status == 200
        identity = item["id"]
        assert request("/api/productivity?q=retained&kind=note")[1][0]["id"] == identity
        assert request("/api/productivity/" + identity)[1]["version"] == 1
        update = {**item, "expected_version": 1, "content": "version two"}
        assert request("/api/productivity/" + identity, update)[1]["version"] == 2
        assert request("/api/productivity/" + identity, update)[0] == 400
        versions = request("/api/productivity/" + identity + "/versions")[1]
        assert [v["content"] for v in versions] == ["version two", "version one"]
        print("PASS education/productivity HTTP; retained artifacts:", root)
    finally:
        server.shutdown()
        thread.join()
        server.hub.close()
        server.server_close()


if __name__ == "__main__":
    main()
