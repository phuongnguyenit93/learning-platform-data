# `@Async`, executor có giới hạn và xử lý ngoại lệ của tác vụ nền

## Vì sao gửi Slack nên chạy trong tác vụ nền

Khi một luồng nghiệp vụ tạo ticket, ghi nhận sự cố hoặc hoàn tất một tác vụ định kỳ, việc gửi thông báo Slack thường không cần giữ request HTTP của người dùng chờ tới khi Slack phản hồi. Nếu gọi Slack trực tiếp trong luồng xử lý chính, thời gian phản hồi của ứng dụng sẽ phụ thuộc vào mạng, Slack API, rate limit và các lần retry.

Spring Boot có thể thực thi phương thức bất đồng bộ bằng `@Async`. Một executor riêng nhận công việc gửi thông báo và chạy nó trên thread nền. Luồng nghiệp vụ có thể tiếp tục sau khi công việc được tiếp nhận, trong khi ứng dụng theo dõi kết quả gửi qua `CompletableFuture`, trạng thái lưu trữ hoặc cơ chế xử lý lỗi.

Với hệ thống thông báo Slack, cần thiết kế ba phần cùng nhau:

1. **Cách gửi bất đồng bộ:** `@Async` chuyển lời gọi sang executor phù hợp.
2. **Giới hạn tài nguyên:** thread pool và hàng đợi có dung lượng hữu hạn để ứng dụng không nhận vô hạn công việc khi Slack chậm.
3. **Xử lý lỗi:** phân biệt lỗi khi submit task, exception xảy ra bên trong task và lỗi Slack API được trả trong response.

```mermaid
flowchart TD
    A[Service nghiệp vụ phát sự kiện] --> B[Slack async sender]
    B --> C{Executor còn chỗ?}
    C -->|Có| D[Hàng đợi hoặc worker thread]
    C -->|Không| E[TaskRejectedException]
    D --> F[Gọi Slack gateway]
    F --> G{Kết quả gửi}
    G -->|Thành công| H[Lưu SENT]
    G -->|Exception hoặc ok=false| I[Phân loại lỗi và lưu trạng thái]
    E --> J[Đưa vào outbox/hàng đợi bền vững hoặc báo quá tải]
```

`@Async` chỉ chuyển cách thực thi trong tiến trình hiện tại. Nó không tự tạo hàng đợi bền vững, không đảm bảo công việc sống sót khi ứng dụng khởi động lại và không đảm bảo Slack đã nhận thông điệp. Những yêu cầu đó cần trạng thái gửi và cơ chế lưu công việc riêng.

## Bật hỗ trợ bất đồng bộ trong Spring

Để Spring xử lý `@Async`, bật tính năng bằng `@EnableAsync` trên một lớp cấu hình:

```java
@Configuration
@EnableAsync
public class AsyncConfiguration {
}
```

Sau đó đánh dấu phương thức cần chạy nền bằng `@Async`. Khi lời gọi đi qua Spring proxy, Spring gửi phần thực thi phương thức tới executor. Nên gọi phương thức async từ một bean khác, ví dụ listener hoặc service điều phối, để lời gọi đi qua proxy.

### Lưu ý về proxy và self-invocation

Ở chế độ mặc định, Spring dùng proxy để áp dụng `@Async`. Nếu một phương thức trong cùng class gọi trực tiếp một phương thức khác có `@Async`, lời gọi nội bộ đó không đi qua proxy nên không được chuyển sang executor như mong đợi.

Ví dụ không hoạt động theo cách nhiều người kỳ vọng:

```java
@Service
public class SlackService {
    public void notifyTicket(SupportAlert alert) {
        sendAsync(alert); // Lời gọi nội bộ, không qua proxy.
    }

    @Async("slackNotificationExecutor")
    public void sendAsync(SupportAlert alert) {
        // Gửi Slack.
    }
}
```

Hãy tách phương thức async sang bean riêng và inject bean đó vào service gọi:

