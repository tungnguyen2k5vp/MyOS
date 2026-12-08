"""Isolated Hub browser acceptance for automation/storage; all artifacts retained."""
from pathlib import Path
import json,os,subprocess,sys,threading,time
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server import Handler,Hub,ThreadingHTTPServer
from core import discover
base=Path(__file__).resolve().parent/'artifacts/final-automation-storage'/('browser-'+uuid4().hex)
workspace=base/'workspace';project=workspace/'fixture';project.mkdir(parents=True)
(project/'package.json').write_text('{}');(project/'.npmrc').write_text('cache=./fixture-cache\n//example.invalid/:_authToken=PRIVATE-FIXTURE-NEVER-READ\n')
server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.hub=Hub(workspace,base/'data');server.hub.registry.register(discover(workspace))
(server.hub.registry.data_root/'backups').mkdir();(server.hub.registry.data_root/'backups/retained-fixture.txt').write_text('retained metadata evidence')
calls=[];original=server.hub.operations._action
# Controlled synthetic safe action boundary; tests real persisted lease/cancel and API/UI wiring.
def action(name,target,deadline):
    calls.append(name)
    if name=='health':
        while not (base/'release-action').exists() and time.monotonic()<deadline:time.sleep(.05)
        return {'status':'ready','fixture_result':'safe action completed'}
    return original(name,target,deadline)
