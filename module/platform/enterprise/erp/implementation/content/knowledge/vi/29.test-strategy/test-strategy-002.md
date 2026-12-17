# Ma trận bao phủ yêu cầu, gap, quyền và kiểm soát

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích mục đích của ma trận truy vết và bao phủ kiểm thử (Requirements Traceability and Test Coverage Matrix) trong dự án triển khai ERP.
2. Liên kết yêu cầu nghiệp vụ với fit-gap, quy trình mục tiêu, cấu hình, tích hợp, dữ liệu, vai trò/quyền, kiểm soát, test case và bằng chứng nghiệm thu.
3. Xây dựng định danh và cấu trúc ma trận để quản lý quan hệ một-nhiều, nhiều-nhiều, phiên bản và thay đổi.
4. Phân biệt requirement coverage, test design coverage, execution coverage, pass rate và defect closure; đọc các chỉ số mà không tạo cảm giác bao phủ giả.
5. Phân loại gap và xác định cách kiểm thử tương ứng cho cấu hình chuẩn, thay đổi quy trình, extension, tích hợp, báo cáo, migration và bảo mật.
6. Thiết kế coverage cho chức năng, quy trình đầu-cuối, dữ liệu, interface, role, SoD, kiểm soát nội bộ và yêu cầu phi chức năng.
7. Ưu tiên kiểm thử theo rủi ro, xác định test condition, positive/negative/boundary test và kiểm thử hồi quy.
8. Quản lý test data, môi trường, dependency, bằng chứng, defect và retest để kết quả có thể tái lập.
9. Đánh giá tác động khi yêu cầu, gap, mapping, role hoặc cấu hình thay đổi.
10. Thiết lập tiêu chí vào/ra từng vòng kiểm thử và lập báo cáo độ bao phủ phục vụ quyết định UAT, cutover và nghiệm thu ERP.

Bài thuộc chương **Chiến lược kiểm thử** của **ERP_IMPLEMENTATION**. Module bao gồm lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Ma trận bao phủ giúp chứng minh mọi yêu cầu trong phạm vi đều có cách xác minh phù hợp, gap đã được xử lý có chủ đích, quyền và kiểm soát được kiểm tra, và kết quả có bằng chứng. Một bộ test case dài chưa chắc bao phủ tốt nếu không biết nó kiểm tra yêu cầu nào, rủi ro nào và kết quả nào chứng minh được yêu cầu đã đạt.

## 1. Vì sao cần ma trận bao phủ trong dự án ERP?

ERP liên kết nhiều quy trình và cấu phần. Một thay đổi ở dữ liệu chủ có thể ảnh hưởng đơn mua, nhận hàng, hóa đơn, tồn kho, công nợ và sổ cái. Một yêu cầu quyền có thể ảnh hưởng UI, API, workflow, báo cáo và tích hợp. Nếu kiểm thử theo từng màn hình hoặc từng module riêng lẻ, các điểm giao giữa phòng ban có thể không được kiểm tra.

Ma trận bao phủ tạo một đường truy vết xuyên suốt:

**Yêu cầu → Fit-gap → Thiết kế/quy trình/cấu hình → Vai trò và kiểm soát → Test condition/test case → Kết quả/bằng chứng → Defect/retet → Sign-off.**

Ma trận giúp:
- Chứng minh yêu cầu nào đã có test và yêu cầu nào chưa.
- Tìm gap chưa có phương án hoặc phương án chưa được kiểm thử.
- Xác định quyền, SoD và kiểm soát nội bộ được kiểm tra ở đâu.
- Phát hiện test case trùng lặp hoặc không gắn với yêu cầu.
- Đánh giá tác động khi yêu cầu hoặc thiết kế thay đổi.
- Ưu tiên test theo rủi ro và dependency.
- Tạo cơ sở cho UAT, cutover và nghiệm thu.
- Bàn giao cho vận hành biết kiểm soát nào phải tiếp tục theo dõi.

### 1.1. Ma trận không thay thế tài liệu nguồn

Ma trận là chỉ mục truy vết và trạng thái. Nó không thay thế:
- Business requirement/specification.
- Fit-gap log và quyết định xử lý gap.
- Process map, solution design và configuration workbook.
- Interface mapping và API/EDI contract.
- Data migration mapping và reconciliation rules.
- Role catalogue, SoD matrix và access design.
- Control description và approval evidence.
- Test case chi tiết, execution log và defect record.

Mỗi dòng ma trận nên tham chiếu tới định danh và phiên bản của tài liệu gốc. Không sao chép toàn bộ nội dung requirement vào một bảng lớn rồi để nhiều bản khác nhau cùng tồn tại.

### 1.2. Ma trận là quan hệ nhiều-nhiều

Một yêu cầu có thể cần nhiều test case: happy path, boundary, negative, role, interface và regression. Một test case có thể xác minh nhiều yêu cầu nếu các yêu cầu cùng được thực hiện trong một luồng, nhưng phải ghi rõ assertion nào chứng minh từng yêu cầu.

Ví dụ:
- REQ-P2P-012 yêu cầu hóa đơn chỉ được ghi nhận sau matching.
- Test case TC-P2P-021 có thể kiểm tra PO–receipt–invoice matching.
- TC-P2P-022 kiểm tra invoice mismatch bị hold.
- TC-SEC-008 kiểm tra AP Clerk không tự duyệt hóa đơn.
- TC-INT-014 kiểm tra dữ liệu receipt đến từ interface được liên kết đúng PO.

Không chỉ gắn TC-P2P-021 vào REQ-P2P-012 rồi tuyên bố mọi khía cạnh đã được bao phủ. Cần xem từng điều kiện chấp nhận có test tương ứng không.

## 2. Mô hình truy vết từ yêu cầu đến bằng chứng

Một mô hình đủ dùng cho dự án có thể gồm các lớp sau:

| Lớp | Đối tượng | Ví dụ ID | Câu hỏi cần trả lời |
|---|---|---|---|
| Business need | Mục tiêu/động lực | BN-P2P-001 | Vì sao cần thay đổi? |
| Requirement | Yêu cầu được phê duyệt | REQ-P2P-012 | Hệ thống/quy trình phải làm gì? |
| Fit-gap | Kết quả so với chuẩn ERP | GAP-P2P-004 | Chuẩn đáp ứng đến đâu, còn thiếu gì? |
| Design/configuration | Giải pháp mục tiêu | DES-P2P-008 | Sẽ cấu hình hoặc thay đổi thế nào? |
| Process/control | Quy trình và kiểm soát | CTRL-P2P-003 | Ai làm, ai duyệt, kiểm soát nào áp dụng? |
| Role/access | Vai trò và phạm vi quyền | ROLE-AP-CLERK | Ai được thực hiện thao tác nào? |
| Data/interface | Dữ liệu và tích hợp | MAP-PO-002 / INT-PO-001 | Dữ liệu đi từ đâu đến đâu? |
| Test condition | Điều kiện cần kiểm tra | COND-P2P-019 | Điều gì có thể sai hoặc cần chứng minh? |
| Test case | Kịch bản cụ thể | TC-P2P-021 | Thực hiện bước nào, kỳ vọng gì? |
| Execution | Lần chạy kiểm thử | RUN-UAT-004 | Chạy ở môi trường, build và dữ liệu nào? |
| Evidence | Bằng chứng | EVD-004-021 | Kết quả được chứng minh bằng gì? |
| Defect | Sai lệch | DEF-ERP-032 | Điều gì không đạt và xử lý ra sao? |
| Acceptance | Quyết định nghiệm thu | SIGN-P2P-001 | Ai chấp nhận và phạm vi nào? |

