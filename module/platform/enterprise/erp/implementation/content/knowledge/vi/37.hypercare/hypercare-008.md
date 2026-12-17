# Theo dõi KPI ổn định cùng danh sách vấn đề còn mở

## 1. Mục tiêu của Hypercare

Hypercare là giai đoạn hỗ trợ tăng cường ngay sau khi hệ thống ERP go-live. Trong giai đoạn này, nhóm dự án và đội vận hành theo dõi sát các quy trình trọng yếu, xử lý sự cố nhanh, hỗ trợ người dùng và xác nhận hệ thống hoạt động ổn định trong điều kiện giao dịch thật.

Go-live thành công không có nghĩa mọi vấn đề đã kết thúc. Sau khi người dùng bắt đầu xử lý giao dịch, có thể xuất hiện lỗi dữ liệu thực tế, quyền chưa phù hợp, queue tích tụ, batch chạy chậm, giao dịch bị treo, báo cáo chênh lệch hoặc người dùng chưa quen quy trình mới. Một số vấn đề chỉ xuất hiện khi khối lượng tăng hoặc khi nhiều bộ phận cùng vận hành.

Theo dõi Hypercare cần kết hợp hai nguồn thông tin:

- **KPI ổn định:** cho biết hệ thống và quy trình có đang vận hành trong giới hạn chấp nhận được không.
- **Danh sách vấn đề còn mở (open issue register):** cho biết từng vấn đề cụ thể là gì, ảnh hưởng tới ai, ai chịu trách nhiệm, khi nào cần xử lý và điều kiện nào để đóng.

KPI cho thấy xu hướng và phạm vi; issue register giúp điều phối hành động. Một chỉ số có thể cảnh báo vấn đề nhưng chưa chỉ ra nguyên nhân. Một issue riêng lẻ có thể nghiêm trọng dù KPI tổng thể vẫn tốt. Vì vậy, không dùng dashboard thay cho quản lý sự cố và không dùng số lượng ticket thấp để kết luận người dùng không gặp khó khăn.

Trong dịch vụ ERP_IMPLEMENTATION, Hypercare là cầu nối giữa cutover, go-live, hỗ trợ vận hành và chuyển giao sang support model thường lệ. Giai đoạn này phải có mục tiêu, thời hạn, người chịu trách nhiệm, cơ chế escalation và tiêu chí exit rõ ràng.

### Kết quả học tập

Sau bài học, người học có thể:

- Xây dựng KPI Hypercare theo hệ thống, quy trình, dữ liệu, tích hợp và người dùng.
- Thiết lập baseline, target, threshold và cửa sổ đo.
- Phân biệt incident, defect, service request, data issue và change request.
- Quản lý issue register có owner, severity, SLA, workaround và bằng chứng.
- Tổ chức war room, triage, escalation và báo cáo theo nhịp.
- Liên kết KPI với issue để tìm nguyên nhân và ưu tiên hành động.
- Đánh giá xu hướng ổn định và quyết định kết thúc Hypercare.

## 2. Hypercare khác gì với vận hành thường lệ?

| Nội dung | Hypercare | Vận hành thường lệ |
|---|---|---|
| Mục tiêu | Ổn định sau go-live, xử lý nhanh vấn đề phát sinh | Duy trì dịch vụ theo SLA/support model |
| Nhân sự | Nhóm dự án, chuyên gia chức năng, kỹ thuật và key user tập trung | Service desk, application support, operations và process owner |
| Nhịp điều phối | War room, họp hằng ngày hoặc nhiều lần/ngày theo rủi ro | Theo lịch service review và incident process |
| Theo dõi | KPI go-live, backlog, giao dịch trọng yếu, cutover residue | KPI dịch vụ và vận hành dài hạn |
| Xử lý vấn đề | Có thể ưu tiên cao, huy động nhanh nhiều workstream | Theo phân tuyến, SLA và quy trình ITSM |
| Kết thúc | Khi đạt exit criteria và có bàn giao được chấp nhận | Duy trì liên tục |

Hypercare không phải một hệ thống ticket độc lập nếu doanh nghiệp đã có công cụ ITSM. Có thể dùng cùng công cụ nhưng cần phân loại, tag, dashboard và luồng điều phối riêng cho giai đoạn tăng cường.

## 3. Mục tiêu vận hành cần đo

Trước khi chọn KPI, xác định kết quả mà tổ chức cần bảo vệ:

- Người dùng có thể đăng nhập và thực hiện đúng công việc theo role.
- Giao dịch trọng yếu được tạo, phê duyệt, ghi nhận và xử lý đúng.
- Dữ liệu và số dư tiếp tục được đối chiếu.
- Interface, job và queue hoàn thành trong thời gian yêu cầu.
- Không có giao dịch trùng, mất hoặc treo không được phát hiện.
- Các lỗi Critical/High được phản hồi và xử lý theo thời hạn.
- Người dùng biết kênh hỗ trợ và có thể tiếp tục công việc.
- Các workaround được kiểm soát, có owner và thời hạn.
- Đội vận hành nhận đủ tài liệu, quyền, runbook và kiến thức.

