"""Đọc tệp có locator (SPEC §6). PDF scan => needs_ocr (OCR riêng, có confidence);
CAD/DWG/định dạng không đọc được => manual. Không biến cached Excel value thành phép tính đã kiểm."""
from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass, field


@dataclass
class ParseResult:
    status: str  # parsed | needs_ocr | manual | failed
    paragraphs: list = field(default_factory=list)   # [(locator, text)]
    rows: list = field(default_factory=list)          # [(locator, {col: val})]
    features: list = field(default_factory=list)      # GeoJSON features
    notes: list = field(default_factory=list)


def _text_paragraphs(text: str) -> list:
    out, buf, start = [], [], 1
    lines = text.splitlines()
    for i, line in enumerate(lines + [""], start=1):
        if line.strip():
            if not buf:
                start = i
            buf.append(line)
        elif buf:
            out.append(({"line": start, "paragraph": len(out) + 1}, "\n".join(buf)))
            buf = []
    return out


def parse(ext: str, data: bytes) -> ParseResult:
    try:
        if ext in (".txt", ".md"):
            return ParseResult("parsed", paragraphs=_text_paragraphs(data.decode("utf-8", errors="replace")))
        if ext == ".csv":
            text = data.decode("utf-8-sig", errors="replace")
            reader = csv.DictReader(io.StringIO(text))
            rows, paras = [], []
            for i, r in enumerate(reader, start=2):  # dòng 1 là tiêu đề
                loc = {"line": i}
                rows.append((loc, dict(r)))
                paras.append((loc, "; ".join(f"{k}={v}" for k, v in r.items())))
            return ParseResult("parsed", paragraphs=paras, rows=rows)
        if ext == ".docx":
            import docx
            d = docx.Document(io.BytesIO(data))
            paras = [({"paragraph": i}, p.text) for i, p in enumerate(d.paragraphs, start=1) if p.text.strip()]
            for t_i, t in enumerate(d.tables, start=1):
                for r_i, row in enumerate(t.rows, start=1):
                    cells = [c.text.strip() for c in row.cells]
                    paras.append(({"table": t_i, "row": r_i}, " | ".join(cells)))
            return ParseResult("parsed", paragraphs=paras)
        if ext == ".xlsx":
            import openpyxl
            wb_f = openpyxl.load_workbook(io.BytesIO(data), data_only=False, read_only=True)
            wb_v = openpyxl.load_workbook(io.BytesIO(data), data_only=True, read_only=True)
            paras, notes = [], []
            for ws in wb_f.worksheets:
                wv = wb_v[ws.title]
                for row_f, row_v in zip(ws.iter_rows(), wv.iter_rows()):
                    for cf, cv in zip(row_f, row_v):
                        if cf.value is None:
                            continue
                        if isinstance(cf.value, str) and cf.value.startswith("="):
                            txt = f"{cf.value} (giá trị cache: {cv.value} — CHƯA KIỂM, không coi là phép tính đã kiểm)"
                            notes.append(f"{ws.title}!{cf.coordinate} có công thức")
                        else:
                            txt = str(cf.value)
                        paras.append(({"sheet": ws.title, "cell": cf.coordinate}, txt))
            return ParseResult("parsed", paragraphs=paras, notes=notes)
        if ext == ".pdf":
            from pypdf import PdfReader
            r = PdfReader(io.BytesIO(data))
            paras, empty = [], 0
            for i, page in enumerate(r.pages, start=1):
                t = (page.extract_text() or "").strip()
                if not t:
                    empty += 1
                    continue
                for loc, para in _text_paragraphs(t):
                    paras.append(({"page": i, "paragraph": loc["paragraph"]}, para))
            if not paras or empty > len(r.pages) / 2:
                return ParseResult("needs_ocr", paragraphs=paras,
                                   notes=["PDF scan/thiếu lớp chữ: cần OCR riêng, đánh dấu confidence, kiểm tay ô trọng yếu"])
            return ParseResult("parsed", paragraphs=paras)
        if ext in (".geojson", ".json"):
            obj = json.loads(data.decode("utf-8"))
            feats = obj.get("features", []) if obj.get("type") == "FeatureCollection" else (
                [obj] if obj.get("type") == "Feature" else [])
            paras = [({"feature": i}, json.dumps(f.get("properties", {}), ensure_ascii=False))
                     for i, f in enumerate(feats, start=1)]
            return ParseResult("parsed", paragraphs=paras, features=feats)
        return ParseResult("manual", notes=["Định dạng cần chuyên gia xử lý thủ công (CAD/GPKG/ảnh)"])
    except Exception as exc:  # tệp hỏng: không làm sập luồng upload
        return ParseResult("failed", notes=[f"Lỗi đọc tệp: {type(exc).__name__}"])
