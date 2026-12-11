# Cách ly thread pool, connection pool và hàng đợi khi có nhu cầu

Bài học này thuộc module `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`, trong chương **Cô lập lỗi**. Module hướng dẫn thiết kế thành phần liên kết lỏng nhằm giảm tác động dây chuyền khi thay đổi triển khai, trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Người học nhận diện phụ thuộc chặt, dùng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới để cải thiện khả năng bảo trì. Bài học này giải thích cách phân vùng thread pool, connection pool và hàng đợi để một workload chậm hoặc lỗi không chiếm hết tài nguyên của workload khác, đồng thời chỉ ra chi phí và điều kiện cần cân nhắc trước khi tách pool.

## 1. Vì sao cần cách ly tài nguyên?

Một service thường phục vụ nhiều loại công việc: API đọc dữ liệu, tác vụ nền, báo cáo, gửi thông báo, đồng bộ đối tác và xử lý thanh toán. Các công việc này có thể dùng chung thread, connection đến database, HTTP connection hoặc queue consumer.

Nếu một workload tăng thời gian xử lý hoặc tạo backlog lớn, nó có thể chiếm hết tài nguyên dùng chung. Khi đó những công việc không liên quan cũng bị chậm hoặc không thể bắt đầu. Đây là hiện tượng nhiễm chéo (resource contention) và có thể dẫn đến sự cố dây chuyền.

Ví dụ: dịch vụ báo cáo chạy truy vấn nặng và giữ connection database trong thời gian dài. Nếu báo cáo và API thanh toán dùng chung một connection pool nhỏ, các request thanh toán có thể phải chờ lấy connection dù truy vấn thanh toán vốn rất ngắn.

**Bulkhead pattern** lấy ý tưởng từ các khoang kín trên tàu: phân chia tài nguyên thành các vùng độc lập để hỏng hóc hoặc quá tải ở một vùng không làm chìm toàn bộ hệ thống. Trong phần mềm, bulkhead có thể là pool thread riêng, pool connection riêng, queue riêng, giới hạn concurrency riêng hoặc quota riêng cho từng workload.

```mermaid
flowchart TD
    A[Incoming workloads] --> B[Resource isolation]
    B --> C[API worker pool]
    B --> D[Report worker pool]
    B --> E[Notification queue]
    C --> F[API dependencies]
    D --> G[Reporting database pool]
    E --> H[Notification workers]
```

Mục tiêu là giới hạn phạm vi ảnh hưởng và giữ tài nguyên thiết yếu cho các luồng quan trọng. Cách ly không làm lỗi biến mất; nó ngăn một nhóm công việc tiêu thụ toàn bộ năng lực phục vụ của nhóm khác.

## 2. Ba loại tài nguyên và cách chúng bị cạn kiệt

Thread pool, connection pool và queue đều giới hạn công việc, nhưng giới hạn những thứ khác nhau.

| Tài nguyên | Đơn vị được quản lý | Khi bị cạn kiệt | Hệ quả thường thấy |
| --- | --- | --- | --- |
| Thread pool | Thread hoặc worker đang thực thi | Task phải chờ hoặc bị từ chối | Queue task tăng, latency cao, thread starvation |
| Connection pool | Kết nối đang được mượn từ database hoặc dịch vụ | Caller chờ connection hoặc timeout | Connection acquisition timeout, request bị chặn |
| Queue | Message/task đang chờ xử lý | Backlog tăng, queue đạt giới hạn hoặc producer bị chặn | Xử lý trễ, message hết hạn, bộ nhớ tăng |

Các tài nguyên có liên hệ với nhau. Một task trong thread pool có thể giữ một database connection; một consumer lấy message từ queue rồi chiếm worker và connection. Vì vậy, chỉ tách một loại pool chưa chắc đã cô lập được toàn bộ đường xử lý.

Hãy vẽ resource graph của workload: request chiếm worker nào, gọi dependency nào, giữ connection bao lâu và đẩy công việc vào queue nào. Đồ thị này giúp tìm điểm dùng chung có thể gây nhiễm chéo.

## 3. Khi nào pool dùng chung trở thành điểm nghẽn?

Một pool dùng chung có lợi khi các tác vụ tương tự nhau, có thời gian thực thi và mức độ ưu tiên gần nhau. Nó giảm số cấu hình, tận dụng tài nguyên linh hoạt và đơn giản hóa vận hành.

Rủi ro tăng khi các workload có đặc tính rất khác nhau:

- API tương tác cần phản hồi nhanh nhưng batch có thể chạy nhiều phút.
- Tác vụ CPU-bound chiếm worker lâu trong khi I/O task thường chờ mạng.
- Một dependency bên ngoài chậm khiến worker bị giữ trong lúc chờ.
- Báo cáo chạy truy vấn dài, giữ connection lâu hơn giao dịch ngắn.
- Một tenant tạo burst lớn và chiếm hết quota của tenant khác.
- Message có độ ưu tiên thấp lấp đầy queue trước khi công việc khẩn cấp đến.

Một dấu hiệu điển hình là workload A tăng đột biến và latency của workload B tăng theo dù B không có thay đổi lưu lượng hoặc logic. Nếu có tương quan về thời gian giữa backlog/occupancy của A và lỗi/latency của B, cần kiểm tra tài nguyên dùng chung.

Không nên mặc định phải tạo pool riêng cho mọi loại request. Mỗi pool mới làm giảm khả năng chia sẻ tài nguyên linh hoạt và tăng chi phí cấu hình, giám sát, giới hạn kết nối, thread và vận hành. Chỉ tách khi có rủi ro nhiễm chéo đáng kể hoặc yêu cầu SLO/ưu tiên khác nhau.

## 4. Cách ly thread pool

Thread pool là tập thread được tái sử dụng để thực thi task. Pool giới hạn số task chạy đồng thời và thường có hàng đợi task chờ.

Nếu mọi loại công việc dùng chung một executor, tác vụ chậm hoặc block có thể chiếm toàn bộ worker. Những task ngắn cần phản hồi nhanh sẽ phải chờ dù chúng không phụ thuộc vào tác vụ chậm.

Ví dụ, một service có thể phân chia:

- Pool cho xử lý request hoặc công việc tương tác có deadline ngắn.
- Pool cho báo cáo và batch có thời gian chạy dài.
- Pool cho giao tiếp với đối tác có thể chậm hoặc không ổn định.
- Pool cho tác vụ nền có thể trì hoãn.

```mermaid
flowchart LR
    A[Request handlers] --> P1[Interactive pool]
    B[Report jobs] --> P2[Batch pool]
    C[Partner calls] --> P3[Partner I/O pool]
    P1 --> R1[Reserved worker capacity]
    P2 --> R2[Bounded batch capacity]
    P3 --> R3[Limited partner concurrency]
```

Khi pool đối tác bị chặn do đối tác chậm, pool tương tác vẫn còn worker để phục vụ những request không cần đối tác đó. Tuy nhiên, nếu cả hai pool lại phụ thuộc vào cùng một connection pool hoặc CPU đã bão hòa, cách ly thread chưa đủ.

## 5. Ví dụ cấu hình executor riêng và queue có giới hạn

