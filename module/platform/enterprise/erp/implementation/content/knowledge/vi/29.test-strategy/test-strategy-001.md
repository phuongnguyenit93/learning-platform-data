# Phân tầng kiểm thử cấu hình, tích hợp, đầu cuối và UAT

## 1. Mục tiêu và bối cảnh triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, chiến lược kiểm thử xác định cách dự án chứng minh hệ thống ERP được cấu hình đúng, trao đổi dữ liệu chính xác, hỗ trợ quy trình liên phòng ban từ đầu đến cuối và đáp ứng nhu cầu sử dụng thực tế. Kiểm thử không phải một đợt chạy test ở cuối dự án; đây là hoạt động xuyên suốt từ thiết kế, cấu hình, phát triển tích hợp, migration, rehearsal, cutover đến hỗ trợ sau go-live.

ERP có nhiều lớp phụ thuộc. Một cấu hình sai về pháp nhân hoặc kỳ kế toán có thể làm hỏng nhiều quy trình. Một API trả HTTP 200 vẫn có thể chuyển sai đơn vị hoặc thiếu dữ liệu. Một test kỹ thuật đạt chưa chứng minh người dùng có thể hoàn thành nghiệp vụ theo chính sách doanh nghiệp. Vì vậy, dự án cần phân tầng kiểm thử và xác định rõ mục tiêu, chủ sở hữu, dữ liệu, môi trường, bằng chứng và tiêu chí qua từng tầng.

Bài này tập trung vào bốn tầng chính:

- **Kiểm thử cấu hình (configuration testing):** xác minh thiết lập ERP và quy tắc nghiệp vụ.
- **Kiểm thử tích hợp (integration testing):** xác minh trao đổi giữa ERP và module/hệ thống khác.
- **Kiểm thử đầu cuối (end-to-end testing):** xác minh một quy trình nghiệp vụ xuyên suốt qua nhiều vai trò và hệ thống.
- **Kiểm thử chấp nhận người dùng (UAT):** để đại diện nghiệp vụ xác nhận hệ thống phù hợp với cách doanh nghiệp cần vận hành.

Sau bài này, người học có thể xây dựng test strategy, phân bổ trách nhiệm, lập traceability, chuẩn bị dữ liệu/môi trường, xác định entry/exit criteria và báo cáo mức sẵn sàng nghiệm thu.

## 2. Các tầng kiểm thử và mục tiêu khác nhau

### 2.1. Kiểm thử cấu hình

Kiểm tra các thiết lập quyết định cách ERP xử lý dữ liệu và giao dịch:

- Cấu trúc pháp nhân, nhà máy, kho, đơn vị kinh doanh và tổ chức mua/bán.
- Chart of accounts, ledger, fiscal calendar và posting period.
- Document type, number range, posting rule và account determination.
- Thuế, tiền tệ, tỷ giá, đơn vị tính và phương pháp định giá.
- Workflow, hạn mức phê duyệt, điều kiện release và kiểm soát SoD.
- Master data rule, status, field control và validation.

Mục tiêu là chứng minh mỗi thiết lập tạo ra hành vi đúng trong phạm vi đã thiết kế.

### 2.2. Kiểm thử tích hợp

Kiểm tra việc trao đổi dữ liệu và xử lý giữa các thành phần:

- ERP module với module khác.
- ERP với WMS, CRM, HR/payroll, ngân hàng hoặc hệ thống hóa đơn.
- API, message broker, file/SFTP, event, webhook và batch.
- Mapping, transformation, authentication, retry, error handling và reconciliation.

Mục tiêu là chứng minh dữ liệu đi đúng nguồn/đích, đúng contract, không mất hoặc nhân đôi và có thể truy vết.

### 2.3. Kiểm thử đầu cuối

Kiểm tra một kịch bản nghiệp vụ hoàn chỉnh từ trigger ban đầu đến kết quả cuối, thường đi qua nhiều module, hệ thống, vai trò và bút toán.

Ví dụ Procure-to-Pay (P2P): tạo yêu cầu mua → duyệt → tạo PO → nhận hàng → nhận hóa đơn → đối chiếu → ghi sổ → thanh toán → đối soát ngân hàng.

Mục tiêu là xác nhận các bước liên kết với nhau, trạng thái và số liệu cuối cùng nhất quán.

### 2.4. UAT

UAT do người dùng/đại diện nghiệp vụ thực hiện hoặc xác nhận theo kịch bản được thống nhất. UAT trả lời câu hỏi: hệ thống có hỗ trợ đúng công việc, chính sách, ngoại lệ, báo cáo và kiểm soát mà doanh nghiệp cần không?

