# Mô hình train-the-trainer và hỗ trợ key user

## 1. Mục tiêu của bài học

Trong dự án **ERP_IMPLEMENTATION**, hệ thống mới chỉ tạo ra giá trị khi nhân viên biết thực hiện công việc trên quy trình và dữ liệu mới. Việc triển khai ERP thường thay đổi cách tạo đơn mua, duyệt chi, ghi nhận nhận hàng, xuất kho, lập hóa đơn, chốt sổ, quản lý sản xuất và khai thác báo cáo. Đào tạo vì vậy phải gắn với vai trò, quy trình và tình huống công việc thực tế, không chỉ hướng dẫn người dùng bấm nút trên giao diện.

**Train-the-trainer (TtT)** là mô hình đào tạo trong đó nhóm dự án và chuyên gia nghiệp vụ chuẩn bị nội dung, đào tạo một nhóm giảng viên nội bộ; nhóm giảng viên này tiếp tục đào tạo người dùng tại đơn vị. **Key user** là người dùng nòng cốt đại diện cho một quy trình, phòng ban hoặc địa điểm, có hiểu biết nghiệp vụ và được chuẩn bị để hỗ trợ đồng nghiệp, phản hồi vấn đề và kết nối với nhóm dự án/hỗ trợ sau triển khai.

Bài học thuộc chương **Đào tạo và tài liệu** của dịch vụ **ERP_IMPLEMENTATION**. Trong toàn bộ vòng đời lập kế hoạch và triển khai ERP — từ lựa chọn giải pháp, khảo sát chênh lệch, tổ chức tích hợp và phân quyền, di chuyển/đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi đến nghiệm thu và hỗ trợ vận hành — đào tạo và hỗ trợ key user là hoạt động giúp con người tiếp nhận quy trình, hệ thống và trách nhiệm vận hành mới. Bài tập trung vào:

- Thiết kế mô hình TtT phù hợp với quy mô, địa điểm, ca làm và nhóm vai trò ERP.
- Xác định tiêu chí chọn trainer và key user, quyền hạn và trách nhiệm.
- Xây dựng lộ trình học theo vai trò và quy trình end-to-end.
- Chuẩn bị tài liệu, môi trường thực hành, dữ liệu mẫu và bài đánh giá.
- Đào tạo trainer, key user, người dùng cuối và đội hỗ trợ.
- Tổ chức hỗ trợ tại chỗ, hypercare, escalation và quản lý tri thức.
- Đo mức sẵn sàng, năng lực sử dụng và hiệu quả sau go-live.

Sau bài học, người học có thể:

1. Phân biệt vai trò trainer, key user, super user, process owner, service desk và đội hỗ trợ ERP.
2. Thiết kế ma trận đào tạo theo vai trò, quy trình, địa điểm và mức độ rủi ro.
3. Lập kế hoạch TtT từ lựa chọn người dạy đến teach-back và chứng nhận.
4. Tạo bộ tài liệu và bài thực hành bám sát quy trình ERP đã được phê duyệt.
5. Tổ chức hỗ trợ key user trước, trong và sau cutover.
6. Đo lường kết quả đào tạo và chuyển giao vận hành bằng bằng chứng.

**Nguyên tắc:** Đào tạo chỉ được xem là hoàn tất khi người học có thể thực hiện đúng nhiệm vụ trong môi trường và quyền hạn được cấp, xử lý được ngoại lệ cơ bản, biết khi nào cần escalation và có bằng chứng đánh giá. Việc tham dự đủ thời lượng hoặc đăng nhập được hệ thống chưa chứng minh người dùng đã sẵn sàng.

## 2. Vì sao cần train-the-trainer trong triển khai ERP?

Một dự án ERP có thể có hàng trăm hoặc hàng nghìn người dùng ở nhiều pháp nhân, chi nhánh, kho, nhà máy và múi giờ. Nhóm dự án thường không đủ khả năng trực tiếp đào tạo tất cả nhân viên và hỗ trợ họ sau khi hệ thống mở.

Mô hình TtT tạo ra mạng lưới năng lực tại doanh nghiệp:

- Chuyên gia quy trình và đối tác ERP xây dựng nội dung chuẩn, demo và tiêu chí đúng.
- Trainer nội bộ hiểu phương pháp giảng dạy và bối cảnh tổ chức.
- Key user hiểu sâu quy trình tại đơn vị, biết các tình huống thực tế và hỗ trợ đồng nghiệp.
- Người dùng cuối học theo nhiệm vụ hằng ngày và thực hành bằng dữ liệu phù hợp.
- Service desk/functional support tiếp nhận vấn đề vượt phạm vi hỗ trợ tại đơn vị.

Lợi ích chính:

1. **Mở rộng quy mô:** đào tạo được nhiều lớp, địa điểm và ca làm mà không phụ thuộc hoàn toàn vào chuyên gia dự án.
2. **Tính liên tục:** kiến thức và tài liệu còn lại trong doanh nghiệp sau khi đối tác rút khỏi dự án.
3. **Phù hợp nghiệp vụ:** ví dụ và bài tập phản ánh cách làm tại từng nhà máy, kho hoặc pháp nhân.
4. **Phản hồi hai chiều:** key user thu thập vướng mắc trước go-live để nhóm dự án điều chỉnh tài liệu, quy trình hoặc cấu hình.
5. **Hỗ trợ sau triển khai:** có đầu mối nghiệp vụ tại đơn vị, giảm thời gian tìm đúng người xử lý.

TtT cũng có rủi ro nếu trainer truyền đạt sai, nội dung bị biến thể hoặc key user bị quá tải. Vì vậy cần chuẩn hóa giáo trình, teach-back, quản lý phiên bản và kênh hỗ trợ chính thức.

## 3. Phân biệt các vai trò

Tên gọi có thể khác nhau giữa doanh nghiệp. Cần định nghĩa theo trách nhiệm và thẩm quyền, tránh dùng các vai trò như thể chúng đồng nghĩa.

| Vai trò | Trách nhiệm chính | Giới hạn |
| --- | --- | --- |
| **Process owner** | Sở hữu quy trình, phê duyệt cách làm và tiêu chí nghiệp vụ | Không mặc nhiên xử lý ticket kỹ thuật |
| **Functional lead/SME** | Thiết kế quy trình, xác nhận cấu hình và nội dung chuyên môn | Không thay thế người quản lý tại đơn vị |
| **Trainer** | Dạy theo giáo trình, tổ chức thực hành và đánh giá | Không tự ý thay đổi quy trình/cấu hình |
| **Key user** | Đại diện nghiệp vụ, hỗ trợ người dùng, kiểm thử và phản hồi vấn đề | Không tự cấp quyền hoặc sửa dữ liệu ngoài thẩm quyền |
| **Super user** | Người dùng có năng lực sâu, có thể hỗ trợ nhiều nhóm hoặc địa điểm | Cần phạm vi và thời gian hỗ trợ rõ ràng |
| **End user** | Thực hiện nhiệm vụ hằng ngày trên ERP | Chỉ dùng quyền và quy trình đã được cấp |
| **Service desk** | Ghi nhận, phân loại, định tuyến và theo dõi ticket | Không tự giải quyết thay functional/security team |
| **Application support** | Điều tra lỗi ứng dụng, cấu hình, interface và vận hành | Thay đổi production phải theo change control |
| **Security/IAM** | Quản lý định danh, role và access approval | Key user không được tự cấp quyền |
| **Change manager** | Điều phối truyền thông, tác động và adoption | Không thay process owner phê duyệt quy trình |

