# Đóng tài nguyên, executor và chờ hoàn tất tác vụ khi ứng dụng dừng

Ứng dụng Java/Spring gửi thông báo Slack thường có HTTP client, executor, scheduler và hàng đợi công việc chạy nền. Khi tiến trình dừng, các thành phần này cần được đóng theo thứ tự để request đang chạy có thời gian hoàn tất, công việc chưa xử lý không bị mất và connection pool được giải phóng. Chỉ gọi `System.exit`, hủy thread hoặc đóng HTTP client ngay khi nhận tín hiệu dừng có thể làm mất thông báo hoặc để lại trạng thái giao nhận không rõ ràng.

Với Slack Java SDK, cần phân biệt client gọi Web API, transport HTTP bên dưới và executor do ứng dụng tạo để chạy tác vụ bất đồng bộ. `MethodsClient` là facade gọi method; quyền sở hữu vòng đời của transport phụ thuộc cách khởi tạo Slack SDK và phiên bản thư viện. Không tạo rồi đóng client cho từng message. Hãy để Spring quản lý các bean dùng chung và chỉ đóng tài nguyên mà ứng dụng thực sự sở hữu.

```mermaid
flowchart TD
    A[Nhan tin hieu dung] --> B[Ngung nhan su kien moi]
    B --> C[Pause consumer va scheduler]
    C --> D[Cho task Slack dang chay hoan tat]
    D --> E{Het thoi gian drain?}
    E -->|Chua| F[Hoan tat va cap nhat trang thai]
    E -->|Roi| G[Luu hoac dua task chua xu ly ve hang doi]
    F --> H[Shutdown executor]
    G --> H
    H --> I[Doi executor ket thuc]
    I --> J[Dong HTTP client do ung dung so huu]
    J --> K[Ket thuc Spring context]
```

## 1. Vì sao cần graceful shutdown?

Một lần gửi Slack có thể đang ở nhiều trạng thái khi ứng dụng nhận tín hiệu dừng:

- Worker chưa bắt đầu chạy nhưng công việc đang nằm trong executor queue.
- Worker đã bắt đầu gọi `chat.postMessage` nhưng chưa nhận response.
- Slack đã tạo message nhưng kết nối bị ngắt trước khi ứng dụng nhận được `ok: true`.
- Message đã gửi thành công và worker đang gọi thêm API để lấy permalink hoặc cập nhật trạng thái.
- Retry đã được lên lịch nhưng chưa đến thời điểm thực hiện.

Nếu đóng executor hoặc HTTP client quá sớm, worker có thể bị từ chối, bị ngắt hoặc ném exception giữa chừng. Nếu đánh dấu tất cả công việc là thất bại rồi phát lại ngay, một message Slack có thể xuất hiện hai lần. Nếu đánh dấu thành công trước khi nhận xác nhận, hệ thống có thể bỏ sót cảnh báo thực sự chưa được gửi.

Graceful shutdown là quá trình ngừng nhận việc mới, cho công việc đang chạy một khoảng thời gian hữu hạn để kết thúc, lưu trạng thái của công việc còn lại và sau đó đóng tài nguyên. Nó không bảo đảm mọi request đều thành công; mục tiêu là kết thúc có kiểm soát và giữ đủ trạng thái để tiếp tục sau khi ứng dụng khởi động lại.

## 2. Phân biệt các tài nguyên cần quản lý

Trong một ứng dụng Spring dùng Slack Java SDK, các tài nguyên có thể gồm:

| Thành phần | Vai trò | Ai nên quản lý vòng đời? |
|---|---|---|
| `MethodsClient` | Gọi Slack Web API bằng token | Spring bean hoặc service sở hữu cấu hình client |
| `Slack` SDK facade | Tạo các client theo cấu hình SDK | Bean dùng chung hoặc singleton theo cách khởi tạo |
| HTTP client/connection pool | Quản lý kết nối và request mạng | Chủ sở hữu transport; chỉ đóng một lần |
| `ExecutorService` | Chạy task gửi Slack bất đồng bộ | Bean Spring hoặc thành phần đã tạo executor |
| `ThreadPoolTaskExecutor` | Executor tích hợp Spring lifecycle | Spring container |
| `ScheduledExecutorService`/scheduler | Lên lịch retry hoặc tác vụ định kỳ | Spring scheduler hoặc bean sở hữu scheduler |
| Consumer/message listener | Nhận sự kiện từ broker | Container/listener lifecycle |
| Outbox/retry store | Lưu công việc chưa hoàn tất | Cơ sở dữ liệu; không đóng như thread pool |

