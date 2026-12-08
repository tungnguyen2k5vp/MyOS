"""Typed references only. App content stays in its source and access is rechecked."""
import json
from uuid import uuid4
from core import now


class EntityLinks:
    def __init__(self, hub):
        self.hub = hub
        with hub.registry.db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS entity_links(id TEXT PRIMARY KEY,metadata TEXT NOT NULL)")

    def reference(self, value):
        if not isinstance(value, dict) or set(value) - {"source", "type", "entity_id", "integration_id", "version"}:
            raise ValueError("Reference cần source, type, entity_id và phạm vi tích hợp phù hợp.")
        if any(not isinstance(value.get(k), str) or not value[k] or len(value[k]) > 100 or any(ord(c) < 32 for c in value[k]) for k in ("source", "type", "entity_id")):
            raise ValueError("Reference không hợp lệ.")
        result = dict(value)
        if value["source"] == "core":
            if value["type"] not in {"project", "note", "project_note", "prompt", "todo", "bookmark", "snippet", "run", "repository", "workflow", "notification", "education_source", "exam_pack"} or set(value) != {"source", "type", "entity_id"}:
                raise ValueError("Loại reference local không được hỗ trợ.")
            result["owner_id"] = "local-workspace"
        elif value["source"] in {"knowledge", "career"}:
            if not isinstance(value.get("integration_id"), str) or not 1 <= len(value["integration_id"]) <= 100 or any(ord(c) < 32 for c in value["integration_id"]):
                raise ValueError("Reference cần Integration ID hợp lệ.")
            integration = self.hub.integrations._get(value.get("integration_id"))
            if integration["application_type"] != value["source"] or value["type"] not in ({"document"} if value["source"] == "knowledge" else {"job", "profile", "history"}):
                raise ValueError("Reference không khớp nguồn và capability.")
            if "version" in value and (type(value["version"]) is not int or not 1 <= value["version"] <= 100000):
                raise ValueError("Version reference không hợp lệ.")
            result["owner_id"] = integration["owner_id"]
        else:
            raise ValueError("Nguồn reference chưa có adapter được cấp quyền.")
        return result

    def resolve(self, reference):
        base = {"reference": reference, "checked_at": now(), "exists": None, "access": "UNKNOWN", "state": "UNAVAILABLE"}
        identity, kind = reference["entity_id"], reference["type"]
        if reference["source"] == "core":
            if kind == "project":
                items = self.hub.registry.projects()
            elif kind in {"note", "project_note", "prompt", "todo", "bookmark", "snippet"}:
                items = self.hub.registry.productivity(kind)
            elif kind == "run":
                items = self.hub.runner.list_runs()
            elif kind in {"repository", "notification"}:
                items = self.hub.registry.list_objects("radar" if kind == "repository" else "notifications")
            elif kind == "workflow":
                items = self.hub.operations._list("workflows")
            else:
                table = "edu_sources" if kind == "education_source" else "edu_exports"
                with self.hub.education._db() as db:
                    exists = db.execute(f"SELECT 1 FROM {table} WHERE id=?", (identity,)).fetchone() is not None
                return {**base, "exists": exists, "access": "ALLOWED", "state": "AVAILABLE" if exists else "MISSING"}
            exists = any(item["id"] == identity for item in items)
            # Bounded lists cannot prove that an omitted historical object was deleted.
            if not exists:
                table = "productivity" if kind in {"note", "project_note", "prompt", "todo", "bookmark", "snippet"} else {"project": "projects", "repository": "radar", "notification": "notifications", "workflow": "workflows"}.get(kind)
                if table:
                    with self.hub.registry.db() as db:
                        row = db.execute(f"SELECT metadata FROM {table} WHERE id=?", (identity,)).fetchone()
                    exists = bool(row and (table != "productivity" or json.loads(row[0])["kind"] == kind))
                elif kind == "run":
                    with self.hub.runner._db() as db:
                        exists = db.execute("SELECT 1 FROM runs WHERE id=?", (identity,)).fetchone() is not None
            return {**base, "exists": exists, "access": "ALLOWED", "state": "AVAILABLE" if exists else "MISSING"}
        integration = self.hub.integrations._get(reference["integration_id"])
        if integration["owner_id"] != reference["owner_id"]:
            return {**base, "access": "DENIED", "state": "OWNER_CHANGED"}
        response = self.hub.integrations.metadata(integration["id"])
        if response["state"] != "CONNECTED" or not response.get("data"):
            denied = response["state"] in {"REVOKED", "EXPIRED", "DISCONNECTED", "AUTH_REQUIRED", "GRANT_REQUIRED"}
            return {**base, "access": "DENIED" if denied else "UNKNOWN", "state": response["state"]}
        key = {"document": "documents", "job": "jobs", "profile": "profiles", "history": "history"}[kind]
        capability = "knowledge.document.metadata.read" if kind == "document" else "career." + key + ".read"
        if capability not in integration["granted_capabilities"]:
            return {**base, "access": "DENIED", "state": "GRANT_REQUIRED"}
        found = any(str(item.get("id")) == identity and (not reference.get("version") or item.get("version", item.get("activeVersion")) == reference["version"]) for item in response["data"].get(key, []))
        return {**base, "exists": True if found else None, "access": "ALLOWED", "state": "AVAILABLE" if found else "NOT_IN_METADATA_WINDOW"}

    def save(self, body):
        if not isinstance(body, dict) or set(body) != {"from", "to"}:
            raise ValueError("Liên kết chỉ nhận from và to.")
        start, end = self.reference(body["from"]), self.reference(body["to"])
        if start == end:
            raise ValueError("Chọn hai đối tượng khác nhau.")
        for ref in (start, end):
            if self.resolve(ref)["state"] in {"MISSING", "OWNER_CHANGED", "GRANT_REQUIRED", "REVOKED", "DISCONNECTED", "AUTH_REQUIRED", "EXPIRED"}:
                raise ValueError("Đối tượng không tồn tại hoặc chưa được cấp quyền.")
        with self.hub.registry.db() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("SELECT COUNT(*) FROM entity_links").fetchone()[0] >= 1000:
                raise ValueError("Đã đạt giới hạn 1000 liên kết.")
            existing = [json.loads(row[0]) for row in db.execute("SELECT metadata FROM entity_links")]
            for item in existing:
                if item["from"] == start and item["to"] == end:
                    return item
            item = {"id": str(uuid4()), "from": start, "to": end, "created_at": now()}
            db.execute("INSERT INTO entity_links VALUES(?,?)", (item["id"], json.dumps(item, ensure_ascii=False)))
        return item

    def list(self, entity_id=None):
        if entity_id is not None and (not isinstance(entity_id, str) or len(entity_id) > 100):
            raise ValueError("Entity ID không hợp lệ.")
        with self.hub.registry.db() as db:
            items = [json.loads(row[0]) for row in db.execute("SELECT metadata FROM entity_links ORDER BY rowid DESC LIMIT 1000")]
        return [item for item in items if not entity_id or entity_id in {item["from"]["entity_id"], item["to"]["entity_id"]}]

    def check(self, identity):
        item = next((item for item in self.list() if item["id"] == identity), None)
        if item is None:
            raise KeyError("Không tìm thấy liên kết.")
        return {"id": identity, "from": self.resolve(item["from"]), "to": self.resolve(item["to"])}
