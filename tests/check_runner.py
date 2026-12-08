"""Run with python tests/check_runner.py. All generated fixtures are retained."""
from pathlib import Path
import json
import sqlite3
import subprocess
import sys
import time
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner import Runner

base = Path(__file__).parent / "artifacts" / ("runner-" + str(uuid4()))
root = base / "Dự án có dấu cách"
root.mkdir(parents=True)
(root / "package.json").write_text(json.dumps({"name": "fixture"}), encoding="utf-8")
runner = Runner(base / "data", [root])

def wait(run):
    end = time.monotonic() + 15
    while time.monotonic() < end:
        result = runner.get(run["id"])
        if result["status"] not in ("queued", "running") and result["exit_code"] is not None:
            return result
        time.sleep(.03)
    raise AssertionError(runner.get(run["id"]))

assert wait(runner.start(root, "manifest.check"))["status"] == "succeeded"
# A cwd executable must never replace the absolute Git resolved at construction.
(root / "git.exe").write_bytes(b"inert fixture; never execute")
if runner.git:
    assert runner.git.is_absolute() and not runner.git.is_relative_to(root)
    outside_git = base / "outside-git"
    outside_git.mkdir()
    (root / ".git").write_text("gitdir: " + str(outside_git.resolve()), encoding="utf-8")
    try:
        runner.start(root, "git.status")
    except ValueError:
        pass
    else:
        raise AssertionError("External worktree gitdir accepted")
    # Effective clean filters can execute programs even during Git status.
    # Keep a real repository and a marker-writing command as a regression fixture.
    filter_root = base / "filter project"
    filter_root.mkdir()
    subprocess.run([str(runner.git), "init", "-q", str(filter_root)], check=True, capture_output=True)
    marker = (filter_root / "FILTER_MUST_NOT_RUN").resolve()
    (filter_root / "source.txt").write_text("fixture", encoding="utf-8")
    subprocess.run([str(runner.git), "-C", str(filter_root), "add", "source.txt"], check=True, capture_output=True)
    with (filter_root / ".git" / "config").open("a", encoding="utf-8") as stream:
        command = sys.executable.replace("\\", "/") + ' -c "open(\'' + str(marker).replace("\\", "/") + '\',\'w\').write(\'BAD\')"'
        stream.write('\n[filter "audit"]\n\tclean = ' + command + '\n')
    filter_runner = Runner(base / "filter-data", [filter_root])
    # A configured but unused driver (such as globally installed LFS) is safe.
    unused = filter_runner.start(filter_root, "git.status")
    end = time.monotonic() + 10
    while time.monotonic() < end and filter_runner.get(unused["id"])["status"] in ("queued", "running"):
        time.sleep(.02)
    assert filter_runner.get(unused["id"])["status"] == "succeeded"
    assert not marker.exists()
    (filter_root / ".gitattributes").write_text("source.txt filter=audit\n", encoding="utf-8")
    for recipe in ("git.status", "git.check"):
        try:
            filter_runner.start(filter_root, recipe)
        except ValueError as error:
            assert "filter" in str(error), str(error)
        else:
            raise AssertionError("Unreviewed clean filter accepted: " + recipe)
    assert not marker.exists(), "Git filter executed its marker-writing command"
    filter_runner.close()
(root / "package.json").write_text("{broken", encoding="utf-8")
assert wait(runner.start(root, "manifest.check"))["status"] == "failed"
try:
    runner.recipes(base)
except ValueError:
    pass
else:
    raise AssertionError("Root escape accepted")
external = subprocess.Popen([sys.executable, "-I", "-c", "import time;time.sleep(4)"])
slow = runner._launch(root, "fixture.cancel", [sys.executable, "-I", "-c", "import time;time.sleep(30)"])
while runner.get(slow["id"])["status"] == "queued":
    time.sleep(.01)
runner.cancel(slow["id"])
assert wait(slow)["status"] == "cancelled"
assert external.poll() is None, "External process was affected"
large = wait(runner._launch(root, "fixture.logs", [sys.executable, "-I", "-c", "print('token=secret123');print('x'*100000)"]))
assert len(large["log"].encode()) <= 65536 and "secret123" not in large["log"]
timeout = wait(runner._launch(root, "fixture.timeout", [sys.executable, "-I", "-c", "import time;time.sleep(3)"], timeout=.15))
assert timeout["status"] == "failed" and "time limit" in timeout["error"]
runner.close()
with sqlite3.connect(base / "data" / "tasks.sqlite3") as db:
    db.execute("INSERT INTO runs(id,recipe_id,project_root,status,created_at) VALUES('old','fixture',?,'running','2026-01-01T00:00:00+00:00')", (str(root),))
runner = Runner(base / "data", [root])
assert runner.get("old")["status"] == "interrupted"
assert runner.get(large["id"])["log"] == large["log"]
runner.close()
external.wait(timeout=10)
print("PASS: success/failure/cancel/timeout, Unicode/space root, escape, bounded redaction, persistence/interruption, external process unaffected, Git filter blocked without marker write")
print("Retained fixtures:", base)
