# Xác minh `X-Slack-Signature` bằng raw body và signing secret

Slack gửi Events API và interactive payload tới ứng dụng qua HTTP khi app dùng Request URL. Endpoint nhận dữ liệu từ Internet nên phải xác minh request thực sự được ký bởi Slack app của mình trước khi tin vào nội dung. Slack cung cấp `X-Slack-Signature` và `X-Slack-Request-Timestamp`; ứng dụng dùng signing secret để tính lại chữ ký HMAC-SHA256 từ **timestamp và raw request body**, sau đó so sánh với chữ ký nhận được.

Với `SUPPORT_NOTIFICATION_SLACK`, bước xác minh này bảo vệ endpoint nhận event, slash command và Block Kit interaction khỏi request giả mạo. Phải giữ nguyên body bytes như lúc nhận, kiểm tra timestamp để giới hạn replay, và so sánh chữ ký theo cách constant-time. Chỉ sau khi chữ ký hợp lệ mới parse JSON/form payload, tra quyền người dùng hoặc tạo tác vụ nghiệp vụ.

## 1. Vì sao phải xác minh chữ ký?

Giả sử ứng dụng có endpoint `/slack/events` để nhận cảnh báo, mention hoặc button interaction. Nếu endpoint chỉ parse JSON rồi xử lý, bất kỳ client nào biết URL cũng có thể tự gửi một payload trông giống Slack:

- Giả mạo một `app_mention` để kích hoạt workflow.
- Gửi interaction giả để acknowledge hoặc resolve incident.
- Giả mạo user ID nhằm thử vượt qua quy tắc phân quyền.
- Gửi payload lớn hoặc lặp liên tục để làm đầy queue và gây tải cho hệ thống.

HTTPS bảo vệ đường truyền giữa client và server, nhưng bản thân HTTPS không chứng minh request đến từ Slack. Một request giả vẫn có thể gọi HTTPS endpoint công khai. Chữ ký HMAC giúp ứng dụng kiểm tra body và timestamp được tạo bởi bên nắm signing secret của Slack app.

Không xử lý business logic, ghi nhận người nhấp button hoặc enqueue command trước khi xác minh chữ ký thành công. Các bước kiểm tra quyền nghiệp vụ vẫn cần thiết sau xác minh; chữ ký chỉ xác nhận nguồn gốc request, không tự chứng minh user có quyền resolve một incident.

## 2. Phân biệt signing secret với các loại token Slack

Slack app có nhiều credential phục vụ các mục đích khác nhau:

| Credential | Dùng để làm gì | Không dùng để làm gì |
| --- | --- | --- |
| Signing secret | Tính và xác minh `X-Slack-Signature` của HTTP request | Không dùng làm Bearer token gọi Web API |
| Bot token (`xoxb-`) | Gọi Web API theo bot scopes như `chat:write` | Không dùng để xác minh chữ ký HTTP |
| App-level token (`xapp-`) | Mở Socket Mode bằng `connections:write` | Không dùng làm signing secret hoặc bot token |
| Legacy verification token | Cơ chế xác minh cũ | Không dùng cho triển khai mới; thay bằng signing secret và HMAC |

Signing secret nằm trong phần **Basic Information → App Credentials** của Slack app. Đây là secret riêng của app, không phải token nhận được khi cài app vào workspace. Nếu ứng dụng có nhiều Slack app hoặc nhiều môi trường, mỗi app có signing secret riêng; chọn đúng secret theo endpoint/installation đang nhận request.

Trong Spring, đưa signing secret vào secret manager hoặc environment variable như `SLACK_SIGNING_SECRET`. Không commit secret vào `application.yml`, không ghi nó vào log và không gửi nó tới client. Nếu secret bị lộ, hãy xoay vòng theo quy trình quản trị Slack app và cập nhật ứng dụng một cách có kiểm soát.

## 3. Slack tạo chữ ký như thế nào?

Slack gửi hai HTTP header quan trọng:

```http
X-Slack-Request-Timestamp: 1735689600
X-Slack-Signature: v0=0123456789abcdef...
```

Chữ ký được tạo từ một base string có cấu trúc:

```text
v0:{timestamp}:{raw_request_body}
```

