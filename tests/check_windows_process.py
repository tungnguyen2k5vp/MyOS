"""Native retained-fixture tests: cancel, timeout and abrupt owner exit kill trees."""
import ctypes
from ctypes import wintypes as w
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner import Runner

assert os.name == "nt", "Windows native acceptance requires Windows"
base = Path(__file__).parent / "artifacts" / ("job-object-" + str(uuid4()))
base.mkdir(parents=True)
script = base / "tree.py"
script.write_text('''import os,sys,subprocess,time
from pathlib import Path
root=Path(sys.argv[1]); level=int(sys.argv[2])
(root/('pid'+str(level))).write_text(str(os.getpid()))
if level<2: subprocess.Popen([sys.executable,'-I',__file__,str(root),str(level+1)])
time.sleep(45)
''', encoding="utf-8")
kernel = ctypes.WinDLL("kernel32", use_last_error=True)
kernel.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
kernel.OpenProcess.restype = w.HANDLE
kernel.WaitForSingleObject.argtypes = [w.HANDLE, w.DWORD]
kernel.WaitForSingleObject.restype = w.DWORD
kernel.CloseHandle.argtypes = [w.HANDLE]

def handles(directory):
    deadline = time.monotonic() + 10
    while not (directory / "pid2").is_file() and time.monotonic() < deadline:
        time.sleep(.02)
    found = []
    for level in range(3):
        pid = int((directory / ("pid" + str(level))).read_text())
        handle = kernel.OpenProcess(0x100000, False, pid)
        assert handle, "Tree did not become observable"
        found.append(handle)
    return found

def exited(found):
    for handle in found:
        assert kernel.WaitForSingleObject(handle, 6000) == 0, "Owned descendant survived"
        kernel.CloseHandle(handle)

control = subprocess.Popen([sys.executable, "-I", "-c", "import time;time.sleep(12)"])
runner = Runner(base / "data", [base])
for mode in ("cancel", "timeout"):
    directory = base / mode
    directory.mkdir()
    run = runner._launch(base, "fixture.tree", [sys.executable, "-I", str(script), str(directory), "0"], timeout=3 if mode == "timeout" else 30)
    found = handles(directory)
    if mode == "cancel":
        runner.cancel(run["id"])
    exited(found)
    deadline = time.monotonic() + 8
    while runner.get(run["id"])["status"] in ("queued", "running") and time.monotonic() < deadline:
        time.sleep(.02)
    result = runner.get(run["id"])
    assert result["status"] == ("cancelled" if mode == "cancel" else "failed"), result
    assert control.poll() is None, "Unrelated control was terminated"
fault = base / "monitor-failure"
fault.mkdir()
plan = {"id": "fixture.monitor", "kind": "service", "workdir": base, "runtime": base / "data/tasks/monitor", "port": 0, "fingerprint": "fixture"}
observed = []

def fail_monitor(*_args):
    observed.extend(handles(fault))
    raise sqlite3.OperationalError("Synthetic monitor failure")

with patch("runner.reviewed_recipes.resolve", return_value=plan), patch.object(runner, "_monitor_service", side_effect=fail_monitor):
    run = runner._launch(base, plan["id"], [sys.executable, "-I", str(script), str(fault), "0"], plan=plan)
    worker = runner.threads[-1]
    worker.join(timeout=10)
assert not worker.is_alive() and len(observed) == 3
exited(observed)
assert runner.get(run["id"])["status"] == "failed"
assert run["id"] not in runner.processes
runner.close()
crash = base / "crash"
crash.mkdir()
host = base / "owner.py"
host.write_text('''import os,sys,time,subprocess
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from windows_process import OwnedProcess
p=OwnedProcess([sys.executable,'-I',sys.argv[2],sys.argv[3],'0'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,stdin=subprocess.DEVNULL,shell=False)
Path(sys.argv[3],'owner-ready').write_text('ready')
while not Path(sys.argv[3],'crash-now').exists(): time.sleep(.02)
os._exit(0)
''', encoding="utf-8")
owner = subprocess.Popen([sys.executable, "-I", str(host), str(Path(__file__).resolve().parents[1]), str(script), str(crash)])
found = handles(crash)
(crash / "crash-now").write_text("go", encoding="utf-8")
owner.wait(timeout=6)
exited(found)
assert control.poll() is None
control.wait(timeout=15)
report = {"status": "PASSED", "cancel": "parent/child/grandchild exited", "timeout": "parent/child/grandchild exited",
    "owner_crash": "parent/child/grandchild exited on Job handle close", "monitor_failure": "tree exited and ownership entry released",
    "external_control": "unaffected", "artifact": str(base)}
(base / "result.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(json.dumps(report))
