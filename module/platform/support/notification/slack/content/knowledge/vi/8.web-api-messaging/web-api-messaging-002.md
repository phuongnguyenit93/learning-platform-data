# Authorization Bearer token và gửi JSON

## 1. Cách Slack Web API xác thực request

Slack Web API sử dụng HTTPS để nhận các request từ ứng dụng. Với bot token, ứng dụng gửi token trong HTTP header `Authorization` theo chuẩn Bearer:

```http
Authorization: Bearer xoxb-your-bot-token
```

Token đại diện cho bot user của một Slack app installation trong workspace. Slack dùng token và các OAuth scope đã được cấp để xác định request được phép thực hiện thao tác nào. Với chức năng gửi message bằng `chat.postMessage`, bot thường cần scope `chat:write` và phải có quyền truy cập conversation đích.

Không đặt token trong URL query string, nội dung JSON, tên channel hoặc message. Header Authorization là vị trí dành cho thông tin xác thực. Request phải dùng HTTPS để bảo vệ token và payload trên đường truyền.

## 2. Endpoint và cấu trúc request `chat.postMessage`

Để gửi message bằng Web API, ứng dụng gọi endpoint:

```text
POST https://slack.com/api/chat.postMessage
```

Request gửi dưới dạng JSON với header `Content-Type: application/json`. Một payload tối thiểu gồm `channel` và `text`:

```http
POST /api/chat.postMessage HTTP/1.1
Host: slack.com
Authorization: Bearer xoxb-your-bot-token
Content-Type: application/json; charset=utf-8

{
  "channel": "C012ABCDEF",
  "text": "[ALERT] billing-api is experiencing elevated errors"
}
```

Trong ví dụ, `C012ABCDEF` là channel ID minh họa. Trong ứng dụng thực tế, lấy channel ID từ cấu hình định tuyến đã được phê duyệt. Không dựa vào channel name để định danh ổn định vì tên có thể thay đổi.

Các trường thường dùng:

| Trường JSON | Vai trò |
|---|---|
| `channel` | ID của channel hoặc conversation nhận message |
| `text` | Nội dung văn bản chính hoặc nội dung dự phòng cho message có blocks |
| `blocks` | Danh sách thành phần Block Kit để trình bày message có cấu trúc |
| `thread_ts` | `ts` của message gốc nếu gửi reply vào thread |
| `reply_broadcast` | Khi được hỗ trợ và đặt `true`, reply được đưa thêm ra luồng chính của channel |
| `unfurl_links` | Điều khiển việc Slack mở rộng bản xem trước liên kết |
| `unfurl_media` | Điều khiển việc Slack mở rộng bản xem trước nội dung media |

Chỉ gửi các trường cần thiết cho use case. Khi gửi reply, phải dùng `thread_ts` của message gốc đã lưu; không dùng `ts` của reply gần nhất làm parent timestamp.

## 3. Bearer token khác với Incoming Webhook URL

Bearer token và Incoming Webhook URL là hai cách xác thực khác nhau:

| Cơ chế | Cách gửi thông tin xác thực | Đích nhận |
|---|---|---|
| Slack Web API | Header `Authorization: Bearer <token>` | Thường truyền channel ID trong JSON request |
| Incoming Webhooks | URL webhook bí mật được Slack cấp | URL gắn với channel đã cấu hình |

Với Web API, token được gửi trong header và ứng dụng có thể gọi nhiều phương thức API tùy scope được cấp. Với Incoming Webhooks, ứng dụng POST payload đến webhook URL; URL đó tự nó là bí mật cho phép gửi đến đích đã cấu hình. Không gửi bot token vào URL webhook hoặc coi webhook URL là bot token.

Nếu hệ thống chỉ cần gửi message đơn giản đến một channel cố định, Incoming Webhooks có thể đủ. Nếu cần định tuyến linh hoạt, gửi vào thread, lấy `ts` trong phản hồi hoặc dùng thêm các thao tác API, Web API thường phù hợp hơn.

## 4. Ví dụ gửi JSON bằng `curl`

