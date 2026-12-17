# Môi trường thực hành với dữ liệu sát công việc

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò của môi trường thực hành trong đào tạo, chuyển giao và chuẩn bị vận hành ERP.
2. Phân biệt môi trường production, UAT, training, sandbox, development và demonstration theo mục đích, dữ liệu, quyền và cách quản trị.
3. Xác định yêu cầu của một môi trường thực hành phản ánh đúng quy trình, cấu hình, vai trò, trạng thái và ngoại lệ của công việc.
4. Thiết kế bộ dữ liệu tổng hợp có quan hệ nhất quán giữa tổ chức, đối tác, mặt hàng, chứng từ, tồn kho, công nợ và kế toán.
5. Tạo dữ liệu theo nhiều trạng thái và trường hợp biên để người học thực hành cả luồng chuẩn lẫn ngoại lệ.
6. Xác định mức độ tương đồng cần có giữa training environment và môi trường làm việc thực tế; quản lý các sai khác có chủ đích.
7. Thiết lập role, quyền, phạm vi tổ chức, SoD và tài khoản đào tạo theo nhóm người dùng.
8. Mô phỏng hoặc cô lập tích hợp với ngân hàng, hóa đơn điện tử, WMS, CRM, thương mại điện tử và đối tác.
9. Tổ chức seed data, snapshot, reset, refresh và quản lý vòng đời dữ liệu để lớp học có thể chạy lặp lại.
10. Xây dựng bài tập theo vai trò, kịch bản liên phòng ban, hướng dẫn, rubric đánh giá và tiêu chí hoàn thành.
11. Bảo vệ dữ liệu, bí mật xác thực, log và môi trường dùng chung trong quá trình đào tạo.
12. Vận hành, giám sát, hỗ trợ và cải tiến môi trường thực hành dựa trên phản hồi và kết quả học tập.

Bài thuộc chương **Đào tạo và tài liệu** của **ERP_IMPLEMENTATION**. Module bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Môi trường thực hành là nơi người dùng làm quen với công việc, thao tác trên chứng từ và xử lý tình huống có liên kết như trong hoạt động thật. Giá trị của môi trường không nằm ở việc sao chép nguyên dữ liệu production, mà ở việc tái hiện đúng logic nghiệp vụ, trạng thái, vai trò, quan hệ dữ liệu, quy tắc và ngoại lệ bằng dữ liệu đã được chuẩn bị an toàn. Người học cần có thể tạo một chứng từ, thấy tác động tới bước tiếp theo, nhận biết khi nào hệ thống chặn và hiểu cách khắc phục theo quy trình.

## 1. Vì sao cần môi trường thực hành sát công việc?

Đào tạo ERP chỉ bằng slide hoặc video giúp người học hiểu khái niệm và vị trí chức năng. Nhưng công việc thực tế yêu cầu người dùng:
- Tìm đúng đối tượng và chứng từ.
- Kiểm tra dữ liệu trước khi thao tác.
- Chọn đúng loại giao dịch.
- Nhập dữ liệu theo quy tắc.
- Gửi phê duyệt đúng người.
- Xử lý trạng thái chờ, hold, lỗi hoặc một phần.
- Xem tác động tới kho, công nợ, kế toán và báo cáo.
- Biết khi nào cần dừng và chuyển cấp hỗ trợ.

Một môi trường thực hành sát công việc giúp người học lặp lại những nhiệm vụ này mà không gây ảnh hưởng đến giao dịch thật. Người học có thể thử các tình huống ít gặp hoặc có rủi ro cao như nhập sai UOM, tạo trùng hóa đơn, vượt hạn mức tín dụng, thiếu hàng nhận, sai phạm vi pháp nhân hoặc gửi lại thông điệp tích hợp.

### 1.1. Kết quả đào tạo cần đo được

Không dùng số lượt đăng nhập hoặc số giờ tham dự làm thước đo duy nhất. Có thể đo:
- Tỷ lệ hoàn thành tác vụ đúng ngay lần đầu.
- Tỷ lệ nhập đúng trường bắt buộc và dữ liệu tham chiếu.
- Tỷ lệ chọn đúng quy trình và loại chứng từ.
- Khả năng xử lý ngoại lệ mà không bypass kiểm soát.
- Thời gian hoàn thành một tác vụ đại diện.
- Tỷ lệ chứng từ được tạo đúng và liên kết đúng.
- Khả năng giải thích tác động tới bước sau.
- Kết quả bài đánh giá và mức độ độc lập khi làm việc.
- Số lỗi lặp lại sau đào tạo.
- Mức độ cần hỗ trợ trong giai đoạn hypercare.

### 1.2. Môi trường phải phục vụ công việc chứ không chỉ trình diễn

Một demo có thể được chuẩn bị để đi theo một kịch bản đẹp, nhưng môi trường thực hành cần cho phép người học tự quyết định và thấy kết quả. Ví dụ:
- Buyer chọn nhà cung cấp, mặt hàng và kho từ danh mục có kiểm soát.
- Warehouse Receiver nhận hàng một phần và xử lý chênh lệch.
- AP Clerk matching invoice với PO và receipt.
- Approver thấy đúng hàng chờ phê duyệt theo phạm vi.
- Treasury xử lý payment proposal trong hệ thống mô phỏng.
- Finance đối chiếu subledger và GL.
- Auditor tra cứu lịch sử mà không có quyền sửa.

Nếu mọi tài khoản đều là admin, mọi chứng từ đều đã được duyệt sẵn hoặc dữ liệu không có liên kết, người học không thực hành được quy trình thật.

## 2. Phân biệt các môi trường

Mỗi môi trường có mục đích và quy tắc quản trị riêng. Không nên dùng một môi trường cho tất cả hoạt động chỉ vì thuận tiện.

| Môi trường | Mục đích chính | Dữ liệu | Quyền và kiểm soát |
|---|---|---|---|
| Development | Phát triển và kiểm tra thành phần | Synthetic/test data | Developer theo quyền tối thiểu |
| System Integration Test (SIT) | Kiểm tra cấu hình, interface và luồng tích hợp | Test data có kiểm soát | Tester và technical owner |
| User Acceptance Test (UAT) | Người dùng xác nhận yêu cầu và quy trình | Dữ liệu đại diện, snapshot/masked theo policy | Key user, process owner, QA |
| Training | Đào tạo thao tác và quy trình | Bộ dữ liệu đào tạo tổng hợp | Tài khoản theo vai trò học tập |
| Sandbox | Thử nghiệm, khám phá và thử cấu hình trong giới hạn | Synthetic hoặc dữ liệu đã được phê duyệt | Phạm vi thay đổi được giới hạn |
| Demonstration | Trình bày giải pháp theo kịch bản | Dữ liệu trình diễn | Tài khoản trình diễn được kiểm soát |
| Production | Giao dịch và dữ liệu thật | Dữ liệu nghiệp vụ thật | Quyền production theo governance |

