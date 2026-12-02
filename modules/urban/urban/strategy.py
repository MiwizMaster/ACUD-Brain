"""Strategy Engine (SPEC §9; baseline/templates/PHUONG_AN.md). Tiêu chuẩn nội bộ đề xuất,
không thay thẩm định pháp định."""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

CRITERIA = [
    ("dung_van_de", "Đúng vấn đề tại địa bàn", 20),
    ("phu_hop_khong_gian", "Phù hợp quy hoạch và không gian", 20),
    ("hieu_qua_danh_doi", "Hiệu quả và đánh đổi", 20),
    ("nguon_luc", "Khả thi về nguồn lực", 20),
    ("to_chuc", "Tổ chức thực hiện", 10),
    ("do_ket_qua", "Kiểm tra kết quả", 10),
]
WEIGHTS = {c: w for c, _, w in CRITERIA}
THRESHOLD = 80
LEVELS = {0: "thiếu bằng chứng", 1: "mới mô tả", 2: "có chứng cứ còn thiếu phạm vi/đối sánh",
          3: "đủ căn cứ địa phương và đối sánh", 4: "đã tái kiểm kèm độ nhạy/phản chứng"}
BLOCKER_TYPES = ("sai_ranh", "sai_can_cu", "so_lieu_khong_truy_duoc", "lech_thuyet_minh_ban_ve")


def weighted(levels: dict[str, int]) -> Decimal:
    total = Decimal(0)
    for c, w in WEIGHTS.items():
        lv = int(levels.get(c, 0))
        if not 0 <= lv <= 4:
            raise ValueError("Mức chấm phải trong 0–4")
        total += Decimal(w) * lv / 4
    return total


def evaluate(scores: list[dict], blockers: list[str]) -> dict:
    """scores: [{scorer, criterion, level, rationale}] cho MỘT phương án."""
    by_scorer: dict = defaultdict(dict)
    for s in scores:
        by_scorer[str(s["scorer"])][s["criterion"]] = int(s["level"])
    totals = {sc: float(weighted(lv)) for sc, lv in by_scorer.items() if len(lv) == len(WEIGHTS)}
    deviations = []
    scorers = list(by_scorer)
    for c in WEIGHTS:
        vals = [by_scorer[s].get(c) for s in scorers if c in by_scorer[s]]
        if len(vals) >= 2 and max(vals) - min(vals) >= 2:
            need = [s for s in scores if s["criterion"] == c and not (s.get("rationale") or "").strip()]
            deviations.append({"criterion": c, "levels": vals, "needs_justification": bool(need)})
    complete = len(totals) >= 2
    avg = round(sum(totals.values()) / len(totals), 2) if totals else None
    blocked = bool(blockers)
    passed = complete and not blocked and avg is not None and avg >= THRESHOLD \
        and not any(d["needs_justification"] for d in deviations)
    return {"totals": totals, "average": avg, "independent_scorers": len(totals), "complete": complete,
            "deviations": deviations, "blockers": blockers, "blocked": blocked, "threshold": THRESHOLD,
            "passes": passed}
