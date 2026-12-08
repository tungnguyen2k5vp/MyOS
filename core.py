"""Local registry: bounded discovery, explicit roots, independent application ownership."""
from contextlib import closing, contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import shutil
import time
from urllib.parse import urlsplit, urlunsplit
import uuid
import unicodedata
from runner import child_environment, git_filter_guard, redact

SKIP = {"node_modules", "vendor", "dist", "build", "target", "bin", "obj", "coverage", "__pycache__", "venv", "data", "datasets", "logs", "output", "outputs", "third_party", "benchmarks", "original-folders"}
MANIFESTS = {"package.json": "JavaScript", "pyproject.toml": "Python", "requirements.txt": "Python", "go.mod": "Go", "pom.xml": "Java", "Cargo.toml": "Rust"}
# These are audited integration classifications, never a fabricated project list.
GROUPS = {"AI Knowledge Assistant": "Tài liệu", "EnglishFlow": "Học tập", "HocTiengTrungApp": "Học tập", "LuyenThiHSK": "Học tập", "HSK4-MandarinZone-Data": "Học tập", "4Chinese-Archive": "Học tập", "DeepTutor-HSK-Reference": "Tham khảo", "Rea-HSK-Reference": "Tham khảo", "VietCareer AI": "Nghề nghiệp", "Interview Practice": "Nghề nghiệp", "Resume-Matcher": "Nghề nghiệp"}
GIT_EXECUTABLE = shutil.which("git")


def now():
    return datetime.now(timezone.utc).isoformat()


def confine(value, roots):
    if not isinstance(value, (str, Path)) or len(str(value)) > 2048 or "\x00" in str(value):
        raise ValueError("Đường dẫn không hợp lệ.")
    raw = Path(value).absolute()
    for part in [raw, *raw.parents]:
        if part.is_symlink() or part.is_junction():
            raise ValueError("Không theo symlink/junction. Chọn thư mục thật trong workspace.")
    resolved = raw.resolve(strict=True)
    if not any(resolved.is_relative_to(Path(root).resolve(strict=True)) for root in roots):
        raise ValueError("Đường dẫn nằm ngoài workspace được cấp.")
    return resolved


def clean_remote(value):
    if not value:
        return ""
    value = re.sub(r"(https?://)[^/@\s]+@", r"\1", value)
    value = value.split("?")[0].split("#")[0]
    if value.startswith("git@github.com:"):
        value = "https://github.com/" + value.split(":", 1)[1]
    return value.removesuffix(".git") if value.startswith("https://github.com/") else ""


def git_output(root, *args):
    if not GIT_EXECUTABLE or Path(GIT_EXECUTABLE).resolve().is_relative_to(root.parent):
        return None
    marker = root / ".git"
    if marker.is_symlink() or marker.is_junction():
        return None
    if marker.is_file():
        try:
            target = marker.read_text(encoding="utf-8").strip()
            if not target.startswith("gitdir: "):
                return None
            confine(root / target[8:], [root.parent])
        except (OSError, ValueError):
            return None
    command = [GIT_EXECUTABLE, "-c", f"safe.directory={root.as_posix()}", "-c", "core.fsmonitor=false", "-C", str(root), *args]
    try:
        if args and args[0] in {"status", "diff"}:
            git_filter_guard(root, GIT_EXECUTABLE)
        env = child_environment()
        result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace", timeout=10, env=env, creationflags=0x08000000 if os.name == "nt" else 0)
        return result.stdout.rstrip()[:24000] if result.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return None


def git_state(root):
    if not (root / ".git").exists():
        return {"available": False, "observed_at": now()}
    status = git_output(root, "status", "--porcelain=v1", "--untracked-files=normal")
    changes = status.splitlines() if status else []
    ahead_behind = git_output(root, "rev-list", "--left-right", "--count", "HEAD...@{upstream}")
    ahead, behind = (map(int, ahead_behind.split()) if ahead_behind and re.fullmatch(r"\d+\s+\d+", ahead_behind) else (None, None))
    latest = git_output(root, "log", "-1", "--format=%h%x09%aI%x09%s")
    return {"available": status is not None, "branch": git_output(root, "branch", "--show-current"), "commit": git_output(root, "rev-parse", "HEAD"), "dirty": bool(status) if status is not None else None, "changes": changes[:100], "staged": sum(line[:1] not in {" ", "?"} for line in changes) if status is not None else None, "unstaged": sum(len(line) > 1 and line[1] not in {" ", "?"} for line in changes) if status is not None else None, "untracked": sum(line.startswith("??") for line in changes) if status is not None else None, "ahead": ahead, "behind": behind, "latest_commit": redact(latest) if latest else None, "truncated": bool(status and (len(changes) > 100 or len(status) >= 24000)), "observed_at": now()}


