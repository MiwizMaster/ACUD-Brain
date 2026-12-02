"""Sự kiện + transactional outbox + thông báo in-app (cùng giao dịch với thay đổi)."""
from __future__ import annotations

from .models import Event, Membership, Notification, Outbox

MIRROR_EVENTS = {"SECTION_APPROVED", "REVIEW_READY", "RELEASE_EXPORTED", "SNAPSHOT_CHANGED", "DECISION_RECORDED"}
NOTIFY = {
    "SOURCE_VERIFIED": ("Nguồn đã xác minh", ("project_lead", "specialist")),
    "SNAPSHOT_CHANGED": ("Snapshot mới được chọn — các mục phụ thuộc cần rà lại", ("project_lead", "specialist", "reviewer")),
    "REVIEW_READY": ("Phiếu phản biện tổng hợp đã sẵn sàng", ("project_lead", "specialist", "reviewer")),
    "BLOCKER_OPENED": ("Có lỗi chặn duyệt (BLOCKER)", ("project_lead", "specialist")),
    "APPROVAL_REQUIRED": ("Mục chờ chủ nhiệm duyệt", ("project_lead",)),
    "NEEDS_DECISION": ("Cần quyết định của chủ nhiệm", ("project_lead",)),
    "APPROVED": ("Mục đã được duyệt", ("project_lead", "specialist", "reviewer")),
    "SECTION_STALE": ("Mục đã duyệt bị đánh dấu STALE", ("project_lead", "specialist")),
    "RELEASE_READY": ("Bản ghép sẵn sàng trình duyệt", ("project_lead",)),
    "BUDGET_EXCEEDED": ("Vượt ngân sách — tác vụ dừng chờ quyết định", ("project_lead",)),
    "TASK_FAILED": ("Tác vụ thất bại", ("project_lead", "specialist")),
    "SYNC_CONFLICT": ("Xung đột đồng bộ Git/Drive — cần đối chiếu", ("project_lead",)),
}


def emit(db, project_id, type_: str, payload: dict | None = None, link: str = "") -> Event:
    ev = Event(project_id=project_id, type=type_, payload=payload or {})
    db.add(ev)
    db.flush()
    if type_ in MIRROR_EVENTS:
        db.add(Outbox(project_id=project_id, event_id=ev.id, consumer="git"))
    if type_ == "RELEASE_EXPORTED":
        db.add(Outbox(project_id=project_id, event_id=ev.id, consumer="drive"))
    if type_ in NOTIFY:
        title, roles = NOTIFY[type_]
        users = [m.user_id for m in db.query(Membership).filter(
            Membership.project_id == project_id, Membership.role_code.in_(roles))]
        body = (payload or {}).get("message", "")
        for uid in set(users):
            db.add(Notification(project_id=project_id, user_id=uid, event_id=ev.id, title=title, body=body, link=link))
    db.flush()
    return ev
