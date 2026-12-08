"""Actual source idle worker heartbeat; explicit NEW empty synthetic DB fixture only."""
import http.client,json,socket,sys,time
from pathlib import Path
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Registry,inspect_project
from runner import Runner
from orchestrator import Orchestrator
import managed_profiles
workspace=Path(__file__).resolve().parents[2]
fixture=Path(sys.argv[1]).resolve(strict=True);worker_only='--worker-only' in sys.argv
base=Path(__file__).resolve().parent/'artifacts/final-build-orchestrator'/('career-worker-check-'+uuid4().hex)
registry=Registry(base/'data',workspace);root=workspace/'VietCareer AI';registry.register([inspect_project(root,workspace)]);pid=registry.projects()[0]['id']
managed_profiles.configure_career_test(registry.data_root,workspace,fixture)
runner=Runner(registry.data_root,[workspace]);orchestrator=Orchestrator(registry,runner)
try:
    profile=orchestrator.profile(pid);assert profile['order']==['career.worker.test','career.test']
    result=orchestrator.start(pid,service_id='career.worker.test' if worker_only else None,background=False);assert result['status']=='succeeded',result
    connection=http.client.HTTPConnection('127.0.0.1',15190,timeout=5);connection.request('GET','/');response=connection.getresponse();assert response.status==200;heartbeat=json.loads(response.read());connection.close();assert heartbeat['ready'] is True
    if not worker_only:
        connection=http.client.HTTPConnection('127.0.0.1',15187,timeout=15);connection.request('GET','/api/health/ready');response=connection.getresponse();assert response.status==200;ready=json.loads(response.read());connection.close();assert ready['status']=='ready'
        connection=http.client.HTTPConnection('127.0.0.1',15187,timeout=20);connection.request('GET','/api/integrations/tungos/readiness');response=connection.getresponse();assert response.status==200;public_readiness=json.loads(response.read());connection.close();assert public_readiness['application']=='career' and public_readiness['database']['ready'] is True
        (base/'public-readiness.json').write_text(json.dumps(public_readiness,indent=2),encoding='utf-8')
    runs=[runner.get(item['run_id']) for item in orchestrator.status(pid)['services']]
    worker=next(item for item in runs if item['recipe_id']=='career.worker.test');assert 'worker_started' in worker['log']
    assert orchestrator.stop(pid,background=False)['status']=='succeeded'
    assert managed_profiles.authenticated_database({'configuration':managed_profiles.career_config(root,registry.data_root)})
    report={'status':'PASSED','worker_only':worker_only,'fixture':str(fixture),'scope':'Actual source worker idle heartbeat in NEW empty test DB; child parsing/provider execution denied/unverified','heartbeat':heartbeat,'start':result,'profile':profile,'runs':[{k:r[k] for k in ('id','recipe_id','status','runtime_root')} for r in runs]}
    (base/'result.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print('PASS actual source Career worker'+(' + Next source ready' if not worker_only else '')+':',base)
finally:orchestrator.close();runner.close()
