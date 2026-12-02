# Nhật ký thay đổi

## [1.1.0] — 2026-12-02 (góp ý vòng 1, chưa nghiệm thu)

### Thêm
- Giao diện mới tông đỏ trắng theo nhận diện ACUD, khẩu hiệu "In-house AI operating system"; trang đầu là bảng điều hành (KPI, dây chuyền hồ sơ, biểu đồ tác vụ 14 ngày, trạng thái 4 AI, hoạt động gần đây). API `GET /dashboard/overview`.
- Dữ liệu minh hoạ: lệnh `acud-api demo-seed` tạo 4 tài khoản `demo.*@acud.local` và 3 dự án `DEMO-…` có nhãn **DỮ LIỆU MINH HOẠ** ở mọi màn hình (cột `projects.is_demo`). Không chạy trên production nếu không có `--yes`.
- Kho tri thức: trang mô tả 5 lớp lưu trữ (tệp gốc, database, tri thức chuyên gia, GitHub, Google Drive), cấu trúc tri thức, thống kê theo loại/dự án. API `GET /knowledge/overview` (chỉ hiện tiêu đề tài liệu của dự án mình là thành viên).
- Chuyên gia AI: thêm San nền – Thoát nước mưa, Chất thải rắn, Thông tin liên lạc, Công trình ngầm, Hạ tầng xã hội, Nghĩa trang (23 vai trò, chia 6 nhóm); trang mới dạng thẻ theo nhóm, tìm kiếm, hồ sơ vai trò.
- Học từ chuyên gia thực tế: chuyên gia ACUD ghi văn phong, cách tư duy, bài học, checklist, ví dụ mẫu, thuật ngữ (gõ tay hoặc tải văn bản mẫu); quản trị duyệt; chỉ mục đã duyệt được đưa vào hướng dẫn của AI (bọc chống prompt injection, gắn cờ câu lệnh lạ). Bảng `expert_knowledge`, API `/experts/*`, migration `0002`.
- `GET /directory/users` cho chủ nhiệm chọn thành viên.

### Sửa
- "Chưa tạo được dự án": quản trị hệ thống không có quyền tạo dự án nhưng nút bị ẩn không giải thích → trang Dự án giải thích và cho tạo tài khoản Quản trị công ty ngay tại chỗ; wizard mặc định thêm người tạo làm chủ nhiệm.
- Cài trên Mac: chỉ database chạy giả lập amd64 (ghim trong Dockerfile/compose), các dịch vụ khác chạy gốc; `install.sh` tự đặt `ACUD_DOMAIN=localhost`, chọn cổng trống (8443/8080…) và hỏi tạo dữ liệu minh hoạ; script tương thích bash/macOS.
- Đổi tên vai trò "Thoát nước" thành "Thoát nước thải"; hồ sơ HT-02 giao cho Hạ tầng xã hội.

## [1.0.0] — 2026-12-02 (chưa nghiệm thu, chưa triển khai lên máy chủ ACUD)

### Thêm
- Brain Core (S-Group AI Platform): provider adapter OpenAI/Anthropic/Gemini/Perplexity + provider mô phỏng có nhãn, task envelope, DAG, policy gửi dữ liệu, sandbox tính toán, retrieval, hash.
- ACUD Urban Intelligence: hồ sơ mẫu Đồ án quy hoạch và Chương trình phát triển đô thị cấp tỉnh, 12 vai trò chuyên môn, kiểm máy nghiệp vụ, chấm phương án.
- API FastAPI `/api/v1`: auth/RBAC, dự án, đề cương, nguồn, bằng chứng, tìm kiếm, chỉ tiêu, snapshot, GIS, Studio, phản biện, phương án, phát hành, sự kiện SSE, quản trị, CLI `acud-api`.
- Database PostgreSQL 16 + PostGIS + pgvector, migration `0001`, audit chuỗi hash.
- Worker Celery + beat, dịch vụ sandbox không mạng; outbox Git/Drive.
- Giao diện Next.js tiếng Việt: Tổng quan, Dự án (wizard, 10 tab), Studio 3 vùng, Kho tri thức, Chuyên gia AI, Phản biện, Định hướng, Công việc, Quản trị, Thông báo.
- Xuất DOCX (mẫu trung tính), XLSX, PDF (khi có LibreOffice), manifest, sổ giải trình; cổng kiểm trước phát hành.
- Docker Compose, Caddy TLS nội bộ, script preflight/install/healthcheck/backup/restore/upgrade/rollback; deploy key SSH cho Git.
- Kiểm thử: 28 test tự động, 16/17 ca nghiệm thu đạt (ca 17 chờ API key), tài liệu trong `docs/`.