Trong đó:

- `v0` là version prefix của thuật toán ký hiện tại.
- `timestamp` là giá trị từ `X-Slack-Request-Timestamp`, biểu diễn Unix time theo giây.
- `raw_request_body` là chính xác bytes body Slack gửi trong HTTP request.

Slack tính HMAC-SHA256 của base string bằng signing secret, rồi biểu diễn digest dưới dạng hexadecimal và thêm prefix `v0=`. Ứng dụng phải dựng lại cùng base string, tính HMAC bằng cùng signing secret và so sánh kết quả.

Không dùng JSON object đã parse để dựng base string. Hai JSON document có thể biểu diễn cùng dữ liệu nhưng khác khoảng trắng, thứ tự field hoặc escape sequence; chữ ký được tính trên byte sequence ban đầu. Với interaction payload dạng `application/x-www-form-urlencoded`, body có thể chứa field `payload` được URL-encode; phải xác minh toàn bộ form body nguyên gốc trước khi decode field đó.

## 4. Quy trình xác minh theo đúng thứ tự

Một endpoint nên thực hiện các bước theo trình tự:

1. Giới hạn kích thước request body và kiểm tra content type được hỗ trợ.
2. Đọc raw body một lần dưới dạng `byte[]`, giữ nguyên bytes.
3. Lấy `X-Slack-Request-Timestamp` và `X-Slack-Signature` từ header.
4. Kiểm tra header tồn tại, timestamp đúng định dạng số và signature đúng version/định dạng.
5. Kiểm tra timestamp nằm trong cửa sổ thời gian cho phép.
6. Tạo base string `v0:{timestamp}:{raw_body}` và tính HMAC-SHA256 bằng signing secret.
7. So sánh digest với chữ ký Slack bằng phép so sánh constant-time.
8. Chỉ khi hợp lệ mới parse JSON hoặc form-urlencoded và tiếp tục xử lý event.

Nếu thiếu header, timestamp sai, request quá cũ hoặc chữ ký không khớp, từ chối request. Không fallback sang legacy verification token, không bỏ qua xác minh khi có exception parse và không xử lý payload một phần.

## 5. Giới hạn replay bằng timestamp

Một chữ ký hợp lệ có thể bị kẻ tấn công ghi lại rồi gửi lại nguyên request. Để giảm nguy cơ replay, Slack khuyến nghị từ chối request có timestamp lệch quá 5 phút so với thời gian hiện tại của server.

Ví dụ:

- Server hiện tại là `12:00:00 UTC`.
- Request timestamp là `11:57:00 UTC`: nằm trong cửa sổ 5 phút, có thể tiếp tục kiểm tra chữ ký.
- Request timestamp là `11:50:00 UTC`: quá cũ, phải từ chối.
- Request timestamp nằm xa trong tương lai: cũng phải từ chối.

Kiểm tra cả request quá cũ lẫn timestamp tương lai. Đồng bộ đồng hồ máy chủ bằng NTP hoặc dịch vụ time sync của hạ tầng; clock drift lớn có thể khiến request hợp lệ bị từ chối hoặc mở rộng cửa sổ replay ngoài dự kiến. Trong ứng dụng Spring, inject `Clock` để kiểm tra thời gian nhất quán và dễ viết unit test.

Timestamp window chỉ giới hạn thời gian replay, không loại bỏ mọi request trùng trong cửa sổ 5 phút. Một request đã ký hợp lệ có thể được gửi lại trong khoảng thời gian đó. Với Events API, dùng `event_id` và unique constraint để deduplicate. Với interaction, dùng idempotency key/action token và state transition có điều kiện. Không dùng timestamp header làm idempotency key duy nhất.

## 6. Giữ nguyên raw body trong Spring MVC

Trong Spring MVC, cách trực tiếp nhất là nhận body dưới dạng `byte[]` ở controller rồi xác minh trước khi parse. Không khai báo `@RequestParam`, `@ModelAttribute`, `MultiValueMap` hoặc DTO JSON ở bước đầu nếu các thành phần đó khiến form/JSON bị parse trước khi verifier nhận được body gốc.

Ví dụ endpoint Events API:

```java
@RestController
public class SlackEventsController {
    private final SlackRequestSignatureVerifier verifier;
    private final ObjectMapper objectMapper;
    private final SlackEventInbox inbox;

    public SlackEventsController(
        SlackRequestSignatureVerifier verifier,
        ObjectMapper objectMapper,
        SlackEventInbox inbox
    ) {
        this.verifier = verifier;
        this.objectMapper = objectMapper;
        this.inbox = inbox;
    }

    @PostMapping(
        path = "/slack/events",
        consumes = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<?> receive(
        @RequestHeader(value = "X-Slack-Request-Timestamp", required = false)
        String timestamp,
        @RequestHeader(value = "X-Slack-Signature", required = false)
        String signature,
        @RequestBody byte[] rawBody
    ) throws IOException {
        verifier.verify(timestamp, signature, rawBody);

        JsonNode payload = objectMapper.readTree(rawBody);
        if ("url_verification".equals(payload.path("type").asText())) {
            return ResponseEntity.ok(
                Map.of("challenge", payload.path("challenge").asText())
            );
        }

        String eventId = payload.path("event_id").asText();
        inbox.storeIfAbsent(eventId, payload);
        return ResponseEntity.ok().build();
    }
}
```

`@RequestBody byte[]` giữ body ở dạng byte array để verifier sử dụng trước khi `ObjectMapper` parse. Trong production, xử lý riêng payload thiếu `event_id`, giới hạn kích thước body và trả lỗi phù hợp. URL verification cũng phải được xác minh chữ ký trước khi trả `challenge`.

Với interaction endpoint, Slack thường gửi `application/x-www-form-urlencoded` có field `payload`. Nhận raw body bytes, xác minh chữ ký trên toàn bộ body, rồi mới decode form và parse JSON nằm trong field `payload`. Không xác minh trên JSON đã decode vì đó không phải chuỗi Slack đã ký.

Nếu cần đặt verifier trong Servlet Filter thay vì controller, filter phải đọc body và cung cấp một request wrapper có thể đọc lại cùng byte sequence cho controller. Một wrapper chỉ cache nội dung sau khi downstream đọc stream có thể không đủ nếu filter cần xác minh trước khi chain chạy. Hãy kiểm thử rõ thứ tự đọc body; tránh vô tình consume input stream rồi để controller nhận body rỗng.

Nếu ứng dụng bật Spring Security CSRF, request POST từ Slack có thể bị CSRF filter từ chối vì không mang browser CSRF token. Chỉ miễn CSRF cho đúng endpoint Slack inbound cần nhận request; vẫn giữ xác minh HMAC, giới hạn body và các kiểm tra nghiệp vụ. Không tắt CSRF trên toàn ứng dụng để làm endpoint webhook hoạt động.

## 7. Cài đặt HMAC-SHA256 trong Java

Đoạn code dưới đây dựng base string bằng cách ghép prefix ASCII với raw body bytes. Cách này tránh decode rồi encode lại body, bảo đảm HMAC được tính trên đúng byte sequence đã nhận.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SlackRequestSignatureVerifier {
    private static final long MAX_CLOCK_SKEW_SECONDS = 300;
    private static final String SIGNATURE_VERSION = "v0";

    private final byte[] signingSecret;
    private final Clock clock;

    public SlackRequestSignatureVerifier(String signingSecret, Clock clock) {
        if (signingSecret == null || signingSecret.isBlank()) {
            throw new IllegalArgumentException("Slack signing secret is required");
        }
        this.signingSecret = signingSecret.getBytes(StandardCharsets.UTF_8);
        this.clock = clock;
    }

    public void verify(
        String timestampHeader,
        String signatureHeader,
        byte[] rawBody
    ) {
        if (rawBody == null) {
            throw new InvalidSlackSignatureException("Missing request body");
        }
        if (timestampHeader == null || !timestampHeader.matches("[0-9]{1,12}")) {
            throw new InvalidSlackSignatureException("Invalid Slack timestamp");
        }
        if (signatureHeader == null
            || !signatureHeader.matches("v0=[0-9a-fA-F]{64}")) {
            throw new InvalidSlackSignatureException("Invalid Slack signature format");
        }

        long requestTimestamp;
        try {
            requestTimestamp = Long.parseLong(timestampHeader);
        } catch (NumberFormatException exception) {
            throw new InvalidSlackSignatureException("Invalid Slack timestamp");
        }

        long now = clock.instant().getEpochSecond();
        if (requestTimestamp < now - MAX_CLOCK_SKEW_SECONDS
            || requestTimestamp > now + MAX_CLOCK_SKEW_SECONDS) {
            throw new InvalidSlackSignatureException("Slack request timestamp is stale");
        }

        byte[] prefix = (SIGNATURE_VERSION + ":" + timestampHeader + ":")
            .getBytes(StandardCharsets.US_ASCII);
        byte[] baseString = Arrays.copyOf(prefix, prefix.length + rawBody.length);
        System.arraycopy(rawBody, 0, baseString, prefix.length, rawBody.length);

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingSecret, "HmacSHA256"));
            byte[] expectedDigest = mac.doFinal(baseString);
            byte[] receivedDigest = HexFormat.of().parseHex(signatureHeader.substring(3));

            if (!MessageDigest.isEqual(expectedDigest, receivedDigest)) {
                throw new InvalidSlackSignatureException("Slack signature mismatch");
            }
        } catch (GeneralSecurityException exception) {
            throw new IllegalStateException("Unable to verify Slack signature", exception);
        }
    }
}

