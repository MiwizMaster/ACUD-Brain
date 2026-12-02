from fastapi import APIRouter, Depends, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..audit import audit
from ..config import get_settings
from ..db import get_db
from ..deps import COOKIE, CSRF_COOKIE, Auth, create_session, current_auth, login_limiter
from ..errors import Forbidden
from ..models import Membership, Project, User, utcnow
from ..passwords import verify_password
from ..serial import ser

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginIn(BaseModel):
    email: str
    password: str


def _set_cookies(resp: Response, tok: str, csrf: str):
    s = get_settings()
    resp.set_cookie(COOKIE, tok, httponly=True, secure=s.cookie_secure, samesite="lax", path="/",
                    max_age=s.session_hours * 3600)
    resp.set_cookie(CSRF_COOKIE, csrf, httponly=False, secure=s.cookie_secure, samesite="lax", path="/",
                    max_age=s.session_hours * 3600)


@router.post("/login")
def login(body: LoginIn, request: Request, response: Response, db: Session = Depends(get_db)):
    from datetime import timedelta
    from fastapi import HTTPException
    ip = request.client.host if request.client else "?"
    email = body.email.strip().lower()
    if not login_limiter.hit(f"ip:{ip}", get_settings().login_rate_per_min) or not login_limiter.hit(f"em:{email}", get_settings().login_rate_per_min):
        raise HTTPException(429, "Quá nhiều lần đăng nhập, thử lại sau")
    u = db.query(User).filter_by(email=email).one_or_none()
    if u and u.locked_until and u.locked_until > utcnow():
        raise HTTPException(423, "Tài khoản tạm khoá do đăng nhập sai nhiều lần")
    if not u or not u.is_active or not verify_password(u.password_hash, body.password):
        if u:
            u.failed_logins += 1
            if u.failed_logins >= 5:
                u.locked_until = utcnow() + timedelta(minutes=15)
                u.failed_logins = 0
            db.commit()
        raise HTTPException(401, "Sai email hoặc mật khẩu")
    u.failed_logins = 0
    tok, csrf = create_session(db, u, request)
    audit(db, actor_id=u.id, action="auth.login", detail={"ip": ip})
    db.commit()
    _set_cookies(response, tok, csrf)
    return {"user": ser(u, "id", "email", "full_name", "system_role"), "csrf_token": csrf}


@router.post("/logout")
def logout(response: Response, auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    db.delete(auth.session)
    db.commit()
    response.delete_cookie(COOKIE, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    mems = db.query(Membership, Project).join(Project, Project.id == Membership.project_id).filter(Membership.user_id == auth.user.id).all()
    return {"user": ser(auth.user, "id", "email", "full_name", "system_role"), "csrf_token": auth.session.csrf_token,
            "projects": [{"id": str(p.id), "code": p.code, "name": p.name, "role": m.role_code} for m, p in mems]}
