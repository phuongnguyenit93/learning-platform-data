# Chữ ký không khớp do body bị chuyển đổi, sai secret hoặc lệch thời gian

Slack ký mỗi HTTP request gửi tới Request URL của ứng dụng bằng Signing Secret. Ứng dụng xác minh chữ ký từ header `X-Slack-Signature`, timestamp trong `X-Slack-Request-Timestamp` và **raw request body đúng như Slack đã gửi**. Nếu body bị parse rồi serialize lại, form data bị decode/re-encode, proxy thay đổi nội dung hoặc server dùng sai Signing Secret, phép kiểm tra HMAC sẽ không khớp.

Một nguyên nhân khác là đồng hồ máy chủ lệch so với Slack. Request timestamp được dùng để giới hạn tuổi request; Slack hướng dẫn chỉ chấp nhận timestamp nằm trong khoảng 5 phút so với thời gian hiện tại. Do đó, cần đồng thời kiểm tra body, secret, thuật toán HMAC và clock. Không được bỏ xác minh chữ ký chỉ để webhook hoạt động trở lại.

## 1. Slack tạo chữ ký từ những thành phần nào?

Slack gửi hai header quan trọng:

- `X-Slack-Request-Timestamp`: Unix timestamp tính bằng giây tại thời điểm Slack tạo request.
- `X-Slack-Signature`: chữ ký HMAC có version prefix, hiện dùng định dạng `v0=...`.

Ứng dụng tạo signature base string theo đúng thứ tự:

```text
v0:{timestamp}:{raw_request_body}
```

Trong đó:

- `v0` là version prefix của signature scheme.
- `timestamp` là nguyên văn giá trị header `X-Slack-Request-Timestamp`.
- `raw_request_body` là toàn bộ body nhận được, giữ nguyên byte và thứ tự ký tự.

Ứng dụng dùng Signing Secret của Slack app làm khóa HMAC-SHA256 trên base string. Sau đó biểu diễn digest dưới dạng hexadecimal và thêm prefix `v0=` để so sánh với `X-Slack-Signature`.

Không ký JSON object sau khi deserialize. Ví dụ hai body sau có thể biểu diễn cùng dữ liệu JSON nhưng là hai chuỗi khác nhau:

```json
{"type":"event_callback","team_id":"T123","event":{"type":"app_mention"}}
```

```json
{
  "type": "event_callback",
  "team_id": "T123",
  "event": { "type": "app_mention" }
}
```

Whitespace, thứ tự property, newline và encoding đều là một phần của raw body. Chữ ký của body thứ nhất không hợp lệ cho body thứ hai.

## 2. Signing Secret khác Bot Token và Verification Token

Các credential Slack có mục đích riêng:

| Credential | Mục đích | Dùng để xác minh HTTP signature? |
|---|---|---|
| Signing Secret | Tạo và kiểm tra HMAC signature của request từ Slack | Có |
| Bot Token (`xoxb-...`) | Gọi Slack Web API với quyền bot | Không |
| User Token (`xoxp-...`) | Gọi Web API theo quyền user được cấp | Không |
| App-level Token (`xapp-...`) | Kết nối Socket Mode hoặc các chức năng cấp app có scope phù hợp | Không |
| Verification Token cũ | Cơ chế xác minh legacy trong payload cũ | Không dùng thay Signing Secret |

Signing Secret được lấy từ phần Basic Information của Slack app. Hãy nạp secret từ secret manager/environment phù hợp, không hard-code trong source hoặc commit vào repository.

Không thử HMAC bằng Bot Token, App-level Token, Incoming Webhook URL hoặc Verification Token. Nếu secret sai, mọi request hợp lệ đều có thể bị từ chối dù body và timestamp chính xác.

## 3. Vì sao raw body phải được giữ nguyên?

HMAC xác minh byte sequence, không xác minh ý nghĩa JSON sau khi parse. Những thao tác sau có thể làm chữ ký không còn khớp:

