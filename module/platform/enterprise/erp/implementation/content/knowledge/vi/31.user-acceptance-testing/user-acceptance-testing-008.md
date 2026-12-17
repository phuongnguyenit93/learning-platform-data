# Biên bản ký nhận theo quy trình và chủ sở hữu

> **Chương:** Nghiệm thu người dùng  
> **Học phần:** ERP_IMPLEMENTATION — Lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Lập biên bản UAT sign-off theo từng quy trình nghiệp vụ và chủ sở hữu chịu trách nhiệm.
2. Xác định rõ phạm vi, phiên bản giải pháp, pháp nhân, vai trò, dữ liệu và kết quả mà chữ ký nghiệm thu bao phủ.
3. Phân biệt xác nhận người dùng, chấp nhận nghiệp vụ, xác nhận dữ liệu/tài chính và quyết định go-live.
4. Liên kết yêu cầu, kịch bản, test run, defect, evidence và quyết định trong một chuỗi truy vết.
5. Xử lý các quyết định Pass, Pass with Conditions, Reject/Hold và Risk Acceptance đúng thẩm quyền.
6. Ghi nhận ngoại lệ, workaround, owner, hạn khắc phục và điều kiện mở lại nghiệm thu.
7. Tổ chức chữ ký của Process Owner, Data/Finance Owner, Security/Control Owner, IT và Operations.
8. Bảo đảm biên bản có thể kiểm tra lại sau go-live, audit hoặc khi phát sinh tranh chấp.

## 2. Biên bản ký nhận UAT dùng để làm gì?

UAT (User Acceptance Testing) xác minh giải pháp ERP có hỗ trợ công việc thực tế, kết quả nghiệp vụ và các kiểm soát mà tổ chức yêu cầu hay không. Khi hoàn tất UAT, dự án cần ghi lại quyết định chấp nhận của người có thẩm quyền bằng một hồ sơ có phạm vi và bằng chứng rõ ràng.

**Biên bản ký nhận theo quy trình và chủ sở hữu** là hồ sơ ghi nhận:

- Quy trình nào đã được kiểm thử và trong phạm vi nào.
- Chủ sở hữu nghiệp vụ nào chịu trách nhiệm xác nhận kết quả.
- Người dùng/SME đã thực hiện những kịch bản nào.
- Kết quả test, defect và rủi ro còn tồn tại.
- Dữ liệu, phân quyền, tích hợp và báo cáo đã được ai xác nhận.
- Quyết định nghiệm thu, điều kiện kèm theo và thời hạn.
- Người ký, vai trò, phạm vi thẩm quyền và thời điểm ký.

Một biên bản tốt cho phép người không tham dự buổi UAT vẫn hiểu chính xác phần nào được chấp nhận, phần nào chưa đạt và ai chịu trách nhiệm xử lý.

Biên bản không thay thế test evidence, defect log, reconciliation report hoặc quyết định go-live. Nó liên kết các bằng chứng đó và ghi nhận quyết định của đúng chủ sở hữu.

## 3. Nguyên tắc nghiệm thu theo quy trình và chủ sở hữu

### 3.1. Mỗi quy trình có một chủ sở hữu nghiệp vụ rõ ràng

Process Owner chịu trách nhiệm xác nhận quy trình thuộc phạm vi của mình đáp ứng mục tiêu nghiệp vụ, bao gồm kết quả, ngoại lệ và kiểm soát. Người này phải có thẩm quyền thực tế để chấp nhận quy trình hoặc nêu rõ phần cần escalated.

Ví dụ:

| Quy trình | Chủ sở hữu nghiệp vụ điển hình |
|---|---|
| Procure-to-Pay (P2P) | Head of Procurement hoặc AP Process Owner |
| Order-to-Cash (O2C) | Head of Sales/Order Management hoặc AR Process Owner |
| Record-to-Report (R2R) | Chief Accountant/Finance Process Owner |
| Inventory/Warehouse | Warehouse Manager/Inventory Process Owner |
| Plan-to-Produce | Production/Planning Process Owner |
| Hire-to-Retire/Payroll | HR/Payroll Process Owner |
| Asset Lifecycle | Fixed Asset/Finance Owner |
| Treasury/Bank Payment | Treasury Process Owner |

Chức danh thực tế tùy tổ chức. Điều quan trọng là tên người, vai trò, phạm vi và quyền quyết định được xác định trước khi ký.

### 3.2. Chữ ký phải gắn với phạm vi cụ thể

Không ký chung chung rằng “ERP đã đạt yêu cầu”. Chữ ký phải xác định:

- Quy trình và subprocess.
- Pháp nhân, đơn vị, địa điểm hoặc kho.
- Module/interface và phiên bản/build.
- Vai trò người dùng và data scope.
- Kỳ kế toán, cut-off hoặc thời gian nghiệp vụ.
- Test cycle và test run được bao phủ.
- Known issues/waivers còn mở.

Nếu UAT chỉ thực hiện ở một pháp nhân hoặc một kho, không suy rộng chữ ký sang các pháp nhân/kho chưa kiểm thử.

### 3.3. Người thực hiện test không tự động là người chấp nhận

SME hoặc key user có thể thực thi test và ghi nhận kết quả. Process Owner xem xét kết quả và quyết định chấp nhận trong phạm vi được ủy quyền. Test Manager xác nhận độ đầy đủ của hoạt động test, không thay Process Owner quyết định tính phù hợp nghiệp vụ.

### 3.4. Không có chấp thuận ngầm

Không phản hồi, không tham dự cuộc họp, sử dụng hệ thống thử hoặc không gửi defect không được hiểu là đồng ý nghiệm thu. Nếu thiếu người có thẩm quyền ký, trạng thái phải là Pending/Hold cho tới khi có quyết định rõ.

### 3.5. Tách xác nhận chuyên môn

Process Owner không ký thay Data Owner về chất lượng dữ liệu, Finance về số dư, Security về SoD hoặc IT Operations về khả năng vận hành. Các vai trò xác nhận phần thuộc trách nhiệm của mình và liên kết vào quyết định tổng thể.

## 4. Phân biệt các loại xác nhận

| Loại xác nhận | Câu hỏi được trả lời | Người xác nhận chính |
|---|---|---|
| UAT execution | Kịch bản đã được thực thi và có evidence chưa? | UAT Lead/Key User |
| Business acceptance | Quy trình và kết quả có đáp ứng công việc không? | Process Owner |
| Data acceptance | Dữ liệu, mapping và đối soát có đúng không? | Data Owner |
| Financial acceptance | Số dư, posting, subledger/GL và kiểm soát tài chính có đạt không? | Finance Owner |
| Security/control acceptance | Role, scope, SoD và audit có đúng không? | Security/Control Owner |
| Technical acceptance | Cấu hình, tích hợp, hiệu năng và lỗi kỹ thuật có đạt không? | Technical/Application Owner |
| Operational acceptance | Support, monitoring, backup, runbook và vận hành đã sẵn sàng chưa? | IT Operations/Service Owner |
| Release/go-live decision | Có được chuyển sang production không? | Steering Committee/Authorized Approver |

