# Runbook IT — ACUD Brain v1.1

Dành cho bộ phận IT của ACUD. Mọi lệnh chạy trong thư mục mã nguồn trên máy chủ, với người dùng có quyền Docker.

> Nguyên tắc: không chạy trên máy chủ đang chạy dịch vụ khác nếu chưa kiểm tra cổng và dung lượng; không mở cổng database/Redis; không commit `.env` hay thư mục `secrets/`, `backups/`.

## 1. Yêu cầu máy chủ

| Hạng mục | Tối thiểu thử nghiệm | Đề xuất pilot (chưa khảo sát) |
|---|---|---|
| Hệ điều hành | Linux x86_64 (Ubuntu 22.04/24.04, Debian 12, RHEL 9) | như bên trái |
| CPU / RAM | 4 vCPU / 8 GB | 8 vCPU / 32 GB |
| Ổ đĩa | 50 GB SSD | 1 TB SSD (tùy dung lượng CAD/GIS) |
| Phần mềm | Docker Engine 24+ với Compose v2, `python3`, `openssl`, `curl` | thêm `gpg` nếu mã hóa sao lưu |
| Mạng ra | Tới API nhà cung cấp AI, GitHub, Google API (theo allowlist) | |

Windows/macOS: chạy trong máy ảo Linux.

## 2. Cài đặt lần đầu

```bash
git clone <repo mã nguồn> /opt/acud-brain && cd /opt/acud-brain
git checkout <tag phiên bản, ví dụ v1.0.0>
deploy/scripts/preflight.sh                 # chỉ đọc: Docker, cổng, dung lượng, .env
ACUD_ADMIN_EMAIL=it@acud.vn deploy/scripts/install.sh
```

`install.sh` làm lần lượt: tạo `.env` từ `.env.example` (sinh mật khẩu ngẫu nhiên cho DB/Redis), tạo `backups/` và `secrets/` quyền 700, build image, chạy migration + seed, tạo tài khoản quản trị hệ thống đầu tiên (hỏi mật khẩu ≥ 12 ký tự, không lưu lại), khởi động, chạy healthcheck.

Sau đó mở `.env` (quyền 600) và đặt:

| Biến | Ý nghĩa |
|---|---|
| `ACUD_DOMAIN` | Tên truy cập, ví dụ `brain.acud.local`. Trỏ DNS nội bộ hoặc tệp hosts của máy người dùng về IP máy chủ |
| `ACUD_BIND_IP` | `127.0.0.1` (chỉ máy chủ) hoặc IP LAN của máy chủ để người dùng truy cập |
| `ACUD_HTTPS_PORT`, `ACUD_HTTP_PORT` | Mặc định 443/80 |

Áp dụng thay đổi: `docker compose up -d` rồi `deploy/scripts/healthcheck.sh`.

### Máy chủ không có Internet khi cài

Trên máy có mạng: `deploy/scripts/build-images.sh 1.0.0` rồi
`docker save acud-brain-app:1.0.0 acud-brain-web:1.0.0 acud-brain-db:1.0.0 redis:7-alpine caddy:2-alpine | gzip > acud-images-1.0.0.tar.gz`.
Trên máy chủ: `docker load < acud-images-1.0.0.tar.gz` rồi `ACUD_SKIP_BUILD=1 deploy/scripts/install.sh`.

### Chạy thử trên máy Mac (chỉ để xem, không phải máy chủ)

Đã thử trên Mac mini chip Apple, Docker Desktop 4.101. Từ v1.1 chỉ cần:

```bash
git clone -b feat/acud-brain-v1 https://github.com/MiwizMaster/ACUD-Brain.git ACUD-Brain
cd ACUD-Brain
deploy/scripts/install.sh
```

Trên macOS `install.sh` tự chạy chế độ máy cá nhân: đặt `ACUD_DOMAIN=localhost`, chọn cổng trống (443 → 8443 → 9443; 80 → 8080 → 9080), không tắt phần mềm đang giữ cổng, và hỏi có tạo dữ liệu minh hoạ không (hoặc đặt `ACUD_DEMO=1`).

- **Không** đặt `DOCKER_DEFAULT_PLATFORM`. Database (PostGIS chưa có bản cho chip Apple) đã được ghim chạy giả lập `linux/amd64`; Redis, API, web chạy bản gốc. Script tự bỏ biến này nếu có.
- Cảnh báo "requested image's platform" của database là bình thường; database và api có thể mất 1–3 phút mới healthy.

Cập nhật bản đang chạy lên phiên bản mới:

```bash
cd ACUD-Brain
git pull
deploy/scripts/build-images.sh
docker compose up -d                                  # tự chạy migration mới
docker compose exec api acud-api demo-seed --yes      # tuỳ chọn, chỉ chạy một lần
```

### Xuất PDF

Image mặc định không có LibreOffice (nhỏ hơn). Muốn xuất PDF: `INSTALL_LIBREOFFICE=1 deploy/scripts/build-images.sh <phiên bản>`.

## 3. TLS và tường lửa

- Caddy tự cấp chứng chỉ nội bộ (`tls internal`). Người dùng sẽ thấy cảnh báo cho đến khi máy trạm tin CA gốc của Caddy: lấy bằng `docker compose cp caddy:/data/caddy/pki/authorities/local/root.crt ./acud-root.crt` rồi cài qua GPO/MDM.
- Có chứng chỉ doanh nghiệp: đặt tệp vào `secrets/`, sửa `deploy/caddy/Caddyfile` thành `tls /run/acud-secrets/cert.pem /run/acud-secrets/key.pem` (mount thêm vào service caddy).
- Tường lửa: chỉ mở 443 (và 80 để chuyển hướng) cho dải LAN. Không mở 5432, 6379.

## 4. Kết nối dịch vụ ngoài

Mọi khóa nằm trong `.env` hoặc `secrets/` trên máy chủ, **không** nhập qua giao diện, **không** gửi qua chat/email.

### 4.1 API AI

```
ACUD_OPENAI_API_KEY=...        ACUD_OPENAI_MODEL=<model ID ACUD chọn>
ACUD_ANTHROPIC_API_KEY=...     ACUD_ANTHROPIC_MODEL=<model ID>
ACUD_GEMINI_API_KEY=...        ACUD_GEMINI_MODEL=<model ID>
ACUD_PERPLEXITY_API_KEY=...    ACUD_PERPLEXITY_MODEL=<model ID>
ACUD_PRICE_JSON={"openai":{"in":<USD/1M token>,"out":<...>}, ...}
```

Rồi: `docker compose up -d api worker beat` và kiểm từng nhà cung cấp (tốn vài token):

```bash
docker compose exec api acud-api provider-smoke
```

Thiếu key hoặc model → provider báo `PROVIDER_NOT_CONFIGURED`; hệ thống không tự chuyển sang mô phỏng. Ánh xạ giai đoạn → nhà cung cấp chỉnh trong **Quản trị → AI & ánh xạ**.

### 4.2 GitHub (kho làm việc)

1. Tạo repo **private** riêng cho kho làm việc (không dùng repo mã nguồn public).
2. Tạo cặp khóa: `ssh-keygen -t ed25519 -N '' -f secrets/git_deploy_key`; thêm `secrets/git_deploy_key.pub` làm deploy key **có quyền ghi** của repo đó; `chmod 400 secrets/git_deploy_key` và đổi chủ sở hữu sang UID 10001 (`sudo chown 10001 secrets/git_deploy_key`).
3. `.env`:
   ```
   ACUD_GIT_REMOTE_URL=git@github.com:<tổ chức>/<repo-lam-viec>.git
   ACUD_GIT_SSH_KEY_FILE=/run/acud-secrets/git_deploy_key
   ```
4. `docker compose up -d worker beat`. Worker chỉ đẩy nhánh `ACUD_GIT_BRANCH`, không force push; xung đột hiện trên giao diện để người đối chiếu.

### 4.3 Google Drive (kho hồ sơ)

1. Tạo service account trong Google Cloud của ACUD, bật Drive API, tải khóa JSON vào `secrets/drive-sa.json` (quyền 400, chủ UID 10001).
2. Chia sẻ thư mục `input/` (quyền xem) và `output/` (quyền sửa) trên Drive doanh nghiệp cho email service account.
3. `.env`:
   ```
   ACUD_DRIVE_SERVICE_ACCOUNT_FILE=/run/acud-secrets/drive-sa.json
   ACUD_DRIVE_INPUT_FOLDER_ID=<id thư mục input>
   ACUD_DRIVE_OUTPUT_FOLDER_ID=<id thư mục output>
   ```
4. `docker compose up -d`. Trạng thái đồng bộ xem ở **Quản trị → Sức khoẻ** (Outbox Git/Drive) và cảnh báo trên **Tổng quan**.

## 5. Sao lưu

```bash
deploy/scripts/backup.sh [nhãn]
```