Không bắt buộc mọi dự án phải dùng đúng tên ID ví dụ. Cần thống nhất một quy ước, tránh ID thay đổi khi di chuyển dòng hoặc đổi tên file.

### 2.1. Hướng truy vết hai chiều

- **Forward traceability:** từ requirement đi tới design, test, execution và evidence. Dùng để tìm yêu cầu chưa có test.
- **Backward traceability:** từ test/result đi ngược về requirement và business risk. Dùng để phát hiện test không có mục tiêu hoặc yêu cầu không có owner.
- **Change impact traceability:** từ một requirement/design/role thay đổi, tìm tất cả test, report, interface, dữ liệu và tài liệu bị ảnh hưởng.

Ma trận tốt phải hỗ trợ cả ba hướng. Nếu chỉ biết test case liên kết requirement nào mà không thể biết requirement nào chưa có test, việc quản lý độ bao phủ sẽ khó tin cậy.

## 3. Phân loại yêu cầu trước khi lập coverage

Không phải mọi yêu cầu đều được xác minh bằng cùng một kiểu test.

### 3.1. Yêu cầu chức năng

Mô tả hệ thống hoặc quy trình phải thực hiện điều gì:
- Tạo, sửa, duyệt, ghi sổ hoặc hủy chứng từ.
- Tính giá, thuế, chiết khấu hoặc số lượng.
- Xử lý trạng thái và workflow.
- Tìm kiếm, lọc, drill-down và xuất báo cáo.
- Xử lý lỗi và ngoại lệ.

Cách xác minh: functional test, process test, integration test, UAT và regression.

### 3.2. Yêu cầu phi chức năng

Mô tả chất lượng hoặc giới hạn:
- Hiệu năng và thông lượng.
- Độ sẵn sàng và khả năng phục hồi.
- Bảo mật và phân quyền.
- Khả năng mở rộng.
- Tính dễ sử dụng và khả năng truy cập.
- Khả năng audit, retention và phục hồi dữ liệu.

Cách xác minh: performance/load test, security test, resilience/DR test, usability review và audit evidence.

### 3.3. Yêu cầu dữ liệu và migration

Ví dụ:
- Khóa nguồn ánh xạ duy nhất sang đối tượng đích.
- Số dư và khoản mở khớp tại cut-off.
- UOM, currency, trạng thái và due date được chuyển đúng.
- Rerun không tạo duplicate.
- Có thể truy ngược target record về source key.

Cách xác minh: mapping test, profiling, sample test, reconciliation, duplicate/idempotency test và migration rehearsal.

### 3.4. Yêu cầu tích hợp

Ví dụ:
- Thông điệp được gửi đúng endpoint/đối tác.
- Timeout không tạo chứng từ trùng.
- ACK kỹ thuật phân biệt với business response.
- Payload sai bị từ chối đúng.
- Response đến muộn được liên kết đúng request.
- Event sai thứ tự không làm lùi trạng thái.

Cách xác minh: contract test, interface/SIT, negative test, retry/idempotency test, monitoring test và end-to-end reconciliation.

### 3.5. Yêu cầu bảo mật, quyền và kiểm soát

Ví dụ:
- User chỉ xem dữ liệu trong pháp nhân được cấp.
- Maker không tự approve cùng giao dịch.
- Service account không gọi API ngoài scope.
- Thay đổi tài khoản ngân hàng cần phê duyệt độc lập.
- Quyền khẩn cấp có thời hạn và hậu kiểm.

Cách xác minh: role/function coverage, effective access analysis, positive/negative UI/API test, SoD analysis và control evidence.

### 3.6. Yêu cầu báo cáo

Ví dụ:
- KPI có định nghĩa và công thức được duyệt.
- Grain không làm nhân đôi dữ liệu.
- Tổng báo cáo khớp nguồn có thẩm quyền.
- Refresh timestamp và data latency hiển thị.
- Row/field/export security được thực thi.

Cách xác minh: report data test, formula test, reconciliation, security test và UAT.

## 4. Phân loại fit-gap và liên kết cách kiểm thử

Fit-gap là bước so sánh quy trình/yêu cầu với khả năng ERP chuẩn và quyết định cách xử lý. Mỗi gap phải có trạng thái và phương án, không chỉ ghi “không đáp ứng”.

| Phân loại | Ý nghĩa | Hướng xử lý | Bằng chứng kiểm thử chính |
|---|---|---|---|
| FIT / Standard | ERP chuẩn đáp ứng | Dùng chức năng chuẩn | Standard process/config test |
| Configuration gap | Cần cấu hình để đáp ứng | Thiết lập parameter/workflow/rule | Configuration test và regression |
| Process gap | Quy trình hiện tại cần thay đổi | Thống nhất quy trình mục tiêu | Process walkthrough/UAT |
| Extension gap | Cần mở rộng hoặc phát triển | Thiết kế extension có kiểm soát | Unit, integration, regression, security |
| Integration gap | Cần kết nối hệ thống khác | Interface/API/EDI design | Contract/SIT/E2E/retry |
| Data gap | Dữ liệu nguồn/đích chưa phù hợp | Cleansing, mapping, migration | Data quality/mapping/reconciliation |
| Reporting gap | Thiếu chỉ tiêu hoặc đầu ra | Semantic/report design | Formula, grain, reconciliation, UAT |
| Security/control gap | Quyền hoặc kiểm soát chưa đáp ứng | Role, SoD, workflow, audit | Access negative test/control test |
| Deferred/out of scope | Được hoãn hoặc ngoài phạm vi | Ghi quyết định và tác động | Scope verification, dependency control |

### 4.1. Không để gap ở trạng thái mơ hồ

Mỗi gap cần có:
- Gap ID và requirement liên quan.
- Mô tả chuẩn ERP hiện có và phần thiếu.
- Business impact/risk.
- Phương án xử lý được duyệt.
- Owner và approver.
- Chi phí/effort và dependency nếu cần.
- Ngày hiệu lực/version.
- Test condition và test case.
- Tiêu chí đóng.
- Nếu deferred: phạm vi không triển khai, rủi ro và chấp nhận của người có thẩm quyền.

Gap chưa có quyết định không thể được coi là đã giải quyết. Nếu requirement bị chuyển out of scope, cần ghi rõ ai phê duyệt và tác động tới quy trình, kiểm soát và báo cáo.

### 4.2. Một requirement có thể có nhiều gap

Ví dụ yêu cầu phê duyệt đơn mua theo hạn mức:
- GAP-001: workflow chuẩn chưa hỗ trợ ma trận duyệt theo category.
- GAP-002: approver thay thế khi người duyệt vắng mặt chưa được định nghĩa.
- GAP-003: báo cáo đơn vượt hạn mức chưa có.
- GAP-004: quyền buyer tự sửa sau duyệt cần được chặn.

Mỗi gap có phương án khác nhau và cần test riêng. Không đóng toàn bộ requirement chỉ vì workflow cơ bản đã chạy.

## 5. Cấu trúc ma trận bao phủ

Ma trận có thể được lưu trong công cụ quản lý test, ALM, spreadsheet được kiểm soát hoặc repository. Công cụ không quan trọng bằng định nghĩa trường, tính nhất quán và trách nhiệm cập nhật.

### 5.1. Trường tối thiểu của ma trận

