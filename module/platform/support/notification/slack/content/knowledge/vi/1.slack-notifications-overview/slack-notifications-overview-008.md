# Kiến thức nền và trình tự học từ webhook đến bộ gửi có thể vận hành

Một hệ thống thông báo Slack trong ứng dụng Java/Spring cần làm được ba việc: tạo thông điệp có ý nghĩa từ sự kiện nghiệp vụ, gửi thông điệp tới đúng nơi nhận và xử lý được tình huống Slack hoặc mạng tạm thời không sẵn sàng. Gửi được một HTTP request chỉ là bước đầu. Khi đưa vào vận hành, hệ thống còn phải quản lý bí mật, định tuyến channel hoặc thread, giới hạn tốc độ, retry có kiểm soát, ghi nhận lỗi và kiểm thử mà không phụ thuộc vào workspace Slack thật.

Lộ trình phù hợp là bắt đầu bằng Incoming Webhooks để hiểu luồng gửi tối thiểu, sau đó dùng Slack Web API khi cần chọn channel hoặc thread theo từng sự kiện. Slack SDK giúp gọi Web API bằng Java có kiểu dữ liệu rõ ràng. Block Kit được bổ sung khi cần trình bày cảnh báo dễ đọc. Cuối cùng, đưa các phần đó vào một bộ gửi có cấu hình, bảo mật, khả năng phục hồi và quan sát được.

## 1. Mô hình tổng thể

Thông báo nên bắt đầu từ một sự kiện của ứng dụng, chẳng hạn thanh toán thất bại, tác vụ nền bị lỗi hoặc một yêu cầu hỗ trợ cần chú ý. Lớp nghiệp vụ không nên tự tạo URL Slack hay gọi API trực tiếp. Thay vào đó, nó gửi một đối tượng thông báo nội bộ cho thành phần chuyên trách.

~~~mermaid
flowchart LR
    A["Sự kiện nghiệp vụ"] --> B["Chuẩn hóa thông báo"]
    B --> C["Chính sách và định tuyến"]
    C --> D["Hàng đợi / Outbox"]
    D --> E{"Kênh gửi"}
    E -->|Channel cố định| F["Incoming Webhook"]
    E -->|Channel hoặc thread động| G["Slack Web API / SDK"]
    F --> H["Slack"]
    G --> H
    F --> I["Kết quả, retry, log và metric"]
    G --> I
    I --> D
~~~

Các trách nhiệm chính:

- **Nguồn sự kiện** xác định điều gì đã xảy ra và cung cấp mã tham chiếu để truy vết.
- **Bộ chuẩn hóa** chuyển dữ liệu nghiệp vụ thành nội dung thông báo nhất quán, có mức độ nghiêm trọng, thời điểm và liên kết tới hệ thống liên quan.
- **Bộ định tuyến** quyết định workspace, channel và thread dựa trên cấu hình hoặc quy tắc đã được cho phép.
- **Bộ gửi** chuyển thông báo qua webhook hoặc Web API.
- **Lớp phục hồi** phân loại lỗi, chờ theo giới hạn tốc độ, retry có giới hạn và đưa thông báo không gửi được vào nơi xử lý tiếp.
- **Lớp quan sát** ghi nhận kết quả, số lần thử, độ trễ và nguyên nhân lỗi mà không làm lộ token hoặc nội dung nhạy cảm.

Một thông báo nội bộ có thể mang các trường như **eventId**, **type**, **severity**, **occurredAt**, **title**, **details**, **destinationKey** và **correlationId**. **destinationKey** là khóa cấu hình do ứng dụng kiểm soát, ví dụ **payment-alerts**; không nên lấy trực tiếp channel ID tùy ý từ request bên ngoài.

## 2. Những khái niệm cần nắm

### HTTP và payload JSON

