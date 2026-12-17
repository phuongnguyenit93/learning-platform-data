# Xây dựng portfolio ERP từ sơ đồ quy trình, quyết định fit-gap, bằng chứng UAT và dữ liệu đã ẩn danh

## 1. Mục tiêu và ý nghĩa của portfolio case study ERP

Trong dự án ERP_IMPLEMENTATION, doanh nghiệp tạo ra nhiều loại tài liệu: sơ đồ quy trình, danh sách yêu cầu, fit-gap assessment, quyết định thiết kế, kịch bản UAT, kết quả kiểm thử, biên bản nghiệm thu và dữ liệu giao dịch. Nếu các tài liệu này nằm rời rạc, nhóm dự án khó chứng minh vì sao giải pháp được chọn, quy trình đã được kiểm chứng ra sao và kết quả triển khai tạo ra giá trị gì.

Portfolio ERP trong bài học này là một tập hợp có cấu trúc các case study triển khai ERP. Mỗi case mô tả một vấn đề hoặc năng lực nghiệp vụ, quy trình liên quan, lựa chọn fit-gap, bằng chứng UAT và kết quả sau triển khai. Portfolio giúp ban lãnh đạo, process owner, kiến trúc sư, nhóm dự án và đội hỗ trợ hiểu được các quyết định đã đưa ra, cách kiểm chứng chúng và những bài học có thể tái sử dụng.

Một case study tốt không chỉ kể rằng dự án đã triển khai thành công. Nó phải trả lời được:

1. Vấn đề nghiệp vụ ban đầu là gì và ảnh hưởng tới ai?
2. Quy trình hiện tại và quy trình mục tiêu khác nhau ở đâu?
3. Yêu cầu nào được đáp ứng bằng chức năng chuẩn, cấu hình, extension, tích hợp hoặc thay đổi quy trình?
4. Ai đã phê duyệt quyết định fit-gap và vì sao?
5. UAT đã kiểm chứng những kịch bản nào, kết quả ra sao?
6. Bằng chứng nào hỗ trợ kết luận và có thể truy vết tới giao dịch/test run nào?
7. Dữ liệu minh họa đã được ẩn danh hoặc tổng hợp an toàn như thế nào?
8. Kết quả nghiệp vụ được đo bằng chỉ số nào và còn giới hạn gì?

Portfolio có thể được dùng để tổng hợp kinh nghiệm triển khai, đào tạo đội dự án mới, đánh giá giải pháp, hỗ trợ kiểm toán, chuẩn bị nâng cấp và cải thiện cách quản trị yêu cầu. Giá trị của portfolio phụ thuộc vào tính nhất quán, khả năng truy vết, độ tin cậy của bằng chứng và việc bảo vệ dữ liệu.

## 2. Phạm vi và nguyên tắc xây dựng

### 2.1. Đơn vị cấu thành portfolio

Một portfolio có thể gồm nhiều case theo quy trình, ngành, pháp nhân, module, năng lực hoặc chủ đề chuyển đổi. Mỗi case nên có tối thiểu:

- Bối cảnh và vấn đề nghiệp vụ.
- Phạm vi tổ chức, vai trò và hệ thống liên quan.
- Process map hiện trạng (as-is) và/hoặc mục tiêu (to-be).
- Danh sách yêu cầu và tiêu chí chấp nhận.
- Fit-gap assessment và decision record.
- Kịch bản UAT, kết quả, defect và sign-off.
- Bằng chứng đã được ẩn danh hoặc tổng hợp.
- Kết quả nghiệp vụ, KPI và giới hạn đo lường.
- Bài học, rủi ro còn lại và khuyến nghị.

Không phải case nào cũng cần công bố toàn bộ tài liệu kỹ thuật. Portfolio nên giữ liên kết tới kho bằng chứng có kiểm soát, trong khi bản trình bày chỉ chứa nội dung cần thiết cho đối tượng đọc.

### 2.2. Nguyên tắc

1. Evidence first: mọi kết luận quan trọng phải có bằng chứng hoặc được ghi rõ là giả thuyết.
2. Traceability: nối được process step, requirement, fit-gap decision, test case, defect và evidence.
3. Business context: trình bày vấn đề và kết quả theo ngôn ngữ nghiệp vụ.
4. Consistent structure: các case dùng chung metadata, cách phân loại và mẫu trình bày.
5. Data minimization: chỉ đưa dữ liệu thật vào hồ sơ khi thực sự cần và được phép.
6. Privacy by design: ẩn danh hoặc tạo dữ liệu tổng hợp trước khi chia sẻ ra ngoài phạm vi được cấp quyền.
7. Decision transparency: ghi lựa chọn, phương án đã cân nhắc, owner, ngày và lý do.
8. No success inflation: không phóng đại lợi ích, độ phủ UAT hoặc mức độ ổn định.
9. Lifecycle ownership: có owner cập nhật khi quy trình, release hoặc chính sách thay đổi.
10. Audience fit: độ sâu và mức dữ liệu hiển thị phù hợp với người đọc.

### 2.3. Phân biệt portfolio, project repository và case study

| Thành phần | Mục đích | Nội dung điển hình |
|---|---|---|
| Project repository | Lưu hồ sơ làm việc chi tiết của dự án. | Requirement, config, test evidence, log, quyết định và tài liệu nội bộ. |
| Case study | Giải thích một tình huống triển khai cụ thể. | Bối cảnh, vấn đề, cách tiếp cận, quyết định, kết quả và bài học. |
| Portfolio | Tổ chức nhiều case thành một góc nhìn tổng thể. | Danh mục case, taxonomy, mức độ bao phủ, liên kết và chỉ số. |

Portfolio không thay thế repository. Repository có thể chứa dữ liệu nhạy cảm và hồ sơ chi tiết; portfolio dùng metadata và bản case đã được duyệt để chia sẻ theo mục đích.

## 3. Xác định mục đích và đối tượng sử dụng

### 3.1. Mục đích thường gặp

- Quản trị chương trình: chứng minh phạm vi, quyết định và trạng thái kiểm chứng.
- Đánh giá giải pháp: so sánh khả năng đáp ứng quy trình và mức độ fit-to-standard.
- Đào tạo: giúp key user và đội dự án hiểu các tình huống triển khai thực tế.
- Bàn giao vận hành: cung cấp bối cảnh, quyết định và kiểm soát sau go-live.
- Nâng cấp ERP: xác định thành phần tùy chỉnh, dependency và test cần lặp lại.
- Kiểm toán/kiểm soát: truy vết yêu cầu, phê duyệt và bằng chứng.
- Chia sẻ kinh nghiệm: truyền đạt bài học đã ẩn danh cho nhóm hoặc đối tác được phép.

### 3.2. Đối tượng và mức chi tiết

