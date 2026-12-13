# Hành trình từ sự kiện nghiệp vụ đến thông điệp trong Slack

Một thông báo Slack hữu ích bắt đầu từ một sự kiện có ý nghĩa trong ứng dụng, chẳng hạn đơn hàng chuyển sang trạng thái cần xử lý, một tác vụ nền thất bại hoặc một yêu cầu hỗ trợ sắp quá hạn. Ứng dụng cần biến sự kiện đó thành nội dung dễ hiểu, chọn đúng kênh hoặc cuộc hội thoại, gửi qua Slack và ghi nhận kết quả. Nếu chỉ gọi một HTTP endpoint ngay tại nơi phát sinh sự kiện, mã nghiệp vụ sẽ nhanh chóng bị phụ thuộc vào Slack, khó kiểm thử và dễ tạo ra thông báo trùng lặp hoặc gây nhiễu.

Trong hệ thống Java/Spring, nên xem Slack là một đích nhận thông báo nằm sau một ranh giới tích hợp rõ ràng. Luồng tổng quát là:

```mermaid
flowchart TD
    A[Su kien nghiep vu] --> B[Ung dung phat su kien]
    B --> C[Notification service]
    C --> D[Chuan hoa va tao noi dung]
    D --> E[Chinh sach dinh tuyen]
    E --> F{Kenh gui}
    F -->|Incoming Webhook| G[Webhook URL]
    F -->|Web API / Slack SDK| H[chat.postMessage]
    G --> I[Slack]
    H --> I
    I --> J[Ket qua va log giao nhan]
    J --> K{Thanh cong?}
    K -->|Khong| L[Retry co gioi han / Dead letter]
    K -->|Co| M[Cap nhat trang thai]
```

Sơ đồ mô tả các trách nhiệm chính. Tùy quy mô ứng dụng, chúng có thể nằm trong một service hoặc được tách thành các thành phần riêng. Điều quan trọng là logic nghiệp vụ không cần biết payload Slack được tạo ra như thế nào hay token được lưu ở đâu.

## 1. Bắt đầu từ sự kiện nghiệp vụ

Sự kiện mô tả điều gì đã xảy ra trong miền nghiệp vụ. Ví dụ:

- `PaymentFailed`: thanh toán thất bại và cần người vận hành kiểm tra.
- `SupportTicketEscalated`: yêu cầu hỗ trợ được nâng mức ưu tiên.
- `DeploymentCompleted`: một lần triển khai đã hoàn tất.
- `ScheduledJobFailed`: tác vụ định kỳ gặp lỗi.

Sự kiện nên chứa dữ liệu nghiệp vụ ổn định, chẳng hạn mã đối tượng, trạng thái, thời điểm, mức độ nghiêm trọng và liên kết đến trang chi tiết trong ứng dụng. Tránh đưa trực tiếp `channelId`, webhook URL hoặc bot token vào sự kiện. Đó là thông tin cấu hình tích hợp, có thể thay đổi độc lập với nghiệp vụ.

Ví dụ một sự kiện nội bộ có thể được biểu diễn bằng Java record:

```java
import java.time.Instant;

public record PaymentFailed(
    String eventId,
    String paymentId,
    String orderId,
    String reason,
    Instant occurredAt,
    String detailsUrl
) {}
```

`eventId` là định danh duy nhất của sự kiện. Nó giúp ứng dụng phát hiện cùng một sự kiện bị xử lý lại khi consumer nhận thông điệp nhiều lần hoặc khi tiến trình được khởi động lại. `detailsUrl` nên là URL do ứng dụng tạo từ dữ liệu đã xác thực; không ghép tùy tiện URL do người dùng gửi vào thông báo vận hành.

Sự kiện có thể được phát trong cùng tiến trình sau khi giao dịch nghiệp vụ thành công, hoặc được chuyển qua message broker. Với hệ thống cần bảo đảm không mất thông báo khi ứng dụng dừng đột ngột, mẫu Transactional Outbox thường phù hợp: lưu sự kiện vào bảng outbox trong cùng giao dịch cập nhật dữ liệu nghiệp vụ, sau đó một worker đọc outbox và chuyển sự kiện sang luồng thông báo. Cách này tránh tình huống giao dịch đã commit nhưng tiến trình chết trước khi gửi sự kiện.

