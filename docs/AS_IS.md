# Hiện trạng (AS-IS) khi xây dựng ACUD Brain v1.0

Ngày: 2026-12-02. Theo xác nhận của anh Hán Minh Cường: **"Chưa có gì hết"**. Bảng dưới là điều kiện thực tế lúc xây dựng và ảnh hưởng tới phạm vi.

| Hạng mục | Hiện trạng | Ảnh hưởng | Cần ACUD cung cấp |
|---|---|---|---|
| Máy chủ ACUD (LAN) | Chưa có, chưa có quyền truy cập | Chưa triển khai thật, chưa có URL. Mọi thứ chạy trong container phát triển | Máy chủ Linux (đề xuất 8 vCPU, 32 GB RAM, SSD 1 TB — mốc khởi đầu, chưa khảo sát), Docker, quyền SSH cho IT |
| CBrain | Không có quyền truy cập | **Bỏ qua bước khảo sát CBrain.** ACUD Brain không đọc, ghi hay kết nối CBrain; không sao chép dữ liệu cá nhân | Không cần |
| API key ChatGPT / Claude / Gemini / Perplexity | Chưa có | AI chạy bằng provider mô phỏng; ca nghiệm thu 17 chưa chạy | 4 API key doanh nghiệp, model ID cho từng nhà cung cấp, hạn mức chi phí |
| GitHub | Có repo `MiwizMaster/ACUD-Brain` (**public**) | Chứa mã nguồn. Không đặt dữ liệu dự án vào repo này | Repo **private** riêng cho kho làm việc của dự án + deploy key |
| Google Drive doanh nghiệp | Chưa có | Kết nối Drive chưa kiểm live | Service account, thư mục `input/` và `output/` đã chia sẻ cho service account |
| Template DOCX ACUD | Chưa có | Xuất bằng mẫu trung tính có nhãn | Tệp `.docx` mẫu (style, trang bìa, đầu/chân trang) |
| Dữ liệu thí điểm | Chưa có | Mọi kiểm thử dùng dữ liệu giả lập có nhãn | Một hồ sơ cũ được phép dùng để thử (P2), sau đó một đồ án đang làm (P3) |
| DNS/TLS nội bộ | Chưa có | Dùng chứng chỉ nội bộ do Caddy tự cấp | Tên miền nội bộ, chứng chỉ doanh nghiệp nếu có |
| Nơi lưu bản sao lưu off-site | Chưa có | Sao lưu chỉ nằm trên máy chủ | NAS/ổ ngoài/đám mây do IT chọn, khóa GPG |
| Engine OCR | Chưa chọn | PDF scan đánh dấu cần OCR, nhập tay có kiểm | Quyết định dùng OCR nội bộ hay dịch vụ ngoài |

## Những gì đã có trong môi trường xây dựng

- Container Linux có Docker, PostgreSQL 16 + PostGIS 3.6 + pgvector (image tự build từ `deploy/db`), Redis 7, Node 22, Python 3.12/3.13.
- Mạng ra ngoài đi qua proxy; không gọi được dịch vụ AI vì không có key.
- Bộ đặc tả `ACUD-Brain-v1-Codex.zip` (SPEC, CODEX_TASK, baseline 25 tệp) được giữ nguyên trong `docs/`.

## Quyết định do hiện trạng

1. Ưu tiên end-to-end trên Docker Compose với AI mô phỏng, đánh dấu rõ `[MOCK]`, để khi có key chỉ cần điền `.env`.
2. Không tạo dữ liệu "giống thật": số liệu giả lập ghi rõ là giả lập.
3. Không công bố production; chỉ bàn giao bộ cài và runbook để IT chạy trên máy chủ ACUD.
