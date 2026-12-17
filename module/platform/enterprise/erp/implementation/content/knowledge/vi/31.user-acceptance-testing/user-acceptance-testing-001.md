# UAT do nghiệp vụ sở hữu với kịch bản phản ánh công việc thực

## 1. Vì sao UAT phải do nghiệp vụ sở hữu?

User Acceptance Testing (UAT) là giai đoạn người dùng nghiệp vụ xác nhận giải pháp ERP có hỗ trợ công việc thực tế, đáp ứng yêu cầu đã thống nhất và đủ điều kiện đưa vào vận hành. UAT trả lời câu hỏi: người dùng có thể thực hiện đúng nhiệm vụ, theo đúng chính sách và kiểm soát của doanh nghiệp, với dữ liệu và vai trò thực tế hay không?

Một màn hình lưu được chứng từ hoặc một API trả kết quả thành công chưa chứng minh quy trình có thể vận hành. Nhân viên mua hàng có thể tạo PO nhưng không biết xử lý hàng nhận thiếu; kế toán có thể ghi nhận hóa đơn nhưng không đối chiếu được PO và phiếu nhận; quản lý có thể duyệt chứng từ nhưng không nhìn thấy đủ thông tin để quyết định; báo cáo có thể hiển thị số liệu nhưng không phản ánh đúng cut-off hoặc quyền xem của từng pháp nhân.

UAT cần được sở hữu bởi người chịu trách nhiệm cho quy trình và kết quả nghiệp vụ. Nhóm dự án, tư vấn, QA và IT hỗ trợ thiết kế môi trường, chuẩn bị dữ liệu, hướng dẫn test, phân tích lỗi và sửa giải pháp. Họ không thể thay người dùng nghiệp vụ quyết định rằng quy trình đã phù hợp hoặc ký nghiệm thu thay chủ quy trình.

Trong dịch vụ **ERP_IMPLEMENTATION**, UAT nối thiết kế quy trình To-Be với nghiệm thu, cutover và hỗ trợ vận hành. Kịch bản cần phản ánh công việc từ đầu đến cuối, bao gồm tình huống bình thường, ngoại lệ, phê duyệt, phân quyền, tích hợp và báo cáo. Kết quả phải có bằng chứng đủ để chủ quy trình đưa ra quyết định Go/No-Go.

### Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt UAT với SIT, kiểm thử hệ thống và kiểm thử hồi quy.
2. Xác định business owner, UAT lead, key user, tester và người hỗ trợ.
3. Chuyển yêu cầu nghiệp vụ và quy trình thực tế thành scenario có thể kiểm chứng.
4. Chuẩn bị môi trường, dữ liệu, vai trò và điều kiện đầu vào.
5. Viết expected result và acceptance criteria quan sát được.
6. Ghi nhận bằng chứng, phân loại defect, retest và regression.
7. Đánh giá mức độ bao phủ và rủi ro còn lại.
8. Tổ chức sign-off và bàn giao kết quả UAT sang cutover/hypercare.

## 2. UAT khác gì SIT và các loại kiểm thử khác?

Các cấp kiểm thử bổ sung cho nhau, nhưng có mục tiêu và người chịu trách nhiệm khác nhau.

| Loại kiểm thử | Mục tiêu chính | Người chịu trách nhiệm chính | Ví dụ |
| --- | --- | --- | --- |
| Unit/component test | Kiểm tra một thành phần hoặc logic nhỏ | Developer/configuration team | Công thức thuế tính đúng |
| System test | Kiểm tra chức năng trong phạm vi hệ thống | QA/test team | Tạo và ghi sổ hóa đơn |
| SIT | Kiểm tra tích hợp giữa các hệ thống/phân hệ | Integration/test lead | WMS gửi GR sang ERP và nhận phản hồi |
| Regression test | Xác nhận thay đổi không làm hỏng chức năng đã đạt | QA/test team cùng functional team | Sửa mapping không làm hỏng luồng AP khác |
| UAT | Xác nhận giải pháp đáp ứng công việc và kiểm soát nghiệp vụ | Business/process owner và người dùng được chỉ định | Nhân viên nhận hàng xử lý thiếu hàng, kế toán đối chiếu hóa đơn |
| Operational acceptance | Xác nhận đội vận hành có thể hỗ trợ dịch vụ | IT/service owner và business owner | Giám sát batch, backup, runbook và escalation |

SIT có thể chứng minh thông điệp đi từ WMS tới ERP đúng schema và không mất dữ liệu. UAT xác nhận nhân viên kho nhìn thấy đúng phiếu nhận, xử lý hàng thiếu hoặc QC Hold được, và kế toán có thể tiếp tục đối chiếu hóa đơn. Một luồng SIT đạt không tự động đồng nghĩa UAT đạt.

UAT cũng không phải buổi trình diễn sản phẩm. Người dùng phải tự thực hiện công việc bằng vai trò và dữ liệu đã chuẩn bị, ghi nhận kết quả và xác nhận mức phù hợp.

## 3. Nguyên tắc sở hữu UAT

### 3.1. Business owner quyết định chấp nhận

Business owner chịu trách nhiệm:

- Xác nhận mục tiêu và phạm vi UAT.
- Chọn quy trình, tình huống và mức độ ưu tiên.
- Chỉ định người dùng có năng lực thực hiện.
- Phê duyệt dữ liệu và điều kiện nghiệp vụ.
- Đánh giá defect theo tác động công việc.
- Chấp nhận hoặc từ chối kết quả theo tiêu chí đã thống nhất.
- Ký sign-off hoặc đề xuất No-Go.

### 3.2. Người dùng thực hiện công việc thật

Key user và end user cần thực hiện các nhiệm vụ đúng với vai trò của họ. Ví dụ:

- Nhân viên mua hàng tạo và sửa PO theo quyền.
- Nhân viên kho nhận hàng, ghi nhận thiếu/thừa và QC Hold.
- Kế toán AP đối chiếu PO–GR–Invoice và xử lý payment block.
- Quản lý duyệt chứng từ trong hạn mức được cấp.
- Kế toán GL kiểm tra posting, kỳ và báo cáo.

Không để một tư vấn viên đăng nhập bằng tài khoản quản trị rồi thao tác toàn bộ kịch bản thay người dùng.

### 3.3. Nhóm dự án hỗ trợ và bảo đảm tính kiểm thử

Nhóm dự án cần:

- Cung cấp môi trường và cấu hình đúng baseline UAT.
- Chuẩn bị dữ liệu test và reset có kiểm soát.
- Hướng dẫn cách ghi nhận kết quả và defect.
- Giải thích chức năng nhưng không dẫn dắt người dùng tới kết quả mong muốn.
- Phân tích nguyên nhân, sửa lỗi và cung cấp build/config mới.
- Bảo đảm test được chạy lại trên phiên bản xác định.

### 3.4. Độc lập giữa thực hiện và phê duyệt

Người thực hiện test có thể đề xuất kết quả Pass/Fail, nhưng người có thẩm quyền nghiệp vụ phải chấp nhận kết quả theo quy trình. Với quy trình tài chính hoặc kiểm soát trọng yếu, người tạo giao dịch không nên là người duy nhất xác nhận chính giao dịch đó đáp ứng kiểm soát.

## 4. Xác định phạm vi và mục tiêu UAT

Phạm vi UAT phải xuất phát từ quy trình, yêu cầu và rủi ro đã được duyệt. Không nên chọn test case chỉ vì dễ chạy hoặc có sẵn dữ liệu.

### 4.1. Các chiều xác định phạm vi

| Chiều | Câu hỏi cần trả lời |
| --- | --- |
| Business process | Quy trình nào cần người dùng xác nhận? |
| Organization | Pháp nhân, đơn vị, kho, nhà máy hoặc vùng nào thuộc phạm vi? |
| Role | Những vai trò nào thực hiện hoặc phê duyệt? |
| Data | Master data, opening balance và giao dịch nào cần có? |
| Integration | Hệ thống ngoài nào tham gia và điểm cuối nào phải xác nhận? |
| Reporting | Báo cáo/KPI nào là đầu ra của quy trình? |
| Control | Hạn mức, SoD, approval và audit nào phải kiểm chứng? |
| Exception | Tình huống lỗi, trả hàng, hủy, hold và xử lý lại nào cần test? |
| Volume/time | Khối lượng, cut-off và thời gian xử lý nào quan trọng? |

### 4.2. Traceability

Mỗi scenario nên liên kết được với:

1. Business requirement hoặc mục tiêu quy trình.
2. Quy trình To-Be và bước nghiệp vụ.
3. Role và quyền cần dùng.
4. Cấu hình/module/interface liên quan.
5. Test case và test data.
6. Expected result và acceptance criteria.
7. Bằng chứng, defect và sign-off.

Ma trận traceability giúp phát hiện yêu cầu chưa có test, test không có căn cứ hoặc thay đổi thiết kế chưa được kiểm chứng.

### 4.3. Ưu tiên theo rủi ro

Ưu tiên UAT cho:

- Giao dịch ảnh hưởng tiền, công nợ, thuế và sổ cái.
- Quy trình có phê duyệt hoặc phân tách nhiệm vụ.
- Tồn kho, giao nhận và sản xuất ảnh hưởng giao hàng.
- Tích hợp bên ngoài và xử lý bất đồng bộ.
- Quy trình có khối lượng lớn hoặc cut-off chặt.
- Thay đổi so với hệ thống cũ hoặc quy trình To-Be.
- Báo cáo được dùng để ra quyết định hoặc báo cáo pháp định.

Không nhất thiết mọi trường giao diện đều cần một test case riêng; cần bao phủ các rủi ro và quyết định nghiệp vụ.

## 5. Điều kiện sẵn sàng trước khi bắt đầu UAT

Không nên bắt đầu UAT chính thức khi môi trường, dữ liệu hoặc giải pháp còn thay đổi không kiểm soát. Những vấn đề này làm kết quả test khó lặp lại và khó kết luận.

### 5.1. Readiness checklist

- Phạm vi UAT, process owner và tester đã được phê duyệt.
- Thiết kế To-Be, yêu cầu và acceptance criteria đã được baseline.
- SIT cho các luồng trọng yếu đã đạt hoặc có ngoại lệ được chấp nhận rõ ràng.
- Defect Critical/Blocker ảnh hưởng khả năng test đã được xử lý.
- Môi trường UAT ổn định và đúng phiên bản cần nghiệm thu.
- Tích hợp, scheduler, email hoặc thiết bị liên quan sẵn sàng theo phạm vi.
- Master data và dữ liệu giao dịch đã được chuẩn bị.
- User role, approval matrix và quyền pháp nhân đã được kiểm tra.
- Test script, test evidence template và defect workflow sẵn sàng.
- Lịch test, hỗ trợ và thời gian phản hồi đã thống nhất.
- Có quy tắc reset dữ liệu và xử lý dữ liệu test.

### 5.2. Entry criteria

Entry criteria là điều kiện để một test cycle được bắt đầu. Ví dụ:

| Điều kiện | Bằng chứng |
| --- | --- |
| Scope và scenario đã duyệt | UAT plan/version |
| Môi trường đúng baseline | Environment/build/config record |
| Dữ liệu sẵn sàng | Data preparation checklist |
| Role đã cấp đúng | Access matrix và role validation |
| SIT trọng yếu đạt | SIT summary và open defect list |
| Người dùng sẵn sàng | Tester roster và lịch |
| Hỗ trợ đã bố trí | Contact/escalation list |

Nếu một điều kiện chưa đạt, UAT lead cần đánh giá tác động. Có thể chạy exploratory session hoặc test không phụ thuộc điều kiện đó, nhưng không được báo kết quả chính thức cho phạm vi chưa sẵn sàng.

## 6. Thiết kế kịch bản phản ánh công việc thực

Một scenario tốt mô tả mục tiêu công việc từ góc nhìn người dùng, không chỉ liệt kê thao tác trên màn hình.

### 6.1. Thành phần của scenario

- Tên scenario và ID.
- Mục tiêu nghiệp vụ.
- Vai trò tham gia.
- Điều kiện tiên quyết.
- Dữ liệu đầu vào.
- Sự kiện kích hoạt.
- Luồng chính.
- Nhánh ngoại lệ và quyết định.
- Kết quả ở từng phân hệ.
- Báo cáo hoặc chứng từ đầu ra.
- Acceptance criteria.

### 6.2. Từ quy trình đến test case

Ví dụ quy trình nhận hàng:

1. Kho nhận thông báo hàng tới từ nhà cung cấp.
2. Nhân viên kho tra PO và kiểm tra số lượng thực nhận.
3. Ghi nhận lô, vị trí và trạng thái chất lượng.
4. Nếu thiếu hàng, ghi nhận phần thiếu và số lượng còn mở.
5. Nếu hàng lỗi, đưa vào QC Hold theo quy trình.
6. ERP tạo goods receipt và cập nhật tồn.
7. AP đối chiếu hóa đơn với PO và GR.
8. Quản lý xử lý chênh lệch hoặc payment block.
9. Finance kiểm tra posting và tài khoản GR/IR.

Test case chỉ có bước “mở màn hình GR, nhập số lượng, bấm Save” sẽ không kiểm chứng được công việc liên phòng ban này.

### 6.3. Bao phủ luồng chính và ngoại lệ

Mỗi scenario trọng yếu nên cân nhắc:

- Happy path: giao dịch bình thường.
- Boundary: số lượng, giá trị, hạn mức hoặc ngày sát ngưỡng.
- Negative: thiếu trường, sai mã, sai quyền.
- Partial: giao/nhận/thanh toán một phần.
- Cancellation/reversal: hủy hoặc đảo theo quy trình.
- Retry/recovery: tích hợp lỗi và xử lý lại.
- Approval: duyệt, từ chối, ủy quyền và escalation.
- Cut-off: phát sinh trước/sau thời điểm chốt.
- Reporting: kết quả được phản ánh đúng trên báo cáo.

Không cần đưa mọi biến thể vào từng scenario; chọn biến thể có rủi ro và tác động nghiệp vụ.

## 7. Viết acceptance criteria có thể quan sát

Acceptance criteria phải mô tả điều kiện để business owner kết luận quy trình đạt. Tránh dùng câu chung như “hệ thống hoạt động tốt” hoặc “kết quả đúng”.

### 7.1. Cấu trúc

Một tiêu chí nên nêu:

- Đối tượng và phạm vi.
- Điều kiện trước khi thực hiện.
- Hành động hoặc sự kiện.
- Kết quả mong đợi.
- Sai số/tolerance nếu được phép.
- Bằng chứng cần lưu.

### 7.2. Ví dụ

Chưa đủ rõ:

“Nhận hàng thành công và tồn kho cập nhật đúng.”

Có thể kiểm chứng:

“Với PO đã duyệt có 100 EA, khi kho xác nhận nhận 90 EA và ghi nhận 10 EA còn thiếu, ERP tạo một GR cho 90 EA, giữ 10 EA còn mở theo đúng PO line, cập nhật tồn kho theo kho/lô/trạng thái đã chọn, tạo posting theo cấu hình, và không cho phép nhận trùng cùng một event ID.”

### 7.3. Tolerance

Tolerance phải được xác định theo chính sách. Có thể cho phép sai số làm tròn tiền tệ hoặc thời gian refresh trong giới hạn đã duyệt, nhưng không nên chấp nhận:

- Sai vendor/customer hoặc pháp nhân.
- Sai tài khoản nhận tiền.
- Sai trạng thái QC hoặc quyền phê duyệt.
- Duplicate financial posting.
- Thiếu giao dịch trọng yếu.
- Vượt quyền hoặc vi phạm SoD.

Không dùng một tỷ lệ Pass chung để che một lỗi trọng yếu ở quy trình tài chính hoặc an toàn dữ liệu.

## 8. Chuẩn bị dữ liệu UAT

Dữ liệu quyết định test có phản ánh thực tế hay không. Dữ liệu thiếu quan hệ, sai trạng thái hoặc không có lịch sử sẽ làm người dùng không thể thực hiện kịch bản.

### 8.1. Nhóm dữ liệu cần chuẩn bị

- Organization structure: company, plant, warehouse, cost center.
- Business partner: customer, supplier và thông tin thanh toán đã được phê duyệt.
- Product/material: UOM, tax, valuation, lot/serial nếu có.
- Finance master: GL account, currency, tax code, payment terms.
- Workflow: approval matrix, hạn mức và người thay thế.
- Opening data: số dư, open items và tồn kho theo phạm vi.
- Transaction data: PO, SO, invoice, GR, delivery và payment.

### 8.2. Data set theo scenario

| Dataset | Mục đích |
| --- | --- |
| UAT-BASE | Dữ liệu cơ bản cho luồng chính |
| UAT-EDGE | Giá trị biên, hạn mức và ngày sát cut-off |
| UAT-NEG | Dữ liệu thiếu/sai để kiểm tra validation |
| UAT-PARTIAL | Giao/nhận/thanh toán một phần |
| UAT-APPROVAL | Nhiều vai trò và cấp duyệt |
| UAT-INTEGRATION | Event/file/API và trạng thái phản hồi |

Mỗi dataset cần có owner, version, nguồn tạo, thời hạn sử dụng và quy tắc reset.

### 8.3. Dữ liệu nhạy cảm

Ưu tiên dữ liệu giả lập hoặc dữ liệu đã được masking. Nếu cần dùng bản sao dữ liệu thật, phải có phê duyệt, mục đích, giới hạn truy cập, masking và thời hạn lưu. Không đưa mật khẩu, số tài khoản thật hoặc dữ liệu cá nhân không cần thiết vào test script và ảnh chụp bằng chứng.

### 8.4. Tính nhất quán giữa các lần chạy

Test data phải có thể khôi phục hoặc tái tạo. Ghi rõ:

- Dataset ID/version.
- Snapshot hoặc seed reference.
- Trạng thái ban đầu.
- Giao dịch đã phát sinh trong lần chạy.
- Cách reset hoặc tạo dữ liệu mới.
- Các test case phụ thuộc cùng dữ liệu.

Không chạy lại test trên dữ liệu đã bị thay đổi mà không xác định trạng thái đầu vào.

## 9. Môi trường và cấu hình UAT

### 9.1. Environment baseline

Ghi nhận:

- Environment name và URL.
- ERP release/build.
- Configuration version.
- Interface endpoint và trạng thái.
- Batch/scheduler version.
- Report/semantic model version.
- Role/permission baseline.
- Dataset version và thời điểm refresh.

Khi có thay đổi cấu hình hoặc build giữa các cycle, cần thông báo và đánh giá test bị ảnh hưởng.

### 9.2. Tách biệt môi trường

UAT thường cần môi trường tách khỏi development, SIT và production để người dùng thực hiện giao dịch mà không ảnh hưởng dữ liệu thật. Quyền truy cập và kết nối phải được cấu hình đúng. Không dùng UAT để gửi thanh toán hoặc email thực tới đối tác.