Không phải mọi ứng dụng đều tự tạo tất cả các thành phần trên. Ví dụ, nếu Slack Java SDK quản lý HTTP client nội bộ, ứng dụng không nên tự tìm cách đóng một pool mà SDK không công khai. Ngược lại, nếu ứng dụng truyền một HTTP client do mình tạo vào cấu hình SDK, cần xác định rõ bean nào sở hữu client đó và bean nào đóng nó.

Nguyên tắc quan trọng là một tài nguyên chỉ có một chủ sở hữu vòng đời. Tránh để cả `@PreDestroy` của service và Spring bean destroy method cùng gọi `shutdown()` hoặc `close()` trên một đối tượng.

## 3. Dùng Slack Java SDK dưới dạng bean dùng chung

Không khởi tạo `Slack.getInstance()` hoặc `MethodsClient` cho từng thông báo. Tạo client dùng chung giúp tái sử dụng cấu hình, transport và connection pool. Token có thể được gắn với client theo workspace; với nhiều workspace, giữ các client tách biệt theo cấu hình và không trộn token.

Ví dụ cấu hình cơ bản:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackClientConfiguration {
    @Bean
    Slack slackSdk() {
        return Slack.getInstance();
    }

    @Bean
    MethodsClient slackMethodsClient(Slack slack, SlackProperties properties) {
        return slack.methods(properties.botToken());
    }
}
```

`SlackProperties` là cấu hình ứng dụng chứa bot token lấy từ secret manager hoặc biến môi trường. Ví dụ trên minh họa cách chia sẻ client; kiểu cấu hình và chữ ký SDK có thể khác theo phiên bản dependency. Không log `SlackProperties`, token hoặc header xác thực.

Nếu dùng `Slack.getInstance()` là singleton dùng chung của thư viện, không nên đóng nó sau mỗi lần gửi hoặc trong một request scope. Nếu ứng dụng tạo một instance Slack riêng với HTTP client riêng, hãy kiểm tra API lifecycle được phiên bản SDK hỗ trợ và chỉ đóng instance đó khi tất cả request đã kết thúc. Không giả định mọi phiên bản `Slack` hoặc `MethodsClient` đều triển khai `AutoCloseable`; hãy xác minh trên dependency thực tế trước khi viết mã đóng.

## 4. Ai sở hữu HTTP client và connection pool?

Slack Java SDK dùng transport HTTP để gọi Web API. Một số cách cấu hình cho phép dùng cấu hình hoặc HTTP client tùy chỉnh. Vòng đời phụ thuộc vào nơi tạo transport:

- Nếu SDK tạo và quản lý transport nội bộ, theo hướng dẫn shutdown của đúng phiên bản SDK; không tự đóng một client không thuộc quyền sở hữu của ứng dụng.
- Nếu ứng dụng tạo HTTP client rồi truyền vào SDK, ứng dụng thường là chủ sở hữu và phải đóng nó sau khi ngừng mọi request sử dụng client đó.
- Nếu nhiều bean hoặc nhiều service dùng chung một HTTP client, đóng client chỉ ở bean sở hữu chung; không đóng từ từng service con.
- Nếu transport được quản lý bởi một thư viện hoặc container khác, tuân thủ lifecycle của container đó.

Không đóng connection pool ngay khi nhận tín hiệu shutdown nếu worker vẫn đang gửi Slack. Làm như vậy có thể khiến request đang chạy thất bại giữa chừng. Trình tự an toàn là ngừng nhận task, drain executor, rồi mới đóng transport do ứng dụng sở hữu.

Khi cần cấu hình timeout, đặt connect timeout, read/response timeout và call timeout phù hợp với thời gian drain. Một request không có timeout hữu hạn có thể khiến ứng dụng chờ shutdown vô thời hạn. Tên thuộc tính cấu hình phụ thuộc HTTP client và phiên bản Slack SDK; hãy cấu hình ở đúng lớp transport đang thực sự được sử dụng.

## 5. Quản lý executor bằng Spring `ThreadPoolTaskExecutor`

Nếu ứng dụng dùng `@Async` hoặc submit task Slack vào một thread pool, nên khai báo executor thành bean Spring. Spring có thể khởi tạo và đóng bean theo lifecycle của application context.

Ví dụ cấu hình executor có queue hữu hạn và thời gian chờ khi dừng:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

import java.util.concurrent.ThreadPoolExecutor;

@Configuration
@EnableAsync
public class SlackExecutorConfiguration {
    @Bean(name = "slackNotificationExecutor")
    ThreadPoolTaskExecutor slackNotificationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("slack-notify-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        executor.setRejectedExecutionHandler(new ThreadPoolExecutor.AbortPolicy());
        return executor;
    }
}
```

