# Phản hồi sớm rồi chuyển công việc dài sang hàng đợi bền vững

Slack Events API và Socket Mode yêu cầu ứng dụng xác nhận đã nhận một sự kiện trong thời gian ngắn, thường là 3 giây. Trong khi đó, xử lý nghiệp vụ có thể cần truy vấn database, gọi nhiều dịch vụ nội bộ, tạo báo cáo hoặc gửi thêm thông báo Slack; các bước này có thể kéo dài hàng giây hoặc hàng phút. Nếu giữ request của Slack mở cho tới khi toàn bộ nghiệp vụ hoàn tất, ứng dụng dễ quá thời hạn, bị Slack gửi lại sự kiện và tạo ra xử lý trùng.

Thiết kế phù hợp là xác thực sự kiện, lưu công việc vào một hàng đợi bền vững rồi ACK Slack ngay sau khi việc lưu đã được xác nhận. Worker xử lý phần việc dài ở phía sau với retry, idempotency và dead-letter handling riêng. ACK chỉ có nghĩa ứng dụng đã nhận trách nhiệm xử lý sự kiện; nó không có nghĩa nghiệp vụ đã hoàn tất hoặc thông báo tiếp theo đã được gửi thành công.

```mermaid
flowchart TD
    A[Slack Event] --> B[HTTP Events API hoac Socket Mode]
    B --> C[Xac thuc va kiem tra envelope]
    C --> D[Deduplicate theo event_id]
    D --> E[Persist inbox/outbox hoac publish durable]
    E --> F{Da luu ben vung?}
    F -->|Chua| G[Khong ACK thanh cong; ghi nhan loi tiep nhan]
    F -->|Roi| H[ACK HTTP 200 hoac Socket envelope_id]
    H --> I[Worker lay job tu queue]
    I --> J[Xu ly nghiep vu va goi dich vu]
    J --> K{Ket qua}
    K -->|Thanh cong| L[Mark completed]
    K -->|Loi tam thoi| M[Retry co lich]
    K -->|Loi vinh vien| N[Dead-letter queue]
    M --> I
```

## 1. Vì sao phải ACK sớm?

Slack cần biết ứng dụng đã nhận request để quyết định có tiếp tục gửi lại hay không. Với Events API qua HTTP, ứng dụng cần trả response thành công trong khoảng 3 giây. Với Socket Mode, ứng dụng gửi acknowledgement chứa `envelope_id` trong khoảng thời gian tương tự. Nếu không xác nhận kịp, Slack có thể retry delivery.

Giữ request mở trong khi làm việc dài gây ra nhiều vấn đề:

- Truy vấn database chậm hoặc dịch vụ bên ngoài timeout khiến ACK quá hạn.
- Slack retry cùng sự kiện trong khi lần xử lý đầu vẫn đang chạy.
- Web server giữ request thread, làm giảm khả năng nhận các event mới.
- Một lỗi ở bước gửi thông báo downstream có thể khiến Slack nghĩ rằng ứng dụng chưa nhận event ban đầu.
- Nếu ứng dụng xử lý một event nhiều lần, có thể tạo ticket trùng, gửi nhiều message hoặc thực hiện hành động nghiệp vụ lặp.

ACK sớm tách hai vòng đời: vòng đời tiếp nhận từ Slack và vòng đời xử lý nội bộ. Vòng đầu cần ngắn, có kết quả rõ ràng; vòng sau có thể retry, theo dõi tiến độ và phục hồi sau restart.

## 2. ACK của Events API và Socket Mode khác nhau

Hai cách nhận event có cơ chế xác nhận khác nhau. Không dùng lẫn giao thức ACK của chúng.

| Nội dung | Events API qua HTTP | Socket Mode |
|---|---|---|
| Kênh nhận | Slack POST tới Request URL | WebSocket connection |
| Xác thực | Slack request signature trên raw HTTP body | App-level token và giao thức Socket Mode; xử lý envelope theo SDK |
| Định danh envelope | `event_id` trong event callback | `envelope_id` để ACK envelope; `event_id` trong payload event dùng dedup khi có |
| ACK | Trả HTTP 2xx, thường là HTTP 200 | Gửi Socket Mode response có `envelope_id` tương ứng |
| Thời hạn ACK | Khoảng 3 giây | Khoảng 3 giây |
| Công việc dài | Đưa vào queue bền vững trước khi trả 2xx | Đưa vào queue bền vững trước khi gửi ACK |

HTTP 200 không phải một message trả lời người dùng. Socket Mode ACK cũng chỉ xác nhận envelope đã được nhận. Nếu ứng dụng cần gửi phản hồi trong Slack, đó là một thao tác riêng bằng Web API, `response_url` hoặc cơ chế phù hợp với loại tương tác.

