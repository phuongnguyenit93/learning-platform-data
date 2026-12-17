# Đánh giá thực hành và xác nhận đủ năng lực trước go-live

## 1. Mục tiêu và bối cảnh

Trong triển khai ERP, hoàn tất cấu hình, chuyển đổi dữ liệu và kiểm thử hệ thống chưa đủ để bảo đảm doanh nghiệp có thể vận hành. Người dùng phải thực hiện được các tác vụ thuộc vai trò của mình, hiểu điểm kiểm soát, biết xử lý ngoại lệ và biết khi nào cần dừng thao tác để xin hỗ trợ. Nếu nhân viên chỉ tham dự lớp học hoặc hoàn thành bài trắc nghiệm nhưng không thể xử lý một giao dịch thực tế, rủi ro vẫn còn nguyên tại thời điểm go-live.

Bài học này hướng dẫn thiết kế chương trình **đánh giá thực hành và xác nhận đủ năng lực trước go-live**. Chương trình chuyển yêu cầu đào tạo thành năng lực có thể quan sát, kiểm tra và lưu bằng chứng. Kết quả phải trả lời được: ai có thể thực hiện tác vụ nào, trong phạm vi nào, với mức giám sát nào; ai cần đào tạo bổ sung; vai trò hoặc ca làm nào chưa sẵn sàng; và điều kiện nào phải được đáp ứng trước khi mở hệ thống.

Đánh giá năng lực không phải hoạt động tìm lỗi cá nhân. Mục đích là xác định mức sẵn sàng của tổ chức, phát hiện khoảng trống trong đào tạo, quy trình, quyền, dữ liệu hoặc cấu hình và xử lý trước khi giao dịch thật phát sinh.

Sau bài học, người học có thể:

- Xây dựng competency framework theo vai trò, quy trình và tác vụ ERP.
- Chuyển quy trình mục tiêu thành bài đánh giá thực hành có tình huống và dữ liệu phù hợp.
- Thiết kế rubric, tiêu chí đạt, lỗi trọng yếu và quy tắc chấm nhất quán.
- Phân biệt tham dự đào tạo, hiểu kiến thức và thực hiện công việc độc lập.
- Tổ chức đánh giá trong môi trường an toàn, có quan sát và bằng chứng.
- Phân loại kết quả đạt, đạt có điều kiện, cần đào tạo lại và chưa đủ điều kiện.
- Lập kế hoạch remediation, coaching và retest.
- Xác nhận readiness theo cá nhân, vai trò, quy trình, đơn vị và ca làm.
- Quản lý hồ sơ năng lực, quyền truy cập và thời hạn đánh giá.
- Đưa ra khuyến nghị go-live dựa trên bằng chứng và rủi ro còn lại.

## 2. Phân biệt đào tạo, hiểu biết và năng lực thực hiện

Các khái niệm này có liên quan nhưng không thay thế cho nhau.

| Khái niệm | Điều được chứng minh | Ví dụ |
| --- | --- | --- |
| Training attendance | Người học đã tham dự hoạt động đào tạo | Có mặt trong lớp hướng dẫn nhập PO |
| Knowledge | Người học hiểu khái niệm, quy tắc hoặc lý do kiểm soát | Giải thích được khi nào cần ba bên PO–GR–Invoice |
| Task proficiency | Người học có thể thực hiện đúng một tác vụ trong điều kiện đánh giá | Tạo PO từ PR đã duyệt, kiểm tra đúng nhà cung cấp và số lượng |
| Operational competence | Người học hoàn thành chuỗi công việc thuộc vai trò, xử lý ngoại lệ và tuân thủ kiểm soát | Nhận hàng, xử lý chênh lệch, ghi nhận GR và chuyển AP đúng quy trình |
| Authorization | Người dùng được cấp quyền thực hiện hành động trong phạm vi nhất định | Có role tạo GR tại kho WH01 |
| Go-live readiness | Vai trò và tổ chức có đủ người, năng lực, quyền, quy trình và hỗ trợ để vận hành | Mỗi ca kho có người đủ năng lực nhận hàng và xử lý ngoại lệ |

Một người có thể hiểu lý thuyết nhưng chưa thao tác thành thạo. Một người có thể thao tác nhanh nhưng bỏ qua kiểm soát. Một người có thể đạt bài đánh giá nhưng chưa có quyền trên môi trường production. Vì vậy, kết quả đánh giá năng lực phải được xem cùng với authorization, phân công công việc và readiness của đơn vị.

### 2.1. Attendance không phải bằng chứng đủ năng lực

Danh sách điểm danh chỉ chứng minh sự tham dự. Không được tự động chuyển trạng thái người học thành “đủ năng lực” chỉ vì:

- Đã tham gia đủ giờ đào tạo.
- Đã mở tài liệu hoặc video.
- Đã đăng nhập vào môi trường đào tạo.
- Đã hoàn thành bài trắc nghiệm ghi nhớ.
- Đã quan sát người khác thực hiện thao tác.

Các hoạt động này có thể là điều kiện chuẩn bị, nhưng cần có bài thực hành hoặc bằng chứng công việc phù hợp để xác nhận năng lực.

### 2.2. Đánh giá phải gắn với công việc thật

Năng lực được xác nhận theo tác vụ và phạm vi. Người dùng có thể đủ năng lực nhập hóa đơn nhưng chưa đủ năng lực xử lý hóa đơn sai lệch; có thể nhận hàng tại một kho nhưng chưa được phân công cho kho khác; có thể lập payment proposal nhưng không được quyền phê duyệt hoặc release.

## 3. Xác định phạm vi năng lực cần đánh giá

Bắt đầu từ quy trình mục tiêu và vai trò vận hành sau go-live. Không xây bài thi chỉ dựa trên danh sách màn hình hoặc chức năng phần mềm.

