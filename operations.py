"""Read-only observations and small persistent schedules; no cleanup operations."""
from datetime import datetime, timedelta, timezone
import http.client
import base64
from contextlib import closing
import hashlib
import json
import os
import shutil
import sqlite3
from pathlib import Path
import re
import threading
import time
from urllib.parse import urlsplit, urlencode, quote
from uuid import uuid4, uuid5, NAMESPACE_URL

from core import app_url, confine, now


def after(seconds):
    return (datetime.now(timezone.utc) + timedelta(seconds=seconds)).isoformat()


class Operations:
    def __init__(self, registry):
        self.registry = registry
        self.lock = threading.RLock()
        self.stop = threading.Event()
        self.thread = None
        self.disks = {}
        self.workflow_threads = set()
        self.execution = threading.local()
        with self.registry.db() as db:
            for table in ("schedule_runs", "workflows", "workflow_runs", "github_cache"):
                db.execute(f"CREATE TABLE IF NOT EXISTS {table}(id TEXT PRIMARY KEY,metadata TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS operation_leases(resource TEXT PRIMARY KEY,owner TEXT NOT NULL,expires_at TEXT NOT NULL)")
            db.execute("CREATE TABLE IF NOT EXISTS operation_cancellations(id TEXT PRIMARY KEY,requested_at TEXT NOT NULL)")

    def _cancelled(self, identity):
        if not identity:
            return False
        with self.registry.db() as db:
            return db.execute("SELECT 1 FROM operation_cancellations WHERE id=?", (identity,)).fetchone() is not None

    def workflow_cancel(self, identity):
        run = self._object("workflow_runs", identity)
        if run.get("status") not in {"running", "cancelling"}:
            return run
        stamp = now()
        with self.registry.db() as db:
            db.execute("INSERT OR IGNORE INTO operation_cancellations VALUES(?,?)", (identity, stamp))
        return {**run, "status": "cancelling", "cancel_requested_at": stamp, "cancellation_scope": "Stops before the next action. An active backup completes safely; its result is retained."}

    def _save(self, table, item):
        if table not in {"schedule_runs", "workflows", "workflow_runs", "github_cache"}:
            raise ValueError("Unknown operations collection")
        with self.registry.db() as db:
            db.execute(f"INSERT INTO {table} VALUES(?,?) ON CONFLICT(id) DO UPDATE SET metadata=excluded.metadata", (item["id"], json.dumps(item, ensure_ascii=False)))
        return item

    def _list(self, table):
        if table not in {"schedule_runs", "workflows", "workflow_runs", "github_cache"}:
            raise ValueError("Unknown operations collection")
        with self.registry.db() as db:
            return [json.loads(row[0]) for row in db.execute(f"SELECT metadata FROM {table} ORDER BY rowid DESC LIMIT 200")]

    def _object(self, table, identity):
        if table not in {"radar", "schedules", "notifications", "workflows", "workflow_runs", "github_cache", "schedule_runs"}:
            raise ValueError("Unknown operations collection")
        with self.registry.db() as db:
            row = db.execute(f"SELECT metadata FROM {table} WHERE id=?", (identity,)).fetchone()
        if not row:
            raise KeyError(identity)
        return json.loads(row[0])

    def health(self, project_id):
        with self.lock:
            project = self.registry.project(project_id)
            url = app_url(project.get("app_url", ""))
            observation = {"status": "not_configured", "observed_at": now(), "http_status": None,
                "scope": "HTTP ứng dụng; chưa xác minh DB/worker."}
            if url:
                target = urlsplit(url)
                connection = http.client.HTTPConnection("127.0.0.1", target.port, timeout=3)
                try:
                    connection.request("GET", target.path or "/", headers={"Host": target.netloc, "Connection": "close"})
                    response = connection.getresponse()
                    code = response.status
                    observation.update(http_status=code, status="ready" if 200 <= code < 300 else "auth_required" if code in (401, 403) else "degraded")
                    # Never follow redirects or infer readiness from returned page content.
                    observation["message"] = "HTTP phản hồi; DB và worker chưa được xác minh." if 200 <= code < 300 else "Ứng dụng yêu cầu đăng nhập." if code in (401, 403) else "HTTP chưa sẵn sàng hoặc chuyển hướng; không đi theo redirect."
                except (OSError, http.client.HTTPException):
                    observation.update(status="unreachable", message="Không kết nối được ứng dụng loopback.")
                finally:
                    connection.close()
            project["health"] = observation
            self.registry.save_project(project)
            return project

    def radar_list(self):
        return self.registry.list_objects("radar")

    def radar_add(self, url):
        if not isinstance(url, str) or len(url) > 400 or not re.fullmatch(r"https://github\.com/[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9_.-]{1,100}/?", url):
            raise ValueError("Chỉ nhận https://github.com/owner/repo.")
        owner, repo = urlsplit(url).path.strip("/").split("/")
        repo = repo.removesuffix(".git")
        if repo in ("", ".", ".."):
            raise ValueError("Tên repository không hợp lệ.")
        canonical = f"https://github.com/{owner}/{repo}"
        identity = str(uuid5(NAMESPACE_URL, canonical.casefold()))
        with self.lock:
            try:
                return self._object("radar", identity)
            except KeyError:
                return self.registry.save_object("radar", {"id": identity, "url": canonical, "owner": owner, "repo": repo,
                    "status": "not_checked", "created_at": now(), "checked_at": None, "next_refresh_at": None,
                    "snapshots": [], "growth": None, "growth_note": "Chưa đủ lịch sử.", "metadata": None})

    def _github(self, item):
        connection = http.client.HTTPSConnection("api.github.com", timeout=8)
        headers = {"User-Agent": "TungOS-local", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        token = os.environ.get("TUNGOS_GITHUB_TOKEN")
        if token:
            headers["Authorization"] = "Bearer " + token
        if item.get("etag"):
            headers["If-None-Match"] = item["etag"]
        try:
            connection.request("GET", f"/repos/{item['owner']}/{item['repo']}", headers=headers)
            response = connection.getresponse()
            body = response.read(1024 * 1024 + 1)
            if len(body) > 1024 * 1024:
                raise ValueError("GitHub response exceeds limit")
            return response.status, {k.lower(): v for k, v in response.getheaders()}, body
        finally:
            connection.close()

    def radar_refresh(self, identity):
        with self.lock:
            item = self._object("radar", identity)
            stamp = now()
            if item.get("next_refresh_at") and item["next_refresh_at"] > stamp:
                return item
            item.update(checked_at=stamp, next_refresh_at=after(60))
            try:
                code, headers, body = self._github(item)
                item["http_status"] = code
                if code == 304 and item["metadata"]:
                    item.update(status="ready", error=None, cached=True)
                elif code == 200:
                    value = json.loads(body)
                    if not isinstance(value, dict) or type(value.get("stargazers_count")) is not int:
                        raise ValueError("Invalid GitHub metadata")
                    item.update(status="ready", error=None, cached=False, etag=headers.get("etag"),
                        metadata={key: value.get(key) for key in ("full_name", "description", "language", "topics", "license", "stargazers_count", "forks_count", "updated_at", "pushed_at", "archived")})
                    snapshots = item["snapshots"]
                    snapshots.append({"observed_at": stamp, "stars": value["stargazers_count"]})
                    item["snapshots"] = snapshots[-365:]
                    item["growth"] = None if len(snapshots) < 2 else {"stars": snapshots[-1]["stars"] - snapshots[0]["stars"], "from": snapshots[0]["observed_at"], "to": stamp}
                    item["growth_note"] = "Chưa đủ lịch sử." if len(snapshots) < 2 else "Chênh lệch giữa các snapshot thực tế; không suy ra cả tuần."
                else:
                    limited = code == 429 or code == 403 and headers.get("x-ratelimit-remaining") == "0"
                    item.update(status="rate_limited" if limited else "error", error=f"GitHub HTTP {code}; không đi theo redirect.")
                    item["rate_limit_reset"] = headers.get("x-ratelimit-reset")
                    if limited:
                        delay = 60
                        if headers.get("retry-after", "").isdigit():
                            delay = max(delay, min(86400, int(headers["retry-after"])))
                        if headers.get("x-ratelimit-reset", "").isdigit():
                            delay = max(delay, min(86400, int(headers["x-ratelimit-reset"]) - int(time.time())))
                        item["next_refresh_at"] = after(delay)
            except (OSError, ValueError, http.client.HTTPException):
                item.update(status="error", error="Không lấy được metadata GitHub; dữ liệu cũ được giữ.")
            return self.registry.save_object("radar", item)

    def schedules(self):
        return self.registry.list_objects("schedules")

    def schedule_preview(self, body, at=None):
        if not isinstance(body, dict):
            raise ValueError("Schedule must be an object.")
        if "cron" in body or "cron_expression" in body:
            raise ValueError("Arbitrary cron expressions are not supported.")
        kind = body.get("type", "interval")
        zone = body.get("timezone", self.registry.settings()["timezone"])
        if zone not in {"UTC", "Asia/Bangkok", "Asia/Ho_Chi_Minh"}:
            raise ValueError("Only UTC and the fixed UTC+07 Bangkok/Ho_Chi_Minh zones are supported.")
        if kind not in {"interval", "once", "daily", "weekly"}:
            raise ValueError("Unsupported schedule type. Arbitrary cron is not supported.")
        current = datetime.fromisoformat(at) if isinstance(at, str) else at or datetime.now(timezone.utc)
        if not isinstance(current, datetime) or current.tzinfo is None:
            raise ValueError("Schedule preview requires a timezone-aware time.")
        value = {"type": kind, "timezone": zone}
        if kind == "interval":
            seconds = body.get("interval_seconds")
            if type(seconds) is not int or not 60 <= seconds <= 31536000:
                raise ValueError("Schedule interval must be 60 seconds to one year.")
            value["interval_seconds"] = seconds
            due = current + timedelta(seconds=seconds)
        elif kind == "once":
            try:
                due = datetime.fromisoformat(body.get("run_at", ""))
            except (ValueError, TypeError):
                raise ValueError("One-time schedule requires an ISO run_at with timezone.")
            if due.tzinfo is None:
                raise ValueError("One-time schedule requires an explicit timezone offset.")
            value["run_at"] = due.astimezone(timezone.utc).isoformat()
        else:
            clock = body.get("at")
            if not isinstance(clock, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", clock):
                raise ValueError("Daily/weekly schedule needs at in HH:MM format.")
            value["at"] = clock
            # The supported Vietnamese/Thai zones are UTC+07 with no DST; no external tzdata needed.
            local = current.astimezone(timezone.utc if zone == "UTC" else timezone(timedelta(hours=7)))
            hour, minute = map(int, clock.split(":"))
            due = local.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if kind == "weekly":
                weekday = body.get("weekday")
                if type(weekday) is not int or not 0 <= weekday <= 6:
                    raise ValueError("Weekly weekday must be 0 (Monday) through 6 (Sunday).")
                value["weekday"] = weekday
                due += timedelta(days=(weekday - local.weekday()) % 7)
                if due <= local:
                    due += timedelta(days=7)
            elif due <= local:
                due += timedelta(days=1)
        value["next_run_at"] = due.astimezone(timezone.utc).isoformat()
        value["misfire_policy"] = "one_due_slot_then_next_future_time"
        return value

    def schedule_add(self, body):
        timing = self.schedule_preview(body)
        target = body.get("target_id")
        self._validate_action(body.get("action"), target)
        name = body.get("name", body["action"])
        retry = body.get("retry_limit", 0)
        duration = body.get("max_duration", 60)
        enabled = body.get("enabled", False)
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 120 or type(retry) is not int or not 0 <= retry <= 2 or type(duration) is not int or not 1 <= duration <= 120 or type(enabled) is not bool:
            raise ValueError("Invalid schedule name, retry, enabled or maximum duration.")
        return self.registry.save_object("schedules", {"id": str(uuid4()), "action": body["action"], "target_id": target,
            "name": name.strip(), "retry_limit": retry, "max_duration": duration, **timing, "enabled": enabled,
            "last_run_at": None, "last_error": None, "created_at": now()})

    def schedule_toggle(self, identity, enabled):
        if type(enabled) is not bool:
            raise ValueError("enabled must be a boolean.")
        with self.lock, self.registry.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT metadata FROM schedules WHERE id=?", (identity,)).fetchone()
            if row is None:
                raise KeyError(identity)
            item = json.loads(row[0])
            if enabled and item.get("last_run_at") and item.get("type") == "once":
                raise ValueError("One-time schedule already completed; create a new schedule for another run.")
            if enabled and not item["enabled"]:
                item["next_run_at"] = self.schedule_preview(item)["next_run_at"]
            item["enabled"] = enabled
            db.execute("UPDATE schedules SET metadata=? WHERE id=?", (json.dumps(item, ensure_ascii=False), identity))
            return item

    def _tick(self):
        # Atomic due-slot claim persists the next future time BEFORE executing; no downtime backlog replay.
        if self.stop.is_set() or not self.registry.settings().get("scheduler_settings", {}).get("enabled", True):
            return
        for candidate in self.schedules():
            if not candidate["enabled"]:
                continue
            with self.registry.db() as db:
                db.execute("BEGIN IMMEDIATE")
                setting = db.execute("SELECT value FROM settings WHERE key='scheduler_settings'").fetchone()
                if self.stop.is_set() or setting and not json.loads(setting[0])["enabled"]:
                    return
                row = db.execute("SELECT metadata FROM schedules WHERE id=?", (candidate["id"],)).fetchone()
                item = json.loads(row[0])
                stamp = now()
                if not item["enabled"] or not item.get("next_run_at") or item["next_run_at"] > stamp or item.get("running_until", "") > stamp:
                    continue
                slot = item["next_run_at"]
                identity = str(uuid5(NAMESPACE_URL, item["id"] + ":" + slot))
                once = item.get("type") == "once"
                item.update(next_run_at=None if once else self.schedule_preview(item, stamp)["next_run_at"],
                    last_run_at=stamp, last_error=None, running_owner=identity, running_until=after(item.get("max_duration", 60) + 30))
                if once:
                    item.update(enabled=False, one_time_claimed_at=stamp)
                db.execute("UPDATE schedules SET metadata=? WHERE id=?", (json.dumps(item), item["id"]))
                queued = {"id": identity, "schedule_id": item["id"], "slot": slot, "action": item["action"], "target_id": item["target_id"],
                    "status": "queued", "started_at": stamp, "max_duration": item.get("max_duration", 60), "error": None, "attempts": 0}
                db.execute("INSERT OR IGNORE INTO schedule_runs VALUES(?,?)", (identity, json.dumps(queued)))
            run = self._execute(item["action"], item["target_id"], item.get("max_duration", 60), item.get("retry_limit", 0),
                identity, schedule_id=item["id"], slot=slot)
            status = run["status"]
            with self.registry.db() as db:
                db.execute("BEGIN IMMEDIATE")
                fresh = json.loads(db.execute("SELECT metadata FROM schedules WHERE id=?", (item["id"],)).fetchone()[0])
                if fresh.get("running_owner") == identity:
                    fresh["last_error"] = None if status == "succeeded" else run.get("error", status)
                    fresh["running_until"] = ""
                    if fresh.get("type") == "once":
                        fresh["completed_at"] = now()
                    if status == "failed" and fresh.get("type", "interval") == "interval":
                        fresh["next_run_at"] = max(fresh["next_run_at"], after(120))
                    db.execute("UPDATE schedules SET metadata=? WHERE id=?", (json.dumps(fresh), item["id"]))
            self._notify({"id": str(uuid5(NAMESPACE_URL, item["id"] + ":" + item["action"] + ":" + slot)),
                "created_at": now(), "schedule_id": item["id"], "action": item["action"], "status": status, "read": False,
                "project_id": None if item["action"] in {"github_refresh", "workflow", "backup"} else item["target_id"], "run_id": run["id"], "severity": "info" if status == "succeeded" else "error",
                "message": "Scheduled action finished: " + status})

    def start(self):
        with self.lock:
            if self.thread and self.thread.is_alive():
                return
            self.stop.clear()
            def loop():
                while not self.stop.wait(1):
                    try:
                        self._tick()
                    except Exception:
                        pass  # A transient SQLite lock must not terminate all future schedules.
            self.thread = threading.Thread(target=loop, daemon=True)
            self.thread.start()

    def disk_start(self, project_id):
        project = self.registry.project(project_id)
        root = confine(project["root"], self.registry.settings()["workspace_roots"])
        identity = str(uuid4())
        directory = self.registry.data_root / "disk"
        directory.mkdir(exist_ok=True)
        confine(directory, [self.registry.data_root])
        artifact = directory / (identity + ".json")
        # Exclusive ownership reservation; never overwrite an existing user artifact.
        with artifact.open("x", encoding="utf-8") as stream:
            stream.write("{}")
        state = {"id": identity, "project_id": project_id, "status": "running", "created_at": now(), "finished_at": None,
            "files": 0, "logical_bytes": 0, "groups": {k: 0 for k in ("source", "dependency", "build", "cache", "data", "log", "other")}, "top_files": [], "errors": 0,
            "file_entries": 0, "duplicate_hardlinks": 0,
            "measurement": "logical bytes; không ước tính dung lượng thu hồi", "truncated": False}
        event = threading.Event()
        with self.lock:
            if sum(s["state"]["status"] == "running" for s in self.disks.values()) >= 2:
                state.update(status="failed", error="Đã có hai lượt quét đang chạy.", finished_at=now())
                artifact.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
                return state
            self.disks[identity] = {"state": state, "event": event, "artifact": artifact}
        def scan():
            pending = [root]
            identities = set()
            deadline = time.monotonic() + 30
            try:
                while pending and not event.is_set() and time.monotonic() < deadline and state["file_entries"] < 50000:
                    current = pending.pop()
                    try:
                        confine(current, [root])
                        with os.scandir(current) as entries:
                            for entry in entries:
                                if event.is_set() or time.monotonic() >= deadline or state["file_entries"] >= 50000:
                                    break
                                if entry.is_symlink() or entry.is_junction():
                                    continue
                                if entry.is_dir(follow_symlinks=False):
                                    if len(pending) < 50000:
                                        pending.append(Path(entry.path))
                                    else:
                                        state["truncated"] = True
                                elif entry.is_file(follow_symlinks=False):
                                    info = entry.stat(follow_symlinks=False)
                                    state["file_entries"] += 1
                                    identity_key = (info.st_dev, info.st_ino)
                                    if info.st_ino and identity_key in identities:
                                        state["duplicate_hardlinks"] += 1
                                        continue
                                    identities.add(identity_key)
                                    size = info.st_size
                                    relative = Path(entry.path).relative_to(root)
                                    parts = {p.lower() for p in relative.parts}
                                    group = "dependency" if parts & {"node_modules", "venv", ".venv", "vendor"} else "build" if parts & {"dist", "build", "bin", "obj", "target", ".next"} else "cache" if parts & {".cache", "__pycache__", ".pytest_cache"} else "log" if "logs" in parts or relative.suffix.lower() == ".log" else "data" if parts & {"data", "uploads", "datasets"} or relative.suffix.lower() in {".db", ".sqlite", ".sqlite3"} else "source" if relative.suffix.lower() in {".py", ".js", ".ts", ".tsx", ".cs", ".java", ".cpp", ".css", ".html", ".md", ".json"} else "other"
                                    state["files"] += 1
                                    state["logical_bytes"] += size
                                    state["groups"][group] += size
                                    state["top_files"].append({"path": str(relative), "logical_bytes": size, "group": group})
                                    state["top_files"] = sorted(state["top_files"], key=lambda x: x["logical_bytes"], reverse=True)[:20]
                    except (OSError, ValueError):
                        state["errors"] += 1
                state.update(status="cancelled" if event.is_set() else "succeeded", finished_at=now(), truncated=state["truncated"] or bool(pending) or state["file_entries"] >= 50000 or time.monotonic() >= deadline)
            except Exception:
                state.update(status="failed", error="Quét dung lượng gặp lỗi.", finished_at=now())
            finally:
                artifact.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
        worker = threading.Thread(target=scan, daemon=True)
        self.disks[identity]["thread"] = worker
        worker.start()
        return dict(state)

    def disk_get(self, identity):
        if not isinstance(identity, str) or not re.fullmatch(r"[0-9a-f-]{36}", identity):
            raise ValueError("Scan ID không hợp lệ.")
        with self.lock:
            if identity in self.disks:
                return json.loads(json.dumps(self.disks[identity]["state"]))
        path = self.registry.data_root / "disk" / (identity + ".json")
        if not path.is_file():
            raise KeyError(identity)
        confine(path, [self.registry.data_root])
        value = json.loads(path.read_text(encoding="utf-8"))
        if not value:
            return {"id": identity, "status": "interrupted", "error": "Lượt quét trước chưa lưu kết quả hoàn tất."}
        return value

    def disk_cancel(self, identity):
        result = self.disk_get(identity)
        with self.lock:
            if identity in self.disks:
                self.disks[identity]["event"].set()
        return result

    def close(self):
        self.stop.set()
        with self.lock:
            workers = list(self.workflow_threads)
        if self.thread:
            self.thread.join(timeout=15)
        deadline = time.monotonic() + 25
        for worker in workers:
            worker.join(timeout=max(0, deadline - time.monotonic()))
        for item in list(self.disks.values()):
            item["event"].set()
        for item in list(self.disks.values()):
            if item.get("thread"):
                item["thread"].join(timeout=5)

    def _notify(self, item):
        try:
            previous = self._object("notifications", item["id"])
            item["read"] = previous.get("read", False)
        except KeyError:
            pass
        return self.registry.save_object("notifications", item)

    def notifications(self, filters=None):
        filters = filters or {}
        if not isinstance(filters, dict):
            raise ValueError("Bộ lọc không hợp lệ.")
        try:
            page = int(filters.get("page", 1)); size = int(filters.get("page_size", 20))
        except (TypeError, ValueError):
            raise ValueError("Trang không hợp lệ.") from None
        if not 1 <= page <= 10000 or not 1 <= size <= 100:
            raise ValueError("Trang không hợp lệ.")
        with self.registry.db() as db:
            rows = [json.loads(row[0]) for row in db.execute("SELECT metadata FROM notifications ORDER BY rowid DESC LIMIT 5000")]
            total_stored = db.execute("SELECT count(*) FROM notifications").fetchone()[0]
            unread = db.execute("SELECT count(*) FROM notifications WHERE coalesce(json_extract(metadata,'$.read'),0)=0").fetchone()[0]
        items = [row for row in rows if (not filters.get("unread") or not row.get("read"))
            and all(not filters.get(key) or row.get(key) == filters[key] for key in ("severity", "project_id", "action"))
            and (not filters.get("q") or str(filters["q"]).casefold() in row.get("message", "").casefold())]
        return {"items": items[(page-1)*size:page*size], "total": len(items), "unread_count": unread,
            "page": page, "page_size": size, "limited": total_stored > 5000}

    def notification_read(self, identity=None, read=True, all_unread=False):
        if type(read) is not bool or type(all_unread) is not bool or not all_unread and not isinstance(identity, str):
            raise ValueError("Thao tác thông báo không hợp lệ.")
        with self.lock, self.registry.db() as db:
            if all_unread:
                db.execute("UPDATE notifications SET metadata=json_set(metadata,'$.read',json(?)) WHERE coalesce(json_extract(metadata,'$.read'),0)=0", (json.dumps(read),))
            else:
                cursor = db.execute("UPDATE notifications SET metadata=json_set(metadata,'$.read',json(?)) WHERE id=?", (json.dumps(read), identity))
                if not cursor.rowcount:
                    raise KeyError(identity)
        return self.notifications()

    def _validate_action(self, action, target):
        if action not in {"health", "git_refresh", "github_refresh", "disk_snapshot", "backup", "dependency_check", "quality_report", "education_validate", "workflow"} or not isinstance(target, str) or len(target) > 100:
            raise ValueError("Action/target chưa được duyệt.")
        if action == "workflow":
            workflow = self._object("workflows", target)
            if not isinstance(workflow.get("steps"), list) or not 1 <= len(workflow["steps"]) <= 5:
                raise ValueError("Invalid workflow steps.")
            for step in workflow["steps"]:
                if not isinstance(step, dict) or step.get("action") == "workflow":
                    raise ValueError("Nested workflows are not supported.")
                self._validate_action(step.get("action"), step.get("target_id"))
        elif action == "github_refresh":
            self._object("radar", target)
        elif action == "education_validate":
            if not getattr(self, "education", None):
                raise ValueError("Education service unavailable.")
            self.education.source(target)
        elif action == "backup":
            if target != "core":
                raise ValueError("Backup target phải là core.")
        else:
            self.registry.project(target)

    def _action(self, action, target, deadline):
        if time.monotonic() >= deadline:
            raise TimeoutError("Action deadline exceeded")
        if action == "health":
            return self.health(target)["health"]
        if action == "github_refresh":
            return self.radar_refresh(target)
        if action == "git_refresh":
            value = self.registry.refresh_git(target)["git"]
            return {"status": "ready" if value["available"] else "error", "observed_at": value["observed_at"]}
        if action == "backup":
            value = self.registry.backup()
            return {"status": "ready", "path": value["path"], "created_at": value["created_at"]}
        if action == "quality_report":
            project = self.registry.project(target)
            runner = getattr(self, "runner", None)
            runs = [] if runner is None else [item for item in runner.list_runs() if isinstance(item.get("project_root"), str) and Path(item["project_root"]) == Path(project["root"]) and item.get("kind") != "service"]
            fields = ("id", "recipe_id", "status", "created_at", "finished_at", "exit_code")
            return {"status": "ready" if runs else "NOT_RUN", "runs": [{key: item.get(key) for key in fields} for item in runs[:20]], "scope": "Read-only latest retained Runner history (up to 200 global rows); no checks/builds executed."}
        if action == "education_validate":
            source = self.education.source(target)
            items = self.education.items(source["version_id"], limit=21)
            processed = []
            for item in items[:20]:
                if time.monotonic() >= deadline or self._cancelled(getattr(self.execution, "cancel_id", None)):
                    break
                value = self.education.validate(item["id"])
                processed.append({"id": item["id"], "status": value["status"]})
            return {"status": "ready", "source_id": target, "version_id": source["version_id"], "processed": processed, "limited": len(processed) < len(items), "scope": "First 20 current-version items, bounded by action deadline; validation only, existing rights/review gates preserved."}
        if action == "dependency_check":
            project = self.registry.project(target)
            root = confine(project["root"], self.registry.settings()["workspace_roots"])
            manifests = []
            for relative in project.get("manifests", [])[:100]:
                path = confine(root / relative, [root])
                manifests.append({"path": relative, "exists": path.is_file(), "installed_node_modules": (path.parent / "node_modules").is_dir() if path.name == "package.json" else None})
            return {"status": "ready", "manifests": manifests, "scope": "File presence only; no install/package scripts/network"}
        if action == "disk_snapshot":
            value = self.disk_start(target)
            while value["status"] == "running" and time.monotonic() < deadline and not self.stop.is_set() and not self._cancelled(getattr(self.execution, "cancel_id", None)):
                time.sleep(.05)
                value = self.disk_get(value["id"])
            if value["status"] == "running":
                self.disk_cancel(value["id"])
                if self._cancelled(getattr(self.execution, "cancel_id", None)):
                    return {"id": value["id"], "status": "cancelled", "truncated": True}
                raise TimeoutError("Disk snapshot deadline exceeded")
            return {"id": value["id"], "status": "ready" if value["status"] == "succeeded" else "error", "truncated": value["truncated"]}
        raise ValueError("Unknown action")

    def _execute(self, action, target, duration, retry_limit, identity, **metadata):
        self._validate_action(action, target)
        resource = "workflow:" + target if action == "workflow" else "github:" + target if action == "github_refresh" else "core:backup" if action == "backup" else "education:" + target if action == "education_validate" else "project:" + target
        duration = max(.001, min(120, duration))
        started = time.monotonic()
        deadline = started + duration
        cancel_id = metadata.get("workflow_run_id", identity)
        run = {"id": identity, "action": action, "target_id": target, "resource": resource, "max_duration": duration,
            "status": "running", "started_at": now(), "finished_at": None, "attempts": 0, "error": None, **metadata}
        with self.registry.db() as db:
            db.execute("BEGIN IMMEDIATE")
            prior = db.execute("SELECT metadata FROM schedule_runs WHERE id=?", (identity,)).fetchone()
            if prior:
                queued = json.loads(prior[0])
                if queued["status"] != "queued" or not metadata.get("schedule_id") or metadata["schedule_id"] != queued.get("schedule_id"):
                    return queued
            cursor = db.execute("INSERT INTO operation_leases VALUES(?,?,?) ON CONFLICT(resource) DO UPDATE SET owner=excluded.owner,expires_at=excluded.expires_at WHERE operation_leases.expires_at<=?", (resource, identity, after(duration + 30), now()))
            claimed = cursor.rowcount == 1
            if not claimed:
                run.update(status="skipped", finished_at=now(), error="Conflicting resource is still owned by another operation.")
            db.execute("INSERT INTO schedule_runs VALUES(?,?) ON CONFLICT(id) DO UPDATE SET metadata=excluded.metadata", (identity, json.dumps(run)))
        if not claimed:
            return run
        lease_stop = threading.Event()

        def renew():
            while not lease_stop.wait(1):
                try:
                    with self.registry.db() as db:
                        db.execute("BEGIN IMMEDIATE")
                        if lease_stop.is_set():
                            return
                        db.execute("UPDATE operation_leases SET expires_at=? WHERE resource=? AND owner=?", (after(duration + 30), resource, identity))
                        if metadata.get("schedule_id"):
                            row = db.execute("SELECT metadata FROM schedules WHERE id=?", (metadata["schedule_id"],)).fetchone()
                            schedule = json.loads(row[0]) if row else {}
                            if schedule.get("running_owner") == identity:
                                schedule["running_until"] = after(duration + 30)
                                db.execute("UPDATE schedules SET metadata=? WHERE id=?", (json.dumps(schedule), schedule["id"]))
                except (sqlite3.Error, ValueError):
                    continue  # Existing lease margin covers a short coordinated backup/write lock.

        keeper = threading.Thread(target=renew, daemon=True, name="operation-lease-renewal")
        keeper.start()
        try:
            for attempt in range(1 + (retry_limit if action not in {"backup", "workflow"} else 0)):
                run["attempts"] = attempt + 1
                try:
                    if self._cancelled(cancel_id):
                        run.update(status="cancelled", error="Cancelled before the next action.")
                        break
                    if time.monotonic() >= deadline or self.stop.is_set():
                        raise TimeoutError("Action deadline exceeded")
                    if action == "workflow":
                        workflow = self._object("workflows", target)
                        trace = {"id": metadata.get("workflow_run_id", str(uuid5(NAMESPACE_URL, identity + ":workflow"))), "workflow_id": target,
                            "operation_id": identity, "started_at": now(), "max_duration": duration, "status": "running", "steps": []}
                        self._save("workflow_runs", trace)
                        result = self._workflow_work(workflow, trace, deadline)
                    else:
                        previous = getattr(self.execution, "cancel_id", None)
                        self.execution.cancel_id = cancel_id
                        try:
                            result = self._action(action, target, deadline)
                        finally:
                            self.execution.cancel_id = previous
                    run["result"] = result
                    if self._cancelled(cancel_id) or result.get("status") == "cancelled":
                        run.update(status="cancelled", error="Cancellation requested; completed action result retained.")
                        break
                    if time.monotonic() > deadline:
                        raise TimeoutError("Action deadline exceeded; result retained but not reported successful")
                    if result.get("status") not in ("ready", "auth_required", "not_configured", "succeeded", "NOT_RUN"):
                        raise RuntimeError("Action returned " + str(result.get("status")))
                    run.update(status="succeeded", error=None)
                    break
                except Exception as error:
                    if self._cancelled(cancel_id):
                        run.update(status="cancelled", error="Cancellation requested; interrupted action did not complete.")
                        break
                    run.update(status="failed", error="Action exceeded time limit." if isinstance(error, TimeoutError) else "Action failed; see integration health/status for details.")
                    if action == "workflow" and run.get("result", {}).get("status") == "succeeded":
                        run["result"].update(status="failed", error=run["error"], finished_at=now())
                        self._save("workflow_runs", run["result"])
                    if isinstance(error, TimeoutError) or attempt >= retry_limit or self.stop.wait(min(2 ** attempt, 4)):
                        break
        finally:
            lease_stop.set()
            keeper.join(timeout=16)
            run["finished_at"] = now()
            with self.registry.db() as db:
                db.execute("UPDATE schedule_runs SET metadata=? WHERE id=?", (json.dumps(run, ensure_ascii=False), identity))
                db.execute("UPDATE operation_leases SET expires_at=? WHERE resource=? AND owner=?", (now(), resource, identity))
        return run

    def schedule_runs(self, schedule_id=None):
        runs = self._list("schedule_runs")
        for index, item in enumerate(runs):
            if item["status"] in {"queued", "running"}:
                # Refresh the row and its lease together. A stale list snapshot can
                # otherwise mistake a normal release for an expired running job.
                with self.registry.db() as db:
                    db.execute("BEGIN IMMEDIATE")
                    current = db.execute("SELECT metadata FROM schedule_runs WHERE id=?", (item["id"],)).fetchone()
                    if current is None:
                        continue
                    item = runs[index] = json.loads(current[0])
                    if item["status"] not in {"queued", "running"}:
                        continue
                    lease = db.execute("SELECT expires_at FROM operation_leases WHERE resource=? AND owner=?", (item.get("resource"), item["id"])).fetchone()
                    expired = lease[0] <= now() if lease else datetime.fromisoformat(item["started_at"]) + timedelta(seconds=item.get("max_duration", 120) + 30) < datetime.now(timezone.utc)
                    if expired:
                        item.update(status="interrupted", finished_at=now(), error="Previous owner did not finish before its lease expired.")
                        db.execute("UPDATE schedule_runs SET metadata=? WHERE id=?", (json.dumps(item, ensure_ascii=False), item["id"]))
        return [run for run in runs if schedule_id is None or run.get("schedule_id") == schedule_id]

    def workflows(self):
        return self._list("workflows")

    def workflow_save(self, body):
        if not isinstance(body, dict) or not isinstance(body.get("name"), str) or not 1 <= len(body["name"].strip()) <= 120 or not isinstance(body.get("steps"), list) or not 1 <= len(body["steps"]) <= 5:
            raise ValueError("Workflow cần tên và 1–5 bước đã duyệt.")
        steps = []
        for step in body["steps"]:
            if not isinstance(step, dict):
                raise ValueError("Workflow step không hợp lệ.")
            if step.get("action") == "workflow":
                raise ValueError("Nested workflows are not supported.")
            self._validate_action(step.get("action"), step.get("target_id"))
            steps.append({"action": step["action"], "target_id": step["target_id"]})
        identity = body.get("id") or str(uuid4())
        if body.get("id"):
            self._object("workflows", identity)
        return self._save("workflows", {"id": identity, "name": body["name"].strip(), "steps": steps, "updated_at": now()})

    def workflow_run(self, identity, background=False, duration=120):
        self._validate_action("workflow", identity)
        if type(duration) is not int or not 1 <= duration <= 120:
            raise ValueError("Workflow duration must be 1-120 seconds.")
        run = {"id": str(uuid4()), "workflow_id": identity, "started_at": now(), "max_duration": duration, "status": "running", "steps": []}
        def execute():
            try:
                result = self._execute("workflow", identity, duration, 0, run["id"], workflow_run_id=run["id"])
                if result.get("result"):
                    return result["result"]
                run.update(status=result["status"], finished_at=now(), error=result.get("error"))
            except Exception:
                run.update(status="failed", finished_at=now(), error="Workflow could not start; existing trace retained.")
            return self._save("workflow_runs", run)

        if background:
            response = json.loads(json.dumps(run))
            def background_run():
                try:
                    execute()
                finally:
                    with self.lock:
                        self.workflow_threads.discard(threading.current_thread())
            with self.lock:
                if self.stop.is_set() or len(self.workflow_threads) >= 4:
                    raise ValueError("Đã có 4 workflow chạy nền hoặc TungOS đang dừng. Hãy thử lại sau.")
                self._save("workflow_runs", run)
                worker = threading.Thread(target=background_run, daemon=True, name="manual-workflow")
                self.workflow_threads.add(worker)
                worker.start()
            return response
        self._save("workflow_runs", run)
        return execute()

    def _workflow_work(self, workflow, run, deadline):
        try:
            for index, step in enumerate(workflow["steps"]):
                if self._cancelled(run["id"]):
                    break
                if self.stop.is_set() or time.monotonic() >= deadline:
                    raise TimeoutError("Workflow total deadline exceeded before the next step.")
                result = self._execute(step["action"], step["target_id"], min(60, deadline - time.monotonic()), 0,
                    str(uuid5(NAMESPACE_URL, run["id"] + ":" + str(index))), workflow_id=workflow["id"], workflow_run_id=run["id"])
                run["steps"].append(result)
                self._save("workflow_runs", run)
                if result["status"] != "succeeded":
                    break
            succeeded = len(run["steps"]) == len(workflow["steps"]) and all(step["status"] == "succeeded" for step in run["steps"]) and time.monotonic() <= deadline
            run.update(status="cancelled" if self._cancelled(run["id"]) else "succeeded" if succeeded else "failed", finished_at=now())
        except Exception as error:
            run.update(status="failed", finished_at=now(), error="Workflow total deadline exceeded; completed steps retained." if isinstance(error, TimeoutError) else "Workflow failed; completed step results retained.")
        self._save("workflow_runs", run)
        self._notify({"id": "workflow:" + run["id"], "created_at": now(), "read": False, "action": "workflow", "status": run["status"], "severity": "info" if run["status"] == "succeeded" else "error", "message": workflow["name"] + ": " + run["status"], "run_id": run["id"]})
        return self._save("workflow_runs", run)

    def workflow_runs(self):
        runs = self._list("workflow_runs")
        operations = {run["id"]: run for run in self.schedule_runs()}
        for index, item in enumerate(runs):
            if item.get("status") == "running":
                operation = operations.get(item.get("operation_id", item["id"]))
                expired_legacy = not operation and datetime.fromisoformat(item["started_at"]) + timedelta(seconds=item.get("max_duration", 390) + 30) < datetime.now(timezone.utc)
                if operation and operation["status"] == "interrupted" or expired_legacy:
                    with self.registry.db() as db:
                        db.execute("BEGIN IMMEDIATE")
                        item = runs[index] = json.loads(db.execute("SELECT metadata FROM workflow_runs WHERE id=?", (item["id"],)).fetchone()[0])
                        if item["status"] == "running":
                            item.update(status="interrupted", finished_at=now(), error="Workflow owner lease expired; completed steps retained.")
                            db.execute("UPDATE workflow_runs SET metadata=? WHERE id=?", (json.dumps(item, ensure_ascii=False), item["id"]))
                elif self._cancelled(item["id"]):
                    item.update(status="cancelling", cancellation_scope="Stops at a safe action boundary; completed results retained.")
        return runs

    def workflow_templates(self):
        values = [
            ("project-health", "Báo cáo sức khỏe dự án", ["health"], "project", ["project.http.read"], "Đọc HTTP loopback; lưu metadata quan sát."),
            ("git-status", "Báo cáo Git local", ["git_refresh"], "project", ["project.git.read"], "Chỉ đọc Git local, không fetch hoặc chạy hook; lưu metadata quan sát."),
            ("github-watch", "Cập nhật repository theo dõi", ["github_refresh"], "radar", ["github.public.read"], "Gọi GitHub chính thức, có cache và giới hạn lượt; giữ snapshot."),
            ("disk-growth", "Snapshot dung lượng dự án", ["disk_snapshot"], "project", ["project.files.metadata.read"], "Quét metadata có giới hạn; không xoá dữ liệu."),
            ("backup-metadata", "Sao lưu metadata TungOS", ["backup"], "core", ["core.backup.write"], "Sao lưu SQLite phối hợp vào thư mục MỚI được giữ lại; loại trừ credential."),
            ("daily-readiness", "Sẵn sàng workspace hằng ngày", ["health", "git_refresh", "dependency_check"], "project", ["project.http.read", "project.git.read", "project.manifest.read"], "Không cài đặt, build hoặc khởi động; chỉ lưu quan sát."),
        ]
        values += [
            ("build-test", "Báo cáo lịch sử build/test", ["quality_report"], "project", ["runner.history.read"], "Chỉ đọc kết quả đã ghi; chưa có lịch sử thì báo NOT_RUN; không chạy build."),
            ("education-validation", "Kiểm tra học liệu staging", ["education_validate"], "source", ["education.validation.write"], "Kiểm tra tối đa 20 mục của phiên bản hiện tại; giữ nguyên quyền sử dụng và cổng duyệt thủ công."),
        ]
        return [{"id": identity, "name": name, "actions": actions, "target_kind": target, "permissions": permissions, "side_effects": effects, "resource": "core:backup" if target == "core" else target + ":<selected-id>", "status": "READY"} for identity,name,actions,target,permissions,effects in values]

    def workflow_from_template(self, body):
        if not isinstance(body, dict) or set(body) - {"template_id", "target_id", "name"}:
            raise ValueError("Invalid workflow template request.")
        template = next((item for item in self.workflow_templates() if item["id"] == body.get("template_id")), None)
        if not template or template["status"] != "READY":
            raise ValueError("Template unavailable; inspect its blocker.")
        if template["target_kind"] == "core" and body.get("target_id", "core") != "core":
            raise ValueError("Core template requires core target.")
        target = "core" if template["target_kind"] == "core" else body.get("target_id")
        return self.workflow_save({"name": body.get("name", template["name"]), "steps": [{"action": action, "target_id": target} for action in template["actions"]]})

    def disk_history(self, project_id=None):
        if project_id is not None:
            self.registry.project(project_id)
        directory = self.registry.data_root / "disk"
        values = []
        if directory.is_dir():
            try:
                confine(directory, [self.registry.data_root])
            except (OSError, ValueError):
                return []
            for path in list(directory.glob("*.json"))[:2000]:
                try:
                    if path.is_symlink() or path.stat().st_size > 1024 * 1024:
                        continue
                    item = json.loads(path.read_text(encoding="utf-8"))
                    if (isinstance(item, dict) and isinstance(item.get("project_id"), str)
                            and isinstance(item.get("created_at"), str) and isinstance(item.get("status"), str)
                            and type(item.get("logical_bytes")) is int and item["logical_bytes"] >= 0
                            and isinstance(item.get("groups"), dict)
                            and (project_id is None or item["project_id"] == project_id)):
                        values.append(item)
                except (OSError, ValueError):
                    continue
        values.sort(key=lambda item: item["created_at"])
        previous = {}
        for item in values:
            old = previous.get(item["project_id"])
            comparable = old and old["status"] == item["status"] == "succeeded" and not old.get("truncated") and not item.get("truncated") and not old.get("errors") and not item.get("errors")
            item["delta_bytes"] = item["logical_bytes"] - old["logical_bytes"] if comparable else None
            item["baseline_at"] = old["created_at"] if comparable else None
            item["comparison_note"] = "Cùng project, hai lượt quét đầy đủ." if comparable else "Chưa có hai snapshot đầy đủ cùng project; không suy ra tăng trưởng."
            if item["status"] == "succeeded":
                previous[item["project_id"]] = item
        return list(reversed(values[-200:]))

    def disk_overview(self):
        settings = self.registry.settings()
        volumes = []
        seen = set()
        for value in [*settings["workspace_roots"], str(self.registry.data_root)]:
            root = Path(value)
            key = root.anchor.casefold()
            if key in seen:
                continue
            seen.add(key)
            try:
                usage = shutil.disk_usage(root)
                volumes.append({"root": root.anchor, "total": usage.total, "used": usage.used, "free": usage.free, "observed_at": now()})
            except OSError:
                volumes.append({"root": root.anchor, "error": "Volume capacity unavailable", "observed_at": now()})
        caches = []
        for variable in ("NPM_CONFIG_CACHE", "PNPM_STORE_DIR", "PIP_CACHE_DIR", "UV_CACHE_DIR", "MAVEN_USER_HOME", "NUGET_PACKAGES", "PLAYWRIGHT_BROWSERS_PATH", "GRADLE_USER_HOME", "XDG_CACHE_HOME"):
            if os.environ.get(variable):
                value = os.environ[variable]
                try:
                    confine(value, settings["workspace_roots"])
                    scope = "inside_granted_workspace"
                except (OSError, ValueError):
                    scope = "outside_grant_or_missing_not_scanned"
                caches.append({"variable": variable, "path": value, "scope": scope, "scanned": False})
        history = self.disk_history()
        latest = {}
        for snapshot in history:
            latest.setdefault(snapshot["project_id"], snapshot)
        return {"volumes": volumes, "workspace_roots": settings["workspace_roots"], "data_root": str(self.registry.data_root),
            "known_cache_paths": caches, "snapshots": list(latest.values()), "measurement": "logical bytes; hardlinks deduplicated by file identity within each scan",
            "cleanup_advisor": [{"project_id": item["project_id"], "groups": item["groups"], "deletion_allowed": False,
                "message": "Phân loại theo đường dẫn; chưa chứng minh có thể tái tạo. Không có thao tác xóa."} for item in latest.values()]}

    def artifact_inventory(self):
        started = time.monotonic()
        deadline = started + 3
        root = self.registry.workspace
        paths = [root / "TungOS/tests/artifacts", root / "TungOS/.impeccable/review", root / ".tungos-test"] + [self.registry.data_root / name for name in ("backups", "app-backups", "education-exports", "runtime", "logs", "tmp")]
        paths += list(root.glob("_tungos_audit-*"))[:20]
        groups, entries, errors, skipped = [], 0, 0, 0
        for path in paths:
            if not path.exists():
                continue
            try:
                confine(path, [root, self.registry.data_root])
            except (OSError, ValueError):
                skipped += 1
                continue
            item = {"path": str(path), "logical_bytes": 0, "files": 0, "deletion_allowed": False, "estimated_reclaimable_bytes": None,
                "owner": "TungOS" if path.is_relative_to(self.registry.data_root) else "workspace artifacts", "risk": "retained evidence or application state",
                "reproducibility": "unproven", "in_use": "unknown", "modified_at": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(), "protection": "retained; no cleanup executor"}
            pending = [path]
            while pending and entries < 50000 and time.monotonic() < deadline:
                current = pending.pop()
                try:
                    with os.scandir(current) as children:
                        for child in children:
                            if entries >= 50000 or time.monotonic() >= deadline:
                                break
                            entries += 1
                            if child.is_symlink() or child.is_junction():
                                skipped += 1
                            elif child.is_dir(follow_symlinks=False):
                                pending.append(Path(child.path))
                            elif child.is_file(follow_symlinks=False):
                                item["files"] += 1
                                item["logical_bytes"] += child.stat(follow_symlinks=False).st_size
                except OSError:
                    errors += 1
            item["limited"] = bool(pending) or entries >= 50000 or time.monotonic() >= deadline
            groups.append(item)
            if entries >= 50000 or time.monotonic() >= deadline:
                break
        return {"observed_at": now(), "groups": groups, "entries": entries, "errors": errors, "skipped_links": skipped,
            "duration_seconds": round(time.monotonic() - started, 3), "limited": entries >= 50000 or time.monotonic() >= deadline,
            "scope": "Tên/kích thước file tại các thư mục artifact TungOS đã biết; không đọc nội dung, không quét cache ổ C. Tổng logical, chưa đo allocated size hoặc dung lượng có thể thu hồi."}

    def cleanup_proposal(self):
        inventory = self.artifact_inventory()
        return {"observed_at": inventory["observed_at"], "deletion_allowed": False, "limited": inventory["limited"],
            "candidates": [{**item, "recommendation": "Review ownership, active use and reproducibility before any separately authorized cleanup."} for item in inventory["groups"]],
            "scope": "Metadata proposal only; no commands or deletion executor."}

    def cache_inventory(self):
        paths = self.disk_overview()["known_cache_paths"]
        defaults = []
        home, local = os.environ.get("USERPROFILE"), os.environ.get("LOCALAPPDATA")
        for tool, parent, relative in (("npm", local, "npm-cache"), ("pip", local, "pip/Cache"), ("uv", local, "uv/cache"), ("playwright", local, "ms-playwright"), ("maven", home, ".m2/repository"), ("nuget", home, ".nuget/packages")):
            if parent:
                defaults.append({"tool": tool, "path": str(Path(parent) / relative), "source": "documented default candidate; runtime override not resolved", "confirmed": False, "scanned": False, "scope": "outside_grant_not_scanned", "bytes": None})
        configs = []
        for project in self.registry.projects()[:100]:
            for name in (".npmrc", ".yarnrc.yml", "pnpm-workspace.yaml", "pyproject.toml", "NuGet.Config", "pom.xml"):
                try:
                    path = confine(Path(project["root"]) / name, self.registry.settings()["workspace_roots"])
                    if path.is_file():
                        configs.append({"project_id": project["id"], "path": str(path), "bytes": path.stat().st_size, "contents_read": False, "cache_override": "unknown; configuration contents may include credentials"})
                except (OSError, ValueError):
                    continue
        return {"observed_at": now(), "paths": paths, "default_candidates": defaults, "workspace_config_metadata": configs, "deletion_allowed": False,
            "scope": "Explicit runtime environment paths, unconfirmed default candidates and metadata-only workspace config discovery; no outside-profile scan/config content read, Docker/WSL or AI conversation store access; size/reclaimability unknown.",
            "migration_proposals": [{"tool": tool, "official_setting": setting, "suggested_root": "D:/DeveloperCache/" + tool, "applied": False} for tool,setting in (("npm", "npm config cache"), ("pnpm", "pnpm config store-dir"), ("pip", "PIP_CACHE_DIR"), ("uv", "UV_CACHE_DIR"), ("maven", "maven.repo.local"), ("nuget", "NUGET_PACKAGES"), ("playwright", "PLAYWRIGHT_BROWSERS_PATH"))]}

    def app_backup_profiles(self):
        values = [
            ("knowledge", "Knowledge Assistant", "PostgreSQL logical dump with explicit isolated database ownership; uploads and integration configuration need separate scope."),
            ("career", "VietCareer", "PostgreSQL logical dump with explicit isolated database ownership; CV/uploads need separate scope."),
            ("english", "EnglishFlow", "Browser export for browser-local learning state; server SQLite fixture helper only for explicitly owned test fixtures."),
            ("hsk", "LuyenThiHSK", "SQLite backup API for owned hsk-content.sqlite (content, learner attempts/results); separate media assets export; sessions excluded."),
            ("interview", "Interview Practice", "SQL Server native backup/export under separately verified database permission; never copy live database files."),
        ]
        return [{"id": identity, "name": name, "method": method, "status": "METADATA_ONLY", "estimated_bytes": None,
            "database": "PostgreSQL" if identity in {"knowledge", "career"} else "SQL Server" if identity == "interview" else "browser local state; separately owned test SQLite only" if identity == "english" else "SQLite hsk-content.sqlite: content, learner attempts/results",
            "uploads_assets": "Separate app-owned export required; not included", "content_pack": "Versioned source assets; separate explicit export", "configuration": "Non-secret allowlisted settings only; not yet exported", "version": "Must be pinned from selected application at execution; unknown",
            "restore_method": "Validate version/integrity; restore to NEW owned app instance/database; scheduler and integrations disabled until reviewed", "excluded": ["credentials", "sessions", "integration tokens", "unscoped personal documents/CV", "live database file copies"],
            "permissions": ["explicit app data ownership", "new destination"], "required_tools": ["PostgreSQL18 pg_dump", "PostgreSQL18 pg_restore"] if identity in {"knowledge", "career"} else [],
            "tooling_status": "NATIVE_PATH_CONFIGURATION_REQUIRED" if identity in {"knowledge", "career"} else "APPLICATION_EXPORT_CONFIGURATION_REQUIRED", "tooling_evidence": "docs/sprints/2026-12-08/final-native-postgres.md" if identity in {"knowledge", "career"} else None,
            "blockers": ["Select the verified native tool path and an explicitly scoped app instance/database; restore requires a NEW destination. Production personal-data scope must be explicit"],
            "fixture_sqlite_available": identity == "english", "credentials_included": False} for identity,name,method in values]

    def backup_sqlite_fixture(self, profile_id, fixture_id):
        if profile_id != "english" or not isinstance(fixture_id, str) or not re.fullmatch(r"[a-f0-9]{32}", fixture_id):
            raise ValueError("Only explicitly owned English SQLite fixtures are supported.")
        root = self.registry.data_root / "app-fixtures" / fixture_id
        marker = confine(root / "ownership.json", [self.registry.data_root])
        source = confine(root / "content.sqlite3", [self.registry.data_root])
        if marker.stat().st_size > 4096 or marker.stat().st_nlink != 1 or source.stat().st_nlink != 1:
            raise ValueError("Invalid fixture ownership or linked database.")
        ownership = json.loads(marker.read_text(encoding="utf-8"))
        if ownership != {"purpose": "TungOS isolated SQLite fixture ONLY", "profile_id": profile_id, "fixture_id": fixture_id}:
            raise ValueError("Fixture ownership marker does not match.")
        parent = self.registry.data_root / "app-backups"
        parent.mkdir(exist_ok=True)
        parent = confine(parent, [self.registry.data_root])
        destination = parent / uuid4().hex
        destination.mkdir()
        target = destination / "content.sqlite3"
        deadline = time.monotonic() + 20
        def progress(_status, _remaining, _total):
            if time.monotonic() >= deadline:
                raise ValueError("Fixture backup exceeded deadline; incomplete artifacts retained.")
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=1)) as origin, closing(sqlite3.connect(target)) as output:
            output.set_progress_handler(lambda: int(time.monotonic() >= deadline), 1000)
            origin.backup(output, pages=128, progress=progress, sleep=.01)
            if output.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Fixture backup integrity failed; incomplete artifacts retained.")
        with target.open("rb") as stream:
            checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        report = {"schemaVersion": 1, "profile_id": profile_id, "fixture_id": fixture_id, "created_at": now(), "path": str(destination),
            "sha256": checksum, "bytes": target.stat().st_size, "integrity": "ok", "scope": "Owned synthetic SQLite fixture only; excludes credentials/browser state/uploads."}
        with (destination / "manifest.json").open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2)
        return report
    def _github_request(self, path, etag=None):
        connection = http.client.HTTPSConnection("api.github.com", timeout=8)
        headers = {"User-Agent": "TungOS-local", "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if os.environ.get("TUNGOS_GITHUB_TOKEN"):
            headers["Authorization"] = "Bearer " + os.environ["TUNGOS_GITHUB_TOKEN"]
        if etag:
            headers["If-None-Match"] = etag
        try:
            connection.request("GET", path, headers=headers)
            response = connection.getresponse()
            body = response.read(1024 * 1024 + 1)
            if len(body) > 1024 * 1024:
                raise ValueError("GitHub response exceeds limit")
            return response.status, {k.lower(): v for k, v in response.getheaders()}, body
        finally:
            connection.close()

    def _github_cached(self, path):
        identity = str(uuid5(NAMESPACE_URL, "github-api:" + path))
        with self.lock:
            try:
                item = self._object("github_cache", identity)
            except KeyError:
                item = {"id": identity, "path": path, "data": None}
            if item.get("next_refresh_at", "") > now():
                return {**item, "cached": True}
            for limited in self._list("github_cache"):
                if limited.get("status") == "rate_limited" and limited.get("next_refresh_at", "") > now():
                    item.update(status="rate_limited", cached=True, next_refresh_at=limited["next_refresh_at"], error="GitHub quota cooldown is active; no request sent.")
                    return self._save("github_cache", item)
            item.update(checked_at=now(), next_refresh_at=after(60), cached=False)
            try:
                code, headers, body = self._github_request(path, item.get("etag"))
                item.update(http_status=code, rate_limit_remaining=headers.get("x-ratelimit-remaining"), rate_limit_reset=headers.get("x-ratelimit-reset"))
                if code == 304 and item.get("data") is not None:
                    item.update(status="ready", error=None, cached=True)
                elif code == 200:
                    value = json.loads(body)
                    if not isinstance(value, (dict, list)):
                        raise ValueError("Invalid GitHub response")
                    item.update(status="ready", data=value, etag=headers.get("etag"), error=None)
                else:
                    limited = code == 429 or code == 403 and headers.get("x-ratelimit-remaining") == "0"
                    item.update(status="rate_limited" if limited else "not_found" if code == 404 else "error", error="GitHub HTTP " + str(code) + "; redirects are not followed.")
                    if limited:
                        delay = 60
                        if headers.get("retry-after", "").isdigit():
                            delay = max(delay, min(86400, int(headers["retry-after"])))
                        if headers.get("x-ratelimit-reset", "").isdigit():
                            delay = max(delay, min(86400, int(headers["x-ratelimit-reset"]) - int(time.time())))
                        item["next_refresh_at"] = after(delay)
            except (OSError, ValueError, http.client.HTTPException):
                item.update(status="error", error="GitHub request failed; previous evidence retained.")
            return self._save("github_cache", item)

    @staticmethod
    def _repository_metadata(value):
        return {"id": value.get("id"), "full_name": value.get("full_name"), "url": value.get("html_url"),
            "description": value.get("description"), "language": value.get("language"), "topics": value.get("topics", []),
            "license": value.get("license"), "stars": value.get("stargazers_count"), "forks": value.get("forks_count"),
            "updated_at": value.get("updated_at"), "pushed_at": value.get("pushed_at"), "archived": value.get("archived")}

    @staticmethod
    def _cache_evidence(item):
        return {key: item.get(key) for key in ("status", "cached", "checked_at", "next_refresh_at", "http_status", "rate_limit_remaining", "rate_limit_reset", "error")}

    def github_search(self, filters):
        if not isinstance(filters, dict):
            raise ValueError("Search filters must be an object.")
        terms = []
        for key, qualifier in (("q", None), ("language", "language"), ("topic", "topic"), ("license", "license"), ("owner", "user"), ("stars", "stars"), ("updated", "pushed")):
            value = filters.get(key, "")
            if not isinstance(value, str) or len(value) > 200 or any(ord(c) < 32 for c in value):
                raise ValueError("Invalid search filter: " + key)
            if value.strip():
                if qualifier and not re.fullmatch(r"[A-Za-z0-9_.+<>=:/-]+", value):
                    raise ValueError("Invalid search qualifier: " + key)
                terms.append((qualifier + ":" if qualifier else "") + value.strip())
        for key in ("archived", "fork"):
            value = filters.get(key)
            if value not in (None, "", "any"):
                if value not in (True, False, "true", "false"):
                    raise ValueError("Invalid boolean filter: " + key)
                terms.append(key + ":" + str(value).lower())
        sort = filters.get("sort", "stars")
        if sort not in ("stars", "updated", "forks", "best-match") or not terms or len(" ".join(terms)) > 500:
            raise ValueError("Provide a bounded query and valid sort.")
        params = {"q": " ".join(terms), "per_page": 30}
        if sort != "best-match":
            params.update(sort=sort, order="desc")
        result = self._github_cached("/search/repositories?" + urlencode(params))
        value = result.get("data") or {}
        items = value.get("items", []) if isinstance(value, dict) else []
        return {"status": result["status"], "items": [self._repository_metadata(item) for item in items[:30] if isinstance(item, dict)],
            "total_count": value.get("total_count", 0) if isinstance(value, dict) else 0,
            "incomplete_results": value.get("incomplete_results", False) if isinstance(value, dict) else False,
            "cache": self._cache_evidence(result), "scope": "Official GitHub search; ranked by requested sort, not GitHub Trending."}

    def github_analyze(self, radar_id):
        repo = self._object("radar", radar_id)
        prefix = "/repos/" + quote(repo["owner"], safe="") + "/" + quote(repo["repo"], safe="")
        metadata = self._github_cached(prefix)
        readme = self._github_cached(prefix + "/readme")
        tree = self._github_cached(prefix + "/contents")
        raw = metadata.get("data") or {}
        raw = raw if isinstance(raw, dict) else {}
        files = [{"name": item.get("name"), "path": item.get("path"), "type": item.get("type"), "size": item.get("size")} for item in (tree.get("data") or [])[:1000] if isinstance(item, dict)] if isinstance(tree.get("data"), list) else []
        names = {item["name"] for item in files}
        readme_value = readme.get("data") or {}
        text = ""
        truncated = False
        if isinstance(readme_value, dict) and readme_value.get("encoding") == "base64" and isinstance(readme_value.get("content"), str):
            try:
                decoded = base64.b64decode(readme_value["content"], validate=False)
                text = decoded[:65536].decode("utf-8", errors="replace")
                truncated = len(decoded) > 65536
            except (ValueError, TypeError):
                pass
        evidence = []
        if raw.get("language"):
            evidence.append({"value": raw["language"], "source": "GitHub metadata.language"})
        for filename, stack in (("package.json", "Node.js manifest"), ("pyproject.toml", "Python manifest"), ("requirements.txt", "Python requirements"), ("Cargo.toml", "Rust manifest"), ("go.mod", "Go module"), ("Dockerfile", "Docker build instructions")):
            if filename in names:
                evidence.append({"value": stack, "source": filename})
        matches = []
        canonical = repo["url"].removesuffix(".git").rstrip("/").casefold()
        for project in self.registry.projects():
            remote = project.get("remote", "").removesuffix(".git").rstrip("/").casefold()
            if remote == canonical:
                matches.append({"project_id": project["id"], "name": project["name"], "root": project["root"], "evidence": "Registered Git origin exactly matches " + repo["url"]})
        return {"id": radar_id, "url": repo["url"], "status": metadata["status"], "metadata": self._repository_metadata(raw),
            "readme": {"text": text, "path": readme_value.get("path") if isinstance(readme_value, dict) else None, "truncated": truncated, "status": readme["status"]},
            "root_files": files, "stack_evidence": evidence,
            "dependency_evidence": [{"source": item["source"], "note": "Manifest present; dependency names/versions not fetched or verified."} for item in evidence if "manifest" in item["value"].lower() or "requirements" in item["value"].lower()],
            "activity": {"pushed_at": raw.get("pushed_at"), "updated_at": raw.get("updated_at"), "archived": raw.get("archived"), "source": "GitHub repository metadata; no claim of maintenance quality."},
            "license": {"metadata": raw.get("license"), "files": sorted(name for name in names if isinstance(name, str) and name.lower().startswith(("license", "copying"))), "note": "License metadata/file presence only; terms not legally reviewed."},
            "security": {"policy_present": "SECURITY.md" in names, "note": "Root file observation only; nested policies and vulnerabilities not audited."},
            "setup": {"source": "README", "note": "Read README for setup instructions; no commands executed or dependencies installed."},
            "workspace_matches": matches, "use_case": {"description": raw.get("description"), "source": "Repository description; applicability requires user review."},
            "cache": {"metadata": self._cache_evidence(metadata), "readme": self._cache_evidence(readme), "root": self._cache_evidence(tree)},
            "scope": "Official GitHub metadata, bounded README and root listing only. No clone, install, AI inference or remote code execution."}