Các xác nhận có thể nằm trong một biên bản tổng hợp hoặc nhiều phụ lục liên kết. Không nên gộp thành một chữ ký duy nhất nếu phạm vi chuyên môn và thẩm quyền khác nhau.

## 5. Cấu trúc phạm vi nghiệm thu

### 5.1. Xác định đơn vị nghiệm thu

Đơn vị nghiệm thu có thể là một end-to-end process, một subprocess hoặc một nhóm quy trình có cùng owner. Ví dụ P2P có thể chia:

- Supplier onboarding và supplier change.
- Purchase requisition/PO approval.
- Goods receipt và invoice matching.
- AP invoice posting.
- Payment proposal, maker-checker và bank file.

Nếu một subprocess trọng yếu chưa được kiểm thử, không được ký nghiệm thu toàn bộ P2P mà không ghi rõ ngoại lệ và quyết định có thẩm quyền.

### 5.2. Thông tin phạm vi cần ghi

| Trường | Nội dung |
|---|---|
| Acceptance ID | Mã biên bản duy nhất |
| Project/release | Dự án, release hoặc wave |
| Process ID/name | Quy trình/subprocess |
| Legal entity/site | Pháp nhân, nhà máy, kho, đơn vị |
| System/module | ERP module và hệ thống liên quan |
| Build/config version | Phiên bản được test |
| UAT cycle | Vòng UAT, retest hoặc regression |
| Test period | Thời gian thực thi |
| User roles | Các vai trò và data scope đã test |
| Data scope/cut-off | Dữ liệu và mốc thời gian được bao phủ |
| Exclusions | Phần không nằm trong phạm vi |
| Dependencies | Quy trình/hệ thống phụ thuộc |

### 5.3. Ghi rõ điều không được bao phủ

Biên bản cần nêu những nội dung chưa kiểm thử, ví dụ:

- Pháp nhân chưa tham gia UAT.
- Interface chưa có môi trường đầu-cuối.
- Kịch bản volume/performance nằm trong vòng test riêng.
- Dữ liệu lịch sử ngoài khoảng cut-off chưa được xác nhận.
- Báo cáo hoặc quyền chưa thuộc scope.
- Quy trình ngoại lệ chưa có dữ liệu hoặc chưa có approver.

Việc ghi exclusions giúp tránh hiểu nhầm rằng chữ ký đã bao phủ toàn bộ giải pháp.

## 6. Acceptance criteria trước khi ký

### 6.1. Tiêu chí nghiệp vụ

- Critical business journeys hoàn tất đúng kết quả.
- Người dùng thực hiện được công việc theo vai trò đã thiết kế.
- Trạng thái chứng từ, phê duyệt và điểm kiểm soát đúng.
- Ngoại lệ và tình huống từ chối có cách xử lý rõ.
- Báo cáo/chứng từ đáp ứng nhu cầu sử dụng đã xác nhận.
- Không còn defect trọng yếu ảnh hưởng kết quả hoặc kiểm soát.

### 6.2. Tiêu chí dữ liệu và tài chính

- Master/reference data và mapping đúng scope.
- Open items, tồn kho, tài sản và số dư đầu kỳ được đối chiếu nếu thuộc scope.
- Tổng số lượng/giá trị khớp theo quy tắc đã duyệt.
- Đối chiếu theo khóa, chứng từ, đối tác, pháp nhân và currency.
- Subledger và GL khớp theo tài khoản/valuation area.
- Không có duplicate, missing hoặc sai đối tượng trọng yếu chưa xử lý.

### 6.3. Tiêu chí kiểm soát và bảo mật

- Role và data scope đúng.
- Positive/negative access tests đạt.
- SoD được kiểm tra, ngoại lệ có phê duyệt.
- Approval authority và delegation đúng phạm vi/thời hạn.
- Audit trail có thể truy vết.
- Không có truy cập trái phép hoặc export ngoài quyền.

### 6.4. Tiêu chí kỹ thuật và vận hành

- Interface, batch và scheduler hoạt động.
- Error handling, retry, reconciliation và monitoring sẵn sàng.
- Critical performance/NFR đạt theo scope.
- Backup/restore và rollback được kiểm tra nếu thuộc gate.
- Runbook, support roster, escalation và đào tạo người dùng hoàn tất.

Không phải mọi tiêu chí kỹ thuật đều do Process Owner ký. Biên bản phải dẫn tới xác nhận của Technical/Operations Owner khi cần.

## 7. Chuẩn bị bộ hồ sơ trước khi xin ký

### 7.1. Test pack

Mỗi process owner cần nhận được bộ hồ sơ có thể tự xem xét:

- Process scope và flow đã baseline.
- Acceptance criteria đã được phê duyệt trước test.
- Danh sách requirement/control liên quan.
- UAT scenario và test case.
- Danh sách test run, trạng thái và người thực hiện.
- Expected/actual result và evidence.
- Defect log, retest và regression result.
- Known issues, workaround và waiver.
- Reconciliation report và báo cáo dữ liệu nếu có.
- Quyền, SoD và access test result nếu liên quan.

### 7.2. Requirement-to-sign-off traceability

Chuỗi truy vết cần đi được từ yêu cầu đến quyết định:

~~~text
Business Requirement / Control
            |
            v
Process Step / Acceptance Criterion
            |
            v
UAT Scenario / Test Case
            |
            v
Test Run / User / Role / Test Data
            |
            v
Expected vs Actual / Evidence
            |
            v
Defect / Retest / Regression / Waiver
            |
            v
Process Owner Decision / Sign-off
            |
            v
Release / Go-live Gate
~~~

Nếu một requirement trọng yếu không có test hoặc evidence, biên bản phải ghi rõ gap và quyết định xử lý. Không ký “đạt toàn bộ” khi traceability còn thiếu.

### 7.3. Chất lượng evidence

Evidence cần đủ thông tin để người khác tái kiểm tra:

- Test ID, requirement/process ID.
- Environment và build/config version.
- User ID/role/data scope.
- Test data và document reference.
- Thời điểm, timezone và precondition.
- Expected result, actual result và trạng thái.
- Screenshot, log, API response, report hoặc reconciliation.
- Defect ID và retest run nếu có.

