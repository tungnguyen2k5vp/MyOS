"""Browser rehearsal of a restored copy. Never accepts the main runtime as input."""
import os
from pathlib import Path
import subprocess
import sys
import threading
from http.server import ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from server import Handler, Hub

data = Path(sys.argv[1]).resolve(strict=True)
assert data.is_relative_to(ROOT / "tests" / "artifacts"), "Only retained test restore destinations are allowed"
assert (data / "restore-report.json").is_file(), "Choose a verified new restore destination"
hub = Hub(ROOT.parent, data)
assert hub.registry.settings()["scheduler_settings"]["enabled"] is False
before = len(hub.operations.schedule_runs())
server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
server.hub = hub
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
hub.operations.start()
try:
    subprocess.run(["node", str(ROOT / "tests" / "check_ui.cjs")], cwd=ROOT, check=True, env={**os.environ,
        "TUNGOS_URL": f"http://127.0.0.1:{server.server_port}", "TUNGOS_DATA_ROOT": str(data)})
    assert len(hub.operations.schedule_runs()) == before, "Restored schedules replayed"
    print("PASS restored browser access with global scheduler disabled; main runtime untouched")
finally:
    server.shutdown()
    thread.join(timeout=5)
    server.server_close()
    hub.close()