- Đọc JSON thành object rồi serialize lại với thứ tự key hoặc whitespace khác.
- Decode `application/x-www-form-urlencoded` rồi encode lại với cách escape khác.
- Chuyển `+` thành space hoặc thay đổi percent-encoding như `%2F` và `/`.
- Đổi charset hoặc chuẩn hóa Unicode.
- Chuẩn hóa line ending `\r\n` thành `\n`.
- Middleware đọc request stream trước filter xác minh, khiến filter nhận body rỗng hoặc chỉ còn phần còn lại.
- Reverse proxy, API gateway hoặc WAF rewrite body, thêm/bớt byte hoặc giải nén request trước khi chuyển tiếp.
- Dùng `getParameter()`/`getParameterMap()` cho form request trước khi lấy raw body.

Với Slack Events API, body thường là JSON. Với slash command và một số interactive payload, body thường là form-urlencoded và có trường `payload` chứa JSON đã encode. Trong cả hai trường hợp, signature được tính trên **toàn bộ HTTP body nguyên gốc**, không phải JSON con sau khi lấy `payload` và không phải parameter map đã parse.

## 4. Thứ tự xử lý đúng trong Spring

Filter xác minh chữ ký phải chạy trước các thành phần parse hoặc tiêu thụ body. Một pipeline HTTP phù hợp:

1. Nhận request và áp giới hạn kích thước body.
2. Đọc hai header Slack.
3. Đọc raw body thành byte array có giới hạn kích thước.
4. Kiểm tra timestamp có nằm trong cửa sổ cho phép.
5. Tính HMAC-SHA256 từ Signing Secret và raw body.
6. So sánh chữ ký bằng phép so sánh constant-time.
7. Nếu hợp lệ, chuyển request wrapper có thể đọc lại body cho Spring MVC/Bolt handler.
8. Chỉ sau xác minh mới parse JSON/form và thực hiện nghiệp vụ.

Không đặt một filter parse form hoặc logging request body đứng trước signature filter. Nếu dùng Spring Security, servlet filter hoặc API gateway, kiểm tra thứ tự thực tế chứ không chỉ thứ tự khai báo bean.

### Lưu ý về `ContentCachingRequestWrapper`

`ContentCachingRequestWrapper` của Spring cache nội dung khi downstream đọc stream; nó không tự động làm cho body có thể đọc lại nếu filter đã đọc hết stream trước khi gọi `filterChain.doFilter(...)`. Nếu filter cần đọc body để xác minh rồi vẫn chuyển body cho controller, hãy dùng một request wrapper có lưu byte array và tạo input stream mới từ byte array đó, hoặc một cơ chế replayable body đã được kiểm thử.

## 5. Hàm xác minh HMAC-SHA256 bằng Java

