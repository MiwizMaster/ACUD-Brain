# Kiến trúc ACUD Brain v1.0

## Quyết định cốt lõi (đã thống nhất, không thay đổi)

1. **Brain Core = S-Group AI Platform** → `packages/brain_core`: thư viện và hợp đồng dùng chung, không giữ dữ liệu.
2. **ACUD Brain** là ứng dụng doanh nghiệp độc lập chạy trên máy chủ nội bộ ACUD.
3. **ACUD Urban Intelligence** là module đầu tiên → `modules/urban`.
4. **ChatGPT, Claude, Gemini, Perplexity** dùng qua API chính thức.
5. **GitHub** = kho làm việc/phiên bản; **Google Drive** = kho hồ sơ; **Local DB** = tri thức có cấu trúc và trạng thái chính thức.

## Sơ đồ triển khai

```
Trình duyệt (LAN)
      │ HTTPS
   Caddy ── /api/* ──► api (FastAPI) ──► PostgreSQL 16 + PostGIS + pgvector
      │                    │   │                (nguồn chính thức)
      └── còn lại ──► web  │   └──► kho tệp /var/lib/acud/data (SHA-256, bất biến)
       (Next.js)           │
                     Redis ◄──► worker (Celery) + beat ──► sandbox (không mạng)
                                    │
                                    └──► API OpenAI / Anthropic / Gemini / Perplexity
                                    └──► Git remote (nhánh riêng) / Google Drive
```

- Mạng `backend` là `internal`: db, redis, sandbox không ra Internet, không mở cổng.
- Chỉ Caddy mở cổng, mặc định trên `127.0.0.1`; IT đặt `ACUD_BIND_IP` là IP LAN.
- PostgreSQL là trạng thái bền vững; Redis chỉ là hàng đợi (mất Redis không mất trạng thái).

## Các khối chính

| Khối | Vị trí | Vai trò |
|---|---|---|
| Provider adapter | `brain_core/providers` | Giao diện chung `generate`, `research`, `capabilities`, `usage`; timeout, retry có backoff, circuit breaker; registry đọc model ID từ cấu hình |
| Task envelope | `brain_core/contracts.py` | Hợp đồng vào/ra tác vụ theo SPEC §7, có `idempotency_key`; không tin `project_id` do model sinh |
| DAG | `brain_core/dag.py` | Thứ tự viết theo phụ thuộc, phát hiện chu trình |
| Policy | `brain_core/policy.py` | Quy định dữ liệu nào được gửi tới provider nào |
| Sandbox | `brain_core/sandbox.py`, `apps/worker` | Kiểm AST allowlist + chạy trong container không mạng, read-only, giới hạn tài nguyên |
| Workflow | `acud_api/services/workflow.py` | Lease/heartbeat, `SKIP LOCKED`, reaper, giữ chỗ ngân sách, nhận kết quả trễ, vòng phản biện ≤2 |
| Kiểm máy nghiệp vụ | `modules/urban/urban/checks.py` | Ranh, hiệu lực pháp lý, OCR, trùng vốn, chỉ tiêu, trích dẫn |
| Outbox | `acud_api/services/connectors.py` | Đồng bộ Git/Drive idempotent, trạng thái thật (`pending/failed/skipped/conflict/done`) |
| Audit | `acud_api/audit.py` | Chuỗi hash, kiểm được bằng `acud-api verify-audit` |

## Quyết định kỹ thuật trong quá trình xây dựng

| # | Quyết định | Lý do |
|---|---|---|
| D1 | Repo mã nguồn `MiwizMaster/ACUD-Brain` để public theo lựa chọn của chủ repo; spec đề xuất private | Không đặt secret, dữ liệu dự án, bản sao lưu vào repo này. Kho làm việc của dự án phải là repo private khác (`ACUD_GIT_REMOTE_URL`) |
| D2 | Provider mô phỏng chỉ dùng khi chủ động chọn (test/demo), mọi nội dung có nhãn `[MOCK]` | Không để người dùng nhầm nội dung giả là thật. Thiếu key → `PROVIDER_NOT_CONFIGURED` |
| D3 | Model ID không hardcode, đặt trong `.env` | SPEC §6: model chưa kiểm chứng không được hardcode |
| D4 | Chi phí là ước tính theo `ACUD_PRICE_JSON`, phân biệt rõ với chi phí thực | Chưa có hóa đơn/API usage thật |
| D5 | Embedding băm cục bộ cho semantic search | Không gửi văn bản nội bộ ra ngoài khi chưa có policy; có thể thay bằng mô hình embedding qua giao diện `Embedder` |
| D6 | Sandbox hai lớp; môi trường `staging/production` bắt buộc chế độ `service` | Phát hiện mã sinh ra có thể đọc tệp khi chỉ dùng rlimit |
| D7 | Caddy TLS nội bộ; `/api/*` → api, còn lại → web | Không phụ thuộc DNS công khai; dễ thay chứng chỉ doanh nghiệp |
| D8 | Next.js `output: standalone`; rewrite chỉ dùng khi chạy dev | Rewrite của Next được đóng băng lúc build |
| D9 | Sao lưu gồm DB dump + kho tệp + manifest SHA-256 + cấu hình đã lược secret; khôi phục tự sao lưu an toàn trước | SPEC §11: RPO 24h/RTO 4h (mục tiêu cần xác nhận) |
| D10 | PDF qua LibreOffice là tùy chọn khi build image | Giảm kích thước image; manifest ghi rõ có hay không có PDF |
| D11 | Image DB tự build từ PostGIS + pgvector chính thức (copy extension) | Không cần apt khi build |

## Dữ liệu

UUID, thời gian UTC, `project_id` bắt buộc cho dữ liệu nghiệp vụ, FK composite `(project_id, id)` để chặn liên kết chéo. Bảng theo SPEC §8 (users, memberships, projects, outline_nodes, requirements, sources, source_versions, evidence, chunks, metrics, boundaries, gis_layers, snapshots, tasks, job_attempts, artifacts, section_revisions, review_issues, alternatives, scores, decisions, releases, events, outbox, connector_state, budgets, usage, audit…). Migration: `migrations/versions/0001_khoi_tao_schema_v1.py`.

## API

REST `/api/v1`; tài liệu OpenAPI tại `/api/v1/docs` và `/api/v1/openapi.json`. Thay đổi dùng POST/PATCH/PUT với CSRF header và `base_revision`/`If-Match`; 403 sai quyền, 409 dữ liệu cũ, 422 sai schema. Tiến độ qua SSE.