| Đối tượng | Cần thấy | Thường không cần thấy |
|---|---|---|
| Sponsor/Steering Committee | Vấn đề, quyết định, rủi ro, KPI, trạng thái. | Payload, log kỹ thuật chi tiết. |
| Process owner | Process map, control point, fit-gap, UAT và kết quả. | Secret, credential, dữ liệu cá nhân không liên quan. |
| Solution architect | Dependency, capability, integration, extension và trade-off. | Danh tính cá nhân trong chứng từ. |
| Test lead/QA | Traceability, test scope, kết quả, defect và evidence reference. | Dữ liệu thật không cần thiết để hiểu test. |
| Support/service desk | Known issue, hướng xử lý, owner và escalation. | Chi tiết thiết kế không liên quan nhiệm vụ. |
| Auditor/control owner | Approval trail, test evidence, control outcome và retention. | Dữ liệu ngoài phạm vi kiểm toán. |
| Đối tác/khách hàng bên ngoài | Case đã được duyệt công bố và số liệu tổng hợp. | Tên khách hàng, giá, hợp đồng, dữ liệu vận hành nhận diện được. |

### 3.3. Xác định mức chia sẻ

Gắn nhãn cho từng case hoặc từng thành phần:

- Internal restricted: chỉ nhóm dự án hoặc vai trò được cấp quyền.
- Internal: dùng trong tổ chức theo chính sách.
- Partner-approved: được phép chia sẻ với đối tác xác định.
- Public-approved: đã qua phê duyệt công bố.

Mức chia sẻ phải được xác nhận bởi owner dữ liệu và người có thẩm quyền. Không suy ra quyền công bố chỉ vì case đã được ẩn tên trong một slide.

## 4. Chọn case và thiết kế portfolio

### 4.1. Tiêu chí chọn case

Ưu tiên case có:

- Vấn đề nghiệp vụ rõ và có ý nghĩa.
- Quy trình hoặc quyết định có thể giải thích được.
- Bằng chứng UAT đủ để kiểm chứng kết quả.
- Owner có thể xác nhận nội dung.
- Bài học có khả năng tái sử dụng.
- Dữ liệu có thể ẩn danh an toàn.
- Độ đa dạng về module, quy mô, loại tích hợp hoặc mức phức tạp.

Không chỉ chọn các case thành công. Một portfolio hữu ích cần có case cho thấy trade-off, quyết định không triển khai, lỗi được phát hiện trong UAT, thay đổi phạm vi và bài học từ một lần thử chưa đạt.

### 4.2. Tránh thiên lệch chọn mẫu

- Không chọn chỉ các case có KPI đẹp.
- Không bỏ qua case có kết quả trung bình hoặc chưa đủ dữ liệu.
- Không coi một case đơn lẻ là bằng chứng cho toàn bộ module.
- Không so sánh trực tiếp hai dự án có quy mô, thời kỳ hoặc baseline khác nhau mà không giải thích.
- Ghi rõ case nào là pilot, rollout, migration, upgrade hay remediation.

### 4.3. Taxonomy portfolio

Có thể phân loại theo nhiều chiều:

| Chiều | Giá trị phân loại ví dụ |
|---|---|
| Business process | P2P, O2C, R2R, Inventory, Plan-to-Produce, Asset, HR. |
| ERP capability | Finance, Procurement, Sales, Supply Chain, Manufacturing, Analytics. |
| Implementation type | Greenfield, brownfield, rollout, upgrade, carve-out, consolidation. |
| Delivery scope | Single entity, multi-entity, multi-site, cross-border. |
| Solution pattern | Standard, configuration, extension, integration, process redesign. |
| Data scope | Master data, open items, balances, transaction history, reference data. |
| Test focus | Functional, integration, UAT, security, performance, reconciliation. |
| Complexity | Low, medium, high theo tiêu chí được định nghĩa. |
| Outcome | Achieved, partially achieved, deferred, stopped, under observation. |

Taxonomy cần đủ ổn định để so sánh qua thời gian, nhưng không quá phức tạp khiến người viết phải điền nhiều trường không có giá trị.

### 4.4. Ma trận độ bao phủ

Một portfolio có thể dùng ma trận process × evidence:

| Quy trình | Process map | Fit-gap decision | UAT evidence | Benefit measure |
|---|---|---|---|---|
| P2P | Có/Thiếu | Có/Thiếu | Có/Thiếu | Có/Thiếu |
| O2C | Có/Thiếu | Có/Thiếu | Có/Thiếu | Có/Thiếu |
| R2R | Có/Thiếu | Có/Thiếu | Có/Thiếu | Có/Thiếu |
| Inventory | Có/Thiếu | Có/Thiếu | Có/Thiếu | Có/Thiếu |
| Production | Có/Thiếu | Có/Thiếu | Có/Thiếu | Có/Thiếu |

Ô thiếu không nhất thiết là lỗi; có thể quy trình chưa thuộc phạm vi hoặc case chưa đủ bằng chứng. Cần ghi trạng thái và lý do thay vì để trống không giải thích.

## 5. Mã định danh và cấu trúc traceability

### 5.1. ID chuẩn

Mỗi đối tượng cần một mã ổn định:

- CASE-ID: mã case study.
- PROC-ID: mã quy trình/process map.
- REQ-ID: mã yêu cầu.
- FIT-ID: mã quyết định fit-gap.
- UAT-ID: mã kịch bản hoặc test case.
- RUN-ID: mã lần chạy test.
- DEF-ID: mã defect.
- EVD-ID: mã evidence.
- CHG-ID: mã change request.
- BEN-ID: mã lợi ích/KPI.

Ví dụ mã CASE-P2P-01 hoặc UAT-P2P-014 chỉ là quy ước minh họa. Dự án cần dùng ID thực tế và không tái sử dụng ID đã đóng.

### 5.2. Quan hệ traceability

~~~text
CASE-ID
  |
  +--> PROC-ID / Process map
  |       |
  |       +--> Process step / Control point
  |
  +--> REQ-ID / Acceptance criteria
  |       |
  |       +--> FIT-ID / Fit-gap decision
  |                 |
  |                 +--> Design/config/change reference
  |
  +--> UAT-ID / Test scenario
  |       |
  |       +--> RUN-ID / Test execution
  |                 |
  |                 +--> DEF-ID / Defect (if any)
  |                 +--> EVD-ID / Evidence
  |
  +--> BEN-ID / Benefit and outcome
~~~

Một yêu cầu có thể liên quan nhiều bước quy trình và nhiều test case. Một evidence có thể hỗ trợ nhiều kết luận, nhưng phải ghi rõ phạm vi chứng minh và không dùng một ảnh chụp duy nhất để đại diện cho nhiều kết quả không liên quan.

### 5.3. Traceability matrix

| Case | Process step | Requirement | Fit-gap decision | UAT case/run | Evidence | Outcome |
|---|---|---|---|---|---|---|
| CASE-01 | P2P-04 | REQ-012 | FIT-006 | UAT-021/RUN-03 | EVD-018 | Pass |
| CASE-01 | P2P-07 | REQ-019 | GAP-004 | UAT-027/RUN-02 | EVD-024 | Defect open |

