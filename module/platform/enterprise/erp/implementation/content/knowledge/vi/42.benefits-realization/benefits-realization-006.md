# Phân biệt ổn định hệ thống với mở rộng thêm phạm vi

## 1. Vì sao phải phân biệt ổn định và mở rộng phạm vi?

Sau go-live, doanh nghiệp thường nhận đồng thời nhiều phản hồi: lỗi giao dịch, dữ liệu chưa đúng, người dùng cần hướng dẫn, quy trình còn chậm, báo cáo chưa thuận tiện và đề xuất thêm chức năng. Nếu tất cả được gom vào một backlog rồi xử lý theo mức độ ồn ào hoặc theo người đề nghị, nhóm vận hành dễ nhầm việc khôi phục những gì đã cam kết với việc phát triển thêm khả năng mới.

Ổn định hệ thống nhằm đưa giải pháp đã triển khai về trạng thái vận hành đáng tin cậy theo baseline, yêu cầu đã duyệt và tiêu chí nghiệm thu. Mở rộng phạm vi là bổ sung hoặc thay đổi năng lực, quy trình, dữ liệu, tích hợp, địa điểm hay nhóm người dùng ngoài baseline đã thống nhất. Hai loại công việc có thể cùng xuất hiện sau go-live, nhưng có mục tiêu, cách phê duyệt, nguồn lực và cách đo kết quả khác nhau.

Trong dịch vụ **ERP_IMPLEMENTATION**, phân biệt đúng giúp doanh nghiệp không trì hoãn sửa lỗi thuộc cam kết, đồng thời tránh đưa thay đổi chưa đánh giá vào hệ thống đang ổn định. Nó cũng bảo vệ khả năng hiện thực hóa lợi ích: trước khi thêm tính năng mới, cần biết quy trình hiện tại đã được sử dụng đúng, dữ liệu đủ tin cậy và kết quả kinh doanh có thể đo lường hay chưa.

### Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích mục tiêu và điều kiện kết thúc giai đoạn ổn định hệ thống.
2. Phân biệt incident, defect, data correction, training/support, optimization và scope expansion.
3. Dùng baseline, yêu cầu và acceptance criteria để phân loại yêu cầu sau go-live.
4. Thiết kế quy trình triage và governance cho backlog.
5. Đánh giá tác động, rủi ro, effort và lợi ích của đề xuất mở rộng.
6. Quyết định việc nào cần xử lý trong stabilization và việc nào đưa vào roadmap.
7. Theo dõi chỉ số ổn định và chỉ số hiện thực hóa lợi ích riêng biệt.
8. Truyền thông quyết định và quản lý kỳ vọng của các bên liên quan.

## 2. Định nghĩa hai mục tiêu

### 2.1. Ổn định hệ thống (stabilization)

Ổn định hệ thống là giai đoạn tập trung xử lý các vấn đề phát sinh khi đưa ERP vào vận hành thật, củng cố cách làm đã được phê duyệt và chuyển trách nhiệm từ nhóm dự án sang BAU. Mục tiêu là đảm bảo:

- Quy trình trong phạm vi go-live chạy được từ đầu đến cuối.
- Chức năng đáp ứng yêu cầu và acceptance criteria đã duyệt.
- Dữ liệu giao dịch và số dư chính xác, có thể đối soát.
- Tích hợp, batch, workflow, báo cáo và phân quyền hoạt động ổn định.
- Người dùng thực hiện được công việc theo vai trò.
- Incident, defect và known issue có owner, SLA/priority và kế hoạch.
- Đội vận hành có tài liệu, năng lực và cơ chế hỗ trợ.

Stabilization không có nghĩa là không còn ticket nào. Một số lỗi mức thấp hoặc cải tiến có thể tiếp tục theo dõi, miễn là được phân loại, chấp nhận theo thẩm quyền và không làm mất kiểm soát của quy trình trọng yếu.

### 2.2. Mở rộng thêm phạm vi (scope expansion)

Scope expansion là việc bổ sung hoặc thay đổi nội dung đã được thống nhất trong baseline dự án. Ví dụ:

- Thêm pháp nhân, site, kho hoặc nhà máy chưa nằm trong rollout.
- Bổ sung module hoặc quy trình mới.
- Thêm bước phê duyệt, vai trò hoặc chính sách nghiệp vụ.
- Thêm loại chứng từ, trường dữ liệu hoặc báo cáo mới.
- Tích hợp thêm ngân hàng, WMS, CRM hoặc hệ thống bên ngoài.
- Mở rộng nhóm người dùng hoặc kênh giao dịch.
- Thay đổi thiết kế đã được chấp nhận làm ảnh hưởng effort, timeline, cost hoặc risk.

Một đề xuất có thể mang lại lợi ích lớn nhưng vẫn là scope expansion. Giá trị tốt không làm thay đổi bản chất governance: cần đánh giá, phê duyệt và lập kế hoạch trước khi thực hiện.

### 2.3. Bảng so sánh

