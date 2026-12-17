# Xây dựng mạng lưới key user hoặc change champion

## 1. Vai trò của mạng lưới key user và change champion

Trong dự án **ERP_IMPLEMENTATION**, thay đổi hệ thống tác động trực tiếp tới cách nhân viên tạo chứng từ, phê duyệt, nhận hàng, lập kế hoạch, kiểm soát tồn kho, ghi nhận chi phí và phối hợp giữa các phòng ban. Đào tạo tập trung hoặc gửi thông báo triển khai không đủ để bảo đảm người dùng hiểu thay đổi, thực hiện đúng quy trình và phản hồi kịp thời khi phát sinh vướng mắc.

Mạng lưới **key user** và **change champion** tạo ra các đầu mối gần với hoạt động hàng ngày của từng phòng ban, địa điểm và nhóm người dùng. Họ giúp dự án hiểu thực tế vận hành, kiểm chứng thiết kế, truyền đạt lý do thay đổi, hỗ trợ đồng nghiệp và đưa phản hồi về đúng nhóm xử lý.

Hai vai trò có phần giao nhau nhưng trọng tâm khác nhau:

- **Key user** đại diện góc nhìn nghiệp vụ, hiểu quy trình và dữ liệu, tham gia xác nhận yêu cầu, kiểm thử, chuẩn bị hướng dẫn và hỗ trợ người dùng xử lý tình huống trong phạm vi được đào tạo.
- **Change champion** tạo sự tham gia và chấp nhận thay đổi, giải thích lợi ích và tác động, lắng nghe băn khoăn, nhận diện phản kháng, kết nối lãnh đạo với nhân viên và thúc đẩy hành vi mới.

Một người có thể đảm nhiệm cả hai vai trò nếu có năng lực và đủ thời gian. Tuy nhiên, dự án phải ghi rõ trách nhiệm nào thuộc vai trò nào, tránh giao một danh xưng chung nhưng không có nhiệm vụ, quyền hạn hoặc thời lượng cụ thể.

Sau bài học, người học có thể:

1. Xác định mục tiêu, phạm vi và nguyên tắc thiết kế mạng lưới.
2. Ước lượng số lượng và cơ cấu key user/champion theo quy trình, địa điểm, ca làm và nhóm người dùng.
3. Xây dựng tiêu chí lựa chọn, đề cử và xác nhận người tham gia.
4. Phân định trách nhiệm, quyền hạn, thời gian và cơ chế báo cáo.
5. Thiết kế chương trình đào tạo, truyền thông và hỗ trợ hai chiều.
6. Đo mức độ tham gia, năng lực, độ phủ và mức sẵn sàng thay đổi.
7. Duy trì mạng lưới trong giai đoạn chuẩn bị, cutover, hypercare và vận hành ổn định.

## 2. Mục tiêu và nguyên tắc thiết kế

### 2.1. Mục tiêu của mạng lưới

Mạng lưới cần thực hiện được sáu nhiệm vụ:

1. **Đại diện người dùng:** đưa tiếng nói của nhóm nghiệp vụ vào thiết kế và quyết định triển khai.
2. **Kiểm chứng thực tế:** xác nhận quy trình, vai trò, dữ liệu và tình huống ngoại lệ có thể vận hành.
3. **Truyền thông thay đổi:** giúp nhân viên hiểu điều gì thay đổi, vì sao và cần làm gì.
4. **Phát triển năng lực:** hỗ trợ đào tạo, thực hành và hướng dẫn đồng nghiệp.
5. **Phản hồi và xử lý vấn đề:** thu thập câu hỏi, trở ngại, rủi ro và chuyển tới đúng owner.
6. **Duy trì áp dụng:** theo dõi hành vi sử dụng, nhận diện khoảng cách và đề xuất cải tiến sau go-live.

### 2.2. Nguyên tắc

- Có đại diện thực chất từ các nhóm bị ảnh hưởng, không chỉ chọn người có chức danh cao.
- Mỗi thành viên có quản lý trực tiếp đồng ý về thời gian tham gia.
- Vai trò, quyền hạn, đầu ra và tuyến escalation được ghi rõ.
- Có người thay thế khi thành viên nghỉ phép, đổi vị trí hoặc rời dự án.
- Thông tin hai chiều: dự án truyền đạt xuống và người dùng phản hồi lên.
- Không dùng mạng lưới để né trách nhiệm của process owner, project manager hoặc lãnh đạo.
- Không giao key user phê duyệt thay đổi chính sách hoặc tự ý sửa cấu hình sản xuất.
- Có cơ chế ghi nhận đóng góp và bảo vệ thời gian làm công việc chính.

### 2.3. Thiết kế theo mức độ ảnh hưởng

Không phải nhóm người dùng nào cũng cần cùng một số lượng đại diện. Ưu tiên mạng lưới cho:

- Quy trình thay đổi nhiều bước hoặc nhiều phòng ban.
- Nhóm có số lượng giao dịch lớn hoặc ảnh hưởng trực tiếp tới khách hàng.
- Địa điểm, nhà máy, kho hoặc ca làm việc ít tiếp cận nhóm dự án trung tâm.
- Vai trò có quyền phê duyệt, kiểm soát tài chính hoặc xử lý dữ liệu nhạy cảm.
- Nhóm đang dùng nhiều file ngoài hệ thống hoặc quy trình thủ công.
- Nhóm có mức độ sẵn sàng thấp hoặc lịch sử thay đổi khó khăn.

## 3. Phân biệt key user, change champion và các vai trò liên quan

### 3.1. So sánh vai trò

