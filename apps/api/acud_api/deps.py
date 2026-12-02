"""Dependency xác thực, CSRF, rate limit, ngữ cảnh dự án."""
from __future__ import annotations

import hashlib
import secrets
import threading
import time
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass
from datetime import timedelta

from fastapi import Depends, Header, Request
from sqlalchemy.orm import Session

from .config import get_settings
from .db import get_db
from .errors import Forbidden, NotFound
from .models import Membership, Project, User, UserSession, utcnow
from .rbac import allowed

COOKIE = "acud_session"
CSRF_COOKIE = "acud_csrf"
SAFE = {"GET", "HEAD", "OPTIONS"}


def token_hash(tok: str) -> str:
    return hashlib.sha256(tok.encode()).hexdigest()


def create_session(db: Session, user: User, request: Request) -> tuple[str, str]:
    tok = secrets.token_urlsafe(32)
    csrf = secrets.token_urlsafe(24)
    db.add(UserSession(id=token_hash(tok), user_id=user.id, csrf_token=csrf,
                       expires_at=utcnow() + timedelta(hours=get_settings().session_hours),
                       ip=(request.client.host if request.client else None),
                       user_agent=(request.headers.get("user-agent") or "")[:300]))
    return tok, csrf


class RateLimiter:
    def __init__(self):
        self._hits: dict = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_s: float = 60.0) -> bool:
        now = time.monotonic()
        with self._lock:
            q = self._hits[key]
            while q and now - q[0] > window_s:
                q.popleft()
            if len(q) >= limit:
                return False
            q.append(now)
            return True


login_limiter = RateLimiter()


@dataclass
class Auth:
    user: User
    session: UserSession


def current_auth(request: Request, db: Session = Depends(get_db),
                 x_csrf_token: str | None = Header(default=None)) -> Auth:
    tok = request.cookies.get(COOKIE)
    if not tok:
        raise _unauth()
    sess = db.get(UserSession, token_hash(tok))
    if not sess or sess.expires_at < utcnow():
        raise _unauth()
    user = db.get(User, sess.user_id)
    if not user or not user.is_active:
        raise _unauth()
    if request.method not in SAFE:
        if not x_csrf_token or not secrets.compare_digest(x_csrf_token, sess.csrf_token):
            raise Forbidden("Thiếu hoặc sai CSRF token")
    return Auth(user=user, session=sess)


def _unauth():
    from fastapi import HTTPException
    return HTTPException(401, "Chưa đăng nhập hoặc phiên đã hết hạn")


def require_system(*roles):
    def dep(auth: Auth = Depends(current_auth)) -> Auth:
        if auth.user.system_role not in roles:
            raise Forbidden()
        return auth
    return dep


@dataclass
class ProjectCtx:
    project: Project
    user: User
    role: str | None  # vai trò trong dự án

    def can(self, perm: str) -> bool:
        return allowed(self.role, self.user.system_role, perm)

    def require(self, perm: str) -> None:
        if not self.can(perm):
            raise Forbidden(f"Không có quyền: {perm}")


def project_ctx(project_id: uuid.UUID, auth: Auth = Depends(current_auth), db: Session = Depends(get_db)) -> ProjectCtx:
    p = db.get(Project, project_id)
    if p is None:
        raise NotFound("Không tìm thấy dự án")
    m = db.query(Membership).filter_by(project_id=p.id, user_id=auth.user.id).one_or_none()
    ctx = ProjectCtx(project=p, user=auth.user, role=m.role_code if m else None)
    if m is None and auth.user.system_role != "company_admin":
        # Không tiết lộ sự tồn tại của dự án cho người ngoài.
        raise NotFound("Không tìm thấy dự án")
    return ctx


def member_ctx(ctx: ProjectCtx = Depends(project_ctx)) -> ProjectCtx:
    """Đọc NỘI DUNG dự án: bắt buộc là thành viên."""
    if ctx.role is None:
        raise Forbidden("Chỉ thành viên dự án được đọc nội dung hồ sơ")
    return ctx