Ví dụ dưới đây nhận raw body dạng `byte[]`, không parse body trước. Nó kiểm tra format header, timestamp trong cửa sổ 5 phút và so sánh chữ ký constant-time.

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.HexFormat;
import java.util.regex.Pattern;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SlackSignatureVerifier {
    private static final Pattern TIMESTAMP = Pattern.compile("[0-9]{1,12}");
    private static final Pattern SIGNATURE = Pattern.compile("v0=[0-9a-f]{64}");
    private static final long MAX_CLOCK_SKEW_SECONDS = 5 * 60;

    private SlackSignatureVerifier() {}

    public static boolean isValid(
            String signingSecret,
            String requestTimestamp,
            String slackSignature,
            byte[] rawBody,
            Clock clock) {

        if (signingSecret == null || signingSecret.isBlank()
                || requestTimestamp == null
                || slackSignature == null
                || rawBody == null
                || clock == null) {
            return false;
        }

        if (!TIMESTAMP.matcher(requestTimestamp).matches()
                || !SIGNATURE.matcher(slackSignature).matches()) {
            return false;
        }

        long requestEpochSeconds;
        try {
            requestEpochSeconds = Long.parseLong(requestTimestamp);
        } catch (NumberFormatException e) {
            return false;
        }

        long now = clock.instant().getEpochSecond();
        if (Math.abs(now - requestEpochSeconds) > MAX_CLOCK_SKEW_SECONDS) {
            return false;
        }

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            SecretKeySpec key = new SecretKeySpec(
                signingSecret.getBytes(StandardCharsets.UTF_8), "HmacSHA256");
            mac.init(key);

            byte[] prefix = ("v0:" + requestTimestamp + ":")
                .getBytes(StandardCharsets.UTF_8);
            mac.update(prefix);
            byte[] digest = mac.doFinal(rawBody);

            String expected = "v0=" + HexFormat.of().formatHex(digest);
            return MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.US_ASCII),
                slackSignature.getBytes(StandardCharsets.US_ASCII));
        } catch (Exception e) {
            // Ghi metric/log mã lỗi nội bộ đã redact; không log secret hoặc body.
            return false;
        }
    }
}
```

`HexFormat` có từ Java 17. Nếu dự án dùng Java 8/11, thay bằng helper chuyển byte array thành lowercase hexadecimal. Regex timestamp giới hạn độ dài để tránh giá trị bất thường; cửa sổ 5 phút là chính sách kiểm tra freshness theo hướng dẫn Slack. Dùng `Clock` được inject để test timestamp xác định.

`Math.abs(now - requestEpochSeconds)` an toàn trong ví dụ vì header đã bị giới hạn 12 chữ số; nếu thay đổi validation, cần tránh overflow khi tính độ lệch. Trong production, có thể tách lỗi format, timestamp và HMAC để metric chính xác hơn, nhưng không trả chi tiết đó cho client không xác thực.

Không dùng `String.equals()` hoặc `==` để so sánh chữ ký. `MessageDigest.isEqual()` giúp tránh so sánh dừng sớm theo vị trí byte khác nhau. Chỉ so sánh chuỗi signature sau khi đã kiểm tra định dạng và dùng ASCII.

## 6. Xử lý body form-urlencoded và JSON

Signature filter không cần biết payload là JSON hay form. Nó chỉ cần giữ nguyên raw bytes và xác minh trước khi parse.

### JSON Events API

Ví dụ raw body:

```json
{"type":"event_callback","team_id":"T123","event_id":"Ev123"}
```

Ký đúng chuỗi byte của toàn bộ JSON trên. Không parse thành `JsonNode` rồi serialize lại trước khi HMAC.

### Slash command hoặc interactive payload

Ví dụ raw body form-urlencoded:

```text
token=legacy-token&team_id=T123&command=%2Fnotify&text=hello+world
```

Với interactive payload, body có thể chứa `payload=%7B%22type%22%3A...`. HMAC phải dùng nguyên văn toàn bộ body form-urlencoded. Không lấy giá trị `payload` đã decode rồi xác minh riêng JSON bên trong.

Nếu filter gọi `request.getParameter("payload")` trước khi đọc body, servlet container có thể parse/tiêu thụ form body. Hãy đảm bảo signature filter chạy trước parameter parsing hoặc dùng wrapper đã lưu raw body.

## 7. Ví dụ filter cho Spring Servlet

Filter dưới đây minh họa thứ tự xử lý. Hàm `readBoundedBody` phải giới hạn kích thước, còn `CachedBodyHttpServletRequest` là wrapper trả lại stream mới từ byte array đã đọc.

```java
@Component
public class SlackSignatureFilter extends OncePerRequestFilter {
    private static final int MAX_BODY_BYTES = 1024 * 1024;

    private final SlackSignatureVerifier verifier;
    private final SlackSecretProvider secretProvider;
    private final Clock clock;

    public SlackSignatureFilter(
            SlackSignatureVerifier verifier,
            SlackSecretProvider secretProvider,
            Clock clock) {
        this.verifier = verifier;
        this.secretProvider = secretProvider;
        this.clock = clock;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain) throws ServletException, IOException {

        if (!isSlackRequestPath(request.getRequestURI())) {
            filterChain.doFilter(request, response);
            return;
        }

        String timestamp = request.getHeader("X-Slack-Request-Timestamp");
        String signature = request.getHeader("X-Slack-Signature");
        byte[] rawBody = readBoundedBody(request.getInputStream(), MAX_BODY_BYTES);

        boolean valid = verifier.isValid(
            secretProvider.currentSigningSecret(),
            timestamp,
            signature,
            rawBody,
            clock
        );

        if (!valid) {
            response.sendError(HttpServletResponse.SC_UNAUTHORIZED);
            return;
        }

        HttpServletRequest replayable =
            new CachedBodyHttpServletRequest(request, rawBody);
        filterChain.doFilter(replayable, response);
    }

