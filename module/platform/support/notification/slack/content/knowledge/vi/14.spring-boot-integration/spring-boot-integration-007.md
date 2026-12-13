# Tách lỗi Slack khỏi kết quả giao dịch nghiệp vụ chính

Một giao dịch nghiệp vụ trong ứng dụng Java/Spring có thể hoàn tất thành công dù Slack đang lỗi hoặc không thể nhận thông báo. Ví dụ, hệ thống đã ghi nhận đơn hàng và trừ tồn kho thành công; việc Slack trả lỗi khi gửi thông báo tới nhóm vận hành không làm cho đơn hàng trở thành thất bại. Nếu gộp việc gửi Slack vào cùng luồng xử lý và để lỗi mạng làm rollback giao dịch, hệ thống sẽ biến một kênh thông báo phụ thành điều kiện quyết định nghiệp vụ.

Với dịch vụ SUPPORT_NOTIFICATION_SLACK, nên tách kết quả nghiệp vụ khỏi trạng thái gửi thông báo. Giao dịch chính chịu trách nhiệm lưu trạng thái nghiệp vụ nhất quán; việc gửi Slack được thực hiện sau khi commit, có theo dõi trạng thái, retry và cảnh báo vận hành riêng. Với thông báo cần độ tin cậy cao, Transactional Outbox giúp ghi sự kiện cần gửi trong cùng transaction database với thay đổi nghiệp vụ, sau đó worker gửi Slack độc lập.

## 1. Vì sao không gửi Slack bên trong transaction nghiệp vụ?

Giả sử một request tạo đơn hàng thực hiện các bước:

1. Kiểm tra giỏ hàng và tồn kho.
2. Ghi đơn hàng vào database.
3. Cập nhật số lượng tồn.
4. Gọi Slack để thông báo cho nhóm vận hành.
5. Commit transaction.

Nếu Slack timeout ở bước 4, transaction có thể bị rollback dù dữ liệu nghiệp vụ hợp lệ. Ngược lại, nếu Slack đã nhận thông báo nhưng commit database thất bại ở bước 5, người trực có thể nhìn thấy một cảnh báo về đơn hàng không tồn tại. Cả hai tình huống đều tạo ra trạng thái không nhất quán.

Gọi mạng bên ngoài trong transaction còn kéo dài thời gian giữ connection và lock database. Khi Slack chậm hoặc rate limit, các transaction khác có thể phải chờ, làm giảm throughput của hệ thống chính.

| Cách triển khai | Rủi ro |
|---|---|
| Gửi Slack trước khi commit | Slack có thể nhận thông báo về dữ liệu mà transaction sau đó rollback |
| Gửi Slack sau khi commit nhưng vẫn trong cùng request | Lỗi Slack có thể khiến API trả lỗi dù nghiệp vụ đã commit; người dùng retry có thể tạo nghiệp vụ trùng |
| Gửi Slack bên trong transaction và bắt exception | Transaction vẫn bị kéo dài; trạng thái delivery không được quản lý rõ nếu chỉ nuốt exception |
| Tách gửi Slack thành tác vụ sau commit | Không làm lỗi Slack rollback nghiệp vụ; cần xử lý trường hợp process dừng sau commit trước khi gửi |
| Transactional Outbox | Ghi ý định gửi cùng transaction nghiệp vụ, sau đó xử lý độc lập và có thể retry |

Mục tiêu không phải bỏ qua lỗi Slack. Ứng dụng cần ghi nhận lỗi và tiếp tục xử lý thông báo theo chính sách riêng, trong khi kết quả giao dịch chính phản ánh đúng trạng thái đã commit.

## 2. Phân biệt ba trạng thái

Không nên dùng một trường trạng thái duy nhất để đại diện cả nghiệp vụ lẫn thông báo.

| Trạng thái | Ví dụ | Ai quyết định? |
|---|---|---|
| Kết quả nghiệp vụ | ORDER_CREATED, PAYMENT_DECLINED, INVENTORY_RESERVED | Domain service và transaction chính |
| Trạng thái yêu cầu thông báo | PENDING, READY, CANCELLED | Transaction tạo sự kiện hoặc outbox |
| Trạng thái delivery Slack | SENT, RETRY_WAIT, FAILED, UNKNOWN | Worker gửi Slack và bộ xử lý kết quả |