| Tiêu chí | Stabilization | Scope expansion |
| --- | --- | --- |
| Mục tiêu | Đạt trạng thái vận hành ổn định theo baseline | Bổ sung/thay đổi năng lực ngoài baseline |
| Căn cứ | Requirement, design, defect, acceptance criteria | Business case và change request |
| Câu hỏi chính | Hệ thống đã làm đúng điều đã cam kết chưa? | Doanh nghiệp có muốn làm thêm điều mới không? |
| Ưu tiên | Khôi phục dịch vụ, tính đúng đắn, kiểm soát | Giá trị, tính khả thi, nguồn lực và rủi ro |
| Phê duyệt | Incident/defect process và service owner | Change governance/steering theo thẩm quyền |
| Kế hoạch | Hypercare/stabilization plan | Roadmap/release plan |
| Đo kết quả | Availability, error, reconciliation, adoption | Benefits, ROI/value, adoption của năng lực mới |
| Nguồn lực | Support/implementation warranty/BAU theo hợp đồng | Ngân sách và capacity được phê duyệt |

## 3. Baseline là căn cứ phân loại

Không thể xác định một yêu cầu là lỗi hay mở rộng phạm vi chỉ dựa trên cách người dùng mô tả. Cần so sánh với nội dung đã được duyệt.

### 3.1. Các thành phần baseline

- Scope statement: pháp nhân, site, module, quy trình, nhóm người dùng.
- Business requirements và functional requirements.
- Non-functional requirements.
- Solution design/configuration baseline.
- Interface, report và data migration scope.
- Role/access matrix và approval matrix.
- UAT scenarios, expected results và acceptance criteria.
- Cutover/go-live decisions và known limitations được chấp nhận.
- Hợp đồng, SOW, change order và trách nhiệm bảo hành/hỗ trợ.

### 3.2. Cách đối chiếu

Với mỗi yêu cầu sau go-live, xác định:

1. Có requirement hoặc acceptance criterion tương ứng không?
2. Thiết kế đã duyệt mô tả hành vi nào?
3. UAT/rehearsal đã kiểm tra tình huống này chưa?
4. Kết quả hiện tại có khác baseline không?
5. Phạm vi bị ảnh hưởng có thuộc rollout hiện tại không?
6. Có giới hạn hoặc ngoại lệ đã được chấp nhận bằng văn bản không?
7. Yêu cầu đang khôi phục hành vi đã cam kết hay muốn bổ sung hành vi mới?

### 3.3. Khi baseline không rõ

Không tự động coi yêu cầu là scope expansion chỉ vì không tìm thấy tài liệu; cũng không tự động coi đó là defect. Ghi trạng thái “classification pending”, truy tìm evidence đã được duyệt trong hồ sơ dự án/ITSM và nhờ product/process owner xác nhận. Nếu thiếu bằng chứng, ghi rõ khoảng trống và quyết định theo hợp đồng/governance, không để người xử lý ticket tự suy đoán.

## 4. Phân loại yêu cầu sau go-live

Một intake channel có thể nhận nhiều loại yêu cầu. Triage cần phân loại trước khi giao owner.

| Loại | Bản chất | Ví dụ ERP | Tuyến xử lý |
| --- | --- | --- | --- |
| Incident | Dịch vụ bị gián đoạn hoặc suy giảm ngoài dự kiến | Không đăng nhập, payment interface dừng | Incident Management |
| Defect | Kết quả khác requirement/design đã duyệt | Thuế tính sai so với acceptance criterion | Defect/warranty process |
| Data correction | Dữ liệu sai hoặc thiếu cần sửa theo quy trình kiểm soát | Supplier bank detail sai, customer master thiếu thuộc tính | Data steward/process owner |
| Access request | Cấp/đổi quyền theo role và approval | Nhân viên chuyển bộ phận cần role mới | IAM/access workflow |
| Training/support | Người dùng chưa biết thao tác đúng | Không biết xử lý partial receipt | Service desk/key user/trainer |
| Process clarification | SOP, trách nhiệm hoặc ngoại lệ chưa rõ | Không rõ ai duyệt invoice mismatch | Process owner |
| Optimization | Tối ưu trong phạm vi đã duyệt mà không đổi baseline trọng yếu | Điều chỉnh tham số đã được phép để giảm thời gian batch | Service/change governance |
| Scope expansion | Bổ sung năng lực/phạm vi mới | Thêm site hoặc tích hợp mới | Change request/steering |
| Enhancement | Thay đổi hoặc bổ sung chức năng | Thêm dashboard mới hoặc bước workflow mới | Product/change backlog |
| Problem | Điều tra nguyên nhân nền và ngăn sự cố tái diễn | Nhiều lần lỗi queue cùng nguyên nhân | Problem Management |

Một yêu cầu có thể tạo nhiều record liên kết. Ví dụ incident được khôi phục bằng workaround; defect được ghi để sửa; change record được tạo cho bản vá; problem record theo dõi nguyên nhân gốc. Không gộp mọi việc vào một ticket.

## 5. Cây quyết định triage

