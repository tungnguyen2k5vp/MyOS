"""Bounded create-only transfer; preview/export read-only and apply atomic. Retain every fixture."""
import copy
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Registry, validate_productivity
from productivity_transfer import ProductivityTransfer, content_hash, FIELDS

root = Path(__file__).resolve().parent / 'artifacts' / ('productivity-transfer-' + uuid4().hex)
workspace = root / 'workspace'
workspace.mkdir(parents=True)
source = Registry(root / 'source', workspace)
target = Registry(root / 'target', workspace)
project = {'id': 'fixture-project', 'name': 'Synthetic project only', 'root': str(workspace)}
source.save_project(project)
target.save_project(project)
source.productivity_save({'kind': 'project_note', 'title': 'Ghi chú tổng hợp', 'content': 'Nội dung fixture; không phải dữ liệu người dùng.', 'tags': ['việt'], 'project_id': project['id'], 'favorite': True})
source.productivity_save({'kind': 'prompt', 'title': 'Synthetic prompt', 'content': 'Summarize {{topic}} using only supplied facts.'})
transfer, receiver = ProductivityTransfer(source), ProductivityTransfer(target)


def checksum(registry):
    return hashlib.sha256(registry.database.read_bytes()).hexdigest()


before = checksum(source)
pack = transfer.export()
assert len(pack['items']) == 2 and len(json.dumps(pack).encode('utf-8')) < 61440
assert checksum(source) == before
assert 'Synthetic prompt' in transfer.markdown('prompt')
assert checksum(source) == before
self_before = checksum(source)
self_preview = transfer.preview(pack)
assert self_preview['counts'] == {'CREATE': 0, 'SKIP': 2, 'CONFLICT': 0}
assert checksum(source) == self_before
before = checksum(target)
preview = receiver.preview(json.dumps(pack, ensure_ascii=False).encode('utf-8'))
assert preview['counts']['CREATE'] == 2 and not preview['blocked']
assert checksum(target) == before, 'Preview mutated the database/schema'
result = receiver.apply(pack, preview['preview_hash'])
assert result['counts']['CREATE'] == 2 and len(result['imported']) == 2
assert all(item['local_id'] != item['external_id'] for item in result['imported'])
assert len(target.productivity()) == 2 and len({item['id'] for item in target.productivity()}) == 2
for item in result['imported']:
    assert len(target.productivity_versions(item['local_id'])) == 1
assert ProductivityTransfer(Registry(root / 'target', workspace)).preview(pack)['counts']['SKIP'] == 2
again = receiver.apply(pack, receiver.preview(pack)['preview_hash'])
assert again['replayed'] and len(target.productivity()) == 2
with target.db() as db:
    assert db.execute('SELECT count(*) FROM productivity_transfer_receipts').fetchone()[0] == 1
    assert db.execute('SELECT count(*) FROM productivity_import_links').fetchone()[0] == 2
# Updating a local imported item preserves it and blocks any pack with a changed binding.
local = target.productivity()[0]
updated = target.productivity_save({**local, 'content': 'LOCAL USER REVISION fixture', 'expected_version': local['version']}, local['id'])
conflict = receiver.preview(pack)
assert conflict['blocked'] and conflict['counts']['CONFLICT'] == 1
before = checksum(target)
try:
    receiver.apply(pack, conflict['preview_hash'])
    raise AssertionError('Conflict pack applied')
except ValueError:
    pass
assert checksum(target) == before and target.productivity_versions(updated['id'])[0]['content'] == 'LOCAL USER REVISION fixture'
# Source content hash and explicit complete fields are trust boundaries; validate the whole pack.
invalids = []
def invalid(change):
    value = copy.deepcopy(pack)
    change(value)
    invalids.append(value)
