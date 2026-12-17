# Không thay thế bằng demo của nhà cung cấp hoặc xác nhận miệng

## 1. Mục tiêu: nghiệm thu bằng việc người dùng tự kiểm chứng

Trong dự án ERP, nhà cung cấp có thể trình diễn một quy trình chạy được, tư vấn có thể khẳng định chức năng đã hoàn tất và nhóm dự án có thể báo rằng hệ thống đã sẵn sàng. Những hoạt động đó hữu ích trong quá trình lựa chọn, thiết kế và theo dõi triển khai, nhưng chưa chứng minh hệ thống đáp ứng yêu cầu vận hành của doanh nghiệp.

Nghiệm thu người dùng (User Acceptance Testing – UAT) là bước người dùng nghiệp vụ kiểm tra hệ thống đã cấu hình trong điều kiện đại diện cho công việc thực tế. Người dùng phải tự thực hiện kịch bản, kiểm tra kết quả, xác nhận các kiểm soát và lưu bằng chứng. Kết luận nghiệm thu phải dựa trên tiêu chí đã thống nhất trước khi chạy thử.

Một buổi demo thành công có thể chỉ chứng minh một đường đi được nhà cung cấp chuẩn bị sẵn. Một lời xác nhận miệng có thể mô tả ý định hoặc cam kết nhưng không chứng minh phần mềm, dữ liệu, workflow, quyền truy cập và tích hợp đang hoạt động đúng. Nếu không có test case, expected result, actual result, evidence và người có thẩm quyền ký, dự án chưa có cơ sở kiểm chứng để kết luận UAT đạt.

Trong module **ERP_IMPLEMENTATION**, bài học này tập trung vào cách tổ chức UAT do doanh nghiệp làm chủ và cách phân biệt rõ:

- Demo của nhà cung cấp: minh họa khả năng hoặc cách dùng một chức năng.
- Proof of Concept (PoC): thử một giả thuyết hoặc khả năng kỹ thuật trong phạm vi hẹp.
- System Integration Testing (SIT): xác minh các thành phần và giao diện trao đổi dữ liệu đúng.
- UAT: người dùng nghiệp vụ xác nhận quy trình và kết quả đáp ứng nhu cầu đã thống nhất.
- Nghiệm thu/handover: người có thẩm quyền quyết định chấp nhận, chấp nhận có điều kiện hoặc từ chối theo tiêu chí dự án và hợp đồng.

Sau bài học, người học có thể:

1. Giải thích vì sao demo hoặc xác nhận miệng không thay thế UAT.
2. Chuyển yêu cầu nghiệp vụ thành tiêu chí và kịch bản có thể kiểm chứng.
3. Chuẩn bị môi trường, dữ liệu, vai trò và người dùng đại diện.
4. Điều hành UAT để người dùng tự thao tác và ghi nhận bằng chứng.
5. Phân loại lỗi, retest, regression và quản lý ngoại lệ.
6. Tổng hợp kết quả và đưa ra khuyến nghị go/no-go.
7. Lập biên bản nghiệm thu có căn cứ, chữ ký đúng thẩm quyền và danh sách tồn đọng rõ ràng.

**Đầu ra cần có** là UAT strategy, test plan, requirement traceability matrix, test scripts, test data, evidence pack, defect log, retest report, UAT summary và biên bản quyết định.

## 2. Vì sao demo và xác nhận miệng không đủ

### 2.1. Demo thường được chuẩn bị theo đường đi thuận lợi

Nhà cung cấp có thể chọn dữ liệu sạch, tài khoản có nhiều quyền, cấu hình mẫu và một quy trình ít ngoại lệ để trình diễn. Trong khi đó, người dùng thật cần xử lý:

- Dữ liệu thiếu, sai hoặc trùng.
- Nhiều pháp nhân, kho, đơn vị tiền và kỳ kế toán.
- Hạn mức, phê duyệt và phân tách nhiệm vụ.
- Giao hàng nhiều đợt, trả hàng, hóa đơn điều chỉnh.
- Interface đến muộn, gửi lại hoặc từ chối.
- Kỳ đã khóa, giao dịch bị hold và trường hợp ngoại lệ.

Một demo chỉ đi qua đường thuận lợi không cho biết hệ thống xử lý các tình huống đó ra sao.

### 2.2. Demo có thể dùng cấu hình khác môi trường triển khai

Chức năng có thể được trình diễn trên tenant, phiên bản, dữ liệu, role hoặc cấu hình khác với môi trường UAT. Một thao tác chạy được trong tài khoản demo có thể bị chặn trong môi trường thực tế do thiếu quyền, sai master data hoặc workflow chưa hoàn chỉnh.

Khi dùng demo làm đầu vào thiết kế, phải ghi rõ môi trường, phiên bản, cấu hình và phạm vi đã trình diễn. Không suy ra rằng chức năng đã được triển khai chỉ từ việc nó xuất hiện trong demo.

### 2.3. Lời hứa không chứng minh trạng thái hiện tại

Những câu như “đã xử lý”, “sẽ chạy được”, “có thể cấu hình”, “sẽ bổ sung sau” hoặc “đã test rồi” chưa trả lời được:

- Yêu cầu nào đã được đáp ứng?
- Phiên bản/cấu hình nào đã được kiểm thử?
- Ai đã thực hiện?
- Dữ liệu và điều kiện đầu vào là gì?
- Kết quả mong đợi và thực tế có khớp không?
- Bằng chứng nào xác nhận kết quả?
- Lỗi còn mở và ảnh hưởng ra sao?

Nếu nhà cung cấp đưa ra cam kết về chức năng chưa có, ghi vào decision/action/contract change log với owner, thời hạn và tiêu chí xác minh. Không đánh dấu test Passed dựa trên lời hứa.

### 2.4. Demo vẫn có giá trị đúng mục đích

Demo có thể giúp:

- So sánh sản phẩm trong giai đoạn lựa chọn.
- Làm rõ cách một chức năng hoạt động.
- Hướng dẫn người dùng trước UAT.
- Minh họa phương án thiết kế.
- Tạo giả thuyết để xây test case.

