"""Scheduled workflows, fixed-zone calendars and persistent claims; retained offline fixtures."""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import threading
import time
from uuid import uuid4
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Registry, now
from operations import Operations

root = Path(__file__).resolve().parent / 'artifacts' / ('scheduled-workflows-' + uuid4().hex)
workspace = root / 'workspace'
workspace.mkdir(parents=True)
r = Registry(root / 'data', workspace)
r.save_project({'id': 'fixture-project', 'root': str(workspace), 'name': 'Synthetic calendar project', 'manifests': []})
o = Operations(r)
other = Operations(r)
workflow = o.workflow_save({'name': 'Synthetic scheduled workflow', 'steps': [{'action': 'dependency_check', 'target_id': 'fixture-project'}, {'action': 'dependency_check', 'target_id': 'fixture-project'}]})


def due(item):
    item['next_run_at'] = '2000-01-01T00:00:00+00:00'
    r.save_object('schedules', item)
    return item


try:
    preview_at = '2026-12-08T01:30:00+00:00'
    assert o.schedule_preview({'interval_seconds': 60}, preview_at)['next_run_at'] == '2026-12-08T01:31:00+00:00'
    assert o.schedule_preview({'type': 'daily', 'at': '09:00', 'timezone': 'Asia/Bangkok'}, preview_at)['next_run_at'] == '2026-12-08T02:00:00+00:00'
    assert o.schedule_preview({'type': 'daily', 'at': '08:00', 'timezone': 'Asia/Ho_Chi_Minh'}, preview_at)['next_run_at'] == '2026-12-09T01:00:00+00:00'
    assert o.schedule_preview({'type': 'weekly', 'at': '09:00', 'weekday': 0, 'timezone': 'Asia/Bangkok'}, preview_at)['next_run_at'] == '2026-12-14T02:00:00+00:00'
    assert o.schedule_preview({'type': 'weekly', 'at': '08:00', 'weekday': 1, 'timezone': 'Asia/Bangkok'}, preview_at)['next_run_at'] == '2026-12-15T01:00:00+00:00'
    for body in [{'type': 'cron'}, {'type': 'daily', 'at': '24:00'}, {'type': 'weekly', 'at': '08:00', 'weekday': True}, {'type': 'daily', 'at': '08:00', 'timezone': 'America/New_York'}, {'type': 'once', 'run_at': '2026-12-08T10:00:00'}]:
        try:
            o.schedule_preview(body, preview_at)
            raise AssertionError(body)
        except ValueError:
            pass
    once = o.schedule_add({'type': 'once', 'run_at': '2000-01-01T00:00:00+07:00', 'action': 'workflow', 'target_id': workflow['id'], 'max_duration': 5, 'enabled': True})
    threads = [threading.Thread(target=ops._tick) for ops in [o, other]]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)
        assert not thread.is_alive()
    runs = o.schedule_runs(once['id'])
    assert len(runs) == 1 and runs[0]['status'] == 'succeeded'
    trace = runs[0]['result']
    assert len(trace['steps']) == 2 and all(step['status'] == 'succeeded' for step in trace['steps'])
    assert not o._object('schedules', once['id'])['enabled']
    assert o._object('schedules', once['id'])['next_run_at'] is None
    fresh = Operations(r)
    fresh._tick()
    assert len(fresh.schedule_runs(once['id'])) == 1, 'Completed one-time slot replayed on restart'
    try:
        o.schedule_toggle(once['id'], True)
        raise AssertionError('Completed one-time schedule resumed')
    except ValueError:
        pass
    try:
        o.workflow_save({'name': 'Nested is blocked', 'steps': [{'action': 'workflow', 'target_id': workflow['id']}]})
        raise AssertionError('Nested workflow allowed')
    except ValueError:
        pass
    # Misfire runs only one overdue slot, then moves into the future.
    recurring = due(o.schedule_add({'action': 'workflow', 'target_id': workflow['id'], 'interval_seconds': 60, 'enabled': True}))
    o._tick()
    o._tick()
    assert len(o.schedule_runs(recurring['id'])) == 1
    assert o._object('schedules', recurring['id'])['next_run_at'] > now()
    o.schedule_toggle(recurring['id'], False)
    old_due = o._object('schedules', recurring['id'])['next_run_at']
    o.schedule_toggle(recurring['id'], True)
    assert o._object('schedules', recurring['id'])['next_run_at'] >= old_due
    o.schedule_toggle(recurring['id'], False)
    for kind in ['daily', 'weekly']:
        item = due(o.schedule_add({'type': kind, 'at': '09:15', **({'weekday': 2} if kind == 'weekly' else {}), 'timezone': 'UTC', 'action': 'workflow', 'target_id': workflow['id'], 'enabled': True}))
        o._tick()
        assert len(o.schedule_runs(item['id'])) == 1
        assert o._object('schedules', item['id'])['next_run_at'] > now()
        o.schedule_toggle(item['id'], False)
    disabled = due(o.schedule_add({'action': 'workflow', 'target_id': workflow['id'], 'interval_seconds': 60}))
    assert disabled['enabled'] is False
    o._tick()
    assert o.schedule_runs(disabled['id']) == []
    r.save_settings({'scheduler_settings': {'enabled': False}})
    global_pause = due(o.schedule_add({'action': 'workflow', 'target_id': workflow['id'], 'interval_seconds': 60, 'enabled': True}))
    o._tick()
    assert o.schedule_runs(global_pause['id']) == []
    o.schedule_toggle(global_pause['id'], False)
    r.save_settings({'scheduler_settings': {'enabled': True}})
    # Same persisted operation identity cannot execute again, even after owner restart.
    identity = str(uuid4())
    first = o._execute('dependency_check', 'fixture-project', 5, 0, identity)
    assert first['status'] == 'succeeded'
    assert other._execute('dependency_check', 'fixture-project', 5, 0, identity) == first
    # While a real bounded step waits, keeper renews workflow+schedule lease and collision is skipped.
    entered, release = threading.Event(), threading.Event()
    original_action = o._action
    calls = []
    def gated(action, target, deadline):
        calls.append(action)
        if len(calls) == 1:
            entered.set()
            assert release.wait(3)
        return {'status': 'ready'}
    o._action = gated
    live = due(o.schedule_add({'action': 'workflow', 'target_id': workflow['id'], 'interval_seconds': 60, 'max_duration': 5, 'enabled': True}))
    thread = threading.Thread(target=o._tick)
    thread.start()
    assert entered.wait(2)
    initial = other._object('schedules', live['id'])['running_until']
    time.sleep(1.1)
    assert other._object('schedules', live['id'])['running_until'] > initial
    other._tick()
    assert len(calls) == 1, 'Live schedule was executed twice'
    collision = other._execute('workflow', workflow['id'], 5, 0, str(uuid4()))
    assert collision['status'] == 'skipped'
    paused = []
    toggle = threading.Thread(target=lambda: paused.append(o.schedule_toggle(live['id'], False)))
    toggle.start()
    try:
        toggle.join(timeout=.8)
        assert paused and paused[0]['enabled'] is False, 'Pausing a schedule waited for its running action'
    finally:
        release.set()
        toggle.join(timeout=4)
    thread.join(timeout=5)
    assert not thread.is_alive() and len(calls) == 2
    assert o.schedule_runs(live['id'])[0]['status'] == 'succeeded'
    assert o._object('schedules', live['id'])['enabled'] is False
    # An in-flight action is not force-killed; its timeout is reported and no next step begins.
    count = []
    def slow(action, target, deadline):
        count.append(action)
        time.sleep(1.05)
        return {'status': 'ready'}
    o._action = slow
    expired = o.workflow_run(workflow['id'], duration=1)
    assert expired['status'] == 'failed' and len(expired['steps']) == 1 and len(count) == 1
    assert expired['steps'][0]['result']['status'] == 'ready', 'Overrun result should remain in trace'
    def failed(*args):
        raise OSError('synthetic failure')
    o._action = failed
    failing = due(o.schedule_add({'type': 'once', 'run_at': '2000-01-01T00:00:00Z', 'action': 'workflow', 'target_id': workflow['id'], 'enabled': True}))
    o._tick()
    error_run = o.schedule_runs(failing['id'])[0]
    assert error_run['status'] == 'failed' and error_run['result']['steps'][0]['status'] == 'failed'
    assert o._object('schedules', failing['id'])['last_error']
    o._action = original_action
    unstarted = due(o.schedule_add({'type':'once','run_at':'2000-01-01T00:00:00Z','action':'workflow','target_id':workflow['id'],'enabled':True}))
    try:
        with patch.object(o, '_execute', side_effect=OSError('Synthetic stop after claiming slot')):
            o._tick()
        raise AssertionError('Claim interruption did not reach the fixture')
    except OSError:
        pass
    queued = other.schedule_runs(unstarted['id'])
    assert len(queued) == 1 and queued[0]['status'] == 'queued' and not other._object('schedules', unstarted['id'])['enabled']
    queued[0]['started_at'] = '2000-01-01T00:00:00+00:00'
    other._save('schedule_runs', queued[0])
    other._tick()
    interrupted = other.schedule_runs(unstarted['id'])
    assert len(interrupted) == 1 and interrupted[0]['status'] == 'interrupted' and interrupted[0]['attempts'] == 0
    # Expired crash lease is history-only interrupted; it is not replayed with the same identity.
    crash = str(uuid4())
    with r.db() as db:
        db.execute('INSERT INTO schedule_runs VALUES(?,?)', (crash, json.dumps({'id': crash, 'status': 'running', 'resource': 'fixture:expired', 'started_at': '2000-01-01T00:00:00+00:00', 'max_duration': 5})))
        db.execute('INSERT INTO operation_leases VALUES(?,?,?)', ('fixture:expired', crash, '2000-01-01T00:00:00+00:00'))
    assert next(run for run in Operations(r).schedule_runs() if run['id'] == crash)['status'] == 'interrupted'
    result = {'status': 'PASSED', 'fixture': True, 'calendar': ['interval', 'once', 'daily', 'weekly'], 'zones': ['UTC', 'Asia/Bangkok', 'Asia/Ho_Chi_Minh'],
        'claims': 'atomic persistent slot + resource dedup', 'workflowTrace': True, 'leaseRenewal': True, 'collisionSkipped': True,
        'misfireOne': True, 'disabledAndRestart': True, 'defaultDisabledAndPauseDuringRun': True,
        'deadlineBeforeNextStep': True, 'errorTraceRetained': True, 'interruptedClaimRetainedWithoutReplay': True, 'mainRuntimeTouched': False}
    (root / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
    print('Retained:', root)
finally:
    o.close()
    other.close()
