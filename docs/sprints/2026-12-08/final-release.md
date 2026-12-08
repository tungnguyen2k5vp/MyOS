# TungOS 1.0 PREVIEW — 08/12/2026

Báo cáo này ghi checkpoint cuối sprint. Kết quả kiểm toán tiếp theo cập nhật gate và Remaining Work Matrix. [Kiểm toán độc lập](../../audit/independent-release-1.0.md)

Core đang chạy tại `http://127.0.0.1:15173`, PID `21416`, instance `386f7f7c8d21495a9df01d24d58987d8`, từ 13:55 giờ Asia/Bangkok. Doctor đã xác minh instance, DACL và integrity của cả ba SQLite. TungOS có thể dùng cho các luồng đã kiểm chứng. Các tích hợp dữ liệu cá nhân, phần duyệt học liệu và môi trường thiết bị vẫn còn việc riêng. [Remaining Work Matrix](../../plan/remaining-work-1.0.md) · [Đối chiếu runtime và dữ liệu](../../../../_tungos_audit-20261208/release-final-readonly-c4a0c6b8c01a42e3a0f28e0097a0a6c3.json).

Trong 38 yêu cầu bắt buộc, 34 đã nghiệm thu theo phạm vi từng dòng, 2 chờ người dùng và 2 chờ môi trường. Số mục đã triển khai nhưng chưa kiểm chứng và số mục tùy chọn hoãn đều bằng 0. Các ứng dụng thử dùng dữ liệu tự tạo và database cô lập. Đối chiếu dữ liệu cá nhân thực hiện ở chế độ chỉ đọc.

| Gate | Kết quả | Môi trường và bằng chứng |
| --- | --- | --- |
| A · Core | PASS | Instance thực phục vụ đủ 25 project ID. Auth, CSRF, route, tìm kiếm, lưu cấu hình và khởi động lại đã qua test. [Core](../../../tests/artifacts/core-40a72ba3-fb05-49a9-bd0b-e8ea9bf7925b) · [Browser](../../../.impeccable/review/ui-p1y7La/browser-check.json). |
| B · Orchestration | PARTIAL | Node, Next, .NET, worker và PostgreSQL thử đã chạy qua graph, readiness, xung đột port và ownership. LensHub và DX-OS cần môi trường riêng. [Profile](final-build-orchestrator.md). |
| C · Knowledge | PASS | Source, grant/DPAPI, phân trang, collection, phiên bản active, tài liệu gốc và revoke đã qua trên hai owner thử. Grant cá nhân chờ người dùng. [Knowledge](final-knowledge.md). |
| D · Education | PARTIAL | EnglishFlow runtime pack, review sheet, quyền và history HSK qua fixture. Expo đã kiểm grammar/SQLite. Nghiệm thu thiết bị và quyền học liệu thật còn mở. [Education](final-education.md). |
| E · Career | PASS | Trên app nguồn thật và DB thử, JD, CV đã pin phiên bản, đánh giá thủ công, task học, Knowledge, lịch sử Interview và dashboard đã nối đủ. PDF bản thử Unicode qua kiểm tra. Profile worker thử có phạm vi riêng. [Chuỗi Career](final-career-chain.md) · [PDF](deep-career-runtime.md). |
| F · Productivity và Research | PASS | Search có lọc và huỷ, Ctrl+K, typed references, developer tools, context/OpenAPI, research và import/export đã qua trên Hub cô lập và browser. [Review độc lập](final-independent-review.md) · [Fixture](../../../tests/artifacts/completion-4f9c9cdb3f8c4385a23bd9d7e76499d8/browser.json). |
| G · Automation | PASS | Lịch lưu qua restart, lease và chống trùng slot, template, huỷ đúng ranh giới bước và lịch sử đọc trễ đã qua. Runtime chính có 0 lịch bật. [Automation](final-automation-storage.md). |
| H · Storage và Recovery | PASS | Backup V2 qua gián đoạn và restore vào đích mới. Native restore PostgreSQL, HSK, Interview và learning state EnglishFlow đã qua theo phạm vi từng profile. [Storage](final-automation-storage.md) · [Native PG](final-native-postgres.md). |
| I · Security | PASS | Kiểm auth, Host/Origin, CSRF, DACL, DPAPI, revoke, đường dẫn/junction/hardlink, process ownership và khai báo loại trừ secret. Build chưa chứng minh cô lập giữ trạng thái `BLOCKED`. [ACL](windows-data-acl.md) · [Build guard](final-build-orchestrator.md). |
| J · Release Experience | PASS | Wizard lưu đúng lựa chọn đã pin. Setup, dashboard, hướng dẫn và doctor hoạt động. 17 route qua trên Chrome desktop 1440px và mobile 390px ở runtime chính và bản restore. [Chính](../../../.impeccable/review/ui-p1y7La/browser-check.json) · [Restore](../../../.impeccable/review/ui-pNvD6d/browser-check.json) · [Hướng dẫn](../../setup-1.0.md). |

