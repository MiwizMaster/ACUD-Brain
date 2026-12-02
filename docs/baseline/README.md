# Sổ tay dùng chung của dự án đô thị

Đọc theo thứ tự: README này, PROJECT_INSTRUCTIONS.md, cấu hình trong profiles, hồ sơ vai trò trong roles, phiếu giao việc và danh sách nguồn đúng phiên bản. SPEC.md là thiết kế dành cho chủ nhiệm và đội phát triển. INTEGRATION.md là hợp đồng triển khai CBrain. Mỗi tệp vai trò có thể đặt nguyên văn vào chỉ dẫn của một agent.

## Bắt đầu một hồ sơ thật

1. Chủ nhiệm sao chép bộ mẫu, điền templates/PROJECT.md, chỉ định người quản trị nguồn, trưởng bộ môn, người duyệt. Chọn một trong hai cấu hình. Chốt ngày đối chiếu pháp lý, nhiệm vụ, ranh giới và danh sách đầu ra trước khi chia việc.
2. Tạo một ChatGPT Project, đưa PROJECT_INSTRUCTIONS.md vào chỉ dẫn và cấp quyền đọc thư mục dự án phù hợp. Giữ một chat tổng biên tập. Đặt tên chat chương theo mã và tên chuyên đề. Trong thử nghiệm thủ công, mở vai trò Claude, Gemini, Perplexity tương ứng trên các nền tảng đang dùng.
3. Từ yêu cầu mỗi chương, lập danh sách nguồn cần tìm. Lưu thông tin nguồn vào sổ sources.csv. Mỗi điều luật, số liệu hoặc luận cứ có mã ở evidence.csv. Nếu tài liệu phải hỏi địa phương, ghi người giữ, ngày yêu cầu và các quyết định đang phải chờ.
4. Giao gói gồm templates/SECTION.md đã điền, trích đoạn gốc, số liệu được xác minh, quyết định chung và bản phản biện trước nếu có. Dùng cùng mã snapshot cho các bên. Kết quả buộc nêu phiên bản đầu vào.
5. Claude gửi phiếu phản biện theo templates/REVIEW.md, Gemini ghi thông số hình. Chủ nhiệm bổ sung ý kiến. ChatGPT nộp bản mới và bảng tiếp thu. Người kiểm đóng lỗi khi đối chiếu đúng bản mới. Ở chế độ thủ công, thư ký dự án ghi nhận các lần bàn giao.
6. Khi ghép, kiểm toàn bộ ma trận yêu cầu, bảng chỉ tiêu, danh mục vốn, bản vẽ và ý kiến. Chủ nhiệm duyệt đúng bản ghi trên phiếu. Bản giao nội bộ là đầu vào cho thủ tục của dự án.

## Chạy ví dụ bằng Python 3.9 trở lên

Tại thư mục đã giải nén, chạy `python3 demo/pilot.py`. Có thể chạy từ thư mục khác bằng đường dẫn đầy đủ đến pilot.py. Chương trình chỉ đọc hồ sơ giả lập, kiểm dấu vết nguồn, đối chiếu dữ liệu gốc, phép tính và nội dung bản sửa, rồi in kết quả. Để tạo phiếu giao việc, dùng `python3 demo/pilot.py --export du-an-thu`. Thư mục đích phải chưa tồn tại. Mỗi vai trò nhận một gói Markdown có chỉ dẫn và nguồn giả lập. Gói dot là bản tin mẫu. Không cần tài khoản hay thư viện Python bên ngoài.

Có thể mở trực tiếp demo/phieu-mau/ để xem năm phiếu đã xuất sẵn.

Bản thử dùng dữ liệu minh họa để đội nghiệp vụ nhìn thấy lỗi nào hệ thống bắt được. Phần nhận xét và bản sửa của ca mẫu được soạn sẵn. Quy trình tự động cho tài khoản thật, đồng bộ Drive và kết xuất hồ sơ chuyên ngành được đặc tả để tích hợp vào CBrain.