```java
@Service
public class SlackAsyncSender {
    private final SlackGateway gateway;

    public SlackAsyncSender(SlackGateway gateway) {
        this.gateway = gateway;
    }

    @Async("slackNotificationExecutor")
    public void send(SupportAlert alert) {
        gateway.send(alert);
    }
}
```

```java
@Component
public class SupportAlertListener {
    private final SlackAsyncSender sender;

    public SupportAlertListener(SlackAsyncSender sender) {
        this.sender = sender;
    }

    @EventListener
    public void on(SupportAlert alert) {
        sender.send(alert);
    }
}
```

Trong ví dụ này, listener gọi một bean khác nên Spring proxy có thể chuyển việc gửi sang executor. Với proxy mode mặc định, hãy ưu tiên phương thức `public` được gọi từ bên ngoài bean và tránh tự gọi phương thức async từ cùng đối tượng.

## Cấu hình executor có giới hạn

Không nên để tác vụ Slack dùng một executor không giới hạn. Khi Slack chậm hoặc workspace trả rate limit, số lượng task chờ có thể tăng nhanh. Hàng đợi không giới hạn có thể tích lũy nhiều object, giữ dữ liệu trong bộ nhớ và làm ứng dụng cạn tài nguyên.

`ThreadPoolTaskExecutor` cho phép cấu hình:

| Thuộc tính | Ý nghĩa |
|---|---|
| `corePoolSize` | Số worker thread lõi được duy trì |
| `maxPoolSize` | Số worker tối đa khi hàng đợi đã đầy |
| `queueCapacity` | Số task tối đa được giữ chờ trong hàng đợi |
| `keepAliveSeconds` | Thời gian thread vượt mức lõi có thể rảnh trước khi được thu hồi |
| `threadNamePrefix` | Prefix giúp nhận diện thread trong log và thread dump |
| `rejectedExecutionHandler` | Chính sách khi pool và hàng đợi đều không nhận thêm task |
| `waitForTasksToCompleteOnShutdown` | Yêu cầu executor chờ task đã nhận hoàn tất khi ứng dụng tắt |
| `awaitTerminationSeconds` | Thời gian tối đa chờ executor kết thúc |

Một cấu hình khởi đầu minh họa:

```java
@Configuration
@EnableAsync
public class SlackAsyncConfiguration {

    @Bean(name = "slackNotificationExecutor")
    public ThreadPoolTaskExecutor slackNotificationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setKeepAliveSeconds(60);
        executor.setThreadNamePrefix("slack-notify-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(30);
        return executor;
    }
}
```

Spring quản lý vòng đời bean `ThreadPoolTaskExecutor` và khởi tạo executor khi context được tạo. Dùng tên bean trong annotation để task Slack luôn đi vào đúng pool:

```java
@Async("slackNotificationExecutor")
public void send(SupportAlert alert) {
    slackGateway.send(alert);
}
```

Các con số `4`, `8` và `200` chỉ là ví dụ. Cần điều chỉnh theo thời gian gọi Slack, lưu lượng sự kiện, số workspace, rate limit và tài nguyên của ứng dụng. Đừng sao chép nguyên cấu hình này cho production mà không đo tải.

### Cách thread pool sử dụng hàng đợi

Với `ThreadPoolExecutor`, thứ tự nhận task thường diễn ra như sau:

1. Tạo worker tới khi đạt `corePoolSize`.
2. Khi worker lõi đã bận, đưa task mới vào hàng đợi nếu còn chỗ.
3. Khi hàng đợi đầy, tạo thêm worker cho tới `maxPoolSize`.
4. Khi cả pool đạt mức tối đa và hàng đợi đầy, áp dụng chính sách từ chối.

Vì vậy, `maxPoolSize` không làm pool tự tăng thread ngay khi có thêm task; hàng đợi thường được sử dụng trước. Nếu hàng đợi không giới hạn, pool có thể tiếp tục xếp task mà không bao giờ cần tăng tới `maxPoolSize`. Hãy đặt `queueCapacity` hữu hạn nếu mục tiêu là giới hạn bộ nhớ và tạo backpressure.