### 2.1. Training và UAT không giống nhau

Training tập trung vào khả năng thực hiện công việc, hiểu quy trình và xử lý tình huống. UAT tập trung vào việc xác minh giải pháp đáp ứng requirement và acceptance criteria để đưa ra quyết định nghiệm thu.

Có thể dùng cùng một số kịch bản hoặc cùng cấu hình nền, nhưng:
- Training data có thể reset thường xuyên.
- UAT evidence phải giữ được tính toàn vẹn và lịch sử execution.
- Training user thường có quyền thực hành theo vai trò học tập.
- UAT user thực thi theo kịch bản và phạm vi nghiệm thu.
- Kết quả bài tập training không tự động trở thành bằng chứng UAT.
- Không refresh training bằng cách ghi đè evidence UAT.

### 2.2. Training và sandbox

Training thường có curriculum, dữ liệu nền, bài tập và kết quả mong đợi được chuẩn bị trước. Sandbox có thể cho phép thử nhiều phương án và thay đổi cấu hình trong giới hạn. Nếu sandbox cho phép người học thay đổi cấu hình, cần tách khu vực đó khỏi tenant đào tạo chuẩn để không làm thay đổi trải nghiệm của lớp khác.

### 2.3. Sai khác có chủ đích

Môi trường training có thể khác production ở một số điểm:
- Không gửi payment thật.
- Không gửi email/SMS ra khách hàng thật.
- Dùng đối tác mô phỏng.
- Tắt một số batch tự động có tác động ngoài.
- Dùng dữ liệu tổng hợp và số tài khoản giả.
- Rút ngắn lịch chạy hoặc chu kỳ kế toán cho bài tập.
- Tạo sẵn một số trạng thái để phục vụ bài tập.
- Bật thêm log hoặc hướng dẫn.

Mọi sai khác ảnh hưởng cách thao tác phải được ghi trong tài liệu. Không được dạy người dùng một hành vi khác production mà không giải thích rõ điểm khác và bước áp dụng khi làm việc thật.

## 3. Nguyên tắc thiết kế môi trường thực hành

### 3.1. Tương đồng theo nghiệp vụ

Môi trường cần giống môi trường làm việc ở những yếu tố ảnh hưởng hành vi:
- Cấu trúc pháp nhân, chi nhánh và đơn vị tổ chức.
- Quy trình, trạng thái và workflow.
- Role và phạm vi quyền.
- Danh mục đối tác, mặt hàng, UOM, tài khoản và kho.
- Trường bắt buộc, validation và rule.
- Mẫu chứng từ, báo cáo và bộ lọc.
- Cách xử lý ngoại lệ.
- Handoff giữa phòng ban và tích hợp.

Không nhất thiết phải có toàn bộ dữ liệu production. Chọn tập dữ liệu đại diện theo mục tiêu đào tạo.

### 3.2. Tính nhất quán

Một bộ dữ liệu phải nhất quán xuyên suốt:
- Customer và supplier tham chiếu đúng legal entity.
- Item có UOM, nhóm hàng và trạng thái hợp lệ.
- PO tham chiếu supplier/item/warehouse hợp lệ.
- Goods receipt tham chiếu đúng PO line.
- Invoice tham chiếu đúng PO/receipt.
- Sales order tham chiếu customer và item.
- Delivery tham chiếu sales order.
- AR invoice và receipt liên kết đúng.
- Journal và subledger phản ánh cùng giao dịch theo thiết kế.

Dữ liệu rời rạc làm người học gặp lỗi không liên quan đến mục tiêu bài tập và mất niềm tin vào hệ thống.

### 3.3. Đủ đa dạng nhưng không quá tải

Bộ dữ liệu nên có:
- Luồng chuẩn.
- Giao dịch một phần.
- Trạng thái chờ duyệt.
- Giao dịch bị hold.
- Dữ liệu biên và sai lệch.
- Giao dịch đã hoàn tất.
- Giao dịch bị hủy/đảo theo đúng quy trình.
- Đối tượng thuộc nhiều pháp nhân/kho/nhóm quyền.
- Một số record không đủ điều kiện để người học thực hành kiểm tra.

Không tạo hàng nghìn record không có mục đích. Người học cần nhận biết được dữ liệu liên quan và giảng viên có thể theo dõi.

### 3.4. Có thể reset và tái lập

Mỗi bài tập cần có:
- Data set ID.
- Snapshot hoặc baseline.
- Preconditions.
- Tài khoản và role.
- Cách bắt đầu.
- Kết quả kỳ vọng.
- Cách kiểm tra kết quả.
- Cách reset.
- Người chịu trách nhiệm reset.
- Điều kiện xác nhận reset hoàn tất.

Reset phải đưa dữ liệu và trạng thái về đúng baseline, kể cả queue, workflow, số dư, reservation, notification và log nghiệp vụ nếu chúng ảnh hưởng bài tiếp theo.

### 3.5. An toàn và cô lập

- Không cho phép training tenant ghi vào production.
- Không sử dụng tài khoản ngân hàng thật hoặc endpoint payment production.
- Cô lập email, SMS, e-invoice, webhook và các thông báo bên ngoài.
- Giới hạn quyền admin và quyền thay đổi cấu hình.
- Không sử dụng secret production.
- Có cơ chế dừng batch hoặc job có side effect.
- Giám sát và cảnh báo khi kết nối vượt khỏi môi trường được phép.

## 4. Xác định đối tượng học và mục tiêu thực hành

Thiết kế môi trường bắt đầu từ công việc của người học.

### 4.1. Phân tích nhóm người dùng

| Nhóm | Công việc thường gặp | Năng lực cần thực hành |
|---|---|---|
| Buyer/Procurement | PR, PO, supplier, theo dõi nhận hàng | Tạo và quản lý đơn mua, xử lý ngoại lệ |
| Warehouse Receiver | Nhận hàng, putaway, chuyển kho | Kiểm tra lượng, lot, location và trạng thái |
| Warehouse Picker/Dispatcher | Pick, pack, ship, return | Xử lý task, kiểm soát lượng và truy xuất |
| AP Clerk | Nhập invoice, matching, xử lý hold | Ghi nhận đúng và không tự phê duyệt |
| AP Approver | Duyệt invoice và ngoại lệ | Kiểm tra bằng chứng và hạn mức |
| Sales/Order Management | Sales order, pricing, credit hold | Quản lý đơn, giá và hạn mức |
| AR/Cash Application | Billing, receipt, allocation | Theo dõi công nợ và phân bổ tiền |
| Treasury | Payment proposal và bank reconciliation | Kiểm soát người thụ hưởng và thanh toán |
| GL Accountant | Journal, close, reconciliation | Ghi sổ và đối chiếu |
| Manager | Dashboard, phê duyệt, KPI | Ra quyết định theo phạm vi |
| Auditor/Control | Tra cứu lịch sử và bằng chứng | Kiểm tra, truy vết và xác minh kiểm soát |
| Master Data Steward | Customer, supplier, item, bank data | Quản trị dữ liệu chủ và thay đổi |