| Trường | Mô tả |
|---|---|
| Matrix Row ID | Định danh dòng truy vết |
| Requirement ID/version | Yêu cầu và phiên bản |
| Requirement type | Functional, NFR, data, integration, security, report… |
| Process/module | Quy trình và module ERP |
| Business owner | Người xác nhận yêu cầu |
| Priority/criticality | Ưu tiên và mức ảnh hưởng |
| Fit-gap ID/status | Gap liên quan và quyết định |
| Design/config ID | Thiết kế hoặc cấu hình đáp ứng |
| Data/interface ID | Mapping, object hoặc interface liên quan |
| Role/control ID | Role, SoD rule hoặc control liên quan |
| Acceptance criteria ID | Điều kiện phải đạt |
| Test condition ID | Điều kiện kiểm thử |
| Test case ID/version | Kịch bản kiểm thử |
| Test level | Unit, SIT, E2E, UAT, security… |
| Test data ID | Bộ dữ liệu hoặc fixture |
| Environment/build | Môi trường và phiên bản |
| Execution status | Not Run, Pass, Fail, Blocked, N/A… |
| Evidence reference | Tham chiếu bằng chứng |
| Defect ID/status | Lỗi liên quan |
| Retest/regression | Kết quả chạy lại |
| Coverage status | Covered, Partial, Not Covered, Exempt |
| Sign-off/approver | Người xác nhận và ngày |

Không cần nhồi mọi trường vào một sheet duy nhất nếu công cụ hỗ trợ các bảng quan hệ. Có thể tách Requirement, Gap, Design, Test Case, Execution, Evidence và Defect rồi nối bằng ID. Tránh nhập tay cùng một thông tin ở nhiều nơi.

### 5.2. Quy ước ID

Ví dụ:
- REQ-P2P-001: yêu cầu nghiệp vụ P2P.
- GAP-P2P-004: gap liên quan.
- DES-P2P-007: thiết kế.
- ROLE-AP-CLERK: vai trò AP Clerk.
- CTRL-P2P-003: kiểm soát.
- COND-P2P-011: điều kiện kiểm thử.
- TC-P2P-021: test case.
- EVD-UAT-021: bằng chứng.
- DEF-ERP-032: defect.

ID nên ổn định, không dùng số dòng trong spreadsheet làm định danh. Khi đổi tên hoặc chuyển công cụ, giữ nguyên ID hoặc có bảng cross-reference.

### 5.3. Quan hệ và cardinality

- Một requirement → nhiều gap/design/test.
- Một gap → một hoặc nhiều requirement.
- Một test case → một hoặc nhiều requirement, nhưng phải có assertion theo từng requirement.
- Một execution → một test case version, một build, một environment và một test data set.
- Một defect → có thể ảnh hưởng nhiều requirement và test case.
- Một control → nhiều test condition; một test có thể kiểm tra nhiều control nếu độc lập được chứng minh.

Khi test case được tái sử dụng, phải kiểm tra nó còn phù hợp với phiên bản requirement và cấu hình hiện tại không. Không tự động coi test case cũ là coverage hợp lệ sau một thay đổi lớn.

## 6. Xác định test condition và test case từ acceptance criteria

Không bắt đầu bằng việc nghĩ ra test case theo màn hình. Hãy phân rã từng acceptance criterion thành điều kiện có thể kiểm tra.

### 6.1. Ví dụ requirement

**REQ-P2P-012:** Hệ thống chỉ cho phép ghi nhận hóa đơn nhà cung cấp khi hóa đơn đã được đối chiếu với đơn mua và phiếu nhận theo quy tắc matching được phê duyệt.

Acceptance criteria:
- AC-01: PO, receipt và invoice tham chiếu đúng cùng dòng nghiệp vụ.
- AC-02: số lượng hóa đơn không vượt lượng đủ điều kiện theo tolerance đã duyệt.
- AC-03: chênh lệch giá vượt ngưỡng phải đưa vào hold.
- AC-04: AP Clerk không thể tự phê duyệt hóa đơn do mình nhập.
- AC-05: log ghi nhận người nhập, người duyệt và kết quả matching.
- AC-06: hóa đơn bị hold có owner và lý do xử lý.

Từ đó tạo test conditions:
- Đối chiếu thành công.
- Thiếu receipt.
- Sai PO reference.
- Số lượng vượt tolerance.
- Chênh lệch giá vượt ngưỡng.
- Người nhập thử tự duyệt.
- User khác pháp nhân truy cập.
- Log/audit thiếu hoặc sai.
- Hóa đơn hold không có owner.
- Retry interface không tạo duplicate.

### 6.2. Mẫu test case

Một test case nên có:
- Test case ID/version và mục tiêu.
- Requirement/acceptance criteria liên quan.
- Preconditions và quyền user.
- Environment/build.
- Test data/setup.
- Steps.
- Expected result cho từng bước/assertion.
- Actual result.
- Pass/fail/blocked.
- Evidence reference.
- Tester/reviewer và thời điểm.
- Defect ID nếu fail.

Expected result phải cụ thể. “Hệ thống chạy đúng” không phải expected result. Ví dụ: “Invoice INV-100 có trạng thái Blocked; không tạo bút toán AP; reason code PRICE_VARIANCE; người dùng AP Clerk không có nút/API approve; audit log ghi user và timestamp.”

## 7. Đo lường độ bao phủ đúng cách

Một dự án có thể báo 100% test case đã viết nhưng chỉ kiểm tra một phần yêu cầu. Cần tách các chỉ số.

### 7.1. Requirement coverage

\[
RequirementCoverage=
\frac{\text{Số requirement in-scope có ít nhất một test phù hợp}}
{\text{Tổng requirement in-scope}}
\times100\%
\]

Chỉ tính covered khi test case gắn với acceptance criteria và có cách xác minh phù hợp. Nếu requirement có sáu acceptance criteria nhưng mới test hai, requirement chỉ nên là Partial.

### 7.2. Acceptance-criteria coverage

\[
ACCoverage=
\frac{\text{Số acceptance criteria có test case phù hợp}}
{\text{Tổng acceptance criteria in-scope}}
\times100\%
\]

Chỉ số này chi tiết hơn requirement coverage và giúp phát hiện test chỉ bao phủ happy path.

### 7.3. Test design và execution coverage

\[
TestDesignCoverage=
\frac{\text{Test condition đã có test case}}
{\text{Tổng test condition đã xác định}}
\times100\%
\]

\[
ExecutionCoverage=
\frac{\text{Test case có kết quả Pass hoặc Fail}}
{\text{Tổng test case dự kiến chạy trong vòng}}
\times100\%
\]

Nên báo thêm **Attempt Coverage** để thể hiện các test case đã được đưa vào xử lý nhưng bị chặn trước khi có kết quả kiểm thử:

\[
AttemptCoverage=
\frac{\text{Pass + Fail + Blocked}}
{\text{Tổng test case dự kiến chạy trong vòng}}
\times100\%
\]

Test case Pass/Fail/Blocked đều có thể đã executed, nhưng Blocked không phải là kết quả đạt.

### 7.4. Pass rate và defect closure

\[
PassRate=
\frac{\text{Test execution Pass}}
{\text{Test execution Pass + Fail}}
\times100\%
\]

Cần báo riêng Blocked, Not Run, N/A và retest. Không loại Fail khỏi mẫu số chỉ vì defect đã được tạo.

\[
DefectClosureRate=
\frac{\text{Defect đã đóng sau retest}}
{\text{Defect đến hạn xử lý trong phạm vi}}
\times100\%
\]

Phải định nghĩa severity, trạng thái và kỳ đo. Defect “Resolved” chưa chắc đã “Closed”; cần retest và xác nhận theo quy trình.

### 7.5. Coverage theo rủi ro

Không phải mọi requirement có trọng số như nhau. Có thể dùng risk score để ưu tiên:

\[
RiskScore=Likelihood\timesImpact
\]

Chấm likelihood và impact từ 1 đến 5 là một cách đơn giản. Ví dụ:
- 1–4: thấp.
- 5–9: trung bình.
- 10–16: cao.
- 17–25: rất cao.

Các khoảng này là ví dụ; tổ chức phải phê duyệt cách chấm và ngưỡng. Có thể tính risk-weighted coverage:

\[
RiskWeightedCoverage=
\frac{\sum RiskWeight\ \text{của requirement được bao phủ đầy đủ}}
{\sum RiskWeight\ \text{của requirement in-scope}}
\times100\%
\]

Không để risk-weighted coverage thay thế coverage tuyệt đối của yêu cầu bắt buộc. Một requirement critical chưa test vẫn phải hiện rõ là chưa bao phủ, dù tổng weighted score cao.

### 7.6. Ví dụ đọc chỉ số

Nếu có 100 requirement in-scope:
- 90 có test case.
- 5 có test một phần.
- 5 chưa có test.

Requirement coverage đầy đủ là 90%, partial là 5%, not covered là 5%. Không báo 100% chỉ vì 95 requirement có ít nhất một test.

Nếu có 200 test case dự kiến:
- 160 Pass.
- 10 Fail.
- 10 Blocked.
- 20 Not Run.

Execution coverage là (160+10)/200 = 85%. Attempt coverage là (160+10+10)/200 = 90%. Pass rate trên kết quả Pass/Fail là 160/170 ≈ 94,1%. Báo cáo phải trình bày cả Blocked và Not Run; không chỉ đưa pass rate.

## 8. Bao phủ quy trình đầu-cuối và liên phòng ban

ERP không chỉ là các module độc lập. Test strategy cần các kịch bản xuyên qua nhiều phòng ban.

### 8.1. Procure-to-Pay (P2P)

Một luồng P2P có thể gồm:
1. Tạo yêu cầu mua.
2. Phê duyệt yêu cầu.
3. Tạo và duyệt PO.
4. Gửi PO cho nhà cung cấp.
5. Nhận hàng và cập nhật tồn.
6. Nhận hóa đơn.
7. Matching PO–receipt–invoice.
8. Duyệt và ghi nhận AP.
9. Đề nghị/phê duyệt thanh toán.
10. Đối chiếu ngân hàng và GL.

Coverage phải gồm:
- Quyền maker-checker ở từng bước.
- PO/receipt/invoice relationship.
- Nhận một phần và hóa đơn một phần.
- Sai giá/số lượng và hold.
- Interface timeout/duplicate.
- Posting và subledger-to-GL reconciliation.
- Trạng thái chứng từ và audit.

### 8.2. Order-to-Cash (O2C)

Một luồng O2C có thể gồm:
1. Tạo/kiểm tra customer.
2. Tạo sales order.
3. Credit/price approval.
4. Giữ hàng và giao hàng.
5. Xác nhận giao một phần/đủ.
6. Lập hóa đơn.
7. Ghi nhận AR.
8. Thu tiền và phân bổ.
9. Đối chiếu AR/GL.

Test cần kiểm tra:
- Hạn mức tín dụng và hold.
- Giá/chiết khấu và quyền duyệt.
- UOM và số lượng.
- Delivery/invoice quantity.
- Customer/site/partner mapping.
- Payment on account và partial receipt.
- Aging và báo cáo quản trị.

### 8.3. Record-to-Report (R2R)

Coverage nên nối:
- Subledger transactions.
- Journal posting.
- Chart of accounts và dimensions.
- Period close.
- Accrual/adjustment.
- Reconciliation.
- Financial statements.
- Audit trail và quyền đóng/mở kỳ.

Một bút toán cân Nợ/Có vẫn cần kiểm tra tài khoản, pháp nhân, kỳ, nguồn và người duyệt.

### 8.4. Inventory và Warehouse

Bao phủ:
- Receipt, putaway, transfer, picking, issue và return.
- Lot/serial, expiry, quality status.
- UOM conversion.
- Cycle count và adjustment.
- Inventory valuation và GL posting.
- Warehouse/location scope.
- Interface và thiết bị nếu nằm trong phạm vi.

### 8.5. Cross-process test

Ví dụ một thay đổi item base UOM có thể ảnh hưởng:
- Item master.
- PO quantity và price.
- Receipt.
- Stock balance.
- Sales order.
- Delivery.
- Invoice.
- Inventory valuation.

Ma trận impact phải liên kết các requirement và test case ở tất cả quy trình liên quan, không chỉ test master data.

## 9. Bao phủ gap, cấu hình và extension

Mỗi phương án xử lý gap cần có cách chứng minh.

### 9.1. Standard/Fit

- Xác định chức năng chuẩn và phiên bản ERP.
- Kiểm tra cấu hình được chọn.
- Chạy happy path, negative và boundary.
- Kiểm tra không có cấu hình khác làm thay đổi hành vi.

### 9.2. Configuration

- Liên kết requirement với configuration item.
- Test giá trị tham số và workflow.
- Test quyền thay đổi cấu hình.
- Test sau transport/release.
- Chạy regression các quy trình phụ thuộc.

### 9.3. Process change

- Có process owner phê duyệt quy trình mục tiêu.
- Kiểm thử vai trò, handoff, SLA và ngoại lệ.
- Kiểm tra hướng dẫn người dùng và readiness.
- Không chỉ test hệ thống; cần xác minh quy trình thực tế có thể thực hiện.

### 9.4. Extension/customization

- Unit test logic.
- Interface/contract test.
- Security/authorization test.
- Error handling và logging.
- Performance test nếu có tác động.
- Regression sau upgrade/transport.
- Kiểm tra không bypass validation/workflow chuẩn.

### 9.5. Deferred/out of scope

- Có phê duyệt phạm vi.
- Có danh sách chức năng không triển khai.
- Đánh giá ảnh hưởng đến dependency, báo cáo, kiểm soát và vận hành.
- Có workaround nếu cần và owner.
- Không đưa test case vào phạm vi rồi đánh dấu N/A mà không có lý do.

## 10. Bao phủ dữ liệu và migration

Test data là một chiều coverage riêng. Cần chứng minh mapping và số dư được kiểm tra bằng mẫu có đại diện và ngoại lệ.

### 10.1. Nhóm test dữ liệu

- Master data: customer, supplier, item, organization, account.
- Transaction data: order, invoice, receipt, delivery, journal.
- Open items: AR/AP, payment on account, open PO.
- Opening balances: GL, inventory, fixed asset, bank.
- Reference/crosswalk: UOM, currency, tax, status, chart of accounts.
- Data quality: null, duplicate, invalid, out-of-range.
- Relationships: header-line, parent-child, source-target key.
- Security/privacy: trường nhạy cảm, quyền xem và export.

### 10.2. Coverage mẫu

Không chỉ đo số lượng record mẫu. Đo số rule/nhánh dữ liệu đã được thử:
- Happy path.
- Null/blank.
- Boundary.
- Duplicate.
- Invalid reference.
- Historical/closed.
- Partial transaction.
- Currency/UOM conversion.
- High-value/high-risk.
- Cross-entity relationship.

Mỗi mapping rule quan trọng cần có expected result độc lập và record-level evidence.

### 10.3. Đối soát và rerun

- Count theo trạng thái.
- Unique source key và target key.
- Amount/quantity theo chiều.
- Due date/status.
- Parent-child relationships.
- Subledger–GL.
- Rerun/idempotency.
- Rejected/quarantined record.

Không dùng tổng hợp toàn doanh nghiệp để thay thế đối soát từng đối tác, kho, tài khoản hoặc pháp nhân.

