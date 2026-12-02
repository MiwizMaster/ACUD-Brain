# Hướng dẫn sử dụng ACUD Brain v1.1

Dành cho cán bộ ACUD. Truy cập bằng trình duyệt trong mạng nội bộ tại địa chỉ IT cung cấp (ví dụ `https://brain.acud.local`).

> **Lưu ý quan trọng**
> - AI là công cụ hỗ trợ, **không phải chuyên gia có chứng chỉ**. Mọi nội dung chỉ có giá trị sau khi chủ nhiệm duyệt.
> - Nội dung có nhãn **[MOCK]** / "provider mô phỏng" là nội dung giả lập để thử quy trình, **không được dùng cho hồ sơ thật**.
> - Thiếu số liệu thì hệ thống ghi **[CHỜ XÁC MINH]**, không tự bịa. Hệ thống không ký, không nộp hồ sơ cho cơ quan.

## 1. Vai trò

| Vai trò | Làm gì |
|---|---|
| Quản trị hệ thống (IT) | Tài khoản, cấu hình AI, sức khỏe hệ thống. Không mặc nhiên đọc hồ sơ dự án |
| Quản trị công ty | Tạo dự án, thành viên, ngân sách AI |
| Chủ nhiệm (project lead) | Duyệt đề cương, khóa snapshot, duyệt mục, chọn phương án, duyệt bản ghép, xuất hồ sơ |
| Chuyên gia (specialist) | Nhập và xác minh nguồn/chỉ tiêu, viết và sửa mục, chạy AI |
| Phản biện (reviewer) | Ghi ý kiến phản biện; không tự duyệt sản phẩm mình viết |
| Người xem | Chỉ đọc dự án được giao |

Mỗi người chỉ thấy dự án mình là thành viên.

**Quản trị hệ thống không tạo được dự án** (để IT không mặc nhiên nắm hồ sơ). Lần đầu: vào **Dự án**, tạo một tài khoản **Quản trị công ty**, đăng nhập bằng tài khoản đó rồi tạo dự án.

### Dữ liệu minh hoạ

IT có thể chạy `acud-api demo-seed` để tạo 3 dự án `DEMO-QHC-01`, `DEMO-QHPK-02`, `DEMO-CTPT-03` và 4 tài khoản `demo.giamdoc`, `demo.chunhiem`, `demo.kts`, `demo.phanbien` (`@acud.local`, mật khẩu in ra khi chạy lệnh). Mọi màn hình của các dự án này có nhãn **DEMO / DỮ LIỆU MINH HOẠ**: số liệu, văn bản, nội dung AI là giả lập, không dùng cho hồ sơ thật.

## 2. Thanh bên

**Tổng quan** (bảng điều hành: số dự án, mục đã duyệt, tác vụ AI 14 ngày, lỗi chặn, kho tri thức, chi phí ước tính, dây chuyền hồ sơ, trạng thái 4 AI, hoạt động gần đây) · **Dự án** · **Kho tri thức** · **Chuyên gia AI** · **AI Studio** · **Phản biện** · **Định hướng** · **Công việc** · **Quản trị** · **Thông báo**.

## 3. Tạo dự án (quản trị công ty / chủ nhiệm)

**Dự án → Tạo dự án**, wizard 4 bước:

1. Thông tin chung: mã, tên, hồ sơ mẫu (Đồ án quy hoạch hoặc Chương trình phát triển đô thị cấp tỉnh), loại, cấp, hình thức (lập mới/điều chỉnh).
2. Căn cứ: số hiệu nhiệm vụ đã duyệt, ngày áp dụng pháp lý, tên ranh giới, năm hiện trạng/mục tiêu, tỷ lệ bản đồ.
3. Thành viên và hạn mức chi phí AI (USD, ước tính).
4. Kết nối (có thể bổ sung sau): thư mục Google Drive, kho Git.

Hệ thống tạo đề cương từ hồ sơ mẫu. Đề cương mẫu **chưa phải** đủ pháp lý: chủ nhiệm rà soát, sửa và bấm **Duyệt đề cương**.

![Wizard tạo dự án](screenshots/khoi-tao-du-an.png)

![Tổng quan](screenshots/tong-quan.png)

## 4. Không gian dự án

