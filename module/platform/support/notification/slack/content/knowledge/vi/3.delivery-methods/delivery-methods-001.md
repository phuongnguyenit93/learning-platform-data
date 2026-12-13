# Incoming Webhook cho thông báo đến một đích được cấu hình

Incoming Webhook là cách đơn giản để ứng dụng Java/Spring gửi thông báo tới một channel Slack đã được chọn khi cấu hình ứng dụng. Backend gửi một HTTP POST chứa JSON tới URL webhook; Slack tiếp nhận và đăng message vào channel tương ứng. Luồng này phù hợp với cảnh báo vận hành, kết quả triển khai, cập nhật ticket hoặc báo cáo định kỳ khi hệ thống chỉ cần phát thông tin.

Trong module `SUPPORT_NOTIFICATION_SLACK`, Incoming Webhook là một lựa chọn gửi thông báo bên cạnh Slack Web API, Slack SDK và Block Kit. Điểm quan trọng khi chọn webhook là đích nhận được gắn với cấu hình webhook. Nếu nghiệp vụ cần chọn channel động, quản lý message sau khi gửi hoặc điều khiển nhiều thao tác Slack, hãy cân nhắc Web API. Bài này tập trung vào cách thiết lập, tích hợp, định tuyến và vận hành một webhook có đích nhận cố định.

## 1. Incoming Webhook hoạt động như thế nào?

Incoming Webhook là một URL bí mật do Slack cấp cho một Slack app sau khi app được cấu hình và người quản trị hoặc người dùng ủy quyền channel nhận thông báo. Ứng dụng của bạn gửi HTTP POST với `Content-Type: application/json` và payload chứa nội dung message. Slack đăng message vào channel được liên kết với webhook đó.

```mermaid
sequenceDiagram
    participant Event as Sự kiện nghiệp vụ
    participant App as Spring Boot
    participant Hook as Incoming Webhook URL
    participant Slack as Slack channel
    Event->>App: Phát sinh cảnh báo hoặc cập nhật
    App->>App: Tạo nội dung và chọn cấu hình đích
    App->>Hook: HTTP POST với JSON payload
    Hook->>Slack: Đăng message vào channel đã liên kết
    Slack-->>App: HTTP response (thành công hoặc lỗi)
```

Webhook URL đóng vai trò credential: người có URL có thể sử dụng nó để gửi message theo quyền được gắn với webhook. Vì vậy, URL phải được bảo vệ như token hoặc mật khẩu. Không đưa URL vào mã nguồn, tài liệu công khai, log, thông báo lỗi hay ảnh chụp màn hình chia sẻ rộng rãi.

Incoming Webhook thường không cần backend quản lý bot token cho từng lời gọi gửi. Slack xử lý việc đăng message dựa trên webhook đã được cấp. Điều này giúp giảm cấu hình trong trường hợp gửi tới một channel ổn định.

## 2. Khi nào nên chọn Incoming Webhook?

Webhook phù hợp khi:

- Mỗi loại thông báo có một channel nhận được cấu hình trước, ví dụ `#ops-alerts` hoặc `#deployments`.
- Backend chủ yếu gửi message mới, không cần đọc nội dung channel.
- Ứng dụng không cần cập nhật hoặc xóa message đã gửi.
- Muốn triển khai một luồng gửi HTTP đơn giản, ít phụ thuộc vào các phương thức Slack API khác.

Ví dụ, dịch vụ thanh toán có thể gửi cảnh báo lỗi giao dịch vào channel vận hành. Pipeline CI/CD có thể gửi kết quả triển khai vào channel release. Một hệ thống hỗ trợ có thể gửi thông báo ticket mới vào channel của nhóm phụ trách.

Webhook không phải lựa chọn phù hợp nhất nếu backend cần chọn channel tùy theo dữ liệu của từng request, tạo message rồi cập nhật nó, xóa message, lấy lịch sử hoặc quản lý nhiều hành động Slack. Web API với bot token phù hợp hơn cho các nhu cầu đó.

| Nhu cầu | Lựa chọn phù hợp |
|---|---|
| Gửi cảnh báo đến một channel đã cấu hình | Incoming Webhook |
| Mỗi môi trường có channel thông báo riêng | Một webhook được cấu hình cho mỗi đích nhận cần thiết |
| Chọn channel theo tenant hoặc loại sự cố tại thời điểm gửi | Slack Web API |
| Gửi phản hồi vào thread khi đã có `thread_ts` | Incoming Webhook có thể nhận `thread_ts`; Web API phù hợp nếu cần quản lý message rộng hơn |
| Cập nhật hoặc xóa message đã gửi | Slack Web API |
| Nhận câu hỏi, lệnh hoặc thao tác từ người dùng | Events API hoặc Interactivity, kết hợp Web API khi cần phản hồi |

