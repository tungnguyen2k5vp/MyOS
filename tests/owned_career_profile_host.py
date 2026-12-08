"""Own strict Next + actual idle worker until explicit chain completion; PG stays external."""
import http.client,json,sys,time
from pathlib import Path
from uuid import uuid4
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core import Registry,inspect_project
from runner import Runner
from orchestrator import Orchestrator
import managed_profiles
workspace=Path(__file__).resolve().parents[2];fixture=workspace/'TungOS/tests/artifacts/final-build-orchestrator/career-worker-47fc145de9434b4a8d43b3cce8b7e611'
base=Path(__file__).resolve().parent/'artifacts/final-build-orchestrator'/('career-shared-host-'+uuid4().hex)
registry=Registry(base/'data',workspace);root=workspace/'VietCareer AI';registry.register([inspect_project(root,workspace)]);pid=registry.projects()[0]['id'];managed_profiles.configure_career_test(registry.data_root,workspace,fixture)
runner=Runner(registry.data_root,[workspace]);orchestrator=Orchestrator(registry,runner)
try:
 result=orchestrator.start(pid,background=False);assert result['status']=='succeeded',result
 connection=http.client.HTTPConnection('127.0.0.1',15187,timeout=20);connection.request('GET','/api/integrations/tungos/readiness');response=connection.getresponse();assert response.status==200;readiness=json.loads(response.read());connection.close();assert readiness['database']['ready']
 report={'status':'READY','base':str(base),'data_root':str(registry.data_root),'source_url':'http://127.0.0.1:15187','worker_url':'http://127.0.0.1:15190','worker_fixture':str(fixture),'database_marker':str(fixture/'worker-fixture.json'),'readiness':readiness,'scope':'Owned strict Next + real source idle worker; external owned testPG; no AI/native parser jobs queued'}
 (base/'ready.json').write_text(json.dumps(report,indent=2),encoding='utf-8');print(json.dumps(report),flush=True)
 deadline=time.monotonic()+3600
 while time.monotonic()<deadline and not (base/'request-stop').exists():time.sleep(.2)
finally:orchestrator.close();runner.close();print('OWNED_STRICT_CAREER_HOST_STOPPED',flush=True)