Ví dụ Java dưới đây tạo hai executor có giới hạn riêng. Pool báo cáo không thể chiếm thread của pool tương tác. Cả hai dùng queue hữu hạn và chính sách từ chối rõ ràng khi quá tải.

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class WorkPools implements AutoCloseable {
    private final ThreadPoolExecutor interactive = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy()
    );

    private final ThreadPoolExecutor reports = new ThreadPoolExecutor(
        2,
        2,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(20),
        new ThreadPoolExecutor.AbortPolicy()
    );

    public void submitInteractive(Runnable task) {
        interactive.execute(task);
    }

    public void submitReport(Runnable task) {
        reports.execute(task);
    }

    @Override
    public void close() {
        interactive.shutdown();
        reports.shutdown();
    }
}
```

Các con số trong ví dụ chỉ minh họa hai giới hạn độc lập, không phải giá trị khuyến nghị cho mọi ứng dụng. `AbortPolicy` làm overload hiện rõ bằng `RejectedExecutionException`; caller phải chuyển nó thành phản hồi quá tải, retry có giới hạn hoặc cơ chế lưu công việc khác theo hợp đồng.

Không nên dùng queue không giới hạn để che giấu việc pool đã bão hòa. Queue vô hạn chỉ chuyển overload thành độ trễ ngày càng lớn và tiêu thụ bộ nhớ. Queue hữu hạn buộc hệ thống có hành vi rõ khi năng lực đã đạt giới hạn.

## 6. Chọn kích thước thread pool

Kích thước pool phụ thuộc loại công việc và tài nguyên thực tế:

- **CPU-bound:** số worker thường được cân nhắc gần số lõi CPU có thể sử dụng, sau đó đo và điều chỉnh theo overhead, runtime và các tác vụ khác.
- **I/O-bound:** worker có thể chờ network hoặc disk, nên số worker có thể lớn hơn số lõi; tuy nhiên concurrency quá cao có thể làm downstream quá tải.
- **Blocking task:** nếu task block lâu, nên cân nhắc pool riêng hoặc API non-blocking thay vì tăng vô hạn số thread.
- **Latency-sensitive task:** cần capacity và queue budget đủ nhỏ để từ chối sớm khi quá tải thay vì chờ quá lâu.

Không có công thức duy nhất phù hợp cho mọi workload. Đo CPU utilization, số worker active, queue wait, task duration, context switching, memory/thread stack và downstream saturation. Pool quá nhỏ gây chờ; pool quá lớn gây cạnh tranh CPU, memory và làm dependency phía sau bị dồn tải.

### 6.1. Giới hạn queue và thời gian chờ

Queue task cần có capacity hữu hạn. Ngoài số lượng phần tử, nên quan sát tuổi của task cũ nhất và thời gian chờ trước khi thực thi. Queue có thể chưa đầy nhưng task đã quá hạn và không còn giá trị.

Với request tương tác, từ chối sớm khi không còn capacity có thể tốt hơn chờ một thời gian dài rồi trả timeout. Với batch, hệ thống có thể chấp nhận chờ lâu hơn nếu deadline và dung lượng lưu trữ cho phép.

### 6.2. Tránh starvation và deadlock giữa pool

Một pool có thể bị starvation khi task đang chạy chờ task khác được submit vào chính pool đó, nhưng không còn worker rảnh để chạy task con. Deadlock cũng có thể xảy ra khi nhiều task giữ lock hoặc resource rồi chờ lẫn nhau.

Không nên submit task con vào cùng pool rồi block chờ kết quả nếu capacity không bảo đảm. Có thể dùng composition bất đồng bộ, tách executor theo trách nhiệm hoặc thiết kế tránh giữ worker trong lúc chờ task phụ thuộc.

## 7. Cách ly connection pool

Connection pool giữ sẵn một số kết nối để caller mượn và trả lại, tránh tạo kết nối mới cho mọi thao tác. Vì số kết nối database hoặc dịch vụ có giới hạn, pool là một hàng đợi tài nguyên quan trọng.

Nếu các workload khác nhau dùng chung một pool, truy vấn dài có thể giữ connection và làm request ngắn phải chờ. Có thể tách pool theo:

- Database hoặc dịch vụ đích khác nhau.
- Workload tương tác và workload batch/reporting.
- Read workload và write workload khi kiến trúc dữ liệu cho phép.
- Tenant hoặc nhóm dịch vụ có SLO và quota thực sự khác nhau.

Tách pool không tạo thêm capacity cho database vô hạn. Tổng số connection của tất cả instance và pool vẫn phải nằm trong giới hạn database, bao gồm connection dành cho quản trị, migration, replication và các client khác.

Ví dụ, ứng dụng có thể dùng pool nhỏ dành cho API giao dịch và pool riêng cho tác vụ báo cáo. Khi báo cáo giữ connection lâu, nó chỉ tiêu thụ quota đã cấp cho báo cáo; pool giao dịch vẫn còn capacity.

## 8. Giới hạn connection và ngân sách toàn hệ thống

Khi có nhiều replica, cần tính tổng connection có thể mở:

\[
C_{total} = \sum_{r=1}^{R}\sum_{p=1}^{P_r} C_{r,p}
\]

Trong đó \(R\) là số replica, \(P_r\) là số pool trên replica \(r\), và \(C_{r,p}\) là giới hạn tối đa của pool tương ứng.

Ví dụ, 4 replica mỗi replica có pool giao dịch tối đa 12 và pool báo cáo tối đa 4 thì ứng dụng có thể mở đến 64 connection. Cần so sánh tổng này với capacity của database và phần ngân sách dành cho hệ thống khác.

Khi autoscaling tăng replica, tổng connection có thể tăng nhanh dù cấu hình pool mỗi instance không đổi. Vì vậy, cần tính cả số replica tối đa, không chỉ số replica hiện tại.

Pool riêng nên có:

- Maximum size rõ ràng.
- Connection acquisition timeout phù hợp với latency budget.
- Idle timeout và maximum lifetime phù hợp với database/network.
- Validation/health check theo khả năng của driver.
- Metrics cho active, idle, pending borrowers và acquisition latency.
- Quy tắc đóng pool khi ứng dụng shutdown.

Không nên tăng maximum pool size chỉ để làm biến mất acquisition timeout. Nếu database đã bão hòa, tăng connection có thể làm truy vấn chậm hơn và tăng contention.

## 9. Trả connection sớm và quản lý transaction

Connection pool chỉ có tác dụng nếu connection được trả lại đúng lúc. Một lỗi thường gặp là giữ connection trong lúc thực hiện công việc không liên quan đến database, ví dụ gọi HTTP đến đối tác hoặc chờ người dùng.

Ví dụ quy trình không tốt:

1. Mượn connection.
2. Đọc một bản ghi.
3. Gọi API bên ngoài và chờ vài giây trong khi vẫn giữ connection.
4. Cập nhật bản ghi.
5. Trả connection.

Nếu có thể, hãy giới hạn transaction quanh các thao tác database cần tính nguyên tử. Đọc dữ liệu, giải phóng connection, gọi dịch vụ bên ngoài, rồi mở transaction mới nếu nghiệp vụ cho phép. Không được tách transaction một cách tùy tiện nếu điều đó phá vỡ bất biến hoặc tạo race condition; cần thiết kế trạng thái và đối soát phù hợp.

Connection leak cũng có thể xuất hiện khi exception làm bỏ qua bước trả connection. Dùng try-with-resources, context manager hoặc cơ chế quản lý scope của thư viện để connection được trả trong cả nhánh thành công và lỗi.

## 10. Ví dụ cấu hình pool database theo workload

Ví dụ Java dùng HikariCP và hai đối tượng DataSource độc lập để minh họa giới hạn riêng:

```java
import com.zaxxer.hikari.HikariConfig;
import com.zaxxer.hikari.HikariDataSource;
import javax.sql.DataSource;

