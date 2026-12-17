# Batch lớn, giao diện tích hợp và tác vụ cuối ngày hoặc cuối kỳ

## 1. Mục tiêu kiểm thử phi chức năng

Trong phạm vi **ERP_IMPLEMENTATION**, doanh nghiệp lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch (fit–gap) đến nghiệm thu và hỗ trợ vận hành. Công việc bao gồm tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. ERP thường xử lý khối lượng lớn giao dịch và tác vụ theo lịch: đồng bộ đơn hàng, nhập/xuất kho, tính giá, phân bổ chi phí, ghi sổ, đối chiếu ngân hàng, tính lương, chạy MRP và đóng kỳ kế toán.

Các luồng này có thể hoạt động đúng với vài chục bản ghi trong SIT nhưng thất bại khi chạy hàng trăm nghìn hoặc hàng triệu bản ghi, khi nhiều người dùng thao tác đồng thời, khi interface đến dồn dập hoặc khi job cuối ngày phải hoàn tất trong một cửa sổ thời gian cố định.

**Kiểm thử phi chức năng (Non-functional Testing)** đánh giá hệ thống đáp ứng các thuộc tính vận hành như hiệu năng, thông lượng, khả năng mở rộng, tính ổn định, độ tin cậy, khả năng phục hồi và mức sử dụng tài nguyên. Với batch lớn, interface và tác vụ cuối ngày/cuối kỳ, kiểm thử phải trả lời:

- Hệ thống xử lý được khối lượng dự kiến và mức tăng trưởng trong cửa sổ cho phép không?
- Khi nhiều job, interface và người dùng trực tuyến chạy cùng lúc, hệ thống có giữ được SLA không?
- Khi mất kết nối, job dừng giữa chừng hoặc message được gửi lặp, dữ liệu có bị mất/trùng không?
- Khi một bước cuối ngày thất bại, có thể tiếp tục từ checkpoint hoặc chạy lại an toàn không?
- Các hệ thống gửi/nhận có giữ đúng thứ tự, trạng thái, khóa đối chiếu và tổng kiểm soát không?
- Quy trình đóng ngày/đóng kỳ có hoàn tất đúng lịch, có thể giải thích và đối soát được không?

**Nguyên tắc:** Không đánh giá thành công chỉ bằng việc job báo Completed hoặc interface trả HTTP 200. Phải kiểm tra đồng thời thời gian, thông lượng, tài nguyên, trạng thái từng bước, tính toàn vẹn dữ liệu, khả năng phục hồi và kết quả nghiệp vụ đầu-cuối.

## 2. Phân biệt batch, interface và tác vụ cuối ngày/cuối kỳ

Ba nhóm có liên quan nhưng có đặc điểm tải và tiêu chí nghiệm thu khác nhau:

| Nhóm | Đặc điểm | Ví dụ ERP | Trọng tâm kiểm thử |
|---|---|---|---|
| **Batch lớn** | Xử lý một tập dữ liệu theo lô, thường có điểm bắt đầu/kết thúc và run ID. | Import đơn hàng, tính giá tồn kho, phân bổ chi phí, migration, mass update. | Volume, throughput, thời gian hoàn tất, commit, restart, duplicate và tài nguyên. |
| **Giao diện tích hợp (interface)** | Trao đổi dữ liệu giữa ERP và hệ thống khác qua API, message, file hoặc CDC. | ERP–WMS, ERP–CRM, ngân hàng, hóa đơn điện tử, MES, HRIS. | Latency, throughput, queue, timeout, retry, ordering, schema và reconciliation. |
| **Tác vụ cuối ngày/cuối kỳ** | Chuỗi job có lịch, phụ thuộc và thời hạn nghiệp vụ. | Chốt tồn kho, định giá, khấu hao, hạch toán subledger, đối chiếu và đóng kỳ. | Cửa sổ xử lý, dependency, cut-off, calendar, recovery, tính đúng và khả năng đóng sổ. |

Một quy trình cuối kỳ thường bao gồm nhiều batch và interface. Ví dụ, trước khi chạy valuation, hệ thống phải nhận đủ movement từ WMS; trước khi đóng GL, các subledger phải hoàn tất posting và reconciliation. Vì vậy, kiểm thử một job riêng lẻ không chứng minh toàn bộ chuỗi close đáp ứng yêu cầu.

## 3. Xác định workload và mô hình tải

### 3.1. Vì sao phải mô hình hóa tải?

Một con số “một triệu bản ghi” chưa đủ để thiết kế kiểm thử. Một triệu dòng master data đơn giản có thể xử lý nhanh hơn một trăm nghìn dòng có nhiều phép tra cứu, kiểm tra tồn kho, tính thuế, ghi sổ và gọi hệ thống bên ngoài.

Workload model mô tả loại giao dịch, khối lượng, kích thước, độ phức tạp, thời điểm phát sinh và mức đồng thời mà hệ thống phải xử lý. Đây là đầu vào để xây dựng test data, cấu hình môi trường, đặt mục tiêu SLA và đánh giá kết quả.

### 3.2. Các chiều cần thu thập

| Chiều workload | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Volume | Có bao nhiêu record, document, line hoặc message? | 1,2 triệu movement/ngày. |
| Payload size | Kích thước trung bình, p95 và tối đa? | Message trung bình 8 KB, file 4 GB. |
| Complexity | Mỗi record cần bao nhiêu lookup, rule, posting hoặc downstream call? | Một invoice có nhiều dòng thuế và phân bổ. |
| Arrival pattern | Dữ liệu đến đều hay theo burst? | WMS gửi dồn sau ca sản xuất. |
| Concurrency | Bao nhiêu job, user, consumer và API request chạy cùng lúc? | 8 batch song song, 600 user online. |
| Data distribution | Dữ liệu tập trung ở pháp nhân, plant, customer hoặc material nào? | 60% movement thuộc một plant lớn. |
| Dependency | Job phụ thuộc dữ liệu, interface hoặc bước nào? | Valuation chờ goods movement hoàn tất. |
| Growth | Khối lượng tăng theo tháng/năm như thế nào? | Tăng 20% mỗi năm theo forecast. |
| Reprocessing | Bao nhiêu bản ghi có thể phải chạy lại? | Replay một ngày giao dịch sau sự cố. |
| Peak window | Thời điểm tải cao nhất là khi nào? | Cuối tháng, cuối quý, ngày trả lương. |

Phải mô hình hóa cả tải bình thường, tải đỉnh và trường hợp bất lợi. Dữ liệu test nên có phân bố gần thực tế, bao gồm bản ghi lớn, quan hệ nhiều-nhiều, nhiều dòng trên một chứng từ, khóa trùng, dữ liệu lỗi và trường hợp một đối tượng bị nhiều tiến trình cập nhật đồng thời.

### 3.3. Các kịch bản workload

- **Average day:** tải ngày làm việc thông thường.
- **Peak day:** ngày có sản lượng/giao dịch cao nhất.
- **Month-end/quarter-end:** khối lượng dồn vào cửa sổ đóng kỳ.
- **Year-end:** xử lý lịch sử, carry-forward và tác vụ năm tài chính.
- **Catch-up:** xử lý backlog sau khi interface hoặc hệ thống downstream ngừng hoạt động.
- **Replay/recovery:** chạy lại dữ liệu sau khi job lỗi hoặc phục hồi từ backup.
- **Growth scenario:** tải dự kiến sau 12–36 tháng theo kế hoạch kinh doanh.

