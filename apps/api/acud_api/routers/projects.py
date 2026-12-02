"""Dự án, thành viên, đề cương, ma trận yêu cầu, ngân sách, sự kiện, quyết định, kết nối."""
import asyncio
import json
import uuid
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from urban.profiles import PROFILES

from ..audit import audit
from ..db import SessionLocal, get_db
from ..deps import Auth, ProjectCtx, current_auth, member_ctx, project_ctx
from ..errors import Conflict, Forbidden, NotFound, Unprocessable
from ..models import (Budget, ConnectorState, Decision, Dependency, Event, InboxItem, Membership,
                      Notification, OutlineNode, Outbox, Project, Requirement, Usage, User)
from ..rbac import PROJECT_ROLES
from ..serial import ser
from ..services import connectors, decisions, projects as psvc

router = APIRouter(tags=["projects"])


@router.get("/profiles")
def profiles(auth: Auth = Depends(current_auth)):
    return [{"code": p["code"], "name": p["name"], "version": p["version"], "baseline_file": p["baseline_file"],
             "outline": [{"code": c, "title": t, "kind": k, "depends_on": d, "role": r} for c, t, k, d, r in p["outline"]],
             "requirements": [{"code": c, "group": g, "text": t, "node": n} for c, g, t, n in p["requirements"]]}
            for p in PROFILES.values()]


class MemberIn(BaseModel):
    user_id: uuid.UUID
    role: str


class ProjectIn(BaseModel):
    code: str = Field(pattern=r"^[A-Za-z0-9_-]{2,40}$")
    name: str
    profile_code: str
    plan_type: str = ""
    plan_level: str = ""
    mode: str = "lap_moi"
    approved_task_ref: str = ""
    map_scale: str = ""
    base_year: int | None = None
    target_year: int | None = None
    legal_date: date
    boundary_name: str = ""
    drive_folder_id: str = ""
    git_repo: str = ""
    budget_usd: float | None = None
    members: list[MemberIn] = []