| Vai trò | Trọng tâm | Công việc điển hình | Không tự quyết định |
|---|---|---|---|
| Key user | Tính đúng đắn và khả năng vận hành nghiệp vụ. | Review quy trình, xác nhận yêu cầu, UAT, hướng dẫn thao tác, hỗ trợ nghiệp vụ cấp đầu. | Chính sách nghiệp vụ, kiến trúc giải pháp, thay đổi cấu hình sản xuất. |
| Change champion | Sự tham gia và chấp nhận thay đổi. | Truyền thông, lắng nghe, phản hồi, nhận diện tác động và thúc đẩy hành vi mới. | Thay đổi quy trình hoặc cam kết lợi ích chưa được phê duyệt. |
| Process owner | Kết quả và kiểm soát của quy trình. | Phê duyệt quy trình mục tiêu, KPI, ngoại lệ và quyền quyết định nghiệp vụ. | Chi tiết kỹ thuật ngoài thẩm quyền. |
| Project manager | Tiến độ, phạm vi, nguồn lực và điều phối. | Quản lý kế hoạch, rủi ro, dependency và quyết định dự án. | Chấp nhận rủi ro nghiệp vụ thay business owner nếu không được ủy quyền. |
| Trainer | Nội dung và chất lượng đào tạo. | Xây dựng tài liệu, lớp học, bài tập và đánh giá năng lực. | Phê duyệt quy trình nghiệp vụ. |
| Super user/support lead | Hỗ trợ người dùng và xử lý câu hỏi cấp đầu. | Phân loại ticket, hướng dẫn, theo dõi lỗi lặp và chuyển tuyến. | Sửa dữ liệu hoặc cấp quyền ngoài quy trình. |
| Sponsor/leader | Cam kết và định hướng thay đổi. | Nêu ưu tiên, cấp nguồn lực, xử lý xung đột và làm gương. | Bỏ qua kiểm soát hoặc tự xác nhận test thay người dùng. |

### 3.2. Khi nào nên kết hợp hai vai trò?

Có thể kết hợp key user và change champion khi:

- Nhóm người dùng nhỏ và quy trình tương đối tập trung.
- Người được chọn có uy tín nghiệp vụ lẫn kỹ năng giao tiếp.
- Có đủ thời gian cho cả kiểm thử và hoạt động truyền thông.
- Quản lý trực tiếp xác nhận mức phân bổ nguồn lực.

Nên tách vai trò khi:

- Nhà máy hoặc đơn vị có nhiều ca, địa điểm và nhóm nghề nghiệp.
- Quy trình phức tạp, cần nhiều thời gian kiểm thử chuyên sâu.
- Mạng lưới cần đại diện tiếng nói từ nhiều nhóm nhân viên.
- Một người có thể bị xung đột giữa trách nhiệm kiểm soát nghiệp vụ và vai trò vận động thay đổi.

### 3.3. Vai trò trong quyết định

Key user có thể đề xuất và kiểm chứng phương án. Change champion có thể phản ánh mức độ chấp nhận và tác động con người. Process owner phê duyệt quy trình nghiệp vụ; data owner phê duyệt định nghĩa và chất lượng dữ liệu; security owner phê duyệt kiểm soát truy cập; sponsor hoặc governance quyết định các vấn đề vượt thẩm quyền.

Mạng lưới là kênh tham gia và hỗ trợ, không phải một tầng phê duyệt mới làm chậm quyết định.

## 4. Xác định độ phủ của mạng lưới

### 4.1. Lập bản đồ nhóm người dùng

Trước khi đề cử thành viên, lập danh mục:

- Quy trình: mua hàng, bán hàng, tài chính, kho, sản xuất, bảo trì, nhân sự và báo cáo.
- Phòng ban và đơn vị kinh doanh.
- Pháp nhân, chi nhánh, nhà máy, kho và văn phòng.
- Ca làm việc, nhóm làm việc từ xa và nhóm ít dùng máy tính.
- Vai trò giao dịch, phê duyệt, kiểm soát và quản trị dữ liệu.
- Mức độ thay đổi và ảnh hưởng tới công việc.

Một nhân viên có thể tham gia nhiều quy trình, nhưng cần ghi các nhóm người dùng mà họ đại diện và phạm vi họ thực sự hiểu.

### 4.2. Ma trận độ phủ

| Chiều phân tích | Câu hỏi cần trả lời | Dấu hiệu thiếu độ phủ |
|---|---|---|
| Quy trình | Mỗi quy trình trọng yếu có người hiểu nghiệp vụ chưa? | Không có đại diện AP, kho, sản xuất hoặc bán hàng. |
| Địa điểm | Mỗi nhà máy/kho/chi nhánh có đầu mối không? | Chỉ có đại diện văn phòng trung tâm. |
| Ca làm | Nhân viên ca đêm/cuối tuần có được hỗ trợ không? | Champion chỉ làm giờ hành chính. |
| Vai trò | Người tạo, người duyệt và người kiểm soát đều có tiếng nói chưa? | Chỉ chọn người thao tác, bỏ qua approver/control. |
| Mức độ ảnh hưởng | Nhóm thay đổi nhiều có đại diện đủ năng lực không? | Quy trình mới khác xa cách làm cũ nhưng không có key user. |
| Năng lực số | Người dùng ít kinh nghiệm hệ thống có được đại diện không? | Mạng lưới chỉ gồm người dùng thành thạo CNTT. |
| Ngôn ngữ/giao tiếp | Có hỗ trợ nhóm cần hướng dẫn khác biệt không? | Thông điệp chỉ phù hợp nhóm văn phòng. |

### 4.3. Ước lượng quy mô

Không có một tỷ lệ cố định phù hợp mọi dự án. Có thể ước lượng theo:

- Số nhóm người dùng độc lập.
- Số địa điểm và ca làm việc.
- Số quy trình trọng yếu và mức độ phức tạp.
- Khối lượng giao dịch và số người cần hỗ trợ.
- Mức độ thay đổi so với quy trình hiện tại.
- Khả năng tiếp cận key user từ các nhóm khác.

Một điểm khởi đầu là mỗi nhóm nghiệp vụ/địa điểm trọng yếu có ít nhất một đầu mối chính và một người dự phòng. Với quy trình có rủi ro cao hoặc nhiều ca, cần nhiều hơn một người để bảo đảm bao phủ. Sau đó xác nhận quy mô qua workload và kế hoạch UAT/đào tạo.