Một thông báo có Block Kit vẫn có thể là thông báo một chiều. Nếu message có nút chỉ mở một URL, backend không cần xử lý callback cho nút đó. Nếu nút có `action_id` và phải kích hoạt nghiệp vụ, cần bật Interactivity và xây dựng endpoint nhận payload riêng.

## 3. Tạo và cấu hình webhook trong Slack

Quy trình cấu hình thường gồm các bước sau:

1. Mở cấu hình Slack app dùng cho workspace đích hoặc tạo app mới theo chính sách của workspace.
2. Bật tính năng **Incoming Webhooks** trong phần cấu hình ứng dụng.
3. Chọn thao tác thêm webhook vào workspace và ủy quyền channel sẽ nhận thông báo.
4. Slack cấp một webhook URL. Sao chép URL vào nơi quản lý bí mật của môi trường triển khai.
5. Lặp lại việc cấu hình nếu cần thêm webhook cho channel hoặc workspace khác.
6. Gửi một message thử nghiệm vào channel thử nghiệm để xác nhận quyền và nội dung.

Mỗi webhook được gắn với channel đã chọn khi ủy quyền. Không dựa vào trường `channel` tự thêm trong JSON payload để thay đổi đích nhận. Khi cần gửi tới nhiều channel, quản lý nhiều URL webhook tương ứng và chọn cấu hình phù hợp ở backend. Với channel riêng tư, cần bảo đảm app đã được cấp quyền và được thêm vào channel theo chính sách workspace.

Nên tách webhook theo môi trường, chẳng hạn development, staging và production. Cấu hình staging không nên trỏ tới channel cảnh báo production. Nếu URL bị lộ, hãy thu hồi hoặc tạo lại webhook từ cấu hình Slack app, sau đó cập nhật secret ở các môi trường sử dụng nó.

## 4. Lưu URL trong cấu hình Spring an toàn

Không ghi URL thật vào `application.yml` được commit lên Git. Có thể khai báo biến môi trường rồi để Spring đọc giá trị khi khởi động:

```yaml
integrations:
  slack:
    webhook-url: ${SLACK_WEBHOOK_URL}
```

Trong môi trường triển khai, đặt `SLACK_WEBHOOK_URL` bằng secret manager hoặc cơ chế quản lý biến môi trường được bảo vệ. Không in giá trị này trong log khi ứng dụng khởi động. Nếu một ứng dụng gửi tới nhiều channel, tạo các cấu hình riêng như `SLACK_WEBHOOK_OPS` và `SLACK_WEBHOOK_RELEASE`, rồi ánh xạ tên đích nghiệp vụ tới cấu hình tương ứng.

Ví dụ cấu trúc định tuyến:

```text
Sự kiện DEPLOYMENT_COMPLETED  -> webhook release
Sự kiện PAYMENT_FAILURE      -> webhook ops
Sự kiện TICKET_CREATED       -> webhook support
```

Các tên `ops`, `release` và `support` là khóa cấu hình nội bộ. Không để request bên ngoài truyền trực tiếp một URL webhook tùy ý; làm như vậy có thể biến endpoint gửi thông báo thành một điểm gửi HTTP không được kiểm soát. Hãy ánh xạ loại sự kiện đã xác thực sang một đích nhận được cho phép.

## 5. Gửi message bằng Spring WebClient

Với ứng dụng Spring WebFlux hoặc ứng dụng Spring đã thêm dependency WebFlux để sử dụng `WebClient`, có thể đóng gói thao tác gửi vào một service riêng. Service này nhận nội dung nghiệp vụ, tạo JSON payload và gửi tới URL đã cấu hình.

