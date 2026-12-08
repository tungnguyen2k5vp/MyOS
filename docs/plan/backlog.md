# Backlog TungOS

Trạng thái dưới đây phân biệt code hiện có, fixture đã chạy và tích hợp người dùng. Lệnh/bằng chứng nghiệm thu hiện tại ở [STATUS](../STATUS.md); không suy từ việc có endpoint rằng mọi app đã tích hợp xong.

Trạng thái hiện hành theo từng R1–R14 và gate A–J nằm trong báo cáo kiểm toán. Bảng dưới là lịch sử backlog trước Final Completion Sprint. [Kiểm toán độc lập](../audit/independent-release-1.0.md#r1r14) · [Remaining Work Matrix](remaining-work-1.0.md)

| Phạm vi | Hiện có / bằng chứng | Công việc còn lại |
|---|---|---|
| Inventory và registry | Audit/reuse/ADR; scan preview, ID bền vững, lịch sử root mất, URL/HTTP health | Cập nhật inventory khi workspace thay đổi; kiểm tra quyền/contract từng integration mới |
| Runner Windows | Job Object/tree ownership; reviewed fingerprints; Node delete guard; dual-frontends browser/log/restart/stop và checks không starvation PASS | Recipe backend Next/.NET/Java/Expo/Docker cần profile/config/DB riêng; không tự chạy script manifest |
| Dịch vụ | Orchestrator profile/graph/topological readiness/reverse stop/new-owned rollback/leases/history; English15182+Interview15181 PASS | Hai app cùng React/Vite, chưa acceptance managed backend/DB đa stack hoặc groups; giữ no PID adoption |
| Productivity | CRUD/version/search, bounded JSON/Markdown export, create-only import preview/hash/receipts/newID/atomic rollback; browser PASS | Due date/priority/Kanban/template variables; project reference chưa có cần mapping rõ;60KiB/50item/500record ceilings |
| Knowledge | Grant owner/audience/capability/expiry/revoke/audit; DPAPI adapter; source/core UI search/metadata/original/federated trên hai owner thử PASS | Deploy/source backup rồi user grant dữ liệu thật; collection filter/pagination/linking/cancellation. [Incident](../sprints/2026-12-07/knowledge-build-incident.md) gồm addendum config tạm mới; không che giới hạn bảo toàn |
| Education staging | Filter exam/section/status/errors, revision editor, selection/export; EnglishFlow official runtime pack import/activation/rollback/replay/history/audio/native browser+service restart PASS |287câu thật chờ duyệt,100NC cách ly; Expo adapter, HSK learner-history và learning asset manager rộng hơn; import EnglishFlow là file handoff thủ công |
| Career | Full Next thực: login/profile versions/JD/history/manual assessment+practice/native CV Print-PDF đủ22facts/chữ Việt; source/core grants/federated/revoke thử PASS | User grant/deploy thật; AI/PDF worker và Interview Practice SQL no-seed/live sync; không đồng nhất native Print-PDF với server generation |
| GitHub | Official API search/watch/analyze, snapshots, README/license/dependencies, cache/ETag/rate-limit handling và fixture lỗi | Đo xu hướng sau nhiều snapshot; kiểm tra live quota/token khi có quyền; không gọi một snapshot là tăng trưởng |
| Notifications và automation | Inbox/filter/read; once/interval/daily/weekly preview+scheduled workflow/deadline/lease renewal/misfire/dedup; fixture/API/UI PASS | Cron/DST tùy ý/event triggers/templates/snooze và long soak; core phải chạy; không tự bật lịch chính |
| Disk và backup | Bounded project/artifact inventory; coordinated3DB cut+checksums/ref/count/export opt-in; restore new-only+disabled scheduler+17route browser PASS | App backup profiles/DB/uploads grant riêng; allocated/cache ngoàiroot/reclaimability chưa xác minh; không cleanup |
| UI và search |17route desktop/mobile PASS, Apps/Setup/Integration Center và explicit-grant federation; UI reviewer localization fix resolved | Command palette/entity linking, advanced filters/provider settings, physical-device/screen-reader/long production acceptance |

Các việc còn mở sau Final Completion Sprint gồm grant cá nhân, duyệt 287 câu EnglishFlow, quyền 100 mục MandarinZone, môi trường LensHub/DX-OS và Expo, worker native Career, backup theo phạm vi ứng dụng và soak trên mã cố định. [Danh sách chi tiết](../audit/independent-release-1.0.md#công-việc-còn-lại)

Điều kiện xuyên suốt: giữ dữ liệu và thay đổi local; không xóa/reset/clean/stash hay seed vào DB đang dùng; không default build có thể dọn output. Runtime/output mới phải cô lập và được giữ lại. Thiếu app/provider không chặn core, Radar hoặc disk hoạt động.
