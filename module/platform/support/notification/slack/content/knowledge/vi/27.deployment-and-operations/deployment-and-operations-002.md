# Cấp tài nguyên cho worker, executor, connection pool và hàng đợi

Hệ thống thông báo Slack thường nhận sự kiện nhanh hơn tốc độ có thể gửi ra Slack. Một đợt deploy, cảnh báo lỗi diện rộng hoặc nhiều ticket cùng thay đổi có thể tạo hàng trăm notification trong thời gian ngắn. Nếu mỗi request web tự gửi Slack đồng bộ, ứng dụng dễ giữ thread quá lâu, cạn connection, làm nghẽn database hoặc vượt rate limit của Slack.

Hãy tách tiếp nhận sự kiện khỏi việc gửi notification. Một worker nền lấy job từ hàng đợi, kiểm tra trạng thái, áp dụng rate limit rồi gọi Slack. Executor giới hạn số tác vụ chạy đồng thời; connection pool giới hạn số kết nối HTTP/DB; hàng đợi hấp thụ burst trong một khoảng thời gian hữu hạn. Bốn thành phần phải được sizing cùng nhau, vì tăng worker mà không tăng khả năng phục vụ downstream chỉ chuyển điểm nghẽn sang nơi khác.

## 1. Bốn loại tài nguyên có vai trò khác nhau

| Thành phần | Vai trò | Nếu thiếu | Nếu cấp quá nhiều |
|---|---|---|---|
| Worker | Thực thi một notification job từ lúc claim đến lúc ghi kết quả | Queue tăng, notification đến chậm | Tăng tranh chấp, áp lực lên Slack/DB và số tác vụ đang chờ I/O |
| Executor/thread pool | Quản lý số worker chạy đồng thời và cách xếp hàng task | Không đủ thread để xử lý tải bình thường | Thread context, memory và chuyển đổi lịch chạy tăng; downstream có thể bị quá tải |
| HTTP connection pool | Tái sử dụng và giới hạn kết nối tới Slack API/webhook | Worker chờ kết nối, latency tăng | Tăng socket/file descriptor và có thể tạo quá nhiều request đồng thời |
| Queue | Lưu job chờ xử lý, retry hoặc đến lịch gửi | Burst bị từ chối hoặc mất nếu không bền vững | Backlog già, chiếm storage/memory và notification hết hạn trước khi gửi |

Ngoài ra, ứng dụng còn có database connection pool, scheduler, CPU, memory, rate limiter và thread dùng để nhận HTTP/Socket Mode payload. Không nên xem tất cả là một pool duy nhất.

## 2. Tách đường nhận event và đường gửi Slack

Một kiến trúc thường dùng trong Java/Spring:

```mermaid
flowchart LR
    A[Slack Events / HTTP API / Business Event] --> B[Ingress Controller hoặc Socket Handler]
    B --> C[Validate + Persist Inbox/Outbox]
    C --> D[Durable Queue]
    D --> E[Dispatcher / Worker Executor]
    E --> F[Rate Limiter]
    F --> G[Slack HTTP Client]
    G --> H[Slack Web API / Incoming Webhook]
    E --> I[Delivery State Store]
    H --> I
    E --> J[Retry / Delayed Queue]
```

Ingress chỉ nên xác thực request, kiểm tra dữ liệu cơ bản và ghi event/job bền vững. Với Events API hoặc button interaction, cần acknowledge Slack trong thời hạn giao thức yêu cầu; không chờ một worker gửi notification hoàn tất rồi mới ack. Với Socket Mode, ack envelope bằng response WebSocket; với HTTP mode, trả HTTP 2xx đúng hạn.

Worker thực hiện các bước tốn thời gian: render template, kiểm tra installation và recipient, rate limit, gọi Slack, phân loại response, lưu trạng thái và lên lịch retry. Tách hai đường giúp một đợt Slack chậm không làm ingress ngừng nhận sự kiện.

Không ack thành công trước khi event quan trọng được ghi bền vững. Nếu queue hoặc database không nhận được job, trả lỗi phù hợp để cơ chế delivery có thể retry; không báo đã nhận rồi làm mất notification.

## 3. Ước lượng concurrency bằng throughput và latency

Đừng chọn số worker theo cảm tính hoặc chỉ theo số CPU. Gửi Slack chủ yếu là tác vụ I/O mạng; số worker phù hợp phụ thuộc tốc độ job đến, thời gian gọi Slack, rate limit và giới hạn connection.

Định luật Little cho hệ thống ổn định:

\[
L = \lambda \times W
\]

Trong đó:

- `L` là số tác vụ trung bình đang ở trong hệ thống (hoặc số tác vụ đồng thời trong phạm vi đang xét).
- `λ` là throughput trung bình, tính bằng job/giây.
- `W` là thời gian trung bình một job ở trong phạm vi đó, tính bằng giây.

Với worker đang giữ một lần gọi Slack, ước lượng concurrency cần thiết:

\[
C_{needed} \approx \lambda_{target} \times W_{send}
\]

Ví dụ, nếu mục tiêu là 4 lần gửi/giây và thời gian request trung bình là 0,5 giây, cần khoảng 2 request đang chạy đồng thời để đạt throughput đó. Đây chỉ là ước lượng ban đầu; phải cộng headroom cho biến động latency và đo lại trong môi trường thực tế.

Tuy nhiên, số worker không được vượt giới hạn cho phép của Slack. Mục tiêu throughput thực tế bị chặn bởi năng lực nhỏ nhất:

\[
\lambda_{actual} \leq \min(\lambda_{Slack},\ C/W_{send},\ C_{http}/W_{http},\ \lambda_{database})
\]

`λSlack` phụ thuộc method, workspace và đôi khi channel; không có một quota chung áp dụng cho mọi Slack API. Dùng response `429` và `Retry-After` cùng tài liệu method làm căn cứ điều chỉnh.

### Ví dụ sizing ban đầu

Giả sử một service nhận trung bình 2 notification/giây, trong burst lên 8/giây. Thời gian gửi trung bình 400 ms, p95 là 1,2 giây. Có thể bắt đầu thử với 4–6 worker cho nhiều channel độc lập, nhưng phải áp rate limiter theo bucket và theo dõi p95 queue wait, 429, HTTP pool pending và DB pool pending. Nếu toàn bộ 8 notification đều vào cùng một channel, tăng worker không làm tăng tốc độ gửi được phép cho channel đó.

Đây là ví dụ minh họa, không phải cấu hình mặc định. Đo tải thật, độ trễ Slack, số workspace/channel và độ quan trọng của notification trước khi chốt.

## 4. Tính cả số replica khi triển khai nhiều instance

Giới hạn executor thường áp dụng trên từng JVM. Nếu mỗi replica có 8 worker và deployment chạy 5 replica, hệ thống có thể tạo tối đa 40 request đồng thời, không phải 8. Khi autoscaling tăng replica, tổng concurrency tiếp tục tăng.

Với giới hạn cần áp dụng toàn hệ thống, dùng distributed rate limiter hoặc quota coordinator theo workspace/method/channel. Một limiter chỉ nằm trong bộ nhớ của từng pod không thể bảo đảm tổng tốc độ của toàn deployment.

Nên phân biệt:

- **Giới hạn cục bộ:** số worker, HTTP connections và DB connections trên một instance.
- **Giới hạn toàn cục:** tốc độ gửi Slack theo workspace/method/channel, quota nghiệp vụ và số notification cùng loại.
- **Giới hạn hạ tầng:** số replica, CPU, memory, socket/file descriptor và capacity của broker/database.

Khi scale ngang, tính tổng worker tối đa từ cấu hình mỗi replica nhân số replica lớn nhất của autoscaler. Bảo đảm distributed limiter vẫn giữ tổng tốc độ trong giới hạn dù replica tăng hoặc restart.

## 5. Cấu hình executor có giới hạn trong Spring

Với `ThreadPoolTaskExecutor`, cấu hình rõ core size, max size, queue capacity, thread name và chính sách từ chối. Không để queue mặc định không giới hạn hấp thụ mọi burst; queue vô hạn có thể làm memory tăng dần trong khi Slack đang bị rate limit.

Ví dụ cấu hình:

```java
@Configuration
public class SlackWorkerConfiguration {

    @Bean("slackNotificationExecutor")
    public ThreadPoolTaskExecutor slackNotificationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("slack-notify-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy());
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }
}
```

Các con số trong ví dụ chỉ để minh họa cách cấu hình. Hãy thay bằng giá trị được đo và tính theo số replica. Spring container tự gọi lifecycle initialization cho bean `ThreadPoolTaskExecutor`; không cần gọi `initialize()` thủ công trong phương thức `@Bean`. Với Spring Boot, có thể dùng `@Bean` riêng hoặc cấu hình executor theo convention của phiên bản Spring đang dùng.

### Chọn queue capacity

`queueCapacity` là số task đang chờ trong executor, không phải số job bền vững toàn hệ thống. Queue quá lớn làm tăng thời gian chờ và có thể khiến notification cũ hết TTL trước khi được gửi. Queue quá nhỏ có thể từ chối task trong burst ngắn.

Ước lượng ban đầu:

\[
Q \approx \lambda_{peak} \times T_{buffer}
\]

