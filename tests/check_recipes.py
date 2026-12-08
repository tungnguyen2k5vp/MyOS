"""Reviewed real frontend checks; isolated outputs retained, no npm hooks or app DB."""
import json
from pathlib import Path
import shutil
import socket
import sys
import time
from uuid import uuid4
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from runner import Runner
import recipes

base = Path(__file__).resolve().parent / "artifacts" / ("recipes-" + str(uuid4()))
base.mkdir(parents=True)
workspace = Path(__file__).resolve().parents[2]
root = workspace / "Interview Practice"
wwwroot = root / "server/wwwroot"
before = {str(p.relative_to(wwwroot)): (p.stat().st_size, p.stat().st_mtime_ns) for p in wwwroot.rglob("*") if p.is_file()}
runner = Runner(base / "data", [workspace])
results = []

def finish(run):
    deadline = time.monotonic() + 75
    while time.monotonic() < deadline:
        row = runner.get(run["id"])
        if row["status"] not in ("queued", "running"):
            return row
        time.sleep(.1)
    raise AssertionError(runner.get(run["id"]))

def healthy(run):
    deadline = time.monotonic() + 35
    while time.monotonic() < deadline:
        row = runner.get(run["id"])
        if row.get("service_status") == "healthy":
            return row
        assert row["status"] in ("queued", "running"), row
        time.sleep(.1)
    raise AssertionError(runner.get(run["id"]))

# Preserve real source: mutate only copied, retained review fixtures.
copy = base / "EnglishFlow"
for relative in recipes.REVIEW_HASHES["english"]:
    target = copy / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(workspace / "EnglishFlow" / relative, target)
assert recipes.available(copy)
with (copy / "package.json").open("a", encoding="utf-8") as stream:
    stream.write("\n ")
assert not recipes.available(copy), "Changed reviewed scripts must invalidate recipes"
try:
    runner.start(copy, "project.typecheck")
except ValueError:
    pass
else:
    raise AssertionError("Changed recipe source accepted")

with socket.socket() as occupied:
    occupied.bind(("127.0.0.1", 15181))
    occupied.listen()
    try:
        runner.service_start(root)
    except ValueError:
        pass
    else:
        raise AssertionError("Occupied external service port was accepted")
    assert occupied.getsockname()[1] == 15181

try:
    assert not any(item["id"] == "project.build" for item in runner.recipes(root)), "Unproven native build must remain blocked"
    assert recipes.blocked(root)[0]["status"] == "BLOCKED"
    for recipe in ("project.typecheck", "project.lint"):
        row = finish(runner.start(root, recipe))
        results.append(row)
        assert row["status"] == "succeeded", row
        assert Path(row["runtime_root"]).is_relative_to(base)
    service = healthy(runner.service_start(root))
    results.append(service)
    try:
        runner.service_start(root)
    except ValueError:
        pass
    else:
        raise AssertionError("Duplicate owned service accepted")
    restarted = healthy(runner.service_restart(service["id"]))
    results.append(restarted)
    runner.service_stop(restarted["id"])
    stopped = finish(restarted)
    # cancel marks task terminal before monitor records final service stop.
    deadline = time.monotonic() + 8
    while stopped.get("service_status") == "stopping" and time.monotonic() < deadline:
        time.sleep(.1)
        stopped = runner.get(restarted["id"])
    assert stopped["service_status"] == "stopped", stopped
    assert runner.service_stop(stopped["id"])["service_status"] == "stopped"
    results.append(stopped)
finally:
    runner.close()
after = {str(p.relative_to(wwwroot)): (p.stat().st_size, p.stat().st_mtime_ns) for p in wwwroot.rglob("*") if p.is_file()}
assert before == after, "Existing app wwwroot changed"
report = {"status": "PASSED", "runs": results, "original_wwwroot_unchanged": True,
    "fingerprint_invalidation": "PASSED", "external_port_conflict": "PASSED", "no_app_backend_or_database": True}
(base / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("PASS real typecheck/lint + guarded service readiness/restart/stop, blocked native build, source fingerprint, external port safety; retained:", base)
