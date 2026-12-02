#!/usr/bin/env bash
# Cài mới ACUD Brain trên một máy chủ. Chạy lại an toàn: không ghi đè .env đã có, không xoá dữ liệu.
#   deploy/scripts/install.sh                 # hỏi email/mật khẩu quản trị đầu tiên
#   ACUD_SKIP_BUILD=1 deploy/scripts/install.sh   # dùng image đã build/nhập sẵn
#   ACUD_LOCAL=1 deploy/scripts/install.sh        # chạy thử trên máy cá nhân (tự bật khi là macOS):
#       địa chỉ https://localhost, tự chọn cổng trống (8443/8080 nếu 443/80 đã bận), hỏi tạo dữ liệu minh hoạ
#   ACUD_DEMO=1 deploy/scripts/install.sh         # tạo luôn dữ liệu minh hoạ (DEMO), không hỏi
. "$(dirname "$0")/lib.sh"
LOCAL="${ACUD_LOCAL:-}"
[ -z "$LOCAL" ] && [ "$(uname -s)" = "Darwin" ] && LOCAL=1
if [ -n "${DOCKER_DEFAULT_PLATFORM:-}" ]; then
  warn "Bỏ biến DOCKER_DEFAULT_PLATFORM=$DOCKER_DEFAULT_PLATFORM (không cần nữa; database tự chạy amd64, dịch vụ khác chạy bản gốc của máy)"
  unset DOCKER_DEFAULT_PLATFORM
fi

free_port() {  # free_port 443 8443 9443 — in cổng đầu tiên còn trống
  for p in "$@"; do port_busy "$p" || { echo "$p"; return; }; done
  echo "$1"
}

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
  if [ "$LOCAL" = "1" ]; then
    hp=$(free_port 443 8443 9443); ap=$(free_port 80 8080 9080)
    set_env ACUD_DOMAIN localhost
    set_env ACUD_HTTPS_PORT "$hp"
    set_env ACUD_HTTP_PORT "$ap"
    log "Chế độ chạy thử trên máy cá nhân: https://localhost (cổng $hp)"
  else
    warn "Hãy mở .env để đặt ACUD_DOMAIN, ACUD_BIND_IP (IP LAN) và API key/model khi có."
  fi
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

demo="${ACUD_DEMO:-}"
if [ -z "$demo" ] && [ "$LOCAL" = "1" ] && [ -t 0 ]; then
  read -r -p "Tạo dữ liệu MINH HOẠ (3 dự án DEMO, 4 tài khoản mẫu) để xem trước? [c/K] " ans
  case "$ans" in c|C|y|Y|co|có) demo=1;; esac
fi
if [ "$demo" = "1" ]; then
  dc exec -T api acud-api demo-seed --yes || warn "Không tạo được dữ liệu minh hoạ (có thể đã có)."
fi

url="https://${ACUD_DOMAIN}"; [ "${ACUD_HTTPS_PORT:-443}" = "443" ] || url="${url}:${ACUD_HTTPS_PORT}"
log "Hoàn tất. Truy cập ${url}"
[ "$LOCAL" = "1" ] || log "Trỏ DNS/hosts của máy người dùng: ${ACUD_DOMAIN} → ${ACUD_BIND_IP}."
log "Đặt lịch sao lưu hằng ngày: crontab -e  →  0 2 * * * $ROOT/deploy/scripts/backup.sh >> $ROOT/backups/backup.log 2>&1"
