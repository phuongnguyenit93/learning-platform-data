# Phân biệt gửi ít nhất một lần với bảo đảm không có thông báo lặp

Khi ứng dụng Java/Spring gửi cảnh báo tới Slack, việc retry giúp thông báo có cơ hội đến nơi sau lỗi mạng hoặc rate limit. Tuy nhiên, retry cũng có thể tạo ra nhiều message giống nhau nếu Slack đã nhận lần gửi trước nhưng ứng dụng không nhận được response. Vì vậy, “gửi ít nhất một lần” và “không có thông báo lặp” là hai mục tiêu khác nhau.

Với SUPPORT_NOTIFICATION_SLACK, cần phân biệt bảo đảm xử lý sự kiện trong database với bảo đảm tạo message trên Slack. Transactional Outbox và unique key có thể ngăn ứng dụng tạo nhiều ý định gửi cho cùng một sự kiện; chúng không tự bảo đảm Slack chỉ hiển thị một message. Khi kết quả của lời gọi Slack không xác định, hệ thống phải chọn giữa nguy cơ mất thông báo và nguy cơ gửi trùng, hoặc dùng cơ chế đối soát để giảm rủi ro.

## 1. Bốn khái niệm cần phân biệt

### At-most-once: gửi tối đa một lần

At-most-once nghĩa là ứng dụng không tự gửi lại một notification sau lần thử đầu tiên. Cách này giảm nguy cơ duplicate do retry, nhưng thông báo có thể bị mất nếu request không tới Slack hoặc process dừng trước khi gửi xong.

Ví dụ, worker đánh dấu một delivery là đã thử trước khi gọi Slack, sau đó không retry kể cả khi timeout. Nếu worker chết ngay sau khi ghi trạng thái mà trước khi request được gửi, không có message nào xuất hiện. Nếu Slack đã nhận message nhưng response bị mất, ứng dụng cũng không gửi lại nên không tạo duplicate từ lần retry.

At-most-once phù hợp khi thông báo chỉ mang tính tiện ích, có thể bỏ lỡ và việc nhận nhiều lần gây tác hại lớn. Trạng thái nên tên là ATTEMPTED hoặc NO_RETRY, không được ghi SENT khi chưa nhận được xác nhận thành công.

### At-least-once: gửi ít nhất một lần

At-least-once nghĩa là ứng dụng giữ ý định gửi bền vững và tiếp tục thử lại các lần gửi chưa được xác nhận cho tới khi thành công hoặc vượt chính sách retry. Cách này giảm khả năng mất thông báo do lỗi tạm thời, nhưng có thể tạo duplicate.

Ví dụ, Slack đã tạo message nhưng response bị mất trên đường về. Worker chỉ nhìn thấy timeout nên retry. Slack có thể tạo message thứ hai vì hai request là hai lần gửi riêng biệt. Worker không thể biết chắc lần đầu đã được xử lý nếu không có response hoặc cơ chế đối soát đáng tin cậy.

At-least-once thường phù hợp với cảnh báo quan trọng, miễn là nội dung có thể nhận diện trùng và người nhận biết cách xử lý. Đây là mục tiêu phổ biến của Outbox worker: lưu ý định gửi, retry lỗi tạm thời, ghi nhận kết quả và đưa lỗi cuối cùng vào dead-letter.

### Exactly-once: đúng một lần

Exactly-once delivery nghĩa là một sự kiện nghiệp vụ tạo ra đúng một message hiển thị trên Slack, bất kể process restart, timeout, retry hay response bị mất. Đây là bảo đảm mạnh hơn nhiều so với việc chỉ xử lý một event một lần trong database.

Database transaction của ứng dụng và thao tác tạo message trên Slack không nằm trong cùng một transaction phân tán. Nếu Slack đã tạo message nhưng ứng dụng chết trước khi ghi SENT, database không biết chắc message đã tồn tại. Khi worker chạy lại, nó phải quyết định gửi lại hay bỏ qua; cả hai lựa chọn đều có thể sai nếu không có cơ chế idempotency/đối soát phía nhận.

Không nên tuyên bố exactly-once chỉ vì có Outbox, unique constraint hoặc khóa worker. Chỉ có thể đưa ra bảo đảm này nếu API nhận có hợp đồng idempotency phù hợp, khóa được gửi lại ổn định và phạm vi deduplication được API bảo đảm. Nếu method Slack đang dùng không cung cấp hợp đồng như vậy, hãy mô tả chính xác hệ thống là at-least-once với khả năng duplicate, hoặc at-most-once với khả năng mất.