### Chọn chính sách khi quá tải

`AbortPolicy` từ chối task mới bằng exception. Trong Spring, lỗi này thường được biểu diễn thành `TaskRejectedException` ở phía gọi. Đây là lựa chọn rõ ràng vì hệ thống biết task chưa được executor tiếp nhận và có thể lưu lại để xử lý sau.

Một số chính sách khác:

| Chính sách | Hành vi | Tác động tới thông báo |
|---|---|---|
| `AbortPolicy` | Ném lỗi khi không nhận task | Caller có thể ghi nhận, lưu outbox hoặc trả trạng thái quá tải |
| `CallerRunsPolicy` | Chạy task trên thread gọi nếu executor còn hoạt động | Tạo backpressure nhưng có thể làm chậm request HTTP hoặc event publisher |
| `DiscardPolicy` | Bỏ task mới mà không báo lỗi | Có nguy cơ mất cảnh báo âm thầm |
| `DiscardOldestPolicy` | Bỏ task cũ nhất trong hàng đợi rồi thử submit task mới | Có thể làm mất cảnh báo đang chờ và đảo ưu tiên |

Với cảnh báo hỗ trợ hoặc vận hành, tránh chính sách âm thầm loại bỏ task trừ khi nghiệp vụ đã định nghĩa rõ loại thông báo nào có thể mất. `CallerRunsPolicy` cũng cần cân nhắc vì một lần gửi Slack chậm có thể kéo dài request hoặc luồng xử lý đang gọi. Nếu chọn `AbortPolicy`, phải bắt lỗi submit và có phương án lưu hoặc báo lại; không để task bị từ chối rồi biến mất khỏi luồng nghiệp vụ.

## Phân biệt lỗi submit và lỗi bên trong task

Có hai thời điểm phát sinh lỗi khác nhau:

- **Lỗi khi submit:** executor không nhận task, thường do pool đã đầy hoặc đang shutdown. Caller có thể nhận `TaskRejectedException` ngay khi gọi phương thức qua proxy.
- **Lỗi khi thực thi:** executor đã nhận task, nhưng code gửi Slack ném exception hoặc nhận kết quả API thất bại. Lúc này caller ban đầu thường đã tiếp tục; cách nhận lỗi phụ thuộc kiểu trả về của phương thức async.

Phải xử lý cả hai. Bắt exception quanh lời gọi async không tự bắt được mọi exception phát sinh sau đó trên worker thread.

## Xử lý exception với phương thức `void`

Phương thức `@Async` trả `void` phù hợp khi caller không cần nhận kết quả trực tiếp. Nhưng exception xảy ra sau khi task đã chạy không thể được ném ngược về caller ban đầu, vì caller đã kết thúc lời gọi.

Spring cung cấp `AsyncUncaughtExceptionHandler` cho exception chưa được xử lý trong phương thức async trả `void`. Có thể cấu hình qua `AsyncConfigurer`:

```java
@Configuration
@EnableAsync
public class SlackAsyncConfiguration implements AsyncConfigurer {

    private static final Logger log = LoggerFactory.getLogger(SlackAsyncConfiguration.class);

    @Bean(name = "slackNotificationExecutor")
    public ThreadPoolTaskExecutor slackNotificationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("slack-notify-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );
        return executor;
    }

    @Override
    public AsyncUncaughtExceptionHandler getAsyncUncaughtExceptionHandler() {
        return (exception, method, params) ->
            log.error("Async method {} failed", method.toGenericString(), exception);
    }
}
```

Handler này chỉ xử lý exception thoát ra khỏi phương thức async trả `void`. Nó không phải nơi xử lý mọi lỗi submit, cũng không thay thế logic retry, cập nhật trạng thái gửi hoặc xử lý `ok=false` trong Slack response. Với thông báo quan trọng, handler nên ghi nhận event ID hoặc gọi một bộ ghi lỗi an toàn; log đơn thuần có thể không đủ để phục hồi cảnh báo.