Với Events API, Slack có thể gửi header retry như `X-Slack-Retry-Num` và `X-Slack-Retry-Reason` khi delivery được thử lại. Hãy ghi nhận các header này để quan sát, nhưng không dùng chúng làm khóa idempotency. Cùng một event có thể được gửi lại với thông tin retry khác; `event_id` là định danh phù hợp hơn cho dedup event callback.

## 3. Những việc nên làm trong request tiếp nhận

Handler tiếp nhận chỉ nên thực hiện các bước cần thiết để quyết định có thể nhận trách nhiệm xử lý hay không:

1. Xác thực request hoặc envelope theo transport.
2. Kiểm tra kích thước, định dạng và loại payload.
3. Xử lý URL verification challenge ngay tại endpoint nếu Slack đang xác minh Request URL.
4. Lấy `event_id`, `team_id`, loại event và các metadata tối thiểu.
5. Kiểm tra event đã được tiếp nhận trước đó chưa.
6. Ghi event/inbox và công việc cần xử lý vào nguồn lưu bền vững.
7. Chỉ sau khi commit hoặc nhận durable publish confirmation mới ACK Slack.

Không thực hiện các việc sau trước ACK nếu chúng có thể kéo dài:

- Gọi `chat.postMessage`, `chat.update` hoặc nhiều Slack API method khác.
- Tải file, phân tích ảnh hoặc xử lý nội dung lớn.
- Gọi payment, CRM, ticketing hoặc hệ thống nghiệp vụ bên ngoài.
- Chạy truy vấn tổng hợp lớn hoặc tạo báo cáo.
- Chờ một thread pool có thể đã đầy.
- Thực hiện retry/backoff trong request thread.

Việc parse payload và kiểm tra quyền cơ bản vẫn có thể cần thiết trước khi nhận event. Tuy nhiên, chỉ lưu những gì worker cần; không biến handler thành một luồng nghiệp vụ đồng bộ dài.

## 4. Persist trước, ACK sau

Quy tắc quan trọng nhất là không ACK thành công khi event mới chỉ nằm trong bộ nhớ của tiến trình. Nếu ứng dụng trả HTTP 200 hoặc gửi Socket ACK rồi bị restart trước khi ghi queue, event có thể mất vĩnh viễn vì Slack đã được báo rằng delivery đã được nhận.

Có hai mẫu triển khai phổ biến:

| Mẫu | Thứ tự | Khi phù hợp |
|---|---|---|
| Publish trực tiếp vào durable broker | Publish message bền vững, nhận publisher confirm, sau đó ACK Slack | Broker có xác nhận publish rõ và thao tác đủ nhanh |
| Database inbox/outbox | Ghi inbox và outbox trong cùng transaction, commit, sau đó ACK Slack; publisher riêng chuyển outbox vào broker | Ứng dụng đã có database giao dịch và muốn kiểm soát tiếp nhận bền vững |

Với broker, xác nhận cần thể hiện message đã được broker nhận theo durability policy đang dùng. Chỉ gọi hàm `send()` hoặc `publish()` bất đồng bộ rồi ACK ngay có thể chưa đủ; future/publisher confirm có thể thất bại sau khi handler đã trả response.

Với inbox/outbox, handler ghi bản ghi trong database. Khi transaction commit thành công, event đã có bản lưu bền vững để worker hoặc publisher tiếp tục. Publisher có thể chuyển outbox sang broker sau đó; nếu publisher dừng, outbox vẫn còn để gửi lại.

## 5. Inbox/outbox giúp tránh khoảng trống giữa lưu và publish

Nếu handler ghi event vào database rồi publish broker bằng hai thao tác độc lập, có thể xảy ra hai lỗi:

- Database commit thành công nhưng publish thất bại: event nằm trong database nhưng worker không biết để xử lý.
- Publish thành công nhưng database transaction rollback: worker nhận một job không có bản ghi tiếp nhận tương ứng.

Transactional outbox giải quyết khoảng trống này bằng cách ghi event/inbox và bản ghi outbox trong cùng transaction. Một publisher nền đọc outbox chưa gửi, publish vào broker và đánh dấu đã publish sau khi nhận confirm. Publisher có thể gửi lặp nếu chết sau publish nhưng trước khi đánh dấu; worker vì vậy vẫn cần idempotency.

```mermaid
sequenceDiagram
    participant S as Slack
    participant A as Spring Ingress
    participant DB as Database
    participant P as Outbox Publisher
    participant Q as Durable Queue
    participant W as Worker
    S->>A: Event callback
    A->>DB: Insert inbox + outbox (transaction)
    DB-->>A: Commit OK
    A-->>S: HTTP 200 / Socket ACK
    P->>DB: Claim unpublished outbox
    P->>Q: Publish persistent job
    Q-->>P: Publisher confirm
    P->>DB: Mark outbox published
    Q->>W: Deliver job
    W->>DB: Mark processing/completed
```

