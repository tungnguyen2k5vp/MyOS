# TungOS 1.0 — checkpoint đang nghiệm thu

Sprint vẫn đang chạy; chưa tuyên bố STABLE hoặc đóng mọi gate. [Remaining Work Matrix](../../plan/remaining-work-1.0.md) giữ việc bắt buộc và blocker riêng.

- Core15173 đã backupv2 và nạp checkpoint mới: instance `7fb205562da94470b522b541ccf2c7c9`. Kiểm tra runtime.json/health trước thao tác; các thay đổi sau checkpoint cần lần nạp cuối.
- Backup trước nâng: `.tungos-data/backups/20261208T033651-422d8a7f`, cả3SQLite integrity=ok.
- Snapshot đọc mới:25ID/13dirty/1URL/0active/0lịch bật/18notification;287NEEDS_REVIEW+100BLOCKED_RIGHTS/0review/0receipt/0grant. [Baseline](../../../../_tungos_audit-20261208/final-baseline-1ff146e4245e44a08634c95e1ade286c.json). Không nhập fixture vào runtime chính.
- F1/F2: guard ghi/xoá Node + realpath/link/hardlink/childspawn preflight; native build chưa đủ isolation vẫn BLOCKED. Managed EnglishNode + KnowledgeASP.NET + PostgreSQL thử có định danh/ownership đã qua thực tế. [Build/orchestrator](final-build-orchestrator.md).
- F4/F5: HSK sealed history/restart/newversion; Education review sheet/atomic hash-rights checks; Expo native grammar compatibility đã kiểm tra, chưa thiết bị thật. Interview SQL mặc định no-seed/no-migration, manual history/reference đã qua. [Education](final-education.md), [Interview](final-interview.md).
- F3: Knowledge filter/pagination/readiness/activeversion/owner/revoke thực đã qua; adapter+UI đang nghiệm thu cuối. [Knowledge](final-knowledge.md).
- F6/F7/F8: shared bounded search workers/generation/abort, typed references, CtrlK; local toolkit/regex timeout; context preview/export/quality/OpenAPI/port; repo research/compare/export. Đang kiểm tra browser tổng hợp. [Developer/research](final-developer-research.md).
- F9/F10: cancellation/templates/quality report/validation; artifact/cache/proposal/profile backup đã có checks. HSKSQLite và InterviewCOPY_ONLY→newrestore đã qua; Knowledge/Career thiếu pg_dump/pg_restore18 được xác minh. [Automation/storage](final-automation-storage.md).
- Soak30phút runtime riêng đang chạy; báo đúng thời lượng và snapshot mã khi xong. Không gọi stability ngắn trước đó là long soak.
- Giữ nguyên incident Knowledge và bất định bảo toàn trước đây. Dữ liệu cá nhân cần người dùng backup/deploy appnguồn và cấp grant;287câu cần chuyên gia,100NC cần căn cứ quyền.