## 11. Bao phủ tích hợp

Một interface cần được kiểm tra từ contract tới tác động nghiệp vụ cuối cùng.

### 11.1. Các chiều test

- Schema và mandatory fields.
- Authentication/authorization.
- Mapping và transformation.
- Reference data.
- Success response và business rejection.
- Timeout, retry và idempotency.
- Duplicate message.
- Out-of-order event.
- Partial result.
- Rate limit và throttling.
- Monitoring, alert, dead-letter.
- Reconciliation giữa sender/middleware/target.

### 11.2. Ví dụ timeout sau khi đích commit

Ma trận cần liên kết:
- Requirement: cùng business key/cùng payload không tạo chứng từ trùng.
- Interface design: business key và payload fingerprint.
- Control: durable idempotency/target lookup.
- Test: đích tạo đơn nhưng response mất, request được gửi lại.
- Expected: trả lại target document ID cũ.
- Evidence: log phía gửi, middleware và chứng từ đích.
- Defect: nếu có duplicate, liên kết với các request và target documents bị ảnh hưởng.

ACK kỹ thuật không được dùng làm bằng chứng business success. Test phải chứng minh trạng thái chứng từ tại hệ thống đích.

## 12. Bao phủ role, quyền và SoD

Quyền là một phần của coverage, không phải bước cấu hình xong rồi bỏ qua.

### 12.1. Role-to-function matrix

Mỗi chức năng nên được liên kết với:
- Role.
- Action (read/create/update/approve/post/pay/export/admin).
- Object.
- Organization scope.
- Điều kiện hoặc hạn mức.
- SoD rule.
- Test case dương tính/âm tính.

Ví dụ:
- AP Clerk: tạo invoice, không duyệt invoice do mình nhập.
- AP Approver: duyệt invoice của người khác trong phạm vi.
- Treasury Operator: tạo payment proposal, không release.
- Treasury Approver: duyệt/release theo thẩm quyền.
- Auditor: read-only, không thay đổi dữ liệu.

### 12.2. Test quyền dương tính và âm tính

Positive test chứng minh user hợp lệ thực hiện được đúng thao tác. Negative test chứng minh user không đủ quyền bị từ chối và không tạo side effect.

Cần thử:
- UI.
- API/OData/REST.
- Import/batch.
- Workflow action.
- Export/report.
- Quyền kế thừa từ group.
- Service account.
- Admin/break-glass.
- Phạm vi pháp nhân, kho, sales org.

Ẩn nút trên UI không chứng minh API bị chặn. Phải kiểm tra enforcement ở server hoặc tầng có thẩm quyền.

### 12.3. SoD và kiểm soát bù trừ

Liên kết:
- SoD Rule ID.
- User/role conflict.
- Preventive control.
- Detective control.
- Compensating control.
- Owner/approver/expiry.
- Test evidence.

Nếu chấp nhận xung đột có điều kiện, phải test kiểm soát bù trừ: báo cáo có chạy, reviewer độc lập có xem, ngoại lệ có escalation và bằng chứng có lưu. Chỉ có dòng “manager review” trong thiết kế không đủ để chứng minh kiểm soát hoạt động.

## 13. Bao phủ kiểm soát nội bộ

Mỗi control cần được kiểm tra cả thiết kế lẫn hiệu lực vận hành.

### 13.1. Phân biệt design effectiveness và operating effectiveness

- **Design effectiveness:** kiểm soát được thiết kế để ngăn hoặc phát hiện đúng rủi ro chưa?
- **Operating effectiveness:** kiểm soát có thực sự được thực hiện đúng người, đúng tần suất, đúng phạm vi và có bằng chứng không?

Ví dụ, workflow yêu cầu approver độc lập là thiết kế phòng ngừa. Kiểm thử cấu hình chứng minh maker không thể approve cùng chứng từ. Báo cáo kiểm soát phát hiện hàng tháng cần có bằng chứng đã được reviewer xem và xử lý.

### 13.2. Ma trận control coverage

| Control ID | Rủi ro | Kiểm soát | Loại | Test condition | Bằng chứng |
|---|---|---|---|---|---|
| CTRL-P2P-001 | Tạo supplier giả | Maker-checker cho supplier master | Preventive | Maker thử tự approve | Log bị từ chối |
| CTRL-P2P-002 | Chuyển tiền sai | Phê duyệt thay đổi bank detail độc lập | Preventive | Người tạo thay đổi thử duyệt | Workflow/audit |
| CTRL-AP-003 | Ghi nhận invoice sai | PO–receipt–invoice matching | Preventive | Quantity/price mismatch | Hold reason |
| CTRL-AP-004 | Thanh toán trùng | Duplicate invoice/payment check | Preventive/Detective | Gửi lại cùng invoice reference | Duplicate alert |
| CTRL-GL-005 | Bút toán không hợp lệ | Journal approval và period control | Preventive | User không có quyền thử post | Server denial/audit |
| CTRL-INV-006 | Thất thoát kho | Phê duyệt điều chỉnh và review chênh lệch | Preventive/Detective | Tạo adjustment và kiểm tra review | Approval/count log |

### 13.3. Evidence và người kiểm tra

Bằng chứng cần có:
- Control ID/version.
- Test case và execution.
- User/role hoặc service account.
- Thời điểm và environment.
- Expected/actual.
- Log hoặc báo cáo.
- Reviewer và kết luận.
- Defect/action nếu không đạt.

Người thiết kế hoặc thực hiện kiểm soát không nên là người duy nhất xác nhận độc lập hiệu lực của kiểm soát trọng yếu.

## 14. Bao phủ yêu cầu phi chức năng

Một requirement NFR cần được chuyển thành ngưỡng đo được.

| Nhóm NFR | Ví dụ yêu cầu | Cách kiểm tra |
|---|---|---|
| Performance | P95 báo cáo dưới ngưỡng được duyệt | Performance test |
| Throughput | Interface xử lý số request/giây mục tiêu | Load test |
| Availability | Dịch vụ sẵn sàng trong giờ nghiệp vụ | Monitoring/availability test |
| Recovery | RTO/RPO theo yêu cầu | Backup/restore/DR rehearsal |
| Security | Quyền theo role, row, field | Security/penetration/access test |
| Auditability | Truy vết thay đổi và phê duyệt | Audit log test |
| Scalability | Giữ SLA khi volume tăng | Volume/stress test |
| Usability | Người dùng hoàn thành tác vụ mục tiêu | UAT/usability test |
| Data retention | Lưu và truy xuất theo policy | Retention/restore test |
| Interoperability | Interface tương thích schema/contract | Contract/integration test |

Không ghi NFR chung chung như “hệ thống nhanh”, “bảo mật tốt”. Cần giá trị, điều kiện đo, tải, môi trường, thời điểm và người phê duyệt.

## 15. Ưu tiên theo rủi ro và thiết kế bộ test

### 15.1. Đánh giá rủi ro

Có thể chấm:
- Likelihood: khả năng xảy ra.
- Impact: tác động về tài chính, vận hành, pháp lý, dữ liệu hoặc bảo mật.
- Detectability: khả năng phát hiện trước khi gây hậu quả, nếu mô hình đánh giá của tổ chức có sử dụng yếu tố này.

Một cách đơn giản:
\[
RiskScore=Likelihood\times Impact
\]

Với thang 1–5, score tối đa 25. Ngưỡng phân loại phải do dự án phê duyệt. Không dùng điểm số để tự động hạ mức một yêu cầu bắt buộc pháp lý hoặc kiểm soát trọng yếu.