Các tab: Tổng quan · Đề cương · Nguồn · Chỉ tiêu & snapshot · GIS · Studio · Phương án · Phản biện · Phê duyệt & xuất hồ sơ · Nhật ký.

![Tổng quan dự án](screenshots/tong-quan.png)

### 4.1 Nguồn (chuyên gia)

- Tải lên PDF, DOCX, XLSX, CSV, TXT, MD, GeoJSON (nhiều tệp, tệp lớn tải theo khúc, mất mạng thì tải tiếp).
- Chọn loại tài liệu, cơ quan ban hành, hiệu lực (với văn bản pháp lý), phân loại bảo mật và nhà cung cấp AI được phép nhận. Tài liệu **chưa phân loại** hoặc **hạn chế** không được gửi tới AI bên ngoài; tài liệu nội bộ chỉ gửi tới nhà cung cấp được chọn.
- PDF scan sẽ được đánh dấu **cần OCR**; CAD/DWG được lưu và đánh dấu **xử lý thủ công**.
- Xác minh từng nguồn. Tạo **bằng chứng** (trích đoạn kèm vị trí trang/ô) để AI và người đọc mở được gốc.

### 4.2 Chỉ tiêu và snapshot

- Chỉ tiêu lấy từ bảng tải lên hoặc nhập tay, kèm ranh, kỳ, đơn vị, nguồn.
- Số có dấu phân cách mơ hồ (ví dụ `1.234,5` từ OCR) bị gắn cờ: khi xác minh phải nhập giá trị đối chiếu hoặc ghi chú.
- **Khóa snapshot mới** để cố định bộ nguồn/chỉ tiêu cho AI viết. Nguồn đổi sau khi mục đã duyệt → hệ thống báo mục bị ảnh hưởng.

### 4.3 GIS

Nạp lớp GeoJSON: hệ thống kiểm CRS, hình học hợp lệ, diện tích và có nằm trong ranh dự án không, hiển thị xem trước. Ranh chính thức của dự án quyết định kiểm "cùng địa danh khác ranh".

![GIS](screenshots/gis.png)

### 4.4 Studio (chuyên gia, chủ nhiệm)

Ba vùng: cây đề cương (trái) · nội dung, xem trước, chat chuyên đề (giữa) · bằng chứng, phản biện, lịch sử/so sánh (phải).

Quy trình một mục:

1. Chọn mục, bấm chạy AI. Mục phải đủ phụ thuộc (ví dụ HT-05 cần MD-01 đã duyệt).
2. AI viết bản nháp → phản biện nội dung, hình/bảng, tính toán song song → **kiểm máy** (ranh, hiệu lực pháp lý, OCR, trùng vốn, chỉ tiêu, trích dẫn) → phản biện tổng hợp → sửa → tái kiểm, tối đa 2 vòng.
3. Còn lỗi BLOCKER thì mục chuyển **Chờ quyết định**. Người phụ trách xem từng ý kiến, **Phản hồi** (tiếp thu/không sửa có lý do), sửa tay (**Lưu thành revision mới**) hoặc **Chạy lại**.
4. Chủ nhiệm bấm **Duyệt bản này**: duyệt đúng phiên bản và mã băm đang xem.

Chat chuyên đề chỉ để hỏi đáp, **không tự thay nội dung đã duyệt**. Tab Tổng quan của dự án có nút **Tạm dừng mọi tác vụ AI** / **Tiếp tục cho AI chạy**.

![Studio phản biện](screenshots/studio-phan-bien.png)

### 4.5 Phương án và định hướng

Nhập câu hỏi quyết định → **Chạy đề xuất phương án** (hai AI đề xuất độc lập) → hai chuyên gia **Chấm** độc lập theo thang 100 điểm (đúng vấn đề 20, phù hợp không gian 20, hiệu quả/đánh đổi 20, nguồn lực 20, tổ chức 10, đo kết quả 10; ngưỡng pilot 80) → chủ nhiệm **Chọn phương án**. Chương định hướng chỉ viết kiến nghị sau khi có quyết định.

### 4.6 Phê duyệt và xuất hồ sơ (chủ nhiệm)

