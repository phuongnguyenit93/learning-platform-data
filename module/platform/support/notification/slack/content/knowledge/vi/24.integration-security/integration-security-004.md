# Kiểm tra timestamp và chống phát lại request đến endpoint HTTP

Slack gửi Events API, slash command và interactive payload tới endpoint HTTP của ứng dụng. Endpoint phải xác minh request thực sự được ký bởi Slack trước khi đọc hoặc xử lý dữ liệu. Việc xác minh gồm hai bước gắn liền nhau: kiểm tra chữ ký HMAC trên đúng request body gốc và kiểm tra timestamp để từ chối request đã quá cũ hoặc nằm quá xa trong tương lai.

Timestamp freshness giúp giới hạn thời gian một request bị đánh cắp có thể được phát lại. Tuy nhiên, một request hợp lệ vẫn có thể bị gửi lại trong cửa sổ thời gian cho phép. Vì vậy, hệ thống Java/Spring còn cần idempotency và lưu inbox bền vững để không thực hiện một hành động nghiệp vụ nhiều lần.

## 1. Rủi ro khi endpoint tin mọi request đến

Một endpoint công khai có thể nhận request từ bất kỳ client nào có thể truy cập mạng. Nếu chỉ parse JSON rồi tin các trường như workspace, user, channel hoặc command, kẻ tấn công có thể giả mạo một sự kiện Slack và kích hoạt logic nghiệp vụ.

Các rủi ro chính:

- **Request giả mạo:** gửi JSON tự tạo để giả danh event từ Slack.
- **Sửa nội dung trên đường truyền:** thay body hoặc timestamp nếu ứng dụng không kiểm tra chữ ký.
- **Phát lại request:** gửi lại một request hợp lệ đã bị ghi lại để kích hoạt hành động lần nữa.
- **Request cũ:** phát lại một chữ ký hợp lệ từ lâu sau khi quyền hoặc trạng thái nghiệp vụ đã thay đổi.
- **Lạm dụng tài nguyên:** gửi body rất lớn, request liên tục hoặc payload khó parse để tiêu tốn CPU và database.

Slack ký request bằng signing secret riêng của app. Ứng dụng phải xác minh chữ ký trước khi parse payload thành object nghiệp vụ, ghi inbox hoặc gọi Web API.

## 2. Hai header dùng để xác minh request

Slack gửi hai HTTP header quan trọng:

| Header | Ý nghĩa |
|---|---|
| **X-Slack-Request-Timestamp** | Unix timestamp tính bằng giây, cho biết thời điểm Slack tạo request |
| **X-Slack-Signature** | Chữ ký HMAC-SHA256 có tiền tố phiên bản, hiện dùng dạng **v0=...** |

Signing secret được hiển thị trong cấu hình ứng dụng Slack. Đây là secret dùng để xác minh chữ ký, không phải bot token **xoxb-**, app-level token **xapp-** hoặc webhook URL.

Ví dụ header minh họa:

~~~http
X-Slack-Request-Timestamp: 1797161400
X-Slack-Signature: v0=0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
Content-Type: application/json
~~~

Giá trị chữ ký trong ví dụ chỉ là chuỗi minh họa, không phải chữ ký hợp lệ. Không ghi signing secret hoặc giá trị chữ ký đầy đủ vào log production.

## 3. Slack tạo signature từ timestamp và raw body

Slack dùng thuật toán HMAC-SHA256. Chuỗi cơ sở được ghép theo đúng thứ tự:

~~~text
v0:{timestamp}:{raw_request_body}
~~~

Trong đó:

- **v0:** là tiền tố phiên bản chữ ký.
- **{timestamp}** là nội dung nguyên văn của header **X-Slack-Request-Timestamp**.
- **{raw_request_body}** là body request đúng như Slack đã gửi.

Ứng dụng tính HMAC-SHA256 của chuỗi cơ sở bằng signing secret, mã hóa digest thành hexadecimal và thêm tiền tố **v0=**. Sau đó so sánh kết quả với header **X-Slack-Signature**.

