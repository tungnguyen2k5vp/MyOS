# R5 Full Career runtime and manual workflow — 08/12/2026

Actual VietCareer Next16/React19 application now passes isolated browser acceptance. This supersedes the previous HTTP-shim-only ceiling for the exercised flows. It does not verify production accounts, a public deployment, AI workers, or Interview Practice's SQL backend.

## Reuse and narrow source fixes

Reused application Better Auth, owner checks, PostgreSQL store, immutable profile versions, saved JD/history, existing task/artifact tables, confirmed-claim resume sections, and browser-native Print/Save PDF. No CV/JD database was added to TungOS.

Actual Next compilation exposed a source bug invisible in the prior shim: dynamic `createRequire(process.cwd()+"/package.json")` compiled into an unusable binding. `jd-normalization.ts`, `sources.ts`, and `catalog-sources.ts` now use supported static `createRequire(import.meta.url)` and matching relative source-module paths. `domain.ts` reads its installed font files with a native filesystem path instead of a webpack dynamic resolver context. Exact original files were retained in the R5 baseline directory. The source grant agent separately fixed the existing migration launcher to strip a leading UTF-8 BOM; no migration launcher was run against user data.

New local actions:

- `manual_assessment`: selected saved JD, immutable profile version, exact quote actually present in normalized JD, selected confirmed claim IDs, user-written notes/gaps. Persists an existing `evaluation` artifact plus completed `evaluate_fit` task with `method:manual`. No AI call, numerical score or independent verification claim. Content hash makes identical replay idempotent; source owner/version and capacity limits are checked.
- `manual_practice`: user-written question, answer, notes and selected confirmed source claims. Persists an existing `interview` artifact/completed `prepare_interview` task. No generated answers, AI or score. It does not turn a practice answer into a profile fact.
- Authenticated `GET /api/resume-preview?job=<uuid>&version=<integer>`: owner-bound saved JD and selected immutable profile; renders all confirmed claims using the existing fact-only resume sections. User text is HTML-escaped; no-store/CSP/no-referrer headers apply. A selected version without confirmed claims is refused. Native browser Print → Save PDF exports this page; this is not the AI worker/server PDF renderer. CV preview does not create another database copy of facts.

Inline forms preserve the app's forest/paper visual system, use labeled inputs, visible status/error handling and scoped14px labels. The existing AI controls remain disabled when no provider is configured. Application sending remains the user's separate decision; no Apply/Send action was used.

## Runtime isolation and deletion ceiling

One source snapshot at `tests/artifacts/deep-career-20261208/application`; installed dependencies referenced by junctions, not installed/copied. Only22 selected root source-module dependencies were copied; no user CV/JD/configuration directories or `.env` files were copied/read. New source fixes were copied only into this owned fixture snapshot.

Exactly one new PostgreSQL database: `career_test_a3bb6590b64c40188ba868eacfc6cecb`, owned by the existing isolated Career role on127.0.0.1:56600. `SHOW data_directory` verified the shared test cluster at `D:/ReactJS/.tungos-test/postgres-2457798ec24b4267a1cf9a2960a86181/cluster`. First schema transaction failed on a leading BOM; it rolled back, and the same empty reserved database was resumed after stripping the BOM. No second R5 database, database reset/drop, seed or existing-user DB migration was used. Existing credentials were read into memory from the established private cluster config; none were written into reports.

`tests/prepare_career_runtime.mjs` exclusively prepares a new snapshot/database, refusing an existing sprint directory. The current retained manifest is reused by `tests/career_next_runtime.mjs` and bounded owned host `tests/career_runtime_host.py`. Full Next custom server runs on15187. Native Next dev unconditionally cleans stale output; this fixture suppresses only that initial clean for a fresh exclusive UUID output. Strict Node `unlink/rm/rmdir` sync/callback/promise guards reject existing-target deletion everywhere else. Webpack cache and output.clean are disabled. Each restart creates a fresh retained output directory. Next's automatic tsconfig edits affected only the copied fixture. No default app `.next`, dist, package/lock or production output was modified.

No deletion-blocked log was created during successful browser acceptance. That observation covers guarded Node APIs, not arbitrary native filesystem internals. All failed probes/output are retained. The sprint held583 files /213,891,681 logical bytes before the final report (dependency junction targets excluded). Do not recursively enumerate or back up dependency junctions as R5 artifacts. No cleanup was performed.

