"""Node recipe deletion guard; retained sentinel and report."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from recipes import NO_DELETE

base = Path(__file__).resolve().parent / "artifacts" / "deep-orchestrator-20261208" / ("guard-" + uuid4().hex)
base.mkdir(parents=True)
sentinel = base / "preserve.txt"
sentinel.write_bytes(b"Guarded retained data")
before = hashlib.sha256(sentinel.read_bytes()).hexdigest()
code = NO_DELETE + """
const path=process.argv[1],fs=(await import('node:fs')).default,p=(await import('node:fs/promises')).default;
let denied=0;
for(const method of ['unlink','rm','rmdir']){
  try{fs[method+'Sync'](path);}catch(e){if(e.code!=='TUNGOS_NO_DELETE')throw e;denied++;}
  try{await p[method](path);}catch(e){if(e.code!=='TUNGOS_NO_DELETE')throw e;denied++;}
  await new Promise((resolve,reject)=>fs[method](path,e=>{if(e?.code==='TUNGOS_NO_DELETE'){denied++;resolve();}else reject(e||new Error('Delete allowed'));}));
}
await p.rm(path+'-missing',{force:true});
if(denied!==9)throw new Error('Incomplete deletion guard');
console.log(JSON.stringify({denied,forcedMissing:'no-op'}));
"""
result = subprocess.run([shutil.which("node"), "--input-type=module", "-e", code, str(sentinel)], capture_output=True, text=True, timeout=10)
assert result.returncode == 0, result.stderr
assert hashlib.sha256(sentinel.read_bytes()).hexdigest() == before
(base / "result.json").write_text(result.stdout, encoding="utf-8")
print("PASS Node sync/callback/promise deletion denied, sentinel unchanged:", base)
