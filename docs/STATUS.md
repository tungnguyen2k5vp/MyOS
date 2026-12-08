# TungOS 1.0 — kiểm toán độc lập 08/12/2026

**PREVIEW_READY** cho mã đã sửa và nghiệm thu cô lập. Gate A, C, F và G đạt theo phạm vi báo cáo. Gate B, D, E, H, I và J còn giới hạn. Runtime chính 15173 vẫn chạy checkpoint trước kiểm toán. 25 project ID và 387 dòng staging khớp bản backup, với 0 grant cá nhân và 0 lịch bật. [Phát hiện, bằng chứng và công việc còn lại](audit/independent-release-1.0.md) · [Matrix hiện hành](plan/remaining-work-1.0.md)

---

# TungOS 1.0 PREVIEW — checkpoint trước kiểm toán 08/12/2026 (Asia/Bangkok)

- **Core:** `http://127.0.0.1:15173`, PID `21416`, instance `386f7f7c8d21495a9df01d24d58987d8`. Mở `TungOS.cmd`, hoặc dùng mã ghép phiên ở `.tungos-data/pairing-secret.txt` khi vào URL trực tiếp. Doctor kiểm ACL và ba SQLite đạt. [Thiết lập](setup-1.0.md).
- **Nghiệm thu:** 34/38 yêu cầu qua kiểm chứng. Có 2 mục chờ quyền/người duyệt và 2 mục chờ môi trường thiết bị/runtime. Chuỗi Career đã đi từ JD và CV đúng version đến đánh giá, việc học, tài liệu, lịch sử Interview và dashboard trên các app/DB thử. Các host thử đã dừng đúng ownership. [Báo cáo gate A–J và việc cần làm](sprints/2026-12-08/final-release.md) · [Chuỗi Career](sprints/2026-12-08/final-career-chain.md).
- **Dữ liệu:** 25 project ID và 387 ID/row học liệu khớp baseline. Giữ 287 câu chờ duyệt và 100 mục chặn quyền. Runtime chính có 0 lịch bật, 0 task đang chạy, 0 grant cá nhân. [Đối chiếu chỉ đọc](../../_tungos_audit-20261208/release-final-readonly-c4a0c6b8c01a42e3a0f28e0097a0a6c3.json).
- **Khôi phục:** backup V2 `20261208T063934-ecc3623d` đủ ba SQLite. Restore ở đích mới khớp checksum và giữ scheduler tắt. Browser chính và bản restore qua 17 route desktop/mobile. [Bản restore](../tests/artifacts/release-restore-81acd4e5a9934279b7b7c2ce7ff560b6/restore-report.json) · [Browser chính](../.impeccable/review/ui-p1y7La/browser-check.json).

---

# Checkpoint 13:41 ngày 08/12/2026 (Asia/Bangkok)

Core mới đang phục vụ tại `http://127.0.0.1:15173`, PID `17972`, instance `c6c316bffe2249e3980f496a7f57aa93`. Đã xác minh instance cũ trước khi dừng, đọc overview từ instance mới và kiểm tra 17 route trên Chrome ở 1440px và 390px. [Kết quả browser](../.impeccable/review/ui-p1y7La/browser-check.json).

Backup V2 `20261208T063934-ecc3623d` có ba SQLite đạt integrity. Bản restore mới đã kiểm checksum, mở được 17 route và giữ scheduler tắt. [Restore](../tests/artifacts/release-restore-81acd4e5a9934279b7b7c2ce7ff560b6/restore-report.json). Hai bộ dữ liệu thử Knowledge và Career đã qua `pg_dump`/`pg_restore` 18.7 từ bộ EDB xác minh hash và chữ ký. [Bằng chứng PostgreSQL](sprints/2026-12-08/final-native-postgres.md).

Profile thử HSK, Interview và MiniErp đã qua start/readiness/stop. Career Next và worker thật đã qua readiness. Đăng ký Career đã phản hồi 200 sau khi thay fork Next bằng hàm Next đã pin trong cấu hình thử. Luồng save profile tiếp tục được kiểm tra với bản sao nguồn riêng. [Profile thử](sprints/2026-12-08/final-build-orchestrator.md).

Hồi quy phát hiện lịch sử có thể ghi `interrupted` từ bản đọc cũ sau khi workflow huỷ xong. Core đã lưu trạng thái cuối và trả lease trong một giao dịch, đồng thời đọc lại row trước khi kết luận gián đoạn. Test ca đọc trễ và soak thêm 5 phút đều đạt. [Regression](../tests/artifacts/final-automation-storage/cancel-d558bc07-92f7-4f11-a495-0254ac09ba96/result.json) · [Soak](../tests/artifacts/soak-6f26ac5f09c943f29b0f92267c1963b8/result.json).

