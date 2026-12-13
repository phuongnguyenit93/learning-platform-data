# HTTP Request URL, `url_verification` và xác minh chữ ký

## Request URL là điểm nhận Events API của ứng dụng

Slack Events API gửi các event tới một endpoint HTTP do ứng dụng cấu hình trong phần **Event Subscriptions** của Slack app. Endpoint này thường được gọi là Request URL. Với ứng dụng Java/Spring, đây là một route HTTPS công khai có thể nhận POST request từ Slack, xác minh nguồn gửi, xác nhận cấu hình và tiếp nhận event để xử lý.

Request URL cần đáp ứng các điều kiện cơ bản:

- Có hostname công khai ổn định và chứng chỉ TLS hợp lệ.
- Nhận được HTTP POST từ hạ tầng Slack qua Internet.
- Không yêu cầu cookie đăng nhập của người dùng hoặc session trình duyệt.
- Không chuyển hướng sang một URL khác trong lúc Slack gửi challenge hoặc event.
- Có thể phản hồi nhanh; Events API yêu cầu endpoint acknowledgment trong khoảng **3 giây**.
- Xác minh chữ ký Slack trước khi tin nội dung request.

Request URL là endpoint nhận event, không phải Incoming Webhook URL. Incoming Webhook dùng để gửi message vào Slack; Request URL dùng để nhận event từ Slack. Hai hướng giao tiếp có credential, payload và mục đích khác nhau.

```mermaid
flowchart LR
    A[Slack Events API] -->|HTTPS POST| B[Spring Request URL]
    B --> C[Đọc raw body và headers]
    C --> D[Xác minh chữ ký]
    D --> E{Request hợp lệ?}
    E -->|Không| F[401/403]
    E -->|Có| G{Payload type}
    G -->|url_verification| H[Trả challenge]
    G -->|event_callback| I[Lưu event bền vững]
    I --> J[HTTP 200 acknowledgment]
    I --> K[Worker xử lý event]
```

Với module `SUPPORT_NOTIFICATION_SLACK`, Request URL là ranh giới nhận sự kiện từ Slack vào backend. Backend cần giữ phần tiếp nhận ngắn, xác thực request và lưu event đủ bền vững trước khi xác nhận đã nhận.

## Cấu hình Request URL trong Slack app

Trong trang quản lý Slack app:

1. Mở **Event Subscriptions**.
2. Bật **Enable Events**.
3. Nhập Request URL, ví dụ `https://api.example.com/integrations/slack/events`.
4. Slack gửi một request xác minh URL có `type: "url_verification"` và một giá trị `challenge`.
5. Backend trả lại chính xác giá trị `challenge` theo định dạng response Slack yêu cầu.
6. Khi Slack xác nhận endpoint, tiếp tục cấu hình các event cần đăng ký trong phần bot events hoặc user events theo nhu cầu và scope tương ứng.
7. Lưu cấu hình app và cài đặt/cấp lại quyền cho workspace nếu thay đổi subscription đòi hỏi quy trình authorize lại.

Không đăng ký mọi event chỉ để thử nghiệm. Chọn đúng event cần thiết, cấp scope tối thiểu và giới hạn workspace/channel mà ứng dụng được phép xử lý. Với bot events, bot cần được cài vào workspace và có quyền truy cập các conversation liên quan.

### Request URL phải truy cập được từ bên ngoài

Slack cần gọi endpoint từ hạ tầng của mình. Một route chỉ truy cập được qua `localhost`, hostname container hoặc mạng nội bộ sẽ không hoàn thành xác minh URL. Khi phát triển local, có thể dùng một tunnel HTTPS được tổ chức phê duyệt để chuyển tiếp request vào môi trường phát triển; không dùng tunnel tạm thời làm Request URL production.

Kiểm tra thêm:

- DNS phân giải đúng hostname.
- Certificate và chuỗi chứng chỉ TLS hợp lệ.
- Reverse proxy không chặn POST hoặc làm thay đổi request body.
- WAF/API gateway không yêu cầu đăng nhập, CAPTCHA hoặc redirect tương tác.
- Timeout của proxy đủ để endpoint phản hồi trong SLA của Slack.
- Request body có giới hạn kích thước hợp lý để tránh nhận payload quá lớn.

Không dựa duy nhất vào IP allowlist để xác thực Slack vì địa chỉ nguồn có thể thay đổi. Chữ ký request dựa trên Signing Secret là cơ chế xác minh chính cần triển khai.

