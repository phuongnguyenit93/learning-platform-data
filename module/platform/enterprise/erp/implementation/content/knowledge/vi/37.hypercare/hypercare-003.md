# Theo dõi giao dịch không hoàn tất hoặc tích hợp đang treo

## 1. Mục tiêu và bối cảnh Hypercare

Trong dịch vụ **ERP_IMPLEMENTATION**, Hypercare là giai đoạn hỗ trợ tăng cường sau go-live, khi người dùng bắt đầu xử lý giao dịch thật và các nhóm nghiệp vụ, tích hợp, dữ liệu, kỹ thuật cùng theo dõi hệ thống. Một giao dịch có thể được tạo ở ERP nhưng chưa hoàn tất ở hệ thống đích; một thông điệp có thể đã được middleware nhận nhưng chưa được xử lý; hoặc hệ thống đích đã commit nhưng phản hồi chưa quay về. Nếu chỉ nhìn trạng thái trên một màn hình, đội hỗ trợ có thể kết luận sai rằng giao dịch thất bại hoặc đã hoàn tất.

Theo dõi giao dịch không hoàn tất cần nối được trạng thái nghiệp vụ với trạng thái kỹ thuật trên toàn chuỗi. Mục tiêu là phát hiện sớm giao dịch bị dừng, xác định điểm dừng và tác động, giao đúng owner, xử lý an toàn, đối soát kết quả và đóng sự cố bằng bằng chứng.

Bài này hướng dẫn:

- Mô hình hóa vòng đời giao dịch xuyên ERP, middleware và hệ thống ngoài.
- Phát hiện giao dịch không tiến triển, queue backlog và interface mất kết nối.
- Theo dõi tuổi tồn, thời gian xử lý và mức ảnh hưởng tới nghiệp vụ.
- Dùng business key, message ID và correlation ID để truy vết.
- Phân loại lỗi, giao owner và điều phối incident.
- Retry/replay an toàn, tránh tạo giao dịch trùng hoặc làm lùi trạng thái.
- Đối soát nguồn/đích và xác nhận hoàn tất.
- Thiết lập dashboard, cảnh báo, runbook và nhịp điều hành Hypercare.

## 2. Phân biệt giao dịch nghiệp vụ và thông điệp tích hợp

Một giao dịch nghiệp vụ có thể tạo ra nhiều thông điệp và nhiều bước xử lý. Trạng thái thông điệp không đồng nghĩa với trạng thái nghiệp vụ.

| Đối tượng theo dõi | Câu hỏi | Ví dụ |
|---|---|---|
| Business transaction | Công việc nghiệp vụ đã hoàn tất chưa? | Đơn bán đã giao đủ và ghi nhận hóa đơn chưa? |
| ERP document | Chứng từ ERP đang ở trạng thái nào? | Sales order đã tạo, delivery đã post goods issue hay chưa? |
| Integration message | Thông điệp đã gửi/nhận/xử lý tới đâu? | API request đã được middleware nhận hay WMS đã trả response? |
| Queue item | Thông điệp đang chờ, retry hay bị lỗi? | Message nằm trong retry queue 18 phút. |
| Business response | Hệ thống đích đã chấp nhận nghiệp vụ chưa? | WMS trả xác nhận nhận lệnh và số tham chiếu. |

HTTP 200, transport ACK hoặc middleware ACK chỉ chứng minh một tầng giao tiếp đã nhận dữ liệu theo hợp đồng. Chúng không tự chứng minh ERP/WMS/ngân hàng đã commit nghiệp vụ. Tương tự, một message có trạng thái Completed ở middleware chưa chắc toàn bộ quy trình đầu-cuối đã hoàn tất.

## 3. Mô hình vòng đời giao dịch

### 3.1. Trạng thái khái niệm

Mỗi interface có thể dùng tên trạng thái khác nhau. Hypercare nên chuẩn hóa chúng thành một mô hình chung để dashboard và incident team hiểu thống nhất:

| Trạng thái | Ý nghĩa | Điều cần theo dõi |
|---|---|---|
| Created | Giao dịch nghiệp vụ được khởi tạo. | Business key, người tạo, thời điểm. |
| Submitted | Hệ thống nguồn phát yêu cầu. | Message ID, correlation ID, payload/version. |
| Received | Middleware hoặc hệ thống đích đã nhận. | ACK và thời điểm nhận. |
| Queued | Đã lưu chờ xử lý. | Queue age, vị trí, retry count. |
| Processing | Đang xử lý. | Heartbeat, bước hiện tại, thời gian không tiến triển. |
| Committed | Hệ thống đích đã ghi nhận kết quả nghiệp vụ. | Document ID, commit time, trạng thái đích. |
| Response pending | Đích đã xử lý nhưng response chưa về nguồn. | Tra cứu theo business key, không tạo mới. |
| Completed | Các bước cần thiết trong phạm vi giao dịch đã hoàn tất. | Đối soát trạng thái và dữ liệu hai phía. |
| Failed | Có lỗi xác định và chưa hoàn tất. | Error code, owner, action. |
| Unknown/Pending reconciliation | Chưa xác định được kết quả tại một tầng. | Giữ chờ xác minh, không suy luận là thất bại. |
| Cancelled/Rejected | Bị hủy hoặc từ chối theo nghiệp vụ. | Lý do, người quyết định, bước tiếp theo. |

Không ép mọi interface dùng cùng một chuỗi trạng thái kỹ thuật. Mô hình chung là lớp quy đổi để theo dõi; chi tiết trạng thái gốc vẫn phải được lưu để điều tra.

### 3.2. Xác định điều kiện hoàn tất

Với mỗi loại giao dịch, Process Owner và Integration Owner cần định nghĩa:

- Sự kiện bắt đầu và điểm kết thúc.
- Các chứng từ hoặc message bắt buộc.
- Trạng thái ERP và hệ thống ngoài cần đạt.
- Điều kiện ngoại lệ được coi là kết thúc hợp lệ.
- SLA hoặc thời gian kỳ vọng cho từng bước.
- Điều kiện đối soát trước khi đóng.

Ví dụ, đơn bán có thể được coi là hoàn tất ở phạm vi “đẩy đơn sang WMS” khi WMS xác nhận đã tạo lệnh. Nhưng nếu phạm vi theo dõi là “giao hàng”, trạng thái đó chưa phải hoàn tất vì còn picking, goods issue và xác nhận giao hàng.

## 4. Nhận diện giao dịch không hoàn tất hoặc đang treo

### 4.1. Dấu hiệu theo trạng thái

- Submitted nhưng không có Received/ACK trong thời gian quy định.
- Queued nhưng queue age liên tục tăng.
- Processing nhưng không có heartbeat hoặc tiến triển ở bước tiếp theo.
- ERP đã commit nhưng response pending quá SLA.
- Có response kỹ thuật nhưng thiếu business response.
- Nguồn ghi nhận đã gửi nhưng đích không tìm thấy chứng từ.
- Đích đã tạo chứng từ nhưng nguồn vẫn ở trạng thái chưa gửi.
- Một giao dịch có nhiều message retry nhưng không có một kết quả cuối duy nhất.
- Có dead-letter/error queue hoặc message bị giữ do validation.

### 4.2. Phân biệt chậm bình thường với bị treo

Một giao dịch chưa hoàn tất không mặc nhiên là lỗi. Batch cuối ngày, phê duyệt theo cấp hoặc xử lý bất đồng bộ có thể cần thời gian. Cần so sánh:

- Thời gian thực tế với SLA/expected duration.
- Tuổi tồn với phân vị p95/p99 của luồng tương ứng.
- Số giao dịch đang chờ với baseline cùng khung giờ.
- Throughput xử lý và tốc độ queue drain.
- Có tiến triển ở bước hiện tại hay không.
- Có phụ thuộc vào lịch batch, cửa sổ nghiệp vụ hoặc người phê duyệt không.

Chỉ đánh dấu “stalled” khi vượt điều kiện đã định hoặc không có tiến triển trong khoảng thời gian được quy định cho bước đó.

### 4.3. Độ tuổi giao dịch

Nên theo dõi nhiều loại tuổi:

- **Transaction age:** từ lúc nghiệp vụ được tạo tới hiện tại.
- **Queue age:** từ lúc message vào queue tới hiện tại.
- **Step age:** thời gian ở trạng thái/bước hiện tại.
- **Response age:** từ lúc đích commit tới khi nguồn nhận response.
- **Incident age:** từ lúc phát hiện tới khi xử lý xong.

Transaction age dài chưa chắc là lỗi nếu giao dịch đang chờ phê duyệt hợp lệ. Step age hoặc queue age vượt SLA thường giúp xác định chính xác điểm bị kẹt.

## 5. Khóa truy vết: Business Key, Message ID và Correlation ID

### 5.1. Business key

