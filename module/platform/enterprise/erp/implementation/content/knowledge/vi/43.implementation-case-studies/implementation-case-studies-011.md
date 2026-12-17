# Lập hồ sơ tư vấn ERP theo vai trò với quyết định fit-gap, phương án loại bỏ và bằng chứng chấp thuận

## 1. Mục tiêu và bối cảnh

Tư vấn ERP không kết thúc ở việc liệt kê yêu cầu hoặc trình bày chức năng của phần mềm. Nhóm tư vấn phải giúp doanh nghiệp hiểu quy trình hiện tại, xác định yêu cầu cần đáp ứng, đánh giá mức độ phù hợp của giải pháp, so sánh các phương án xử lý khoảng cách và ghi nhận quyết định có thẩm quyền. Kết quả cần đủ rõ để đội thiết kế, cấu hình, tích hợp, dữ liệu, kiểm thử và vận hành có thể tiếp tục công việc mà không phải diễn giải lại các quyết định quan trọng.

Hồ sơ tư vấn ERP theo vai trò là tập hợp có cấu trúc các bằng chứng và quyết định từ những bên liên quan. Mỗi vai trò cung cấp một góc nhìn khác nhau: lãnh đạo xác định mục tiêu và giới hạn đầu tư; process owner chịu trách nhiệm quy trình; key user mô tả công việc thực tế; Finance và Control xác nhận yêu cầu tài chính/kiểm soát; Data Owner xác nhận dữ liệu; IT/Architecture đánh giá khả năng kỹ thuật; Security xác nhận quyền và rủi ro; Procurement/Legal xác nhận điều khoản và phạm vi thương mại.

Fit-gap analysis xác định phần nào của yêu cầu được đáp ứng sẵn, phần nào cần cấu hình, điều chỉnh quy trình, tích hợp, xử lý dữ liệu hoặc phát triển bổ sung. Với mỗi gap, hồ sơ phải ghi các phương án đã xem xét, phương án được chọn, phương án bị loại và lý do loại. Quyết định chỉ có giá trị khi có bằng chứng và người có thẩm quyền chấp thuận.

Trong dịch vụ ERP_IMPLEMENTATION, hồ sơ này là đầu vào cho solution design, scope baseline, estimate, implementation plan, test strategy, change control và nghiệm thu. Nếu fit-gap hoặc quyền quyết định không rõ, dự án dễ phát sinh customization ngoài kiểm soát, tranh chấp phạm vi, thiếu test coverage và chi phí vận hành tăng.

### Kết quả học tập

Sau bài học, người học có thể:

- Lập hồ sơ tư vấn theo từng vai trò và quyền quyết định.
- Chuyển lời nói của stakeholder thành yêu cầu có mã, phạm vi và tiêu chí kiểm chứng.
- Phân loại fit-gap và xác định mức độ ảnh hưởng.
- Xây dựng các phương án xử lý gap, so sánh và loại bỏ lựa chọn có căn cứ.
- Xác định ai đề xuất, ai review, ai phê duyệt và bằng chứng nào chứng minh chấp thuận.
- Liên kết quyết định fit-gap với scope, chi phí, lịch, rủi ro, kiểm thử và hợp đồng.
- Tạo bộ hồ sơ đủ khả năng truy nguyên từ nhu cầu đến nghiệm thu.

## 2. Hồ sơ tư vấn ERP gồm những gì?

Hồ sơ tư vấn không phải một file ghi biên bản họp duy nhất. Đây là bộ tài liệu có liên kết, trong đó mỗi quyết định có nguồn gốc, owner và bằng chứng:

1. **Engagement brief:** mục tiêu tư vấn, phạm vi, giả định, giới hạn và người bảo trợ.
2. **Stakeholder/role register:** vai trò, quyền quyết định, phạm vi tham gia và người thay thế.
3. **Current-state evidence:** quy trình hiện tại, hệ thống, dữ liệu, báo cáo, kiểm soát và vấn đề.
4. **Requirement register:** yêu cầu có mã, nguồn, mức ưu tiên và tiêu chí chấp nhận.
5. **Fit-gap register:** kết quả đánh giá từng yêu cầu so với năng lực ERP.
6. **Option assessment:** các phương án xử lý, đánh giá tác động và lựa chọn bị loại.
7. **Decision log:** quyết định, người phê duyệt, thời điểm, lý do và điều kiện.
8. **Acceptance evidence:** biên bản, sign-off, test result, prototype và xác nhận chuyên môn.
9. **Scope/cost/schedule impact:** thay đổi phạm vi, effort, chi phí, tiến độ và dependency.
10. **Open item/risk register:** vấn đề chưa giải quyết, owner và thời hạn.

Các tài liệu có thể nằm trong một repository hoặc công cụ quản lý yêu cầu, nhưng cần một mã định danh chung để liên kết. Không để requirement, fit-gap, quyết định và test case ở các bảng riêng không thể đối chiếu.

## 3. Nguyên tắc lập hồ sơ theo vai trò

### 3.1. Ghi nhận quan điểm, không chỉ ghi chức danh

Một người có thể giữ nhiều vai trò, nhưng hồ sơ phải ghi rõ người đó đang phát biểu với tư cách nào. Ví dụ, IT Manager có thể là system owner nhưng không mặc nhiên có quyền chấp nhận thay đổi chính sách mua hàng.

### 3.2. Tách sự kiện, nhận định và quyết định

- **Sự kiện:** dữ kiện quan sát được, ví dụ có ba cấp phê duyệt trong quy trình hiện tại.
- **Nhận định:** đánh giá, ví dụ quy trình hiện tại mất nhiều thời gian do chuyển hồ sơ thủ công.
- **Yêu cầu:** kết quả mong muốn, ví dụ hệ thống phải xác định đúng approver theo hạn mức.
- **Quyết định:** phương án được chọn bởi người có thẩm quyền.
- **Bằng chứng chấp thuận:** chữ ký, approval record, biên bản hoặc kết quả thử nghiệm được xác nhận.

Không ghi một nhận định trong buổi workshop thành yêu cầu đã được phê duyệt nếu chưa có xác nhận.

### 3.3. Một yêu cầu có một owner chịu trách nhiệm

