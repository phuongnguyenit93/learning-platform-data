# Giám sát batch, interface, dung lượng và hiệu năng

## 1. Mục tiêu của bài học

Trong dịch vụ **ERP_IMPLEMENTATION**, sau khi lựa chọn giải pháp, khảo sát chênh lệch, thiết kế quy trình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, cutover và nghiệm thu, hệ thống phải được chuyển sang đội vận hành thường xuyên. Đội vận hành cần giám sát được các hoạt động chạy nền, luồng trao đổi dữ liệu, tài nguyên hạ tầng và trải nghiệm người dùng để phát hiện vấn đề trước khi nó làm gián đoạn nghiệp vụ.

Phạm vi dịch vụ là **lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống**. Bài học này tập trung vào giai đoạn bàn giao vận hành sau triển khai, đồng thời bảo đảm các cấu hình, lịch batch, interface và baseline được thiết lập từ dự án có đủ thông tin để đội BAU tiếp tục giám sát.

**Giám sát vận hành (operational monitoring)** là việc thu thập, phân tích và phản hồi các tín hiệu về tình trạng hệ thống và dịch vụ. **Batch** là công việc xử lý theo lô, thường chạy theo lịch hoặc theo sự kiện. **Interface** là điểm/kênh trao đổi dữ liệu giữa ERP và hệ thống khác. **Capacity** là khả năng tài nguyên đáp ứng nhu cầu hiện tại và tăng trưởng. **Performance** là tốc độ, độ ổn định và khả năng xử lý của hệ thống dưới tải thực tế.

Bài học thuộc chương **Bàn giao vận hành**, tập trung vào:

- Thiết lập mô hình giám sát dịch vụ ERP theo quy trình và phụ thuộc.
- Theo dõi batch, lịch chạy, chuỗi phụ thuộc, SLA và kết quả nghiệp vụ.
- Theo dõi interface, queue, message, ACK, độ trễ và trạng thái hệ thống đích.
- Đo dung lượng database, storage, log, queue, compute và xu hướng tăng trưởng.
- Thiết lập baseline, SLI/SLO, ngưỡng cảnh báo và dashboard hiệu năng.
- Phân biệt cảnh báo kỹ thuật với tác động nghiệp vụ.
- Tổ chức trực vận hành, xử lý cảnh báo, escalation và runbook.
- Bàn giao chỉ số, quyền truy cập, lịch trực, tài liệu và trách nhiệm cho BAU.

Sau bài học, người học có thể:

1. Xây dựng service map và inventory các thành phần cần giám sát.
2. Xác định chỉ số, ngưỡng, nguồn dữ liệu và người sở hữu.
3. Phát hiện batch trễ, lỗi, chạy lặp hoặc hoàn tất nhưng thiếu kết quả nghiệp vụ.
4. Theo dõi interface theo message lifecycle và phát hiện backlog/duplicate.
5. Dự báo cạn dung lượng và xác định bottleneck hiệu năng.
6. Thiết kế cảnh báo có ngữ cảnh, ưu tiên và hành động cụ thể.
7. Sử dụng dashboard, runbook, ticket và escalation để duy trì dịch vụ.
8. Nghiệm thu việc bàn giao giám sát từ dự án sang vận hành.

**Nguyên tắc:** Một job có trạng thái SUCCESS, một API trả HTTP 200 hoặc CPU đang thấp không đủ để kết luận quy trình ERP hoạt động tốt. Phải kết hợp tín hiệu kỹ thuật với số lượng, trạng thái và kết quả nghiệp vụ ở hệ thống nguồn/đích.

## 2. Vì sao cần giám sát sau khi bàn giao ERP?

ERP hiếm khi là một ứng dụng đơn lẻ. Một quy trình có thể đi qua người dùng, ERP application, database, scheduler, middleware, API gateway, ngân hàng, WMS, MES, hóa đơn điện tử và hệ thống báo cáo. Sự cố tại một thành phần có thể lan thành lỗi quy trình ở nhiều phòng ban.

Ví dụ:

- Batch tạo payment proposal chạy đúng lịch nhưng chỉ xử lý một phần nhà cung cấp.
- Interface gửi goods receipt sang WMS trả HTTP 200 nhưng WMS từ chối dữ liệu ở bước nghiệp vụ.
- Queue vẫn hoạt động nhưng backlog tăng nhanh hơn tốc độ xử lý.
- Database còn dung lượng nhưng transaction log tăng liên tục và sắp đầy.
- CPU trung bình thấp nhưng một truy vấn báo cáo quan trọng bị chậm do lock hoặc I/O.
- Job hoàn tất nhưng downstream job không chạy vì dependency chưa được giải phóng.
- Một interface bị retry liên tục và tạo message trùng ở hệ thống đích.

Giám sát tốt giúp:

1. Phát hiện sớm trước khi ảnh hưởng đến chốt sổ, thanh toán, xuất hàng hoặc sản xuất.
2. Giảm thời gian phát hiện và phục hồi sự cố.
3. Bảo đảm dữ liệu giữa ERP và hệ thống liên quan được trao đổi đúng.
4. Dự báo nhu cầu tài nguyên trước khi đạt giới hạn.
5. Cung cấp bằng chứng cho SLA, audit và đánh giá nhà cung cấp.
6. Hỗ trợ đội BAU hiểu rõ cách hệ thống được thiết kế và vận hành.

## 3. Mô hình giám sát theo dịch vụ nghiệp vụ

Không nên chỉ giám sát từng máy chủ hoặc từng job riêng lẻ. Cần bắt đầu từ dịch vụ và quy trình mà doanh nghiệp cần vận hành.

### 3.1. Service map

Một service map cho quy trình có thể mô tả:

- Quy trình nghiệp vụ và giờ hoạt động.
- Ứng dụng/module ERP liên quan.
- Batch, scheduler và dependency.
- Interface/API/queue và hệ thống ngoài.
- Database, storage, network và compute.
- Danh tính, role, certificate và secret cần thiết.
- Owner nghiệp vụ, owner kỹ thuật và support group.
- SLA/SLO, mức độ quan trọng và lịch trực.

### 3.2. Ví dụ chuỗi Order-to-Cash