    private boolean isSlackRequestPath(String path) {
        return path.startsWith("/slack/");
    }
}
```

`readBoundedBody`, `CachedBodyHttpServletRequest`, `SlackSecretProvider` và cách đăng ký bean là các thành phần ứng dụng cần triển khai. Không dùng `readAllBytes()` không giới hạn cho endpoint công khai; kiểm tra `Content-Length` chỉ là bước sơ bộ vì request có thể dùng chunked transfer. Giới hạn body phải được áp dụng ngay trong lúc đọc stream.

Ví dụ chỉ áp dụng cho servlet stack. Nếu dùng WebFlux, cần xác minh trên `DataBuffer` trước khi decode body và bảo đảm không consume buffer khiến handler phía sau không đọc được. Không sao chép servlet filter vào WebFlux.

### Request wrapper phải replay được body

Wrapper cần lưu byte array và override cả `getInputStream()` lẫn `getReader()` để controller có thể đọc lại từ đầu. Với Jakarta Servlet, input stream được tạo từ `ByteArrayInputStream`:

```java
public final class CachedBodyHttpServletRequest extends HttpServletRequestWrapper {
    private final byte[] body;

    public CachedBodyHttpServletRequest(HttpServletRequest request, byte[] body) {
        super(request);
        this.body = body.clone();
    }

    @Override
    public ServletInputStream getInputStream() {
        ByteArrayInputStream input = new ByteArrayInputStream(body);
        return new ServletInputStream() {
            @Override
            public int read() {
                return input.read();
            }

            @Override
            public boolean isFinished() {
                return input.available() == 0;
            }

            @Override
            public boolean isReady() {
                return true;
            }

            @Override
            public void setReadListener(ReadListener listener) {
                throw new UnsupportedOperationException(
                    "Async non-blocking reads are not supported by this wrapper");
            }
        };
    }

