# Career integration verification — 2026-12-08

VietCareer existing application APIs passed an isolated synthetic JD → CV/profile versions → preparation notes/history check. This verifies the unchanged application route handlers and authentication through a native loopback HTTP test host; a full Next server, rendered UI, AI tailored CV/PDF and Interview Practice synchronization remain NOT_VERIFIED.

Evidence: [retained check](../../../tests/artifacts/career-43ce7695e70f4e01957c767b666309bf/check.mjs) and [result.json](../../../tests/artifacts/career-43ce7695e70f4e01957c767b666309bf/result.json). Run from `D:/ReactJS/VietCareer AI/product`: `node --import tsx D:/ReactJS/TungOS/tests/artifacts/career-43ce7695e70f4e01957c767b666309bf/check.mjs`. The test requires the explicitly isolated PostgreSQL cluster and creates a new retained database on every run; it never loads app `.env.local`, starts workers or performs cleanup.

## Isolation and reuse

Read prior `D:/ReactJS/_tungos_audit-20261207/career.md`, VietCareer root AGENTS.md, actual route/auth/store code and Interview Practice startup. The prior audit was static NOT_RUN evidence. The retained PostgreSQL isolation manifest identifies `D:/ReactJS/.tungos-test/postgres-2457798ec24b4267a1cf9a2960a86181/cluster`, port 56600, separate Career credentials. `SHOW data_directory` matched that exact cluster before creating anything. Existing `career_test_949c9dc588` had zero public tables, so no previous Career live integration was reusable.

Created NEW `career_test_1434d573538f445ea8fafb20584f5a9a`; applied existing app schema migrations only to that new database, without running the app migration launcher or loading real configuration. No migrations targeted prior databases. All records are explicitly labeled SYNTHETIC; signup uses an `example.invalid` address and a fresh random password. Auth cookies were issued for that new fixture account, used only in memory by this harness, and never copied from another app/browser or saved in evidence. No real CV, user profile files, email/send API, crawler, AI provider, ChatGPT-plan session or existing user database was read or used.

## Executed API evidence

| Operation | Verified behavior |
|---|---|
| GET `/api/workspace` without fixture session | 401 |
| POST `/api/auth/sign-up/email` | Fresh synthetic account and app-issued session |
| POST `/api/data`, `save_job` | One synthetic JD saved; identical replay returns same ID and duplicate=true |
| POST `/api/data`, `save_profile` | Two immutable synthetic CV/profile versions retained with one explicitly synthetic confirmed claim |
| POST `/api/data`, `update_job` | Saved → Preparing plus later note revision, with three retained application events |
| Stale version update | 409; newer notes preserved |
| Applied without confirmation | 422; submitted count stays zero; no application sent |
| GET `/api/jobs/:id`, `/events`, `/api/workspace` | Current notes, history and profile versions agree |
| Independent PostgreSQL reconnect | Durable counts: 2 profile versions, 1 job, 3 events, 0 tasks |

“CV” above means app profile/CV facts and their version history. It does not claim generated/tailored resume artifacts or PDF export. Notes use saved-job preparation/history APIs; `save_interview_notes` requires an interview artifact, so that separate artifact flow was not claimed. Provider and worker were disabled/not started.

## Process and preservation record

The test cluster was stopped before this work. First `pg_ctl start` inherited PostgreSQL default 5432 rather than manifest port 56600; its exact owned cluster process PID 6172 was stopped, then restarted with explicit `-p 56600 -h 127.0.0.1`. No configuration file was overwritten. `SHOW data_directory` then verified isolation. The initial HTTP shim attempt failed because it set cookie headers after writeHead; the corrected retained harness passed on a newly created database. The failed attempt's synthetic database remains retained too; nothing was reset or removed.

The fixture HTTP host closed at test completion and Node exited; its ephemeral HTTP port and Node PID were not captured in this run. PostgreSQL PID 23828 on 127.0.0.1:56600 was verified by its exact command line before stopping. The exact PostgreSQL cluster started here was stopped with `pg_ctl stop -D <verified cluster> -m fast -w` after coordination confirmed no other test needed it. Port 56600 has no remaining listener. Database files, logs, credentials and every fixture remain in place. No application source edits, dependency installs, default builds, seed command, deletion or cleanup ran. Existing Interview Practice untracked `web/tests/` was preserved.

## Integration ceiling

VietCareer owns profile versions, saved jobs, notes and application events. Core may link/open the source app; a production data adapter remains blocked by the absence of a narrow documented service grant. Existing APIs require app sessions plus mutation Origin/owner checks. Do not borrow browser cookies or infer owner identities across products.

Interview Practice's browser-local preparation is separate from server interview history. Its Program.cs calls catalog.SeedAsync at startup and Development also migrates/seeds auth; no safe no-seed startup contract was found, so it was not launched against any existing database. A separate synthetic SQL Server fixture with an explicit no-seed entry point is needed for live interview execution evidence. Resume-Matcher was not started because its startup can import/migrate existing local data. These limits do not block the verified VietCareer storage/history path.