### 4.4. Ví dụ ma trận độ phủ

| Nhóm | Key user chính | Champion | Người dự phòng | Giai đoạn cần tham gia |
|---|---|---|---|---|
| Mua hàng/AP | Đại diện mua hàng và kế toán phải trả | Đại diện phòng ban sử dụng yêu cầu mua | Key user AP thứ hai | Design, UAT, training, hypercare |
| Kho/Inventory | Thủ kho hoặc điều phối kho | Đại diện ca vận hành | Trưởng ca khác | Data validation, UAT, cutover |
| Sản xuất | Kế hoạch sản xuất/điều độ | Quản đốc hoặc đại diện chuyền | Key user ca khác | BOM/routing, MES integration, UAT |
| Bán hàng/O2C | Nhân viên đơn hàng và giao hàng | Đại diện kinh doanh | Nhân viên dự phòng | Order-to-cash, UAT, go-live |
| Tài chính/R2R | Kế toán tổng hợp/CO | Đại diện tài chính | Kế toán dự phòng | Closing, report validation, sign-off |

Tên và số người trong bảng chỉ minh họa cách tổ chức; dự án phải thay bằng đơn vị, vai trò và người được đề cử thực tế.

## 5. Tiêu chí lựa chọn và quy trình đề cử

### 5.1. Năng lực của key user

Một key user phù hợp thường có:

- Hiểu sâu công việc và các ngoại lệ thực tế.
- Nắm dữ liệu, chứng từ, kiểm soát và quan hệ với bộ phận khác.
- Có khả năng diễn giải quy trình, đặt câu hỏi và kiểm chứng kết quả.
- Tư duy hệ thống, cẩn thận và có khả năng phân tích nguyên nhân.
- Có uy tín chuyên môn và được đồng nghiệp tin tưởng.
- Sẵn sàng học hệ thống mới và hỗ trợ người khác.
- Có khả năng ghi nhận vấn đề và cung cấp ví dụ/bằng chứng.

Không nhất thiết phải chọn người có chức danh cao nhất hoặc người giỏi công nghệ nhất. Người trực tiếp làm việc và hiểu ngoại lệ có thể đại diện nghiệp vụ tốt hơn.

### 5.2. Năng lực của change champion

Một change champion phù hợp thường có:

- Được đồng nghiệp tin cậy và có khả năng kết nối.
- Biết lắng nghe, đặt câu hỏi và tóm tắt mối quan tâm.
- Truyền đạt rõ ràng, không phóng đại lợi ích.
- Tôn trọng ý kiến khác biệt và không gắn nhãn người phản đối.
- Có khả năng khuyến khích thử nghiệm và học hỏi.
- Biết chuyển câu hỏi khó hoặc rủi ro tới đúng người.
- Có ảnh hưởng tích cực trong nhóm, kể cả khi không giữ chức vụ quản lý.

Không chọn champion chỉ vì họ luôn đồng ý với dự án. Người có uy tín và dám nêu rủi ro có thể giúp dự án nhận ra vấn đề sớm.

### 5.3. Tiêu chí loại trừ hoặc cần xem xét

Không nên giao vai trò nếu người được đề cử:

- Không có thời gian được quản lý trực tiếp cam kết.
- Không thể đại diện nhóm hoặc không hiểu phạm vi được giao.
- Đang có xung đột lợi ích chưa được quản lý.
- Không tuân thủ quy trình bảo mật và kiểm soát dữ liệu.
- Chỉ được chọn theo tính sẵn có mà không có kế hoạch đào tạo.

Nếu một chuyên gia duy nhất nắm quy trình nhưng quá bận, có thể chọn họ làm subject matter expert theo từng chủ đề và phát triển một key user khác làm đầu mối thường xuyên. Không dồn toàn bộ kiến thức vào một cá nhân.

### 5.4. Quy trình đề cử

1. Change lead công bố phạm vi, nhiệm vụ, thời lượng và tiêu chí.
2. Trưởng bộ phận đề cử ứng viên và người dự phòng.
3. Ứng viên xác nhận mong muốn, năng lực và thời gian tham gia.
4. Process owner kiểm tra độ phủ và mức đại diện.
5. Change lead rà soát sự cân bằng giữa địa điểm, ca, vai trò và nhóm người dùng.
6. Quản lý trực tiếp xác nhận phân bổ thời gian.
7. Sponsor hoặc steering group phê duyệt danh sách cho phạm vi trọng yếu.
8. Công bố danh sách, vai trò, phạm vi hỗ trợ và kênh liên hệ.

### 5.5. Công bằng và đại diện

Không để mạng lưới chỉ gồm một nhóm thâm niên, chức danh, văn phòng hoặc người có quan hệ gần với dự án. Cần chủ động xem xét nhóm làm ca, nhân viên tuyến đầu, nhóm ít sử dụng máy tính và đơn vị ở xa. Việc lựa chọn phải dựa trên năng lực và phạm vi đại diện, không dựa trên thông tin cá nhân không liên quan.

## 6. Xác định nhiệm vụ và đầu ra theo giai đoạn

### 6.1. Giai đoạn khám phá và thiết kế

Key user:

- Mô tả quy trình hiện tại và các ngoại lệ thường gặp.
- Cung cấp ví dụ chứng từ và dữ liệu đã được phép sử dụng.
- Tham gia workshop fit-gap và đánh giá quy trình mục tiêu.
- Kiểm tra thuật ngữ, vai trò và điểm bàn giao.
- Nêu rủi ro vận hành và yêu cầu báo cáo.

Change champion:

- Giải thích thay đổi dự kiến cho nhóm.
- Thu thập câu hỏi, lo ngại và tác động tới công việc.
- Xác định nhóm cần truyền thông hoặc hỗ trợ riêng.
- Phản hồi mức độ hiểu biết và thái độ của người dùng.

Đầu ra: current-state input, process feedback, impact log, stakeholder questions và design decision cần làm rõ.

