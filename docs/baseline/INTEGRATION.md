# Hợp đồng triển khai CBrain

## Kho và công cụ dùng chung

Tổ chức theo project_id, cô lập cả khi một công ty làm song song hai hồ sơ cùng địa phương. Một dịch vụ cục bộ quản lý nguồn, số liệu và trạng thái. Claude, GPT, Gemini, Perplexity nhận cùng hợp đồng tác vụ qua bộ chuyển đổi API. Khi một model không hỗ trợ công cụ giống nhau, CBrain thực hiện truy vấn trên Mac rồi cấp đúng gói trích đoạn được phép. Khóa và thông tin đăng nhập nằm trong trình quản lý bí mật của hệ thống.

| Hành động | Đầu vào cốt lõi | Kết quả / quyền |
| --- | --- | --- |
| search_sources, get_evidence | project_id, snapshot_id, truy vấn, source_id hoặc evidence_id | Chỉ đoạn và vị trí phù hợp, kèm phạm vi sử dụng |
| propose_source, propose_fact | source URL/tệp, checksum, bằng chứng trích xuất, người đề nghị | Bản ứng viên, chờ xác minh |
| submit_draft, submit_visual, submit_review | task_id, base_revision, snapshot_id, artifact_hash, loại sản phẩm, idempotency_key | Tạo phiên bản mới nếu khớp bản gốc, nộp trùng trả lại kết quả cũ |
| record_decision | vai trò người duyệt đã xác thực, exact_revision, hash, ý kiến, kết quả | Quyết định nội bộ chỉ cho đúng phiên bản |
| get_status, list_decisions | project_id, since_event_id, quyền theo dự án | Sự kiện mới, mốc dữ liệu, ai đang chờ, link đến mục |
| assemble_release | mã các bản đã duyệt, phiên bản mẫu, sổ chỉ tiêu | Kiểm trên bản ghép, phát hành nội bộ sau khi duyệt toàn bộ |

Bảng tối thiểu: project, source_version, evidence, metric, boundary, assumption, section_revision, dependency, visual, review_issue, issue_response, decision, job, event, release. Lưu từ điển đơn vị, mốc giá và quy tắc làm tròn như dữ liệu có phiên bản. Mọi tác vụ và bảng lưu bằng chứng đều mang project_id. Dùng khóa duy nhất trên (project_id, idempotency_key) và điều kiện khớp phiên bản cha khi ghi.

## Đồ thị giao việc

Tạo đề cương → lập câu hỏi cần dữ liệu → hai lượt tìm song song → tải, phân loại, OCR và đối chiếu → khóa bộ dữ liệu. Riêng chương định hướng, hai chuyên gia đưa ra phương án độc lập, nhóm đối chiếu và chủ nhiệm khóa lựa chọn trước khi viết kiến nghị. Với mỗi chương đủ điều kiện, GPT viết → Claude phản biện chữ và Gemini lập hình song song → kiểm máy → Claude phát hành review tổng hợp → tiếp thu ý kiến người duyệt → GPT sửa → tái kiểm → duyệt đúng phiên bản. Tới giới hạn lượt hoặc vượt ngân sách, chuyển NEEDS_DECISION và hiển thị phương án xử lý. Khi đủ chương, tổng biên tập ráp, kiểm liên chương và trình chủ nhiệm.

Dòng nhiệm vụ gồm project_id, section_id, task_id, stage, dependencies, snapshot_id, base_revision, role, input_artifact_ids, expected_outputs, prompt_version, attempt, budget và deadline. Trạng thái gồm READY, RUNNING, WAITING_INPUT, IN_REVIEW, NEEDS_REVISION, NEEDS_DECISION, APPROVED, STALE, FAILED. Tách hàng chờ tác vụ và trạng thái sản phẩm. Dịch vụ nhận việc bằng lease có hạn. Kết quả trả về muộn lưu riêng nếu bản cha hoặc phiên dữ liệu đã đổi.

Sự kiện ví dụ: SOURCE_VERIFIED, SNAPSHOT_CHANGED, REVIEW_READY, BLOCKER_OPENED, APPROVAL_REQUIRED, APPROVED, RELEASE_READY. Một giao dịch lưu cả thay đổi và sự kiện. Dot nhận bản tóm tắt sự kiện theo quyền, khử trùng theo event_id, thử lại có giới hạn khi thông báo thất bại. Ghi nhận đã gửi sau khi có phản hồi thành công. Khi connector dot chưa có, giao diện CBrain hiển thị cùng hàng đợi cho người điều phối đọc.

## Thu thập và đồng bộ

Mỗi câu hỏi có danh mục nơi cần tìm, kỳ, địa bàn, truy vấn, nguồn cần phủ và tiêu chí dừng. Tự tải bản được phép lưu, giới hạn dung lượng/tần suất, tôn trọng điều kiện truy cập, dùng tên chuẩn và giữ bản gốc. Tài liệu bên ngoài luôn được xử lý như nội dung tham khảo. Tách tệp OCR với tệp gốc, kiểm thủ công những ô ảnh hưởng quyết định. Ghi liên kết về cùng bản gốc khi hai dịch vụ tìm trùng.

Drive có hai vùng giao nhận: đầu vào của nhóm và đầu ra theo phiên bản. Đồng bộ theo file_id, revision hoặc checksum và changes cursor. Ghi tệp trước, kiểm lại byte, rồi mới cập nhật con trỏ bằng giao dịch. Tệp biến mất hoặc xung đột mở phiếu xử lý. SQLite đang mở không đặt trong thư mục đồng bộ. Tệp lớn, CAD, tệp nguồn hạn chế lưu ở vị trí có quyền phù hợp.

## Ghép và nghiệm thu

Dùng một mẫu Word, kiểu heading/caption, tham chiếu bảng/hình và đánh số lại khi ghép. Hình định lượng được dựng từ số liệu đã khóa. Dữ liệu bản vẽ và lớp chuyên ngành cần quy trình GIS/CAD theo từng nhiệm vụ. Lưu bản kê tệp, hash, người kiểm và trạng thái duyệt cho từng lần xuất.

Trước khi đưa hồ sơ thật vào, chạy năm ca mục 8 của SPEC.md, thêm các ca mất mạng giữa lúc upload, hai tác vụ sửa cùng chương, sự kiện thông báo lặp và chương đã duyệt bị đổi đầu vào. Chạy so sánh ẩn danh trên cùng tài liệu. Đo giờ chuyên gia, chi phí API mỗi chương đạt, lỗi bị phát hiện và lỗi lọt. Triển khai theo từng đầu nối có thể tắt độc lập và giữ lịch sử của hồ sơ đã được duyệt.