Có thể thử endpoint bằng `curl` trong môi trường phát triển. Lưu token vào biến môi trường `SLACK_BOT_TOKEN` trước khi chạy:

```bash
curl -X POST "https://slack.com/api/chat.postMessage" \
  -H "Authorization: Bearer ${SLACK_BOT_TOKEN}" \
  -H "Content-Type: application/json; charset=utf-8" \
  --data '{
    "channel": "C012ABCDEF",
    "text": "Test message from support notification service"
  }'
```

Không thay placeholder bằng token thật rồi commit lệnh vào script, tài liệu hoặc ticket. Một số môi trường lưu lịch sử lệnh; hãy chọn cách truyền secret phù hợp với môi trường và tránh in biến môi trường ra terminal log.

Phản hồi thành công thường có envelope JSON với `ok: true`, `channel` và `ts`:

```json
{
  "ok": true,
  "channel": "C012ABCDEF",
  "ts": "1733834700.000200",
  "message": {
    "type": "message",
    "text": "Test message from support notification service",
    "ts": "1733834700.000200"
  }
}
```

`ts` là định danh message do Slack cấp. Lưu nguyên chuỗi này cùng channel ID nếu ứng dụng cần cập nhật message hoặc tiếp tục thread.

## 5. Xây dựng JSON an toàn trong Java/Spring

Không nên tự ghép chuỗi JSON bằng nối chuỗi. Nội dung message có thể chứa dấu ngoặc kép, dấu xuống dòng, dấu gạch chéo hoặc ký tự Unicode; việc escape thủ công dễ tạo JSON không hợp lệ hoặc làm sai nội dung. Hãy dùng Jackson hoặc thư viện JSON tương đương để serialize object thành JSON.

Ví dụ DTO cho request và response:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import com.fasterxml.jackson.annotation.JsonInclude;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record SlackPostMessageRequest(
    String channel,
    String text,
    @JsonProperty("thread_ts") String threadTs
) {}

public record SlackPostMessageResponse(
    boolean ok,
    String channel,
    String ts,
    String error
) {}
```

Các DTO trên là mô hình rút gọn cho bài học. Response thực tế có thể chứa thêm `message`, `warning`, `response_metadata` hoặc trường khác. Nếu cần sử dụng thêm dữ liệu, hãy mở rộng DTO tương ứng và xử lý trường tùy chọn.

### Gửi bằng Spring `RestClient`

Với Spring Framework 6.1 trở lên, `RestClient` cung cấp API đồng bộ để gửi HTTP request. Ví dụ:

```java
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

public class SlackWebApiClient {
    private final RestClient restClient;

    public SlackWebApiClient(String botToken) {
        this.restClient = RestClient.builder()
            .baseUrl("https://slack.com/api")
            .defaultHeader(
                "Authorization",
                "Bearer " + botToken
            )
            .defaultHeader(
                "Content-Type",
                MediaType.APPLICATION_JSON_VALUE
            )
            .build();
    }

    public SlackPostMessageResponse postMessage(
            SlackPostMessageRequest request) {
        SlackPostMessageResponse response = restClient.post()
            .uri("/chat.postMessage")
            .contentType(MediaType.APPLICATION_JSON)
            .body(request)
            .retrieve()
            .body(SlackPostMessageResponse.class);

        if (response == null) {
            throw new IllegalStateException("Slack returned an empty response");
        }

        if (!response.ok()) {
            throw new IllegalStateException(
                "Slack API error: " + response.error()
            );
        }

        return response;
    }
}
```

Spring sử dụng message converter và Jackson để serialize DTO thành JSON. Header Authorization được đặt ở client; do đó cần tạo client bằng token đúng installation và không chia sẻ client có token production cho tác vụ staging.

Ví dụ gọi:

```java
SlackPostMessageRequest request = new SlackPostMessageRequest(
    "C012ABCDEF",
    "[SEV-2] billing-api has elevated errors",
    null
);

