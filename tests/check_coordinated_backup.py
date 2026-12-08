"""Coordinated backup/restore with retained synthetic concurrent-writer fixtures."""
from contextlib import closing
import hashlib
import http.client
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import threading
import time
from unittest.mock import patch
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from core import BACKUP_DATABASES, Registry, now
from education_store import Education, digest, dump
from runner import Runner
from operations import Operations
from restore import restore
from server import Handler, Hub, ThreadingHTTPServer

root = Path(__file__).resolve().parent / 'artifacts' / ('coordinated-backup-' + uuid.uuid4().hex)
workspace, data = root / 'workspace', root / 'data'
workspace.mkdir(parents=True)
registry = Registry(data, workspace)
runner = Runner(data, [workspace])
education = Education(data, workspace)
operations = Operations(registry)
project = {'id': 'fixture-project', 'root': str(workspace), 'name': 'Synthetic recovery project', 'health': {'status': 'not_checked'}}
registry.save_project(project)
registry.productivity_save({'kind': 'project_note', 'title': 'Synthetic recovery note', 'content': 'Retain this isolated note', 'project_id': project['id']})
registry.save_object('schedules', {'id': 'fixture-schedule', 'enabled': True, 'action': 'backup', 'target_id': 'core', 'interval_seconds': 60, 'next_run_at': '2000-01-01T00:00:00+00:00'})
registry.save_object('notifications', {'id': 'fixture-notification', 'read': True, 'message': 'Retained synthetic notification'})
with registry.db() as db:
    db.execute("INSERT INTO settings VALUES('fixture_generation','0')")
with runner._db() as db:
    db.execute("INSERT INTO runs(id,recipe_id,status,created_at) VALUES('fixture-marker','0','succeeded',?)", (now(),))
with education._db() as db:
    db.execute("INSERT INTO edu_sources VALUES('fixture-marker','0',?)", (now(),))
payload = {'technicalFixture': True, 'message': 'Immutable recovery export only'}
export_hash = digest(payload)
export_id = digest(['englishflow', export_hash])
with education._db() as db:
    db.execute('INSERT INTO edu_exports VALUES(?,?,?,?,?)', (export_id, 'englishflow', export_hash, dump(payload), now()))
export_directory = data / 'education-exports'
export_directory.mkdir()
(export_directory / (export_id + '.json')).write_text(dump(payload), encoding='utf-8')
(data / 'pairing-secret.txt').write_text('PRIVATE-PAIRING-FIXTURE-NEVER-BACKUP-' + 'x' * 40, encoding='ascii')
(data / 'credentials').mkdir()
(data / 'credentials' / 'fixture.txt').write_text('PRIVATE-GRANT-FIXTURE-NEVER-BACKUP', encoding='ascii')


def generation(directory):
    values = []
    queries = ["SELECT value FROM settings WHERE key='fixture_generation'", "SELECT recipe_id FROM runs WHERE id='fixture-marker'", "SELECT catalog_id FROM edu_sources WHERE id='fixture-marker'"]
    for name, query in zip(BACKUP_DATABASES, queries):
        with closing(sqlite3.connect((directory / name).as_uri() + '?mode=ro', uri=True)) as db:
            values.append(int(db.execute(query).fetchone()[0]))
    assert len(set(values)) == 1, values
    return values[0]


writer_stop = threading.Event()
writer_errors = []


def writer():
    try:
        for count in range(1, 31):
            if writer_stop.is_set():
                break
            connections = []
            try:
                # Contract for a logical operation spanning TungOS DBs: reserve ALL in backup order.
                for name in BACKUP_DATABASES:
                    db = sqlite3.connect(data / name, timeout=5)
                    connections.append(db)
                    db.execute('BEGIN IMMEDIATE')
                connections[0].execute("UPDATE settings SET value=? WHERE key='fixture_generation'", (str(count),))
                time.sleep(.01)
                connections[1].execute("UPDATE runs SET recipe_id=? WHERE id='fixture-marker'", (str(count),))
                time.sleep(.01)
                connections[2].execute("UPDATE edu_sources SET catalog_id=? WHERE id='fixture-marker'", (str(count),))
                for db in reversed(connections):
                    db.commit()
            finally:
                for db in connections:
                    db.close()
            time.sleep(.005)
    except Exception as error:
        writer_errors.append(str(error))


