"""Actual source+DPAPI+browser filtered search and typed refs, all writes isolated."""
from pathlib import Path
import os,subprocess,sys,time,uuid,threading
from http.server import ThreadingHTTPServer
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from server import Hub,Handler
from core import inspect_project
from managed_profiles import configure_test
artifact=ROOT/'tests'/'artifacts'/('knowledge-advanced-ui-'+uuid.uuid4().hex);artifact.mkdir();data=artifact/'data';data.mkdir();workspace=ROOT.parent
runtime=Path((ROOT/'tests/artifacts/knowledge-grants-runtime-path.txt').read_text().strip());build=Path((ROOT/'tests/artifacts/knowledge-f3-build-path.txt').read_text().strip())/'bin'/'KnowledgeAssistant'/'debug'
configure_test(data,workspace,workspace/'.tungos-test/postgres-2457798ec24b4267a1cf9a2960a86181',runtime,build)
hub=Hub(workspace,data);hub.registry.register([inspect_project(workspace/'AI Knowledge Assistant',workspace)])
server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.hub=hub
threading.Thread(target=server.serve_forever,daemon=True).start()
def start(recipe):
 run=hub.runner.service_start(workspace/'AI Knowledge Assistant',recipe)
 for _ in range(160):
  state=hub.runner.get(run['id'])
  if state.get('service_status')=='healthy':return
  if state['status'] in {'failed','succeeded','cancelled','interrupted'}:raise RuntimeError('Owned source service exited')
  time.sleep(.25)
 raise RuntimeError('Owned service readiness timeout')
try:
 start('postgres.test');start('knowledge.test')
 subprocess.run(['node',str(ROOT/'tests/check_knowledge_advanced_ui.cjs')],cwd=ROOT,check=True,env={**os.environ,'KNOWLEDGE_ADVANCED_ARTIFACT':str(artifact),'TUNGOS_URL':f'http://127.0.0.1:{server.server_port}'})
 for file in data.rglob('*'):
  if file.is_file() and file.suffix in {'.db','.sqlite','.sqlite3'}:assert b'ADVANCED_SOURCE_PRIVATE_TEXT_479142' not in file.read_bytes(),'Source content persisted in core'
finally:
 server.shutdown();server.server_close();hub.close()
print('Actual source/core browser and no-content-cache check passed; owned services closed:',artifact)
