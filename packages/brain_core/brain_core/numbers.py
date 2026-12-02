"""Định dạng và đọc số theo quy ước Việt Nam (dấu chấm phân nghìn, dấu phẩy thập phân)."""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

NUM_RE = re.compile(r"(?<![\w.,])(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)(?![\w])")


def fmt_vn(value: Decimal | float | int | str) -> str:
    d = Decimal(str(value))
    if d == d.to_integral_value():
        s = f"{int(d):,}".replace(",", ".")
        return s
    q = d.normalize()
    int_part, _, frac = format(q, "f").partition(".")
    return f"{int(int_part):,}".replace(",", ".") + "," + frac


def parse_vn(text: str) -> Decimal | None:
    t = text.strip()
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", t) or re.fullmatch(r"\d+(,\d+)?", t):
        try:
            return Decimal(t.replace(".", "").replace(",", "."))
        except InvalidOperation:
            return None
    return None


def ambiguous_separator(text: str) -> bool:
    """'6,000' hoặc '6.000' có thể là 6 hoặc 6000 tuỳ quy ước — rủi ro OCR/nhập liệu."""
    return bool(re.fullmatch(r"\d{1,3}[.,]\d{3}", text.strip()))


def find_numbers(text: str) -> list[tuple[str, Decimal]]:
    out = []
    for m in NUM_RE.finditer(text):
        v = parse_vn(m.group(1))
        if v is not None:
            out.append((m.group(1), v))
    return out
