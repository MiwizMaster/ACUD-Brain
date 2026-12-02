"""Chuyên gia AI: danh sách vai trò theo nhóm, hồ sơ vai trò, tri thức học từ chuyên gia thực tế."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from brain_core.security import check_upload
from urban.roles import ROLE_GROUPS, role_group

from ..audit import audit
from ..config import get_settings
from ..db import get_db
from ..deps import Auth, current_auth, require_system
from ..errors import NotFound, Unprocessable
from ..models import AgentProfile, ExpertKnowledge, User, utcnow
from ..parsing import parse
from ..serial import ser
from ..services.experts import KINDS, flags_for, role_prompt

router = APIRouter(prefix="/experts", tags=["experts"])
ANY_ADMIN = require_system("system_admin", "company_admin")


def _summary(a: AgentProfile) -> str:
    for line in a.about_md.splitlines():
        if line.startswith("**Năng lực:**"):
            return line.replace("**Năng lực:**", "").strip()
    return a.name.split("–", 1)[-1].strip()


def _item(db, it: ExpertKnowledge) -> dict:
    names = {u.id: u.full_name for u in db.query(User).filter(User.id.in_([x for x in (it.created_by, it.approved_by) if x] or [None]))}
    return ser(it, "id", "role_code", "kind", "title", "content", "source_person", "source_note", "status", "is_demo",
               "created_at", "approved_at", kind_label=KINDS.get(it.kind, it.kind), flags=flags_for(it.content),
               created_by_name=names.get(it.created_by, ""), approved_by_name=names.get(it.approved_by, ""))


@router.get("")
def list_experts(auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    counts: dict = {}
    for code, status, n in db.query(ExpertKnowledge.role_code, ExpertKnowledge.status, func.count()).group_by(
            ExpertKnowledge.role_code, ExpertKnowledge.status):
        counts.setdefault(code, {})[status] = n
    agents = []
    for a in db.query(AgentProfile).order_by(AgentProfile.kind, AgentProfile.name):
        c = counts.get(a.code, {})
        agents.append(ser(a, "id", "code", "name", "kind", "version", "provider", "model", "updated_at", group=role_group(a.code),
                          summary=_summary(a), knowledge={"approved": c.get("approved", 0), "proposed": c.get("proposed", 0)}))
    return {"groups": [{"code": g, "name": n} for g, n, _ in ROLE_GROUPS], "kinds": KINDS, "agents": agents}


@router.get("/{code}")
def get_expert(code: str, auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    a = db.query(AgentProfile).filter_by(code=code).one_or_none()
    if not a:
        raise NotFound()
    items = db.query(ExpertKnowledge).filter_by(role_code=code).order_by(ExpertKnowledge.created_at.desc()).all()
    return {**ser(a, "id", "code", "name", "kind", "about_md", "version", "provider", "model", "updated_at"),
            "group": role_group(code), "summary": _summary(a), "knowledge": [_item(db, i) for i in items]}


@router.get("/{code}/prompt-preview")
def prompt_preview(code: str, auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    if not db.query(AgentProfile).filter_by(code=code).one_or_none():
        raise NotFound()
    return {"text": role_prompt(db, code)}


class KnowledgeIn(BaseModel):
    kind: str
    title: str = Field(min_length=3, max_length=300)
    content: str = Field(min_length=10, max_length=20000)
    source_person: str = Field(default="", max_length=200)
    source_note: str = Field(default="", max_length=500)


def _add(db, auth: Auth, code: str, body: KnowledgeIn) -> ExpertKnowledge:
    if not db.query(AgentProfile).filter_by(code=code).one_or_none():
        raise NotFound()
    if body.kind not in KINDS:
        raise Unprocessable("Loại tri thức không hợp lệ")
    it = ExpertKnowledge(role_code=code, kind=body.kind, title=body.title.strip(), content=body.content.strip(),
                         source_person=body.source_person.strip(), source_note=body.source_note.strip(), created_by=auth.user.id)
    db.add(it)
    db.flush()
    audit(db, actor_id=auth.user.id, action="expert_knowledge.propose", target_type="expert_knowledge", target_id=it.id,
          after={"role": code, "kind": body.kind, "title": it.title, "flags": flags_for(it.content)})
    return it


@router.post("/{code}/knowledge")
def propose(code: str, body: KnowledgeIn, auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    it = _add(db, auth, code, body)
    db.commit()
    return _item(db, it)


@router.post("/{code}/knowledge/upload")
async def propose_from_file(code: str, file: UploadFile = File(...), kind: str = Form("vi_du"), title: str = Form(""),
                            source_person: str = Form(""), source_note: str = Form(""),
                            auth: Auth = Depends(current_auth), db: Session = Depends(get_db)):
    data = await file.read()
    ext = check_upload(file.filename or "tep.txt", data, max_bytes=min(get_settings().max_upload_mb, 20) * 2**20)
    res = parse(ext, data)
    text = "\n\n".join(t for _loc, t in res.paragraphs) or "\n".join(str(r) for _loc, r in res.rows)
    if not text.strip():
        raise Unprocessable("Không đọc được chữ trong tệp (PDF scan cần OCR; CAD/ảnh không hỗ trợ)")
    body = KnowledgeIn(kind=kind, title=(title or Path(file.filename or "Tài liệu mẫu").stem)[:300],
                       content=text[:20000], source_person=source_person, source_note=(source_note or f"Từ tệp {file.filename}")[:500])
    it = _add(db, auth, code, body)
    db.commit()
    return {**_item(db, it), "truncated": len(text) > 20000}


class Decision(BaseModel):
    status: str  # approved | retired | proposed


@router.post("/knowledge/{item_id}/status")
def set_status(item_id: str, body: Decision, auth: Auth = Depends(ANY_ADMIN), db: Session = Depends(get_db)):
    it = db.get(ExpertKnowledge, item_id)
    if not it:
        raise NotFound()
    if body.status not in ("approved", "retired", "proposed"):
        raise Unprocessable("Trạng thái không hợp lệ")
    self_approved = body.status == "approved" and it.created_by == auth.user.id
    before = it.status
    it.status = body.status
    if body.status == "approved":
        it.approved_by, it.approved_at = auth.user.id, utcnow()
    audit(db, actor_id=auth.user.id, action=f"expert_knowledge.{body.status}", target_type="expert_knowledge", target_id=it.id,
          before={"status": before}, after={"status": it.status, "self_approved": self_approved})
    db.commit()
    return _item(db, it)
