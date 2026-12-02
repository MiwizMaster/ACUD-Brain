"""Phân quyền theo dự án, kiểm server-side ở mọi API (SPEC §4)."""
from __future__ import annotations

PROJECT_ROLES = ("project_lead", "specialist", "reviewer", "viewer")
SYSTEM_ROLES = ("system_admin", "company_admin")

ROLE_NAMES = {
    "system_admin": "Quản trị hệ thống (hạ tầng, không mặc nhiên đọc hồ sơ)",
    "company_admin": "Quản trị công ty (dự án, thành viên, ngân sách)",
    "project_lead": "Chủ nhiệm dự án",
    "specialist": "Chuyên gia",
    "reviewer": "Người phản biện",
    "viewer": "Người xem",
}

L, S, R, V = "project_lead", "specialist", "reviewer", "viewer"
PERMS: dict[str, set[str]] = {
    "project.read": {L, S, R, V},
    "project.update": {L},
    "members.manage": {L},
    "outline.edit": {L, S},
    "outline.approve": {L},
    "source.upload": {L, S},
    "source.verify": {L, S},
    "source.classify": {L},
    "evidence.write": {L, S},
    "metric.write": {L, S},
    "gis.write": {L, S},
    "snapshot.lock": {L},
    "snapshot.select": {L},
    "section.write": {L, S},
    "task.run": {L, S},
    "task.control": {L, S},
    "review.write": {L, R},
    "review.respond": {L, S},
    "alternative.write": {L, S},
    "alternative.score": {L, R},
    "decision.approve": {L},
    "release.assemble": {L},
    "release.approve": {L},
    "release.export": {L},
    "budget.manage": {L},
    "connector.sync": {L},
}

# company_admin quản lý dự án/thành viên/ngân sách nhưng KHÔNG đọc nội dung hồ sơ nếu không là thành viên.
COMPANY_ADMIN_PERMS = {"project.meta", "members.manage", "budget.manage", "project.create"}


def allowed(project_role: str | None, system_role: str | None, perm: str) -> bool:
    if system_role == "company_admin" and perm in COMPANY_ADMIN_PERMS:
        return True
    if project_role and project_role in PERMS.get(perm, set()):
        return True
    return False