~~~mermaid
flowchart TD
    A["Nhận yêu cầu sau go-live"] --> B{"Dịch vụ bị gián đoạn hoặc suy giảm?"}
    B -- "Có" --> C["Incident: khôi phục và giới hạn tác động"]
    B -- "Không" --> D{"Kết quả khác requirement/acceptance criteria?"}
    D -- "Có" --> E["Defect: so sánh baseline và xác minh"]
    D -- "Không" --> F{"Dữ liệu, quyền hoặc kỹ năng có vấn đề?"}
    F -- "Có" --> G["Data correction / Access / Training / Process support"]
    F -- "Không" --> H{"Đề xuất thêm hoặc đổi năng lực/phạm vi?"}
    H -- "Có" --> I["Change request: impact và business case"]
    H -- "Không" --> J["Optimization hoặc BAU service request"]
    C --> K["Theo dõi validation và Problem/Change liên quan"]
    E --> K
    G --> L["Xác nhận kết quả với process owner"]
    I --> M["Approve / Defer / Reject"]
    J --> M
~~~

Cây quyết định hỗ trợ triage ban đầu. Nếu chưa đủ dữ kiện, giữ trạng thái cần phân loại và chỉ định người xác minh; không buộc người dùng chọn loại ticket.

## 6. Khi nào là incident hoặc defect?

### 6.1. Incident

Incident tập trung khôi phục dịch vụ nhanh và hạn chế tác động. Một lỗi đã biết vẫn có thể tạo incident mới nếu dịch vụ đang bị ảnh hưởng. Hồ sơ incident cần severity, scope, timeline, workaround, recovery evidence và business validation.

Ví dụ:

- ERP không đăng nhập được do identity provider gián đoạn.
- WMS gửi receipt nhưng ERP không nhận.
- Batch thanh toán bị dừng.
- Người dùng không thể post journal trong kỳ mở.

### 6.2. Defect

Defect là sai khác giữa kết quả thực tế và yêu cầu/thiết kế đã duyệt. Ví dụ:

- Approval workflow bỏ qua cấp duyệt đã quy định.
- Thuế hoặc giá tính sai so với expected result đã ký.
- Báo cáo không hiển thị trường bắt buộc theo specification.
- Mapping migration làm sai đối tác hoặc đơn vị tính so với mapping đã duyệt.

Defect cần evidence tái hiện, baseline reference, expected/actual result, mức ảnh hưởng, workaround và kế hoạch sửa.

### 6.3. Không biến defect thành enhancement

Nếu chức năng đã nằm trong requirement và không hoạt động đúng, không nên đổi nhãn thành enhancement để đưa người dùng vào quy trình mua thêm phạm vi. Ngược lại, yêu cầu mới chưa có trong baseline không tự động trở thành defect chỉ vì người dùng mong muốn có nó.

### 6.4. Warranty và trách nhiệm nhà cung cấp

Xác định defect có thuộc warranty/SOW hay không dựa trên hợp đồng và hồ sơ nghiệm thu. Ghi thời điểm phát hiện, bằng chứng, thông báo nhà cung cấp, phản hồi và trách nhiệm sửa. Không suy diễn mọi vấn đề sau go-live đều miễn phí hoặc đều tính phí; cần căn cứ hợp đồng và change control.

## 7. Khi nào là data correction, training hoặc process support?

### 7.1. Data correction

Dữ liệu sai có thể do migration, quy trình nhập liệu, master governance hoặc thao tác người dùng. Cần xác định:

- Bản ghi nào sai và nguồn có thẩm quyền là gì?
- Sai ở master, transaction hay mapping?
- Có ảnh hưởng giao dịch đã post hoặc báo cáo không?
- Ai được phép sửa và ai kiểm tra?
- Cần reversal/repost hay chỉ cập nhật master?
- Có phải mở incident/defect nếu lỗi do hệ thống?

Không sửa trực tiếp database để làm dữ liệu trông đúng. Thực hiện qua quy trình ứng dụng, audit trail và phê duyệt.

### 7.2. Training/support

Nếu hệ thống hoạt động đúng baseline nhưng người dùng chưa biết thao tác, đây là nhu cầu hỗ trợ hoặc đào tạo. Có thể xử lý bằng job aid, coaching, microlearning, office hour hoặc bổ sung nội dung onboarding.

Nếu nhiều người liên tục thao tác sai cùng một bước, cần xem lại usability, tài liệu, vai trò, quy trình và thiết kế; không mặc định đó chỉ là lỗi người dùng.

### 7.3. Process clarification

Nếu SOP chưa rõ hoặc các phòng ban hiểu khác nhau, process owner phải làm rõ trách nhiệm và quy tắc. Nếu việc làm rõ dẫn tới thay đổi workflow, kiểm soát hoặc phạm vi, chuyển tiếp sang change governance.

## 8. Khi nào là tối ưu hóa và khi nào là mở rộng?

Ranh giới giữa optimization và scope expansion có thể không hiển nhiên. Cần xem tác động đến baseline, kiểm soát, dữ liệu, kiến trúc và người dùng.

### 8.1. Optimization trong phạm vi

Có thể là:

- Điều chỉnh tham số đã nằm trong thiết kế và được phép thay đổi.
- Tối ưu lịch batch trong giới hạn đã duyệt.
- Cải thiện knowledge article hoặc hướng dẫn.
- Tinh chỉnh dashboard hiện có mà không thay đổi định nghĩa KPI hoặc quyền.
- Tối ưu truy vấn không thay đổi kết quả nghiệp vụ.

Ngay cả tối ưu trong phạm vi vẫn có thể cần Change Record, test và approval nếu ảnh hưởng production.

### 8.2. Scope expansion

Thường bao gồm:

- Thêm site/pháp nhân/kho/nhà máy.
- Thêm quy trình hoặc module.
- Thêm tích hợp hoặc kênh giao dịch.
- Thêm báo cáo, chỉ số hoặc data domain mới.
- Thay đổi workflow, approval policy hoặc SoD.
- Thay đổi kiến trúc hoặc non-functional target.
- Mở rộng migration sang dữ liệu lịch sử ngoài phạm vi.

### 8.3. Kiểm tra tác động

Hỏi:

- Có thay đổi requirement hoặc acceptance criteria không?
- Có thêm user/process/site/data volume không?
- Có thay đổi role, SoD, audit hoặc kiểm soát tài chính không?
- Có ảnh hưởng interface, batch, reporting hoặc data retention không?
- Có cần thêm license, hạ tầng, vendor effort hoặc ngân sách?
- Có cần UAT/regression/security/performance test mới?
- Có thay đổi ngày release, cutover hoặc hypercare không?

Nếu câu trả lời có, cần đánh giá change và phạm vi chính thức.

## 9. Stabilization plan và exit criteria

### 9.1. Thành phần kế hoạch

- Phạm vi quy trình/site/module đang ổn định.
- Thời gian và giai đoạn hypercare.
- Incident/defect triage và severity model.
- Owner theo process, data, application và integration.
- Lịch trực và escalation.
- Daily/weekly review.
- Adoption/training reinforcement.
- Reconciliation và kiểm soát dữ liệu.
- Known issue register.
- Điều kiện exit và chuyển BAU.

### 9.2. Tiêu chí ổn định

Không dùng một chỉ số duy nhất như số ticket giảm để kết luận ổn định. Có thể xem xét đồng thời:

- Quy trình trọng yếu chạy end-to-end.
- Không còn incident Critical/High chưa có biện pháp được phê duyệt.
- Defect trọng yếu đã sửa hoặc có risk acceptance hợp lệ.
- Dữ liệu và số dư được đối soát.
- Interface, batch và queue trong ngưỡng.
- Không có giao dịch Unknown chưa được xử lý.
- Người dùng và service desk có hướng dẫn.
- Đội BAU nhận runbook, quyền, lịch trực và backlog.
- Process owner chấp nhận trạng thái vận hành.

### 9.3. Không đồng nhất ổn định với hoàn hảo

Một hệ thống có thể đạt exit criteria dù vẫn có backlog cải tiến. Ngược lại, ticket giảm nhưng người dùng quay lại spreadsheet hoặc né quy trình có thể là dấu hiệu adoption kém. Exit phải dựa trên tiêu chí đã thống nhất, không dựa vào cảm giác.

## 10. Governance cho yêu cầu mở rộng phạm vi

### 10.1. Change request

Một change request nên nêu:

- Problem/opportunity statement.
- Người dùng, quy trình và site bị ảnh hưởng.
- Baseline hiện tại và nội dung đề xuất.
- Lợi ích kỳ vọng và cách đo.
- Chi phí, effort và nguồn lực.
- Rủi ro nghiệp vụ/kỹ thuật/tuân thủ.
- Phụ thuộc dữ liệu, tích hợp và hạ tầng.
- Phương án thay thế.
- Tác động timeline/release.
- Owner, sponsor và người phê duyệt.

### 10.2. Đánh giá tác động

| Khía cạnh | Câu hỏi |
| --- | --- |
| Business | Vấn đề nào được giải quyết, lợi ích cho ai? |
| Process | SOP, control và trách nhiệm có đổi không? |
| Data | Có thêm field, migration, retention hoặc data quality rule? |
| Application | Có cấu hình, custom code, report hoặc workflow mới? |
| Integration | Có endpoint, message, partner hoặc SLA mới? |
| Security | Có role, SoD, audit hoặc privacy impact? |
| Operations | Có tăng backup, monitoring, support và maintenance? |
| Testing | Cần SIT/UAT/regression/performance/security test nào? |
| Commercial | License, vendor effort, cost và contract có đổi? |
| Delivery | Timeline, release, downtime và rollout có đổi? |

### 10.3. Quyết định

Change authority có thể:

- Approve: đưa vào release/roadmap.
- Approve with conditions: chỉ triển khai khi điều kiện cụ thể đạt.
- Defer: hoãn để ưu tiên ổn định hoặc chờ dữ liệu.
- Reject: không đủ lợi ích, không khả thi hoặc rủi ro vượt ngưỡng.
- Request more information: cần bổ sung business case/impact.

Ghi quyết định, lý do, người duyệt và thời điểm. Không triển khai thay đổi production chỉ vì đã có ticket hoặc đã được thảo luận trong cuộc họp.

