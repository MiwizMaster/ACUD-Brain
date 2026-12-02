"""Audit append-only có chuỗi hash. Không ghi token hay nội dung nhạy cảm vào detail."""
from __future__ import annotations

from sqlalchemy import text

from brain_core.hashing import sha256_json

from .models import Audit, utcnow


def audit(db, *, actor_id=None, actor_label="", action: str, project_id=None, target_type=None,
          target_id=None, before=None, after=None, detail=None) -> None:
    db.execute(text("SELECT pg_advisory_xact_lock(778899)"))  # tuần tự hoá chuỗi hash
    prev = db.execute(text("SELECT row_hash FROM audit ORDER BY id DESC LIMIT 1")).scalar()
    now = utcnow()
    before_hash = sha256_json(before) if before is not None else None
    after_hash = sha256_json(after) if after is not None else None
    body = {"ts": now.isoformat(), "actor": str(actor_id) if actor_id else None, "action": action,
            "project": str(project_id) if project_id else None, "target": [target_type, str(target_id) if target_id else None],
            "before": before_hash, "after": after_hash, "detail": detail or {}, "prev": prev}
    db.add(Audit(ts=now, actor_id=actor_id, actor_label=actor_label, action=action, project_id=project_id,
                 target_type=target_type, target_id=str(target_id) if target_id else None,
                 before_hash=before_hash, after_hash=after_hash, detail=detail or {}, prev_hash=prev,
                 row_hash=sha256_json(body)))
    db.flush()


def verify_chain(db) -> dict:
    rows = db.query(Audit).order_by(Audit.id).all()
    prev = None
    for r in rows:
        if r.prev_hash != prev:
            return {"ok": False, "broken_at": r.id}
        prev = r.row_hash
    return {"ok": True, "rows": len(rows)}
