# `response_url`, cập nhật thông điệp gốc và giới hạn sử dụng

Khi người dùng bấm button, chọn menu hoặc thực hiện một tương tác trong Slack, ứng dụng có thể nhận interaction payload chứa `response_url`. URL này cho phép ứng dụng phản hồi trực tiếp tới ngữ cảnh tương tác: gửi một thông báo mới, thay nội dung message đã kích hoạt tương tác hoặc xóa message đó. Đây là một capability URL do Slack cấp cho lần tương tác, không phải một Slack Web API endpoint tổng quát.

Với ứng dụng Java/Spring, cần hiểu rõ khi nào dùng `response_url`, khi nào dùng `chat.update` và khi nào dùng `chat.postMessage`. `response_url` phù hợp để phản hồi message liên quan tới tương tác trong khoảng thời gian giới hạn. `chat.update` phù hợp với message do ứng dụng quản lý lâu dài khi đã lưu `channel` và `ts`. `chat.postMessage` phù hợp để tạo message mới hoặc reply trong thread. Dùng đúng cơ chế giúp cập nhật đúng message, tránh tạo bản tin trùng và không vượt giới hạn sử dụng của Slack.

```mermaid
flowchart TD
    A[User tuong tac voi Slack message] --> B[Slack gui interaction payload]
    B --> C[Xac thuc signature va timestamp]
    C --> D[Doc response_url, channel, message, action]
    D --> E[ACK HTTP trong 3 giay]
    E --> F{Muc dich phan hoi}
    F -->|Tra loi tuong tac / thay message goc| G[POST response_url]
    F -->|Cap nhat message app quan ly lau dai| H[chat.update]
    F -->|Tao message moi hoac thread reply| I[chat.postMessage]
    G --> J[Kiem tra HTTP result va han response_url]
    H --> K[Luu revision va ket qua]
    I --> K
```

## 1. `response_url` là gì?

`response_url` là URL Slack đưa vào một số interaction payload để ứng dụng gửi phản hồi gắn với tương tác vừa xảy ra. Ví dụ, người dùng bấm nút “Nhận xử lý” trên một incident card. Slack gửi payload tới Request URL của ứng dụng; payload có thể chứa `response_url`, `user`, `channel`, `message` và thông tin action. Sau khi xác thực payload, backend có thể POST JSON tới URL đó để phản hồi.

Các mục đích thường gặp:

- Thay message gốc bằng trạng thái mới sau khi người dùng bấm nút.
- Xóa message gốc khi thao tác đã hoàn tất và việc xóa là đúng ý nghĩa nghiệp vụ.
- Gửi một phản hồi ephemeral chỉ người thực hiện tương tác nhìn thấy.
- Gửi một phản hồi `in_channel` để mọi thành viên trong channel cùng thấy.
- Gửi kết quả xử lý sau khi backend đã ACK interaction ban đầu.

`response_url` không phải bot token và không yêu cầu thêm header Authorization như Slack Web API thông thường. Bản thân URL mang quyền thực hiện phản hồi trong phạm vi tương tác. Vì vậy, hãy xem URL này như một thông tin bí mật tạm thời: không log, không đưa vào metric, không hiển thị cho người dùng và không nhận URL tùy ý từ client.

Không phải mọi loại event Slack đều có `response_url`. Chỉ sử dụng khi interaction payload thực tế chứa trường này. Nếu không có, chọn Web API phù hợp và xác định message đích bằng các trường đã được xác minh.

## 2. Các giới hạn cần nhớ

`response_url` có thời hạn sử dụng ngắn và giới hạn số lần phản hồi. Theo hành vi Slack được tài liệu hóa, một response URL có thể được dùng tối đa 5 lần trong vòng 30 phút kể từ tương tác. Vì vậy, không dùng nó làm cơ chế cập nhật vô thời hạn cho một message có vòng đời dài.

| Giới hạn | Ý nghĩa thiết kế |
|---|---|
| Thời hạn khoảng 30 phút | Hoàn tất phản hồi tương tác trong cửa sổ này; sau đó dùng Web API nếu cần và có quyền |
| Tối đa 5 lần sử dụng | Theo dõi số lần POST cho mỗi response URL; không dùng nó cho polling hoặc cập nhật liên tục |
| Gắn với một tương tác | Chỉ phản hồi ngữ cảnh/message liên quan tới interaction đã cấp URL |
| Là capability URL | Bảo vệ như secret; người có URL có thể sử dụng quyền phản hồi tương ứng |
| Không thay thế Web API | Không dùng để quản lý message tùy ý trong channel hoặc workspace |