### 4.2. Chuyển công việc thành learning objective

Ví dụ với AP Clerk:
- Tìm đúng supplier và invoice.
- Kiểm tra tham chiếu PO/receipt.
- Nhập invoice theo đúng legal entity, currency và ngày.
- Xem kết quả matching.
- Xử lý hold theo quy trình.
- Không tự approve invoice do mình nhập.
- Tra cứu trạng thái và liên hệ đúng owner.

Learning objective phải quan sát được. “Hiểu AP” quá rộng; “tạo invoice 3-way match và xác định lý do hold khi số lượng vượt receipt” có thể đánh giá được.

### 4.3. Phân tầng năng lực

Có thể chia:
- Awareness: hiểu khái niệm, vai trò và trách nhiệm.
- Guided practice: thực hiện với hướng dẫn từng bước.
- Independent practice: tự hoàn thành kịch bản.
- Exception handling: xử lý ngoại lệ và biết khi nào cần escalation.
- Operational readiness: thực hiện đúng trong điều kiện công việc, theo dõi và bàn giao.

Không cấp quyền làm việc độc lập chỉ vì người học đã tham dự lớp. Nên dựa trên kết quả thực hành và xác nhận của quản lý.

## 5. Thiết kế bộ dữ liệu sát công việc

### 5.1. Cấu trúc dữ liệu nền

Một dataset đào tạo ERP có thể gồm các nhóm:

| Nhóm | Ví dụ đối tượng | Quan hệ cần bảo đảm |
|---|---|---|
| Organization | Legal entity, branch, department, warehouse | Có phạm vi sở hữu và hạch toán |
| Business Partner | Customer, supplier, ship-to, bill-to | Có mã, trạng thái, payment term và scope |
| Product/Item | Item, group, UOM, lot/serial | Có đơn vị và quy tắc tồn |
| Finance | Chart of accounts, cost center, currency | Mapping hợp lệ theo pháp nhân |
| Procurement | PR, PO, approval | PO tham chiếu PR và supplier |
| Inventory | GR, transfer, pick, issue, return | Giao dịch tham chiếu item/location/lot |
| Sales | SO, delivery, invoice, credit memo | Chứng từ nối đúng order/delivery |
| Receivables/Payables | Open item, receipt, payment | Phân bổ và clearing có quan hệ |
| Workflow | Approval task, hold, rejection | Đúng actor, role và trạng thái |
| Reporting | KPI, snapshot, report filters | Đối soát được với nguồn |

### 5.2. Dữ liệu phải có quan hệ đầu-cuối

Ví dụ bộ dữ liệu P2P:
- Supplier SUP-TR-01.
- Item ITEM-TR-01, UOM EA.
- Warehouse WH-TR-01.
- PR-TR-001: 100 EA.
- PO-TR-001: 100 EA, đơn giá 100.000 VND.
- GR-TR-001: nhận 60 EA.
- GR-TR-002: nhận 40 EA.
- INV-TR-001: invoice 60 EA.
- INV-TR-002: invoice 40 EA.
- Payment proposal PAY-TR-001: 10.000.000 VND.
- Bank simulator response: settled hoặc rejected theo nhánh bài tập.

Người học có thể thực hiện một phần quy trình và thấy tác động sang AP, tồn kho và báo cáo. Nếu mục tiêu là matching, cần có nhánh invoice 61 EA để người học nhận biết mismatch.

### 5.3. Bộ dữ liệu O2C

Ví dụ:
- Customer CUS-TR-01 có credit limit 20.000.000.
- Sales order SO-TR-001 trị giá 18.000.000.
- Delivery DEL-TR-001 giao 60%.
- Delivery DEL-TR-002 giao phần còn lại.
- Invoice AR-TR-001 tham chiếu hai delivery.
- Credit memo CM-TR-001 cho hàng trả.
- Receipt RC-TR-001 thu một phần.
- Report AR aging thể hiện open amount.

Bộ dữ liệu cần có cả đơn trong hạn mức và đơn vượt hạn mức để người học hiểu credit check.

### 5.4. Tạo nhiều trạng thái có chủ đích

Dataset nên có các trạng thái:
- Draft.
- Submitted.
- Pending approval.
- Approved.
- Rejected.
- On hold.
- Partially received.
- Partially delivered.
- Matched.
- Posted.
- Partially paid.
- Cleared.
- Cancelled/closed.

Mỗi trạng thái cần có ý nghĩa và cách chuyển hợp lệ. Không tạo record bằng cách sửa database để ép trạng thái nếu bài học nhằm kiểm tra workflow thực tế. Nếu cần seed trạng thái sẵn, dùng cơ chế seed được phê duyệt và ghi rõ dữ liệu được tạo trước.

### 5.5. Trường hợp biên và dữ liệu âm tính

Có thể tạo:
- Supplier trùng mã đăng ký.
- Item thiếu UOM conversion.
- Customer bị block.
- PO vượt hạn mức.
- Receipt thiếu hoặc thừa.
- Invoice vượt lượng nhận.
- Payment proposal trùng reference.
- Lot hết hạn.
- Stock bị quality hold.
- User thuộc pháp nhân khác.
- Journal vào kỳ đã khóa.
- Interface payload thiếu trường bắt buộc.

Các record này giúp người học kiểm tra validation và biết khi nào dừng. Cần gắn nhãn dataset hoặc scenario để giảng viên biết record nào dành cho bài tập nào.

## 6. Dùng dữ liệu tổng hợp, mask và quản lý dữ liệu nhạy cảm

### 6.1. Synthetic data

Synthetic data là dữ liệu được tạo để phục vụ kiểm thử/đào tạo, không phải dữ liệu giao dịch thật của khách hàng, nhân viên hoặc nhà cung cấp.

Ưu điểm:
- Có thể tạo đủ trường hợp biên.
- Không sao chép thông tin định danh thật.
- Có thể reset và tái lập.
- Dễ kiểm soát quan hệ và giá trị.
- Có thể tạo volume theo mục tiêu đào tạo.

Dữ liệu tổng hợp vẫn cần hợp lý về định dạng, quy tắc nghiệp vụ và quan hệ tham chiếu. Ví dụ mã số thuế giả phải được nhận diện là test value và không được dùng để phát hành hóa đơn thật.

