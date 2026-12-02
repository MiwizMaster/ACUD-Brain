#!/usr/bin/env bash
# Kiểm tra sức khoẻ sau cài/cập nhật/khôi phục. Trả mã lỗi ≠ 0 nếu chưa sẵn sàng.
. "$(dirname "$0")/lib.sh"
load_env
dc ps --format 'table {{.Service}}\t{{.State}}\t{{.Health}}'
host="${ACUD_DOMAIN:-localhost}"; ip="${ACUD_BIND_IP:-127.0.0.1}"; port="${ACUD_HTTPS_PORT:-443}"
[ "$ip" = "0.0.0.0" ] && ip=127.0.0.1
url="https://${host}:${port}/api/v1/readyz"
for i in $(seq 1 30); do
  out=$(curl -sk -m 5 --resolve "${host}:${port}:${ip}" "$url" || true)
  if echo "$out" | grep -q '"ready"'; then
    log "API sẵn sàng: $out"
    web=$(curl -sk -m 5 -o /dev/null -w '%{http_code}' --resolve "${host}:${port}:${ip}" "https://${host}:${port}/login" || true)
    [ "$web" = "200" ] && log "Giao diện web: HTTP 200" || { warn "Giao diện web trả HTTP $web"; exit 1; }
    dc exec -T api acud-api verify-audit
    exit 0
  fi
  sleep 3
done
die "API chưa sẵn sàng sau 90 giây ($url). Xem: docker compose logs api migrate"
