# Xác nhận tài liệu, đào tạo và chuyển giao đã hoàn tất

## 1. Mục tiêu và ý nghĩa của nghiệm thu, đóng dự án

Trong triển khai ERP, việc hệ thống đã chạy production không đồng nghĩa dự án đã hoàn tất. Tổ chức chỉ có thể nghiệm thu và đóng dự án khi các sản phẩm bàn giao đáp ứng tiêu chí đã thống nhất, tài liệu đủ để vận hành và bảo trì, người dùng được đào tạo theo vai trò, đội vận hành đã tiếp nhận trách nhiệm cùng quyền cần thiết, và các vấn đề còn mở được quản lý minh bạch.

Bài học này tập trung vào ba nhóm xác nhận:

1. **Tài liệu đã hoàn tất:** tài liệu phản ánh đúng cấu hình và quy trình thực tế, có phiên bản, chủ sở hữu, phê duyệt, nơi lưu và hướng dẫn cập nhật.
2. **Đào tạo đã hoàn tất:** đúng nhóm người dùng đã tham gia, thực hành được công việc thuộc vai trò, biết xử lý ngoại lệ phổ biến và biết nơi yêu cầu hỗ trợ.
3. **Chuyển giao đã hoàn tất:** đội tiếp nhận có hồ sơ, quyền truy cập, đầu mối, lịch hỗ trợ, quy trình vận hành, phương án phục hồi và danh sách vấn đề còn mở.

Nghiệm thu là xác nhận có căn cứ rằng các sản phẩm và kết quả đáp ứng tiêu chí chấp nhận. Đóng dự án là quá trình kết thúc có kiểm soát các trách nhiệm, hợp đồng, tài chính, nguồn lực, hồ sơ và cơ chế quản trị dự án. Hai hoạt động có liên quan nhưng không nên gộp thành một chữ ký duy nhất. Có thể nghiệm thu một hạng mục trong khi dự án vẫn còn nghĩa vụ hành chính; cũng có thể một số công việc hỗ trợ tiếp tục sau khi dự án được đóng theo thỏa thuận.

Mục tiêu không phải tạo ra một bộ hồ sơ dày. Mục tiêu là chứng minh người tiếp nhận có thể tiếp tục vận hành ERP mà không phụ thuộc vào trí nhớ của nhóm triển khai, và tổ chức biết rõ phần nào đã hoàn tất, phần nào còn tồn tại, ai chịu trách nhiệm và điều kiện nào để đóng.

## 2. Xác định phạm vi và tiêu chí nghiệm thu từ đầu

Tiêu chí nghiệm thu cần được xác định trong kế hoạch dự án, hợp đồng, phạm vi công việc hoặc tài liệu quản trị đã được phê duyệt. Không nên đợi đến cuối dự án mới thương lượng xem thế nào là “đã đào tạo”, “đã bàn giao” hoặc “đã đủ tài liệu”.

### 2.1. Tách tiêu chí theo nhóm sản phẩm

| Nhóm | Câu hỏi nghiệm thu | Ví dụ tiêu chí |
|---|---|---|
| Quy trình và cấu hình | Quy trình ERP có hoạt động theo thiết kế đã duyệt không? | Các luồng trọng yếu hoàn tất kiểm thử và được chủ quy trình chấp thuận |
| Dữ liệu | Dữ liệu đã di chuyển và đối soát theo tiêu chí nào? | Số lượng, khóa, số dư và ngoại lệ có biên bản xác nhận |
| Tài liệu | Người tiếp nhận có thể tìm và sử dụng đúng tài liệu không? | Có phiên bản được duyệt, chủ sở hữu và vị trí lưu chính thức |
| Đào tạo | Người dùng có thực hiện được công việc theo vai trò không? | Nhóm người dùng mục tiêu hoàn thành thực hành hoặc đánh giá năng lực |
| Chuyển giao | Đội vận hành có đủ khả năng tiếp nhận không? | Có lịch trực, quyền truy cập, runbook, đầu mối và quy trình chuyển cấp |
| Hỗ trợ sau go-live | Nghĩa vụ hỗ trợ được bàn giao và theo dõi thế nào? | Có thời hạn, phạm vi, SLA, kênh tiếp nhận và trách nhiệm rõ |
| Quản trị dự án | Các nghĩa vụ dự án đã được xử lý chưa? | Hợp đồng, chi phí, thay đổi, vấn đề mở và hồ sơ đóng được xác nhận |

Mỗi tiêu chí nên có bốn thành phần: kết quả cần đạt, cách kiểm tra, bằng chứng chấp nhận và người có thẩm quyền ký. Một tiêu chí như “đã đào tạo đầy đủ” chưa đủ rõ nếu không xác định nhóm người dùng, nội dung, tỷ lệ hoàn thành, cách đánh giá và cách xử lý người vắng mặt.

### 2.2. Tiêu chí phải đo được và phù hợp rủi ro

Ví dụ:

- Tài liệu quy trình trọng yếu có chủ sở hữu, số phiên bản, ngày hiệu lực và phê duyệt.
- Tất cả vai trò trọng yếu có tài liệu hướng dẫn và kênh hỗ trợ.
- Người dùng được phân công vào nhóm đào tạo đã hoàn tất nội dung bắt buộc hoặc có kế hoạch bù được phê duyệt.
- Các giao dịch thực hành đại diện được hoàn tất đúng quy trình.
- Đội vận hành truy cập được hệ thống và kho tài liệu theo đúng quyền.
- Runbook xử lý sự cố, sao lưu, phục hồi và chuyển cấp đã được bàn giao và diễn tập.
- Các vấn đề mức nghiêm trọng cao đã đóng hoặc có quyết định chấp nhận rủi ro hợp lệ.