## 2. Chuyển sự kiện thành yêu cầu thông báo

Notification service nhận sự kiện, xác định thông báo có cần gửi hay không, rồi tạo một mô hình thông báo độc lập với Slack. Mô hình này có thể chứa:

- Tiêu đề và phần nội dung chính.
- Mức độ ưu tiên hoặc loại sự kiện.
- Người nhận logic, ví dụ nhóm `support-on-call` hoặc `platform-operations`.
- Khóa định tuyến như `payment.alerts` hay `deployments`.
- Tham chiếu đến thông điệp cha nếu cần trả lời trong một thread.
- Khóa chống xử lý lặp và dữ liệu phục vụ truy vết.

Ví dụ:

```java
public record NotificationCommand(
    String eventId,
    String notificationType,
    String title,
    String message,
    String recipientKey,
    String threadTs,
    String detailsUrl
) {}
```

`recipientKey` là tên logic do ứng dụng quản lý, không phải tên channel do người dùng nhập tự do. Một cấu hình có thể ánh xạ `support-on-call` tới channel ID tương ứng theo môi trường. Nhờ đó, khi đổi channel hoặc tách nhóm trực, mã xử lý sự kiện không cần thay đổi.

Trước khi gửi, áp dụng chính sách thông báo: loại sự kiện nào được phép gửi, mức độ nào cần gửi ngay, sự kiện nào nên gộp theo khoảng thời gian và thông tin nào cần che. Một sự kiện kỹ thuật lặp lại hàng nghìn lần có thể chỉ nên tạo một cảnh báo đang mở kèm số lần tái diễn, thay vì tạo hàng nghìn tin nhắn riêng.

## 3. Chọn Incoming Webhooks hay Slack Web API

Slack cung cấp nhiều cách tích hợp. Hai lựa chọn phổ biến có mục đích khác nhau.

| Tiêu chí | Incoming Webhooks | Slack Web API |
|---|---|---|
| Cách gửi | POST JSON tới webhook URL được cấp | Gọi method API, thường là `chat.postMessage` |
| Định tuyến | Gắn với channel đã cấu hình cho webhook | Truyền channel ID trong request |
| Thread | Có thể gửi vào thread khi biết `thread_ts` | Hỗ trợ `thread_ts` trong request |
| Xác thực | Bí mật nằm trong webhook URL | Bot token hoặc token phù hợp với scope |
| Phù hợp | Cảnh báo đơn giản tới một channel cố định | Nhiều channel, thread, thao tác API và phản hồi chi tiết |

### Incoming Webhooks

Incoming Webhook phù hợp khi ứng dụng chỉ cần đẩy thông báo tới một channel đã chọn trong cấu hình Slack. Ứng dụng gửi HTTP POST với JSON payload, ví dụ:

```json
{
  "text": "Thanh toán PAY-1042 thất bại. Vui lòng kiểm tra đơn hàng ORD-8821."
}
```

Có thể bổ sung `blocks` để trình bày nội dung theo Block Kit. Webhook URL đại diện cho quyền gửi vào đích đã cấu hình, vì vậy phải được giữ bí mật. Người có URL có thể sử dụng nó để gửi thông báo tới channel tương ứng.

Webhook được gắn với cấu hình channel khi tạo. Không nên thiết kế hệ thống dựa trên giả định rằng có thể tùy ý đổi channel, tên người gửi hoặc biểu tượng bằng cách thêm các trường vào payload. Nếu cần chọn channel động theo từng sự kiện, hãy dùng Web API.

### Slack Web API

Với Web API, ứng dụng gọi method như `chat.postMessage`, truyền channel ID và nội dung. Bot token cần có scope phù hợp, thường là `chat:write`, và bot phải có quyền truy cập channel đích. Không dùng tên hiển thị của channel làm định danh bền vững; nên lưu channel ID trong cấu hình.

Ví dụ payload khái quát:

```json
{
  "channel": "C0123456789",
  "text": "Thanh toán PAY-1042 thất bại.",
  "thread_ts": "1712345678.000100"
}
```