server.hub.operations._action=action
thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
script=base/'browser.cjs'
script.write_text(r'''const fs=require('node:fs/promises'),path=require('node:path'),assert=require('node:assert/strict');
const {chromium}=require('D:/ReactJS/EnglishFlow/node_modules/playwright');
(async()=>{const base=process.env.FIXTURE_URL,out=process.env.FIXTURE_OUT,browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'}),report={errors:[],checks:[],captures:[]};try{
const context=await browser.newContext({viewport:{width:1440,height:1000},reducedMotion:'reduce'}),page=await context.newPage();page.on('pageerror',error=>report.errors.push(error.message));page.setDefaultTimeout(7000);
await page.goto(base);await page.locator('#pairing').fill((await fs.readFile(path.join(process.env.FIXTURE_DATA,'pairing-secret.txt'),'utf8')).trim());await page.getByRole('button',{name:'Kết nối',exact:true}).click();await page.locator('#shell').waitFor({state:'visible'});
async function route(name){await page.goto(base+'/#'+name);await page.reload();await page.locator('#content[aria-busy="false"]').waitFor();await page.waitForFunction(()=>document.querySelector('#content').children.length>0);}
async function api(url,data){return page.evaluate(async({url,data})=>{const token=(await(await fetch('/api/session')).json()).csrf;const response=await fetch(url,{method:data===undefined?'GET':'POST',headers:{'Content-Type':'application/json','X-TungOS-CSRF':token},body:data===undefined?undefined:JSON.stringify(data)});return {status:response.status,value:await response.json()};},{url,data});}
async function capture(name){await page.evaluate(()=>{document.activeElement?.blur();window.scrollTo(0,0);});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false,name+' overflow');await page.screenshot({path:path.join(out,name+'.png'),fullPage:true});report.captures.push(name);}
await route('automation');const templates=(await api('/api/workflow-templates')).value;assert.equal(templates.length,8);assert(templates.every(t=>t.status==='READY'));
await page.locator('#workflow-template').selectOption('github-watch');assert(await page.getByRole('button',{name:'Lưu workflow từ mẫu',exact:true}).isDisabled());await page.locator('#workflow-template').selectOption('education-validation');assert(await page.getByRole('button',{name:'Lưu workflow từ mẫu',exact:true}).isDisabled());
await page.locator('#workflow-template').selectOption('daily-readiness');await page.getByRole('button',{name:'Lưu workflow từ mẫu',exact:true}).click();await page.getByRole('status').filter({hasText:'Đã lưu workflow, chưa thực thi'}).waitFor();
const workflows=(await api('/api/workflows')).value;assert.equal(workflows.length,1);assert.equal((await api('/api/workflow-runs')).value.length,0);assert.equal((await api('/api/schedules')).value.length,0);assert.equal((await api('/api/workflows/from-template',{template_id:'project-health',target_id:'missing'})).status,404);report.checks.push('Eight READY templates; missing radar/source disabled; create saves only without schedules or execution; invalid API target rejected');
await capture('automation-desktop');const run=(await api('/api/workflows/'+workflows[0].id+'/run',{})).value;await route('automation');await page.getByRole('button',{name:'Yêu cầu huỷ workflow',exact:true}).click();await fs.writeFile(path.join(out,'release-action'),'release synthetic safe boundary');await page.waitForTimeout(250);const trace=(await api('/api/workflow-runs')).value.find(r=>r.id===run.id);assert.equal(trace.status,'cancelled');assert.equal(trace.steps.length,1);assert.equal(trace.steps[0].result.fixture_result,'safe action completed');report.checks.push('Active safe action finishes; API/UI cancellation prevents next step and retains result');await capture('cancelled-desktop');
await route('disk');await page.getByRole('button',{name:'Lập đề xuất xem xét artifact',exact:true}).click();await page.getByText('Đề xuất chỉ để xem xét.',{exact:false}).waitFor();const proposal=(await api('/api/storage/cleanup-proposal')).value;assert.equal(proposal.deletion_allowed,false);assert(proposal.candidates.every(x=>!x.deletion_allowed));assert.equal((await api('/api/storage/cleanup/execute',{})).status,404);await capture('proposal-desktop');
await page.getByRole('button',{name:'Xem profile backup ứng dụng',exact:true}).click();await page.getByRole('heading',{name:'VietCareer',exact:true}).waitFor();assert.equal((await api('/api/storage/app-backups')).value.length,5);await capture('profiles-desktop');
await page.setViewportSize({width:390,height:844});await capture('profiles-mobile');await page.getByRole('button',{name:'Xem cache từ cấu hình runtime',exact:true}).click();await page.waitForTimeout(150);await capture('cache-mobile');const clipped=await page.evaluate(()=>[...document.querySelectorAll('#content section[aria-live] .entry-form p')].filter(p=>p.scrollWidth>p.clientWidth+1||p.getBoundingClientRect().right>p.parentElement.getBoundingClientRect().right-8).map(p=>p.textContent.slice(0,60)));assert.deepEqual(clipped,[],'Cache report internal clipping');await page.setViewportSize({width:1440,height:1000});await capture('cache-desktop');await page.setViewportSize({width:390,height:844});const caches=(await api('/api/storage/caches')).value;assert(caches.default_candidates.every(x=>x.scanned===false&&x.confirmed===false));assert(caches.workspace_config_metadata.some(x=>x.path.endsWith('.npmrc')&&x.contents_read===false));assert(!JSON.stringify(caches).includes('PRIVATE-FIXTURE'));report.checks.push('Cleanup metadata only, execution endpoint absent; five app profiles; cache defaults unconfirmed/unscanned; workspace config contents not read');
await route('automation');await capture('automation-mobile');assert.deepEqual(report.errors,[]);report.status='PASSED';await fs.writeFile(path.join(out,'browser-result.json'),JSON.stringify(report,null,2));console.log(JSON.stringify({status:report.status,captures:report.captures,checks:report.checks},null,2));
}finally{await browser.close();}})().catch(error=>{console.error(error);process.exitCode=1;});''',encoding='utf-8')
try:
    env={**os.environ,'FIXTURE_URL':'http://127.0.0.1:'+str(server.server_port),'FIXTURE_OUT':str(base),'FIXTURE_DATA':str(server.hub.registry.data_root)}
    result=subprocess.run(['node',str(script)],env=env,capture_output=True,text=True,encoding='utf-8',timeout=90)
    (base/'browser.log').write_text(result.stdout+result.stderr,encoding='utf-8')
    print(result.stdout);assert result.returncode==0,result.stderr
    assert calls==['health'],calls
    assert (server.hub.registry.data_root/'backups/retained-fixture.txt').read_text()=='retained metadata evidence'
    print('Retained isolated operations UI evidence:',base)
finally:
    (base/'release-action').write_text('finally release owned synthetic action')
    time.sleep(.1)
    server.shutdown();thread.join();server.hub.close();server.server_close()
