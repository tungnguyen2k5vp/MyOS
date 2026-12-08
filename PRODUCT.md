# TungOS

<!-- impeccable:product-schema 1 -->

## Platform
web

## Stack
Delegated by the user's full specification: a small native web UI and Python stdlib/SQLite hub, selected in ADR 001 after examining existing applications. Existing application stacks remain independent.

## Users
Một người dùng vận hành các dự án local trên máy Windows, dùng thường xuyên trên desktop và cần truy cập được bằng màn hình hẹp.

## Product Purpose
Một điểm truy cập để xem dự án, trạng thái thật, tác vụ đã kiểm tra và các ứng dụng tài liệu, học liệu, nghề nghiệp đang có. Dữ liệu cơ bản lưu được khi chưa có AI key.

## Constraints
Giao diện tiếng Việt; không xóa dữ liệu; giữ thay đổi local và DB ứng dụng cũ; không gửi CV/email hoặc xuất bản tự động; chỉ scan workspace được cấp. Trạng thái không giả lập. Accessibility, keyboard, loading/empty/error và responsive bắt buộc.
