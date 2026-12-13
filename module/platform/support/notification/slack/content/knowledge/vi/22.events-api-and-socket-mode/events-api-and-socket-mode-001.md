# Nhận sự kiện để hỗ trợ phản hồi, theo dõi tương tác hoặc vòng đời thông báo

## 1. Vai trò của Events API trong hệ thống thông báo

Slack Web API và Incoming Webhooks giúp ứng dụng **gửi** thông báo. Events API và Socket Mode giúp ứng dụng **nhận** những sự kiện xảy ra trong Slack để phản hồi hoặc cập nhật trạng thái nghiệp vụ.

Với `SUPPORT_NOTIFICATION_SLACK`, các sự kiện có thể hỗ trợ những luồng như:

- Nhận reply của người vận hành trong thread của một incident.
- Theo dõi reaction được dùng làm tín hiệu xác nhận hoặc phân công.
- Phát hiện một message đã được chỉnh sửa hoặc xóa nếu nghiệp vụ cần đồng bộ.
- Thu thập `channel` và `ts` của message xuất hiện sau khi một scheduled message được đăng.
- Phản hồi khi ứng dụng được mention trong channel.
- Cập nhật vòng đời notification khi người dùng thực hiện một tương tác đã được thiết kế.

Events API là cơ chế nhận event từ Slack. Nó không thay thế `chat.postMessage`, `chat.scheduleMessage` hoặc Incoming Webhooks để gửi nội dung. Một ứng dụng thường dùng cả hai chiều: nhận event, xử lý nghiệp vụ rồi gọi Web API để phản hồi.

## 2. Phân biệt Events API, Socket Mode và Interactivity

Slack có nhiều loại payload đi vào ứng dụng. Cần chọn đúng cơ chế theo loại tương tác:

| Cơ chế | Dữ liệu nhận | Kết nối | Dùng khi |
|---|---|---|---|
| Events API qua HTTP | Event callback và URL verification | Slack gửi HTTP POST đến Request URL công khai | Ứng dụng có endpoint HTTPS nhận request từ Slack |
| Socket Mode | Event envelope và một số payload tương tác | Ứng dụng mở WebSocket outbound đến Slack | Môi trường không thể mở public Request URL hoặc muốn nhận payload qua WebSocket |
| Interactivity Request URL | Button click, menu selection, dialog/modal submission và payload tương tác | Slack gửi request tương tác đến endpoint đã cấu hình; Socket Mode cũng có thể nhận interactive payload | Ứng dụng cần xử lý thao tác từ Block Kit hoặc slash command |

Events API và Socket Mode là hai cách nhận dữ liệu từ Slack. Socket Mode chuyển việc nhận event qua WebSocket, không biến event thành một loại API gửi message khác. Interactivity có payload và deadline phản hồi riêng; nếu dùng Socket Mode, payload tương tác được chuyển qua envelope và cũng cần được acknowledge đúng hạn.

Không nên coi một lần người dùng nhấn Button là `message` event. Button click là interactive payload; message event thường phản ánh nội dung hoặc thay đổi trong conversation.

## 3. Chọn event subscription theo nghiệp vụ

Ứng dụng chỉ nhận những event đã đăng ký và có quyền phù hợp. Hãy bắt đầu từ câu hỏi nghiệp vụ, sau đó chọn event type và OAuth scope tối thiểu.

| Nhu cầu | Event type thường dùng | Ý nghĩa |
|---|---|---|
| Người dùng mention ứng dụng | `app_mention` | Ứng dụng được nhắc đến trong conversation mà nó có quyền truy cập |
| Theo dõi message ở public channel | `message.channels` | Nhận message event trong public channel phù hợp với quyền của app |
| Theo dõi message ở private channel | `message.groups` | Nhận message event trong private channel mà app có quyền truy cập |
| Theo dõi DM | `message.im` | Nhận message event trong direct message phù hợp |
| Theo dõi reaction | `reaction_added`, `reaction_removed` | Nhận biết reaction được thêm hoặc gỡ |
| Theo dõi thành viên vào channel | `member_joined_channel` | Cập nhật ngữ cảnh membership nếu ứng dụng cần |

Danh sách trên chỉ là ví dụ. Tên event và scope cần được đối chiếu với loại conversation, loại token và phiên bản Slack app. Không đăng ký mọi event chỉ vì có thể; mỗi subscription làm tăng lưu lượng, phạm vi dữ liệu ứng dụng nhận và trách nhiệm bảo vệ dữ liệu.

## 4. Cấu hình Event Subscriptions trong Slack App

Quy trình cấu hình tổng quát:

1. Mở cấu hình Slack app và bật **Event Subscriptions**.
2. Chọn Request URL nếu nhận event qua HTTP; Slack sẽ gửi yêu cầu xác minh URL.
3. Khai báo Bot Events hoặc User Events phù hợp với nghiệp vụ.
4. Thêm OAuth scope tương ứng vào bot hoặc user token.
5. Cài đặt lại app vào workspace nếu thay đổi scope yêu cầu reinstallation.
6. Mời bot vào channel cần theo dõi nếu event yêu cầu app có mặt trong conversation.
7. Gửi thử event từ workspace phát triển và xác minh app nhận đúng payload.

Một số scope thường gặp gồm `app_mentions:read`, `channels:history`, `groups:history`, `im:history` và `reactions:read`. Đây là các ví dụ để định hướng; hãy kiểm tra bảng event subscription của Slack để xác nhận scope chính xác cho event và installation của mình.

