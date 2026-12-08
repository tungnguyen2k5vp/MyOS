"""Actual Windows DACL/DPAPI/SQLite check; retained isolated fixtures only."""
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from uuid import uuid4
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from local_security import current_sid, harden_data_root, security, require_private_path
from integrations import protect

assert os.name == 'nt'
workspace = Path(__file__).resolve().parents[1]
fixture = workspace / 'tests' / 'artifacts' / ('windows-acl-' + uuid4().hex)
fixture.mkdir()
data = fixture / 'data'
(data / 'credentials').mkdir(parents=True)
(data / 'backups').mkdir()
sid = current_sid()
secret = os.urandom(32)
(data / 'pairing-secret.txt').write_bytes(secret)
credential = data / 'credentials' / 'fixture.bin'
credential.write_bytes(protect(secret))
with sqlite3.connect(data / 'core.sqlite3') as db:
    db.execute('create table grants(hash text, revoked integer)')
    db.execute('insert into grants values(?,0)', (hashlib.sha256(secret).hexdigest(),))
(data / 'backups' / 'retained.sqlite3').write_bytes((data / 'core.sqlite3').read_bytes())
before = {str(p): (hashlib.sha256(p.read_bytes()).hexdigest(),security(p)['owner']) for p in data.rglob('*') if p.is_file()}
rollback = harden_data_root(data, fixture, backup_parent=fixture)
old = json.loads(rollback.read_text(encoding='utf-8'))
assert len(old['entries']) == 7

def private(path):
    descriptor = security(path)
    assert descriptor['owner'] == sid
    dacl = descriptor['sddl'].split('D:', 1)[1]
    assert dacl.startswith('P'), descriptor
    aces = re.findall(r'\([^)]*\)', dacl)
    assert len(aces) == 2, descriptor
    for ace in aces:
        fields = ace[1:-1].split(';')
        assert fields[0] == 'A' and fields[2] == 'FA' and fields[5] in {'SY', sid}, descriptor
    return descriptor

observations = {str(p): private(p) for p in [data, *data.rglob('*'), rollback.parent, rollback]}
for path,(digest,owner) in before.items():
    assert hashlib.sha256(Path(path).read_bytes()).hexdigest() == digest
    assert security(path)['owner'] == owner
assert protect(credential.read_bytes(), decrypt=True) == secret
with sqlite3.connect(data / 'core.sqlite3') as db:
    assert db.execute('select * from grants').fetchone() == (hashlib.sha256(secret).hexdigest(),0)
    db.execute('insert into grants values(?,0)', ('second-authored-grant',))
new_file = data / 'credentials' / 'later.bin'
new_file.write_bytes(protect(secret))
# Newly created files inherit only the two private ACEs (may be marked inherited).
new_dacl = security(new_file)['sddl'].split('D:',1)[1]
assert ';BU)' not in new_dacl and ';AU)' not in new_dacl and new_dacl.count('(A;') == 2
assert protect(new_file.read_bytes(), decrypt=True) == secret
assert require_private_path(new_file) == new_file
assert require_private_path(data) == data
assert require_private_path(credential.parent) == credential.parent
broad = fixture / 'broad.bin'
broad.write_bytes(b'non-secret fixture')
try:
    require_private_path(broad)
except ValueError:
    pass
else:
    raise AssertionError('Broad inherited ACL accepted')
# Reparse/hardlink preflight must fail before changing target ACLs.
rejected = fixture / 'hardlink-data'
rejected.mkdir()
(rejected / 'original').write_bytes(b'fixture')
os.link(rejected / 'original', rejected / 'alias')
old_acl = security(rejected)
try:
    harden_data_root(rejected, fixture, backup_parent=fixture)
except ValueError as error:
    assert 'single-link' in str(error)
else:
    raise AssertionError('Hardlink accepted')
assert security(rejected) == old_acl
junction_root = fixture / 'junction-data'
junction_root.mkdir()
junction = junction_root / 'forbidden'
subprocess.run([str(Path(os.environ['SystemRoot']) / 'System32' / 'cmd.exe'), '/c', 'mklink', '/J', str(junction), str(data)], check=True, capture_output=True, creationflags=0x08000000)
old_acl = security(junction_root)
try:
    harden_data_root(junction_root, fixture, backup_parent=fixture)
except ValueError as error:
    assert 'Reparse point' in str(error)
else:
    raise AssertionError('Junction accepted')
assert security(junction_root) == old_acl
assert private(data)
try:
    harden_data_root(data, data, backup_parent=fixture)
except ValueError:
    pass
else:
    raise AssertionError('Invalid boundary accepted')
(fixture / 'result.json').write_text(json.dumps({'passed': True,'current_sid':sid,'rollback':str(rollback),'observed_security':observations,'verified':['only current user and SYSTEM allow ACEs','protected existing DACLs','unchanged owner and file hashes','DPAPI roundtrip','source-grant hash/revocation unchanged','SQLite read/write','future private inheritance','hardlink, junction and root boundary rejection']},indent=2),encoding='utf-8')
print('PASS',fixture)