## 11. Ưu tiên backlog sau go-live

Backlog thường chứa incident, defect, technical debt, training, data issue và enhancement. Không nên xếp tất cả bằng một tiêu chí duy nhất.

### 11.1. Các tiêu chí ưu tiên

- Severity/urgency và business impact.
- Rủi ro dữ liệu, tài chính, an toàn và tuân thủ.
- Số người dùng/quy trình/site bị ảnh hưởng.
- Mức độ lặp lại và khả năng workaround.
- Lợi ích kỳ vọng và thời gian đạt lợi ích.
- Effort, cost và phụ thuộc.
- Rủi ro trì hoãn.
- Khả năng thực hiện trong maintenance/release window.

### 11.2. Nhóm backlog

| Nhóm | Cách quản lý |
| --- | --- |
| Critical incident | Ưu tiên khôi phục ngay theo incident process |
| High defect | Kế hoạch sửa theo warranty/defect governance |
| Data integrity | Kiểm soát owner, audit và reconciliation |
| Training/support | Lịch coaching và knowledge improvement |
| Problem/corrective action | Điều tra và phòng ngừa tái diễn |
| Technical debt | Đánh giá risk/cost và đưa vào roadmap |
| Enhancement/scope expansion | Business case và change approval |

### 11.3. Tránh backlog làm méo mục tiêu ổn định

Không đưa một enhancement mới vào giữa stabilization nếu chưa đánh giá tác động tới nguồn lực và rủi ro. Nếu thay đổi là cần thiết để khôi phục kiểm soát hoặc đáp ứng yêu cầu đã cam kết, phân loại theo defect/corrective change và ghi căn cứ rõ.

## 12. Benefits realization và phạm vi mở rộng

### 12.1. Phân biệt đầu ra và lợi ích

- Output: module, report, workflow hoặc interface được triển khai.
- Outcome: hành vi/quy trình thay đổi, ví dụ giảm nhập liệu thủ công.
- Benefit: kết quả có giá trị đo được, ví dụ giảm cycle time hoặc giảm chi phí xử lý.

Thêm chức năng không tự động tạo ra lợi ích. Cần có người dùng áp dụng, dữ liệu đúng, quy trình được thực thi và baseline để so sánh.

### 12.2. Benefit owner

Mỗi lợi ích cần:

- Benefit statement.
- Baseline và target.
- Công thức đo, nguồn dữ liệu và kỳ đo.
- Owner chịu trách nhiệm hiện thực hóa.
- Các điều kiện phụ thuộc.
- Ngày xem xét và cách báo cáo.

### 12.3. Không mở rộng để né vấn đề adoption

Nếu người dùng chưa dùng đúng quy trình hiện tại, thêm dashboard hoặc automation có thể chỉ làm phức tạp hơn. Trước khi mở rộng, xác định liệu lợi ích mong muốn có thể đạt bằng đào tạo, sửa defect, làm sạch dữ liệu hoặc cải tiến cách sử dụng năng lực sẵn có không.

### 12.4. Theo dõi lợi ích theo giai đoạn

Có thể đặt mốc:

- Baseline trước go-live.
- Đo trong stabilization.
- Đo sau khi quy trình ổn định.
- Đánh giá sau release enhancement.
- Xác nhận lợi ích thực tế và cập nhật business case.

Tách hiệu quả của hệ thống gốc khỏi hiệu quả của phạm vi mới để biết thay đổi nào tạo ra kết quả.

## 13. Chỉ số ổn định và chỉ số mở rộng

### 13.1. Stability KPIs

| Chỉ số | Ý nghĩa |
| --- | --- |
| Availability | Khả năng truy cập dịch vụ theo định nghĩa |
| Incident volume/severity | Số lượng và mức độ sự cố |
| Mean time to restore | Thời gian khôi phục |
| Defect leakage | Lỗi phát hiện sau go-live |
| Reopen/repeat rate | Ticket mở lại hoặc lặp cùng nguyên nhân |
| Reconciliation variance | Chênh lệch dữ liệu/số dư |
| Interface backlog/age | Tình trạng tích hợp |
| Batch success | Tác vụ nền hoàn tất đúng |
| Process completion | Tỷ lệ quy trình trọng yếu hoàn tất |
| Support readiness | Khả năng BAU tiếp nhận và xử lý |

### 13.2. Scope/change KPIs

- Số change request được đề xuất/phê duyệt/hoãn/từ chối.
- Lead time từ đề xuất đến quyết định.
- Effort/cost variance so với business case.
- Tỷ lệ release thành công và defect sau release.
- Mức sử dụng năng lực mới.
- Adoption của nhóm người dùng mục tiêu.
- Benefit realized so với target.

### 13.3. Benefits KPIs

Ví dụ:

\[
\text{Cycle Time Improvement}
= \frac{\text{Baseline Cycle Time} - \text{Current Cycle Time}}
{\text{Baseline Cycle Time}} \times 100\%
\]

\[
\text{Automation Rate}
= \frac{\text{Eligible Transactions Processed Automatically}}
{\text{Total Eligible Transactions}} \times 100\%
\]