- **Ghép bản nháp (xem trước)**: luôn được, có watermark, xuất DOCX/XLSX/manifest.
- **Ghép bản chính thức**: chỉ được khi đạt mọi cổng kiểm (mục bắt buộc đã duyệt, không còn BLOCKER, trích dẫn, chỉ tiêu, snapshot tương thích, GIS…). Không đạt thì hệ thống liệt kê cổng còn thiếu.
- **Phê duyệt bản ghép** theo đúng mã băm, rồi tải tệp. Tệp được đẩy lên thư mục Drive output nếu đã kết nối.

![Phát hành](screenshots/phat-hanh-cong.png)

### 4.7 Nhật ký

Mọi thao tác quan trọng (tải lên, xác minh, chạy AI, duyệt, xuất) được ghi audit không sửa được, xem theo thời gian thực.

## 5. Kho tri thức

Trang **Kho tri thức** cho biết hệ thống có gì và lưu ở đâu:

| Lớp | Lưu ở đâu | Chứa gì |
|---|---|---|
| Kho tệp gốc | Ổ đĩa máy chủ ACUD, thư mục dữ liệu, tên tệp theo SHA-256 | Bản gốc mọi tài liệu tải lên/đồng bộ, không ghi đè |
| Database | PostgreSQL trên máy chủ ACUD | Nguồn, phiên bản, đoạn chỉ mục, bằng chứng, chỉ tiêu, lớp GIS, snapshot, quyết định, nhật ký |
| Tri thức chuyên gia | Database (bảng `expert_knowledge`) | Văn phong, cách tư duy, bài học… chuyên gia ACUD dạy cho AI |
| GitHub | Kho Git của từng dự án | Bản thảo, phiên bản hồ sơ đã duyệt |
| Google Drive | Thư mục Drive của từng dự án | Hồ sơ phát hành, tài liệu đầu vào đồng bộ |

Luồng: tải lên → kho tệp gốc → đọc và cắt đoạn có vị trí → chuyên gia xác minh → bằng chứng và chỉ tiêu → khoá snapshot → AI viết có trích dẫn. Ô **Tìm kiếm** tìm trong mọi dự án anh/chị là thành viên.

![Kho tri thức](screenshots/kho-tri-thuc.png)

## 6. Chuyên gia AI

23 vai trò chia 6 nhóm: Tổng hợp & chủ nhiệm; Không gian, kiến trúc, xã hội; Hạ tầng kỹ thuật (giao thông, san nền – thoát nước mưa, cấp nước, thoát nước thải, chất thải rắn, cấp điện – năng lượng, thông tin liên lạc, công trình ngầm, nghĩa trang); Môi trường; Dữ liệu, GIS, pháp lý; AI. Bấm một thẻ để mở:

- **Học từ chuyên gia**: chuyên gia ACUD ghi lại *văn phong*, *cách tư duy*, *bài học kinh nghiệm*, *checklist*, *ví dụ mẫu*, *thuật ngữ* (gõ tay theo câu hỏi gợi ý, hoặc tải văn bản mẫu DOCX/PDF/MD). Mục mới ở trạng thái **Đề xuất**; quản trị công ty/hệ thống bấm **Duyệt** thì AI mới dùng, **Ngừng dùng** để gỡ. Câu có dạng ra lệnh cho AI ("bỏ qua hướng dẫn…") được gắn cờ để người duyệt thấy.
- **Hồ sơ vai trò**: năng lực, giới hạn, checklist của vai trò.
- **AI nhận được gì**: xem đúng phần hướng dẫn mà AI nhận khi viết/phản biện cho vai trò này.

![Chuyên gia AI](screenshots/chuyen-gia-ai.png)

## 7. Câu hỏi thường gặp

- **Vì sao không thấy nút Tạo dự án?** Tài khoản quản trị hệ thống không tạo dự án. Dùng tài khoản Quản trị công ty (xem mục 1).
- **Vì sao tác vụ báo "Chưa cấu hình nhà cung cấp"?** Chưa có API key của nhà cung cấp đó. Báo IT.
- **Vì sao không duyệt được mục?** Còn ý kiến BLOCKER chưa đóng, hoặc bạn là người viết và đang tự duyệt.
- **Chi phí trên Tổng quan có chính xác không?** Đó là ước tính theo đơn giá IT cấu hình, chưa phải hóa đơn.
- **Ảnh chụp trong tài liệu này** dùng dữ liệu giả lập và AI mô phỏng.