### 6.2. Masking/tokenization

Nếu cần dùng một bản sao dữ liệu để tái hiện volume hoặc cấu trúc:
- Chỉ lấy trường cần thiết.
- Mask tên, địa chỉ, email, điện thoại và mã định danh.
- Tokenize các khóa cần giữ liên kết.
- Thay số tài khoản và thông tin thanh toán.
- Xóa credential, token, cookie và secret.
- Đánh giá dữ liệu tự do trong ghi chú/đính kèm vì có thể chứa thông tin nhạy cảm.
- Kiểm tra dữ liệu sau mask không thể suy ra cá nhân hoặc tổ chức thật ngoài mức được phê duyệt.

Masking cần bảo toàn quan hệ khi bài học yêu cầu join dữ liệu, nhưng không được làm lộ danh tính. Không mặc định rằng thay tên là đủ; địa chỉ, số hợp đồng, nội dung ghi chú và file đính kèm cũng có thể định danh.

### 6.3. Quy tắc sử dụng dữ liệu

- Không đưa production extract vào training tenant khi chưa có phê duyệt và biện pháp bảo vệ.
- Không dùng thông tin tài khoản ngân hàng thật.
- Không dùng dữ liệu payroll thật để đào tạo đại trà.
- Không lưu thông tin cá nhân trong slide hoặc screenshot nếu không cần.
- Có owner phê duyệt dataset.
- Ghi nguồn, mục đích, thời hạn lưu và người được truy cập.
- Xóa/refresh dữ liệu theo lịch.
- Có audit khi tải/export dataset.

## 7. Thiết kế role và phạm vi quyền cho người học

### 7.1. Tài khoản theo vai trò

Mỗi học viên nên có user riêng hoặc tài khoản đào tạo được quản lý theo quy định. Tránh cả lớp dùng chung admin vì:
- Không truy được ai thực hiện thao tác.
- Không mô phỏng được maker-checker.
- Không kiểm tra được phạm vi tổ chức.
- Không đánh giá được quyền và trách nhiệm.
- Khó reset và điều tra khi dữ liệu bị thay đổi.

Có thể cấp role:
- BUYER-TRAINEE.
- WH-RECEIVER-TRAINEE.
- AP-CLERK-TRAINEE.
- AP-APPROVER-TRAINEE.
- SALES-TRAINEE.
- AR-TRAINEE.
- TREASURY-TRAINEE.
- GL-TRAINEE.
- AUDITOR-READONLY.

Tên role là ví dụ; phải map với role thật trong thiết kế được duyệt.

### 7.2. Tách maker và checker

Bài tập cần ít nhất hai user khi quy trình yêu cầu độc lập:
- Buyer tạo PO; Manager Approver duyệt.
- AP Clerk nhập invoice; AP Approver duyệt.
- Treasury Operator tạo payment; Treasury Approver release.
- Master Data Maker đề nghị thay đổi; Data Steward/Approver xác minh.
- Warehouse Clerk tạo adjustment; Supervisor duyệt.

Không mô phỏng SoD bằng cách cho một user chuyển qua hai tài khoản admin không có audit. Cần test bằng danh tính riêng và log riêng.

### 7.3. Phạm vi tổ chức

Tạo ít nhất hai pháp nhân hoặc hai đơn vị/kho trong dataset để thực hành:
- User E1 xem chứng từ E1.
- User E1 không xem hoặc sửa chứng từ E2 nếu policy cấm.
- Warehouse user chỉ thao tác kho được cấp.
- Sales user chỉ xem sales org trong phạm vi.
- Auditor read-only có quyền tra cứu theo phạm vi được phê duyệt.

Bài tập phải thử cả đường UI, report/export và API nếu mục tiêu bao gồm server-side security.

### 7.4. Quản lý vòng đời tài khoản

- Cấp tài khoản theo danh sách lớp.
- Gán role và expiry date.
- Xác nhận MFA/SSO theo chính sách.
- Thu hồi quyền sau khóa học.
- Reset password theo quy trình bảo mật.
- Không ghi password vào danh sách lớp hoặc tài liệu.
- Review tài khoản còn hoạt động trước khi refresh môi trường.

## 8. Cô lập tích hợp và hệ thống bên ngoài

Training environment thường cần mô phỏng các hệ thống ngoài để người học luyện luồng đầy đủ mà không tạo giao dịch thật.

### 8.1. Các thành phần có thể mô phỏng

| Hệ thống | Cách mô phỏng | Nội dung cần học |
|---|---|---|
| Bank | Bank simulator/mock statement | Payment submitted, accepted, rejected, settled |
| E-invoice | Test endpoint hoặc document simulator | Phát hành, từ chối, điều chỉnh, thay thế |
| WMS/3PL | Interface simulator hoặc test tenant | Receipt, pick, ship, return, event delay |
| CRM/e-commerce | Mock API/test tenant | Customer/order sync, duplicate, retry |
| Email/SMS | Mail sink hoặc notification sandbox | Notification và template |
| Tax service | Test environment được nhà cung cấp hỗ trợ | Mapping và validation giả lập |
| Identity | Training IdP hoặc test group | SSO, role và scope |

### 8.2. Trạng thái tích hợp cần có

- Success.
- Business rejection.
- Technical failure.
- Timeout trước khi target xử lý.
- Timeout sau khi target đã commit.
- Duplicate message.
- Delayed response.
- Out-of-order event.
- Partial processing.
- Retry exhausted/dead-letter.

Mỗi trạng thái cần expected result và cách reset. Với tình huống timeout sau commit, người học phải tra cứu target trước khi retry để tránh duplicate.

### 8.3. Chặn side effect ra ngoài

- Dùng endpoint allowlist.
- Chặn route production.
- Thay recipient bằng mail sink.
- Dùng bank simulator và beneficiary giả.
- Dùng số hóa đơn/mã thuế test.
- Tắt hoặc giới hạn webhook bên ngoài.
- Cấu hình banner “TRAINING – NOT FOR REAL TRANSACTIONS”.
- Giám sát outbound connection.
- Có kill switch cho batch hoặc connector nếu phát hiện gửi nhầm.

Không dựa vào việc người học “nhớ không bấm nút thật”. Cô lập phải được thực thi ở cấu hình và network.

## 9. Seed data, snapshot, refresh và reset

### 9.1. Seed data

Seed data là dữ liệu nền được nạp trước để người học bắt đầu từ một trạng thái xác định.

Một gói seed có thể gồm:
- Organization/legal entity.
- User/role.
- Supplier/customer.
- Item/UOM.
- Warehouse/location.
- Chart of accounts/cost center.
- Approval matrix.
- Opening balance hoặc stock baseline.
- Chứng từ nền theo scenario.