Trong đó `Tbuffer` là khoảng burst mà hệ thống muốn hấp thụ trước khi backpressure xảy ra. Ví dụ 6 job/giây trong 20 giây tương ứng khoảng 120 job backlog nếu worker không tăng throughput trong burst đó. Sau đó phải kiểm tra thời gian drain queue và TTL của notification.

Không dùng công thức này để tạo queue vô hạn. Nếu arrival rate dài hạn lớn hơn service rate, queue sẽ tiếp tục tăng dù capacity ban đầu lớn đến đâu. Khi queue đầy, cần một hành động rõ ràng như từ chối ingress, giữ job trong durable broker, gộp cảnh báo hoặc chuyển sang dead-letter theo policy.

### Chính sách từ chối task

`AbortPolicy` ném `RejectedExecutionException`; caller phải xử lý bằng cách để job ở durable queue, retry dispatch sau hoặc ghi trạng thái overload. Không bỏ exception rồi coi job đã được nhận.

`CallerRunsPolicy` có thể tạo backpressure trong một số worker pipeline, nhưng nếu task được submit từ HTTP request hoặc Socket Mode handler, nó có thể chạy tác vụ gửi Slack ngay trên thread cần acknowledge payload. Điều đó dễ vượt cửa sổ 3 giây. Không dùng `CallerRunsPolicy` ở ingress path cần ack nhanh.

Tránh `DiscardPolicy` và `DiscardOldestPolicy` cho notification quan trọng vì task có thể bị bỏ mà không có trạng thái rõ ràng. Nếu nghiệp vụ cho phép drop/coalesce cảnh báo ít quan trọng, hãy thực hiện bằng policy tường minh và ghi metric/audit.

## 6. Dùng executor riêng cho các loại công việc

Không nên để mọi công việc dùng chung một pool. Một tác vụ chậm có thể chiếm hết thread và chặn loại notification khác.

Có thể tách:

- `slack-ingress-executor`: xử lý công việc rất ngắn nếu transport cần dispatch nội bộ; không dùng cho tác vụ gửi dài.
- `slack-critical-executor`: xử lý cảnh báo ưu tiên cao với concurrency và quota được kiểm soát.
- `slack-bulk-executor`: gửi thông báo định kỳ hoặc batch, có thể tạm dừng khi Slack rate limit.
- `slack-retry-scheduler`: chỉ đánh thức job đến hạn, không giữ thread ngủ trong suốt thời gian chờ.
- `slack-maintenance-executor`: dọn job hết TTL, reconcile và cập nhật trạng thái.

Không tạo quá nhiều pool nhỏ nếu không có nhu cầu cô lập cụ thể; mỗi pool đều tiêu thụ thread và làm phức tạp vận hành. Thường bắt đầu với một worker pool gửi Slack có bounded queue, một scheduler nhỏ và tách thêm lane ưu tiên khi có số liệu chứng minh cần thiết.

## 7. Không dùng thread của request để chờ Slack

Controller hoặc event handler không nên thực hiện chuỗi: nhận request → gọi Slack → retry → sleep → gọi lại. Điều này giữ thread inbound trong thời gian mạng không ổn định và có thể làm cạn servlet thread pool.

Thay vào đó:

1. Xác thực request/event.
2. Ghi notification job vào outbox hoặc durable queue.
3. Ack HTTP/Socket Mode trong thời hạn.
4. Worker claim job và thực hiện gửi.
5. Lưu kết quả hoặc `next_attempt_at`.
6. Worker khác xử lý retry khi đến hạn.

Ví dụ endpoint chỉ ghi job:

```java
@RestController
@RequestMapping("/internal/notifications")
public class NotificationController {
    private final NotificationOutbox outbox;

    @PostMapping
    public ResponseEntity<Void> create(@RequestBody NotificationCommand command) {
        outbox.enqueue(command);
        return ResponseEntity.accepted().build();
    }
}
```

Đây là endpoint nội bộ minh họa; endpoint nhận Slack Events API phải tuân theo xác minh chữ ký và schema Slack. Với Slack ingress, hãy persist event trước khi trả ack. `202 Accepted` chỉ phù hợp khi ứng dụng đã ghi nhận công việc bền vững.

## 8. Chọn queue: in-memory hay durable

Executor queue chỉ giữ task trong bộ nhớ JVM. Khi pod restart, process crash hoặc autoscaler terminate instance, task có thể mất. Vì vậy, không dùng queue trong executor làm nơi lưu duy nhất cho notification quan trọng.

