"""Verify an existing backup by restoring it into a retained NEW fixture directory."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from restore import restore

backup = Path(sys.argv[1]).resolve(strict=True)
destination = Path(__file__).resolve().parent / "artifacts" / ("restore-" + uuid.uuid4().hex)
before = {name: hashlib.sha256((backup / name).read_bytes()).hexdigest() for name in ("core.sqlite3", "tasks.sqlite3", "education.sqlite3") if (backup / name).is_file()}
report = restore(backup, destination)
assert all(value == "ok" for value in report["integrity"].values())
for name in before:
    with closing(sqlite3.connect((backup / name).as_uri() + "?mode=ro", uri=True)) as original, closing(sqlite3.connect(destination / name)) as restored:
        tables = [row[0] for row in original.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        for table in tables:
            assert table.replace("_", "").isalnum()
            assert original.execute(f"SELECT COUNT(*) FROM {table}").fetchone() == restored.execute(f"SELECT COUNT(*) FROM {table}").fetchone(), table
    assert hashlib.sha256((backup / name).read_bytes()).hexdigest() == before[name]
try:
    restore(backup, destination)
    raise AssertionError("Existing restore target must be refused")
except ValueError:
    pass
assert not (destination / "pairing-secret.txt").exists()
assert not (destination / "credentials").exists()
with closing(sqlite3.connect(destination / "core.sqlite3")) as db:
    assert json.loads(db.execute("SELECT value FROM settings WHERE key='scheduler_settings'").fetchone()[0]) == {"enabled": False}
if report["schemaVersion"] == 2:
    assert report["checksumVerified"] is True
    assert report["verifiedRecords"]
print("PASS: restore to new directory, integrity/table counts, original backup unchanged, existing destination refused, no secrets")
print("Retained restore:", destination)
