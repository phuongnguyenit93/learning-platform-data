# Gửi HTTP POST với JSON và Content-Type phù hợp

Incoming Webhook nhận một HTTP `POST` chứa payload JSON tại URL do Slack cấp. Để gửi message đúng cách, ứng dụng Java/Spring cần dùng đúng URL webhook, đặt `Content-Type: application/json`, mã hóa body thành JSON UTF-8 hợp lệ và kiểm tra response của Slack. Một request có thể đến đúng endpoint nhưng vẫn bị từ chối nếu body sai cấu trúc hoặc header mô tả sai kiểu dữ liệu.

Trong module `SUPPORT_NOTIFICATION_SLACK`, Incoming Webhook phù hợp với luồng thông báo một chiều tới channel đã được cấu hình. URL webhook là credential bí mật và gắn với đích nhận được ủy quyền. Bài này tập trung vào cấu trúc HTTP request, JSON payload, cách gửi bằng Spring WebClient, đọc response và kiểm thử để thông báo được tiếp nhận đúng cách.

## 1. Cấu trúc một HTTP request gửi webhook

Một request cơ bản có ba thành phần:

1. **Method và URL:** dùng `POST` tới URL Incoming Webhook được Slack cấp.
2. **HTTP headers:** đặt `Content-Type: application/json` để khai báo body là JSON.
3. **Request body:** chứa JSON payload với nội dung message, thường bắt đầu bằng trường `text`.

Ví dụ minh họa:

```http
POST /services/REDACTED/REDACTED/REDACTED HTTP/1.1
Host: hooks.slack.com
Content-Type: application/json

{
  "text": "Dịch vụ billing-api đã triển khai thành công lên staging."
}
```

Đường dẫn trong ví dụ đã được thay bằng giá trị giả. Trong thực tế, dùng nguyên URL do Slack cấp; không tự ghép, sửa hoặc lưu URL thật trong tài liệu hay log. URL thường chứa các thành phần bí mật, vì vậy ai có URL có thể gửi message tới channel được liên kết.

`Content-Type` mô tả định dạng của request body. Với payload JSON, giá trị phù hợp là `application/json`. Header `Accept` mô tả kiểu response client mong muốn; có thể đặt `Accept: text/plain` vì Incoming Webhook thường trả về nội dung văn bản `ok`, nhưng header này không thay thế `Content-Type` của request.

JSON được truyền dưới dạng UTF-8. Dùng thư viện serialize JSON để xử lý dấu tiếng Việt, dấu nháy kép, dấu gạch chéo và ký tự xuống dòng. Không nối chuỗi thủ công để tạo JSON vì nội dung message có thể chứa ký tự cần escape.

## 2. Payload JSON tối thiểu

Payload đơn giản nhất dùng trường `text`:

```json
{
  "text": "Có 3 giao dịch cần kiểm tra trong môi trường production."
}
```

Trường `text` chứa nội dung Slack sẽ hiển thị. Nên viết thông báo ngắn gọn, nêu sự kiện và thông tin giúp người nhận quyết định hành động tiếp theo. Ví dụ:

```json
{
  "text": "[HIGH] payment-service không kết nối được database. Mã sự cố: INC-4821. Xem chi tiết tại https://monitor.example.invalid/incidents/INC-4821"
}
```

URL trong ví dụ thuộc miền minh họa. Trong ứng dụng thực tế, chỉ gửi liên kết mà người nhận được phép truy cập. Không đặt token, mật khẩu, dữ liệu thanh toán hoặc nội dung nhạy cảm vào message.

Nếu tạo payload bằng Java, có thể dùng `Map` hoặc DTO rồi để Jackson serialize:

```java
Map<String, Object> payload = Map.of(
        "text", "Dịch vụ billing-api đã triển khai thành công."
);
```

Khi `payload` được truyền vào `WebClient.bodyValue`, Spring dùng HTTP message codec phù hợp để serialize object thành JSON, nếu ứng dụng đã có JSON codec như Jackson. Cách này xử lý escaping đúng chuẩn và tránh lỗi khi message có dấu tiếng Việt hoặc ký tự đặc biệt.

