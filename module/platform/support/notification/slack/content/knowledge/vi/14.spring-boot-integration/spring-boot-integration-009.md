# Sự kiện sau commit và giới hạn khi ứng dụng lỗi trước lúc gửi

Ứng dụng Java/Spring thường cập nhật dữ liệu nghiệp vụ trong một transaction rồi gửi thông báo Slack để báo kết quả. Nếu gọi Slack trước khi transaction commit, người nhận có thể nhận cảnh báo cho một thay đổi cuối cùng bị rollback. Nếu chỉ đợi transaction commit rồi mới gửi, ứng dụng vẫn có thể gặp sự cố sau commit nhưng trước khi request tới Slack; dữ liệu đã được lưu nhưng thông báo bị mất.

Với `SUPPORT_NOTIFICATION_SLACK`, cần phân biệt hai mục tiêu: gửi sau commit để tránh thông báo sai và lưu bền vững ý định gửi để có thể phục hồi khi process dừng. `@TransactionalEventListener(phase = AFTER_COMMIT)` giải quyết thứ tự trong vòng đời transaction. Transactional outbox giải quyết khoảng trống giữa commit database và việc gửi tới Slack.

## 1. Vì sao không gửi Slack bên trong transaction nghiệp vụ?

Giả sử service xử lý một giao dịch thanh toán:

1. Đọc và cập nhật bản ghi thanh toán.
2. Gửi thông báo `Thanh toán thất bại` tới Slack.
3. Transaction gặp lỗi khi ghi dữ liệu và rollback.

Slack đã nhận cảnh báo trong khi database không lưu kết quả tương ứng. Người trực có thể bắt đầu điều tra một sự cố nghiệp vụ chưa thực sự được commit. Ngoài ra, gọi HTTP trong transaction giữ connection và lock lâu hơn, làm tăng thời gian transaction, nguy cơ timeout và tải lên connection pool.

Vì vậy, không nên thực hiện lời gọi mạng tới Slack bên trong transaction ghi dữ liệu nghiệp vụ. Hãy xác định rõ thời điểm commit thành công trước khi phát thông báo. Tuy nhiên, chỉ chuyển lời gọi sang sau commit vẫn chưa bảo đảm không mất thông báo; cần xem xét failure window ở phần tiếp theo.

## 2. Khoảng trống giữa commit và gửi

Giả sử ứng dụng dùng callback sau commit:

1. Database commit thay đổi nghiệp vụ thành công.
2. Spring gọi listener sau commit.
3. Process bị kill, máy chủ mất điện hoặc container restart trước khi listener gửi request Slack.

Kết quả: nghiệp vụ đã được lưu, nhưng Slack không nhận được thông báo. Database và Slack là hai hệ thống độc lập; transaction của database không thể rollback hoặc tự khôi phục một HTTP request chưa gửi.

```mermaid
sequenceDiagram
    participant A as Spring service
    participant DB as Database
    participant L as AFTER_COMMIT listener
    participant S as Slack
    A->>DB: Ghi thay đổi nghiệp vụ
    DB-->>A: COMMIT thành công
    A->>L: Chạy callback sau commit
    Note over A,L: Process có thể dừng tại đây
    L->>S: Gửi Slack message
    S-->>L: Response
```

`AFTER_COMMIT` bảo đảm listener chỉ được chạy sau khi transaction commit thành công khi có transaction đang hoạt động và listener được đăng ký đúng cách. Nó không biến callback trong bộ nhớ thành một hàng đợi bền vững. Nếu process dừng trước khi callback thực hiện xong, không có bản ghi bền vững nào tự động nhắc hệ thống gửi lại.

## 3. Dùng `@TransactionalEventListener` khi cần chạy sau commit

Spring cung cấp `@TransactionalEventListener` để gắn listener với một transaction phase. Các phase thường gặp:

| Phase | Thời điểm chạy | Trường hợp sử dụng |
| --- | --- | --- |
| `BEFORE_COMMIT` | Trước khi transaction commit | Kiểm tra hoặc chuẩn bị công việc cần hoàn tất trước commit; không dùng để gửi thông báo ra ngoài như thể commit đã chắc chắn |
| `AFTER_COMMIT` | Sau khi commit thành công | Phát tín hiệu hoặc thực hiện tác vụ phụ chỉ nên xảy ra khi dữ liệu đã commit |
| `AFTER_ROLLBACK` | Sau khi rollback | Ghi nhận hoặc xử lý hậu quả của transaction thất bại |
| `AFTER_COMPLETION` | Sau khi transaction kết thúc, dù commit hay rollback | Dọn dẹp tài nguyên hoặc xử lý không phụ thuộc kết quả commit |

Ví dụ khai báo event:

```java
public record PaymentFailedEvent(
    String eventId,
    String paymentReference,
    String reason,
    String channelId
) {}
```

Service publish event trong transaction:

```java
@Service
public class PaymentService {
    private final ApplicationEventPublisher events;
    private final PaymentRepository payments;

    public PaymentService(
        ApplicationEventPublisher events,
        PaymentRepository payments
    ) {
        this.events = events;
        this.payments = payments;
    }

    @Transactional
    public void markFailed(String paymentId, String reason) {
        Payment payment = payments.findById(paymentId).orElseThrow();
        payment.markFailed(reason);

        events.publishEvent(new PaymentFailedEvent(
            payment.getEventId(),
            payment.getSafeReference(),
            reason,
            "C_PAYMENTS_ALERTS"
        ));
    }
}
```

Listener gửi sau commit:

```java
@Component
public class PaymentSlackListener {
    private final NotificationSender sender;

    public PaymentSlackListener(NotificationSender sender) {
        this.sender = sender;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onPaymentFailed(PaymentFailedEvent event) {
        sender.send(new NotificationMessage(
            event.eventId(),
            event.channelId(),
            "Thanh toán thất bại: " + event.paymentReference()
                + ". Nguyên nhân: " + event.reason()
        ));
    }
}
```

Ví dụ trên minh họa callback sau commit cho thông báo best-effort. `channelId` thực tế nên đến từ route resolver và được xác thực theo môi trường/sự kiện. Không đưa dữ liệu thẻ, thông tin cá nhân hoặc bí mật vào event và message Slack.

### Các điều kiện cần nhớ

- `@TransactionalEventListener` mặc định chỉ gắn listener với transaction đang hoạt động. Nếu event được publish ngoài transaction, listener không chạy theo mặc định.
- `fallbackExecution = true` cho phép listener chạy khi không có transaction. Khi bật tùy chọn này, không thể giả định event đã đi qua một commit nghiệp vụ.
- `AFTER_COMMIT` chỉ chạy sau commit thành công; nếu transaction rollback thì listener không chạy.
- Nếu listener gọi Slack đồng bộ, thời gian gửi có thể làm chậm luồng hoàn tất transaction của request dù database đã commit.
- Lỗi trong listener sau commit không thể rollback dữ liệu đã commit. Cần xử lý lỗi gửi riêng, tránh làm người gọi hiểu nhầm rằng nghiệp vụ chưa được lưu.

Một lưu ý khác: ngay sau commit, Spring có thể vẫn giữ các resource transaction như connection ở trạng thái đồng bộ hóa cho tới khi hoàn tất callback. Nếu listener cần ghi thêm trạng thái gửi hoặc log vào database, không nên mặc định thao tác đó sẽ được commit cùng transaction vừa kết thúc. Hãy dùng một service riêng với `@Transactional(propagation = Propagation.REQUIRES_NEW)` cho bản ghi mới, hoặc tốt hơn là dùng outbox được ghi từ transaction nghiệp vụ ban đầu. Không đặt thao tác database quan trọng vào listener sau commit mà không xác định rõ transaction boundary.

## 4. Hạn chế của listener đồng bộ và `@Async`

Spring application event mặc định được xử lý đồng bộ trong cùng luồng publish, trừ khi cấu hình executor hoặc listener bất đồng bộ. Với `AFTER_COMMIT`, listener đồng bộ được gọi khi transaction đã commit. Nếu gọi Slack trực tiếp, request nghiệp vụ có thể phải chờ mạng Slack phản hồi.

