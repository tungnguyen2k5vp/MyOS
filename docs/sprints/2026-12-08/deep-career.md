# Career source grants — 08/12/2026

Status: **IMPLEMENTED**, source TypeScript checked; full Next runtime and isolated database/API/browser acceptance owned by operations_review, evidence pending. No grant has been created on real-user data.

## Source protocol

Existing BetterAuth session and `authenticated(request,...,true)` Origin enforcement authorize owner create/revoke. `GET/POST /api/integrations/tungos/grants`; create `{capabilities:[...],expiresInHours:24}` returns `{grant,token}` once. Grant fields match Knowledge: id, ownerId, audience fixed `TungOS`, capabilities, createdAt, expiresAt, revokedAt, lastUsedAt. List `{items,audit,supportedCapabilities,audience}` never contains secret. `POST /api/integrations/tungos/grants/{uuid}/revoke` returns204.

Capabilities are explicit and unselected by default: `career.jobs.read`, `career.profiles.read`, `career.history.read`, `career.search`. Expiry1–720h; maximum20 active grants/owner; SHA256 hash of random256-bit secret. Token prefix `cgt_`. Tokens stay in memory only in source UI and are removed on hide/revoke/unmount; no URL, browser storage, logs or screenshots.

Bearer endpoints:

- `GET /api/integrations/tungos/grant` → `{grant}` verification with owner derived from stored secret hash.
- `GET /api/integrations/tungos/career/metadata` → `{ownerId,jobs,profiles,history,availableCapabilities,unavailable}`. Requires at least one domain read permission; ungranted sections empty and explicitly unavailable. Each section capped100. Jobs: id/title/company/status/version/timestamp. Profiles: id/version/timestamp only, **no CV body**. History: id/jobId/state transition/timestamp only, **no notes**.
- `GET /api/integrations/tungos/career/search?query=&limit=` requires `career.search` **and** corresponding domain read permission. Query1–200chars; limit1–50; returned `{items:[{kind,id,title,snippet,version?,updatedAt}],limited}`. Jobs search authorized title/company/description; profile search exposes only matched version metadata and generic evidence sentence, never full profile. History search exposes up to200chars of an authorized matching note. Search-only grants cannot read any domain and return403.

Error code/status: GRANT_REQUIRED401, GRANT_INVALID401, GRANT_REVOKED403, GRANT_EXPIRED403, GRANT_CAPABILITY403. Malformed query400; unexpected source failure500 with generic message. No arbitrary bearer proxy, write or source-document binary route was added.

## Owner UI and changes

`/integrations/tungos` provides explicit read-capability selection, bounded expiry, one-time token reveal, list, revoke and audit. Settings links to this screen. Preserves current forest/white product style and existing auth; no migration applied by this agent. Migration `product/migrations/013_tungos_grants.sql` adds grant and grant-audit tables; operations_review must run it only in its ONE new isolated test database after cluster/data-directory verification.

Exact pre-edit workspace.tsx baseline: `D:/ReactJS/_tungos_audit-20261208/career-grants-baseline-33e3fcde9f1b4767a50ff739f21deba5`. Source changes: new `product/src/lib/integration-grants.ts`, narrow API routes, standalone owner page/CSS, settings link, migration013. `node product/node_modules/typescript/bin/tsc --noEmit --incremental false -p product/tsconfig.json` passed. No default Next build, DB creation/startup, existing output overwrite, user-file edit or package install by this agent.

Audit read events coalesce per action/grant/minute. Metadata has bounds rather than pagination. Original CV PDFs, source-document bodies, AI execution and application submission are outside this read-only grant slice. Actual full Next/PDF/interview acceptance and blockers are to be appended from operations_review evidence, not inferred from source checks.

Grant slice now **FIXTURE_INTEGRATION_VERIFIED** on the full isolated Next runtime after operations_review resolved native-require bundling. Two-owner actual API + TungOS DPAPI adapter + source grant UI evidence is recorded in [deep-career-grants](deep-career-grants.md#verified-after-full-next-runtime-repair). No real-user grant was created. Latest grant owner UI includes14px labels/12px capability metadata, inspected at desktop/mobile.
