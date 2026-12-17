# Đưa hỗ trợ thay đổi vào kế hoạch sau go-live

## 1. Vì sao quản trị thay đổi phải tiếp tục sau go-live?

Go-live là thời điểm ERP bắt đầu được sử dụng trong hoạt động thật, không phải thời điểm thay đổi tổ chức đã hoàn tất. Sau khi chuyển hệ thống, người dùng phải thực hiện công việc theo quy trình mới, làm quen vai trò và màn hình, xử lý các tình huống thực tế chưa xuất hiện trong kiểm thử, đồng thời duy trì chỉ tiêu vận hành. Một số người dùng có thể quay lại bảng tính hoặc quy trình cũ khi gặp khó khăn; key user có thể quá tải vì vừa làm công việc thường ngày vừa hỗ trợ đồng nghiệp; service desk có thể nhận nhiều yêu cầu nhưng chưa phân biệt được lỗi hệ thống, thiếu kỹ năng hay phản hồi về quy trình.

Nếu kế hoạch quản trị thay đổi kết thúc ở đào tạo trước go-live, doanh nghiệp dễ mất đà chấp nhận hệ thống ngay trong những tuần đầu. Người dùng có thể biết thao tác trong lớp học nhưng chưa đủ tự tin xử lý công việc có ngoại lệ. Quản lý có thể chưa biết cách theo dõi mức độ sử dụng, còn nhóm dự án có thể rút đi trước khi đơn vị vận hành tiếp nhận đầy đủ câu hỏi và bài học.

Trong dịch vụ **ERP_IMPLEMENTATION**, hỗ trợ thay đổi sau go-live cần được lập kế hoạch như một năng lực vận hành có chủ sở hữu, nguồn lực, lịch, kênh hỗ trợ, chỉ số và cơ chế cải tiến. Kế hoạch này kết nối quản trị thay đổi, hypercare, service desk, key user/champion network, đào tạo tăng cường và chuyển giao sang Business-as-Usual (BAU).

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt hỗ trợ thay đổi sau go-live với hỗ trợ kỹ thuật và quản lý incident.
2. Thiết kế mô hình hypercare và chuyển tiếp sang BAU.
3. Xác định vai trò, kênh hỗ trợ và đường escalation cho người dùng.
4. Lập kế hoạch củng cố kỹ năng, truyền thông và mạng lưới change champion.
5. Thu thập phản hồi, nhận diện kháng cự và xử lý nguyên nhân.
6. Phân loại incident, service request, training need và change request.
7. Đo adoption, proficiency, process compliance và business outcome.
8. Xác định điều kiện kết thúc hypercare và duy trì cải tiến sau dự án.

## 2. Phân biệt các loại hỗ trợ sau go-live

Một yêu cầu của người dùng có thể liên quan đến kỹ thuật, nghiệp vụ, kỹ năng hoặc thiết kế thay đổi. Nếu mọi yêu cầu đều được chuyển thành ticket IT, nguyên nhân gốc có thể không được xử lý.

| Loại hỗ trợ | Mục tiêu | Ví dụ | Đầu mối chính |
| --- | --- | --- | --- |
| Incident support | Khôi phục dịch vụ hoặc xử lý lỗi ngoài dự kiến | Không đăng nhập, lỗi posting, interface dừng | Service desk/IT/functional support |
| Service request | Cung cấp hỗ trợ hoặc thao tác chuẩn đã được định nghĩa | Yêu cầu cấp quyền theo workflow, reset hướng dẫn | Service desk/IAM |
| Business process support | Giải thích cách thực hiện công việc theo quy trình đã duyệt | Xử lý hàng nhận thiếu, phân bổ khoản thu | Process owner/key user |
| Learning support | Giúp người dùng hiểu và thực hiện đúng kỹ năng | Không biết chạy báo cáo hoặc tạo yêu cầu mua | Trainer/champion |
| Change adoption support | Giúp cá nhân và nhóm thích nghi với vai trò, thói quen và cách làm mới | Nhân viên tiếp tục dùng file cũ vì chưa tin quy trình ERP | Change lead/manager/champion |
| Change request | Đề xuất thay đổi chức năng, dữ liệu, workflow hoặc quy trình | Muốn thêm bước duyệt hoặc trường thông tin | Product/process owner và change governance |
| Continuous improvement | Cải tiến cách dùng hệ thống và quy trình sau khi ổn định | Rút ngắn bước xử lý đơn hàng | Process owner/continuous improvement |

### 2.1. Vì sao cần phân luồng?

- Một lỗi hệ thống cần khôi phục dịch vụ, không chỉ gửi tài liệu hướng dẫn.
- Một người chưa được đào tạo cần coaching, không nhất thiết cần sửa phần mềm.
- Một quy trình khó hiểu có thể cần làm rõ SOP hoặc trách nhiệm.
- Một đề xuất chức năng mới cần đánh giá lợi ích, rủi ro và chi phí.
- Một hành vi né tránh có thể bắt nguồn từ khối lượng công việc, thiếu quyền hoặc KPI chưa phù hợp.

Phân luồng đúng giúp giảm vòng chuyển ticket, tìm nguyên nhân và giao đúng người chịu trách nhiệm.

## 3. Kế hoạch hỗ trợ theo các giai đoạn sau go-live

Hỗ trợ thay đổi cần được thiết kế trước go-live và điều chỉnh theo dữ liệu thực tế sau khi vận hành.

### 3.1. Giai đoạn chuẩn bị tiếp nhận

Trước go-live, cần:

- Chỉ định owner hỗ trợ sau go-live cho từng quy trình.
- Hoàn thiện danh sách người dùng, key user, champion và quản lý.
- Công bố kênh hỗ trợ, giờ hỗ trợ và quy tắc escalation.
- Chuẩn bị knowledge base, FAQ, SOP và hướng dẫn theo vai trò.
- Lập lịch hypercare và nguồn lực theo ca/khu vực.
- Chốt danh sách known issues, workaround và rủi ro được chấp nhận.
- Đào tạo service desk và nhóm hỗ trợ tuyến 2.
- Chuẩn bị dashboard adoption và báo cáo ticket.

### 3.2. Hypercare

