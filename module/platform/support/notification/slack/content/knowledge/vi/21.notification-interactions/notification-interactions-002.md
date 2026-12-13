# Bật interactivity và liên kết `action_id` với bộ xử lý

## 1. Interactivity biến message thành điểm bắt đầu của một quy trình

Một message Slack có thể chỉ cung cấp thông tin để đọc, nhưng cũng có thể cho phép người nhận thực hiện hành động ngay trong cuộc hội thoại. Ví dụ, nhân viên hỗ trợ nhấn **Nhận xử lý**, người trực chọn mức độ ưu tiên, người quản lý chọn người phụ trách hoặc kỹ sư xác nhận đã bắt đầu điều tra.

Block Kit cung cấp các thành phần tương tác như button, select menu, date picker, checkbox và radio button. Khi người dùng thao tác với một thành phần đã cấu hình, Slack gửi interaction payload về Request URL của ứng dụng. Backend nhận payload, xác minh request, xác định hành động bằng `action_id`, kiểm tra quyền nghiệp vụ và thực hiện xử lý.

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring dùng Incoming Webhooks, Slack Web API, Slack SDK và Block Kit để gửi thông báo tới đúng người nhận. Incoming Webhooks chỉ gửi nội dung; để nhận tương tác từ button hoặc select menu, Slack app cần bật Interactivity và có endpoint nhận callback. Việc bật cấu hình chỉ mở đường truyền callback; ứng dụng vẫn phải xác minh chữ ký, định tuyến action và kiểm tra quyền ở backend.

## 2. Luồng tương tác tổng thể

Một tương tác Block Kit thường đi theo luồng sau:

1. Ứng dụng gửi message chứa interactive element, ví dụ button có `action_id`.
2. Người dùng nhấn button hoặc chọn một giá trị trong Slack.
3. Slack gửi HTTP POST tới Interactivity Request URL đã cấu hình.
4. Backend xác minh `X-Slack-Signature` và `X-Slack-Request-Timestamp` trên raw request body.
5. Backend đọc trường form `payload`, parse JSON và xác định `type` cùng `actions`.
6. Router tìm handler được đăng ký cho `action_id`.
7. Handler xác minh workspace, người dùng, đối tượng nghiệp vụ và quyền thực hiện.
8. Backend ghi nhận kết quả hoặc enqueue công việc; endpoint phản hồi ACK nhanh cho Slack.
9. Nếu cần, ứng dụng cập nhật message, đăng reply hoặc mở modal theo luồng tương ứng.

```mermaid
sequenceDiagram
    participant U as Slack user
    participant S as Slack
    participant C as Spring interaction endpoint
    participant R as Action router
    participant H as Business handler
    participant DB as Application database
    U->>S: Click button / choose option
    S->>C: POST signed interaction payload
    C->>C: Verify signature and timestamp
    C->>C: Parse payload after verification
    C->>DB: Persist inbox item if new
    C-->>S: HTTP 200 ACK
    DB->>R: Worker reads accepted action
    R->>H: Dispatch by action_id
    H->>DB: Authorize and update business state
    H-->>S: Optional Slack response/update via API
```

ACK và xử lý nghiệp vụ là hai mốc khác nhau. Slack cần nhận phản hồi HTTP nhanh; công việc nghiệp vụ có thể được xử lý sau khi callback đã được lưu bền vững.

## 3. Bật Interactivity & Shortcuts trong Slack app

Trong cấu hình Slack app:

1. Mở trang quản lý Slack app của dự án.
2. Vào **Interactivity & Shortcuts**.
3. Bật **Interactivity**.
4. Điền **Request URL** là endpoint HTTPS công khai của backend, ví dụ `https://api.example.com/integrations/slack/interactions`.
5. Lưu cấu hình và xác nhận endpoint có thể truy cập từ Slack.
6. Triển khai endpoint nhận callback và kiểm tra chữ ký trước khi đưa vào sử dụng.