### 6.2. Giai đoạn xây dựng và kiểm thử

Key user:

- Review cấu hình và dữ liệu mẫu trong phạm vi được cấp.
- Xây dựng hoặc review test case nghiệp vụ.
- Thực hiện SIT support/UAT theo kế hoạch.
- Ghi defect có bước tái hiện, expected/actual result và evidence.
- Xác nhận hướng dẫn công việc và báo cáo nghiệp vụ.

Change champion:

- Chia sẻ bản demo và nội dung thay đổi đã được phê duyệt.
- Tổ chức phiên hỏi đáp, lắng nghe phản hồi.
- Nhận diện nhóm cần đào tạo bổ sung.
- Theo dõi mức sẵn sàng và các hiểu nhầm phổ biến.

Đầu ra: UAT evidence, defect/issue log, validated process, training needs và communication feedback.

### 6.3. Giai đoạn đào tạo và cutover

Key user:

- Tham gia train-the-trainer và thực hành tình huống.
- Hỗ trợ xác minh dữ liệu/mẫu chứng từ trước cutover.
- Kiểm tra checklist nghiệp vụ và điều kiện sẵn sàng.
- Hướng dẫn người dùng trong ca đầu tiên theo lịch.

Change champion:

- Nhắc lại mốc thời gian, việc người dùng cần chuẩn bị và kênh hỗ trợ.
- Tổ chức truyền thông tại nhóm/địa điểm.
- Phản ánh lo ngại về lịch làm việc, thay đổi vai trò và năng lực.
- Khuyến khích người dùng tham gia đào tạo và hoàn thành readiness actions.

Đầu ra: training attendance, competency result, cutover readiness feedback, user communication và support roster.

### 6.4. Go-live và hypercare

Key user:

- Hỗ trợ người dùng theo quy trình và tài liệu đã phê duyệt.
- Phân loại câu hỏi, lỗi dữ liệu, lỗi thao tác và lỗi hệ thống.
- Thu thập thông tin tái hiện và chuyển ticket.
- Theo dõi các giao dịch quan trọng tới khi hoàn tất.

Change champion:

- Duy trì thông điệp và tinh thần hỗ trợ tại đơn vị.
- Lắng nghe tác động thực tế và cảnh báo quá tải.
- Phản hồi nhanh các câu hỏi lặp lại để cải thiện truyền thông.
- Khuyến khích báo cáo sự cố sớm, không che giấu sai lệch.

Đầu ra: daily feedback, issue trends, adoption pulse, support handover và improvement backlog.

### 6.5. Sau ổn định

- Xác nhận các câu hỏi lặp đã được chuyển thành tài liệu hoặc cải tiến.
- Đề xuất cập nhật đào tạo khi quy trình thay đổi.
- Theo dõi mức độ sử dụng đúng quy trình.
- Chuyển vai trò hỗ trợ thường xuyên sang service desk/process owner.
- Giữ một nhóm champion cho cải tiến liên tục nếu có nhu cầu.

## 7. Ranh giới quyền hạn và kiểm soát

### 7.1. Key user không mặc nhiên là quản trị hệ thống

Key user không được tự ý:

- Cấp quyền sản xuất hoặc tự nâng quyền của bản thân.
- Sửa master data nhạy cảm ngoài quy trình phê duyệt.
- Thay đổi cấu hình, workflow hoặc tolerance trên production.
- Bỏ qua bước kiểm soát để xử lý nhanh cho người dùng.
- Phê duyệt giao dịch của chính mình nếu vi phạm phân nhiệm.
- Chia sẻ dữ liệu thật hoặc ảnh chụp có thông tin nhạy cảm qua kênh không được phép.

Mọi quyền đặc biệt cần được cấp theo role matrix, thời hạn và audit trail. Key user hỗ trợ người dùng nhưng vẫn phải tuân thủ nguyên tắc segregation of duties.

### 7.2. Change champion không phải người phát ngôn thay lãnh đạo

Champion có thể truyền đạt thông tin đã xác nhận và nêu quan điểm từ nhóm. Họ không tự cam kết:

- Thời điểm go-live chưa được phê duyệt.
- Chức năng sẽ được phát triển nếu chưa có quyết định.
- Chính sách nhân sự, lương thưởng hoặc KPI ngoài phạm vi.
- Việc bỏ kiểm soát hoặc thay đổi trách nhiệm công việc.

Khi gặp câu hỏi vượt phạm vi, champion ghi nhận và chuyển tới sponsor, HR, process owner hoặc project lead. Không tự suy đoán để làm người dùng yên tâm.

### 7.3. Quy tắc xử lý dữ liệu

- Dùng dữ liệu giả lập hoặc dữ liệu đã được phép trong đào tạo.
- Che/mask thông tin cá nhân, tài khoản ngân hàng, giá và dữ liệu nhạy cảm khi chia sẻ.
- Lưu bằng chứng UAT trong kho được phân quyền.
- Không gửi file export cho nhóm chat cá nhân hoặc email ngoài chính sách.
- Báo cáo ngay khi phát hiện chia sẻ nhầm hoặc truy cập không phù hợp.

## 8. Cơ cấu quản trị và RACI

### 8.1. Cơ cấu mạng lưới

Một cấu trúc tham khảo:

~~~text
Executive sponsor / Steering committee
                |
         Change lead / OCM
                |
     +----------+-----------+
     |                      |
Key user lead          Champion lead
     |                      |
Process key users      Local champions
     |                      |
Business users / sites / shifts
~~~

Các đầu mối có thể kiêm nhiệm tùy quy mô. Điều quan trọng là có đường báo cáo rõ và người thay thế khi vắng mặt.

### 8.2. RACI tham khảo

R = thực hiện; A = chịu trách nhiệm cuối; C = tham vấn; I = được thông báo.