Hypercare là giai đoạn hỗ trợ tăng cường ngay sau go-live, thường có sự tham gia của nhóm dự án, functional consultant, IT, process owner và key user. Thời lượng phải được quyết định theo quy mô, rủi ro và mức độ ổn định, không mặc định cùng một số ngày cho mọi dự án.

Mục tiêu:

- Giải quyết nhanh các vấn đề ảnh hưởng hoạt động.
- Giúp người dùng hoàn tất công việc thật bằng quy trình mới.
- Theo dõi chất lượng dữ liệu, giao dịch và tích hợp.
- Phát hiện khoảng trống đào tạo và tài liệu.
- Chuyển tri thức từ nhóm dự án sang đội vận hành.
- Xác định vấn đề cần sửa ngay và vấn đề cần đưa vào backlog cải tiến.

### 3.3. Chuyển sang BAU

Khi dịch vụ ổn định, quyền sở hữu hỗ trợ chuyển dần sang các đội vận hành. Việc chuyển giao cần có:

- Service owner và process owner được xác nhận.
- Ma trận hỗ trợ và escalation được cập nhật.
- Knowledge base và runbook được tiếp nhận.
- Ticket đang mở có owner và kế hoạch.
- Access và quyền quản trị được chuyển giao/thu hồi.
- SLA, lịch trực và năng lực nhân sự đã sẵn sàng.
- Báo cáo adoption và process performance có người nhận.

### 3.4. Cải tiến liên tục

Sau hypercare, tiếp tục thu thập phản hồi, phân tích xu hướng và lập backlog cải tiến. Không nên đóng toàn bộ hoạt động quản trị thay đổi chỉ vì dự án đã kết thúc.

## 4. Xác định đối tượng và nhu cầu hỗ trợ

Người dùng không có cùng vai trò, mức độ ảnh hưởng hoặc nhu cầu. Kế hoạch hỗ trợ cần phân nhóm theo công việc thực tế.

### 4.1. Phân nhóm người dùng

| Nhóm | Ví dụ | Nhu cầu hỗ trợ |
| --- | --- | --- |
| Transaction users | Nhân viên mua hàng, kho, AP/AR | Hướng dẫn theo tác vụ và xử lý ngoại lệ |
| Approvers/managers | Trưởng bộ phận, controller | Quyền duyệt, dashboard, kiểm soát và escalation |
| Occasional users | Người chỉ dùng ERP cuối tháng/quý | Hướng dẫn ngắn, nhắc lại và hỗ trợ đúng thời điểm |
| Mobile/field users | Nhân viên hiện trường, giao nhận | Hỗ trợ thiết bị, kết nối và quy trình ngoại tuyến |
| Key users/champions | Đại diện phòng ban | Tài liệu sâu, quyền phản hồi và escalation |
| Support teams | Service desk, ERP admin, integration team | Runbook, knowledge base, diagnostic và quyền phù hợp |
| Executives | Sponsor, lãnh đạo đơn vị | Adoption dashboard, rủi ro và quyết định nguồn lực |

### 4.2. Đánh giá tác động và năng lực

Với từng nhóm, xác định:

- Công việc nào thay đổi.
- Tần suất sử dụng ERP.
- Mức độ ảnh hưởng nếu thao tác sai.
- Kỹ năng hiện tại và khoảng trống.
- Mức độ tự tin và thái độ với thay đổi.
- Ngôn ngữ, địa điểm, ca làm và khả năng tham gia đào tạo.
- Người quản lý trực tiếp có thể hỗ trợ hay không.

Không suy đoán khả năng sử dụng từ chức danh. Cần quan sát công việc, hỏi người dùng và phân tích kết quả thực hành.

### 4.3. Persona và support journey

Một nhân viên kho làm theo ca cần tài liệu nhanh tại điểm làm việc và hỗ trợ ngoài giờ hành chính. Kế toán AP có thể cần hướng dẫn sâu về đối chiếu và xử lý invoice block vào cuối kỳ. Quản lý duyệt cần biết cách xử lý khi người duyệt vắng mặt. Những khác biệt này phải phản ánh trong lịch hỗ trợ và nội dung hướng dẫn.

## 5. Mô hình hỗ trợ nhiều tuyến

Một mô hình nhiều tuyến giúp xử lý câu hỏi phổ biến nhanh và chuyển vấn đề phức tạp tới đúng chuyên gia.

### 5.1. Các tuyến hỗ trợ

| Tuyến | Vai trò | Ví dụ trách nhiệm |
| --- | --- | --- |
| Tier 0 – Self-service | Knowledge base, FAQ, hướng dẫn và chatbot nội bộ nếu được duyệt | Người dùng tự tìm cách xử lý thao tác chuẩn |
| Tier 1 – Service desk | Tiếp nhận, xác minh, phân loại và xử lý vấn đề phổ biến | Đăng nhập, truy cập, hướng dẫn ticket |
| Tier 2 – Business/functional support | Key user, process owner, ERP functional support | Quy trình, cấu hình nghiệp vụ, lỗi module |
| Tier 3 – Technical/vendor support | ERP platform, DBA, integration, nhà cung cấp | Lỗi nền tảng, code, database, interface |
| Governance/escalation | Business sponsor, service owner, steering group | Quyết định rủi ro, ưu tiên và thay đổi lớn |

### 5.2. Quy tắc chuyển tuyến

- Tier 1 phải ghi đủ thông tin trước khi chuyển.
- Tier 2 xác định vấn đề thuộc quy trình, dữ liệu hay chức năng.
- Tier 3 xử lý nguyên nhân kỹ thuật và cung cấp kết quả kiểm chứng.
- Process owner xác nhận tác động và chấp nhận workaround nghiệp vụ.
- Ticket chỉ đóng khi người dùng hoặc owner xác nhận kết quả theo quy tắc.

Không chuyển vòng giữa các nhóm mà không có owner chịu trách nhiệm. Một ticket phải có người điều phối xuyên suốt, kể cả khi nhiều đội cùng xử lý.

### 5.3. Kênh tiếp nhận

Có thể dùng service portal, hotline, email hỗ trợ, kênh chat doanh nghiệp hoặc champion tại đơn vị. Kênh nào được chọn phải có quy tắc ghi nhận ticket và bảo vệ thông tin. Không để yêu cầu quan trọng chỉ nằm trong tin nhắn cá nhân hoặc cuộc gọi không có hồ sơ.

