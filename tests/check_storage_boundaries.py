"""Windows junction regression; all directories, links and artifacts retained."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Registry, discover
from operations import Operations

assert os.name == "nt", "This regression exercises native Windows junctions."
base = Path(__file__).parent / "artifacts" / ("storage-boundary-" + str(uuid4()))
project = base / "workspace" / "fixture"
project.mkdir(parents=True)
(project / "package.json").write_text("{}", encoding="utf-8")
registry = Registry(base / "data", base / "workspace")
registry.register(discover(base / "workspace"))
outside = base / "outside"
outside.mkdir()
sentinel = outside / "preserve.txt"
sentinel.write_text("Retained user artifact", encoding="utf-8")
before = hashlib.sha256(sentinel.read_bytes()).hexdigest()
for name in ("backups", "disk"):
    result = subprocess.run(["cmd", "/c", "mklink", "/J", str((registry.data_root / name).absolute()), str(outside.absolute())], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr

operations = Operations(registry)
for action in (registry.backup, lambda: operations.disk_start(registry.projects()[0]["id"])):
    try:
        action()
    except ValueError:
        pass
    else:
        raise AssertionError("Junction artifact directory accepted")
assert sorted(path.name for path in outside.iterdir()) == ["preserve.txt"], "Artifact written through junction"
assert hashlib.sha256(sentinel.read_bytes()).hexdigest() == before
assert operations.disk_history() == []
operations.close()
(base / "result.json").write_text(json.dumps({"status": "PASSED", "backup_junction_refused": True, "disk_junction_refused": True, "outside_files_unchanged": True}, indent=2), encoding="utf-8")
print("PASS: backup/disk junctions refused, outside files unchanged; retained:", base)
