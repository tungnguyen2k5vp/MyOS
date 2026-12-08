"""Final-sprint boundaries and browser flows on a fresh retained fixture."""
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
from unittest.mock import patch
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from server import Hub, Handler
from core import inspect_project
from developer_tools import transform
from search_control import search_filters
from productivity_transfer import FIELDS


def rejects(action):
    try:
        action()
    except (ValueError, KeyError):
        return
    raise AssertionError('Invalid input accepted')


def main():
    class AbortedStream:
        def __init__(self, fail_at): self.calls, self.fail_at = 0, fail_at
        def write(self, _value):
            self.calls += 1
            if self.calls == self.fail_at: raise ConnectionAbortedError('Synthetic cancelled browser read')
    for phase in (1, 2):
        handler = object.__new__(Handler)
        handler.request_version, handler.command, handler.wfile = 'HTTP/1.1', 'GET', AbortedStream(phase)
        handler.requestline = 'GET /health HTTP/1.1'
        handler.send(200, {'fixture': True})
    with patch('http.server.BaseHTTPRequestHandler.handle', side_effect=ConnectionAbortedError('Synthetic keepalive abort')):
        handler.handle()
        assert handler.close_connection is True
    artifact = ROOT / 'tests' / 'artifacts' / ('completion-' + uuid4().hex)
    if os.name == 'nt':
        from local_security import security
        unrelated = artifact / 'unrelated-user-folder'
        unrelated.mkdir(parents=True)
        sentinel = unrelated / 'README.md'
        sentinel.write_text('Retained user-directory boundary fixture', encoding='utf-8')
        before_acl = security(unrelated)
        rejects(lambda: Hub(ROOT.parent, unrelated))
        assert security(unrelated) == before_acl and sentinel.read_text(encoding='utf-8') == 'Retained user-directory boundary fixture'
        assert not (unrelated / 'core.sqlite3').exists()
    hub = Hub(ROOT.parent, artifact / 'data')
    project = inspect_project(ROOT, ROOT.parent)
    hub.registry.register([project, inspect_project(ROOT.parent / 'EnglishFlow', ROOT.parent)])
    with patch.object(hub.orchestrator, 'profile', return_value={'approval': 'VERIFIED', 'services': [{'id': 'backend', 'fingerprint': 'fixture-pin'}]}):
        saved = hub.save_startup(project['id'], {'service_id': 'backend'})
        assert saved['saved'] and not saved['started'] and hub.startup_selection(project['id'], {}) == 'backend'
        hub.registry.register([inspect_project(ROOT, ROOT.parent)])
        assert hub.startup_selection(project['id'], {}) == 'backend', 'Rescan lost the pinned startup preference'
        rejects(lambda: hub.save_startup(project['id'], {'service_id': 'arbitrary-shell'}))
    rejects(lambda: hub.startup_selection(project['id'], {}))
    assert not hub.runner.list_runs() and hub.registry.project(project['id'])['app_url'] == project['app_url']
    note = hub.registry.productivity_save({'kind': 'note', 'title': 'Fixture ghi chú', 'content': 'Synthetic fixture content', 'tags': ['fixture'], 'project_id': project['id']})
    prompt = hub.registry.productivity_save({'kind': 'prompt', 'title': 'Fixture prompt', 'content': 'Xin chào {{name}}'})
    todo = hub.registry.productivity_save({'kind': 'todo', 'title': 'Fixture task', 'content': 'Synthetic', 'tags': ['learning'], 'priority': 'high', 'due_date': '2026-12-09', 'status': 'in_progress', 'done': False})
    assert todo['priority'] == 'high'
    legacy_body = {key: todo[key] for key in FIELDS}
    todo = hub.registry.productivity_save({**legacy_body, 'title': 'Fixture task updated by older client', 'expected_version': todo['version']}, todo['id'])
    assert (todo['priority'], todo['due_date'], todo['status']) == ('high', '2026-12-09', 'in_progress')
    assert hub.registry.render_prompt(prompt['id'], {'name': 'Việt Nam'})['text'] == 'Xin chào Việt Nam'
    rejects(lambda: hub.registry.render_prompt(prompt['id'], {'unexpected': 'x'}))
    rejects(lambda: hub.registry.productivity_save({'kind': 'todo', 'title': 'x', 'priority': 'bad'}))
    rejects(lambda: hub.registry.productivity_save({'kind': 'todo', 'title': 'x', 'due_date': '2026-99-99'}))
    exported = hub.productivity_transfer.export('todo')
    assert exported['items'][0]['priority'] == 'high' and hub.productivity_transfer.preview(exported)['counts']['SKIP'] == 1
    local = lambda kind, identity: {'source': 'core', 'type': kind, 'entity_id': identity}
    link = hub.links.save({'from': local('todo', todo['id']), 'to': local('note', note['id'])})
    assert hub.links.check(link['id'])['to']['state'] == 'AVAILABLE'
    counts = hub.overview()['counts']
    assert counts['open_todos'] == 1 and counts['learning_todos'] == 1 and counts['entity_links'] == 1 and counts['connections'] == 0
    assert hub.links.save({'from': local('todo', todo['id']), 'to': local('note', note['id'])})['id'] == link['id']
    rejects(lambda: hub.links.save({'from': local('todo', todo['id']), 'to': local('note', 'missing')}))
    assert hub.links.resolve(local('note', 'missing'))['state'] == 'MISSING'
    rejects(lambda: hub.links.reference({'source': 'knowledge', 'type': 'document', 'entity_id': 'x', 'owner_id': 'forged'}))
    assert hub.search('fixture', {'entity_type': 'note', 'tag': 'fixture', 'project_id': project['id']})['items'][0]['id'] == note['id']
    assert not hub.search('fixture', {'tag': 'unknown'})['items']
    rejects(lambda: hub.search('fixture', {'unsupported': 'ignored'}))
    rejects(lambda: hub.search('fixture', {'after': '2026-99-99'}))
    assert search_filters({'after': '20261208'})['after'] == '2026-12-08'
    state, counter, maximum, guard = {}, 0, 0, threading.Lock()
    cancelled = hub.search_control.begin(state, 'global', 1)
    assert not cancelled.is_set()
    hub.search_control.begin(state, 'global', 2)
    assert cancelled.is_set() and hub.search_control.begin(state, 'global', 1).is_set()
    source = {'id': 'synthetic-source', 'application_type': 'knowledge', 'project_id': project['id'], 'granted_capabilities': ['knowledge.search'], 'state': 'CONNECTED'}
    def slow(*args, **kwargs):
        nonlocal counter, maximum
        with guard:
            counter += 1
            maximum = max(maximum, counter)
        try:
            time.sleep(.15)
            return {'state': 'CONNECTED', 'data': {'items': []}, 'error': None}
        finally:
            with guard:
                counter -= 1
    with patch.object(hub.integrations, 'list', return_value=[source]), patch.object(hub.integrations, 'search', side_effect=slow):
        with ThreadPoolExecutor(max_workers=12) as pool:
            list(pool.map(lambda _: hub.federated_search('fixture'), range(30)))
    assert maximum <= 2 and counter == 0
    others = [{**source, 'id': 'other-source-' + str(index), 'project_id': 'other-project'} for index in range(2)]
    with patch.object(hub.integrations,'list',return_value=[*others,source]), patch.object(hub.integrations,'search',side_effect=slow) as search:
        filtered = hub.federated_search('fixture', {'project_id': project['id']})
        assert [result['integration_id'] for result in filtered['sources']] == [source['id']]
        unsupported = hub.federated_search('fixture', {'source': 'knowledge', 'tag': 'fixture'})
        assert unsupported['sources'] and all(result['state']=='FILTER_UNSUPPORTED' for result in unsupported['sources'])
        assert search.call_count == 1
    assert transform({'tool': 'json', 'text': '{"vi":"Việt"}'})['stored'] is False
    assert transform({'tool': 'csv-to-json', 'text': 'a,b\r\n"x,y","z"\r\n'})['result'] == [{'a': 'x,y', 'b': 'z'}]
    assert transform({'tool': 'base64-decode', 'text': 'Vmnhu4d0'})['result'] == 'Việt'
    assert transform({'tool': 'regex', 'text': 'abc123', 'pattern': r'\d+'})['result'][0]['match'] == '123'
    start = time.monotonic()
    rejects(lambda: transform({'tool': 'regex', 'text': 'a' * 2000 + '!', 'pattern': '(a+)+$'}))
    assert time.monotonic() - start < 3
    rejects(lambda: transform({'tool': 'base64-decode', 'text': '%%%'}))
    rejects(lambda: transform({'tool': 'url-parse', 'text': 'https://user:pass@example.com'}))
    rejects(lambda: transform({'tool': 'shell', 'text': 'whoami'}))
    source_record = hub.education.register_source({'catalog_id': 'hsk-original-sample'})
    hub.education.stage(source_record['id'])
    hub.registry.save_settings({'scheduler_settings': {'enabled': False}})
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.hub = hub
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    env = {**os.environ, 'TUNGOS_URL': f'http://127.0.0.1:{server.server_port}', 'TUNGOS_DATA_ROOT': str(artifact / 'data'), 'TUNGOS_COMPLETION_ARTIFACT': str(artifact)}
    try:
        subprocess.run(['node', str(ROOT / 'tests' / 'check_completion.cjs')], cwd=ROOT, env=env, check=True, timeout=180)
    finally:
        server.shutdown()
        thread.join(3)
        server.server_close()
        hub.close()
    report = {'status': 'PASS', 'fixture': True, 'mainRuntimeTouched': False, 'maxFederatedWorkers': maximum, 'regexTimeoutVerified': True, 'todoTransferBackwardCompatible': True, 'linksScoped': True, 'browser': 'browser.json'}
    (artifact / 'result.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report)); print('Retained:', artifact)


if __name__ == '__main__':
    main()