SlackPostMessageResponse response = client.postMessage(request);
String rootTs = response.ts();
```

Với reply, truyền `rootTs` vào trường `threadTs`:

```java
SlackPostMessageRequest reply = new SlackPostMessageRequest(
    "C012ABCDEF",
    "Investigation is in progress.",
    rootTs
);
```

Trong code production, nên dùng exception riêng cho lỗi xác thực, lỗi quyền, lỗi channel, rate limit và lỗi mạng thay vì gom mọi trường hợp vào `IllegalStateException`. Phần xử lý retry cần dựa trên loại lỗi và trạng thái request.

## 6. Gửi JSON có Block Kit

Khi cần nội dung có cấu trúc, request JSON có thể chứa `blocks`. `text` vẫn hữu ích làm nội dung dự phòng cho thông báo hoặc client không hiển thị đầy đủ blocks. Ví dụ payload rút gọn:

```json
{
  "channel": "C012ABCDEF",
  "text": "[SEV-2] billing-api error rate increased",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Billing API alert"
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "mrkdwn",
          "text": "*Environment*\nproduction"
        },
        {
          "type": "mrkdwn",
          "text": "*Severity*\nSEV-2"
        }
      ]
    }
  ]
}
```

Payload minh họa cần tuân thủ cấu trúc Block Kit của Slack. Hãy kiểm tra giới hạn block, độ dài text và loại phần tử được hỗ trợ bởi phương thức gửi. Nội dung `text` và từng block đều cần được làm sạch; không đưa token, dữ liệu cá nhân hoặc stack trace thô vào JSON.

Nếu dùng DTO Java cho blocks, có thể tạo các kiểu dữ liệu riêng hoặc dùng builder của Slack Java SDK. Cách này giảm lỗi cấu trúc so với việc tạo map lồng nhau bằng tay và giúp IDE hỗ trợ kiểu dữ liệu tốt hơn.

## 7. Đọc và diễn giải phản hồi API

Không nên chỉ kiểm tra HTTP status. Slack API thường trả về một JSON envelope có trường `ok`. Một request có thể nhận HTTP 200 nhưng `ok` là `false`, ví dụ token thiếu quyền hoặc channel không hợp lệ.

Ví dụ lỗi ở cấp API:

```json
{
  "ok": false,
  "error": "missing_scope",
  "needed": "chat:write",
  "provided": "channels:read"
}
```

Ứng dụng cần kiểm tra cả:

1. Lỗi ở tầng truyền tải HTTP, chẳng hạn timeout, lỗi TLS hoặc HTTP 5xx.
2. HTTP status và header phản hồi, đặc biệt `Retry-After` khi Slack trả về HTTP 429.
3. Trường `ok` trong JSON body.
4. Trường `error` và các metadata liên quan nếu `ok` là `false`.
5. `channel` và `ts` nếu thao tác gửi thành công.

Không giả định response luôn có `error`, `channel` hoặc `ts`. Chỉ đọc `channel` và `ts` sau khi xác nhận `ok: true`; xử lý trường tùy chọn một cách an toàn.

## 8. Các lỗi xác thực và quyền thường gặp

| Mã lỗi | Ý nghĩa thường gặp | Hướng xử lý |
|---|---|---|
| `invalid_auth` | Token không hợp lệ hoặc không được chấp nhận | Kiểm tra secret, installation và workspace; xác minh token đã bị thu hồi hay chưa |
| `token_revoked` | Token đã bị thu hồi | Cập nhật installation hoặc secret theo quy trình OAuth; không retry liên tục với token cũ |
| `missing_scope` | Token không có scope cần thiết | Đối chiếu API và scope; yêu cầu người quản trị chấp thuận lại nếu cần |
| `not_in_channel` | Bot chưa tham gia channel hoặc không có quyền truy cập theo yêu cầu | Mời bot vào channel hoặc điều chỉnh quyền truy cập phù hợp |
| `channel_not_found` | Channel ID không tồn tại trong phạm vi token hoặc không thể truy cập | Kiểm tra workspace, channel ID và cấu hình định tuyến |
| `is_archived` | Channel đã được lưu trữ | Vô hiệu hóa route hoặc chuyển sang đích đã được phê duyệt |
| HTTP 429 | Request bị giới hạn tốc độ | Tuân thủ `Retry-After` và điều tiết lưu lượng |

Không ghi token hoặc toàn bộ header Authorization vào log khi xử lý lỗi. Có thể log mã lỗi, HTTP status, request correlation ID và channel ID theo chính sách log của tổ chức.

## 9. Retry và xử lý timeout

Nếu Slack trả về HTTP 429, hãy đọc `Retry-After` và đợi ít nhất khoảng thời gian được yêu cầu trước khi thử lại. Không dùng một khoảng chờ cố định ngắn hơn giá trị Slack trả về. Với lỗi tạm thời như một số HTTP 5xx hoặc lỗi mạng, có thể retry bằng exponential backoff, jitter và giới hạn số lần thử.

Timeout có một điểm khó: ứng dụng có thể không nhận được response dù Slack đã xử lý request và tạo message. Nếu gửi lại ngay, channel có thể xuất hiện hai message giống nhau. Vì vậy:

- Gắn một `event_id` hoặc `incident_id` nội bộ cho mỗi sự kiện.
- Lưu trạng thái attempt, thời điểm gửi và kết quả đã biết.
- Không tạo một message gốc mới chỉ vì client timeout mà chưa đánh giá khả năng request trước đã thành công.
- Nếu Slack trả về thành công, lưu `channel` và `ts` để tiếp tục thread.
- Đưa trường hợp không xác định được kết quả vào quy trình đối soát hoặc xử lý có giới hạn.

Slack Web API không nên được giả định là hỗ trợ một idempotency key tùy ý cho `chat.postMessage`. Chống gửi trùng cần được thiết kế ở tầng ứng dụng và hàng đợi, không chỉ thêm một trường tự đặt vào JSON rồi kỳ vọng Slack loại trùng.

## 10. Bảo vệ Bearer token trong Java/Spring

Bot token có thể cho phép thực hiện các hành động thay mặt bot theo scope được cấp. Nếu token bị lộ, người khác có thể sử dụng những quyền đó. Hãy áp dụng các nguyên tắc sau:

- Lưu token trong secret manager hoặc kho bí mật của nền tảng triển khai.
- Đọc token từ cấu hình runtime; không hard-code trong source code hoặc Docker image.
- Không commit file `.env` chứa token vào Git.
- Không ghi header Authorization, token hoặc webhook URL vào log, exception, tracing attribute hay metric label.
- Không gửi token đến trình duyệt, mobile client hoặc frontend.
- Dùng token riêng cho staging và production; giới hạn người và service account được đọc secret.
- Xoay vòng hoặc thu hồi token khi nghi ngờ lộ lọt và cập nhật installation theo quy trình Slack.
- Dùng HTTPS và kiểm tra cấu hình TLS của HTTP client.

Ví dụ cấu hình Spring:

```yaml
slack:
  api:
    base-url: https://slack.com/api
    bot-token: ${SLACK_BOT_TOKEN}