Không chỉ dùng trung bình ngày để suy ra tải đỉnh. Nếu nhiều hệ thống gửi dữ liệu vào cùng một thời điểm, peak arrival rate có thể cao hơn nhiều so với trung bình.

### 3.4. Xác định nguồn số liệu

Ưu tiên workload từ production đã được ẩn danh hoặc tổng hợp, log interface, scheduler history, số lượng chứng từ theo kỳ, báo cáo tăng trưởng và forecast của process owner. Nếu chưa có production history, phải ghi rõ giả định, owner xác nhận và biên độ bất định.

Không tự đặt một volume tùy ý rồi coi đó là yêu cầu đã được business chấp nhận. Workload model cần được business owner, solution architect, DBA/infra và integration owner thống nhất.

## 4. Mục tiêu hiệu năng và chỉ số đo

### 4.1. Throughput và latency

- **Throughput:** số record, document, message hoặc transaction xử lý trong một đơn vị thời gian.
- **Latency:** thời gian từ khi một request/message được phát đến khi có phản hồi hoặc kết quả theo định nghĩa.
- **Batch completion time:** thời gian từ lúc job bắt đầu đến khi toàn bộ bước và đối soát hoàn tất.
- **Queue lag/age:** độ trễ và tuổi của message đang chờ consumer.

Không dùng một chỉ số thay cho chỉ số khác. API có thể trả ACK nhanh nhưng consumer còn backlog nhiều giờ. Batch có thể đạt throughput cao nhưng không hoàn tất đúng cửa sổ vì thời gian chuẩn bị, validation hoặc reconciliation bị bỏ qua.

### 4.2. Phân vị thời gian

Với request/interface, đo p50, p90, p95 và p99 thay vì chỉ trung bình. p95 là mức thời gian mà 95% quan sát không vượt quá; p99 giúp nhìn thấy đuôi chậm có thể ảnh hưởng giao dịch quan trọng.

Với batch, đo:

- Tổng thời gian run.
- Thời gian từng stage.
- Thời gian chờ dependency/lock.
- Thời gian đọc, transform, validate, ghi và commit.
- Thời gian retry/recovery và reconciliation.

### 4.3. Các chỉ số hệ thống

| Nhóm | Chỉ số |
|---|---|
| Ứng dụng | Throughput, latency, error rate, timeout, thread/worker utilization. |
| Database | CPU, memory, IOPS, log/write throughput, lock wait, deadlock, connection pool, query duration. |
| Integration | Queue depth, oldest message age, consumer lag, retry, dead-letter, API rate limit. |
| Batch scheduler | Job duration, start delay, missed schedule, dependency wait, restart count. |
| Hạ tầng | CPU, RAM, disk space, network throughput, storage latency, node health. |
| Dữ liệu | Input/output count, accepted/rejected, duplicate, missing, control totals và reconciliation variance. |

Mỗi chỉ số phải có nguồn đo, cửa sổ lấy mẫu, đơn vị, ngưỡng cảnh báo và owner. Cần đồng bộ thời gian giữa ERP, middleware, database, scheduler và hệ thống nguồn để đối chiếu log.

## 5. Tính thông lượng và cửa sổ xử lý batch

### 5.1. Công thức cơ bản

Thông lượng trung bình cần đạt:

\[
\text{Required throughput}=\frac{\text{Volume}}{\text{Available processing time}}
\]

Nếu có \(V\) bản ghi cần xử lý trong \(T\) giây:

\[
R=\frac{V}{T}\quad\text{records/second}
\]

Ví dụ, một batch có 1.200.000 movement cần hoàn tất trong 3 giờ:

\[
T=3\times60\times60=10.800\text{ giây}
\]

\[
R=\frac{1.200.000}{10.800}\approx111,1\text{ records/second}
\]

Nếu đặt headroom 30% cho tăng trưởng, biến động và overhead, mục tiêu kiểm thử tham chiếu là khoảng:

\[
111,1\times1,3\approx144,4\text{ records/second}
\]

Có thể làm tròn thành 145 records/second trong bài test. Headroom 30% chỉ là giả định minh họa; dự án phải thống nhất mức dự phòng theo forecast, rủi ro và SLA thực tế.

### 5.2. Tính đủ cửa sổ end-to-end

Batch window không chỉ là thời gian transform/load. Tổng cửa sổ có thể gồm:

1. Chờ nguồn chốt dữ liệu và tạo snapshot.
2. Extract hoặc nhận file/message.
3. Kiểm tra schema, control totals và quyền.
4. Transform, lookup, mapping và validation.
5. Ghi dữ liệu, posting hoặc cập nhật trạng thái.
6. Chạy downstream job phụ thuộc.
7. Đối soát, báo cáo lỗi và xử lý ngoại lệ.
8. Dọn dữ liệu tạm, đóng run và thông báo kết quả.

Nếu SLA là “hoàn tất trước 05:00”, phải xác định thời điểm bắt đầu, nguồn nào được phép đến muộn, các bước có thể chạy song song và thời gian dự phòng cho recovery. Không chỉ đo riêng job import rồi kết luận đạt.

### 5.3. Tác động của batch size

Batch size nhỏ có thể giảm thời gian giữ lock và giới hạn lượng dữ liệu phải chạy lại, nhưng tăng số lần commit, overhead và scheduler/message overhead. Batch size lớn giảm overhead cố định nhưng có thể tăng memory, lock duration, transaction log và phạm vi rollback.

Kiểm thử nhiều mức chunk size và commit size, ví dụ 1.000, 5.000, 10.000 records mỗi chunk nếu phù hợp nền tảng. Không mặc định chunk lớn nhất là nhanh nhất. Đo throughput, memory, lock, recovery time và số lượng bản ghi phải replay.

### 5.4. Headroom và năng lực dự phòng

Capacity target nên có headroom cho:

- Tăng trưởng dữ liệu.
- Burst hoặc backlog sau downtime.
- Job chạy lại sau lỗi.
- Tải online đồng thời.
- Chênh lệch hiệu năng giữa môi trường test và production.
- Bảo trì, failover hoặc node tạm thời không sẵn sàng.

Headroom không chỉ là CPU còn trống. Database I/O, connection pool, storage, network, queue partition và license/concurrency limit đều có thể trở thành bottleneck.

## 6. Kiểm thử batch lớn

### 6.1. Full load và incremental load

- **Full load:** xử lý toàn bộ tập dữ liệu trong phạm vi. Thường dùng migration, snapshot hoặc rebuild dữ liệu tổng hợp.
- **Incremental load:** chỉ xử lý phần thay đổi kể từ watermark/checkpoint trước. Dùng cho đồng bộ thường xuyên và cập nhật định kỳ.

Kiểm thử phải xác định:

- Quy tắc chọn dữ liệu và watermark.
- Xử lý record đến muộn hoặc cập nhật lại.
- Cách nhận diện delete/tombstone.
- Quan hệ phụ thuộc giữa header và line.
- Trùng lặp giữa các lần chạy.
- Khả năng chạy lại cùng input mà không tạo tác động kép.

### 6.2. Partitioning và parallel processing

Partitioning chia tập dữ liệu thành các phần có thể xử lý độc lập. Có thể chia theo company code, plant, ngày, range key hoặc hash partition. Khi chọn partition key, cần kiểm tra phân bố dữ liệu và quan hệ nghiệp vụ.

Nếu một plant chiếm phần lớn volume, chia theo plant có thể tạo một partition quá lớn và nhiều partition nhỏ. Đây là data skew. Kiểm thử cần đo thời gian partition chậm nhất, không chỉ throughput trung bình.

Parallel processing có thể tăng throughput nhưng cũng tăng contention trên:

- Cùng master record hoặc số dư.
- Cùng bảng/index và transaction log.
- Sequence/number range.
- Lock của chứng từ hoặc đối tượng tồn kho.
- Connection pool và worker thread.

Tăng số worker không bảo đảm job nhanh hơn. Cần đo điểm bão hòa và mức concurrency tối ưu.

### 6.3. Checkpoint và restart

Checkpoint lưu tiến độ đã hoàn thành để job có thể tiếp tục sau lỗi. Thiết kế cần quy định:

- Checkpoint được ghi sau khi dữ liệu đã commit hay trước?
- Checkpoint gắn với run ID, partition và source offset nào?
- Nếu job dừng giữa commit và checkpoint thì sao?
- Nếu checkpoint tồn tại nhưng output chưa bền vững thì sao?
- Người vận hành có thể restart từ partition/chunk nào?
- Khi chạy lại, dữ liệu đã xử lý có bị ghi thêm lần nữa không?

Checkpoint phải nhất quán với trạng thái commit. Nếu không, job có thể bỏ sót hoặc nhân đôi dữ liệu khi restart.

### 6.4. Commit strategy và lock

Commit quá lớn có thể giữ lock lâu, tăng transaction log và khiến rollback tốn thời gian. Commit quá nhỏ có thể tăng overhead và làm giảm throughput. Kiểm thử phải đo:

- Thời gian mỗi transaction.
- Số bản ghi/transaction.
- Lock wait và deadlock.
- Transaction log growth.
- Rollback duration.
- Khả năng phục hồi khi tiến trình dừng giữa chunk.

Không giảm mức kiểm soát transaction chỉ để đạt tốc độ nếu làm mất tính nguyên tử hoặc gây dữ liệu không nhất quán.

### 6.5. Rerun và idempotency

Một batch có thể được khởi chạy lại do timeout, scheduler retry hoặc người vận hành thao tác. Cần xác định business key và run key:

- Cùng run ID/input/version được chạy lại: trả trạng thái hoặc tiếp tục từ checkpoint theo thiết kế.
- Một record đã commit: không tạo thêm hiệu ứng nghiệp vụ.
- Record lỗi được sửa: chỉ xử lý lại theo chính sách và lưu version.
- Hai run chồng lấn cùng phạm vi: được khóa hoặc điều phối rõ.

Không dựa vào tên file để nhận diện duplicate nếu tên file có thể thay đổi khi gửi lại. Dùng batch ID, source key, content hash hoặc control reference phù hợp.

## 7. Kiểm thử giao diện tích hợp

### 7.1. Các pattern interface

| Pattern | Đặc điểm | Chỉ số/kiểm soát cần kiểm thử |
|---|---|---|
| Synchronous API | Caller chờ response. | Latency, timeout, rate limit, connection pool và lỗi downstream. |
| Asynchronous event/message | Producer gửi, consumer xử lý sau. | Throughput, queue lag, ordering, retry, idempotency và dead-letter. |
| File/batch interface | Trao đổi tệp theo lịch hoặc theo lô. | File size, checksum, encoding, control totals, duplicate và late arrival. |
| CDC | Đồng bộ thay đổi từ nguồn. | Capture lag, ordering, checkpoint, schema evolution và delete. |
| Webhook/callback | Hệ thống gửi thông báo đến endpoint. | Retry policy, signature, duplicate notification và endpoint availability. |

### 7.2. API đồng bộ

Kiểm thử:

- Request rate bình thường, peak và burst.
- Payload nhỏ/lớn và số dòng lặp.
- p95/p99 latency ở tải mục tiêu.
- Timeout phía caller, gateway và downstream.
- Rate limit và hành vi trả 429/Retry-After nếu có.
- Connection pool exhaustion và thread saturation.
- Authentication, token refresh và certificate expiry.
- Response body, error code và correlation ID.

Nếu request timeout sau khi hệ thống đích đã commit giao dịch, caller không được gửi lại một cách mù quáng. Cần idempotency key hoặc truy vấn trạng thái theo business reference.

### 7.3. Message queue và event streaming

Kiểm thử:

- Sustained throughput và burst arrival.
- Consumer lag và queue depth.
- Partition assignment/rebalance.
- Consumer crash trước/sau commit.
- Broker restart hoặc mất kết nối.
- Duplicate, out-of-order và late event.
- Dead-letter và replay.
- Backpressure khi downstream chậm.

Đo tuổi message lâu nhất, không chỉ số lượng message đang chờ. Queue depth nhỏ nhưng message cũ bị kẹt vẫn có thể vi phạm SLA.

### 7.4. File interface

Kiểm thử:

- Kích thước file và số dòng tối đa.
- Encoding, delimiter, quoting và line ending.
- Header/trailer và control totals.
- File rỗng, thiếu cột, cột dư và dòng hỏng.
- File đến muộn, file trùng hoặc file đến sai thứ tự.
- Upload bị gián đoạn và checksum không khớp.
- Đổi tên/di chuyển file sau khi xử lý.
- File lớn được chia part và ghép lại đúng.

Consumer chỉ nên đánh dấu file hoàn tất sau khi kiểm tra integrity và trạng thái xử lý. File đã nhận nhưng chưa import không được coi là dữ liệu đã ghi nhận.

### 7.5. CDC và đồng bộ thay đổi

Kiểm thử watermark, snapshot ban đầu, transaction log retention, capture lag, thứ tự theo đối tượng, update/delete, schema evolution và replay sau khi consumer ngừng. Cần đối chiếu source position/offset với target checkpoint và dữ liệu thực tế.

### 7.6. Retry, timeout và backpressure

Retry cần giới hạn, có backoff/jitter và phân biệt lỗi tạm thời với lỗi nghiệp vụ không thể tự phục hồi. Backpressure phải ngăn producer làm quá tải consumer hoặc downstream. Khi queue đầy, hệ thống cần có hành vi rõ: throttle, reject, buffer hoặc cảnh báo; không âm thầm mất message.

## 8. Kiểm thử tác vụ cuối ngày và cuối kỳ

### 8.1. Đặc điểm của EOD và period-end

**End-of-Day (EOD)** là tập tác vụ xử lý và chốt dữ liệu theo ngày nghiệp vụ. **Period-end** là chuỗi công việc chốt tháng, quý hoặc năm tài chính. Các tác vụ có thể gồm:

