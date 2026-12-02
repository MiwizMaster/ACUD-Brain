"""Đối chiếu một ca thử về công suất xử lý nước thải. Python 3.9+."""
import argparse
import csv
import hashlib
import json
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

BASE = Path(__file__).resolve().parent
KIT = BASE.parent
FIELDS = ("metric", "value", "unit", "year", "boundary_id")


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def indexed(records, key):
    index = {r[key]: r for r in records}
    require(len(index) == len(records), f"Mã trùng trong cột {key}.")
    return index


def check():
    sources = indexed(rows(BASE / "registry/sources.csv"), "source_id")
    evidence = indexed(rows(BASE / "registry/evidence.csv"), "evidence_id")
    issue = json.loads((BASE / "review.json").read_text(encoding="utf-8"))
    for source in sources.values():
        path = (BASE / source["path"]).resolve()
        require((BASE / "sources").resolve() in path.parents, "Tệp nằm ngoài vùng nguồn.")
        require(hashlib.sha256(path.read_bytes()).hexdigest() == source["sha256"],
                "Nguồn đã thay đổi. Phải xác minh phiên bản mới.")
        source["records"] = rows(path)
    for item in evidence.values():
        records = sources[item["source_id"]]["records"]
        index = int(item["file_line"]) - 2
        require(0 <= index < len(records), "Không tìm thấy dòng bằng chứng.")
        require(item["status"] == "verified" and all(
            item[k] == records[index][k] for k in FIELDS
        ), f'Bằng chứng {item["evidence_id"]} chưa khớp nguồn.')
    flow, capacity = [evidence[eid] for eid in issue["evidence"]]
    require(flow["metric"] == "luu_luong_tiep_nhan" and capacity["metric"] == "cong_suat_thiet_ke",
            "Tử số hoặc mẫu số sai định nghĩa.")
    require(all(flow[k] == capacity[k] for k in ("year", "boundary_id", "unit")),
            "Mốc thời gian, ranh giới hoặc đơn vị chưa khớp.")
    require(Decimal(capacity["value"]) > 0 and Decimal(flow["value"]) >= 0, "Dữ liệu lưu lượng bất hợp lệ.")
    percentage = 100 * Decimal(flow["value"]) / Decimal(capacity["value"])
    require(issue["metric_v2"] == "ty_le_su_dung_cong_suat"
            and percentage == Decimal(issue["value_pct_v2"]), "Chỉ tiêu hoặc kết quả ở v2 sai.")
    summary = (
        f'DỮ LIỆU GIẢ LẬP | {issue["section"]}\n\n'
        f'Bản v1 ghi: {issue["claim_v1"]}\n'
        f'Phản biện {issue["issue_id"]}: {issue["finding"]}\n'
        f'Bản v2: Năm {flow["year"]}, tại {flow["boundary_id"]}, lưu lượng tiếp nhận bằng '
        f'{percentage}% công suất thiết kế ({flow["value"]}/{capacity["value"]} m³/ngày).\n'
        f'Bằng chứng: {", ".join(issue["evidence"])}; {sources[flow["source_id"]]["title"]}, '
        f'dòng {flow["file_line"]} và {capacity["file_line"]}.\n'
        f'Quyết định còn chờ: {issue["decision"]}'
    )
    return summary


def export_packets(destination, summary):
    destination = destination.resolve()
    require(not destination.exists(), "Thư mục đích đã tồn tại. Chọn tên mới.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    roster = {
        "CHATGPT": "Viết lại đoạn hiện trạng v2 và trả lời ý kiến R-01. Nêu giới hạn của số liệu.",
        "CLAUDE": "Tái tính và kiểm tên chỉ tiêu. Nêu điều kiện đóng R-01 và dữ liệu cần để chọn dự án.",
        "GEMINI": "Thiết kế bảng hoặc biểu đồ cho hai đại lượng cùng đơn vị. Lập danh mục nguồn còn thiếu.",
        "PERPLEXITY": "Đề xuất truy vấn để tìm nghiên cứu về ưu tiên đấu nối hoặc nâng công suất. Phân biệt kết quả nghiên cứu với số liệu giả lập.",
        "DOT": "Soạn bản tin chờ quyết định dựa vào trạng thái trong ca thử."
    }
    inputs = [BASE / "sources/so-van-hanh.csv", BASE / "registry/evidence.csv",
              BASE / "registry/sources.csv", BASE / "review.json"]
    h = hashlib.sha256()
    evidence = []
    for path in inputs:
        raw = path.read_bytes()
        h.update(path.name.encode() + b"\0" + raw + b"\0")
        evidence.append("### " + path.name + "\n\n```\n" + raw.decode("utf-8").strip() + "\n```")
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp) / "packets"
        stage.mkdir()
        for role, job in roster.items():
            charter = (KIT / "roles" / f"{role}_ABOUTME.md").read_text(encoding="utf-8")
            sections = [charter, f"## Phiếu việc HT-NUOCTHAI\n\n{job}\n\nBộ dữ liệu {h.hexdigest()}.", summary]
            if role != "DOT":
                sections.extend(evidence)
            (stage / f"{role}.md").write_text("\n\n".join(sections) + "\n", encoding="utf-8")
        stage.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", metavar="FOLDER", type=Path, help="Xuất phiếu bàn giao cho từng vai trò.")
    args = parser.parse_args()
    try:
        summary = check()
        if args.export:
            export_packets(args.export, summary)
        print(summary)
    except (OSError, ValueError, ArithmeticError, KeyError) as exc:
        print(f"Chặn kiểm tra: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
