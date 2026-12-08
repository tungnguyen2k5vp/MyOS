# Knowledge owner grants — 08/12/2026

Status: **FIXTURE_INTEGRATION_VERIFIED**. No real-user grant was created. Existing user databases and source web/dist were not targeted.

## Contract

The source application owns authorization. Signed-in owners use their existing cookie session and anti-forgery token for `GET/POST /api/integrations/tungos/grants` and `POST /api/integrations/tungos/grants/{id}/revoke`.

Create body: `{capabilities:[...],expiresInHours:24}`; one to three explicit capabilities, no duplicates, 1–720 hours, maximum 20 active grants per owner. Audience is fixed server-side to `TungOS`. No permissions are selected by default in the source UI. Response `{grant,token}` returns the random 256-bit secret once. The database stores only its SHA-256 hash. Lists return `{items,audit,supportedCapabilities,audience}`, never the secret.

Capabilities:

- `knowledge.search`: lexical snippets from the granting owner's active document versions.
- `knowledge.document.metadata.read`: bounded document/collection metadata.
- `knowledge.document.source.read`: original bytes, separately authorized from metadata.

Bearer routes (no owner cookie impersonation):

- `GET /api/integrations/tungos/grant` → `{grant:{id,ownerId,audience,capabilities,createdAt,expiresAt,revokedAt,lastUsedAt}}`.
- `GET /api/integrations/tungos/knowledge/metadata` → `{ownerId,documents,collections,engine:'lexical',provider:'unavailable'}`; each list bounded to 100. Provider status is not inferred from credentials.
- `GET /api/integrations/tungos/knowledge/search?query=&limit=` → `{items:[{source,originalUrl}],engine:'lexical',limited}`; limit 1–50. Existing lexical engine, owner and active-version checks are reused; source data is not copied into TungOS.
- `GET /api/integrations/tungos/knowledge/documents/{guid}/versions/{number}/original` → existing original-file response after source capability and owner checks.

Errors use application/problem+json: invalid token HTTP401 `GRANT_INVALID`; missing/malformed HTTP401 `GRANT_REQUIRED`; revoked HTTP403 `GRANT_REVOKED`; expired HTTP403 `GRANT_EXPIRED`; missing capability HTTP403 `GRANT_CAPABILITY`. Source grant UI is available through “Kết nối TungOS” and direct `#integrations`.

Migration `002_integration_grants.sql` adds grant and audit tables. It was executed only in ONE newly created `knowledge_grants_*` test database on the retained isolated PostgreSQL cluster, after exact `SHOW data_directory` verification. Normal application startup still uses its existing migration system; deploying against another database must follow that application's backup/deployment process.

## Verification and preservation

- .NET build: `dotnet build server/KnowledgeAssistant.csproj --artifacts-path D:/ReactJS/.tungos-test/knowledge-grants-build-41e4fb6a84c64de1bef3b51432cc1134 --no-self-contained -v minimal`; zero warnings/errors.
- TypeScript: `node web/node_modules/typescript/bin/tsc --noEmit -p web/tsconfig.json` passed.
- Direct Vite CLI (default config loader, not native config loader) from web cwd: `build --outDir <new-runtime>/web-build --emptyOutDir false`; no wrapper/default build; existing web/dist not overwritten.
- `tests/integration-grants.mjs`: two independent synthetic owners, real uploads/indexing, owner separation in metadata/search/originals, invalid/missing scope, hash storage, expiry, revoke, audit and active-version replacement passed.
- `tests/core-grant-bridge.py`: token passed only via stdin, real TungOS adapter connect/search/metadata, Windows DPAPI encryption, re-open persistence, backup secret exclusion, source revoke blocks core passed. No token in arguments, report or screenshots.
- `tests/integration-grants-ui.mjs`: owner create/revoke/audit, explicit capability selection, secret memory only, no browser-storage secret, secret hidden before screenshots, desktop/mobile, zero JS errors and no horizontal mobile overflow passed.

Retained runtime: `D:/ReactJS/.tungos-test/knowledge-grants-runtime-cd4166e5b9dd4c5c9b5ca6f84c974ee2`; API evidence `grant-api-check.json`; inspected UI evidence `ui-f5e54f23-e0a9-4c59-ba5e-34fffa7231ba/browser-check.json` and desktop/mobile PNGs. Private runtime config/DPAPI key ring/database are test-only; do not publish or copy them to shared backups. Multiple failed test attempts reused this same isolated DB; no additional DBs were created. Failed browser attempts retained artifact directories; no cleanup was performed.

Runtime source test URL `http://127.0.0.1:15186`, owned PID31552 at verification, left running temporarily for root interoperability; root owns final shutdown and shared cluster lifecycle. Exact pre-edit baseline for Program/main/components: `D:/ReactJS/_tungos_audit-20261208/knowledge-grants-baseline-d6c3f93dc9a2495f8967f223e184c34b`. New server/UI/test files and appended styles are source changes; no reset, seed or real-user grant. Temporary Vite config deletion was not guarded; see the explicit build-audit correction below.

## Limits

Metadata is bounded, not paginated; source document maximum is currently 60 by existing application limit. Search across batches preserves existing lexical rank within each batch, not global reranking. Audit read events coalesce per grant/action/minute to bound read-traffic growth; revocation/create are always recorded. Source bytes still need separate explicit permission. No collection filter or recent-search capability is added in this slice. No production consent, real-data integration or long-term stability claim is made.

Additional integration verification: `python -X utf8 -B tests/check_integrations.py` passed malformed JSON/type/UTF-8, redirect no-follow, timeout, bounded response, safe problem-code normalization, local capability prevents contact and URL scope; artifact `tests/artifacts/integrations-79dbd570e9294975828c3c227166c49c`. `python -X utf8 -B tests/check_integrations_ui.py` passed source-owner synthetic upload/grant → actual TungOS browser connect → search indexed source → download original bytes under separate capability → source revoke → core search blocked. No token in browser storage or screenshots; desktop/mobile no overflow and no JavaScript errors. Inspected screenshots/report `tests/artifacts/integration-ui-a65eb098707d48928a56ef105a40d6f7`.

## Build audit correction — Vite config loader

The exact executed source UI build command was `node node_modules/vite/bin/vite.js build --outDir "$runtime/web-build" --emptyOutDir false` from `AI Knowledge Assistant/web`. It **did not** include `--configLoader native` or `configFile:false`. While output was a new unique directory and existing web/dist was not targeted, Vite's default config bundling can create and then remove its `.vite-temp` configuration file. This was an avoidable gap in enforcing the user's absolute no-delete instruction. There is no pre-build temporary-file manifest, so absence of temporary-file deletion cannot be established. Do not interpret “no default build/output overwrite” above as proof of no transient deletion. No default-output restore or cleanup was attempted. Future builds must explicitly use `--configLoader native` (or API `configFile:false` where appropriate), inspect applicable config side effects and use a deletion guard. Root was notified immediately on audit discovery; no further build was run.

Targeted read-only inventory after discovery: web/node_modules/.vite-temp exists, last-write 08/12/2026 09:01:26 local; directory currently contains no entries. This supports possible temporary loader cleanup but does not reconstruct deleted names. No dist hash baseline exists for this slice; unchanged-output claim is scoped to the explicit new outDir target, not a byte-for-byte before/after attestation.
