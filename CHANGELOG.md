# Nhật ký thay đổi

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
