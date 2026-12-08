"""Prepare NEW empty synthetic DB + explicit small source-worker bundle; no service ownership."""
import json,os,subprocess,sys
from pathlib import Path
from uuid import uuid4
root=Path(__file__).resolve().parents[1];workspace=root.parent
base=root/'tests/artifacts/final-build-orchestrator'/('career-worker-'+uuid4().hex);base.mkdir(parents=True)
script=base/'prepare.mjs'
script.write_text(r'''import fs from 'node:fs/promises';import path from 'node:path';import{createRequire,isBuiltin}from'node:module';import{pathToFileURL}from'node:url';import{createHash,randomUUID}from'node:crypto';
const source='D:/ReactJS/VietCareer AI/product',out=process.argv[2],require=createRequire(source+'/package.json'),esbuild=require('esbuild'),external=new Set();
const result=await esbuild.build({entryPoints:[source+'/scripts/worker.ts'],absWorkingDir:source,bundle:true,platform:'node',format:'esm',target:'node24',write:false,metafile:true,packages:'external',plugins:[{name:'fixed-native-package-paths',setup(build){build.onLoad({filter:/\.ts$/},async args=>({contents:(await fs.readFile(args.path,'utf8')).replaceAll('import.meta.url',JSON.stringify(pathToFileURL(args.path).href)),loader:'ts'}));build.onResolve({filter:/^[^./]/},args=>{if(args.kind==='entry-point'||path.isAbsolute(args.path))return;if(isBuiltin(args.path))return{path:args.path,external:true};const resolved=args.path==='pg'?source+'/node_modules/pg/esm/index.mjs':require.resolve(args.path);external.add(resolved);return{path:pathToFileURL(resolved).href,external:true};});}}]});
const raw=result.outputFiles[0].contents;await fs.writeFile(out+'/worker.mjs',raw,{flag:'wx'});const pins={};
for(const file of [...Object.keys(result.metafile.inputs).map(p=>path.resolve(source,p)),...external,source+'/package.json',source+'/package-lock.json'])pins[file]=createHash('sha256').update(await fs.readFile(file)).digest('hex');
const credentials=JSON.parse(await fs.readFile('D:/ReactJS/.tungos-test/postgres-2457798ec24b4267a1cf9a2960a86181/credentials.json','utf8'));
const pg=require('pg'),admin=new pg.Client({host:'127.0.0.1',port:56600,user:credentials.admin,password:credentials.adminPassword,database:'postgres',connectionTimeoutMillis:3000});await admin.connect();
const actual=(await admin.query('SHOW data_directory')).rows[0].data_directory;if(actual.replaceAll('\\','/').toLowerCase()!==credentials.cluster.replaceAll('\\','/').toLowerCase())throw Error('cluster identity');
const database='career_test_'+randomUUID().replaceAll('-','');if(!/^[A-Za-z_][A-Za-z0-9_]*$/.test(credentials.careerUser))throw Error('role');await admin.query('CREATE DATABASE '+database+' OWNER '+credentials.careerUser);await admin.end();
await fs.writeFile(out+'/database-reservation.json',JSON.stringify({database,purpose:'New empty Career worker fixture; retain after any failure'}),{flag:'wx'});
const db=new pg.Client({host:'127.0.0.1',port:56600,user:credentials.careerUser,password:credentials.careerPassword,database,connectionTimeoutMillis:3000});await db.connect();await db.query('BEGIN');
const migrations=(await fs.readdir(source+'/migrations')).filter(n=>/^\d+_.+\.sql$/.test(n)).sort();for(const name of migrations){const sql=(await fs.readFile(source+'/migrations/'+name,'utf8')).replace(/^\uFEFF/,'');if(/^\s*(DELETE|TRUNCATE|DROP TABLE|DROP DATABASE)\b/im.test(sql))throw Error('destructive migration');await db.query(sql);pins[source+'/migrations/'+name]=createHash('sha256').update(await fs.readFile(source+'/migrations/'+name)).digest('hex');}await db.query('COMMIT');
const count=(await db.query("SELECT count(*)::int AS n FROM task_run")).rows[0].n;if(count!==0)throw Error('fixture not empty');await db.end();
await fs.writeFile(out+'/worker-fixture.json',JSON.stringify({purpose:'TungOS isolated Career worker fixture ONLY',database,bundle_sha256:createHash('sha256').update(raw).digest('hex'),pins,migrations,scope:'Actual source worker idle startup only; NEW empty DB, no providers/tasks/native child parsing requested'},null,2),{flag:'wx'});console.log('PREPARED actual worker bundle + NEW empty synthetic database');
''',encoding='utf-8')
result=subprocess.run(['node',str(script),str(base)],cwd=workspace/'VietCareer AI/product',capture_output=True,text=True,encoding='utf-8',timeout=45)
(base/'prepare.log').write_text(result.stdout+result.stderr,encoding='utf-8');print(result.stdout);print('Retained worker fixture:',base);assert result.returncode==0,result.stderr