HikariConfig transactionConfig = new HikariConfig();
transactionConfig.setJdbcUrl(databaseUrl);
transactionConfig.setMaximumPoolSize(12);
transactionConfig.setConnectionTimeout(300);
transactionConfig.setPoolName("transaction-pool");

HikariConfig reportingConfig = new HikariConfig();
reportingConfig.setJdbcUrl(databaseUrl);
reportingConfig.setMaximumPoolSize(4);
reportingConfig.setConnectionTimeout(1000);
reportingConfig.setPoolName("reporting-pool");

DataSource transactionDataSource = new HikariDataSource(transactionConfig);
DataSource reportingDataSource = new HikariDataSource(reportingConfig);
```

Đây là ví dụ cấu hình, không phải khuyến nghị chọn 12 và 4 connection cho mọi môi trường. Các giá trị cần được tính theo tổng connection budget, thời gian giữ connection, concurrency và capacity database. Nếu hai pool dùng cùng database, chúng vẫn cạnh tranh CPU, I/O, lock và buffer cache của database; bulkhead chỉ giới hạn số connection mà mỗi workload được phép chiếm.

Nếu có thể, nên dùng user/role hoặc workload group riêng ở database để bổ sung giới hạn tài nguyên và quyền truy cập. Việc tách connection pool trong ứng dụng không tự tạo cách ly hoàn toàn ở tầng database.

## 11. Cách ly hàng đợi và consumer

Queue giúp tách producer khỏi thời điểm worker thực thi, nhưng một queue chung có thể tạo head-of-line blocking: message chậm hoặc công việc lớn đứng trước làm các công việc ngắn phía sau phải chờ, tùy semantics ordering và cách broker phân phối.

Có thể tách queue hoặc consumer group theo workload:

- Queue giao dịch quan trọng.
- Queue gửi thông báo.
- Queue báo cáo và batch.
- Queue xử lý tác vụ đối tác có độ trễ cao.
- Queue retry hoặc dead-letter riêng.

```mermaid
flowchart TD
    P[Producers] --> RQ[(Critical queue)]
    P --> NQ[(Notification queue)]
    P --> BQ[(Batch queue)]
    RQ --> RW[Critical workers]
    NQ --> NW[Notification workers]
    BQ --> BW[Batch workers]
    RW --> RD[Reserved downstream capacity]
    NW --> ND[Notification provider]
    BW --> BD[Reporting store]
