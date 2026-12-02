"""Hai cấu hình nghiệp vụ kế thừa baseline/profiles. Đề cương và ma trận yêu cầu là MẪU KHỞI TẠO,
có thể chỉnh sửa; không tự coi là đủ pháp lý. Căn cứ pháp lý cần chuyên gia xác minh theo ngày áp dụng."""
from __future__ import annotations

LEGAL_NOTE = "Căn cứ khởi đầu theo baseline — chuyên gia pháp lý phải xác minh hiệu lực, điều khoản và chuyển tiếp."

# kind: mo_dau | hien_trang | du_bao | dinh_huong | phuong_an | danh_muc | quan_ly | ket_luan | phu_luc
DO_AN_QUY_HOACH = {
    "code": "DO_AN_QUY_HOACH",
    "name": "Đồ án quy hoạch đô thị",
    "version": "baseline-2026-12-02",
    "baseline_file": "docs/baseline/profiles/DO_AN_QUY_HOACH.md",
    "outline": [
        ("MD-01", "Mở đầu: lý do, căn cứ, phạm vi, nhiệm vụ được duyệt", "mo_dau", [], "phap_ly"),
        ("HT-01", "Hiện trạng dân số, kinh tế và sử dụng đất", "hien_trang", ["MD-01"], "dan_so_kinh_te"),
        ("HT-02", "Hiện trạng hạ tầng xã hội", "hien_trang", ["MD-01"], "kien_truc_canh_quan"),
        ("HT-03", "Hiện trạng giao thông", "hien_trang", ["MD-01"], "giao_thong"),
        ("HT-04", "Hiện trạng cấp nước", "hien_trang", ["MD-01"], "cap_nuoc"),
        ("HT-05", "Hiện trạng thoát nước và xử lý nước thải", "hien_trang", ["MD-01"], "thoat_nuoc"),
        ("HT-06", "Hiện trạng môi trường, năng lượng và rủi ro thiên tai", "hien_trang", ["MD-01"], "moi_truong"),
        ("DB-01", "Dự báo dân số, đất đai và nhu cầu hạ tầng", "du_bao", ["HT-01", "HT-04", "HT-05"], "dan_so_kinh_te"),
        ("DH-01", "Định hướng cấu trúc không gian (phương án chọn)", "dinh_huong", ["DB-01"], "chu_nhiem_quy_hoach"),
        ("QH-01", "Quy hoạch sử dụng đất", "phuong_an", ["DH-01"], "dat_dai"),
        ("QH-02", "Quy hoạch hạ tầng kỹ thuật", "phuong_an", ["DH-01"], "thoat_nuoc"),
        ("QL-01", "Quy định quản lý theo đồ án", "quan_ly", ["QH-01", "QH-02"], "phap_ly"),
        ("DM-01", "Danh mục dự án ưu tiên và phân kỳ đầu tư", "danh_muc", ["DH-01", "QH-02"], "dau_tu"),
        ("KN-01", "Kết luận và kiến nghị", "ket_luan", ["DM-01", "QL-01"], "chu_nhiem_quy_hoach"),
        ("PL-01", "Phụ lục: văn bản, số liệu, danh mục bản vẽ/lớp GIS", "phu_luc", ["KN-01"], "gis"),
    ],
    "requirements": [
        ("YC-01", "Nhiệm vụ và yêu cầu", "Bản nhiệm vụ được duyệt, tỷ lệ, yêu cầu hiện trạng/điều tra, yêu cầu quản lý", "MD-01"),
        ("YC-02", "Phương án", "Cấu trúc không gian, sử dụng đất, hạ tầng kỹ thuật/xã hội, môi trường; cân đối đất, dân số phục vụ", "DH-01"),
        ("YC-03", "Bản vẽ và GIS", "Bảng kê bản vẽ, mã lớp, hệ toạ độ, tỷ lệ, topology, khép ranh, diện tích, chú giải", "PL-01"),
        ("YC-04", "Hồ sơ văn bản và quản lý", "Thuyết minh, nội dung quản lý, hồ sơ thẩm định và dữ liệu điện tử theo trường hợp", "QL-01"),
        ("YC-05", "Ý kiến và giải trình", "Danh mục đối tượng, đợt lấy ý kiến, văn bản/biên bản thực nhận, nội dung tiếp thu", "KN-01"),
        ("YC-06", "Hiện trạng hạ tầng kỹ thuật", "Hiện trạng cấp nước, thoát nước, nước thải với số liệu có nguồn", "HT-05"),
        ("YC-07", "Danh mục dự án", "Danh mục dự án, nguồn vốn, phân kỳ, đơn vị thực hiện", "DM-01"),
    ],
}