~~~mermaid
flowchart LR
    A["Sales order trong ERP"] --> B["Batch kiểm tra/đẩy đơn"]
    B --> C["Integration platform"]
    C --> D["WMS xác nhận pick/ship"]
    D --> E["ERP nhận delivery confirmation"]
    E --> F["Billing batch"]
    F --> G["AR / General Ledger"]
    C --> H["Queue, retry, dead-letter"]
    B --> I["Scheduler và job log"]
    F --> I
~~~

Nếu chỉ theo dõi trạng thái batch B và F, đội vận hành có thể bỏ sót việc WMS chưa xác nhận hoặc message đang nằm trong dead-letter queue. Service map giúp liên kết chỉ số kỹ thuật với trạng thái đơn hàng.

### 3.3. Phân lớp tín hiệu

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Business outcome | Quy trình có đạt kết quả không? | Số đơn giao, invoice post, payment được xác nhận |
| Application | Chức năng ERP có hoạt động? | Login, transaction response, application error |
| Batch | Công việc nền có chạy đúng? | Start/end, duration, processed/rejected |
| Integration | Dữ liệu có đến và được hệ đích chấp nhận? | Message state, ACK, lag, queue depth |
| Data | Dữ liệu có đầy đủ và nhất quán? | Reconciliation, duplicate, missing record |
| Infrastructure | Tài nguyên có đủ và ổn định? | CPU, memory, disk, I/O, network |
| Security | Kết nối và quyền có còn hợp lệ? | Certificate expiry, failed authentication, privileged access |

## 4. Thiết lập inventory và quyền sở hữu giám sát

Trước khi thiết kế dashboard, cần có danh sách thành phần có thể vận hành.

### 4.1. Inventory tối thiểu

| Đối tượng | Thông tin cần lưu |
| --- | --- |
| ERP module/service | Tên, môi trường, owner, mức độ quan trọng |
| Batch/job | Job ID, lịch, timezone, dependency, runtime dự kiến |
| Interface | Interface ID, nguồn, đích, giao thức, owner |
| Queue/topic | Tên, consumer, retention, DLQ, retry policy |
| Database | Instance, database/schema, size, recovery/capacity owner |
| Storage | Volume/bucket, quota, growth rate, retention |
| Runtime/compute | Node, cluster, instance, autoscaling và quota |
| Certificate/secret | Owner, nơi lưu, ngày hết hạn, quy trình rotate |
| Dashboard/alert | Link, metric, threshold, route và người nhận |
| Runbook | Link, version, người duyệt và ngày review |

### 4.2. Ma trận trách nhiệm

Mỗi đối tượng phải có:

- Service owner chịu trách nhiệm chất lượng dịch vụ đầu cuối.
- Technical owner chịu trách nhiệm thành phần.
- Business owner xác định tác động và mức ưu tiên.
- Monitoring owner duy trì metric, dashboard và alert.
- Support group xử lý theo ca.
- Vendor/partner contact khi phụ thuộc bên ngoài.
- Người dự phòng và đường escalation.

Không để một interface production không có owner hoặc không có người nhận cảnh báo.

## 5. Chỉ số, SLI, SLO và SLA

### 5.1. Phân biệt

- **Metric:** phép đo quan sát được, ví dụ thời gian chạy batch hoặc queue depth.
- **SLI (Service Level Indicator):** chỉ số phản ánh chất lượng dịch vụ từ góc nhìn đã định nghĩa.
- **SLO (Service Level Objective):** mục tiêu nội bộ cho SLI trong một khoảng thời gian.
- **SLA (Service Level Agreement):** cam kết dịch vụ được thỏa thuận với khách hàng/đơn vị/nhà cung cấp, có thể kèm cơ chế xử lý vi phạm.
- **OLA (Operational Level Agreement):** cam kết phối hợp giữa các nhóm nội bộ để đáp ứng SLA.

Không tự coi mọi ngưỡng cảnh báo là SLA. SLA cần được phê duyệt và có cách đo, phạm vi, lịch dịch vụ, loại trừ và trách nhiệm rõ ràng.

### 5.2. Ví dụ SLI/SLO

| Dịch vụ | SLI | SLO minh họa |
| --- | --- | --- |
| ERP login | Tỷ lệ đăng nhập thành công trong giờ làm việc | ≥ 99,5% theo tháng |
| Batch đóng sổ | Tỷ lệ hoàn tất trước cut-off | 100% theo lịch đã duyệt |
| Interface đơn bán | Tỷ lệ message hợp lệ được hệ đích ACK trong thời hạn | ≥ 99% trong 5 phút |
| Payment interface | Tỷ lệ lệnh có trạng thái xác nhận hoặc exception được phân loại | 100% trước giờ cut-off |
| API tra cứu tồn kho | P95 response time | ≤ 2 giây ở tải đã xác định |

Các con số chỉ minh họa. Mục tiêu thực tế phải được xác định từ yêu cầu nghiệp vụ, baseline, năng lực sản phẩm và thỏa thuận vận hành.

### 5.3. Chỉ số phải có định nghĩa

Mỗi SLI/metric cần:

- Tên và mục đích.
- Công thức.
- Đơn vị.
- Nguồn dữ liệu.
- Phạm vi và bộ lọc.
- Cửa sổ đo.
- Ngưỡng cảnh báo/critical.
- Owner và người nhận alert.
- Runbook tương ứng.

## 6. Giám sát batch và scheduler

Batch xử lý khối lượng lớn theo lịch hoặc theo sự kiện. Batch lỗi có thể ảnh hưởng tới các bước downstream, cut-off tài chính và tích hợp.

### 6.1. Inventory batch

Với mỗi job, ghi:

- Job ID/tên và mô tả nghiệp vụ.
- Module và quy trình liên quan.
- Lịch chạy, timezone, lịch nghỉ và business calendar.
- Expected start, latest start và deadline.
- Duration bình thường và P95/P99 lịch sử.
- Input/output, số lượng dự kiến.
- Dependency trước/sau.
- Retry policy và giới hạn số lần.
- Điều kiện idempotency hoặc chống chạy trùng.
- Owner, support group và runbook.