UAT có thể dùng lại kịch bản E2E nhưng cần có tiêu chí nghiệp vụ và người dùng chịu trách nhiệm ký xác nhận. UAT không nên chỉ là đội kỹ thuật trình diễn một luồng thành công.

### 2.5. Các tầng hỗ trợ khác

Unit/component test, regression, performance, security, migration validation, disaster recovery và operational readiness có thể được đặt trong chiến lược tổng thể. Chúng bổ trợ bốn tầng chính và cần được gán rõ phạm vi, người chịu trách nhiệm, thời điểm chạy và tiêu chí đạt.

## 3. Nguyên tắc xây dựng test strategy

### 3.1. Bắt đầu từ rủi ro nghiệp vụ

Ưu tiên kiểm thử dựa trên:

- Ảnh hưởng tài chính, kế toán, thuế và nghĩa vụ pháp lý.
- Ảnh hưởng tới hoạt động kho, sản xuất, mua hàng, bán hàng và dịch vụ.
- Số lượng người dùng, pháp nhân, giao dịch và hệ thống phụ thuộc.
- Mức độ nhạy cảm của dữ liệu và rủi ro phân quyền.
- Mức độ phức tạp của cấu hình/tích hợp và lịch sử lỗi.
- Khả năng phát hiện, khôi phục và tác động nếu lỗi lọt production.

Không phân bổ effort chỉ theo số lượng màn hình hoặc số lượng test case. Một quy tắc ghi sổ hoặc tính giá vốn có thể cần nhiều kiểm thử hơn một màn hình tra cứu ít rủi ro.

### 3.2. Kiểm thử sớm và theo lớp

Lỗi cấu hình hoặc contract nên được phát hiện trước khi chạy E2E/UAT. Khi một lớp thấp chưa ổn định, các tầng trên sẽ liên tục thất bại vì cùng một nguyên nhân và tạo ra nhiều defect trùng lặp.

### 3.3. Có cả đường thành công và đường lỗi

Mỗi quy trình quan trọng cần kiểm tra:

- Dữ liệu hợp lệ và thao tác được phép.
- Dữ liệu thiếu, sai định dạng, ngoài hạn mức hoặc ngoài phạm vi.
- Người dùng sai vai trò hoặc sai đơn vị.
- Tích hợp timeout, duplicate, mất kết nối hoặc phản hồi không hợp lệ.
- Giao dịch bị từ chối, hủy, đảo hoặc xử lý lại.

### 3.4. Một kết quả phải có bằng chứng

Không đánh dấu PASS chỉ vì người kiểm thử thấy màn hình thành công. Cần có expected/actual, dữ liệu đầu vào/đầu ra, trạng thái, log, chứng từ và đối soát phù hợp.

### 3.5. Có thể lặp lại

Test case cần ghi rõ điều kiện ban đầu, dữ liệu, bước chạy, kết quả mong đợi, môi trường và phiên bản cấu hình. Nếu không thể tái lập, dự án khó xác định lỗi hồi quy hoặc chứng minh đã sửa.

## 4. Xác định phạm vi, yêu cầu và độ bao phủ

### 4.1. Đầu vào của chiến lược

Thu thập:

- Business requirements, process design và fit-gap decisions.
- Solution architecture, module design và interface catalogue.
- Configuration workbook và danh mục master data.
- Data migration strategy, mapping và reconciliation rules.
- Role matrix, SoD rules và approval matrix.
- Reporting requirements, controls và acceptance criteria.
- Cutover plan, release plan và vận hành mục tiêu.

### 4.2. Chuyển yêu cầu thành đối tượng kiểm thử

Với mỗi yêu cầu, xác định:

1. Quy trình hoặc control cần chứng minh.
2. Cấu hình, module, interface hoặc report liên quan.
3. Vai trò và phạm vi tổ chức tham gia.
4. Dữ liệu đầu vào và kết quả kỳ vọng.
5. Tầng kiểm thử phù hợp.
6. Người chịu trách nhiệm và bằng chứng nghiệm thu.

### 4.3. Phân loại độ bao phủ

| Chiều bao phủ | Ví dụ |
|---|---|
| Process | P2P, Order-to-Cash, Record-to-Report, Inventory, Hire-to-Retire. |
| Module | FI, CO, MM, SD, PP, WM/EWM, HR hoặc module tương ứng. |
| Configuration | Company code, tax, posting period, workflow, valuation. |
| Interface | ERP–WMS, ERP–bank, ERP–CRM, ERP–HR. |
| Role | Requester, buyer, approver, warehouse user, accountant. |
| Organization | Pháp nhân, plant, kho, cost center, sales/purchasing org. |
| Data | Master, transaction, open item, balance, history. |
| Exception | Rejection, reversal, retry, duplicate, missing reference. |