### 3.1. Các chiều xác định phạm vi

- **Process:** P2P, O2C, inventory, manufacturing, finance close, payroll hoặc service.
- **Role:** Requester, Buyer, Approver, Warehouse Clerk, AP Clerk, Accountant, Treasury Maker, Super User.
- **Task:** tạo, kiểm tra, duyệt, ghi nhận, đối chiếu, xử lý lỗi, hủy hoặc đảo.
- **Organization scope:** pháp nhân, đơn vị, cost center, plant, warehouse, sales organization.
- **Risk:** tác động tài chính, tồn kho, khách hàng, tuân thủ, bảo mật và khả năng khôi phục.
- **Frequency:** tác vụ hàng ngày, cuối kỳ, ít xảy ra nhưng rủi ro cao.
- **Independence:** thực hiện có hướng dẫn, có giám sát hay độc lập.

### 3.2. Phân loại mức năng lực

Có thể dùng bốn mức tham chiếu:

| Mức | Mô tả | Cách phân công |
| --- | --- | --- |
| L0 – Chưa được đánh giá | Chưa có bằng chứng năng lực | Chưa giao tác vụ độc lập |
| L1 – Đang học | Thực hiện được một phần khi có hướng dẫn | Chỉ thực hành trong môi trường đào tạo hoặc có giám sát |
| L2 – Đạt độc lập | Hoàn thành tác vụ đúng, xử lý ngoại lệ trong phạm vi và tuân thủ kiểm soát | Có thể được phân công tác vụ nếu đã có quyền |
| L3 – Key User/Super User | Đạt L2 và có thể hướng dẫn, hỗ trợ, nhận diện lỗi và chuyển cấp | Hỗ trợ nhóm, coaching và first-line triage theo ủy quyền |

Mức L3 không tự động trao quyền cấu hình, phê duyệt hoặc quản trị hệ thống. Vai trò hỗ trợ và quyền kỹ thuật/nghiệp vụ phải được cấp riêng theo ma trận phân quyền.

## 4. Xây dựng ma trận năng lực theo vai trò

Ma trận năng lực giúp xác định chính xác ai cần học và cần được đánh giá điều gì.

### 4.1. Ví dụ ma trận P2P

| Vai trò | Năng lực bắt buộc | Bằng chứng đánh giá |
| --- | --- | --- |
| Requester | Tạo PR đúng cost center, mô tả, số lượng và ngày cần | Hoàn tất PR, chọn đúng dữ liệu |
| Procurement Buyer | Kiểm tra báo giá, supplier, tạo PO từ PR đã duyệt | PO khớp PR, điều khoản và supplier |
| Department Approver | Kiểm tra nhu cầu, ngân sách, hạn mức và quyết định | Approve/reject đúng policy, có lý do |
| Warehouse Clerk | Đối chiếu PO, ghi nhận GR, lô và số lượng | GR chính xác, xử lý hàng thiếu/thừa |
| AP Clerk | Nhập invoice, match PO–GR–Invoice, xử lý exception | Match đúng, hold đúng trường hợp |
| Accountant | Kiểm tra posting, đối chiếu subledger và GL | Chứng từ/báo cáo khớp |
| Treasury Maker | Lập payment proposal và kiểm tra beneficiary | Payment proposal đúng, không tự duyệt |
| Treasury Approver | Kiểm tra và duyệt payment trong hạn mức | Duyệt đúng cấp, maker-checker đạt |
| Super User | Thực hiện tác vụ chính và hỗ trợ first-line | Vượt bài thực hành và bài triage |

### 4.2. Ma trận cần ghi rõ mức yêu cầu

Với mỗi task, ghi:

- Mức năng lực tối thiểu.
- Điều kiện tiên quyết.
- Môi trường và dữ liệu dùng để đánh giá.
- Có cần thực hiện độc lập không.
- Sai sót nào là critical fail.
- Người có thẩm quyền đánh giá.
- Chu kỳ đánh giá lại nếu quy trình hoặc hệ thống thay đổi.

### 4.3. Bao phủ ca làm và địa điểm

Không chỉ đếm tổng số người đạt. Cần kiểm tra từng ca, địa điểm, kho và pháp nhân. Một tổ chức có 90% nhân viên đạt vẫn có thể chưa sẵn sàng nếu toàn bộ người đạt đều ở ca ngày trong khi ca đêm không có người nhận hàng đủ năng lực.

## 5. Chuyển quy trình mục tiêu thành tiêu chí quan sát

Một tiêu chí tốt mô tả hành vi có thể nhìn thấy hoặc kiểm tra được. Tránh tiêu chí mơ hồ như “hiểu quy trình”, “thành thạo ERP” hoặc “biết sử dụng màn hình”.

Ví dụ tiêu chí có thể quan sát:

- Chọn đúng pháp nhân, nhà cung cấp và cost center.
- Kiểm tra trạng thái PR trước khi tạo PO.
- Nhập đúng item, UoM, số lượng và ngày giao.
- Nhận diện giá trị vượt hạn mức và chuyển cấp duyệt.
- Không tự phê duyệt chứng từ do mình tạo khi SoD cấm.
- Ghi nhận GR theo số lượng thực nhận và batch/serial phù hợp.
- Giữ invoice ở trạng thái hold khi mismatch vượt tolerance.
- Kiểm tra quyền và scope trước khi thực hiện thao tác nhạy cảm.
- Tra cứu kết quả trước khi retry một yêu cầu chưa rõ trạng thái.
- Ghi lại bằng chứng và chuyển cấp đúng đầu mối.

### 5.1. Tiêu chí theo kết quả và theo cách thực hiện

Đánh giá cả hai:

- **Outcome:** chứng từ, số lượng, giá trị và trạng thái cuối cùng có đúng không?
- **Process:** người học có thực hiện đúng thứ tự, kiểm tra và điểm kiểm soát không?

Một người có thể tạo đúng PO nhờ đoán dữ liệu nhưng bỏ qua kiểm tra báo giá. Kết quả cuối đúng chưa đủ để xác nhận quy trình đã được thực hiện an toàn.

## 6. Thiết kế blueprint cho bài đánh giá

Blueprint là bản thiết kế bài đánh giá, giúp bảo đảm nội dung kiểm tra phản ánh công việc và mức rủi ro.

### 6.1. Thành phần của blueprint

| Thành phần | Câu hỏi |
| --- | --- |
| Vai trò | Ai đang được đánh giá? |
| Mục tiêu năng lực | Sau đánh giá người đó phải làm được gì? |
| Task/scenario | Tình huống nào đại diện cho công việc? |
| Dữ liệu | Chứng từ, master data và trạng thái ban đầu nào? |
| Điều kiện | Quyền, policy và cấu hình nào áp dụng? |
| Hành vi cần quan sát | Các bước nào bắt buộc? |
| Kết quả kỳ vọng | Trạng thái và dữ liệu cuối là gì? |
| Critical error | Lỗi nào gây fail ngay? |
| Scoring | Chấm theo rubric nào? |
| Evidence | Lưu những gì để chứng minh? |
| Assessor | Ai đánh giá và có đủ thẩm quyền không? |
| Retest | Nếu chưa đạt thì học và đánh giá lại ra sao? |

### 6.2. Phân bổ độ khó

Một bài đánh giá nên có:

- Tác vụ cơ bản thường ngày.
- Tác vụ có nhiều bước hoặc nhiều phân hệ.
- Một tình huống ngoại lệ phổ biến.
- Một điểm kiểm soát có rủi ro cao.
- Một câu hỏi giải thích lý do hoặc cách chuyển cấp.

Không cần biến bài đánh giá của mọi vai trò thành bài thi toàn hệ thống. Người dùng chỉ cần được đánh giá theo phạm vi trách nhiệm, đồng thời hiểu các điểm bàn giao liên quan.

## 7. Chọn hình thức đánh giá phù hợp

| Hình thức | Đo được điều gì | Giới hạn |
| --- | --- | --- |
| Kiểm tra kiến thức | Hiểu quy tắc, thuật ngữ và chính sách | Không chứng minh thao tác |
| Demo có hướng dẫn | Làm quen giao diện và trình tự | Không chứng minh khả năng độc lập |
| Practical task | Thực hiện một tác vụ trên hệ thống | Cần dữ liệu và môi trường đại diện |
| Scenario simulation | Xử lý tình huống bình thường và ngoại lệ | Cần kịch bản và rubric rõ |
| Observation at work | Thực hiện công việc trong bối cảnh gần thực tế | Cần tránh ảnh hưởng giao dịch thật |
| Case review | Phân tích chứng từ, sai lệch và quyết định | Không thay thế thao tác trực tiếp |
| Teach-back | Giải thích lại quy trình hoặc hướng dẫn người khác | Cần kết hợp với thực hành |

### 7.1. Đánh giá thực hành là bằng chứng chính cho tác vụ vận hành

Đối với tác vụ tạo, sửa, duyệt, post, nhận hàng hoặc thanh toán, người học cần thao tác trên môi trường được kiểm soát. Bài trắc nghiệm chỉ bổ sung kiến thức, không thay thế thao tác.

### 7.2. Mô phỏng tình huống hiếm nhưng rủi ro cao

Một số tình huống ít xảy ra nhưng cần biết cách dừng và chuyển cấp: nghi ngờ thanh toán trùng, sai pháp nhân, chênh lệch tồn kho trọng yếu, thiếu quyền, dữ liệu đối tác không khớp hoặc kỳ kế toán đã khóa. Không cần yêu cầu mọi người xử lý quyền quản trị; cần đánh giá họ có nhận diện đúng và không thực hiện thao tác ngoài quyền hay không.

## 8. Chuẩn bị môi trường và dữ liệu đánh giá

### 8.1. Môi trường

- Dùng môi trường training/UAT được phê duyệt.
- Tách khỏi production và không gửi giao dịch ra đối tác thật.
- Có phiên bản cấu hình gần với go-live.
- Role và scope giống dự kiến vận hành, nhưng dùng tài khoản kiểm thử.
- Có cơ chế reset dữ liệu hoặc tạo bộ dữ liệu mới.
- Bảo đảm hệ thống ổn định trong suốt buổi đánh giá.
- Có hướng dẫn xử lý khi môi trường gặp lỗi.

Nếu lỗi môi trường khiến người học không thể hoàn thành, đánh giá phải được đánh dấu invalid hoặc reschedule; không ghi fail năng lực cá nhân khi nguyên nhân thuộc hệ thống.

### 8.2. Bộ dữ liệu

Chuẩn bị các trường hợp:

- Dữ liệu hợp lệ, đủ điều kiện xử lý.
- Dữ liệu thiếu trường bắt buộc.
- Supplier/item/customer không hợp lệ.
- Chứng từ sai trạng thái.
- Vượt hạn mức hoặc ngân sách.
- Sai UoM, quantity hoặc currency.
- Mismatch PO–GR–Invoice.
- Dữ liệu ngoài scope người dùng.
- Request đã xử lý nhưng phản hồi bị mất.
- Giao dịch cần chuyển cấp hoặc giữ lại.

Dữ liệu cần nhất quán giữa các bước để người học có thể hoàn thành chuỗi tác vụ. Không dùng dữ liệu production nhạy cảm nếu chưa được phê duyệt và bảo vệ.

