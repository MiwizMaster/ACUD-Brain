"""Kho tri thức: nhập tệp, dedup SHA-256, đọc có locator, evidence, chỉ tiêu, tìm kiếm có phạm vi dự án."""
from __future__ import annotations

import hashlib
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import PurePosixPath

from sqlalchemy import func, select, text

from brain_core.hashing import sha256_text
from brain_core.numbers import ambiguous_separator, parse_vn
from brain_core.retrieval import HashingEmbedder, chunk_paragraphs
from brain_core.security import UnsafeContent, check_upload, detect_injection, safe_filename

from .. import storage
from ..audit import audit
from ..codes import next_code
from ..config import get_settings
from ..errors import Conflict, NotFound, Unprocessable
from ..events import emit
from ..models import (Boundary, Chunk, Evidence, Metric, Source, SourceVersion, UploadSession,
                      utcnow)
from ..parsing import parse

EMB = HashingEmbedder()
MIME = {".pdf": "application/pdf", ".csv": "text/csv", ".txt": "text/plain", ".md": "text/markdown",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".geojson": "application/geo+json", ".json": "application/json"}


def ingest(db, *, project_id, actor_id, filename: str, data: bytes, title: str | None = None,
           doc_type: str = "khac", publisher: str = "", url: str = "", source_id=None,
           classification: str = "unclassified", effective_from: date | None = None,
           ocr: bool = False, ocr_confidence: float | None = None, origin: str = "upload",
           drive_file_id: str | None = None, drive_revision: str | None = None) -> SourceVersion:
    """Nhập một tệp thành source_version mới (hoặc trả bản đã có nếu trùng SHA-256 trong dự án)."""
    try:
        ext = check_upload(filename, data, max_bytes=get_settings().max_upload_mb * 2**20)
    except UnsafeContent as exc:
        # Ghi audit trong giao dịch riêng: yêu cầu bị từ chối sẽ rollback nhưng dấu vết quarantine phải còn.
        from ..db import session_scope
        with session_scope() as adb:
            audit(adb, actor_id=actor_id, action="source.rejected", project_id=project_id,
                  detail={"filename": safe_filename(filename) if filename else "", "reason": str(exc)})
        raise Unprocessable(f"Tệp bị từ chối (quarantine): {exc}") from exc
    sha = hashlib.sha256(data).hexdigest()
    dup = db.query(SourceVersion).filter_by(project_id=project_id, sha256=sha).one_or_none()
    if dup:
        return dup  # idempotent: nộp trùng trả kết quả cũ
    _, key = storage.put_bytes(data)
    if source_id:
        src = db.get(Source, source_id)
        if not src or src.project_id != project_id:
            raise NotFound("Không tìm thấy nguồn")
        if src.status == "tombstoned":
            raise Conflict("Nguồn đã bị đánh dấu xoá (tombstone)")
    else:
        src = Source(project_id=project_id, code=next_code(db, project_id, "source", "S", 4),
                     title=title or safe_filename(filename), doc_type=doc_type, publisher=publisher, url=url,
                     classification=classification, effective_from=effective_from, origin=origin,
                     created_by=actor_id)
        db.add(src)
        db.flush()
    vno = (db.query(func.max(SourceVersion.version_no)).filter_by(project_id=project_id, source_id=src.id).scalar() or 0) + 1
    pr = parse(ext, data)
    full_text = "\n".join(t for _, t in pr.paragraphs)
    flags = detect_injection(full_text)
    status = pr.status
    if ocr:
        status = "parsed"
    sv = SourceVersion(project_id=project_id, source_id=src.id, version_no=vno, sha256=sha, size=len(data),
                       mime=MIME.get(ext, "application/octet-stream"), filename=safe_filename(filename),
                       storage_key=key, parse_status=status, ocr=ocr,
                       ocr_confidence=ocr_confidence, injection_flags=flags,
                       drive_file_id=drive_file_id, drive_revision=drive_revision)
    db.add(sv)
    db.flush()
    for ch in chunk_paragraphs(pr.paragraphs):
        db.add(Chunk(project_id=project_id, source_version_id=sv.id, locator=ch.locator, text=ch.text,
                     embedding=EMB.embed(ch.text)))
    # Bảng CSV dạng sổ chỉ tiêu (metric,value,unit,year,boundary_id) => evidence + chỉ tiêu ỨNG VIÊN chờ xác minh.
    for loc, row in pr.rows:
        if {"metric", "value", "unit"} <= set(row):
            _candidate_metric(db, project_id, actor_id, sv, loc, row, ocr)
    audit(db, actor_id=actor_id, action="source.ingest", project_id=project_id, target_type="source_version",
          target_id=sv.id, after={"sha256": sha, "source": src.code, "v": vno, "parse": status, "injection": flags})
    return sv


