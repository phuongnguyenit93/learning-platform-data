# Khả năng giám sát, cảnh báo và chẩn đoán sự cố

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt giám sát (monitoring), khả năng quan sát hệ thống (observability), cảnh báo (alerting) và chẩn đoán sự cố (troubleshooting).
2. Xác định tín hiệu cần thu thập cho ứng dụng ERP, cơ sở dữ liệu, tích hợp, batch job và quy trình nghiệp vụ.
3. Thiết kế log, metric, trace và event có thể liên kết xuyên suốt các phân hệ.
4. Xây dựng dashboard, SLI/SLO và cảnh báo dựa trên tác động nghiệp vụ, mức độ nghiêm trọng và người chịu trách nhiệm.
5. Điều tra lỗi từ triệu chứng đến phạm vi ảnh hưởng, điểm phát sinh, nguyên nhân và phương án khôi phục.
6. Viết runbook, quy trình xử lý sự cố và yêu cầu bảo mật đối với telemetry.
7. Kiểm thử khả năng phát hiện, định vị, thông báo và xác nhận phục hồi trong quá trình triển khai ERP.

Bài thuộc chương **Kiểm thử phi chức năng** của module **ERP_IMPLEMENTATION**. Triển khai ERP bao gồm lựa chọn giải pháp, khảo sát chênh lệch, cấu hình quy trình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi và hỗ trợ vận hành. Khi hệ thống chậm hoặc một giao dịch không đi hết quy trình, nhóm vận hành cần biết lỗi xảy ra ở đâu, ảnh hưởng đến ai, dữ liệu có bị mất/trùng không và khi nào có thể tiếp tục xử lý. Chỉ nhìn thấy máy chủ còn chạy không đủ để kết luận ERP đang hoạt động bình thường. Một ứng dụng có thể trả HTTP 200 nhưng đơn hàng vẫn nằm trong hàng đợi; batch tính lương có thể kết thúc với mã thành công nhưng bỏ sót một nhóm nhân viên; API ngân hàng có thể nhận thông điệp nhưng chưa xác nhận giao dịch.

Khả năng giám sát, cảnh báo và chẩn đoán phải nối tín hiệu kỹ thuật với trạng thái nghiệp vụ. Mục tiêu là phát hiện đủ sớm, thông báo đúng người, cung cấp bằng chứng để tìm nguyên nhân và xác nhận hệ thống đã phục hồi mà không tạo thêm giao dịch trùng hoặc làm sai dữ liệu.

## 1. Phân biệt monitoring, observability, alerting và troubleshooting

### 1.1. Giám sát (monitoring)

Monitoring theo dõi những trạng thái và chỉ số đã xác định trước để trả lời câu hỏi: hệ thống có đang hoạt động trong giới hạn mong muốn không?

Ví dụ:

- Tỷ lệ request thành công/thất bại của ERP API.
- Thời gian phản hồi trang tạo đơn bán.
- CPU, bộ nhớ, dung lượng đĩa và kết nối cơ sở dữ liệu.
- Số message đang chờ trong queue tích hợp.
- Batch đồng bộ đơn hàng có chạy đúng lịch không.
- Số chứng từ đang ở trạng thái lỗi hoặc chờ xử lý.

Monitoring tốt cần có ngưỡng, lịch sử, phạm vi và người chịu trách nhiệm. Một biểu đồ chỉ hiển thị số liệu nhưng không có ngưỡng hoặc không ai theo dõi chưa tạo thành kiểm soát vận hành hữu ích.

### 1.2. Khả năng quan sát (observability)

Observability là khả năng suy luận trạng thái bên trong hệ thống từ những tín hiệu hệ thống phát ra. Khi xuất hiện một vấn đề chưa được dự đoán trước, người vận hành có thể dùng log, metric, trace, event và quan hệ giữa chúng để xác định chuyện gì đã xảy ra.

Ví dụ, dashboard cho biết thời gian xử lý đơn mua tăng. Để tìm nguyên nhân, nhóm cần lần theo:

1. Request từ màn hình mua hàng.
2. API kiểm tra nhà cung cấp và hạn mức.
3. Workflow định tuyến phê duyệt.
4. Tác vụ ghi chứng từ vào cơ sở dữ liệu.
5. Thông điệp tích hợp sang kho hoặc kế toán.
6. Trạng thái cuối cùng của đơn mua.

Observability không chỉ là thu thập thật nhiều log. Tín hiệu cần có ngữ cảnh, timestamp nhất quán, ID liên kết và cấu trúc để truy vấn.

### 1.3. Cảnh báo (alerting)

Alerting biến một điều kiện bất thường thành thông báo có thể hành động. Cảnh báo nên trả lời:

- Điều gì đang bất thường?
- Mức độ nghiêm trọng là gì?
- Quy trình hoặc người dùng nào bị ảnh hưởng?
- Bắt đầu từ khi nào và kéo dài bao lâu?
- Ai là người nhận và phải làm gì tiếp theo?
- Link tới dashboard, log, trace hoặc runbook ở đâu?

Không phải mọi metric vượt ngưỡng đều cần đánh thức người trực. Cảnh báo nên gắn với tác động và hành động cụ thể; cảnh báo lặp, thiếu owner hoặc không thể xử lý sẽ tạo nhiễu.

### 1.4. Chẩn đoán sự cố (troubleshooting)

Troubleshooting là quy trình điều tra có hệ thống để khoanh vùng, xác định nguyên nhân, khôi phục dịch vụ và ngăn lỗi tái diễn. Người xử lý cần phân biệt:

- Triệu chứng: người dùng thấy màn hình lưu lâu.
- Sự kiện: API trả timeout.
- Nguyên nhân gần: dịch vụ workflow không phản hồi.
- Nguyên nhân gốc: một truy vấn chờ khóa kéo dài sau thay đổi cấu hình.
- Tác động: các đơn mua mới không được định tuyến duyệt.