`setWaitForTasksToCompleteOnShutdown(true)` yêu cầu executor chờ các task đã nhận được xử lý khi Spring đóng bean. `setAwaitTerminationSeconds(30)` đặt khoảng thời gian chờ hữu hạn. Queue hữu hạn giúp giới hạn bộ nhớ và làm rõ thời điểm hệ thống phải từ chối hoặc lưu công việc mới.

Không tự gọi `executor.shutdown()` trong một service khác nếu Spring đang quản lý `ThreadPoolTaskExecutor`. Hãy để container thực hiện destroy lifecycle. Nếu dùng `@Async`, chỉ rõ executor cần dùng:

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

import java.util.concurrent.CompletableFuture;

@Service
public class SlackAsyncNotifier {
    private final SlackNotificationSender sender;

    public SlackAsyncNotifier(SlackNotificationSender sender) {
        this.sender = sender;
    }

    @Async("slackNotificationExecutor")
    public CompletableFuture<SendResult> send(NotificationCommand command) {
        return CompletableFuture.completedFuture(sender.send(command));
    }
}
```

Ví dụ trên giả định `sender.send` trả về `SendResult` và đã xử lý lỗi theo hợp đồng nội bộ. Trong ứng dụng thật, nếu exception thoát khỏi method `@Async`, cần có cách quan sát lỗi và cập nhật trạng thái công việc; không dùng method trả `void` nếu cần theo dõi kết quả từng lần gửi.

## 6. Dùng `ExecutorService` tự quản lý

Nếu không dùng Spring executor, thành phần tạo `ExecutorService` phải chịu trách nhiệm dừng nó. Trình tự cơ bản là gọi `shutdown()` để ngừng nhận task mới, chờ task đang chạy và task trong queue hoàn tất, sau đó mới dùng `shutdownNow()` khi đã hết thời gian chờ.

Ví dụ với executor do service sở hữu:

```java
import jakarta.annotation.PreDestroy;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;

public class SlackWorkerPool {
    private final ExecutorService executor;

    public SlackWorkerPool(ExecutorService executor) {
        this.executor = executor;
    }

    public void submit(Runnable task) {
        executor.submit(task);
    }