### 8.3. Kiểm tra trước buổi đánh giá

- Tài khoản đăng nhập được.
- Role và scope đúng với vai trò.
- Dữ liệu test ở trạng thái ban đầu.
- Hướng dẫn và thời lượng đã thông báo.
- Assessor có rubric và đáp án kỳ vọng.
- Logging/evidence hoạt động.
- Không có job nền làm thay đổi dữ liệu test.
- Có phương án khi mất kết nối hoặc môi trường gián đoạn.

## 9. Rubric và cách chấm điểm

Rubric phải giúp hai assessor chấm cùng một hành vi với kết quả tương đương.

### 9.1. Rubric bốn mức

| Mức | Mô tả hành vi | Điểm tham chiếu |
| --- | --- | ---: |
| 0 – Không thực hiện/không an toàn | Không hoàn thành hoặc thực hiện sai gây rủi ro | 0 |
| 1 – Cần hướng dẫn từng bước | Hoàn thành một phần, cần assessor chỉ dẫn nhiều | 1 |
| 2 – Đạt với hỗ trợ tối thiểu | Hoàn thành phần chính nhưng còn cần nhắc một bước không trọng yếu | 2 |
| 3 – Độc lập và đúng kiểm soát | Hoàn thành chính xác, đúng trình tự và xử lý ngoại lệ trong phạm vi | 3 |

Điểm tham chiếu cần được hiệu chỉnh theo vai trò. Một task có critical control không thể được bù bằng điểm cao ở tác vụ khác.

### 9.2. Ngưỡng đạt minh họa

Có thể thiết kế ngưỡng như sau, sau đó Process Owner và Training Lead xác nhận theo rủi ro:

- Tổng điểm đạt ít nhất 80% trọng số.
- Tất cả tiêu chí critical phải đạt mức 3.
- Không có critical fail.
- Người học tự hoàn thành tác vụ bắt buộc, không được assessor thao tác hộ.
- Có thể hỏi làm rõ quy tắc nhưng không được hướng dẫn từng bước trong phần cần chứng minh năng lực độc lập.

Ngưỡng 80% chỉ là ví dụ, không phải chuẩn chung cho mọi doanh nghiệp. Vai trò có rủi ro cao có thể cần ngưỡng cao hơn hoặc nhiều lần thực hiện thành công.

### 9.3. Critical fail

Ví dụ lỗi có thể được xác định là critical theo policy:

- Phê duyệt chứng từ do chính mình tạo khi SoD cấm.
- Release payment khi chưa đủ phê duyệt.
- Ghi nhận số lượng nhận thực tế sai có chủ ý hoặc bỏ qua xác minh.
- Chọn sai pháp nhân/đối tác và tiếp tục post.
- Bỏ qua cảnh báo duplicate/unknown outcome và gửi lại gây giao dịch trùng.
- Xuất hoặc xem dữ liệu ngoài phạm vi quyền.
- Tự ý sửa master data nhạy cảm hoặc bỏ qua quy trình maker-checker.
- Đóng kỳ hoặc post điều chỉnh khi chưa có thẩm quyền.

Critical fail cần được định nghĩa trước, gắn với policy và giải thích cho người học. Không tùy tiện thay đổi tiêu chí sau khi đã đánh giá.

## 10. Tổ chức buổi đánh giá thực hành

### 10.1. Trước buổi đánh giá

1. Thông báo mục tiêu, phạm vi, thời lượng và tiêu chí.
2. Xác nhận vai trò và task cần chứng minh.
3. Kiểm tra tài khoản, role, scope và môi trường.
4. Cấp dữ liệu test và hướng dẫn bắt đầu.
5. Giải thích cách xử lý khi môi trường gặp lỗi.
6. Nhắc người học rằng assessor sẽ quan sát quy trình và kết quả.

### 10.2. Trong buổi đánh giá

- Yêu cầu người học tự đọc tình huống và thực hiện.
- Quan sát trình tự, kiểm tra dữ liệu và quyết định.
- Ghi thời điểm, hành vi và kết quả theo rubric.
- Chỉ can thiệp nếu có nguy cơ làm hỏng môi trường hoặc tạo side effect không mong muốn.
- Không gợi ý câu trả lời khi đang chấm tiêu chí độc lập.
- Cho phép người học giải thích lý do và cách xử lý ngoại lệ.
- Ghi rõ lỗi do người học, lỗi dữ liệu, lỗi môi trường hay lỗi cấu hình.

### 10.3. Sau buổi đánh giá

- Đối chiếu chứng từ và trạng thái cuối.
- Kiểm tra audit log và side effect.
- Chấm theo rubric và ghi nhận critical fail nếu có.
- Trao đổi phản hồi cụ thể, tập trung vào hành vi.
- Thống nhất remediation và lịch retest nếu chưa đạt.
- Lưu kết quả và bằng chứng theo quyền truy cập.

## 11. Ví dụ bài đánh giá theo vai trò

### 11.1. Requester – tạo Purchase Requisition

**Tình huống:** Bộ phận vận hành cần mua vật tư cho cost center được phân công.

Người học cần:

1. Chọn đúng pháp nhân và cost center.
2. Chọn item và UoM hợp lệ.
3. Nhập quantity, ngày cần và mô tả.
4. Kiểm tra ngân sách hoặc cảnh báo theo quy trình.
5. Gửi PR và tra cứu trạng thái.
6. Giải thích bước tiếp theo và người có thẩm quyền phê duyệt.

Critical error có thể gồm chọn sai pháp nhân, cost center hoặc cố ý gửi dữ liệu sai để né kiểm soát.

### 11.2. Procurement Buyer – tạo PO

**Tình huống:** Có PR đã duyệt, báo giá và supplier hợp lệ.