Ví dụ, đơn hàng có thể ở trạng thái CREATED, còn thông báo Slack đang ở trạng thái RETRY_WAIT vì Slack trả HTTP 429. Hai trạng thái không mâu thuẫn: đơn hàng đã được tạo; thông báo đang chờ được gửi lại.

Không đổi đơn hàng sang FAILED chỉ vì notification delivery thất bại. Nếu nghiệp vụ thực sự phụ thuộc vào Slack, chẳng hạn cần người vận hành phê duyệt trước khi tiếp tục, hãy mô hình hóa bước phê duyệt đó thành trạng thái nghiệp vụ rõ ràng. Đừng dùng việc gửi message thành công làm bằng chứng rằng con người đã phê duyệt.

## 3. Cách đơn giản: gửi sau khi transaction commit

Với thông báo có thể chấp nhận mất trong trường hợp ứng dụng dừng đúng thời điểm, có thể dùng Spring application event kết hợp TransactionalEventListener ở phase AFTER_COMMIT. Listener chỉ chạy sau khi transaction phát sự kiện đã commit thành công.

~~~java
public record OrderPlacedEvent(
    String orderId,
    String customerReference,
    String destinationKey
) {}
~~~

Phát sự kiện trong service nghiệp vụ:

~~~java
@Service
public class OrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    public OrderService(
        OrderRepository orders,
        ApplicationEventPublisher events
    ) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public Order createOrder(CreateOrderCommand command) {
        Order order = orders.save(Order.from(command));

        events.publishEvent(new OrderPlacedEvent(
            order.getId(),
            order.getCustomerReference(),
            "order-operations"
        ));

        return order;
    }
}
~~~

Nhận sự kiện sau commit và gửi bất đồng bộ:

~~~java
@Component
public class OrderSlackNotificationListener {
    private final SlackNotificationSender sender;
    private final NotificationFailureRecorder failures;

    public OrderSlackNotificationListener(
        SlackNotificationSender sender,
        NotificationFailureRecorder failures
    ) {
        this.sender = sender;
        this.failures = failures;
    }

    @Async("slackNotificationExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onOrderPlaced(OrderPlacedEvent event) {
        try {
            sender.sendOrderCreated(event);
        } catch (Exception ex) {
            failures.record(event.orderId(), "ORDER_CREATED", ex);
        }
    }
}
~~~

Đoạn mã minh họa cần có cấu hình @EnableAsync và một executor có giới hạn thread/queue. Không dùng executor không giới hạn vì Slack chậm có thể làm tăng số tác vụ và tiêu thụ bộ nhớ. Phương thức listener nên nằm trong bean riêng để Spring proxy áp dụng @Async; gọi một method @Async từ method khác trong cùng object không đi qua proxy.

### Giới hạn của AFTER_COMMIT

AFTER_COMMIT bảo đảm listener không chạy khi transaction rollback. Tuy nhiên, event trong bộ nhớ không phải hàng đợi bền vững. Nếu process dừng sau khi database commit nhưng trước khi listener thực hiện gửi, sự kiện có thể mất. Tương tự, nếu executor bị đầy hoặc ứng dụng tắt đột ngột, tác vụ chưa được xử lý có thể không còn.

Do đó, cách này phù hợp với thông báo best-effort, chẳng hạn thông báo phụ có thể được tạo lại từ dữ liệu nghiệp vụ. Với cảnh báo quan trọng, cần bảo đảm có bản ghi bền vững về việc phải gửi; hãy dùng Transactional Outbox.

## 4. Transactional Outbox: ghi ý định gửi cùng transaction

Transactional Outbox lưu một bản ghi sự kiện trong cùng database transaction với thay đổi nghiệp vụ. Nếu transaction commit, cả dữ liệu nghiệp vụ và outbox record cùng tồn tại. Nếu rollback, cả hai cùng bị hủy. Một worker riêng đọc các bản ghi chưa xử lý và gửi Slack sau đó.

~~~mermaid
flowchart TD
    A[REST request / business event] --> B[Business service]
    B --> C[Database transaction]
    C --> D[Save business data]
    C --> E[Save notification outbox row]
    D --> F[Commit]
    E --> F
    F --> G[Outbox worker]
    G --> H[Resolve installation and destination]
    H --> I[Send Slack message]
    I --> J{Delivery result}
    J -->|Success| K[Mark SENT]
    J -->|Retryable| L[Set nextAttemptAt]
    J -->|Permanent failure| M[Mark FAILED / dead letter]