Mỗi lần gọi để phản hồi đều tiêu thụ ngân sách sử dụng. Không giả định retry sau timeout là miễn phí: nếu Slack đã nhận request nhưng client mất response, lần thử tiếp theo có thể tiêu thụ thêm một lượt và có thể tạo phản hồi trùng. Cần lưu số lần đã dùng và kết quả từng attempt trong trạng thái interaction.

Giới hạn 5 lần/30 phút là giới hạn của response URL, không phải quota chung cho `chat.postMessage` hoặc `chat.update`. Những method Web API có rate limit riêng theo method/workspace/channel và cần xử lý HTTP 429 bằng `Retry-After`.

## 3. Phân biệt `response_url`, `chat.update` và `chat.postMessage`

Ba cơ chế có thể tạo ra nội dung hiển thị giống nhau nhưng phạm vi và vòng đời khác nhau.

| Cơ chế | Đích tác động | Xác thực | Khi nên dùng |
|---|---|---|---|
| POST `response_url` | Phản hồi message/tương tác đã cấp URL | Interaction payload đã xác thực; URL là capability | Phản hồi ngay sau button/action, thay message gốc hoặc gửi ephemeral/in-channel response |
| `chat.update` | Message xác định bằng `channel` và `ts` | Slack Web API token và quyền cập nhật message | Cập nhật message do ứng dụng quản lý sau cửa sổ response URL |
| `chat.postMessage` | Tạo message mới trong channel hoặc thread | Slack Web API token và quyền gửi message | Thông báo mới, follow-up độc lập hoặc reply với `thread_ts` |

Chọn `response_url` khi phản hồi trực tiếp tới tương tác vừa nhận và còn trong thời hạn. Chọn `chat.update` khi ứng dụng cần quản lý trạng thái của một message đã lưu reference, kể cả sau 30 phút. Chọn `chat.postMessage` khi cần tạo một message mới hoặc thêm reply trong thread.

`response_url` không phải cách thay thế cho `chat.update` ở mọi trường hợp. Nó không cho phép ứng dụng chọn một `ts` bất kỳ để sửa message khác. Tương tự, `chat.update` không phải cách trả lời ephemeral cho người dùng đã bấm button nếu message đích là một phản hồi ephemeral không thuộc quyền quản lý của bot.

## 4. Các trường thường gặp trong interaction payload

Một interaction payload có thể chứa các trường sau, tùy loại tương tác:

| Trường | Vai trò |
|---|---|
| `type` | Loại interaction, ví dụ `block_actions` |
| `user` | Người thực hiện tương tác |
| `team` | Workspace gửi interaction |
| `channel` | Channel chứa message nếu tương tác gắn với channel |
| `message` | Nội dung và metadata của message liên quan, khi có |
| `actions` | Các action mà người dùng đã thực hiện |
| `response_url` | URL để gửi phản hồi trong ngữ cảnh tương tác |
| `trigger_id` | ID ngắn hạn dùng cho một số thao tác mở modal |
| `container` | Thông tin container/view/message liên quan |

Không giả định mọi payload đều có đủ các trường. Ví dụ, tương tác trong view/modal có cấu trúc khác với button trong message channel. Backend nên deserialize theo `type`, kiểm tra trường bắt buộc của loại payload đó và chỉ dùng `response_url` khi có giá trị hợp lệ.

`response_url` thường được trả dưới dạng URL đầy đủ. Không tự ghép URL từ workspace ID, channel ID hoặc message timestamp. Không thay đổi path, query hay scheme của URL Slack đã cấp.

## 5. Xác thực request trước khi dùng `response_url`

Slack gửi interaction tới Request URL đã cấu hình trong Slack app. Trước khi tin payload hoặc sử dụng `response_url`, backend phải xác thực chữ ký request bằng Signing Secret của ứng dụng.

Quy trình xác thực phổ biến:

1. Đọc raw request body nguyên vẹn, trước khi parse form hoặc JSON.
2. Đọc header `X-Slack-Request-Timestamp` và `X-Slack-Signature`.
3. Tạo chuỗi `v0:{timestamp}:{rawBody}`.
4. Tính HMAC-SHA256 bằng Signing Secret.
5. So sánh chữ ký tính được với header bằng phép so sánh constant-time.
6. Từ chối request có timestamp quá cũ, thường dùng cửa sổ 5 phút để giảm nguy cơ replay.
7. Chỉ sau khi chữ ký hợp lệ mới parse payload và lưu `response_url`.

Ví dụ verifier Java:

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

    public boolean verify(String rawBody, String timestamp, String signature) {
        try {
            long requestEpoch = Long.parseLong(timestamp);
            long ageSeconds = Math.abs(Instant.now().getEpochSecond() - requestEpoch);
            if (ageSeconds > 300) {
                return false;
            }

            String baseString = "v0:" + timestamp + ":" + rawBody;
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(signingSecret, "HmacSHA256"));
            byte[] digest = mac.doFinal(baseString.getBytes(StandardCharsets.UTF_8));
            String expected = "v0=" + HexFormat.of().formatHex(digest);

            return MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.UTF_8),
                signature.getBytes(StandardCharsets.UTF_8)
            );
        } catch (Exception invalidRequest) {
            return false;
        }
    }
}
```

Ví dụ dùng `HexFormat` cần Java 17 trở lên. Với Java cũ hơn, dùng encoder hex tương ứng. Trong production, kiểm tra header null/rỗng, timestamp chỉ gồm chữ số, giới hạn kích thước request và cấu hình clock đồng bộ. Không log Signing Secret hoặc raw body có thể chứa dữ liệu nhạy cảm.

Nếu Slack gửi payload dưới dạng `application/x-www-form-urlencoded` với trường `payload`, phải xác thực chữ ký trên toàn bộ raw form body trước khi URL-decode trường đó. Không parse rồi serialize lại JSON để tính chữ ký vì byte body sẽ thay đổi.

## 6. ACK interaction trong 3 giây

Slack yêu cầu ứng dụng phản hồi HTTP request của interaction trong khoảng 3 giây. Đây là ACK cho việc ứng dụng đã nhận tương tác, không đồng nghĩa tác vụ nghiệp vụ đã hoàn tất hoặc phản hồi `response_url` đã được gửi.

Luồng phù hợp cho xử lý có thể kéo dài:

1. Nhận request và xác thực chữ ký.
2. Parse payload, kiểm tra action và quyền người dùng.
3. Lưu công việc cần xử lý vào queue/outbox cùng `response_url` được bảo vệ.
4. Trả HTTP 200 nhanh để ACK interaction.
5. Worker thực hiện nghiệp vụ và POST kết quả tới `response_url` trong thời hạn còn hiệu lực.

Không chờ một truy vấn database dài, gọi hệ thống thanh toán hoặc chạy quy trình incident trước khi ACK. Nếu xử lý đồng bộ vượt quá 3 giây, Slack có thể hiển thị lỗi tương tác dù backend vẫn đang chạy.

Ví dụ controller ở mức cấu trúc:

```java
@RestController
public class SlackInteractionController {
    private final SlackSignatureVerifier verifier;
    private final SlackInteractionQueue queue;