Bot token và app-level token có vai trò khác nhau. Bot token thường được dùng để gọi Web API như `chat.postMessage`; app-level token được dùng để thiết lập Socket Mode connection khi có scope `connections:write`.

## 5. Cấu trúc event callback

Khi Slack gửi một event qua HTTP, body thường là một envelope có `type = event_callback`. Ví dụ rút gọn:

```json
{
  "type": "event_callback",
  "team_id": "T012ABCDEF",
  "api_app_id": "A012ABCDEF",
  "event_id": "Ev0123456789",
  "event_time": 1797156000,
  "event": {
    "type": "message",
    "user": "U012ABCDEF",
    "channel": "C012ABCDEF",
    "text": "Đã kiểm tra và xác nhận lỗi đã hết.",
    "ts": "1797156000.000200",
    "thread_ts": "1797150000.000100"
  }
}
```

Các trường đáng chú ý:

| Trường | Ý nghĩa |
|---|---|
| `type` | Loại envelope, thường là `event_callback` |
| `team_id` | Workspace phát sinh event |
| `api_app_id` | Slack app nhận event |
| `event_id` | ID duy nhất của event để deduplicate |
| `event_time` | Thời điểm Slack phát event, Unix seconds |
| `event` | Nội dung event cụ thể; schema thay đổi theo event type |
| `event_context` | Ngữ cảnh authorization/event có thể xuất hiện trong envelope |
| `authorizations` | Thông tin authorization liên quan đến app và conversation |

Không phải event nào cũng có `user`, `channel`, `text` hoặc `thread_ts`. Ví dụ `reaction_added` có cấu trúc item và reaction; `app_mention` có các trường message. Hãy parse theo event type và dùng model phù hợp thay vì giả định mọi event đều là message.

`event_id` khác `event.ts`. `event_id` định danh lần phát event ở tầng Events API; `ts` định danh message Slack nếu event có tham chiếu message. Hai trường phục vụ hai mục đích riêng.

## 6. URL verification và `challenge`

Khi lần đầu cấu hình Request URL, Slack gửi một request có `type = url_verification` và trường `challenge`. Endpoint phải trả lại giá trị challenge theo định dạng Slack yêu cầu để chứng minh ứng dụng kiểm soát URL đó.

Ví dụ request:

```json
{
  "type": "url_verification",
  "challenge": "sample-verification-value"
}
```

Ví dụ response:

```json
{
  "challenge": "sample-verification-value"
}
```

URL verification cũng phải được xác minh chữ ký request như các request Slack khác. Không bỏ qua kiểm tra signature chỉ vì payload là `url_verification`. Sau khi challenge hợp lệ, Slack có thể đánh dấu Request URL đã xác minh và bắt đầu gửi event callback.

## 7. Xác minh chữ ký Slack trước khi xử lý body

Với Events API qua HTTP, Slack ký request bằng signing secret của app. Ứng dụng cần kiểm tra hai header:

- `X-Slack-Request-Timestamp`
- `X-Slack-Signature`

Chữ ký được tính bằng HMAC SHA-256 trên chuỗi cơ sở:

```text
v0:{timestamp}:{raw_request_body}
```

Trong đó `raw_request_body` phải là đúng byte body Slack đã gửi. Không parse JSON rồi serialize lại trước khi tính chữ ký, vì thứ tự field, khoảng trắng và cách escape có thể khác body gốc.

Quy trình xác minh:

1. Đọc timestamp và signature từ header.
2. Từ chối timestamp không hợp lệ hoặc quá cũ/quá xa so với đồng hồ hiện tại; cửa sổ thường dùng là 5 phút.
3. Tạo chuỗi `v0:timestamp:raw_body`.
4. Tính HMAC SHA-256 bằng signing secret.
5. Ghép prefix `v0=` với digest hex.
6. So sánh chữ ký mong đợi và chữ ký nhận được bằng phép so sánh constant-time.
7. Chỉ sau khi chữ ký hợp lệ mới parse JSON và xử lý payload.

Ví dụ verifier bằng Java 17:

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.HexFormat;

public final class SlackSignatureVerifier {
    private final byte[] signingSecret;

    public SlackSignatureVerifier(String signingSecret) {
        this.signingSecret = signingSecret.getBytes(StandardCharsets.UTF_8);
    }

    public boolean isValid(String timestampHeader,
                           String signatureHeader,
                           byte[] rawBody) {
        if (timestampHeader == null || signatureHeader == null || rawBody == null) {
            return false;
        }

        final long requestTimestamp;
        try {
            requestTimestamp = Long.parseLong(timestampHeader);
        } catch (NumberFormatException invalidTimestamp) {
            return false;
        }

        long now = Instant.now().getEpochSecond();
        if (requestTimestamp < now - 300 || requestTimestamp > now + 300) {
            return false;
        }

        try {
            byte[] prefix = ("v0:" + timestampHeader + ":")
                .getBytes(StandardCharsets.US_ASCII);
            byte[] signedContent = new byte[prefix.length + rawBody.length];
            System.arraycopy(prefix, 0, signedContent, 0, prefix.length);
            System.arraycopy(rawBody, 0, signedContent, prefix.length, rawBody.length);

            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingSecret, "HmacSHA256"));
            String expected = "v0=" + HexFormat.of().formatHex(
                mac.doFinal(signedContent)
            );