Request URL phải trỏ tới môi trường đúng, có chứng chỉ TLS hợp lệ và không yêu cầu người dùng đăng nhập qua trang web. Slack gọi endpoint bằng HTTP POST. Nếu dùng nhiều môi trường, mỗi Slack app hoặc installation cần được cấu hình rõ ràng để callback staging không đi vào backend production.

Interactivity không thay thế OAuth scopes dùng để gửi message hoặc gọi Web API. Nếu handler cần cập nhật message, mở modal hoặc gửi reply, token phải có scope phù hợp với phương thức API đó. Cấu hình Request URL cũng không tự cấp quyền cho bot vào channel.

## 4. Tạo interactive element và đặt `action_id`

Một button có thể được thêm vào section accessory hoặc actions block. Để backend nhận diện hành động, đặt `action_id` ổn định và `value` mang định danh nghiệp vụ cần xử lý.

Ví dụ button trong Block Kit:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*Yêu cầu CS-2048 đang chờ tiếp nhận.*\nChưa có nhân viên được chỉ định."
  },
  "accessory": {
    "type": "button",
    "text": {
      "type": "plain_text",
      "text": "Nhận xử lý"
    },
    "action_id": "assign_ticket",
    "value": "CS-2048"
  }
}
```

Khi người dùng nhấn button, payload có thể chứa `action_id: "assign_ticket"` và `value: "CS-2048"`. Backend dùng `action_id` để chọn handler; `value` cho biết đối tượng mà hành động nhắm tới. `value` do message cung cấp và vẫn phải được kiểm tra với dữ liệu nội bộ.

Button có `url` mở liên kết khi được nhấn. Nếu mục tiêu chỉ là mở trang web, không cần backend xử lý action click. Với button cần gọi nghiệp vụ trong ứng dụng, không gắn URL thay cho action handler; hãy dùng `action_id` và bật Interactivity.

## 5. Phân biệt `action_id`, `block_id`, `value` và `callback_id`

Các định danh này có vai trò khác nhau:

| Trường | Vai trò | Cách dùng |
| --- | --- | --- |
| `action_id` | Nhận diện loại hành động của interactive element. | Dùng làm khóa định tuyến tới handler đã đăng ký, ví dụ `assign_ticket`. |
| `block_id` | Nhận diện block chứa element trong message/view. | Giúp phân biệt vị trí hoặc phiên bản block; không dùng thay quyền truy cập. |
| `value` | Giá trị do ứng dụng gắn vào element và được Slack gửi lại. | Truyền ID ticket hoặc mã lựa chọn; phải xác minh lại ở backend. |
| `callback_id` | Định danh callback của modal/view trong luồng tương tác tương ứng. | Dùng để định tuyến submission của view; không thay `action_id` của button. |

`action_id` nên ổn định theo hành vi, không phụ thuộc câu chữ hiển thị. Ví dụ đổi nhãn button từ “Nhận xử lý” thành “Take ownership” không cần đổi `assign_ticket` nếu nghiệp vụ vẫn giống nhau.

Có thể dùng cùng một `action_id` cho cùng hành vi xuất hiện trong nhiều message. Nếu cần phân biệt vị trí, kết hợp `block_id`, message timestamp và dữ liệu nghiệp vụ. `block_id` nên duy nhất trong message hoặc view tương ứng và cần được thay đổi phù hợp khi tạo phiên bản block mới theo quy tắc Block Kit.

Không xem `action_id`, `block_id` hoặc `value` là bằng chứng người dùng có quyền. Chúng chỉ mô tả giao diện và dữ liệu mà ứng dụng đã gửi trước đó.

## 6. Payload Slack gửi tới Request URL

Slack gửi interaction payload dưới dạng `application/x-www-form-urlencoded`. Trường form `payload` chứa JSON được URL-encode. Với button click, JSON thường có `type: "block_actions"` và một mảng `actions`.

Ví dụ rút gọn:

```json
{
  "type": "block_actions",
  "team": {
    "id": "T012ABCDEF"
  },
  "user": {
    "id": "U012ABCDEF"
  },
  "channel": {
    "id": "C012ABCDEF"
  },
  "message": {
    "ts": "1734081300.000200"
  },
  "actions": [
    {
      "action_id": "assign_ticket",
      "block_id": "ticket_actions_v1",
      "value": "CS-2048",
      "action_ts": "1734081400.000300",
      "type": "button"
    }
  ],
  "response_url": "https://hooks.slack.com/actions/example",
  "trigger_id": "12345.67890.example"
}
```

Payload thật có thể có thêm hoặc thiếu trường tùy loại element và loại interaction. `selected_option`, `selected_options`, `selected_date`, `view`, `container`, `response_url` hoặc `trigger_id` chỉ xuất hiện trong các ngữ cảnh phù hợp. Không deserialize mọi trường thành bắt buộc.

Một Request URL có thể nhận nhiều loại payload, không chỉ `block_actions`. Nếu app dùng modal, có thể nhận `view_submission` hoặc `view_closed`; nếu dùng shortcut, có thể nhận payload tương ứng. Router cấp cao nên kiểm tra `type` trước khi chuyển tới handler phù hợp.

## 7. Xác minh chữ ký Slack trước khi parse payload

Slack ký request bằng Signing Secret của app. Backend cần kiểm tra hai header:

- `X-Slack-Request-Timestamp`: thời điểm Slack tạo request.
- `X-Slack-Signature`: chữ ký HMAC của request body.

Quy trình xác minh:

1. Đọc raw request body đúng nguyên dạng bytes.
2. Kiểm tra timestamp hợp lệ và request không quá cũ; Slack khuyến nghị cửa sổ 5 phút để chống replay.
3. Tạo chuỗi cơ sở `v0:{timestamp}:{raw_request_body}`.
4. Tính HMAC-SHA256 bằng Signing Secret.
5. So sánh chữ ký tính được với header bằng phép so sánh constant-time.
6. Chỉ sau khi chữ ký hợp lệ mới parse trường form `payload` và xử lý JSON.

Không parse JSON rồi serialize lại trước khi xác minh. Thứ tự khoảng trắng, encoding và cách escape có thể thay đổi, khiến chữ ký không còn khớp. Cũng không dùng bot token hoặc Incoming Webhook URL thay cho Signing Secret.

Ví dụ verifier Java:

```java
public final class SlackSignatureVerifier {
    private final byte[] signingSecret;
    private final Clock clock;

