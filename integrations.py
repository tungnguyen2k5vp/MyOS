"""Explicit loopback Knowledge grants. Credentials stay DPAPI encrypted, outside backups."""
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import http.client
import json
import os
from pathlib import Path
import re
import threading
import time
from urllib.parse import urlencode, urlsplit
from uuid import uuid4

from core import confine, now

CAPABILITIES = {"knowledge.search", "knowledge.document.metadata.read", "knowledge.document.source.read"}
CAREER_CAPABILITIES = {"career.search", "career.jobs.read", "career.profiles.read", "career.history.read"}


def protect(raw, decrypt=False):
    if os.name != "nt":
        raise ValueError("Credential protection requires Windows DPAPI.")
    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]
    data = ctypes.create_string_buffer(raw)
    source = Blob(len(raw), ctypes.cast(data, ctypes.POINTER(ctypes.c_ubyte)))
    target = Blob()
    crypt = ctypes.WinDLL("crypt32", use_last_error=True)
    operation = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    operation.argtypes = [ctypes.POINTER(Blob), ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(Blob)]
    operation.restype = wintypes.BOOL
    if not operation(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(target)):
        raise ValueError("Không bảo vệ/đọc được credential của tài khoản Windows này.")
    try:
        return ctypes.string_at(target.data, target.size)
    finally:
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.LocalFree.argtypes = [ctypes.c_void_p]
        kernel.LocalFree.restype = ctypes.c_void_p
        kernel.LocalFree(target.data)


