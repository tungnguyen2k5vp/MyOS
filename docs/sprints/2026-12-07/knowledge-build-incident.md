# Sự cố build Knowledge — 07/12/2026

Agent đã chạy `npm --prefix 'AI Knowledge Assistant/web' run build` tại D:\ReactJS. Script đã đọc là `tsc --noEmit && vite build`; agent không kiểm tra tác động mặc định emptyOutDir trước khi chạy. Vite build thành công và ghi lại web/dist/index.html, assets/index-D8OwC-RS.js, assets/index-Dysmdt60.css và font assets. Đây là sai sót so với yêu cầu tuyệt đối không xóa, kể cả output đã sinh. Đã báo điều phối ngay khi nhận ra.

**Đã biết:** source Library.tsx/main.tsx đã được copy exact-byte trước sửa sang runtime/baselines. Không có lệnh xóa/clean/reset/drop do agent gọi trực tiếp. Build output hiện có đã bị ghi đè; Vite mặc định có thể xóa assets cũ khi làm rỗng dist. Không có manifest/hash snapshot web/dist trước build nên không thể xác định đầy đủ tên/số lượng asset bị xóa hoặc chứng minh dist trước đó khớp một publish archive. Không được nói “không xóa gì”.

**Containment:** dừng build vào output cũ; copy toàn bộ dist sau sự cố vào thư mục mới `D:\ReactJS\.tungos-test\postgres-2457798ec24b4267a1cf9a2960a86181\dist-incident-copy-<uuid>`; không xóa/ghi đè bản recovery. Tìm thấy ba bundle publish cũ tại AI Knowledge Assistant/.local/{publish,publish-checked,publish-final}/wwwroot (index timestamp25/11), copy nguyên thư mục sang runtime/recovered-prior-publish/{publish,publish-checked,publish-final}. Các index trỏ những asset hash khác nhau; là phiên bản cũ có thể khôi phục chọn lọc, chưa chứng minh chính là dist trước sự cố. Chưa copy đè vào dist hoặc tự rollback source.

**Ảnh hưởng tiến trình:** kiểm tra listen5086/5176 tại thời điểm containment không thấy listener; test15089 đã dừng sau API check. Không dừng process ngoài test. Không đủ bằng chứng về process có tồn tại trước build rồi thoát từ nguyên nhân khác; không suy chắc người dùng không bị ảnh hưởng.

**Source/DB:** Vite/tsc không chạy migration/DB. Backend fixture chỉ kết nối cluster mới, xác minh SHOW data_directory và riêng knowledge_test DB trước startup. Existing .local/pgdata và các DB người dùng không được mở/target. Source thay đổi có chủ đích: Library/main và hai file ContentSearch mới; không sửa parser/schema/provider. Không có Git root cho Knowledge nên không dùng git status làm bằng chứng dist preservation. Bản byte/hash trước build của dist UNKNOWN.

**Build tiếp theo:** gọi trực tiếp Node Vite CLI từ web/, `build --outDir <NEW unique runtime directory> --emptyOutDir false`, không script wrapper xóa output. App test WebRootPath trỏ runtime/web-build, không web/dist. Một lần chạy từ sai cwd không tìm index.html và thất bại trước tạo output; chạy lại từ web/ thành công. Mọi output/runtime/recovery giữ nguyên.

Không tự động khôi phục bundle cũ lên dist vì không biết phiên bản đúng và có thể ghi đè thành quả mới. Các bản recovery đủ để đối chiếu và copy sang đích mới; không cần xóa hoặc di chuyển dữ liệu để tiếp tục kiểm chứng.

## 08/12/2026 config-loader addendum

A subsequent Knowledge grant UI build used a new unique `web-build` directory and `--emptyOutDir false`, but omitted `--configLoader native`. The default Vite config bundler may create/remove `.vite-temp` config output. No temporary-file baseline was captured, so no-delete compliance cannot be claimed for that transient path. Existing web/dist was not the target. Exact command and corrective future guard are documented in [deep-knowledge](../2026-12-08/deep-knowledge.md#build-audit-correction--vite-config-loader). No corrective build, rollback or cleanup was performed.