    @PreDestroy
    public void stop() {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(25, TimeUnit.SECONDS)) {
                List<Runnable> notStarted = executor.shutdownNow();
                recordTasksForRecovery(notStarted);

                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    recordShutdownTimeout();
                }
            }
        } catch (InterruptedException interrupted) {
            List<Runnable> notStarted = executor.shutdownNow();
            recordTasksForRecovery(notStarted);
            Thread.currentThread().interrupt();
        }
    }

    private void recordTasksForRecovery(List<Runnable> tasks) {
        // Công việc chưa chạy phải còn trong outbox hoặc được lên lịch lại.
    }

    private void recordShutdownTimeout() {
        // Ghi nhận executor chưa dừng trong thời gian cho phép.
    }
}
```

Đây là mẫu minh họa. `shutdownNow()` trả về các task chưa bắt đầu và cố gắng ngắt những task đang chạy; nó không bảo đảm mọi I/O bị dừng ngay. Không bỏ qua danh sách task trả về nếu các task đó chỉ tồn tại trong bộ nhớ. Tốt hơn, executor chỉ giữ ID của công việc đã được lưu bền vững trong outbox hoặc queue để worker khác có thể tiếp tục sau restart.

Nếu executor được tạo và đăng ký như bean có `destroyMethod`, hãy để Spring gọi shutdown. Không vừa cấu hình destroy method vừa gọi `@PreDestroy` trên cùng executor nếu không có lý do rõ ràng và hành vi đã được kiểm tra.

Ví dụ dùng `jakarta.annotation.PreDestroy` phù hợp với các phiên bản Spring hiện đại dựa trên Jakarta EE. Với ứng dụng Spring Boot 2/Spring 5 còn dùng Java EE namespace, import tương ứng có thể là `javax.annotation.PreDestroy`; hãy dùng đúng namespace theo phiên bản nền tảng.

## 7. Dừng nhận công việc mới trước khi drain

Chờ executor hoàn tất chỉ có ý nghĩa khi không còn producer tiếp tục submit task. Khi ứng dụng dừng, cần lần lượt:

1. Ngừng nhận request hoặc sự kiện mới có thể tạo thông báo.
2. Dừng scheduler tạo đợt gửi mới và retry mới.
3. Pause consumer hoặc ngừng polling message broker.
4. Cho các handler đã nhận sự kiện hoàn tất bước lưu bền vững hoặc xử lý theo chính sách ack.
5. Chờ các task Slack đang chạy kết thúc trong khoảng thời gian drain.
6. Đóng executor và transport sau cùng.

Nếu consumer vẫn nhận message trong lúc executor đã shutdown, submit sẽ bị từ chối. Nếu scheduler vẫn tạo retry trong lúc queue đang drain, thời gian shutdown có thể kéo dài hoặc công việc bị bỏ lại trong bộ nhớ. Do đó, phải kiểm soát producer và consumer cùng với executor.

Với broker, chỉ ack message khi ứng dụng đã lưu công việc vào outbox bền vững hoặc đã hoàn tất xử lý theo semantics của hệ thống. Nếu ack quá sớm rồi task chỉ nằm trong executor memory, tiến trình dừng có thể làm mất thông báo. Nếu ack sau khi Slack xác nhận, broker có thể phát lại khi consumer chết trước ack; khi đó cần deduplicate theo event ID.

## 8. Điều phối thứ tự dừng bằng Spring lifecycle

Spring có `SmartLifecycle` để quản lý thành phần cần thứ tự start/stop. Phase cao hơn được start sau và stop trước. Có thể cấu hình executor khởi động trước consumer, sau đó consumer dừng trước executor để không còn task mới được submit trong khi executor đang drain.

Ví dụ khái niệm:

```java
import org.springframework.context.SmartLifecycle;

public class SlackEventConsumerLifecycle implements SmartLifecycle {
    private volatile boolean running;

    @Override
    public void start() {
        startPolling();
        running = true;
    }

    @Override
    public void stop(Runnable callback) {
        pausePolling();
        waitForCurrentDeliveryToBePersisted();
        running = false;
        callback.run();
    }

    @Override
    public void stop() {
        pausePolling();
        running = false;
    }

    @Override
    public boolean isRunning() {
        return running;
    }

    @Override
    public int getPhase() {
        return 100;
    }