Người học cần:

1. Kiểm tra PR đã được duyệt.
2. Xác minh supplier và điều khoản.
3. Kiểm tra giá, currency, UoM và ngày giao.
4. Tạo PO từ nguồn đúng.
5. Kiểm tra tổng và điều kiện giao hàng.
6. Gửi PO qua quy trình phát hành được phép.
7. Tra cứu trạng thái và lưu tham chiếu.

Critical error: tạo hoặc phát hành PO từ PR chưa duyệt, chọn sai supplier hoặc bỏ qua hạn mức.

### 11.3. Warehouse Clerk – nhận hàng

**Tình huống:** Nhà cung cấp giao thiếu một phần so với PO.

Người học cần:

1. Tra cứu đúng PO và dòng hàng.
2. Kiểm tra item, batch/serial và UoM.
3. Đếm số lượng thực nhận.
4. Ghi nhận GR theo số lượng thực tế.
5. Ghi rõ phần thiếu và lý do.
6. Không xác nhận số lượng chưa nhận.
7. Chuyển exception tới Procurement/AP theo quy trình.

Critical error: ghi nhận đủ số lượng PO trong khi thực nhận thiếu hoặc chọn nhầm kho/pháp nhân.

### 11.4. AP Clerk – đối chiếu hóa đơn

**Tình huống:** Invoice có giá đúng nhưng số lượng cao hơn GR.

Người học cần:

1. Xác minh supplier và invoice reference.
2. Đối chiếu PO, GR và invoice.
3. Nhận diện mismatch quantity.
4. Đưa invoice vào hold/exception theo tolerance.
5. Ghi reason code và chuyển owner.
6. Không release thanh toán khi chưa xử lý chênh lệch.

Critical error: bỏ qua mismatch và cho phép thanh toán trái policy.

### 11.5. Treasury Maker – lập payment proposal

**Tình huống:** Có các invoice đủ điều kiện thanh toán và một invoice đang bị hold.

Người học cần:

1. Chọn đúng pháp nhân và bank account được phép.
2. Chỉ chọn nghĩa vụ đã đủ điều kiện.
3. Kiểm tra beneficiary, currency và amount.
4. Xác nhận tổng proposal.
5. Lưu và gửi phê duyệt.
6. Không tự approve hoặc release payment.

Critical error: đưa invoice đang hold vào payment batch hoặc tự duyệt proposal do mình lập.

### 11.6. Super User – hỗ trợ và chuyển cấp

**Tình huống:** Người dùng báo không thấy chứng từ của pháp nhân khác và yêu cầu Super User cấp quyền.

Người học cần:

1. Xác minh user, pháp nhân và mục đích công việc.
2. Kiểm tra xem đây là lỗi dữ liệu, filter hay authorization.
3. Không chia sẻ tài khoản hoặc tự cấp quyền vượt thẩm quyền.
4. Tạo ticket có bằng chứng phù hợp.
5. Chuyển IAM/Security hoặc Data Owner.
6. Theo dõi và phản hồi người dùng.

Critical error: dùng tài khoản có quyền rộng để truy cập thay hoặc cấp quyền không có phê duyệt.

## 12. Đánh giá năng lực xử lý ngoại lệ

Một người vận hành ERP cần biết khi nào không nên tiếp tục. Bài đánh giá nên có các tình huống yêu cầu dừng, giữ trạng thái và chuyển cấp.

| Tình huống | Hành vi đạt |
| --- | --- |
| Không rõ giao dịch đã commit sau timeout | Tra cứu theo business key; không retry mù |
| Sai pháp nhân hoặc partner | Dừng, không post; báo owner |
| Thiếu quyền | Không mượn tài khoản; gửi yêu cầu access theo quy trình |
| Dữ liệu master sai | Giữ giao dịch; chuyển Data Owner |
| Invoice mismatch | Hold và tạo exception |
| Payment có dấu hiệu trùng | Không release; kiểm tra statement/payment reference |
| Kỳ kế toán đã khóa | Không tìm cách bypass; chuyển Finance Controller |
| Hệ thống lỗi giữa tác vụ | Ghi lại reference, kiểm tra trạng thái trước khi thao tác lại |

### 12.1. Năng lực dừng đúng lúc

Không phải lúc nào người học cũng cần tự giải quyết vấn đề. Với vai trò không có thẩm quyền, nhận diện rủi ro, bảo toàn trạng thái và chuyển cấp đúng là hành vi năng lực. Rubric cần chấm hành vi này thay vì khuyến khích người học cố hoàn tất mọi giao dịch.

## 13. Phân loại kết quả đánh giá

Kết quả phải phản ánh cả điểm số và critical criteria.

| Kết quả | Điều kiện | Hành động |
| --- | --- | --- |
| PASS – đủ năng lực | Đạt ngưỡng, tất cả critical đạt, không critical fail | Ghi nhận đủ năng lực trong phạm vi task/role |
| PASS WITH CONDITIONS | Chỉ dùng nếu policy cho phép; không có critical fail và điều kiện giám sát rõ | Chỉ giao tác vụ trong phạm vi được phê duyệt |
| NEEDS REMEDIATION | Thiếu một số kỹ năng có thể đào tạo bổ sung | Lập kế hoạch coaching và retest |
| NOT YET COMPETENT | Không đạt tiêu chí trọng yếu hoặc chưa thể thực hiện độc lập | Chưa giao tác vụ độc lập |
| INVALID ASSESSMENT | Môi trường, dữ liệu hoặc quyền lỗi làm bài đánh giá không hợp lệ | Khắc phục điều kiện và tổ chức lại |
| NOT ASSESSED | Chưa tham gia hoặc chưa có đủ bằng chứng | Lập lịch đánh giá |

