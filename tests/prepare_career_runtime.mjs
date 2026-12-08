// Explicit isolated R5 runtime. No app .env, user files, dependency install or deletion.
import assert from 'node:assert/strict';
import fs from 'node:fs/promises';
import { constants } from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { randomUUID } from 'node:crypto';

const workspace = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const source = path.join(workspace, 'VietCareer AI/product');
const base = path.join(workspace, 'TungOS/tests/artifacts/deep-career-20261208');
await fs.mkdir(base); // Exclusive sprint runtime: rerunning must not overwrite a prior snapshot.
const app = path.join(base, 'application');
await fs.mkdir(app);
const hashes = {};
const { createHash } = await import('node:crypto');
async function copy(relative) {
  const original = path.join(source, relative), destination = path.join(app, relative);
  const info = await fs.lstat(original);
  assert(!info.isSymbolicLink(), 'Source snapshot refuses links');
  if (info.isDirectory()) {
    await fs.mkdir(destination);
    for (const name of await fs.readdir(original)) await copy(path.join(relative, name));
  } else {
    assert(info.isFile() && info.size < 8 * 1024 * 1024);
    await fs.copyFile(original, destination, constants.COPYFILE_EXCL);
    hashes[relative] = createHash('sha256').update(await fs.readFile(original)).digest('hex');
  }
}
for (const relative of ['src', 'package.json', 'tsconfig.json', 'next-env.d.ts']) await copy(relative);
await fs.symlink(path.join(source, 'node_modules'), path.join(app, 'node_modules'), 'junction');
await fs.symlink(path.join(source, '../node_modules'), path.join(base, 'node_modules'), 'junction');
const selected = ['posting-guard.mjs', 'providers/careerviet.mjs', 'providers/_html-to-text.mjs', 'providers/_ip-guard.mjs'];
const visited = new Set();
while (selected.length) {
  const relative = selected.pop(); if (visited.has(relative)) continue; visited.add(relative);
  const original = path.join(source, '..', relative), destination = path.join(base, relative);
  assert(original.startsWith(path.resolve(source,'..') + path.sep));
  const info = await fs.lstat(original); assert(info.isFile() && !info.isSymbolicLink() && info.size < 2_000_000);
  await fs.mkdir(path.dirname(destination), {recursive:true}); await fs.copyFile(original, destination, constants.COPYFILE_EXCL);
  const text=await fs.readFile(original,'utf8');
  for (const [,dependency] of text.matchAll(/(?:from\s*|import\s*)['"](\.[^'"]+)['"]/g)) selected.push(path.relative(path.resolve(source,'..'),path.resolve(path.dirname(original),dependency)));
}
await fs.writeFile(path.join(app,'next.config.mjs'),`export default {agentRules:false,devIndicators:false,distDir:process.env.TUNGOS_R5_DIST_DIR,serverExternalPackages:['pg','playwright','pdfjs-dist'],experimental:{proxyClientMaxBodySize:'6mb'},webpack(config){config.cache=false;config.output.clean=false;return config;}};`,{flag:'wx'});
const credentialPath = path.join(workspace, '.tungos-test/postgres-2457798ec24b4267a1cf9a2960a86181/credentials.json');
const credentials = JSON.parse(await fs.readFile(credentialPath, 'utf8'));
assert.equal(credentials.port, 56600);
const { default: pg } = await import(pathToFileURL(path.join(source, 'node_modules/pg/lib/index.js')));
const admin = new pg.Client({ host:'127.0.0.1', port:56600, user:credentials.admin, password:credentials.adminPassword, database:'postgres' });
await admin.connect();
const actual = (await admin.query('SHOW data_directory')).rows[0].data_directory;
assert.equal(actual.replaceAll('\\','/').toLowerCase(), path.join(workspace,'.tungos-test/postgres-2457798ec24b4267a1cf9a2960a86181/cluster').replaceAll('\\','/').toLowerCase());
const database = 'career_test_' + randomUUID().replaceAll('-','');
assert.match(credentials.careerUser, /^[A-Za-z_][A-Za-z0-9_]*$/);
await admin.query(`CREATE DATABASE ${database} OWNER ${credentials.careerUser}`);
await admin.end();
await fs.writeFile(path.join(base,'database-reservation.json'),JSON.stringify({database,scope:'Fresh isolated R5 database; retain and resume this database if schema validation fails.'},null,2),{flag:'wx'});
const setup = new pg.Client({ host:'127.0.0.1', port:56600, user:credentials.careerUser, password:credentials.careerPassword, database });
await setup.connect();
const migrations = (await fs.readdir(path.join(source,'migrations'))).filter(file=>/^\d+_.+\.sql$/.test(file)).sort();
await setup.query('BEGIN');
for (const file of migrations) {
  const sql = (await fs.readFile(path.join(source,'migrations',file),'utf8')).replace(/^\uFEFF/,'');
  assert(!/^\s*(DELETE|TRUNCATE|DROP TABLE|DROP DATABASE)\b/im.test(sql));
  await setup.query(sql);
}
await setup.query('COMMIT');
await setup.end();
await fs.writeFile(path.join(base,'manifest.json'),JSON.stringify({source,app,database,dataDirectory:actual,migrations,sourceHashes:hashes,port:15187,scope:'One isolated synthetic database and source snapshot; no credentials stored.'},null,2),{flag:'wx'});
console.log(JSON.stringify({status:'PREPARED',base,database,sourceFiles:Object.keys(hashes).length}));
