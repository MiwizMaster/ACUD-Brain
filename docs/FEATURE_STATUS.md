# Trạng thái chức năng — ACUD Brain v1.1

Ngày: 2026-12-02. Bảng này trả lời yêu cầu: *chức năng nào đã chạy thật, chức năng nào đang dùng mock, nội dung nào còn thiếu điều kiện triển khai*.

Quy ước:

- **CHẠY THẬT**: code thật, chạy trên PostgreSQL/Redis/Celery/sandbox thật, đã kiểm bằng test tự động và/hoặc thao tác trình duyệt trên cụm Docker Compose.
- **MOCK**: chạy được end-to-end nhưng phần AI là provider mô phỏng (nội dung có nhãn `[MOCK]`), vì chưa có API key.
- **SẴN SÀNG, CHƯA KIỂM LIVE**: code tích hợp thật đã viết và kiểm bằng giả lập giao thức (HTTP mock transport, remote Git cục bộ, Drive giả), nhưng chưa gọi dịch vụ thật vì thiếu key/quyền.
- **THIẾU ĐIỀU KIỆN**: không thể làm/kiểm khi chưa có thứ ACUD cung cấp.
- **CHƯA LÀM**: ngoài phạm vi v1.0 hoặc để giai đoạn sau.

## 1. Nền tảng và dữ liệu

| Chức năng | Trạng thái | Ghi chú |
|---|---|---|
| Database PostgreSQL 16 + PostGIS + pgvector, migration Alembic | CHẠY THẬT | Migration `0001`, FK composite theo `project_id` chặn liên kết chéo dự án |
| Đăng nhập, phiên cookie HttpOnly + CSRF, mật khẩu Argon2id, giới hạn tần suất đăng nhập theo IP và email | CHẠY THẬT | |
| Phân quyền 6 vai trò, membership theo dự án, kiểm server-side mọi API/tìm kiếm/tải tệp/job/sự kiện/xuất | CHẠY THẬT | Ca nghiệm thu 6 (IDOR) đạt |
| Audit log chuỗi hash, lệnh `acud-api verify-audit` | CHẠY THẬT | |
| Kho tệp gốc bất biến theo SHA-256, ngoài webroot | CHẠY THẬT | |
| Upload nhiều tệp, upload chia khúc có resume | CHẠY THẬT | Ca 7 đạt |
| Đọc PDF có lớp chữ/DOCX/XLSX/CSV/TXT/MD kèm locator (trang/đoạn/ô) | CHẠY THẬT | |
| GeoJSON: nhập, CRS, kiểm topology, diện tích, nằm trong ranh, preview | CHẠY THẬT | PostGIS |
| Tìm kiếm full-text (không dấu) + semantic (pgvector) | CHẠY THẬT, có giới hạn | Semantic dùng embedding băm cục bộ (không gửi dữ liệu ra ngoài), chất lượng thấp hơn mô hình embedding thật |
| Xác minh nguồn/chỉ tiêu, xử lý trùng, phát hiện số liệu OCR mơ hồ | CHẠY THẬT | Ca 3 đạt |
| Snapshot khóa nguồn/chỉ tiêu, phát hiện nguồn đổi sau duyệt | CHẠY THẬT | Ca 4 đạt |
| Ngân sách dự án, giữ chỗ chi phí trước khi gọi AI, chặn khi vượt | CHẠY THẬT | Chi phí là **ước tính** theo `ACUD_PRICE_JSON`, chưa đối soát hóa đơn nhà cung cấp |
| Thông báo trong ứng dụng, luồng sự kiện SSE | CHẠY THẬT | |
| Bảng điều hành Tổng quan (`/dashboard/overview`): KPI, dây chuyền, tác vụ 14 ngày, trạng thái AI, hoạt động | CHẠY THẬT | Số liệu đếm từ database thật; quản trị hệ thống chỉ thấy số đếm |
| Trang Kho tri thức (`/knowledge/overview`): 5 lớp lưu trữ, cấu trúc, thống kê | CHẠY THẬT | Tiêu đề tài liệu chỉ hiện cho thành viên dự án |
| Dữ liệu minh hoạ (`acud-api demo-seed`) | MINH HOẠ, có nhãn | 3 dự án `DEMO-…`, 4 tài khoản `demo.*`; đi qua đúng API thật nhưng số liệu và nội dung AI là giả lập. Xoá: không tạo trên máy chủ production |

