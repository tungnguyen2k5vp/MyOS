"""Opt-in, fixed test PostgreSQL + retained Knowledge .NET profiles. No browser commands."""
import hashlib
import base64
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time
import sqlite3
from contextlib import closing
from uuid import uuid4
from urllib.parse import quote
from windows_process import OwnedProcess

from build_safety import writable_runtime
from build_safety import node_write_guard


def career_write_guard(runtime):
    """Next uses write(fd); permit only still-open descriptors obtained for owned files."""
    prefix = """const __careerFs=(await import('node:fs')).default;const __careerIo=Object.fromEntries(['write','writeSync','writev','writevSync','ftruncate','ftruncateSync','fchmod','fchmodSync','fchown','fchownSync','futimes','futimesSync'].map(name=>[name,__careerFs[name]]));\n"""
    return prefix + node_write_guard(runtime) + r"""
const __careerFds=new Map(),__careerOpen=__careerFs.open,__careerOpenSync=__careerFs.openSync;
__careerFs.openSync=function(target,flags,...args){const fd=__careerOpenSync.call(this,target,flags,...args);if(__isWrite(flags))__careerFds.set(fd,target);return fd;};
__careerFs.open=function(target,flags,...args){const done=args.at(-1);if(typeof done!=='function')return __careerOpen.call(this,target,flags,...args);args[args.length-1]=(error,fd)=>{if(!error&&__isWrite(flags))__careerFds.set(fd,target);done(error,fd);};return __careerOpen.call(this,target,flags,...args);};
const __careerPromiseOpen=__writePromises.open;__writePromises.open=async function(target,flags,...args){const handle=await __careerPromiseOpen.call(this,target,flags,...args);if(__isWrite(flags)){__careerFds.set(handle.fd,target);const close=handle.close.bind(handle),fd=handle.fd;handle.close=async()=>{__careerFds.delete(fd);return close();};}return handle;};
const __careerCheckFd=fd=>{const target=__careerFds.get(fd);if(target===undefined)throw Error('TUNGOS_WRITE_DENIED: unowned descriptor');__writeCheck(target);const actual=__careerFs.fstatSync(fd),named=__careerFs.statSync(target);if(actual.dev!==named.dev||actual.ino!==named.ino||actual.nlink!==1)throw Error('TUNGOS_WRITE_DENIED: descriptor identity');};
for(const method of ['write','writev','ftruncate','fchmod','fchown','futimes']){const sync=__careerIo[method+'Sync'];if(sync)__careerFs[method+'Sync']=function(fd,...args){__careerCheckFd(fd);return sync.call(this,fd,...args);};const async=__careerIo[method];if(async)__careerFs[method]=function(fd,...args){try{__careerCheckFd(fd);}catch(error){args.at(-1)(error);return;}return async.call(this,fd,...args);};}
const __careerClose=__careerFs.close,__careerCloseSync=__careerFs.closeSync;__careerFs.closeSync=function(fd){__careerFds.delete(fd);return __careerCloseSync.call(this,fd);};__careerFs.close=function(fd,...args){__careerFds.delete(fd);return __careerClose.call(this,fd,...args);};
(await import('node:module')).syncBuiltinESMExports();
"""


