# Tải giao dịch, người dùng đồng thời và thời gian đáp ứng

## 1. Mục tiêu và bối cảnh

Trong triển khai ERP, hiệu năng giao dịch ảnh hưởng trực tiếp tới khả năng tiếp nhận đơn hàng, ghi nhận kho, xử lý hóa đơn, phê duyệt, thanh toán và đóng sổ. Khi số người dùng và hệ thống tích hợp tăng, một thao tác đơn lẻ có thể nhanh trong môi trường ít tải nhưng chậm hoặc thất bại khi nhiều yêu cầu đến cùng lúc. Tải không chỉ đến từ người dùng đang mở màn hình; còn có API đối tác, event consumer, batch, scheduler, báo cáo, job nền và các lần retry sau timeout.

Kiểm thử phi chức năng cần chứng minh hệ thống đáp ứng được mức tải dự kiến, xử lý đồng thời an toàn, phản hồi trong thời gian chấp nhận được và phục hồi hàng đợi sau khi tải dừng. Với ERP, phép đo phải đi cùng tính đúng đắn nghiệp vụ. Một bài test có thời gian phản hồi tốt nhưng tạo đơn trùng, bỏ sót dòng, làm lùi trạng thái hoặc trả nhầm kết quả cho đối tác thì không đạt.

Bài học này tập trung vào ba nhóm mục tiêu:

- **Tải giao dịch:** số yêu cầu hệ thống tiếp nhận và xử lý trong một đơn vị thời gian, cùng khối lượng dữ liệu và số tác động nghiệp vụ được tạo.
- **Người dùng đồng thời:** nhiều người hoặc client cùng thực hiện thao tác, có thể tranh chấp cùng chứng từ, khóa nghiệp vụ, tài nguyên hoặc quyền.
- **Thời gian đáp ứng:** khoảng thời gian từ lúc hệ thống nhận yêu cầu đến khi trả kết quả ở tầng đã định nghĩa, bao gồm xử lý nghiệp vụ chứ không chỉ nhận kết nối.

Sau bài học, người học có thể:

- Chuyển yêu cầu nghiệp vụ thành workload model và SLO có thể đo.
- Phân biệt request rate, throughput, concurrency, latency và queue drain.
- Thiết kế load, stress, spike, soak và concurrency test.
- Tạo dữ liệu kiểm thử có khóa và phân bố gần với vận hành thật.
- Đo response time theo p50/p95/p99 và phân rã theo từng lớp.
- Kiểm tra idempotency, duplicate request và kết quả không rõ sau timeout.
- Kiểm tra tranh chấp cập nhật, version conflict và quyền ở thời điểm commit.
- Đánh giá capacity, điểm bão hòa và hành vi phục hồi.
- Xây dựng test evidence, tiêu chí nghiệm thu và runbook.

## 2. Phân biệt các khái niệm hiệu năng

Các thuật ngữ thường bị dùng thay thế cho nhau nhưng đo các khía cạnh khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Request rate / arrival rate | Số yêu cầu đến trong một đơn vị thời gian | 20 request/giây |
| Throughput | Số yêu cầu hoặc giao dịch hoàn tất trong một đơn vị thời gian | 18 kết quả nghiệp vụ/giây |
| Concurrency | Số yêu cầu hoặc phiên đang được xử lý cùng lúc | 60 request in-flight |
| Latency / response time | Thời gian từ mốc bắt đầu đã định nghĩa đến mốc kết thúc | 1,8 giây |
| Queue wait | Thời gian yêu cầu chờ worker, connection hoặc scheduler | 400 ms |
| Processing time | Thời gian thực thi bên trong ứng dụng/dịch vụ/database | 1,2 giây |
| Backlog | Số yêu cầu đã nhận nhưng chưa xử lý xong | 250 message |
| Drain time | Thời gian để xử lý hết backlog sau khi dừng gửi | 45 giây |
| Error rate | Tỷ lệ yêu cầu kết thúc bằng lỗi theo phân loại | 0,2% |
| Business success rate | Tỷ lệ yêu cầu tạo ra kết quả nghiệp vụ đúng | 99,9% |

Request rate là tốc độ yêu cầu đến; throughput là tốc độ kết quả hoàn tất. Nếu yêu cầu đến nhanh hơn năng lực xử lý, backlog tăng. Khi dừng gửi, hệ thống cần một khoảng thời gian để xử lý phần còn tồn. Vì vậy, chỉ đo throughput trong lúc đang gửi là chưa đủ.

### 2.1. Không đồng nhất request với transaction nghiệp vụ

Một request có thể tạo một đơn gồm nhiều dòng. Một batch có thể chứa nhiều payment instruction. Một thông điệp retry có thể là một lượt truyền mới nhưng không được tạo thêm chứng từ. Khi báo cáo kết quả, phải tách:

- Số lượt truyền/HTTP request.
- Số business key duy nhất.
- Số chứng từ đích duy nhất.
- Số dòng chi tiết.
- Số lần retry hoặc duplicate được nhận diện.
- Số kết quả thành công, từ chối, lỗi kỹ thuật và chưa rõ kết quả.

