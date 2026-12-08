"""Application groups over reviewed Runner recipes; never accepts executable configuration."""
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import threading
import time
from uuid import uuid4

from core import confine, now
import recipes
import managed_profiles


def dependency_order(services):
    """Validate IDs/edges and return a deterministic topological order."""
    if not isinstance(services, list) or not 1 <= len(services) <= 10:
        raise ValueError("Application needs 1–10 reviewed services.")
    graph = {}
    for service in services:
        identity = service.get("id") if isinstance(service, dict) else None
        if not isinstance(identity, str) or not identity or identity in graph:
            raise ValueError("Service IDs must be unique nonempty strings.")
        dependencies = service.get("dependencies", [])
        if not isinstance(dependencies, list) or any(not isinstance(item, str) for item in dependencies):
            raise ValueError("Service dependencies must be IDs.")
        graph[identity] = dependencies
    result, visiting = [], set()
    def visit(identity):
        if identity not in graph:
            raise ValueError("Missing dependency: " + identity)
        if identity in visiting:
            raise ValueError("Circular dependency: " + identity)
        if identity in result:
            return
        visiting.add(identity)
        for dependency in graph[identity]:
            visit(dependency)
        visiting.remove(identity)
        result.append(identity)
    for identity in graph:
        visit(identity)
    return result


def known_app_blockers(root):
    """Audited requirements only; these records never become executable recipes."""
    specifications = {
        "AI Knowledge Assistant": (".NET 10 + PostgreSQL18", ["ConnectionStrings__Knowledge", "Knowledge__KeyDirectory", "Knowledge__WebRootPath"], "Đã có profile thử knowledge.test/postgres.test cho artifact .NET được giữ lại; core chính chưa có managed-test.json. Bản source mới phải được pin riêng. Startup backend có thể migration database đã cấu hình; chỉ DB thử knowledge_grants_* được dành riêng mới thuộc phạm vi này.", "managed_profiles.configure_test"),
        "LuyenThiHSK": ("Node.js with node:sqlite + Vite", ["HSK_RUNTIME_DIR", "HSK_API_PORT", "HSK_ADMIN_TOKEN", "HSK_LOCAL_PREVIEW=0"], "API mặc định tạo/cập nhật .runtime/hsk-content.sqlite và tệp truy cập admin. Profile hsk.test tạo snapshot SQLite MỚI từ fixture học liệu kỹ thuật đã kiểm thử; frontend/proxy là phần riêng. API admin local chưa có RBAC/HTTPS cho production.", "managed_profiles.configure_hsk_test"),
        "Interview Practice": (".NET10 + existing SQL Server + Vite", ["ConnectionStrings__Practice", "ASPNETCORE_URLS", "Runner__IsolationVerified=false"], "Artifact thử đã duyệt có thư mục khoá MỚI riêng và tắt RunnerSync trong chế độ thử được xác minh. Profile interview.test đã qua readiness SQL thật, không có cờ migration/seed. Core chính chưa có managed-interview-test.json; SQL Server vẫn là dịch vụ bên ngoài, không nhận quyền sở hữu hoặc dừng.", "managed_profiles.configure_interview_test"),
        "VietCareer AI": ("Node.js + retained Next.js artifact + PostgreSQL", ["DATABASE_URL", "BETTER_AUTH_SECRET", "BETTER_AUTH_URL"], "Đã kiểm thử runtime Next trên snapshot source giữ lại. Profile thử career.test dùng DB career_test_* riêng và output/cache MỚI với guard ghi/xoá của Node. Core chính chưa có managed-career-test.json. Readiness đầy đủ cần heartbeat worker thật; không tạo heartbeat giả. Lệnh next build mặc định vẫn bị chặn sau incident ghi output vào source.", "managed_profiles.configure_career_test"),
        "HocTiengTrungApp": ("Expo57 / React Native0.86 + device SQLite", ["EXPO_PUBLIC_SUPABASE_URL", "EXPO_PUBLIC_SUPABASE_ANON_KEY", "isolated device/simulator storage"], "Đã qua kiểm tra tương thích grammar native, nhưng chưa có profile process Metro/Expo được duyệt. Cần cache Metro riêng và thiết bị/emulator thử; HTTP của browser không xác minh được SQLite/media/quyền native. Cloud sync là tuỳ chọn và không dùng lại phiên cá nhân.", None),
        "LensHub": ("Next.js + Java backends + Docker PostgreSQL17/Redis", ["AUTOMATION_SERVICE_TOKEN", "PLANLENS_IMPORT_TOKEN", "DATABASE_URL", "JWT_SECRET"], "Compose dùng volume PostgreSQL perkradar_perkradar-postgres bên ngoài cùng thư mục dữ liệu hiện có; automation/ingestion mặc định bật. Chưa có graph quản lý: cần DB/files/Redis riêng, tắt lịch/ingestion, pin từng backend và readiness thật. Docker daemon hiện không kết nối được. Không chạy Compose với volume chung hoặc nhận ownership dịch vụ Docker sẵn có.", None),
        "DX-OS": ("Go + Angular + PostgreSQL + Keycloak + Nextcloud", ["DATABASE_URL", "OIDC_ISSUER", "OIDC_JWKS_URL", "OIDC_API_AUDIENCE", "NEXTCLOUD_URL"], "Chưa có graph quản lý hoặc fixture riêng cho xác thực/database/tài liệu. Go chưa có trên PATH và Docker daemon không kết nối được trong audit hiện tại. Backend nghiệp vụ cần OIDC realm, DB và Nextcloud riêng; dữ liệu và dịch vụ nghiệp vụ hiện có vẫn thuộc bên ngoài.", None),
        "MiniErp": (".NET10 + SQL Server2022 + Windows DPAPI", ["ConnectionStrings__Erp", "TUNGOS_TEST_MODE=1", "TUNGOS_TEST_ROOT", "Auth__SigningKey", "Auth__PublicOrigin"], "Đã có artifact .NET được pin và profile minierp.test cho DB SQL thử được xác minh: runtime/khoá Windows DPAPI MỚI, marker database-owner.txt khớp DB và readiness kiểm tra SQL/migration còn thiếu. Không có cờ migrate/seed/provision-admin; AI bị tắt. Core chính chưa có managed-minierp-test.json. SQL Server vẫn thuộc bên ngoài và không bị nhận ownership hoặc dừng.", "managed_profiles.configure_minierp_test"),
    }
    name = next((name for name in specifications if name in Path(root).parts), None)
    if name is None:
        return []
    runtime, fields, reason, setup = specifications[name]
    return [{"service": "application-runtime", "status": "OPT_IN_CONFIGURATION_REQUIRED" if setup else "PROFILE_NOT_IMPLEMENTED", "runtime": runtime,
        "required_configuration": fields, "reason": reason, "native_test_setup": setup, "scope": "Yêu cầu triển khai/runtime; không phải blocker xin quyền người dùng", "executable": False}]


