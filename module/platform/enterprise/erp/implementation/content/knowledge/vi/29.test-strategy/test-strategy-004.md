# Điều kiện bắt đầu, kết thúc và mức chất lượng từng vòng test

> **Chương:** Chiến lược kiểm thử  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Xây dựng điều kiện bắt đầu (entry criteria), điều kiện kết thúc (exit criteria) và cổng chất lượng (quality gate) cho từng vòng kiểm thử ERP.
2. Phân biệt tiêu chí hoàn thành test với tiêu chí chấp nhận rủi ro để chuyển giai đoạn.
3. Thiết kế ngưỡng chất lượng riêng cho unit/component, SIT, UAT, regression, performance, security, data migration, cutover và hypercare.
4. Định nghĩa defect severity/priority, tỷ lệ pass, coverage, traceability và giới hạn lỗi còn mở.
5. Quy định bằng chứng, vai trò ký xác nhận, quyền waiver và cơ chế escalation.
6. Đánh giá kết quả test theo tác động nghiệp vụ, tài chính, dữ liệu, bảo mật và khả năng vận hành.
7. Lập báo cáo readiness và đưa ra quyết định go/no-go có căn cứ.

## 2. Vì sao cần entry criteria, exit criteria và quality gate?

Một vòng test có thể chạy đủ test case nhưng vẫn chưa sẵn sàng chuyển bước. Ví dụ, nhóm SIT có thể đạt tỷ lệ pass cao nhưng còn một lỗi tích hợp khiến invoice không cập nhật đúng tài khoản GL. Tương tự, UAT có thể được người dùng đánh giá tốt nhưng chưa kiểm tra quyền phê duyệt hoặc chưa có bằng chứng đối soát dữ liệu.

Ba khái niệm cần được phân biệt:

- **Entry criteria:** điều kiện phải đạt trước khi bắt đầu vòng test, để bảo đảm đầu vào, môi trường, dữ liệu và người tham gia đã sẵn sàng.
- **Exit criteria:** điều kiện phải đạt để tuyên bố vòng test đã hoàn thành theo phạm vi và mục tiêu đã định.
- **Quality gate:** quyết định có cho phép chuyển sang giai đoạn tiếp theo hay không, dựa trên exit criteria, rủi ro còn lại, ngoại lệ và thẩm quyền phê duyệt.

Một vòng test có thể kết thúc về mặt thực thi nhưng không qua quality gate nếu còn rủi ro không chấp nhận được. Ngược lại, việc có một số defect nhỏ chưa đóng không nhất thiết ngăn chuyển giai đoạn nếu chúng đã được đánh giá, có workaround, owner và ngày xử lý được phê duyệt.

**Nguyên tắc:** tiêu chí phải được xác định trước khi chạy test, đo được, có nguồn bằng chứng và gắn với rủi ro nghiệp vụ. Không đặt ngưỡng sau khi đã biết kết quả chỉ để hợp thức hóa việc chuyển bước.

## 3. Cấu trúc của một quality gate

Mỗi gate nên mô tả tối thiểu:

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Gate ID/name | Đang quyết định chuyển qua mốc nào? |
| Scope | Module, pháp nhân, quy trình, interface và loại dữ liệu nào nằm trong phạm vi? |
| Owner | Ai chịu trách nhiệm chuẩn bị và báo cáo kết quả? |
| Entry criteria | Điều kiện nào phải đạt trước khi bắt đầu? |
| Test evidence | Test plan, test case, log, screenshot, report hoặc reconciliation nào phải có? |
| Exit criteria | Điều kiện định lượng và định tính nào phải đạt? |
| Defect threshold | Severity nào được phép còn mở, số lượng tối đa và giới hạn nào? |
| Risk assessment | Rủi ro tồn dư, workaround và ảnh hưởng vận hành là gì? |
| Sign-off | Ai xác nhận kỹ thuật, nghiệp vụ, dữ liệu, bảo mật và vận hành? |
| Decision | Pass, Pass with conditions, Hold hoặc Fail? |
| Waiver/exception | Ai có quyền chấp thuận ngoại lệ, trong thời hạn nào? |

Không dùng một câu “test đã pass” làm bằng chứng cho mọi tiêu chí. Mỗi gate cần truy được từ yêu cầu đến test, kết quả, defect, quyết định và người ký.

## 4. Phân biệt test completion và release readiness

**Test completion** trả lời: các test trong phạm vi đã được thực thi và kết quả đã được ghi nhận chưa?

**Release readiness** trả lời: hệ thống có đủ an toàn, đúng nghiệp vụ và sẵn sàng cho người dùng/vận hành tiếp nhận không?

Ví dụ:

- 98% test case pass nhưng 2% còn lại bao gồm lỗi ghi trùng payment: test execution có thể gần hoàn thành, nhưng không đủ điều kiện go-live.
- 100% test case pass trong môi trường có dữ liệu giả nhưng chưa kiểm thử quyền trên dữ liệu theo pháp nhân: chưa chứng minh được access control.
- UAT pass nhưng chưa có runbook, monitoring, backup/restore evidence hoặc người trực: chưa đủ operational readiness.

Do đó, quality gate cần kết hợp kết quả test với dữ liệu, bảo mật, vận hành, cutover, support và rủi ro còn lại.

## 5. Xác định tiêu chí theo rủi ro

Không phải mọi test case có mức quan trọng như nhau. Trước khi đặt ngưỡng, phân loại:

- **Critical business process:** quy trình ảnh hưởng trực tiếp đến ghi nhận tài chính, thanh toán, giao hàng, tồn kho hoặc nghĩa vụ pháp lý.
- **High risk:** quy trình ảnh hưởng nhiều đơn vị, dữ liệu nhạy cảm, phân quyền hoặc tích hợp trọng yếu.
- **Medium risk:** chức năng quan trọng nhưng có workaround được kiểm soát.
- **Low risk:** lỗi trình bày hoặc tiện ích ít ảnh hưởng kết quả nghiệp vụ.

Mức rủi ro có thể được xác định từ:

1. Tác động nếu lỗi xảy ra.
2. Phạm vi người dùng/pháp nhân/giao dịch bị ảnh hưởng.
3. Khả năng phát hiện trước khi gây hậu quả.
4. Khả năng khôi phục hoặc workaround.
5. Tính nhạy cảm của dữ liệu và yêu cầu kiểm soát.

Không chỉ dùng số lượng defect để đánh giá rủi ro. Một lỗi đơn lẻ có thể nghiêm trọng hơn hàng trăm lỗi giao diện nhỏ.

## 6. Chuẩn hóa defect severity và priority

### 6.1. Severity — mức độ nghiêm trọng

| Mức | Định nghĩa tham khảo | Ví dụ ERP |
|---|---|---|
| **S1 Critical** | Dừng quy trình trọng yếu, sai lệch tài chính nghiêm trọng, mất/rò rỉ dữ liệu hoặc rủi ro không thể chấp nhận | Ghi trùng thanh toán; user không có quyền vẫn xuất được payment file; sai số dư GL trọng yếu |
| **S2 High** | Chức năng trọng yếu bị lỗi, nhiều người dùng/đơn vị bị ảnh hưởng, không có workaround an toàn | Không thể post invoice; không tạo được shipment; sai mapping thuế cho một nhóm giao dịch |
| **S3 Medium** | Một phần chức năng bị ảnh hưởng, có workaround được kiểm soát | Báo cáo phụ thiếu một filter nhưng dữ liệu nguồn đúng |
| **S4 Low** | Ảnh hưởng nhỏ về trình bày/tiện ích, không làm sai dữ liệu hay kiểm soát | Nhãn trường hoặc căn lề không đúng |

Severity được đánh giá theo hậu quả và phạm vi, không theo người báo lỗi hoặc độ khó sửa.

### 6.2. Priority — mức độ ưu tiên xử lý

Priority phản ánh thứ tự xử lý theo thời gian, phụ thuộc thời điểm go-live, workaround, mức ảnh hưởng và dependency. Một S3 có thể có priority cao nếu chặn toàn bộ test kế tiếp; một S2 ở module chưa triển khai có thể được xếp lịch khác nhưng vẫn cần phê duyệt rủi ro trước release.

### 6.3. Defect state

Nên chuẩn hóa trạng thái:

- New / Logged.
- Triaged.
- Assigned.
- In Progress.
- Fixed / Ready for Retest.
- Retest Passed.
- Reopened.
- Deferred / Accepted Risk.
- Closed.

Không đóng defect chỉ vì developer đã sửa. Phải có retest, regression phù hợp và bằng chứng. Nếu deferred, phải có người chấp thuận, lý do, workaround, owner và ngày hết hạn.

## 7. Chỉ số chất lượng và cách tính

### 7.1. Execution progress

\[
\text{Execution Rate}=
\frac{\text{Executed Test Cases}}{\text{Planned Test Cases}}\times100\%
\]

Executed cần được định nghĩa rõ: Passed, Failed và Blocked đã chạy; không tính Not Run. Có thể báo cáo thêm tỷ lệ pass trên số đã thực thi.

### 7.2. Pass rate

\[
\text{Pass Rate}=
\frac{\text{Passed}}{\text{Passed}+\text{Failed}}\times100\%
\]

Blocked và Not Run không được tính như pass. Báo cáo phải nêu mẫu số, phạm vi và lý do blocked/not run để tránh làm đẹp tỷ lệ.

### 7.3. Requirement coverage

\[
\text{Requirement Coverage}=
\frac{\text{Requirements có test liên kết và kết quả}}{\text{Requirements trong scope}}\times100\%
\]

Coverage chỉ cho biết yêu cầu đã có kiểm thử liên kết, không chứng minh chất lượng test hoặc mức độ bao phủ rủi ro.

### 7.4. Defect metrics

Theo dõi:

- Defect theo severity/priority/module/process.
- Open defect và defect aging.
- Defect leakage giữa các vòng test và sau go-live.
- Reopen rate.
- Defect closure rate.
- Defect density theo quy mô phù hợp nếu có dữ liệu đáng tin cậy.
- Defect có workaround và thời gian hết hạn waiver.

### 7.5. Data reconciliation metrics

Với migration và giao dịch tài chính, theo dõi:

- Record count và số record bị từ chối.
- Số lượng duplicate/missing/mismatch.
- Tổng tiền, số lượng và số dư theo currency, pháp nhân và tài khoản.
- Số quan hệ tham chiếu bị thiếu.
- Số open item chưa được đối soát.
- Số lỗi quyền truy cập hoặc sai phạm vi dữ liệu.

Không tuyên bố dữ liệu đạt chỉ vì tổng Nợ bằng tổng Có hoặc tổng record bằng nhau.

## 8. Điều kiện bắt đầu chung (test readiness)

Trước khi mở một vòng test, cần xác nhận:

### 8.1. Phạm vi và yêu cầu

- Scope, module, pháp nhân, quy trình, interface và loại dữ liệu đã được xác định.
- Business requirements, process design và acceptance criteria đã được baseline.
- Test plan, test scenario và test case đã được review.
- Requirement-to-test traceability được thiết lập.
- Test environment và build/version được xác định.
- Các thay đổi ngoài scope có quy trình change control.

### 8.2. Môi trường và cấu hình

- Môi trường đúng phiên bản và cấu hình mục tiêu cho vòng test.
- Interface, endpoint, certificate, service account và scheduler đã sẵn sàng.
- Kết nối giữa các hệ thống liên quan đã được kiểm tra.
- Master data/configuration cần thiết đã nạp và được xác nhận.
- Không có thay đổi không kiểm soát trong thời gian test.
- Có backup/snapshot hoặc cách reset phù hợp.

### 8.3. Dữ liệu test

- Test data có nguồn, owner, scope và expected result.
- Dữ liệu đủ positive, negative, boundary và exception case.
- Dữ liệu nhạy cảm đã được mask/synthetic theo policy.
- Quan hệ master/transaction và trạng thái dữ liệu đúng với kịch bản.
- Có cách reset dữ liệu giữa các lần chạy.
- Không dùng dữ liệu production ngoài quy trình phê duyệt.

### 8.4. Nhân sự và công cụ