~~~

Worker gửi Slack không tham gia transaction tạo đơn hàng. Vì vậy, timeout hoặc lỗi xác thực Slack không thể rollback đơn hàng đã commit. Outbox record vẫn còn để retry, điều tra hoặc chuyển sang dead-letter khi không thể tự phục hồi.

### Cấu trúc outbox tối thiểu

Một bảng outbox có thể lưu các trường:

| Trường | Ý nghĩa |
|---|---|
| id | ID duy nhất của notification event |
| event_type | Loại thông báo, ví dụ ORDER_CREATED |
| aggregate_id | ID đơn hàng, incident hoặc đối tượng nghiệp vụ |
| destination_key | Khóa đích gửi nội bộ, không phải token hoặc webhook URL |
| payload | Dữ liệu cần dựng message, đã loại bỏ bí mật không cần thiết |
| status | PENDING, PROCESSING, SENT, RETRY_WAIT, FAILED |
| attempts | Số lần thử gửi |
| next_attempt_at | Thời điểm sớm nhất được thử lại |
| created_at / sent_at | Thời điểm tạo và gửi thành công |
| last_error_code | Mã lỗi đã chuẩn hóa, không chứa credential |

Không lưu bot token hoặc Incoming Webhook URL trực tiếp trong outbox payload. Worker dùng destination_key để tra installation, channel và secret reference tại thời điểm gửi. Nếu đích gửi thay đổi, cần có quy tắc rõ ràng về việc dùng cấu hình hiện tại hay snapshot cấu hình lúc phát sinh event.

### Ghi business data và outbox trong cùng transaction

~~~java
@Service
public class PaymentService {
    private final PaymentRepository payments;
    private final NotificationOutboxRepository outbox;
    private final ObjectMapper objectMapper;

    public PaymentService(
        PaymentRepository payments,
        NotificationOutboxRepository outbox,
        ObjectMapper objectMapper
    ) {
        this.payments = payments;
        this.outbox = outbox;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public PaymentResult recordPayment(PaymentCommand command) {
        Payment payment = payments.save(Payment.from(command));

        PaymentFailedNotice notice = new PaymentFailedNotice(
            payment.getId(),
            payment.getReference(),
            payment.getFailureCode()
        );

        outbox.save(NotificationOutbox.pending(
            UUID.randomUUID(),
            "PAYMENT_FAILED",
            payment.getId(),
            "payment-operations",
            serialize(notice)
        ));

        return PaymentResult.from(payment);
    }

    private String serialize(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Cannot serialize outbox event", ex);
        }
    }
}
~~~

Nếu serialize payload thất bại, transaction nghiệp vụ rollback vì outbox event bắt buộc phải được tạo cùng thay đổi đó. Đây là lỗi tạo sự kiện nội bộ, khác với lỗi gửi Slack xảy ra sau commit. Payload nên là DTO nhỏ, có version và không chứa dữ liệu bí mật.

### Worker xử lý outbox

Worker có thể chạy bằng @Scheduled hoặc một consumer nền. Khi nhiều instance cùng chạy, phải claim bản ghi theo cách an toàn để tránh hai worker gửi cùng một outbox row. Có thể dùng optimistic locking, trạng thái PROCESSING kèm lease timeout, hoặc truy vấn database có khóa như SELECT ... FOR UPDATE SKIP LOCKED nếu database hỗ trợ.

~~~java
@Component
public class SlackOutboxWorker {
    private final OutboxClaimService claims;
    private final SlackNotificationSender sender;
    private final OutboxResultService results;

    public SlackOutboxWorker(
        OutboxClaimService claims,
        SlackNotificationSender sender,
        OutboxResultService results
    ) {
        this.claims = claims;
        this.sender = sender;
        this.results = results;
    }

    @Scheduled(fixedDelayString = "${notifications.outbox.poll-delay:1000}")
    public void poll() {
        for (NotificationOutbox item : claims.claimBatch(20)) {
            try {
                sender.send(item);
                results.markSent(item.getId());
            } catch (RetryableSlackException ex) {
                results.scheduleRetry(item.getId(), ex.retryAfter());
            } catch (PermanentSlackException ex) {
                results.markFailed(item.getId(), ex.safeCode());
            } catch (Exception ex) {
                results.scheduleRetry(item.getId(), null);
            }
        }
    }
}
~~~

