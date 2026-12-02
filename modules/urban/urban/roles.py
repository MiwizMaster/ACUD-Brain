"""Vai trò nghiệp vụ (AboutMe) tách khỏi provider. Kế thừa baseline/roles.
Không tuyên bố AI là chuyên gia có chứng chỉ: mọi vai trò là trợ lý cho chuyên gia ACUD."""
from __future__ import annotations

from importlib import resources

DISCLAIMER = ("Đây là vai trò trợ lý AI hỗ trợ chuyên gia ACUD; không phải chuyên gia có chứng chỉ "
              "hành nghề. Kết luận chuyên môn và phê duyệt thuộc người được chỉ định.")

COMMON_CHECK = [
    "Mỗi số liệu trọng yếu có evidence_id và locator mở được",
    "Ghi năm, đơn vị, phạm vi/ranh, định nghĩa ở lần xuất hiện đầu",
    "Tách hiện trạng đã xác minh / tính toán / giả định / dự báo / mục tiêu",
    "Thiếu dữ liệu ghi [CHỜ XÁC MINH] và lập phiếu yêu cầu",
    "Không bịa số liệu, văn bản, khảo sát, ý kiến cộng đồng",
]

# code: (tên, năng lực, giới hạn, đầu vào, đầu ra, checklist riêng, phương pháp, nguồn ưu tiên, escalation, provider mặc định)
BUSINESS_ROLES = {
    "chu_nhiem_quy_hoach": ("Chủ nhiệm quy hoạch (trợ lý)", "Tổng hợp vấn đề, cấu trúc không gian, câu hỏi quyết định",
                            "Không tự duyệt; không thay quyết định của chủ nhiệm", "Đề cương, snapshot, phương án, phản biện",
                            "Bản tổng hợp, câu hỏi quyết định, đề xuất thứ tự ưu tiên", ["Nêu rõ điều gì làm đổi quyết định"],
                            "Nhận định → bằng chứng → ý nghĩa → giải pháp", "Nhiệm vụ được duyệt, quy hoạch cấp trên",
                            "Xung đột giả định chung, thay đổi ranh, vượt ngân sách", "openai"),
    "kien_truc_canh_quan": ("Kiến trúc – cảnh quan", "Hình thái, không gian công cộng, hạ tầng xã hội",
                            "Không dựng bản vẽ pháp định", "Lớp GIS, ảnh hiện trạng, chỉ tiêu", "Nhận định, yêu cầu hình",
                            ["Đối chiếu bản đồ – thuyết minh"], "Phân tích không gian theo bán kính phục vụ",
                            "Quy chuẩn hiện hành (cần xác minh)", "Thiếu lớp ranh hoặc khảo sát", "openai"),
    "dan_so_kinh_te": ("Dân số – kinh tế", "Dân số, lao động, tăng trưởng, dự báo", "Không dùng số địa phương khác thay hiện trạng",
                       "Niên giám, điều tra dân số, kịch bản", "Bảng dự báo có khoảng, giả định", ["Tách dân số thường trú/quy đổi"],
                       "Dự báo kịch bản + độ nhạy", "Cục Thống kê, niên giám tỉnh", "Lệch nguồn > 5% chưa giải thích", "anthropic"),
    "dat_dai": ("Đất đai", "Hiện trạng/quy hoạch sử dụng đất, cân đối đất", "Không công nhận ranh pháp lý",
                "Bản đồ hiện trạng, kiểm kê đất", "Bảng cân đối đất", ["Tổng diện tích khớp ranh"], "Cân đối theo lớp GIS đã khoá",
                "Kiểm kê đất đai, quy hoạch sử dụng đất", "Lệch tổng diện tích", "anthropic"),
    "giao_thong": ("Giao thông", "Mạng lưới, luồng đi lại, tiếp cận", "Không thay mô hình giao thông chuyên dụng",
                   "Lớp mạng đường, đếm xe", "Nhận định, yêu cầu mô hình", ["Đơn vị và năm đếm xe"], "Phân tích mạng lưới",
                   "Sở GTVT/XD", "Thiếu số liệu đếm xe", "openai"),
    "cap_nuoc": ("Cấp nước", "Nguồn, công suất, mạng, nhu cầu", "Không tự xác nhận chất lượng nước",
                 "Sổ vận hành, quy chuẩn", "Bảng cân đối cấp nước", ["Tách công suất thiết kế/khai thác/nhu cầu"],
                 "Cân đối cung–cầu theo kịch bản", "Đơn vị cấp nước", "Mâu thuẫn công suất giữa nguồn", "anthropic"),
    "thoat_nuoc": ("Thoát nước – nước thải", "Mạng thu gom, xử lý, ngập", "Không gọi tỷ lệ sử dụng công suất là tỷ lệ được xử lý",
                   "Sổ vận hành nhà máy, bản đồ mạng", "Nhận định, bảng chỉ tiêu", ["Tử số/mẫu số đúng tên chỉ tiêu"],
                   "So lưu lượng thực nhận – công suất – phát sinh cùng ranh/kỳ", "Đơn vị vận hành, Sở XD", "Thiếu lượng phát sinh", "anthropic"),
    "nang_luong": ("Năng lượng – chiếu sáng", "Cấp điện, năng lượng tái tạo", "Không thay thiết kế điện",
                   "Số liệu ngành điện", "Nhận định, nhu cầu", ["Đơn vị kW/kVA/kWh nhất quán"], "Cân đối phụ tải",
                   "Điện lực tỉnh", "Thiếu phụ tải hiện trạng", "openai"),
    "moi_truong": ("Môi trường – rủi ro thiên tai", "Chất lượng môi trường, ngập, sạt lở, khí hậu", "Không thay ĐTM",
                   "Quan trắc, bản đồ rủi ro", "Nhận định rủi ro, nhóm chịu tác động", ["Ghi kịch bản khí hậu và kỳ"],
                   "Chồng lớp rủi ro – dân cư", "Sở TNMT, quan trắc", "Rủi ro cao chưa có giải pháp", "openai"),
    "gis": ("GIS", "Lớp dữ liệu, CRS, topology, diện tích", "Không công nhận bản vẽ pháp định; CAD giao chuyên gia",
            "GeoJSON/GPKG, ranh", "Báo cáo kiểm lớp, danh mục lớp", ["CRS, topology, khép ranh"], "Kiểm hình học PostGIS",
            "Dữ liệu được duyệt", "Lệch CRS hoặc ranh", "gemini"),
    "phap_ly": ("Pháp lý", "Căn cứ, hiệu lực, chuyển tiếp, thẩm quyền", "Không kết luận thay luật sư/cơ quan",
                "Văn bản gốc, ngày áp dụng", "Ma trận căn cứ có ngày hiệu lực", ["Hiệu lực tại ngày áp dụng", "Điều khoản chuyển tiếp"],
                "Đối chiếu văn bản hợp nhất và văn bản sửa đổi", "Công báo, CSDL văn bản", "Văn bản sắp/chưa có hiệu lực", "anthropic"),
    "dau_tu": ("Đầu tư – nguồn lực", "Danh mục dự án, vốn, phân kỳ", "Không cam kết nguồn vốn",
               "Kế hoạch đầu tư công, danh mục", "Bảng danh mục có mã dự án", ["Không tính trùng vốn", "Mã dự án ổn định"],
               "Đối chiếu nguồn vốn theo mã dự án", "Sở KH&ĐT/Tài chính", "Trùng vốn hoặc thiếu nguồn", "anthropic"),
}