- Nhận và xử lý giao dịch còn lại trong ngày.
- Chốt hoặc chuyển trạng thái đơn hàng, xuất/nhập kho.
- Tính giá và định giá tồn kho.
- Khấu hao tài sản.
- Accrual, allocation và revaluation.
- Đối chiếu ngân hàng.
- Ghi sổ các subledger và chuyển bút toán sang GL.
- Intercompany reconciliation.
- Đối chiếu số dư, khóa kỳ và phát hành báo cáo.

Thứ tự thực tế phụ thuộc cấu hình ERP, chính sách kế toán và dependency của doanh nghiệp. Không sao chép một thứ tự chung mà chưa xác nhận với process owner và Finance.

### 8.2. Calendar, business date và timezone

Mỗi pháp nhân có thể dùng lịch làm việc, ngày nghỉ, múi giờ và lịch tài chính khác nhau. Hợp đồng vận hành cần xác định:

- Business date được dùng để chọn giao dịch.
- Cut-off time và timezone của pháp nhân.
- Ngày nghỉ, ngày làm bù và ngày cuối tuần.
- Kỳ tài chính, kỳ đặc biệt và quy tắc chuyển kỳ.
- Giao dịch đến muộn được hạch toán vào ngày nào.
- Timestamp kỹ thuật lưu UTC hay offset; ngày nghiệp vụ giữ theo lịch nào.

Không lấy ngày trên máy chủ làm business date nếu máy chủ chạy UTC hoặc phục vụ nhiều múi giờ. Với tổ chức hoạt động ở nơi có daylight saving time, cần kiểm thử ngày chuyển đổi giờ; với đơn vị không áp dụng DST, vẫn cần kiểm tra lịch và offset được cấu hình nhất quán.

### 8.3. Cut-off và late-arriving transaction

Phải định nghĩa rõ:

- Giao dịch nào thuộc ngày D?
- Giao dịch tạo trước cut-off nhưng hoàn tất sau cut-off thuộc ngày nào?
- Message đến muộn sau khi close bắt đầu được giữ, post vào kỳ sau hay mở lại kỳ?
- Ai có quyền mở lại kỳ và điều kiện gì?
- Giao dịch đã gửi nhưng chưa có kết quả ngân hàng được xử lý ra sao?

Không tự động đổi ngày chứng từ hoặc ngày hạch toán để làm cho batch hoàn tất đúng giờ. Late-arriving transaction phải đi theo chính sách kế toán và audit trail.

### 8.4. Dependency và lịch chạy

Một close calendar cần chỉ ra:

- Job nào là predecessor và successor.
- Điều kiện bắt đầu (success, threshold hoặc approval).
- Job nào được chạy song song.
- Tài nguyên dùng chung và cửa sổ tránh xung đột.
- SLA hoàn tất từng bước và toàn chuỗi.
- Quy tắc skip, retry, rerun và manual intervention.

Ví dụ luồng khái niệm:

~~~~mermaid
flowchart TD
    A[Cut-off giao dịch] --> B[Nhận dữ liệu WMS/CRM/Bank]
    B --> C[Validate và xử lý interface]
    C --> D[Inventory valuation]
    C --> E[AR/AP posting]
    C --> F[Fixed asset depreciation]
    D --> G[Subledger reconciliation]
    E --> G
    F --> G
    G --> H[Intercompany và accrual]
    H --> I[Transfer/Post to GL]
    I --> J[GL reconciliation]
    J --> K[Finance review và close approval]
    K --> L[Close period và phát hành báo cáo]
~~~~

Sơ đồ chỉ minh họa quan hệ phụ thuộc; dự án phải xác nhận sequence thực tế, các nhánh song song và điều kiện đóng.

### 8.5. Khóa kỳ và quyền mở lại

Kiểm thử:

- Người dùng không thể post vào kỳ đã đóng nếu không có quyền.
- Job cuối kỳ không chạy khi predecessor chưa đạt.
- Chỉ role có thẩm quyền mới mở lại kỳ.
- Mở lại kỳ cần lý do, phê duyệt, thời hạn và log.
- Giao dịch điều chỉnh được gắn kỳ/ngày đúng quy định.
- Sau khi mở lại, các báo cáo và reconciliation được chạy lại theo dependency.

Không dùng quyền quản trị kỹ thuật để vượt khóa kỳ mà không có workflow Finance được phê duyệt.

## 9. Kiểm thử dữ liệu và môi trường

### 9.1. Dữ liệu phải đủ lớn và đại diện

Test data cần giữ:

- Phân bố theo pháp nhân, plant, warehouse, customer và vendor.
- Số dòng trên mỗi chứng từ.
- Tỷ lệ record hợp lệ/không hợp lệ.
- Dữ liệu lịch sử và dữ liệu phát sinh trong kỳ.
- Master data có quan hệ phức tạp.
- Giá trị lớn, số thập phân, currency và UOM khác nhau.
- Bản ghi đến muộn, duplicate và outlier.

Không chỉ nhân bản cùng một record nhiều lần nếu điều đó tạo cache hit hoặc phân bố dữ liệu không thực tế. Cần dữ liệu đủ đa dạng để kiểm tra index, partition, join, lock và mapping.

### 9.2. Bảo vệ dữ liệu

Ưu tiên dữ liệu tổng hợp hoặc giả lập. Nếu cần dùng production-derived data, phải mask/tokenize thông tin nhạy cảm, giới hạn người truy cập, bảo vệ file và xóa theo retention. Không đưa password, token, tài khoản ngân hàng đầy đủ hoặc dữ liệu cá nhân không cần thiết vào log/test script.

### 9.3. Tính tương đồng môi trường

Ghi rõ khác biệt giữa môi trường test và production:

- Số node/CPU/RAM.
- Database engine/version, storage và IOPS.
- Network latency và băng thông.
- Middleware/broker partition và throughput quota.
- Scheduler/worker configuration.
- License/concurrency limit.
- Volume và phân bố dữ liệu.
- Cấu hình logging, encryption và monitoring.

Nếu test environment nhỏ hơn production, kết quả cần được diễn giải theo giới hạn. Nếu production có cấu hình lớn hơn nhưng khác kiến trúc, không nhân tuyến tính throughput một cách máy móc.

## 10. Các loại kiểm thử phi chức năng