Không đặt một tỷ lệ hoàn thành đào tạo chung cho mọi dự án nếu chưa xét mức độ trọng yếu. Với vai trò phê duyệt tài chính hoặc quản trị quyền, việc người dùng chủ chốt chưa đạt năng lực có thể là điều kiện chặn dù tỷ lệ tham dự chung rất cao.

## 3. Bộ tài liệu cần bàn giao

Tài liệu phải phản ánh trạng thái cuối cùng của hệ thống được triển khai, không phải bản thiết kế ban đầu hoặc bản dùng trong kiểm thử trước khi thay đổi.

### 3.1. Tài liệu nghiệp vụ

Tối thiểu cần xem xét:

- Sơ đồ quy trình đầu-cuối và mô tả các bước.
- Vai trò, trách nhiệm, điểm kiểm soát và thẩm quyền phê duyệt.
- Hướng dẫn thao tác theo vai trò.
- Quy tắc nghiệp vụ, trường dữ liệu bắt buộc và điều kiện ngoại lệ.
- Danh mục báo cáo, định nghĩa chỉ tiêu và cách tra cứu.
- Quy trình xử lý giao dịch bị chặn, hủy, đảo, trả hàng và điều chỉnh.
- Quy trình dự phòng khi hệ thống hoặc kết nối gián đoạn.

Với quy trình liên phòng ban, tài liệu cần chỉ ra điểm bàn giao giữa các nhóm. Ví dụ, đơn bán chuyển sang kho tại bước nào, kho xác nhận xuất ở đâu, tài chính nhận dữ liệu hóa đơn thế nào và ai chịu trách nhiệm khi trạng thái hai phân hệ không đồng nhất.

### 3.2. Tài liệu kỹ thuật và cấu hình

Tùy phạm vi triển khai, bộ tài liệu có thể gồm:

- Kiến trúc giải pháp và sơ đồ môi trường.
- Danh mục phân hệ, thành phần và phiên bản đã triển khai.
- Tài liệu cấu hình, tham số quan trọng và quy tắc phê duyệt.
- Danh mục tích hợp, giao diện, lịch tác vụ và hệ thống phụ thuộc.
- Sơ đồ luồng dữ liệu và định nghĩa ánh xạ.
- Ma trận vai trò, quyền và kiểm soát phân tách nhiệm vụ.
- Quy trình quản lý thay đổi, phát hành và khôi phục.
- Hướng dẫn giám sát, nhật ký, cảnh báo và xử lý lỗi.
- Thông tin sao lưu, phục hồi, lưu trữ và thời gian lưu giữ theo chính sách.

Không đưa mật khẩu, khóa API, token, chứng thư riêng hoặc bí mật truy cập vào tài liệu bàn giao thông thường. Cần chỉ rõ nơi quản lý bí mật, người có quyền truy cập và quy trình cấp/thu hồi theo chính sách bảo mật.

### 3.3. Tài liệu dữ liệu và migration

Hồ sơ dữ liệu cần giúp đội vận hành giải thích nguồn gốc và kết quả chuyển đổi:

- Phạm vi dữ liệu và thời điểm chốt.
- Nguồn dữ liệu chuẩn và chủ sở hữu.
- Quy tắc làm sạch, chuẩn hóa và ánh xạ.
- Phiên bản mapping và các thay đổi đã phê duyệt.
- Mã lượt chạy, nhật ký nạp, bản ghi thành công/từ chối/bỏ qua.
- Báo cáo đối soát số lượng, khóa, số dư và nghiệp vụ.
- Danh sách ngoại lệ được chấp nhận và điều kiện xử lý.
- Cách tra cứu lịch sử và truy vết chứng từ nguồn sang đích.
- Quy trình sửa dữ liệu và quản trị dữ liệu chủ sau go-live.

Nếu còn sai lệch hoặc bản ghi được xử lý thủ công, cần lưu rõ mã đối tượng, lý do, người phê duyệt và cách đối chiếu sau đó. Không để đội vận hành phải tự suy ra từ một tệp dữ liệu không có mô tả.

### 3.4. Tài liệu kiểm thử và nghiệm thu

Bộ hồ sơ cần gồm:

- Kế hoạch và phạm vi kiểm thử.
- Kịch bản, dữ liệu kiểm thử và kết quả thực hiện.
- Bằng chứng kiểm thử quy trình đầu-cuối và liên phòng ban.
- Kết quả kiểm thử quyền và phân tách nhiệm vụ.
- Kết quả kiểm thử tích hợp, hiệu năng hoặc phục hồi nếu thuộc phạm vi.
- Danh sách lỗi, mức độ, quyết định xử lý và xác nhận kiểm tra lại.
- Biên bản UAT hoặc xác nhận của chủ sở hữu quy trình.
- Quyết định go-live và các điều kiện còn mở.
- Biên bản nghiệm thu từng hạng mục và nghiệm thu tổng thể.

Bằng chứng cần liên kết được với tiêu chí. Một thư điện tử ghi “đã test ổn” không thay thế kết quả kiểm thử có mã kịch bản, người thực hiện, thời điểm, dữ liệu và kết luận.

### 3.5. Danh mục tài liệu và kiểm soát phiên bản

Nên lập một danh mục tập trung với các trường:

| Trường | Nội dung |
|---|---|
| Document ID | Mã tài liệu duy nhất |
| Tên tài liệu | Tên rõ nội dung và phạm vi |
| Nhóm | Nghiệp vụ, kỹ thuật, dữ liệu, đào tạo, vận hành |
| Phạm vi áp dụng | Công ty, đơn vị, phân hệ hoặc vai trò |
| Phiên bản | Phiên bản hiện hành |
| Trạng thái | Dự thảo, rà soát, đã duyệt, hết hiệu lực |
| Chủ sở hữu | Người chịu trách nhiệm nội dung |
| Người phê duyệt | Người có thẩm quyền |
| Ngày hiệu lực | Ngày bắt đầu áp dụng |
| Vị trí lưu | Kho tài liệu chính thức |
| Tài liệu thay thế | Phiên bản hoặc tài liệu cũ được thay thế |