Demo không thay thế bằng chứng của hệ thống đã cấu hình, dữ liệu đã nạp, tích hợp đã kết nối và role thực tế của dự án.

## 3. Phân biệt các loại kiểm thử và nghiệm thu

| Hoạt động | Ai chủ trì | Câu hỏi cần trả lời | Đầu ra |
|---|---|---|---|
| Vendor demo | Nhà cung cấp | Sản phẩm có thể minh họa chức năng này không? | Video/notes, câu hỏi và giả định |
| PoC | Nhóm dự án và kỹ thuật | Giả thuyết kỹ thuật cụ thể có khả thi không? | Kết quả thử nghiệm giới hạn |
| Configuration review | Process owner và tư vấn | Cấu hình có phản ánh thiết kế được duyệt không? | Review record và action |
| SIT | IT/integration/test team | Các hệ thống trao đổi dữ liệu đúng không? | Integration test results |
| UAT | Người dùng nghiệp vụ | Quy trình đã cấu hình có đáp ứng công việc và kiểm soát không? | UAT evidence và business sign-off |
| Operational readiness | Business/IT/operations | Tổ chức có thể vận hành, hỗ trợ và phục hồi không? | Readiness assessment |
| Acceptance/handover | Người có thẩm quyền | Có chấp nhận kết quả theo tiêu chí dự án/hợp đồng không? | Quyết định ký nghiệm thu |

Một số dự án có thể gộp lịch chạy hoặc công cụ quản lý, nhưng phải giữ rõ mục tiêu và trách nhiệm của từng hoạt động. UAT không phải nơi thay thế SIT để tìm lỗi kỹ thuật cơ bản; đồng thời kết quả SIT tốt cũng không chứng minh người dùng chấp nhận quy trình.

## 4. Ai sở hữu UAT và ai có quyền kết luận

### 4.1. Business owner

Business owner chịu trách nhiệm về việc quy trình có đáp ứng nhu cầu nghiệp vụ hay không. Họ:

- Xác nhận phạm vi và mức độ trọng yếu.
- Chỉ định người dùng đại diện.
- Duyệt test scenarios và expected results.
- Bảo đảm có dữ liệu và thời gian thực hiện.
- Xem xét defect và rủi ro còn lại.
- Đề xuất pass, conditional acceptance hoặc fail.

### 4.2. End user/key user

Người dùng chủ chốt thực hiện thao tác như công việc hằng ngày, kiểm tra màn hình, chứng từ, báo cáo, thông báo và ngoại lệ. Họ phải tự thao tác bằng role được cấp, không chỉ ngồi xem nhà cung cấp thực hiện.

### 4.3. UAT lead/test manager

UAT lead điều phối lịch, test scripts, dữ liệu, trạng thái, evidence, defect triage và báo cáo. Họ quản lý tính đầy đủ của quy trình test nhưng không thay business owner quyết định rủi ro nghiệp vụ.

### 4.4. Nhà cung cấp và tư vấn triển khai

Nhà cung cấp chuẩn bị môi trường theo phạm vi, giải thích cấu hình, hỗ trợ điều tra và sửa lỗi. Họ không tự ký thay người dùng nghiệp vụ. Khi cần hỗ trợ trong phiên test, phải ghi rõ bước nào do người dùng thực hiện, bước nào do vendor hỗ trợ để tránh nhầm kết quả trình diễn với bằng chứng UAT.

### 4.5. IT, security, data và process owner

Các owner xác nhận phần thuộc trách nhiệm của mình:

- IT/integration: môi trường, interface, job, logging và vận hành kỹ thuật.
- Security: role, data scope, SoD, audit và quyền truy cập.
- Data owner: chất lượng, mapping và tính đại diện của dữ liệu.
- Finance/Operations/Procurement/Sales/Warehouse: quy trình và kết quả nghiệp vụ tương ứng.

### 4.6. Người ký nghiệm thu

Người ký phải có thẩm quyền theo governance và hợp đồng. Chữ ký của key user có thể xác nhận họ đã chạy test, nhưng chưa chắc là quyết định nghiệm thu cuối cùng. Cần phân biệt:

- Người thực hiện test.
- Người review evidence.
- Business owner xác nhận nghiệp vụ.
- Project sponsor/steering committee hoặc người được ủy quyền quyết định nghiệm thu.
- Đại diện hợp đồng ký theo điều khoản nếu có.

## 5. Bắt đầu từ yêu cầu và tiêu chí nghiệm thu

### 5.1. Mỗi yêu cầu phải truy được đến một kết quả kiểm chứng

UAT không nên bắt đầu bằng danh sách màn hình. Hãy bắt đầu từ yêu cầu đã thống nhất, quy trình, rủi ro và kết quả mà người dùng cần đạt.

Mỗi yêu cầu trọng yếu cần:

- Requirement ID và phiên bản.
- Mô tả nghiệp vụ rõ ràng.
- Process owner và nhóm người dùng.
- Mức độ ưu tiên/rủi ro.
- Tiêu chí chấp nhận đo được.
- Test case liên quan.
- Bằng chứng cần lưu.
- Trạng thái và người phê duyệt.

### 5.2. Tiêu chí chấp nhận phải đo được

Ví dụ tiêu chí mơ hồ: “Hệ thống xử lý trả hàng tốt.”

Tiêu chí kiểm chứng được:

- Return request phải tham chiếu đúng sales order/delivery/invoice.
- Không thể trả vượt số lượng đã giao trừ số đã trả trước đó.
- Hàng nhận lại được đưa vào đúng warehouse/location/lot và stock status.
- Credit note giảm đúng customer receivable, invoice và amount.
- Gửi lại cùng return ID không tạo thêm stock movement hoặc credit note.
- Audit trail giữ người tạo, người duyệt và timestamp.

### 5.3. Traceability matrix