```java
import java.net.URI;
import java.time.Duration;
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;

import reactor.core.publisher.Mono;

@Service
public class SlackIncomingWebhookSender {
    private final WebClient webClient;
    private final URI webhookUri;

    public SlackIncomingWebhookSender(
            WebClient.Builder builder,
            @Value("${integrations.slack.webhook-url}") String webhookUrl) {
        this.webClient = builder.build();
        this.webhookUri = URI.create(webhookUrl);
    }

    public Mono<Void> sendText(String message) {
        if (message == null || message.isBlank()) {
            return Mono.error(
                    new IllegalArgumentException("Slack message must not be blank"));
        }

        Map<String, String> payload = Map.of("text", message);

        return webClient.post()
                .uri(webhookUri)
                .contentType(MediaType.APPLICATION_JSON)
                .bodyValue(payload)
                .retrieve()
                .bodyToMono(String.class)
                .defaultIfEmpty("")
                .flatMap(body -> "ok".equalsIgnoreCase(body.trim())
                        ? Mono.empty()
                        : Mono.error(new IllegalStateException(
                                "Slack Incoming Webhook returned an unexpected response")))
                .timeout(Duration.ofSeconds(5));
    }
}
```

Slack thường trả HTTP 200 với nội dung văn bản `ok` khi webhook tiếp nhận message thành công. `retrieve()` của WebClient phát sinh lỗi với HTTP status không thành công; phần kiểm tra body cũng phát hiện response thành công nhưng không có nội dung như mong đợi. Timeout ở đây giới hạn thời gian chờ của lời gọi. Timeout không chứng minh Slack chưa nhận message: request có thể đã tới Slack nhưng response bị thất lạc.

Đoạn mã giả định dự án đã có `spring-boot-starter-webflux` và một `WebClient.Builder` do Spring quản lý. Trong ứng dụng Spring MVC, vẫn có thể sử dụng WebClient bằng cách thêm dependency tương ứng; nếu muốn dùng API đồng bộ, có thể triển khai service tương tự bằng `RestClient` của Spring Framework phiên bản phù hợp. Không gọi `.block()` trong luồng reactive đang xử lý request; hãy để caller compose và subscribe theo kiến trúc ứng dụng.

Trong production, nên phân loại lỗi ở lớp gọi service, ghi log mã sự kiện và loại lỗi, nhưng tuyệt đối không log webhook URL hoặc toàn bộ request chứa dữ liệu nhạy cảm. Cũng nên cấu hình timeout kết nối và timeout phản hồi ở HTTP client theo thời gian thực tế của hệ thống.

## 6. Payload văn bản và Block Kit

Payload tối thiểu có thể chỉ gồm trường `text`:

```json
{
  "text": "Triển khai billing-api lên staging đã hoàn tất."
}
```

Khi cần trình bày nhiều thông tin, webhook có thể gửi Block Kit trong trường `blocks`. Nên cung cấp `text` ở cấp cao nhất làm nội dung dự phòng để thông báo dễ hiểu trong các ngữ cảnh không hiển thị đầy đủ block và hỗ trợ công nghệ đọc màn hình.

```json
{
  "text": "Triển khai billing-api lên staging thành công. Phiên bản 2.4.1.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Triển khai thành công"
      }
    },
    {
      "type": "section",
      "fields": [
        { "type": "mrkdwn", "text": "*Dịch vụ*\nbilling-api" },
        { "type": "mrkdwn", "text": "*Môi trường*\nstaging" },
        { "type": "mrkdwn", "text": "*Phiên bản*\n2.4.1" },
        { "type": "mrkdwn", "text": "*Kết quả*\nThành công" }
      ]
    }
  ]
}
```

Khi tạo Block Kit từ dữ liệu động, phải kiểm tra và giới hạn độ dài nội dung, chuẩn hóa giá trị đầu vào và tránh đưa dữ liệu không đáng tin vào định dạng message theo cách làm sai cấu trúc. Payload phải tuân theo schema Block Kit của Slack. Nếu một block không hợp lệ, Slack có thể từ chối toàn bộ request; do đó nên kiểm thử formatter trước khi đưa vào môi trường thật.

Chỉ đưa thông tin cần thiết để người nhận hành động. Ví dụ cảnh báo thanh toán nên có mã tham chiếu nội bộ đã được phép chia sẻ, môi trường, mức độ nghiêm trọng và liên kết tới hệ thống quản trị. Không đưa access token, thông tin xác thực, dữ liệu thẻ hoặc dữ liệu cá nhân không cần thiết vào Slack.

## 7. Gửi message vào thread

Incoming Webhook có thể gửi message vào một thread nếu payload có trường `thread_ts` chứa timestamp của message gốc. Ví dụ:

```json
{
  "text": "Đã khắc phục và đang theo dõi thêm 15 phút.",
  "thread_ts": "1700000000.000100"
}
```

