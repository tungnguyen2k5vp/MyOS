"""Actual isolated full Next Career -> isolated TungOS browser; scheduler remains stopped."""
import os
from pathlib import Path
import subprocess
import sys
import threading
from http.server import ThreadingHTTPServer
from uuid import uuid4
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from server import Hub,Handler
from core import inspect_project
artifact=ROOT/'tests'/'artifacts'/('career-integrations-ui-'+uuid4().hex)
artifact.mkdir(parents=True)
hub=Hub(ROOT.parent,artifact/'data')
hub.registry.register([inspect_project(ROOT.parent/'VietCareer AI',ROOT.parent)])
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
server.hub=hub
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    subprocess.run(['node',str(ROOT/'tests'/'check_career_integrations_ui.cjs')],cwd=ROOT,check=True,env={**os.environ,'TUNGOS_URL':f'http://127.0.0.1:{server.server_port}','TUNGOS_DATA_ROOT':str(artifact/'data'),'CAREER_UI_ARTIFACT':str(artifact),'CAREER_URL':'http://127.0.0.1:15187'})
    for file in (artifact/'data').rglob('*'):
        if file.is_file() and file.suffix in {'.db','.sqlite','.sqlite3'}:
            assert b'CAREERUI_PRIVATE_BODY_ONLY_AT_SOURCE_561942' not in file.read_bytes(),'Source body must not be cached in core DB'
    print('No source body persisted in core database. Artifact:',artifact)
finally:
    server.shutdown()
    server.server_close()
    hub.close()