Coverage không chỉ là số test case đã viết. Cần chứng minh mỗi yêu cầu trọng yếu có test, mỗi test có kết quả và mọi defect nghiêm trọng có quyết định xử lý.

## 5. Kiểm thử cấu hình ERP

### 5.1. Nhóm cấu hình tổ chức

Kiểm tra:

- Quan hệ giữa pháp nhân, company code, business unit và ledger.
- Plant, storage location, warehouse và vị trí.
- Purchasing organization/group và sales organization/channel.
- Cost center, profit center, controlling area và phân cấp.
- Quan hệ liên công ty và giao dịch nội bộ nếu nằm trong phạm vi.

Test cả giá trị hợp lệ và trường hợp gán sai đơn vị. Một giao dịch có thể hợp lệ về định dạng nhưng sai pháp nhân hoặc cost center.

### 5.2. Nhóm cấu hình tài chính

- Chart of accounts, account determination và posting key/rule.
- Fiscal year, posting period, document type và number range.
- Currency, exchange rate type, decimal precision và rounding.
- Tax code, tax procedure và điều kiện áp dụng.
- Payment term, payment method, bank account và payment approval.
- Ledger, valuation class và mapping subledger–GL.

Kiểm tra bút toán sinh ra, kỳ ghi sổ, tài khoản Nợ/Có, tiền tệ và khả năng đối chiếu.

### 5.3. Nhóm cấu hình vận hành

- UoM và conversion factor.
- Material/item type, status và field selection.
- MRP, production version, BOM, routing và work center nếu có.
- Inventory status, movement type, valuation và costing.
- Workflow, threshold, substitution và escalation.
- Validation, duplicate check, mandatory field và default value.

### 5.4. Ví dụ test cấu hình

| ID | Cấu hình | Test | Kết quả mong đợi |
|---|---|---|---|
| CFG-01 | Posting period | Post chứng từ trong kỳ mở. | Ghi sổ thành công đúng kỳ. |
| CFG-02 | Posting period | Post chứng từ vào kỳ đã khóa. | Bị từ chối theo policy. |
| CFG-03 | Account determination | Nhận hàng theo movement hợp lệ. | Tài khoản tồn/đối ứng đúng thiết kế. |
| CFG-04 | Tax | Tạo hóa đơn với tax code hợp lệ. | Thuế và tài khoản được tính đúng. |
| CFG-05 | UoM | Chuyển thùng sang đơn vị cơ sở. | Quy đổi đúng hệ số và precision. |
| CFG-06 | Approval limit | Duyệt giao dịch dưới/trên hạn mức. | Đúng cấp phê duyệt hoặc escalation. |
| CFG-07 | Organizational scope | Tạo chứng từ cho đơn vị ngoài quyền. | Bị từ chối. |

## 6. Kiểm thử tích hợp

### 6.1. Phạm vi

Với mỗi interface, xác định:

- Producer/consumer và hướng dữ liệu.
- Business event hoặc trigger.
- Endpoint, protocol, authentication và environment.
- Message/API/file schema và version.
- Mapping, transformation, code list và reference data.
- Timeout, retry, idempotency, ordering và error handling.
- Monitoring, alert, reconciliation và owner hai đầu.

### 6.2. Các lớp kiểm tra

1. Connectivity và authentication.
2. Contract/schema compatibility.
3. Field mapping và transformation.
4. Required field, reference và validation.
5. Positive/negative response.
6. Timeout, retry, duplicate, replay và ordering.
7. Reconciliation số message/bản ghi và trạng thái nghiệp vụ.
8. Bảo mật, phân quyền và cách ly môi trường.

### 6.3. Ví dụ ERP–WMS

ERP gửi yêu cầu xuất kho tới WMS. WMS phản hồi xác nhận và gửi callback:

- Kiểm tra đúng endpoint/tenant và API version.
- Kiểm tra item, plant, warehouse, quantity và UoM.
- Kiểm tra callback mang đúng transaction/correlation ID.
- Thử mã kho không tồn tại hoặc số lượng vượt khả dụng.
- Thử timeout và gửi lại cùng request.
- Xác nhận không tạo hai lệnh xuất cho một business request.
- Đối soát trạng thái ERP với WMS và số lượng tồn sau xử lý.

HTTP 200 chỉ xác nhận tầng giao tiếp. Kết quả tích hợp chỉ đạt khi payload, mapping, trạng thái và side effect đúng.

## 7. Kiểm thử đầu cuối theo quy trình nghiệp vụ

### 7.1. Chọn kịch bản E2E

