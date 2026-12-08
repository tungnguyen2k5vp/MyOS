"""Bounded owned Next runtime host; request-stop file stops only this retained Job Object."""
import json
from pathlib import Path
import subprocess
import sys
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from windows_process import OwnedProcess

root = Path(__file__).resolve().parents[1]
base = root / "tests/artifacts/deep-career-20261208"
proc = OwnedProcess(["node", str(root / "tests/career_next_runtime.mjs")], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, shell=False, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
def read():
    with (base / ("runtime-" + str(proc.pid) + ".log")).open("x", encoding="utf-8") as stream:
        for line in iter(proc.stdout.readline, b""):
            text = line.decode("utf-8", errors="replace")
            stream.write(text); stream.flush()
            print(text, end="", flush=True)
worker = threading.Thread(target=read, daemon=True); worker.start()
try:
    (base / ("process-" + str(proc.pid) + ".json")).write_text(json.dumps({"pid": proc.pid, "port": 15187, "scope": "Owned isolated Next runtime, maximum ten minutes."}, indent=2), encoding="utf-8")
    deadline = time.monotonic() + 600
    while proc.poll() is None and time.monotonic() < deadline and not (base / ("request-stop-" + str(proc.pid))).exists():
        time.sleep(.1)
finally:
    if proc.poll() is None:
        proc.kill()
    proc.wait(timeout=10); proc.close(); worker.join(timeout=3)
print("R5_RUNTIME_STOPPED", proc.returncode)
