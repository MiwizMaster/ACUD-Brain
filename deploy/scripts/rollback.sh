#!/usr/bin/env bash
# Quay lui về phiên bản trước lần upgrade gần nhất.
# Nếu migration DB đã đổi, khôi phục bản sao lưu pre-upgrade (dữ liệu nhập SAU khi cập nhật sẽ mất — script hỏi xác nhận).
. "$(dirname "$0")/lib.sh"
load_env
[ -f "$STATE_DIR/previous" ] || die "Không có điểm quay lui (deploy/state/previous). Chỉ upgrade.sh mới tạo điểm này."
{ read -r old; read -r bk; read -r oldrev; } < "$STATE_DIR/previous"
cur="$(alembic_rev || true)"
log "Quay về phiên bản $old (hiện tại ${ACUD_VERSION}); migration trước: ${oldrev:-?}, hiện tại: ${cur:-?}"
docker image inspect "acud-brain-app:$old" >/dev/null 2>&1 || die "Không còn image acud-brain-app:$old — build lại bằng build-images.sh $old từ tag tương ứng"

set_env ACUD_VERSION "$old"
load_env
if [ -n "$oldrev" ] && [ "$cur" != "$oldrev" ]; then
  warn "Schema DB đã thay đổi khi cập nhật → cần khôi phục bản sao lưu $bk"
  "$ROOT/deploy/scripts/restore.sh" "$bk"
else
  dc up -d
  "$ROOT/deploy/scripts/healthcheck.sh"
fi
log "Đã quay lui về $old"
