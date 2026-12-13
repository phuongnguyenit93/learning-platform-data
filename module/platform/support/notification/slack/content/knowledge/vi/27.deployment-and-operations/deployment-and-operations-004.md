# Graceful shutdown và bảo toàn tác vụ chưa hoàn tất

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring có thể nhận sự kiện nghiệp vụ, tạo notification trong outbox, lấy việc từ queue và gửi message tới Slack bằng Incoming Webhooks hoặc Slack Web API. Khi deploy phiên bản mới, scale down hoặc Kubernetes thay pod, tiến trình có thể nhận tín hiệu dừng trong lúc một worker đang gửi message. Nếu ứng dụng đóng ngay, notification có thể bị mất, bị xử lý hai lần hoặc bị đánh dấu thành công/thất bại sai.

Graceful shutdown là quy trình dừng có kiểm soát: ngừng nhận công việc mới, cho tác vụ đang chạy hoàn tất trong thời hạn cho phép, lưu kết quả bền vững và để các tác vụ chưa xong có thể được worker khác tiếp tục. Đây là trách nhiệm của toàn bộ pipeline notification, không chỉ của HTTP server. Cấu hình graceful shutdown của Spring Boot giúp xử lý request HTTP đang chạy, nhưng không tự động dừng custom poller, queue consumer, scheduler hoặc worker gửi Slack.

## Mục tiêu của graceful shutdown

Một lần dừng an toàn cần bảo đảm:

- Ứng dụng không nhận thêm request hoặc notification mới khi bắt đầu drain.
- Worker ngừng claim job mới nhưng vẫn cho các job đang chạy có cơ hội kết thúc.
- Kết quả gửi Slack được ghi vào database trước khi process thoát.
- Job chưa bắt đầu hoặc chưa được ACK vẫn có thể được giao lại.
- Job có kết quả không xác định sau timeout không bị đánh dấu thất bại một cách tùy tiện.
- Lease hoặc lock của worker chết có thời hạn để instance khác phục hồi.
- Shutdown có deadline; nếu hết thời gian, process thoát và cơ chế recovery tiếp quản phần còn lại.

Graceful shutdown không thể bảo đảm Slack chỉ nhận message đúng một lần. Database và Slack không nằm trong cùng một transaction. Nếu request đã được Slack xử lý nhưng process chết trước khi lưu response, kết quả có thể chưa xác định và retry có thể tạo message trùng. Hệ thống phải kết hợp idempotency ở tầng nghiệp vụ, trạng thái attempt và reconciliation để kiểm soát tình huống này.

## Trình tự dừng tổng thể

Một trình tự vận hành thường dùng:

```text
SIGTERM / lệnh drain
        |
        v
Đánh dấu instance NOT_READY
        |
        v
Ngừng nhận request / event / job mới
        |
        v
Ngừng claim notification mới
        |
        v
Chờ các tác vụ đang chạy hoàn tất trong deadline
        |
        +--> Kết quả chắc chắn -> lưu SENT / FAILED / PENDING
        |
        +--> Chưa chắc chắn -> lưu UNKNOWN hoặc để lease hết hạn
        |
        v
Giải phóng lease chưa bắt đầu và đóng tài nguyên
        |
        v
Process thoát trước termination deadline
```

Không nên bắt đầu bằng cách đóng ngay HTTP client, database pool hoặc Redis connection, vì worker đang chạy có thể cần chúng để lưu kết quả. Hãy dừng intake và claim trước, drain worker tiếp theo, rồi mới đóng các dependency.

## Phân biệt các loại công việc cần dừng

Một ứng dụng Slack sender thường có nhiều nguồn công việc. Mỗi nguồn cần cách dừng riêng:

| Thành phần | Khi shutdown cần làm gì? | Cách phục hồi |
| --- | --- | --- |
| HTTP endpoint nhận yêu cầu gửi | Từ chối request mới sau khi readiness chuyển sang not ready; cho request đã vào xử lý hoàn tất trong deadline | Client retry hoặc outbox đã ghi nhận yêu cầu |
| Message broker consumer | Pause/stop nhận message mới; xử lý hoặc để message đang xử lý được redeliver | Broker redelivery khi không ACK |
| Outbox poller | Ngừng claim row mới | Row chưa claim vẫn nằm trong outbox |
| Slack delivery worker | Chờ in-flight attempt; lưu kết quả hoặc trạng thái chưa xác định | Lease timeout/reconciliation và retry policy |
| Retry scheduler | Ngừng tạo lượt retry mới trong process đang dừng | `next_attempt_at` được lưu bền vững để instance khác lấy tiếp |
| Internal scheduled task | Ngừng trigger lịch mới và lưu trạng thái job | Scheduler khác tiếp tục từ database hoặc job store |
| Slack scheduled message đã được Slack chấp nhận | Không cần giữ process chỉ để chờ Slack gửi | Lịch nằm ở Slack; quản lý/hủy qua Web API nếu cần |

Điểm cuối rất quan trọng: khi `chat.scheduleMessage` đã được Slack chấp nhận và ứng dụng đã lưu `scheduled_message_id`, lịch gửi thuộc hệ thống Slack. Process Java có thể dừng mà lịch vẫn tồn tại. Nếu ứng dụng tự giữ timer trong bộ nhớ rồi đến giờ mới gọi webhook, đó là lịch nội bộ và phải được lưu bền vững; không được xem timer in-memory là nguồn lịch đáng tin cậy.

## Tách tiếp nhận khỏi gửi bằng transactional outbox

Muốn không mất notification khi ứng dụng dừng, request nghiệp vụ nên ghi notification intent/outbox vào database trong cùng transaction với thay đổi nghiệp vụ. HTTP endpoint có thể trả accepted sau khi transaction commit; worker gửi Slack sau đó.

```text
Business request
      |
      v
Database transaction
  - update business state
  - insert notification outbox row
      |
      v
Commit durable
      |
      v
Outbox worker claims row
      |
      v
Slack Web API / Incoming Webhook
      |
      v
Persist delivery result
```

Nếu process dừng trước khi worker lấy row, notification vẫn nằm trong database. Nếu worker đang gửi, trạng thái claim/lease cho phép hệ thống nhận biết worker sở hữu tác vụ và phục hồi sau khi lease hết hạn.

Ví dụ bảng rút gọn:

```sql
CREATE TABLE slack_notification_outbox (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(120) NOT NULL,
    event_id VARCHAR(200) NOT NULL,
    recipient_key VARCHAR(160) NOT NULL,
    purpose VARCHAR(80) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(24) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    lease_owner VARCHAR(120),
    lease_until TIMESTAMPTZ,
    last_error_code VARCHAR(120),
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    UNIQUE (tenant_id, event_id, recipient_key, purpose)
);
```

Unique constraint chống tạo nhiều intent cho cùng event, recipient và purpose. `lease_owner`/`lease_until` giúp worker khác biết khi nào có thể phục hồi row bị bỏ lại. Payload cần được tạo từ dữ liệu đã lọc; không lưu bot token hoặc Incoming Webhook URL trong row.

## Ngừng claim job mới trước khi drain

Worker cần có một cờ trạng thái để ngừng lấy việc mới. Khi cờ drain được bật:

- Poller không chạy thêm query claim.
- Consumer không nhận message mới hoặc pause subscription.
- Các callback đang chờ trong executor không được tự ý bắt đầu nếu chưa claim bền vững.
- Worker đang chạy được phép tiếp tục cho tới khi hoàn tất hoặc deadline đến.

Không chỉ gọi `executor.shutdown()` mà quên ngừng poller. Poller vẫn có thể submit thêm task trong lúc executor đang đóng, gây `RejectedExecutionException` hoặc để lại công việc ở trạng thái claim nhưng chưa xử lý.