Chọn quy trình có ý nghĩa đầu-cuối, bao gồm các vai trò và hệ thống phụ thuộc. Mỗi kịch bản phải có trigger, điểm kết thúc, trạng thái, chứng từ và số liệu đối chiếu.

Ví dụ:

- **Procure-to-Pay:** yêu cầu mua đến thanh toán nhà cung cấp.
- **Order-to-Cash:** đơn bán đến thu tiền và đối soát công nợ.
- **Record-to-Report:** giao dịch nguồn đến sổ cái, closing và báo cáo.
- **Plan-to-Produce:** kế hoạch, cấp phát nguyên liệu, sản xuất và nhập thành phẩm.
- **Hire-to-Retire:** tuyển dụng, điều chuyển, chấm công, lương và nghỉ việc.
- **Inventory lifecycle:** nhận, lưu, chuyển, xuất, kiểm kê và định giá tồn.

### 7.2. Cấu trúc kịch bản

| Thành phần | Nội dung |
|---|---|
| Trigger | Sự kiện bắt đầu quy trình. |
| Preconditions | Master data, role, kỳ, cấu hình và tồn đầu kỳ. |
| Actors | Các vai trò thực hiện từng bước. |
| Steps | Chuỗi thao tác và interface được gọi. |
| Expected states | Trạng thái chứng từ sau mỗi bước. |
| Expected postings | Bút toán, công nợ, tồn kho hoặc số dư dự kiến. |
| Exceptions | Các nhánh từ chối, sửa, hủy, đảo hoặc retry. |
| End condition | Điều kiện quy trình hoàn tất. |
| Reconciliation | Đối chiếu số lượng, giá trị và chứng từ giữa các hệ thống. |

### 7.3. Không chỉ chạy happy path

Với mỗi E2E quan trọng, cần ít nhất một nhánh ngoại lệ thực tế: PO vượt hạn mức, hàng nhận thiếu, hóa đơn lệch PO/GR, khách hàng vượt hạn mức tín dụng, kỳ đã khóa, thiếu master data hoặc giao dịch tích hợp bị gửi lại.

## 8. UAT — kiểm thử chấp nhận người dùng

### 8.1. Mục đích và chủ sở hữu

UAT xác nhận giải pháp phù hợp với quy trình, chính sách và nhu cầu vận hành. Process owner chịu trách nhiệm về tiêu chí nghiệp vụ; key user thực hiện kịch bản; QA/test lead hỗ trợ phương pháp và quản lý kết quả; đội triển khai xử lý defect.

### 8.2. Xây dựng kịch bản UAT

Kịch bản UAT nên viết theo ngôn ngữ nghiệp vụ:

- Tình huống và mục tiêu công việc.
- Vai trò người dùng.
- Điều kiện đầu vào.
- Dữ liệu được chuẩn bị.
- Các bước thực hiện.
- Kết quả mong đợi ở mức nghiệp vụ.
- Báo cáo/chứng từ cần kiểm tra.
- Tiêu chí pass/fail và người ký xác nhận.

Không yêu cầu người dùng UAT phải hiểu tên bảng kỹ thuật, API payload hoặc mã cấu hình để xác nhận một quy trình có đáp ứng công việc hay không.

### 8.3. UAT khác E2E như thế nào?

| Nội dung | E2E | UAT |
|---|---|---|
| Trọng tâm | Luồng hệ thống và tính nhất quán xuyên module/interface. | Khả năng đáp ứng công việc và chính sách nghiệp vụ. |
| Người thực hiện chính | QA, integration team, functional consultant và key user. | Business user/key user/process owner. |
| Kết quả | Trạng thái, dữ liệu, interface và posting đúng. | Người dùng xác nhận có thể vận hành và chấp nhận kết quả. |
| Ngoại lệ | Kỹ thuật, dữ liệu và quy trình. | Ngoại lệ nghiệp vụ, usability, báo cáo và kiểm soát thực tế. |
| Sign-off | Test lead/solution owner theo tiêu chí test. | Business/process owner có thẩm quyền. |

UAT có thể tái sử dụng dữ liệu và kịch bản E2E đã đạt, nhưng phải có bước xác nhận của nghiệp vụ và ghi nhận các gap còn lại.

### 8.4. Điều kiện UAT sign-off

- Các kịch bản critical/high đã chạy và đạt hoặc có exception được chấp thuận.
- Không còn defect nghiêm trọng ảnh hưởng quy trình trọng yếu.
- Người dùng đúng role và đúng phạm vi.
- Báo cáo, biểu mẫu, chứng từ và số liệu được kiểm tra.
- Đào tạo và tài liệu vận hành sẵn sàng theo phạm vi.
- Process owner chấp thuận các rủi ro còn lại và ký xác nhận.