## 3. Content-Type và encoding

`Content-Type` cần khớp với định dạng thực tế của body. Nếu body là JSON, gửi `application/json`. Nếu gửi một chuỗi văn bản thuần nhưng lại khai báo JSON, Slack sẽ cố phân tích chuỗi đó như JSON và có thể trả lỗi payload. Ngược lại, nếu body là JSON nhưng header khai báo kiểu khác, server hoặc proxy có thể diễn giải không đúng.

| Request body | Content-Type phù hợp | Ghi chú |
|---|---|---|
| JSON object được serialize | `application/json` | Lựa chọn chuẩn cho Incoming Webhook |
| JSON string tự tạo | `application/json` | Chuỗi phải là JSON hoàn chỉnh, có dấu ngoặc và escape hợp lệ |
| Văn bản thuần | `text/plain` | Không dùng thay cho payload JSON của Incoming Webhook |
| Multipart form | `multipart/form-data` | Không phải định dạng request thông thường cho Incoming Webhook |

Ví dụ body sai:

```text
text=Deploy completed
```

Đây là nội dung dạng form, không phải JSON object. Nếu dùng JSON, body phải có dạng:

```json
{
  "text": "Deploy completed"
}
```

### Ký tự tiếng Việt và ký tự đặc biệt

Khi gửi thông báo tiếng Việt, body phải được mã hóa UTF-8 để Slack hiển thị chính xác. Với Jackson và Spring WebClient, để thư viện xử lý việc serialize object thay vì tự chuyển chuỗi qua charset mặc định của máy.

Ví dụ message chứa dấu nháy kép, xuống dòng và dấu tiếng Việt:

```java
String message = "Cảnh báo: \"dịch vụ thanh toán\" bị lỗi.\n" +
        "Nhóm trực kiểm tra cấu hình kết nối.";

Map<String, Object> payload = Map.of("text", message);
```

Serializer sẽ escape dấu nháy kép và ký tự xuống dòng theo cú pháp JSON. Không tự thay dấu xuống dòng bằng chuỗi ký tự `\\n` nếu mục tiêu là xuống dòng thật trong message; hãy để serializer chuyển ký tự newline thành escape sequence JSON.

## 4. Gửi JSON bằng Spring WebClient

`WebClient` là HTTP client của Spring WebFlux và có thể dùng trong cả ứng dụng reactive lẫn ứng dụng Spring MVC nếu dependency phù hợp đã được thêm. Ví dụ sau nhận một `Map`, đặt Content-Type JSON, gửi POST và kiểm tra cả HTTP status lẫn response body.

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
public class SlackWebhookClient {
    private final WebClient webClient;
    private final URI webhookUri;

    public SlackWebhookClient(
            WebClient.Builder builder,
            @Value("${integrations.slack.webhook-url}") String webhookUrl) {
        this.webClient = builder.build();
        this.webhookUri = URI.create(webhookUrl);
    }

    public Mono<Void> send(String message) {
        if (message == null || message.isBlank()) {
            return Mono.error(
                    new IllegalArgumentException("Message must not be blank"));
        }

        Map<String, Object> payload = Map.of("text", message);

        return webClient.post()
                .uri(webhookUri)
                .contentType(MediaType.APPLICATION_JSON)
                .accept(MediaType.TEXT_PLAIN)
                .bodyValue(payload)
                .exchangeToMono(response -> response.bodyToMono(String.class)
                        .defaultIfEmpty("")
                        .flatMap(body -> {
                            boolean accepted = response.statusCode().is2xxSuccessful()
                                    && "ok".equals(body.trim());
                            if (accepted) {
                                return Mono.empty();
                            }
                            return Mono.error(new SlackWebhookException(
                                    response.statusCode().value(),
                                    sanitizeSlackResponse(body)));
                        }))
                .timeout(Duration.ofSeconds(5));
    }