Đây là khung minh họa; claimBatch, markSent và scheduleRetry cần có transaction và cơ chế khóa/lease phù hợp. Không giữ database transaction mở trong lúc gọi Slack. Claim bản ghi trong một transaction ngắn, commit trạng thái PROCESSING, thực hiện network call bên ngoài transaction, rồi ghi kết quả trong transaction khác.

## 5. Phân loại lỗi Slack để quyết định retry

Không phải mọi lỗi gửi Slack đều có thể tự hồi phục. Sender nên chuyển lỗi SDK/HTTP thành các nhóm rõ ràng để worker áp dụng chính sách phù hợp.

| Nhóm lỗi | Ví dụ | Hành động |
|---|---|---|
| Rate limit | HTTP 429, Retry-After | Đặt next_attempt_at theo thời gian Slack yêu cầu |
| Lỗi tạm thời | HTTP 5xx, lỗi kết nối, DNS hoặc timeout | Retry có giới hạn với exponential backoff và jitter |
| Credential | invalid_auth, token_revoked | Dừng retry nhanh, đánh dấu installation cần cấp quyền lại |
| Thiếu scope | missing_scope | Permanent/configuration failure cho tới khi scopes được cấp lại |
| Đích không hợp lệ | channel_not_found, not_in_channel, is_archived | Kiểm tra destination, membership và cấu hình; không retry liên tục |
| Payload không hợp lệ | invalid_blocks, invalid_arguments | Sửa dữ liệu/template; đưa vào FAILED hoặc dead-letter |
| Kết quả không xác định | Timeout sau khi Slack có thể đã nhận request | Ghi UNKNOWN và đối soát trước khi gửi lại nếu duplicate gây ảnh hưởng |

Slack Web API có thể trả HTTP 200 nhưng JSON chứa ok=false. Vì vậy, sender phải kiểm tra cả transport status và kết quả method, ví dụ response.isOk() của Java Slack SDK. Với Incoming Webhook, kiểm tra HTTP status và body theo hợp đồng webhook.

### Backoff và Retry-After

Với lỗi tạm thời, một chính sách phổ biến là exponential backoff có jitter, ví dụ tăng khoảng chờ theo số lần thử nhưng đặt giới hạn tối đa. Khi Slack trả 429, Retry-After là thời gian tối thiểu cần chờ; không gửi lại sớm hơn giá trị đó. Thêm jitter sau khoảng chờ được phép để nhiều worker không đồng loạt gọi lại.

Giới hạn số lần thử và thời gian tồn tại của outbox record. Khi vượt giới hạn, chuyển sang FAILED/dead-letter, ghi mã lỗi an toàn và tạo metric hoặc alert cho đội vận hành. Không để một notification lỗi chiếm mãi hàng đợi và chặn các notification khác.

## 6. Timeout và nguy cơ gửi trùng

Một timeout không cho biết chắc Slack đã nhận message hay chưa. Có thể request chưa tới Slack; cũng có thể Slack đã đăng message nhưng response bị mất trên đường về. Nếu worker retry ngay, người nhận có thể thấy hai thông báo giống nhau.

Outbox đảm bảo sự kiện nghiệp vụ và ý định gửi được lưu bền vững, đồng thời giúp worker quản lý retry. Nhưng outbox không tự tạo exactly-once delivery tới Slack. Network call và database commit không nằm trong cùng một transaction phân tán, nên vẫn tồn tại cửa sổ không chắc chắn.

Để giảm trùng lặp:

- Dùng một outbox event ID ổn định và unique constraint phù hợp với event nghiệp vụ để không tạo nhiều job cho cùng sự kiện.
- Đưa mã tham chiếu nghiệp vụ vào nội dung hoặc metadata message để có thể đối soát.
- Lưu trạng thái SENDING trước khi gọi Slack và ghi kết quả sau khi nhận response.
- Với timeout không rõ kết quả, đánh dấu UNKNOWN; cân nhắc đối soát lịch sử hoặc xử lý thủ công trước khi retry nếu thông báo trùng có tác động lớn.
- Không coi việc lưu SENT ở database là bằng chứng tuyệt đối Slack chỉ tạo một message nếu process có thể dừng sau khi Slack chấp nhận nhưng trước khi cập nhật outbox.

Thiết kế nên đặt mục tiêu at-least-once với nội dung có thể nhận diện trùng, hoặc có quy trình đối soát rõ ràng. Không tuyên bố exactly-once nếu không có cơ chế idempotency được hỗ trợ end-to-end.