Không tự chuẩn hóa JSON trước khi tính chữ ký. Hai JSON có cùng ý nghĩa nhưng khác khoảng trắng, thứ tự field, escaping hoặc cách biểu diễn Unicode sẽ tạo ra byte sequence khác nhau và chữ ký không còn khớp.

Ví dụ hai body sau có thể biểu diễn cùng dữ liệu nhưng không có cùng chữ ký:

~~~json
{"type":"event_callback","event_id":"Ev123"}
~~~

~~~json
{
  "type": "event_callback",
  "event_id": "Ev123"
}
~~~

Phải dùng đúng raw body nhận được từ HTTP request, không deserialize rồi serialize lại để kiểm tra.

## 4. Vì sao phải kiểm tra timestamp trong cửa sổ năm phút?

Slack khuyến nghị ứng dụng chỉ chấp nhận request có timestamp nằm trong khoảng năm phút so với thời gian hiện tại của máy chủ. Nếu timestamp quá cũ hoặc quá xa trong tương lai, từ chối request trước khi xử lý.

Quy tắc:

**now - 300 <= requestTimestamp <= now + 300**

Các giá trị đều là Unix time theo giây. Dùng đồng hồ UTC của máy chủ; không so sánh bằng giờ địa phương hoặc timezone của người dùng.

Ví dụ:

| Thời điểm máy chủ | Timestamp Slack | Kết quả |
|---|---:|---|
| 12:00:00 UTC | 11:58:00 UTC | Chấp nhận về mặt freshness |
| 12:00:00 UTC | 11:54:00 UTC | Từ chối vì quá cũ |
| 12:00:00 UTC | 12:04:00 UTC | Chấp nhận về mặt freshness |
| 12:00:00 UTC | 12:06:00 UTC | Từ chối vì quá xa trong tương lai |

Đây chỉ là ví dụ về kiểm tra thời gian. Request còn phải có chữ ký hợp lệ và vượt qua các bước kiểm tra khác.

Không nới cửa sổ lên hàng giờ để xử lý clock drift. Nếu máy chủ lệch thời gian, sửa đồng bộ đồng hồ bằng NTP hoặc dịch vụ time synchronization của hạ tầng. Một cửa sổ quá rộng làm tăng khoảng thời gian request bị đánh cắp có thể được phát lại.

## 5. Kiểm tra chữ ký và timestamp theo đúng thứ tự

Một verifier nên thực hiện các bước sau:

1. Kiểm tra hai header có tồn tại và chỉ có một giá trị hợp lệ.
2. Kiểm tra timestamp là chuỗi số Unix time theo giây, không rỗng và nằm trong giới hạn định dạng.
3. So sánh timestamp với thời gian UTC hiện tại, từ chối request ngoài cửa sổ 300 giây.
4. Kiểm tra signature có đúng định dạng phiên bản **v0=** và digest hexadecimal.
5. Tính HMAC-SHA256 từ signing secret, timestamp và raw body.
6. So sánh chữ ký bằng phép so sánh constant-time.
7. Chỉ sau khi tất cả bước trên thành công mới parse payload và xử lý.

Không trả thông tin chi tiết cho caller biết header nào sai hoặc digest mong đợi là gì. Có thể ghi reason code nội bộ như **MISSING_HEADER**, **INVALID_TIMESTAMP**, **STALE_TIMESTAMP** hoặc **SIGNATURE_MISMATCH**, nhưng không ghi secret, raw body hay chữ ký đầy đủ.

## 6. Ví dụ verifier bằng Java

Ví dụ sau dùng **Mac** để tính HMAC-SHA256 và **MessageDigest.isEqual** để so sánh byte array. Tạo một **Mac** mới cho mỗi lần xác minh vì đối tượng **Mac** có trạng thái và không an toàn khi dùng chung giữa các thread.

~~~java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.time.Clock;
import java.util.HexFormat;
import java.util.regex.Pattern;

public final class SlackRequestVerifier {
    private static final long MAX_CLOCK_SKEW_SECONDS = 300;
    private static final Pattern TIMESTAMP_PATTERN =
        Pattern.compile("[0-9]{1,12}");
    private static final Pattern SIGNATURE_PATTERN =
        Pattern.compile("v0=[0-9a-f]{64}");