    public SlackSignatureVerifier(String signingSecret, Clock clock) {
        this.signingSecret = signingSecret.getBytes(StandardCharsets.UTF_8);
        this.clock = clock;
    }

    public boolean isValid(String timestamp, String signature, byte[] rawBody) {
        if (timestamp == null || signature == null || rawBody == null) {
            return false;
        }

        final long requestEpoch;
        try {
            requestEpoch = Long.parseLong(timestamp);
        } catch (NumberFormatException ex) {
            return false;
        }

        long ageSeconds = clock.instant().getEpochSecond() - requestEpoch;
        if (Math.abs(ageSeconds) > 300) {
            return false;
        }

        try {
            String base = "v0:" + timestamp + ":"
                + new String(rawBody, StandardCharsets.UTF_8);
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingSecret, "HmacSHA256"));
            byte[] digest = mac.doFinal(base.getBytes(StandardCharsets.UTF_8));
            String expected = "v0=" + HexFormat.of().formatHex(digest);

            return MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.UTF_8),
                signature.getBytes(StandardCharsets.UTF_8)
            );
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("Cannot verify Slack signature", ex);
        }
    }
}
```

Ví dụ dùng `HexFormat` có sẵn từ Java 17. Trong production, Signing Secret phải được nạp từ secret manager, không hard-code hoặc commit vào repository. Đồng hồ máy chủ cần được đồng bộ NTP; sai lệch thời gian lớn có thể làm request hợp lệ bị từ chối.

## 8. Nhận callback trong Spring MVC

Vì chữ ký được tính trên raw body, endpoint nên đọc bytes trước rồi mới parse form. Không dùng `@RequestParam("payload")` để parse body trước bước xác minh.

Ví dụ controller rút gọn:

```java
@RestController
public class SlackInteractionController {
    private static final int MAX_BODY_BYTES = 1024 * 1024;

