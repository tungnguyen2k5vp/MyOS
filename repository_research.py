"""Local research annotations over existing GitHub radar/cache observations; never fetch or execute."""
import base64
import json
from urllib.parse import quote

from core import clean_remote, now
from developer_review import bounded, scrub

RECOMMENDATIONS = {"equivalent_exists", "improve_existing", "integrate", "reference_only", "needs_review", "not_suitable"}


class ResearchConflict(ValueError):
    pass


class RepositoryResearch:
    def __init__(self, registry, operations):
        self.registry, self.operations = registry, operations
        with registry.db() as db:
            db.execute("CREATE TABLE IF NOT EXISTS repository_research(id TEXT PRIMARY KEY, metadata TEXT NOT NULL)")

    def list(self):
        with self.registry.db() as db:
            annotations = {row[0]: json.loads(row[1]) for row in db.execute("SELECT id,metadata FROM repository_research")}
        return [{"id": repo["id"], "url": repo["url"], "repo": repo["repo"], "observation_status": repo.get("status", "not_checked"),
            "research": annotations.get(repo["id"], {"revision": 0, "collections": [], "tags": [], "favorite": False, "watchlist": False, "notes": ""})} for repo in self.operations.radar_list()]

    def save(self, identity, body):
        self.operations._object("radar", identity)
        if not isinstance(body, dict) or type(body.get("revision", 0)) is not int:
            raise ValueError("Research cần revision hiện tại.")
        item = {"id": identity}
        for field in ("collections", "tags"):
            values = body.get(field, [])
            if not isinstance(values, list) or len(values) > 20:
                raise ValueError(field + " tối đa 20 nhãn.")
            item[field] = list(dict.fromkeys(bounded(v, 80, field).strip() for v in values if isinstance(v, str) and v.strip()))
            if len(item[field]) != len(values):
                raise ValueError(field + " không nhận nhãn rỗng/trùng/không phải text.")
        for field in ("favorite", "watchlist"):
            if type(body.get(field, False)) is not bool:
                raise ValueError(field + " phải là boolean.")
            item[field] = body.get(field, False)
        for field in ("notes", "purpose", "evidence", "risks", "plan", "tests", "classification"):
            item[field] = bounded(body.get(field, ""), 12000 if field in {"notes", "evidence", "plan"} else 4000, field)
        item["recommendation"] = body.get("recommendation", "needs_review")
        if not isinstance(item["recommendation"], str) or item["recommendation"] not in RECOMMENDATIONS:
            raise ValueError("Kết luận research không hợp lệ.")
        if item["recommendation"] != "needs_review" and not item["evidence"].strip():
            raise ValueError("Kết luận cần lý do và bằng chứng; không suy diễn từ số sao.")
        project_id = body.get("project_id")
        if project_id is not None and (not isinstance(project_id, str) or len(project_id) > 100):
            raise ValueError("Project reference không hợp lệ.")
        item["project_id"] = self.registry.project(project_id)["id"] if project_id else None
        with self.registry.db() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT metadata FROM repository_research WHERE id=?", (identity,)).fetchone()
            previous = json.loads(row[0]) if row else {"revision": 0}
            if previous["revision"] != body.get("revision", 0):
                raise ResearchConflict("Research đã đổi; tải lại trước khi lưu để không mất ghi chú.")
            item.update(revision=previous["revision"] + 1, updated_at=now())
            db.execute("INSERT INTO repository_research VALUES(?,?) ON CONFLICT(id) DO UPDATE SET metadata=excluded.metadata", (identity, json.dumps(item, ensure_ascii=False)))
        return item

    def compare(self, identities):
        if not isinstance(identities, list) or not 1 <= len(identities) <= 6 or any(not isinstance(i, str) for i in identities) or len(set(identities)) != len(identities):
            raise ValueError("Chọn 1–6 repository riêng biệt.")
        projects, annotations = self.registry.projects(), {row["id"]: row["research"] for row in self.list()}
        # Read retained cache only: calling github_analyze here would perform network requests.
        cache = {row["path"]: row for row in self.operations._list("github_cache")}
        items = []
        for identity in identities:
            repo = self.operations._object("radar", identity)
            prefix = "/repos/" + quote(repo["owner"], safe="") + "/" + quote(repo["repo"], safe="")
            observed = cache.get(prefix, {})
            raw = observed.get("data") if isinstance(observed.get("data"), dict) else repo.get("metadata") or {}
            metadata = self.operations._repository_metadata(raw)
            readme_cache = cache.get(prefix + "/readme", {})
            readme = readme_cache.get("data") or {}
            readme_text = ""
            if isinstance(readme, dict) and readme.get("encoding") == "base64" and isinstance(readme.get("content"), str) and len(readme["content"]) <= 180000:
                try:
                    readme_text = scrub(base64.b64decode(readme["content"], validate=False)[:65536].decode("utf-8", errors="replace"))
                except (ValueError, TypeError):
                    pass
            tree = cache.get(prefix + "/contents", {})
            files = [r["name"] for r in tree.get("data", [])[:1000] if isinstance(r, dict) and isinstance(r.get("name"), str)] if isinstance(tree.get("data"), list) else []
            canonical = clean_remote(repo["url"]).casefold()
            matches = [{"project_id": p["id"], "name": p["name"], "evidence": "Registered origin exactly matches " + repo["url"]} for p in projects if clean_remote(p.get("remote", "")).casefold() == canonical]
            manifests = [f for f in files if f in {"package.json", "pyproject.toml", "requirements.txt", "go.mod", "Cargo.toml", "pom.xml"} or f.endswith(".csproj")]
            releases = cache.get(prefix + "/releases/latest", {})
            release = releases.get("data") if isinstance(releases.get("data"), dict) else {}
            snapshots = [s for s in repo.get("snapshots", []) if isinstance(s, dict) and type(s.get("stars")) is int and isinstance(s.get("observed_at"), str)]
            growth = {"stars": snapshots[-1]["stars"] - snapshots[0]["stars"], "from": snapshots[0]["observed_at"], "to": snapshots[-1]["observed_at"]} if len(snapshots) > 1 and snapshots[-1]["observed_at"] > snapshots[0]["observed_at"] else None
            annotation = annotations[identity]
            items.append({"id": identity, "url": repo["url"], "metadata": metadata, "metadata_timestamp": observed.get("checked_at") or repo.get("checked_at"),
                "metadata_status": observed.get("status") or repo.get("status", "UNAVAILABLE"), "readme": {"text": readme_text, "status": readme_cache.get("status", "UNAVAILABLE"), "checked_at": readme_cache.get("checked_at"), "scope": "Bounded retained README; not a security audit."},
                "root_manifests": manifests, "root_observed_at": tree.get("checked_at"), "runtime_requirement": "UNAVAILABLE: root manifest presence does not establish runtime versions",
                "test_evidence": "UNAVAILABLE: no execution results imported", "release": {"tag": release.get("tag_name"), "published_at": release.get("published_at"), "status": releases.get("status", "UNAVAILABLE")},
                "local_matches": matches, "growth": growth, "research": annotation,
                "reuse": {"recommendation": annotation.get("recommendation", "needs_review"), "evidence": annotation.get("evidence", "") or ("Exact local origin match; review existing project before installing another copy." if matches else "No verified overlap analysis supplied; inspect relevant local capabilities before recommending installation.")}})
        return {"items": items, "scope": "Existing radar/cache observations and user annotations only. Stars are not quality/safety. No requests, clones, installs or code execution."}

    def export(self, identities):
        result = self.compare(identities)
        sections = ["# Repository research", "Exported: " + now(), result["scope"]]
        for item in result["items"]:
            r, m = item["research"], item["metadata"]
            sections += ["\n## " + item["url"], "Metadata timestamp: " + str(item["metadata_timestamp"] or "UNAVAILABLE"),
                "\n```json\n" + scrub(json.dumps(m, ensure_ascii=False, indent=2)).replace("```", "` ` `") + "\n```",
                "Purpose: " + scrub(r.get("purpose", "") or "UNAVAILABLE"), "Use case: " + scrub(r.get("classification", "") or "Needs review"),
                "Evidence: " + scrub(r.get("evidence", "") or item["reuse"]["evidence"]),
                "License: " + scrub(json.dumps(m.get("license"), ensure_ascii=False)) + "; metadata only, review terms before reuse.",
                "Relevant local projects: " + ", ".join(p["name"] for p in item["local_matches"]),
                "Root manifests observed: " + (", ".join(item["root_manifests"]) or "UNAVAILABLE"),
                "Runtime requirement: " + item["runtime_requirement"],
                "Release observation: " + json.dumps(item["release"], ensure_ascii=False),
                "Growth between retained observations: " + json.dumps(item["growth"], ensure_ascii=False),
                "README evidence (bounded, untrusted source text):\n\n````\n" + item["readme"]["text"][:4000].replace("````", "` ` ` `") + "\n````",
                "Recommendation: " + item["reuse"]["recommendation"], "Risks: " + scrub(r.get("risks", "") or "UNAVAILABLE; metadata review is not a security audit."),
                "Implementation plan: " + scrub(r.get("plan", "") or "Review existing overlap, license and isolated tests before installing."),
                "Tests: " + scrub(r.get("tests", "") or item["test_evidence"]), "Notes: " + scrub(r.get("notes", "")),
                "\n### Codex prompt\nRead applicable AGENTS.md, preserve local changes and user data. Compare existing local capabilities with the timestamped repository evidence above. Do not clone/install/execute without explicit scope; propose and verify the smallest reuse change. Do not infer safety from stars."]
        return {"markdown": "\n\n".join(sections), "items": [i["id"] for i in result["items"]]}
