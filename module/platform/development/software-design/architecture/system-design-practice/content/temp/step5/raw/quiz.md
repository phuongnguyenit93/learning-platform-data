Câu 1: Một dịch vụ nhận 8,64 triệu yêu cầu mỗi ngày và lưu lượng phân bố đều. QPS trung bình gần nhất là bao nhiêu?
A. Khoảng 100 yêu cầu mỗi giây theo số liệu ngày.
B. Khoảng 1.000 yêu cầu mỗi giây theo số liệu ngày.
C. Khoảng 10 yêu cầu mỗi giây theo số liệu ngày.
D. Khoảng 864 yêu cầu mỗi giây theo số liệu ngày.
Đáp án đúng: A

Câu 2: Một ứng dụng có 10 triệu người dùng hoạt động/ngày, mỗi người đọc bảng tin 10 lần và tải phân bố đều. QPS đọc trung bình là bao nhiêu?
A. Gần 11.600 lượt đọc mỗi giây trong ngày.
B. Gần 1.160 lượt đọc mỗi giây trong ngày.
C. Gần 116 lượt đọc mỗi giây trong ngày.
D. Gần 10.000 lượt đọc mỗi giây trong ngày.
Đáp án đúng: B

Câu 3: QPS trung bình được ước lượng là 400 và hệ số tải đỉnh bằng 8. Công suất xử lý tải đỉnh tối thiểu cần xét là bao nhiêu?
A. Khoảng 800 yêu cầu mỗi giây ở giờ đỉnh.
B. Khoảng 4.800 yêu cầu mỗi giây ở giờ đỉnh.
C. Khoảng 50 yêu cầu mỗi giây ở giờ đỉnh.
D. Khoảng 3.200 yêu cầu mỗi giây ở giờ đỉnh.
Đáp án đúng: D

Câu 4: Dịch vụ tạo một triệu bản ghi mỗi ngày, mỗi bản ghi trung bình 2 KB, không tính index và bản sao. Dung lượng thô mỗi ngày khoảng bao nhiêu?
A. Khoảng 20 GB dữ liệu mới mỗi ngày theo hệ thập phân.
B. Khoảng 200 MB dữ liệu mới mỗi ngày theo hệ thập phân.
C. Khoảng 2 TB dữ liệu mới mỗi ngày theo hệ thập phân.
D. Khoảng 2 GB dữ liệu mới mỗi ngày theo hệ thập phân.
Đáp án đúng: D

Câu 5: Kho dữ liệu có 5 TB dữ liệu thô và nhân bản ba bản đầy đủ, chưa tính chỉ mục và dự phòng. Dung lượng lưu bản sao tối thiểu khoảng bao nhiêu?
A. Khoảng 5 TB cho ba bản dữ liệu đầy đủ.
B. Khoảng 15 TB cho ba bản dữ liệu đầy đủ.
C. Khoảng 10 TB cho ba bản dữ liệu đầy đủ.
D. Khoảng 25 TB cho ba bản dữ liệu đầy đủ.
Đáp án đúng: B

Câu 6: Ở trạng thái ổn định, dịch vụ xử lý 200 yêu cầu/giây và mỗi yêu cầu ở hệ thống trung bình 0,5 giây. Số yêu cầu đang xử lý trung bình gần bao nhiêu?
A. Khoảng 100 yêu cầu đồng thời theo Little's Law.
B. Khoảng 400 yêu cầu đồng thời theo Little's Law.
C. Khoảng 200 yêu cầu đồng thời theo Little's Law.
D. Khoảng 50 yêu cầu đồng thời theo Little's Law.
Đáp án đúng: A

Câu 7: Dịch vụ trả 10.000 response mỗi giây, mỗi response 2 KB và không tính overhead giao thức. Băng thông dữ liệu đầu ra gần bao nhiêu?
A. Khoảng 2 MB mỗi giây trước overhead giao thức.
B. Khoảng 20 MB mỗi giây trước overhead giao thức.
C. Khoảng 200 MB mỗi giây trước overhead giao thức.
D. Khoảng 5 MB mỗi giây trước overhead giao thức.
Đáp án đúng: B

Câu 8: Một API có yêu cầu p95 độ trễ dưới 300 ms nhưng nhóm chỉ báo thời gian phản hồi trung bình. Thông tin nào cần ưu tiên để đánh giá mục tiêu?
A. Đo p95 theo endpoint trên lưu lượng đại diện.
B. Đo trung bình tổng hợp từ các endpoint đang chạy.
C. Đo CPU trung bình của máy chủ trong giờ cao điểm.
D. Đo số request hoàn tất mỗi phút của toàn cụm.
Đáp án đúng: A

