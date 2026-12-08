# Native PostgreSQL backup/restore completion

PASS: the earlier missing native-client environment gap is resolved without installation or global PATH changes. Source chain: PostgreSQL official Windows downloads → EnterpriseDB official binaries page → `https://get.enterprisedb.com/postgresql/postgresql-18.7-3-windows-x64-binaries.zip`. Final URLs stayed on the official PostgreSQL/EDB hosts. The single 389,502,595-byte archive is retained; SHA256 `94467cc84fef454fd38706fe22596065bf3deab6e45e3514e8aeae5111db6523` exactly matches the vendor HTTPS `.sha256` file. No installer was executed.

Tools base: `D:/ReactJS/.tungos-test/pg18-client-tools-7ad528d38b9c42be85980072fa0847dd`. `provenance.json`, retained vendor page/hash/archive, `tools-sha256.json` and `authenticode-final.json` provide exact provenance. Fixed ZipFile entry allowlist extracted only pg_dump.exe, pg_restore.exe and eight required DLLs; no extractall/path traversal. Both EXEs have Authenticode **Valid**, publisher **EnterpriseDB Corporation**, and report PostgreSQL **18.7**, matching the actual source server **18.7**. All other archive entries remain unextracted.

Native execution proof: `native-backup-6f69d8e7f76a45b0b80c398b1b3316b1/result.json` under the tools base; runnable retained `check-native-backup.mjs`, native command logs, source/new-DB ownership markers and `acl-proof.json` sit alongside it. The new tools tree was hardened before downloads; actual backup directory/files were verified to allow only current-user SID and SYSTEM. Credentials were consumed from private markers in process memory/environment, never command arguments or result logs.

| Marked source | New retained restore | Tables / rows / constraints |
|---|---|---|
| knowledge_grants_1a9400313215403da5e3c819c0f8abd5 | knowledge_native_restore_8e8fa3d6ea6f4d23b1712d530c530cdc | 13 / 248 / 118 |
| career_test_a3bb6590b64c40188ba868eacfc6cecb | career_native_restore_bb73d09430e4484b97a1e8a50440ba3e | 33 / 168 / 239 |

Knowledge custom archive: 48,054 bytes, SHA256 `0fe443c386aeb18144551c75b200f5969c50c8c8c8a5d5321d3f0ea730690274`. Career custom archive: 82,640 bytes, SHA256 `6743add9e0b7ca194c9bb35e6d20f5b6ba851b3f62f9f7912a7849f1220b8e87`.

Each source client opened a read-only repeatable-read transaction and exported its snapshot. Table counts and ordered per-row JSON content checksums were collected in that transaction, and native pg_dump used the same exported snapshot. New GUID-named databases were created from template0; native pg_restore ran with exit-on-error, single-transaction, no-owner and no-privileges. Every restored table count/content checksum and constraint identity/type/validation flag exactly matches that snapshot. Native restore success validates archive readability; SHA256 records retained archive bytes. This does not claim a comprehensive production integrity/security/performance audit or owner/ACL-role replication. The two databases use separate consistent snapshots, not one atomic cross-database snapshot; live source writes after snapshot may differ legitimately.

Only the two explicitly marked synthetic Knowledge/Career sources were dumped. New databases and archives remain. Existing/user databases were not migrated, seeded, restored over or otherwise written; no server stop/start/adoption or global configuration change occurred. PG56600 remained externally owned by operations and running. Main TungOS data stayed read-only. No blanket deletion-compliance claim is introduced; earlier Knowledge build incident remains documented separately.