Seed phải có version và checksum/manifest hoặc cách xác nhận nội dung đã nạp. Không nạp thủ công không kiểm soát mỗi lớp.

### 9.2. Snapshot

Snapshot tạo mốc dữ liệu có thể dùng để quay lại baseline. Cần xác định:
- Thành phần nằm trong snapshot.
- Database và file store.
- Queue và scheduler state.
- Workflow/task đang mở.
- User và role.
- Configuration/version.
- External simulator state.
- Thời điểm tạo.
- Cách restore và thời gian dự kiến.

Nếu snapshot chỉ có database nhưng thiếu queue hoặc file attachment, môi trường sau restore có thể không nhất quán.

### 9.3. Refresh

Refresh là cập nhật hoặc tái tạo môi trường/dữ liệu. Cần:
- Thông báo lịch.
- Dừng lớp đang chạy.
- Export/giữ lại kết quả học tập cần lưu.
- Kiểm tra người dùng và quyền.
- Nạp cấu hình và seed version.
- Kiểm tra tích hợp giả lập.
- Smoke test.
- Mở môi trường và thông báo.

Không refresh giữa lúc học viên đang làm bài nếu chưa có kế hoạch lưu tiến độ hoặc tạo lại execution.

### 9.4. Reset

Reset có thể ở các mức:
- Reset một bài tập.
- Reset một user.
- Reset một nhóm/lớp.
- Reset toàn tenant.
- Reset simulator/interface.
- Reset dữ liệu và workflow liên quan.

Reset phải có quyền, log và xác nhận. Tránh xóa dữ liệu của nhóm khác dùng chung tenant. Với môi trường dùng chung, ưu tiên dataset riêng theo lớp hoặc theo học viên.

### 9.5. Idempotent reset

Chạy reset nhiều lần phải đưa môi trường về cùng baseline, không tạo thêm supplier, customer, item, user hoặc chứng từ trùng. Cần kiểm tra:
- Source key/seed key.
- Record count.
- Opening balance.
- Queue state.
- Approval task.
- Notification.
- Reservation.
- Stock quantity.
- Open AR/AP.
- Log và report snapshot nếu có liên quan.

## 10. Tổ chức bài tập theo vai trò và quy trình

### 10.1. Bài tập nhập môn

Mục tiêu:
- Đăng nhập và nhận biết workspace.
- Tìm đối tác và mặt hàng.
- Xem trạng thái chứng từ.
- Lọc danh sách và mở chi tiết.
- Tạo draft theo hướng dẫn.
- Lưu và tìm lại chứng từ.

Tiêu chí:
- Đúng user/role.
- Đúng pháp nhân/kho.
- Không nhập sai dữ liệu bắt buộc.
- Biết phân biệt draft/submitted/approved/posted.

### 10.2. Bài tập theo vai trò

| Vai trò | Bài tập | Kết quả cần đạt |
|---|---|---|
| Buyer | Tạo PR/PO và theo dõi approval | PO đúng supplier/item/quantity/price |
| Approver | Review PO vượt hạn mức | Quyết định có lý do và audit |
| Warehouse | Nhận một phần, putaway và xử lý discrepancy | Stock theo location/lot đúng |
| AP Clerk | Nhập invoice và matching | Invoice đúng, mismatch bị hold |
| AP Approver | Duyệt invoice của người khác | Maker-checker được thực thi |
| Sales | Tạo SO và xử lý credit hold | Không tự bypass hạn mức |
| AR | Lập invoice, credit memo và receipt | Open balance đúng |
| Treasury | Payment proposal và reconciliation simulator | Không duplicate, beneficiary đúng |
| GL | Journal và close checklist | Kỳ, tài khoản và đối chiếu đúng |
| Auditor | Truy vết chứng từ và log | Read-only, đủ bằng chứng |

### 10.3. Bài tập liên phòng ban P2P

Luồng:
1. Buyer tạo PR.
2. Manager duyệt PR/PO.
3. Warehouse nhận hàng 60 chiếc.
4. AP Clerk nhập invoice 60 chiếc.
5. Hệ thống matching và ghi nhận AP.
6. Warehouse nhận 40 chiếc còn lại.
7. AP nhập invoice phần còn lại.
8. AP Approver duyệt độc lập.
9. Treasury tạo payment proposal.
10. Treasury Approver duyệt.
11. Bank simulator trả kết quả.
12. Finance đối chiếu AP, stock và GL.

Người học phải giải thích tác động:
- PO open quantity.
- Inventory on hand.
- AP open item.
- Payment status.
- GR/IR hoặc tài khoản tạm theo thiết kế.
- Audit history.

### 10.4. Bài tập liên phòng ban O2C

Luồng:
1. Sales tạo SO.
2. Credit control kiểm tra exposure.
3. Manager quyết định release nếu cần.
4. Warehouse reserve/pick/ship.
5. Billing tạo invoice.
6. AR theo dõi open item.
7. Customer trả một phần.
8. Cash application phân bổ receipt.
9. Finance đối chiếu AR/GL.
10. Manager xem aging và doanh thu.

Tình huống ngoại lệ:
- Credit limit bị vượt.
- Thiếu tồn khả dụng.
- Giao hàng một phần.
- Hàng trả và credit memo.
- Receipt không có reference.
- User khác pháp nhân truy cập.

### 10.5. Bài tập xử lý lỗi và phục hồi

Người học cần thực hành:
- Invoice mismatch.
- Supplier bị hold.
- Interface timeout.
- Duplicate message.
- Queue dead-letter.
- Kỳ kế toán đóng.
- Payment chưa rõ trạng thái.
- Tồn kho âm bị chặn.
- Report refresh trễ.
- User không đủ quyền.

Mục tiêu không phải tự sửa mọi lỗi. Người học phải nhận diện, giữ bằng chứng, không lặp thao tác gây duplicate và chuyển đúng owner.

## 11. Thiết kế bài học và hướng dẫn thực hành

### 11.1. Cấu trúc một lesson

Một lesson nên có:
- Mục tiêu và phạm vi.
- Kiến thức nền cần biết.
- Vai trò và quyền cần dùng.
- Điều kiện trước khi thực hành.
- Dataset và mã chứng từ.
- Các bước thực hiện.
- Expected result.
- Những lỗi có thể gặp.
- Cách xác minh và thu evidence.
- Câu hỏi tự kiểm tra.
- Tiêu chí hoàn thành.
- Cách reset.

### 11.2. Hướng dẫn theo hai mức

- Guided mode: cung cấp bước và gợi ý cho người mới.
- Independent mode: chỉ cung cấp mục tiêu, dữ liệu và tiêu chí; người học tự chọn cách thao tác.