Không dừng ở việc khởi động lại dịch vụ nếu chưa biết trạng thái giao dịch đang dở dang. Với ERP, khôi phục kỹ thuật phải đi cùng kiểm tra tính toàn vẹn dữ liệu và trạng thái nghiệp vụ.

## 2. Các tín hiệu cần thu thập

### 2.1. Logs — nhật ký sự kiện

Log ghi lại sự kiện hoặc thao tác đã xảy ra. Log ứng dụng nên có cấu trúc và tối thiểu gồm:

- Timestamp kèm múi giờ hoặc UTC thống nhất.
- Môi trường, ứng dụng, module và phiên bản/build.
- Mức độ: DEBUG, INFO, WARN, ERROR hoặc mức tương đương.
- Event name và error code.
- User/service identity đã được bảo vệ.
- Request ID, correlation ID, trace ID nếu có.
- Business object ID hoặc loại chứng từ khi được phép ghi.
- Kết quả, thời lượng và thông tin phụ thuộc liên quan.

Ví dụ log có cấu trúc:

| Trường | Giá trị minh họa |
|---|---|
| timestamp | 2026-07-18T09:15:22+07:00 |
| service | ERP-PURCHASING |
| event | purchase_order.approval_route_failed |
| severity | ERROR |
| document_ref | PO-TEST-104 |
| correlation_id | CORR-7F21 |
| error_code | APPROVER_SCOPE_MISSING |
| duration_ms | 840 |

Đây là dữ liệu minh họa, không phải log từ hệ thống thật. Không ghi mật khẩu, access token, secret, số tài khoản đầy đủ, dữ liệu lương hoặc payload chứa thông tin cá nhân nếu không thực sự cần thiết. Nếu cần điều tra dữ liệu nhạy cảm, dùng tham chiếu có kiểm soát và quyền truy cập log riêng.

### 2.2. Metrics — chỉ số định lượng

Metric là chuỗi số liệu theo thời gian, phù hợp để theo dõi xu hướng và phát hiện bất thường.

**Chỉ số hạ tầng:**

- CPU, memory, disk, network.
- Database connection pool, lock wait, query latency.
- Queue depth, consumer lag, retry count.
- Tỷ lệ lỗi và thời gian phản hồi của API.

**Chỉ số ứng dụng:**

- Request rate, error rate và latency p50/p95/p99.
- Số phiên đăng nhập thất bại.
- Số lỗi workflow, lỗi validation hoặc lỗi phân quyền.
- Số job chạy trễ, thời lượng job và số bản ghi xử lý.

**Chỉ số nghiệp vụ:**

- Số đơn bán được tạo, xác nhận và giao thành công.
- Số PO chờ duyệt quá thời gian quy định.
- Số hóa đơn chưa được đối soát.
- Số giao dịch tích hợp đang Pending, Failed hoặc Dead-letter.
- Số bảng lương được tính, bị chặn hoặc chưa hoàn tất.
- Số lượng chênh lệch giữa nguồn và ERP.

Metric nghiệp vụ giúp phát hiện tình huống kỹ thuật vẫn xanh nhưng quy trình không tiến triển. Ví dụ API khỏe nhưng số đơn hàng ở trạng thái Pending tăng liên tục.

### 2.3. Traces — dấu vết một giao dịch xuyên hệ thống

Distributed trace nối các bước xử lý của cùng một request qua nhiều dịch vụ. Mỗi bước (span) ghi thời gian bắt đầu/kết thúc, dịch vụ, kết quả và quan hệ cha/con.

Ví dụ trace của một đơn bán:

**POS/Website → API Gateway → Order Service → Inventory Reservation → Payment → ERP Sales → Warehouse.**

Trace giúp nhận ra dịch vụ nào chiếm phần lớn thời gian hoặc trả lỗi. Trace cần được lấy mẫu phù hợp để không tạo chi phí quá lớn; các giao dịch lỗi hoặc quan trọng có thể cần chính sách giữ lại chi tiết cao hơn.

### 2.4. Events — sự kiện nghiệp vụ

Event ghi nhận thay đổi trạng thái có ý nghĩa nghiệp vụ:

- PurchaseOrderSubmitted.
- PurchaseOrderApproved.
- GoodsReceiptPosted.
- InvoiceMatched.
- PaymentInstructionAccepted.
- PayrollRunCompleted.
- EmployeeAssignmentChanged.
- InventoryReservationReleased.

Event nên có event ID duy nhất, business key, version, thời điểm xảy ra, thời điểm nhận, nguồn phát và correlation ID. Event đến muộn hoặc được gửi lặp phải được nhận diện để tránh làm lùi trạng thái hoặc xử lý hai lần.

### 2.5. Kết hợp bốn loại tín hiệu

| Tín hiệu | Trả lời câu hỏi | Ví dụ |
|---|---|---|
| Log | Điều gì đã xảy ra? | Workflow từ chối PO do thiếu approver scope |
| Metric | Xảy ra bao nhiêu/lâu đến mức nào? | 18% request approval lỗi trong 5 phút |
| Trace | Thời gian/lỗi nằm ở bước nào? | Approval service chờ database 4,2 giây |
| Event | Trạng thái nghiệp vụ đã chuyển chưa? | PO vẫn ở Submitted, chưa có Approved event |

Một sự cố được chẩn đoán nhanh hơn khi có thể chuyển từ alert/metric sang trace, log và business event bằng cùng ID liên kết.

## 3. Quan sát quy trình ERP từ đầu đến cuối

### 3.1. Quan sát theo luồng nghiệp vụ

Không nên chỉ chia dashboard theo máy chủ hoặc ứng dụng. Cần có góc nhìn theo chuỗi nghiệp vụ:

| Quy trình | Điểm quan sát | Chỉ số nghiệp vụ gợi ý |
|---|---|---|
| Procure-to-Pay | PR, PO, receipt, invoice, payment | PO chờ duyệt, GR/IR mismatch, invoice chưa match |
| Order-to-Cash | SO, reservation, delivery, invoice, receipt | Đơn chưa xác nhận, đơn chờ hàng, giao trễ, AR chưa thu |
| Record-to-Report | Subledger, journal, posting, close | Bút toán lỗi, batch chưa hoàn tất, chênh lệch đối soát |
| Inventory | Receipt, issue, transfer, count | Reservation âm/dư, tồn âm, giao dịch kho pending |
| Payroll | Time, approval, payroll run, payment | Bảng công thiếu duyệt, payroll exception, khoản phải trả chưa tất toán |
| Master Data | Create/change/replication | Bản ghi lỗi mapping, thay đổi chờ phê duyệt |

Các tên quy trình chỉ là khung tham khảo; dự án phải map vào quy trình và module thực tế.

### 3.2. Theo dõi trạng thái và tuổi của giao dịch

Với mỗi loại chứng từ, định nghĩa state model và thời gian tối đa hợp lý ở từng trạng thái. Ví dụ:

- Đơn mua Submitted quá thời gian phê duyệt.
- Thông điệp hóa đơn nằm trong queue quá lâu.
- Receipt đã ghi nhận nhưng chưa tạo bút toán liên quan.
- Payment instruction đã gửi nhưng chưa có kết quả cuối.
- Batch đồng bộ hoàn tất kỹ thuật nhưng số bản ghi nguồn và đích không khớp.

Theo dõi cả số lượng và tuổi (age) của bản ghi. Một queue có 100 thông điệp mới trong vài giây có thể bình thường; 5 thông điệp cũ bị kẹt 3 giờ có thể nghiêm trọng hơn.

### 3.3. Theo dõi tính toàn vẹn và đối soát

Đối với tích hợp và batch:

- Đếm số bản ghi đầu vào, thành công, từ chối, retry và còn chờ.
- Đối chiếu tổng số lượng/giá trị theo batch ID.
- Theo dõi duplicate, missing, rejected và dead-letter.
- Kiểm tra watermark hoặc mốc đồng bộ gần nhất.
- Gắn owner và hạn xử lý cho từng exception.

Đối với nghiệp vụ tài chính, số lượng xử lý thành công không thay thế đối soát giá trị. Ví dụ 100 hóa đơn được nhận không chứng minh tổng tiền, thuế hoặc công nợ khớp nguồn.

## 4. Correlation ID và truy vết xuyên hệ thống

### 4.1. Các loại định danh

- **Request ID:** nhận diện một lần gọi API hoặc request cụ thể.
- **Correlation ID:** nối các thao tác thuộc cùng một luồng nghiệp vụ xuyên nhiều dịch vụ.
- **Trace ID:** nhận diện một distributed trace.
- **Span ID:** nhận diện một bước xử lý trong trace.
- **Business key:** mã nghiệp vụ như PO, SO, invoice, employee hoặc payment instruction.
- **Message/Event ID:** nhận diện một thông điệp hoặc sự kiện để chống xử lý lặp.
- **Batch ID:** nhận diện một lần chạy import/export hoặc xử lý theo lô.

Không dùng một ID thay cho tất cả mục đích. Business key giúp người dùng tìm chứng từ; trace ID giúp kỹ thuật lần theo request; message ID giúp nhận diện thông điệp lặp.

### 4.2. Quy tắc truyền correlation

Khi một request tạo ra tác vụ bất đồng bộ:

1. Sinh hoặc tiếp nhận correlation ID ở điểm vào.
2. Ghi ID vào log và trace.
3. Đính kèm ID vào message header hoặc metadata được phép.
4. Dịch vụ nhận giữ nguyên ID khi xử lý tiếp.
5. Job nền, callback và retry tiếp tục mang ID hoặc liên kết tới ID gốc.
6. Khi hoàn tất, ghi business key và trạng thái cuối.

Nếu một batch xử lý nhiều chứng từ, batch ID có thể là ID cha; mỗi chứng từ vẫn cần business key riêng để drill-down.

### 4.3. Khi thiếu correlation ID

Nếu một hệ thống ngoài không hỗ trợ correlation ID:

- Tạo ID nội bộ tại gateway hoặc adapter.
- Lưu bảng cross-reference giữa ID ngoài và ID nội bộ.
- Ghi timestamp, endpoint, business key và batch/message ID.
- Không ghép giao dịch chỉ dựa trên thời gian hoặc số tiền nếu có thể trùng.
- Ghi rõ giới hạn truy vết trong runbook.

### 4.4. Ví dụ truy vết PO

Một người dùng báo PO-TEST-104 đã gửi duyệt nhưng không xuất hiện ở màn hình người duyệt. Nhóm hỗ trợ tìm theo business key PO-TEST-104, lấy correlation ID CORR-7F21, sau đó lần theo:

1. Log tạo PO ở Purchasing.
2. Trace gọi Approval Service.
3. Event PO Submitted.
4. Log lỗi APPROVER_SCOPE_MISSING.
5. Bản ghi cấu hình role/phạm vi của người duyệt.
6. Trạng thái PO hiện tại và lịch sử workflow.

Khi sửa phạm vi, cần kiểm tra quyền theo quy trình change control, thử lại đúng PO và xác nhận event Approved chỉ được tạo một lần.

## 5. Dashboard và chỉ số dịch vụ

### 5.1. Dashboard theo đối tượng sử dụng

**Business Process Owner** cần thấy:

- Số giao dịch đang chờ và tuổi tồn.
- Tỷ lệ hoàn tất đúng thời hạn.
- Số exception theo quy trình/đơn vị.
- Giá trị hoặc số lượng bị ảnh hưởng.