## 9. Môi trường kiểm thử và quản lý test data

### 9.1. Môi trường

| Môi trường | Mục đích test | Kiểm soát |
|---|---|---|
| DEV | Unit/config smoke và thử nghiệm sớm. | Dữ liệu tổng hợp, mock hoặc sandbox. |
| SIT | Integration, contract và luồng liên module. | Interface riêng, dataset được quản lý, reset có kiểm soát. |
| UAT | Nghiệp vụ xác nhận. | Role người dùng, dữ liệu gần thực tế đã bảo vệ. |
| PRE-PROD | Diễn tập release/cutover và operational test. | Cấu hình gần PROD, tenant/dataset test riêng. |
| PROD | Smoke sau triển khai và giám sát có kiểm soát. | Chỉ test an toàn, được phê duyệt, tránh tạo giao dịch thật ngoài kế hoạch. |

Tên môi trường có thể khác giữa dự án. Cần environment matrix chỉ rõ ERP, hệ thống tích hợp, endpoint, tenant, credential và data scope tương ứng.

### 9.2. Test data

- Tạo dữ liệu đại diện cho case phổ biến, biên và ngoại lệ.
- Có liên kết giữa master data và transaction data.
- Dữ liệu phải phù hợp với pháp nhân, kỳ, tiền tệ và đơn vị tính.
- Dùng dữ liệu giả lập hoặc masking/anonymization theo policy.
- Kiểm soát ai tạo, ai sử dụng, thời gian tồn tại và cách reset.
- Không dùng lại cùng một ID nếu test cần kiểm tra uniqueness/idempotency.
- Ghi rõ baseline và expected result trước khi chạy.

### 9.3. Quản lý dữ liệu sau test

Xác định dữ liệu nào cần giữ làm bằng chứng, dữ liệu nào được reset và dữ liệu nào cần xóa theo policy. Với giao dịch có bút toán hoặc side effect, dùng quy trình reversal/cleanup được phê duyệt; không xóa trực tiếp để làm sạch kết quả.

## 10. Thiết kế test case và kỹ thuật kiểm thử

### 10.1. Các loại test

- Positive/negative.
- Boundary value và equivalence partition.
- Role/scope và SoD.
- Contract/schema.
- Reconciliation và financial control.
- Regression sau thay đổi.
- Performance/volume/concurrency.
- Security/privacy.
- Resilience/recovery và retry.
- Migration validation và cutover rehearsal.

### 10.2. Cấu trúc test case

~~~text
Test ID:
Requirement / Risk:
Test level:
Environment / Version:
Role / Organization scope:
Preconditions:
Test data:
Steps:
Expected result:
Actual result:
Evidence / Log / Correlation ID:
Status:
Defect ID:
Tester / Reviewer:
~~~

### 10.3. Expected result phải kiểm tra nhiều lớp

Với một giao dịch tài chính, expected result có thể gồm:

- Người dùng có/không có quyền thực hiện.
- Chứng từ được tạo đúng loại và đúng trạng thái.
- Tài khoản Nợ/Có, số tiền, tiền tệ và kỳ ghi sổ đúng.
- Interface gửi/nhận đúng dữ liệu.
- Công nợ, tồn kho hoặc số dư được cập nhật đúng.
- Báo cáo và audit trail phản ánh đúng giao dịch.

Không chỉ ghi expected result là “màn hình báo thành công”.

## 11. Ma trận truy vết và ví dụ phân tầng

### 11.1. Traceability matrix

| Requirement | Configuration | Integration | E2E | UAT | Evidence |
|---|---|---|---|---|---|
| Chỉ post vào kỳ mở | Posting period, role | Không bắt buộc nếu không có interface | Post invoice/journal | Kế toán xác nhận kỳ và thông báo | Config test, journal, log |
| Nhận hàng cập nhật tồn | Movement, UoM, warehouse | ERP–WMS message/API | PO→GR→invoice | Kho xác nhận nhận hàng | Message, stock ledger |
| Hóa đơn khớp PO/GR | Tolerance, tax, payment term | E-invoice/bank nếu có | PO→GR→Invoice→AP | AP xác nhận xử lý lệch | Invoice, match result |
| Chỉ đúng đơn vị xem dữ liệu | Role/scope | API authorization | Quy trình liên phòng ban | Manager xác nhận quyền | Access log, negative test |

Một requirement có thể cần nhiều tầng test. Không ép mọi yêu cầu vào một tầng duy nhất; hãy xác định nơi phát hiện lỗi sớm nhất và nơi chứng minh kết quả nghiệp vụ cuối.

### 11.2. Ví dụ phân tầng P2P