| Loại queue | Phù hợp | Hạn chế |
|---|---|---|
| `ThreadPoolTaskExecutor` queue | Buffer task ngắn trong một JVM | Mất khi process chết; không chia sẻ giữa replicas |
| Database outbox | Bảo đảm job được commit cùng thay đổi nghiệp vụ | Cần polling/claim, index và dọn dữ liệu |
| Message broker durable | Fan-out, delayed delivery, nhiều consumer và scale ngang | Cần vận hành broker, ack/visibility timeout và dead-letter |
| Redis queue có persistence phù hợp | Dispatch nhanh và coordination | Cần cấu hình persistence/HA đúng; không giả định mọi Redis list là durable |

Với cảnh báo quan trọng, dùng transactional outbox hoặc durable broker. Executor chỉ là lớp thực thi consumer. Nếu queue broker có backlog, số worker có thể tăng trong giới hạn rate limiter và connection pool.

### Outbox pattern

Ghi sự kiện nghiệp vụ và notification job trong cùng transaction database. Một dispatcher đọc outbox, publish vào broker hoặc để worker claim trực tiếp. Nếu process chết sau khi transaction commit nhưng trước khi publish, dispatcher có thể publish lại; do đó consumer vẫn phải idempotent.

Một job nên có:

- `notification_id` duy nhất.
- `event_id`/correlation ID nguồn.
- `installation_id`, workspace và channel alias.
- `delivery_mode` và method.
- `priority`, `created_at`, `expires_at`.
- `attempt_count`, `next_attempt_at`.
- `status` và `last_error_code`.

Không lưu Bot Token hoặc Incoming Webhook URL trong job. Worker resolve credential từ installation/secret store khi gửi.

## 9. Giới hạn worker theo rate limit của Slack

Worker concurrency và tốc độ request là hai thông số khác nhau. Tám worker có thể gửi nhanh hơn giới hạn Slack nếu mỗi request trả về rất nhanh. Ngược lại, hai worker có thể đủ cho throughput mục tiêu nếu latency cao và rate limit thấp.

Áp rate limiter trước khi gọi Slack. Khóa bucket phải phản ánh phạm vi limit, ví dụ workspace + method và bổ sung channel cho các luồng gửi message có giới hạn theo channel. Nhiều replica cần dùng limiter phân tán hoặc broker partition/coordinator để tổng tốc độ không vượt quota.

Khi nhận HTTP 429:

1. Đọc `Retry-After` từ HTTP response header.
2. Tính thời điểm sớm nhất được gọi lại.
3. Cập nhật `blocked_until` của bucket tương ứng.
4. Đưa job vào delayed queue hoặc lưu `next_attempt_at`.
5. Các worker khác kiểm tra bucket trước khi gửi request tiếp theo.

Không giữ worker ở `Thread.sleep()` trong suốt thời gian chờ. Worker nên trả job về queue có lịch; scheduler chỉ đánh thức job khi đến hạn. Không retry ngay hoặc bỏ qua `Retry-After`.

## 10. Connection pool HTTP tới Slack

Slack API và Incoming Webhooks sử dụng outbound HTTP. Connection pool giúp tái sử dụng TCP/TLS connection, giới hạn số request đang dùng socket và tránh tạo connection mới cho từng notification.

Các tham số cần quan sát/cấu hình tùy HTTP client mà Slack Java SDK hoặc ứng dụng đang dùng:

- Maximum total connections.
- Maximum connections per route/host.
- Connection acquisition timeout: thời gian chờ lấy connection từ pool.
- Connect timeout: thời gian thiết lập kết nối.
- Read/response timeout: thời gian chờ response.
- Idle connection eviction và keep-alive.
- TLS/proxy configuration nếu chạy trong mạng doanh nghiệp.

Không giả định mọi phiên bản Slack Java SDK dùng cùng một HTTP transport hoặc expose cùng một API cấu hình. Kiểm tra dependency và HTTP client thực tế trong ứng dụng; cấu hình pool tại đúng lớp transport đang được sử dụng.

### Căn chỉnh HTTP pool với worker

Nếu có 8 worker có thể cùng gửi Slack nhưng HTTP pool chỉ có 2 connection, 6 worker còn lại sẽ chờ lấy connection. Queue ẩn trong HTTP pool làm latency tăng và khó quan sát nếu chỉ nhìn executor.

Nếu HTTP pool có 100 connection nhưng chỉ có 8 worker, pool lớn không làm throughput tăng; nó chỉ tăng tài nguyên socket tiềm năng. Bắt đầu bằng việc căn số connection khả dụng cho Slack với concurrency gửi thực tế, sau đó đo connection pending, connection leased và thời gian chờ pool.