## 7. Vì sao không chỉ dùng try/catch?

Một cách đơn giản là gọi Slack trong service rồi bắt exception:

~~~java
try {
    slackSender.send(notification);
} catch (Exception ex) {
    log.warn("Slack notification failed");
}
~~~

Cách này có thể ngăn exception truyền lên controller, nhưng không giải quyết việc theo dõi và gửi lại. Nếu không lưu event hoặc trạng thái lỗi, thông báo có thể mất mà không ai biết. Nếu log quá nhiều, lỗi Slack lặp lại có thể tạo nhiễu nhưng vẫn không khôi phục được thông báo.

Nếu dùng try/catch, tối thiểu phải:

- Chỉ bắt lỗi tại ranh giới tích hợp Slack, không nuốt exception nghiệp vụ.
- Ghi nhận event ID, destination key, loại lỗi và thời điểm.
- Tạo retry hoặc bản ghi thất bại có thể điều tra.
- Không ghi token, webhook URL, payload nhạy cảm hoặc dữ liệu khách hàng vào log.
- Giữ response nghiệp vụ dựa trên transaction đã commit, không báo thành công nếu chính nghiệp vụ thất bại.

Try/catch là kỹ thuật xử lý exception, không phải cơ chế đảm bảo delivery. Khi notification quan trọng, cần outbox hoặc một hàng đợi bền vững.

## 8. Cấu hình executor cho AFTER_COMMIT listener

Nếu chọn cách event best-effort, hãy cấu hình executor có giới hạn. Ví dụ:

~~~java
@Configuration
@EnableAsync
public class SlackAsyncConfiguration {

    @Bean(name = "slackNotificationExecutor")
    public ThreadPoolTaskExecutor slackNotificationExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("slack-notify-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.CallerRunsPolicy()
        );
        executor.initialize();
        return executor;
    }
}
~~~

Các con số chỉ là ví dụ; cần điều chỉnh theo lưu lượng, timeout và tài nguyên ứng dụng. CallerRunsPolicy có thể khiến thread phát event phải thực hiện tác vụ khi queue đầy; nếu không muốn ảnh hưởng request thread, chọn rejection policy phù hợp và ghi nhận việc từ chối tác vụ. Với notification cần bền vững, executor chỉ là thành phần thực thi worker, còn outbox là nơi lưu công việc.

## 9. Quan sát và vận hành độc lập

Theo dõi Slack delivery như một pipeline riêng. Một số metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| outbox_pending_count | Số notification đang chờ |
| outbox_oldest_pending_age | Tuổi của bản ghi chờ lâu nhất |
| slack_delivery_success_total | Số lần gửi thành công |
| slack_delivery_failure_total | Số lần gửi thất bại theo error class |
| slack_delivery_retry_total | Số lần retry |
| slack_delivery_latency | Thời gian gọi Slack |
| slack_delivery_unknown_total | Số lần có kết quả không xác định |
| slack_rate_limit_total | Số response 429 |

Log nên chứa event ID, aggregate ID, installation ID, destination key, method, attempt và error code đã chuẩn hóa. Không ghi bot token, webhook URL, signing secret, upload URL hoặc payload có dữ liệu nhạy cảm. Alert vận hành có thể phát khi backlog tăng, oldest pending age vượt ngưỡng hoặc lỗi credential kéo dài.

Tách cảnh báo về lỗi Slack khỏi chính channel đang gặp lỗi. Nếu mọi lần gửi Slack thất bại đều tạo thêm một thông báo Slack khác, hệ thống có thể tạo vòng lặp hoặc nhiễu. Dùng metric, log, hệ thống giám sát khác hoặc dead-letter dashboard để báo lỗi delivery.

## 10. Kiểm thử để bảo đảm lỗi Slack không làm sai kết quả nghiệp vụ

Kiểm thử cần chứng minh cả hai phía: transaction nghiệp vụ được quyết định đúng và notification được theo dõi độc lập.