## 2. Workflow và AI

| Chức năng | Trạng thái | Ghi chú |
|---|---|---|
| Hàng đợi tác vụ (Celery + Redis, trạng thái bền vững trong PostgreSQL), lease/heartbeat, idempotency, kết quả trễ, worker khởi động lại | CHẠY THẬT | Ca 8, 9, 10 đạt |
| DAG phụ thuộc giữa các mục, phát hiện chu trình | CHẠY THẬT | |
| Vòng viết → phản biện nội dung + hình/bảng + tính toán → kiểm máy → phản biện tổng hợp → sửa → tái kiểm (≤2 vòng) → chờ quyết định | CHẠY THẬT với AI MOCK | Luồng, trạng thái, dữ liệu là thật; nội dung AI là mô phỏng có nhãn `[MOCK]` |
| Kiểm máy (ranh, hiệu lực pháp lý, OCR, trùng vốn, chỉ tiêu, trích dẫn) | CHẠY THẬT | Ca 1, 2, 5 đạt |
| Sandbox tính toán Python (AST allowlist + container không mạng, read-only) | CHẠY THẬT | Production bắt buộc chế độ `service` |
| Chặn prompt injection, tệp độc, SSRF | CHẠY THẬT | Ca 13 đạt |
| Provider OpenAI (Responses API) | SẴN SÀNG, CHƯA KIỂM LIVE | Thiếu API key + model ID |
| Provider Anthropic Claude (SDK chính thức, streaming) | SẴN SÀNG, CHƯA KIỂM LIVE | Thiếu API key + model ID |
| Provider Gemini | SẴN SÀNG, CHƯA KIỂM LIVE | Thiếu API key + model ID |
| Provider Perplexity | SẴN SÀNG, CHƯA KIỂM LIVE | Thiếu API key + model ID |
| Thiếu key → báo `PROVIDER_NOT_CONFIGURED`, không tự rơi về mock | CHẠY THẬT | Ca 12 đạt |
| Retry có backoff, circuit breaker, timeout | CHẠY THẬT (kiểm bằng giả lập HTTP) | |
| Nghiên cứu nguồn (Gemini/Perplexity song song), ứng viên chờ xác minh | MOCK | Ứng viên mô phỏng có URL `example.invalid` |
| Strategy Engine: phương án độc lập GPT/Claude, chấm 100 điểm, quyết định | CHẠY THẬT với AI MOCK | Chấm điểm và quyết định do người dùng là thật |
| Vai trò chuyên gia (AboutMe kế thừa baseline/roles) có phiên bản, 23 vai trò / 6 nhóm | CHẠY THẬT | Nội dung vai trò cần chuyên gia ACUD duyệt |
| Chuyên gia AI học từ chuyên gia thực tế (văn phong, tư duy, bài học, checklist, ví dụ, thuật ngữ; tải văn bản mẫu; duyệt/ngừng dùng) | CHẠY THẬT | Mục đã duyệt được đưa vào prompt của vai trò (bọc chống injection). Hiệu quả trên văn bản AI chỉ đánh giá được khi có API key thật. Chưa tự trích văn phong từ hồ sơ cũ bằng AI |
| Phản biện thật đủ 4 API (ca nghiệm thu 17) | THIẾU ĐIỀU KIỆN | Cần 4 API key + model ID. Lệnh kiểm: `docker compose exec api acud-api provider-smoke` |

## 3. Tích hợp ngoài