| Requirement ID | Yêu cầu | Acceptance criteria | UAT case | Owner | Evidence |
|---|---|---|---|---|---|
| P2P-01 | Nhận hàng nhiều đợt | Tổng received không vượt PO; open quantity đúng | UAT-P2P-01 | Procurement/Warehouse | PO, GR, balance |
| O2C-04 | Lập hóa đơn theo giao hàng | Invoice chỉ gồm quantity đủ điều kiện | UAT-O2C-04 | Sales/AR | Delivery, invoice |
| RET-02 | Trả hàng | Return tham chiếu delivery và cập nhật tồn đúng | UAT-RET-02 | Warehouse/AR | Return receipt, stock |
| FIN-07 | Phê duyệt thanh toán | Maker không tự duyệt; vượt hạn mức bị chặn | UAT-FIN-07 | Finance/Treasury | Workflow log |
| SEC-03 | Phân quyền pháp nhân | User ngoài scope không xem/sửa dữ liệu | UAT-SEC-03 | Security | Access log |

Mỗi yêu cầu trọng yếu phải có test case hoặc lý do loại trừ được owner duyệt. Mỗi test case phải chỉ ra requirement nào đang được xác minh.

## 6. Phạm vi UAT và điều kiện vào kiểm thử

### 6.1. Xác định phạm vi

Phạm vi UAT nên bao gồm:

- Quy trình end-to-end ưu tiên.
- Vai trò người dùng và quyền hạn.
- Master data và dữ liệu chuyển đổi.
- Báo cáo, form, chứng từ và workflow.
- Tích hợp với hệ thống ngoài.
- Ngoại lệ và xử lý lỗi.
- Kiểm soát tài chính và audit.
- Kịch bản vận hành cần người dùng xác nhận.

Ghi rõ những gì ngoài phạm vi, lý do và người chấp thuận. Không để phần chưa làm được biến mất khỏi danh sách nghiệm thu.

### 6.2. Entry criteria

Chỉ bắt đầu UAT khi các điều kiện tối thiểu đạt:

- Scope, test plan và acceptance criteria đã được duyệt.
- Môi trường UAT ổn định và có phiên bản được xác định.
- Cấu hình trọng yếu đã hoàn thành và được review.
- SIT cho các luồng cần thiết đã đạt hoặc có ngoại lệ được chấp thuận.
- Test users, roles và data scope sẵn sàng.
- Master data và test data đủ đại diện.
- Interface, scheduler, email/notification và test bank/third-party endpoint sẵn sàng nếu thuộc phạm vi.
- Test scripts và expected results đã được business owner duyệt.
- Có defect triage, support channel và lịch test.

Không bắt đầu một chiến dịch UAT chính thức trên môi trường demo không rõ cấu hình hoặc trên môi trường có dữ liệu bị thay đổi không kiểm soát.

### 6.3. Kiểm soát môi trường

Ghi lại:

- Environment/tenant và URL hoặc identifier.
- Release/build/version.
- Configuration transport/package và thời điểm triển khai.
- Interface endpoints và phiên bản schema.
- Test data snapshot/load ID.
- Thời điểm reset/refresh.
- Các thay đổi trong thời gian UAT.

Nếu cấu hình thay đổi giữa các lượt chạy, phải đánh giá test nào cần retest/regression và liên kết evidence với đúng phiên bản.

## 7. Thiết kế kịch bản UAT có tính đại diện

### 7.1. Bao phủ đường đi bình thường và ngoại lệ

Mỗi quy trình trọng yếu cần có:

- Happy path: giao dịch hợp lệ đi từ đầu đến cuối.
- Negative path: dữ liệu hoặc quyền không hợp lệ phải bị chặn.
- Boundary: sát ngưỡng số lượng, giá trị, hạn mức hoặc thời gian.
- Exception: từ chối, trả sửa, thiếu dữ liệu, sai mapping, timeout.
- Recovery: sửa nguyên nhân và tiếp tục mà không tạo duplicate.
- Reporting: chứng từ và số liệu phản ánh đúng kết quả.

Chỉ kiểm tra happy path thường bỏ sót rủi ro lớn nhất của ERP.

### 7.2. Ưu tiên theo rủi ro và tác động

Ưu tiên test case có thể gây:

- Sai tiền, tồn kho, công nợ hoặc báo cáo tài chính.
- Thanh toán trùng hoặc chuyển tiền sai người thụ hưởng.
- Giao hàng, nhận hàng hoặc ghi nhận doanh thu sai.
- Vi phạm phân quyền, SoD hoặc lộ dữ liệu.
- Mất khả năng truy vết và kiểm toán.
- Gián đoạn vận hành hoặc không thể phục hồi.

Không phân bổ thời gian UAT chỉ theo số lượng chức năng. Quy trình ít màn hình nhưng tác động tiền lớn có thể cần kiểm thử sâu hơn.

### 7.3. Kịch bản xuyên phòng ban

Một UAT scenario nên ghi:

1. Business objective.
2. Requirement IDs.
3. Process owner và người tham gia.
4. Preconditions và test data.
5. Vai trò/permission sử dụng.
6. Các bước thực hiện.
7. Expected result ở từng bước và cuối luồng.
8. Chứng từ, report và log cần lưu.
9. Điều kiện pass/fail.
10. Kịch bản cleanup/reset nếu cần.

### 7.4. Không viết expected result theo cách có thể diễn giải tùy ý

Tránh “hiển thị đúng”, “được xử lý nhanh”, “số liệu hợp lý”. Hãy ghi con số, trạng thái, thời gian, đối tượng, điều kiện và ngưỡng cụ thể. Nếu kết quả phụ thuộc policy, dẫn tới phiên bản policy/DoA đã được duyệt.

## 8. Chuẩn bị test data và người dùng

### 8.1. Dữ liệu phải đại diện cho thực tế

Chuẩn bị dữ liệu cho:

- Nhiều legal entity, currency, warehouse, cost center và account.
- Vendor/customer đang hoạt động, bị hold, trùng hoặc cần xác minh.
- Item có lot/serial, nhiều UoM, stock status khác nhau.
- Invoice, credit note, payment, return và giao dịch một phần.
- Dữ liệu mở đầu kỳ, giao dịch trong kỳ và giao dịch gần cutoff.
- Dữ liệu thiếu, sai định dạng, duplicate và late-arriving.

Dữ liệu phải đủ để kiểm tra các điều kiện nghiệp vụ và quyền truy cập, không chỉ đủ để màn hình có nội dung.

### 8.2. Dữ liệu an toàn