Một interface giúp tách intake khỏi worker:

```java
public interface NotificationIntake {
    void stopAccepting();
}

public interface NotificationDrain {
    int inFlightCount();
    boolean awaitCompletion(Duration timeout) throws InterruptedException;
    void releaseUnstartedClaims();
}
```

`stopAccepting()` phải idempotent: gọi nhiều lần vẫn giữ trạng thái dừng. `releaseUnstartedClaims()` chỉ được giải phóng những job chắc chắn chưa gửi request tới Slack. Không giải phóng một attempt đang ở giữa HTTP request chỉ vì shutdown bắt đầu.

## Cấu hình graceful shutdown trong Spring Boot

Spring Boot có thể bật graceful shutdown cho embedded web server:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 40s
```

`server.shutdown: graceful` yêu cầu server ngừng nhận kết nối mới và cho request đang hoạt động hoàn tất theo khả năng của server. `spring.lifecycle.timeout-per-shutdown-phase` đặt thời gian tối đa cho một lifecycle phase trong quá trình dừng context. Đây không phải tổng thời gian đảm bảo mọi custom worker đều hoàn tất; cần thiết kế `SmartLifecycle` và deadline của ứng dụng phù hợp.

Với Spring Boot/Spring Framework, các bean implement `SmartLifecycle` có thể tham gia start/stop order. Khi shutdown, phase cao hơn được dừng trước phase thấp hơn; hãy đặt phase để intake dừng trước worker drain và các dependency như connection pool chỉ đóng sau khi worker hoàn tất. Nếu dùng `@PreDestroy`, chỉ nên thực hiện cleanup ngắn và có thể lặp; không nên đặt toàn bộ orchestration drain phức tạp vào một callback không có deadline rõ ràng.

## Điều phối lifecycle cho worker

Ví dụ dưới đây minh họa một coordinator quản lý cờ intake và thời gian drain. Các interface như `NotificationIntake` và `NotificationDrain` là thành phần nội bộ, cần được nối với queue/poller thực tế:

```java
@Component
public class SlackWorkerLifecycle implements SmartLifecycle {
    private final NotificationIntake intake;
    private final NotificationDrain drain;
    private final Executor shutdownCoordinator;
    private final AtomicBoolean running = new AtomicBoolean(false);

    public SlackWorkerLifecycle(
            NotificationIntake intake,
            NotificationDrain drain,
            @Qualifier("shutdownCoordinator") Executor shutdownCoordinator) {
        this.intake = intake;
        this.drain = drain;
        this.shutdownCoordinator = shutdownCoordinator;
    }

    @Override
    public void start() {
        running.set(true);
    }

