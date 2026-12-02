# Kế hoạch triển khai và trạng thái

Theo SPEC §11. Trạng thái tại 2026-12-02. Chi tiết từng chức năng: [FEATURE_STATUS.md](FEATURE_STATUS.md).

## P0 — Khảo sát và chuẩn bị

| Hạng mục | Trạng thái |
|---|---|
| Khảo sát máy chủ ACUD | **Chờ ACUD** — chưa có máy chủ. Đã có `deploy/scripts/preflight.sh` (chỉ đọc) để IT chạy khi có |
| Quyền repo / Drive | Repo mã nguồn đã có (public). Repo private cho kho làm việc và Drive: **chờ ACUD** |
| API keys | **Chờ ACUD** |
| Dung lượng, DNS/TLS, backup | Có mốc đề xuất và script; **chờ IT** xác nhận |
| Khảo sát CBrain | **Bỏ qua** — không có quyền, không cần cho ACUD Brain |
| Không chạm hệ thống hiện hữu | Tuân thủ: không kết nối hệ thống nào của ACUD/CBrain |

## P1 — Lõi chạy end-to-end (mock AI)

| Hạng mục | Trạng thái |
|---|---|
| Docker Compose chạy offline sau khi có image | Xong |
| Auth/RBAC, membership, audit | Xong |
| Dự án (wizard), đề cương, ma trận yêu cầu | Xong |
| Upload, đọc tệp có locator, evidence, tìm kiếm | Xong |
| Snapshot, chỉ tiêu, GIS cơ bản | Xong |
| Studio 3 vùng, workflow mock end-to-end | Xong |
| Xuất DOCX (mẫu trung tính) | Xong; template ACUD chờ cung cấp |
| Script install/backup/restore/upgrade/rollback | Xong, đã thử trên môi trường thử |

## P2 — Tích hợp thật

| Hạng mục | Trạng thái |
|---|---|
| Adapter OpenAI, Anthropic, Gemini, Perplexity | Code xong, kiểm bằng giả lập HTTP. **Chạy live chờ key** |
| Git sync / Drive sync | Code xong, kiểm với remote cục bộ / Drive giả. **Live chờ quyền** |
| Review, strategy, chi phí ước tính, GIS, export | Xong (AI mock) |
| Thử trên hồ sơ cũ được phép | **Chờ dữ liệu** |
| OCR | Chưa làm, chờ chọn engine |

## P3 — Pilot

| Hạng mục | Trạng thái |
|---|---|
| Pilot một đồ án đang thực hiện với chuyên gia ACUD | Chưa bắt đầu |
| Đào tạo người dùng | Có [USER_GUIDE.md](USER_GUIDE.md); buổi đào tạo chưa tổ chức |
| Vận hành LAN, đo chất lượng | Chưa bắt đầu |
| Công bố production | Chỉ sau nghiệm thu |

## Thứ tự đề xuất khi có điều kiện

1. IT chạy `preflight.sh` trên máy chủ → gửi kết quả → `install.sh` với `ACUD_BIND_IP` là IP LAN.
2. Điền 4 API key + model ID → `acud-api provider-smoke` → chạy ca 17 với một mục thử.
3. Tạo repo private + deploy key, service account Drive → bật outbox, kiểm đồng bộ.
4. Gửi template DOCX → thay mẫu trung tính.
5. Chạy lại toàn bộ với một hồ sơ cũ được phép (P2), rồi pilot (P3).