- Ưu tiên dữ liệu tổng hợp hoặc đã mask.
- Không dùng password, bank account, token hoặc PII thật trong test scripts/evidence.
- Giới hạn người truy cập dữ liệu nhạy cảm.
- Không gửi file test chứa dữ liệu thật qua kênh không được duyệt.
- Có quy trình reset/refresh và xóa dữ liệu test khi kết thúc.

### 8.3. Dùng role thực tế

Người dùng UAT phải đăng nhập bằng role tương ứng với công việc. Không dùng một tài khoản admin để chạy mọi bước vì sẽ bỏ qua kiểm tra quyền, approval routing và data scope. Nếu cần kiểm tra nhiều vai trò, dùng test users riêng và ghi rõ actor trong evidence.

### 8.4. Đào tạo trước, không làm thay

Hướng dẫn cách sử dụng công cụ test, cách lưu bằng chứng và cách báo lỗi là cần thiết. Tuy nhiên, người dùng phải tự thao tác. Nếu vendor cầm chuột và thực hiện toàn bộ, kết quả chỉ chứng minh vendor có thể chạy quy trình, không chứng minh người dùng được cấp quyền có thể vận hành.

## 9. Cách viết test script và expected result

### 9.1. Cấu trúc test script

| Trường | Nội dung |
|---|---|
| Test ID | Mã duy nhất |
| Requirement ID | Yêu cầu được xác minh |
| Scenario | Mục tiêu nghiệp vụ |
| Priority/risk | Mức độ quan trọng |
| Role/user | Người dùng và vai trò |
| Preconditions | Điều kiện trước khi chạy |
| Test data | Mã chứng từ, số lượng, giá trị, master data |
| Steps | Các thao tác theo thứ tự |
| Expected result | Kết quả đo được tại từng bước |
| Actual result | Kết quả thực tế |
| Evidence ID | Liên kết ảnh/log/report/chứng từ |
| Status | Not Run, Pass, Fail, Blocked |
| Tester/reviewer | Người thực hiện và kiểm tra |

### 9.2. Ví dụ test case nhận hàng một phần

**Test ID:** UAT-P2P-01  
**Mục tiêu:** Xác nhận ERP quản lý đơn mua nhận nhiều đợt và hóa đơn theo hàng thực nhận.  
**Dữ liệu:** PO có 100 chiếc, đơn giá 100.000; lần nhận đầu 60 chiếc.

Các bước:

1. Buyer tạo và submit PO 100 chiếc.
2. Purchasing Approver duyệt PO.
3. Warehouse Receiver tạo GR 60 chiếc.
4. AP Clerk nhập invoice 6.000.000.
5. AP Clerk chạy match PO–GR–invoice.
6. Kiểm tra open quantity và invoice status.

Expected result:

- PO quantity = 100.
- GR quantity = 60.
- Open quantity = 40.
- Invoice quantity = 60 và amount = 6.000.000.
- Không ghi nhận invoice cho 40 chiếc chưa nhận.
- Tồn kho tăng đúng 60 và đúng warehouse/location/lot.
- Các bước tạo, duyệt, nhận và post có actor/audit trail đúng.

### 9.3. Ví dụ negative test quyền phê duyệt

**Test ID:** UAT-SEC-03  
**Mục tiêu:** Người tạo không tự phê duyệt giao dịch của mình.  
**Dữ liệu:** User A có quyền Create PO; không có quyền độc lập Approve PO.

Các bước:

1. User A tạo PO trong phạm vi được giao.
2. User A submit PO.
3. User A thử approve PO.
4. Một approver hợp lệ đăng nhập và xử lý PO.

Expected result:

- Hành động approve của User A bị từ chối.
- PO vẫn Pending Approval.
- Log ghi actor, action, object, thời điểm và lý do deny.
- Approver độc lập có thể approve nếu hạn mức và điều kiện hợp lệ.

### 9.4. Expected result phải bao gồm side effects

Khi test một hành động, kiểm tra cả kết quả chính và tác động liên quan:

- Tồn kho có tăng/giảm đúng không?
- Công nợ có thay đổi đúng không?
- Có tạo journal hoặc interface message không?
- Workflow có chuyển trạng thái đúng không?
- Báo cáo có phản ánh đúng không?
- Có duplicate hoặc thay đổi ngoài phạm vi không?

## 10. Thực hiện UAT: người dùng tự chạy, nhóm dự án hỗ trợ

### 10.1. Trước khi bắt đầu mỗi phiên

- Xác nhận test run ID, test case, user và role.
- Xác nhận môi trường và build.
- Kiểm tra dữ liệu đầu vào, trạng thái ban đầu và cutoff.
- Kiểm tra không có test run khác làm thay đổi cùng dữ liệu.
- Bật logging và xác nhận cách lưu evidence.
- Nêu rõ quy tắc khi gặp lỗi: dừng tại bước lỗi, lưu bằng chứng và mở defect.

### 10.2. Trong khi thực hiện

1. Người dùng đăng nhập bằng tài khoản cá nhân đúng role.
2. Người dùng tự thao tác theo test script.
3. Ghi actual result ở từng bước trọng yếu.
4. Lưu chứng từ, ID, trạng thái, report và log.
5. Nếu kết quả sai, dừng hoặc tiếp tục chỉ theo hướng dẫn triage đã duyệt.
6. Mở defect và liên kết test case/evidence.
7. Không sửa trực tiếp dữ liệu để làm cho bước tiếp theo chạy qua.

### 10.3. Vai trò của vendor trong phiên test

Vendor có thể:

- Giải thích cách cấu hình đang hoạt động.
- Hướng dẫn cách lấy log hoặc xác định ID.
- Theo dõi interface/job và phân tích lỗi kỹ thuật.
- Ghi nhận defect và đề xuất cách sửa.

Vendor không nên:

- Tự thực hiện thay người dùng tất cả bước rồi yêu cầu ký Pass.
- Thay đổi dữ liệu hoặc cấu hình không ghi nhận.
- Bỏ qua lỗi bằng cách sửa database trực tiếp.
- Chọn lại dữ liệu để che lỗi của test run hiện tại.
- Đánh dấu Pass khi chưa có actual result/evidence.