    @Override
    public BufferedReader getReader() throws IOException {
        String encoding = getCharacterEncoding();
        Charset charset = encoding == null
            ? StandardCharsets.UTF_8
            : Charset.forName(encoding);
        return new BufferedReader(
            new InputStreamReader(getInputStream(), charset));
    }
}
```

Wrapper rút gọn này dành cho Spring MVC synchronous request body. Nếu ứng dụng bật Servlet async/non-blocking I/O, cần triển khai `ReadListener` đúng contract hoặc dùng wrapper đã được kiểm thử cho async. Không dùng code rút gọn này như implementation non-blocking tổng quát.

## 8. Các nguyên nhân body bị chuyển đổi ở reverse proxy hoặc middleware

Nếu HMAC đúng trong unit test nhưng sai khi chạy qua staging/production, hãy so sánh body tại ranh giới ingress và ứng dụng. Các điểm cần kiểm tra:

- API gateway/WAF có đọc và serialize lại JSON không?
- Middleware logging có consume request body trước signature filter không?
- Proxy có chuyển đổi charset, newline hoặc form encoding không?
- Có filter nào gọi `getParameterMap()` hoặc `getReader()` trước khi xác minh không?
- Request có bị decompress/recompress hoặc rewrite content encoding không?
- Body có bị giới hạn/cắt cụt bởi ingress không?
- Header `X-Slack-Signature` và `X-Slack-Request-Timestamp` có được forward nguyên vẹn không?
- Ứng dụng có đang xác minh body sau khi framework đã parse thành object không?

Trong Nginx hoặc ingress controller, bảo đảm các header Slack được forward và body không bị custom middleware sửa đổi. Header HTTP không phân biệt chữ hoa/chữ thường, nhưng tên header Slack phải được đọc đúng. Không tự tạo lại signature header ở proxy bằng một giá trị khác.

Không log raw body để so sánh trong production nếu payload có thông tin cá nhân hoặc nội dung nhạy cảm. Khi cần chẩn đoán, dùng staging payload giả, body length, content type, hash nội bộ và trace ID. Hash body cũng cần được xử lý như dữ liệu có thể liên kết với request; đặt retention phù hợp.

## 9. Sai Signing Secret hoặc cấu hình secret

Nếu raw body không thay đổi và timestamp hợp lệ nhưng chữ ký vẫn sai, kiểm tra:

- Secret có thuộc đúng Slack app ID không?
- Staging có đang dùng secret của development app hoặc ngược lại không?
- Secret có bị thêm newline, dấu ngoặc kép hoặc khoảng trắng khi đọc từ environment/secret file không?
- Secret store đã rotate nhưng pod cũ vẫn dùng giá trị cache không?
- Nhiều Slack app/installation có đang dùng chung một filter nhưng cần secret khác nhau không?
- Secret có bị copy nhầm với Bot Token, App-level Token hoặc Verification Token không?

Với một Slack app có một Signing Secret, cấu hình secret theo app deployment. Nếu một service nhận request từ nhiều Slack app, cần xác định app/endpoint và chọn secret tương ứng theo cấu hình đáng tin cậy; không chọn secret bằng `api_app_id` chưa xác minh rồi tin payload trước khi HMAC.

Không thử lần lượt mọi secret trong secret store cho đến khi một chữ ký khớp. Cách đó làm tăng bề mặt tấn công và che giấu lỗi định tuyến. Hãy ánh xạ endpoint tới đúng app/secret đã cấu hình; nếu hỗ trợ nhiều secret trong giai đoạn rotation, giới hạn tập secret được phép và audit việc thay đổi.

## 10. Lệch thời gian và timestamp cũ

Slack dùng timestamp để ngăn request cũ bị phát lại. Ứng dụng nên từ chối request có độ lệch thời gian tuyệt đối lớn hơn 5 phút theo hướng dẫn Slack.

Các nguyên nhân phổ biến:

- VM/container host chưa đồng bộ NTP.
- Đồng hồ hệ điều hành bị chỉnh thủ công hoặc drift.
- Node trong cluster có thời gian khác nhau.
- Ứng dụng dùng timezone local hoặc parse timestamp như milliseconds thay vì seconds.
- Timestamp header bị middleware thay đổi hoặc ứng dụng đọc nhầm header.
- Test dùng timestamp cố định nhưng verifier dùng system clock thật.

Timestamp header là Unix epoch seconds, không phải milliseconds. So sánh với `Clock.instant().getEpochSecond()`; không parse thành local date/time hoặc dùng timezone mặc định.

### Đồng bộ clock

- Bật NTP/chrony hoặc dịch vụ time synchronization được nền tảng hỗ trợ.
- Theo dõi clock offset trên từng node/container host.
- Dùng `Clock` inject trong Java để test và kiểm soát thời gian.
- Đặt alert khi clock offset vượt ngưỡng vận hành nhỏ hơn nhiều so với cửa sổ 5 phút.
- Sau khi chỉnh clock, xác minh tất cả replica đều đồng bộ.

Không nới cửa sổ timestamp lên hàng giờ chỉ để giảm lỗi. Cửa sổ rộng làm tăng thời gian một request cũ có thể được chấp nhận và làm yếu replay protection.

## 11. Timestamp hợp lệ vẫn chưa loại bỏ mọi replay

Timestamp freshness ngăn request cũ hơn cửa sổ cho phép, nhưng một request hợp lệ có thể bị gửi lại trong chính cửa sổ 5 phút. Chữ ký vẫn đúng vì body và timestamp không thay đổi.

Vì vậy, sau khi xác minh HMAC, ứng dụng vẫn cần idempotency:

- Với Events API, dùng `event_id` làm khóa deduplication.
- Với button/interactivity, tạo khóa từ team/workspace, user, `action_id`, `action_ts`, channel và message timestamp theo payload có sẵn.
- Với slash command, dùng định danh request phù hợp với loại command và lưu kết quả xử lý để tránh chạy side effect lặp.
- Với event retry, ghi nhận header `X-Slack-Retry-Num` và `X-Slack-Retry-Reason` nếu có, nhưng không dùng chúng thay cho idempotency key.

Không deduplicate chỉ bằng timestamp vì nhiều request hợp lệ có thể cùng giây. Không dùng chữ ký như ID nghiệp vụ duy nhất cho mọi loại request. Xác minh signature trả lời câu hỏi “request có được ký bằng secret đúng không?”; idempotency trả lời câu hỏi “nghiệp vụ này đã được xử lý chưa?”.

## 12. Phân biệt HTTP signature verification và Socket Mode

HMAC `X-Slack-Signature` áp dụng cho HTTP request Slack gửi tới Request URL. Với Socket Mode, ứng dụng nhận envelope qua WebSocket đã được xác thực bằng App-level Token và acknowledge bằng response chứa `envelope_id`.

| Luồng | Cơ chế xác minh/ack |
|---|---|
| Events API qua HTTP | Xác minh HMAC-SHA256 từ Signing Secret, timestamp và raw body; sau đó trả HTTP response đúng hạn |
| Interactivity/Slash Commands qua HTTP | Xác minh cùng HMAC trên raw form body trước khi parse; trả HTTP response đúng hạn |
| Events API/Interactivity qua Socket Mode | Không xác minh HMAC HTTP cho từng envelope; ack trên WebSocket bằng `envelope_id` |

Không áp dụng HMAC verifier vào Socket Mode envelope và không bỏ HMAC khỏi HTTP endpoint chỉ vì ứng dụng cũng đang chạy Socket Mode cho một luồng khác. Chọn đúng transport cho từng endpoint.

## 13. Phản hồi khi chữ ký không hợp lệ

Nếu thiếu header, timestamp sai định dạng/quá cũ hoặc HMAC không khớp, không gọi handler nghiệp vụ. Với HTTP endpoint, trả lỗi xác thực như `401 Unauthorized` hoặc `403 Forbidden` theo quy ước ứng dụng và ghi metric an toàn. Không trả về expected signature, Signing Secret hoặc nội dung raw body.

Slack có thể xem response không phải 2xx là delivery thất bại và áp dụng retry theo loại event/transport. Tuy nhiên, request có chữ ký không hợp lệ không được xử lý chỉ để tránh retry. Điều tra cấu hình ingress, secret và clock; sau khi sửa, xác minh bằng request mới hợp lệ.

Với request hợp lệ, chỉ acknowledge sau khi xác minh và ghi nhận event/command bền vững theo thiết kế. Đừng thực hiện nghiệp vụ trước khi HMAC được kiểm tra.

## 14. Kiểm thử verifier bằng `Clock` cố định

Unit test nên tự tạo signature từ test secret và raw body. Không cần gửi request ra Slack để xác minh thuật toán HMAC.

```java
class SlackSignatureVerifierTest {
    private static final String SECRET = "test-signing-secret";
    private static final String TIMESTAMP = "1797163200";
    private static final Clock CLOCK = Clock.fixed(
        Instant.ofEpochSecond(1797163200), ZoneOffset.UTC);