- Tester, business SME, process owner và technical owner đã được phân công.
- Quyền truy cập của tester đúng vai trò và scope.
- Test management tool, defect workflow, log và evidence repository sẵn sàng.
- Có lịch test, cửa sổ tích hợp và đầu mối escalation.
- Entry blockers đã được ghi nhận và xử lý.

### 8.5. Build smoke test

Một smoke test tối thiểu cần chứng minh:

- Người dùng đăng nhập được theo role.
- Các ứng dụng/phân hệ trọng yếu mở được.
- Một giao dịch mẫu có thể đi qua đường xử lý chính.
- Interface cơ bản hoạt động.
- Log/monitoring ghi nhận được giao dịch.
- Không có lỗi triển khai làm mọi test tiếp theo vô nghĩa.

Nếu smoke test fail ở thành phần nền tảng, không nên tiếp tục chạy hàng loạt test case phụ thuộc vào thành phần đó.

## 9. Điều kiện kết thúc chung (test exit)

Một vòng test chỉ đủ điều kiện đề nghị đóng khi:

- Các test case trong scope đã có trạng thái cuối rõ ràng.
- Tỷ lệ thực thi/coverage đạt ngưỡng đã phê duyệt.
- Kết quả pass/fail/blocked/not run được báo cáo minh bạch.
- Defect đã được triage, phân severity/priority và có owner.
- Defect vượt ngưỡng không còn mở hoặc đã có quyết định waiver hợp lệ.
- Critical business scenarios đã pass.
- Retest và regression cho các defect đã sửa đạt.
- Dữ liệu và giao dịch trọng yếu đã được đối soát.
- Bằng chứng test được lưu và truy vết được.
- Các rủi ro tồn dư, workaround và dependency được ghi rõ.
- Business/technical owner ký xác nhận theo phạm vi.

Không được tự động xem Blocked hoặc Not Run là Passed. Nếu test bị blocked do môi trường hoặc dependency, phải có đánh giá tác động và quyết định chạy bù.

## 10. Quy định bằng chứng và traceability

### 10.1. Chuỗi truy vết

Mỗi test cần liên kết:

~~~text
Business Requirement
       |
       v
Process / Design / Control
       |
       v
Test Scenario / Test Case
       |
       v
Test Run / Environment / Test Data
       |
       v
Actual Result / Evidence
       |
       v
Defect / Retest / Regression
       |
       v
Quality Gate / Sign-off
~~~

### 10.2. Nội dung test evidence

Tùy loại test, bằng chứng có thể gồm:

- Test case ID, requirement ID và process ID.
- Environment, build/version, test data ID và timestamp.
- Tester identity/role và precondition.
- Expected result và actual result.
- Screenshot/log/API response/report.
- Source/target document IDs và reconciliation output.
- Defect ID nếu fail.
- Retest result và regression run ID.
- Reviewer/sign-off và thời điểm.

Screenshot đơn lẻ không đủ nếu không thể xác định môi trường, dữ liệu, user role, thời điểm và kết quả. Với test tích hợp, cần giữ correlation ID, message ID và transaction reference.

### 10.3. Bảo vệ test evidence

- Lưu trong repository có quyền truy cập phù hợp.
- Mask thông tin cá nhân, bank details, token và dữ liệu nhạy cảm.
- Không sửa screenshot/log sau khi nộp mà không lưu version hoặc lý do.
- Giữ audit của người tải, sửa hoặc xóa bằng chứng.
- Áp dụng retention theo chính sách dự án/tổ chức đã xác nhận.

## 11. Unit test và component test

### 11.1. Mục tiêu

Unit/component test xác minh logic ở phạm vi nhỏ trước khi tích hợp:

- Validation và business rule.
- Tính toán giá, thuế, chiết khấu, phân bổ.
- Mapping và transformation.
- Role/authorization rule ở component.
- Error handling và retry logic.
- API contract và schema validation.

### 11.2. Entry criteria

- Code/configuration đã hoàn thành và review.
- Component/build đúng version.
- Test data và expected result đã chuẩn bị.
- Dependency được mock/stub hoặc môi trường component đã sẵn sàng.
- Developer/QA xác định các trường hợp positive, negative và boundary.

### 11.3. Exit criteria

- Tất cả test bắt buộc trong component scope đã thực thi.
- Không còn S1/S2 chưa giải quyết.
- Business rule trọng yếu có test và đạt.
- Coverage đạt ngưỡng dự án đã thống nhất, nếu đo được và có ý nghĩa.
- Lỗi đã sửa được retest.
- Build artifact và test report được lưu.

Không đặt một tỷ lệ code coverage duy nhất làm bằng chứng chất lượng. Coverage cao vẫn có thể thiếu assertion, thiếu test dữ liệu biên hoặc không kiểm tra đúng kết quả nghiệp vụ.

## 12. System Integration Test (SIT)

### 12.1. Mục tiêu

SIT xác minh các hệ thống/phân hệ phối hợp đúng qua API, event, batch, file hoặc middleware. Phạm vi thường gồm:

- ERP với CRM, WMS, MES, HRIS, bank và e-invoice.
- P2P, O2C, record-to-report và các quy trình liên phòng ban.
- Master data, reference data và transaction data.
- Mapping, error handling, retry, duplicate, ordering và reconciliation.
- Authentication, authorization và service account.

### 12.2. Entry criteria

- Build tích hợp được deploy và smoke test pass.
- Interface contract/schema/version đã được baseline.
- Endpoint, credential, certificate và routing được xác nhận.
- Master data và mapping đủ cho test scope.
- Test data có source/target key và expected result.
- Các hệ thống phụ thuộc sẵn sàng hoặc có stub được phê duyệt.
- Log, correlation ID và monitoring hoạt động.

### 12.3. Exit criteria

- Các end-to-end integration scenarios trọng yếu pass.
- Không còn S1/S2 về mất, trùng hoặc sai dữ liệu/giao dịch.
- Error handling, retry và idempotency được kiểm thử.
- Message ordering/version và partial failure được kiểm soát.
- Source/target reconciliation đạt trong ngưỡng được phê duyệt.
- Các interface có trạng thái, owner, SLA và runbook.
- Không còn integration backlog không có owner.

SIT pass không đồng nghĩa người dùng đã chấp nhận quy trình. Business acceptance thuộc UAT.

