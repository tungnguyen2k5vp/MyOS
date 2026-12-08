# TungOS deep integration — bản dùng thử 08/12/2026

Đây là checkpoint có chức năng và bằng chứng kiểm tra, **chưa phải bản stable hoặc hoàn tất toàn bộ R1–R14**. Tích hợp mới được nghiệm thu bằng tài khoản/dữ liệu thử cô lập. Người dùng chưa cấp grant cho dữ liệu cá nhân. Không coi fixture là học liệu đã được chuyên gia duyệt.

## Runtime và dữ liệu chính

- URL **http://127.0.0.1:15173**, PID33916, instance `75a5183fc1964ddfb5bfd054d2a90f92` tại checkpoint; đối chiếu runtime.json và `/health` trước khi thao tác.
- 25 project giữ nguyên đúng tập ID; 13 dirty, 1 URL cấu hình, 0 service được quản lý đang chạy, 0 lịch bật, một lịch health cũ tắt, 18 notification cũ.
- **287 EnglishFlow NEEDS_REVIEW; 100 MandarinZone BLOCKED_RIGHTS; 0 review trong runtime chính; 0 câu từ hai batch này được import/publish.** Hai file nguồn còn khớp hash snapshot. Không tự thay license/commercialAllowed.
- Số câu chính đủ điều kiện xuất/import hiện tại: **0**. Batch EnglishFlow kỹ thuật riêng có2câu/2đề, nhập thành2pack versions được giữ,7receipt và2attempt; Reading/Listening đều1/1. HSK service fixture nhập1câu/replay vẫn1, vẫn NEEDS_REVIEW. Những số này thuộc môi trường thử, không phải kết quả nhập387câu chính.
- **0 integration trong runtime chính.** Grant thử thuộc các tài khoản tổng hợp, được cấp trong DB riêng; không dùng cookie/tài khoản người dùng.
- [Runtime, backup, scope và listener](../../../../_tungos_audit-20261208/deep-live-final-b5219322f0f0498d8830773eb416de87.json); [so sánh tập ID trực tiếp với baseline](../../../../_tungos_audit-20261208/deep-id-verification-518ef271d8b04447865ed46ec5569efd.json). Báo cáo ID riêng sửa cách chọn baseline trong trường boolean của report runtime; tập ID thực tế khớp đủ25.

## Module | trước | mới | tái sử dụng | kiểm tra | tích hợp | còn lại

