# Transactional outbox để ghi nhận thông báo cùng giao dịch dữ liệu

Khi một nghiệp vụ vừa cập nhật dữ liệu trong database vừa cần gửi thông báo Slack, hai thao tác này không thể được bảo đảm nguyên tử chỉ bằng một transaction database thông thường. Nếu lưu ticket thành công nhưng Slack không nhận được thông báo, người trực có thể bỏ lỡ sự cố. Nếu gửi Slack thành công nhưng transaction lưu ticket rollback, channel lại xuất hiện một cảnh báo cho dữ liệu chưa tồn tại. Transactional outbox giải quyết khoảng trống này bằng cách ghi nhận sự kiện cần gửi trong cùng transaction với thay đổi nghiệp vụ, sau đó một worker riêng đọc outbox và gửi tới Slack.

Bài học này thuộc chương **Kiến trúc bộ gửi** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là bảo đảm sự kiện thông báo được ghi nhận bền vững cùng dữ liệu nghiệp vụ, tách transaction database khỏi lời gọi mạng Slack và xử lý retry, worker đồng thời cũng như kết quả gửi chưa xác định.

Sau bài học, bạn có thể:

- Giải thích lỗi dual-write khi vừa commit database vừa gọi Slack.
- Thiết kế bảng outbox và ghi sự kiện trong cùng transaction với dữ liệu nghiệp vụ.
- Xây dựng publisher/worker đọc outbox, claim công việc và gửi Slack ngoài transaction.
- Quản lý lease, worker đồng thời, retry, dead-letter và trạng thái giao nhận.
- Hiểu vì sao transactional outbox thường cung cấp at-least-once chứ không bảo đảm exactly-once với Slack.
- Đối soát timeout và chống gửi trùng ở mức ứng dụng.

## 1. Vấn đề dual-write khi lưu dữ liệu và gửi Slack

Giả sử dịch vụ hỗ trợ tạo ticket mới. Trong cùng luồng xử lý, ứng dụng phải:

1. Lưu ticket vào database.
2. Gửi thông báo `ticket_created` tới channel Slack của nhóm hỗ trợ.

Hai hệ thống này có hai cơ chế xác nhận độc lập. Database có transaction ACID của nó; Slack là dịch vụ bên ngoài qua HTTP. Một transaction JDBC/JPA không thể tự rollback message đã được Slack đăng.

Hai thứ tự thực hiện trực tiếp đều có rủi ro:

| Thứ tự | Tình huống lỗi | Kết quả |
|---|---|---|
| Commit database rồi gọi Slack | Database commit xong nhưng Slack timeout hoặc từ chối | Ticket tồn tại nhưng không có thông báo |
| Gọi Slack rồi commit database | Slack đăng message nhưng database rollback | Slack thông báo một ticket không tồn tại |

Giữ transaction database mở trong lúc gọi Slack cũng không giải quyết triệt để vấn đề. Request mạng có thể chậm hoặc timeout, khiến transaction giữ lock lâu; Slack vẫn có thể nhận message ngay cả khi ứng dụng không nhận được response. Rollback database không thể xóa side effect đã xảy ra ở Slack.

Đây là bài toán dual-write: một thao tác nghiệp vụ cần ghi vào hai hệ thống độc lập nhưng không có transaction phân tán chung. Transactional outbox không biến database và Slack thành một transaction duy nhất. Nó bảo đảm rằng thay đổi nghiệp vụ và ý định gửi thông báo được ghi nhận nguyên tử trong database; phần giao nhận tới Slack được thực hiện bất đồng bộ và có thể retry.

## 2. Transactional outbox hoạt động như thế nào?

Outbox là một bảng trong cùng database với dữ liệu nghiệp vụ. Khi tạo hoặc cập nhật dữ liệu, ứng dụng ghi thêm một bản ghi outbox mô tả sự kiện cần phát. Cả hai thao tác nằm trong cùng transaction:

- Nếu transaction commit, dữ liệu nghiệp vụ và outbox event cùng tồn tại.
- Nếu transaction rollback, cả dữ liệu nghiệp vụ và outbox event đều không được lưu.

Một worker/publisher chạy độc lập, định kỳ hoặc liên tục đọc các outbox event chưa xử lý. Worker claim một nhóm bản ghi, commit thao tác claim, rồi gọi Slack bên ngoài transaction. Khi nhận kết quả, worker cập nhật trạng thái outbox: đã gửi, cần retry, lỗi vĩnh viễn hoặc cần đối soát.