    private final SlackSignatureVerifier verifier;
    private final ObjectMapper objectMapper;
    private final InteractionInbox inbox;

    public SlackInteractionController(
            SlackSignatureVerifier verifier,
            ObjectMapper objectMapper,
            InteractionInbox inbox) {
        this.verifier = verifier;
        this.objectMapper = objectMapper;
        this.inbox = inbox;
    }

    @PostMapping(
        path = "/integrations/slack/interactions",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    public ResponseEntity<Void> receive(HttpServletRequest request) throws IOException {
        byte[] rawBody = request.getInputStream().readNBytes(MAX_BODY_BYTES + 1);
        if (rawBody.length > MAX_BODY_BYTES) {
            return ResponseEntity.status(HttpStatus.PAYLOAD_TOO_LARGE).build();
        }

        boolean valid = verifier.isValid(
            request.getHeader("X-Slack-Request-Timestamp"),
            request.getHeader("X-Slack-Signature"),
            rawBody
        );
        if (!valid) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        String payloadJson = FormPayload.extractPayload(rawBody);
        JsonNode payload = objectMapper.readTree(payloadJson);
        inbox.storeIfNew(payload);

        return ResponseEntity.ok().build();
    }
}
```

`FormPayload.extractPayload` là helper của ứng dụng để lấy đúng trường `payload` từ form-urlencoded và URL-decode giá trị. `InteractionInbox.storeIfNew` cần ghi payload đã xác minh vào database/queue bền vững với khóa idempotency trước khi controller trả HTTP 200. Nếu không thể lưu bền vững, trả lỗi server để Slack có thể thử lại theo cơ chế retry của họ; khi nhận lại, inbox phải phát hiện request trùng.

Giới hạn body trong ví dụ là 1 MiB để tránh request quá lớn chiếm tài nguyên; hãy điều chỉnh theo payload thực tế và cấu hình reverse proxy. Đảm bảo không có filter hoặc middleware đọc và biến đổi body trước verifier. Với WebFlux, cách giữ raw bytes và xác minh chữ ký sẽ khác về API nhưng nguyên tắc vẫn giống nhau.

## 9. ACK trong thời hạn Slack yêu cầu

Slack yêu cầu endpoint xác nhận interaction trong khoảng **3 giây**. Nếu backend xử lý database phức tạp, gọi dịch vụ bên ngoài hoặc chạy một workflow dài trước khi phản hồi, Slack có thể xem callback là không được xác nhận và gửi retry.

Một cách xử lý an toàn:

1. Xác minh chữ ký và timestamp.
2. Parse payload và kiểm tra cấu trúc tối thiểu.
3. Ghi interaction vào durable inbox với unique key.
4. Trả HTTP 200 ngay sau khi ghi thành công.
5. Worker xử lý nghiệp vụ sau đó và cập nhật Slack nếu cần.

Không trả HTTP 200 trước khi đã lưu công việc nếu hệ thống cần bảo đảm không mất action. Ngược lại, cũng không chờ hoàn tất toàn bộ nghiệp vụ mới ACK. Mục tiêu là ghi nhận bền vững nhanh rồi xử lý bất đồng bộ.

Nếu endpoint không trả 2xx kịp thời, Slack có thể gửi lại request và thêm các header retry như `X-Slack-Retry-Num` và `X-Slack-Retry-Reason`. Xem các header này như thông tin chẩn đoán; cơ chế idempotency của ứng dụng vẫn là nguồn bảo vệ chính chống xử lý trùng.

## 10. Định tuyến `action_id` tới handler

Không nên viết một chuỗi `if/else` dài trong controller cho từng button. Hãy tạo registry gồm các handler đã đăng ký rõ ràng. Mỗi handler khai báo `actionId()` và logic nghiệp vụ tương ứng.

Hợp đồng ví dụ:

```java
public interface SlackActionHandler {
    String actionId();