Business key nhận diện một yêu cầu nghiệp vụ, ví dụ số đơn hàng kết hợp hệ thống nguồn, đối tác, pháp nhân hoặc loại thao tác. Khóa cần ổn định qua retry và đủ phân biệt các yêu cầu độc lập.

Không dùng riêng message ID làm khóa nghiệp vụ vì mỗi lần retry có thể có message ID mới. Không dùng một số tham chiếu đơn lẻ nếu nhiều đối tác hoặc pháp nhân có thể dùng cùng giá trị.

### 5.2. Message ID

Message ID nhận diện từng lần truyền. Một business request có thể có nhiều message ID khi retry/replay. Lưu message ID gốc, các attempt ID và quan hệ giữa chúng.

### 5.3. Correlation ID

Correlation ID liên kết log và sự kiện qua các hệ thống. Cần truyền hoặc ánh xạ correlation ID xuyên middleware, ERP và hệ thống ngoài. Nếu hệ thống đích không hỗ trợ cùng ID, lưu bảng liên kết giữa ID nguồn và ID đích.

### 5.4. Bộ dữ liệu truy vết tối thiểu

| Trường | Mục đích |
|---|---|
| Business key | Xác định giao dịch nghiệp vụ. |
| Source/target system | Xác định hai đầu tích hợp. |
| Message ID/attempt ID | Phân biệt từng lần gửi. |
| Correlation ID | Nối log xuyên hệ thống. |
| ERP document ID | Tìm chứng từ đã tạo. |
| Target document/reference | Tìm đối tượng tại hệ thống ngoài. |
| Created/received/commit/response timestamps | Xác định điểm và thời gian bị dừng. |
| Status/error code | Phân loại trạng thái và lỗi. |
| Retry count/queue name | Đánh giá việc thử lại. |
| Owner/incident ID | Điều phối xử lý. |

Log chỉ nên chứa dữ liệu cần thiết để truy vết; tránh ghi thông tin nhạy cảm hoặc toàn bộ payload nếu không cần.

## 6. Theo dõi queue và sức khỏe interface

### 6.1. Chỉ số queue

- Queue depth: số message đang chờ.
- Oldest message age: tuổi của message lâu nhất.
- Arrival rate: tốc độ message đi vào.
- Completion/throughput rate: tốc độ xử lý thành công.
- Retry count và retry rate.
- Dead-letter/error queue count.
- Thời gian xử lý trung bình và p95/p99.
- Tỷ lệ message không có business response.

Queue depth tăng trong vài phút chưa chắc nguy hiểm nếu hệ thống vẫn drain nhanh. Queue depth tăng liên tục, oldest age tăng và throughput giảm là dấu hiệu cần điều tra.

### 6.2. Chỉ số interface

- Connectivity/health check.
- Authentication và authorization failure.
- HTTP/transport error theo mã.
- Timeout và latency.
- Schema/mapping validation error.
- Rate limit/throttling.
- Circuit breaker state nếu có.
- Tỷ lệ request/response không khớp.
- Số business key có trạng thái unknown.

Health endpoint trả OK không đủ chứng minh nghiệp vụ hoạt động. Cần synthetic transaction hoặc kiểm tra một luồng test an toàn theo policy để xác nhận đường đi đầu-cuối.

### 6.3. Phân biệt lỗi kết nối và lỗi nghiệp vụ

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Connectivity | DNS, network, TLS, endpoint unavailable. | Kiểm tra kết nối, chứng thư, firewall và dịch vụ đích. |
| Authentication | Token hết hạn, credential sai. | IAM/Integration Owner xử lý secret và quyền. |
| Technical processing | Timeout, runtime exception, queue worker dừng. | Kiểm tra log, worker, dependency và retry policy. |
| Contract/mapping | Thiếu field, sai code list, schema mismatch. | Sửa mapping/contract, kiểm thử trước replay. |
| Business validation | Đối tác, kỳ, kho hoặc trạng thái không hợp lệ. | Process Owner xác nhận dữ liệu/quy tắc; không retry nguyên trạng vô hạn. |
| Authorization | Service/user không có quyền thao tác. | Security/ERP Owner kiểm tra role và scope. |
| Unknown outcome | Đích có thể đã commit nhưng response mất. | Tra cứu đích theo business key trước khi quyết định retry. |

## 7. Dashboard Hypercare và phân nhóm theo tác động

### 7.1. Dashboard vận hành

Dashboard nên hiển thị:

- Tổng giao dịch mới trong kỳ.
- Số giao dịch Completed, In Progress, Failed và Unknown.
- Số giao dịch vượt SLA theo process/interface.
- Queue depth và oldest message age.
- Top error code và top interface có lỗi.
- Giao dịch critical đang chờ.
- Incident chưa có owner hoặc quá hạn.
- Throughput, retry và tỷ lệ hoàn tất.
- Trend theo giờ/ngày và so sánh với baseline.

### 7.2. Phân lớp theo tác động nghiệp vụ

Không sắp xếp chỉ theo số message lỗi. Phân nhóm:

- **Critical:** chặn thanh toán, ghi sổ, xuất/nhận hàng, payroll, closing hoặc giao dịch có deadline pháp lý.
- **High:** ảnh hưởng đáng kể tới một quy trình/đơn vị, tồn đọng có thể lan rộng.
- **Medium:** có workaround đã kiểm thử, tác động giới hạn.
- **Low:** vấn đề nhỏ, không ảnh hưởng giao dịch trọng yếu.

Dashboard phải cho phép drill-down từ KPI tới business key và chứng từ, với quyền truy cập phù hợp.

### 7.3. Không để dashboard che trạng thái Unknown

Unknown/Pending reconciliation cần là một nhóm riêng. Không cộng nó vào Failed hoặc Completed để làm đẹp tỷ lệ. Giao dịch Unknown cần owner và thời hạn xác minh vì có nguy cơ đích đã commit nhưng nguồn chưa biết.

## 8. Thiết lập SLA, ngưỡng cảnh báo và escalation

### 8.1. SLA theo quy trình

Không dùng một SLA chung cho tất cả interface. Ví dụ:

| Luồng | Thời gian kỳ vọng minh họa | Lý do |
|---|---:|---|
| Tạo đơn đồng bộ | 30 giây | Người dùng cần phản hồi ngay. |
| ERP gửi đơn sang WMS | 2 phút | Kho cần nhận lệnh trong thời gian ngắn. |
| Bank statement batch | Theo lịch ngân hàng | Phụ thuộc cửa sổ xử lý bên ngoài. |
| Job closing | Theo lịch closing | Có thể chạy lâu nhưng cần deadline cụ thể. |
| Phê duyệt PO | Theo policy/working hours | Có thể chờ người phê duyệt hợp lệ. |

Đây là ví dụ; Process Owner và Integration Owner phải xác nhận SLA thực tế, lịch làm việc, ngày nghỉ và dependency.

### 8.2. Ngưỡng cảnh báo tham khảo

| Mức | Điều kiện minh họa | Hành động |
|---|---|---|
| Info | Giao dịch chậm nhưng chưa vượt SLA, queue vẫn drain. | Theo dõi trend. |
| Warning | Step age đạt 80% SLA hoặc oldest queue age gần ngưỡng. | Báo owner, kiểm tra dependency. |
| Major | Vượt SLA hoặc queue tăng liên tục, không có tiến triển. | Tạo incident, giao owner và cập nhật nghiệp vụ. |
| Critical | Quy trình trọng yếu bị chặn, nhiều đơn vị bị ảnh hưởng hoặc có nguy cơ sai/trùng dữ liệu. | Kích hoạt incident bridge và escalation ngay. |

Không dùng ngưỡng phần trăm thay cho điều kiện hard deadline. Một giao dịch payroll hoặc thanh toán sắp tới giờ chốt có thể cần cảnh báo Critical sớm hơn.

### 8.3. Escalation path

1. Monitoring/Service Desk phát hiện và tạo ticket.
2. Integration/ERP support xác định điểm dừng và trạng thái tại nguồn/đích.
3. Functional/Process Owner đánh giá tác động nghiệp vụ.
4. Incident Manager điều phối các nhóm và cập nhật stakeholder.
5. Technical/Integration Lead xử lý nguyên nhân kỹ thuật.
6. Business/Data Owner xác nhận dữ liệu và kết quả.
7. Service Owner/Steering nhận escalation nếu vượt SLA, hard gate hoặc cần quyết định rủi ro.

Mỗi cấp cần thời gian phản hồi, người thay thế và kênh liên hệ được xác định trước go-live.

## 9. Quy trình triage giao dịch bị treo

Khi phát hiện một giao dịch không hoàn tất:

1. Ghi business key, message ID, correlation ID và incident ID.
2. Xác định process, đơn vị, người dùng và deadline bị ảnh hưởng.
3. Kiểm tra trạng thái tại hệ thống nguồn.
4. Kiểm tra middleware: queue, retry, log, mapping và response.
5. Kiểm tra hệ thống đích xem giao dịch đã commit hay chưa.
6. Xác định điểm dừng cuối cùng và timestamp.
7. Phân loại connectivity, technical, contract, business, authorization hay unknown outcome.
8. Chỉ định một incident owner và các resolver group.
9. Chọn hành động: chờ, sửa dữ liệu, sửa mapping, retry, replay, reverse hoặc escalate.
10. Đối soát hai phía và ghi kết quả.
11. Thông báo người dùng, đóng incident khi owner xác nhận.

Không bắt đầu bằng việc bấm retry. Bước đầu tiên là xác định giao dịch đang ở đâu và đích đã thực hiện side effect hay chưa.

## 10. Retry, replay và chống tạo giao dịch trùng

### 10.1. Khi nào được retry?

Retry phù hợp khi:

- Lỗi có tính tạm thời và đã xác định.
- Hệ thống đích chưa commit hoặc contract hỗ trợ idempotency.
- Business key được giữ nguyên.
- Số lần retry, khoảng cách và điều kiện dừng tuân thủ policy.
- Có log attempt và correlation để truy vết.

### 10.2. Khi nào không được retry ngay?

- Kết quả tại đích chưa rõ.
- Đích có thể đã tạo chứng từ nhưng response bị mất.
- Lỗi là business validation hoặc mapping chưa sửa.
- Cùng business key nhưng payload đã thay đổi.
- Giao dịch đã bị hủy/đảo hoặc có xử lý thủ công đang diễn ra.
- Queue nền vẫn đang tự retry.

Trong các trường hợp này, cần tra cứu hoặc đối soát trước. Không tạo business key mới để vượt qua duplicate check.

### 10.3. Retry có kiểm soát

- Giữ business key ổn định.
- Mỗi attempt có message ID riêng.
- Lưu retry count và lý do.
- Dùng backoff/jitter theo policy để tránh tạo tải dồn.
- Có giới hạn retry và dead-letter khi vượt ngưỡng.
- Có cơ chế idempotency ở nơi tạo side effect.
- Ghi người phê duyệt khi replay thủ công.

### 10.4. Replay khác retry

Retry thường là lần thử lại tự động theo policy. Replay là phát lại có chủ đích từ log/queue hoặc vùng lưu trữ, thường cần xác minh phạm vi, sequence, dependency và approval. Replay không được bỏ qua validation hoặc tạo một giao dịch mới không có tham chiếu.

## 11. Đối soát giao dịch nguồn và đích

### 11.1. Các chiều đối soát

- Số lượng business key đã gửi và đã nhận.
- Số chứng từ được tạo tại đích.
- Trạng thái nguồn/đích.
- Số dòng, số lượng, đơn vị và giá trị.
- Đối tác, pháp nhân, kho, tài khoản và kỳ.
- Message bị reject, duplicate, retry hoặc unknown.
- Thời điểm commit và thời điểm response.

### 11.2. Ma trận đối soát

| Nguồn | Middleware | Đích | Kết luận |
|---|---|---|---|
| Submitted | Received | Committed | Có thể response pending; tra cứu và trả kết quả hiện có. |
| Submitted | Queued | Chưa thấy | Đang chờ; kiểm tra queue age và worker. |
| Submitted | Failed mapping | Chưa thấy | Sửa mapping/contract rồi kiểm thử trước replay. |
| Submitted | Completed | Không có chứng từ | Sai lệch cần điều tra; không đóng theo ACK kỹ thuật. |
| Completed | Response lost | Đã có chứng từ | Tra cứu theo business key và đồng bộ response. |
| Không có nguồn tương ứng | Có message ở đích | Có chứng từ | Kiểm tra nguồn phát, replay, duplicate hoặc thao tác ngoài luồng. |

### 11.3. Điều kiện đóng

Chỉ đóng giao dịch khi:

- Trạng thái nghiệp vụ cuối đã xác định.
- Chứng từ nguồn/đích liên kết đúng.
- Số lượng và giá trị khớp theo rule.
- Không còn attempt đang chạy có thể tạo side effect.
- Các lỗi/ngoại lệ đã được xử lý hoặc chấp thuận.
- Evidence và người xác nhận được lưu.

## 12. Runbook xử lý theo nhóm sự cố

### 12.1. Queue backlog