## 6. Thiết kế lịch trực và năng lực hỗ trợ

### 6.1. Xác định nhu cầu

Ước tính nhu cầu hỗ trợ dựa trên:

- Số người dùng và địa điểm.
- Số giao dịch và mức phức tạp.
- Lịch vận hành theo ca.
- Thời điểm cao điểm: chốt đơn, nhập hàng, payroll, đóng kỳ.
- Lịch tích hợp và cut-off bên ngoài.
- Số known issues và defect còn mở.
- Mức độ tự phục vụ và năng lực key user.

### 6.2. Lịch trực

| Nhóm hỗ trợ | Lịch cần xác định |
| --- | --- |
| Service desk | Giờ hoạt động, ca trực, ngày nghỉ và hotline |
| Key user/champion | Khung giờ theo ca và khu vực |
| Functional support | Lịch hỗ trợ module và thời gian escalation |
| Technical/on-call | Trực sự cố nghiêm trọng và ngoài giờ |
| Process owner | Thời gian quyết định workaround và ngoại lệ |
| Vendor | Hợp đồng hỗ trợ, timezone và escalation path |

### 6.3. Dự phòng nguồn lực

Không để một key user là điểm hỗ trợ duy nhất cho toàn bộ đơn vị. Cần có người thay thế, tài liệu và cơ chế chia sẻ tri thức. Nếu key user đồng thời giữ công việc giao dịch, phải có phân bổ thời gian và người quản lý xác nhận.

### 6.4. Quản lý quá tải

Theo dõi ticket theo giờ, backlog, tuổi ticket, số lần chuyển tuyến và mức độ sử dụng champion. Nếu lượng yêu cầu tăng đột biến, cần bổ sung ca hỗ trợ, tăng nội dung self-service hoặc xử lý nguyên nhân gốc thay vì chỉ yêu cầu người dùng tự tìm hiểu.

## 7. Mạng lưới Change Champion và Key User

Champion là người hỗ trợ đồng nghiệp hiểu và thích nghi với thay đổi tại đơn vị. Key user thường có hiểu biết sâu về quy trình và giải pháp. Hai vai trò có thể do cùng một người đảm nhận nhưng mục tiêu cần được phân biệt.

### 7.1. Trách nhiệm

- Giải thích lợi ích và cách làm mới bằng ngôn ngữ của đơn vị.
- Hướng dẫn thao tác chuẩn và chia sẻ mẹo đã được xác nhận.
- Quan sát khó khăn và phản hồi về adoption.
- Nhận diện tin đồn, hiểu nhầm và kháng cự.
- Thu thập câu hỏi lặp lại để cập nhật FAQ.
- Chuyển incident hoặc change request tới đúng tuyến.
- Hỗ trợ người mới và người dùng ít sử dụng.

Champion không tự ý sửa cấu hình, cấp quyền, bỏ qua kiểm soát hoặc hứa rằng yêu cầu sẽ được triển khai. Họ cần có ranh giới trách nhiệm rõ ràng.

### 7.2. Chọn champion

Nên lựa chọn người:

- Được đồng nghiệp tin tưởng.
- Hiểu công việc và có thái độ học hỏi.
- Có khả năng truyền đạt và lắng nghe.
- Đại diện được nhiều ca/địa điểm/nhóm người dùng.
- Có thời gian được quản lý phân bổ.
- Biết khi nào cần chuyển vấn đề lên owner.

Không chỉ chọn người giỏi công nghệ hoặc người có chức danh cao; sự tin cậy và khả năng hỗ trợ tại chỗ rất quan trọng.

### 7.3. Duy trì mạng lưới

- Họp ngắn theo nhịp tuần trong hypercare.
- Có kênh hỏi đáp và kho tài liệu chung.
- Chia sẻ known issues và giải pháp đã xác nhận.
- Ghi nhận vấn đề lặp lại và xu hướng theo đơn vị.
- Cập nhật champion khi nhân sự thay đổi.
- Tổ chức buổi trao đổi sau mỗi mốc cải tiến lớn.

## 8. Củng cố đào tạo sau go-live

Đào tạo trước go-live thường không đủ để hình thành kỹ năng bền vững. Người dùng cần học đúng lúc phát sinh công việc và có cơ hội thực hành lại.

### 8.1. Các hình thức củng cố

- Microlearning theo một tác vụ ngắn.
- Job aid/cheat sheet tại điểm làm việc.
- Video thao tác ngắn đã được phê duyệt.
- Office hour với key user hoặc trainer.
- Coaching trực tiếp theo tình huống.
- Refresher session trước kỳ đóng sổ hoặc mùa cao điểm.
- Bài thực hành cho nhân viên mới.
- FAQ và knowledge article từ câu hỏi thực tế.

### 8.2. Đào tạo theo vai trò và sự kiện

Ví dụ:

- Nhân viên kho nhận hàng thiếu: hướng dẫn xử lý partial receipt.
- AP gặp invoice mismatch: hướng dẫn đối chiếu PO–GR–Invoice.
- Quản lý vắng mặt: hướng dẫn delegation/approval backup theo policy.
- Kế toán cuối kỳ: hướng dẫn reconciliation và báo cáo close.
- Nhân viên bán hàng: hướng dẫn delivery status và đơn hàng còn mở.

Nội dung cần khớp cấu hình và SOP đang có hiệu lực. Không chia sẻ workaround không được phê duyệt như thể đó là quy trình chính thức.

### 8.3. Đánh giá hiệu quả học tập

Không chỉ đếm số người tham gia. Có thể đo:

- Tỷ lệ hoàn thành nội dung bắt buộc.
- Kết quả bài thực hành theo role.
- Số lỗi thao tác lặp lại.
- Tỷ lệ ticket “how-to” giảm theo thời gian.
- Mức độ tự tin do người dùng tự đánh giá kết hợp quan sát.
- Khả năng hoàn thành tác vụ không cần hỗ trợ.

## 9. Truyền thông sau go-live

