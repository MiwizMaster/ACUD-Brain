from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal


def _v(x):
    if isinstance(x, (uuid.UUID,)):
        return str(x)
    if isinstance(x, (datetime, date)):
        return x.isoformat()
    if isinstance(x, Decimal):
        return float(x) if x == x.to_integral_value() or abs(x) < Decimal("1e15") else str(x)
    if isinstance(x, list):
        return [_v(i) for i in x]
    if isinstance(x, dict):
        return {k: _v(v) for k, v in x.items()}
    return x


def ser(obj, *fields, **extra) -> dict:
    if obj is None:
        return None
    if not fields:
        fields = [c.key for c in obj.__table__.columns if c.key not in ("password_hash", "geom", "embedding", "tsv")]
    d = {f: _v(getattr(obj, f)) for f in fields}
    d.update({k: _v(v) for k, v in extra.items()})
    return d


def page(items, total, limit, offset):
    return {"items": items, "total": total, "limit": limit, "offset": offset}
