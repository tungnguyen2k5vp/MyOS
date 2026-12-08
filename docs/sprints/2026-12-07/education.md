# Education completion sprint — 2026-12-07

## Kết quả

`education.py` giữ hàm `overview(workspace)` cũ và xuất thêm `Education(data_root:Path, workspace:Path)`. `education_store.py` lưu registry, version/source hash, evidence hash, raw snapshot, batch, staging, reviews, exports, receipts và source–target mapping trong **education.sqlite3** riêng tại data_root. SQLite PERSIST journal, không có SQL DELETE hoặc cleanup. Không sửa app nguồn/schema/lockfile/build/data, không crawler hoặc cài dependency. Chỉ dùng JSON thực workspace đã được allowlist.

Catalog hiện có:

| catalog_id | Nguồn thật / quyền | Xử lý |
|---|---|---|
| englishflow-ielts | EnglishFlow/public/content/ielts-tests.json; 27 tests/287 questions; quyền từ từng exam và docs/data-sources-and-licenses.md, giữ evidence hash | Giữ nguyên exam/section/passage/order/audio/type/answer/explanation; tất cả chờ duyệt, không tự approve |
| hsk-original-sample | LuyenThiHSK/data/editorial/hsk-mvp-sample.json; 32 câu; quyền từng batch được giữ | **Fixture kỹ thuật AI-assisted**, không phải corpus đã duyệt; schema từ shared/hsk-bank.mjs thật qua Node helper chỉ đọc |
| mandarin-zone-01 | HSK4-MandarinZone-Data/data/test-01.json; LICENSE CC BY-NC-SA4 | 100 câu BLOCKED_RIGHTS; giữ raw/type/media, không cố ép commercialAllowed=true |

Registry chỉ nhận catalog_id, không nhận path/URL/giấy phép do browser tự cung cấp. Source phiên bản mới được nhận bằng bấm đăng ký lại cùng catalog sau khi file thay đổi; byte hash/evidence hash đổi tạo version bất biến mới. Nguồn cũ giữ nguyên; export source version cũ bị chặn. Register/stage lặp cùng byte không nhân đôi. Path kiểm từng component, từ chối symlink/junction; đọc tối đa16MiB, normalize tối đa2.000 câu. Parser PDF/CSV/HTML chưa được đưa vào workflow này; pipeline cũ giữ nguyên vì có unlink/DELETE trái chỉ dẫn phiên này. LensHub đã được audit có gateway; không cần thêm crawler cho ba local JSON đã gặp.

## Method/API contract cho agent tích hợp

Các route sau là mapping đề nghị cho server hiện có; agent điều phối là nơi wire session/Host/Origin/CSRF. Không có generic file/path/shell route. Tất cả dữ liệu nguồn phải render bằng text escaping.

| HTTP đề nghị | Method Python | Input / output |
|---|---|---|
| GET /api/education | overview() | apps/sources/warnings cũ + catalog,registered_sources,counts theo status,batches |
| GET /api/education/catalog | catalog() | Danh sách catalog có metadata/path evidence |
| GET /api/education/sources | sources() | Source/version/hash/rights/documents/questions/processing_status/error |
| POST /api/education/sources | register_source(body) | **Chỉ** {catalog_id}; các path/quyền khác bị từ chối |
| POST /api/education/stage | stage(body.source_id) | batch/replayed/status/items; raw snapshot source version, không đọc lại byte thay đổi ngoài register |
| GET /api/education/items | items(version_id=None,limit=200,offset=0) | limit1..2000, row payload/status/errors/hash |
| GET /api/education/items/:id | item(id) | Nội dung/quan hệ/source version, lỗi, review state |
| POST /api/education/items/:id/validate | validate(id) | Dùng HSK schema thật, EnglishFlow actual enums/answers/passage/media; không đoán đáp án |
| GET /api/education/items/:id/duplicates | deduplicate(id) | Exact hash + near ratio>=.88, tối đa2.000 rows/30 near results; chỉ preview, không tự merge |
| POST /api/education/items/:id/edit | edit(id,body) | {expected_hash,question}; ID câu immutable; revision mới cần duyệt, revision cũ SUPERSEDED, lịch sử giữ |
| POST /api/education/items/:id/review | review(id,body) | {expected_hash,decision:APPROVED hoặc REJECTED,reviewer,note,answer_verified,rights_verified}; approve cần validation sạch + hai cờ true, tên/ghi chú cụ thể |
| POST /api/education/export | export(body) | {target:luyen-hsk hoặc englishflow,item_ids:[...],dry_run:true mặc định}; preview trước; false lưu artifact bất biến + receipt export replay |
| POST /api/education/import | import_target(body) | {export_id,dry_run:true mặc định}; apply false cần expected_preview_hash từ preview hiện tại |