    private final byte[] signingSecret;
    private final Clock clock;

    public SlackRequestVerifier(String signingSecret, Clock clock) {
        if (signingSecret == null || signingSecret.isBlank()) {
            throw new IllegalArgumentException("Signing secret is required");
        }
        this.signingSecret = signingSecret.getBytes(StandardCharsets.UTF_8);
        this.clock = clock;
    }

    public boolean isValid(
            String timestampHeader,
            String signatureHeader,
            byte[] rawBody) {

        if (timestampHeader == null
                || signatureHeader == null
                || rawBody == null) {
            return false;
        }

        if (!TIMESTAMP_PATTERN.matcher(timestampHeader).matches()
                || !SIGNATURE_PATTERN.matcher(signatureHeader).matches()) {
            return false;
        }

        final long requestTimestamp;
        try {
            requestTimestamp = Long.parseLong(timestampHeader);
        } catch (NumberFormatException invalidTimestamp) {
            return false;
        }

        long now = clock.instant().getEpochSecond();
        if (requestTimestamp <= 0
                || requestTimestamp < now - MAX_CLOCK_SKEW_SECONDS
                || requestTimestamp > now + MAX_CLOCK_SKEW_SECONDS) {
            return false;
        }

        byte[] expected = calculateSignature(timestampHeader, rawBody);
        byte[] provided = signatureHeader.getBytes(StandardCharsets.US_ASCII);
        return MessageDigest.isEqual(expected, provided);
    }

    private byte[] calculateSignature(String timestamp, byte[] rawBody) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingSecret, "HmacSHA256"));
            mac.update("v0:".getBytes(StandardCharsets.US_ASCII));
            mac.update(timestamp.getBytes(StandardCharsets.US_ASCII));
            mac.update((byte) ':');
            mac.update(rawBody);

            String digest = HexFormat.of().formatHex(mac.doFinal());
            return ("v0=" + digest).getBytes(StandardCharsets.US_ASCII);
        } catch (GeneralSecurityException error) {
            throw new IllegalStateException("Cannot calculate Slack signature", error);
        }
    }
}
~~~

Truyền **Clock** vào constructor giúp kiểm thử thời gian cố định và tránh phụ thuộc vào timezone mặc định của JVM. Trong production, có thể inject **Clock.systemUTC()**. Ví dụ giới hạn timestamp tối đa 12 chữ số để từ chối header bất thường trước khi parse; điều chỉnh giới hạn theo định dạng Unix time mà hệ thống hỗ trợ.

Phương thức trên nhận raw body dưới dạng **byte[]** và đưa trực tiếp các byte đó vào HMAC sau phần prefix. Không decode rồi encode lại body trước khi tính digest. Nếu signing secret thay đổi, cập nhật secret qua secret manager và triển khai theo quy trình xoay vòng credential đã được quản trị.

## 7. Dùng raw body trong Spring MVC

Với endpoint Events API nhận JSON, có thể nhận body dưới dạng **byte[]**, xác minh trước rồi mới dùng Jackson parse:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import com.fasterxml.jackson.databind.ObjectMapper;

@RestController
public class SlackEventsController {
    private static final int MAX_BODY_BYTES = 1024 * 1024;

    private final SlackRequestVerifier verifier;
    private final ObjectMapper objectMapper;
    private final SlackInboxRepository inboxRepository;

    public SlackEventsController(
            SlackRequestVerifier verifier,
            ObjectMapper objectMapper,
            SlackInboxRepository inboxRepository) {
        this.verifier = verifier;
        this.objectMapper = objectMapper;
        this.inboxRepository = inboxRepository;
    }

