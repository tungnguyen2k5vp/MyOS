"""Retained isolated UX fixture. Existing project sources are inspected read-only."""
import json
import subprocess
import threading
from pathlib import Path
import sys
from http.server import ThreadingHTTPServer
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import inspect_project, now
from server import Handler, Hub


def main():
    artifact = ROOT / 'tests' / 'artifacts' / ('ux-polish-' + uuid4().hex)
    artifact.mkdir(parents=True)
    hub = Hub(ROOT.parent, artifact / 'data')
    hub.registry.register([inspect_project(path, ROOT.parent) for path in (ROOT, ROOT.parent / 'EnglishFlow')])
    hub.registry.save_settings({'scheduler_settings': {'enabled': False}})
    hub.registry.productivity_save({'kind': 'note', 'title': 'Fixture ghi chú UX', 'content': 'Dữ liệu thử cô lập để kiểm tra điều hướng.', 'tags': ['fixture']})
    hub.registry.productivity_save({'kind': 'todo', 'title': 'Fixture công việc UX', 'content': 'Bản thử giữ nguyên dữ liệu chính.', 'status': 'in_progress', 'done': False})
    hub.operations._notify({'id': 'ux-fixture-event', 'message': 'Fixture kiểm tra hoàn tất', 'created_at': now(), 'severity': 'info', 'status': 'succeeded', 'read': False})
    source = hub.education.register_source({'catalog_id': 'hsk-original-sample'})
    hub.education.stage(source['id'])
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    server.hub = hub
    info = {'base': f'http://127.0.0.1:{server.server_port}', 'artifact': str(artifact), 'data': str(artifact / 'data'), 'fixture': True}
    (artifact / 'fixture.json').write_text(json.dumps(info, indent=2), encoding='utf-8')
    print(json.dumps(info), flush=True)
    try:
        if '--check' in sys.argv:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                subprocess.run(['node', str(ROOT / 'tests/check_ux_polish.cjs'), str(artifact / 'fixture.json'), 'after'], cwd=ROOT, check=True, timeout=180)
            finally:
                server.shutdown()
        else:
            server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        hub.close()


if __name__ == '__main__':
    main()