| Hoạt động | Sponsor | OCM lead | Process owner | Key user | Champion | IT/Support |
|---|---|---|---|---|---|---|
| Phê duyệt mô hình mạng lưới | A | R | C | I | I | I |
| Đề cử và xác nhận thành viên | I | A/R | R | C | C | I |
| Xác nhận quy trình mục tiêu | I | C | A | R/C | C | C |
| Review test/UAT | I | C | A | R | I | R/C |
| Truyền thông thay đổi | A | R | C | C | R | I |
| Thiết kế đào tạo | I | A | C | R/C | C | C |
| Hỗ trợ nghiệp vụ cấp đầu | I | C | A | R | C | R/C |
| Escalate rủi ro go-live | A | R | R | C | C | C |
| Đánh giá adoption | I | A/R | R | C | C | C |

RACI cần được điều chỉnh theo cơ cấu dự án. Mỗi hoạt động nên có một vai trò A rõ ràng; không gán A cho toàn bộ mạng lưới.

### 8.3. Tuyến escalation

Một vấn đề có thể đi theo tuyến:

1. Người dùng trao đổi với key user/champion tại đơn vị.
2. Key user phân loại nghiệp vụ; champion ghi nhận tác động và mức độ chấp nhận.
3. Vấn đề kỹ thuật được chuyển service desk/IT; vấn đề quy trình chuyển process owner.
4. Vấn đề liên phòng ban chuyển workstream lead.
5. Rủi ro về phạm vi, nguồn lực hoặc go-live chuyển project manager/steering committee.

Không để key user tự giữ ticket quá lâu. Phải có mức độ ưu tiên, thời gian phản hồi và cơ chế theo dõi đến khi đóng.

## 9. Phân bổ thời gian và cam kết của quản lý

### 9.1. Vì sao cần thời gian chính thức?

Nếu key user phải hoàn thành toàn bộ công việc thường ngày rồi mới tham gia dự án, UAT và đào tạo thường bị trì hoãn; người đó dễ kiệt sức và nhóm nghiệp vụ thiếu hỗ trợ. Vai trò cần được ghi vào kế hoạch nguồn lực, có tỷ lệ phân bổ theo giai đoạn và người thay thế công việc thường ngày.

### 9.2. Ước lượng workload

Các yếu tố cần tính:

- Số workshop và số giờ chuẩn bị.
- Số test case, số lượt chạy và số defect cần retest.
- Thời gian xây dựng tài liệu và bài tập.
- Số lớp đào tạo và quy mô nhóm học.
- Số địa điểm/ca và thời gian di chuyển.
- Thời gian hỗ trợ hypercare và họp điều phối.
- Thời gian cập nhật tài liệu và bàn giao.

Có thể dùng kế hoạch theo giai đoạn thay vì một tỷ lệ cố định cho toàn dự án. Ví dụ, workload key user tăng mạnh trong UAT/cutover; champion tăng cường hoạt động truyền thông trước đào tạo và go-live.

### 9.3. Cam kết của quản lý trực tiếp

Quản lý trực tiếp cần xác nhận:

- Phần trăm hoặc số giờ được phân bổ.
- Công việc thường ngày được điều chỉnh hoặc người thay thế.
- Quyền tham dự workshop, đào tạo và test theo lịch.
- Cách xử lý khi xung đột giữa deadline vận hành và dự án.
- Thời gian tham gia ngoài giờ hoặc theo ca nếu có.
- Cách ghi nhận đóng góp và đánh giá hiệu quả.

Không công bố thành viên là key user/champion trước khi quản lý và cá nhân xác nhận thời gian.

## 10. Đào tạo và phát triển năng lực mạng lưới

### 10.1. Năng lực chung

Mọi thành viên cần được trang bị:

- Mục tiêu và phạm vi dự án ERP.
- Lý do thay đổi và tác động tới vai trò.
- Quy trình mục tiêu và thuật ngữ chung.
- Cách ghi nhận câu hỏi, issue và feedback.
- Nguyên tắc bảo mật và sử dụng dữ liệu.
- Tuyến escalation và thời gian phản hồi.
- Cách giao tiếp với đồng nghiệp khi có bất đồng.

### 10.2. Đào tạo riêng cho key user

- Kiến thức quy trình sâu hơn nhóm người dùng thông thường.
- Thực hành trên môi trường training/UAT.
- Cách đọc trạng thái chứng từ và luồng liên phân hệ.
- Cách viết test case, expected result và evidence.
- Cách phân biệt lỗi thao tác, dữ liệu, cấu hình và tích hợp.
- Cách hỗ trợ người dùng mà không vượt quyền.
- Kỹ năng train-the-trainer và hướng dẫn tại chỗ.

### 10.3. Đào tạo riêng cho change champion

- Kỹ năng lắng nghe và đối thoại.
- Cách truyền thông theo đối tượng.
- Cách giải thích thay đổi và lợi ích đã được xác nhận.
- Nhận diện phản kháng, lo ngại và mệt mỏi vì thay đổi.
- Kỹ thuật tổ chức phiên hỏi đáp và thu thập feedback.
- Cách xử lý câu hỏi khó và chuyển vấn đề vượt thẩm quyền.
- Kỹ năng xây dựng câu chuyện thay đổi từ tình huống thực tế.

### 10.4. Train-the-trainer

Chương trình train-the-trainer nên có:

1. Học nội dung và quy trình chuẩn.
2. Thực hành tình huống thường gặp và ngoại lệ.
3. Dạy thử cho nhóm nhỏ.
4. Nhận phản hồi về độ rõ ràng và tính chính xác.
5. Kiểm tra năng lực và xác nhận phạm vi được phép hướng dẫn.
6. Cấp tài liệu phiên bản chuẩn và lịch cập nhật.

Không để key user tự sửa tài liệu hoặc thêm bước nghiệp vụ chưa được process owner phê duyệt.

## 11. Truyền thông và tương tác hai chiều

### 11.1. Thông điệp theo đối tượng

Mỗi nhóm cần biết:

- Điều gì đang thay đổi trong công việc của họ?
- Vì sao thay đổi?
- Khi nào thay đổi có hiệu lực?
- Họ cần chuẩn bị hoặc hoàn thành việc gì?
- Học ở đâu và ai hỗ trợ?
- Nếu gặp vấn đề thì liên hệ qua kênh nào?

Thông điệp của lãnh đạo thường tập trung vào mục tiêu và cam kết; thông điệp của key user tập trung vào thao tác và quy trình; champion tập trung vào tác động tới nhóm, câu hỏi và cách tham gia.

### 11.2. Kênh phản hồi

Có thể dùng:

- Phiên hỏi đáp trực tiếp tại đơn vị.
- Kênh trao đổi nội bộ được phê duyệt.
- Form ghi nhận câu hỏi/lo ngại.
- Office hour theo quy trình.
- Họp key user/champion định kỳ.
- Bảng theo dõi FAQ, issue và quyết định.
- Khảo sát pulse ngắn sau đào tạo hoặc demo.

Mỗi phản hồi cần có trạng thái: mới nhận, đã phân loại, đang xử lý, đã trả lời hoặc cần quyết định. Người gửi phải biết nơi xem câu trả lời; tránh để câu hỏi biến mất trong tin nhắn riêng.

### 11.3. Quy tắc truyền thông

- Dùng nội dung đã được xác nhận và ghi phiên bản.
- Phân biệt điều đã quyết định, điều đang xem xét và điều chưa biết.
- Không hứa hẹn chức năng hoặc thời điểm chưa phê duyệt.
- Không chỉ truyền thông thành công; cần nêu rõ điều người dùng phải thay đổi.
- Phản hồi câu hỏi khó bằng đầu mối chịu trách nhiệm và thời hạn dự kiến.
- Tổng hợp câu hỏi lặp thành FAQ hoặc cập nhật tài liệu.

## 12. Quản lý phản kháng và mức độ sẵn sàng

### 12.1. Nhận diện nguyên nhân

Phản kháng có thể xuất phát từ:

- Không hiểu lý do thay đổi.
- Lo ngại mất quyền chủ động hoặc thay đổi trách nhiệm.
- Quy trình mới tăng bước hoặc chưa phù hợp thực tế.
- Sợ sai khi dùng hệ thống mới.
- Thiếu thời gian học và thực hành.
- Trải nghiệm hệ thống thử chưa tốt.
- Mất dữ liệu, quyền truy cập hoặc báo cáo quen thuộc.
- Không tin rằng phản hồi của họ được xử lý.

Không coi mọi phản hồi tiêu cực là thái độ chống đối. Có thể người dùng đang chỉ ra một rủi ro thiết kế thực sự.

### 12.2. Cách champion hỗ trợ

1. Lắng nghe và hỏi ví dụ cụ thể.
2. Phân biệt cảm nhận, câu hỏi và lỗi đã được chứng minh.
3. Ghi nhận tác động tới công việc và nhóm bị ảnh hưởng.
4. Không tranh luận hoặc đổ lỗi.
5. Chuyển vấn đề tới owner và thống nhất thời gian phản hồi.
6. Cập nhật người phản ánh khi có kết quả.
7. Theo dõi xem vấn đề đã được giải quyết trong thực tế chưa.

### 12.3. Đánh giá readiness

Có thể đo theo các chiều:

- Awareness: người dùng biết thay đổi là gì và khi nào xảy ra.
- Understanding: người dùng hiểu lý do và tác động.
- Ability: người dùng có thể thực hiện quy trình trên hệ thống.
- Willingness: người dùng sẵn sàng tham gia và áp dụng.
- Support: người dùng biết nơi nhận hỗ trợ và tin rằng vấn đề được xử lý.

Kết hợp khảo sát, tỷ lệ tham gia đào tạo, kết quả thực hành, phỏng vấn quản lý, số câu hỏi và dữ liệu sử dụng. Không dùng một khảo sát thái độ làm bằng chứng duy nhất cho readiness.

## 13. Vận hành mạng lưới và nhịp điều phối

### 13.1. Lịch họp tham khảo

| Nhịp | Thành phần | Nội dung | Đầu ra |
|---|---|---|---|
| Hàng tuần | Key user theo workstream | Quy trình, UAT, defect, dữ liệu và dependency. | Issue/action log và quyết định cần escalte. |
| Hai tuần/lần | Champion theo đơn vị | Câu hỏi, tác động, truyền thông và readiness. | Feedback summary và communication action. |
| Hàng tháng hoặc theo mốc | Sponsor, process owner, OCM lead | Mức độ sẵn sàng, nguồn lực, rủi ro và xung đột. | Decision log và action có owner. |
| Hàng ngày trong hypercare | Key user, support lead, IT, process owner | Ticket, giao dịch bị ảnh hưởng và lỗi lặp. | Daily issue summary và escalation. |

Tần suất thực tế phụ thuộc tiến độ và mức độ thay đổi. Cuộc họp phải có mục tiêu, người điều phối, quyết định và action; tránh biến mạng lưới thành nhóm họp chỉ để nhận thông báo một chiều.

### 13.2. Công cụ theo dõi

Một workspace mạng lưới có thể chứa:

- Danh sách thành viên, vai trò, đơn vị, ca và người dự phòng.
- Skill/coverage matrix.
- Commitment và lịch tham gia.
- Training plan, attendance và competency result.
- FAQ, communication pack và phiên bản tài liệu.
- Feedback, issue, escalation và decision log.
- Readiness assessment và adoption metrics.
- Handover và danh sách thành viên đã rời mạng lưới.

Chỉ cấp quyền truy cập cần thiết. Danh sách liên hệ và phản hồi cá nhân phải được quản lý theo chính sách dữ liệu của tổ chức.

## 14. Đo hiệu quả mạng lưới

### 14.1. Chỉ số hoạt động