Không cần giữ transaction database mở trong lúc gọi Slack hoặc broker. Transaction tiếp nhận chỉ nên ghi dữ liệu nhỏ và commit nhanh để nằm trong thời hạn ACK.

## 6. Xử lý URL verification challenge riêng

Khi cấu hình Events API Request URL, Slack có thể gửi payload `url_verification` chứa `challenge`. Đây không phải event nghiệp vụ cần đưa vào queue. Endpoint phải xác thực request theo quy trình Slack rồi trả challenge theo định dạng Slack yêu cầu ngay lập tức.

Ví dụ payload:

```json
{
  "token": "legacy-verification-token",
  "challenge": "sample-challenge-value",
  "type": "url_verification"
}
```

Với cấu hình hiện đại, xác thực request signature bằng Signing Secret; không dựa vào legacy `token` trong payload làm cơ chế xác thực chính. Sau khi xác thực, trả JSON chứa `challenge` với HTTP 200. Không đưa challenge vào outbox như một event callback.

Đối với `event_callback`, thực hiện persist/dedup rồi mới trả HTTP 200. Tách nhánh theo `type` giúp không ACK nhầm một challenge trước khi trả đúng response, hoặc đưa payload kiểm tra endpoint vào worker nghiệp vụ.

## 7. Xác thực Events API trước khi persist

Với HTTP Events API, xác thực chữ ký trên raw body trước khi tin `team_id`, `event_id` hoặc nội dung event. Quy trình cơ bản:

1. Đọc raw request body nguyên vẹn.
2. Lấy `X-Slack-Request-Timestamp` và `X-Slack-Signature`.
3. Tạo base string `v0:{timestamp}:{rawBody}`.
4. Tính HMAC-SHA256 bằng Signing Secret.
5. So sánh chữ ký bằng phép so sánh constant-time.
6. Từ chối timestamp quá cũ theo cửa sổ chống replay (thường khoảng 5 phút).
7. Parse JSON và validate envelope sau khi signature hợp lệ.

Không parse JSON rồi serialize lại trước khi tính chữ ký vì byte body có thể thay đổi. Không ghi Signing Secret, header xác thực hoặc raw payload nhạy cảm vào log.

Socket Mode có cơ chế xác thực và kết nối riêng. Ứng dụng dùng App-Level Token có scope `connections:write` để mở kết nối Socket Mode; bot token vẫn được dùng cho những Web API method mà worker cần gọi. Không nhầm App-Level Token với bot token hoặc Signing Secret. Kiểm tra envelope và loại payload theo SDK/protocol đang dùng.

## 8. Dùng `event_id` để deduplicate event callback

Slack có thể retry event delivery nếu endpoint không ACK kịp hoặc gặp lỗi. Ứng dụng phải coi event có thể đến nhiều lần. Với Events API event callback, `event_id` là khóa dedup phù hợp; trong hệ thống đa workspace có thể lưu thêm `team_id` để truy vết và kiểm tra phạm vi.

Ví dụ inbox table:

| Trường | Mục đích |
|---|---|
| `event_id` | Khóa duy nhất của event Slack |
| `team_id` | Workspace gửi event |
| `event_type` | Loại event callback |
| `event_time` | Thời điểm event theo payload |
| `received_at` | Thời điểm ứng dụng nhận |
| `payload_ref` | Tham chiếu tới payload đã lưu an toàn |
| `payload_hash` | Hash phục vụ kiểm tra nội dung |
| `status` | `RECEIVED`, `QUEUED`, `PROCESSING`, `COMPLETED`, `FAILED` |

Đặt unique constraint cho `event_id` (hoặc khóa tổng hợp đã chọn). Khi event đã tồn tại, không tạo thêm outbox job; vẫn trả ACK thành công vì bản ghi trước đã được tiếp nhận. Nếu lần đầu commit thành công nhưng ACK bị mất, Slack gửi lại và unique constraint sẽ ngăn xử lý tạo job thứ hai.

Không dùng `envelope_id` làm khóa nghiệp vụ dedup trong Socket Mode. `envelope_id` dùng để trả ACK cho envelope cụ thể; `event_id` trong payload event callback mới là định danh sự kiện để dedup qua các lần delivery. Với loại payload Socket Mode không có `event_id`, thiết kế khóa idempotency phù hợp theo loại payload và trường định danh ổn định của nó.

## 9. Ví dụ model event và job nội bộ

Không cần đưa toàn bộ Slack payload vào từng tầng ứng dụng. Có thể tách envelope đã xác thực thành event metadata và payload reference:

```java
public record SlackEventEnvelope(
    String eventId,
    String teamId,
    String apiAppId,
    String eventType,
    long eventTime,
    String payloadJson
) {}

public record SlackEventJob(
    String eventId,
    String teamId,
    String eventType,
    String payloadRef,
    java.time.Instant receivedAt
) {}
```

`payloadJson` chỉ được giữ trong bộ nhớ ngắn hạn khi parse và validate. Nếu cần lưu, cân nhắc mã hóa payload hoặc lưu các trường cần thiết thay vì giữ mọi dữ liệu. Job trong broker có thể chứa `payloadRef` và metadata để worker lấy nội dung từ kho bền vững.

Không đưa bot token, app-level token, Signing Secret hoặc URL capability vào job. Secret được tra từ secret manager ở worker theo workspace/app key đã được xác thực.

## 10. Spring MVC controller cho Events API

Controller cần ACK sau khi service tiếp nhận đã commit. Tách việc lưu bền vững khỏi phần xử lý nghiệp vụ:

```java
@RestController
public class SlackEventsController {
    private final SlackSignatureVerifier signatureVerifier;
    private final SlackEventParser parser;
    private final SlackEventIngress ingress;

    public SlackEventsController(
        SlackSignatureVerifier signatureVerifier,
        SlackEventParser parser,
        SlackEventIngress ingress
    ) {
        this.signatureVerifier = signatureVerifier;
        this.parser = parser;
        this.ingress = ingress;
    }

    @PostMapping(
        path = "/slack/events",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<?> receive(
        @RequestBody String rawBody,
        @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
        @RequestHeader("X-Slack-Signature") String signature
    ) {
        if (!signatureVerifier.verify(rawBody, timestamp, signature)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        SlackRequest request = parser.parse(rawBody);
        if (request.isUrlVerification()) {
            return ResponseEntity.ok(Map.of("challenge", request.challenge()));
        }

        if (request.isEventCallback()) {
            ingress.persist(request.toEnvelope());
            return ResponseEntity.ok().build();
        }

        return ResponseEntity.badRequest().build();
    }
}
```

Các kiểu `SlackRequest`, `SlackEventParser` và `SlackEventIngress` là abstraction nội bộ. Controller không gọi Slack Web API hoặc xử lý event nghiệp vụ. Nếu payload type khác được Slack gửi tới endpoint, thêm nhánh xử lý có chủ đích; không trả 200 cho một loại request mà ứng dụng đã âm thầm bỏ qua.

Điểm quan trọng là `ingress.persist()` phải chạy qua Spring proxy transaction và chỉ trả về sau khi transaction commit. Khi controller nhận kết quả, response 200 mới được gửi. Nếu phương thức tự gọi một method `@Transactional` khác trong cùng object (self-invocation), transaction proxy có thể không được áp dụng như mong muốn; tổ chức bean để transaction thực sự được quản lý.

## 11. Transactional ingress service

Một ingress service có thể ghi inbox và outbox trong cùng transaction. `insertIfAbsent` phải được bảo vệ bằng unique constraint ở database, không chỉ kiểm tra `existsById` rồi insert vì hai request song song vẫn có thể cùng vượt qua bước kiểm tra.

```java
@Service
public class SlackEventIngress {
    private final SlackEventInboxRepository inbox;
    private final SlackEventOutboxRepository outbox;

    public SlackEventIngress(
        SlackEventInboxRepository inbox,
        SlackEventOutboxRepository outbox
    ) {
        this.inbox = inbox;
        this.outbox = outbox;
    }

    @Transactional
    public void persist(SlackEventEnvelope event) {
        boolean inserted = inbox.insertIfAbsent(
            event.eventId(),
            event.teamId(),
            event.eventType(),
            event.eventTime(),
            event.payloadJson()
        );

        if (!inserted) {
            return; // Duplicate: bản ghi gốc đã được lưu bền vững.
        }

        outbox.append(event.eventId(), "PROCESS_SLACK_EVENT");
    }
}
```

Đây là code minh họa; repository cần triển khai insert nguyên tử và xử lý unique conflict đúng cách. Nếu `insertIfAbsent` trả false vì event đã tồn tại, có thể ACK vì lần tiếp nhận trước đã commit. Nếu lỗi database hoặc commit thất bại, exception phải được truyền ra để controller không trả ACK thành công.

Không bắt exception rồi log nhưng vẫn trả HTTP 200. Cách đó báo Slack rằng event đã được nhận trong khi dữ liệu chưa được lưu. Có thể trả lỗi 5xx để Slack retry theo cơ chế của Events API; với Socket Mode, chỉ gửi envelope ACK sau khi persist thành công.

## 12. Publish trực tiếp vào broker trước ACK