            return MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.US_ASCII),
                signatureHeader.getBytes(StandardCharsets.US_ASCII)
            );
        } catch (Exception cryptoFailure) {
            throw new IllegalStateException("Unable to verify Slack signature", cryptoFailure);
        }
    }
}
```

Ví dụ dùng Java 17 vì có `HexFormat`. Nếu dự án dùng Java thấp hơn, thay bằng cách chuyển byte array sang chuỗi hex tương ứng. Trong production, giữ signing secret trong secret manager, không ghi secret hoặc raw body nhạy cảm vào log. Tạo `Mac` mới cho mỗi request vì đối tượng `Mac` có trạng thái và không nên dùng chung giữa nhiều thread.

## 8. Vì sao cần timestamp freshness và constant-time comparison?

Chỉ kiểm tra HMAC là chưa đủ nếu request cũ có thể bị phát lại. Kẻ tấn công có thể lấy một request hợp lệ rồi gửi lại nguyên vẹn nếu ứng dụng không giới hạn tuổi của request. Kiểm tra timestamp trong cửa sổ ngắn giúp giảm replay risk.

So sánh chữ ký bằng `MessageDigest.isEqual` giúp tránh phép so sánh chuỗi thông thường có thể dừng ngay ở byte khác đầu tiên. Đây là cách phù hợp hơn cho dữ liệu xác thực.

Timestamp freshness không thay thế deduplication. Một event hợp lệ có thể được Slack retry trong khoảng thời gian gần nhau; ứng dụng vẫn cần dùng `event_id` để tránh xử lý nghiệp vụ nhiều lần.

Không dùng header `token` cũ trong payload làm cơ chế xác thực thay cho signing secret. Hãy dùng request signature theo hướng dẫn Slack hiện hành.

## 9. Nhận event bằng Spring Boot HTTP endpoint

Endpoint cần nhận raw body để xác minh chữ ký trước khi parse. Ví dụ cấu trúc controller:

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

import java.io.IOException;
import java.util.Map;

@RestController
public class SlackEventsController {
    private final SlackSignatureVerifier verifier;
    private final ObjectMapper objectMapper;
    private final SlackEventInbox inbox;

    public SlackEventsController(
            SlackSignatureVerifier verifier,
            ObjectMapper objectMapper,
            SlackEventInbox inbox) {
        this.verifier = verifier;
        this.objectMapper = objectMapper;
        this.inbox = inbox;
    }

    @PostMapping(path = "/slack/events", consumes = "application/json")
    public ResponseEntity<?> receive(
            @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
            @RequestHeader("X-Slack-Signature") String signature,
            @RequestBody byte[] rawBody) throws IOException {

        if (!verifier.isValid(timestamp, signature, rawBody)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        JsonNode envelope = objectMapper.readTree(rawBody);
        String type = envelope.path("type").asText();

        if ("url_verification".equals(type)) {
            return ResponseEntity.ok(Map.of(
                "challenge", envelope.path("challenge").asText()
            ));
        }

        if ("event_callback".equals(type)) {
            String eventId = envelope.path("event_id").asText(null);
            if (eventId == null || eventId.isBlank()) {
                return ResponseEntity.badRequest().build();
            }

            // Ghi inbox bền vững trước khi ACK; event_id có unique constraint.
            inbox.acceptIfAbsent(eventId, rawBody);
            return ResponseEntity.ok().build();
        }

        // Payload hợp lệ nhưng không được ứng dụng hỗ trợ: ghi nhận và ACK,
        // tránh yêu cầu Slack retry một loại event mà ứng dụng không xử lý.
        return ResponseEntity.ok().build();
    }
}
```

`SlackEventInbox` là abstraction do ứng dụng xây dựng. `acceptIfAbsent` cần ghi event vào database hoặc durable broker và có unique constraint trên `event_id`. Nếu lưu trữ bền vững thất bại, hãy trả lỗi server để Slack có thể retry thay vì trả 200 rồi làm mất event.

Trong ví dụ, body được đọc thành `byte[]`; verifier dùng chính nội dung đó để tính chữ ký. Không dùng một filter hoặc middleware đã parse và serialize lại JSON trước khi verifier nhận body. Cần cấu hình giới hạn kích thước request và timeout phù hợp cho endpoint.

## 10. Acknowledge trong 3 giây

Slack yêu cầu endpoint Events API phản hồi trong khoảng 3 giây. Nếu xử lý nghiệp vụ lâu hơn, request có thể timeout và Slack sẽ retry event.

Không nên thực hiện trực tiếp trong request thread các tác vụ như:

- Gọi nhiều API nội bộ chậm.
- Chạy truy vấn phân tích lớn.
- Tạo báo cáo hoặc xử lý file.
- Gọi Slack Web API rồi chờ response.
- Chạy quy trình điều tra incident nhiều bước.

Thay vào đó, endpoint nên xác minh chữ ký, ghi event vào inbox bền vững, sau đó trả HTTP 200 ngay khi dữ liệu đã được chấp nhận an toàn. Worker nền đọc inbox và xử lý nghiệp vụ.

```mermaid
sequenceDiagram
    participant Slack
    participant API as Spring event endpoint
    participant DB as Durable inbox
    participant Worker
    Slack->>API: POST event callback
    API->>API: Verify signature and timestamp
    API->>DB: Insert event_id if absent
    DB-->>API: Commit
    API-->>Slack: HTTP 200 ACK
    Worker->>DB: Claim pending event
    Worker->>Worker: Process business logic
    Worker->>Slack: Call Web API if response is needed
```

ACK sau khi lưu bền vững giúp tránh hai rủi ro: xử lý lâu làm Slack retry và ACK trước khi lưu khiến event bị mất nếu process chết. Nếu dùng broker, chỉ ACK sau khi publish đã được broker xác nhận durable theo cấu hình của broker.

