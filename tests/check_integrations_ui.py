"""Isolated core + actual isolated Knowledge server; no scheduler, real-user grant or data."""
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
artifact=ROOT/'tests'/'artifacts'/('integration-ui-'+uuid4().hex)
artifact.mkdir(parents=True)
hub=Hub(ROOT.parent,artifact/'data')
hub.registry.register([inspect_project(ROOT.parent/'AI Knowledge Assistant',ROOT.parent)])
server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
server.hub=hub
threading.Thread(target=server.serve_forever,daemon=True).start()
try:
    subprocess.run(['node',str(ROOT/'tests'/'check_integrations_ui.cjs')],cwd=ROOT,check=True,env={**os.environ,'TUNGOS_URL':f'http://127.0.0.1:{server.server_port}','TUNGOS_DATA_ROOT':str(artifact/'data'),'INTEGRATION_UI_ARTIFACT':str(artifact),'KNOWLEDGE_URL':'http://127.0.0.1:15186'})
finally:
    server.shutdown()
    server.server_close()
    hub.close()