## Profile và tích hợp đã chạy

| Ứng dụng | Phạm vi đã chạy |
| --- | --- |
| EnglishFlow | Vite frontend có fingerprint. Browser học và nộp bài từ pack thử, xuất/kiểm tra dữ liệu tiến độ học. |
| AI Knowledge Assistant | ASP.NET và PostgreSQL thử có xác minh cluster. Upload fixture, tìm/lọc, mở nguồn theo version, revoke và adapter TungOS. |
| LuyenThiHSK | Node API và snapshot SQLite riêng, browser làm bài và lịch sử cũ qua restart/đổi revision. |
| VietCareer | Next, worker và PostgreSQL thử. Heartbeat thật, manual assessment, public readiness, grant theo scope và chuỗi Career. |
| Interview Practice | Frontend Vite, .NET và SQL thử. Key directory tách riêng, khởi động không seed, làm bài, chấm thủ công và xem lại lịch sử. |
| MiniErp | .NET và SQL thử đã xác minh ownership. Kiểm readiness, đăng nhập và đọc danh mục. Profile server thử có riêng khóa DPAPI và kiểm tra pin. |

Website chính giữ lựa chọn theo từng profile. Chỉ hai recipe frontend có sẵn cho workspace hiện tại. Các profile backend dùng helper opt-in với artifact và database thử đã duyệt. VietCareer dùng hàm static-path thật của Next trong cùng tiến trình ở profile thử để giữ guard chặn fork. Cách chạy này dành cho môi trường phát triển tuần tự. Worker thực đã phát heartbeat. Parser và PDF worker native chưa được phép chạy trong guard thử. PDF đã kiểm ở luồng print của app. [Điều kiện và giới hạn theo app](final-build-orchestrator.md) · [Hành trình Career](final-career-chain.md).

## Hồi quy, dữ liệu và vận hành

