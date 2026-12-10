"""Loopback-only TungOS. No generic shell, arbitrary file endpoint or deletion API."""
import argparse
from contextlib import closing
from datetime import datetime, timedelta, timezone
from http import HTTPStatus
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import socket
import sqlite3
import threading
import time
from urllib.parse import parse_qs, urlsplit
import uuid

from core import Registry, confine, discover, now, redact, BACKUP_APP_VERSION, RESTORE_MARKER
from runner import Runner
from education_store import Education
from integrations import Integrations
from orchestrator import Orchestrator
from productivity_transfer import ProductivityTransfer
from search_control import SearchControl, search_filters, matches as match_search
from entity_links import EntityLinks
from developer_tools import transform
from developer_review import DeveloperReview
from repository_research import RepositoryResearch, ResearchConflict

WEB = Path(__file__).resolve().parent / "web"


class Hub:
    def __init__(self, workspace, data_root):
        workspace = confine(workspace, [workspace])
        data_root = Path(data_root).absolute()
        if data_root == workspace:
            raise ValueError("Chọn thư mục dữ liệu riêng, không dùng toàn workspace.")
        if any(path.is_symlink() or path.is_junction() for path in [data_root, *data_root.parents]):
            raise ValueError("Data root không được đi qua symlink/junction.")
        if (data_root / RESTORE_MARKER).exists():
            try:
                report = confine(data_root / "restore-report.json", [data_root])
                complete = report.stat().st_size <= 131072 and json.loads(report.read_text(encoding="utf-8")).get("status") == "complete"
            except (AttributeError, OSError, ValueError):
                complete = False
            if not complete:
                raise ValueError("Bản khôi phục chưa hoàn tất. Giữ thư mục hiện tại và chọn đích mới để thử lại.")
        data_root.mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            from local_security import harden_data_root
            database = data_root / "core.sqlite3"
            if database.exists():
                database = confine(database, [data_root])
                if database.stat().st_nlink != 1:
                    raise ValueError("Data root database không được là hardlink.")
                with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=1)) as db:
                    row = db.execute("SELECT value FROM settings WHERE key='workspace_roots'").fetchone()
                    if not row or json.loads(row[0]) != [str(workspace)]:
                        raise ValueError("Data root không thuộc workspace đã cấu hình; giữ nguyên và chọn đích riêng.")
            else:
                startup_files = {"server.lock", "runtime.json", "pairing-secret.txt", "managed-test.json", "managed-hsk-test.json", "managed-interview-test.json", "managed-career-test.json", "managed-minierp-test.json"}
                if any(p.name not in startup_files and not (p.name.startswith("startup-") and p.name.endswith(".log")) for p in data_root.iterdir()):
                    raise ValueError("Thư mục có dữ liệu khác. Chọn thư mục riêng cho TungOS.")
            audit = data_root.parent / ".tungos-security"
            audit.mkdir(exist_ok=True)
            self.acl_rollback = harden_data_root(data_root, data_root.parent, backup_parent=audit)
        self.registry = Registry(data_root, workspace)
        self.runner = Runner(self.registry.data_root, [self.registry.workspace])
        self.education = Education(self.registry.data_root, self.registry.workspace)
        self.sessions = {}
        self.login_attempts = []
        self.auth_lock = threading.Lock()
        self.scan_lock = threading.Lock()
        self.scan = {"status": "not_started", "projects": []}
        self.instance = uuid.uuid4().hex
        self.pair_path = self.registry.data_root / "pairing-secret.txt"
        if self.pair_path.is_symlink() or self.pair_path.is_junction():
            raise ValueError("Pairing secret path cannot be a link.")
        try:
            with self.pair_path.open("x", encoding="ascii") as stream:
                stream.write(secrets.token_urlsafe(36))
            os.chmod(self.pair_path, 0o600)
        except FileExistsError:
            pass
        self.pair_secret = self.pair_path.read_text(encoding="ascii").strip()
        if len(self.pair_secret) < 32:
            raise ValueError("Pairing secret file is invalid; preserve it and choose a fresh data root.")
        from operations import Operations
        self.operations = Operations(self.registry)
        self.operations.runner = self.runner
        self.operations.education = self.education
        self.integrations = Integrations(self.registry)
        self.orchestrator = Orchestrator(self.registry, self.runner)
        self.productivity_transfer = ProductivityTransfer(self.registry)
        self.search_control = SearchControl()
        self.links = EntityLinks(self)
        self.developer_review = DeveloperReview(self.registry, self.runner)
        self.research = RepositoryResearch(self.registry, self.operations)

    def begin_scan(self):
        with self.scan_lock:
            if self.scan["status"] == "running":
                return self.scan
            identity = uuid.uuid4().hex
            self.scan = {"id": identity, "status": "running", "created_at": now(), "projects": []}

        def work():
            try:
                projects = discover(self.registry.workspace)
                result = {"id": identity, "status": "succeeded", "created_at": now(), "projects": projects, "expires_at": time.monotonic() + 600}
            except Exception:
                result = {"id": identity, "status": "failed", "projects": [], "error": "Không đọc được workspace. Kiểm tra quyền truy cập và đường dẫn."}
            with self.scan_lock:
                self.scan = result

        threading.Thread(target=work, daemon=True, name="workspace-discovery").start()
        return self.scan

    def close(self):
        self.search_control.close()
        self.orchestrator.close()
        self.operations.close()
        self.runner.close()

    def overview(self):
        projects = self.registry.projects()
        services = self.runner.services()
        notifications = self.operations.notifications({"page_size": 5})
        schedules = self.operations.schedules()
        backups = self.registry.backup_history()
        connections = self.integrations.list()
        with self.registry.db() as db:
            open_todos = db.execute("SELECT COUNT(*) FROM productivity WHERE json_extract(metadata,'$.kind')='todo' AND coalesce(json_extract(metadata,'$.done'),0)=0").fetchone()[0]
            learning_todos = db.execute("SELECT COUNT(*) FROM productivity WHERE json_extract(metadata,'$.kind')='todo' AND EXISTS(SELECT 1 FROM json_each(json_extract(metadata,'$.tags')) WHERE lower(value)='learning')").fetchone()[0]
            links_count = db.execute("SELECT COUNT(*) FROM entity_links").fetchone()[0]
        with self.education._db() as db:
            education = {row[0]: row[1] for row in db.execute("SELECT status,COUNT(*) FROM edu_items GROUP BY status")}
        return {"observed_at": now(), "counts": {
            "projects": len(projects), "dirty_projects": sum(bool(p.get("git", {}).get("dirty")) for p in projects),
            "configured_apps": sum(bool(p.get("app_url")) for p in projects),
            "running_services": sum(s["status"] in {"queued", "running"} for s in services),
            "unread_notifications": notifications["unread_count"],
            "pending_education": sum(education.get(status, 0) for status in ("PARSED", "VALIDATED", "NEEDS_REVIEW")),
            "schedules_enabled": sum(bool(s["enabled"]) for s in schedules), "backups": len(backups),
            "open_todos": open_todos, "learning_todos": learning_todos, "entity_links": links_count,
            "connections": sum(item["state"] == "CONNECTED" for item in connections)},
            "projects": sorted(projects, key=lambda p: p.get("observed_at", ""), reverse=True)[:6],
            "services": services[:10], "notifications": notifications, "education": education,
            "schedules": schedules, "runs": self.runner.list_runs()[:5],
            "disk": self.operations.disk_overview(), "backups": backups[:5], "connections": connections[:5],
            "todos": [{key: item.get(key) for key in ("id", "title", "priority", "status", "due_date")} for item in self.registry.productivity("todo") if not item["done"]][:5]}

    def search(self, query, filters=None):
        filters = search_filters(filters or {})
        if not isinstance(query, str) or not query.strip() or len(query) > 200:
            raise ValueError("Search requires 1?200 characters.")
        query = query.strip()
        with self.auth_lock:
            private = [self.pair_secret, *self.sessions.keys(), *(s["csrf"] for s in self.sessions.values())]

        def clean(value):
            text = str(value or "")
            for secret in private:
                text = text.replace(secret, "[REDACTED]")
            return redact(text)

        needle, matches = query.casefold(), []
        with self.registry.db() as db:
            projects = [json.loads(row[0]) for row in db.execute("SELECT metadata FROM projects ORDER BY root COLLATE NOCASE LIMIT 501")]
        productivity = self.registry.productivity()
        runs = self.runner.list_runs()
        repositories = self.operations.radar_list()
        sources = self.education.sources()
        limited = len(projects) > 500 or len(productivity) == 500 or len(runs) == 200 or len(repositories) == 200

        def add(kind, identity, title, text, page, project_id=None, metadata=None):
            title, text = clean(title), clean(text)
            if needle not in (title + " " + text).casefold():
                return
            item = {"kind": kind, "id": identity, "title": title[:200], "snippet": text[:200], "page": page}
            if project_id:
                item["project_id"] = project_id
            metadata = metadata or {}
            item.update(source="core", entity_type=kind if kind != "productivity" else metadata.get("kind", kind), tags=[clean(tag) for tag in metadata.get("tags", []) if isinstance(tag, str)][:12],
                status=metadata.get("status", "done" if metadata.get("kind") == "todo" and metadata.get("done") else "todo" if metadata.get("kind") == "todo" else metadata.get("root_status", "")),
                updated_at=metadata.get("updated_at", metadata.get("observed_at", "")), created_at=metadata.get("created_at", ""))
            if match_search(item, filters):
                matches.append(item)

        for item in projects[:500]:
            add("project", item["id"], item.get("name"), " ".join(str(item.get(key) or "") for key in ("group", "stack", "root_status")), "projects", item["id"], item)
        for item in productivity:
            add("productivity", item["id"], item.get("title"), " ".join([item.get("content", ""), " ".join(item.get("tags", [])), item.get("kind", "")]), "productivity", item.get("project_id"), item)
        for item in runs:
            add("run", item["id"], item.get("recipe_id"), " ".join(str(item.get(key) or "") for key in ("status", "kind", "service_status", "created_at")), "jobs", item.get("project_id"), {**item, "kind": "run"})
        for item in repositories:
            metadata = item.get("metadata") or {}
            add("repository", item["id"], metadata.get("full_name") or str(item.get("owner", "")) + "/" + str(item.get("repo", "")), " ".join(str(metadata.get(key) or "") for key in ("description", "language", "topics")), "github", metadata={**item, "tags": metadata.get("topics") or []})
        for item in sources:
            add("education_source", item["id"], item.get("name"), " ".join(str(item.get(key) or "") for key in ("catalog_id", "language", "license", "rightsStatus", "processing_status")), "education", metadata={**item, "status": item.get("processing_status", "")})
        return {"query": clean(query), "scope": "TungOS metadata and productivity only; app-owned documents/JD not queried", "items": matches[:50], "limited": limited or len(matches) > 50}

    def health(self):
        with self.registry.db() as db:
            database_ready = db.execute("SELECT 1").fetchone()[0] == 1
        return {"observed_at": now(), "core": {"status": "up", "instance": self.instance},
            "database": {"status": "ready" if database_ready else "error", "scope": "Core SQLite connection"},
            "runner": {"active": sum(r["status"] in {"queued", "running"} for r in self.runner.list_runs())},
            "scheduler": {"running": bool(self.operations.thread and self.operations.thread.is_alive()),
                "enabled": self.registry.settings().get("scheduler_settings", {}).get("enabled", True)},
            "storage": self.operations.disk_overview()["volumes"],
            "applications": [{"id": p["id"], "name": p["name"], "health": p["health"]} for p in self.registry.projects()],
            "providers": {"status": "not_configured", "scope": "TungOS has no AI provider; linked apps retain their own configuration"}}

    def setup(self):
        integrations = self.integrations.list()
        with self.education._db() as db:
            counts = {row[0]: row[1] for row in db.execute("SELECT status,COUNT(*) FROM edu_items GROUP BY status")}
        connected = {item["application_type"] for item in integrations if item["state"] == "CONNECTED"}
        checks = [
            {"name": "Core", "state": "READY", "reason": "Phiên local, API và SQLite đang phản hồi.", "page": "settings"},
            {"name": "Ứng dụng", "state": "CONFIGURATION_AVAILABLE", "reason": "Chỉ profile có fingerprint đã duyệt mới được khởi động. Xem blocker riêng của từng backend/database.", "page": "apps"},
            {"name": "Knowledge grant", "state": "CONFIGURED" if "knowledge" in connected else "GRANT_REQUIRED", "reason": "Cấp knowledge.search trong tài khoản nguồn; mở nguồn cần quyền riêng. Kiểm tra kết nối để xác minh trạng thái hiện tại.", "page": "integrations"},
            {"name": "Career grant", "state": "CONFIGURED" if "career" in connected else "GRANT_REQUIRED", "reason": "Cấp từng quyền đọc JD/hồ sơ/lịch sử trong VietCareer. Không sao chép cookie hoặc dùng tài khoản quản trị.", "page": "integrations"},
            {"name": "Education review", "state": "NEEDS_REVIEW" if counts.get("NEEDS_REVIEW", 0) else "NO_PENDING_ITEMS", "reason": str(counts.get("NEEDS_REVIEW", 0)) + " câu chờ người có chuyên môn duyệt; không tự phê duyệt.", "page": "education"},
            {"name": "Nguồn hạn chế quyền", "state": "BLOCKED_RIGHTS" if counts.get("BLOCKED_RIGHTS", 0) else "NO_BLOCKED_ITEMS", "reason": str(counts.get("BLOCKED_RIGHTS", 0)) + " câu đang cách ly theo quyền sử dụng.", "page": "education"},
            {"name": "EnglishFlow import", "state": "MANUAL_FILE_HANDOFF", "reason": "Xuất gói đã duyệt → mở EnglishFlow → Gói học liệu trên thiết bị → xem trước, nhập và kích hoạt. Không cần sửa JSON nguồn hoặc rebuild app.", "page": "education"},
            {"name": "Backup", "state": "AVAILABLE", "reason": "Sao lưu metadata TungOS; dữ liệu gốc app khác cần phạm vi backup riêng.", "page": "settings"}
        ]
        checks.extend([
            {"name": "Interview Practice", "state": "NOT_CONFIGURED", "reason": "Backend mặc định không seed/migrate. Profile cần SQL đích và cấu hình đã kiểm tra; luồng thủ công/history đã qua database cô lập.", "page": "apps"},
            {"name": "Automation", "state": "READY", "reason": str(sum(bool(s["enabled"]) for s in self.operations.schedules())) + " lịch đang bật. Lịch mới mặc định tắt; core phải chạy để thực thi.", "page": "automation"},
            {"name": "Storage", "state": "READY", "reason": "Đo đường dẫn trong phạm vi được cấp quyền và lập đề xuất, giữ nguyên dữ liệu.", "page": "disk"},
            {"name": "AI provider", "state": "OPTIONAL", "reason": "Core, review, tiện ích và luyện tập thủ công không cần AI key. AI được cấu hình riêng trong từng app.", "page": "settings"}
        ])
        normalized = {"CONFIGURATION_AVAILABLE": "USER_ACTION_REQUIRED", "CONFIGURED": "READY", "NO_PENDING_ITEMS": "READY", "NO_BLOCKED_ITEMS": "READY", "MANUAL_FILE_HANDOFF": "USER_ACTION_REQUIRED", "AVAILABLE": "READY"}
        for check in checks:
            check["state"] = normalized.get(check["state"], check["state"])
            check.update(required_action=check["reason"], impact="Ảnh hưởng module này; core vẫn hoạt động.", last_checked=now(), documentation="/docs/setup")
            application = {"Knowledge grant": "knowledge", "Career grant": "career"}.get(check["name"])
            if application:
                integration = next((item for item in integrations if item["application_type"] == application), None)
                check["last_checked"] = (integration.get("last_request_at") or integration.get("last_success_at")) if integration else None
                if integration:
                    check["state"] = {"CONNECTED": "READY", "UNAVAILABLE": "OFFLINE", "MISCONFIGURED": "ERROR"}.get(integration["state"], "GRANT_REQUIRED")
                    if integration.get("last_error"):
                        check["required_action"] = integration["last_error"] + " " + check["reason"]
        return {"observed_at": now(), "checks": checks, "version": BACKUP_APP_VERSION, "classification": "PREVIEW"}

    def startup_plan(self, project_id):
        profile = self.orchestrator.profile(project_id)
        checks = []
        for service in profile["services"]:
            port = service["expected_port"]
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                probe.settimeout(.2)
                busy = probe.connect_ex(("127.0.0.1", port)) == 0
            checks.append({"service_id": service["id"], "port": port, "port_state": "IN_USE" if busy else "FREE",
                "runtime_exists": Path(service["executable"]).is_file(), "dependencies": service["dependencies"],
                "side_effects": service.get("side_effects", []), "fingerprint": service["fingerprint"]})
        return {"profile": profile, "checks": checks, "observed_at": now(), "order": profile["order"],
            "saved_profile": self.registry.project(project_id).get("startup_profile"), "policy": "Fixed reviewed commands only. No browser credential/path overrides; no service was started."}

    def save_startup(self, project_id, body):
        profile = self.orchestrator.profile(project_id)
        if set(body) != {"service_id"} or profile["approval"] != "VERIFIED" or body["service_id"] not in {"all", *(service["id"] for service in profile["services"])}:
            raise ValueError("Chỉ lưu lựa chọn service trong profile đã duyệt.")
        preference = {"service_id": None if body["service_id"] == "all" else body["service_id"], "fingerprints": {service["id"]: service["fingerprint"] for service in profile["services"]}, "saved_at": now()}
        with self.registry.db() as db:
            db.execute("UPDATE projects SET metadata=json_set(metadata,'$.startup_profile',json(?)) WHERE id=?", (json.dumps(preference), project_id))
        return {"saved": True, "started": False, "preference": preference}

    def startup_selection(self, project_id, body):
        if "service_id" in body:
            return body["service_id"]
        preference = self.registry.project(project_id).get("startup_profile")
        if not preference:
            return None
        profile = self.orchestrator.profile(project_id)
        if preference["fingerprints"] != {service["id"]: service["fingerprint"] for service in profile["services"]}:
            raise ValueError("Profile đã thay đổi; xem lại kế hoạch và lưu lựa chọn mới trước khi chạy.")
        return preference["service_id"]

    def federated_search(self, query, filters=None, cancelled=None):
        filters = search_filters(filters or {})
        cancelled = cancelled or threading.Event()
        result = self.search(query, filters)
        connected = [item for item in self.integrations.list() if any(cap in item["granted_capabilities"] for cap in ("knowledge.search", "career.search")) and item["state"] not in {"DISCONNECTED", "REVOKED", "EXPIRED", "AUTH_REQUIRED"}]
        result["sources"] = []
        result["scope"] = "Dữ liệu TungOS và tối đa hai kết nối Knowledge hoặc Career đã được cấp quyền."
        connected = [item for item in connected if (not filters.get("source") or item["application_type"] == filters["source"])
            and (not filters.get("project_id") or item["project_id"] == filters["project_id"])][:2]
        if {"tag", "status", "after", "before"} & filters.keys():
            result["sources"] = [{"integration_id": item["id"], "state": "FILTER_UNSUPPORTED",
                "error": "Nguồn này chưa hỗ trợ lọc tag, trạng thái hoặc ngày trong tìm kiếm chung. Mở ứng dụng nguồn để tìm."} for item in connected]
            return result
        for item, response in self.search_control.federate(connected, query, self.integrations, cancelled):
                result["sources"].append({"integration_id": item["id"], "state": response["state"], "error": response["error"]})
                if response["state"] != "CONNECTED" or not response.get("data"):
                    continue
                for hit in response["data"]["items"]:
                    if item["application_type"] == "career":
                        candidate = {"kind": hit["kind"], "id": hit["id"], "integration_id": item["id"], "title": redact(hit["title"])[:200], "snippet": redact(hit["snippet"])[:200], "page": "career", "source": "career", "project_id": item["project_id"]}
                        if match_search(candidate, filters):
                            result["items"].append(candidate)
                        continue
                    source = hit.get("source") if isinstance(hit, dict) else None
                    if not isinstance(source, dict) or not all(isinstance(source.get(key), str) for key in ("name", "text", "document")):
                        continue
                    candidate = {"kind": "document", "id": source["document"], "integration_id": item["id"],
                        "title": redact(source["name"])[:200], "snippet": redact(source["text"])[:200], "page": "knowledge", "version": source.get("version"), "source": "knowledge", "project_id": item["project_id"]}
                    if match_search(candidate, filters):
                        result["items"].append(candidate)
        result["limited"] = result["limited"] or len(result["items"]) > 50
        result["items"] = result["items"][:50]
        return result