Một mục tiêu tốt có thể được chuyển thành KPI định lượng hoặc điều kiện kiểm soát có thể xác minh. Không nên đặt KPI chỉ vì công cụ có sẵn dữ liệu; chỉ số phải giúp đưa ra quyết định hoặc hành động.

## 4. Thiết kế bộ KPI Hypercare

### 4.1. Các nhóm KPI

| Nhóm | Câu hỏi | Ví dụ KPI |
|---|---|---|
| Availability/performance | Hệ thống có sẵn sàng và đáp ứng đủ nhanh không? | Availability, response time, error rate |
| Transaction/process | Giao dịch có đi hết quy trình không? | Posting success, order cycle time, invoice backlog |
| Data integrity | Dữ liệu có đúng, đủ và không trùng không? | Reconciliation variance, duplicate count, rejected records |
| Integration/batch | Dữ liệu có trao đổi và xử lý đúng hạn không? | Interface success, queue age, batch completion |
| Security/control | Quyền và kiểm soát có hoạt động không? | Access failure, SoD exception, emergency access overdue |
| User adoption/support | Người dùng có sử dụng và nhận hỗ trợ hiệu quả không? | Active users, ticket rate, first response, resolution time |
| Business outcome | Hoạt động kinh doanh có duy trì được không? | Shipments, receipts, invoices, payments processed |

### 4.2. Chọn KPI có mục đích

Với mỗi KPI, trả lời:

- Chỉ số này bảo vệ mục tiêu hoặc rủi ro nào?
- Ai là người sử dụng kết quả?
- Hành động nào sẽ được kích hoạt khi vượt ngưỡng?
- Nguồn dữ liệu và cách tính có đáng tin không?
- Có thể phân tích theo pháp nhân, module, process hoặc role không?
- Có nguy cơ tạo hành vi tối ưu sai (gaming) không?

Ví dụ, giảm số ticket không phải lúc nào cũng tốt nếu người dùng ngừng báo lỗi hoặc chuyển sang xử lý ngoài hệ thống. Cần kết hợp ticket với transaction volume, error rate và khảo sát người dùng.

## 5. Định nghĩa KPI và quản lý baseline

### 5.1. Mẫu định nghĩa KPI

| Trường | Nội dung |
|---|---|
| KPI ID/name | Mã và tên chỉ số |
| Objective/risk | Mục tiêu hoặc rủi ro được kiểm soát |
| Formula | Công thức và quy tắc tính |
| Unit | %, số lượng, phút, giờ, VND… |
| Scope | Hệ thống, module, pháp nhân, site, process |
| Data source | Log, ITSM, ERP report, monitoring, reconciliation |
| Frequency | Real-time, hourly, daily, weekly |
| Baseline | Mức trước go-live hoặc mốc tham chiếu đã duyệt |
| Target | Mức cần đạt |
| Warning threshold | Ngưỡng cảnh báo sớm |
| Critical threshold | Ngưỡng cần escalation |
| Owner | Người chịu trách nhiệm |
| Action | Hành động khi vượt ngưỡng |

### 5.2. Baseline

Baseline giúp so sánh trạng thái sau go-live với mức tham chiếu. Có thể dùng:

- Số liệu từ hệ thống cũ trong giai đoạn tương đương.
- Kết quả UAT/performance test.
- SLA hoặc KPI vận hành đã được phê duyệt.
- Mục tiêu kinh doanh và mức xử lý tối thiểu cần duy trì.

Phải ghi rõ khác biệt giữa hệ thống cũ và mới. Ví dụ, số lượng ticket có thể tăng trong tuần đầu do người dùng báo lỗi qua kênh chính thức thay vì trao đổi riêng. Không kết luận chất lượng giảm chỉ từ một chỉ số chưa được chuẩn hóa.

### 5.3. Target và threshold

- **Target:** mức mong muốn hoặc cam kết.
- **Warning:** tín hiệu sớm cần theo dõi và phân tích.
- **Critical:** mức kích hoạt escalation hoặc hành động khẩn.
- **Exit threshold:** điều kiện cần duy trì trong một khoảng thời gian trước khi kết thúc Hypercare.

Không lấy một con số chung cho mọi doanh nghiệp. Target phải do process owner/service owner thống nhất theo khối lượng, mức rủi ro, SLA và năng lực hỗ trợ.

## 6. KPI availability và hiệu năng

### 6.1. Availability

Availability phản ánh thời gian dịch vụ sẵn sàng theo định nghĩa đã thống nhất:

\[
Availability(\%) =
\frac{Thời\ gian\ dịch\ vụ\ sẵn\ sàng}
{Thời\ gian\ dịch\ vụ\ được\ cam\ kết}
\times 100
\]

Phải thống nhất cách tính planned maintenance, outage từng module và thời gian người dùng không thể thực hiện công việc. Một hệ thống có trang chủ hoạt động nhưng không thể post invoice hoặc tạo delivery không nên được coi là hoàn toàn sẵn sàng cho quy trình đó.

### 6.2. Response time

Theo dõi thời gian phản hồi theo thao tác quan trọng, không chỉ lấy trung bình toàn hệ thống. Nên xem median và percentile (ví dụ P95) để nhận diện nhóm người dùng thường xuyên bị chậm. Phân tích theo module, site, giờ cao điểm và loại giao dịch.

### 6.3. Error rate