| Chức năng | Trạng thái | Ghi chú |
|---|---|---|
| GitHub (kho làm việc): mirror Markdown/review JSON/manifest qua outbox, nhánh riêng, không force push, báo xung đột | SẴN SÀNG, CHƯA KIỂM LIVE | Đã kiểm với remote Git cục bộ (ca 16). Cần repo private + deploy key của ACUD |
| Google Drive (kho hồ sơ): đồng bộ input theo changes cursor, kiểm hash, tải bản xuất lên output | SẴN SÀNG, CHƯA KIỂM LIVE | Đã kiểm với Drive giả (ca 16). Cần service account + 2 thư mục Drive |
| Outbox: báo `pending/failed/skipped/conflict`, không giả báo đồng bộ | CHẠY THẬT | |
| Email / Dot thông báo | CHƯA LÀM | Spec để tùy chọn |
| SSO (Google Workspace/AD) | CHƯA LÀM | Hiện dùng tài khoản nội bộ |

## 4. Xuất hồ sơ

| Chức năng | Trạng thái | Ghi chú |
|---|---|---|
| Cổng kiểm trước xuất (G1–G7), chặn khi chưa đạt | CHẠY THẬT | Ca 15 đạt |
| DOCX | CHẠY THẬT, mẫu trung tính | **Thiếu template DOCX của ACUD**; bản nháp có watermark |
| XLSX phụ lục, manifest JSON hash, sổ giải trình | CHẠY THẬT | |
| PDF | CHẠY THẬT khi image có LibreOffice | Build với `INSTALL_LIBREOFFICE=1`; không có thì bỏ qua PDF và ghi rõ trong manifest |
| Ký, nộp cơ quan, công nhận bản vẽ pháp định | KHÔNG LÀM | Theo spec |

## 5. Hạn chế đã biết

| Hạng mục | Trạng thái | Ghi chú |
|---|---|---|
| OCR cho PDF scan/ảnh | CHƯA LÀM | PDF scan được đánh dấu `needs_ocr`; chưa tích hợp engine OCR. Số liệu nhập tay được gắn cờ và bắt buộc kiểm tay |
| CAD/DWG, GPKG | Thủ công | Lưu tệp, đánh dấu `manual`, giao chuyên gia; không giả lập bản vẽ đạt chuẩn |
| Profile Chương trình phát triển đô thị cấp tỉnh | CHẠY THẬT, kiểm ít hơn | Test end-to-end chủ yếu trên profile Đồ án quy hoạch |
| Căn cứ pháp lý trong baseline | Cần chuyên gia xác minh | Là danh mục khởi đầu, không hardcode là luật hiện hành |
| Dữ liệu thử | Giả lập | Mọi số liệu trong test/ảnh chụp là giả lập, không phải dữ liệu thí điểm ACUD |

## 6. Hạ tầng và vận hành

| Chức năng | Trạng thái | Ghi chú |
|---|---|---|
| Docker Compose (db, redis, migrate, api, worker, beat, sandbox, web, caddy), DB/Redis không mở cổng ra ngoài | CHẠY THẬT trong môi trường thử | |
| install / preflight / healthcheck / backup / restore / upgrade / rollback | CHẠY THẬT trong môi trường thử | Khôi phục mất 20 giây với dữ liệu thử (ca 14) |
| Triển khai lên máy chủ ACUD | THIẾU ĐIỀU KIỆN | Chưa có máy chủ, chưa có quyền truy cập, chưa có URL |
| TLS | CHẠY THẬT với chứng chỉ nội bộ Caddy | Chứng chỉ doanh nghiệp/DNS nội bộ cần IT ACUD |
| Sao lưu off-site, mã hóa GPG | SẴN SÀNG | Cần IT chọn nơi lưu và khóa GPG |
| Khảo sát CBrain | KHÔNG THỰC HIỆN | Không có quyền truy cập; hệ thống không kết nối CBrain |