Core chính còn 25 dự án, 0 dịch vụ chạy, 0 lịch bật, 287 câu chờ duyệt, 100 mục chặn theo quyền và 0 grant cá nhân. ACL Windows đã giới hạn dữ liệu TungOS cho tài khoản sở hữu và SYSTEM, có bản SDDL để đối chiếu. Còn chờ nghiệm thu chuỗi Career và dừng các host thử đã xác minh ownership. [Bảng công việc](plan/remaining-work-1.0.md) · [ACL](sprints/2026-12-08/windows-data-acl.md).

---

# Checkpoint nghiệm thu trước đó

Nội dung dưới đây ghi trạng thái ở thời điểm checkpoint cũ. [Remaining Work Matrix](plan/remaining-work-1.0.md).

- Core15173 đã backupv2 và nạp checkpoint mới: instance `7fb205562da94470b522b541ccf2c7c9`. Kiểm tra runtime.json/health trước thao tác; các thay đổi sau checkpoint cần lần nạp cuối.
- Backup trước nâng: `.tungos-data/backups/20261208T033651-422d8a7f`, cả3SQLite integrity=ok.
- Snapshot đọc mới:25ID/13dirty/1URL/0active/0lịch bật/18notification;287NEEDS_REVIEW+100BLOCKED_RIGHTS/0review/0receipt/0grant. [Baseline](../../_tungos_audit-20261208/final-baseline-1ff146e4245e44a08634c95e1ade286c.json). Không nhập fixture vào runtime chính.
- F1/F2: guard ghi/xoá Node + realpath/link/hardlink/childspawn preflight; native build chưa đủ isolation vẫn BLOCKED. Managed EnglishNode + KnowledgeASP.NET + PostgreSQL thử có định danh/ownership đã qua thực tế. [Build/orchestrator](sprints/2026-12-08/final-build-orchestrator.md).
- F4/F5: HSK sealed history/restart/newversion; Education review sheet/atomic hash-rights checks; Expo native grammar compatibility đã kiểm tra, chưa thiết bị thật. Interview SQL mặc định no-seed/no-migration, manual history/reference đã qua. [Education](sprints/2026-12-08/final-education.md), [Interview](sprints/2026-12-08/final-interview.md).
- F3: Knowledge filter/pagination/readiness/activeversion/owner/revoke thực đã qua; adapter+UI đang nghiệm thu cuối. [Knowledge](sprints/2026-12-08/final-knowledge.md).
- F6/F7/F8: shared bounded search workers/generation/abort, typed references, CtrlK; local toolkit/regex timeout; context preview/export/quality/OpenAPI/port; repo research/compare/export. Đang kiểm tra browser tổng hợp. [Developer/research](sprints/2026-12-08/final-developer-research.md).
- F9/F10: cancellation/templates/quality report/validation; artifact/cache/proposal/profile backup đã có checks. HSKSQLite và InterviewCOPY_ONLY→newrestore đã qua; Knowledge/Career thiếu pg_dump/pg_restore18 được xác minh. [Automation/storage](sprints/2026-12-08/final-automation-storage.md).
- Soak30phút runtime riêng đang chạy; báo đúng thời lượng và snapshot mã khi xong. Không gọi stability ngắn trước đó là long soak.
- Giữ nguyên incident Knowledge và bất định bảo toàn trước đây. Dữ liệu cá nhân cần người dùng backup/deploy appnguồn và cấp grant;287câu cần chuyên gia,100NC cần căn cứ quyền.


Checkpoint: 08/12/2026 10:53 Asia/Bangkok

---

# Trạng thái TungOS — deep integration 08/12/2026

Checkpoint sau kiểm tra lúc **09:50 Asia/Bangkok**, ưu tiên hơn checkpoint08:45 và07/12 được giữ bên dưới. Bản dùng thử có nghiệm thu kỹ thuật/tích hợp fixture; **chưa stable, chưa hoàn tất R1–R14**.

