const assert=require('node:assert/strict'),fs=require('node:fs/promises'),path=require('node:path'),crypto=require('node:crypto');
const {chromium}=require('D:/ReactJS/EnglishFlow/node_modules/playwright');
(async()=>{
 const out=process.env.CHAIN_ARTIFACT,core=process.env.TUNGOS_URL,career=process.env.CHAIN_CAREER_URL,knowledge='http://127.0.0.1:15186',interview='http://127.0.0.1:15215';
 const browser=await chromium.launch({headless:true,executablePath:'C:/Program Files/Google/Chrome/Application/chrome.exe'});
 const context=await browser.newContext({viewport:{width:1440,height:1000},reducedMotion:'reduce'}),api=context.request,errors=[],blocked=[];
 await context.route('**/*',route=>{const u=new URL(route.request().url());if(u.hostname==='127.0.0.1')return route.continue();blocked.push(u.origin);return route.abort();});
 let coreCsrf,knowledgeCsrf,interviewCsrf,careerOwner;
 async function send(base,route,body,expected=200,method){
  const headers={};if(body!==undefined){headers.Origin=base;if(base===core&&coreCsrf)headers['X-TungOS-CSRF']=coreCsrf;if(base===knowledge&&knowledgeCsrf)headers['X-CSRF-Token']=knowledgeCsrf;if(base===interview&&interviewCsrf)headers['X-CSRF-Token']=interviewCsrf;if(base===career&&careerOwner)headers['X-Workspace-Owner']=careerOwner;}
  const response=await api.fetch(base+route,{method:method||(body===undefined?'GET':'POST'),headers,data:body,timeout:90000});
  assert.equal(response.status(),expected,route+' unexpected status');return expected===204?null:response.json();
 }
 async function screenshot(page,name){await page.evaluate(()=>document.activeElement?.blur());for(const width of [1440,390]){await page.setViewportSize({width,height:1000});await page.evaluate(()=>scrollTo(0,0));assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1),name+' overflow');await page.screenshot({path:path.join(out,name+'-'+width+'.png'),fullPage:true});}await page.setViewportSize({width:1440,height:1000});}
 try{
  for(let i=0;i<60;i++){try{const ready=await api.get(career+'/api/integrations/tungos/readiness',{timeout:2000});if(ready.ok())break;}catch{}if(i===59)throw Error('External strict Career15187 readiness unavailable');await new Promise(r=>setTimeout(r,500));}
  const session=await send(core,'/api/session',{pairing_secret:(await fs.readFile(path.join(process.env.TUNGOS_DATA_ROOT,'pairing-secret.txt'),'utf8')).trim()});coreCsrf=session.csrf;
  const projects=await send(core,'/api/projects'),careerProject=projects.find(p=>p.name==='VietCareer AI'),knowledgeProject=projects.find(p=>p.name==='AI Knowledge Assistant'),interviewProject=projects.find(p=>p.name==='Interview Practice');assert(careerProject&&knowledgeProject&&interviewProject);
  const signed=await send(career,'/api/auth/sign-up/email',{name:'SYNTHETIC Full Chain Candidate',email:crypto.randomUUID()+'@example.invalid',password:crypto.randomUUID()+'FullChain9'});careerOwner=signed.user.id;
  const claimId=crypto.randomUUID(),privateFact='CHAIN_PROFILE_FACT_PRIVATE_903152: SYNTHETIC React dashboard practice';
  const profileInput={displayName:'SYNTHETIC Full Chain Candidate',email:'',phone:'',location:'',headline:'SYNTHETIC React engineer',targetRole:'React Developer',workPreference:'',salaryExpectation:'',links:'',claims:[{id:claimId,kind:'experience',text:privateFact,source:'user_stated',confirmed:true}]};
  const p1=(await send(career,'/api/data',{action:'save_profile',profile:profileInput})).profile;
  const p2=(await send(career,'/api/data',{action:'save_profile',profile:{...profileInput,version:p1.version,headline:'SYNTHETIC React engineer reviewed version2'}})).profile;assert.equal(p2.version,p1.version+1);
  const quote='Build accessible React dashboards',gap='SYNTHETIC accessibility reasoning needs a practice example, not an unsupported CV claim.';
  let job=(await send(career,'/api/data',{action:'save_job',title:'SYNTHETIC Full Chain React Role',company:'SYNTHETIC Example Company',description:'CHAIN_JD_PRIVATE_BODY_643391. '+quote+'. Explain keyboard access and verify evidence. This is a synthetic test opening.'})).job;
  const cvPreview=await api.get(career+'/api/resume-preview?'+new URLSearchParams({job:job.id,version:String(p2.version)}),{timeout:90000});assert.equal(cvPreview.status(),200);assert((await cvPreview.text()).includes(privateFact),'Selected immutable CV version missing confirmed source fact');
  const assessment=await send(career,'/api/data',{action:'manual_assessment',jobId:job.id,profileVersion:p2.version,quote,claimIds:[claimId],notes:'SYNTHETIC owner assessment: the selected React claim is relevant, accessibility evidence is incomplete.',gaps:gap});
  const details=await send(career,'/api/jobs/'+job.id),evaluation=details.artifacts.find(a=>a.id===assessment.artifactId);assert(evaluation&&evaluation.profileVersion===p2.version);
  assert(evaluation.data.gaps.includes(gap)&&evaluation.data.score===null,'Source manual gap/no-score contract not persisted');
  console.log('CHAIN_PHASE actual Career JD/CV/manual assessment verified');
  job=(await send(career,'/api/data',{action:'update_job',id:job.id,version:job.version,status:'Preparing',notes:'SYNTHETIC learning followup for manual assessment '+assessment.artifactId+'; no application sent.'})).job;
  const careerGrant=await send(career,'/api/integrations/tungos/grants',{capabilities:['career.jobs.read','career.profiles.read','career.history.read','career.search'],expiresInHours:24});
  const careerConnection=await send(core,'/api/integrations',{project_id:careerProject.id,base_url:career,token:careerGrant.token});assert.equal(careerConnection.state,'CONNECTED');
  const careerMeta=(await send(core,'/api/integrations/'+careerConnection.id+'/metadata')).data;
  assert(careerMeta.jobs.some(j=>j.id===job.id));assert(careerMeta.profiles.some(p=>p.id===p2.id&&p.version===p2.version));
  const event=careerMeta.history.find(h=>h.jobId===job.id&&h.to==='Preparing');assert(event);
  console.log('CHAIN_PHASE Career owner grant/DPAPI metadata verified');
  knowledgeCsrf=(await send(knowledge,'/api/session/csrf')).token;
  await send(knowledge,'/api/session/register',{name:'SYNTHETIC Full Chain Knowledge Owner',email:crypto.randomUUID()+'@example.invalid',password:crypto.randomUUID()+'Knowledge9'},201);
  knowledgeCsrf=(await send(knowledge,'/api/session/csrf')).token;
  const upload=await api.post(knowledge+'/api/knowledge/documents',{headers:{'X-CSRF-Token':knowledgeCsrf,Origin:knowledge},multipart:{file:{name:'SYNTHETIC-full-chain-accessibility.txt',mimeType:'text/plain',buffer:Buffer.from('CHAIN_KNOWLEDGE_MATCH CHAIN_KNOWLEDGE_PRIVATE_TEXT_316877. Synthetic learning guide: explain keyboard focus order and verify a small accessibility example.')}}});assert.equal(upload.status(),201);
  let doc=await upload.json();for(let i=0;i<100&&!doc.activeVersion;i++){doc=await send(knowledge,'/api/knowledge/documents/'+doc.id);if(!doc.activeVersion)await new Promise(r=>setTimeout(r,200));}assert(doc.activeVersion);
  const knowledgeGrant=await send(knowledge,'/api/integrations/tungos/grants',{capabilities:['knowledge.search','knowledge.document.metadata.read','knowledge.document.source.read'],expiresInHours:24});
  const knowledgeConnection=await send(core,'/api/integrations',{project_id:knowledgeProject.id,base_url:knowledge,token:knowledgeGrant.token});assert.equal(knowledgeConnection.state,'CONNECTED');
  const searched=await send(core,'/api/integrations/'+knowledgeConnection.id+'/search?'+new URLSearchParams({q:'CHAIN_KNOWLEDGE_MATCH',limit:'10'}));assert(searched.data.items.some(hit=>hit.source.document===doc.id));
  const todo=await send(core,'/api/productivity',{kind:'todo',title:'SYNTHETIC learning: explain accessible UI evidence',content:'Practise one keyboard-focus example. Manual source assessment and source references remain in their owning apps.',project_id:interviewProject.id,tags:['learning','synthetic'],done:false});
  const refs=[{source:'career',type:'job',entity_id:job.id,integration_id:careerConnection.id},{source:'career',type:'profile',entity_id:p2.id,integration_id:careerConnection.id,version:p2.version},{source:'career',type:'history',entity_id:event.id,integration_id:careerConnection.id},{source:'knowledge',type:'document',entity_id:doc.id,integration_id:knowledgeConnection.id,version:doc.activeVersion}];
  const links=[];for(const to of refs){const link=await send(core,'/api/links',{from:{source:'core',type:'todo',entity_id:todo.id},to});const resolved=await send(core,'/api/links/'+link.id+'/resolve');assert.equal(resolved.to.state,'AVAILABLE');links.push(link.id);}
  console.log('CHAIN_PHASE specific Knowledge doc and four typed learning references verified');
  const jobUrl=career+'/?view=jobs&job='+job.id+'&artifact='+assessment.artifactId,knowledgeUrl=knowledge+'/api/knowledge/documents/'+doc.id+'/versions/'+doc.activeVersion+'/original';
  const original=await api.get(knowledgeUrl);assert.equal(original.status(),200);assert((await original.text()).includes('CHAIN_KNOWLEDGE_PRIVATE_TEXT_316877'));
  interviewCsrf=(await send(interview,'/api/auth/csrf')).token;
  await send(interview,'/api/auth/register',{displayName:'SYNTHETIC Full Chain Interview Owner',email:crypto.randomUUID()+'@example.invalid',password:crypto.randomUUID()+'Interview9'},201);
  interviewCsrf=(await send(interview,'/api/auth/csrf')).token;assert.equal((await send(interview,'/api/ai/status')).available,false);
  const interviewRefs={role:'SYNTHETIC React accessibility follow-up',jobUrl,knowledgeUrl};
  let practice=await send(interview,'/api/interviews',{id:crypto.randomUUID(),preset:'foundation',level:'junior',topics:['csharp'],language:'vi',minutes:15,mode:'offline',count:1,context:interviewRefs},201);const interviewId=practice.session.id;
  async function act(action,text=''){practice=await send(interview,'/api/interviews/'+interviewId+'/actions',{id:crypto.randomUUID(),revision:practice.revision,action,text});}
  await act('answer','SYNTHETIC learning answer: I would demonstrate keyboard order in a small example, record observed behavior and keep unsupported experience out of my CV.');
  if(practice.stage==='followup')await act('answer','SYNTHETIC follow-up: compare the observed result against a stated acceptance check.');
  assert.equal(practice.stage,'feedback');practice=await send(interview,'/api/interviews/'+interviewId+'/ratings/0',{rating:'partial'},200,'PUT');await act('next');assert.equal(practice.session.status,'completed');
  const reopened=await send(interview,'/api/interviews/'+interviewId);assert.deepEqual(reopened.context,interviewRefs);assert.equal(reopened.report[0].rating,'partial');assert(JSON.stringify(await send(interview,'/api/history?kind=interview')).toLowerCase().includes(interviewId.toLowerCase()));
  await send(core,'/api/productivity/'+todo.id,{...todo,url:interview+'/phong-van/'+interviewId,expected_version:todo.version});
  const overview=await send(core,'/api/overview');assert(overview.counts.learning_todos>=1);assert(overview.counts.entity_links>=4);assert.equal(overview.counts.connections,2);assert.equal(overview.counts.schedules_enabled,0);
  await fs.writeFile(path.join(out,'api-chain-result.json'),JSON.stringify({status:'PASS',career:{jobId:job.id,profileId:p2.id,profileVersion:p2.version,assessmentId:assessment.artifactId,historyEventId:event.id},knowledge:{documentId:doc.id,activeVersion:doc.activeVersion},todoId:todo.id,links,interview:{id:interviewId,context:interviewRefs,status:reopened.session.status},overview:overview.counts},null,2));
  console.log('CHAIN_PHASE Interview no-AI answer/history and core dashboard verified');
  const sourcePage=await context.newPage();sourcePage.setDefaultTimeout(30000);sourcePage.on('pageerror',e=>errors.push(e.message));await sourcePage.goto(jobUrl,{waitUntil:'domcontentloaded',timeout:60000});await sourcePage.getByRole('heading',{name:job.title,exact:true}).waitFor();await sourcePage.getByRole('button',{name:'Độ phù hợp',exact:true}).click();await sourcePage.getByRole('heading',{name:'Đối chiếu do bạn nhập',exact:true}).waitFor();await screenshot(sourcePage,'career-specific-assessment');
  const interviewPage=await context.newPage();interviewPage.setDefaultTimeout(20000);interviewPage.on('pageerror',e=>errors.push(e.message));await interviewPage.goto(interview+'/phong-van/'+interviewId);await interviewPage.getByRole('heading',{name:'Báo cáo phỏng vấn',exact:true}).waitFor();assert.equal(await interviewPage.getByRole('link',{name:'Mở JD tại nguồn',exact:true}).getAttribute('href'),jobUrl);assert.equal(await interviewPage.getByRole('link',{name:'Mở tài liệu Knowledge',exact:true}).getAttribute('href'),knowledgeUrl);await screenshot(interviewPage,'interview-specific-history');
  const corePage=await context.newPage();corePage.setDefaultTimeout(20000);corePage.on('pageerror',e=>errors.push(e.message));await corePage.goto(core+'/#overview');await corePage.locator('#shell').waitFor({state:'visible'});await corePage.getByRole('heading',{name:'Không gian làm việc',exact:true}).waitFor();await screenshot(corePage,'core-chain-overview');
  for(const link of links)assert.equal((await send(core,'/api/links/'+link+'/resolve')).to.state,'AVAILABLE');
  assert.deepEqual(errors,[]);assert.deepEqual(blocked,[]);
  const result={status:'PASS',kind:'actual source applications, isolated databases, synthetic owners/records only',career:{jobId:job.id,profileId:p2.id,profileVersion:p2.version,assessmentId:assessment.artifactId,historyEventId:event.id,ownerId:careerOwner},knowledge:{documentId:doc.id,activeVersion:doc.activeVersion},learningTodoId:todo.id,links,interview:{id:interviewId,context:interviewRefs,status:reopened.session.status},overview:overview.counts,checks:['actual Next JD→immutable CVversion→manual assessment/gap','owner grants→DPAPI source metadata','learning todo typed specific job/profile/history/document references','specific original Knowledge source accessible only in source app','Interview no-AI answer/manual rating/history with exact source URLs','core overview real learning/link/connection counts','desktop/mobile source/history/dashboard renders','no external requests/no personal grants/no applications sent']};
  await fs.writeFile(path.join(out,'chain-result.json'),JSON.stringify(result,null,2));console.log('PASS actual full specific career chain '+out);
 }catch(error){await fs.writeFile(path.join(out,'failure.json'),JSON.stringify({message:error.message,errors,blocked},null,2));throw error;}finally{await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1});
