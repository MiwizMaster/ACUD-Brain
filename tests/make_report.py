"""Sinh docs/TEST_REPORT.md từ kết quả pytest (ACUD_ACCEPTANCE_JSON) và ca 14 (tests/ops/check_restore.sh)."""
import json
import sys
from datetime import date
from pathlib import Path

acc = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
c14 = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8")) if len(sys.argv) > 2 and Path(sys.argv[2]).exists() else None
if c14:
    acc.append(c14)
acc.sort(key=lambda c: c["no"])
icon = {"PASS": "ĐẠT", "FAIL": "KHÔNG ĐẠT", "SKIP": "CHƯA CHẠY (thiếu điều kiện)"}
lines = [f"# Báo cáo kiểm thử nghiệm thu — ACUD Brain v1.0", "",
         f"Ngày chạy: {date.today().isoformat()} · Môi trường: container phát triển (PostgreSQL 16 + PostGIS 3.6 + pgvector), "
         "provider AI **mô phỏng (mock)** vì chưa có API key. Mọi dữ liệu là **giả lập**, không dùng dữ liệu thí điểm ACUD.", "",
         "Cách chạy lại: `pytest tests/` (cần PostgreSQL có PostGIS + pgvector, xem `docs/RUNBOOK_IT.md`), ca 14: "
         "`ACUD_ALLOW_DESTRUCTIVE_TEST=1 tests/ops/check_restore.sh` trên cụm thử.", "",
         "| # | Ca nghiệm thu | Kết quả |", "|---|---|---|"]
for c in acc:
    lines.append(f"| {c['no']} | {c['title']} | {icon.get(c['result'], c['result'])} |")
n_pass = sum(c["result"] == "PASS" for c in acc)
lines += ["", f"**Tổng: {n_pass}/{len(acc)} đạt.** Ca chưa chạy được ghi rõ điều kiện còn thiếu.", ""]
for c in acc:
    lines += [f"## Ca {c['no']}. {c['title']}", "", f"- **Đầu vào:** {c['input']}", f"- **Kỳ vọng:** {c['expected']}",
              f"- **Thực tế:** {c.get('actual') or '-'}", f"- **Kết quả:** {icon.get(c['result'], c['result'])}"]
    if c.get("log", "").strip():
        lines.append(f"- **Log/ghi chú:** `{c['log'].strip()[:600]}`")
    lines.append("")
Path(sys.argv[3] if len(sys.argv) > 3 else "docs/TEST_REPORT.md").write_text("\n".join(lines), encoding="utf-8")
print(f"{n_pass}/{len(acc)}")
