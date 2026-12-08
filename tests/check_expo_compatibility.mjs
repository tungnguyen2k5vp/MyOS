// Runs installed Expo content validator/applier on memory-only SQLite, no mobile/user DB.
import assert from 'node:assert/strict';
import {DatabaseSync} from 'node:sqlite';
import {createHash} from 'node:crypto';
import {parseRemoteContentManifest,applyVerifiedContentPack} from 'file:///D:/ReactJS/HocTiengTrungApp/src/services/content/content-delivery.ts';
import {grammarPackApplier} from 'file:///D:/ReactJS/HocTiengTrungApp/src/services/content/grammar-pack-applier.ts';
import {migrationSql,migrationV23Sql,migrationV26Sql,migrationV27Sql} from 'file:///D:/ReactJS/HocTiengTrungApp/src/db/schema.ts';
const sqlite=new DatabaseSync(':memory:');sqlite.exec(migrationSql);sqlite.exec(migrationV23Sql);sqlite.exec(migrationV26Sql);sqlite.exec(migrationV27Sql);
const db={runAsync:async(sql,...values)=>sqlite.prepare(sql).run(...values),withTransactionAsync:async callback=>{sqlite.exec('BEGIN');try{await callback();sqlite.exec('COMMIT');}catch(error){sqlite.exec('ROLLBACK');throw error;}}};
const grammar={id:'tungos_fixture_grammar',title:'TECHNICAL FIXTURE',pattern:'A 是 B',explanationVi:'Authored technical grammar fixture.',hskLevel:'1',difficulty:1,sentences:[]};
const payload={operations:[{operation:'UPSERT',grammar}]};const bytes=new TextEncoder().encode(JSON.stringify(payload)),hash=createHash('sha256').update(bytes).digest('hex');const pack={id:'tungos-fixture-grammar',type:'GRAMMAR',version:1,checksum:'sha256:'+hash,size:bytes.length,url:'https://example.invalid/never-fetched.json'};
assert.equal(parseRemoteContentManifest({version:1,packs:[pack]}).packs.length,1);
await applyVerifiedContentPack(db,pack,bytes,'1.0.0',async()=>hash,grammarPackApplier);
sqlite.prepare('INSERT INTO grammar_progress VALUES(?,?,?,?,?)').run(grammar.id,7,5,'2026-12-08T00:00:00Z','2026-12-08T00:00:00Z');const before=sqlite.prepare('SELECT * FROM grammar_progress').all();
const revised={operations:[{operation:'UPSERT',grammar:{...grammar,explanationVi:'Authored technical revision two.'}}]},v2=new TextEncoder().encode(JSON.stringify(revised)),h2=createHash('sha256').update(v2).digest('hex');await applyVerifiedContentPack(db,{...pack,version:2,size:v2.length,checksum:'sha256:'+h2},v2,'1.0.0',async()=>h2,grammarPackApplier);assert.deepEqual(sqlite.prepare('SELECT * FROM grammar_progress').all(),before);
assert.throws(()=>parseRemoteContentManifest({version:1,packs:[{...pack,type:'HSK_SERVER_V1'}]}));assert.throws(()=>parseRemoteContentManifest({version:1,packs:[{...pack,url:'file:///D:/private.sqlite'}]}));await assert.rejects(()=>applyVerifiedContentPack(db,pack,bytes,'1.0.0',async()=> '0'.repeat(64),grammarPackApplier));assert.deepEqual(sqlite.prepare('SELECT * FROM grammar_progress').all(),before);sqlite.close();console.log('PASS existing Expo57 grammar pack compatibility/versioned content preserves grammar progress; HSK_SERVER_V1 and file URL/checksum rejected. No browser/emulator/device claim.');