class Orchestrator:
    def __init__(self, registry, runner):
        self.registry, self.runner = registry, runner
        self.lock = threading.RLock()
        self.closing = threading.Event()
        self.threads = []
        with registry.db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS orchestrator_state(id TEXT PRIMARY KEY,metadata TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS orchestrator_operations(id TEXT PRIMARY KEY,metadata TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS orchestrator_leases(project_id TEXT PRIMARY KEY,owner TEXT NOT NULL,expires_at TEXT NOT NULL)")

    def _save(self, table, value):
        if table not in {"orchestrator_state", "orchestrator_operations"}:
            raise ValueError("Unknown orchestrator collection")
        with self.registry.db() as db:
            db.execute(f"INSERT INTO {table} VALUES(?,?) ON CONFLICT(id) DO UPDATE SET metadata=excluded.metadata", (value["id"], json.dumps(value, ensure_ascii=False)))
        return value

    def _state(self, project_id):
        with self.registry.db() as db:
            row = db.execute("SELECT metadata FROM orchestrator_state WHERE id=?", (project_id,)).fetchone()
        return json.loads(row[0]) if row else {"id": project_id, "services": {}}

    def profile(self, project_id):
        project = self.registry.project(project_id)
        root = confine(project["root"], self.registry.settings()["workspace_roots"])
        group = recipes.family(root)
        available = {item["id"]: item for item in self.runner.recipes(root)}
        managed = managed_profiles.available(root, self.registry.data_root)
        if managed:
            services = []
            for item in managed:
                services.append({"id": item["id"], "name": item["label"], "project_id": project_id, "recipe_id": item["id"], "dependencies": item["dependencies"], "runtime": "Node.js / Next.js worker" if item["id"].startswith("career.") else "Node.js / SQLite" if item["id"] == "hsk.test" else "PostgreSQL 18" if item["id"] == "postgres.test" else ".NET 10 retained artifact", "working_directory": "New exclusive owned runtime", "expected_port": item["port"], "url": item["url"], "readiness": {"scope": item["readiness_scope"]}, "startup_timeout": 45, "shutdown_timeout": 10, "resource_lock": "tcp:127.0.0.1:" + str(item["port"]), "fingerprint": item["fingerprint"], "approval": "VERIFIED", "side_effects": ["Synthetic fixture only; DB engine manages its own WAL/lock files.", "Existing/external listener is never adopted or stopped."], "environment": {"policy": "Private existing test configuration read server-side; no credentials returned."}, "log_location": "Bounded redacted Runner history", "output_directory": str(self.registry.data_root / "tasks" / "<new-run-id>"), "last_verification": "2026-12-08"})
            extra = [{"service": "career-worker", "status": "OPT_IN_CONFIGURATION_REQUIRED", "reason": "Worker thử đã được triển khai và kiểm chứng. Cấu hình fixture DB thử riêng cùng bundle worker đã pin để bật graph đầy đủ; profile Next đơn lẻ chỉ kiểm HTTP live và DB. Readiness đầy đủ dùng heartbeat worker thật, không tạo heartbeat giả."}] if any(item["id"] == "career.test" for item in managed) and not any(item["id"] == "career.worker.test" for item in managed) else []
            return {"project_id": project_id, "name": project["name"], "approval": "VERIFIED", "scope": "Opt-in synthetic fixture services only", "services": services, "order": dependency_order(services), "blockers": recipes.blocked(root) + extra + [{"service": "production", "status": "NEEDS_CONFIGURATION", "reason": "This profile is synthetic test scope only; production startup and newer source builds remain separate."}]}
        service = available.get("web.dev")
        blockers = recipes.blocked(root) + known_app_blockers(root)
        services = []
        if service:
            preview = self.registry.data_root / "tasks" / "<new-run-id>"
            plan = recipes.resolve(root, "web.dev", preview)
            services = [{"id": "frontend", "name": "Frontend", "recipe_id": "web.dev", "project_id": project_id,
                "working_directory": str(plan["workdir"]), "runtime": "Node.js / Vite", "executable": plan["args"][0],
                "arguments": plan["args"][1:], "environment": {"policy": "Runner removes credential variables; temp/cache use new owned runtime. No browser environment overrides."},
                "expected_port": service["port"], "url": service["url"], "readiness": {"method": "GET", "path": "/", "expected_status": 200, "scope": service["readiness_scope"]},
                "startup_timeout": 40, "shutdown_timeout": 10, "dependencies": [], "resource_lock": "tcp:127.0.0.1:" + str(service["port"]),
                "log_location": "tasks.sqlite3 / runs.log (bounded, redacted)", "output_directory": str(preview),
                "fingerprint": service["fingerprint"], "approval": "VERIFIED", "last_verification": "2026-12-08",
                "side_effects": ["Loopback dev server; source read only; new owned runtime/cache/vendor files.", "No app database, migration, seed or default build output."]}]
            if group == "interview":
                blockers.append({"service": "backend", "status": "NEEDS_CONFIGURATION", "reason": "Backend đã có startup mặc định không seed/migrate và qua kiểm thử SQL cô lập. Profile này mới quản lý frontend; cần SQL đích và cấu hình backend được duyệt riêng. Không tự nhận ownership SQL Server đang chạy."})
            elif group == "english":
                blockers.append({"service": "optional-local-services", "status": "NEEDS_CONFIGURATION", "reason": "Profile frontend chưa nối proxy tới port 4180. Dịch vụ tutor/phòng chơi cần cấu hình và recipe riêng đã duyệt."})
        elif not known_app_blockers(root):
            blockers.append({"service": "application", "status": "NEEDS_REVIEW", "reason": "Chưa có recipe dịch vụ đã duyệt còn khớp fingerprint. Cần xác minh runtime, database và tác động khi khởi động trước khi chạy."})
        return {"project_id": project_id, "name": project["name"], "approval": "VERIFIED" if services else "NEEDS_REVIEW",
            "scope": "Chỉ frontend đã duyệt; backend và database được kiểm tra riêng" if services else "Chưa có profile được phép chạy", "services": services,
            "order": dependency_order(services) if services else [], "blockers": blockers}

    def profiles(self):
        result = []
        for project in self.registry.projects():
            try:
                result.append(self.profile(project["id"]))
            except (OSError, ValueError):
                result.append({"project_id": project["id"], "name": project["name"], "approval": "BLOCKED", "scope": "Thư mục dự án chưa khả dụng hoặc ngoài phạm vi được cấp", "services": [], "order": [], "blockers": [{"service": "application", "status": "BLOCKED", "reason": "Kiểm tra lại thư mục đã đăng ký và quyền truy cập trước khi chạy."}]})
        return result

    def status(self, project_id):
        self.registry.project(project_id)
        state = self._state(project_id)
        services = []
        for identity, item in state["services"].items():
            try:
                run = self.runner.get(item["run_id"])
            except KeyError:
                run = {"status": "interrupted", "service_status": "unknown", "error": "Run history unavailable; no process adopted."}
            services.append({"id": identity, **item, "run": run})
        active = [item for item in services if item["run"]["status"] in {"queued", "running"}]
        status = "stopped"
        if active:
            status = "unhealthy" if len(active) != len(services) or any(item["run"].get("service_status") in {"failed", "unhealthy", "unknown"} for item in active) else "healthy" if all(item["run"].get("service_status") == "healthy" for item in active) else "starting"
        return {"project_id": project_id, "status": status, "services": services, "last_operation": state.get("last_operation")}

    def operations(self):
        with self.registry.db() as db:
            values = [json.loads(row[0]) for row in db.execute("SELECT metadata FROM orchestrator_operations ORDER BY rowid DESC LIMIT 100")]
        for value in values:
            if value["status"] == "running" and datetime.fromisoformat(value["started_at"]) + timedelta(seconds=600) < datetime.now(timezone.utc):
                value.update(status="interrupted", finished_at=now(), error="Coordinator lease expired; previous process was not adopted.")
                self._save("orchestrator_operations", value)
        return values

    def start(self, project_id, service_id=None, background=True):
        return self._begin(project_id, "start", service_id, background)

    def stop(self, project_id, background=True):
        return self._begin(project_id, "stop", None, background)

    def restart(self, project_id, background=True):
        return self._begin(project_id, "restart", None, background)

    def _begin(self, project_id, action, service_id, background):
        if self.closing.is_set():
            raise ValueError("Orchestrator is closing.")
        self.registry.project(project_id)
        profile = self.profile(project_id) if action != "stop" else None
        if profile is not None:
            if profile["approval"] != "VERIFIED":
                raise ValueError("No verified application recipe; inspect profile blockers.")
            if service_id is not None and service_id not in profile["order"]:
                raise ValueError("Unknown reviewed service.")
        operation = {"id": str(uuid4()), "project_id": project_id, "action": action, "service_id": service_id, "status": "running", "started_at": now(), "finished_at": None, "services": [], "error": None}
        expires = (datetime.now(timezone.utc) + timedelta(seconds=600)).isoformat()
        with self.registry.db() as db:
            db.execute("BEGIN IMMEDIATE")
            cursor = db.execute("INSERT INTO orchestrator_leases VALUES(?,?,?) ON CONFLICT(project_id) DO UPDATE SET owner=excluded.owner,expires_at=excluded.expires_at WHERE orchestrator_leases.expires_at<=?", (project_id, operation["id"], expires, now()))
            if cursor.rowcount != 1:
                raise ValueError("Another application operation owns this project; inspect operation history.")
            db.execute("INSERT INTO orchestrator_operations VALUES(?,?)", (operation["id"], json.dumps(operation)))
        if background:
            response = json.loads(json.dumps(operation))
            with self.lock:
                worker = threading.Thread(target=self._work, args=(operation, profile), daemon=True)
                self.threads = [thread for thread in self.threads if thread.is_alive()]
                self.threads.append(worker)
                worker.start()
            return response
        return self._work(operation, profile)

    def _wait(self, run_id, timeout, stopped=False):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            run = self.runner.get(run_id)
            if stopped:
                with self.runner.lock:
                    if run_id not in self.runner.processes:
                        return run
            elif run["status"] not in {"queued", "running"}:
                raise ValueError("Service exited before readiness: " + str(run.get("error") or run.get("exit_code")))
            elif run.get("service_status") == "healthy":
                return run
            if stopped:
                time.sleep(.05)
            elif self.closing.wait(.05):
                raise ValueError("Application startup interrupted by core shutdown.")
        raise ValueError("Owned service shutdown timed out." if stopped else "Service readiness timed out; inspect run logs and dependencies.")

    def _stop_owned(self, state, order):
        for identity in reversed(order):
            item = state["services"].get(identity)
            if not item or not item.get("owned"):
                continue
            run = self.runner.get(item["run_id"])
            if run["project_root"] != self.registry.project(state["id"])["root"] or run.get("kind") != "service":
                raise ValueError("Stored ownership does not match registered application.")
            self.runner.service_stop(item["run_id"])
            self._wait(item["run_id"], 10, stopped=True)

    def _work(self, operation, profile):
        project_id = operation["project_id"]
        state = self._state(project_id)
        newly_owned = []
        try:
            if operation["action"] in {"stop", "restart"}:
                self._stop_owned(state, state.get("order", list(state["services"])))
            if operation["action"] in {"start", "restart"}:
                order = dependency_order(profile["services"])
                definitions = {service["id"]: service for service in profile["services"]}
                selected = set()
                def include(identity):
                    selected.add(identity)
                    for dependency in definitions[identity]["dependencies"]:
                        include(dependency)
                include(operation["service_id"]) if operation["service_id"] else selected.update(order)
                root = self.registry.project(project_id)["root"]
                for identity in order:
                    if identity not in selected:
                        continue
                    service = definitions[identity]
                    current = next((run for run in self.runner.services() if run["project_root"] == root and run["recipe_id"] == service["recipe_id"] and run["status"] in {"queued", "running"}), None)
                    reused = current is not None
                    if current is None:
                        current = self.runner.service_start(Path(root), service["recipe_id"])
                        newly_owned.append(current["id"])
                    previous = state["services"].get(identity, {})
                    state["services"][identity] = {"run_id": current["id"], "owned": not reused or previous.get("run_id") == current["id"] and previous.get("owned", False), "dependencies": service["dependencies"]}
                    state["order"] = order
                    self._save("orchestrator_state", state)
                    operation["services"].append({"id": identity, "run_id": current["id"], "status": "starting", "reused": reused})
                    self._save("orchestrator_operations", operation)
                    self._wait(current["id"], service["startup_timeout"])
                    operation["services"][-1]["status"] = "healthy"
                    self._save("orchestrator_operations", operation)
            operation["status"] = "succeeded"
        except Exception as error:
            operation.update(status="failed", error=str(error)[:500])
            for run_id in reversed(newly_owned):
                try:
                    self.runner.service_stop(run_id)
                    self._wait(run_id, 10, stopped=True)
                except (ValueError, KeyError):
                    operation["rollback_error"] = "An owned service needs inspection; no external process targeted."
            operation["rolled_back"] = newly_owned
            for item in operation["services"]:
                if item["run_id"] in newly_owned:
                    item["status"] = "rolled_back"
        finally:
            operation["finished_at"] = now()
            state["last_operation"] = operation["id"]
            self._save("orchestrator_state", state)
            self._save("orchestrator_operations", operation)
            with self.registry.db() as db:
                db.execute("UPDATE orchestrator_leases SET expires_at=? WHERE project_id=? AND owner=?", (now(), project_id, operation["id"]))
        return operation

    def close(self):
        self.closing.set()
        for thread in self.threads:
            thread.join(timeout=15)