Truyền thông cần duy trì sự rõ ràng và tin cậy. Người dùng cần biết điều gì đã thay đổi, đang có vấn đề gì, nơi tìm trợ giúp và khi nào có cập nhật tiếp theo.

### 9.1. Nội dung truyền thông

- Trạng thái dịch vụ và quy trình.
- Thay đổi hoặc known issue đã xác nhận.
- Workaround được phép và thời hạn sử dụng.
- Kênh hỗ trợ, giờ trực và escalation.
- Mẹo thao tác hoặc bài học mới.
- Lịch đào tạo và office hour.
- Kết quả cải tiến và thay đổi sắp tới.
- Cảm ơn và ghi nhận đóng góp của người dùng.

### 9.2. Phân nhóm thông điệp

| Đối tượng | Nội dung phù hợp |
| --- | --- |
| End user | Việc cần làm, cách xin trợ giúp và thay đổi ảnh hưởng trực tiếp |
| Manager | Tình hình adoption, năng lực nhóm, rủi ro và hành động cần hỗ trợ |
| Champion/key user | Known issue, FAQ, hướng dẫn và escalation |
| Executive sponsor | Business impact, adoption trend, quyết định nguồn lực |
| Support team | Runbook, lỗi đã biết, ưu tiên và lịch triển khai |

### 9.3. Truyền thông sự cố

Thông báo phải phân biệt:

- Đã xác nhận và đang điều tra.
- Dịch vụ bị ảnh hưởng.
- Công việc cần tạm dừng hoặc workaround được phép.
- Owner và thời điểm cập nhật tiếp theo.
- Phạm vi đã khôi phục.

Không đưa suy đoán nguyên nhân hoặc thời gian phục hồi chưa được xác nhận. Không đổ lỗi cho người dùng khi nguyên nhân có thể thuộc quy trình, dữ liệu hoặc hệ thống.

## 10. Thu thập phản hồi và nhận diện kháng cự

Kháng cự thay đổi không phải lúc nào cũng là thái độ tiêu cực. Người dùng có thể phản ứng vì quy trình mới làm tăng bước nhập liệu, dữ liệu chưa đúng, quyền bị thiếu, KPI chưa điều chỉnh hoặc họ chưa hiểu lợi ích.

### 10.1. Nguồn phản hồi

- Service desk ticket và câu hỏi lặp lại.
- Champion network.
- Khảo sát pulse ngắn.
- Phỏng vấn nhóm người dùng.
- Quan sát công việc tại kho/nhà máy/văn phòng.
- Adoption analytics và log sử dụng phù hợp chính sách.
- Process performance và lỗi vận hành.
- Retrospective sau hypercare.

### 10.2. Phân loại nguyên nhân

| Nguyên nhân | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| Thiếu kỹ năng | Thao tác sai hoặc hỏi lặp lại | Coaching, job aid, thực hành |
| Thiếu quyền | Không thể hoàn thành bước được giao | Rà soát role và workflow |
| Dữ liệu kém | Không tìm thấy master hoặc thông tin sai | Data steward xử lý |
| Quy trình chưa phù hợp | Nhiều bước vòng lại, ngoại lệ thường xuyên | Process owner đánh giá |
| Hiệu năng/kỹ thuật | Chậm, timeout, lỗi tích hợp | IT/technical support |
| Khối lượng công việc | Nhân viên không có thời gian học và làm kép | Manager điều chỉnh capacity |
| Thiếu tin tưởng | Người dùng giữ file riêng hoặc kiểm tra chéo thủ công | Minh bạch dữ liệu, đối soát và truyền thông |
| KPI không đồng bộ | Hệ thống mới khuyến khích hành vi khác | Lãnh đạo xem lại mục tiêu và đo lường |

### 10.3. Lắng nghe và phản hồi

Khi nhận phản hồi:

1. Ghi nhận vấn đề bằng ví dụ cụ thể.
2. Hỏi bối cảnh và tác động công việc.
3. Xác minh bằng dữ liệu hoặc quan sát.
4. Phân loại nguyên nhân và owner.
5. Phản hồi người gửi về hướng xử lý.
6. Theo dõi xem vấn đề đã giảm hay chưa.

Không hứa thay đổi ngay khi chưa đánh giá tác động. Nếu chưa thể đáp ứng, giải thích lý do và phương án hiện tại.

## 11. Phân biệt incident, training need và change request

### 11.1. Cây quyết định phân luồng

~~~mermaid
flowchart TD
    A["User reports a problem or suggestion"] --> B{"Is service unavailable or behaving incorrectly?"}
    B -- "Yes" --> C["Incident / defect triage"]
    B -- "No" --> D{"Can the user complete the approved process?"}
    D -- "No" --> E{"Is it a skill or knowledge gap?"}
    E -- "Yes" --> F["Training / coaching"]
    E -- "No" --> G["Access, data or process support"]
    D -- "Yes" --> H{"Is a new capability or process change requested?"}
    H -- "Yes" --> I["Change request / improvement backlog"]
    H -- "No" --> J["How-to support / knowledge article"]
~~~

### 11.2. Tiêu chí phân loại

- **Incident:** hệ thống không hoạt động như baseline đã duyệt hoặc dịch vụ bị gián đoạn.
- **Defect:** kết quả khác yêu cầu hoặc acceptance criteria.
- **Training need:** chức năng hoạt động đúng nhưng người dùng chưa biết cách thực hiện.
- **Access request:** cần quyền theo vai trò và approval.
- **Data issue:** master/transaction data sai hoặc thiếu.
- **Process clarification:** SOP hoặc trách nhiệm chưa rõ.
- **Change request:** đề nghị thay đổi phạm vi, chức năng, workflow hoặc chính sách.
- **Improvement:** đề xuất tối ưu trong governance BAU.

### 11.3. Không dùng change request để che defect

Nếu hệ thống không đáp ứng yêu cầu đã ký, phải ghi defect hoặc incident theo quy trình. Không chuyển thành change request có tính phí hoặc backlog tùy chọn chỉ để tránh trách nhiệm sửa lỗi. Ngược lại, nhu cầu mới chưa nằm trong baseline không tự động được coi là defect.

## 12. Quản lý backlog cải tiến sau go-live