### Effectively-once: gần như một lần trong phạm vi đã định nghĩa

Effectively-once là cách mô tả một thiết kế kết hợp idempotency, deduplication và đối soát để người nhận thường chỉ thấy một kết quả logic. Nó hữu ích trong thực tế, nhưng không đồng nghĩa với exactly-once tuyệt đối.

Ví dụ, ứng dụng dùng event ID ổn định để chỉ tạo một outbox row, worker claim có khóa để tránh gửi đồng thời, và message có mã tham chiếu để đối soát khi timeout. Cách này giảm duplicate đáng kể. Tuy nhiên, nếu Slack đã chấp nhận message và process dừng trước khi lưu kết quả, vẫn cần biết cách đối soát hoặc chấp nhận một mức rủi ro còn lại.

| Semantics | Retry sau lỗi không rõ kết quả | Nguy cơ mất | Nguy cơ duplicate |
|---|---|---|---|
| At-most-once | Không retry | Cao hơn | Thấp hơn do retry |
| At-least-once | Có retry theo chính sách | Thấp hơn khi lỗi tạm thời được phục hồi | Có |
| Exactly-once | Chỉ an toàn khi đầu nhận hỗ trợ idempotency đúng hợp đồng | Không mất và không lặp trong phạm vi bảo đảm | Không, nếu hợp đồng được đáp ứng |
| Effectively-once | Retry kết hợp dedupe/đối soát | Thấp | Được giảm, nhưng không nhất thiết bằng 0 |

## 2. Vì sao timeout tạo ra kết quả không xác định?

Một lời gọi gửi Slack có ít nhất hai phía: ứng dụng gửi request và Slack xử lý request. Khi ứng dụng nhận response thành công, nó có thể lưu kết quả SENT. Nhưng nếu connection bị timeout, có nhiều khả năng:

1. Request chưa tới Slack.
2. Request đã tới Slack nhưng Slack chưa xử lý xong.
3. Slack đã tạo message nhưng response chưa được gửi về.
4. Slack đã tạo message, response đã được gửi nhưng bị mất trên đường truyền.

Ở phía ứng dụng, các trường hợp này có thể cùng biểu hiện thành timeout. Retry sẽ giúp phục hồi trường hợp 1, nhưng có thể tạo duplicate ở trường hợp 3 hoặc 4. Không retry sẽ tránh duplicate trong một số trường hợp nhưng có thể làm mất thông báo ở trường hợp 1.

~~~mermaid
sequenceDiagram
    participant W as Outbox worker
    participant S as Slack API
    W->>S: chat.postMessage
    S->>S: Tạo message
    S--xW: Response bị mất / timeout
    Note over W: Worker chỉ biết kết quả UNKNOWN
    W->>S: Retry chat.postMessage
    S->>S: Có thể tạo message thứ hai
    S-->>W: ok=true, ts mới
~~~

Vì thế, timeout không đồng nghĩa với gửi thất bại. Cần một trạng thái riêng như UNKNOWN để phân biệt “Slack đã xác nhận thành công”, “Slack từ chối rõ ràng” và “ứng dụng không biết Slack đã xử lý hay chưa”.

## 3. Transactional Outbox bảo đảm điều gì?

Transactional Outbox ghi dữ liệu nghiệp vụ và ý định gửi notification trong cùng database transaction. Nếu transaction commit, outbox row tồn tại; nếu rollback, cả dữ liệu nghiệp vụ và outbox row đều rollback.

Outbox giải quyết vấn đề mất sự kiện giữa database commit và việc đưa event vào một hàng đợi riêng. Nó giúp worker có thể tiếp tục xử lý sau khi ứng dụng restart. Outbox không gộp transaction database với thao tác Slack, nên không tự bảo đảm exactly-once delivery.

~~~mermaid
flowchart TD
    A[Business transaction] --> B[Save domain data]
    A --> C[Insert outbox event]
    B --> D[Commit database]
    C --> D
    D --> E[Worker claims event]
    E --> F[Call Slack]
    F --> G{Response}
    G -->|Confirmed success| H[Mark SENT]
    G -->|Definite permanent failure| I[Mark FAILED]
    G -->|Retryable rejection| J[Schedule retry]
    G -->|Timeout / ambiguous| K[Mark UNKNOWN and reconcile]
