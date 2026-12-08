# TungOS — Không gian làm việc cá nhân

Hub local cho các dự án hiện có, dùng Python 3.14 stdlib và SQLite. Không cần cài package hoặc AI key cho core. Mỗi ứng dụng giữ stack, tài khoản và database riêng. TungOS không có API hoặc nút xóa dữ liệu.

TungOS 1.0 PREVIEW đã qua nghiệm thu 34/38 yêu cầu trong phạm vi ghi ở báo cáo. Mở `TungOS.cmd` để vào phiên local. Xem các điều kiện còn mở trong phần USER ACTIONS REQUIRED. [Báo cáo phát hành](docs/sprints/2026-12-08/final-release.md) · [Checkpoint](docs/STATUS.md) · [Thiết lập](docs/setup-1.0.md).

Mới: Ctrl+K, huỷ/lọc tìm kiếm, reference có kiểu/phạm vi, tiện ích local/regex timeout, context pack qua preview, chất lượng từ runner, OpenAPI giới hạn GET readiness, nghiên cứu repository, todo ưu tiên/hạn/trạng thái và biến prompt. Workflow có mẫu và huỷ ở ranh giới an toàn; storage chỉ lập báo cáo/đề xuất. Phiếu review nhập theo hash/version/quyền, không phê duyệt tự động. [DACL Windows](docs/sprints/2026-12-08/windows-data-acl.md) bảo vệ metadata/pairing/credential cho tài khoản sở hữu và SYSTEM, lưu quyền cũ trước khi đổi.

```powershell
cd D:\ReactJS\TungOS
.\scripts\start.ps1
```

Mặc định mở `http://127.0.0.1:15173`. Script ghép phiên bằng secret trong data root, không in secret ra terminal. Chọn **Quét workspace**, xem preview rồi đăng ký dự án. Có thể chạy lại start mà không tạo thêm core cùng data root. Nếu port bận, chọn port khác; không dừng app khác để lấy port.

```powershell
.\scripts\start.ps1 -Workspace D:\ReactJS -DataRoot D:\ReactJS\.tungos-data -Port 15173
.\scripts\stop.ps1
```

Data root mặc định là `.tungos-data` dưới workspace. `pairing-secret.txt` là secret local. API kiểm tra Host, Origin, session HttpOnly/SameSite và CSRF; chỉ bind `127.0.0.1`. Stop xác minh instance và gọi shutdown có xác thực. Các process do runner sở hữu được dừng khi core shutdown; lịch sử và dữ liệu được giữ lại.

## Những gì đã có

- Tổng quan và danh mục dự án: scan preview, ID ổn định, Git status/diff có giới hạn, URL và HTTP health có thời điểm quan sát. Tìm kiếm toàn cục trong metadata project/task/repository/nguồn học và thư viện cá nhân, tối đa 50 kết quả; ứng dụng khác cần adapter được cấp quyền riêng.
- Công cụ phát triển và tác vụ: recipe đã duyệt, hàng chờ, log có giới hạn, exit code, hủy; dịch vụ frontend do TungOS khởi chạy có start/stop/restart và lịch sử riêng.
- Thư viện cá nhân: note/project note, todo, bookmark, prompt, snippet; tìm kiếm, tag, favorite, liên kết dự án và lịch sử phiên bản. Chỉnh sửa kiểm tra phiên bản để giữ thay đổi đồng thời.
- GitHub Radar: tìm repository bằng API chính thức, lưu theo dõi, snapshot và phân tích metadata/README/license/dependency có cache; hiển thị lỗi và giới hạn API thực tế. Token tùy chọn `TUNGOS_GITHUB_TOKEN` chỉ ở server. Snapshot đầu chưa chứng minh tăng trưởng.
- Thông báo: bộ lọc và trạng thái đã đọc. Tự động hóa: lịch, lịch sử chạy và workflow 1–5 bước từ các action cố định đã duyệt; không nhập lệnh shell. Lịch chỉ chạy khi core hoạt động, bù tối đa một lượt sau downtime.
- Dung lượng: scan chỉ đọc có giới hạn trong dự án đã đăng ký. Cài đặt: backup/history và cấu hình workspace.

**Ứng dụng**, **Kết nối** và **Thiết lập** giúp xem profile đã duyệt, trạng thái grant và blocker. Knowledge/Career dùng service grant do owner cấp trong app nguồn, giới hạn capability/thời hạn, có revoke. Token được mã hoá Windows DPAPI trong data root, không vào backup/browser storage; không chia sẻ cookie. Tìm kiếm toàn cục chỉ gọi các nguồn được cấp quyền khi bạn chọn thêm nguồn.

## Runner và dịch vụ

Windows runner dùng Job Object để sở hữu cả cây process; cancel, timeout và owner crash kết thúc các process con thuộc job. Không nhận PID bên ngoài để quản lý. Recipe Git status, kiểm tra staged diff và parse manifest JSON vẫn có sẵn; Git executable filter thực sự áp dụng vào tracked file bị chặn.

Recipe ứng dụng được ghim fingerprint của manifest/config/lock/tool entry đã đọc, kiểm tra lại trước khi chạy. Hiện có EnglishFlow typecheck; Interview Practice frontend typecheck/lint/build/dev; TungOS runner test. Không tự chạy npm scripts, lifecycle hooks, install, migration hoặc seed. Build frontend ghi vào runtime mới với `emptyOutDir=false`; không dùng output mặc định của app. Source đổi làm recipe ẩn/từ chối cho đến khi duyệt lại.

