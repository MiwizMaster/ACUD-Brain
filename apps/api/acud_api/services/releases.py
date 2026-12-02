"""Ghép và xuất hồ sơ (SPEC §10): chỉ ghép revision đã duyệt + snapshot tương thích; gate đầy đủ;
DOCX (mẫu trung tính có nhãn), PDF (LibreOffice nếu có), XLSX phụ lục, manifest JSON hash, sổ giải trình."""
from __future__ import annotations

import io
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from brain_core.hashing import sha256_bytes, sha256_json
from urban import checks as ucheck

from .. import storage
from ..audit import audit
from ..codes import next_code
from ..errors import Conflict, Gate, NotFound
from ..events import emit
from ..models import (Evidence, ExportFile, GisLayer, IssueResponse, OutlineNode, Project, Release,
                      ReleaseItem, Requirement, ReviewIssue, SectionRevision, Snapshot, Source,
                      SourceVersion, utcnow)
from .snapshots import snapshot_context
from .workflow import OPEN_ISSUE

NEUTRAL_TEMPLATE = "Mẫu trung tính ACUD Brain v1 (chưa có template DOCX của ACUD)"


def _nodes(db, project_id):
    return db.query(OutlineNode).filter_by(project_id=project_id).order_by(OutlineNode.order_idx).all()


def gate_report(db, project: Project, nodes, revs: dict) -> dict:
    gates = []

    def g(code, name, ok, detail):
        gates.append({"code": code, "name": name, "ok": bool(ok), "detail": detail})

    req = [n for n in nodes if n.required]
    not_ok = [n.code for n in req if n.status != "APPROVED" or not n.approved_revision_id]
    g("G1", "Mọi mục bắt buộc đã duyệt (không STALE)", not not_ok, not_ok)
    wrong_snap = [n.code for n in req if n.code in revs and revs[n.code].snapshot_id != project.active_snapshot_id]
    g("G2", "Revision dùng snapshot hiện hành", not wrong_snap and project.active_snapshot_id, wrong_snap)
    reqs = db.query(Requirement).filter_by(project_id=project.id, applicable=True).all()
    approved_ids = {n.id for n in nodes if n.status == "APPROVED"}
    miss_req = [r.code for r in reqs if not r.outline_node_id or r.outline_node_id not in approved_ids]
    g("G3", "Ma trận yêu cầu – sản phẩm đầy đủ", not miss_req, miss_req)
    ctx = snapshot_context(db, project, project.active_snapshot_id) if project.active_snapshot_id else {"metrics": [], "evidence": {}}
    bad_cites = []
    for code, rev in revs.items():
        for c in set(ucheck.CITE.findall(rev.content_md)):
            ev = ctx["evidence"].get(c)
            if not ev or not ev.get("in_snapshot") or not ev.get("verified"):
                bad_cites.append(f"{code}:{c}")
    g("G4", "Mọi trích dẫn thuộc snapshot và đã xác minh", not bad_cites, bad_cites)
    open_blk = [f"{i.code}({db.get(OutlineNode, i.section_id).code})" for i in db.query(ReviewIssue).filter(
        ReviewIssue.project_id == project.id, ReviewIssue.status.in_(OPEN_ISSUE), ReviewIssue.severity == "BLOCKER")]
    g("G5", "Không còn lỗi BLOCKER mở", not open_blk, open_blk)
    cross = ucheck.run_cross_chapter_checks({c: r.content_md for c, r in revs.items()}, ctx["metrics"])
    g("G6", "Kiểm liên chương (trùng vốn, lệch chỉ tiêu)", not cross, [i["rationale"] for i in cross])
    layers = db.query(GisLayer).filter_by(project_id=project.id).all()
    gis_ok = bool(project.boundary_id) and bool(layers) and all((l.validation or {}).get("valid") for l in layers)
    g("G7", "GIS: có ranh chính thức và lớp đã kiểm hợp lệ (CAD do chuyên gia)", gis_ok,
      [] if gis_ok else ["Thiếu ranh chính thức hoặc lớp GIS chưa kiểm hợp lệ — chỉ được xuất bản nháp"])
    return {"ok": all(x["ok"] for x in gates), "gates": gates}