class Integrations:
    def __init__(self, registry):
        self.registry = registry
        self.lock = threading.RLock()
        self.request_locks = {}
        self.cooldown = {}
        self.request_context = threading.local()
        with registry.db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS integrations(id TEXT PRIMARY KEY,metadata TEXT NOT NULL)")

    def _save(self, item):
        with self.registry.db() as db:
            db.execute("INSERT INTO integrations VALUES(?,?) ON CONFLICT(id) DO UPDATE SET metadata=excluded.metadata", (item["id"], json.dumps(item, ensure_ascii=False)))
        return item

    def _get(self, identity):
        if not isinstance(identity, str) or not 1 <= len(identity) <= 100 or any(ord(c) < 32 for c in identity):
            raise ValueError("Integration ID không hợp lệ.")
        with self.registry.db() as db:
            row = db.execute("SELECT metadata FROM integrations WHERE id=?", (identity,)).fetchone()
        if not row:
            raise KeyError("Không tìm thấy kết nối.")
        return json.loads(row[0])

    @staticmethod
    def _base(value):
        if not isinstance(value, str) or not re.fullmatch(r"http://127\.0\.0\.1:[0-9]{2,5}/?", value):
            raise ValueError("Chỉ kết nối URL http://127.0.0.1:port của ứng dụng đã đăng ký.")
        if not 1024 <= urlsplit(value).port <= 65535:
            raise ValueError("Port phải trong 1024–65535.")
        return value.rstrip("/")

    def _credential_path(self, item):
        return self.registry.data_root / "credentials" / (item["id"] + ".bin")

    def _public(self, item):
        result = dict(item)
        path = self._credential_path(item)
        if not path.is_file() and item["state"] not in {"REVOKED", "DISCONNECTED"}:
            result.update(state="AUTH_REQUIRED", last_error="Credential không nằm trong backup; kết nối lại trên máy này.")
        elif item.get("expires_at") and datetime.fromisoformat(item["expires_at"].replace("Z", "+00:00")) <= datetime.now(timezone.utc) and item["state"] not in {"REVOKED", "DISCONNECTED"}:
            result.update(state="EXPIRED", last_error="Quyền đã hết hạn; cấp quyền mới trong ứng dụng nguồn.")
        return result

    def list(self):
        with self.registry.db() as db:
            items = [json.loads(row[0]) for row in db.execute("SELECT metadata FROM integrations ORDER BY rowid DESC LIMIT 100")]
        return [self._public(item) for item in items]

    def preflight(self, body):
        if set(body) != {"project_id", "base_url"}:
            raise ValueError("Cần ứng dụng đã đăng ký và base URL loopback.")
        project = self.registry.project(body["project_id"])
        application = {"AI Knowledge Assistant": "knowledge", "VietCareer AI": "career"}.get(Path(project["root"]).name)
        if not application:
            raise ValueError("Ứng dụng chưa có adapter grant.")
        base = self._base(body["base_url"])
        state, value, error = self._http(base, "", "readiness")
        database = (value or {}).get("database")
        valid = (state == "CONNECTED" and value.get("application") == application
            and type(value.get("grantProtocolVersion")) is int and value["grantProtocolVersion"] == 1
            and isinstance(database, dict) and type(database.get("ready")) is bool)
        offline = valid and not database["ready"]
        return {"state": "OFFLINE" if offline else "READY" if valid else "UNAVAILABLE" if state == "UNAVAILABLE" else "UPGRADE_REQUIRED", "application": application,
            "base_url": base, "contract": value if valid else None, "required_protocol": 1, "checked_at": now(),
            "error": "Cơ sở dữ liệu ứng dụng nguồn chưa sẵn sàng." if offline else None if valid else error or "App nguồn chưa công bố protocol grant v1 và trạng thái database hợp lệ. Xem hướng dẫn backup/upgrade trước khi kết nối.",
            "grant_url": base + ("/integrations/tungos" if application == "career" else "/#integrations"), "documentation": "/docs/setup"}

    def _http(self, base, token, path, binary=False):
        deadline = getattr(self.request_context, "deadline", time.monotonic() + 6)
        cancelled = getattr(self.request_context, "cancelled", None)
        def remaining():
            if cancelled is not None and cancelled.is_set():
                raise TimeoutError("Search superseded")
            value = deadline - time.monotonic()
            if value <= 0:
                raise TimeoutError("Adapter deadline")
            return min(2, value)
        connection = None
        try:
            connection = http.client.HTTPConnection("127.0.0.1", urlsplit(self._base(base)).port, timeout=remaining())
            connection.request("GET", "/api/integrations/tungos/" + path, headers={"Authorization": "Bearer " + token, "X-TungOS-Audience": "TungOS", "Accept": "application/json", "Connection": "close"})
            response = connection.getresponse()
            ceiling = 16 * 1024 * 1024 if binary else 2 * 1024 * 1024
            chunks, size = [], 0
            while True:
                timeout = remaining()
                if getattr(connection, "sock", None):
                    connection.sock.settimeout(timeout)
                chunk = response.read1(min(65536, ceiling + 1 - size)) if hasattr(response, "read1") else response.read(ceiling + 1)
                chunks.append(chunk)
                size += len(chunk)
                if not chunk or size > ceiling or not hasattr(response, "read1"):
                    break
            raw = b"".join(chunks)
            if len(raw) > ceiling:
                return "MISCONFIGURED", None, "Phản hồi vượt giới hạn."
            if response.status != 200:
                state = "AUTH_REQUIRED" if response.status == 401 else "GRANT_REQUIRED" if response.status == 403 else "MISCONFIGURED"
                try:
                    problem = json.loads(raw)
                    if isinstance(problem, dict) and isinstance(problem.get("code"), str):
                        state = {"GRANT_REVOKED": "REVOKED", "GRANT_EXPIRED": "EXPIRED", "GRANT_CAPABILITY": "GRANT_REQUIRED", "GRANT_INVALID": "AUTH_REQUIRED"}.get(problem.get("code"), state)
                except (ValueError, UnicodeError):
                    pass
                return state, None, "Ứng dụng nguồn trả HTTP " + str(response.status) + "; không đi theo redirect."
            if binary:
                return "CONNECTED", raw, None
            value = json.loads(raw)
            if not isinstance(value, dict):
                raise ValueError("Invalid response")
            return "CONNECTED", value, None
        except (OSError, http.client.HTTPException):
            return "UNAVAILABLE", None, "Ứng dụng chưa phản hồi. Kiểm tra runtime rồi thử lại."
        except (ValueError, UnicodeError):
            return "MISCONFIGURED", None, "Phản hồi không đúng định dạng đã hỗ trợ."
        finally:
            if connection is not None:
                connection.close()

    def connect(self, body):
        if set(body) != {"project_id", "base_url", "token"}:
            raise ValueError("Cần project_id, base_url và grant token do ứng dụng nguồn cấp.")
        with self.registry.db() as db:
            if db.execute("SELECT COUNT(*) FROM integrations").fetchone()[0] >= 100:
                raise ValueError("Đã đạt giới hạn 100 kết nối lưu trên máy.")
        project = self.registry.project(body["project_id"])
        application = {"AI Knowledge Assistant": "knowledge", "VietCareer AI": "career"}.get(Path(project["root"]).name)
        if not application:
            raise ValueError("Adapter hiện hỗ trợ AI Knowledge Assistant và VietCareer.")
        supported = CAPABILITIES if application == "knowledge" else CAREER_CAPABILITIES
        base, token = self._base(body["base_url"]), body["token"]
        if not isinstance(token, str) or not 32 <= len(token) <= 512 or any(ord(c) < 33 or ord(c) > 126 for c in token):
            raise ValueError("Grant token không hợp lệ.")
        state, value, error = self._http(base, token, "grant")
        if state != "CONNECTED":
            raise ValueError(error)
        grant = value.get("grant", {})
        if (not isinstance(grant, dict) or not all(isinstance(grant.get(key), str) and grant[key] for key in ("id", "ownerId", "expiresAt"))
                or grant.get("audience") != "TungOS" or grant.get("revokedAt") or not isinstance(grant.get("capabilities"), list)
                or not grant["capabilities"] or any(cap not in supported for cap in grant["capabilities"])):
            raise ValueError("Grant không có owner/audience/capability hợp lệ.")
        expiry = datetime.fromisoformat(grant["expiresAt"].replace("Z", "+00:00"))
        if expiry.tzinfo is None or expiry <= datetime.now(timezone.utc):
            raise ValueError("Grant đã hết hạn.")
        item = {"id": str(uuid4()), "project_id": project["id"], "application_type": application, "adapter_version": 1,
            "base_url": base, "auth_method": "owner_service_grant_dpapi", "supported_capabilities": sorted(supported),
            "granted_capabilities": grant["capabilities"], "grant_id": grant["id"], "owner_id": grant["ownerId"],
            "expires_at": grant["expiresAt"], "state": "CONNECTED", "created_at": now(), "last_success_at": now(), "last_error": None}
        directory = self.registry.data_root / "credentials"
        directory.mkdir(exist_ok=True)
        confine(directory, [self.registry.data_root])
        if os.name == "nt":
            from local_security import require_private_path
            require_private_path(self.registry.data_root)
            require_private_path(directory)
        with self.registry.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT COUNT(*) FROM integrations").fetchone()[0] >= 100:
                raise ValueError("Đã đạt giới hạn 100 kết nối lưu trên máy.")
            with self._credential_path(item).open("xb") as stream:
                stream.write(protect(token.encode("ascii")))
            if os.name == "nt":
                require_private_path(self._credential_path(item))
            db.execute("INSERT INTO integrations VALUES(?,?)", (item["id"], json.dumps(item, ensure_ascii=False)))
        return item

    def request(self, identity, capability, path, binary=False):
        self._get(identity)  # Invalid IDs must not allocate unbounded request locks.
        with self.lock:
            guard = self.request_locks.setdefault(identity, threading.RLock())
        if not guard.acquire(timeout=.1):
            return {"state": "BUSY", "data": None, "error": "Nguồn đang xử lý yêu cầu trước; thử lại sau vài giây."}
        try:
            cancelled = getattr(self.request_context, "cancelled", None)
            if cancelled is not None and cancelled.is_set():
                return {"state": "CANCELLED", "data": None, "error": None}
            item = self._public(self._get(identity))
            if item["state"] in {"REVOKED", "DISCONNECTED", "EXPIRED", "AUTH_REQUIRED"}:
                return {"state": item["state"], "data": None, "error": item.get("last_error")}
            if capability and capability not in item["granted_capabilities"]:
                return {"state": "GRANT_REQUIRED", "data": None, "error": "Grant chưa cấp capability cần thiết."}
            if self.cooldown.get(identity, 0) > time.monotonic():
                return {"state": item["state"], "data": None, "error": "Chờ vài giây trước khi thử kết nối lại."}
            try:
                credential = confine(self._credential_path(item), [self.registry.data_root])
                if credential.stat().st_size > 4096:
                    raise ValueError("Invalid credential")
                token = protect(credential.read_bytes(), decrypt=True).decode("ascii")
            except (OSError, ValueError, UnicodeError):
                item.update(state="AUTH_REQUIRED", last_error="Không đọc được credential trên tài khoản Windows này; kết nối lại.")
                self._save(item)
                return {"state": item["state"], "data": None, "error": item["last_error"]}
            state, verification, error = self._http(item["base_url"], token, "grant")
            if cancelled is not None and cancelled.is_set():
                return {"state": "CANCELLED", "data": None, "error": None}
            grant = verification.get("grant", {}) if verification else {}
            if state == "CONNECTED" and (not isinstance(grant, dict) or grant.get("id") != item["grant_id"] or grant.get("ownerId") != item["owner_id"] or grant.get("audience") != "TungOS"):
                state, error = "MISCONFIGURED", "Danh tính grant thay đổi; kết nối lại."
            if state == "CONNECTED":
                try:
                    expiry = datetime.fromisoformat(grant["expiresAt"].replace("Z", "+00:00"))
                    if expiry.tzinfo is None or not isinstance(grant.get("capabilities"), list):
                        raise ValueError("Invalid grant contract")
                    if grant.get("revokedAt"):
                        state, error = "REVOKED", "Grant đã bị thu hồi."
                    elif expiry <= datetime.now(timezone.utc):
                        state, error = "EXPIRED", "Grant đã hết hạn."
                    elif capability and capability not in grant["capabilities"]:
                        state, error = "GRANT_REQUIRED", "Ứng dụng nguồn chưa cấp capability cần thiết."
                except (KeyError, TypeError, ValueError, AttributeError):
                    state, error = "MISCONFIGURED", "Grant nguồn thiếu thời hạn hoặc capability hợp lệ."
            data = verification if path == "grant" else None
            if state == "CONNECTED" and path != "grant":
                state, data, error = self._http(item["base_url"], token, path, binary)
            if cancelled is not None and cancelled.is_set():
                return {"state": "CANCELLED", "data": None, "error": None}
            item.update(state=state, last_error=error, last_request_at=now())
            if state == "CONNECTED":
                item["last_success_at"] = now()
            else:
                self.cooldown[identity] = time.monotonic() + 5
            self._save(item)
            return {"state": state, "data": data if state == "CONNECTED" else None, "error": error}
        finally:
            guard.release()

    def test(self, identity):
        return self.request(identity, None, "grant")

    def disconnect(self, identity):
        self._get(identity)
        with self.lock:
            guard = self.request_locks.setdefault(identity, threading.RLock())
        with guard:
            item = self._get(identity)
            item.update(state="DISCONNECTED", granted_capabilities=[], disconnected_at=now(), last_error=None)
            return self._save(item)  # Retain encrypted credential; disconnected records can never use it.

    def metadata(self, identity):
        item = self._get(identity)
        if item.get("application_type", "knowledge") == "career":
            cap = next((value for value in ("career.jobs.read", "career.profiles.read", "career.history.read") if value in item["granted_capabilities"]), "career.jobs.read")
            result = self.request(identity, cap, "career/metadata")
            value = result["data"]
            if result["state"] == "CONNECTED" and (value.get("ownerId") != item["owner_id"] or any(not isinstance(value.get(key), list) or len(value[key]) > 100 or any(not isinstance(entry, dict) for entry in value[key]) for key in ("jobs", "profiles", "history"))):
                return self._invalid(identity)
            return result
        result = self.request(identity, "knowledge.document.metadata.read", "knowledge/metadata")
        value = result["data"]
        if result["state"] == "CONNECTED" and (value.get("ownerId") != self._get(identity)["owner_id"] or any(not isinstance(value.get(key), list) or len(value[key]) > 100 or any(not isinstance(item, dict) for item in value[key]) for key in ("documents", "collections"))):
            return self._invalid(identity)
        return result

    def _invalid(self, identity):
        with self.lock:
            guard = self.request_locks[identity]
        with guard:
            item = self._get(identity)
            if item["state"] == "CONNECTED":
                item.update(state="MISCONFIGURED", last_error="Phản hồi không đúng contract của adapter.")
                self._save(item)
        return {"state": item["state"], "data": None, "error": item["last_error"]}

    def search(self, identity, query, limit=20, cancelled=None, filters=None):
        if not isinstance(query, str) or not query.strip() or len(query) > 200 or type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError("Từ khóa cần 1–200 ký tự; giới hạn kết quả 1–50.")
        application = self._get(identity).get("application_type", "knowledge")
        filters = filters or {}
        if not isinstance(filters, dict) or set(filters) - {"offset", "collection_id", "document_id", "status"}:
            raise ValueError("Bộ lọc adapter không hợp lệ.")
        if application != "knowledge" and filters:
            raise ValueError("Career chưa công bố contract filter/pagination; chỉ hỗ trợ tìm theo grant.")
        offset = filters.get("offset", 0)
        if type(offset) is not int or not 0 <= offset <= 1000 or filters.get("status", "active") != "active":
            raise ValueError("Offset 0–1000; chỉ tìm phiên bản active.")
        for key in ("collection_id", "document_id"):
            if filters.get(key) and (not isinstance(filters[key], str) or not re.fullmatch(r"[0-9a-fA-F-]{36}", filters[key])):
                raise ValueError("Collection/document ID không hợp lệ.")
        params = {"query": query.strip(), "limit": limit}
        if filters:
            params.update(offset=offset, status="active")
            params.update({target: filters[key] for key, target in (("collection_id", "collectionId"), ("document_id", "documentId")) if filters.get(key)})
        self.request_context.deadline = time.monotonic() + 6
        self.request_context.cancelled = cancelled
        try:
            if filters:
                contract = self.request(identity, application + ".search", "readiness")
                if contract["state"] != "CONNECTED":
                    return contract
                search = (contract.get("data") or {}).get("search")
                if not isinstance(search, dict) or search.get("pagination") is not True or not isinstance(search.get("filters"), list):
                    return {"state": "UPGRADE_REQUIRED", "data": None, "error": "Nguồn chưa công bố filter/pagination; cập nhật app nguồn trước khi dùng."}
                supported = search["filters"]
                if any(key in params and key not in supported for key in ("collectionId", "documentId")):
                    return {"state": "UPGRADE_REQUIRED", "data": None, "error": "Nguồn chưa hỗ trợ bộ lọc được chọn."}
            result = self.request(identity, application + ".search", application + "/search?" + urlencode(params))
            if result["state"] == "CONNECTED" and result.get("data"):
                verification = self.request(identity, application + ".search", "grant")
                if verification["state"] != "CONNECTED" or not verification.get("data"):
                    return {**verification, "data": None}
                if application == "career":
                    capabilities = verification["data"]["grant"]["capabilities"]
                    required = {"job": "career.jobs.read", "profile": "career.profiles.read", "history": "career.history.read"}
                    hits = result["data"].get("items")
                    if isinstance(hits, list) and any(required.get(hit.get("kind") if isinstance(hit.get("kind"), str) else "") not in capabilities for hit in hits if isinstance(hit, dict)):
                        return {"state": "GRANT_REQUIRED", "data": None, "error": "Quyền domain đã thay đổi; kết quả cũ không được trả về."}
            if cancelled is not None and cancelled.is_set():
                return {"state": "CANCELLED", "data": None, "error": None}
        finally:
            self.request_context.__dict__.clear()
        if result["state"] == "CONNECTED":
            hits = (result["data"] or {}).get("items")
            invalid = not isinstance(hits, list) or len(hits) > 50
            if not invalid and application == "career":
                invalid = any(not isinstance(hit, dict) or hit.get("kind") not in {"job", "profile", "history"} or not all(isinstance(hit.get(key), str) for key in ("id", "title", "snippet")) or len(hit["snippet"]) > 200 for hit in hits)
            elif not invalid:
                invalid = any(not isinstance(hit, dict) or not isinstance(hit.get("source"), dict) or not all(isinstance(hit["source"].get(key), str) for key in ("name", "text", "document")) or type(hit["source"].get("version")) is not int for hit in hits)
            if invalid:
                return self._invalid(identity)
        return result

    def original(self, identity, document_id, version):
        if not isinstance(document_id, str) or not re.fullmatch(r"[0-9a-fA-F-]{36}", document_id) or type(version) is not int or not 1 <= version <= 100000:
            raise ValueError("Document ID hoặc version không hợp lệ.")
        return self.request(identity, "knowledge.document.source.read", f"knowledge/documents/{document_id}/versions/{version}/original", binary=True)