thread = threading.Thread(target=writer)
thread.start()
try:
    cuts = []
    backups = []
    for _ in range(3):
        report = registry.backup(include_exports=True)
        assert report['schemaVersion'] == 2 and report['coordinated']['databaseOrder'] == list(BACKUP_DATABASES)
        assert all(value == 'ok' for value in report['integrity'].values())
        assert len(report['exports']['files']) == 1
        backup = Path(report['path'])
        backups.append(backup)
        cuts.append(generation(backup))
        for path in backup.rglob('*'):
            if path.is_file():
                raw = path.read_bytes()
                assert b'PRIVATE-PAIRING-FIXTURE' not in raw and b'PRIVATE-GRANT-FIXTURE' not in raw
    writer_stop.set()
    thread.join(timeout=10)
    assert not thread.is_alive() and not writer_errors, writer_errors
    assert len(registry.backup_history()) == 3
    # Hold an unrelated writer past reservation timeout; earlier reservations must always release.
    with closing(sqlite3.connect(data / 'education.sqlite3')) as locked:
        locked.execute('BEGIN IMMEDIATE')
        started = time.monotonic()
        try:
            registry.backup()
            raise AssertionError('Busy database reservation was allowed')
        except ValueError as error:
            assert 'reserve education.sqlite3' in str(error)
        assert time.monotonic() - started < 4
        with closing(sqlite3.connect(data / 'core.sqlite3', timeout=.2)) as db:
            db.execute('BEGIN IMMEDIATE')
            db.rollback()
        locked.rollback()
    report = registry.backup(include_exports=False)
    assert report['exports']['files'] == []
    assert not (Path(report['path']) / 'education-exports').exists()
    backup = backups[-1]
    original_hashes = {p.relative_to(backup).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in backup.rglob('*') if p.is_file()}
    destination = root / 'restored'
    restored = restore(backup, destination)
    assert restored['status'] == 'complete' and restored['checksumVerified'] and restored['educationExports'] == 1
    assert generation(destination) == cuts[-1]
    reopened = Registry(destination, workspace)
    assert reopened.settings()['scheduler_settings'] == {'enabled': False}
    assert reopened.list_objects('schedules')[0]['enabled'] is True, 'Per-schedule intent must remain in history'
    assert reopened.list_objects('notifications')[0]['read'] is True
    assert reopened.projects()[0]['id'] == project['id']
    assert reopened.productivity()[0]['project_id'] == project['id']
    assert (destination / 'education-exports' / (export_id + '.json')).read_bytes() == (export_directory / (export_id + '.json')).read_bytes()
    assert not (destination / 'pairing-secret.txt').exists() and not (destination / 'credentials').exists()
    # Startup and read-only health access: restored schedules are globally disabled BEFORE Operations.start.
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.hub = Hub(workspace, destination)
    assert server.hub.registry.settings()['scheduler_settings']['enabled'] is False
    server.hub.operations.start()
    serve_thread = threading.Thread(target=server.serve_forever, daemon=True)
    serve_thread.start()
    try:
        connection = http.client.HTTPConnection('127.0.0.1', server.server_port, timeout=5)
        connection.request('GET', '/health')
        response = connection.getresponse()
        assert response.status == 200 and json.loads(response.read())['status'] == 'up'
        connection.close()
        time.sleep(.1)
        assert not (destination / 'backups').exists(), 'Restored due schedule replayed during startup'
    finally:
        server.shutdown()
        serve_thread.join()
        server.hub.close()
        server.server_close()
    assert original_hashes == {p.relative_to(backup).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in backup.rglob('*') if p.is_file()}
    # Corruption and hostile export names are rejected before a destination is created; preserve each fixture.
    for case in ['checksum', 'counts', 'references', 'version', 'unsafe-export', 'omitted-database']:
        bad = root / ('bad-' + case)
        shutil.copytree(backup, bad)
        manifest = json.loads((bad / 'manifest.json').read_text(encoding='utf-8'))
        if case == 'checksum':
            with (bad / 'core.sqlite3').open('ab') as stream:
                stream.write(b'CORRUPTION FIXTURE')
        elif case == 'counts':
            manifest['databases']['core.sqlite3']['records']['projects'] += 1
        elif case == 'references':
            with closing(sqlite3.connect(bad / 'core.sqlite3')) as db:
                db.execute("UPDATE productivity SET metadata=json_set(metadata,'$.project_id','missing-fixture-project')")
                db.commit()
            raw = (bad / 'core.sqlite3').read_bytes()
            manifest['databases']['core.sqlite3'].update(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
        elif case == 'version':
            manifest['schemaVersion'] = 999
        elif case == 'omitted-database':
            manifest['databases'].pop('tasks.sqlite3')
        else:
            manifest['exports']['files'][0]['name'] = '../pairing-secret.txt'
        (bad / 'manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
        target = root / ('rejected-' + case)
        try:
            restore(bad, target)
            raise AssertionError(case + ' accepted')
        except ValueError:
            pass
        assert not target.exists()
    incomplete = root / 'incomplete-copy'

    def copy_until_interrupted(source, target):
        if Path(target.name).name == 'tasks.sqlite3':
            raise OSError('Synthetic I/O interruption')
        shutil_copy(source, target)

    shutil_copy = shutil.copyfileobj
    with patch('restore.shutil.copyfileobj', side_effect=copy_until_interrupted):
        try:
            restore(backup, incomplete)
            raise AssertionError('Interrupted restore reported success')
        except OSError as error:
            assert str(error) == 'Synthetic I/O interruption'
    assert (incomplete / 'core.sqlite3').is_file() and not (incomplete / 'restore-report.json').exists()
    try:
        Hub(workspace, incomplete)
        raise AssertionError('Hub accepted a partial restore')
    except ValueError as error:
        assert 'chưa hoàn tất' in str(error)
    try:
        restore(backup, destination)
        raise AssertionError('Existing destination accepted')
    except ValueError:
        pass
    result = {'status': 'PASSED', 'fixture': True, 'cuts': cuts, 'lockTimeoutResumed': True, 'snapshot3DB': True, 'optionalExports': True,
        'restoreChecksumRecordsReferences': True, 'secretsExcluded': True, 'schedulesDisabledBeforeStartup': True,
        'healthStartup': True, 'corruptionRefusedBeforeWrites': True, 'interruptedRestoreRefusesStartup': True, 'retained': str(root)}
    (root / 'result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
    print(json.dumps(result, indent=2))
finally:
    writer_stop.set()
    thread.join(timeout=10)
    operations.close()
    runner.close()