Trong phương thức `void`, cần tự kiểm tra response của Slack SDK:

```java
@Async("slackNotificationExecutor")
public void send(SupportAlert alert) {
    ChatPostMessageResponse response = slackGateway.post(alert);
    if (!response.isOk()) {
        throw new SlackDeliveryException(response.getError());
    }
}
```

Nếu `post` ném `IOException` hoặc `SlackApiException`, exception cũng đi ra khỏi phương thức và được chuyển tới `AsyncUncaughtExceptionHandler`. Tuy nhiên, handler không tự biết nên retry lúc nào hoặc message đã được Slack nhận chưa; lớp gửi cần phân loại và cập nhật trạng thái theo chính sách.

## Dùng `CompletableFuture` khi cần theo dõi kết quả

Nếu caller cần biết task gửi hoàn tất hay thất bại, dùng `CompletableFuture` thay vì `void`. Exception xảy ra trong phương thức async làm future hoàn tất ở trạng thái exceptional. Caller có thể đăng ký `whenComplete`, `handle` hoặc `exceptionally` để xử lý.

Ví dụ sender:

```java
@Service
public class SlackAsyncSender {
    private final SlackGateway gateway;

    public SlackAsyncSender(SlackGateway gateway) {
        this.gateway = gateway;
    }

    @Async("slackNotificationExecutor")
    public CompletableFuture<SlackDeliveryResult> send(SupportAlert alert) {
        SlackDeliveryResult result = gateway.send(alert);
        return CompletableFuture.completedFuture(result);
    }
}
```

Nếu `gateway.send` ném exception trước khi phương thức trả về, Spring hoàn tất future mà proxy trả cho caller bằng exception đó. Nếu gateway trả một kết quả thất bại bình thường, caller cần kiểm tra trạng thái trong `SlackDeliveryResult`; future hoàn tất bình thường không tự đồng nghĩa Slack đã gửi thành công.

Ví dụ listener theo dõi kết quả:

```java
@Component
public class SupportAlertListener {
    private final SlackAsyncSender sender;
    private final DeliveryTracker tracker;

    public SupportAlertListener(SlackAsyncSender sender, DeliveryTracker tracker) {
        this.sender = sender;
        this.tracker = tracker;
    }

    @EventListener
    public void on(SupportAlert alert) {
        try {
            sender.send(alert).whenComplete((result, error) -> {
                try {
                    if (error != null) {
                        tracker.markFailed(alert.eventId(), error);
                    } else {
                        tracker.record(alert.eventId(), result);
                    }
                } catch (RuntimeException callbackError) {
                    log.error("Cannot record Slack delivery result for event {}",
                        alert.eventId(), callbackError);
                }
            });
        } catch (TaskRejectedException rejected) {
            tracker.markDeferred(alert.eventId(), rejected);
        }
    }
}
```

`whenComplete` thường chạy trên thread hoàn tất future, có thể là worker thread của executor. Callback nên ngắn, không làm công việc chậm và tự xử lý lỗi ghi trạng thái. Nếu callback cần truy cập database, dùng transaction riêng phù hợp; đừng giả định transaction của caller được truyền sang thread async.

Nếu cần chờ kết quả, `get()` có thể ném `ExecutionException` hoặc `InterruptedException`, còn `join()` có thể ném `CompletionException`. Tránh gọi `get()` hoặc `join()` ngay trong request thread chỉ để chờ Slack; làm vậy sẽ triệt tiêu lợi ích bất đồng bộ và tăng độ trễ.

### Phân biệt exception handler và future callback

| Kiểu phương thức | Nơi nhận exception thực thi |
|---|---|
| `@Async` trả `void` | `AsyncUncaughtExceptionHandler` |
| `@Async` trả `Future`/`CompletableFuture` | Future hoàn tất exceptional; caller xử lý qua callback hoặc thao tác lấy kết quả |
| Submit bị executor từ chối | Caller có thể nhận `TaskRejectedException` ngay khi gọi qua proxy |