```

Nếu notification provider chậm và queue notification tăng backlog, worker của queue giao dịch vẫn có thể tiếp tục xử lý công việc quan trọng. Tuy nhiên, nếu tất cả worker đều dùng chung một database pool hoặc cùng một provider quota, cần đánh giá thêm những điểm dùng chung đó.

## 12. Queue hữu hạn, backpressure và chính sách khi đầy

Queue không giới hạn có thể tích tụ công việc nhanh hơn tốc độ xử lý, làm bộ nhớ hoặc dung lượng lưu trữ tăng liên tục. Queue cần capacity và hành vi rõ khi đạt ngưỡng.

Các lựa chọn khi queue gần đầy hoặc đã đầy:

| Chính sách | Hành vi | Phù hợp khi |
| --- | --- | --- |
| Reject producer | Từ chối enqueue và yêu cầu caller xử lý overload | Caller có thể retry có giới hạn hoặc trả lỗi rõ |
| Block producer | Producer chờ cho đến khi có capacity | Blocking được chấp nhận và có deadline |
| Drop newest | Bỏ message mới | Dữ liệu mới có thể mất theo hợp đồng, ví dụ một số telemetry |
| Drop oldest | Loại message cũ để giữ dữ liệu mới | Chỉ phù hợp khi dữ liệu cũ mất giá trị và điều này được công bố |
| Coalesce | Gộp nhiều yêu cầu thành một công việc mới nhất | Tác vụ cập nhật trạng thái có thể gộp theo key |
| Spill to durable storage | Lưu công việc vào nơi bền vững khác | Có cơ chế lưu trữ, replay và quota rõ |

Không có chính sách đúng cho mọi queue. Với thanh toán hoặc lệnh nghiệp vụ, drop thường không chấp nhận được; cần lưu bền vững hoặc từ chối producer để caller biết yêu cầu chưa được nhận. Với telemetry không quan trọng, drop có thể là lựa chọn hợp lý nếu có metric đếm số message bị bỏ.

**Backpressure** là tín hiệu hoặc cơ chế làm producer giảm tốc khi consumer không theo kịp. Nó có thể là reject, flow control, pull-based consumption, quota hoặc giới hạn tốc độ. Backpressure giúp hệ thống không nhận công việc vượt quá khả năng xử lý bền vững.

## 13. Cách ly consumer concurrency và prefetch

Consumer concurrency xác định số message có thể được xử lý đồng thời. Prefetch xác định số message broker giao trước cho consumer, tùy broker và mô hình acknowledgment.

Concurrency quá thấp làm throughput không tận dụng hết năng lực; quá cao có thể làm downstream quá tải, tạo lock contention hoặc tăng số message đang xử lý dở khi worker bị dừng.

Prefetch quá lớn có thể khiến một consumer giữ nhiều message chưa xử lý, làm các consumer khác thiếu công việc hoặc kéo dài thời gian redelivery sau sự cố. Cần điều chỉnh theo thời gian xử lý, memory, thứ tự, acknowledgment timeout và khả năng downstream.

Khi cách ly workload, hãy đặt concurrency và prefetch riêng cho từng consumer group. Queue batch có thể dùng concurrency thấp để bảo vệ database; queue notification có thể tăng concurrency nếu provider cho phép; queue giao dịch có thể có giới hạn và ưu tiên riêng.

## 14. Priority, fairness và starvation

Một queue có priority có thể ưu tiên công việc khẩn cấp, nhưng nếu message ưu tiên cao đến liên tục, message ưu tiên thấp có thể không bao giờ được xử lý. Đây là starvation.

Các cách kiểm soát:

- Dùng queue riêng cho nhóm priority quan trọng.
- Giới hạn tỷ lệ worker dành cho từng nhóm.
- Dùng weighted fair scheduling hoặc round-robin khi cần công bằng.
- Đặt deadline/expiry để loại bỏ công việc đã hết giá trị.
- Theo dõi tuổi message cũ nhất theo từng priority, không chỉ queue depth tổng.

Priority không thay thế cách ly hoàn toàn. Nếu nhóm ưu tiên cao và thấp vẫn chia sẻ worker, connection pool hoặc downstream quota không giới hạn, nhóm ưu tiên cao vẫn có thể bị ảnh hưởng bởi tài nguyên chung hoặc ngược lại.

## 15. Kết hợp thread pool, connection pool và queue

Một thiết kế bulkhead hiệu quả phải xem xét toàn bộ chuỗi tài nguyên. Ví dụ queue báo cáo có thể có worker pool riêng và connection pool riêng. Nếu worker pool riêng nhưng connection pool vẫn dùng chung với API, báo cáo vẫn có thể chiếm hết database connection.

```mermaid
flowchart LR
    A[API requests] --> T1[API thread pool]
    T1 --> C1[Transaction connection pool]
    B[Report messages] --> Q2[(Report queue)]
    Q2 --> T2[Report worker pool]
    T2 --> C2[Report connection pool]
    C1 --> DB[(Database)]
    C2 --> DB
