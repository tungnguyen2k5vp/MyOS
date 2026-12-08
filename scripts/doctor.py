"""Read-only TungOS diagnostics. python -B scripts/doctor.py [--data-root PATH]."""
import argparse
from contextlib import closing
from http.client import HTTPConnection
import json
import os
import shutil
from pathlib import Path
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core import confine, BACKUP_APP_VERSION

parser = argparse.ArgumentParser(description="Read-only TungOS runtime and SQLite diagnostics")
parser.add_argument("--data-root", type=Path, default=ROOT.parent / ".tungos-data")
args = parser.parse_args()
try:
    data = confine(args.data_root, [args.data_root])
    disk = shutil.disk_usage(data)
except (OSError, ValueError):
    print(json.dumps({"ok": False, "error": "Data root không tồn tại hoặc không phải thư mục thật. Kiểm tra --data-root; doctor không tạo hay sửa dữ liệu."}, ensure_ascii=False))
    raise SystemExit(1)
report = {"version": BACKUP_APP_VERSION, "classification": "PREVIEW", "data_root": str(data), "python": sys.version.split()[0], "platform": os.name,
    "runtime_tools": {name: shutil.which(name) for name in ('python', 'node', 'git', 'dotnet', 'java')},
    "disk": {"free_bytes": disk.free, "total_bytes": disk.total, "warning": "Dưới 1 GiB trống; tránh build/backup lớn." if disk.free < 1024**3 else None},
    "recovery": "Giữ nguyên dữ liệu. Khi port bận chọn -Port riêng; không dừng process ngoài. Restore vào thư mục mới và kiểm tra trước khi dùng.", "checks": []}
if os.name == "nt":
    try:
        from local_security import require_private_path
        require_private_path(data)
        require_private_path(data / "pairing-secret.txt")
        report["checks"].append({"name": "windows_data_acl", "ok": True, "scope": "Current Windows user and SYSTEM only"})
    except (OSError, ValueError):
        report["checks"].append({"name": "windows_data_acl", "ok": False, "message": "DACL cần kiểm tra. Chạy bản TungOS mới bằng đúng tài khoản sở hữu; giữ lại bản SDDL trước khi đổi quyền."})
try:
    runtime_path = confine(data / "runtime.json", [data])
    if runtime_path.stat().st_size > 4096:
        raise ValueError("Runtime metadata exceeds limit")
    runtime = json.loads(runtime_path.read_text(encoding="utf-8"))
    port = runtime.get("port")
    if type(port) is not int or not 1024 <= port <= 65535:
        raise ValueError("Invalid runtime port")
    with closing(HTTPConnection("127.0.0.1", port, timeout=2)) as connection:
        connection.request("GET", "/health", headers={"Connection": "close"})
        response = connection.getresponse()
        raw = response.read(4097)
        value = json.loads(raw) if len(raw) <= 4096 else {}
        matched = response.status == 200 and value.get("instance") == runtime.get("instance")
        report["checks"].append({"name": "runtime_instance", "ok": matched, "port": port, "pid": runtime.get("pid")})
except (OSError, ValueError, KeyError):
    report["checks"].append({"name": "runtime_instance", "ok": False, "message": "Runtime unavailable or invalid. Inspect retained startup logs; no process was stopped."})
for name in ("core.sqlite3", "tasks.sqlite3", "education.sqlite3"):
    try:
        source = confine(data / name, [data])
        deadline = time.monotonic() + 3
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
            db.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
            integrity = db.execute("PRAGMA quick_check").fetchone()[0]
        report["checks"].append({"name": name, "ok": integrity == "ok", "quick_check": integrity})
    except (OSError, ValueError, sqlite3.Error):
        report["checks"].append({"name": name, "ok": False, "message": "Read-only quick check failed or exceeded three seconds."})
print(json.dumps(report, ensure_ascii=False, indent=2))
raise SystemExit(0 if all(item["ok"] for item in report["checks"]) else 1)