invalid(lambda value: value['items'][0].update(content='password=forbidden-fixture'))
invalid(lambda value: value['items'][0].update(version=True))
invalid(lambda value: value['items'][0].update(favorite=1))
invalid(lambda value: value['items'][0].update(url='https://user:secret@example.invalid'))
invalid(lambda value: value['items'][0].update(url='https://example.invalid:99999'))
invalid(lambda value: value['items'][0].update(url='https://example.invalid/\u200b'))
invalid(lambda value: value['items'][0].update(api_key='never allowed'))
invalid(lambda value: value['items'][0].update(content_hash='0' * 64))
invalid(lambda value: value['items'][0].update(project_id='missing-project'))
invalid(lambda value: value['items'].append(copy.deepcopy(value['items'][0])))
invalid(lambda value: value.update(items=value['items'] * 26))
invalid(lambda value: value['items'][0].update(content='x' * 62000))
for value in invalids:
    before = checksum(target)
    try:
        receiver.preview(value)
        raise AssertionError('Invalid pack accepted')
    except (ValueError, KeyError):
        pass
    assert checksum(target) == before
# A fresh target change invalidates the preview before import.
fresh = Registry(root / 'fresh', workspace)
fresh.save_project(project)
fresh_transfer = ProductivityTransfer(fresh)
stale = fresh_transfer.preview(pack)
fresh.productivity_save({'kind': 'note', 'title': 'Synthetic intervening record'})
try:
    fresh_transfer.apply(pack, stale['preview_hash'])
    raise AssertionError('Stale preview applied')
except ValueError:
    pass
assert len(fresh.productivity()) == 1
# A late SQLite error after the first CREATE rolls back records/history/links/receipt/schema atomically.
late = Registry(root / 'late', workspace)
late.save_project(project)
late_transfer = ProductivityTransfer(late)
with late.db() as db:
    db.execute("CREATE TRIGGER fixture_late_error BEFORE INSERT ON productivity WHEN (SELECT count(*) FROM productivity)>=1 BEGIN SELECT RAISE(ABORT,'synthetic late write failure'); END")
preview = late_transfer.preview(pack)
try:
    late_transfer.apply(pack, preview['preview_hash'])
    raise AssertionError('Late write failure accepted')
except sqlite3.IntegrityError:
    pass
with late.db() as db:
    assert db.execute('SELECT count(*) FROM productivity').fetchone()[0] == 0
    assert db.execute('SELECT count(*) FROM productivity_versions').fetchone()[0] == 0
    assert not db.execute("SELECT name FROM sqlite_master WHERE name IN ('productivity_import_links','productivity_transfer_receipts')").fetchall()
# Bool cannot impersonate an expected version; normal save semantics remain intact.
try:
    source.productivity_save({**source.productivity()[0], 'expected_version': True}, source.productivity()[0]['id'])
    raise AssertionError('Boolean expected version accepted')
except ValueError:
    pass
# Local record cap checked before any writes; simple rows keep this fixture under one small database.
cap = Registry(root / 'cap', workspace)
cap.save_project(project)
with cap.db() as db:
    for index in range(500):
        identity = str(uuid4())
        fields = validate_productivity({'kind': 'note', 'title': 'Cap fixture ' + str(index)})
        item = {'id': identity, **fields, 'version': 1, 'created_at': pack['exported_at'], 'updated_at': pack['exported_at']}
        db.execute('INSERT INTO productivity VALUES(?,?)', (identity, json.dumps(item)))
try:
    ProductivityTransfer(cap).preview(pack)
    raise AssertionError('Record cap bypassed')
except ValueError:
    pass
report = {'status': 'PASSED', 'fixture': True, 'maxPackBytes': 61440, 'maxItems': 50, 'readonlyPreviewExport': True,
    'newLocalIdsWithProvenance': True, 'replayNoDuplicate': True, 'localConflictNoOverwrite': True, 'fullPackValidation': len(invalids),
    'stalePreviewRefused': True, 'lateFailureAtomicRollback': True, 'recordCap': 500, 'mainRuntimeTouched': False}
(root / 'result.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print(json.dumps(report, indent=2))
print('Retained:', root)