Các mã chỉ minh họa. Trong dự án thực tế, matrix phải dùng ID từ công cụ quản lý yêu cầu/test/change và đường dẫn evidence được phân quyền.

## 6. Xây dựng sơ đồ quy trình cho case study

### 6.1. Chọn mức độ chi tiết

Process map phải đủ chi tiết để hiểu:

- Điểm bắt đầu và kết thúc.
- Vai trò và đơn vị thực hiện.
- Input, output và dữ liệu tham chiếu.
- Hệ thống hoặc module tham gia.
- Bước quyết định và điều kiện rẽ nhánh.
- Kiểm soát, phê duyệt và ngoại lệ.
- Bàn giao giữa phòng ban.
- Chỉ số thời gian/chất lượng/khối lượng nếu có.

Không đưa mọi thao tác màn hình vào process map cấp cao. Chi tiết field và click path thuộc work instruction hoặc test script.

### 6.2. As-is và to-be

As-is mô tả cách công việc thực sự diễn ra trước triển khai, kể cả spreadsheet, email, phê duyệt ngoài hệ thống và workaround. Không mô tả quy trình mong muốn như thể đó là hiện trạng.

To-be mô tả cách công việc sẽ vận hành sau khi ERP được triển khai, gồm hệ thống, vai trò, kiểm soát, dữ liệu và điểm tích hợp. To-be phải thống nhất với requirement, fit-gap decision và solution design.

### 6.3. Ký hiệu sơ đồ

Có thể dùng:

- Start/end: điểm bắt đầu/kết thúc.
- Activity: công việc.
- Gateway: quyết định/rẽ nhánh.
- Document/data: chứng từ hoặc dữ liệu.
- Message/interface: trao đổi giữa hệ thống.
- Timer/event: thời hạn hoặc sự kiện.
- Lane/pool: vai trò, phòng ban hoặc hệ thống.

Quy ước ký hiệu phải nhất quán trong portfolio. Nếu dùng BPMN, cần giữ đúng ý nghĩa event, task, gateway, sequence flow và message flow; không dùng hình thoi chỉ để trang trí.

### 6.4. Ví dụ process map P2P

~~~text
Requester        Procurement        Supplier        Warehouse        AP/Finance
    |                 |                 |                |                |
    v                 |                 |                |                |
Create PR             |                 |                |                |
    |                 v                 |                |                |
    +------------> Review / approve     |                |                |
                      |                 |                |                |
                      v                 v                |                |
                   Create PO --------> Confirm order      |                |
                      |                                  |                |
                      +---------------------------------> Receive goods   |
                                                         |                |
                                                         v                |
                                                   Record GR ------------>|
                                                                          v
                                                               Match invoice PO/GR
                                                                          |
                                                                          v
                                                               Post / block / resolve
                                                                          |
                                                                          v
                                                               Payment proposal
~~~

Sơ đồ trên chỉ thể hiện luồng khái quát. Case cụ thể phải bổ sung nhánh từ chối PR, thay đổi PO, giao hàng thiếu, quality inspection, invoice mismatch, payment block và các điểm kiểm soát liên quan.

### 6.5. Gắn yêu cầu và bằng chứng vào process step

Mỗi bước quan trọng nên có:

- Process step ID.
- Actor/role.
- Trigger và precondition.
- Input/output.
- System/module.
- Control point.
- Requirement liên quan.
- UAT scenario xác minh.
- Evidence reference.

Nhờ vậy, người đọc có thể đi từ sơ đồ quy trình tới bằng chứng test mà không phải tìm kiếm thủ công trong nhiều thư mục.

## 7. Ghi nhận yêu cầu và quyết định Fit-Gap

### 7.1. Xác định yêu cầu

Yêu cầu cần mô tả kết quả nghiệp vụ, không chỉ yêu cầu một nút hoặc màn hình. Mỗi requirement nên có:

- ID và tên.
- Mục tiêu nghiệp vụ.
- Quy trình/step liên quan.
- Actor và phạm vi tổ chức.
- Trigger, input và output.
- Business rule và control.
- Acceptance criteria đo được.
- Priority và lý do.
- Owner và approver.

### 7.2. Phân loại fit-gap

| Phân loại | Ý nghĩa | Cách xử lý |
|---|---|---|
| Fit – Standard | Chức năng chuẩn đáp ứng yêu cầu. | Dùng standard, cấu hình tối thiểu nếu cần. |
| Fit – Configuration | Đáp ứng bằng cấu hình được hỗ trợ. | Thiết lập, ghi baseline và test. |
| Gap – Process change | Có thể đáp ứng nếu thay đổi cách làm nghiệp vụ. | Đánh giá tác động, đào tạo và phê duyệt. |
| Gap – Extension | Cần mở rộng có kiểm soát. | Đánh giá kiến trúc, chi phí và lifecycle. |
| Gap – Integration | Cần kết nối hoặc chuyển đổi dữ liệu. | Thiết kế interface/API và kiểm thử end-to-end. |
| Gap – Reporting | Cần báo cáo/analytics bổ sung. | Xác định logic, data source và control. |
| Deferred | Chưa triển khai trong phạm vi hiện tại. | Ghi lý do, owner, rủi ro và kế hoạch. |
| Rejected | Không triển khai vì không có giá trị hoặc không phù hợp. | Ghi quyết định và thông báo stakeholder. |
| Clarification required | Yêu cầu chưa đủ rõ để quyết định. | Thu thập thông tin và giữ trạng thái mở. |

Tên nhóm có thể được điều chỉnh theo governance dự án. Điều quan trọng là phân biệt fit với cách thực hiện và gap với quyết định xử lý gap.

### 7.3. Tiêu chí đánh giá gap

- Giá trị và tính bắt buộc của yêu cầu.
- Pháp lý, kiểm soát và audit.
- Mức độ khác biệt với standard.
- Tác động tới quy trình và người dùng.
- Số hệ thống và dependency.
- Chi phí phát triển, kiểm thử và bảo trì.
- Rủi ro nâng cấp và khả năng hỗ trợ vendor.
- Workaround và chi phí vận hành nếu chưa giải quyết.
- Khả năng đáp ứng bằng thay đổi quy trình.

### 7.4. Decision record

Mỗi quyết định fit-gap cần ghi:

| Trường | Nội dung |
|---|---|
| FIT-ID | Mã quyết định |
| REQ-ID | Yêu cầu liên quan |
| Process step | Bước quy trình |
| Standard capability | Khả năng chuẩn đã đánh giá |
| Gap description | Khoảng thiếu và bằng chứng |
| Options considered | Các phương án đã xem xét |
| Selected option | Lựa chọn |
| Rationale | Lý do nghiệp vụ/kỹ thuật/kiểm soát |
| Impact | Phạm vi, dữ liệu, role, tích hợp |
| Cost/risk | Chi phí và rủi ro |
| Owner/approver | Người đề xuất và phê duyệt |
| Date/version | Ngày và baseline |
| Test reference | UAT/test case liên quan |