Theo dõi lỗi ứng dụng, timeout, failed request và lỗi nghiệp vụ. Cần phân biệt:

- Lỗi kỹ thuật: service unavailable, timeout, database failure.
- Lỗi nghiệp vụ hợp lệ: validation từ chối do dữ liệu sai.
- Lỗi cấu hình: workflow, tax, account determination hoặc authorization sai.
- Lỗi người dùng: thao tác không đúng hướng dẫn.

Không gộp mọi validation rejection vào error rate kỹ thuật; điều đó có thể làm chỉ số sai lệch và dẫn đến hành động không phù hợp.

## 7. KPI giao dịch và quy trình nghiệp vụ

### 7.1. Transaction success rate

Một cách tính tham khảo:

\[
Success\ Rate(\%) =
\frac{Giao\ dịch\ hoàn\ tất\ đúng}
{Giao\ dịch\ đủ\ điều\ kiện\ xử\ lý}
\times 100
\]

Phải xác định rõ “hoàn tất đúng”: đã post, đã được xác nhận ở hệ thống đích hay đã qua tất cả bước nghiệp vụ. Không tính message technical ACK là giao dịch nghiệp vụ thành công.

### 7.2. KPI theo quy trình

| Quy trình | KPI theo dõi | Phân tích kèm theo |
|---|---|---|
| P2P | PR/PO tạo và duyệt, GR, invoice matched, payment processed | Invoice block, duplicate, GR/IR aging |
| O2C | Sales order, delivery, billing, cash application | Credit block, partial delivery, unapplied cash |
| Inventory | Movement success, stock accuracy, pick/ship completion | Negative stock, blocked stock, movement retry |
| R2R | Journal posted, reconciliation completion, close task completion | Unbalanced journal, suspense, open period-end item |
| Master data | Request turnaround, approved change, rejected record | Duplicate, missing field, change backlog |
| Production | Production order completion, material issue, confirmation | Shortage, failed backflush, variance |

### 7.3. Cycle time và backlog

Cycle time đo thời gian từ sự kiện bắt đầu đến sự kiện kết thúc. Backlog đo lượng công việc chưa hoàn tất tại một thời điểm. Cần phân tích cả tuổi backlog, mức ưu tiên và nguyên nhân; số lượng tồn thấp nhưng có một giao dịch Critical quá hạn vẫn có thể là rủi ro lớn.

## 8. KPI chất lượng dữ liệu và đối soát

### 8.1. Reconciliation variance

Theo dõi chênh lệch giữa các nguồn có liên quan:

- Subledger và GL.
- ERP và WMS.
- AP/AR và bank statement.
- Inventory quantity và valuation.
- Source/target trong các giao dịch chuyển đổi còn tiếp diễn.
- Báo cáo quản trị và chứng từ nguồn.

Một công thức đơn giản có thể là:

\[
Variance = Target\ Value - Source\ Value
\]

Nhưng chỉ số tổng không đủ. Cần kiểm tra theo khóa, partner, document, account, currency, plant và stock type. Chênh lệch tổng bằng 0 có thể che giấu hai dòng bị hoán đổi hoặc sai lệch bù trừ.

### 8.2. Data quality KPI

- Tỷ lệ bản ghi thiếu trường bắt buộc.
- Số duplicate master hoặc duplicate transaction.
- Số rejected records và tuổi tồn.
- Tỷ lệ mapping exception.
- Tỷ lệ đối soát đúng theo từng chiều.
- Số khoản mở sai đối tác hoặc sai hạn thanh toán.

### 8.3. Ngưỡng đối soát

Với các số dư tài chính hoặc khóa định danh trọng yếu, ngưỡng có thể phải bằng 0 theo chính sách. Không tự đặt tolerance chỉ để làm dashboard xanh. Nếu doanh nghiệp cho phép chênh lệch do rounding hoặc timing, phải có quy tắc, owner, hạn xử lý và cách phân biệt với lỗi mapping.

## 9. KPI tích hợp, batch và queue

### 9.1. Interface success

Đo tỷ lệ message được xử lý nghiệp vụ thành công trên tổng message đủ điều kiện. Phải tách technical delivery, business acceptance và downstream posting. Theo dõi cả retry, duplicate, partial acceptance và rejected message.

### 9.2. Queue age và backlog

Theo dõi:

- Số message đang chờ.
- Tuổi message cũ nhất.
- Tốc độ vào/ra queue.
- Số lần retry.
- Dead-letter/rejected message.
- Tỷ lệ xử lý trong SLA.

Queue có thể không lớn nhưng một message cũ chứa giao dịch quan trọng vẫn cần escalation.

### 9.3. Batch/job completion

Theo dõi job có hoàn tất đúng lịch, đúng trạng thái, đúng số dòng và không tạo dữ liệu trùng khi rerun. Một job báo Completed nhưng có nhiều rejected records chưa được giải thích không phải là thành công nghiệp vụ.

## 10. KPI bảo mật và kiểm soát

Theo dõi các dấu hiệu:

- Access denied tăng bất thường theo role hoặc pháp nhân.
- User có quyền vượt scope.
- Self-approval hoặc SoD conflict.
- Emergency access chưa thu hồi đúng hạn.
- Delegation hết hiệu lực nhưng vẫn được sử dụng.
- Tài khoản service có quyền vượt nhu cầu.
- Thay đổi master data nhạy cảm chưa có phê duyệt.
- Audit log thiếu hoặc không truy vấn được.

Access denied có thể là tín hiệu người dùng chưa được cấp quyền đúng hoặc một nỗ lực truy cập không phù hợp. Cần phân tích theo ngữ cảnh; không tự động cấp thêm quyền chỉ để giảm số lỗi truy cập.

## 11. KPI hỗ trợ người dùng và mức độ tiếp nhận

### 11.1. Ticket volume

Phân tích số ticket theo:

- Ngày/giờ và giai đoạn sau go-live.
- Module, process và legal entity.
- Severity và loại vấn đề.
- Role/persona và địa điểm.
- Lỗi mới, lỗi lặp lại và ticket reopen.

So sánh với transaction volume để hiểu tỷ lệ vấn đề trên khối lượng giao dịch.

### 11.2. Response và resolution

Theo dõi:

- First response time.
- Time to workaround.
- Time to restore service.
- Time to resolve.
- SLA attainment.
- Reopen rate.
- First contact resolution (nếu phù hợp).

Không đánh đồng thời gian phản hồi đầu tiên với thời gian giải quyết. Ticket được trả lời nhanh nhưng không có workaround vẫn có thể làm gián đoạn nghiệp vụ.

### 11.3. Adoption và training

Có thể theo dõi:

- Người dùng hoạt động theo role.
- Tỷ lệ hoàn thành nhiệm vụ qua ERP thay vì spreadsheet ngoài hệ thống.
- Tỷ lệ hoàn thành đào tạo và assessment.
- Tỷ lệ người dùng cần hỗ trợ lặp lại.
- Tỷ lệ giao dịch bị trả lại do thao tác.

Không dùng active login làm đại diện duy nhất cho adoption. Người dùng có thể đăng nhập nhưng không thực hiện được công việc.

## 12. Thiết kế dashboard Hypercare

### 12.1. Các lớp dashboard

1. **Executive view:** trạng thái tổng thể, hard gate, Critical/High issue, xu hướng và quyết định cần hỗ trợ.
2. **Process view:** KPI theo P2P, O2C, Inventory, R2R, Master Data và pháp nhân.
3. **Technical view:** availability, response, interface, queue, batch và infrastructure.
4. **Support view:** ticket, SLA, backlog, reopen và owner.
5. **Data/control view:** reconciliation, duplicate, rejected records, access và audit.

### 12.2. Thiết kế chỉ số dễ hành động

Mỗi biểu đồ cần thể hiện:

- Kỳ đo và timestamp cập nhật gần nhất.
- Target, warning và critical threshold.
- Phạm vi và mẫu số.
- Xu hướng theo ngày/giờ.
- Phân rã theo module, pháp nhân hoặc role.
- Owner và hành động nếu vượt ngưỡng.

Dashboard không nên chỉ có màu xanh/vàng/đỏ mà thiếu số tuyệt đối, phạm vi và nguồn dữ liệu. Cần hiển thị khi dữ liệu đo chưa cập nhật hoặc thiếu.

### 12.3. Tránh KPI gây hành vi sai

- Không thưởng theo số ticket đóng nếu ticket bị đóng sớm rồi mở lại.
- Không giảm error rate bằng cách loại các lỗi nghiệp vụ khỏi mẫu số mà không công bố.
- Không coi số giao dịch tăng là tốt nếu chất lượng và đối soát giảm.
- Không coi ít access denied là tốt nếu người dùng được cấp quyền quá rộng.
- Không coi queue bằng 0 là tốt nếu message bị drop hoặc không được ghi nhận.

## 13. Open issue register

### 13.1. Mục đích

Open issue register là danh sách có kiểm soát của các vấn đề chưa đóng trong Hypercare. Danh sách này giúp xác định tác động, ưu tiên, người xử lý, thời hạn, workaround và điều kiện đóng.

Nên dùng một nguồn dữ liệu có thẩm quyền (ITSM/project issue tracker) và dashboard có thể tổng hợp. Tránh quản lý nhiều spreadsheet độc lập không đồng bộ.

### 13.2. Trường thông tin bắt buộc

| Trường | Mô tả |
|---|---|
| Issue ID | Mã duy nhất |
| Created/updated | Thời điểm tạo và cập nhật |
| Summary | Mô tả ngắn, cụ thể |
| Type | Incident, defect, data issue, service request, change |
| Process/module | Quy trình và module |
| Legal entity/site | Pháp nhân, địa điểm, kho hoặc phạm vi |
| Severity/priority | Mức ảnh hưởng và thứ tự xử lý |
| Business impact | Công việc, người dùng, giá trị và thời gian bị ảnh hưởng |
| Evidence | Transaction ID, screenshot, log, report |
| Owner | Người chịu trách nhiệm chính |
| Resolver group | Nhóm hỗ trợ |
| SLA/target date | Hạn phản hồi, workaround và resolution |
| Workaround | Cách làm tạm được phê duyệt |
| Root cause | Nguyên nhân đã xác định hoặc trạng thái điều tra |
| Status | New, Assigned, In Progress, Pending, Resolved, Closed… |
| Dependency | Issue, vendor hoặc team liên quan |
| Closure evidence | Bằng chứng và người xác nhận đóng |

