# Windows data ACL fix

`local_security.harden_data_root(data_root, trusted_parent, backup_parent=existing_directory_outside_data_root)` is intended for startup before opening SQLite or accepting pairing/grant credentials. Supply configured trusted paths, never HTTP request paths. Failure must stop startup/credential acceptance. The helper does not touch global ACLs or owners and never deletes files.

It validates the complete owned tree before changing it, rejecting ancestor/descendant reparse points and multiple hardlinks. It creates a private rollback directory, saves original owner/group/DACL SDDL and file identities, flushes it, then applies protected native Windows DACLs allowing only current-user SID and SYSTEM full access. Existing children are protected before their parents; later ordinary files inherit the private parent DACL. The returned JSON enables deliberate operator rollback; no automatic rollback can broaden access on failure. Caller must serialize startup and credential creation; path-based Windows calls are not a defense against a hostile concurrent process already running as the same user.

Actual Windows fixture PASS: `tests/artifacts/windows-acl-e15b9fee8f5441c5959c742b22416800/result.json`; runnable check: `python tests/check_local_security.py`. It inspects actual protected DACLs/owners, unchanged bytes, current-user DPAPI decryption, synthetic source-grant hash/revocation preservation, SQLite write and future-file inheritance. Hardlink, junction and invalid boundary inputs fail before tree changes. No live source grant service was used by this isolated check. Main runtime application and startup/connect wiring remain with the root agent; this subagent did not apply ACLs to main or other agents' runtimes.

## Áp dụng vào TungOS

Thư mục dữ liệu chính và file mã ghép phiên trước đó kế thừa quyền của `Authenticated Users` và `Users`. TungOS đã lưu SDDL gốc ở thư mục audit riêng rồi áp dụng DACL cho tài khoản Windows sở hữu và SYSTEM. Khởi động xác minh data root thuộc workspace đã cấu hình. Khi lưu token, adapter xác minh DACL của thư mục và file DPAPI. `doctor.py` báo kết quả dưới `windows_data_acl`.

Lượt khởi động chính đã qua ghép phiên, backup integrity của ba SQLite và kiểm tra browser. Phạm vi DACL chỉ áp dụng dữ liệu TungOS. [Kiểm tra Windows mới](../../../tests/artifacts/windows-acl-bdddca8fb2724408b1138cb426b56a7a/result.json) · [SDDL trước khi đổi](../../../../_tungos_audit-20261208/acl-rollback-9c90af76696240988bb83732ee2cf6af/old-security.json).
