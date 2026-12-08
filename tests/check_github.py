"""Offline official-API contracts; all fixture artifacts retained."""
import base64
import json
from pathlib import Path
import sys
import threading
import time
from uuid import uuid4
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Registry, discover
from operations import Operations
base = Path(__file__).parent / 'artifacts' / ('github-' + str(uuid4()))
project = base / 'workspace' / 'fixture'
project.mkdir(parents=True)
(project / 'package.json').write_text('{}', encoding='utf-8')
r = Registry(base / 'data', base / 'workspace')
r.register(discover(base / 'workspace'))
p = r.projects()[0]
p['remote'] = 'https://github.com/example/repo.git'
r.save_project(p)
o = Operations(r)
repo = o.radar_add('https://github.com/example/repo')
calls = []
def request(path, etag=None):
    calls.append((path, etag))
    if etag:
        return 304, {}, b''
    value = {'id': 1, 'full_name': 'example/repo', 'html_url': repo['url'], 'description': 'Fixture', 'language': 'Python', 'stargazers_count': 10, 'forks_count': 2, 'license': {'spdx_id': 'MIT'}, 'archived': False}
    if path.startswith('/search/'):
        value = {'items': [value], 'total_count': 1, 'incomplete_results': False}
    elif path.endswith('/readme'):
        value = {'encoding': 'base64', 'path': 'README.md', 'content': base64.b64encode(('abc' * 30000).encode()).decode()}
    elif path.endswith('/contents'):
        value = [{'name': name, 'path': name, 'type': 'file', 'size': 1} for name in ['package.json', 'SECURITY.md', 'LICENSE']]
    return 200, {'etag': '"fixture"', 'x-ratelimit-remaining': '58'}, json.dumps(value).encode()
o._github_request = request
result = o.github_search({'q': 'fixture', 'language': 'Python', 'archived': 'false', 'sort': 'updated'})
assert result['items'][0]['stars'] == 10 and 'archived%3Afalse' in calls[0][0]
assert o.github_search({'q': 'fixture', 'language': 'Python', 'archived': 'false', 'sort': 'updated'})['cache']['cached'] and len(calls) == 1
cache = o._list('github_cache')[0]; cache['next_refresh_at'] = ''; o._save('github_cache', cache)
assert o.github_search({'q': 'fixture', 'language': 'Python', 'archived': 'false', 'sort': 'updated'})['cache']['cached'] and calls[-1][1] == '"fixture"'
a = o.github_analyze(repo['id'])
assert a['readme']['truncated'] and len(a['readme']['text'].encode()) == 65536
assert a['workspace_matches'][0]['project_id'] == p['id'] and a['security']['policy_present']
assert a['dependency_evidence'][0]['source'] == 'package.json'
for invalid in ({}, {'q': 'x', 'sort': 'evil'}, {'q': 'x', 'language': 'Python topic:injected'}, {'q': []}):
    try:
        o.github_search(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError(invalid)
o._github_request = lambda path, etag=None: (429, {'retry-after': '180'}, b'{}')
assert o.github_search({'q': 'limited'})['status'] == 'rate_limited'
o._github_request = lambda *args: (_ for _ in ()).throw(AssertionError('quota bypass'))
assert o.github_search({'q': 'another-query'})['status'] == 'rate_limited'
s = o.schedule_add({'action': 'health', 'target_id': p['id'], 'interval_seconds': 60, 'enabled': True})
s['next_run_at'] = '2000-01-01T00:00:00+00:00'; r.save_object('schedules', s)
r.save_settings({'scheduler_settings': {'enabled': False}}); o._tick()
assert not o.schedule_runs(s['id']) and o.schedules()[0]['next_run_at'] == s['next_run_at']
r.save_settings({'scheduler_settings': {'enabled': True}}); o._tick(); o._tick()
assert len(o.schedule_runs(s['id'])) == 1
w = o.workflow_save({'name': 'Background', 'steps': [{'action': 'health', 'target_id': p['id']}]})
gate = threading.Event(); real = o._execute
def delayed(*args, **kwargs):
    gate.wait(3)
    return real(*args, **kwargs)
o._execute = delayed
run = o.workflow_run(w['id'], background=True)
assert run['status'] == 'running' and not run['steps'] and o.workflow_runs()[0]['id'] == run['id']
gate.set()
deadline = time.monotonic() + 5
while o.workflow_runs()[0]['status'] == 'running' and time.monotonic() < deadline:
    time.sleep(.02)
assert o.workflow_runs()[0]['status'] == 'succeeded'
o._execute = lambda *args, **kwargs: (_ for _ in ()).throw(ValueError('fixture failure'))
assert o.workflow_run(w['id'])['status'] == 'failed'
o._save('workflow_runs', {'id': 'orphan', 'workflow_id': w['id'], 'started_at': '2000-01-01T00:00:00+00:00', 'status': 'running', 'steps': []})
assert o.workflow_runs()[0]['status'] == 'interrupted'
o.close()
(base / 'result.json').write_text(json.dumps({'status': 'PASSED', 'analysis': a}, ensure_ascii=False, indent=2), encoding='utf-8')
print('PASS GitHub filter/cache/ETag/cooldown/readme bounds/evidence/local match, paused scheduler, background workflow/failure; retained:', base)
