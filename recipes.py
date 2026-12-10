"""Explicit reviewed recipes, never manifest script autodispatch or npm lifecycle hooks."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
from build_safety import node_write_guard, writable_runtime

# Fail closed before loading reviewed Node tools. Missing forced-clean targets are
# semantic no-ops; existing files/directories are never passed to a delete API.
NO_DELETE = """const __tungosFs=(await import('node:fs')).default;
const __tungosPromises=(await import('node:fs/promises')).default;
const __tungosCheck=(path,method,options)=>{try{__tungosFs.lstatSync(path);}catch(error){if(error.code==='ENOENT'){if(method==='rm'&&options?.force)return;throw error;}throw error;}throw Object.assign(new Error('TUNGOS_NO_DELETE: '+method),{code:'TUNGOS_NO_DELETE'});};
for(const method of ['unlink','rm','rmdir']){
  __tungosFs[method+'Sync']=(path,options)=>__tungosCheck(path,method,options);
  __tungosFs[method]=(...args)=>{const callback=args.at(-1);try{__tungosCheck(args[0],method,args[1]);callback(null);}catch(error){callback(error);}};
  __tungosPromises[method]=async(path,options)=>__tungosCheck(path,method,options);
}
(await import('node:module')).syncBuiltinESMExports();
"""

# REVIEW_HASHES is populated from the exact source files read during this sprint.
REVIEW_HASHES = {
    "interview": {
        "web/package.json": "f55c0ee05aad2aeeb30f0badb1c430449e1fa81550670ca8ed53a244bffdeebc",
        "web/package-lock.json": "e18f6e64cc1659907398d9cd64a8c7d0874b7fa2f3de632cca30f8d9e76d2dc6",
        "web/tsconfig.json": "db45109a1e559f684d16cc4997127777399e4e4abe52186b8b2ecbf4b819252c",
        "web/vite.config.ts": "2121c5f4f5a98d31c20f351c2a79c7e0864bfce91c894f62cbb15308cb5df071",
        "web/eslint.config.js": "b24b294d11996fee444aeb5bbcbc3d62cd17e5449041dab5f2ed0af4059409f7",
        "web/node_modules/typescript/bin/tsc": "8d5fa5bd883fec0979fc2004f1fe1d99aef40570155d550eadc0b03b55513bf0",
        "web/node_modules/eslint/bin/eslint.js": "bb07a179294caee1175397035fef38347782cb8fbf00356ca8c6fd2c87a989fa",
        "web/node_modules/vite/dist/node/index.js": "3f6680590bb474e6f3ce3cb86c0b7ff18acccf393a36c48c82e67fdca470ed19",
        "web/node_modules/react/index.js": "60caffdecbdc5db3bc4ec4e83df9488345ccb271d07533b9210bf5750918d97e",
        "web/node_modules/react-dom/client.js": "00e348ab3d6bc2eef908345d0bc4e008c95bcfecec060dfda5c4967953761396",
        "web/node_modules/react/jsx-runtime.js": "b392951a77d0a2e6a6bd017e49d768481ae5b63c4109c6c31f622cf7b2433edc",
        "web/node_modules/react/jsx-dev-runtime.js": "486589120a962721c8281b5acec2f6d49e60ce5f9d908cc814ddfe71c6163ace"
    },
    "english": {
        "package.json": "9222c3f7ed8476335d7ed752ba3e13da2269f2ecac574bb41041f0c127679905",
        "package-lock.json": "d77f5f8ad239663346e474a36bf6bab14fd7ab2756d90dedab265392f819c9eb",
        "tsconfig.json": "4b16690ade998f4370347699169d2df04dee18ec39bbaaf62fb1a8addcd7d7bc",
        "node_modules/typescript/bin/tsc": "8d5fa5bd883fec0979fc2004f1fe1d99aef40570155d550eadc0b03b55513bf0",
        "vite.config.ts": "0bfd10a4c41692e103e3842ad71297e9e2d594823a843fb0e80972b972dbe4fb",
        "node_modules/vite/dist/node/index.js": "2b295e9da790eb9d1b02b167a4678bd9106253d97e07a75f774cd2f3b1930476",
        "node_modules/esbuild/lib/main.js": "ac0772cb9176e4dd1d896be746b82edff699103940c8535a286493cecb69bdee",
        "node_modules/@esbuild/win32-x64/esbuild.exe": "b868c8d988ffe76006c03c91f856312c312e42e2f3932a6bb56d7f4a1790c8b3",
        "node_modules/react/index.js": "a216c390bf956cbb906c66d29fdb2e2ad6999464a5ca83e476533a6f25ad0ef3",
        "node_modules/react-dom/client.js": "a510041dfc40d69b3aa574e5e111864186c711fbeb3db41aa2f27196b27c429f",
        "node_modules/react/jsx-runtime.js": "28170e60f2ff0bc045bc7d175f5849e86f68dd02d76d7255369420718b30295a",
        "node_modules/react/jsx-dev-runtime.js": "25a7dbfdb2ae574b67fcdd2aab811080b415edd1c8043ead46866a533e99320e"
    },
    "tungos": {
        "tests/check_runner.py": "a41aa527f1253ccdf20929559e90c5789b401e540d86cd7f6d9623d40c8f7ac2",
        "runner.py": "f3a9729885bfcf15b01e4d16b73cf051311471bf0ee928017addfc7574ee274b",
        "windows_process.py": "ae9f34ee8598f9bd8c7900461624e9b6cef1203fb47f133b944d5925555927dd"
    }
}


def family(root):
    if root.name == "Interview Practice":
        return "interview"
    if root.name == "EnglishFlow":
        return "english"
    if root.name == "TungOS" and root == Path(__file__).resolve().parent:
        return "tungos"
    return None


def fingerprint(root, group):
    hashes = REVIEW_HASHES.get(group, {})
    if not hashes:
        raise ValueError("Recipe source has not been reviewed.")
    for relative, expected in hashes.items():
        source = root / relative
        for part in [source, *source.parents]:
            if part.is_symlink() or part.is_junction():
                raise ValueError("Reviewed recipe source became a link/junction.")
            if part == root:
                break
        if not source.is_file() or source.stat().st_size > 16 * 1024 * 1024 or hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError("Reviewed recipe source changed; review it before running again: " + relative)
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()


def available(root):
    group = family(root)
    if not group or os.name != "nt":
        return []
    try:
        digest = fingerprint(root, group)
    except (OSError, ValueError):
        return []
    definitions = [("project.typecheck", "Kiểm tra TypeScript", "check")] if group in ("interview", "english") else [("project.test", "Kiểm tra runner TungOS", "test")]
    if group == "interview":
        definitions += [("project.lint", "Lint giao diện phỏng vấn", "lint"), ("web.dev", "Chạy web phỏng vấn riêng", "service")]
    elif group == "english":
        definitions += [("web.dev", "Chạy EnglishFlow frontend riêng", "service")]
    return [{"id": identity, "label": label, "kind": kind, "description": "Recipe đã duyệt; kiểm tra fingerprint trước mỗi lần chạy. Không chạy npm hooks.",
        "fingerprint": digest, **({"port": 15182 if group == "english" else 15181, "url": "http://127.0.0.1:" + str(15182 if group == "english" else 15181), "readiness_scope": "HTTP web, không chứng minh API/DB"} if kind == "service" else {})}
        for identity, label, kind in definitions]


def blocked(root):
    if root.name in {"Interview Practice", "EnglishFlow", "AI Knowledge Assistant", "VietCareer AI"}:
        return [{"service": "project.build", "status": "BLOCKED", "reason": "Build cần sandbox hệ điều hành cho native compiler/plugin. Guard Node chặn ghi source và xóa qua API Node nhưng chưa chứng minh cách ly mã native; không chạy build mặc định."}]
    return []


def resolve(root, identity, runtime):
    writable_runtime(runtime, Path(runtime).parent.parent)
    recipes = {item["id"]: item for item in available(root)}
    if identity not in recipes:
        raise ValueError("Recipe unavailable: source changed, runtime missing, or not reviewed.")
    group = family(root)
    metadata = recipes[identity]
    workdir = root / "web" if group == "interview" else root
    if group == "tungos":
        args = [sys.executable, "-X", "utf8", "-B", str(root / "tests/check_runner.py")]
    else:
        node = shutil.which("node")
        if not node or Path(node).resolve().is_relative_to(root):
            raise ValueError("Trusted Node executable is unavailable.")
        node = str(Path(node).resolve(strict=True))
        if identity in {"project.typecheck", "project.lint"}:
            if identity == "project.typecheck":
                entry, flags = workdir / "node_modules/typescript/bin/tsc", ["--noEmit", "--incremental", "false"]
            else:
                entry, flags = workdir / "node_modules/eslint/bin/eslint.js", ["src"]
            code = "process.argv.splice(1,0," + json.dumps(str(entry)) + ");await import(" + json.dumps(entry.as_uri()) + ");"
            args = [node, "--input-type=module", "-e", NO_DELETE + node_write_guard(runtime) + code, "--", *flags]
        elif identity == "web.dev" and group in ("english", "interview"):
            # ponytail: frontend only; optional tutor/rooms API needs its own reviewed profile.
            # Bundle CJS React once into a fresh directory; Vite's optimizer creates/deletes temp caches.
            entries = {"react": str(workdir / "node_modules/react/index.js"), "react-dom-client": str(workdir / "node_modules/react-dom/client.js"), "react-jsx-runtime": str(workdir / "node_modules/react/jsx-runtime.js"), "react-jsx-dev-runtime": str(workdir / "node_modules/react/jsx-dev-runtime.js")}
            options = {"root": str(workdir), "configFile": False, "publicDir": False, "envDir": str(runtime), "cacheDir": str(runtime / "vite-cache"),
                "server": {"host": "127.0.0.1", "port": metadata["port"], "strictPort": True, "fs": {"strict": True, "allow": [str(root), str(runtime)]}},
                "optimizeDeps": {"noDiscovery": True, "include": [], "entries": []}, "css": {"postcss": {"plugins": []}},
                "build": {"outDir": str(runtime / "build"), "emptyOutDir": False}}
            code = "const vite=await import(" + json.dumps((workdir / "node_modules/vite/dist/node/index.js").as_uri()) + ");"
            if group == "english":
                code += "const esbuild=await import(" + json.dumps((workdir / "node_modules/esbuild/lib/main.js").as_uri()) + ");"
            code += "const entries=" + json.dumps(entries) + ";const {createRequire}=await import('node:module');const require=createRequire(" + json.dumps((workdir / "package.json").as_uri()) + ");"
            code += "const bundleOptions=" + json.dumps({"entryPoints": {key: "reviewed:" + key for key in entries}, "outdir": str(runtime / "deps"), "bundle": True, "splitting": True, "format": "esm", "platform": "browser", "define": {"process.env.NODE_ENV": '"development"'}}) + ";"
            code += "const wrapper=source=>{const names=Object.keys(require(source)).filter(key=>/^[A-Za-z_$][\\w$]*$/.test(key)&&key!=='default');return 'import value from '+JSON.stringify(source)+';export default value;export const {'+names.join(',')+'}=value;'};"
            if group == "english":
                code += "bundleOptions.plugins=[{name:'reviewed-react-exports',setup(build){build.onResolve({filter:/^reviewed:/},args=>({path:args.path.slice(9),namespace:'reviewed'}));build.onLoad({filter:/.*/,namespace:'reviewed'},args=>({contents:wrapper(entries[args.path]),loader:'js',resolveDir:" + json.dumps(str(workdir)) + "}));}}];await esbuild.build(bundleOptions);"
            else:
                vendor = {"root": str(workdir), "configFile": False, "envDir": str(runtime), "publicDir": False, "build": {"outDir": str(runtime / "deps"), "emptyOutDir": False, "minify": False, "lib": {"entry": {key: "reviewed:" + key for key in entries}, "formats": ["es"]}, "rollupOptions": {"output": {"entryFileNames": "[name].js", "chunkFileNames": "shared-[hash].js"}}}}
                code += "const vendor=" + json.dumps(vendor) + ";const fs=await import('node:fs/promises');const entryDirectory=" + json.dumps(str(runtime / "vendor-entry")) + ";await fs.mkdir(entryDirectory);for(const [name,source] of Object.entries(entries)){const path=entryDirectory+'/'+name+'.js';await fs.writeFile(path,wrapper(source),{flag:'wx'});vendor.build.lib.entry[name]=path;}await vite.build(vendor);"
            code += "const options=" + json.dumps(options) + ";options.resolve={alias:["
            code += ",".join("{find:/^" + name.replace("/", "\\/") + "$/,replacement:" + json.dumps(str(runtime / "deps" / (entry + ".js"))) + "}" for name, entry in (("react", "react"), ("react-dom/client", "react-dom-client"), ("react/jsx-runtime", "react-jsx-runtime"), ("react/jsx-dev-runtime", "react-jsx-dev-runtime")))
            code += "]};options.plugins=[{name:'reviewed-public-assets',configureServer(server){server.middlewares.use((req,res,next)=>{if(/^\\/(art|books|content|dictionary|fonts|lessons|media|optional-media|photos)\\//.test(req.url)||/^\\/(icon\\.svg|manifest\\.webmanifest)(\\?|$)/.test(req.url))req.url='/public'+req.url;next();});}}];const server=await vite.createServer(options);await server.listen();server.printUrls();"
            args = [node, "--input-type=module", "-e", NO_DELETE + node_write_guard(runtime, workdir / "node_modules/@esbuild/win32-x64/esbuild.exe" if group == "english" else None) + code]
        else:
            raise ValueError("Recipe has no explicit execution plan.")
    return {**metadata, "args": args, "workdir": workdir, "runtime": runtime}