Yêu cầu có thể cần nhiều người review, nhưng phải có business owner chịu trách nhiệm về mục đích và tiêu chí nghiệp vụ. Các yêu cầu kỹ thuật, dữ liệu, bảo mật và hợp đồng cũng cần owner tương ứng.

### 3.4. Chấp thuận phải đúng thẩm quyền

Người tham dự workshop, người ghi biên bản hoặc người cấu hình không mặc nhiên là người có quyền phê duyệt. Phải xác định delegation of authority, policy nội bộ và điều khoản hợp đồng.

### 3.5. Bằng chứng phải gắn với phiên bản

Mọi quyết định cần tham chiếu phiên bản requirement, process design, prototype, estimate hoặc solution option đã được review. Nếu tài liệu thay đổi sau khi ký, phải có lịch sử và xác định quyết định cũ còn hiệu lực hay cần phê duyệt lại.

## 4. Vai trò và trách nhiệm trong buổi tư vấn

| Vai trò | Quan tâm chính | Đầu vào/bằng chứng | Quyết định hoặc xác nhận |
|---|---|---|---|
| Executive sponsor/Steering | Mục tiêu, giá trị, ngân sách, rủi ro và chiến lược | Business case, scope, option assessment | Ưu tiên, đầu tư, ngoại lệ vượt thẩm quyền |
| Process owner | Quy trình đầu-cuối, policy và KPI | Process map, control, requirement | Yêu cầu nghiệp vụ và phương án quy trình |
| Key user/Super user | Công việc hằng ngày, ngoại lệ và khả năng sử dụng | Scenario, form, volume, pain point | Xác nhận tính phù hợp khi thực hành |
| Finance/Controller | Posting, báo cáo, close, thuế và kiểm soát | Account mapping, reconciliation, audit requirement | Xác nhận kết quả tài chính/kiểm soát |
| Data owner/Steward | Định nghĩa, chất lượng và ownership dữ liệu | Data dictionary, source, quality profile | Quy tắc dữ liệu và chấp nhận dữ liệu |
| IT/System owner | Landscape, vận hành, hiệu năng và khả năng hỗ trợ | System inventory, NFR, operations model | Tính khả thi và readiness kỹ thuật |
| Solution/Enterprise Architect | Kiến trúc, tích hợp, mở rộng và vòng đời | Architecture, interface, technology standard | Tuân thủ kiến trúc và exception |
| Security/IAM/Control | Quyền, SoD, audit và bảo mật | Role matrix, threat/risk, control design | Chấp thuận kiểm soát theo policy |
| Procurement/Legal | Scope, SOW, license, trách nhiệm và điều khoản | Contract, pricing, acceptance clause | Chấp thuận thương mại/pháp lý |
| Implementation partner/vendor | Năng lực sản phẩm, giới hạn và estimate | Product documentation, demo, estimate | Xác nhận khả năng sản phẩm và cam kết cung cấp |
| PMO/Project manager | Phạm vi, lịch, nguồn lực và dependency | Plan, RAID, estimate | Quản lý baseline và điều phối thay đổi |

### 4.1. Executive sponsor

Tư vấn cần làm rõ:

- Kết quả kinh doanh nào cần cải thiện?
- Phạm vi nào bắt buộc, phạm vi nào có thể triển khai theo giai đoạn?
- Ngân sách, thời hạn và mức rủi ro chấp nhận được là gì?
- Các nguyên tắc không được vi phạm là gì, ví dụ tuân thủ pháp lý, kiểm soát tài chính hoặc bảo mật?
- Ai có quyền quyết định khi các đơn vị không thống nhất?

Đầu ra là mục tiêu, guardrail, tiêu chí ưu tiên và cơ chế ra quyết định. Sponsor không cần phê duyệt từng cấu hình chi tiết nếu đã giao quyền cho process owner hoặc design authority.

### 4.2. Process owner

Tập trung vào quy trình đầu-cuối:

- Trigger, actor, input, activity, output và control point.
- Trường hợp chuẩn và ngoại lệ.
- Hạn mức, phê duyệt, phân quyền và trách nhiệm.
- KPI hiện tại và target.
- Điều gì cần giữ nguyên vì policy/luật/kiểm soát?
- Điều gì có thể chuẩn hóa hoặc đơn giản hóa?

Process owner phải xác nhận yêu cầu nghiệp vụ và chấp thuận thay đổi quy trình trong phạm vi quyền hạn.

### 4.3. Key user và người thực hiện

Key user mô tả công việc thực tế thay vì chỉ đọc quy trình trên tài liệu:

- Một giao dịch đi qua các bước nào?
- Người dùng thường phải xử lý trường hợp nào ngoài quy trình chuẩn?
- Dữ liệu được lấy từ đâu và nhập ở đâu?
- Có bước nhập lại, đối chiếu hoặc phê duyệt ngoài hệ thống không?
- Lỗi thường gặp và workaround hiện tại là gì?
- Tiêu chí nào chứng minh người dùng hoàn thành được nhiệm vụ?

Ý kiến key user là bằng chứng quan trọng về usability và thực tế vận hành, nhưng thay đổi policy vẫn cần process owner phê duyệt.

### 4.4. Finance, Controller và Internal Control

Kiểm tra:

- Chart of accounts, legal entity, cost center và profit center.
- Posting rule, tax, currency, payment term và period close.
- Subledger-to-GL reconciliation.
- Approval, maker-checker và SoD.
- Audit trail, retention và báo cáo quản trị.
- Opening balance, open items và cut-off.

Finance xác nhận tính đúng đắn của kết quả tài chính theo phạm vi trách nhiệm; không chỉ xác nhận màn hình chạy được.

### 4.5. Data owner và Data Steward

Làm rõ:

- Data domain và system of record.
- Định nghĩa trường, code set và key.
- Data quality rule, duplicate và mandatory field.
- Quy trình tạo, sửa, khóa và lưu trữ.
- Mapping source-to-target và cách xử lý exception.
- Quyền sở hữu, quyền truy cập và thời hạn lưu.

Data owner quyết định ý nghĩa và tiêu chuẩn dữ liệu; steward vận hành theo quy tắc đã duyệt.

### 4.6. IT, Architecture và Integration

Đánh giá:

- System landscape, environment và dependency.
- API/interface, source/target và data contract.
- Authentication, encryption, network và monitoring.
- Availability, performance, scalability và recovery.
- Extension, customization và technical debt.
- Upgrade compatibility, vendor support và license.
- Logging, retry, idempotency, reconciliation và ownership.