Screenshot đơn lẻ không đủ nếu không xác định được môi trường, user, dữ liệu và thời điểm. Với tích hợp cần correlation/message ID; với tài chính cần chứng từ và bút toán tham chiếu.

### 7.4. Kiểm soát tính toàn vẹn hồ sơ

- Lưu evidence trong repository có phân quyền.
- Gắn version và ngày chốt của test pack.
- Không sửa evidence đã ký mà không tạo version/correction record.
- Mask dữ liệu cá nhân, lương, tài khoản ngân hàng và thông tin nhạy cảm.
- Ghi người tạo, người xem/sửa và người phê duyệt.
- Lưu retention theo chính sách dự án/tổ chức đã xác nhận.

## 8. Chuẩn bị người ký và thẩm quyền

### 8.1. Process Owner

Process Owner phải:

- Được chỉ định chính thức cho quy trình.
- Hiểu mục tiêu, phạm vi và rủi ro của quy trình.
- Có thẩm quyền chấp nhận nghiệp vụ hoặc escalated quyết định.
- Được xem test result, defect và known issue.
- Xác nhận workaround và khả năng vận hành.

Nếu quy trình có nhiều pháp nhân hoặc đơn vị vận hành khác nhau, cần xác định owner cho từng scope hoặc người được ủy quyền có phạm vi rõ.

### 8.2. Người ký thay/ủy quyền

Ủy quyền ký cần có:

- Người ủy quyền và người được ủy quyền.
- Căn cứ và vai trò.
- Quy trình/pháp nhân/scope được ký.
- Hạn mức hoặc loại quyết định được phép.
- Ngày bắt đầu và kết thúc.
- Bằng chứng phê duyệt ủy quyền.

Không chấp nhận chữ ký của người không có thẩm quyền chỉ vì họ tham gia UAT hoặc là quản lý trực tiếp. Người ký thay không được mở rộng phạm vi hơn quyền đã được ủy quyền.

### 8.3. Độc lập và xung đột lợi ích

Người tạo test data hoặc người sửa defect có thể cung cấp evidence nhưng không nên tự xác nhận độc lập cho phần kiểm soát mà mình vừa thay đổi nếu policy yêu cầu reviewer khác. Với quyền, thanh toán, dữ liệu lương và posting tài chính, cần người xác nhận độc lập phù hợp.

### 8.4. Danh sách signatory theo quy trình

Biên bản nên có danh sách:

| Signatory | Vai trò | Phạm vi ký | Bắt buộc? |
|---|---|---|---|
| Process Owner | Chủ sở hữu nghiệp vụ | Kết quả quy trình | Có |
| Business SME/Key User Lead | Đại diện người dùng | Thực thi UAT/evidence | Theo thiết kế |
| Data Owner | Chủ dữ liệu | Mapping, chất lượng, scope | Khi có dữ liệu trọng yếu |
| Finance Owner | Chủ sổ sách/tài chính | Posting, số dư, reconciliation | Khi có tác động tài chính |
| Security/Control Owner | Chủ kiểm soát | Role, SoD, audit | Khi có quyền/kiểm soát |
| Technical Owner | Chủ ứng dụng/tích hợp | Cấu hình, interface, defect kỹ thuật | Theo scope |
| IT Operations Owner | Chủ vận hành | Support, monitoring, recovery | Trước handover/go-live |
| Test Manager | Quản lý test | Tính đầy đủ test/evidence | Xác nhận test |
| Authorized Approver | Người có thẩm quyền dự án | Quyết định gate/release | Theo governance |

## 9. Quy trình lập và ký biên bản

### 9.1. Luồng thực hiện

1. **Chốt scope:** Test Manager và Process Owner xác định process, pháp nhân, phiên bản, dữ liệu và exclusions.
2. **Chốt acceptance criteria:** Process Owner và các owner chuyên môn xác nhận tiêu chí trước khi UAT.
3. **Thực thi:** Key User/SME chạy test theo role và lưu evidence.
4. **Triage:** Test Manager tổng hợp pass/fail/blocked/not run, defect và mức độ.
5. **Khắc phục:** Defect Owner sửa; tester retest và chạy regression liên quan.
6. **Đối soát:** Data/Finance/Control/Technical Owner xác nhận phần chuyên môn.
7. **Chuẩn bị biên bản:** lập bản tổng hợp kết quả, known issues và đề xuất quyết định.
8. **Review:** Process Owner kiểm tra phạm vi, evidence và rủi ro.
9. **Ký:** các signatory xác nhận đúng phần trách nhiệm và thẩm quyền.
10. **Lưu và phát hành:** lưu bản có version, chữ ký, timestamp và liên kết evidence.
11. **Gate decision:** Steering/Authorized Approver sử dụng biên bản cùng readiness evidence để quyết định chuyển bước.

### 9.2. Sơ đồ quy trình

~~~mermaid
flowchart TD
    A[Chốt process scope and owner] --> B[Approve acceptance criteria]
    B --> C[Execute UAT and capture evidence]
    C --> D[Triage defects and reconcile]
    D --> E{Critical gap or S1/S2 open?}
    E -->|Có| F[Fix / retest / hold]
    F --> C
    E -->|Không| G[Prepare sign-off pack]
    G --> H[Process Owner review]
    H --> I[Data/Finance/Security/IT confirmations]
    I --> J{Decision}
    J -->|Accept| K[Sign process acceptance]
    J -->|Conditional| L[Record conditions, owner, due date]
    J -->|Reject/Hold| M[Record reasons and actions]
    K --> N[Release/go-live gate review]
    L --> N
    M --> F
~~~

### 9.3. Không ký trước khi có bản chốt

Không xin chữ ký trên file đang thay đổi liên tục. Trước khi ký, chốt:

- Test run và evidence version.
- Defect list và trạng thái.
- Reconciliation report.
- Known issue/waiver.
- Scope và build/version.
- Quyết định đề xuất.

Nếu có thay đổi sau khi ký, phải đánh giá ảnh hưởng và phát hành amendment hoặc sign-off version mới.

## 10. Các loại quyết định nghiệm thu

### 10.1. Accepted

Process Owner chấp nhận quy trình trong scope đã ghi. Điều kiện:

- Acceptance criteria đạt.
- Không còn hard blocker.
- Evidence đầy đủ.
- Các owner chuyên môn đã xác nhận phần thuộc trách nhiệm.
- Known issues không làm thay đổi kết luận hoặc đã được xử lý theo policy.

### 10.2. Accepted with Conditions

Chấp nhận có điều kiện chỉ dùng khi các vấn đề còn lại được phép tồn tại, có workaround an toàn và được người có thẩm quyền chấp nhận.

