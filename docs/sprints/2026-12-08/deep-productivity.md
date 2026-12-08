# Productivity create-only transfer — 2026-12-08

Added bounded JSON export/import preview and transactional create-only import using the existing Registry productivity schema. Export and preview do not write data or create tables. Existing local notes/prompts/tasks/bookmarks/snippets are never overwritten by import. No main runtime import was performed.

## Module contract

`ProductivityTransfer(registry)` in `productivity_transfer.py` has no constructor side effects:

- `export(kind=None,query='')`: JSON-compatible pack, with existing kind/query filters.
- `markdown(kind=None,query='')`: plain Markdown text for note/project_note/prompt only; use JSON for other kinds. No Markdown parser/import or HTML renderer was added.
- `preview(pack)`: validate the entire pack and return `preview_hash`, `items`, `counts` and `blocked`.
- `apply(pack,expected_preview_hash)`: recompute preview under an immediate write transaction, refuse stale/conflicting input, create only new local records and return a persistent receipt.

The coordinator owns authenticated API/UI routes and download/handoff. A pack is limited to60KiB (61,440 bytes), leaving room for the existing65,536-byte HTTP JSON envelope and preview hash, with at most50 items:

```text
format: tungos-productivity
schemaVersion: 1
exported_at: ISO timestamp with timezone
limited: boolean
items:
  id, version, created_at, updated_at
  kind, title, content, url, project_id, tags, favorite, done
  content_hash
```

Each item has ALL supported existing fields; unknown fields (including credential fields) are refused. IDs must be canonical UUIDs; version must be a positive integer, not boolean. Timestamps require offsets and updated_at must not precede created_at. Content hashes are SHA-256 of compact recursively key-sorted UTF-8 JSON for the eight normalized data fields (`kind/title/content/url/project_id/tags/favorite/done`), excluding source identity/version/timestamps.

Export returns at most50 rows from the existing bounded500-row query window and sets `limited` when either ceiling truncates scope. It does not silently truncate an item's content to fit the file size; a too-large selection is refused so the user can filter it. Exported records pass the same trust-boundary checks as imported records. Markdown is a plain download representation, not a roundtrip import format.

## Shared validation and provenance

Existing `Registry.productivity_save` validation was factored into pure `core.validate_productivity(body,previous=None,project_lookup=None)`. Save still performs the same normalization and version-history transaction; existing valid input behavior is preserved. Expected versions now explicitly reject booleans, and URLs validate malformed/out-of-range ports and Unicode control/format characters. Transfer supplies a read-only project lookup and rejects credential-shaped URL/tag data in addition to the existing title/content credential check. Project references must already exist locally; project remapping is not guessed.

Preview compares canonical normalized content and the immutable source version:

- Existing local ID + matching version/content → SKIP.
- Existing local ID with any changed version/content → CONFLICT; no overwrite.
- Previously imported external ID with the same source version/hash and unchanged mapped local version/content → SKIP.
- A changed source binding or edited mapped local record → CONFLICT, preserving the local revision.
- Unknown external ID → CREATE with a NEW local UUID and local version1. Source ID/version/timestamps/hash remain in its receipt; the imported ID is never impersonated as a locally authored identity.

Any conflict blocks the entire pack. The preview hash binds normalized input, decisions and relevant local row count. Apply recomputes under BEGIN IMMEDIATE, so a new local record, version/content change or changed binding cannot silently invalidate a preview. Imported rows, productivity_versions, external-ID links and receipt commit together. Late SQLite failures roll back all of them, including newly created transfer tables.

Persistent metadata uses two small tables created only inside a successful apply transaction: `productivity_import_links` and `productivity_transfer_receipts`. Existing productivity/history schemas are unchanged. The transfer ceiling is500 local records and500 receipt events; no old records or receipts are removed to make room. Identical pack replay returns the original receipt with `replayed:true` and adds no duplicate row/history/receipt.

## Verification

`python -X utf8 -B tests/check_productivity_transfer.py` passed. [Result](../../../tests/artifacts/productivity-transfer-953be4eeff624a3bbd4ec0689b2bd711/result.json) and every fixture remain retained in one bounded root. It verifies:

- UTF-8 notes/prompts export and Markdown export; source/target database hashes unchanged by export and preview, including schema.
- Full supported field roundtrip, new local IDs, source provenance links, one initial version per imported record, reopening and identical replay without duplicates.
- Edited local record conflict blocks the whole pack without overwriting its revision/history.
- Twelve invalid-pack cases: credentials, boolean source version/favorite, credential URL, invalid URL port/control, unsupported credential field, bad hash, missing project, duplicate IDs, item cap and byte cap. None changed storage.
- A changed local state invalidates the preview before any import.
- A retained SQLite trigger aborts the SECOND create after the first was inserted; the complete transaction rolls back records/history/links/receipt/table creation. No cleanup hides the failure fixture.
- A500-record target refuses additional creates before writing; boolean expected_version is rejected by ordinary save.

`python -X utf8 -B tests/check_api_education.py` regression passed after shared validation extraction; retained `api-education-26a6ff81300b447ea240f2f050fcd4d6`.

This implements explicit create-only local transfer. It does not merge edited notes, overwrite existing IDs, import arbitrary filesystem paths, parse Markdown, share browser credentials or synchronize app-owned documents/JD. Conflict resolution/remapping and richer prompt/task metadata remain separately scoped work.
