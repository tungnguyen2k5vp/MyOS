# R1 Application Orchestrator — 08/12/2026

R1 is technically and fixture-integrated verified for two existing React/Vite frontends. This is not acceptance of two different application stacks, their APIs/databases, or production data. No existing live data root was opened for writes and no application was auto-enabled.

## Implemented contracts

`Orchestrator(registry, runner)` uses the existing Registry/Runner. Additive `orchestrator_state`, `orchestrator_operations`, and `orchestrator_leases` tables hold service references, operation history and atomic project operation reservations. Only the isolated test core DB received these tables during R1 verification.

- `profiles()` / `profile(project_id)`: fixed reviewed service definitions, fingerprint, executable/arguments, working directory, runtime/environment policy, expected port, fixed readiness, timeouts, dependencies, resource lock, bounded log/output location, side effects and blockers. Browser input cannot replace commands, environment, ports or dependency graphs.
- `start(project_id, service_id=None, background=True)`, `stop(project_id, background=True)`, `restart(project_id, background=True)`: immediately persist/return an operation for background requests. Synchronous mode is retained for focused acceptance. Latest 100 operations via `operations()`; expired running operation leases become interrupted.
- `status(project_id)`: service run/log/exit-code references and healthy/starting/unhealthy/stopped status. A failed dependency cannot be hidden by a healthy remaining frontend.
- `close()`: interrupts coordination startup and waits owned workers; Hub remains responsible for `Runner.close()` afterwards.
- `dependency_order(services)`: bounded graph validation, unique IDs, missing dependency/cycle rejection, deterministic topological order. Start waits dependency readiness; stop reverses the stored order.

Project operations reserve SQLite leases before worker creation. Existing Runner services are reused without claiming their ownership. Failed start rolls back only runs newly created by that operation. Stop only affects orchestrator-owned references whose root/kind still match. Restart/rollback never target an external PID. Runner restart continues to mark prior tasks interrupted without adopting a process.

Services now have four separate concurrency slots; short checks retain two slots and the total active-run queue remains capped at 20. Two live frontends no longer indefinitely block manifest/Git checks.

## Reviewed recipes and actual blockers

| Project/service | Classification | Scope / evidence |
|---|---|---|
| EnglishFlow frontend | VERIFIED | React18/Vite5, fixed `127.0.0.1:15182`, `configFile:false`, isolated env/cache/vendor output; real browser home renders |
| Interview Practice frontend | VERIFIED | React19/Vite8, fixed `127.0.0.1:15181`, config-free isolated frontend; real browser sign-in screen renders |
| Interview Practice backend | BLOCKED | `server/Program.cs` calls catalog seed/reconcile regardless of Development; SQL/no-seed isolated backend recipe not accepted |
| EnglishFlow optional services | NEEDS_CONFIGURATION | `server/local-services.mjs` uses optional local tutor/game service; frontend recipe intentionally does not proxy an existing service on4180 |
| Knowledge / Career / remaining registry projects | NEEDS_REVIEW | No reviewed full service recipe; database/startup/configuration effects require application-specific acceptance |

EnglishFlow's config reads `loadEnv(process.cwd())` and proxies an existing service; the profile bypasses this config. Default app build scripts are not run. Installed TypeScript JSX transformation works without React config execution. App source imports JSON from `public/`; dev profile disables Vite public import rejection and maps only the app's known public asset URL groups. Existing files are served, not copied or modified.

Actual browser checks found the old Interview HTTP-only recipe did not render: React CommonJS modules lacked named exports with Vite dependency optimization disabled. Both recipes now prepare reviewed React ESM wrappers in a fresh runtime. EnglishFlow uses the installed esbuild API; Interview uses Vite's vendor-only library build with explicit fresh output and `emptyOutDir:false`. No application build/source output is targeted. Vite optimizer discovery remains disabled because its normal temporary cache workflow deletes files. Manifest/config/lock/tool/React entry fingerprints are pinned and checked again after queue wait. EnglishFlow's reviewed esbuild executable is bounded at16MiB; no package install or lifecycle hooks run.

## Verification and retained evidence

All artifacts are under `tests/artifacts/deep-orchestrator-20261208` (174 files, 15,044,668 logical bytes at final measurement; includes failed probes, retained). No deletion was performed.

- `python -X utf8 -B tests/check_orchestrator.py`: PASS. Latest `contracts-466a08b8-73a3-4346-98ba-de622f495f05/result.json`: topological order, cycles/missing/duplicate IDs, health propagation, readiness timeout, reverse stop, newly-owned rollback, preexisting service preservation, atomic concurrent operation rejection, history/restart interruption.
- `python -X utf8 -B tests/check_orchestrator_live.py`: PASS. `live-168f5c13-90ce-490b-a552-9900df5417e0/result.json`, browser text and15181/15182 screenshots: both real frontends, HTTP readiness, browser render without page errors, bounded logs, manifest check with two live services, English restart/new run, stop, external occupied port untouched, unrelated control process unaffected, original EnglishFlow dist/Interview wwwroot file size+mtime sets unchanged.
- Existing `tests/check_runner.py` executed unchanged in memory except its artifact base was redirected into this sprint directory: PASS. `runner-b24ceb56-b13e-4b47-8152-0bb28746e181`: cancellation/timeout/redaction/interruption/path/Git-filter/external process contracts.
- Initial browser/runtime probes are retained, including `english-probe5.json` successful English home render and earlier failed probes. An initial browser script had a syntax error; final corrected live test passed. No source/DB changes were made to hide these failures.

All R1-owned frontend/browser/control processes were stopped in `finally`; no background test service remains from this slice. Other agents independently own their test runtimes. Two frontends share React/Vite technology; .NET/Next/database profiles remain explicit blockers rather than claiming cross-stack acceptance.

## Additional deletion guard verification

The coordinator subsequently prepended a strict Node filesystem deletion guard before Vite/esbuild imports in reviewed recipes. Existing targets passed to `unlink`, `rm`, `rmdir`, their sync variants and promise variants now fail with `TUNGOS_NO_DELETE`; missing forced-rm is a semantic no-op. A nine-method sentinel regression passed (`guard-e13172f1b0f341fc9d36bd3100a640f9`). The live two-frontend suite passed again under this guard (`live-51671a99-c913-4995-883c-c3da8d28ec1c`), with no blocked Node deletion request and original app output snapshots unchanged. These observations cover the guarded Node APIs and observed source outputs; they do not instrument native esbuild/rolldown filesystem internals. Earlier unguarded probe evidence remains retained and is not retroactively called guarded.