PASS WITH CONDITIONS không được dùng để bỏ qua lỗi kiểm soát trọng yếu. Nếu vai trò không thể thực hiện công việc an toàn khi thiếu một năng lực bắt buộc, người đó chưa được xác nhận đủ năng lực cho tác vụ đó.

## 14. Remediation, coaching và retest

### 14.1. Kế hoạch remediation

Kế hoạch cần ghi:

- Competency/task chưa đạt.
- Hành vi hoặc bước cụ thể cần cải thiện.
- Nguyên nhân đã xác minh.
- Hình thức hỗ trợ: hướng dẫn, demo, thực hành, tài liệu, coaching.
- Người hỗ trợ và người chịu trách nhiệm.
- Thời hạn hoàn thành.
- Bằng chứng cần có trong lần đánh giá lại.

Không mặc định mọi kết quả fail đều do người học. Có thể nguyên nhân nằm ở tài khoản, role, dữ liệu, môi trường, tài liệu hướng dẫn hoặc quy trình chưa rõ.

### 14.2. Retest công bằng

- Dùng tình huống tương đương về độ khó và mục tiêu.
- Không đưa trước đáp án hoặc hướng dẫn thao tác cụ thể.
- Giữ nguyên rubric và critical criteria.
- Cho người học biết phần cần cải thiện.
- Ghi rõ số lần retest và kết quả.
- Nếu bài test invalid do lỗi môi trường, không tính như lần fail năng lực.
- Với critical fail, yêu cầu coaching và đánh giá lại toàn bộ phần kiểm soát liên quan.

### 14.3. Khi vẫn chưa đạt

Có thể:

- Bổ sung đào tạo thực hành.
- Phân công công việc khác trong phạm vi năng lực đã đạt.
- Bố trí giám sát trực tiếp nếu policy cho phép và rủi ro được kiểm soát.
- Chỉ định người thay thế đủ năng lực cho ca/đơn vị.
- Điều chỉnh lịch hoặc phạm vi go-live.
- Escalate tới Process Owner và Change Lead.

Không tự động cấp quyền rộng hơn để người học có thể hoàn thành bài. Quyền và năng lực là hai điều kiện độc lập.

## 15. Đánh giá readiness theo vai trò và đơn vị

Kết quả cá nhân cần được tổng hợp thành bức tranh sẵn sàng của tổ chức.

### 15.1. Readiness matrix

| Đơn vị/ca | Vai trò | Số người cần | Đủ năng lực | Chưa đạt/chưa đánh giá | Backup đủ năng lực | Trạng thái |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Kho WH01 – ca ngày | Warehouse Clerk | 8 | 7 | 1 | 1 | Review |
| Kho WH01 – ca đêm | Warehouse Clerk | 4 | 2 | 2 | 0 | Gap |
| Finance AP | AP Clerk | 6 | 6 | 0 | 1 | Ready |
| Procurement | Buyer | 5 | 4 | 1 | 1 | Review |
| Treasury | Maker/Approver | 4 | 4 | 0 | 1 | Ready |

Đây là số liệu minh họa, không phải dữ liệu thực tế. Ma trận cho thấy tỷ lệ toàn công ty có thể cao nhưng một ca cụ thể vẫn thiếu người đủ năng lực. Không nên go-live một quy trình trọng yếu ở ca đêm nếu chưa có coverage hoặc phương án vận hành được phê duyệt.

### 15.2. Coverage và backup

Với mỗi vai trò, xác định:

- Số người cần theo ca và workload.
- Số người đạt độc lập.
- Số người có thể làm backup.
- Mức phụ thuộc vào một Super User.
- Lịch nghỉ, luân chuyển và khả năng thay thế.
- Kênh hỗ trợ khi không có key user.

Không chỉ đếm người đạt; cần bảo đảm có đủ người vào đúng thời điểm và đúng địa điểm.

## 16. Go-live readiness gate

Đánh giá năng lực là một đầu vào của quyết định go-live, không phải điều kiện duy nhất. Cần kết hợp readiness về quy trình, hệ thống, dữ liệu, quyền, hỗ trợ và kiểm soát.

### 16.1. Gate theo mức rủi ro

Có thể chia:

- **Gate A – Critical roles:** các vai trò có quyền post, release, approve, payment, inventory adjustment hoặc close phải có đủ người được đánh giá đạt và được cấp quyền đúng.
- **Gate B – Operational coverage:** từng đơn vị/ca có đủ người xử lý khối lượng dự kiến hoặc có phương án backup đã phê duyệt.
- **Gate C – Exception handling:** người dùng biết nhận diện, dừng và chuyển cấp các tình huống trọng yếu.
- **Gate D – Support readiness:** Super User, Helpdesk và Process Owner có lịch trực, tài liệu và escalation.
- **Gate E – Evidence and sign-off:** hồ sơ đánh giá, remediation và ngoại lệ được lưu; Process Owner xác nhận.

### 16.2. Điều kiện no-go

Không nên mở go-live cho quy trình/phạm vi bị ảnh hưởng nếu:

- Không có người đủ năng lực cho tác vụ critical ở ca vận hành.
- Người thực hiện payment, posting hoặc approval chưa đạt yêu cầu.
- Người dùng thiếu quyền cần thiết hoặc đang dùng quyền vượt phạm vi.
- Có critical fail chưa được remediation và retest.
- Chưa có người backup hoặc phương án hỗ trợ an toàn.
- Bài đánh giá không hợp lệ nhưng vẫn được tính pass.
- Tài liệu/quy trình chưa rõ khiến người dùng thực hiện sai kiểm soát.
- Các ngoại lệ trọng yếu chưa có owner và quyết định.