## 13. User Acceptance Test (UAT)

### 13.1. Mục tiêu

UAT xác nhận giải pháp hỗ trợ đúng công việc và kiểm soát mà business owner cần. Người dùng nghiệp vụ hoặc SME chịu trách nhiệm kiểm thử, với hỗ trợ của QA/functional team.

UAT nên dựa trên:

- Kịch bản thực tế theo vai trò và pháp nhân.
- Quy trình đầu-cuối và tình huống ngoại lệ.
- Phê duyệt, SoD và phân quyền.
- Báo cáo, chứng từ, đối soát và khả năng tra cứu.
- Workaround, thao tác vận hành và hỗ trợ người dùng.

### 13.2. Entry criteria

- SIT đã qua gate hoặc các ngoại lệ được phê duyệt rõ.
- Quy trình và acceptance criteria đã được business owner xác nhận.
- UAT environment/data/role đã sẵn sàng.
- Người dùng chủ chốt và lịch test được xác nhận.
- Test case phản ánh vai trò, scope, ngày hiệu lực và nghiệp vụ thật.
- Defect từ SIT có impact assessment và workaround nếu còn mở.

### 13.3. Exit criteria

- Critical business journeys pass.
- Người dùng xác nhận output, chứng từ, báo cáo và quyền.
- Không còn S1/S2 chưa được giải quyết hoặc chấp thuận theo quy trình rủi ro.
- Các lỗi S3/S4 còn lại có owner, workaround, target date và business acceptance.
- Các tình huống negative/exception đã được kiểm tra.
- Bằng chứng UAT và danh sách known issues hoàn chỉnh.
- Business Process Owner ký chấp nhận trong phạm vi của họ.

Không yêu cầu mọi người dùng phải đồng ý mọi chi tiết giao diện. UAT đánh giá khả năng hoàn thành công việc, tính đúng đắn và kiểm soát; preference có thể được ghi nhận thành backlog riêng.

## 14. Regression test

### 14.1. Mục tiêu

Regression test xác minh thay đổi code/configuration, sửa defect hoặc triển khai patch không làm hỏng chức năng đã hoạt động. Phạm vi có thể gồm:

- Test case từng fail đã được sửa.
- Quy trình liên quan tới component thay đổi.
- Interface và downstream process.
- Role, approval, report và batch job có phụ thuộc.
- Critical business journeys cần chạy định kỳ.

### 14.2. Entry criteria

- Change/build đã được xác định và deploy đúng môi trường.
- Impact analysis nêu component, interface, data object và quy trình bị ảnh hưởng.
- Defect fix/change ticket đã review.
- Regression suite và test data sẵn sàng.
- Có baseline để so kết quả trước/sau.

### 14.3. Exit criteria

- Test case liên quan trực tiếp đến change pass.
- Critical regression suite pass.
- Không có defect mới S1/S2 do change.
- Các lỗi cũ đã sửa được retest.
- Test bị bỏ qua có lý do và impact assessment.
- Kết quả so sánh baseline được lưu.

Không cần chạy lại toàn bộ suite cho mọi thay đổi nhỏ nếu impact analysis chứng minh được phạm vi, nhưng các luồng trọng yếu và dependency phải được lựa chọn có căn cứ.

## 15. Performance, load và volume test

### 15.1. Mục tiêu

Performance test xác minh hệ thống đáp ứng tải và thời gian phản hồi trong điều kiện sử dụng dự kiến:

- Concurrent users và transaction throughput.
- Batch window và thời gian xử lý cuối ngày/cuối kỳ.
- Khối lượng dữ liệu lớn và tăng trưởng.
- API latency, queue lag và database contention.
- Thời gian chạy payroll, MRP, costing, close và báo cáo.
- Hành vi khi peak load hoặc tải tăng đột biến.

### 15.2. Entry criteria

- Non-functional requirements (NFR) và SLA được baseline.
- Workload model, user profile, concurrency và volume đã được xác định.
- Môi trường có cấu hình đủ đại diện hoặc khác biệt đã được định lượng.
- Dataset đại diện về số lượng, độ phân bố và quan hệ.
- Monitoring/APM/logging được bật.
- Test window và giới hạn tải được thống nhất với owner hạ tầng.

### 15.3. Exit criteria

- Response time/throughput đạt mục tiêu đã duyệt ở workload quy định.
- Batch hoàn tất trong cửa sổ nghiệp vụ.
- Không có lỗi dữ liệu hoặc transaction loss dưới tải.
- CPU, memory, database, storage, queue và connection pool trong ngưỡng.
- Không có leak hoặc suy giảm kéo dài sau peak.
- Có kết quả stress/soak và capacity assessment khi thuộc phạm vi.
- Bottleneck và action owner được ghi nhận.

Không đưa ngưỡng response time chung cho mọi hệ thống. Một truy vấn màn hình, posting journal, chạy MRP và export hàng triệu dòng có đặc tính khác nhau; NFR phải gắn với transaction type và tải dự kiến.

## 16. Security, access control và SoD test

### 16.1. Mục tiêu

Kiểm tra người dùng và service account chỉ được làm đúng chức năng, scope và thời điểm được phép:

- Authentication, MFA/SSO và session.
- Role, data scope, field masking và row-level access.
- SoD giữa maker/checker/approver/releaser.
- Privileged/emergency access.
- API permission, service account và credential.
- Audit log, export/download và truy cập dữ liệu nhạy cảm.

### 16.2. Entry criteria

- Role catalog, access matrix và SoD rules đã được duyệt.
- User/role/test identity và data scope được chuẩn bị.
- Test data có bản ghi trong và ngoài phạm vi.
- API/service account và endpoint được cấu hình.
- Security test plan, test authorization và evidence repository sẵn sàng.

### 16.3. Exit criteria

- Positive test chứng minh quyền cần thiết hoạt động.
- Negative test chứng minh truy cập ngoài scope bị từ chối.
- Không còn S1/S2 về bypass quyền, lộ dữ liệu hoặc SoD.
- Maker không thể tự approve/export giao dịch thuộc phạm vi cấm.
- Leaver/mover và effective date được kiểm thử.
- Audit log ghi actor, action, timestamp và scope.
- Các finding còn lại được Security/Control Owner đánh giá và ký.