Tạo `backups/acud-backup-<thời gian>-<nhãn>/` gồm `db.dump` (pg_dump), `files.tar.gz` (tệp gốc, bản xuất, git mirror), `config.redacted.env` (đã lược secret), `manifest.json` (SHA-256 từng tệp, phiên bản, migration). Giữ `ACUD_BACKUP_KEEP` bản gần nhất.

- Hằng ngày: `crontab -e` → `0 2 * * * /opt/acud-brain/deploy/scripts/backup.sh >> /opt/acud-brain/backups/backup.log 2>&1`
- Mã hóa: import khóa công khai GPG của ACUD rồi đặt `ACUD_BACKUP_GPG_RECIPIENT=<id khóa>` trong `.env`.
- Off-site: đồng bộ thư mục `backups/` sang NAS/ổ ngoài/đám mây do IT chọn (rsync/rclone). Bản sao lưu không chứa API key nhưng chứa dữ liệu dự án: phải được bảo vệ như dữ liệu nội bộ.
- Mục tiêu pilot đề xuất: RPO 24 giờ, RTO 4 giờ (cần ACUD xác nhận).

## 6. Khôi phục

```bash
deploy/scripts/restore.sh backups/acud-backup-<...>
```

Script kiểm SHA-256 theo manifest (giải mã `.gpg` nếu có), hỏi xác nhận, **tự sao lưu trạng thái hiện tại trước** (nhãn `pre-restore`), dừng dịch vụ ghi, thay database và kho tệp, khởi động lại, chạy healthcheck. Thử khôi phục định kỳ trên máy thử, không trên máy chủ đang dùng. Ca nghiệm thu 14 đo được 20 giây với dữ liệu thử.

## 7. Nâng cấp và quay lui

```bash
git fetch --tags && git checkout v1.0.1
deploy/scripts/upgrade.sh 1.0.1
```

Trình tự: preflight → sao lưu `pre-upgrade-1.0.1` → ghi điểm quay lui `deploy/state/previous` → build image mới (giữ image cũ) → xuất bản xem trước SQL migration ra `deploy/state/migration-preview-1.0.1.sql` → hỏi xác nhận → áp dụng → healthcheck.

Lỗi sau nâng cấp:

```bash
git checkout v1.0.0
deploy/scripts/rollback.sh
```

Nếu schema DB không đổi: chuyển về image cũ. Nếu schema đã đổi: khôi phục bản sao lưu pre-upgrade (dữ liệu nhập sau khi nâng cấp sẽ mất, script hỏi trước).

## 8. Kiểm tra sức khỏe và vận hành hằng ngày

| Việc | Lệnh |
|---|---|
| Sức khỏe tổng hợp | `deploy/scripts/healthcheck.sh` |
| Trạng thái dịch vụ | `docker compose ps` |
| Log | `docker compose logs --tail 200 api worker` |
| Toàn vẹn audit | `docker compose exec api acud-api verify-audit` |
| Tạo người dùng | `docker compose exec -e ACUD_NEW_USER_PASSWORD='...' api acud-api create-user --email ... --name "..."` |
| Hàng đợi, lỗi provider, chi phí, đồng bộ | Giao diện **Quản trị** và **Công việc** |

Log Docker được giới hạn kích thước theo cấu hình daemon; đặt `"log-opts": {"max-size": "20m", "max-file": "5"}` trong `/etc/docker/daemon.json` nếu chưa có.

## 9. Xử lý sự cố

| Triệu chứng | Kiểm tra |
|---|---|
| Trang web không mở | `docker compose ps caddy web`; `ACUD_BIND_IP` đúng IP LAN; tường lửa; DNS/hosts |
| `readyz` báo chưa sẵn sàng | `docker compose logs migrate api`; database đã chạy chưa |
| Tác vụ AI đứng ở READY | `docker compose logs worker`; Redis chạy; provider đã cấu hình chưa |
| `PROVIDER_NOT_CONFIGURED` | Thiếu key hoặc model ID trong `.env`, hoặc chưa `up -d` lại |
| Đồng bộ Git `failed` | Deploy key, quyền ghi, `ACUD_GIT_REMOTE_URL`; image phải build với `INSTALL_SYSTEM_PACKAGES=1` (có git) |
| Đồng bộ Git `conflict` | Có commit khác trên nhánh worker; người phụ trách đối chiếu, không force push |
| Drive `skipped` | Chưa cấu hình service account/thư mục |
| Không xuất PDF | Image chưa có LibreOffice, xem mục 2 |
| Đĩa đầy | Xóa bản sao lưu cũ đã đưa off-site; `docker image prune` cho image phiên bản cũ đã không cần quay lui |