Nhóm kỹ thuật đánh giá tính khả thi và rủi ro kỹ thuật; business owner vẫn quyết định mục tiêu nghiệp vụ.

### 4.7. Security/IAM và Control Owner

Kiểm tra:

- Business role và authorization scope.
- Segregation of Duties.
- Privileged/service account.
- Joiner/mover/leaver và access review.
- Audit log, privacy và data access.
- Emergency access và kiểm soát bù.

Không loại bỏ một control bắt buộc chỉ vì cấu hình khó hoặc làm tăng effort.

### 4.8. Procurement, Legal và PMO

Procurement/Legal xác nhận phạm vi hợp đồng, license, trách nhiệm, acceptance clause, bảo hành và điều kiện thanh toán. PMO quản lý scope baseline, estimate, lịch, nguồn lực, risk và change control. Cần phân biệt estimate kỹ thuật với cam kết thương mại được phê duyệt.

## 5. Chuẩn bị hoạt động tư vấn

### 5.1. Xác định mục tiêu và phạm vi

Trước workshop, ghi rõ:

- Quy trình/module/pháp nhân được khảo sát.
- Quyết định cần đạt sau buổi tư vấn.
- Các vấn đề nằm ngoài phạm vi.
- Người cần tham dự và quyền quyết định của họ.
- Tài liệu cần chuẩn bị.
- Cách ghi nhận và xác nhận kết quả.

### 5.2. Thu thập tài liệu đầu vào

Tùy phạm vi, yêu cầu:

- Process map, SOP và policy hiện tại.
- Biểu mẫu, báo cáo và spreadsheet đang dùng.
- Mẫu giao dịch và dữ liệu đã ẩn danh.
- Volume, seasonality và KPI hiện tại.
- System/interface inventory.
- Role/access matrix.
- Audit finding, incident và backlog.
- Hợp đồng, SOW và giới hạn license có liên quan.

Không coi tài liệu cũ là hiện trạng đã xác minh. Ghi nguồn, ngày cập nhật và người xác nhận.

### 5.3. Phân biệt bằng chứng

Ưu tiên bằng chứng quan sát được: walkthrough, sample transaction, log, report, control evidence và system demo. Phỏng vấn cho biết nhận định và kinh nghiệm; cần đối chiếu với dữ liệu vận hành khi có thể.

## 6. Từ vấn đề đến yêu cầu có thể kiểm chứng

Một yêu cầu tốt mô tả kết quả cần đạt, phạm vi và tiêu chí chấp nhận, không khóa sớm vào một cách triển khai.

Ví dụ:

- **Vấn đề:** PO có giá trị lớn đôi khi được chuyển nhầm approver khi thay đổi cost center.
- **Nhu cầu:** bảo đảm phê duyệt đúng theo hạn mức và thẩm quyền.
- **Yêu cầu:** hệ thống phải xác định approver theo legal entity, cost center và delegated authority có hiệu lực tại thời điểm submit; lưu lịch sử quyết định và người phê duyệt.
- **Tiêu chí chấp nhận:** test các trường hợp dưới/ngang/trên hạn mức, thay đổi cost center, approver vắng mặt và delegation hết hạn; kết quả phải đúng ma trận được process owner phê duyệt.

### 6.1. Mã và cấu trúc requirement

Đề xuất các trường:

| Trường | Mô tả |
|---|---|
| Requirement ID | Mã duy nhất, không tái sử dụng |
| Source/role | Vai trò và nguồn yêu cầu |
| Process/module | Quy trình và module |
| Statement | Yêu cầu rõ, có thể kiểm chứng |
| Rationale | Vấn đề hoặc giá trị cần giải quyết |
| Priority | Mandatory, High, Medium, Low hoặc thang đã duyệt |
| Acceptance criteria | Điều kiện đạt |
| Control/regulatory link | Policy, luật hoặc kiểm soát liên quan |
| Owner/approver | Người chịu trách nhiệm và phê duyệt |
| Related IDs | Fit-gap, design, test, change và evidence |
| Status/version | Trạng thái và phiên bản |

### 6.2. Phân loại yêu cầu

- Functional requirement.
- Non-functional requirement.
- Data requirement.
- Integration requirement.
- Security/control requirement.
- Reporting/analytics requirement.
- Regulatory/localization requirement.
- Migration/cutover requirement.
- Operational/support requirement.

Phân loại giúp không bỏ sót các yêu cầu phi chức năng, dữ liệu và vận hành vốn thường ít được nêu trong demo chức năng.

## 7. Fit-gap là gì?

Fit-gap là quá trình đối chiếu yêu cầu đã xác nhận với năng lực chuẩn của giải pháp trong bối cảnh cấu hình, phiên bản, license và phạm vi thực tế.

- **Fit:** giải pháp đáp ứng yêu cầu bằng năng lực chuẩn hoặc cấu hình được hỗ trợ.
- **Partial fit:** đáp ứng một phần hoặc cần điều kiện/quy trình bổ sung.
- **Gap:** chưa đáp ứng yêu cầu theo cách được chấp thuận.
- **Not assessed:** chưa đủ bằng chứng để kết luận.
- **Out of scope:** không nằm trong phạm vi đánh giá hiện tại; phải có lý do và owner.

Fit không có nghĩa chỉ cần vendor nói “có chức năng”. Cần xác nhận hành vi, điều kiện, license, phiên bản, giới hạn và test evidence. Gap không đồng nghĩa bắt buộc phải custom; có thể xử lý bằng chuẩn hóa quy trình, cấu hình, tích hợp, data remediation hoặc thay đổi phạm vi.

## 8. Phân loại gap và hướng xử lý