Đây là điều kiện quan trọng để phát hiện hệ thống “nhanh” nhờ bỏ qua xử lý hoặc tạo thừa tác động.

## 3. Xác định yêu cầu tải từ nghiệp vụ

Không bắt đầu bằng câu hỏi “hệ thống chịu được bao nhiêu user?”. Trước tiên cần xác định quy trình nào phải chạy, hành động nào tạo tải và hậu quả nếu phản hồi chậm.

Mỗi workload cần mô tả:

| Thuộc tính | Nội dung cần xác định |
| --- | --- |
| Business flow | P2P, Order-to-Cash, inventory, payroll, close hoặc tích hợp |
| Transaction type | Tạo đơn, cập nhật dòng, ghi nhận GR, post invoice, payment |
| Arrival pattern | Đều, theo đợt, theo giờ, theo lịch hoặc burst |
| Request mix | Tỷ lệ create, read, update, approve, retry và export |
| Payload | Số dòng, trường dữ liệu, kích thước request |
| Data volume | Số master record, chứng từ lịch sử và quan hệ |
| User/client mix | Người dùng UI, API client, service account, batch worker |
| Concurrency | Số request/phiên hoạt động cùng lúc |
| Peak duration | Tải cao kéo dài bao lâu |
| Response objective | p95/p99 hoặc thời gian hoàn tất job |
| Business outcome | Số đơn/dòng/giao dịch phải tồn tại sau test |
| Failure behavior | Retry, reject, unknown outcome, queue hoặc circuit breaker |

Ví dụ, “1.000 người dùng” chưa đủ để làm test. Cần biết mỗi người thực hiện bao nhiêu thao tác trong một phút, tỷ lệ đọc/ghi, thời gian think-time, số dòng mỗi đơn và thời điểm nhiều người cùng submit.

## 4. Xây dựng workload model

Workload model mô tả cách hệ thống được sử dụng trong thực tế. Một mô hình tốt gồm cả loại giao dịch, tần suất, dữ liệu và phân bố thời gian.

### 4.1. Workload mix

Ví dụ một giờ cao điểm P2P có thể gồm:

- Requester tạo PR và tra cứu trạng thái.
- Procurement chuyển PR thành PO.
- Approver mở task và submit quyết định.
- Warehouse ghi nhận GR.
- AP nhập và đối chiếu invoice.
- Integration nhận đơn từ đối tác và gửi kết quả.
- Batch cập nhật master hoặc đối soát.
- Người dùng retry khi mất phản hồi.

Tỷ lệ từng loại phải lấy từ yêu cầu hoặc baseline có căn cứ. Không tự đặt một tỷ lệ rồi coi đó là mô hình production.

### 4.2. Arrival pattern

- **Steady arrival:** yêu cầu đến tương đối đều.
- **Burst:** nhiều yêu cầu đến trong thời gian rất ngắn, ví dụ đầu ca hoặc sau khi hệ thống đối tác phục hồi.
- **Ramp-up:** tăng dần tốc độ để quan sát điểm bắt đầu suy giảm.
- **Scheduled peak:** nhiều job cùng chạy theo lịch, thường gặp cuối ngày/cuối kỳ.
- **Retry wave:** client gửi lại sau timeout hoặc sau khi dịch vụ phục hồi.

### 4.3. Open workload và closed workload

- **Open workload:** bộ phát tải gửi theo tốc độ đã định, bất kể request trước đã hoàn tất hay chưa. Phù hợp kiểm tra arrival rate như 20 request/giây.
- **Closed workload:** số virtual user cố định, mỗi user đợi request hoàn tất rồi mới nghĩ/đợi một khoảng thời gian và gửi tiếp. Phù hợp mô phỏng nhóm người dùng tương tác.

Hai mô hình trả lời câu hỏi khác nhau. Nếu dùng closed workload để mô phỏng một hệ thống nhận event đều 20/giây, khi server chậm thì chính bộ phát tải cũng tự giảm tốc độ, che giấu quá tải. Ngược lại, open workload có thể tạo concurrency rất cao khi latency tăng; phải đặt giới hạn an toàn.

### 4.4. Think time và session behavior

Với UI, người dùng đọc kết quả, nhập dữ liệu và chuyển màn hình giữa các request. Think-time cần mô phỏng hợp lý để tránh tạo tải không giống thực tế. Tuy nhiên, một số API integration không có think-time; chúng gửi theo tốc độ hệ thống nguồn. Không trộn hai hành vi vào một kịch bản duy nhất mà không phân biệt.

## 5. Định nghĩa thời gian đáp ứng và SLO

### 5.1. Chọn mốc đo

Response time phải có điểm bắt đầu và kết thúc rõ ràng. Ví dụ với API tạo đơn:

- Bắt đầu: gateway/ERP nhận request hợp lệ.
- Kết thúc: client nhận business response có kết quả cuối hoặc mã trạng thái chờ được contract định nghĩa.
- Với xử lý bất đồng bộ: đo riêng thời gian ACK, thời gian tới kết quả nghiệp vụ và tổng thời gian hoàn tất.

Không dừng đồng hồ ngay khi trả HTTP 202 hoặc ACK vận chuyển nếu đơn chưa được tạo và chưa có kết quả nghiệp vụ.