## Xử lý `url_verification` và trả challenge

Khi Slack kiểm tra Request URL, nó gửi JSON có dạng:

```json
{
  "token": "legacy-verification-token",
  "challenge": "3eZbrw...",
  "type": "url_verification"
}
```

Request xác minh có trường `type` bằng `url_verification` và chứa `challenge`. Endpoint cần trả lại cùng giá trị challenge trong JSON response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
```

```json
{
  "challenge": "3eZbrw..."
}
```

Không tự tạo challenge mới, không thêm prefix/suffix và không trả challenge đã được escape hoặc encode lại thành một giá trị khác. Slack so sánh giá trị nhận lại với challenge đã gửi.

Trường `token` xuất hiện trong một số payload cũ không phải cơ chế xác thực nên dùng cho triển khai mới. Hãy xác minh `X-Slack-Signature` và `X-Slack-Request-Timestamp` bằng Signing Secret trước khi tin request, kể cả request `url_verification`.

`url_verification` chỉ xác nhận endpoint có thể nhận request và trả challenge. Nó không phải event nghiệp vụ, không nên đưa vào hàng đợi xử lý ticket và không được tính là một lần người dùng tương tác.

### Phân biệt challenge với event callback

| Loại request | `type` | Xử lý của endpoint |
|---|---|---|
| Xác minh Request URL | `url_verification` | Xác minh chữ ký, trả JSON chứa `challenge` |
| Event thực tế | `event_callback` | Xác minh chữ ký, lưu event bền vững, trả HTTP 200 rồi xử lý nền |
| Payload không được hỗ trợ | Giá trị khác hoặc thiếu | Từ chối hoặc ghi nhận theo hợp đồng endpoint; không tự coi là event hợp lệ |

Không trả nguyên body của `url_verification` như một event callback. Cũng không trả challenge cho mọi request chỉ vì body có trường cùng tên; phải kiểm tra đúng `type` sau khi xác minh chữ ký.

## Signing Secret và chữ ký request

Slack ký request bằng **Signing Secret** riêng của Slack app. Request gửi tới Request URL có hai header quan trọng:

- `X-Slack-Signature`: chữ ký HMAC do Slack tạo.
- `X-Slack-Request-Timestamp`: Unix timestamp tính bằng giây tại thời điểm Slack tạo request.

Backend dùng Signing Secret để tự tính chữ ký từ timestamp và raw request body, rồi so sánh với header. Cách này giúp xác minh request thực sự được tạo bởi bên nắm Signing Secret và nội dung không bị thay đổi trên đường truyền.

Signing Secret khác với các credential khác:

| Credential | Dùng cho việc gì? |
|---|---|
| Signing Secret | Xác minh request đến từ Slack |
| Bot token (`xoxb-...`) | Gọi Slack Web API dưới danh tính bot |
| User token (`xoxp-...`) | Gọi Web API theo quyền user đã authorize |
| Incoming Webhook URL | Gửi message tới một đích webhook đã cấu hình |

Không dùng bot token để xác minh chữ ký. Không dùng Signing Secret làm Bearer token gọi API. Mỗi credential phải được lưu và cấp quyền riêng.

### Cách Slack tạo chữ ký

Slack tạo chuỗi cơ sở theo định dạng:

```text
v0:{timestamp}:{raw_request_body}
```

Sau đó Slack tính HMAC-SHA256 bằng Signing Secret. Chữ ký gửi trong header có dạng:

```text
v0=<hex_digest>
```

Backend phải dùng đúng timestamp header và đúng byte của raw body đã nhận. Nếu parse JSON rồi serialize lại, khoảng trắng, thứ tự field hoặc escape sequence có thể thay đổi, khiến chữ ký tính lại không còn khớp.

### Quy trình xác minh

1. Đọc `X-Slack-Signature` và `X-Slack-Request-Timestamp`.
2. Từ chối nếu header thiếu, timestamp không hợp lệ hoặc chữ ký không có định dạng `v0=` mong đợi.
3. Kiểm tra timestamp nằm trong cửa sổ thời gian chấp nhận được. Slack khuyến nghị giới hạn độ lệch khoảng **5 phút** để giảm nguy cơ replay.
4. Tạo prefix `v0:{timestamp}:` và nối với raw request body nguyên vẹn.
5. Tính HMAC-SHA256 bằng Signing Secret.
6. Chuyển digest thành chuỗi hex và thêm tiền tố `v0=`.
7. So sánh chữ ký tự tính với header bằng phép so sánh constant-time.
8. Chỉ khi hợp lệ mới parse JSON và xử lý `type`/event.

Không so sánh chữ ký bằng toán tử chuỗi thông thường nếu có thể dùng constant-time comparison. Không log Signing Secret hoặc toàn bộ chữ ký cùng payload nhạy cảm.

## Ví dụ xác minh chữ ký trong Java

Ví dụ sau dùng `Mac` với `HmacSHA256`, giữ raw body ở dạng byte và dùng `MessageDigest.isEqual` để so sánh:

```java
@Component
public class SlackSignatureVerifier {
    private static final String VERSION = "v0";
    private static final Duration MAX_CLOCK_SKEW = Duration.ofMinutes(5);