### 7.5. Không biến preference thành requirement

“Người dùng muốn giống hệ thống cũ” chưa đủ để tạo gap. Cần hỏi nhu cầu nào được hệ thống cũ đáp ứng, kiểm soát nào cần giữ và kết quả nào thực sự quan trọng. Có thể chức năng chuẩn mới thực hiện cùng kết quả theo cách khác.

## 8. Bằng chứng UAT trong portfolio

### 8.1. UAT xác nhận điều gì?

User Acceptance Testing xác nhận giải pháp đáp ứng yêu cầu nghiệp vụ và người dùng có thể hoàn thành nhiệm vụ trong điều kiện dự kiến. UAT không chỉ là việc mở màn hình và chụp ảnh. Nó phải kiểm tra:

- Luồng nghiệp vụ end-to-end.
- Quy tắc và ngoại lệ.
- Vai trò, quyền và phê duyệt.
- Dữ liệu và kết quả chứng từ.
- Tích hợp và trạng thái downstream.
- Báo cáo và đối soát.
- Khả năng phục hồi khi lỗi.

### 8.2. Phân biệt test plan, test case, test run và evidence

| Artifact | Câu hỏi được trả lời |
|---|---|
| UAT plan | Phạm vi, vai trò, thời gian và tiêu chí nghiệm thu là gì? |
| Test scenario | Quy trình nghiệp vụ nào cần xác minh? |
| Test case | Điều kiện, dữ liệu, bước và expected result cụ thể là gì? |
| Test run | Ai đã chạy, khi nào, trên môi trường/release nào? |
| Test result | Pass, fail, blocked hay inconclusive? |
| Evidence | Bằng chứng nào chứng minh kết quả của lần chạy? |
| Defect | Điều gì không đạt và ai xử lý? |
| Sign-off | Ai chấp nhận kết quả và phạm vi nào? |

Một test case có thể được chạy nhiều lần. Evidence phải gắn với một test run cụ thể, không chỉ gắn với tên test case chung.

### 8.3. Thiết kế UAT scenario

Mỗi scenario nên gồm:

1. Mục tiêu nghiệp vụ.
2. Process step và requirement ID.
3. Actor/role và điều kiện tiên quyết.
4. Test data và trạng thái ban đầu.
5. Các bước thực hiện.
6. Expected result ở ERP và hệ thống liên quan.
7. Control point/approval.
8. Evidence cần lưu.
9. Tiêu chí pass/fail.

Bao phủ positive, negative, boundary, exception, authorization, integration và reconciliation theo rủi ro.

### 8.4. Kết quả UAT

| Trạng thái | Ý nghĩa |
|---|---|
| Passed | Tất cả expected result đạt. |
| Failed | Có expected result không đạt. |
| Blocked | Không thể chạy vì môi trường, dữ liệu hoặc dependency. |
| Inconclusive | Có chạy nhưng evidence chưa đủ kết luận. |
| Not run | Chưa thực hiện. |
| Waived | Được miễn theo quyết định có thẩm quyền và ghi rõ rủi ro. |

Không đổi Blocked hoặc Failed thành Passed chỉ để đạt tỷ lệ hoàn thành. Waiver phải có owner, rationale, risk acceptance và điều kiện xử lý sau đó.

### 8.5. Evidence pack

Một evidence pack có thể bao gồm:

- Test ID và run ID.
- Case/process/requirement reference.
- Environment và release.
- User role (không lưu credential).
- Timestamp và timezone.
- Input/test data identifier.
- Expected và actual result.
- Document ID, status và reference downstream.
- Screenshot đã mask, report hoặc log đã lọc.
- Tester, reviewer và kết quả.
- Defect/waiver liên quan.

Ảnh chụp màn hình chỉ là một loại bằng chứng. Với giao dịch tài chính hoặc tích hợp, cần thêm document reference, status, log và reconciliation.

### 8.6. Sign-off

Biên bản sign-off cần nêu:

- Phạm vi UAT và phiên bản đã test.
- Tỷ lệ scenario/case đã chạy theo trạng thái.
- Defect còn mở theo severity.
- Waiver và rủi ro được chấp nhận.
- Kết quả kiểm soát và đối soát.
- Người phê duyệt theo process/role.
- Điều kiện còn lại trước go-live.

Sign-off không có nghĩa mọi defect đã được sửa. Nó xác nhận phạm vi và rủi ro được chấp nhận theo thẩm quyền.

## 9. Liên kết process map, fit-gap và UAT

### 9.1. Traceability end-to-end

Mỗi bước quy trình có yêu cầu; mỗi yêu cầu có quyết định fit-gap; mỗi quyết định có cách kiểm chứng; mỗi test run có evidence; mỗi kết quả có owner xác nhận.

| Process step | Requirement | Fit-gap | UAT scenario | Evidence | Decision |
|---|---|---|---|---|---|
| Tạo PR | REQ-01 | Standard/config | UAT-01 | EVD-01 | Pass |
| Phê duyệt PO | REQ-02 | Config workflow | UAT-02 | EVD-02 | Pass |
| Nhận hàng | REQ-03 | Standard + interface | UAT-03 | EVD-03 | Defect |
| Đối chiếu invoice | REQ-04 | Config tolerance | UAT-04 | EVD-04 | Waiver/Action |

Các ID chỉ minh họa. Một requirement có thể liên kết nhiều test case; một test case có thể xác minh nhiều requirement nếu expected result được tách rõ.

### 9.2. Coverage và gap

Đo coverage theo:

- Tỷ lệ process step trọng yếu có requirement.
- Tỷ lệ requirement có fit-gap decision.
- Tỷ lệ decision có test case.
- Tỷ lệ test case đã chạy và có evidence.
- Tỷ lệ defect có owner và retest.
- Tỷ lệ control point có bằng chứng UAT.

Coverage cao không tự động chứng minh chất lượng. Cần xem test có đủ độ sâu, dữ liệu đại diện và người dùng đúng vai trò hay không.

### 9.3. Xử lý traceability thiếu

Nếu process step không có requirement, làm rõ mục tiêu và owner. Nếu gap không có decision record, bổ sung phê duyệt. Nếu test không có evidence, không dùng kết quả đó làm bằng chứng nghiệm thu. Nếu evidence không truy về run, đánh dấu giới hạn và thu thập lại khi có thể.

## 10. Ẩn danh và bảo vệ dữ liệu trong case study

### 10.1. Vì sao cần ẩn danh?

Hồ sơ triển khai có thể chứa tên khách hàng, nhà cung cấp, nhân viên, tài khoản, giá, hợp đồng, địa chỉ, số chứng từ, số dư, thông tin thuế, dữ liệu sản xuất hoặc thông tin bảo mật. Những dữ liệu này có thể nhận diện cá nhân/tổ chức hoặc tiết lộ hoạt động kinh doanh.