### 6.2. Các trạng thái batch

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| Scheduled | Đã lên lịch | Kiểm tra dependency và lịch |
| Queued | Đang chờ tài nguyên/slot | Theo dõi queue time và concurrency |
| Running | Đang thực hiện | Theo dõi duration, progress và resource |
| Completed | Job hoàn tất | Kiểm tra output và downstream |
| Completed with warning | Hoàn tất có cảnh báo | Xem rejected/partial result |
| Failed | Job lỗi | Đọc log, xác định phạm vi và runbook |
| Delayed/Missed | Không bắt đầu hoặc trễ lịch | Đánh giá tác động deadline |
| Cancelled | Bị hủy | Xác nhận người/decision hủy |
| Retrying | Đang retry | Kiểm tra giới hạn và nguy cơ duplicate |

### 6.3. Chỉ số batch

- Schedule adherence: tỷ lệ job bắt đầu/hoàn tất đúng lịch.
- Job success rate: tỷ lệ job đạt điều kiện thành công.
- Duration: thời gian chạy và xu hướng.
- Queue wait time: thời gian chờ trước khi chạy.
- Throughput: số bản ghi/đơn vị thời gian.
- Processed/rejected/skipped: số lượng đầu vào, xử lý, từ chối và bỏ qua.
- Retry count: số lần chạy lại.
- Dependency delay: thời gian chờ job trước.
- Deadline miss: số lần không đạt business cut-off.
- Output reconciliation: kết quả đầu ra khớp kỳ vọng.

Không chỉ đo job success rate. Một job có thể exit code 0 nhưng xử lý 0 bản ghi do input rỗng hoặc bộ lọc sai.

### 6.4. Giám sát chuỗi phụ thuộc

Ví dụ quy trình đóng sổ:

1. Nhận dữ liệu subledger.
2. Kiểm tra interface và posting queue.
3. Chạy batch tạo journal.
4. Đối chiếu tổng và lỗi.
5. Chạy allocation/settlement nếu có.
6. Chốt báo cáo và mở bước tiếp theo.

Nếu bước 2 trễ, cần tính tác động đến tất cả bước sau. Dashboard nên thể hiện dependency graph, latest start, forecast finish và critical path.

### 6.5. Phát hiện job chạy lâu bất thường

So sánh duration hiện tại với baseline theo cùng ngày/khối lượng nếu có. Một job chạy 40 phút có thể bình thường với 1 triệu dòng nhưng bất thường với 10 nghìn dòng. Nên theo dõi cả duration và throughput.

### 6.6. Kiểm soát retry và rerun

Trước khi retry:

- Xác định job có ghi dữ liệu hay chỉ đọc.
- Kiểm tra batch run ID và phạm vi input.
- Xác minh output đã commit một phần hay chưa.
- Kiểm tra idempotency/deduplication.
- Kiểm tra downstream đã nhận kết quả chưa.
- Xác định có cần reset/reverse theo runbook không.
- Ghi người phê duyệt và lý do.

Không tự bấm rerun nhiều lần khi chưa xác định trạng thái. Rerun không an toàn có thể tạo trùng journal, invoice, shipment hoặc payment.

## 7. Giám sát interface và luồng tích hợp

Interface có thể chạy đồng bộ hoặc bất đồng bộ. HTTP response thành công không nhất thiết có nghĩa nghiệp vụ ở hệ đích đã hoàn tất.

### 7.1. Message lifecycle

Một luồng bất đồng bộ có thể gồm:

1. Created: message được tạo ở nguồn.
2. Queued: message nằm trong queue.
3. Sent: đã gửi khỏi nguồn.
4. Received: hệ đích đã nhận ở tầng giao tiếp.
5. Validated: payload qua kiểm tra cấu trúc/quy tắc.
6. Processed: nghiệp vụ đã được xử lý.
7. Acknowledged: nguồn nhận được kết quả xác nhận.
8. Rejected/Failed: lỗi ở một bước.
9. Retrying/Dead-letter: chờ retry hoặc được đưa vào vùng lỗi.

Tên trạng thái thực tế tùy middleware/ERP. Phải định nghĩa mapping giữa trạng thái kỹ thuật và trạng thái nghiệp vụ.

### 7.2. Chỉ số interface

- Message count theo chiều và interface.
- Success/ACK rate.
- Reject/failure rate.
- End-to-end latency.
- Queue depth và oldest message age.
- Retry count và retry age.
- Dead-letter queue count.
- Duplicate detection count.
- Payload size và throughput.
- Partner availability/error rate.
- Reconciliation gap giữa nguồn và đích.

### 7.3. Queue depth và message age

Queue depth thấp chưa chắc tốt nếu một message quan trọng bị kẹt lâu. Queue depth cao nhưng consumer xử lý nhanh có thể chỉ là tải tăng tạm thời. Cần kết hợp:

- Số message đang chờ.
- Tuổi của message cũ nhất.
- Tốc độ enqueue và dequeue.
- Tốc độ tăng/giảm backlog.
- SLA theo loại message.

### 7.4. Correlation và business key

Mỗi message cần truy vết bằng message ID/correlation ID và business key phù hợp. Khi người dùng hỏi đơn hàng không sang WMS, support cần truy từ business document đến message, endpoint, trạng thái đích và ACK.

Không dùng dữ liệu cá nhân hoặc nội dung payload nhạy cảm làm nhãn dashboard. Log cần mask hoặc giới hạn truy cập.

### 7.5. Đối soát interface

Đối soát theo:

- Tổng số bản ghi nguồn được chọn gửi.
- Số message tạo.
- Số message gửi.
- Số message hệ đích nhận.
- Số nghiệp vụ đích xử lý thành công.
- Số bị reject, pending, duplicate hoặc unknown.
- Số record chưa có target reference.

Chênh lệch phải có danh sách chi tiết, owner và thời hạn xử lý. Không chỉ so tổng message count nếu một message có thể chứa nhiều dòng nghiệp vụ.

### 7.6. Retry, replay và dead-letter

Retry phù hợp với lỗi tạm thời như timeout hoặc dịch vụ ngoài gián đoạn. Replay cần xác minh message chưa được xử lý ở đích. Dead-letter cần có owner, reason, age và quy trình xử lý.

Trước replay:

1. Kiểm tra business key và message ID.
2. Tra cứu trạng thái ở hệ đích.
3. Xác định message đã commit hay chưa.
4. Kiểm tra idempotency/deduplication.
5. Chọn replay hoặc đóng exception theo runbook.
6. Đối soát sau xử lý.