Tài liệu đã duyệt cần được bảo vệ khỏi sửa đổi không kiểm soát. Khi cấu hình hoặc quy trình thay đổi, chủ sở hữu phải đánh giá tài liệu bị ảnh hưởng, cập nhật phiên bản, phê duyệt và thông báo cho người dùng.

## 4. Kiểm tra tính đầy đủ và chất lượng tài liệu

Có tài liệu không có nghĩa là tài liệu dùng được. Trước nghiệm thu, cần kiểm tra nội dung, khả năng tìm kiếm, tính nhất quán và khả năng áp dụng.

### 4.1. Kiểm tra nội dung

- Tài liệu mô tả đúng quy trình và cấu hình production hiện tại.
- Tên màn hình, trường, trạng thái và vai trò không còn là tên cũ từ môi trường thử.
- Hướng dẫn có điều kiện đầu vào, thao tác, kết quả mong đợi và cách xử lý lỗi.
- Quy trình ngoại lệ có người phê duyệt và cách lưu bằng chứng.
- Sơ đồ, bảng và phụ lục không mâu thuẫn với nội dung chính.
- Các liên kết, mã tài liệu và tham chiếu còn hiệu lực.
- Ngày hiệu lực, chủ sở hữu và phiên bản rõ ràng.
- Không chứa thông tin bí mật hoặc dữ liệu cá nhân vượt mục đích.

### 4.2. Kiểm tra khả năng sử dụng

Chọn người tiếp nhận đại diện và yêu cầu họ thực hiện một nhiệm vụ bằng tài liệu mà không cần người viết giải thích trực tiếp. Ví dụ:

- Tìm cách xử lý đơn bán bị chặn do thiếu tồn.
- Tra cứu một bản tin tích hợp lỗi.
- Xác định người có quyền phê duyệt giao dịch.
- Thực hiện quy trình điều chuyển và đối chiếu hàng đang đi đường.
- Tìm hướng dẫn khôi phục hoặc chuyển cấp khi một tác vụ nền thất bại.

Nếu người tiếp nhận không tìm được tài liệu, không hiểu bước cần làm hoặc phải hỏi người triển khai để hoàn tất, tài liệu chưa đạt khả năng sử dụng. Ghi nhận vấn đề và sửa trước khi ký hoặc đưa vào danh sách điều kiện có thời hạn nếu rủi ro cho phép.

### 4.3. Phân loại tình trạng tài liệu

| Trạng thái | Diễn giải | Hành động |
|---|---|---|
| Đã duyệt và hiện hành | Nội dung đúng, có chủ sở hữu và hiệu lực | Bàn giao chính thức |
| Cần cập nhật nhỏ | Không ảnh hưởng kiểm soát trọng yếu, có thể sửa trong thời hạn ngắn | Giao chủ sở hữu và ngày hoàn tất |
| Thiếu tài liệu trọng yếu | Không đủ hướng dẫn để vận hành an toàn | Điều kiện chặn nghiệm thu phần liên quan |
| Chưa xác định chủ sở hữu | Không có người chịu trách nhiệm cập nhật | Chỉ định chủ sở hữu trước bàn giao |
| Trùng lặp hoặc mâu thuẫn | Nhiều tài liệu chỉ dẫn khác nhau | Xác định bản chuẩn, đánh dấu bản hết hiệu lực |
| Chứa thông tin nhạy cảm sai cách | Có bí mật hoặc dữ liệu vượt quyền | Gỡ khỏi kho chia sẻ, xử lý theo quy trình bảo mật |

Không giữ nhiều bản “final”, “final-new” hoặc bản sao không có chủ sở hữu. Người dùng phải biết đâu là tài liệu chính thức.

## 5. Xác nhận đào tạo đã hoàn tất

Đào tạo không chỉ là điểm danh. Mục tiêu là để người dùng thực hiện đúng công việc, hiểu các điểm kiểm soát và biết cách xử lý tình huống thường gặp.

### 5.1. Phân nhóm người học theo vai trò

Lập danh sách người dùng theo công việc thực tế:

- Người tạo và xử lý giao dịch.
- Người kiểm tra và phê duyệt.
- Quản lý quy trình và quản lý đơn vị.
- Kế toán, kho, mua hàng, bán hàng và các nhóm liên quan.
- Quản trị hệ thống, đội hỗ trợ và người trực vận hành.
- Người dùng chỉ tra cứu hoặc xem báo cáo.

Không đào tạo tất cả theo một nội dung chung nếu quyền và trách nhiệm khác nhau. Người phê duyệt cần hiểu hạn mức, lý do từ chối và dấu vết kiểm soát; nhân viên kho cần thực hành nhập/xuất, lô/serial và xử lý chênh lệch; help desk cần biết phân loại sự cố và chuyển cấp.

### 5.2. Xác định nội dung bắt buộc

Mỗi vai trò cần có:

1. Mục tiêu công việc và phạm vi trách nhiệm.
2. Quy trình chuẩn và các bước bàn giao.
3. Dữ liệu bắt buộc và cách kiểm tra.
4. Quyền được phép và hành động không được thực hiện.
5. Các tình huống lỗi hoặc ngoại lệ phổ biến.
6. Cách tra cứu trạng thái và bằng chứng.
7. Kênh hỗ trợ và cách gửi yêu cầu có đủ thông tin.
8. Quy tắc bảo mật và bảo vệ dữ liệu.

