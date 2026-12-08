"""Authenticated bounded local search; fixtures are new and retained."""
import hashlib
import http.client
import json
from pathlib import Path
import sys
import threading
from urllib.parse import quote
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import Handler, Hub, ThreadingHTTPServer


def main():
    root = Path(__file__).resolve().parent / 'artifacts' / ('search-' + uuid.uuid4().hex)
    workspace, data = root / 'workspace', root / 'data'
    workspace.mkdir(parents=True)
    data.mkdir()
    hub = Hub(workspace, data)
    hub.registry.save_project({'id': 'fixture-project', 'root': str(workspace), 'name': 'Học tiếng Việt', 'group': 'fixture', 'stack': ['Python']})
    note = hub.registry.productivity_save({'kind': 'note', 'title': 'Ghi chú tiếng Việt', 'content': 'Bài học tổng hợp', 'tags': ['tiếng Việt']})
    hub.registry.save_object('radar', {'id': 'fixture-repo', 'owner': 'fixture', 'repo': 'vietnamese', 'metadata': {'full_name': 'fixture/tiếng Việt', 'description': 'tiếng Việt token=private-fixture-token ' + hub.pair_secret}})
    with hub.runner._db() as db:
        db.execute("INSERT INTO runs(id,recipe_id,status,created_at,log) VALUES(?,?,?,?,?)", ('fixture-run', 'tiếng Việt check', 'succeeded', 'fixture', 'PRIVATE RUN LOG ' + hub.pair_secret))
    with hub.education._db() as db:
        db.execute('INSERT INTO edu_sources VALUES(?,?,?)', ('fixture-source', 'fixture', 'fixture'))
        db.execute('INSERT INTO edu_versions VALUES(?,?,?,?,?,?)', ('fixture-version', 'fixture-source', 'fixture-hash', json.dumps({'name': 'Nguồn tiếng Việt', 'language': 'vi', 'license': 'fixture only'}), '{}', 'fixture'))
    hub.education._read = lambda *_: (_ for _ in ()).throw(AssertionError('Search read source files'))
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.hub = hub
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    cookie, csrf = '', ''

    def request(query='', body=None, auth=True):
        connection = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=10)
        headers = {'Origin': f'http://127.0.0.1:{server.server_port}', 'Content-Type': 'application/json'}
        if auth:
            headers.update({'Cookie': cookie, 'X-TungOS-CSRF': csrf})
        path = '/api/session' if body and 'pairing_secret' in body else '/api/search?q=' + quote(query)
        connection.request('POST' if body is not None else 'GET', path, json.dumps(body) if body is not None else None, headers)
        response = connection.getresponse()
        result = response.status, json.loads(response.read()), response.getheader('Set-Cookie')
        connection.close()
        return result

    def hashes():
        return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in data.glob('*.sqlite3')}

    try:
        assert request('tiếng Việt', auth=False)[0] == 403
        status, session, cookie = request(body={'pairing_secret': hub.pair_secret}, auth=False)
        assert status == 200
        csrf = session['csrf']
        for invalid in ['', '   ', 'a' * 201]:
            assert request(invalid)[0] == 400
        before = hashes()
        status, result, _ = request('TIẾNG VIỆT')
        assert status == 200
        assert {item['kind'] for item in result['items']} == {'project', 'productivity', 'run', 'repository', 'education_source'}
        assert {item['page'] for item in result['items']} == {'projects', 'productivity', 'jobs', 'github', 'education'}
        assert not result['limited']
        assert 'app-owned documents/JD not queried' in result['scope']
        encoded = json.dumps(result)
        assert all(secret not in encoded for secret in [hub.pair_secret, csrf, 'private-fixture-token', 'PRIVATE RUN LOG'])
        assert hub.pair_secret not in json.dumps(request(hub.pair_secret)[1])
        assert all(len(item['snippet']) <= 200 and not any(key in item for key in ['url', 'href', 'path']) for item in result['items'])
        assert request('tiếng Việt', body={})[0] == 404
        assert before == hashes(), 'Search mutated a database'
        for index in range(55):
            hub.registry.productivity_save({'kind': 'note', 'title': 'bounded fixture ' + str(index), 'content': 'x' * 400})
        limited = request('bounded fixture')[1]
        assert len(limited['items']) == 50 and limited['limited']
        assert all(len(item['snippet']) <= 200 for item in limited['items'])
        assert request('no match synthetic query')[1]['items'] == []
        (root / 'result.json').write_text(json.dumps({'status': 'PASSED', 'fixture': True, 'kinds': sorted({item['kind'] for item in result['items']}), 'bounded': True, 'no_mutation': True, 'secret_exclusion': True}, indent=2), encoding='utf-8')
        print('PASS authenticated local search:', root)
    finally:
        server.shutdown()
        thread.join()
        hub.close()
        server.server_close()


if __name__ == '__main__':
    main()