Không dùng kết quả “login thành công” làm bằng chứng authorization. Phải thử cả hành động và bản ghi cụ thể.

## 17. Data migration và reconciliation test

### 17.1. Mục tiêu

Migration test chứng minh dữ liệu chuyển sang ERP mới đầy đủ, chính xác, có quan hệ và sử dụng được:

- Master/reference data.
- Open items AR/AP.
- Opening balances GL.
- Inventory, lot/serial và valuation.
- Fixed assets và accumulated depreciation.
- Transaction/history cần chuyển.
- Mapping, transformation, duplicate handling và rejected records.

### 17.2. Entry criteria

- Data scope, source system và cut-off đã được xác nhận.
- Mapping specification và data owner approval sẵn sàng.
- Data profiling/cleansing có kết quả.
- Target configuration, master dependency và migration object sẵn sàng.
- Reconciliation rule, tolerance và sign-off owner đã thống nhất.
- Trial load được thực hiện trong môi trường phù hợp.
- Có backup/snapshot và run log.

### 17.3. Exit criteria

- Record count theo loại, pháp nhân và trạng thái khớp hoặc sai lệch được giải thích/phê duyệt.
- Tổng giá trị theo currency/account/period khớp trong tolerance được duyệt.
- Key/identity mapping và referential integrity đạt.
- Không có duplicate hoặc missing critical records.
- Open items khớp theo chứng từ, đối tác, hạn và số dư.
- GL-to-subledger reconciliation đạt.
- Rejected records có owner và kế hoạch xử lý; critical records không được bỏ qua.
- Data Owner và Finance ký xác nhận.

Không dùng tổng số record hoặc trial balance cân làm tiêu chí duy nhất. Cần đối chiếu cấp record, khóa, chứng từ, pháp nhân, currency và quan hệ.

## 18. Cutover rehearsal và production readiness

### 18.1. Mục tiêu

Cutover rehearsal xác minh nhóm dự án có thể thực hiện chuyển đổi theo runbook trong cửa sổ thời gian đã cam kết và có thể quay lui khi cần.

### 18.2. Entry criteria

- Cutover plan/runbook đã được baseline.
- Dependency, owner, thời lượng và thứ tự task đã xác định.
- Final migration scripts, batch và interface đã được thử.
- Freeze window, delta strategy và offline transaction process rõ.
- Backup/restore/rollback đã được diễn tập.
- Người ra quyết định go/no-go và escalation contacts sẵn sàng.
- Business sign-off và known issue list được cập nhật.

### 18.3. Exit criteria

- Các task trọng yếu hoàn tất trong cửa sổ đã định hoặc có quyết định rõ.
- Final delta được nạp và đối soát.
- Interface, scheduler, role, certificate và monitoring hoạt động.
- Smoke test production-like pass.
- Rollback window và recovery time còn đủ theo kế hoạch.
- Offline transaction register được đối soát.
- Cutover evidence, timestamp và người thực hiện được lưu.
- Steering Committee/authorized owner quyết định go/no-go.

Không tuyên bố cutover rehearsal pass chỉ vì runbook hoàn thành về mặt kỹ thuật. Phải chứng minh dữ liệu, giao dịch, quyền và khả năng phục hồi.

## 19. Hypercare và post-go-live validation

### 19.1. Mục tiêu

Hypercare xác minh hệ thống hoạt động ổn định sau go-live, các giao dịch đầu tiên đúng và vấn đề phát sinh được xử lý nhanh.

### 19.2. Entry criteria

- Go-live được phê duyệt.
- Support roster, escalation và service desk sẵn sàng.
- Monitoring/dashboard/alert hoạt động.
- Known issue, workaround và owner được công bố.
- Runbook, backup, restore và incident process đã bàn giao.
- Business users và super users biết kênh hỗ trợ.

### 19.3. Exit criteria

- Critical business cycles đầu tiên hoàn tất và đối soát đạt.
- Không còn incident/defect critical mở.
- Defect backlog còn lại có owner, priority và kế hoạch.
- SLA/availability/latency nằm trong ngưỡng đã duyệt.
- Interface backlog, batch failure và reconciliation variance được kiểm soát.
- Quyền, audit, backup và support process được xác nhận.
- Business/IT Operations chấp nhận chuyển sang vận hành thường xuyên.

Không kết thúc hypercare chỉ dựa trên số ngày đã trôi qua. Cần dựa vào các chu kỳ nghiệp vụ thực tế, ví dụ payment run, shipment, payroll, month-end close hoặc reconciliation đã hoàn tất.

## 20. Bảng tổng hợp quality gate theo vòng test

| Vòng | Entry trọng yếu | Exit trọng yếu | Người xác nhận chính |
|---|---|---|---|
| Unit/Component | Code/config review, build, test data | Logic trọng yếu pass, không còn S1/S2 | Developer/Component Owner |
| SIT | Interface, environment, master data, mapping sẵn sàng | E2E integration pass, error handling và reconciliation đạt | Integration Lead + Process Owner |
| UAT | SIT gate đạt, user/data/role sẵn sàng | Critical journeys pass, known issues được chấp nhận | Business Process Owner |
| Regression | Change/build và impact analysis sẵn sàng | Critical regression pass, không phát sinh S1/S2 | QA/Test Lead + Change Owner |
| Performance | NFR/workload/environment được baseline | SLA/throughput/batch window đạt, không mất dữ liệu | Technical/Operations Owner |
| Security/SoD | Role matrix và test identities sẵn sàng | Positive/negative tests pass, không còn bypass trọng yếu | Security + Control Owner |
| Migration | Scope/mapping/cut-off/reconciliation rule sẵn sàng | Key-level và GL/subledger reconciliation đạt | Data Owner + Finance |
| Cutover rehearsal | Runbook, owner, rollback và freeze plan sẵn sàng | Task, final delta, smoke test và recovery đạt | Cutover Manager + Steering Committee |
| Hypercare | Go-live approved, support/monitoring sẵn sàng | Chu kỳ nghiệp vụ ổn định và business sign-off | Business Owner + IT Operations |

