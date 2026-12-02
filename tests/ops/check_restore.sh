#!/usr/bin/env bash
# Ca nghiệm thu 14 — Sao lưu và khôi phục trên cụm Docker Compose đang chạy (KHÔNG chạy trên máy chủ thật đang dùng:
# script cố ý làm hỏng dữ liệu rồi khôi phục). Ghi kết quả JSON ra tệp $1 (mặc định /tmp/acud-case14.json).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; cd "$ROOT"
OUT="${1:-/tmp/acud-case14.json}"
[ "${ACUD_ALLOW_DESTRUCTIVE_TEST:-0}" = "1" ] || { echo "Đặt ACUD_ALLOW_DESTRUCTIVE_TEST=1 (chỉ trên môi trường thử)"; exit 2; }
dc() { docker compose "$@"; }
. ./.env
q() { dc exec -T db psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tAc "$1" | tr -d '[:space:]'; }

INTEGRITY='
import hashlib, json
from acud_api.db import SessionLocal
from acud_api.models import SourceVersion, ExportFile
from acud_api import storage
from acud_api.audit import verify_chain
db = SessionLocal()
bad, n = [], 0
for r in list(db.query(SourceVersion)) + list(db.query(ExportFile)):
    n += 1
    try:
        if hashlib.sha256(storage.get_bytes(r.storage_key)).hexdigest() != r.sha256: bad.append(str(r.id))
    except Exception as e: bad.append(f"{r.id}:{type(e).__name__}")
print(json.dumps({"files_checked": n, "files_bad": bad, "audit": verify_chain(db)}))
'
snap() { echo "{\"users\":$(q 'select count(*) from users'),\"projects\":$(q 'select count(*) from projects'),\"revisions\":$(q 'select count(*) from section_revisions'),\"audit\":$(q 'select count(*) from audit'),\"integrity\":$(dc exec -T api python -c "$INTEGRITY")}"; }

before="$(snap)"; echo "Trước: $before"
bk="$(ACUD_YES=1 deploy/scripts/backup.sh case14 | tail -n 1)"; echo "Sao lưu: $bk"

# Làm hỏng: thêm người dùng sau sao lưu + xoá một tệp gốc trong kho
dc exec -T -e ACUD_NEW_USER_PASSWORD='MatKhau-SauSaoLuu-2026' api acud-api create-user --email sau-sao-luu@acud.local --name "Sau sao lưu" >/dev/null
lost="$(dc exec -T api python -c '
from acud_api.db import SessionLocal; from acud_api.models import SourceVersion; from acud_api import storage; import os
db=SessionLocal(); sv=db.query(SourceVersion).first(); p=storage.path_for(sv.storage_key); os.chmod(p, 0o600); os.remove(p); print(sv.id)')"
broken="$(snap)"; echo "Sau khi làm hỏng: $broken"

start=$(date +%s)
ACUD_YES=1 deploy/scripts/restore.sh "$bk" > /tmp/acud-case14-restore.log 2>&1
secs=$(( $(date +%s) - start ))
after="$(snap)"; echo "Sau khôi phục ($secs giây): $after"

python3 - "$before" "$broken" "$after" "$bk" "$secs" "$lost" "$OUT" <<'PY'
import json, sys
b, k, a = (json.loads(x) for x in sys.argv[1:4])
same = all(b[x] == a[x] for x in ("users", "projects", "revisions"))
ok = same and not a["integrity"]["files_bad"] and a["integrity"]["audit"]["ok"] and k["integrity"]["files_bad"] and k["users"] == b["users"] + 1
res = {"no": 14, "title": "Khôi phục từ bản sao lưu",
       "input": "Cụm Docker Compose có 1 dự án đã chạy AI/duyệt/xuất; backup.sh; sau đó thêm người dùng và xoá 1 tệp gốc khỏi kho; restore.sh",
       "expected": "Sau khôi phục: số người dùng/dự án/revision như lúc sao lưu, mọi tệp khớp SHA-256, chuỗi audit toàn vẹn, hệ thống sẵn sàng",
       "actual": f"Trước {b['users']} người dùng/{b['projects']} dự án/{b['revisions']} revision; sau khi làm hỏng {k['users']} người dùng, "
                 f"tệp hỏng {len(k['integrity']['files_bad'])}; sau khôi phục ({sys.argv[5]} giây) {a['users']}/{a['projects']}/{a['revisions']}, "
                 f"{a['integrity']['files_checked']} tệp kiểm, hỏng {len(a['integrity']['files_bad'])}, audit {a['integrity']['audit']}",
       "result": "PASS" if ok else "FAIL", "log": f"backup={sys.argv[4]}; tệp bị xoá thử: source_version {sys.argv[6]}; log /tmp/acud-case14-restore.log"}
open(sys.argv[7], "w").write(json.dumps(res, ensure_ascii=False, indent=2))
print(res["result"], res["actual"])
sys.exit(0 if ok else 1)
PY