Sau khi quy trình ổn định, người dùng sẽ đề xuất thay đổi để giảm bước, thêm báo cáo hoặc hỗ trợ tình huống mới. Backlog cần có governance để tránh thay đổi nhỏ tích tụ thành tùy biến không kiểm soát.

### 12.1. Thông tin của một đề xuất

- Problem statement và nhóm người dùng bị ảnh hưởng.
- Quy trình/role/module liên quan.
- Tác động hiện tại và tần suất.
- Lợi ích kỳ vọng và cách đo.
- Rủi ro, kiểm soát và dữ liệu liên quan.
- Workaround hiện có.
- Effort, chi phí và phụ thuộc.
- Owner đề xuất và người phê duyệt.
- Mức ưu tiên và thời điểm xem xét.

### 12.2. Tiêu chí ưu tiên

Có thể cân nhắc:

- Tác động tới an toàn, tuân thủ và kiểm soát.
- Số người dùng/quy trình bị ảnh hưởng.
- Tần suất và mức độ nghiêm trọng.
- Lợi ích tài chính hoặc năng suất.
- Chi phí và độ phức tạp.
- Tác động tới tích hợp, dữ liệu và báo cáo.
- Rủi ro khi không thay đổi.

### 12.3. Governance

Thay đổi cần qua owner và quy trình change control phù hợp. Cần phân biệt cấu hình nhỏ, thay đổi báo cáo, thay đổi quy trình và phát triển tùy biến. Mọi thay đổi phải đánh giá impact, kiểm thử, phê duyệt, truyền thông và cập nhật tài liệu/đào tạo.

## 13. Đo mức độ chấp nhận và hiệu quả hỗ trợ

Không thể đánh giá adoption chỉ bằng số lượt đăng nhập. Người dùng có thể đăng nhập nhưng vẫn xử lý ngoài hệ thống hoặc nhập dữ liệu tối thiểu.

### 13.1. Các nhóm chỉ số

| Nhóm | Chỉ số ví dụ | Câu hỏi |
| --- | --- | --- |
| Reach | Tỷ lệ người dùng mục tiêu đã được tiếp cận/đào tạo | Ai đã nhận hỗ trợ? |
| Activation | Người dùng thực hiện giao dịch đầu tiên đúng vai trò | Ai đã bắt đầu dùng? |
| Adoption | Tỷ lệ quy trình/giao dịch thực hiện trong ERP | Hệ thống có được dùng trong công việc thật? |
| Proficiency | Tỷ lệ hoàn thành tác vụ đúng ngay lần đầu | Người dùng có làm đúng? |
| Compliance | Tỷ lệ giao dịch đi đúng workflow/approval | Kiểm soát có được tuân thủ? |
| Support | Ticket volume, first response, resolution time, reopen rate | Hỗ trợ có hiệu quả? |
| Learning | Hoàn thành đào tạo và kết quả thực hành | Năng lực có tăng? |
| Business outcome | Cycle time, error rate, backlog, service level | Công việc có cải thiện? |

### 13.2. Ví dụ KPI adoption

\[
\text{ERP Adoption Rate} =
\frac{\text{Số giao dịch đủ điều kiện được xử lý trong ERP}}
{\text{Tổng số giao dịch đủ điều kiện}}
\times 100\%
\]

Định nghĩa phải nêu rõ giao dịch đủ điều kiện, thời kỳ, hệ thống nguồn và cách xử lý ngoại lệ. Không tính một giao dịch đã nhập lại nhiều lần như nhiều giao dịch hoàn tất.

### 13.3. Chỉ số hỗ trợ

- Ticket theo process/module/role.
- First response time.
- Mean time to resolve.
- First contact resolution.
- Reopen rate.
- Ticket aging/backlog.
- Tỷ lệ câu hỏi how-to.
- Tỷ lệ ticket lặp lại do cùng root cause.
- Mức hài lòng sau khi giải quyết.

### 13.4. Cảnh báo khi diễn giải adoption

Adoption thấp có thể do thiếu quyền, volume thấp, dữ liệu lỗi hoặc quy trình chưa phát sinh trong kỳ; không mặc định người dùng chống đối. Adoption cao cũng không chứng minh chất lượng nếu người dùng tạo giao dịch sai hoặc bỏ qua kiểm soát. Cần đọc cùng proficiency, data quality và business outcome.

## 14. Kế hoạch hỗ trợ theo quy trình ERP

### 14.1. Procure-to-Pay

- Hỗ trợ buyer xử lý PO, approval và thay đổi nhà cung cấp.
- Hỗ trợ kho nhận đủ/thiếu, QC Hold và GR correction theo quyền.
- Hỗ trợ AP xử lý invoice mismatch, GR/IR và payment block.
- Hướng dẫn approver xử lý queue và delegation theo policy.
- Theo dõi lỗi tích hợp, duplicate receipt và payment status Unknown.

### 14.2. Order-to-Cash

- Hỗ trợ sales tạo đơn, kiểm tra credit và xử lý đơn còn mở.
- Hướng dẫn kho picking, delivery và goods issue.
- Hỗ trợ AR xử lý invoice, receipt và unapplied cash.
- Theo dõi lỗi giá, thuế, customer master và báo cáo doanh thu.

### 14.3. Inventory/Manufacturing

- Hỗ trợ kiểm kê, điều chỉnh, lot/serial và UOM.
- Hướng dẫn xử lý hàng QC Hold, blocked và damaged.
- Hỗ trợ production order, consumption, WIP và variance.
- Theo dõi backlog interface và reconciliation kho.

### 14.4. Finance/Period Close

- Hỗ trợ journal, posting period và approval.
- Hướng dẫn AR/AP reconciliation, GR/IR và bank reconciliation.
- Củng cố cách đọc trial balance và báo cáo.
- Tăng cường hỗ trợ trước và trong kỳ đóng sổ.

### 14.5. HR/Payroll

- Hỗ trợ quyền xem dữ liệu nhân sự và lương.
- Hướng dẫn chốt payroll và kiểm tra kết quả.
- Theo dõi phân bổ chi phí và interface sang GL.
- Bảo đảm câu hỏi về dữ liệu cá nhân được xử lý theo kênh hạn chế quyền.

## 15. Lập lịch hỗ trợ và hoạt động củng cố

