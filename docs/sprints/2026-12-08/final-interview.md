# F5 — Interview Practice final verification

Interview Practice now starts without migration, catalog seed/reconciliation or admin seed in every environment. Existing SQL Server was reused; no engine replacement, shared SQL shutdown, user database migration or user-data seed occurred. Source changes preserve the existing React/.NET/SQL application.

## Implemented

- Default startup is no-seed. Legacy `--migrate-and-seed` is refused. Explicit `--initialize-isolated-db` accepts only `InterviewPractice_test_<GUID N>`, exact configuration match, default local SQL instance, Windows Authentication and no attached database file. A master `DB_ID` query refuses any existing database before migration. Catalog/exercise files are loaded before migration; bootstrap creates only a new test DB then exits, without creating admin accounts.
- Target role and optional JD/Knowledge URLs are stored in the existing interview plan JSON under the session owner. No schema change is required. HTTPS or HTTP loopback only, no URI credentials or control characters, bounded input. References are displayed again on reopened sessions/reports. Source applications retain access checks; no source content is fetched/copied and the reference context is not sent to AI.
- Existing topic/level/preset selection, offline answer/follow-up, manual rating, question notes, interview history and review-session generation were reused. Deployment instructions now describe the no-seed contract and isolated SQL bootstrap.

## Actual application acceptance

Evidence root: `tests/artifacts/final-interview-33bdb2d962ff4c25aa6ac5b3ec922ed6`.

Installed SQL Server `MSSQLSERVER`, version `16.0.1000.6`, was already running. Current Windows account has dbcreator. Created new `InterviewPractice_test_d83571a973d246eb93dc14bd3f4a8d2a` using the guarded bootstrap; connection uses Windows Authentication, no password in artifacts. Replaying bootstrap was refused before migration. Shared SQL remains externally owned and was never stopped.

Built a retained source copy, not the source project's output directories. Final DLL `source/server/bin/Debug/net10.0/InterviewPractice.dll` SHA256 `AD44E706E76056FA1DA001407CBD4489E19464B4CAC2A923BE96E3DCB384D475`. Final build: zero warnings/errors (`build-unlocked.log`); existing console checks plus startup/reference negative assertions pass (`checks-unlocked.log`). TypeScript `tsc --noEmit -p web/tsconfig.json` passed. No dependency install, default Vite build or output cleanup ran. Vite used an explicit retained external config/cache and a separate test port.

Final live run: `run-6942769f-4452-466f-a02a-ef4154e50ce2/result.json`, interview `c19ec48b-3688-442c-b9a5-33e3f20f7f01`. Passed real app HTTP + SQL: readiness, synthetic owner registration, second-owner denial (404), unsafe reference rejection (400), answer/follow-up, manual partial rating, notes, completed history, reopening persisted answer/context, and creating an essay review session. AI limit remained zero and no provider request was made.

Rendered setup and completed report at 1440×1000 and 390×1000; PNGs in the final run directory were opened and inspected. Native styling, labels and wrapping are intact, no horizontal overflow and no page JS errors. Filled source URL fields expose a visible native focus ring. Earlier `run-cf8b2214-2495-4a09-b791-00fda1a498c0` captures were also visually inspected. Final SQL reconnect confirms 500 questions, seven retained interviews, six review sessions and 14 synthetic users across all attempts; the final completed session retains its role/reference metadata (`sql-final-counts-corrected.txt`).

## Failures retained and corrected

- First bootstrap ran with wrong content root: migration succeeded only in a first new isolated test DB, then content-file lookup failed. That database remains retained; nothing was reset. Corrected invocation passes `--contentRoot <artifact>/source/server`, and content preflight now precedes migration.
- First reference record name collided with existing AI prompt `InterviewContext`; renamed the new metadata record to `InterviewReferences`, then build passed.
- A rebuild while the owned test DLL was loaded failed with Windows file lock; stopped the owned process, rebuilt, reran checks and final live acceptance. No running source output was overwritten.
- Harness corrections: Windows ESM import uses `file:///`; note creation expects 201, review-session expects 200; interview history uses `kind=interview` and compares GUID text case-insensitively. All attempts' SQL records remain. A SQL observation query needed `[Plan]` identifier quoting; corrected read-only query passed.

## Remaining work matrix / limits

| Requirement | Status | Evidence / limit |
| --- | --- | --- |
| F5 §27 no-seed + guarded isolated SQL | DONE_VERIFIED | New test DB bootstrap, existing-DB refusal, default no-seed startup, policy checks |
| F5 §28 basic offline practice/manual assessment/history | DONE_VERIFIED | Final real-app synthetic SQL run |
| F5 §28 role/JD/Knowledge reference storage | DONE_VERIFIED | Owner-bound plan JSON, negative URL validation, report reopen |
| F5 §28 notes and review task | DONE_VERIFIED | Existing question-note API and essay review-session API; no new task engine |
| F5 §28 AI feedback with configured provider | BLOCKED_BY_USER | Existing capability retained; no provider credentials/consent supplied for sending synthetic answers |
| F5 §30 specific JD → CV version → assessment → Knowledge document → Interview → core dashboard | DONE_VERIFIED | Actual strict Next/Knowledge/SQL Interview chain, specific source IDs/versions, synthetic owner grants/DPAPI and overview counts passed; see [final-career-chain.md](final-career-chain.md). No personal production grant was created. |
| SQL managed process ownership | External dependency | Existing shared SQL was read/used only for a new DB; never claim SQL service ownership |
| User's existing Interview DB upgrade | BLOCKED_BY_USER | Not touched; inspect backup/schema and reviewed migration process separately before deployment |

Baseline retained in `baseline-status.txt`, `baseline.diff`, `baseline-hashes.json` and `Program.before.cs`. Existing untracked `web/tests/` remains. Main TungOS 15173 was not mutated or restarted. Owned test API 15214 and Vite 15215 were stopped via their own sessions; ports were handed to operations review for independent managed-profile acceptance. All databases, copies, cache, screenshots and logs remain.

Later startup isolation fix and final acceptance supersede the original DLL's default-profile key/background-sync ceiling: explicit validated `Startup:IsolatedRuntimeDirectory` uses fresh task-local keys and omits RunnerSync only in isolated test mode. Final reviewed DLL SHA256 is `1A22D63FB0B38FDDD769FE886C9D134F997C2B5F895EF1A7C7F7BAF4BFF94959`; see [full chain evidence and lifecycle](final-career-chain.md). Normal production registration remains unchanged and default startup still performs no migration/seed.