### 5.2. Percentile

- **p50:** thời gian trung vị, phản ánh trải nghiệm điển hình.
- **p90:** 90% request hoàn tất trong hoặc bằng thời gian này.
- **p95:** phù hợp làm SLO cho phần lớn yêu cầu.
- **p99:** cho thấy tail latency và các trường hợp chậm hiếm hơn.
- **Maximum:** hữu ích để điều tra outlier, không nên dùng một mình làm SLO.

Trung bình có thể che giấu một nhóm request chậm. Cần xem phân bố theo transaction type, pháp nhân, payload size, response code và thời gian chạy.

### 5.3. Ví dụ SLO

Các ngưỡng sau chỉ minh họa cách viết; phải xác nhận bằng nhu cầu và baseline của dự án.

| Loại thao tác | SLO minh họa |
| --- | --- |
| Tra cứu đơn theo ID | p95 ≤ 1 giây |
| Tạo đơn hai dòng | p95 ≤ 3 giây cho business response |
| Cập nhật một dòng | p95 ≤ 2 giây |
| Submit approval | p95 ≤ 2 giây |
| Báo cáo/job lớn | Hoàn tất theo SLA job riêng |
| Đồng bộ bất đồng bộ | Có ACK trong giới hạn và business result trong cửa sổ đã định |

SLO phải nói rõ môi trường, tải, số dòng, dữ liệu, concurrency, cache, loại kết quả và điều kiện lỗi. Không so sánh hai kết quả test có cấu hình hoặc dữ liệu khác nhau rồi kết luận tối ưu.

## 6. Thiết kế kiểm thử tải theo nhiều cấp

### 6.1. Baseline test

Chạy workload nhỏ và ổn định để ghi nhận thời gian đáp ứng, throughput, tài nguyên và kết quả nghiệp vụ khi chưa có cạnh tranh lớn. Baseline là điểm tham chiếu để so sánh sau thay đổi.

### 6.2. Load test

Chạy ở tải dự kiến hoặc tải đỉnh thiết kế. Mục tiêu là xác nhận SLO và business outcome ở điều kiện vận hành mong đợi. Cần đủ thời gian để hệ thống đạt trạng thái ổn định.

### 6.3. Stress test

Tăng tải vượt mức dự kiến để tìm điểm bão hòa và cách hệ thống thất bại. Mục tiêu không phải buộc hệ thống sập bằng mọi giá, mà xác định giới hạn, hành vi từ chối có kiểm soát, bảo vệ dữ liệu và phục hồi.

### 6.4. Spike test

Tăng tải đột ngột rồi giảm hoặc dừng. Kiểm tra thread/connection pool, queue, autoscaling, rate limit, retry storm và khả năng trở về trạng thái bình thường.

### 6.5. Soak/endurance test

Giữ tải trong thời gian dài để phát hiện memory leak, connection leak, queue tăng dần, job tích tụ, cache churn, log tăng hoặc suy giảm hiệu năng theo thời gian.

### 6.6. Capacity test

Tăng dần tải và ghi lại mức mà SLO, error rate hoặc business success bắt đầu không đạt. Kết quả giúp ước lượng capacity hiện tại và headroom cần thiết, không chỉ một con số tối đa trong vài giây.

## 7. Thiết kế concurrency test

Concurrency test kiểm tra nhiều yêu cầu xảy ra cùng lúc. Có hai loại cần phân biệt:

1. **Concurrency tài nguyên:** nhiều request khác nhau cùng sử dụng CPU, database, connection, queue và worker.
2. **Concurrency dữ liệu:** nhiều request cùng tác động lên một business key hoặc cùng một chứng từ.

Load test thông thường chủ yếu đo loại thứ nhất. ERP còn cần kiểm thử loại thứ hai vì lỗi có thể gây trùng chứng từ, mất cập nhật hoặc trạng thái không nhất quán.

### 7.1. Gửi đồng thời cùng business key

Hai request cùng khóa có thể đến khi chưa có chứng từ. Hệ thống phải bảo đảm chỉ một request tạo chứng từ; request còn lại chờ, tra cứu hoặc nhận lại cùng kết quả theo contract.

Cần thử các điểm dừng:

- Cả hai request tới trước khi ghi.
- Một request đã ghi ở ERP nhưng middleware chưa lưu kết quả.
- Client timeout và gửi lại bằng message ID mới.
- Trạng thái idempotency tạm đã hết hạn nhưng chứng từ vẫn tồn tại ở đích.

Kết luận dựa trên chứng từ đích và business key bền vững, không chỉ dựa trên cache hoặc khóa tạm trong middleware.

### 7.2. Hai đối tác dùng cùng số PO

Số PO đơn lẻ không đủ làm khóa duy nhất. Khóa cần có source system, partner identity, sales organization, operation type và PO number theo contract. Hai đối tác khác nhau có thể cùng dùng PO-4711 nhưng phải tạo hai đơn độc lập và không được nhận nhầm target order ID.

### 7.3. Cập nhật đồng thời cùng một đơn

