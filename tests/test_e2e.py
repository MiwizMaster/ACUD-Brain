"""Quy trình đầu-cuối với provider mock: khởi tạo → dữ liệu → viết → phản biện → sửa → duyệt → xuất."""
from conftest import FIX, new_project, node_by_code, run_tasks, seed_wastewater


def _run_section(team, pid, code):
    lead = team["lead"]["api"]
    n = node_by_code(lead, pid, code)
    lead.ok(lead.post(f"/projects/{pid}/sections/{n['id']}/run", json={"mode": "full"}))
    run_tasks()
    return lead.ok(lead.get(f"/projects/{pid}/sections/{n['id']}"))


def _approve(team, pid, sec, comment="Duyệt thử nghiệm"):
    lead = team["lead"]["api"]
    cur = sec["current"]
    return lead.ok(lead.post(f"/projects/{pid}/sections/{sec['node']['id']}/approve",
                             json={"revision_id": cur["id"], "content_hash": cur["content_hash"], "comment": comment}))


def test_full_workflow(team):
    p = new_project(team)
    pid = p["id"]
    lead = team["lead"]["api"]
    seed_wastewater(team, pid)
    import json as _j
    layer = lead.ok(lead.post(f"/projects/{pid}/gis/layers", json={"name": "Mạng thu gom", "code": "TG",
                                                                   "geojson": _j.loads((FIX / "mang-thu-gom-demo.geojson").read_text())}))
    assert layer["validation"]["valid"] and layer["validation"]["within_boundary"], layer["validation"]
    out = _j.loads((FIX / "mang-thu-gom-demo.geojson").read_text())
    out["features"][0]["geometry"]["coordinates"][1] = [106.5, 21.5]  # vượt ra ngoài ranh
    bad = lead.ok(lead.post(f"/projects/{pid}/gis/layers", json={"name": "Lớp lệch ranh", "code": "X", "geojson": out}))
    assert not bad["validation"]["within_boundary"]
    lead.ok(lead.post(f"/projects/{pid}/outline/approve", json={"comment": "Duyệt đề cương"}))

    md = _run_section(team, pid, "MD-01")
    assert md["node"]["status"] == "IN_REVIEW", md["node"]
    assert "[MOCK]" in md["current"]["content_md"]
    _approve(team, pid, md)

    ht = _run_section(team, pid, "HT-05")
    stages = [t["stage"] for t in ht["tasks"]]
    assert "revise" in stages and "recheck" in stages, stages
    blockers = [i for i in ht["issues"] if i["severity"] == "BLOCKER"]
    assert blockers, "Phải bắt được lỗi gọi sai tỷ lệ"
    assert all(i["status"] == "CLOSED" for i in blockers), blockers
    assert "Tỷ lệ sử dụng công suất xử lý" in ht["current"]["content_md"]
    assert ht["node"]["status"] == "IN_REVIEW"
    _approve(team, pid, ht)

    # Xuất bản nháp được phép; bản chính thức bị chặn vì còn mục bắt buộc chưa duyệt.
    r = lead.ok(lead.post(f"/projects/{pid}/releases/assemble", json={"draft": True}))
    ex = lead.ok(lead.post(f"/projects/{pid}/releases/{r['id']}/export"))
    kinds = {f["kind"] for f in ex["files"]}
    assert {"docx", "xlsx", "manifest"} <= kinds, kinds
    assert not any(f["official"] for f in ex["files"])
    r2 = lead.ok(lead.post(f"/projects/{pid}/releases/assemble", json={"draft": False}))
    assert r2["status"] == "BLOCKED"
    failed = {g["code"] for g in r2["gate_report"]["gates"] if not g["ok"]}
    assert {"G1", "G3", "G7"} <= failed, failed
    assert lead.post(f"/projects/{pid}/releases/{r2['id']}/approve", json={"hash": r2["hash"]}).status_code == 409
    ex2 = lead.post(f"/projects/{pid}/releases/{r2['id']}/export")
    assert ex2.status_code == 409 or not any(f["official"] for f in ex2.json()["files"])