def inspect_project(path, workspace):
    stack, manifests, instructions, recipes = set(), [], [], []
    pending = [(path, 0)]
    visited = 0
    while pending and visited < 300:
        current, depth = pending.pop(0)
        visited += 1
        try:
            entries = list(os.scandir(current))
        except OSError:
            continue
        for entry in entries:
            candidate = Path(entry.path)
            if entry.is_symlink() or entry.is_junction():
                continue
            if entry.is_file(follow_symlinks=False):
                if entry.name == "AGENTS.md":
                    instructions.append(str(candidate.relative_to(path)))
                kind = MANIFESTS.get(entry.name)
                if candidate.suffix in {".csproj", ".sln"}:
                    kind = ".NET"
                if current == path and candidate.suffix in {".py", ".cpp", ".c"}:
                    stack.add({".py": "Python", ".cpp": "C++", ".c": "C"}[candidate.suffix])
                if kind:
                    stack.add(kind)
                    manifests.append(str(candidate.relative_to(path)))
                if entry.name == "package.json" and entry.stat(follow_symlinks=False).st_size <= 1024 * 1024:
                    try:
                        package = json.loads(candidate.read_text(encoding="utf-8-sig"))
                        dependencies = package.get("dependencies", {})
                        stack.update(label for key, label in [("react", "React"), ("next", "Next.js"), ("@angular/core", "Angular"), ("expo", "Expo")] if key in dependencies)
                        recipes.extend({"directory": str(current.relative_to(path)), "name": key, "review": "not_reviewed"} for key in package.get("scripts", {}))
                    except (ValueError, OSError):
                        pass
            elif depth < 2 and entry.is_dir(follow_symlinks=False) and not entry.name.startswith((".", "_")) and entry.name not in SKIP:
                pending.append((candidate, depth + 1))
    has_git = (path / ".git").exists()
    if not manifests and not has_git and not (path / "README.md").is_file():
        return None
    if not stack:
        stack.add("Dữ liệu / tài liệu")
    identity = str(path.resolve()).casefold() if os.name == "nt" else str(path.resolve())
    return {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, identity)), "name": path.name, "root": str(path), "git_root": str(path) if has_git else None, "remote": clean_remote(git_output(path, "remote", "get-url", "origin")) if has_git else "", "stack": sorted(stack), "manifests": manifests, "instructions": instructions, "scripts": recipes, "group": GROUPS.get(path.name, "Dự án khác"), "git": git_state(path), "observed_at": now(), "root_status": "present", "app_url": "", "health": {"status": "not_configured", "observed_at": None}, "capabilities": ["registry", "git_read" if has_git else "metadata_read"]}


def discover(workspace):
    root = confine(workspace, [workspace])
    if not root.is_dir():
        raise ValueError("Workspace phải là thư mục.")
    candidates = []
    for entry in sorted(os.scandir(root), key=lambda item: item.name.casefold()):
        if not entry.is_dir(follow_symlinks=False) or entry.is_symlink() or entry.is_junction() or entry.name.startswith((".", "_")) or entry.name in SKIP:
            continue
        path = confine(entry.path, [root])
        metadata = inspect_project(path, root)
        if metadata:
            candidates.append(metadata)
        # A worktree/nested checkout is distinct. Never walk .git or dependency data.
        pending = [(path, 0)]
        for current, depth in pending:
            if len(pending) > 300:
                break
            try:
                children = list(os.scandir(current))
            except OSError:
                continue
            for child in children:
                if not child.is_dir(follow_symlinks=False) or child.is_symlink() or child.is_junction() or child.name.startswith((".", "_")) or child.name in SKIP:
                    continue
                nested = Path(child.path)
                if (nested / ".git").exists():
                    item = inspect_project(nested, root)
                    if item:
                        candidates.append(item)
                elif depth < 1:
                    pending.append((nested, depth + 1))
    return candidates