### 15.1. Lịch hoạt động mẫu

| Giai đoạn | Hoạt động | Đầu ra |
| --- | --- | --- |
| Trước go-live | Công bố support model, đào tạo champion, chuẩn bị FAQ | Support readiness pack |
| Tuần đầu | War room, hỗ trợ tại chỗ, cập nhật known issues hằng ngày | Daily issue/adoption report |
| Tuần tiếp theo | Coaching theo quy trình, rà soát ticket lặp | Targeted training plan |
| Cuối hypercare | Đánh giá readiness BAU và chuyển giao ticket | Transition acceptance |
| Tháng đầu BAU | Pulse survey, adoption review và office hour | Adoption action plan |
| Theo quý | Rà soát KPI, backlog và nội dung đào tạo | Continuous improvement roadmap |

Đây là lịch minh họa. Nhịp hoạt động thực tế cần dựa trên số site, ca làm, mức độ ổn định và mùa vụ.

### 15.2. Daily/weekly review

Trong hypercare, review ngắn mỗi ngày có thể xem:

- Sự cố Critical/High.
- Ticket mới, ticket quá hạn và ticket lặp.
- Quy trình chưa thể hoàn tất.
- Dữ liệu/integration backlog.
- Nhóm người dùng cần coaching.
- Known issue và thông báo cần gửi.
- Quyết định cần business owner.

Khi chuyển sang BAU, giảm tần suất theo mức ổn định nhưng vẫn duy trì review xu hướng.

## 16. Knowledge base và tài liệu hỗ trợ

### 16.1. Cấu trúc knowledge article

Mỗi bài hướng dẫn nên có:

- Tiêu đề theo câu hỏi/công việc.
- Đối tượng và role áp dụng.
- Phiên bản ERP/quy trình.
- Điều kiện trước.
- Các bước thao tác.
- Kết quả mong đợi.
- Ngoại lệ và khi nào cần escalation.
- Ảnh minh họa đã che dữ liệu.
- Owner, ngày rà soát và version.

### 16.2. Quản trị nội dung

- Có owner cho mỗi bài.
- Đặt ngày rà soát định kỳ hoặc theo thay đổi.
- Gỡ hoặc đánh dấu tài liệu lỗi thời.
- Liên kết bài hướng dẫn với ticket/incident phổ biến.
- Ghi nhận lượt xem và phản hồi hữu ích.
- Kiểm soát quyền với tài liệu nhạy cảm.

### 16.3. Không biến workaround thành quy trình chuẩn

Workaround chỉ được dùng trong phạm vi, thời hạn và người phê duyệt đã xác định. Nếu workaround trở thành cách làm thường xuyên, process owner phải đánh giá nguyên nhân và quyết định sửa quy trình hoặc hệ thống. Tài liệu phải ghi rõ trạng thái tạm thời.

## 17. Quản lý known issues và rủi ro sau go-live

Known issue register giúp người dùng và nhóm hỗ trợ biết giới hạn hiện tại, tránh mỗi người xử lý theo một cách khác nhau.

| Trường | Nội dung |
| --- | --- |
| Issue ID | Mã duy nhất |
| Description | Mô tả và điều kiện phát sinh |
| Affected process/role | Quy trình và người dùng bị ảnh hưởng |
| Business impact | Tác động vận hành/tài chính |
| Workaround | Cách xử lý tạm đã duyệt |
| Owner | Người chịu trách nhiệm |
| Target date | Hạn khắc phục hoặc rà soát |
| Status | Open/In progress/Resolved/Accepted risk |
| Communication | Người dùng nào đã được thông báo |
| Evidence | Ticket, defect và quyết định liên quan |

Không để known issue không có owner hoặc hạn rà soát. Nếu workaround làm phát sinh thao tác thủ công, cần kiểm soát nhập bù, đối soát và quyền.

## 18. Quản lý sức khỏe thay đổi và nguy cơ quay lại cách làm cũ

Sau go-live, người dùng có thể quay lại spreadsheet, email hoặc quy trình song song. Hành vi này có thể tạo dữ liệu phân mảnh, thiếu kiểm soát và báo cáo không đáng tin.

### 18.1. Dấu hiệu

- Giao dịch được ghi ngoài ERP nhưng không nhập lại.
- Người dùng duy trì file riêng như nguồn chính.
- Chứng từ ERP được tạo muộn chỉ để hoàn tất báo cáo.
- Dùng tài khoản người khác để tránh xin quyền.
- Quy trình phê duyệt bị thực hiện ngoài hệ thống.
- Số liệu ERP và báo cáo thủ công thường xuyên lệch.

### 18.2. Cách xử lý

1. Xác minh nguyên nhân bằng quan sát và dữ liệu.
2. Đánh giá xem ERP có thực sự hỗ trợ quy trình không.
3. Kiểm tra quyền, hiệu năng, dữ liệu và đào tạo.
4. Trao đổi với quản lý và người dùng bị ảnh hưởng.
5. Điều chỉnh quy trình, hỗ trợ hoặc cấu hình qua governance.
6. Theo dõi hành vi và kết quả sau can thiệp.

Không chỉ dùng biện pháp kỷ luật hoặc yêu cầu “phải dùng ERP” khi nguyên nhân là quy trình chưa khả thi hoặc hệ thống chưa sẵn sàng.

## 19. Chuyển giao từ hypercare sang BAU

### 19.1. Điều kiện tiếp nhận

- Service owner và process owner được chỉ định.
- Tier 1/2/3 support model được thống nhất.
- Knowledge base, SOP, runbook và known issue register được bàn giao.
- Ticket mở có owner, severity, due date và next action.
- Lịch trực, on-call và escalation được kích hoạt.
- Key user/champion có người thay thế.
- Dashboard ticket/adoption và báo cáo vận hành có owner.
- Access, quyền admin, service account và vendor support được rà soát.
- Đội BAU đã thực hành xử lý incident và câu hỏi nghiệp vụ.
- Business owner chấp nhận mức rủi ro còn lại.

### 19.2. Chuyển giao tri thức

Không chỉ gửi tài liệu. Cần tổ chức:

- Walkthrough kiến trúc hỗ trợ và dependency.
- Diễn tập ticket từ tiếp nhận tới đóng.
- Diễn tập lỗi tích hợp hoặc quy trình nghiệp vụ.
- Hướng dẫn cập nhật knowledge article.
- Giải thích known issues và workaround.
- Quan sát BAU tự xử lý một số case trước khi nhóm dự án rút.

### 19.3. Rút nhóm dự án

Rút consultant hoặc nhóm dự án theo từng phần, dựa trên mức sẵn sàng. Các vấn đề chưa giải quyết cần có owner BAU tiếp nhận và cam kết hỗ trợ theo hợp đồng. Không để toàn bộ tri thức nằm ở một cá nhân sắp kết thúc hợp đồng.

## 20. RACI và trách nhiệm

| Hoạt động | Business Sponsor | Change Lead | Process Owner | Service Desk | Key User/Champion | IT/Vendor |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Phê duyệt support model | A | R | C | C | I | C |
| Xác định nhu cầu theo nhóm | I | A/R | R | C | C | I |
| Lập lịch hypercare | I | A/R | R | R | C | C |
| Tiếp nhận incident | I | C | C | A/R | C | R |
| Hỗ trợ quy trình nghiệp vụ | I | C | A | C | R | R |
| Đào tạo tăng cường | I | A | R | C | R | C |
| Quản lý change request | C | C | A/R | I | C | R |
| Theo dõi adoption | A | R | R | C | C | C |
| Chấp nhận chuyển sang BAU | A | R | R | R | C | C |
| Duy trì cải tiến | C | C | A/R | C | R | R |

RACI phải được cụ thể hóa bằng tên đơn vị và vai trò trong dự án. Business sponsor chịu trách nhiệm bảo trợ và quyết định nguồn lực; process owner chịu trách nhiệm quy trình; service desk chịu trách nhiệm điều phối ticket; change lead điều phối hoạt động adoption.

## 21. KPI đánh giá hỗ trợ thay đổi sau go-live

| KPI | Cách đo | Ý nghĩa |
| --- | --- | --- |
| User activation | Người dùng mục tiêu đã thực hiện giao dịch đầu tiên / tổng người dùng mục tiêu | Mức bắt đầu sử dụng |
| Process adoption | Giao dịch đủ điều kiện được xử lý trong ERP / tổng giao dịch đủ điều kiện | Mức sử dụng quy trình chuẩn |
| Task proficiency | Tác vụ hoàn thành đúng không cần trợ giúp / tổng tác vụ quan sát | Năng lực thực hành |
| Training reinforcement reach | Người dùng nhận nội dung củng cố / nhóm mục tiêu | Mức tiếp cận |
| Ticket rate | Ticket theo nhóm người dùng hoặc số giao dịch | Nhu cầu hỗ trợ tương đối |
| First contact resolution | Ticket giải quyết tại tuyến đầu / ticket đủ điều kiện | Hiệu quả Tier 1 |
| Mean time to resolve | Thời gian xử lý trung bình theo severity | Tốc độ giải quyết |
| Repeat issue rate | Ticket lặp cùng nguyên nhân / tổng ticket | Hiệu quả xử lý gốc |
| Knowledge usefulness | Đánh giá hữu ích và tỷ lệ tự giải quyết | Hiệu quả self-service |
| Business process outcome | Cycle time, error rate, backlog, service level | Tác động vận hành |

### 21.1. Phân tích theo nhóm

Không chỉ xem adoption toàn doanh nghiệp. Cần phân tích theo site, ca làm, role, quy trình và nhóm người dùng. Một đơn vị có adoption cao có thể che giấu một nhóm ca đêm chưa được hỗ trợ.

### 21.2. Baseline và mục tiêu

Chỉ số cần có baseline trước go-live hoặc kỳ đầu có dữ liệu đáng tin cậy, mục tiêu, owner, nguồn và cách tính. Không đặt mục tiêu tùy ý rồi đánh giá cá nhân theo số lượt đăng nhập.

## 22. Kế hoạch hoạt động sau go-live mẫu

### 22.1. Lịch theo giai đoạn

| Thời điểm tương đối | Trọng tâm | Hoạt động |
| --- | --- | --- |
| Trước go-live | Sẵn sàng hỗ trợ | Chốt roster, kênh, runbook, FAQ và lịch trực |
| Ngày đầu | Ổn định công việc | War room, floor walking, theo dõi giao dịch trọng yếu |
| Tuần 1 | Xử lý vấn đề lặp | Daily triage, coaching tại chỗ, cập nhật known issues |
| Tuần 2–4 | Củng cố kỹ năng | Microlearning, office hour, rà soát adoption theo role |
| Cuối hypercare | Chuyển giao | BAU shadowing, kiểm tra runbook, ký nhận ticket |
| Tháng 2–3 | Ổn định BAU | Weekly/monthly adoption review, ưu tiên backlog |
| Sau đó | Cải tiến liên tục | Quarterly review, đào tạo nhân viên mới, đánh giá KPI |

Mốc thời gian là ví dụ để lập kế hoạch; dự án cần điều chỉnh theo mức độ phức tạp và tiêu chí ổn định.

### 22.2. Daily hypercare huddle

Nội dung họp ngắn:

1. Sự cố ảnh hưởng quy trình và người dùng.
2. Ticket Critical/High và ticket quá hạn.
3. Known issues và workaround.
4. Quy trình đang bị nghẽn.
5. Nhóm người dùng cần hỗ trợ thêm.
6. Quyết định cần process owner hoặc sponsor.
7. Thông điệp cần gửi trong ngày.

### 22.3. Weekly adoption review

Xem xu hướng ticket, proficiency, giao dịch ngoài ERP, process cycle time, feedback và backlog cải tiến. Chọn một số vấn đề có tác động lớn để xử lý gốc, không chỉ rà từng ticket.

## 23. Bài tập thực hành: hỗ trợ thay đổi sau go-live tại kho

### 23.1. Bối cảnh

Một doanh nghiệp đã go-live ERP cùng WMS tại ba kho. Trong tuần đầu:

