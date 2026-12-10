# TungOS UX implementation

Updated 10/12/2026 in Asia/Bangkok. This pass applies the supplied UX polish specification and visual review to the existing native web UI. Baseline source was main at a1a5afc90ff185d55155400d50419f6f02abe560 in D:\ReactJS\TungOS, remote tungnguyen2k5vp/MyOS. The working tree was clean before this pass. There is no frontend package installation or compilation step. Python serves the existing HTML, CSS and browser JavaScript.

## Scope and verification

| Package | Existing implementation reused | Change | Evidence and current status |
| --- | --- | --- | --- |
| G01 | index.html, app.js navigation, palette, search API | Four collapsible navigation groups, native modal drawer, compact topbar, route-specific scan, source search option on Search | PASS isolated keyboard, focus, 17 routes and 320px reflow in tests/check_ux_polish.cjs |
| G02 | overview API, notification inbox, existing module filters | Action queue before recent projects, exact education status counts and setup/error links, success grouping with detailed history, dismissible notice | PASS overview, queue/setup links and notification filter regression |
| G03 | existing profiles, orchestrator state, Runner, start preferences | State-specific launcher actions, ownership-aware controls, per-card errors, pending guards and technical disclosure | PASS actual isolated Interview frontend start/open/stop. PASS separately labeled mocked pending, external ownership and late-response cases. EnglishFlow source review, typecheck and two-frontend start/restart/stop PASS |
| G04 | queue, review sheet, source/revision/editor/export APIs | Overview/source/queue/export sections, readable question rows and answers, desktop review columns, mobile tabs, draft/error retention, browser Back/Forward, persistent export history and save-and-next | PASS authored UI, review/API tests, long question at 320px, version transitions and blocked historical download |
| G05 | existing integrations search, cancellation, reader, grant management | Search in Documents/Career, grant forms in Connections, localized states and collapsed filters | PASS actual Knowledge and Career source applications on isolated databases, cancel/revoke and browser reload. Managed Career launcher start/stop/restart PASS after distDir correction |
| G06 | Context Pack, Quality, API Explorer, transform API | Project/service/utility sections, task-specific fields and preserved drafts, inline parser errors | PASS developer fixture including Context Pack/API Explorer, utility drafts and error handling |
| G07 | Radar, research collection, comparison and version API | Add-repo disclosure, grouped editor, mobile comparisons, explicit conflict comparison and rebase | PASS isolated actual HTTP 409 and rate-limit fixture, preserved concurrent changes and draft input |
| G08 | workflow templates, schedules, library version editor, backups and storage APIs | Template-first automation, single todo status control, relevant prompt fields, backup disclosure, setup checklist, Jobs link to Automation | PASS combined fixture, disabled schedule, duplicate-submit guard, library conflict/draft and deferred-save regression, backup scope |
| G09 | native focus/dialog, reduced motion, existing palette | Native drawer keyboard management, visible focus, local reflow, contrast checks | PASS sampled contrast pairs and automated keyboard/320px checks. Physical device and screen-reader acceptance NOT_RUN |
| G10 | existing fixture tests and Playwright | Before/after capture and targeted regression checks | PASS 20 before + 22 after screenshots, six routes plus review, desktop/mobile/320px, first-viewport actions, six contrast pairs and keyboard checks |

## Evidence locations

The baseline images are under tests/artifacts/ux-polish-30a2e41dacc04b598da8aee8316d7c23. The final after images are under tests/artifacts/ux-polish-7fffc903dbeb410681cd9ac497719aeb. Each manifest records route, viewport, timestamp, fixture scope and scroll-to-bottom observations. The six routes are Overview, Applications, Education, Documents, Developer and GitHub. Desktop uses 1440×900, mobile 390×844, with extra 320×844 captures. Values in these images are synthetic fixture values.

Open [the before/after comparison](../../output/ux/index.html) for paired desktop and mobile images. The baseline review screenshots use the exact original HTML/CSS/JS bytes from a1a5afc, served through browser interception against the same isolated HSK fixture. The after review also includes a 320px inline-validation image. The six principal route captures record scrolling to the document bottom. Full-page review captures document their content and form states.

Final retained evidence includes the following reports.

- [Main UX manifest](../../tests/artifacts/ux-polish-7fffc903dbeb410681cd9ac497719aeb/after/manifest.json) covers navigation, keyboard, reflow, notification filters and search/palette reload.
- [Developer fixture](../../tests/artifacts/developer-hub-f6e91343a9664409a2d1e6a77748736c/browser-result.json) and [Completion fixture](../../tests/artifacts/completion-4c17c00dd4974478ba675866306ea52f/result.json) cover Context Pack, API Explorer, utilities, comparison, concurrency, backup and 17 routes.
- [Education review](../../tests/artifacts/education-review-ui-bb489dd0f3584d7f8be6a01f21900f85/browser-check.json) and `tests/check_api_education.py`, `tests/check_education_review.py` cover authored fixtures, source/revision invariants and review controls.
- [Knowledge](../../tests/artifacts/knowledge-advanced-ui-87454985def64f3189107682fcbf8c1d/browser-check.json) covers actual source search, delayed cancellation, source revoke and scope invalidation.
- [Career](../../tests/artifacts/career-integrations-ui-edf1fe3ded7d41188133ab706b972657/browser-check.json) covers the actual isolated Next/PostgreSQL adapter, scoped and federated search, and post-revoke reload.
- [Combined UI](../../tests/artifacts/ui-flows-eb291dfdcd724b658e66e451b13c0ee6/flows.json) covers library draft retention during a deferred POST and a one-POST default-disabled schedule guard.
- [Actual frontend launcher](../../tests/artifacts/ux-app-interview-live-a3536618b73947a595f010c65433ccb8/result.json) and its adjacent browser-mocks.json distinguish actual Interview start/open/stop from intercepted rare states.

