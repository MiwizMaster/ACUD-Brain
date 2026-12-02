# Thư viện chung cho các script vận hành ACUD Brain. Dùng: . "$(dirname "$0")/lib.sh"
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

log()  { printf '\033[1;32m[acud]\033[0m %s\n' "$*"; }
warn() { printf '\033[1;33m[cảnh báo]\033[0m %s\n' "$*" >&2; }
die()  { printf '\033[1;31m[lỗi]\033[0m %s\n' "$*" >&2; exit 1; }

load_env() {
  [ -f "$ROOT/.env" ] || die "Chưa có .env. Chạy deploy/scripts/install.sh hoặc sao chép .env.example."
  set -a
  # shellcheck disable=SC1091
  . "$ROOT/.env"
  set +a
  BACKUP_DIR="${ACUD_BACKUP_DIR:-./backups}"
  case "$BACKUP_DIR" in /*) ;; *) BACKUP_DIR="$ROOT/${BACKUP_DIR#./}" ;; esac
  STATE_DIR="$ROOT/deploy/state"
  mkdir -p "$STATE_DIR"
}

dc() { docker compose --project-directory "$ROOT" -f "$ROOT/docker-compose.yml" "$@"; }

set_env() {  # set_env KEY VALUE  — sửa/ghi một dòng trong .env (không in giá trị ra màn hình)
  local key="$1" val="$2" tmp
  tmp="$(mktemp "$ROOT/.env.XXXX")"
  if grep -qE "^${key}=" "$ROOT/.env"; then
    awk -v k="$key" -v v="$val" 'BEGIN{FS=OFS="="} $1==k {print k "=" v; next} {print}' "$ROOT/.env" > "$tmp"
  else
    cat "$ROOT/.env" > "$tmp"; printf '%s=%s\n' "$key" "$val" >> "$tmp"
  fi
  chmod 600 "$tmp"; mv "$tmp" "$ROOT/.env"
}

alembic_rev() { dc exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "SELECT version_num FROM alembic_version" 2>/dev/null | tr -d '[:space:]'; }

sha256() { if command -v sha256sum >/dev/null; then sha256sum "$1"; else shasum -a 256 "$1"; fi | awk '{print $1}'; }

port_busy() {  # port_busy 443 — có tiến trình đang nghe trên cổng TCP này của máy hay không
  (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null
}

confirm() {  # confirm "câu hỏi" — bỏ qua khi ACUD_YES=1
  [ "${ACUD_YES:-0}" = "1" ] && return 0
  read -r -p "$1 [gõ 'dong y' để tiếp tục]: " ans
  [ "$ans" = "dong y" ] || die "Đã huỷ."
}