- **Đang chạy:** http://127.0.0.1:15173, PID33916, instance `75a5183fc1964ddfb5bfd054d2a90f92`. Kiểm tra lại runtime.json/health trước thao tác.
- **Bảo toàn:** đủ25ID project so với baseline;13dirty,1URL cấu hình;0service/0lịch bật,1lịch cũ tắt,18notification cũ. Runtime chính có287NEEDS_REVIEW +100BLOCKED_RIGHTS,0review,0grant,0fixture import/publish. Source hashes vẫn khớp.
- **Mới:** Application Orchestrator/profile/dependency/readiness/rollback; owner grants Knowledge+Career và DPAPI adapter/federated search; EnglishFlow runtime pack import chính thức; queue/editor/export học liệu; Career Next thật/manual assessment/practice/nativeCVPrint-PDF; lịch once/daily/weekly/workflow; coordinated backupv2/exports/restore; productivity transfer; Setup/Apps/Integration Center; bounded artifact inventory và read-only doctor.
- **Bằng chứng:** [báo cáo sprint và bảng nghiệm thu](sprints/2026-12-08/deep-release.md), [runtime/backup/listener](../../_tungos_audit-20261208/deep-live-final-b5219322f0f0498d8830773eb416de87.json), [so sánh ID](../../_tungos_audit-20261208/deep-id-verification-518ef271d8b04447865ed46ec5569efd.json), [main17route desktop/mobile](../.impeccable/review/ui-00yHmq/browser-check.json), [8flow fixture](../tests/artifacts/ui-flows-7ede62a187d74d2c9e3781961bfdfd77/flows.json).
- **Backup cuối:** `.tungos-data/backups/20261208T024842-e656cd2b`, common SQLite writer reservation,3DB integrity=ok, checksum/count/reference manifestv2, optional export scope. Restore mới `tests/artifacts/deep-final-restore-0e7aae596952480dbe68591c12078ad1`, checksumVerified=true, scheduler=false; [17route restore browser](../.impeccable/review/ui-4mlARz/browser-check.json) PASS, không replay lịch.
- **Kiểm tra:** core/runner/Windows tree/operations/GitHub/API/search/Education/HSK service/calendar/productivity transfer/node guard/coordinated backup/path/restore/source grants/browser/stability ngắn PASS. Chi tiết lệnh/artifact trong báo cáo sprint. Reviewer UI độc lập: finding Apps prose English đã sửa, verdict **ship cho finding đó**;17route0JSerror/overflow, path contrast5,77:1.
- **Process thử:** frontend15181/15182, Knowledge15186, CareerNext15187, PostgreSQL56600 đều đã dừng đúng process/cluster sở hữu; DB/log/ảnh/browser profile giữ nguyên. Chỉ core15173 được để chạy.
- **Cảnh báo bảo toàn cần giữ:** Knowledge build lượt này bỏ sót configLoader native, có thể đã xoá config tạm mới trong `.vite-temp`. Output nằm ở thư mục mới; không nhắm dist cũ, nhưng không thể tuyên bố không xoá file. Đã ngừng build lại, thêm Node guard và ghi [incident/addendum](sprints/2026-12-07/knowledge-build-incident.md). Không tự phục hồi đè source/output.
- **Nguồn còn chờ:** người dùng deploy/backup app nguồn theo quy trình riêng rồi cấp grant cá nhân; chuyên gia duyệt287câu;100NC giữ quarantine. Chưa managed backend/DB profiles, InterviewSQL/no-seed, HSKlearner history/Expo, cancellation/advanced filters/entity linking/command palette, research utilities và long soak. Không giả dữ liệu/quyền để vượt blocker.

Hướng dẫn thao tác và giới hạn: [README](../README.md), [release/setup/security checklist](sprints/2026-12-08/deep-release.md), [backlog](plan/backlog.md). Chạy `scripts/start.ps1` mở phiên; `python -X utf8 -B scripts/doctor.py` chỉ kiểm tra đọc. Không cần AI key cho core.

<details>
<summary>Checkpoint08:45 08/12 — lịch sử, đã được thay thế ở trên</summary>

# Trạng thái TungOS — 08/12/2026

Checkpoint sau kiểm tra lúc 08:45 Asia/Bangkok. Trạng thái dưới đây thay thế checkpoint 07/12 được giữ nguyên ở cuối tài liệu. Toàn bộ sprint chưa được gọi là COMPLETED: core dùng được, nhiều integration mới chỉ xác minh bằng fixture cô lập.

## Runtime và dữ liệu hiện tại

- URL: **http://127.0.0.1:15173**; PID **30392**, instance `c296db4ba31d4b979ec4488171c2d80f`. Kiểm tra lại `.tungos-data/runtime.json` và `/health` trước thao tác vì PID sẽ đổi khi restart.
- Workspace `D:\ReactJS`; source `D:\ReactJS\TungOS`; metadata `D:\ReactJS\.tungos-data`. Không khởi tạo Git ở workspace cha; các app tiếp tục giữ tài khoản, DB và stack riêng.
- Sau các lần restart có kiểm tra instance: **25 project, ID không đổi, 13 dirty, 1 URL cấu hình, 0 service đang chạy, 0 lịch đang bật, 18 thông báo cũ**. Không rescan hoặc ghi đè cấu hình project trong lượt này.
- Staging thật đã lưu: **287 câu EnglishFlow NEEDS_REVIEW**, **100 câu MandarinZone BLOCKED_RIGHTS**. Hai nguồn chạy stage/replay không trùng; SHA256 file nguồn vẫn khớp. **0 review được tạo trong dữ liệu chính; không import/publish sang app học.** HSK sample kỹ thuật chỉ dùng ở fixture riêng.
- PostgreSQL thử port 56600 do agent Career khởi động đã được dừng bằng đúng cluster đã xác minh. HTTP fixture/browser test đã đóng; DB, log, ảnh và fixture giữ lại. Core là process vận hành được để chạy.
- Bằng chứng runtime/ID/search mới nhất: [live-search-final](../../_tungos_audit-20261208/live-search-final-c4a6f4de05424cd1b54bb491002360d3.json); [source hash/backup](../../_tungos_audit-20261208/live-final-2693e0f3955b40aea109328f5595487b.json); [staging thật](../../_tungos_audit-20261208/education-staging-d91c3430bebd429986760b5df0c11988.json).