Nếu hai người cùng đọc version V1, một người cập nhật thành V2, người còn lại gửi thay đổi dựa trên V1 thì hệ thống phải từ chối stale version hoặc yêu cầu tải lại. Cần kiểm tra optimistic locking/ETag hoặc cơ chế version tương đương.

Một người chỉ có quyền đọc không được sửa dù đang cầm version mới nhất. Authorization phải kiểm tra tại thời điểm commit.

## 8. Chuẩn bị dữ liệu kiểm thử và tính lặp lại

### 8.1. Dữ liệu đại diện

Dữ liệu test cần gần production về:

- Số lượng master data và business partner.
- Số pháp nhân, tổ chức bán, kho và cost center.
- Số dòng trung bình và trường hợp payload lớn.
- Lịch sử chứng từ và trạng thái.
- Tỷ lệ key trùng giữa các đối tác nhưng khác scope.
- Tỷ lệ request retry và duplicate.
- Phân bố dữ liệu lệch (skew), ví dụ một partner tạo nhiều đơn.
- Các trường bắt buộc, mapping và UoM.

Dữ liệu quá nhỏ có thể làm query và index trông nhanh bất thường. Dữ liệu quá sạch có thể bỏ qua các nhánh validation thường gặp.

### 8.2. Tách dữ liệu theo test run

Mỗi test run nên có prefix hoặc namespace để tránh lẫn dữ liệu cũ. Lưu test run ID, business key, message ID, target document ID và thời gian. Reset dữ liệu bằng cơ chế được hỗ trợ; không xóa audit trail hoặc sửa trực tiếp bảng nghiệp vụ.

### 8.3. Tính lặp lại

Giữ cố định hoặc ghi lại:

- Phiên bản ứng dụng và cấu hình.
- Schema/API contract.
- Dataset/snapshot.
- Workload script và tham số.
- Cấu hình load generator.
- Cache state.
- Thời gian bắt đầu/kết thúc và môi trường.
- Các batch/job khác đang chạy.

Nếu điều kiện thay đổi, phải ghi rõ để kết quả có thể giải thích và tái lập.

## 9. Đo lường end-to-end và quan sát hệ thống

### 9.1. Phân rã response time

Một request ERP có thể đi qua:

~~~~text
Client
  -> API gateway / load balancer
  -> Authentication and authorization
  -> Application / workflow
  -> Integration middleware
  -> Database commit
  -> Event / response generation
  -> Client response
~~~~

Đo riêng:

- Client-to-gateway latency.
- Gateway/authentication latency.
- Queue wait.
- Application processing.
- Integration/mapping.
- Database execution và commit.
- Response serialization/network.
- Thời gian chờ business result bất đồng bộ.

Tổng end-to-end mới phản ánh trải nghiệm. Các thành phần giúp tìm nguyên nhân.

### 9.2. Metrics kỹ thuật

| Lớp | Metrics |
| --- | --- |
| Client/load generator | Arrival rate, active VU, latency, timeout, connection error |
| Gateway/API | Request rate, p95/p99, 4xx/5xx, throttling |
| Application | CPU, heap, GC, thread pool, worker queue |
| Database | CPU, IOPS, locks, waits, connection pool, commit latency |
| Middleware | Message rate, mapping time, retry, backlog, dead-letter |
| Event/broker | Publish/consume rate, lag, oldest message age |
| Infrastructure | CPU, memory, disk, network, autoscaling events |
| Business | Orders created, lines created, duplicates, rejected, unknown outcome |

### 9.3. Correlation ID và trace

Mỗi lượt gửi cần có message ID riêng; các lượt truyền cùng yêu cầu phải liên kết qua business key và correlation ID. Trace phải cho phép nối client request tới target document, database commit, message và response. Không đưa thông tin bí mật hoặc dữ liệu cá nhân không cần thiết vào log.

## 10. Kiểm soát tính đúng đắn khi chạy tải

Load test phải xác nhận cả tốc độ lẫn số lượng tác động nghiệp vụ.

### 10.1. Idempotency và duplicate

Khi client gửi lại cùng yêu cầu với message ID mới, hệ thống cần nhận diện cùng business key và cùng nội dung. Retry phải trả lại kết quả đã có hoặc kết quả hiện tại, không tạo thêm đơn/dòng.

Khóa nghiệp vụ cần đủ phạm vi. Không dùng một mình số PO, message ID hoặc tổng tiền. Nếu cùng business key nhưng payload khác, xử lý như conflict hoặc change request theo contract; không coi là retry giống hệt.

### 10.2. Đối soát số lượng và giá trị

Sau test, đối chiếu:

- Số lượt request nhận.
- Số business key duy nhất.
- Số chứng từ đích.
- Số dòng chi tiết.
- Tổng số lượng và tổng giá trị.
- Số duplicate request được nhận diện.
- Số lỗi kỹ thuật, reject nghiệp vụ và unknown outcome.
- Số request chưa hoàn tất hoặc còn backlog.

Không chỉ nhìn response code thành công. Cần đọc lại dữ liệu đích và đối chiếu theo business key.

### 10.3. Không trộn các nhánh test độc lập