Incoming Webhooks và Slack Web API đều nhận request HTTP chứa JSON. Ứng dụng cần hiểu các thành phần cơ bản: phương thức HTTP, header **Content-Type: application/json**, body JSON, mã trạng thái HTTP, timeout và cách đọc response. Với webhook, ứng dụng thường gửi **POST** tới URL bí mật. Với Web API, ứng dụng gửi request tới endpoint của Slack và xác thực bằng bot token trong header **Authorization**.

Không ghép JSON bằng nối chuỗi. Hãy để Jackson hoặc bộ tuần tự hóa của SDK xử lý việc escape ký tự, dấu nháy và Unicode. Điều này đặc biệt quan trọng khi tiêu đề hoặc nội dung thông báo chứa dữ liệu do người dùng nhập.

### Channel, timestamp và thread

- **Channel ID** xác định cuộc trò chuyện Slack mà bot có thể gửi thông báo tới. Dùng ID thay vì tên hiển thị vì tên channel có thể thay đổi.
- **Message timestamp (ts)** định danh một tin nhắn đã được Slack tạo.
- **thread_ts** là timestamp của tin nhắn cha. Khi gửi một message với **thread_ts**, Slack đặt message đó vào thread tương ứng.
- **Bot token** thường có dạng bắt đầu bằng **xoxb-**. Token xác định danh tính ứng dụng và các quyền OAuth đã được cấp.
- **Incoming Webhook URL** là một thông tin bí mật gắn với Slack app và channel đích đã chọn khi cài đặt webhook.

Webhook phù hợp khi đích nhận cố định và luồng gửi đơn giản. Webhook không cung cấp cơ chế chọn một channel bất kỳ trong từng request. Có thể gửi vào thread bằng **thread_ts** nếu ứng dụng đã biết timestamp của message cha, nhưng webhook không trả về timestamp của message vừa tạo. Khi cần định tuyến linh hoạt hoặc cần lấy **ts** để tiếp tục hội thoại, Web API thường phù hợp hơn.

### Phân biệt lỗi HTTP và lỗi nghiệp vụ của API

Không phải mọi response HTTP thành công đều có nghĩa message đã được chấp nhận. Slack Web API có thể trả HTTP 200 nhưng JSON chứa **ok: false** và trường **error**. Vì vậy, khi dùng Web API, phải kiểm tra cả mã HTTP lẫn trường **ok**. Với Incoming Webhooks, response thành công thường là HTTP 200 cùng nội dung **ok**; response lỗi có thể chứa mã lỗi dạng văn bản.

## 3. Chọn cách gửi phù hợp

| Nhu cầu | Cách gửi nên dùng | Lý do |
|---|---|---|
| Gửi cảnh báo tới một channel cố định | Incoming Webhook | Ít cấu hình và ít mã nhất |
| Chọn channel theo loại sự kiện hoặc môi trường | Slack Web API | Có thể truyền channel ID trong từng request |
| Trả lời trong thread và cần nhận **ts** của message mới | Slack Web API | Response cung cấp timestamp để dùng cho bước tiếp theo |
| Dùng Java với request/response có kiểu dữ liệu | Slack Java SDK | Có client và model dành cho Web API |
| Cần bố cục có tiêu đề, phần nội dung và ngữ cảnh | Block Kit | Cấu trúc message rõ ràng hơn văn bản thuần |

Hai phương thức gửi có thể cùng tồn tại sau một giao diện nội bộ, chẳng hạn **SlackMessageSender**. Phần nghiệp vụ chỉ cần gọi bộ gửi với thông báo đã chuẩn hóa; cấu hình sẽ quyết định adapter nào xử lý. Tránh tạo một lớp trừu tượng quá phức tạp nếu ứng dụng chỉ có một channel cố định và một loại thông báo.

## 4. Trình tự học và triển khai