def configure_hsk_test(data_root, workspace, fixture):
    """Native-only opt-in: fixed authored HSK fixture, copied via SQLite API per run."""
    workspace = Path(workspace).resolve(strict=True)
    project = local_path(workspace / "LuyenThiHSK", workspace)
    fixture = local_path(fixture, workspace / "TungOS/tests/artifacts")
    marker = local_path(fixture / "browser-check.json", fixture)
    if not re.fullmatch(r"hsk-final-[a-f0-9]{32}", fixture.name) or json.loads(marker.read_text(encoding="utf-8")).get("status") != "passed":
        raise ValueError("Only prior passed authored HSK browser fixtures are supported.")
    database = local_path(fixture / "api/hsk-content.sqlite", fixture)
    if database.stat().st_size > 64 * 1024 * 1024:
        raise ValueError("HSK test snapshot exceeds the reviewed 64 MiB limit.")
    node = Path(shutil.which("node") or "").resolve(strict=True)
    files = [node, database, marker] + [path for name in ("server", "shared") for path in (project / name).rglob("*.mjs")]
    files += [path for path in (project / "node_modules/zod").rglob("*") if path.is_file() and path.suffix in {".js", ".cjs", ".mjs", ".json"}]
    pins = {str(local_path(path, workspace if path.is_relative_to(workspace) else path.parent)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
    value = {"version": 1, "kind": "hsk", "workspace": str(workspace), "project_root": str(project), "node": str(node), "database": str(database), "entry": str(project / "server/admin-server.mjs"), "pins": pins}
    with (Path(data_root) / "managed-hsk-test.json").open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
    return {"configured": True, "scope": "Fresh SQLite snapshot of passed authored HSK test fixture only"}


def hsk_config(root, data_root):
    path = Path(data_root) / "managed-hsk-test.json"
    if not path.is_file():
        return None
    value = json.loads(local_path(path, data_root).read_text(encoding="utf-8"))
    if value.get("version") != 1 or value.get("kind") != "hsk" or str(Path(root).resolve()) != value.get("project_root"):
        return None
    for path, expected in value["pins"].items():
        source = local_path(path, Path(path).parent)
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError("HSK source/test fixture fingerprint changed; review before launch.")
    return value


def configure_interview_test(data_root, workspace, build):
    """Native-only, fixed existing local Windows-auth synthetic SQL fixture; never owns SQL Server."""
    workspace = Path(workspace).resolve(strict=True)
    build = local_path(build, workspace / "TungOS/tests/artifacts")
    dll = local_path(build / "InterviewPractice.dll", build)
    if hashlib.sha256(dll.read_bytes()).hexdigest().upper() != "1A22D63FB0B38FDDD769FE886C9D134F997C2B5F895EF1A7C7F7BAF4BFF94959":
        raise ValueError("Only the reviewed isolated-runtime/no-background-sync Interview artifact is supported.")
    marker = local_path(workspace / "TungOS/tests/artifacts/final-interview-33bdb2d962ff4c25aa6ac5b3ec922ed6/database-verified-name.txt", workspace / "TungOS/tests/artifacts")
    database = marker.read_text(encoding="utf-8").strip()
    if database != "InterviewPractice_test_d83571a973d246eb93dc14bd3f4a8d2a":
        raise ValueError("Interview database ownership marker changed.")
    dotnet = Path(shutil.which("dotnet") or "").resolve(strict=True)
    content = local_path(build.parents[2], workspace / "TungOS/tests/artifacts")
    files = [dotnet, marker] + [path for path in build.iterdir() if path.is_file() and path.suffix in {".dll", ".json", ".exe"}]
    files += [path for path in (content / "Content").rglob("*") if path.is_file()]
    pins = {str(local_path(path, workspace if path.is_relative_to(workspace) else path.parent)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
    value = {"version": 1, "kind": "interview", "workspace": str(workspace), "project_root": str(workspace / "Interview Practice"), "database": database, "dll": str(dll), "dotnet": str(dotnet), "content_root": str(content), "pins": pins}
    with (Path(data_root) / "managed-interview-test.json").open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
    return {"configured": True, "scope": "Reviewed isolated runtime; existing synthetic SQL database is external, never adopted/stopped"}


def interview_config(root, data_root):
    path = Path(data_root) / "managed-interview-test.json"
    if not path.is_file():
        return None
    value = json.loads(local_path(path, data_root).read_text(encoding="utf-8"))
    if value.get("version") != 1 or value.get("kind") != "interview" or str(Path(root).resolve()) != value.get("project_root"):
        return None
    for path, expected in value["pins"].items():
        source = local_path(path, Path(path).parent)
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError("Interview artifact fingerprint changed; review before launch.")
    return value


def configure_minierp_test(data_root, workspace):
    workspace = Path(workspace).resolve(strict=True)
    base = local_path(workspace / ".tungos-test/minierp-67554c7db99a4dee81670f9d5e0bf9f4", workspace / ".tungos-test")
    marker = local_path(base / "reviewed-runtime.json", base)
    reviewed = json.loads(marker.read_text(encoding="utf-8"))
    result = reviewed["result"]
    if result.get("status") != "PASSED" or result["database"] != "MiniErp_Test_TungOS_bb8fb1577aa848d4b09afc2628c5e3c1" or result["dll_sha256"] != "b35240ecbc0d222b4f92d2ad9d36582eef2916a036a70c518a83f276878d78f3":
        raise ValueError("MiniERP reviewed isolated fixture identity changed.")
    build = local_path(result["build"], base)
    pins = dict(reviewed["runtime_pins"])
    for path, expected in pins.items():
        source = local_path(path, build)
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError("MiniERP retained runtime changed.")
    dotnet = Path(shutil.which("dotnet") or "").resolve(strict=True)
    pins.update({str(marker): hashlib.sha256(marker.read_bytes()).hexdigest(), str(dotnet): hashlib.sha256(dotnet.read_bytes()).hexdigest()})
    value = {"version": 1, "kind": "minierp", "workspace": str(workspace), "project_root": str(workspace / "MiniErp"), "database": result["database"], "dll": str(build / "MiniErp.Api.dll"), "dotnet": str(dotnet), "content_root": str(build), "pins": pins}
    with (Path(data_root) / "managed-minierp-test.json").open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
    return {"configured": True, "scope": "Reviewed existing synthetic MiniERP SQL fixture; no migration/seed/admin initialization flags"}


def minierp_config(root, data_root):
    path = Path(data_root) / "managed-minierp-test.json"
    if not path.is_file():
        return None
    value = json.loads(local_path(path, data_root).read_text(encoding="utf-8"))
    if value.get("version") != 1 or value.get("kind") != "minierp" or str(Path(root).resolve()) != value.get("project_root"):
        return None
    for path, expected in value["pins"].items():
        source = local_path(path, Path(path).parent)
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError("MiniERP runtime fingerprint changed; review before launch.")
    return value


def configure_career_test(data_root, workspace, worker_fixture=None):
    """Fixed retained Next source snapshot, existing external synthetic PG; no builds/migrations command."""
    workspace = Path(workspace).resolve(strict=True)
    base = local_path(workspace / "TungOS/tests/artifacts/deep-career-20261208", workspace / "TungOS/tests/artifacts")
    manifest_path = local_path(base / "manifest.json", base)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    app = local_path(manifest["app"], base)
    isolation = local_path(workspace / ".tungos-test/postgres-2457798ec24b4267a1cf9a2960a86181", workspace / ".tungos-test")
    cluster = local_path(manifest["dataDirectory"], isolation)
    if not re.fullmatch(r"career_test_[a-f0-9]{32}", manifest["database"]) or manifest["port"] != 15187:
        raise ValueError("Unrecognized retained Career test identity.")
    if any((app / name).exists() for name in (".env", ".env.local", ".env.development", ".env.development.local")):
        raise ValueError("Retained Career snapshot must not load application environment files.")
    modules = local_path(workspace / "VietCareer AI/product/node_modules", workspace)
    if not (app / "node_modules").samefile(modules):
        raise ValueError("Retained Career dependency junction changed.")
    node = Path(shutil.which("node") or "").resolve(strict=True)
    files = [node, manifest_path] + [path for path in (app / "src").rglob("*") if path.is_file()]
    files += [app / name for name in ("package.json", "tsconfig.json", "next-env.d.ts", "next.config.mjs")]
    files += [modules / name for name in ("next/package.json", "next/dist/server/next.js", "next/dist/server/dev/hot-reloader-webpack.js", "next/dist/server/dev/next-dev-server.js", "next/dist/server/dev/static-paths-worker.js", "next/dist/compiled/webpack/webpack.js", "react/package.json", "react-dom/package.json", "pg/lib/index.js")]
    files += [path for path in (modules / "@next/swc-win32-x64-msvc").glob("*.node")]
    files += [modules / name for name in ("typescript/package.json", "typescript/lib/tsc.js", "typescript/lib/getExePath.js", "@typescript/typescript-win32-x64/package.json", "@typescript/typescript-win32-x64/lib/tsc.exe")]
    files += list(base.glob("*.mjs")) + list((base / "providers").rglob("*.mjs")) + list((base / "lib").rglob("*.mjs"))
    readiness = local_path(workspace / "VietCareer AI/product/src/app/api/integrations/tungos/readiness/route.ts", workspace)
    if hashlib.sha256(readiness.read_bytes()).hexdigest() != "646f1c919e99d9f19d14fc1e848877578d3a977b67d7360988156823ef56122d":
        raise ValueError("Career public readiness source needs review.")
    files.append(readiness)
    pins = {str(local_path(path, workspace if path.is_relative_to(workspace) else path.parent)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
    value = {"version": 1, "kind": "career", "workspace": str(workspace), "project_root": str(workspace / "VietCareer AI"), "app": str(app), "node": str(node), "private_config": str(manifest_path), "isolation_root": str(isolation), "cluster": str(cluster), "database": manifest["database"], "pins": pins}
    if worker_fixture is not None:
        fixture = local_path(worker_fixture, workspace / "TungOS/tests/artifacts")
        worker_manifest = local_path(fixture / "worker-fixture.json", fixture)
        worker = json.loads(worker_manifest.read_text(encoding="utf-8"))
        if worker.get("purpose") != "TungOS isolated Career worker fixture ONLY" or not re.fullmatch(r"career_test_[a-f0-9]{32}", worker.get("database", "")):
            raise ValueError("Unrecognized empty Career worker database fixture.")
        bundle = local_path(fixture / "worker.mjs", fixture)
        if hashlib.sha256(bundle.read_bytes()).hexdigest() != worker.get("bundle_sha256"):
            raise ValueError("Career worker artifact changed.")
        for path, expected in worker["pins"].items():
            source = local_path(path, workspace if Path(path).is_relative_to(workspace) else Path(path).parent)
            if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
                raise ValueError("Career worker source/dependency changed.")
            pins[path] = expected
        pins[str(bundle)] = worker["bundle_sha256"]
        pins[str(worker_manifest)] = hashlib.sha256(worker_manifest.read_bytes()).hexdigest()
        value.update(database=worker["database"], private_config=str(worker_manifest), worker_bundle=str(bundle))
    with (Path(data_root) / "managed-career-test.json").open("x", encoding="utf-8") as stream:
        json.dump(value, stream, indent=2)
    return {"configured": True, "scope": "Retained source snapshot / guarded development Next; optional actual idle worker fixture; authenticated external synthetic PostgreSQL"}


def career_config(root, data_root):
    path = Path(data_root) / "managed-career-test.json"
    if not path.is_file():
        return None
    value = json.loads(local_path(path, data_root).read_text(encoding="utf-8"))
    if value.get("version") != 1 or value.get("kind") != "career" or str(Path(root).resolve()) != value.get("project_root"):
        return None
    for path, expected in value["pins"].items():
        source = local_path(path, Path(path).parent)
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError("Career snapshot/dependency fingerprint changed; review before launch.")
    return value


def local_path(value, root):
    path = Path(value).absolute()
    for part in [path, *path.parents]:
        if part.is_symlink() or part.is_junction():
            raise ValueError("Managed fixture path traverses a link/junction.")
    path = path.resolve(strict=True)
    if not path.is_relative_to(Path(root).resolve(strict=True)):
        raise ValueError("Managed fixture path is outside its approved root.")
    if path.is_file() and path.stat().st_nlink != 1:
        raise ValueError("Managed executable/config cannot be hardlinked.")
    return path


def configure_test(data_root, workspace, isolation_root, knowledge_runtime, knowledge_build):
    """Native/test setup only. API must not expose these paths as browser-supplied config."""
    workspace = Path(workspace).resolve(strict=True)
    isolation_root = local_path(isolation_root, workspace / ".tungos-test")
    isolation = json.loads((isolation_root / "isolation.json").read_text(encoding="utf-8"))
    if isolation.get("purpose") != "TungOS isolated integration test ONLY" or isolation.get("host") != "127.0.0.1" or isolation.get("port") != 56600:
        raise ValueError("Unrecognized isolated PostgreSQL identity.")
    cluster = local_path(isolation["cluster"], isolation_root)
    if (cluster / "PG_VERSION").read_text().strip() != "18":
        raise ValueError("Unreviewed PostgreSQL major version.")
    for name in ("postgresql.conf", "postgresql.auto.conf", "pg_hba.conf", "pg_ident.conf", "PG_VERSION"):
        local_path(cluster / name, cluster)
    for name in ("postgresql.conf", "postgresql.auto.conf"):
        text = (cluster / name).read_text(encoding="utf-8")
        if re.search(r"(?im)^\s*(?:include\w*|data_directory|hba_file|ident_file|external_pid_file|shared_preload_libraries|session_preload_libraries|local_preload_libraries|archive_command|restore_command)\s*(?:=|\s+['\"])", text):
            raise ValueError("PostgreSQL external path/executable configuration needs separate review.")
    if any((cluster / "pg_tblspc").iterdir()):
        raise ValueError("External PostgreSQL tablespaces are outside this profile.")
    postgres = local_path(Path(isolation["binary"]) / "postgres.exe", workspace / "AI Knowledge Assistant/.local/pg-package")
    build = local_path(knowledge_build, workspace / ".tungos-test")
    runtime_config = local_path(Path(knowledge_runtime) / "runtime-private.json", workspace / ".tungos-test")
    node = Path(shutil.which("node") or "").resolve(strict=True)
    dotnet = Path(shutil.which("dotnet") or "").resolve(strict=True)
    dll = local_path(build / "KnowledgeAssistant.dll", build)
    files = [path for path in build.iterdir() if path.is_file() and path.suffix.lower() in {".dll", ".exe", ".json"}]
    files += [postgres, node, dotnet, workspace / "VietCareer AI/product/node_modules/pg/lib/index.js"]
    files += [cluster / name for name in ("postgresql.conf", "postgresql.auto.conf", "pg_hba.conf", "pg_ident.conf", "PG_VERSION")]
    webroot = local_path(Path(knowledge_runtime) / "web-build", workspace / ".tungos-test")
    files += [path for path in webroot.rglob("*") if path.is_file()]
    pins = {str(local_path(path, workspace if path.is_relative_to(workspace) else path.parent)): hashlib.sha256(path.read_bytes()).hexdigest() for path in files}
    config = {"version": 1, "workspace": str(workspace), "project_root": str(workspace / "AI Knowledge Assistant"), "isolation_root": str(isolation_root), "cluster": str(cluster), "postgres": str(postgres), "node": str(node), "dotnet": str(dotnet), "dll": str(dll), "webroot": str(webroot), "private_config": str(runtime_config), "pins": pins}
    with (Path(data_root) / "managed-test.json").open("x", encoding="utf-8") as stream:
        json.dump(config, stream, indent=2)
    return {"configured": True, "scope": "Retained synthetic Knowledge DB and exclusive test cluster only; no credentials exported."}


def config(root, data_root):
    path = Path(data_root) / "managed-test.json"
    if not path.is_file():
        return None
    value = json.loads(local_path(path, data_root).read_text(encoding="utf-8"))
    if value.get("version") != 1 or str(Path(root).resolve()) != value.get("project_root"):
        return None
    for path, expected in value["pins"].items():
        source = local_path(path, Path(path).parent)
        if hashlib.sha256(source.read_bytes()).hexdigest() != expected:
            raise ValueError("Managed artifact fingerprint changed; review before launch.")
    local_path(value["cluster"], value["isolation_root"])
    return value


def available(root, data_root):
    try:
        minierp = minierp_config(root, data_root)
        if minierp and os.name == "nt":
            return [{"id": "minierp.test", "label": "MiniERP .NET / SQL thử bên ngoài", "kind": "service", "fingerprint": hashlib.sha256(json.dumps(minierp, sort_keys=True).encode()).hexdigest(), "port": 15192, "url": "http://127.0.0.1:15192", "readiness_scope": "GET /health/ready checks actual SQL and pending migrations; isolated Windows DPAPI keys; no provisioning flags", "dependencies": [], "managed": True}]
        career = career_config(root, data_root)
        if career and os.name == "nt":
            digest = hashlib.sha256(json.dumps(career, sort_keys=True).encode()).hexdigest()
            worker = "worker_bundle" in career
            result = [{"id": "career.test", "label": "VietCareer Next thử / PostgreSQL bên ngoài", "kind": "service", "fingerprint": digest, "port": 15187, "url": "http://127.0.0.1:15187", "readiness_scope": "Next source /api/health/ready with real worker heartbeat" if worker else "Next /api/health/live plus prelaunch authenticated external test DB identity; worker/full application ready NOT verified", "dependencies": ["career.worker.test"] if worker else [], "managed": True}]
            if worker:
                result.insert(0, {"id": "career.worker.test", "label": "Career worker thật / DB thử mới rỗng", "kind": "service", "fingerprint": digest, "port": 15190, "url": "http://127.0.0.1:15190", "readiness_scope": "Actual source worker heartbeat queried from NEW empty synthetic database; job/native parsing not verified", "dependencies": [], "managed": True})
            return result
        interview = interview_config(root, data_root)
        if interview and os.name == "nt":
            return [{"id": "interview.test", "label": "Interview .NET / SQL thử nghiệm bên ngoài", "kind": "service", "fingerprint": hashlib.sha256(json.dumps(interview, sort_keys=True).encode()).hexdigest(), "port": 15188, "url": "http://127.0.0.1:15188", "readiness_scope": "GET /api/health/ready uses authenticated SQL CanConnect; isolated keys, no migration/seed/RunnerSync", "dependencies": [], "managed": True}]
        hsk = hsk_config(root, data_root)
        if hsk and os.name == "nt":
            return [{"id": "hsk.test", "label": "HSK API với snapshot SQLite thử mới", "kind": "service", "fingerprint": hashlib.sha256(json.dumps(hsk, sort_keys=True).encode()).hexdigest(), "port": 15189, "url": "http://127.0.0.1:15189", "readiness_scope": "GET /api/health; NEW SQLite snapshot of passed authored fixture, not source user DB", "dependencies": [], "managed": True}]
        value = config(root, data_root)
    except (OSError, ValueError):
        return []
    if not value or os.name != "nt":
        return []
    digest = hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()
    return [{"id": identity, "label": label, "kind": "service", "fingerprint": digest, "port": port, "url": url,
        "readiness_scope": scope, "dependencies": dependencies, "managed": True} for identity, label, port, url, scope, dependencies in [
        ("postgres.test", "PostgreSQL thử nghiệm sở hữu riêng", 56600, None, "Authenticated SELECT + exact data_directory; exclusive owned process only", []),
        ("knowledge.test", "Knowledge .NET backend thử nghiệm", 15186, "http://127.0.0.1:15186", "HTTP /api/health after authenticated DB identity; retained artifact, not a fresh source build", ["postgres.test"])]]


def resolve(root, identity, runtime, data_root):
    if identity == "minierp.test":
        value = minierp_config(root, data_root)
        metadata = next((item for item in available(root, data_root) if item["id"] == identity), None)
        if not value or metadata is None:
            raise ValueError("MiniERP test profile not configured or fingerprint changed.")
        writable_runtime(runtime, data_root)
        return {**metadata, "args": [value["dotnet"], value["dll"], "--urls", "http://127.0.0.1:15192", "--contentRoot", value["content_root"]], "workdir": runtime, "runtime": runtime, "configuration": value, "readiness_path": "/health/ready"}
    if identity in {"career.test", "career.worker.test"}:
        value = career_config(root, data_root)
        metadata = next((item for item in available(root, data_root) if item["id"] == identity), None)
        if not value or metadata is None:
            raise ValueError("Career test profile not configured or fingerprint changed.")
        writable_runtime(runtime, data_root)
        from recipes import NO_DELETE
        if identity == "career.worker.test":
            code = NO_DELETE + node_write_guard(runtime) + "\nconst bundle=" + json.dumps(Path(value["worker_bundle"]).as_uri()) + ",moduleRoot=" + json.dumps(str(Path(value["workspace"]) / "VietCareer AI/product/package.json")) + ";\n" + r"""
const {createRequire}=await import('node:module'),{createServer}=await import('node:http');const require=createRequire(moduleRoot),pg=require('pg');
const SourcePool=pg.Pool;pg.Pool=class extends SourcePool{constructor(...args){super(...args);this.on('error',()=>console.error('ACTUAL_WORKER_DATABASE_CONNECTION_LOST'));}};
const probe=new pg.Pool({connectionString:process.env.DATABASE_URL});await probe.query('SELECT 1');
void import(bundle).catch(error=>{console.error('Actual worker failed: '+error.name+' '+(error.code||'')+' '+(error.code==='MODULE_NOT_FOUND'?String(error.message).split('\n')[0]:'')+' '+String(error.stack||'').split('\n').slice(1,4).join('\n'));process.exitCode=1;server.close();});
const server=createServer(async(req,res)=>{try{const result=await probe.query("SELECT 1 FROM worker_heartbeat WHERE seen_at>now()-interval '15 seconds' LIMIT 1");res.writeHead(result.rowCount?200:503,{'Content-Type':'application/json'});res.end(JSON.stringify({ready:!!result.rowCount,scope:'actual source worker heartbeat; idle fixture only'}));}catch{res.writeHead(503);res.end('{}');}});await new Promise(resolve=>server.listen(15190,'127.0.0.1',resolve));
"""
            return {**metadata, "args": [value["node"], "--input-type=module", "-e", code], "workdir": runtime, "runtime": runtime, "configuration": value, "readiness_path": "/"}
        prefix = "const __careerSpawn=(await import('node:child_process')).spawn;\n"
        code = prefix + NO_DELETE + career_write_guard(runtime) + "\nconst appDir=" + json.dumps(str(runtime / "application")) + ",runtime=" + json.dumps(str(runtime)) + ",tsc=" + json.dumps(str(Path(value["workspace"]) / "VietCareer AI/product/node_modules/typescript/lib/tsc.js")) + ";\n" + r"""
const path=await import('node:path'),{createRequire}=await import('node:module'),{createServer}=await import('node:http');
const child=await import('node:child_process'),guardedSpawn=child.default.spawn;
for(const method of ['exec','execFile','execSync','execFileSync','spawnSync','fork']){const denied=child.default[method];child.default[method]=function(...args){console.error('CAREER_DENIED_CHILD '+method+' '+new Error().stack.split('\n').slice(2,11).join('\n'));return denied.apply(this,args);};}
child.default.spawn=function(command,args,options){const expected=[tsc,'--showConfig','--project',path.join(appDir,'tsconfig.json'),'--pretty','false'];if(path.resolve(command)===path.resolve(process.execPath)&&JSON.stringify(args)===JSON.stringify(expected)&&path.resolve(options?.cwd||'')===appDir&&!options?.shell){const env={...options.env};delete env.DATABASE_URL;delete env.BETTER_AUTH_SECRET;return __careerSpawn(command,args,{...options,env});}return guardedSpawn(command,args,options);};
(await import('node:module')).syncBuiltinESMExports();
const require=createRequire(appDir+'/package.json');
// ponytail: sequential fixture routes use the actual Next helper in-process; production static-generation isolation is not verified.
const DevServer=require('next/dist/server/dev/next-dev-server').default;
DevServer.prototype.getStaticPathsWorker=function(){return{loadStaticPaths:require('next/dist/server/dev/static-paths-worker').loadStaticPaths,end(){}};};
const target=path.join(runtime,'next');process.env.TUNGOS_R5_DIST_DIR=path.relative(appDir,target);
const HotReloader=require('next/dist/server/dev/hot-reloader-webpack').default;
HotReloader.prototype.clean=async function(){const actual=path.resolve(this.dir,this.config.distDir);if(actual!==target&&actual!==path.join(target,'dev'))throw Error('Unexpected clean target');};
const app=require('next')({dev:true,dir:appDir,webpack:true,hostname:'127.0.0.1',port:15187,conf:{agentRules:false,devIndicators:false,distDir:path.relative(appDir,target),serverExternalPackages:['pg','playwright','pdfjs-dist'],experimental:{proxyClientMaxBodySize:'6mb'},webpack(config){config.cache=false;config.output.clean=false;return config;}}});
await app.prepare();const handle=app.getRequestHandler();const server=createServer((req,res)=>handle(req,res));await new Promise(resolve=>server.listen(15187,'127.0.0.1',resolve));console.log('CAREER_TEST_HTTP_READY');
"""
        return {**metadata, "args": [value["node"], str(runtime / "career-start.mjs")], "bootstrap": code, "workdir": runtime, "runtime": runtime, "configuration": value, "readiness_path": "/api/health/ready" if "worker_bundle" in value else "/api/health/live"}
    if identity == "interview.test":
        value = interview_config(root, data_root)
        metadata = next((item for item in available(root, data_root) if item["id"] == identity), None)
        if not value or metadata is None:
            raise ValueError("Interview test profile not configured or fingerprint changed.")
        writable_runtime(runtime, data_root)
        return {**metadata, "args": [value["dotnet"], value["dll"], "--urls", "http://127.0.0.1:15188", "--contentRoot", value["content_root"]], "workdir": runtime, "runtime": runtime, "configuration": value, "readiness_path": "/api/health/ready"}
    if identity == "hsk.test":
        value = hsk_config(root, data_root)
        metadata = next((item for item in available(root, data_root) if item["id"] == identity), None)
        if not value or metadata is None:
            raise ValueError("HSK test profile not configured or fingerprint changed.")
        writable_runtime(runtime, data_root)
        from recipes import NO_DELETE
        code = NO_DELETE + node_write_guard(runtime) + "await import(" + json.dumps(Path(value["entry"]).as_uri()) + ");"
        return {**metadata, "args": [value["node"], "--input-type=module", "-e", code], "workdir": runtime, "runtime": runtime, "configuration": value, "readiness_path": "/api/health"}
    value = config(root, data_root)
    metadata = next((item for item in available(root, data_root) if item["id"] == identity), None)
    if not value or metadata is None:
        raise ValueError("Managed fixture not configured or artifact changed.")
    writable_runtime(runtime, data_root)
    args = [value["postgres"], "-D", value["cluster"], "-p", "56600", "-h", "127.0.0.1"] if identity == "postgres.test" else [value["dotnet"], value["dll"], "--urls", "http://127.0.0.1:15186"]
    return {**metadata, "args": args, "workdir": runtime, "runtime": runtime, "configuration": value, "readiness_path": "/api/health"}


def _authenticated_database(plan):
    value = plan["configuration"]
    credentials = local_path(Path(value["isolation_root"]) / "credentials.json", value["isolation_root"])
    private_root = Path(value["workspace"]) / ("TungOS/tests/artifacts" if value.get("kind") == "career" else ".tungos-test")
    private = json.loads(local_path(value["private_config"], private_root).read_text(encoding="utf-8"))
    pattern = r"career_test_[0-9a-f]{32}" if value.get("kind") == "career" else r"knowledge_grants_[0-9a-f]+"
    if not re.fullmatch(pattern, private.get("database", "")):
        raise ValueError("Only the reserved synthetic Knowledge grant database is approved.")
    code = r"""const fs=require('node:fs');const pg=require(process.argv[1]);const c=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));const expected=process.argv[3];(async()=>{const db=new pg.Client({host:'127.0.0.1',port:56600,user:c.admin,password:c.adminPassword,database:process.argv[4],connectionTimeoutMillis:1500});try{await db.connect();const value=(await db.query('SHOW data_directory')).rows[0].data_directory;if(value.replaceAll('\\','/').toLowerCase()!==expected.replaceAll('\\','/').toLowerCase())throw Error('identity');await db.query('SELECT 1');if(process.argv[5]==='idle'&&(await db.query("SELECT count(*)::int AS n FROM task_run WHERE status IN ('queued','running')")).rows[0].n!==0)throw Error('nonempty_worker_queue');console.log('IDENTITY_READY');}finally{await db.end();}})().catch(()=>{process.exitCode=1;});"""
    process = OwnedProcess([value["node"], "-e", code, str(Path(value["workspace"]) / "VietCareer AI/product/node_modules/pg"), str(credentials), value["cluster"], private["database"], "idle" if plan.get("id") == "career.worker.test" else "read"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, shell=False, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
    try:
        output, _ = process.communicate(timeout=4)
        return process.returncode == 0 and output.strip() == b"IDENTITY_READY"
    finally:
        if process.poll() is None:
            process.kill(); process.wait(timeout=3)
        process.close()


def authenticated_database(plan):
    try:
        return _authenticated_database(plan)
    except (OSError, ValueError, KeyError, subprocess.TimeoutExpired):
        return False


def environment(plan):
    if plan["id"] == "minierp.test":
        from local_security import harden_data_root, require_private_path
        value = plan["configuration"]
        app_runtime = plan["runtime"] / "app-runtime"
        app_runtime.mkdir()
        (app_runtime / "keys").mkdir()
        with (app_runtime / "database-owner.txt").open("x", encoding="utf-8") as marker:
            marker.write(value["database"])
        harden_data_root(app_runtime, plan["runtime"], backup_parent=plan["runtime"])
        require_private_path(app_runtime)
        return {"TUNGOS_TEST_MODE": "1", "TUNGOS_TEST_ROOT": str(app_runtime), "ConnectionStrings__Erp": "Server=lpc:localhost;Database=" + value["database"] + ";Integrated Security=True;Encrypt=True;TrustServerCertificate=True;Connect Timeout=5", "Auth__SigningKey": base64.b64encode(os.urandom(48)).decode("ascii"), "Auth__PublicOrigin": "https://127.0.0.1:15192", "ASPNETCORE_ENVIRONMENT": "Testing", "ASPNETCORE_URLS": "http://127.0.0.1:15192"}
    if plan["id"] in {"career.test", "career.worker.test"}:
        if not authenticated_database(plan):
            raise ValueError("External Career synthetic PG identity/readiness failed; no database adopted or started.")
        value = plan["configuration"]
        if plan["id"] == "career.test":
            with (plan["runtime"] / "career-start.mjs").open("x", encoding="utf-8") as startup:
                startup.write(plan["bootstrap"])
            source_app = Path(value["app"])
            app = plan["runtime"] / "application"
            app.mkdir()
            total = 0
            for path in value["pins"]:
                source = Path(path)
                if source.is_relative_to(source_app):
                    total += source.stat().st_size
                    if total > 64 * 1024 * 1024:
                        raise ValueError("Career source snapshot exceeds 64 MiB; partial output retained.")
                    target = app / source.relative_to(source_app)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with source.open("rb") as origin, target.open("xb") as output:
                        shutil.copyfileobj(origin, output)
                elif source.parent == source_app.parent and source.suffix == ".mjs" or source.is_relative_to(source_app.parent / "providers") or source.is_relative_to(source_app.parent / "lib"):
                    target = plan["runtime"] / source.relative_to(source_app.parent)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with source.open("rb") as origin, target.open("xb") as output:
                        shutil.copyfileobj(origin, output)
            readiness = Path(value["workspace"]) / "VietCareer AI/product/src/app/api/integrations/tungos/readiness/route.ts"
            target = app / "src/app/api/integrations/tungos/readiness/route.ts"
            target.parent.mkdir(parents=True, exist_ok=True)
            with readiness.open("rb") as origin, target.open("xb") as output:
                shutil.copyfileobj(origin, output)
            # Junction creation needs no symbolic-link privilege; targets are fixed read-only dependencies.
            targets = [str(Path(value["workspace"]) / "VietCareer AI/product/node_modules"), str(app / "node_modules"), str(Path(value["workspace"]) / "VietCareer AI/product/node_modules"), str(plan["runtime"] / "node_modules")]
            script = "const fs=require('node:fs');fs.symlinkSync(process.argv[1],process.argv[2],'junction');fs.symlinkSync(process.argv[3],process.argv[4],'junction');"
            helper = OwnedProcess([value["node"], "-e", script, *targets], cwd=plan["runtime"], env={"SystemRoot": os.environ["SystemRoot"], "TEMP": str(plan["runtime"]), "TMP": str(plan["runtime"])}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=subprocess.DEVNULL, shell=False, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
            try:
                helper.communicate(timeout=5)
                if helper.returncode:
                    raise ValueError("Could not create fixed dependency junctions; partial runtime retained.")
            finally:
                if helper.poll() is None:
                    helper.kill(); helper.wait(timeout=3)
                helper.close()
        credentials = json.loads(local_path(Path(value["isolation_root"]) / "credentials.json", value["isolation_root"]).read_text(encoding="utf-8"))
        connection = "postgresql://" + quote(credentials["careerUser"], safe="") + ":" + quote(credentials["careerPassword"], safe="") + "@127.0.0.1:56600/" + value["database"]
        return {"DATABASE_URL": connection, "BETTER_AUTH_SECRET": uuid4().hex + uuid4().hex, "BETTER_AUTH_URL": "http://127.0.0.1:15187", "SIGNUP_MODE": "open", "VC_TEST_DATABASE": "1", "CHATGPT_PLAN_ENABLED": "0", "CAREERVIET_ENABLED": "0", "NEXT_TELEMETRY_DISABLED": "1", "NODE_ENV": "development", "NODE_PATH": os.pathsep.join(str(Path(value["workspace"]) / path) for path in ("VietCareer AI/product/node_modules", "VietCareer AI/node_modules"))}
    if plan["id"] == "interview.test":
        value = plan["configuration"]
        return {"ConnectionStrings__Practice": "Server=localhost;Database=" + value["database"] + ";Integrated Security=True;Encrypt=True;TrustServerCertificate=True;Connect Timeout=5", "Startup__IsolatedDatabase": value["database"], "Startup__IsolatedRuntimeDirectory": str(plan["runtime"] / "app-runtime"), "Runner__IsolationVerified": "false", "AI__Provider": "", "ASPNETCORE_ENVIRONMENT": "Development", "ASPNETCORE_URLS": "http://127.0.0.1:15188"}
    if plan["id"] == "hsk.test":
        source = local_path(plan["configuration"]["database"], Path(plan["configuration"]["workspace"]) / "TungOS/tests/artifacts")
        target = plan["runtime"] / "hsk-content.sqlite"
        if target.exists():
            raise ValueError("HSK snapshot destination must be NEW.")
        deadline = time.monotonic() + 10
        def progress(_status, _remaining, _total):
            if time.monotonic() >= deadline:
                raise ValueError("HSK test snapshot exceeded 10 seconds; partial output retained.")
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=1)) as origin, closing(sqlite3.connect(target)) as output:
            output.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
            origin.backup(output, pages=128, progress=progress, sleep=.01)
            if output.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("HSK fixture snapshot integrity failed.")
        return {"HSK_RUNTIME_DIR": str(plan["runtime"]), "HSK_API_PORT": "15189", "HSK_LOCAL_PREVIEW": "0", "HSK_ADMIN_TOKEN": uuid4().hex + uuid4().hex, "HSK_REVIEWERS_JSON": "[]", "NODE_ENV": "development"}
    if plan["id"] == "postgres.test":
        return {}
    if not authenticated_database(plan):
        raise ValueError("Authenticated test database identity/readiness failed.")
    value = plan["configuration"]
    private = json.loads(Path(value["private_config"]).read_text(encoding="utf-8"))
    connection = private["connection"]
    fields = dict(part.split("=", 1) for part in connection.split(";") if "=" in part)
    if fields.get("Host") != "127.0.0.1" or fields.get("Port") != "56600" or fields.get("Database") != private["database"]:
        raise ValueError("Private connection must match the authenticated fixture database.")
    return {"ConnectionStrings__Knowledge": connection, "Knowledge__KeyDirectory": str(plan["runtime"] / "keys"), "Knowledge__WebRootPath": value["webroot"], "Knowledge__ChatModel": "", "Knowledge__EmbeddingModel": "", "ASPNETCORE_ENVIRONMENT": "Production", "ASPNETCORE_URLS": "http://127.0.0.1:15186"}