| Loại kiểm thử | Mục tiêu | Ví dụ |
|---|---|---|
| Baseline | Đo hành vi ở tải chuẩn để có mốc so sánh. | 20% volume dự kiến. |
| Load test | Xác nhận tải mục tiêu trong điều kiện dự kiến. | 1,2 triệu record trong cửa sổ 3 giờ. |
| Volume test | Đánh giá tập dữ liệu lớn và cấu trúc lưu trữ. | Nhiều năm dữ liệu lịch sử. |
| Stress test | Tìm giới hạn và hành vi khi vượt tải. | Tăng worker/request đến khi bão hòa. |
| Spike test | Kiểm tra burst đột ngột. | 10 lần message trong vài phút sau khi mạng phục hồi. |
| Endurance/soak | Kiểm tra ổn định dài hạn. | Chạy workload qua một chu kỳ close mô phỏng. |
| Scalability test | Đánh giá khả năng tăng tài nguyên/worker. | Tăng consumer từ 4 lên 8 rồi 16. |
| Concurrency test | Đánh giá tranh chấp và ảnh hưởng chéo. | Batch valuation chạy cùng người dùng kho. |
| Resilience test | Kiểm tra khi một thành phần lỗi. | Broker hoặc node database tạm ngừng. |
| Recovery test | Kiểm tra khôi phục từ checkpoint/backup. | Restart batch giữa chunk. |
| Failover/DR test | Kiểm tra chuyển vùng hoặc khôi phục dịch vụ. | Chuyển sang node dự phòng. |
| Data integrity test | Xác nhận không mất, trùng hoặc sai dữ liệu. | Control totals và record-level reconciliation. |

Stress test phải có giới hạn an toàn, giám sát và kế hoạch dừng. Không chạy thử vượt tải trên production nếu chưa có phê duyệt, cửa sổ và biện pháp bảo vệ.

## 11. Kịch bản kiểm thử trọng yếu

### 11.1. Batch lớn

- Chạy volume mục tiêu và volume tăng trưởng.
- Dữ liệu phân bố đều và data skew.
- Nhiều partition xử lý đồng thời.
- Một partition thất bại trong khi các partition khác hoàn tất.
- Worker dừng trước commit và sau commit.
- Scheduler trigger cùng job hai lần.
- Hết dung lượng disk hoặc transaction log.
- Database lock/deadlock trong lúc batch chạy.
- Rerun cùng run ID và cùng input.
- Rerun sau khi sửa một nhóm record lỗi.
- Đối chiếu input, accepted, rejected, skipped và output.

### 11.2. Interface

- API đạt tải trung bình, peak và burst.
- Consumer chậm, queue tăng và backpressure được kích hoạt.
- Timeout sau khi downstream đã commit.
- ACK bị mất, message gửi lặp và consumer restart.
- Event đến sai thứ tự hoặc đến muộn.
- File bị cắt, checksum sai hoặc file trùng.
- Schema version mới được gửi cho consumer cũ.
- Credential hết hạn và token refresh.
- Rate limit hoặc downstream unavailable.
- Dead-letter, replay và reconciliation.

### 11.3. EOD/period-end

- Một predecessor hoàn tất muộn.
- Interface không nhận đủ dữ liệu trước cut-off.
- Job bắt đầu đúng lịch nhưng vượt cửa sổ.
- Job thất bại sau khi một số subledger đã post.
- Close bị chạy hai lần do scheduler retry.
- Người dùng post giao dịch trong khi close đang chạy.
- Late transaction đến sau cut-off.
- Một pháp nhân có lịch nghỉ khác các pháp nhân còn lại.
- Kỳ đặc biệt hoặc kỳ năm tài chính.
- Mở lại kỳ và chạy lại các bước phụ thuộc.

### 11.4. Kết hợp tải online và batch

ERP thường phải tiếp tục phục vụ người dùng trong khi batch chạy. Kiểm thử cần đo:

- Thời gian phản hồi của giao dịch online.
- Lock wait và deadlock.
- CPU/IO và connection pool.
- Thời gian hoàn tất batch.
- Queue backlog của interface.
- Mức ảnh hưởng theo module và pháp nhân.

Nếu batch đạt SLA nhưng làm người dùng không thể nhập/xuất kho hoặc ghi nhận hóa đơn, hệ thống vẫn không đạt yêu cầu vận hành tổng thể.

## 12. Kiểm thử lỗi, phục hồi và chạy lại

### 12.1. Fault injection có kiểm soát

Có thể mô phỏng:

- Mất mạng trong khi truyền file hoặc message.
- Broker không sẵn sàng.
- API downstream trả timeout/429/5xx.
- Database restart hoặc failover.
- Worker process bị dừng giữa transaction.
- Disk gần đầy hoặc transaction log tăng nhanh.
- Credential hết hạn.
- Scheduler gửi trigger lặp.
- Một dependency không hoàn tất trong SLA.

Chỉ thực hiện trên môi trường kiểm thử được phép, có giám sát và kế hoạch phục hồi.

### 12.2. Recovery point và recovery time

- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ/quy trình.
- **RPO (Recovery Point Objective):** mức dữ liệu tối đa có thể mất tính theo thời gian hoặc điểm khôi phục.

Với batch, cần xác định RTO/RPO cho job, dữ liệu nguồn, checkpoint và output đã commit. Một job khởi động lại nhanh nhưng phải nhập lại hàng triệu bản ghi thủ công có thể không đáp ứng RTO thực tế.

### 12.3. Ma trận restart

| Điểm lỗi | Hành vi mong đợi |
|---|---|
| Trước khi đọc input | Job có thể khởi động lại từ đầu, không có output nghiệp vụ. |
| Giữa chunk, chưa commit | Chunk chưa hoàn tất được rollback hoặc xử lý lại an toàn. |
| Sau commit, trước checkpoint | Restart nhận diện dữ liệu đã commit, không tạo tác động trùng. |
| Sau checkpoint | Tiếp tục từ checkpoint đã xác nhận và kiểm tra consistency. |
| Sau khi gửi message, trước khi lưu ACK | Dùng idempotency/outbox hoặc truy vấn trạng thái để không gửi hiệu ứng trùng. |
| Consumer commit, trước khi ACK broker | Redelivery không làm lặp tác động nghiệp vụ. |
| Sau khi một subledger post, trước khi GL transfer | Tiếp tục đúng bước còn thiếu; không post subledger lần hai. |

### 12.4. Điều kiện chạy lại

Trước khi rerun:

1. Xác định run ID, input snapshot, partition và checkpoint.
2. Xác định phần nào đã commit và phần nào chưa.
3. Kiểm tra downstream đã nhận hoặc ghi nhận dữ liệu chưa.
4. Chọn rerun toàn bộ, theo partition hay chỉ record lỗi.
5. Xác nhận idempotency và duplicate protection.
6. Phê duyệt nếu rerun ảnh hưởng posting, tồn kho hoặc thanh toán.
7. Chạy lại và đối soát kết quả.

Không xóa log hoặc output cũ để làm sạch trước khi rerun nếu chưa bảo toàn bằng chứng và xác định rõ dữ liệu cần hoàn nguyên.

## 13. Tính toàn vẹn dữ liệu và reconciliation

### 13.1. Đối chiếu số lượng

Với mỗi batch/interface, cần đối chiếu:

\[
\text{Input}=\text{Accepted}+\text{Rejected}+\text{Explicitly skipped}
\]

Chỉ dùng công thức này khi các nhóm loại trừ lẫn nhau và mọi record đều được phân loại. Record đang pending phải được theo dõi riêng, không đưa vào skipped để làm cân bằng tổng.

### 13.2. Đối chiếu giá trị

Đối chiếu tổng amount theo:

- Company code/legal entity.
- Currency.
- Posting date/fiscal period.
- Account hoặc loại giao dịch.
- Plant/material/UOM khi là tồn kho.
- Source batch và target batch.

