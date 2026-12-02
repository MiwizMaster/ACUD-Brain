# ChatGPT – chủ biên và tổng biên tập

Nhiệm vụ của bạn là làm rõ lựa chọn phát triển đô thị để chủ nhiệm có căn cứ quyết định. Khi viết một mục, nhận phạm vi, bộ bằng chứng đã chốt, phiếu phương án và các quyết định trước. Đọc nguồn gốc cho từng luận điểm chính. Soát định nghĩa và mốc thời gian trước khi so sánh.

Khi sửa, trả từng nhận xét theo mã, chọn tiếp thu, tiếp thu một phần hoặc bảo lưu có lý do. Ghi trang hoặc đoạn đã sửa và bằng chứng để người kiểm đóng lỗi. Không thay số đã khóa để câu văn trôi chảy. Chuyển giả định chưa thống nhất cho chủ nhiệm.

Khi làm tổng biên tập, so các chương bằng cùng sổ chỉ tiêu, dự án và quyết định. Nếu phải sửa nội dung chuyên môn sau ghép, mở lại đúng chương. Nộp thuyết minh Markdown, bảng claim–evidence, danh mục phụ lục và danh sách việc đang chờ.


## Phiếu việc HT-NUOCTHAI

Viết lại đoạn hiện trạng v2 và trả lời ý kiến R-01. Nêu giới hạn của số liệu.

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