    private String sanitizeSlackResponse(String body) {
        if (body == null || body.isBlank()) {
            return "empty response";
        }
        return body.trim().substring(0, Math.min(body.trim().length(), 200));
    }
}
```

`SlackWebhookException` là exception nội bộ cần định nghĩa trong ứng dụng. Phương thức `sanitizeSlackResponse` chỉ minh họa cách giới hạn response được giữ để chẩn đoán; nếu ghi response ra log, cần lọc dữ liệu theo chính sách bảo mật. Tuyệt đối không đưa `webhookUri` vào message của exception hoặc log.

Một số điểm trong ví dụ:

- `.post()` tạo HTTP POST.
- `.uri(webhookUri)` sử dụng URL webhook lấy từ cấu hình bí mật.
- `.contentType(MediaType.APPLICATION_JSON)` đặt request header `Content-Type` đúng với JSON body.
- `.accept(MediaType.TEXT_PLAIN)` mô tả kiểu response mong muốn; đây là header tùy chọn.
- `.bodyValue(payload)` chuyển object thành JSON thông qua codec của Spring.
- `.exchangeToMono(...)` cho phép kiểm tra HTTP status và nội dung body trong cùng một nhánh xử lý.
- `.timeout(...)` giới hạn thời gian chờ; timeout không chứng minh Slack chưa nhận request.

Nếu dùng `retrieve()` thay cho `exchangeToMono`, cần cấu hình `onStatus` để ánh xạ HTTP lỗi thành exception phù hợp. Không nên chỉ gọi `bodyToMono(String.class)` rồi bỏ qua response; điều đó có thể khiến ứng dụng ghi nhận thành công dù Slack trả body lỗi ở một phản hồi mà HTTP status không đủ để diễn tả.

## 5. Cấu hình URL webhook trong Spring

Không ghi URL webhook thật vào `application.yml` được commit lên Git. Chỉ khai báo tên biến môi trường:

```yaml
integrations:
  slack:
    webhook-url: ${SLACK_WEBHOOK_URL}
