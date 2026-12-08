"""Offline research persistence/observations; no GitHub request or repository code execution."""
import base64
import json
from pathlib import Path
import sys
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from core import Registry, discover
from operations import Operations
from repository_research import RepositoryResearch, ResearchConflict

base = Path(__file__).parent / "artifacts" / ("research-" + uuid4().hex)
root = base / "workspace" / "sample"
root.mkdir(parents=True)
(root / "package.json").write_text('{"name":"sample"}', encoding="utf-8")
registry = Registry(base / "data", base / "workspace")
registry.register(discover(base / "workspace"))
project = registry.projects()[0]
project["remote"] = "https://github.com/example/sample.git"
registry.save_project(project)
operations = Operations(registry)
operations._github_request = lambda *args: (_ for _ in ()).throw(AssertionError("Unexpected remote call"))
operations._github = operations._github_request
repo = operations.radar_add("https://github.com/example/sample")
other = operations.radar_add("https://github.com/example/other")
repo.update(metadata={"full_name": "example/sample", "stargazers_count": 10, "forks_count": 2, "language": "Python", "license": {"spdx_id": "MIT"}}, checked_at="2026-12-08T00:00:00+00:00", snapshots=[{"observed_at": "2026-12-08T00:00:00+00:00", "stars": 10}])
registry.save_object("radar", repo)
operations._save("github_cache", {"id": "readme-fixture", "path": "/repos/example/sample/readme", "status": "ready", "checked_at": "2026-12-08", "data": {"encoding": "base64", "content": base64.b64encode(b"# SYNTHETIC README\napi_key=sk-abcdefghijklmnopqrs").decode()}})
operations._save("github_cache", {"id": "tree-fixture", "path": "/repos/example/sample/contents", "status": "ready", "checked_at": "2026-12-08", "data": [{"name": "pyproject.toml"}]})
research = RepositoryResearch(registry, operations)
comparison = research.compare([repo["id"], other["id"]])
first, second = comparison["items"]
assert first["metadata"]["stars"] == 10 and first["growth"] is None
assert first["local_matches"][0]["project_id"] == project["id"]
assert first["root_manifests"] == ["pyproject.toml"]
assert "sk-abcdefghijklmnopqrs" not in first["readme"]["text"]
assert first["release"]["status"] == "UNAVAILABLE" and second["test_evidence"].startswith("UNAVAILABLE")
assert second["reuse"]["recommendation"] == "needs_review"
body = {"revision": 0, "collections": ["Parsers"], "tags": ["local-first"], "favorite": True, "watchlist": True,
    "notes": "SYNTHETIC research", "purpose": "Compare existing tool", "classification": "Parser reference", "recommendation": "improve_existing",
    "evidence": "Exact registered local origin matches; pyproject.toml observed at root, functionality needs source review.", "project_id": project["id"], "plan": "Review existing parser before adding dependencies", "tests": "No repo code executed"}
saved = research.save(repo["id"], body)
assert saved["revision"] == 1
try:
    research.save(repo["id"], body)
except ResearchConflict:
    pass
else:
    raise AssertionError("Stale note overwrote existing research")
assert RepositoryResearch(registry, operations).list()[1]["research"]["notes"] == "SYNTHETIC research"
for invalid in [{**body, "revision": 1, "recommendation": "integrate", "evidence": ""}, {**body, "revision": 1, "favorite": "true"}, {**body, "revision": 1, "tags": ["same", "same"]}]:
    try:
        research.save(repo["id"], invalid)
    except ValueError:
        pass
    else:
        raise AssertionError("Invalid annotation accepted")
export = research.export([repo["id"], other["id"]])
assert "Codex prompt" in export["markdown"] and "improve_existing" in export["markdown"] and "MIT" in export["markdown"]
repo["snapshots"].append({"observed_at": "2026-12-09T00:00:00+00:00", "stars": 13})
registry.save_object("radar", repo)
assert research.compare([repo["id"]])["items"][0]["growth"]["stars"] == 3
assert other["snapshots"] == []
(base / "research.md").write_text(export["markdown"], encoding="utf-8")
(base / "result.json").write_text(json.dumps({"status": "PASS", "no_network": True, "no_execution": True, "synthetic_observations": True}, indent=2), encoding="utf-8")
print("PASS repository research:", base)