1. **Hiểu luồng HTTP tối thiểu.** Tạo Slack app trong workspace thử nghiệm, bật Incoming Webhooks, thêm webhook vào một channel thử nghiệm và gửi một JSON có trường **text**. Xác nhận response thành công và message xuất hiện đúng channel.
2. **Đưa webhook vào Spring.** Đọc URL từ cấu hình bí mật, đóng gói việc gửi trong một service, đặt timeout và chuyển lỗi thành loại lỗi nội bộ dễ xử lý.
3. **Chuẩn hóa nội dung.** Xây dựng DTO thông báo, quy định format theo mức độ nghiêm trọng, giới hạn độ dài và tránh đưa dữ liệu nhạy cảm vào Slack.
4. **Thêm định tuyến.** Tạo bảng ánh xạ giữa loại sự kiện và destination key. Khi cần channel động, chuyển sang **chat.postMessage** của Web API.
5. **Dùng Slack SDK.** Cấu hình bot token và OAuth scope tối thiểu, kiểm tra **ok** trong response, lưu **ts** khi cần tạo thread.
6. **Bổ sung Block Kit.** Tạo bố cục thống nhất cho cảnh báo, kèm nội dung dự phòng ở trường **text**.
7. **Làm cho việc gửi có khả năng phục hồi.** Phân loại lỗi, tôn trọng **Retry-After**, giới hạn số lần retry và xử lý thông báo không gửi được.
8. **Kiểm thử và quan sát.** Kiểm thử bằng HTTP giả lập, sau đó xác nhận một luồng nhỏ trong workspace thử nghiệm. Theo dõi tỷ lệ gửi thành công, lỗi, retry và độ trễ.

Đi theo thứ tự này giúp mỗi bước bổ sung một năng lực có thể kiểm chứng. Không cần bắt đầu bằng Block Kit hoặc hàng đợi nếu mục tiêu ban đầu chỉ là gửi một cảnh báo tới channel cố định.

## 5. Bắt đầu với Incoming Webhooks

### Tạo và quản lý webhook

Trong cấu hình Slack app, bật Incoming Webhooks và thêm một webhook vào channel được chọn. Slack tạo một URL riêng cho webhook. URL này là bí mật: ai có URL đều có thể gửi message tới đích đã gắn với nó. Không đưa URL vào Git, tài liệu công khai, log hoặc thông báo lỗi. Nếu URL bị lộ, thu hồi hoặc tạo lại webhook trong cấu hình Slack app và cập nhật secret của ứng dụng.

Một request tối thiểu có dạng:

~~~bash
curl -X POST \
  -H 'Content-Type: application/json' \
  --data '{"text":"Dịch vụ thanh toán vừa ghi nhận một lỗi."}' \
  "$SLACK_WEBHOOK_URL"
~~~

**SLACK_WEBHOOK_URL** ở đây là biến môi trường đã được cấp trong môi trường chạy. Không ghi URL thật vào script được commit. Trường **text** là nội dung đơn giản nhất mà Slack có thể hiển thị.

### Tích hợp trong Spring

Với Spring Framework 6.1 trở lên (ví dụ Spring Boot 3.2 trở lên), **RestClient** là lựa chọn đồng bộ gọn cho request HTTP. Đưa URL vào cấu hình bên ngoài:

~~~yaml
notifications:
  slack:
    webhook-url: ${SLACK_WEBHOOK_URL}
~~~

Service gửi webhook có thể được viết như sau:

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class SlackWebhookSender {
    private final RestClient client;
    private final URI webhookUrl;

    public SlackWebhookSender(
            RestClient.Builder builder,
            SlackProperties properties) {
        this.client = builder.build();
        this.webhookUrl = properties.webhookUrl();
    }

    public void send(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("Slack message must not be blank");
        }

        client.post()
            .uri(webhookUrl)
            .contentType(MediaType.APPLICATION_JSON)
            .body(Map.of("text", text))
            .retrieve()
            .onStatus(HttpStatusCode::isError, (request, response) -> {
                throw new SlackDeliveryException(
                    "Slack webhook returned HTTP "
                        + response.getStatusCode().value());
            })
            .toBodilessEntity();
    }
}
~~~