| Chỉ số | Cách đo gợi ý | Ý nghĩa |
|---|---|---|
| Coverage | Nhóm người dùng trọng yếu có đại diện / tổng nhóm trọng yếu. | Độ phủ mạng lưới. |
| Role readiness | Thành viên hoàn thành đào tạo và đánh giá / tổng thành viên. | Năng lực thực hiện vai trò. |
| Participation | Hoạt động đã tham gia / hoạt động được yêu cầu. | Mức độ tham gia thực tế. |
| Feedback closure | Phản hồi được trả lời/đóng trong SLA / tổng phản hồi. | Hiệu quả lắng nghe và phản hồi. |
| UAT contribution | Test/evidence/defect được key user hỗ trợ hợp lệ. | Đóng góp kiểm chứng nghiệp vụ. |
| Training cascade | Nhóm/người dùng đã được đào tạo bởi mạng lưới / nhóm/người dùng mục tiêu. | Độ lan tỏa đào tạo. |
| Readiness score | Kết hợp awareness, understanding, ability, willingness và support. | Mức sẵn sàng thay đổi. |
| Adoption indicators | Tỷ lệ dùng đúng quy trình, lỗi thao tác lặp, giao dịch ngoài hệ thống. | Mức áp dụng sau go-live. |

### 14.2. Đọc chỉ số đúng cách

- Coverage cao không có nghĩa thành viên có năng lực.
- Attendance cao không có nghĩa người học thực hiện được quy trình.
- Nhiều feedback không nhất thiết là xấu; có thể phản ánh niềm tin và khả năng lên tiếng.
- Ít ticket có thể do hệ thống ổn định hoặc người dùng ngại báo lỗi.
- Adoption cần xem chất lượng giao dịch và kết quả quy trình, không chỉ số lần đăng nhập.

Đặt baseline trước thay đổi và so sánh theo nhóm, địa điểm, ca và quy trình. Không dùng số liệu để xếp hạng cá nhân hoặc gây áp lực che giấu vấn đề.

## 15. Duy trì mạng lưới qua vòng đời ERP

### 15.1. Trước go-live

- Xác nhận danh sách, người dự phòng và thời gian.
- Hoàn thành đào tạo vai trò và nội dung quy trình.
- Tham gia UAT và xác nhận hướng dẫn.
- Đưa ra đánh giá readiness theo đơn vị.
- Chuẩn bị lịch hỗ trợ theo ca và kênh escalation.

### 15.2. Trong cutover và hypercare

- Công bố roster và giờ hỗ trợ.
- Họp ngắn theo ngày để xử lý issue.
- Phân biệt incident, service request, data issue và training gap.
- Theo dõi giao dịch trọng yếu và backlog.
- Escalate vấn đề ảnh hưởng an toàn, tài chính, khách hàng hoặc kiểm soát.
- Cập nhật FAQ khi có lỗi lặp hoặc quy trình cần làm rõ.

### 15.3. Sau ổn định

- Đánh giá mức sử dụng và tuân thủ quy trình.
- Chuyển ticket thường xuyên sang service desk/process support.
- Cập nhật tài liệu và đào tạo khi có release mới.
- Giữ key user cho quy trình phức tạp và thay đổi liên tục.
- Duy trì champion khi cần truyền thông cải tiến hoặc triển khai thêm đơn vị.
- Thu hồi quyền dự án và cập nhật danh sách khi thành viên rời vai trò.

### 15.4. Bàn giao

Hồ sơ bàn giao nên có:

- Danh sách thành viên còn hiệu lực và người thay thế.
- Quy trình, tài liệu và FAQ đã phê duyệt.
- Vấn đề mở, workaround và ngày kết thúc.
- Lịch đào tạo bổ sung.
- KPI adoption và mức độ hỗ trợ.
- Đầu mối service desk, process owner và system owner.
- Quyền truy cập cần giữ hoặc thu hồi.

## 16. Rủi ro thường gặp và biện pháp kiểm soát

| Rủi ro | Hậu quả | Biện pháp |
|---|---|---|
| Chọn người theo chức danh | Thiếu hiểu biết thực tế và tiếng nói tuyến đầu. | Dùng tiêu chí năng lực và ma trận độ phủ. |
| Không có thời gian phân bổ | Thành viên bỏ lỡ UAT/đào tạo và quá tải. | Quản lý trực tiếp cam kết workload và backfill. |
| Một người đại diện quá nhiều nhóm | Feedback thiên lệch, hỗ trợ không kịp. | Có người dự phòng và nhiều đầu mối theo ca. |
| Champion chỉ truyền thông một chiều | Người dùng không tin kênh phản hồi. | Có feedback log, owner và SLA phản hồi. |
| Key user tự sửa cấu hình/dữ liệu | Vi phạm phân quyền và audit trail. | Phân định quyền, change control và SoD. |
| Nội dung chưa được phê duyệt | Thông tin sai hoặc lời hứa không thực hiện. | Dùng communication pack có version/owner. |
| Không ghi nhận câu hỏi | Vấn đề lặp lại và mất niềm tin. | Quản lý FAQ/issue và cập nhật người gửi. |
| Không có người thay thế | Mất đầu mối khi nghỉ hoặc chuyển việc. | Succession/backup plan. |
| Đo adoption bằng login | Không biết người dùng làm đúng hay không. | Đo quy trình, chất lượng và kết quả giao dịch. |
| Duy trì mạng lưới quá lâu không rõ mục tiêu | Tăng chi phí và họp không cần thiết. | Đặt điều kiện kết thúc, chuyển giao và tái xác nhận. |

## 17. Kế hoạch triển khai mạng lưới tham khảo