Câu 9: Dịch vụ rút gọn URL chạy nhiều instance và cần tạo mã ngắn không trùng mà không dựa vào một bộ đếm cục bộ. Phương án nào đáng tin nhất?
A. Tăng biến đếm riêng từng instance rồi ghi ngay.
B. Lấy vài ký tự đầu của URL đích để dùng làm mã.
C. Mã ngẫu nhiên với unique constraint và retry.
D. Lấy thời điểm theo giây làm mã cho mọi URL mới.
Đáp án đúng: C

Câu 10: URL rút gọn có thể được người dùng thay đổi đích sau khi tạo và các trình duyệt có cache. Kiểu redirect nào nên ưu tiên?
A. Redirect tạm thời như 302 để hạn chế cache lâu.
B. Redirect vĩnh viễn 301 cho mọi lần truy cập.
C. Trả 200 kèm HTML tự chuyển trang qua script.
D. Trả 304 dù chưa có điều kiện cache từ client.
Đáp án đúng: A

Câu 11: Một URL rút gọn trỏ tới địa chỉ bất biến, nhưng đội ngũ muốn sửa đích sau này. Rủi ro chính khi dùng 301 sớm là gì?
A. Server bắt buộc tạo mã mới khi nhận mã URL cũ.
B. Proxy phải đọc toàn bộ nội dung URL đích mới chạy.
C. Database tự khóa record sau response đầu tiên.
D. Client giữ redirect 301 cũ nên không hỏi server.
Đáp án đúng: D

Câu 12: Tỷ lệ đọc mã ngắn rất cao, ít thay đổi URL đích và một số mã thường xuyên được truy cập. Tầng tối ưu nào hợp lý nhất?
A. Cache mã–đích có TTL và invalidate khi đổi.
B. Cache mọi request tạo mã rồi bỏ truy vấn ghi DB.
C. Chỉ mở rộng số worker ghi mà bỏ qua đường đọc.
D. Đẩy mọi lượt redirect qua hàng đợi xử lý nền.
Đáp án đúng: A

Câu 13: Bảng ánh xạ URL cần bảo đảm hai yêu cầu không ghi cùng short_code dù có nhiều writer. Ràng buộc nào nên đặt trong database?
A. Index thường trên trường created_at của mọi link.
B. Foreign key từ short_code đến mã người dùng.
C. Unique index trên trường short_code để chặn trùng.
D. Check constraint chỉ kiểm tra độ dài URL đích.
Đáp án đúng: C

Câu 14: Một hệ thống cấp mã URL ở nhiều vùng địa lý và không muốn hai vùng tạo trùng khóa. Cách tổ chức ID nào có cơ sở tốt nhất?
A. Đặt mỗi vùng một biến đếm bắt đầu từ số một.
B. Dùng cùng timestamp giây cho tất cả vùng chạy.
C. ID phân tán kèm kiểm tra khóa duy nhất.
D. Cắt cố định vài ký tự của tên vùng làm khóa.
Đáp án đúng: C

Câu 15: Mỗi lượt redirect cần ghi sự kiện analytics, nhưng mục tiêu p95 redirect rất thấp và thống kê chấp nhận trễ. Thiết kế nào thích hợp?
A. Commit phân tích chi tiết trước khi trả redirect.
B. Đưa sự kiện qua queue, ghi thống kê bất đồng bộ.
C. Gọi dịch vụ tổng hợp dữ liệu đồng bộ mỗi lượt.
D. Cập nhật một bản ghi thống kê chung có khóa.
Đáp án đúng: B

Câu 16: Người dùng xóa một short link nhưng cache tại nhiều node vẫn còn ánh xạ cũ. Thiết kế nào giảm nguy cơ phục vụ link đã xóa?
A. Chỉ thêm cache mới và chờ dung lượng tự đầy.
B. Invalidate cache và giữ TTL giới hạn.
C. Đổi mã định danh của database sau khi xóa link.
D. Tăng thời gian TTL để giảm số lần đọc DB.
Đáp án đúng: B

Câu 17: Client tạo short link gửi lại sau timeout và yêu cầu không được tạo nhiều link trùng thao tác. Hướng xử lý nào phù hợp?
A. Dùng POST lại với mã mới trong mỗi lần retry.
B. Xóa bản ghi cũ nếu phát hiện cùng URL nguồn.
C. Lưu idempotency key gắn với kết quả tạo link.
D. Chỉ tăng timeout đọc mà không lưu dấu request.
Đáp án đúng: C