CHUONG_TRINH_CAP_TINH = {
    "code": "CHUONG_TRINH_CAP_TINH",
    "name": "Chương trình phát triển đô thị cấp tỉnh",
    "version": "baseline-2026-12-02",
    "baseline_file": "docs/baseline/profiles/CHUONG_TRINH_CAP_TINH.md",
    "outline": [
        ("MD-01", "Mở đầu: lý do, căn cứ, phạm vi, thời hạn, trách nhiệm", "mo_dau", [], "phap_ly"),
        ("TT-01", "Thực trạng hệ thống và không gian đô thị", "hien_trang", ["MD-01"], "chu_nhiem_quy_hoach"),
        ("TT-02", "Thực trạng hạ tầng và môi trường", "hien_trang", ["MD-01"], "thoat_nuoc"),
        ("TT-03", "Kết quả kỳ trước và vướng mắc", "hien_trang", ["MD-01"], "dau_tu"),
        ("ND-01", "Mục tiêu và chỉ tiêu", "du_bao", ["TT-01", "TT-02", "TT-03"], "dan_so_kinh_te"),
        ("ND-02", "Định hướng phát triển (phương án chọn)", "dinh_huong", ["ND-01"], "chu_nhiem_quy_hoach"),
        ("ND-03", "Nhiệm vụ và giải pháp", "phuong_an", ["ND-02"], "chu_nhiem_quy_hoach"),
        ("ND-04", "Danh mục dự án, nguồn lực và phân kỳ", "danh_muc", ["ND-02", "ND-03"], "dau_tu"),
        ("KN-01", "Kiến nghị: việc cụ thể, cơ quan xử lý, điều kiện", "ket_luan", ["ND-04"], "phap_ly"),
        ("PL-01", "Phụ lục: văn bản, đô thị, dự án, số liệu", "phu_luc", ["KN-01"], "gis"),
    ],
    "requirements": [
        ("YC-01", "Mở đầu", "Lý do, căn cứ, phạm vi, thời hạn, trách nhiệm (đối chiếu Phụ lục I, Mẫu 01 — cần xác minh)", "MD-01"),
        ("YC-02", "Thực trạng", "Hệ thống/không gian đô thị, hạ tầng, môi trường, kết quả kỳ trước", "TT-01"),
        ("YC-03", "Nội dung", "Mục tiêu, định hướng, chỉ tiêu, nhiệm vụ, giải pháp, dự án", "ND-02"),
        ("YC-04", "Danh mục dự án", "Cơ sở dự án, đầu mối, loại vốn, mức sẵn sàng, phân kỳ", "ND-04"),
        ("YC-05", "Kiến nghị", "Việc cụ thể, cơ quan xử lý, điều kiện triển khai", "KN-01"),
        ("YC-06", "Phụ lục", "Danh mục văn bản, đô thị, dự án, nhiệm vụ, số liệu với mã ổn định", "PL-01"),
    ],
}

PROFILES = {p["code"]: p for p in (DO_AN_QUY_HOACH, CHUONG_TRINH_CAP_TINH)}

# Quy tắc tỷ lệ: tên chỉ tiêu phải khớp tử số/mẫu số (bài học baseline/demo).
RATIO_RULES = [
    {
        "numerator": "luu_luong_tiep_nhan", "denominator": "cong_suat_thiet_ke",
        "correct_code": "ty_le_su_dung_cong_suat", "correct_label": "Tỷ lệ sử dụng công suất xử lý",
        "naive_label": "Tỷ lệ nước thải của đô thị được xử lý",
        "wrong_patterns": [r"tỷ lệ nước thải[^.\n]*được xử lý", r"tỷ lệ xử lý nước thải"],
        "explain": "Mẫu số là công suất thiết kế. Chưa biết tổng lượng nước thải phát sinh hoặc chất lượng đầu ra, "
                   "nên không thể gọi là tỷ lệ nước thải được xử lý.",
    },
]
