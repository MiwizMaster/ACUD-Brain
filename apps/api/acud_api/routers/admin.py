"""Quản trị: người dùng, model mapping, kết nối, sức khoẻ hệ thống, audit (siêu dữ liệu)."""
import os
import shutil
import time
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from ..audit import audit, verify_chain
from ..config import get_settings
from ..db import get_db
from ..deps import Auth, current_auth, require_system
from ..errors import Conflict, NotFound, Unprocessable
from ..models import AgentProfile, Audit, Outbox, StageMapping, Task, User
from ..passwords import hash_password
from ..serial import ser
from ..services import workflow

router = APIRouter(prefix="/admin", tags=["admin"])
ADMIN = require_system("system_admin")
ANY_ADMIN = require_system("system_admin", "company_admin")


class UserIn(BaseModel):
    email: str
    full_name: str
    password: str = Field(min_length=12)
    system_role: str | None = None


class UserPatch(BaseModel):
    full_name: str | None = None
    is_active: bool | None = None
    system_role: str | None = None
    password: str | None = None


@router.get("/users")
def list_users(auth: Auth = Depends(ANY_ADMIN), db: Session = Depends(get_db)):
    return [ser(u, "id", "email", "full_name", "system_role", "is_active", "created_at") for u in db.query(User).order_by(User.email)]


@router.post("/users")
def create_user(body: UserIn, auth: Auth = Depends(ANY_ADMIN), db: Session = Depends(get_db)):
    if body.system_role not in (None, "system_admin", "company_admin"):
        raise Unprocessable("system_role không hợp lệ")
    if body.system_role == "system_admin" and auth.user.system_role != "system_admin":
        raise Unprocessable("Chỉ system_admin tạo được system_admin")
    email = body.email.strip().lower()
    if db.query(User).filter_by(email=email).first():
        raise Conflict("Email đã tồn tại")
    try:
        ph = hash_password(body.password)
    except ValueError as exc:
        raise Unprocessable(str(exc)) from exc
    u = User(email=email, full_name=body.full_name, password_hash=ph, system_role=body.system_role)
    db.add(u)
    db.flush()
    audit(db, actor_id=auth.user.id, action="user.create", target_type="user", target_id=u.id, after={"email": email, "role": body.system_role})
    db.commit()
    return ser(u, "id", "email", "full_name", "system_role", "is_active")


@router.patch("/users/{uid}")
def patch_user(uid: str, body: UserPatch, auth: Auth = Depends(ANY_ADMIN), db: Session = Depends(get_db)):
    u = db.get(User, uid)
    if not u:
        raise NotFound()
    if body.full_name is not None:
        u.full_name = body.full_name
    if body.is_active is not None:
        u.is_active = body.is_active
    if body.system_role is not None:
        if auth.user.system_role != "system_admin":
            raise Unprocessable("Chỉ system_admin đổi vai trò hệ thống")
        u.system_role = body.system_role or None
    if body.password:
        u.password_hash = hash_password(body.password)
    audit(db, actor_id=auth.user.id, action="user.update", target_type="user", target_id=u.id,
          detail={"fields": [k for k, v in body.model_dump().items() if v is not None and k != "password"]})
    db.commit()
    return ser(u, "id", "email", "full_name", "system_role", "is_active")


@router.get("/providers")
def providers(auth: Auth = Depends(ANY_ADMIN)):
    caps = workflow.registry().capabilities()
    return {"providers": caps, "note": "Không hiển thị API key. Key cấu hình qua env/vault trên máy chủ."}


class MappingIn(BaseModel):
    stage: str
    provider: str
    allow_fallback_to: str | None = None


