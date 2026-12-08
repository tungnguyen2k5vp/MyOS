"""Restore verified TungOS backup into a NEW directory with schedules disabled."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import re
import shutil
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import BACKUP_DATABASES, RESTORE_MARKER, database_summary


def safe_path(path):
    for candidate in [path, *path.parents]:
        if candidate.is_symlink() or candidate.is_junction():
            raise ValueError("Backup/restore paths cannot be links or junctions")
    return path


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def restore(backup, destination):
    backup = safe_path(Path(backup).absolute()).resolve(strict=True)
    destination = safe_path(Path(destination).absolute())
    if destination.exists():
        raise ValueError("Restore destination already exists; choose a NEW directory")
    manifest = safe_path(backup / "manifest.json")
    if not manifest.is_file() or manifest.stat().st_size > 131072:
        raise ValueError("A bounded backup manifest is required")
    metadata = json.loads(manifest.read_text(encoding="utf-8"))
    if not isinstance(metadata, dict) or not isinstance(metadata.get("integrity"), dict) or metadata["integrity"].get("core.sqlite3") != "ok":
        raise ValueError("Core backup has no recorded integrity check")
    version = metadata.get("schemaVersion", 1)
    if type(version) is not int or version not in {1, 2}:
        raise ValueError("Unsupported backup schema version")
    recorded = metadata.get("databases", {})
    if version == 2:
        existing = [name for name in BACKUP_DATABASES if safe_path(backup / name).is_file()]
        coordinated = metadata.get("coordinated")
        if (not isinstance(recorded, dict) or "core.sqlite3" not in recorded
                or set(recorded) != set(existing) or set(recorded) != set(metadata["integrity"])
                or not isinstance(coordinated, dict) or coordinated.get("databaseOrder") != existing):
            raise ValueError("Backup database list differs from its manifest or recorded integrity checks")
    sources, summaries = [], {}
    for name in BACKUP_DATABASES:
        source = safe_path(backup / name)
        if version == 2 and name not in recorded:
            continue
        if not source.is_file():
            if version == 2:
                raise ValueError("A manifest database is missing: " + name)
            continue
        expected = recorded.get(name)
        if version == 2 and (not isinstance(expected, dict) or expected.get("sha256") != file_hash(source) or expected.get("bytes") != source.stat().st_size):
            raise ValueError("Backup checksum/size mismatch: " + name)
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db:
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("Backup integrity check failed")
            summary = database_summary(db)
            if any(summary["referenceChecks"].values()):
                raise ValueError("Backup reference validation failed: " + name)
            if version == 2 and any(summary[key] != expected.get(key) for key in ("records", "referenceChecks")):
                raise ValueError("Backup record/reference manifest mismatch: " + name)
        sources.append((name, source))
        summaries[name] = summary
    if not any(name == "core.sqlite3" for name, _ in sources):
        raise ValueError("Core backup database is missing")
    exports = metadata.get("exports", {}) if version == 2 else {}
    files = exports.get("files", []) if isinstance(exports, dict) else None
    if not isinstance(files, list) or len(files) > 100:
        raise ValueError("Invalid education export manifest")
    export_sources, seen, total = [], set(), 0
    for item in files:
        if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not re.fullmatch(r"[a-f0-9]{64}", item["id"]) or item.get("name") != item["id"] + ".json" or item["id"] in seen:
            raise ValueError("Unsafe or duplicate education export identifier")
        seen.add(item["id"])
        source = safe_path(backup / "education-exports" / item["name"])
        if not source.is_file() or source.stat().st_size > 16 * 1024 * 1024:
            raise ValueError("Education export missing or oversized")
        total += source.stat().st_size
        if total > 64 * 1024 * 1024 or item.get("sha256") != file_hash(source) or item.get("bytes") != source.stat().st_size:
            raise ValueError("Education export checksum/size mismatch")
        raw = source.read_bytes()
        value = json.loads(raw)
        checksum = hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()
        if checksum != item.get("contentHash"):
            raise ValueError("Education export canonical hash mismatch")
        education = next((path for name, path in sources if name == "education.sqlite3"), None)
        if education is None:
            raise ValueError("Education export has no database snapshot")
        with closing(sqlite3.connect(education.as_uri() + "?mode=ro", uri=True)) as db:
            row = db.execute("SELECT hash FROM edu_exports WHERE id=?", (item["id"],)).fetchone()
        if not row or row[0] != checksum:
            raise ValueError("Education export reference mismatch")
        export_sources.append((item["name"], raw))
    # Nothing above writes to the backup or destination. Create only after all checks pass.
    destination.mkdir(parents=True, exist_ok=False)
    (destination / RESTORE_MARKER).touch(exist_ok=False)
    integrity, original_scheduler = {}, None
    for name, source in sources:
        target_path = destination / name
        if version == 2:
            with source.open("rb") as original, target_path.open("xb") as target:
                shutil.copyfileobj(original, target)
            if file_hash(target_path) != recorded[name]["sha256"]:
                raise ValueError("Backup database changed while copying: " + name)
        with closing(sqlite3.connect(target_path)) as target:
            if version == 1:
                with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as original:
                    original.backup(target)
            if database_summary(target) != summaries[name]:
                raise ValueError("Restored database differs from verified source")
            if name == "core.sqlite3":
                row = target.execute("SELECT value FROM settings WHERE key='scheduler_settings'").fetchone()
                original_scheduler = json.loads(row[0]) if row else None
                target.execute("UPDATE settings SET value=? WHERE key='data_root'", (json.dumps(str(destination.resolve())),))
                target.execute("INSERT INTO settings(key,value) VALUES('scheduler_settings',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps({"enabled": False}),))
                target.commit()
            integrity[name] = target.execute("PRAGMA integrity_check").fetchone()[0]
            if integrity[name] != "ok":
                raise ValueError("Restored database failed integrity check: " + name)
    if export_sources:
        directory = destination / "education-exports"
        directory.mkdir()
        for name, raw in export_sources:
            with (directory / name).open("xb") as stream:
                stream.write(raw)
    report = {"status": "complete", "source": str(backup), "destination": str(destination), "schemaVersion": version,
        "checksumVerified": version == 2, "integrity": integrity, "verifiedRecords": {name: summary["records"] for name, summary in summaries.items()},
        "referenceChecks": {name: summary["referenceChecks"] for name, summary in summaries.items()},
        "educationExports": len(export_sources), "secrets_restored": False,
        "scheduler": {"enabled": False, "original": original_scheduler, "reason": "Restore rehearsal: explicitly re-enable only after reviewing restored schedules."}}
    with (destination / "restore-report.json").open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, ensure_ascii=False, indent=2))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("backup", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    print(json.dumps(restore(args.backup, args.destination), ensure_ascii=False, indent=2))