Không đưa đáp án ngay cạnh bài tập độc lập nếu mục tiêu là đánh giá. Có thể đặt phần tự đối chiếu ở cuối hoặc mở sau khi hoàn thành.

### 11.3. Screenshot và video

Tài liệu trực quan cần:
- Dùng đúng phiên bản giao diện.
- Che dữ liệu nhạy cảm.
- Ghi môi trường training.
- Chỉ ra trường hoặc trạng thái cần chú ý.
- Không dùng ảnh từ production nếu chưa được phép.
- Có ngày/version và owner cập nhật.
- Cảnh báo nếu menu hoặc label khác giữa phiên bản.

Video cần chia theo tác vụ ngắn, có caption và liên kết đến bài tập. Không thay thế thực hành bằng video nếu mục tiêu là chứng minh người học có thể thao tác.

### 11.4. Trợ giúp trong lúc thực hành

Cung cấp:
- Glossary thuật ngữ.
- FAQ và lỗi phổ biến.
- Hướng dẫn tìm chứng từ.
- Sơ đồ escalation.
- Kênh hỗ trợ.
- Thời gian hỗ trợ.
- Mã bài tập để helpdesk tìm đúng dữ liệu.
- Cách báo lỗi mà không gửi secret hoặc dữ liệu nhạy cảm.

## 12. Đánh giá năng lực và xác nhận hoàn thành

### 12.1. Đánh giá theo kết quả

Có thể dùng rubric:

| Tiêu chí | 0 – Chưa đạt | 1 – Cần hỗ trợ | 2 – Đạt độc lập |
|---|---|---|---|
| Chọn đúng quy trình | Chọn sai | Đúng sau gợi ý | Đúng ngay |
| Dữ liệu đầu vào | Sai/thiếu trường trọng yếu | Sửa sau nhắc | Đúng và tự kiểm tra |
| Quyền/phê duyệt | Bypass hoặc không hiểu | Thực hiện đúng khi hướng dẫn | Tuân thủ độc lập |
| Kết quả chứng từ | Không hoàn thành | Hoàn thành với hỗ trợ | Hoàn thành đúng |
| Ngoại lệ | Bỏ qua hoặc retry bừa | Escalate sau nhắc | Dừng đúng, giữ evidence, chuyển owner |
| Đối soát | Không kiểm tra | Kiểm tra một phần | Đối chiếu đầy đủ theo tiêu chí |
| Giải thích tác động | Không giải thích | Nêu được một phần | Giải thích được downstream effect |

Có thể yêu cầu mức tối thiểu cho các tiêu chí trọng yếu như quyền, thanh toán và dữ liệu; không lấy điểm trung bình cao để bù cho hành vi vi phạm kiểm soát.

### 12.2. Đánh giá theo vai trò

Người học cần hoàn thành các tác vụ phù hợp role. Auditor không cần tạo payment; Treasury không cần thay đổi supplier bank master. Bài đánh giá phải phản ánh trách nhiệm và quyền thực tế.

### 12.3. Chứng nhận và tái đào tạo

- Ghi khóa học, module, phiên bản và ngày hoàn thành.
- Ghi kết quả theo learning objective.
- Xác định hiệu lực nếu policy yêu cầu.
- Tái đào tạo khi quy trình, giao diện, role hoặc control thay đổi đáng kể.
- Bổ sung coaching nếu người học mắc lỗi lặp lại.
- Không lưu mật khẩu hoặc dữ liệu cá nhân không cần thiết trong chứng nhận.

## 13. Quản trị cấu hình và khác biệt môi trường

### 13.1. Configuration baseline

Training tenant cần baseline:
- ERP release/build.
- Configuration/transport version.
- Workflow rules.
- Role/SoD matrix.
- Master data seed version.
- Report/KPI version.
- Interface mapping version.
- Language/timezone/currency.
- Job schedule.
- Feature flags.

Mỗi lớp phải biết đang học trên phiên bản nào. Khi production thay đổi, training owner đánh giá tác động và quyết định cập nhật.

### 13.2. Ghi nhận sai khác với production

Một difference register có thể gồm:
- Difference ID.
- Thành phần.
- Training behavior.
- Production behavior.
- Lý do.
- Rủi ro nếu người học nhầm.
- Tài liệu/lesson cần cập nhật.
- Owner.
- Ngày review.

Ví dụ, training dùng bank simulator trả kết quả tức thời, trong khi production cần thời gian xử lý của ngân hàng. Người học phải được thông báo về khác biệt này.

### 13.3. Quản lý thay đổi

Khi thay đổi menu, trường, workflow, role, report hoặc integration:
- Đánh giá bài tập bị ảnh hưởng.
- Cập nhật screenshot/video.
- Cập nhật dataset và expected result.
- Kiểm tra quyền và reset.
- Chạy smoke test.
- Ghi phiên bản tài liệu.
- Thông báo giảng viên và người học.

Không cập nhật giao diện mà để tài liệu cũ hướng dẫn người học bấm vào menu đã đổi hoặc dùng trường không còn tồn tại.

## 14. Vận hành và hỗ trợ môi trường thực hành

### 14.1. Trách nhiệm vận hành

| Vai trò | Trách nhiệm |
|---|---|
| Training environment owner | Chịu trách nhiệm dịch vụ và lịch sử dụng |
| ERP application admin | Quản lý tenant, cấu hình và release |
| Data steward | Duy trì seed data và chất lượng dữ liệu |
| IAM/security owner | Cấp/thu hồi role, review quyền |
| Integration owner | Duy trì simulator và interface test |
| Trainer | Chuẩn bị lớp, hướng dẫn và đánh giá |
| Helpdesk | Tiếp nhận sự cố và hướng dẫn |
| Process owner | Xác nhận nội dung nghiệp vụ và thay đổi |
| Document owner | Cập nhật lesson, video, FAQ và version |

### 14.2. Monitoring

Theo dõi:
- Availability.
- Login/authentication failure.
- Response time.
- Database/storage capacity.
- Background job và queue.
- Interface simulator health.
- Error rate.
- Số lượng user đồng thời.
- Reset/refresh job.
- Expiry của certificate và account.
- Outbound connection bất thường.

Môi trường cần có cảnh báo và người nhận cụ thể. Một training tenant không ai theo dõi có thể bị đầy storage hoặc queue lỗi ngay trước buổi học.

### 14.3. Support model

Xác định:
- Kênh hỗ trợ.
- Giờ hỗ trợ.
- Severity và SLA.
- Thông tin cần gửi khi báo lỗi.
- Cách giữ evidence.
- Khi nào reset.
- Khi nào chuyển ERP support/vendor.
- Khi nào dừng lớp vì lỗi môi trường.
- Cách thông báo trạng thái cho giảng viên và học viên.

### 14.4. Lịch bảo trì và refresh