### 3.1. Trainer và key user có thể là cùng một người không?

Có thể, đặc biệt ở doanh nghiệp nhỏ. Tuy nhiên, cần tách năng lực:

- Trainer phải biết thiết kế buổi học, hướng dẫn thực hành, đánh giá và xử lý câu hỏi.
- Key user phải hiểu quy trình tại đơn vị, nhận diện ngoại lệ, hỗ trợ đồng nghiệp và phân loại vấn đề.

Một key user giỏi nghiệp vụ chưa chắc dạy tốt. Một trainer trình bày tốt chưa chắc đủ kinh nghiệm để xác định lỗi nghiệp vụ. Nếu kiêm nhiệm, cần đánh giá cả hai năng lực và bảo đảm đủ thời gian.

### 3.2. Key user không phải quản trị viên hệ thống

Key user có thể hướng dẫn thao tác, xác nhận dữ liệu nghiệp vụ, thu thập bằng chứng và đề xuất quyền phù hợp. Họ không mặc nhiên được:

- Cấp quyền hoặc tự phê duyệt quyền cho người khác.
- Dùng tài khoản quản trị chung.
- Sửa trực tiếp database hoặc chạy script không được duyệt.
- Bỏ qua approval workflow.
- Thay đổi master data hoặc mapping production ngoài quyền.
- Tự xác nhận một lỗi hệ thống là đã sửa nếu chưa có bằng chứng.

Quyền của key user phải tuân theo role-based access control và segregation of duties.

## 4. Xác định phạm vi và nhóm người học

Trước khi lên lịch lớp, lập danh sách người dùng theo công việc thực tế.

### 4.1. Phân nhóm theo vai trò ERP

| Nhóm | Ví dụ nhiệm vụ | Nội dung đào tạo |
| --- | --- | --- |
| Finance/GL | Journal, period close, reconciliation, reporting | Quy trình kế toán, kiểm soát và đối soát |
| AP | Supplier invoice, payment proposal, payment status | Invoice matching, approval, payment exception |
| AR/Cash | Customer receipt, cash application, credit note | Phân bổ tiền, công nợ và xử lý khoản chưa xác định |
| Procurement | PR, PO, sourcing, approval | Tạo/duyệt đơn mua, thay đổi và nhận hàng |
| Warehouse | GR, GI, transfer, count, lot/serial | Quét mã, trạng thái tồn và kiểm soát giao dịch kho |
| Sales/Customer service | Quote, SO, delivery, return | Đơn bán, giá, giao hàng và hoàn trả |
| Production | BOM, routing, work order, confirmation | Lập kế hoạch, tiêu hao, WIP và xác nhận sản xuất |
| HR/Payroll | Employee, time, payroll | Dữ liệu nhân sự và quy trình được phân quyền |
| Manager/Approver | Review, approve, reject, delegate | Phê duyệt, lý do từ chối và ủy quyền |
| Reporting/Analytics | Dashboard, query, export | Định nghĩa chỉ số, lọc dữ liệu và quyền xem |
| IT/Support | Monitoring, interface, incident, role | Vận hành, triage, log và escalation |

### 4.2. Phân nhóm theo đặc thù đơn vị

Cùng một vai trò có thể có cách làm khác nhau theo:

- Pháp nhân/company code và quy định kế toán.
- Nhà máy, kho, bin, khu vực và loại hàng.
- Ca làm, giờ hoạt động và thiết bị tại hiện trường.
- Ngôn ngữ, trình độ số và điều kiện truy cập.
- Quy mô nhóm, tần suất giao dịch và mức độ rủi ro.
- Mô hình tập trung hay phân quyền tại chi nhánh.

Không nên gom tất cả người dùng vào một lớp chung chỉ vì họ cùng thuộc phòng mua hàng. Người tạo PR, người duyệt PR, người phát hành PO và người nhận hàng có quyền và trách nhiệm khác nhau.

### 4.3. Ma trận người học

Mỗi dòng trong ma trận nên có:

- User ID hoặc nhóm người dùng theo danh sách được phê duyệt.
- Chức danh, phòng ban, pháp nhân, địa điểm và ca làm.
- Vai trò ERP và quy trình được sử dụng.
- Mức độ quan trọng/rủi ro của nhiệm vụ.
- Trainer/key user phụ trách.
- Khóa học bắt buộc và hình thức học.
- Trạng thái tham dự, đánh giá và chứng nhận.
- Quyền hệ thống cần thiết và trạng thái cấp quyền.

Danh sách người học phải được đối chiếu với IAM/HR và kế hoạch go-live để tránh bỏ sót nhân viên thời vụ, người thay ca hoặc người phê duyệt dự phòng.

## 5. Chọn trainer và key user

### 5.1. Tiêu chí chọn trainer

Trainer nội bộ nên có:

- Hiểu biết nghiệp vụ và quy trình mục tiêu.
- Khả năng trình bày rõ ràng, dẫn dắt thực hành và giải thích lỗi.
- Kỹ năng đặt câu hỏi, lắng nghe và điều chỉnh theo người học.
- Khả năng sử dụng môi trường đào tạo và tài liệu.
- Tính kỷ luật khi dùng đúng phiên bản nội dung.
- Được quản lý đơn vị bố trí thời gian và có người thay thế.

Không chọn trainer chỉ vì họ là người dùng giỏi nhất hoặc có chức danh cao. Cần có buổi dạy thử và đánh giá.

### 5.2. Tiêu chí chọn key user

Key user nên:

- Được đồng nghiệp tin cậy và có hiểu biết về quy trình thực tế.
- Nắm các tình huống thông thường và ngoại lệ tại đơn vị.
- Có khả năng mô tả vấn đề bằng dữ kiện, chứng từ và bước tái hiện.
- Giao tiếp được với người dùng, process owner và nhóm IT.
- Có thời gian hỗ trợ trước/sau go-live.
- Có khả năng tuân thủ quyền truy cập và change control.
- Sẵn sàng học và hướng dẫn đồng nghiệp.

Nên có key user dự phòng cho quy trình quan trọng, ca đêm, ngày nghỉ hoặc địa điểm xa.

### 5.3. Quy trình lựa chọn

1. Process owner xác định quy trình và số lượng key user cần có.
2. Quản lý đơn vị đề cử người phù hợp.
3. Dự án đánh giá kiến thức nghiệp vụ và năng lực hướng dẫn.
4. Người được chọn tham gia workshop quy trình mục tiêu.
5. Thử dạy hoặc thực hành trên sandbox.
6. Quản lý xác nhận thời gian được phân bổ.
7. Công bố danh sách, phạm vi và người thay thế.

### 5.4. Ma trận năng lực