## 11. Slack retry và xử lý event trùng

Nếu Slack không nhận được phản hồi thành công trong thời hạn, endpoint có thể nhận lại cùng event. Slack cung cấp các header retry như:

- `X-Slack-Retry-Num`: số thứ tự lần retry.
- `X-Slack-Retry-Reason`: lý do retry, ví dụ timeout hoặc HTTP error.

Slack có thể retry tối đa ba lần sau lần gửi đầu khi endpoint timeout hoặc trả response không thành công. Các lần retry theo lịch tăng dần, thường là ngay lập tức, sau khoảng một phút và sau khoảng năm phút. Không nên phụ thuộc vào retry của Slack như một hàng đợi bền vững duy nhất; hãy xác minh chính sách hiện hành trong tài liệu và tự bảo đảm khả năng phục hồi ở tầng ứng dụng.

Event callback có `event_id` duy nhất. Dùng nó làm khóa dedup:

```sql
CREATE TABLE slack_event_inbox (
    event_id       VARCHAR(120) PRIMARY KEY,
    team_id        VARCHAR(80),
    api_app_id     VARCHAR(80),
    event_type     VARCHAR(120),
    payload        JSONB NOT NULL,
    received_at    TIMESTAMPTZ NOT NULL,
    processed_at   TIMESTAMPTZ,
    status         VARCHAR(24) NOT NULL
);
```

Khi Slack retry cùng event, `INSERT ... ON CONFLICT DO NOTHING` hoặc cơ chế tương đương ngăn tạo inbox row thứ hai. Endpoint vẫn trả 200 cho event đã được ghi trước đó vì delivery đó đã được tiếp nhận.

Không dùng `ts` làm khóa dedup cho mọi event: nhiều event khác nhau có thể cùng tham chiếu một message, chẳng hạn reaction added và message changed. `event_id` là khóa của event delivery; `channel` và `ts` là tham chiếu đến đối tượng Slack.

## 12. Tách tiếp nhận event khỏi xử lý nghiệp vụ

Một kiến trúc inbox/worker có thể dùng các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| `RECEIVED` | Event đã được ghi bền vững |
| `PROCESSING` | Worker đã claim event |
| `PROCESSED` | Nghiệp vụ đã hoàn tất |
| `RETRY_WAIT` | Xử lý nghiệp vụ thất bại tạm thời và chờ thử lại |
| `FAILED` | Event không thể xử lý tự động hoặc hết số lần thử |

Việc Slack đã nhận HTTP 200 chỉ có nghĩa endpoint đã nhận trách nhiệm xử lý event. Nó không có nghĩa business action đã hoàn tất. Theo dõi trạng thái inbox riêng giúp phân biệt delivery từ Slack với tiến độ xử lý nội bộ.

Worker cần có lease hoặc cơ chế claim nguyên tử để nhiều replica không xử lý cùng một inbox row đồng thời. Nếu worker chết giữa chừng, lease hết hạn cho phép worker khác tiếp quản. Logic nghiệp vụ vẫn phải idempotent vì process có thể đã thực hiện một phần side effect trước khi chết.

## 13. Thứ tự event và xử lý message/thread

Không nên giả định mọi event đến đúng thứ tự mà người dùng thực hiện thao tác. Network, retry và nhiều worker có thể khiến event đến hoặc được xử lý không theo thứ tự ban đầu.

Với message event:

- `channel` xác định conversation.
- `ts` xác định message cụ thể.
- `thread_ts` xác định message gốc của thread nếu event là reply.
- `event_id` xác định event callback.
- `event_time` hoặc timestamp event hỗ trợ phân tích thời điểm phát sinh, nhưng không thay thế cơ chế versioning của nghiệp vụ.

Ví dụ, reply trong thread của một incident có `thread_ts` trỏ về message gốc. Khi lưu reply, giữ cả `ts` của reply và `thread_ts` của root. Không gán `thread_ts` bằng timestamp của reply gần nhất nếu muốn tiếp tục cùng thread.

Nếu event cập nhật trạng thái một entity, hãy dùng version hoặc sequence number của hệ thống nghiệp vụ nếu có. Không chỉ dựa vào thời gian nhận event ở worker để quyết định event nào mới hơn.

## 14. Theo dõi reply và phản hồi của người vận hành

Một notification có thể được liên kết với incident hoặc task nội bộ bằng bảng mapping:

| Trường | Vai trò |
|---|---|
| `notification_id` | ID thông báo nội bộ |
| `workspace_id` | Slack workspace |
| `channel_id` | Channel chứa message gốc |
| `root_ts` | `ts` của message gốc |
| `incident_id` | Incident nghiệp vụ liên quan |
| `last_event_id` | Event gần nhất đã xử lý nếu cần đối chiếu |

Khi nhận `message` event, worker kiểm tra `channel` và `thread_ts`. Nếu `thread_ts` trùng `root_ts` của notification đã biết, ứng dụng có thể liên kết reply với incident tương ứng.

Không coi mọi message trong channel là phản hồi cho notification. Cần kiểm tra thread context và quyền người gửi. Nếu reply ở cấp channel không có `thread_ts`, chỉ xử lý như phản hồi liên quan khi có quy tắc nghiệp vụ rõ ràng.

Một message event có thể là message mới, message được chỉnh sửa hoặc subtype khác. Hãy kiểm tra `subtype` và các trường đi kèm trước khi diễn giải là reply mới.

## 15. Dùng reaction làm tín hiệu tương tác