**Application/Integration Operations** cần thấy:

- API availability, latency và error rate.
- Queue depth, consumer lag, retry/dead-letter.
- Batch duration, success/failure và watermark.
- Dependency health và phiên bản triển khai.

**Database/Infrastructure Operations** cần thấy:

- CPU, memory, disk, I/O và network.
- Connection pool, lock wait, slow query.
- Backup status, replication lag và storage growth.

**Security/Support** cần thấy:

- Login failure, access denied và thay đổi quyền.
- Hoạt động đặc quyền và tài khoản dịch vụ.
- Audit events, incident và các ngoại lệ truy cập.

### 5.2. SLI, SLO và SLA

- **SLI (Service Level Indicator):** chỉ số đo mức dịch vụ thực tế.
- **SLO (Service Level Objective):** mục tiêu nội bộ cho SLI trong một khoảng thời gian.
- **SLA (Service Level Agreement):** cam kết dịch vụ đã thỏa thuận với khách hàng/đối tác, có thể kèm điều khoản.

Ví dụ SLI cho API tạo PO:

\[
\text{Tỷ lệ request thành công} =
\frac{\text{Request hợp lệ hoàn tất thành công}}{\text{Tổng request hợp lệ}}
\]

Ví dụ SLI cho batch đồng bộ:

\[
\text{Tỷ lệ batch đúng hạn} =
\frac{\text{Batch hoàn tất trước deadline}}{\text{Tổng batch đến hạn}}
\]

SLO phải có phạm vi, cửa sổ đo, cách loại trừ bảo trì đã duyệt và nguồn đo thống nhất. Không gọi một mục tiêu nội bộ là SLA nếu chưa có cam kết chính thức.

### 5.3. Đo latency đúng cách

Không chỉ dùng thời gian trung bình. Phân vị p95/p99 cho biết trải nghiệm ở nhóm request chậm:

- p50: một nửa request nhanh hơn hoặc bằng giá trị này.
- p95: 95% request nhanh hơn hoặc bằng giá trị này.
- p99: 99% request nhanh hơn hoặc bằng giá trị này.

Phân tích theo endpoint, module, tenant/pháp nhân, loại giao dịch và trạng thái. Tránh gắn nhãn metric với business key có cardinality rất cao như từng invoice ID; business key nên nằm trong log/trace để tra cứu chi tiết.

### 5.4. Chỉ số nghiệp vụ đi cùng chỉ số kỹ thuật

Ví dụ dashboard Order-to-Cash:

| Kỹ thuật | Nghiệp vụ |
|---|---|
| API order latency p95 | Thời gian từ nhận đơn đến xác nhận |
| Inventory API error rate | Số đơn chờ kiểm tra tồn |
| Queue lag | Số đơn chưa được ERP tiếp nhận |
| Payment callback failure | Số đơn chưa xác định trạng thái thanh toán |
| Warehouse service availability | Số đơn đã giữ chỗ nhưng chưa được xử lý kho |

Nếu chỉ theo dõi API health, dashboard có thể xanh dù số đơn pending tăng. Kết hợp hai lớp giúp phát hiện lỗi thực sự ảnh hưởng quy trình.

## 6. Thiết kế cảnh báo có thể hành động

### 6.1. Mức độ nghiêm trọng

| Mức | Ý nghĩa | Ví dụ | Phản ứng |
|---|---|---|---|
| **Critical / P1** | Quy trình trọng yếu dừng hoặc có rủi ro mất/sai dữ liệu trên diện rộng | Không ghi sổ được, thanh toán trùng, tồn âm hàng loạt | On-call ngay, incident commander và owner nghiệp vụ |
| **High / P2** | Một nhóm/quy trình quan trọng suy giảm, có workaround giới hạn | Batch lương trễ, queue hóa đơn tăng nhanh | Phản hồi theo SLA nội bộ, điều tra và cập nhật định kỳ |
| **Medium / P3** | Lỗi có phạm vi hẹp, chưa chặn vận hành chính | Một báo cáo chậm hoặc một mapping lỗi có cách xử lý thủ công | Tạo ticket, owner và thời hạn |
| **Low / Informational** | Thông tin vận hành hoặc xu hướng cần theo dõi | Job hoàn tất, dung lượng tăng dần | Dashboard hoặc thông báo tổng hợp |

Tên mức và thời gian phản hồi phải được dự án thống nhất. Không dùng severity chỉ theo mã lỗi kỹ thuật; cùng một lỗi có thể có mức độ khác nhau tùy số giao dịch và tác động nghiệp vụ.

### 6.2. Ngưỡng và thời gian duy trì

Một cảnh báo thường cần điều kiện duy trì đủ lâu hoặc vượt một tỷ lệ trong cửa sổ đo để tránh báo động do dao động ngắn. Ví dụ minh họa:

- API error rate lớn hơn 5% trong 5 phút và ảnh hưởng endpoint tạo đơn.
- Queue age của message quan trọng lớn hơn 15 phút.
- Batch tài chính không hoàn tất trước deadline đã cấu hình.
- Số giao dịch dead-letter lớn hơn 0 đối với luồng ghi sổ trọng yếu.
- Dung lượng đĩa dự báo chạm ngưỡng vận hành trong khoảng thời gian xác định.

Các con số trên chỉ là ví dụ để thiết kế test. Ngưỡng chính thức phải dựa trên tải nền, giờ cao điểm, deadline nghiệp vụ, khả năng xử lý và SLO được owner phê duyệt.

### 6.3. Alert có nội dung rõ ràng

Một alert tốt nên có:

- Tên ngắn mô tả điều kiện bất thường.
- Severity và thời điểm bắt đầu.
- Environment, service, module và dependency.
- Chỉ số hiện tại, ngưỡng và cửa sổ đo.
- Quy trình, đơn vị hoặc số giao dịch bị ảnh hưởng.
- Dashboard/query/trace liên quan.
- Runbook và nhóm chịu trách nhiệm.
- Điều kiện clear/resolve.