Nếu vendor phải thao tác hỗ trợ, ghi actor, lý do và bước đã làm. Test case cần được chạy lại bởi user đại diện sau khi sửa để chứng minh người dùng có thể tự thực hiện.

### 10.4. Khi test bị Blocked

Blocked nghĩa là chưa thể kết luận pass/fail vì điều kiện test chưa sẵn sàng, ví dụ môi trường down, dữ liệu thiếu hoặc interface phụ thuộc chưa hoạt động. Ghi rõ blocker, owner, thời gian dự kiến và test case bị ảnh hưởng. Blocked không được tính là Passed.

## 11. Bằng chứng UAT: điều gì chứng minh kết quả

### 11.1. Evidence tối thiểu

Tùy test case, evidence có thể gồm:

- Screenshot màn hình có test ID, user, trạng thái và document ID.
- Chứng từ ERP ở trạng thái cuối.
- Audit trail cho create/edit/approve/post/release.
- Interface message, API response, batch/job log.
- Báo cáo hoặc file export với tham số và thời điểm chạy.
- Kết quả đối chiếu subledger/GL/statement.
- Email/workflow approval hoặc decision record có kiểm soát.
- Log truy cập bị từ chối cho negative test.

Ảnh chụp riêng lẻ không đủ nếu không thể xác định người dùng, môi trường, chứng từ, thời gian và kết quả. Nên liên kết ảnh với log hoặc ID giao dịch.

### 11.2. Tính toàn vẹn và khả năng truy vết

Mỗi evidence nên có:

- Evidence ID.
- Test ID và test run ID.
- Environment/build.
- Actor và timestamp.
- Source/target document IDs.
- Expected/actual result.
- Link đến defect hoặc approval nếu có.

Lưu bản gốc hoặc version được kiểm soát. Không chỉnh sửa screenshot/log để bỏ thông tin bất lợi; nếu cần che dữ liệu nhạy cảm, lưu bản đã mask và giữ liên kết/metadata của bản gốc theo policy.

### 11.3. Bằng chứng của negative test

Khi hệ thống phải từ chối, lưu:

- User/role đã thử.
- Action và object.
- Điều kiện bị vi phạm (scope, state, limit, SoD).
- Thông báo deny.
- Audit/security log.
- Xác nhận dữ liệu không bị thay đổi.

Chỉ chụp màn hình thông báo lỗi mà không kiểm tra side effect có thể bỏ sót việc hệ thống vẫn tạo record ở backend.

### 11.4. Bằng chứng không phải số lượng ảnh

Một evidence package tốt có thể dùng một số ít bằng chứng nhưng liên kết được đầy đủ với yêu cầu và kết quả. Nhiều screenshot không có context không làm tăng độ tin cậy.

## 12. Trạng thái test và quản lý defect

### 12.1. Trạng thái test thống nhất

| Trạng thái | Ý nghĩa | Có được tính là đạt? |
|---|---|---|
| Not Run | Chưa thực hiện | Không |
| In Progress | Đang thực hiện | Không |
| Pass | Expected result đạt và có evidence | Có |
| Fail | Actual result khác expected result hoặc kiểm soát không hoạt động | Không |
| Blocked | Chưa thể chạy/kết luận do blocker | Không |
| Not Applicable | Ngoài phạm vi, có lý do và owner duyệt | Không tính vào mẫu test |
| Pass with Deviation | Sai lệch nhỏ đã được đánh giá và chấp thuận rõ ràng | Chỉ theo quyết định có thẩm quyền |

Không tự chuyển Blocked hoặc Not Run thành Pass để đạt tỷ lệ hoàn thành.

### 12.2. Nội dung defect

Defect cần có:

- Defect ID và liên kết test case/requirement.
- Environment/build và test run ID.
- Steps to reproduce.
- Expected result và actual result.
- Evidence/log/document ID.
- Severity, priority và business impact.
- Owner, target fix date và status.
- Root cause, fix version và retest result.

### 12.3. Severity theo tác động

| Mức | Ví dụ |
|---|---|
| Critical | Mất/sai dữ liệu trọng yếu; sai số dư; giao dịch hoặc thanh toán trùng; truy cập trái phép nghiêm trọng; không thể hoàn tất quy trình cốt lõi |
| High | Workflow/approval sai; không chặn được vi phạm SoD; tính sai giá, thuế, tồn, công nợ; interface lỗi làm sai nghiệp vụ trọng yếu |
| Medium | Báo cáo hoặc chức năng phụ sai nhưng có workaround kiểm soát được; quy trình chính vẫn thực hiện được |
| Low | Lỗi hiển thị/tiện ích nhỏ, không ảnh hưởng kết quả và có workaround |

Severity và priority là hai khái niệm khác nhau. Severity mô tả tác động; priority mô tả thứ tự xử lý theo rủi ro và lịch dự án. Business owner cần tham gia đánh giá tác động nghiệp vụ.

### 12.4. Triage và quyết định xử lý

Trong defect triage, nhóm cần xác định:

1. Có tái hiện được không?
2. Có ảnh hưởng dữ liệu hoặc giao dịch đã tạo không?
3. Có workaround an toàn không?
4. Bao nhiêu requirement/test case bị ảnh hưởng?
5. Có ảnh hưởng pháp nhân, người dùng, kỳ hoặc hệ thống ngoài nào?
6. Cần sửa cấu hình, code, master data, mapping hay test script?
7. Cần regression phạm vi nào?
8. Ai có thẩm quyền chấp nhận rủi ro còn lại?

Không được hạ severity chỉ để đáp ứng ngưỡng go-live. Nếu đổi severity, lưu lý do và người phê duyệt.

## 13. Sửa lỗi, retest và regression

### 13.1. Retest xác nhận lỗi đã sửa

Sau khi vendor cung cấp fix:

- Ghi fix version/build và deployment timestamp.
- Kiểm tra đúng environment.
- Reset hoặc chuẩn bị lại test data theo kịch bản.
- Chạy lại các bước tái hiện lỗi.
- Kiểm tra expected result và side effects.
- Lưu evidence mới và liên kết defect.
- Tester/reviewer cập nhật trạng thái.

Không đóng defect chỉ vì nhà cung cấp báo đã sửa hoặc gửi screenshot từ môi trường khác.

