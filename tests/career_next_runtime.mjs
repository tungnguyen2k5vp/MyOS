// Full Next custom server; fresh isolated snapshot/output, strict no-deletion guard.
import assert from 'node:assert/strict';
import fs from 'node:fs';
import promises from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createRequire, syncBuiltinESMExports } from 'node:module';
import { randomBytes, randomUUID } from 'node:crypto';
import { createServer } from 'node:http';

const workspace = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const base = path.join(workspace,'TungOS/tests/artifacts/deep-career-20261208');
const manifest = JSON.parse(await promises.readFile(path.join(base,'manifest.json'),'utf8'));
process.chdir(manifest.app);
const credentials = JSON.parse(await promises.readFile(path.join(workspace,'.tungos-test/postgres-2457798ec24b4267a1cf9a2960a86181/credentials.json'),'utf8'));
assert.match(manifest.database,/^career_test_[a-f0-9]+$/);
for (const key of Object.keys(process.env)) if (/(TOKEN|PASSWORD|SECRET|API_?KEY|CREDENTIAL|DATABASE_URL|AI_|RESEND|CHATGPT|CAREERVIET)/i.test(key)) delete process.env[key];
const connection = new URL('postgresql://127.0.0.1:56600');
connection.username=credentials.careerUser; connection.password=credentials.careerPassword; connection.pathname='/'+manifest.database;
Object.assign(process.env,{DATABASE_URL:connection.href,BETTER_AUTH_SECRET:randomBytes(48).toString('hex'),BETTER_AUTH_URL:'http://127.0.0.1:15187',SIGNUP_MODE:'open',VC_TEST_DATABASE:'1',CHATGPT_PLAN_ENABLED:'0',CAREERVIET_ENABLED:'0',NEXT_TELEMETRY_DISABLED:'1',NODE_ENV:'development'});
const output = '.next-isolated-' + randomUUID();
process.env.TUNGOS_R5_DIST_DIR=output;
const dist = path.join(manifest.app,output);
assert(!fs.existsSync(dist));
// Check native requests before any destructive operation; nonexistent-target calls retain native ENOENT behavior.
function refuseExisting(target) {
  let exists = false;
  try { fs.lstatSync(target); exists = true; } catch (error) { if (error.code !== 'ENOENT') throw error; }
  if (exists) {
    fs.appendFileSync(path.join(base,'deletion-blocked.log'),'Blocked existing target deletion: '+String(target)+'\n');
    throw new Error('R5_NO_DELETE: runtime attempted existing-file deletion; stopped safely.');
  }
}
for (const name of ['unlinkSync','rmdirSync','rmSync']) {
  const original=fs[name]; fs[name]=function(target,...args){refuseExisting(target);return original.call(fs,target,...args);};
}
for (const name of ['unlink','rmdir','rm']) {
  const original=fs[name]; fs[name]=function(target,...args){try{refuseExisting(target);}catch(error){const callback=args.at(-1);if(typeof callback==='function'){callback(error);return;}throw error;}return original.call(fs,target,...args);};
  const originalPromise=promises[name];promises[name]=async function(target,...args){refuseExisting(target);return originalPromise.call(promises,target,...args);};
}
syncBuiltinESMExports();
const require=createRequire(path.join(manifest.app,'package.json'));
const HotReloader=require('next/dist/server/dev/hot-reloader-webpack').default;
// ponytail: unique empty output has no stale build to clean; existing-file deletion remains guarded everywhere.
HotReloader.prototype.clean=async function(){const target=path.resolve(this.dir,this.config.distDir);assert(target===dist||target===path.join(dist,'dev'),'Unexpected stale-output target: '+target);};
const next=require('next');
const app=next({dev:true,dir:manifest.app,webpack:true,hostname:'127.0.0.1',port:15187,conf:{agentRules:false,devIndicators:false,distDir:output,serverExternalPackages:['pg','playwright','pdfjs-dist'],experimental:{proxyClientMaxBodySize:'6mb'},webpack(config){config.cache=false;config.output.clean=false;return config;}}});
await app.prepare();
const handle=app.getRequestHandler();
const server=createServer((req,res)=>handle(req,res));
await new Promise(resolve=>server.listen(15187,'127.0.0.1',resolve));
console.log('R5_NEXT_READY http://127.0.0.1:15187');
process.on('SIGTERM',()=>{server.close();void app.close();});
