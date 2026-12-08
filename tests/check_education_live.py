"""Live HTTP against source-app importer in a NEW retained SQLite fixture."""
import json
import os
import secrets
import subprocess
import sys
import uuid
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from education import Education

root = Path(__file__).resolve().parents[2]
artifact = Path(__file__).parent / "artifacts" / ("education-live-" + uuid.uuid4().hex)
artifact.mkdir(parents=True)
data = artifact / "core"
data.mkdir()
token = secrets.token_hex(32)
process = subprocess.Popen(["node", str(Path(__file__).with_name("education_target.mjs")), str(root / "LuyenThiHSK"), str(artifact / "target")], env={**os.environ, "EDUCATION_FIXTURE_TOKEN": token}, stdout=subprocess.PIPE, stderr=(artifact / "target.log").open("w", encoding="utf8"), text=True, encoding="utf8")
try:
    startup = json.loads(process.stdout.readline())
    os.environ["TUNGOS_HSK_URL"] = "http://127.0.0.1:" + str(startup["port"])
    os.environ["TUNGOS_HSK_ADMIN_TOKEN"] = token
    edu = Education(data, root)
    source = edu.register_source({"catalog_id": "hsk-original-sample"})
    batch = edu.stage(source["id"])
    item = next(i for i in batch["items"] if i["payload"]["question"]["id"] == "hskbank-original-1-01")
    edu.review(item["id"], {"expected_hash": item["hash"], "decision": "APPROVED", "reviewer": "TECHNICAL TEST ONLY", "note": "Isolated fixture approval simulation; no real specialist review claimed.", "answer_verified": True, "rights_verified": True})
    export = edu.export({"target": "luyen-hsk", "item_ids": [item["id"]], "dry_run": False})
    preview = edu.import_target({"export_id": export["id"]})
    assert preview["changes"][0]["action"] == "INSERT"
    result = edu.import_target({"export_id": export["id"], "dry_run": False, "expected_preview_hash": preview["preview_hash"]})
    assert result["applied"]
    second = edu.import_target({"export_id": export["id"]})
    assert second["changes"][0]["action"] == "LINK_IDENTICAL"
    again = edu.import_target({"export_id": export["id"], "dry_run": False, "expected_preview_hash": second["preview_hash"]})
    assert again["applied"]
    actual = edu._target_request("admin/questions/export")
    assert len(actual["questions"]) == 1 and actual["questions"][0]["reviewStatus"] == "NEEDS_REVIEW"
    edited = {**item["payload"]["question"], "explanation": "ISOLATED TARGET MANUAL EDIT"}
    edu._target_request("admin/questions/" + item["external_id"], "PATCH", {"expectedRevision": 1, "question": edited})
    conflict = edu.import_target({"export_id": export["id"]})
    assert conflict["blocked"] and conflict["conflicts"][0]["reason"] == "TARGET_MANUAL_OR_UNMANAGED_CHANGE"
    report = {"live_source_app_service": "PASSED", "fixture": True, "seed": False, "inserted": 1, "after_replay": 1, "manual_conflict": True, "target_review": "NEEDS_REVIEW", "real_human_review": "NOT_VERIFIED", "startup": startup, "artifact": str(artifact)}
    (artifact / "result.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
finally:
    # Exact Popen handle created here; no name/port/PID lookup and no cleanup.
    process.terminate()
    process.wait(timeout=10)