Nếu không dùng database outbox, handler có thể publish trực tiếp vào broker rồi ACK khi nhận publisher confirm. Message cần được cấu hình persistent/durable theo broker và queue/topic phải có durability policy phù hợp.

Ví dụ pseudo-code:

```java
public void receive(SlackEventEnvelope event) {
    if (dedupStore.alreadyAccepted(event.eventId())) {
        return;
    }

    PublishReceipt receipt = durablePublisher.publishAndConfirm(
        new SlackEventJob(
            event.eventId(),
            event.teamId(),
            event.eventType(),
            payloadStore.persist(event.payloadJson()),
            Instant.now()
        )
    );

    if (!receipt.confirmed()) {
        throw new EventAcceptanceException("Durable publish was not confirmed");
    }

    dedupStore.markAccepted(event.eventId());
}
```

Pseudo-code trên cần được triển khai cẩn thận về thứ tự dedup và publish. Nếu đánh dấu dedup trước publish rồi publish thất bại, lần retry có thể bị bỏ qua. Nếu publish thành công nhưng process dừng trước khi ghi dedup, Slack retry có thể tạo bản sao. Worker vẫn phải deduplicate theo `event_id`; tốt hơn là dùng transaction/outbox hoặc một cơ chế broker/database atomic phù hợp để tránh khoảng trống này.

Publisher confirm cần thực sự xác nhận broker đã nhận message theo cấu hình bền vững. Không coi việc đưa message vào client-side buffer là durable acceptance.

## 13. Socket Mode: ACK envelope sau khi lưu job

Socket Mode gửi message envelope qua WebSocket. Envelope có `envelope_id` để ứng dụng xác nhận đã nhận message. Với event payload, `payload` bên trong chứa event callback và `event_id` nếu đó là loại event có định danh này.

Ví dụ envelope rút gọn:

```json
{
  "envelope_id": "envelope-123",
  "type": "events_api",
  "accepts_response_payload": false,
  "payload": {
    "team_id": "T0123456789",
    "api_app_id": "A0123456789",
    "event_id": "Ev0123456789",
    "event": {
      "type": "message",
      "channel": "C0123456789",
      "text": "Cần kiểm tra thanh toán."
    }
  }
}
```

Ứng dụng thực hiện:

1. Nhận envelope và lấy `envelope_id`.
2. Parse payload theo `type` và xác định event ID/khóa dedup phù hợp.
3. Persist event/job vào database hoặc durable broker.
4. Gửi Socket Mode ACK chứa đúng `envelope_id`.
5. Để worker xử lý phần nghiệp vụ sau đó.

Payload ACK tối thiểu minh họa:

```json
{
  "envelope_id": "envelope-123"
}
```

ACK phải tham chiếu envelope đang được xử lý. Không dùng `event_id` thay cho `envelope_id` trong response. ACK không có nghĩa event đã được xử lý xong; nó chỉ xác nhận ứng dụng đã nhận envelope theo giao thức Socket Mode.

Ví dụ cấu trúc listener (API tên cụ thể phụ thuộc phiên bản Slack Java SDK):

```java
public void onSocketEnvelope(SocketEnvelope envelope) {
    SlackEventEnvelope event = parser.parseEvent(envelope.payload());

    // Persist phải hoàn tất trước khi ACK.
    ingress.persist(event);

    socketModeClient.sendAck(envelope.envelopeId());
}
```

`SocketEnvelope`, `sendAck` và `SocketModeClient` ở đây biểu diễn adapter nội bộ. Khi dùng Slack Java SDK, thay bằng listener/response API đúng phiên bản. Không chạy nghiệp vụ dài trong callback WebSocket và không ACK trước khi `ingress.persist` hoàn tất.

## 14. Điều gì xảy ra khi durable queue không khả dụng?

Nếu database, broker hoặc outbox store không thể ghi, ứng dụng chưa thể nhận trách nhiệm xử lý event một cách bền vững. Không nên ACK thành công rồi chỉ giữ event trong `ArrayBlockingQueue` hoặc `CompletableFuture` trong JVM.

| Tình huống | Hành động tiếp nhận |
|---|---|
| Database commit thành công | ACK Slack; worker/outbox publisher xử lý sau |
| Broker publish confirm thành công | ACK Slack; worker đọc queue |
| Database/broker lỗi trước khi persist | Không ACK thành công; trả lỗi HTTP hoặc không gửi Socket ACK để transport có thể retry theo semantics |
| Persist thành công nhưng ACK bị mất | Slack có thể gửi lại; unique event ID giúp deduplicate |
| ACK thành công nhưng worker tạm dừng | Event vẫn còn trong durable queue/outbox; worker tiếp tục khi phục hồi |
| Queue đầy nhưng database outbox còn capacity | Persist vào outbox theo policy, publisher chuyển sau |
| Tất cả storage đều quá tải | Áp dụng admission control; không xác nhận một event chưa được lưu |

