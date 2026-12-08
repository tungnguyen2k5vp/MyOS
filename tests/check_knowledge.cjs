// node tests/check_knowledge.cjs <new isolated cluster root>; retain all fixtures.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {spawn} = require('node:child_process');
const crypto = require('node:crypto');
const net = require('node:net');
const {once} = require('node:events');
const workspace=path.resolve(__dirname,'../..');
const root=path.resolve(process.argv[2]||'INVALID-ISOLATED-ROOT');
const webRoot=path.resolve(process.argv[3]||path.join(root,'web-build'));
assert(webRoot.startsWith(root+path.sep)&&fs.existsSync(path.join(webRoot,'index.html')),'Isolated static root required');
const run=path.join(root,'verification-'+crypto.randomUUID());fs.mkdirSync(run);
assert(root.startsWith(path.join(workspace,'.tungos-test','postgres-')));
const marker=JSON.parse(fs.readFileSync(path.join(root,'isolation.json'),'utf8'));
const secrets=JSON.parse(fs.readFileSync(path.join(root,'credentials.json'),'utf8'));
assert.equal(marker.purpose,'TungOS isolated integration test ONLY');
assert.equal(path.resolve(marker.cluster),path.join(root,'cluster'));
assert.equal(secrets.host,'127.0.0.1');
assert.match(secrets.knowledgeDatabase,/^knowledge_test_[a-f0-9]+$/);
const {Client}=require(path.join(workspace,'VietCareer AI/product/node_modules/pg/lib/index.js'));
const pause=(ms)=>new Promise(r=>setTimeout(r,ms));
let child;
async function start(port) {
  const reserve=net.createServer();reserve.listen(port,'127.0.0.1');await once(reserve,'listening');await new Promise(r=>reserve.close(r));
  const log=fs.openSync(path.join(root,'knowledge-'+Date.now()+'.log'),'ax');
  const env={...process.env,ConnectionStrings__Knowledge:`Host=127.0.0.1;Port=${secrets.port};Database=${secrets.knowledgeDatabase};Username=${secrets.knowledgeUser};Password=${secrets.knowledgePassword}`,
    ASPNETCORE_ENVIRONMENT:'Development',ASPNETCORE_URLS:`http://127.0.0.1:${port}`,Knowledge__KeyDirectory:path.join(root,'knowledge-keys'),
    Knowledge__WebRootPath:webRoot,Knowledge__ChatBaseUrl:'',Knowledge__ChatModel:'',Knowledge__ChatApiKey:'',
    Knowledge__EmbeddingBaseUrl:'',Knowledge__EmbeddingModel:'',Knowledge__EmbeddingApiKey:'',Knowledge__EmbeddingDimensions:'0',Knowledge__RequestsPerMinute:'1000'};
  child=spawn(path.join(root,'app/KnowledgeAssistant.exe'),[],{cwd:path.join(workspace,'AI Knowledge Assistant/server'),env,windowsHide:true,stdio:['ignore',log,log]});
  for(let i=0;i<100;i++){assert.equal(child.exitCode,null,'isolated app exited');try{if((await fetch(`http://127.0.0.1:${port}/api/health`)).ok)return;}catch{}await pause(100);}
  throw Error('isolated app readiness timed out');
}
async function stop(){if(child&&child.exitCode===null){const done=once(child,'exit');child.kill();await done;}child=null;}
class User {
  cookies=new Map();
  async req(route,{method='GET',body,status=200}={}){
    const headers={};
    if(method!=='GET'){const token=await this.req('/api/session/csrf');headers['X-CSRF-Token']=token.token;}
    headers.cookie=[...this.cookies].map(([k,v])=>`${k}=${v}`).join('; ');
    if(body&&!(body instanceof FormData)){headers['Content-Type']='application/json';body=JSON.stringify(body);}
    const r=await fetch(this.base+route,{method,headers,body});
    for(const raw of r.headers.getSetCookie()){const pair=raw.split(';')[0],idx=pair.indexOf('=');this.cookies.set(pair.slice(0,idx),pair.slice(idx+1));}
    assert.equal(r.status,status,`${method} ${route}: unexpected HTTP ${r.status}`);
    return r.headers.get('content-type')?.includes('application/octet-stream')?Buffer.from(await r.arrayBuffer()):r.json();
  }
  async upload(name,text,id,status=id?202:201){const form=new FormData();form.set('file',new Blob([text],{type:'text/plain'}),name);return this.req('/api/knowledge/documents'+(id?`/${id}/versions`:''),{method:'POST',body:form,status});}
  async ready(id,version=1){for(let i=0;i<100;i++){const doc=await this.req('/api/knowledge/documents/'+id);if(doc.state==='Ready'&&doc.activeVersion===version)return doc;assert.notEqual(doc.state,'Failed');await pause(100);}throw Error('index timeout');}
  search(id,query){return this.req('/api/knowledge/search?'+new URLSearchParams({scope:id,query,limit:'50'}));}
}
(async()=>{
  const admin=new Client({host:secrets.host,port:secrets.port,user:secrets.admin,password:secrets.adminPassword,database:'postgres'});await admin.connect();
  assert.equal(path.resolve((await admin.query('SHOW data_directory')).rows[0].data_directory),path.resolve(marker.cluster));await admin.end();
  const port=15089;await start(port);
  const a=new User(),b=new User();a.base=b.base=`http://127.0.0.1:${port}`;
  for(const [index,user] of [a,b].entries())await user.req('/api/session/register',{method:'POST',status:201,body:{name:'Fixture owner '+index,email:`tungos-${crypto.randomUUID()}@example.test`,password:crypto.randomUUID()}});
  assert.equal((await a.req('/api/knowledge/configuration')).chatConfigured,false);
  const original='# TungOS fixture\n\n'+Array.from({length:14},(_,i)=>`## Phần ${i+1}\nalphaRetention là mã kiểm chứng nguyên bản số ${i+1}.\n`+'Tài liệu tự biên soạn, không có dữ liệu cá nhân. '.repeat(35)).join('\n');
  const doc=await a.upload('fixture-search.md',original);await a.ready(doc.id);
  await a.upload('duplicate.md',original,undefined,409);
  let hits=await a.search(doc.id,'alphaRetention');assert(hits.length>=6);assert(hits.every(h=>h.source.version===1));
  assert.equal((await a.req(hits[0].originalUrl)).toString(),original);
  await b.req('/api/knowledge/search?'+new URLSearchParams({scope:doc.id,query:'alphaRetention'}),{status:404});
  await b.req(hits[0].originalUrl,{status:404});
  assert.equal((await b.req('/api/knowledge/documents/')).length,0);
  const updated='# Phiên bản mới\n\nbetaRetention là mã thay thế đã được cập nhật.\n';
  await a.upload('fixture-search.md',updated,doc.id);await a.ready(doc.id,2);
  assert.equal((await a.search(doc.id,'alphaRetention')).length,0);
  hits=await a.search(doc.id,'betaRetention');assert(hits.length>0&&hits.every(h=>h.source.version===2));
  assert.equal((await a.req(hits[0].originalUrl)).toString(),updated);
  await stop();await start(port);
  hits=await a.search(doc.id,'betaRetention');assert(hits.length>0&&hits[0].source.version===2);
  assert.equal((await a.req(hits[0].originalUrl)).toString(),updated);
  await b.req(hits[0].originalUrl,{status:404});
  const pw=require(path.join(workspace,'EnglishFlow/node_modules/playwright'));
  const browser=await pw.chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});
  const rendered=[];
  try{
    const context=await browser.newContext({viewport:{width:1440,height:1000}});const page=await context.newPage();
    const errors=[];page.on('pageerror',error=>errors.push(error.message));
    await page.goto(a.base+'/#library');await page.getByRole('button',{name:'Tạo tài khoản',exact:true}).click();
    await page.getByLabel('Tên hiển thị').fill('Browser fixture');await page.getByLabel('Email',{exact:true}).fill('browser-'+crypto.randomUUID()+'@example.test');
    await page.getByLabel('Mật khẩu',{exact:true}).fill(crypto.randomUUID());await page.getByRole('button',{name:'Tạo tài khoản',exact:true}).first().click();
    await page.getByRole('heading',{name:'Thư viện tài liệu',exact:true}).waitFor();
    await page.locator('input[type=file]').first().setInputFiles({name:'browser-fixture.md',mimeType:'text/markdown',buffer:Buffer.from(original)});
    await page.locator('.state-ready').waitFor({timeout:20000});
    await page.getByLabel('Từ khóa',{exact:true}).fill('alphaRetention');await page.getByRole('button',{name:'Tìm nội dung',exact:true}).click();
    await page.locator('.search-hit').first().waitFor();assert.equal(await page.locator('.search-hit').count(),5);
    assert(await page.locator('.search-hit mark').count()>0);assert(await page.getByText('Trang 1/',{exact:false}).count());
    await page.getByRole('button',{name:'Trang sau',exact:true}).click();assert(await page.getByText('Trang 2/',{exact:false}).count());
    const dl=page.waitForEvent('download');await page.getByRole('button',{name:'Mở bản gốc v1',exact:true}).first().click();const download=await dl;
    await download.saveAs(path.join(run,'browser-original.md'));assert.equal(fs.readFileSync(path.join(run,'browser-original.md'),'utf8'),original);
    for(const viewport of [{width:1440,height:1000},{width:360,height:800}]){
      await page.setViewportSize(viewport);await page.locator('.content-search').scrollIntoViewIfNeeded();
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),'Horizontal overflow');
      const file=path.join(run,`knowledge-${viewport.width}.png`);await page.screenshot({path:file,fullPage:true});rendered.push(file);
    }
    await page.getByLabel('Từ khóa',{exact:true}).fill('nomatchingfixtureword');await page.getByRole('button',{name:'Tìm nội dung',exact:true}).click();
    await page.getByText('0 đoạn phù hợp.',{exact:true}).waitFor();assert.deepEqual(errors,[]);
  }finally{await browser.close();}
  fs.writeFileSync(path.join(run,'knowledge-result.json'),JSON.stringify({status:'PASSED',fixture:true,port,document:doc.id,owners:2,providerConfigured:false,checks:['upload-index-search-original','duplicate409','owner-isolation-search-original','new-version-only','restart-persistence','browser-upload-search-highlight-pagination-original-empty-desktop-mobile'],rendered,retained:true},null,2),{flag:'wx'});
  await stop();console.log('PASSED Knowledge lifecycle and browser; isolated app stopped, PostgreSQL retained. Evidence:'+run);
})().catch(async(error)=>{await stop();console.error(error.name+': '+error.message);process.exitCode=1;});
