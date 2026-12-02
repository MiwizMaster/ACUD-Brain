"""Dữ liệu minh hoạ (DEMO) để xem trước ACUD Brain khi chưa có hồ sơ thật và API key.

- Mọi dự án, người dùng, nguồn, số liệu tạo ra đều gắn nhãn DEMO / "minh hoạ"; dự án có cờ projects.is_demo.
- AI luôn chạy bằng provider MÔ PHỎNG trong lệnh này (kể cả khi máy chủ đã có API key) để không tốn chi phí.
- Đi qua đúng API và workflow thật (đăng nhập, phân quyền, upload, xác minh, snapshot, Studio, phản biện, duyệt, xuất),
  nên dữ liệu minh hoạ có cấu trúc giống hệt dữ liệu thật.
- Không dùng trên máy chủ production: chạy trên máy thử. Muốn bỏ dữ liệu minh hoạ thì cài mới database.
"""
from __future__ import annotations

import json
import secrets
from importlib import resources
from typing import Callable

DEMO_USERS = [
    ("demo.giamdoc@acud.local", "Giám đốc (DEMO)", "company_admin"),
    ("demo.chunhiem@acud.local", "KTS. Chủ nhiệm đồ án (DEMO)", None),
    ("demo.kts@acud.local", "KTS. Chuyên gia hạ tầng (DEMO)", None),
    ("demo.phanbien@acud.local", "ThS. Phản biện (DEMO)", None),
]

EXPERT_NOTES = [
    ("thoat_nuoc", "tu_duy", "Đọc số liệu nhà máy xử lý nước thải",
     "Luôn tách ba đại lượng: công suất thiết kế, lưu lượng thực nhận, lượng nước thải phát sinh trong ranh. "
     "Tỷ lệ thực nhận/công suất chỉ nói nhà máy dùng bao nhiêu phần công suất, không nói bao nhiêu phần nước thải được xử lý. "
     "Muốn nói tỷ lệ được xử lý phải có lượng phát sinh cùng ranh, cùng kỳ."),
    ("thoat_nuoc", "van_phong", "Cách viết nhận định hiện trạng",
     "Mỗi đoạn hiện trạng viết theo thứ tự: nhận định một câu → số liệu có nguồn và năm → ý nghĩa đối với quy hoạch → việc cần làm. "
     "Tránh tính từ cảm tính (rất tốt, khá yếu); dùng số và so với quy chuẩn."),
    ("chu_nhiem_quy_hoach", "bai_hoc", "Bài học từ đồ án điều chỉnh trước",
     "Khi ranh lập quy hoạch đổi so với đồ án cũ, rà lại toàn bộ số liệu dân số và đất đai theo ranh mới trước khi viết dự báo. "
     "Đã từng phải sửa cả chương dự báo vì dùng số dân của ranh hành chính cũ."),
    ("san_nen_thoat_nuoc_mua", "checklist", "Kiểm tra trước khi đề xuất cao độ nền",
     "1) Ghi rõ hệ cao độ. 2) Mực nước tính toán ứng với tần suất nào. 3) Cao độ nền tối thiểu so với mực nước thiết kế. "
     "4) Hướng thoát và lưu vực tiếp nhận. 5) Xung đột với đê, kênh thuỷ lợi."),
    ("ha_tang_xa_hoi", "van_phong", "Trình bày bảng cân đối hạ tầng xã hội",
     "Bảng cân đối luôn có các cột: loại công trình, chỉ tiêu quy chuẩn, nhu cầu theo dân số dự báo, hiện có, thiếu/thừa, đề xuất. "
     "Ghi rõ dân số dùng để tính là dân số năm nào, ranh nào."),
]


def _data(name: str) -> bytes:
    return resources.files("acud_api.demo").joinpath(name).read_bytes()


class _Api:
    def __init__(self, app, email: str, password: str):
        from fastapi.testclient import TestClient
        self.c = TestClient(app, base_url="https://demo.local")
        r = self.c.post("/api/v1/auth/login", json={"email": email, "password": password})
        if r.status_code != 200:
            raise RuntimeError(f"Đăng nhập {email} lỗi: {r.text}")
        self.h = {"X-CSRF-Token": r.json()["csrf_token"]}

    def _ok(self, r, *codes):
        if r.status_code not in (codes or (200,)):
            raise RuntimeError(f"{r.request.method} {r.request.url.path}: {r.status_code} {r.text[:400]}")
        return r.json()

    def get(self, path):
        return self._ok(self.c.get("/api/v1" + path))

    def post(self, path, json=None, files=None, data=None, ok=(200,)):
        return self._ok(self.c.post("/api/v1" + path, json=json, files=files, data=data, headers=self.h), *ok)


