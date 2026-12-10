"""Persistent, bounded staging around existing education formats. No source writes."""
import hashlib
import json
import os
import re
import shutil
import sqlite3
import subprocess
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler, ProxyHandler

CATALOG = {
    "hsk-original-sample": {"name": "HSK Journey · bài mẫu kỹ thuật", "path": "LuyenThiHSK/data/editorial/hsk-mvp-sample.json", "format": "hsk-server-v1", "language": "zh", "evidence": "LuyenThiHSK/data/editorial/hsk-mvp-sample.json", "fixture": True},
    "englishflow-ielts": {"name": "EnglishFlow · IELTS tự biên soạn", "path": "EnglishFlow/public/content/ielts-tests.json", "format": "englishflow-ielts", "language": "en", "evidence": "EnglishFlow/docs/data-sources-and-licenses.md", "fixture": False},
    "mandarin-zone-01": {"name": "MandarinZone · HSK4 đề 01", "path": "HSK4-MandarinZone-Data/data/test-01.json", "format": "mandarin-zone", "language": "zh", "evidence": "HSK4-MandarinZone-Data/LICENSE", "fixture": False},
}


def dump(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else dump(value).encode()).hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise ValueError("TARGET_REDIRECT_BLOCKED")


class Education:
    def __init__(self, data_root: Path, workspace: Path):
        self.workspace = Path(workspace).resolve(strict=True)
        self.data_root = Path(data_root).resolve(strict=True)
        self.db_path = self.data_root / "education.sqlite3"
        if self.db_path.is_symlink() or self.db_path.is_junction():
            raise ValueError("UNSAFE_EDUCATION_DB")
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS edu_sources(id TEXT PRIMARY KEY,catalog_id TEXT NOT NULL,created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS edu_versions(id TEXT PRIMARY KEY,source_id TEXT NOT NULL,hash TEXT NOT NULL,metadata TEXT NOT NULL,raw TEXT NOT NULL,created_at TEXT NOT NULL,UNIQUE(source_id,hash));
            CREATE TABLE IF NOT EXISTS edu_batches(id TEXT PRIMARY KEY,version_id TEXT NOT NULL,status TEXT NOT NULL,error TEXT,created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS edu_items(id TEXT PRIMARY KEY,source_id TEXT NOT NULL,version_id TEXT NOT NULL,external_id TEXT NOT NULL,hash TEXT NOT NULL,payload TEXT NOT NULL,status TEXT NOT NULL,errors TEXT NOT NULL,created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS edu_reviews(id TEXT PRIMARY KEY,item_id TEXT NOT NULL,hash TEXT NOT NULL,decision TEXT NOT NULL,reviewer TEXT NOT NULL,note TEXT NOT NULL,created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS edu_item_links(old_id TEXT NOT NULL,new_id TEXT NOT NULL,created_at TEXT NOT NULL,PRIMARY KEY(old_id,new_id));
            CREATE TABLE IF NOT EXISTS edu_exports(id TEXT PRIMARY KEY,target TEXT NOT NULL,hash TEXT NOT NULL,payload TEXT NOT NULL,created_at TEXT NOT NULL,UNIQUE(target,hash));
            CREATE TABLE IF NOT EXISTS edu_receipts(id TEXT PRIMARY KEY,export_id TEXT NOT NULL,receipt TEXT NOT NULL,created_at TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS edu_mappings(target TEXT NOT NULL,external_id TEXT NOT NULL,source_hash TEXT NOT NULL,target_hash TEXT NOT NULL,target_payload TEXT NOT NULL,PRIMARY KEY(target,external_id));
            """)

    @contextmanager
    def _db(self):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA journal_mode=PERSIST")
            with db:
                yield db
        finally:
            db.close()

    def catalog(self):
        return [{"catalog_id": key, **value} for key, value in CATALOG.items()]

    def _read(self, relative):
        from education import _file
        file = _file(self.workspace, relative)
        raw = file.read_bytes()
        if len(raw) > 16 * 1024 * 1024:
            raise ValueError("SOURCE_TOO_LARGE")
        return raw

    def register_source(self, value):
        if not isinstance(value, dict) or set(value) != {"catalog_id"} or value["catalog_id"] not in CATALOG:
            raise ValueError("CHOOSE_REGISTERED_CATALOG_SOURCE")
        key = value["catalog_id"]
        spec = CATALOG[key]
        raw = self._read(spec["path"])
        parsed = json.loads(raw.decode("utf-8-sig"))
        evidence = self._read(spec["evidence"])
        rights = {"license": "UNKNOWN", "rightsStatus": "UNKNOWN", "commercialAllowed": False}
        if spec["format"] == "hsk-server-v1":
            sources = [batch["source"] for batch in parsed["batches"]]
            rights = {"license": "; ".join(sorted({s["license"] for s in sources})), "rightsStatus": "DECLARED_IN_SOURCE", "commercialAllowed": all(s.get("commercialAllowed") is True for s in sources)}
        elif spec["format"] == "englishflow-ielts":
            rights = {"license": "CC BY 4.0", "rightsStatus": "VERIFIED_OPEN", "commercialAllowed": True}
            supported = {"CC BY 4.0", "EnglishFlow CC BY 4.0. Local Piper speech generated with LJ Speech (public-domain dataset) and VCTK (CC BY 4.0)."}
            if not all(exam.get("license") in supported for exam in parsed.get("tests", [])):
                rights = {"license": "UNKNOWN", "rightsStatus": "UNKNOWN", "commercialAllowed": False}
        else:
            rights = {"license": "CC BY-NC-SA 4.0", "rightsStatus": "NONCOMMERCIAL", "commercialAllowed": False}
        sha = digest(raw)
        source_id = "source-" + key
        version_hash = digest([sha, digest(evidence)])
        version_id = digest([source_id, version_hash])
        metadata = {**spec, **rights, "content_hash": sha, "evidence_hash": digest(evidence), "source_ref": spec["path"], "collected_at": now(), "status": "DISCOVERED"}
        metadata["document_count"] = len(parsed.get("tests", parsed.get("batches", [parsed])))
        metadata["question_count"] = sum(len(section["questions"]) for exam in parsed["tests"] for section in exam["sections"]) if spec["format"] == "englishflow-ielts" else sum(len(batch["questions"]) for batch in parsed["batches"]) if spec["format"] == "hsk-server-v1" else len(parsed["questions"])
        with self._db() as db:
            db.execute("INSERT OR IGNORE INTO edu_sources VALUES(?,?,?)", (source_id, key, now()))
            db.execute("INSERT OR IGNORE INTO edu_versions VALUES(?,?,?,?,?,?)", (version_id, source_id, version_hash, dump(metadata), raw.decode("utf-8-sig"), now()))
        return self.source(source_id)

    def source(self, source_id):
        with self._db() as db:
            rows = db.execute("SELECT * FROM edu_versions WHERE source_id=? ORDER BY created_at DESC,rowid DESC", (source_id,)).fetchall()
        if not rows:
            raise ValueError("SOURCE_NOT_FOUND")
        with self._db() as db:
            batch = db.execute("SELECT status,error FROM edu_batches WHERE version_id=? ORDER BY created_at DESC LIMIT 1", (rows[0]["id"],)).fetchone()
        return {"id": source_id, "version_id": rows[0]["id"], "versions": len(rows), **json.loads(rows[0]["metadata"]), "processing_status": batch["status"] if batch else "DISCOVERED", "error": batch["error"] if batch else None}

    def sources(self):
        with self._db() as db:
            ids = [row[0] for row in db.execute("SELECT id FROM edu_sources ORDER BY created_at")]
        return [self.source(key) for key in ids]

    def _version(self, version_id):
        with self._db() as db:
            row = db.execute("SELECT * FROM edu_versions WHERE id=?", (version_id,)).fetchone()
        if not row:
            raise ValueError("VERSION_NOT_FOUND")
        return dict(row)

    def _normalize(self, version):
        value = json.loads(version["raw"])
        spec = json.loads(version["metadata"])
        result = []
        if spec["format"] == "hsk-server-v1":
            for batch in value["batches"]:
                node = shutil.which("node")
                if not node:
                    raise ValueError("NODE_REQUIRED_FOR_EXISTING_HSK_SCHEMA")
                proc = subprocess.run([node, str(Path(__file__).with_name("education_adapter.mjs")), str(self.workspace)], input=dump(batch), capture_output=True, text=True, encoding="utf-8", timeout=15, shell=False)
                if proc.returncode:
                    raise ValueError("EXISTING_HSK_SCHEMA_UNAVAILABLE")
                for q in json.loads(proc.stdout)["questions"]:
                    result.append({"external_id": q["id"], "target": "luyen-hsk", "language": "zh", "type": q["type"], "section": q["skill"], "passage": q.get("contextZh", ""), "media": [q["audio"]] if q.get("audio") else [], "source": batch["source"], "question": q, "fixture": spec["fixture"]})
        elif spec["format"] == "englishflow-ielts":
            for exam in value["tests"]:
                for section in exam["sections"]:
                    for order, q in enumerate(section["questions"]):
                        result.append({"external_id": q["id"], "target": "englishflow", "language": "en", "type": q["type"], "section": {k: v for k, v in section.items() if k != "questions"}, "exam": {k: v for k, v in exam.items() if k != "sections"}, "order": order, "passage": section.get("passage", ""), "media": [{"src": section["audio"]}] if section.get("audio") else [], "question": q, "fixture": spec["fixture"]})
        else:
            for q in value["questions"]:
                result.append({"external_id": str(q.get("original_id", q.get("number"))), "target": "unmapped", "language": "zh", "type": q.get("type"), "section": None, "passage": None, "media": [{"src": q["audio"]}] if q.get("audio") else [], "question": q, "fixture": False})
        if len(result) > 2000:
            raise ValueError("BATCH_EXCEEDS_2000_QUESTIONS")
        return result

    def stage(self, source_id):
        source = self.source(source_id)
        batch_id = "batch-" + source["version_id"]
        with self._db() as db:
            prior = db.execute("SELECT * FROM edu_batches WHERE id=?", (batch_id,)).fetchone()
            if prior:
                return {**dict(prior), "replayed": True, "items": self.items(version_id=source["version_id"], limit=2000)}
        try:
            values = self._normalize(self._version(source["version_id"]))
            with self._db() as db:
                for value in values:
                    sha = digest(value)
                    item_id = digest([source["version_id"], value["external_id"], sha])
                    db.execute("INSERT OR IGNORE INTO edu_items VALUES(?,?,?,?,?,?,?,?,?)", (item_id, source_id, source["version_id"], value["external_id"], sha, dump(value), "PARSED", "[]", now()))
                db.execute("INSERT INTO edu_batches VALUES(?,?,?,?,?)", (batch_id, source["version_id"], "PARSED", None, now()))
            for item in self.items(version_id=source["version_id"], limit=2000):
                self.validate(item["id"])
            staged = self.items(version_id=source["version_id"], limit=2000)
            status = "BLOCKED_RIGHTS" if staged and all(item["status"] == "BLOCKED_RIGHTS" for item in staged) else "NEEDS_REVIEW"
            with self._db() as db:
                db.execute("UPDATE edu_batches SET status=? WHERE id=?", (status, batch_id))
            return {"id": batch_id, "status": status, "replayed": False, "items": staged}
        except (ValueError, KeyError, TypeError) as error:
            with self._db() as db:
                db.execute("INSERT OR IGNORE INTO edu_batches VALUES(?,?,?,?,?)", (batch_id, source["version_id"], "FAILED", str(error)[:500], now()))
            return {"id": batch_id, "status": "FAILED", "error": str(error)[:500]}

    def items(self, version_id=None, limit=200, offset=0):
        if not isinstance(limit, int) or not 1 <= limit <= 2000 or not isinstance(offset, int) or offset < 0:
            raise ValueError("INVALID_PAGINATION")
        with self._db() as db:
            rows = db.execute("SELECT * FROM edu_items WHERE (? IS NULL OR version_id=?) ORDER BY created_at,id LIMIT ? OFFSET ?", (version_id, version_id, limit, offset)).fetchall()
        return [{**dict(row), "payload": json.loads(row["payload"]), "errors": json.loads(row["errors"])} for row in rows]

    def item(self, item_id):
        with self._db() as db:
            row = db.execute("SELECT * FROM edu_items WHERE id=?", (item_id,)).fetchone()
        if not row:
            raise ValueError("ITEM_NOT_FOUND")
        return {**dict(row), "payload": json.loads(row["payload"]), "errors": json.loads(row["errors"])}

    def review_queue(self, filters):
        if not isinstance(filters, dict):
            raise ValueError("INVALID_REVIEW_FILTER")
        limit, offset = int(filters.get("limit", 30)), int(filters.get("offset", 0))
        if not 1 <= limit <= 100 or not 0 <= offset <= 100000:
            raise ValueError("INVALID_PAGINATION")
        items = self.items(version_id=filters.get("version_id") or None, limit=2000)
        exams, sections, counts, error_codes = {}, {}, {}, {}
        for item in items:
            payload = item["payload"]
            exam, section = payload.get("exam") or {}, payload.get("section") or {}
            if isinstance(exam, dict) and exam.get("id"):
                exams[exam["id"]] = exam.get("title", exam["id"])
            if isinstance(section, dict) and section.get("id"):
                sections[section["id"]] = section.get("title", section["id"])
            counts[item["status"]] = counts.get(item["status"], 0) + 1
            for error in item['errors']:
                code = error.split(':', 1)[0]
                error_codes[code] = error_codes.get(code, 0) + 1
        def matches(item):
            payload = item["payload"]
            exam, section = payload.get("exam") or {}, payload.get("section") or {}
            return (not filters.get("status") or item["status"] == filters["status"]) and (not filters.get("errors") or bool(item["errors"])) and (not filters.get('error_code') or any(error.split(':', 1)[0] == filters['error_code'] for error in item['errors'])) and (not filters.get("exam") or isinstance(exam, dict) and exam.get("id") == filters["exam"]) and (not filters.get("section") or isinstance(section, dict) and section.get("id") == filters["section"])
        selected = [item for item in items if matches(item)]
        return {"items": selected[offset:offset + limit], "total": len(selected), "offset": offset, "limit": limit,
            "exams": exams, "sections": sections, "counts": counts, "error_codes": error_codes, "error_items": sum(bool(item["errors"]) for item in items), "limited": len(items) == 2000}

    def _errors(self, item):
        value, errors = item["payload"], []
        q = value["question"]
        metadata = json.loads(self._version(item["version_id"])["metadata"])
        if not metadata["commercialAllowed"] or metadata["rightsStatus"] == "UNKNOWN":
            errors.append("BLOCKED_RIGHTS: nguồn chưa có quyền nhập qua adapter này")
        if value["target"] == "luyen-hsk":
            node = shutil.which("node")
            if not node:
                errors.append("NODE_REQUIRED_FOR_EXISTING_HSK_SCHEMA")
            else:
                proc = subprocess.run([node, str(Path(__file__).with_name("education_adapter.mjs")), str(self.workspace)], input=dump({"source": value["source"], "questions": [q]}), capture_output=True, text=True, encoding="utf-8", timeout=15, shell=False)
                if proc.returncode:
                    errors.append("EXISTING_HSK_SCHEMA_UNAVAILABLE")
                else:
                    result = json.loads(proc.stdout)
                    errors.extend(result["sourceErrors"] + result["questionErrors"][0])
        elif value["target"] == "englishflow":
            if q.get("type") not in {"choice", "tfng", "ynng", "matching", "completion", "writing", "speaking"}:
                errors.append("UNSUPPORTED_ENGLISHFLOW_TYPE")
            if not q.get("prompt") or not isinstance(q.get("acceptedAnswers"), list):
                errors.append("MISSING_PROMPT_OR_ANSWERS")
            if q.get("type") not in {"writing", "speaking"} and not q.get("acceptedAnswers"):
                errors.append("MISSING_ANSWERS")
            if q.get("options") and any(answer not in q["options"] for answer in q.get("acceptedAnswers", [])):
                errors.append("ANSWER_NOT_IN_OPTIONS")
            if value["exam"]["skill"] == "Reading" and not value["passage"]:
                errors.append("MISSING_PASSAGE")
        else:
            errors.append("UNSUPPORTED_TARGET_MAPPING_RETAINED")
        if value["target"] == "luyen-hsk" and (q.get("image") or any(option.get("image") for option in q.get("options", []))):
            errors.append("IMAGE_DELIVERY_UNVERIFIED: giữ nguyên dữ liệu hình trong staging")
        for media in value["media"]:
            src = media.get("src", "")
            if not src.startswith("/") or ".." in src.split("/"):
                errors.append("MEDIA_REMOTE_OR_UNSAFE_NOT_FETCHED")
                continue
            app = "LuyenThiHSK" if value["target"] == "luyen-hsk" else "EnglishFlow"
            try:
                raw = self._read(app + "/public" + src)
                if media.get("sha256") and digest(raw) != media["sha256"]:
                    errors.append("MEDIA_CHECKSUM_MISMATCH")
            except (OSError, ValueError):
                errors.append("MISSING_OR_OVERSIZE_MEDIA: " + src[:200])
        return errors

    def validate(self, item_id):
        item = self.item(item_id)
        errors = self._errors(item)
        status = "BLOCKED_RIGHTS" if any(e.startswith("BLOCKED_RIGHTS") for e in errors) else "QUARANTINED" if errors else "NEEDS_REVIEW"
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            approved = db.execute("SELECT decision FROM edu_reviews WHERE item_id=? AND hash=? ORDER BY created_at DESC,rowid DESC LIMIT 1", (item_id, item["hash"])).fetchone()
            if not errors and approved:
                status = approved[0]
            if db.execute("SELECT 1 FROM edu_item_links WHERE old_id=?", (item_id,)).fetchone():
                status = "SUPERSEDED"
            db.execute("UPDATE edu_items SET errors=?,status=? WHERE id=?", (dump(errors), status, item_id))
        return self.item(item_id)

    def deduplicate(self, item_id):
        item = self.item(item_id)
        q = item["payload"]["question"]
        text = q.get("promptZh", q.get("prompt", "")) + str(item["payload"].get("passage", ""))
        exact, near = [], []
        for other in self.items(limit=2000):
            if other["id"] == item_id or other["payload"]["language"] != item["payload"]["language"]:
                continue
            if other["hash"] == item["hash"]:
                exact.append(other["id"])
            else:
                oq = other["payload"]["question"]
                other_text = oq.get("promptZh", oq.get("prompt", "")) + str(other["payload"].get("passage", ""))
                ratio = SequenceMatcher(None, text[:12000], other_text[:12000], autojunk=False).ratio()
                if ratio >= .88:
                    near.append({"id": other["id"], "similarity": round(ratio, 4), "resolution": "HUMAN_REVIEW_REQUIRED"})
        return {"exact": exact, "near": near[:30], "scanned_limit": 2000, "automatically_merged": False}

    def _current_status(self, db, item):
        row = db.execute("""SELECT status FROM edu_items i WHERE i.id=? AND i.hash=? AND i.version_id=?
            AND i.version_id=(SELECT id FROM edu_versions WHERE source_id=i.source_id ORDER BY created_at DESC,rowid DESC LIMIT 1)
            AND NOT EXISTS (SELECT 1 FROM edu_item_links WHERE old_id=i.id)""", (item["id"], item["hash"], item["version_id"])).fetchone()
        return row["status"] if row else None

    def _record_review(self, db, item_id, item_hash, value):
        decision = (value["decision"], value["reviewer"].strip(), value["note"].strip())
        previous = db.execute("SELECT decision,reviewer,note FROM edu_reviews WHERE item_id=? AND hash=? ORDER BY created_at DESC,rowid DESC LIMIT 1", (item_id, item_hash)).fetchone()
        if previous is None or tuple(previous) != decision:
            db.execute("INSERT INTO edu_reviews VALUES(?,?,?,?,?,?,?)", (uuid.uuid4().hex, item_id, item_hash, *decision, now()))
        db.execute("UPDATE edu_items SET status=? WHERE id=? AND status NOT IN ('BLOCKED_RIGHTS','QUARANTINED')", (decision[0], item_id))

    def review(self, item_id, value):
        item = self.validate(item_id)
        if value.get("expected_hash") != item["hash"]:
            raise ValueError("REVIEW_VERSION_CONFLICT")
        if value.get("decision") not in ("APPROVED", "REJECTED") or not isinstance(value.get("reviewer"), str) or not isinstance(value.get("note"), str) or not 2 <= len(value["reviewer"].strip()) <= 100 or not 10 <= len(value["note"].strip()) <= 2000:
            raise ValueError("REVIEWER_DECISION_AND_NOTE_REQUIRED")
        if value["decision"] == "APPROVED" and (item["errors"] or value.get("answer_verified") is not True or value.get("rights_verified") is not True):
            raise ValueError("APPROVAL_REQUIRES_VALIDATION_ANSWER_AND_RIGHTS")
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            if self._current_status(db, item) is None:
                raise ValueError("SOURCE_OR_ITEM_SUPERSEDED")
            self._record_review(db, item_id, item["hash"], value)
        return self.item(item_id)

    def edit(self, item_id, value):
        old = self.item(item_id)
        if value.get("expected_hash") != old["hash"] or not isinstance(value.get("question"), dict):
            raise ValueError("STAGING_VERSION_CONFLICT")
        payload = {**old["payload"], "question": value["question"]}
        if payload["question"].get("id") != old["payload"]["question"].get("id"):
            raise ValueError("QUESTION_ID_IMMUTABLE")
        sha = digest(payload)
        if sha == old["hash"]:
            return old
        new_id = digest([item_id, sha])
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            if self._current_status(db, old) is None:
                raise ValueError("SOURCE_OR_ITEM_SUPERSEDED")
            db.execute("INSERT OR IGNORE INTO edu_items VALUES(?,?,?,?,?,?,?,?,?)", (new_id, old["source_id"], old["version_id"], old["external_id"], sha, dump(payload), "PARSED", "[]", now()))
            db.execute("INSERT OR IGNORE INTO edu_item_links VALUES(?,?,?)", (item_id, new_id, now()))
            db.execute("UPDATE edu_items SET status='SUPERSEDED' WHERE id=?", (item_id,))
        return self.validate(new_id)

    def export(self, value):
        ids, target = value.get("item_ids"), value.get("target")
        if (target not in ("luyen-hsk", "englishflow") or not isinstance(ids, list) or not 1 <= len(ids) <= 500
                or not all(isinstance(identity, str) for identity in ids) or len(set(ids)) != len(ids)
                or type(value.get("dry_run", True)) is not bool):
            raise ValueError("INVALID_EXPORT_SELECTION")
        items = [self.validate(key) for key in ids]
        blocked = [{"id": item["id"], "status": item["status"], "errors": item["errors"]} for item in items if item["status"] != "APPROVED" or item["payload"]["target"] != target]
        versions = {item["source_id"]: self.source(item["source_id"])["version_id"] for item in items}
        blocked += [{"id": item["id"], "status": "SOURCE_VERSION_CONFLICT"} for item in items if versions[item["source_id"]] != item["version_id"]]
        if blocked:
            return {"blocked": True, "items": blocked, "applied": False}
        if len({item["external_id"] for item in items}) != len(items):
            raise ValueError("DUPLICATE_EXPORT_QUESTION")
        if target == "luyen-hsk":
            groups = {}
            for item in items:
                p = item["payload"]
                groups.setdefault(p["source"]["id"], {"source": p["source"], "questions": [], "dryRun": True})["questions"].append(p["question"])
            payload = {"format": "HSK_SERVER_V1_EXPORT", "batches": list(groups.values())}
        else:
            selected_exams = {item["payload"]["exam"]["id"] for item in items}
            selected_questions = {item["external_id"] for item in items}
            required_questions = {q["id"] for item in items for exam in json.loads(self._version(item["version_id"])["raw"])["tests"] if exam["id"] in selected_exams for section in exam["sections"] for q in section["questions"]}
            if required_questions != selected_questions:
                return {"blocked": True, "reason": "INCOMPLETE_EXAM_SELECTION: chọn và duyệt đủ câu của đề để giữ nguyên section/thời lượng/loại đề", "applied": False}
            exams = {}
            for item in items:
                p = item["payload"]
                exam = exams.setdefault(p["exam"]["id"], {**p["exam"], "sections": {}})
                section = exam["sections"].setdefault(p["section"]["id"], {**p["section"], "questions": []})
                section["questions"].append((p["order"], p["question"]))
            for exam in exams.values():
                exam["sections"] = list(exam["sections"].values())
                for section in exam["sections"]:
                    section["questions"] = [q for _, q in sorted(section["questions"], key=lambda pair: pair[0])]
            import base64
            tests, media = list(exams.values()), {}
            for exam in tests:
                for section in exam["sections"]:
                    if not section.get("audio"):
                        continue
                    src = section["audio"]
                    if not isinstance(src, str) or not src.startswith("/") or ".." in src.split("/"):
                        raise ValueError("UNSAFE_ENGLISHFLOW_MEDIA")
                    raw = self._read("EnglishFlow/public" + src)
                    suffix = Path(src).suffix.lower()
                    mime = {".wav": "audio/wav", ".mp3": "audio/mpeg", ".ogg": "audio/ogg"}.get(suffix)
                    valid = raw[:4] == b"RIFF" and raw[8:12] == b"WAVE" if suffix == ".wav" else raw[:4] == b"OggS" if suffix == ".ogg" else raw[:3] == b"ID3" or len(raw) > 1 and raw[0] == 255 and raw[1] & 224 == 224 if suffix == ".mp3" else False
                    if not mime or not valid or not 1 <= len(raw) <= 500000:
                        raise ValueError("ENGLISHFLOW_MEDIA_FORMAT_OR_SIZE: maximum 500 KB per embedded audio")
                    sha = digest(raw)
                    path = "pack-media/" + sha[:40] + suffix
                    media[path] = {"path": path, "mime": mime, "sha256": sha, "data": base64.b64encode(raw).decode("ascii")}
                    section["audio"] = path
            source_ids = sorted({item["source_id"] for item in items})
            pack_id = "tungos-ef-" + digest([source_ids, sorted(exams)])[:24]
            pack_version = value.get("pack_version", 1)
            if type(pack_version) is not int or not 1 <= pack_version <= 999999:
                raise ValueError("INVALID_ENGLISHFLOW_PACK_VERSION")
            recorded_reviews = []
            with self._db() as db:
                for item in items:
                    review = db.execute("SELECT reviewer,note,created_at FROM edu_reviews WHERE item_id=? AND hash=? AND decision='APPROVED' ORDER BY created_at DESC,rowid DESC LIMIT 1", (item["id"], item["hash"])).fetchone()
                    if not review:
                        raise ValueError("RECORDED_APPROVAL_REQUIRED")
                    recorded_reviews.append(dict(review))
            content = {"tests": tests, "media": list(media.values())}
            source_records = [self.source(identity) for identity in source_ids]
            payload = {"format": "englishflow-content-pack", "schemaVersion": 1,
                "manifest": {"id": pack_id, "version": pack_version, "title": "EnglishFlow reviewed TungOS export",
                    "contentHash": digest(content), "technicalFixture": any(item["payload"]["fixture"] for item in items),
                    "source": {"id": ";".join(source_ids), "title": "; ".join(source["name"] for source in source_records),
                        "url": "urn:tungos:education:" + digest(source_ids)[:16], "license": "; ".join(sorted({source["license"] for source in source_records})),
                        "rightsStatus": "VERIFIED_OPEN", "commercialAllowed": True,
                        "evidence": [{key: source.get(key) for key in ("source_ref", "evidence", "evidence_hash", "version_id", "content_hash")} for source in source_records]},
                    "review": {"status": "APPROVED", "reviewer": "; ".join(sorted({review["reviewer"] for review in recorded_reviews}))[:100],
                        "note": "Recorded item approvals; inspect item review evidence in TungOS before publishing this pack.",
                        "reviewedAt": max(review["created_at"] for review in recorded_reviews)}}, **content}
            if len(tests) > 20 or len(media) > 20 or len(dump(payload).encode("utf-8")) > 1900000:
                raise ValueError("ENGLISHFLOW_PACK_LIMIT: select at most 20 exams/20 audio and a pack below 2 MB")
        payload["_tungos"] = {"schemaVersion": 1, "items": [{"id": item["id"], "hash": item["hash"], "version_id": item["version_id"]} for item in items], "fixture": any(item["payload"]["fixture"] for item in items)}
        sha = digest(payload)
        export_id = digest([target, sha])
        if value.get("dry_run", True):
            return {"id": export_id, "target": target, "hash": sha, "preview": payload, "applied": False, "dry_run": True}
        if "expected_preview_hash" in value and value["expected_preview_hash"] != sha:
            raise ValueError("EXPORT_REVIEW_OR_SOURCE_VERSION_CHANGED")
        with self._db() as db:
            db.execute("BEGIN IMMEDIATE")
            self._require_export_reviews(db, payload)
            old = db.execute("SELECT id FROM edu_exports WHERE target=? AND hash=?", (target, sha)).fetchone()
            db.execute("INSERT OR IGNORE INTO edu_exports VALUES(?,?,?,?,?)", (export_id, target, sha, dump(payload), now()))
        directory = self.data_root / "education-exports"
        if directory.is_symlink() or directory.is_junction():
            raise ValueError("UNSAFE_EXPORT_DIRECTORY")
        directory.mkdir(exist_ok=True)
        path = directory / (export_id + ".json")
        if not path.exists():
            with path.open("x", encoding="utf-8") as handle:
                handle.write(dump(payload))
        return {"id": export_id, "target": target, "hash": sha, "path": str(path), "replayed": bool(old), "applied": False, "status": "EXPORTED_NOT_IMPORTED"}

    def _target_request(self, route, method="GET", body=None):
        base, token = os.environ.get("TUNGOS_HSK_URL", ""), os.environ.get("TUNGOS_HSK_ADMIN_TOKEN", "")
        parsed = urlsplit(base)
        if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or not parsed.port or parsed.path not in {"", "/"} or parsed.username or parsed.password or parsed.query or parsed.fragment or not token:
            raise ValueError("HSK_TARGET_NOT_CONFIGURED: server-side TUNGOS_HSK_URL and TUNGOS_HSK_ADMIN_TOKEN required")
        request = Request(base.rstrip("/") + "/api/hsk/" + route, data=dump(body).encode() if body is not None else None, headers={"Authorization": "Bearer " + token, "Origin": "http://127.0.0.1:15173", "Content-Type": "application/json"}, method=method)
        with build_opener(ProxyHandler({}), NoRedirect).open(request, timeout=15) as response:
            raw = response.read(4_000_001)
        if len(raw) > 4_000_000:
            raise ValueError("TARGET_RESPONSE_TOO_LARGE")
        return json.loads(raw)

    def _require_export_reviews(self, db, payload):
        bindings = payload.get("_tungos", {}).get("items")
        if not bindings:
            raise ValueError("EXPORT_REVIEW_OR_SOURCE_VERSION_CHANGED")
        for binding in bindings:
            review = db.execute("SELECT decision FROM edu_reviews WHERE item_id=? AND hash=? ORDER BY created_at DESC,rowid DESC LIMIT 1", (binding["id"], binding["hash"])).fetchone()
            if self._current_status(db, binding) != "APPROVED" or not review or review["decision"] != "APPROVED":
                raise ValueError("EXPORT_REVIEW_OR_SOURCE_VERSION_CHANGED")

    def exports(self, limit=20, offset=0):
        if type(limit) is not int or type(offset) is not int or not 1 <= limit <= 100 or not 0 <= offset < 2**63:
            raise ValueError("INVALID_EXPORT_HISTORY_PAGE")
        with self._db() as db:
            total = db.execute("SELECT COUNT(*) FROM edu_exports").fetchone()[0]
            rows = db.execute("SELECT id,target,hash,created_at FROM edu_exports ORDER BY created_at DESC,rowid DESC LIMIT ? OFFSET ?", (limit, offset)).fetchall()
        return {"items": [dict(row) for row in rows], "total": total, "limit": limit, "offset": offset}

    def exported(self, identity):
        if not isinstance(identity, str) or not re.fullmatch(r"[a-f0-9]{64}", identity):
            raise ValueError("INVALID_EXPORT_ID")
        with self._db() as db:
            db.execute("BEGIN")
            row = db.execute("SELECT payload FROM edu_exports WHERE id=?", (identity,)).fetchone()
            if not row:
                raise KeyError("Không tìm thấy export đã lưu.")
            payload = json.loads(row["payload"])
            self._require_export_reviews(db, payload)
        return payload

    def import_target(self, value):
        if type(value.get("dry_run", True)) is not bool:
            raise ValueError("IMPORT_DRY_RUN_MUST_BE_BOOLEAN")
        with self._db() as db:
            row = db.execute("SELECT * FROM edu_exports WHERE id=?", (value.get("export_id"),)).fetchone()
            mappings = {r["external_id"]: dict(r) for r in db.execute("SELECT * FROM edu_mappings WHERE target='luyen-hsk'")}
        if not row:
            raise ValueError("EXPORT_NOT_FOUND")
        payload = json.loads(row["payload"])
        if row["target"] != "luyen-hsk":
            return {"blocked": True, "reason": "MANUAL_FILE_IMPORT: EnglishFlow hỗ trợ Gói học liệu trên thiết bị → xem trước → nhập → kích hoạt. Tải file export đã duyệt; không có endpoint nhập qua mạng.", "applied": False, "manual_import_available": True}
        for binding in payload["_tungos"]["items"]:
            item = self.validate(binding["id"])
            if item["status"] != "APPROVED" or item["hash"] != binding["hash"] or self.source(item["source_id"])["version_id"] != binding["version_id"]:
                raise ValueError("EXPORT_REVIEW_OR_SOURCE_VERSION_CHANGED")
        existing = self._target_request("admin/questions/export")
        canonical = {q["id"]: q for batch in existing["batches"] for q in batch["questions"]}
        revisions = {q["id"]: q["revision"] for q in existing["questions"]}
        changes, conflicts = [], []
        for batch in payload["batches"]:
            for question in batch["questions"]:
                key, old, mapping = question["id"], canonical.get(question["id"]), mappings.get(question["id"])
                if old == question:
                    changes.append({"id": key, "action": "LINK_IDENTICAL", "source": batch["source"], "question": question})
                elif old is None:
                    changes.append({"id": key, "action": "INSERT", "source": batch["source"], "question": question})
                elif mapping and digest(old) == mapping["target_hash"]:
                    changes.append({"id": key, "action": "UPDATE_REVIEWED", "source": batch["source"], "question": question, "expectedRevision": revisions[key], "old": old})
                else:
                    conflicts.append({"id": key, "reason": "TARGET_MANUAL_OR_UNMANAGED_CHANGE", "old": old, "new": question})
        preview_hash = digest([row["hash"], changes, conflicts])
        if value.get("dry_run", True) or conflicts:
            return {"dry_run": True, "applied": False, "preview_hash": preview_hash, "changes": changes, "conflicts": conflicts, "blocked": bool(conflicts)}
        if value.get("expected_preview_hash") != preview_hash:
            raise ValueError("TARGET_PREVIEW_CHANGED")
        with self._db() as db:
            db.execute("BEGIN")
            self._require_export_reviews(db, payload)
        receipts = []
        for change in changes:
            q = change["question"]
            if change["action"] == "INSERT":
                receipt = self._target_request("admin/questions/import", "POST", {"source": change["source"], "questions": [q], "dryRun": False})
                if receipt.get("blocked") or receipt.get("errors") or receipt.get("accepted") != 1 and not receipt.get("replayed"):
                    return {"applied": False, "partial_receipts": receipts, "error": "TARGET_REJECTED_RECORD", "report": receipt}
            elif change["action"] == "UPDATE_REVIEWED":
                receipt = self._target_request("admin/questions/" + change["id"], "PATCH", {"expectedRevision": change["expectedRevision"], "question": q})
            else:
                receipt = {"linked": True, "id": change["id"]}
            current = self._target_request("admin/questions/export")
            actual = next((item for batch in current["batches"] for item in batch["questions"] if item["id"] == change["id"]), None)
            if actual != q:
                raise ValueError("TARGET_READBACK_MISMATCH")
            with self._db() as db:
                db.execute("INSERT INTO edu_mappings VALUES(?,?,?,?,?) ON CONFLICT(target,external_id) DO UPDATE SET source_hash=excluded.source_hash,target_hash=excluded.target_hash,target_payload=excluded.target_payload", ("luyen-hsk", change["id"], digest(q), digest(actual), dump(actual)))
                db.execute("INSERT INTO edu_receipts VALUES(?,?,?,?)", (uuid.uuid4().hex, row["id"], dump({"id": change["id"], "action": change["action"], "receipt": receipt}), now()))
            receipts.append({"id": change["id"], "action": change["action"], "verified": True})
        return {"applied": True, "receipts": receipts, "status": "IMPORTED_NEEDS_TARGET_REVIEW", "published": False}

    def overview(self):
        from education import overview
        result = overview(self.workspace)
        with self._db() as db:
            result["counts"] = {row[0]: row[1] for row in db.execute("SELECT status,COUNT(*) FROM edu_items GROUP BY status")}
            result["batches"] = [dict(row) for row in db.execute("SELECT * FROM edu_batches ORDER BY created_at DESC LIMIT 30")]
        return {**result, "catalog": self.catalog(), "registered_sources": self.sources()}

    def review_sheet(self, identities):
        if not isinstance(identities, list) or not 1 <= len(identities) <= 100 or len(set(identities)) != len(identities):
            raise ValueError("REVIEW_SHEET_SELECTION_1_TO_100")
        rows = []
        for identity in identities:
            item = self.item(identity)
            metadata = json.loads(self._version(item['version_id'])['metadata'])
            rows.append({"item_id": identity, "expected_hash": item['hash'], "version_id": item['version_id'],
                "source_id": item['source_id'], "external_id": item['external_id'], "status": item['status'],
                "question": item['payload']['question'], "context": {key: item['payload'].get(key) for key in ('exam','section','passage','media')},
                "rights": {key: metadata.get(key) for key in ('license','rightsStatus','commercialAllowed','source_ref')},
                "errors": item['errors'], "decision": None, "reviewer": "", "note": "", "answer_verified": False, "rights_verified": False})
        sheet = {"format": "tungos-review-sheet", "schemaVersion": 1, "items": rows}
        if len(dump(sheet).encode()) > 61440:
            raise ValueError('REVIEW_SHEET_EXCEEDS_60KIB_SELECT_FEWER_ITEMS')
        return sheet

    def review_sheet_import(self, value):
        if not isinstance(value, dict) or type(value.get('dry_run', True)) is not bool:
            raise ValueError('REVIEW_SHEET_DRY_RUN_MUST_BE_BOOLEAN')
        sheet = value.get('sheet')
        if not isinstance(sheet, dict) or set(sheet) != {'format','schemaVersion','items'} or sheet['format'] != 'tungos-review-sheet' or type(sheet['schemaVersion']) is not int or sheet['schemaVersion'] != 1 or not isinstance(sheet['items'], list) or not 1 <= len(sheet['items']) <= 100 or len(dump(sheet).encode()) > 61440:
            raise ValueError('INVALID_REVIEW_SHEET')
        planned, seen, blocked = [], set(), []
        for row in sheet['items']:
            if not isinstance(row, dict) or not isinstance(row.get('item_id'), str) or row['item_id'] in seen:
                raise ValueError('INVALID_REVIEW_SHEET_ITEM')
            seen.add(row['item_id'])
            item = self.item(row['item_id'])
            expected = self.review_sheet([item['id']])['items'][0]
            if set(row) != set(expected) or any(row[key] != expected[key] for key in ('context','rights','external_id')):
                raise ValueError('REVIEW_SHEET_REFERENCE_MODIFIED')
            reason = None
            with self._db() as check_db:
                superseded = check_db.execute('SELECT 1 FROM edu_item_links WHERE old_id=?', (item['id'],)).fetchone() is not None
            if row.get('expected_hash') != item['hash'] or row.get('version_id') != item['version_id'] or row.get('source_id') != item['source_id'] or row.get('question') != item['payload']['question']:
                reason = 'REVIEW_VERSION_CONFLICT'
            elif item['version_id'] != self.source(item['source_id'])['version_id'] or item['status'] == 'SUPERSEDED' or superseded:
                reason = 'SOURCE_OR_ITEM_SUPERSEDED'
            elif row.get('decision') not in ('APPROVED','REJECTED') or not isinstance(row.get('reviewer'), str) or not 2 <= len(row['reviewer'].strip()) <= 100 or not isinstance(row.get('note'), str) or not 10 <= len(row['note'].strip()) <= 2000:
                reason = 'REVIEWER_DECISION_AND_NOTE_REQUIRED'
            elif row['decision'] == 'APPROVED' and (self._errors(item) or row.get('answer_verified') is not True or row.get('rights_verified') is not True):
                reason = 'APPROVAL_REQUIRES_VALIDATION_ANSWER_AND_RIGHTS'
            if reason:
                blocked.append({'item_id': item['id'], 'reason': reason})
            planned.append({'item_id': item['id'], 'hash': item['hash'], 'status': item['status'], 'decision': row.get('decision')})
        fingerprint = digest([sheet, planned, blocked])
        result = {'blocked': bool(blocked), 'errors': blocked, 'items': planned, 'preview_hash': fingerprint, 'applied': False}
        if value.get('dry_run', True):
            return result
        if blocked or value.get('expected_preview_hash') != fingerprint:
            raise ValueError('REVIEW_SHEET_BLOCKED_OR_STALE')
        with self._db() as db:
            db.execute('BEGIN IMMEDIATE')
            for row, plan in zip(sheet['items'], planned):
                current = db.execute('SELECT hash,status FROM edu_items WHERE id=?', (plan['item_id'],)).fetchone()
                if not current or current['hash'] != plan['hash'] or current['status'] != plan['status']:
                    raise ValueError('REVIEW_SHEET_CONCURRENT_CHANGE')
                if self._current_status(db, {'id': plan['item_id'], 'hash': plan['hash'], 'version_id': row['version_id']}) is None:
                    raise ValueError('REVIEW_SHEET_SOURCE_OR_ITEM_CHANGED')
                if row['decision'] == 'APPROVED' and self._errors(self.item(plan['item_id'])):
                    raise ValueError('REVIEW_SHEET_VALIDATION_CHANGED')
                self._record_review(db, plan['item_id'], plan['hash'], row)
        return {**result, 'applied': True, 'reviewed': len(planned)}

    def review_context(self, identity, filters):
        item = self.item(identity)
        queue = self.review_queue({**filters, 'limit': 100, 'offset': 0})
        ids = [row['id'] for row in queue['items']]
        for offset in range(100, min(queue['total'], 2000), 100):
            ids.extend(row['id'] for row in self.review_queue({**filters, 'limit': 100, 'offset': offset})['items'])
        index = ids.index(identity) if identity in ids else None
        with self._db() as db:
            reviews = [dict(row) for row in db.execute('SELECT hash,decision,reviewer,note,created_at FROM edu_reviews WHERE item_id=? ORDER BY created_at DESC,rowid DESC', (identity,))]
            revisions = [dict(row) for row in db.execute('SELECT old_id,new_id,created_at FROM edu_item_links WHERE old_id=? OR new_id=?', (identity,identity))]
            current = self._current_status(db, item) is not None
        metadata = json.loads(self._version(item['version_id'])['metadata'])
        return {'item': item, 'reviews': reviews, 'revisions': revisions, 'rights': metadata, 'current_revision': current,
            'previous_id': ids[index-1] if index is not None and index > 0 else None,
            'next_id': ids[index+1] if index is not None and index+1 < len(ids) else None,
            'navigation_limited': queue['limited'], 'queue_total': queue['total'], 'queue_counts': queue['counts']}

    def preview_media(self, identity, kind='audio'):
        if kind not in {'audio', 'image'}:
            raise ValueError('UNSUPPORTED_PREVIEW_MEDIA_KIND')
        item = self.item(identity)
        payload = item['payload']
        app = {'englishflow': 'EnglishFlow', 'luyen-hsk': 'LuyenThiHSK'}.get(payload['target'])
        if not app:
            raise ValueError('PREVIEW_MEDIA_MAPPING_UNAVAILABLE')
        candidates = [media.get('src') for media in payload.get('media', []) if isinstance(media, dict)]
        image = payload.get('question', {}).get('image')
        if kind == 'image' and image:
            candidates.insert(0, image.get('src') if isinstance(image, dict) else image)
        extensions = {'.wav', '.mp3', '.ogg'} if kind == 'audio' else {'.png', '.jpg', '.jpeg', '.webp', '.gif'}
        src = next((src for src in candidates if isinstance(src, str) and Path(src).suffix.lower() in extensions), None)
        if not src or not src.startswith('/') or src.startswith('//') or any(value in src for value in ('..', '\\', '?', '#', ':', '%')):
            raise ValueError('LOCAL_PREVIEW_MEDIA_UNAVAILABLE')
        raw = self._read(app + '/public' + src)
        if not raw or len(raw) > 8 * 1024 * 1024:
            raise ValueError('PREVIEW_MEDIA_EXCEEDS_8MIB')
        suffix = Path(src).suffix.lower()
        allowed = {'.wav': ('audio/wav', raw[:4] == b'RIFF' and raw[8:12] == b'WAVE'),
            '.mp3': ('audio/mpeg', raw[:3] == b'ID3' or len(raw) > 1 and raw[0] == 255 and raw[1] & 224 == 224),
            '.ogg': ('audio/ogg', raw[:4] == b'OggS'), '.png': ('image/png', raw[:8] == b'\x89PNG\r\n\x1a\n'),
            '.jpg': ('image/jpeg', raw[:3] == b'\xff\xd8\xff'), '.jpeg': ('image/jpeg', raw[:3] == b'\xff\xd8\xff'),
            '.webp': ('image/webp', raw[:4] == b'RIFF' and raw[8:12] == b'WEBP'), '.gif': ('image/gif', raw[:6] in {b'GIF87a', b'GIF89a'})}
        mime, valid = allowed[suffix]
        if not valid:
            raise ValueError('PREVIEW_MEDIA_SIGNATURE_MISMATCH')
        return raw, mime