Đối với Events API HTTP, trả non-2xx khi không thể persist để Slack có cơ hội retry. Với Socket Mode, không gửi ACK envelope nếu chưa lưu bền vững; cần theo dõi reconnect và retry behavior của phiên bản SDK/protocol. Dù transport có retry, ứng dụng vẫn cần idempotency vì delivery có thể lặp hoặc trạng thái kết nối không rõ.

Không giữ callback hoặc HTTP request mở quá lâu để chờ storage phục hồi. Thiết kế storage/queue phải có latency đủ thấp để hoàn tất trước deadline ACK; nếu không, cần một admission strategy và capacity dự phòng phù hợp.

## 15. Worker xử lý công việc dài ở phía sau

Worker đọc job từ queue, lấy payload đã lưu, kiểm tra trạng thái và thực hiện nghiệp vụ. Các bước có thể gồm:

- Kiểm tra event chưa được xử lý hoàn tất.
- Resolve workspace, channel và recipient theo registry nội bộ.
- Gọi dịch vụ nghiệp vụ hoặc lưu thay đổi database.
- Tạo Block Kit và gửi thông báo bằng Slack Web API/Incoming Webhook.
- Lưu `channel`, `ts` hoặc permalink nếu cần theo dõi message.
- Đánh dấu inbox/job hoàn tất.

Worker cần timeout cho mọi I/O, concurrency hữu hạn, rate limiter và retry có giới hạn. Nếu Slack trả 429, đọc `Retry-After`; không giữ worker ngủ bằng `Thread.sleep`. Đưa job về retry queue với `nextAttemptAt` để thread được dùng cho công việc khác.

Nếu worker gọi nhiều dịch vụ, hãy chia nhỏ bước và lưu trạng thái tiến trình. Ví dụ, `BUSINESS_ACTION_DONE` nhưng `SLACK_NOTIFICATION_PENDING` giúp worker không lặp lại hành động nghiệp vụ khi chỉ thao tác gửi Slack thất bại. Với tác vụ nhiều bước, dùng workflow/state machine hoặc outbox theo từng side effect thay vì một hàm dài không có checkpoint.

## 16. Idempotency ở worker

ACK sớm và durable queue làm cho worker có thể nhận lại job sau crash, broker redelivery hoặc publisher retry. Vì vậy, xử lý nội bộ phải idempotent.

Các biện pháp:

- Đặt unique constraint cho `event_id` ở inbox.
- Dùng trạng thái claim/lease để tránh hai worker xử lý cùng event đồng thời.
- Ghi kết quả nghiệp vụ và trạng thái event trong transaction khi có thể.
- Dùng idempotency key riêng cho side effect của hệ thống nội bộ.
- Với Slack message creation, lưu trạng thái `UNKNOWN` khi timeout sau khi có thể đã gửi request; không retry mù.
- Dùng `event_id` làm correlation ID trong log/trace, không dùng làm secret.

Không nhầm dedup event với dedup mọi side effect. Một event có thể kích hoạt nhiều side effect khác nhau; mỗi side effect cần trạng thái hoặc idempotency key riêng. Ví dụ cập nhật ticket có thể thành công trong khi gửi Slack thất bại. Retry toàn bộ handler mà không checkpoint có thể cập nhật ticket hoặc tạo comment trùng.

## 17. Retry, poison event và dead-letter queue

Phân loại lỗi worker:

| Nhóm lỗi | Ví dụ | Hành động |
|---|---|---|
| Tạm thời | HTTP 5xx, timeout dịch vụ, lỗi mạng có thể phục hồi | Retry với backoff và jitter |
| Rate limit | Slack HTTP 429 | Tôn trọng `Retry-After` và cooldown phù hợp |
| Payload/schema | Thiếu field, JSON sai, Block Kit không hợp lệ | Dead-letter hoặc quarantine để sửa |
| Quyền/cấu hình | Token revoked, thiếu scope, bot không có trong channel | Dừng retry liên tục; báo chủ sở hữu tích hợp |
| Event không còn hợp lệ | Resource đã bị xóa, trạng thái đã thay đổi | Suppress hoặc hoàn tất theo policy |
| Kết quả không xác định | Worker chết sau khi gọi side effect nhưng trước khi lưu kết quả | Đối soát trước khi thực hiện lại |

Đặt giới hạn số lần thử và tuổi tối đa của job. Khi hết ngân sách, chuyển job sang DLQ cùng `event_id`, `team_id`, event type, attempt count, lỗi cuối và tham chiếu payload đã bảo vệ. Không đưa raw payload nhạy cảm hoặc secret vào log.