def assemble(db, actor, project: Project, draft: bool = False) -> Release:
    nodes = _nodes(db, project.id)
    revs = {}
    for n in nodes:
        rid = n.current_revision_id if draft else n.approved_revision_id
        if rid:
            revs[n.code] = db.get(SectionRevision, rid)
    if not revs and draft:
        raise Gate("Chưa có mục nào để ghép bản nháp")
    report = gate_report(db, project, nodes, revs)
    items = [(c, str(r.id), r.content_hash) for c, r in revs.items()]
    rel = Release(project_id=project.id, code=next_code(db, project.id, "release", "DRAFT" if draft else "REL"),
                  status="DRAFT" if draft else ("ASSEMBLED" if report["ok"] else "BLOCKED"),
                  hash=sha256_json({"items": items, "snapshot": str(project.active_snapshot_id)}),
                  snapshot_id=project.active_snapshot_id, gate_report=report, created_by=actor.id)
    db.add(rel)
    db.flush()
    for c, r in revs.items():
        db.add(ReleaseItem(project_id=project.id, release_id=rel.id, section_id=r.section_id, revision_id=r.id,
                           content_hash=r.content_hash))
    audit(db, actor_id=actor.id, action="release.assemble", project_id=project.id, target_type="release", target_id=rel.id,
          after={"hash": rel.hash, "status": rel.status, "draft": draft})
    if rel.status == "ASSEMBLED":
        emit(db, project.id, "RELEASE_READY", {"release": rel.code, "message": f"{rel.code} đạt mọi gate, chờ duyệt"})
    return rel


def approve(db, actor, rel: Release, hash_: str, comment: str = ""):
    from .decisions import record_decision
    if rel.status != "ASSEMBLED":
        raise Gate(f"Bản ghép ở trạng thái {rel.status} — chỉ duyệt bản đạt mọi gate")
    if rel.hash != hash_:
        raise Conflict("Hash bản ghép không khớp")
    d = record_decision(db, rel.project_id, kind="release", target_type="release", target_id=rel.id, actor=actor,
                        decision="approve", comment=comment, hash_=rel.hash, snapshot_id=rel.snapshot_id)
    rel.status = "APPROVED"
    rel.approved_decision_id = d.id
    return d


# ------------------------------------------------------------------ DOCX/XLSX/PDF
def _md_to_docx(doc, md: str):
    table_rows = []

    def flush_table():
        nonlocal table_rows
        rows = [r for r in table_rows if not all(re.fullmatch(r":?-{3,}:?", c) for c in r)]
        if rows:
            t = doc.add_table(rows=len(rows), cols=max(len(r) for r in rows))
            t.style = "Table Grid"
            for i, r in enumerate(rows):
                for j, c in enumerate(r):
                    t.cell(i, j).text = c
        table_rows = []
    for raw in md.splitlines():
        line = raw.rstrip()
        if line.startswith("|") and line.endswith("|"):
            table_rows.append([c.strip() for c in line.strip("|").split("|")])
            continue
        flush_table()
        if not line.strip():
            continue
        m = re.match(r"^(#{1,4})\s+(.*)", line)
        if m:
            doc.add_heading(m.group(2), level=min(len(m.group(1)) + 1, 4))
        elif line.startswith("- "):
            doc.add_paragraph(line[2:], style="List Bullet")
        elif line.startswith("> "):
            p = doc.add_paragraph(line[2:])
            p.runs[0].italic = True
        else:
            doc.add_paragraph(line)
    flush_table()