```text
HTTP request / Domain event
          |
          v
  Database transaction
   +------------------+
   | Save business row|
   | Insert outbox row |
   +------------------+
          |
        COMMIT
          |
          v
   Outbox publisher
   claim a due record
          |
        COMMIT
          |
          v
   Call Slack Web API
          |
          v
   Persist delivery result
    SENT / RETRY / DEAD
```

Điểm quan trọng là worker chỉ gửi những sự kiện đã commit. Nếu tiến trình ứng dụng dừng sau commit nhưng trước khi gửi, outbox vẫn còn trong database và worker có thể tiếp tục sau khi hệ thống khởi động lại.

Outbox event là một bản ghi về ý định phát thông báo, không phải message Slack đã được giao. Trạng thái `PENDING` có nghĩa công việc đã được ghi nhận; chỉ khi Slack xác nhận gửi thành công và ứng dụng lưu được kết quả thì mới đánh dấu `SENT`.

## 3. Thiết kế bảng outbox

Với hệ thống thông báo Slack, mỗi bản ghi outbox có thể đại diện cho một lần giao nhận tới một đích. Nếu một sự kiện phải gửi tới nhiều channel, có thể tạo nhiều delivery record cùng tham chiếu một event ID hoặc tách bảng event và bảng delivery. Cách đơn giản dưới đây dùng một dòng cho mỗi cặp sự kiện và đích nhận.

Ví dụ schema PostgreSQL:

```sql
CREATE TABLE notification_outbox (
    id                  UUID PRIMARY KEY,
    event_id            VARCHAR(120) NOT NULL,
    destination_key     VARCHAR(80) NOT NULL,
    event_type          VARCHAR(100) NOT NULL,
    schema_version      INTEGER NOT NULL DEFAULT 1,
    payload             JSONB NOT NULL,
    status              VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    attempt_count       INTEGER NOT NULL DEFAULT 0,
    max_attempts        INTEGER NOT NULL DEFAULT 8,
    next_attempt_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    locked_until        TIMESTAMPTZ,
    lock_token          UUID,
    last_error_code     VARCHAR(120),
    last_http_status    INTEGER,
    slack_channel_id    VARCHAR(80),
    slack_message_ts    VARCHAR(40),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at             TIMESTAMPTZ,
    CONSTRAINT uq_outbox_event_destination
        UNIQUE (event_id, destination_key),
    CONSTRAINT ck_outbox_status
        CHECK (status IN (
            'PENDING', 'PROCESSING', 'RETRY', 'SENT',
            'DEAD', 'UNKNOWN'
        )),
    CONSTRAINT ck_outbox_attempts
        CHECK (attempt_count >= 0 AND max_attempts > 0)
);

CREATE INDEX idx_outbox_ready
    ON notification_outbox (next_attempt_at, created_at)
    WHERE status IN ('PENDING', 'RETRY');

CREATE INDEX idx_outbox_expired_lease
    ON notification_outbox (locked_until)
    WHERE status = 'PROCESSING';
```

Ý nghĩa các trường quan trọng:

| Trường | Vai trò |
|---|---|
| `id` | ID duy nhất của delivery record |
| `event_id` | ID sự kiện nghiệp vụ để truy vết và chống tạo delivery trùng |
| `destination_key` | Khóa tuyến nhận như `support-alert` hoặc `security-incident` |
| `event_type` | Loại sự kiện như `ticket_created` hoặc `incident_updated` |
| `schema_version` | Phiên bản cấu trúc payload |
| `payload` | Snapshot dữ liệu tối thiểu cần để tạo thông báo |
| `status` | Trạng thái xử lý outbox |
| `attempt_count` | Số lần worker đã claim/thử xử lý |
| `next_attempt_at` | Thời điểm sớm nhất được phép thử tiếp |
| `locked_until` | Hạn lease để worker khác có thể thu hồi job bị bỏ dở |
| `lock_token` | Token claim để worker cũ không ghi đè kết quả của worker mới |
| `slack_channel_id`, `slack_message_ts` | Định danh message sau khi gửi thành công |
| `last_error_code`, `last_http_status` | Thông tin lỗi đã được làm sạch để vận hành |