Có thể dùng `@Async` để chuyển việc gửi sang executor:

```java
@EnableAsync
@Configuration
class AsyncConfiguration {}

@Component
public class AsyncPaymentSlackListener {
    private final NotificationSender sender;

    public AsyncPaymentSlackListener(NotificationSender sender) {
        this.sender = sender;
    }

    @Async("notificationExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onPaymentFailed(PaymentFailedEvent event) {
        sender.send(new NotificationMessage(
            event.eventId(), event.channelId(),
            "Thanh toán thất bại: " + event.paymentReference()
        ));
    }
}
```

Executor cần được cấu hình với giới hạn thread, queue capacity, chính sách từ chối và giám sát phù hợp. `@Async` giảm thời gian chờ của luồng nghiệp vụ, nhưng task nằm trong queue của process. Nếu process dừng trước khi executor chạy xong, task trong bộ nhớ có thể mất. Vì vậy, `@Async` không phải cơ chế bảo đảm giao nhận bền vững.

Ngoài ra, exception phát sinh trong phương thức `@Async` không được ném ngược về caller như lời gọi đồng bộ thông thường. Cần cấu hình xử lý exception cho async task, ghi nhận trạng thái thất bại và có cơ chế retry. Nếu không có lưu trữ bền vững, retry chỉ tồn tại trong vòng đời process.

## 5. Transactional outbox giải quyết failure window

Transactional outbox lưu ý định gửi thông báo trong cùng transaction database với thay đổi nghiệp vụ. Sau khi transaction commit, một worker riêng đọc outbox và gửi tới Slack.

Hai ghi nhận được commit cùng nhau:

- Bản ghi nghiệp vụ được cập nhật.
- Một outbox record mô tả thông báo cần gửi được tạo.

Nếu transaction rollback, cả thay đổi nghiệp vụ và outbox record đều rollback. Nếu transaction commit rồi process dừng, outbox record vẫn nằm trong database; worker có thể gửi sau khi ứng dụng khởi động lại.

```mermaid
flowchart TD
    A[Business service] --> B[Database transaction]
    B --> C[Update business data]
    B --> D[Insert outbox event]
    C --> E{Commit?}
    D --> E
    E -->|Rollback| F[Không có thay đổi và outbox]
    E -->|Commit| G[Outbox row bền vững]
    G --> H[Dispatcher / worker]
    H --> I[Slack Web API]
    I --> J[Mark delivered hoặc schedule retry]
```

Outbox thu hẹp khoảng trống giữa commit và gửi vì sự kiện cần gửi được lưu cùng transaction. Nó không khiến database và Slack tham gia một distributed transaction; worker vẫn phải xử lý retry và kết quả chưa xác định.

## 6. Tạo outbox record trong cùng transaction

Ví dụ schema PostgreSQL đơn giản:

```sql
CREATE TABLE notification_outbox (
    id UUID PRIMARY KEY,
    event_type VARCHAR(120) NOT NULL,
    aggregate_id VARCHAR(120) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    attempts INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    locked_by VARCHAR(120),
    locked_until TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sent_at TIMESTAMPTZ,
    last_error TEXT
);

CREATE INDEX idx_notification_outbox_ready
    ON notification_outbox (status, next_attempt_at, created_at);
```

Payload nên là snapshot tối thiểu đủ để tạo message, chẳng hạn event ID, loại sự kiện, service, environment, severity, channel route key và mã tham chiếu an toàn. Không lưu bot token, webhook URL hoặc dữ liệu thanh toán nhạy cảm trong outbox.

Trong service nghiệp vụ, ghi outbox bằng cùng transaction manager/database:

```java
@Service
public class PaymentService {
    private final PaymentRepository payments;
    private final NotificationOutboxRepository outbox;

    @Transactional
    public void markFailed(String paymentId, String reason) {
        Payment payment = payments.findById(paymentId).orElseThrow();
        payment.markFailed(reason);

        var event = new PaymentFailedNotification(
            UUID.randomUUID().toString(),
            payment.getId(),
            payment.getSafeReference(),
            reason
        );

        outbox.save(NotificationOutbox.pending(
            UUID.fromString(event.eventId()),
            "PAYMENT_FAILED",
            payment.getId(),
            serialize(event)
        ));
    }
}
```