Không dựa vào `AsyncUncaughtExceptionHandler` để bắt lỗi của phương thức trả `CompletableFuture`; hãy gắn callback hoặc lưu kết quả future vào quy trình theo dõi.

## Xử lý lỗi Slack bên trong tác vụ nền

Async executor chỉ quyết định task chạy ở đâu. Nó không thay đổi quy tắc xử lý Slack API. Trong worker, vẫn phải phân biệt:

- Response có `ok=true`: ghi nhận gửi thành công và lưu `channel`/`ts` nếu cần.
- Response có `ok=false`: phân loại lỗi như `missing_scope`, `not_in_channel`, `channel_not_found` hoặc payload không hợp lệ; thường không retry request không đổi.
- HTTP `429`: đọc `Retry-After` và lên lịch gửi lại sau thời gian đó.
- HTTP `5xx`: retry có giới hạn với backoff khi phù hợp.
- `IOException` hoặc timeout: xác định request có thể đã tới Slack chưa; nếu chưa rõ, đánh dấu kết quả `UNKNOWN` và đối soát để tránh gửi trùng.

Không nên giữ một worker thread bằng `Thread.sleep()` trong thời gian chờ rate limit. Việc đó làm giảm số worker có thể xử lý thông báo khác và có thể khiến hàng đợi đầy. Hãy lưu thời điểm retry rồi đưa task vào scheduler, outbox hoặc hàng đợi bền vững để worker được giải phóng.

## Bắt lỗi khi executor từ chối task

Với `AbortPolicy`, khi pool và queue đều đầy, thao tác submit thất bại. Caller cần bắt `TaskRejectedException` quanh lời gọi async:

```java
try {
    slackAsyncSender.send(alert);
} catch (TaskRejectedException ex) {
    outboxRepository.markPending(alert.eventId(), "SLACK_EXECUTOR_FULL");
}
```

Đây là ví dụ minh họa. Nếu outbox là nguồn công việc bền vững, cần lưu event và trạng thái trong một giao dịch phù hợp trước hoặc đồng thời với việc submit; không chỉ ghi một dòng log. Một worker khác có thể đọc outbox và thử lại khi executor có chỗ.

Nếu caller là HTTP request, không nên mặc định chạy gửi Slack ngay trên thread đó khi pool đầy. Điều này có thể làm request chậm đột ngột và tạo thêm tải đúng lúc hệ thống đang quá tải. Chính sách từ chối cần được thể hiện thành trạng thái có thể quan sát và phục hồi.

## Transaction và sự kiện nghiệp vụ

Thread async không kế thừa transaction đang chạy trên thread gọi. Nếu listener gửi Slack ngay khi một entity vừa được lưu nhưng transaction nguồn sau đó rollback, channel có thể nhận một cảnh báo về thay đổi chưa từng commit.

Nếu chỉ muốn gửi sau khi transaction commit, có thể dùng `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)` để nhận sự kiện sau commit, rồi chuyển việc gửi sang bean async. Ví dụ:

```java
@Component
public class SupportAlertAfterCommitListener {
    private final SlackAsyncSender sender;

    public SupportAlertAfterCommitListener(SlackAsyncSender sender) {
        this.sender = sender;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(SupportAlert alert) {
        sender.send(alert);
    }
}
```

Đây là cách phối hợp event và async ở mức đơn giản. Nếu yêu cầu không được mất cảnh báo khi tiến trình dừng giữa lúc commit và lúc submit task, dùng transactional outbox hoặc message broker bền vững. `AFTER_COMMIT` đảm bảo thời điểm listener chạy so với transaction, nhưng bản thân nó không biến event thành công việc durable.

## Thread context, log và trace

Thread pool tái sử dụng worker thread. Các giá trị `ThreadLocal` như MDC logging context, một số trace context hoặc security context không tự động được truyền từ thread gọi sang thread nền trong mọi cấu hình.