Mỗi điều kiện phải có:

- Defect/issue ID.
- Mô tả và impact.
- Workaround/compensating control.
- Owner chịu trách nhiệm.
- Target date/expiry.
- Approver và phạm vi chấp nhận.
- Cách xác minh và điều kiện đóng.

Không dùng conditional acceptance để vượt lỗi thanh toán trùng, sai số dư trọng yếu, quyền truy cập trái phép, thiếu kiểm soát pháp lý hoặc không có phương án phục hồi bắt buộc.

### 10.3. Rejected / Not Accepted

Dùng khi kết quả không đáp ứng yêu cầu, có hard blocker hoặc rủi ro không thể chấp nhận. Biên bản phải nêu:

- Acceptance criteria không đạt.
- Defect/evidence liên quan.
- Tác động và quy trình bị chặn.
- Hành động khắc phục.
- Điều kiện và thời điểm trình nghiệm thu lại.

### 10.4. On Hold / Pending

Dùng khi chưa đủ thông tin hoặc thiếu signatory, dependency, evidence, test data hoặc kết quả đối soát. Hold không phải acceptance.

### 10.5. Không phản hồi không phải là chấp nhận

Nếu owner không ký hoặc không phản hồi đúng hạn, ghi Pending/On Hold và escalated theo governance. Không tự động chuyển thành Accepted để đáp ứng lịch dự án.

## 11. Defect, known issue và waiver trong biên bản

### 11.1. Phân loại defect

| Severity | Mô tả | Ví dụ |
|---|---|---|
| S1 Critical | Rủi ro nghiêm trọng, mất dữ liệu, sai giao dịch tài chính hoặc bypass kiểm soát trọng yếu | Payment có thể ghi nợ hai lần; người không có quyền vẫn duyệt lương |
| S2 High | Quy trình trọng yếu không hoàn thành hoặc nhiều người/đơn vị bị ảnh hưởng, không có workaround an toàn | Không post được invoice; không thể ghi nhận goods receipt |
| S3 Medium | Chức năng phụ bị ảnh hưởng, có workaround được kiểm soát | Báo cáo thiếu filter nhưng dữ liệu nguồn đúng |
| S4 Low | Ảnh hưởng nhỏ về giao diện hoặc tiện ích | Nhãn/căn lề không đúng |

Severity đánh giá hậu quả và phạm vi; priority quyết định thứ tự xử lý theo lịch, dependency và thời điểm go-live. Không hạ severity để biên bản dễ được ký.

### 11.2. Defect register phải liên kết với biên bản

Mỗi defect còn mở cần:

- Defect ID, test ID và requirement/process ID.
- Severity, priority, trạng thái và ngày phát hiện.
- Mô tả lỗi, expected/actual và evidence.
- Phạm vi pháp nhân, user, chứng từ và dữ liệu bị ảnh hưởng.
- Root cause hoặc giả thuyết đang điều tra.
- Workaround và giới hạn của workaround.
- Owner, target date và dependency.
- Retest/regression plan.
- Quyết định: fix before sign-off, accepted risk, deferred hoặc reject.

Biên bản không cần chép toàn bộ defect log nhưng phải tham chiếu phiên bản và số lượng defect theo severity, đồng thời liệt kê các issue ảnh hưởng quyết định.

### 11.3. Defect không được waiver thông thường

Các tình huống sau thường là hard blocker và không được xử lý bằng conditional acceptance thông thường:

- Sai số dư hoặc giao dịch tài chính trọng yếu chưa đối soát.
- Duplicate/missing payment, invoice, goods movement hoặc journal.
- Truy cập trái phép, rò rỉ dữ liệu hoặc bypass SoD.
- Không thể xác định trạng thái giao dịch có tác động tài chính.
- Thiếu khả năng khôi phục/rollback bắt buộc.
- Không đáp ứng nghĩa vụ pháp lý hoặc kiểm soát bắt buộc.

Nếu tổ chức có quy trình ngoại lệ đặc biệt, quyết định phải theo đúng thẩm quyền rủi ro/pháp lý và không được coi là một waiver nghiệp vụ thông thường.

### 11.4. Điều kiện chấp nhận rủi ro tồn dư

Một issue có thể được xem xét chấp nhận có điều kiện khi:

- Tác động được hiểu và giới hạn.
- Có workaround đã kiểm thử và an toàn.
- Không phá vỡ hard control hoặc nghĩa vụ pháp lý.
- Owner có khả năng thực hiện workaround.
- Có thời hạn và kế hoạch khắc phục.
- Người có thẩm quyền đã đánh giá và ký.

### 11.5. Waiver record

| Trường | Nội dung |
|---|---|
| Waiver ID | Mã ngoại lệ |
| Related defect | Defect/test/process liên quan |
| Risk statement | Rủi ro được chấp nhận |
| Impact/scope | Quy trình, pháp nhân, user và dữ liệu |
| Workaround/control | Cách kiểm soát bù |
| Risk owner | Người chịu trách nhiệm |
| Approver | Người có thẩm quyền |
| Effective/expiry | Thời gian chấp nhận |
| Remediation plan | Hành động khắc phục |
| Closure evidence | Bằng chứng đóng |

Waiver hết hạn không tự động gia hạn. Cần review và phê duyệt lại nếu vấn đề chưa được xử lý.

## 12. Ma trận Process Owner và các bên xác nhận

### 12.1. Ví dụ theo quy trình

| Quy trình | Process Owner | Các xác nhận chuyên môn thường cần |
|---|---|---|
| P2P | Procurement/AP Owner | Supplier/Data Owner, Warehouse/Receiving, Finance, Tax, Security/SoD |
| O2C | Sales/AR Owner | Customer/Data Owner, Warehouse/Shipping, Tax, Finance, Credit Control |
| R2R | Finance/GL Owner | Subledger Owners, Tax, Data Owner, IT/Reporting |
| Inventory/Warehouse | Inventory/Warehouse Owner | Quality, Procurement, Production, Finance/Costing, Integration |
| Plan-to-Produce | Production/Planning Owner | Inventory, Quality, Costing, Maintenance, Warehouse |
| Payroll | HR/Payroll Owner | HR Data Owner, Time Owner, Finance, Security/Privacy, Treasury |
| Fixed Assets | Asset Accounting Owner | Procurement, Facilities, Finance, Data Owner |
| Bank/Treasury | Treasury Owner | AP, Finance Control, Bank Integration, Security |

### 12.2. Ví dụ các phần ký cho P2P