Nội dung đào tạo phải khớp với tài liệu đã bàn giao. Nếu thay đổi cấu hình sau buổi đào tạo, cần đánh giá nhóm người dùng nào phải được hướng dẫn lại.

### 5.3. Bằng chứng đào tạo

Hồ sơ đào tạo nên có:

- Kế hoạch và lịch đào tạo đã phê duyệt.
- Danh sách vai trò và người học mục tiêu.
- Tài liệu, phiên bản và môi trường dùng để đào tạo.
- Người hướng dẫn và người tham dự.
- Thời lượng, chủ đề và kết quả tham dự.
- Bài thực hành, kết quả đánh giá hoặc xác nhận năng lực.
- Danh sách vắng mặt, học bù và người cần hỗ trợ thêm.
- Phản hồi của người học và hành động cải thiện.
- Xác nhận của quản lý đơn vị đối với nhóm người dùng của mình.

Dữ liệu tham dự chỉ chứng minh người dùng đã có mặt. Muốn xác nhận năng lực, cần bài thực hành hoặc đánh giá phù hợp với vai trò.

### 5.4. Đánh giá năng lực theo nhiệm vụ

Có thể dùng ma trận:

| Vai trò | Bài thực hành | Tiêu chí đạt |
|---|---|---|
| Nhân viên bán hàng | Tạo đơn, kiểm tra tồn, theo dõi giao hàng | Dữ liệu đúng, không tạo trùng, biết xử lý đơn chờ |
| Nhân viên mua hàng | Tạo yêu cầu/đơn mua và theo dõi nhận hàng | Đúng nhà cung cấp, phê duyệt và số lượng |
| Nhân viên kho | Nhập, xuất, điều chuyển và xác nhận chênh lệch | Đúng kho, đơn vị, số lượng và trạng thái |
| Kế toán | Kiểm tra chứng từ, đối chiếu và ghi nhận theo quyền | Đúng tài khoản, kỳ và kiểm soát |
| Người phê duyệt | Xem xét và phê duyệt/từ chối giao dịch | Đúng hạn mức, phạm vi và lý do |
| Help desk | Tiếp nhận, phân loại, chuyển cấp sự cố | Có mã giao dịch, mức độ, bằng chứng và chủ sở hữu |

Kết quả đánh giá nên có ba trạng thái: đạt, cần đào tạo bổ sung, chưa đủ điều kiện thực hiện độc lập. Với vai trò trọng yếu, người chưa đạt không nên được giao quyền xử lý độc lập cho đến khi hoàn tất đánh giá lại theo chính sách.

### 5.5. Đào tạo bù và hỗ trợ tại chỗ

Người vắng mặt, người mới chuyển vai trò hoặc người chưa đạt cần có kế hoạch bù. Kế hoạch phải nêu nội dung, người hướng dẫn, thời hạn và cách xác nhận hoàn tất.

Trong giai đoạn đầu, có thể bố trí người hỗ trợ tại chỗ hoặc nhóm key user. Tuy nhiên, hỗ trợ trực tiếp không thay thế đào tạo chính thức. Cần chuyển kiến thức từ người triển khai sang key user và từ key user sang đội vận hành.

## 6. Xác nhận chuyển giao cho đội vận hành

Chuyển giao là việc chuyển trách nhiệm quản lý và duy trì hệ thống sang tổ chức tiếp nhận. Đây là một hoạt động có kế hoạch, không chỉ gửi đường dẫn tài liệu hoặc tổ chức một buổi giới thiệu.

### 6.1. Thành phần của gói chuyển giao

| Thành phần | Nội dung bàn giao |
|---|---|
| Phạm vi dịch vụ | Phân hệ, công ty, môi trường và chức năng được hỗ trợ |
| Kiến trúc và cấu hình | Thành phần, phiên bản, sơ đồ và tham số cần quản lý |
| Quy trình vận hành | Runbook, lịch tác vụ, kiểm tra đầu/cuối ngày |
| Giám sát | Dashboard, cảnh báo, nhật ký và ngưỡng cần theo dõi |
| Tích hợp | Endpoint tham chiếu, luồng dữ liệu, người sở hữu và xử lý lỗi |
| Dữ liệu | Chủ sở hữu, quy tắc quản trị, đối soát và sửa dữ liệu |
| Phân quyền | Ma trận vai trò, quy trình cấp/thu hồi và rà soát quyền |
| Sao lưu/phục hồi | Lịch, phạm vi, người chịu trách nhiệm và kết quả diễn tập |
| Sự cố và vấn đề | Danh sách mở, mức độ, nguyên nhân, workaround và hạn |
| Nhà cung cấp | Hợp đồng hỗ trợ, đầu mối, giờ hỗ trợ và điều kiện chuyển cấp |
| Lịch hỗ trợ | Giai đoạn tăng cường, lịch trực và kênh liên lạc |
| Đào tạo vận hành | Năng lực đội hỗ trợ, tài liệu và bài thực hành |

Thông tin kết nối hoặc bí mật cần được chuyển qua kênh quản lý an toàn. Gói bàn giao phải nói rõ ai có quyền truy cập và quy trình yêu cầu quyền.

### 6.2. Runbook phải đủ để thực hiện

Một runbook tốt mô tả:

- Khi nào cần thực hiện.
- Ai chịu trách nhiệm và ai kiểm tra.
- Điều kiện trước khi bắt đầu.
- Các bước thao tác theo thứ tự.
- Kết quả mong đợi và cách xác nhận.
- Cảnh báo, lỗi phổ biến và cách xử lý.
- Điều kiện dừng và cách chuyển cấp.
- Cách quay lui hoặc phục hồi nếu thao tác thất bại.
- Bằng chứng cần lưu sau khi hoàn tất.