`serialize` ở ví dụ đại diện cho việc chuyển DTO sang JSON và xử lý lỗi serialization. Nên tạo event ID ổn định từ nghiệp vụ hoặc UUID mới cho event cụ thể, đồng thời bảo đảm retry luôn dùng cùng event ID. `PaymentRepository` và `NotificationOutboxRepository` phải tham gia cùng transaction manager; nếu ghi ở hai database khác nhau thì không còn bảo đảm atomic như ví dụ.

Không nên đợi tới `AFTER_COMMIT` mới insert outbox record. Khi đó, thay đổi nghiệp vụ đã commit trước; process có thể dừng trước khi ghi outbox và failure window vẫn còn. Hãy insert outbox trong chính transaction nghiệp vụ.

## 7. Worker đọc outbox và gửi Slack

Dispatcher định kỳ hoặc consumer riêng có thể lấy các record đến hạn, claim chúng, commit quyền xử lý rồi gọi Slack bên ngoài transaction. Không giữ row lock và database transaction mở trong suốt HTTP request.

Với PostgreSQL, một cách claim batch là dùng `FOR UPDATE SKIP LOCKED` trong transaction ngắn:

```sql
WITH candidates AS (
    SELECT id
    FROM notification_outbox
    WHERE (
        status IN ('PENDING', 'RETRY_WAIT')
        AND next_attempt_at <= CURRENT_TIMESTAMP
    ) OR (
        status = 'SENDING'
        AND locked_until < CURRENT_TIMESTAMP
    )
    ORDER BY created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 50
)
UPDATE notification_outbox AS o
SET status = 'SENDING',
    attempts = attempts + 1,
    locked_by = :worker_id,
    locked_until = CURRENT_TIMESTAMP + INTERVAL '60 seconds'
FROM candidates
WHERE o.id = candidates.id
RETURNING o.*;
```

Sau khi claim transaction commit, worker gửi từng message bằng Slack adapter. Khi Slack trả thành công (`ok: true` với Web API), worker cập nhật `status = 'SENT'`, `sent_at`, xóa lease và lưu channel/message timestamp nếu cần. Nếu lỗi tạm thời, chuyển sang `RETRY_WAIT`, tính `next_attempt_at` và ghi mã lỗi đã loại bỏ dữ liệu nhạy cảm. Lỗi không thể phục hồi sau số lần thử hoặc lỗi cấu hình cần chuyển sang `DEAD`/dead-letter để người vận hành xử lý.

`locked_until` là lease để worker khác có thể tiếp quản nếu worker hiện tại chết. Thời hạn lease cần dài hơn thời gian gửi bình thường và có thể gia hạn khi xử lý batch. Nếu một request kéo dài quá lease và worker khác claim cùng record, có thể xảy ra gửi trùng; thiết kế cần giới hạn thời gian HTTP, gia hạn lease hoặc kiểm tra ownership trước khi ghi kết quả.

## 8. Retry, timeout và khả năng gửi trùng

Outbox giúp không mất ý định gửi, nhưng không thể bảo đảm exactly-once delivery giữa database và Slack. Xem tình huống:

1. Worker gửi `chat.postMessage`.
2. Slack tạo message thành công.
3. Response bị mất hoặc worker chết trước khi cập nhật outbox thành `SENT`.
4. Lease hết hạn; worker khác gửi lại cùng event.

Slack có thể nhận hai message vì lần gửi đầu đã thành công nhưng database chưa biết. Đây là đặc tính thường gặp của tích hợp qua HTTP khi kết quả bị mất giữa hai hệ thống. Outbox thường cung cấp mô hình **at-least-once attempt**; ứng dụng phải chấp nhận hoặc giảm thiểu duplicate.

Các biện pháp giảm trùng:

- Dùng event ID ổn định và đưa mã tham chiếu ngắn vào message để người vận hành nhận biết các lần gửi cùng sự kiện.
- Lưu lịch sử attempt, response, channel và `ts` khi nhận được.
- Với các thao tác cập nhật cùng một message gốc (`chat.update`), tạo snapshot có version và retry snapshot mới nhất; tránh gửi trạng thái cũ.
- Không tự khẳng định Slack Web API đã deduplicate request chỉ vì ứng dụng gửi cùng event ID; cần dùng cơ chế idempotency mà API thực sự hỗ trợ nếu có.
- Với timeout, đánh dấu kết quả chưa xác định hoặc giữ attempt để đối soát trước khi retry theo chính sách nghiệp vụ.

Phân loại lỗi để quyết định retry:

| Kết quả | Xử lý |
| --- | --- |
| Slack trả `ok: true` | Đánh dấu `SENT` và lưu `channel`/`ts` |
| HTTP 429 | Đọc `Retry-After`, lên lịch retry sau thời gian được yêu cầu |
| HTTP 5xx hoặc lỗi mạng tạm thời | Backoff có giới hạn và jitter; xét khả năng lần gửi trước đã được Slack xử lý |
| Timeout hoặc connection reset | Kết quả chưa xác định; cân nhắc duplicate trước khi gửi lại |
| `missing_scope`, `invalid_auth`, `channel_not_found` | Lỗi cấu hình/quyền; không retry liên tục, chuyển cảnh báo vận hành |
| Payload không hợp lệ | Đánh dấu lỗi không thể tự phục hồi cho đến khi sửa payload |

## 9. Dùng `AFTER_COMMIT` cùng outbox như thế nào?

Transactional outbox không bắt buộc phải dùng `@TransactionalEventListener`. Worker có thể poll database theo lịch. Nếu muốn giảm độ trễ, ứng dụng có thể phát một Spring event sau commit để đánh thức dispatcher, nhưng outbox vẫn là nguồn bền vững:

1. Ghi business data và outbox row trong cùng transaction.
2. Sau commit, phát tín hiệu trong process để dispatcher kiểm tra outbox sớm hơn.
3. Nếu tín hiệu bị mất do process dừng, polling định kỳ vẫn tìm thấy row chưa gửi.
4. Dispatcher claim record, gửi Slack và cập nhật kết quả.

Tín hiệu sau commit chỉ là tối ưu độ trễ; không phải nguồn dữ liệu duy nhất. Ví dụ, một listener có thể chỉ gọi `outboxWakeup.signal()` để đánh thức worker, còn worker vẫn đọc record từ database. Nếu không có wakeup, scheduled polling vẫn tiếp tục hoạt động.

Không đặt toàn bộ payload duy nhất trong event Spring trong bộ nhớ rồi trông chờ `@Async` xử lý. Hãy lưu payload outbox trước khi commit để bảo đảm worker có thể khôi phục sau restart.

## 10. Tách trạng thái nghiệp vụ và trạng thái thông báo

Việc gửi Slack thất bại không làm thay đổi kết quả nghiệp vụ đã commit. Cần theo dõi hai vòng đời riêng:

| Vòng đời nghiệp vụ | Vòng đời thông báo |
| --- | --- |
| `PAYMENT_FAILED` | `PENDING` |
| `DEPLOYMENT_SUCCEEDED` | `SENDING` |
| `ORDER_CANCELLED` | `SENT` hoặc `RETRY_WAIT` |
| Kết quả nghiệp vụ đã hoàn tất | `DEAD` nếu gửi không thể phục hồi |

Không rollback thanh toán hoặc triển khai chỉ vì Slack không phản hồi. Thay vào đó, giữ outbox record và hiển thị lỗi thông báo trong dashboard vận hành. Nếu cảnh báo là bắt buộc theo quy trình, có thể có kênh dự phòng hoặc escalation độc lập; không nên biến Slack thành điều kiện commit của nghiệp vụ.

## 11. Kiểm thử failure window