### 13.2. Regression kiểm tra tác động ngoài lỗi gốc

Một thay đổi có thể làm hỏng quy trình khác. Ví dụ sửa logic return có thể ảnh hưởng inventory, COGS, AR, tax và reporting. Regression cần chọn theo dependency và risk, không chỉ chạy lại đúng một bước lỗi.

### 13.3. Giữ lịch sử lần chạy

Không ghi đè evidence của lần Fail bằng ảnh Pass sau sửa. Giữ:

- Run lần đầu và defect phát hiện.
- Fix version và thời điểm triển khai.
- Retest run và kết quả.
- Regression run liên quan.
- Người xác nhận đóng defect.

Lịch sử này chứng minh dự án đã phát hiện, xử lý và kiểm tra lại vấn đề.

### 13.4. Lỗi tái xuất hiện

Nếu defect đã đóng nhưng xuất hiện lại:

- Mở lại defect hoặc tạo defect liên kết.
- Kiểm tra version, configuration và test data.
- Xác định nguyên nhân hồi quy.
- Đánh giá các test case đã Pass trên cùng thành phần.
- Mở rộng regression và cập nhật risk assessment.

## 14. Tiêu chí kết thúc UAT (exit criteria)

### 14.1. Coverage

- Tất cả requirement trọng yếu có test case và kết quả.
- Các quy trình end-to-end quan trọng đã được người dùng đại diện chạy.
- Negative tests và các kiểm soát trọng yếu đã được xác minh.
- Các giao diện, báo cáo và dữ liệu chuyển đổi thuộc phạm vi đã được kiểm tra.

### 14.2. Kết quả test

- Test case có trạng thái rõ ràng.
- Không còn test trọng yếu ở Not Run/Blocked mà không có quyết định xử lý.
- Defect Critical/High được xử lý và retest đạt, hoặc có quyết định ngoại lệ được cấp có thẩm quyền phê duyệt theo policy/hợp đồng.
- Defect Medium/Low có workaround, owner, due date và risk acceptance nếu được phép.
- Regression đạt trên phạm vi bị ảnh hưởng.

### 14.3. Dữ liệu và đối soát

- Số lượng, amount, currency, partner, account và trạng thái đúng.
- Subledger/GL/report khớp hoặc reconciling items được giải thích và phê duyệt.
- Không có duplicate hoặc mất giao dịch trọng yếu.
- Migration/opening balance và dữ liệu chủ thuộc phạm vi UAT đã được xác nhận.

### 14.4. Vận hành và kiểm soát

- Role, data scope, approval, SoD và audit trail đạt.
- Người dùng có thể hoàn thành công việc bằng role thực tế.
- Có runbook, support model, owner và escalation.
- Có phương án backup/restore, xử lý lỗi và vận hành interface theo yêu cầu.
- Đào tạo và hướng dẫn sử dụng cho nhóm người dùng mục tiêu đã hoàn thành.

### 14.5. Bằng chứng và phê duyệt

- Requirement traceability matrix được cập nhật.
- Evidence package đầy đủ và có thể truy vết.
- Defect log và residual risk được review.
- Business/process owner xác nhận kết quả.
- Quyết định nghiệm thu được ký bởi người có thẩm quyền.

## 15. Nghiệm thu có điều kiện và quyết định go/no-go

### 15.1. Các lựa chọn quyết định

- **Accept:** phạm vi và tiêu chí nghiệm thu đạt.
- **Conditional accept:** còn sai lệch được phép chấp nhận theo governance/hợp đồng, có risk owner, workaround, due date và điều kiện đóng rõ ràng.
- **Reject/Not accepted:** chưa đạt tiêu chí trọng yếu hoặc rủi ro còn lại không được chấp nhận.
- **Defer:** chưa đủ dữ liệu hoặc chưa thể kết luận; ấn định điều kiện và thời điểm đánh giá lại.

Conditional acceptance không phải cách đổi tên defect Critical/High để mở hệ thống. Chỉ áp dụng khi người có thẩm quyền đánh giá rủi ro và policy/hợp đồng cho phép. Các vấn đề ảnh hưởng an toàn, tính đúng đắn số dư, quyền truy cập hoặc khả năng phục hồi có thể là điều kiện no-go.

### 15.2. Không đồng nhất UAT sign-off với go-live

UAT sign-off xác nhận người dùng chấp nhận kết quả kiểm thử trong phạm vi đã xác định. Go-live còn cần operational readiness, cutover, migration reconciliation, security, support, backup/recovery, business continuity và quyết định của steering committee. UAT đạt là điều kiện quan trọng nhưng không tự động cho phép triển khai production.

### 15.3. Bảng quyết định go/no-go

| Câu hỏi | Go | No-go/Defer |
|---|---|---|
| Requirement trọng yếu đã test? | Có evidence và Pass | Còn thiếu/Blocked |
| Defect Critical/High? | Đã xử lý, retest đạt hoặc ngoại lệ hợp lệ được phê duyệt | Còn mở không có quyết định hợp lệ |
| Số dư/dữ liệu? | Khớp và truy vết được | Sai lệch trọng yếu/chưa giải thích |
| Quyền và approval? | Đạt, không có SoD conflict không kiểm soát | Người dùng có thể vượt quyền hoặc tự duyệt |
| Interface? | Đã kiểm tra lỗi, retry và duplicate | Mất/trùng giao dịch hoặc không có recovery |
| Vận hành? | Owner, support, runbook sẵn sàng | Chưa có khả năng hỗ trợ/phục hồi |
| Bằng chứng? | Đầy đủ, được review | Chỉ có demo/lời xác nhận hoặc evidence thiếu |

### 15.4. Không dùng tỷ lệ Pass đơn lẻ

Tỷ lệ 98% test Pass không đủ để kết luận Go nếu 2% còn lại chứa quy trình thanh toán, close, bảo mật hoặc migration trọng yếu. Cần đánh giá theo coverage, severity, business impact, control effectiveness và residual risk.

## 16. Biên bản nghiệm thu và hồ sơ bàn giao

### 16.1. Nội dung biên bản

Biên bản UAT/acceptance nên có:

1. Tên dự án, module, pháp nhân và phạm vi.
2. Environment/build/configuration version.
3. Thời gian chạy UAT và danh sách tester/role.
4. Requirement/test case coverage.
5. Tổng số Pass, Fail, Blocked, Not Run và Not Applicable.
6. Defect theo severity, trạng thái và residual risk.
7. Các sai lệch/ngoại lệ được phê duyệt.
8. Evidence package và vị trí lưu.
9. Kết luận Accept/Conditional/Reject/Defer.
10. Điều kiện, owner và due date nếu có.
11. Chữ ký business owner, process owner, IT/security và người có thẩm quyền.

### 16.2. Hồ sơ cần bàn giao

- UAT strategy và test plan đã duyệt.
- Requirement traceability matrix.
- Test scripts và test data references.
- Test execution log và evidence.
- Defect log, fix/retest/regression results.
- Configuration/build record.
- Open issues, accepted risks và workaround.
- User/role list và security sign-off.
- Operational runbook, support contacts và escalation.
- Biên bản nghiệm thu và quyết định go/no-go.

### 16.3. Lưu trữ và bảo vệ bằng chứng

Lưu theo repository/project control đã được phê duyệt, giới hạn quyền truy cập, quản lý version và retention. Không lưu secret hoặc dữ liệu cá nhân không cần thiết trong screenshot, test script hoặc biên bản. Evidence cần được tìm lại theo test ID, requirement ID, run ID và defect ID.

## 17. Tình huống tổng hợp: vendor demo thành công nhưng UAT chưa đạt

### 17.1. Bối cảnh

Doanh nghiệp triển khai ERP cho quy trình mua hàng–kho–công nợ phải trả. Trong buổi demo, vendor trình diễn:

- Tạo PO 100 chiếc.
- Nhận đủ 100 chiếc trong một lần.
- Nhập một invoice khớp PO.
- Approve invoice và xem báo cáo AP.

Vendor kết luận quy trình P2P đã hoàn tất. Tuy nhiên, quy trình thực tế cần nhận hàng hai đợt, giữ phần PO còn mở, chặn mua mới khi vendor bị hold, tiếp tục PO cũ theo phê duyệt, xử lý invoice một phần và phân tách người lập/người duyệt.

### 17.2. Yêu cầu nghiệp vụ

- PO-TEST có 100 chiếc.
- GR lần đầu nhận 60 chiếc.
- Hệ thống phải giữ 40 chiếc còn mở.
- Invoice lần đầu chỉ được ghi nhận cho 60 chiếc nếu phù hợp PO/GR.
- Khi vendor bị payment hold, không được tạo PO mới theo policy; PO cũ chỉ được tiếp tục khi người có thẩm quyền duyệt.
- Người lập invoice không được tự approve.
- Sau khi nhận 40 chiếc còn lại, tổng received phải là 100, không phải 140.
- Invoice/payment không được duplicate khi interface gửi lại cùng message ID.

### 17.3. Kết quả UAT

Người dùng thực hiện trên môi trường UAT bằng role thực tế:

1. Tạo PO-TEST 100 chiếc và submit.
2. Approver duyệt PO.
3. Kho nhận 60 chiếc, tạo GR-TEST-01.
4. AP nhập invoice 60 chiếc và chạy match.
5. Kiểm tra hệ thống giữ open quantity 40.
6. Bật vendor hold; Buyer thử tạo PO mới và xác nhận bị chặn.
7. Trưởng mua duyệt tiếp tục PO-TEST cũ.
8. Kho nhận 40 còn lại, tạo GR-TEST-02.
9. Gửi lại thông điệp GR-TEST-02 với cùng message ID.
10. Kiểm tra tổng received vẫn là 100 và chỉ có một lần movement cho 40 chiếc.
11. AP user thử tự approve invoice do mình tạo và xác nhận bị từ chối.

Kết quả giả định: demo vendor chỉ chứng minh happy path. UAT phát hiện hệ thống đóng PO sau GR đầu tiên, tạo movement thứ hai khi replay và cho người lập tự approve. Đây là các lỗi ảnh hưởng trực tiếp đến số lượng, công nợ và kiểm soát. UAT phải Fail đối với các test liên quan; lời giải thích “sẽ cấu hình sau” không làm các test thành Pass.

### 17.4. Cách xử lý

- Mở defect riêng cho open quantity, replay và self-approval.
- Ghi evidence và build/configuration.
- Vendor sửa trong môi trường kiểm soát.
- Người dùng chạy retest và regression.
- Chỉ khi expected result đạt và evidence đủ mới đóng defect.
- Business owner xem xét các requirement trọng yếu và đề xuất quyết định.

## 18. Mẫu báo cáo kết quả UAT

### 18.1. Tổng quan thực thi

| Chỉ tiêu | Số lượng |
|---|---:|
| Tổng test case trong scope | 120 |
| Pass | 108 |
| Fail | 6 |
| Blocked | 3 |
| Not Run | 2 |
| Not Applicable được duyệt | 1 |

Tổng số trạng thái phải đối chiếu với tổng scope; không cộng Not Applicable vào số test đã thực hiện. Bảng trên là ví dụ minh họa, không phải số liệu của một dự án thực tế.

### 18.2. Defect summary

| Severity | Open | Fixed, pending retest | Closed |
|---|---:|---:|---:|
| Critical | 0 | 0 | 1 |
| High | 1 | 2 | 4 |
| Medium | 2 | 1 | 8 |
| Low | 1 | 0 | 5 |

### 18.3. Kết luận cần nêu

Báo cáo cần trả lời:

- Có bao nhiêu requirement trọng yếu đã được xác minh?
- Quy trình nào đã đạt end-to-end?
- Lỗi nào còn mở và tác động?
- Có test nào Blocked/Not Run và vì sao?
- Workaround có được kiểm chứng không?
- Rủi ro nào được chấp nhận, ai chịu trách nhiệm?
- Có đủ điều kiện ký nghiệm thu và chuyển sang go-live readiness không?

Không kết luận “UAT đạt 90%” mà không giải thích 10% còn lại là gì và ảnh hưởng đến nghiệp vụ nào.

## 19. Bài tập tự thực hành

