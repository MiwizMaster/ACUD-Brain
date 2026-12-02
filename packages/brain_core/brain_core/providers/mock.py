"""Mock provider chạy offline (SPEC §2, §6). Kết quả XÁC ĐỊNH theo đầu vào, luôn gắn nhãn [MOCK].

Mô phỏng hành vi từng vai trò để kiểm thử end-to-end toàn bộ workflow mà không cần API key.
Lưu ý có chủ đích: người viết mock dùng "nhãn ngây thơ" cho các tỷ lệ (ratio_hints) — mô phỏng
lỗi điển hình trong baseline/demo (gọi lưu lượng/công suất là "tỷ lệ nước thải được xử lý") để
chứng minh vòng phản biện + kiểm máy bắt và sửa được lỗi. Không phải nội dung chuyên môn.
"""
from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

from ..contracts import TaskOutput, Usage
from ..hashing import sha256_text
from ..numbers import fmt_vn
from .base import GenerateRequest, Provider

MOCK_TAG = "[MOCK]"


def _tok(s: str) -> int:
    return max(1, len(s) // 4)


class MockProvider(Provider):
    name = "mock"
    is_live = False

    def __init__(self, *args, persona: str = "mock", **kwargs):
        super().__init__(*args, **kwargs)
        self.persona = persona  # provider thật mà mock đang đóng vai (openai/anthropic/...)

    def configured(self) -> tuple[bool, str]:
        return True, "mock offline"

    def capabilities(self) -> dict[str, Any]:
        return {"provider": "mock", "persona": self.persona, "live": False, "configured": True,
                "reason": "mock offline — không phải kết quả AI thật", "model": f"mock-{self.persona}",
                "generate": True, "research": True}

    # ------------------------------------------------------------------
    def generate(self, req: GenerateRequest) -> TaskOutput:
        stage = req.envelope.stage
        ctx = req.context
        handler = getattr(self, f"_stage_{stage}", self._stage_generic)
        content, data = handler(ctx)
        usage = Usage(input_tokens=_tok(req.system + req.prompt), output_tokens=_tok(content + json.dumps(data, ensure_ascii=False)),
                      cost_usd=0.0, is_estimate=True)
        self._usage["calls"] += 1
        self._usage["input_tokens"] += usage.input_tokens
        self._usage["output_tokens"] += usage.output_tokens
        return TaskOutput(
            task_id=req.envelope.task_id, snapshot_id=req.envelope.snapshot_id,
            base_revision=req.envelope.base_revision, artifact_type=str(stage),
            content=content, data=data,
            content_hash=sha256_text(content or json.dumps(data, sort_keys=True, ensure_ascii=False)),
            evidence_ids=data.get("evidence_ids", []), assumptions=data.get("assumptions", []),
            unresolved=data.get("unresolved", []), usage=usage, model=f"mock-{self.persona}",
        )

    def research(self, query: str, scope: dict[str, Any]) -> list[dict[str, Any]]:
        kind = scope.get("kind", "official")
        base = "official" if kind == "official" else "study"
        h = sha256_text(query)[:8]
        return [{
            "url": f"https://example.invalid/{base}/{h}/{i}",
            "title": f"{MOCK_TAG} Ứng viên nguồn {base} #{i} cho: {query[:80]}",
            "publisher": "MOCK — không phải nguồn thật", "date": "", "excerpt": "Nội dung mô phỏng.",
            "confidence": "mock", "rights": "unknown",
        } for i in (1, 2)]

    # ------------------------------------------------------------------
    @staticmethod
    def _metric_line(m: dict) -> str:
        return (f"- {m['definition']} năm {m['period']} tại {m['boundary']}: "
                f"{fmt_vn(m['value'])} {m['unit']} [{m['evidence_code']}].")

    def _stage_draft(self, ctx: dict) -> tuple[str, dict]:
        sec = ctx.get("section", {})
        snap = ctx.get("snapshot", {})
        metrics = ctx.get("metrics", [])
        lines = [f"# {sec.get('code', '')} {sec.get('title', '')}", "",
                 f"> {MOCK_TAG} Bản nháp do provider mô phỏng ({self.persona}) tạo từ snapshot "
                 f"{snap.get('code', '?')}. Không phải văn bản chuyên môn.", "", "## Nhận định và bằng chứng", ""]
        used = []
        for m in metrics:
            if m.get("kind", "observed") == "observed" and m.get("evidence_code"):
                lines.append(self._metric_line(m))
                used.append(m["evidence_code"])
        by_code = {m["code"]: m for m in metrics}
        for hint in ctx.get("ratio_hints", []):
            num, den = by_code.get(hint["numerator"]), by_code.get(hint["denominator"])
            if num and den and Decimal(str(den["value"])) != 0:
                pct = (Decimal(str(num["value"])) * 100 / Decimal(str(den["value"]))).normalize()
                lines.append(f"- {hint['naive_label']} là {fmt_vn(pct)}% "
                             f"[{num['evidence_code']}][{den['evidence_code']}].")
        if ctx.get("decision"):
            d = ctx["decision"]
            lines += ["", "## Định hướng đã chọn", "",
                      f"Theo quyết định {d.get('code')}: {d.get('summary', '')}."]
        lines += ["", "## Ý nghĩa và việc cần làm", "",
                  "- [CHỜ XÁC MINH] Cần chuyên gia bộ môn bổ sung nhận định về nguyên nhân và giải pháp cụ thể.", ""]
        if not metrics:
            lines.insert(6, "- [CHỜ XÁC MINH] Snapshot chưa có chỉ tiêu đã xác minh cho mục này.")
        content = "\n".join(lines)
        return content, {"evidence_ids": sorted(set(used)),
                         "unresolved": ["Nguyên nhân và giải pháp cần chuyên gia bổ sung"],
                         "visual_requests": [m["code"] for m in metrics[:4]]}

    def _stage_review_content(self, ctx: dict) -> tuple[str, dict]:
        issues = []
        draft = ctx.get("draft", "")
        n = 0
        for line in draft.splitlines():
            if line.startswith("- ") and any(ch.isdigit() for ch in line) and "[E-" not in line \
                    and "[CHỜ XÁC MINH]" not in line:
                n += 1
                issues.append({"id": f"C-{n:02d}", "severity": "MAJOR", "locator": line[:80],
                               "rationale": "Số liệu không có evidence_id.",
                               "suggested_fix": "Bổ sung evidence hoặc gắn [CHỜ XÁC MINH].",
                               "acceptance_test": "Mọi dòng có số đều có [E-…] hợp lệ."})
        if "[CHỜ XÁC MINH]" in draft:
            n += 1
            issues.append({"id": f"C-{n:02d}", "severity": "MINOR", "locator": "Ý nghĩa và việc cần làm",
                           "rationale": "Còn nội dung chờ xác minh; cần phiếu yêu cầu dữ liệu.",
                           "suggested_fix": "Lập phiếu yêu cầu cho đầu mối dữ liệu.",
                           "acceptance_test": "Có phiếu yêu cầu được ghi nhận."})
        return f"{MOCK_TAG} Phản biện nội dung: {len(issues)} vấn đề.", {"issues": issues}

    def _stage_visual(self, ctx: dict) -> tuple[str, dict]:
        visuals = []
        for i, m in enumerate(ctx.get("metrics", [])[:4], start=1):
            visuals.append({"code": f"H-{i:02d}", "type": "bang", "question": m["definition"],
                            "columns": ["chỉ tiêu", "giá trị", "đơn vị", "năm", "ranh"],
                            "metric_codes": [m["code"]], "unit": m["unit"], "year": m["period"],
                            "note": f"{MOCK_TAG} đề xuất bảng; GIS/kỹ sư dựng hình chính thức."})
        return f"{MOCK_TAG} Đề xuất {len(visuals)} hình/bảng.", {"visuals": visuals}

    def _stage_review_consolidated(self, ctx: dict) -> tuple[str, dict]:
        merged, seen = [], set()
        for src in (ctx.get("machine_findings", []), ctx.get("content_issues", [])):
            for it in src:
                key = (it.get("rationale"), it.get("locator"))
                if key in seen:
                    continue
                seen.add(key)
                merged.append(it)
        for i, it in enumerate(merged, start=1):
            it["id"] = f"R-{i:02d}"
        blockers = sum(1 for i in merged if i["severity"] == "BLOCKER")
        verdict = "cần sửa" if blockers else ("trình duyệt" if not merged else "cần sửa")
        return (f"{MOCK_TAG} Phản biện tổng hợp: {len(merged)} vấn đề, {blockers} BLOCKER. Kết luận: {verdict}.",
                {"issues": merged, "verdict": verdict})

    def _stage_revise(self, ctx: dict) -> tuple[str, dict]:
        text = ctx.get("draft", "")
        responses = []
        for it in ctx.get("issues", []):
            applied = False
            for old, new in it.get("fix_replace", []) or []:
                if old in text:
                    text = text.replace(old, new)
                    applied = True
            if applied:
                responses.append({"issue_id": it["id"], "response": "accept",
                                  "note": "Đã sửa theo phép thay thế đề xuất."})
            elif it["severity"] == "MINOR":
                responses.append({"issue_id": it["id"], "response": "partial",
                                  "note": "Ghi nhận; chuyển chuyên gia bổ sung."})
            else:
                responses.append({"issue_id": it["id"], "response": "reserve",
                                  "note": "Mock không tự sửa được; cần người quyết định."})
        table = ["", "## Bảng tiếp thu", "", "| Mã | Tiếp thu | Ghi chú |", "| --- | --- | --- |"]
        table += [f"| {r['issue_id']} | {r['response']} | {r['note']} |" for r in responses]
        base = text.split("\n## Bảng tiếp thu")[0].rstrip()
        return base + "\n" + "\n".join(table) + "\n", {"responses": responses}

    def _stage_recheck(self, ctx: dict) -> tuple[str, dict]:
        return f"{MOCK_TAG} Tái kiểm dựa trên kiểm máy.", {"notes": "Đóng lỗi theo kết quả kiểm máy trên bản mới."}

    def _stage_calc(self, ctx: dict) -> tuple[str, dict]:
        hints = ctx.get("ratio_hints", [])
        if not hints:
            return f"{MOCK_TAG} Không có phép tính.", {"calcs": []}
        calcs = []
        for h in hints:
            calcs.append({
                "metric_code": h["correct_code"], "label": h["correct_label"],
                "formula": f"{h['numerator']} / {h['denominator']} * 100",
                "code": ("from decimal import Decimal\n"
                         f"num = Decimal(INPUTS['{h['numerator']}'])\n"
                         f"den = Decimal(INPUTS['{h['denominator']}'])\n"
                         "assert den > 0, 'mẫu số phải > 0'\n"
                         "RESULT = {'value': str((num * 100 / den).normalize()), 'unit': '%'}\n"),
                "inputs": [h["numerator"], h["denominator"]],
            })
        return f"{MOCK_TAG} Thiết kế {len(calcs)} phép tính.", {"calcs": calcs}

    def _stage_research_official(self, ctx: dict) -> tuple[str, dict]:
        cands = self.research(ctx.get("question", ""), {"kind": "official"})
        return f"{MOCK_TAG} {len(cands)} ứng viên nguồn chính thức.", {"candidates": cands}

    def _stage_research_studies(self, ctx: dict) -> tuple[str, dict]:
        cands = self.research(ctx.get("question", ""), {"kind": "study"})
        return f"{MOCK_TAG} {len(cands)} ứng viên nghiên cứu.", {"candidates": cands}

    def _stage_propose(self, ctx: dict) -> tuple[str, dict]:
        q = ctx.get("question", "")
        alt = {"title": f"{MOCK_TAG} Phương án do {self.persona} đề xuất",
               "summary": f"Đề xuất độc lập cho câu hỏi: {q[:120]}",
               "intervention": "Ưu tiên mở rộng thu gom/đấu nối trước khi tăng công suất xử lý (minh hoạ).",
               "first_steps": ["Lập bản đồ mạng thu gom", "Thu chuỗi lưu lượng theo mùa"],
               "side_effects": ["Chậm tăng công suất nếu dân số tăng nhanh hơn dự báo"],
               "falsifier": "Nếu lưu lượng mùa mưa vượt 90% công suất thiết kế, phương án này bị bác bỏ."}
        return f"{MOCK_TAG} 1 phương án độc lập.", {"alternative": alt}

    def _stage_spatial_check(self, ctx: dict) -> tuple[str, dict]:
        return f"{MOCK_TAG} Kiểm không gian: cần lớp mạng thu gom và ranh phục vụ.", \
            {"notes": ["Cần lớp GIS mạng thu gom", "Cần ranh vùng phục vụ theo phiên bản ranh của dự án"]}

    def _stage_counter_evidence(self, ctx: dict) -> tuple[str, dict]:
        return f"{MOCK_TAG} Đối chứng: chưa có trường hợp thật (mock).", \
            {"cases": [], "note": "Cần Perplexity thật để tìm trường hợp thành công/thất bại."}

    def _stage_chat(self, ctx: dict) -> tuple[str, dict]:
        msg = ctx.get("message", "")
        return (f"{MOCK_TAG} Trợ lý chuyên đề ({self.persona}) đã nhận: “{msg[:200]}”. "
                "Gợi ý: kiểm lại evidence cho mỗi số liệu và ghi [CHỜ XÁC MINH] khi chưa đủ nguồn. "
                "Chat không tự sửa nội dung đã duyệt."), {}

    def _stage_generic(self, ctx: dict) -> tuple[str, dict]:
        return f"{MOCK_TAG} Không có xử lý riêng cho công đoạn này.", {}