Ví dụ:

**[P2] ERP-AP — hóa đơn trong queue quá 15 phút**

- Environment: SIT
- Current: 42 message, oldest age 23 phút
- Threshold: oldest age > 15 phút
- Impact: invoice posting đang chậm
- Owner: Integration Operations + AP Process Owner
- Correlation: link tới queue dashboard và danh sách exception
- Runbook: kiểm tra consumer, mapping và dead-letter

### 6.4. Giảm cảnh báo nhiễu

- Dùng thời gian duy trì (for duration) và hysteresis để tránh bật/tắt liên tục.
- Gộp alert cùng nguyên nhân gốc thành một incident khi phù hợp.
- Phân biệt alert triệu chứng và alert nguyên nhân.
- Dùng maintenance window cho thay đổi đã duyệt.
- Tự động đóng khi điều kiện hồi phục ổn định, nhưng giữ lịch sử.
- Rà soát alert không có người nhận hoặc không có hành động.
- Không gửi một alert cho hàng trăm giao dịch nếu có thể gom theo batch/correlation.

Không tắt alert chỉ vì nó gây phiền. Phải điều chỉnh ngưỡng, phạm vi hoặc logic sau khi đánh giá rủi ro.

## 7. Quy trình chẩn đoán sự cố ERP

### 7.1. Tiếp nhận và xác định phạm vi

Khi nhận cảnh báo hoặc ticket:

1. Xác nhận môi trường, module, thời điểm bắt đầu và người báo.
2. Xác định giao dịch, pháp nhân, kho, đơn vị hoặc nhóm người dùng bị ảnh hưởng.
3. Định lượng số lượng/giá trị giao dịch và thời gian bị gián đoạn.
4. Kiểm tra có dữ liệu sai, trùng, mất hoặc đang ở trạng thái không rõ không.
5. Xác định workaround an toàn nếu có; không yêu cầu người dùng nhập lại giao dịch khi chưa kiểm tra trạng thái gốc.
6. Gán incident owner và severity.

### 7.2. Khoanh vùng theo lớp

Điều tra theo thứ tự từ ngoài vào trong:

| Lớp | Câu hỏi | Tín hiệu |
|---|---|---|
| Người dùng/kênh | Một người hay tất cả? Một kênh hay nhiều kênh? | Ticket, access log, browser/app telemetry |
| API/gateway | Request có tới dịch vụ không? | Status code, latency, rate limit |
| Ứng dụng | Lỗi validation, workflow hay xử lý? | Application log, trace, error code |
| Tích hợp/queue | Message có được nhận và xử lý? | Queue depth, retry, dead-letter, event |
| Database | Có lock, timeout, thiếu kết nối? | Query latency, lock wait, pool |
| Hạ tầng/phụ thuộc | Có lỗi mạng, storage, identity hoặc dịch vụ ngoài? | Infrastructure metrics, dependency health |
| Nghiệp vụ/dữ liệu | Trạng thái chứng từ và đối soát có đúng? | ERP document, event history, reconciliation |

Không giả định lỗi nằm ở lớp đầu tiên hiển thị thông báo. Ví dụ UI timeout có thể do downstream service hoặc database.

### 7.3. Dựng timeline sự cố

Gom các sự kiện theo timestamp:

- Thời điểm người dùng bắt đầu thao tác.
- Request được gửi và được nhận.
- Các span xử lý ở từng dịch vụ.
- Event/state transition.
- Retry, timeout hoặc dead-letter.
- Thay đổi cấu hình/build gần thời điểm đó.
- Thời điểm khôi phục và xác nhận nghiệp vụ.

Chuẩn hóa múi giờ khi đối chiếu log nhiều hệ thống. Giữ cả event time và processing/received time nếu có dữ liệu đến muộn.

### 7.4. Phân biệt timeout với giao dịch thất bại

Timeout không chứng minh giao dịch chưa được xử lý. Một request có thể đã commit ở ERP nhưng phản hồi bị mất trên đường về. Trước khi retry:

1. Tra cứu theo business key, request ID hoặc idempotency key.
2. Kiểm tra trạng thái chứng từ và event đã phát.
3. Kiểm tra log/trace tại dịch vụ nhận.
4. Đối chiếu kết quả với hệ thống downstream.
5. Chỉ retry khi xác định cách retry an toàn và có kiểm soát chống trùng.

Với giao dịch tài chính, thanh toán, xuất kho hoặc ghi sổ, phải có xác nhận trạng thái nghiệp vụ trước khi gửi lại.

### 7.5. Xác định nguyên nhân và khôi phục

Phân biệt:

- **Root cause:** nguyên nhân gốc tạo ra sự cố.
- **Contributing factor:** yếu tố làm sự cố xảy ra hoặc lan rộng.
- **Trigger:** sự kiện kích hoạt.
- **Mitigation:** biện pháp giảm tác động tạm thời.
- **Permanent fix:** sửa nguyên nhân để tránh tái diễn.

Khôi phục dịch vụ không đồng nghĩa đã hoàn tất xử lý dữ liệu. Sau khi sửa:

- Chạy lại job/message lỗi theo danh sách có kiểm soát.
- Kiểm tra idempotency và duplicate.
- Đối soát số lượng/giá trị nguồn-đích.
- Xác nhận trạng thái chứng từ.
- Theo dõi alert và metric sau phục hồi.
- Thông báo Process Owner khi quy trình nghiệp vụ đã hoạt động bình thường.

## 8. Runbook và quản lý incident

### 8.1. Cấu trúc runbook

Mỗi cảnh báo trọng yếu nên liên kết với runbook có:

1. Mục đích và phạm vi.
2. Dấu hiệu nhận biết và severity.
3. Dịch vụ/quy trình/owner liên quan.
4. Kiểm tra ban đầu và dashboard cần mở.
5. Query/log/trace cần tra cứu.
6. Các bước khoanh vùng theo thứ tự.
7. Điều kiện dừng để tránh gây thêm lỗi.
8. Workaround được phê duyệt.
9. Quy trình khôi phục và chạy bù.
10. Kiểm tra đối soát sau khôi phục.
11. Điều kiện đóng incident và bằng chứng cần lưu.
12. Người cập nhật và ngày rà soát runbook.

### 8.2. Vòng đời incident

Một vòng đời tham khảo:

**Detected → Acknowledged → Triaged → Investigating → Mitigated → Recovering → Monitoring → Resolved → Reviewed.**

- Detected: hệ thống hoặc người dùng phát hiện.
- Acknowledged: người chịu trách nhiệm xác nhận tiếp nhận.
- Triaged: đánh giá mức độ và phạm vi.
- Investigating: tìm nguyên nhân.
- Mitigated: giảm tác động hoặc áp dụng workaround.
- Recovering: sửa và xử lý dữ liệu tồn.
- Monitoring: theo dõi để chắc chắn không tái phát.
- Resolved: xác nhận dịch vụ và nghiệp vụ đã phục hồi.
- Reviewed: phân tích sau sự cố và cập nhật kiểm soát.

Incident không nên đóng chỉ vì alert đã clear. Cần xác nhận giao dịch tồn đọng đã được xử lý và số liệu đã đối soát.

### 8.3. Vai trò trong xử lý sự cố

| Vai trò | Trách nhiệm |
|---|---|
| Incident Commander | Điều phối, ưu tiên và cập nhật tình hình |
| Application Owner | Điều tra ứng dụng và điều phối sửa lỗi |
| Integration Owner | Kiểm tra queue, mapping, retry và hệ thống đối tác |
| Infrastructure/DBA | Kiểm tra hạ tầng, database, backup và hiệu năng |
| Security Owner | Xử lý sự cố truy cập, lộ dữ liệu hoặc hoạt động đặc quyền |
| Business Process Owner | Xác định tác động, ưu tiên nghiệp vụ và chấp nhận workaround |
| Data/Finance Owner | Đối soát dữ liệu và xác nhận tính toàn vẹn |
| Service Desk/Communications | Tiếp nhận người dùng và cập nhật thông báo |

Với sự cố trọng yếu, cần một đầu mối điều phối để tránh nhiều nhóm thay đổi cấu hình hoặc chạy lại giao dịch đồng thời.

## 9. Bảo mật và quản trị telemetry

### 9.1. Phân loại dữ liệu quan sát

Log, trace và event có thể chứa dữ liệu cá nhân, thông tin khách hàng, giá, lương, tài khoản, mã chứng từ hoặc nội dung tích hợp. Cần:

- Xác định trường nào được phép thu thập.
- Mask/tokenize dữ liệu nhạy cảm khi có thể.
- Không ghi secret, password, token hoặc private key.
- Phân quyền xem log theo nhiệm vụ.
- Mã hóa khi truyền và lưu trữ.
- Thiết lập retention theo chính sách và yêu cầu pháp lý/hợp đồng.
- Ghi audit khi truy cập hoặc xuất dữ liệu telemetry nhạy cảm.
- Kiểm soát nhà cung cấp giám sát và nơi lưu dữ liệu.

### 9.2. Tránh cardinality và chi phí không kiểm soát

Không dùng invoice ID, employee ID hoặc customer ID làm label của metric nếu số lượng giá trị có thể tăng rất lớn. Điều đó có thể làm tăng chi phí lưu trữ và truy vấn. Dùng label có miền giá trị giới hạn như service, environment, status, region; ID chi tiết để trong log/trace có quyền truy cập phù hợp.

Đặt chính sách sampling, retention và mức log theo môi trường. DEV có thể cần log chi tiết hơn; production cần ưu tiên thông tin có thể vận hành, bảo mật và tuân thủ.

### 9.3. Đồng bộ thời gian

Các hệ thống phải đồng bộ thời gian theo nguồn chuẩn của tổ chức. Khi timestamp lệch, timeline có thể cho thấy message được xử lý trước khi được gửi hoặc event đến trước nguyên nhân. Lưu múi giờ rõ ràng và chuẩn hóa khi phân tích đa hệ thống.

### 9.4. Tính toàn vẹn của audit

Audit trail ghi ai đã làm gì và khi nào; telemetry giúp chẩn đoán hiệu năng và lỗi. Hai loại dữ liệu có thể liên kết nhưng không nên dùng log ứng dụng làm nguồn audit duy nhất cho hành động có ý nghĩa pháp lý/tài chính. Các sự kiện như duyệt, ghi sổ, đổi quyền và thay đổi tài khoản cần nguồn audit có kiểm soát chống sửa/xóa, quyền riêng và thời hạn lưu phù hợp.

## 10. Kiểm thử khả năng giám sát và cảnh báo

### 10.1. Kiểm thử phát hiện

Tạo tình huống kiểm soát trong môi trường thử:

- API trả lỗi vượt ngưỡng.
- Queue có message bị kẹt.
- Batch không hoàn tất trước deadline.
- Database có lock wait kéo dài.
- Workflow có giao dịch Pending quá thời gian.
- Mapping lỗi tạo exception.
- Quyền truy cập bị từ chối tăng đột biến.

Xác nhận metric/log/event được thu thập, dashboard hiển thị và alert được kích hoạt đúng mức.

### 10.2. Kiểm thử đường truy vết

Với một giao dịch test:

1. Tạo business key.
2. Ghi nhận request/correlation ID.
3. Theo dõi qua các dịch vụ.
4. Xác nhận trace có đủ span chính.
5. Tìm log theo correlation ID.
6. Tìm event và trạng thái chứng từ.
7. Xác nhận người có quyền có thể tra cứu; người không có quyền không thể xem payload nhạy cảm.

### 10.3. Kiểm thử cảnh báo và xử lý

Kiểm tra:

- Alert có đúng severity và đúng owner không?
- Có link dashboard, log, trace và runbook không?
- Người trực có nhận được thông báo qua kênh đã thống nhất không?
- Alert có gộp đúng khi cùng nguyên nhân không?
- Khi điều kiện hết, alert có resolve theo quy tắc không?
- Incident có được ghi nhận và đóng sau khi xác nhận nghiệp vụ không?

### 10.4. Bộ test tối thiểu

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **OBS-01** | API tạo PO vượt ngưỡng error rate | Alert đúng severity và có owner |
| **OBS-02** | API latency p95 tăng | Dashboard hiển thị theo endpoint và thời gian |
| **OBS-03** | Queue AP có message quá tuổi | Alert nêu oldest age, số message và runbook |
| **OBS-04** | Batch đồng bộ quá deadline | Cảnh báo batch ID, watermark và số bản ghi |
| **OBS-05** | Một request đi qua nhiều dịch vụ | Trace liên kết đủ span bằng trace/correlation ID |
| **OBS-06** | Timeout sau khi ERP đã commit | Điều tra xác nhận trạng thái trước retry |
| **OBS-07** | Message được gửi lặp | Log/event nhận diện duplicate, không tạo giao dịch hai lần |
| **OBS-08** | Workflow PO bị lỗi scope | Có error code, business key và trạng thái chứng từ |
| **OBS-09** | Database lock wait kéo dài | Metric và trace chỉ ra dependency chậm |
| **OBS-10** | Dead-letter xuất hiện ở luồng tài chính | Alert nghiêm trọng, không tự xóa message |
| **OBS-11** | Dữ liệu telemetry chứa trường nhạy cảm | Masking và quyền truy cập hoạt động đúng |
| **OBS-12** | Người dùng không có quyền mở log | Bị từ chối và sự kiện truy cập được ghi audit |
| **OBS-13** | Timestamp giữa hai hệ thống lệch | Phát hiện hoặc xử lý theo chính sách đồng bộ thời gian |
| **OBS-14** | Alert dao động quanh ngưỡng | Hysteresis/for-duration tránh cảnh báo lặp |
| **OBS-15** | Cùng nguyên nhân tạo nhiều triệu chứng | Alert được nhóm thành incident phù hợp |
| **OBS-16** | Dịch vụ phục hồi nhưng queue còn tồn | Incident chưa đóng cho tới khi xử lý backlog |
| **OBS-17** | Chạy bù batch sau khôi phục | Đối soát số lượng/giá trị và không xử lý trùng |
| **OBS-18** | Cảnh báo không có người nhận | Phát hiện thiếu owner và không được nghiệm thu |
| **OBS-19** | Truy vấn metric với business ID cardinality cao | Thiết kế metric không tạo label không giới hạn |
| **OBS-20** | Kiểm tra runbook sau incident | Người trực thực hiện được bước chẩn đoán/khôi phục |

### 10.5. Tiêu chí nghiệm thu

Khả năng giám sát và chẩn đoán đạt yêu cầu khi:

- Dịch vụ và quy trình trọng yếu có dashboard, owner và nguồn dữ liệu xác định.
- Có metric kỹ thuật và metric nghiệp vụ để phát hiện cả lỗi ứng dụng lẫn quy trình bị kẹt.
- Log có cấu trúc; trace và correlation ID nối được các bước chính.
- Cảnh báo có severity, ngưỡng, cửa sổ đo, owner, hành động và runbook.
- Cảnh báo trọng yếu được thử kích hoạt và xác nhận người trực nhận được.
- Có thể truy từ alert đến metric, trace, log, event và business key.
- Timeout/retry không dẫn đến giao dịch trùng hoặc trạng thái nghiệp vụ không rõ.
- Có kiểm soát quyền, masking, retention và audit đối với telemetry.
- Runbook mô tả được triage, mitigation, recovery, reconciliation và điều kiện đóng.
- Có bằng chứng kiểm thử và người chịu trách nhiệm vận hành sau go-live.

## 11. Ví dụ chẩn đoán một sự cố tích hợp ERP

### 11.1. Triệu chứng

Nhóm AP báo nhiều hóa đơn không xuất hiện trong ERP dù hệ thống nguồn đã gửi. Dashboard cho thấy API nhận message bình thường nhưng số hóa đơn ở trạng thái Pending tăng.

### 11.2. Điều tra

1. Chọn một hóa đơn test và lấy source document ID, message ID, batch ID.
2. Tra correlation ID tại integration gateway.
3. Kiểm tra trace: gateway nhận request, adapter mapping chạy, ERP endpoint phản hồi.
4. Tra log theo message ID và business key.
5. Phát hiện mã điều khoản thanh toán nguồn chưa có mapping tại ERP; adapter đã đưa message vào retry queue.
6. Xác nhận không có invoice ERP nào được tạo và không có bút toán AP.
7. Kiểm tra các message khác cùng mapping để định lượng phạm vi ảnh hưởng.

### 11.3. Khôi phục và xác nhận

- Data Owner xác nhận mapping đúng.
- Integration Owner triển khai mapping theo change control.
- Chạy lại các message thuộc danh sách lỗi bằng cơ chế idempotent.
- Kiểm tra mỗi source invoice chỉ tạo một invoice ERP.
- Đối chiếu số lượng, tổng giá trị và trạng thái giữa nguồn với ERP.
- Theo dõi queue về mức bình thường và xác nhận các invoice không còn Pending.
- AP Process Owner xác nhận quy trình tiếp tục được.