    @PostMapping(
        path = "/slack/interactions",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    public ResponseEntity<Void> receive(
        @RequestBody String rawBody,
        @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
        @RequestHeader("X-Slack-Signature") String signature
    ) {
        if (!verifier.verify(rawBody, timestamp, signature)) {
            return ResponseEntity.status(HttpStatus.UNAUTHORIZED).build();
        }

        String payloadJson = SlackFormPayload.extractPayload(rawBody);
        SlackInteractionPayload payload = parsePayload(payloadJson);
        queue.enqueue(SlackInteractionJob.from(payload));

        return ResponseEntity.ok().build();
    }
}
```

`SlackFormPayload`, `SlackInteractionPayload`, `SlackInteractionQueue` và `parsePayload` là abstraction nội bộ cần triển khai. Hàm extract phải URL-decode đúng trường `payload` sau khi signature đã được xác minh. Khi enqueue, lưu `response_url` dưới dạng secret tạm thời, không ghi vào log. Nếu enqueue thất bại, không trả ACK thành công rồi bỏ mất interaction; hãy dùng transaction/outbox hoặc trả lỗi phù hợp trong thời hạn Slack cho phép.

## 7. Cấu trúc payload gửi tới `response_url`

Ứng dụng POST JSON tới `response_url`. Các trường thường dùng:

| Trường | Ý nghĩa |
|---|---|
| `text` | Nội dung fallback hoặc nội dung message mới |
| `blocks` | Block Kit cho message hoặc phản hồi thay thế |
| `attachments` | Nội dung attachment theo schema Slack còn hỗ trợ |
| `response_type` | `ephemeral` hoặc `in_channel` cho phản hồi mới |
| `replace_original` | Thay message gốc liên quan tới interaction |
| `delete_original` | Xóa message gốc liên quan tới interaction |

Không cần gửi bot token trong header Authorization khi POST tới response URL. Dùng `Content-Type: application/json` và serialize payload bằng thư viện JSON. Không nối chuỗi JSON thủ công vì nội dung có thể chứa dấu ngoặc kép, newline hoặc ký tự Unicode.

Ví dụ gửi một phản hồi ephemeral mới:

```json
{
  "response_type": "ephemeral",
  "text": "Bạn đã nhận xử lý incident INC-2081."
}
```

Phản hồi ephemeral chỉ hiển thị với người thực hiện tương tác. Nếu muốn cả channel nhìn thấy phản hồi mới, dùng `response_type: "in_channel"`:

```json
{
  "response_type": "in_channel",
  "text": "payments-on-call đã nhận xử lý incident INC-2081."
}
```

Khi không chỉ định `response_type` cho một phản hồi mới, hành vi mặc định là ephemeral. Chọn rõ loại phản hồi để tránh vô tình công khai nội dung vốn chỉ dành cho người bấm nút.

## 8. Thay message gốc bằng `replace_original`

Khi một button hoặc action đã hoàn tất và message gốc cần phản ánh trạng thái mới, gửi `replace_original: true` cùng nội dung mới. Slack sẽ thay message gốc liên quan tới response URL.

Ví dụ:

```json
{
  "replace_original": true,
  "text": "[ACKNOWLEDGED] Incident INC-2081 đã được payments-on-call nhận xử lý.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*:large_yellow_circle: ACKNOWLEDGED*\nIncident *INC-2081* đã được nhận xử lý bởi `payments-on-call`."
      }
    }
  ]
}
```

Payload trên là nội dung thay thế message gốc. Hãy gửi đầy đủ text/blocks mà message cần có sau khi cập nhật; không giả định Slack tự ghép block mới với block cũ. Giữ fallback `text` có ý nghĩa cho notification và accessibility.

`replace_original` chỉ nhắm tới message gốc gắn với response URL. Không thể dùng nó để truyền một `channel` và `ts` bất kỳ rồi sửa message khác. Nếu cần cập nhật một message khác, hãy dùng `chat.update` với đúng channel và timestamp cùng token có quyền.

## 9. Xóa message gốc bằng `delete_original`

Nếu thao tác tương tác khiến message gốc không còn cần thiết, response URL hỗ trợ `delete_original: true`.

```json
{
  "delete_original": true
}
```

Chỉ xóa khi đó là hành vi được thiết kế rõ. Ví dụ, một message tạm thời “Đang xử lý…” có thể được xóa sau khi hoàn tất nếu kết quả đã được gửi ở nơi phù hợp. Với incident hoặc cảnh báo cần audit, thường nên thay message bằng trạng thái `RESOLVED` thay vì xóa để người đọc còn biết sự kiện đã xảy ra.

Không gửi đồng thời `replace_original` và `delete_original` trong cùng một payload. Chọn một hành động cho message gốc. Nếu muốn vừa cập nhật message vừa gửi thêm thông tin, thực hiện các response riêng trong ngân sách 5 lần, hoặc dùng Web API theo thiết kế phù hợp.

## 10. Dùng `response_url` trong Java/Spring

Có thể dùng `WebClient` để POST phản hồi. `response_url` được truyền từ interaction payload đã xác thực; không lấy URL từ tham số do người dùng tùy ý gửi.

Ví dụ client:

```java
import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

public class SlackResponseUrlClient {
    private final WebClient webClient;

    public SlackResponseUrlClient(WebClient.Builder builder) {
        this.webClient = builder.build();
    }