def seed_demo(password: str | None = None, log: Callable[[str], None] = print) -> dict:
    from brain_core.providers import build_registry

    from ..db import session_scope
    from ..main import app
    from ..models import ExpertKnowledge, Project, User, utcnow
    from ..passwords import hash_password
    from ..routers import studio
    from ..services import workflow

    import logging
    for name in ("httpx", "httpx2"):
        logging.getLogger(name).setLevel(logging.WARNING)
    password = password or ("Demo-" + secrets.token_urlsafe(9))
    # Luôn dùng provider mô phỏng trong lệnh demo, không gọi API trả phí. Không đẩy việc sang Celery.
    workflow.set_registry(build_registry({}))
    studio._kick = lambda: None

    ids = {}
    with session_scope() as db:
        if db.query(Project).filter(Project.code.like("DEMO-%")).first():
            raise RuntimeError("Đã có dữ liệu DEMO trong database — bỏ qua để không tạo trùng.")
        for email, name, role in DEMO_USERS:
            u = db.query(User).filter_by(email=email).one_or_none()
            if u is None:
                u = User(email=email, full_name=name, system_role=role, password_hash=hash_password(password))
                db.add(u)
                db.flush()
            else:
                u.password_hash = hash_password(password)
            ids[email] = str(u.id)

    gd = _Api(app, "demo.giamdoc@acud.local", password)
    lead = _Api(app, "demo.chunhiem@acud.local", password)
    spec = _Api(app, "demo.kts@acud.local", password)
    members = [{"user_id": ids["demo.chunhiem@acud.local"], "role": "project_lead"},
               {"user_id": ids["demo.kts@acud.local"], "role": "specialist"},
               {"user_id": ids["demo.phanbien@acud.local"], "role": "reviewer"}]

    def project(code, name, profile, **kw):
        p = gd.post("/projects", json={"code": code, "name": name, "profile_code": profile, "legal_date": "2026-12-01",
                                       "boundary_name": "DEMO-MINH-HOA", "base_year": 2025, "target_year": 2045,
                                       "budget_usd": 50, "members": members, **kw})
        with session_scope() as db:
            db.get(Project, p["id"]).is_demo = True
        log(f"  + {code}")
        return p["id"]

    def upload(pid, fname, **form):
        return spec.post(f"/projects/{pid}/sources/upload", files={"file": (fname, _data(fname))},
                         data={k: str(v) for k, v in form.items()})

    def verify_all(pid):
        for sv in [v for s in spec.get(f"/projects/{pid}/sources") for v in s["versions"]]:
            if sv["status"] == "pending":
                spec.post(f"/projects/{pid}/source-versions/{sv['id']}/verify", json={"decision": "verified"})
        for e in spec.get(f"/projects/{pid}/evidence"):
            if e["status"] != "verified":
                spec.post(f"/projects/{pid}/evidence/{e['id']}/verify", json={})
        for m in spec.get(f"/projects/{pid}/metrics"):
            if m["verification"] != "verified":
                spec.post(f"/projects/{pid}/metrics/{m['id']}/verify", json={})

    def node(pid, code):
        return next(n for n in lead.get(f"/projects/{pid}/outline")["nodes"] if n["code"] == code)

    def run(pid, code):
        n = node(pid, code)
        lead.post(f"/projects/{pid}/sections/{n['id']}/run", json={"mode": "full"})
        workflow.run_available(500)
        return lead.get(f"/projects/{pid}/sections/{n['id']}")

    def approve(pid, sec):
        cur = sec["current"]
        lead.post(f"/projects/{pid}/sections/{sec['node']['id']}/approve",
                  json={"revision_id": cur["id"], "content_hash": cur["content_hash"], "comment": "Duyệt minh hoạ (DEMO)"})

    log("Tạo dự án minh hoạ:")
    # 1) Đồ án đã chạy nhiều bước
    p1 = project("DEMO-QHC-01", "[DEMO] Quy hoạch chung đô thị Minh Hoà đến năm 2045", "DO_AN_QUY_HOACH",
                 plan_type="Quy hoạch chung đô thị", plan_level="Đô thị loại III", approved_task_ref="DEMO-NV-01/2026 (minh hoạ)",
                 map_scale="1/10.000")
    lead.post(f"/projects/{p1}/gis/boundaries", json={"name": "DEMO-MINH-HOA", "version": "v1", "set_official": True,
                                                      "geojson": json.loads(_data("ranh-minh-hoa.geojson"))})
    upload(p1, "so-lieu-minh-hoa.csv", title="Bảng số liệu hiện trạng (DEMO)", doc_type="thong_ke", classification="internal")
    upload(p1, "nhiem-vu-minh-hoa.md", title="Nhiệm vụ quy hoạch được duyệt (DEMO)", doc_type="quy_hoach", classification="internal")
    upload(p1, "bao-cao-thoat-nuoc.md", title="Báo cáo khảo sát thoát nước (DEMO)", doc_type="bao_cao", classification="internal")
    verify_all(p1)
    for code, name, fname in (("TN", "Mạng thoát nước thải (DEMO)", "mang-thoat-nuoc.geojson"),
                              ("GT", "Mạng giao thông chính (DEMO)", "giao-thong.geojson")):
        lead.post(f"/projects/{p1}/gis/layers", json={"name": name, "code": code, "geojson": json.loads(_data(fname))})
    lead.post(f"/projects/{p1}/snapshots/lock", json={"note": "Snapshot dữ liệu hiện trạng (DEMO)"})
    lead.post(f"/projects/{p1}/outline/approve", json={"comment": "Duyệt đề cương (DEMO)"})
    approve(p1, run(p1, "MD-01"))
    approve(p1, run(p1, "HT-05"))
    for code in ("HT-01", "HT-04"):
        run(p1, code)
    dh = node(p1, "DH-01")
    lead.post(f"/projects/{p1}/strategy/run", json={"question_code": "CH-01", "section_id": dh["id"],
                                                     "question": "Chọn cấu trúc không gian: phát triển tập trung dọc trục Bắc – Nam hay đa trung tâm? (DEMO)"})
    workflow.run_available(500)
    rel = lead.post(f"/projects/{p1}/releases/assemble", json={"draft": True})
    lead.post(f"/projects/{p1}/releases/{rel['id']}/export")

    # 2) Phân khu mới bắt đầu
    p2 = project("DEMO-QHPK-02", "[DEMO] Quy hoạch phân khu đô thị sinh thái ven sông", "DO_AN_QUY_HOACH",
                 plan_type="Quy hoạch phân khu", map_scale="1/2.000")
    upload(p2, "nhiem-vu-minh-hoa.md", title="Nhiệm vụ phân khu (DEMO)", doc_type="quy_hoach", classification="internal")
    verify_all(p2)
    lead.post(f"/projects/{p2}/snapshots/lock", json={"note": "Snapshot ban đầu (DEMO)"})
    lead.post(f"/projects/{p2}/outline/approve", json={"comment": "Duyệt đề cương (DEMO)"})
    run(p2, "MD-01")

    # 3) Chương trình phát triển đô thị cấp tỉnh
    p3 = project("DEMO-CTPT-03", "[DEMO] Chương trình phát triển đô thị tỉnh Minh Hoà 2026–2030", "CHUONG_TRINH_CAP_TINH",
                 plan_type="Chương trình phát triển đô thị")
    upload(p3, "so-lieu-minh-hoa.csv", title="Số liệu đô thị toàn tỉnh (DEMO)", doc_type="thong_ke", classification="internal")

    # Tri thức chuyên gia minh hoạ (đã duyệt)
    with session_scope() as db:
        gd_id = ids["demo.giamdoc@acud.local"]
        for role, kind, title, content in EXPERT_NOTES:
            db.add(ExpertKnowledge(role_code=role, kind=kind, title=f"{title} (DEMO)", content=content, is_demo=True,
                                   source_person="Chuyên gia minh hoạ (DEMO)", source_note="Dữ liệu minh hoạ, không phải ý kiến thật",
                                   status="approved", created_by=ids["demo.kts@acud.local"], approved_by=gd_id, approved_at=utcnow()))
    log("Xong.")
    return {"password": password, "users": [(e, n) for e, n, _ in DEMO_USERS], "projects": ["DEMO-QHC-01", "DEMO-QHPK-02", "DEMO-CTPT-03"]}