Câu 18: Một trang rút gọn URL cho nhập URL đích không tin cậy và bị lợi dụng chuyển hướng tới trang giả mạo. Biện pháp nào phù hợp nhất?
A. Cho phép mọi URL rồi xóa log để giảm chi phí.
B. Kiểm tra scheme, áp dụng chính sách chống lạm dụng.
C. Chỉ kiểm tra độ dài mã rút gọn do server cấp.
D. Chặn toàn bộ redirect nếu URL chứa query string.
Đáp án đúng: B

Câu 19: Ứng dụng nhắn tin yêu cầu giữ thứ tự tin trong cùng cuộc hội thoại khi nhiều thiết bị gửi đồng thời. Khóa tổ chức thứ tự nào phù hợp?
A. Sắp tin theo đồng hồ từng thiết bị gửi độc lập.
B. Sắp tin theo thời gian client nhận sự kiện socket.
C. Sequence thống nhất theo từng conversation.
D. Sắp tin theo độ dài nội dung được truyền lên.
Đáp án đúng: C

Câu 20: Client nhắn tin retry sau mất kết nối và server có thể đã lưu tin trước lần retry. Cách nào giảm tin nhắn trùng?
A. Gắn message_id mới cho mỗi lần gửi lại request.
B. Tự xóa tin cũ nhất khi nhận thêm tin từ client.
C. Chỉ dùng timestamp đến giây để nhận diện tin.
D. Message ID ổn định, lưu tin idempotent.
Đáp án đúng: D

Câu 21: Một API gửi tin đã lưu bền vững vào database nhưng người nhận hiện đang offline. Response gửi tin nên phản ánh điều gì?
A. Xác nhận đã được người nhận đọc ngay khi lưu.
B. Chờ người nhận online rồi mới trả mọi response.
C. Xác nhận mọi thiết bị đã nhận dù chưa đồng bộ.
D. Xác nhận lưu bền, tách trạng thái giao tin.
Đáp án đúng: D

Câu 22: Thiết bị nhắn tin offline nhiều giờ rồi kết nối lại và cần lấy các tin chưa nhận mà không quét toàn bộ lịch sử. API nào phù hợp?
A. Đồng bộ theo cursor/sequence đã nhận gần nhất.
B. Lấy một trang tin cuối mà không theo vị trí cũ.
C. Gửi lại tất cả tin của mọi hội thoại mỗi lần.
D. Chỉ gửi tin sinh ra sau thời điểm đăng nhập mới.
Đáp án đúng: A

Câu 23: Ứng dụng chat cần nhận tin gần thời gian thực trên kết nối lâu dài và phát hiện mất kết nối. Lựa chọn nào phù hợp?
A. WebSocket kèm heartbeat và luồng đồng bộ lại.
B. HTTP GET định kỳ với chu kỳ một giờ cố định.
C. HTTP POST đơn độc cho mọi bản tin từ server.
D. Chỉ dựa vào cache trình duyệt để nhận tin mới.
Đáp án đúng: A

Câu 24: Một nhóm muốn lưu trạng thái đã đọc hội thoại cho từng thành viên mà không ghi một bản ghi cho mỗi tin đã đọc. Mô hình nào hợp lý?
A. Chỉ lưu một cờ đã đọc chung cho tất cả thành viên.
B. Tăng số lượt truy cập khi người dùng mở hội thoại.
C. Lưu một timestamp chung cho mọi hội thoại khác nhau.
D. Lưu last_read_sequence theo user và conversation.
Đáp án đúng: D

Câu 25: Lịch sử tin nhắn được truy xuất theo hội thoại và thứ tự tăng dần, với dữ liệu rất lớn. Khóa truy vấn nào thuận tiện?
A. Chỉ mục ghép user_name và độ dài của nội dung.
B. Chỉ mục trên nội dung text của toàn bộ tin nhắn.
C. Chỉ mục ngẫu nhiên trên vị trí mỗi lần request.
D. Chỉ mục ghép conversation_id và sequence tăng.
Đáp án đúng: D

Câu 26: Một ứng dụng chat cho gửi video lớn và cần tránh đưa payload lớn trực tiếp vào bảng messages. Thiết kế nào phù hợp?
A. Lưu toàn bộ video trong cột text của messages.
B. Lưu tệp ở object storage và metadata ở database.
C. Gắn video vào cookie phiên của người gửi tin.
D. Lưu tệp vào memory của một websocket worker.
Đáp án đúng: B