    public Mono<Void> post(String responseUrl, Map<String, Object> payload) {
        validateSlackResponseUrl(responseUrl);

        return webClient.post()
            .uri(responseUrl)
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(payload)
            .retrieve()
            .toBodilessEntity()
            .then();
    }

    private void validateSlackResponseUrl(String value) {
        URI uri = URI.create(value);
        if (!"https".equalsIgnoreCase(uri.getScheme())
            || !"hooks.slack.com".equalsIgnoreCase(uri.getHost())
            || uri.getUserInfo() != null) {
            throw new IllegalArgumentException("Invalid Slack response URL");
        }
    }
}
```

Ví dụ minh họa allowlist host theo endpoint Slack thường dùng. Nếu Slack triển khai hoặc workspace của tổ chức sử dụng host khác được tài liệu chính thức xác nhận, cập nhật allowlist có kiểm soát. Không cho phép URL tùy ý hoặc host nội bộ; kiểm tra HTTPS, hostname và user-info để giảm rủi ro SSRF. Có thể bổ sung kiểm tra port và redirect policy. Không ghi `responseUrl` vào exception hoặc log.

`retrieve()` coi HTTP 4xx/5xx là lỗi; cần bắt lỗi ở worker và chuyển thành kết quả delivery có mã phù hợp. Không block event request thread để gọi client này nếu việc xử lý có thể vượt thời hạn ACK. Dùng worker bất đồng bộ sau khi interaction đã được lưu bền vững.

## 11. Khi nào nên chuyển sang `chat.update`?

`response_url` chỉ có cửa sổ sử dụng ngắn. Nếu ứng dụng cần cập nhật message sau thời gian đó, hãy lưu `channel` và `ts` rồi dùng `chat.update` với token phù hợp.

Ví dụ:

```java
var response = methods.chatUpdate(request -> request
    .channel(reference.channelId())
    .ts(reference.messageTs())
    .text("[RESOLVED] Incident INC-2081 đã được khôi phục.")
    .blocks(resolvedBlocks)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

`chat.update` cần Slack Web API token có scope/quyền thích hợp, cùng channel ID và timestamp của message. Bot thường chỉ có thể cập nhật message do chính bot đăng; kiểm tra quyền sở hữu message và lỗi thực tế của Slack. Không giả định bot có thể sửa message của người dùng khác.

Lưu reference ngay sau khi tạo message bằng `chat.postMessage`: workspace key, channel ID, `ts`, business key và message purpose. Không dùng `response_url` làm nơi lưu trữ lâu dài hoặc tạo lại URL sau khi hết hạn.

## 12. Khi nào nên dùng `chat.postMessage` thay vì response URL?

Nếu phản hồi cần tạo message độc lập, gửi tới channel khác hoặc thêm reply vào thread đã lưu, `chat.postMessage` là lựa chọn phù hợp hơn. Response URL gắn với ngữ cảnh tương tác ban đầu và không phải API định tuyến message tùy ý.

Ví dụ reply trong thread:

```java
var response = methods.chatPostMessage(request -> request
    .channel(reference.channelId())
    .threadTs(reference.rootMessageTs())
    .text("payments-on-call đã hoàn tất bước xác minh.")
);
```

Với message mới trong channel khác, dùng channel ID đã resolve và kiểm tra quyền của bot. Đừng cố truyền `channel` hoặc `thread_ts` vào JSON gửi `response_url` để biến URL thành `chat.postMessage`.

## 13. Quản lý vòng đời và ngân sách sử dụng response URL

Vì response URL có giới hạn 5 lần/30 phút, mỗi interaction job nên có một record quản lý vòng đời:

| Trường | Ý nghĩa |
|---|---|
| `interaction_id` | ID nội bộ của lần tương tác |
| `action_id` | Action được người dùng kích hoạt |
| `user_id` | Người thực hiện action |
| `workspace_key` | Workspace nguồn |
| `channel_id` | Channel liên quan nếu có |
| `message_ts` | Timestamp message gốc nếu payload cung cấp |
| `response_url_secret_ref` | Tham chiếu tới URL được mã hóa trong secret store |
| `response_url_expires_at` | Thời điểm hết hạn dự kiến |
| `response_count` | Số lần đã sử dụng URL |
| `last_response_status` | Kết quả POST gần nhất |
| `status` | `RECEIVED`, `ACKED`, `PROCESSING`, `RESPONDED`, `EXPIRED`, `FAILED` |

Không cần lưu URL đầy đủ trong database thông thường. Nếu worker cần dùng lại sau khi restart, mã hóa URL hoặc lưu trong kho secret tạm thời với TTL ngắn, giới hạn quyền đọc và xóa sau khi hết hạn. Không đưa URL vào queue message dạng plaintext nếu broker có nhiều nhóm consumer hoặc log payload.

Trước mỗi lần POST, kiểm tra URL chưa hết hạn và response count còn dưới giới hạn. Dùng cập nhật nguyên tử để hai worker không cùng tiêu thụ lượt cuối. Ghi nhận một attempt trước hoặc cùng transaction với thao tác gửi theo mô hình trạng thái; khi timeout, trạng thái có thể là `UNKNOWN` vì không biết Slack đã nhận response hay chưa.

Không dùng response URL để cập nhật một status card mỗi giây. Hãy gộp các thay đổi nhỏ và chỉ phản hồi khi có chuyển trạng thái đáng kể. Nếu cần nhiều lần cập nhật trong thời gian dài, lưu message reference và dùng `chat.update`.

## 14. Xử lý timeout, lỗi và retry

POST tới response URL là một thao tác mạng. Có thể gặp timeout, HTTP 4xx/5xx hoặc response không như mong đợi. Vì mỗi lần dùng tiêu thụ ngân sách giới hạn, retry phải thận trọng.

| Kết quả | Hành động |
|---|---|
| HTTP 2xx | Đánh dấu response đã được Slack chấp nhận theo kết quả HTTP |
| HTTP 400 | Kiểm tra JSON/schema/field; không retry nguyên payload |
| HTTP 403/404 hoặc lỗi URL hết hạn | Đánh dấu URL không còn dùng được; dùng Web API nếu có message reference và quyền phù hợp |
| HTTP 429 | Tôn trọng `Retry-After` nếu response cung cấp; kiểm tra ngân sách response URL còn lại |
| HTTP 5xx | Retry giới hạn nếu URL còn hiệu lực và còn ngân sách |
| Timeout sau khi gửi request | Đánh dấu `UNKNOWN`; tránh retry mù vì có thể đã tạo response |
| Vượt 5 lần hoặc quá 30 phút | Dừng dùng URL; chuyển sang Web API phù hợp hoặc kết thúc luồng |

Không phải mọi lỗi response URL đều có cùng body JSON như Slack Web API. Kiểm tra HTTP status và nội dung response theo endpoint; không giả định có trường `ok` trong mọi trường hợp. Không retry vô hạn và không dùng lại URL sau khi đã hết thời hạn.

Nếu cần fallback sang `chat.update`, phải có `channel` và `ts` hợp lệ, message thuộc quyền cập nhật của app và token có scope phù hợp. Với phản hồi ephemeral hoặc message không thể quản lý qua `chat.update`, không giả định fallback sẽ hoạt động.

## 15. Bảo mật response URL

`response_url` là capability URL. Người sở hữu URL có thể gửi phản hồi trong ngữ cảnh tương tác tương ứng cho tới khi hết hạn hoặc hết lượt sử dụng. Bảo vệ URL nghiêm ngặt:

- Chỉ sử dụng sau khi xác thực chữ ký Slack và timestamp request.
- Không ghi URL vào log, trace attribute, exception message, analytics hoặc metric label.
- Không trả URL về browser/client hoặc đưa vào message Slack.
- Không nhận URL từ form hoặc query parameter do người dùng tự nhập.
- Kiểm tra scheme HTTPS và hostname theo allowlist Slack.
- Không follow redirect tới host không được phép.
- Mã hóa nếu cần lưu tạm; đặt TTL không vượt thời hạn của URL.
- Giới hạn service account/worker được đọc URL.
- Xóa URL sau khi hoàn tất, hết hạn hoặc đã dùng hết ngân sách.

Không dùng URL làm định danh người dùng hoặc bằng chứng người bấm nút có quyền thực hiện hành động nghiệp vụ. Sau khi xác minh signature, vẫn cần kiểm tra `user.id`, workspace, action ID và quyền của user đối với incident/ticket. Slack xác nhận request đến từ Slack; ứng dụng vẫn phải xác minh người dùng có quyền làm gì trong hệ thống của mình.

## 16. Phản hồi ephemeral hay in-channel?

Chọn `response_type` theo đối tượng cần xem nội dung:

| Loại | Ai nhìn thấy | Ví dụ |
|---|---|---|
| `ephemeral` | Người thực hiện tương tác | Báo “Bạn không có quyền nhận incident này” hoặc xác nhận riêng |
| `in_channel` | Thành viên channel | Thông báo incident đã được nhận xử lý hoặc đã được giải quyết |
| `replace_original` | Người xem message gốc thấy nội dung thay thế | Thay button bằng trạng thái `ACKNOWLEDGED` |
| `delete_original` | Message gốc bị xóa | Xóa prompt tạm thời khi thao tác kết thúc và không cần lưu dấu vết tại channel |

Không công khai lỗi xác thực, dữ liệu cá nhân hoặc thông tin chỉ dành cho người bấm nút bằng `in_channel`. Nếu nội dung có thể hữu ích cho cả channel, hãy dùng in-channel response hoặc cập nhật message gốc với nội dung rõ ràng. Với incident cần audit, ưu tiên thay trạng thái thay vì xóa message.

## 17. Xử lý tương tác trùng và nhiều người bấm cùng lúc

Một button có thể được nhiều người bấm gần như đồng thời. Slack gửi nhiều interaction request; backend không nên thực hiện cùng một thao tác nghiệp vụ nhiều lần chỉ vì có nhiều response URL.

Các biện pháp cần có:

- Dùng khóa idempotency nội bộ theo business key và action, ví dụ `(incidentId, acknowledge)`.
- Cập nhật trạng thái incident bằng transaction/optimistic locking.
- Chỉ người đầu tiên chuyển trạng thái `OPEN → ACKNOWLEDGED` thành công mới trở thành owner nếu nghiệp vụ yêu cầu.
- Các request còn lại nhận phản hồi phù hợp, chẳng hạn “Incident đã được nhận bởi …”.
- Mỗi interaction có response URL riêng; không dùng URL của người bấm trước cho người bấm sau.
- Không để hai worker cùng cập nhật message gốc bằng hai trạng thái khác nhau mà không có revision control.

Ví dụ: hai kỹ sư bấm “Nhận xử lý” cùng lúc. Database transaction chỉ cho một người claim incident. Người thắng nhận phản hồi xác nhận; người còn lại nhận ephemeral response nói incident đã được nhận bởi người kia. Root message được cập nhật một lần với owner chính thức. Điều này tránh hai người cùng nghĩ mình là owner và tránh hai lần update cạnh tranh.

## 18. Ví dụ tổng hợp: button nhận xử lý incident

Một bot gửi Block Kit message cho incident `INC-2081` với button `acknowledge_incident`. Khi người trực bấm nút, Slack POST interaction payload tới endpoint Spring, kèm `response_url`, `user`, `channel`, `message` và `actions`.

Controller xác minh `X-Slack-Signature` trên raw body, kiểm tra timestamp trong cửa sổ cho phép và parse payload. Backend xác minh user thuộc nhóm trực và incident vẫn ở trạng thái `OPEN`. Nó ghi thao tác claim vào database/outbox, lưu response URL được mã hóa với thời hạn ngắn, rồi trả HTTP 200 trong 3 giây.

Worker đọc job, kiểm tra response URL còn hạn và chưa vượt số lần sử dụng. Worker POST `replace_original: true` cùng Block Kit mới hiển thị `ACKNOWLEDGED`, owner và thời điểm nhận. Nếu cần thông báo cả channel về một diễn biến riêng, worker có thể gửi một phản hồi `in_channel` trong ngân sách còn lại. Không gửi response URL nhiều lần cho các cập nhật nhỏ liên tục.

Hai giờ sau, incident được giải quyết. Response URL của interaction ban đầu đã hết thời hạn. Ứng dụng dùng `chat.update` với bot token, channel ID và `ts` đã lưu để cập nhật root message thành `RESOLVED`. Nếu cần ghi timeline, dùng `chat.postMessage` với `thread_ts` của root. Các thao tác sau thời hạn không cố dùng lại response URL cũ.

Nếu POST response URL timeout, worker đánh dấu kết quả chưa xác định và kiểm tra ngân sách/ trạng thái trước khi thử lại. Nếu URL hết hạn hoặc hết lượt, hệ thống dùng `chat.update` khi message reference và quyền cho phép. Toàn bộ URL được giữ kín; log chỉ ghi interaction ID, action ID, trạng thái xử lý và mã lỗi đã lọc.

## 19. Checklist triển khai

- [ ] Bật Interactivity và cấu hình Request URL đúng endpoint Spring.
- [ ] Xác minh Slack signature trên raw request body trước khi parse payload.
- [ ] Kiểm tra timestamp request để giảm replay attack.
- [ ] ACK interaction trong vòng 3 giây.
- [ ] Chỉ sử dụng `response_url` nếu payload đã xác thực và có trường này.
- [ ] Bảo vệ URL như secret tạm thời; không log hoặc gửi về client.
- [ ] Theo dõi giới hạn 5 lần sử dụng trong 30 phút cho mỗi URL.
- [ ] Chọn rõ `ephemeral`, `in_channel`, `replace_original` hoặc `delete_original`.
- [ ] Dùng `chat.update` cho message app quản lý lâu dài sau cửa sổ response URL.
- [ ] Dùng `chat.postMessage` cho message mới hoặc thread reply.
- [ ] Lưu `channel` và `ts` của message gốc khi cần cập nhật lâu dài.
- [ ] Xử lý timeout/UNKNOWN và tránh retry mù tạo phản hồi trùng.
- [ ] Kiểm tra quyền user đối với hành động nghiệp vụ, không chỉ chữ ký Slack.
- [ ] Kiểm thử nhiều người bấm cùng action và cập nhật đồng thời.

## 20. Kiểm thử response URL và cập nhật message

Unit test cho signature verifier:

- Chữ ký đúng và timestamp mới được chấp nhận.
- Chữ ký sai bị từ chối.
- Timestamp quá cũ hoặc sai định dạng bị từ chối.
- Raw body thay đổi một byte làm chữ ký không còn hợp lệ.
- So sánh chữ ký dùng constant-time comparison.

Unit test cho interaction handler:

- Payload có `response_url` hợp lệ được lưu tạm và ACK nhanh.
- Payload không có `response_url` đi theo nhánh Web API hoặc được từ chối theo loại action.
- User không có quyền không thể claim incident.
- Request trùng không thực hiện nghiệp vụ hai lần.
- Response URL không xuất hiện trong log hoặc metric.

Unit test cho response client:

- `replace_original` tạo đúng JSON và POST tới URL đã xác minh.
- `delete_original` không đồng thời được gửi với `replace_original`.
- `response_type` chỉ dùng cho phản hồi mới phù hợp.
- Host không nằm trong allowlist hoặc scheme không phải HTTPS bị từ chối.
- HTTP 4xx/5xx được phân loại; timeout chuyển trạng thái `UNKNOWN`.
- Bộ đếm không cho phép quá 5 lần sử dụng trong 30 phút.
- URL hết hạn không được sử dụng lại.

Integration test:

- Gửi tương tác thử trong workspace phát triển.
- Xác nhận ACK tới Slack trong thời hạn yêu cầu.
- Kiểm tra ephemeral response chỉ hiển thị cho người bấm.
- Kiểm tra in-channel response hiển thị trong channel.
- Kiểm tra replace original thay đúng message liên quan.
- Sau khi cửa sổ response URL hết hạn, xác nhận `chat.update` dùng message reference đã lưu.
- Kiểm tra bot chỉ cập nhật message mà identity của nó có quyền quản lý.

Không dùng response URL production trong test tự động; URL là capability tạm thời và có giới hạn số lần sử dụng. Dùng mock server hoặc workspace thử nghiệm với interaction mới cho mỗi test.

`response_url` là cách phản hồi nhanh, gắn với một tương tác cụ thể. Khi hiểu rõ phạm vi message, thời hạn và số lần sử dụng, ứng dụng có thể dùng nó để cập nhật message gốc hoặc trả lời người bấm một cách chính xác. Với vòng đời dài hơn, hãy lưu message reference và chuyển sang Slack Web API; với message mới hoặc thread reply, dùng `chat.postMessage`. Kết hợp xác thực chữ ký, ACK nhanh, bảo vệ URL và kiểm soát retry giúp hệ thống Java/Spring xử lý tương tác Slack an toàn, đúng ngữ cảnh và không tạo thông báo trùng.
