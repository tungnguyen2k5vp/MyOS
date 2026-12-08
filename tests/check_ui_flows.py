"""Isolated browser flows; retained artifacts, no scheduler or external requests."""
import os
from pathlib import Path
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import inspect_project, now
from server import Handler, Hub

class Fixture(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header('Content-Length', '2')
        self.end_headers()
        self.wfile.write(b'OK')
    def log_message(self, *_):
        pass

def main():
    artifact = ROOT / 'tests' / 'artifacts' / ('ui-flows-' + uuid4().hex)
    artifact.mkdir(parents=True)
    fixture = ThreadingHTTPServer(('127.0.0.1', 0), Fixture)
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    hub = Hub(ROOT.parent, artifact / 'data')
    server.hub = hub
    project = inspect_project(ROOT, ROOT.parent)
    hub.registry.register([project])
    hub.registry.configure_project(project['id'], {'app_url': f'http://127.0.0.1:{fixture.server_port}/health'})
    hub.operations._notify({'id': 'isolated-browser-event', 'message': 'Isolated browser event', 'created_at': now(), 'severity': 'info', 'read': False, 'status': 'succeeded'})
    for service in (fixture, server):
        threading.Thread(target=service.serve_forever, daemon=True).start()
    env = {**os.environ, 'TUNGOS_URL': f'http://127.0.0.1:{server.server_port}', 'TUNGOS_DATA_ROOT': str(artifact / 'data'), 'TUNGOS_FLOW_ARTIFACT': str(artifact)}
    try:
        subprocess.run(['node', str(ROOT / 'tests' / 'check_ui_flows.cjs')], env=env, cwd=ROOT, check=True)
    finally:
        for service in (server, fixture):
            service.shutdown()
            service.server_close()
        hub.close()
    print('Retained isolated artifacts:', artifact)

if __name__ == '__main__':
    main()