### 15.2. Ưu tiên test

Ưu tiên cao:
- Giao dịch tiền, thanh toán, công nợ và sổ cái.
- Master data và mapping khóa.
- Quyền phê duyệt, SoD và privileged access.
- Tích hợp có retry hoặc side effect.
- Migration/opening balance/cutover.
- Quy trình liên phòng ban và dữ liệu lớn.
- Khả năng phục hồi và audit.

Ưu tiên trung bình/thấp có thể dành cho chức năng ít tác động, nhưng vẫn phải đáp ứng acceptance criteria và scope đã duyệt.

### 15.3. Kỹ thuật thiết kế test

- Equivalence partitioning: chia dữ liệu thành nhóm có hành vi tương đương.
- Boundary value analysis: kiểm tra sát ngưỡng.
- Decision table: kiểm tra tổ hợp điều kiện.
- State transition: kiểm tra chuyển trạng thái.
- Pairwise/combinatorial: giảm tổ hợp nhưng vẫn bao phủ tương tác có rủi ro.
- Error guessing dựa trên lỗi lịch sử.
- End-to-end scenario: xác minh luồng nghiệp vụ liên phòng ban.
- Negative/security test: chứng minh hành động bị cấm không thể thực hiện.

Không chọn kỹ thuật chỉ vì dễ viết test. Chọn theo bản chất requirement và rủi ro.

## 16. Test data, môi trường và dependency

### 16.1. Test data

Bộ dữ liệu phải có:
- Happy path.
- Giá trị biên.
- Null/blank.
- Duplicate.
- Invalid reference.
- Trạng thái lịch sử.
- Giao dịch một phần.
- Nhiều currency/UOM nếu áp dụng.
- Pháp nhân/kho/role khác nhau.
- Dữ liệu nhạy cảm được mask hoặc tạo giả lập.

Ghi test data ID, nguồn tạo, thời điểm, trạng thái và cách reset. Không dùng dữ liệu production có thông tin cá nhân hoặc tài chính nhạy cảm trong môi trường không được phê duyệt.

### 16.2. Môi trường

Mỗi execution cần ghi:
- Environment name.
- Build/release/transport version.
- Configuration version.
- Interface endpoint và version.
- Mapping/role/rule version.
- Test data set.
- Thời điểm chạy.
- Dependency đã sẵn sàng chưa.

Kết quả từ môi trường khác cấu hình không thể mặc nhiên dùng thay bằng chứng của môi trường nghiệm thu.

### 16.3. Dependency

Một test có thể bị blocked vì:
- Master data chưa nạp.
- Interface đối tác chưa sẵn sàng.
- Workflow chưa cấu hình.
- Role chưa cấp.
- Kỳ kế toán chưa mở.
- Test data bị khóa hoặc đã dùng.
- Dịch vụ ngoài không khả dụng.

Blocked phải có reason, owner, expected resolution và ngày chạy lại. Không chuyển Blocked thành Pass hoặc N/A chỉ để đóng báo cáo.

## 17. Quản lý execution, defect và retest

### 17.1. Trạng thái execution

Một bộ trạng thái tham khảo:
- Not Run.
- Ready.
- In Progress.
- Pass.
- Fail.
- Blocked.
- Not Applicable (có lý do và phê duyệt).
- Retest Pending.
- Retest Pass/Fail.

Không dùng một trường trạng thái cho cả test case design và từng lần execution. Một test case có thể Pass ở build trước và Fail ở build mới; cần giữ lịch sử.

### 17.2. Defect record

Mỗi defect nên có:
- Defect ID.
- Requirement/acceptance criteria.
- Test case/execution.
- Environment/build.
- Test data và điều kiện tái hiện.
- Expected/actual.
- Severity/priority.
- Business impact.
- Root cause.
- Owner/assignee.
- Fix version.
- Retest/regression result.
- Evidence và closure approver.

### 17.3. Retest và regression

- Retest xác nhận defect cụ thể đã được sửa.
- Regression xác nhận thay đổi không làm hỏng chức năng liên quan.
- Impact analysis xác định test nào phải chạy lại khi requirement/design/config/data/role thay đổi.

Không chỉ chạy lại test bị Fail. Một thay đổi UOM có thể ảnh hưởng PO, receipt, inventory, sales và valuation; một thay đổi role có thể ảnh hưởng UI, API, report và workflow.

## 18. Quản lý thay đổi và phân tích tác động

Khi có thay đổi, ma trận phải được cập nhật trước hoặc cùng lúc với test design.

### 18.1. Các loại thay đổi

- Requirement mới hoặc sửa acceptance criteria.
- Gap chuyển từ deferred sang in-scope.
- Quy trình mục tiêu thay đổi.
- Configuration/transport mới.
- Extension/API schema thay đổi.
- Mapping/crosswalk hoặc data cleansing rule thay đổi.
- Role, SoD rule hoặc phạm vi tổ chức thay đổi.
- KPI/report formula hoặc source thay đổi.
- NFR/SLA hoặc cutover plan thay đổi.

### 18.2. Change impact workflow

1. Ghi change ID và lý do.
2. Xác định requirement/gap/design/control liên quan.
3. Truy vấn test case, execution, evidence và defect phụ thuộc.
4. Đánh giá test cần sửa, thêm, chạy lại hoặc ngừng dùng.
5. Đánh giá test data, environment và dependency.
6. Cập nhật version và approver.
7. Chạy retest/regression.
8. Cập nhật coverage report và sign-off.

### 18.3. Ma trận tác động mẫu

| Thay đổi | Các đối tượng cần truy vết | Test có thể bị ảnh hưởng |
|---|---|---|
| Đổi UOM item | Item, PO, receipt, inventory, sales | UOM conversion, quantity/value reconciliation |
| Đổi payment term | Supplier/customer, invoice, aging, payment | Due date, aging bucket, payment proposal |
| Đổi role AP | Role matrix, SoD, workflow, report | UI/API negative, maker-checker, export |
| Đổi interface schema | API contract, mapping, message ledger | Contract, validation, retry, backward compatibility |
| Đổi KPI doanh thu | Business glossary, report source, finance rule | Formula, period, reconciliation, dashboard |
| Đổi kỳ cutover | Snapshot, freeze, batch, rollback | Migration rehearsal, timing, reconciliation, recovery |

## 19. Báo cáo coverage và tiêu chí thoát từng vòng

Báo cáo coverage nên thể hiện:
- Tổng requirement in-scope theo loại và severity.
- Covered, partial, not covered, exempt.
- Acceptance criteria chưa có test.
- Test case planned/executed/pass/fail/blocked/not run.
- Defect theo severity và trạng thái.
- Coverage theo quy trình, module, role, control, data, interface và NFR.
- Risk-weighted coverage.
- Thay đổi kể từ báo cáo trước.
- Ngoại lệ và người phê duyệt.
- Sign-off và điều kiện còn mở.

### 19.1. Entry criteria

Trước khi bắt đầu một vòng test:
- Requirement và acceptance criteria đã được duyệt.
- Fit-gap có quyết định xử lý.
- Design/configuration đủ ổn định.
- Test case và expected result đã review.
- Test data sẵn sàng và có quyền dùng.
- Environment/build được xác định.
- Dependency/interface/role đã sẵn sàng.
- Người test và reviewer được phân công.

### 19.2. Exit criteria

Chỉ kết thúc vòng test khi:
- Các test bắt buộc đã thực thi hoặc có disposition được duyệt.
- Coverage đạt ngưỡng theo phạm vi và rủi ro.
- Không còn defect critical/high chưa xử lý hoặc chưa được chấp nhận đúng thẩm quyền.
- Defect còn lại có owner, workaround, hạn và rủi ro được duyệt.
- Reconciliation và control test đạt.
- Evidence đầy đủ, truy vết được.
- UAT/process owner ký theo phạm vi.
- Regression và impact assessment hoàn tất.