Portfolio thường được dùng rộng hơn project repository. Vì vậy, cần xác định dữ liệu nào thực sự cần để chứng minh case và chỉ đưa ra mức tối thiểu cần thiết.

### 10.2. Phân biệt anonymization và pseudonymization

- Anonymization (ẩn danh): xử lý dữ liệu để chủ thể không còn có thể được nhận diện một cách hợp lý bằng phương tiện có thể sử dụng trong bối cảnh dự kiến. Việc ẩn danh phải xem xét cả khả năng kết hợp với nguồn dữ liệu khác.
- Pseudonymization (giả danh): thay định danh thật bằng mã thay thế; vẫn có thể liên kết lại nếu còn bảng khóa hoặc thông tin bổ sung. Dữ liệu giả danh vẫn cần được bảo vệ như dữ liệu có thể nhận diện.
- Masking (che dữ liệu): ẩn một phần trường hiển thị, ví dụ chỉ hiện vài ký tự cuối. Masking không tự động làm dữ liệu ẩn danh.
- Synthetic data (dữ liệu tổng hợp): dữ liệu được tạo mới để mô phỏng đặc điểm cần kiểm thử mà không sao chép bản ghi cá nhân/thương mại thật. Cần kiểm tra để tránh tái tạo bản ghi hiếm hoặc thông tin nhận diện.
- Aggregation (tổng hợp): chuyển chi tiết thành số liệu nhóm. Nhóm quá nhỏ vẫn có thể tiết lộ thông tin qua suy luận.

Không gọi dữ liệu là anonymous nếu tổ chức còn giữ bảng ánh xạ có thể liên kết trở lại. Khi đó phải ghi rõ pseudonymized và kiểm soát khóa ánh xạ riêng.

### 10.3. Nhận diện dữ liệu cần bảo vệ

| Nhóm | Ví dụ |
|---|---|
| Direct identifiers | Họ tên, email, số điện thoại, mã nhân viên, mã khách hàng. |
| Indirect identifiers | Chức danh hiếm, địa điểm nhỏ, ca làm, ngày giao dịch chính xác. |
| Commercially sensitive | Giá mua, chiết khấu, điều khoản hợp đồng, doanh số theo khách hàng. |
| Financial | Số tài khoản, số dư, invoice, payment reference, tax ID. |
| Operational | Sản lượng, công suất, downtime, công thức, batch đặc thù. |
| Security | Username, endpoint nội bộ, token, secret, IP hoặc cấu hình bảo mật. |
| Metadata | Tên file, đường dẫn, comment, author, revision history và embedded data. |

Ẩn dữ liệu trong nội dung chính chưa đủ nếu file còn metadata, hidden sheet, comment, attachment hoặc tên file chứa thông tin thật.

### 10.4. Chọn phương pháp

| Phương pháp | Cách dùng | Lưu ý |
|---|---|---|
| Remove | Loại bỏ trường không cần thiết. | Ưu tiên khi không ảnh hưởng phân tích. |
| Generalize | Chuyển ngày thành tháng/quý, địa điểm thành vùng. | Có thể làm mất độ chi tiết. |
| Aggregate | Dùng tổng hoặc tỷ lệ thay cho từng bản ghi. | Kiểm soát nhóm nhỏ và phép suy luận. |
| Substitute | Thay tên/mã bằng giá trị giả. | Nếu giữ bảng ánh xạ thì là pseudonymization. |
| Perturb | Làm tròn hoặc thay đổi giá trị theo quy tắc. | Phải bảo toàn quan hệ cần phân tích và ghi rõ. |
| Synthetic generation | Tạo bộ dữ liệu mới. | Kiểm tra không sao chép bản ghi thật. |
| Redaction | Che/xóa nội dung trong ảnh hoặc tài liệu. | Xóa lớp dữ liệu gốc, không chỉ đặt hình chữ nhật phủ lên. |

Chọn phương pháp theo mục đích sử dụng. Nếu cần chứng minh luồng phê duyệt, thường chỉ cần role giả và trạng thái; không cần tên thật hoặc giá trị hợp đồng.

### 10.5. Bảo toàn tính nhất quán

Khi thay ID, cần bảo toàn quan hệ:

- Cùng một supplier phải giữ cùng mã giả trong một case.
- PO, GR và invoice phải tham chiếu đúng quan hệ sau ẩn danh.
- Tổng chi tiết phải khớp tổng nếu case dùng để chứng minh reconciliation.
- Currency, UOM và tỷ lệ chuyển đổi phải nhất quán.
- Thời gian phải giữ thứ tự sự kiện nếu timeline quan trọng.
- Nếu làm tròn/perturb số liệu, phải ghi quy tắc và giới hạn sai số.

Không thay từng trường độc lập khiến dữ liệu minh họa mất logic nghiệp vụ.

### 10.6. Ẩn danh ảnh chụp và tài liệu

Trước khi đưa screenshot vào portfolio:

1. Crop đúng vùng cần chứng minh.
2. Che/xóa tên, email, user ID, account, partner, địa chỉ và số chứng từ thật.
3. Che nội dung nhạy cảm trong notification, tab, URL và breadcrumb.
4. Kiểm tra ảnh phóng to để bảo đảm không còn ký tự đọc được.
5. Kiểm tra OCR/search layer nếu ảnh nằm trong PDF hoặc tài liệu.
6. Xóa metadata và comment không cần thiết.
7. Kiểm tra file nguồn và phiên bản export.
8. Có người review độc lập trước khi chia sẻ.

Không dùng hình khối phủ lên dữ liệu nếu lớp dữ liệu gốc vẫn có thể chọn/copy hoặc phục hồi. Dùng công cụ redaction thực sự hoặc tạo ảnh mới từ dữ liệu tổng hợp.

### 10.7. Quản trị dữ liệu

- Data owner xác định mục đích, phạm vi và quyền sử dụng.
- Security/privacy owner xem xét rủi ro tái nhận diện.
- Người tạo case chỉ truy cập dữ liệu cần thiết.
- Bảng ánh xạ pseudonym được lưu riêng, giới hạn quyền.
- Portfolio chia sẻ ra ngoài không chứa khóa ánh xạ.
- Có retention, archive và deletion policy.
- Ghi nguồn dữ liệu, phương pháp ẩn danh và reviewer.
- Không tải dữ liệu production lên công cụ không được phê duyệt.

## 11. Cấu trúc chuẩn của một case study

### 11.1. Case brief

Trang tóm tắt nên có:

- Case ID và tiêu đề.
- Ngành/quy trình/module ở mức được phép công bố.
- Loại triển khai và phạm vi.
- Vấn đề nghiệp vụ.
- Cách tiếp cận và quyết định chính.
- Kết quả đã được xác minh.
- Mức độ bằng chứng.
- Ngày cập nhật và owner.

### 11.2. Bối cảnh và mục tiêu

Mô tả quy mô và phạm vi ở mức tổng quát, baseline trước triển khai, mục tiêu nghiệp vụ và điều kiện thành công. Nếu không được phép nêu tên tổ chức, dùng mô tả như “doanh nghiệp sản xuất nhiều nhà máy” hoặc “đơn vị phân phối đa pháp nhân”.