Trong ví dụ này, **SlackProperties** là cấu hình được bind từ **notifications.slack**, có thuộc tính **webhookUrl** kiểu **URI**; bật **@ConfigurationProperties** cho lớp cấu hình đó trong ứng dụng. **SlackDeliveryException** là exception runtime do ứng dụng định nghĩa. Có thể bổ sung xử lý response body nếu cần phân loại lỗi webhook chi tiết hơn, nhưng không đưa URL hoặc payload nhạy cảm vào exception.

Đoạn mã minh họa đường gửi tối thiểu. Trước khi dùng trong production, cấu hình connect/read timeout phù hợp, giới hạn kích thước nội dung và đặt lời gọi gửi trong cơ chế xử lý nền nếu không muốn request nghiệp vụ phải chờ Slack. **RestClient** thường ném exception khi response là HTTP 4xx hoặc 5xx; handler ở trên chuyển lỗi HTTP thành lỗi nội bộ để lớp gọi quyết định retry hoặc ghi nhận thất bại.

## 6. Dùng Slack Web API và Slack Java SDK

Khi channel thay đổi theo sự kiện, hoặc cần tạo và nối tiếp thread, dùng Web API. Endpoint **chat.postMessage** nhận channel ID, nội dung message và tùy chọn **thread_ts**. Bot phải được cài vào workspace và có scope phù hợp, thường là **chat:write**. Bot cũng cần được mời vào channel đích; chỉ cấp thêm quyền như **chat:write.public** khi có nhu cầu rõ ràng và chính sách bảo mật cho phép.

Thêm thư viện **com.slack.api:slack-api-client** vào Maven hoặc Gradle và pin một phiên bản đã được kiểm thử trong dự án. Ví dụ gửi bằng Slack Java SDK:

~~~java
import java.io.IOException;

import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackApiSender {
    private final MethodsClient methods;

    public SlackApiSender(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public String send(String channelId, String threadTs, String text)
            throws IOException, SlackApiException {
        ChatPostMessageResponse response;

        if (threadTs == null || threadTs.isBlank()) {
            response = methods.chatPostMessage(request -> request
                .channel(channelId)
                .text(text));
        } else {
            response = methods.chatPostMessage(request -> request
                .channel(channelId)
                .text(text)
                .threadTs(threadTs));
        }

        if (!response.isOk()) {
            throw new SlackDeliveryException(
                "Slack API rejected message: " + response.getError());
        }

        return response.getTs();
    }
}
~~~

Trong ứng dụng Spring, nên tạo **MethodsClient** một lần từ bot token đã nạp an toàn rồi inject vào service. Không tạo token trong mã nguồn và không ghi token vào log. **response.getTs()** trả timestamp của message vừa tạo; lưu timestamp này nếu một bước nghiệp vụ tiếp theo cần trả lời trong cùng thread.

Để định tuyến, ánh xạ một destination key nội bộ sang channel ID đã được cấu hình:

| Destination key | Channel ID cấu hình | Ví dụ sự kiện |
|---|---|---|
| **payment-alerts** | ID của channel thanh toán | Thanh toán lỗi |
| **platform-ops** | ID của channel vận hành | Dịch vụ không khỏe |
| **support-escalations** | ID của channel hỗ trợ | Yêu cầu cần chuyển cấp |

Các giá trị trong bảng là cấu hình minh họa, không phải channel ID thật. Chỉ cho phép các destination key đã khai báo. Nếu channel không tồn tại hoặc bot chưa được mời vào channel, Web API có thể trả lỗi như **channel_not_found** hoặc **not_in_channel**; cần sửa cấu hình hoặc quyền truy cập thay vì retry vô hạn.

Một thread cần timestamp của message cha. Có thể lấy **ts** từ response của lần gọi **chat.postMessage** trước đó hoặc từ event Slack đã được xác thực. Không dùng channel ID thay cho **thread_ts**, và không tự tạo timestamp.

## 7. Trình bày message bằng Block Kit

Block Kit cho phép chia message thành các khối có vai trò rõ ràng như header, section và context. Ví dụ payload dưới đây đặt tiêu đề cảnh báo, phần mô tả và mã sự kiện ở các khu vực riêng:

~~~json
{
  "text": "Cảnh báo: dịch vụ thanh toán đang gặp lỗi",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Cảnh báo dịch vụ thanh toán"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Mức độ:* Cao\n*Hiện tượng:* Tỷ lệ xử lý thất bại tăng."
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "mrkdwn",
          "text": "Mã sự kiện: evt-12345 · Môi trường: production"
        }
      ]
    }
  ]
}
~~~