Không dùng một tỷ lệ coverage duy nhất làm điều kiện GO. Yêu cầu trọng yếu có thể bắt buộc 100% acceptance criteria dù tỷ lệ tổng thể đã cao.

## 20. Ví dụ ma trận bao phủ xuyên suốt P2P

Bộ ví dụ giả định:

- REQ-P2P-012: invoice chỉ được ghi nhận khi matching PO–receipt–invoice đạt quy tắc.
- GAP-P2P-004: ERP chuẩn chưa hỗ trợ một ngoại lệ matching theo nhóm hàng; quyết định dùng cấu hình tolerance và workflow hold, không phát triển extension.
- CTRL-P2P-003: AP Clerk không tự duyệt invoice do mình nhập.
- ROLE-AP-CLERK: được nhập invoice trong pháp nhân được cấp, không có quyền approve.
- INT-RECEIPT-001: dữ liệu receipt được nhận từ hệ thống kho.
- MAP-UOM-002: quy đổi BOX sang EA theo item.
- RPT-AP-001: báo cáo invoice đang hold và owner xử lý.

### 20.1. Ma trận truy vết rút gọn

| Requirement/ID | Gap/design/control | Test condition | Test case | Expected result |
|---|---|---|---|---|
| REQ-P2P-012 / AC-01 | DES-P2P-MATCH-01 | PO, receipt, invoice cùng tham chiếu | TC-P2P-021 | Matching đúng theo line |
| REQ-P2P-012 / AC-02 | GAP-P2P-004 / tolerance config | Quantity trong tolerance | TC-P2P-022 | Được xử lý theo rule đã duyệt |
| REQ-P2P-012 / AC-02 | GAP-P2P-004 | Quantity vượt tolerance | TC-P2P-023 | Hold, không ghi AP |
| REQ-P2P-012 / AC-03 | Price variance rule | Giá vượt ngưỡng | TC-P2P-024 | Hold với reason code |
| CTRL-P2P-003 | ROLE-AP-CLERK | Maker thử approve | TC-SEC-008 | Bị từ chối ở server |
| INT-RECEIPT-001 | Interface mapping | Receipt tới trễ/duplicate | TC-INT-014 | Không tạo receipt trùng; trạng thái rõ |
| MAP-UOM-002 | UOM crosswalk | 1 BOX = 12 EA | TC-DATA-011 | Quantity/value giữ đúng |
| RPT-AP-001 | Reporting design | Invoice bị hold | TC-RPT-005 | Báo cáo hiển thị reason, owner, amount |
| REQ-P2P-012 / AC-05 | Audit control | Kiểm tra lịch sử | TC-AUD-004 | Có user, thời điểm, action, outcome |

### 20.2. Kiểm tra độ bao phủ theo acceptance criteria

Giả sử REQ-P2P-012 có sáu AC:
- AC-01: matching đúng tham chiếu.
- AC-02: quantity tolerance.
- AC-03: price variance.
- AC-04: maker-checker.
- AC-05: audit.
- AC-06: hold có owner.

Nếu chỉ TC-P2P-021 và TC-P2P-022 được viết, requirement mới được bao phủ một phần. Cần thêm test cho price variance, quyền, audit và hold ownership. Không đánh dấu Covered chỉ vì có hai test case gắn vào requirement.

### 20.3. Bằng chứng

Mỗi execution cần liên kết:
- PO ID và line.
- Receipt ID và line.
- Invoice ID và line.
- UOM mapping version.
- User/role và legal entity.
- Expected/actual matching result.
- Posting document ID hoặc bằng chứng không có posting khi hold.
- Audit log.
- Report snapshot.
- Build/environment và thời điểm.

## 21. Ví dụ coverage cho quyền và kiểm soát

Giả định quy trình thanh toán:
- F1: tạo payment proposal.
- F2: approve payment.
- F3: release payment.
- F4: đối chiếu bank statement.
- CTRL-PAY-001: người tạo không được approve/release cùng payment batch.

Ma trận:

| Requirement/control | Role | Test | Expected |
|---|---|---|---|
| REQ-SEC-001 | Treasury Operator | Tạo proposal hợp lệ | Được phép |
| CTRL-PAY-001 | Treasury Operator | Tự approve proposal | Bị từ chối |
| CTRL-PAY-001 | Treasury Operator | Gọi API release | Bị từ chối ở server |
| REQ-SEC-002 | Treasury Approver | Approve batch do người khác tạo | Được phép theo hạn mức |
| REQ-SEC-003 | Bank Analyst | Đối chiếu sao kê | Được phép xem/đối chiếu |
| CTRL-PAY-002 | Bank Analyst | Sửa payment và tự xác nhận reconciliation | Bị chặn hoặc yêu cầu reviewer độc lập |
| REQ-SEC-004 | Security Admin | Cấp role xung đột cho chính mình | Bị chặn và audit |
| CTRL-PAY-001 | Service account | Gọi endpoint approve ngoài scope | Bị từ chối |

Cần chạy test với quyền hiệu lực thực tế, bao gồm role kế thừa và API. Nếu chỉ test role trực tiếp trên UI, coverage quyền chưa đầy đủ.

## 22. Bài tập thực hành: xây dựng ma trận bao phủ cho ERP

### Đề bài

Công ty An Phú triển khai ERP cho P2P, O2C, Inventory, Finance và báo cáo. Có các yêu cầu đã phê duyệt:

| Requirement ID | Yêu cầu | Loại |
|---|---|---|
| REQ-01 | Đơn mua vượt hạn mức cần người có thẩm quyền duyệt | Functional/control |
| REQ-02 | Hóa đơn AP phải matching PO–receipt–invoice | Functional |
| REQ-03 | Người nhập hóa đơn không tự duyệt hóa đơn đó | Security/SoD |
| REQ-04 | Tồn kho hiển thị theo item, kho, vị trí và trạng thái | Reporting/data |
| REQ-05 | Rerun interface cùng business key không tạo chứng từ trùng | Integration |
| REQ-06 | Số dư AR/AP theo từng đối tác khớp subledger và GL tại cut-off | Migration/finance |
| REQ-07 | Báo cáo vận hành cập nhật không trễ quá SLA đã phê duyệt | NFR |
| REQ-08 | User chỉ xem dữ liệu thuộc pháp nhân được cấp | Security |
| REQ-09 | Báo cáo thuế dùng mẫu và phiên bản được owner có thẩm quyền xác nhận | Compliance |
| REQ-10 | Backup/restore đáp ứng RTO/RPO được phê duyệt | Resilience |

Fit-gap:
- GAP-01: workflow duyệt PO cần cấu hình hạn mức.
- GAP-02: quy tắc matching invoice cần cấu hình tolerance.
- GAP-03: role AP hiện tại đang có cả nhập và duyệt; cần tách quyền.
- GAP-04: interface chưa có durable idempotency record; cần bổ sung kiểm soát.
- GAP-05: báo cáo thuế chưa có mẫu/phiên bản được Tax Owner xác nhận; trạng thái yêu cầu cần làm rõ.
- GAP-06: báo cáo tồn kho chưa có dimension stock status.

**Yêu cầu:**