    void handle(SlackActionContext context);
}
```

Registry có thể được tạo từ các Spring bean:

```java
@Component
public class SlackActionRouter {
    private final Map<String, SlackActionHandler> handlers;

    public SlackActionRouter(List<SlackActionHandler> registeredHandlers) {
        this.handlers = registeredHandlers.stream().collect(
            Collectors.toUnmodifiableMap(
                SlackActionHandler::actionId,
                Function.identity()
            )
        );
    }

    public void dispatch(String actionId, SlackActionContext context) {
        SlackActionHandler handler = handlers.get(actionId);
        if (handler == null) {
            throw new UnknownSlackActionException(actionId);
        }
        handler.handle(context);
    }
}
```

`Collectors.toUnmodifiableMap` sẽ phát hiện action ID trùng khi khởi tạo context, giúp lỗi cấu hình được phát hiện sớm. Trong hệ thống thực tế, có thể ghi nhận action không được hỗ trợ và ACK hợp lệ để tránh Slack retry một payload mà ứng dụng không thể xử lý; đồng thời phát cảnh báo nội bộ.

Không dùng tên `action_id` từ payload để tìm bean động hoặc gọi method reflection tùy ý. Registry tĩnh là allowlist các hành động mà ứng dụng cho phép.

## 11. Tạo handler Spring cho một hành động

Ví dụ handler nhận xử lý ticket:

```java
@Component
public class AssignTicketActionHandler implements SlackActionHandler {
    private final TicketService tickets;
    private final SlackActionAuthorization authorization;

    @Override
    public String actionId() {
        return "assign_ticket";
    }