- Procurement Owner: PR/PO, sourcing, approval và supplier collaboration.
- Warehouse/Receiving Owner: goods receipt, quality status và quantity.
- AP Owner: invoice matching, hold, posting và open payable.
- Finance Owner: account determination, tax, AP subledger/GL và payment clearing.
- Supplier Data Owner: supplier master và bank detail verification.
- Security/Control Owner: SoD, role, approval limit và audit.
- IT Integration Owner: interface ERP/WMS/bank, retry và reconciliation.

Một Process Owner có thể ký phần nghiệp vụ P2P, nhưng không thay chữ ký của Finance cho posting hoặc Security cho kiểm soát quyền.

### 12.3. Ví dụ các phần ký cho Inventory

- Warehouse: physical handling, picking, dispatch, receipt và put-away.
- Inventory Control: quantity, stock status, in-transit và count variance.
- Quality: inspection, quarantine, damage và disposition.
- Procurement/Transport: supplier/carrier responsibility, claim và return.
- Finance/Costing: valuation, inventory difference, FI document và GL.
- IT/Integration: message, status, duplicate prevention và interface evidence.

## 13. Nội dung bắt buộc của biên bản ký nhận

### 13.1. Phần nhận diện

- Acceptance ID và version.
- Dự án/release/wave.
- Quy trình/subprocess và Process Owner.
- Pháp nhân, đơn vị, site/warehouse.
- ERP module, interface và build/config version.
- Test cycle, thời gian UAT và environment.
- Người lập biên bản và ngày phát hành.

### 13.2. Phần kết quả

- Acceptance criteria và kết quả từng tiêu chí.
- Planned/executed/passed/failed/blocked/not run.
- Critical scenario status.
- Requirement coverage.
- Defect theo severity và trạng thái.
- Retest/regression status.
- Reconciliation/data/security/operations evidence.
- Known issue và waiver.

### 13.3. Phần quyết định

- Accepted / Accepted with Conditions / Rejected / On Hold.
- Scope được chấp nhận.
- Scope chưa được chấp nhận hoặc bị loại trừ.
- Conditions, workaround, owner và due date.
- Rủi ro còn lại và người chấp nhận.
- Điều kiện để nghiệm thu lại hoặc mở lại biên bản.

### 13.4. Phần chữ ký

- Họ tên, chức danh/vai trò và tổ chức.
- Phạm vi trách nhiệm được ký.
- Quyết định/ý kiến.
- Ngày giờ ký và timezone.
- Chữ ký hoặc phương thức xác nhận được tổ chức chấp thuận.
- Bằng chứng ủy quyền nếu ký thay.

## 14. Mẫu biên bản UAT sign-off

Mẫu dưới đây là cấu trúc có thể sao chép vào công cụ quản lý tài liệu của dự án. Thay các trường trong ngoặc vuông bằng dữ liệu thật và xóa phần không áp dụng có ghi lý do.

~~~text
BIÊN BẢN NGHIỆM THU NGƯỜI DÙNG (UAT SIGN-OFF)

1. THÔNG TIN CHUNG
Acceptance ID: [ACC-...]
Project / Release / Wave: [...]
Process ID / Name: [...]
Subprocess: [...]
Process Owner: [...]
Legal Entity / Business Unit / Site: [...]
ERP Module / Related Systems: [...]
Build / Configuration Version: [...]
UAT Cycle / Environment: [...]
Test Period: [From ... To ...]
Data Scope / Cut-off: [...]
Prepared by: [...]
Document Version / Date: [...]

2. PHẠM VI NGHIỆM THU
In scope:
- [...]

Out of scope / Not tested:
- [...]

Dependencies:
- [...]

3. ACCEPTANCE CRITERIA
Criterion ID | Acceptance criterion | Evidence reference | Result
[AC-01]       | [...]                 | [...]              | Pass/Fail/N/A
[AC-02]       | [...]                 | [...]              | Pass/Fail/N/A

4. KẾT QUẢ UAT
Planned test cases: [...]
Executed: [...]
Passed: [...]
Failed: [...]
Blocked: [...]
Not Run: [...]
Execution rate: [...]
Pass rate (denominator stated): [...]
Requirement coverage: [...]
Critical business journeys: [...]
Retest / Regression run: [...]

5. DEFECT VÀ RỦI RO CÒN MỞ
Defect ID | Severity | Impact | Workaround | Owner | Due date | Decision
[...]     | [...]    | [...]  | [...]      | [...] | [...]    | [...]

Waiver ID / Risk acceptance: [...]
Expiry / Review date: [...]

6. XÁC NHẬN CHUYÊN MÔN
Data Owner: [Accepted / Not Accepted / N/A] — Evidence: [...]
Finance Owner: [Accepted / Not Accepted / N/A] — Evidence: [...]
Security/Control Owner: [Accepted / Not Accepted / N/A] — Evidence: [...]
Technical/Integration Owner: [Accepted / Not Accepted / N/A] — Evidence: [...]
IT Operations Owner: [Accepted / Not Accepted / N/A] — Evidence: [...]

7. QUYẾT ĐỊNH PROCESS OWNER
Decision: [Accepted / Accepted with Conditions / Rejected / On Hold]
Accepted scope: [...]
Conditions / Exclusions: [...]
Residual risk: [...]
Reason and comments: [...]

8. KẾ HOẠCH THEO DÕI
Action ID | Action | Owner | Due date | Closure evidence
[...]     | [...]  | [...] | [...]    | [...]

9. SIGN-OFF
Role | Name | Scope of authority | Decision | Signature | Date/time
Process Owner | [...] | [...] | [...] | [...] | [...]
Business SME Lead | [...] | [...] | [...] | [...] | [...]
Data Owner | [...] | [...] | [...] | [...] | [...]
Finance Owner | [...] | [...] | [...] | [...] | [...]
Security/Control Owner | [...] | [...] | [...] | [...] | [...]
Technical Owner | [...] | [...] | [...] | [...] | [...]
IT Operations Owner | [...] | [...] | [...] | [...] | [...]
Test Manager | [...] | Test completeness | [...] | [...] | [...]

10. GOVERNANCE DECISION
Gate ID: [...]
Decision authority: [...]
Decision: [Pass / Pass with Conditions / Hold / Fail]
Conditions / Next action: [...]
Decision timestamp: [...]

APPENDICES
- UAT test report: [...]
- Evidence index: [...]
- Defect register: [...]
- Reconciliation reports: [...]
- Waiver records: [...]
- Related change/release records: [...]
~~~

Mẫu này không thay thế biểu mẫu hoặc yêu cầu chữ ký điện tử đã được tổ chức phê duyệt. Nếu doanh nghiệp có hệ thống e-signature hoặc workflow approval, cần lưu ID giao dịch, audit trail và bản nội dung được ký.

## 15. Ví dụ áp dụng biên bản cho quy trình P2P

