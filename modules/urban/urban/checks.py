"""Kiểm máy nghiệp vụ (SPEC §9; baseline/SPEC §5, §8). Hàm thuần, không phụ thuộc DB.

Đầu vào chuẩn hoá:
  content: Markdown của revision
  metrics: [{code, definition, value, unit, period, boundary_id, boundary, evidence_code, kind,
             verification, ocr_flag}]
  evidence: {code: {verified, in_snapshot, effective_from (date|None), doc_type, source_title}}
  project: {boundary_id, boundary, legal_date (date)}
Đầu ra: danh sách issue theo hợp đồng ReviewIssueOut (dict).
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import date
from decimal import Decimal

from brain_core.numbers import ambiguous_separator, find_numbers, fmt_vn

from .profiles import RATIO_RULES

CITE = re.compile(r"\[(E-[A-Za-z0-9_-]+)\]")
LABELS = ("[CHỜ XÁC MINH]", "[GIẢ ĐỊNH]", "[DỰ BÁO]", "[MỤC TIÊU]", "[TÍNH TOÁN]", "[MOCK]")
BUZZ = ("đồng bộ", "hiện đại", "bền vững")


def _issue(code, severity, locator, rationale, *, fix="", test="", evidence=(), fix_replace=None, claim=None):
    return {"id": code, "severity": severity, "locator": locator[:200], "rationale": rationale,
            "suggested_fix": fix, "acceptance_test": test, "evidence_ids": list(evidence),
            "fix_replace": fix_replace or [], "claim_id": claim, "status": "OPEN", "source": "machine"}


def _content_lines(content: str):
    in_table_tiep_thu = False
    for i, raw in enumerate(content.splitlines(), start=1):
        line = raw.strip()
        if line.startswith("## Bảng tiếp thu"):
            in_table_tiep_thu = True
        elif line.startswith("## "):
            in_table_tiep_thu = False
        if not line or line.startswith("#") or line.startswith(">") or in_table_tiep_thu:
            continue
        yield i, line


def _strip_codes(line: str) -> str:
    line = re.sub(r"\[[^\]]*\]", " ", line)
    line = re.sub(r"\b[A-Z]{1,4}-[A-Z0-9-]+\b", " ", line)
    return line


def _numbers_no_years(line: str) -> list[tuple[str, Decimal]]:
    return [(s, v) for s, v in find_numbers(_strip_codes(line))
            if not (len(s) == 4 and s.isdigit() and 1900 <= int(s) <= 2100)]


def check_citations(content, metrics, evidence):
    out, n = [], 0
    by_ev = {m["evidence_code"]: m for m in metrics if m.get("evidence_code")}
    for ln, line in _content_lines(content):
        cites = CITE.findall(line)
        for c in cites:
            ev = evidence.get(c)
            if ev is None or not ev.get("in_snapshot"):
                n += 1
                out.append(_issue(f"M-CIT-{n:02d}", "BLOCKER", f"dòng {ln}: {line}",
                                  f"Dẫn chứng {c} không thuộc snapshot đang dùng.",
                                  fix="Chỉ dẫn evidence trong snapshot đã khoá.", test="Mọi [E-…] thuộc snapshot.", evidence=[c]))
            elif not ev.get("verified"):
                n += 1
                out.append(_issue(f"M-CIT-{n:02d}", "BLOCKER", f"dòng {ln}: {line}",
                                  f"Dẫn chứng {c} chưa được xác minh.", evidence=[c],
                                  fix="Xác minh evidence hoặc gắn [CHỜ XÁC MINH].", test="Evidence có verified_by."))
        nums = _numbers_no_years(line)
        if nums and not cites and not any(lbl in line for lbl in LABELS) and not line.startswith("|"):
            n += 1
            out.append(_issue(f"M-CIT-{n:02d}", "MAJOR", f"dòng {ln}: {line}",
                              "Số liệu không có evidence_id hoặc nhãn loại (giả định/dự báo/mục tiêu).",
                              fix="Gắn [E-…] hoặc nhãn [CHỜ XÁC MINH]/[GIẢ ĐỊNH]/[DỰ BÁO].",
                              test="Mọi dòng có số đều có dẫn chứng hoặc nhãn."))
        if len(cites) == 1 and cites[0] in by_ev and nums:
            m = by_ev[cites[0]]
            val = Decimal(str(m["value"]))
            if all(v != val for _, v in nums):
                n += 1
                out.append(_issue(f"M-VAL-{n:02d}", "BLOCKER", f"dòng {ln}: {line}",
                                  f"Số trong câu không khớp giá trị bằng chứng {cites[0]} ({fmt_vn(val)} {m['unit']}).",
                                  fix="Dùng đúng giá trị đã khoá trong snapshot.", test="Giá trị khớp evidence.",
                                  evidence=[cites[0]]))
    return out


def check_ratio_naming(content, metrics):
    out = []
    by_code = {m["code"]: m for m in metrics}
    for k, rule in enumerate(RATIO_RULES, start=1):
        num, den = by_code.get(rule["numerator"]), by_code.get(rule["denominator"])
        if not num or not den:
            continue
        for ln, line in _content_lines(content):
            for pat in rule["wrong_patterns"]:
                m = re.search(pat, line, re.I)
                if m:
                    out.append(_issue(
                        f"M-RAT-{k:02d}", "BLOCKER", f"dòng {ln}: {line}",
                        rule["explain"],
                        fix=f"Đổi tên chỉ tiêu thành “{rule['correct_label']}”; giữ câu hỏi về lượng phát sinh ở trạng thái chờ.",
                        test=f"Tái tính {rule['correct_code']} = {rule['numerator']}/{rule['denominator']}×100; "
                             "tên chỉ tiêu khớp tử số, mẫu số.",
                        evidence=[num.get("evidence_code"), den.get("evidence_code")],
                        fix_replace=[[m.group(0), rule["correct_label"]]], claim=rule["correct_code"]))
                    break
    return out


def check_boundary(content, metrics, project):
    out = []
    pb = project.get("boundary_id")
    cited = set(CITE.findall(content))
    for i, m in enumerate(metrics, start=1):
        if m.get("evidence_code") in cited and pb and m.get("boundary_id") and str(m["boundary_id"]) != str(pb):
            out.append(_issue(f"M-RANH-{i:02d}", "BLOCKER", m["code"],
                              f"Chỉ tiêu {m['code']} thuộc ranh “{m.get('boundary')}”, khác ranh dự án “{project.get('boundary')}”.",
                              fix="Dùng số liệu đúng phiên bản ranh của dự án hoặc quy đổi có giải trình.",
                              test="boundary_version của chỉ tiêu = ranh dự án.", evidence=[m["evidence_code"]]))
    return out


def check_legal_effect(content, evidence, project):
    out = []
    ld: date | None = project.get("legal_date")
    for i, c in enumerate(sorted(set(CITE.findall(content))), start=1):
        ev = evidence.get(c) or {}
        eff = ev.get("effective_from")
        if ld and eff and eff > ld:
            out.append(_issue(f"M-PL-{i:02d}", "BLOCKER", c,
                              f"Văn bản “{ev.get('source_title')}” có hiệu lực từ {eff.isoformat()}, sau ngày áp dụng pháp lý "
                              f"của hồ sơ ({ld.isoformat()}).",
                              fix="Áp dụng quy định đang có hiệu lực tại ngày áp dụng; nêu riêng quy định tương lai và chuyển tiếp.",
                              test="Mọi căn cứ có hiệu lực ≤ ngày áp dụng hoặc được ghi rõ là quy định tương lai.", evidence=[c]))
    return out


def check_ocr(content, metrics):
    out = []
    cited = set(CITE.findall(content))
    for i, m in enumerate(metrics, start=1):
        if m.get("evidence_code") not in cited:
            continue
        raw = str(m.get("raw_text") or "")
        if (m.get("ocr_flag") or ambiguous_separator(raw)) and m.get("verification") != "verified":
            out.append(_issue(f"M-OCR-{i:02d}", "BLOCKER", m["code"],
                              f"Chỉ tiêu {m['code']} đọc từ OCR/định dạng mơ hồ (“{raw or m['value']}”) chưa được kiểm tay.",
                              fix="Đối chiếu ô gốc trên bản scan và xác minh thủ công.",
                              test="Chỉ tiêu có verification=verified và người kiểm.", evidence=[m["evidence_code"]]))
    return out


TABLE_ROW = re.compile(r"^\|(.+)\|$")


def parse_capital_tables(content: str) -> list[dict]:
    rows, header = [], None
    for raw in content.splitlines():
        line = raw.strip()
        m = TABLE_ROW.match(line)
        if not m:
            header = None
            continue
        cells = [c.strip() for c in m.group(1).split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
            continue
        low = [c.lower() for c in cells]
        if header is None:
            if any("mã dự án" in c for c in low) and any("vốn" in c for c in low):
                header = low
            continue
        rec = dict(zip(header, cells))
        code = next((v for k, v in rec.items() if "mã dự án" in k), "")
        cap = next((v for k, v in rec.items() if "vốn" in k), "")
        rows.append({"project_code": code, "capital": cap, "line": line})
    return rows


def check_capital_duplicates(content: str, *, scope: str = "chương") -> list[dict]:
    rows = parse_capital_tables(content)
    seen = defaultdict(list)
    for r in rows:
        if r["project_code"]:
            seen[r["project_code"]].append(r)
    out = []
    for i, (code, rs) in enumerate(sorted(seen.items()), start=1):
        if len(rs) > 1:
            out.append(_issue(f"M-VON-{i:02d}", "BLOCKER", code,
                              f"Dự án {code} xuất hiện {len(rs)} lần trong danh mục vốn ({scope}) — nguy cơ tính vốn hai lần.",
                              fix="Gộp theo mã dự án; mỗi mã chỉ tính vốn một lần, ghi rõ phân kỳ.",
                              test="Mỗi mã dự án xuất hiện đúng một lần trong tổng vốn."))
    return out


def check_buzzwords(content):
    out = []
    for ln, line in _content_lines(content):
        low = line.lower()
        for w in BUZZ:
            if w in low and not _numbers_no_years(line):
                out.append(_issue(f"M-VP-{ln:03d}", "MINOR", f"dòng {ln}: {line}",
                                  f"Từ “{w}” chưa nói rõ thay đổi nào, cho ai, đo ra sao.",
                                  fix="Thay bằng mô tả cụ thể có chỉ tiêu đo.", test="Câu có chỉ tiêu đo được."))
                break
    return out


def run_section_checks(content, metrics, evidence, project) -> list[dict]:
    issues = []
    issues += check_ratio_naming(content, metrics)
    issues += check_citations(content, metrics, evidence)
    issues += check_boundary(content, metrics, project)
    issues += check_legal_effect(content, evidence, project)
    issues += check_ocr(content, metrics)
    issues += check_capital_duplicates(content)
    issues += check_buzzwords(content)
    return issues


def run_cross_chapter_checks(sections: dict[str, str], metrics) -> list[dict]:
    """Kiểm liên chương trên bản ghép: trùng vốn toàn hồ sơ, cùng evidence khác giá trị."""
    combined = "\n\n".join(sections.values())
    issues = check_capital_duplicates(combined, scope="toàn hồ sơ")
    by_ev = {m["evidence_code"]: m for m in metrics if m.get("evidence_code")}
    for code, text in sections.items():
        for ln, line in _content_lines(text):
            cites = CITE.findall(line)
            nums = _numbers_no_years(line)
            if len(cites) == 1 and cites[0] in by_ev and nums:
                val = Decimal(str(by_ev[cites[0]]["value"]))
                if all(v != val for _, v in nums):
                    issues.append(_issue(f"X-VAL-{code}-{ln}", "BLOCKER", f"{code} dòng {ln}",
                                         f"Chương {code} dùng giá trị khác bằng chứng {cites[0]}.",
                                         evidence=[cites[0]]))
    return issues