| Loại gap | Dấu hiệu | Hướng xử lý thường xem xét |
|---|---|---|
| Process gap | Quy trình hiện tại khác quy trình chuẩn ERP | Chuẩn hóa hoặc thay đổi quy trình |
| Configuration gap | Rule có thể đáp ứng qua tham số/cấu hình hỗ trợ | Cấu hình và kiểm thử |
| Functional gap | Năng lực chuẩn thiếu hành vi cần thiết | Đánh giá extension, giải pháp khác hoặc đổi yêu cầu |
| Data gap | Dữ liệu thiếu, sai, trùng hoặc không có owner | Data cleansing, mapping, governance |
| Integration gap | Cần trao đổi dữ liệu/trạng thái với hệ thống khác | API/interface, middleware hoặc thay đổi system boundary |
| Reporting gap | Thiếu chỉ số, dimension hoặc báo cáo | Standard report, analytics hoặc data platform |
| Security/control gap | Role, SoD, audit hoặc control chưa đáp ứng | Role redesign, workflow/control change |
| Localization gap | Yêu cầu thuế, pháp lý, ngôn ngữ hoặc địa phương | Local feature, approved localization hoặc giải pháp hợp lệ |
| Non-functional gap | Hiệu năng, availability, recovery hoặc scale chưa đạt | Architecture/platform redesign, capacity hoặc service change |
| Operational gap | Thiếu monitoring, support, runbook hoặc ownership | Operating model và service readiness |

### 8.1. Mức độ nghiêm trọng

Đánh giá gap theo:

- Bắt buộc pháp lý/kiểm soát hay chỉ là preference.
- Tác động tài chính, khách hàng, vận hành và dữ liệu.
- Số quy trình, người dùng, pháp nhân bị ảnh hưởng.
- Tần suất và khối lượng.
- Có workaround an toàn hay không.
- Chi phí/rủi ro nếu không xử lý.
- Ảnh hưởng tới go-live và các giai đoạn sau.

Không đánh đồng priority của requirement với severity của gap. Một yêu cầu High có thể được đáp ứng hoàn toàn; một gap có severity Critical có thể phát sinh từ yêu cầu chưa được xếp hạng đúng.

## 9. Xây dựng phương án xử lý gap

Với mỗi gap, cần xem xét đủ các hướng phù hợp, không mặc định chọn custom:

1. **Adopt standard:** dùng nguyên trạng năng lực chuẩn.
2. **Configure:** cấu hình trong giới hạn được hỗ trợ.
3. **Process redesign:** thay đổi quy trình hoặc policy với phê duyệt của owner.
4. **Data remediation:** sửa nguồn, chuẩn hóa, mapping hoặc ownership dữ liệu.
5. **Integrate:** dùng hệ thống khác hoặc interface có kiểm soát.
6. **Extend/customize:** phát triển phần mở rộng khi lợi ích đủ lớn và rủi ro chấp nhận được.
7. **Manual controlled workaround:** thao tác thủ công có kiểm soát, chỉ khi phù hợp và có thời hạn.
8. **Defer/phase:** chuyển sang giai đoạn sau với owner và điều kiện rõ.
9. **Retire/withdraw requirement:** loại bỏ yêu cầu khi business owner xác nhận không còn cần và không vi phạm luật/kiểm soát/hợp đồng.
10. **No-fit/reconsider solution:** kết luận giải pháp không đáp ứng yêu cầu trọng yếu và cần đánh giá lại lựa chọn.

### 9.1. Không được loại bỏ yêu cầu bắt buộc một cách tùy tiện

Phương án loại bỏ (option elimination) là loại một lựa chọn triển khai sau khi đánh giá. Việc loại bỏ chính yêu cầu nghiệp vụ là quyết định khác, cần đúng business owner và có thể cần Legal, Compliance, Finance hoặc Security xác nhận.

Không được loại bỏ:

- Nghĩa vụ pháp lý hoặc thuế.
- Kiểm soát tài chính trọng yếu.
- Kiểm soát bảo mật và quyền truy cập bắt buộc.
- Yêu cầu audit/retention có hiệu lực.
- Điều kiện hợp đồng đã cam kết, trừ khi có change order hợp lệ.

Nếu requirement được rút khỏi scope, ghi lý do, người phê duyệt, tác động và phiên bản baseline thay đổi.

## 10. Tiêu chí đánh giá phương án

Mỗi phương án cần được đánh giá trên cùng một bộ tiêu chí:

- Mức đáp ứng business requirement.
- Tuân thủ pháp lý, control và audit.
- Tính khả thi kỹ thuật và kiến trúc.
- Tác động dữ liệu và tích hợp.
- Trải nghiệm người dùng và thay đổi quy trình.
- Effort, chi phí triển khai và total cost of ownership.
- Rủi ro delivery, vận hành và nâng cấp.
- Khả năng mở rộng, hỗ trợ và phụ thuộc vendor.
- Thời gian triển khai và ảnh hưởng cutover.
- Khả năng kiểm thử, monitoring và phục hồi.

### 10.1. Hard gate và weighted scoring

Trước khi chấm điểm, xác định hard gate. Phương án không đáp ứng điều kiện pháp lý, bảo mật, kiểm soát hoặc yêu cầu bắt buộc sẽ bị loại dù tổng điểm cao.

Với các phương án qua hard gate, có thể dùng thang điểm 1–5 và trọng số do doanh nghiệp phê duyệt. Ví dụ minh họa:

| Tiêu chí | Trọng số |
|---|---:|
| Business fit | 25% |
| Control/compliance | 20% |
| Maintainability/upgrade | 15% |
| Data/integration fit | 15% |
| User adoption | 10% |
| Lifecycle cost | 10% |
| Delivery risk | 5% |
| **Tổng** | **100%** |

Công thức:

\[
Điểm\ tổng = \sum_i \left(\frac{Điểm_i}{5}\times Trọng\ số_i\right)
\]

Điểm số hỗ trợ so sánh, không thay thế phán đoán và quyết định của người có thẩm quyền. Cần lưu cách chấm, người chấm, giả định và mức độ tin cậy của dữ liệu.

## 11. Ghi nhận phương án bị loại

Một hồ sơ tư vấn tốt phải thể hiện cả lựa chọn được chọn và lựa chọn bị loại. Nếu chỉ lưu phương án thắng, tổ chức sẽ không biết các rủi ro đã cân nhắc hoặc vì sao một đề xuất cũ không được chấp thuận.

Mỗi option bị loại cần ghi:

- Option ID và mô tả.
- Yêu cầu/gap được giải quyết.
- Lợi ích dự kiến.
- Điểm không đáp ứng hoặc rủi ro.
- Bằng chứng đã đánh giá.
- Lý do loại.
- Người review và người chấp thuận việc loại.
- Điều kiện xem xét lại nếu bối cảnh thay đổi.

### 11.1. Lý do loại có thể gồm