Giá trị `thread_ts` phải là timestamp hợp lệ của message cha trong channel mà webhook có thể gửi tới. Tuy nhiên, response thành công của Incoming Webhook chỉ xác nhận bằng `ok`; nó không trả về đầy đủ `channel` và `ts` của message mới như `chat.postMessage`. Nếu quy trình cần lưu timestamp để tạo thread tiếp theo, lấy thông tin cha từ sự kiện đã nhận hoặc dùng Web API để tạo và quản lý message. Không tự tạo timestamp bằng thời gian hiện tại.

Thread giúp nhóm các cập nhật thuộc cùng một sự cố hoặc một lần triển khai, giảm số message rời rạc trên channel. Chỉ dùng thread khi có một message cha rõ ràng và người nhận có thể tìm thấy ngữ cảnh ban đầu.

## 8. Định tuyến nhiều loại thông báo

Một URL webhook gắn với một đích nhận đã cấu hình. Khi hệ thống cần gửi nhiều loại thông báo, hãy tạo một lớp định tuyến nhỏ thay vì rải URL trong các service nghiệp vụ.

```java
public enum SlackDestination {
    OPS,
    RELEASE,
    SUPPORT
}
```

Service định tuyến có thể ánh xạ enum hoặc loại sự kiện sang sender tương ứng. Mỗi sender giữ một webhook URL riêng lấy từ secret configuration. Luồng nghiệp vụ chỉ truyền một đích nhận hợp lệ, không truyền URL. Cách này giúp review được nơi một loại sự kiện sẽ xuất hiện và hạn chế gửi nhầm cảnh báo sang channel không phù hợp.

Với hệ thống đa tenant, không nên dùng một biến cấu hình toàn cục nếu mỗi tenant có channel riêng. Hãy lưu ánh xạ tenant tới một định danh đích nhận đã được quản trị, kiểm tra quyền thay đổi ánh xạ và bảo vệ credential tương ứng. Nếu số lượng channel thay đổi lớn hoặc cần định tuyến linh hoạt theo dữ liệu runtime, Web API có thể dễ quản lý hơn nhiều webhook URL.

## 9. Xử lý rate limit, retry và lỗi gửi

Slack có thể giới hạn tần suất nhận message. Thiết kế sender cần điều tiết lưu lượng, đặc biệt khi nhiều sự kiện cùng phát sinh sau một đợt lỗi. Khi nhận HTTP 429, đọc `Retry-After` nếu response cung cấp và chỉ gửi lại sau khoảng chờ đó. Không retry liên tục trong vòng lặp ngắn.

| Tình huống | Cách xử lý |
|---|---|
| HTTP 200 và body `ok` | Đánh dấu yêu cầu gửi đã được Slack tiếp nhận |
| HTTP 429 | Tôn trọng `Retry-After`, xếp message vào hàng đợi gửi lại |
| HTTP 400 hoặc payload bị từ chối | Kiểm tra JSON, trường bắt buộc và Block Kit; sửa dữ liệu trước khi gửi lại |
| HTTP 403 hoặc 404 | Kiểm tra webhook còn hiệu lực, app/workspace và quyền truy cập channel; không retry vô hạn |
| HTTP 5xx hoặc lỗi mạng tạm thời | Retry có giới hạn với exponential backoff và jitter |
| Timeout sau khi gửi | Xem kết quả là chưa xác định; tránh retry mù vì Slack có thể đã đăng message |

Incoming Webhook không cung cấp khóa idempotency để Slack tự loại bỏ các lần gửi trùng. Nếu timeout xảy ra sau khi Slack đã nhận message, lần retry có thể tạo một message thứ hai. Để giảm trùng lặp, gắn mã sự kiện nội bộ vào bản ghi gửi, chống enqueue trùng trong hệ thống và giới hạn số lần thử. Với các cảnh báo quan trọng, lưu trạng thái gửi và kết quả không xác định để có thể đối soát hoặc xử lý thủ công.

Với lưu lượng cao, đưa yêu cầu gửi vào queue hoặc transactional outbox để tách giao dịch nghiệp vụ khỏi việc gọi Slack. Worker gửi theo tốc độ được cấu hình, tôn trọng `Retry-After`, áp dụng backoff và chuyển message lỗi kéo dài sang dead-letter queue. Có thể gộp nhiều cập nhật giống nhau hoặc gom các diễn biến của cùng một sự cố vào thread để giảm nhiễu.

Không phải mọi lỗi đều có thể giải quyết bằng retry. URL sai hoặc đã bị thu hồi, app mất quyền, channel không còn hợp lệ và payload sai cấu trúc là lỗi cần sửa cấu hình hoặc dữ liệu. Retry các lỗi này chỉ làm tăng tải và che khuất nguyên nhân thật.

