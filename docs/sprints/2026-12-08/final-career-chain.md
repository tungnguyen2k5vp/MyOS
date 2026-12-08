# F5 §30 — Actual connected Career / Knowledge / Interview chain

**DONE_VERIFIED on actual apps, isolated databases and synthetic owners/records.** This supersedes the earlier PARTIAL row in `final-interview.md`; it does not assert personal production grants or AI-tailored interview generation.

Final evidence: `tests/artifacts/full-career-chain-2957dcaeb68d475693218f78aaed157d/acceptance-1796712629795179000/`:

- `chain-result.json`: complete app/API/render acceptance.
- `api-chain-result.json`: API checkpoint before screenshots, exact source IDs and overview counts.
- `host-result.json`: isolated core data root, owned Interview run, task-local Data Protection key creation and source-content exclusion check.
- Desktop1440/mobile390 screenshots: actual Career assessment, reopened Interview report with specific source links, and TungOS overview. They were opened and inspected. No viewport horizontal overflow, page JS errors or browser external requests occurred.

Runnable check: `tests/check_full_career_chain.py` + `.cjs`. This check assumes the operations agent's already-owned Knowledge15186 / strict actual Next15187 source services are ready. It does not start, adopt or stop those source services. It starts only its own reviewed Interview15188, Vite15215 and fresh fixture Hub. No provider job, application submission, seed/migration into an existing user DB, default build, reset or cleanup runs.

## Executed chain and exact identities

| Step | Actual persisted evidence |
| --- | --- |
| Saved JD | Career job `4df8d83b-3298-41d0-855e-9de5f06a89ab` |
| Immutable CV/profile versions | Two source versions; selected v2 ID `af787e54-dbce-4fe5-9312-c75b41d56055`. Owner-native CV preview for this exact JD/version returned200 and included the confirmed synthetic fact. HTML remained source-owned/in memory. |
| Manual assessment + skill gap | Source evaluation `33f73d4c-9968-4470-bb9b-61a6709d7929`, exact JD quote, selected confirmed claim, v2 binding, user-written gap and `score:null` |
| Career history | Preparing event `5609512b-31b3-4f06-8bf2-49f182c630f9`; no Applied/Send action |
| Learning task | Fresh core todo `732cd741-a765-4134-a6c9-f504bca8358f`, exact `learning` tag, user-written practice objective |
| Knowledge source | Actual owner-uploaded document `d8b4fe73-4e7c-4ebe-b2f5-b2125d8d8744`, active version1; actual lexical search and owner-authenticated original retrieval returned the selected document |
| Owner grants / DPAPI | New synthetic Career and Knowledge owners explicitly created narrow read grants; real core adapters connected with DPAPI. Tokens were used only in memory and encrypted credential files, not URLs/reports/screenshots. |
| Typed references | Four core links from the learning task to the exact source job, immutable profile v2, history event and Knowledge document v1; all resolved AVAILABLE both before and after practice |
| Interview / history | Completed offline Interview `dac00758-d24a-4aa2-9b90-296b91b7bd34`; answer/follow-up, manual partial rating, persisted/reopened report and history verified. AI availability false. |
| TungOS overview | Actual counts: three registered projects, one open/tagged learning todo, four typed links, two connected grants, zero enabled schedules. Screenshot shows the learning objective and connection summaries. |

Interview references use **specific source URLs**, not generic front pages:

`http://127.0.0.1:15187/?view=jobs&job=4df8d83b-3298-41d0-855e-9de5f06a89ab&artifact=33f73d4c-9968-4470-bb9b-61a6709d7929`

`http://127.0.0.1:15186/api/knowledge/documents/d8b4fe73-4e7c-4ebe-b2f5-b2125d8d8744/versions/1/original`

The session uses the existing offline .NET question bank; this verifies the controlled-reference/practice/history chain, not the pedagogical quality of a React-specific interview or AI-generated questions. The manual assessment is owner input with explicit uncertainty, not independent verification.

## Content and startup boundaries

CV/JD facts, manual assessment body and Knowledge original stay in their source apps. Core stores only user-written task text, typed IDs/versions and links. A byte check of the isolated core SQLite files found none of the three deliberate private-content markers from CV facts, JD body or Knowledge original. The core data root is `.../core-1796712625915565400`; main15173 was not used or mutated by this check.

The final Interview DLL is the newly reviewed artifact under `.../interview-source/server/bin/Debug/net10.0/InterviewPractice.dll`, SHA256 `1A22D63FB0B38FDDD769FE886C9D134F997C2B5F895EF1A7C7F7BAF4BFF94959`. Its explicit isolated mode requires a matching local Windows-auth test DB plus a fresh absolute runtime directory. It persists Data Protection keys only to that runtime's `keys`, omits RunnerSync registration and disables runner/AI there. Normal production behavior remains unchanged; default no-migration/no-seed startup remains intact. Build and existing console checks plus runtime policy assertions passed in the retained copy. Actual final run created one task-local key in `.../core-1796712625915565400/tasks/b6ea25a6-582a-4f5c-ac6e-9a6ad96eb474/app-runtime/keys`.

## Failures preserved, then resolved

No failed attempt was relabeled as pass. Before the interruption, a bounded harness wait expired; two fresh-owned fallback15191 attempts then exposed a missing public readiness route and incomplete selected source-module closure. The failed outputs remain. After resuming, direct artifact inspection found only failure.json, so no complete result was rerun needlessly.

The strict15187 source initially passed readiness but failed signup500 because Next's static-path helper attempted a forbidden child command. Operations fixed the reviewed test profile to run the **actual installed helper in-process**, retaining write/child guards and documenting that deployment worker isolation is not claimed. The next business-path request exposed missing `lib/is-main-module.mjs` / `lib/jd-parse.mjs` imports in the selected source copy. Operations added/pinned the missing retained source closure without installing dependencies or executing providers. Its standalone actual signup → profile → job → manual-assessment probe then passed. Only after that did the complete chain above pass. The final chain uses strict15187, not the failed fallback15191.

Source lifecycle owner/evidence: final Career host `tests/artifacts/final-build-orchestrator/career-shared-host-7e07ec218d0040e3a58fd2b9cd91a943` and Knowledge/PG host `shared-host-ea680ad38f9d48cb935cf6beef0f581e`; operations owns their live handles and isolated DBs. The earlier one-hour source-host expiration was a normal bounded shutdown, not an adopted process. No shared SQL Server service was ever stopped or claimed.

## Owned shutdown

Final owned Interview run `8c475220-921b-4957-8c4d-7783b61ebb50`, Vite15215 and fixture Hub stopped in `finally`. A read-only listener check afterwards found no15188/15215/15191 listener. All artifacts, test accounts, grants, documents, source snapshots and DB records remain. Explicit CHAIN COMPLETE was sent to operations, authorizing its orderly Career/worker then Knowledge/PG teardown through its own handles; its terminal shutdown evidence is separately owned by operations.

Operations subsequently confirmed that orderly shutdown completed, including closed56600/15186/15187/15190, with shared SQL untouched. Exact source shutdown record: `tests/artifacts/final-build-orchestrator/career-shared-host-7e07ec218d0040e3a58fd2b9cd91a943/final-owned-shutdown.json`. The chain acceptance directory also includes `owned-shutdown-verification.json`, obtained by a read-only query confirming its own Interview runner record is terminal.