Không nên bàn giao một danh sách lệnh hoặc ảnh chụp màn hình rời rạc mà không giải thích điều kiện sử dụng. Các thao tác có thể ảnh hưởng dữ liệu hoặc production phải có phân quyền và phê duyệt phù hợp.

### 6.3. Diễn tập chuyển giao

Đội tiếp nhận nên thực hiện một số tình huống mà không cần người triển khai trực tiếp thao tác thay:

- Kiểm tra trạng thái tác vụ nền và xử lý cảnh báo.
- Tra cứu một giao dịch bị chặn.
- Xác định nguyên nhân bản tin tích hợp lỗi và chuyển cấp.
- Thực hiện quy trình cấp quyền theo yêu cầu đã duyệt.
- Đối chiếu một giao dịch đầu-cuối.
- Tìm và áp dụng runbook phục hồi trong môi trường phù hợp.
- Mở ticket, gán mức ưu tiên và cập nhật người dùng.

Người triển khai quan sát, ghi nhận điểm chưa rõ và cập nhật tài liệu. Chỉ ký hoàn tất chuyển giao khi đội tiếp nhận có thể thực hiện các nhiệm vụ thuộc phạm vi trách nhiệm đã nhận.

## 7. Bàn giao vấn đề còn mở và rủi ro tồn dư

Dự án hiếm khi kết thúc khi mọi yêu cầu đều bằng không. Một số vấn đề nhỏ, cải tiến hoặc phụ thuộc bên ngoài có thể tiếp tục sau nghiệm thu. Điều quan trọng là không che giấu chúng và không bàn giao bằng một danh sách không có người chịu trách nhiệm.

### 7.1. Phân loại việc còn mở

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Lỗi nghiêm trọng | Sai số dư, sai quyền, mất dữ liệu, dừng quy trình thiết yếu | Thường là điều kiện chặn nghiệm thu/go-live hoặc cần quyết định cấp cao |
| Lỗi lớn có workaround | Một chức năng bị lỗi nhưng có cách xử lý tạm an toàn | Đánh giá rủi ro, chủ sở hữu, hạn và kiểm soát bù |
| Lỗi nhỏ | Hiển thị hoặc báo cáo phụ chưa đúng | Đưa vào kế hoạch xử lý sau với mức ưu tiên |
| Yêu cầu cải tiến | Chức năng bổ sung ngoài phạm vi đã duyệt | Chuyển sang backlog/change request |
| Rủi ro tồn dư | Vấn đề chưa xảy ra nhưng có khả năng xảy ra | Ghi xác suất, tác động, biện pháp và người theo dõi |
| Phụ thuộc bên ngoài | Nhà cung cấp hoặc hệ thống khác chưa hoàn tất | Ghi đầu mối, mốc cam kết và phương án dự phòng |

### 7.2. Sổ vấn đề bàn giao

Mỗi mục cần có:

- Mã định danh và mô tả.
- Phân hệ, quy trình và phạm vi ảnh hưởng.
- Mức độ nghiêm trọng và ưu tiên.
- Bằng chứng, điều kiện tái hiện và nguyên nhân đã biết.
- Workaround được phê duyệt (nếu có).
- Rủi ro nếu chưa xử lý.
- Chủ sở hữu mới sau bàn giao.
- Người phối hợp và nhà cung cấp liên quan.
- Hạn xử lý hoặc mốc rà soát.
- Điều kiện đóng và bằng chứng xác nhận.

Không chuyển vấn đề sang đội vận hành mà không có người nhận cụ thể. Nếu chưa xác định được nguyên nhân, cần ghi rõ đây là vấn đề đang điều tra, cùng phạm vi dữ liệu cần thu thập và mốc cập nhật tiếp theo.

### 7.3. Chấp nhận rủi ro có thẩm quyền

Rủi ro tồn dư chỉ được chấp nhận bởi người có thẩm quyền tương ứng với mức ảnh hưởng. Hồ sơ chấp nhận cần nêu:

- Rủi ro và nguyên nhân.
- Xác suất, tác động và phạm vi.
- Biện pháp kiểm soát hiện có.
- Phương án ứng phó nếu rủi ro xảy ra.
- Thời hạn chấp nhận hoặc ngày đánh giá lại.
- Chủ sở hữu rủi ro và người phê duyệt.

Không dùng chữ ký nghiệm thu chung để ngầm chấp nhận mọi rủi ro chưa xử lý. Các rủi ro về bảo mật, tuân thủ, số dư tài chính hoặc tính toàn vẹn dữ liệu phải theo quy trình phê duyệt riêng.

## 8. Tổ chức nghiệm thu chính thức

### 8.1. Hồ sơ đầu vào

Trước cuộc họp nghiệm thu, quản lý dự án tập hợp:

- Phạm vi và tiêu chí nghiệm thu đã phê duyệt.
- Danh sách sản phẩm bàn giao và trạng thái từng sản phẩm.
- Danh mục tài liệu, phiên bản và người phê duyệt.
- Báo cáo đào tạo, danh sách người học và kết quả đánh giá.
- Biên bản diễn tập chuyển giao và xác nhận đội vận hành.
- Kết quả kiểm thử, UAT, migration và đối soát.
- Danh sách lỗi, vấn đề mở, rủi ro tồn dư và quyết định xử lý.
- Hồ sơ go-live, hỗ trợ sau triển khai và SLA.
- Đề nghị nghiệm thu và các điều kiện còn lại.

Hồ sơ cần có liên kết đến bằng chứng gốc. Tránh chỉ đưa một bảng tổng hợp trạng thái mà không có tài liệu chứng minh.

### 8.2. Trình tự nghiệm thu