`reaction_added` và `reaction_removed` có thể hỗ trợ workflow xác nhận. Ví dụ, nhóm có thể thống nhất reaction `white_check_mark` để đánh dấu một cảnh báo đã được một người nhận xử lý, hoặc reaction `eyes` để thể hiện đang theo dõi.

Khi nhận reaction event, kiểm tra:

- `user` đã thêm/gỡ reaction.
- `reaction` là emoji nào.
- `item.type` là message hay đối tượng khác.
- `item.channel` và `item.ts` xác định message liên quan.
- Message có thuộc notification hoặc incident mà ứng dụng quản lý không.

Không xem reaction là bằng chứng người dùng đã đọc message. Reaction chỉ là hành động rõ ràng của người dùng. Nếu nghiệp vụ cần acknowledgement, hãy định nghĩa ý nghĩa từng reaction, người có quyền xác nhận và cách xử lý khi reaction bị gỡ.

Một người có thể thêm rồi gỡ reaction; Slack có thể gửi hai event tương ứng. Hãy lưu lịch sử thay đổi thay vì chỉ cập nhật một cờ boolean nếu cần audit. Deduplicate từng event bằng `event_id`.

## 16. Tránh vòng lặp event khi bot phản hồi chính nó

Nếu ứng dụng nhận message event rồi tự gửi reply, message do bot tạo có thể tạo thêm event theo subscription. Nếu không lọc, ứng dụng có thể tự kích hoạt liên tục.

Một số biện pháp:

- Bỏ qua message do chính app/bot tạo nếu workflow không cần xử lý chúng.
- Kiểm tra `bot_id`, `app_id`, `user` và `subtype` theo payload thực tế.
- Không dùng một điều kiện quá rộng như bỏ mọi message có `subtype`; có thể làm mất các event nghiệp vụ cần thiết.
- Đặt idempotency key cho side effect do event kích hoạt.
- Giới hạn số lần phản hồi tự động cho một notification hoặc thread.
- Dùng metadata nội bộ ở database để đánh dấu message do sender của ứng dụng tạo; không dựa vào text so khớp đơn thuần.

Ví dụ logic:

```java
public boolean shouldProcessMessage(JsonNode event, String ownBotId, String ownAppId) {
    String botId = event.path("bot_id").asText("");
    String appId = event.path("app_id").asText("");

    if (!ownBotId.isBlank() && ownBotId.equals(botId)) {
        return false;
    }
    if (!ownAppId.isBlank() && ownAppId.equals(appId)) {
        return false;
    }

    return true;
}
```

Đây là một lớp lọc minh họa. Trong hệ thống thật, hãy xét loại event và nghiệp vụ trước khi bỏ qua. Có trường hợp cần xử lý message do bot khác tạo, hoặc theo dõi phản hồi của một workflow tự động khác.

## 17. Socket Mode là gì?

Socket Mode cho phép ứng dụng nhận event và interactive payload qua WebSocket connection do chính ứng dụng mở đến Slack. Ứng dụng không cần cung cấp public HTTP Request URL để nhận các payload này.

Socket Mode phù hợp khi:

- Ứng dụng chạy trong mạng riêng hoặc môi trường development không có endpoint công khai.
- Hạ tầng ưu tiên kết nối outbound WebSocket.
- Muốn nhận Events API và payload tương tác qua một kết nối được quản lý bởi SDK.

Socket Mode không loại bỏ việc cấu hình event subscriptions, scopes hoặc cài đặt app. Nó chỉ thay đổi cách Slack chuyển payload đến ứng dụng.

Khi bật Socket Mode, tạo app-level token với scope `connections:write`. Token này thường có prefix `xapp-`. Bot token thường có prefix `xoxb-` và vẫn được dùng để gọi Slack Web API nếu handler cần gửi message hoặc thực hiện thao tác khác.

Không nhầm hai token: app-level token mở kết nối Socket Mode; bot token cấp quyền thực hiện các API theo OAuth scopes của bot.

## 18. Cấu trúc envelope của Socket Mode

Slack gửi một envelope qua WebSocket. Ví dụ rút gọn cho Events API:

```json
{
  "envelope_id": "5f2a1b2c-3d4e-5f60-7890-abcdef123456",
  "type": "events_api",
  "accepts_response_payload": false,
  "payload": {
    "type": "event_callback",
    "team_id": "T012ABCDEF",
    "api_app_id": "A012ABCDEF",
    "event_id": "Ev0123456789",
    "event": {
      "type": "app_mention",
      "user": "U012ABCDEF",
      "channel": "C012ABCDEF",
      "text": "<@U0BOTID> kiểm tra giúp cảnh báo này",
      "ts": "1797156000.000200"
    }
  }
}
```

Các trường quan trọng:

- `envelope_id`: ID của envelope cần được acknowledge.
- `type`: loại payload, ví dụ `events_api` hoặc loại interactive tương ứng.
- `accepts_response_payload`: cho biết acknowledgement có thể kèm payload phản hồi hay không.
- `payload`: nội dung event hoặc interactive payload.

`envelope_id` không phải `event_id`. `envelope_id` phục vụ giao thức Socket Mode acknowledgement; `event_id` phục vụ deduplicate event callback. Khi một event được gửi lại, envelope ID có thể khác trong khi event ID của event callback vẫn giống nhau.

## 19. Acknowledge envelope trong Socket Mode

Ứng dụng cần gửi acknowledgement cho envelope bằng `envelope_id` trong thời hạn ngắn, thường là 3 giây. Acknowledgement cơ bản có dạng:

```json
{
  "envelope_id": "5f2a1b2c-3d4e-5f60-7890-abcdef123456"
}
```

