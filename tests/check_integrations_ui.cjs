const assert=require('node:assert/strict'),fs=require('node:fs/promises'),path=require('node:path');
const pw=require('D:/ReactJS/EnglishFlow/node_modules/playwright');
(async()=>{
 const browser=await pw.chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});
 const out=process.env.INTEGRATION_UI_ARTIFACT,source=process.env.KNOWLEDGE_URL,base=process.env.TUNGOS_URL,errors=[];
 try{
 const owner=await browser.newContext();const sourceApi=owner.request;
 const csrf=(await(await sourceApi.get(source+'/api/session/csrf')).json()).token;
 const signup=await sourceApi.post(source+'/api/session/register',{headers:{'X-CSRF-Token':csrf},data:{name:'Isolated core UI owner',email:crypto.randomUUID()+'@example.test',password:crypto.randomUUID()+'Password9'}});assert.equal(signup.status(),201);
 const authCsrf=(await(await sourceApi.get(source+'/api/session/csrf')).json()).token;
 const upload=await sourceApi.post(source+'/api/knowledge/documents',{headers:{'X-CSRF-Token':authCsrf},multipart:{file:{name:'core-ui-owner.txt',mimeType:'text/plain',buffer:Buffer.from('COREUIEVIDENCE synthetic authorized original content.')}}});assert.equal(upload.status(),201);const doc=await upload.json();
 for(let n=0;n<80;n++){const item=await(await sourceApi.get(source+'/api/knowledge/documents/'+doc.id)).json();if(item.activeVersion!==null)break;await new Promise(r=>setTimeout(r,250));}
 const grantResponse=await sourceApi.post(source+'/api/integrations/tungos/grants',{headers:{'X-CSRF-Token':authCsrf},data:{capabilities:['knowledge.search','knowledge.document.metadata.read','knowledge.document.source.read'],expiresInHours:24}});assert.equal(grantResponse.status(),200);const grant=await grantResponse.json();
 const context=await browser.newContext({viewport:{width:1440,height:1000},reducedMotion:'reduce',acceptDownloads:true}),page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));page.setDefaultTimeout(12000);
 await page.goto(base);await page.locator('#pairing').fill((await fs.readFile(path.join(process.env.TUNGOS_DATA_ROOT,'pairing-secret.txt'),'utf8')).trim());await page.locator('#login-form button').click();await page.locator('#shell').waitFor({state:'visible'});
 await page.goto(base+'/#integrations');await page.locator('#integration-url').fill(source);await page.locator('#integration-token').fill(grant.token);await page.locator('#content form').first().getByRole('button',{name:'Kết nối',exact:true}).click();await page.getByText('CONNECTED',{exact:true}).waitFor();assert.equal(await page.locator('#integration-token').inputValue(),'');
 assert.equal(await page.evaluate(t=>JSON.stringify({...localStorage,...sessionStorage}).includes(t),grant.token),false);
 await page.locator('[id^="knowledge-query-"]').fill('COREUIEVIDENCE');await page.getByRole('button',{name:'Tìm tài liệu',exact:true}).click();await page.getByText('COREUIEVIDENCE synthetic authorized original content.',{exact:true}).waitFor();
 const downloadPromise=page.waitForEvent('download');await page.getByRole('button',{name:'Mở đúng nguồn',exact:true}).click();const download=await downloadPromise;assert.equal(await download.failure(),null);const stream=await download.createReadStream();let content='';for await(const chunk of stream)content+=chunk.toString();assert(content.includes('COREUIEVIDENCE'));
 await page.screenshot({path:path.join(out,'integrations-desktop.png'),fullPage:true});await page.setViewportSize({width:390,height:844});assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth>innerWidth),false);await page.screenshot({path:path.join(out,'integrations-mobile.png'),fullPage:true});
 const revoke=await sourceApi.post(source+'/api/integrations/tungos/grants/'+grant.grant.id+'/revoke',{headers:{'X-CSRF-Token':authCsrf},data:{}});assert.equal(revoke.status(),204);
 await page.getByRole('button',{name:'Kiểm tra kết nối',exact:true}).click();await page.getByText('REVOKED',{exact:true}).waitFor();await page.locator('[id^="knowledge-query-"]').fill('COREUIEVIDENCE');await page.getByRole('button',{name:'Tìm tài liệu',exact:true}).click();await page.getByRole('heading',{name:'Không đọc được nguồn',exact:true}).waitFor();assert.equal(await page.getByRole('button',{name:'Mở đúng nguồn',exact:true}).count(),0);assert.deepEqual(errors,[]);
 const report={status:'passed',errors,checks:['source synthetic owner grant -> TungOS UI connect','search actual indexed fixture','download original with separate source capability','source revoke -> core blocked','no browser-storage token/token field cleared','desktop/mobile no overflow'],artifact:out};await fs.writeFile(path.join(out,'browser-check.json'),JSON.stringify(report,null,2));console.log(JSON.stringify(report,null,2));
 }finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
