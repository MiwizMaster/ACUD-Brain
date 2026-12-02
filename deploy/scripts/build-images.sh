#!/usr/bin/env bash
# Build 3 image (db, app, web) gắn nhãn ACUD_VERSION. Tuỳ chọn: INSTALL_LIBREOFFICE=1 để xuất PDF.
. "$(dirname "$0")/lib.sh"
load_env
V="${1:-${ACUD_VERSION:-1.1.0}}"
log "Build image phiên bản $V"
if [ -n "${DOCKER_DEFAULT_PLATFORM:-}" ]; then
  warn "Bỏ DOCKER_DEFAULT_PLATFORM=$DOCKER_DEFAULT_PLATFORM cho lần build này (database tự ghim linux/amd64; các dịch vụ khác build theo máy)"
  unset DOCKER_DEFAULT_PLATFORM
fi
docker build --platform linux/amd64 -t "acud-brain-db:$V" deploy/db
docker build -f deploy/app/Dockerfile -t "acud-brain-app:$V" \
  --build-arg ACUD_VERSION="$V" --build-arg INSTALL_LIBREOFFICE="${INSTALL_LIBREOFFICE:-0}" \
  --build-arg INSTALL_SYSTEM_PACKAGES="${INSTALL_SYSTEM_PACKAGES:-1}" .
docker build -f deploy/web/Dockerfile -t "acud-brain-web:$V" .
log "Xong: acud-brain-{db,app,web}:$V"