    @Override
    public void stop(Runnable callback) {
        if (!running.compareAndSet(true, false)) {
            callback.run();
            return;
        }

        intake.stopAccepting();
        shutdownCoordinator.execute(() -> {
            try {
                boolean drained = drain.awaitCompletion(Duration.ofSeconds(30));
                if (!drained) {
                    drain.releaseUnstartedClaims();
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                drain.releaseUnstartedClaims();
            } finally {
                callback.run();
            }
        });
    }

    @Override
    public void stop() {
        intake.stopAccepting();
        try {
            boolean drained = drain.awaitCompletion(Duration.ofSeconds(30));
            if (!drained) {
                drain.releaseUnstartedClaims();
            }
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            drain.releaseUnstartedClaims();
        }
        running.set(false);
    }

    @Override public boolean isRunning() { return running.get(); }
    @Override public boolean isAutoStartup() { return true; }
    @Override public int getPhase() { return 100; }
}
```

Ví dụ này minh họa cấu trúc, không phải drop-in implementation cho mọi queue. Cần bảo đảm `shutdownCoordinator` vẫn còn hoạt động trong lúc lifecycle callback chờ, không bị đóng trước coordinator. Phase `100` chỉ là số ví dụ; hãy thiết kế phase tương đối giữa intake, worker và dependency trong ứng dụng. `stop()` và `stop(Runnable)` phải dùng cùng một quy tắc drain để tránh hai đường dừng có hành vi khác nhau.

Trong production, deadline nên được truyền từ cấu hình và chia sẻ giữa các thành phần. Không để worker tự đặt timeout 60 giây trong khi pod chỉ có 30 giây trước khi bị kill.

## Quản lý thread pool và tác vụ đang chạy

Với `ThreadPoolTaskExecutor`, có thể cấu hình chờ task đã submit hoàn tất:

```java
@Bean
public ThreadPoolTaskExecutor slackDeliveryExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(100);
    executor.setThreadNamePrefix("slack-delivery-");
    executor.setWaitForTasksToCompleteOnShutdown(true);
    executor.setAwaitTerminationSeconds(25);
    return executor;
}
```

Thiết lập chờ task không tự động ngừng poller hoặc ngăn code submit task mới. Vì vậy, phải dừng intake trước khi executor bắt đầu shutdown. Giới hạn queue capacity để tránh shutdown phải drain một backlog quá lớn; job chưa bắt đầu nên nằm trong outbox/queue bền vững để instance khác xử lý.

Nếu `awaitTermination` hết hạn, `shutdownNow()` có thể interrupt thread. Code gửi Slack cần xử lý interruption đúng cách:

```java
try {
    sendSlackRequest(notification);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    deliveryStateService.recordInterrupted(notification.id());
}
```

Không nuốt `InterruptedException` rồi tiếp tục retry. Nếu interrupt xảy ra trước khi gửi HTTP request, có thể trả job về pending. Nếu request đã được gửi nhưng chưa nhận response, trạng thái cần được coi là chưa xác định và reconciliation/retry policy sẽ quyết định bước tiếp theo.

## ACK message broker đúng thời điểm

Nếu notification đến từ Kafka, RabbitMQ hoặc broker khác, ACK quyết định liệu message có được giao lại khi consumer dừng. Không ACK trước khi công việc được lưu bền vững.

Hai mẫu phổ biến:

**Mẫu A — broker message chỉ kích hoạt tạo intent:** consumer ghi notification intent/outbox vào database rồi commit, sau đó ACK broker. Worker gửi Slack từ outbox. Nếu process dừng sau commit nhưng trước ACK, broker có thể giao lại; unique constraint chống tạo intent trùng.

**Mẫu B — consumer trực tiếp xử lý delivery:** chỉ ACK sau khi đã lưu kết quả delivery hoặc trạng thái retry/deferred bền vững. Nếu process bị kill trước ACK, broker redeliver; handler phải idempotent để không tạo side effect trùng.

Với graceful shutdown, pause/stop consumer để broker không giao thêm message mới. Chờ handler đang chạy hoàn tất trong deadline. Handler chưa hoàn tất không được ACK giả. Với manual ack, xác minh semantics của thư viện và broker đang dùng; `stop()` consumer không phải lúc nào cũng tự động chờ toàn bộ callback hoàn tất.

## Lease và phục hồi job bị bỏ lại

Worker có thể chết đột ngột vì OOM, node failure hoặc `SIGKILL`, nên graceful shutdown chỉ là lớp bảo vệ bổ sung. Mọi claim cần có lease:

```text
status       = SENDING
lease_owner  = instance-7
lease_until  = 2026-12-13T12:40:00Z
attempt      = 3
```

Worker chỉ được claim row nếu chưa có lease hoạt động hoặc lease cũ đã hết hạn. Khi hoàn tất, cập nhật kết quả kèm điều kiện `lease_owner`/version để worker cũ không ghi đè kết quả của worker mới.

Ví dụ claim trong PostgreSQL:

```sql
WITH candidate AS (
    SELECT id
    FROM slack_notification_outbox
    WHERE status IN ('PENDING', 'RETRY')
      AND (next_attempt_at IS NULL OR next_attempt_at <= now())
      AND (lease_until IS NULL OR lease_until < now())
    ORDER BY created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE slack_notification_outbox AS job
SET status = 'SENDING',
    lease_owner = :instance_id,
    lease_until = now() + interval '45 seconds',
    attempt_count = attempt_count + 1,
    updated_at = now()
FROM candidate
WHERE job.id = candidate.id
RETURNING job.*;
```

Lease duration phải lớn hơn thời gian xử lý bình thường hoặc được heartbeat gia hạn khi job còn chạy. Không đặt lease ngắn hơn HTTP request timeout, nếu không worker thứ hai có thể claim cùng job khi worker đầu vẫn đang gửi. Khi shutdown, nếu job chưa bắt đầu gửi, có thể giải phóng lease có điều kiện. Nếu request đã rời process, không xóa lease và giao ngay cho worker khác khi chưa xử lý outcome uncertainty.

Query claim ở trên chỉ lấy `PENDING` và `RETRY`; không tự động lấy lại row `SENDING` có lease hết hạn. Một recovery/reaper job nên tìm các row `SENDING` có `lease_until < now()`, chuyển chúng sang `OUTCOME_UNKNOWN` bằng update có điều kiện theo lease/version, rồi chạy reconciliation. Nếu xác minh lần gửi trước chưa tới Slack, có thể chuyển về `RETRY`; nếu tìm thấy message đã được đăng, ghi `SENT`; nếu không thể xác định, giữ trạng thái cần xử lý theo chính sách duplicate. Không đưa mọi row `SENDING` hết lease thẳng về `PENDING`, vì request trước có thể đã được Slack chấp nhận.

## Phân biệt trạng thái gửi khi shutdown

Một worker nên lưu trạng thái theo mức độ chắc chắn:

| Tình huống lúc dừng | Trạng thái nên xử lý |
| --- | --- |
| Job chưa claim | Giữ `PENDING`; instance khác lấy tiếp |
| Đã claim nhưng chưa gửi request | Giải phóng lease hoặc để lease hết hạn; giữ `PENDING` |
| Đã nhận HTTP `200` và body webhook `ok` hoặc Web API `ok=true` | Lưu `SENT` trước khi đóng database connection |
| Slack trả lỗi cố định | Lưu `FAILED` cùng error code đã làm sạch |
| Slack trả `429` | Lưu `RETRY`/`PENDING` và `next_attempt_at` theo `Retry-After` |
| Slack trả lỗi tạm thời có thể retry | Lưu `RETRY` với backoff và attempt count |
| Request đã gửi nhưng process dừng trước response | `OUTCOME_UNKNOWN` hoặc để lease hết hạn rồi reconciliation |
| Response đã nhận nhưng chưa commit database | Cần đối soát; không giả định database đã lưu |

Không chuyển tất cả job đang `SENDING` thành `FAILED` khi nhận SIGTERM. Điều đó có thể khiến một message đã được Slack đăng bị gửi lại. Tương tự, không chuyển tất cả thành `SENT` chỉ vì worker đã gọi HTTP client.

## Deadline và ngân sách thời gian dừng

Khi chạy trong Kubernetes, `terminationGracePeriodSeconds` giới hạn thời gian từ lúc pod bắt đầu termination đến khi container bị kill cưỡng bức. Hook `preStop` cũng tiêu thụ thời gian trong grace period. Thời gian drain của ứng dụng phải ngắn hơn thời gian còn lại sau preStop và các bước shutdown khác.

Ví dụ ngân sách minh họa:

| Giai đoạn | Thời gian dự kiến |
| --- | ---: |
| Readiness chuyển not ready và endpoint rời service routing | 5 giây |
| Dừng consumer/poller và ngừng claim mới | 3 giây |
| Drain request/worker đang chạy | 25 giây |
| Persist kết quả, đóng pool và telemetry exporter | 5 giây |
| Margin cho runtime/OS | 7 giây |
| Tổng grace period ví dụ | 45 giây |

Đây không phải con số mặc định. Đo thời gian p95/p99 của request Slack, database commit và worker drain để chọn deadline. Nếu một notification có HTTP timeout 20 giây, không thể đặt drain timeout 10 giây rồi kỳ vọng mọi request hoàn tất. Ngược lại, không cho một worker giữ pod 10 phút chỉ để chờ một Slack endpoint chậm; sau deadline, để queue/lease phục hồi.

## Kubernetes: readiness, preStop và SIGTERM

Kubernetes thường đánh dấu pod terminating, chạy `preStop` nếu có, gửi `SIGTERM` tới process và chờ `terminationGracePeriodSeconds` trước khi gửi `SIGKILL`. Cần phối hợp readiness với lifecycle ứng dụng:

1. Khi bắt đầu drain, readiness chuyển `REFUSING_TRAFFIC` để service không chọn pod cho request mới.
2. Dừng intake/consumer và poller.
3. Drain in-flight requests và worker.
4. Đóng các dependency sau khi công việc cần chúng đã dừng.
5. Thoát trước grace period.

Ví dụ cấu hình:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 35s

management:
  endpoint:
    health:
      probes:
        enabled: true

terminationGracePeriodSeconds: 50
```

`terminationGracePeriodSeconds` thực tế nằm trong Pod spec, không phải application `application.yml`; đoạn trên ghép hai nhóm cấu hình để minh họa và cần đặt đúng file. Ví dụ Pod spec rút gọn:

```yaml
spec:
  terminationGracePeriodSeconds: 50
  containers:
    - name: notification-service
      lifecycle:
        preStop:
          httpGet:
            path: /internal/drain
            port: 8080
```

Endpoint `/internal/drain` là endpoint nội bộ do ứng dụng tự triển khai; phải được bảo vệ bằng network policy hoặc xác thực phù hợp. Nó nên chuyển readiness sang not ready và ngừng intake idempotently. Nếu dùng `preStop`, nhớ rằng thời gian hook nằm trong grace period; đừng thêm sleep dài chỉ để chờ endpoint routing cập nhật. Readiness propagation và endpoint removal có thể bất đồng bộ, nên ứng dụng vẫn phải xử lý request mới đến trong khoảng chuyển tiếp.

Nếu không có `preStop`, ứng dụng có thể phản ứng với SIGTERM và bắt đầu drain trong lifecycle callback. Cần kiểm thử hành vi thực tế của runtime/container entrypoint; process Java phải nhận SIGTERM đúng cách và không bị shell wrapper giữ tín hiệu.

## Readiness khác với liveness

Readiness trả lời pod có nên nhận traffic mới không; liveness trả lời process có còn hoạt động không. Khi drain:

- Readiness nên chuyển sang `REFUSING_TRAFFIC`.
- Liveness không nên thất bại ngay chỉ vì ứng dụng đang drain, nếu không Kubernetes có thể restart/kill pod quá sớm.
- Startup probe vẫn phản ánh khả năng khởi động ban đầu, không dùng để điều khiển shutdown.

Nếu dùng Spring Boot Actuator, có thể publish readiness state:

```java
AvailabilityChangeEvent.publish(
    applicationContext,
    this,
    ReadinessState.REFUSING_TRAFFIC);
```

Khi khởi động hoàn tất và intake sẵn sàng, Spring Boot thường chuyển readiness về `ACCEPTING_TRAFFIC`; nếu ứng dụng tự quản lý trạng thái, bảo đảm chỉ bật lại khi dependencies và worker đã sẵn sàng. Endpoint drain cần được bảo vệ và không nên cho user bên ngoài gọi tùy ý để làm pod ngừng nhận traffic.

## Dừng retry scheduler và internal scheduled jobs

Retry scheduler không nên tiếp tục tạo task mới sau khi bắt đầu drain. Các lần retry đã được lên lịch phải tồn tại trong database qua `next_attempt_at`, không chỉ trong `ScheduledExecutorService` memory.

Khi shutdown:

- Ngừng trigger scheduler/poller.
- Không xóa các row `RETRY` hoặc đặt lại `next_attempt_at`.
- Đợi task retry đang chạy hoàn tất hoặc xử lý theo outcome certainty.
- Giữ lịch chưa tới hạn để instance khác tiếp tục sau restart.
- Đối với cron job tạo digest, lưu checkpoint hoặc dùng distributed lock để tránh hai instance tạo cùng digest.

Nếu dùng Quartz hoặc scheduler có persistent job store, kiểm tra misfire policy và cluster mode. Nếu dùng `@Scheduled` với state chỉ nằm trong memory, lịch có thể mất khi process dừng. Đối với notification quan trọng, lưu lịch và trạng thái trong database/broker.

## Bảo vệ message đang gửi và kết quả chưa xác định

Shutdown có thể xảy ra trong lúc HTTP request đã được gửi tới Slack. Nếu process nhận SIGTERM, thread bị interrupt hoặc connection đóng, không thể kết luận Slack chưa xử lý request.

Quy tắc xử lý:

- Nếu chưa gửi byte request: có thể trả job về pending.
- Nếu đã gửi request và nhận response: persist response classification.
- Nếu request đang truyền hoặc chờ response: ghi `OUTCOME_UNKNOWN` khi có thể; nếu process chết trước khi ghi, lease expiry worker khác sẽ phát hiện trạng thái `SENDING` cũ.
- Worker recovery phải reconciliation hoặc áp dụng retry policy đã chọn; không giả định request trước chắc chắn thất bại.

Để giảm duplicate, đưa notification reference vào message khi phù hợp, giữ attempt history và có quy trình tìm message đã gửi nếu Slack API/scopes cho phép. Không tuyên bố exactly-once delivery chỉ dựa vào graceful shutdown hoặc unique constraint của outbox.

## Đóng tài nguyên theo thứ tự

Các dependency cần thiết cho drain phải còn hoạt động tới khi worker cuối cùng hoàn tất:

1. Readiness và ingress admission.
2. Broker consumer, poller và scheduler intake.
3. Worker executor và HTTP request đang chạy.
4. Database/Redis client dùng để persist state, lease và retry.
5. HTTP client/connection pool tới Slack.
6. Metrics/tracing/logging exporter.

Thứ tự cụ thể phụ thuộc bean lifecycle phase và dependency graph. Không đóng database pool trước khi worker ghi `SENT`/`RETRY`; không đóng logger/exporter trước khi flush shutdown metrics cần thiết. Cũng không giữ exporter mở vô hạn; đặt flush timeout nhỏ hơn deadline cuối cùng.

## Kiểm thử graceful shutdown

Unit test cho coordinator và integration test cho ứng dụng cần xác minh cả việc dừng intake lẫn bảo toàn job:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Shutdown khi không có job | Intake dừng và process thoát nhanh |
| Có job pending chưa claim | Job vẫn trong outbox để instance khác xử lý |
| Worker đang gửi và Slack trả success trước deadline | Kết quả `SENT` được commit trước khi đóng DB |
| Worker đang gửi và Slack trả `429` | `next_attempt_at` được lưu trước khi thoát |
| Worker đang gửi và Slack trả lỗi cố định | `FAILED` cùng mã lỗi đã làm sạch được lưu |
| Request timeout khi shutdown | Không đánh dấu `SENT`; xử lý outcome unknown/reconciliation |
| Poller tick đúng lúc shutdown | Không claim job mới sau khi intake đã dừng |
| Consumer đang xử lý broker message | ACK chỉ sau khi state đã bền vững; nếu chưa thì broker redeliver |
| Worker chết đột ngột | Lease hết hạn và instance khác claim lại |
| Hai instance cùng phục hồi lease | Chỉ một instance claim được nhờ atomic lock/condition |
| Shutdown vượt deadline | Unstarted claims được giải phóng; in-flight outcome không bị giả định thất bại |
| Kubernetes readiness | Pod chuyển not ready trước khi drain hoàn tất |
| Liveness trong lúc drain | Không gây restart sớm ngoài ý muốn |
| Slack scheduled message đã được chấp nhận | Lịch vẫn tồn tại phía Slack sau khi app dừng |
| Internal scheduled notification | Lịch được lưu bền vững và tiếp tục sau restart |

Nên có integration test khởi chạy Spring context, tạo worker giả có latch để giữ một job đang chạy, gửi tín hiệu shutdown và xác minh job mới không được claim. Sau đó nhả latch, cho worker persist kết quả và xác minh callback lifecycle chỉ hoàn tất sau khi drain. Bổ sung test process-level gửi SIGTERM trong container test để xác nhận entrypoint và termination timeout thực tế.

Không chỉ test gọi `context.close()`; cần kiểm thử cả đường SIGTERM/Kubernetes vì preStop, readiness propagation và process wrapper có thể thay đổi trình tự.

## Quan sát quá trình shutdown

Ghi các metric/log bounded để biết drain có hoàn tất không:

- `shutdown_started` và thời gian từ bắt đầu đến process exit.
- Số notification in-flight tại thời điểm drain.
- Số job pending, claimed, released và outcome unknown.
- Số consumer/poller đã dừng nhận việc.
- Số worker hoàn tất trước deadline và số worker bị timeout.
- Số lease còn hoạt động khi process thoát.
- Số lần recovery/reconciliation sau restart.

Log nên có instance reference, operation ID, notification reference và trạng thái; không ghi bot token, webhook URL hoặc payload đầy đủ. Nếu shutdown thường xuyên hết deadline, cần giảm batch claim, tăng thời gian hợp lý hoặc rút ngắn HTTP timeout theo SLA thay vì chỉ tăng termination grace period vô hạn.

## Nguyên tắc triển khai

- Dùng transactional outbox hoặc queue bền vững để notification không phụ thuộc vào bộ nhớ process.
- Chuyển readiness sang not ready và ngừng intake/claim trước khi drain worker.
- Cho in-flight task hoàn tất trong deadline; persist kết quả trước khi đóng database/Redis.
- Cấu hình `server.shutdown: graceful` cho HTTP server và lifecycle timeout phù hợp, nhưng vẫn tự quản lý custom worker/poller.
- Dùng `SmartLifecycle` hoặc coordinator rõ ràng để sắp xếp stop order; tránh dồn orchestration vào `@PreDestroy`.
- ACK broker sau khi intent/kết quả đã được lưu bền vững; không ACK giả khi shutdown.
- Dùng lease, owner/version và expiry để phục hồi job bị bỏ lại sau crash.
- Không chuyển mọi job `SENDING` thành `FAILED`; phân biệt request chưa gửi với outcome chưa xác định.
- Giữ retry/schedule trong database; không phụ thuộc timer in-memory cho notification quan trọng.
- Đặt thời gian drain ngắn hơn Kubernetes termination grace period và kiểm thử SIGTERM thật.
- Đóng dependency sau worker; giữ database, HTTP client và telemetry sẵn sàng trong lúc drain.
- Kiểm thử job pending, in-flight, `429`, timeout, broker redelivery, lease recovery và scheduled message.

Graceful shutdown và bảo toàn tác vụ chưa hoàn tất giúp ứng dụng Java/Spring có thể deploy, scale down và restart mà không làm mất notification đang chờ. Khi intake dừng trước, worker drain có deadline, trạng thái được ghi bền vững và lease cho phép phục hồi sau crash, hệ thống giữ được tính liên tục ngay cả khi một lần gửi Slack bị ngắt giữa chừng.