class Handler(BaseHTTPRequestHandler):
    server_version = "TungOS"
    protocol_version = "HTTP/1.1"

    def handle(self):
        try:
            super().handle()
        except (ConnectionError, TimeoutError):
            self.close_connection = True

    def log_message(self, *_args):
        pass  # Requests can include private metadata. Operations have their own bounded audit state.

    def send(self, status, body, kind="application/json; charset=utf-8", cookie=None):
        content = json.dumps(body, ensure_ascii=False).encode("utf-8") if kind.startswith("application/json") else body
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(content)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        try:
            self.end_headers()
            self.wfile.write(content)
        except (ConnectionError, TimeoutError):
            pass

    @property
    def hub(self):
        return self.server.hub

    def boundary(self):
        expected = f"127.0.0.1:{self.server.server_port}"
        if self.headers.get("Host") != expected:
            raise PermissionError("Host không được phép. Mở đúng địa chỉ 127.0.0.1 của TungOS.")
        if self.headers.get("Sec-Fetch-Site") == "cross-site":
            raise PermissionError("Yêu cầu khác nguồn bị từ chối.")
        origin = self.headers.get("Origin")
        if (origin is not None and origin != "http://" + expected) or (self.command == "POST" and origin != "http://" + expected):
            raise PermissionError("Origin không được phép.")

    def session(self, mutation=False):
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get("Cookie", ""))
        except Exception:
            raise PermissionError("Phiên không hợp lệ.")
        token = cookies.get("tungos_session")
        with self.hub.auth_lock:
            session = self.hub.sessions.get(token.value if token else "")
        if not session or session["expires"] < time.monotonic():
            raise PermissionError("Cần kết nối phiên local. Chạy scripts/start.ps1 hoặc nhập mã kết nối.")
        if mutation and not secrets.compare_digest(self.headers.get("X-TungOS-CSRF", ""), session["csrf"]):
            raise PermissionError("CSRF token không hợp lệ. Tải lại trang.")
        return session

    def json_body(self):
        if self.headers.get("Content-Type", "").split(";", 1)[0] != "application/json":
            raise ValueError("Yêu cầu Content-Type application/json.")
        size = int(self.headers.get("Content-Length", "0"))
        if size < 1 or size > 65536:
            raise ValueError("Payload phải nằm trong 1–65536 byte.")
        body = json.loads(self.rfile.read(size))
        if not isinstance(body, dict):
            raise ValueError("Payload phải là object JSON.")
        return body

    def do_GET(self):
        self.dispatch(False)

    def do_POST(self):
        self.dispatch(True)

    def dispatch(self, mutation):
        self.connection.settimeout(15)
        try:
            self.boundary()
            parsed = urlsplit(self.path)
            path = parsed.path
            if not mutation and path == "/health":
                return self.send(200, {"status": "up", "instance": self.hub.instance, "version": BACKUP_APP_VERSION})
            if not mutation and path == "/docs/setup":
                self.session()
                return self.send(200, (WEB.parent / "docs" / "setup-1.0.md").read_bytes(), "text/plain; charset=utf-8")
            if not mutation and path in {"/", "/app.js", "/style.css", "/favicon.svg"}:
                name = "index.html" if path == "/" else path[1:]
                mime = {"index.html": "text/html", "app.js": "text/javascript", "style.css": "text/css", "favicon.svg": "image/svg+xml"}[name]
                return self.send(200, (WEB / name).read_bytes(), mime + "; charset=utf-8")
            if mutation and path == "/api/session":
                body = self.json_body()
                with self.hub.auth_lock:
                    self.hub.login_attempts = [stamp for stamp in self.hub.login_attempts if stamp > time.monotonic() - 60]
                    if len(self.hub.login_attempts) >= 10:
                        return self.send(429, {"error": "Thử kết nối quá nhiều lần. Chờ một phút."})
                    if not secrets.compare_digest(str(body.get("pairing_secret", "")), self.hub.pair_secret):
                        self.hub.login_attempts.append(time.monotonic())
                        raise PermissionError("Mã kết nối không đúng.")
                    token, csrf = secrets.token_urlsafe(36), secrets.token_urlsafe(28)
                    self.hub.sessions = {key: value for key, value in self.hub.sessions.items() if value["expires"] > time.monotonic()}
                    if len(self.hub.sessions) >= 32:
                        raise ValueError("Đã đạt giới hạn phiên. Khởi động lại core để đóng các phiên cũ.")
                    self.hub.sessions[token] = {"csrf": csrf, "expires": time.monotonic() + 43200}
                return self.send(200, {"csrf": csrf}, cookie=f"tungos_session={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age=43200")
            session = self.session(mutation)
            body = self.json_body() if mutation else {}
            registry, operations = self.hub.registry, self.hub.operations
            parts = path.strip("/").split("/")
            query = parse_qs(parsed.query)
            education = self.hub.education
            if path == "/api/session" and not mutation:
                result = {"csrf": session["csrf"]}
            elif path == "/api/session/logout" and mutation:
                cookies = SimpleCookie(self.headers.get("Cookie", ""))
                with self.hub.auth_lock:
                    self.hub.sessions.pop(cookies["tungos_session"].value, None)
                return self.send(200, {"ok": True}, cookie="tungos_session=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0")
            elif path == "/api/settings":
                result = registry.save_settings(body) if mutation else registry.settings()
            elif path == "/api/projects" and not mutation:
                result = registry.projects()
            elif path == "/api/apps" and not mutation:
                result = {"profiles": self.hub.orchestrator.profiles(), "operations": self.hub.orchestrator.operations()}
            elif len(parts) in {3, 4} and parts[:2] == ["api", "apps"]:
                identity = parts[2]
                if len(parts) == 3 and not mutation:
                    result = {"profile": self.hub.orchestrator.profile(identity), "state": self.hub.orchestrator.status(identity), "preference": registry.project(identity).get("startup_profile")}
                elif len(parts) == 4 and parts[3] == "configure" and mutation:
                    result = self.hub.save_startup(identity, body)
                elif len(parts) == 4 and parts[3] == "plan" and not mutation:
                    result = self.hub.startup_plan(identity)
                elif len(parts) == 4 and parts[3] == "start" and mutation:
                    result = self.hub.orchestrator.start(identity, self.hub.startup_selection(identity, body))
                elif len(parts) == 4 and parts[3] == "stop" and mutation:
                    result = self.hub.orchestrator.stop(identity)
                elif len(parts) == 4 and parts[3] == "restart" and mutation:
                    result = self.hub.orchestrator.restart(identity)
                else:
                    raise KeyError("Thao tác application chưa hỗ trợ.")
            elif path == "/api/integrations":
                result = self.hub.integrations.connect(body) if mutation else self.hub.integrations.list()
            elif path == "/api/integrations/preflight" and mutation:
                result = self.hub.integrations.preflight(body)
            elif len(parts) == 4 and parts[:2] == ["api", "integrations"]:
                identity, action = parts[2:]
                if action == "test" and mutation:
                    result = self.hub.integrations.test(identity)
                elif action == "disconnect" and mutation:
                    result = self.hub.integrations.disconnect(identity)
                elif action == "metadata" and not mutation:
                    result = self.hub.integrations.metadata(identity)
                elif action == "search" and not mutation:
                    filters = {key: values[0] for key, values in query.items() if key not in {"q", "limit"}}
                    if "offset" in filters:
                        filters["offset"] = int(filters["offset"])
                    result = self.hub.integrations.search(identity, query.get("q", [""])[0], int(query.get("limit", ["20"])[0]), filters=filters)
                elif action == "original" and not mutation:
                    result = self.hub.integrations.original(identity, query.get("document_id", [""])[0], int(query.get("version", ["0"])[0]))
                    if result["state"] == "CONNECTED":
                        return self.send(200, result["data"], "application/octet-stream")
                else:
                    raise KeyError("Thao tác integration chưa hỗ trợ.")
            elif path == "/api/search" and not mutation:
                filters = search_filters({k: v[0] for k, v in query.items() if k not in {"q", "connected", "generation", "channel"}})
                if query.get("connected", ["false"])[0] not in {"true", "false"}:
                    raise ValueError("connected phải là true hoặc false.")
                cancelled = self.hub.search_control.begin(session, query.get("channel", ["global"])[0], int(query["generation"][0])) if "generation" in query else threading.Event()
                if cancelled.is_set():
                    result = {"items": [], "sources": [], "limited": False, "cancelled": True}
                else:
                    result = self.hub.federated_search(query.get("q", [""])[0], filters, cancelled) if query.get("connected", ["false"])[0] == "true" else self.hub.search(query.get("q", [""])[0], filters)
                    if cancelled.is_set():
                        result.update(items=[], sources=[], cancelled=True)
            elif path == "/api/links":
                result = self.hub.links.save(body) if mutation else self.hub.links.list(query.get("entity_id", [None])[0])
            elif path == "/api/developer/transform" and mutation:
                result = transform(body)
            elif path == "/api/developer/ports" and not mutation:
                result = self.hub.developer_review.ports()
            elif len(parts) == 4 and parts[:2] == ["api", "projects"] and parts[3] in {"context-preview", "context-export", "quality", "api-documents"}:
                identity, action = parts[2:]
                if action == "context-preview" and mutation:
                    result = self.hub.developer_review.context_preview(identity, body)
                elif action == "context-export" and mutation:
                    result = self.hub.developer_review.context_export(identity, body)
                elif action == "quality" and not mutation:
                    result = self.hub.developer_review.quality(identity)
                elif action == "api-documents":
                    result = self.hub.developer_review.openapi_register(identity, body) if mutation else self.hub.developer_review.openapi_list(identity)
                else:
                    raise KeyError("Thao tác developer chưa hỗ trợ.")
            elif len(parts) == 6 and parts[:2] == ["api", "projects"] and parts[3] == "api-documents" and parts[5] == "probe" and mutation:
                result = self.hub.developer_review.openapi_probe(parts[2], parts[4], body)
            elif len(parts) == 5 and parts[:2] == ["api", "projects"] and parts[3] == "api-documents" and not mutation:
                result = self.hub.developer_review.openapi_document(parts[2], parts[4])
            elif path == "/api/research/repositories" and not mutation:
                result = self.hub.research.list()
            elif len(parts) == 4 and parts[:3] == ["api", "research", "repositories"] and mutation:
                result = self.hub.research.save(parts[3], body)
            elif path == "/api/research/compare" and mutation:
                result = self.hub.research.compare(body.get("ids"))
            elif path == "/api/research/export" and mutation:
                result = self.hub.research.export(body.get("ids"))
            elif len(parts) == 4 and parts[:2] == ["api", "links"] and parts[3] == "resolve" and not mutation:
                result = self.hub.links.check(parts[2])
            elif path == "/api/overview" and not mutation:
                result = self.hub.overview()
            elif path == "/api/health" and not mutation:
                result = self.hub.health()
            elif path == "/api/setup" and not mutation:
                result = self.hub.setup()
            elif path == "/api/discovery":
                result = self.hub.begin_scan() if mutation else self.hub.scan
            elif path == "/api/discovery/register" and mutation:
                with self.hub.scan_lock:
                    preview = self.hub.scan
                    if preview["status"] != "succeeded" or preview.get("id") != body.get("preview_id") or preview.get("expires_at", 0) < time.monotonic():
                        raise ValueError("Preview đã hết hạn. Quét workspace lại.")
                    result = registry.register(preview["projects"])
            elif len(parts) in {3, 4} and parts[:2] == ["api", "projects"]:
                identity = parts[2]
                action = parts[3] if len(parts) == 4 else "detail"
                if action == "detail" and not mutation:
                    result = registry.project(identity)
                elif action == "configure" and mutation:
                    result = registry.configure_project(identity, body)
                elif action == "git" and mutation:
                    result = registry.refresh_git(identity)
                elif action == "diff" and mutation:
                    result = registry.git_diff(identity, body)
                elif action == "health" and mutation:
                    result = operations.health(identity)
                elif action == "context" and not mutation:
                    result = {"text": registry.context(identity)}
                elif action == "recipes" and not mutation:
                    result = self.hub.runner.recipes(Path(registry.project(identity)["root"]))
                elif action == "run" and mutation:
                    result = self.hub.runner.start(Path(registry.project(identity)["root"]), body.get("recipe_id"))
                elif action == "services" and mutation:
                    result = self.hub.runner.service_start(Path(registry.project(identity)["root"]), body.get("recipe_id", "web.dev"))
                else:
                    raise KeyError("Không có thao tác này.")
            elif path == "/api/services" and not mutation:
                result = self.hub.runner.services()
            elif len(parts) == 4 and parts[:2] == ["api", "services"] and mutation:
                if parts[3] == "stop":
                    result = self.hub.runner.service_stop(parts[2])
                elif parts[3] == "restart":
                    result = self.hub.runner.service_restart(parts[2])
                else:
                    raise KeyError("Không có thao tác service này.")
            elif path == "/api/runs" and not mutation:
                result = self.hub.runner.list_runs()
            elif len(parts) in {3, 4} and parts[:2] == ["api", "runs"]:
                if len(parts) == 3 and not mutation:
                    result = self.hub.runner.get(parts[2])
                elif len(parts) == 4 and parts[3] == "cancel" and mutation:
                    result = self.hub.runner.cancel(parts[2])
                else:
                    raise KeyError("Không có thao tác này.")
            elif path == "/api/productivity":
                result = registry.productivity_save(body) if mutation else registry.productivity(query.get("kind", [None])[0], query.get("q", [""])[0], query.get("project_id", [None])[0])
            elif path == "/api/productivity/export" and not mutation:
                result = self.hub.productivity_transfer.export(query.get("kind", [None])[0] or None, query.get("q", [""])[0], query.get("project_id", [None])[0] or None)
            elif path == "/api/productivity/export-markdown" and not mutation:
                result = {"text": self.hub.productivity_transfer.markdown(query.get("kind", [None])[0] or None, query.get("q", [""])[0], query.get("project_id", [None])[0] or None)}
            elif path == "/api/productivity/import-preview" and mutation:
                result = self.hub.productivity_transfer.preview(body.get("pack"))
            elif path == "/api/productivity/import" and mutation:
                result = self.hub.productivity_transfer.apply(body.get("pack"), body.get("expected_preview_hash"))
            elif len(parts) == 3 and parts[:2] == ["api", "productivity"]:
                if mutation:
                    result = registry.productivity_save(body, parts[2])
                else:
                    versions = registry.productivity_versions(parts[2])
                    if not versions:
                        raise KeyError("Content not found.")
                    result = versions[0]
            elif len(parts) == 4 and parts[:2] == ["api", "productivity"] and parts[3] == "versions" and not mutation:
                result = registry.productivity_versions(parts[2])
            elif len(parts) == 4 and parts[:2] == ["api", "productivity"] and parts[3] == "render" and mutation:
                result = registry.render_prompt(parts[2], body.get("variables"))
            elif path == "/api/education" and not mutation:
                result = education.overview()
            elif path == "/api/education/catalog" and not mutation:
                result = education.catalog()
            elif path == "/api/education/sources":
                result = education.register_source(body) if mutation else education.sources()
            elif path == "/api/education/stage" and mutation:
                result = education.stage(body.get("source_id"))
            elif path == "/api/education/items" and not mutation:
                result = education.items(query.get("version_id", [None])[0], int(query.get("limit", ["200"])[0]), int(query.get("offset", ["0"])[0]))
            elif path == "/api/education/queue" and not mutation:
                filters = {key: values[0] for key, values in query.items()}
                if "errors" in filters:
                    if filters["errors"] not in {"true", "false"}:
                        raise ValueError("errors phải là true hoặc false.")
                    filters["errors"] = filters["errors"] == "true"
                result = education.review_queue(filters)
            elif path == "/api/education/review-sheet" and mutation:
                result = education.review_sheet(body.get("item_ids"))
            elif path == "/api/education/review-sheet/import" and mutation:
                result = education.review_sheet_import(body)
            elif len(parts) == 4 and parts[:3] == ["api", "education", "items"] and not mutation:
                result = education.item(parts[3])
            elif len(parts) == 5 and parts[:3] == ["api", "education", "items"]:
                identity, action = parts[3:]
                if action == "duplicates" and not mutation:
                    result = education.deduplicate(identity)
                elif action == "review-context" and not mutation:
                    filters = {key: values[0] for key, values in query.items()}
                    if "errors" in filters:
                        if filters["errors"] not in {"true", "false"}:
                            raise ValueError("errors phải là true hoặc false.")
                        filters["errors"] = filters["errors"] == "true"
                    result = education.review_context(identity, filters)
                elif action == "media" and not mutation:
                    raw, mime = education.preview_media(identity, query.get("kind", [""])[0])
                    return self.send(200, raw, mime)
                elif action == "validate" and mutation:
                    result = education.validate(identity)
                elif action == "edit" and mutation:
                    result = education.edit(identity, body)
                elif action == "review" and mutation:
                    result = education.review(identity, body)
                else:
                    raise KeyError("Unknown education action.")
            elif path == "/api/education/export" and mutation:
                result = education.export(body)
            elif path == "/api/education/exports" and not mutation:
                result = education.exports(int(query.get("limit", ["20"])[0]), int(query.get("offset", ["0"])[0]))
            elif len(parts) == 4 and parts[:3] == ["api", "education", "exports"] and not mutation:
                result = education.exported(parts[3])
            elif path == "/api/education/import" and mutation:
                result = education.import_target(body)
            elif path == "/api/github":
                result = operations.radar_refresh(operations.radar_add(body.get("url"))["id"]) if mutation else operations.radar_list()
            elif path == "/api/github/search" and not mutation:
                result = operations.github_search({key: values[0] for key, values in query.items()})
            elif len(parts) == 4 and parts[:2] == ["api", "github"] and parts[3] == "refresh" and mutation:
                result = operations.radar_refresh(parts[2])
            elif len(parts) == 4 and parts[:2] == ["api", "github"] and parts[3] == "analyze" and mutation:
                result = operations.github_analyze(parts[2])
            elif path == "/api/schedules":
                result = operations.schedule_add(body) if mutation else operations.schedules()
            elif path == "/api/schedules/preview" and mutation:
                result = operations.schedule_preview(body)
            elif len(parts) == 4 and parts[:2] == ["api", "schedules"] and parts[3] == "toggle" and mutation:
                result = operations.schedule_toggle(parts[2], body.get("enabled"))
            elif path == "/api/schedule-runs" and not mutation:
                result = operations.schedule_runs(query.get("schedule_id", [None])[0])
            elif path == "/api/workflows":
                result = operations.workflow_save(body) if mutation else operations.workflows()
            elif path == "/api/workflow-templates" and not mutation:
                result = operations.workflow_templates()
            elif path == "/api/workflows/from-template" and mutation:
                result = operations.workflow_from_template(body)
            elif len(parts) == 4 and parts[:2] == ["api", "workflows"] and parts[3] == "run" and mutation:
                result = operations.workflow_run(parts[2], background=True)
            elif path == "/api/workflow-runs" and not mutation:
                result = operations.workflow_runs()
            elif len(parts) == 4 and parts[:2] == ["api", "workflow-runs"] and parts[3] == "cancel" and mutation:
                result = operations.workflow_cancel(parts[2])
            elif path == "/api/notifications" and not mutation:
                result = registry.list_objects("notifications")
            elif path == "/api/notifications/inbox" and not mutation:
                filters = {key: values[0] for key, values in query.items()}
                if "unread" in filters:
                    if filters["unread"] not in {"true", "false"}:
                        raise ValueError("unread phải là true hoặc false.")
                    filters["unread"] = filters["unread"] == "true"
                result = operations.notifications(filters)
            elif path == "/api/notifications/read-all" and mutation:
                result = operations.notification_read(read=body.get("read", True), all_unread=True)
            elif len(parts) == 4 and parts[:2] == ["api", "notifications"] and parts[3] == "read" and mutation:
                result = operations.notification_read(parts[2], body.get("read", True))
            elif path == "/api/disk" and mutation:
                result = operations.disk_start(body.get("project_id"))
            elif path == "/api/disk/history" and not mutation:
                result = operations.disk_history(query.get("project_id", [None])[0])
            elif path == "/api/disk/overview" and not mutation:
                result = operations.disk_overview()
            elif path == "/api/storage/artifacts" and not mutation:
                result = operations.artifact_inventory()
            elif path == "/api/storage/cleanup-proposal" and not mutation:
                result = operations.cleanup_proposal()
            elif path == "/api/storage/caches" and not mutation:
                result = operations.cache_inventory()
            elif path == "/api/storage/app-backups" and not mutation:
                result = operations.app_backup_profiles()
            elif path == "/api/storage/fixture-backup" and mutation:
                if set(body) != {"profile_id", "fixture_id"}:
                    raise ValueError("Chỉ nhận profile và fixture ID đã có marker sở hữu.")
                result = operations.backup_sqlite_fixture(body["profile_id"], body["fixture_id"])
            elif len(parts) in {3, 4} and parts[:2] == ["api", "disk"]:
                if len(parts) == 4 and parts[3] == "cancel" and mutation:
                    result = operations.disk_cancel(parts[2])
                elif len(parts) == 3 and not mutation:
                    result = operations.disk_get(parts[2])
                else:
                    raise KeyError("Không có thao tác này.")
            elif path == "/api/backup" and mutation:
                result = registry.backup(body.get("include_exports", False))
            elif path == "/api/backups" and not mutation:
                result = registry.backup_history()
            elif path == "/api/shutdown" and mutation:
                self.send(200, {"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            else:
                raise KeyError("Không có endpoint này.")
            self.send(200, result)
        except ResearchConflict as error:
            self.send(409, {"error": str(error), "code": "VERSION_CONFLICT"})
        except PermissionError as error:
            self.send(403, {"error": str(error), "code": "FORBIDDEN"})
        except KeyError as error:
            self.send(404, {"error": str(error).strip("'"), "code": "NOT_FOUND"})
        except (ValueError, TypeError, FileNotFoundError) as error:
            self.send(400, {"error": str(error)[:300], "code": "INVALID_INPUT"})
        except Exception:
            self.send(500, {"error": "Thao tác chưa hoàn tất. Kiểm tra trạng thái hoặc chạy lại; dữ liệu hiện có được giữ nguyên.", "code": "INTERNAL_ERROR"})


def main():
    parser = argparse.ArgumentParser(description="TungOS local hub")
    parser.add_argument("--workspace", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--data-root", type=Path)
    parser.add_argument("--port", type=int, default=15173)
    options = parser.parse_args()
    if not 1024 <= options.port <= 65535:
        parser.error("Port must be 1024..65535")
    data_root = (options.data_root or options.workspace / ".tungos-data").absolute()
    if data_root == options.workspace.absolute() or any(path.is_symlink() or path.is_junction() for path in [data_root, *data_root.parents]):
        parser.error("Choose a separate real data directory without symlink/junction ancestors")
    data_root.mkdir(parents=True, exist_ok=True)
    # A retained lock file prevents two writers/schedulers sharing one data root.
    lock_path = data_root / "server.lock"
    if lock_path.is_symlink() or lock_path.is_junction() or (lock_path.exists() and lock_path.stat().st_nlink != 1):
        parser.error("Server lock must be an ordinary file owned by the data root")
    lock_stream = lock_path.open("a+b")
    lock_stream.seek(0)
    if lock_stream.read(1) == b"":
        lock_stream.write(b"0")
        lock_stream.flush()
    lock_stream.seek(0)
    try:
        if os.name == "nt":
            import msvcrt
            msvcrt.locking(lock_stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(lock_stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit("Data root đang được TungOS khác sử dụng. Không khởi chạy thêm.")
    server = ThreadingHTTPServer(("127.0.0.1", options.port), Handler)
    server.daemon_threads = True
    server.hub = Hub(options.workspace, data_root)
    runtime = {"pid": os.getpid(), "port": options.port, "instance": server.hub.instance, "started_at": now(), "status": "running"}
    (data_root / "runtime.json").write_text(json.dumps(runtime), encoding="utf-8")
    server.hub.operations.start()
    print(f"TungOS: http://127.0.0.1:{options.port} — dùng scripts/start.ps1 để kết nối phiên.", flush=True)
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        pass
    finally:
        server.hub.close()
        server.server_close()
        runtime["status"] = "stopped"
        (data_root / "runtime.json").write_text(json.dumps(runtime), encoding="utf-8")
        lock_stream.close()


if __name__ == "__main__":
    main()