Với interactive payload cho phép response payload, acknowledgement có thể chứa payload phản hồi theo hợp đồng của loại tương tác. Không gửi payload tùy ý khi `accepts_response_payload` là false.

Quy trình an toàn:

1. Nhận envelope từ WebSocket.
2. Lấy `envelope_id` và payload.
3. Xác thực loại payload và app/workspace context theo cấu hình.
4. Ghi event vào durable inbox hoặc broker.
5. Gửi acknowledgement bằng `envelope_id`.
6. Worker nền xử lý nghiệp vụ sau đó.

Nếu không ACK đúng hạn, Slack có thể retry envelope. Nếu ACK rồi mới lưu dữ liệu và process chết, event có thể mất khỏi luồng nhận; vì vậy cần ghi bền vững trước khi ACK. Giữ bước tiếp nhận thật ngắn để không vượt deadline.

## 20. Khởi chạy Socket Mode bằng Java Slack SDK

Java Slack SDK cung cấp Socket Mode support trong hệ sinh thái Bolt. Ví dụ khởi chạy ở mức cấu trúc:

```java
import com.slack.api.bolt.App;
import com.slack.api.bolt.socket_mode.SocketModeApp;

public class SlackSocketModeRunner {
    public void start(String appLevelToken) throws Exception {
        App app = new App();

        // Đăng ký event handler hoặc interactive handler trên App.
        // Handler nên đưa payload vào durable inbox và ACK sớm.

        SocketModeApp socketModeApp = new SocketModeApp(appLevelToken, app);
        socketModeApp.start();
    }
}
```

Đây là skeleton để thể hiện cách kết nối. Cách đăng ký handler, cấu hình bot authorization và lifecycle shutdown cần theo đúng phiên bản `slack-bolt` mà dự án sử dụng. Không hard-code app-level token; lấy từ secret manager hoặc biến môi trường.

Trong Spring Boot, nên quản lý Socket Mode connection theo lifecycle của application context: khởi động khi bean được tạo hoặc ứng dụng sẵn sàng, đóng kết nối khi shutdown. Không mở một WebSocket mới cho mỗi event hoặc mỗi lần gửi notification.

## 21. Reconnect và vận hành Socket Mode

WebSocket có thể bị ngắt do mạng, proxy, deploy hoặc Slack đóng connection. Ứng dụng cần có khả năng kết nối lại và không giả định một connection sẽ tồn tại mãi.

Các nguyên tắc vận hành:

- Dùng SDK Socket Mode client để quản lý protocol và reconnect theo khả năng của phiên bản.
- Theo dõi trạng thái connected/disconnected và thời điểm reconnect.
- Dùng backoff có jitter khi phải tự khôi phục kết nối ở tầng ứng dụng.
- Không tạo nhiều connection ngoài ý muốn khi Spring bean khởi tạo lại.
- ACK envelope đúng hạn trước khi chạy business logic.
- Deduplicate event bằng `event_id` sau reconnect.
- Đưa event chưa xử lý vào durable inbox để không phụ thuộc vào bộ nhớ connection.
- Theo dõi ping/pong, connection errors và số lượng envelope chờ xử lý theo khả năng instrumentation.

Reconnect không đồng nghĩa event đã xử lý trước lúc mất kết nối được tự động hoàn tất trong ứng dụng. Durable inbox và idempotent worker vẫn cần thiết.

## 22. So sánh Events API HTTP và Socket Mode

| Tiêu chí | Events API qua HTTP | Socket Mode |
|---|---|---|
| Inbound transport | HTTP POST | WebSocket |
| Public endpoint | Cần Request URL HTTPS có thể truy cập | Không cần public Request URL cho payload nhận qua Socket Mode |
| Authentication | Signing secret và request signature | App-level token để mở connection TLS đến Slack |
| URL verification | Có `url_verification` challenge cho Request URL | Không dùng HTTP Request URL challenge cho luồng WebSocket |
| ACK | HTTP 2xx trong khoảng 3 giây | Gửi envelope acknowledgement bằng `envelope_id` trong khoảng 3 giây |
| Retry/dedup | Slack có thể retry HTTP delivery; dedup bằng `event_id` | Slack có thể retry envelope nếu không ACK; dedup event bằng `event_id` |
| Phù hợp | Production có endpoint công khai và ingress ổn định | Mạng riêng, development hoặc outbound-only network |
| Vận hành | TLS ingress, signature verification, HTTP scaling | WebSocket lifecycle, reconnect, app token, envelope ACK |

Hai mô hình có thể dùng chung event processing pipeline sau bước tiếp nhận. Tránh bật cả HTTP Events API và Socket Mode cho cùng luồng nếu không có chủ đích, vì ứng dụng có thể nhận cùng loại sự kiện qua nhiều đường và cần xử lý duplicate xuyên transport.

## 23. Liên kết Events API với vòng đời scheduled message

Khi dùng `chat.scheduleMessage`, response ban đầu trả `scheduled_message_id`, không phải `ts` của message đã đăng. Sau khi Slack đăng scheduled message, message event có thể cung cấp `channel` và `ts` của message thực tế.

Một luồng đối soát có thể là:

1. Khi schedule, lưu `scheduled_message_id`, `channel_id`, `post_at`, `event_id` nội bộ và trạng thái `SCHEDULED`.
2. Khi nhận message event, kiểm tra `channel`, thời gian, sender và correlation marker không nhạy cảm.
3. Nếu xác định duy nhất bản ghi lịch tương ứng, lưu `message_ts` và chuyển `POSTED`.
4. Nếu không xác định duy nhất, giữ trạng thái chờ đối soát; không gán `ts` dựa trên phỏng đoán.