| Module | Trạng thái trước | Tính năng mới | Thành phần tái sử dụng | Test kỹ thuật | Tích hợp thật | Blocker còn lại |
|---|---|---|---|---|---|---|
| Application Orchestrator | Runner/Job Object, một frontend HTTP-only | Profile, graph/dependency, readiness, thứ tự start/stop, rollback process mới, lease/history; service4slot riêng/check2slot | Registry/Runner/native Windows; Vite/React đã cài | Graph/cycle/timeout/ownership/concurrency PASS; Node delete guard9 API PASS | Hai frontend thật EnglishFlow15182 và Interview15181, browser/log/restart/stop/port conflict PASS | Hai frontend cùng React/Vite; chưa có profile backend/DB đa stack hoặc workspace groups |
| Secure Integration | Deep link | Grant owner/audience/capability/expiry/revoke/audit; DPAPI core; adapter cố định và backoff | Auth/search/store của Knowledge và VietCareer | Hai owner, thiếu quyền, expiry/revoke, response/redirect/timeout/size, secret exclusion PASS | Knowledge .NET và Career **Next thật**, nguồn → TungOS UI/search/original/federated/revoke PASS bằng dữ liệu tổng hợp | Người dùng cần cấp quyền thật; chưa deployment/backend launcher cho app cá nhân |
| Knowledge | Lexical engine/UI trong app nguồn | Grant3cap; metadata, search snippet/version/locator, tải đúng original theo quyền riêng | Existing Library/Search/current active-version filters | Owner/source/version/API và DPAPI persistence/backup PASS | Nguồn .NET/PG riêng + source UI + core UI desktop/mobile PASS | Metadata100 chưa paging/filter collection; không AI/RAG mới; chưa cache/link entity |
| EnglishFlow | JSON build-time, import blocked | Official runtime pack file import, validation/hash/media, inactive→activate, immutable versions/replay/conflict, rollback activation | Existing IELTS model/catalog/grading/history; native IndexedDB | Pack/hash/answer/MIME/rights/stale snapshot/export gates PASS | Stage2 câu kỹ thuật→export→app thật→Reading/Listening1/1→history/audio→reimport→native browser+service restart PASS | 287 câu thật vẫn cần duyệt; file handoff thủ công, không network hot-import; Expo chưa adapter |
| Education review | Version filter/raw detail | Exam/section/status/error filter, count, selection/export preview+download, JSON revision editor | Education SQLite/review/hash/HSK importer | Gates không đổi; fixture approval thiếu xác minh bị chặn; old source hashes giữ | 387 item chính hiển thị đúng; không tạo review/import ở runtime chính | Chưa bulk approval/keyboard workflow/asset manager ảnh; HSK service kỹ thuật, chưa learner-history/UI acceptance mới |
| Career | HTTP shim | Full Next startup fixes; source grant/UI; manual assessment/practice; immutable fact-only CV preview/native Print-PDF | BetterAuth/PG/jobs/profile/artifact/task/history/domain renderer | Scope2owner/dedup/quote/claim/owner/version/draft freeze/max20/ref checks PASS | UI signup/login→2profileversions→JD/notes/history→manual tasks; PDF50881B/1page đủ22facts, chữ Việt trích xuất được; mobile/reload PASS | Server AI PDF/tailored resume và Interview Practice SQL backend chưa nghiệm thu; native print là đường PDF đã kiểm |
| Federated search | Local metadata/productivity | Người dùng chọn thêm nguồn đã cấp quyền; tối đa2nguồn, bounded parallel, partial status, không cache tài liệu | Source search + local core search | Capability/owner/revoke/bounds PASS | Career federated UI→revoke không còn dữ liệu; Knowledge lexical UI PASS | Chưa cancellation end-to-end, collection filter/global rerank/command palette/entity linking |
| Automation | Interval và workflow thủ công | Once/daily/weekly preview, scheduled workflow, total deadline, renewed leases/slot dedup; UI mặc định lịch mới tắt | Operations/schedules/workflow/notification cũ | Calendar/+07/misfire/restart/disabled/collision/deadline PASS | UI weekly preview + lưu lịch tắt trong fixture PASS; runtime chính không bật lịch | Không cron/DST bất kỳ, event triggers/templates, notification snooze hoặc long soak |
| Productivity | CRUD/version/search | JSON/Markdown export; full-pack preview; create-only atomic import, ID mới, provenance receipts/replay/conflict | Pure shared validation + Registry/SQLite | 12badpack/stale/local edits/late failure atomic rollback/caps PASS | Browser file upload→preview→import→replay→bad hash; filtered download/mobile PASS | 60KiB/50items/500record ceiling; project reference cần tồn tại; chưa due dates/Kanban/template-variable execution |
| Backup/recovery | Ba DB snapshot riêng | Common quiescent cut bằng SQLite writer reservations, hash/count/reference manifestv2, opt-in export files; restore dừng scheduler | SQLite backup API + restore new-directory cũ | Concurrent3DBcuts, busy timeout/resume, corrupted bytes/count/refs/path rejection PASS | Backup chínhv2→restore mới→startup→17routebrowser PASS, không replay schedule | Không backup cả hệ sinh thái/CV/uploads; chưa app backup profiles hay transaction chung của một business operation |
| Storage/diagnostics | Project scan/history | Bounded artifact metadata inventory, logical size/links/errors/limit, read-only doctor | os.scandir/shutil/SQLite/HTTP stdlib | Source path/sentinel/PASS; doctor main instance+3quick_check PASS | Artifact inventory main0.184s, không limited, 0 lỗi đọc; các link bỏ qua | Chưa allocated/reclaimable estimate hoặc cache ổC; không cleanup API |

