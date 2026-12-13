# Event ID, retry header và xử lý sự kiện lặp

Slack Events API có thể gửi lại cùng một sự kiện nếu ứng dụng không xác nhận nhận được request đúng hạn hoặc trả về lỗi. Một sự kiện vì vậy có thể tới endpoint nhiều lần, dù nó chỉ đại diện cho một thay đổi đã xảy ra một lần trong workspace. Nếu mỗi lần nhận đều chạy nghiệp vụ, ứng dụng có thể gửi nhiều Slack message, tạo nhiều ticket hoặc cập nhật dữ liệu lặp.

Để xử lý đúng, hãy dùng `event_id` làm khóa nhận diện sự kiện, lưu sự kiện vào inbox có unique constraint trước khi ACK, và xử lý nghiệp vụ theo cách idempotent. Các header `x-slack-retry-num` và `x-slack-retry-reason` cho biết Slack đang gửi lại lần thứ mấy và vì sao lần trước thất bại; chúng hữu ích cho chẩn đoán nhưng không thay thế event ID. Với Socket Mode, `envelope_id` dùng để ACK một envelope, còn `event_id` bên trong payload vẫn là khóa dedup của sự kiện.

Trong module SUPPORT_NOTIFICATION_SLACK, quy trình này giúp ứng dụng Java/Spring nhận Events API hoặc Socket Mode ổn định, tránh chạy lặp nghiệp vụ khi Slack retry, đồng thời giữ được thông tin cần thiết để theo dõi và khôi phục các event bị lỗi.

## 1. Vì sao Slack có thể gửi cùng một event nhiều lần?

Với HTTP Request URL, Slack yêu cầu ứng dụng phản hồi HTTP 2xx trong vòng ba giây. Nếu endpoint không phản hồi kịp, trả lỗi hoặc Slack không kết nối được, Slack xem lần giao đó là thất bại và có thể retry. Lý do thường gặp:

- Endpoint xử lý nghiệp vụ đồng bộ quá lâu.
- Database, queue hoặc dịch vụ nội bộ bị chậm.
- Ứng dụng trả HTTP 4xx/5xx.
- DNS, TLS hoặc network khiến Slack không kết nối được.
- Server nhận request nhưng response bị mất trên đường về.
- Pod restart hoặc bị dừng trong lúc xử lý.

Ví dụ, một thành viên đăng message trong channel. Slack gửi event tới ứng dụng. Ứng dụng bắt đầu gọi một dịch vụ phân tích mất tám giây. Slack không nhận được HTTP 2xx trong ba giây nên gửi lại event. Nếu lần đầu vẫn tiếp tục chạy, hai request có thể cùng thực hiện một nghiệp vụ.

Đây là lý do endpoint nhận event nên ACK nhanh sau khi đã lưu bền vững dữ liệu cần xử lý. Phần công việc tốn thời gian được chuyển cho worker chạy nền.

## 2. `event_id` nhận diện một sự kiện, không nhận diện một lần giao

Trong payload `event_callback`, Slack cung cấp một số trường ở lớp ngoài:

| Trường | Ý nghĩa | Dùng để |
|---|---|---|
| `event_id` | Định danh duy nhất của sự kiện cụ thể; Slack mô tả là duy nhất trên toàn bộ workspace | Dedup và idempotency |
| `event_time` | Thời điểm event được dispatch, dạng Unix epoch seconds | Quan sát độ trễ và sắp xếp gần đúng |
| `event_context` | Context dùng để tra cứu các authorization mà event có thể nhìn thấy | Xử lý authorization context |
| `team_id` | Workspace liên quan, nếu có | Phân vùng dữ liệu và định tuyến |
| `api_app_id` | Slack app nhận event | Xác định cấu hình tích hợp |

`event_id` vẫn giữ nguyên khi Slack retry cùng một event. Vì vậy, nếu nhận hai request có cùng `event_id`, đó là hai lần giao của cùng một sự kiện và chỉ một lần được phép tạo hiệu ứng nghiệp vụ.

Ví dụ rút gọn:

~~~json
{
  "type": "event_callback",
  "team_id": "T0123456789",
  "api_app_id": "A0123456789",
  "event_id": "Ev123ABC456",
  "event_time": 1797142800,
  "event": {
    "type": "message",
    "channel": "C0123456789",
    "user": "U0123456789",
    "text": "Deploy completed",
    "ts": "1797142800.000100"
  }
}
~~~

Đây là payload minh họa. Không dùng `event.ts`, `event_time` hoặc `event_context` thay cho `event_id` để dedup:

- `event.ts` thường là timestamp của message hoặc đối tượng nghiệp vụ, không phải khóa lần giao event.
- `event_time` là thời điểm dispatch, không phải ID duy nhất.
- `event_context` mô tả context authorization, không đại diện một event riêng.
- `event_id` là khóa ổn định cho event callback đó.

Slack mô tả `event_id` là duy nhất trên tất cả workspace. Với database phục vụ nhiều Slack app, có thể đặt unique constraint (`api_app_id`, `event_id`) để giới hạn phạm vi tích hợp và tránh trộn dữ liệu giữa các app. Nếu một database chỉ lưu event của một app, `event_id` riêng cũng đủ theo hợp đồng của Slack.

Không tạo khóa từ nội dung message, user ID, channel ID và timestamp bằng cách nối chuỗi. Hai event hợp lệ có thể có nội dung giống nhau nhưng vẫn là hai hành động khác nhau; ngược lại, một event được retry có thể có cùng nội dung nhưng cần được nhận diện bằng ID gốc.

## 3. Retry headers của HTTP Events API

Khi Slack retry một event tới Request URL, request có thể kèm hai header:

| Header | Ví dụ | Ý nghĩa |
|---|---|---|
| `x-slack-retry-num` | `1`, `2`, `3` | Số thứ tự lần retry |
| `x-slack-retry-reason` | `http_timeout` | Nguyên nhân Slack retry |

Các giá trị `x-slack-retry-reason` được Slack công bố gồm:

| Giá trị | Ý nghĩa |
|---|---|
| `http_timeout` | Endpoint mất hơn ba giây để phản hồi lần giao trước |
| `too_many_redirects` | Slack gặp quá số redirect được phép |
| `connection_failed` | Slack không kết nối được tới endpoint, ví dụ DNS hoặc host không truy cập được |
| `ssl_error` | Slack không xác minh được chứng thư SSL/TLS |
| `http_error` | Endpoint trả về HTTP status ngoài nhóm 2xx được chấp nhận |
| `unknown_error` | Một lỗi giao event không thuộc nhóm đã phân loại |

Lịch retry thông thường của Slack được mô tả như sau:

1. Retry đầu tiên được gửi gần như ngay lập tức.
2. Retry thứ hai được gửi sau khoảng một phút.
3. Retry thứ ba và cuối cùng được gửi sau khoảng năm phút.

Giá trị `x-slack-retry-num` lần lượt là `1`, `2`, `3`. Đây là số lần Slack đã retry event, không phải số attempt xử lý nội bộ của ứng dụng.

Header retry giúp trả lời câu hỏi “vì sao request này được gửi lại?”. Nó không trả lời câu hỏi “event này đã được xử lý chưa?”. Chỉ `event_id` cùng trạng thái inbox của ứng dụng mới trả lời được câu hỏi thứ hai.

Không viết logic kiểu `if retry-num > 0 then skip`. Nếu lần giao đầu tiên bị mất trước khi ứng dụng lưu event, lần retry có thể là lần đầu tiên ứng dụng thực sự nhìn thấy nó. Ngược lại, request không có retry header vẫn có thể là duplicate do replay nội bộ hoặc do một tầng proxy.

## 4. ACK trong ba giây và lưu event trước khi xác nhận

Một endpoint HTTP nên làm các bước tối thiểu sau:

1. Đọc raw request body và xác minh chữ ký Slack.
2. Parse envelope ở mức cần thiết để nhận diện loại payload và `event_id`.
3. Ghi event vào inbox bền vững bằng thao tác insert idempotent.
4. Ghi outbox/job để worker xử lý sau commit.
5. Trả HTTP 200 càng sớm càng tốt.

Không gọi Slack Web API, không gửi email, không tải file và không chạy nghiệp vụ nặng trước ACK. Những việc đó có thể được worker thực hiện sau.

Thứ tự này quan trọng. Nếu ứng dụng trả 200 trước khi event được ghi bền vững, process có thể crash ngay sau ACK và Slack sẽ không retry vì nó đã nhận xác nhận. Event khi đó có thể bị mất khỏi hệ thống.

Nếu database hoặc queue bền vững không thể nhận event, không trả 200 giả. Hãy trả lỗi phù hợp để Slack có thể retry theo chính sách của nó. Cần bảo đảm request vẫn được xác minh và xử lý trong giới hạn thời gian ba giây.

### Xác minh request trước khi dedup

Với HTTP mode, hãy xác minh `X-Slack-Signature` bằng Signing Secret trên raw body và `X-Slack-Request-Timestamp` trước khi ghi event. Không tin `event_id` hoặc retry headers từ một request chưa xác thực.