Không xóa queue hoặc tăng retry vô hạn để làm dashboard sạch. Không replay payment, invoice, shipment hoặc journal khi trạng thái đích còn UNKNOWN.

## 8. Giám sát API và kết nối đối tác

Với API hoặc kết nối đồng bộ, cần theo dõi:

- Availability và tỷ lệ request thành công.
- Response time trung vị, P95/P99.
- Timeout, 4xx, 5xx và lỗi xác thực.
- Rate limit/throttling.
- Connection pool và số kết nối đang dùng.
- TLS/certificate validity và ngày hết hạn.
- DNS, network latency và packet loss.
- Partner maintenance window.
- Tỷ lệ business validation error.

Phân biệt lỗi giao tiếp với lỗi nghiệp vụ. HTTP 200 có thể trả payload báo business reject; HTTP 202 có thể chỉ xác nhận tiếp nhận chứ chưa xử lý xong.

## 9. Giám sát dung lượng database

Database tăng theo giao dịch, lịch sử, log, index, audit và dữ liệu trung gian. Không chỉ theo dõi phần trăm đã dùng; cần dự báo thời điểm đạt giới hạn.

### 9.1. Chỉ số database

- Data file allocated/used/free.
- Transaction log used/free và tốc độ tăng.
- Temp space/temp tablespace.
- Index growth và fragmentation khi nền tảng hỗ trợ.
- Connection/session count.
- Lock/wait và long-running transaction.
- Backup size và thời gian backup.
- Archive/log retention.
- Growth rate theo ngày/tuần/tháng.

### 9.2. Dự báo cạn dung lượng

Nếu dung lượng còn trống là 300 GB và tăng trung bình 10 GB/ngày:

\[
Days\ to\ full=\frac{300}{10}=30\ ngày
\]

Chỉ số **số ngày còn lại tới khi đầy (days to full)** được tính bằng dung lượng còn trống chia cho tốc độ tăng trưởng trung bình trong cùng đơn vị thời gian. Đây là phép tính tuyến tính minh họa. Dự báo thực tế cần xem xu hướng theo chu kỳ, mùa vụ, batch cuối kỳ, dữ liệu phát sinh và dung lượng có thể mở rộng.

### 9.3. Transaction log

Log tăng nhanh có thể do:

- Backup log không chạy.
- Transaction kéo dài chưa commit.
- Replication/CDC consumer bị chậm.
- Job bulk load.
- Lỗi ứng dụng ghi lặp.

Không xóa hoặc truncate log tùy tiện. Xác định recovery model, backup chain và hướng dẫn DBA/vendor trước khi can thiệp.

## 10. Giám sát storage và file/object store

ERP có thể lưu attachment, invoice image, hợp đồng, bản vẽ, file import/export và log ngoài database.

Theo dõi:

- Dung lượng sử dụng và quota.
- Tốc độ tăng theo bucket/share.
- Số lượng file/object.
- Tỷ lệ lỗi đọc/ghi.
- Latency và throughput.
- Object versioning/retention.
- Lifecycle policy và thời gian lưu.
- File tạm, export và staging có quá hạn không.
- Quyền truy cập và audit.

Không xóa file chỉ vì dung lượng cao nếu chưa xác định retention, legal hold và liên kết với chứng từ ERP. Dọn dẹp phải theo policy và có owner phê duyệt.

## 11. Giám sát compute, memory, network và nền tảng

### 11.1. CPU

Theo dõi utilization trung bình và peak, throttling, run queue, CPU steal nếu môi trường ảo hóa/cloud có cung cấp. CPU cao kéo dài có thể do batch trùng lịch, truy vấn kém, tăng concurrency hoặc tải người dùng.

### 11.2. Memory

Theo dõi memory available, committed, swap/pagefile, garbage collection, heap và OOM event. Không chỉ nhìn phần trăm memory; cần xem xu hướng, working set và restart bất thường.

### 11.3. Network

Theo dõi latency, packet loss, bandwidth, connection reset, DNS và TLS handshake. Interface chậm có thể do network, partner endpoint, payload size hoặc xử lý phía đích.

### 11.4. Runtime/container

Theo dõi pod/container restart, readiness/liveness, replica count, resource request/limit, autoscaling và deployment version. Nếu replica tăng nhưng request vẫn chậm, bottleneck có thể ở database hoặc downstream service.

## 12. Giám sát hiệu năng ứng dụng ERP

Hiệu năng phải được đo theo giao dịch người dùng và tác vụ nghiệp vụ, không chỉ theo tài nguyên máy chủ.

### 12.1. Các chỉ số

- Page/screen load time.
- Transaction response time.
- API latency.
- P50/P95/P99 response time.
- Throughput (transaction/request per second).
- Error rate.
- Concurrent users/sessions.
- Database query latency.
- Lock wait/deadlock.
- Batch runtime.
- Cache hit/miss nếu có.
- Report execution time.

### 12.2. Baseline

Baseline là mức tham chiếu khi hệ thống hoạt động bình thường trong điều kiện đã biết. Cần ghi:

- Phiên bản ERP và cấu hình.
- Số người dùng đồng thời.
- Khối lượng dữ liệu và số giao dịch.
- Thời điểm/ngày làm việc và batch đang chạy.
- Kết nối đối tác và trạng thái mạng.
- Kết quả P50/P95/P99, throughput và error rate.

Không so thời gian chạy của hai môi trường nếu khác dữ liệu, cấu hình, số user hoặc hạ tầng mà không điều chỉnh bối cảnh.

### 12.3. P95 và P99

P95 là ngưỡng mà 95% request có thời gian phản hồi bằng hoặc thấp hơn. P99 tập trung vào 1% request chậm nhất. Average có thể che giấu một nhóm người dùng bị chậm nghiêm trọng.

Ví dụ: trung bình 1 giây nhưng P95 8 giây cho thấy một phần đáng kể giao dịch chậm. Cần phân tích theo endpoint, role, site, giờ và loại giao dịch.

## 13. Giám sát hiệu năng báo cáo và truy vấn

Báo cáo ERP có thể chạy truy vấn lớn, đọc nhiều kỳ hoặc join nhiều bảng.

Theo dõi:

- Thời gian chạy theo báo cáo.
- Số dòng trả về và dữ liệu đọc.
- Timeout/cancel rate.
- Truy vấn chạy đồng thời.
- Tài nguyên database.
- Thời gian export và kích thước file.
- Quyền dữ liệu và phạm vi lọc.

Nếu một báo cáo chậm, xác minh phạm vi lọc, kỳ dữ liệu, số dòng, query plan theo quyền được phép và thời điểm chạy batch. Không khuyến khích người dùng chạy lại liên tục vì có thể làm tăng tải.

## 14. Thiết kế ngưỡng cảnh báo

Ngưỡng phải cân bằng giữa phát hiện sớm và tránh alert fatigue.

### 14.1. Ba mức tham khảo

| Mức | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Info | Thông tin cần theo dõi | Batch bắt đầu, certificate còn 30 ngày |
| Warning | Có xu hướng hoặc sai lệch cần xử lý | Queue age vượt 5 phút, disk vượt 75% |
| Critical | Tác động dịch vụ hoặc sắp chạm giới hạn nghiêm trọng | Payment interface ngừng, storage gần đầy, batch cut-off thất bại |

Các giá trị phần trăm/thời gian chỉ là ví dụ. Cần dựa trên baseline, capacity headroom, SLA và business impact.

### 14.2. Cảnh báo theo thời gian

Một metric vượt ngưỡng trong vài giây có thể chỉ là spike. Dùng duration, rolling window, rate of change hoặc nhiều điều kiện kết hợp để xác định vấn đề kéo dài.

Ví dụ:

- Warning khi disk > 75% trong 15 phút.
- Critical khi disk > 90% hoặc dự báo cạn trước cửa sổ xử lý tiếp theo.
- Warning khi queue oldest age > 5 phút.
- Critical khi payment queue vượt cut-off hoặc trạng thái không xác định.

Ngưỡng cần được phê duyệt theo môi trường và lịch nghiệp vụ.

### 14.3. Alert có hành động

Một alert tốt cần:

- Tên rõ dịch vụ/thành phần.
- Mức độ và tác động.
- Metric hiện tại, threshold và thời gian kéo dài.
- Môi trường, site và business process.
- Link dashboard/log/runbook.
- Owner/route nhận alert.
- Hành động đầu tiên và điều kiện escalation.

Tránh cảnh báo chỉ ghi “Error 500” hoặc “CPU high” mà không có ngữ cảnh.

### 14.4. Giảm alert fatigue

- Gộp alert cùng nguyên nhân.
- Dùng dependency suppression khi upstream outage đã biết.
- Có maintenance window và change calendar.
- Điều chỉnh threshold sau khi phân tích false positive.
- Tự đóng alert khi điều kiện hồi phục nhưng vẫn giữ incident history.
- Rà soát alert không có owner hoặc không có hành động.

Không tắt cảnh báo chỉ vì có quá nhiều thông báo. Phải tìm nguyên nhân và sửa rule/threshold.

## 15. Dashboard vận hành

Dashboard nên có nhiều góc nhìn theo đối tượng:

### 15.1. Executive/service dashboard

- Trạng thái dịch vụ tổng thể.
- SLO/SLA hiện tại.
- Quy trình trọng yếu đang bị ảnh hưởng.
- Incident P1/P2.
- Batch/interface quan trọng trễ.
- Dung lượng và forecast.
- Xu hướng hiệu năng.

### 15.2. Operations dashboard

- Job đang chạy/chờ/lỗi.
- Lịch tiếp theo và deadline.
- Queue depth/oldest message.
- Failed/retry/dead-letter.
- CPU/memory/storage/database.
- Alert đang mở và tuổi alert.
- Runbook và owner.

### 15.3. Business dashboard

- Đơn bán/mua đang chờ xử lý.
- Giao dịch chưa đồng bộ.
- Payment chưa xác nhận.
- Số lượng chứng từ lỗi.
- Reconciliation gap.
- Tác động theo pháp nhân/kho/quy trình.

### 15.4. Quy tắc dashboard

- Chỉ số có định nghĩa và đơn vị.
- Hiển thị timestamp và timezone.
- Có bộ lọc môi trường/site/interface.
- Không trộn production với test.
- Có drill-down nhưng kiểm soát quyền.
- Màu sắc có định nghĩa thống nhất.
- Hiển thị stale data nếu nguồn metric ngừng cập nhật.

## 16. Runbook xử lý cảnh báo

Một cảnh báo phải dẫn đến hành động có kiểm soát.

### 16.1. Quy trình chung

1. Nhận alert và xác nhận thời gian/phạm vi.
2. Kiểm tra dashboard và tình trạng phụ thuộc.
3. Đánh giá tác động nghiệp vụ và severity.
4. Mở incident/ticket nếu đạt ngưỡng.
5. Thực hiện bước chẩn đoán được phép trong runbook.
6. Escalate nếu vượt quyền hoặc không đạt thời gian mục tiêu.
7. Theo dõi khôi phục và kiểm tra kết quả nghiệp vụ.
8. Cập nhật incident, người dùng và knowledge nếu có bài học.
9. Đóng incident khi có bằng chứng và owner xác nhận.

### 16.2. Runbook mẫu cho batch thất bại

- Xác định job ID, run ID, lịch và dependency.
- Kiểm tra input, output, error log và số dòng.
- Kiểm tra job trước/sau và trạng thái commit.
- Xác định có xử lý một phần hay không.
- Kiểm tra downstream đã nhận dữ liệu chưa.
- Xác định retry/rerun có an toàn không.
- Xin phê duyệt nếu có nguy cơ duplicate hoặc tác động tài chính.
- Chạy theo hướng dẫn, đối soát và lưu log.

### 16.3. Runbook mẫu cho interface backlog

- Xác định interface, source/target, queue và oldest message.
- Kiểm tra partner availability, endpoint, certificate và network.
- Kiểm tra tốc độ enqueue/dequeue, consumer và error rate.
- Lấy message ID/business key của mẫu lỗi.
- Tra cứu trạng thái ở hệ đích.
- Phân loại transient, business reject, schema, auth hoặc unknown.
- Không replay khi chưa xác minh trạng thái đích.
- Sau xử lý, đối chiếu source/target count và business result.

### 16.4. Runbook mẫu cho dung lượng gần đầy