| Giai đoạn | Hoạt động | Đầu ra |
|---|---|---|
| Khởi động | Phân tích stakeholder, quy trình, địa điểm, ca và mức độ ảnh hưởng. | Stakeholder map và coverage matrix. |
| Thiết kế | Xác định số lượng, vai trò, tiêu chí, workload và governance. | Network design, role charter và RACI. |
| Đề cử | Thu thập đề cử, phỏng vấn ngắn, xác nhận thời gian và người dự phòng. | Roster được phê duyệt. |
| Onboarding | Giới thiệu dự án, nhiệm vụ, kênh và kỳ vọng. | Member onboarding record. |
| Enablement | Đào tạo quy trình, hệ thống, UAT, facilitation và communication. | Training/competency record. |
| Mobilize | Tham gia design, UAT, truyền thông và readiness. | Feedback, test evidence và readiness action. |
| Go-live | Hỗ trợ theo ca, điều phối issue và phản hồi. | Hypercare roster và daily report. |
| Stabilize | Đánh giá hiệu quả, chuyển giao và điều chỉnh quy mô. | Handover và continuous improvement plan. |

Kế hoạch cần gắn với milestone dự án. Không tuyển thành viên quá muộn sau khi thiết kế đã hoàn tất, vì khi đó mạng lưới khó tác động tới quy trình và dễ chỉ còn vai trò truyền thông.

## 18. Bài tập thực hành

Một doanh nghiệp triển khai ERP cho văn phòng trung tâm, hai nhà máy và ba kho. Phạm vi gồm mua hàng, AP, kho, sản xuất, bán hàng và tài chính. Các đơn vị có ca ngày và ca đêm. Một số nhóm hiện dùng bảng tính để theo dõi giao dịch và có mức độ quen thuộc với hệ thống khác nhau.

Ban dự án muốn xây mạng lưới key user/change champion để tham gia thiết kế, UAT, đào tạo và hypercare.

**Yêu cầu:**

1. Xác định nhóm người dùng và chiều độ phủ cần có.
2. Đề xuất cơ cấu key user, champion và người dự phòng.
3. Nêu tiêu chí chọn người cho từng vai trò.
4. Phân định nhiệm vụ trong giai đoạn thiết kế, UAT, đào tạo và go-live.
5. Xác định thời gian cần quản lý trực tiếp cam kết.
6. Thiết kế kênh phản hồi và tuyến escalation.
7. Chọn chỉ số để đánh giá độ phủ, năng lực và adoption.
8. Đề xuất cách bàn giao mạng lưới sau hypercare.

### 18.1. Hướng tự đối chiếu

- Ma trận cần bao phủ cả sáu quy trình, văn phòng, hai nhà máy, ba kho và cả ca ngày/ca đêm.
- Nhóm sản xuất và kho cần key user tại địa điểm/ca vì thao tác và trạng thái vật tư ảnh hưởng trực tiếp vận hành.
- AP/tài chính cần người hiểu kiểm soát, chứng từ và đối chiếu; không chỉ chọn người dùng phần mềm thành thạo.
- Champion nên có uy tín trong nhóm, khả năng lắng nghe và truyền đạt, kể cả nhóm ít sử dụng hệ thống.
- Mỗi nhóm trọng yếu có đầu mối chính và người dự phòng; quy mô cuối cùng dựa trên workload và số người dùng.
- Quản lý trực tiếp xác nhận thời gian cho workshop, UAT, đào tạo và hypercare; có backfill công việc thường ngày.
- Feedback đi qua kênh có owner/SLA; lỗi kỹ thuật, nghiệp vụ và vấn đề con người được chuyển đúng tuyến.
- Đo coverage, competency, feedback closure, training cascade và adoption theo chất lượng giao dịch.
- Sau hypercare, chuyển hỗ trợ thường xuyên sang service desk/process owner, giữ roster cho cải tiến và thu hồi quyền dự án không còn cần.

## 19. Checklist xây dựng mạng lưới key user/change champion

### Phạm vi và độ phủ

- [ ] Đã lập stakeholder map theo quy trình, phòng ban, pháp nhân, địa điểm và ca.
- [ ] Đã xác định nhóm người dùng trọng yếu và mức độ ảnh hưởng.
- [ ] Có key user/champion đại diện nhóm tuyến đầu và nhóm ít tiếp cận dự án.
- [ ] Có người dự phòng cho vai trò quan trọng.
- [ ] Quy mô dựa trên workload và độ phức tạp, không chỉ tỷ lệ cố định.

### Lựa chọn và cam kết

- [ ] Tiêu chí key user và champion được công bố.
- [ ] Có đề cử, xác nhận của cá nhân và process owner.
- [ ] Quản lý trực tiếp xác nhận thời gian và backfill.
- [ ] Có charter mô tả nhiệm vụ, quyền hạn và giới hạn.
- [ ] Danh sách và thông tin liên hệ được công bố trong kênh phù hợp.

### Năng lực và vận hành

- [ ] Thành viên được onboarding về dự án, quy trình và kênh hỗ trợ.
- [ ] Key user được đào tạo nghiệp vụ, UAT và train-the-trainer.
- [ ] Champion được đào tạo giao tiếp, lắng nghe và xử lý phản hồi.
- [ ] Có FAQ, feedback log, issue log và decision log.
- [ ] Có SLA, tuyến escalation và cơ chế cập nhật người gửi.
- [ ] Có quy tắc bảo mật, SoD và quyền truy cập.

### Đo lường và bàn giao

- [ ] Có KPI coverage, participation, competency và adoption.
- [ ] Readiness được đánh giá bằng nhiều nguồn bằng chứng.
- [ ] Workload và rủi ro quá tải được theo dõi.
- [ ] Hypercare có roster theo ca và địa điểm.
- [ ] Có kế hoạch chuyển giao sang support/process owner.
- [ ] Thành viên rời vai trò được thay thế và quyền dự án được thu hồi.

**Đầu ra cần đạt:** mạng lưới key user/change champion có độ phủ theo quy trình, đơn vị, địa điểm và ca; danh sách thành viên cùng người dự phòng; role charter, RACI và cam kết thời gian; chương trình đào tạo; kênh phản hồi/escalation; KPI readiness/adoption; và kế hoạch bàn giao sau hypercare. Mạng lưới chỉ có giá trị khi thành viên có đủ năng lực, thời gian và quyền hạn phù hợp để hỗ trợ đồng nghiệp cũng như phản ánh thực tế về dự án ERP.
