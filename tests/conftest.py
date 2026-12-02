"""Kiểm thử chạy trên PostgreSQL thật (PostGIS + pgvector). Đặt ACUD_TEST_DATABASE_URL hoặc dùng mặc định
postgresql+psycopg://postgres:devpass@127.0.0.1:55432 (container dev). Mỗi phiên tạo DB mới, chạy migration."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = os.environ.get("ACUD_TEST_DATABASE_URL", "postgresql+psycopg://postgres:devpass@127.0.0.1:55432")
DB_NAME = f"acud_test_{uuid.uuid4().hex[:8]}"
TMP = Path(tempfile.mkdtemp(prefix="acud-test-"))

os.environ.update({
    "ACUD_DATABASE_URL": f"{BASE_URL}/{DB_NAME}", "ACUD_DATA_DIR": str(TMP / "data"), "ACUD_EXPORT_DIR": str(TMP / "exports"),
    "ACUD_GIT_MIRROR_DIR": str(TMP / "git-mirror"), "ACUD_COOKIE_SECURE": "false", "ACUD_SANDBOX_MODE": "inline",
    "ACUD_LOGIN_RATE_PER_MIN": "1000", "ACUD_ENV": "test", "ACUD_LEASE_SECONDS": "120",
})
for k in ("ACUD_OPENAI_API_KEY", "ACUD_ANTHROPIC_API_KEY", "ACUD_GEMINI_API_KEY", "ACUD_PERPLEXITY_API_KEY"):
    os.environ.pop(k, None)

ACCEPTANCE: list = []


def pytest_sessionstart(session):
    import psycopg
    admin_url = BASE_URL.replace("postgresql+psycopg://", "postgresql://") + "/postgres"
    with psycopg.connect(admin_url, autocommit=True) as c:
        c.execute(f'CREATE DATABASE "{DB_NAME}"')
    env = {**os.environ}
    r = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], cwd=ROOT, env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    from acud_api.bootstrap import seed
    from acud_api.db import session_scope
    with session_scope() as db:
        seed(db)


def pytest_sessionfinish(session, exitstatus):
    from acud_api.db import reset_engine
    reset_engine()
    out = os.environ.get("ACUD_ACCEPTANCE_JSON")
    if out and ACCEPTANCE:
        Path(out).write_text(json.dumps(ACCEPTANCE, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    if not os.environ.get("ACUD_KEEP_TEST_DB"):
        import psycopg
        admin_url = BASE_URL.replace("postgresql+psycopg://", "postgresql://") + "/postgres"
        with psycopg.connect(admin_url, autocommit=True) as c:
            c.execute(f'DROP DATABASE IF EXISTS "{DB_NAME}" WITH (FORCE)')


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    case = getattr(item, "_acceptance", None)
    if case is not None and rep.when == "call":
        case["result"] = "PASS" if rep.passed else ("SKIP" if rep.skipped else "FAIL")
        if rep.failed:
            case["log"] = (case.get("log") or "") + "\n" + str(rep.longrepr)[-1500:]
        ACCEPTANCE.append(case)
    elif case is not None and rep.when == "setup" and rep.skipped:
        case["result"] = "SKIP"
        case["actual"] = str(rep.longrepr[-1]) if isinstance(rep.longrepr, tuple) else str(rep.longrepr)
        ACCEPTANCE.append(case)


@pytest.fixture
def acc(request):
    """Ghi nhận ca nghiệm thu: acc(no, title, input, expected); gán acc.actual / acc.log trong test."""
    class Case(dict):
        def __call__(self, no, title, input_, expected):
            self.update({"no": no, "title": title, "input": input_, "expected": expected, "actual": "", "log": ""})
            request.node._acceptance = self
            return self

        def set(self, actual, log=""):
            self["actual"] = actual
            self["log"] = log
    return Case()


@pytest.fixture(autouse=True)
def _mock_registry():
    from brain_core.providers import build_registry
    from acud_api.services import workflow
    workflow.set_registry(build_registry({}))
    yield


class Api:
    """Client có cookie phiên + CSRF như trình duyệt."""

    def __init__(self, app):
        from fastapi.testclient import TestClient
        self.c = TestClient(app)
        self.csrf = None
        self.user = None

    def login(self, email, password):
        r = self.c.post("/api/v1/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        self.csrf = r.json()["csrf_token"]
        self.user = r.json()["user"]
        return self

    def _h(self, extra=None):
        h = {"X-CSRF-Token": self.csrf} if self.csrf else {}
        h.update(extra or {})
        return h

    def get(self, path, **kw):
        return self.c.get("/api/v1" + path, **kw)

    def post(self, path, json=None, headers=None, **kw):
        return self.c.post("/api/v1" + path, json=json, headers=self._h(headers), **kw)

    def patch(self, path, json=None, headers=None):
        return self.c.patch("/api/v1" + path, json=json, headers=self._h(headers))

    def put(self, path, json=None, headers=None, **kw):
        return self.c.put("/api/v1" + path, json=json, headers=self._h(headers), **kw)

    def ok(self, r, code=200):
        assert r.status_code == code, f"{r.status_code}: {r.text}"
        return r.json()


PW = "MatKhau-ThuNghiem-2026"


@pytest.fixture(scope="session")
def app():
    from acud_api.main import app as _app
    return _app


def make_user(email_prefix, system_role=None):
    from acud_api.db import session_scope
    from acud_api.models import User
    from acud_api.passwords import hash_password
    email = f"{email_prefix}-{uuid.uuid4().hex[:6]}@acud.test"
    with session_scope() as db:
        u = User(email=email, full_name=email_prefix, password_hash=hash_password(PW), system_role=system_role)
        db.add(u)
        db.flush()
        uid = str(u.id)
    return email, uid


@pytest.fixture
def team(app):
    """Một nhóm dự án đầy đủ vai trò + người ngoài."""
    t = {}
    for name, role in (("cadmin", "company_admin"), ("lead", None), ("spec", None), ("rev", None), ("viewer", None),
                       ("outsider", None), ("sysadmin", "system_admin")):
        email, uid = make_user(name, role)
        t[name] = {"email": email, "id": uid, "api": Api(app).login(email, PW)}
    return t


def new_project(team, code=None, profile="DO_AN_QUY_HOACH", legal_date="2026-12-02", boundary_name="DEMO-RANH-A"):
    code = code or f"P{uuid.uuid4().hex[:6].upper()}"
    a = team["cadmin"]["api"]
    p = a.ok(a.post("/projects", json={
        "code": code, "name": f"Đồ án thử nghiệm {code} (dữ liệu giả lập)", "profile_code": profile,
        "legal_date": legal_date, "boundary_name": boundary_name, "base_year": 2025, "target_year": 2040,
        "members": [{"user_id": team["lead"]["id"], "role": "project_lead"},
                    {"user_id": team["spec"]["id"], "role": "specialist"},
                    {"user_id": team["rev"]["id"], "role": "reviewer"},
                    {"user_id": team["viewer"]["id"], "role": "viewer"}]}))
    return p


FIX = Path(__file__).parent / "fixtures"


def upload(api, pid, path, **form):
    with open(path, "rb") as f:
        r = api.c.post(f"/api/v1/projects/{pid}/sources/upload", files={"file": (Path(path).name, f.read())},
                       data={k: str(v) for k, v in form.items()}, headers=api._h())
    return r


def seed_wastewater(team, pid, official_boundary=True):
    """Ranh + nguồn giả lập + xác minh + snapshot. Trả về dict id."""
    lead, spec = team["lead"]["api"], team["spec"]["api"]
    gj = json.loads((FIX / "ranh-demo-a.geojson").read_text(encoding="utf-8"))
    b = lead.ok(lead.post(f"/projects/{pid}/gis/boundaries", json={"name": "DEMO-RANH-A", "version": "v1", "geojson": gj,
                                                                   "set_official": official_boundary}))
    sv = spec.ok(upload(spec, pid, FIX / "so-van-hanh-gia-lap.csv", title="Sổ vận hành minh hoạ (giả lập)",
                        doc_type="thong_ke", classification="internal"))
    spec.ok(spec.post(f"/projects/{pid}/source-versions/{sv['id']}/verify", json={"decision": "verified"}))
    for e in spec.ok(spec.get(f"/projects/{pid}/evidence")):
        spec.ok(spec.post(f"/projects/{pid}/evidence/{e['id']}/verify", json={}))
    for m in spec.ok(spec.get(f"/projects/{pid}/metrics")):
        spec.ok(spec.post(f"/projects/{pid}/metrics/{m['id']}/verify", json={}))
    snap = lead.ok(lead.post(f"/projects/{pid}/snapshots/lock", json={"note": "SNAP thử nghiệm"}))
    return {"boundary": b, "source_version": sv, "snapshot": snap["snapshot"]}


def node_by_code(api, pid, code):
    return next(n for n in api.ok(api.get(f"/projects/{pid}/outline"))["nodes"] if n["code"] == code)


def run_tasks():
    from acud_api.services.workflow import run_available
    return run_available(500)


@pytest.fixture(autouse=True)
def _no_kick(monkeypatch):
    """Test chạy tác vụ đồng bộ bằng run_tasks(), không đẩy sang Celery."""
    from acud_api.routers import studio
    monkeypatch.setattr(studio, "_kick", lambda: None)
