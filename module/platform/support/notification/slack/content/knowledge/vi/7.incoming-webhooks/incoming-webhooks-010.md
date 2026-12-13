# Gửi bằng HTTP client Java hoặc `Slack.send` trong Java Slack SDK

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring có thể gửi cảnh báo một chiều đến Slack bằng Incoming Webhooks. Slack cấp một webhook URL gắn với đích nhận đã cấu hình; ứng dụng gửi HTTP `POST` với payload JSON tới URL đó. Có thể thực hiện request bằng HTTP client có sẵn trong Java hoặc dùng phương thức `Slack.send` của Slack Java SDK.

Incoming Webhooks phù hợp khi đích gửi tương đối cố định và ứng dụng chỉ cần phát thông báo. URL webhook vừa xác định đích nhận vừa đóng vai trò credential để gửi tin. Vì vậy, cần quản lý URL như secret, đặt timeout, kiểm tra response và kiểm soát retry. Nếu cần chọn channel động, nhận metadata tin nhắn hoặc điều khiển conversation bằng nhiều API, hãy cân nhắc Slack Web API với bot token.

## Chuẩn bị Incoming Webhook

Trước khi viết mã, cần có Slack app và webhook URL được cấp cho app:

1. Tạo hoặc mở Slack app do nhóm quản lý.
2. Bật tính năng **Incoming Webhooks** trong cấu hình app.
3. Cài đặt hoặc cài đặt lại app vào workspace theo quy trình phê duyệt của tổ chức.
4. Tạo Incoming Webhook và chọn channel nhận thông báo.
5. Lưu URL do Slack cấp vào secret manager hoặc biến môi trường của môi trường triển khai.

Mỗi webhook URL được gắn với một cấu hình đích nhận. Trong Slack app hiện đại, không nên giả định rằng gửi trường `channel` trong payload sẽ chuyển webhook sang channel khác. Muốn thay đổi đích gửi, hãy quản lý một webhook URL khác đã được cấp cho đích đó hoặc dùng Web API với channel ID.

Webhook URL thường có dạng URL HTTPS do Slack cung cấp. Không tự ghép URL từ team ID, channel ID hoặc token. Không đưa URL vào Git, file cấu hình được commit, ticket, log, exception message hay dữ liệu telemetry. Người có URL có thể gửi tin tới đích được liên kết với webhook.

## Payload JSON cơ bản

Payload đơn giản nhất chứa trường `text`:

```json
{
  "text": "Cảnh báo: dịch vụ payment đang gặp lỗi."
}
```

Slack nhận payload qua HTTP `POST` với `Content-Type: application/json`. Có thể bổ sung `blocks` để trình bày nội dung bằng Block Kit. Khi dùng blocks, nên cung cấp `text` làm nội dung dự phòng phù hợp cho thông báo và các bề mặt hiển thị không render đầy đủ blocks.

Incoming Webhooks hỗ trợ gửi tin vào thread nếu payload có `thread_ts` là timestamp của tin nhắn gốc trong cùng conversation. Ứng dụng phải lấy timestamp đó từ một nguồn đã biết, chẳng hạn event hoặc response của Web API. Response của Incoming Webhook không trả về timestamp của tin vừa gửi để ứng dụng dùng làm mốc thread tiếp theo.

## Gửi bằng HTTP client có sẵn trong Java

Từ Java 11, có thể dùng `java.net.http.HttpClient`. Cách này cho phép kiểm soát timeout, request header, status code và response body mà không cần thêm thư viện HTTP riêng. Dùng Jackson `ObjectMapper` để serialize payload; không ghép JSON bằng nối chuỗi vì nội dung có thể chứa dấu nháy, dấu xuống dòng hoặc ký tự Unicode.

Ví dụ sau minh họa gửi text bằng Java 11 trở lên:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Map;

public final class SlackWebhookSender {
    private final HttpClient httpClient;
    private final ObjectMapper objectMapper;
    private final URI webhookUri;

    public SlackWebhookSender(ObjectMapper objectMapper, URI webhookUri) {
        this.httpClient = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .build();
        this.objectMapper = objectMapper;
        this.webhookUri = webhookUri;
    }

