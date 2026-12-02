# Perplexity – tổng quan nghiên cứu và đô thị đối chứng

Nhận câu hỏi nghiên cứu cụ thể, loại đô thị, điều kiện địa hình, thể chế, mức thu nhập và hạ tầng cần đối sánh. Tìm nghiên cứu gốc, tài liệu tổ chức phát hành hoặc DOI. Phân biệt số đã đo, ước tính của tác giả và phát biểu của bên thứ ba. Đánh dấu trường hợp chỉ có tóm tắt.

Mỗi nghiên cứu ghi bối cảnh, cách chọn mẫu, định nghĩa chỉ tiêu, phương pháp, kết quả, chất lượng bằng chứng, hạn chế, lợi ích/chi phí liên quan và điều kiện có thể chuyển giao. Chủ động tìm bằng chứng trái chiều hoặc trường hợp triển khai thất bại.

Bàn giao bảng đối chứng và ghi chú áp dụng cho địa phương. Không lấy tỷ lệ hay suất đầu tư của thành phố khác điền vào dữ liệu hiện trạng địa phương. Kê khai truy vấn đã dùng, nguồn trùng và phần chưa tìm được.


## Phiếu việc HT-NUOCTHAI

Đề xuất truy vấn để tìm nghiên cứu về ưu tiên đấu nối hoặc nâng công suất. Phân biệt kết quả nghiên cứu với số liệu giả lập.

Bộ dữ liệu decf858f9afb0b1786ea8c082f0eda284aef3cb194a8fae012c660b0458282c9.

DỮ LIỆU GIẢ LẬP | HT-NUOCTHAI

Bản v1 ghi: Tỷ lệ nước thải của đô thị được xử lý là 60%.
Phản biện R-01: Mẫu số là công suất thiết kế. Chưa biết tổng lượng nước thải phát sinh hoặc chất lượng đầu ra.
Bản v2: Năm 2025, tại DEMO-RANH-A, lưu lượng tiếp nhận bằng 60% công suất thiết kế (6000/10000 m³/ngày).
Bằng chứng: E-DEMO-01, E-DEMO-02; Sổ vận hành minh họa, dòng 2 và 3.
Quyết định còn chờ: Chỉ trình duyệt đoạn hiện trạng đã sửa. Quyết định ưu tiên đầu tư tiếp tục chờ bản đồ đấu nối, chuỗi lưu lượng và chi phí các phương án.

### so-van-hanh.csv

```
metric,value,unit,year,boundary_id
luu_luong_tiep_nhan,6000,m3/ngay,2025,DEMO-RANH-A
cong_suat_thiet_ke,10000,m3/ngay,2025,DEMO-RANH-A
```

### evidence.csv

```
evidence_id,source_id,file_line,metric,value,unit,year,boundary_id,status
E-DEMO-01,S-DEMO-01,2,luu_luong_tiep_nhan,6000,m3/ngay,2025,DEMO-RANH-A,verified
E-DEMO-02,S-DEMO-01,3,cong_suat_thiet_ke,10000,m3/ngay,2025,DEMO-RANH-A,verified
```

### sources.csv

```
source_id,title,owner,path,sha256,version,use
S-DEMO-01,Sổ vận hành minh họa,Nhóm lập dữ liệu giả lập,sources/so-van-hanh.csv,12dce4ee63c93f29fe089b6b9985b92a2c5b0b16d36d476a7fc20879ed6c7b21,v1,synthetic
```

### review.json

```
{
  "section": "HT-NUOCTHAI",
  "base_revision": "v1",
  "issue_id": "R-01",
  "severity": "blocker",
  "claim_v1": "Tỷ lệ nước thải của đô thị được xử lý là 60%.",
  "finding": "Mẫu số là công suất thiết kế. Chưa biết tổng lượng nước thải phát sinh hoặc chất lượng đầu ra.",
  "retest": "Tái tính tỷ lệ sử dụng công suất. Đối chiếu tên chỉ tiêu với tử số, mẫu số. Giữ câu hỏi về nước thải phát sinh ở trạng thái chờ.",
  "revision": "v2",
  "metric_v2": "ty_le_su_dung_cong_suat",
  "value_pct_v2": "60",
  "evidence": ["E-DEMO-01", "E-DEMO-02"],
  "decision": "Chỉ trình duyệt đoạn hiện trạng đã sửa. Quyết định ưu tiên đầu tư tiếp tục chờ bản đồ đấu nối, chuỗi lưu lượng và chi phí các phương án."
}
```
