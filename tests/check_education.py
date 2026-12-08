"""Retained fixture checks. No cleanup, app DB access or external network."""
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from education import Education
from education_store import digest, dump

root = Path(__file__).resolve().parents[2]
artifacts = Path(__file__).parent / "artifacts" / ("education-" + uuid.uuid4().hex)
artifacts.mkdir(parents=True)
data = artifacts / "data"
data.mkdir()
edu = Education(data, root)
source = edu.register_source({"catalog_id": "englishflow-ielts"})
assert source["question_count"] == 287 and source["commercialAllowed"]
batch = edu.stage(source["id"])
assert len(batch["items"]) == 287
assert edu.stage(source["id"])["replayed"]
roof = [item for item in batch["items"] if item["payload"]["exam"]["id"] == "reading-roof"]
assert len(roof) == 6 and all(item["status"] == "NEEDS_REVIEW" for item in roof)
assert edu.export({"target": "englishflow", "item_ids": [i["id"] for i in roof]})["blocked"]
# Explicit technical review simulation in this isolated test database only.
def approve(store, item):
    return store.review(item["id"], {"expected_hash": item["hash"], "decision": "APPROVED", "reviewer": "TEST FIXTURE ONLY", "note": "Technical review simulation; no real specialist approval asserted.", "answer_verified": True, "rights_verified": True})
for item in roof:
    approve(edu, item)
assert edu.export({"target": "englishflow", "item_ids": [roof[0]["id"]]})["reason"].startswith("INCOMPLETE_EXAM")
selection = {"target": "englishflow", "item_ids": [item["id"] for item in roof], "dry_run": False}
first = edu.export(selection)
assert edu.export(selection)["replayed"]
exported = json.loads(Path(first["path"]).read_text(encoding="utf8"))
assert len(exported["tests"][0]["sections"][0]["questions"]) == 6
assert exported["tests"][0]["sections"][0]["passage"] == roof[0]["payload"]["passage"]
assert not edu.import_target({"export_id": first["id"]})["applied"]
edited = edu.edit(roof[0]["id"], {"expected_hash": roof[0]["hash"], "question": {**roof[0]["payload"]["question"], "explanation": "TECHNICAL FIXTURE REVISION"}})
assert edited["status"] == "NEEDS_REVIEW" and edited["id"] != roof[0]["id"]
try:
    edu.review(edited["id"], {"expected_hash": roof[0]["hash"]})
    raise AssertionError("stale review allowed")
except ValueError as error:
    assert str(error) == "REVIEW_VERSION_CONFLICT"
nc = edu.register_source({"catalog_id": "mandarin-zone-01"})
nc_batch = edu.stage(nc["id"])
assert all(item["status"] == "BLOCKED_RIGHTS" for item in nc_batch["items"])
assert Education(data, root).source(source["id"])["version_id"] == source["version_id"]
try:
    edu.register_source({"catalog_id": "../../.env"})
    raise AssertionError("unregistered path accepted")
except ValueError:
    pass

# Copy a known authored source into a NEW isolated workspace to test versioning.
copy_root = artifacts / "workspace"
for relative in ["EnglishFlow/public/content/ielts-tests.json", "EnglishFlow/docs/data-sources-and-licenses.md"]:
    dest = copy_root / relative
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes((root / relative).read_bytes())
copy_data = artifacts / "version-data"
copy_data.mkdir()
versioned = Education(copy_data, copy_root)
old = versioned.register_source({"catalog_id": "englishflow-ielts"})
old_items = versioned.stage(old["id"])["items"]
old_roof = [i for i in old_items if i["payload"]["exam"]["id"] == "reading-roof"]
for item in old_roof:
    approve(versioned, item)
file = copy_root / "EnglishFlow/public/content/ielts-tests.json"
value = json.loads(file.read_text(encoding="utf8"))
value["tests"][0]["note"] += " ISOLATED VERSION TEST"
file.write_text(dump(value), encoding="utf8")
new = versioned.register_source({"catalog_id": "englishflow-ielts"})
assert new["versions"] == 2 and new["version_id"] != old["version_id"]
assert versioned.export({"target": "englishflow", "item_ids": [i["id"] for i in old_roof]})["blocked"]

hsk = edu.register_source({"catalog_id": "hsk-original-sample"})
hsk_batch = edu.stage(hsk["id"])
assert len(hsk_batch["items"]) == 32
hsk_item = next(item for item in hsk_batch["items"] if item["payload"]["question"]["id"] == "hskbank-original-1-01")
assert not hsk_item["errors"] and hsk_item["payload"]["fixture"]
listening = next(item for item in hsk_batch["items"] if item["payload"]["media"])
damaged = {**listening["payload"]["question"], "audio": {**listening["payload"]["question"]["audio"], "sha256": "0" * 64}}
bad_media = edu.edit(listening["id"], {"expected_hash": listening["hash"], "question": damaged})
assert bad_media["status"] == "QUARANTINED" and any("CHECKSUM" in message or "audio" in message for message in bad_media["errors"])
approve(edu, hsk_item)
hx = edu.export({"target": "luyen-hsk", "item_ids": [hsk_item["id"]], "dry_run": False})

# Adapter contract fixture: not a live target integration claim.
target_rows = {}
def fake_target(route, method="GET", body=None):
    if route == "admin/questions/export":
        return {"batches": [{"questions": list(target_rows.values())}], "questions": [{**q, "revision": 1} for q in target_rows.values()]}
    if route == "admin/questions/import":
        target_rows[body["questions"][0]["id"]] = body["questions"][0]
        return {"accepted": 1}
    raise AssertionError(route)
edu._target_request = fake_target
preview = edu.import_target({"export_id": hx["id"]})
assert preview["changes"][0]["action"] == "INSERT"
receipt = edu.import_target({"export_id": hx["id"], "dry_run": False, "expected_preview_hash": preview["preview_hash"]})
assert receipt["applied"] and len(target_rows) == 1
again = edu.import_target({"export_id": hx["id"]})
assert again["changes"][0]["action"] == "LINK_IDENTICAL"
key = hsk_item["external_id"]
target_rows[key] = {**target_rows[key], "explanation": "MANUAL TARGET EDIT"}
conflict = edu.import_target({"export_id": hx["id"]})
assert conflict["blocked"] and conflict["conflicts"][0]["reason"] == "TARGET_MANUAL_OR_UNMANAGED_CHANGE"
summary = {"functional": "PASSED", "real_human_review": "NOT_VERIFIED", "target_transport": "explicit contract fixture, not live", "source_questions": 287, "hsk_fixture_questions": 32, "nc_quarantined": len(nc_batch["items"]), "artifacts": str(artifacts)}
(artifacts / "result.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
print(json.dumps(summary, ensure_ascii=False, indent=2))