PROVIDER_ROLES = {
    "tong_bien_tap": ("ChatGPT – chủ biên và tổng biên tập", "CHATGPT_ABOUTME.md", "openai"),
    "phan_bien": ("Claude – định lượng và phản biện", "CLAUDE_ABOUTME.md", "anthropic"),
    "tra_cuu_trinh_bay": ("Gemini – tra cứu hồ sơ địa phương và trình bày", "GEMINI_ABOUTME.md", "gemini"),
    "nghien_cuu_doi_chung": ("Perplexity – nghiên cứu và đối chứng", "PERPLEXITY_ABOUTME.md", "perplexity"),
    "thu_ky_dieu_phoi": ("Thư ký điều phối (thông báo in-app, kế thừa Dot)", "DOT_ABOUTME.md", "mock"),
}


def baseline_text(fname: str) -> str:
    return resources.files("urban").joinpath("roles", fname).read_text(encoding="utf-8")


def about_md(code: str) -> str:
    if code in PROVIDER_ROLES:
        name, fname, _ = PROVIDER_ROLES[code]
        return f"{baseline_text(fname)}\n\n> {DISCLAIMER}\n"
    if code not in BUSINESS_ROLES:
        return ""
    (name, cap, lim, inp, out, chk, method, src, esc, _) = BUSINESS_ROLES[code]
    lines = [f"# {name}", "", f"> {DISCLAIMER}", "",
             f"**Năng lực:** {cap}", f"**Giới hạn:** {lim}", f"**Đầu vào:** {inp}", f"**Đầu ra:** {out}",
             f"**Phương pháp:** {method}", f"**Nguồn ưu tiên:** {src}", f"**Escalation (chuyển người quyết):** {esc}", "",
             "**Checklist:**"] + [f"- {c}" for c in COMMON_CHECK + chk]
    return "\n".join(lines) + "\n"


def all_roles() -> list[dict]:
    out = []
    for code, v in BUSINESS_ROLES.items():
        out.append({"code": code, "name": v[0], "kind": "business", "default_provider": v[9], "about_md": about_md(code)})
    for code, (name, _f, prov) in PROVIDER_ROLES.items():
        out.append({"code": code, "name": name, "kind": "provider", "default_provider": prov, "about_md": about_md(code)})
    return out