DLQ không phải queue retry vô hạn. Replay cần điều kiện rõ: nguyên nhân đã sửa, event còn giá trị, payload hợp lệ, quyền người nhận được xác minh và hành động replay được audit. Replay phải quay lại cùng pipeline rate limit/idempotency.

## 18. Quản lý payload và dữ liệu nhạy cảm

Slack event có thể chứa message text, user ID, channel ID, file metadata hoặc dữ liệu nghiệp vụ. Không phải worker nào cũng cần toàn bộ payload.

- Lưu metadata cần cho routing và dedup ở inbox.
- Nếu cần payload đầy đủ, mã hóa at rest hoặc lưu trong kho dữ liệu có kiểm soát quyền.
- Dùng `payload_ref` trong broker thay vì truyền dữ liệu nhạy cảm qua nhiều hệ thống.
- Đặt retention theo loại event và chính sách tổ chức.
- Không lưu bot token, app-level token, Signing Secret hoặc response URL trong event job.
- Không ghi raw payload vào log khi lỗi; ghi event ID, loại event, mã lỗi và hash.
- Giới hạn ai có thể xem payload và audit truy cập.

Nếu worker cần xử lý message text, chỉ cấp payload cho thành phần cần thiết. Khi hoàn tất và hết retention, xóa hoặc ẩn dữ liệu theo chính sách. Không giữ event payload vô thời hạn chỉ vì queue broker còn message đã xử lý.

## 19. Backpressure và thời hạn ACK

Durable queue không có nghĩa capacity vô hạn. Nếu producer nhận event nhanh hơn worker xử lý, backlog sẽ tăng. Handler vẫn phải persist và ACK trong giới hạn thời gian; scheduler và consumer điều tiết lượng công việc phía sau.

Các biện pháp:

- Đặt giới hạn dung lượng/retention cho broker và outbox.
- Dùng admission control khi storage tiến gần capacity.
- Giới hạn số job in-flight theo worker pool và downstream rate limit.
- Pause consumer khi worker hoặc Slack API đang quá tải.
- Coalesce event lặp nếu semantics cho phép.
- Đặt TTL cho event không còn hữu ích.
- Cảnh báo khi queue age, backlog hoặc outbox lag vượt SLO.

Không trì hoãn ACK Slack chỉ để chờ worker rảnh. Một khi event đã persist bền vững, có thể ACK; backpressure được áp dụng ở producer nội bộ, publisher và worker. Nếu không thể persist do storage quá tải, lúc đó mới từ chối tiếp nhận để Slack/caller có thể retry theo giao thức.

## 20. Quan sát thời gian tiếp nhận và xử lý

Đo riêng latency của ACK và latency xử lý nghiệp vụ. Nếu chỉ có một metric “event processing duration”, khó biết Slack bị timeout ở ingress hay worker xử lý chậm.

Metric nên có:

- `slack_event_ingress_duration`: thời gian xác thực và persist trước ACK.
- `slack_event_ack_latency`: thời gian từ nhận request/envelope tới ACK.
- `slack_event_persist_failures`: số lỗi ghi inbox/outbox hoặc publish.
- `slack_event_duplicates_total`: số event đã được deduplicate.
- `slack_event_queue_depth` và `slack_event_oldest_age`.
- `slack_event_worker_duration`: thời gian xử lý ở worker.
- `slack_event_retry_total` và `slack_event_dlq_total`.
- `slack_event_unknown_outcomes`: số side effect có kết quả chưa xác định.
- Slack API 429/5xx/timeout và latency theo method.

Log có cấu trúc nên chứa `event_id`, `team_id` hoặc workspace key, event type, transport, attempt, queue job ID và trạng thái. Không dùng `event_id`, user ID hoặc channel ID làm metric label nếu cardinality lớn. Không ghi token, Signing Secret, app-level token, response URL hoặc raw payload nhạy cảm.

Ví dụ log ACK:

```json
{
  "event": "slack_event_accepted",
  "transport": "events_api_http",
  "eventId": "Ev0123456789",
  "eventType": "message",
  "persisted": true,
  "ackStatus": 200,
  "ingressDurationMs": 84
}
```

Ví dụ log worker:

```json
{
  "event": "slack_event_processed",
  "eventId": "Ev0123456789",
  "jobId": "job-8821",
  "status": "COMPLETED",
  "attempt": 1,
  "durationMs": 1430
}
```

Các ID và số liệu trên chỉ là ví dụ. Dùng correlation ID để nối ingress log với worker trace mà không cần ghi toàn bộ payload.

## 21. Kiểm thử ACK nhanh và xử lý bất đồng bộ

Kiểm thử cần chứng minh ACK phụ thuộc vào persistence, không phụ thuộc thời gian hoàn tất nghiệp vụ.

**Test Events API:**