def _candidate_metric(db, project_id, actor_id, sv, loc, row, ocr):
    raw = str(row.get("value", "")).strip()
    val = None
    try:
        val = Decimal(raw)
    except InvalidOperation:
        val = parse_vn(raw)
    if val is None:
        return
    excerpt = ",".join(f"{k}={v}" for k, v in row.items())
    ev = Evidence(project_id=project_id, code=next_code(db, project_id, "evidence", "E", 4), source_version_id=sv.id,
                  locator=loc, excerpt=excerpt, checksum=sha256_text(excerpt), created_by=actor_id)
    db.add(ev)
    db.flush()
    bid = None
    bname = row.get("boundary_id") or ""
    if bname:
        b = db.query(Boundary).filter_by(project_id=project_id, name=bname).order_by(Boundary.created_at.desc()).first()
        bid = b.id if b else None
    db.add(Metric(project_id=project_id, code=row["metric"].strip(), definition=row.get("definition") or row["metric"],
                  value=val, raw_text=raw, unit=row["unit"], period=str(row.get("year") or row.get("period") or ""),
                  boundary_id=bid, evidence_id=ev.id, kind=row.get("kind") or "observed",
                  ocr_flag=bool(ocr) or ambiguous_separator(raw), notes=f"Trích tự động từ {sv.filename} {loc}",
                  section_codes=[s for s in (row.get("section_codes") or "").split(";") if s]))


def verify_version(db, ctx_user, sv: SourceVersion, decision: str = "verified") -> SourceVersion:
    if decision not in ("verified", "rejected"):
        raise Unprocessable("decision phải là verified|rejected")
    sv.status = decision
    sv.verified_by = ctx_user.id
    sv.verified_at = utcnow()
    src = db.get(Source, sv.source_id)
    if decision == "verified" and src.status == "candidate":
        src.status = "active"
    audit(db, actor_id=ctx_user.id, action=f"source.{decision}", project_id=sv.project_id,
          target_type="source_version", target_id=sv.id, after={"sha256": sv.sha256})
    if decision == "verified":
        emit(db, sv.project_id, "SOURCE_VERIFIED", {"source": src.code, "version": sv.version_no,
                                                     "message": f"{src.code} v{sv.version_no}: {src.title}"})
    return sv


def create_evidence(db, project_id, actor_id, source_version_id, locator: dict, excerpt: str) -> Evidence:
    sv = db.get(SourceVersion, source_version_id)
    if not sv or sv.project_id != project_id:
        raise NotFound("Không tìm thấy phiên bản nguồn")
    if not excerpt.strip():
        raise Unprocessable("Trích đoạn rỗng")
    ev = Evidence(project_id=project_id, code=next_code(db, project_id, "evidence", "E", 4),
                  source_version_id=sv.id, locator=locator, excerpt=excerpt, checksum=sha256_text(excerpt),
                  created_by=actor_id)
    db.add(ev)
    db.flush()
    return ev


def verify_evidence(db, user, ev: Evidence, decision="verified") -> Evidence:
    sv = db.get(SourceVersion, ev.source_version_id)
    if decision == "verified" and sv.status != "verified":
        raise Conflict("Phải xác minh phiên bản nguồn trước khi xác minh bằng chứng")
    ev.status = decision
    ev.verified_by = user.id
    ev.verified_at = utcnow()
    audit(db, actor_id=user.id, action=f"evidence.{decision}", project_id=ev.project_id, target_type="evidence",
          target_id=ev.id, after={"checksum": ev.checksum})
    return ev