- Không đáp ứng hard gate pháp lý/kiểm soát/bảo mật.
- Không tương thích phiên bản hoặc không được vendor hỗ trợ.
- Chi phí vòng đời vượt ngưỡng được duyệt.
- Tạo technical debt hoặc phụ thuộc vendor quá lớn.
- Không đạt hiệu năng hoặc khả năng phục hồi.
- Tăng rủi ro dữ liệu trùng/mất hoặc thiếu đối soát.
- Không thể kiểm thử hoặc không có owner vận hành.
- Có phương án chuẩn đơn giản hơn đạt cùng mục tiêu.

Tránh lý do chung chung như “không phù hợp” hoặc “không khuyến nghị”. Phải nêu tiêu chí nào không đạt và bằng chứng nào hỗ trợ kết luận.

## 12. Ma trận quyền quyết định và chấp thuận

| Quyết định | Người đề xuất | Người review | Người phê duyệt cuối |
|---|---|---|---|
| Mục tiêu và scope tư vấn | Sponsor/PM | Process owner, PMO | Sponsor/Steering theo thẩm quyền |
| Requirement nghiệp vụ | Key user/process analyst | Functional lead, control owner | Process owner |
| Fit-gap kỹ thuật | Functional/solution team | Architect, vendor, IT | Design authority theo governance |
| Thay đổi quy trình | Process analyst/process owner | Finance, Control, impacted teams | Process owner/authority được ủy quyền |
| Data rule/mapping | Data steward/MDM | Data owner, IT | Data owner |
| Security/SoD | IAM/Security | Process owner, Internal Control | Security/control authority |
| Option selection | Solution team/PM | Process, IT, Finance, Procurement | Sponsor/Steering hoặc delegated board |
| Loại bỏ requirement | Business owner | Legal/Compliance/Control khi liên quan | Người có thẩm quyền sở hữu yêu cầu |
| Scope/cost/schedule change | PM/vendor | PMO, Procurement, Finance | Change authority theo hợp đồng |

RACI hoặc decision matrix phải được điều chỉnh theo delegation of authority và hợp đồng. Người tư vấn có thể khuyến nghị, nhưng không được tự chấp nhận rủi ro nghiệp vụ thay khách hàng.

## 13. Bằng chứng chấp thuận cần có

### 13.1. Các loại bằng chứng

- Biên bản workshop có attendee, vai trò, nội dung và action.
- Requirement register có owner và approval status.
- Process map/to-be được process owner xác nhận.
- Prototype/demo record gắn với scenario và version.
- Configuration/architecture decision record.
- Fit-gap register và option assessment.
- Security/SoD review.
- Data mapping/reconciliation sample.
- Test case, test result và defect disposition.
- Email/workflow approval hoặc chữ ký điện tử theo chính sách.
- Change order/SOW amendment nếu thay đổi phạm vi thương mại.

### 13.2. Bằng chứng phải chứng minh điều gì?

| Nội dung cần chấp thuận | Bằng chứng phù hợp |
|---|---|
| Nhu cầu nghiệp vụ | Requirement ID, rationale và process owner approval |
| Quy trình tương lai | To-be process map, policy/control review |
| Năng lực giải pháp | Demo/prototype theo scenario, product/version/license evidence |
| Phương án fit-gap | Fit-gap record, option assessment và decision log |
| Quyền và kiểm soát | Role matrix, SoD analysis, Security/Control sign-off |
| Dữ liệu | Data mapping, sample validation, reconciliation và Data Owner approval |
| Phạm vi/chi phí | Estimate, SOW, change order và commercial approval |
| Khả năng nghiệm thu | Acceptance criteria, test evidence và authorized sign-off |

### 13.3. Bằng chứng không đủ

- Một slide demo không gắn với scenario hoặc version.
- Biên bản họp chỉ ghi “mọi người thống nhất” nhưng không nêu người có thẩm quyền.
- Email “OK” không xác định nội dung/phiên bản được duyệt.
- Điểm số option không có tiêu chí, trọng số hoặc người chấm.
- Cấu hình đã chạy trên sandbox nhưng không có expected result hoặc test evidence.
- Vendor nói “standard feature” nhưng không xác nhận license, giới hạn và phiên bản.

## 14. Luồng lập và phê duyệt hồ sơ

1. **Initiate:** chốt mục tiêu, phạm vi, sponsor và stakeholder.
2. **Discover:** thu thập hiện trạng, quy trình, dữ liệu và vấn đề.
3. **Elicit:** phỏng vấn theo vai trò và dựng scenario.
4. **Validate:** đối chiếu bằng chứng, thống nhất requirement và acceptance criteria.
5. **Assess fit-gap:** đánh giá giải pháp theo phiên bản, cấu hình và license.
6. **Develop options:** tạo phương án, đánh giá hard gate, cost, risk và lifecycle.
7. **Recommend:** tư vấn nêu phương án đề xuất cùng phương án bị loại và lý do.
8. **Approve:** process/data/security/architecture/commercial owner chấp thuận phần thuộc thẩm quyền.
9. **Baseline:** cập nhật scope, requirement, estimate, schedule, risk và test plan.
10. **Handover:** chuyển hồ sơ đã duyệt cho design/build/test/delivery.

Không đưa một gap sang build khi chưa biết ai chấp thuận phương án và tiêu chí nghiệm thu là gì.

## 15. Liên kết fit-gap với scope, estimate và hợp đồng

Mỗi quyết định có thể làm thay đổi:

- Scope in/out và deliverable.
- Effort cấu hình, phát triển, migration và integration.
- License/subscription và phí vendor.
- Lịch, critical path và nguồn lực.
- Test coverage và môi trường.
- Training, SOP và adoption.
- Support model, monitoring và technical debt.
- Acceptance criteria và điều kiện thanh toán.

### 15.1. Không đồng nhất fit-gap với change request

Fit-gap là kết quả phân tích. Change request là cơ chế quản lý thay đổi baseline đã được phê duyệt. Một gap đã biết từ giai đoạn tư vấn có thể được đưa vào scope ban đầu; không phải mọi gap đều là change phát sinh.

Nếu sau khi baseline được duyệt, khách hàng yêu cầu xử lý khác với phương án đã chọn, cần đánh giá change theo hợp đồng và governance. Không dùng change request để thu thêm phí cho việc khắc phục thiếu sót thuộc trách nhiệm đã cam kết.