| Năng lực | Trainer | Key user | End user |
| --- | --- | --- | --- |
| Thực hiện quy trình chuẩn | Thành thạo | Thành thạo | Theo nhiệm vụ |
| Giải thích lý do kiểm soát | Thành thạo | Thành thạo | Hiểu phần liên quan |
| Dạy và hướng dẫn thực hành | Thành thạo | Đủ khả năng hỗ trợ | Không bắt buộc |
| Nhận diện ngoại lệ | Thành thạo | Thành thạo tại đơn vị | Nhận biết và báo |
| Triage ticket | Hiểu quy trình | Thực hiện cấp đầu | Ghi nhận đủ thông tin |
| Cấu hình/role administration | Chỉ khi được giao riêng | Không mặc định | Không |
| Phê duyệt thay đổi nghiệp vụ | Theo thẩm quyền khác | Không mặc định | Không |

## 6. Xác định nội dung đào tạo theo quy trình end-to-end

Đào tạo ERP không nên tách rời từng màn hình nếu công việc đi qua nhiều phòng ban. Người học cần hiểu dữ liệu mình nhập sẽ được ai sử dụng và tác động đến bước sau.

Ví dụ quy trình Procure-to-Pay:

1. Bộ phận yêu cầu tạo PR.
2. Người có thẩm quyền xem xét và duyệt PR.
3. Procurement tạo và phát hành PO.
4. Nhà cung cấp giao hàng.
5. Warehouse ghi nhận GR và xử lý sai lệch.
6. AP nhận hóa đơn và thực hiện matching.
7. Finance/Treasury duyệt và thực hiện payment.
8. GL ghi nhận và đối chiếu.

Mỗi nhóm chỉ cần thực hành phần nhiệm vụ được cấp, nhưng phải hiểu điểm bàn giao và dữ liệu đầu vào/đầu ra của quy trình.

### 6.1. Ma trận quy trình và khóa học

| Quy trình | Nhóm học chính | Bài thực hành |
| --- | --- | --- |
| Lead-to-Cash / Order-to-Cash | Sales, warehouse, AR, Finance | Tạo đơn, giao hàng, hóa đơn, thu tiền và xử lý trả hàng |
| Procure-to-Pay | Requester, procurement, warehouse, AP, Treasury | PR, PO, GR, invoice, payment |
| Record-to-Report | GL, AP/AR, controller | Journal, reconciliation, close và báo cáo |
| Plan-to-Produce | Planner, production, warehouse, quality | BOM, work order, issue, confirmation, WIP |
| Inventory Management | Warehouse, inventory control, procurement, sales | Nhập/xuất/chuyển/kiểm kê và lot/serial |
| Hire-to-Retire | HR, manager, payroll, employee | Hồ sơ, thời gian, phê duyệt và báo cáo theo quyền |
| Master Data Governance | Data owner, steward, key user | Tạo/sửa master, phê duyệt và kiểm soát chất lượng |
| Integration Operations | IT, support, key user theo miền | Tra cứu trạng thái, lỗi interface và escalation |

### 6.2. Phân biệt nội dung bắt buộc và nội dung chuyên sâu

- **Bắt buộc:** thao tác hằng ngày, kiểm soát, trách nhiệm, xử lý lỗi thường gặp và nơi nhận hỗ trợ.
- **Nâng cao:** báo cáo phức tạp, xử lý ngoại lệ, cấu hình nghiệp vụ trong phạm vi quyền.
- **Chuyên gia:** cấu hình hệ thống, mapping, workflow, interface, role design và quản trị kỹ thuật.

Không đào tạo người dùng cuối về chức năng họ không có quyền hoặc không có trách nhiệm thực hiện. Nội dung quá rộng làm giảm thời gian luyện tập các nhiệm vụ thực tế.

## 7. Thiết kế chương trình train-the-trainer

Một chương trình TtT có thể chia thành các giai đoạn:

### 7.1. Giai đoạn chuẩn bị

- Xác định quy trình mục tiêu và phiên bản thiết kế đã được duyệt.
- Chốt nhóm người học, số lớp, địa điểm và ca làm.
- Chọn trainer/key user và người dự phòng.
- Xác định competency target và cách đánh giá.
- Chuẩn bị tài liệu, demo script, dữ liệu và sandbox.
- Đào tạo trainer về phương pháp hướng dẫn và quy tắc hỗ trợ.

### 7.2. Giai đoạn đào tạo trainer

Trainer học sâu hơn người dùng cuối:

- Luồng nghiệp vụ end-to-end và các điểm kiểm soát.
- Cách sử dụng ERP theo từng vai trò.
- Ngoại lệ, lỗi thường gặp và cách phân loại.
- Cách dẫn dắt thực hành, quan sát và chấm bài.
- Cách sử dụng tài liệu, quản lý phiên bản và ghi nhận câu hỏi.
- Cách trả lời khi chưa biết và cách escalation.

### 7.3. Giai đoạn teach-back

Trainer dạy lại một phần nội dung cho SME/đội dự án quan sát. Đánh giá:

- Độ chính xác nghiệp vụ.
- Trình tự và thời lượng.
- Khả năng demo và xử lý lỗi.
- Mức độ người học hiểu và tự thực hiện.
- Cách trả lời câu hỏi và giới hạn thẩm quyền.

Trainer chỉ được đứng lớp chính thức khi đạt tiêu chí hoặc hoàn tất kế hoạch cải thiện.

### 7.4. Giai đoạn đào tạo cascade

Trainer nội bộ tổ chức lớp cho key user và người dùng cuối theo lịch đã duyệt. Nhóm dự án theo dõi lớp mẫu, dự giờ hoặc kiểm tra ngẫu nhiên để bảo đảm thông điệp và cách thực hiện thống nhất.

### 7.5. Giai đoạn củng cố

Sau lớp học, cung cấp office hour, bài ôn tập, hướng dẫn nhanh, môi trường thực hành và kênh hỏi đáp. Cập nhật nội dung nếu UAT, cutover rehearsal hoặc thay đổi quy trình làm phát sinh khác biệt đã được phê duyệt.

## 8. Lộ trình học của key user

Key user thường cần học sâu hơn người dùng cuối vì họ là cầu nối giữa nghiệp vụ, dự án và vận hành.

Một lộ trình mẫu:

| Giai đoạn | Nội dung | Kết quả cần đạt |
| --- | --- | --- |
| Orientation | Mục tiêu ERP, phạm vi, vai trò và thay đổi | Hiểu bối cảnh và trách nhiệm |
| Process deep dive | Quy trình hiện tại, quy trình mục tiêu, control point | Giải thích được quy trình |
| System hands-on | Thực hành theo role trên sandbox | Tự thực hiện nhiệm vụ chính |
| Exception handling | Lỗi dữ liệu, approval, interface và nghiệp vụ | Phân loại và biết đường xử lý |
| Testing participation | SIT/UAT, defect, evidence và retest | Mô tả vấn đề có thể tái hiện |
| Trainer/support skills | Hướng dẫn, lắng nghe, ticket triage | Hỗ trợ đồng nghiệp đúng phạm vi |
| Cutover readiness | Data freeze, opening balance, open transaction và go-live | Hỗ trợ xác nhận sẵn sàng |
| Hypercare | Triage, escalation, feedback và knowledge capture | Hỗ trợ vận hành ban đầu |

### 8.1. Key user phải hiểu thay đổi quy trình

Không chỉ học quy trình mới, key user cần biết:

- Bước nào đã thay đổi so với cách làm cũ.
- Vì sao doanh nghiệp thay đổi.
- Dữ liệu nào được nhập một lần và dữ liệu nào được kế thừa.
- Ai chịu trách nhiệm ở điểm bàn giao.
- Kiểm soát nào là bắt buộc và không được bỏ qua.
- Ngoại lệ nào được xử lý tại đơn vị và ngoại lệ nào phải chuyển cấp.

### 8.2. Bàn giao trách nhiệm key user

Mỗi key user có bản mô tả vai trò gồm quy trình phụ trách, nhóm người dùng, giờ hỗ trợ, người thay thế, kênh liên hệ, phạm vi quyền và escalation path. Quản lý đơn vị xác nhận nguồn lực trước khi go-live.

## 9. Lộ trình học của người dùng cuối

Người dùng cuối cần chương trình ngắn, tập trung và thực hành đủ để làm đúng nhiệm vụ.

Một lớp người dùng nên có:

1. Mục tiêu công việc và trách nhiệm trong quy trình.
2. Đăng nhập, điều hướng và tìm kiếm.
3. Thao tác chính theo vai trò.
4. Kiểm soát bắt buộc và lỗi phổ biến.
5. Bài thực hành từ đầu đến cuối.
6. Cách kiểm tra kết quả đã được ghi nhận.
7. Cách báo lỗi và nhận hỗ trợ.

Ví dụ người nhận hàng ở kho cần thực hành xác nhận đúng PO, item, quantity, UOM, warehouse/bin, lot/serial và trạng thái chất lượng; biết xử lý giao thiếu/thừa theo quy trình. Họ không cần học cấu hình tài khoản GL hoặc tạo payment proposal.

## 10. Tài liệu đào tạo và quản lý tri thức

Một bộ tài liệu tốt hỗ trợ nhiều cách học và duy trì được sau khi dự án kết thúc.

### 10.1. Bộ tài liệu tối thiểu

| Tài liệu | Mục đích | Chủ sở hữu |
| --- | --- | --- |
| Role-based learning path | Xác định ai học gì | Training lead/process owner |
| Process overview | Giải thích luồng end-to-end | Process owner |
| Instructor guide | Hướng dẫn trainer tổ chức lớp | Training lead |
| Learner workbook | Bài học và bài tập cho người học | Trainer/SME |
| Job aid/quick reference | Hướng dẫn nhanh tại công việc | Key user/process owner |
| SOP/work instruction | Quy trình chuẩn và kiểm soát | Process owner |
| Demo script | Trình tự demo thống nhất | Functional lead |
| Exercise data pack | Dữ liệu thực hành đã chuẩn bị | Training environment owner |
| FAQ/known issues | Câu hỏi và lỗi đã biết | Key user/support |
| Support and escalation guide | Nơi nhận hỗ trợ và thông tin cần cung cấp | Service desk lead |
| Assessment/rubric | Đánh giá năng lực | Training lead/process owner |
| Release/change note | Thay đổi sau cập nhật | Product/application owner |

### 10.2. Cấu trúc một hướng dẫn thao tác

Mỗi hướng dẫn nhanh nên có:

- Tên quy trình và vai trò sử dụng.
- Điều kiện tiên quyết và quyền cần có.
- Dữ liệu đầu vào và nguồn dữ liệu.
- Các bước thao tác theo thứ tự.
- Điểm kiểm soát và kết quả mong đợi.
- Ảnh chụp màn hình đã mask dữ liệu nhạy cảm.
- Lỗi phổ biến và cách xử lý được phép.
- Trường hợp cần dừng và escalation.
- Phiên bản, ngày hiệu lực và owner.

Không tạo tài liệu bằng ảnh chụp màn hình của môi trường có dữ liệu thật chưa được che. Hướng dẫn phải phản ánh đúng phiên bản giao diện và cấu hình được triển khai.

### 10.3. Quản lý phiên bản

Mỗi tài liệu cần có ID, version, ngày hiệu lực, người soạn, người duyệt, quy trình liên quan và trạng thái. Khi thay đổi quy trình hoặc màn hình:

1. Xác định tài liệu bị ảnh hưởng.
2. Đánh giá người học cần đào tạo lại.
3. Cập nhật và phê duyệt phiên bản mới.
4. Thông báo thay đổi.
5. Thu hồi hoặc đánh dấu bản cũ hết hiệu lực.
6. Lưu lịch sử và bằng chứng đào tạo lại nếu cần.

Không để nhiều file tên gần giống nhau mà người dùng không biết bản nào là bản chuẩn.

## 11. Thiết kế buổi học thực hành

Một buổi học ERP nên dành phần lớn thời gian cho người học tự thao tác. Demo của giảng viên chỉ là phần mở đầu.

### 11.1. Cấu trúc buổi học mẫu

| Phần | Nội dung | Tỷ lệ tham khảo |
| --- | --- | ---: |
| Giới thiệu | Mục tiêu, quy trình và kiểm soát | 10% |
| Demo | Trainer thực hiện một luồng mẫu | 15% |
| Guided practice | Người học làm theo từng bước | 25% |
| Independent practice | Người học tự xử lý tình huống | 35% |
| Review/Q&A | Chấm bài, phản hồi và nhắc hỗ trợ | 15% |

Tỷ lệ chỉ là gợi ý. Nhiệm vụ phức tạp, an toàn hoặc có rủi ro tài chính cần nhiều thời gian luyện tập hơn.

### 11.2. Dữ liệu thực hành

Dữ liệu nên:

- Đại diện cho quy trình thực tế nhưng không chứa dữ liệu cá nhân/nhạy cảm thật.
- Có master data, giao dịch và trạng thái đủ để thực hiện bài.
- Được reset hoặc có kịch bản cấp dữ liệu mới cho từng lớp.
- Không kết nối ra hệ thống production.
- Có expected result và cách kiểm tra.
- Được phân quyền theo vai trò người học.

Không dùng chung một bộ dữ liệu mà các lớp ghi đè lẫn nhau nếu không có cơ chế reset và phân vùng.

### 11.3. Tình huống thực hành theo ngoại lệ

Ngoài luồng chuẩn, cần có tình huống như:

- Thiếu thông tin master data.
- Đơn mua vượt hạn mức phê duyệt.
- Nhận hàng thiếu hoặc sai UOM.
- Hóa đơn lệch PO/GR.
- Payment bị từ chối.
- Tồn kho không đủ hoặc bị block quality.
- Interface bị lỗi hoặc message pending.
- Người dùng không có quyền thực hiện.

Mục tiêu là giúp người học nhận ra khi nào tự xử lý trong phạm vi và khi nào phải dừng/escalate.

## 12. Đánh giá năng lực và chứng nhận

Không nên chỉ dùng bài trắc nghiệm kiến thức. Cần đánh giá người học có thực hiện được nhiệm vụ trên ERP không.

### 12.1. Các hình thức đánh giá

- Quiz kiểm tra thuật ngữ, kiểm soát và quy tắc.
- Thực hành trên sandbox theo kịch bản.
- Quan sát thao tác và dùng rubric.
- Bài tập xử lý ngoại lệ.
- Teach-back cho trainer/key user.
- Kiểm tra khả năng tìm đúng tài liệu và tạo ticket.

