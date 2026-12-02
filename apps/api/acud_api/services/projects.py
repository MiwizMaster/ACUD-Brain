"""Khởi tạo dự án từ profile baseline: đề cương editable + ma trận yêu cầu–sản phẩm + DAG."""
from __future__ import annotations

from datetime import date

from brain_core.dag import CycleError, assert_acyclic
from urban.profiles import LEGAL_NOTE, PROFILES

from ..audit import audit
from ..config import get_settings
from ..errors import Conflict, Unprocessable
from ..models import (Budget, ConnectorState, Dependency, Membership, OutlineNode, Project,
                      Requirement, User)

DECISION_KINDS = {"dinh_huong"}


def create_project(db, actor: User, data: dict) -> Project:
    prof = PROFILES.get(data["profile_code"])
    if not prof:
        raise Unprocessable("Profile không tồn tại")
    if db.query(Project).filter_by(code=data["code"]).first():
        raise Conflict("Mã dự án đã tồn tại")
    p = Project(code=data["code"], name=data["name"], profile_code=prof["code"],
                plan_type=data.get("plan_type", ""), plan_level=data.get("plan_level", ""),
                mode=data.get("mode", "lap_moi"), approved_task_ref=data.get("approved_task_ref", ""),
                map_scale=data.get("map_scale", ""), base_year=data.get("base_year"),
                target_year=data.get("target_year"), legal_date=data.get("legal_date") or date.today(),
                boundary_name=data.get("boundary_name", ""), drive_folder_id=data.get("drive_folder_id", ""),
                git_repo=data.get("git_repo", ""), created_by=actor.id,
                auto_revision_limit=get_settings().auto_revision_rounds)
    db.add(p)
    db.flush()
    nodes = {}
    for i, (code, title, kind, _deps, role) in enumerate(prof["outline"]):
        n = OutlineNode(project_id=p.id, code=code, title=title, kind=kind, order_idx=i, role_code=role,
                        requires_decision=kind in DECISION_KINDS)
        db.add(n)
        nodes[code] = n
    db.flush()
    for code, _t, _k, deps, _r in prof["outline"]:
        for d in deps:
            db.add(Dependency(project_id=p.id, node_id=nodes[code].id, depends_on_id=nodes[d].id))
    for code, group, text, node_code in prof["requirements"]:
        db.add(Requirement(project_id=p.id, code=code, group_name=group, text=text, basis=LEGAL_NOTE,
                           outline_node_id=nodes[node_code].id if node_code in nodes else None))
    db.add(Budget(project_id=p.id, limit_usd=data.get("budget_usd") or get_settings().default_budget_usd))
    members = data.get("members") or []
    lead_set = False
    for m in members:
        db.add(Membership(project_id=p.id, user_id=m["user_id"], role_code=m["role"]))
        lead_set = lead_set or m["role"] == "project_lead"
    if not lead_set and actor.system_role != "system_admin":
        if not any(str(m["user_id"]) == str(actor.id) for m in members):
            db.add(Membership(project_id=p.id, user_id=actor.id, role_code="project_lead"))
    for c in ("git", "drive"):
        db.add(ConnectorState(project_id=p.id, connector=c, status="not_configured"))
    db.flush()
    audit(db, actor_id=actor.id, action="project.create", project_id=p.id, target_type="project",
          target_id=p.id, after={"code": p.code, "profile": p.profile_code})
    return p


def outline_edges(db, project_id) -> list[tuple]:
    return [(d.node_id, d.depends_on_id) for d in db.query(Dependency).filter_by(project_id=project_id)]


def set_dependencies(db, project_id, node_id, depends_on_ids: list) -> None:
    edges = [e for e in outline_edges(db, project_id) if e[0] != node_id] + [(node_id, d) for d in depends_on_ids]
    try:
        assert_acyclic(edges)
    except CycleError as exc:
        raise Unprocessable(str(exc)) from exc
    db.query(Dependency).filter_by(project_id=project_id, node_id=node_id).delete()
    for d in depends_on_ids:
        db.add(Dependency(project_id=project_id, node_id=node_id, depends_on_id=d))
    db.flush()