Định nghĩa phạm vi mẫu số, kỳ đo, ngoại lệ và nguồn dữ liệu trước khi so sánh. Không tuyên bố lợi ích chỉ dựa trên số lượng tính năng đã phát hành.

## 14. Quyết định tiếp tục ổn định hay mở rộng

### 14.1. Ma trận quyết định

| Tình huống | Hướng xử lý chính | Điều kiện |
| --- | --- | --- |
| Quy trình đã duyệt không chạy đúng | Stabilization/defect | Có baseline và expected result |
| Dịch vụ gián đoạn | Incident recovery | Theo severity và service impact |
| Dữ liệu sai do migration | Data/defect remediation | Có source of truth và audit |
| Người dùng chưa biết thao tác | Training/adoption | Chức năng đáp ứng baseline |
| Tham số cần điều chỉnh trong giới hạn đã duyệt | Controlled optimization | Impact test và approval |
| Thêm site/module/interface | Scope expansion | Business case và change approval |
| Thêm báo cáo ngoài specification | Enhancement | Owner, benefit và release plan |
| Chưa rõ baseline | Classification pending | Xác minh hồ sơ và owner quyết định |

### 14.2. Câu hỏi trước khi đưa vào roadmap

1. Hệ thống hiện tại đã ổn định ở quy trình liên quan chưa?
2. Vấn đề có phải defect hoặc dữ liệu sai cần khắc phục trước?
3. Năng lực hiện tại đã được người dùng áp dụng đúng chưa?
4. Đề xuất mới giải quyết vấn đề nào và cho nhóm nào?
5. Có baseline/target để đo lợi ích không?
6. Có ảnh hưởng kiểm soát, dữ liệu, tích hợp và bảo mật không?
7. Có đủ capacity để vừa vận hành vừa phát triển không?
8. Ai chịu trách nhiệm benefit realization sau release?

### 14.3. Nguyên tắc ưu tiên

Các rủi ro về tính đúng đắn dữ liệu, tài chính, bảo mật và quy trình trọng yếu cần được xử lý trước các enhancement tùy chọn. Khi stabilization chưa đạt exit criteria, mọi mở rộng phải chứng minh không làm suy giảm năng lực khôi phục và vận hành; nếu không, nên hoãn.

## 15. Release và kiểm thử cho phạm vi mở rộng

Được phê duyệt không có nghĩa là được đưa thẳng vào production. Thay đổi cần đi qua vòng đời delivery phù hợp.

### 15.1. Các bước tối thiểu

- Làm rõ requirement và acceptance criteria.
- Cập nhật solution design và impact assessment.
- Xác định data migration/conversion nếu có.
- Thiết kế role, SoD và audit.
- Cập nhật integration/reporting.
- Lập SIT/UAT/regression/security/performance test.
- Xác nhận training, support và operational readiness.
- Lập release/cutover/rollback plan.
- Truyền thông và đo benefit sau release.

### 15.2. Không trộn release với incident fix

Một defect khẩn cấp có thể cần hotfix theo quy trình khẩn cấp, nhưng vẫn cần đánh giá rủi ro, test tối thiểu, approval và bằng chứng. Enhancement thông thường nên được lập kế hoạch release riêng để không đưa thêm thay đổi không liên quan vào đợt khắc phục.

### 15.3. Đo sau release

Kiểm tra cả acceptance criteria lẫn adoption/benefit. Nếu chức năng đã triển khai nhưng người dùng không sử dụng, cần tìm nguyên nhân và hành động adoption; không tuyên bố lợi ích đã đạt chỉ vì release đóng thành công.

## 16. Vai trò và trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Service owner | Chịu trách nhiệm sức khỏe dịch vụ và ưu tiên vận hành |
| Process owner | Xác nhận quy trình, baseline và tác động nghiệp vụ |
| Product owner/business sponsor | Đánh giá nhu cầu, lợi ích và ưu tiên thay đổi |
| Incident manager | Điều phối incident và khôi phục |
| Application/functional support | Phân tích defect, cấu hình và hỗ trợ module |
| Data owner/steward | Xác nhận nguồn dữ liệu, sửa dữ liệu và chất lượng |
| Change authority/CCB | Phê duyệt thay đổi theo governance |
| Release manager | Lập lịch, kiểm thử và triển khai release |
| Benefit owner | Đo và hiện thực hóa lợi ích |
| Finance/controller | Xác nhận lợi ích tài chính và kiểm soát |

### 16.1. RACI tham khảo

| Hoạt động | Service Owner | Process Owner | Incident Manager | Product/Business Owner | Change Authority | Benefit Owner |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Stabilization plan | A | R | R | C | I | C |
| Incident recovery | C | C | A/R | I | I | I |
| Defect acceptance/priority | A | R | C | C | I | I |
| Data correction approval | C | A/R | C | I | I | I |
| Scope classification | R | R | C | A | C | C |
| Change business case | C | C | I | A/R | C | R |
| Change approval | C | C | I | R | A | C |
| Release readiness | A | R | C | C | C | I |
| Benefit measurement | C | R | I | C | I | A/R |