- Thay đổi Core gồm API và UI cho profile, tìm/lọc, dữ liệu cá nhân và metadata grant. Các module quyền Windows, runner, workflow và backup tái sử dụng SQLite, Windows Job Object, DPAPI cùng driver sẵn có. App nguồn giữ stack cũ. Báo cáo theo nhóm ghi baseline, file sửa, lệnh kiểm tra và kết quả. [Bảng yêu cầu](../../plan/remaining-work-1.0.md).
- Regression bắt gặp race khi đọc lịch sử qua thời điểm workflow huỷ và trả lease. Đã ghi trạng thái cuối và trả lease cùng giao dịch, rồi kiểm tra ca đọc trễ. Kiểm tra boundary auth/path/build, chạy recipe, backup, transfer, review học liệu và browser đều qua. Detector CSS báo các kích thước chữ cũ ngoài type ramp. Các override đang dùng trên mobile đã được kiểm tra theo layout và kết quả browser. [Workflow](final-automation-storage.md) · [Fixture tổng hợp](../../../tests/artifacts/completion-4f9c9cdb3f8c4385a23bd9d7e76499d8/result.json).
- Soak cô lập **30 phút** qua 1.424 request và 29 lượt lịch. Lượt **15 phút** qua 700 request và 14 lượt lịch. Lượt **5 phút** sau sửa huỷ workflow qua 236 request và 4 lượt lịch. Cả ba có 0 request lỗi, trùng slot và workflow mồ côi. Lượt cuối đo p95 search khoảng 22,9 ms và bộ nhớ đỉnh khoảng 46,0 MB. Các lượt dùng snapshot mã riêng. Đây là tải HTTP/SQLite và lịch trong Hub cô lập. [30 phút](../../../tests/artifacts/soak-22643465d56d4d9caf4ddb21d4ddf181/result.json) · [15 phút](../../../tests/artifacts/soak-52fbc500ae94498c9a22de40293da789/result.json) · [5 phút](../../../tests/artifacts/soak-6f26ac5f09c943f29b0f92267c1963b8/result.json).
- Đối chiếu chính khớp **25 project ID**, **387 ID học liệu**, SHA-256 toàn bộ row và bốn tệp nguồn/quyền. EnglishFlow còn **287 `NEEDS_REVIEW`**, MandarinZone còn **100 `BLOCKED_RIGHTS`**. Có 0 review, export, receipt hoặc grant cá nhân. Có 18 notification, một lịch đã lưu ở trạng thái tắt và 0 task đang chạy. Dashboard hiển thị 13 dirty theo Git đã lưu. Snapshot Git mới trước đó thấy 15 và được giữ riêng trong báo cáo. [Preservation](final-preservation.md) · [Đối chiếu cuối](../../../../_tungos_audit-20261208/release-final-readonly-c4a0c6b8c01a42e3a0f28e0097a0a6c3.json).
- Backup chính V2 `D:/ReactJS/.tungos-data/backups/20261208T063934-ecc3623d` có ba SQLite đạt integrity. Bản restore ở thư mục mới khớp checksum, số row và tham chiếu, scheduler tắt. PostgreSQL 18.7 đã dump/restore hai DB thử bằng bộ EnterpriseDB có hash vendor và chữ ký hợp lệ. Archive 389.502.595 byte được giữ cùng binary và bằng chứng. [Restore report](../../../tests/artifacts/release-restore-81acd4e5a9934279b7b7c2ce7ff560b6/restore-report.json) · [Native PostgreSQL](final-native-postgres.md).
- Đo metadata trên sáu thư mục artifact/backup/audit ghi **3.148.868.720 byte logical**, trong đó **2.390.610.233 byte** thuộc tệp tạo từ 09:50 giờ địa phương. Có 56 đường dẫn liên kết bỏ qua và 51 lỗi đọc metadata. Các cửa sổ tạo và sửa chồng lấp. Số đo là phần đã quan sát và khác dung lượng thu hồi. [Chi tiết kích thước](../../../../_tungos_audit-20261208/release-final-readonly-c4a0c6b8c01a42e3a0f28e0097a0a6c3.json).
- TungOS đã giới hạn DACL ở vùng dữ liệu chính cho tài khoản sở hữu và SYSTEM, lưu SDDL cũ, nạp runtime mới và tạo backup. Các host thử đã dừng theo ownership, theo thứ tự Career/worker rồi Knowledge và PostgreSQL. Kiểm tra socket chỉ thấy core 15173 lắng nghe trong các cổng TungOS và fixture đã kiểm. Shared `MSSQLSERVER` vẫn ở trạng thái `Running`. [Shutdown](../../../tests/artifacts/final-build-orchestrator/career-shared-host-7e07ec218d0040e3a58fd2b9cd91a943/final-owned-shutdown.json) · [DACL](windows-data-acl.md).
- Sự cố Knowledge/Vite trước đó còn trong hồ sơ. Lần build cũ có thể đã tạo và xoá `.vite-temp`, với bằng chứng lịch sử chưa đủ để đối chiếu từng tệp. Build mặc định còn bị chặn ở trường hợp chưa chứng minh cô lập. [Incident](../2026-12-07/knowledge-build-incident.md) · [Phạm vi guard](final-build-orchestrator.md).

## USER ACTIONS REQUIRED

| Việc cần người dùng thực hiện | Ở đâu, dữ liệu nào và cách xác nhận |
| --- | --- |
| Chọn dữ liệu cá nhân để kết nối Knowledge/Career | Sao lưu DB và uploads của app nguồn vào đích riêng trước khi triển khai bản có grant. Trong mỗi app đăng nhập bằng tài khoản của bạn rồi mở **Kết nối TungOS** để cấp đúng scope. Dán URL loopback và token ở **TungOS → Kết nối**, chọn kiểm tra. Thành công khi readiness và grant hiện đúng scope, tìm/mở thấy dữ liệu của owner, revoke ở nguồn chặn được lần đọc sau. [Hướng dẫn](../../setup-1.0.md). |
| Duyệt 287 câu EnglishFlow bằng chuyên môn | Trong **Học liệu**, lọc EnglishFlow và mở Review Center hoặc xuất phiếu. Người có chuyên môn xem câu gốc và đáp án, ghi quyết định gắn với hash/version. Kiểm tra preview trước khi lưu. Chỉ đưa mục đã đủ quyền và duyệt vào pack. |
| Xác nhận quyền của 100 mục MandarinZone nếu muốn sử dụng | Kiểm bằng lô và phiên bản với bên cấp quyền. Lưu bằng chứng đúng phạm vi trước khi thay trạng thái ở Review Center. Hiện 100 mục còn cách ly. |
| Cung cấp môi trường thử khi cần ba app còn lại | Expo cần một thiết bị hoặc emulator Android phù hợp để kiểm SQLite và media. LensHub và DX-OS cần Docker hoạt động và DB/volume thử riêng. DX-OS còn cần Go, OIDC và Nextcloud thử. Xác nhận readiness và ownership trên dữ liệu thử trước khi chạy profile. [Audit profile](final-build-orchestrator.md). |