Không đưa thông tin đủ để suy ra khách hàng qua kết hợp ngành hẹp, địa điểm cụ thể, quy mô hiếm và mốc thời gian chính xác nếu chưa được duyệt.

### 11.3. Process map

Đưa sơ đồ as-is/to-be, vai trò, điểm bàn giao, hệ thống và control point. Nêu rõ phần nào được giản lược vì mục đích ẩn danh.

### 11.4. Fit-gap và quyết định

Tóm tắt yêu cầu trọng yếu, khả năng chuẩn, gap, phương án, lý do chọn, approver và tác động. Liên kết tới decision record có kiểm soát nếu người đọc cần xem sâu hơn.

### 11.5. UAT và bằng chứng

Nêu phạm vi, số scenario/case theo trạng thái, các defect trọng yếu, waiver và sign-off. Chỉ dùng bằng chứng đã được duyệt; phân biệt bằng chứng trực tiếp, báo cáo tổng hợp và lời xác nhận.

### 11.6. Kết quả và bài học

So sánh KPI với baseline, nêu kỳ đo, nguồn dữ liệu, cách tính, giới hạn và các yếu tố ngoài dự án có thể ảnh hưởng. Ghi bài học có thể tái sử dụng và điều kiện áp dụng.

## 12. Portfolio quality model

### 12.1. Chất lượng nội dung

Đánh giá:

- Bối cảnh có đủ để hiểu vấn đề không?
- Process map có phản ánh quy trình thật và mục tiêu không?
- Fit-gap có rationale và approver không?
- UAT có coverage và evidence không?
- Kết quả có baseline, công thức và kỳ đo không?
- Dữ liệu đã được bảo vệ đúng mức không?
- Giới hạn và rủi ro có được nêu không?

### 12.2. Chất lượng bằng chứng

| Mức | Mô tả |
|---|---|
| E0 – Unsupported | Chỉ là nhận định, không có evidence reference. |
| E1 – Descriptive | Có mô tả hoặc xác nhận nhưng chưa có artifact kiểm chứng. |
| E2 – Traceable | Có ID, run, document hoặc decision reference có thể truy vết. |
| E3 – Reviewed | Evidence được reviewer/owner kiểm tra và chấp nhận. |
| E4 – Reconciled/independently validated | Có đối chiếu độc lập hoặc xác nhận từ nguồn kiểm soát phù hợp. |

Mức evidence phải phản ánh đúng loại kết luận. Một ảnh chụp giao diện có thể chứng minh trạng thái hiển thị nhưng không nhất thiết chứng minh dữ liệu downstream đã ghi sổ đúng.

### 12.3. Quality gate trước phát hành

- Nội dung và metadata đủ.
- Process owner xác nhận process map.
- Fit-gap decision có approval.
- UAT evidence có reference và status.
- KPI có baseline, period và calculation.
- Dữ liệu/screenshot được ẩn danh và review.
- Rủi ro/giới hạn được nêu.
- Portfolio owner phê duyệt phiên bản phát hành.

## 13. Quản lý phiên bản và thay đổi

### 13.1. Versioning

Mỗi case cần:

- Version.
- Ngày tạo/cập nhật.
- Author và reviewer.
- Business/process owner.
- Release ERP liên quan.
- Phạm vi thay đổi.
- Evidence mới hoặc đã thay.
- Approval và trạng thái phát hành.

Thay đổi process map, fit-gap decision hoặc UAT conclusion là thay đổi nội dung trọng yếu, cần review lại. Sửa lỗi trình bày nhỏ có thể dùng revision nhẹ theo quy tắc của portfolio.

### 13.2. Trigger cập nhật

- Quy trình mục tiêu thay đổi.
- ERP release hoặc configuration thay đổi.
- Fit-gap decision bị thay thế.
- Defect UAT được đóng hoặc mở lại.
- Có kết quả vận hành mới làm thay đổi KPI.
- Phát hiện dữ liệu chưa ẩn danh đầy đủ.
- Quyền chia sẻ hoặc hợp đồng thay đổi.
- Case bị retire hoặc không còn đại diện cho hiện trạng.

### 13.3. Lưu trữ và thu hồi

Khi có bản mới:

- Đặt bản cũ thành superseded.
- Giữ lịch sử theo retention.
- Gỡ bản cũ khỏi vị trí chia sẻ hiện hành.
- Cập nhật liên kết từ index/portfolio catalog.
- Thông báo người dùng nếu thay đổi ảnh hưởng kết luận.

Nếu phát hiện lộ dữ liệu, dừng chia sẻ bản liên quan, báo data/security owner và thực hiện quy trình incident; không chỉ sửa bản mới mà bỏ bản cũ đang lưu ở nơi khác.

## 14. Quản trị portfolio và RACI

| Vai trò | Trách nhiệm |
|---|---|
| Portfolio owner | Quản lý taxonomy, cấu trúc, chất lượng và lịch review. |
| Case author | Thu thập tài liệu, viết case và duy trì traceability. |
| Process owner | Xác nhận process map, yêu cầu và kết quả nghiệp vụ. |
| Solution architect | Xác nhận solution pattern, dependency và fit-gap rationale. |
| UAT/test lead | Xác nhận test scope, kết quả và evidence reference. |
| Data owner | Phê duyệt sử dụng dữ liệu và quy tắc ẩn danh. |
| Security/privacy owner | Đánh giá quyền truy cập, rủi ro tái nhận diện và công bố. |
| Reviewer | Kiểm tra tính rõ ràng, nhất quán và evidence. |
| Approver | Phê duyệt phát hành theo audience. |

RACI tham khảo:

| Hoạt động | Portfolio owner | Author | Process owner | Architect | UAT lead | Data/security | Approver |
|---|---|---|---|---|---|---|---|
| Chọn case | A | R | C | C | C | C | I |
| Process map | C | R | A | C | I | I | I |
| Fit-gap summary | C | R | A | R | C | I | I |
| UAT evidence | C | R | C | C | A/R | C | I |
| Anonymization | C | R | C | I | C | A/R | I |
| Quality review | A | R | C | C | C | C | I |
| Phê duyệt phát hành | R | C | C | C | C | C | A |
| Cập nhật/thu hồi | A | R | C | C | C | R | I |

Mỗi quyết định phát hành phải có một approver có thẩm quyền. Data/security owner có quyền yêu cầu loại bỏ hoặc xử lý lại dữ liệu khi rủi ro chưa được kiểm soát.

## 15. KPI quản lý portfolio

