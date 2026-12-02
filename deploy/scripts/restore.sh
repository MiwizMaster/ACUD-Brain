#!/usr/bin/env bash
# Khôi phục từ một bản sao lưu. Tự sao lưu trạng thái hiện tại trước (trừ khi ACUD_NO_SAFETY_BACKUP=1).
#   deploy/scripts/restore.sh <thư-mục-acud-backup-...>
# Không hỏi lại: ACUD_YES=1
. "$(dirname "$0")/lib.sh"
load_env
src="${1:?Cần đường dẫn thư mục sao lưu}"
[ -f "$src/manifest.json" ] || die "Không thấy manifest.json trong $src"

for f in db.dump files.tar.gz; do
  if [ ! -f "$src/$f" ] && [ -f "$src/$f.gpg" ]; then
    log "Giải mã $f.gpg"
    gpg --batch --yes -o "$src/$f" -d "$src/$f.gpg"
  fi
  want=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['files'][sys.argv[2]])" "$src/manifest.json" "$f")
  got=$(sha256 "$src/$f")
  [ "$want" = "$got" ] || die "Sai SHA-256 cho $f (bản sao lưu hỏng hoặc bị sửa)"
done
log "Kiểm tra toàn vẹn bản sao lưu: ĐẠT"
python3 -c "import json,sys; m=json.load(open(sys.argv[1])); print('  phiên bản', m['version'], '· migration', m['alembic_revision'], '· lúc', m['created_at'])" "$src/manifest.json"

confirm "Khôi phục sẽ THAY database và kho tệp hiện tại bằng bản sao lưu trên."

if [ "${ACUD_NO_SAFETY_BACKUP:-0}" != "1" ]; then
  log "Sao lưu an toàn trạng thái hiện tại trước khi khôi phục"
  "$ROOT/deploy/scripts/backup.sh" pre-restore >/dev/null
fi

log "Dừng các dịch vụ ghi dữ liệu"
dc stop caddy web worker beat api >/dev/null

log "Khôi phục database"
dc exec -T db psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d postgres \
  -c "DROP DATABASE IF EXISTS \"$POSTGRES_DB\" WITH (FORCE)" -c "CREATE DATABASE \"$POSTGRES_DB\"" >/dev/null
dc exec -T db pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --no-owner --exit-on-error < "$src/db.dump"

log "Khôi phục kho tệp"
dc run --rm --no-deps -T --entrypoint sh api -c \
  'set -e; for d in data exports git-mirror; do mkdir -p /var/lib/acud/$d; find /var/lib/acud/$d -mindepth 1 -delete; done; tar -xzf - -C /var/lib/acud' \
  < "$src/files.tar.gz"

log "Khởi động lại"
dc up -d >/dev/null
"$ROOT/deploy/scripts/healthcheck.sh"
log "Khôi phục xong từ $(basename "$src")"