### 13.3. Mô tả issue tốt

Một issue cần mô tả:

- Ai gặp vấn đề và ở pháp nhân/role nào?
- Họ đang thực hiện nhiệm vụ gì?
- Điều gì đã xảy ra và expected result là gì?
- Có bao nhiêu giao dịch/người dùng bị ảnh hưởng?
- Có tác động tài chính, dữ liệu, tuân thủ hoặc vận hành không?
- Có workaround an toàn không?
- Bằng chứng và cách tái hiện?

Tránh ghi “ERP lỗi”, “không chạy được” hoặc “user không biết dùng” mà không có bước và dữ liệu.

## 14. Phân loại issue và luồng xử lý

| Loại | Định nghĩa | Ví dụ |
|---|---|---|
| Incident | Gián đoạn hoặc suy giảm dịch vụ | Không thể post invoice |
| Defect | Hành vi hệ thống khác yêu cầu đã duyệt | Workflow bỏ qua approver |
| Data issue | Dữ liệu sai, thiếu, trùng hoặc mapping lỗi | AR gắn sai customer |
| Service request | Yêu cầu hỗ trợ/cấp phát theo quy trình | Cấp role đã được phê duyệt |
| Change request | Đề nghị thay đổi phạm vi hoặc thiết kế | Thêm bước approval mới |
| How-to/training | Người dùng cần hướng dẫn | Không biết xử lý partial receipt |
| Problem | Nguyên nhân gốc của một hoặc nhiều incident | Batch job thường xuyên deadlock |

Một incident có thể liên kết với defect hoặc problem. Không biến mọi yêu cầu thay đổi thành defect để được ưu tiên cao hơn. Việc phân loại đúng giúp chọn quy trình xử lý và người phê duyệt phù hợp.

## 15. Severity, priority và SLA

### 15.1. Severity

Severity phản ánh mức độ hậu quả:

| Mức | Mô tả tham khảo | Ví dụ |
|---|---|---|
| Critical | Dừng quy trình trọng yếu, sai dữ liệu tài chính nghiêm trọng, rủi ro thanh toán/gian lận hoặc bảo mật lớn | Payment trùng, sai đối tượng công nợ diện rộng |
| High | Một quy trình chính hoặc nhóm người dùng lớn bị ảnh hưởng, workaround hạn chế | Không thể nhận hàng ở một site lớn |
| Medium | Chức năng bị ảnh hưởng nhưng có workaround kiểm soát | Một báo cáo phụ chậm |
| Low | Ảnh hưởng nhỏ, không làm sai giao dịch hoặc kiểm soát | Nhãn hiển thị không đúng |

### 15.2. Priority

Priority xác định thứ tự xử lý dựa trên severity, số người/quy trình bị ảnh hưởng, thời điểm, dependency và khả năng workaround. Một issue có severity cao nhưng đã được cô lập vẫn cần theo dõi; một issue Medium có thể được nâng ưu tiên nếu đang chặn cut-off hoặc close.

### 15.3. SLA

SLA cần phân biệt:

- Thời gian acknowledge/first response.
- Thời gian phân loại và giao owner.
- Thời gian cung cấp workaround.
- Thời gian restore dịch vụ.
- Thời gian resolution cuối.
- Thời gian cập nhật trạng thái cho người dùng.

Ngưỡng cụ thể phải lấy từ SLA/support model được phê duyệt. Không tự đặt thời hạn chung cho mọi severity và mọi pháp nhân.

## 16. Vòng đời issue và tiêu chí đóng

### 16.1. Trạng thái tham khảo

New → Triaged → Assigned → In Progress → Pending → Resolved → Closed.

Các trạng thái có thể được tùy biến theo công cụ. Pending phải có lý do và ngày xem lại; không để issue nằm Pending vô thời hạn.

### 16.2. Điều kiện Resolved

- Fix hoặc workaround đã được triển khai.
- Kết quả thực tế đã được kiểm tra.
- Có evidence và build/configuration reference.
- Người báo lỗi hoặc process owner xác nhận nếu ảnh hưởng nghiệp vụ.
- Issue liên quan đã được cập nhật.

### 16.3. Điều kiện Closed

- Không còn hành động cần thiết trong issue.
- Root cause/next action được ghi nhận khi cần.
- Knowledge article hoặc hướng dẫn đã cập nhật nếu phù hợp.
- Owner xác nhận và thông tin tới người bị ảnh hưởng.

Resolved và Closed có thể là hai trạng thái riêng. Không đóng issue chỉ vì đã giao cho vendor hoặc vì workaround đã gửi mà chưa xác nhận người dùng có thể tiếp tục công việc.

### 16.4. Reopen

Mở lại khi:

- Lỗi tái diễn.
- Workaround không còn hiệu lực.
- Fix gây regression.
- Bằng chứng đóng không đầy đủ.
- Phạm vi ảnh hưởng rộng hơn dự kiến.

Reopen rate là một KPI hữu ích để nhận diện việc đóng issue quá sớm.

## 17. Tổ chức war room và nhịp điều phối

### 17.1. War room

