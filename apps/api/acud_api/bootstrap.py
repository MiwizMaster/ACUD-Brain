"""Nạp dữ liệu nền (vai trò, profile, agent) — idempotent. Tạo admin chỉ một lần."""
from __future__ import annotations

from urban.profiles import PROFILES
from urban.roles import all_roles

from .audit import audit
from .models import AgentProfile, Profile, Role, User
from .passwords import hash_password
from .rbac import ROLE_NAMES, SYSTEM_ROLES


def seed(db) -> None:
    for code, name in ROLE_NAMES.items():
        r = db.get(Role, code) or Role(code=code, name_vi=name, scope="system" if code in SYSTEM_ROLES else "project")
        r.name_vi = name
        db.merge(r)
    for p in PROFILES.values():
        from pathlib import Path
        db.merge(Profile(code=p["code"], name=p["name"], version=p["version"],
                         template={"outline": p["outline"], "requirements": p["requirements"]}))
    for r in all_roles():
        a = db.query(AgentProfile).filter_by(code=r["code"]).one_or_none()
        if a is None:
            db.add(AgentProfile(code=r["code"], name=r["name"], kind=r["kind"], about_md=r["about_md"],
                                provider=r["default_provider"]))
        elif a.version == 1 and a.approved_by is None:  # chưa ai sửa: cập nhật theo phiên bản mã nguồn mới
            a.name, a.about_md = r["name"], r["about_md"]
    db.flush()


def bootstrap_admin(db, email: str, full_name: str, password: str) -> User:
    if db.query(User).filter_by(system_role="system_admin").first():
        raise RuntimeError("Đã có system_admin — bootstrap chỉ chạy một lần")
    u = User(email=email.strip().lower(), full_name=full_name, password_hash=hash_password(password), system_role="system_admin")
    db.add(u)
    db.flush()
    audit(db, actor_id=u.id, action="bootstrap.admin", target_type="user", target_id=u.id, after={"email": u.email})
    return u
