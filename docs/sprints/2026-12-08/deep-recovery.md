# Coordinated TungOS backup and restore — 2026-12-08

Implemented a common quiescent snapshot of the existing core/tasks/education SQLite databases. Backup temporarily reserves each database's writer in fixed order, copies from separate read-only connections, validates the copies and always releases reservations. The app is not shut down and no external app process/database is touched.

## Contract

`Registry.backup(include_exports=False)` keeps the existing no-argument behavior. The optional value must be a boolean. Its schemaVersion2 manifest includes `appVersion`, timestamps, coordination mode/order/deadline, per-database byte size/SHA-256/table record counts/reference checks/integrity, exact backup scope and optional immutable export artifact metadata. Existing `integrity`, `path`, `created_at` fields remain compatible. `backup_history()` reads bounded manifests and counts selected export bytes/files too.

Writer reservations use dedicated `mode=rw` SQLite connections and `BEGIN IMMEDIATE`, ordered `core.sqlite3` → `tasks.sqlite3` → `education.sqlite3` for files that exist. Each reservation waits at most one second. After all are reserved, a 20-second deadline covers copying and validation (SQLite progress handler interrupts long integrity/count work). `Connection.backup()` reads through separate `mode=ro` connections; it never copies from the lock connection's uncommitted transaction. Every failure releases all reservations in reverse order using rollback/close. Those connections perform no data changes: rollback only releases the reserved writer lock.

All three copied databases therefore represent the state at a common period while no database writer can change them. This does not retroactively make a multi-step business operation atomic if it had already committed only part of its work. Future operations spanning databases must reserve ALL databases in this same order before changes. The concurrent linked-writer check follows that contract. Existing one-database operations require no new application lock plumbing.

If a timeout/copy/check fails, already-created artifacts stay retained without a completed manifest; history ignores incomplete directories. The error explains that writers were resumed and retry is needed. Backup is not a backup of the entire ecosystem. Scope excludes credential files, pairing/session state, separate runtime/log files and app-owned databases/uploads/CV. Bounded redacted task logs stored in tasks.sqlite3 are part of the copied task history. No credentials directory or arbitrary file selection is copied.

## Optional education exports

With `include_exports=True`, backup selects exports recorded in the frozen education database: at most100 artifacts, each16MB maximum, aggregate64MB. Only names `<64 lowercase hex>.json` under the confined `education-exports` directory are copied. JSON canonical hashes must agree with `edu_exports.hash`; raw bytes/SHA-256 and content hash are recorded in the manifest. Symlinks/junctions and path escapes are refused.

A recorded export with no file is listed in `missingIds`, never represented as copied. This can occur if a prior export committed its DB row before its file finished writing; a partial file that does not match fails the backup rather than publishing corrupt bytes. Export payloads remain in the education database. No education source files, media trees, private app uploads or browser progress are swept into this scope.

## Restore and rehearsal safety

`scripts/restore.py` verifies the bounded manifest, supported schema version, all listed database checksums/sizes, SQLite integrity, table counts and relationship checks BEFORE creating a destination. Checks include productivity→project IDs, education sources/versions/items/reviews/batches/links/receipts and canonical export payload hashes. Optional export names, sizes, raw/canonical hashes and DB references are also checked before writes. Restore accepts only a NEW destination and never extracts arbitrary paths or overwrites an existing directory. Originals are opened read-only and their hashes remain unchanged.

For schemaVersion2, `checksumVerified=true`. Legacy manifests without a schemaVersion remain supported as version1 with `checksumVerified=false`; SQLite integrity/count/reference checks still run, but no absent checksum or coordination proof is invented. Unknown future manifest versions are refused.

The new core copy receives its new data_root and global `scheduler_settings.enabled=false` before any Hub/Operations startup. Individual restored schedule records retain their original enabled state/history; global disabling prevents overdue replay in the rehearsal. The restore report records this explicit policy and the previous global setting. Re-enabling requires deliberate review. Credentials are excluded, so protected integrations need reconnecting through their own supported grant flow.

## Executed checks

- `python -X utf8 -B tests/check_core.py`: existing HTTP/auth/discovery/persistence/three-DB backup checks passed. Retained `core-fa08d9b6-c058-491c-84d6-77f515fe7e4a`.
- `python -X utf8 -B tests/check_restore.py <new schema2 backup>`: table counts/integrity/original hashes, existing-target refusal, no secret/credential restore and scheduler disabled passed. Retained `restore-aaee5e56a5f84595b3bf9a9df3527c29`.
- `python -X utf8 -B tests/check_coordinated_backup.py`: final [result](../../../tests/artifacts/coordinated-backup-98ba3b8dc7664e9d8eeaffae520af857/result.json), one bounded fixture root containing its copies and corrupt-input negatives. Concurrent writers changed one generation across all three databases with deliberate pauses between changes. Backup cuts1,3,9 each had the SAME generation in all three copies. A held education writer caused the bounded timeout; core writer acquisition succeeded immediately afterward, proving earlier reservations released.
- The same check verified opt-in/opt-out export copying, raw/canonical hash and DB references, private pairing/credential sentinel exclusion, registry IDs/productivity references/notification read state/task history preservation, and restore checksums/counts/references.
- Corrupted DB bytes, false table counts, actual dangling productivity→project references and `../pairing-secret.txt` export names were refused before destination creation. All hostile fixtures were retained; none were deleted to hide failures.
- Restored Hub started on an ephemeral loopback port and `/health` returned200. Operations.start was called only after asserting the restored global scheduler was disabled; the overdue enabled per-schedule fixture did not replay or create a backup. That owned HTTP server and scheduler were closed normally.

Browser UI access is coordinator-owned; this check proves actual startup/HTTP plus replay prevention, not rendered browser acceptance. No runtime-main backup or restore was performed in this slice. All modifications are limited to `core.py` backup/history/shared verification helper, `scripts/restore.py`, focused recovery tests and this report. No data deletion/reset/clean/stash, app shutdown, migration/seed on existing user DB, external app backup or dependency install ran.

## Bounded local stability/performance baseline

`python -X utf8 -B tests/check_stability.py` passed against one NEW small fixture: two registered synthetic source projects, four project notes and three TungOS SQLite stores. No scheduler/task/service/provider or external app was started. After eight warmup reads,64 authenticated GETs at concurrency4 covered projects/overview/local search/health (16 each), while one actual authenticated coordinated-backup POST ran concurrently.

[Measured result](../../../tests/artifacts/stability-b82b5dba3eb34d0ca1747dad02b6d263/result.json): total measured wall 0.109 s; GET p50 3.51 ms, p95 21.57 ms, max 29.42 ms; backup 38.65 ms overlapped 27 reads. Zero HTTP errors or SQL lock failures; exactly one three-DB backup; no duplicate run/service/schedule records. After normal server/Hub close, no owned thread or process remained.

Native Windows GetProcessMemoryInfo/GetProcessHandleCount observations: RSS34,635,776B before measured reads,34,926,592B after reads and35,209,216B after close; handle count165→165→161. Post-close RSS delta573,440B and handles−4 are observations, not a memory-leak verdict or absolute pass threshold: Python/module/allocator caches can retain memory. This0.1-second small-fixture burst is a bounded concurrency baseline, not a long-running production soak, large-dataset benchmark or proof of ecosystem-wide performance. No real app cluster/runtime data was touched. Fixture and every measurement remain retained.