### 9.3. Kiểm soát refresh/reset

Reset dữ liệu có thể làm mất bằng chứng hoặc kết quả test. Chỉ người được phân quyền mới được reset; cần thông báo, snapshot và ghi lại phạm vi. Không reset trong khi tester đang chạy kịch bản hoặc chưa export bằng chứng cần giữ.

## 10. Vai trò và phân công trong UAT

| Vai trò | Trách nhiệm |
| --- | --- |
| Business sponsor | Bảo trợ, giải quyết xung đột và quyết định chấp nhận cấp cao |
| Process owner | Chịu trách nhiệm quy trình và sign-off nghiệp vụ |
| UAT lead | Lập kế hoạch, điều phối, theo dõi tiến độ và coverage |
| Key user | Thiết kế/duyệt scenario, thực hiện test và hướng dẫn người dùng |
| End user/tester | Thực hiện công việc theo vai trò và ghi kết quả |
| Test manager/QA | Quản lý phương pháp, chất lượng test và báo cáo |
| Functional consultant | Hỗ trợ cấu hình, phân tích và sửa lỗi chức năng |
| Integration/technical team | Hỗ trợ interface, job, môi trường và log |
| Data owner/steward | Xác nhận dữ liệu, mapping và chất lượng |
| Security/role owner | Xác nhận quyền, SoD và audit |

Một người có thể kiêm nhiều vai trò ở tổ chức nhỏ, nhưng quyền quyết định và trách nhiệm ký phải được nêu rõ.

### 10.1. Người ký UAT

Người ký cần có thẩm quyền đối với quy trình hoặc kết quả được nghiệm thu. Tester xác nhận test case đã thực hiện và kết quả quan sát; process owner quyết định mức phù hợp nghiệp vụ; sponsor hoặc steering committee quyết định các ngoại lệ vượt thẩm quyền của owner.

Không yêu cầu mọi người dùng ký toàn bộ phạm vi. Mỗi sign-off phải gắn với quy trình, pháp nhân, phiên bản giải pháp và các ngoại lệ cụ thể.

## 11. Lập kế hoạch và lịch UAT

### 11.1. UAT plan

Kế hoạch nên có:

- Mục tiêu và phạm vi.
- In-scope/out-of-scope.
- Process owner, UAT lead và tester roster.
- Scenario/test case inventory.
- Entry/exit criteria.
- Môi trường, dữ liệu và role.
- Lịch test cycle và thời gian hỗ trợ.
- Defect severity/priority và SLA xử lý.
- Báo cáo tiến độ và escalation.
- Sign-off authority.

### 11.2. Các cycle tham khảo

| Cycle | Mục tiêu | Đầu ra |
| --- | --- | --- |
| Cycle 0 – Readiness | Kiểm tra môi trường, quyền, data và hướng dẫn | Readiness decision |
| Cycle 1 – Core process | Chạy luồng chính theo vai trò | Kết quả scenario và defect |
| Cycle 2 – Exception | Chạy partial, reject, return, hold và recovery | Kết quả ngoại lệ và retest |
| Cycle 3 – End-to-end | Chạy xuyên phòng ban, tích hợp và báo cáo | E2E evidence và reconciliation |
| Cycle 4 – Confirmation | Retest fix, regression và sign-off | UAT summary và decision |

Tên và số cycle tùy dự án. Không nhất thiết mỗi cycle là một lần reset toàn bộ dữ liệu.

### 11.3. Lịch và năng lực người dùng

UAT cần bố trí thời gian thực tế cho người dùng nghiệp vụ, tránh để tester chỉ có vài phút giữa công việc thường ngày. Cần dự phòng thời gian xử lý defect, retest, regression và xác nhận báo cáo.

## 12. Viết test script và ghi nhận kết quả

### 12.1. Mẫu test case

| Trường | Nội dung |
| --- | --- |
| Test ID | ID duy nhất |
| Scenario ID | Scenario cha |
| Requirement/process reference | Yêu cầu hoặc bước quy trình |
| Objective | Mục tiêu kiểm thử |
| Role | Vai trò thực hiện |
| Preconditions | Điều kiện trước |
| Test data | Dataset và record ID |
| Steps | Các bước nghiệp vụ |
| Expected result | Kết quả mong đợi |
| Acceptance criteria | Điều kiện Pass |
| Actual result | Kết quả quan sát |
| Evidence | Ảnh, ID chứng từ, log hoặc báo cáo |
| Status | Not Run/Pass/Fail/Blocked/Not Applicable |
| Tester/date | Người thực hiện và thời điểm |

### 12.2. Viết bước test

Mỗi bước cần đủ rõ để một người dùng có cùng vai trò có thể lặp lại. Tránh viết theo tọa độ màn hình hoặc chỉ dẫn kỹ thuật quá chi tiết nếu mục tiêu là kiểm tra quy trình. Ghi rõ dữ liệu cần chọn và hành động nghiệp vụ.

### 12.3. Actual result

Ghi những gì thực sự xảy ra, không chép expected result vào actual result. Nếu có khác biệt, nêu:

- Trạng thái/chứng từ thực tế.
- Số lượng, số tiền hoặc trường sai.
- Thông báo lỗi.
- Thời điểm và bước phát sinh.
- ID để nhóm hỗ trợ truy vết.

### 12.4. Status

| Status | Ý nghĩa |
| --- | --- |
| Not Run | Chưa thực hiện |
| In Progress | Đang thực hiện |
| Pass | Tất cả acceptance criteria đạt |
| Fail | Có ít nhất một tiêu chí không đạt |
| Blocked | Không thể tiếp tục do phụ thuộc hoặc lỗi khác |
| Not Applicable | Được loại khỏi phạm vi với lý do và phê duyệt |

Không đánh dấu Pass khi tester bỏ qua một bước hoặc không có bằng chứng cần thiết.

## 13. Bằng chứng UAT

Bằng chứng cho phép người khác kiểm tra lại kết quả mà không cần dựa vào lời kể của tester.

### 13.1. Các loại bằng chứng

- Test script có actual result và timestamp.
- ERP document ID và trạng thái.
- Approval/workflow history.
- Interface message ID, batch ID và kết quả xử lý.
- Báo cáo hoặc reconciliation output.
- Audit event khi kiểm tra quyền hoặc thao tác nhạy cảm.
- Ảnh chụp màn hình đã che dữ liệu nhạy cảm.
- Biên bản xác nhận của process owner.

