#!/usr/bin/env bash
# Sao lưu: database (pg_dump), kho tệp (gốc, xuất bản, git mirror), manifest SHA-256, cấu hình đã lược bí mật.
#   deploy/scripts/backup.sh [nhãn]
# Mã hoá: đặt ACUD_BACKUP_GPG_RECIPIENT=<khoá công khai GPG đã import> để mã hoá các tệp sao lưu.
. "$(dirname "$0")/lib.sh"
load_env
label="${1:-daily}"
ts="$(date +%Y%m%d-%H%M%S)"
dest="$BACKUP_DIR/acud-backup-$ts-$label"
umask 077
mkdir -p "$dest"
log "Sao lưu vào $dest"

dc exec -T db pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc --no-owner > "$dest/db.dump"
[ -s "$dest/db.dump" ] || die "pg_dump rỗng"
# Kho tệp là content-addressed (ghi tạm rồi đổi tên), sao lưu SAU database nên mọi tệp DB tham chiếu đều có mặt.
dc exec -T api tar -C /var/lib/acud -czf - data exports git-mirror > "$dest/files.tar.gz"
[ -s "$dest/files.tar.gz" ] || die "Sao lưu tệp rỗng"

# Cấu hình KHÔNG chứa bí mật (mật khẩu, key, URL có mật khẩu)
grep -vE '^[A-Z0-9_]*(PASSWORD|KEY|SECRET|TOKEN|DATABASE_URL|REDIS_URL)=' "$ROOT/.env" > "$dest/config.redacted.env" || true

rev="$(alembic_rev || true)"
commit="$(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || echo unknown)"
cat > "$dest/manifest.json" <<JSON
{
  "app": "acud-brain",
  "version": "${ACUD_VERSION:-unknown}",
  "git_commit": "$commit",
  "alembic_revision": "$rev",
  "created_at": "$(date -u +%Y-%m-%dT%H:%M:%SZ)",
  "label": "$label",
  "files": {
    "db.dump": "$(sha256 "$dest/db.dump")",
    "files.tar.gz": "$(sha256 "$dest/files.tar.gz")",
    "config.redacted.env": "$(sha256 "$dest/config.redacted.env")"
  }
}
JSON

if [ -n "${ACUD_BACKUP_GPG_RECIPIENT:-}" ]; then
  for f in db.dump files.tar.gz; do
    gpg --batch --yes -r "$ACUD_BACKUP_GPG_RECIPIENT" -o "$dest/$f.gpg" -e "$dest/$f"
    shred -u "$dest/$f" 2>/dev/null || rm -f -- "$dest/$f"
  done
  log "Đã mã hoá bằng GPG cho $ACUD_BACKUP_GPG_RECIPIENT"
fi

# Giữ lại ACUD_BACKUP_KEEP bản gần nhất (chỉ xoá thư mục acud-backup-* trong BACKUP_DIR)
keep="${ACUD_BACKUP_KEEP:-14}"
total=$(find "$BACKUP_DIR" -maxdepth 1 -type d -name 'acud-backup-*' | wc -l | tr -d ' ')
if [ "$total" -gt "$keep" ]; then
  find "$BACKUP_DIR" -maxdepth 1 -type d -name 'acud-backup-*' | sort | head -n "$((total - keep))" | while IFS= read -r d; do
    case "$d" in "$BACKUP_DIR"/acud-backup-*) rm -r -- "$d"; log "Xoá bản cũ $(basename "$d")";; esac
  done
fi
log "Xong: $(du -sh "$dest" | cut -f1). Nên sao chép thư mục này ra ổ/máy khác (quy tắc 3-2-1)."
echo "$dest"