Lập lịch:
- Trước mỗi khóa học.
- Sau mỗi nhóm thực hành.
- Sau thay đổi release/configuration.
- Khi phát hiện dữ liệu sai hoặc bị nhiễm.
- Theo chu kỳ bảo mật và backup.
- Theo thời hạn tài khoản và dữ liệu.

Không refresh khi đang có bài kiểm tra chưa lưu kết quả. Cần thông báo trước và có bản sao kết quả học tập cần giữ.

## 15. Rủi ro và lỗi thường gặp

### 15.1. Dùng dữ liệu production trực tiếp

Rủi ro: lộ thông tin, gửi nhầm thông báo, tạo giao dịch thật và vi phạm policy. Cách xử lý: synthetic data hoặc masking được phê duyệt, cô lập kết nối và kiểm tra outbound.

### 15.2. Mọi học viên dùng chung admin

Rủi ro: không truy vết được, không học maker-checker và không kiểm tra role. Cách xử lý: user riêng/role theo vai trò, quyền tối thiểu và audit.

### 15.3. Dữ liệu không liên kết

Rủi ro: không thể chạy P2P/O2C đầu-cuối; người học tưởng hệ thống lỗi. Cách xử lý: seed data có foreign key/business reference và reconciliation trước lớp.

### 15.4. Training khác production mà không nói rõ

Rủi ro: người dùng học sai cách làm. Cách xử lý: difference register, nhắc rõ trong lesson và tái xác nhận sau release.

### 15.5. Reset không đầy đủ

Rủi ro: tồn, công nợ, reservation hoặc queue còn từ lớp trước. Cách xử lý: reset toàn bộ thành phần liên quan, chạy baseline reconciliation.

### 15.6. Không có dữ liệu ngoại lệ

Rủi ro: người học chỉ biết happy path và xử lý sai khi gặp hold/lỗi. Cách xử lý: scenario âm tính, biên và ngoại lệ có hướng dẫn escalation.

### 15.7. Tích hợp gửi ra ngoài

Rủi ro: email, payment, hóa đơn hoặc webhook thật được phát hành. Cách xử lý: allowlist, simulator, mail sink, network isolation và kill switch.

### 15.8. Tài liệu lỗi thời

Rủi ro: screenshot/menu/expected result không khớp release. Cách xử lý: versioning, owner, review cadence và smoke test sau thay đổi.

## 16. Quy trình triển khai môi trường thực hành

~~~mermaid
flowchart TD
    A["Phân tích nhóm người học và công việc"] --> B["Xác định mục tiêu và scenario"]
    B --> C["Thiết kế environment architecture"]
    C --> D["Thiết kế role, data và integration isolation"]
    D --> E["Tạo seed data và snapshot baseline"]
    E --> F["Cấu hình tenant và simulator"]
    F --> G["Smoke test, security và reconciliation"]
    G --> H{"Môi trường sẵn sàng?"}
    H -- "Không" --> I["Sửa lỗi, reset và kiểm tra lại"]
    I --> G
    H -- "Có" --> J["Tổ chức guided/independent practice"]
    J --> K["Đánh giá năng lực và thu phản hồi"]
    K --> L["Reset, cập nhật và cải tiến"]
~~~

### 16.1. Các bước triển khai

1. Khảo sát nhóm người học và công việc thực tế.
2. Xác định learning objective theo role.
3. Chọn scenario và ngoại lệ cần thực hành.
4. Thiết kế môi trường, dependency và mức cô lập.
5. Xây role matrix và tài khoản học tập.
6. Thiết kế dataset tổng hợp, seed và reset.
7. Cấu hình integration simulator và outbound controls.
8. Tạo lesson, exercise, expected result và rubric.
9. Kiểm tra baseline, security, reconciliation và performance.
10. Chạy pilot với một nhóm key user.
11. Đánh giá lỗi, thời gian, mức khó và phản hồi.
12. Phát hành môi trường và tài liệu theo version.
13. Theo dõi, refresh, hỗ trợ và cải tiến.

### 16.2. Tiêu chí sẵn sàng trước khóa học

- Tenant đúng version.
- User và role được cấp.
- Seed data được nạp và đối soát.
- Workflow hoạt động.
- Simulator có trạng thái cần dùng.
- Không có route tới production.
- Batch và notification được cô lập.
- Snapshot/reset đã kiểm tra.
- Tài liệu khớp giao diện.
- Trainer có runbook và escalation path.
- Người học biết môi trường chỉ dùng cho đào tạo.

## 17. Ví dụ blueprint môi trường thực hành ERP

### 17.1. Cấu hình giả định

Doanh nghiệp mô phỏng An Phú có:
- Hai pháp nhân: AP01 và AP02.
- Hai kho: WH01 và WH02.
- Một nhóm mua hàng và một nhóm bán hàng.
- Nhà cung cấp SUP-TR-01 và khách hàng CUS-TR-01.
- Mặt hàng ITEM-TR-01, UOM EA.
- Currency VND.
- Bank simulator và WMS simulator.
- Training tenant riêng.

### 17.2. Bộ dữ liệu P2P

| Đối tượng | Dữ liệu seed | Mục đích |
|---|---|---|
| SUP-TR-01 | Active, payment term 30 ngày | Luồng chuẩn |
| SUP-TR-02 | Pending verification | Bài tập master data |
| ITEM-TR-01 | 100.000 VND/EA | Luồng mua hàng |
| WH01 | Legal entity AP01 | Nhận hàng |
| PR-TR-001 | 100 EA | Tạo PO |
| PO-TR-001 | 100 EA × 100.000 | Mua hàng |
| GR-TR-001 | 60 EA | Nhận một phần |
| GR-TR-002 | 40 EA | Nhận phần còn lại |
| INV-TR-001 | 60 EA | Matching |
| INV-TR-002 | 40 EA | Matching |
| INV-TR-003 | 61 EA | Mismatch branch |
| PAY-TR-001 | 10.000.000 VND | Payment simulator |

### 17.3. Bộ dữ liệu O2C

| Đối tượng | Dữ liệu seed | Mục đích |
|---|---|---|
| CUS-TR-01 | Credit limit 20 triệu | Luồng chuẩn |
| CUS-TR-02 | Credit hold | Ngoại lệ |
| SO-TR-001 | 75 EA | Sales order |
| DEL-TR-001 | 50 EA | Giao một phần |
| DEL-TR-002 | 25 EA | Giao phần còn lại |
| AR-TR-001 | 12 triệu | Billing |
| CM-TR-001 | 800 nghìn | Return/credit |
| RC-TR-001 | 8 triệu | Partial receipt |

### 17.4. Bộ dữ liệu role

