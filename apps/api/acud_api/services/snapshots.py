"""Snapshot bất biến (danh sách version/hash) và lan truyền STALE theo đồ thị phụ thuộc."""
from __future__ import annotations

import re

from sqlalchemy import func

from brain_core.dag import downstream
from brain_core.hashing import sha256_json

from ..audit import audit
from ..codes import next_code
from ..errors import Gate, NotFound
from ..events import emit
from ..models import (Assumption, Boundary, Decision, Evidence, Metric, OutlineNode, Release,
                      ReleaseItem, SectionRevision, Snapshot, SnapshotItem, Source, SourceVersion)
from .projects import outline_edges

CITE = re.compile(r"\[(E-[A-Za-z0-9_-]+)\]")


def _latest_verified_versions(db, project_id) -> list[SourceVersion]:
    out = []
    for src in db.query(Source).filter(Source.project_id == project_id, Source.status == "active"):
        sv = (db.query(SourceVersion).filter_by(project_id=project_id, source_id=src.id, status="verified")
              .order_by(SourceVersion.version_no.desc()).first())
        if sv:
            out.append(sv)
    return out


def collect_items(db, project_id) -> list[dict]:
    items = []
    svs = _latest_verified_versions(db, project_id)
    sv_ids = {sv.id for sv in svs}
    for sv in svs:
        items.append({"type": "source_version", "id": sv.id, "key": f"source:{sv.source_id}", "hash": sv.sha256})
    evs = db.query(Evidence).filter(Evidence.project_id == project_id, Evidence.status == "verified",
                                    Evidence.source_version_id.in_(sv_ids or [None])).all()
    ev_ids = {e.id for e in evs}
    for e in evs:
        items.append({"type": "evidence", "id": e.id, "key": f"evidence:{e.code}",
                      "hash": sha256_json([e.code, e.locator, e.checksum, str(e.source_version_id)])})
    for m in db.query(Metric).filter(Metric.project_id == project_id, Metric.verification == "verified"):
        if m.evidence_id and m.evidence_id not in ev_ids:
            continue
        items.append({"type": "metric", "id": m.id, "key": f"metric:{m.code}:{m.boundary_id}:{m.period}",
                      "hash": sha256_json([m.code, str(m.value), m.unit, m.period, str(m.boundary_id), str(m.evidence_id), m.kind])})
    for a in db.query(Assumption).filter_by(project_id=project_id, status="approved"):
        items.append({"type": "assumption", "id": a.id, "key": f"assumption:{a.code}",
                      "hash": sha256_json([a.code, a.statement, a.value, a.unit])})
    for b in db.query(Boundary).filter_by(project_id=project_id):
        items.append({"type": "boundary", "id": b.id, "key": f"boundary:{b.name}:{b.version}",
                      "hash": sha256_json([b.name, b.version, str(b.area_m2), b.crs])})
    return items


def lock(db, user, project, note: str = "") -> Snapshot:
    items = collect_items(db, project.id)
    if not any(i["type"] == "source_version" for i in items):
        raise Gate("Chưa có nguồn đã xác minh để khoá snapshot")
    # Chỉ tiêu OCR/định dạng mơ hồ chưa kiểm tay không được vào snapshot.
    pending_ocr = db.query(Metric).filter(Metric.project_id == project.id, Metric.ocr_flag.is_(True),
                                          Metric.verification != "verified").count()
    h = sha256_json(sorted((i["type"], i["key"], i["hash"]) for i in items))
    snap = Snapshot(project_id=project.id, code=next_code(db, project.id, "snapshot", "SNAP"), hash=h,
                    note=note + (f" | {pending_ocr} chỉ tiêu OCR chưa kiểm tay bị loại" if pending_ocr else ""),
                    locked_by=user.id)
    db.add(snap)
    db.flush()
    for i in items:
        db.add(SnapshotItem(project_id=project.id, snapshot_id=snap.id, item_type=i["type"], item_id=i["id"], item_hash=i["hash"]))
    audit(db, actor_id=user.id, action="snapshot.lock", project_id=project.id, target_type="snapshot",
          target_id=snap.id, after={"hash": h, "items": len(items)})
    return snap


def snapshot_item_ids(db, snapshot_id, item_type) -> set:
    return {r.item_id for r in db.query(SnapshotItem.item_id).filter_by(snapshot_id=snapshot_id, item_type=item_type)}


def _evidence_codes_in(db, snapshot_id) -> dict:
    ids = snapshot_item_ids(db, snapshot_id, "evidence")
    if not ids:
        return {}
    evs = db.query(Evidence).filter(Evidence.id.in_(ids)).all()
    hashes = {r.item_id: r.item_hash for r in db.query(SnapshotItem).filter_by(snapshot_id=snapshot_id, item_type="evidence")}
    # gắn hash metric dùng evidence đó
    m_hash = {}
    for r in db.query(SnapshotItem).filter_by(snapshot_id=snapshot_id, item_type="metric"):
        m = db.get(Metric, r.item_id)
        if m and m.evidence_id:
            m_hash[m.evidence_id] = r.item_hash
    return {e.code: (hashes[e.id], m_hash.get(e.id)) for e in evs}