1. Xác định queue/interface và thời điểm bắt đầu tăng.
2. So arrival rate với throughput.
3. Kiểm tra worker, dependency, credential, rate limit và dung lượng queue.
4. Kiểm tra message lỗi đầu hàng đợi có chặn các message sau không.
5. Phân loại message có thể retry và message cần xử lý dữ liệu.
6. Khôi phục worker hoặc dependency theo change/incident procedure.
7. Theo dõi queue drain và oldest age.
8. Đối soát số lượng/giá trị trước khi đóng incident.

Không tăng worker hoặc mở retry đồng loạt nếu hệ thống đích đang quá tải; có thể làm sự cố lan rộng.

### 12.2. Response bị mất sau khi đích commit

1. Dừng retry tạo mới cho business key liên quan.
2. Tra cứu chứng từ tại đích.
3. Xác minh payload và business key.
4. Nếu đã commit, lấy document reference và đồng bộ response theo contract.
5. Nếu chưa commit, xác minh trạng thái cuối rồi mới cho phép retry.
6. Ghi lại liên kết giữa message attempt và document ID.

### 12.3. Lỗi mapping hoặc validation

1. Lưu payload/error evidence theo policy.
2. Xác định field/code list/reference data sai hoặc thiếu.
3. Giao owner dữ liệu/nghiệp vụ xác nhận giá trị đúng.
4. Sửa mapping hoặc master data qua change control.
5. Test trên môi trường phù hợp.
6. Phê duyệt replay đúng message/business key.
7. Đối soát kết quả và cập nhật knowledge base.

### 12.4. Hệ thống ngoài ngừng hoạt động

1. Xác nhận outage và phạm vi interface.
2. Kiểm tra message được lưu bền vững hay có nguy cơ mất.
3. Thông báo Process Owner và đối tác theo incident plan.
4. Giữ queue/retry theo policy, không tạo tải dồn.
5. Khi dịch vụ phục hồi, kiểm tra health và contract.
6. Replay theo thứ tự và business key.
7. Theo dõi duplicate, dead-letter và reconciliation.
8. Chỉ đóng incident khi backlog đã xử lý và giao dịch trọng yếu được xác nhận.

## 13. Phối hợp liên phòng ban trong Hypercare

| Nhóm | Vai trò trong xử lý giao dịch treo |
|---|---|
| Service Desk | Tiếp nhận, ghi incident, xác định tác động và cập nhật người dùng. |
| ERP Functional | Kiểm tra trạng thái chứng từ và quy tắc nghiệp vụ. |
| Integration/Middleware | Truy vết message, queue, mapping, retry và response. |
| Basis/Platform/Operations | Kiểm tra job, worker, tài nguyên, kết nối và khôi phục. |
| Data Owner | Xác nhận master/reference data và kết quả đối soát. |
| Security/IAM | Xử lý quyền service/user và organizational scope. |
| Process Owner | Quyết định nghiệp vụ, ngoại lệ và ưu tiên xử lý. |
| Incident Manager | Điều phối bridge, SLA, escalation và stakeholder update. |

Một giao dịch cần một incident owner điều phối xuyên nhóm. Mỗi resolver group có thể có technical owner riêng, nhưng phải có một người chịu trách nhiệm cập nhật trạng thái cuối cho nghiệp vụ.

### 13.1. Bàn giao ca trực

Khi chuyển ca, ghi:

- Incident ID và business key.
- Trạng thái cuối đã xác minh.
- Điểm dừng và bước tiếp theo.
- Queue/retry đang hoạt động.
- Rủi ro duplicate hoặc side effect.
- Owner hiện tại và người nhận bàn giao.
- Deadline, escalation và lần cập nhật tiếp theo.

Không bàn giao bằng câu “đang xử lý” mà thiếu trạng thái, bằng chứng và hành động tiếp theo.

## 14. Ví dụ thực hành: đơn bán đã tạo nhưng WMS chưa xác nhận

**Tình huống minh họa:** Sau go-live, đơn bán SO-9001 được tạo ở ERP và phát sang WMS. Middleware ghi nhận message MSG-9001, correlation COR-9001. Sau 2 phút, dashboard vẫn hiển thị “In Progress”; WMS chưa có phản hồi. SLA của luồng ERP→WMS trong ví dụ là 2 phút.

### 14.1. Dữ kiện ban đầu

| Thành phần | Trạng thái lúc 10:02 |
|---|---|
| ERP Sales Order | SO-9001 đã commit. |
| Business key | EXT/partner-A/VN01/CREATE/PO-9001. |
| Message ID | MSG-9001. |
| Correlation ID | COR-9001. |
| Middleware | Message đã gửi, chưa có business response. |
| WMS | Chưa tìm thấy lệnh tương ứng khi tra cứu ban đầu. |
| Queue | Không còn ở outbound queue; trạng thái response pending. |

