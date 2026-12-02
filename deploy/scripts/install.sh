#!/usr/bin/env bash
# Cài mới ACUD Brain trên một máy chủ. Chạy lại an toàn: không ghi đè .env đã có, không xoá dữ liệu.
#   deploy/scripts/install.sh                 # hỏi email/mật khẩu quản trị đầu tiên
#   ACUD_SKIP_BUILD=1 deploy/scripts/install.sh   # dùng image đã build/nhập sẵn
. "$(dirname "$0")/lib.sh"

if [ ! -f "$ROOT/.env" ]; then
  log "Tạo .env từ .env.example với mật khẩu ngẫu nhiên"
  umask 077
  cp "$ROOT/.env.example" "$ROOT/.env"
  chmod 600 "$ROOT/.env"
  pg=$(openssl rand -hex 24); rd=$(openssl rand -hex 24)
  set_env POSTGRES_PASSWORD "$pg"
  set_env REDIS_PASSWORD "$rd"
  set_env ACUD_DATABASE_URL "postgresql+psycopg://acud:${pg}@db:5432/acud"
  set_env ACUD_REDIS_URL "redis://:${rd}@redis:6379/0"
  warn "Hãy mở .env để đặt ACUD_DOMAIN, ACUD_BIND_IP (IP LAN) và API key/model khi có."
fi
load_env
mkdir -p "$BACKUP_DIR" "$ROOT/${ACUD_SECRETS_DIR:-secrets}"
chmod 700 "$BACKUP_DIR" "$ROOT/${ACUD_SECRETS_DIR:-secrets}"

"$ROOT/deploy/scripts/preflight.sh" || warn "Preflight còn mục chưa đạt — xem ở trên trước khi dùng thật."

[ "${ACUD_SKIP_BUILD:-0}" = "1" ] || "$ROOT/deploy/scripts/build-images.sh"

log "Khởi động database, redis và chạy migration"
dc up -d db redis
dc run --rm migrate

if [ "$(dc exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT count(*) FROM users WHERE system_role='system_admin'" | tr -d '[:space:]')" = "0" ]; then
  email="${ACUD_ADMIN_EMAIL:-}"
  [ -n "$email" ] || read -r -p "Email quản trị hệ thống đầu tiên: " email
  if [ -z "${ACUD_BOOTSTRAP_PASSWORD:-}" ]; then
    read -r -s -p "Mật khẩu (≥ 12 ký tự): " ACUD_BOOTSTRAP_PASSWORD; echo
  fi
  dc run --rm -e ACUD_BOOTSTRAP_PASSWORD="$ACUD_BOOTSTRAP_PASSWORD" api acud-api bootstrap-admin --email "$email" --name "Quản trị hệ thống"
  unset ACUD_BOOTSTRAP_PASSWORD
fi

log "Khởi động toàn bộ dịch vụ"
dc up -d
"$ROOT/deploy/scripts/healthcheck.sh"
log "Hoàn tất. Truy cập https://${ACUD_DOMAIN} (trỏ DNS/hosts về ${ACUD_BIND_IP})."
log "Đặt lịch sao lưu hằng ngày: crontab -e  →  0 2 * * * $ROOT/deploy/scripts/backup.sh >> $ROOT/backups/backup.log 2>&1"