### 15.2. Phân biệt estimate và commitment

Estimate ban đầu dựa trên giả định và mức độ hiểu biết hiện tại. Cam kết thương mại cần được xác nhận trong SOW/contract/change order. Hồ sơ phải ghi confidence level, assumption, exclusion và điều kiện estimate có hiệu lực.

## 16. Quản lý assumption, dependency và risk

Với mỗi quyết định fit-gap, ghi:

- **Assumption:** điều đang tạm giả định đúng, ví dụ master data có owner và mã duy nhất.
- **Dependency:** điều kiện phụ thuộc, ví dụ hệ thống WMS cung cấp API trong thời hạn.
- **Risk:** sự kiện không chắc chắn có thể ảnh hưởng mục tiêu.
- **Constraint:** giới hạn bắt buộc, ví dụ không được thay đổi hệ thống thuế trong kỳ close.
- **Open question:** điều chưa đủ bằng chứng để kết luận.

Mỗi mục cần owner, due date, impact, mitigation và điều kiện đóng. Không biến assumption thành sự thật chỉ vì đã ghi trong slide.

## 17. Kiểm soát chất lượng hồ sơ

### 17.1. Tính đầy đủ

- Mỗi requirement có source, owner và acceptance criteria.
- Mỗi gap có classification và impact.
- Mỗi gap trọng yếu có phương án và decision status.
- Option bị loại có rationale/evidence.
- Mỗi quyết định có approver đúng thẩm quyền.
- Scope/cost/schedule impact được đánh giá.
- Open item có owner và deadline.

### 17.2. Tính nhất quán

Kiểm tra:

- Requirement ID khớp giữa register, fit-gap, design và test.
- Phương án được chọn nhất quán với scope/estimate.
- Option bị loại không xuất hiện lại trong design như thể đã được duyệt.
- Acceptance criteria có thể kiểm thử.
- Role/approval trong hồ sơ phù hợp decision matrix.
- Phiên bản tài liệu và ngày phê duyệt không mâu thuẫn.

### 17.3. Tính truy nguyên

Một người review độc lập phải có thể đi từ mục tiêu kinh doanh tới requirement, fit-gap, option, quyết định, design, test và bằng chứng chấp thuận mà không cần hỏi lại người tư vấn đã lập hồ sơ.

## 18. Tình huống minh họa: Phê duyệt PO theo pháp nhân, hạn mức và nhóm hàng

### 18.1. Bối cảnh giả định

Doanh nghiệp có nhiều pháp nhân và đơn vị mua hàng. Policy yêu cầu purchase order (PO) được phê duyệt theo legal entity, cost center, hạn mức giá trị và nhóm hàng. Một số nhóm hàng có rủi ro cao cần approver chuyên môn. Người phê duyệt phải được xác định theo delegated authority còn hiệu lực; lịch sử phê duyệt phải truy nguyên được.

Trong workshop:

- Process owner muốn giảm chuyển hồ sơ thủ công.
- Buyer cần biết approver trước khi submit.
- Finance muốn kiểm soát hạn mức và cost center.
- Control owner yêu cầu không có self-approval và lưu audit trail.
- IT xác nhận ERP có workflow chuẩn hỗ trợ amount, legal entity và một số rule cấu hình; việc định tuyến riêng theo mọi nhóm hàng có thể cần đánh giá thêm.
- Vendor chưa chứng minh đầy đủ hành vi trong demo; cần prototype theo các scenario cụ thể.

Đây là dữ liệu giả định để minh họa cách lập hồ sơ, không phải kết luận về một sản phẩm ERP cụ thể.

### 18.2. Requirement register

| ID | Yêu cầu | Owner | Acceptance criteria |
|---|---|---|---|
| PR-001 | PO phải được định tuyến theo legal entity và delegated authority | Procurement Process Owner | Test đúng approver theo entity và hạn mức |
| PR-002 | PO phải kiểm tra cost center hợp lệ | Finance Owner | Cost center invalid bị từ chối hoặc chuyển xử lý theo policy |
| PR-003 | Nhóm hàng rủi ro cao cần approver chuyên môn | Procurement/Control Owner | Scenario nhóm hàng rủi ro cao có đúng approver |
| PR-004 | Không cho requester tự duyệt PO của mình | Control Owner | Self-approval bị chặn và có audit evidence |
| PR-005 | Lưu lịch sử approver, delegation và thời điểm quyết định | Audit/Process Owner | Truy xuất được history theo PO ID |

### 18.3. Fit-gap register

| Requirement | Kết quả đánh giá | Gap | Mức ảnh hưởng |
|---|---|---|---|
| PR-001 | Partial fit | Cần xác minh rule delegation và entity trong prototype | High |
| PR-002 | Fit via configuration | Cần cấu hình validation và kiểm thử | High |
| PR-003 | Gap/Not yet proven | Chưa chứng minh được định tuyến theo toàn bộ nhóm hàng | High |
| PR-004 | Fit subject to role design | Cần SoD rule và negative test | Critical control |
| PR-005 | Partial fit | Cần xác nhận retention và khả năng truy xuất audit | High |

Không đánh dấu PR-003 là “No fit” chỉ vì demo chưa chứng minh được. Trạng thái đúng lúc này là chưa đủ bằng chứng; cần prototype hoặc xác nhận kỹ thuật có thẩm quyền.

### 18.4. Các phương án được xem xét

| Option | Mô tả | Lợi ích | Rủi ro/điểm yếu |
|---|---|---|---|
| A | Dùng workflow chuẩn và chuẩn hóa nhóm hàng thành các risk class có rule cấu hình | Ít custom, dễ nâng cấp, có thể giữ control nếu owner chấp thuận | Cần process owner chấp nhận phân nhóm và kiểm chứng rule |
| B | Phát triển extension riêng cho mọi tổ hợp nhóm hàng/đơn vị | Linh hoạt theo yêu cầu chi tiết | Tăng custom, test, maintenance và upgrade risk |
| C | Dùng workflow bên ngoài ERP rồi đồng bộ kết quả | Có thể tận dụng nền tảng workflow chuyên biệt | Tăng interface, identity, audit và dependency |
| D | Duyệt qua email/spreadsheet ngoài ERP | Triển khai nhanh trước mắt | Khó kiểm soát version, delegation, SoD và audit trail |

