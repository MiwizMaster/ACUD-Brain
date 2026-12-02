# ACUD Brain v1.1

Hệ thống AI doanh nghiệp độc lập của ACUD, chạy trên máy chủ nội bộ (LAN).

- **Brain Core = S-Group AI Platform** (`packages/brain_core`): thư viện và hợp đồng kỹ thuật dùng chung (provider adapter, task envelope, DAG, policy, sandbox tính toán, retrieval, hash). Không phải máy chủ dữ liệu chung.
- **ACUD Urban Intelligence** (`modules/urban`): phân hệ nghiệp vụ đầu tiên — đồ án quy hoạch, chương trình phát triển đô thị cấp tỉnh, hạ tầng kỹ thuật.
- **AI qua API chính thức**: ChatGPT (OpenAI), Claude (Anthropic), Gemini (Google), Perplexity. Chưa có key thì tác vụ báo `PROVIDER_NOT_CONFIGURED`, không tự chuyển sang mô phỏng.
- **Lưu trữ**: Database nội bộ (PostgreSQL + PostGIS + pgvector) là nguồn chính thức về quyền, trạng thái, số liệu, snapshot, quyết định; kho tệp gốc bất biến theo SHA-256; GitHub là kho làm việc/phiên bản; Google Drive là kho hồ sơ.
- **Độc lập với CBrain**: không đọc, không ghi, không sao chép dữ liệu cá nhân, khóa hay lịch sử của CBrain.

> ⚠️ Repo này đang để **public** trên GitHub. Không bao giờ commit `.env`, API key, tệp service account, bản sao lưu hay dữ liệu dự án thật.

## Trạng thái

Bản v1.1 chạy được end-to-end trên Docker Compose với AI **mô phỏng** (chưa có API key). Muốn xem nhanh với số liệu minh hoạ: `docker compose exec api acud-api demo-seed --yes` (dự án `DEMO-…`, có nhãn rõ ràng, không phải hồ sơ thật). Xem:

| Tài liệu | Nội dung |
|---|---|
| [docs/FEATURE_STATUS.md](docs/FEATURE_STATUS.md) | Chức năng nào chạy thật, nào dùng mock, nào thiếu điều kiện |
| [docs/TEST_REPORT.md](docs/TEST_REPORT.md) | Kết quả 17 ca nghiệm thu (16 đạt, ca 17 chờ API key) |
| [docs/AS_IS.md](docs/AS_IS.md) | Hiện trạng hạ tầng/quyền/dữ liệu khi xây dựng |
| [docs/IMPLEMENTATION_PLAN.md](docs/IMPLEMENTATION_PLAN.md) | Kế hoạch P0–P3 và trạng thái từng hạng mục |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | Kiến trúc và các quyết định kỹ thuật |
| [docs/RUNBOOK_IT.md](docs/RUNBOOK_IT.md) | Cài đặt, sao lưu, khôi phục, nâng cấp, quay lui cho IT |
| [docs/USER_GUIDE.md](docs/USER_GUIDE.md) | Hướng dẫn sử dụng theo vai trò |
| [docs/SPEC.md](docs/SPEC.md), [docs/baseline/](docs/baseline/) | Đặc tả gốc (giữ nguyên) |

## Cấu trúc

```
apps/api        FastAPI: REST /api/v1, auth/RBAC, dịch vụ nghiệp vụ, CLI acud-api
apps/worker     Celery worker + beat; dịch vụ sandbox tính toán (không mạng)
apps/web        Next.js 15 (TypeScript), giao diện tiếng Việt
packages/brain_core   S-Group AI Platform (thư viện dùng chung)
modules/urban   Urban Intelligence: profile hồ sơ, vai trò chuyên gia, kiểm máy, chấm phương án
migrations      Alembic (PostgreSQL 16 + PostGIS + pgvector)
deploy          Dockerfile, Caddy, script install/backup/restore/upgrade/rollback
tests           pytest: core, end-to-end, 17 ca nghiệm thu; tests/ops cho ca khôi phục
```

## Cài nhanh (máy chủ Linux có Docker)

```bash
deploy/scripts/preflight.sh      # kiểm tra máy chủ, chỉ đọc
deploy/scripts/install.sh        # sinh .env, build image, migrate, tạo admin, khởi động
deploy/scripts/healthcheck.sh
```

Mặc định chỉ lắng nghe `127.0.0.1`. Đặt `ACUD_BIND_IP` là IP LAN để mở cho người dùng nội bộ. Chi tiết trong [RUNBOOK_IT](docs/RUNBOOK_IT.md).

## Phát triển

```bash
docker build -t acud-brain-db:dev deploy/db     # PostgreSQL 16 + PostGIS + pgvector
docker run -d --name acud-pg -e POSTGRES_PASSWORD=devpass -p 127.0.0.1:55432:5432 acud-brain-db:dev
python -m venv .venv && . .venv/bin/activate
pip install -e packages/brain_core -e modules/urban -e "apps/api[live,test]" -e apps/worker
pytest tests/                    # tự tạo database thử acud_test_<ngẫu nhiên>
cd apps/web && npm ci && npm run build
```
