"""64 local authenticated reads + one coordinated backup; one retained small fixture."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import ctypes
from ctypes import wintypes
from http.client import HTTPConnection
from http.cookies import SimpleCookie
from http.server import ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
import sys
import threading
import time
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import discover
from server import Handler, Hub


def process_metrics():
    if os.name != 'nt':
        return {'available': False, 'reason': 'Windows native metrics only'}
    class MemoryCounters(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD),
            *[(name, ctypes.c_size_t) for name in ('PeakWorkingSetSize', 'WorkingSetSize', 'QuotaPeakPagedPoolUsage', 'QuotaPagedPoolUsage', 'QuotaPeakNonPagedPoolUsage', 'QuotaNonPagedPoolUsage', 'PagefileUsage', 'PeakPagefileUsage')]]
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    psapi = ctypes.WinDLL('psapi', use_last_error=True)
    kernel.GetCurrentProcess.restype = wintypes.HANDLE
    handle = kernel.GetCurrentProcess()
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(MemoryCounters), wintypes.DWORD]
    psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
    kernel.GetProcessHandleCount.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
    kernel.GetProcessHandleCount.restype = wintypes.BOOL
    memory, handles = MemoryCounters(), wintypes.DWORD()
    memory.cb = ctypes.sizeof(memory)
    if not psapi.GetProcessMemoryInfo(handle, ctypes.byref(memory), memory.cb) or not kernel.GetProcessHandleCount(handle, ctypes.byref(handles)):
        raise ctypes.WinError(ctypes.get_last_error())
    class ThreadEntry(ctypes.Structure):
        _fields_ = [(name, wintypes.DWORD) for name in ('dwSize', 'cntUsage', 'th32ThreadID', 'th32OwnerProcessID')] + [('tpBasePri', wintypes.LONG), ('tpDeltaPri', wintypes.LONG), ('dwFlags', wintypes.DWORD)]
    class ProcessEntry(ctypes.Structure):
        _fields_ = [('dwSize', wintypes.DWORD), ('cntUsage', wintypes.DWORD), ('th32ProcessID', wintypes.DWORD), ('th32DefaultHeapID', ctypes.c_size_t), ('th32ModuleID', wintypes.DWORD), ('cntThreads', wintypes.DWORD), ('th32ParentProcessID', wintypes.DWORD), ('pcPriClassBase', wintypes.LONG), ('dwFlags', wintypes.DWORD), ('szExeFile', wintypes.WCHAR * 260)]
    kernel.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel.CloseHandle.argtypes = [wintypes.HANDLE]
    native_threads, children = 0, 0
    snapshot = kernel.CreateToolhelp32Snapshot(6, 0)
    if snapshot == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        for name, entry, field in [('Thread32', ThreadEntry(), 'th32OwnerProcessID'), ('Process32', ProcessEntry(), 'th32ParentProcessID')]:
            suffix = '' if name == 'Thread32' else 'W'
            first, following = getattr(kernel, name + 'First' + suffix), getattr(kernel, name + 'Next' + suffix)
            for operation in (first, following):
                operation.argtypes = [wintypes.HANDLE, ctypes.POINTER(type(entry))]
                operation.restype = wintypes.BOOL
            entry.dwSize = ctypes.sizeof(entry)
            present = first(snapshot, ctypes.byref(entry))
            while present:
                if getattr(entry, field) == os.getpid():
                    if name == 'Thread32': native_threads += 1
                    else: children += 1
                present = following(snapshot, ctypes.byref(entry))
    finally:
        kernel.CloseHandle(snapshot)
    return {'available': True, 'rssBytes': memory.WorkingSetSize, 'peakRssBytes': memory.PeakWorkingSetSize, 'handles': handles.value, 'nativeThreads': native_threads, 'directOsChildren': children}


def percentile(values, fraction):
    ordered = sorted(values)
    return ordered[max(0, math.ceil(len(ordered) * fraction) - 1)]


def main():
    initial_threads = set(threading.enumerate())
    root = Path(__file__).resolve().parent / 'artifacts' / ('stability-' + uuid4().hex)
    workspace = root / 'workspace'
    for name in ['fixture-one', 'fixture-two']:
        project = workspace / name
        project.mkdir(parents=True)
        (project / 'package.json').write_text(json.dumps({'name': name}), encoding='utf-8')
    hub = Hub(workspace, root / 'data')
    projects = hub.registry.register(discover(workspace))
    assert len(projects) == 2
    for index in range(4):
        hub.registry.productivity_save({'kind': 'project_note', 'title': 'fixture note ' + str(index), 'content': 'Synthetic local stability data', 'project_id': projects[index % 2]['id']})
    hub.registry.save_settings({'scheduler_settings': {'enabled': False}})
    assert hub.operations.thread is None
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.hub = hub
    server_thread = threading.Thread(target=server.serve_forever, kwargs={'poll_interval': .05}, daemon=True, name='stability-fixture-http')
    server_thread.start()
    origin = f'http://127.0.0.1:{server.server_port}'
    cookie = csrf = ''
    paths = ['/api/projects', '/api/overview', '/api/search?q=fixture', '/health']
    samples, failures = [], []
    reads_started = threading.Event()

    def request(path, body=None):
        headers = {'Connection': 'close', 'Cookie': cookie}
        raw = None
        if body is not None:
            raw = json.dumps(body)
            headers.update({'Content-Type': 'application/json', 'Origin': origin, 'X-TungOS-CSRF': csrf})
        start = time.perf_counter()
        with closing(HTTPConnection('127.0.0.1', server.server_port, timeout=5)) as connection:
            connection.request('POST' if raw is not None else 'GET', path, raw, headers)
            response = connection.getresponse()
            content = response.read()
            value = json.loads(content)
            if response.status != 200:
                raise AssertionError((path, response.status, value))
            assert hub.pair_secret.encode() not in content
            end = time.perf_counter()
            return value, response.getheader('Set-Cookie'), {'path': path, 'status': response.status, 'start': start, 'end': end, 'latencyMs': (end - start) * 1000}

    try:
        session, header, _ = request('/api/session', {'pairing_secret': hub.pair_secret})
        cookie = 'tungos_session=' + SimpleCookie(header)['tungos_session'].value
        csrf = session['csrf']
        for path in paths * 2:
            request(path)
        before = process_metrics()
        backup_result = []
        def backup():
            try:
                assert reads_started.wait(2)
                backup_result.append(request('/api/backup', {}))
            except Exception as error:
                failures.append('backup: ' + str(error))
        backup_thread = threading.Thread(target=backup, name='stability-one-backup')
        backup_thread.start()
        started = time.perf_counter()
        def read(index):
            if time.perf_counter() - started > 10:
                failures.append('read workload exceeded its 10-second launch budget')
                return None
            reads_started.set()
            try:
                _, _, sample = request(paths[index % len(paths)])
                return sample
            except Exception as error:
                failures.append('read: ' + str(error))
                return None
        with ThreadPoolExecutor(max_workers=4, thread_name_prefix='stability-read') as pool:
            samples = [sample for sample in pool.map(read, range(64)) if sample is not None]
        backup_thread.join(timeout=5)
        assert not backup_thread.is_alive()
        elapsed = time.perf_counter() - started
        after = process_metrics()
        assert not failures, failures
        assert len(samples) == 64 and len(backup_result) == 1
        assert elapsed < 15, elapsed
        backup_report, _, backup_sample = backup_result[0]
        assert backup_report['schemaVersion'] == 2 and len(backup_report['integrity']) == 3
        assert all(value == 'ok' for value in backup_report['integrity'].values())
        overlap = sum(sample['start'] < backup_sample['end'] and sample['end'] > backup_sample['start'] for sample in samples)
        assert overlap > 0, 'Backup did not overlap any measured reads'
        assert hub.runner.list_runs() == [] and hub.runner.processes == {}
        assert hub.operations.schedules() == [] and hub.operations.thread is None
        assert hub.registry.projects() == projects and len(hub.registry.productivity()) == 4
        assert len(hub.registry.backup_history()) == 1
        latencies = [sample['latencyMs'] for sample in samples]
        result = {'status': 'PASSED', 'fixture': True, 'requests': 64, 'concurrency': 4, 'httpErrors': failures,
            'wallSeconds': elapsed, 'latencyMs': {'p50': percentile(latencies, .5), 'p95': percentile(latencies, .95), 'max': max(latencies)},
            'perRoute': {path: {'count': sum(s['path'] == path for s in samples), 'p95Ms': percentile([s['latencyMs'] for s in samples if s['path'] == path], .95)} for path in paths},
            'backupMs': backup_sample['latencyMs'], 'overlappingReads': overlap, 'metricsBefore': before, 'metricsAfterReads': after,
            'measurementScope': 'Small isolated local metadata fixture only; not a production soak or absolute memory-quality score.',
            'mainRuntimeTouched': False, 'sampleRequests': samples}
    finally:
        server.shutdown()
        server_thread.join(timeout=3)
        server.server_close()
        hub.close()
    # All owned work is joined; no scheduler, task or service was ever started.
    remaining = [thread.name for thread in threading.enumerate() if thread not in initial_threads]
    assert not remaining, remaining
    assert not hub.runner.processes and not any(thread.is_alive() for thread in hub.runner.threads)
    result['remainingOwnedThreads'] = remaining
    result['metricsAfterClose'] = process_metrics()
    result['ownedProcessLeaks'] = 0
    if before.get('available'):
        result['metricDeltasAfterClose'] = {key: result['metricsAfterClose'][key] - before[key] for key in ('rssBytes', 'handles')}
        result['metricInterpretation'] = 'Observed deltas only; allocator/module caches may retain RSS after warmup. No memory-leak claim from this short run.'
    (root / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps({key: value for key, value in result.items() if key != 'sampleRequests'}, indent=2))
    print('Retained:', root)


if __name__ == '__main__':
    main()