### 18.5. Hard gate và loại phương án

- Option D bị loại vì không chứng minh được audit trail, kiểm soát self-approval và tính toàn vẹn của delegation; không đáp ứng control requirement.
- Option C chưa được chọn vì chưa có evidence về identity integration, audit ownership, failure handling và đối soát trạng thái. Có thể xem xét lại nếu có business case và thiết kế kiểm soát đầy đủ.
- Option B không bị loại chỉ vì là custom, nhưng bị đánh giá thấp hơn do chi phí vòng đời, regression và upgrade impact; chỉ xem xét lại nếu Option A không đạt hard requirement.
- Option A được đưa vào prototype vì có khả năng đáp ứng mục tiêu với thay đổi quy trình và cấu hình giới hạn. Chưa được phê duyệt cuối cho đến khi các test bắt buộc đạt.

### 18.6. Quyết định đề xuất và điều kiện

Đề xuất thử Option A với các điều kiện:

1. Process owner phê duyệt cách gom nhóm hàng thành risk class.
2. Control owner xác nhận không làm giảm kiểm soát chuyên môn.
3. Finance xác nhận rule legal entity, cost center và hạn mức.
4. Security xác nhận role, delegation và SoD.
5. Architect/IT xác nhận cấu hình nằm trong phạm vi được hỗ trợ.
6. Prototype chứng minh các scenario chuẩn, ngoại lệ, delegation hết hạn và self-approval bị chặn.
7. Audit history được truy xuất theo PO ID.
8. Estimate, scope và lịch được PMO/Procurement cập nhật trước khi baseline.

### 18.7. Bằng chứng chấp thuận

| Nội dung | Người xác nhận | Bằng chứng |
|---|---|---|
| Risk class và quy trình phê duyệt | Procurement Process Owner | To-be process và decision record |
| Hạn mức/cost center | Finance Owner | Approval matrix và test result |
| Self-approval/SoD | Control/Security Owner | SoD review và negative test |
| Tính khả thi cấu hình | Solution Architect/Functional Lead | Prototype record và configuration assessment |
| Lịch sử/audit | Audit/Control Owner | Truy xuất history và retention confirmation |
| Scope/estimate | PMO/Procurement | Baseline và SOW/change record |

Chỉ sau khi các bên có thẩm quyền xác nhận, Option A mới trở thành phương án được chấp thuận. Nếu prototype thất bại ở hard gate, quay lại đánh giá Option B hoặc C; không tự bỏ PR-003 hoặc PR-004 để giữ tiến độ.

## 19. Cấu trúc hồ sơ tư vấn cuối cùng

Một bộ hồ sơ có thể tổ chức theo thứ tự:

1. Executive summary và decision required.
2. Engagement charter, scope và assumption.
3. Stakeholder/role register và decision rights.
4. Current-state process và evidence.
5. Business objectives và requirement register.
6. Fit-gap register theo process/module.
7. Option assessment và elimination register.
8. Recommended solution và architecture impact.
9. Data, integration, security và control assessment.
10. Scope, estimate, schedule, dependency và risk.
11. Acceptance criteria và test implications.
12. Decision log và approval evidence.
13. Open items, owner và next steps.
14. Appendix: workshop notes, prototype, demo record và source references.

Executive summary cần nêu các quyết định cần đưa ra, tác động và điều kiện; không chỉ tóm tắt số lượng gap.

## 20. Mẫu biểu sử dụng

### 20.1. Mẫu role consultation record

~~~text
CONSULTATION ID:
DATE / VERSION:
PROCESS / MODULE / LEGAL ENTITY:
PARTICIPANT / ROLE / AUTHORITY:
BUSINESS OBJECTIVE:
CURRENT PROCESS / EVIDENCE:
PAIN POINT / IMPACT:
REQUIREMENT IDS:
CONSTRAINT / CONTROL:
ASSUMPTION / OPEN QUESTION:
DECISION REQUESTED:
REVIEWER / APPROVER:
APPROVAL EVIDENCE:
~~~

### 20.2. Mẫu fit-gap record

~~~text
GAP ID:
REQUIREMENT ID:
PROCESS / MODULE:
STANDARD CAPABILITY / VERSION / LICENSE:
FIT STATUS: FIT / PARTIAL / GAP / NOT ASSESSED / OUT OF SCOPE
EVIDENCE:
BUSINESS IMPACT:
CONTROL / REGULATORY IMPACT:
SEVERITY / PRIORITY:
OPTIONS:
RECOMMENDED OPTION:
OWNER / REVIEWER / APPROVER:
DECISION / DATE:
RELATED DESIGN / TEST / CHANGE:
~~~

### 20.3. Mẫu option elimination record

~~~text
OPTION ID:
RELATED REQUIREMENT / GAP:
OPTION DESCRIPTION:
HARD GATE RESULT:
ASSESSMENT CRITERIA / SCORES:
BENEFITS:
RISKS / LIMITATIONS:
EVIDENCE:
ELIMINATION REASON:
DECISION OWNER:
REVIEWER / APPROVAL:
RECONSIDERATION TRIGGER:
~~~

### 20.4. Mẫu decision and acceptance record

~~~text
DECISION ID:
DECISION SCOPE / VERSION:
OPTIONS CONSIDERED:
SELECTED OPTION:
REJECTED OPTIONS / REASONS:
REQUIREMENTS SATISFIED:
OPEN CONDITIONS / RISKS:
BUSINESS APPROVER:
DATA / SECURITY / ARCHITECTURE APPROVAL:
COMMERCIAL / SCOPE APPROVAL:
EVIDENCE LINKS:
DECISION DATE:
REVIEW / EXPIRY CONDITION:
~~~

## 21. Checklist kiểm tra hồ sơ

