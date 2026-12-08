"""Provision ONE new retained test cluster. No existing cluster/database is modified."""
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
from uuid import uuid4

workspace = Path(__file__).resolve().parents[2]
binary = workspace / "AI Knowledge Assistant/.local/pg-package/package/native/bin"
root = workspace / ".tungos-test" / ("postgres-" + uuid4().hex)
root.mkdir(parents=True, exist_ok=False)
cluster = root / "cluster"
with socket.socket() as listener:
    listener.bind(("127.0.0.1", 0))
    port = listener.getsockname()[1]
admin = "tungos_admin_" + uuid4().hex[:12]
password = secrets.token_urlsafe(36)
pwfile = root / "init-password.txt"
with pwfile.open("x", encoding="ascii") as stream:
    stream.write(password)
os.chmod(pwfile, 0o600)
credentials = {"host": "127.0.0.1", "port": port, "admin": admin, "adminPassword": password,
    "knowledgeUser": "knowledge_test_" + uuid4().hex[:10], "knowledgePassword": secrets.token_urlsafe(36),
    "knowledgeDatabase": "knowledge_test_" + uuid4().hex[:10],
    "careerUser": "career_test_" + uuid4().hex[:10], "careerPassword": secrets.token_urlsafe(36),
    "careerDatabase": "career_test_" + uuid4().hex[:10], "cluster": str(cluster)}
secret = root / "credentials.json"
with secret.open("x", encoding="utf-8") as stream:
    json.dump(credentials, stream)
os.chmod(secret, 0o600)
marker = {"purpose": "TungOS isolated integration test ONLY", "root": str(root), "cluster": str(cluster), "port": port,
    "host": "127.0.0.1", "secretFile": str(secret), "binary": str(binary), "retained": True}
(root / "isolation.json").write_text(json.dumps(marker, indent=2), encoding="utf-8")
for name in ["initdb.exe", "pg_ctl.exe"]:
    if not (binary / name).is_file():
        raise RuntimeError("Existing PostgreSQL binary missing; no install attempted")
with (root / "provision.log").open("x", encoding="utf-8") as log:
    subprocess.run([str(binary / "initdb.exe"), "-D", str(cluster), "-U", admin, "--pwfile", str(pwfile),
        "--auth-local=scram-sha-256", "--auth-host=scram-sha-256", "--encoding=UTF8", "--locale=C"], check=True, stdout=log, stderr=log)
    subprocess.run([str(binary / "pg_ctl.exe"), "-D", str(cluster), "-l", str(root / "postgres.log"),
        "-o", f"-h 127.0.0.1 -p {port}", "-w", "start"], check=True, stdout=log, stderr=log)
node = r'''
const fs=require('node:fs');const {Client}=require(process.argv[1]);const c=JSON.parse(fs.readFileSync(process.argv[2],'utf8'));
(async()=>{const db=new Client({host:c.host,port:c.port,user:c.admin,password:c.adminPassword,database:'postgres'});await db.connect();
const actual=(await db.query('SHOW data_directory')).rows[0].data_directory;
if(require('node:path').resolve(actual)!==require('node:path').resolve(c.cluster))throw Error('ISOLATION GUARD: wrong cluster');
for(const kind of ['knowledge','career']){const user=c[kind+'User'],name=c[kind+'Database'],pass=c[kind+'Password'];
if(!/^[a-z0-9_]+$/.test(user+name)||!/^[A-Za-z0-9_-]+$/.test(pass))throw Error('invalid generated identity');
await db.query(`CREATE ROLE ${user} LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD '${pass}'`);
await db.query(`CREATE DATABASE ${name} OWNER ${user}`);}
await db.end();})().catch(()=>{console.error('Isolated role/database provisioning failed; retained logs/cluster, no cleanup');process.exitCode=1});
'''
pg = workspace / "VietCareer AI/product/node_modules/pg/lib/index.js"
subprocess.run(["node", "-e", node, str(pg), str(secret)], check=True)
print(json.dumps(marker, ensure_ascii=True))