### 13.2. Quy tắc lưu bằng chứng

- Gắn Test ID, Scenario ID, cycle và build/version.
- Ghi người tạo và thời điểm.
- Lưu trong nơi được phân quyền.
- Không chứa secret hoặc dữ liệu thật không cần thiết.
- Có thể truy lại target document và dữ liệu nguồn.
- Không chỉnh sửa ảnh/log để làm kết quả trông như Pass.

### 13.3. Bằng chứng cho test tích hợp

Với giao dịch xuyên hệ thống, lưu cả source key, correlation ID, message ID, target document ID và kết quả đối soát. Một ảnh chụp màn hình ở ERP không đủ chứng minh event nguồn không bị mất hoặc ghi trùng.

## 14. Quản lý defect trong UAT

Defect là khác biệt giữa kết quả thực tế và kết quả mong đợi đã được phê duyệt. Không phải mọi câu hỏi hoặc yêu cầu mới đều là defect.

### 14.1. Phân loại

| Loại | Ví dụ |
| --- | --- |
| Functional defect | ERP tính sai thuế hoặc không tạo được chứng từ hợp lệ |
| Configuration defect | Approval matrix hoặc posting rule sai |
| Data defect | Master data thiếu hoặc mapping sai |
| Integration defect | Message bị mất, trùng hoặc mapping sai |
| Security defect | Người dùng vượt quyền hoặc bị thiếu quyền cần thiết |
| Reporting defect | KPI, filter hoặc số liệu báo cáo sai |
| Usability issue | Luồng thao tác khó hiểu hoặc gây nhầm lẫn |
| Change request | Yêu cầu mới ngoài baseline đã duyệt |

### 14.2. Severity và priority

Severity mô tả mức độ ảnh hưởng; priority mô tả thứ tự cần xử lý. Không nên dùng hai khái niệm thay thế nhau.

| Severity | Mô tả tham khảo | Ví dụ |
| --- | --- | --- |
| Critical/Blocker | Ngăn quy trình trọng yếu, sai tài chính nghiêm trọng, rủi ro bảo mật hoặc không thể tiếp tục UAT | Thanh toán trùng hoặc người không có quyền duyệt được payment |
| High | Quy trình quan trọng không thể hoàn tất hoặc kết quả sai đáng kể | Không ghi nhận được GR cho luồng chính |
| Medium | Có ảnh hưởng nhưng có workaround được chấp nhận tạm thời | Một báo cáo phụ thiếu filter, có thể dùng report chuẩn khác |
| Low | Ảnh hưởng nhỏ, không chặn nghiệp vụ | Nhãn hiển thị hoặc căn chỉnh giao diện |

Priority có thể tăng nếu lỗi ảnh hưởng cutover gần kề hoặc nhiều pháp nhân. Workaround phải được process owner chấp nhận và ghi rõ rủi ro.

### 14.3. Defect lifecycle

~~~mermaid
flowchart TD
    A["Tester records defect with evidence"] --> B["UAT lead triages and classifies"]
    B --> C["Assign owner and target fix"]
    C --> D["Analyze and fix/configure"]
    D --> E["Deploy to UAT baseline"]
    E --> F["Tester retests original scenario"]
    F --> G{"Acceptance criteria pass?"}
    G -- "No" --> B
    G -- "Yes" --> H["Run impacted regression"]
    H --> I["Process owner accepts closure"]
~~~

### 14.4. Thông tin defect

Một defect cần có:

- Defect ID, Test ID và Scenario ID.
- Môi trường, build/config version.
- Các bước tái hiện.
- Expected và actual result.
- Evidence và document/reference ID.
- Severity, priority và business impact.
- Owner, target date và status.
- Root cause, fix version và retest result.
- Regression scope và người đóng.

## 15. Retest và regression

Khi defect được sửa, cần kiểm tra đúng tình huống đã lỗi và những luồng có thể bị ảnh hưởng.

### 15.1. Retest

Retest xác nhận lỗi cụ thể đã được sửa:

1. Xác nhận fix được triển khai đúng UAT environment.
2. Xác nhận version/build/config.
3. Chuẩn bị lại dữ liệu hoặc trạng thái đầu vào.
4. Chạy lại các bước tái hiện lỗi.
5. So sánh actual với acceptance criteria.
6. Ghi kết quả và bằng chứng.

### 15.2. Regression

Regression kiểm tra thay đổi không làm hỏng chức năng liên quan. Phạm vi dựa trên impact analysis:

- Module/chức năng dùng chung.
- Role/approval rule liên quan.
- Interface và mapping.
- Report/semantic model.
- Posting rule và tài khoản.
- Các scenario trước đó đã Pass.

Không cần chạy lại toàn bộ UAT cho mọi thay đổi nhỏ, nhưng phải có lý do và phạm vi regression được UAT lead/functional owner phê duyệt.

## 16. Ví dụ scenario xuyên phòng ban: Procure-to-Pay

### 16.1. Mục tiêu nghiệp vụ

Xác nhận nhân viên mua hàng, kho, AP và người duyệt có thể hoàn tất quy trình mua hàng từ PO đến hóa đơn và thanh toán, đồng thời hệ thống giữ đúng số lượng nhận, trạng thái ngoại lệ, công nợ và posting.

### 16.2. Dữ liệu minh họa

| Đối tượng | Dữ liệu |
| --- | --- |
| Pháp nhân | VN01 |
| Nhà cung cấp | SUP-UAT-01 |
| Vật tư | MAT-UAT-01 |
| UOM | EA |
| PO | 100 EA, đơn giá 100.000 VND/EA trước thuế |
| Lần nhận đầu | 90 EA |
| Số lượng còn thiếu | 10 EA |
| Thuế minh họa | VAT 10%, giả định được khấu trừ |
| Hóa đơn | Lập cho số lượng thực nhận 90 EA theo điều kiện bài test |

Đây là dữ liệu giả lập để minh họa cách viết scenario. Quy tắc cho phép lập hóa đơn, ghi GR/IR và xử lý phần thiếu phải theo cấu hình cùng chính sách thực tế của dự án.

### 16.3. Luồng thực hiện

