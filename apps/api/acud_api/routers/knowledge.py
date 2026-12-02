"""Kho tri thức: nguồn, upload (thường & chia khúc), bằng chứng, chỉ tiêu, giả định, GIS, snapshot, tìm kiếm."""
import json
import uuid
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, Query, Request, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from .. import storage
from ..audit import audit
from ..codes import next_code
from ..db import get_db
from ..deps import Auth, ProjectCtx, current_auth, member_ctx
from ..errors import Conflict, NotFound, Unprocessable
from ..models import (Assumption, Boundary, Chunk, Evidence, GisLayer, Membership, Metric, Project,
                      Snapshot, SnapshotItem, Source, SourceVersion, UploadSession)
from ..serial import ser
from ..services import gis as gsvc
from ..services import snapshots as ssvc
from ..services import sources as srcsvc

router = APIRouter(tags=["knowledge"])


def _own(db, model, oid, ctx: ProjectCtx):
    o = db.get(model, oid)
    if not o or o.project_id != ctx.project.id:
        raise NotFound()
    return o


@router.get("/projects/{project_id}/sources")
def list_sources(status: str | None = None, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    q = db.query(Source).filter_by(project_id=ctx.project.id)
    if status:
        q = q.filter_by(status=status)
    out = []
    for s in q.order_by(Source.code):
        vers = db.query(SourceVersion).filter_by(project_id=ctx.project.id, source_id=s.id).order_by(SourceVersion.version_no).all()
        out.append(ser(s, versions=[ser(v, "id", "version_no", "sha256", "size", "filename", "parse_status", "status",
                                        "ocr", "ocr_confidence", "injection_flags", "created_at", "verified_at") for v in vers]))
    return out


@router.post("/projects/{project_id}/sources/upload")
async def upload(file: UploadFile = File(...), title: str = Form(""), doc_type: str = Form("khac"),
                 classification: str = Form("unclassified"), publisher: str = Form(""), url: str = Form(""),
                 effective_from: str = Form(""), source_id: str = Form(""), ocr: bool = Form(False),
                 ocr_confidence: float | None = Form(None),
                 ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("source.upload")
    data = await file.read()
    sv = srcsvc.ingest(db, project_id=ctx.project.id, actor_id=ctx.user.id, filename=file.filename or "tep", data=data,
                       title=title or None, doc_type=doc_type, classification=classification, publisher=publisher, url=url,
                       effective_from=date.fromisoformat(effective_from) if effective_from else None,
                       source_id=uuid.UUID(source_id) if source_id else None, ocr=ocr, ocr_confidence=ocr_confidence)
    db.commit()
    return ser(sv, "id", "source_id", "version_no", "sha256", "parse_status", "injection_flags", "status")


class UploadInit(BaseModel):
    filename: str
    size: int
    sha256: str = Field(pattern=r"^[0-9a-fA-F]{64}$")
    title: str = ""
    doc_type: str = "khac"
    classification: str = "unclassified"


@router.post("/projects/{project_id}/uploads")
def upload_init(body: UploadInit, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("source.upload")
    us = srcsvc.upload_init(db, ctx.project.id, ctx.user.id, body.filename, body.size, body.sha256,
                            {"title": body.title, "doc_type": body.doc_type, "classification": body.classification})
    db.commit()
    return ser(us, "id", "received", "size", "status")


@router.get("/projects/{project_id}/uploads/{uid}")
def upload_status(uid: uuid.UUID, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    us = _own(db, UploadSession, uid, ctx)
    return ser(us, "id", "received", "size", "status")


@router.put("/projects/{project_id}/uploads/{uid}")
async def upload_chunk(uid: uuid.UUID, request: Request, offset: int = Query(...),
                       ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("source.upload")
    us = db.query(UploadSession).filter_by(id=uid, project_id=ctx.project.id).with_for_update().one_or_none()
    if not us or us.user_id != ctx.user.id:
        raise NotFound()
    data = await request.body()
    srcsvc.upload_chunk(db, us, offset, data)
    db.commit()
    return ser(us, "id", "received", "size", "status")


@router.post("/projects/{project_id}/uploads/{uid}/complete")
def upload_complete(uid: uuid.UUID, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("source.upload")
    us = _own(db, UploadSession, uid, ctx)
    if us.user_id != ctx.user.id:
        raise NotFound()
    sv = srcsvc.upload_complete(db, us, ctx.user.id)
    db.commit()
    return ser(sv, "id", "source_id", "version_no", "sha256", "parse_status")


class SourcePatch(BaseModel):
    title: str | None = None
    doc_type: str | None = None
    classification: str | None = None
    allowed_providers: list[str] | None = None
    effective_from: date | None = None
    effective_to: date | None = None
    publisher: str | None = None
    status: str | None = None


@router.patch("/projects/{project_id}/sources/{sid}")
def patch_source(sid: uuid.UUID, body: SourcePatch, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    s = _own(db, Source, sid, ctx)
    data = body.model_dump(exclude_none=True)
    if {"classification", "allowed_providers"} & set(data):
        ctx.require("source.classify")
    else:
        ctx.require("source.verify")
    if data.get("status") not in (None, "active", "tombstoned", "candidate"):
        raise Unprocessable("Trạng thái không hợp lệ")
    before = ser(s, "classification", "allowed_providers", "status")
    for k, v in data.items():
        setattr(s, k, v)
    audit(db, actor_id=ctx.user.id, action="source.update", project_id=ctx.project.id, target_type="source", target_id=s.id,
          before=before, after=ser(s, "classification", "allowed_providers", "status"))
    db.commit()
    return ser(s)


class VerifyIn(BaseModel):
    decision: str = "verified"
    note: str = ""
    corrected_value: float | None = None


@router.post("/projects/{project_id}/source-versions/{svid}/verify")
def verify_version(svid: uuid.UUID, body: VerifyIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("source.verify")
    sv = _own(db, SourceVersion, svid, ctx)
    srcsvc.verify_version(db, ctx.user, sv, body.decision)
    db.commit()
    return ser(sv, "id", "status", "verified_at")


@router.get("/projects/{project_id}/source-versions/{svid}/download")
def download(svid: uuid.UUID, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    sv = _own(db, SourceVersion, svid, ctx)
    data = storage.get_bytes(sv.storage_key)
    from urllib.parse import quote
    return Response(data, media_type="application/octet-stream", headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(sv.filename)}", "X-Content-Type-Options": "nosniff"})


@router.get("/projects/{project_id}/source-versions/{svid}/chunks")
def chunks(svid: uuid.UUID, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    _own(db, SourceVersion, svid, ctx)
    return [ser(c, "id", "locator", "text") for c in db.query(Chunk).filter_by(project_id=ctx.project.id, source_version_id=svid).limit(2000)]


# ------------------------------------------------------------------ bằng chứng
class EvidenceIn(BaseModel):
    source_version_id: uuid.UUID
    locator: dict
    excerpt: str


@router.get("/projects/{project_id}/evidence")
def list_evidence(ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    svs = {v.id: v for v in db.query(SourceVersion).filter_by(project_id=ctx.project.id)}
    srcs = {s.id: s for s in db.query(Source).filter_by(project_id=ctx.project.id)}
    out = []
    for e in db.query(Evidence).filter_by(project_id=ctx.project.id).order_by(Evidence.code):
        sv = svs.get(e.source_version_id)
        out.append(ser(e, source_code=srcs[sv.source_id].code if sv else None, source_title=srcs[sv.source_id].title if sv else None,
                       source_version=sv.version_no if sv else None))
    return out


@router.post("/projects/{project_id}/evidence")
def create_evidence(body: EvidenceIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("evidence.write")
    e = srcsvc.create_evidence(db, ctx.project.id, ctx.user.id, body.source_version_id, body.locator, body.excerpt)
    db.commit()
    return ser(e)


@router.post("/projects/{project_id}/evidence/{eid}/verify")
def verify_evidence(eid: uuid.UUID, body: VerifyIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("source.verify")
    e = _own(db, Evidence, eid, ctx)
    srcsvc.verify_evidence(db, ctx.user, e, body.decision)
    db.commit()
    return ser(e)


@router.get("/projects/{project_id}/evidence/search")
def search(q: str = Query(min_length=2), mode: str = "hybrid", limit: int = Query(20, le=100),
           ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    return srcsvc.search(db, ctx.project.id, q, limit, mode)


@router.get("/knowledge/search")
def search_all(q: str = Query(min_length=2), auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    """Tìm trong mọi dự án người dùng là thành viên (không vượt quyền)."""
    out = []
    for m, p in db.query(Membership, Project).join(Project, Project.id == Membership.project_id).filter(Membership.user_id == auth.user.id):
        for r in srcsvc.search(db, p.id, q, 10):
            out.append({**{k: (str(v) if isinstance(v, uuid.UUID) else v) for k, v in r.items()}, "project_id": str(p.id), "project_code": p.code})
    return out


# ------------------------------------------------------------------ chỉ tiêu, giả định
class MetricIn(BaseModel):
    code: str
    definition: str
    value: Decimal
    unit: str
    period: str
    boundary_id: uuid.UUID | None = None
    evidence_id: uuid.UUID | None = None
    kind: str = "observed"
    raw_text: str = ""
    section_codes: list[str] = []
    notes: str = ""


@router.get("/projects/{project_id}/metrics")
def list_metrics(ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    evs = {e.id: e.code for e in db.query(Evidence).filter_by(project_id=ctx.project.id)}
    bs = {b.id: f"{b.name} {b.version}" for b in db.query(Boundary).filter_by(project_id=ctx.project.id)}
    return [ser(m, evidence_code=evs.get(m.evidence_id), boundary=bs.get(m.boundary_id))
            for m in db.query(Metric).filter_by(project_id=ctx.project.id).order_by(Metric.code, Metric.created_at)]


@router.post("/projects/{project_id}/metrics")
def create_metric(body: MetricIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("metric.write")
    if body.kind == "observed" and not body.evidence_id:
        raise Unprocessable("Chỉ tiêu hiện trạng phải có evidence")
    if body.evidence_id:
        _own(db, Evidence, body.evidence_id, ctx)
    if body.boundary_id:
        _own(db, Boundary, body.boundary_id, ctx)
    from brain_core.numbers import ambiguous_separator
    m = Metric(project_id=ctx.project.id, **body.model_dump(), ocr_flag=ambiguous_separator(body.raw_text or ""))
    db.add(m)
    db.flush()
    audit(db, actor_id=ctx.user.id, action="metric.create", project_id=ctx.project.id, target_type="metric", target_id=m.id,
          after={"code": m.code, "value": str(m.value)})
    db.commit()
    return ser(m)


@router.post("/projects/{project_id}/metrics/{mid}/verify")
def verify_metric(mid: uuid.UUID, body: VerifyIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("source.verify")
    m = _own(db, Metric, mid, ctx)
    srcsvc.verify_metric(db, ctx.user, m, body.decision, body.corrected_value, body.note)
    db.commit()
    return ser(m)


class AssumptionIn(BaseModel):
    code: str
    statement: str
    value: str = ""
    unit: str = ""
    rationale: str = ""


@router.get("/projects/{project_id}/assumptions")
def list_assumptions(ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    return [ser(a) for a in db.query(Assumption).filter_by(project_id=ctx.project.id).order_by(Assumption.code)]


@router.post("/projects/{project_id}/assumptions")
def create_assumption(body: AssumptionIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("metric.write")
    a = Assumption(project_id=ctx.project.id, **body.model_dump())
    db.add(a)
    db.commit()
    return ser(a)


@router.post("/projects/{project_id}/assumptions/{aid}/approve")
def approve_assumption(aid: uuid.UUID, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("snapshot.lock")
    a = _own(db, Assumption, aid, ctx)
    a.status, a.approved_by = "approved", ctx.user.id
    audit(db, actor_id=ctx.user.id, action="assumption.approve", project_id=ctx.project.id, target_type="assumption", target_id=a.id)
    db.commit()
    return ser(a)


# ------------------------------------------------------------------ GIS
class GeoIn(BaseModel):
    name: str
    version: str = "v1"
    code: str | None = None
    geojson: dict | None = None
    source_version_id: uuid.UUID | None = None
    set_official: bool = False


def _geojson_from(db, ctx, body: GeoIn) -> dict:
    if body.geojson:
        return body.geojson
    if body.source_version_id:
        sv = _own(db, SourceVersion, body.source_version_id, ctx)
        try:
            return json.loads(storage.get_bytes(sv.storage_key).decode("utf-8"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise Unprocessable("Tệp không phải GeoJSON") from exc
    raise Unprocessable("Cần geojson hoặc source_version_id")


@router.post("/projects/{project_id}/gis/boundaries")
def add_boundary(body: GeoIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("gis.write")
    if body.set_official:
        ctx.require("snapshot.lock")
    b = gsvc.register_boundary(db, ctx.user, ctx.project, body.name, body.version, _geojson_from(db, ctx, body),
                               body.set_official, body.source_version_id)
    db.commit()
    return ser(b)


@router.post("/projects/{project_id}/gis/layers")
def add_layer(body: GeoIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("gis.write")
    l = gsvc.register_layer(db, ctx.user, ctx.project, body.code or body.name, body.name, _geojson_from(db, ctx, body), body.source_version_id)
    db.commit()
    return ser(l)


@router.get("/projects/{project_id}/gis")
def gis(ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    from sqlalchemy import text
    bs = db.execute(text("SELECT id, name, version, crs, area_m2, ST_AsGeoJSON(geom, 6) AS g FROM boundaries WHERE project_id=:p ORDER BY created_at"),
                    {"p": ctx.project.id}).all()
    ls = db.execute(text("SELECT id, code, name, crs, feature_count, validation, status, ST_AsGeoJSON(geom, 6) AS g FROM gis_layers WHERE project_id=:p"),
                    {"p": ctx.project.id}).all()
    return {"official_boundary_id": str(ctx.project.boundary_id) if ctx.project.boundary_id else None,
            "boundaries": [{"id": str(r.id), "name": r.name, "version": r.version, "crs": r.crs, "area_m2": float(r.area_m2 or 0),
                            "geojson": json.loads(r.g) if r.g else None} for r in bs],
            "layers": [{"id": str(r.id), "code": r.code, "name": r.name, "crs": r.crs, "feature_count": r.feature_count,
                        "validation": r.validation, "status": r.status, "geojson": json.loads(r.g) if r.g else None} for r in ls]}


# ------------------------------------------------------------------ snapshot
class LockIn(BaseModel):
    note: str = ""
    select: bool = True


@router.get("/projects/{project_id}/snapshots")
def snapshots(ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    from sqlalchemy import func
    counts = dict(db.query(SnapshotItem.snapshot_id, func.count()).filter_by(project_id=ctx.project.id).group_by(SnapshotItem.snapshot_id).all())
    return [ser(s, items=counts.get(s.id, 0), active=s.id == ctx.project.active_snapshot_id)
            for s in db.query(Snapshot).filter_by(project_id=ctx.project.id).order_by(Snapshot.locked_at.desc())]


@router.get("/projects/{project_id}/snapshots/{sid}")
def snapshot_detail(sid: uuid.UUID, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    s = _own(db, Snapshot, sid, ctx)
    return {"snapshot": ser(s), "items": [ser(i, "item_type", "item_id", "item_hash") for i in db.query(SnapshotItem).filter_by(snapshot_id=s.id)],
            "context": ssvc.snapshot_context(db, ctx.project, s.id)}


@router.post("/projects/{project_id}/snapshots/lock")
def lock(body: LockIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("snapshot.lock")
    s = ssvc.lock(db, ctx.user, ctx.project, body.note)
    res = ssvc.select(db, ctx.user, ctx.project, s) if body.select else {}
    db.commit()
    return {"snapshot": ser(s), **res}


@router.post("/projects/{project_id}/snapshots/{sid}/select")
def select(sid: uuid.UUID, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("snapshot.select")
    s = _own(db, Snapshot, sid, ctx)
    res = ssvc.select(db, ctx.user, ctx.project, s)
    db.commit()
    return res


DOC_TYPE_LABEL = {"van_ban_phap_ly": "Văn bản pháp lý", "phap_ly": "Văn bản pháp lý", "quy_hoach": "Đồ án / quy hoạch",
                  "thong_ke": "Thống kê / số liệu", "bao_cao": "Báo cáo", "ban_do": "Bản đồ / GIS", "gis": "Bản đồ / GIS",
                  "nghien_cuu": "Nghiên cứu", "khao_sat": "Khảo sát", "khac": "Khác"}


@router.get("/knowledge/overview")
def knowledge_overview(auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    """Kho tri thức có gì, cấu trúc ra sao, lưu ở đâu. Quản trị: số đếm toàn hệ thống; thành viên: dự án của mình.
    Danh sách tài liệu (tiêu đề) chỉ trả cho dự án người dùng là thành viên."""
    from sqlalchemy import func

    from ..config import get_settings
    from ..models import ExpertKnowledge, Snapshot, SourceVersion

    st = get_settings()
    admin = auth.user.system_role in ("system_admin", "company_admin")
    member_ids = [m.project_id for m in db.query(Membership).filter_by(user_id=auth.user.id)]
    projects = (db.query(Project) if admin else db.query(Project).filter(Project.id.in_(member_ids or [None]))).all()
    ids = [p.id for p in projects] or [None]

    def cnt(model, *conds):
        return db.query(func.count()).select_from(model).filter(model.project_id.in_(ids), *conds).scalar() or 0

    files = db.query(func.count(), func.coalesce(func.sum(SourceVersion.size), 0)).filter(SourceVersion.project_id.in_(ids)).one()
    by_type = {}
    for t, n in db.query(Source.doc_type, func.count()).filter(Source.project_id.in_(ids)).group_by(Source.doc_type):
        lbl = DOC_TYPE_LABEL.get(t, t)
        by_type[lbl] = by_type.get(lbl, 0) + n
    parse = dict(db.query(SourceVersion.parse_status, func.count()).filter(SourceVersion.project_id.in_(ids)).group_by(SourceVersion.parse_status).all())
    verify = dict(db.query(SourceVersion.status, func.count()).filter(SourceVersion.project_id.in_(ids)).group_by(SourceVersion.status).all())
    git_remote = st.git_remote_url
    if "@" in git_remote and "://" in git_remote:  # không lộ thông tin đăng nhập trong URL
        git_remote = git_remote.split("://", 1)[0] + "://" + git_remote.split("@", 1)[1]
    per_project = []
    for p in sorted(projects, key=lambda x: x.created_at, reverse=True):
        per_project.append({"id": str(p.id), "code": p.code, "name": p.name, "is_demo": p.is_demo, "member": p.id in member_ids,
                            "sources": db.query(func.count()).select_from(Source).filter(Source.project_id == p.id).scalar(),
                            "evidence": db.query(func.count()).select_from(Evidence).filter(Evidence.project_id == p.id).scalar(),
                            "metrics": db.query(func.count()).select_from(Metric).filter(Metric.project_id == p.id).scalar(),
                            "gis_layers": db.query(func.count()).select_from(GisLayer).filter(GisLayer.project_id == p.id).scalar()})
    recent = []
    if member_ids:
        for s, code in (db.query(Source, Project.code).join(Project, Project.id == Source.project_id)
                        .filter(Source.project_id.in_(member_ids)).order_by(Source.created_at.desc()).limit(10)):
            recent.append({"project_id": str(s.project_id), "project": code, "code": s.code, "title": s.title,
                           "type": DOC_TYPE_LABEL.get(s.doc_type, s.doc_type), "status": s.status, "classification": s.classification})
    return {
        "scope": "system" if admin else "member",
        "layers": [
            {"key": "files", "name": "Kho tệp gốc", "where": f"Ổ đĩa máy chủ ACUD · {st.data_dir}",
             "how": "Mỗi tệp lưu một lần theo mã SHA-256, không sửa, không xoá bản đã dùng. Nằm ngoài thư mục web.",
             "stats": {"Tệp (phiên bản)": files[0], "Dung lượng": (f"{int(files[1]) / 2**20:.1f} MB" if int(files[1]) >= 2**20 else f"{int(files[1]) / 1024:.0f} KB")}},
            {"key": "db", "name": "Cơ sở tri thức có cấu trúc", "where": "PostgreSQL + PostGIS + pgvector trên máy chủ ACUD",
             "how": "Nguồn chính thức về số liệu, bằng chứng, ranh giới, snapshot, quyết định. Có tìm kiếm toàn văn và ngữ nghĩa.",
             "stats": {"Nguồn": cnt(Source), "Bằng chứng (trích dẫn)": cnt(Evidence), "Đoạn đã lập chỉ mục": cnt(Chunk),
                       "Chỉ tiêu": cnt(Metric), "Lớp GIS": cnt(GisLayer), "Snapshot": cnt(Snapshot)}},
            {"key": "experts", "name": "Tri thức chuyên gia", "where": "PostgreSQL · bảng expert_knowledge",
             "how": "Văn phong, cách tư duy, bài học do chuyên gia ACUD đóng góp; chỉ mục đã duyệt mới dùng cho AI.",
             "stats": {"Đã duyệt": db.query(func.count()).select_from(ExpertKnowledge).filter(ExpertKnowledge.status == "approved").scalar() or 0,
                       "Chờ duyệt": db.query(func.count()).select_from(ExpertKnowledge).filter(ExpertKnowledge.status == "proposed").scalar() or 0}},
            {"key": "git", "name": "GitHub – kho làm việc", "where": git_remote or "Chưa cấu hình (chỉ lưu bản sao Git trên máy chủ)",
             "how": "Bản Markdown các chương, kết quả phản biện (JSON), manifest. Worker ghi nhánh riêng, không ghi đè.",
             "stats": {"Trạng thái": "Đã cấu hình" if st.git_remote_url else "Chưa kết nối"}},
            {"key": "drive", "name": "Google Drive – kho hồ sơ", "where": "Thư mục input/ và output/ của ACUD" if st.drive_service_account_file else "Chưa cấu hình",
             "how": "Hồ sơ giao nhận PDF/DOCX/XLSX/CAD/GIS và bản xuất. Mỗi thay đổi trên Drive tạo phiên bản nguồn mới.",
             "stats": {"Trạng thái": "Đã cấu hình" if st.drive_service_account_file else "Chưa kết nối"}},
        ],
        "by_type": by_type,
        "parse": parse,
        "verify": verify,
        "projects": per_project,
        "recent": recent,
    }