Câu 27: Nhóm chat có một triệu thành viên, và cơ chế gửi tạo một bản tin riêng cho mỗi thành viên khi viết. Đánh đổi nào đáng cân nhắc?
A. Tăng số bản sao tin cho mỗi thành viên trong nhóm.
B. Ghi toàn bộ dữ liệu thành một transaction lớn.
C. Chuyển fanout nhóm cực lớn sang đọc khi cần.
D. Tạo một websocket kết nối tới mọi thành viên.
Đáp án đúng: C

Câu 28: Ứng dụng nhắn tin yêu cầu cả nhà vận hành server cũng không đọc được nội dung tin. Hướng bảo vệ nào đáp ứng yêu cầu?
A. Chỉ mã hóa HTTPS giữa ứng dụng và máy chủ.
B. Mã hóa đầu cuối với khóa giải mã ở thiết bị.
C. Chỉ mã hóa ổ đĩa lưu tin trên máy chủ dữ liệu.
D. Chỉ giới hạn quyền đọc bảng messages của admin.
Đáp án đúng: B

Câu 29: Một bảng tin có người dùng đăng vài lần/ngày và rất nhiều người theo dõi, nhưng phần lớn người dùng bình thường có ít follower. Chiến lược nào phù hợp?
A. Chỉ fanout-on-write cho mọi người đăng không giới hạn.
B. Chỉ tạo toàn bộ feed tại mỗi request đọc của mọi user.
C. Hybrid fanout theo số follower của người đăng.
D. Gửi toàn bộ bài mới đến từng thiết bị cùng lúc.
Đáp án đúng: C

Câu 30: Một tài khoản nổi tiếng có 20 triệu follower đăng nhiều bài và fanout-on-write gây đột biến ghi. Phương án giảm tải nào hợp lý?
A. Tổng hợp bài của tài khoản lớn lúc follower đọc feed.
B. Tạo bản sao bài vào feed của mọi follower tức thì.
C. Ghi cùng một bài nhiều lần vào mỗi follower store.
D. Tắt phân trang feed để hạn chế truy vấn cập nhật.
Đáp án đúng: A

Câu 31: Bảng tin đang dùng OFFSET để phân trang trong khi bài mới liên tục được đăng, gây hiện tượng lặp nội dung. Cách phân trang nào tốt hơn?
A. Tăng OFFSET thêm hai lần số bài ở trang cũ.
B. Cursor theo khóa sắp xếp ổn định của bài đăng.
C. Đổi OFFSET theo đồng hồ máy tính của người dùng.
D. Dùng một page size ngẫu nhiên cho mỗi request.
Đáp án đúng: B

Câu 32: Một bài đã bị xóa nhưng xuất hiện trong cache feed đã dựng trước. Cách bảo vệ hiển thị nào phù hợp?
A. Cứ trả dữ liệu cache đến khi TTL dài hết hạn.
B. Xóa toàn bộ tài khoản follower khi bài bị xóa.
C. Tạo thêm bản sao cached feed cho mọi request mới.
D. Lọc tombstone và quyền khi đọc feed.
Đáp án đúng: D

Câu 33: Một hàng đợi xây feed xử lý lại cùng một sự kiện vì worker restart. Biện pháp nào giảm bài trùng trong feed?
A. Tăng số worker cùng tiêu thụ một sự kiện đã lặp.
B. Upsert feed theo event ID để chống trùng.
C. Ghi từng bản sao vào vị trí ngẫu nhiên khác nhau.
D. Bỏ event ID sau khi sự kiện vào hàng đợi.
Đáp án đúng: B

Câu 34: Một hệ thống bảng tin chấp nhận bài mới xuất hiện chậm vài giây ở follower để giảm chi phí. Mô hình nhất quán nào phù hợp?
A. Nhất quán cuối cùng với giới hạn độ trễ theo SLO.
B. Mọi follower phải thấy bài cùng một thời điểm.
C. Bắt buộc lock tất cả feed trước khi bài được đăng.
D. Chỉ cho người đăng đọc bài cho đến khi cache hết.
Đáp án đúng: A

Câu 35: Một feed cá nhân hóa sâu cho mỗi user và dùng cache một feed chung, dẫn tới nội dung không phù hợp. Đánh đổi nào nên xem xét?
A. Cache cùng một danh sách xếp hạng cho mọi user.
B. Đặt thứ tự bài chỉ theo khóa bài viết tăng dần.
C. Tắt mọi cache và tải lại toàn bộ social graph.
D. Cache candidate chung rồi xếp hạng riêng khi đọc.
Đáp án đúng: D