- Xác định volume/database/tablespace/bucket.
- Kiểm tra tốc độ tăng và thành phần chiếm dung lượng.
- Kiểm tra batch/import/export/log đang chạy.
- Đối chiếu retention và legal hold.
- Dự báo thời gian tới ngưỡng critical.
- Chuyển DBA/storage owner nếu cần mở rộng.
- Chỉ dọn dẹp theo policy đã duyệt.
- Xác minh sau xử lý và cập nhật capacity forecast.

## 17. Incident, problem và change management

Giám sát liên kết với quy trình IT service management.

- **Event:** tín hiệu từ hệ thống.
- **Alert:** event hoặc tập điều kiện cần chú ý.
- **Incident:** gián đoạn hoặc suy giảm dịch vụ cần khôi phục.
- **Problem:** nguyên nhân gốc của một hoặc nhiều incident.
- **Change:** thay đổi được kiểm soát để sửa lỗi, cải tiến hoặc mở rộng.
- **Known error:** problem đã biết nguyên nhân hoặc workaround được xác nhận.

Không biến mọi alert thành incident; cũng không bỏ qua alert chỉ vì chưa có ticket. Alert phải được phân loại theo tác động và ngưỡng.

Sau incident lặp, cần problem record, root-cause analysis, corrective action, owner và due date. Thay đổi threshold, scheduler, query hoặc integration retry policy phải theo change control.

## 18. Trực vận hành và escalation

### 18.1. Mô hình hỗ trợ

| Cấp | Vai trò | Ví dụ |
| --- | --- | --- |
| L1 | Service desk/NOC | Xác nhận alert, kiểm tra runbook cơ bản, tạo ticket |
| L2 | ERP application/functional/DBA/integration | Điều tra chuyên sâu và xử lý trong quyền |
| L3 | Vendor/cloud/platform specialist | Lỗi sản phẩm, nền tảng hoặc hỗ trợ chuyên biệt |
| Business owner | Finance, warehouse, process owner | Đánh giá tác động và quyết định nghiệp vụ |
| Service owner | Chủ dịch vụ ERP | Điều phối ưu tiên, rủi ro và chấp nhận dịch vụ |

### 18.2. Escalation path

- P1: báo ngay incident manager/service owner và nhóm chuyên môn trực.
- P2: chuyển L2 theo SLA, cập nhật business owner.
- P3/P4: xử lý theo hàng đợi và mức ưu tiên.
- Vendor dependency: mở case theo hợp đồng, giữ incident owner nội bộ.
- Business decision: chuyển process owner; kỹ thuật không tự quyết thay nghiệp vụ.

SLA và thời gian phản hồi phải được thống nhất theo hợp đồng/vận hành thực tế. Không tự giả định một thời hạn chung cho mọi tổ chức.

### 18.3. On-call handover

Ca trực bàn giao:

- Incident đang mở và severity.
- Alert đang active.
- Batch/interface có nguy cơ trễ.
- Queue backlog và oldest age.
- Dung lượng gần ngưỡng.
- Change/maintenance sắp diễn ra.
- Vendor case đang chờ.
- Action, owner và deadline.

Không chỉ gửi danh sách ticket; cần ghi tác động, trạng thái mới nhất và hành động tiếp theo.

## 19. Quản lý lịch batch, lịch nghiệp vụ và maintenance window

Lịch kỹ thuật phải phù hợp với giờ nghiệp vụ:

- Giờ nhận đơn và xử lý giao dịch.
- Giờ cut-off ngân hàng/payment.
- Lịch chốt sổ và báo cáo.
- Lịch nhận/xuất hàng và sản xuất.
- Ngày nghỉ, cuối tuần và kỳ cao điểm.
- Cửa sổ maintenance của ERP và đối tác.

Khi thay đổi lịch job, đánh giá concurrency, dependency, tài nguyên, thời gian hoàn tất và tác động tới interface. Không dời batch chỉ để tránh alert nếu làm chậm nghiệp vụ.

## 20. Capacity planning và dự báo tăng trưởng

Capacity planning giúp biết khi nào cần tăng tài nguyên, tối ưu hoặc thay đổi kiến trúc.

### 20.1. Thành phần cần dự báo

- Database data/log/temp.
- Storage và document store.
- CPU/memory/compute quota.
- Network bandwidth và connection.
- Queue/topic và retention.
- Số user đồng thời.
- Số giao dịch, message và batch volume.
- Backup window và thời gian restore.

### 20.2. Phân tích xu hướng

Theo dõi theo ngày, tuần, tháng, cuối kỳ và mùa vụ. Dùng rolling average và peak để tránh dự báo chỉ từ một ngày bất thường.

Ví dụ, nếu dung lượng tăng 8 GB/ngày trong ngày thường nhưng 25 GB/ngày trong tuần chốt sổ, forecast phải tính đến chu kỳ cao điểm.

### 20.3. Headroom

Không vận hành sát 100% capacity. Cần headroom để hấp thụ peak, batch bất thường, tăng trưởng và thời gian xử lý sự cố. Ngưỡng headroom do kiến trúc, service owner và cloud/provider xác định.

### 20.4. Trigger mở rộng

Một trigger có thể gồm:

- Forecast chạm ngưỡng trong khoảng lead time cần để mở rộng.
- P95 latency tăng khi throughput tăng.
- Queue backlog không giảm trong giờ hoạt động.
- Backup/maintenance không còn hoàn tất trong cửa sổ.
- CPU/memory throttling kéo dài.
- Database growth vượt kế hoạch.

Mỗi trigger cần phương án: scale up/out, tối ưu, archive/purge theo policy, điều chỉnh lịch hoặc thay đổi thiết kế.

## 21. Tối ưu hiệu năng có kiểm soát

Khi phát hiện chậm, cần điều tra theo lớp thay vì tăng tài nguyên ngay.

### 21.1. Quy trình điều tra

1. Xác định giao dịch, user role, site và thời điểm.
2. So sánh với baseline và tải cùng thời điểm.
3. Kiểm tra application trace, API và database wait.
4. Kiểm tra batch chạy đồng thời và lock.
5. Kiểm tra network/partner dependency.
6. Xác định bottleneck có bằng chứng.
7. Đề xuất thay đổi và đánh giá rủi ro.
8. Kiểm thử trước, phê duyệt change, triển khai và đo lại.

