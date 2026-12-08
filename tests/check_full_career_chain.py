"""Actual isolated Career/Knowledge/Interview → typed learning reference → core dashboard chain."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
from http.server import ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from server import Hub, Handler
from core import inspect_project
from managed_profiles import configure_interview_test
from windows_process import OwnedProcess
from runner import child_environment, redact

artifact = Path((ROOT / "tests/artifacts/full-career-chain-path.txt").read_text().strip())
assert artifact.parent == ROOT / "tests/artifacts" and artifact.name.startswith("full-career-chain-")
data = artifact / ("core-" + str(time.time_ns()))
data.mkdir()
workspace = ROOT.parent
isolation = workspace / ".tungos-test/postgres-2457798ec24b4267a1cf9a2960a86181"
knowledge_runtime = workspace / ".tungos-test/knowledge-grants-runtime-cd4166e5b9dd4c5c9b5ca6f84c974ee2"
knowledge_build = workspace / ".tungos-test/knowledge-f3-build-1daac8a897304e3f8f4130df4aff8858/bin/KnowledgeAssistant/debug"
interview_build = artifact / "interview-source/server/bin/Debug/net10.0"
hub = Hub(workspace, data)
configure_interview_test(data, workspace, interview_build)
projects = hub.registry.register([inspect_project(workspace / name, workspace) for name in ("AI Knowledge Assistant", "VietCareer AI", "Interview Practice")])
urls = {"AI Knowledge Assistant": "http://127.0.0.1:15186", "VietCareer AI": "http://127.0.0.1:15187", "Interview Practice": "http://127.0.0.1:15215"}
for project in projects:
    hub.registry.configure_project(project["id"], {"app_url": urls[project["name"]]})
server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
server.hub = hub
threading.Thread(target=server.serve_forever, daemon=True).start()
runs = []
v = None
def drain_process(process, logfile):
    with logfile.open("x", encoding="utf-8") as stream:
        for line in iter(process.stdout.readline, b""):
            stream.write(redact(line.decode("utf-8", errors="replace")));stream.flush()
def service(root, recipe):
    run = hub.runner.service_start(workspace / root, recipe)
    runs.append(run["id"])
    deadline = time.monotonic() + 100
    while time.monotonic() < deadline:
        current = hub.runner.get(run["id"])
        if current.get("service_status") == "healthy":
            print("READY", recipe, run["id"], flush=True)
            return current
        if current["status"] in {"failed", "succeeded", "cancelled", "interrupted"}:
            raise RuntimeError(recipe + " failed: " + str(current.get("error")))
        time.sleep(.25)
    raise RuntimeError(recipe + " readiness timeout")
try:
    print("CHAIN_HUB_READY_SOURCE_SERVICES_EXTERNAL", str(artifact), flush=True)
    service("Interview Practice", "interview.test")
    config = artifact / ("vite-" + str(time.time_ns()) + ".mjs")
    cache = artifact / ("vite-cache-" + str(time.time_ns()))
    config.write_text("export default " + json.dumps({"root": str(workspace / "Interview Practice/web"), "cacheDir": str(cache), "server": {"host": "127.0.0.1", "port": 15215, "strictPort": True, "proxy": {"/api": "http://127.0.0.1:15188"}}}), encoding="utf-8")
    v = OwnedProcess([shutil.which("node"), str(workspace / "Interview Practice/web/node_modules/vite/bin/vite.js"), "--config", str(config), "--configLoader", "native"], cwd=workspace / "Interview Practice", env=child_environment(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, shell=False, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    worker = threading.Thread(target=drain_process, args=(v, artifact / ("vite-" + str(v.pid) + ".log")), daemon=True);worker.start()
    run_artifact = artifact / ("acceptance-" + str(time.time_ns()))
    run_artifact.mkdir()
    env = {**child_environment(), "CHAIN_ARTIFACT": str(run_artifact), "CHAIN_CAREER_URL": "http://127.0.0.1:15187", "TUNGOS_URL": f"http://127.0.0.1:{server.server_port}", "TUNGOS_DATA_ROOT": str(data)}
    subprocess.run([shutil.which("node"), str(ROOT / "tests/check_full_career_chain.cjs")], cwd=ROOT, env=env, check=True)
    forbidden = (b"CHAIN_PROFILE_FACT_PRIVATE_903152", b"CHAIN_JD_PRIVATE_BODY_643391", b"CHAIN_KNOWLEDGE_PRIVATE_TEXT_316877")
    for file in data.glob("*.sqlite3"):
        value = file.read_bytes()
        assert not any(marker in value for marker in forbidden), "App-owned content copied into core DB"
    interview_run = next(hub.runner.get(identity) for identity in runs if hub.runner.get(identity)["recipe_id"] == "interview.test")
    key_files = list((Path(interview_run["runtime_root"]) / "app-runtime/keys").glob("*.xml"))
    assert key_files, "Isolated Interview key directory not used"
    (run_artifact / "host-result.json").write_text(json.dumps({"status": "PASS", "data_root": str(data), "owned_runs": runs, "interview_runtime": interview_run["runtime_root"], "isolated_keys_created": len(key_files), "no_core_content_copy": True}, indent=2), encoding="utf-8")
    print("PASS full real source chain:", run_artifact, flush=True)
finally:
    if v is not None:
        if v.poll() is None: v.kill()
        v.wait(timeout=10);v.close()
    server.shutdown();server.server_close();hub.close()
    (artifact / ("stopped-" + str(time.time_ns()) + ".json")).write_text(json.dumps({"owned_runs": runs, "scope": "All owned Hub services and Vite stopped; external SQL service never owned/stopped."}, indent=2), encoding="utf-8")