Nếu một worker chỉ giữ một request Slack tại một thời điểm, `maxConnectionsPerRoute` nên đủ cho concurrency mục tiêu của route đó. Nếu app gọi nhiều Slack host/route hoặc upload file qua endpoint khác, phân tích từng route và tránh để upload chiếm hết connection dành cho message khẩn cấp.

### Timeout phải có giới hạn

Thiết lập connect timeout và response timeout hữu hạn. Timeout quá dài giữ worker và connection lâu, khiến backlog tăng; timeout quá ngắn tạo lỗi giả khi Slack đang phản hồi bình thường. Chọn dựa trên latency percentile đo được, mạng/proxy và SLA notification.

Timeout sau khi request body đã gửi có thể tạo kết quả `UNKNOWN`: Slack có thể đã nhận message nhưng client chưa nhận response. Không tự động retry gửi message mới mà không có chính sách duplicate/reconciliation.

## 11. Connection pool database

Worker thường cần database để claim job, đọc installation/token metadata, ghi delivery state và lên lịch retry. Tuy nhiên, không nên giữ một DB connection hoặc transaction trong lúc chờ Slack HTTP response.

Mô hình tốt:

1. Mở transaction ngắn để claim job và lấy snapshot cần thiết.
2. Commit transaction, giải phóng DB connection.
3. Gọi Slack qua HTTP client.
4. Mở transaction ngắn khác để ghi accepted/failure/retry state.

DB pool có thể nhỏ hơn worker pool nếu mỗi worker chỉ truy cập DB ở các đoạn ngắn và không đồng thời giữ connection. Nếu mỗi worker giữ connection suốt request Slack, pool sẽ bị chiếm bởi thời gian mạng và throughput database giảm mạnh.

Với HikariCP trong Spring Boot, theo dõi active, idle, pending, acquisition time và timeout. Không tăng `maximumPoolSize` chỉ để hết cảnh báo pending; trước tiên xác định query chậm, transaction dài, lock contention hay số worker đang truy cập DB quá cao. Tổng connection của tất cả replica phải nằm trong ngân sách database.

## 12. Giữ pool và executor độc lập với các tác vụ khác

Slack notification không nên dùng chung hoàn toàn tài nguyên với API nghiệp vụ quan trọng. Nếu một đợt bulk notification chiếm hết HTTP connection hoặc worker thread, request xử lý đơn hàng hoặc authentication có thể bị ảnh hưởng.

Có thể cô lập bằng:

- Executor riêng cho notification.
- HTTP client/connection pool riêng cho Slack.
- Database transaction ngắn và pool budget được phân bổ rõ.
- Rate limiter riêng theo workspace/method/channel.
- Queue/consumer riêng cho notification ưu tiên cao và bulk.
- Timeout và circuit breaker riêng cho Slack.

Không nhân đôi mọi tài nguyên một cách máy móc. Mỗi pool riêng làm tăng tổng ngân sách connection/thread. Cần tính tổng across replicas và giới hạn ở mức hạ tầng cho phép.

## 13. Backpressure khi queue tăng

Backpressure là cơ chế làm chậm hoặc từ chối công việc mới khi downstream không thể xử lý kịp. Nếu queue tăng liên tục, tăng số worker không phải lúc nào cũng đúng vì Slack có thể đang rate limit hoặc HTTP connection pool đã bão hòa.

Các cách phản ứng:

- Từ chối hoặc trì hoãn job ít quan trọng khi queue vượt ngưỡng.
- Gộp nhiều event tương tự thành một notification tóm tắt.
- Coalesce trạng thái: nếu cùng incident có 20 lần cập nhật liên tiếp, chỉ gửi trạng thái mới nhất theo policy.
- Ưu tiên cảnh báo nghiêm trọng và giữ báo cáo định kỳ ở lane bulk.
- Giới hạn số job đang claim trên mỗi installation/channel.
- Dừng consumer khi broker/DB/downstream quá tải.
- Áp TTL; không gửi cảnh báo đã lỗi thời chỉ vì queue vừa được drain.

Không drop job âm thầm. Mọi suppression/coalescing cần có lý do và metric để người vận hành phân biệt notification bị bỏ theo policy với notification bị mất do lỗi.

## 14. Retry queue và scheduler

Retry là một phần của tải hệ thống. Nếu retry được đưa lại ngay vào đầu queue, các job lỗi có thể chiếm worker và làm job mới bị đói.

Thiết kế retry nên:

- Lưu `attempt_count` và `next_attempt_at`.
- Dùng exponential backoff + jitter cho lỗi tạm thời không có thời gian chờ cụ thể.
- Với HTTP 429, tuân thủ `Retry-After`.
- Dùng delayed queue hoặc scheduler bền vững; không sleep trong worker.
- Giới hạn số lần thử, tổng thời gian và TTL notification.
- Chuyển job hết retry budget vào dead-letter queue.
- Không retry lỗi payload, scope hoặc token bị thu hồi như lỗi mạng.
- Xử lý timeout sau khi gửi như `UNKNOWN` nếu có nguy cơ Slack đã nhận message.