```

File cấu hình trên chỉ tham chiếu biến môi trường; giá trị token thật được cung cấp bởi môi trường triển khai hoặc secret manager. Tránh bật log request/response body ở production nếu payload có thể chứa thông tin nhạy cảm.

## 11. Kiểm thử request và response

Có thể kiểm thử lớp Web API mà không gọi Slack thật bằng cách mock HTTP server hoặc mock `RestClient` ở ranh giới thích hợp. Các trường hợp quan trọng gồm:

1. Request dùng đúng endpoint, method POST và `Content-Type: application/json`.
2. Header có dạng `Authorization: Bearer ...`; token không xuất hiện trong body hoặc URL.
3. JSON serialize đúng ký tự Unicode, dấu ngoặc kép và xuống dòng trong message.
4. Response `ok: true` trả về `channel` và `ts` được lưu nguyên vẹn.
5. HTTP 200 nhưng `ok: false` được xử lý như lỗi API.
6. HTTP 429 đọc `Retry-After` và không retry sớm hơn thời điểm cho phép.
7. HTTP 5xx và timeout tuân thủ retry policy có giới hạn.
8. Response thiếu trường tùy chọn không làm ứng dụng phát sinh lỗi null ngoài dự kiến.
9. Log không chứa token hoặc payload nhạy cảm.

Trong kiểm thử tích hợp với workspace thật, dùng app và channel thử nghiệm, token có quyền tối thiểu, message không chứa dữ liệu nhạy cảm và xác nhận kết quả trong Slack. Không chạy thử bằng token production hoặc channel cảnh báo thật nếu chưa có quy trình cho phép.

## 12. Ví dụ luồng gửi hoàn chỉnh

Giả sử `support-api` phát hiện một tác vụ xử lý yêu cầu thất bại. Notification service tạo sự kiện có `event_id`, mức độ, dịch vụ và môi trường. Router chọn channel ID từ cấu hình. Slack adapter tạo DTO, serialize thành JSON và gọi `chat.postMessage` với Bearer token.

Nếu response có `ok: true`, ứng dụng lưu `channel` và `ts` cùng `event_id`. Khi có cập nhật, ứng dụng gửi request mới với `thread_ts` bằng `ts` của message gốc. Nếu response là `missing_scope`, nhóm kiểm tra OAuth scope; nếu là 429, adapter tuân thủ `Retry-After`; nếu timeout, trạng thái attempt được giữ để tránh gửi message gốc trùng lặp.

```mermaid
flowchart TD
    A[Su kien ung dung] --> B[Notification service]
    B --> C[Chon channel ID]
    C --> D[Tao DTO va serialize JSON]
    D --> E[POST chat.postMessage]
    E --> F[Authorization Bearer token]
    E --> G[Slack API]
    G --> H{ok?}
    H -->|Yes| I[Luu channel va ts]
    H -->|No| J[Phan loai API error]
    J --> K[Retry co gioi han hoac sua cau hinh]