Không cộng trực tiếp số tiền khác currency hoặc số lượng khác UOM. Cần quy đổi theo tỷ giá/hệ số có hiệu lực và lưu nguồn quy đổi.

### 13.3. Đối chiếu cấp bản ghi

Ngoài control totals, cần chọn hoặc kiểm tra toàn bộ record theo business key:

- Source ID ↔ target ID.
- Document/header ↔ line.
- Message ID/event ID ↔ trạng thái consumer.
- Batch/run ID ↔ output records.
- Posting reference ↔ subledger/GL.

Control total có thể khớp dù hai bản ghi bị tráo hoặc cùng một bản ghi bị mất và bản ghi khác bị nhân đôi. Với dữ liệu trọng yếu, cần record-level matching hoặc hash/checksum theo phạm vi phù hợp.

### 13.4. Đối soát cuối ngày/cuối kỳ

Ví dụ các đối chiếu:

- WMS movement so với inventory movement trong ERP.
- AR/AP subledger so với tài khoản kiểm soát GL.
- Sao kê ngân hàng so với payment/receipt clearing.
- Fixed asset register so với GL depreciation.
- Intercompany receivable so với payable.
- Số lượng tồn kho và giá trị theo plant/storage location.
- Số batch hoàn tất so với scheduler run và exception log.

Mọi chênh lệch cần có variance ID, owner, nguyên nhân, số tiền/số lượng, trạng thái xử lý và thời hạn. Không đóng close chỉ vì job đã chạy hết nếu reconciliation còn chênh lệch trọng yếu chưa được xử lý hoặc phê duyệt.

## 14. Monitoring và khả năng quan sát

### 14.1. Dashboard batch

Dashboard nên hiển thị:

- Run ID, job name, version và input snapshot.
- Start/end time, duration và stage duration.
- Volume đầu vào, đã xử lý, accepted, rejected, skipped, pending.
- Throughput hiện tại và dự báo thời gian hoàn tất.
- Worker/partition status và partition chậm nhất.
- CPU, memory, DB I/O, lock, disk và transaction log.
- Retry, restart, failure reason và checkpoint.
- Reconciliation status và variance.

### 14.2. Dashboard interface

- Interface ID, producer, consumer và schema version.
- Message/file count, payload size và throughput.
- Queue depth, oldest age và consumer lag.
- Latency p50/p95/p99.
- Success, reject, retry và dead-letter.
- API rate limit, timeout và downstream health.
- Source/target key và reconciliation status.

### 14.3. Dashboard EOD/period-end

- Business date và pháp nhân.
- Close run ID và trạng thái toàn chuỗi.
- Predecessor/dependency status.
- Job start, finish, duration và remaining window.
- Job trễ, lỗi, đang chờ và cần can thiệp.
- Subledger/GL reconciliation.
- Ngoại lệ chưa xử lý và người chịu trách nhiệm.
- Quyết định close approval và thời điểm khóa kỳ.

### 14.4. Log và correlation

Mỗi batch/interface/close run nên có ID để liên kết log xuyên hệ thống. Ghi nhận timestamp có timezone hoặc UTC, nhưng giữ business date riêng. Log cần che secret và dữ liệu nhạy cảm; quyền truy cập log cũng phải được phân quyền.

Alert nên phân biệt:

- Job chưa bắt đầu đúng lịch.
- Job có nguy cơ vượt cửa sổ.
- Throughput giảm bất thường.
- Queue backlog/oldest age vượt ngưỡng.
- Dead-letter hoặc error rate tăng.
- Disk/DB log gần đầy.
- Dependency không hoàn tất.
- Reconciliation variance vượt ngưỡng.

Alert phải có owner, severity, hướng dẫn và escalation. Quá nhiều cảnh báo không có hành động sẽ làm giảm khả năng phát hiện sự cố thật.

## 15. Tối ưu hiệu năng và quản lý bottleneck

### 15.1. Xác định bottleneck

Không tối ưu theo cảm giác. Dùng profile và metrics để xác định bottleneck nằm ở:

- CPU/application logic.
- Database query, index, lock hoặc transaction log.
- Network/middleware.
- Storage I/O.
- Serialization/deserialization.
- API rate limit/downstream.
- Data skew hoặc partition imbalance.
- Scheduler/dependency wait.

Tối ưu một thành phần có thể chuyển bottleneck sang thành phần khác. Sau mỗi thay đổi phải chạy lại workload tương đương và kiểm tra correctness.

### 15.2. Các hướng tối ưu có thể kiểm thử

- Chọn batch/chunk/commit size phù hợp.
- Tối ưu query, index và bulk operation.
- Giảm lookup lặp bằng cache có kiểm soát.
- Partition theo khóa có phân bố tốt.
- Giới hạn concurrency tại điểm bão hòa.
- Dùng asynchronous processing cho tác vụ không cần phản hồi tức thời.
- Áp dụng backpressure và rate limit.
- Tách workload nặng khỏi giờ cao điểm nếu nghiệp vụ cho phép.
- Giảm payload và chỉ truyền trường cần thiết.
- Xử lý incremental thay vì full scan khi phù hợp.

Không tắt validation, audit, security hoặc reconciliation để đạt throughput. Nếu cần thay đổi mức kiểm soát, phải có phê duyệt rủi ro và kiểm soát bù.

### 15.3. So sánh trước và sau

Mỗi tối ưu cần ghi:

- Baseline và workload.
- Cấu hình trước/sau.
- Throughput, latency, batch duration.
- Tài nguyên và contention.
- Error/retry/recovery.
- Kết quả data reconciliation.
- Tác động đến workload online.

Một thay đổi chỉ được coi là cải thiện khi tăng năng lực mà không làm giảm tính đúng, an toàn và khả năng phục hồi.

## 16. Vai trò và quản trị kiểm thử

| Vai trò | Trách nhiệm |
|---|---|
| Business/process owner | Xác nhận volume, cut-off, close calendar, SLA và tiêu chí nghiệp vụ. |
| Test manager/QA | Lập strategy, scenario, dữ liệu, điều phối và sign-off kiểm thử. |
| Solution/integration architect | Xác định pattern, dependency, capacity và failure handling. |
| Application/module owner | Cung cấp cấu hình, batch logic, job dependency và cách restart. |
| DBA/Infrastructure | Theo dõi database, storage, network, capacity và backup/restore. |
| Middleware/API owner | Cấu hình broker, API gateway, retry, queue và monitoring. |
| Data owner/steward | Xác nhận dữ liệu, control totals, mapping và reconciliation. |
| Finance/controller | Xác nhận posting, period close và số liệu cuối kỳ. |
| Operations/SRE | Runbook, alert, incident, recovery và trực vận hành. |
| Security/IAM | Quyền truy cập, credential, log và kiểm soát môi trường. |

Test plan phải nêu ai được phép tạo tải, ai phê duyệt fault injection, ai có quyền dừng test và ai xác nhận dữ liệu sau recovery. Không chạy load/stress trên môi trường dùng chung hoặc production khi chưa có phê duyệt và cửa sổ kiểm soát.

## 17. Quy trình thực hiện một vòng kiểm thử

### 17.1. Chuẩn bị

