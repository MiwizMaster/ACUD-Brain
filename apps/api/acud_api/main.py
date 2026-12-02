"""ACUD Brain API — FastAPI. Tất cả endpoint dưới /api/v1; OpenAPI tại /api/v1/openapi.json."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from . import __version__
from .config import get_settings
from .db import SessionLocal
from .routers import admin, auth, dashboard, experts, knowledge, projects, studio

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


class _NoSecrets(logging.Filter):
    def filter(self, record):
        msg = str(record.getMessage()).lower()
        return not any(k in msg for k in ("api_key", "authorization:", "bearer ", "password"))


for h in logging.getLogger().handlers:
    h.addFilter(_NoSecrets())

API = "/api/v1"
app = FastAPI(title="ACUD Brain API", version=__version__, openapi_url=f"{API}/openapi.json", docs_url=f"{API}/docs",
              redoc_url=None, description="ACUD Brain v1.0 — Brain Core (S-Group AI Platform) + ACUD Urban Intelligence")

origins = [o.strip() for o in get_settings().allowed_origins.split(",") if o.strip()]
if origins:
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_credentials=True, allow_methods=["*"], allow_headers=["*"])


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "DENY")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    resp.headers.setdefault("Cache-Control", "no-store")
    return resp


@app.exception_handler(IntegrityError)
async def integrity(request: Request, exc: IntegrityError):
    return JSONResponse(status_code=409, content={"detail": "Xung đột dữ liệu (trùng mã hoặc ràng buộc dự án)"})


for r in (auth.router, admin.router, projects.router, knowledge.router, studio.router, dashboard.router, experts.router):
    app.include_router(r, prefix=API)


@app.get("/healthz")
@app.get(f"{API}/healthz")
def healthz():
    return {"status": "ok", "version": __version__}


@app.get("/readyz")
@app.get(f"{API}/readyz")
def readyz():
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
        rev = db.execute(text("SELECT version_num FROM alembic_version")).scalar()
    except Exception as exc:
        return JSONResponse(status_code=503, content={"status": "not_ready", "error": type(exc).__name__})
    finally:
        db.close()
    return {"status": "ready", "migration": rev}