Chữ ký Slack sử dụng HMAC SHA-256 với chuỗi cơ sở có dạng `v0:{timestamp}:{raw_body}`. Kiểm tra timestamp để hạn chế replay request cũ và so sánh chữ ký theo cách constant-time. Không parse rồi serialize lại JSON trước khi xác minh vì byte body có thể thay đổi.

Socket Mode dùng kết nối WebSocket đã được xác thực bằng app-level token và không yêu cầu quy trình xác minh chữ ký HTTP cho từng envelope. Tuy vậy, ứng dụng vẫn phải kiểm tra cấu trúc payload và kiểm soát quyền truy cập dữ liệu theo workspace/installation.

## 5. Thiết kế bảng inbox với unique constraint

Không dùng quy trình “SELECT xem event_id đã tồn tại chưa, nếu chưa thì INSERT”. Hai request đồng thời có thể cùng SELECT thấy chưa tồn tại rồi cùng chạy nghiệp vụ. Đây là race condition.

Hãy để database quyết định tính duy nhất bằng unique constraint:

~~~sql
CREATE TABLE slack_event_inbox (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    api_app_id VARCHAR(80) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    team_id VARCHAR(80),
    event_type VARCHAR(120) NOT NULL,
    event_time BIGINT,
    retry_num INTEGER,
    retry_reason VARCHAR(80),
    payload_hash VARCHAR(64) NOT NULL,
    payload_json JSONB NOT NULL,
    status VARCHAR(24) NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    processed_at TIMESTAMPTZ,
    last_error_code VARCHAR(120),
    UNIQUE (api_app_id, event_id)
);

CREATE INDEX idx_slack_event_inbox_pending
    ON slack_event_inbox (status, received_at);
~~~

`payload_hash` có thể là SHA-256 của raw body để phát hiện trường hợp cùng event ID nhưng payload khác nhau. `payload_json` chứa dữ liệu cần xử lý; cần chính sách retention, quyền truy cập và bảo vệ dữ liệu phù hợp.

Khi nhận request, insert theo kiểu conflict-safe:

~~~sql
INSERT INTO slack_event_inbox (
    api_app_id,
    event_id,
    team_id,
    event_type,
    event_time,
    retry_num,
    retry_reason,
    payload_hash,
    payload_json,
    status,
    received_at
)
VALUES (
    :api_app_id,
    :event_id,
    :team_id,
    :event_type,
    :event_time,
    :retry_num,
    :retry_reason,
    :payload_hash,
    CAST(:payload_json AS JSONB),
    'RECEIVED',
    CURRENT_TIMESTAMP
)
ON CONFLICT (api_app_id, event_id) DO NOTHING
RETURNING id;
~~~

Nếu insert trả về ID, đây là lần đầu inbox nhận event trong phạm vi app; ứng dụng có thể tạo outbox record trong cùng transaction. Nếu không có row được trả về, event đã tồn tại và request hiện tại là duplicate. Không tạo outbox hoặc chạy nghiệp vụ lần nữa.

Với database khác PostgreSQL, dùng cú pháp upsert/ignore tương đương. Điều bắt buộc là unique constraint được thực thi ở database, không chỉ kiểm tra ở Java.

## 6. Transactional inbox và outbox

Để tránh trường hợp inbox được ghi nhưng job xử lý không được đưa vào queue, ghi inbox và outbox trong cùng database transaction:

~~~sql
CREATE TABLE slack_event_outbox (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    inbox_id BIGINT NOT NULL REFERENCES slack_event_inbox(id),
    message_type VARCHAR(120) NOT NULL,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ,
    UNIQUE (inbox_id, message_type)
);
~~~

Luồng nhận event:

~~~mermaid
sequenceDiagram
    participant Slack
    participant API as Spring endpoint
    participant DB as Database
    participant Worker as Event worker
    participant Biz as Business service

    Slack->>API: event_callback + event_id
    API->>API: Verify signature and parse
    API->>DB: Insert inbox by unique event_id
    alt New event
        API->>DB: Insert outbox in same transaction
    else Duplicate event
        DB-->>API: Unique conflict, existing event
    end
    DB-->>API: Commit
    API-->>Slack: HTTP 200 OK
    Worker->>DB: Claim pending outbox
    Worker->>Biz: Process event idempotently
    Worker->>DB: Mark inbox/outbox processed
~~~

Publisher có thể đọc outbox và đẩy message vào broker. Nếu publish thành công nhưng publisher crash trước khi đánh dấu `PUBLISHED`, nó có thể publish lại. Vì vậy worker phía sau vẫn cần idempotency dựa trên inbox/event ID. Outbox bảo đảm không mất việc giữa transaction nhận event và thao tác phát job; nó không tự tạo exactly-once delivery qua mọi hệ thống.