Chi tiết: [orchestrator](deep-orchestrator.md), [Knowledge](deep-knowledge.md), [Education](deep-education.md), [Career grant](deep-career-grants.md), [Career runtime](deep-career-runtime.md), [automation](deep-automation.md), [recovery/performance](deep-recovery.md), [productivity](deep-productivity.md).

## Dùng thử hằng ngày

1. Chạy `scripts/start.ps1`, mở **Thiết lập** để xem blocker thật. **Ứng dụng → Xem profile** chỉ cho start recipe được duyệt; backend/DB khác tiếp tục hiện cần cấu hình/duyệt. Profile frontend dùng URL riêng; dữ liệu trình duyệt ở URL cũ được giữ tại origin cũ.
2. Knowledge/VietCareer cần app nguồn và database do bạn cấu hình. Backup app nguồn trước khi áp dụng migration source mới (`Knowledge002`, `Career013`) theo quy trình của app; lượt này chỉ áp dụng trên DB thử mới. Đăng nhập app nguồn → **Kết nối TungOS** → chọn từng quyền → cấp token thời hạn → dán vào **TungOS → Kết nối**. Token một lần, không đưa vào URL/log/browser storage. Core lưu DPAPI của tài khoản Windows hiện tại.
3. Knowledge: `knowledge.search`; metadata: `knowledge.document.metadata.read`; tải original: **riêng** `knowledge.document.source.read`. Career: `career.search` kết hợp quyền domain `career.jobs.read`, `career.profiles.read`, `career.history.read`. Metadata hồ sơ chỉ ID/version/timestamp, không sao chép CV vào core. Thu hồi trong app nguồn để vô hiệu grant; ngắt tại core dừng truy cập ở core, vẫn giữ credential mã hoá theo yêu cầu không xoá.
4. EnglishFlow: chọn các câu/đề đã duyệt đầy đủ → preview → lưu/tải JSON → mở IELTS EnglishFlow → **Gói học liệu trên thiết bị** → xem nguồn/review/hash → nhập inactive → chọn phiên bản để dùng. Pack≤2MB/20đề/500câu; audio nhúng tối đa20file,500KB/file. Rollback/deactivate giữ pack và lịch sử, không xoá attempt. Không dùng file này để tự phê duyệt287 câu.
5. Career: so sánh thủ công cần nguyên văn yêu cầu JD và confirmed claim đã chọn, gắn profile version cụ thể; không tạo điểm AI. Bài luyện thủ công lưu câu hỏi/trả lời/ghi chú do người dùng nhập. CV dùng fact đã xác nhận; preview → Print/SavePDF là đường native đã kiểm. Không gửi hồ sơ/email.
6. Lịch mới mặc định tắt trong UI. Preview giờ chạy theo UTC hoặc Asia/Bangkok/Ho_Chi_Minh trước khi chủ động bật. Core phải đang chạy. Workflow không chứa workflow khác; deadline toàn luồng≤120s, không retry lại cả chuỗi đã thực hiện dở.
7. Thư viện: xuất JSON theo loại/từ khoá/project hiện tại; Markdown cho note/project_note/prompt. Nhập JSON xem preview trước; record hiện hữu bị sửa là conflict, không overwrite. Import ghi ID mới và receipt; link project chưa có ở đích phải xử lý rõ, không tự đoán mapping.
8. Cài đặt → backup, chọn kèm export nếu cần. Restore dùng **đích mới** và đọc report checksum/reference; global scheduler được tắt trước startup. Grant credential không đi theo backup, phải kết nối lại.