@router.get("/projects")
def list_projects(auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    q = db.query(Project)
    if auth.user.system_role != "company_admin":
        q = q.join(Membership, Membership.project_id == Project.id).filter(Membership.user_id == auth.user.id)
    out = []
    for p in q.order_by(Project.created_at.desc()):
        nodes = db.query(OutlineNode).filter_by(project_id=p.id).all()
        req = [n for n in nodes if n.required]
        role = db.query(Membership.role_code).filter_by(project_id=p.id, user_id=auth.user.id).scalar()
        out.append(ser(p, "id", "code", "name", "profile_code", "status", "outline_status", "legal_date", "created_at", "is_demo",
                       role=role, progress={"approved": sum(1 for n in req if n.status == "APPROVED"), "required": len(req)}))
    return out


@router.post("/projects")
def create_project(body: ProjectIn, auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    if auth.user.system_role != "company_admin":
        raise Forbidden("Chỉ quản trị công ty tạo dự án")
    for m in body.members:
        if m.role not in PROJECT_ROLES:
            raise Unprocessable(f"Vai trò {m.role} không hợp lệ")
    p = psvc.create_project(db, auth.user, {**body.model_dump(), "members": [m.model_dump() for m in body.members]})
    db.commit()
    return ser(p)


@router.get("/projects/{project_id}")
def get_project(ctx: ProjectCtx = Depends(project_ctx), db: Session = Depends(get_db)):
    p = ctx.project
    b = db.get(Budget, p.id)
    base = ser(p, role=ctx.role, budget=ser(b) if b else None)
    if ctx.role is None:  # company_admin không là thành viên: chỉ siêu dữ liệu
        return {k: base[k] for k in ("id", "code", "name", "profile_code", "status", "legal_date", "role", "budget", "is_demo")}
    return base


class ProjectPatch(BaseModel):
    name: str | None = None
    plan_type: str | None = None
    plan_level: str | None = None
    approved_task_ref: str | None = None
    map_scale: str | None = None
    base_year: int | None = None
    target_year: int | None = None
    legal_date: date | None = None
    drive_folder_id: str | None = None
    git_repo: str | None = None
    paused: bool | None = None
    auto_revision_limit: int | None = None


@router.patch("/projects/{project_id}")
def patch_project(body: ProjectPatch, if_match: str | None = Header(default=None),
                  ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("project.update")
    p = ctx.project
    if if_match is None or str(p.version) != if_match.strip('"'):
        raise Conflict("Thiếu hoặc sai If-Match (phiên bản dự án)")
    before = ser(p, "name", "legal_date", "paused")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(p, k, v)
    p.version += 1
    audit(db, actor_id=ctx.user.id, action="project.update", project_id=p.id, target_type="project", target_id=p.id,
          before=before, after=ser(p, "name", "legal_date", "paused"))
    db.commit()
    return ser(p)


@router.get("/projects/{project_id}/members")
def members(ctx: ProjectCtx = Depends(project_ctx), db: Session = Depends(get_db)):
    rows = db.query(Membership, User).join(User, User.id == Membership.user_id).filter(Membership.project_id == ctx.project.id)
    return [{"user_id": str(u.id), "email": u.email, "full_name": u.full_name, "role": m.role_code} for m, u in rows]


@router.post("/projects/{project_id}/members")
def add_member(body: MemberIn, ctx: ProjectCtx = Depends(project_ctx), db: Session = Depends(get_db)):
    ctx.require("members.manage")
    if body.role not in PROJECT_ROLES:
        raise Unprocessable("Vai trò không hợp lệ")
    if not db.get(User, body.user_id):
        raise NotFound("Không tìm thấy người dùng")
    m = db.query(Membership).filter_by(project_id=ctx.project.id, user_id=body.user_id).one_or_none()
    if m:
        m.role_code = body.role
    else:
        db.add(Membership(project_id=ctx.project.id, user_id=body.user_id, role_code=body.role))
    audit(db, actor_id=ctx.user.id, action="member.set", project_id=ctx.project.id, target_type="user", target_id=body.user_id,
          after={"role": body.role})
    db.commit()
    return {"ok": True}


@router.delete("/projects/{project_id}/members/{user_id}")
def remove_member(user_id: uuid.UUID, ctx: ProjectCtx = Depends(project_ctx), db: Session = Depends(get_db)):
    ctx.require("members.manage")
    db.query(Membership).filter_by(project_id=ctx.project.id, user_id=user_id).delete()
    audit(db, actor_id=ctx.user.id, action="member.remove", project_id=ctx.project.id, target_type="user", target_id=user_id)
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ đề cương
@router.get("/projects/{project_id}/outline")
def outline(ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    nodes = db.query(OutlineNode).filter_by(project_id=ctx.project.id).order_by(OutlineNode.order_idx).all()
    deps = {}
    for d in db.query(Dependency).filter_by(project_id=ctx.project.id):
        deps.setdefault(d.node_id, []).append(str(d.depends_on_id))
    return {"outline_status": ctx.project.outline_status,
            "nodes": [ser(n, depends_on=deps.get(n.id, [])) for n in nodes]}


class NodeIn(BaseModel):
    code: str
    title: str
    kind: str = "khac"
    role_code: str | None = None
    required: bool = True
    depends_on: list[uuid.UUID] = []


@router.post("/projects/{project_id}/outline")
def add_node(body: NodeIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("outline.edit")
    if ctx.project.outline_status == "APPROVED" and ctx.role != "project_lead":
        raise Forbidden("Đề cương đã duyệt: chỉ chủ nhiệm được thêm mục")
    mx = db.query(func.max(OutlineNode.order_idx)).filter_by(project_id=ctx.project.id).scalar() or 0
    n = OutlineNode(project_id=ctx.project.id, code=body.code, title=body.title, kind=body.kind, role_code=body.role_code,
                    required=body.required, order_idx=mx + 1, requires_decision=body.kind == "dinh_huong")
    db.add(n)
    db.flush()
    psvc.set_dependencies(db, ctx.project.id, n.id, body.depends_on)
    audit(db, actor_id=ctx.user.id, action="outline.add", project_id=ctx.project.id, target_type="outline_node", target_id=n.id)
    db.commit()
    return ser(n)


class NodePatch(BaseModel):
    title: str | None = None
    owner_id: uuid.UUID | None = None
    reviewer_id: uuid.UUID | None = None
    deadline: date | None = None
    required: bool | None = None
    role_code: str | None = None
    order_idx: int | None = None


@router.patch("/projects/{project_id}/outline/{node_id}")
def patch_node(node_id: uuid.UUID, body: NodePatch, if_match: str | None = Header(default=None),
               ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("outline.edit")
    n = db.get(OutlineNode, node_id)
    if not n or n.project_id != ctx.project.id:
        raise NotFound()
    if if_match is None or str(n.version) != if_match.strip('"'):
        raise Conflict("Thiếu hoặc sai If-Match (phiên bản mục)")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(n, k, v)
    n.version += 1
    audit(db, actor_id=ctx.user.id, action="outline.update", project_id=ctx.project.id, target_type="outline_node", target_id=n.id)
    db.commit()
    return ser(n)


class DepsIn(BaseModel):
    depends_on: list[uuid.UUID]


@router.put("/projects/{project_id}/outline/{node_id}/dependencies")
def set_deps(node_id: uuid.UUID, body: DepsIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("outline.edit")
    n = db.get(OutlineNode, node_id)
    if not n or n.project_id != ctx.project.id:
        raise NotFound()
    for d in body.depends_on:
        dn = db.get(OutlineNode, d)
        if not dn or dn.project_id != ctx.project.id:
            raise Unprocessable("Phụ thuộc phải thuộc cùng dự án")
    psvc.set_dependencies(db, ctx.project.id, n.id, body.depends_on)
    db.commit()
    return {"ok": True}


class CommentIn(BaseModel):
    comment: str = ""


@router.post("/projects/{project_id}/outline/approve")
def approve_outline(body: CommentIn, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("outline.approve")
    d = decisions.approve_outline(db, ctx.user, ctx.project, body.comment)
    db.commit()
    return ser(d)


@router.get("/projects/{project_id}/requirements")
def requirements(ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    nodes = {n.id: n for n in db.query(OutlineNode).filter_by(project_id=ctx.project.id)}
    return [ser(r, node_code=nodes[r.outline_node_id].code if r.outline_node_id in nodes else None,
                node_status=nodes[r.outline_node_id].status if r.outline_node_id in nodes else None)
            for r in db.query(Requirement).filter_by(project_id=ctx.project.id).order_by(Requirement.code)]


class ReqPatch(BaseModel):
    applicable: bool | None = None
    reason: str | None = None
    basis: str | None = None
    outline_node_id: uuid.UUID | None = None
    product_ref: str | None = None
    status: str | None = None


@router.patch("/projects/{project_id}/requirements/{rid}")
def patch_req(rid: uuid.UUID, body: ReqPatch, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("outline.edit")
    r = db.get(Requirement, rid)
    if not r or r.project_id != ctx.project.id:
        raise NotFound()
    if body.applicable is False and not (body.reason or r.reason):
        raise Unprocessable("Ghi lý do khi đánh dấu không áp dụng")
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(r, k, v)
    audit(db, actor_id=ctx.user.id, action="requirement.update", project_id=ctx.project.id, target_type="requirement", target_id=r.id)
    db.commit()
    return ser(r)


# ------------------------------------------------------------------ ngân sách, chi phí
class BudgetIn(BaseModel):
    limit_usd: float = Field(ge=0)


@router.patch("/projects/{project_id}/budget")
def set_budget(body: BudgetIn, ctx: ProjectCtx = Depends(project_ctx), db: Session = Depends(get_db)):
    ctx.require("budget.manage")
    b = db.get(Budget, ctx.project.id)
    before = {"limit": str(b.limit_usd)}
    b.limit_usd = Decimal(str(body.limit_usd))
    audit(db, actor_id=ctx.user.id, action="budget.set", project_id=ctx.project.id, target_type="budget",
          target_id=ctx.project.id, before=before, after={"limit": str(b.limit_usd)})
    db.commit()
    return ser(b)


@router.get("/projects/{project_id}/usage")
def usage(ctx: ProjectCtx = Depends(project_ctx), db: Session = Depends(get_db)):
    b = db.get(Budget, ctx.project.id)
    rows = db.query(Usage.provider, Usage.is_estimate, func.sum(Usage.input_tokens), func.sum(Usage.output_tokens),
                    func.sum(Usage.cost_usd), func.count()).filter_by(project_id=ctx.project.id).group_by(Usage.provider, Usage.is_estimate).all()
    return {"budget": ser(b), "note": "Chi phí 'ước tính' tính từ token × đơn giá cấu hình; 'thực' chỉ có khi đối soát hoá đơn nhà cung cấp.",
            "by_provider": [{"provider": p, "is_estimate": e, "input_tokens": int(i or 0), "output_tokens": int(o or 0),
                             "cost_usd": float(c or 0), "calls": n} for p, e, i, o, c, n in rows]}


# ------------------------------------------------------------------ sự kiện, quyết định, thông báo
@router.get("/projects/{project_id}/events")
def events(since_seq: int = 0, limit: int = Query(100, le=500), ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    rows = db.query(Event).filter(Event.project_id == ctx.project.id, Event.seq > since_seq).order_by(Event.seq).limit(limit).all()
    return [ser(e, "id", "seq", "type", "payload", "created_at") for e in rows]


@router.get("/projects/{project_id}/events/stream")
async def events_stream(request: Request, since_seq: int = 0, ctx: ProjectCtx = Depends(member_ctx)):
    pid = ctx.project.id

    async def gen():
        last = since_seq
        for _ in range(900):  # ~30 phút, client tự nối lại
            if await request.is_disconnected():
                break
            db = SessionLocal()
            try:
                rows = db.query(Event).filter(Event.project_id == pid, Event.seq > last).order_by(Event.seq).limit(100).all()
                for e in rows:
                    last = e.seq
                    yield f"id: {e.seq}\nevent: {e.type}\ndata: {json.dumps(ser(e, 'id', 'seq', 'type', 'payload', 'created_at'), ensure_ascii=False)}\n\n"
            finally:
                db.close()
            yield ": keepalive\n\n"
            await asyncio.sleep(2)
    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@router.get("/projects/{project_id}/decisions")
def list_decisions(ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    users = {u.id: u.full_name for u in db.query(User)}
    return [ser(d, actor_name=users.get(d.actor_id)) for d in db.query(Decision).filter_by(project_id=ctx.project.id).order_by(Decision.created_at.desc())]


@router.get("/notifications")
def notifications(unread: bool = False, auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    q = db.query(Notification).filter_by(user_id=auth.user.id)
    if unread:
        q = q.filter(Notification.read_at.is_(None))
    return [ser(n) for n in q.order_by(Notification.created_at.desc()).limit(200)]


@router.post("/notifications/{nid}/read")
def read_notification(nid: uuid.UUID, auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    from ..models import utcnow
    n = db.get(Notification, nid)
    if not n or n.user_id != auth.user.id:
        raise NotFound()
    n.read_at = utcnow()
    db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ kết nối & inbox
@router.get("/projects/{project_id}/connectors")
def get_connectors(ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    states = [ser(s, "connector", "status", "cursor", "last_sync_at", "last_error") for s in db.query(ConnectorState).filter_by(project_id=ctx.project.id)]
    ob = dict(db.query(Outbox.status, func.count()).filter_by(project_id=ctx.project.id).group_by(Outbox.status).all())
    fails = [ser(o, "id", "consumer", "status", "attempts", "last_error", "next_attempt_at")
             for o in db.query(Outbox).filter(Outbox.project_id == ctx.project.id, Outbox.status.in_(("failed", "conflict"))).limit(50)]
    return {"connectors": states, "outbox": ob, "problems": fails}


@router.post("/projects/{project_id}/connectors/sync")
def sync(ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("connector.sync")
    from ..config import get_settings
    out = {"outbox": connectors.process_outbox(db)}
    client = connectors.drive_client()
    folder = get_settings().drive_input_folder_id or ctx.project.drive_folder_id
    if client and folder:
        out["drive_input"] = connectors.sync_drive_input(db, ctx.user.id, ctx.project, client, folder)
    else:
        out["drive_input"] = "not_configured"
    db.commit()
    return out


@router.post("/projects/{project_id}/connectors/test")
def test_connectors(ctx: ProjectCtx = Depends(member_ctx)):
    ctx.require("connector.sync")
    res = {}
    gm = connectors.git_mirror()
    try:
        gm.ensure()
        res["git"] = {"ok": True, "remote": bool(gm.remote), "branch": gm.branch}
    except Exception as exc:
        res["git"] = {"ok": False, "error": str(exc)[:200]}
    res["drive"] = {"ok": connectors.drive_client() is not None, "note": "cần service account + thư mục input/output"}
    return res


@router.get("/projects/{project_id}/inbox")
def inbox(ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    return [ser(i) for i in db.query(InboxItem).filter_by(project_id=ctx.project.id).order_by(InboxItem.created_at.desc())]


class InboxPatch(BaseModel):
    status: str


@router.patch("/projects/{project_id}/inbox/{iid}")
def patch_inbox(iid: uuid.UUID, body: InboxPatch, ctx: ProjectCtx = Depends(member_ctx), db: Session = Depends(get_db)):
    ctx.require("connector.sync")
    i = db.get(InboxItem, iid)
    if not i or i.project_id != ctx.project.id:
        raise NotFound()
    i.status = body.status
    audit(db, actor_id=ctx.user.id, action="inbox.update", project_id=ctx.project.id, target_type="inbox", target_id=i.id,
          after={"status": body.status})
    db.commit()
    return ser(i)


@router.get("/directory/users")
def user_directory(auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    """Danh bạ nội bộ tối thiểu (tên, email) để chủ nhiệm thêm thành viên dự án. Không trả vai trò hệ thống."""
    from ..models import User
    return [{"id": str(u.id), "full_name": u.full_name, "email": u.email}
            for u in db.query(User).filter_by(is_active=True).order_by(User.full_name)]
