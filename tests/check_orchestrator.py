"""Dependency/ownership contracts in one retained sprint artifact directory; no app DB."""
import json
from pathlib import Path
import sys
import threading
import time
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Registry, discover
from orchestrator import Orchestrator, dependency_order

base = Path(__file__).parent / "artifacts" / "deep-orchestrator-20261208" / ("contracts-" + str(uuid4()))
project = base / "workspace" / "fixture"
project.mkdir(parents=True)
(project / "package.json").write_text("{}", encoding="utf-8")
registry = Registry(base / "data", base / "workspace")
registry.register(discover(base / "workspace"))
identity = registry.projects()[0]["id"]
root = registry.project(identity)["root"]

class FixtureRunner:
    def __init__(self):
        self.lock = threading.RLock()
        self.processes, self.runs, self.events = {}, {}, []
        self.fail = None
        self.waiting = False
    def services(self):
        return list(self.runs.values())
    def recipes(self, root):
        return []
    def get(self, identity):
        return self.runs[identity]
    def service_start(self, project_root, recipe):
        self.events.append("start:" + recipe)
        if self.fail == recipe:
            raise ValueError("Controlled startup failure")
        run = {"id": str(uuid4()), "recipe_id": recipe, "project_root": str(project_root), "kind": "service", "status": "running", "service_status": "starting" if self.waiting else "healthy", "exit_code": None, "log": "fixture"}
        self.runs[run["id"]] = run
        self.processes[run["id"]] = object()
        return run
    def service_stop(self, identity):
        run = self.get(identity)
        self.events.append("stop:" + run["recipe_id"])
        run.update(status="cancelled", service_status="stopped", exit_code=0)
        self.processes.pop(identity, None)
        return run

services = [{"id": "frontend", "recipe_id": "fixture.frontend", "dependencies": ["backend"], "startup_timeout": .2}, {"id": "backend", "recipe_id": "fixture.backend", "dependencies": [], "startup_timeout": .2}]
assert dependency_order(services) == ["backend", "frontend"]
for invalid in ([{"id": "a", "dependencies": ["b"]}], [{"id": "a", "dependencies": ["b"]}, {"id": "b", "dependencies": ["a"]}], [{"id": "a"}, {"id": "a"}]):
    try:
        dependency_order(invalid)
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid graph accepted")
runner = FixtureRunner()
orchestrator = Orchestrator(registry, runner)
assert orchestrator.profiles()[0]["approval"] == "NEEDS_REVIEW"
orchestrator.profile = lambda project_id: {"approval": "VERIFIED", "services": services, "order": dependency_order(services)}
first = orchestrator.start(identity, background=False)
assert first["status"] == "succeeded" and runner.events == ["start:fixture.backend", "start:fixture.frontend"]
assert orchestrator.status(identity)["status"] == "healthy"
backend_run = next(run for run in runner.services() if run["recipe_id"] == "fixture.backend")
backend_run["service_status"] = "unhealthy"
assert orchestrator.status(identity)["status"] == "unhealthy"
backend_run["service_status"] = "healthy"
assert orchestrator.start(identity, background=False)["services"][0]["reused"]
assert orchestrator.stop(identity, background=False)["status"] == "succeeded"
assert runner.events[-2:] == ["stop:fixture.frontend", "stop:fixture.backend"]
runner.events.clear(); runner.fail = "fixture.frontend"
failed = orchestrator.start(identity, background=False)
assert failed["status"] == "failed" and len(failed["rolled_back"]) == 1
assert runner.events == ["start:fixture.backend", "start:fixture.frontend", "stop:fixture.backend"]
# A preexisting Runner-owned service is reused but never stopped by failed group rollback or Stop App.
runner.fail = None
external = runner.service_start(Path(root), "fixture.backend")
runner.fail = "fixture.frontend"
failed = orchestrator.start(identity, background=False)
assert failed["rolled_back"] == [] and external["status"] == "running"
orchestrator.stop(identity, background=False)
assert external["status"] == "running"
runner.service_stop(external["id"])
# Missing readiness is a failure, its owned run rolls back, simultaneous operation is refused.
runner.fail = None; runner.waiting = True
started = orchestrator.start(identity)
assert started["status"] == "running"
try:
    orchestrator.start(identity)
except ValueError:
    pass
else:
    raise AssertionError("Concurrent project operation accepted")
deadline = time.monotonic() + 3
while orchestrator.operations()[0]["status"] == "running" and time.monotonic() < deadline:
    time.sleep(.02)
assert orchestrator.operations()[0]["status"] == "failed"
assert not runner.processes
orchestrator._save("orchestrator_operations", {"id": "orphan", "project_id": identity, "status": "running", "started_at": "2000-01-01T00:00:00+00:00"})
assert orchestrator.operations()[0]["status"] == "interrupted"
orchestrator.close()
restored = Orchestrator(registry, runner)
assert restored.operations()[0]["status"] == "interrupted" and restored.status(identity)["status"] == "stopped"
restored.close()
(base / "result.json").write_text(json.dumps({"status": "PASSED", "operations": restored.operations(), "events": runner.events}, indent=2), encoding="utf-8")
print("PASS dependency order/cycles, readiness, reverse stop, rollback new ownership only, concurrency, timeout, persistence; retained:", base)