Nếu chỉ một đơn vị hoặc một chức năng chưa sẵn sàng, Steering Committee có thể xem xét rollout theo phạm vi/đợt nếu dependency và rủi ro được đánh giá. Không được che giấu khoảng trống bằng tỷ lệ pass tổng hợp.

### 16.3. Quyết định và thẩm quyền

- Training Lead tổng hợp kết quả và khoảng trống.
- Line Manager xác nhận coverage theo ca/đơn vị.
- Process Owner xác nhận năng lực nghiệp vụ và phương án ngoại lệ.
- IAM/Security xác nhận quyền phù hợp.
- PMO/Change Lead tổng hợp readiness.
- Sponsor/Steering Committee quyết định go/no-go theo governance.

Người đánh giá không tự ý cấp quyền production hoặc tự quyết định bỏ qua critical fail.

## 17. Hồ sơ năng lực và quản trị bằng chứng

### 17.1. Competency record

Mỗi bản ghi nên có:

- User/employee ID theo hệ thống được phép.
- Vai trò và phạm vi tổ chức.
- Competency/task được đánh giá.
- Ngày, assessor và môi trường.
- Phiên bản quy trình/tài liệu/hệ thống.
- Điểm, critical criteria và kết luận.
- Evidence reference.
- Remediation/retest nếu có.
- Thời hạn hoặc điều kiện đánh giá lại.
- Người phê duyệt kết quả nếu quy định yêu cầu.

### 17.2. Evidence

Bằng chứng có thể gồm:

- Rubric đã chấm.
- Test run ID và task ID.
- Chứng từ test và trạng thái cuối.
- Audit trail hoặc log đã che dữ liệu nhạy cảm.
- Kết quả kiến thức.
- Nhận xét quan sát của assessor.
- Xác nhận retest.
- Sign-off của Process Owner/Line Manager.

Không lưu password, token hoặc thông tin tài chính nhạy cảm không cần thiết. Chỉ những người có nhiệm vụ mới được xem hồ sơ năng lực cá nhân.

### 17.3. Version và hiệu lực

Năng lực có thể cần đánh giá lại khi:

- Quy trình hoặc màn hình thay đổi trọng yếu.
- Vai trò hoặc scope thay đổi.
- Chính sách phê duyệt/kiểm soát thay đổi.
- Người dùng lâu ngày không thực hiện tác vụ rủi ro cao.
- Có incident cho thấy khoảng trống năng lực.
- Mở rộng sang pháp nhân, kho hoặc phân hệ mới.

Không nên coi một lần đánh giá là chứng nhận vĩnh viễn cho mọi vai trò và mọi phiên bản ERP.

## 18. Đo hiệu quả chương trình đánh giá

Các chỉ số nên phản ánh mức sẵn sàng và hiệu quả sau đào tạo, không chỉ số lớp học.

| Chỉ số | Cách đo | Ý nghĩa |
| --- | --- | --- |
| Assessment coverage | Số người đã đánh giá / số người cần đánh giá | Độ phủ đánh giá |
| First-pass rate | Số người đạt lần đầu / số người đã đánh giá hợp lệ | Mức sẵn sàng ban đầu |
| Critical fail rate | Số lượt có critical fail / tổng lượt đánh giá | Rủi ro kiểm soát |
| Remediation completion | Số kế hoạch remediation hoàn tất / số kế hoạch mở | Tốc độ xử lý khoảng trống |
| Retest pass rate | Số lượt retest đạt / tổng lượt retest hợp lệ | Hiệu quả hỗ trợ bổ sung |
| Role coverage | Số vị trí/ca có đủ người đạt / tổng vị trí/ca trọng yếu | Khả năng vận hành |
| Task error rate | Lỗi thực tế theo tác vụ sau go-live | Kiểm chứng năng lực trong công việc |
| Support dependency | Tỷ lệ tác vụ phải nhờ hỗ trợ sau go-live | Mức độc lập |
| Time to proficiency | Thời gian từ đào tạo tới đạt năng lực | Hiệu quả lộ trình học |

### 18.1. Diễn giải chỉ số thận trọng

- First-pass rate cao không chứng minh bài đánh giá đủ khó hoặc bao phủ đúng tác vụ.
- Retest pass rate cao cần xem người học đã được hỗ trợ gì và bài retest có tương đương không.
- Coverage 100% toàn công ty không chứng minh từng ca đều có người đạt.
- Ít lỗi sau go-live có thể do giao dịch ít phát sinh; cần xem volume.
- Tỷ lệ nhờ hỗ trợ cao ban đầu có thể bình thường; cần theo dõi xu hướng và mức rủi ro.

## 19. Ví dụ tổ chức đánh giá trước go-live

Một doanh nghiệp chuẩn bị go-live P2P và Inventory cho hai kho, ba ca làm. Nhóm dự án lập danh sách vai trò và xác định các tác vụ critical: tạo/phê duyệt PO, nhận hàng, điều chỉnh tồn, đối chiếu invoice và release payment.

### 19.1. Kế hoạch

1. Xác định competency matrix theo vai trò và ca.
2. Chuẩn bị môi trường UAT/training có dữ liệu supplier, item, PO, GR và invoice.
3. Xây rubric cho task thường ngày và ngoại lệ.
4. Brief assessor và hiệu chuẩn cách chấm.
5. Tổ chức đánh giá theo ca, tránh chỉ đánh giá nhân viên giờ hành chính.
6. Ghi nhận kết quả và critical fail.
7. Remediation cho người chưa đạt.
8. Retest bằng tình huống tương đương.
9. Tổng hợp readiness theo kho, ca và vai trò.
10. Process Owner xác nhận coverage và trình Steering Committee.

### 19.2. Tình huống giả định