Câu 36: Ứng dụng gọi xe có hàng trăm nghìn tài xế đang cập nhật vị trí và cần tìm người gần khách. Chỉ mục nào phù hợp nhất?
A. Chỉ mục text theo họ tên của từng tài xế.
B. Chỉ mục không gian dạng ô, tìm cả ô lân cận.
C. Chỉ mục khóa tăng dần theo mã tài khoản.
D. Chỉ mục theo số lượt hoàn thành chuyến trước.
Đáp án đúng: B

Câu 37: Hai khách cùng đặt một tài xế đang rảnh và cả hai luồng cùng đọc thấy trạng thái available. Thiết kế nào ngăn phân công kép?
A. Đọc lại trạng thái tài xế sau khi gửi thông báo.
B. Claim tài xế bằng cập nhật nguyên tử có điều kiện.
C. Tăng thời gian cache trạng thái available trên app.
D. Chọn tài xế có vị trí gần nhất ở cả hai luồng.
Đáp án đúng: B

Câu 38: Tài xế gửi vị trí mỗi vài giây, dữ liệu vị trí hiện tại cần nhanh và không cần giữ lâu như lịch sử. Phương án nào hợp lý?
A. Ghi mọi điểm vào bảng chuyến đi không có TTL.
B. Chỉ lưu vị trí trong bộ nhớ điện thoại tài xế.
C. Store vị trí mới nhất có TTL, lưu lịch sử riêng.
D. Lưu tất cả vị trí vào cookie của khách đang đặt.
Đáp án đúng: C

Câu 39: Trong giờ cao điểm, vùng bán kính gần khách không có tài xế rảnh nhưng vùng kế bên có người. Hướng tìm phù hợp?
A. Gửi yêu cầu cho toàn bộ tài xế của mọi thành phố.
B. Chỉ tìm trong đúng một ô geospatial đã chọn.
C. Luôn ghép khách với tài xế xa nhất có sẵn.
D. Mở rộng dần bán kính tìm và giới hạn độ xa.
Đáp án đúng: D

Câu 40: Một chuyến xe có trạng thái requested, accepted, started, completed và cancelled; yêu cầu đến có thể sai thứ tự. Thiết kế nào phù hợp?
A. Chỉ ghi trạng thái mới nhất theo giờ client gửi.
B. Cho phép mọi trạng thái chuyển trực tiếp qua nhau.
C. Máy trạng thái có chuyển tiếp hợp lệ và version.
D. Bỏ kiểm tra trạng thái nếu request đã xác thực.
Đáp án đúng: C

Câu 41: Khách gửi thao tác hủy chuyến hai lần do mạng chập chờn. Cách giữ kết quả nghiệp vụ nhất quán?
A. Tạo hai bản ghi hủy có phí riêng cho mỗi request.
B. Chỉ hủy ở ứng dụng client, không cập nhật server.
C. Xóa lịch sử chuyến để bỏ lần hủy bị lặp.
D. Dùng trip_id với idempotent transition và version.
Đáp án đúng: D

Câu 42: Hệ thống gọi xe lưu lịch sử di chuyển chi tiết của tài xế và khách hàng. Thiết kế quyền riêng tư nào phù hợp?
A. Cho phép mọi tài xế xem lịch sử của mọi khách.
B. Giới hạn truy cập, thời gian lưu và mức chi tiết.
C. Giữ mọi tọa độ vĩnh viễn để hỗ trợ phân tích.
D. Đưa vị trí đầy đủ vào log công khai cho tiện debug.
Đáp án đúng: B

Câu 43: Giá cước tăng theo cung cầu và có thể đổi nhanh, nhưng khách cần đồng ý giá trước khi đặt. Hợp đồng API nào hợp lý?
A. Tính lại giá sau chuyến mà không thông báo khách.
B. Dùng giá tức thời của tài xế bất kỳ khi thanh toán.
C. Trả báo giá có thời hạn, xác nhận giá khi đặt.
D. Lấy giá cache từ sáng cho mọi chuyến trong ngày.
Đáp án đúng: C

Câu 44: Hệ thống gọi xe dự tính thời gian đến từ vị trí tài xế tới điểm đón ở thành phố có đường một chiều. Phép ước lượng nào đáng tin hơn?
A. Thời gian di chuyển theo mạng đường và giao thông.
B. Khoảng cách đường thẳng chia tốc độ cố định.
C. Số kilomet theo đường thẳng không xét tốc độ.
D. Khoảng cách giữa hai ô địa lý mà không xét đường.
Đáp án đúng: A