| Bước | Configuration test | Integration test | E2E test | UAT |
|---|---|---|---|---|
| Tạo requisition | Document type, approval rule | Catalog/interface nếu có | Khởi tạo yêu cầu | Requester tạo nhu cầu thực tế |
| Duyệt requisition/PO | Hạn mức, workflow, SoD | Notification/identity nếu có | Chuyển đúng approver | Manager xác nhận luồng duyệt |
| Nhận hàng | Movement type, UoM, warehouse | ERP–WMS receipt message | Tồn kho được cập nhật | Kho xác nhận số lượng/trạng thái |
| Nhập hóa đơn | Tax, tolerance, account mapping | E-invoice/API nếu có | Match PO–GR–Invoice | AP xử lý hóa đơn và ngoại lệ |
| Thanh toán | Payment method, bank, approval | Bank file/API | Payment, bank statement và clearing | Finance xác nhận thanh toán/đối soát |

## 12. Vai trò và quản trị kiểm thử

| Vai trò | Trách nhiệm |
|---|---|
| Project/Test Manager | Test strategy, lịch, nguồn lực, rủi ro, dashboard và gate. |
| Process Owner | Xác nhận yêu cầu, kịch bản nghiệp vụ, tiêu chí UAT và sign-off. |
| Functional Consultant | Thiết kế/cấu hình và test cấu hình, hỗ trợ phân tích defect. |
| Integration Lead | Interface inventory, contract, integration test và reconciliation. |
| Data Migration Lead | Test migration, mapping, data quality và đối soát. |
| QA/Test Analyst | Test design, execution, evidence, defect và regression. |
| Key User | Thực hiện UAT và xác nhận khả năng vận hành. |
| Security/IAM | Role, scope, SoD và security test. |
| Technical/Operations | Environment, deployment, monitoring, performance và recovery. |

Mỗi test case cần một người chịu trách nhiệm thực hiện và một người có thẩm quyền review/ký theo mức độ. Không để người cấu hình tự xác nhận toàn bộ kiểm soát trọng yếu mà không có review độc lập.

## 13. Lập kế hoạch, entry criteria và exit criteria

### 13.1. Kế hoạch theo đợt

Một chuỗi tham khảo:

1. Unit/component và configuration test.
2. SIT cho interface và tích hợp liên module.
3. E2E theo quy trình ưu tiên.
4. Regression sau khi sửa defect hoặc thay đổi cấu hình.
5. UAT theo vai trò và quy trình nghiệp vụ.
6. Performance/security/operational readiness theo rủi ro.
7. Cutover rehearsal và production smoke test.

Các hoạt động có thể chồng lấn theo wave, nhưng phải kiểm soát dependency và version. Không bắt đầu UAT trên một baseline liên tục thay đổi mà không thông báo người dùng.

### 13.2. Entry criteria

Trước khi bắt đầu một tầng test, cần:

- Scope và requirement đã được phê duyệt.
- Environment và version ổn định, có thể truy cập.
- Cấu hình/phát triển liên quan đã sẵn sàng.
- Test data và role đã được chuẩn bị.
- Interface dependency và endpoint sẵn sàng nếu cần.
- Test case, expected result và owner đã xác định.
- Defect blocker từ tầng trước đã được xử lý hoặc có quyết định.

### 13.3. Exit criteria

Tầng test chỉ kết thúc khi:

- Test trong scope đã chạy và có kết quả.
- Tỷ lệ đạt/không đạt và test chưa chạy được báo cáo.
- Defect được phân loại, có owner và quyết định.
- Critical/high defect đáp ứng ngưỡng đóng hoặc có exception được cấp có thẩm quyền chấp thuận.
- Regression liên quan đạt.
- Evidence và traceability được cập nhật.
- Owner tầng tiếp theo chấp nhận baseline.

Không đặt một tỷ lệ pass chung cho mọi dự án mà bỏ qua mức độ nghiêm trọng. Một lỗi duy nhất làm sai bút toán hoặc rò rỉ dữ liệu có thể chặn go-live dù 99% test khác đạt.

## 14. Quản lý defect và kiểm thử hồi quy

### 14.1. Vòng đời defect

~~~text
New
 |
 v
Triaged
 |
 +---- Duplicate / Not a defect / Deferred
 |
 v
Assigned
 |
 v
In Progress
 |
 v
Fixed / Ready for Retest
 |
 v
Retest
 |
 +---- Failed ----> Reopened
 |
 v
Closed
~~~

Defect cần có ID, môi trường, version, test ID, steps, expected/actual, severity, priority, evidence, owner, root cause và target fix version.

### 14.2. Severity và priority

