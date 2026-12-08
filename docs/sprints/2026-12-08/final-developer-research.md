# F7/F8 — Developer review and repository research

Implemented `developer_review.py` and `repository_research.py` as small stdlib modules over existing Registry, Runner, GitHub radar and retained cache. No core/server/web changes were made by this agent; route/UI integration belongs to the coordinating agent. No clone, package install, shell command, build or remote request is performed by either module.

## Reuse decision

Repomix discovery checked installed command resolution, the npm command directory, immediate workspace package manifests and a bounded manifest-name search. No installed command or shallow project dependency was found. This is scoped discovery, not a claim that no nested copy exists anywhere. An external command would require new command/write/secret boundaries; the implemented basic Markdown pack uses native Python file reads instead. Existing `Registry.context` remains unchanged. Existing Runner history and Operations radar/cache are reused instead of creating substitute execution or GitHub fetch engines.

## Context pack

`DeveloperReview(registry, runner).context_preview(project_id, body)` accepts a purpose (`continue`, `bug`, `feature`, `refactor`, `security`, `ui`, `testing`, `release`) and 1–40 relative selected files. Preview returns each path, bytes, SHA256 and redaction indicator. Applicable in-project AGENTS.md files are added visibly to preview. `context_export` requires the identical preview manifest and rechecks content; changed files require another preview. Markdown includes registry overview/stack, timestamped Git observation, selected file tree/source, known issues, checkpoint, backlog, acceptance criteria and suggested safe implementation steps. README/tests/backlog can be selected as files; no unselected application content is read/exported.

Limits: 128 KiB/file, 1 MiB total, UTF-8 text allowlist. Traversal, absolute paths, Windows ADS/backslashes, private chat/history/session directories, .env, credential/private-key names, links/junctions, hardlinks, binary files and generated/data directories are refused. Windows verifies the final opened handle stays inside the project. Pre/post inode/stat checks catch replacement during reads. Common secret assignments, private key blocks, known provider tokens, JWTs and AWS access-key signatures are redacted. This is conservative pattern redaction, not a proof that arbitrary selected source contains no sensitive information; preview explicitly instructs review before sharing. Pack text is returned to the client, not persisted or sent to AI. Source/comment instructions are labeled untrusted in the generated prompt.

## Quality and API documentation

`quality(project_id)` returns observed build/test/lint/typecheck runs and run IDs/status/timestamps/exit codes. No matching retained run yields `NOT_RUN`; history scope is the existing Runner's most recent 200 runs. Runtime health and Git retain their existing evidence; documentation/test configuration are file-presence observations only. Coverage and vulnerability results are `UNAVAILABLE`, with no invented scores.

OpenAPI registration accepts one bounded selected local JSON document, OpenAPI 3 or Swagger 2, with at most 200 method/path entries, 100 retained documents per project and 1000 total, checked under an immediate transaction. Endpoint summaries, declared authentication and bounded schema property/type/ref summaries are stored in `api_documents`; examples/default values are not copied. Original source path/hash are retained. No document URL is fetched. `openapi_document` rechecks path/hash and returns scrubbed source text for the coordinating UI to display. Source URLs omit query/fragment. A probe is allowed only for an unchanged document's declared GET at `/health`, `/health/ready`, `/api/health`, or `/api/health/ready`, on the project's configured loopback URL. It uses no custom auth/header/query, follows no redirects and discards response content; only status/time are returned. Arbitrary GET paths and all mutations remain refused. HTTP readiness alone does not establish application/schema readiness.

`ports()` checks only deduplicated registered application URL ports (at most 64), by a TCP connect to 127.0.0.1 with 0.2-second timeout. It sends no HTTP content and does not scan arbitrary ports or infer process ownership. Legacy runner entries missing a usable project_root are skipped by quality reporting.

## Repository research

`RepositoryResearch(registry, operations)` adds local metadata annotations keyed by existing radar ID: collections, tags, favorite, watchlist, notes, purpose, classification, local project, recommendation, evidence, risks, implementation plan and tests. Optimistic revision plus a SQLite immediate transaction prevents stale edits overwriting newer notes (`ResearchConflict`, map to HTTP 409). A substantive recommendation requires evidence; absent review remains `needs_review`.

Comparison supports 1–6 repos from existing radar/cache only. It presents timestamped stars/forks/license/language/activity, bounded retained README, observed root manifests, cached release metadata and exact registered Git-origin local matches. Runtime version/test execution remain unavailable where no real observation exists. Stars never imply quality or security. Growth is calculated only between at least two differently timed retained snapshots; no observations are invented. Markdown export includes metadata timestamps, purpose, evidence, license caveat, local match, root/runtime/release/growth observations, bounded untrusted README evidence, recommendation, risks/plan/tests/notes and a Codex prompt. This is research evidence, not a security audit.

## Verification and remaining scope

`python -X utf8 -B tests/check_developer_review.py` PASS; final hardened retained fixture `tests/artifacts/developer-review-b671e278ac8c4d4e9470964d825a0840/result.json`. Windows junction fixture creation and refusal passed; native symlink creation was unavailable (`symlink_test=false`), so that specific creation-based check remains unverified. Hardlink and known chat-history filename refusal passed. Earlier hardening fixtures are retained too.

`python -X utf8 -B tests/check_repository_research.py` PASS; final retained fixture `tests/artifacts/research-d5d25e3b35ef4840a7990a1d885f6a13/result.json` and `research.md`.

Developer checks cover preview/export, automatic AGENTS inclusion, secret redaction, changed-file refusal, hardlink/traversal/ADS/private/binary/size boundaries, observed failure versus NOT_RUN, OpenAPI schema/auth display, persisted registration and a fake transport proving only one allowed GET with no credentials/redirect following. Symlink check runs when the host permits creation; inspect `symlink_test` in the result for the exact run. Research checks cover persistence, stale-write refusal, input validation, comparison, absent evidence, exact local match, redaction, annotation evidence requirement, one-snapshot no-growth and two-snapshot difference. GitHub transports throw if called; both suites use synthetic retained fixtures and execute no repository code.

| Requirement | Status at module handoff |
| --- | --- |
| F7 selected context preview/export boundaries | DONE_VERIFIED at module level |
| F7 real runner history/NOT_RUN quality | DONE_VERIFIED at module level; fixture observations, not new real project build results |
| F7 API document registration/fixed safe GET policy | DONE_VERIFIED at module level; fake transport, no live app probe claimed |
| F8 local collections/tags/favorites/notes/watchlist | DONE_VERIFIED at module level |
| F8 comparison/recommendation/export/local match/growth | DONE_VERIFIED against synthetic cache observations |
| API route/CSRF/UI/desktop/mobile integration | IMPLEMENTED_NOT_VERIFIED by this agent; coordinating agent owns integration and rendered verification |
| Provider-generated recommendation or exhaustive source audit | Not required; unavailable evidence remains explicit |

No main runtime state, personal grants or app-owned source content was changed by these checks. All fixtures remain; no cleanup/deletion ran.