def app_url(value):
    if not isinstance(value, str) or len(value) > 2048:
        raise ValueError("URL không hợp lệ.")
    if not value:
        return ""
    parsed = urlsplit(value)
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or parsed.username or parsed.password or parsed.fragment or any(char in value for char in "\r\n\\"):
        raise ValueError("URL ứng dụng phải là http://127.0.0.1:PORT, không chứa tài khoản.")
    if parsed.port is None or parsed.port < 1024 or parsed.port > 65535:
        raise ValueError("Port ứng dụng phải nằm trong 1024–65535.")
    return urlunsplit(parsed)


def validate_productivity(body, previous=None, project_lookup=None):
    """Validate/normalize one record without writes; project_lookup may perform a read-only lookup."""
    if not isinstance(body, dict):
        raise ValueError("Productivity input must be an object.")
    kind = body.get("kind", previous["kind"] if previous else None)
    if kind not in {"note", "project_note", "todo", "bookmark", "prompt", "snippet"}:
        raise ValueError("Chọn loại nội dung được hỗ trợ.")
    title, content = body.get("title", ""), body.get("content", "")
    if not isinstance(title, str) or not title.strip() or len(title) > 160 or not isinstance(content, str) or len(content) > 16000:
        raise ValueError("Tiêu đề cần 1–160 ký tự; nội dung tối đa 16000 ký tự.")
    if redact(title + "\n" + content) != title + "\n" + content:
        raise ValueError("Phát hiện dạng credential. Không lưu key, mật khẩu hoặc token vào thư viện.")
    tags = body.get("tags", [])
    if not isinstance(tags, list) or len(tags) > 12 or any(not isinstance(tag, str) or len(tag) > 32 for tag in tags):
        raise ValueError("Tối đa 12 tag, mỗi tag 32 ký tự.")
    project_id = body.get("project_id") or None
    if project_id and (not isinstance(project_id, str) or len(project_id) > 100):
        raise ValueError("Invalid productivity project reference.")
    if project_id:
        if project_lookup is not None:
            project_lookup(project_id)
    url = body.get("url", "")
    if not isinstance(url, str) or len(url) > 2048:
        raise ValueError("URL không hợp lệ.")
    if url:
        parsed = urlsplit(url)
        parsed.port  # Validate malformed/out-of-range ports at the input boundary.
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password or any(c == "\\" or unicodedata.category(c) in {"Cc", "Cf"} for c in url):
            raise ValueError("Bookmark chỉ nhận URL http/https không chứa credential.")
    for key in ["favorite", "done"]:
        if type(body.get(key, False)) is not bool:
            raise ValueError("favorite/done phải là boolean.")
    extra = {}
    todo_fields = ("priority", "due_date", "status")
    if kind != "todo" and any(key in body for key in todo_fields):
        raise ValueError("Priority/status chỉ dùng cho công việc.")
    if kind == "todo" and any(key in body or previous and key in previous for key in todo_fields):
        prior = previous or {}
        priority, due = body.get("priority", prior.get("priority", "normal")), body.get("due_date", prior.get("due_date")) or None
        default_status = "done" if body.get("done") else "todo" if prior.get("status") == "done" else prior.get("status", "todo")
        status = body.get("status", default_status)
        if kind != "todo" or priority not in {"low", "normal", "high", "urgent"} or status not in {"todo", "in_progress", "done"}:
            raise ValueError("Priority/status chỉ dùng cho công việc với giá trị được hỗ trợ.")
        if due is not None:
            if not isinstance(due, str) or len(due) != 10:
                raise ValueError("Hạn công việc cần ngày YYYY-MM-DD.")
            datetime.strptime(due, "%Y-%m-%d")
        if body.get("done", False) != (status == "done"):
            raise ValueError("Trạng thái hoàn thành không khớp status của công việc.")
        extra = {"priority": priority, "due_date": due, "status": status}
    return {"kind": kind, "title": title.strip(), "content": content, "url": url, "project_id": project_id, **extra,
        "tags": list(dict.fromkeys(tags)), "favorite": body.get("favorite", False), "done": body.get("done", False)}