`node --check web/app.js`, Python compilation and `git diff --check` passed. The Impeccable detector now returns zero findings. The design documentation records the implemented size roles, and redundant 9px/10px declarations were aligned to the existing 11px metadata floor. Six sampled text/background pairs measured at least 4.64:1. Screen-reader, physical-device and complete WCAG acceptance remain NOT_RUN.

The December 8 PDF remains historical evidence of the prior UI. The current code removes the repeated search source option and scan action from unrelated routes, and replaces the mobile in-flow menu with a drawer. Newly captured source code and fixtures establish the current behavior.

## Running and remaining acceptance

Run `powershell -File scripts/start.ps1 -NoBrowser` for the normal local entry point. Run `python -X utf8 tests/check_ux_polish.py --check` for a self-closing isolated UX regression. UX evidence uses a fresh Hub data directory with the scheduler disabled. `python -X utf8 tests/check_ux_polish.py` prints an isolated fixture location. Pass its fixture.json to `node tests/check_ux_polish.cjs <fixture.json> before` or `after`.

The Education export history section now uses a bounded metadata-only GET over the existing edu_exports table. It survives browser reload and supports pagination. Download continues through the existing endpoint, which verifies the current source, item revision and review decision. The authored fixture confirms that a historical package remains listed while its revoked approval blocks the download.

EnglishFlow's three changed files were explicitly reviewed. The manifest changes its version and test/content commands. The lockfile corrects loose-envify metadata to match the installed version and unchanged integrity. The Vite config change is skipped by the existing configFile=false launcher. Retained toolchain pins matched. The updated three source fingerprints passed guarded TypeScript, recipe fingerprint rejection and actual two-frontend tests. One initial 20-second Chrome navigation timed out. The unchanged retry passed, so startup timing variability remains recorded.

The normal launcher started the main runtime at http://127.0.0.1:15173 using the Windows account access required by its protected data directory. Its health endpoint reports up. [The live asset check](../../tests/artifacts/ux-completion-20261210/main-preservation.json) verifies that HTML, CSS and JavaScript served by the main runtime match the working source. Business-flow verification and screenshots use retained isolated fixtures. Personal grants, specialist education approval, native Career worker/provider, physical devices, screen readers and long multi-application soak remain outside this verified scope.

The managed Career profile now places Next output inside its new staged application directory, fixing InvalidDistDirError. The existing managed fixture passed configure, occupied-port refusal, authenticated synthetic PostgreSQL, liveness, stop/restart, retained output, fingerprint refusal and unrelated-process preservation. Worker, AI/provider and the complete native parsing/PDF chain remain NOT_RUN in this UX pass. LensHub/DX-OS/physical Expo environment acceptance keeps its existing release limitations. The release classification remains PREVIEW_READY.

Source, regression checks and this report are included in the UX completion change on main. Test data and screenshots are retained in ignored artifacts/output directories. The work uses the existing server guards and retains the machine's data.

The actual Interview and two-frontend fixtures confirm their owned ports close after Stop. Final loopback probes found only the main Hub open among 15173, 15181, 15182, 15186, 15187, 15189, 15190, 15192 and 56600. This observes the selected test ports. Operating-system-wide ownership inventory is a separate check.

## Completion evidence on 10/12/2026

- [Career managed profile](../../tests/artifacts/final-build-orchestrator/career-83a7428f4135461c9abdb2e0b7699d15/result.json) verifies actual isolated startup and recovery after the path correction.
- [Two frontends](../../tests/artifacts/deep-orchestrator-20261208/live-b0f9cba9-7937-4b7f-9bbe-bd87aa980094/result.json), [recipe checks](../../tests/artifacts/recipes-de6c7fea-0bba-405f-a50a-561b16d3c659/result.json) and [EnglishFlow typecheck](../../tests/artifacts/english-check-0df0ae97-b096-4765-9ddb-86e748ea3824/result.json) verify the reviewed source and preserved build outputs.
- [Concurrent stability](../../tests/artifacts/stability-b7b4fe6e0d38454f9abc3b3c91ccb66e/result.json) measured 64 requests with four concurrent readers and a coordinated backup, with zero HTTP failures and zero owned process leaks.
- [Five-minute soak](../../tests/artifacts/soak-345e23ff731345c4a816465afbd9acc3/result.json) ran 236 requests, four scheduled fixture workflows and a Hub reload, with zero request failures, duplicate slots or workflow orphans. Source files stayed fixed during the run. This uses small local metadata and synthetic schedules in a retained test directory.
- [Main-data preservation](../../tests/artifacts/ux-completion-20261210/main-preservation.json) records equal row hashes in all three main SQLite databases and an integrity-checked backup at D:\ReactJS\.tungos-data\backups\20261210T152616-0321dfb3. The preserved main data includes 25 projects, 387 staging items, zero reviews and zero grants. The main Hub is up at http://127.0.0.1:15173 with the new export-history endpoint.

The remaining acceptance needs source-owner grants, specialist review and rights evidence, a physical device/screen reader, native Career worker/provider/PDF evidence, operating-system native build isolation and longer simultaneous application/provider workload. The metadata soak and browser reflow checks establish their measured scope.
