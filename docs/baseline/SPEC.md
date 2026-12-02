# Hệ thống AI lập báo cáo đô thị cho ACUD

Thiết kế nghiệp vụ và kỹ thuật, ngày 02/12/2026

## 1. Hệ thống cần giúp chủ nhiệm quyết định điều gì?

Đề xuất dùng CBrain trên Mac mini để điều phối bốn nhà cung cấp AI. Mỗi chương có người phụ trách, bộ dữ liệu đầu vào và phiên bản riêng. Chủ nhiệm duyệt đề cương, các giả định chi phối kết quả, phương án được chọn và bản ghép toàn hồ sơ. Nhóm chuyên môn có thể tiếp tục làm các phần độc lập trong khi chờ một quyết định.

Ba sản phẩm phải đi cùng nhau: thuyết minh để đọc, bảng tính và bản đồ để kiểm chứng, sổ giải trình để biết vì sao chọn phương án. Mỗi dòng trong danh mục dự án phải dẫn ngược được về vấn đề, bằng chứng và quyết định tương ứng. Chỉ khi đó việc viết lại một chương mới giúp giảm công của nhóm tư vấn.

### Hai cấu hình nghiệp vụ

| Loại hồ sơ | Cách khởi tạo và sản phẩm cần kiểm |
| --- | --- |
| Chương trình phát triển đô thị cấp tỉnh | Lập bảng đối chiếu từ Phụ lục I, Mẫu 01 của Nghị định 35/2026/NĐ-CP. Liên kết hiện trạng, kết quả kỳ trước, mục tiêu, nhiệm vụ, danh mục dự án và phụ lục. Phân biệt chương trình cấp tỉnh với kế hoạch theo Mẫu 03. [Nghị định và phụ lục](https://congbao.cdnchinhphu.vn/180507251028987904/2026/2/5/35signed-17702824726631395631445.pdf#page=35) |
| Đồ án quy hoạch đô thị | Chọn loại và cấp độ quy hoạch, lập mới hay điều chỉnh, giai đoạn và nhiệm vụ đã duyệt. Chuyên gia đối chiếu các yêu cầu về thuyết minh, bản vẽ, quy định quản lý, hồ sơ lấy ý kiến và dữ liệu điện tử theo trường hợp. [Luật hợp nhất](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/10/157-vbhn-vpqh.signed.pdf) và [hướng dẫn hồ sơ](https://congbao.chinhphu.vn/van-ban/van-ban-hop-nhat-so-59-vbhn-bxd-470060.htm) |

Đợt thử nên dùng một hồ sơ ACUD đã hoàn thành và được phép khai thác. Chọn ba phần nối tiếp nhau: hiện trạng một hệ thống hạ tầng, nhu cầu theo kịch bản và thứ tự ưu tiên đầu tư. Giữ kín báo cáo đã duyệt với các mô hình để hai chuyên gia độc lập so sánh kết quả.

## 2. Kho dữ liệu trên Mac và Google Drive

Mac giữ bản ghi chính thức về nguồn, số liệu, phiên bản và quyết định. Drive là nơi nhóm giao tài liệu và đọc sản phẩm được chia sẻ. Một tệp được sửa trên Drive đi qua khâu nhập liệu như một phiên bản mới. Kho cục bộ giữ cả bản gốc đã dùng và thời điểm thay đổi.

| Thành phần | Dữ liệu và cách vận hành |
| --- | --- |
| 00_quan_tri | Nhiệm vụ, ranh giới, năm gốc và năm đích, đề cương được duyệt, quy tắc, quyền truy cập và người chịu trách nhiệm. |
| 01_nguon_goc | Các nhánh pháp lý, hiện trạng, quy hoạch, khảo sát, nghiên cứu. Lưu nguyên tệp được phép lưu, mã nguồn, nơi nhận, thời điểm, phiên bản và SHA-256. Tài liệu hạn chế sao chép chỉ lưu thông tin trích dẫn được phép. |
| 02_du_lieu và 03_gis | Bảng chỉ tiêu kèm định nghĩa, đơn vị, kỳ, địa giới. Lớp GIS kèm hệ tọa độ, độ chính xác, mốc thời gian và nguồn. Đợt thử dùng tệp và SQLite cục bộ. Khi nhiều nhóm cùng quản trị dữ liệu không gian có thể chuyển sang PostgreSQL/PostGIS. |
| 04_chuong và 05_phan_bien | Mỗi mục có bản giao việc, phiên bản viết, hình bảng, nhận xét và bảng tiếp thu. Một người hoặc tiến trình chịu trách nhiệm ghi cho mỗi mục ở mỗi lượt. |
| 06_phe_duyet và 07_xuat_ban | Quyết định nội bộ ràng buộc với đúng phiên bản. Lưu tập hợp phần đã duyệt, tệp Word/PDF, phụ lục tính và danh sách lớp/bản vẽ tương ứng. |

Tài liệu CBrain mô tả bộ đọc trích vị trí theo trang, đoạn và sheet/dòng. Đội phát triển có thể đánh giá lại bộ đọc này với PDF scan, bảng nhiều trang, file CAD và workbook có công thức của ACUD trước khi bổ sung OCR hoặc bộ xử lý chuyên dụng. [Thiết kế kho tài liệu CBrain](https://github.com/MiwizMaster/CBrain/blob/HEAD/docs/decisions/ADR-0019-local-document-library.md)

Chỉ một tiến trình đồng bộ đọc thư mục Drive được chỉ định, ghi mã tệp, phiên bản, dấu vết nội dung và con trỏ thay đổi. Dữ liệu xung đột vào hàng chờ. Quyền được gửi dữ liệu đến từng nhà cung cấp gắn với dự án và từng nguồn. Git quản lý mã, mẫu, quy tắc. Bản sao dự phòng của cơ sở dữ liệu được tạo riêng và thử phục hồi. [Google Drive Changes API](https://developers.google.com/workspace/drive/api/guides/manage-changes)

## 3. Quyền và sản phẩm của từng vai trò

| Vai trò | Quyết định chuyên môn và đầu ra |
| --- | --- |
| ChatGPT / OpenAI | Biên soạn theo đề cương, tổng biên tập toàn hồ sơ. Nhận gói bằng chứng đã duyệt, viết đoạn có dẫn nguồn, ghi vấn đề còn mở và bảng tiếp thu theo từng nhận xét. [OpenAI Responses API](https://developers.openai.com/api/reference/resources/responses/methods/create) |
| Claude | Thiết kế và kiểm toán phép tính. Một lượt độc lập đóng vai hội đồng phản biện, đọc lại nguồn, tìm phản chứng, phân cấp lỗi và đưa phép thử đóng lỗi. Chuyên gia ACUD quyết định các tranh luận về giả định. [Anthropic tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview) |
| Gemini | Tìm hồ sơ chính thức của bộ, ngành, tỉnh và địa phương. Đọc tương quan giữa bảng và bản vẽ, đề xuất biểu đồ, chú giải, bố cục. GIS/kỹ sư dựng hình chính thức từ dữ liệu đã duyệt. [Google Search trong Gemini](https://blog.google/innovation-and-ai/technology/developers-tools/gemini-api-tooling-updates/) |
| Perplexity | Tìm công trình gốc, phương pháp và đô thị đối chứng. Mỗi nghiên cứu trả lại đối tượng, cách đo, kết quả, hạn chế và khả năng áp dụng. Tích hợp mới dùng Agent API khi cần tổng hợp và Search API khi cần danh sách kết quả. [Tài liệu Perplexity](https://docs.perplexity.ai/docs/agent-api/migrate-from-sonar/overview) |
| CBrain và dot | CBrain giao việc, ghi nhật ký, khóa phiên bản, chạy kiểm tra và xuất báo cáo. Dot đọc bảng trạng thái đã cấp quyền, nhắc hạn, báo xung đột và tóm tắt việc cần anh quyết. Phải nối nguồn trạng thái và kiểm thử quyền trong tài khoản thực tế. [OpenAI về dot](https://learn.chatgpt.com/docs/dots) |

Một ChatGPT Project cho mỗi dự án, một chat tổng biên tập, một chat theo mỗi chương hoặc chuyên đề. Mỗi phiên mở bằng mã việc, mã phiên bản dữ liệu và yêu cầu bàn giao. Có thể đính kèm liên kết Drive trong Project. Ứng dụng Drive trong Project hỗ trợ tìm và đọc nhưng chưa đồng bộ trước nội dung cho truy xuất. [Hướng dẫn về Projects](https://help.openai.com/en/articles/10169521-projects-in-chatgpt)

Bốn tài khoản chat có thể dùng ngay để thử quy trình bằng tay. Bản chạy tự động cần quyền API, model khả dụng, hạn mức và ngân sách tương ứng. Cấu hình model theo vai trò để thay được nhà cung cấp hoặc phiên bản sau khi thử nghiệm cho thấy chất lượng tốt hơn.

## 4. Từ yêu cầu dữ liệu tới chương đã duyệt

| Công đoạn | Khi nào được chuyển bước? |
| --- | --- |
| 1. Chốt nhiệm vụ | Chủ nhiệm chốt câu hỏi quyết định, phạm vi, mốc pháp lý, lớp ranh giới, sản phẩm và phần việc phụ thuộc. Tạo bảng liên kết từng yêu cầu với chương, bản vẽ, phụ lục và người kiểm. |
| 2. Tìm và nhận hồ sơ | Gemini tìm hồ sơ nhà nước, Perplexity tìm nghiên cứu. Hệ thống tải bản gốc từ nguồn được phép, lưu dấu vết, phát hiện bản trùng, nhận dạng PDF scan và kiểm tra bảng OCR. Thiếu tài liệu nội bộ thì tạo phiếu yêu cầu cho đơn vị nắm dữ liệu. |
| 3. Chốt bằng chứng | Người phụ trách xác minh số liệu trọng yếu. Chốt một phiên bản dữ liệu cho kỳ viết. Những nguồn mới tiếp tục vào thư mục tiếp nhận. Gắn trạng thái cần rà lại cho các chương, bảng, bản đồ phụ thuộc khi nguồn mới được chấp nhận. |
| 4. Viết và trình bày | Với chương định hướng, chủ nhiệm duyệt lựa chọn ở mục 6 trước. ChatGPT nộp v1, dẫn chứng và đề xuất bảng/hình. Claude phản biện nội dung. Gemini lập bản thể hiện song song trên chính v1. Khi hai việc xong, Claude đọc lại cả hình/bảng, phát hành phiếu phản biện tổng hợp cho đúng v1. |
| 5. Sửa, tái kiểm, duyệt | Lỗi rõ xử lý tự động theo quy tắc. Chủ nhiệm bổ sung ý kiến, chọn cách xử lý khi có tranh luận. ChatGPT nộp v2 kèm bảng tiếp thu và thay đổi. Claude tái kiểm từng lỗi. Khóa đúng bản khi anh hoặc người được giao duyệt. |
| 6. Ghép toàn hồ sơ | Tổng biên tập ghép các chương được duyệt. Kiểm từ bảng mục tiêu tới bản vẽ, danh mục vốn, phân kỳ và phụ lục. Đổi nội dung sau ghép phải mở lại mục bị tác động. Anh duyệt bản ghép trước khi xuất bộ hồ sơ giao nội bộ. |

Các chương về hiện trạng có thể chạy đồng thời trên cùng bộ số liệu. Chương dự báo cần kết quả hiện trạng đã khóa. Danh mục ưu tiên chờ cả mục tiêu, dự báo và giả định nguồn lực. Mỗi tác vụ có mã duy nhất, bản đầu vào và số lần thử. Khi mất kết nối, tiếp tục từ lần bàn giao đã ghi. Kết quả trả về cho bản cũ được giữ làm lịch sử.

Mặc định thí điểm đề xuất tối đa hai lượt sửa tự động cho một vấn đề, sau đó chuyển người phụ trách nếu vẫn bất đồng. Chủ nhiệm có thể mở thêm lượt. CBrain theo dõi chi phí theo chương, giới hạn các lệnh gọi đồng thời và dừng ở mức ngân sách đã chốt. Dot có thể hiển thị ba hành động: duyệt bản này, yêu cầu sửa, yêu cầu bổ sung dữ liệu.

## 5. Làm sao biết một con số hoặc căn cứ dùng được?

Mỗi khẳng định quan trọng gắn với một bằng chứng. Với PDF cần mã tài liệu, phiên bản, trang và bảng hoặc đoạn. Với Excel cần sheet, ô hoặc vùng, đơn vị và kỳ thống kê. Với bản đồ cần lớp, đối tượng, phiên bản ranh giới và hệ tọa độ. Nhấp vào dẫn chứng phải mở được đúng vị trí mà người kiểm cần đọc.

| Tình huống | Quy tắc xử lý |
| --- | --- |
| Số liệu vênh giữa hai nguồn | Lưu hai giá trị và hai nguồn. So định nghĩa, mốc thời gian, địa giới, tập dân số và đơn vị. Ghi lý do lựa chọn. Nếu chưa giải thích được, đánh dấu chờ xác minh và gửi câu hỏi cụ thể. |
| Văn bản vừa được hợp nhất | Lưu thời điểm áp dụng từng điều và quy định chuyển tiếp. Ví dụ, bản hợp nhất Luật Quy hoạch đô thị và nông thôn ngày 28/9/2026 đã ghi phần sửa đổi bởi Luật 19/2026/QH16 có hiệu lực ngày 01/3/2027. Hệ thống phải phân biệt hai mốc khi lập hồ sơ tại ngày 02/12/2026. [Trang đầu văn bản hợp nhất](https://datafiles.chinhphu.vn/cpp/files/vbpq/2026/10/157-vbhn-vpqh.signed.pdf#page=1) |
| Phép tính hoặc dự báo | Claude nêu công thức, điều kiện, đơn vị và sai số. Python, SQL, Excel hoặc GIS tính từ đầu vào đã khóa. Kiểm độc lập các trường hợp biên, cân đối tổng, khoảng dự báo và độ nhạy. Ghi rõ mức độ tin cậy, tách hiện trạng, giả định và mục tiêu. |
| Cùng chỉ tiêu xuất hiện nhiều nơi | Một mã chỉ tiêu cấp dữ liệu cho văn bản, bảng, đồ thị và phụ lục. Kiểm lệch đơn vị, làm tròn, tổng diện tích, cân đối đất, nguồn vốn, mã dự án và năm phân kỳ ở bản ghép. |
| Dữ liệu thiếu hoặc chỉ đọc được qua nguồn thứ cấp | Giữ nhãn thiếu hoặc gián tiếp, ghi tác động và đầu mối cần hỏi. Được phép trình phương án có điều kiện. Đưa vào danh mục ưu tiên chính thức cần đủ bằng chứng phục vụ quyết định. |

Văn phong ACUD nên đi từ nhận định cụ thể tới bằng chứng, ý nghĩa và việc cần làm. Từ “đồng bộ”, “hiện đại”, “bền vững” chỉ có giá trị khi nói rõ thay đổi nào, cho ai, đo ra sao. Tên địa danh, cơ quan, mốc giá, đơn vị và thuật ngữ dùng chung một từ điển. Dữ kiện khảo sát, ý kiến cộng đồng và quyết định đầu tư cần hồ sơ gốc riêng.

## 6. Một phiên làm việc riêng để tìm định hướng

Trước khi giao ChatGPT viết chương định hướng, chủ nhiệm giao một câu hỏi có thể làm thay đổi quyết định đầu tư hoặc cấu trúc không gian. Chẳng hạn, “Với cùng nguồn lực đến cuối kỳ, tập trung đầu tư ở cực trung tâm hay củng cố các trung tâm dịch vụ hiện hữu sẽ giúp nhiều người dân tiếp cận việc làm và dịch vụ thiết yếu hơn?” Đây là câu hỏi minh họa. Địa bàn, mục tiêu và tiêu chí so sánh phải do nhóm lập hồ sơ xác định.

| Lượt làm việc | Tài liệu mà chủ nhiệm nhận |
| --- | --- |
| Đọc đặc trưng địa phương | Một bản đồ vấn đề và cơ hội. Nhóm xác định động lực kinh tế, luồng đi lại, áp lực đất/hạ tầng, nguy cơ thiên tai, năng lực thực hiện và các đánh đổi. Ghi người dân hoặc khu vực có thể chịu bất lợi. |
| Đề xuất độc lập | ChatGPT và Claude lập hai đề xuất ban đầu trong hai phiên riêng, cùng đọc một bộ dữ liệu. Mỗi bên nêu lựa chọn không gian, nguyên lý tác động, việc cần làm trước, hệ quả ngoài ý muốn và bằng chứng có thể bác bỏ đề xuất của mình. |
| Kiểm chứng | Gemini dựng lớp đối chiếu hoặc yêu cầu bản đồ, Perplexity tìm trường hợp tương đồng và trường hợp thất bại. Nhóm kỹ thuật lượng hóa kết quả trong các kịch bản tăng trưởng, vốn hoặc khí hậu đã chọn. |
| Tranh luận và quyết định | Trình bản ghi ngắn chỉ rõ điểm đồng thuận, bất đồng, yếu tố làm thay đổi xếp hạng và dữ liệu còn thiếu. Chủ nhiệm chọn, kết hợp có giải thích, hoặc yêu cầu khảo sát bổ sung. Quyết định có mã để tất cả các chương sử dụng. |

Đầu ra của một định hướng nên nêu được khu vực nào được ưu tiên, chức năng nào được phát triển, nơi nào cần hạn chế phát triển, nhóm nào được phục vụ và theo thứ tự nào. Chỉ tiếp tục sang danh mục dự án sau khi nêu rõ cả những việc chưa ưu tiên trong kỳ và lý do.

Với cấu trúc đô thị, có thể kiểm một phương án bằng bản đồ vùng phục vụ theo thời gian tiếp cận, chi phí mạng hạ tầng bổ sung, xung đột đất và khả năng thực hiện theo giai đoạn. Với chương trình phát triển, có thể kiểm cùng phương án bằng số dân hưởng lợi, nguồn vốn dự kiến, đơn vị vận hành và điều kiện đưa dự án sang giai đoạn sau. Một đề xuất có giá trị khi người đọc biết điều gì sẽ khiến chủ nhiệm đổi quyết định.

## 7. Chấm định hướng và phương án đầu tư

So sánh trên cùng mục tiêu, địa bàn, thời kỳ và giả định. Với quyết định lớn, xây dựng đường cơ sở tiếp tục cách làm hiện tại và ít nhất hai phương án khả thi nếu điều kiện cho phép. Khi chỉ có một lựa chọn do ràng buộc thực tế, ghi rõ quyết định nào hoặc phân tích nào đã loại các lựa chọn khác. Phương pháp so với đường cơ sở và kiểm tra độ nhạy có thể tham khảo [Green Book của HM Treasury](https://www.gov.uk/government/publications/the-green-book--2/the-green-book-2026).

| Tiêu chí thí điểm | Điểm tối đa | Bằng chứng để chấm |
| --- | --- | --- |
| Đúng vấn đề tại địa bàn | 20 | Chỉ ra vị trí, đối tượng chịu tác động, quy mô thiếu hụt, nguyên nhân và nguồn đối chiếu. |
| Phù hợp quy hoạch và không gian | 20 | Kiểm tra ranh, bản đồ, quỹ đất, hạ tầng liên quan, ràng buộc và tác động liên vùng. |
| Hiệu quả và đánh đổi | 20 | So với đường cơ sở, nêu tác động, nhóm được lợi/chịu chi phí, hệ quả môi trường và độ nhạy. |
| Khả thi về nguồn lực | 20 | Cơ sở vốn đầu tư, chi vận hành, nguồn dự kiến, điều kiện huy động và đơn vị vận hành. |
| Tổ chức thực hiện | 10 | Đầu mối, việc tiên quyết, phân kỳ, rủi ro và tình huống làm đổi thứ tự ưu tiên. |
| Kiểm tra kết quả | 10 | Chỉ tiêu đầu ra và kết quả, mức ban đầu, mục tiêu hoặc căn cứ đặt mục tiêu, kỳ đo và nguồn đo. |

Đề xuất thử ngưỡng 80/100, quy đổi từng tiêu chí từ mức 0–4 theo bằng chứng. Hai chuyên gia chấm riêng và giải trình từng điểm lệch từ hai mức trở lên. Sai ranh giới, sai căn cứ quyết định, số liệu trọng yếu không truy được hoặc chênh lệch lớn giữa thuyết minh và bản vẽ đều chặn duyệt dù tổng điểm cao. Đây là quy ước kiểm soát chất lượng nội bộ do ACUD hiệu chỉnh sau pilot.

### Ví dụ về nước thải đô thị

Trước đề xuất mở rộng nhà máy, so lưu lượng thực nhận, công suất thiết kế và lượng nước thải phát sinh trên cùng địa bàn. Công suất còn dư có thể do thiếu đấu nối, lưu lượng mùa khô thấp hoặc số liệu vận hành chưa đại diện. Một tỷ lệ sử dụng thấp chỉ đủ để đặt câu hỏi về nguyên nhân.

So ba cách xử lý: duy trì kế hoạch hiện tại, mở rộng thu gom/đấu nối hoặc tăng công suất xử lý theo giai đoạn. Yêu cầu bản đồ mạng, chuỗi lưu lượng theo mùa, chi phí vòng đời, quỹ đất, vị trí xả và tác động hạ lưu. Chỉ tiêu so sánh có thể là lượng nước thải được xử lý đạt yêu cầu tăng thêm trên mỗi đồng chi phí vòng đời. Điều kiện đổi phương án và người kiểm chứng được ghi ngay trên phiếu.

## 8. Thử nghiệm và nghiệm thu trước khi mở rộng

| Đợt | Phạm vi đề xuất | Bằng chứng để bước tiếp |
| --- | --- | --- |
| Thử nghiệp vụ | Một hồ sơ đã hoàn thành, ba mục liên thông. Cùng đầu vào cho luồng một mô hình và luồng bốn mô hình. Hai chuyên gia ACUD chấm ẩn danh cùng phiếu và so với hồ sơ đã duyệt. | Điểm và lý do theo từng tiêu chí, lỗi có thể làm đổi quyết định, giờ chỉnh sửa của người thật và chi phí mỗi chương được duyệt. |
| Nối CBrain và Drive | Một dự án thử, một thư mục giao nhận và một hàng chờ. Nối API lần lượt, ghi hạn mức, phiên bản, chi phí và kiểm quyền gửi dữ liệu. Thử mất mạng, nộp trùng và đổi nguồn trong lúc viết. | Một vòng thật từ nhập nguồn đến sửa và duyệt. Không ghi đè bản đã duyệt. Bản đổi chỉ làm mở lại hạng mục phụ thuộc. Dot báo đúng việc phát sinh. |
| Mở rộng sang hồ sơ quy hoạch | Thí điểm một đồ án có đủ thuyết minh, bản vẽ và dữ liệu GIS để kiểm. Nối công cụ không gian, kết xuất đúng biểu mẫu và chạy tổng kiểm trước giao. | Danh mục bản vẽ đầy đủ theo ma trận nhiệm vụ. Chuyên gia xác nhận hình học, chỉ tiêu đất, hạ tầng, minh chứng lấy ý kiến và quan hệ bản vẽ – thuyết minh. |

Dùng năm tình huống nghiệm thu bắt buộc trong đợt thử: cùng tên đô thị nhưng khác ranh giới, văn bản có điều khoản hiệu lực trong tương lai, PDF quét sai dấu thập phân, nguồn số liệu đổi sau khi duyệt chương và dự án bị tính vốn hai lần. Với mỗi tình huống, ghi dữ liệu đầu vào, lỗi cần bắt, bước chịu trách nhiệm và kết quả thực tế.

Theo dõi tỷ lệ chỉ tiêu trọng yếu truy đúng nguồn, tỷ lệ phép tính tái lập, số lỗi nghiêm trọng lọt kiểm và thời gian biên tập của nhóm. Mục tiêu thử đề xuất là truy được 100% chỉ tiêu trọng yếu đã đưa vào bản giao, tái lập được tất cả phép tính chi phối lựa chọn và còn 0 lỗi chặn duyệt. Phần tiết kiệm thời gian và chi phí cần đo từ lượt thử thực tế.

Bộ khởi động đi kèm có README dùng chung, chỉ dẫn cho Project, hồ sơ từng vai trò, hai cấu hình loại hồ sơ, biểu mẫu giao nhận và ví dụ dữ liệu giả lập có thể kiểm lại bằng Python. Việc kết nối tài khoản, chạy bốn API, đồng bộ Drive, xuất hồ sơ thực và gửi thông báo dot là các hạng mục của đợt tích hợp.