    @Test
    void acceptsMatchingSignatureForExactRawBody() {
        byte[] body = "{\"type\":\"event_callback\"}"
            .getBytes(StandardCharsets.UTF_8);
        String signature = TestSlackSignature.sign(SECRET, TIMESTAMP, body);

        assertTrue(SlackSignatureVerifier.isValid(
            SECRET, TIMESTAMP, signature, body, CLOCK));
    }

    @Test
    void rejectsBodyChangedByOneByte() {
        byte[] signedBody = "{\"type\":\"event_callback\"}"
            .getBytes(StandardCharsets.UTF_8);
        String signature = TestSlackSignature.sign(SECRET, TIMESTAMP, signedBody);
        byte[] changedBody = "{\"type\": \"event_callback\"}"
            .getBytes(StandardCharsets.UTF_8);

        assertFalse(SlackSignatureVerifier.isValid(
            SECRET, TIMESTAMP, signature, changedBody, CLOCK));
    }

    @Test
    void rejectsWrongSecret() {
        byte[] body = "payload=hello+world".getBytes(StandardCharsets.UTF_8);
        String signature = TestSlackSignature.sign(SECRET, TIMESTAMP, body);

        assertFalse(SlackSignatureVerifier.isValid(
            "another-secret", TIMESTAMP, signature, body, CLOCK));
    }
}
```

`TestSlackSignature.sign` là helper test dùng cùng thuật toán HMAC nhưng chỉ được đặt trong source test. Để tránh test verifier và helper cùng mắc một lỗi, nên bổ sung một test vector đã được tạo độc lập hoặc đối chiếu với ví dụ xác minh chính thức của Slack.

### Các test biên bắt buộc

- Header signature thiếu hoặc sai prefix `v0=`.
- Digest không đủ 64 ký tự hex hoặc chứa ký tự không hợp lệ.
- Timestamp thiếu, không phải số, quá dài hoặc parse overflow.
- Timestamp cũ hơn 300 giây và tương lai xa hơn 300 giây bị từ chối.
- Timestamp đúng ở ranh giới cửa sổ theo policy được định nghĩa.
- Raw body rỗng và raw body có Unicode.
- Body có whitespace/newline khác nhưng cùng JSON semantics phải không dùng chung signature.
- Form-urlencoded có `+`, `%2F`, `%26` và ký tự tiếng Việt được xác minh trên raw bytes.
- Secret có newline ngoài ý muốn bị phát hiện trong cấu hình test.
- HMAC đúng nhưng `event_id` đã xử lý phải không chạy side effect lần hai.

## 15. Integration test qua Spring filter và reverse proxy

Unit test verifier không phát hiện filter order hoặc proxy rewrite. Hãy kiểm thử đường đi đầy đủ:

1. Tạo request body JSON và form-urlencoded bằng byte array xác định.
2. Tạo signature từ đúng raw bytes và timestamp.
3. Gửi qua MockMvc hoặc test server để xác minh filter nhận body đúng.
4. Xác nhận controller đọc lại được body sau khi filter xác minh.
5. Thêm một filter test cố ý parse body trước verifier để chứng minh thứ tự sai bị phát hiện.
6. Chạy test qua staging ingress/reverse proxy với payload fixture giống Slack.
7. Xác nhận proxy giữ nguyên body bytes và hai Slack headers.
8. Kiểm tra request body lớn hơn limit bị từ chối trước khi cấp nhiều memory.
9. Kiểm tra request signature sai không làm phát sinh database write hoặc side effect.
10. Kiểm tra request retry hợp lệ được deduplicate theo event/interaction ID.

Nếu test trực tiếp trong controller nhưng bỏ qua servlet filter, bạn chưa kiểm tra được phần dễ gây lỗi nhất: request body có bị tiêu thụ hoặc biến đổi trước khi HMAC chạy hay không.

## 16. Log và metrics cho lỗi chữ ký

Ghi log có cấu trúc, không ghi secret hoặc raw payload.

Các trường có thể ghi:

- Endpoint/route alias.
- `api_app_id` chỉ sau khi request đã được xác minh; trước đó dùng route config alias.
- Content type và body length.
- Kết quả kiểm tra header presence/format.
- Timestamp skew theo giây, không ghi raw signature.
- Kết quả HMAC pass/fail.
- Replica/pod ID, release version và trace ID.
- Event type/event ID sau khi xác minh và parse.
- Request retry metadata nếu có.

Metrics gợi ý:

| Metric | Mục đích |
|---|---|
| `slack_signature_verification_total{result}` | Đếm request pass/fail |
| `slack_signature_failure_total{reason}` | Phân biệt missing_header, invalid_format, stale_timestamp, mismatch |
| `slack_request_timestamp_skew_seconds` | Theo dõi độ lệch thời gian |
| `slack_request_body_bytes` | Theo dõi kích thước body |
| `slack_event_duplicate_total{event_type}` | Đếm request hợp lệ nhưng đã xử lý trước |

Không đưa raw signature, Signing Secret, token hoặc body vào metric label. Nếu mismatch tăng đột ngột ngay sau deploy, đối chiếu release, filter order, proxy config và secret version.

## 17. Runbook khi Slack báo chữ ký không khớp

1. Xác định endpoint/Slack app và thời điểm lỗi bắt đầu.
2. Kiểm tra `X-Slack-Signature` và `X-Slack-Request-Timestamp` có được forward đầy đủ không; không log giá trị signature trong ticket công khai.
3. Kiểm tra timestamp skew trên tất cả replica và NTP/chrony.
4. Xác minh Signing Secret thuộc đúng Slack app/environment và không có newline/whitespace ngoài ý muốn.
5. Xác nhận filter xác minh chạy trước JSON/form parsing, logging và parameter access.
6. Kiểm tra raw body có bị proxy, gateway, WAF hoặc middleware sửa đổi không.
7. Dùng payload test giả và signature được tạo độc lập để so sánh byte length/hash tại ingress và ứng dụng.
8. Kiểm tra thuật toán HMAC-SHA256, base string `v0:{timestamp}:{raw_body}`, encoding UTF-8 và hex prefix.
9. Kiểm tra phép so sánh signature dùng constant-time.
10. Sau khi xác minh hoạt động, kiểm tra deduplication để request retry không chạy side effect hai lần.
11. Theo dõi signature mismatch, timestamp skew và event delivery sau khi rollout cấu hình sửa lỗi.

Không tắt signature verification, không chấp nhận mọi request khi thiếu header và không nới timestamp window tùy tiện. Nếu cần khôi phục dịch vụ, dùng endpoint/test path riêng được kiểm soát thay vì bỏ bảo vệ của endpoint Slack production.

## 18. Checklist trước khi triển khai

- [ ] Signing Secret lấy từ secret store và đúng Slack app/environment.
- [ ] Không dùng Bot Token, App-level Token hoặc Verification Token để tính HMAC.
- [ ] Đọc `X-Slack-Request-Timestamp` và `X-Slack-Signature` trước khi parse body.
- [ ] HMAC base string đúng `v0:{timestamp}:{raw_body}`.
- [ ] HMAC-SHA256, hex lowercase và prefix `v0=` được xử lý đúng.
- [ ] So sánh signature bằng constant-time comparison.
- [ ] Timestamp được kiểm tra trong cửa sổ 5 phút; clock đồng bộ.
- [ ] Raw body được giữ nguyên byte, bao gồm form-urlencoded payload.
- [ ] Request wrapper cho phép downstream đọc lại body.
- [ ] Filter chạy trước middleware có thể consume/transform body.
- [ ] Proxy forward Slack headers và không rewrite body.
- [ ] Có giới hạn kích thước request body.
- [ ] Có idempotency/deduplication sau xác minh chữ ký.
- [ ] Invalid signature không chạy business handler và không được ack thành công.
- [ ] Log/metrics không chứa secret, signature hoặc raw payload.
- [ ] Unit và integration tests bao phủ JSON, form, timestamp, secret, proxy và replay.

## 19. Tài liệu tham khảo

- [Slack: Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack: Signing secrets](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack: Events API](https://docs.slack.dev/apis/events-api/)
- [Spring Framework: OncePerRequestFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/OncePerRequestFilter.html)
- [Spring Framework: ContentCachingRequestWrapper](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/util/ContentCachingRequestWrapper.html)
- [Java: Mac](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Mac.html)
- [Java: MessageDigest.isEqual](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html#isEqual(byte%5B%5D,byte%5B%5D))

## 20. Nguyên tắc cần ghi nhớ

Slack signature được tính từ `v0:{timestamp}:{raw_request_body}` bằng HMAC-SHA256 với Signing Secret. Xác minh trên byte sequence nguyên gốc trước khi parse JSON hoặc form; không serialize lại body, không dùng Bot Token thay secret và không so sánh chữ ký bằng phép so sánh thông thường. Kiểm tra timestamp trong cửa sổ 5 phút, đồng bộ clock và dùng constant-time comparison.

Trong Spring, đặt filter trước middleware đọc body, giới hạn kích thước request và dùng wrapper replayable nếu cần chuyển body cho controller sau khi xác minh. Bảo đảm proxy giữ nguyên body và Slack headers. Timestamp freshness chưa thay thế idempotency: sau khi xác minh, deduplicate bằng `event_id` hoặc định danh tương tác phù hợp. Khi mismatch, điều tra body, secret, filter order, proxy và clock; không tắt xác minh để khắc phục tạm thời. Những bước này giúp endpoint Slack HTTP chỉ xử lý request đã được xác thực và giảm lỗi giả do hạ tầng chuyển đổi dữ liệu.