    private final String signingSecret;
    private final Clock clock;

    public SlackSignatureVerifier(
            @Value("${slack.signing-secret}") String signingSecret,
            Clock clock) {
        this.signingSecret = signingSecret;
        this.clock = clock;
    }

    public void verify(byte[] rawBody, String timestamp, String signature) {
        if (rawBody == null || timestamp == null || signature == null) {
            throw new InvalidSlackSignatureException("Missing signature headers");
        }

        long epochSeconds;
        try {
            epochSeconds = Long.parseLong(timestamp);
        } catch (NumberFormatException ex) {
            throw new InvalidSlackSignatureException("Invalid request timestamp");
        }

        Instant requestTime;
        try {
            requestTime = Instant.ofEpochSecond(epochSeconds);
        } catch (DateTimeException ex) {
            throw new InvalidSlackSignatureException("Request timestamp is out of range");
        }
        Duration skew = Duration.between(requestTime, clock.instant()).abs();
        if (skew.compareTo(MAX_CLOCK_SKEW) > 0) {
            throw new InvalidSlackSignatureException("Stale request timestamp");
        }

        if (!signature.startsWith(VERSION + "=")) {
            throw new InvalidSlackSignatureException("Unsupported signature version");
        }

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            SecretKeySpec key = new SecretKeySpec(
                signingSecret.getBytes(StandardCharsets.UTF_8),
                "HmacSHA256"
            );
            mac.init(key);
            mac.update((VERSION + ":" + timestamp + ":")
                .getBytes(StandardCharsets.UTF_8));
            byte[] digest = mac.doFinal(rawBody);

            String expected = VERSION + "=" + HexFormat.of().formatHex(digest);
            boolean matches = MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.US_ASCII),
                signature.getBytes(StandardCharsets.US_ASCII)
            );

            if (!matches) {
                throw new InvalidSlackSignatureException("Signature mismatch");
            }
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("Cannot calculate Slack signature", ex);
        }
    }
}
```

Đây là ví dụ minh họa cho Java hiện đại có `HexFormat`. Với Java cũ hơn, dùng encoder hex tương thích. `InvalidSlackSignatureException` là exception riêng của ứng dụng và cần được ánh xạ thành HTTP `401` hoặc `403` mà không lộ secret.

Một số điểm triển khai cần chú ý:

- Inject `Clock` để test timestamp hợp lệ, quá cũ và ở tương lai.
- Không parse rồi serialize lại body trước khi tính HMAC.
- Dùng raw bytes để tránh thay đổi encoding hoặc whitespace.
- Không lấy Signing Secret từ request hoặc query parameter.
- Nếu endpoint phục vụ nhiều Slack app, chọn secret từ cấu hình route/installation tin cậy trước khi xác minh; sau khi xác minh mới kiểm tra `api_app_id` trong body khớp app dự kiến. Không dùng `api_app_id` chưa xác minh làm căn cứ lấy secret tùy ý.
- Đồng bộ thời gian hệ thống bằng NTP để timestamp check không từ chối nhầm request hợp lệ.

## Endpoint Spring nhận challenge và event callback

Events API gửi JSON `application/json`. Khác với Slack Interactivity thường gửi form-urlencoded với trường `payload`, vì vậy không dùng chung parser body cho hai loại endpoint.

Ví dụ controller Spring MVC:

```java
@RestController
@RequestMapping("/integrations/slack")
public class SlackEventsController {
    private final SlackSignatureVerifier verifier;
    private final ObjectMapper objectMapper;
    private final SlackEventOutbox outbox;