### 15.1. Phạm vi ví dụ

Giả sử dự án kiểm thử P2P cho pháp nhân VN01, gồm:

1. Tạo purchase requisition.
2. Phê duyệt requisition.
3. Tạo purchase order.
4. Nhận hàng và ghi goods receipt.
5. Nhận invoice, matching và posting AP.
6. Lập payment proposal, kiểm tra maker-checker và tạo bank file.

Biên bản ACC-UAT-P2P-01 chỉ bao phủ VN01 và build UAT-R3. Các pháp nhân khác, intercompany procurement và payment cross-border được ghi trong exclusions nếu chưa kiểm thử.

### 15.2. Evidence và kết quả

| Acceptance criterion | Evidence | Kết quả |
|---|---|---|
| PR/PO approval theo hạn mức | UAT-P2P-01 đến 05, workflow log | Pass |
| GR khớp PO và quantity | Material document và receiving evidence | Pass |
| Invoice matching và AP posting | Invoice document, match report, FI reference | Pass |
| Payment maker-checker | Role/SoD test và approval log | Pass |
| Bank file đúng batch đã duyệt | File manifest/hash và export log | Pass |
| Bank response/reconciliation | Bank test response và statement mapping | Pass |

Giả sử 80 test case được lập, 80 đã thực thi, 78 pass, 2 fail; một lỗi S3 về bố cục báo cáo, một lỗi S2 về hiển thị payment status sau timeout. Nếu lỗi S2 khiến người dùng có thể gửi lại payment chưa rõ trạng thái, đây là rủi ro tài chính và không được xem như lỗi giao diện.

### 15.3. Quyết định nghiệm thu

Process Owner có thể chấp nhận các bước PR/PO/GR/AP đã đạt, nhưng không ký Accepted cho toàn bộ P2P nếu payment status chưa được xử lý. Có thể:

- Tách phạm vi thành P2P upstream và payment execution nếu governance cho phép.
- Giữ payment execution ở trạng thái Hold.
- Sửa lỗi, retest unknown outcome và duplicate prevention.
- Lập sign-off riêng hoặc amendment cho phần payment sau khi đạt.

Không ghi một chữ ký “P2P Accepted” rồi để phần payment chưa đạt trong ghi chú nhỏ. Tên quyết định phải phản ánh đúng scope.

### 15.4. Các bên ký

- P2P Process Owner: xác nhận luồng mua hàng, nhận hàng và AP trong scope.
- Warehouse/Receiving Owner: xác nhận GR và số lượng.
- AP/Finance Owner: xác nhận invoice matching, posting và công nợ.
- Treasury/Bank Integration Owner: xác nhận payment file, trạng thái và đối soát.
- Security/Control Owner: xác nhận SoD maker-checker.
- Test Manager: xác nhận test execution/evidence.

## 16. Ví dụ áp dụng cho Inventory và kiểm kê

### 16.1. Phạm vi

Biên bản ACC-UAT-INV-02 có thể bao phủ chuyển kho hai bước giữa WH-A và WH-B, partial receipt, stock-in-transit, physical count và inventory adjustment cho một nhóm item được chỉ định.

### 16.2. Các xác nhận

| Nội dung | Chủ sở hữu xác nhận | Evidence |
|---|---|---|
| Goods issue tại nguồn | Source Warehouse Lead | Transfer/GI document |
| Goods receipt tại đích | Destination Warehouse Lead | GR/count evidence |
| Stock-in-transit và variance | Inventory Control | Stock report/reconciliation |
| Hàng hỏng/quarantine | Quality Owner | Inspection/disposition |
| Valuation và FI posting | Finance/Costing Owner | FI document/account report |
| Interface/status | IT Integration Owner | Message log/correlation ID |

Nếu quantity khớp nhưng FI posting sai tài khoản, Warehouse không thể ký thay Finance rằng toàn bộ Inventory process đã đạt. Có thể ghi nhận phần physical flow đạt và phần accounting acceptance còn Hold.

## 17. Ví dụ áp dụng cho Payroll

### 17.1. Phạm vi và owner

Payroll UAT thường liên quan nhiều chủ sở hữu:

- HR Data Owner: hồ sơ, tổ chức, ngày hiệu lực và dữ liệu cá nhân.
- Time Management Owner: bảng công, OT, nghỉ phép và phê duyệt.
- Payroll Process Owner: tính lương, khấu trừ và kết quả.
- Finance Owner: posting, cost center, liability và GL.
- Security/Privacy Owner: quyền xem lương và dữ liệu nhạy cảm.
- Treasury Owner: payment file, approval và kết quả ngân hàng.

### 17.2. Các tiêu chí ký

- Nhân viên, assignment và effective date đúng.
- Bảng công đã duyệt được sử dụng đúng kỳ.
- Gross-to-net calculation và payroll result được đối chiếu.
- Retroactive adjustment có reference, không sửa bảng lương đã khóa trái quy trình.
- Phân bổ cost center đúng ngày làm việc.
- Payroll posting và GL reconciliation đạt.
- Người lập bảng lương không tự duyệt hoặc phát hành lệnh chi.
- Quyền BI không làm lộ lương cá nhân ngoài scope.

Nếu Payroll Owner ký kết quả tính lương nhưng Finance chưa ký posting, biên bản phải ghi rõ payroll calculation accepted và financial posting pending. Không biến hai xác nhận thành một.

## 18. Thay đổi sau khi ký và quản lý amendment

### 18.1. Khi nào cần amendment hoặc sign-off mới?

Phải đánh giá lại khi:

- Thay đổi build/configuration ảnh hưởng quy trình.
- Thay role, approval limit hoặc data scope.
- Thay mapping, master data hoặc posting rule trọng yếu.
- Thay interface contract hoặc bank format.
- Thay acceptance criteria/scope.
- Phát hiện defect mới ảnh hưởng kết quả đã ký.
- Waiver hết hạn hoặc workaround không còn an toàn.

### 18.2. Cách xử lý

1. Ghi change/defect ID và mô tả tác động.
2. Xác định phần sign-off cũ bị ảnh hưởng.
3. Chọn retest/regression cần thiết.
4. Cập nhật evidence và defect status.
5. Phát hành amendment với version mới hoặc sign-off mới.
6. Thu thập lại chữ ký của các owner bị ảnh hưởng.
7. Liên kết bản cũ, bản mới và lý do thay đổi.

Không sửa âm thầm nội dung biên bản đã ký hoặc thay file đính kèm mà không có lịch sử.

### 18.3. Phân biệt sign-off UAT và go-live approval

UAT sign-off xác nhận người dùng chấp nhận quy trình trong scope và điều kiện đã ghi. Go-live approval còn cần:

- Cutover readiness.
- Migration/reconciliation sign-off.
- Security/role provisioning.
- Technical/operations readiness.
- Backup/restore/rollback.
- Support roster, training và communications.
- Known issue/risk acceptance ở cấp release.

Process Owner ký UAT không tự động cho phép triển khai production. Quyết định go-live thuộc governance và thẩm quyền release đã xác định.

## 19. Lưu trữ, phát hành và hậu kiểm

### 19.1. Nơi lưu hồ sơ

Biên bản và evidence cần được lưu tại repository chính thức của dự án/tổ chức, có:

- Quyền truy cập theo vai trò.
- Versioning và audit trail.
- Liên kết đến test management/defect/change system.
- Retention và legal hold theo policy.
- Khả năng truy xuất theo process, release, owner và acceptance ID.

Không lưu bản duy nhất trong email cá nhân, máy cá nhân hoặc thư mục chia sẻ không kiểm soát.

### 19.2. Sau khi ký

- Gửi bản đã ký tới các stakeholder cần biết.
- Cập nhật trạng thái UAT/process gate.
- Theo dõi condition/waiver tới khi đóng.
- Chuyển known issues và workaround sang support.
- Bàn giao evidence và owner cho IT Operations.
- Giữ biên bản liên kết với release/cutover decision.

### 19.3. Hậu kiểm sau go-live

Sau go-live, đối chiếu kết quả production với giả định UAT:

- Giao dịch đầu tiên theo process có kết quả như expected không?
- Có defect leakage hoặc exception chưa được dự đoán không?
- Workaround có hoạt động và được ghi nhận không?
- Quyền thực tế có đúng scope?
- Dữ liệu, số dư và posting có khớp?
- Owner có hoàn tất điều kiện acceptance đúng hạn?

Nếu production cho thấy rủi ro vượt phạm vi đã chấp nhận, escalated theo incident/change process và xem xét mở lại acceptance.

## 20. Ma trận kiểm thử biên bản và sign-off

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| UAT-SO-01 | Biên bản không có process ID/owner | Không cho phát hành sign-off |
| UAT-SO-02 | Scope chỉ có VN01 nhưng ghi chấp nhận toàn bộ pháp nhân | Phát hiện phạm vi không khớp, yêu cầu sửa |
| UAT-SO-03 | Process Owner không có thẩm quyền | Chuyển đúng authorized owner, trạng thái Pending |
| UAT-SO-04 | Người ký thay không có delegation hợp lệ | Từ chối chữ ký |
| UAT-SO-05 | Không có evidence cho acceptance criterion trọng yếu | Không được đánh dấu Passed/Accepted |
| UAT-SO-06 | Evidence thiếu build/user/time/test data | Trả lại bổ sung traceability |
| UAT-SO-07 | Có S1 open | Reject/Hold; không conditional acceptance thông thường |
| UAT-SO-08 | Có S2 ảnh hưởng payment/approval | Hold cho tới khi fix hoặc xử lý theo hard gate |
| UAT-SO-09 | Có S3 với workaround đã test | Chỉ conditional acceptance khi owner/due date/approval đủ |
| UAT-SO-10 | Có S4 không ảnh hưởng nghiệp vụ | Ghi known issue và owner theo quyết định |
| UAT-SO-11 | Data Owner chưa xác nhận migration | Data acceptance Pending; không ghi toàn bộ data pass |
| UAT-SO-12 | Finance chưa xác nhận posting/GL | Financial acceptance Pending |
| UAT-SO-13 | Security chưa xác nhận role/SoD | Security/control acceptance Pending |
| UAT-SO-14 | IT Operations chưa xác nhận runbook/support | Operational acceptance Pending |
| UAT-SO-15 | Process Owner ký nhưng không có test report | Sign-off pack không đầy đủ |
| UAT-SO-16 | Người dùng không phản hồi | Pending/Hold, không suy ra acceptance |
| UAT-SO-17 | Biên bản Accepted with Conditions thiếu expiry | Không hợp lệ; yêu cầu bổ sung |
| UAT-SO-18 | Waiver hết hạn | Escalate, review lại và không tự gia hạn |
| UAT-SO-19 | Sửa build sau khi ký | Impact assessment và amendment/retest |
| UAT-SO-20 | Một subprocess bị Hold nhưng biên bản ghi toàn process Accepted | Chặn hoặc sửa scope/decision |
| UAT-SO-21 | Chữ ký không gắn version biên bản | Không đủ bằng chứng xác định nội dung đã ký |
| UAT-SO-22 | Go-live chưa được authorized approver quyết định | UAT sign-off không tự chuyển thành release approval |
| UAT-SO-23 | Production phát hiện lỗi vượt rủi ro đã chấp nhận | Incident và reopen acceptance nếu cần |
| UAT-SO-24 | Evidence có dữ liệu lương/tài khoản chưa mask | Không phát hành hồ sơ cho người không có quyền |

## 21. Chỉ số theo dõi chất lượng nghiệm thu

| Chỉ số | Cách hiểu |
|---|---|
| Process sign-off coverage | Tỷ lệ process trong scope có quyết định sign-off hợp lệ |
| Owner assignment coverage | Tỷ lệ process có Process Owner được chỉ định |
| Evidence completeness | Tỷ lệ acceptance criteria có evidence truy vết được |
| Open defect by severity | Defect còn mở theo S1–S4 |
| Conditional acceptance count | Số process được chấp nhận có điều kiện |
| Overdue condition count | Số điều kiện/waiver quá hạn |
| Pending owner sign-off age | Thời gian chờ người có thẩm quyền ký |
| Reopen rate | Tỷ lệ sign-off phải mở lại do change/defect |
| Post-go-live defect leakage | Lỗi phát hiện sau production có liên quan UAT |
| Cross-functional sign-off completeness | Mức đầy đủ chữ ký Data/Finance/Security/IT/Ops theo scope |

Không tối ưu tỷ lệ sign-off bằng cách gộp nhiều quy trình hoặc hạ scope. Chỉ số cần phản ánh đúng phạm vi và rủi ro còn lại.

## 22. Quy tắc kiểm soát phát hành biên bản

Trước khi phát hành:

1. Kiểm tra acceptance ID và version không trùng.
2. Xác nhận process owner và các signatory.
3. Khóa scope, exclusions và build/config version.
4. Kiểm tra test report, evidence index và defect register.
5. Xác minh waiver có approver, owner và expiry.
6. Kiểm tra chữ ký gắn đúng nội dung/version.
7. Mask thông tin nhạy cảm trong bản phân phối.
8. Lưu bản chính và audit trail trong repository chính thức.
9. Cập nhật trạng thái gate và release tracker.
10. Thông báo các condition và action owner.

