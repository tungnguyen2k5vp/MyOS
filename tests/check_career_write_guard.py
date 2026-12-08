"""Owned descriptor exception for Next retains outside/inherited descriptor denial."""
import json,os,subprocess,sys
from pathlib import Path
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from managed_profiles import career_write_guard
from recipes import NO_DELETE
base=Path(__file__).resolve().parent/'artifacts/final-build-orchestrator'/('career-fd-'+uuid4().hex);runtime=base/'runtime';runtime.mkdir(parents=True)
sentinel=base/'outside.txt';sentinel.write_text('PRESERVE');os.link(sentinel,runtime/'linked.txt')
code="const testfs=(await import('node:fs')).default;const inherited=testfs.openSync("+json.dumps(str(sentinel))+",'r+');\n"+NO_DELETE+career_write_guard(runtime)+"""
const assert=(await import('node:assert/strict')).default;const path=await import('node:path');
assert.throws(()=>testfs.writeSync(inherited,'BAD'),/unowned descriptor/);
assert.throws(()=>testfs.openSync(path.join(__writeRoot,'linked.txt'),'w'),/link/);
const target=path.join(__writeRoot,'owned.txt'),fd=testfs.openSync(target,'wx');testfs.writeSync(fd,'A');await new Promise((resolve,reject)=>testfs.write(fd,Buffer.from('B'),error=>error?reject(error):resolve()));testfs.closeSync(fd);assert.throws(()=>testfs.writeSync(fd,'BAD'),/unowned descriptor/);
const handle=await __writePromises.open(path.join(__writeRoot,'handle.txt'),'wx');await handle.write('C');await handle.close();
const read=testfs.openSync(target,'r');assert.throws(()=>testfs.writeSync(read,'BAD'),/unowned descriptor/);testfs.closeSync(read);testfs.closeSync(inherited);
assert.equal(testfs.readFileSync(target,'utf8'),'AB');console.log('PASS owned sync/callback/FileHandle writes, inherited/closed/read-only/hardlinked denial');
"""
script=runtime/'check.mjs';script.write_text(code,encoding='utf-8');result=subprocess.run(['node',str(script)],capture_output=True,text=True,timeout=15);(base/'result.log').write_text(result.stdout+result.stderr,encoding='utf-8');assert result.returncode==0,result.stderr;assert sentinel.read_text()=='PRESERVE';print(result.stdout.strip(),base)