## Module, tái sử dụng và giới hạn

| Module | Baseline | Cải tiến | Reuse | Technical test | Live integration | Remaining blocker |
|---|---|---|---|---|---|---|
| Registry/dashboard | 25 project và bảng dự án | Overview số thật, Developer, health center, global search nội bộ | Registry, HTTP health, UI native hiện có | Auth/Host/Origin/CSRF, ID, persistence/search PASS | 25 ID còn nguyên sau restart; 14 route desktop/mobile PASS | Global search chỉ metadata và productivity TungOS; app-owned document/JD cần grant |
| Runner/service | Ba recipe kiểm tra trực tiếp | Windows Job Object, cây process, recipe fingerprint; start/stop/restart và log qua API/UI | Runner cũ + native Windows ctypes, tool đã cài | Cancel/timeout/owner crash giết parent/child/grandchild; process ngoài sống PASS | Interview frontend typecheck/lint/build vào vùng mới và service đã kiểm ở sprint 07/12; không chạy lại build mặc định | Recipe Next/.NET/Java/Expo/Docker và readiness API/DB/worker phải duyệt riêng |
| Knowledge | Lexical backend có engine, UI nội dung còn thiếu | Search/filter/highlight/pagination/source opening, provider optional | AI Knowledge Assistant Search/Library + ContentSearch | Hai owner, duplicate409, active version, restart PASS | App HTTP + UI desktop/mobile trong PostgreSQL riêng PASS, provider off | Chưa service grant/search trong core hay nghiệm thu trên tài liệu cá nhân; [sự cố dist](sprints/2026-12-07/knowledge-build-incident.md) vẫn được ghi nhận |
| Education | Đọc nguồn/count và HSK sample | SQLite source/version/staging/validation/dedup/manual review/export/import preview; API/UI | HSK schema/importer thật, JSON EnglishFlow, LICENSE MandarinZone | 287 EnglishFlow, 100 NC quarantine, hash/version/stale review/export/conflict; HSK service HTTP DB mới PASS | Staging thật 287 chờ duyệt + 100 bị chặn; browser reject approval thiếu xác minh PASS trong DB thử | Chờ người có chuyên môn duyệt; EnglishFlow đọc JSON build-time nên import BLOCKED; Expo adapter chưa có |
| Career | Audit và deep link | Xác minh actual app auth/routes, lưu JD/profile/notes/history | VietCareer auth/store/routes không sửa | Dedup, 2 profile versions, 3 events, conflict409, Applied guard422 PASS | HTTP shim + PostgreSQL mới, toàn bộ dữ liệu SYNTHETIC; 0 hồ sơ gửi/AI task | Full Next/UI/PDF/interview artifact chưa xác minh; core service grant và Interview Practice no-seed startup chưa có |
| GitHub | Radar metadata/snapshot | Explorer, bounded README/root evidence, cache/ETag/quota cooldown, workspace origin match | API GitHub chính thức; radar và SQLite cũ | Filter/cache/304/429/bounds/manifest evidence PASS | Một GET chính thức python/cpython HTTP200; radar thật cũ giữ nguyên | Phân tích chỉ metadata/README/root manifest presence, chưa audit dependency hay lỗ hổng; cần nhiều snapshot trước growth |
| Automation/notifications | Lịch và notification backend cơ bản | Inbox/filter/read, schedule history, workflow 1–5 bước chạy nền, resource leases; pause scheduler | Operations/SQLite/action allowlist | Claim/retry/cache, paused resume, async/failure/orphan workflow PASS | Browser workflow health tới fixture riêng + read/unread PASS; lịch thật cũ giữ disabled | Cần nghiệm thu dài hạn; core phải đang chạy; chưa schedule workflow hoặc cron/calendar |
| Productivity | SQLite methods chưa có route/UI | Note/project note/todo/bookmark/prompt/snippet, search/tag/favorite, optimistic version và lịch sử; mở đúng record từ search | Core SQLite + native form | HTTP validation/version/persistence PASS | Browser tạo/sửa/giữ field và form khi conflict PASS trong DB thử | Import/export và tìm dữ liệu app khác chưa có |
| Disk/backup | Scan bounded, backup 2 DB | Volume/history/delta/cache path observations, UI health/backup history; backup 3 DB; chặn junction | Scanner cũ, shutil.disk_usage, SQLite backup API | Disk/cancel/history/malformed JSON; Windows junction outside sentinel; restore/count/hash/secrets PASS | Snapshot EnglishFlow cũ 15,1 GiB logical; backup thật 3 DB rồi restore đích mới PASS | Không backup DB/uploads app khác hoặc education-export files; từng DB nhất quán riêng, chưa snapshot chung 3 DB |

## Kiểm tra và bằng chứng mới