Bảng là khung tham khảo. Dự án cần bổ sung module, pháp nhân, interface, dữ liệu và tiêu chí riêng theo mức độ rủi ro.

## 21. Ví dụ thiết lập ngưỡng định lượng

### 21.1. Vì sao cần ngưỡng định lượng?

Các câu như “đa số test đã pass”, “ít defect” hoặc “dữ liệu gần đúng” không đủ để ra quyết định. Cần định nghĩa:

- Mẫu số và phạm vi tính.
- Ngưỡng đạt.
- Cách xử lý blocked/not run.
- Severity nào không được phép còn mở.
- Tolerance được phép cho dữ liệu nào và ai phê duyệt.
- Thời điểm đo và nguồn report.

### 21.2. Ví dụ ngưỡng cho một vòng UAT

Giả sử scope có 200 test case:

| Chỉ số | Ngưỡng minh họa | Ghi chú |
|---|---:|---|
| Execution rate | ≥ 95% | Blocked/Not Run không tính là đã pass |
| Pass rate | ≥ 98% trên số đã thực thi | Báo riêng fail và blocked |
| Critical journeys | 100% pass | Không dùng tỷ lệ trung bình thay thế |
| S1/S2 open | 0 | Không cho waiver thông thường |
| S3 open | Có thể tồn tại | Có workaround, owner, due date và business acceptance |
| Requirement coverage | 100% requirement trọng yếu | Trace tới test và evidence |

Đây chỉ là ví dụ để minh họa cách định nghĩa gate, không phải ngưỡng mặc định cho mọi ERP. Một dự án có yêu cầu pháp lý hoặc thanh toán trọng yếu có thể cần điều kiện chặt hơn; một vòng exploratory test có thể dùng chỉ số khác.

### 21.3. Ví dụ migration reconciliation

Giả sử có 10.000 supplier/customer records và 2.500 open items:

- Record count phải được đối chiếu theo loại, pháp nhân và trạng thái.
- Critical master key không được thiếu hoặc ghép nhầm.
- Open item phải khớp theo chứng từ, đối tác, currency, due date và residual amount.
- Tổng GL/subledger phải khớp theo tài khoản và currency, theo tolerance đã phê duyệt.
- Sai lệch chỉ được chấp nhận khi có record-level exception, owner và quyết định.

Không chấp nhận quy tắc “sai lệch dưới 1%” nếu không xác định rõ 1% của trường nào, tác động gì và ai có thẩm quyền chấp thuận.

### 21.4. Tách hard gate và soft metric

- **Hard gate:** điều kiện bắt buộc, không được bù bằng tỷ lệ pass tổng. Ví dụ không còn S1, không có payment duplicate, không có bypass quyền, GL/subledger trọng yếu đã đối soát.
- **Soft metric:** chỉ số theo dõi xu hướng và mức trưởng thành. Ví dụ tỷ lệ pass tổng, average defect age, thời gian phản hồi.

Một soft metric tốt không thể bù cho một hard gate bị fail.

## 22. Waiver và chấp nhận rủi ro tồn dư

### 22.1. Khi nào có thể xem xét waiver?

Waiver chỉ xem xét cho lỗi không vi phạm hard gate, có tác động hiểu rõ và có kiểm soát bù khả thi. Không dùng waiver để hợp thức hóa:

- Sai lệch tài chính trọng yếu chưa đối soát.
- Ghi nhận trùng hoặc mất giao dịch.
- Truy cập trái phép hoặc rò rỉ dữ liệu nhạy cảm.
- Bypass SoD hoặc phê duyệt thanh toán không hợp lệ.
- Không có khả năng phục hồi/rollback cần thiết.
- Nghĩa vụ pháp lý chưa được đáp ứng.

### 22.2. Nội dung waiver

Một waiver cần:

- Waiver ID và defect/test IDs.
- Mô tả lỗi, severity, phạm vi và nguyên nhân.
- Tác động nghiệp vụ/tài chính/dữ liệu/bảo mật.
- Workaround và kiểm soát bù.
- Owner chịu trách nhiệm.
- Ngày hết hạn và kế hoạch khắc phục.
- Approver có thẩm quyền.
- Bằng chứng và điều kiện đóng.

### 22.3. Không có phê duyệt ngầm

Không phản hồi, không tham dự cuộc họp hoặc không ghi nhận ý kiến không được hiểu là đồng ý. Nếu thiếu người có thẩm quyền ký, gate ở trạng thái Hold cho tới khi có quyết định.

### 22.4. Re-open gate

Gate đã pass có thể phải mở lại khi:

- Có thay đổi code/config ảnh hưởng phạm vi.
- Phát hiện defect nghiêm trọng mới.
- Migration delta làm thay đổi số dư/dữ liệu đã ký.
- Security finding cho thấy quyền thực tế vượt scope.
- Production issue chứng minh test evidence không đại diện.
- Waiver hết hạn hoặc workaround không còn hiệu lực.

Phải đánh giá impact, chọn regression/retest và cập nhật quyết định gate.

## 23. Vai trò và sign-off

| Vai trò | Trách nhiệm trong quality gate |
|---|---|
| Test Manager/QA Lead | Quản lý test plan, execution, defect, coverage và báo cáo |
| Functional/Technical Lead | Xác nhận cấu hình, logic, tích hợp và fix |
| Business Process Owner | Xác nhận quy trình và kết quả nghiệp vụ |
| Data Owner/Finance | Xác nhận migration, số dư, open items và reconciliation |
| Security/Control Owner | Xác nhận access, SoD, dữ liệu nhạy cảm và audit |
| IT Operations | Xác nhận môi trường, monitoring, backup, support và recovery |
| Cutover Manager | Điều phối task, dependency, thời gian và evidence |
| Steering Committee/Authorized Approver | Quyết định chuyển giai đoạn, go/no-go hoặc chấp nhận rủi ro theo thẩm quyền |

### 23.1. Nội dung sign-off

Biên bản gate nên ghi:

- Gate ID, scope, build/version và thời điểm.
- Test plan/run IDs và báo cáo coverage.
- Kết quả pass/fail/blocked/not run.
- Defect theo severity/priority và tuổi lỗi.
- Reconciliation, security và performance evidence nếu liên quan.
- Known issues, waiver, workaround và risk owner.
- Quyết định Pass, Pass with Conditions, Hold hoặc Fail.
- Người ký, vai trò, phạm vi chấp thuận và timestamp.

Không yêu cầu một người ký thay mọi chuyên môn. Finance phải xác nhận phần số dư; Security xác nhận quyền; Business Owner xác nhận quy trình; IT Operations xác nhận khả năng vận hành.

## 24. Tình huống thực hành: quyết định qua gate UAT

 > **Tình huống giả định:** Dự án ERP đang đánh giá UAT exit gate cho quy trình P2P và O2C. Bộ UAT có 200 test case. Nhóm đã thực thi 190; trong đó 184 pass, 6 fail, 10 chưa chạy. Sáu lỗi gồm một S1 do có nguy cơ gửi lặp payment sau timeout, một S2 do không chặn invoice khi thiếu approval, bốn S3 về báo cáo/hiển thị. Các luồng PO–GR–invoice và sales order–shipment–invoice đã pass; kiểm thử quyền maker-checker còn blocked vì chưa có test identity đúng scope.

### 24.1. Câu hỏi

1. Tính execution rate và pass rate theo mẫu số đã định nghĩa.
2. Vì sao tỷ lệ pass cao không đủ để qua gate?
3. Những lỗi nào là hard blocker và vì sao?
4. Điều kiện nào cần hoàn tất để đề nghị đóng UAT và qua gate?
5. Nếu bốn S3 có workaround, cần thông tin gì để xem xét chuyển giai đoạn?
6. Ai cần ký xác nhận phần nghiệp vụ, bảo mật và vận hành?

### 24.2. Gợi ý tự đối chiếu

1. Execution rate = 190/200 = 95%. Pass rate = 184/190 ≈ 96,84%. Không tính 10 test chưa chạy vào số pass.
2. Vì còn S1/S2, test quyền bị blocked và các điều kiện trọng yếu chưa chứng minh được. Tỷ lệ trung bình không phản ánh mức độ nghiêm trọng.
3. S1 payment duplicate và S2 thiếu approval là hard blocker. Quyền maker-checker chưa test cũng là khoảng trống kiểm soát cần giải quyết trước khi UAT chấp nhận.
4. Khắc phục/retest các lỗi trọng yếu, cấp test identity đúng scope, xác minh SoD/export gate, hoàn thiện test data, environment và acceptance criteria.
5. Defect ID, impact, workaround, owner, due date, risk assessment và business approver. Không được có rủi ro tài chính/kiểm soát không chấp nhận.
6. Business Process Owner ký nghiệp vụ; Security/Control Owner ký quyền; Finance/Data Owner ký đối soát; IT Operations ký môi trường/monitoring; Test Manager tổng hợp và Steering/authorized approver quyết định gate.

## 25. Bộ test kiểm tra chính quality gate

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| QG-01 | Entry criteria còn thiếu môi trường hoặc test data | Gate không cho bắt đầu; ghi blocker và owner |
| QG-02 | Smoke test fail ở login/interface trọng yếu | Dừng test phụ thuộc, xử lý nền tảng trước |
| QG-03 | Test case ở trạng thái Blocked | Không tính là Passed; có reason và impact |
| QG-04 | Test case Not Run | Không tính vào pass rate; có kế hoạch chạy bù hoặc waiver |
| QG-05 | Còn defect S1 | Gate Fail/Hold; không chuyển giai đoạn thông thường |
| QG-06 | Còn defect S2 ảnh hưởng quy trình trọng yếu | Gate Hold cho tới khi sửa hoặc quyết định theo hard gate đã duyệt |
| QG-07 | Còn defect S3 có workaround | Chỉ xem xét conditional pass nếu owner, due date và acceptance rõ |
| QG-08 | Pass rate đạt nhưng critical journey fail | Gate không đạt |
| QG-09 | Requirement chưa có test/evidence | Coverage gap; không tuyên bố coverage hoàn chỉnh |
| QG-10 | Retest pass nhưng chưa chạy regression liên quan | Chưa đóng defect/change |
| QG-11 | UAT pass nhưng chưa có business sign-off | Chưa qua UAT gate |
| QG-12 | Migration tổng cân nhưng key-level mismatch | Migration gate không đạt |
| QG-13 | Security login pass nhưng negative access test fail | Security gate không đạt |
| QG-14 | Performance đạt ở tải thấp, chưa chạy workload baseline | Chưa đủ evidence performance |
| QG-15 | Cutover runbook hoàn tất nhưng rollback chưa thử | Cutover readiness chưa đạt |
| QG-16 | Hypercare hết ngày dự kiến nhưng payment run chưa đối soát | Chưa đủ điều kiện kết thúc hypercare |
| QG-17 | Waiver không có approver/expiry | Waiver không hợp lệ |
| QG-18 | Gate đã pass nhưng có change ảnh hưởng scope | Reassess impact và mở lại test/gate liên quan |
| QG-19 | Báo cáo pass rate không nêu mẫu số | Report không đủ để ra quyết định |
| QG-20 | Evidence không có environment/build/tester/time | Evidence không đủ khả năng truy vết |

## 26. Mẫu báo cáo quality gate

Một báo cáo ngắn có thể dùng cấu trúc:

~~~text
QUALITY GATE: UAT-EXIT-P2P-O2C
Decision date/time:
Environment/build:
Scope/legal entities/processes:
Test plan/run IDs:

ENTRY STATUS:
- Ready items:
- Exceptions:

EXECUTION:
- Planned:
- Executed:
- Passed:
- Failed:
- Blocked:
- Not Run:
- Execution rate:
- Pass rate:
- Requirement coverage:

DEFECTS:
- S1 open:
- S2 open:
- S3 open:
- S4 open:
- Retest/regression status:

QUALITY EVIDENCE:
- Critical business journeys:
- Integration/reconciliation:
- Security/SoD:
- Performance:
- Data quality:
- Operations/cutover readiness:

OPEN RISKS / WAIVERS:
- Defect/waiver ID:
- Impact/workaround:
- Owner/due date:
- Approver/expiry:

DECISION:
- Pass / Pass with Conditions / Hold / Fail
- Conditions and next gate:

SIGN-OFF:
- Test Manager:
- Business Process Owner:
- Data/Finance Owner:
- Security/Control Owner:
- IT Operations:
- Authorized decision maker:
~~~

Không để trống trường quan trọng rồi vẫn đánh dấu Pass. Nếu một mục không thuộc scope, ghi Not Applicable và lý do.

## 27. Các quyết định gate và cách xử lý

| Decision | Khi sử dụng | Điều kiện tiếp theo |
|---|---|---|
| **Pass** | Tất cả hard gate và exit criteria đạt | Được chuyển giai đoạn trong scope đã duyệt |
| **Pass with Conditions** | Chỉ còn rủi ro được phép chấp nhận, có kiểm soát và owner | Theo dõi điều kiện, due date và bằng chứng đóng |
| **Hold** | Thiếu evidence, dependency, sign-off hoặc cần thêm kiểm tra | Không chuyển bước cho tới khi giải quyết |
| **Fail** | Có hard gate fail hoặc rủi ro không chấp nhận | Sửa nguyên nhân, retest và trình gate lại |

Không dùng Pass with Conditions để vượt hard gate như duplicate payment, sai số dư trọng yếu, quyền truy cập trái phép hoặc không có phương án phục hồi cần thiết. Những trường hợp này phải được giải quyết trước khi chuyển bước.

### 27.1. Escalation

Khi gate không đạt:

1. Test Manager công bố kết quả và phạm vi ảnh hưởng.
2. Defect Owner đưa root cause, phương án sửa và estimate.
3. Business/Technical Owner đánh giá tác động và workaround.
4. Risk/Control Owner xác định có hard gate hay không.
5. Steering/authorized approver quyết định Hold, Fail, re-test hoặc waiver hợp lệ.
6. Lập lại lịch và điều kiện trình gate.

Không tự hạ severity hoặc sửa threshold để đạt gate mà không có change approval.

## 28. Sai lầm thường gặp khi thiết lập test gate

| Sai lầm | Hệ quả | Cách phòng tránh |
|---|---|---|
| Đặt entry/exit sau khi đã chạy test | Tiêu chí bị điều chỉnh theo kết quả | Baseline gate trước test |
| Dùng pass rate làm chỉ số duy nhất | Lỗi critical bị che bởi số lượng test nhỏ | Hard gate theo rủi ro và critical journey |
| Tính Blocked/Not Run như pass | Tạo báo cáo sai | Công bố rõ mẫu số và trạng thái |
| Một ngưỡng cho mọi vòng test | Không phản ánh mục tiêu từng vòng | Gate riêng cho SIT/UAT/performance/security/migration |
| Đóng defect khi developer báo fixed | Không chứng minh sửa đúng | Retest và regression evidence |
| Cho phép S1/S2 tồn tại vì workaround | Rủi ro trọng yếu đi vào production | Hard gate và authority rõ |
| Không kiểm tra negative access | Bỏ sót quyền vượt phạm vi | Positive/negative authorization tests |
| Dùng tổng GL cân làm đủ migration acceptance | Sai key hoặc sai chứng từ không bị phát hiện | Key/document/subledger reconciliation |
| Sign-off chung chung | Không rõ ai chịu trách nhiệm | Ký theo domain và scope |
| Waiver không có expiry | Rủi ro tồn tại vô thời hạn | Owner, expiry, compensating control |
| Không mở lại gate sau change | Evidence cũ không còn đại diện | Impact analysis và regression |
| Kết thúc hypercare theo lịch | Chưa hoàn tất chu kỳ nghiệp vụ | Gate theo payment/payroll/close/reconciliation |

## 29. Checklist tổng hợp cho chiến lược test

- [ ] Mỗi vòng test có mục tiêu, scope, owner và gate riêng.
- [ ] Entry criteria được baseline trước khi bắt đầu.
- [ ] Exit criteria có thể đo và gắn với yêu cầu/rủi ro.
- [ ] Hard gate và soft metric được phân biệt.
- [ ] Severity/priority và defect lifecycle được chuẩn hóa.
- [ ] Test case có requirement/process traceability.
- [ ] Environment, build, test data, role và dependency được xác nhận.
- [ ] Smoke test pass trước khi chạy test quy mô lớn.
- [ ] Blocked/Not Run được báo cáo riêng, không tính như pass.
- [ ] Critical business journeys có tiêu chí 100% pass nếu đã xác định là hard gate.
- [ ] SIT có kiểm thử end-to-end, retry, duplicate và reconciliation.
- [ ] UAT có business owner, negative/exception case và sign-off.
- [ ] Regression dựa trên impact analysis và critical suite.
- [ ] Performance test dựa trên workload/NFR đã baseline.
- [ ] Security test gồm scope, SoD, export, privileged access và negative tests.
- [ ] Migration test đối chiếu key, record, document, value và GL/subledger.
- [ ] Cutover rehearsal chứng minh final delta, runbook và rollback.
- [ ] Hypercare exit dựa trên chu kỳ nghiệp vụ thực tế và operational sign-off.
- [ ] Waiver có impact, workaround, owner, approver và expiry.
- [ ] Evidence truy được environment, build, user, data, result và timestamp.
- [ ] Sign-off phân định business, data/finance, security, technical và operations.
- [ ] Gate decision có Pass/Conditional/Hold/Fail, lý do và điều kiện tiếp theo.
- [ ] Có cơ chế mở lại gate khi change hoặc defect mới làm thay đổi rủi ro.

**Điểm cốt lõi:** Một vòng test chỉ được chuyển qua gate khi đầu vào đã sẵn sàng, kết quả được đo đúng, lỗi trọng yếu được xử lý, bằng chứng truy vết đầy đủ và người có thẩm quyền chấp nhận phần rủi ro còn lại. Entry criteria bảo vệ chất lượng đầu vào; exit criteria xác nhận kết quả; quality gate quyết định có đủ an toàn để tiến bước hay không. Mỗi vòng ERP cần ngưỡng riêng theo mục tiêu và rủi ro, đặc biệt với dữ liệu tài chính, phân quyền, tích hợp và cutover.