- **Severity** phản ánh mức ảnh hưởng nếu lỗi tồn tại.
- **Priority** phản ánh thứ tự xử lý theo thời hạn, phụ thuộc và kế hoạch release.

Lỗi có thể ít gặp nhưng có severity cao, ví dụ sai tài khoản thanh toán hoặc cho phép truy cập dữ liệu ngoài scope. Không hạ severity chỉ vì khó tái hiện.

### 14.3. Regression

Sau khi sửa defect hoặc thay đổi cấu hình:

- Retest đúng test case đã fail.
- Chạy regression cho quy trình/module/interface bị ảnh hưởng.
- Kiểm tra các luồng liên quan có dùng chung master data, posting rule hoặc role.
- Lưu build/config version và kết quả trước/sau.

Không chỉ chạy lại một test đơn lẻ nếu thay đổi có thể ảnh hưởng nhiều quy trình.

## 15. Chỉ số và báo cáo chất lượng kiểm thử

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Requirement coverage | Tỷ lệ yêu cầu có test được liên kết. | Cần đo cả yêu cầu trọng yếu và ngoại lệ. |
| Execution rate | Tỷ lệ test đã chạy trên tổng test trong scope. | Test blocked không được coi là pass. |
| Pass rate | Tỷ lệ test pass trên số test đã chạy. | Xem cùng severity/coverage, không dùng một mình. |
| Defect density | Defect theo module/process/interface hoặc quy mô phù hợp. | Cần chuẩn hóa cách đếm. |
| Defect aging | Thời gian defect chưa đóng. | Làm rõ blocker tồn lâu. |
| Reopen rate | Tỷ lệ defect mở lại sau retest. | Phản ánh chất lượng sửa lỗi. |
| Escape defect | Lỗi phát hiện ở tầng sau hoặc sau go-live. | Dùng cải thiện tầng phát hiện sớm. |
| E2E completion | Tỷ lệ kịch bản quy trình hoàn tất và đối soát. | Cần tính cả ngoại lệ quan trọng. |
| UAT acceptance | Kịch bản/nghiệp vụ được process owner chấp nhận. | Ghi rõ điều kiện và exception. |
| Reconciliation result | Mức khớp số lượng, giá trị, message hoặc record. | Dùng tolerance được phê duyệt. |

Dashboard nên lọc theo wave, module, process, interface, pháp nhân, severity, owner và môi trường. Báo cáo gate cần nêu rõ rủi ro còn lại, test chưa chạy, defect mở và người chấp nhận.

## 16. Tự động hóa và kiểm thử thủ công

### 16.1. Nên tự động hóa

- Regression lặp lại có dữ liệu và expected result ổn định.
- API/contract/schema và validation.
- So sánh cấu hình giữa môi trường.
- Kiểm tra mapping, record count và reconciliation.
- Smoke test sau deployment.
- Kiểm tra quyền và negative access theo ma trận.
- Job kiểm tra log, queue backlog và interface health.

### 16.2. Cần người nghiệp vụ tham gia

- Đánh giá quy trình có phù hợp chính sách và thực tế không.
- Chấp nhận ngoại lệ, mức độ rủi ro và kiểm soát bù.
- Đánh giá usability, biểu mẫu, báo cáo và cách xử lý công việc.
- Xác nhận kết quả UAT và readiness.

Tự động hóa hỗ trợ thực thi và lặp lại; nó không tự thay thế phán đoán nghiệp vụ hoặc thẩm quyền ký nghiệm thu.

### 16.3. Kiểm soát bộ test tự động

Mỗi script cần owner, version, test data, environment, credential an toàn, log và tiêu chí pass/fail. Tránh để script tạo giao dịch thật trong PROD ngoài kế hoạch. Test flaky phải được điều tra, không bỏ qua kết quả fail để làm đẹp dashboard.

## 17. Ví dụ thực hành tổng hợp: chiến lược test cho P2P

**Bối cảnh giả định:** Doanh nghiệp triển khai P2P trên ERP, tích hợp WMS và ngân hàng. Mục tiêu là chứng minh yêu cầu mua được duyệt đúng, PO được gửi tới WMS/nhà cung cấp, nhận hàng cập nhật tồn, hóa đơn được đối chiếu và khoản thanh toán được ghi nhận/đối soát.

### 17.1. Phân tầng

| Tầng | Nội dung test | Bằng chứng |
|---|---|---|
| Configuration | Company code, purchasing org, approval limit, movement type, tax, payment term, account determination. | Config test, workflow log, journal. |
| Integration | ERP–WMS receipt, invoice interface, bank payment file/API và response. | Payload, correlation ID, response, reconciliation. |
| E2E | Requisition→approval→PO→GR→invoice→payment→bank clearing. | Chứng từ liên kết, stock/AP/GL và bank status. |
| UAT | Buyer, manager, warehouse, AP và Finance hoàn thành tình huống thực tế. | UAT script, expected/actual, business sign-off. |