Tất cả lệnh dưới đây đã trả exit 0. Các test giữ lại thư mục duy nhất, không cleanup. Lệnh live app có fixture không thay thế duyệt dữ liệu thật.

| Lệnh / kiểm tra | Bằng chứng gần nhất |
|---|---|
| `python -X utf8 -B tests/check_core.py` | `tests/artifacts/core-23f3ecc1-de30-4903-9a8a-0ce6bdc91622` |
| `python -X utf8 -B tests/check_runner.py` | `tests/artifacts/runner-1f60c8eb-23c3-4fe6-ab6d-a2b4056d71e6` |
| `python -X utf8 -B tests/check_windows_process.py` | `tests/artifacts/job-object-0251ffeb-6fc6-47c1-94a1-bf12c033e2a2` |
| `python -X utf8 -B tests/check_operations.py` và `tests/check_github.py` | `operations-8bb37707-57f8-4310-9486-36801dd76ea7`, `github-edf3b8f5-1a73-4d2e-9828-ced01b406314` |
| `python -X utf8 -B tests/check_hub_api.py` và `tests/check_api_education.py` | `hub-api-11ce967ca9484154a57b427bc2880402`, `api-education-ca27d08d76e94786aaa5211b9382c25c` |
| `python -X utf8 -B tests/check_search.py` | `search-1dca6f514d7049ffa22593d51ec62bb5`: auth/Unicode 5 nhóm, cap50/snippet200, secret exclusion, DB hash không đổi, không đọc file/app khác |
| `python -X utf8 -B tests/check_education.py` và `tests/check_education_live.py` | `education-d399543185024ea08b6c60ba14d01ba2`, `education-live-dee4940e58444d1394ba075218716ee3` |
| `python -X utf8 -B tests/check_storage_boundaries.py` | `storage-boundary-b0c060ce-d651-4b35-9524-82e666b46c8f`; junction thật bị từ chối, tệp đích ngoài giữ nguyên |
| `python -X utf8 -B tests/check_ui_flows.py` | [flows.json](../tests/artifacts/ui-flows-c47e49b5f9b44884931767e7ffc207cd/flows.json): tạo/sửa/conflict, inbox, workflow, staging/validation/approval gate; 0 JS error |
| `node --check web/app.js` và `node tests/check_ui.cjs` | [browser-check.json](../.impeccable/review/ui-uA7IKm/browser-check.json): 14 route desktop1440/mobile390, 25 project, 0 JS error/overflow, contrast đường dẫn 5,77:1; menu/logout keyboard; concurrent render/search empty/no-results/open project PASS |
| `python -X utf8 -B tests/check_restore.py D:\ReactJS\.tungos-data\backups\20261208T013738-c7067de9` | `restore-3529b04459e74f1abb0cb8fcf43a16c0`: integrity/count cả 3 DB, nguồn backup không đổi, từ chối đích tồn tại, không có secret |

Browser đã chụp từng route, mở xem các ảnh dashboard desktop/mobile, education mobile, notifications desktop, disk mobile, settings desktop/mobile và các form lỗi trong fixture. Sửa race tạo hai dashboard khi render đồng thời; sửa notice dài gây overflow mobile; dịch lỗi duyệt học liệu sang tiếng Việt; sửa license GitHub bị hiển thị object. Impeccable detector chạy một lần, exit0 với 7 advisory về literal type ramp cũ (9/10px được override hiệu lực11px); không có finding blocking. Chưa kiểm trên thiết bị vật lý, screen reader hoặc mọi theme/engine. Không chạy lại HSK UI/audio trong lượt này; bằng chứng trước vẫn là sample kỹ thuật.

## Thay đổi, bảo toàn và backup

- Lượt 08/12 chỉ sửa source/core/tests/docs TungOS. Không chạy lệnh xoá/reset/clean/stash, default app build hoặc migration/seed vào DB người dùng. Các thử nghiệm tạo DB/thư mục mới và giữ lại.
- Các thay đổi Knowledge từ sprint trước gồm `server/Search.cs`, `server/Library.cs`, `web/src/Library.tsx`, `web/src/main.tsx`, `web/src/ContentSearch.tsx`, `web/src/ContentSearch.css`. Bản gốc và recovery được giữ tại các đường dẫn trong [incident](sprints/2026-12-07/knowledge-build-incident.md). Sự cố build đã có thể làm mất asset dist cũ; không thể khẳng định toàn bộ lịch sử công việc không từng xoá/ghi đè output.
- Backup cuối: `D:\ReactJS\.tungos-data\backups\20261208T013738-c7067de9`, integrity **core/tasks/education=ok**. Restore mới giữ đủ bảng/count, bao gồm 387 item staging; không có pairing/session secret. Backup trước cập nhật `pre-integration-20261208T012904-fae07e80` và các bản cũ giữ nguyên.
- Secret/credential chỉ ở vùng runtime riêng; không có trong report/browser capture. Không đọc/copy cookie app người dùng, gửi CV/email, dùng provider trả phí hoặc publish.
- Phân công sub-agent: Education/API + Career + docs; Operations/GitHub + security; UI + browser flows. Điều phối wire API/overview/health, kiểm runtime/backup/restore, staging thật và ảnh browser. Báo cáo agent được đối chiếu bằng check/artifact.