Kiểm thử quan trọng nhất là chứng minh thông báo vẫn được xử lý sau khi transaction commit, kể cả khi process dừng trước khi worker gửi.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Transaction nghiệp vụ commit | Business row và outbox row cùng tồn tại |
| Transaction rollback | Không có business update và không có outbox event |
| Process dừng ngay sau commit | Outbox row vẫn còn sau restart và worker có thể gửi |
| Listener `AFTER_COMMIT` chạy sau rollback | Listener không được gọi |
| Event được publish ngoài transaction với mặc định listener | Listener không chạy nếu không có transaction |
| Worker chết sau khi claim | Lease hết hạn, worker khác có thể tiếp quản |
| Slack trả `ok: true`, worker ghi `SENT` | Outbox được đánh dấu gửi thành công |
| Slack nhận message nhưng response mất | Hệ thống ghi nhận khả năng duplicate và xử lý theo chính sách |
| Slack trả 429 | Tôn trọng `Retry-After`, không retry sớm |
| Slack thiếu scope hoặc channel sai | Chuyển lỗi cấu hình sang dead-letter/điều tra |
| Hai worker cùng lấy batch | Không claim cùng một record đồng thời khi lease còn hiệu lực |

Trong kiểm thử tích hợp, dùng database thật hoặc Testcontainers để xác minh transaction và locking; mock Slack Web API để mô phỏng response, timeout và 429. Thêm một test restart/khôi phục dispatcher: tạo outbox row, dừng worker trước khi gửi, khởi động worker lại và xác nhận row được xử lý. Không chỉ test listener được gọi trong một process còn sống.

## 12. Theo dõi hàng đợi và vận hành

Outbox là một phần của hệ thống vận hành nên cần được quan sát:

- Số lượng record `PENDING`, `RETRY_WAIT`, `SENDING` và `DEAD`.
- Tuổi của record chưa gửi lâu nhất (oldest pending age).
- Số lần thử trung bình và số record vượt ngưỡng retry.
- Tỷ lệ Slack API trả `429`, `5xx`, lỗi quyền hoặc channel.
- Thời gian từ lúc transaction commit tới lúc Slack chấp nhận message.
- Số lease hết hạn và số record được worker khác tiếp quản.

Đặt cảnh báo khi backlog tăng bất thường hoặc oldest pending age vượt SLA. Có quy trình replay record dead-letter sau khi sửa cấu hình, nhưng cần giữ event ID và lịch sử attempt. Dọn dẹp record đã gửi theo chính sách retention và audit; không xóa record chưa xử lý hoặc record đang được lease.

Payload outbox có thể chứa dữ liệu nghiệp vụ. Chỉ lưu các trường tối thiểu, mã hóa hoặc giới hạn quyền truy cập theo yêu cầu bảo mật, đặt thời hạn lưu phù hợp và không lưu credential Slack. Nếu cần lưu nội dung message đã render, hãy loại bỏ dữ liệu cá nhân và bí mật trước khi ghi.

## 13. Nguyên tắc áp dụng

- Không gọi Slack trong transaction nghiệp vụ.
- Dùng `@TransactionalEventListener(AFTER_COMMIT)` cho callback sau commit khi chấp nhận mô hình best-effort và giới hạn của event trong bộ nhớ.
- Không xem `@Async` là hàng đợi bền vững; task có thể mất khi process dừng.
- Với thông báo cần phục hồi sau restart, ghi outbox row trong cùng transaction với thay đổi nghiệp vụ.
- Worker claim outbox bằng lease/locking, gọi Slack ngoài transaction database và cập nhật kết quả sau đó.
- Xử lý retry theo loại lỗi, tôn trọng `Retry-After` và đưa lỗi cấu hình vào dead-letter.
- Thiết kế theo at-least-once; kiểm soát duplicate bằng event ID, lịch sử attempt và chính sách đối soát.
- Theo dõi riêng trạng thái nghiệp vụ và trạng thái gửi Slack.
- Giám sát backlog, tuổi thông báo chờ gửi, retry và lỗi cuối.

`AFTER_COMMIT` giúp thông báo chỉ phát sinh sau khi dữ liệu nghiệp vụ đã commit. Transactional outbox bổ sung phần còn thiếu: lưu bền vững ý định gửi trong cùng transaction để worker có thể tiếp tục sau khi process lỗi. Kết hợp hai cơ chế đúng vai trò giúp hệ thống Java/Spring giảm thông báo sai, tránh mất cảnh báo trong failure window và vận hành retry có kiểm soát.