1. Thu thập SLA, batch window, close calendar và forecast.
2. Xây workload model theo average, peak, growth và recovery.
3. Xác định test environment, giới hạn và khác biệt với production.
4. Tạo dữ liệu đại diện và bảo vệ dữ liệu nhạy cảm.
5. Xác định metrics, thresholds, monitoring và log IDs.
6. Viết scenario, expected result, stop condition và rollback.
7. Phê duyệt lịch test với các đội liên quan.

### 17.2. Thực thi

1. Chạy baseline ở tải thấp.
2. Tăng dần volume/concurrency theo workload model.
3. Chạy tải mục tiêu trong cửa sổ dự kiến.
4. Kết hợp batch với user online và interface.
5. Thực hiện spike/stress/soak trong giới hạn được duyệt.
6. Mô phỏng lỗi và phục hồi tại checkpoint đã chọn.
7. Chạy lại các job/interface và kiểm tra idempotency.
8. Đối soát dữ liệu và đo recovery time.

### 17.3. Phân tích và báo cáo

Báo cáo phải nêu:

- Workload thực tế so với workload dự kiến.
- Kết quả từng KPI và ngưỡng chấp nhận.
- Bottleneck và thời điểm xuất hiện.
- Tác động đến online transaction.
- Lỗi, retry, queue lag và job miss.
- Kết quả restart/recovery và reconciliation.
- Khác biệt môi trường và giới hạn kết luận.
- Defect, owner, workaround và kế hoạch khắc phục.

Không chỉ báo cáo “test passed” mà thiếu dữ liệu, cấu hình và điều kiện chạy. Kết quả không thể tái lập sẽ khó dùng làm căn cứ capacity hoặc Go/No-Go.

## 18. Điều kiện nghiệm thu phi chức năng

Các ngưỡng cụ thể phải được dự án và process owner phê duyệt. Bộ tiêu chí tham chiếu:

| Nhóm | Điều kiện nghiệm thu |
|---|---|
| Volume/throughput | Xử lý workload mục tiêu và headroom trong thời gian cho phép. |
| Batch window | Toàn bộ chuỗi gồm validation, downstream và reconciliation hoàn tất trước cut-off. |
| Interface latency | p95/p99 và queue lag đáp ứng SLA đã thống nhất. |
| Concurrency | Batch không làm online workload vượt ngưỡng chấp nhận. |
| Stability | Soak test không có memory leak, queue growth hoặc degradation bất thường. |
| Resilience | Retry, timeout, duplicate và failover không làm mất/trùng giao dịch. |
| Recovery | Restart từ checkpoint hoặc restore đáp ứng RTO/RPO. |
| Data integrity | Control totals, record-level matching và reconciliation đạt. |
| EOD/period close | Dependency, calendar, late transaction và close approval được kiểm soát. |
| Operations | Dashboard, alert, runbook, owner và escalation sẵn sàng. |
| Security | Test data, credential, log và quyền truy cập được bảo vệ. |

Không nghiệm thu nếu job đạt thời gian nhưng có record mất/trùng; hoặc dữ liệu đúng nhưng không thể hoàn tất trước cut-off; hoặc batch đạt SLA nhưng gây gián đoạn giao dịch online vượt mức đã duyệt.

## 19. Ví dụ xuyên suốt: batch tích hợp và đóng ngày

### 19.1. Bối cảnh giả định

Một doanh nghiệp nhận movement kho từ WMS, đơn bán từ CRM và giao dịch ngân hàng trong ngày. Cuối ngày, ERP phải:

1. Nhận và validate dữ liệu nguồn.
2. Cập nhật movement và trạng thái đơn.
3. Chạy valuation và posting các subledger.
4. Đối chiếu số lượng/giá trị với nguồn.
5. Chuyển bút toán sang GL.
6. Hoàn tất báo cáo EOD trước giờ cut-off đã thống nhất.

Giả định workload kiểm thử:

- 1.200.000 movement/event trong ngày.
- Cửa sổ xử lý mục tiêu 3 giờ.
- Có tải online đồng thời từ kho và tài chính.
- Một phần event có thể gửi lại sau timeout.
- Mỗi event có source key và event ID; receipt/movement đã xử lý phải được deduplicate.

Đây là dữ liệu minh họa để thiết kế bài test, không phải SLA mặc định cho ERP.

### 19.2. Mục tiêu đo

Throughput trung bình tối thiểu theo phép tính:

\[
\frac{1.200.000}{10.800}\approx111,1\text{ records/second}
\]

Với giả định headroom 30%, đặt mục tiêu kiểm thử tham chiếu khoảng 145 records/second. Tuy nhiên, job chỉ đạt nếu:

- Hoàn tất toàn chuỗi trong 3 giờ.
- Queue không còn backlog vượt SLA.
- Không mất hoặc tạo duplicate movement.
- Online user vẫn đạt ngưỡng response time.
- Subledger/GL và WMS/CRM/bank reconciliation đạt.

### 19.3. Kịch bản lỗi

Trong lúc batch đang xử lý:

- Một consumer WMS bị restart sau khi ghi movement vào ERP nhưng trước khi ACK.
- Broker gửi lại event.
- Một partition chứa plant có volume lớn hơn nhiều partition khác.
- Job valuation phải chờ movement hoàn tất.
- Một message ngân hàng đến muộn sau cut-off.

Hành vi mong đợi:

1. Event gửi lại được nhận diện theo event/business key và không tăng tồn kho lần hai.
2. Consumer khôi phục từ checkpoint; partition đã commit không tạo tác động kép.
3. Data skew được phát hiện qua thời gian partition chậm nhất và có phương án phân bổ phù hợp.
4. Valuation chỉ bắt đầu khi dependency movement đạt điều kiện.
5. Message ngân hàng đến muộn đi theo chính sách late transaction; không tự đổi business date hoặc mở kỳ.
6. Close report hiển thị rõ pending/exception thay vì báo hoàn tất giả.

### 19.4. Bằng chứng nghiệm thu

- Run ID và workload manifest.
- Input/output count theo source, plant và business date.
- Throughput, batch duration và stage duration.
- CPU, DB I/O, lock, network và queue metrics.
- Duplicate/retry/dead-letter log.
- Checkpoint/restart evidence.
- WMS/CRM/bank reconciliation.
- Subledger-to-GL control totals.
- Online response time trong lúc batch chạy.
- Danh sách exception và quyết định xử lý.