## Tiếp tục và vận hành

Đọc [README](../README.md), [backlog](plan/backlog.md), [ADR](architecture/adr-001-core-and-integration.md), [Education](sprints/2026-12-07/education.md), [runner](sprints/2026-12-07/runner.md), [Career](sprints/2026-12-08/career.md). Knowledge bằng chứng trước: `.tungos-test/postgres-2457798ec24b4267a1cf9a2960a86181/verification-4e591c75-3e89-4cfc-96a5-183c0adb80c1/knowledge-result.json`.

```powershell
cd D:\ReactJS\TungOS
.\scripts\start.ps1       # ghép phiên và mở trình duyệt; chạy lại an toàn
.\scripts\stop.ps1        # xác minh instance và shutdown có xác thực
python -B scripts/restore.py <backup-directory> <NEW-data-directory>
```

Global search trả tối đa 50 kết quả có nhóm, mở project/task/record đúng ID và nguồn học/repository về module liên quan; đọc metadata và thư viện TungOS, không index app-owned document/JD. UI Knowledge/Career đã sửa phần mô tả cũ để phân biệt fixture đã xác minh và dữ liệu người dùng chưa được cấp quyền.

Ưu tiên còn lại: quyền service grant cho Knowledge/Career → duyệt 287 câu EnglishFlow bằng người có chuyên môn → importer EnglishFlow được app hỗ trợ → readiness backend/worker và recipe app mới → search adapter/settings nâng cao. Không tự approve học liệu, lấy cookie người dùng hoặc thay source pack/build để vượt blocker.

<details>
<summary>Checkpoint 07/12/2026 lúc 22:52 — giữ làm lịch sử, không phải runtime hiện tại</summary>

# Trạng thái TungOS

Checkpoint ngày 07/12/2026, sau kiểm tra lúc 22:52 Asia/Bangkok. Đây là nguồn trạng thái chính; các báo cáo audit lưu bằng chứng tại thời điểm P0.

## Môi trường và vị trí

- Workspace đã xác minh: `D:\ReactJS`; core mới: `D:\ReactJS\TungOS`. Không tạo Git ở workspace cha và chưa khởi tạo Git riêng cho core.
- Windows/PowerShell; Python 3.14.0, Node 24.11.1, Git 2.53.0; .NET SDK 10.0.102 được dùng cho build Knowledge.
- Runtime metadata: `D:\ReactJS\.tungos-data`, tách source/Git. Không có dependency, model, browser hoặc dịch vụ mới được cài.
- URL đang chạy: **http://127.0.0.1:15173**; PID 13492, instance `070fdd1484e74865be705e7f01fe172c`. Đối chiếu lại `runtime.json` và `/health` trước khi thao tác; PID trong báo cáo có thể cũ sau restart.
- Quyết định core: [ADR 001](architecture/adr-001-core-and-integration.md). DX-OS vẫn độc lập; không gộp DB/tài khoản/ID các ứng dụng.
- Chia việc: ba agent audit/triển khai Knowledge, Education, runner/operations; thêm reviewer và documenter giao diện. Điều phối đã kiểm tra tích hợp, không coi báo cáo agent là bằng chứng chạy thay thế.

## Kết quả theo giai đoạn