### 12.2. Rubric đánh giá thực hành

| Tiêu chí | Đạt | Chưa đạt |
| --- | --- | --- |
| Chọn đúng quy trình/chứng từ | Chọn đúng loại giao dịch | Chọn sai quy trình |
| Dữ liệu đầu vào | Nhập đúng và kiểm tra nguồn | Thiếu/sai dữ liệu quan trọng |
| Thực hiện kiểm soát | Tuân thủ approval và validation | Bỏ qua kiểm soát |
| Kết quả | Tạo đúng trạng thái và tham chiếu | Tạo sai hoặc không xác minh |
| Xử lý ngoại lệ | Dừng đúng lúc và escalation | Tự ý sửa/bỏ qua lỗi |
| Bảo mật | Dùng đúng tài khoản/quyền | Chia sẻ tài khoản hoặc lộ dữ liệu |

### 12.3. Điều kiện hoàn thành

Điều kiện có thể gồm:

- Tham dự phần bắt buộc.
- Hoàn thành quiz với ngưỡng được phê duyệt.
- Hoàn thành các nhiệm vụ trọng yếu trên sandbox.
- Không có lỗi nghiêm trọng liên quan kiểm soát hoặc bảo mật.
- Biết cách tra cứu tài liệu và yêu cầu hỗ trợ.

Ngưỡng điểm phải được process owner và training lead xác định theo rủi ro. Người chưa đạt cần học bổ sung và kiểm tra lại trước khi được giao nhiệm vụ production có rủi ro cao.

### 12.4. Chứng nhận không đồng nghĩa cấp quyền

Hoàn thành đào tạo là một bằng chứng năng lực. Quyền ERP vẫn phải được phê duyệt theo role design, manager approval và IAM. Không tự động cấp quyền chỉ vì người dùng đã vượt qua bài kiểm tra.

## 13. Kế hoạch đào tạo và lịch lớp

### 13.1. Lập kế hoạch ngược từ go-live

Lịch cần tính ngược từ ngày mở hệ thống:

- Chốt quy trình và cấu hình đủ ổn định.
- Chuẩn bị tài liệu, dữ liệu và sandbox.
- Đào tạo trainer và key user.
- Teach-back và sửa nội dung.
- Đào tạo người dùng cuối.
- Bổ sung lớp cho người vắng mặt/chưa đạt.
- Ôn tập trước cutover.
- Sắp xếp hỗ trợ tại chỗ và hypercare.

Không đào tạo quá sớm khi quy trình còn thay đổi liên tục; cũng không dồn toàn bộ đào tạo sát ngày go-live khiến người dùng không có thời gian luyện tập.

### 13.2. Lịch lớp phải phản ánh hoạt động vận hành

Với kho hoặc nhà máy hoạt động nhiều ca:

- Có lớp cho từng ca.
- Có người hướng dẫn thay thế khi trainer vắng.
- Không rút toàn bộ nhân lực chủ chốt khỏi cùng một ca.
- Có thời gian thực hành tại thiết bị thực tế.
- Bảo đảm người dùng không bị ép học ngoài giờ không được bố trí.

### 13.3. Theo dõi đăng ký và tham dự

Training register nên có:

- Lớp, khóa học và phiên bản tài liệu.
- Trainer, key user và người học.
- Địa điểm/ca và thời lượng.
- Trạng thái tham dự.
- Kết quả quiz/practical assessment.
- Lý do vắng hoặc chưa đạt.
- Lịch học bù và trạng thái hoàn thành.

## 14. Hỗ trợ key user trước go-live

Key user nên tham gia trước khi đào tạo người dùng cuối:

- Review quy trình mục tiêu và xác nhận tình huống thực tế.
- Tham gia UAT và kiểm tra dữ liệu theo vai trò.
- Kiểm tra tài liệu hướng dẫn và job aid.
- Chạy thử bài thực hành và phát hiện chỗ khó hiểu.
- Xác nhận nhóm người dùng và lịch đào tạo.
- Thu thập câu hỏi/concern từ đơn vị.
- Tham gia cutover rehearsal và kiểm tra readiness.

### 14.1. Key user trong UAT

Key user cần hiểu cách:

1. Đọc test script và điều kiện đầu vào.
2. Thực hiện giao dịch bằng đúng role.
3. Ghi kết quả thực tế và expected result.
4. Chụp bằng chứng đã mask dữ liệu nhạy cảm.
5. Tạo defect với bước tái hiện, dữ liệu và mức độ ảnh hưởng.
6. Retest sau khi sửa và xác nhận.

Không biến key user thành người tự sửa defect hoặc phê duyệt thay process owner.

### 14.2. Readiness review

Trước go-live, key user xác nhận:

- Người dùng thuộc phạm vi đã được đào tạo.
- Tài liệu đúng phiên bản và có thể truy cập.
- Sandbox/practice access đã được thu hồi hoặc chuyển theo policy.
- Người dùng biết kênh hỗ trợ và cách báo lỗi.
- Ca làm có người hỗ trợ và người dự phòng.
- Các vấn đề chưa giải quyết có owner và quyết định rõ.

## 15. Hỗ trợ key user trong cutover và go-live

Trong cửa sổ cutover, người dùng có thể vừa học vừa chuyển từ hệ thống cũ sang ERP mới. Key user giúp kết nối các nhóm nhưng cần tuân thủ runbook.

### 15.1. Trước khi mở hệ thống

- Xác nhận lịch và thông báo thay đổi.
- Kiểm tra danh sách người dùng và role.
- Xác nhận dữ liệu đầu kỳ, open transaction và master data theo quy trình.
- Nhắc người dùng về thời điểm dừng nhập ở legacy.
- Hướng dẫn xử lý giao dịch đang chờ và cách tra cứu trạng thái.
- Xác nhận kênh hỗ trợ, war room và escalation.

### 15.2. Ngày đầu vận hành

Key user có thể:

- Hướng dẫn đăng nhập và điều hướng.
- Quan sát giao dịch đầu tiên theo checklist.
- Giải thích trạng thái chứng từ và bước tiếp theo.
- Ghi nhận lỗi và phân loại mức độ.
- Hỗ trợ người dùng tìm tài liệu.
- Theo dõi vấn đề lặp lại và phản hồi cho war room.

Key user không tự ý chạy lại payment, import, interface hoặc giao dịch đã timeout khi chưa xác minh trạng thái đích. Các thao tác có nguy cơ tạo duplicate phải theo runbook và owner kỹ thuật/nghiệp vụ.

## 16. Mô hình hỗ trợ sau go-live

Một mô hình hỗ trợ phân tầng giúp người dùng biết đúng nơi liên hệ.

~~~mermaid
flowchart TD
    U["End user gặp vấn đề"] --> K["Key user / local champion"]
    K -->|Hướng dẫn thao tác, FAQ| U
    K -->|Ticket cần điều tra| S["Service desk / L1"]
    S -->|Ứng dụng, dữ liệu, quyền| F["Functional / Technical support L2"]
    F -->|Lỗi sản phẩm, tích hợp phức tạp| V["Vendor / Product specialist L3"]
    F -->|Quyết định nghiệp vụ| P["Process owner / Data owner"]
    F -->|Quyền truy cập| I["Security / IAM"]
    V --> F
    P --> K
    I --> S
    S --> K