@router.get("/stage-mappings")
def get_mappings(auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    rows = {m.stage: m for m in db.query(StageMapping)}
    out = []
    for stage in workflow.PROMPTS:
        if stage == "chat":
            pass
        m = rows.get(stage)
        out.append({"stage": stage, "provider": m.provider if m else workflow.provider_for_stage(db, stage),
                    "explicit": bool(m), "default_persona": workflow.STAGE_PERSONA.get(stage),
                    "allow_fallback_to": m.allow_fallback_to if m else None})
    return out


@router.put("/stage-mappings")
def put_mapping(body: MappingIn, auth: Auth = Depends(ADMIN), db: Session = Depends(get_db)):
    if body.stage not in workflow.PROMPTS:
        raise Unprocessable("Công đoạn không hợp lệ")
    valid = {"openai", "anthropic", "gemini", "perplexity"} | {f"mock:{p}" for p in ("openai", "anthropic", "gemini", "perplexity")}
    if body.provider not in valid:
        raise Unprocessable("Provider không hợp lệ")
    m = db.get(StageMapping, body.stage) or StageMapping(stage=body.stage, provider=body.provider)
    before = {"provider": m.provider}
    m.provider = body.provider
    m.allow_fallback_to = body.allow_fallback_to
    db.merge(m)
    audit(db, actor_id=auth.user.id, action="admin.stage_mapping", target_type="stage", target_id=body.stage,
          before=before, after={"provider": body.provider})
    db.commit()
    return {"ok": True}


@router.get("/agents")
def agents(auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    return [ser(a, "id", "code", "name", "kind", "about_md", "version", "provider", "model", "approved_by", "updated_at")
            for a in db.query(AgentProfile).order_by(AgentProfile.kind, AgentProfile.code)]


class AgentPatch(BaseModel):
    about_md: str


@router.patch("/agents/{code}")
def patch_agent(code: str, body: AgentPatch, auth: Auth = Depends(ANY_ADMIN), db: Session = Depends(get_db)):
    a = db.query(AgentProfile).filter_by(code=code).one_or_none()
    if not a:
        raise NotFound()
    before = {"v": a.version}
    a.about_md = body.about_md
    a.version += 1
    a.approved_by = auth.user.id
    audit(db, actor_id=auth.user.id, action="agent.update", target_type="agent_profile", target_id=a.id,
          before=before, after={"v": a.version})
    db.commit()
    return ser(a, "code", "version")


@router.get("/audit")
def audit_log(limit: int = 200, auth: Auth = Depends(ADMIN), db: Session = Depends(get_db)):
    rows = db.query(Audit).order_by(Audit.id.desc()).limit(min(limit, 1000)).all()
    # system_admin xem siêu dữ liệu (ai, làm gì, lúc nào) — không xem nội dung hồ sơ.
    return {"chain": verify_chain(db), "items": [ser(r, "id", "ts", "actor_id", "action", "project_id", "target_type",
                                                     "target_id", "before_hash", "after_hash", "row_hash") for r in rows]}


def _backup_age_hours() -> float | None:
    d = Path(os.environ.get("ACUD_BACKUP_DIR", "/var/lib/acud/backups"))
    if not d.exists():
        return None
    files = sorted(d.glob("acud-backup-*"), key=lambda p: p.stat().st_mtime)
    if not files:
        return None
    return round((time.time() - files[-1].stat().st_mtime) / 3600, 1)


@router.get("/health")
def health(auth: Auth = Depends(ANY_ADMIN), db: Session = Depends(get_db)):
    s = get_settings()
    queue = dict(db.query(Task.status, func.count()).group_by(Task.status).all())
    outbox = dict(db.query(Outbox.status, func.count()).group_by(Outbox.status).all())
    du = shutil.disk_usage(s.data_dir if os.path.exists(s.data_dir) else "/")
    failed_recent = db.execute(text("SELECT count(*) FROM tasks WHERE status='FAILED' AND finished_at > now() - interval '24 hours'")).scalar()
    return {"time": datetime.now(timezone.utc).isoformat(), "queue": queue, "outbox": outbox,
            "provider_failures_24h": failed_recent, "disk": {"total_gb": round(du.total / 2**30, 1), "free_gb": round(du.free / 2**30, 1)},
            "backup_age_hours": _backup_age_hours(), "audit_chain": verify_chain(db),
            "env": s.env, "sandbox_mode": s.sandbox_mode}
