"""Write confinement for reviewed Node tools; not an OS sandbox for native code."""
import json
from pathlib import Path


def writable_runtime(runtime, data_root):
    runtime, data_root = Path(runtime).absolute(), Path(data_root).resolve(strict=True)
    if ".." in runtime.parts:
        raise ValueError("Build output cannot contain parent traversal.")
    if not runtime.is_relative_to(data_root) or runtime == data_root:
        raise ValueError("Build output must be a new child of its owned data root.")
    for part in [runtime, *runtime.parents]:
        if part.is_symlink() or part.is_junction():
            raise ValueError("Build output cannot traverse a link/junction.")
        if part == data_root:
            break
    if runtime.exists():
        raise ValueError("Build output already exists; retained artifacts cannot be reused.")
    return runtime


def node_write_guard(runtime, compiler=None):
    # ponytail: guards Node filesystem APIs only; native compiler/plugin isolation needs an OS sandbox.
    return "const __writeRoot=" + json.dumps(str(Path(runtime).absolute())) + ";const __compiler=" + json.dumps(str(compiler) if compiler else None) + ";" + r"""
const __writeFs=(await import('node:fs')).default;
const __writePromises=(await import('node:fs/promises')).default;
const __writePath=await import('node:path');
const __writeUrl=await import('node:url');
const __writeCheck=value=>{
  if(typeof value==='number')throw new Error('TUNGOS_WRITE_DENIED: raw descriptor');
  const target=__writePath.resolve(value instanceof URL?__writeUrl.fileURLToPath(value):Buffer.isBuffer(value)?value.toString():value);
  if(target!==__writeRoot&&!target.startsWith(__writeRoot+__writePath.sep))throw new Error('TUNGOS_WRITE_DENIED: outside owned runtime');
  let current=target;
  while(true){try{const info=__writeFs.lstatSync(current);if(info.isSymbolicLink()||info.isFile()&&info.nlink>1)throw new Error('TUNGOS_WRITE_DENIED: link or hardlink');}catch(error){if(error.code!=='ENOENT')throw error;}
    if(current===__writeRoot)break;const parent=__writePath.dirname(current);if(parent===current)throw new Error('TUNGOS_WRITE_DENIED: root');current=parent;}
  const actual=__writeFs.realpathSync(__writeRoot);if(actual!==__writeRoot)throw new Error('TUNGOS_WRITE_DENIED: realpath changed');
};
const __writeMethods={writeFile:[0],appendFile:[0],truncate:[0],mkdir:[0],mkdtemp:[0],rename:[0,1],copyFile:[1],cp:[1],chmod:[0],chown:[0],utimes:[0],lutimes:[0],lchown:[0]};
for(const [method,positions] of Object.entries(__writeMethods)){
  const sync=__writeFs[method+'Sync'];if(sync)__writeFs[method+'Sync']=function(...args){for(const index of positions)__writeCheck(args[index]);return sync.apply(this,args);};
  const callback=__writeFs[method];if(callback)__writeFs[method]=function(...args){try{for(const index of positions)__writeCheck(args[index]);}catch(error){args.at(-1)(error);return;}return callback.apply(this,args);};
  const promise=__writePromises[method];if(promise)__writePromises[method]=async function(...args){for(const index of positions)__writeCheck(args[index]);return promise.apply(this,args);};
}
for(const method of ['link','symlink']){__writeFs[method+'Sync']=()=>{throw new Error('TUNGOS_WRITE_DENIED: link creation');};__writeFs[method]=(...args)=>args.at(-1)(new Error('TUNGOS_WRITE_DENIED: link creation'));__writePromises[method]=async()=>{throw new Error('TUNGOS_WRITE_DENIED: link creation');};}
const __isWrite=flags=>flags!==undefined&&(typeof flags==='number'?(flags&(__writeFs.constants.O_WRONLY|__writeFs.constants.O_RDWR|__writeFs.constants.O_CREAT|__writeFs.constants.O_TRUNC|__writeFs.constants.O_APPEND))!==0:flags!=='r'&&flags!=='rs');
const __openSync=__writeFs.openSync;__writeFs.openSync=function(target,flags,...args){if(__isWrite(flags))__writeCheck(target);return __openSync.call(this,target,flags,...args);};
const __open=__writeFs.open;__writeFs.open=function(target,flags,...args){try{if(__isWrite(flags))__writeCheck(target);}catch(error){args.at(-1)(error);return;}return __open.call(this,target,flags,...args);};
const __promiseOpen=__writePromises.open;__writePromises.open=async function(target,flags,...args){if(__isWrite(flags))__writeCheck(target);const handle=await __promiseOpen.call(this,target,flags,...args);for(const method of ['write','writev','writeFile','appendFile','truncate','chmod','chown','utimes','createWriteStream']){const original=handle[method];if(original)handle[method]=function(...values){__writeCheck(target);return original.apply(this,values);};}return handle;};
for(const method of ['write','writev','ftruncate','fchmod','fchown','futimes']){if(__writeFs[method+'Sync'])__writeFs[method+'Sync']=()=>{throw new Error('TUNGOS_WRITE_DENIED: raw descriptor');};if(__writeFs[method])__writeFs[method]=(...args)=>args.at(-1)(new Error('TUNGOS_WRITE_DENIED: raw descriptor'));}
const __stream=__writeFs.createWriteStream;__writeFs.createWriteStream=function(target,...args){__writeCheck(target);if(args[0]?.fd!==undefined)throw new Error('TUNGOS_WRITE_DENIED: raw descriptor');return __stream.call(this,target,...args);};
const __child=(await import('node:child_process')).default;const __spawn=__child.spawn;
for(const method of ['exec','execFile'])__child[method]=(...args)=>{const error=new Error('TUNGOS_WRITE_DENIED: child command');if(typeof args.at(-1)==='function'){args.at(-1)(error,'','');return;}throw error;};
for(const method of ['execSync','execFileSync','spawnSync','fork'])__child[method]=()=>{throw new Error('TUNGOS_WRITE_DENIED: child command');};
__child.spawn=function(command,args,options){if(__compiler&&__writePath.resolve(command)===__compiler&&Array.isArray(args)&&args.length===2&&args[0]==='--service=0.21.5'&&args[1]==='--ping'&&!options?.shell)return __spawn.call(this,command,args,options);throw new Error('TUNGOS_WRITE_DENIED: child command');};
(await import('node:module')).syncBuiltinESMExports();
"""