```powershell
cd D:\ReactJS\TungOS
.\scripts\start.ps1
python -X utf8 -B scripts/doctor.py
.\scripts\stop.ps1
python -B scripts/restore.py <backup-directory> <NEW-data-directory>
```

Không tạo Windows service/startup task, không đổi global Git/runtime/cache config, không bật provider hay mua dịch vụ. Doctor chỉ đọc, không dừng process hoặc sửa DB.

## Backup và restore cuối

Backup chính: `D:\ReactJS\.tungos-data\backups\20261208T024842-e656cd2b`, schema2, common cut, core/tasks/education integrity=ok, checksums/count/reference checks; opt-in export files (runtime chính hiện chưa có export để copy).

Restore rehearsal: `tests/artifacts/deep-final-restore-0e7aae596952480dbe68591c12078ad1`, checksumVerified=true, global scheduler=false. `tests/check_restored_ui.py <destination>` chạy17route trên port riêng; [report](../../../.impeccable/review/ui-4mlARz/browser-check.json) có0JSerror/overflow,25project và18notification; không replay lịch. Backup gốc và main runtime không bị ghi đè.

## Kiểm tra và giới hạn bằng chứng

- Main: [17route desktop/mobile](../../../.impeccable/review/ui-00yHmq/browser-check.json), token field rỗng, Apps profile, Setup,387staging, automation mặc định tắt và artifact advisor. Contrast path5,77:1, menu44px; không có JS error/overflow. Reviewer độc lập yêu cầu localize Apps, đã sửa và verdict **ship ở phạm vi finding đó**; không suy thành chứng nhận mọi integration.
- Browser fixture mới: [8flows](../../../tests/artifacts/ui-flows-7ede62a187d74d2c9e3781961bfdfd77/flows.json), [Knowledge core UI](../../../tests/artifacts/integration-ui-8cfbac77b1614cdd90d2fd1e39d99db4/browser-check.json), [Career core UI](../../../tests/artifacts/career-integrations-ui-e7812245a7764429b0c067b5dc746ed9/browser-check.json).
- Final core/auth/API/search/operations/GitHub/calendar/transfer regression đã pass: `core-8e08fa13-6b0d-4808-81f1-c031363291b6`, `api-education-d0dbd443acbc4cf39b50f513b12a6eef`, `search-236695be70534603b39168af8fc1be1d`, `deep-api-db8f5b12d7d243eea8215408a3828a28`, `operations-0e930502-1b9d-4e49-a7df-69f6b5f15ab3`, `github-6a285301-24cd-4904-8f93-112fdd494398`, `scheduled-workflows-366a64553ccd45ed9b61b539300677dd`, `productivity-transfer-a87af7fb08aa4a839093b959bed93f49` dưới `tests/artifacts`.
- Final Runner: `runner-d4672d94-06e1-4fb1-b808-ad4c18f8a0b9`; native tree: `job-object-b4976719-53ce-4e75-999e-f961f4a49d4b`; Education: `education-b739f7a98dfc423784f8731504245976`; live HSK service: `education-live-9119f67c5b304057a461db002222629c` (seed=false, inserted1/replay1/manual conflict, không human review).
- Short stability baseline:64GET/concurrency4+backup, wall0.109s, p50=3,51ms/p95=21,57ms,0HTTP/SQLerror, handles165→165→161; không có owned process/thread còn chạy sau close. Đây là thử ngắn, **không phải chứng minh ổn định dài hạn**. Kết quả và RSS ở [recovery](deep-recovery.md).
- Chưa kiểm physical devices, screen reader đầy đủ, mọi browser/theme, production workload hoặc source cá nhân. Không có claim coverage/security audit toàn bộ workspace.

## Bảo toàn, thay đổi và tài nguyên