Dịch vụ frontend được duyệt: Interview Practice trên `127.0.0.1:15181` và EnglishFlow trên `127.0.0.1:15182`. Orchestrator chờ readiness, lưu operation/lease và rollback chỉ process mới của lần start thất bại. Service có4slot riêng, kiểm tra ngắn2slot; recipe Node chặn delete API trước khi nạp Vite/esbuild. HTTP200 chứng minh frontend phản hồi, không chứng minh API/DB/worker. Startup không adopt PID cũ. Các URL frontend riêng giữ dữ liệu trình duyệt theo origin riêng, không chuyển/xoá progress ở URL cũ. Xem [bằng chứng mới](docs/sprints/2026-12-08/deep-orchestrator.md).

## Phạm vi tích hợp dữ liệu

**Education:** catalog/source/version/staging/validation/dedup/manual review và HSK import preview/conflict/readback được giữ. Queue thêm filter đề/phần/status/lỗi, JSON revision và chọn export; không có approve-all. EnglishFlow đã có **official runtime file import**: xuất gói đã duyệt → mở IELTS → Gói học liệu trên thiết bị → preview/import inactive → kích hoạt. Native IndexedDB giữ version/receipt/rollback activation và progress cũ; không phải network hot-import. Gói≤2MB/20đề/500câu, media nhúng có MIME/hash. Runtime chính287câu vẫn NEEDS_REVIEW và100NC vẫn BLOCKED_RIGHTS. [Pack và browser evidence](docs/sprints/2026-12-08/deep-education.md).

**Knowledge:** source app cấp riêng `knowledge.search`, `knowledge.document.metadata.read`, `knowledge.document.source.read`; original cần quyền riêng. Nguồn .NET/PostgreSQL và TungOS browser đã qua hai-owner/active-version/source/revoke trên tài khoản thử, không provider. Dữ liệu cá nhân cần bạn tự cấp quyền. [Thiết lập/giới hạn](docs/sprints/2026-12-08/deep-knowledge.md). [Incident và addendum build](docs/sprints/2026-12-07/knowledge-build-incident.md) ghi cả sai sót config tạm mới; không che bằng tuyên bố bảo toàn tuyệt đối.

**Career:** VietCareer **Next thật** đã qua login/profile/JD/notes/history/manual assessment/practice, owner-bound native CV preview/Print-PDF, chữ Việt và22confirmedfacts. Core nhận grant đọc domain tối thiểu, metadata hồ sơ chỉ ID/version/timestamp; search cần cả quyền tìm và domain. Đây là tài khoản/DB thử, không hồ sơ cá nhân. Server AI/PDF worker và Interview Practice SQL backend chưa được nghiệm thu. [Runtime/PDF](docs/sprints/2026-12-08/deep-career-runtime.md), [grant](docs/sprints/2026-12-08/deep-career-grants.md).

**Automation và thư viện:** lịch interval/once/daily/weekly có preview UTC/+07 và workflow được lưu; UI tạo lịch mặc định tắt. Core phải chạy để lịch hoạt động. Productivity xuất JSON/Markdown và nhập qua preview/hash; tạo ID mới, giữ provenance/receipt, từ chối overwrite/conflict. Giới hạn60KiB/50mục mỗi pack; Markdown cho note/project_note/prompt. [Automation](docs/sprints/2026-12-08/deep-automation.md), [transfer](docs/sprints/2026-12-08/deep-productivity.md).

## Backup và restore

Tạo backup ở **Cài đặt → Tạo bản sao lưu**, chọn kèm file export nếu cần. Backupv2 giữ writer reservations của cả core/tasks/education ở một common quiescent cut, SQLite backup từ kết nối read-only, kiểm integrity/hash/count/reference và luôn resume writer khi lỗi/timeout. Scope gồm metadata/task history/productivity/staging, export opt-in; không credential, pairing/session hoặc DB/uploads/CV gốc app khác. Đây không phải transaction chung cho business operation đã commit dở qua nhiều DB. [Scope/recovery](docs/sprints/2026-12-08/deep-recovery.md).

```powershell
python -B scripts/restore.py <backup-directory> <new-data-directory>
```

Restore từ chối đích có sẵn. Với backup V2, restore kiểm danh sách SQLite theo manifest và kiểm lại checksum byte sau khi sao chép. Khi bản khôi phục báo hoàn thành, dùng `-DataRoot` để mở riêng với scheduler tạm dừng và kết nối lại grant khi cần. Nếu thư mục restore dở dang, giữ để đối chiếu và chọn đích mới. Dữ liệu của các ứng dụng cần phương thức sao lưu riêng. [Hướng dẫn](docs/setup-1.0.md)

## Kiểm tra

```powershell
python -X utf8 -B tests/check_core.py
python -X utf8 -B tests/check_api_education.py
python -X utf8 -B tests/check_runner.py
python -X utf8 -B tests/check_windows_process.py
python -X utf8 -B tests/check_operations.py
python -X utf8 -B tests/check_github.py
python -X utf8 -B tests/check_search.py
python -X utf8 -B tests/check_deep_api.py
python -X utf8 -B tests/check_scheduled_workflows.py
python -X utf8 -B tests/check_productivity_transfer.py
python -X utf8 -B scripts/doctor.py
node --check web/app.js
```

Fixture có nhãn và giữ tại `tests/artifacts`; không chạy migration/seed vào DB người dùng. Các check recipe/app/browser có runtime riêng; đọc script trước khi chạy. [STATUS](docs/STATUS.md), [release/setup/security checklist](docs/sprints/2026-12-08/deep-release.md) và [backlog](docs/plan/backlog.md) ghi nghiệm thu, giới hạn và việc người dùng cần làm. 17route desktop/mobile pass; các integration mới dùng dữ liệu tổng hợp. Chưa tuyên bố stable/toàn bộ hệ sinh thái hoàn tất.