### 21.2. Các biện pháp thường gặp

- Tối ưu truy vấn/index theo hướng dẫn DBA/vendor.
- Điều chỉnh lịch hoặc concurrency batch.
- Tối ưu payload và phân trang API.
- Xử lý queue backlog và consumer throughput.
- Tăng capacity khi có bằng chứng bottleneck tài nguyên.
- Archive dữ liệu theo retention và chính sách.
- Cải thiện cache hoặc cấu hình runtime khi phù hợp.

Không thay đổi production trực tiếp để thử một giả thuyết. Ghi baseline trước/sau và có phương án rollback.

## 22. Kiểm soát bảo mật trong giám sát

Monitoring có thể thu thập dữ liệu nhạy cảm. Cần:

- Phân quyền xem dashboard/log theo vai trò.
- Mask customer, employee, bank và personal data.
- Không ghi password, token, secret hoặc private key.
- Quản lý certificate/secret expiry và rotate.
- Audit thao tác truy cập/export/xóa log.
- Đồng bộ thời gian và timezone.
- Quy định retention log và legal hold.
- Kiểm soát truy cập vendor/partner.
- Bảo vệ monitoring platform và alert routing.

Log phải đủ để điều tra nhưng không tạo thêm một kho dữ liệu nhạy cảm không kiểm soát.

## 23. Bàn giao từ dự án sang BAU

Bàn giao giám sát cần có tài liệu, quyền, công cụ, người sở hữu và bằng chứng đã diễn tập.

### 23.1. Gói bàn giao tối thiểu

- Service map và application/interface inventory.
- Batch catalog, lịch và dependency.
- Interface catalog, message lifecycle và mapping trạng thái.
- Metric dictionary, SLI/SLO/SLA và threshold.
- Dashboard, alert rules và notification routes.
- Capacity baseline, growth trend và forecast.
- Performance baseline và load profile.
- Runbook cho batch, interface, database, storage và performance.
- Incident/problem/change process.
- On-call rota, contact tree và vendor support details.
- Access matrix và quyền dashboard/log.
- Known issues, risk, limitation và action còn mở.
- Lịch review và owner cho từng tài sản vận hành.

### 23.2. Bàn giao có thực hành

Đội BAU phải thực hiện hoặc quan sát có đánh giá:

- Tra cứu một batch run và xác định output.
- Xử lý một job thất bại theo runbook trong môi trường phù hợp.
- Tra cứu một message từ ERP tới hệ đích.
- Phân loại queue backlog và dead-letter.
- Đọc dashboard capacity và dự báo ngưỡng.
- Phân tích một giao dịch chậm theo trace.
- Tạo incident, escalate và ghi handover.

Không ký bàn giao chỉ vì tài liệu đã được gửi. Cần chứng minh đội nhận có thể dùng dashboard và runbook.

### 23.3. Tiêu chí nghiệm thu

- Tất cả dịch vụ trọng yếu có owner và support route.
- Batch/interface quan trọng có metric, alert và runbook.
- Ngưỡng được duyệt và kiểm tra trong test.
- Dashboard truy cập được bằng quyền BAU.
- Alert routing được thử tới đúng người.
- Capacity/performance baseline được lưu.
- Incident và escalation được diễn tập.
- Known issue và giới hạn được chấp nhận có owner.
- Lịch trực và vendor contact đã xác nhận.
- Service owner ký nhận trách nhiệm.

## 24. Ví dụ vận hành: batch đóng sổ và interface ngân hàng

### 24.1. Bối cảnh

Một doanh nghiệp giả định có batch tạo payment file sau khi Finance duyệt payment proposal. File được gửi qua integration platform tới ngân hàng. ERP nhận trạng thái xử lý sau đó. Quy trình có cut-off ngân hàng vào một giờ đã được Finance phê duyệt.

### 24.2. Tín hiệu cần theo dõi

- Batch payment proposal bắt đầu/hoàn tất đúng lịch.
- Số payment instruction được tạo và số bị reject.
- File được tạo đúng control total và checksum.
- Interface gửi file có trạng thái transport.
- Ngân hàng xác nhận tiếp nhận và kết quả nghiệp vụ.
- ERP cập nhật trạng thái payment.
- Không có file/message trùng.
- Thời gian còn lại tới bank cut-off.

### 24.3. Xử lý khi chưa có ACK

Nếu ERP hiển thị Sent nhưng chưa có ACK cuối:

1. Kiểm tra message ID, file reference và thời điểm gửi.
2. Tra cứu portal/kênh xác nhận của ngân hàng theo quyền.
3. Kiểm tra trạng thái tại integration platform.
4. Nếu ngân hàng đã nhận, chờ hoặc đối soát trạng thái theo quy trình.
5. Nếu chưa rõ ngân hàng đã xử lý hay chưa, giữ trạng thái UNKNOWN.
6. Không gửi lại file chỉ vì ERP chưa nhận ACK.
7. Escalate Finance/Treasury và Integration lead trước cut-off.

### 24.4. Điều kiện đóng incident

Incident chỉ được đóng khi có bằng chứng ngân hàng đã xử lý hoặc từ chối rõ ràng, ERP được cập nhật trạng thái phù hợp, số lượng/giá trị payment được đối chiếu và Finance xác nhận.

## 25. Ví dụ phân tích capacity và hiệu năng

Một dashboard cho thấy:

- Database data volume tăng đều.
- Queue depth tăng trong giờ nhận đơn.
- P95 API tăng khi batch đồng bộ tồn kho chạy.
- CPU không cao nhưng database lock wait tăng.

Không nên kết luận ngay rằng cần thêm CPU. Cần kiểm tra:

1. Batch đồng bộ tồn kho có chạy trùng giờ cao điểm không.
2. Batch có khóa bảng hoặc transaction quá dài không.
3. Queue consumer có tăng đủ capacity không.
4. Query/API có bị chờ database lock không.
5. Có thể điều chỉnh lịch hoặc chia batch không.
6. Sau thay đổi, P95, throughput và backlog có cải thiện không.

Kết quả tối ưu cần có số đo trước/sau, change record và theo dõi sau triển khai.

## 26. Chỉ số vận hành tổng hợp

