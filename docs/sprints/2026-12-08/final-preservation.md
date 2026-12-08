# Final preservation audit

Read-only observation: 2026-12-08T04:31:34.496808+00:00. Evidence: [JSON](../../../../_tungos_audit-20261208/final-preservation-b09c48bcb7804a69a51139abcab638ae.json). Main SQLite opened with `mode=ro`; no Registry constructor, rescan, DB writes, service starts/stops, cleanup or production edits.

Main runtime port 15173, PID 22624, instance `4aa73587551c40e48bdbe9711032e670`; public health returned up with matching instance. All 25 project IDs and 387 Education IDs match the 03:21 UTC baseline. Full Education row SHA256 matches exactly: `51bf1547d4ed2bc4f0cee765d22a895a97d3d990adbe28abde0146f08a455bb4`. Canonicalization uses alphabetically sorted columns, ID row order, JSON arrays with ensure_ascii=False and default separators.

Preserved states: 287 NEEDS_REVIEW, 100 BLOCKED_RIGHTS, zero reviews, zero receipts, zero Core integration grants; 18 notifications, one schedule, zero enabled schedules. Both original EnglishFlow and MandarinZone content files and their license evidence match all four retained SHA256 values.

Fresh Git observations cover all 25 registered roots, with 15 dirty roots; the stored registry snapshot remains a separate historical observation (13 dirty in the baseline). The JSON retains both. Against the older Dec 7 inventory, no additional tracked-deletion lines appear in available captured changes. This is a bounded comparison, not a blanket no-deletion claim: EnglishFlow and HocTiengTrungApp statuses are truncated by core.git_state; some roots lack that inventory baseline, and legitimate implementation work changed other statuses. Existing dirty edits were not altered by this audit.

Metadata-only artifact estimate across six explicit roots:

| Root | Logical bytes | Created since cutoff | Modified since cutoff |
|---|---:|---:|---:|
| .tungos-test | 154678767 | 11643919 | 20479743 |
| TungOS\tests\artifacts | 1753332560 | 1203944021 | 336738903 |
| TungOS\.impeccable\review | 35017743 | 5131748 | 5131748 |
| .tungos-data\backups | 16262126 | 6108686 | 6108686 |
| _tungos_audit-20261207 | 25599308 | 0 | 0 |
| _tungos_audit-20261208 | 215005 | 35032 | 35032 |

Totals: 1,985,105,509 logical bytes; 1,226,863,406 created-window bytes; 368,494,112 modified-window bytes. Cutoff: 2026-12-08T02:50:00Z (09:50 local). The two windows overlap and must not be added. Two newly restored SQL MDF files are included at 75,497,472 bytes each (150,994,944 total), with exact paths in JSON. Old reused PostgreSQL files count as new only when their own creation timestamps meet the cutoff.

This is a timestamp-based logical estimate, not allocated, reclaimable, or proven sprint-exclusive storage. Symlinks/junctions are skipped and file identities deduplicated globally. No scan errors occurred. Concurrent fixture writers may change sizes after observation; the report itself was written after the scan. No artifacts were deleted.

Known build exception remains explicit: an earlier Knowledge Vite build used the default bundled config loader despite isolated output. It may create/delete `.vite-temp`; no before-temp/dist hash baseline exists, so blanket no-delete compliance cannot be claimed. See [incident](../2026-12-07/knowledge-build-incident.md) and [addendum](deep-knowledge.md). This audit did not repair or clean it.