1. **Slack thành công:** transaction nghiệp vụ commit; outbox record được xử lý thành SENT.
2. **Slack trả lỗi:** nghiệp vụ vẫn commit; outbox được retry hoặc chuyển FAILED theo loại lỗi.
3. **Transaction rollback:** cả dữ liệu nghiệp vụ và outbox record cùng rollback; không gửi thông báo thành công giả.
4. **AFTER_COMMIT listener:** listener không chạy khi transaction rollback.
5. **Process restart:** outbox PENDING/RETRY_WAIT còn trong database và worker tiếp tục xử lý sau khi ứng dụng khởi động lại.
6. **Rate limit:** HTTP 429 tôn trọng Retry-After và không làm worker gửi dồn dập.
7. **Permanent failure:** missing_scope hoặc channel_not_found không retry vô hạn.
8. **Timeout:** kết quả UNKNOWN được ghi nhận và xử lý theo chính sách đối soát.
9. **Concurrency:** nhiều worker không claim cùng một outbox row trong cùng thời điểm.
10. **Duplicate event:** unique key/idempotency ở phía ứng dụng ngăn tạo nhiều outbox record cho cùng event.
11. **Log redaction:** token, webhook URL và dữ liệu nhạy cảm không xuất hiện trong log.
12. **API contract:** Web API response kiểm tra ok; Incoming Webhook kiểm tra HTTP status/body.

Ví dụ test quan trọng cho Transactional Outbox là giả lập sender ném lỗi sau khi transaction đã tạo đơn hàng và outbox. Sau khi service hoàn tất, đọc database để xác nhận đơn hàng vẫn tồn tại và outbox chưa bị mất. Một test riêng cho rollback cần xác nhận cả hai bản ghi không được commit.

## 11. Chọn cơ chế theo mức độ quan trọng của thông báo

| Nhu cầu | Cơ chế phù hợp | Đánh đổi |
|---|---|---|
| Thông báo phụ, có thể mất nếu process dừng | AFTER_COMMIT event và async executor | Dễ triển khai; không bền vững nếu process dừng trước khi listener chạy |
| Thông báo quan trọng cần retry sau restart | Transactional Outbox | Cần bảng, worker, claim, retry và vận hành backlog |
| Hệ thống đã có message broker bền vững | Outbox publisher tới broker, consumer gửi Slack | Thêm broker nhưng tách tải và mở rộng consumer tốt hơn |
| Thông báo có thể tạo lại từ dữ liệu hiện có | Job định kỳ đối soát hoặc rebuild | Phù hợp khi có nguồn dữ liệu chuẩn và chấp nhận độ trễ |

Không phải mọi thông báo đều cần cùng một mức bảo đảm. Chọn chính sách theo tác động nếu thông báo bị mất hoặc bị trùng. Cảnh báo sự cố quan trọng và thông báo phục vụ audit thường cần outbox hoặc hàng đợi bền vững; một tin nhắn tiện ích có thể dùng AFTER_COMMIT.

## 12. Checklist thiết kế

- Transaction nghiệp vụ không gọi Slack trực tiếp trong lúc đang giữ transaction.
- Kết quả nghiệp vụ không bị đổi thành FAILED chỉ vì Slack không nhận message.
- Trạng thái business và trạng thái delivery được lưu riêng.
- Chọn AFTER_COMMIT cho best-effort hoặc Transactional Outbox cho delivery cần bền vững.
- Outbox record được ghi cùng transaction database với dữ liệu nghiệp vụ.
- Worker claim record trong transaction ngắn, gọi Slack ngoài transaction và ghi kết quả trong transaction riêng.
- Chọn installation, token và destination theo đúng workspace.
- Kiểm tra Web API response ok hoặc HTTP/body của Incoming Webhook.
- Phân loại lỗi permanent/retryable; tôn trọng Retry-After và dùng backoff có jitter.
- Có giới hạn attempts, dead-letter, backlog metric và quy trình đối soát UNKNOWN.
- Có khóa chống tạo trùng outbox event; không tuyên bố exactly-once delivery nếu chưa có cơ chế end-to-end.
- Log có correlation ID và mã lỗi an toàn, không chứa credential.

Tách lỗi Slack khỏi giao dịch nghiệp vụ giúp hệ thống giữ đúng kết quả đã commit ngay cả khi dịch vụ thông báo gặp sự cố. AFTER_COMMIT phù hợp với thông báo best-effort; Transactional Outbox phù hợp khi cần lưu bền vững ý định gửi và tiếp tục retry sau restart. Dù chọn cách nào, ứng dụng vẫn phải quan sát trạng thái delivery, phân loại lỗi và tránh gửi trùng để cảnh báo đến đúng nhóm mà không ảnh hưởng luồng nghiệp vụ chính.