## Executed acceptance

`node tests/check_career_browser.cjs` PASS on the full Next pipeline, not a route shim:

- UI signup, subsequent UI login, two immutable synthetic profile versions, confirmed Vietnamese source fact, manual JD save, Preparing status, explicit synthetic comparison notes and event history.
- Manual assessment and manual question/answer practice saved without AI; identical replay deduped. A quote outside the JD and an unconfirmed/foreign claim reference returned422; missing job404; anonymous CV preview401.
- Native CV preview opened through the UI. Actual `manual-cv.pdf`:44,014 bytes, one page. Already installed pdfjs extracted `Nguyễn Minh An` and the exact confirmed React/TypeScript fact. This proves text preservation for the small fixture, not broad ATS compatibility or every multi-page CV.
- Reload preserved profile/job/manual artifacts and notes; source user/owner remained isolated. No provider ledger task was executed; stored manual tasks are explicitly completed local history.
- Desktop1440×1000, mobile390×844 and CV preview screenshots inspected. No page exceptions or horizontal overflow in the checked flow.

Evidence: `tests/artifacts/deep-career-20261208/browser-result.json`, `career-desktop.png`, `career-mobile.png`, `manual-cv-preview.png`, `manual-cv.pdf`, `manual-cv-extracted.txt`; source `tsc --noEmit --incremental false` PASS. The source grant agent also passed real Next two-owner grant/capability/revoke tests and the actual TungOS adapter/DPAPI bridge; see `deep-career-grants.md` for its separate artifacts.

All records and candidate claims in acceptance are explicitly SYNTHETIC. No real CV facts, external application, email, AI provider or browser session was borrowed. Shared PostgreSQL and Knowledge service ownership remains with the coordinator; the Career host is bounded and stops only its own Job Object.

Final shutdown: the Python host retained its exact `OwnedProcess` handle for Next PID5192; writing its own request-stop file triggered Job Object termination. Host exited and `Get-NetTCPConnection -LocalPort15187` showed no listener. `process-stopped.json`, logs, output snapshots and the test database remain. Shared PostgreSQL/Knowledge were not stopped. After shutdown, manual draft forms were hardened to pin the displayed immutable profile snapshot and visibly enforce20selectedclaim references; native CV output includes all confirmed claims. Source typecheck passed; these final small state/label changes were not rerendered after the requested shutdown.

## Remaining blockers

Interview Practice frontend is verified separately; its backend still unconditionally seeds/reconciles its catalog. SQL/no-seed backend recipe remains BLOCKED. AI tailored CV, worker-generated PDF, job-specific AI interview generation, production data access and live application submission were not claimed. Native manual assessment/practice and Print/Save PDF work without those capabilities.

## Final source acceptance after hardening

The earlier “not rerendered” limitation is superseded by the final guarded run at `tests/artifacts/deep-career-20261208/final-2742bb45-1a9e-4791-ad9c-d1ef7782d2e7`. It reran the complete browser flow and explicitly checked20selectedreferences/disabled21stchoice, a manual draft still bound to displayed immutable profile v3 after background profile v4 arrived, persisted artifact source version3, and a native CV containing all22confirmedfacts. Desktop/mobile captures were inspected with no horizontal overflow.

The first expanded regression found an additional clipping ceiling inside the reused `resumeFromClaims` helper. Its native preview now passes every confirmed claim directly into the existing section renderer; the AI renderer's separate20bullet behavior stays unchanged. Failed run `final-92883542-ce12-4b9a-ae0f-921ab8d74945` is retained. The corrected source passed typecheck and the full final browser test. Final expanded PDF is50,881 bytes /one page; installed pdfjs extracted the Vietnamese22ndfact. No UI refinement followed the pass.

Both final attempts reused the same reserved database and fresh unique output directories; neither created another database or cleaned prior artifacts. Strict Node deletion guards recorded no blocked deletion. The host stopped its own Job Object in `finally`; port15187 was observed without a listener. Final reports/screenshots/PDF/extracted text are in that final directory; `final-verification.json` records the measured scope and artifact size. Shared PostgreSQL/Knowledge remain coordinator-owned and untouched.