1. **Quản lý dự án** trình bày phạm vi, sản phẩm, thay đổi được duyệt và trạng thái.
2. **Chủ sở hữu quy trình** xác nhận các luồng nghiệp vụ và tiêu chí chức năng.
3. **Chủ sở hữu dữ liệu/tài chính/kho** xác nhận chất lượng dữ liệu và đối soát thuộc trách nhiệm.
4. **Đầu mối đào tạo và quản lý đơn vị** xác nhận nhóm người dùng, kết quả thực hành và kế hoạch bù.
5. **Đội vận hành/IT** xác nhận tài liệu, quyền, runbook, giám sát, phục hồi và đầu mối hỗ trợ.
6. **Bộ phận kiểm soát hoặc bảo mật** xác nhận các điều kiện thuộc phạm vi kiểm soát.
7. **Nhà tài trợ hoặc ban chỉ đạo** xem xét ngoại lệ, rủi ro và quyết định nghiệm thu.
8. **Các bên có thẩm quyền** ký biên bản, ghi rõ phạm vi và thời điểm hiệu lực.

Người ký cần đúng thẩm quyền được quy định trong hợp đồng và quản trị dự án. Người tham dự cuộc họp không mặc nhiên có quyền chấp thuận thay cho chủ sở hữu.

### 8.3. Các kết quả có thể xảy ra

| Kết quả | Ý nghĩa | Bước tiếp theo |
|---|---|---|
| Chấp nhận | Tiêu chí trong phạm vi đã đạt | Ký nghiệm thu và chuyển sang đóng dự án |
| Chấp nhận có điều kiện | Còn việc không ảnh hưởng điều kiện trọng yếu và được phép chấp nhận | Ghi rõ điều kiện, chủ sở hữu, hạn và cách xác minh |
| Chưa chấp nhận | Có tiêu chí quan trọng chưa đạt hoặc thiếu bằng chứng | Lập kế hoạch khắc phục và lịch đánh giá lại |
| Chấp nhận một phần | Một số phân hệ/hạng mục đạt, phần khác còn mở | Xác định ranh giới, trách nhiệm và điều kiện nghiệm thu từng phần |

Không dùng “chấp nhận có điều kiện” để hợp thức hóa thiếu tài liệu vận hành trọng yếu, người dùng chủ chốt chưa đủ năng lực hoặc đội vận hành chưa có quyền cần thiết. Nếu chưa đủ điều kiện an toàn, cần ghi nhận chưa chấp nhận và thống nhất kế hoạch khắc phục.

## 9. Biên bản nghiệm thu và chuyển giao

Biên bản cần đủ rõ để người không tham dự cuộc họp vẫn hiểu tổ chức đã chấp nhận điều gì.

### 9.1. Nội dung tối thiểu

- Tên dự án, mã dự án và phạm vi.
- Các công ty, đơn vị, phân hệ và môi trường áp dụng.
- Thời gian nghiệm thu và thành phần tham dự.
- Tiêu chí nghiệm thu và kết quả từng tiêu chí.
- Danh mục sản phẩm/tài liệu bàn giao và phiên bản.
- Kết quả đào tạo và nhóm người dùng đã xác nhận.
- Danh sách tài liệu, quyền, runbook và hồ sơ đã chuyển cho đội vận hành.
- Danh sách vấn đề và rủi ro còn mở.
- Điều kiện chấp nhận, người chịu trách nhiệm và hạn hoàn tất.
- Nghĩa vụ hỗ trợ sau bàn giao, thời hạn và kênh liên hệ.
- Thời điểm hiệu lực và chữ ký có thẩm quyền.

### 9.2. Không ký khi phạm vi chưa rõ

Nếu chỉ một số phân hệ được nghiệm thu, phải nêu rõ:

- Phân hệ hoặc hạng mục được chấp nhận.
- Hạng mục chưa chấp nhận và lý do.
- Dữ liệu, quy trình hoặc giao diện phụ thuộc.
- Trách nhiệm duy trì trong giai đoạn chuyển tiếp.
- Điều kiện để nghiệm thu phần còn lại.

Không ghi “toàn bộ hệ thống đã nghiệm thu” nếu một phân hệ hoặc địa điểm vẫn chưa đạt tiêu chí.

## 10. Đóng dự án sau nghiệm thu

Đóng dự án là hoạt động quản trị nhằm kết thúc chính thức công việc của dự án và chuyển các nghĩa vụ còn lại sang đơn vị chịu trách nhiệm.

### 10.1. Đóng phạm vi và thay đổi

- Xác nhận sản phẩm bàn giao theo phạm vi hợp đồng.
- Đối chiếu các yêu cầu và thay đổi đã phê duyệt.
- Ghi rõ yêu cầu bị hoãn, loại khỏi phạm vi hoặc chuyển thành backlog.
- Đóng các quyết định dự án đã hoàn thành.
- Chuyển các mục còn mở sang chủ sở hữu vận hành hoặc chương trình tiếp theo.

Không đưa yêu cầu mới vào hồ sơ nghiệm thu như thể chúng đã nằm trong phạm vi ban đầu. Yêu cầu mới cần được quản lý theo quy trình thay đổi.

### 10.2. Đóng tài chính và hợp đồng

Tùy mô hình hợp đồng, cần xác nhận:

- Chi phí thực tế so với ngân sách.
- Hóa đơn, khoản thanh toán và công nợ với nhà cung cấp.
- Điều kiện thanh toán gắn với nghiệm thu.
- Biên bản bàn giao tài sản, giấy phép hoặc dịch vụ.
- Nghĩa vụ bảo hành, bảo trì và hỗ trợ.
- Hạng mục còn tranh chấp hoặc chờ xác nhận.
- Người chịu trách nhiệm theo dõi nghĩa vụ sau khi dự án đóng.