1. Người mua tạo PO cho 100 EA và gửi duyệt.
2. Người có quyền duyệt PO theo hạn mức.
3. Kho tra PO và xác nhận nhận 90 EA.
4. Kho ghi nhận 10 EA còn thiếu theo trạng thái phù hợp; không tự đóng PO line.
5. ERP tạo GR cho 90 EA và cập nhật tồn kho.
6. AP nhận hóa đơn cho 90 EA theo giả định test.
7. AP chạy đối chiếu PO–GR–Invoice.
8. Người có quyền xử lý chênh lệch hoặc payment block nếu có.
9. Finance kiểm tra AP subledger, GR/IR và GL.
10. Báo cáo PO open quantity và AP balance phản ánh đúng.

### 16.4. Acceptance criteria

- PO được duyệt bởi đúng vai trò và nằm trong hạn mức.
- GR chỉ ghi nhận 90 EA, không tự ghi nhận 100 EA.
- 10 EA còn thiếu được giữ mở hoặc xử lý theo quy tắc đã cấu hình.
- Tồn kho tăng đúng 90 EA tại kho/vị trí/trạng thái.
- Hóa đơn 90 EA liên kết đúng PO và GR.
- Chênh lệch được xử lý theo quy tắc tolerance/hold.
- AP và GR/IR khớp với chứng từ và posting.
- Người dùng không có quyền không thể tự duyệt bước bị cấm.
- Báo cáo PO open quantity hiển thị đúng 10 EA nếu dòng chưa được đóng.

### 16.5. Nhánh ngoại lệ

- Nhà cung cấp giao 110 EA: hệ thống áp dụng over-delivery tolerance hoặc chặn theo policy.
- Hóa đơn 100 EA trong khi mới nhận 90 EA: AP xử lý variance/hold, không tự coi là khớp.
- Vendor bị khóa: không cho tạo giao dịch mới theo policy.
- Người nhận không có quyền kho: không thể ghi GR.
- Interface WMS gửi lại cùng event: không tạo GR trùng.

## 17. Ví dụ scenario xuyên phòng ban: Order-to-Cash

### 17.1. Mục tiêu

Xác nhận đơn bán được duyệt, giao hàng, lập hóa đơn, ghi nhận doanh thu/thuế, theo dõi AR và phân bổ khoản thu đúng.

### 17.2. Dữ liệu minh họa

| Đối tượng | Dữ liệu |
| --- | --- |
| Customer | CUST-UAT-01 |
| Sales order | 50 EA |
| Đơn giá | 200.000 VND/EA trước thuế |
| Giao lần đầu | 40 EA |
| Còn mở | 10 EA |
| VAT minh họa | 10% |
| Thu tiền | Một phần hóa đơn, có remittance reference |

### 17.3. Acceptance criteria

- Đơn bán được tạo với đúng khách, giá, thuế và điều khoản.
- Approval được thực hiện bởi đúng vai trò.
- Delivery/PGI chỉ ghi nhận 40 EA trong lần đầu.
- 10 EA còn mở, không bị tính là đã giao đủ.
- Hóa đơn liên kết đúng lượng đã lập hóa đơn theo policy.
- AR open item giữ đúng số dư, due date và customer.
- Khoản thu một phần được phân bổ đúng invoice.
- AR aging và GL control account khớp theo quy tắc.
- Báo cáo doanh thu sử dụng đúng time basis đã phê duyệt.

## 18. Kiểm thử phân quyền và kiểm soát trong UAT

UAT phải xác nhận người dùng có thể làm công việc được giao và bị chặn khi vượt quyền.

### 18.1. Tình huống cần test

- Maker không tự duyệt chứng từ của mình khi SoD cấm.
- Người duyệt không vượt hạn mức.
- Nhân viên kho không xem dữ liệu tài chính không cần thiết.
- Người dùng chỉ truy cập pháp nhân/kho được cấp.
- Người không có quyền không thể mở kỳ hoặc sửa journal đã ghi sổ.
- Quyền tạm thời hết hiệu lực đúng thời điểm.
- Thao tác nhạy cảm có audit log.
- Tài khoản service chỉ có quyền tối thiểu cho interface.

### 18.2. Kết quả âm cũng là kết quả UAT

Nếu hệ thống từ chối đúng một thao tác không được phép, đây có thể là kết quả Pass. Test script cần mô tả rõ thông báo/kết quả mong đợi và bằng chứng, thay vì chỉ đánh giá giao dịch thành công.

## 19. Kiểm thử báo cáo và dữ liệu

UAT báo cáo cần được thực hiện bởi người dùng sẽ ra quyết định từ số liệu.

### 19.1. Kiểm tra định nghĩa

- Tên KPI và mục đích.
- Formula, tử số, mẫu số và grain.
- Posting date/event date/due date.
- Pháp nhân, currency và exchange rate.
- Filter, inclusion/exclusion.
- Nguồn dữ liệu và refresh watermark.
- Quy tắc làm tròn và tolerance.

### 19.2. Đối chiếu

So sánh dashboard với chứng từ và sổ phụ/GL có thẩm quyền. Không chỉ so tổng toàn công ty; cần drill-down theo pháp nhân, đối tác, tài khoản, sản phẩm hoặc kho nếu nghiệp vụ yêu cầu.

### 19.3. Quyền xem

Kiểm tra row-level/column-level security, export và dữ liệu nhạy cảm. Người dùng thuộc một pháp nhân không được nhìn thấy dữ liệu của pháp nhân khác nếu policy không cho phép.

## 20. Theo dõi tiến độ và độ bao phủ UAT

### 20.1. Chỉ số tiến độ

| Chỉ số | Cách tính |
| --- | --- |
| Execution progress | Số test đã chạy / tổng test trong phạm vi |
| Pass rate | Số Pass / số test có kết quả cuối Pass hoặc Fail |
| Requirement coverage | Yêu cầu có test evidence / yêu cầu trong phạm vi |
| Scenario coverage | Scenario đã chạy / scenario được duyệt |
| Defect density | Defect theo module/process hoặc số test |
| Retest pass rate | Retest Pass / tổng retest có kết quả |
| Critical open defects | Số defect Critical chưa đóng |
| Blocked test count | Số test bị chặn và tuổi blocked |

Không dùng Pass rate riêng lẻ để quyết định UAT. Nếu các test trọng yếu chưa chạy hoặc bị Blocked, tỷ lệ Pass cao ở các test đơn giản không chứng minh mức sẵn sàng.

### 20.2. Dashboard UAT

Nên hiển thị:

- Tiến độ theo process/module/pháp nhân.
- Pass/Fail/Blocked/Not Run.
- Defect theo severity, priority, owner và tuổi.
- Test coverage theo requirement và risk.
- Retest/regression status.
- Sign-off còn thiếu.
- Rủi ro và workaround được chấp nhận.

## 21. Exit criteria và quyết định Go/No-Go

Exit criteria xác định khi nào UAT đủ điều kiện kết thúc và trình quyết định.

### 21.1. Điều kiện kết thúc tham khảo

- Các scenario trọng yếu đã thực hiện.
- Yêu cầu trọng yếu có test evidence.
- Không còn defect Critical/Blocker chưa xử lý.
- Defect High đã đóng hoặc có workaround, owner và phê duyệt rủi ro rõ ràng.
- Retest và regression đạt cho các fix liên quan.
- Báo cáo và đối soát trọng yếu được process owner xác nhận.
- Role, SoD và audit test đạt.
- Các ngoại lệ còn lại có kế hoạch và ngày xử lý.
- Process owner ký sign-off trong phạm vi.

### 21.2. Go

Có thể đề xuất Go khi:

- Các acceptance criteria trọng yếu đạt.
- Quy trình thực tế có thể hoàn tất bằng vai trò được cấp.
- Dữ liệu, tích hợp và báo cáo trọng yếu đáng tin cậy.
- Không có rủi ro chưa được chấp nhận có thể gây sai lệch tài chính, mất dữ liệu hoặc gián đoạn nghiêm trọng.
- Đội vận hành và người dùng sẵn sàng.

### 21.3. No-Go

Đề xuất No-Go khi:

- Luồng nghiệp vụ trọng yếu không thể hoàn tất.
- Có sai lệch tài chính/dữ liệu trọng yếu hoặc giao dịch trùng.
- Phân quyền cho phép vượt kiểm soát.
- Tích hợp trọng yếu chưa có kết quả cuối hoặc không thể đối soát.
- Báo cáo dùng để ra quyết định sai hoặc chưa xác minh.
- Không có workaround an toàn hoặc owner chấp nhận rủi ro.

### 21.4. Go có điều kiện

Go có điều kiện chỉ dùng khi ngoại lệ được đánh giá, có workaround an toàn, owner, hạn xử lý, cách giám sát và người có thẩm quyền chấp nhận. Không dùng trạng thái này để bỏ qua defect Critical hoặc vi phạm pháp lý/kiểm soát.

## 22. Sign-off và biên bản nghiệm thu

### 22.1. Nội dung sign-off

Biên bản UAT nên ghi:

- Dự án, module, pháp nhân và quy trình.
- Phạm vi in-scope/out-of-scope.
- Environment, build, config và dataset version.
- Test cycle và thời gian thực hiện.
- Tổng scenario/test: Pass, Fail, Blocked, Not Run.
- Defect còn mở theo severity.
- Workaround và rủi ro được chấp nhận.
- Bằng chứng và báo cáo đối soát.
- Quyết định Go/No-Go/Conditional Go.
- Người ký, vai trò và ngày ký.

### 22.2. Sign-off theo quy trình

Một chương trình ERP có thể cần nhiều process owner ký riêng: Finance, Sales, Procurement, Warehouse, Manufacturing, HR/Payroll và IT/Operations. Không dùng một chữ ký tổng để thay thế xác nhận của chủ quy trình trọng yếu.

### 22.3. Sign-off không xóa defect

Khi ký có điều kiện, defect vẫn phải nằm trong defect register với owner và due date. Sign-off cần tham chiếu đúng defect ID và quyết định chấp nhận rủi ro.

## 23. Chuyển kết quả UAT sang cutover và hypercare

UAT kết thúc không phải là kết thúc trách nhiệm. Các kết quả cần được chuyển sang kế hoạch cutover và hỗ trợ sau go-live.

### 23.1. Nội dung cần bàn giao

- Test scenario và kết quả cuối.
- Defect đã đóng và defect còn mở.
- Workaround, known issue và giới hạn.
- Role/access đã được xác nhận.
- Dữ liệu và mapping cần theo dõi.
- Interface/job có điểm kiểm soát đặc biệt.
- Báo cáo/KPI đã được nghiệp vụ chấp nhận.
- Runbook và đầu mối escalation.
- Điều kiện cần kiểm tra lại trong cutover rehearsal.

### 23.2. Hypercare

Trong hypercare:

- Theo dõi các quy trình có rủi ro cao đã test trong UAT.
- So sánh giao dịch thật với expected control.
- Theo dõi defect tái xuất hiện và workaround.
- Thu thập phản hồi người dùng.
- Kiểm tra quyền, hiệu năng, batch và báo cáo.
- Chuyển sự cố lặp lại thành problem/change request.

### 23.3. Không dùng UAT sign-off thay operational acceptance

UAT xác nhận nghiệp vụ chấp nhận quy trình. Operational acceptance xác nhận đội vận hành có thể giám sát, backup, phục hồi, xử lý incident và đáp ứng SLA. Hai loại xác nhận cần liên kết nhưng không thay thế nhau.

## 24. Bài tập thực hành: lập UAT cho quy trình mua hàng đến thanh toán

### 24.1. Bối cảnh

Doanh nghiệp chuẩn bị go-live ERP cho quy trình Procure-to-Pay. Một PO có thể nhận nhiều lần; hóa đơn nhà cung cấp cần đối chiếu với PO và GR; người duyệt có hạn mức; thanh toán chỉ được thực hiện sau khi AP xác nhận nghĩa vụ hợp lệ. Nhóm dự án đã hoàn tất SIT cho luồng cơ bản và bàn giao bản UAT baseline.

Các vai trò dự kiến:

- Buyer: tạo/sửa PO.
- Warehouse receiver: nhận hàng và ghi nhận ngoại lệ.
- AP accountant: nhập hóa đơn và đối chiếu.
- Approver: duyệt PO hoặc ngoại lệ theo hạn mức.
- Finance controller: kiểm tra posting và báo cáo.

### 24.2. Dữ liệu mẫu

| Đối tượng | Dữ liệu |
| --- | --- |
| Company | VN01 |
| Supplier | SUP-UAT-01 |
| Material | MAT-UAT-01 |
| PO quantity | 100 EA |
| Unit price | 100.000 VND/EA trước thuế |
| First receipt | 90 EA |
| Open quantity | 10 EA |
| Invoice test | 90 EA theo giả định của scenario |
| VAT minh họa | 10%, giả định đủ điều kiện khấu trừ |