1. Phân loại coverage cần có cho 10 requirement.
2. Liên kết từng requirement với gap/design/control phù hợp.
3. Viết ít nhất hai test condition cho mỗi requirement.
4. Chọn test level và loại test (positive/negative/boundary/integration/security/NFR).
5. Xác định evidence tối thiểu.
6. Đánh dấu requirement nào chưa đủ điều kiện test hoặc chưa thể nghiệm thu.
7. Đề xuất coverage metrics và exit criteria cho SIT/UAT.
8. Nêu test hồi quy cần chạy khi thay đổi GAP-03 và GAP-04.

### Tự đối chiếu

Ma trận gợi ý:

| Requirement | Liên kết | Test conditions gợi ý | Evidence |
|---|---|---|---|
| REQ-01 | GAP-01, PO workflow, approval control | Dưới/trên hạn mức; maker tự approve | Workflow log, approval history |
| REQ-02 | GAP-02, matching config | Match đúng; quantity/price vượt tolerance | PO/receipt/invoice, hold reason, posting status |
| REQ-03 | GAP-03, SoD rule | UI self-approve; API self-approve | Access extract, server denial, audit |
| REQ-04 | GAP-06, report model | Tồn theo từng dimension; blocked/quality tách riêng | Report output, stock ledger reconciliation |
| REQ-05 | GAP-04, interface idempotency | Timeout sau commit rồi retry; cùng key khác payload | Sender/middleware/target log, target document ID |
| REQ-06 | Migration mapping, reconciliation | Đúng từng BP; tổng subledger–GL | Snapshot, open item list, GL extract, variance report |
| REQ-07 | NFR/SLA | Đo latency trong tải đại diện; cảnh báo dữ liệu trễ | Timestamp, performance result, alert log |
| REQ-08 | Role/organization security | User E1 truy cập E2 qua UI và API | Access test, denial log |
| REQ-09 | Compliance requirement register | Kiểm tra version được duyệt; thử xuất dữ liệu theo mẫu | Tax Owner approval, template version, output validation |
| REQ-10 | DR design | Restore trong RTO; kiểm tra data loss theo RPO | Backup/restore log, timestamps, reconciliation |

Coverage status:
- REQ-01 đến REQ-04: có thể thiết kế test sau khi cấu hình/role được xác định.
- REQ-05: chưa được nghiệm thu nếu chưa có cơ chế idempotency bền vững và bằng chứng target lookup.
- REQ-06: cần snapshot/cut-off và mapping được duyệt trước execution.
- REQ-07: cần SLA định lượng; nếu chỉ ghi “không trễ quá SLA” mà chưa có giá trị, chưa đủ điều kiện test.
- REQ-08: cần ma trận user–role–legal entity và API scope.
- REQ-09: blocked/pending; không tự giả định mẫu thuế hoặc version.
- REQ-10: cần RTO/RPO định lượng và môi trường restore được xác định.

Khi GAP-03 thay đổi, chạy lại:
- Role effective access analysis.
- AP Clerk positive test nhập invoice.
- AP Clerk negative self-approve qua UI/API.
- AP Approver approve invoice do người khác tạo.
- SoD conflict report và detective control.
- Regression các workflow, báo cáo và API dùng role AP.

Khi GAP-04 thay đổi, chạy lại:
- Contract test.
- Same key/same payload replay.
- Same key/changed payload conflict.
- Timeout sau target commit.
- Worker restart/state loss.
- Concurrent request.
- Late response và reconciliation.
- Load test và duplicate count.

Coverage metrics:
- Requirement coverage và AC coverage riêng.
- Test design/execution coverage.
- Pass/fail/blocked/not run.
- Risk-weighted coverage.
- Defect theo severity và retest closure.
- Coverage theo process, data, interface, role, control và NFR.

Exit criteria:
- Tất cả requirement critical có test và evidence.
- Không còn defect critical/high chưa xử lý hoặc chưa được chấp nhận đúng thẩm quyền.
- Các gap đã có quyết định và test phù hợp.
- REQ-09 chưa được nghiệm thu cho tới khi Tax Owner xác nhận mẫu/version.
- REQ-07/REQ-10 có ngưỡng định lượng trước khi kết luận đạt.
- Reconciliation, security và control tests đạt.
- Owner ký xác nhận phạm vi và ngoại lệ.

## 23. Hồ sơ bàn giao ma trận bao phủ

Bộ hồ sơ tối thiểu:
- Requirement register có version và owner.
- Fit-gap log và quyết định xử lý.
- Process/design/configuration reference.
- Role/access/SoD/control matrix.
- Data mapping và interface inventory.
- Acceptance criteria và test condition.
- Test case catalogue và version.
- Test data inventory và reset procedure.
- Environment/build/configuration record.
- Execution log và evidence reference.
- Defect/exception register.
- Coverage dashboard/report.
- Change impact assessment.
- UAT sign-off, exit approval và residual risk acceptance.
- Runbook cho test hồi quy sau go-live nếu cần.

Bằng chứng phải có thể truy ngược tới test case và requirement, có môi trường, build, dữ liệu, thời gian và người thực hiện. Bảo vệ dữ liệu nhạy cảm; không đưa credential hoặc payload production không cần thiết vào hồ sơ chia sẻ rộng.

## 24. Checklist nghiệm thu ma trận bao phủ

1. **Requirement baseline:** yêu cầu in-scope có ID, version, owner và acceptance criteria?
2. **Fit-gap:** mọi gap có phương án, owner, approver và trạng thái?
3. **Design trace:** requirement liên kết với process/config/extension/interface/data design?
4. **Role trace:** yêu cầu quyền và SoD liên kết với role/function/control?
5. **Control trace:** preventive, detective và compensating control có test?
6. **Test conditions:** mỗi AC có điều kiện kiểm tra rõ?
7. **Test case:** expected result, data, precondition và evidence được định nghĩa?
8. **Coverage metrics:** requirement, AC, design, execution và pass rate được tách riêng?
9. **Risk:** critical/high có ưu tiên và ngưỡng exit phù hợp?
10. **Process E2E:** có kiểm thử xuyên phòng ban, không chỉ module đơn?
11. **Data:** có sample coverage, mapping, migration và reconciliation?
12. **Integration:** có timeout, retry, duplicate, partial và out-of-order test?
13. **Security:** có positive/negative UI/API, role kế thừa, org scope và service account?
14. **SoD/control:** maker-checker và kiểm soát bù trừ được chứng minh bằng evidence?
15. **NFR:** performance, availability, recovery, audit và retention có ngưỡng đo?
16. **Environment:** build/config/data version được ghi ở từng execution?
17. **Defect:** fail/blocked có owner, severity, retest và closure?
18. **Change impact:** thay đổi requirement/design/role kéo theo test liên quan?
19. **Sign-off:** process owner, data owner, Security/IT và UAT approver ký đúng phạm vi?
20. **Handover:** ma trận, evidence, exception và lịch regression được bàn giao?

## Ghi nhớ

Ma trận bao phủ phải nối được yêu cầu đã duyệt với gap, thiết kế, dữ liệu, interface, role, kiểm soát, test case, execution và bằng chứng. Đo riêng requirement coverage, acceptance-criteria coverage, test design, execution, pass rate và defect closure; không lấy số test case hoặc tỷ lệ pass làm bằng chứng duy nhất. Bao phủ cả luồng liên phòng ban, dữ liệu migration, timeout/retry, quyền hiệu lực, SoD, kiểm soát nội bộ và yêu cầu phi chức năng. Mỗi thay đổi phải truy được tác động tới test và sign-off. Chỉ nghiệm thu khi yêu cầu trọng yếu có test phù hợp, kết quả có thể tái lập, ngoại lệ được phê duyệt đúng thẩm quyền và owner xác nhận phạm vi.