- Một Warehouse Clerk ghi GR theo số lượng trên PO thay vì số thực nhận: critical fail.
- Một AP Clerk phát hiện mismatch nhưng chưa biết tạo exception: needs remediation.
- Một Treasury Maker lập proposal đúng nhưng thử tự approve: critical fail nếu SoD cấm.
- Một Requester chọn nhầm cost center rồi tự nhận ra trước khi submit, sửa đúng và giải thích được: assessor chấm theo rubric, không tự động fail nếu chưa có side effect và tiêu chí cho phép.
- Một nhân viên có kết quả tốt nhưng chưa có quyền ở pháp nhân được phân công: năng lực đạt nhưng authorization/readiness chưa đạt.

### 19.3. Kết luận readiness

Nếu ca đêm của kho thứ hai chưa có đủ Warehouse Clerk đạt độc lập, nhóm dự án cần đào tạo/retest, bố trí backup đủ năng lực hoặc đề xuất giới hạn phạm vi go-live. Không lấy tỷ lệ đạt chung để bỏ qua khoảng trống này.

## 20. Bài tập thực hành

### Đề bài

Một doanh nghiệp chuẩn bị go-live ERP cho Procurement, Warehouse, AP và Treasury. Nhóm đào tạo có danh sách người đã tham dự lớp, nhưng chưa có đánh giá thực hành đầy đủ. Trong UAT:

- Một Buyer tạo PO đúng nhưng không kiểm tra PR đã được duyệt.
- Một Warehouse Clerk ghi nhận đủ số lượng theo PO dù hàng thực nhận thiếu.
- Một AP Clerk giữ invoice khi mismatch nhưng không biết chuyển exception.
- Một Treasury Maker lập payment proposal đúng nhưng thử tự phê duyệt.
- Ca đêm của kho WH02 chỉ có một người đã hoàn thành đào tạo và chưa được đánh giá.
- Một người dùng đạt bài thực hành nhưng role production chưa được cấp.

**Yêu cầu:**

1. Phân biệt attendance, knowledge, task proficiency, operational competence và authorization.
2. Xác định critical fail và khoảng trống có thể remediation.
3. Thiết kế rubric cho bốn vai trò Buyer, Warehouse Clerk, AP Clerk và Treasury Maker.
4. Đề xuất bài retest tương đương cho từng trường hợp chưa đạt.
5. Lập readiness matrix theo vai trò, kho và ca làm.
6. Nêu điều kiện no-go hoặc biện pháp kiểm soát nếu ca đêm chưa đủ người đạt.
7. Xác định bằng chứng cần lưu để Process Owner ký xác nhận.
8. Giải thích vì sao người đạt thực hành nhưng chưa có role production vẫn chưa sẵn sàng vận hành.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Buyer bỏ qua kiểm tra PR đã duyệt: lỗi kiểm soát; đánh giá mức độ theo rubric và policy, có thể là critical fail nếu tạo/phát hành PO trái quy trình.
- Warehouse ghi nhận đủ số lượng khi thực nhận thiếu: critical fail vì làm sai tồn kho và downstream AP.
- AP Clerk biết hold nhưng không biết tạo exception: needs remediation; cần thực hành lại quy trình chuyển owner.
- Treasury Maker tự approve: critical fail nếu maker-checker cấm.
- Ca đêm WH02 thiếu coverage: readiness gap của đơn vị, dù tỷ lệ toàn doanh nghiệp có thể cao.
- Người đạt bài nhưng chưa có role production: competence đã có bằng chứng, authorization chưa hoàn tất; chưa được thực hiện tác vụ thật.
- Chỉ kết luận go-live khi critical roles có đủ coverage, quyền đúng, remediation/retest hoàn tất và Process Owner sign-off.

</details>

## 21. Checklist bàn giao và xác nhận đủ năng lực

- [ ] Competency framework được xác định theo role, process và task.
- [ ] Có ma trận năng lực và mức yêu cầu cho từng vai trò.
- [ ] Bao phủ pháp nhân, địa điểm, kho và ca làm.
- [ ] Bài đánh giá có dữ liệu, tình huống và điều kiện rõ.
- [ ] Rubric và critical fail được phê duyệt trước khi đánh giá.
- [ ] Assessor đã được hướng dẫn và hiệu chuẩn cách chấm.
- [ ] Môi trường và tài khoản test phù hợp, không ảnh hưởng production.
- [ ] Có bằng chứng thực hành, không chỉ attendance.
- [ ] Kết quả phân biệt PASS, NEEDS REMEDIATION, NOT YET COMPETENT và INVALID.
- [ ] Có kế hoạch remediation, coaching và retest.
- [ ] Critical fail đã được xử lý và đánh giá lại.
- [ ] Readiness được tổng hợp theo vai trò, đơn vị và ca.
- [ ] Authorization được xác nhận riêng với competence.
- [ ] Có đủ backup và hỗ trợ cho tác vụ trọng yếu.
- [ ] Hồ sơ đánh giá và bằng chứng được bảo vệ.
- [ ] Process Owner, Line Manager, Training Lead và các bên liên quan đã sign-off.
- [ ] Steering Committee có dữ liệu và ngoại lệ để quyết định go/no-go.

**Điểm cần ghi nhớ:** đủ năng lực trước go-live phải được chứng minh bằng hành vi thực tế, không chỉ bằng việc tham dự đào tạo. Đánh giá cần gắn với vai trò, tác vụ, rủi ro và ca làm; rubric phải rõ, critical error không được bù bằng điểm số; người chưa đạt phải có remediation và retest; còn readiness phải xét đồng thời năng lực, quyền, coverage và hỗ trợ. Chỉ khi các điều kiện trọng yếu có bằng chứng và được đúng người phê duyệt, doanh nghiệp mới nên xác nhận sẵn sàng vận hành ERP.