Kịch bản tải, gửi đồng thời, partial acceptance, tạm ngừng, sự kiện đến sai thứ tự, hóa đơn mua vào và hai người sửa cùng đơn có mục tiêu khác nhau. Mỗi nhánh phải có trạng thái ban đầu, test run ID và kết quả riêng. Không cộng số chứng từ hoặc giá trị giữa các nhánh để báo cáo một tổng không có ý nghĩa.

## 11. Kịch bản tải tham chiếu: PO-4711 và gửi lại 100 yêu cầu

Đây là nhánh tải của PRACTICE_CONTEXT `don-gui-lai`. Dữ liệu dùng cho mô phỏng, giờ Việt Nam ngày 18/06/2026.

### 11.1. Dữ liệu một đơn mẫu

Đối tác A gửi đơn mua tới công ty bán VN01; ở phía SAP, kết quả là Sales Order. Mỗi đơn có hai dòng:

| Dòng | Item | Số lượng | Đơn giá | Thành tiền |
| --- | --- | ---: | ---: | ---: |
| 10 | M1 | 3 chiếc | 100.000 VND | 300.000 VND |
| 20 | M2 | 5 chiếc | 80.000 VND | 400.000 VND |
| **Tổng** | | **8 chiếc** | | **700.000 VND** |

Không thuế. Khóa yêu cầu gồm source system EXT, partner identity, sales organization VN01, operation type create và PO number. Message ID phân biệt từng lượt truyền; COR-A là correlation theo yêu cầu của A. So nội dung sau khi chuẩn hóa số lượng, UoM và thứ tự dòng.

### 11.2. Kế hoạch phát tải

- Tạo **1.000 yêu cầu tạo** với 1.000 business key khác nhau.
- Mỗi đơn dùng cùng cấu trúc hai dòng mẫu.
- Sau đó chọn **100 yêu cầu trong số 1.000 yêu cầu đã gửi** và gửi lặp lại bằng message ID mới.
- Các lần gửi lặp giữ nguyên business key và payload đã chuẩn hóa.
- Phát tải ở **20 lượt/giây**.
- Đo từ lúc hệ thống nhận request tới khi có kết quả nghiệp vụ.
- Sau khi dừng gửi, đo thời gian xử lý hết backlog và request đang chờ.

### 11.3. Kết quả mong đợi

| Chỉ tiêu | Kết quả kỳ vọng |
| --- | ---: |
| Lượt gửi tạo ban đầu | 1.000 |
| Lượt gửi lặp | 100 |
| Tổng lượt gửi | 1.100 |
| Business key duy nhất | 1.000 |
| Sales Order duy nhất | 1.000 |
| Dòng chi tiết | 2.000 |
| Tổng giá trị | 700.000.000 VND |
| Duplicate request được nhận diện | 100 |
| Đơn/dòng phát sinh do gửi lặp | 0 |

Tổng giá trị là 1.000 đơn × 700.000 VND = 700.000.000 VND. Một trăm lượt gửi lặp không làm tăng số đơn, số dòng hoặc tổng giá trị.

### 11.4. Tiêu chí hiệu năng

- Mục tiêu mô phỏng: **p95 không quá 3 giây ở 20 lượt/giây**.
- **Backlog phải được xử lý hết trong 120 giây sau khi dừng gửi.**
- Đo response time từ lúc nhận tới kết quả nghiệp vụ, không chỉ tới ACK.
- Báo riêng lỗi kỹ thuật, reject nghiệp vụ và yêu cầu chưa rõ kết quả.
- Không ghi là đạt nếu chưa có số đo thực tế.
- Nếu hệ thống trả ACK trước, vẫn phải đo thời gian từ nhận đến business result riêng.

Ở tốc độ 20 lượt/giây, 1.100 lượt gửi tương ứng khoảng 55 giây phát tải nếu duy trì đều. Đây chỉ là thời gian phát request theo tốc độ cấu hình; không thay thế phép đo latency và drain time thực tế.

### 11.5. Kiểm tra sau tải

1. Đếm 1.100 lượt truyền trong log.
2. Xác định 1.000 business key duy nhất.
3. Đọc lại 1.000 Sales Order tại đích.
4. Xác nhận mỗi đơn có đúng hai dòng: M1 và M2.
5. Xác nhận tổng số dòng là 2.000.
6. Tính tổng giá trị là 700.000.000 VND.
7. Xác nhận 100 request gửi lặp được liên kết về kết quả đã có.
8. Xác nhận không có đơn hoặc dòng thứ ba do retry.
9. Phân loại mọi request lỗi hoặc unknown outcome.
10. Xác nhận backlog về 0 trong tối đa 120 giây sau khi dừng gửi.

Nếu một request chưa rõ kết quả, không tính nó như thành công hoặc thất bại đã xác định. Tra cứu theo business key tại đích và ghi rõ trạng thái.

## 12. Các nhánh concurrency độc lập cần kiểm thử

Các tình huống dưới đây được chạy riêng, reset dữ liệu trước mỗi nhánh và không cộng vào số liệu 1.100 lượt gửi của ca tải.

### 12.1. Hai request cùng tạo một business key