~~~

Sơ đồ chỉ mô tả hướng định tuyến. Ticket vẫn phải có owner chịu trách nhiệm đến khi đóng; không chuyển qua lại giữa các nhóm mà không cập nhật người dùng.

### 16.1. Cấp hỗ trợ

| Cấp | Phạm vi | Ví dụ |
| --- | --- | --- |
| **Local/key user** | Hướng dẫn quy trình chuẩn, kiểm tra dữ liệu đầu vào, FAQ | Người dùng không tìm thấy chức năng hoặc nhập sai trường |
| **L1/service desk** | Ghi nhận, phân loại, kiểm tra truy cập cơ bản và định tuyến | Không đăng nhập, lỗi phổ biến |
| **L2/functional-technical** | Điều tra cấu hình, dữ liệu, interface và logic ứng dụng | PO không chuyển trạng thái, lỗi mapping |
| **L3/vendor/product** | Lỗi sản phẩm, code, nền tảng hoặc vấn đề cần nhà cung cấp | Defect cần patch/vendor investigation |
| **Process/data owner** | Quyết định nghiệp vụ, dữ liệu và ngoại lệ | Chấp nhận sai lệch, thay đổi quy trình |
| **Security/IAM** | Quyền, xác thực và sự cố truy cập | Role conflict, account compromise |

### 16.2. Ticket tối thiểu

Một ticket tốt có:

- Người báo, đơn vị, pháp nhân và vai trò.
- Quy trình và chứng từ liên quan.
- Thời điểm, múi giờ và môi trường.
- Các bước đã thực hiện.
- Kết quả mong đợi và thực tế.
- Mã lỗi, message ID/correlation ID nếu có.
- Mức độ ảnh hưởng và số người bị ảnh hưởng.
- Ảnh/log đã mask dữ liệu nhạy cảm.
- Biện pháp tạm thời đã thử và kết quả.

Không yêu cầu người dùng gửi mật khẩu, token hoặc dữ liệu cá nhân không cần thiết trong ticket.

## 17. Hypercare và war room

Hypercare là giai đoạn hỗ trợ tăng cường sau go-live, thường có tần suất theo dõi và phối hợp cao hơn vận hành bình thường.

### 17.1. Cơ chế vận hành

- Có lịch war room và người chủ trì.
- Có đầu mối key user theo pháp nhân/địa điểm/ca.
- Theo dõi dashboard ticket và giao dịch trọng yếu.
- Họp ngắn theo nhịp vận hành để rà soát blocker.
- Escalate sự cố ảnh hưởng thanh toán, giao hàng, kho, sản xuất hoặc chốt sổ.
- Cập nhật FAQ/known issue và hướng dẫn tạm thời đã được phê duyệt.
- Theo dõi vấn đề lặp và nguyên nhân gốc.

### 17.2. Phân loại mức độ

| Mức độ | Tiêu chí tham khảo | Ví dụ |
| --- | --- | --- |
| **P1/Critical** | Quy trình trọng yếu dừng diện rộng, không có workaround an toàn | Không thể phát hành thanh toán hoặc xuất hàng trên phạm vi lớn |
| **P2/High** | Nhiều người/đơn vị bị ảnh hưởng hoặc rủi ro dữ liệu/tài chính cao | Interface trọng yếu lỗi, số liệu không khớp |
| **P3/Medium** | Ảnh hưởng hạn chế, có workaround được duyệt | Một nhóm không chạy được báo cáo phụ |
| **P4/Low** | Câu hỏi, yêu cầu cải tiến hoặc vấn đề ít ảnh hưởng | Cần bổ sung hướng dẫn thao tác |

Mức độ và SLA phải được doanh nghiệp phê duyệt. Key user có thể đề xuất mức độ nhưng service desk/incident manager áp dụng quy tắc phân loại chính thức.

### 17.3. Tiêu chí kết thúc hypercare

Không kết thúc chỉ vì đã qua một số ngày cố định. Cần xem:

- Ticket P1/P2 đã đóng hoặc có kế hoạch được phê duyệt.
- Quy trình trọng yếu ổn định và đạt ngưỡng vận hành.
- Backlog và thời gian xử lý ticket giảm ổn định.
- Key user và service desk tiếp nhận được tri thức.
- Tài liệu và known issue được cập nhật.
- Monitoring, escalation và support rota vận hành bình thường.
- Process owner/service owner ký chuyển giao.

## 18. Quản lý câu hỏi, lỗi và phản hồi đào tạo

Trong các lớp học và hypercare, câu hỏi thường lặp lại. Cần biến phản hồi thành tri thức dùng lại được.

### 18.1. Phân loại phản hồi

- **How-to:** người dùng chưa biết thao tác.
- **Knowledge gap:** tài liệu/đào tạo chưa giải thích đủ.
- **Data issue:** dữ liệu đầu vào hoặc master data sai/thiếu.
- **Access issue:** quyền không phù hợp.
- **Process issue:** quy trình mục tiêu chưa rõ hoặc không phù hợp thực tế.
- **Configuration/defect:** hệ thống không hoạt động theo thiết kế.
- **Change request:** yêu cầu thay đổi ngoài phạm vi đã duyệt.

### 18.2. Cập nhật FAQ và tài liệu

1. Ghi câu hỏi và bối cảnh.
2. Xác định nguyên nhân.
3. Process owner/SME xác nhận câu trả lời.
4. Cập nhật FAQ/job aid nếu vấn đề có tính lặp.
5. Gán version và ngày hiệu lực.
6. Thông báo cho trainer/key user.
7. Đào tạo bổ sung nếu thay đổi ảnh hưởng cách làm.

Không biến workaround chưa được phê duyệt thành hướng dẫn chính thức.

## 19. Đo hiệu quả đào tạo

Đánh giá đào tạo ở nhiều cấp:

| Cấp | Câu hỏi | Cách đo |
| --- | --- | --- |
| Participation | Người cần học đã tham dự chưa? | Attendance và completion |
| Knowledge | Người học hiểu quy trình không? | Quiz, câu hỏi tình huống |
| Skill | Có thực hiện được trên ERP không? | Practical assessment/observation |
| Behavior | Có áp dụng đúng khi làm việc thật không? | Audit, transaction quality, supervisor observation |
| Business result | Quy trình có vận hành tốt hơn không? | Error rate, cycle time, rework, ticket trend |

### 19.1. Chỉ số đề xuất

- Training coverage theo role/site/shift.
- Completion rate và pass rate.
- Số người cần học lại.
- Trainer certification/teach-back pass rate.
- Practical task success rate.
- Số lỗi thao tác trên giao dịch đầu kỳ.
- Ticket theo nhóm nguyên nhân how-to/access/data/defect.
- Thời gian giải quyết câu hỏi tại key user/L1.
- Tỷ lệ ticket phải chuyển cấp.
- Mức độ sử dụng job aid/FAQ.
- Thời gian từ go-live đến khi key user tự xử lý được tình huống thông thường.
- User adoption theo giao dịch hợp lệ và mức độ hoàn thành quy trình.

