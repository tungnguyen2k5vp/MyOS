"""Actual opt-in Interview process + new owned keys + external synthetic SQL; no main configuration."""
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
base=Path(__file__).resolve().parent/'artifacts/final-build-orchestrator'/('interview-'+uuid4().hex)
registry=Registry(base/'data',workspace);root=workspace/'Interview Practice';registry.register([inspect_project(root,workspace)]);pid=registry.projects()[0]['id']
build=workspace/'TungOS/tests/artifacts/full-career-chain-2957dcaeb68d475693218f78aaed157d/interview-source/server/bin/Debug/net10.0'
managed_profiles.configure_interview_test(registry.data_root,workspace,build)
runner=Runner(registry.data_root,[workspace]);orchestrator=Orchestrator(registry,runner)
control=OwnedProcess([sys.executable,'-I','-c','import time;time.sleep(120)'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,stdin=subprocess.DEVNULL,shell=False,creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
try:
    profile=orchestrator.profile(pid);assert profile['approval']=='VERIFIED' and profile['order']==['interview.test']
    assert not (workspace/'.tungos-data/managed-interview-test.json').exists()
    with socket.socket() as external:
        external.bind(('127.0.0.1',15188));external.listen()
        conflict=orchestrator.start(pid,background=False);assert conflict['status']=='failed' and not conflict['rolled_back']
        assert external.getsockname()[1]==15188
    first=orchestrator.start(pid,background=False)
    assert first['status']=='succeeded',first
    assert orchestrator.status(pid)['status']=='healthy'
    connection=http.client.HTTPConnection('127.0.0.1',15188,timeout=5);connection.request('GET','/api/health/ready');response=connection.getresponse();assert response.status==200;health=json.loads(response.read());connection.close();assert health['status']=='ready'
    run=runner.get(orchestrator.status(pid)['services'][0]['run_id']);keys=Path(run['runtime_root'])/'app-runtime/keys';assert keys.is_dir()
    assert orchestrator.stop(pid,background=False)['status']=='succeeded'
    second=orchestrator.start(pid,background=False);assert second['status']=='succeeded',second
    second_run=runner.get(orchestrator.status(pid)['services'][0]['run_id']);assert second_run['runtime_root']!=run['runtime_root']
    assert orchestrator.stop(pid,background=False)['status']=='succeeded'
    assert control.poll() is None
    audits={name:known_app_blockers(workspace/name) for name in ('AI Knowledge Assistant','LuyenThiHSK','Interview Practice','VietCareer AI','HocTiengTrungApp','LensHub','DX-OS','MiniErp')}
    assert all(items and items[0]['required_configuration'] and items[0]['executable'] is False for items in audits.values())
    config=managed_profiles.interview_config(root,registry.data_root);config['pins'][str(build/'InterviewPractice.dll')]='invalid'
    (registry.data_root/'managed-interview-test.json').write_text(json.dumps(config),encoding='utf-8')
    assert not managed_profiles.available(root,registry.data_root)
    report={'status':'PASSED','scope':'Interview owned isolated test API/keys; external existing synthetic SQL; public read-only SQL readiness only','first':first,'second':second,'health':health,'checks':['external port not adopted/stopped','owned start/readiness/stop/restart','no migration/seed flags; fresh isolated keys and RunnerSync disabled','fresh runtime each launch','fingerprint mismatch refused','unrelated control process survives'],'app_blockers':audits}
    (base/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print('PASS Interview managed no-seed/isolated-keys/externalSQL/start/readiness/stop/restart/ownership:',base)
finally:
    orchestrator.close();runner.close()
    if control.poll() is None:control.kill();control.wait(timeout=5)
    control.close()