    public SlackEventsController(
            SlackSignatureVerifier verifier,
            ObjectMapper objectMapper,
            SlackEventOutbox outbox) {
        this.verifier = verifier;
        this.objectMapper = objectMapper;
        this.outbox = outbox;
    }

    @PostMapping(
        path = "/events",
        consumes = MediaType.APPLICATION_JSON_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<?> receive(
            @RequestBody byte[] rawBody,
            @RequestHeader("X-Slack-Signature") String signature,
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp) throws IOException {

        verifier.verify(rawBody, timestamp, signature);
        JsonNode root = objectMapper.readTree(rawBody);
        String type = root.path("type").asText();

        if ("url_verification".equals(type)) {
            String challenge = root.path("challenge").asText(null);
            if (challenge == null || challenge.isBlank()) {
                return ResponseEntity.badRequest().build();
            }
            return ResponseEntity.ok(Map.of("challenge", challenge));
        }

        if (!"event_callback".equals(type)) {
            return ResponseEntity.badRequest().build();
        }

        String eventId = root.path("event_id").asText(null);
        String teamId = root.path("team_id").asText(null);
        if (eventId == null || eventId.isBlank() || teamId == null || teamId.isBlank()) {
            return ResponseEntity.badRequest().build();
        }

        outbox.storeIfAbsent(eventId, teamId, rawBody);
        return ResponseEntity.ok().build();
    }
}
```

`storeIfAbsent` cần ghi event vào kho bền vững với unique constraint trên `event_id` hoặc khóa tương đương. Nếu Slack gửi lại cùng event, method nhận ra event đã lưu và vẫn trả HTTP 200 mà không tạo một công việc nghiệp vụ mới. Nếu database/outbox không thể lưu event mới, trả lỗi server phù hợp để Slack có cơ hội retry; không trả 200 rồi bỏ event trong bộ nhớ.

Ví dụ trên dùng `@RequestBody byte[]` để giữ body nguyên vẹn. Đảm bảo filter, middleware hoặc reverse proxy không đọc và biến đổi body trước verifier. Trong ứng dụng nhiều app, route hoặc cấu hình phải xác định đúng Signing Secret trước khi xử lý.

### Phản hồi `url_verification`

Với request `url_verification`, controller trả JSON chứa `challenge` và không lưu event vào outbox. Phản hồi này phải được tạo sau khi xác minh chữ ký, nhưng không cần gọi Slack Web API hoặc chạy logic nghiệp vụ.

### Tiếp nhận `event_callback`

Event callback có thể chứa các trường như `team_id`, `api_app_id`, `event_id`, `event_time` và object `event`. Lưu `event_id` để chống xử lý trùng. Worker đọc event từ outbox sau khi endpoint đã acknowledgment.

Không dùng `event_time` hoặc `event.ts` làm khóa chống trùng duy nhất. Một message có thể phát sinh nhiều loại event khác nhau; `event_id` định danh delivery event cụ thể từ Slack.

## Acknowledgment trong 3 giây và xử lý event bất đồng bộ

Slack yêu cầu endpoint phản hồi event trong khoảng **3 giây**. Nếu backend làm nhiều việc trong request, chẳng hạn gọi hệ thống ticket, tải file, gửi Slack message khác hoặc chạy workflow dài, endpoint có thể vượt thời hạn.

Mẫu tiếp nhận phù hợp:

1. Xác minh chữ ký và timestamp.
2. Parse envelope và kiểm tra `event_id`, `team_id`, loại event cần hỗ trợ.
3. Ghi event vào outbox hoặc queue bền vững.
4. Trả HTTP 200 ngay sau khi việc lưu thành công.
5. Worker xử lý nghiệp vụ sau acknowledgment.

Không trả 200 trước khi event được lưu nếu ứng dụng cần bảo đảm không mất event. Nếu dùng broker thay cho database outbox, cần biết chính xác lúc nào broker xác nhận publish bền vững; chỉ khi đó mới có thể acknowledgment an toàn.

### Retry headers và event trùng

Khi Slack gửi lại event, request có thể kèm các header:

- `X-Slack-Retry-Num`: số thứ tự lần retry.
- `X-Slack-Retry-Reason`: lý do retry do Slack cung cấp.

Các header này hữu ích cho logging và chẩn đoán, nhưng không thay thế idempotency. Backend vẫn phải dùng `event_id` và unique constraint để tránh xử lý một event nhiều lần. Một event retry hợp lệ vẫn cần được acknowledgment nếu đã lưu trước đó.

Nếu event đã tồn tại trong outbox, trả HTTP 200 để Slack không tiếp tục retry cùng delivery. Nếu event chưa lưu được do lỗi database, trả 5xx để Slack có cơ hội gửi lại theo chính sách retry của Events API. Slack có giới hạn số lần retry; không dựa hoàn toàn vào retry từ Slack làm kho lưu sự kiện lâu dài.

### Tránh xử lý nặng trong controller

Không gọi `chat.postMessage`, `conversations.history`, hệ thống CRM hoặc dịch vụ ticket đồng bộ trong controller nhận event. Những lời gọi này có thể chậm, bị rate limit hoặc timeout. Hãy chuyển event sang worker và áp dụng retry, timeout, idempotency ở tầng xử lý nền.

## Bảo vệ Request URL và Signing Secret

Request URL thường công khai trên Internet, do đó endpoint phải được bảo vệ bằng chữ ký và giới hạn đầu vào.

Các biện pháp cần có:

- Chỉ chấp nhận HTTPS và POST cho route Events API.
- Xác minh chữ ký trên mọi request, bao gồm `url_verification`.
- Kiểm tra timestamp để giảm replay; đồng bộ clock của máy chủ.
- Giới hạn kích thước body, timeout và số request đồng thời.
- Parse JSON sau khi xác minh chữ ký và kiểm tra schema/loại event được phép.
- Kiểm tra `api_app_id` và `team_id` sau xác minh nếu endpoint phục vụ nhiều app/workspace.
- Lưu Signing Secret trong secret manager hoặc cấu hình secret được bảo vệ; không commit vào Git.
- Không log raw body, Signing Secret, bot token hoặc dữ liệu cá nhân không cần thiết.
- Có quy trình xoay Signing Secret và cập nhật secret đồng bộ với cấu hình app.
- Chỉ loại trừ route Events API khỏi CSRF của trình duyệt nếu cần; thay bằng xác minh chữ ký Slack, không tắt CSRF toàn ứng dụng.

Timestamp window giảm nguy cơ replay nhưng không thay thế idempotency. Một request hợp lệ có thể được gửi lại trong cửa sổ hợp lệ hoặc do retry; `event_id` vẫn phải được kiểm tra.

### Chọn secret khi một endpoint nhận nhiều Slack app

Nếu một service nhận event từ nhiều Slack app, không nên thử mọi secret cho mọi request một cách tùy tiện. Có thể tách route theo app hoặc dùng một registry nội bộ gắn route với secret reference. Xác minh chữ ký bằng secret đã chọn, sau đó mới parse body và xác nhận `api_app_id` đúng app. Không lấy một app ID chưa xác minh trong JSON để chọn secret rồi tin ngay body đó.

Khi xoay secret, cần có quy trình chuyển đổi rõ ràng để endpoint và Slack app dùng cùng secret tại thời điểm xác minh. Không để secret cũ tồn tại trong log hoặc file cấu hình không được bảo vệ.

## Phân biệt Events API với Interactivity

Events API và Slack Interactivity đều có thể gọi endpoint HTTPS của ứng dụng và đều sử dụng Signing Secret để xác minh request, nhưng định dạng body khác nhau.

| Đặc điểm | Events API | Interactivity |
|---|---|---|
| Content type thường gặp | `application/json` | `application/x-www-form-urlencoded` |
| Payload | JSON envelope có `type`, `event_id`, `event` hoặc `challenge` | Form có trường `payload` chứa JSON interaction |
| Request URL | Cấu hình trong Event Subscriptions | Cấu hình trong Interactivity & Shortcuts |
| Acknowledgment | HTTP 2xx trong khoảng 3 giây | HTTP 2xx/ack trong khoảng 3 giây |
| Xử lý challenge | `url_verification` và trả `challenge` | Không dùng flow challenge Events API như event callback |
| Chống trùng | Dựa vào `event_id` | Dựa vào interaction/action identity và idempotency nghiệp vụ |

Có thể dùng chung lớp `SlackSignatureVerifier` nếu verifier nhận raw body và header đúng cách. Nhưng nên có controller/parser riêng cho Events API và Interactivity để tránh parse nhầm form payload thành JSON envelope hoặc bỏ qua trường cần thiết.

## Kiểm thử Request URL và chữ ký

Kiểm thử cần bao phủ challenge, chữ ký, timestamp, event callback và retry.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Slack gửi `url_verification` có chữ ký hợp lệ | HTTP 200 và JSON trả lại đúng `challenge` |
| Challenge thiếu hoặc rỗng | Từ chối payload không hợp lệ; không tạo event nghiệp vụ |
| Chữ ký đúng với raw body | Verifier chấp nhận request |
| Thay đổi một byte body sau khi ký | Chữ ký không khớp và request bị từ chối |
| Header signature thiếu hoặc sai version | Request bị từ chối |
| Timestamp quá 5 phút | Request bị từ chối theo replay protection |
| Timestamp hợp lệ và body không bị biến đổi | Verifier chấp nhận |
| `event_callback` hợp lệ | Event được lưu bền vững trước HTTP 200 |
| Event ID đã tồn tại | Không tạo command trùng; vẫn trả HTTP 200 |
| Database/outbox lỗi khi lưu event mới | Không acknowledgment thành công; trả lỗi server phù hợp |
| Slack retry với `X-Slack-Retry-Num` | Log metadata retry; idempotency vẫn dựa trên event ID |
| Worker xử lý event chậm | Request URL vẫn acknowledgment nhanh sau khi lưu bền vững |
| `api_app_id` không khớp app đã cấu hình | Từ chối sau khi xác minh chữ ký |
| Request body vượt giới hạn | Bị chặn ở tầng server/proxy trước khi chiếm quá nhiều tài nguyên |
| Request URL có redirect hoặc TLS lỗi | Kiểm thử cấu hình phát hiện endpoint không đáp ứng |

Trong unit test verifier, dùng Signing Secret giả lập và tự tạo chữ ký đúng theo thuật toán để kiểm tra cả trường hợp hợp lệ lẫn sai. Dùng `Clock.fixed` để test timestamp cũ/mới mà không phụ thuộc đồng hồ thật. Integration test trên Slack app staging xác minh challenge thật, event callback và retry headers.

Không đưa Signing Secret production vào test fixture hoặc log. Không dùng request giả mạo với body chứa dữ liệu khách hàng thật.

## Checklist trước khi đưa Request URL vào vận hành

- [ ] Request URL là HTTPS công khai, certificate hợp lệ và không redirect.
- [ ] Route nhận POST JSON riêng cho Events API.
- [ ] Slack đã xác minh URL qua `url_verification`.
- [ ] Endpoint trả lại đúng `challenge` trong JSON và không enqueue challenge.
- [ ] Mọi request được xác minh `X-Slack-Signature` và `X-Slack-Request-Timestamp`.
- [ ] HMAC-SHA256 được tính trên raw body nguyên vẹn với Signing Secret.
- [ ] Timestamp được kiểm tra trong cửa sổ khoảng 5 phút và clock được đồng bộ.
- [ ] Chữ ký được so sánh constant-time.
- [ ] Không dùng legacy verification token hoặc bot token thay Signing Secret.
- [ ] Event callback được lưu bền vững trước HTTP 200.
- [ ] Có unique key trên `event_id` để chống event retry trùng.
- [ ] Endpoint acknowledgment trong khoảng 3 giây; xử lý nghiệp vụ chạy nền.
- [ ] `X-Slack-Retry-Num`/`X-Slack-Retry-Reason` được ghi nhận an toàn.
- [ ] Signing Secret nằm trong secret manager và có quy trình xoay vòng.
- [ ] Không log raw body, secret, token hoặc dữ liệu nhạy cảm.
- [ ] Events API parser và Interactivity parser được tách theo content type.
- [ ] Có unit test verifier và integration test trên Slack app staging.

## Kết luận

Request URL là endpoint HTTPS nhận POST event từ Slack. Khi cấu hình Event Subscriptions, Slack gửi `url_verification`; backend phải xác minh chữ ký rồi trả chính xác `challenge` trong JSON. Với mọi request, hãy tính HMAC-SHA256 theo chuỗi `v0:{timestamp}:{raw_body}` bằng Signing Secret, kiểm tra timestamp trong khoảng khoảng 5 phút và so sánh chữ ký constant-time trước khi parse payload. Với `event_callback`, lưu event bền vững và chống trùng bằng `event_id`, sau đó trả HTTP 200 trong SLA khoảng 3 giây để worker xử lý nền. Phân biệt Request URL với Incoming Webhook và Interactivity, giữ Signing Secret an toàn, đồng thời kiểm thử challenge, chữ ký, retry và khả năng phục hồi trước khi triển khai.