def select(db, user, project, snapshot: Snapshot) -> dict:
    """Chọn snapshot làm hiện hành. Đánh STALE các mục (và mục hạ nguồn, release) có dẫn chứng thay đổi."""
    if snapshot.project_id != project.id:
        raise NotFound()
    old_id = project.active_snapshot_id
    project.active_snapshot_id = snapshot.id
    new_ev = _evidence_codes_in(db, snapshot.id)
    stale_nodes = set()
    for node in db.query(OutlineNode).filter_by(project_id=project.id):
        rev_id = node.approved_revision_id or node.current_revision_id
        if not rev_id:
            continue
        rev = db.get(SectionRevision, rev_id)
        if rev.snapshot_id == snapshot.id:
            continue
        old_ev = _evidence_codes_in(db, rev.snapshot_id) if rev.snapshot_id else {}
        for code in set(CITE.findall(rev.content_md)):
            if code not in new_ev or new_ev.get(code) != old_ev.get(code):
                stale_nodes.add(node.id)
                break
    affected = stale_nodes | downstream(stale_nodes, outline_edges(db, project.id))
    stale_codes = []
    for node in db.query(OutlineNode).filter(OutlineNode.id.in_(affected or [None])):
        if node.current_revision_id or node.approved_revision_id:
            node.status = "STALE"
            stale_codes.append(node.code)
    stale_releases = []
    if affected:
        rels = (db.query(Release).join(ReleaseItem, ReleaseItem.release_id == Release.id)
                .filter(Release.project_id == project.id, ReleaseItem.section_id.in_(affected),
                        Release.status.in_(("ASSEMBLED", "APPROVED", "EXPORTED", "BLOCKED"))).distinct().all())
        for r in rels:
            r.status = "STALE"
            stale_releases.append(r.code)
    audit(db, actor_id=user.id, action="snapshot.select", project_id=project.id, target_type="snapshot",
          target_id=snapshot.id, before={"snapshot": str(old_id)}, after={"snapshot": str(snapshot.id), "stale": stale_codes})
    emit(db, project.id, "SNAPSHOT_CHANGED", {"snapshot": snapshot.code, "stale_sections": stale_codes,
                                              "stale_releases": stale_releases,
                                              "message": f"Chọn {snapshot.code}; STALE: {', '.join(stale_codes) or 'không'}"})
    for code in stale_codes:
        emit(db, project.id, "SECTION_STALE", {"section": code, "message": f"{code} cần rà lại và duyệt lại"})
    return {"stale_sections": stale_codes, "stale_releases": stale_releases}


def snapshot_context(db, project, snapshot_id, section_code: str | None = None) -> dict:
    """Gói dữ liệu đã khoá: chỉ tiêu + bằng chứng + nguồn (kèm phân loại để kiểm chính sách)."""
    ev_ids = snapshot_item_ids(db, snapshot_id, "evidence")
    m_ids = snapshot_item_ids(db, snapshot_id, "metric")
    evs = {e.id: e for e in db.query(Evidence).filter(Evidence.id.in_(ev_ids or [None]))}
    svs = {sv.id: sv for sv in db.query(SourceVersion).filter(SourceVersion.id.in_({e.source_version_id for e in evs.values()} or [None]))}
    srcs = {s.id: s for s in db.query(Source).filter(Source.id.in_({sv.source_id for sv in svs.values()} or [None]))}
    bnames = {b.id: b.name for b in db.query(Boundary).filter_by(project_id=project.id)}
    metrics = []
    for m in db.query(Metric).filter(Metric.id.in_(m_ids or [None])).order_by(Metric.code):
        if section_code and m.section_codes and section_code not in m.section_codes:
            continue
        ev = evs.get(m.evidence_id)
        src = srcs[svs[ev.source_version_id].source_id] if ev else None
        metrics.append({"code": m.code, "definition": m.definition, "value": str(m.value), "raw_text": m.raw_text,
                        "unit": m.unit, "period": m.period, "boundary_id": str(m.boundary_id) if m.boundary_id else None,
                        "boundary": bnames.get(m.boundary_id, ""), "evidence_code": ev.code if ev else None,
                        "kind": m.kind, "verification": m.verification, "ocr_flag": m.ocr_flag,
                        "source_key": str(src.id) if src else None})
    evidence = {}
    for e in evs.values():
        sv = svs[e.source_version_id]
        src = srcs[sv.source_id]
        evidence[e.code] = {"code": e.code, "excerpt": e.excerpt, "locator": e.locator, "verified": e.status == "verified",
                            "in_snapshot": True, "effective_from": src.effective_from, "doc_type": src.doc_type,
                            "source_title": src.title, "source_key": str(src.id),
                            "classification": src.classification, "allowed_providers": list(src.allowed_providers or []),
                            "injection_flags": list(sv.injection_flags or [])}
    # Bằng chứng NGOÀI snapshot vẫn đưa vào bảng tra để kiểm máy báo đúng lỗi "không thuộc snapshot".
    for e in db.query(Evidence).filter(Evidence.project_id == project.id, ~Evidence.id.in_(ev_ids or [None])):
        evidence.setdefault(e.code, {"code": e.code, "verified": e.status == "verified", "in_snapshot": False})
    snap = db.get(Snapshot, snapshot_id)
    return {"snapshot": {"id": str(snap.id), "code": snap.code, "hash": snap.hash}, "metrics": metrics, "evidence": evidence}


def latest_decision(db, project_id, target_id, kind):
    return (db.query(Decision).filter_by(project_id=project_id, target_id=target_id, kind=kind)
            .order_by(Decision.created_at.desc()).first())


def max_revision_no(db, section_id) -> int:
    return db.query(func.max(SectionRevision.revision_no)).filter_by(section_id=section_id).scalar() or 0