    @PostMapping(
        path = "/slack/events",
        consumes = "application/json"
    )
    public ResponseEntity<?> receive(
            @RequestHeader(
                name = "X-Slack-Request-Timestamp",
                required = false
            ) String timestamp,
            @RequestHeader(
                name = "X-Slack-Signature",
                required = false
            ) String signature,
            @RequestBody byte[] rawBody) throws Exception {

        if (rawBody.length > MAX_BODY_BYTES) {
            return ResponseEntity.status(HttpStatus.PAYLOAD_TOO_LARGE).build();
        }

        if (!verifier.isValid(timestamp, signature, rawBody)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        SlackEventEnvelope event =
            objectMapper.readValue(rawBody, SlackEventEnvelope.class);

        if (event.isUrlVerification()) {
            return ResponseEntity.ok(
                java.util.Map.of("challenge", event.challenge())
            );
        }

        inboxRepository.persistIfAbsent(event);
        return ResponseEntity.ok().build();
    }
}
~~~

**SlackEventEnvelope** và **SlackInboxRepository** là kiểu dữ liệu/repository do ứng dụng định nghĩa. Đặt giới hạn body ở reverse proxy và servlet container nữa, vì kiểm tra **rawBody.length** trong controller diễn ra sau khi framework đã đọc body. Nếu inbox ghi thất bại, để request trả lỗi server để Slack có thể retry; chỉ trả 2xx sau khi event đã được lưu bền vững.

URL verification challenge cũng phải được xác minh chữ ký trước khi phản hồi challenge. Không tạo endpoint challenge riêng bỏ qua signature check.

## 8. Không đọc hoặc biến đổi body trước khi xác minh

Một lỗi phổ biến trong Spring là một filter hoặc middleware đọc request body trước controller. Servlet input stream thường chỉ đọc được một lần; nếu filter tiêu thụ body, verifier có thể nhận body rỗng hoặc controller không còn dữ liệu để parse.

Các nguyên tắc:

- Đọc body một lần thành byte array có giới hạn kích thước.
- Dùng cùng byte array cho signature verification và parser sau đó.
- Không parse JSON rồi serialize lại để tạo chuỗi HMAC.
- Không chuẩn hóa khoảng trắng, line ending hoặc encoding trước khi xác minh.
- Nếu xác minh trong filter, dùng request wrapper có khả năng replay body cho controller.
- Không để middleware tự động giải nén hoặc biến đổi body trước khi verifier nhận được dữ liệu gốc.

**ContentCachingRequestWrapper** chỉ cache dữ liệu khi downstream đọc stream; nó không tự biến mọi request body thành stream có thể đọc lại tùy ý. Nếu cần đọc body trong filter rồi chuyển tiếp, hãy triển khai wrapper giữ byte array và cung cấp lại **ServletInputStream**/**getInputStream()** cho phần xử lý tiếp theo.

## 9. Xử lý interactive payload và slash command dạng form

Không phải mọi request từ Slack đều có **Content-Type: application/json**. Interactive components và slash commands thường gửi form URL-encoded, trong đó trường **payload** chứa JSON đã được encode. Chữ ký phải được tính trên raw form body nhận được, trước khi decode form hoặc parse JSON bên trong **payload**.

Ví dụ raw body minh họa:

~~~text
payload=%7B%22type%22%3A%22block_actions%22%2C%22user%22%3A...
~~~

Luồng xử lý:

1. Nhận raw form body dưới dạng bytes.
2. Xác minh timestamp và signature trên chính raw body đó.
3. Nếu chữ ký hợp lệ, mới URL-decode các trường form.
4. Lấy trường **payload** và parse JSON theo schema tương ứng.
5. Xác minh user, team, channel và quyền nghiệp vụ.
6. Ack trong deadline của loại request rồi xử lý phần nặng bất đồng bộ.

Không xác minh chữ ký trên chuỗi JSON bên trong **payload**, vì Slack ký toàn bộ HTTP body đã gửi, gồm cả phần **payload=** và percent-encoding.

Nên dùng endpoint hoặc parser riêng cho từng content type để tránh nhầm lẫn giữa Events API JSON và form payload. Dù dùng chung verifier, raw body phải được giữ nguyên từ lúc nhận.

## 10. Freshness không đủ để ngăn mọi replay

Kiểm tra timestamp trong cửa sổ năm phút ngăn một request cũ được phát lại sau khi hết cửa sổ. Nhưng nếu ai đó lấy được một request hợp lệ và gửi lại ngay trong cửa sổ đó, HMAC vẫn hợp lệ. Vì vậy, freshness không thay thế idempotency.

Phân biệt hai lớp:

| Lớp bảo vệ | Chặn điều gì? | Cách thực hiện |
|---|---|---|
| Signature verification | Request giả mạo hoặc body bị sửa | HMAC-SHA256 với signing secret |
| Timestamp freshness | Request ký hợp lệ nhưng quá cũ/quá xa tương lai | Cửa sổ thời gian tối đa ±300 giây |
| Idempotency | Một event hợp lệ được gửi hoặc xử lý nhiều lần | Khóa duy nhất bền vững theo event/action |
| Business authorization | User hợp lệ nhưng không có quyền thực hiện hành động | Kiểm tra quyền theo user, workspace, channel và resource |

Không từ chối mọi request chỉ vì body giống một request trước đó. Hai hành động hợp lệ có thể có nội dung giống nhau; ví dụ người dùng gửi cùng một slash command hai lần có chủ đích. Idempotency key cần phản ánh danh tính của hành động nghiệp vụ, không chỉ so sánh nội dung.

## 11. Dùng event_id và khóa idempotency bền vững

Với Events API event callback, Slack cung cấp **event_id**. Dùng event ID làm khóa chống trùng trong phạm vi app/installation phù hợp và đặt unique constraint trong database.

Ví dụ bảng inbox:

| Trường | Mục đích |
|---|---|
| **id** | Primary key nội bộ |
| **api_app_id** | App nhận event |
| **team_id** | Workspace liên quan nếu có |
| **event_id** | ID sự kiện dùng chống trùng |
| **request_timestamp** | Timestamp header đã xác minh |
| **received_at** | Thời điểm máy chủ nhận |
| **payload_type** | Loại request |
| **status** | RECEIVED, PROCESSING, PROCESSED hoặc FAILED |

Ràng buộc duy nhất có thể dùng **(api_app_id, event_id)** hoặc phạm vi installation phù hợp với mô hình dữ liệu. Khi nhận retry có cùng event ID:

1. Xác minh signature và timestamp như bình thường.
2. Thử insert inbox record.
3. Nếu unique constraint cho biết event đã tồn tại, không enqueue nghiệp vụ lần nữa.
4. Trả 2xx vì event đã được lưu và hệ thống đã nhận trách nhiệm xử lý.

Không dùng **X-Slack-Request-Timestamp** làm khóa duy nhất. Nhiều request hợp lệ có thể đến trong cùng một giây. Không dùng **X-Slack-Signature** làm idempotency key nghiệp vụ chung; chữ ký chỉ xác nhận request, không mô tả ý nghĩa hành động.

## 12. Idempotency cho interactive payload và slash command

Interactive payload không phải lúc nào cũng có **event_id** như Events API event. Hãy xác định khóa theo loại hành động và các định danh ổn định mà payload cung cấp.

Ví dụ các thành phần có thể tham gia khóa:

- **api_app_id** hoặc workspace/team.
- User ID thực hiện hành động.
- **action_id**, **block_id**, **view.id** hoặc callback/action identifier phù hợp.
- Timestamp của action nếu payload cung cấp.
- Business resource ID như ticket, approval hoặc deployment.
- ID của thao tác nội bộ do ứng dụng cấp khi tiếp nhận.

Không ghép mọi trường thành một chuỗi tùy ý rồi cho rằng nó luôn duy nhất. Chọn khóa dựa trên semantics: cùng một lần bấm nút retry phải được xử lý một lần, nhưng người dùng có thể bấm lại một hành động mới sau khi trạng thái đã thay đổi.

Với hành động có tác động như phê duyệt, hoàn tiền hoặc thay đổi quyền, dùng transaction và unique constraint ở tầng nghiệp vụ. Ví dụ, chỉ cho phép một approval decision cho một approval request và một phiên bản trạng thái. Slack request dedupe là lớp bảo vệ đầu vào; database nghiệp vụ vẫn phải bảo vệ invariant cuối cùng.

## 13. Retry của Slack không phải lúc nào cũng là tấn công

Slack có thể retry Events API delivery khi endpoint timeout, mất kết nối hoặc trả HTTP error. Request retry vẫn cần vượt qua signature verification và timestamp freshness. Sau đó, ứng dụng dùng **event_id** để nhận diện cùng một sự kiện đã được lưu trước đó.

Các header retry thường gặp:

| Header | Ý nghĩa |
|---|---|
| **x-slack-retry-num** | Số thứ tự lần retry |
| **x-slack-retry-reason** | Lý do Slack gửi lại |

Đây là metadata hỗ trợ chẩn đoán. Không dùng header retry thay cho HMAC signature hoặc làm bằng chứng duy nhất để cho phép/bỏ qua request. Signature xác minh body và timestamp; idempotency xác định event đã được nhận hay chưa.

Nếu event đã được lưu bền vững ở lần đầu, lần retry tiếp theo có thể nhận 2xx ngay sau khi xác minh và phát hiện duplicate. Nếu lần đầu chưa commit inbox, lần retry cần có thể insert và xử lý event bình thường.

## 14. Không để lỗi database tạo ra mất event

Trả 2xx trước khi ghi event bền vững có thể làm mất event nếu process dừng sau acknowledgement. Ngược lại, nếu database đang lỗi, trả 2xx chỉ để Slack ngừng retry sẽ làm hệ thống mất khả năng phục hồi tự nhiên.

Luồng HTTP phù hợp:

~~~mermaid
flowchart TD
    A["Nhận HTTP request"] --> B["Giới hạn body và đọc raw bytes"]
    B --> C["Kiểm tra timestamp"]
    C --> D{"Trong cửa sổ 5 phút?"}
    D -->|Không| X["Từ chối 401"]
    D -->|Có| E["Tính và so sánh HMAC"]
    E --> F{"Signature hợp lệ?"}
    F -->|Không| X
    F -->|Có| G["Parse payload"]
    G --> H["Insert durable inbox theo idempotency key"]
    H --> I{"Đã commit hoặc event đã tồn tại?"}
    I -->|Có| J["Trả 2xx trong deadline"]
    I -->|Không, lỗi store| K["Trả lỗi server để Slack retry"]
    J --> L["Worker xử lý bất đồng bộ"]
~~~

Khi database lỗi, response server error cho phép delivery được thử lại theo chính sách Slack. Cần giới hạn retry nội bộ, theo dõi backlog và có cảnh báo nếu endpoint không thể ghi inbox trong thời gian dài.

## 15. Đồng bộ đồng hồ và cấu hình máy chủ

Timestamp freshness phụ thuộc vào đồng hồ của máy nhận. Nếu một pod chạy nhanh hoặc chậm vài phút, request hợp lệ có thể bị từ chối.

Các biện pháp:

- Đồng bộ thời gian trên node/container host bằng NTP hoặc time service của nền tảng.
- Dùng UTC và Unix epoch seconds để so sánh.
- Theo dõi clock offset giữa các node.
- Dùng **Clock** được inject để unit test các trường hợp boundary.
- Không tự cộng thêm nhiều phút vào cửa sổ freshness để che lỗi đồng hồ.
- Đặt cảnh báo nếu tỷ lệ **STALE_TIMESTAMP** tăng đột ngột trên một instance.

Kiểm thử cả hai biên: timestamp đúng bằng **now - 300** và **now + 300** được chấp nhận theo chính sách inclusive; giá trị nhỏ hơn hoặc lớn hơn một giây bị từ chối. Nếu triển khai quy tắc strict khác, ghi rõ và giữ nhất quán giữa các instance.

## 16. Reverse proxy, gateway và middleware

Trong production, request có thể đi qua load balancer, WAF, ingress controller hoặc API gateway trước khi tới Spring. Các lớp này phải giữ nguyên request body và hai header Slack dùng để xác minh.

Kiểm tra:

- Proxy không parse rồi serialize lại JSON.
- Không thay đổi line ending, whitespace hoặc character encoding của body.
- Không xóa hoặc ghi đè **X-Slack-Request-Timestamp** và **X-Slack-Signature**.
- Không chấp nhận nhiều giá trị header signature/timestamp mơ hồ.
- Body size limit được cấu hình nhất quán ở proxy và ứng dụng.
- TLS được bật trên endpoint công khai.
- Chỉ tin **X-Forwarded-*** từ proxy đã được cấu hình tin cậy.

IP allowlist có thể là lớp giảm bề mặt tấn công nếu hạ tầng hỗ trợ, nhưng không thay thế HMAC signature. IP nguồn có thể thay đổi và một request đến từ mạng được cho phép vẫn cần xác minh chữ ký.

## 17. Tích hợp với Spring Security

Endpoint Slack thường không dùng cookie session của người dùng trình duyệt. Nếu CSRF protection của Spring Security chặn POST request, có thể miễn trừ đúng đường dẫn webhook sau khi đã xác minh signature bằng Slack signing secret.

Không tắt CSRF toàn ứng dụng chỉ để endpoint Slack hoạt động. Giữ CSRF cho các form/session browser thông thường và cấu hình matcher hẹp cho endpoint Slack. Xác minh HMAC phải chạy trước khi controller xử lý payload; CSRF exemption không thay thế request signature verification.

Nếu dùng filter để xác minh, bảo đảm filter không đọc mất body trước controller. Có thể đặt verifier trong controller nhận raw bytes hoặc xây wrapper có khả năng đọc lại. Chọn một nơi xác minh duy nhất để tránh logic trùng và khác biệt giữa các endpoint.

## 18. Bảo vệ signing secret và thông tin chẩn đoán

Signing secret có thể tạo chữ ký hợp lệ cho request giả mạo nếu bị lộ. Quản lý secret như credential production:

- Lưu trong secret manager hoặc cơ chế quản lý secret của nền tảng.
- Không commit vào Git, file cấu hình mẫu, container image hoặc CI log.
- Chỉ cấp quyền đọc cho service account cần xác minh request.
- Không đưa secret vào exception message, trace, metric label hoặc debug endpoint.
- Xoay vòng theo quy trình quản trị app và cập nhật các instance đồng bộ.
- Không cho phép caller chọn signing secret theo workspace bằng giá trị tự do từ request.

Với ứng dụng nhiều Slack app, chọn verifier bằng route/host mapping đã cấu hình ở server, hoặc thử một tập secret nhỏ được allowlist rồi xác nhận app ID sau khi chữ ký hợp lệ. Không lấy **api_app_id** từ body chưa xác minh để truy cập một secret tùy ý. Sau khi xác minh thành công, kiểm tra app ID trong payload có khớp với app được cấu hình cho endpoint hay không.

Log nên ghi reason code, instance ID, endpoint, content length, app/installation đã xác định sau xác minh, và event ID đã làm sạch. Không ghi raw body, signing secret hoặc signature đầy đủ. Với request không xác minh được, chỉ ghi metadata tối thiểu vì body và header đều do bên gửi kiểm soát.

## 19. Kiểm thử verifier với Clock cố định

Verifier cần unit test độc lập với Slack thật. Dùng một signing secret test và tự tạo signature theo cùng thuật toán để kiểm tra:

1. Signature đúng và timestamp hiện tại được chấp nhận.
2. Sửa một byte trong body làm signature thất bại.
3. Sửa timestamp nhưng giữ signature cũ làm signature thất bại hoặc freshness check từ chối.
4. Timestamp cũ hơn 300 giây bị từ chối.
5. Timestamp tương lai xa hơn 300 giây bị từ chối.
6. Timestamp ở đúng biên ±300 giây tuân thủ chính sách đã định.
7. Header thiếu, rỗng, sai version hoặc sai độ dài bị từ chối.
8. Body rỗng được xác minh theo signature của body rỗng; parser mới quyết định payload có hợp lệ hay không.
9. Hai request cùng giây nhưng body khác nhau không dùng chung timestamp làm idempotency key.
10. Request retry có cùng event ID không tạo business work lần thứ hai.
11. Database insert lỗi không trả 2xx giả.
12. Endpoint không parse JSON trước khi verifier chạy.
13. Request vượt body size limit bị từ chối.
14. Signature mismatch không làm lộ signing secret hoặc digest mong đợi trong log.

Ví dụ tạo signature trong test:

~~~java
static String signForTest(
        String secret,
        String timestamp,
        byte[] rawBody) throws Exception {

    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(
        secret.getBytes(StandardCharsets.UTF_8),
        "HmacSHA256"
    ));
    mac.update("v0:".getBytes(StandardCharsets.US_ASCII));
    mac.update(timestamp.getBytes(StandardCharsets.US_ASCII));
    mac.update((byte) ':');
    mac.update(rawBody);
    return "v0=" + HexFormat.of().formatHex(mac.doFinal());
}
~~~

Test phải dùng raw bytes giống hệt bytes đưa vào verifier. Không tạo signature từ JSON object rồi serialize bằng một cấu hình khác với body gửi vào controller.

## 20. Các lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ kiểm tra signature, không kiểm tra timestamp | Request đã ký bị phát lại trong thời gian dài | Áp dụng cửa sổ freshness ±300 giây |
| Chỉ kiểm tra timestamp, không HMAC | Kẻ tấn công có thể tự tạo body và timestamp | Xác minh HMAC bằng signing secret |
| Parse rồi serialize JSON trước khi HMAC | Signature không khớp hoặc verifier kiểm tra sai dữ liệu | HMAC trên raw body |
| So sánh chuỗi bằng equals | Không có bảo đảm constant-time | Dùng **MessageDigest.isEqual** trên byte array |
| Dùng bot token thay signing secret | Không thể xác minh chữ ký Slack | Dùng signing secret của đúng app |
| Dùng giờ local hoặc đồng hồ lệch | Request hợp lệ bị từ chối hoặc request cũ được chấp nhận | UTC, NTP và **Clock** |
| Ack trước khi lưu inbox | Event có thể mất khi process dừng | Commit durable inbox rồi mới 2xx |
| Dùng timestamp làm idempotency key | Nhiều event cùng giây bị coi là một | Dùng event ID hoặc business action key |
| Tin header retry thay cho signature | Request giả mạo có thể khai báo là retry | Xác minh HMAC trước, dùng retry header chỉ để chẩn đoán |
| Log raw body hoặc secret | Rò rỉ dữ liệu và credential | Log reason code và metadata tối thiểu |

## 21. Checklist bảo vệ HTTP endpoint

- [ ] Đọc đúng **X-Slack-Request-Timestamp** và **X-Slack-Signature**.
- [ ] Dùng signing secret của đúng Slack app.
- [ ] Tính HMAC-SHA256 trên **v0:{timestamp}:{raw_body}**.
- [ ] Giữ raw body nguyên vẹn từ HTTP request.
- [ ] So sánh signature bằng constant-time comparison.
- [ ] Từ chối timestamp ngoài cửa sổ ±300 giây.
- [ ] Đồng bộ đồng hồ máy chủ bằng NTP/time service.
- [ ] Chỉ parse payload sau khi signature và timestamp hợp lệ.
- [ ] Xác minh cả JSON Events API lẫn raw form body của interactive/command endpoint.
- [ ] Dùng event ID hoặc business idempotency key để chống xử lý lặp.
- [ ] Lưu durable inbox trước khi trả 2xx.
- [ ] Giữ body size limit ở proxy và ứng dụng.
- [ ] Giữ nguyên body/header qua gateway và middleware.
- [ ] Không tắt CSRF toàn cục; chỉ cấu hình ngoại lệ hẹp nếu cần.
- [ ] Không log signing secret, signature đầy đủ hoặc raw payload.
- [ ] Đã test signature sai, timestamp cũ/tương lai, retry và database failure.

Endpoint HTTP an toàn cần xác minh cả danh tính request lẫn thời điểm request được tạo. HMAC chứng minh body khớp với signing secret, timestamp giới hạn tuổi của request, còn idempotency ngăn cùng một sự kiện hợp lệ tạo ra nhiều tác động nghiệp vụ. Hãy thực hiện ba lớp này trước khi đưa Events API hoặc interactive payload vào xử lý Java/Spring.

## Tài liệu tham khảo

- [Slack: Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack: The Events API](https://docs.slack.dev/apis/events-api/)
- [Slack: Interactivity](https://docs.slack.dev/interactivity/handling-user-interaction/)
- [Java Mac API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Mac.html)
- [Java MessageDigest API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/MessageDigest.html)