Nếu cần giữ correlation ID, hãy dùng `TaskDecorator` hoặc cơ chế context propagation được hỗ trợ bởi stack quan sát đang dùng. Ví dụ đơn giản với MDC:

```java
public class MdcTaskDecorator implements TaskDecorator {
    @Override
    public Runnable decorate(Runnable task) {
        Map<String, String> submittedContext = MDC.getCopyOfContextMap();
        return () -> {
            Map<String, String> previousContext = MDC.getCopyOfContextMap();
            try {
                if (submittedContext == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(submittedContext);
                }
                task.run();
            } finally {
                if (previousContext == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previousContext);
                }
            }
        };
    }
}
```

Gắn decorator vào executor bằng `executor.setTaskDecorator(new MdcTaskDecorator())`. Ví dụ này chỉ truyền MDC; không nên sao chép mọi thread-local hoặc security context một cách mù quáng. Chỉ truyền context cần thiết và làm sạch context sau mỗi task để dữ liệu của request trước không rò sang task tiếp theo.

Log nên chứa event ID, workspace/channel đã được làm sạch, số lần thử, thời gian gửi và nhóm lỗi. Không ghi bot token, webhook URL, Signing Secret hoặc payload có dữ liệu khách hàng.

## Theo dõi tải và điều chỉnh executor

Một executor có giới hạn chỉ hữu ích khi nhóm vận hành nhìn thấy tình trạng của nó. Theo dõi tối thiểu:

- Pool size và số thread đang active.
- Queue size, queue remaining capacity và số task bị từ chối.
- Số task đã hoàn tất, lỗi và thời gian chờ trong queue.
- Độ trễ gọi Slack, tỷ lệ `ok=false`, HTTP 429 và số lần retry.
- Số sự kiện đang `PENDING`, `RETRY_WAIT`, `UNKNOWN` hoặc ở dead-letter queue.

Nếu queue liên tục gần đầy, hãy xem xét nguyên nhân Slack chậm, rate limit, network hoặc lưu lượng tăng. Tăng `maxPoolSize` một cách máy móc có thể làm tăng số request đồng thời và khiến rate limit nặng hơn. Điều chỉnh concurrency theo giới hạn API và yêu cầu workspace, không chỉ theo số CPU.

Với nhiều loại thông báo, có thể dùng executor riêng cho Slack để tránh tác vụ gửi email hoặc xử lý khác chiếm hết worker. Nếu cần thứ tự theo ticket hoặc incident, cần partition theo key hoặc dùng hàng đợi có bảo đảm thứ tự; thread pool thông thường không bảo đảm các message liên quan hoàn tất theo đúng thứ tự submit.

## Shutdown và độ bền của công việc

Khi Spring ApplicationContext tắt, executor cần có thời gian hoàn tất các task đã nhận. `waitForTasksToCompleteOnShutdown` và `awaitTerminationSeconds` hỗ trợ graceful shutdown trong phạm vi thời gian cấu hình. Tuy nhiên, nếu tiến trình bị kill cưỡng bức, máy chủ mất điện hoặc thời gian chờ hết hạn, task trong bộ nhớ vẫn có thể mất.

Nếu thông báo có thể gửi lại từ sự kiện nguồn, lưu event ID và trạng thái gửi để phục hồi. Nếu cảnh báo là yêu cầu quan trọng và không được mất, lưu vào transactional outbox hoặc broker bền vững trước khi worker xử lý. Executor chỉ nên là cơ chế thực thi, không phải nơi lưu duy nhất của công việc.

## Kiểm thử `@Async`, quá tải và exception