| Chỉ số | Cách đo gợi ý | Ý nghĩa |
|---|---|---|
| Case coverage | Số quy trình trọng yếu có case / tổng quy trình mục tiêu. | Mức độ bao phủ. |
| Traceability completeness | Liên kết hợp lệ từ process tới evidence / tổng liên kết cần có. | Khả năng truy vết. |
| Fit-gap decision coverage | Requirement có decision record / requirement trong case. | Mức độ rõ quyết định. |
| UAT evidence coverage | Test run có evidence được review / test run cần evidence. | Chất lượng bằng chứng. |
| Anonymization review pass | Case qua privacy/data review / case dự kiến phát hành. | Kiểm soát dữ liệu. |
| Owner completeness | Case có owner/reviewer/approver / tổng case. | Trách nhiệm. |
| Review currency | Case còn hiệu lực / case đang published. | Mức cập nhật. |
| Reuse rate | Case được dùng lại trong training/assessment/project / case có thể tái sử dụng. | Giá trị thực tế. |
| Defect learning reuse | Bài học/defect pattern được tham chiếu trong dự án mới. | Khả năng học hỏi. |

Không dùng số lượng case làm thước đo duy nhất. Một portfolio nhỏ nhưng có traceability và bằng chứng tốt có thể hữu ích hơn nhiều case chỉ mang tính quảng bá.

## 16. Ví dụ minh họa: case P2P

### 16.1. Bối cảnh giả lập

Một doanh nghiệp phân phối đa địa điểm muốn chuẩn hóa quy trình mua hàng và thanh toán nhà cung cấp. Trước triển khai, yêu cầu mua được gửi qua biểu mẫu, PO được phê duyệt qua email và hóa đơn được đối chiếu thủ công giữa PO, GR và invoice.

Các tên đối tác, mã chứng từ, đơn vị và số liệu trong ví dụ là dữ liệu giả lập để minh họa cách xây dựng case; không đại diện cho khách hàng hoặc dự án thực tế.

### 16.2. Process map

~~~text
Requester -> Create PR -> Manager approval
                         |
                         v
Procurement -> Convert to PO -> Supplier confirmation
                                  |
                                  v
Warehouse -> Receive goods -> Record GR
                                  |
                                  v
AP -> Capture invoice -> Match PO/GR/Invoice
                                  |
                    +-------------+-------------+
                    |                           |
                 Match                       Mismatch
                    |                           |
                    v                           v
                Post invoice                Payment block
                    |                           |
                    v                           v
             Payment proposal            Resolve exception
~~~

### 16.3. Fit-gap decisions

| Requirement | Đánh giá | Quyết định minh họa |
|---|---|---|
| Phê duyệt PR theo hạn mức | Standard workflow đáp ứng sau cấu hình. | Fit – Configuration. |
| Matching PO/GR/invoice | Standard matching có thể đáp ứng. | Fit – Configuration; cần kiểm tra tolerance. |
| Báo cáo exception theo nhóm hàng | Báo cáo chuẩn thiếu một chiều phân tích. | Gap – Reporting; chỉ mở rộng nếu KPI yêu cầu được phê duyệt. |
| Gửi trạng thái PO cho hệ thống đối tác | Cần trao đổi dữ liệu. | Gap – Integration; dùng API được hỗ trợ. |

### 16.4. UAT evidence

| UAT case | Kịch bản | Expected result | Evidence |
|---|---|---|---|
| UAT-P2P-01 | PR trong hạn mức | Workflow tới đúng manager. | Workflow history đã ẩn danh. |
| UAT-P2P-02 | PR vượt hạn mức | Chuyển cấp phê duyệt đúng. | Approval log và decision ID. |
| UAT-P2P-03 | GR đủ và invoice khớp | Invoice được post theo quyền. | Document status và matching result. |
| UAT-P2P-04 | Invoice lệch giá | Payment block được áp dụng. | Block reason và audit trail. |
| UAT-P2P-05 | Interface timeout | Tra cứu trạng thái trước retry. | Correlation ID và source/target status. |

### 16.5. Dữ liệu minh họa đã ẩn danh

| Trường | Giá trị hiển thị trong case |
|---|---|
| Supplier | SUP-ALPHA |
| Company code | ENT-01 |
| PO reference | PO-DEMO-001 |
| Material | MAT-GEN-01 |
| Currency | CUR-01 (được chú thích là tiền tệ giả lập) |
| User | ROLE-AP-01 |

Các mã trên là dữ liệu tổng hợp/giả lập. Nếu dự án dùng mã thay thế có thể liên kết lại với dữ liệu thật, phải ghi là pseudonymized và giữ bảng ánh xạ ngoài portfolio, trong kho hạn chế quyền.

### 16.6. Kết quả và giới hạn

Case có thể báo cáo tỷ lệ scenario đạt, số defect, thời gian xử lý invoice hoặc tỷ lệ exception trước/sau khi có baseline và nguồn đo được xác nhận. Không tự đưa ra phần trăm tiết kiệm hoặc tuyên bố giảm lỗi nếu không có dữ liệu so sánh.

## 17. Ví dụ minh họa: Inventory và tích hợp kho

### 17.1. Bối cảnh giả lập

Một doanh nghiệp sản xuất muốn đồng bộ tồn kho giữa ERP và WMS. Các vấn đề chính gồm sai khác đơn vị tính, trạng thái batch và giao dịch chuyển kho chưa được phản ánh đồng thời.

### 17.2. Process map khái quát

~~~text
ERP Purchase/Production order
          |
          v
       WMS task
          |
          v
 Scan item / batch / location
          |
          v
    Confirm movement
          |
          v
 Interface message
          |
          v
 ERP material document
          |
          v
 Stock reconciliation / exception
~~~

### 17.3. Fit-gap và UAT

- UOM conversion dùng quy tắc chuẩn nếu đáp ứng đơn vị của vật tư.
- Batch status và quality inspection phải được kiểm tra theo policy.
- Interface cần correlation ID, acknowledgment và cơ chế chống trùng.
- UAT cần bao phủ transfer đầy đủ, partial quantity, batch-managed, reject, retry và reconciliation.

### 17.4. Evidence

- Process map có lane ERP/WMS/warehouse.
- Mapping table đã loại mã thật.
- Test run với event mới và event retry.
- Material document reference giả lập.
- Báo cáo đối chiếu tổng và chi tiết theo location/batch.
- Defect và retest evidence nếu có.

Không công bố tồn kho theo mã vật tư thật, vị trí nhạy cảm hoặc số lượng có thể tiết lộ công suất nếu chưa được phép.

## 18. Ví dụ minh họa: R2R và báo cáo tài chính

### 18.1. Bối cảnh giả lập

Một tổ chức nhiều pháp nhân chuẩn hóa sổ cái, quy tắc kỳ kế toán và báo cáo quản trị. Các đơn vị trước đây sử dụng cách phân loại chi phí và ngày báo cáo khác nhau.

### 18.2. Fit-gap

- Chart of accounts chuẩn được đánh giá theo yêu cầu hợp nhất.
- Quy tắc posting date và cutoff được Finance phê duyệt.
- Một số báo cáo quản trị cần mapping dimension bổ sung.
- Quyền đóng/mở kỳ và journal approval được kiểm tra theo SoD.

### 18.3. UAT

