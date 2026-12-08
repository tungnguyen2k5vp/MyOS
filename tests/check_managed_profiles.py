"""Explicit opt-in real Node/.NET/PostgreSQL acceptance; reserved synthetic cluster/DB only."""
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
from runner import Runner
from orchestrator import Orchestrator
from windows_process import OwnedProcess
import managed_profiles

workspace = Path(__file__).resolve().parents[2]
base = Path(__file__).parent / "artifacts/final-build-orchestrator" / ("acceptance-" + str(uuid4()))
registry = Registry(base / "data", workspace)
roots = [workspace / "AI Knowledge Assistant", workspace / "EnglishFlow"]
registry.register([inspect_project(root, workspace) for root in roots])
ids = {project["name"]:project["id"] for project in registry.projects()}
managed_profiles.configure_test(registry.data_root, workspace,
    workspace / ".tungos-test/postgres-2457798ec24b4267a1cf9a2960a86181",
    workspace / ".tungos-test/knowledge-grants-runtime-cd4166e5b9dd4c5c9b5ca6f84c974ee2",
    workspace / ".tungos-test/knowledge-grants-build-41e4fb6a84c64de1bef3b51432cc1134/bin/KnowledgeAssistant/debug")
runner = Runner(registry.data_root,[workspace]); orchestration = Orchestrator(registry,runner)
knowledge = ids["AI Knowledge Assistant"]
config = managed_profiles.config(roots[0],registry.data_root)
pins_before = config["pins"]
control = OwnedProcess([sys.executable,"-I","-c","import time;time.sleep(150)"],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,shell=False,creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
checks = []
try:
    with socket.socket() as occupied:
        occupied.bind(("127.0.0.1",56600));occupied.listen()
        conflict = orchestration.start(knowledge,background=False)
        assert conflict["status"] == "failed" and not conflict["rolled_back"]
        assert occupied.getsockname()[1] == 56600
    checks.append("external database listener never adopted or stopped")
    with socket.socket() as occupied:
        occupied.bind(("127.0.0.1",15186));occupied.listen()
        failed = orchestration.start(knowledge,background=False)
        assert failed["status"] == "failed" and len(failed["rolled_back"]) == 1
        assert all(run["status"] not in {"queued","running"} for run in runner.services())
    checks.append("backend port conflict rolls back only newly owned database dependency")
    started = orchestration.start(knowledge,background=False)
    assert started["status"] == "succeeded",started
    frontend = orchestration.start(ids["EnglishFlow"],background=False)
    assert frontend["status"] == "succeeded",frontend
    check = runner.start(roots[1],"manifest.check");deadline=time.monotonic()+8
    while runner.get(check["id"])["status"] in {"queued","running"} and time.monotonic()<deadline:time.sleep(.05)
    assert runner.get(check["id"])["status"] == "succeeded"
    browser_code = r"""const {chromium}=require(process.argv[1]);(async()=>{const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});try{const context=await browser.newContext();const page=await context.newPage();const errors=[];page.on('pageerror',e=>errors.push(e.message));await page.goto('http://127.0.0.1:15182',{waitUntil:'domcontentloaded'});await page.waitForFunction(()=>document.querySelector('#root')?.innerText.length>100,null,{timeout:20000});await page.screenshot({path:process.argv[2]+'/english.png'});await page.goto('http://127.0.0.1:15186',{waitUntil:'domcontentloaded'});await page.evaluate(async()=>{const token=(await(await fetch('/api/session/csrf')).json()).token;const response=await fetch('/api/session/register',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':token},body:JSON.stringify({name:'SYNTHETIC F2 managed owner',email:crypto.randomUUID()+'@example.test',password:crypto.randomUUID()+'Pass9'})});if(response.status!==201)throw Error('Synthetic register failed');const current=await fetch('/api/session/me');if(current.status!==200)throw Error('Managed DB-backed function failed');});await page.goto('http://127.0.0.1:15186/#library',{waitUntil:'domcontentloaded'});await page.reload({waitUntil:'domcontentloaded'});await page.locator('.library-section h2').waitFor({timeout:15000});await page.screenshot({path:process.argv[2]+'/knowledge.png'});if(errors.length)throw Error(JSON.stringify(errors));console.log(JSON.stringify({status:'PASSED',stacks:['Node React/Vite','ASP.NET .NET10'],database:'Owned PostgreSQL18 authenticated identity',function:'Synthetic owner registration + authenticated me persisted by actual backend',errors}));}finally{await browser.close();}})().catch(e=>{console.error(e);process.exitCode=1;});"""
    browser = OwnedProcess(["node","-e",browser_code,str(workspace / "EnglishFlow/node_modules/playwright"),str(base.resolve())],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,shell=False,creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try: output,_=browser.communicate(timeout=65)
    finally:
        if browser.poll() is None:browser.kill();browser.wait(timeout=5)
        browser.close()
    (base / "browser.log").write_bytes(output)
    assert browser.returncode == 0,output.decode("utf-8",errors="replace")
    checks.append("two actual app stacks, backend + owned authenticated PostgreSQL, real browser + DB-backed registration")
    assert orchestration.stop(knowledge,background=False)["status"] == "succeeded"
    assert orchestration.stop(ids["EnglishFlow"],background=False)["status"] == "succeeded"
    shared = runner.service_start(roots[0],"postgres.test");orchestration._wait(shared["id"],45)
    assert orchestration.start(knowledge,background=False)["status"] == "succeeded"
    assert orchestration.stop(knowledge,background=False)["status"] == "succeeded"
    assert runner.get(shared["id"])["status"] == "running", "Preexisting runner-owned shared dependency was stopped"
    runner.service_stop(shared["id"]);orchestration._wait(shared["id"],10,stopped=True)
    checks.append("preexisting shared dependency reused without ownership transfer or stop")
    assert control.poll() is None
    for filename,expected in pins_before.items():assert hashlib.sha256(Path(filename).read_bytes()).hexdigest()==expected,filename
    checks.append("reviewed binary/web assets hashes unchanged and unrelated control unaffected")
    report={"status":"PASSED","checks":checks,"browser":json.loads(output),"operations":orchestration.operations(),"nativePostgresScope":"Engine owns/manages its WAL and lockfiles; no claim of zero native file deletion.","noNativeCompilerSandbox":True}
    (base / "result.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
finally:
    for identity in ids.values():
        try:orchestration.stop(identity,background=False)
        except (ValueError,KeyError):pass
    orchestration.close();runner.close();control.kill();control.wait(timeout=5);control.close()
assert not runner.processes
reopened=Runner(registry.data_root,[workspace]);assert all(run["status"] not in {"queued","running"} for run in reopened.services());reopened.close()
print("PASS managed dependencies/ownership/rollback/shared DB/two stacks/browser/functions/source hashes/restart persistence; retained:",base)