Không giả định message event chứa `scheduled_message_id`. Hãy duy trì mapping nội bộ và một correlation marker an toàn nếu cần. Tài liệu Slack có cảnh báo liên quan đến `metadata` khi schedule message; kiểm tra tài liệu API hiện hành trước khi dùng metadata làm cơ chế liên kết.

## 24. Bảo mật dữ liệu event

Event payload có thể chứa nội dung người dùng, tên channel, user ID, message text, file reference hoặc thông tin thuộc workspace. Cần xử lý nó như dữ liệu đầu vào không tin cậy.

Các nguyên tắc:

- Xác minh signature trước khi parse và xử lý HTTP event.
- Giới hạn timestamp freshness để chống replay.
- Dùng TLS cho HTTP endpoint và WebSocket.
- Giữ signing secret, bot token và app-level token trong secret manager.
- Không log toàn bộ raw event body nếu có thể chứa nội dung riêng tư.
- Kiểm tra `team_id` và `api_app_id` thuộc installation mà ứng dụng quản lý.
- Giới hạn kích thước request và validate schema theo event type.
- Escape nội dung động trước khi đưa vào Slack mrkdwn hoặc HTML UI nội bộ.
- Lưu payload theo retention và access policy rõ ràng.
- Không coi user ID hoặc channel ID là bằng chứng người gửi có quyền thực hiện mọi thao tác nghiệp vụ.

Với Socket Mode, không cần signing-secret verification của HTTP request cho WebSocket envelope như luồng Request URL, nhưng vẫn cần bảo vệ app-level token, dùng TLS và kiểm tra app/workspace context. Mọi side effect nghiệp vụ phải dựa trên authorization của ứng dụng, không chỉ dựa vào việc payload đến từ một kết nối.

## 25. Rate limit và lưu lượng event

Events API có giới hạn số event Slack gửi đến app trong một khoảng thời gian cho mỗi workspace. Nếu ứng dụng đăng ký quá nhiều event hoặc xử lý không theo kịp, có thể gặp tình trạng giới hạn event hoặc backlog ở phía mình.

Để giảm tải:

- Chỉ subscribe event thực sự cần.
- ACK nhanh sau khi ghi durable inbox.
- Dùng worker pool có giới hạn và queue có sức chứa xác định.
- Deduplicate trước khi chạy side effect.
- Gộp hoặc bỏ qua event không cần thiết theo chính sách nghiệp vụ.
- Theo dõi event ingestion rate, processing lag, retry và số event thất bại.
- Xử lý tín hiệu `app_rate_limited` nếu Slack gửi khi app vượt giới hạn event delivery; dùng nó để cảnh báo và điều chỉnh subscription/consumer capacity.

Không xử lý một event bằng cách gọi đồng bộ nhiều Slack API rồi mới ACK. Điều đó dễ vượt deadline 3 giây và khiến Slack retry event, làm tải tăng thêm.

## 26. Quan sát và log event processing

Nên lưu metadata đủ để truy vết một event qua các giai đoạn:

| Trường | Mục đích |
|---|---|
| `event_id` | Dedup và correlation event |
| `envelope_id` | Đối chiếu ACK trong Socket Mode; không thay event ID |
| `team_id` / workspace alias | Xác định workspace |
| `api_app_id` | Xác định Slack app |
| `event_type` | Phân loại event |
| `channel_id` | Conversation liên quan nếu có |
| `message_ts` / `thread_ts` | Tham chiếu message và thread nếu có |
| `retry_num` / `retry_reason` | Phân tích retry HTTP nếu có |
| `received_at`, `processed_at` | Tính processing lag |
| `status`, `error_code` | Theo dõi kết quả xử lý |

Không đưa `event_id`, `user_id` hoặc `channel_id` tùy ý thành label metric có cardinality cao. Dùng chúng trong log có kiểm soát hoặc trace. Không ghi signing secret, app-level token, bot token hoặc raw message text vào log mặc định.

## 27. Kiểm thử Events API và Socket Mode

Một bộ kiểm thử có ích nên bao gồm:

1. URL verification trả đúng `challenge` sau khi signature hợp lệ.
2. Signature đúng được chấp nhận; signature sai bị từ chối.
3. Timestamp request cũ hơn cửa sổ cho phép bị từ chối.
4. Verifier dùng raw body; thay đổi một byte body làm signature không hợp lệ.
5. Event callback được ghi vào durable inbox trước HTTP 200.
6. Cùng `event_id` được gửi lại không tạo side effect lần hai.
7. Inbox hoặc broker unavailable khiến endpoint không ACK thành công khi event chưa được lưu bền vững.
8. Worker xử lý lâu không làm chậm HTTP ACK vượt quá deadline.
9. `message` event trong thread được liên kết bằng `channel` và `thread_ts` đúng.
10. `reaction_added` và `reaction_removed` được phân biệt.
11. Message do chính app tạo không kích hoạt vòng lặp phản hồi.
12. Socket Mode envelope được ACK bằng `envelope_id` đúng hạn.
13. `envelope_id` không bị dùng làm `event_id` để dedup.
14. Socket Mode reconnect không tạo side effect trùng.
15. Event có `team_id` hoặc `api_app_id` không thuộc app bị từ chối hoặc cách ly theo chính sách.
16. Payload lớn, event type không hỗ trợ và field thiếu được xử lý có kiểm soát.

