"""Actual opt-in HSK process + new owned SQLite snapshot; no main configuration."""
from contextlib import closing
import hashlib,http.client,json,socket,sqlite3,subprocess,sys,time
from pathlib import Path
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Registry,inspect_project
from runner import Runner
from orchestrator import Orchestrator,known_app_blockers
from windows_process import OwnedProcess
import managed_profiles
workspace=Path(__file__).resolve().parents[2]
base=Path(__file__).resolve().parent/'artifacts/final-build-orchestrator'/('hsk-'+uuid4().hex)
registry=Registry(base/'data',workspace);root=workspace/'LuyenThiHSK';registry.register([inspect_project(root,workspace)]);pid=registry.projects()[0]['id']
fixture=workspace/'TungOS/tests/artifacts/hsk-final-c0b7eca2ca6f4d7a88cbe0ab485caf94'
source=fixture/'api/hsk-content.sqlite';source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
managed_profiles.configure_hsk_test(registry.data_root,workspace,fixture)
runner=Runner(registry.data_root,[workspace]);orchestrator=Orchestrator(registry,runner)
control=OwnedProcess([sys.executable,'-I','-c','import time;time.sleep(120)'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,shell=False,creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
try:
    profile=orchestrator.profile(pid);assert profile['approval']=='VERIFIED' and profile['order']==['hsk.test']
    assert not (workspace/'.tungos-data/managed-hsk-test.json').exists()
    with socket.socket() as external:
        external.bind(('127.0.0.1',15189));external.listen()
        conflict=orchestrator.start(pid,background=False);assert conflict['status']=='failed' and not conflict['rolled_back']
        assert external.getsockname()[1]==15189
    first=orchestrator.start(pid,background=False)
    assert first['status']=='succeeded',first
    assert orchestrator.status(pid)['status']=='healthy'
    connection=http.client.HTTPConnection('127.0.0.1',15189,timeout=5);connection.request('GET','/api/health');response=connection.getresponse();assert response.status==200;health=json.loads(response.read());connection.close();assert health['storage']=='sqlite'
    connection=http.client.HTTPConnection('127.0.0.1',15189,timeout=5);connection.request('GET','/api/hsk/exams');response=connection.getresponse();assert response.status==200;catalog=json.loads(response.read());connection.close()
    run=runner.get(orchestrator.status(pid)['services'][0]['run_id']);snapshot=Path(run['runtime_root'])/'hsk-content.sqlite';assert snapshot!=source and snapshot.exists()
    with closing(sqlite3.connect(snapshot.as_uri()+'?mode=ro',uri=True)) as db:assert db.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
    assert orchestrator.stop(pid,background=False)['status']=='succeeded'
    second=orchestrator.start(pid,background=False);assert second['status']=='succeeded',second
    second_run=runner.get(orchestrator.status(pid)['services'][0]['run_id']);assert second_run['runtime_root']!=run['runtime_root']
    assert orchestrator.stop(pid,background=False)['status']=='succeeded'
    assert control.poll() is None and hashlib.sha256(source.read_bytes()).hexdigest()==source_hash
    audits={name:known_app_blockers(workspace/name) for name in ('AI Knowledge Assistant','LuyenThiHSK','Interview Practice','VietCareer AI','HocTiengTrungApp','LensHub','DX-OS','MiniErp')}
    assert all(items and items[0]['required_configuration'] and items[0]['executable'] is False for items in audits.values())
    config=managed_profiles.hsk_config(root,registry.data_root);config['pins'][str(source)]='invalid'
    (registry.data_root/'managed-hsk-test.json').write_text(json.dumps(config),encoding='utf-8')
    assert not managed_profiles.available(root,registry.data_root)
    report={'status':'PASSED','scope':'HSK owned test API, new SQLite snapshot each run; public read-only health/catalog only','first':first,'second':second,'health':health,'catalog_keys':list(catalog) if isinstance(catalog,dict) else ['list'],'checks':['external port not adopted/stopped','owned start/readiness/stop/restart','source fixture DB unchanged','fresh runtime each launch','fingerprint mismatch refused','unrelated control process survives'],'app_blockers':audits}
    (base/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print('PASS HSK managed snapshot/start/readiness/stop/restart/ownership and concrete app blockers:',base)
finally:
    orchestrator.close();runner.close()
    if control.poll() is None:control.kill();control.wait(timeout=5)
    control.close()