    public void sendText(String text) throws IOException, InterruptedException {
        String json = objectMapper.writeValueAsString(Map.of("text", text));

        HttpRequest request = HttpRequest.newBuilder(webhookUri)
            .timeout(Duration.ofSeconds(5))
            .header("Content-Type", "application/json; charset=utf-8")
            .POST(HttpRequest.BodyPublishers.ofString(json, StandardCharsets.UTF_8))
            .build();

        HttpResponse<String> response = httpClient.send(
            request,
            HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        boolean accepted = response.statusCode() == 200
            && "ok".equalsIgnoreCase(response.body().trim());

        if (!accepted) {
            // Chỉ ghi status và mã lỗi đã làm sạch; tuyệt đối không ghi webhookUri.
            throw new IllegalStateException(
                "Slack webhook rejected request: HTTP " + response.statusCode()
                    + ", response=" + sanitize(response.body()));
        }
    }

    private String sanitize(String body) {
        return body == null ? "<empty>" : body.replaceAll("[\\r\\n]", " ");
    }
}
```

Đây là ví dụ minh họa phần gửi cơ bản. Trong ứng dụng production, nên dùng exception riêng cho lỗi webhook, giới hạn độ dài response được ghi log và phân loại response thành lỗi tạm thời hoặc lỗi cấu hình. Nếu không muốn đưa response body vào log, chỉ lưu status code và mã lỗi đã chuẩn hóa. Cũng cần kiểm tra cấu hình `webhookUri` được lấy từ secret đáng tin cậy, chỉ dùng HTTPS và không cho người dùng cuối truyền URL tùy ý.

Nếu cần gửi vào thread, thêm `thread_ts` vào payload trước khi serialize:

```java
Map<String, Object> payload = Map.of(
    "text", "Cập nhật: bản vá đã được triển khai.",
    "thread_ts", rootMessageTimestamp
);
String json = objectMapper.writeValueAsString(payload);
```

`rootMessageTimestamp` phải thuộc đúng conversation mà webhook gắn với. Nếu timestamp không có hoặc không chắc chắn, hãy gửi một thông báo mới hoặc dùng Web API để quản lý thread. Không truyền channel ID vào `thread_ts`.

## Gửi bằng `Slack.send` trong Slack Java SDK

Slack Java SDK cung cấp phương thức `Slack.send` để gửi `WebhookPayload` tới Incoming Webhook URL. SDK đảm nhiệm việc tạo và gửi request HTTP, nhờ đó mã ứng dụng không cần tự quản lý serialization và HTTP call cho trường hợp cơ bản.

Ví dụ gửi một thông báo text:

```java
import com.slack.api.Slack;
import com.slack.api.webhook.WebhookPayload;
import com.slack.api.webhook.WebhookResponse;
import java.io.IOException;

public final class SlackSdkWebhookSender {
    private final String webhookUrl;

    public SlackSdkWebhookSender(String webhookUrl) {
        this.webhookUrl = webhookUrl;
    }