def verify_metric(db, user, m: Metric, decision="verified", corrected_value=None, note="") -> Metric:
    before = {"value": str(m.value), "verification": m.verification}
    if decision == "verified" and m.ocr_flag and corrected_value is None and not note.strip():
        raise Unprocessable("Chỉ tiêu đọc từ OCR/định dạng số mơ hồ: phải nhập giá trị đã đối chiếu bản gốc "
                            "(corrected_value) hoặc ghi chú xác nhận đã kiểm tay.")
    if corrected_value is not None:
        m.value = Decimal(str(corrected_value))
    if decision == "verified":
        if m.evidence_id:
            ev = db.get(Evidence, m.evidence_id)
            if ev.status != "verified":
                raise Conflict("Bằng chứng của chỉ tiêu chưa được xác minh")
    m.verification = decision
    m.verified_by = user.id
    if note:
        m.notes = (m.notes or "") + f"\n[{utcnow().date()}] {note}"
    audit(db, actor_id=user.id, action=f"metric.{decision}", project_id=m.project_id, target_type="metric",
          target_id=m.id, before=before, after={"value": str(m.value), "verification": m.verification})
    return m


def search(db, project_id, q: str, limit: int = 20, mode: str = "hybrid") -> list[dict]:
    """Tìm full-text (unaccent) + semantic (pgvector). Luôn lọc theo project_id."""
    out: dict = {}
    if mode in ("hybrid", "text"):
        rows = db.execute(text(
            "SELECT c.id, c.text, c.locator, c.source_version_id, "
            "ts_rank(c.tsv, plainto_tsquery('simple', immutable_unaccent(:q))) AS r "
            "FROM chunks c WHERE c.project_id = :p AND c.tsv @@ plainto_tsquery('simple', immutable_unaccent(:q)) "
            "ORDER BY r DESC LIMIT :l"), {"q": q, "p": project_id, "l": limit}).all()
        for r in rows:
            out[r.id] = {"chunk_id": r.id, "text": r.text, "locator": r.locator, "source_version_id": r.source_version_id,
                         "score_text": float(r.r), "score_semantic": None}
    if mode in ("hybrid", "semantic"):
        vec = EMB.embed(q)
        rows = db.execute(select(Chunk.id, Chunk.text, Chunk.locator, Chunk.source_version_id,
                                 Chunk.embedding.cosine_distance(vec).label("d"))
                          .where(Chunk.project_id == project_id).order_by("d").limit(limit)).all()
        for r in rows:
            item = out.setdefault(r.id, {"chunk_id": r.id, "text": r.text, "locator": r.locator,
                                         "source_version_id": r.source_version_id, "score_text": None})
            item["score_semantic"] = round(1 - float(r.d), 4)
    res = list(out.values())
    res.sort(key=lambda x: ((x["score_text"] or 0) * 2 + (x["score_semantic"] or 0)), reverse=True)
    return res[:limit]


# ---------------- upload chia khúc (nối lại khi mất mạng) ----------------
def upload_init(db, project_id, user_id, filename, size, sha256, meta) -> UploadSession:
    if size <= 0 or size > get_settings().max_upload_mb * 2**20:
        raise Unprocessable("Kích thước không hợp lệ")
    safe_filename(filename)
    us = UploadSession(project_id=project_id, user_id=user_id, filename=filename, size=size, sha256=sha256.lower(), meta=meta or {})
    db.add(us)
    db.flush()
    return us


def _staging(us) -> "PurePosixPath":
    return storage.staging_dir() / f"{us.id}.part"


def upload_chunk(db, us: UploadSession, offset: int, data: bytes) -> UploadSession:
    if us.status != "open":
        raise Conflict("Phiên upload đã đóng")
    if offset != us.received:
        raise Conflict(f"Sai offset: máy chủ đã nhận {us.received} byte")
    if us.received + len(data) > us.size:
        raise Unprocessable("Vượt kích thước khai báo")
    with open(_staging(us), "ab") as f:
        f.write(data)
    us.received += len(data)
    return us


def upload_complete(db, us: UploadSession, actor_id) -> SourceVersion:
    p = _staging(us)
    data = open(p, "rb").read() if p.exists() else b""
    if len(data) != us.size or hashlib.sha256(data).hexdigest() != us.sha256:
        us.status = "open"
        raise Conflict("Dữ liệu chưa đủ hoặc SHA-256 không khớp — tiếp tục gửi từ offset hiện tại")
    meta = us.meta or {}
    sv = ingest(db, project_id=us.project_id, actor_id=actor_id, filename=us.filename, data=data,
                title=meta.get("title"), doc_type=meta.get("doc_type", "khac"),
                classification=meta.get("classification", "unclassified"))
    us.status = "complete"
    p.unlink(missing_ok=True)
    return sv


def ext_of(name: str) -> str:
    return PurePosixPath(name).suffix.lower()