final class InvalidSlackSignatureException extends RuntimeException {
    public InvalidSlackSignatureException(String message) {
        super(message);
    }
}
```

`InvalidSlackSignatureException` là exception nội bộ của ứng dụng. Trong code thực tế, có thể tách phần kiểm tra định dạng và timestamp khỏi phần HMAC để exception dễ phân loại hơn. Ví dụ sử dụng `HexFormat` yêu cầu Java 17, phù hợp với baseline phổ biến của Spring Boot 3. Nếu dự án dùng Java cũ hơn, thay bằng decoder hex đã được kiểm thử.

Điểm quan trọng trong implementation:

- Tạo một `Mac` mới cho mỗi lần xác minh vì `Mac` không thread-safe.
- Dùng thuật toán chính xác `HmacSHA256`.
- Base string chứa timestamp header nguyên dạng và raw body bytes.
- Signature Slack có prefix `v0=`; chỉ phần hex digest được parse thành bytes.
- `MessageDigest.isEqual` thực hiện so sánh digest theo cách constant-time.
- Không dùng `String.equals()` cho phép so sánh chữ ký thông thường.

Không thay `rawBody` bằng JSON serialize lại, không trim body và không chuẩn hóa newline. Một byte khác cũng làm digest khác.

## 8. Cấu hình signing secret trong Spring Boot

Khai báo secret bằng environment variable hoặc secret manager:

```yaml
slack:
  signing-secret: ${SLACK_SIGNING_SECRET}