War room là cơ chế điều phối tập trung trong Hypercare. Có thể là cuộc họp trực tiếp, trực tuyến hoặc kênh vận hành chung. Mục tiêu là xử lý blocker, phối hợp liên nhóm và đưa ra quyết định đúng thời điểm.

### 17.2. Nhịp họp tham khảo

- **Daily readiness/operations review:** KPI hôm trước, sự cố mới, backlog và kế hoạch trong ngày.
- **Triage nhiều lần trong ngày:** tập trung Critical/High, owner, dependency và escalation.
- **Executive checkpoint:** rủi ro, hard gate, quyết định cần sponsor/Steering.
- **Shift handover:** vấn đề đang mở, workaround, người trực, mốc kế tiếp và cảnh báo.
- **Weekly service review:** xu hướng, problem management, training, knowledge và exit readiness.

Tần suất cần giảm dần khi ổn định; không duy trì họp dày chỉ vì thói quen nếu không còn giá trị điều phối.

### 17.3. Agenda triage

1. Issue Critical mới và tình trạng dịch vụ.
2. Issue quá SLA hoặc có nguy cơ quá hạn.
3. Vấn đề lặp lại và nguyên nhân gốc.
4. Issue bị Blocked/Pending do dependency.
5. Workaround đang được sử dụng và rủi ro.
6. Quyết định cần process owner/security/finance/Steering.
7. Owner, next action và due time.

### 17.4. Shift handover

Handover phải ghi issue ID, trạng thái, tác động, workaround, log/evidence, owner hiện tại, người nhận, hạn và điều kiện escalation. Không chỉ nói miệng “đang xử lý”.

## 18. Escalation và quản lý vấn đề lặp lại

### 18.1. Escalation triggers

- Critical incident hoặc tác động tài chính/an toàn dữ liệu lớn.
- SLA bị vi phạm hoặc có nguy cơ vi phạm.
- Không có owner hoặc dependency không phản hồi.
- Một lỗi ảnh hưởng nhiều pháp nhân/module.
- Workaround làm suy yếu kiểm soát.
- Issue tái diễn nhiều lần.
- Có nguy cơ bỏ lỡ cut-off, payment run, shipment hoặc period close.
- Không thể xác định trạng thái giao dịch hoặc khả năng phục hồi.

### 18.2. Problem management

Khi nhiều incident cùng nguyên nhân, tạo problem record:

1. Nhóm các incident liên quan.
2. Thu thập timeline, log và điều kiện tái hiện.
3. Phân tích root cause.
4. Xác định workaround và risk.
5. Tạo corrective action/change.
6. Retest và regression.
7. Theo dõi recurrence sau fix.

Không chỉ đóng từng ticket riêng lẻ nếu nguyên nhân gốc vẫn tồn tại.

### 18.3. Workaround control

Workaround phải:

- Được process owner và control owner chấp thuận khi có tác động kiểm soát.
- Có hướng dẫn và giới hạn rõ.
- Có log giao dịch thực hiện theo workaround.
- Có owner và thời hạn hết hiệu lực.
- Có bước đối chiếu sau khi hệ thống phục hồi.
- Không yêu cầu người dùng chia sẻ tài khoản hoặc bỏ qua phê duyệt.

## 19. Liên kết KPI với open issue register

KPI và issue phải có liên kết hai chiều:

- KPI vượt ngưỡng tạo cảnh báo hoặc issue điều tra.
- Issue có thể giải thích một thay đổi KPI.
- Một issue có thể tác động nhiều KPI.
- Một KPI có thể phản ánh nhiều issue.
- Sau khi fix, theo dõi KPI để xác nhận tác động và recurrence.

Ví dụ queue age tăng có thể liên quan tới interface timeout, mapping error hoặc target system chậm. Không kết luận nguyên nhân chỉ từ KPI; tạo issue điều tra, liên kết message ID và phân công integration owner.

Dashboard nên có drill-down từ KPI tới issue và từ issue tới bằng chứng. Nếu nguồn dữ liệu chưa đủ, hiển thị “chưa có dữ liệu” thay vì mặc định bằng 0.

## 20. Báo cáo Hypercare

### 20.1. Báo cáo ngày

Nội dung nên gồm:

- Trạng thái dịch vụ và quy trình trọng yếu.
- KPI hiện tại, baseline, target và threshold.
- Issue mới, issue đóng, issue quá hạn.
- Critical/High issue và tác động.
- Reconciliation và giao dịch chưa xử lý.
- Interface/job/queue và backlog.
- Rủi ro, workaround và dependency.
- Quyết định cần đưa ra.
- Kế hoạch 24 giờ tiếp theo.

### 20.2. Báo cáo điều hành

Executive view cần trả lời:

- Có thể tiếp tục vận hành an toàn không?
- Có hard gate hoặc rủi ro Critical nào đang mở không?
- Quy trình/pháp nhân nào bị ảnh hưởng?
- Backlog có tăng hay giảm?
- Issue nào cần quyết định hoặc nguồn lực cấp cao?
- Điều kiện nào chưa đạt để kết thúc Hypercare?

### 20.3. Xu hướng

Theo dõi ít nhất theo ngày/tuần:

- Số issue mới so với số issue đóng.
- Backlog theo severity và tuổi.
- SLA attainment và reopen rate.
- KPI giao dịch và reconciliation.
- Interface queue age và batch completion.
- Ticket theo role/module.

Một backlog giảm có thể do xử lý hiệu quả, nhưng cũng có thể do ngừng ghi nhận hoặc đóng ticket sớm. Cần so sánh với volume giao dịch và chất lượng nghiệp vụ.

## 21. Exit criteria và chuyển giao sang vận hành thường lệ

### 21.1. Điều kiện kết thúc Hypercare

Không nên kết thúc chỉ vì hết số ngày dự kiến. Cần xác nhận:

- Availability/performance đạt mục tiêu trong một khoảng thời gian ổn định.
- Các quy trình trọng yếu hoàn thành giao dịch với tỷ lệ và chất lượng chấp nhận được.
- Không còn Critical issue mở.
- High issue còn lại có workaround, owner, due date và risk acceptance phù hợp.
- Reconciliation trọng yếu đạt; không còn chênh lệch dữ liệu không giải thích.
- Interface, batch và queue ổn định, backlog trong ngưỡng.
- Quyền, audit và kiểm soát hoạt động.
- Người dùng hoàn thành công việc và nhu cầu hỗ trợ giảm theo xu hướng.
- Operations nhận đủ runbook, knowledge, monitoring, access và vendor contact.
- Service owner chấp nhận bàn giao.

### 21.2. Chuyển giao issue còn mở

Mỗi issue chuyển sang vận hành phải có:

- Mô tả, tác động và severity.
- Owner và support group mới.
- SLA/target date.
- Workaround và hướng dẫn người dùng.
- Root cause hoặc trạng thái điều tra.
- Dependency/vendor.
- Evidence và lịch sử xử lý.
- Điều kiện đóng và người xác nhận.

Không chuyển một issue Critical sang backlog thường lệ nếu chưa có quyết định và kiểm soát đặc biệt được phê duyệt.

### 21.3. Bàn giao tri thức

- Runbook và SOP đã cập nhật.
- Knowledge article cho lỗi phổ biến.
- Monitoring/alert ownership.
- Lịch job và interface dependency.
- Quy trình backup/restore và disaster recovery.
- Access matrix và quy trình cấp quyền.
- Danh sách vendor/support contact.
- Lịch service review và KPI vận hành.

## 22. Mẫu biểu sử dụng trong Hypercare

### 22.1. Mẫu KPI definition

~~~text
KPI ID / NAME:
OBJECTIVE / RISK:
FORMULA:
UNIT:
SCOPE:
DATA SOURCE:
BASELINE:
TARGET:
WARNING THRESHOLD:
CRITICAL THRESHOLD:
MEASUREMENT WINDOW:
OWNER:
ACTION WHEN BREACHED:
~~~

### 22.2. Mẫu open issue record

~~~text
ISSUE ID:
CREATED / UPDATED:
TYPE:
SUMMARY:
PROCESS / MODULE / LEGAL ENTITY:
USER / ROLE / SITE:
BUSINESS IMPACT:
SEVERITY / PRIORITY:
EVIDENCE / TRANSACTION ID:
OWNER / RESOLVER GROUP:
SLA / TARGET DATE:
WORKAROUND:
ROOT CAUSE:
DEPENDENCIES:
STATUS:
NEXT ACTION / DUE TIME:
CLOSURE EVIDENCE / APPROVER:
~~~

### 22.3. Mẫu daily Hypercare report

~~~text
REPORT DATE / TIME:
SYSTEM / BUILD / SCOPE:
SERVICE STATUS:
CRITICAL / HIGH ISSUES:
KPI VS BASELINE / TARGET:
NEW / CLOSED / OVERDUE ISSUES:
RECONCILIATION STATUS:
INTERFACE / BATCH / QUEUE:
USER SUPPORT / TRAINING:
TOP RISKS / DEPENDENCIES:
DECISIONS REQUIRED:
NEXT 24-HOUR ACTIONS / OWNERS:
~~~

### 22.4. Mẫu Hypercare exit handover

~~~text
HYPERCARE PERIOD:
EXIT CRITERIA STATUS:
KPI STABILITY WINDOW:
OPEN ISSUES BY SEVERITY:
ACCEPTED RESIDUAL RISKS:
RECONCILIATION / DATA STATUS:
OPERATIONS READINESS:
RUNBOOK / KNOWLEDGE REFERENCES:
NEW ISSUE OWNERS:
SLA / SUPPORT MODEL:
SERVICE OWNER ACCEPTANCE:
HANDOVER DATE:
~~~

## 23. Bài tập vận dụng

### 23.1. Dữ kiện

Một dự án ERP đã go-live được 10 ngày cho hai pháp nhân. Trong ba ngày gần nhất:

- Availability đạt 99,8%, target đã phê duyệt là 99,5%.
- P95 response time tăng từ 2,5 giây lên 6,8 giây vào giờ cao điểm.
- Interface queue có 420 message đang chờ; message cũ nhất 3 giờ.
- Có 14 invoice bị payment block do mismatch; 3 invoice đã quá due date.
- Có 2 khoản AR bị nghi gắn sai customer; tổng AR vẫn khớp GL.
- 8 ticket Critical/High đang mở; 3 ticket quá SLA.
- 35 ticket How-to được tạo trong 2 ngày, chủ yếu từ Receiving clerk.
- Batch nightly hoàn tất nhưng có 27 rejected rows chưa được đối chiếu.
- Một workaround yêu cầu AP processor nhập thủ công payment reference đang được dùng nhưng chưa có control owner phê duyệt.