Khi gửi bằng Web API, truyền cả **text** và **blocks**. **text** là nội dung dự phòng hữu ích cho notification, client hoặc tình huống không hiển thị đầy đủ block. Dùng **plain_text** cho dữ liệu không tin cậy. Chỉ dùng **mrkdwn** khi muốn định dạng và đã xử lý ký tự có thể làm thay đổi cấu trúc message. Không chèn trực tiếp nội dung người dùng nhập vào chuỗi JSON hoặc cú pháp Markdown của Slack.

Nên thiết kế một vài mẫu dùng chung thay vì để mỗi nơi trong ứng dụng tự tạo Block Kit. Ví dụ cảnh báo có thể luôn gồm tiêu đề, mức độ, dịch vụ, thời điểm, mô tả ngắn, mã tương quan và liên kết tới dashboard hoặc bản ghi nội bộ. Giữ message ngắn, có hành động tiếp theo rõ ràng và không gửi stack trace hay dữ liệu cá nhân lên channel chung.

Block Kit cũng có các phần tử tương tác như button. Nếu dùng button, ứng dụng cần bật interactivity trong Slack app, cấu hình endpoint nhận interaction và xác thực request đến từ Slack. Một button chỉ có giao diện mà không có handler phía ứng dụng sẽ không tạo ra quy trình xử lý hoàn chỉnh.

## 8. Định tuyến channel và thread

Định tuyến nên dựa trên loại sự kiện, mức độ nghiêm trọng, môi trường và nhóm chịu trách nhiệm. Ví dụ:

- Lỗi thanh toán đi tới channel theo dõi thanh toán.
- Cảnh báo sức khỏe dịch vụ đi tới channel vận hành.
- Sự cố đã có message gốc có thể được cập nhật trong thread của message đó.
- Môi trường phát triển và staging dùng channel riêng để tránh trộn với cảnh báo production.

Nên đặt quy tắc trong cấu hình hoặc một thành phần router có thể kiểm thử. Không nhận channel tùy ý từ query parameter hoặc payload công khai. Với webhook, mỗi URL đã gắn với channel cụ thể nên muốn đổi đích cần chọn URL webhook khác từ cấu hình. Với Web API, router chọn channel ID rồi truyền vào **chat.postMessage**.

Khi cần gom các lần cập nhật vào một thread, lưu quan hệ giữa mã sự kiện nội bộ và timestamp message cha. Quy định thời gian lưu và cách dọn quan hệ này. Nếu không tìm thấy thread gốc, chính sách có thể tạo message mới ở channel hoặc đưa sự kiện vào hàng đợi xử lý; tránh âm thầm gửi lặp sang nhiều channel.

## 9. Rate limit, retry và xử lý lỗi

Slack áp dụng giới hạn tốc độ theo API và ngữ cảnh sử dụng. Khi nhận HTTP 429, đọc header **Retry-After** nếu có và chờ ít nhất khoảng thời gian Slack yêu cầu trước khi gửi lại. Không bỏ qua header này bằng một vòng retry tức thì.

Chia lỗi thành ba nhóm:

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Tạm thời | HTTP 429, HTTP 5xx, lỗi kết nối, timeout | Retry có giới hạn; với 429 tuân theo **Retry-After** |
| Cấu hình hoặc quyền | Token không hợp lệ, thiếu scope, bot chưa ở trong channel | Ghi nhận lỗi và yêu cầu sửa cấu hình/quyền; không retry liên tục |
| Payload hoặc dữ liệu | JSON không hợp lệ, channel ID sai, nội dung vượt giới hạn | Sửa dữ liệu hoặc mẫu message; đưa sự kiện vào nơi xử lý lỗi |