| Giai đoạn | Chức năng kỹ thuật | Tích hợp thật / giới hạn |
| --- | --- | --- |
| P0 | PASSED: inventory 38 thư mục tại thời điểm audit, 22 Git roots ứng viên gồm cache, 58 manifests ở độ sâu tối đa 2; reuse/data/ADR/backlog | Audit sâu ứng viên được dùng; các dự án khác chỉ metadata. Số Git roots/manifests không phải số sản phẩm |
| P1 | MVP PASSED: discovery preview, đăng ký SQLite, ID theo checkout, tìm/lọc, chi tiết, URL, health có timestamp, settings, session/Host/Origin/CSRF | 25 project thật; scan/restart/rescan không đổi ID; 18 có Git state, 13 dirty; một URL core thật được cấu hình và mở. Root/data root cấp qua CLI, timezone lưu qua UI |
| P2 | MVP kiểm tra PASSED: ba recipe cố định, log/exit/history, pass/fail/cancel/timeout và ownership | `manifest.check` chạy trên EnglishFlow thật exit 0. Git status/diff đã stage chỉ đọc. Chưa nhận script build/dev sinh cây process; phải thêm Windows Job Object trước |
| P3 | PARTIAL: endpoint lexical `/api/knowledge/search` tái dùng engine cũ; build và check đầu vào PASSED, không gọi provider | HTTP/SQL/source opening/owner isolation live NOT_VERIFIED; chưa có UI tìm nội dung độc lập provider. Cần PostgreSQL thử riêng và phiên Knowledge riêng; không khởi động migration lên DB đang dùng |
| P4 | PARTIAL: đọc nguồn thật/counts; fixture 32 câu qua schema/importer, replay hai lần không trùng; 1 đáp án lỗi bị chặn | UI app LuyenThiHSK hiện tại mở bài mẫu 12 câu đến câu 1, audio readyState 4/error null trên desktop/mobile. **Đây là fixture kỹ thuật, không phải batch học liệu thật đã duyệt**; 32 câu vẫn NEEDS_REVIEW. Adapter EnglishFlow/Expo chưa triển khai |
| P5 | PARTIAL: audit và registry/deep-link cho VietCareer, Interview Practice, Resume-Matcher | Luồng JD → CV → ghi chú/lịch sử qua API cũ chưa được xác minh live. Cần DB thử riêng và phiên ứng dụng; không sao chép cookie/token, không gửi hồ sơ |
| P6 | MVP PASSED: URL GitHub allowlist, metadata/cooldown/ETag/rate limit, snapshot; lịch bền vững và claim chống trùng | Đọc GitHub chính thức cho EnglishFloww: 0 stars, timestamp thật, growth=null vì chỉ một snapshot. Một lịch health core chạy thật, 18 notification theo slot; còn sau restart. Lịch thử đã tắt, giữ bản ghi. Inbox notification UI còn backlog |
| P7 | MVP PASSED: disk bounded/background/cancel/read-only, startup/stop, backup SQLite API, restore đích mới | EnglishFlow: 26.431 tệp, 16.241.531.446 byte logical (~15,1 GiB), 0 lỗi, không chạm giới hạn. Backup 2 DB integrity=ok; restore mới đủ số bản ghi, không chứa secret, từ chối đích có sẵn. Không có cleanup/xóa |

P6/P7 được làm song song sau nền tảng P2 vì độc lập với DB/provider của P3/P5 và quyền/duyệt học liệu P4. Qua cổng MVP không có nghĩa toàn bộ mọi yêu cầu của phase đã hoàn tất.

## Bằng chứng và kiểm tra

Chạy từ `D:\ReactJS\TungOS`, mọi check dưới đây trả exit 0 trừ detector có finding đã sửa:

| Lệnh / bằng chứng | Kết quả |
| --- | --- |
| `python -X utf8 -B tests/check_core.py` | HTTP auth/Host/Origin/CSRF, scope path/recipe, Unicode/spaces, ID/persistence/missing history, source hash, health scope, backup/secrets. Lần cuối: `tests/artifacts/core-3ee24605-8897-416e-885f-859ac6f4a06e` |
| `python -X utf8 -B tests/check_runner.py` | Success/fail/cancel/timeout, 64KiB/redaction, restart/interrupted, process ngoài không bị tác động, executable/worktree scope; configured-unused Git driver được phép, filter áp dụng bị chặn/marker không tạo. Lần cuối: `runner-52409fe4-5b89-4f86-b224-9fd7f30f5907` |
| `python -X utf8 -B tests/check_operations.py` | URL/rate limit/cache/failure bằng mock, không cạn quota; schedule dedup/restart; disk/cancel/persistence fixture. Artifact `operations-f6195e7e-5d8e-4619-9a57-3ff9e8cd0e69` |
| `python -X utf8 -B tests/check_restore.py D:\ReactJS\.tungos-data\backups\20261207T152135-1e41d893` | Restore ở `tests/artifacts/restore-29ec971de48b4f169ffd199571757c92`; integrity/table counts, backup gốc không đổi, từ chối ghi đè |
| `node --check web/app.js` | PASSED |
| `node tests/check_ui.cjs` | Playwright đã có trong EnglishFlow + Chrome đã cài; không download. Chín route desktop, tám route mobile, tìm rỗng/lỗi URL/menu/detail/focus/logout; không tràn ngang/lỗi JS. Report cuối `.impeccable/review/browser-check-final.json`; metadata contrast 5,77:1, caption 11px, menu 44px |
| `node ../_tungos_audit-20261207/education-fixture.mjs` | PASS kỹ thuật với runtime HSK riêng; không gọi CLI có unlink/DELETE. Chi tiết [P4](../../_tungos_audit-20261207/education-p4.md) |
| Knowledge isolated .NET build + `dotnet run` query check | PASS zero warnings/errors; lệnh đầy đủ, một lỗi build ban đầu đã sửa ở [báo cáo](../../_tungos_audit-20261207/knowledge-search-change.md). Không chạy web entrypoint/DB/provider |
| `python -B ../LensHub/automation/crawl4ai/test_gateway.py` | 4 test offline/mocked PASS; không chứng minh toàn bộ LensHub hoạt động |
| `impeccable.cmd detect --json web/index.html web/style.css web/app.js` | Chạy một lần: finding caption mobile 10px; sửa 11px và kiểm computed style. Reviewer tìm logout mobile ẩn, đã sửa và kiểm Tab/focus; verdict `ship` ở phạm vi fix đó. Không chạy lại detector hoặc cài hook |