Câu 45: Một chuyến xe hoàn tất, database đã commit nhưng tiến trình chết trước khi gửi sự kiện tính phí. Mẫu thiết kế nào giảm mất sự kiện?
A. Chỉ gọi hệ thống thanh toán sau khi response trả.
B. Ghi sự kiện vào memory process trước khi commit.
C. ETA dựa trên mạng đường và giao thông thực tế.
D. Tăng timeout request để bảo đảm worker không chết.
Đáp án đúng: C

Câu 46: Một hệ thống cần chịu mất một vùng nhưng vẫn phục vụ đọc, còn ghi phải tránh phát sinh xung đột trong chia vùng. Đánh đổi nào cần nêu rõ?
A. Chọn chính sách nhất quán và failover ghi rõ ràng.
B. Cho ghi tự do mọi vùng rồi coi mọi bản sao giống nhau.
C. Tắt replica đọc để tránh chọn tuyến truy cập từ xa.
D. Phát tất cả cập nhật qua cache không lưu nguồn gốc.
Đáp án đúng: A

Câu 47: Mục tiêu khả dụng tháng 30 ngày là 99,9%. Ngân sách thời gian gián đoạn tương ứng khoảng bao nhiêu?
A. Khoảng 4,32 phút gián đoạn trong 30 ngày.
B. Khoảng 432 phút gián đoạn trong 30 ngày.
C. Khoảng 43,2 phút gián đoạn trong 30 ngày.
D. Khoảng 0,432 phút gián đoạn trong 30 ngày.
Đáp án đúng: C

Câu 48: Sau thay đổi kiến trúc, thời gian phản hồi trung bình giữ nguyên nhưng một nhóm người dùng báo rất chậm. Chỉ số nào đáng xem thêm?
A. Chỉ giá trị trung bình tổng số request trong ngày.
B. Chỉ số lượng replica hiện đang chạy trong cụm.
C. Phân vị p95/p99 theo endpoint và vùng người dùng.
D. Chỉ CPU trung bình của toàn bộ máy chủ ứng dụng.
Đáp án đúng: C

Câu 49: Dịch vụ bị quá tải vì client gửi request nhanh hơn backend xử lý, queue cứ tăng và p99 xấu đi. Cơ chế nào nên áp dụng?
A. Giới hạn queue và admission để tạo backpressure.
B. Mở queue vô hạn để giữ mọi request lâu nhất.
C. Tăng số lần retry tức thời ở tất cả client.
D. Giảm toàn bộ thời gian timeout xuống bằng không.
Đáp án đúng: A

Câu 50: Một kho sự kiện có dữ liệu cũ ít truy cập nhưng vẫn phải lưu vài năm và chi phí đĩa nóng tăng nhanh. Lựa chọn nào hợp lý?
A. Phân tầng lưu trữ và chính sách retention theo tuổi.
B. Giữ mọi sự kiện trong cache RAM của dịch vụ.
C. Nhân ba số bản lưu trên đĩa nhanh cho dữ liệu cũ.
D. Xóa ngay dữ liệu lịch sử dù còn nghĩa vụ lưu.
Đáp án đúng: A

Câu 51: Một dịch vụ tăng trưởng gấp mười lần làm chi phí đọc database vượt ngân sách, còn phần lớn dữ liệu nội dung ít thay đổi. Phương án tối ưu nào nên thử trước?
A. Mở rộng cả cụm ghi lên mười lần ngay lập tức.
B. Nhân đôi số bản sao nóng cho mọi dữ liệu đã lưu.
C. Chuyển mọi lượt đọc sang truy vấn bảng thống kê.
D. Đưa dữ liệu đọc nhiều vào cache có đo hit ratio.
Đáp án đúng: D

Câu 52: Một bảng lưu tin nhắn tăng nhanh và truy vấn chủ yếu theo conversation_id; một shard đơn đã chạm giới hạn tải. Khóa chia shard nào phù hợp nhất?
A. Chia theo ký tự đầu tiên của nội dung tin nhắn.
B. Chia theo ngày sinh của tác giả mỗi tin nhắn.
C. Chia ngẫu nhiên mỗi lượt đọc mà không lưu tuyến.
D. Chia theo conversation_id có theo dõi shard nóng.
Đáp án đúng: D

