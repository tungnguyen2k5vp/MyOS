"""Actual opt-in Career Next process + new owned output + external synthetic PostgreSQL; no main configuration."""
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
base=Path(__file__).resolve().parent/'artifacts/final-build-orchestrator'/('career-'+uuid4().hex)
registry=Registry(base/'data',workspace);root=workspace/'VietCareer AI';registry.register([inspect_project(root,workspace)]);pid=registry.projects()[0]['id']
managed_profiles.configure_career_test(registry.data_root,workspace)
runner=Runner(registry.data_root,[workspace]);orchestrator=Orchestrator(registry,runner)
control=OwnedProcess([sys.executable,'-I','-c','import time;time.sleep(120)'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,shell=False,creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
try:
    profile=orchestrator.profile(pid);assert profile['approval']=='VERIFIED' and profile['order']==['career.test']
    assert not (workspace/'.tungos-data/managed-career-test.json').exists()
    with socket.socket() as external:
        external.bind(('127.0.0.1',15187));external.listen()
        conflict=orchestrator.start(pid,background=False);assert conflict['status']=='failed' and not conflict['rolled_back']
        assert external.getsockname()[1]==15187
    first=orchestrator.start(pid,background=False)
    assert first['status']=='succeeded',first
    assert orchestrator.status(pid)['status']=='healthy'
    connection=http.client.HTTPConnection('127.0.0.1',15187,timeout=5);connection.request('GET','/api/health/live');response=connection.getresponse();assert response.status==200;health=json.loads(response.read());connection.close();assert health['status']=='ok'
    run=runner.get(orchestrator.status(pid)['services'][0]['run_id']);output=Path(run['runtime_root'])/'application'/'.tungos-next';assert output.is_dir()
    assert orchestrator.stop(pid,background=False)['status']=='succeeded'
    second=orchestrator.start(pid,background=False);assert second['status']=='succeeded',second
    second_run=runner.get(orchestrator.status(pid)['services'][0]['run_id']);assert second_run['runtime_root']!=run['runtime_root']
    assert orchestrator.stop(pid,background=False)['status']=='succeeded'
    assert control.poll() is None
    assert managed_profiles.authenticated_database({'configuration':managed_profiles.career_config(root,registry.data_root)})
    audits={name:known_app_blockers(workspace/name) for name in ('AI Knowledge Assistant','LuyenThiHSK','Interview Practice','VietCareer AI','HocTiengTrungApp','LensHub','DX-OS','MiniErp')}
    assert all(items and items[0]['required_configuration'] and items[0]['executable'] is False for items in audits.values())
    config=managed_profiles.career_config(root,registry.data_root);config['pins'][config['private_config']]='invalid'
    (registry.data_root/'managed-career-test.json').write_text(json.dumps(config),encoding='utf-8')
    assert not managed_profiles.available(root,registry.data_root)
    report={'status':'PASSED','scope':'Career owned Next test runtime/output; prelaunch authenticated external synthetic PG identity and HTTP live only; worker readiness not claimed','first':first,'second':second,'health':health,'checks':['external port not adopted/stopped','owned start/readiness/stop/restart','no migration/seed command; fresh guarded Next output','fresh runtime each launch','fingerprint mismatch refused','unrelated control process survives'],'app_blockers':audits}
    (base/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print('PASS Career managed guarded Next/externalPG/live/start/stop/restart/ownership:',base)
finally:
    orchestrator.close();runner.close()
    if control.poll() is None:control.kill();control.wait(timeout=5)
    control.close()
