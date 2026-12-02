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
            "id": str(p.id), "code": p.code, "name": p.name, "role": mems[p.id], "outline_status": p.outline_status,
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
