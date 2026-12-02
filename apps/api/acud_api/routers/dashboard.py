from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import Auth, current_auth
from ..models import (Budget, ConnectorState, Membership, Notification, OutlineNode, Outbox, Project,
                      ReviewIssue, Task)

router = APIRouter(tags=["dashboard"])


@router.get("/dashboard")
def dashboard(auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    mems = {m.project_id: m.role_code for m in db.query(Membership).filter_by(user_id=auth.user.id)}
    projects = []
    for p in db.query(Project).filter(Project.id.in_(mems or [None])).order_by(Project.created_at.desc()):
        nodes = db.query(OutlineNode).filter_by(project_id=p.id).all()
        req = [n for n in nodes if n.required]
        b = db.get(Budget, p.id)
        blockers = db.query(ReviewIssue).filter(ReviewIssue.project_id == p.id, ReviewIssue.severity == "BLOCKER",
                                                ReviewIssue.status.in_(("OPEN", "RESPONDED", "REOPENED"))).count()
        queue = dict(db.query(Task.status, func.count()).filter_by(project_id=p.id).group_by(Task.status).all())
        sync_problems = db.query(Outbox).filter(Outbox.project_id == p.id, Outbox.status.in_(("failed", "conflict"))).count()
        conn = {c.connector: c.status for c in db.query(ConnectorState).filter_by(project_id=p.id)}
        projects.append({
            "id": str(p.id), "code": p.code, "name": p.name, "role": mems[p.id], "outline_status": p.outline_status, "is_demo": p.is_demo,
            "progress": {"approved": sum(1 for n in req if n.status == "APPROVED"), "required": len(req)},
            "status_counts": {s: sum(1 for n in nodes if n.status == s) for s in
                              ("DRAFT", "IN_REVIEW", "NEEDS_REVISION", "NEEDS_DECISION", "APPROVED", "STALE")},
            "blockers": blockers, "queue": queue,
            "cost": {"limit_usd": float(b.limit_usd), "reserved_usd": float(b.reserved_usd),
                     "spent_estimated_usd": float(b.spent_estimated_usd), "spent_actual_usd": float(b.spent_actual_usd)},
            "sync": {"problems": sync_problems, "connectors": conn},
        })
    unread = db.query(Notification).filter_by(user_id=auth.user.id, read_at=None).count()
    return {"projects": projects, "unread_notifications": unread}


EVENT_LABEL = {
    "APPROVAL_REQUIRED": "Chờ phê duyệt", "APPROVED": "Đã duyệt", "BLOCKER_OPENED": "Lỗi chặn mới", "BUDGET_EXCEEDED": "Vượt ngân sách",
    "DECISION_RECORDED": "Ghi quyết định", "NEEDS_DECISION": "Cần quyết định", "RELEASE_EXPORTED": "Xuất hồ sơ",
    "RELEASE_READY": "Bản ghép sẵn sàng", "REVIEW_READY": "Phản biện xong", "SECTION_APPROVED": "Duyệt mục",
    "SECTION_STALE": "Mục cần cập nhật", "SNAPSHOT_CHANGED": "Snapshot thay đổi", "SOURCE_VERIFIED": "Xác minh nguồn",
    "SYNC_CONFLICT": "Xung đột đồng bộ", "TASK_FAILED": "Tác vụ lỗi",
}


@router.get("/dashboard/overview")
def overview(auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    """Số liệu tổng hợp cho trang Tổng quan. Quản trị thấy số đếm toàn hệ thống (siêu dữ liệu, không nội dung hồ sơ);
    thành viên thấy số của dự án mình tham gia."""
    from datetime import timedelta

    from ..models import (AgentProfile, Chunk, Event, Evidence, ExpertKnowledge, GisLayer, Metric, Release, Source,
                          SourceVersion, Usage, utcnow)
    from ..services import workflow

    admin = auth.user.system_role in ("system_admin", "company_admin")
    member_ids = [m.project_id for m in db.query(Membership).filter_by(user_id=auth.user.id)]
    q = db.query(Project) if admin else db.query(Project).filter(Project.id.in_(member_ids or [None]))
    projects = q.all()
    ids = [p.id for p in projects] or [None]

    def cnt(model, *conds):
        return db.query(func.count()).select_from(model).filter(model.project_id.in_(ids), *conds).scalar() or 0

    nodes = db.query(OutlineNode.status, OutlineNode.required, func.count()).filter(OutlineNode.project_id.in_(ids)).group_by(
        OutlineNode.status, OutlineNode.required).all()
    pipeline = {s: 0 for s in ("DRAFT", "IN_REVIEW", "NEEDS_REVISION", "NEEDS_DECISION", "APPROVED", "STALE")}
    req_total = req_ok = 0
    for st, required, n in nodes:
        pipeline[st] = pipeline.get(st, 0) + n
        if required:
            req_total += n
            req_ok += n if st == "APPROVED" else 0
    tasks = dict(db.query(Task.status, func.count()).filter(Task.project_id.in_(ids)).group_by(Task.status).all())
    since = utcnow() - timedelta(days=13)
    per_day = {str(d): n for d, n in db.query(func.date(Task.created_at), func.count()).filter(
        Task.project_id.in_(ids), Task.created_at >= since).group_by(func.date(Task.created_at)).all()}
    days = [(since + timedelta(days=i)).date().isoformat() for i in range(14)]
    usage = db.query(Usage.provider, func.sum(Usage.cost_usd), func.sum(Usage.input_tokens + Usage.output_tokens), func.count()).filter(
        Usage.project_id.in_(ids)).group_by(Usage.provider).all()
    budgets = db.query(func.sum(Budget.limit_usd), func.sum(Budget.spent_estimated_usd)).filter(Budget.project_id.in_(ids)).one()
    caps = {c["provider"]: c for c in workflow.registry().capabilities()}
    providers = []
    for name, label, role in (("openai", "ChatGPT", "Viết & tổng biên tập"), ("anthropic", "Claude", "Tính toán & phản biện"),
                              ("gemini", "Gemini", "Nguồn chính thức & hình/bảng"), ("perplexity", "Perplexity", "Nghiên cứu & đối chứng")):
        c = caps.get(name, {})
        providers.append({"provider": name, "label": label, "role": role, "live": bool(c.get("configured")),
                          "model": c.get("model") or "", "reason": c.get("reason", "")})
    ev_q = db.query(Event, Project.code).join(Project, Project.id == Event.project_id).filter(Event.project_id.in_(ids))
    activity = [{"time": e.created_at.isoformat(), "project": code, "type": e.type, "label": EVENT_LABEL.get(e.type, e.type)}
                for e, code in ev_q.order_by(Event.seq.desc()).limit(12)]
    blockers = db.query(func.count()).select_from(ReviewIssue).filter(
        ReviewIssue.project_id.in_(ids), ReviewIssue.severity == "BLOCKER",
        ReviewIssue.status.in_(("OPEN", "RESPONDED", "REOPENED"))).scalar() or 0
    return {
        "scope": "system" if admin else "member",
        "demo_projects": sum(1 for p in projects if p.is_demo),
        "kpi": {
            "projects": len(projects), "required_sections": req_total, "approved_sections": req_ok, "blockers": blockers,
            "tasks_running": tasks.get("RUNNING", 0), "tasks_queued": tasks.get("READY", 0) + tasks.get("WAITING_INPUT", 0),
            "tasks_done": tasks.get("SUCCEEDED", 0), "tasks_failed": tasks.get("FAILED", 0),
            "sources": cnt(Source), "source_versions": cnt(SourceVersion), "evidence": cnt(Evidence), "chunks": cnt(Chunk),
            "metrics": cnt(Metric), "gis_layers": cnt(GisLayer), "releases": cnt(Release),
            "experts": db.query(func.count()).select_from(AgentProfile).scalar() or 0,
            "expert_knowledge": db.query(func.count()).select_from(ExpertKnowledge).filter(ExpertKnowledge.status == "approved").scalar() or 0,
            "budget_usd": float(budgets[0] or 0), "spent_estimated_usd": float(budgets[1] or 0),
        },
        "pipeline": pipeline,
        "tasks_per_day": [{"day": d, "n": per_day.get(d, 0)} for d in days],
        "usage": [{"provider": p, "cost_usd": float(c or 0), "tokens": int(t or 0), "calls": n} for p, c, t, n in usage],
        "providers": providers,
        "activity": activity,
        "projects": [{"id": str(p.id), "code": p.code, "name": p.name, "is_demo": p.is_demo, "member": p.id in member_ids}
                     for p in sorted(projects, key=lambda x: x.created_at, reverse=True)][:8],
    }