## 20. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ test với vài nghìn record. | Không phát hiện bottleneck khi volume tăng. | Dùng workload model average/peak/growth. |
| Chỉ đo thời gian một job. | Bỏ qua dependency, validation và reconciliation. | Đo end-to-end batch window. |
| Chỉ dùng throughput trung bình. | Che giấu tail latency và partition chậm. | Đo p95/p99, oldest age và slowest partition. |
| Tăng worker vô hạn. | Lock contention, DB saturation và throughput giảm. | Tìm điểm bão hòa bằng scalability test. |
| Không test retry sau commit. | Tạo duplicate khi ACK mất. | Fault injection và idempotency test. |
| Chạy lại toàn bộ batch không đối soát. | Ghi trùng hoặc bỏ sót dữ liệu. | Checkpoint, run ID và record-level reconciliation. |
| Coi ACK là hoàn tất nghiệp vụ. | Queue còn backlog nhưng dashboard báo thành công. | Theo dõi business status và reconciliation. |
| Không tính lịch và cut-off theo pháp nhân. | Close sai ngày hoặc trễ hạn. | Calendar, timezone và business date rõ ràng. |
| Chỉ test batch khi hệ thống rảnh. | Không thấy ảnh hưởng đến user online. | Concurrent workload test. |
| Dữ liệu test quá đồng nhất. | Kết quả không phản ánh join, skew và lock thực tế. | Dùng data distribution đại diện. |
| Bỏ qua late-arriving transaction. | Ghi nhận sai kỳ hoặc mở lại kỳ ngoài kiểm soát. | Định nghĩa cut-off và exception policy. |
| Chỉ kiểm tra tổng số. | Record sai/trùng có thể bị che bởi tổng khớp. | Control totals và record-level matching. |

## 21. Checklist và bài tập áp dụng

### 21.1. Checklist workload và hiệu năng

- [ ] Volume, payload size, complexity, peak, concurrency và growth được xác nhận.
- [ ] Có workload average, peak, month-end/year-end và catch-up.
- [ ] SLA throughput, latency, batch window và queue lag được phê duyệt.
- [ ] Headroom và capacity assumptions được ghi rõ.
- [ ] Test data có phân bố đại diện, quan hệ và data skew.
- [ ] Môi trường test và khác biệt với production được ghi nhận.
- [ ] Có monitoring ứng dụng, DB, middleware, scheduler và hạ tầng.

### 21.2. Checklist batch và interface

- [ ] Full/incremental, watermark và delete handling được xác định.
- [ ] Chunk/partition/parallelism/commit size được kiểm thử.
- [ ] Checkpoint và restart không mất/trùng dữ liệu.
- [ ] Retry, timeout, idempotency, ordering và dead-letter được kiểm thử.
- [ ] File integrity/schema/API limit/queue backlog được kiểm tra.
- [ ] Có run ID, message ID, source/target key và correlation.
- [ ] Có reconciliation theo số lượng, giá trị và bản ghi.

### 21.3. Checklist EOD/period-end

- [ ] Business date, timezone, cut-off và calendar theo pháp nhân được xác định.
- [ ] Job dependency, predecessor, successor và parallelism được lập.
- [ ] Late transaction, missed schedule và job rerun có chính sách.
- [ ] Close chỉ chạy khi điều kiện đầu vào đạt.
- [ ] Subledger, GL, bank, inventory và intercompany được đối chiếu.
- [ ] Quyền khóa/mở kỳ và approval được kiểm thử.
- [ ] Toàn chuỗi hoàn tất trong cửa sổ và có recovery buffer.

### 21.4. Bài tập

Một doanh nghiệp có 2.000.000 movement cần xử lý trong cửa sổ 4 giờ trước khi chạy inventory valuation và chuyển số liệu sang GL. WMS gửi event liên tục; vào cuối ca, một đợt backlog lớn được đẩy lên. Trong lần test:

1. Batch đạt 140 records/second trong giờ đầu nhưng giảm còn 90 records/second khi 500 người dùng ERP cùng thao tác.
2. Một consumer ghi dữ liệu vào ERP rồi bị dừng trước khi gửi ACK; broker gửi lại message.
3. Partition của plant P100 mất gấp ba thời gian các partition khác.
4. Inventory valuation bắt đầu khi một partition movement vẫn đang Pending.
5. Một số message ngân hàng đến sau cut-off.

Hãy trả lời:

1. Throughput tối thiểu cần đạt để xử lý 2.000.000 movement trong 4 giờ là bao nhiêu? Nêu cách xác định headroom.
2. Vì sao kết quả 140 records/second trong giờ đầu chưa đủ chứng minh batch đạt SLA?
3. Cần kiểm tra và xử lý thế nào để message được gửi lại không làm tăng tồn kho hai lần?
4. Những nguyên nhân nào có thể làm partition P100 chậm hơn và cần đo chỉ số nào?
5. Điều kiện nào phải đạt trước khi inventory valuation được chạy?
6. Xử lý message ngân hàng đến muộn theo nguyên tắc nào?
7. Nêu bằng chứng cần có để nghiệm thu hiệu năng, khả năng phục hồi và tính đúng của close.

### 21.5. Gợi ý tự đối chiếu

1. Bốn giờ là 14.400 giây. Throughput trung bình tối thiểu = 2.000.000 / 14.400 ≈ **138,9 records/second**. Headroom được xác định theo tăng trưởng, burst, recovery, tải online và mức dự phòng do business/architecture owner duyệt. Ví dụ headroom 25% sẽ cho mục tiêu khoảng 174 records/second; đây là giả định minh họa.
2. Throughput giảm còn 90 khi có 500 user nghĩa là tải cạnh tranh làm batch không giữ được năng lực. Cần đo cả cửa sổ đủ 4 giờ, tổng volume, online latency, DB lock/I/O, queue và thời gian các bước phụ thuộc.
3. Consumer dùng event ID/business key và idempotency/inbox record. Nếu event đã commit nhưng ACK mất, lần redelivery phải trả kết quả/trạng thái đã xử lý, không tạo material movement thứ hai. Đối chiếu source event với target movement trước khi correction.
4. Có thể do data skew, khóa cạnh tranh, plant có nhiều dòng, lookup/index, I/O hoặc dependency riêng. Đo record count, throughput, CPU, DB query/lock, partition lag và thời gian từng stage cho P100 so với partition khác.
5. Tất cả movement trong phạm vi valuation phải hoàn tất hoặc được phân loại exception theo policy; partition status phải đạt, control totals/reconciliation phù hợp và không còn pending có thể làm sai số lượng/giá trị. Dependency gate không được chỉ dựa vào job-level success.
6. Tra cứu trạng thái gốc, xác định business date/cut-off và quy tắc late transaction được Finance phê duyệt. Không tự sửa ngày chứng từ hoặc post vào kỳ đã đóng; có thể giữ pending hoặc xử lý kỳ tiếp theo theo chính sách và audit trail.
7. Workload manifest, cấu hình môi trường, throughput/latency/batch duration, resource metrics, queue/partition metrics, checkpoint/restart evidence, duplicate/retry logs, record-level reconciliation, control totals, close dependency status, late transaction exceptions và sign-off của process owner/Finance.

**Điểm cần ghi nhớ:** Kiểm thử batch lớn, interface và tác vụ cuối ngày/cuối kỳ phải dùng workload đại diện, đo cả tải đỉnh và tải đồng thời, kiểm tra toàn bộ cửa sổ nghiệp vụ và mô phỏng lỗi tại các điểm commit/ACK/checkpoint. Một kết quả nhanh nhưng mất dữ liệu, tạo duplicate hoặc đóng kỳ khi dependency chưa hoàn tất là thất bại. Nghiệm thu chỉ khi hiệu năng, tính đúng, khả năng phục hồi, đối soát và vận hành đều đạt tiêu chí đã được phê duyệt.