Không đánh giá key user chỉ theo số ticket họ đóng; điều đó có thể khuyến khích đóng ticket quá sớm hoặc tự xử lý vượt thẩm quyền.

### 19.2. Đọc chỉ số đúng cách

Pass rate thấp có thể do tài liệu khó, môi trường thực hành lỗi, dữ liệu mẫu không đúng hoặc người học chưa đủ thời gian. Ticket tăng trong ngày đầu không nhất thiết là thất bại; cần xem mức độ, nguyên nhân, số người dùng và xu hướng sau khi được hướng dẫn.

## 20. RACI cho đào tạo và hỗ trợ key user

| Hoạt động | Sponsor/Steering | Process owner | Training lead | Trainer | Key user | Service desk/Support |
| --- | --- | --- | --- | --- | --- | --- |
| Phê duyệt chiến lược đào tạo | A | C | R | I | I | C |
| Xác định role và curriculum | I | A | R | C | C | C |
| Chọn trainer/key user | I | A | R | C | C | I |
| Chuẩn hóa nội dung | I | A | R | C | C | C |
| Teach-back/chứng nhận trainer | I | C | A/R | R | I | I |
| Đào tạo người dùng | I | C | A | R | R/C | I |
| Đánh giá năng lực | I | A | R | R | C | I |
| Hỗ trợ tại đơn vị | I | A | C | C | R | C |
| Tiếp nhận và định tuyến ticket | I | C | I | I | C | A/R |
| Quyết định thay đổi quy trình | I | A/R | C | I | C | C |
| Kết thúc hypercare/chuyển giao | A | R | C | I | C | R |

RACI này là mẫu. Cần xác định một người chịu trách nhiệm phê duyệt cuối cùng cho từng quyết định và điều chỉnh theo governance thực tế.

## 21. Rủi ro và cách kiểm soát

| Rủi ro | Hệ quả | Kiểm soát |
| --- | --- | --- |
| Chọn key user nhưng không bố trí thời gian | Không hỗ trợ được đồng nghiệp | Cam kết nguồn lực của quản lý và người dự phòng |
| Trainer truyền đạt sai | Người dùng thực hiện sai quy trình | Giáo trình chuẩn, teach-back và dự giờ |
| Tài liệu lỗi thời | Học theo giao diện/quy trình cũ | Version control và owner |
| Chỉ đào tạo theo màn hình | Không hiểu luồng end-to-end | Bài tập quy trình liên phòng ban |
| Chỉ đo attendance | Không biết người dùng có làm được | Practical assessment |
| Dùng dữ liệu thật trong lớp | Lộ thông tin hoặc tạo giao dịch thật | Sandbox và dữ liệu mask |
| Key user tự cấp quyền | Vi phạm kiểm soát truy cập | IAM approval và separation of duties |
| Key user xử lý mọi ticket | Quá tải, chậm xử lý | Tiered support và escalation |
| Workaround không được duyệt | Tạo sai lệch dữ liệu | Process owner approval |
| Không đào tạo ca đêm/đơn vị xa | Bỏ sót người dùng | Lịch theo ca và local trainer |
| Không bàn giao sau hypercare | Tri thức mất khi dự án rút | Handover, FAQ, support rota |
| Thay đổi sau đào tạo không được truyền thông | Người dùng thao tác theo bản cũ | Change impact và refresher training |

## 22. Lộ trình tham khảo từ chuẩn bị đến vận hành

Thời lượng thực tế phụ thuộc quy mô, số địa điểm, độ ổn định quy trình và số lượng vai trò. Bảng dưới đây minh họa trình tự tương đối:

| Giai đoạn | Hoạt động | Kết quả |
| --- | --- | --- |
| T-12 đến T-8 tuần | Role mapping, chọn trainer/key user, BIA đào tạo | Training strategy và roster |
| T-8 đến T-6 tuần | Chuẩn hóa nội dung, tài liệu, sandbox và dữ liệu | Curriculum và training pack |
| T-6 đến T-5 tuần | Đào tạo trainer, teach-back | Trainer được xác nhận |
| T-5 đến T-3 tuần | Đào tạo key user, UAT và job aid review | Key user sẵn sàng hỗ trợ |
| T-4 đến T-1 tuần | Đào tạo end user theo site/shift | Training coverage và assessment |
| T-1 tuần đến T0 | Refresher, lớp bù, cutover briefing | Go-live readiness |
| T0 đến T+2 tuần | Floor walking, war room, hypercare | Ticket triage và FAQ cập nhật |
| T+2 đến T+6 tuần | Chuyển support bình thường, đào tạo bổ sung | BAU handover và improvement backlog |

Các mốc là ví dụ để lập kế hoạch. Không thay đổi ngày cutover hoặc lịch dự án chỉ dựa trên bảng tham khảo này.

## 23. Ví dụ triển khai tại doanh nghiệp nhiều địa điểm

Một doanh nghiệp giả định triển khai ERP cho văn phòng chính, hai nhà máy và ba kho. Các nhóm sử dụng gồm Finance, Procurement, Warehouse, Sales, Production và IT support.

### 23.1. Mô hình tổ chức

- Mỗi quy trình có process owner và SME.
- Mỗi địa điểm có ít nhất một key user cho từng quy trình trọng yếu.
- Mỗi ca kho/nhà máy có key user hoặc người thay thế đã được chứng nhận.
- Trainer nội bộ phụ trách lớp theo vai trò và địa điểm.
- Training lead quản lý giáo trình, lịch, attendance và assessment.
- Service desk là điểm tiếp nhận ticket chính thức.

### 23.2. Ví dụ kế hoạch lớp

| Nhóm | Số người giả định | Hình thức |
| --- | ---: | --- |
| Finance/AP/AR | 24 | Lớp chuyên sâu và thực hành theo chứng từ |
| Procurement | 18 | PR/PO/approval và ngoại lệ |
| Warehouse | 60 | Nhiều lớp theo ca, thực hành thiết bị |
| Sales | 20 | SO/delivery/return và phối hợp AR |
| Production | 36 | Work order, issue, confirmation và WIP |
| IT/support | 12 | Role, interface, monitoring và ticket triage |

Tổng 170 người trong ví dụ. Cần lập lớp bù và người dự phòng để không gián đoạn vận hành. Số lượng không phải định mức bắt buộc.

### 23.3. Tiêu chí readiness

- 100% người dùng có nhiệm vụ trọng yếu đã được phân vào khóa bắt buộc.
- Trainer của các lớp chính đã qua teach-back.
- Key user ở từng địa điểm/ca có người thay thế.
- Người dùng hoàn thành bài thực hành và đạt tiêu chí được duyệt.
- Tài liệu đúng phiên bản và truy cập được.
- Kênh hỗ trợ, service desk và war room đã được kiểm tra.
- Các câu hỏi/defect ảnh hưởng đào tạo có quyết định xử lý.

Không dùng tỷ lệ 100% như một mục tiêu máy móc nếu có ngoại lệ nhân sự đã được quản lý và phê duyệt; mọi ngoại lệ phải có kế hoạch bù và người chịu trách nhiệm.

## 24. Bài tập thực hành: xây dựng kế hoạch TtT và hỗ trợ key user

