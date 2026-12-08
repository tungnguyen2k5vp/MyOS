# P2 advanced runner — 2026-12-07

Baseline runner.py SHA256 A1F54C2E3E8874D2718A30AA90E33AFE7DCF62481DECC59105ADC52F8F752D5C; core.py SHA256 BE41D53FAC44CEC23AE068B77AC42C0F5CFDCAE0DB3978B6DA828927BD5E92B6. TungOS has no Git root; existing sources/repos/app DB untouched by this slice. Core live process was not stopped. New native ctypes module and recipe allowlist, no installed dependency.

## Ownership and APIs

`OwnedProcess` creates Windows Job Object with KILL_ON_JOB_CLOSE and no breakaway, creates subprocess suspended/hidden, assigns retained process HANDLE before NtResumeProcess, fails closed if assignment/resume fails. Cancel/timeout terminate Job handle, including children/grandchildren. Owner crash closes the last non-inherited job handle and Windows kills all descendants. Job handle and live Popen HANDLE identify kernel objects; no PID adoption, enumeration, taskkill or unrelated process termination. Fixed non-tree recipes retain old non-Windows fallback; reviewed app recipes require Windows. The native NtResumeProcess interface was verified on this Windows machine; other OS/Windows environments require their own acceptance check.

Existing `Runner(data_root,workspace_roots)`, recipes/start/list_runs/get/cancel/close contracts retained. New methods:

- `service_start(project_root,recipe_id='web.dev') -> run`; main API must resolve project_id to registered root.
- `services() -> list[run]` (history included).
- `service_stop(run_id) -> run`, idempotent on stopped runs.
- `service_restart(run_id) -> NEW run`; waits for own previous process shutdown and refuses occupied port.

Runs add kind, service_status, port, readiness_at, source_fingerprint, runtime_root. Task status remains queued/running/succeeded/failed/cancelled/interrupted. Service status independently starting/running/healthy/unhealthy/stopping/stopped/failed/unknown. HTTP readiness is fixed GET / on 127.0.0.1:15181, HTTP 200 means frontend responds only; it DOES NOT assert API/DB readiness. No arbitrary health URLs. Services have no short-task timeout; explicit stop/core shutdown owns their lifetime. Worker slots remain max2, queue max20; live logs <=64KiB/redacted and drained. State/history remains SQLite tasks.sqlite3; startup marks old tasks interrupted and old service state unknown without adopting any PID.

## Reviewed recipes and preservation

Git status, staged diff check, JSON manifest retained with effective executable-filter guard. NEW recipes are pinned to exact reviewed package/config/lock/tool-entry source hashes in recipes.py and revalidated at launch after queue wait. Hash changes hide/reject recipe, never silently trust changed scripts.

- EnglishFlow: project.typecheck, direct installed TypeScript `--noEmit --incremental false`.
- Interview Practice root: project.typecheck (web), project.lint (eslint src), project.build (web only), web.dev (frontend only, fixed 15181).
- TungOS root: project.test, direct retained-fixture `tests/check_runner.py`.

No npm.cmd, shell, install/pre/post hooks, clean/reset/migration/seed or arbitrary manifest command execution. Node executable resolved absolute, rejected inside project. Child environment removes TungOS/private credential-like variables; temp/node compiler cache use per-run data-root runtime. Build invokes installed Vite API directly with configLoader=native (no create-delete bundled config), explicit emptyOutDir=false, fresh exclusive output/cache/env directory, disabled dependency discovery, inline PostCSS config. Original Interview config's ../server/wwwroot and emptyOutDir=true are overridden; existing wwwroot was measured unchanged. No backend/SQL startup. Next.js/.NET/Java/Expo/Docker recipes remain unavailable until reviewed runtime/startup and no-delete/isolation requirements are proven, rather than executing discovered scripts blindly.

## Actual verification

- `python -X utf8 -B tests/check_runner.py`: exit0, artifact runner-955a8a22-c9e3-4c2e-a044-71058adb31ab (earlier final direct check; same check later also passed through project.test).
- `python -X utf8 -B tests/check_windows_process.py`: exit0, parent+child+grandchild dead after cancel, timeout and abrupt os._exit owner crash; unrelated control survived. Artifact `tests/artifacts/job-object-d21b069f-9d8b-4d98-bef5-4c6fc7a4cfc9/result.json`.
- `python -X utf8 -B tests/check_recipes.py`: exit0 real Interview frontend typecheck/lint/build, isolated output index.html present, healthy frontend service, restart/stop/idempotent stop, port conflict did not stop external socket, modified copied source fingerprint rejected, original wwwroot file size/mtime set identical. Artifact `tests/artifacts/recipes-84ac00f4-22e3-4ceb-8beb-8f6e3f5418d7/result.json`.
- TungOS `project.test` invoked Runner native Job recipe: succeeded exit0; outer data at `tests/artifacts/project-test-3198212a-b13d-4682-947a-fba66d0e66ae`; inner retained `runner-d81e4f58-fe19-4aae-858c-cea5a64cfd40`.

All fixtures retained, no deletion. First live recipe check used a relative test data root and created NEW build files under `D:\ReactJS\Interview Practice\web\tests\artifacts\reviewed-live-f5e4fc5a-a236-4a16-b795-6f0a30d1f62c\data\tasks\9fef50b4-a975-4c79-92c1-763db74acb15\build`; no existing wwwroot changed. These new files were retained. Fixed Runner to resolve data root absolute, and the final check above verifies all runtime/output paths stay under the intended new TungOS artifact root. No move/delete performed to conceal the initial placement error.

P2 advanced native/tree and reviewed frontend launch technically and live-frontend verified. Main API/UI integration is coordinator-owned and not proven by this report. Other app recipes, broader readiness and all original full npm build/test semantics remain backlog; no production claim.