## 10. Kiểm thử sender mà không gửi vào channel thật

Tách formatter, bộ chọn đích và HTTP sender để có thể kiểm thử độc lập. Với sender, dùng mock HTTP server như MockWebServer hoặc WireMock để kiểm tra request mà không cần workspace Slack thật.

Các trường hợp nên có:

- Gửi văn bản: kiểm tra HTTP method là POST, `Content-Type` là JSON và payload chứa đúng `text`.
- Gửi Block Kit: kiểm tra `blocks` có cấu trúc hợp lệ và có nội dung `text` dự phòng.
- Gửi vào thread: kiểm tra `thread_ts` lấy từ message cha được truyền nguyên vẹn.
- Thành công: response HTTP 200 với body `ok` được coi là đã tiếp nhận.
- Lỗi phía Slack: kiểm tra cách xử lý 400, 403, 404, 429 và 5xx.
- Timeout và lỗi mạng: kiểm tra trạng thái gửi chưa xác định, giới hạn retry và khả năng tạo bản ghi lỗi.
- Bảo mật log: xác nhận URL webhook không xuất hiện trong log hoặc exception message do ứng dụng tự tạo.
- Định tuyến: kiểm tra mỗi loại sự kiện được ánh xạ tới đúng sender và không nhận URL tùy ý từ request.

Kiểm thử tích hợp cuối cùng nên dùng workspace và channel thử nghiệm riêng. Gửi một message có mã test dễ nhận biết, xác nhận nó xuất hiện ở đúng channel, rồi kiểm tra log và metrics. Không chạy kiểm thử tự động liên tục trên channel production vì chính các test message có thể tạo nhiễu cho người trực.

## 11. Theo dõi và vận hành

Ghi log có cấu trúc với mã sự kiện, loại thông báo, định danh đích nhận nội bộ, số lần thử, thời gian gửi và nhóm lỗi. Có thể ghi channel ID nếu chính sách bảo mật cho phép. Tuyệt đối không ghi webhook URL, secret hoặc payload chứa dữ liệu nhạy cảm.

Theo dõi các chỉ số như số message được Slack tiếp nhận, số lỗi theo nhóm HTTP, số lần retry, độ trễ gửi, số message trong queue và số message chuyển sang dead-letter queue. Cảnh báo khi một webhook liên tục lỗi hoặc khi hàng đợi tăng bất thường. Một response `ok` chỉ xác nhận Slack đã tiếp nhận yêu cầu đăng message; nó không chứng minh người nhận đã đọc hoặc hành động theo thông báo.

Khi xoay vòng webhook, cập nhật secret ở môi trường triển khai, xác nhận sender mới gửi được vào channel dự kiến, rồi thu hồi URL cũ. Nên có quy trình xử lý khi credential bị lộ và giới hạn quyền truy cập secret theo service cần gửi thông báo.

## 12. Checklist trước khi sử dụng

- [ ] Incoming Webhook đã được bật trong Slack app và được ủy quyền đúng channel.
- [ ] Mỗi webhook URL được quản lý như một secret, không nằm trong Git hoặc log.
- [ ] Cấu hình phân tách theo môi trường và đích nhận.
- [ ] Backend ánh xạ loại sự kiện tới đích nhận đã cho phép, không nhận URL tùy ý từ request.
- [ ] Payload có `text` phù hợp; Block Kit được kiểm tra trước khi gửi.
- [ ] `thread_ts` chỉ dùng khi có timestamp hợp lệ của message cha.
- [ ] Có timeout, điều tiết lưu lượng, xử lý 429 và retry có giới hạn.
- [ ] Timeout được coi là kết quả chưa xác định để hạn chế message trùng.
- [ ] Có log và metrics mà không làm lộ URL hoặc dữ liệu nhạy cảm.
- [ ] Đã kiểm thử thành công, lỗi, timeout và định tuyến trong workspace thử nghiệm.

Incoming Webhook là lựa chọn gọn cho luồng thông báo một chiều có đích nhận ổn định. Khi cấu hình URL như một bí mật, định tuyến bằng khóa nội bộ, kiểm soát lưu lượng và xử lý kết quả gửi chưa xác định, ứng dụng Java/Spring có thể phát cảnh báo tới Slack một cách dễ quản lý. Khi yêu cầu mở rộng sang định tuyến động hoặc quản lý message, hãy chuyển phần gửi tương ứng sang Slack Web API.