Kiểm thử cần bao phủ cả proxy, executor và các đường lỗi:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Gọi async sender từ bean khác | Phương thức chạy trên thread có prefix `slack-notify-` |
| Gọi phương thức async qua self-invocation | Test chứng minh lời gọi nội bộ không được proxy hóa như mong đợi |
| `void` async ném exception | `AsyncUncaughtExceptionHandler` nhận được exception |
| `CompletableFuture` async ném exception | Future hoàn tất exceptional và callback nhận lỗi |
| Executor đầy với `AbortPolicy` | Caller nhận `TaskRejectedException` và outbox/tracker ghi nhận pending/rejected |
| Slack trả `ok=false` | Task ghi lỗi method; không đánh dấu `SENT` |
| Slack trả HTTP 429 | Task lên lịch retry theo `Retry-After`, không sleep giữ worker |
| Slack timeout sau khi gửi | Ghi `UNKNOWN` và đối soát trước khi phát lại |
| Transaction rollback | Listener `AFTER_COMMIT` không gửi cảnh báo |
| Shutdown có task đang chạy | Executor chờ trong giới hạn cấu hình và trạng thái còn lại được phục hồi nếu cần |

Để kiểm tra từ chối, cấu hình pool rất nhỏ trong test, dùng latch giữ worker bận và lấp đầy queue trước khi submit thêm task. Tránh dùng `Thread.sleep()` dài khiến test chập chờn. Có thể mock `SlackGateway` để chủ động trả response thành công, `ok=false` hoặc ném exception.

Một số lưu ý khi test:

- Chờ future hoặc dùng latch với timeout hữu hạn; không dựa vào thời gian chờ tùy ý.
- Kiểm tra thread name hoặc một dấu hiệu thực thi bất đồng bộ, không chỉ kiểm tra method được gọi.
- Test riêng lỗi submit và lỗi xảy ra sau khi task đã bắt đầu.
- Xác minh exception handler chỉ áp dụng cho phương thức `void`.
- Kiểm tra queue có dung lượng hữu hạn và chính sách từ chối đúng cấu hình.
- Không gọi Slack workspace production trong unit test.

## Checklist trước khi triển khai

- [ ] Đã bật `@EnableAsync` và gọi phương thức qua Spring proxy.
- [ ] Slack có executor riêng được chọn rõ bằng `@Async("slackNotificationExecutor")`.
- [ ] `corePoolSize`, `maxPoolSize` và `queueCapacity` được đặt theo tải đo được; queue có giới hạn.
- [ ] Chính sách từ chối được chọn có chủ đích và `TaskRejectedException` được xử lý.
- [ ] Phương thức `void` có `AsyncUncaughtExceptionHandler` hoặc xử lý lỗi nội bộ phù hợp.
- [ ] Phương thức `CompletableFuture` có callback/consumer ghi nhận kết quả và exception.
- [ ] Response Slack được kiểm tra `isOk()`; HTTP 429 tuân thủ `Retry-After`.
- [ ] Timeout được xử lý như kết quả có thể chưa xác định; có event ID và đối soát chống gửi trùng.
- [ ] Tác vụ retry không giữ worker bằng `Thread.sleep()`.
- [ ] Transaction và thời điểm gửi sau commit được xác định; dùng outbox/broker nếu cần độ bền.
- [ ] MDC/trace context được truyền có kiểm soát và làm sạch sau task.
- [ ] Có metric cho queue, active threads, task rejected, latency và lỗi Slack.
- [ ] Shutdown có thời gian chờ phù hợp và công việc chưa hoàn tất có cách phục hồi.

## Kết luận

`@Async` giúp tách việc gửi Slack khỏi luồng nghiệp vụ, nhưng chỉ an toàn khi đi cùng executor có giới hạn và xử lý lỗi đúng thời điểm. Dùng `ThreadPoolTaskExecutor` với queue hữu hạn, chọn chính sách từ chối rõ ràng, bắt `TaskRejectedException` khi submit và phân biệt exception trong `void` với lỗi trong `CompletableFuture`. Bên trong worker vẫn phải kiểm tra response Slack, tôn trọng rate limit và xử lý timeout có đối soát. Với cảnh báo quan trọng, lưu công việc trong outbox hoặc broker bền vững; đừng coi thread pool trong bộ nhớ là hàng đợi đảm bảo không mất dữ liệu.
