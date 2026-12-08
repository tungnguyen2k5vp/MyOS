"""HSK source UI compiled with explicit esbuild options into NEW output, no project config."""
from pathlib import Path
import json,os,subprocess,sys,uuid,hashlib,shutil
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from recipes import NO_DELETE
from build_safety import node_write_guard
root=Path(__file__).resolve().parents[1]
runtime=root/'tests'/'artifacts'/('hsk-final-'+uuid.uuid4().hex);runtime.mkdir()
source=Path('D:/ReactJS/LuyenThiHSK')
code=NO_DELETE+node_write_guard(runtime)+f"""
const path=await import('node:path'),fs=await import('node:fs/promises');
const root={json.dumps(str(source))},runtime={json.dumps(str(runtime))};
const esbuild=await import(new URL('file:///'+root.replaceAll('\\\\','/')+'/node_modules/esbuild/lib/main.js'));
await esbuild.build({{entryPoints:[root+'/src/main.tsx'],outdir:runtime+'/web',entryNames:'app',bundle:true,splitting:true,format:'esm',platform:'browser',jsx:'automatic',sourcemap:false,minify:false,define:{{'process.env.NODE_ENV':'"development"','import.meta.env':'{{}}'}},loader:{{'.woff': 'file','.woff2':'file','.png':'file','.jpg':'file','.svg':'file','.webp':'file','.md':'text'}}}});
await fs.writeFile(runtime+'/web/index.html','<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><link rel="stylesheet" href="/app.css"><div id="root"></div><script type="module" src="/app.js"></script></html>',{{flag:'wx'}});
console.log('HSK compiled explicit source into retained output');
"""
(runtime/'compile.mjs').write_text(code,encoding='utf-8')
def source_hashes():
    return {str(file.relative_to(source)): hashlib.sha256(file.read_bytes()).hexdigest() for folder in ('src','server','shared') for file in (source/folder).rglob('*') if file.is_file() and not file.is_symlink()}
original_hashes=source_hashes()
reuse=os.environ.get('HSK_FINAL_COMPILED_WEB')
if reuse:
    retained=Path(reuse).resolve(strict=True)
    assert retained.parent.parent == root/'tests'/'artifacts' and retained.parent.name.startswith('hsk-final-')
    (runtime/'web').mkdir()
    copied={}
    for file in retained.iterdir():
        assert file.is_file() and not file.is_symlink() and not file.is_junction()
        target=runtime/'web'/file.name
        shutil.copy2(file,target)
        copied[file.name]=hashlib.sha256(file.read_bytes()).hexdigest()
        assert copied[file.name] == hashlib.sha256(target.read_bytes()).hexdigest()
    (runtime/'reuse-manifest.json').write_text(json.dumps({'copied_from':str(retained),'sha256':copied,'source_hashes':original_hashes},indent=2),encoding='utf-8')
else:
    subprocess.run(['node',str(runtime/'compile.mjs')],cwd=source,check=True)
env={**os.environ,'HSK_FINAL_RUNTIME':str(runtime)}
subprocess.run(['node',str(root/'tests'/'check_hsk_history.mjs')],cwd=source,env=env,check=True)
assert source_hashes()==original_hashes,'HSK source changed during acceptance'
print('Retained HSK final evidence:',runtime)