- Gửi hai request của A cho PO-4711 khi chưa có đơn.
- Chỉ một request được tạo đơn.
- Request còn lại chờ hoặc truy vấn lại, sau đó nhận SO-8101.
- Thử dừng sau khi SAP lưu SO-8101 nhưng trước khi middleware lưu kết quả.
- Bên gửi retry bằng message ID mới; hệ thống phải tra cứu đích và trả lại SO-8101.

Kết quả mong đợi: một đơn, đủ hai dòng, một kết quả cuối; lưu lịch sử hai lần truyền.

### 12.2. Hai đối tác dùng cùng số PO

Đối tác A và B đều dùng PO-4711 với hai dòng giống nhau. Khóa bao gồm partner identity nên:

- A nhận SO-8101 và theo dõi COR-A.
- B nhận SO-8102 và theo dõi COR-B.
- B không nhận số đơn của A.
- Hai đơn độc lập có tổng 16 chiếc và 1.400.000 VND.

Đây là test uniqueness theo phạm vi đối tác, không phải duplicate retry.

### 12.3. Cùng khóa nhưng payload thay đổi

A gửi lại PO-4711 cùng khóa tạo nhưng đổi M2 từ 5 lên 6 chiếc. Nội dung khác sau chuẩn hóa nên phải trả conflict theo hợp đồng. Không tạo thêm đơn và không âm thầm thay đổi SO-8101. Muốn sửa phải dùng quy trình change order có thẩm quyền.

### 12.4. Hai người sửa cùng một đơn

Dùng bản sao SO-8101 sau MSG-A2, tách khỏi yêu cầu tạo MSG-A3:

| Lúc | Thao tác | Trạng thái tại đích |
| --- | --- | --- |
| 11:00 | SUA-1 và SUA-2 cùng đọc V1 | 3 M1, 5 M2, tổng 700.000 |
| 11:01 | SUA-1 ghi 6 M2 bằng V1; mất phản hồi sau khi lưu | V2, 3 M1, 6 M2, tổng 780.000 |
| 11:02 | SUA-2 gửi 4 M2 bằng V1 | Từ chối phiên bản cũ; giữ V2 và 780.000 |
| 11:03 | SUA-1 tra cứu lại; SUA-2 tải bản mới và bỏ thay đổi cũ | Một đơn, một lần sửa thành công |
| 11:04 | XEM thử sửa bằng V2 hợp lệ | Từ chối vì chỉ có quyền đọc; dữ liệu giữ nguyên |

Đối chiếu lịch sử theo người sửa, khóa đơn và version trước/sau. Không tự gửi lại thay đổi của SUA-2 bằng version mới. Phân biệt version conflict, timeout và authorization denial.

## 13. Phân tích kết quả và tìm điểm bão hòa

### 13.1. Đọc throughput cùng latency

Nếu request rate tăng nhưng throughput không tăng tương ứng, hệ thống có thể đã bão hòa. Khi đó queue và latency thường tăng. Tìm điểm mà p95/p99 vượt SLO, error rate tăng hoặc backlog không thể drain trong thời gian quy định.

### 13.2. Phân tích theo lớp

- CPU cao: kiểm tra application/database CPU, serialization, mapping và query.
- I/O cao: kiểm tra scans, log writes, storage latency và checkpoint.
- Lock wait cao: kiểm tra transaction dài, hot key và cập nhật cùng đối tượng.
- Connection pool cạn: kiểm tra pool size, connection leak và thời gian giữ connection.
- Queue tăng: kiểm tra worker capacity, downstream rate limit và retry storm.
- Middleware lag: kiểm tra mapping, serialization, broker partitions và consumer concurrency.
- Network latency: phân biệt round-trip, payload lớn, TLS handshake và kết nối ngoài.
- p99 tăng nhưng p50 ổn: phân tích hot tenant, payload lớn, lock và query plan.

Không tăng pool size hoặc concurrency vô hạn. Nếu database là bottleneck, nhiều worker hơn có thể làm contention và latency xấu hơn.

### 13.3. Capacity và headroom

Báo cáo capacity nên ghi:

- Mức tải mà SLO còn đạt.
- Mức tải bắt đầu tăng mạnh p95/p99.
- Throughput ổn định.
- Error/unknown outcome.
- CPU, memory, I/O, connection và queue tại điểm đó.
- Headroom còn lại so với peak dự kiến.
- Thành phần cần mở rộng hoặc tối ưu.
- Giới hạn đã biết và điều kiện phải test lại.

## 14. Kiểm soát an toàn khi chạy load test

- Chỉ chạy trên môi trường và endpoint đã được phê duyệt.
- Dùng đối tác, tài khoản và dữ liệu giả lập.
- Không gửi thanh toán thật, email thật hoặc thông điệp production.
- Đặt giới hạn tải và điều kiện dừng khẩn cấp.
- Thông báo cho nhóm vận hành, database và tích hợp trước test.
- Không chạy destructive stress trên production.
- Bảo vệ load generator để nó không trở thành bottleneck.
- Đồng bộ thời gian giữa client, gateway, middleware và ERP.
- Giữ log/trace đủ để điều tra nhưng che dữ liệu nhạy cảm.
- Có kế hoạch dọn dữ liệu test bằng quy trình được hỗ trợ.
- Kiểm tra quota và giới hạn dịch vụ bên thứ ba để tránh gây gián đoạn.
- Theo dõi các hệ thống dùng chung và dừng test khi có ảnh hưởng ngoài phạm vi.