- [ ] Mục tiêu tư vấn, phạm vi và sponsor rõ ràng.
- [ ] Stakeholder được ghi theo vai trò và quyền quyết định.
- [ ] Hiện trạng có nguồn, ngày và người xác nhận.
- [ ] Requirement có ID, rationale, owner và acceptance criteria.
- [ ] Fit-gap dựa trên phiên bản, cấu hình và license đã xác minh.
- [ ] Gap có impact, severity và priority.
- [ ] Đã xem xét các phương án phù hợp, không mặc định custom.
- [ ] Hard gate pháp lý, kiểm soát, dữ liệu và bảo mật được kiểm tra.
- [ ] Phương án bị loại có lý do và bằng chứng cụ thể.
- [ ] Việc rút yêu cầu khỏi scope có phê duyệt đúng thẩm quyền.
- [ ] Người đề xuất, reviewer và approver được phân biệt.
- [ ] Quyết định có version, ngày và decision log.
- [ ] Scope, estimate, schedule, risk và hợp đồng được cập nhật.
- [ ] Acceptance criteria có thể kiểm thử.
- [ ] Test/design/change có thể truy nguyên về requirement.
- [ ] Open item có owner, due date và điều kiện đóng.
- [ ] Hồ sơ được bàn giao cho design/build/test/delivery.

## 22. Những lỗi tư vấn thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Chỉ phỏng vấn lãnh đạo | Bỏ sót công việc và ngoại lệ thực tế | Kết hợp sponsor, process owner, key user và control owner |
| Ghi yêu cầu theo giải pháp sẵn có | Khóa thiết kế quá sớm | Ghi outcome và acceptance criteria trước |
| Tin demo không kiểm chứng | Hiểu sai capability/license/version | Dùng scenario, prototype và evidence |
| Gọi mọi khác biệt là gap | Tạo customization không cần thiết | Phân biệt policy, process, data, configuration và product gap |
| Chỉ ghi phương án được chọn | Không truy nguyên lý do loại | Duy trì option elimination register |
| Loại requirement để giảm effort | Có thể vi phạm luật/control hoặc business objective | Chỉ business owner/authority được phép quyết định rút |
| Không ghi người phê duyệt | Tranh chấp khi triển khai/nghiệm thu | Decision rights và approval evidence |
| Không cập nhật scope/estimate | Phát sinh tranh chấp chi phí/lịch | Liên kết fit-gap với baseline và change control |
| Không đặt acceptance criteria | Không biết khi nào deliverable đạt | Viết tiêu chí đo/kiểm thử được |
| Không quản lý assumption | Estimate và thiết kế dựa trên giả định sai | Assumption/dependency register có owner và hạn |

## 23. Bài tập vận dụng

### 23.1. Bối cảnh

Một doanh nghiệp phân phối muốn tư vấn ERP cho quy trình Order-to-Cash. Trong workshop:

- Sales muốn cho phép sửa địa chỉ giao hàng sau khi đơn đã được duyệt.
- Warehouse yêu cầu không pick hàng nếu credit hold còn hiệu lực.
- Finance yêu cầu mọi thay đổi giá sau approval phải có audit trail và tái phê duyệt khi vượt ngưỡng.
- IT cho biết hệ thống CRM là nơi tạo customer và địa chỉ giao hàng.
- Data Owner xác nhận CRM chưa có quy tắc kiểm tra địa chỉ theo vùng giao hàng.
- Vendor demo được sửa địa chỉ trước khi delivery được tạo, nhưng chưa chứng minh luồng sau approval.
- Sponsor yêu cầu giữ ngày go-live dự kiến và hạn chế custom.

### 23.2. Yêu cầu

1. Xác định vai trò nào cần tham gia xác nhận từng yêu cầu.
2. Viết requirement ID và acceptance criteria cho ba yêu cầu nghiệp vụ.
3. Phân loại fit-gap cho luồng sửa địa chỉ sau approval.
4. Đề xuất ít nhất ba phương án và một phương án bị loại.
5. Xác định hard gate và bằng chứng cần thu.
6. Chỉ ra quyết định nào cần process owner, data owner, security/IT hoặc sponsor chấp thuận.
7. Nêu tác động nếu phương án được chọn làm thay đổi scope, estimate hoặc ngày go-live.

### 23.3. Gợi ý tự đối chiếu

- Sales Process Owner chịu trách nhiệm policy sửa địa chỉ; Warehouse xác nhận điểm chặn pick; Finance/Control xác nhận audit và tái phê duyệt giá; Data Owner xác nhận source of truth và validation; IT/Architect đánh giá CRM-ERP integration; sponsor quyết định trade-off scope/chi phí/lịch trong thẩm quyền.
- Yêu cầu phải phân biệt sửa địa chỉ trước và sau khi delivery được tạo; thay đổi giá sau approval là một control flow riêng.
- Demo hiện tại chỉ chứng minh trường hợp trước delivery; trạng thái sau approval vẫn là Not Assessed/Partial Fit cho đến khi có prototype.
- Các phương án có thể gồm chuẩn hóa thời điểm được phép sửa; cấu hình workflow reapproval; đồng bộ thay đổi từ CRM qua integration có version/audit; extension nếu standard không đủ.
- Có thể loại phương án sửa trực tiếp dữ liệu ERP không qua workflow vì thiếu audit trail và source ownership. Không được loại bỏ kiểm soát credit hold hoặc reapproval chỉ để giữ ngày go-live.
- Nếu phương án cần interface hoặc extension mới, cập nhật scope, estimate, test, training, cutover risk và SOW/change control trước khi baseline.

## 24. Ghi nhớ

Hồ sơ tư vấn ERP theo vai trò phải liên kết mục tiêu kinh doanh, hiện trạng, yêu cầu, fit-gap, phương án, quyết định và bằng chứng chấp thuận. Mỗi stakeholder cung cấp góc nhìn trong phạm vi trách nhiệm; người tư vấn tổng hợp và khuyến nghị nhưng không thay thế quyền quyết định của process owner, data owner, security, sponsor hoặc đại diện hợp đồng.

Fit-gap cần dựa trên năng lực đã xác minh theo phiên bản, cấu hình và license. Mỗi gap phải có phương án xử lý; mỗi phương án bị loại phải có lý do và bằng chứng. Việc loại một phương án triển khai khác với việc rút một yêu cầu khỏi scope; yêu cầu pháp lý, kiểm soát và bảo mật không thể bị bỏ chỉ để giảm effort. Quyết định được chấp thuận phải cập nhật scope, estimate, schedule, design và test baseline, đồng thời lưu bằng chứng có phiên bản và người phê duyệt. Một hồ sơ tốt giúp đội triển khai biết phải làm gì, người dùng biết điều gì đã được cam kết và tổ chức có thể giải thích vì sao phương án được chọn.