Đây là dữ liệu giả lập. Tester phải xác nhận chính sách tolerance, thuế, GR/IR và điều kiện thanh toán trong cấu hình UAT đã duyệt.

### 24.3. Nhiệm vụ

1. Xác định business owner và UAT lead.
2. Viết scenario từ tạo PO đến đối chiếu hóa đơn và kiểm tra báo cáo.
3. Viết ít nhất một test case cho luồng chính.
4. Viết nhánh nhận thiếu 10 EA.
5. Viết nhánh hóa đơn 100 EA khi mới nhận 90 EA.
6. Kiểm tra maker không tự duyệt PO.
7. Xác định evidence cần lưu ở từng bước.
8. Phân loại một lỗi giả định khiến AP tự tất toán hóa đơn trước khi GR hợp lệ.
9. Đặt acceptance criteria cho việc giữ 10 EA còn mở.
10. Xác định điều kiện Go/No-Go nếu lỗi trên chưa được sửa.

### 24.4. Mẫu test case tham khảo

| Trường | Nội dung mẫu |
| --- | --- |
| Test ID | UAT-P2P-001 |
| Scenario | Mua hàng, nhận thiếu và đối chiếu hóa đơn |
| Role | Buyer, Approver, Warehouse Receiver, AP |
| Preconditions | Supplier/material active; PO workflow sẵn sàng |
| Test data | PO 100 EA, receipt 90 EA |
| Steps | Tạo/duyệt PO; nhận 90; ghi nhận thiếu 10; nhập invoice 90; đối chiếu |
| Expected | GR 90; open quantity 10; invoice khớp GR theo policy; AP/GL đúng |
| Evidence | PO ID, approval history, GR ID, invoice ID, reconciliation report |
| Acceptance | Không nhận trùng, không đóng 10 EA còn thiếu, đúng role và posting |

### 24.5. Hướng dẫn tự đối chiếu

- Buyer tạo PO nhưng approver độc lập thực hiện phê duyệt.
- Warehouse chỉ ghi nhận số thực nhận 90 EA.
- 10 EA còn thiếu được giữ mở hoặc xử lý theo policy, không tự chuyển thành đã nhận.
- AP không được bỏ qua đối chiếu PO–GR–Invoice nếu quy trình yêu cầu.
- Nếu hóa đơn là 100 EA khi GR mới có 90 EA, phải có variance/hold hoặc quy trình xử lý được phê duyệt.
- Nếu AP tự tất toán hóa đơn trước khi điều kiện nghiệp vụ đạt, đây là defect có thể ảnh hưởng tài chính và kiểm soát; cần đánh giá severity cao/critical tùy tác động.
- Bằng chứng phải liên kết được PO, GR, invoice, approval và GL posting.
- Nếu lỗi trọng yếu chưa được sửa và không có workaround an toàn, không đề xuất Go cho quy trình P2P.

## 25. Sai lầm thường gặp khi tổ chức UAT

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Nhóm dự án tự chạy toàn bộ UAT | Người dùng không xác nhận được công việc thực | Business owner và key user trực tiếp thực hiện |
| Chỉ test happy path | Ngoại lệ thực tế không được phát hiện | Bao phủ partial, reject, return, retry và cut-off |
| Test từng màn hình riêng | Bỏ sót lỗi xuyên phân hệ | Scenario end-to-end theo công việc |
| Không có acceptance criteria | Pass/Fail tùy cảm nhận | Tiêu chí quan sát được và đo được |
| Dùng admin account cho mọi test | Không kiểm tra được quyền thật | Dùng role theo người dùng |
| Dữ liệu không nhất quán | Test không lặp lại được | Dataset version và reset control |
| Ghi actual result bằng expected | Che giấu sai lệch | Ghi kết quả quan sát độc lập |
| Chỉ báo Pass rate | Che test trọng yếu chưa chạy/blocked | Theo dõi coverage và risk |
| Đóng defect khi developer báo fixed | Chưa xác nhận bằng retest | Tester chạy lại và lưu evidence |
| Không regression | Sửa một lỗi tạo lỗi khác | Impact analysis và regression scope |
| Sign-off không ghi ngoại lệ | Rủi ro bị bỏ quên sau go-live | Defect register và conditional acceptance |
| Coi UAT là operational acceptance | Đội vận hành chưa sẵn sàng | Bổ sung runbook và operational sign-off |

## 26. Checklist nghiệm thu UAT do nghiệp vụ sở hữu

- [ ] Business sponsor và process owner được chỉ định.
- [ ] Phạm vi, mục tiêu, requirement và To-Be process được baseline.
- [ ] UAT plan có entry/exit criteria và lịch.
- [ ] SIT cho luồng trọng yếu đạt hoặc có ngoại lệ được chấp nhận.
- [ ] Môi trường, build/config và interface baseline được ghi nhận.
- [ ] Dữ liệu test có version, owner và quy tắc reset.
- [ ] Tester dùng đúng role, pháp nhân và quyền.
- [ ] Scenario phản ánh công việc thật, gồm luồng chính và ngoại lệ.
- [ ] Mỗi test có precondition, steps, expected, acceptance criteria và actual result.
- [ ] Bằng chứng liên kết Test ID, document ID và correlation ID.
- [ ] Defect có severity, priority, owner, due date và evidence.
- [ ] Fix được retest và regression theo impact.
- [ ] Báo cáo, đối soát, SoD và audit được kiểm tra trong phạm vi.
- [ ] Coverage được đánh giá theo requirement, risk và process.
- [ ] Defect còn mở có workaround và phê duyệt rủi ro nếu chấp nhận.
- [ ] Process owner ký sign-off theo đúng phạm vi.
- [ ] Kết quả và known issues được chuyển sang cutover/hypercare.
- [ ] Operational acceptance được thực hiện riêng khi thuộc phạm vi.

**Nguyên tắc cần nhớ:** UAT là quyết định nghiệp vụ dựa trên bằng chứng. Người dùng cần thực hiện kịch bản phản ánh công việc thật bằng đúng vai trò, dữ liệu và kiểm soát; tiêu chí Pass phải quan sát được; lỗi phải được phân loại, sửa, retest và regression; process owner phải ký trong phạm vi trách nhiệm. Chỉ khi quy trình trọng yếu đạt và rủi ro còn lại được chấp nhận minh bạch, dự án mới có cơ sở đề xuất Go-live.