- Nhân viên ca ngày tạo goods receipt trên WMS và ERP đồng bộ đúng.
- Nhân viên ca đêm thường ghi phiếu giấy vì ít được tham gia đào tạo.
- Một số receipt bị gửi lại sau timeout và kho lo ngại tồn kho bị nhân đôi.
- Key user của kho chính nhận nhiều câu hỏi và bắt đầu quá tải.
- Quản lý kho muốn cho phép một số nhân viên dùng chung tài khoản để thao tác nhanh.
- Service desk nhận cả lỗi tích hợp, câu hỏi thao tác và đề xuất thay đổi quy trình.

### 23.2. Nhiệm vụ

1. Phân loại các vấn đề thành incident, training need, access request, process issue hoặc change request.
2. Xác định nhóm người dùng bị ảnh hưởng và nhu cầu riêng của ca đêm.
3. Thiết kế mô hình Tier 0–3 và escalation.
4. Đề xuất kế hoạch coaching/office hour cho ca đêm.
5. Xác định cách xử lý lo ngại duplicate receipt bằng bằng chứng và đối soát.
6. Đề xuất phương án giảm quá tải key user và người thay thế.
7. Đánh giá rủi ro của tài khoản dùng chung và phương án đúng.
8. Chọn chỉ số adoption/proficiency/support để theo dõi trong các tuần tiếp theo.
9. Đặt điều kiện chuyển từ hypercare sang BAU.

### 23.3. Hướng dẫn tự đối chiếu

- Thiếu đào tạo ca đêm là training/adoption gap; cần lịch hỗ trợ theo ca, không chỉ gửi lại slide.
- Receipt gửi lại sau timeout là incident/integration concern; cần tra source event ID, target GR và trạng thái commit trước khi retry.
- Lo ngại duplicate cần được giải quyết bằng kiểm tra idempotency và reconciliation, sau đó truyền thông kết quả.
- Quá tải key user là vấn đề capacity; cần thêm champion, luân phiên và thời gian được quản lý phân bổ.
- Dùng chung tài khoản làm mất khả năng truy trách nhiệm; phải dùng định danh riêng và cấp quyền theo role.
- Change request chỉ được xem xét sau khi phân biệt lỗi so với thiết kế đã duyệt và nhu cầu mới.
- BAU chỉ tiếp nhận khi có owner, lịch hỗ trợ, runbook, ticket backlog và người thay thế.

## 24. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Kết thúc change management ở go-live | Người dùng thiếu hỗ trợ khi gặp tình huống thật | Lập kế hoạch sau go-live và BAU |
| Chỉ có war room, không có support model | Vấn đề bị chuyển vòng và phụ thuộc nhóm dự án | Phân tuyến Tier 0–3 và owner |
| Chỉ đào tạo lại bằng slide | Không giải quyết khoảng trống kỹ năng thực tế | Coaching theo tác vụ và role |
| Dùng key user không có thời gian | Champion quá tải, công việc chính bị ảnh hưởng | Phân bổ capacity và người thay thế |
| Đếm login làm adoption | Không biết người dùng có hoàn thành công việc đúng không | Đo process adoption và proficiency |
| Xem mọi phản hồi là chống đối | Bỏ qua vấn đề quy trình/dữ liệu/quyền | Phân tích nguyên nhân gốc |
| Đẩy mọi yêu cầu thành change request | Lẫn defect với nhu cầu mới | Triage theo baseline và impact |
| Để workaround kéo dài không review | Quy trình tạm trở thành cách làm không kiểm soát | Owner, hạn và quyết định xử lý gốc |
| Rút consultant quá sớm | Mất tri thức và ticket không có người nhận | Transition acceptance và shadowing |
| Không rà quyền sau hypercare | Tài khoản tạm/quyền rộng còn tồn tại | Access review và thu hồi |
| Không theo dõi nhóm ca/địa điểm | Một số nhóm bị bỏ lại phía sau | Dashboard adoption phân đoạn |
| Chỉ đo ticket giảm | Người dùng có thể ngừng báo lỗi hoặc quay lại file riêng | Kết hợp feedback và business outcome |

## 25. Checklist nghiệm thu kế hoạch hỗ trợ thay đổi sau go-live

- [ ] Có change support plan với owner, phạm vi và lịch sau go-live.
- [ ] Hypercare có mục tiêu, nguồn lực, thời lượng và exit criteria.
- [ ] Service owner/process owner và Tier 0–3 support model được chỉ định.
- [ ] Kênh tiếp nhận, giờ hỗ trợ và escalation được công bố.
- [ ] Key user/champion có roster, người thay thế và capacity.
- [ ] Người dùng được phân nhóm theo role, site, ca và nhu cầu.
- [ ] Có kế hoạch coaching, microlearning và office hour.
- [ ] FAQ, SOP, runbook và known issue register có owner/version.
- [ ] Có quy tắc phân biệt incident, training, access, process và change request.
- [ ] Ticket backlog có owner, severity, due date và next action.
- [ ] Feedback và kháng cự được thu thập, phân tích nguyên nhân và phản hồi.
- [ ] Adoption/proficiency/support KPI có định nghĩa, baseline và owner.
- [ ] Dashboard theo dõi theo process, role, site và thời gian.
- [ ] Workaround có phạm vi, thời hạn và phê duyệt.
- [ ] BAU đã shadow và thực hành xử lý case.
- [ ] Quyền consultant/tạm thời được rà soát và thu hồi theo kế hoạch.
- [ ] Known issues và rủi ro còn lại được process owner chấp nhận.
- [ ] Điều kiện kết thúc hypercare và chuyển sang BAU được ký nhận.
- [ ] Backlog cải tiến có governance và nhịp rà soát sau dự án.

**Nguyên tắc cần nhớ:** hỗ trợ thay đổi không kết thúc khi ERP go-live. Người dùng cần được hỗ trợ đúng vai trò, đúng thời điểm và đúng kênh; vấn đề cần được phân biệt giữa lỗi, thiếu kỹ năng, thiếu quyền và nhu cầu cải tiến; adoption phải được đo bằng khả năng hoàn thành công việc đúng, không chỉ bằng lượt đăng nhập. Hypercare chỉ nên kết thúc khi đội BAU đã tiếp nhận tri thức, nguồn lực, trách nhiệm và có thể duy trì hỗ trợ cũng như cải tiến sau dự án.