    private void startPolling() { /* start broker listener */ }
    private void pausePolling() { /* stop receiving new events */ }
    private void waitForCurrentDeliveryToBePersisted() { /* bounded wait */ }
}
```

Ví dụ chỉ minh họa cấu trúc lifecycle; các method broker là placeholder cần thay bằng API của consumer thực tế. Đặt phase của consumer cao hơn phase executor để consumer dừng trước. Dùng callback của `stop(Runnable)` sau khi listener đã ngừng nhận việc và hoàn tất bước bàn giao bền vững. Không gọi callback ngay khi mới gửi yêu cầu pause nếu listener vẫn còn nhận message.

Nếu dùng Spring Kafka, Rabbit listener container hoặc một broker khác, ưu tiên cơ chế pause/stop và graceful shutdown được container hỗ trợ. Không tự viết một consumer lifecycle khác để điều khiển cùng listener nếu container đã sở hữu vòng đời của nó.

## 9. Chờ task Slack hoàn tất trong thời gian hữu hạn

Không chờ vô hạn cho toàn bộ task. Đặt một ngân sách thời gian drain rõ ràng, ví dụ 30 giây, rồi bảo đảm timeout HTTP và retry không vượt quá ngân sách đó.

Một cấu hình thời gian cần được xem cùng nhau:

| Tham số | Ví dụ | Vai trò |
|---|---:|---|
| HTTP connect timeout | 2 giây | Giới hạn thời gian thiết lập kết nối |
| HTTP response/read timeout | 5 giây | Giới hạn thời gian chờ phản hồi |
| Một lần gọi Slack | 7 giây tối đa theo cấu hình | Giới hạn một lần request |
| Drain window | 30 giây | Thời gian ứng dụng cho task đang chạy hoàn tất |
| Shutdown grace của nền tảng | 45 giây | Thời gian container/process manager cho tiến trình dừng |

Các số trên chỉ là ví dụ để minh họa quan hệ. Cần đo độ trễ thực tế, tính cả DNS, TLS, retry và số lượng task đang chờ. Thời gian drain phải nhỏ hơn thời gian termination grace của nền tảng, có khoảng đệm cho Spring đóng context và ghi log cuối cùng.

Nếu một task có retry nhiều lần, tổng thời gian retry không được kéo dài vượt drain window. Khi shutdown bắt đầu, có thể dừng lên lịch retry mới và lưu `nextAttemptAt` để worker tiếp tục sau khi khởi động lại. Không giữ thread chờ backoff bằng `Thread.sleep` trong lúc ứng dụng đang tắt.

## 10. Xử lý `CompletableFuture` và client bất đồng bộ

Nếu dùng Slack Java SDK async client hoặc API trả về `CompletableFuture`, phải theo dõi future để biết request nào còn đang chạy. Không gọi `get()` không timeout trong shutdown hook; một request treo có thể giữ tiến trình không thoát.

Ví dụ chờ một nhóm future với thời gian giới hạn:

```java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public class SlackAsyncDrain {
    public void awaitPending(List<CompletableFuture<?>> pending) {
        CompletableFuture<Void> all = CompletableFuture.allOf(
            pending.toArray(CompletableFuture[]::new)
        );

        try {
            all.get(20, TimeUnit.SECONDS);
        } catch (TimeoutException timeout) {
            recordPendingCount(pending.stream().filter(f -> !f.isDone()).count());
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
        } catch (Exception failure) {
            recordAsyncFailure(failure);
        }
    }

    private void recordPendingCount(long count) { /* structured log/metric */ }
    private void recordAsyncFailure(Exception failure) { /* error handling */ }
}
```

Ví dụ minh họa cách chờ, không phải thay thế lifecycle của executor hoặc HTTP client. Future hoàn tất không nhất thiết đồng nghĩa gửi thành công; cần kiểm tra kết quả Slack API và cập nhật trạng thái từng công việc. Nếu future timeout, không được tự kết luận Slack chưa tạo message.

Nếu dùng `MethodsAsyncClient`, hãy xác định executor nào thực hiện callback và transport nào thực hiện HTTP request. Không đóng executor callback trước khi future hoàn tất; không đóng transport trước khi request mạng kết thúc. Theo tài liệu đúng phiên bản SDK để đóng những tài nguyên SDK công khai.

## 11. Phục hồi công việc chưa hoàn tất

Executor queue chỉ tồn tại trong bộ nhớ. Nếu ứng dụng dừng hoặc bị kill sau thời gian grace, những task chưa bắt đầu sẽ mất nếu không có bản ghi bền vững. Với hệ thống cảnh báo quan trọng, nên lưu công việc vào outbox hoặc message broker trước khi submit vào executor.

Một bản ghi notification có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| `event_id` | Khóa chống xử lý lặp từ sự kiện nghiệp vụ |
| `recipient_key` | Người nhận logic |
| `status` | `PENDING`, `SENDING`, `SENT`, `RETRY_WAIT`, `UNKNOWN`, `FAILED` |
| `attempt_count` | Số lần thử đã thực hiện |
| `next_attempt_at` | Thời điểm retry kế tiếp |
| `lease_until` | Thời điểm hết lease của worker nếu dùng claim/lease |
| `last_error_code` | Mã lỗi gần nhất |
| `slack_channel_id` | Channel Slack nếu đã xác nhận |
| `slack_message_ts` | Timestamp Slack nếu đã xác nhận |

Khi shutdown, task chưa bắt đầu vẫn nằm ở trạng thái `PENDING`; task lỗi tạm thời chuyển `RETRY_WAIT`; task đã nhận response thành công chuyển `SENT`. Nếu request timeout sau khi Slack có thể đã tạo message nhưng ứng dụng chưa nhận response, dùng `UNKNOWN` để biểu diễn kết quả chưa xác định. Không đánh dấu `FAILED` rồi phát lại ngay nếu chưa đánh giá nguy cơ tạo message trùng.

Khi ứng dụng khởi động lại, worker đọc các bản ghi `PENDING`, `RETRY_WAIT` đã đến hạn và `UNKNOWN` theo chính sách đối soát. Dùng `event_id` và khóa duy nhất để tránh tạo nhiều job nội bộ cho cùng một sự kiện. Slack `chat.postMessage` không nên được giả định là idempotent theo khóa do ứng dụng tự đặt.

## 12. Phân biệt shutdown với hủy một request

`ExecutorService.shutdown()` ngừng nhận task mới nhưng cho task đã nhận tiếp tục chạy. `shutdownNow()` cố gắng ngắt task đang chạy và trả về những task chưa bắt đầu. `Future.cancel(true)` yêu cầu interrupt thread thực thi, nhưng không bảo đảm HTTP client hoặc thư viện mạng dừng ngay nếu thao tác I/O không phản ứng với interrupt.

Vì vậy:

- Dùng `shutdown()` trước để drain bình thường.
- Chỉ dùng `shutdownNow()` khi đã hết thời gian chờ hoặc cần dừng khẩn cấp.
- Đặt HTTP timeout hữu hạn để request không treo vô hạn.
- Không nuốt `InterruptedException`; khôi phục interrupt flag bằng `Thread.currentThread().interrupt()` khi cần.
- Không coi task bị interrupt là đã thất bại chắc chắn ở phía Slack.
- Lưu trạng thái chưa xác định và xử lý lại có kiểm soát sau restart.

Nếu một task bị interrupt trong khi gửi message, Slack có thể đã nhận request. Không tự động gửi lại ngay chỉ vì thread bị ngắt. Hãy giữ event ID, trạng thái request và dữ liệu truy vết để đối soát.

## 13. Cấu hình graceful shutdown trong Spring Boot

Spring Boot có thể cho web server ngừng nhận request mới và chờ request đang xử lý kết thúc. Có thể cấu hình:

```yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
```

`server.shutdown: graceful` áp dụng cho embedded web server. `spring.lifecycle.timeout-per-shutdown-phase` đặt thời gian chờ cho từng phase của `SmartLifecycle`; đây không phải một timeout tổng cho mọi request và mọi hook. Cần cấu hình executor, listener và HTTP client riêng theo lifecycle của chúng.

Khi chạy trong container, orchestrator có thể gửi SIGTERM rồi chờ termination grace period trước khi kill tiến trình. Thời gian drain của ứng dụng phải nằm trong giới hạn này. Nếu nền tảng chỉ cho 30 giây nhưng ứng dụng chờ executor 60 giây, tiến trình có thể bị kill trước khi shutdown hoàn tất.

Không dùng shutdown hook để thực hiện công việc dài như gọi Slack API mới hoặc gửi digest lớn. Hook chỉ nên điều phối ngừng nhận việc, chờ task đã được chấp nhận, ghi trạng thái cuối và đóng tài nguyên. Công việc chưa gửi nên được giữ trong outbox để lần chạy sau xử lý.

## 14. Quan sát quá trình shutdown

Log và metric nên cho biết ứng dụng đã dừng theo cách nào mà không tiết lộ token hoặc nội dung thông báo.

Thông tin hữu ích:

- Thời điểm nhận tín hiệu shutdown và thời gian drain đã dùng.
- Số task đang chạy và số task còn trong queue khi bắt đầu dừng.
- Số task hoàn tất, lỗi, bị timeout hoặc được giữ lại để xử lý sau.
- Số future còn pending khi hết drain window.
- Số công việc được lưu ở `PENDING`, `RETRY_WAIT` hoặc `UNKNOWN`.
- Thời gian đóng executor và transport.
- Lý do shutdown timeout nếu có.

Không log bot token, webhook URL, upload URL tạm thời, header `Authorization` hoặc raw payload có dữ liệu nhạy cảm. Dùng `event_id`, method, recipient key, mã lỗi và request ID để truy vết.

Một log shutdown có cấu trúc có thể trông như sau:

```json
{
  "event": "slack_notification_shutdown",
  "runningTasks": 3,
  "queuedTasks": 12,
  "completedDuringDrain": 10,
  "rescheduled": 5,
  "unknownResults": 0,
  "drainDurationMs": 24800,
  "executorTerminated": true
}
```

Các số trong ví dụ chỉ minh họa. Metric label nên có cardinality thấp; event ID và message timestamp phù hợp với log hoặc trace hơn là label metric.

## 15. Kiểm thử graceful shutdown

Kiểm thử shutdown cần chứng minh rằng task đang chạy có thời gian kết thúc, task chưa chạy được giữ lại và transport chỉ đóng sau khi không còn request sử dụng nó.

**Unit test cho executor:** submit task có latch để kiểm soát thời gian; gọi shutdown; xác nhận executor từ chối task mới nhưng chờ task hiện tại hoàn tất trong giới hạn.

**Test timeout:** giữ task lâu hơn drain window; xác nhận ứng dụng ghi nhận timeout, yêu cầu interrupt theo chính sách và công việc chưa bắt đầu được phục hồi từ outbox.

**Test thứ tự lifecycle:** xác nhận consumer pause trước executor shutdown và HTTP client đóng sau khi executor đã kết thúc.

**Test async future:** tạo future hoàn tất thành công, thất bại và không hoàn tất; xác nhận chờ có timeout và trạng thái công việc được cập nhật chính xác.

**Test gửi Slack:** mock `MethodsClient` hoặc adapter HTTP để xác nhận response `ok: true` được lưu là `SENT`; response lỗi được lưu theo mã lỗi; timeout có kết quả chưa xác định không bị đánh dấu thành công hoặc tự retry mù.

**Integration test:** khởi động Spring context, gửi task giả lập, kích hoạt đóng context và xác nhận bean lifecycle, listener và executor dừng theo thứ tự.

Các tình huống cần có:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Không có task khi shutdown | Executor và transport đóng nhanh chóng |
| Một task đang gửi Slack | Task có thời gian hoàn tất trong drain window |
| Task mới được submit sau shutdown | Bị từ chối và công việc còn bền vững trong outbox |
| Queue còn task chưa chạy | Task không bị mất; worker khác có thể tiếp tục |
| HTTP request timeout | Shutdown không chờ vô hạn |
| Hết drain window | Ghi nhận task còn lại và phục hồi có kiểm soát |
| Consumer đang nhận message | Consumer pause trước khi executor đóng |
| Async future chưa hoàn tất | Có timeout và trạng thái chưa xác định phù hợp |
| Transport dùng chung nhiều service | Chỉ chủ sở hữu đóng sau cùng |

## 16. Ví dụ tổng hợp: dừng ứng dụng thông báo Spring

Giả sử ứng dụng có một listener nhận `PaymentFailed`, một outbox lưu notification, một `ThreadPoolTaskExecutor` chạy Slack sender và một `MethodsClient` dùng chung. Khi Spring Boot nhận SIGTERM, web server ngừng nhận request mới theo chế độ graceful. Listener pause để không nhận thêm event; handler đang xử lý hoàn tất bước ghi outbox. Scheduler ngừng tạo retry mới và chỉ lưu `nextAttemptAt` cho lần chạy sau.

Executor tiếp tục chạy những task đã nhận trong khoảng drain window. Mỗi task gọi Slack với timeout hữu hạn, kiểm tra `ok`, lưu `channel` và `ts` nếu gửi thành công. Nếu timeout khiến kết quả chưa rõ, bản ghi chuyển `UNKNOWN` để worker đối soát sau restart. Công việc chưa bắt đầu vẫn ở outbox và không phụ thuộc vào queue trong bộ nhớ.

Khi hết drain window, Spring đóng `ThreadPoolTaskExecutor` theo cấu hình chờ đã đặt. Sau khi các task dừng, ứng dụng mới đóng HTTP client tùy chỉnh nếu client đó do ứng dụng sở hữu. `MethodsClient` dùng chung không bị đóng trong từng service hoặc từng lần gửi. Nếu SDK quản lý transport nội bộ, ứng dụng tuân theo lifecycle mà phiên bản SDK công khai.

Sau khi khởi động lại, worker đọc các notification `PENDING`, `RETRY_WAIT` đã đến hạn và `UNKNOWN` theo quy trình riêng. Những message đã được xác nhận thành công không được gửi lại; những request có kết quả chưa xác định được đối soát trước khi phát lại. Nhờ vậy, shutdown không cần cố hoàn thành mọi công việc bằng mọi giá, nhưng vẫn giữ được trạng thái để hệ thống tiếp tục gửi cảnh báo mà không mất hoặc tạo trùng một cách tùy tiện.