### 14.1. Stop condition

Dừng hoặc giảm tải nếu:

- Error rate vượt ngưỡng an toàn đã thống nhất.
- Database hoặc middleware mất ổn định.
- Có dấu hiệu tạo giao dịch thật hoặc gửi thông điệp ra ngoài môi trường test.
- Backlog tăng không kiểm soát.
- Tài nguyên shared environment ảnh hưởng nhóm khác.
- Phát hiện duplicate business transaction vượt mức cho phép.
- Test data hoặc quyền truy cập có nguy cơ ảnh hưởng dữ liệu thật.

## 15. Quy trình thực hiện một đợt kiểm thử

1. Chốt business flow, workload profile, SLO và tiêu chí business correctness.
2. Chuẩn bị environment, data, account, load generator và monitoring.
3. Chạy baseline và xác nhận script không tạo sai dữ liệu.
4. Chạy load test theo arrival rate/concurrency đã định.
5. Theo dõi latency, throughput, resource, queue và business result.
6. Dừng gửi và đo drain time.
7. Đối soát chứng từ, dòng, giá trị, duplicate và unknown outcome.
8. Chạy riêng stress/spike/soak/concurrency scenario theo kế hoạch.
9. Phân tích bottleneck và đề xuất thay đổi.
10. Chạy lại cùng workload để so sánh trước/sau.
11. Lưu test report, defect, evidence và sign-off.

Mỗi lần thay đổi ứng dụng, cấu hình, database, index hoặc middleware cần ghi version để biết kết quả nào thuộc lần chạy nào.

## 16. Bộ test SIT/NFR tham chiếu

| Test ID | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| NFR-01 | Chạy baseline với workload nhỏ | Có latency, throughput và resource baseline |
| NFR-02 | Chạy 20 request/giây với create và duplicate theo ca tham chiếu | p95 ≤ 3 giây; kết quả nghiệp vụ đúng |
| NFR-03 | Dừng gửi sau ca tải chính | Backlog về 0 trong ≤ 120 giây |
| NFR-04 | Gửi 100 duplicate với message ID mới | Không tạo đơn/dòng trùng |
| NFR-05 | Tăng arrival rate theo từng bậc | Xác định điểm bão hòa và hành vi quá tải |
| NFR-06 | Spike traffic sau thời gian ít tải | Hệ thống bảo vệ tài nguyên và phục hồi |
| NFR-07 | Giữ tải ổn định trong thời gian dài | Không có leak/backlog tăng không kiểm soát |
| NFR-08 | Hai request cùng business key tới đồng thời | Chỉ một đơn được tạo; request kia nhận cùng kết quả |
| NFR-09 | Hai partner dùng cùng PO number | Hai đơn độc lập, không nhầm partner |
| NFR-10 | Cùng business key nhưng payload thay đổi | Conflict; không tạo đơn hoặc update trái phép |
| NFR-11 | Middleware mất trạng thái sau khi ERP commit | Tra cứu chứng từ đích, không tạo đơn thứ hai |
| NFR-12 | Hai người sửa cùng đơn bằng cùng version | Một update thành công; stale version bị từ chối |
| NFR-13 | User read-only thử sửa với version mới nhất | Authorization denial; dữ liệu không đổi |
| NFR-14 | Theo dõi drain khi downstream bị giới hạn rồi phục hồi | Queue giảm về 0; không mất hoặc lặp tác động |
| NFR-15 | Đối soát sau test | Số đơn, dòng, giá trị và duplicate khớp kỳ vọng |

Các test NFR-08 đến NFR-13 là nhánh concurrency riêng; không cộng số liệu của chúng vào kết quả NFR-02.

## 17. Báo cáo kết quả và bằng chứng

Một test report cần có:

- Mục tiêu, phạm vi và test ID.
- Môi trường, phiên bản và cấu hình.
- Dataset, test run ID và business key range.
- Workload mix, arrival rate, virtual users và concurrency.
- Thời gian ramp-up, steady state, peak và drain.
- p50/p90/p95/p99/max.
- Throughput, error rate và business success rate.
- CPU, memory, I/O, database wait, connection và queue.
- Số request nhận, số kết quả cuối, số unknown outcome.
- Số business key, chứng từ và dòng duy nhất.
- Duplicate request và tác động bị chặn.
- Đối soát tổng số lượng/giá trị.
- Bottleneck, giới hạn, defect và khuyến nghị.
- Người chạy, reviewer và sign-off.

Không chỉ gửi ảnh dashboard. Cần có dữ liệu export hoặc log đã chuẩn hóa để người khác có thể xác minh phép đo.

## 18. Tiêu chí nghiệm thu và go/no-go

### 18.1. Điều kiện pass