~~~

Một worker thường thực hiện:

1. Claim một nhóm outbox row trong transaction ngắn.
2. Chuyển trạng thái sang PROCESSING, lưu lease/worker ID và commit.
3. Gọi Slack bên ngoài database transaction.
4. Nếu Slack xác nhận thành công, ghi SENT và lưu message reference nếu response có.
5. Nếu lỗi retryable, ghi RETRY_WAIT cùng next_attempt_at.
6. Nếu lỗi permanent, ghi FAILED hoặc chuyển dead-letter.
7. Nếu timeout hoặc mất kết nối không xác định được kết quả, ghi UNKNOWN để đối soát theo chính sách.

Không giữ database lock trong suốt network call. Worker cần lease timeout đủ dài hơn thời gian gọi Slack và cơ chế fencing/ownership để worker khác không claim lại một job đang được xử lý hợp lệ. Dù vậy, lease chỉ ngăn xử lý đồng thời; nó không loại bỏ cửa sổ crash sau khi Slack đã tạo message.

## 4. Dùng idempotency key ổn định cho sự kiện nghiệp vụ

Idempotency key là khóa nhận diện một thao tác logic. Khóa phải được tạo từ sự kiện nghiệp vụ và giữ nguyên qua mọi lần retry. Không tạo UUID mới mỗi lần worker thử gửi, vì mỗi lần sẽ bị xem như một notification khác.

Một khóa có thể kết hợp:

- Nguồn sự kiện hoặc aggregate type.
- ID sự kiện nghiệp vụ.
- Loại notification.
- Destination key nếu cùng một sự kiện gửi tới nhiều đích.

Ví dụ khóa logic:

~~~text
ORDER:ORD-1042:ORDER_CREATED:slack-support
~~~

Đặt unique constraint trên khóa này để hai request hoặc hai event delivery trùng không tạo ra hai outbox row cho cùng một notification logic. Nếu một incident cần gửi tới hai channel, mỗi destination có khóa riêng vì đó là hai delivery khác nhau.

Ví dụ schema:

~~~sql
CREATE TABLE notification_outbox (
    id                  UUID PRIMARY KEY,
    idempotency_key     VARCHAR(250) NOT NULL,
    event_type          VARCHAR(100) NOT NULL,
    aggregate_id        VARCHAR(150) NOT NULL,
    destination_key     VARCHAR(150) NOT NULL,
    payload             JSONB NOT NULL,
    status              VARCHAR(30) NOT NULL,
    attempts            INTEGER NOT NULL DEFAULT 0,
    next_attempt_at     TIMESTAMP NULL,
    created_at          TIMESTAMP NOT NULL,
    sent_at             TIMESTAMP NULL,
    last_error_code     VARCHAR(100) NULL,
    UNIQUE (idempotency_key)
);
~~~

Kiểu JSON, UUID và cú pháp tạo bảng cần điều chỉnh theo database đang dùng. Unique constraint là lớp bảo vệ cuối cùng trước race condition; không chỉ thực hiện SELECT kiểm tra tồn tại rồi INSERT, vì hai transaction đồng thời vẫn có thể cùng thấy chưa có bản ghi.

### Idempotency ở đầu vào và đầu ra là hai việc khác nhau

Nếu ứng dụng nhận một event từ hệ thống khác, có thể dùng inbox/deduplication table với unique key theo source_event_id. Trong cùng transaction, insert inbox key, cập nhật domain state và tạo outbox row. Event trùng sẽ không lặp lại thay đổi nghiệp vụ hoặc tạo thêm outbox intent.

Đây là idempotency ở phía ứng dụng. Nó ngăn một sự kiện đầu vào được xử lý nhiều lần trong database. Nó không ngăn Slack tạo hai message nếu cùng một outbox delivery được gửi lại sau timeout không rõ kết quả.

## 5. Ví dụ tạo outbox idempotent trong Spring

Mẫu dưới đây minh họa việc tạo một notification intent với khóa ổn định. insertIfAbsent phải được triển khai bằng unique constraint/atomic insert của database; không nên viết nó thành chuỗi thao tác kiểm tra rồi lưu không nguyên tử.

~~~java
@Service
public class OrderNotificationService {
    private final OrderRepository orders;
    private final NotificationOutboxRepository outbox;
    private final ObjectMapper objectMapper;

