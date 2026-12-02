"""Sinh mã đọc được theo dự án (E-0001, SNAP-001, QD-001…) bằng bộ đếm có khoá dòng."""
from sqlalchemy import text


def next_code(db, project_id, name: str, prefix: str, width: int = 3) -> str:
    v = db.execute(text(
        "INSERT INTO counters(project_id, name, value) VALUES (:p, :n, 1) "
        "ON CONFLICT (project_id, name) DO UPDATE SET value = counters.value + 1 RETURNING value"),
        {"p": project_id, "n": name}).scalar_one()
    return f"{prefix}-{v:0{width}d}"
