#!/usr/bin/env bash
# Kiểm tra máy chủ trước khi cài/cập nhật. CHỈ ĐỌC — không thay đổi gì trên máy.
. "$(dirname "$0")/lib.sh"

ok=0; bad=0
pass() { printf '  [ĐẠT] %s\n' "$*"; ok=$((ok+1)); }
fail() { printf '  [CHƯA ĐẠT] %s\n' "$*"; bad=$((bad+1)); }
note() { printf '  [LƯU Ý] %s\n' "$*"; }

echo "== Kiểm tra máy chủ ACUD Brain =="
echo "Máy: $(hostname)  ·  Hệ điều hành: $( (. /etc/os-release 2>/dev/null && echo "$PRETTY_NAME") || uname -sr)"

command -v docker >/dev/null && pass "Docker: $(docker --version)" || fail "Chưa cài Docker Engine"
docker compose version >/dev/null 2>&1 && pass "Docker Compose: $(docker compose version --short)" || fail "Chưa có Docker Compose v2 (docker compose)"
docker info >/dev/null 2>&1 && pass "Docker daemon đang chạy" || fail "Docker daemon không chạy hoặc user không có quyền (thêm vào nhóm docker)"

cpus=$(nproc 2>/dev/null || echo 0)
[ "$cpus" -ge 4 ] && pass "CPU: $cpus lõi" || fail "CPU: $cpus lõi (khuyến nghị ≥ 4)"
mem=$(awk '/MemTotal/ {printf "%d", $2/1024/1024}' /proc/meminfo 2>/dev/null || echo 0)
[ "$mem" -ge 8 ] && pass "RAM: ${mem} GB" || fail "RAM: ${mem} GB (khuyến nghị ≥ 8 GB, tốt nhất 16 GB)"
disk=$(df -Pk "$ROOT" | awk 'NR==2 {printf "%d", $4/1024/1024}')
[ "$disk" -ge 50 ] && pass "Ổ đĩa trống tại $ROOT: ${disk} GB" || fail "Ổ đĩa trống: ${disk} GB (khuyến nghị ≥ 50 GB + dung lượng tài liệu)"

for p in "${ACUD_HTTPS_PORT:-443}" "${ACUD_HTTP_PORT:-80}"; do
  if (command -v ss >/dev/null && ss -ltn | awk '{print $4}' | grep -qE "[:.]$p$") || \
     (command -v netstat >/dev/null && netstat -ltn 2>/dev/null | awk '{print $4}' | grep -qE "[:.]$p$"); then
    note "Cổng $p đang được dùng (bỏ qua nếu đó là ACUD Brain đang chạy)"
  else
    pass "Cổng $p trống"
  fi
done

if command -v timedatectl >/dev/null; then
  timedatectl show -p NTPSynchronized --value 2>/dev/null | grep -q yes && pass "Đồng hồ đã đồng bộ NTP" || note "Đồng hồ chưa đồng bộ NTP (ảnh hưởng nhật ký/hết hạn phiên)"
fi

if [ -f "$ROOT/.env" ]; then
  perm=$(stat -c %a "$ROOT/.env")
  [ "$perm" = "600" ] && pass ".env có quyền 600" || fail ".env có quyền $perm (đặt chmod 600)"
  grep -q "DOI_NGAY" "$ROOT/.env" && fail ".env còn giá trị DOI_NGAY (chưa đặt mật khẩu)" || pass ".env đã đặt mật khẩu"
  load_env
  [ "${ACUD_BIND_IP:-127.0.0.1}" = "0.0.0.0" ] && note "ACUD_BIND_IP=0.0.0.0: HTTPS mở trên mọi card mạng — đảm bảo tường lửa chỉ cho mạng nội bộ"
  for p in OPENAI ANTHROPIC GEMINI PERPLEXITY; do
    k="ACUD_${p}_API_KEY"; m="ACUD_${p}_MODEL"
    if [ -n "${!k:-}" ] && [ -n "${!m:-}" ]; then pass "API $p: có key và model ID"; else note "API $p: chưa đủ key/model ID — công đoạn dùng $p sẽ báo PROVIDER_NOT_CONFIGURED"; fi
  done
else
  note "Chưa có .env (install.sh sẽ tạo)"
fi

if command -v curl >/dev/null; then
  for h in api.openai.com api.anthropic.com generativelanguage.googleapis.com api.perplexity.ai www.googleapis.com github.com; do
    code=$(curl -s -o /dev/null -m 8 -w '%{http_code}' "https://$h/" || true)
    [ "$code" != "000" ] && pass "Kết nối ra $h (HTTP $code)" || note "Không kết nối được $h (kiểm tra proxy/tường lửa nếu cần dùng)"
  done
fi

echo "== Kết quả: $ok đạt, $bad chưa đạt =="
[ "$bad" -eq 0 ]