```

Ở môi trường triển khai, `SLACK_WEBHOOK_URL` phải được cấp từ secret manager hoặc kho bí mật của nền tảng. Nếu có nhiều đích nhận, khai báo nhiều secret riêng và ánh xạ loại thông báo sang một cấu hình nội bộ đã được cho phép.

Ví dụ:

```text
PAYMENT_FAILURE       -> SLACK_WEBHOOK_OPS
DEPLOYMENT_COMPLETED -> SLACK_WEBHOOK_RELEASE
TICKET_CREATED       -> SLACK_WEBHOOK_SUPPORT
```

Không nhận URL webhook tùy ý từ query parameter, request body hoặc dữ liệu do người dùng nhập. Backend chỉ nên chọn giữa những đích đã được cấu hình và kiểm soát. Điều này tránh biến sender thành một endpoint có thể gửi HTTP tới địa chỉ bất kỳ và hạn chế nguy cơ gửi nhầm channel.

Khi ứng dụng khởi động, có thể kiểm tra cấu hình URL có mặt và đúng cú pháp URI, nhưng không cần in giá trị. Nếu thiếu secret, báo lỗi cấu hình bằng tên biến như `SLACK_WEBHOOK_URL`; không đưa giá trị bí mật vào thông báo lỗi.

## 6. Gửi Block Kit trong JSON body

Incoming Webhook cũng nhận payload có trường `blocks` để trình bày message bằng Block Kit. Ví dụ:

```json
{
  "text": "Triển khai billing-api lên staging thành công, phiên bản 2.4.1.",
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

Với message dùng blocks, nên có `text` ở cấp cao nhất làm nội dung dự phòng và hỗ trợ công nghệ đọc màn hình. Kiểm tra payload theo schema Block Kit trước khi gửi; block sai loại hoặc thiếu trường bắt buộc có thể khiến Slack từ chối request.

Khi tạo JSON từ dữ liệu động, dùng object/DTO rồi serialize. Không ghép JSON bằng cách nối chuỗi, đặc biệt với nội dung đến từ ticket, tên người dùng hoặc log lỗi. Chuẩn hóa và giới hạn độ dài dữ liệu trước khi đưa vào block.

## 7. Gửi message vào thread

Nếu có timestamp của message cha, payload có thể thêm `thread_ts` để đăng message trong thread:

```json
{
  "text": "Đã khôi phục kết nối database và đang theo dõi thêm.",
  "thread_ts": "1700000000.000100"
}
```

`thread_ts` phải là timestamp hợp lệ của message gốc trong channel gắn với webhook. Không tự tạo timestamp từ thời gian hiện tại. Incoming Webhook thường chỉ trả `ok` khi gửi thành công, không trả `ts` và `channel` của message mới như phương thức `chat.postMessage`. Nếu quy trình cần lấy timestamp của message vừa gửi để tiếp tục quản lý thread, dùng Web API phù hợp hơn.

## 8. Đọc và xử lý response của Slack

Khi request được tiếp nhận, Incoming Webhook thường trả HTTP `200 OK` với body văn bản `ok`. Ứng dụng nên kiểm tra cả status và body để phân biệt việc Slack chấp nhận request với các phản hồi lỗi.

| Kết quả | Ý nghĩa | Cách xử lý |
|---|---|---|
| HTTP 200, body `ok` | Slack đã tiếp nhận yêu cầu đăng message | Ghi nhận đã gửi được Slack chấp nhận |
| HTTP 400 | Payload hoặc request không hợp lệ | Kiểm tra JSON, Content-Type và schema Block Kit; sửa trước khi gửi lại |
| HTTP 403 | Workspace hoặc chính sách có thể chặn thao tác | Kiểm tra trạng thái app và quyền được cấp |
| HTTP 404 | URL webhook có thể sai, không còn hoạt động hoặc không tồn tại | Kiểm tra secret, workspace và trạng thái webhook |
| HTTP 429 | Đã vượt giới hạn tần suất | Đọc `Retry-After` nếu có và xếp lịch gửi lại |
| HTTP 5xx | Lỗi tạm thời ở phía dịch vụ | Retry có giới hạn với backoff và jitter |
| Timeout hoặc mất kết nối | Không biết chắc Slack đã tiếp nhận request hay chưa | Ghi trạng thái chưa xác định; tránh retry mù gây message trùng |

Các status và nội dung lỗi cụ thể phụ thuộc phản hồi thực tế của Slack. Hãy giữ lại mã lỗi đã được làm sạch để chẩn đoán, nhưng không ghi URL webhook hoặc payload nhạy cảm. Một response `ok` chỉ xác nhận Slack đã tiếp nhận yêu cầu; nó không chứng minh người nhận đã đọc message.

### Phân biệt lỗi request và lỗi nghiệp vụ

- Nếu Slack báo lỗi payload, kiểm tra JSON có parse được không, `text` có hợp lệ không và blocks có đúng schema không.
- Nếu URL không hợp lệ hoặc webhook bị thu hồi, cập nhật lại credential qua quy trình quản trị Slack.
- Nếu nhận rate limit, điều tiết lưu lượng và tôn trọng thời gian chờ; thay URL không phải cách xử lý rate limit.
- Nếu timeout, không kết luận message chắc chắn thất bại. Slack có thể đã đăng message trước khi response bị mất.

Không retry mọi lỗi theo cùng một chính sách. Lỗi cấu hình và payload cần sửa nguyên nhân; chỉ lỗi tạm thời mới phù hợp với retry tự động.

## 9. Kiểm thử HTTP request

Tách phần tạo payload khỏi phần gửi HTTP để kiểm thử độc lập. Dùng MockWebServer, WireMock hoặc mock HTTP server tương đương để kiểm tra request mà không cần gửi message tới Slack thật.

Các điểm cần xác minh:

1. HTTP method là `POST` và request đi tới URL cấu hình của môi trường test.
2. Header `Content-Type` là `application/json`.
3. Body parse được thành JSON object và chứa trường `text` hoặc `blocks` như mong đợi.
4. Nội dung tiếng Việt, dấu nháy kép, dấu gạch chéo và newline được serialize đúng.
5. `thread_ts` được truyền đúng nếu gửi message vào thread.
6. HTTP 200 với body `ok` được coi là thành công.
7. HTTP 400, 403, 404, 429, 5xx và body không mong đợi được xử lý theo từng nhóm lỗi.
8. Timeout không tự động tạo retry vô hạn hoặc gửi message trùng.
9. URL webhook không xuất hiện trong log, exception hoặc test report.

Ví dụ kiểm tra logic formatter bằng JUnit có thể xác nhận object trước khi gửi:

```java
@Test
void createsJsonPayloadWithVietnameseText() {
    String message = "Cảnh báo: dịch vụ đã khôi phục.\nNhóm trực đã nhận việc.";

    Map<String, Object> payload = Map.of("text", message);

    assertEquals(message, payload.get("text"));
}
```

Đây chỉ là kiểm tra đơn vị cho dữ liệu đầu vào. Kiểm thử HTTP bằng mock server vẫn cần thiết để xác nhận Spring thực sự gửi đúng header và JSON body. Kiểm thử tích hợp cuối cùng nên dùng workspace và channel thử nghiệm riêng, với message có mã test để dễ nhận diện.

## 10. Bảo mật và vận hành

- Lưu URL webhook trong secret manager hoặc biến môi trường được bảo vệ; không commit vào Git.
- Không ghi URL, request target đầy đủ, token hoặc payload nhạy cảm vào log. Tắt wire logging chứa header/body ở môi trường production.
- Dùng HTTPS tới Slack; không tắt kiểm tra chứng thư TLS để khắc phục lỗi kết nối.
- Chỉ cho phép các loại sự kiện nội bộ đã xác định chọn đích nhận; không nhận URL từ input không đáng tin.
- Đặt timeout kết nối và phản hồi hợp lý. Khi timeout sau POST, xem kết quả là chưa xác định.
- Điều tiết số request theo channel và loại thông báo. Khi gặp 429, đọc `Retry-After` và đẩy lịch gửi vào queue.
- Dùng retry có giới hạn, exponential backoff và jitter cho lỗi tạm thời; không retry payload sai hoặc URL đã bị thu hồi.
- Ghi log mã sự kiện, đích nhận nội bộ, thời gian gửi, HTTP status và nhóm lỗi đã làm sạch.
- Theo dõi tỷ lệ thành công, số lỗi theo status, độ trễ, số lần retry và độ dài queue.

Nếu cần gửi nhiều thông báo cùng lúc, đưa công việc vào queue hoặc transactional outbox. Worker có thể giới hạn tốc độ, gộp cảnh báo trùng và chuyển message lỗi kéo dài sang dead-letter queue. Điều này giúp một đợt sự cố không tạo ra hàng trăm message dồn dập trong channel.

## 11. Checklist trước khi đưa vào sử dụng

- [ ] Request sử dụng HTTP `POST` tới URL Incoming Webhook hợp lệ.
- [ ] Header `Content-Type` là `application/json`.
- [ ] Body là JSON hợp lệ và được serialize bằng thư viện phù hợp.
- [ ] Nội dung tiếng Việt được gửi bằng UTF-8 và hiển thị đúng.
- [ ] Payload có `text` phù hợp; Block Kit tuân theo schema Slack.
- [ ] `thread_ts` chỉ dùng với timestamp hợp lệ của message cha.
- [ ] Ứng dụng kiểm tra HTTP status và response body `ok`.
- [ ] Có phân loại lỗi payload, quyền, webhook không hợp lệ, rate limit và lỗi tạm thời.
- [ ] Timeout được xử lý như kết quả chưa xác định để tránh gửi trùng.
- [ ] URL webhook và payload nhạy cảm không xuất hiện trong log.
- [ ] Đã kiểm thử header, body, encoding, response và retry bằng mock server hoặc workspace thử nghiệm.

Gửi Incoming Webhook đúng cách bắt đầu từ một HTTP POST có JSON body hợp lệ và `Content-Type` khớp với body. Khi để Spring serialize object, kiểm tra response, bảo vệ URL bí mật và xử lý riêng từng nhóm lỗi, ứng dụng Java/Spring có thể gửi thông báo Slack ổn định và giảm nguy cơ gửi sai định dạng hoặc tạo nhiễu khi có sự cố.