RACI phải được điều chỉnh theo governance thực tế. Một người có thể kiêm vai trò ở tổ chức nhỏ nhưng xung đột kiểm soát và thẩm quyền phê duyệt vẫn phải được xử lý.

## 17. Truyền thông và quản lý kỳ vọng

### 17.1. Thông điệp cho người dùng

Giải thích:

- Vấn đề nào đang được xử lý để đạt đúng baseline.
- Yêu cầu nào đã được phân loại là thay đổi mới.
- Cách gửi ticket và cung cấp evidence.
- Thời gian/đầu mối hỗ trợ.
- Khi nào có quyết định về đề xuất mở rộng.
- Workaround nào được phép và thời hạn.

### 17.2. Thông điệp cho lãnh đạo

Báo cáo tách:

- Stability status và rủi ro vận hành.
- Defect/incident còn mở.
- Adoption và lợi ích đã đo được.
- Change request và business case.
- Capacity/cost/timeline cần quyết định.
- Rủi ro nếu mở rộng trước khi ổn định.

### 17.3. Phản hồi mẫu

“Đề xuất đã được ghi nhận và đang được đánh giá tác động. Nhóm sẽ thông báo quyết định sau khi process owner và change authority xác nhận ưu tiên, nguồn lực, rủi ro và kế hoạch release.”

Thông điệp này xác nhận đã tiếp nhận nhưng không tạo cam kết triển khai trước khi được phê duyệt.

## 18. Ví dụ thực hành: sau go-live quy trình Procure-to-Pay

### 18.1. Bối cảnh

Doanh nghiệp đã go-live P2P cho một pháp nhân và hai kho trong phạm vi được duyệt. Quy trình gồm tạo PO, phê duyệt, nhận hàng, ghi nhận invoice, three-way match và payment proposal. Trong tháng đầu, người dùng gửi các yêu cầu:

| Mã | Phản hồi/yêu cầu | Dữ kiện ban đầu |
| --- | --- | --- |
| RQ-01 | Invoice bị chặn dù PO, GR và invoice khớp theo quy tắc đã duyệt | Một số chứng từ không thể tiếp tục |
| RQ-02 | Nhân viên kho chưa biết xử lý partial receipt | Quy trình và chức năng đã có trong UAT |
| RQ-03 | Muốn thêm kho thứ ba vào ERP | Kho chưa nằm trong rollout baseline |
| RQ-04 | Muốn dashboard mới theo dõi chiết khấu nhà cung cấp | Báo cáo này chưa có trong specification |
| RQ-05 | Một số supplier master thiếu payment term sau migration | Dữ liệu nguồn có giá trị nhưng target thiếu |
| RQ-06 | Muốn rút ngắn thời gian batch trong giới hạn cửa sổ đã duyệt | Cần kiểm tra hiệu năng và tác động phụ thuộc |

### 18.2. Nhiệm vụ

1. Phân loại từng yêu cầu thành incident, defect, data correction, training, optimization hoặc scope expansion.
2. Xác định evidence cần thu thập để phân biệt RQ-01 là defect hay dữ liệu/chính sách.
3. Xác định owner và cách xử lý RQ-02.
4. Lập impact assessment cho RQ-03 và RQ-04.
5. Xác định cách sửa RQ-05 có audit trail và kiểm tra độc lập.
6. Xác định điều kiện kỹ thuật/nghiệp vụ trước khi thực hiện RQ-06.
7. Đề xuất thứ tự ưu tiên nếu stabilization chưa đạt exit criteria.
8. Đề xuất chỉ số để biết P2P đã ổn định và lợi ích đã được hiện thực hóa.

### 18.3. Gợi ý tự đối chiếu

| Mã | Phân loại ban đầu | Hướng xử lý |
| --- | --- | --- |
| RQ-01 | Defect hoặc data/process issue cần xác minh | So expected/actual với rule, mapping, tax/price và evidence UAT; không mặc định enhancement |
| RQ-02 | Training/support | Coaching tại kho, job aid và xác nhận thực hành |
| RQ-03 | Scope expansion | Business case, master/location setup, role, integration, data và rollout plan |
| RQ-04 | Enhancement/scope expansion | Xác định benefit owner, định nghĩa KPI, nguồn dữ liệu, effort và approval |
| RQ-05 | Data correction; có thể liên quan migration defect | Xác minh source of truth, sửa qua ứng dụng, audit và kiểm tra payment terms |
| RQ-06 | Optimization có kiểm soát | Benchmark, dependency review, test và change approval nếu tác động production |

Không gộp các yêu cầu thành một gói “cải tiến P2P”. Mỗi yêu cầu có baseline, owner, rủi ro và quyết định riêng.

## 19. Tự đánh giá trạng thái ổn định trước khi mở rộng

Với tình huống trên, trước khi ưu tiên kho thứ ba hoặc dashboard mới, service owner và process owner cần xem:

- RQ-01 đã được phân loại và khắc phục chưa?
- Supplier payment terms có đúng và được kiểm tra không?
- Partial receipt đã được người dùng thực hiện đúng ở cả hai kho chưa?
- AP/GR/IR reconciliation có đạt không?
- Payment proposal và bank interface có ổn định không?
- Ticket lặp và backlog có xu hướng giảm bền vững không?
- Đội BAU có thể xử lý incident mà không phụ thuộc nhóm triển khai không?
- Có đủ capacity để vừa hỗ trợ hiện tại vừa triển khai thay đổi mới không?

Nếu các kiểm soát trọng yếu chưa đạt, ưu tiên khắc phục và củng cố vận hành. Yêu cầu mở rộng có thể được ghi nhận và đánh giá sơ bộ, nhưng quyết định release cần cân nhắc thời điểm phù hợp.

## 20. Bộ hồ sơ cần duy trì

| Hồ sơ | Mục đích |
| --- | --- |
| Baseline register | Xác định phạm vi và yêu cầu đã duyệt |
| Stabilization dashboard | Theo dõi incident, defect, dữ liệu và adoption |
| Defect register | Quản lý sai khác so với baseline |
| Service request/training log | Theo dõi hỗ trợ và năng lực người dùng |
| Data correction log | Truy vết sửa dữ liệu và approval |
| Known issue/problem register | Quản lý nguyên nhân nền và workaround |
| Change request register | Theo dõi đề xuất mở rộng và quyết định |
| Impact assessment | Ghi tác động nghiệp vụ/kỹ thuật/tuân thủ |
| Business case/benefit register | Theo dõi chi phí, target và lợi ích |
| Release calendar | Điều phối test, deployment và downtime |
| Risk/decision log | Ghi nhận rủi ro và quyết định |
| BAU handover pack | Xác nhận vận hành tiếp nhận |

Mỗi hồ sơ phải có owner, trạng thái, ngày cập nhật và liên kết tới evidence. Tránh duy trì nhiều bảng tính không đồng bộ làm mất nguồn dữ liệu chính.

## 21. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Coi mọi yêu cầu sau go-live là change request | Trì hoãn sửa lỗi thuộc baseline | So requirement và acceptance criteria |
| Coi mọi yêu cầu người dùng là defect | Phạm vi phình to, thiếu kiểm soát | Triage theo baseline và business case |
| Mở rộng khi quy trình chưa ổn định | Tăng rủi ro và backlog | Áp dụng stabilization exit criteria |
| Chỉ nhìn số ticket | Bỏ sót giao dịch ngoài ERP hoặc lỗi dữ liệu | Kết hợp adoption, reconciliation và process outcome |
| Sửa dữ liệu trực tiếp database | Mất audit và tạo sai lệch | Data correction workflow |
| Đổi nhãn defect thành enhancement | Né trách nhiệm sửa lỗi | Liên kết contract, requirement và warranty |
| Triển khai change qua ticket hỗ trợ | Không có test/approval đầy đủ | Change control và release management |
| Thêm báo cáo mà không có benefit owner | Không đo được giá trị | Benefit statement, baseline và target |
| Ưu tiên theo người đề nghị lớn tiếng | Nguồn lực lệch khỏi rủi ro trọng yếu | Scoring theo impact, risk và value |
| Đo lợi ích ngay sau release | Kết luận thiếu dữ liệu | Đo sau khi adoption và vận hành ổn định |
| Không cập nhật baseline | Không phân loại được yêu cầu mới | Baseline/change register có version |
| Không truyền thông quyết định | Người dùng kỳ vọng sai | Thông báo loại yêu cầu, owner và next step |

## 22. Checklist phân biệt stabilization và scope expansion

- [ ] Baseline phạm vi, requirement và acceptance criteria có thể tra cứu.
- [ ] Yêu cầu có mô tả vấn đề, người dùng, quy trình và tác động.
- [ ] Đã xác định dịch vụ có đang gián đoạn hay không.
- [ ] Expected result được so sánh với actual result.
- [ ] Incident/defect được tách khỏi training/data/access/process support.
- [ ] Data correction có source of truth, owner và audit trail.
- [ ] Optimization được kiểm tra tác động tới baseline và production.
- [ ] Scope expansion có business case, impact assessment và change request.
- [ ] Defect được đánh giá theo SOW/warranty và trách nhiệm nhà cung cấp.
- [ ] Stabilization exit criteria có owner và bằng chứng.
- [ ] Backlog được ưu tiên theo risk, impact, effort và value.
- [ ] Change có approval, test, release và rollback plan.
- [ ] Benefit owner, baseline, target và công thức đo được xác định.
- [ ] BAU có đủ năng lực hỗ trợ trước khi nhận thêm phạm vi.
- [ ] Quyết định Approve/Defer/Reject được ghi và truyền thông.

**Nguyên tắc cần nhớ:** ổn định hệ thống là chứng minh ERP đang vận hành đúng những gì đã được cam kết; mở rộng phạm vi là quyết định đầu tư thêm hoặc thay đổi năng lực sau khi đã đánh giá giá trị, chi phí và rủi ro. Luôn đối chiếu baseline trước khi phân loại, khôi phục và sửa lỗi trọng yếu trước khi ưu tiên enhancement, và chỉ triển khai phạm vi mới qua governance có business case, owner, kiểm thử và kế hoạch vận hành.