### 23.2. Yêu cầu

1. Xác định KPI nào đạt, KPI nào có cảnh báo và KPI nào cần thêm baseline/threshold.
2. Chọn các vấn đề cần triage ngay và giải thích severity.
3. Phân loại từng nhóm ticket/issue.
4. Đề xuất owner và hành động tiếp theo.
5. Xác định workaround nào phải tạm dừng hoặc xin phê duyệt.
6. Nêu bằng chứng cần thu thập cho 2 khoản AR nghi gắn sai customer.
7. Đề xuất nội dung báo cáo điều hành trong ngày.
8. Xác định điều kiện chưa đạt để kết thúc Hypercare.

### 23.3. Gợi ý tự đối chiếu

- Availability đang vượt target, nhưng không chứng minh quy trình ổn định vì P95 response, queue age, invoice block và rejected rows đều có dấu hiệu bất thường.
- Hai khoản AR nghi sai customer là vấn đề data integrity cần ưu tiên cao dù tổng AR khớp GL. Đối chiếu source key, target key, partner, invoice/document, due date và amount; Finance/Data Owner xác nhận.
- Queue 420 message và tuổi lớn nhất 3 giờ cần Integration Owner phân tích theo interface, error type, retry, target response và business status; không chỉ replay hàng loạt.
- 27 rejected rows cần Data Owner và process owner phân loại, xác định giao dịch bị ảnh hưởng và kế hoạch xử lý.
- 14 invoice block cần AP owner phân tích mismatch; 3 invoice quá hạn cần đánh giá tác động cash/vendor và kế hoạch xử lý.
- 8 Critical/High ticket và 3 ticket quá SLA cần triage, owner, workaround và escalation ngay.
- 35 How-to ticket có thể là nhu cầu đào tạo hoặc tài liệu; nhóm theo task Receiving clerk và kiểm tra có lỗi cấu hình/dữ liệu đi kèm không.
- Workaround payment reference thủ công có rủi ro kiểm soát. Tạm dừng nếu không có phê duyệt/đối chiếu; xin Control Owner và Finance phê duyệt biện pháp bù trước khi tiếp tục.
- Chưa thể kết thúc Hypercare khi còn nghi ngờ sai đối tượng AR, rejected rows chưa đối chiếu, Critical/High issue quá hạn và workaround payment chưa được kiểm soát.

## 24. Checklist theo dõi Hypercare

- [ ] Mục tiêu và phạm vi Hypercare đã được thống nhất.
- [ ] KPI có định nghĩa, formula, baseline, target và threshold.
- [ ] KPI có owner, nguồn dữ liệu, tần suất và hành động khi vượt ngưỡng.
- [ ] Dashboard phân tích được theo module, process, pháp nhân và role.
- [ ] Issue register có loại, severity, owner, SLA, evidence và next action.
- [ ] Incident, defect, data issue, request, change và training issue được phân loại đúng.
- [ ] Critical/High issue được triage và escalation đúng hạn.
- [ ] Workaround có phê duyệt, giới hạn, log và ngày hết hiệu lực.
- [ ] Reconciliation, rejected records và duplicate được theo dõi.
- [ ] Interface, queue, batch và retry được giám sát.
- [ ] KPI được liên kết với issue và root cause.
- [ ] War room và shift handover có lịch, owner và decision log.
- [ ] Báo cáo ngày/tuần có xu hướng và hành động cụ thể.
- [ ] Knowledge, runbook và training được cập nhật.
- [ ] Exit criteria được đánh giá bằng xu hướng ổn định, không chỉ bằng ngày kết thúc.
- [ ] Issue còn mở có owner và được bàn giao chính thức.
- [ ] Service owner chấp nhận support model và trách nhiệm sau Hypercare.

## 25. Ghi nhớ

Hypercare cần theo dõi đồng thời KPI ổn định và danh sách vấn đề còn mở. KPI giúp nhận diện xu hướng và phạm vi; issue register xác định tác động, owner, SLA, workaround và hành động cụ thể. Availability tốt không bảo đảm dữ liệu đúng; ticket ít không chứng minh người dùng đã thành thạo; batch Completed không có nghĩa mọi dòng đã được xử lý nghiệp vụ.

Mỗi KPI phải có định nghĩa, baseline, target, threshold, nguồn dữ liệu và hành động. Mỗi issue phải có phân loại, severity, owner, bằng chứng, hạn và điều kiện đóng. War room cần duy trì triage, escalation và handover có kỷ luật. Chỉ kết thúc Hypercare khi các quy trình trọng yếu ổn định qua một khoảng thời gian, dữ liệu được đối chiếu, vấn đề nghiêm trọng được xử lý hoặc chấp nhận đúng thẩm quyền, và đội vận hành nhận đủ trách nhiệm cùng tri thức để tiếp tục hỗ trợ.
