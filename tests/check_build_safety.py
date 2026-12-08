"""Common guard boundaries; retained fixtures, no cleanup/default application build."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from uuid import uuid4
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_safety import node_write_guard, writable_runtime
from recipes import NO_DELETE

base = Path(__file__).parent / "artifacts" / "final-build-orchestrator" / ("guard-" + str(uuid4()))
base.mkdir(parents=True)
source = base / "source"; source.mkdir()
sentinel = source / "dist.js"; sentinel.write_text("Retain original source/output", encoding="utf-8")
before = hashlib.sha256(sentinel.read_bytes()).hexdigest()
runtime = writable_runtime(base / "runtime", base); runtime.mkdir()
hardlink = runtime / "hardlinked.js"; os.link(sentinel, hardlink)
outside = base / "outside"; outside.mkdir()
link = runtime / "junction"
if os.name == "nt":
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link.absolute()), str(outside.absolute())], check=True, capture_output=True)
else:
    link.symlink_to(outside, target_is_directory=True)
for target in (source, base / ".." / "escape", link / "output"):
    try: writable_runtime(target, base)
    except ValueError: pass
    else: raise AssertionError("Unsafe/existing output accepted")
code = NO_DELETE + node_write_guard(runtime) + "const paths=" + json.dumps({"runtime":str(runtime.absolute()),"source":str(sentinel.absolute()),"hardlink":str(hardlink.absolute()),"junction":str((link/'bad.js').absolute())}) + r""";
const fs=await import('node:fs/promises');const sync=await import('node:fs');
await fs.writeFile(paths.runtime+'/valid-build.js','export const answer=42;',{flag:'wx'});
const actions=[()=>fs.writeFile(paths.source,'BAD'),()=>fs.appendFile(paths.source,'BAD'),()=>fs.writeFile(paths.hardlink,'BAD'),()=>fs.writeFile(paths.junction,'BAD'),()=>fs.rename(paths.source,paths.runtime+'/stolen'),()=>fs.rm(paths.source),()=>fs.unlink(paths.source),()=>fs.open(paths.source,'r+'),()=>fs.symlink(paths.source,paths.runtime+'/new-link'),()=>fs.mkdtemp(paths.source+'-temp'),async()=>{(await import('node:child_process')).execSync('unused-cleanup-command');},async()=>{const file=await fs.open(paths.source,'r');try{await file.chmod(0o600);}finally{await file.close();}}];
for(const action of actions){let rejected=false;try{await action();}catch(error){if(!/TUNGOS_(WRITE_DENIED|NO_DELETE)/.test(error.message))throw error;rejected=true;}if(!rejected)throw Error('Unsafe action accepted');}
console.log('PASS legal build output + 12 denied source/cleanup/link/descriptor/child operations');
"""
result = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True, encoding="utf-8")
assert result.returncode == 0, result.stderr
assert hashlib.sha256(sentinel.read_bytes()).hexdigest() == before
assert not list(outside.iterdir())
assert (runtime / "valid-build.js").read_text() == "export const answer=42;"
(base / "result.json").write_text(json.dumps({"status":"PASSED","source_sha256":before,"denied_operations":12,"native_addon_sandbox":False},indent=2),encoding="utf-8")
print(result.stdout.strip()); print("Retained:",base)