| Nhóm | Metric | Cách sử dụng |
| --- | --- | --- |
| Batch | Success rate, duration, throughput, deadline miss | Đánh giá lịch và độ ổn định job |
| Interface | ACK rate, latency, oldest message age, DLQ | Phát hiện gián đoạn và backlog |
| Data | Reconciliation gap, duplicate, rejected records | Đánh giá tính đầy đủ và đúng dữ liệu |
| Capacity | Used/free, growth rate, days to threshold | Dự báo thiếu tài nguyên |
| Performance | P95/P99, throughput, error rate, concurrency | Đánh giá trải nghiệm và bottleneck |
| Operations | MTTA, MTTR, alert noise, runbook success | Đánh giá khả năng phản ứng |
| Service | SLO attainment, business process availability | Đánh giá chất lượng đầu cuối |

### 26.1. MTTA và MTTR

- **MTTA (Mean Time to Acknowledge):** thời gian trung bình từ khi alert/incident phát sinh đến khi có người xác nhận tiếp nhận.
- **MTTR (Mean Time to Restore/Resolve):** thời gian trung bình để khôi phục hoặc giải quyết theo định nghĩa tổ chức.

Phải thống nhất điểm bắt đầu/kết thúc và cách tính. Không so MTTR giữa các nhóm nếu severity, lịch dịch vụ và loại sự cố khác nhau mà không điều chỉnh.

## 27. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách kiểm soát |
| --- | --- | --- |
| Chỉ giám sát CPU/RAM | Bỏ sót lỗi nghiệp vụ và interface | Service map và business metric |
| Job SUCCESS được coi là đủ | Output có thể thiếu hoặc sai | Kiểm tra processed/rejected và reconciliation |
| HTTP 200 được coi là xử lý xong | Hệ đích có thể chưa commit nghiệp vụ | Theo dõi ACK và target status |
| Retry vô hạn | Tạo duplicate hoặc tăng tải | Retry budget, idempotency và DLQ |
| Chỉ nhìn queue depth | Bỏ sót message cũ bị kẹt | Oldest message age và throughput |
| Dọn log/file tùy tiện | Mất khả năng phục hồi/kiểm toán | Retention và owner approval |
| Threshold không có baseline | Alert noise hoặc phát hiện muộn | Baseline và review |
| Không có runbook | Alert không dẫn tới hành động | Runbook gắn với từng alert |
| Không có on-call owner | Alert không được xử lý | Rota, backup contact và escalation |
| Scale tài nguyên ngay | Tốn chi phí nhưng không xử lý bottleneck | Điều tra theo lớp |
| Dashboard thiếu timezone | Sai lịch batch và deadline | Hiển thị timestamp/timezone |
| Không bàn giao quyền dashboard | BAU không tự vận hành được | Access validation và hands-on |

## 28. Checklist nghiệm thu giám sát và bàn giao vận hành

- [ ] Service map bao phủ ERP, database, batch, interface, storage, compute và hệ thống ngoài.
- [ ] Mỗi service/interface/job có owner chính và người dự phòng.
- [ ] Batch catalog có lịch, timezone, dependency, deadline và retry policy.
- [ ] Batch metric theo dõi duration, throughput, processed/rejected và business output.
- [ ] Interface catalog có source/target, message lifecycle, owner và SLA.
- [ ] Queue có metric depth, oldest age, throughput, retry và dead-letter.
- [ ] Có đối soát source/target và kiểm soát replay/duplicate.
- [ ] Database/storage/log/queue có capacity baseline và growth trend.
- [ ] Có dự báo thời điểm đạt threshold và trigger mở rộng.
- [ ] Performance baseline có P50/P95/P99, throughput, error rate và tải tham chiếu.
- [ ] Dashboard hiển thị timestamp, timezone, environment và business impact.
- [ ] Alert có mức độ, owner, route, threshold và runbook.
- [ ] Alert routing được thử tới đúng người trực.
- [ ] Incident/problem/change process và escalation path được bàn giao.
- [ ] Runbook batch, interface, capacity và performance đã được review.
- [ ] On-call rota, contact tree và vendor support đã xác nhận.
- [ ] Quyền truy cập dashboard/log phù hợp và dữ liệu nhạy cảm được bảo vệ.
- [ ] Đội BAU thực hành tra cứu batch, message, capacity và performance.
- [ ] Known issue, risk, limitation và action mở có owner/deadline.
- [ ] Service owner và business owner ký nghiệm thu bàn giao.

## 29. Thuật ngữ cần nhớ

| Thuật ngữ | Diễn giải |
| --- | --- |
| Batch | Công việc xử lý theo lô |
| Scheduler | Thành phần lập lịch và kích hoạt job |
| Interface | Kênh trao đổi dữ liệu giữa các hệ thống |
| Queue | Hàng đợi message chờ xử lý |
| Dead-letter queue | Nơi giữ message không xử lý được theo retry policy |
| ACK | Xác nhận tiếp nhận hoặc xử lý theo định nghĩa interface |
| Throughput | Số lượng giao dịch/message xử lý trong một đơn vị thời gian |
| Latency | Độ trễ xử lý hoặc phản hồi |
| Capacity | Khả năng tài nguyên đáp ứng nhu cầu |
| Headroom | Phần năng lực dự phòng |
| Baseline | Mức tham chiếu trong điều kiện xác định |
| SLI | Chỉ số phản ánh chất lượng dịch vụ |
| SLO | Mục tiêu nội bộ cho SLI |
| SLA | Cam kết mức dịch vụ đã thỏa thuận |
| MTTA | Thời gian trung bình tới khi xác nhận tiếp nhận |
| MTTR | Thời gian trung bình tới khi khôi phục/giải quyết |
| BAU | Vận hành thường xuyên sau khi dự án kết thúc |

**Kết quả mong đợi:** Đội BAU có thể nhìn thấy tình trạng batch, interface, dung lượng và hiệu năng trên cùng một bức tranh dịch vụ; nhận cảnh báo có ngữ cảnh; biết ai xử lý, theo runbook nào và khi nào phải escalation. Khi chỉ số kỹ thuật được nối với kết quả nghiệp vụ, dashboard, cảnh báo và quy trình trực vận hành trở thành năng lực bàn giao có thể kiểm chứng, giúp ERP ổn định sau go-live và đáp ứng nhu cầu tăng trưởng.