Runtime thật/restart/IDs/Git/Radar/scheduler/backup: [live-verification-final.json](../../_tungos_audit-20261207/live-verification-final.json) và [live-verification.json](../../_tungos_audit-20261207/live-verification.json). Ảnh desktop/mobile, task, disk và HSK được lưu và mở kiểm tra tại `.impeccable/review/`. `browser-check.json` chứa lần chạy HSK có nhãn fixture; report cuối core không khởi chạy lại HSK sau khi process thử đã dừng.

## Thay đổi và bảo toàn

- Core mới: `core.py`, `server.py`, `runner.py`, `operations.py`, `education.py`, `web/*`, `scripts/*`, các check có fixture giữ lại, PRODUCT/DESIGN/docs. Không sửa lockfile/package manager của app cũ.
- App cũ chỉ sửa **AI Knowledge Assistant/server/Search.cs và Library.cs** để thêm search API. Bản gốc exact-byte giữ ở `_tungos_audit-20261207/backups/knowledge/server`; xem diff trước khi hoàn tác thủ công, không ghi đè các chỉnh sửa mới về sau.
- Không xóa/di chuyển dữ liệu, reset/clean/stash, seed/reset/migration vào DB người dùng, cài Docker/WSL/model, đổi cache/global Git config, gửi email/CV hoặc xuất bản.
- Git status gốc của DX-OS/EnglishFlow/LuyenThiHSK/VietCareer/Interview Practice/LensHub giữ nguyên. HocTiengTrungApp được quan sát có thêm `src/services/ai/edge-handler.test.ts` dirty trong lúc làm; phiên này không sửa file đó và đã giữ nguyên. Không có tracked deletion mới ở bảy repo kiểm tra. [Bằng chứng](../../_tungos_audit-20261207/source-preservation.json).
- Fixture/DB/cache/log thử được giữ nguyên. Không gọi cleanup chỉ vì tên `logs`, `output`, `archive` hoặc `cache`.
- Backup metadata cuối: `D:\ReactJS\.tungos-data\backups\20261207T154909-c53ed408`, cả core/tasks integrity=ok. Không backup DB/uploads/CV/tài liệu gốc của các ứng dụng khác; không có pairing/session secret.

## Process và vận hành

Core PID 13492 được để chạy trên 15173; không còn task runner đang chạy. Lịch health thử tồn tại nhưng đã disabled. Agent đã dừng đúng hai process HSK thử (API 39824/UI 32500) sau xác minh executable/start time/command, cổng 18787/15179 đóng; [stop record](../../_tungos_audit-20261207/education-processes-stopped.json). Không dừng ứng dụng ngoài hệ thống.

```powershell
cd D:\ReactJS\TungOS
.\scripts\start.ps1       # chạy lại an toàn và mở phiên trong browser
.\scripts\stop.ps1        # xác minh instance rồi gọi shutdown có xác thực
# Chọn vùng riêng khi cần:
.\scripts\start.ps1 -Workspace D:\ReactJS -DataRoot D:\ReactJS\.tungos-data -Port 15173
python -B scripts/restore.py <backup-directory> <new-data-directory>
```

Port bận: chọn `-Port`, không kill process để lấy port. Mã ghép phiên ở `pairing-secret.txt` chỉ dùng local, không đưa vào log/Git/backup chia sẻ. Thêm root bằng tham số khởi động để cấp quyền rõ; browser không tự mở rộng scope. Các ứng dụng cũ giữ đăng nhập riêng. Giới hạn runner là process trực tiếp; chưa hỗ trợ dev server/readiness/cây process.

## Blocker và công việc tiếp theo

Không thiếu quyết định nào cần hỏi lại để dùng core hiện tại. Các phần chưa nghiệm thu không được gọi là hoàn tất:

1. Cấp PostgreSQL/DB thử riêng cho Knowledge và Career; startup cũ tự migration nên không dùng DB hiện hữu để thử. Docker daemon chưa chạy; không cần Docker cho core.
2. Knowledge: nối UI lexical search vào endpoint mới; kiểm owner/active-version/đổi nguồn/citation/mở đúng nguồn bằng DB và tài liệu thử có quyền.
3. Education: nguồn đủ metadata quyền và duyệt thật; kiểm batch mới chưa seed tới app, version/conflict và media; adapter riêng EnglishFlow/Expo. Không bypass commercialAllowed cho nguồn NC-SA.
4. Career: cấu hình URL và phiên app, hoàn thành một JD/CV/ghi chú/lịch sử qua API cũ với dữ liệu được phép; không sao chép token hoặc gửi hồ sơ.
5. Developer/Automation: Windows Job Object trước recipe build/dev; rà script từng app; inbox notification và trạng thái readiness; root grant mới qua quy trình native nếu bổ sung UI.

</details>

</details>