Retry scheduler không cần nhiều thread. Nhiệm vụ của nó là tìm job đến hạn và dispatch sang worker executor. Tách scheduler khỏi worker pool giúp các worker gửi không bị chiếm bởi các tác vụ chỉ đang chờ thời gian.

## 15. Hàng đợi ưu tiên và công bằng giữa workspace

Một workspace có lượng notification lớn không nên chiếm toàn bộ worker của các workspace khác. Có thể phân phối theo partition hoặc quota:

- Giới hạn số job đang chạy đồng thời trên mỗi workspace.
- Giới hạn tốc độ theo workspace/method/channel.
- Dùng weighted fair scheduling để luân phiên workspace thay vì chỉ lấy FIFO toàn cục.
- Dành lane ưu tiên cho incident critical, nhưng vẫn áp rate limit của Slack.
- Dùng quota riêng cho bulk/periodic notifications.

Không để priority cao bỏ qua authorization, rate limit hoặc TTL. Ưu tiên chỉ quyết định job nào được xử lý trước khi nhiều job cùng đủ điều kiện.

Ví dụ phân loại:

| Priority | Loại notification | Chính sách |
|---|---|---|
| Critical | Sự cố production, bảo mật, outage | Queue riêng hoặc weight cao; escalation nếu không gửi được |
| Normal | Ticket được assign, workflow cập nhật | Xử lý theo thứ tự và quota workspace |
| Bulk | Báo cáo định kỳ, tổng hợp sự kiện | Giới hạn concurrency; có thể trì hoãn khi Slack bị giới hạn |
| Suppressible | Cập nhật trạng thái lặp hoặc không còn giá trị | Coalesce hoặc bỏ theo policy có audit |

## 16. Graceful shutdown và triển khai rolling update

Khi pod nhận SIGTERM, không nên dừng process ngay trong khi worker đang gửi Slack hoặc đang cập nhật trạng thái. Một shutdown an toàn cần:

1. Ngừng nhận job mới hoặc pause queue consumer.
2. Không claim thêm job sau thời điểm shutdown bắt đầu.
3. Chờ các job đang chạy hoàn tất trong khoảng grace period.
4. Job chưa bắt đầu phải được trả về queue hoặc để lease hết hạn an toàn.
5. Job đang gửi mà kết quả không rõ phải được đánh dấu/đối soát theo policy, không giả định thất bại.
6. Đóng HTTP client, connection pool, scheduler và executor theo thứ tự phù hợp.
7. Thoát process trước khi orchestrator buộc kill container.

Ví dụ `ThreadPoolTaskExecutor` dùng `setWaitForTasksToCompleteOnShutdown(true)` và `setAwaitTerminationSeconds(...)` giúp chờ task đang chạy. Tuy nhiên, broker consumer cũng phải pause/stop đúng lifecycle; chỉ cấu hình executor không đủ để bảo đảm message queue không bị ack sớm hoặc mất job.

Trong Kubernetes, đặt `terminationGracePeriodSeconds` lớn hơn thời gian drain dự kiến và cấu hình readiness để pod ngừng nhận việc trước khi shutdown. Grace period không nên dài vô hạn; durable queue và job lease phải giúp instance khác tiếp tục công việc nếu pod bị kill.

## 17. Hỗ trợ Java virtual threads

Với JDK 21+, virtual threads có thể giảm chi phí thread cho workload I/O-bound và giúp code blocking dễ viết. Tuy nhiên, virtual threads không làm Slack tăng rate limit, không tạo thêm HTTP connections vô hạn và không giải quyết queue/backpressure.

Nếu dùng virtual threads:

- Vẫn giới hạn số request Slack đồng thời bằng semaphore/rate limiter.
- Vẫn giới hạn HTTP connection pool và database pool.
- Không tạo một virtual thread cho mọi job backlog nếu queue không được giới hạn.
- Kiểm tra thư viện HTTP/database có hành vi phù hợp với virtual threads và tránh pinning lâu.
- Dùng durable queue để kiểm soát số job đang được dispatch.

Virtual threads là lựa chọn triển khai executor, không phải thay thế cho capacity planning. Nếu throughput bị chặn bởi Slack `429`, tăng số virtual threads chỉ làm tăng số tác vụ chờ hoặc retry.

## 18. Ví dụ cấu hình và các giới hạn cần đồng bộ

Một cấu hình ban đầu cần xác định các thông số sau:

| Thông số | Ví dụ tên cấu hình | Cách chọn |
|---|---|---|
| Worker core/max | `slack.worker.core`, `slack.worker.max` | Từ throughput mục tiêu, latency và quota Slack |
| Executor queue | `slack.worker.queue-capacity` | Từ burst cần hấp thụ và thời gian chờ tối đa |
| HTTP max connections | `slack.http.max-connections` | Căn với concurrency outbound và route |
| HTTP timeout | `slack.http.connect-timeout`, `slack.http.response-timeout` | Theo latency percentile, mạng và SLA |
| DB pool | `spring.datasource.hikari.maximum-pool-size` | Theo tổng ngân sách DB và thời gian giữ connection |
| Queue consumer concurrency | `slack.queue.concurrency` | Không vượt worker/HTTP/rate limit capacity |
| Per-workspace quota | `slack.rate-limit.workspace` | Theo Slack method và installation |
| Per-channel quota | `slack.rate-limit.channel` | Theo chính sách gửi message của Slack |
| Job TTL | `slack.notification.ttl` | Theo thời gian thông báo còn hữu ích |
| Retry budget | `slack.retry.max-attempts`, `slack.retry.max-age` | Theo mức độ quan trọng và khả năng phục hồi |

Ví dụ cấu hình YAML minh họa:

```yaml
slack:
  worker:
    core: 4
    max: 8
    queue-capacity: 200
  http:
    max-connections: 8
    connect-timeout: 2s
    response-timeout: 5s
  queue:
    concurrency: 6
  retry:
    max-attempts: 5
    max-age: 30m
  notification:
    ttl: 2h
```

Các giá trị trên chỉ là ví dụ để minh họa cấu trúc cấu hình, không phải khuyến nghị production. `queue.concurrency` không nên vượt số worker thực sự sẵn sàng; HTTP pool phải đủ cho concurrency nhưng không được vượt ngân sách socket; retry max-age và TTL phải phù hợp nghiệp vụ. Khi chạy nhiều replica, tính tổng concurrency và quota toàn hệ thống.

## 19. Quan sát executor, connection pool và queue

Không thể sizing tốt nếu chỉ nhìn CPU. Cần metric ở từng tầng:

### Worker/executor

- Active thread count.
- Pool size, core/max size.
- Executor queue depth và remaining capacity.
- Task rejected count.
- Task execution duration và queue wait time.
- Worker exception và số job bị retry/dead-letter.

### HTTP connection pool

- Total, leased, available và pending connections (tên metric tùy HTTP client).
- Connection acquisition wait time.
- Connect timeout, response timeout và connection reset.
- HTTP request duration theo Slack method/host.
- Số request đồng thời và tỷ lệ 429/5xx.

### Database pool

- Active/idle/pending connections.
- Connection acquisition time và timeout.
- Query duration, transaction duration và lock wait.
- Số job claim/commit thất bại.

### Queue và delivery

- Queue depth và tuổi job lâu nhất.
- Arrival rate, completion rate và drain rate.
- Số job theo priority, workspace, trạng thái và tuổi.
- Số job hết TTL, suppressed, coalesced và dead-letter.
- Thời gian từ event phát sinh đến khi Slack chấp nhận request.
- Retry count, `Retry-After` và thời gian bucket bị block.

Không dùng token, webhook URL hoặc nội dung message làm metric label. Dùng workspace alias, method, delivery mode và priority với cardinality được kiểm soát.

## 20. Cách tìm đúng điểm nghẽn

| Dấu hiệu | Điểm nghẽn có thể | Hướng kiểm tra |
|---|---|---|
| Executor queue tăng, active threads luôn bằng max | Worker không xử lý kịp hoặc Slack response chậm | Đo request latency, 429, timeout và worker duration |
| HTTP pool pending cao, leased gần max | Thiếu connection hoặc request giữ connection quá lâu | Kiểm tra pool size, timeout, response body consumption và route |
| Worker rảnh nhưng queue không giảm | Consumer/dispatcher không claim job hoặc rate limiter đang block | Kiểm tra broker lag, `blocked_until`, scheduler và consumer health |
| DB pool pending cao | Query/transaction dài hoặc quá nhiều worker truy cập DB cùng lúc | Kiểm tra Hikari metrics, lock và transaction quanh HTTP call |
| 429 tăng khi autoscaling | Tổng tốc độ tăng theo số replica nhưng limiter chỉ cục bộ | Dùng distributed limiter và quota theo workspace/method/channel |
| CPU cao nhưng HTTP latency bình thường | Template/rendering, serialization, logging hoặc JSON processing tốn CPU | Profile CPU và giảm xử lý lặp |
| Queue lớn nhưng nhiều job hết TTL | Backlog vượt thời gian hữu ích của notification | Coalesce, tăng năng lực có kiểm soát hoặc giảm arrival rate |
| Shutdown làm mất job | Ack/claim/lease không phối hợp với graceful shutdown | Kiểm tra durable queue, visibility timeout và job state transitions |