Đội dự án không tự kết luận nghĩa vụ pháp lý hoặc tài chính đã hết nếu còn điều khoản hợp đồng cần xử lý. Chuyển hồ sơ cho bộ phận có thẩm quyền xác nhận.

### 10.3. Lưu trữ hồ sơ và tri thức

Hồ sơ đóng dự án cần được lưu tại kho chính thức theo quy định của tổ chức:

- Quyết định khởi động, phạm vi và kế hoạch.
- Yêu cầu, thiết kế, cấu hình và các thay đổi.
- Kiểm thử, UAT, migration và nghiệm thu.
- Tài liệu đào tạo và bàn giao.
- Biên bản go-live, sự cố và hỗ trợ.
- Hợp đồng, chi phí và hồ sơ nhà cung cấp theo quyền.
- Biên bản nghiệm thu và quyết định đóng dự án.
- Bài học kinh nghiệm và đề xuất cải tiến.

Cần phân quyền, đặt thời hạn lưu giữ và bảo đảm người vận hành tìm được tài liệu hiện hành. Hồ sơ có dữ liệu nhạy cảm phải được bảo vệ theo chính sách và nghĩa vụ pháp lý.

### 10.4. Thu hồi quyền dự án và giải phóng nguồn lực

Sau khi chuyển giao, rà soát:

- Tài khoản tạm của nhà thầu và nhóm triển khai.
- Quyền quản trị hoặc quyền truy cập rộng được cấp trong dự án.
- Tài khoản thử nghiệm, môi trường tạm và khóa tích hợp không còn cần thiết.
- Quyền truy cập kho tài liệu và hệ thống quản lý dự án.
- Thiết bị, giấy phép, tài sản và dữ liệu do dự án quản lý.
- Phân công nhân sự sang vận hành hoặc dự án khác.

Việc thu hồi cần phối hợp với đội vận hành để không làm mất tài khoản dịch vụ hoặc quyền hỗ trợ còn cần thiết. Mọi thay đổi quyền phải có yêu cầu, phê duyệt và dấu vết.

### 10.5. Bài học kinh nghiệm

Tổ chức một buổi tổng kết để ghi nhận:

- Điều gì đã hoạt động tốt và vì sao.
- Lỗi hoặc rủi ro nào xuất hiện nhiều lần.
- Ước lượng nào khác xa thực tế.
- Quyết định nào giúp giảm thời gian hoặc rủi ro.
- Dữ liệu, quy trình hoặc tích hợp nào cần cải thiện.
- Năng lực nào cần phát triển thêm ở đội nội bộ.
- Khuyến nghị cho đợt triển khai tiếp theo.

Bài học cần tập trung vào hệ thống và cách làm, tránh quy kết cá nhân. Mỗi khuyến nghị nên có người nhận hoặc nơi đưa vào backlog để không chỉ dừng ở buổi họp.

## 11. Ranh giới trách nhiệm sau bàn giao

Một nguyên nhân phổ biến gây tranh chấp sau dự án là không rõ ai chịu trách nhiệm cho lỗi, yêu cầu thay đổi hoặc vấn đề phát sinh sau khi ký.

Cần phân biệt:

- **Lỗi thuộc phạm vi đã nghiệm thu:** xử lý theo bảo hành, cam kết sửa lỗi hoặc hợp đồng.
- **Sự cố vận hành:** đội vận hành tiếp nhận, khôi phục dịch vụ và chuyển cấp khi cần.
- **Yêu cầu thay đổi mới:** đi qua quy trình change request, đánh giá tác động và phê duyệt.
- **Vấn đề dữ liệu:** chủ sở hữu dữ liệu xác nhận nghiệp vụ; đội kỹ thuật hỗ trợ truy vết và sửa theo quy trình.
- **Lỗi nhà cung cấp hoặc hệ thống bên ngoài:** đầu mối hợp đồng và tích hợp phối hợp với nhà cung cấp.
- **Yêu cầu đào tạo bổ sung:** key user hoặc đơn vị đào tạo tiếp nhận theo kế hoạch.

### 11.1. Ma trận trách nhiệm tham khảo

| Hoạt động | Chủ sở hữu nghiệp vụ | Đội vận hành/IT | Nhóm dự án/nhà triển khai |
|---|---|---|---|
| Xác nhận quy trình | Chịu trách nhiệm | Phối hợp | Cung cấp thiết kế và bằng chứng |
| Cấp quyền người dùng | Phê duyệt nhu cầu | Thực hiện theo quy trình | Hỗ trợ bàn giao ma trận |
| Xử lý sự cố vận hành | Xác nhận tác động | Điều phối và khôi phục | Hỗ trợ theo phạm vi hợp đồng |
| Sửa dữ liệu nghiệp vụ | Xác nhận nội dung | Thực hiện/kiểm soát theo quyền | Hỗ trợ truy vết nếu còn nghĩa vụ |
| Thay đổi cấu hình | Phê duyệt nghiệp vụ | Đánh giá và triển khai | Tư vấn hoặc thực hiện theo hợp đồng |
| Đào tạo người mới | Quản lý nhu cầu | Hướng dẫn vận hành | Hỗ trợ theo thỏa thuận |
| Bảo hành lỗi dự án | Xác nhận biểu hiện | Cung cấp bằng chứng | Xử lý theo điều khoản bảo hành |

Ma trận thực tế phải được thống nhất theo hợp đồng và cơ cấu tổ chức. Bảng này là khung tham khảo, không tự thay thế phân công chính thức.

## 12. Ví dụ: xác nhận đã sẵn sàng nghiệm thu

Một dự án ERP đã go-live cho ba đơn vị. Các quy trình bán hàng, mua hàng và kho đã vận hành. Trước cuộc họp nghiệm thu, nhóm dự án tổng hợp:

- Tài liệu quy trình và hướng dẫn đã có phiên bản được duyệt.
- Một số hướng dẫn báo cáo phụ còn cần cập nhật tên trường sau thay đổi cấu hình.
- 92% người dùng mục tiêu đã hoàn thành đào tạo; nhóm còn lại gồm nhân viên ca đêm và người mới chuyển vai trò.
- Key user tại mỗi đơn vị đã thực hành các giao dịch đại diện.
- Đội vận hành đã nhận runbook, quyền truy cập, lịch tác vụ và danh sách liên hệ.
- Một cảnh báo tích hợp mức trung bình còn mở, có workaround được phê duyệt và người chịu trách nhiệm.
- Không có sai lệch số dư trọng yếu chưa giải thích.

Không thể kết luận dự án đã hoàn tất chỉ từ tỷ lệ đào tạo 92%. Cần xem nhóm 8% còn lại có vai trò trọng yếu không. Nếu họ là người phê duyệt hoặc nhân viên kho duy nhất của một ca, việc chưa được đào tạo có thể ảnh hưởng vận hành và cần là điều kiện chặn phần liên quan. Nếu họ là người dùng không phát sinh nghiệp vụ trong giai đoạn này, có thể lập kế hoạch đào tạo bù có thời hạn, miễn là quản lý đơn vị xác nhận không giao quyền xử lý độc lập trước khi hoàn tất.

Hướng dẫn báo cáo phụ có thể được chấp nhận có điều kiện nếu không ảnh hưởng kiểm soát hoặc quyết định nghiệp vụ, có tài liệu thay thế hiện hành và thời hạn cập nhật rõ. Cảnh báo tích hợp cần có mức độ, phạm vi, workaround, chủ sở hữu và ngày rà soát. Nếu cảnh báo có thể gây mất hoặc nhân đôi giao dịch, nó không còn là lỗi trung bình và cần đánh giá lại.

Biên bản nghiệm thu phải ghi rõ hạng mục đạt, điều kiện còn lại, người chịu trách nhiệm và thời hạn. Chỉ sau khi đội vận hành xác nhận đã nhận hồ sơ, quyền, runbook và danh sách vấn đề, ban chỉ đạo mới xem xét quyết định nghiệm thu theo thẩm quyền.

## 13. Danh sách kiểm tra nghiệm thu và đóng dự án

### Trước nghiệm thu

- [ ] Tiêu chí và phạm vi nghiệm thu đã được phê duyệt.
- [ ] Danh mục tài liệu có phiên bản, chủ sở hữu, người duyệt và vị trí lưu.
- [ ] Tài liệu phản ánh cấu hình và quy trình production.
- [ ] Hướng dẫn được người tiếp nhận thử sử dụng.
- [ ] Hồ sơ kiểm thử, UAT, migration và đối soát có thể truy vết.
- [ ] Danh sách người học mục tiêu và kết quả đào tạo đã được xác nhận.
- [ ] Người chưa đạt hoặc vắng mặt có kế hoạch bù và giới hạn quyền phù hợp.
- [ ] Đội vận hành đã nhận runbook, quyền, lịch trực và đầu mối.
- [ ] Các vấn đề mở và rủi ro tồn dư có chủ sở hữu, hạn và quyết định.
- [ ] Nghĩa vụ hỗ trợ sau bàn giao được mô tả rõ.

### Trong nghiệm thu

- [ ] Chủ sở hữu từng hạng mục xác nhận bằng chứng.
- [ ] Các tiêu chí đạt/chưa đạt được ghi rõ.
- [ ] Ngoại lệ có đánh giá tác động và phê duyệt đúng thẩm quyền.
- [ ] Phạm vi chấp nhận một phần hoặc có điều kiện được nêu rõ.
- [ ] Biên bản có thời điểm hiệu lực và chữ ký cần thiết.

### Trước đóng dự án

- [ ] Sản phẩm bàn giao và thay đổi đã được đối chiếu với phạm vi.
- [ ] Các vấn đề còn mở đã chuyển sang chủ sở hữu tiếp nhận.
- [ ] Hợp đồng, chi phí, hóa đơn và nghĩa vụ thanh toán được rà soát.
- [ ] Bảo hành, bảo trì và hỗ trợ có đầu mối cùng thời hạn.
- [ ] Hồ sơ dự án được lưu đúng kho, quyền và thời hạn lưu giữ.
- [ ] Quyền tạm, tài khoản nhà thầu và môi trường không còn cần thiết được thu hồi.
- [ ] Nguồn lực dự án được giải phóng hoặc chuyển giao.
- [ ] Bài học kinh nghiệm và hành động cải tiến được ghi nhận.
- [ ] Quyết định đóng dự án được người có thẩm quyền phê duyệt.

## 14. Kết luận

Nghiệm thu và đóng dự án ERP cần dựa trên bằng chứng về kết quả, năng lực tiếp nhận và trách nhiệm sau bàn giao. Tài liệu phải đúng phiên bản và dùng được; đào tạo phải chứng minh người dùng làm được công việc theo vai trò; chuyển giao phải giúp đội vận hành tiếp nhận quyền, hồ sơ, quy trình và các vấn đề còn mở.

Biên bản nghiệm thu cần nêu rõ phạm vi được chấp nhận, tiêu chí đạt, điều kiện còn lại và người chịu trách nhiệm. Đóng dự án còn cần xử lý hợp đồng, tài chính, hồ sơ, quyền truy cập, nguồn lực và bài học kinh nghiệm. Khi những việc này được hoàn tất có kiểm soát, tổ chức có thể chuyển từ mô hình phụ thuộc nhóm triển khai sang vận hành ERP thường xuyên với trách nhiệm và bằng chứng rõ ràng.