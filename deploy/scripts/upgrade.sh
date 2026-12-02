#!/usr/bin/env bash
# Cập nhật lên phiên bản mới từ mã nguồn hiện tại (đã git pull/checkout tag):
#   deploy/scripts/upgrade.sh <phiên-bản-mới>
# Trình tự: preflight → sao lưu → build image mới (giữ image cũ) → xem trước SQL migration → áp dụng → kiểm tra.
# Lỗi ở bất kỳ bước nào: chạy deploy/scripts/rollback.sh
. "$(dirname "$0")/lib.sh"
load_env
new="${1:?Cần phiên bản mới, ví dụ 1.0.1}"
old="${ACUD_VERSION:-1.1.0}"
[ "$new" != "$old" ] || die "Phiên bản mới trùng phiên bản đang chạy ($old)"

"$ROOT/deploy/scripts/preflight.sh" || warn "Preflight còn mục chưa đạt"
log "Sao lưu trước cập nhật"
bk="$("$ROOT/deploy/scripts/backup.sh" "pre-upgrade-$new" | tail -n 1)"
printf '%s\n%s\n%s\n' "$old" "$bk" "$(alembic_rev)" > "$STATE_DIR/previous"
log "Đã ghi điểm quay lui: phiên bản $old, sao lưu $bk"

[ "${ACUD_SKIP_BUILD:-0}" = "1" ] || "$ROOT/deploy/scripts/build-images.sh" "$new"

log "Xem trước SQL migration (không áp dụng)"
cur="$(alembic_rev)"
ACUD_VERSION="$new" dc run --rm --no-deps migrate alembic -c /app/alembic.ini upgrade "${cur:-base}:head" --sql \
  > "$STATE_DIR/migration-preview-$new.sql" 2>/dev/null || warn "Không tạo được bản xem trước SQL"
log "Bản xem trước: deploy/state/migration-preview-$new.sql ($(grep -c . "$STATE_DIR/migration-preview-$new.sql" 2>/dev/null || echo 0) dòng)"
confirm "Áp dụng phiên bản $new?"

set_env ACUD_VERSION "$new"
load_env
dc up -d
if ! "$ROOT/deploy/scripts/healthcheck.sh"; then
  warn "Kiểm tra sau cập nhật THẤT BẠI. Chạy deploy/scripts/rollback.sh để quay về $old."
  exit 1
fi
log "Đã cập nhật $old → $new"