def build_docx(db, project: Project, rel: Release, official: bool) -> bytes:
    import docx
    from docx.shared import Pt, RGBColor
    doc = docx.Document()
    doc.styles["Normal"].font.name = "Times New Roman"
    doc.styles["Normal"].font.size = Pt(13)
    label = "BẢN PHÁT HÀNH NỘI BỘ" if official else "BẢN NHÁP — KHÔNG SỬ DỤNG CHÍNH THỨC"
    for s in doc.sections:
        hp = s.header.paragraphs[0]
        hp.text = f"{label} | {project.code} | {rel.code} | {NEUTRAL_TEMPLATE}"
        hp.runs[0].font.size = Pt(8)
        if not official:
            hp.runs[0].font.color.rgb = RGBColor(0xC0, 0x00, 0x00)
        fp = s.footer.paragraphs[0]
        fp.text = f"Hash bản ghép: {rel.hash[:16]}… | Không tự ký, không tự nộp cơ quan. Bản vẽ pháp định do chuyên gia lập."
        fp.runs[0].font.size = Pt(8)
    doc.add_heading(project.name, 0)
    doc.add_paragraph(f"Mã dự án: {project.code} — {label}")
    snap = db.get(Snapshot, rel.snapshot_id) if rel.snapshot_id else None
    doc.add_paragraph(f"Snapshot dữ liệu: {snap.code if snap else '—'} | Ngày áp dụng pháp lý: {project.legal_date}")
    items = db.query(ReleaseItem).filter_by(release_id=rel.id).all()
    revs = {i.section_id: db.get(SectionRevision, i.revision_id) for i in items}
    for n in _nodes(db, project.id):
        rev = revs.get(n.id)
        if not rev:
            doc.add_heading(f"{n.code} {n.title}", 1)
            doc.add_paragraph("[CHƯA CÓ NỘI DUNG]")
            continue
        _md_to_docx(doc, rev.content_md)
        doc.add_paragraph(f"(Revision v{rev.revision_no}, hash {rev.content_hash[:12]}…, trạng thái {n.status})").runs[0].font.size = Pt(9)
    doc.add_page_break()
    doc.add_heading("Danh mục bằng chứng", 1)
    ctx = snapshot_context(db, project, rel.snapshot_id) if rel.snapshot_id else {"evidence": {}}
    evs = [e for e in ctx["evidence"].values() if e.get("in_snapshot")]
    t = doc.add_table(rows=1, cols=4)
    t.style = "Table Grid"
    for j, h in enumerate(["Mã", "Nguồn", "Vị trí", "Trích đoạn"]):
        t.cell(0, j).text = h
    for e in sorted(evs, key=lambda x: x["code"]):
        r = t.add_row().cells
        r[0].text, r[1].text, r[2].text, r[3].text = e["code"], e.get("source_title", ""), json.dumps(e.get("locator"), ensure_ascii=False), e.get("excerpt", "")[:300]
    doc.add_heading("Sổ giải trình phản biện", 1)
    t = doc.add_table(rows=1, cols=5)
    t.style = "Table Grid"
    for j, h in enumerate(["Mã", "Mức", "Mục", "Nhận xét", "Xử lý / trạng thái"]):
        t.cell(0, j).text = h
    for i in db.query(ReviewIssue).filter_by(project_id=project.id).order_by(ReviewIssue.code):
        resp = db.query(IssueResponse).filter_by(issue_id=i.id).order_by(IssueResponse.created_at.desc()).first()
        r = t.add_row().cells
        r[0].text, r[1].text = i.code, i.severity
        r[2].text = db.get(OutlineNode, i.section_id).code
        r[3].text = i.rationale[:300]
        r[4].text = f"{resp.response + ': ' + resp.note if resp else ''} [{i.status}]"
    doc.add_heading("Ma trận yêu cầu – sản phẩm", 1)
    t = doc.add_table(rows=1, cols=4)
    t.style = "Table Grid"
    for j, h in enumerate(["Mã", "Yêu cầu", "Mục", "Trạng thái"]):
        t.cell(0, j).text = h
    for rq in db.query(Requirement).filter_by(project_id=project.id).order_by(Requirement.code):
        n = db.get(OutlineNode, rq.outline_node_id) if rq.outline_node_id else None
        r = t.add_row().cells
        r[0].text, r[1].text, r[2].text, r[3].text = rq.code, rq.text, n.code if n else "—", n.status if n else "—"
    doc.add_heading("Danh mục lớp GIS / bản vẽ", 1)
    layers = db.query(GisLayer).filter_by(project_id=project.id).all()
    if not layers:
        doc.add_paragraph("[THIẾU] Chưa đăng ký lớp GIS. Bản vẽ CAD/pháp định do chuyên gia lập — hệ thống không giả lập.")
    for l in layers:
        doc.add_paragraph(f"{l.code} — {l.name} — {l.crs} — {l.feature_count} đối tượng — kiểm: {(l.validation or {}).get('valid')}", style="List Bullet")
    doc.add_heading("Kết quả gate", 1)
    for gte in rel.gate_report.get("gates", []):
        doc.add_paragraph(f"{gte['code']} {gte['name']}: {'ĐẠT' if gte['ok'] else 'CHƯA ĐẠT'} {gte['detail'] or ''}", style="List Bullet")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def build_xlsx(db, project: Project, rel: Release) -> bytes:
    import openpyxl
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "ChiTieu"
    ws.append(["Mã chỉ tiêu", "Định nghĩa", "Giá trị", "Đơn vị", "Kỳ", "Ranh", "Bằng chứng", "Loại", "Xác minh"])
    ctx = snapshot_context(db, project, rel.snapshot_id) if rel.snapshot_id else {"metrics": [], "evidence": {}}
    for m in ctx["metrics"]:
        ws.append([m["code"], m["definition"], float(m["value"]), m["unit"], m["period"], m["boundary"], m["evidence_code"], m["kind"], m["verification"]])
    ws2 = wb.create_sheet("BangChung")
    ws2.append(["Mã", "Nguồn", "Vị trí", "Trích đoạn"])
    for e in ctx["evidence"].values():
        if e.get("in_snapshot"):
            ws2.append([e["code"], e.get("source_title", ""), json.dumps(e.get("locator"), ensure_ascii=False), e.get("excerpt", "")])
    ws3 = wb.create_sheet("PhanBien")
    ws3.append(["Mã", "Mức", "Mục", "Nhận xét", "Cách kiểm đóng", "Trạng thái"])
    for i in db.query(ReviewIssue).filter_by(project_id=project.id).order_by(ReviewIssue.code):
        ws3.append([i.code, i.severity, db.get(OutlineNode, i.section_id).code, i.rationale, i.acceptance_test, i.status])
    ws4 = wb.create_sheet("Gate")
    ws4.append(["Gate", "Tên", "Đạt", "Chi tiết"])
    for gte in rel.gate_report.get("gates", []):
        ws4.append([gte["code"], gte["name"], "ĐẠT" if gte["ok"] else "CHƯA", json.dumps(gte["detail"], ensure_ascii=False)])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def docx_to_pdf(data: bytes) -> bytes | None:
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "hoso.docx"
        src.write_bytes(data)
        try:
            subprocess.run([soffice, "--headless", "--norestore", "--convert-to", "pdf", "--outdir", tmp, str(src)],
                           check=True, capture_output=True, timeout=180,
                           env={"HOME": tmp, "PATH": "/usr/bin:/bin:/usr/local/bin"})
        except (subprocess.SubprocessError, OSError):
            return None
        out = Path(tmp) / "hoso.pdf"
        return out.read_bytes() if out.exists() else None