Không xóa queue hoặc gửi lại toàn bộ batch khi chưa biết message nào đã được xử lý. Việc retry phải có danh sách và bằng chứng đối soát để tránh tạo hóa đơn hoặc bút toán trùng.

## 12. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ theo dõi CPU/RAM | Bỏ sót quy trình nghiệp vụ bị kẹt | Kết hợp metric kỹ thuật và nghiệp vụ |
| Log không có correlation ID | Khó nối các bước xuyên hệ thống | Truyền ID qua API, queue và job |
| Alert chỉ ghi “service down” | Người trực không biết tác động và cách xử lý | Ghi phạm vi, số liệu, owner và runbook |
| Cảnh báo theo từng message | Alert storm và bỏ sót sự cố chính | Gom theo batch, nguyên nhân và cửa sổ |
| Dùng average latency | Che khuất nhóm request rất chậm | Theo dõi p95/p99 và phân nhóm |
| Coi timeout là thất bại chắc chắn | Retry có thể tạo giao dịch trùng | Tra trạng thái theo business key trước retry |
| Đóng incident khi alert clear | Backlog hoặc sai lệch dữ liệu còn tồn | Đối soát và xác nhận nghiệp vụ |
| Log toàn bộ payload | Lộ dữ liệu cá nhân, lương hoặc thông tin xác thực | Masking, tối thiểu hóa và phân quyền |
| Dùng business ID làm metric label | Cardinality và chi phí tăng cao | ID chi tiết để trong log/trace |
| Không có owner cho dashboard/alert | Không ai duy trì hoặc phản ứng | Gán owner và lịch rà soát |
| Chỉ kiểm thử phát hiện, không thử khôi phục | Không biết vận hành có thể xử lý được không | Test cả triage, replay, reconciliation và resolve |

## 13. Bài tập thực hành và tự đối chiếu

### Bài 1 — API khỏe nhưng quy trình không tiến triển

API tạo đơn trả tỷ lệ thành công 99,9%, nhưng số đơn ở trạng thái Pending tăng liên tục trong 30 phút.

**Yêu cầu:** Nêu metric nghiệp vụ cần bổ sung và hướng điều tra.

**Tự đối chiếu:** Theo dõi số đơn Pending, oldest age, tỷ lệ chuyển sang Confirmed/Fulfilled, queue lag và trạng thái reservation/payment. Lấy một business key, lần correlation ID qua OMS, ERP và các dependency; kiểm tra event cuối cùng và trạng thái chứng từ.

### Bài 2 — Phân biệt timeout và thất bại

Một request tạo hóa đơn bị timeout ở client. Không biết ERP đã ghi hóa đơn hay chưa.

**Yêu cầu:** Trước khi retry cần kiểm tra gì?

**Tự đối chiếu:** Tra business key, request/idempotency key, correlation ID; kiểm tra ERP document, event, trace và downstream posting. Chỉ retry khi xác định request cũ chưa commit hoặc cơ chế idempotent bảo đảm trả lại kết quả cũ.

### Bài 3 — Thiết kế alert cho batch tài chính

Batch ghi sổ phải hoàn tất trước thời hạn đóng kỳ. Một số message có thể retry nhưng dead-letter không được bỏ qua.

**Yêu cầu:** Đề xuất SLI, điều kiện cảnh báo và thông tin alert.

**Tự đối chiếu:** SLI có thể là tỷ lệ batch đúng hạn, thời gian hoàn tất, số message pending/dead-letter và số chứng từ chưa ghi sổ. Alert gắn batch ID, watermark, số lượng/giá trị còn tồn, deadline, owner Finance/Integration và runbook; ngưỡng cụ thể phải do dự án phê duyệt.

### Bài 4 — Chẩn đoán hóa đơn không vào ERP

Nguồn gửi 120 hóa đơn. ERP nhận 110, 8 message đang retry và 2 message dead-letter. Người dùng đề nghị gửi lại toàn bộ 120.

**Yêu cầu:** Đề xuất cách xử lý.

**Tự đối chiếu:** Không gửi lại toàn bộ. Đối chiếu theo source ID/message ID; xác định 110 hóa đơn đã tạo và không tạo lại, 8 message retry theo trạng thái, 2 dead-letter cần phân tích mapping/lỗi. Sau sửa, replay có kiểm soát và đối chiếu đủ 120 source invoice với ERP, không trùng.

### Bài 5 — Bảo vệ dữ liệu trong log

Log lỗi thanh toán chứa tên nhân viên, số tài khoản và token xác thực.

**Yêu cầu:** Xác định xử lý và kiểm soát dài hạn.

**Tự đối chiếu:** Hạn chế quyền truy cập log, xử lý/loại bỏ dữ liệu nhạy cảm theo quy trình sự cố và retention, thu hồi/luân chuyển token nếu có nguy cơ lộ. Cập nhật masking, log schema, kiểm thử và audit truy cập; không tiếp tục ghi secret hoặc số tài khoản đầy đủ.

## Ghi nhớ

Giám sát ERP phải nối **hạ tầng, ứng dụng, tích hợp và trạng thái nghiệp vụ**. Metric cho biết mức độ và xu hướng; log ghi sự kiện; trace nối các bước xử lý; event cho biết trạng thái nghiệp vụ. Correlation ID và business key giúp lần theo giao dịch xuyên hệ thống. Cảnh báo cần ngưỡng, severity, owner, tác động và runbook; troubleshooting cần dựng timeline, khoanh vùng, kiểm tra trạng thái trước retry, khôi phục rồi đối soát dữ liệu. Telemetry phải được bảo vệ như dữ liệu doanh nghiệp. **Chỉ đóng sự cố khi dịch vụ đã phục hồi, giao dịch tồn đọng được xử lý và chủ quy trình xác nhận kết quả nghiệp vụ đúng.**