```

Hai connection pool cùng đi đến một database nên vẫn chia sẻ CPU, storage I/O, locks và giới hạn tổng connection. Bulkhead giảm cạnh tranh ở một số tầng; nó không tạo ra hạ tầng vật lý riêng. Nếu database là điểm nghẽn chung, có thể cần workload management ở database, read replica, giới hạn query hoặc tách storage theo nhu cầu.

Hãy lập bảng tài nguyên theo workload:

| Workload | Thread/worker limit | Connection limit | Queue capacity | Downstream budget |
| --- | ---: | ---: | ---: | --- |
| API giao dịch | Riêng, ưu tiên cao | Pool giao dịch | Hàng đợi ngắn hoặc không queue dài | Database và payment |
| Báo cáo | Pool batch giới hạn | Pool reporting | Queue bền vững có quota | Database/read replica |
| Notification | Worker theo provider quota | Theo nhu cầu | Queue riêng, retry/DLQ | Email/SMS provider |

Giá trị thực tế cần dựa trên đo lường và capacity planning. Bảng giúp làm rõ nơi giới hạn được áp dụng và nơi còn dùng chung.

## 16. Bulkhead khác gì timeout, circuit breaker và rate limit?

Các cơ chế này bổ trợ nhau nhưng giải quyết những vấn đề khác nhau:

| Cơ chế | Mục tiêu chính | Ví dụ |
| --- | --- | --- |
| Bulkhead | Giới hạn tài nguyên hoặc concurrency của một workload | Pool riêng cho báo cáo |
| Timeout/deadline | Giới hạn thời gian chờ | Không chờ đối tác quá 300 ms |
| Circuit breaker | Tạm ngừng gọi dependency đang lỗi | Mở breaker khi tỷ lệ lỗi vượt ngưỡng |
| Rate limit | Giới hạn tốc độ yêu cầu | Tối đa 100 request/giây cho tenant |
| Backpressure | Làm producer giảm tốc khi consumer quá tải | Reject enqueue khi queue đầy |
| Retry policy | Quy định thử lại khi gặp lỗi phù hợp | Backoff có giới hạn cho timeout |

Bulkhead không tự phát hiện dependency lỗi; circuit breaker không tự dành riêng thread; rate limit không tự giới hạn thời gian giữ connection. Một hệ thống có thể cần kết hợp nhiều cơ chế, nhưng mỗi cơ chế phải có owner và metrics rõ.

## 17. Cách ly theo tenant hoặc nhóm khách hàng

Trong hệ thống đa tenant, một tenant có thể tạo burst lớn và làm chậm tenant khác nếu mọi người dùng chung quota. Có thể phân bổ concurrency, queue hoặc rate limit theo tenant/plan.

Ví dụ:

- Tenant thường có giới hạn batch concurrency thấp.
- Tenant enterprise có quota lớn hơn theo hợp đồng.
- Tác vụ nặng được đưa vào queue riêng hoặc lane riêng.
- Một tenant vượt quota bị throttling mà không làm cạn toàn bộ pool.

Không nhất thiết tạo thread pool hoặc connection pool riêng cho từng tenant. Số lượng tenant lớn khiến số pool tăng không kiểm soát và gây lãng phí tài nguyên. Có thể dùng scheduler công bằng, semaphore theo tenant, token bucket hoặc queue partitioning để đạt isolation logic trên một hạ tầng dùng chung.

Isolation theo tenant cũng cần bảo vệ dữ liệu: key queue, cache, connection context và log phải giữ đúng tenant boundary. Giới hạn tài nguyên không thay thế kiểm tra authorization.

## 18. Quan sát sức khỏe của từng pool và queue

Không thể đánh giá bulkhead chỉ bằng việc cấu hình pool riêng. Cần metrics để biết giới hạn có đang hoạt động và workload nào đang gây áp lực.

### 18.1. Thread pool

- Số worker active, idle và maximum.
- Queue depth và tuổi task lâu nhất.
- Thời gian chờ trước khi task bắt đầu.
- Task duration và số task bị reject.
- Số lần timeout, cancellation và lỗi của task.

### 18.2. Connection pool

- Active, idle và maximum connections.
- Số borrower đang chờ.
- Connection acquisition latency và timeout.
- Thời gian giữ connection và transaction.
- Connection leak, validation failure và lỗi database.

### 18.3. Queue và consumer

- Queue depth, message age và enqueue/dequeue rate.
- Consumer concurrency, processing duration và acknowledgment latency.
- Redelivery, retry, dead-letter và message expiry.
- Số message bị reject/drop/coalesce.
- Backlog theo partition, priority hoặc tenant.

Metrics nên gắn với tên workload/pool và có dashboard riêng. Tránh dùng cardinality quá cao như tạo một metric label cho mọi request ID. Có thể dùng trace hoặc log có correlation ID để điều tra từng yêu cầu.

## 19. Kiểm thử khả năng cách ly lỗi

Unit test có thể xác nhận logic từ chối hoặc xử lý quá tải, nhưng isolation cần được kiểm tra ở mức tích hợp và tải. Mục tiêu là chứng minh workload A bị chậm không làm workload B vượt giới hạn SLO hoặc mất khả năng phục vụ ngoài mức đã chấp nhận.

Các kịch bản kiểm thử:

1. Làm pool báo cáo đạt maximum workers và queue đầy; xác nhận pool API vẫn có capacity.
2. Giữ toàn bộ connection reporting pool; xác nhận transaction pool còn có thể lấy connection.
3. Làm notification consumer chậm và tạo backlog; xác nhận queue giao dịch vẫn được xử lý.
4. Làm một dependency timeout; xác nhận concurrency bị giới hạn và không chiếm hết worker.
5. Gửi burst lớn hơn queue capacity; xác nhận producer nhận hành vi overload đã công bố.
6. Dừng worker giữa lúc xử lý; xác nhận redelivery không tạo tác dụng phụ trùng.
7. Scale số replica đến mức tối đa; xác nhận tổng connection vẫn trong ngân sách database.
8. Kiểm tra shutdown; xác nhận pool đóng đúng cách và task/message còn lại được xử lý theo chính sách.

Fault injection nên có giới hạn và thực hiện trong môi trường kiểm thử phù hợp. Không gây tải hoặc ngắt kết nối tùy tiện trên hệ thống production đang phục vụ người dùng.

### 19.1. Kiểm tra isolation bằng tiêu chí định lượng

Trước test, xác định SLO và baseline cho workload không bị lỗi. Ví dụ khi reporting pool bị bão hòa:

- API transaction p95 vẫn nằm trong ngân sách đã đặt.
- Số connection reporting không vượt quota riêng.
- Queue reporting tăng nhưng không chiếm worker của API.
- Producer reporting nhận reject/backpressure khi queue đạt giới hạn.
- Không xuất hiện connection leak hoặc thread starvation ở pool API.

Không nên chỉ kiểm tra “request vẫn thành công”. Một request có thể thành công nhưng mất vài chục giây, vượt SLO và gây trải nghiệm không chấp nhận được.

## 20. Quy trình quyết định có cần tách pool hay không

Tách pool có lợi ích và chi phí. Có thể ra quyết định theo các bước:

1. **Xác định workload:** nhóm các công việc theo latency target, thời gian thực thi, CPU/I/O, mức ưu tiên và downstream.
2. **Đo điểm dùng chung:** tìm pool, queue, connection hoặc quota đang được các nhóm chia sẻ.
3. **Thu thập bằng chứng nhiễm chéo:** so sánh queue wait, pool occupancy, acquisition timeout và latency giữa workload.
4. **Xác định failure domain:** chọn phạm vi cần bảo vệ, ví dụ batch không được chiếm tài nguyên API.
5. **Đặt ngân sách:** tính tổng thread, connection, queue capacity và downstream limit trên toàn số replica.
6. **Chọn cơ chế nhỏ nhất đủ dùng:** pool riêng, semaphore, queue riêng, rate limit hoặc weighted scheduling.
7. **Định nghĩa overload behavior:** reject, wait, drop, coalesce hoặc lưu bền vững theo semantics.
8. **Thêm metrics và alert:** theo dõi từng pool, backlog, wait time và reject rate.
9. **Kiểm thử isolation:** tạo tải hoặc lỗi ở một workload và đo ảnh hưởng lên workload còn lại.
10. **Đánh giá lại sau triển khai:** điều chỉnh capacity theo tải thực, không tăng giới hạn chỉ để che dấu saturation.

Nếu không có bằng chứng rằng workload gây nhiễm chéo, một pool chung có giới hạn và metrics tốt có thể là lựa chọn đơn giản hơn. Nếu có SLO khác biệt hoặc một workload có thể gây quá tải cho phần còn lại, tách pool trở nên hợp lý.

## 21. Các anti-pattern thường gặp

**Tạo pool riêng cho mọi endpoint:** số pool tăng nhanh, capacity bị phân mảnh và tổng thread/connection vượt ngân sách. Chỉ tách theo failure domain hoặc workload có đặc tính khác biệt.

**Dùng queue vô hạn:** backlog tăng không kiểm soát, latency và memory tăng. Dùng queue hữu hạn, backpressure và chính sách khi đầy.

**Tăng thread để xử lý queue chậm:** có thể làm CPU, memory và downstream quá tải hơn. Tìm nguyên nhân task chậm và đặt concurrency phù hợp.

**Tách thread pool nhưng dùng chung connection pool không giới hạn:** workload vẫn có thể tranh chấp connection. Cần xem toàn bộ resource graph.

**Tăng database connection để hết timeout:** nhiều connection hơn có thể làm database bão hòa và truy vấn chậm hơn. Tính tổng budget và đo capacity database.

**Không xử lý task/message bị từ chối:** caller nghĩ công việc đã được nhận trong khi hệ thống đã bỏ nó. Công bố lỗi overload và có cơ chế retry/lưu lại phù hợp.

**Drop message nghiệp vụ quan trọng:** có thể mất lệnh thanh toán, đơn hàng hoặc cập nhật trạng thái. Chỉ drop khi hợp đồng cho phép và có quan sát số lượng bị bỏ.

**Ưu tiên cao không giới hạn:** message ưu tiên thấp bị starvation. Dùng fairness, quota hoặc worker allocation theo trọng số.

**Đo queue depth mà bỏ qua tuổi message:** queue nhỏ vẫn có thể chứa một message đã chờ quá lâu. Theo dõi oldest age và thời gian xử lý.

**Coi bulkhead là cách ly vật lý:** các pool có thể vẫn chia sẻ CPU, database, network hoặc storage. Ghi rõ failure domain thực sự được cách ly đến đâu.

## 22. Checklist tự đánh giá

Khi thiết kế hoặc review pool và queue, hãy xác nhận:

- [ ] Đã xác định workload có SLO, thời gian xử lý và đặc tính CPU/I/O khác nhau.
- [ ] Đã có bằng chứng về contention hoặc nguy cơ nhiễm chéo.
- [ ] Thread pool có giới hạn worker và queue hữu hạn.
- [ ] Hành vi khi submit task bị từ chối được xử lý rõ ràng.
- [ ] Connection pool có maximum size, acquisition timeout và lifecycle rõ.
- [ ] Tổng connection của mọi pool/replica nằm trong ngân sách database.
- [ ] Transaction và connection được giữ trong thời gian ngắn nhất phù hợp với nghiệp vụ.
- [ ] Queue có capacity, retention và overload policy rõ.
- [ ] Consumer concurrency và prefetch phù hợp với downstream capacity.
- [ ] Có cơ chế backpressure, retry và dead-letter phù hợp với loại công việc.
- [ ] Priority không tạo starvation cho workload khác.
- [ ] Đã xem xét resource graph để tìm các điểm dùng chung còn lại.
- [ ] Metrics bao gồm occupancy, wait time, queue age, reject và timeout.
- [ ] Có test chứng minh workload lỗi không chiếm hết tài nguyên workload khác.
- [ ] Chi phí vận hành và capacity fragmentation của pool riêng đã được cân nhắc.

## 23. Kết luận

Cách ly thread pool, connection pool và hàng đợi giúp giới hạn phạm vi ảnh hưởng khi một workload chậm, lỗi hoặc tạo burst lớn. Thread pool bảo vệ worker, connection pool bảo vệ quota kết nối và queue tách thời điểm producer/consumer xử lý. Các giới hạn này cần đi kèm queue hữu hạn, backpressure, overload policy, timeout, retry và metrics.

Không phải lúc nào cũng cần pool riêng. Hãy tách khi workload có SLO, thời gian giữ tài nguyên hoặc failure domain khác biệt và có bằng chứng về nguy cơ nhiễm chéo. Tính tổng capacity trên toàn hệ thống, nhận diện tài nguyên còn dùng chung và kiểm thử bằng fault injection/load test để xác nhận bulkhead thực sự bảo vệ được luồng quan trọng mà không làm phân mảnh tài nguyên quá mức.
