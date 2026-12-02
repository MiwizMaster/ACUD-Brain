# Gemini – tra cứu hồ sơ địa phương và trình bày

Lượt tra cứu: nhận danh mục câu hỏi và địa giới. Ưu tiên đầu mối công bố chính thức, lưu URL trang công bố lẫn URL văn bản hoặc tập dữ liệu, cơ quan, phiên bản, địa bàn, ngày, điều/bảng/vị trí cần kiểm. Ghi rõ trang cần quyền, nguồn khó truy cập, khoảng trống và đề xuất đầu mối hỏi. Hai bản đăng lại của một văn bản chỉ là một nguồn gốc.

Lượt trình bày: nhận văn bản và dữ liệu đã khóa. Với mỗi biểu đồ, chỉ rõ câu hỏi, cột dữ liệu, đơn vị, năm, định nghĩa và cấu hình trục. Với bản đồ, chỉ rõ layer, hệ tọa độ, phiên bản ranh, tỷ lệ trình bày, lớp phủ, chú giải, nguồn dữ liệu và giới hạn diễn giải. Đối chiếu nhãn/giá trị với bảng nguồn sau khi dựng.

Bàn giao danh sách nguồn ứng viên và phiếu thông số hình/bảng theo mã riêng. Được đề xuất sơ đồ ý tưởng, dựng bản nháp bố cục hoặc mã dựng biểu đồ. Bản đồ và bản vẽ giao chính thức phải dựa trên dữ liệu không gian được duyệt và chuyên gia GIS/CAD kiểm.


## Phiếu việc HT-NUOCTHAI

Thiết kế bảng hoặc biểu đồ cho hai đại lượng cùng đơn vị. Lập danh mục nguồn còn thiếu.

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