BACKUP_DATABASES = ("core.sqlite3", "tasks.sqlite3", "education.sqlite3")
RESTORE_MARKER = "restore-started"
BACKUP_SCHEMA_VERSION = 2
BACKUP_APP_VERSION = "TungOS-local-2026.12.08"


def database_summary(db):
    tables = [row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
    if any(not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", table) for table in tables):
        raise ValueError("Backup contains an unsupported table name.")
    records = {table: db.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0] for table in sorted(tables)}
    checks = {"foreign_keys": len(db.execute("PRAGMA foreign_key_check").fetchall())}
    if {"productivity", "projects"} <= set(tables):
        checks["productivity_projects"] = db.execute("SELECT COUNT(*) FROM productivity c LEFT JOIN projects p ON p.id=json_extract(c.metadata,'$.project_id') WHERE coalesce(json_extract(c.metadata,'$.project_id'),'')<>'' AND p.id IS NULL").fetchone()[0]
    links = [("edu_versions", "source_id", "edu_sources", "id"), ("edu_items", "source_id", "edu_sources", "id"),
        ("edu_items", "version_id", "edu_versions", "id"), ("edu_batches", "version_id", "edu_versions", "id"),
        ("edu_reviews", "item_id", "edu_items", "id"), ("edu_receipts", "export_id", "edu_exports", "id"),
        ("edu_item_links", "old_id", "edu_items", "id"), ("edu_item_links", "new_id", "edu_items", "id")]
    for child, column, parent, parent_column in links:
        if {child, parent} <= set(tables):
            checks[child + "." + column] = db.execute(f'SELECT COUNT(*) FROM "{child}" c LEFT JOIN "{parent}" p ON c."{column}"=p."{parent_column}" WHERE p."{parent_column}" IS NULL').fetchone()[0]
    if "edu_exports" in tables:
        invalid = 0
        for payload, expected in db.execute("SELECT payload,hash FROM edu_exports"):
            value = json.loads(payload)
            canonical = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
            invalid += hashlib.sha256(canonical).hexdigest() != expected
        checks["education_export_hashes"] = invalid
    return {"records": records, "referenceChecks": checks}


class Registry:
    def __init__(self, data_root, workspace):
        self.data_root = Path(data_root).resolve()
        self.data_root.mkdir(parents=True, exist_ok=True)
        self.workspace = confine(workspace, [workspace])
        self.database = self.data_root / "core.sqlite3"
        with self.db() as db:
            db.executescript("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL); CREATE TABLE IF NOT EXISTS projects(id TEXT PRIMARY KEY,root TEXT UNIQUE NOT NULL,metadata TEXT NOT NULL); CREATE TABLE IF NOT EXISTS radar(id TEXT PRIMARY KEY,metadata TEXT NOT NULL); CREATE TABLE IF NOT EXISTS schedules(id TEXT PRIMARY KEY,metadata TEXT NOT NULL); CREATE TABLE IF NOT EXISTS notifications(id TEXT PRIMARY KEY,metadata TEXT NOT NULL);")
            db.executescript("CREATE TABLE IF NOT EXISTS productivity(id TEXT PRIMARY KEY,metadata TEXT NOT NULL); CREATE TABLE IF NOT EXISTS productivity_versions(id TEXT NOT NULL,version INTEGER NOT NULL,metadata TEXT NOT NULL,PRIMARY KEY(id,version));")
            initial = {"workspace_roots": [str(self.workspace)], "data_root": str(self.data_root), "timezone": "Asia/Ho_Chi_Minh"}
            for key, value in initial.items():
                db.execute("INSERT OR IGNORE INTO settings VALUES(?,?)", (key, json.dumps(value)))
            for key, value in {"theme": "light", "notification_settings": {"enabled": True}, "scheduler_settings": {"enabled": True}}.items():
                db.execute("INSERT OR IGNORE INTO settings VALUES(?,?)", (key, json.dumps(value)))
        if self.settings()["workspace_roots"] != [str(self.workspace)]:
            raise ValueError("Data root này thuộc workspace khác. Chọn data root riêng để không trộn dữ liệu.")

    @contextmanager
    def db(self):
        connection = sqlite3.connect(self.database, timeout=15)
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def settings(self):
        with self.db() as db:
            return {key: json.loads(value) for key, value in db.execute("SELECT key,value FROM settings")}

    def save_settings(self, body):
        zone = body.get("timezone", self.settings()["timezone"])
        if zone not in {"Asia/Ho_Chi_Minh", "Asia/Bangkok", "UTC"}:
            raise ValueError("Múi giờ chưa được hỗ trợ.")
        # ponytail: root grants are startup-only; add an OS-confirmed grant flow before expanding roots from a browser.
        with self.db() as db:
            db.execute("UPDATE settings SET value=? WHERE key='timezone'", (json.dumps(zone),))
            if "theme" in body:
                if body["theme"] not in {"light", "dark", "system"}:
                    raise ValueError("Giao diện phải là light, dark hoặc system.")
                db.execute("UPDATE settings SET value=? WHERE key='theme'", (json.dumps(body["theme"]),))
            for name in ["notification_settings", "scheduler_settings"]:
                if name in body:
                    if not isinstance(body[name], dict) or type(body[name].get("enabled")) is not bool or set(body[name]) != {"enabled"}:
                        raise ValueError("Cài đặt bật/tắt không hợp lệ.")
                    db.execute("UPDATE settings SET value=? WHERE key=?", (json.dumps(body[name]), name))
        return self.settings()

    def projects(self):
        with self.db() as db:
            return [json.loads(row[0]) for row in db.execute("SELECT metadata FROM projects ORDER BY root COLLATE NOCASE")]

    def project(self, identity):
        with self.db() as db:
            row = db.execute("SELECT metadata FROM projects WHERE id=?", (identity,)).fetchone()
        if row is None:
            raise KeyError("Không tìm thấy dự án.")
        return json.loads(row[0])

    def save_project(self, project):
        with self.db() as db:
            db.execute("INSERT INTO projects VALUES(?,?,?) ON CONFLICT(id) DO UPDATE SET root=excluded.root,metadata=excluded.metadata", (project["id"], project["root"], json.dumps(project, ensure_ascii=False)))

    def register(self, candidates):
        old = {item["id"]: item for item in self.projects()}
        for item in candidates:
            confine(item["root"], [self.workspace])
            if item["id"] in old:
                item.update({key: old[item["id"]][key] for key in ["app_url", "health", "description", "health_path", "startup_profile"] if key in old[item["id"]]})
            self.save_project(item)
        for previous in old.values():
            if not Path(previous["root"]).is_dir():
                previous.update(root_status="missing", observed_at=now())
                self.save_project(previous)
        return self.projects()

    def configure_project(self, identity, body):
        project = self.project(identity)
        project["app_url"] = app_url(body.get("app_url", project.get("app_url", "")))
        description = body.get("description", project.get("description", ""))
        health_path = body.get("health_path", project.get("health_path", "/"))
        if not isinstance(description, str) or len(description) > 1000:
            raise ValueError("Mô tả tối đa 1000 ký tự.")
        if not isinstance(health_path, str) or not re.fullmatch(r"/[A-Za-z0-9/_?=&.%-]{0,250}", health_path) or health_path.startswith("//"):
            raise ValueError("Health endpoint phải là đường dẫn tương đối cùng ứng dụng.")
        project.update(description=description, health_path=health_path)
        project["health"] = {"status": "not_checked" if project["app_url"] else "not_configured", "observed_at": None}
        self.save_project(project)
        return project

    def refresh_git(self, identity):
        project = self.project(identity)
        root = confine(project["root"], [self.workspace])
        project["git"] = git_state(root)
        self.save_project(project)
        return project

    def context(self, identity):
        item = self.project(identity)
        # Export only selected registry metadata; never enumerate or read arbitrary source/.env/CV.
        return "\n".join([f"# {item['name']}", f"Root: {item['root']}", f"Stack: {', '.join(item['stack'])}", f"Manifests: {', '.join(item['manifests'])}", f"Instructions to read: {', '.join(item['instructions']) or 'workspace instructions'}", "Preserve local changes and user data. Read applicable instructions before editing."])

    def git_diff(self, identity, body):
        project = self.project(identity)
        root = confine(project["root"], [self.workspace])
        filename = body.get("path")
        if not isinstance(filename, str) or not filename or len(filename) > 1024 or any(c in filename for c in "\x00\r\n"):
            raise ValueError("Chọn đường dẫn tương đối trong dự án.")
        relative = Path(filename)
        if relative.is_absolute() or relative.drive or ".." in relative.parts or ".git" in relative.parts:
            raise ValueError("Đường dẫn diff không hợp lệ.")
        for part in [root / relative, *(root / relative).parents]:
            if part.is_symlink() or part.is_junction():
                raise ValueError("Không đọc diff qua symlink/junction.")
            if part == root:
                break
        if any(part.lower().startswith(".env") and part.lower() != ".env.example" or part.lower() in {"credentials.json", "pairing-secret.txt"} for part in relative.parts):
            raise ValueError("Không xem file secret trong diff preview.")
        if type(body.get("staged", False)) is not bool:
            raise ValueError("staged phải là boolean.")
        args = ["diff", "--no-ext-diff", "--no-textconv", "--unified=3"]
        if body.get("staged"):
            args.append("--cached")
        text = git_output(root, *args, "--", filename)
        if text is None:
            raise ValueError("Không đọc được diff. Kiểm tra Git và filter được áp dụng; không chạy lệnh ngoài.")
        return {"path": filename, "text": redact(text), "staged": body.get("staged", False), "truncated": len(text) >= 24000, "observed_at": now()}

    def productivity(self, kind=None, query="", project_id=None):
        if kind is not None and kind not in {"note", "project_note", "todo", "bookmark", "prompt", "snippet"}:
            raise ValueError("Loại nội dung không hợp lệ.")
        if not isinstance(query, str) or len(query) > 200:
            raise ValueError("Từ khóa tối đa 200 ký tự.")
        with self.db() as db:
            items = [json.loads(row[0]) for row in db.execute("SELECT metadata FROM productivity ORDER BY rowid DESC LIMIT 500")]
        needle = query.casefold()
        return [item for item in items if (kind is None or item["kind"] == kind) and (not project_id or item.get("project_id") == project_id) and (not needle or needle in (item["title"] + " " + item["content"] + " " + " ".join(item["tags"])).casefold())]

    def productivity_save(self, body, identity=None):
        previous = None
        if identity:
            with self.db() as db:
                row = db.execute("SELECT metadata FROM productivity WHERE id=?", (identity,)).fetchone()
            if not row:
                raise KeyError("Không tìm thấy nội dung.")
            previous = json.loads(row[0])
            if type(body.get("expected_version")) is not int or body["expected_version"] != previous["version"]:
                raise ValueError("Nội dung đã thay đổi. Tải lại và so sánh trước khi lưu.")
        fields = validate_productivity(body, previous, self.project)
        item = {"id": identity or str(uuid.uuid4()), **fields, "version": previous["version"] + 1 if previous else 1, "created_at": previous["created_at"] if previous else now(), "updated_at": now()}
        raw = json.dumps(item, ensure_ascii=False)
        with self.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if previous:
                row = db.execute("SELECT metadata FROM productivity WHERE id=?", (identity,)).fetchone()
                if not row or json.loads(row[0])["version"] != previous["version"]:
                    raise ValueError("Có chỉnh sửa đồng thời. Bản cũ được giữ nguyên; tải lại để so sánh.")
            db.execute("INSERT INTO productivity VALUES(?,?) ON CONFLICT(id) DO UPDATE SET metadata=excluded.metadata", (item["id"], raw))
            db.execute("INSERT INTO productivity_versions VALUES(?,?,?)", (item["id"], item["version"], raw))
        return item

    def productivity_versions(self, identity):
        with self.db() as db:
            return [json.loads(row[0]) for row in db.execute("SELECT metadata FROM productivity_versions WHERE id=? ORDER BY version DESC LIMIT 100", (identity,))]

    def render_prompt(self, identity, values):
        versions = self.productivity_versions(identity)
        if not versions or versions[0]["kind"] != "prompt":
            raise ValueError("Chọn prompt đã lưu.")
        content = versions[0]["content"]
        names = sorted(set(re.findall(r"\{\{([A-Za-z_][A-Za-z0-9_]{0,31})\}\}", content)))
        if len(names) > 20 or not isinstance(values, dict) or set(values) != set(names) or any(not isinstance(v, str) or len(v) > 2000 for v in values.values()):
            raise ValueError("Nhập đúng các biến của prompt; tối đa 20 biến / 2000 ký tự mỗi biến.")
        result = re.sub(r"\{\{([A-Za-z_][A-Za-z0-9_]{0,31})\}\}", lambda match: values[match[1]], content)
        if len(result) > 32000:
            raise ValueError("Prompt sau thay biến vượt 32000 ký tự.")
        return {"text": result, "variables": names, "stored": False, "version": versions[0]["version"]}

    def backup_history(self):
        directory = self.data_root / "backups"
        if not directory.exists():
            return []
        confine(directory, [self.data_root])
        results = []
        for entry in sorted(directory.iterdir(), key=lambda p: p.name, reverse=True)[:100]:
            if entry.is_symlink() or entry.is_junction() or not entry.is_dir():
                continue
            manifest = entry / "manifest.json"
            if manifest.is_file() and not manifest.is_symlink() and manifest.stat().st_size < 131072:
                try:
                    item = json.loads(manifest.read_text(encoding="utf-8"))
                    if not isinstance(item, dict) or not isinstance(item.get("integrity"), dict) or not isinstance(item.get("created_at"), str):
                        continue
                    files = [p for p in entry.iterdir() if p.is_file() and not p.is_symlink()]
                    exports = entry / "education-exports"
                    if exports.is_dir() and not exports.is_symlink() and not exports.is_junction():
                        files += [p for p in exports.iterdir() if p.is_file() and not p.is_symlink()]
                    item.update(bytes=sum(p.stat().st_size for p in files), file_count=len(files))
                    results.append(item)
                except (OSError, ValueError):
                    continue
        return sorted(results, key=lambda item: item["created_at"], reverse=True)

    def list_objects(self, table):
        if table not in {"radar", "schedules", "notifications"}:
            raise ValueError("Unknown collection")
        with self.db() as db:
            return [json.loads(row[0]) for row in db.execute(f"SELECT metadata FROM {table} ORDER BY rowid DESC LIMIT 200")]

    def save_object(self, table, item):
        if table not in {"radar", "schedules", "notifications"}:
            raise ValueError("Unknown collection")
        with self.db() as db:
            db.execute(f"INSERT INTO {table} VALUES(?,?) ON CONFLICT(id) DO UPDATE SET metadata=excluded.metadata", (item["id"], json.dumps(item, ensure_ascii=False)))
        return item

    def backup(self, include_exports=False):
        if type(include_exports) is not bool:
            raise ValueError("include_exports must be a boolean.")
        sources = []
        for name in BACKUP_DATABASES:
            source = self.data_root / name
            if source.is_file():
                sources.append((name, confine(source, [self.data_root])))
        reservations = []
        directory = None
        acquired_at = None
        try:
            # Reserve every writer in fixed order; backup uses separate read-only connections.
            # A future operation spanning databases must reserve ALL in this same order before writes.
            for name, source in sources:
                lock = sqlite3.connect(source.as_uri() + "?mode=rw", uri=True, timeout=1)
                reservations.append(lock)
                try:
                    lock.execute("BEGIN IMMEDIATE")
                except sqlite3.OperationalError as error:
                    raise ValueError("Backup could not reserve " + name + " within 1 second; active writers were resumed. Retry when the write finishes.") from error
            acquired_at = now()
            deadline = time.monotonic() + 20

            def progress(_status, _remaining, _total):
                if time.monotonic() > deadline:
                    raise ValueError("Backup exceeded the 20-second write reservation; writers were resumed. No completed backup was published.")

            parent = self.data_root / "backups"
            parent.mkdir(exist_ok=True)
            parent = confine(parent, [self.data_root])
            directory = parent / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:8])
            directory.mkdir()
            databases, integrity, export_rows = {}, {}, []
            for name, source in sources:
                target_path = directory / name
                with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True, timeout=1)) as origin, closing(sqlite3.connect(target_path)) as target:
                    target.set_progress_handler(lambda: int(time.monotonic() > deadline), 1000)
                    origin.backup(target, pages=128, progress=progress, sleep=.01)
                    integrity[name] = target.execute("PRAGMA integrity_check").fetchone()[0]
                    summary = database_summary(target)
                    if integrity[name] != "ok" or any(summary["referenceChecks"].values()):
                        raise ValueError("Backup integrity/reference validation failed for " + name + "; retained incomplete artifacts were not published.")
                    if name == "education.sqlite3" and include_exports:
                        export_rows = target.execute("SELECT id,hash FROM edu_exports ORDER BY created_at,id LIMIT 101").fetchall()
                with target_path.open("rb") as stream:
                    checksum = hashlib.file_digest(stream, "sha256").hexdigest()
                databases[name] = {"sha256": checksum, "bytes": target_path.stat().st_size, **summary}
            exports = {"included": include_exports, "files": [], "missingIds": []}
            if include_exports:
                if len(export_rows) > 100:
                    raise ValueError("Optional exports exceed 100 artifacts; choose a smaller archive scope before backup.")
                export_root = self.data_root / "education-exports"
                if export_root.exists():
                    confine(export_root, [self.data_root])
                total = 0
                for identity, content_hash in export_rows:
                    progress(0, 0, 0)
                    if not re.fullmatch(r"[a-f0-9]{64}", identity):
                        raise ValueError("Invalid education export identifier.")
                    source = export_root / (identity + ".json")
                    if not source.exists():
                        exports["missingIds"].append(identity)
                        continue
                    source = confine(source, [self.data_root])
                    if source.stat().st_size > 16 * 1024 * 1024:
                        raise ValueError("Education export exceeds 16 MB.")
                    raw = source.read_bytes()
                    total += len(raw)
                    if total > 64 * 1024 * 1024:
                        raise ValueError("Optional education exports exceed 64 MB.")
                    parsed = json.loads(raw)
                    canonical = json.dumps(parsed, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
                    if hashlib.sha256(canonical).hexdigest() != content_hash:
                        raise ValueError("Education export file differs from its immutable database snapshot.")
                    destination = directory / "education-exports"
                    destination.mkdir(exist_ok=True)
                    with (destination / source.name).open("xb") as stream:
                        stream.write(raw)
                    exports["files"].append({"id": identity, "name": source.name, "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw), "contentHash": content_hash})
            report = {"schemaVersion": BACKUP_SCHEMA_VERSION, "appVersion": BACKUP_APP_VERSION, "created_at": now(), "path": str(directory),
                "coordinated": {"mode": "sqlite-reserved-writers", "databaseOrder": [name for name, _ in sources], "reserved_at": acquired_at, "maxReservationSeconds": 20},
                "integrity": integrity, "databases": databases, "exports": exports,
                "scope": "TungOS SQLite metadata, tasks, productivity and education staging; optional recorded education exports. Excludes credential files, pairing/session secrets, separate runtime/log files and app-owned databases/uploads/CV. Bounded redacted task logs stored inside tasks.sqlite3 remain part of task history."}
            progress(0, 0, 0)
            with (directory / "manifest.json").open("x", encoding="utf-8") as stream:
                stream.write(json.dumps(report, ensure_ascii=False, indent=2))
            return report
        except sqlite3.OperationalError as error:
            if acquired_at is not None and time.monotonic() > deadline:
                raise ValueError("Backup exceeded the 20-second write reservation; writers were resumed. No completed backup was published.") from error
            raise ValueError("Backup SQLite copy failed; writers were resumed and incomplete artifacts retained.") from error
        finally:
            for lock in reversed(reservations):
                try:
                    lock.rollback()  # Releases a reservation only; this connection never changes data.
                finally:
                    lock.close()