    public OrderNotificationService(
        OrderRepository orders,
        NotificationOutboxRepository outbox,
        ObjectMapper objectMapper
    ) {
        this.orders = orders;
        this.outbox = outbox;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public void createOrderAndNotification(CreateOrderCommand command) {
        Order order = orders.save(Order.from(command));

        String key = "ORDER:" + order.getId()
            + ":ORDER_CREATED:slack-support";
        String payload = toJson(new OrderCreatedNotice(
            order.getId(),
            order.getReference()
        ));

        outbox.insertIfAbsent(NotificationOutbox.pending(
            UUID.randomUUID(),
            key,
            "ORDER_CREATED",
            order.getId(),
            "slack-support",
            payload
        ));
    }

    private String toJson(Object value) {
        try {
            return objectMapper.writeValueAsString(value);
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Cannot serialize notification", ex);
        }
    }
}
~~~

Trong ví dụ, order và outbox row nằm trong cùng transaction. Nếu insert outbox thất bại theo cách không thể bỏ qua, transaction rollback để tránh order được commit mà ý định thông báo bắt buộc lại không tồn tại. Nếu insert trả về “đã tồn tại”, cần xác định đó là event duplicate hợp lệ và giữ nguyên dữ liệu đã tạo.

Nếu cần gửi lại có chủ đích sau khi nội dung hoặc người nhận thay đổi, hãy tạo một notification generation/version mới trong idempotency key. Không xóa khóa cũ hoặc đổi ngẫu nhiên UUID để vượt qua deduplication mà không có quyết định nghiệp vụ rõ ràng.

## 6. Trạng thái delivery và chính sách retry

Một state machine giúp worker phân biệt trạng thái đã xác nhận với trạng thái chưa rõ:

| Trạng thái | Ý nghĩa | Chuyển tiếp thường gặp |
|---|---|---|
| PENDING | Outbox event đã commit, chưa được worker claim | PROCESSING |
| PROCESSING | Một worker đang sở hữu lease xử lý | SENT, RETRY_WAIT, FAILED, UNKNOWN |
| RETRY_WAIT | Lỗi có thể thử lại, chưa tới thời điểm retry | PROCESSING |
| SENT | Slack xác nhận chấp nhận request | Trạng thái kết thúc thành công |
| FAILED | Lỗi permanent hoặc hết chính sách retry | Dead-letter/điều tra |
| UNKNOWN | Không xác định Slack đã tạo message hay chưa | RECONCILING, RETRY_WAIT hoặc xử lý thủ công |
| RECONCILING | Đang tìm bằng chứng message đã tồn tại | SENT hoặc quyết định retry có kiểm soát |

Phân loại lỗi:

| Kết quả | Hành động |
|---|---|
| Web API response có ok=true | Ghi SENT, lưu channel và ts nếu có |
| Web API response có ok=false với lỗi permanent như missing_scope hoặc channel_not_found | Ghi FAILED, sửa credential/quyền/destination |
| HTTP 429 | Tôn trọng Retry-After, đặt RETRY_WAIT |
| HTTP 5xx hoặc lỗi kết nối trước khi gửi được xác định | Retry có giới hạn với backoff và jitter |
| Timeout sau khi request có thể đã được Slack xử lý | Ghi UNKNOWN; đối soát trước khi retry nếu duplicate đáng kể |
| Incoming Webhook trả HTTP 200 và body ok | Ghi nhận Slack đã chấp nhận request; response không cung cấp message timestamp chuẩn |
| Incoming Webhook timeout | Không biết Slack đã đăng message hay chưa; không đánh dấu FAILED chắc chắn |

Slack Web API có thể trả HTTP 200 nhưng JSON chứa ok=false; chỉ kiểm tra HTTP status là chưa đủ. Với Incoming Webhook, response thành công thường là body ok và không có message object/ts. Cả hai phương thức đều cần chính sách cho kết quả không xác định.

Backoff nên tăng theo số lần thử, có jitter và giới hạn tổng thời gian retry. Khi nhận 429, không retry sớm hơn Retry-After. Không retry vô hạn lỗi thiếu scope, token bị thu hồi, channel sai hoặc payload không hợp lệ.

## 7. Cửa sổ duplicate trong worker

Giả sử worker thực hiện hai thao tác:

1. Gửi message lên Slack.
2. Ghi status = SENT trong database.

Nếu process dừng giữa hai thao tác, Slack đã có message nhưng database vẫn ở PROCESSING hoặc UNKNOWN. Khi lease hết hạn, worker khác có thể gửi lại. Đảo thứ tự và ghi SENT trước khi gọi Slack sẽ tránh một số duplicate nhưng tạo nguy cơ mất thông báo nếu process dừng trước request.

Không có thứ tự ghi database nào tự loại bỏ được cửa sổ này:

| Thứ tự | Nếu process dừng ở giữa | Hệ quả |
|---|---|---|
| Ghi SENT rồi mới gọi Slack | Dừng sau khi ghi SENT | Outbox báo thành công nhưng Slack chưa nhận message |
| Gọi Slack rồi mới ghi SENT | Slack đã tạo message, dừng trước ghi SENT | Retry có thể tạo duplicate |

Đây là lý do không thể suy ra exactly-once từ một outbox worker đơn thuần. Cần API idempotency ở phía nhận, hoặc chấp nhận một semantics rõ ràng cùng cơ chế đối soát.

## 8. Giảm duplicate trong Slack bằng thiết kế message

### Dùng một message trạng thái và cập nhật nó

Nếu mục tiêu là hiển thị trạng thái mới nhất của một incident, có thể tạo một message gốc rồi cập nhật message đó bằng chat.update thay vì đăng message mới cho mỗi thay đổi. Khi đã lưu channel_id và ts, các lần cập nhật dùng cùng message reference và đúng bot identity đã tạo message.

Ví dụ:

- Tạo một message “INC-1042 đang được điều tra”.
- Khi có người nhận xử lý, cập nhật message thành “Đang được Alice xử lý”.
- Khi khôi phục, cập nhật message thành “Đã khôi phục”.

Cách này giảm số message lặp trong channel và giữ một nơi hiển thị trạng thái. Tuy nhiên, lần tạo message gốc vẫn có thể có kết quả không xác định; nếu Slack đã tạo message nhưng response mất trước khi lưu ts, cần đối soát để tìm message gốc. chat.update cũng yêu cầu đúng conversation, timestamp và danh tính có quyền cập nhật message.

### Gắn mã tương quan ổn định

Đưa mã tham chiếu dễ nhận diện như Notification ID: NTF-2026-0042 hoặc Incident: INC-1042 vào nội dung, context block hoặc metadata phù hợp. Khi timeout, worker hoặc người vận hành có thể tìm kiếm message liên quan để đối chiếu.

Mã tương quan giúp nhận biết hai message cùng đại diện một sự kiện. Nó không tự ngăn Slack tạo message trùng. Tránh đưa thông tin bí mật hoặc dữ liệu cá nhân vào correlation ID.

### Đối soát lịch sử khi kết quả UNKNOWN

Nếu có quyền đọc conversation, ứng dụng có thể truy vấn history để tìm message chứa correlation ID trong khoảng thời gian phù hợp. Nếu tìm được một message duy nhất, có thể lưu channel/ts và đánh dấu SENT. Nếu không tìm thấy, kết quả chưa chắc chứng minh message không tồn tại vì có thể có độ trễ, pagination, retention hoặc quyền truy cập hạn chế.

Đối soát cần giới hạn thời gian và số lần truy vấn, xử lý nhiều kết quả trùng, và không chọn message chỉ vì nó là message mới nhất. Nếu không có bằng chứng đủ chắc chắn, giữ trạng thái UNKNOWN hoặc chuyển sang thao tác vận hành thay vì tự suy đoán.

## 9. Chọn semantics theo loại thông báo

| Loại thông báo | Mục tiêu phù hợp | Cách triển khai gợi ý |
|---|---|---|
| Cảnh báo sự cố nghiêm trọng | Ưu tiên không mất; chấp nhận nhận diện duplicate | Transactional Outbox, at-least-once, mã incident ổn định, retry và đối soát UNKNOWN |
| Thay đổi trạng thái của một incident đang mở | Hạn chế nhiều message trong channel | Một message gốc được cập nhật bằng chat.update, lưu message reference |
| Thông báo tiện ích, không quan trọng | Có thể chấp nhận mất để tránh gửi lại | At-most-once hoặc best-effort sau commit |
| Báo cáo định kỳ có thể tạo lại | Không cần giữ mọi lần retry | Job có khóa kỳ báo cáo và outbox, cho phép rebuild/đối soát |
| Event từ webhook bên ngoài có thể gửi lặp | Không xử lý nghiệp vụ hai lần | Inbox deduplication bằng source event ID trong cùng transaction |

Không có một semantics phù hợp cho mọi notification. Chọn theo chi phí của false negative (bỏ lỡ thông báo) và false positive (gửi lặp). Với cảnh báo P1, bỏ lỡ thường nguy hiểm hơn một duplicate có thể nhận diện; với thao tác có thể kích hoạt hành động lặp, duplicate có thể gây tác động lớn và cần kiểm soát chặt.

## 10. Kiểm thử at-least-once và duplicate

Các kiểm thử nên mô phỏng cả response bình thường lẫn điểm crash:

1. **Event đầu vào trùng:** cùng source event ID tới hai lần; chỉ có một domain update và một outbox intent.
2. **Hai transaction đồng thời:** unique constraint ngăn tạo hai outbox row cùng idempotency key.
3. **Slack thành công:** response ok=true; outbox chuyển SENT và lưu message reference.
4. **HTTP 429:** worker đợi ít nhất Retry-After trước lần thử tiếp theo.
5. **Lỗi permanent:** missing_scope hoặc channel_not_found chuyển FAILED, không retry vô hạn.
6. **Timeout trước khi Slack nhận:** outbox chuyển UNKNOWN hoặc retry theo chính sách, sau đó có thể gửi thành công.
7. **Slack nhận nhưng response bị mất:** giả lập Slack đã tạo message rồi ném timeout; kiểm tra worker không tự đánh dấu FAILED chắc chắn và thực hiện đối soát theo thiết kế.
8. **Crash sau Slack success:** Slack mock xác nhận đã tạo message, process dừng trước khi lưu SENT; kiểm tra duplicate window được thể hiện và xử lý theo chính sách.
9. **Lease hết hạn:** worker mới không claim khi worker cũ vẫn có quyền xử lý; kiểm tra lease/fencing.
10. **Một message trạng thái:** các event cập nhật cùng incident dùng cùng channel_id/ts thay vì tạo message mới mỗi lần.
11. **Đối soát nhiều kết quả:** có hai message cùng correlation ID; hệ thống không tự chọn tùy tiện một message.
12. **Secret redaction:** log không chứa bot token, webhook URL, signing secret hoặc payload nhạy cảm.

Unit test với mock client có thể kiểm tra trạng thái và số lần gọi, nhưng không chứng minh Slack có semantics idempotency. Integration test cần xác nhận hành vi API thật trong workspace thử nghiệm; vẫn phải mô tả giới hạn của những trường hợp crash/timeout mà môi trường test không thể bảo đảm hoàn toàn tái hiện.

## 11. Checklist thiết kế độ tin cậy

- Xác định rõ notification cần at-most-once, at-least-once hay mức effectively-once.
- Không gọi at-least-once là exactly-once; retry có thể tạo message trùng.
- Tạo idempotency key ổn định từ event ID, notification type và destination key.
- Dùng unique constraint/atomic insert để ngăn duplicate outbox intent.
- Nếu có event đầu vào, dùng inbox deduplication trong cùng transaction với domain update và outbox insert.
- Ghi nhận UNKNOWN khi timeout hoặc mất response khiến không biết Slack đã xử lý hay chưa.
- Không ghi SENT trước khi có xác nhận thành công; cũng không coi timeout là thất bại chắc chắn.
- Dùng lease, claim và fencing phù hợp để tránh hai worker gửi cùng một row đồng thời.
- Tôn trọng Retry-After, dùng backoff có jitter và giới hạn số lần retry.
- Đối soát theo correlation ID khi có thể; không chọn message mới nhất một cách mù quáng.
- Cân nhắc cập nhật một message trạng thái thay vì tạo message mới cho mọi thay đổi.
- Theo dõi pending age, retry count, UNKNOWN, duplicate suspicion và dead-letter.
- Không lưu token hoặc webhook URL trong outbox payload hay log.

At-least-once giúp giảm nguy cơ mất thông báo bằng cách retry, nhưng có thể tạo duplicate khi Slack đã xử lý request mà ứng dụng không nhận được response. Idempotency key và Outbox ngăn lặp ở phía database; chúng không tự ngăn lặp ở Slack. Muốn giảm thông báo trùng, hãy kết hợp khóa ổn định, worker có claim an toàn, message reference, cập nhật message hiện có và đối soát trạng thái UNKNOWN. Chỉ cam kết exactly-once khi đầu nhận cung cấp hợp đồng idempotency rõ ràng cho đúng method và ứng dụng tuân thủ hợp đồng đó.