def export(db, actor, project: Project, rel: Release) -> list[ExportFile]:
    official = rel.status in ("APPROVED", "EXPORTED")
    if not official and rel.status != "DRAFT":
        raise Gate(f"Bản ghép {rel.code} ở trạng thái {rel.status}: chỉ xuất chính thức khi đã duyệt; dùng xuất nháp để xem trước")
    files = []
    docx_bytes = build_docx(db, project, rel, official)
    outputs = [("docx", f"{project.code}_{rel.code}.docx", docx_bytes),
               ("xlsx", f"{project.code}_{rel.code}_phuluc.xlsx", build_xlsx(db, project, rel))]
    pdf = docx_to_pdf(docx_bytes)
    if pdf:
        outputs.append(("pdf", f"{project.code}_{rel.code}.pdf", pdf))
    manifest = {"project": project.code, "release": rel.code, "status": "official" if official else "draft",
                "release_hash": rel.hash, "snapshot_id": str(rel.snapshot_id), "template": NEUTRAL_TEMPLATE,
                "generated_at": utcnow().isoformat(), "pdf": bool(pdf),
                "items": [{"section": db.get(OutlineNode, i.section_id).code, "revision_id": str(i.revision_id),
                           "content_sha256": i.content_hash} for i in db.query(ReleaseItem).filter_by(release_id=rel.id)],
                "files": [{"name": n, "kind": k, "sha256": sha256_bytes(b)} for k, n, b in outputs],
                "gates": rel.gate_report, "delivery": "noi_bo — không tự ký, không tự nộp cơ quan"}
    outputs.append(("manifest", f"{project.code}_{rel.code}_manifest.json",
                    json.dumps(manifest, ensure_ascii=False, indent=2).encode()))
    for kind, name, data in outputs:
        sha, key = storage.put_bytes(data)
        ef = ExportFile(project_id=project.id, release_id=rel.id, kind=kind, filename=name, sha256=sha,
                        storage_key=key, official=official)
        db.add(ef)
        files.append(ef)
    rel.manifest = manifest
    if official:
        rel.status = "EXPORTED"
        emit(db, project.id, "RELEASE_EXPORTED", {"release": rel.code, "hash": rel.hash,
                                                  "files": [f["name"] for f in manifest["files"]]})
    audit(db, actor_id=actor.id, action="release.export", project_id=project.id, target_type="release", target_id=rel.id,
          after={"official": official, "files": [f["sha256"] for f in manifest["files"]]})
    db.flush()
    return files


def get_release(db, project, rid) -> Release:
    r = db.get(Release, rid)
    if not r or r.project_id != project.id:
        raise NotFound("Không tìm thấy bản ghép")
    return r
