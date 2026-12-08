"""Explicit real frontend acceptance; isolated metadata/runtime, no app backend/default build."""
import hashlib
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Registry, inspect_project
from orchestrator import Orchestrator
from runner import Runner
from windows_process import OwnedProcess

workspace = Path(__file__).resolve().parents[2]
base = Path(__file__).parent / "artifacts" / "deep-orchestrator-20261208" / ("live-" + str(uuid4()))
base.mkdir(parents=True)
registry = Registry(base / "data", workspace)
roots = [workspace / "EnglishFlow", workspace / "Interview Practice"]
registry.register([inspect_project(root, workspace) for root in roots])
ids = {item["name"]: item["id"] for item in registry.projects()}
runner = Runner(base / "data", [workspace])
orchestrator = Orchestrator(registry, runner)
artifacts = [roots[0] / "dist", roots[1] / "server/wwwroot"]
def original_outputs():
    return {str(path): (path.stat().st_size, path.stat().st_mtime_ns) for directory in artifacts if directory.exists() for path in directory.rglob("*") if path.is_file()}
before = original_outputs()
control = OwnedProcess([sys.executable, "-I", "-c", "import time;time.sleep(90)"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, shell=False, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
try:
    # Occupied external port must fail without stopping or reusing that listener.
    with socket.socket() as occupied:
        occupied.bind(("127.0.0.1", 15182)); occupied.listen()
        failed = orchestrator.start(ids["EnglishFlow"], background=False)
        assert failed["status"] == "failed" and failed["rolled_back"] == []
        assert occupied.getsockname()[1] == 15182
    english = orchestrator.start(ids["EnglishFlow"], background=False)
    interview = orchestrator.start(ids["Interview Practice"], background=False)
    assert english["status"] == interview["status"] == "succeeded", (english, interview)
    check = runner.start(roots[0], "manifest.check")
    deadline = time.monotonic() + 8
    while runner.get(check["id"])["status"] in {"queued", "running"} and time.monotonic() < deadline:
        time.sleep(.05)
    assert runner.get(check["id"])["status"] == "succeeded", "Two services starved short task slots"
    # Browser is also in an owned Job Object; failures cannot leave browser descendants running.
    browser_code = """const {chromium}=require(process.argv[1]);
(async()=>{const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});const results=[];try{for(const [name,port] of [['EnglishFlow',15182],['Interview Practice',15181]]){const context=await browser.newContext();const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));await page.goto('http://127.0.0.1:'+port,{waitUntil:'domcontentloaded',timeout:20000});await page.waitForFunction(()=>document.querySelector('#root')?.innerText.length>30,null,{timeout:20000});await page.screenshot({path:process.argv[2]+'/'+port+'.png'});results.push({name,text:(await page.locator('#root').innerText()).slice(0,500),errors});if(errors.length)throw Error(JSON.stringify(results));await context.close();}console.log(JSON.stringify(results));}finally{await browser.close();}})().catch(e=>{console.error(e);process.exitCode=1;});
"""
    browser = OwnedProcess(["node", "-e", browser_code, str(workspace / "EnglishFlow/node_modules/playwright"), str(base.resolve())], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, shell=False, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try:
        output, _ = browser.communicate(timeout=65)
    finally:
        browser.close()
    browser_text = output.decode("utf-8", errors="replace")
    (base / "browser.txt").write_text(browser_text, encoding="utf-8")
    assert browser.returncode == 0, browser_text
    old = orchestrator.status(ids["EnglishFlow"])["services"][0]["run_id"]
    assert orchestrator.restart(ids["EnglishFlow"], background=False)["status"] == "succeeded"
    assert orchestrator.status(ids["EnglishFlow"])["services"][0]["run_id"] != old
    for identity in ids.values():
        assert orchestrator.stop(identity, background=False)["status"] == "succeeded"
    assert control.poll() is None, "Unrelated owned control was affected"
    assert original_outputs() == before, "Existing application build outputs changed"
    report = {"status": "PASSED", "scope": "Two React/Vite frontends only; not two different stacks or backend readiness", "browser": json.loads(browser_text), "operations": orchestrator.operations(), "short_task": runner.get(check["id"]), "original_outputs_unchanged": True, "external_control_unaffected": True}
    (base / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
finally:
    orchestrator.close(); runner.close(); control.kill(); control.wait(timeout=5); control.close()
assert not runner.processes
print("PASS real two-frontends/readiness/browser/logs/short-task nonstarvation/restart/stop/port conflict/output preservation/control; retained:", base)
