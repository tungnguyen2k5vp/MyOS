"""Documented deep links only; Knowledge retains its own authentication and data."""
from pathlib import Path


def knowledge_capabilities(workspace: Path) -> dict:
    root = Path(workspace) / "AI Knowledge Assistant"
    available = (root / "server/Search.cs").is_file() and (root / "web/src/ContentSearch.tsx").is_file()
    return {"source_system": "knowledge-assistant", "root": str(root), "present": available,
        "capabilities": ["open_app", "content_search_in_app"] if available else [],
        "route_fragment": "#library", "authentication": "Application-owned login; no session copying or proxy",
        "health": {"status": "not_checked", "observed_at": None},
        "api_documentation": {"search": "GET /api/knowledge/search?query=...&scope=<document-id>&limit=50",
            "scope": "Own active document versions only; maximum12 configured scopes,50 results; no provider required",
            "original": "GET /api/knowledge/documents/{id}/versions/{version}/original (own app session)"},
        "counts": None, "limitation": "No authenticated app data is read by TungOS; file presence is not readiness"}