- Request signature hợp lệ và event callback được persist thì endpoint trả HTTP 200.
- Signature sai bị từ chối và không tạo inbox/outbox record.
- `url_verification` trả challenge trực tiếp, không enqueue event nghiệp vụ.
- Database commit chậm hoặc lỗi không được trả ACK thành công trước khi commit.
- Cùng `event_id` được gửi hai lần chỉ tạo một công việc xử lý.
- Header retry được ghi nhận nhưng không làm thay đổi khóa dedup.

**Test Socket Mode:**

- ACK dùng đúng `envelope_id`.
- Event được persist trước khi gửi ACK.
- Lỗi persist không gửi ACK thành công.
- `event_id` được dùng dedup nếu payload có trường đó; `envelope_id` chỉ dùng cho ACK.
- Callback WebSocket không chạy nghiệp vụ dài.

**Test worker:**

- Worker xử lý job sau khi ingress đã trả ACK.
- Worker restart giữa chừng có thể lấy lại job chưa hoàn tất.
- Retry lỗi tạm thời theo backoff; lỗi vĩnh viễn vào DLQ.
- Slack 429 tôn trọng `Retry-After`.
- Side effect đã hoàn tất không bị thực hiện lại khi worker retry phần còn lại.
- Timeout sau side effect chuyển `UNKNOWN` và được đối soát.

**Test overload và recovery:**

- Broker/outbox backlog tăng nhưng không làm ACK handler xử lý nghiệp vụ dài.
- Queue đầy hoặc storage unavailable tạo hành vi admission rõ ràng.
- Consumer pause/resume theo ngưỡng.
- Sau khi storage phục hồi, event được tiếp tục xử lý mà không tạo bản sao không kiểm soát.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Event hợp lệ, persist thành công | ACK trong thời hạn; worker xử lý sau |
| Worker xử lý mất 30 giây | Ingress vẫn ACK nhanh sau persist |
| Event callback lặp cùng `event_id` | ACK lần lặp nhưng không tạo job thứ hai |
| DB/broker không thể persist | Không ACK thành công |
| DB commit thành công, ACK bị mất | Retry được deduplicate |
| Socket Mode envelope được lưu | ACK đúng `envelope_id` sau persist |
| URL verification challenge | Trả challenge trực tiếp |
| Worker lỗi 429 | Retry theo `Retry-After`, không giữ ingress request |
| Worker crash sau side effect | Đối soát/idempotency trước khi chạy lại |

## 22. Ví dụ tổng hợp: nhận event và tạo cảnh báo incident

Giả sử Slack gửi event `message` qua Events API HTTP tới Spring Boot. Người dùng đăng trong channel hỗ trợ một thông tin cần hệ thống phân tích. Controller nhận raw body, xác thực Slack signature, parse `event_id` và `team_id`, sau đó gọi `SlackEventIngress.persist()`.

Ingress service ghi inbox record và outbox job trong cùng transaction. Database commit thành công sau vài chục mili giây; controller trả HTTP 200 trước khi bắt đầu phân tích nội dung. Nếu Slack không nhận được response và gửi lại cùng event, unique constraint trên `event_id` phát hiện bản ghi đã có và endpoint trả HTTP 200 mà không tạo job thứ hai.

Outbox publisher chuyển job sang durable broker. Worker đọc job, lấy payload đã lưu, xác định đây là yêu cầu hỗ trợ, tạo ticket nội bộ và gửi một Block Kit message tới channel trực bằng `chat.postMessage`. Nếu API Slack trả 429, worker đưa job vào retry schedule theo `Retry-After`; ingress không bị ảnh hưởng. Nếu payload không hợp lệ, worker chuyển job vào DLQ để điều tra.

Với cùng luồng chạy bằng Socket Mode, listener nhận envelope, lưu event theo `event_id`, sau đó gửi ACK chứa `envelope_id`. Worker dùng cùng queue và cùng business handler như HTTP ingress. Việc thay transport không làm thay đổi quy trình xử lý dài hoặc chính sách idempotency.

Nếu database không thể commit, handler không ACK thành công. Khi storage phục hồi, Slack có thể thử lại delivery theo cơ chế của transport; nếu một lần persist đã thành công nhưng ACK bị mất, dedup ngăn tạo công việc thứ hai. Nhờ vậy, ứng dụng chỉ xác nhận những event đã được lưu bền vững, còn công việc dài được xử lý độc lập với deadline của Slack.

Thiết kế “persist trước, ACK sau” là ranh giới quan trọng giữa tiếp nhận và thực thi. Nó giúp Spring endpoint hoặc Socket Mode listener luôn phản hồi nhanh, giữ event qua restart, chống xử lý lặp và cho phép worker áp dụng retry, rate limit, backpressure cùng DLQ mà không kéo dài request ban đầu của Slack.