Với Web API, ngoài mã HTTP phải kiểm tra **ok** và **error** trong response. Với webhook, kiểm tra mã HTTP và nội dung phản hồi. Không coi mọi exception là lỗi tạm thời: retry một payload sai hoặc token đã bị thu hồi chỉ làm tăng tải và tạo log nhiễu.

Một chính sách retry thực tế thường có các thuộc tính:

- Số lần thử tối đa và tổng thời gian retry tối đa.
- Exponential backoff có jitter để nhiều instance không gửi lại cùng lúc.
- Tôn trọng **Retry-After** khi Slack trả 429.
- Giới hạn số thông báo đang gửi đồng thời theo destination.
- Điểm kết thúc rõ ràng: chuyển sang dead-letter queue hoặc trạng thái cần xử lý thủ công khi hết lượt.

Timeout có một tình huống khó: Slack có thể đã nhận message nhưng ứng dụng không nhận được response. Nếu gửi lại, người dùng có thể thấy hai message. Không nên giả định API tự cung cấp idempotency cho mọi lần gửi. Hãy tạo **eventId** ổn định, lưu trạng thái gửi ở phía ứng dụng và thiết kế quy trình đối soát hoặc chống trùng phù hợp. Với cảnh báo có thể gộp, cân nhắc cập nhật một thread hoặc gom nhiều sự kiện trong một khoảng thời gian.

Nếu ứng dụng cần đảm bảo sự kiện nghiệp vụ không bị mất khi Slack tạm ngừng, không gửi Slack trực tiếp bên trong transaction chính. Ghi một bản ghi outbox cùng transaction nghiệp vụ, sau đó worker đọc outbox và gửi bất đồng bộ. Worker cập nhật trạng thái, số lần thử và lỗi cuối cùng. Cách này giúp transaction nghiệp vụ không phụ thuộc vào thời gian phản hồi của Slack.

## 10. Bảo vệ token và dữ liệu

Webhook URL và bot token đều là secret. Nạp chúng từ secret manager hoặc biến môi trường được quản lý bởi nền tảng triển khai. Không commit secret, không đưa secret vào exception message, log, metric label, trace attribute hoặc ảnh chụp màn hình. Nếu secret bị lộ, thu hồi hoặc xoay vòng ngay và cập nhật cấu hình triển khai.

Chỉ cấp OAuth scope cần thiết. Tách ứng dụng hoặc credential giữa môi trường thử nghiệm và production. Giới hạn channel đích bằng allowlist. Kiểm tra quyền truy cập channel khi triển khai và khi thay đổi cấu hình. Nếu dùng webhook, xem URL như mật khẩu có quyền gửi message tới channel đã liên kết.

Nội dung Slack cũng cần được xem là dữ liệu có thể nhạy cảm. Chỉ gửi phần thông tin người nhận cần để hành động; ưu tiên mã tham chiếu và liên kết tới hệ thống có kiểm soát quyền truy cập thay vì gửi toàn bộ hồ sơ, token, dữ liệu cá nhân hoặc stack trace. Log nên ghi **eventId**, destination key, trạng thái, số lần thử và mã lỗi đã làm sạch; không cần ghi nguyên văn message.

## 11. Kiểm thử mà không phụ thuộc Slack thật

Phần lớn kiểm thử nên chạy với HTTP server giả lập hoặc mock client. Mục tiêu là xác nhận ứng dụng tạo đúng request, phân loại đúng response và thực thi đúng chính sách retry.

Các trường hợp nên có:

1. Webhook trả HTTP 200 và nội dung **ok**: đánh dấu gửi thành công.
2. Webhook trả 400 hoặc 403: ghi nhận lỗi phù hợp và không retry vô hạn.
3. Web API trả HTTP 200 nhưng **ok: false**: coi là gửi thất bại và phân loại theo **error**.
4. Slack trả 429 cùng **Retry-After**: worker chờ đúng chính sách trước lần thử tiếp.
5. Slack trả 5xx hoặc kết nối bị ngắt: retry trong giới hạn.
6. Token hoặc scope sai: báo lỗi cấu hình, không tạo vòng retry.
7. Router nhận event type chưa được ánh xạ: từ chối hoặc chuyển tới đích dự phòng đã định nghĩa.
8. Gửi vào thread: request có đúng **thread_ts** và lưu được **ts** từ response.
9. Payload có Unicode, dấu nháy và nội dung dài: JSON vẫn hợp lệ và được giới hạn đúng.
10. Log và exception không chứa webhook URL, bot token hoặc nội dung nhạy cảm.

Mock server, **MockRestServiceServer**, WireMock hoặc MockWebServer đều có thể dùng tùy stack kiểm thử. Kiểm thử tích hợp với Slack thật nên giới hạn trong workspace và channel thử nghiệm, dùng secret riêng và không chạy tự động trên mọi lần build nếu có nguy cơ gửi thông báo tới người dùng thật.

## 12. Vận hành và quan sát

Một bộ gửi có thể vận hành cần trả lời được: có bao nhiêu thông báo được tạo, bao nhiêu thông báo gửi thành công, bao nhiêu đang chờ, lỗi nào tăng lên và thông báo nào đã hết lượt retry. Các metric hữu ích gồm:

- Số message thành công và thất bại theo loại lỗi hoặc destination key.
- Tỷ lệ HTTP 429 và số lần retry.
- Độ trễ từ lúc tạo sự kiện tới lúc gửi thành công.
- Tuổi của message lâu nhất trong hàng đợi hoặc outbox.
- Số message chuyển vào dead-letter queue.

Giữ metric label có cardinality thấp. Không dùng token, webhook URL, message text, user ID tùy ý hoặc event ID làm label. Dùng correlation ID trong log có kiểm soát để nối sự kiện nghiệp vụ với lần gửi.

Thiết lập cảnh báo cho tình trạng worker ngừng chạy, hàng đợi tăng kéo dài, tỷ lệ gửi lỗi vượt ngưỡng hoặc secret hết hiệu lực. Tránh tạo vòng lặp khi chính bộ gửi Slack gặp lỗi: không gửi cảnh báo lỗi Slack bằng chính tuyến Slack đang lỗi. Có thể dùng log, metric, email vận hành hoặc một kênh dự phòng độc lập.

Khi triển khai thay đổi scope, channel hoặc webhook URL, kiểm tra bằng một thông báo thử nghiệm có nội dung nhận diện rõ là test. Theo dõi kết quả và thu hồi credential cũ sau khi xác nhận credential mới hoạt động.

## 13. Checklist hoàn thành

- [ ] Chọn webhook hay Web API theo nhu cầu định tuyến và thread.
- [ ] Đã gửi thử một message tới channel thử nghiệm.
- [ ] Secret được nạp từ môi trường an toàn và không xuất hiện trong log.
- [ ] Channel ID được quản lý bằng cấu hình allowlist.
- [ ] Web API kiểm tra cả HTTP status và **ok** trong response.
- [ ] Retry có giới hạn, có backoff/jitter và tuân theo **Retry-After**.
- [ ] Timeout được xử lý với nhận thức về khả năng message đã được Slack nhận.
- [ ] Có kiểm thử cho thành công, lỗi cấu hình, lỗi tạm thời, rate limit và thread.
- [ ] Có metric/log đủ để truy vết mà không lộ nội dung nhạy cảm.
- [ ] Có cách xử lý message hết lượt retry và có kênh cảnh báo dự phòng.

Khi các mục này đã được đáp ứng, ứng dụng có thể mở rộng từ một webhook đơn giản thành một bộ gửi thông báo Slack có định tuyến, bố cục nhất quán và quy trình phục hồi rõ ràng.