    public void sendText(String text) throws IOException {
        WebhookPayload payload = WebhookPayload.builder()
            .text(text)
            .build();

        WebhookResponse response = Slack.getInstance().send(webhookUrl, payload);
        if (response.getCode() != 200 || !"ok".equalsIgnoreCase(response.getBody().trim())) {
            throw new IllegalStateException(
                "Slack webhook rejected request: HTTP " + response.getCode());
        }
    }
}
```

`Slack.send` là lời gọi đồng bộ trong ví dụ này và có thể ném `IOException` khi gửi thất bại ở tầng truyền tải. Ví dụ cũng kiểm tra HTTP status và body trả về để không coi mọi response là thành công. Hãy kiểm tra API của phiên bản Slack Java SDK đang dùng để xác nhận các kiểu payload, accessor và cơ chế timeout tương ứng. Bao quanh lời gọi bằng lớp adapter của ứng dụng để chuẩn hóa lỗi, log correlation ID và áp dụng retry có giới hạn; không đưa webhook URL vào exception hoặc log.

Nếu payload có Block Kit, tạo danh sách layout blocks bằng các kiểu của Slack SDK rồi truyền vào `WebhookPayload` theo API phiên bản đang sử dụng. Vẫn nên có `text` dự phòng để nội dung cảnh báo có thể được hiểu khi blocks không được hiển thị đầy đủ. Không cần dùng bot token chỉ để gửi Incoming Webhook; webhook URL là thông tin xác thực riêng của cơ chế này.

## Đưa webhook URL vào cấu hình Spring

Không hard-code URL trong constructor hoặc commit giá trị thật vào `application.yml`. Chỉ khai báo tên biến môi trường hay tham chiếu secret:

```yaml
notification:
  slack:
    incoming-webhook-url: ${SLACK_INCOMING_WEBHOOK_URL}
```

Spring có thể ánh xạ cấu hình qua `@ConfigurationProperties`:

```java
import java.net.URI;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "notification.slack")
public record SlackWebhookProperties(URI incomingWebhookUrl) {}
```

Đăng ký properties bằng `@ConfigurationPropertiesScan` hoặc cơ chế cấu hình tương ứng trong ứng dụng. Inject `SlackWebhookProperties` vào sender khi khởi tạo. Trong môi trường production, giá trị biến môi trường nên được cung cấp từ secret manager của nền tảng triển khai; phân tách webhook URL giữa dev, staging và production.

Nếu có nhiều channel cố định, có thể lưu một webhook URL cho từng route trong secret store và ánh xạ tên route nội bộ sang secret tương ứng. Không lấy URL từ payload HTTP của người dùng hoặc dữ liệu bên ngoài rồi gửi trực tiếp, vì điều đó có thể biến sender thành một điểm gửi request tới URL tùy ý.

## Xử lý response và lỗi gửi

Khi request thành công, Incoming Webhook thường trả HTTP `200` cùng nội dung `ok`. Khi thất bại, Slack có thể trả status HTTP và chuỗi lỗi mô tả nguyên nhân. Một số lỗi có thể gặp:

| Response hoặc mã lỗi | Ý nghĩa thường gặp | Hướng xử lý |
| --- | --- | --- |
| HTTP `200`, body `ok` | Slack chấp nhận payload | Đánh dấu lần gửi thành công |
| `invalid_payload` hoặc `no_text` | Payload không hợp lệ hoặc thiếu nội dung phù hợp | Sửa schema và validate trước khi gửi |
| `invalid_token` hoặc `no_active_hooks` | Webhook URL không hợp lệ, đã bị thu hồi hoặc không còn hoạt động | Kiểm tra cấu hình secret và tạo/cấp lại webhook theo quy trình quản trị |
| `channel_not_found` | Đích webhook không còn khả dụng hoặc cấu hình liên kết gặp vấn đề | Xác minh webhook và channel với người quản trị; không tự chuyển đích |
| `action_prohibited` | Chính sách workspace hoặc tổ chức chặn thao tác | Kiểm tra chính sách và quyền của workspace admin |
| HTTP `429` | Slack đang áp dụng rate limit | Tôn trọng `Retry-After` nếu response cung cấp và retry có giới hạn |
| HTTP `5xx` hoặc lỗi mạng | Sự cố tạm thời có thể xảy ra ở đường truyền hoặc dịch vụ | Retry có backoff và jitter, giới hạn số lần thử |

Mã lỗi cụ thể có thể thay đổi theo loại webhook và trạng thái workspace. Hãy lưu status code, mã lỗi đã chuẩn hóa, route nội bộ và correlation ID để chẩn đoán. Không log nguyên URL, token hoặc toàn bộ payload nếu payload có dữ liệu nhạy cảm.

Timeout cần được xử lý thận trọng: Slack có thể đã nhận và đăng tin nhưng response bị mất trên đường về. Nếu gửi lại ngay, channel có thể nhận hai thông báo giống nhau. Với cảnh báo quan trọng, hãy gắn event ID/correlation ID vào dữ liệu nghiệp vụ, lưu trạng thái gửi và dùng retry có giới hạn; Incoming Webhooks không cung cấp cơ chế idempotency chung để tự loại bỏ mọi bản gửi trùng.

## Chọn retry theo loại lỗi

Không retry mọi lỗi theo cùng một chính sách:

- Lỗi payload hoặc cấu hình như `invalid_payload`, `no_text`, `invalid_token` cần sửa dữ liệu hoặc secret trước khi gửi lại.
- HTTP `429` cần đợi theo `Retry-After` nếu có, rồi thử lại với giới hạn.
- Lỗi `5xx` và một số lỗi mạng có thể retry bằng exponential backoff có jitter.
- Timeout sau khi gửi cần cân nhắc nguy cơ duplicate; kiểm tra trạng thái nghiệp vụ hoặc dùng quy trình đối soát trước khi phát lại cảnh báo quan trọng.
- Khi vượt số lần thử, đưa thông báo vào hàng đợi xử lý lỗi hoặc dead-letter queue và phát tín hiệu vận hành.

Ví dụ chính sách có thể bắt đầu với tối đa ba lần thử cho lỗi tạm thời, mỗi lần tăng khoảng chờ và thêm jitter. Đây chỉ là giá trị minh họa; cần điều chỉnh theo SLA, mức độ khẩn cấp và rate limit thực tế. Không retry đồng bộ vô hạn trong request thread của ứng dụng web.

## Incoming Webhook, Block Kit và giới hạn định tuyến

Webhook payload có thể chứa `text`, `blocks` và một số thuộc tính message được Slack hỗ trợ. Block Kit giúp cảnh báo có cấu trúc hơn, chẳng hạn tiêu đề, trạng thái, trường thông tin và nút mở runbook. Tuy nhiên, button chỉ hiển thị giao diện; để nhận và xử lý thao tác, Slack app cần bật interactivity và có endpoint xử lý payload theo cơ chế xác minh chữ ký.

Webhook URL đã gắn với channel nhận. Nếu cần định tuyến đến nhiều channel theo tenant, severity hoặc môi trường, hãy chọn webhook URL tương ứng từ route store đã được quản trị viên cấu hình. Nếu cần truy vấn conversation, gửi DM, sử dụng channel ID động hoặc nhận timestamp response để nối thread, Web API `chat.postMessage` với bot token thường phù hợp hơn.

Incoming Webhook không trả về đầy đủ metadata tin nhắn như Web API. Nếu quy trình phải lưu timestamp của tin mới gửi, truy vấn message sau khi gửi hoặc nối nhiều phản hồi theo thread, hãy cân nhắc chuyển luồng đó sang Web API. Đừng giả định body `ok` chứa channel ID hoặc timestamp.

## Kiểm thử sender

Nên kiểm thử logic serialization và xử lý response độc lập với Slack, sau đó kiểm thử tích hợp trong workspace thử nghiệm:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Text chứa dấu nháy, xuống dòng và Unicode | JSON hợp lệ, nội dung đến Slack không bị hỏng |
| Payload Block Kit có `text` dự phòng | Slack hiển thị blocks và nội dung dự phòng phù hợp |
| HTTP `200` với body `ok` | Sender đánh dấu thành công |
| HTTP `400` với `invalid_payload` | Không retry tự động; ghi nhận lỗi dữ liệu |
| HTTP `429` kèm `Retry-After` | Sender chờ đúng khoảng thời gian trước lần thử lại |
| HTTP `5xx` | Retry có giới hạn và backoff |
| Timeout sau khi request được gửi | Trạng thái được đánh dấu chưa xác định; tránh phát lại mù quáng |
| Webhook URL thiếu hoặc sai | Báo lỗi cấu hình mà không lộ giá trị URL |
| Route chọn webhook của môi trường khác | Kiểm thử thất bại trước khi gửi tới Slack |
| Log khi gửi lỗi | Không chứa webhook URL, token hoặc payload nhạy cảm |

Với HTTP client, có thể mock `HttpClient` hoặc tách một interface transport để kiểm tra request body, header, timeout và cách phân loại response. Với SDK, mock adapter ở tầng ứng dụng và có một số kiểm thử tích hợp thực tế để xác nhận phiên bản SDK, webhook URL và cấu hình workspace hoạt động đúng.

## Nguyên tắc triển khai

- Lấy webhook URL từ secret manager hoặc biến môi trường; không hard-code và không log URL.
- Dùng HTTPS, timeout kết nối và timeout request hữu hạn.
- Serialize payload bằng JSON library thay vì nối chuỗi thủ công.
- Kiểm tra status code và response body; không xem mọi HTTP response là thành công.
- Phân loại lỗi cấu hình, rate limit và lỗi tạm thời để quyết định retry phù hợp.
- Giảm nguy cơ gửi trùng khi timeout bằng correlation ID, trạng thái gửi và retry có kiểm soát.
- Dùng route đã được quản trị viên cấu hình; không nhận webhook URL hoặc channel đích tùy ý từ người dùng.
- Chuyển sang Web API khi cần định tuyến động, metadata phản hồi hoặc thao tác conversation nâng cao.

Gửi bằng HTTP client Java phù hợp khi cần kiểm soát chi tiết request và response. `Slack.send` phù hợp khi muốn tận dụng Slack Java SDK cho thao tác webhook cơ bản. Dù chọn cách nào, ứng dụng Java/Spring vẫn cần bảo vệ webhook URL, kiểm tra kết quả gửi và xử lý lỗi có giới hạn để cảnh báo đến đúng channel mà không gây nhiễu.