    @Override
    public void handle(SlackActionContext context) {
        authorization.requireCanAssign(
            context.teamId(),
            context.userId(),
            context.tenantId()
        );

        String ticketId = context.value();
        tickets.assignToCurrentUser(ticketId, context.userId());
    }
}
```

Đây là ví dụ kiến trúc; `SlackActionContext`, `SlackActionAuthorization` và `TicketService` là kiểu của ứng dụng. Handler cần tải ticket từ database, kiểm tra ticket thuộc đúng tenant, trạng thái vẫn cho phép nhận xử lý và người dùng có quyền. Không coi `value` là bằng chứng ticket thuộc tenant được gửi trong payload.

Nếu ticket đã được người khác nhận giữa lúc message được đăng và lúc button được nhấn, service cần áp dụng concurrency control hoặc compare-and-set. Một action click cũ không được ghi đè trạng thái mới.

## 12. Phân tích `block_actions` và các loại element

Payload `block_actions` có một mảng `actions`; tùy loại element, mỗi action có thể chứa trường dữ liệu khác nhau.

| Element | Dữ liệu thường cần đọc | Ví dụ xử lý |
| --- | --- | --- |
| Button | `action_id`, `value`, `action_ts` | Nhận ticket, xác nhận tác vụ, mở quy trình. |
| Static select | `action_id`, `selected_option.value` | Chọn owner hoặc severity. |
| Multi-select | `action_id`, `selected_options` | Chọn nhiều nhãn hoặc nhóm. |
| Date picker | `action_id`, `selected_date` | Chọn ngày hẹn hoặc ngày bảo trì. |
| Checkbox | `action_id`, `selected_options` | Chọn một hoặc nhiều mục. |
| Radio buttons | `action_id`, `selected_option.value` | Chọn một phương án. |
| Overflow menu | `action_id`, `selected_option.value` | Chọn thao tác bổ sung. |

Không giả định tất cả action đều có `value` ở cùng một vị trí. Hãy parse theo loại element và kiểm tra trường bắt buộc. Với select menu, giá trị lựa chọn vẫn là dữ liệu đầu vào không đáng tin cậy; kiểm tra nó có thuộc danh sách lựa chọn hiện tại và người dùng có quyền chọn hay không.

## 13. Idempotency và xử lý retry của interaction

Slack có thể retry interaction nếu endpoint không phản hồi kịp hoặc gặp lỗi truyền tải. Một người dùng cũng có thể nhấn nhiều lần nếu giao diện chưa phản hồi. Nếu handler thực hiện hành động như nhận ticket, phê duyệt hoặc chạy lại job, xử lý lặp có thể gây hậu quả.

Nên tạo idempotency key từ các trường ổn định của payload, ví dụ:

```text
team.id + user.id + message.ts + action_id + action_ts
```

Lưu key với unique constraint trong bảng interaction inbox. Khi nhận payload trùng, không chạy lại nghiệp vụ; chỉ ACK sau khi xác định request đã được lưu hoặc xử lý trước đó. Nếu một message có nhiều action trong cùng payload, tạo khóa riêng cho từng action hoặc lưu cả envelope rồi xử lý từng action một lần.

Idempotency ở interaction endpoint không thay thế idempotency của nghiệp vụ. Ví dụ handler gọi một hệ thống thanh toán bên ngoài vẫn cần request ID riêng hoặc cơ chế dedup ở dịch vụ đích. Nếu worker crash sau khi dịch vụ ngoài đã xử lý nhưng trước khi cập nhật database, cần đối soát hoặc dùng idempotency key ở API đó.

## 14. Kiểm tra danh tính và quyền trước khi thực hiện action

Interaction payload chứa các trường như `team.id`, `user.id`, `channel.id`, `message.ts` và `value`. Chúng giúp xác định ngữ cảnh nhưng không phải bằng chứng phân quyền.

Trước khi xử lý, xác minh:

- Chữ ký Slack hợp lệ và timestamp nằm trong cửa sổ cho phép.
- `team.id` khớp Slack installation đã ánh xạ với tenant.
- `user.id` là người dùng được liên kết và còn hoạt động trong hệ thống.
- `channel.id` và message thuộc destination được phê duyệt.
- Notification hoặc đối tượng nghiệp vụ thuộc đúng tenant.
- Trạng thái hiện tại vẫn cho phép hành động.
- Người dùng có quyền thực hiện hành động theo RBAC/ABAC của ứng dụng.
- `action_id` nằm trong allowlist và `value` được validate theo schema.

Không chỉ dựa vào việc người dùng có thể nhìn thấy button trong Slack. Message có thể đã được forward, user có thể đã rời nhóm hoặc quyền nghiệp vụ đã thay đổi sau khi message được đăng. Backend luôn là nơi quyết định cuối cùng.

## 15. Phản hồi sau khi xử lý action

Sau khi ACK interaction, ứng dụng có thể cập nhật message hoặc gửi kết quả theo nhu cầu:

- Dùng `chat.update` khi cần thay đổi message gốc, ví dụ đổi trạng thái từ `OPEN` sang `ASSIGNED`.
- Dùng `chat.postMessage` với `thread_ts` khi cần lưu diễn biến hoặc thông báo kết quả trong thread.
- Dùng `response_url` nếu payload có cung cấp và kiểu interaction hỗ trợ phản hồi qua URL đó.
- Dùng `views.open` với `trigger_id` khi cần mở modal; `trigger_id` có thời hạn rất ngắn và phải được sử dụng kịp thời.

Không lưu `response_url` hoặc `trigger_id` như credential dài hạn. Chúng là dữ liệu ngắn hạn gắn với interaction. Không gọi API cập nhật message chỉ để phản hồi một action nếu trạng thái message không cần thay đổi.

Nếu hành động bất đồng bộ mất nhiều thời gian, có thể ACK ngay sau khi lưu inbox, rồi worker cập nhật message khi hoàn tất. Nội dung phản hồi nên nói rõ hành động đã được tiếp nhận hay đã hoàn thành; không hiển thị “Đã xử lý” khi backend mới chỉ nhận yêu cầu.

## 16. Phân biệt ACK, `response_url` và `trigger_id`

Ba cơ chế này thường bị nhầm lẫn:

| Cơ chế | Mục đích | Lưu ý |
| --- | --- | --- |
| HTTP ACK | Xác nhận Slack đã chuyển interaction tới endpoint. | Trả trong khoảng 3 giây; không có nghĩa nghiệp vụ đã hoàn tất. |
| `response_url` | Gửi phản hồi message theo khả năng của loại payload. | Chỉ dùng khi payload cung cấp; tuân thủ giới hạn và thời hạn của Slack. |
| `trigger_id` | Khởi tạo một số tương tác tiếp theo như mở modal. | Có thời hạn rất ngắn; cần dùng ngay trong luồng tương tác. |

ACK không phải message mới và cũng không tự động cập nhật message chứa button. Nếu muốn thay nội dung button sau khi action thành công, gọi API cập nhật message hoặc dùng cơ chế phản hồi phù hợp.

## 17. Cấu hình Slack SDK và Spring theo ranh giới trách nhiệm

Có thể tổ chức các thành phần như sau:

| Thành phần | Trách nhiệm |
| --- | --- |
| `SlackInteractionController` | Đọc raw body, xác minh chữ ký, parse payload tối thiểu và ACK. |
| `SlackSignatureVerifier` | Kiểm tra timestamp và HMAC-SHA256. |
| `InteractionInbox` | Lưu payload đã xác minh, deduplicate và cung cấp job cho worker. |
| `SlackActionRouter` | Ánh xạ `action_id` tới handler allowlist. |
| `SlackActionHandler` | Xử lý một hành động nghiệp vụ và kiểm tra quyền. |
| `SlackApiClient` | Gọi `chat.update`, `chat.postMessage`, `views.open` hoặc API khác sau khi được phép. |
| `InteractionAudit` | Lưu ai đã thực hiện hành động, đối tượng nào và kết quả ra sao. |

Controller không nên chứa logic phân công ticket, phê duyệt hay cập nhật đơn hàng. Handler không nên tự đọc raw HTTP request hoặc tự xác minh chữ ký. Mỗi lớp có một trách nhiệm giúp unit test độc lập và tránh bỏ qua kiểm tra bảo mật khi thêm action mới.

Nếu dự án dùng Slack Bolt for Java, có thể khai báo handler theo `action_id` bằng API của Bolt. Tuy nhiên, khi tích hợp trực tiếp với Spring MVC, vẫn có thể dùng controller và registry như ví dụ trên. Không trộn hai mô hình xử lý request trong cùng endpoint nếu chưa xác định rõ ai chịu trách nhiệm ACK và xác minh request.

## 18. Xử lý lỗi và quan sát vận hành

Các lỗi phổ biến:

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Button hiển thị nhưng click không tới backend | Interactivity chưa bật hoặc Request URL sai/không truy cập được. | Kiểm tra Interactivity & Shortcuts, HTTPS và endpoint. |
| Backend trả 401 | Signing Secret sai, chữ ký không khớp hoặc raw body đã bị biến đổi. | Xác minh đúng app secret và giữ nguyên raw bytes. |
| Request bị từ chối do timestamp cũ | Đồng hồ server lệch hoặc callback đến quá muộn. | Đồng bộ NTP và kiểm tra proxy/queue trước endpoint. |
| Slack retry cùng payload | Endpoint ACK chậm, lỗi mạng hoặc không trả 2xx. | Ghi inbox nhanh, trả ACK đúng hạn và deduplicate. |
| Không tìm thấy handler | `action_id` chưa đăng ký hoặc payload cũ. | Ghi nhận action không hỗ trợ, kiểm tra version message và cập nhật registry. |
| Handler báo không có quyền | User, tenant, resource hoặc trạng thái nghiệp vụ không hợp lệ. | Từ chối hành động và ghi audit; không tin `value` từ payload. |
| Modal không mở | `trigger_id` đã hết hạn hoặc token thiếu quyền cần thiết. | Dùng trigger kịp thời và kiểm tra scope/API response. |

Log nên có interaction ID nội bộ, team/workspace ID, user ID, action ID, channel ID, message timestamp, kết quả xác minh và trạng thái handler. Không log Signing Secret, bot token, `response_url`, `trigger_id` hoặc toàn bộ payload có dữ liệu nhạy cảm.

Metrics hữu ích gồm số callback nhận được, chữ ký không hợp lệ, ACK latency, retry, duplicate, action chưa có handler, handler failure và thời gian xử lý nghiệp vụ. Cảnh báo khi ACK latency tiến gần giới hạn 3 giây hoặc số request chữ ký sai tăng bất thường.

## 19. Kiểm thử interactivity end-to-end

Unit test:

- Chữ ký hợp lệ được chấp nhận; chữ ký sai hoặc thiếu header bị từ chối.
- Timestamp ngoài cửa sổ 5 phút bị từ chối.
- Verifier sử dụng raw body chính xác, không dùng JSON đã parse/serialize lại.
- Form parser lấy đúng trường `payload` và xử lý URL encoding.
- `action_id` được ánh xạ tới đúng handler; action ID không biết không gọi handler tùy ý.
- `value`, user, team, channel và trạng thái nghiệp vụ được kiểm tra.
- Idempotency key ngăn một interaction được xử lý hai lần.
- Endpoint lưu inbox trước khi ACK và phản hồi nhanh.

Integration test:

- Bật Interactivity trên Slack app thử nghiệm và cấu hình Request URL staging.
- Gửi button click và xác minh payload `block_actions` tới đúng endpoint.
- Thử select menu, date picker hoặc checkbox với các trường payload tương ứng.
- Kiểm tra handler cập nhật dữ liệu đúng tenant và ghi audit.
- Mô phỏng Slack retry bằng cách gửi lại cùng payload.
- Kiểm tra response message hoặc `chat.update` sau khi action thành công.
- Kiểm tra trường hợp bot/user không còn quyền hoặc message đã cũ.

Không kiểm thử bằng cách tạo action có thể phê duyệt, thanh toán hoặc xóa dữ liệu production. Dùng workspace, channel và đối tượng nghiệp vụ thử nghiệm.

## 20. Checklist trước khi bật interactivity production

- [ ] Interactivity & Shortcuts đã bật và Request URL là HTTPS công khai.
- [ ] Endpoint nhận `application/x-www-form-urlencoded` và đọc raw body trước khi parse.
- [ ] Signing Secret lấy từ secret manager; không dùng bot token để xác minh chữ ký.
- [ ] Xác minh `X-Slack-Signature` bằng HMAC-SHA256 và constant-time comparison.
- [ ] Timestamp được kiểm tra trong cửa sổ 5 phút; máy chủ đồng bộ thời gian.
- [ ] Payload được lưu bền vững trước khi ACK trong khoảng 3 giây.
- [ ] Retry được deduplicate bằng idempotency key ổn định.
- [ ] `action_id` ánh xạ qua allowlist handler; không gọi bean/method động từ payload.
- [ ] `block_id`, `value`, `user.id`, `team.id`, `channel.id` được xem là dữ liệu đầu vào cần xác minh.
- [ ] Handler kiểm tra tenant, workspace, người dùng, quyền và trạng thái nghiệp vụ.
- [ ] `response_url` và `trigger_id` không bị lưu/log như secret dài hạn.
- [ ] Có audit, metrics, unit test và integration test trên workspace thử nghiệm.

## 21. Nguyên tắc cần ghi nhớ

Để nhận tương tác từ Block Kit, bật Interactivity & Shortcuts và cấu hình Request URL HTTPS. Mỗi interactive element cần `action_id` ổn định để backend định tuyến tới handler đã đăng ký. `action_id` xác định loại hành động; `block_id` xác định block; `value` mang dữ liệu nghiệp vụ; không trường nào trong số đó thay thế kiểm tra quyền.

Spring endpoint phải xác minh `X-Slack-Signature` và timestamp trên raw request body bằng Signing Secret trước khi parse payload. Lưu interaction vào durable inbox, deduplicate retry và ACK trong khoảng 3 giây. Worker sau đó định tuyến theo allowlist `action_id`, kiểm tra workspace, tenant, user, resource và trạng thái hiện tại rồi mới thực hiện nghiệp vụ. Tách controller, verifier, inbox, router và handler giúp hệ thống Java/Spring xử lý action an toàn, dễ kiểm thử và dễ mở rộng.