Với hệ thống nhỏ, worker có thể poll trực tiếp inbox `RECEIVED` thay vì dùng broker. Dù chọn cách nào, chỉ đánh dấu `PROCESSED` sau khi các thay đổi nghiệp vụ cần thiết đã commit.

## 7. Ví dụ Spring Boot: nhận HTTP event và ACK nhanh

Ví dụ controller dưới đây minh họa ranh giới HTTP. Các lớp `SlackSignatureVerifier` và `SlackEventInboxService` là thành phần nội bộ của ứng dụng:

~~~java
@RestController
@RequestMapping("/slack")
public class SlackEventsController {
    private final SlackSignatureVerifier signatureVerifier;
    private final SlackEventInboxService inboxService;
    private final ObjectMapper objectMapper;

    public SlackEventsController(
            SlackSignatureVerifier signatureVerifier,
            SlackEventInboxService inboxService,
            ObjectMapper objectMapper) {
        this.signatureVerifier = signatureVerifier;
        this.inboxService = inboxService;
        this.objectMapper = objectMapper;
    }

    @PostMapping(
            path = "/events",
            consumes = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<?> receive(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
            @RequestHeader("X-Slack-Signature") String signature,
            @RequestHeader(value = "X-Slack-Retry-Num", required = false)
                    String retryNum,
            @RequestHeader(value = "X-Slack-Retry-Reason", required = false)
                    String retryReason) throws IOException {

        if (!signatureVerifier.isValid(rawBody, timestamp, signature)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        JsonNode root = objectMapper.readTree(rawBody);
        String payloadType = root.path("type").asText();

        if ("url_verification".equals(payloadType)) {
            return ResponseEntity.ok(Map.of(
                    "challenge",
                    root.path("challenge").asText()));
        }

        if (!"event_callback".equals(payloadType)) {
            return ResponseEntity.ok().build();
        }

        String eventId = root.path("event_id").asText();
        if (eventId.isBlank()) {
            return ResponseEntity.badRequest().build();
        }

        String appId = root.path("api_app_id").asText();
        String teamId = root.path("team_id").asText();
        String eventType = root.path("event").path("type").asText();
        long eventTime = root.path("event_time").asLong();

        inboxService.accept(
                appId,
                eventId,
                teamId,
                eventType,
                eventTime,
                retryNum,
                retryReason,
                rawBody);

        return ResponseEntity.ok().build();
    }
}
~~~

Controller không gọi business handler trực tiếp. `inboxService.accept` nên là một method `@Transactional`: insert inbox theo unique key và chỉ insert outbox nếu event mới. Nếu transaction commit thất bại, exception được chuyển thành HTTP 5xx để Slack có cơ hội retry. Nếu event đã tồn tại, service kết thúc bình thường và controller trả 200.

Trong code production, cần xử lý riêng payload control như `url_verification`, giới hạn kích thước body, validate `api_app_id`, kiểm tra event type đã subscribe và kiểm soát lỗi parse. Không trả stack trace hoặc nội dung payload ra response.

## 8. Service nhận event: chỉ tạo outbox cho event mới

Một interface repository có thể trả về kết quả insert:

~~~java
public interface SlackEventInboxRepository {
    Optional<Long> insertIfAbsent(
            SlackEventRecord event);
}

@Service
public class SlackEventInboxService {
    private final SlackEventInboxRepository inbox;
    private final SlackEventOutboxRepository outbox;
    private final PayloadHasher payloadHasher;

    public SlackEventInboxService(
            SlackEventInboxRepository inbox,
            SlackEventOutboxRepository outbox,
            PayloadHasher payloadHasher) {
        this.inbox = inbox;
        this.outbox = outbox;
        this.payloadHasher = payloadHasher;
    }

    @Transactional
    public void accept(
            String appId,
            String eventId,
            String teamId,
            String eventType,
            long eventTime,
            String retryNum,
            String retryReason,
            byte[] rawBody) {

        SlackEventRecord event = SlackEventRecord.from(
                appId,
                eventId,
                teamId,
                eventType,
                eventTime,
                retryNum,
                retryReason,
                payloadHasher.sha256(rawBody),
                rawBody);

        Optional<Long> insertedId = inbox.insertIfAbsent(event);

        if (insertedId.isPresent()) {
            outbox.insertIfAbsent(insertedId.get(), "PROCESS_SLACK_EVENT");
        }
    }
}
~~~

Đây là ví dụ về ranh giới transaction; kiểu record, JSON mapping và câu lệnh insert cần được triển khai theo database thực tế. Unique constraint vẫn là cơ chế chống race chính. Không dùng `synchronized` trong service để thay thế unique key vì các pod khác nhau không chia sẻ monitor.

Nếu event ID đã tồn tại nhưng `payload_hash` khác, không xử lý payload thứ hai như event mới. Ghi một diagnostic anomaly an toàn, giữ event gốc và điều tra. Một event ID ổn định mà payload thay đổi bất ngờ có thể chỉ ra lỗi parser, sai scope dữ liệu hoặc vấn đề tích hợp.

## 9. Worker phải idempotent ở tầng nghiệp vụ

Dedup inbox chỉ bảo đảm một event ID tạo một inbox record. Nó chưa tự bảo đảm mọi side effect của business handler chỉ xảy ra một lần.

Ví dụ handler nhận event `message.channels` và tạo một ticket:

- Nếu worker tạo ticket rồi crash trước khi đánh dấu inbox `PROCESSED`, worker sẽ chạy lại.
- Nếu lần chạy thứ hai không có unique key cho ticket nguồn, nó có thể tạo ticket thứ hai.
- Nếu handler gửi `chat.postMessage` rồi crash trước khi lưu kết quả, retry có thể đăng message trùng.

Do đó, từng side effect cần khóa idempotency riêng:

| Side effect | Khóa idempotency gợi ý |
|---|---|
| Tạo ticket từ event | (`event_id`, `action_type`) |
| Ghi audit record | (`event_id`, `audit_kind`) |
| Tạo notification delivery | (`event_id`, `destination_key`, `notification_type`) |
| Cập nhật trạng thái domain | `event_id` cùng version/transition guard |
| Gửi message ra Slack | Delivery ID nội bộ và quy trình xử lý kết quả `UNKNOWN` |

Nếu handler chỉ cập nhật database, có thể ghi thay đổi domain và đánh dấu inbox processed trong cùng transaction. Nếu handler gọi provider ngoài như Slack, email hoặc hệ thống ticket, không thể gộp side effect đó vào transaction database; hãy tạo outbox/delivery record riêng và xử lý trạng thái chưa xác định.

Idempotency là tính chất của hành động nghiệp vụ. `event_id` là đầu vào tốt để tạo khóa, nhưng mỗi loại hành động có thể cần một khóa con để cho phép cùng event tạo nhiều tác động hợp lệ khác nhau.

## 10. Không dùng retry header làm khóa dedup

Một cách làm sai thường gặp:

~~~java
if (retryNum != null) {
    return; // Bỏ qua mọi request retry
}
~~~

Điều này có thể làm mất event. Slack có thể retry vì lần trước endpoint timeout trước khi ghi inbox; request retry lúc đó là cơ hội đầu tiên ứng dụng nhận event bền vững.

Cách đúng:

1. Xác minh request.
2. Lấy `event_id`.
3. Thử insert inbox theo unique key.
4. Nếu mới, tạo outbox.
5. Nếu đã tồn tại, không chạy lại nghiệp vụ.
6. Lưu retry number/reason như metadata của lần giao để quan sát.

Retry header giúp đo chất lượng endpoint. Ví dụ, nếu phần lớn request có `x-slack-retry-reason=http_timeout`, endpoint hoặc bước ghi inbox đang vượt ngưỡng ba giây. Nếu lý do là `connection_failed` hoặc `ssl_error`, cần điều tra DNS, firewall, certificate và khả năng truy cập endpoint.

Không dùng `retry_num` làm `attempt_no` của worker. Slack retry delivery tới endpoint; worker retry xử lý nội bộ là hai chuỗi độc lập và có thể không cùng số lần thử.

## 11. ACK duplicate event như thế nào?

Nếu event ID đã có trong inbox và transaction trước đã commit, hãy trả HTTP 200. Slack chỉ cần biết ứng dụng đã nhận event; không cần xử lý lại event đã được lưu.

Các trường hợp:

| Tình huống | Hành động endpoint |
|---|---|
| Event mới, insert inbox + outbox commit thành công | HTTP 200 |
| Event đã tồn tại, inbox đã được lưu | HTTP 200, không tạo outbox mới |
| Database không khả dụng, không lưu được event mới | HTTP 5xx để Slack có thể retry |
| Chữ ký không hợp lệ | Từ chối request, không ghi inbox |
| Payload `url_verification` hợp lệ | Trả challenge theo handshake |
| Payload hợp lệ nhưng event type không được xử lý | ACK theo policy và ghi nhận loại event đã bỏ qua |
| Event ID thiếu trong một `event_callback` không hợp lệ | Không tạo khóa dedup giả; ghi diagnostic và xử lý theo policy lỗi payload |

Không trả 500 chỉ vì business handler phía sau đang lỗi nếu inbox/outbox đã được commit an toàn. Nếu trả 500, Slack sẽ gửi lại event dù ứng dụng đã nhận nó; dedup vẫn ngăn side effect lặp, nhưng sẽ làm tăng lưu lượng và retry không cần thiết.

Slack cho phép gửi header response `x-slack-no-retry: 1` cùng một response không phải 200 để yêu cầu không giao lại event cụ thể đó. Chỉ dùng khi ứng dụng chủ động quyết định bỏ event và đã có lý do vận hành rõ ràng. Không dùng header này để che lỗi database hoặc lỗi xử lý tạm thời.

## 12. Socket Mode: phân biệt `envelope_id` và `event_id`

Socket Mode chuyển event qua WebSocket thay vì HTTP Request URL. Một envelope thường có cấu trúc:

~~~json
{
  "type": "events_api",
  "envelope_id": "dbdd0ef3-1543-4f94-bfb4-133d0e6c1545",
  "accepts_response_payload": false,
  "payload": {
    "type": "event_callback",
    "api_app_id": "A0123456789",
    "event_id": "Ev123ABC456",
    "event": {
      "type": "message",
      "channel": "C0123456789",
      "text": "Deploy completed"
    }
  }
}
~~~

Hai ID có mục đích khác nhau:

- `envelope_id`: nhận diện envelope hiện tại trên Socket Mode và được dùng trong ACK gửi ngược qua WebSocket.
- `event_id`: nhận diện sự kiện Events API bên trong payload và được dùng để dedup nghiệp vụ.

ACK của Socket Mode phải chứa đúng `envelope_id` nhận được:

~~~java
SocketModeResponse ack = AckResponse.builder()
        .envelopeId(envelope.getEnvelopeId())
        .build();

client.sendSocketModeResponse(ack);
~~~

Ví dụ dùng primitive Java Slack SDK; import và tên kiểu cụ thể phụ thuộc phiên bản SDK. Với Socket Mode, hãy ACK trong ba giây. Nếu ứng dụng xử lý nhiều công việc, persist event vào inbox/outbox trước rồi ACK, sau đó để worker xử lý.

Không dùng `envelope_id` làm unique key cho inbox. Nó thuộc giao thức vận chuyển; event có thể được đóng gói trong envelope khác khi giao lại. Khóa nghiệp vụ vẫn là `payload.event_id`.

Socket Mode có thể có nhiều WebSocket connection hoạt động cùng lúc và Slack có thể gửi payload qua bất kỳ connection nào. Vì vậy, nếu nhiều instance cùng kết nối, inbox và unique constraint phải dùng database hoặc store dùng chung. Một map trong bộ nhớ của từng pod không đủ để chống duplicate toàn cụm.

## 13. Retry và reconnect trong Socket Mode

Socket Mode không dùng HTTP status response của Request URL để ACK; ứng dụng gửi một response envelope qua WebSocket. Nếu không ACK, Slack có thể xem lần giao là thất bại và retry theo cơ chế Events API.

Một số SDK biểu diễn metadata retry của Socket Mode thành các trường như `retry_attempt` và `retry_reason`; adapter có thể chuyển chúng thành metadata tương đương với HTTP retry headers. Cách truy cập cụ thể phụ thuộc SDK và phiên bản đang dùng. Nếu metadata có mặt, lưu để chẩn đoán. Nếu không có, dedup vẫn phải hoạt động nhờ event ID.

Khi WebSocket disconnect hoặc được yêu cầu refresh:

- Kết nối lại bằng URL mới lấy qua `apps.connections.open` theo hướng dẫn SDK.
- Không giả định chỉ một connection sẽ nhận một loại event cụ thể.
- ACK envelope đã nhận trong thời gian yêu cầu.
- Persist event trước khi ACK nếu cần bảo đảm worker có thể xử lý sau restart.
- Dùng inbox dùng chung để tránh hai connection hoặc hai pod xử lý cùng event.
- Theo dõi số lần reconnect và độ dài thời gian mất kết nối.

Reconnect không phải retry của một business event. Đó là phục hồi transport. Khi event được Slack giao lại sau sự cố kết nối, cùng một `event_id` vẫn phải được dedup.

## 14. Delayed Events và giới hạn retry

Slack mô tả ba lần retry mặc định cho event không được ACK thành công. Tài liệu cũng có tùy chọn Delayed Events trong phần Event Subscriptions: khi bật, Slack có thể tiếp tục thử giao theo chu kỳ hàng giờ trong 24 giờ sau ba lần retry đầu. Mặc định, Slack không cố giao event đã trễ hơn hai giờ; khi bật Delayed Events, Slack có thể thử giao các event trễ bất kể độ trễ đó.

Đây là cơ chế bổ sung phía Slack, không thay thế inbox bền vững của ứng dụng:

- Không giả định Delayed Events đã được bật cho mọi app.
- Không xóa dedup record ngay sau ba lần retry mặc định.
- Giữ event ID tombstone đủ lâu để bao phủ cửa sổ retry, delayed replay và replay nội bộ mà ứng dụng hỗ trợ.
- Nếu event quá cũ so với chính sách nghiệp vụ, có thể ACK và đánh dấu `IGNORED_EXPIRED` sau khi ghi nhận, thay vì chạy một hành động đã lỗi thời.
- Có thể dùng `event_time` để đánh giá tuổi event, nhưng không dùng nó làm khóa dedup.

Slack Events API là hệ thống best-effort. Retry hữu hạn không đồng nghĩa bảo đảm giao event exactly-once hoặc bảo đảm mọi event luôn được giao thành công. Ứng dụng cần theo dõi event gap và có quy trình khôi phục khi nghiệp vụ yêu cầu.

## 15. Giới hạn tốc độ event và `app_rate_limited`

Slack công bố giới hạn event delivery tối đa 30.000 event trên mỗi workspace/team, mỗi app trong 60 phút. Nếu app vượt giới hạn, Slack có thể gửi `app_rate_limited` event để thông báo workspace và phút bị giới hạn.

Đây là payload điều khiển riêng với các trường như `team_id`, `api_app_id` và `minute_rate_limited`; không giả định nó có `event_id` hoặc cấu trúc `event_callback`. Hãy xử lý nó như tín hiệu vận hành riêng, có thể dedup theo app, workspace và phút bị giới hạn.

Đây là một tín hiệu rate limit của luồng inbound event, khác với retry của một event riêng lẻ:

- `x-slack-retry-num` cho biết một event cụ thể đã được retry.
- `app_rate_limited` cho biết app/workspace đã vượt mức event delivery.
- `Retry-After` trong Web API là tín hiệu điều tiết request outbound, không phải cách xử lý retry của Events API inbound.

Khi nhận tín hiệu `app_rate_limited`, giảm subscriptions không cần thiết, xử lý backlog, đo throughput và xem lại cách filter event. Chỉ subscribe những event cần cho use case; không dùng Events API để thu thập mọi thay đổi nếu ứng dụng chỉ cần một nhóm event nhỏ.

## 16. Ordering và event đến muộn

Dedup theo event ID không đảm bảo thứ tự event. Một event cũ có thể tới sau event mới vì retry, queue backlog, reconnect hoặc xử lý song song.

Nếu nghiệp vụ cần thứ tự:

- Partition worker theo workspace + channel, hoặc theo entity nghiệp vụ.
- Dùng timestamp/version của đối tượng để từ chối cập nhật cũ ghi đè dữ liệu mới.
- Với message, lưu `ts` và `thread_ts` đúng kiểu chuỗi Slack cung cấp.
- Không so sánh `event_time` như một sequence tuyệt đối cho mọi event; đây là thời điểm dispatch, không phải thứ tự commit của domain.
- Nếu event có version nghiệp vụ hoặc sequence riêng, ưu tiên trường đó.

Ví dụ một event `message_changed` cũ đến sau event mới có thể ghi đè nội dung mới nếu handler chỉ thực hiện update không điều kiện. Hãy kiểm tra version hoặc thời điểm của đối tượng trước khi cập nhật. Việc hai event có event ID khác nhau nghĩa là hai event khác nhau, không có nghĩa chúng luôn phải được áp dụng theo thứ tự nhận.

## 17. Lưu payload và thông tin retry an toàn

Payload Slack có thể chứa message text, user ID, channel ID, thông tin file hoặc metadata riêng tư. Chỉ lưu trường cần thiết cho việc xử lý và tuân thủ chính sách retention.

Thông tin phù hợp để lưu:

- `api_app_id`, `event_id`, `team_id`, event type.
- `event_time`, `received_at`, `processed_at`.
- `x-slack-retry-num`, `x-slack-retry-reason` nếu có.
- Payload hash và trạng thái xử lý.
- Correlation ID của worker, attempt count và lỗi đã làm sạch.

Không log Signing Secret, bot token, app-level token, Authorization header hoặc toàn bộ payload nếu chứa dữ liệu nhạy cảm. Nếu lưu raw JSON để xử lý lại, mã hóa khi cần, giới hạn quyền đọc và đặt retention rõ ràng.

Retry header là metadata đầu vào từ request đã xác minh. Lưu đúng giá trị để phân tích, nhưng không cho nó quyết định quyền truy cập hoặc loại hành động nghiệp vụ.

## 18. Kiểm thử dedup và retry

Dùng database thật hoặc Testcontainers để kiểm tra unique constraint và concurrency. Một fake repository trong một JVM không đủ chứng minh hai pod không thể insert cùng event.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Nhận event lần đầu | Một inbox record và một outbox record |
| Nhận lại cùng `event_id`, retry header = 1 | ACK 200, không tạo outbox thứ hai |
| Nhận cùng event đồng thời từ hai request | Unique constraint chỉ cho một inbox record |
| Request đầu timeout trước khi commit | Slack retry có thể insert event thành công |
| Request đầu commit nhưng response bị mất | Retry được dedup và ACK 200 |
| Database unavailable trước khi lưu | Không ACK 200 giả; Slack có thể retry |
| Worker crash sau khi commit inbox | Worker khác tiếp tục từ outbox |
| Worker crash sau side effect ngoài nhưng trước khi mark processed | Side effect có idempotency/delivery record riêng |
| Cùng event ID nhưng payload hash khác | Không chạy payload thứ hai; tạo anomaly diagnostic |
| HTTP request có signature sai | Không lưu inbox |
| Request timestamp quá cũ | Từ chối theo chính sách chống replay |
| `url_verification` | Trả challenge, không tạo event inbox |
| Socket Mode nhận envelope | ACK bằng `envelope_id`, dedup bằng `payload.event_id` |
| Event đến sai thứ tự | Version/ordering policy ngăn dữ liệu cũ ghi đè |
| Retry reason là `http_timeout` | Metric cho thấy endpoint ACK chậm |
| Retry reason là `connection_failed` hoặc `ssl_error` | Điều tra hạ tầng, DNS và TLS |
| Delayed Events replay cùng event | Unique key vẫn ngăn xử lý lặp |

Cần kiểm thử cả trường hợp duplicate tới các instance khác nhau. Dùng hai connection database độc lập và barrier trong test để tạo race thật; xác nhận chỉ một transaction tạo outbox.

## 19. Checklist triển khai

- [ ] Đọc `event_id` ở lớp ngoài của `event_callback`.
- [ ] Dùng `event_id` làm khóa idempotency của event.
- [ ] Không dùng `event.ts`, `event_time`, `event_context` hoặc retry number thay event ID.
- [ ] Lưu `x-slack-retry-num` và `x-slack-retry-reason` như metadata chẩn đoán.
- [ ] Hiểu các retry reason: `http_timeout`, `too_many_redirects`, `connection_failed`, `ssl_error`, `http_error`, `unknown_error`.
- [ ] Xác minh chữ ký HTTP trên raw body trước khi ghi inbox.
- [ ] Persist inbox/outbox trước khi ACK trong giới hạn ba giây.
- [ ] Có unique constraint ở database, không chỉ SELECT rồi INSERT.
- [ ] Duplicate đã commit được ACK 200 mà không tạo side effect lần nữa.
- [ ] Lỗi lưu trữ trước ACK không bị trả 200 giả.
- [ ] Worker xử lý nghiệp vụ idempotent và có retry nội bộ riêng.
- [ ] Side effect outbound có delivery ID và cơ chế reconciliation riêng.
- [ ] Socket Mode ACK bằng `envelope_id` nhưng dedup bằng `payload.event_id`.
- [ ] Nhiều HTTP instance hoặc Socket Mode connection dùng inbox chung.
- [ ] Đã quyết định retention phù hợp với retry và Delayed Events.
- [ ] Có metric cho duplicate, retry reason, ACK latency, backlog và app rate limit.
- [ ] Đã kiểm thử concurrency, crash, retry, signature, Socket Mode và event đến muộn.

`event_id` trả lời “đây là sự kiện nào”; retry header trả lời “Slack gửi lại vì lý do gì”; inbox/outbox trả lời “ứng dụng đã lưu và xử lý đến đâu”. Khi ba phần này được giữ riêng, ứng dụng Java/Spring có thể ACK nhanh, xử lý event lặp an toàn và chẩn đoán được cả lỗi giao nhận lẫn lỗi nghiệp vụ.

## Tài liệu Slack tham khảo

- [The Events API](https://docs.slack.dev/apis/events-api/)
- [Using HTTP Request URLs](https://docs.slack.dev/apis/events-api/using-http-request-urls/)
- [Using Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Events API guide for the Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/guides/events-api/)