`thread_ts` là timestamp của thông điệp cha trong Slack. Bỏ trường này nếu muốn tạo thông điệp cấp channel. Khi cần gửi vào thread, hệ thống phải có cách lưu hoặc tra cứu timestamp của thông điệp cha.

Web API trả về response JSON có trường `ok`. Khi `ok` là `false`, response thường có trường `error` mô tả lỗi ở cấp API. Vì vậy, chỉ kiểm tra HTTP status 200 là chưa đủ để kết luận gửi thành công.

### Slack SDK trong Java

Slack Java SDK cung cấp client để gọi Web API và ánh xạ request/response sang kiểu Java. Ví dụ gửi một tin nhắn bằng `chat.postMessage`:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackApiSender {
    private final MethodsClient methods;

    public SlackApiSender(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public ChatPostMessageResponse send(
        String channelId,
        String text,
        String threadTs
    ) throws Exception {
        return methods.chatPostMessage(request -> {
            request.channel(channelId).text(text);
            if (threadTs != null && !threadTs.isBlank()) {
                request.threadTs(threadTs);
            }
            return request;
        });
    }
}
```

Trong mã sản phẩm, không truyền token qua tham số do request bên ngoài kiểm soát. Hãy lấy token từ cấu hình bí mật của ứng dụng và khởi tạo client trong một bean được quản lý bởi Spring. Sau khi gọi, kiểm tra cả `response.isOk()` và mã lỗi nếu thất bại. Tên package hoặc chữ ký API có thể thay đổi theo phiên bản SDK, vì vậy cần đối chiếu với phiên bản dependency mà dự án đang khóa.

## 4. Tổ chức tích hợp trong ứng dụng Spring

Một cấu trúc dễ bảo trì thường có ba trách nhiệm:

1. `NotificationService` quyết định nội dung và thời điểm gửi.
2. `SlackMessageRouter` ánh xạ người nhận logic sang channel hoặc webhook đã cấu hình.
3. `SlackSender` thực hiện giao tiếp mạng và chuyển kết quả Slack thành kết quả nội bộ.

Có thể định nghĩa interface để nghiệp vụ không phụ thuộc vào giao thức cụ thể:

```java
public interface NotificationSender {
    SendResult send(NotificationCommand command);
}

public record SendResult(
    boolean success,
    String externalMessageTs,
    String errorCode,
    String errorMessage
) {}
```

Một implementation có thể dùng Incoming Webhook, implementation khác dùng Web API hoặc Slack SDK. Router chọn implementation và đích nhận dựa trên cấu hình. Với hệ thống nhỏ, có thể chỉ có một sender; interface vẫn hữu ích để cô lập phần phụ thuộc mạng và giúp kiểm thử service nghiệp vụ.

Ví dụ cấu hình Spring cho webhook:

```yaml
app:
  slack:
    webhook-url: ${SLACK_WEBHOOK_URL}
    connect-timeout: 2s
    read-timeout: 5s
```

Không commit URL thật vào Git. Biến môi trường trong ví dụ là cách đưa cấu hình vào ứng dụng; ở môi trường production, nên lấy bí mật từ secret manager hoặc cơ chế quản lý secret của nền tảng triển khai. Không ghi URL đầy đủ hoặc bot token vào log, exception hay thông báo lỗi.

Ví dụ sender dùng `WebClient`:

```java
import java.time.Duration;
import java.util.Map;

import org.springframework.http.MediaType;
import org.springframework.web.reactive.function.client.WebClient;
public class SlackWebhookSender {
    private final WebClient webClient;
    private final String webhookUrl;

    public SlackWebhookSender(WebClient.Builder builder, String webhookUrl) {
        this.webClient = builder.build();
        this.webhookUrl = webhookUrl;
    }

    public String send(String text) {
        return webClient.post()
            .uri(webhookUrl)
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(Map.of("text", text))
            .retrieve()
            .bodyToMono(String.class)
            .block(Duration.ofSeconds(5));
    }
}
```

Đây là ví dụ rút gọn để làm rõ request. Khi triển khai, cần cấu hình connect/read timeout tại HTTP client, xử lý status code riêng, giới hạn kích thước payload và không để `block()` chạy trên event-loop của ứng dụng reactive. Với ứng dụng Spring MVC dùng xử lý đồng bộ, có thể dùng `RestClient` hoặc một HTTP client đồng bộ phù hợp. Nếu dùng `WebClient` theo kiểu reactive, nên trả về `Mono<SendResult>` và nối tiếp luồng xử lý thay vì chặn thread.

Một bean cấu hình nên kiểm tra biến môi trường bắt buộc khi khởi động. Nếu webhook URL hoặc token thiếu, ứng dụng cần báo cấu hình không hợp lệ rõ ràng thay vì chờ tới lúc có sự kiện mới thất bại.

## 5. Tạo nội dung dễ đọc bằng Block Kit

Thông báo tốt giúp người nhận hiểu nhanh ba điều: chuyện gì đã xảy ra, mức độ cần chú ý và bước tiếp theo là gì. Với cảnh báo vận hành, nên ưu tiên thông tin có thể hành động được: mã đối tượng, môi trường, thời điểm, nguyên nhân đã biết và liên kết tới trang chi tiết.

Block Kit cho phép tổ chức nội dung thành các block như `header`, `section`, `context`, `divider` và `actions`. Ví dụ một thông báo có tiêu đề, chi tiết và nút mở trang xử lý:

```json
{
  "text": "Thanh toán PAY-1042 thất bại trong production",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Thanh toán thất bại"
      }
    },
    {
      "type": "section",
      "fields": [
        { "type": "mrkdwn", "text": "*Payment*\nPAY-1042" },
        { "type": "mrkdwn", "text": "*Order*\nORD-8821" },
        { "type": "mrkdwn", "text": "*Environment*\nproduction" },
        { "type": "mrkdwn", "text": "*Severity*\nHigh" }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Cổng thanh toán từ chối yêu cầu. Kiểm tra trạng thái giao dịch trước khi thử lại."
      }
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "text": { "type": "plain_text", "text": "Mở giao dịch" },
          "url": "https://app.example.com/payments/PAY-1042"
        }
      ]
    }
  ]
}
```

Trường `text` cấp cao nhất đóng vai trò nội dung dự phòng cho thông báo và các bề mặt không hiển thị đầy đủ block. Hãy giữ nội dung này có nghĩa ngay cả khi người nhận không thấy Block Kit. Dùng `plain_text` cho dữ liệu không cần định dạng; chỉ dùng `mrkdwn` khi thật sự cần định dạng Slack.

Nội dung động cần được kiểm soát. Không nối trực tiếp văn bản người dùng nhập vào cú pháp `mrkdwn` hoặc cú pháp mention của Slack. Chuẩn hóa độ dài, loại bỏ ký tự điều khiển không cần thiết và ngăn dữ liệu đầu vào kích hoạt mention ngoài ý muốn như `@here` hoặc `@channel`. Chỉ tạo mention người dùng hoặc nhóm từ danh sách ID đã được ứng dụng cho phép. Không đưa mật khẩu, token, dữ liệu thanh toán nhạy cảm hay nội dung bí mật vào thông báo.

## 6. Định tuyến tới channel và thread

Định tuyến nên dựa trên quy tắc nghiệp vụ và cấu hình, ví dụ:

| Loại sự kiện | Người nhận logic | Cách gửi gợi ý |
|---|---|---|
| Lỗi thanh toán production | `payments-on-call` | Channel chuyên trách thanh toán |
| Ticket hỗ trợ được nâng cấp | `support-on-call` | Channel hỗ trợ hoặc thread của ticket |
| Triển khai hoàn tất | `deployments` | Channel thông tin triển khai |
| Lỗi tác vụ nội bộ mức thấp | `engineering-digest` | Gộp vào bản tin định kỳ |

Lưu channel ID trong cấu hình theo môi trường, chẳng hạn `SLACK_CHANNEL_SUPPORT_ON_CALL`. Không suy ra channel ID từ chuỗi tên channel và không cho phép client bên ngoài truyền tùy ý channel đích. Nếu có nhiều workspace, khóa định tuyến cần bao gồm workspace hoặc tenant để tránh gửi nhầm nơi.

Thread giúp gom các cập nhật liên quan vào cùng một cuộc hội thoại. Khi tạo thông điệp gốc qua Web API, Slack trả về `ts`; ứng dụng có thể lưu timestamp đó cùng mã đối tượng nghiệp vụ. Các cập nhật sau dùng timestamp này làm `thread_ts` để trả lời đúng thread. Cần xác định rõ vòng đời của liên kết: thread nào được tái sử dụng, khi nào tạo thread mới và xử lý ra sao nếu timestamp không còn hợp lệ.

Với Incoming Webhook, có thể cung cấp `thread_ts` trong payload nếu ứng dụng đã biết timestamp của thông điệp cha. Tuy nhiên, webhook response không cung cấp đầy đủ khả năng quản lý thông điệp như Web API. Nếu luồng cần tạo thread, cập nhật hoặc xóa thông điệp, tra cứu lịch sử hay chọn channel động, Web API thường phù hợp hơn.

## 7. Bảo vệ token và webhook URL

Webhook URL và bot token là thông tin xác thực. Hãy áp dụng các nguyên tắc sau:

- Lưu trong secret manager hoặc kho secret của môi trường triển khai; chỉ cấp quyền đọc cho service cần gửi Slack.
- Không đưa bí mật vào mã nguồn, file cấu hình được commit, ảnh container, log, metric label hoặc thông báo lỗi.
- Tách secret giữa development, staging và production; không dùng chung một webhook cho mọi môi trường.
- Giới hạn scope của bot theo đúng chức năng cần dùng và chỉ mời bot vào các channel liên quan.
- Có quy trình thu hồi và xoay vòng token hoặc webhook URL khi nghi ngờ bị lộ.
- Che giá trị bí mật trong log và hệ thống theo dõi lỗi; tránh log toàn bộ URL webhook vì secret nằm ngay trong URL.

Nếu người dùng báo rằng webhook URL đã xuất hiện trong log hoặc repository, hãy xem đó là bí mật có thể đã bị lộ: thu hồi hoặc thay URL, cập nhật secret ở môi trường triển khai và kiểm tra nguồn phát tán. Xóa chuỗi khỏi commit mới không làm bí mật trong lịch sử Git trở nên an toàn.

## 8. Xử lý rate limit, retry và lỗi gửi

Gửi thông báo là thao tác mạng tới một dịch vụ bên ngoài. Nó có thể thất bại do kết nối, cấu hình, quyền truy cập, giới hạn tốc độ hoặc lỗi phía Slack. Cần phân loại lỗi để chọn hành động phù hợp.

| Tình huống | Hướng xử lý |
|---|---|
| HTTP 429 | Đọc `Retry-After`, chờ ít nhất khoảng thời gian được yêu cầu rồi thử lại |
| HTTP 5xx hoặc lỗi mạng tạm thời | Retry có giới hạn với exponential backoff và jitter |
| Token không hợp lệ hoặc thiếu scope | Đánh dấu lỗi cấu hình/quyền, cảnh báo vận hành; không retry liên tục |
| Channel không tồn tại hoặc bot không tham gia channel | Kiểm tra mapping và quyền truy cập; cần sửa cấu hình |
| Payload không hợp lệ | Ghi nhận lỗi và sửa dữ liệu hoặc formatter; không retry cùng payload |
| Timeout sau khi đã gửi request | Kết quả chưa chắc chắn; kiểm tra khả năng gửi trùng trước khi retry |

Slack Web API thường phản hồi HTTP 429 khi vượt rate limit và cung cấp header `Retry-After`. Hãy tôn trọng giá trị này thay vì retry ngay. Rate limit có thể áp dụng theo method và workspace, vì vậy một worker tập trung cần phối hợp lịch gửi cho cùng nhóm đích. Giới hạn số request đồng thời và dùng hàng đợi giúp tránh nhiều thread cùng retry tạo thêm tải.

Với lỗi tạm thời, backoff có thể tăng theo cấp số nhân, ví dụ 1 giây, 2 giây, 4 giây, sau đó thêm jitter ngẫu nhiên để các worker không đồng loạt gửi lại. Đặt giới hạn số lần thử và tổng thời gian chờ. Khi hết giới hạn, chuyển bản ghi sang trạng thái cần xử lý hoặc dead-letter queue để người vận hành có thể kiểm tra.

Không phải mọi lỗi timeout đều có nghĩa Slack chưa nhận được tin. Slack có thể đã nhận request và tạo thông điệp, nhưng phản hồi bị mất trên đường về. Retry mù quáng có thể tạo tin nhắn trùng. Dùng `eventId` hoặc khóa thông báo duy nhất để deduplicate ở phía ứng dụng, lưu trạng thái gửi và thiết kế chính sách xử lý kết quả không chắc chắn. Việc deduplicate nội bộ giảm gửi lặp do consumer nhận lại sự kiện; nó không tự bảo đảm Slack chỉ tạo một thông điệp khi kết quả HTTP không xác định.

Một bản ghi giao nhận có thể lưu `eventId`, `notificationType`, `recipientKey`, `attemptCount`, `nextAttemptAt`, `status`, `lastErrorCode`, `lastAttemptAt` và `externalMessageTs`. Những trường này giúp trả lời các câu hỏi: thông báo nào chưa gửi, đã thử bao nhiêu lần, lỗi gì và thông điệp Slack nào tương ứng.

## 9. Tránh gây nhiễu cho người nhận

Độ tin cậy không chỉ là gửi được tin nhắn. Hệ thống còn phải gửi đúng người, đúng lúc và với tần suất có thể xử lý.

- Chỉ gửi các sự kiện có hành động tiếp theo rõ ràng; thông tin ít khẩn cấp có thể đưa vào digest.
- Gộp các lỗi giống nhau theo khóa như service, môi trường và mã lỗi; cập nhật số lần tái diễn trong một thông báo đang mở nếu kiến trúc hỗ trợ.
- Phân biệt mức độ `info`, `warning`, `critical` bằng nội dung và quy tắc định tuyến nhất quán.
- Không gửi cùng một cảnh báo qua nhiều channel nếu không có lý do vận hành rõ ràng.
- Đặt giới hạn tần suất và cơ chế tạm ngừng gửi khi một nguồn sự kiện phát sinh bất thường.
- Có liên kết tới nơi xử lý và chỉ định nhóm chịu trách nhiệm để người nhận biết phải làm gì.

Với cảnh báo critical, có thể gửi ngay tới channel trực. Với sự kiện ít khẩn cấp, worker có thể gom nhiều bản ghi thành một digest theo khoảng thời gian. Cần theo dõi cả số lượng thông báo được tạo và số lượng thực sự được gửi để phát hiện trường hợp hệ thống đang âm thầm loại bỏ quá nhiều thông báo.

## 10. Kiểm thử toàn bộ hành trình

Kiểm thử nên bao phủ cả quyết định nghiệp vụ lẫn ranh giới HTTP. Không cần gọi Slack thật trong mọi bài test.

**Unit test cho formatter và router:** xác nhận `PaymentFailed` tạo đúng tiêu đề, nội dung, mức độ và `recipientKey`; xác nhận từng loại sự kiện được ánh xạ tới channel đúng; xác nhận dữ liệu nhạy cảm và mention không được đưa vào nội dung.

**Unit test cho NotificationService:** dùng mock `NotificationSender` để xác nhận service chỉ gửi khi chính sách cho phép, không gửi hai lần cho cùng khóa sự kiện trong phạm vi xử lý và ghi nhận kết quả lỗi.

**HTTP test cho Incoming Webhook:** dùng HTTP server giả hoặc mock `WebClient` để kiểm tra method POST, content type, JSON body, timeout, HTTP 429, HTTP 5xx và phản hồi lỗi. Không dùng webhook production trong test tự động.

**Test cho Web API/Slack SDK:** mock `MethodsClient` hoặc lớp adapter để kiểm tra channel ID, `thread_ts`, nội dung block và việc kiểm tra trường `ok`. Bao gồm cả trường hợp HTTP thành công nhưng Slack trả `ok: false`.

**Integration test cho retry và outbox:** mô phỏng tiến trình dừng sau khi lưu outbox, consumer nhận lại cùng sự kiện, retry sau 429 và trường hợp timeout có kết quả không chắc chắn. Kiểm tra trạng thái cuối cùng, số lần thử và việc không tạo thêm bản ghi giao nhận ngoài dự kiến.

Một số tình huống cần có trong bộ kiểm thử:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Thanh toán thất bại lần đầu | Tạo thông báo và định tuyến tới nhóm thanh toán |
| Cùng `eventId` được nhận lại | Không tạo thêm lần gửi theo chính sách deduplication |
| Webhook trả 429 | Chờ theo `Retry-After`, sau đó thử lại trong giới hạn |
| Slack API trả `ok: false` | Ghi nhận lỗi API dù HTTP status thành công |
| Bot không có quyền vào channel | Ghi lỗi có thể chẩn đoán, không retry vô hạn |
| Có `threadTs` hợp lệ | Thông điệp được gửi vào đúng thread |
| Payload chứa chuỗi mention do người dùng nhập | Nội dung được xử lý theo chính sách an toàn, không ping ngoài ý muốn |

Khi chạy kiểm thử đầu cuối với workspace thử nghiệm, dùng channel riêng, secret riêng và dữ liệu giả. Ghi nhận mã sự kiện nội bộ cùng timestamp Slack để có thể lần theo một thông báo từ log ứng dụng tới cuộc hội thoại đích.

## 11. Quan sát và vận hành

Một tích hợp tốt cần cho đội vận hành biết tình trạng gửi mà không làm lộ bí mật. Các metric hữu ích gồm:

- Số thông báo được tạo, gửi thành công và thất bại theo loại sự kiện.
- Độ trễ từ lúc sự kiện xảy ra tới lúc Slack nhận thông điệp.
- Số lần retry, số phản hồi 429 và số bản ghi vào dead-letter queue.
- Số thông báo bị gộp, bỏ qua theo chính sách hoặc deduplicate.
- Tuổi của bản ghi outbox chưa xử lý lâu nhất.

Log nên có `eventId`, `notificationType`, `recipientKey`, attempt number, kết quả và mã lỗi đã chuẩn hóa. Không log token, webhook URL, toàn bộ header xác thực hoặc payload chứa dữ liệu nhạy cảm. Khi có lỗi, log đủ ngữ cảnh để tìm cấu hình và channel liên quan mà không cần tiết lộ secret.

Quy trình vận hành cần trả lời được cách kiểm tra bot có trong channel hay không, cách cập nhật channel mapping, cách xoay vòng secret, cách phát lại một thông báo thất bại và cách tạm dừng một loại cảnh báo đang gây nhiễu. Việc phát lại nên yêu cầu một thao tác có kiểm soát và giữ nguyên khóa sự kiện để tránh tạo thêm bản sao ngoài ý muốn.

## 12. Ví dụ tổng hợp: từ PaymentFailed đến Slack

Giả sử hệ thống thanh toán phát `PaymentFailed` sau khi cập nhật trạng thái giao dịch. Worker đọc sự kiện, gọi `NotificationService`, formatter tạo nội dung gồm mã payment, mã order, môi trường và đường dẫn xử lý. Router ánh xạ `payments-on-call` tới channel ID đã cấu hình. Sender dùng Slack Web API để gửi thông điệp Block Kit.

Nếu Slack xác nhận thành công, ứng dụng lưu `externalMessageTs` cùng trạng thái `SENT`. Khi một cập nhật tiếp theo của cùng payment xảy ra, ứng dụng có thể dùng timestamp đã lưu làm `thread_ts` để bổ sung thông tin trong thread. Nếu Slack trả 429, worker lên lịch thử lại theo `Retry-After`. Nếu bot thiếu quyền, bản ghi chuyển sang trạng thái lỗi cấu hình để người vận hành sửa channel membership hoặc scope. Nếu timeout làm kết quả không chắc chắn, ứng dụng áp dụng quy tắc đối soát và chống gửi trùng trước khi quyết định retry.

Luồng này giữ cho mã thanh toán chỉ phát sự kiện nghiệp vụ. Phần thông báo chịu trách nhiệm diễn giải sự kiện, định tuyến, bảo vệ thông tin xác thực, giao tiếp với Slack và theo dõi giao nhận. Khi cần thay đổi từ Incoming Webhook sang Web API, đổi channel hoặc thêm Block Kit, phần lớn logic nghiệp vụ vẫn giữ nguyên vì ranh giới tích hợp đã được xác định rõ.