Không lưu bot token, Incoming Webhook URL, upload URL hoặc secret trong payload. `destination_key` là khóa cấu hình nội bộ; publisher ánh xạ nó sang conversation ID đã được kiểm soát. Nếu cần bảo đảm một delivery không đổi đích giữa lúc tạo event và lúc gửi, có thể lưu snapshot conversation ID hoặc phiên bản cấu hình tuyến cùng bản ghi. Hãy xác định chính sách rõ ràng: dùng tuyến mới nhất khi dispatch hay giữ tuyến đã được quyết định tại thời điểm nghiệp vụ phát sinh. Không để thay đổi cấu hình ngầm chuyển một cảnh báo riêng tư sang channel rộng hơn.

Payload nên chứa snapshot tối thiểu cần cho thông báo, chẳng hạn ticket ID, mức độ, trạng thái và user ID đã được xác minh. Khi payload thay đổi theo thời gian, tăng `schema_version` và duy trì khả năng đọc các phiên bản cũ trong worker cho tới khi outbox cũ được xử lý hết.

## 4. Ghi outbox trong cùng transaction với dữ liệu nghiệp vụ

Ví dụ service tạo ticket bằng Spring Data JPA. Ticket và outbox event được lưu trong cùng transaction database:

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class TicketApplicationService {
    private final TicketRepository tickets;
    private final NotificationOutboxRepository outbox;
    private final ObjectMapper objectMapper;

    public TicketApplicationService(
            TicketRepository tickets,
            NotificationOutboxRepository outbox,
            ObjectMapper objectMapper) {
        this.tickets = tickets;
        this.outbox = outbox;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public Ticket createTicket(CreateTicketCommand command) {
        Ticket ticket = tickets.save(Ticket.open(
                command.title(), command.priority(), command.assigneeId()));

        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("ticket_id", ticket.getId());
        payload.put("title", ticket.getTitle());
        payload.put("priority", ticket.getPriority().name());
        payload.put("status", "OPEN");
        if (ticket.getAssigneeId() != null) {
            payload.put("assignee_id", ticket.getAssigneeId());
        }

        String json;
        try {
            json = objectMapper.writeValueAsString(payload);
        } catch (JsonProcessingException exception) {
            throw new IllegalStateException(
                    "Could not serialize notification event", exception);
        }

        outbox.save(NotificationOutbox.pending(
                UUID.randomUUID(),
                "ticket-created:" + ticket.getId(),
                "support-alert",
                "ticket_created",
                1,
                json));

        return ticket;
    }
}
```

`Ticket`, `TicketRepository`, `CreateTicketCommand` và `NotificationOutboxRepository` là các kiểu thuộc ứng dụng minh họa. Điểm quyết định là hai repository phải dùng cùng datasource và cùng transaction manager. Nếu outbox nằm ở một database khác hoặc được ghi bằng một transaction độc lập, tính nguyên tử của mô hình bị mất.

Nếu serialize payload thất bại, ném exception runtime để transaction rollback cả ticket lẫn outbox. Không bắt lỗi serialize rồi vẫn commit ticket mà không có thông báo, trừ khi nghiệp vụ cho phép bỏ thông báo một cách rõ ràng.

Không gọi Slack bên trong phương thức `@Transactional` này. Transaction chỉ ghi dữ liệu nghiệp vụ và outbox rồi commit. Worker đọc outbox sau khi commit và gửi Slack ngoài transaction.

## 5. Trạng thái outbox và chuyển trạng thái

Một mô hình trạng thái đủ rõ giúp worker và người vận hành biết mỗi delivery đang ở đâu:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| `PENDING` | Đã commit, chưa được worker claim | Có thể claim khi tới hạn |
| `PROCESSING` | Worker đang giữ lease xử lý | Chờ kết quả hoặc lease hết hạn |
| `RETRY` | Lần thử trước thất bại tạm thời | Chờ `next_attempt_at` |
| `SENT` | Slack xác nhận message đã được đăng | Không gửi lại |
| `DEAD` | Hết số lần thử hoặc lỗi không thể tự khắc phục | Chờ người vận hành xử lý |
| `UNKNOWN` | Không xác định chắc Slack đã nhận message hay chưa | Đối soát trước khi quyết định gửi lại |

Các chuyển trạng thái phổ biến:

```text
PENDING ----claim----> PROCESSING ----ok:true----> SENT
                           |
                           +----HTTP 429---------> RETRY
                           |
                           +----permanent error--> DEAD
                           |
                           +----timeout/5xx------> UNKNOWN

RETRY ------claim----> PROCESSING
PROCESSING --lease expired--> PROCESSING (new claim token)
UNKNOWN ----reconcile found message-------------> SENT
UNKNOWN ----reconcile confirms absent------------> RETRY or PENDING
```

Không nên tự động chuyển mọi `UNKNOWN` sang `RETRY`. Timeout có thể xảy ra sau khi Slack đã tạo message nhưng trước khi ứng dụng nhận response. Gửi lại ngay có nguy cơ tạo bản sao.

`attempt_count` có thể tăng khi worker claim một job hoặc khi thực sự bắt đầu request; hãy chọn một định nghĩa nhất quán. Trong ví dụ schema, nó được hiểu là số lần worker đã claim để xử lý. Nếu worker crash trước khi gửi request, số lần vẫn tăng; điều đó hợp lý khi giới hạn tổng số lần xử lý, nhưng cần tính thời gian lease và cảnh báo để không đưa job vào `DEAD` chỉ vì worker liên tục crash trước khi gọi Slack.

## 6. Claim công việc an toàn khi có nhiều worker

Nếu hai worker cùng đọc `PENDING`, cả hai có thể gửi cùng một thông báo. Cần một thao tác claim nguyên tử để mỗi delivery chỉ có một worker sở hữu tại một thời điểm.

Với PostgreSQL, `FOR UPDATE SKIP LOCKED` là một cách phổ biến để nhiều worker lấy các hàng khác nhau. Ví dụ claim một batch:

```sql
WITH candidates AS (
    SELECT id
    FROM notification_outbox
    WHERE attempt_count < max_attempts
      AND (
          (status IN ('PENDING', 'RETRY') AND next_attempt_at <= now())
          OR
          (status = 'PROCESSING' AND locked_until < now())
      )
    ORDER BY next_attempt_at, created_at
    LIMIT :batch_size
    FOR UPDATE SKIP LOCKED
)
UPDATE notification_outbox AS o
SET status = 'PROCESSING',
    attempt_count = o.attempt_count + 1,
    lock_token = gen_random_uuid(),
    locked_until = now() + interval '60 seconds',
    updated_at = now()
FROM candidates AS c
WHERE o.id = c.id
RETURNING o.*;
```

Đoạn SQL này dành cho PostgreSQL. `SKIP LOCKED` cho phép worker khác bỏ qua hàng đang bị khóa thay vì chờ; `lock_token` là fencing token để chỉ worker sở hữu lần claim hiện tại được cập nhật kết quả. Với database khác, cần dùng cơ chế claim/lease tương ứng và kiểm tra tính nguyên tử của câu lệnh.

Claim phải nằm trong transaction ngắn: chọn và cập nhật hàng, lấy snapshot cần thiết rồi commit. Sau commit, worker mới gọi Slack. Không giữ row lock hoặc transaction database mở trong lúc chờ HTTP. Khi ghi kết quả, worker phải kiểm tra `id`, `status` và `lock_token` vẫn khớp với claim của nó.

Ví dụ cập nhật thành công có điều kiện:

```sql
UPDATE notification_outbox
SET status = 'SENT',
    slack_channel_id = :channel_id,
    slack_message_ts = :message_ts,
    sent_at = now(),
    locked_until = NULL,
    lock_token = NULL,
    updated_at = now()
WHERE id = :id
  AND status = 'PROCESSING'
  AND lock_token = :claim_token;
```

Nếu số hàng được cập nhật là 0, worker không còn sở hữu claim hiện tại. Có thể lease đã hết hạn và một worker khác đã claim. Worker cũ không được ghi đè trạng thái mới.

Ví dụ ghi nhận một lần thử lại có điều kiện:

```sql
UPDATE notification_outbox
SET status = 'RETRY',
    next_attempt_at = :next_attempt_at,
    last_error_code = :error_code,
    last_http_status = :http_status,
    locked_until = NULL,
    lock_token = NULL,
    updated_at = now()
WHERE id = :id
  AND status = 'PROCESSING'
  AND lock_token = :claim_token;
```

Tương tự, khi lỗi không thể tự khắc phục, cập nhật `DEAD` và lưu mã lỗi bằng điều kiện `lock_token`. Khi kết quả chưa xác định, chuyển `UNKNOWN` và giải phóng lease; chỉ một quy trình reconciliation được phép chuyển row đó sang `SENT` hoặc `RETRY` sau khi có bằng chứng. Mọi câu lệnh cập nhật kết quả đều phải kiểm tra số hàng bị tác động.

Lease phải dài hơn thời gian xử lý thông thường nhưng vẫn có giới hạn. Nếu request có thể kéo dài hơn lease, worker cần gia hạn lease có điều kiện bằng `lock_token`, hoặc dùng timeout HTTP thấp hơn lease. Đặt lease quá ngắn khiến một job bị hai worker xử lý; đặt quá dài khiến job bị bỏ dở phải chờ lâu mới được thu hồi.

## 7. Publisher gửi Slack ngoài transaction

Publisher có thể chạy theo lịch bằng `@Scheduled` hoặc được kích hoạt bởi cơ chế polling riêng. Nó gọi một bean claim để nhận các record đã claim trong transaction ngắn, sau đó xử lý từng record ngoài transaction.

Ví dụ khung worker:

```java
import java.util.List;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class SlackOutboxPublisher {
    private final OutboxClaimService claims;
    private final OutboxDeliveryProcessor processor;

    public SlackOutboxPublisher(
            OutboxClaimService claims,
            OutboxDeliveryProcessor processor) {
        this.claims = claims;
        this.processor = processor;
    }

    @Scheduled(fixedDelayString = "${slack.outbox.poll-delay:1000}")
    public void publishBatch() {
        List<ClaimedOutboxMessage> batch = claims.claimBatch(50);
        for (ClaimedOutboxMessage message : batch) {
            processor.deliver(message);
        }
    }
}
```

Ứng dụng Spring cần bật scheduling bằng `@EnableScheduling` ở một lớp cấu hình nếu dùng `@Scheduled`. Trong môi trường nhiều replica, mỗi instance có thể chạy poller; cơ chế claim trong database mới là lớp bảo vệ chính, không dựa vào giả định chỉ có một scheduler.

`claimBatch` nên nằm ở một Spring bean riêng với `@Transactional`, để proxy transaction được áp dụng khi publisher gọi qua bean. `processor.deliver` gọi Slack mà không có transaction database bao quanh. Nếu cần tăng throughput, có thể xử lý song song với giới hạn concurrency; không tạo một future cho mọi hàng trong bảng.

Luồng xử lý một record:

1. Đọc snapshot payload, event type, destination key và claim token.
2. Validate schema version và dữ liệu cần để tạo message.
3. Resolve destination key sang conversation ID đã được phê duyệt.
4. Tạo Slack request và gọi `chat.postMessage`.
5. Kiểm tra `ok`, `channel`, `ts` và HTTP response.
6. Gọi một transaction ngắn khác để cập nhật `SENT`, `RETRY`, `DEAD` hoặc `UNKNOWN`, với điều kiện claim token còn hợp lệ.

Không để worker tự chọn channel tùy ý từ payload không tin cậy. Route key phải được ánh xạ qua cấu hình và policy. Nếu route không tồn tại hoặc bot mất membership, ghi nhận lỗi cấu hình/quyền và giữ nguyên phạm vi người xem; không fallback sang channel công khai.

## 8. Phân loại kết quả Slack

Worker cần phân biệt lỗi có thể thử lại, lỗi vĩnh viễn và kết quả chưa xác định. Một số ví dụ:

| Kết quả | Cách xử lý outbox |
|---|---|
| `ok: true` và có `ts` | `SENT`; lưu channel ID và timestamp |
| `missing_scope` | `DEAD` hoặc trạng thái chờ sửa quyền; không retry liên tục |
| `not_in_channel` | Chờ bot được mời hoặc sửa membership; không đổi đích |
| `channel_not_found` | Kiểm tra route và workspace; không retry mù quáng |
| `invalid_auth` | Dừng gửi và sửa secret/token; không log token |
| HTTP 429 | `RETRY`; dùng `Retry-After` để đặt `next_attempt_at` |
| Lỗi mạng/timeout | `UNKNOWN`; đối soát trước khi phát lại |
| HTTP 5xx | Thường cần xem là kết quả chưa xác định và đối soát, đặc biệt với `chat.postMessage` |
| Payload không hợp lệ | `DEAD` hoặc lỗi dữ liệu; sửa event/schema trước khi phát lại |

Slack có thể trả HTTP 200 với `ok: false`; worker phải kiểm tra response body. Ngược lại, HTTP 429 là status HTTP và thường đi kèm `Retry-After`. Nếu dùng Slack Java SDK async, cần hiểu SDK có thể tự retry 429 theo cấu hình mặc định; không tạo thêm một lớp retry mù quáng. Với publisher dùng sync client, đọc HTTP response/exception và lên lịch lại theo header.

Backoff cho lỗi tạm thời khác có thể dùng exponential delay kèm jitter và giới hạn số lần thử. Tuy nhiên, với `chat.postMessage`, timeout hoặc 5xx có thể xảy ra sau khi Slack đã nhận message; không nên coi chúng tương đương một lỗi chắc chắn chưa gửi. Có thể dùng trạng thái `UNKNOWN` và đưa vào quy trình reconciliation.

## 9. Vì sao outbox không bảo đảm exactly-once tới Slack?

Transactional outbox bảo đảm ý định gửi không bị mất khi transaction nghiệp vụ commit. Worker có thể gửi lại một delivery nếu chưa ghi nhận kết quả. Đây là cơ chế at-least-once: một sự kiện sẽ được thử giao ít nhất một lần theo chính sách, nhưng có thể tạo nhiều message nếu lần gửi trước đã thành công mà ứng dụng không biết.

Một tình huống điển hình:

1. Worker claim outbox row.
2. Worker gọi `chat.postMessage`.
3. Slack đăng message và trả `ok:true` cùng `ts`.
4. Ứng dụng bị crash trước khi cập nhật row thành `SENT`.
5. Lease hết hạn; worker khác claim lại row và gửi message lần nữa.

Slack không cung cấp idempotency key chung cho mọi `chat.postMessage` để tự loại bỏ message trùng. Database transaction cũng không thể rollback message Slack đã đăng. Vì vậy, không nên mô tả transactional outbox là exactly-once delivery.

Các biện pháp giảm trùng:

- Đặt `event_id` ổn định trong metadata hoặc nội dung message để có thể đối soát.
- Tạo unique constraint cho `(event_id, destination_key)` để ngăn tạo hai delivery row cho cùng sự kiện/đích.
- Dùng claim token và lease để ngăn hai worker đồng thời xử lý cùng một row.
- Lưu `channel` và `ts` ngay khi nhận response thành công.
- Với trạng thái `UNKNOWN`, kiểm tra message history hoặc quy trình vận hành trước khi gửi lại.
- Nếu nghiệp vụ chấp nhận, dùng message cập nhật trong thread sau khi tìm được message gốc thay vì đăng thêm một cảnh báo độc lập.

Đưa `event_id` vào metadata hoặc text chỉ tạo khóa tương quan; nó không tự ngăn Slack nhận hai request. Để đối soát bằng `conversations.history`, bot cần history scope phù hợp và phải có quyền truy cập conversation. Nếu không có quyền đọc, chuyển trạng thái `UNKNOWN` cho quy trình xử lý có thẩm quyền.

## 10. Retry, backoff và dead-letter

Không phải mọi lỗi đều nên được retry. Outbox worker cần phân loại nguyên nhân và lưu thời điểm thử tiếp:

- **HTTP 429:** đọc `Retry-After`, đặt `next_attempt_at` không sớm hơn thời gian Slack yêu cầu.
- **Lỗi tạm thời trước khi request được gửi:** retry với backoff có jitter và giới hạn số lần.
- **`missing_scope`, `invalid_auth`, sai channel ID:** chờ sửa quyền/cấu hình; không retry liên tục.
- **`not_in_channel`:** yêu cầu mời bot vào đúng channel; giữ nguyên destination key.
- **Timeout hoặc HTTP 5xx sau khi gọi `chat.postMessage`:** đặt `UNKNOWN` để đối soát, vì kết quả có thể đã xảy ra ở Slack.
- **Payload không hợp lệ:** chuyển `DEAD` hoặc trạng thái cần sửa dữ liệu.

Ví dụ công thức backoff có giới hạn:

```text
delay = min(max_delay, base_delay * 2^(attempt_count - 1)) + jitter
next_attempt_at = now + delay
```

Đây là công thức cho lỗi tạm thời mà ứng dụng quyết định có thể thử lại. Với HTTP 429, `Retry-After` của Slack là mức chờ tối thiểu cần tuân thủ; không thay bằng backoff ngắn hơn. `max_attempts` và `max_delay` nên được cấu hình theo mức độ quan trọng của thông báo và khả năng vận hành.

Khi hết số lần thử, chuyển row sang `DEAD`, lưu mã lỗi cuối cùng và phát metric/alert vận hành. Dead-letter không có nghĩa sự kiện bị xóa; nó cho phép người có thẩm quyền xem xét, sửa cấu hình hoặc payload rồi replay có kiểm soát. Khi replay, giữ `event_id` gốc nhưng ghi nhận lần replay và lý do để truy vết.

## 11. Bảo đảm payload và định tuyến ổn định

Outbox có thể được xử lý sau vài giây hoặc vài phút kể từ lúc transaction commit. Trong khoảng thời gian đó, dữ liệu nghiệp vụ có thể thay đổi. Cần quyết định publisher sẽ dùng snapshot lúc phát event hay đọc lại trạng thái mới nhất.

Với thông báo “ticket được tạo”, snapshot thường phù hợp vì nó mô tả sự kiện đã xảy ra. Với thông báo “ticket hiện đang được giao cho ai”, có thể cần đọc lại dữ liệu hiện tại trước khi gửi để tránh DM người phụ trách cũ. Nếu đọc lại, giữ `event_id` và loại sự kiện để không làm mất ngữ nghĩa ban đầu.

Các nguyên tắc:

- Lưu payload bất biến cùng `schema_version`.
- Chỉ lưu trường cần thiết để tạo thông báo.
- Không lưu secret, token, webhook URL hoặc dữ liệu cá nhân không cần thiết.
- Lưu `destination_key` và quy tắc version hóa route nếu cần truy vết thay đổi cấu hình.
- Không dùng tên channel thay cho conversation ID khi gọi Slack.
- Xác minh bot có quyền vào conversation tại thời điểm gửi.
- Nếu không thể gửi tới đích đã chọn, báo lỗi; không tự chuyển sang đích rộng hơn.

Khi một sự kiện cần gửi nhiều nơi, tạo delivery record riêng theo destination. Điều này cho phép channel hỗ trợ đã gửi thành công trong khi DM người trực vẫn đang retry; không đánh dấu cả event thành công chỉ vì một đích đã nhận.

## 12. Giám sát và vận hành outbox

Outbox là một hàng đợi trong database, vì vậy cần theo dõi cả sức khỏe của worker lẫn độ tồn đọng của bảng.

Các chỉ số nên quan sát:

- Số row `PENDING` và `RETRY` đang chờ.
- Tuổi của row chưa gửi lâu nhất.
- Số row `PROCESSING` có lease hết hạn.
- Số row `UNKNOWN` chờ đối soát.
- Số row `DEAD` và lỗi phổ biến.
- Tỷ lệ Slack 429, lỗi quyền và lỗi mạng.
- Thời gian từ lúc tạo event tới lúc gửi thành công.
- Số lần retry trung bình và số lần lease bị thu hồi.

Không dùng `event_id`, email hoặc user ID làm label metrics có cardinality cao. Dùng các nhãn giới hạn như `destination_key`, `status`, `event_type` đã kiểm soát và `error_category`; chi tiết từng event nên nằm trong log hoặc bảng giao nhận.

Có chính sách dọn dẹp hoặc lưu trữ row `SENT` sau thời hạn phù hợp. Trước khi xóa, bảo đảm thông tin đối soát và audit đã được lưu theo yêu cầu. Không xóa row `UNKNOWN` hoặc `DEAD` chỉ để giảm kích thước bảng khi chưa có quy trình xử lý.

## 13. Kiểm thử transactional outbox

Kiểm thử quan trọng nhất là xác minh tính nguyên tử giữa dữ liệu nghiệp vụ và outbox.

| Tình huống | Kết quả mong đợi |
|---|---|
| Tạo ticket và insert outbox cùng transaction thành công | Cả ticket và outbox row được commit |
| Insert outbox thất bại | Transaction rollback cả ticket |
| Ticket validation thất bại trước commit | Không có ticket hoặc outbox row |
| Transaction rollback | Worker không nhìn thấy event chưa commit |
| Hai worker claim đồng thời | Mỗi row chỉ được một worker sở hữu tại một thời điểm |
| Worker crash sau claim | Lease hết hạn và row có thể được claim lại |
| Slack trả `ok:true` | Row chuyển `SENT` và lưu `channel`/`ts` |
| Slack trả HTTP 429 | Row chuyển `RETRY` theo `Retry-After` |
| Slack trả `missing_scope` | Row không retry vô hạn; chờ sửa quyền hoặc chuyển `DEAD` |
| Timeout sau khi Slack có thể đã đăng message | Row chuyển `UNKNOWN` và được đối soát |
| Worker cũ hoàn tất sau khi lease đã bị cấp lại | Claim token cũ không thể ghi đè kết quả worker mới |
| Hết số lần thử | Row chuyển `DEAD`, có thông tin lỗi cuối |

Integration test nên dùng database thật hoặc Testcontainers để kiểm tra transaction và `SKIP LOCKED` trên đúng loại database. Mock repository không đủ để chứng minh hai worker không claim cùng một row. Slack API nên được giả lập bằng HTTP mock server cho các phản hồi `ok:true`, `ok:false`, 429, 5xx và timeout; chỉ dùng workspace thử nghiệm cho một số kiểm tra end-to-end.

Một test crash quan trọng: giả lập Slack đã trả thành công nhưng worker dừng trước khi update row. Sau khi lease hết hạn, hệ thống phải thể hiện đúng rủi ro gửi lại và đưa job qua quy trình đối soát. Test này chứng minh thiết kế không tuyên bố exactly-once khi thực tế không thể bảo đảm.

## 14. Ví dụ luồng hoàn chỉnh cho cảnh báo hỗ trợ

Khi người dùng tạo ticket `SUP-2041`, `TicketApplicationService` lưu ticket và outbox row trong cùng transaction. Nếu transaction commit, publisher sẽ nhìn thấy event `ticket_created`; nếu transaction rollback, không có message nào được gửi.

Worker claim row bằng `FOR UPDATE SKIP LOCKED`, gắn lease và `lock_token`, rồi commit. Sau đó worker resolve `support-alert` thành conversation ID đã cấu hình và gọi `chat.postMessage` bằng bot token có `chat:write`. Nếu Slack trả `ok:true`, worker lưu channel ID, `ts`, thời điểm gửi và chuyển row sang `SENT` bằng update có điều kiện theo claim token.

Nếu Slack trả HTTP 429, worker đọc `Retry-After`, đặt trạng thái `RETRY` và `next_attempt_at`. Nếu bot chưa tham gia channel riêng tư, worker ghi nhận lỗi quyền và chuyển row sang trạng thái chờ sửa cấu hình hoặc `DEAD`; nó không gửi ticket sang channel công khai. Nếu request timeout sau khi có thể đã được Slack xử lý, worker chuyển row sang `UNKNOWN`; một quy trình đối soát tìm message theo `event_id` hoặc chuyển cho người vận hành trước khi quyết định gửi lại.

Khi ticket được cập nhật, ứng dụng tạo event mới với ID riêng. Nếu cần nối tiếp thông báo trước trong thread, payload có thể mang tham chiếu tới conversation ID và timestamp gốc đã lưu. Delivery record mới vẫn được quản lý độc lập; lỗi gửi cập nhật không làm mất trạng thái của message gốc.

## Tài liệu tham khảo

- [Transactional Outbox pattern — microservices.io](https://microservices.io/patterns/data/transactional-outbox.html)
- [Spring Framework: Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [PostgreSQL: SELECT and `SKIP LOCKED`](https://www.postgresql.org/docs/current/sql-select.html)
- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: Web API rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)

## Kết luận

Transactional outbox ghi sự kiện cần thông báo trong cùng transaction với thay đổi nghiệp vụ, nhờ đó ứng dụng không mất ý định gửi khi database commit nhưng Slack tạm thời không khả dụng. Publisher claim row trong transaction ngắn, gọi Slack bên ngoài transaction và lưu kết quả bằng claim token để worker đồng thời không ghi đè nhau. Thiết kế này thường cung cấp at-least-once; timeout hoặc crash sau khi Slack đã đăng message vẫn có thể tạo bản sao khi retry. Hãy phân loại `SENT`, `RETRY`, `DEAD` và `UNKNOWN`, tuân thủ `Retry-After`, đối soát kết quả chưa xác định và theo dõi outbox như một hàng đợi vận hành thực sự.
