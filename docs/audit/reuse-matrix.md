# Ma trận tái sử dụng

Đọc cùng [inventory](workspace-inventory.md), [dữ liệu](data-inventory.md) và [cải tiến](improvements.md). `FOUND/PARTIAL/MOCK_ONLY/MISSING/ARCHIVED/UNKNOWN` mô tả mã/tài sản; `PASSED/NOT_RUN/BLOCKED` mô tả thực thi, không thay thế nhau. Không tuyên bố P3–P5 hoàn tất.

| Nhu cầu | Nguồn / bằng chứng chính | Feature | Execution / giới hạn | Quyết định nhỏ nhất |
|---|---|---|---|---|
| Core cá nhân | TungOS/core.py Registry/discover/confine; runner.py Runner | FOUND (mới) | NOT_RUN bởi agent hợp nhất; bằng chứng tích hợp do STATUS cập nhật riêng | Python stdlib/SQLite, chỉ metadata; giữ app độc lập |
| Dùng DX-OS làm core | DX-OS backend/go.mod, frontend/package.json; procurement stack | PARTIAL về phù hợp | Runtime BLOCKED theo điều phối: Go không PATH, Docker daemon dừng; không suy sản phẩm hỏng | Đăng ký app, không đưa core cá nhân vào nghiệp vụ procurement |
| Registry/settings | TungOS/core.py uuid5(path), register, save_settings | FOUND | Đọc tĩnh; root grants startup-only, timezone allowlist; chưa chứng minh restart trong báo cáo này | Giữ root/path riêng, không gộp checkout cùng remote |
| Task/log/cancel | TungOS/runner.py start/_work/cancel | FOUND, phạm vi nhỏ | Chỉ git.status/git.check/manifest.check; không dev/build recipe tùy ý. Test file có thật không đồng nghĩa đã pass | Chỉ recipe đã kiểm tra, không shell/auto npm script |
| Parse/chunk/version/dedup | AI Knowledge Assistant/server/{DocumentParser,Library,Ingestion}.cs | FOUND | NOT_RUN runtime; biên dịch phần sửa PASSED | App sở hữu PostgreSQL và tài liệu; không tạo engine mới |
| Tìm nội dung không AI | Search.cs Lexical/Find; Library.cs GET /api/knowledge/search | FOUND sau sửa, API-only | PASSED isolated build + validation; HTTP/SQL/UI NOT_RUN | Endpoint dùng owner+active versions, tắt embeddings rõ ràng; hub chỉ deep link |
| Citation / gỡ nguồn | Chat.cs Preview/Verify; Library.Delete | FOUND | NOT_RUN; kiểm ID/nguyên văn không chứng minh mọi nhận định được hỗ trợ | Giữ citation→chunk→version; không tự gán nhãn citation cho lexical result |
| Knowledge OCR | Parser PDF yêu cầu lớp chữ | MISSING | NOT_RUN | Chỉ cân nhắc PlanLens OCR qua worker nếu có nhu cầu thật |
| Provider/settings AI | Knowledge Provider.cs + KnowledgeOptions | FOUND / PARTIAL cấu hình UI | NOT_RUN model; không suy ready từ file GGUF | Server env/secret reference, không chia phiên ứng dụng |
| EnglishFlow content | src/IeltsExams.tsx; public/content; scripts/build-ielts-tests.mjs | FOUND đọc pack; PARTIAL adapter | PASSED parse/count; app/runtime NOT_RUN | Giữ app/localStorage; content adapter riêng, progress importer không phải content importer |
| Học Trung offline | HocTiengTrungApp/src/db/schema.ts; scripts/import-hsk.ts | FOUND | PASSED JSON count; Expo/runtime NOT_RUN | Giữ SQLite và identity; importer vocabulary khác importer exam |
| Education batch/review/exam | LuyenThiHSK/server/hsk-exam-service.mjs importBatch/publishExam; shared/hsk-bank.mjs | FOUND | P0 NOT_RUN; fixture kỹ thuật PASSED theo result.json (32 câu, replay, pending review); real integration BLOCKED, xem improvements | Adapter API HSK_SERVER_V1, không SQL trực tiếp; người thật review |
| Dataset MandarinZone | data/index.json/test-01..19.json; LICENSE | FOUND | PASSED JSON count; integration BLOCKED về source gate | CC BY-NC-SA4 không được đổi thành commercialAllowed=true |
| Archive / reference | 4Chinese README.txt; DeepTutor LICENSE/NOTICE + AGENTS | ARCHIVED / FOUND reference | NOT_RUN | Giữ archive; không phục hồi/cài runtime để làm hub |
| Career profile/JD/history | VietCareer AI/product/src/lib/{inputs,store,contracts}.ts; migrations/001_initial.sql | FOUND | NOT_RUN | VietCareer là chủ dữ liệu Career; mở app trước, read-only grant sau |
| Career durable jobs | product task_run, 008_reliability.sql, scripts/worker.ts | FOUND | NOT_RUN | Không kéo worker vào core; giữ idempotency/version/app auth |
| Interview/history | Interview Practice/server/Interviews.cs, Data.cs | FOUND | NOT_RUN; CV/JD prep integration PARTIAL vì browser-local | App riêng, không giả đồng bộ localStorage bằng API |
| CV/ATS/export | Resume-Matcher routers/applications.py,resumes.py; services/text_match.py | FOUND | NOT_RUN; AI-free save PARTIAL statically; scoring advisory | Mở specialist app; chưa cần mirror hai bộ hồ sơ |
| GitHub radar | LensHub RepoLens RepositoryAnalyzer/Controller/ReportStore | FOUND phân tích; PARTIAL snapshot radar | NOT_RUN; time-series, pagination/rate-limit chưa chứng minh | Adapter sau khi bổ sung auth; không suy tăng stars từ tổng hiện tại |
| OCR/URL đọc | LensHub PlanLens InputReader/UrlPolicy | FOUND | NOT_RUN; OCR tự xóa temp nên không chạy trong phiên cấm xóa tuyệt đối | Giữ pipeline pricing riêng; không transplant đồng bộ vào knowledge |
| Automation | LensHub PerkRadar AutomationEngine/ProviderRegistry | FOUND domain-specific | NOT_RUN; có crawling/autopublish, tuyệt đối không tự bật | Không nhầm provider registry với project registry; tránh hai scheduler cùng việc |
| Catalog demo / AI mock | LensHub seed DEMO, MockAiProvider | MOCK_ONLY cho đúng phần đó | NOT_RUN | Gắn nhãn demo; không quy kết cả LensHub là mock |
| ERP/QA/contest phụ | MiniErp, InternProcurement, KiemThu, MAIN, ĐBCLPM_PVB | UNKNOWN về tích hợp core | Shallow/read-only, NOT_RUN | Đăng ký độc lập. InternProcurement là mua sắm, MAIN có thể submit thật: không auto-run |

Giấy phép code Knowledge/LensHub/Interview chưa xác minh LICENSE root: UNKNOWN trước khi sao chép mã. Đăng ký/mở app không cần tách mã. VietCareer MIT; Resume-Matcher Apache2; DeepTutor Apache2; giữ notices, quyền asset/học liệu đánh giá riêng. Xem báo cáo gốc để phân biệt route đã đọc và runtime chưa kiểm tra.

Không có API grant xuyên app được chứng minh. Không copy cookie/JWT, không dùng browser token để giả API, không nhập CV/source vào core. Liveness không đại diện DB/worker/provider readiness. RepoLens permitAll/CSRF-disabled cần ranh giới mới trước bất kỳ integration đặc quyền nào; CSP Knowledge frame-ancestors none nên dùng mở app thay iframe.