Errors là ValueError với code/message cụ thể; source/target chưa cấu hình không trả success. Counts là trạng thái thực SQLite, không hardcode progress. Stage chạy có giới hạn; chưa worker cancellation riêng và không giả phần trăm.

Review gắn item hash: không thể dùng review cũ cho nội dung sửa; source phiên bản đổi chặn export cũ. AI không tự chọn hoặc sửa đáp án. Chỉ người dùng qua phiên core có thể thực hiện quyết định; trong tests reviewer “TECHNICAL TEST ONLY” chỉ ở DB fixture riêng, không ghi quyết định vào app nguồn/corpus thật.

## Adapter

HSK preview/apply dùng cấu hình server-side **TUNGOS_HSK_URL** (chỉ http://127.0.0.1:port, không path/query/credentials/redirect/proxy) và **TUNGOS_HSK_ADMIN_TOKEN**, không nhận từ browser hoặc log ra. Dùng existing GET admin/questions/export, POST admin/questions/import, PATCH admin/questions/:id expectedRevision. Chỉ nhập draft NEEDS_REVIEW, **không publish**.

Preview so sánh source/target/last-export payload: INSERT, LINK_IDENTICAL hoặc UPDATE_REVIEWED. Target có sửa ngoài mapping -> CONFLICT có old/new, không ghi đè. Apply bắt buộc preview hash chưa đổi; PATCH có optimistic revision của API nguồn. Sau từng thao tác, GET readback khớp mới lưu mapping/receipt. Receipt giữ từng record; lỗi giữa nhiều record trả partial receipts, không tuyên bố toàn batch nguyên tử. Transaction thực thuộc importer mỗi record; không có rollback xóa dữ liệu.

EnglishFlow đã xác minh `src/IeltsExams.tsx` import **public/content/ielts-tests.json ở build time**, không có API content import. Adapter xuất đúng Exam/ExamSection/ExamQuestion, giữ group và metadata; không cho chọn thiếu câu của một exam vì sẽ làm sai mode/thời lượng. Artifact có `_tungos` provenance/review bindings. Import-target EnglishFlow trả BLOCKED rõ ràng; chưa thay source pack/build hoặc tự ghi app dữ liệu. Đây là khoảng trống còn lại để làm importer độc lập được app hỗ trợ, không gọi artifact export là đã hiển thị UI. HocTiengTrungApp/Expo adapter vẫn chưa triển khai.

## Kiểm chứng

Lệnh chạy từ workspace, không cleanup artifacts:

```powershell
python -B -X utf8 TungOS/tests/check_education.py
python -B -X utf8 TungOS/tests/check_education_live.py
```

`check_education.py` PASS: source thật EnglishFlow287, stage replay, pending gate, complete exam/passages, immutable edits và stale review, missing/media checksum quarantine, Mandarin NC100 blocked, persistence, source byte đổi trên bản sao riêng thànhversion2 và chặn export cũ. HSK32 dùng schema thật; transport contract fixture riêng kiểm import/replay/manual conflict. Không gọi transport fixture là live integration.

`check_education_live.py` PASS (artifact `tests/artifacts/education-live-5869e58f8415468a95670a6157f3deec/result.json`): actual unmodified `createHskExamService` từ LuyenThiHSK, seed=false, HTTP thật + DB SQLite **mới** trong test artifact. Adapter đưa **1 câu mới vào DB trống**; đọc lại NEEDS_REVIEW, replay vẫn1; chỉnh tay target qua real PATCH gây conflict. Không còn ambiguity do startup seed của checkpoint cũ. Process do chính Popen handle test tạo đã dừng; tất cả DB/log/cache giữ lại. Test host chỉ là harness quanh service gốc, không thay thế production app authentication hoặc UI.

Chưa có human specialist approval thực; chưa nhập/publish corpus thật, chưa browser verification mới cho store/UI core (agent điều phối thực hiện). Browser HSK desktop/mobile/audio ở checkpoint trước vẫn chỉ là sample fixture đã nêu trong P4 cũ. Không dùng kết quả đó để tuyên bố workflow mới có UI đã kiểm.

Backup cần thêm education.sqlite3 bằng SQLite backup API vào scope do core quản lý; không copy DB đang ghi và không gọi backup core cũ là đã chứa store này. Không process mới còn sống sau tests của agent này.