Core mới/sửa: orchestrator/integrations/transfer; fixed recipes/runner slots/Node guard; coordinated backup/restore, scheduled workflow, Education queue/export handoff; API/UI/tests/docs/doctor. Không framework/dependency mới hoặc monorepo. Core schema thêm bảng metadata orchestration/integration và transfer chỉ khi cần apply; các bảng cũ giữ nguyên. Schema app nguồn thêm grant/audit theo migration002/013, chỉ DB thử nhận chúng trong lượt này. Manual Career tái sử dụng task/artifact schema, không thêm DB CV/JD trong core.

EnglishFlow sửa hẹp IELTS UI/CSS và thêm hai module pack; không sửa package/lock/config/source JSON/progress thật. Knowledge thêm grant/audit/API/UI. Career sửa grant/UI, module resolution/BOM, manual assessment/practice và native CV preview; exact baselines và file lists trong báo cáo từng agent. Những thay đổi local có sẵn giữ nguyên; không reset/clean/stash/commit/push/publish, không migrate/seed DB người dùng hoặc gửi CV/email.

**Ngoại lệ cần ghi rõ:** Knowledge build lượt này bỏ sót `configLoader native`; Vite có thể đã xoá file config tạm mới do chính nó tạo. Thư mục `.vite-temp` hiện rỗng, không có baseline đủ để xác định tên/số file tạm. Không thể khẳng định toàn bộ lượt không xoá file. Output build dùng thư mục mới; không nhắm `web/dist` cũ. [Incident cũ và addendum mới](../2026-12-07/knowledge-build-incident.md) giữ nguyên bằng chứng. Sau phát hiện, ngừng build lại, recipe Node có delete guard; Next test có strict guard, chỉ bỏ qua clean trên output mới rỗng như một no-op. Không tự restore ghi đè.

Artifact được giữ, không dọn: Career329.037.599B/881file, EnglishFlow84.075.651B/2108file, coordinated backup2.104.939B/52file; các số riêng còn ở báo cáo agent. Inventory6root hiện đo tổng **749.057.133logical bytes**, gồm cả bằng chứng cũ và mới, không phải delta sprint; không limited, không tính allocated/reclaimable. Dependency junction được bỏ qua. Xem **Dung lượng → Đo artifact đã biết** để lấy số hiện tại; mỗi lượt≤3s/50.000mục. Chưa chứng minh artifact nào có thể xoá/tái tạo nên advisor không đề nghị số có thể thu hồi.

Đã dừng đúng test servers: English15182, Interview15181, Knowledge15186, Next15187 và PostgreSQL56600. Cluster/DB/log/browser profile/screenshot giữ lại; [PG stop record](../../../../_tungos_audit-20261208/deep-postgres-stopped-d0821a923e4e4e47b0d32cf312692fb1.json). Chỉ core15173 được để chạy. Không dừng app ngoài quyền sở hữu.

## Checklist release còn mở

- [x] Core dùng được không AI/provider, ID/persistence/security boundaries/regression/backup/restore/browser.
- [x] EnglishFlow official file import và hai source grants có nghiệp vụ thật, nghiệm thu trên dữ liệu thử.
- [x] Manual Career/PDF và lịch workflow có evidence, không giả AI/approval.
- [x] UI consent/blockers/nguồn dữ liệu rõ; source/test processes đã dừng.
- [ ] Người dùng deploy/migrate app nguồn theo backup riêng và cấp các grant cá nhân cần thiết.
- [ ] Người có chuyên môn duyệt học liệu; giữ NC quarantine cho đến khi điều kiện phù hợp thật.
- [ ] Managed backend/database profiles, Interview SQL/no-seed startup; HSK learner history và Expo adapter.
- [ ] Command palette/entity links, advanced Knowledge filters, GitHub research collections/comparison/context export, advanced developer utilities.
- [ ] Cron/event automation, broader productivity/due dates, application backup profiles, long soak/performance so sánh baseline.

Các mục chưa làm không bị che bằng mock hoặc đánh dấu COMPLETED. Tiếp tục theo backlog với grant/dữ liệu/recipe đã được duyệt, giữ core hoạt động khi app nguồn offline.
