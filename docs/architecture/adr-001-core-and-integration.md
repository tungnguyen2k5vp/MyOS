# ADR 001 — Hub nhỏ, ứng dụng độc lập

Ngày: 07/12/2026. Workspace được xác minh: `D:\ReactJS`.

## Bằng chứng và quyết định

`DX-OS/README.md`, `backend/internal/platform/httpapi/router.go`, `frontend/src/app/app.routes.ts` và `backend/go.mod` chứng minh đây là ứng dụng mua sắm, ngân sách, duyệt và báo cáo. Router phụ thuộc domain procurement; UI dùng Keycloak; runtime cần PostgreSQL/Nextcloud. Checkout `main` tại `eed1712a` có nhiều thay đổi local. Máy chưa có lệnh Go; Docker daemon không chạy. Đưa registry và runner vào đó sẽ buộc hub cá nhân phụ thuộc stack nghiệp vụ và chạm nhiều thay đổi của người dùng.

Chọn hub mới tối thiểu tại `TungOS`: Python 3.14 stdlib, SQLite, HTML/CSS/JavaScript native. Không cài dependency mới, không đổi stack app cũ. Dữ liệu runtime mặc định tại thư mục `.tungos-data` cạnh source, ngoài mọi Git root đã phát hiện; đường dẫn lấy từ tham số/environment, không hardcode ổ đĩa trong code.

P0 được ghi trước khi viết mã nghiệp vụ. Snapshot gốc ở `../_tungos_audit-20261207/workspace-inventory.json`; báo cáo chi tiết được các agent đọc độc lập và hợp nhất tại `docs/audit`.

## Tích hợp

Ưu tiên registry + mở URL đã cấu hình, adapter có giới hạn, rồi thay đổi tối thiểu app nguồn. Không sao chép cookie/JWT, không gộp DB, không coi cùng remote là cùng checkout.

- AI Knowledge Assistant: .NET/PostgreSQL/React, parser và lexical search đã có. Search đang bị chặn bởi cấu hình chat ở UI; sửa hẹp bằng endpoint dùng lại search engine, không viết RAG mới.
- Education: `LuyenThiHSK/scripts/data` có pipeline riêng; EnglishFlow dùng JSON/localStorage, HocTiengTrungApp dùng Expo/SQLite. Mapping riêng, không đoán schema chung.
- Career: `VietCareer AI` remote khớp VietCareer; `Interview Practice` và Resume-Matcher có nghiệp vụ riêng. InternProcurement là mua sắm, không phân vào nghề nghiệp.
- LensHub có RepoLens/PerkRadar/PlanLens; giữ nguyên, tận dụng adapter khi khả năng thực tế phù hợp.

## Ranh giới

API đặc quyền có session, Host/Origin/CSRF và root allowlist ngay từ P1. Runner chỉ cho recipe được kiểm tra, không có shell tự do. Disk Insights chỉ đọc. Không triển khai thao tác xóa. Không tự chạy migration/seed vào DB hiện hữu hoặc gửi dữ liệu ra ngoài. AI vẫn tùy chọn.

## Giới hạn

Giữ `NOT_RUN/BLOCKED` cho tích hợp chưa chạy; endpoint/component có mã chưa phải bằng chứng app chạy. Không gọi P3–P5 hoàn tất chỉ từ deep link hoặc fixture. PostgreSQL/Docker/provider chưa sẵn sàng chỉ chặn module tương ứng.