### 14.2. Triage

1. Service Desk tạo incident HYP-1042 và ghi business key, MSG-9001, COR-9001.
2. Integration Support xác nhận middleware đã gửi request và transport ACK đã nhận.
3. ERP Functional xác nhận SO-9001 đã commit, gồm 2 dòng và tổng số lượng 12.
4. WMS Support kiểm tra inbound log và phát hiện worker xử lý đã dừng trước khi tạo lệnh.
5. Operations khôi phục worker theo runbook.
6. Integration Owner xác nhận WMS chưa tạo side effect; giữ nguyên business key và cho phép retry theo policy.
7. WMS nhận lại yêu cầu, tạo đúng một lệnh WM-9001 và trả business response.
8. ERP/middleware cập nhật trạng thái; hai bên đối soát số dòng, số lượng và trạng thái.

### 14.3. Kết quả mong đợi

- Một Sales Order SO-9001 ở ERP.
- Một lệnh WM-9001 ở WMS.
- Tổng số dòng và số lượng khớp giữa hai hệ thống.
- MSG-9001 và các attempt liên quan cùng trỏ về một business key.
- Không có lệnh WMS trùng.
- Incident HYP-1042 chỉ đóng sau khi Process Owner xác nhận đơn đã được WMS tiếp nhận.

### 14.4. Nhánh kiểm tra response bị mất

Trong một lượt test riêng, WMS tạo WM-9002 nhưng response bị mất trên đường về. Khi đó:

- Không retry tạo mới ngay.
- Tra cứu WMS theo business key và xác nhận WM-9002 đã commit.
- Lấy document reference hiện có và đồng bộ response theo contract.
- Xác minh không có WM thứ hai.

Nhánh này khác với tình huống worker chưa tạo lệnh ở phần 14.2. Không cộng kết quả hai nhánh vào cùng một giao dịch.

## 15. Chỉ số Hypercare và nhịp điều hành

### 15.1. KPI vận hành

| Chỉ số | Cách hiểu |
|---|---|
| Completion rate | Tỷ lệ giao dịch hoàn tất trong scope và thời gian đo. |
| SLA breach rate | Tỷ lệ giao dịch vượt SLA. |
| Oldest transaction/queue age | Giao dịch/message tồn lâu nhất. |
| Unknown outcome count | Số giao dịch chưa xác định kết quả tại đích. |
| Retry/replay rate | Tỷ lệ giao dịch cần thử lại hoặc phát lại. |
| Duplicate prevention count | Số lần duplicate được nhận diện/chặn. |
| Dead-letter count | Message cần can thiệp thủ công. |
| Mean time to detect (MTTD) | Thời gian từ phát sinh tới phát hiện. |
| Mean time to resolve (MTTR) | Thời gian từ incident tới khôi phục/đóng. |
| Reconciliation completion | Tỷ lệ giao dịch đã đối soát đủ hai phía. |
| Repeat incident rate | Tỷ lệ sự cố tái diễn cùng nguyên nhân. |

KPI cần phân tách theo process, interface, pháp nhân, đơn vị, severity và khung giờ. Một tỷ lệ hoàn tất chung có thể che một luồng critical đang bị treo.

### 15.2. Nhịp điều hành

- **Liên tục:** monitoring, alert và xử lý critical incident.
- **Đầu ca:** review queue, giao dịch quá SLA, unknown và incident đang mở.
- **Trong ngày:** họp ngắn giữa Service Desk, ERP, Integration, Operations và Process Owner.
- **Cuối ngày:** đối soát tồn đọng, xác nhận giao dịch critical và bàn giao ca.
- **Hàng tuần trong Hypercare:** phân tích trend, repeat incident, root cause và đề xuất chuyển sang support thường xuyên.

Thời gian Hypercare và tần suất họp do dự án quyết định theo số lượng giao dịch, rủi ro và mức ổn định.

## 16. Chuyển từ Hypercare sang vận hành thường xuyên

Chỉ giảm mức hỗ trợ tăng cường khi:

- Không còn giao dịch critical ở trạng thái Unknown hoặc vượt SLA chưa có owner.
- Queue và throughput ổn định qua các chu kỳ nghiệp vụ đại diện.
- Tỷ lệ lỗi/retry nằm trong ngưỡng đã duyệt.
- Reconciliation được thực hiện đầy đủ và không còn chênh lệch trọng yếu.
- Runbook, dashboard, alert và escalation được bàn giao.
- Service Desk/Operations đã được đào tạo và có quyền cần thiết.
- Defect còn lại có owner, fix plan, deadline và risk acceptance hợp lệ.
- Process Owner chấp nhận mức dịch vụ và cơ chế hỗ trợ thường xuyên.

Không chuyển giao chỉ vì hết số ngày Hypercare. Phải dựa trên điều kiện ổn định và bằng chứng vận hành.

## 17. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ nhìn HTTP 200/ACK. | Tưởng giao dịch đã hoàn tất dù đích chưa commit. | Theo dõi business response và trạng thái chứng từ. |
| Chỉ nhìn queue depth. | Bỏ qua message cũ bị treo khi queue nhỏ. | Theo dõi oldest age và step age. |
| Retry ngay khi timeout. | Tạo chứng từ hoặc side effect trùng. | Tra cứu đích theo business key trước. |
| Gộp Unknown vào Failed. | Che khuất giao dịch có thể đã commit. | Theo dõi Unknown/Pending reconciliation riêng. |
| Không có business key/correlation. | Không truy được một giao dịch qua nhiều hệ thống. | Lưu khóa và ID xuyên suốt. |
| Tăng worker khi đích đang quá tải. | Làm backlog và outage nặng hơn. | Kiểm tra throughput, dependency và giới hạn tải. |
| Chỉ giao cho đội tích hợp. | Bỏ sót tác động nghiệp vụ và dữ liệu. | Có incident owner và Process/Data Owner. |
| Đóng incident khi message hết queue. | Chứng từ có thể vẫn chưa đúng hoặc thiếu. | Đối soát trạng thái và dữ liệu hai đầu. |
| Bàn giao ca bằng mô tả chung. | Lặp điều tra hoặc xử lý trùng. | Bàn giao key, status, evidence, owner và next action. |
| Kết thúc Hypercare theo lịch. | Chuyển giao khi hệ thống chưa ổn định. | Dùng exit criteria dựa trên số đo. |

## 18. Checklist theo dõi giao dịch không hoàn tất hoặc tích hợp đang treo

### Theo dõi và phát hiện

- [ ] Định nghĩa trạng thái và điều kiện hoàn tất cho từng quy trình/interface.
- [ ] Có business key, message ID, correlation ID và document reference.
- [ ] Theo dõi transaction age, step age, queue age và response age.
- [ ] Dashboard có throughput, queue depth, oldest age, retry, dead-letter và Unknown.
- [ ] SLA/threshold được xác nhận theo quy trình và deadline nghiệp vụ.

### Triage và xử lý

- [ ] Incident có ID, tác động, owner và resolver group.
- [ ] Đã kiểm tra nguồn, middleware và đích.
- [ ] Đã xác định đích có commit side effect hay chưa.
- [ ] Retry/replay giữ business key và có idempotency.
- [ ] Không xử lý thủ công song song với retry nền.
- [ ] Có escalation và cập nhật người dùng.

### Đối soát và đóng incident

- [ ] Trạng thái nghiệp vụ cuối đã được xác định.
- [ ] Chứng từ, số dòng, số lượng và giá trị khớp.
- [ ] Không còn attempt đang chạy có thể tạo side effect.
- [ ] Unknown và dead-letter có owner, quyết định và bằng chứng.
- [ ] Process Owner xác nhận kết quả trước khi đóng.

### Bàn giao và exit Hypercare

- [ ] Handover ca trực có trạng thái, evidence, deadline và next action.
- [ ] Runbook, dashboard, alert và escalation được bàn giao.
- [ ] Giao dịch critical không còn tồn đọng ngoài ngưỡng.
- [ ] Reconciliation và KPI ổn định qua chu kỳ đại diện.
- [ ] Operations/Service Desk nhận ownership và Process Owner chấp thuận.

**Kết quả cần đạt:** theo dõi Hypercare phải cho biết giao dịch đang ở bước nào, đã dừng bao lâu, ảnh hưởng tới ai và hệ thống đích đã tạo tác động nghiệp vụ hay chưa. Mọi retry/replay phải dựa trên business key, trạng thái đã xác minh và cơ chế chống trùng. Chỉ đóng incident khi chứng từ và dữ liệu hai phía được đối soát, owner nghiệp vụ xác nhận và bằng chứng được lưu; chỉ chuyển sang vận hành thường xuyên khi các điều kiện ổn định đã được chứng minh.