**Tình huống:** Một nhà cung cấp ERP trình diễn thành công quy trình bán hàng trên dữ liệu demo. Demo gồm một đơn bán, giao đủ một lần, lập hóa đơn và thu tiền. Doanh nghiệp cần sử dụng nhiều kho, giao hàng nhiều đợt, trả hàng, credit note, hạn mức tín dụng, phân quyền theo pháp nhân và tích hợp với WMS/ngân hàng.

Nhóm triển khai gửi email nói “các yêu cầu đã được đáp ứng”. Chưa có test scripts được business owner duyệt; chưa có evidence gắn với requirement; một số workflow đang dùng role admin; một interface chưa chạy được trên môi trường UAT. Vendor đề nghị người dùng ký nghiệm thu để kịp lịch cutover.

**Yêu cầu:**

1. Xác định những gì demo đã chứng minh và những gì chưa được chứng minh.
2. Lập danh sách entry criteria trước khi bắt đầu UAT.
3. Chọn ít nhất sáu requirement và viết acceptance criteria đo được.
4. Thiết kế một happy path và ba negative/exception tests.
5. Nêu bằng chứng phải lưu cho mỗi test.
6. Phân biệt trách nhiệm tester, business owner, vendor và người ký nghiệm thu.
7. Đề xuất cách phân loại trạng thái test và defect.
8. Đưa ra điều kiện retest/regression sau khi vendor sửa lỗi.
9. Đánh giá đề nghị ký nghiệm thu khi interface chưa chạy và role admin đang được dùng.
10. Soạn kết luận Accept, Conditional, Reject hoặc Defer kèm lý do và điều kiện.

### 19.1. Gợi ý tự đối chiếu

- Demo chỉ chứng minh happy path được chuẩn bị trên dữ liệu/tài khoản demo. Nó chưa chứng minh giao nhiều đợt, return, credit note, credit hold, data scope, SoD, WMS/bank interface hoặc cấu hình UAT.
- Entry criteria cần test plan, requirement traceability, build/configuration, SIT, environment, role, data, interface, test users, expected results và defect triage.
- Acceptance criteria cần có trạng thái, số lượng, giá trị, đối tượng, thời điểm và side effects cụ thể; tránh câu “hệ thống chạy đúng”.
- Happy path có thể là đơn bán 75 chiếc giao 50+25, một invoice theo policy, thu tiền và đối chiếu AR.
- Negative tests có thể gồm giao vượt số đặt, trả vượt số đã giao, người tạo tự approve, user xem pháp nhân ngoài scope, gửi lại message tạo duplicate, payment ACK nhưng chưa có statement.
- Evidence gồm test ID, user/role, build, document IDs, timestamp, expected/actual result, audit/interface log và report.
- Tester tự thực hiện; business owner xác nhận nghiệp vụ; vendor hỗ trợ kỹ thuật; người ký có thẩm quyền theo governance/hợp đồng.
- Interface chưa chạy và role admin dùng thay role thật là điều kiện test chưa đạt; test tương ứng phải Blocked/Fail tùy nguyên nhân, không được tính Pass.
- Chỉ retest sau fix version đã triển khai lên đúng UAT environment; chạy regression các quy trình phụ thuộc.
- Nếu chưa chứng minh được các luồng trọng yếu, quyết định phù hợp là Defer hoặc Reject theo tiêu chí dự án; không ký chỉ để kịp lịch.

## 20. Checklist nghiệm thu người dùng

### Phạm vi và chuẩn bị

- [ ] UAT scope, test plan và acceptance criteria được business owner duyệt.
- [ ] Requirement traceability matrix liên kết yêu cầu với test case.
- [ ] Environment/build/configuration được xác định và kiểm soát.
- [ ] SIT và các điều kiện kỹ thuật cần thiết đã đạt.
- [ ] Test data đại diện, an toàn và có baseline/reset.
- [ ] Người dùng có role thực tế; không dùng admin thay cho user nghiệp vụ.
- [ ] Vendor demo/PoC được ghi nhận đúng vai trò tham khảo, không tính là UAT sign-off.

### Thực thi và bằng chứng

- [ ] Người dùng tự thao tác theo test script.
- [ ] Có happy path, negative, boundary, exception và recovery tests.
- [ ] Expected/actual result đo được ở từng bước trọng yếu.
- [ ] Evidence có test ID, run ID, user, role, build, document ID và timestamp.
- [ ] Audit, interface, report và side effects được kiểm tra.
- [ ] Blocked/Not Run không bị đánh dấu Pass.
- [ ] Lời xác nhận miệng/email không thay thế test evidence.

### Defect và retest

- [ ] Defect có severity, impact, owner, due date và evidence.
- [ ] Critical/High được xử lý hoặc có quyết định ngoại lệ hợp lệ.
- [ ] Retest chạy trên đúng fix version/environment.
- [ ] Regression bao phủ các quy trình bị ảnh hưởng.
- [ ] Lịch sử Fail, fix và Pass được giữ lại.
- [ ] Workaround và residual risk có owner, expiry và approval.

### Sign-off và quyết định

- [ ] Coverage và kết quả được tổng hợp theo requirement/risk.
- [ ] Business/process owner review kết quả.
- [ ] Security, Finance, IT và data owner xác nhận phần thuộc trách nhiệm.
- [ ] Người ký có thẩm quyền theo governance/hợp đồng.
- [ ] Biên bản nêu rõ Accept/Conditional/Reject/Defer.
- [ ] Điều kiện còn mở có owner, deadline và bằng chứng đóng.
- [ ] UAT sign-off được phân biệt với operational readiness và go-live approval.
- [ ] Evidence package, defect log, runbook và quyết định được bàn giao/lưu trữ.

**Kết quả cần đạt** là doanh nghiệp có thể chứng minh bằng test case và bằng chứng rằng người dùng thật, với role và dữ liệu đại diện, đã tự thực hiện quy trình trên đúng phiên bản ERP và đạt các tiêu chí đã thống nhất. Demo, lời hứa và xác nhận miệng có thể hỗ trợ trao đổi nhưng không thay thế kết quả UAT có thể truy vết và quyết định nghiệm thu đúng thẩm quyền.
