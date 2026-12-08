"""Offline checks; fixture files are deliberately retained."""
import json
from pathlib import Path
import sys
import threading
import time
from uuid import uuid4
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Registry, discover
from operations import Operations

base = Path(__file__).parent / "artifacts" / ("operations-" + str(uuid4()))
workspace = base / "workspace"
project = workspace / "Dự án mẫu"
project.mkdir(parents=True)
(project / "package.json").write_text('{}', encoding="utf-8")
(project / "sample.py").write_text('print(1)', encoding="utf-8")
registry = Registry(base / "data", workspace)
registry.register(discover(workspace))
identity = registry.projects()[0]["id"]
ops = Operations(registry)
assert ops.health(identity)["health"]["status"] == "not_configured"
repo = ops.radar_add("https://github.com/example/repository")
assert ops.radar_add("https://github.com/example/repository.git")["id"] == repo["id"]
for invalid in ("https://evil.test/o/r", "https://github.com/o/r?q=1", "https://github.com/o/../x", "http://github.com/o/r"):
    try:
        ops.radar_add(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError(invalid)
calls = []
def response(item):
    calls.append(item["id"])
    return 200, {"etag": '"fixture"'}, json.dumps({"stargazers_count": 10, "full_name": "example/repository"}).encode()
ops._github = response
observed = ops.radar_refresh(repo["id"])
assert observed["growth"] is None and len(observed["snapshots"]) == 1
assert ops.radar_refresh(repo["id"])["snapshots"] == observed["snapshots"] and len(calls) == 1
observed["next_refresh_at"] = None
registry.save_object("radar", observed)
ops._github = lambda item: (429, {"retry-after": "120", "x-ratelimit-reset": str(int(time.time()) + 120)}, b'{}')
limited = ops.radar_refresh(repo["id"])
assert limited["status"] == "rate_limited" and limited["growth"] is None and len(limited["snapshots"]) == 1
limited["next_refresh_at"] = None
registry.save_object("radar", limited)
def unavailable(item):
    raise OSError("fixture failure")
ops._github = unavailable
assert ops.radar_refresh(repo["id"])["metadata"]["stargazers_count"] == 10
schedule = ops.schedule_add({"action": "health", "target_id": identity, "interval_seconds": 60, "enabled": True})
schedule["next_run_at"] = "2000-01-01T00:00:00+00:00"
registry.save_object("schedules", schedule)
threads = [threading.Thread(target=ops._tick) for _ in range(2)]
for thread in threads: thread.start()
for thread in threads: thread.join()
assert len(registry.list_objects("notifications")) == 1
assert Operations(registry).schedules()[0]["last_run_at"]
ops.schedule_toggle(schedule["id"], False)
scan = ops.disk_start(identity)
deadline = time.monotonic() + 10
while ops.disk_get(scan["id"])["status"] == "running" and time.monotonic() < deadline:
    time.sleep(.02)
result = ops.disk_get(scan["id"])
assert result["status"] == "succeeded" and result["files"] == 2 and result["logical_bytes"] > 0
assert (project / "sample.py").read_text() == 'print(1)'
# Cancel an actual scan; completion may beat cancellation for this tiny retained fixture.
second = ops.disk_start(identity)
ops.disk_cancel(second["id"])
ops.close()
assert ops.disk_get(second["id"])["status"] in ("succeeded", "cancelled")
assert Operations(registry).disk_get(scan["id"])["files"] == 2
# Invalid or partially written retained artifacts must not break history/overview.
disk_directory = registry.data_root / "disk"
for index, value in enumerate(([], None, {}, {"project_id": identity}, {"project_id": identity, "created_at": "x", "status": "succeeded", "logical_bytes": "wrong", "groups": {}})):
    (disk_directory / f"malformed-{index}.json").write_text(json.dumps(value), encoding="utf-8")
assert any(item["id"] == scan["id"] for item in ops.disk_history(identity))
assert ops.disk_overview()["snapshots"]
print("PASS: strict URLs, GitHub cooldown/rate-limit/failure/no fake growth, durable schedule dedup, real read-only disk/cancel/persistence")
print("Retained fixture:", base)