- U-BUYER-01: tạo PR/PO, không approve.
- U-PO-APP-01: duyệt PO theo scope.
- U-WH-01: nhận/xuất tại WH01.
- U-AP-CLERK-01: nhập invoice, không approve.
- U-AP-APP-01: duyệt invoice do người khác tạo.
- U-TREASURY-01: tạo payment proposal, không release.
- U-TREASURY-APP-01: duyệt/release.
- U-AUDIT-01: read-only.
- U-AP02-01: chỉ xem dữ liệu AP02.

### 17.5. Kiểm tra baseline trước lớp

- PR/PO/GR/Invoice liên kết đúng.
- Tổng receipt là 100 EA.
- Open PO là 0 sau hai lần nhận.
- INV-TR-003 61 EA chưa được post.
- Stock theo WH01/WH02 khớp seed.
- Payment simulator không có transaction thật.
- AP Clerk không tự approve.
- User AP02 không xem chứng từ AP01.
- Report AP aging khớp open items.
- Reset đưa toàn bộ dataset về đúng trạng thái ban đầu.

Đây là blueprint minh họa. Mã, giá trị, role và cấu hình thực tế phải được điều chỉnh theo quy trình và thiết kế ERP của doanh nghiệp.

## 18. Mẫu cấu hình dataset và bài tập

### 18.1. Dataset manifest

~~~yaml
dataset_id: ERP-TRAINING-BASE-01
dataset_version: 1.0
purpose: P2P and O2C role-based practice
environment: TRAINING
currency: VND
timezone: Asia/Ho_Chi_Minh
organizations:
  - AP01
  - AP02
warehouses:
  - WH01
  - WH02
synthetic_data_only: true
external_connections:
  bank: simulator
  wms: simulator
  email: mail_sink
reset_profile: ERP-TRAINING-RESET-01
baseline_checks:
  - master_data_references_valid
  - document_links_valid
  - stock_balances_reconciled
  - open_items_reconciled
  - role_scope_verified
  - outbound_routes_isolated
status: draft
~~~

### 18.2. Bài tập AP Clerk

~~~yaml
exercise_id: TR-AP-01
role: AP_CLERK
objective: Enter and match a supplier invoice
preconditions:
  - Supplier SUP-TR-01 is active
  - PO-TR-001 exists for 100 EA
  - GR-TR-001 exists for 60 EA
tasks:
  - Find PO-TR-001
  - Enter invoice for 60 EA
  - Run matching
  - Review invoice status
expected:
  - Invoice references PO-TR-001 and GR-TR-001
  - Matching result is accepted
  - AP open item is created once
  - AP Clerk cannot approve own invoice
evidence:
  - invoice_id
  - matching_result
  - workflow_history
  - AP_open_item
  - authorization_denial
reset_profile: RESET-AP-TR-01
status: draft
~~~

Các mẫu trên là mô tả thiết kế để xây dựng dataset và exercise, không phải file cấu hình có thể import trực tiếp vào mọi ERP.

## 19. Đánh giá hiệu quả môi trường thực hành

### 19.1. Chỉ số vận hành môi trường

- Availability trong giờ học.
- Tỷ lệ login thành công.
- Thời gian phản hồi.
- Tỷ lệ seed/reset thành công.
- Số lỗi môi trường theo lớp.
- Số lần simulator lỗi.
- Số lần phát hiện route outbound sai.
- Tỷ lệ tài khoản được thu hồi đúng hạn.
- Số sai lệch baseline sau reset.

### 19.2. Chỉ số học tập

- Completion rate theo role.
- First-time-right rate.
- Tỷ lệ đạt rubric.
- Thời gian hoàn thành task.
- Tỷ lệ xử lý đúng ngoại lệ.
- Tỷ lệ vi phạm kiểm soát trong bài tập.
- Số lần cần trainer can thiệp.
- Tỷ lệ lỗi lặp lại sau đào tạo.
- Mức độ tự tin của người học và đánh giá của quản lý.

### 19.3. Diễn giải chỉ số

Nếu tỷ lệ hoàn thành thấp, nguyên nhân có thể là:
- Mục tiêu học chưa rõ.
- Dataset sai hoặc thiếu.
- Role không đủ quyền.
- Môi trường chậm.
- Hướng dẫn không khớp release.
- Kịch bản quá khó so với kiến thức nền.
- Quy trình thiết kế chưa hợp lý.

Không quy mọi lỗi cho người học. Phân tích cả environment, data, training content và process design.

## 20. Checklist nghiệm thu môi trường thực hành

1. **Purpose:** môi trường có mục tiêu và nhóm người học rõ?
2. **Scope:** module, pháp nhân, quy trình và vai trò được xác định?
3. **Similarity:** cấu hình, workflow và trạng thái phản ánh công việc?
4. **Difference:** sai khác với production có register và hướng dẫn?
5. **Isolation:** không thể gửi giao dịch thật ra production?
6. **Data privacy:** dataset synthetic/masked được phê duyệt?
7. **Data quality:** master và transaction links nhất quán?
8. **Coverage:** có happy path, partial, hold, rejection và edge case?
9. **Roles:** tài khoản riêng, quyền tối thiểu và maker-checker?
10. **Organization scope:** pháp nhân, kho và sales org được kiểm tra?
11. **Integration:** simulator có success, reject, timeout, retry và duplicate?
12. **Seed:** manifest/version và baseline rõ?
13. **Reset:** reset được lặp lại, không để lại queue/reservation/open item?
14. **Snapshot:** gồm database, file, workflow và simulator state cần thiết?
15. **Training content:** lesson, screenshot và exercise đúng release?
16. **Assessment:** rubric đo được năng lực theo role?
17. **Monitoring:** có health check và alert?
18. **Support:** có owner, helpdesk và escalation?
19. **Security:** account expiry, audit, secret và outbound control?
20. **Handover:** runbook, dataset, reset, difference register và owner được bàn giao?

## Ghi nhớ

Môi trường thực hành sát công việc phải tái hiện được quy trình, dữ liệu có quan hệ, vai trò, trạng thái, kiểm soát và ngoại lệ. Training, UAT, sandbox và production có mục đích khác nhau; không dùng chung dữ liệu và bằng chứng một cách tùy tiện. Dùng dữ liệu tổng hợp hoặc dữ liệu đã được xử lý theo policy, cô lập tích hợp và side effect ra bên ngoài. Mỗi dataset có manifest, version, baseline và cách reset lặp lại. Bài tập cần theo vai trò và quy trình đầu-cuối, có expected result, evidence và rubric đánh giá. Môi trường phải được theo dõi, hỗ trợ, cập nhật theo release và bàn giao cùng runbook. Chỉ đưa vào đào tạo khi dữ liệu, quyền, tích hợp, bảo mật và khả năng reset đã được xác minh.