Nếu phát hiện lỗi trong biên bản sau khi phát hành, tạo correction/amendment version. Không xóa bản cũ khỏi lịch sử.

## 23. Các tình huống cần từ chối ký hoặc yêu cầu làm rõ

Process Owner hoặc signatory cần yêu cầu làm rõ khi:

- Không biết chính xác process/build/pháp nhân được ký.
- Acceptance criteria thay đổi sau test nhưng không có phê duyệt.
- Test report và biên bản có số liệu khác nhau.
- Có test blocked/not run nhưng báo cáo ghi toàn bộ pass.
- Defect trọng yếu bị đổi severity mà không có đánh giá.
- Workaround chưa được thử hoặc không có người vận hành.
- Reconciliation chỉ có tổng số mà thiếu chi tiết theo khóa/chứng từ.
- Không xác định được ai chịu trách nhiệm với rủi ro còn mở.
- Chữ ký của một owner được dùng để thay cho owner chuyên môn khác.
- Có áp lực ký để đáp ứng lịch nhưng evidence chưa đầy đủ.

Nếu không đủ cơ sở, ghi ý kiến và trạng thái Hold/Reject thay vì ký với giả định rằng nhóm dự án sẽ hoàn tất sau.

## 24. Bài tập thực hành

### Đề bài

Một dự án ERP hoàn tất UAT cho ba quy trình:

- P2P: PR, PO, GR, invoice matching và payment.
- Inventory: chuyển kho, partial receipt, kiểm kê và adjustment.
- Payroll: time approval, payroll calculation, posting và payment file.

P2P có 60/60 test đã chạy, 58 pass, 2 fail; một lỗi S2 ở trạng thái payment unknown sau timeout, một lỗi S3 về bố cục báo cáo. Inventory có 45/45 test pass nhưng Finance chưa ký account determination. Payroll có 50 test, 48 pass, 1 blocked do BI scope và 1 fail S2 do payroll processor có thể tự approve. Process Owners đã ký nháp nhưng chưa có Security/Finance sign-off.

1. Có thể ký Accepted cho toàn bộ ba quy trình không? Giải thích theo từng process.
2. P2P cần xử lý lỗi S2 thế nào trước khi ký payment execution?
3. Inventory có thể ghi physical flow accepted và financial posting pending không? Biên bản cần ghi gì?
4. Payroll có những hard blocker nào?
5. Ai cần ký phần nghiệp vụ, dữ liệu/tài chính, bảo mật và vận hành?
6. Nếu chỉ P2P upstream đạt, có thể tách phạm vi nghiệm thu như thế nào?
7. Những thông tin nào phải có trong waiver cho lỗi S3?
8. Nếu build thay đổi sau khi ký, cần làm gì?

### Gợi ý tự đối chiếu

1. Không ký Accepted toàn bộ. P2P có S2 payment unknown; Inventory thiếu Finance sign-off; Payroll có S2 SoD và test BI blocked, Security chưa ký.
2. Tra cứu trạng thái ngân hàng, kiểm tra idempotency và sao kê; chứng minh không có duplicate payment; retest và đối soát trước khi ký payment execution.
3. Có thể tách physical transfer/count acceptance khỏi accounting acceptance nếu governance cho phép; ghi scope, phần đạt, phần pending, owner Finance, evidence còn thiếu và điều kiện ký tiếp.
4. S2 payroll processor tự approve là hard blocker; BI scope blocked là gap cần giải quyết/đánh giá trước khi chấp nhận data access.
5. Process Owner ký nghiệp vụ; Data/Finance Owner ký dữ liệu và posting; Security/Control Owner ký role/SoD; IT Operations ký support/monitoring; Test Manager xác nhận test evidence.
6. Tách PR/PO/GR/AP upstream thành acceptance ID riêng, loại payment execution khỏi scope và ghi rõ dependency/known issue. Không đặt tên biên bản bao phủ toàn P2P.
7. Defect ID, impact, workaround đã test, owner, due date, approver, expiry, remediation và closure evidence.
8. Impact assessment, xác định sign-off bị ảnh hưởng, retest/regression, amendment version và thu thập lại chữ ký owner liên quan.

## 25. Checklist nghiệm thu theo quy trình và chủ sở hữu

- [ ] Mỗi process/subprocess có Process Owner và phạm vi thẩm quyền rõ.
- [ ] Acceptance ID, release, build, pháp nhân, đơn vị và test cycle được ghi.
- [ ] In-scope, exclusions, dependencies và data cut-off được nêu rõ.
- [ ] Acceptance criteria được baseline trước UAT.
- [ ] Test report và evidence truy vết tới requirement/process.
- [ ] Pass/fail/blocked/not run và mẫu số được báo cáo minh bạch.
- [ ] Defect có severity, owner, workaround, due date và quyết định.
- [ ] Không còn hard blocker hoặc S1/S2 không được xử lý hợp lệ.
- [ ] Data Owner xác nhận mapping/chất lượng/đối soát khi thuộc scope.
- [ ] Finance Owner xác nhận posting, subledger/GL và số dư khi thuộc scope.
- [ ] Security/Control Owner xác nhận role, scope, SoD và audit.
- [ ] Technical/Integration Owner xác nhận interface/configuration.
- [ ] IT Operations xác nhận runbook, monitoring, backup và support khi handover.
- [ ] Người ký đúng thẩm quyền; delegation có bằng chứng và thời hạn.
- [ ] Quyết định Accepted/Conditional/Rejected/Hold được ghi rõ.
- [ ] Waiver có risk owner, approver, workaround và expiry.
- [ ] Điều kiện còn lại có action owner, target date và closure evidence.
- [ ] Chữ ký gắn với đúng scope, version và timestamp.
- [ ] Biên bản có versioning, repository và audit trail.
- [ ] Change sau ký có impact assessment và amendment/retest.
- [ ] UAT sign-off được phân biệt với go-live approval.
- [ ] Known issues được bàn giao cho support và theo dõi sau go-live.

**Điểm cốt lõi:** Biên bản UAT phải ghi nhận quyết định của đúng chủ sở hữu cho đúng quy trình, đúng phạm vi và đúng phiên bản. Process Owner xác nhận nghiệp vụ; Data/Finance, Security, Technical và Operations xác nhận các phần chuyên môn tương ứng. Chữ ký chỉ có giá trị khi gắn với acceptance criteria, test evidence, defect, waiver và quyết định cụ thể. Nghiệm thu có điều kiện phải có owner, workaround, hạn xử lý và người chấp thuận; UAT sign-off không tự động thay thế quyết định go-live.
