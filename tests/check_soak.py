"""Bounded isolated soak. Retains evidence; never opens the main data root.

python -X utf8 -B tests/check_soak.py --minutes 30
Create STOP in the printed artifact directory for an early, recorded stop.
"""
import argparse
from contextlib import closing
import hashlib
from http.client import HTTPConnection
from http.cookies import SimpleCookie
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import sys
import threading
import time
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from server import Handler, Hub
from check_stability import process_metrics, percentile


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--minutes', type=float, default=30)
    args = parser.parse_args()
    if not .05 <= args.minutes <= 60:
        parser.error('minutes must be .05..60')
    root = Path(__file__).resolve().parent / 'artifacts' / ('soak-' + uuid4().hex)
    workspace = root / 'workspace'
    workspace.mkdir(parents=True)
    (workspace / 'README.md').write_text('Synthetic bounded soak fixture', encoding='utf-8')
    data = root / 'data'
    source_root = Path(__file__).resolve().parents[1]
    source_hashes = {p.relative_to(source_root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in [*source_root.glob('*.py'), Path(__file__).resolve(), source_root / 'tests/check_stability.py']}
    hub = Hub(workspace, data)
    hub.registry.save_project({'id': 'soak-fixture', 'root': str(workspace), 'name': 'Soak fixture', 'stack': ['Python'], 'group': 'fixture', 'manifests': [], 'health': {'status': 'not_configured'}})
    note = hub.registry.productivity_save({'kind': 'note', 'title': 'Soak fixture', 'content': 'Synthetic note'})
    workflow = hub.operations.workflow_save({'name': 'Soak dependency fixture', 'steps': [{'action': 'dependency_check', 'target_id': 'soak-fixture'}]})
    schedule = hub.operations.schedule_add({'action': 'workflow', 'target_id': workflow['id'], 'interval_seconds': 60, 'max_duration': 5, 'enabled': True})
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.hub = hub
    thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .1}, daemon=True, name='soak-http')
    thread.start()
    origin = f'http://127.0.0.1:{server.server_port}'
    cookie = csrf = ''

    def request(path, body=None):
        headers = {'Cookie': cookie, 'Connection': 'close'}
        raw = None
        if body is not None:
            raw = json.dumps(body)
            headers.update({'Origin': origin, 'X-TungOS-CSRF': csrf, 'Content-Type': 'application/json'})
        start = time.perf_counter()
        with closing(HTTPConnection('127.0.0.1', server.server_port, timeout=10)) as connection:
            connection.request('GET' if body is None else 'POST', path, raw, headers)
            response = connection.getresponse()
            value = json.loads(response.read())
            assert response.status == 200, (path, response.status)
            return value, response.getheader('Set-Cookie'), (time.perf_counter() - start) * 1000

    def login():
        nonlocal cookie, csrf
        value, header, _ = request('/api/session', {'pairing_secret': hub.pair_secret})
        cookie = 'tungos_session=' + SimpleCookie(header)['tungos_session'].value
        csrf = value['csrf']

    def metrics():
        sizes = {p.name: p.stat().st_size for p in data.glob('*.sqlite3*') if p.is_file()}
        total = sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
        values = process_metrics()
        return {**values, 'elapsedSeconds': time.monotonic() - started, 'cpuSeconds': time.process_time() - cpu_start,
            'pythonThreads': threading.active_count(), 'databaseBytes': sizes, 'artifactBytes': total,
            'managedChildCount': len(hub.runner.processes), 'logBytes': 0}

    samples, timings, failures = [], [], []
    started, cpu_start = time.monotonic(), time.process_time()
    restarted = False
    deadline = started + args.minutes * 60
    print(json.dumps({'artifact': str(root), 'url': origin, 'minutes': args.minutes, 'pid': os.getpid()}), flush=True)
    try:
        login()
        hub.operations.start()
        while time.monotonic() < deadline and not (root / 'STOP').exists():
            for path in ('/health', '/api/projects', '/api/search?q=Soak', '/api/overview'):
                _, _, elapsed = request(path)
                timings.append({'path': path, 'latencyMs': elapsed})
            # One bounded real metadata write per tick; optimistic versions keep history.
            note = hub.registry.productivity_save({'kind': 'note', 'title': 'Soak fixture', 'content': 'Synthetic bounded tick', 'expected_version': note['version']}, note['id'])
            if not samples:
                backup, _, _ = request('/api/backup', {})
                assert all(value == 'ok' for value in backup['integrity'].values())
            if not restarted and time.monotonic() - started >= args.minutes * 30:
                hub.close()
                hub = Hub(workspace, data)
                server.hub = hub
                login()
                hub.operations.start()
                assert hub.registry.productivity()[0]['id'] == note['id']
                restarted = True
            with sqlite3.connect((data / 'core.sqlite3').as_uri() + '?mode=ro', uri=True, timeout=1) as db:
                assert db.execute('PRAGMA quick_check').fetchone()[0] == 'ok'
            current = metrics()
            samples.append(current)
            (root / 'progress.json').write_text(json.dumps(current, indent=2), encoding='utf-8')
            assert current.get('rssBytes', 0) <= 256 * 1024**2, 'RSS ceiling'
            assert current.get('handles', 0) <= 1024, 'Handle ceiling'
            assert current['pythonThreads'] <= 40 and current['managedChildCount'] == 0, 'Thread/child ceiling'
            assert current.get('nativeThreads', 0) <= 64 and current.get('directOsChildren', 0) <= 8, 'Native thread/child ceiling'
            assert current['artifactBytes'] <= 64 * 1024**2, 'Disk ceiling'
            threading.Event().wait(min(5, max(0, deadline - time.monotonic())))
    except Exception as error:
        failures.append(str(error))
    finally:
        hub.operations.schedule_toggle(schedule['id'], False)
        hub.close()
        server.shutdown()
        thread.join(3)
        server.server_close()
    elapsed = time.monotonic() - started
    runs = hub.operations.schedule_runs(schedule['id'])
    workflows = hub.operations.workflow_runs()
    ids = [item['id'] for item in runs]
    assert len(ids) == len(set(ids))
    slots = [(item['schedule_id'], item['slot']) for item in runs]
    assert len(slots) == len(set(slots)), 'Duplicate semantic schedule slot'
    orphans = [item['id'] for item in workflows if item['status'] == 'running']
    notifications = hub.registry.list_objects('notifications')
    assert len({item['id'] for item in notifications}) == len(notifications)
    assert not orphans and not hub.runner.processes
    report = {'status': 'FAIL' if failures else 'PASS', 'fixture': True, 'mainRuntimeTouched': False,
        'requestedMinutes': args.minutes, 'actualSeconds': elapsed, 'earlyStop': (root / 'STOP').exists(),
        'sourceHashesAtStart': source_hashes, 'sourceChangedDuringRun': [name for name, digest in source_hashes.items() if hashlib.sha256((Path(__file__).resolve().parents[1] / name).read_bytes()).hexdigest() != digest],
        'restartVerified': restarted, 'requests': len(timings), 'failures': failures, 'samples': samples,
        'latencyMs': {p: {'p95': percentile([s['latencyMs'] for s in timings if s['path'] == p], .95), 'max': max(s['latencyMs'] for s in timings if s['path'] == p)} for p in {s['path'] for s in timings}},
        'scheduleRuns': len(runs), 'taskStates': {state: sum(r['status'] == state for r in runs) for state in {r['status'] for r in runs}},
        'duplicateSlots': len(slots) - len(set(slots)), 'workflowOrphans': orphans, 'finalMetrics': metrics(),
        'measurementScope': 'Small real HTTP/SQLite/scheduler/workflow fixture; no external app or provider. Native thread/direct child counts use Windows Toolhelp; managed children tracked separately. logBytes=0 because Handler disables HTTP logging; progress output is bounded. Restart reinitializes Hub in the same process, not an OS crash. No leak conclusion from RSS alone.'}
    (root / 'result.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k: v for k, v in report.items() if k not in {'samples', 'sourceHashesAtStart'}}, indent=2), flush=True)
    assert not failures


if __name__ == '__main__':
    main()
