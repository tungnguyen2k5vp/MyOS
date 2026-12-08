# Independent final F7/F8 review

Scoped disposition: **ship** for the wired Context Pack / Quality / OpenAPI / Repository Research paths reviewed below. This does not certify every application, every source grant, every build/plugin or Automation/Storage UI outside this pass.

## Fresh independent evidence

Added runnable `tests/check_developer_hub.py` + browser companion `tests/check_developer_hub.cjs`. They create a small new workspace, isolated Hub database and a local readiness HTTP fixture; no main15173 state is read/mutated and no real GitHub requests occur. Chrome and the already-installed Playwright are reused. All fixtures remain.

Final PASS: `tests/artifacts/developer-hub-18b496446c5b4c67879b5f832d5a97d9/api-result.json` and `browser-result.json`. Earlier first complete PASS and captures remain at `developer-hub-7ca3b2a88b0440cc940480e22bc99b8a`. Final captures were opened and inspected, including desktop context/quality and mobile research conflict/comparison; the earlier full set covered desktop/mobile context, OpenAPI, research editor and comparison.

API checks: unauthenticated access403; wrong Host/Origin/cross-site requests403; wrong CSRF403; context traversal/private input/missing preview400; preview includes applicable AGENTS; export redacts synthetic secret assignments; Quality reports NOT_RUN without run evidence; OpenAPI read requires auth; unsafe GET and POST probes400; only fixed declared `/api/health` reaches the local fixture; stale research revision409; compare/export and annotation persistence pass. No remote request transport is used. Raw pairing/session credentials are not persisted in the result files.

Browser checks at1440 and390px: working preview/export/copy/download; source JSON displayed as text (a deliberate `<img onerror>` description creates no image element); allowed readiness GET and UI document registration; research collection/tag/note/favorite/watchlist persistence; stale409 retains unsaved text; selected repository comparison and Markdown download. No page JS errors, no external requests and no viewport horizontal overflow. The research comparison uses the existing horizontally scrollable table on mobile. Existing pale-blue/Segoe/native form conventions remain intact; long forms are usable and labeled. No redesign or root UI edits were made by this reviewer.

Harness corrections, not concealed product fixes: initial attempt waited on a hidden pairing field, so the browser now creates its own authenticated test session through the normal API before navigation. Clipboard and textarea/download comparisons normalize Windows CRLF; text content is equal after native newline normalization. Failed attempts and their isolated data remain. Final captures scroll to the top and blur prior controls to avoid treating full-page sticky rail/focus positioning as UI defects.

## Security/race review follow-through

Earlier independent review sent the coordinating agent: per-ID disconnect race; cancellation poisoning integration state/cooldown; source filtering after connection cap; malformed career metadata/reference input handling; and non-transactional connection-count cap. Coordinating agent reports regression tests passed in `tests/check_integrations.py`. Follow-up source inspection confirms shared per-ID disconnect locking, cancellation checks before state persistence and transactional cap/credential insertion. No personal grant or source data was used by this pass.

## Build guard claim audit

Read `build_safety.py`, `recipes.py`, `tests/check_build_safety.py`, the retained12-operation result `tests/artifacts/final-build-orchestrator/guard-30af414e-3c93-4886-b148-fd326fabcdee/result.json`, and `final-build-orchestrator.md`. Actual code composes `NO_DELETE` with Node write confinement before reviewed tool imports. The test covers allowed owned output and denied write/append/open/rename/rm/unlink/link/junction/hardlink/FileHandle/child-command operations, with sentinel hash and outside-target preservation.

The documented ceiling is accurate: JavaScript filesystem guards are not an OS sandbox and do not instrument arbitrary native plugin/esbuild filesystem calls. Unproven application `project.build` recipes remain blocked; config-free vendor preparation does not prove arbitrary app-build safety. No new heavy build was run for this review. Knowledge incident restoration remains UNKNOWN where an exact original baseline was unavailable; no historical limitation was relabeled as pass.

No material new defect was found in this scoped pass. API authentication/permissions were checked on isolated synthetic data; personal production integration readiness remains separately gated by real owner grants.
