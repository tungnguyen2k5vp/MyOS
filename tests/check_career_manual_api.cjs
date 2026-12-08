// Exact guarded source business path; synthetic owner only, no provider or queued AI jobs.
const assert=require('node:assert/strict'),fs=require('node:fs/promises'),path=require('node:path'),crypto=require('node:crypto');
const{request}=require('D:/ReactJS/EnglishFlow/node_modules/playwright');
(async()=>{const out=process.argv[2],base='http://127.0.0.1:15187',api=await request.newContext();let owner;try{
async function send(route,data){const r=await api.fetch(base+route,{method:data===undefined?'GET':'POST',headers:{Origin:base,...owner?{'X-Workspace-Owner':owner}:{}},data,timeout:60000});assert.equal(r.status(),200,route);return r.json();}
owner=(await send('/api/auth/sign-up/email',{name:'SYNTHETIC guarded API candidate',email:crypto.randomUUID()+'@example.invalid',password:crypto.randomUUID()+'Guarded9'})).user.id;
const claimId=crypto.randomUUID(),fact='SYNTHETIC source fact: authored React dashboard practice';
const profileInput={displayName:'SYNTHETIC API candidate',email:'',phone:'',location:'',headline:'React practice',targetRole:'React Developer',workPreference:'',salaryExpectation:'',links:'',claims:[{id:claimId,kind:'experience',text:fact,source:'user_stated',confirmed:true}]};
const profile=(await send('/api/data',{action:'save_profile',profile:profileInput})).profile;
const quote='Build accessible React dashboards';const job=(await send('/api/data',{action:'save_job',title:'SYNTHETIC guarded test role',company:'SYNTHETIC test company',description:quote+'. Explain keyboard access and verify evidence. This is a synthetic local fixture only.'})).job;
const assessment=await send('/api/data',{action:'manual_assessment',jobId:job.id,profileVersion:profile.version,quote,claimIds:[claimId],notes:'SYNTHETIC manual evaluation of the selected claim.',gaps:'SYNTHETIC missing keyboard example.'});
const details=await send('/api/jobs/'+job.id);assert(details.artifacts.some(a=>a.id===assessment.artifactId&&a.profileVersion===profile.version&&a.data.score===null));
await fs.writeFile(path.join(out,'manual-api-probe.json'),JSON.stringify({status:'PASSED',scope:'Actual guarded Next APIs with synthetic owner; no queued AI/native parser jobs',checks:['signup200','save_profile200','save_job200','manual_assessment200','persisted selected-version manual artifact with no fake AI score'],profileId:profile.id,profileVersion:profile.version,jobId:job.id,artifactId:assessment.artifactId},null,2),{flag:'wx'});console.log('PASS guarded source signup/profile/job/manual assessment');
}finally{await api.dispose();}})().catch(error=>{console.error(error);process.exitCode=1;});