Dùng mock request để kiểm tra HMAC, payload và inbox behavior. Integration test nên dùng Slack app và workspace phát triển, đăng ký đúng event scopes và thử cả HTTP Request URL lẫn Socket Mode nếu sản phẩm hỗ trợ hai chế độ.

## 28. Ví dụ luồng phản hồi một incident

Giả sử notification service gửi một cảnh báo gốc vào channel `#support-alerts` và lưu `channel_id`, `root_ts` cùng `incident_id`. Người vận hành reply trong thread: “Đã rollback và tỷ lệ lỗi đã giảm”.

Events API nhận `message` event. Endpoint xác minh signature, ghi event vào inbox bằng `event_id` rồi ACK. Worker đọc event, kiểm tra `thread_ts` trùng `root_ts`, xác thực người gửi và liên kết reply với incident. Sau khi cập nhật incident state, worker có thể dùng `chat.postMessage` để gửi một phản hồi xác nhận hoặc cập nhật trạng thái notification.

Nếu người vận hành thêm reaction `white_check_mark` lên message gốc, một `reaction_added` event có thể cập nhật acknowledgement state theo quy tắc đã thống nhất. Ứng dụng vẫn lưu ai đã thêm reaction và thời điểm, không diễn giải reaction thành bằng chứng tất cả thành viên đã đọc.

```mermaid
flowchart TD
    A[Slack notification da gui] --> B[Luu channel_id va root_ts]
    B --> C[Operator reply hoac reaction]
    C --> D[Events API / Socket Mode]
    D --> E[Verify va durable inbox]
    E --> F[ACK nhanh]
    F --> G[Worker dedup event_id]
    G --> H[Match channel va thread_ts]
    H --> I[Cap nhat incident / acknowledgement]
    I --> J[Gui phan hoi bang Web API neu can]
```

## 29. Những lỗi thường gặp

- **Nhầm Events API với Web API:** Events API nhận sự kiện; Web API thực hiện thao tác gửi hoặc quản lý message.
- **Đăng ký mọi event:** tăng dữ liệu nhận, chi phí xử lý và phạm vi quyền không cần thiết.
- **Bỏ qua URL verification:** Slack không xác minh được endpoint HTTP.
- **Không kiểm tra signing secret:** endpoint có thể chấp nhận request giả mạo.
- **Tính HMAC trên JSON đã serialize lại:** chữ ký không còn khớp raw body.
- **Không kiểm tra timestamp freshness:** tăng nguy cơ replay request.
- **Xử lý nghiệp vụ trước khi ACK:** dễ vượt deadline 3 giây và kích hoạt retry.
- **ACK trước khi lưu bền vững:** process chết có thể làm mất event.
- **Không deduplicate bằng `event_id`:** retry tạo side effect lặp.
- **Dùng `ts` làm event dedup key:** nhiều event khác nhau có thể cùng tham chiếu một message.
- **Nhầm `envelope_id` với `event_id`:** một ID dùng cho Socket Mode ACK, một ID dùng cho event dedup.
- **Cho rằng Socket Mode không cần token:** cần app-level token `xapp-` với `connections:write`.
- **Dùng app-level token để gọi `chat.postMessage`:** thao tác Web API thường cần bot/user token phù hợp.
- **Coi button click là message event:** interactive payload có cơ chế nhận và ACK riêng.
- **Không lọc message do bot tự tạo:** có thể tạo vòng lặp phản hồi.
- **Coi reaction là read receipt:** reaction chỉ thể hiện một hành động cụ thể của người dùng.
- **Không xử lý reconnect:** WebSocket có thể bị ngắt trong quá trình deploy hoặc lỗi mạng.
- **Không có durable inbox:** event chỉ nằm trong memory có thể mất khi process dừng.

## 30. Nguyên tắc triển khai

Chọn Events API qua HTTP khi có endpoint HTTPS công khai ổn định và muốn xác minh request bằng signing secret. Chọn Socket Mode khi ứng dụng cần nhận payload qua WebSocket outbound và không thể hoặc không muốn mở Request URL công khai. Trong cả hai trường hợp, hãy ACK trong khoảng 3 giây sau khi đã ghi nhận payload bền vững, deduplicate bằng `event_id`, xử lý nghiệp vụ ở worker nền và lưu `channel`, `ts`, `thread_ts` khi event có các tham chiếu đó.

Đăng ký đúng event và scope tối thiểu; phân biệt message event với interactive payload; bảo vệ signing secret và app-level token; xử lý retry, reconnect và event trùng; tránh vòng lặp từ message do bot tạo. Khi liên kết phản hồi với notification hoặc incident, dùng channel và thread context đã lưu, không dựa vào nội dung tự do hoặc một timestamp không đúng vai trò.

## 31. Tài liệu tham khảo

- [Slack API: Events API](https://docs.slack.dev/apis/events-api/) — tổng quan event delivery, subscription và retry.
- [Slack API: Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/) — signing secret, request timestamp và HMAC signature.
- [Slack API: Using Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/) — app-level token, WebSocket envelope và acknowledgement.
- [Slack API: Subscribing to events](https://docs.slack.dev/apis/events-api/using-the-events-api/) — cấu hình event subscriptions và event types.
- [Slack Java SDK: Bolt for Java](https://docs.slack.dev/tools/java-slack-sdk/guides/bolt-basics/) — xây dựng app và xử lý event bằng Java.
- [Slack Java SDK: Socket Mode](https://docs.slack.dev/tools/java-slack-sdk/guides/socket-mode/) — kết nối Socket Mode bằng Java SDK.