```

Bind vào cấu hình:

```java
@Validated
@ConfigurationProperties(prefix = "slack")
public record SlackSecurityProperties(
    @NotBlank String signingSecret
) {}
```

Đăng ký verifier như Spring bean:

```java
@Configuration
@EnableConfigurationProperties(SlackSecurityProperties.class)
public class SlackSecurityConfiguration {

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }

    @Bean
    SlackRequestSignatureVerifier slackRequestSignatureVerifier(
        SlackSecurityProperties properties,
        Clock applicationClock
    ) {
        return new SlackRequestSignatureVerifier(
            properties.signingSecret(),
            applicationClock
        );
    }
}
```

Không expose signing secret qua actuator env/configuration endpoints. Không log record cấu hình, không đưa secret vào exception message và không trả lại chi tiết HMAC cho client. Nếu app có nhiều signing secret theo workspace/app installation, resolver phải chọn secret theo endpoint/app context đáng tin cậy; không chọn secret dựa trên một trường `team_id` chưa được xác minh trong body.

## 9. Xử lý request bị từ chối

Tách lỗi xác minh chữ ký khỏi lỗi payload sau khi chữ ký hợp lệ:

| Tình huống | Phản hồi đề xuất | Ghi nhận |
| --- | --- | --- |
| Thiếu timestamp/signature header | HTTP `401 Unauthorized` | Metric invalid signature/header; không log secret |
| Timestamp sai định dạng hoặc ngoài cửa sổ | HTTP `401 Unauthorized` | Metric stale/future timestamp và clock skew |
| Signature không đúng | HTTP `401 Unauthorized` | Metric signature mismatch |
| Chữ ký hợp lệ nhưng JSON/form sai cấu trúc | HTTP `400 Bad Request` | Lỗi parse payload đã xác thực |
| Chữ ký hợp lệ và event đã được lưu bền vững | HTTP `200 OK` | Lưu event ID và kết quả nhận |
| Chữ ký hợp lệ nhưng database/inbox không ghi được | HTTP `5xx` | Để Slack có thể retry theo cơ chế delivery; alert backlog/database |

Không trả HTTP 200 cho request giả mạo chỉ để tránh retry. Ngược lại, nếu chữ ký hợp lệ và event đã được lưu bền vững, phản hồi thành công nhanh rồi xử lý bất đồng bộ. Nếu queue/database chưa nhận được event, không báo thành công như thể event đã được lưu.

Thông báo lỗi cho client nên chung chung, ví dụ “Invalid Slack request”. Log nội bộ có thể phân loại `MISSING_HEADER`, `STALE_TIMESTAMP` hoặc `SIGNATURE_MISMATCH`, nhưng không lưu raw body nhạy cảm hoặc chữ ký đầy đủ.

## 10. Chống replay và duplicate ở tầng nghiệp vụ

Timestamp window ngăn request quá cũ, nhưng không ngăn kẻ tấn công gửi lại một request hợp lệ trong vòng 5 phút nếu họ có được toàn bộ request. Ngoài xác minh HMAC, cần idempotency:

- Với Events API, dùng `event_id` làm unique key. Slack có thể retry delivery nếu endpoint không phản hồi thành công đúng hạn.
- Với interaction, tạo key từ workspace, user, message, action và `action_ts`, hoặc dùng action token một lần gắn với expected version.
- Ghi inbox và idempotency key trong cùng transaction trước khi trả HTTP 200.
- Nếu key đã tồn tại, không chạy lại side effect; trả acknowledgement phù hợp cho request hợp lệ đã nhận trước đó.
- State transition dùng compare-and-set/optimistic locking để một hành động cũ không ghi đè trạng thái mới.

Chữ ký xác thực nguồn gốc request, timestamp giới hạn độ cũ, còn idempotency ngăn side effect lặp. Ba lớp này giải quyết ba vấn đề khác nhau và cần được kết hợp.

## 11. Những lỗi triển khai thường gặp

| Lỗi | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Parse JSON rồi serialize lại trước khi HMAC | Byte sequence có thể thay đổi do whitespace, field order hoặc escaping | Xác minh trên raw body bytes |
| Decode form-urlencoded trước khi HMAC | Chuỗi đã decode khác body Slack ký | HMAC toàn bộ raw form body trước khi parse `payload` |
| Chỉ kiểm tra `X-Slack-Signature` mà bỏ timestamp | Request cũ có thể bị replay | Kiểm tra `X-Slack-Request-Timestamp` trong cửa sổ 5 phút |
| Dùng `String.equals()` | Không phải phép so sánh constant-time phù hợp cho secret-derived digest | Dùng `MessageDigest.isEqual` trên digest bytes |
| Dùng bot token thay signing secret | Credential không cùng mục đích và không tạo được chữ ký tương ứng | Lấy Signing Secret trong App Credentials |
| Dùng legacy verification token | Cơ chế cũ, không thay thế HMAC signing | Dùng signing secret và HMAC-SHA256 |
| Dùng `@RequestParam` để lấy `payload` ngay ở đầu controller | Framework có thể parse body trước khi verifier nhận raw bytes | Nhận `byte[]`, xác minh rồi mới decode form |
| Chấp nhận request khi verifier lỗi | Bỏ qua ranh giới tin cậy | Fail closed; từ chối request |
| Dùng timestamp làm idempotency key duy nhất | Request hợp lệ có thể bị replay trong cửa sổ thời gian | Deduplicate theo `event_id`/interaction action key |
| Log raw body và headers khi lỗi | Có thể làm lộ dữ liệu, response URL hoặc nội dung nhạy cảm | Log mã lỗi, request ID và metadata allowlist |

## 12. Kiểm thử verifier

Verifier là thành phần bảo mật quan trọng nên cần unit test bao phủ dữ liệu đúng, dữ liệu bị sửa và thời gian không hợp lệ. Dùng `Clock.fixed` để test không phụ thuộc đồng hồ thật.

| Test case | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| Chữ ký hợp lệ | Signing secret, timestamp và raw body đúng | Không ném exception |
| Body bị sửa một byte | Tạo signature từ body A, gửi body B | Từ chối `SIGNATURE_MISMATCH` |
| Dùng secret khác | Tính HMAC bằng secret không đúng app | Từ chối |
| Timestamp quá cũ | Timestamp lệch hơn 300 giây | Từ chối trước khi xử lý payload |
| Timestamp quá xa trong tương lai | Timestamp vượt cửa sổ cho phép | Từ chối |
| Thiếu header | Không có timestamp hoặc signature | Từ chối |
| Signature sai version | Prefix không phải `v0=` | Từ chối |
| Signature sai độ dài/ký tự | Digest không phải 64 ký tự hex | Từ chối |
| Body JSON khác whitespace | Signature tính trên body gốc, request gửi body đã format lại | Từ chối |
| Form interaction | Signature tính trên raw `payload=...` | Xác minh thành công trước khi decode form |
| Request lặp trong 5 phút | Cùng timestamp/body/signature được gửi lại | Chữ ký vẫn hợp lệ nhưng inbox deduplicate side effect |

Trong test, tạo chữ ký bằng helper HMAC riêng với signing secret giả và raw body cố định. Không dùng signing secret production. Kiểm tra controller xác minh trước `ObjectMapper.readTree` hoặc form parser; có thể mock verifier và parser để xác nhận parser không được gọi khi signature không hợp lệ.

Ví dụ test với thời gian cố định:

```java
Clock clock = Clock.fixed(
    Instant.parse("2025-01-01T00:00:00Z"),
    ZoneOffset.UTC
);