| Scenario | Expected result | Evidence |
|---|---|---|
| Journal trong kỳ mở | Post thành công theo role. | Document status và journal reference giả lập. |
| Journal vào kỳ đóng | Bị từ chối theo policy. | Error/status và audit log. |
| Reversal | Tạo reversal đúng kỳ/quy tắc. | Original/reversal link. |
| Report theo posting period | Tổng detail khớp control total. | Report extract đã tổng hợp. |
| Người không có quyền đóng kỳ | Hệ thống từ chối. | Authorization test result. |

### 18.4. Bảo vệ dữ liệu

Không đưa số dư theo khách hàng, tài khoản ngân hàng, tax ID, giá trị hợp đồng hoặc journal có thể nhận diện đối tác vào case công bố. Có thể dùng tổng hợp theo nhóm và giá trị giả lập, nhưng phải giữ quan hệ debit/credit nếu đang chứng minh cân đối.

## 19. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ kể câu chuyện thành công | Không chứng minh quyết định và kết quả. | Nối process, fit-gap, UAT và KPI. |
| Process map không phản ánh as-is | Bỏ qua workaround và điểm kiểm soát thật. | Phỏng vấn/quan sát và xác nhận với process owner. |
| Fit-gap không có rationale | Không hiểu vì sao chọn standard hay custom. | Lưu options, trade-off, owner và approver. |
| UAT chỉ có ảnh chụp | Thiếu bằng chứng về dữ liệu và downstream. | Gắn test run, document status, log và reconciliation. |
| Dùng evidence không có run ID | Không truy vết được lần kiểm thử. | Liên kết EVD-ID với RUN-ID. |
| Ẩn tên nhưng giữ mã có thể tra ngược | Chủ thể vẫn nhận diện được. | Đánh giá indirect identifiers và pseudonym key. |
| Chỉ che trên bề mặt file | Dữ liệu gốc còn trong metadata/hidden layer. | Redact thật và kiểm tra file export. |
| Thay số liệu độc lập | Mất logic tổng/chi tiết. | Giữ referential integrity và reconciliation. |
| Chọn case chỉ theo KPI đẹp | Portfolio thiên lệch. | Bao gồm case đạt, chưa đạt và bài học. |
| Không cập nhật theo release | Case lỗi thời, gây hiểu nhầm. | Có owner, version và review trigger. |

## 20. Bài tập thực hành

Một nhóm dự án muốn xây portfolio cho chương trình ERP triển khai ở ba quy trình: P2P, Inventory và R2R. Hồ sơ hiện có process map, fit-gap log, UAT result và screenshot, nhưng:

- Một số sơ đồ không phân biệt as-is và to-be.
- Một số fit-gap decision không ghi approver.
- Test result có trạng thái Passed nhưng không gắn test run.
- Screenshot còn tên user và mã đối tác.
- KPI sau go-live chưa có baseline thống nhất.

Yêu cầu:

1. Đề xuất taxonomy và cấu trúc portfolio.
2. Thiết kế ID và traceability matrix.
3. Nêu cách xác minh và hoàn thiện process map.
4. Xác định trường cần bổ sung trong fit-gap decision record.
5. Đánh giá độ tin cậy của UAT evidence hiện tại.
6. Đề xuất phương án ẩn danh cho screenshot và dữ liệu giao dịch.
7. Thiết kế quality gate trước khi phát hành portfolio.
8. Xác định KPI có thể báo cáo và giới hạn nếu baseline chưa có.

### 20.1. Hướng tự đối chiếu

- Tách portfolio theo process, implementation type, solution pattern và evidence status.
- Dùng CASE/PROC/REQ/FIT/UAT/RUN/DEF/EVD/BEN ID.
- Process owner xác nhận as-is/to-be, actor, handoff, control và exception.
- Fit-gap cần options, rationale, impact, owner, approver, date/version và test reference.
- Passed không có RUN-ID/evidence chưa đủ mức traceable; phải thu thập lại hoặc đánh dấu giới hạn.
- Loại tên user/partner, metadata, URL, notification và hidden content; thay bằng dữ liệu tổng hợp/giả lập nhất quán.
- Anonymization reviewer kiểm tra cả indirect identifiers và khả năng kết hợp dữ liệu.
- KPI cần baseline, kỳ đo, công thức và nguồn. Nếu thiếu baseline, báo cáo mức hiện tại và nêu rõ chưa thể kết luận cải thiện.

## 21. Checklist nghiệm thu portfolio ERP

### Cấu trúc và phạm vi

- [ ] Mục đích và audience được xác định.
- [ ] Case có ID, owner, process/module và loại triển khai.
- [ ] Taxonomy và metadata nhất quán.
- [ ] Portfolio thể hiện cả case đạt, chưa đạt và bài học phù hợp.

### Process map và fit-gap

- [ ] As-is và to-be được phân biệt.
- [ ] Actor, handoff, input/output, system và control point rõ.
- [ ] Process step có ID và liên kết requirement.
- [ ] Fit-gap có category, options, rationale và impact.
- [ ] Decision có owner, approver, date/version.

### UAT và traceability

- [ ] Scenario, test case, run và evidence được phân biệt.
- [ ] Expected result và actual result rõ.
- [ ] Test run có môi trường, release, role và timestamp.
- [ ] Defect/waiver có liên kết và quyết định.
- [ ] Evidence đủ để hỗ trợ đúng kết luận.
- [ ] Sign-off nêu phạm vi và rủi ro còn lại.

### Dữ liệu và quyền chia sẻ

- [ ] Data owner xác nhận mục đích và phạm vi sử dụng.
- [ ] Direct/indirect identifiers được nhận diện.
- [ ] Anonymization/pseudonymization được phân biệt chính xác.
- [ ] Ảnh và tài liệu đã xử lý metadata/hidden content.
- [ ] Referential integrity và reconciliation được giữ.
- [ ] Reviewer độc lập kiểm tra khả năng tái nhận diện.
- [ ] Audience/access level và retention được xác định.

### Kết quả và quản trị

- [ ] KPI có baseline, kỳ đo, công thức và nguồn.
- [ ] Giới hạn và giả định được công bố.
- [ ] Case có version, reviewer, approver và ngày review.
- [ ] Có trigger cập nhật/thu hồi.
- [ ] Portfolio index và liên kết evidence đúng quyền.

Đầu ra cần đạt: portfolio gồm các case có cấu trúc nhất quán, sơ đồ as-is/to-be được process owner xác nhận, quyết định fit-gap có rationale và phê duyệt, UAT evidence truy vết tới test run, dữ liệu và hình ảnh đã được ẩn danh đúng mức, KPI có nguồn và giới hạn rõ ràng. Người đọc có thể lần theo một vấn đề nghiệp vụ từ quy trình tới quyết định giải pháp, kết quả kiểm thử và lợi ích mà không phải tiếp cận dữ liệu nhạy cảm hoặc dựa vào các tuyên bố chưa được chứng minh.
