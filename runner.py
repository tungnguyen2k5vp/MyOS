"""Bounded, local, reviewed task recipes. No application scripts are executed."""
from __future__ import annotations

import json
from contextlib import contextmanager
import os
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import threading
import time
import socket
import http.client
from windows_process import OwnedProcess
import recipes as reviewed_recipes
import managed_profiles
from datetime import datetime, timezone
from uuid import uuid4


def utc():
    return datetime.now(timezone.utc).isoformat()


def redact(value):
    value = re.sub(r"(?i)(https?://)[^\s/@]+:[^\s/@]+@", r"\1[REDACTED]@", value)
    value = re.sub(r"(?i)((?:password|passwd|secret|token|api[_-]?key|authorization)\s*[=:]\s*)(?:bearer\s+)?[^\s,;]+", r"\1[REDACTED]", value)
    return re.sub(r"\b(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+|sk-[A-Za-z0-9_-]{12,})", "[REDACTED]", value)


def git_filter_guard(root, executable):
    """Block executable filters only when effective attributes apply them to tracked paths."""
    prefix = [str(executable), "-c", "core.fsmonitor=false", "-c", f"safe.directory={root}", "-C", str(root)]
    def probe(args, source=None, limit=4 * 1024 * 1024, allowed=(0,)):
        with subprocess.Popen(prefix + args, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                stdin=subprocess.PIPE if source is not None else subprocess.DEVNULL,
                shell=False, env=child_environment(), creationflags=0x08000000 if os.name == "nt" else 0) as process:
            captured = bytearray()
            overflow = threading.Event()
            def drain():
                try:
                    while chunk := process.stdout.read(4096):
                        if len(captured) + len(chunk) > limit:
                            overflow.set()
                        captured.extend(chunk[:max(0, limit - len(captured))])
                except (OSError, ValueError):
                    overflow.set()
            def feed():
                try:
                    process.stdin.write(source)
                    process.stdin.close()
                except (OSError, ValueError):
                    overflow.set()
            reader = threading.Thread(target=drain, daemon=True)
            reader.start()
            writer = threading.Thread(target=feed, daemon=True) if source is not None else None
            if writer:
                writer.start()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
                raise ValueError("Không kiểm tra được Git filter an toàn; recipe bị chặn.")
            reader.join(timeout=2)
            if writer:
                writer.join(timeout=2)
            process.stdout.close()
            if process.returncode not in allowed or overflow.is_set() or reader.is_alive() or writer and writer.is_alive():
                raise ValueError("Không kiểm tra được Git filter an toàn; recipe bị chặn.")
            return bytes(captured)
    configured = probe(["config", "--get-regexp", r"^filter\..*\.(clean|process|smudge)$"], limit=65536, allowed=(0, 1))
    drivers = set()
    try:
        for line in configured.decode("utf-8", errors="strict").splitlines():
            parts = line.split(None, 1)
            match = re.fullmatch(r"filter\.(.+)\.(clean|process|smudge)", parts[0]) if parts else None
            if not match:
                raise ValueError("Cấu hình Git filter không hợp lệ.")
            if len(parts) == 2 and parts[1].strip():
                drivers.add(match[1].encode("utf-8"))
    except UnicodeError:
        raise ValueError("Không đọc được tên Git filter an toàn.") from None
    if not drivers:
        return
    paths = probe(["ls-files", "-z"])
    if not paths:
        return
    if not paths.endswith(b"\0"):
        raise ValueError("Danh sách tracked path không hợp lệ.")
    attributes = probe(["check-attr", "-z", "--stdin", "filter"], source=paths, limit=12 * 1024 * 1024)
    fields = attributes.split(b"\0")
    if fields[-1] != b"" or (len(fields) - 1) % 3 or (len(fields) - 1) // 3 != len(paths.split(b"\0")) - 1:
        raise ValueError("Kết quả Git attributes không hợp lệ.")
    expected_paths = paths.split(b"\0")[:-1]
    for index in range(0, len(fields) - 1, 3):
        path, attribute, value = fields[index:index + 3]
        if path != expected_paths[index // 3] or attribute != b"filter":
            raise ValueError("Kết quả Git attributes không khớp tracked path.")
        if value in drivers:
            raise ValueError("Tracked path áp dụng Git filter chưa được duyệt; recipe bị chặn để tránh chạy chương trình repository.")


def child_environment():
    env = {key: value for key, value in os.environ.items()
        if not key.upper().startswith("TUNGOS_") and not re.search(r"(?i)(TOKEN|PASSWORD|SECRET|API_?KEY|CREDENTIAL|CONNECTIONSTRING|DATABASE_URL|DB_URL|PGPASSFILE|NODE_OPTIONS|NODE_PATH|ESBUILD_BINARY_PATH|DOTNET_STARTUP_HOOKS|DOTNET_ADDITIONAL_DEPS|HOSTINGSTARTUPASSEMBLIES)", key)}
    env.update({"GIT_OPTIONAL_LOCKS": "0", "GIT_TERMINAL_PROMPT": "0", "PYTHONIOENCODING": "utf-8"})
    return env


class Runner:
    def __init__(self, data_root: Path, workspace_roots: list[Path]):
        self.roots = [Path(p).resolve(strict=True) for p in workspace_roots]
        found_git = shutil.which("git")
        self.git = Path(found_git).resolve(strict=True) if found_git else None
        if self.git and any(self.git.is_relative_to(root) for root in self.roots):
            self.git = None
        self.lock = threading.RLock()
        self.slots = threading.BoundedSemaphore(2)
        self.service_slots = threading.BoundedSemaphore(4)
        self.processes = {}
        self.threads = []
        self.stopping = False
        self.db_path = Path(data_root).resolve() / "tasks.sqlite3"
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with self._db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, recipe_id TEXT, project_root TEXT, status TEXT, created_at TEXT, started_at TEXT, finished_at TEXT, exit_code INTEGER, log TEXT NOT NULL DEFAULT '', error TEXT)")
            columns = {row[1] for row in db.execute("PRAGMA table_info(runs)")}
            for name, sql_type in [("kind", "TEXT"), ("service_status", "TEXT"), ("port", "INTEGER"), ("source_fingerprint", "TEXT"), ("runtime_root", "TEXT"), ("readiness_at", "TEXT")]:
                if name not in columns:
                    db.execute(f"ALTER TABLE runs ADD COLUMN {name} {sql_type}")
            db.execute("UPDATE runs SET status='interrupted',finished_at=?,error='Runner restarted; previous process was not adopted.' WHERE status IN ('queued','running')", (utc(),))
            db.execute("UPDATE runs SET service_status='unknown' WHERE kind='service' AND status='interrupted'")

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def _update(self, run_id, **fields):
        with self.lock, self._db() as db:
            db.execute("UPDATE runs SET " + ",".join(k + "=?" for k in fields) + " WHERE id=?", (*fields.values(), run_id))

    def _root(self, value):
        raw = Path(os.path.abspath(value))
        # Reject reparse points before resolving; resolving first conceals junctions.
        for part in [raw, *raw.parents]:
            info = part.lstat()
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
                raise ValueError("Symlink/junction paths are not allowed.")
        root = raw.resolve(strict=True)
        if not root.is_dir() or not any(root.is_relative_to(p) for p in self.roots):
            raise ValueError("Project root is outside registered workspace roots.")
        return root

    def recipes(self, project_root: Path):
        root = self._root(project_root)
        found = []
        if (root / ".git").exists() and self.git:
            found.extend([
                {"id": "git.status", "label": "Trạng thái Git", "kind": "check", "description": "Đọc branch và thay đổi local; không fetch."},
                {"id": "git.check", "label": "Kiểm tra staged diff", "kind": "check", "description": "Kiểm tra khoảng trắng trong staged diff; không đọc bộ lọc working tree hoặc sửa tệp."},
            ])
        if (root / "package.json").is_file():
            found.append({"id": "manifest.check", "label": "Kiểm tra manifest", "kind": "check", "description": "Parse package.json bằng thư viện chuẩn; không chạy npm scripts."})
        return found + reviewed_recipes.available(root) + managed_profiles.available(root, self.db_path.parent)

    def start(self, project_root: Path, recipe_id: str):
        root = self._root(project_root)
        if recipe_id not in {r["id"] for r in self.recipes(root)}:
            raise ValueError("Recipe is unavailable or not reviewed.")
        managed = recipe_id in {item["id"] for item in managed_profiles.available(root, self.db_path.parent)}
        if managed or recipe_id in {item["id"] for item in reviewed_recipes.available(root)}:
            runtime = self.db_path.parent / "tasks" / str(uuid4())
            plan = managed_profiles.resolve(root, recipe_id, runtime, self.db_path.parent) if managed else reviewed_recipes.resolve(root, recipe_id, runtime)
            if plan["kind"] == "service":
                with self.lock:
                    if any(item.get("kind") == "service" and item["project_root"] == str(root) and item["recipe_id"] == recipe_id and item["status"] in ("queued", "running") for item in self.list_runs()):
                        raise ValueError("A managed service is already active for this project.")
                    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
                        try:
                            probe.bind(("127.0.0.1", plan["port"]))
                        except OSError:
                            raise ValueError("Service port is occupied; no external process was stopped.") from None
                    return self._launch(root, recipe_id, plan["args"], plan=plan)
            return self._launch(root, recipe_id, plan["args"], plan=plan)
        if recipe_id.startswith("git."):
            marker = root / ".git"
            if marker.is_symlink() or getattr(marker.lstat(), "st_file_attributes", 0) & 0x400:
                raise ValueError("Git marker cannot be a junction/symlink.")
            self._git_marker(root)
            git_filter_guard(root, self.git)
            # Git config can execute arbitrary fsmonitor hooks; explicitly disable it.
            args = [str(self.git), "-c", "core.fsmonitor=false", "-c", f"safe.directory={root}", "-C", str(root)]
            args += ["status", "--short", "--branch"] if recipe_id == "git.status" else ["diff", "--cached", "--no-ext-diff", "--no-textconv", "--check"]
        else:
            manifest = root / "package.json"
            if manifest.is_symlink() or getattr(manifest.lstat(), "st_file_attributes", 0) & 0x400 or manifest.stat().st_size > 2 * 1024 * 1024:
                raise ValueError("Manifest must be a bounded regular local file.")
            code = "import json,pathlib; p=pathlib.Path('package.json'); assert not p.is_symlink() and not (getattr(p.lstat(),'st_file_attributes',0)&1024); assert p.stat().st_size<=2097152; x=json.loads(p.read_text(encoding='utf-8-sig')); assert isinstance(x,dict), 'Manifest must be an object'; print('package.json: valid JSON object')"
            args = [sys.executable, "-I", "-c", code]
        return self._launch(root, recipe_id, args)

    def _git_marker(self, root):
        marker = root / ".git"
        if marker.is_file():
            if marker.stat().st_size > 4096:
                raise ValueError("Git worktree marker is too large.")
            content = marker.read_text(encoding="utf-8").strip()
            if not content.startswith("gitdir: "):
                raise ValueError("Invalid worktree marker.")
            self._root(root / content[8:])
        else:
            self._root(marker)

    def _launch(self, root, recipe_id, args, timeout=60, plan=None):
        """Private fixture seam; callers must never expose arbitrary args through API."""
        root = self._root(root)
        with self.lock:
            if self.stopping:
                raise ValueError("Runner is closing.")
            self.threads = [thread for thread in self.threads if thread.is_alive()]
            with self._db() as db:
                active = db.execute("SELECT count(*) FROM runs WHERE status IN ('queued','running')").fetchone()[0]
            if active >= 20:
                raise ValueError("Task queue is full (20 active runs).")
            run_id = str(uuid4())
            with self._db() as db:
                db.execute("INSERT INTO runs(id,recipe_id,project_root,status,created_at) VALUES(?,?,?,'queued',?)", (run_id, recipe_id, str(root), utc()))
            if plan:
                self._update(run_id, kind=plan["kind"], service_status="starting" if plan["kind"] == "service" else None,
                    port=plan.get("port"), source_fingerprint=plan["fingerprint"], runtime_root=str(plan["runtime"]))
            thread = threading.Thread(target=self._work, args=(run_id, root, args, min(60, max(.1, timeout)), plan), daemon=True)
            self.threads.append(thread)
            thread.start()
        return self.get(run_id)

    def _work(self, run_id, root, args, timeout, plan=None):
        with self.service_slots if plan and plan["kind"] == "service" else self.slots:
            with self.lock:
                if self.get(run_id)["status"] != "queued" or self.stopping:
                    return
                self._update(run_id, status="running", started_at=utc())
                try:
                    self._root(root)
                    workdir = root
                    if plan:
                        current = managed_profiles.resolve(root, plan["id"], plan["runtime"], self.db_path.parent) if plan.get("managed") else reviewed_recipes.resolve(root, plan["id"], plan["runtime"])
                        if current["fingerprint"] != plan["fingerprint"]:
                            raise ValueError("Recipe fingerprint changed while queued.")
                        plan["runtime"].mkdir(parents=True, exist_ok=False)
                        workdir = Path(current["workdir"]).resolve(strict=True) if plan.get("managed") else self._root(current["workdir"])
                        if plan.get("managed") and not workdir.is_relative_to(self.db_path.parent):
                            raise ValueError("Managed cwd must stay in its owned data root.")
                    recipe_id = self.get(run_id)["recipe_id"]
                    if recipe_id in ("git.status", "git.check", "manifest.check"):
                        if recipe_id not in {r["id"] for r in self.recipes(root)}:
                            raise ValueError("Recipe source changed while queued.")
                        source = root / ("package.json" if recipe_id == "manifest.check" else ".git")
                        if source.is_symlink() or getattr(source.lstat(), "st_file_attributes", 0) & 0x400:
                            raise ValueError("Recipe source became a junction/symlink.")
                        if recipe_id.startswith("git."):
                            self._git_marker(root)
                            git_filter_guard(root, self.git)
                    env = child_environment()
                    if plan:
                        env.update({"TEMP": str(plan["runtime"]), "TMP": str(plan["runtime"]), "NODE_COMPILE_CACHE": str(plan["runtime"] / "node-cache")})
                        if plan.get("managed"):
                            env.update(managed_profiles.environment(plan))
                    factory = OwnedProcess if os.name == "nt" else subprocess.Popen
                    proc = factory(args, cwd=workdir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, shell=False, env=env,
                        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
                        start_new_session=os.name != "nt")
                    # The live Popen handle is ownership; no PID adoption from stored history.
                    self.processes[run_id] = proc
                except Exception as exc:
                    self._update(run_id, status="failed", service_status="failed" if plan and plan["kind"] == "service" else None, finished_at=utc(), error=redact(str(exc)))
                    return
            output = bytearray()
            read_errors = []
            def read():
                try:
                    while chunk := proc.stdout.read1(4096):
                        # Keep a bounded prefix but drain the pipe to avoid child deadlocks.
                        previous = len(output)
                        output.extend(chunk[:max(0, 65536 - len(output))])
                        if len(output) > previous:
                            live_log = redact(output.decode("utf-8", errors="replace")).encode("utf-8")[:65536].decode("utf-8", errors="ignore")
                            try:
                                self._update(run_id, log=live_log)
                            except sqlite3.OperationalError:
                                pass  # Keep draining the pipe during a write lock; the final log is retained in memory.
                except (OSError, ValueError):
                    read_errors.append("Output stream could not be fully read.")
                finally:
                    proc.stdout.close()
            reader = threading.Thread(target=read, daemon=True)
            reader.start()
            error = None
            try:
                if plan and plan["kind"] == "service":
                    self._monitor_service(run_id, proc, plan["port"], plan)
                else:
                    proc.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                error = "Task exceeded its time limit."
            except Exception:
                error = "Task or service monitoring failed; the owned process was stopped."
            finally:
                if proc.poll() is None:
                    with self.lock:
                        self._stop(run_id, proc)
                if isinstance(proc, OwnedProcess):
                    proc.close()  # Includes descendants after either normal exit or a monitor failure.
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    error = "Owned process did not exit after termination; no external PID was targeted."
            reader.join(timeout=2)
            with self.lock:
                self.processes.pop(run_id, None)
                cancelled = self.get(run_id)["status"] == "cancelled"
                log = redact(output.decode("utf-8", errors="replace"))
                log = log.encode("utf-8")[:65536].decode("utf-8", errors="ignore")
                error = error or (read_errors[0] if read_errors else None)
                terminal = "cancelled" if cancelled else "failed" if error or proc.returncode else "succeeded"
                self._update(run_id, status=terminal, service_status=("stopped" if cancelled or terminal == "succeeded" else "failed") if plan and plan["kind"] == "service" else None, finished_at=utc(), exit_code=proc.returncode, log=log, error=error)

    def _monitor_service(self, run_id, proc, port, plan=None):
        started = time.monotonic()
        while proc.poll() is None:
            if self.get(run_id)["status"] == "cancelled":
                self._stop(run_id, proc)
                break
            connection = http.client.HTTPConnection("127.0.0.1", port, timeout=.5)
            status = "starting" if time.monotonic() - started < 30 else "unhealthy"
            try:
                if plan and plan.get("id") == "postgres.test":
                    status = "healthy" if managed_profiles.authenticated_database(plan) else status
                else:
                    connection.request("GET", plan.get("readiness_path", "/") if plan else "/", headers={"Host": f"127.0.0.1:{port}", "Connection": "close"})
                    response = connection.getresponse()
                    status = "healthy" if response.status == 200 else "running"
            except (OSError, http.client.HTTPException):
                pass
            finally:
                connection.close()
            with self.lock:
                if self.get(run_id)["status"] != "cancelled":
                    try:
                        self._update(run_id, service_status=status, readiness_at=utc())
                    except sqlite3.OperationalError:
                        pass  # A contended tasks database can delay a readiness observation.
            time.sleep(.5)
        proc.wait(timeout=5)

    def services(self):
        return [item for item in self.list_runs() if item.get("kind") == "service"]

    def service_start(self, project_root, recipe_id="web.dev"):
        root = self._root(project_root)
        if not any(item["id"] == recipe_id and item["kind"] == "service" for item in self.recipes(root)):
            raise ValueError("Reviewed service recipe unavailable.")
        return self.start(root, recipe_id)

    def service_stop(self, run_id):
        existing = self.get(run_id)
        if existing.get("kind") != "service":
            raise ValueError("Run is not a managed service.")
        if existing["status"] not in ("queued", "running"):
            return existing
        return self.cancel(run_id)

    def service_restart(self, run_id):
        old = self.get(run_id)
        self.service_stop(run_id)
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            with self.lock:
                active = run_id in self.processes
            if not active:
                return self.service_start(Path(old["project_root"]), old["recipe_id"])
            time.sleep(.05)
        raise ValueError("Owned service has not finished stopping; restart was refused.")

    def _stop(self, run_id, proc):
        if self.processes.get(run_id) is not proc:
            return
        try:
            proc.kill()
        except OSError:
            # The owned handle may finish between poll and kill; never retry by PID.
            pass

    def list_runs(self):
        with self.lock, self._db() as db:
            return [dict(row) for row in db.execute("SELECT * FROM runs ORDER BY created_at DESC LIMIT 200")]

    def get(self, run_id):
        with self.lock, self._db() as db:
            row = db.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
            if row is None:
                raise KeyError(run_id)
            return dict(row)

    def cancel(self, run_id):
        with self.lock:
            run = self.get(run_id)
            if run["status"] in ("queued", "running"):
                self._update(run_id, status="cancelled", finished_at=utc())
                proc = self.processes.get(run_id)
                if run.get("kind") == "service":
                    self._update(run_id, service_status="stopping" if proc else "stopped")
                if proc is not None:
                    self._stop(run_id, proc)
            return self.get(run_id)

    def close(self):
        with self.lock:
            self.stopping = True
            with self._db() as db:
                active = [row[0] for row in db.execute("SELECT id FROM runs WHERE status IN ('queued','running')")]
        for run_id in active:
            self.cancel(run_id)
        for thread in self.threads:
            thread.join(timeout=8)