**Bối cảnh:** Một doanh nghiệp triển khai ERP cho văn phòng chính, một nhà máy và hai kho. Go-live dự kiến sau sáu tuần. Phạm vi người dùng:

- Finance/AP/AR: 18 người.
- Procurement: 12 người.
- Warehouse: 32 người, chia hai ca.
- Sales: 10 người.
- Production: 20 người.
- IT/support: 8 người.

Process owner đã được chỉ định. Mỗi địa điểm cần key user cho kho; nhà máy cần key user cho sản xuất. Một số trainer nội bộ chưa từng đứng lớp ERP. Sandbox đã có nhưng dữ liệu thực hành cần được làm sạch. Service desk chưa có danh mục ticket ERP.

**Nhiệm vụ:**

1. Đề xuất số lượng và cách chọn trainer/key user theo quy trình và địa điểm.
2. Lập curriculum cho từng nhóm người dùng.
3. Xây dựng lịch TtT, teach-back, key user training và end-user training trong sáu tuần.
4. Xác định tài liệu và dữ liệu sandbox cần chuẩn bị.
5. Thiết kế bài đánh giá thực hành cho Warehouse và AP.
6. Đề xuất mô hình hỗ trợ trong ngày đầu go-live và hypercare.
7. Xác định chỉ số readiness và điều kiện cần đạt trước khi mở hệ thống.
8. Nêu cách xử lý khi key user kho ca đêm nghỉ đột xuất.

### 24.1. Gợi ý tự đối chiếu

**Tổ chức nguồn lực:** cần trainer theo các miền Finance, Procurement, Warehouse, Sales, Production và IT. Có thể một trainer phụ trách nhiều nhóm nếu đủ năng lực và lịch không xung đột. Kho cần key user ở cả hai ca và có người thay thế tại mỗi địa điểm. Nhà máy cần key user sản xuất; không để một người duy nhất nắm toàn bộ hỗ trợ.

**Curriculum:** mỗi nhóm học thao tác chính, kiểm soát, ngoại lệ, điểm bàn giao và cách tạo ticket. Warehouse tập trung GR/GI/transfer/count/lot/serial; AP tập trung invoice matching, approval, payment status và exception.

**Lịch sáu tuần tham khảo:**

- Tuần 1: chốt roster, curriculum, role mapping và tài liệu.
- Tuần 2: hoàn thiện sandbox/data pack, đào tạo trainer.
- Tuần 3: teach-back, đào tạo key user và UAT liên quan.
- Tuần 4–5: đào tạo end user theo địa điểm/ca, practical assessment.
- Tuần 6: lớp bù, refresher, cutover briefing và readiness review.

**Bài thực hành Warehouse:** nhận PO có item/UOM/quantity, ghi GR đúng kho/bin, xử lý giao thiếu và kiểm tra trạng thái tồn. Bài AP: nhận invoice, match PO/GR, xử lý lệch giá/số lượng theo workflow và biết khi nào phải chuyển cấp.

**Go-live support:** key user tại từng địa điểm/ca, service desk làm điểm nhận ticket, functional/technical team xử lý L2 và vendor L3. Có war room, severity matrix và ticket dashboard.

**Readiness:** training coverage, pass rate, practical task success, trainer certification, tài liệu đúng phiên bản, key user dự phòng, quyền đúng và kênh hỗ trợ đã kiểm thử.

**Key user ca đêm nghỉ:** kích hoạt người dự phòng đã được đào tạo; nếu chưa có người đủ năng lực, quản lý đơn vị sắp xếp hỗ trợ từ ca khác hoặc điều phối viên được phê duyệt. Không chia sẻ tài khoản key user để người khác làm thay.

## 25. Checklist nghiệm thu đào tạo và hỗ trợ key user

- [ ] Training strategy gắn với phạm vi, quy trình và lịch go-live đã được phê duyệt.
- [ ] Danh sách người dùng được phân theo role, pháp nhân, địa điểm và ca.
- [ ] Trainer/key user được lựa chọn theo tiêu chí và có người dự phòng.
- [ ] Quản lý đơn vị xác nhận thời gian và trách nhiệm của trainer/key user.
- [ ] Curriculum bao phủ quy trình end-to-end và nhiệm vụ theo role.
- [ ] Nội dung bắt buộc, nâng cao và chuyên gia được phân biệt.
- [ ] Instructor guide, learner workbook, job aid, SOP và FAQ có owner/version.
- [ ] Sandbox và dữ liệu thực hành an toàn, đúng vai trò và có thể reset.
- [ ] Trainer hoàn thành đào tạo và teach-back đạt tiêu chí.
- [ ] Key user hoàn thành practical assessment và biết escalation.
- [ ] End user hoàn thành đào tạo bắt buộc và đánh giá theo rủi ro.
- [ ] Người vắng/chưa đạt có lớp bù và người chịu trách nhiệm.
- [ ] Training register có attendance, result và tài liệu version.
- [ ] Quyền ERP được phê duyệt riêng theo IAM, không cấp tự động theo attendance.
- [ ] Key user có mô tả vai trò, giờ hỗ trợ, phạm vi và người thay thế.
- [ ] Service desk có category, priority, ticket fields và escalation path.
- [ ] Hypercare rota, war room, dashboard và known issue process đã sẵn sàng.
- [ ] Tài liệu được cập nhật theo thay đổi sau UAT/cutover rehearsal.
- [ ] Tiêu chí kết thúc hypercare và BAU handover được xác định.
- [ ] Process owner, training lead, service owner và quản lý đơn vị ký xác nhận.

## 26. Thuật ngữ cần nhớ

| Thuật ngữ | Diễn giải |
| --- | --- |
| Train-the-trainer | Đào tạo giảng viên nội bộ để họ đào tạo lại người dùng |
| Key user | Người dùng nòng cốt hỗ trợ một quy trình/đơn vị |
| Super user | Người dùng có năng lực sâu, hỗ trợ nhóm rộng hơn |
| Teach-back | Trainer dạy lại để được quan sát và đánh giá |
| Job aid | Hướng dẫn nhanh tại nơi làm việc |
| Curriculum | Lộ trình và nội dung đào tạo |
| Practical assessment | Đánh giá khả năng thực hiện nhiệm vụ |
| Hypercare | Giai đoạn hỗ trợ tăng cường sau go-live |
| Floor walking | Hỗ trợ trực tiếp tại nơi làm việc |
| Escalation | Chuyển vấn đề tới cấp/nhóm có thẩm quyền xử lý |
| Training coverage | Tỷ lệ người thuộc phạm vi đã hoàn thành đào tạo |
| Adoption | Mức độ người dùng áp dụng quy trình/hệ thống mới |

**Kết quả mong đợi:** Mô hình train-the-trainer và hỗ trợ key user giúp doanh nghiệp xây dựng năng lực ERP ngay trong các đơn vị vận hành. Khi trainer được chứng nhận, key user có phạm vi rõ, người dùng được thực hành theo vai trò, tài liệu được quản lý phiên bản và ticket có đường hỗ trợ minh bạch, tổ chức có thể giảm phụ thuộc vào đội dự án, tăng mức sẵn sàng go-live và duy trì tri thức sau khi chuyển sang vận hành thường xuyên.