- Workload và tải mục tiêu được mô tả, tái lập được.
- Response time đạt SLO ở điều kiện tải đã phê duyệt.
- Throughput và drain time đạt mục tiêu.
- Error rate và unknown outcome nằm trong ngưỡng được chấp thuận, có phân loại.
- Không tạo chứng từ hoặc dòng trùng.
- Business key, partner scope và idempotency đúng.
- Dữ liệu cuối cùng khớp số lượng, giá trị và trạng thái.
- Hệ thống phục hồi sau spike/stress theo kế hoạch.
- Không ảnh hưởng ngoài ngưỡng tới luồng ERP khác.
- Có monitoring, alert, capacity headroom và runbook.

### 18.2. Điều kiện no-go

- p95/p99 vượt SLO trong workload bắt buộc.
- Throughput thấp hơn yêu cầu hoặc queue không drain đúng hạn.
- Có duplicate order/line hoặc sai partner mapping.
- Có request unknown outcome chưa được xác minh.
- Error bị che bằng cách loại bỏ request khỏi thống kê.
- Load generator không đủ năng lực nhưng kết quả bị coi là giới hạn ERP.
- Dữ liệu đối soát sai dù response time đạt.
- Hệ thống không phục hồi hoặc làm ảnh hưởng giao dịch quan trọng.

## 19. Bài tập thực hành

### Đề bài

Một doanh nghiệp triển khai ERP nhận đơn bán qua API từ nhiều đối tác. Mỗi đơn có hai dòng theo mẫu M1 và M2. Nhóm dự án cần kiểm chứng hệ thống ở mức 20 lượt gửi/giây, đồng thời xác nhận gửi lại cùng business key không tạo chứng từ mới.

Dùng kịch bản tải chính:

- 1.000 yêu cầu tạo có khóa khác nhau.
- Gửi lặp 100 yêu cầu đã có bằng message ID mới.
- Mỗi đơn có 2 dòng, tổng giá trị 700.000 VND.
- Mục tiêu p95 không quá 3 giây tại 20 lượt/giây.
- Backlog phải hết trong 120 giây sau khi dừng gửi.

**Yêu cầu:**

1. Tính tổng lượt gửi, số business key, số đơn, số dòng và tổng giá trị mong đợi.
2. Thiết kế cách đo từ lúc nhận request đến business result.
3. Nêu cách phân biệt request rate và throughput.
4. Thiết kế đối soát để phát hiện duplicate.
5. Đề xuất cách phân loại lỗi kỹ thuật, reject nghiệp vụ và unknown outcome.
6. Nêu metrics cần thu ở client, gateway, middleware, ERP và database.
7. Đề xuất thêm một concurrency test cùng business key và một test hai đối tác dùng cùng PO number; giữ kết quả hai test độc lập.
8. Xác định điều kiện pass/no-go và dữ liệu cần lưu trong test report.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Tổng lượt gửi: 1.100.
- Business key duy nhất: 1.000.
- Sales Order duy nhất: 1.000.
- Số dòng: 2.000.
- Tổng giá trị: 700.000.000 VND.
- 100 lượt gửi lặp không được làm tăng số đơn, dòng hoặc giá trị.
- Mục tiêu p95 ≤ 3 giây ở 20 lượt/giây; backlog về 0 trong tối đa 120 giây sau khi dừng gửi.
- Báo riêng error và unknown outcome; không ghi đạt nếu chưa đo.
- Hai request cùng key chỉ tạo một đơn. Hai partner khác nhau dùng cùng số PO phải tạo hai đơn độc lập.

</details>

## 20. Checklist trước khi nghiệm thu

- [ ] Workload model phản ánh đúng hành vi UI, API và batch.
- [ ] Request rate, throughput, concurrency và transaction count được định nghĩa riêng.
- [ ] SLO có mốc bắt đầu/kết thúc và percentile rõ.
- [ ] Dataset, business key, partner scope và payload được kiểm soát.
- [ ] Có baseline, load, stress, spike và soak test phù hợp.
- [ ] Có concurrency test cùng key và cập nhật cùng chứng từ.
- [ ] Có đo end-to-end và trace qua các lớp.
- [ ] Có theo dõi CPU, memory, I/O, connection, lock và queue.
- [ ] Retry/idempotency không tạo duplicate.
- [ ] Unknown outcome được tra cứu tại hệ thống đích.
- [ ] Có đối soát số đơn, số dòng, số lượng và giá trị.
- [ ] Backlog drain time được đo sau khi dừng tải.
- [ ] Có stop condition và bảo vệ môi trường.
- [ ] Có test report, defect, evidence, owner và sign-off.
- [ ] SLO, business correctness và khả năng phục hồi đều đạt.

**Điểm cần ghi nhớ:** kiểm thử tải ERP phải trả lời đồng thời ba câu hỏi: hệ thống nhận được bao nhiêu yêu cầu, xử lý bao nhiêu kết quả đúng và người dùng/đối tác phải chờ bao lâu. Concurrency test còn phải chứng minh cùng một yêu cầu hoặc chứng từ không tạo tác động trùng, không mất cập nhật và không vượt quyền. Chỉ nghiệm thu khi response time, throughput, drain time, tính đúng đắn dữ liệu và khả năng phục hồi đều có bằng chứng đo được.