SlackRequestSignatureVerifier verifier =
    new SlackRequestSignatureVerifier("test-signing-secret", clock);

byte[] rawBody = "{\"type\":\"event_callback\"}"
    .getBytes(StandardCharsets.UTF_8);
String timestamp = "1735689600";
String signature = signForTest("test-signing-secret", timestamp, rawBody);

assertDoesNotThrow(() -> verifier.verify(timestamp, signature, rawBody));
```

`signForTest` chỉ là helper trong test để dựng `v0:{timestamp}:{rawBody}` và HMAC-SHA256; không đưa helper hoặc test secret vào production configuration.

## 13. Kiểm soát proxy, body size và logging

Một số lỗi xuất hiện ở hạ tầng trước khi request tới controller:

- Reverse proxy hoặc API gateway có thể giới hạn body size, timeout hoặc thay đổi encoding.
- Middleware có thể đọc body để logging rồi consume stream trước khi verifier chạy.
- Một filter có thể parse form parameters và làm mất khả năng truy cập raw body.
- Proxy có thể loại bỏ hoặc viết lại header `X-Slack-Request-Timestamp`/`X-Slack-Signature`.

Hãy cấu hình proxy chuyển tiếp nguyên vẹn hai header và body bytes. Không giải nén, serialize lại hoặc chuẩn hóa body trước khi xác minh. Nếu hệ thống cần body caching, dùng wrapper đã được kiểm thử để filter và controller cùng đọc đúng một byte sequence.

Đặt giới hạn request body phù hợp với Events API/interaction payload và từ chối request quá lớn trước khi cấp phát bộ nhớ không giới hạn. Chỉ chấp nhận content type cần thiết. Dùng HTTPS và cấu hình TLS chuẩn. IP allowlisting có thể là lớp phòng thủ bổ sung nếu Slack công bố dải IP phù hợp cho use case, nhưng không thay thế xác minh chữ ký; địa chỉ nguồn có thể thay đổi hoặc request đi qua hạ tầng trung gian.

Log nên có loại endpoint, kết quả verify, mã lỗi nội bộ, request timestamp, độ lệch clock, event ID sau khi parse và correlation ID. Không log signing secret, bot/app token, toàn bộ raw body, Authorization header hoặc `response_url`.

## 14. Vận hành và xoay vòng signing secret

Signing secret phải được quản lý như credential production:

- Cấp quyền đọc secret chỉ cho service nhận Slack request.
- Tách secret giữa development, staging và production; không dùng chung một app nếu cần ranh giới bảo mật rõ ràng.
- Có quy trình cập nhật secret, restart/reload ứng dụng và kiểm tra request sau khi thay đổi.
- Nếu cần chuyển secret không gián đoạn, chỉ hỗ trợ current/previous secret trong một cửa sổ chuyển đổi được kiểm soát và có thời hạn; không chấp nhận nhiều secret tùy ý vô thời hạn.
- Ghi audit việc thay secret nhưng không ghi giá trị secret.
- Khi nghi ngờ lộ secret, thu hồi/rotate trong Slack app và cập nhật secret manager ngay.

Nếu ứng dụng nhận request cho nhiều app, định tuyến tới verifier theo endpoint hoặc app configuration đã biết. Không thử lần lượt tất cả signing secret rồi chấp nhận secret nào khớp mà không có giới hạn; cách đó làm mở rộng phạm vi credential và khiến audit khó hiểu.

## 15. Metrics và cảnh báo bảo mật

Theo dõi:

- Tổng số request Slack nhận được theo endpoint và content type.
- Số request signature hợp lệ/không hợp lệ.
- Số request bị từ chối do timestamp cũ hoặc timestamp tương lai.
- Độ lệch giữa request timestamp và server clock.
- Số request bị từ chối do body quá lớn hoặc content type không hỗ trợ.
- Tỷ lệ event trùng theo `event_id` và interaction action key.
- Thời gian xác minh HMAC và thời gian ghi inbox.
- Số lần database/inbox lỗi sau khi signature hợp lệ.

Không đưa signing secret, signature đầy đủ, raw body hoặc user ID vào metric label. Nếu signature mismatch tăng đột ngột, kiểm tra secret có bị rotate mà ứng dụng chưa cập nhật, proxy có thay body/header, clock sync và endpoint có nhận request giả mạo hay không. Không tự động tắt verifier để khôi phục lưu lượng.

## 16. Nguyên tắc áp dụng

- Dùng signing secret trong Slack App Credentials; không dùng bot token, app-level token hoặc legacy verification token.
- Xác minh `X-Slack-Signature` theo HMAC-SHA256 với base string `v0:{timestamp}:{raw_body}`.
- Giữ nguyên raw body bytes; xác minh trước JSON parsing hoặc form decoding.
- Kiểm tra `X-Slack-Request-Timestamp` và từ chối request lệch quá 5 phút.
- So sánh digest bằng `MessageDigest.isEqual`, không dùng `String.equals()`.
- Fail closed khi thiếu header, timestamp sai hoặc signature không khớp.
- Sau xác minh vẫn phải kiểm tra workspace, user, quyền, action token và state transition.
- Dùng `event_id`/idempotency key để chống request replay hoặc delivery trùng trong cửa sổ thời gian.
- Giữ signing secret trong secret manager, giới hạn quyền truy cập và có quy trình rotation.
- Bảo đảm proxy/filter không đọc mất, sửa hoặc serialize lại body trước verifier.
- Kiểm thử chữ ký đúng/sai, body bị thay đổi, timestamp cũ/tương lai, form payload và request lặp.

Xác minh `X-Slack-Signature` đúng cách tạo ranh giới tin cậy cho mọi HTTP request đi vào ứng dụng từ Slack. Khi kết hợp raw body nguyên vẹn, HMAC-SHA256, timestamp window, constant-time comparison và idempotency, ứng dụng Java/Spring có thể loại request giả mạo trước khi chúng tác động tới hệ thống thông báo hoặc trạng thái incident.

## Tài liệu tham khảo

- [Slack Developer Docs — Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack Developer Docs — Events API](https://docs.slack.dev/apis/events-api/)
- [Slack Developer Docs — Interactivity](https://docs.slack.dev/interactivity/handling-user-interaction/)