### 17.2. Kịch bản và ngoại lệ

- PO trong hạn mức: duyệt theo đúng cấp.
- PO vượt hạn mức: chuyển cấp phê duyệt tiếp theo.
- Nhận thiếu hàng: tồn cập nhật theo lượng thực nhận, invoice match phản ánh chênh lệch.
- Invoice vượt tolerance: đưa vào exception/workflow, không tự thanh toán.
- Bank response timeout: retry/reconcile theo payment reference, không tạo lệnh chi thứ hai.
- User ngoài purchasing organization: không được tạo/sửa PO trong phạm vi không được cấp.

### 17.3. Tiêu chí đạt tổng thể

- Cấu hình đúng tổ chức, tài chính, workflow và quyền.
- Interface truyền đúng dữ liệu, có retry và không duplicate.
- E2E giữ liên kết giữa chứng từ và số liệu tồn/AP/GL.
- UAT được người dùng các bộ phận xác nhận.
- Các exception trọng yếu được xử lý hoặc chấp thuận theo governance.
- Có báo cáo, audit, defect closure và bằng chứng cutover readiness.

## 18. Sai lầm thường gặp và checklist nghiệm thu

### 18.1. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Dồn mọi kiểm thử vào cuối dự án. | Lỗi cấu hình/interface phát hiện muộn, khó sửa. | Kiểm thử theo tầng từ sớm. |
| Nhầm smoke test với integration test. | Chỉ biết endpoint phản hồi, không biết dữ liệu đúng. | Kiểm tra contract, mapping và side effect. |
| Chỉ chạy happy path. | Ngoại lệ nghiệp vụ và kiểm soát không được chứng minh. | Bổ sung negative, boundary và recovery. |
| Xem E2E là UAT. | Thiếu xác nhận của process owner và key user. | Có UAT script, business criteria và sign-off riêng. |
| Test trên môi trường/dữ liệu không ổn định. | Kết quả không lặp lại, defect khó tái hiện. | Quản lý version, environment và test data. |
| Đo pass rate mà bỏ qua severity. | Lỗi trọng yếu bị che bởi số lượng test lớn. | Báo cáo risk/critical defect và gate riêng. |
| Không chạy regression sau sửa lỗi. | Lỗi cũ quay lại hoặc phát sinh ở luồng khác. | Chạy regression theo impact analysis. |
| Không lưu bằng chứng. | Không chứng minh được nghiệm thu hoặc audit. | Gắn test ID, log, version và sign-off. |

### 18.2. Checklist test strategy

**Phạm vi và thiết kế**

- [ ] Yêu cầu, quy trình, rủi ro và acceptance criteria đã được xác định.
- [ ] Có traceability từ requirement đến test case và evidence.
- [ ] Bốn tầng configuration, integration, E2E và UAT có mục tiêu riêng.
- [ ] Có positive, negative, exception và recovery test cho quy trình trọng yếu.

**Môi trường và dữ liệu**

- [ ] Environment matrix, endpoint, tenant, version và owner được xác nhận.
- [ ] Test data có master/transaction liên kết, baseline và expected result.
- [ ] Dữ liệu nhạy cảm được bảo vệ; reset/cleanup có kiểm soát.
- [ ] Role, scope và service identity đã được chuẩn bị.

**Thực thi và quản trị**

- [ ] Entry/exit criteria và gate được thống nhất.
- [ ] Test owner, reviewer, process owner và defect owner rõ ràng.
- [ ] Defect có severity, priority, retest và regression.
- [ ] Dashboard phản ánh coverage, execution, defect và reconciliation.

**Nghiệm thu và bàn giao**

- [ ] Critical/high scenario đạt hoặc có exception được phê duyệt.
- [ ] UAT có business sign-off.
- [ ] Số liệu, chứng từ, interface và báo cáo được đối soát.
- [ ] Evidence, runbook, known issue và rủi ro còn lại được bàn giao.

**Kết quả cần đạt:** chiến lược kiểm thử ERP phải phân tầng rõ từ cấu hình đến tích hợp, đầu cuối và UAT; mỗi tầng có mục tiêu, dữ liệu, người chịu trách nhiệm và tiêu chí đạt riêng. Bằng chứng phải nối được yêu cầu với hành vi hệ thống và kết quả nghiệp vụ. Chỉ khi các rủi ro trọng yếu được kiểm tra, defect được xử lý hoặc chấp thuận và process owner xác nhận, dự án mới có cơ sở chuyển sang cutover và vận hành.
