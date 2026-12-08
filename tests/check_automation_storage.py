"""Retained isolated workflow/storage checks; no production database access."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import time
from unittest.mock import patch
from uuid import uuid4
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Registry, discover
from operations import Operations
from runner import Runner
from education import Education

base=Path(__file__).resolve().parent/'artifacts/final-automation-storage'/('storage-'+uuid4().hex)
workspace=base/'workspace';project=workspace/'fixture';project.mkdir(parents=True);(project/'package.json').write_text('{}')
registry=Registry(base/'data',workspace);registry.register(discover(workspace));pid=registry.projects()[0]['id']
ops=Operations(registry);runner=Runner(registry.data_root,[workspace]);ops.runner=runner
try:
    assert ops._action('quality_report',pid,time.monotonic()+3)['status']=='NOT_RUN'
    absent=ops.workflow_from_template({'template_id':'build-test','target_id':pid})
    assert ops.workflow_run(absent['id'])['status']=='succeeded'
    with runner._db() as db:
        db.execute("INSERT INTO runs(id,recipe_id,project_root,status,created_at,kind) VALUES(?,?,?,?,?,?)",('fixture-quality','typecheck',str(project),'succeeded','2026-12-08','check'))
    report=ops._action('quality_report',pid,time.monotonic()+3)
    assert report['runs'][0]['id']=='fixture-quality' and 'log' not in report['runs'][0]
    (base/'edu-data').mkdir()
    edu=Education(base/'edu-data',Path(__file__).resolve().parents[2]);ops.education=edu
    source=edu.register_source({'catalog_id':'englishflow-ielts'});edu.stage(source['id'])
    before=edu.items(source['version_id'],limit=21)
    validation=ops._action('education_validate',source['id'],time.monotonic()+10)
    assert len(validation['processed'])==20 and validation['limited']
    assert all(item['status']!='APPROVED' for item in validation['processed'])
    assert edu.item(before[20]['id'])['status']==before[20]['status']
    assert len(ops.app_backup_profiles())==5 and not ops.cleanup_proposal()['deletion_allowed']
    assert all(not item['scanned'] for item in ops.cache_inventory()['paths'])
    fid=uuid4().hex;fixture=registry.data_root/'app-fixtures'/fid;fixture.mkdir(parents=True)
    marker={'purpose':'TungOS isolated SQLite fixture ONLY','profile_id':'english','fixture_id':fid}
    (fixture/'ownership.json').write_text(json.dumps(marker))
    with closing(sqlite3.connect(fixture/'content.sqlite3')) as db:
        db.execute('CREATE TABLE facts(value TEXT)');db.execute("INSERT INTO facts VALUES('synthetic')");db.commit()
    source_hash=hashlib.sha256((fixture/'content.sqlite3').read_bytes()).hexdigest()
    first=ops.backup_sqlite_fixture('english',fid);second=ops.backup_sqlite_fixture('english',fid)
    assert first['path']!=second['path'] and hashlib.sha256((fixture/'content.sqlite3').read_bytes()).hexdigest()==source_hash
    for backup in [first,second]:
        target=Path(backup['path'])/'content.sqlite3'
        assert hashlib.sha256(target.read_bytes()).hexdigest()==backup['sha256']
        with closing(sqlite3.connect(target)) as db:assert db.execute('SELECT value FROM facts').fetchone()[0]=='synthetic'
    for profile,identity in [('career',fid),('english','../escape'),('english',uuid4().hex)]:
        try:ops.backup_sqlite_fixture(profile,identity)
        except (ValueError,OSError):pass
        else:raise AssertionError('unowned fixture accepted')
    marker['purpose']='unowned';(fixture/'ownership.json').write_text(json.dumps(marker))
    try:ops.backup_sqlite_fixture('english',fid)
    except ValueError:pass
    else:raise AssertionError('invalid marker accepted')
    # Interrupt after a database copy but before manifest publication; retain partial output and release writers.
    history=len(registry.backup_history())
    with patch('core.hashlib.file_digest',side_effect=KeyboardInterrupt('isolated interruption fixture')):
        try:registry.backup()
        except KeyboardInterrupt:pass
        else:raise AssertionError('interruption not exercised')
    assert len(registry.backup_history())==history
    partial=list((registry.data_root/'backups').iterdir());assert partial and all(not (p/'manifest.json').exists() for p in partial)
    with closing(sqlite3.connect(registry.data_root/'core.sqlite3',timeout=.2)) as db:
        db.execute('BEGIN IMMEDIATE');db.rollback()
    complete=registry.backup();assert len(registry.backup_history())==history+1
    result={'status':'PASSED','quality_history':report,'validation':validation,'fixture_backups':[first,second],'interruption_retained':[str(p) for p in partial],'subsequent_backup':complete['path']}
    (base/'result.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print('PASS workflow history/20-item validation, metadata only storage, exclusive owned SQLite backup, interruption retention/writer release:',base)
finally:
    ops.close();runner.close()