```

Khi triển khai, hãy tách lớp tạo message, lớp xác thực, HTTP client và xử lý response để dễ kiểm thử. Request JSON cần được serialize bằng thư viện, Bearer token phải được bảo vệ trong header và mọi response phải được kiểm tra cả trạng thái HTTP lẫn trường `ok` của Slack.

## 13. Những lỗi thường gặp

- **Đặt token trong query string:** dễ lộ qua access log, proxy log hoặc lịch sử URL; dùng Authorization header.
- **Gửi token trong JSON body:** không đúng vị trí xác thực của Slack Web API; giữ token trong Bearer header.
- **Quên `Content-Type: application/json`:** Slack không thể diễn giải body theo định dạng mong muốn; đặt content type chính xác.
- **Tự ghép chuỗi JSON:** dễ lỗi escape và làm hỏng ký tự Unicode; serialize DTO bằng Jackson hoặc SDK.
- **Chỉ kiểm tra HTTP 200:** Slack có thể trả `ok: false` trong body; phải kiểm tra envelope JSON.
- **Coi Incoming Webhook URL là Bearer token:** hai cơ chế xác thực khác nhau và có cách gọi khác nhau.
- **Ghi Authorization header vào log:** làm lộ thông tin xác thực; che hoặc loại bỏ header nhạy cảm.
- **Retry ngay khi timeout:** có thể tạo message trùng nếu Slack đã xử lý request; cần trạng thái attempt và chống trùng ở tầng ứng dụng.
- **Bỏ qua `Retry-After`:** có thể tiếp tục bị rate limit; tôn trọng thời gian chờ Slack trả về.
- **Không lưu `ts` sau khi gửi thành công:** khiến việc tiếp tục thread hoặc cập nhật message khó thực hiện và có thể dẫn đến đọc history không cần thiết.

Với ứng dụng Java/Spring, hãy gửi request qua HTTPS, đặt bot token trong `Authorization: Bearer`, serialize payload bằng JSON mapper, kiểm tra cả HTTP status lẫn `ok`, rồi lưu `channel` và `ts` sau khi gửi thành công. Đây là nền tảng để xây dựng lớp Slack adapter an toàn và có thể mở rộng cho thread, Block Kit, retry và định tuyến người nhận.
