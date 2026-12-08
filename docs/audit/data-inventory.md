# Dữ liệu và quyền sở hữu

Metadata/JSON pack công khai hoặc fixture được phép; không đọc CV, secret, DB thật hay nội dung backup. Số dưới đây là đơn vị đã đo, không phải số người dùng, chất lượng hoặc quyền đã duyệt. Nguồn: [Knowledge](../../../_tungos_audit-20261207/knowledge.md), [Education](../../../_tungos_audit-20261207/education.md), [Career](../../../_tungos_audit-20261207/career.md).

| Vị trí dưới D:\ReactJS | Đơn vị / số đo | Quyền / chủ dữ liệu / giới hạn |
|---|---|---|
| EnglishFlow/public/content/ielts-tests.json | 27 tests; 287 question entries qua sections | App EnglishFlow; chưa kiểm nội dung từng câu/asset hoặc UI |
| EnglishFlow/public/content/library-expansion.json | 20 stories; 20 mixed; 8 news | Pack entries, không cộng thành DB records |
| EnglishFlow/public/content/vocabulary-expansion.json | 1.342 words | Provenance theo docs/data-sources-and-licenses.md; authored CC BY4, Skypedia CC BY-SA4, Gutenberg theo ebook/lãnh thổ, asset/audio riêng; chưa duyệt toàn pack |
| HocTiengTrungApp/src/data/hsk-vocabulary.json | 11.828 entries | complete-hsk MIT, CVDICT CC BY-SA4; nghĩa Việt machine-derived; app SQLite/Supabase ownership riêng |
| LuyenThiHSK/public/data/fourchinese/words.json | 11.870 entries | Không gộp với 11.828 entries của Expo; nguồn/quyền theo CONTENT_LICENSES/notices |
| HSK4-MandarinZone-Data/data/index.json | 19 entries; test-01..19 hiện hữu | CC BY-NC-SA4; không tự nhập qua source gate yêu cầu commercialAllowed=true |
| HSK4-MandarinZone-Data/data/test-01.json | 100 question entries trong đúng 1 file | Chưa tổng 19 file; không suy 1.900 câu đã kiểm |
| LuyenThiHSK/.runtime/hsk-content.sqlite + WAL/SHM | Có file; row counts UNKNOWN | App sở hữu. Không mở/copy nóng/migrate/reset; cần SQLite backup nhất quán khi thực hiện sau |
| 4Chinese-Archive | ZIP/metadata/APK/history hiện hữu, chưa đọc nội dung | Backup cá nhân, giữ nguyên; không coi là rác |
| AI Knowledge Assistant/demo/ | 10 immediate files, 9.275 bytes | Authored fixture theo README, không phải corpus thật người dùng |
| AI Knowledge Assistant/.local/pgdata | Cluster directory tồn tại, DB rows UNKNOWN | App PostgreSQL lưu original bytea/chunks/versions/accounts; không startup vì auto migration |
| AI Knowledge Assistant/.local/models/ | 3 GGUF files: 131.953.504 / 1.117.320.736 / 2.497.281.120 bytes | Đã có sẵn, không tải/chạy; model-specific rights chưa xác minh; không suy provider ready |
| AI Knowledge Assistant/.local/ | Secret-named files/dev key/cache/publish tồn tại | Chỉ tên/size cần thiết, không nội dung secret; giữ nguyên |
| LensHub/data/repolens/reports.json | 24 bytes | Không parse; report count UNKNOWN |
| LensHub/data/planlens/analyses.json | 2 bytes | Không parse; session count UNKNOWN |
| LensHub/data/backups/ | 2 immediate files; 193.378 bytes | Không mở/restore; backup rights theo dữ liệu nguồn |
| LensHub external PostgreSQL volume | README tên perkradar_perkradar-postgres | Không query Docker/DB để xác minh rows; app sở hữu; không prune/remove |
| VietCareer AI user layer | cv.md/config/jds/reports/output/documents/interview-prep là nhóm dữ liệu theo hướng dẫn | Không đọc/enumerate hồ sơ; root thực có thể CAREER_OPS_ROOT/CAREER_OPS_DATA_DIR; counts UNKNOWN |
| VietCareer AI/product Postgres | source_document bytea/text; profile/artifact JSONB/PDF; saved_job snapshots | Không mở DB; live/demo tách riêng; app sở hữu, core chỉ sourceSystem+sourceId/version |
| Resume-Matcher apps/backend/data và jobs | Theo AGENTS là personal data; counts UNKNOWN | SQLite/Postgres app sở hữu; startup có legacy migration và worker, không tự chạy |
| Interview Practice SQL Server | Schema sessions/turns/progress/source versions có trong code | Counts UNKNOWN; Development có migration/seed, không startup DB thật |
| TungOS data root | Core metadata SQLite và task SQLite, đường dẫn cấu hình startup | Không chứa bản sao DB app. backup() dùng SQLite backup từng DB; chưa chứng minh snapshot liên-DB cùng thời điểm. Data root cụ thể theo STATUS mới nhất |

Tất cả số pack đo qua Python JSON parse/count read-only (PASSED). File-byte metadata không chứng minh file JSON rỗng/hợp lệ hoặc source rows. Snapshot ban đầu có 38 top directories/22 Git marker candidates/58 manifests: đây là kiểm kê workspace gồm cache/reference, không phải 38 app hay 22 sản phẩm. `_cache`/`.m2`, logs/output/outputs giữ nguyên, chưa gắn owner từng file và không có quyền xóa.

Gate P4 hiện tại HSK_SERVER_V1 chỉ nhận source license CC0/CC BY4/CC BY-SA4/project-original, rightsStatus VERIFIED_OPEN/ORIGINAL và commercialAllowed=true. Nguồn NC/unknown phải giữ staging/private review hoặc dùng adapter tuân thủ quyền riêng; không sửa nhãn để vượt gate. Fixture kỹ thuật AI-assisted không tự biến thành học liệu được chuyên gia duyệt. Human review và batch thật đủ quyền vẫn là blocker nghiệm thu tích hợp, tách khỏi schema/HTTP kỹ thuật.

Không gửi tài liệu riêng lên provider, không bật provider/crawler, không cài/tải thêm dữ liệu. Giữ LICENSE/NOTICE khi sao chép mã/asset; giấy phép repo không đại diện mọi dataset. Không xóa dữ liệu ở bất kỳ đâu trong phiên này, kể cả fixture/temp.

P4 isolated fixture artifact mới: education-fixture-1796655377221/result.json ghi32 normalized question entries,32 before/after,1 invalid quarantined,32 pending review và3 catalog sample; không phải production rows. Runtime nằm dưới audit và giữ nguyên. Existing fixture seeded on startup, nên replay không phải bằng chứng batch thật mới đã vào app.