Không tăng mọi pool cùng lúc. Thay đổi một nhóm thông số, chạy tải đại diện, quan sát throughput, latency, queue age và lỗi để biết bottleneck đã dịch chuyển hay chưa.

## 21. Kiểm thử capacity và overload

Kiểm thử tải nên phản ánh phân bố thật: nhiều workspace, nhiều channel, burst và tỷ lệ lỗi Slack. Không chỉ chạy một luồng đều đặn.

Các kịch bản nên có:

- Tải bình thường trong thời gian đủ dài để xác định throughput ổn định.
- Burst ngắn để kiểm tra queue capacity và backpressure.
- Slack response chậm để kiểm tra worker/HTTP pool saturation.
- HTTP 429 với `Retry-After` để kiểm tra delayed queue và distributed limiter.
- HTTP 5xx hoặc network timeout để kiểm tra retry budget và `UNKNOWN`.
- Một workspace bị giới hạn trong khi workspace khác vẫn có thể xử lý theo bucket riêng.
- Database chậm hoặc unavailable để kiểm tra ingress không ack mất job.
- Executor queue đầy để xác minh rejection được xử lý, không drop âm thầm.
- Rolling shutdown khi có job đang chạy và job đang chờ.
- Autoscaling tăng replica để xác nhận tổng rate limit không vượt quota.
- Notification hết TTL trong backlog để xác minh job cũ được suppress.

Đo p50/p95/p99 queue wait, send latency, delivery latency, queue age, 429 rate, rejection rate và dead-letter count. Xác định tiêu chí pass trước khi test, ví dụ queue không tăng liên tục ở tải mục tiêu và cảnh báo critical vẫn nằm trong SLA. Không chạy stress test bằng credential/channel production.

## 22. Checklist triển khai

- [ ] Ingress xác thực và persist event/job trước khi ack.
- [ ] Worker pool có core/max và bounded queue rõ ràng.
- [ ] Rejection policy không làm chậm HTTP/Socket Mode acknowledgment.
- [ ] Queue quan trọng là durable; executor queue chỉ là buffer cục bộ.
- [ ] HTTP connection pool có max total/per-route và timeout hữu hạn.
- [ ] DB transaction được giải phóng trước khi gọi Slack HTTP.
- [ ] Rate limiter dùng đúng bucket và phối hợp giữa replicas.
- [ ] Retry queue tôn trọng `Retry-After`, backoff, jitter, TTL và retry budget.
- [ ] Job có idempotency key, priority, expiry và trạng thái rõ.
- [ ] Graceful shutdown pause consumer, drain worker và trả job chưa chạy về queue.
- [ ] Metric bao phủ executor, HTTP pool, DB pool, queue và delivery.
- [ ] Capacity test có burst, 429, timeout, DB chậm và autoscaling.
- [ ] Tổng worker/connection của mọi replica nằm trong ngân sách hạ tầng.

## 23. Tài liệu tham khảo

- [Spring Framework: Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring Boot: Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html)
- [Slack: Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack: chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack Java SDK: Reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)
- [HikariCP: Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby)
- [Java: Virtual Threads](https://docs.oracle.com/en/java/javase/21/core/virtual-threads.html)

## 24. Nguyên tắc cần ghi nhớ

Worker, executor, connection pool và queue là các giới hạn khác nhau. Hãy ước lượng concurrency từ throughput và latency, sau đó giới hạn theo Slack rate limit, HTTP connections, database capacity và số replica. Dùng executor có bounded queue, rejection policy tường minh và durable queue cho notification quan trọng. Không để ingress thread gửi Slack hoặc sleep chờ retry.

Căn chỉnh HTTP pool với concurrency gửi thực tế, đặt timeout hữu hạn và không giữ DB transaction trong lúc gọi mạng. Phối hợp rate limiter trên toàn deployment, dùng delayed queue cho `Retry-After`, TTL và dead-letter để backlog không tạo thông báo lỗi thời. Theo dõi queue age, executor saturation, connection pending, DB pool và tỷ lệ 429; capacity test với burst, timeout và autoscaling trước khi chốt cấu hình. Những nguyên tắc này giúp hệ thống Java/Spring hấp thụ tải tăng đột biến mà vẫn giữ tốc độ gửi Slack trong giới hạn và bảo vệ tài nguyên của ứng dụng.
