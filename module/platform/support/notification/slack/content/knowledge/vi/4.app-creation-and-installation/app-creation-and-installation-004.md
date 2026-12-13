# Bật Incoming Webhooks khi chọn cơ chế webhook

## 1. Khi nào nên chọn Incoming Webhooks?

Incoming Webhooks là cách để ứng dụng gửi một HTTP POST chứa JSON tới Slack và tạo một message trong channel đã liên kết với webhook. Cơ chế này phù hợp với ứng dụng Java/Spring cần phát cảnh báo hoặc cập nhật theo một chiều, chẳng hạn thông báo tác vụ nền hoàn tất, báo lỗi vận hành hay gửi sự kiện nghiệp vụ tới một channel cố định.

Bạn nên cân nhắc Incoming Webhooks khi:

- Ứng dụng chủ yếu cần đăng message, không cần đọc lịch sử hoặc quản lý message đã gửi.
- Đích nhận tương đối ổn định, ví dụ một webhook dành cho channel vận hành và một webhook khác dành cho channel báo cáo.
- Muốn gửi nội dung văn bản hoặc Block Kit bằng một request HTTP đơn giản.
- Muốn giữ phần tích hợp gửi tin ở một adapter nhỏ, tách khỏi logic nghiệp vụ.

Web API phù hợp hơn khi ứng dụng cần chọn channel linh hoạt theo từng sự kiện, đọc dữ liệu Slack, cập nhật hoặc xóa message, quản lý nhiều thao tác hội thoại hay cần các khả năng khác ngoài việc đăng message. Incoming Webhooks gắn với channel đã chọn khi tạo webhook; trường `channel` trong JSON không phải cơ chế để đổi đích gửi tùy ý.

Trong module `SUPPORT_NOTIFICATION_SLACK`, Incoming Webhooks là một trong các phương thức tích hợp chính cho hệ thống thông báo Java/Spring. Dù chọn webhook hay Web API, ứng dụng vẫn cần định tuyến đúng người nhận, bảo vệ credential, xử lý lỗi gửi, kiểm soát tần suất và kiểm thử bằng channel phù hợp.

## 2. Phân biệt bật tính năng với tạo webhook

Trong Slack, có hai việc liên quan nhưng khác nhau:

1. **Bật tính năng Incoming Webhooks trên Slack app:** cho phép app sử dụng cơ chế webhook.
2. **Tạo một webhook cho workspace và channel cụ thể:** hoàn tất bước ủy quyền, chọn channel và nhận webhook URL để ứng dụng sử dụng.

Chỉ bật công tắc tính năng chưa tạo ra URL gửi tin. Ngược lại, có URL webhook nghĩa là một webhook đã được cấp cho một lần cài đặt và đích channel cụ thể. Cần quản lý cả cấu hình app lẫn webhook được tạo.

## 3. Bật Incoming Webhooks trong Slack app

### 3.1. Mở hoặc tạo Slack app

Truy cập trang quản lý ứng dụng tại [Slack API: Your Apps](https://api.slack.com/apps). Chọn app đã có hoặc tạo app mới trong workspace dùng để phát triển. Nếu tổ chức quản lý app tập trung, hãy sử dụng app đã được người quản trị phê duyệt và làm theo quy trình nội bộ.

Kiểm tra đúng app và workspace trước khi thay đổi. Một app có thể được cài ở nhiều workspace theo quy trình phân phối riêng; webhook URL được cấp trong quá trình cài đặt phải gắn với đúng workspace và channel mà ứng dụng dự kiến gửi tới.

### 3.2. Bật công tắc Incoming Webhooks

Trong trang cấu hình Slack app:

1. Mở mục **Incoming Webhooks** trong phần tính năng của app.
2. Bật **Activate Incoming Webhooks** sang trạng thái **On**.
3. Kiểm tra app đã lưu trạng thái bật tính năng.

Sau bước này, app đã cho phép sử dụng Incoming Webhooks. Bạn vẫn cần thêm webhook cho workspace và channel trước khi có URL để cấu hình trong Java/Spring.

### 3.3. Kiểm tra OAuth scope

Incoming Webhooks sử dụng OAuth scope `incoming-webhook`. Khi tạo webhook qua quy trình ủy quyền của Slack, scope này được yêu cầu để Slack cấp webhook URL. Trong trang **OAuth & Permissions**, kiểm tra phần scope của app và quy trình cài đặt tương ứng.

Nếu app được quản lý bằng manifest, phần cấu hình liên quan có thể được khai báo như sau:

```yaml
features:
  incoming_webhooks: true

oauth_config:
  scopes:
    bot:
      - incoming-webhook
```

Manifest mô tả tính năng và scope mà app yêu cầu. Nó không tự chọn channel và không tự tạo URL webhook. Việc cài đặt hoặc cấp quyền vẫn cần hoàn tất qua quy trình OAuth của workspace.

Scope `incoming-webhook` phục vụ cơ chế Incoming Webhooks. Nếu ứng dụng đồng thời gọi Web API như `chat.postMessage`, cần đánh giá và khai báo scope Web API tương ứng, ví dụ `chat:write`. Không thêm scope `chat:write` chỉ vì app gửi webhook; đó là quyền cho một cơ chế API khác.

## 4. Thêm webhook vào workspace và chọn channel

Sau khi bật Incoming Webhooks, mở lại mục **Incoming Webhooks** và tìm thao tác **Add New Webhook to Workspace**. Slack sẽ chuyển sang quy trình xác nhận cài đặt hoặc ủy quyền.

Thực hiện theo các bước:

1. Chọn workspace mà ứng dụng cần gửi thông báo.
2. Xem lại tên app và quyền được yêu cầu.
3. Chọn channel đích trong danh sách channel mà tài khoản thực hiện ủy quyền có thể chọn.
4. Xác nhận **Allow** hoặc hoàn tất bước phê duyệt theo giao diện Slack.
5. Quay lại trang Incoming Webhooks của app và kiểm tra webhook mới xuất hiện trong danh sách.

Nếu workspace yêu cầu admin phê duyệt ứng dụng, người phát triển có thể cần gửi yêu cầu cài đặt và chờ admin chấp thuận. Việc bật công tắc trong app không vượt qua chính sách quản trị của workspace.

Sau khi ủy quyền thành công, Slack hiển thị webhook URL gắn với channel đã chọn. Lưu URL vào secret manager hoặc cơ chế quản lý secret của môi trường chạy. Không đưa URL vào mã nguồn, file cấu hình được commit, ticket công khai, ảnh chụp màn hình hoặc log.

### 4.1. Một channel hay nhiều channel?

Một webhook được liên kết với channel đích khi tạo. Nếu ứng dụng cần gửi tới nhiều channel, hãy tạo webhook tương ứng cho từng channel và lưu chúng thành các cấu hình riêng. Ví dụ:

| Khóa định tuyến trong ứng dụng | Webhook cấu hình | Loại thông báo |
| --- | --- | --- |
| `platform-operations` | Secret webhook của channel vận hành | Cảnh báo sức khỏe dịch vụ, lỗi hạ tầng. |
| `report-operations` | Secret webhook của channel báo cáo | Kết quả tác vụ xuất hoặc đồng bộ báo cáo. |
| `business-alerts` | Secret webhook của channel nghiệp vụ | Sự kiện cần bộ phận nghiệp vụ tiếp nhận. |

Các tên trên là khóa cấu hình do ứng dụng định nghĩa. URL thực tế do Slack cấp và cần được lưu riêng theo workspace, môi trường và channel. Không dùng một URL production cho staging hoặc cho một workspace khác.

Nếu cần chọn channel động theo dữ liệu sự kiện với số lượng đích thay đổi thường xuyên, Web API thường phù hợp hơn vì request `chat.postMessage` nhận channel ID làm tham số. Với Incoming Webhooks, router phải chọn đúng URL đã được tạo cho đích cần gửi.

## 5. Hiểu cấu trúc và giới hạn của webhook URL

Webhook URL là credential dạng URL. Bất kỳ ai có URL đều có thể sử dụng nó để đăng message vào đích đã liên kết, trong phạm vi Slack cho phép. Vì vậy, cần coi URL này có độ nhạy tương đương token.

Một vài đặc điểm cần ghi nhớ:

- URL được Slack cấp; ứng dụng không tự tạo URL theo tên channel.
- URL gắn với workspace và channel đã chọn trong bước ủy quyền.
- Payload không thể đổi channel đích bằng cách thêm trường `channel`.
- Webhook chủ yếu phục vụ đăng message; các thao tác đọc lịch sử, chỉnh sửa hoặc xóa message cần cơ chế API phù hợp.
- Nếu cần gửi vào thread, payload có thể cung cấp `thread_ts` của message gốc trong channel đã liên kết. Ứng dụng phải có cách lấy và lưu timestamp đó; không thể suy ra timestamp từ webhook URL.

Không đặt webhook URL trong frontend hoặc gửi URL cho trình duyệt người dùng. Request phải được thực hiện từ backend có quyền quản lý secret. Nếu nghi ngờ URL bị lộ, hãy gỡ hoặc thay webhook theo quy trình quản lý app của Slack, cập nhật secret trong môi trường triển khai và xác minh URL cũ không còn được sử dụng.

## 6. Gửi một message thử bằng HTTP

Incoming Webhooks nhận HTTP POST với payload JSON. Một message văn bản tối thiểu có thể như sau:

```json
{
  "text": "Kiểm tra kết nối Slack từ môi trường staging."
}
```

Có thể thử bằng HTTP client từ máy phát triển hoặc một công cụ kiểm thử API. Ví dụ lệnh dưới đây dùng biến môi trường để tham chiếu URL, tránh ghi secret trực tiếp vào file lệnh:

```bash
curl -X POST \
  -H 'Content-Type: application/json' \
  --data '{"text":"Kiểm tra kết nối Slack từ staging."}' \
  "$SLACK_INCOMING_WEBHOOK_URL"
```

Đặt `SLACK_INCOMING_WEBHOOK_URL` trong môi trường thử nghiệm từ secret manager hoặc kho secret cục bộ an toàn. Không thay biến bằng URL thật trong tài liệu, lịch sử shell được chia sẻ hoặc log CI.

Khi request hợp lệ, Slack thường trả HTTP `200` cùng nội dung văn bản `ok`. Nếu URL không hợp lệ, webhook không còn hoạt động, payload sai hoặc workspace từ chối đăng tin, response có thể là lỗi HTTP hoặc nội dung lỗi dạng văn bản. Adapter cần kiểm tra cả trạng thái HTTP và nội dung phản hồi theo hợp đồng của webhook, không chỉ giả định request đã thành công vì không có exception ở tầng gọi HTTP.

## 7. Gửi Block Kit qua Incoming Webhooks

Incoming Webhooks có thể nhận payload chứa Block Kit. Cách này hữu ích khi thông báo có nhiều trường như môi trường, mức độ nghiêm trọng, mã tác vụ và liên kết tới trang chi tiết.

Ví dụ payload:

```json
{
  "text": "Tác vụ EXP-8241 thất bại trong production.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Tác vụ xuất báo cáo thất bại"
      }
    },
    {
      "type": "section",
      "fields": [
        { "type": "mrkdwn", "text": "*Môi trường*\nproduction" },
        { "type": "mrkdwn", "text": "*Mã tác vụ*\nEXP-8241" },
        { "type": "mrkdwn", "text": "*Mức độ*\nERROR" },
        { "type": "mrkdwn", "text": "*Trạng thái*\nThất bại" }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Đã xử lý 8.200 trên 10.000 bản ghi. Vui lòng kiểm tra danh sách lỗi."
      }
    }
  ]
}
```

Trường `text` ở cấp message cung cấp nội dung dự phòng dễ hiểu cho thông báo hoặc trường hợp client không hiển thị đầy đủ blocks. Nội dung trong blocks cần được kiểm tra độ dài và cấu trúc trước khi gửi. Không đưa stack trace đầy đủ, token, webhook URL hoặc dữ liệu cá nhân vào blocks.

Nếu muốn gửi câu trả lời vào thread, có thể bổ sung `thread_ts` với timestamp của message gốc trong channel đã liên kết. Lưu ý rằng phản hồi thành công của Incoming Webhooks chỉ là `ok` và không cung cấp timestamp của message mới. Nếu cần tạo message gốc rồi tiếp tục cập nhật thread, ứng dụng phải lấy timestamp qua một cơ chế khác phù hợp, chẳng hạn luồng sự kiện Slack hoặc Web API với quyền tương ứng. Nếu yêu cầu quản lý thread là trọng tâm của tích hợp, hãy cân nhắc Web API ngay từ đầu.

## 8. Cấu hình Incoming Webhooks trong Java/Spring

### 8.1. Lưu URL ngoài mã nguồn

Trong `application.yml`, chỉ tham chiếu tới biến môi trường hoặc nguồn cấu hình được bảo vệ:

```yaml
slack:
  incoming-webhook-url: ${SLACK_INCOMING_WEBHOOK_URL}
```

Secret manager của nền tảng triển khai sẽ cung cấp giá trị cho `SLACK_INCOMING_WEBHOOK_URL`. Có thể dùng `@ConfigurationProperties` để bind cấu hình vào một lớp chuyên trách và kiểm tra URL có tồn tại khi khởi động. Không log object cấu hình vì nó chứa secret.

Ví dụ lớp cấu hình tối thiểu:

```java
@ConfigurationProperties(prefix = "slack")
public record SlackProperties(String incomingWebhookUrl) {}
```

Đăng ký properties bằng `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties(SlackProperties.class)` trong cấu hình Spring.

### 8.2. Đóng gói thao tác HTTP trong adapter

Ví dụ sau minh họa một adapter dùng Spring `WebClient`. Đây là phần cốt lõi của request; ứng dụng thực tế cần bổ sung xử lý lỗi, timeout, retry có kiểm soát và kiểm tra cấu hình theo môi trường.

```java
@Component
public class SlackWebhookClient {
    private final WebClient webClient;
    private final URI webhookUri;

    public SlackWebhookClient(
            WebClient.Builder builder,
            SlackProperties properties) {
        this.webClient = builder.build();
        this.webhookUri = URI.create(properties.incomingWebhookUrl());
    }

    public Mono<Void> send(Map<String, Object> payload) {
        return webClient.post()
            .uri(webhookUri)
            .contentType(MediaType.APPLICATION_JSON)
            .bodyValue(payload)
            .retrieve()
            .bodyToMono(String.class)
            .flatMap(body -> {
                if ("ok".equalsIgnoreCase(body.trim())) {
                    return Mono.empty();
                }
                return Mono.error(
                    new IllegalStateException("Slack webhook rejected the message")
                );
            });
    }
}
```

Ví dụ giả định `SlackProperties` đã được bind và xác thực trước đó. Trong ứng dụng thực tế, cần cấu hình timeout cho HTTP client và xử lý các exception do `WebClient` phát sinh khi Slack trả mã lỗi HTTP. Khi ghi log, chỉ ghi `eventId`, loại sự kiện, khóa định tuyến và trạng thái gửi; không ghi `webhookUri`, request URL đầy đủ hay object chứa secret.

Lớp nghiệp vụ không nên biết URL webhook. Nó tạo sự kiện thông báo có cấu trúc, router chọn khóa đích, renderer tạo payload, rồi adapter gửi payload tới webhook tương ứng. Nếu có nhiều channel, có thể inject một registry ánh xạ `recipientKey` tới secret URL; registry phải lấy giá trị từ nguồn cấu hình an toàn.

### 8.3. Không gửi Slack bên trong transaction nghiệp vụ

Nếu gửi webhook ngay giữa transaction cập nhật dữ liệu, có thể xảy ra tình huống Slack đã nhận thông báo nhưng transaction sau đó rollback. Ngược lại, dữ liệu có thể commit nhưng ứng dụng dừng trước khi gọi webhook. Với sự kiện cần độ tin cậy cao, hãy ghi một bản ghi Outbox trong cùng transaction với thay đổi nghiệp vụ, sau đó worker nền đọc Outbox và gửi webhook.

Outbox cũng giúp quản lý retry và trạng thái gửi. Tuy nhiên, timeout có thể xảy ra sau khi Slack đã nhận message nhưng trước khi ứng dụng nhận được response. Retry trong trường hợp này có thể tạo message trùng. Nên gắn `eventId` vào nội dung hoặc metadata nội bộ, lưu trạng thái gửi và thiết kế cơ chế chống phát lại ở tầng ứng dụng; không giả định Incoming Webhooks tự bảo đảm idempotency.

## 9. Xử lý lỗi, rate limit và vận hành

Một số tình huống cần được xử lý rõ ràng:

| Tình huống | Hướng xử lý |
| --- | --- |
| HTTP 200 và body `ok` | Đánh dấu lần gửi thành công. |
| Payload không hợp lệ | Kiểm tra JSON, cấu trúc Block Kit, trường bắt buộc và độ dài; không retry nguyên payload sai. |
| URL không hợp lệ hoặc webhook không còn hoạt động | Kiểm tra secret, workspace và trạng thái webhook; sửa cấu hình rồi thử lại. |
| Workspace hoặc channel từ chối đăng tin | Kiểm tra app, channel đã chọn, quyền và chính sách quản trị. |
| HTTP 429 nếu được trả về | Tôn trọng `Retry-After` khi có, giãn cách request và giới hạn số lần retry. |
| Timeout hoặc lỗi mạng | Retry có backoff và jitter trong giới hạn; lưu ý request có thể đã được Slack tiếp nhận. |

Không retry vô hạn. Yêu cầu hết số lần thử cần được lưu lại ở hàng đợi lỗi hoặc bảng trạng thái để người vận hành điều tra. Với thông báo lặp lại của cùng sự cố, hãy gộp hoặc giới hạn tần suất để channel không bị ngập tin.

Theo dõi ít nhất số sự kiện được tạo, số lần gửi thành công, số lần thất bại, độ trễ gửi, số lần retry và số yêu cầu vào hàng đợi lỗi. Log nên có `eventId`, `eventType`, `recipientKey` và trạng thái; tuyệt đối không chứa webhook URL. Nếu một message không tới channel, các thông tin này giúp xác định lỗi ở bước tạo sự kiện, định tuyến hay giao tiếp Slack.

## 10. Kiểm thử trước khi triển khai

Nên kiểm thử theo thứ tự tăng dần:

1. Xác nhận công tắc Incoming Webhooks đang bật trên đúng Slack app.
2. Xác nhận webhook đã được thêm vào đúng workspace và channel thử nghiệm.
3. Nạp URL từ secret của môi trường thử nghiệm và gửi một message văn bản ngắn.
4. Kiểm tra message xuất hiện đúng channel, sau đó thử payload Block Kit.
5. Kiểm tra router chọn đúng URL khi có nhiều `recipientKey`.
6. Mô phỏng response lỗi, timeout và 429 để xác minh chính sách retry.
7. Kiểm tra log, exception và artifact CI không chứa URL hoặc secret.

Unit test nên mock HTTP client hoặc adapter để kiểm tra payload và định tuyến mà không gọi Slack thật. Integration test chỉ nên gửi tới workspace/channel thử nghiệm bằng secret riêng. Không dùng webhook production trong test tự động, tài liệu hoặc ví dụ code.

## 11. Checklist khi bật Incoming Webhooks

- [ ] Đã chọn đúng Slack app và workspace.
- [ ] Đã bật **Activate Incoming Webhooks**.
- [ ] App có scope `incoming-webhook` và workspace đã hoàn tất bước ủy quyền.
- [ ] Đã tạo webhook cho đúng channel và xác minh webhook xuất hiện trong cấu hình app.
- [ ] URL được lưu trong secret manager theo workspace và môi trường.
- [ ] Ứng dụng chọn đúng webhook theo `recipientKey`; không dựa vào trường `channel` trong payload để đổi đích.
- [ ] Đã thử message văn bản và Block Kit trên channel thử nghiệm.
- [ ] Đã kiểm tra lỗi gửi, retry, timeout và việc không ghi secret vào log.

## 12. Nguyên tắc cần ghi nhớ

Bật Incoming Webhooks chỉ mở khả năng sử dụng cơ chế webhook cho Slack app. Muốn gửi được, cần hoàn tất quy trình ủy quyền, chọn channel và nhận URL webhook do Slack cấp. Mỗi URL phải được xem là secret và gắn với đúng workspace, môi trường cùng channel đích.

Incoming Webhooks phù hợp với luồng gửi một chiều tới các đích đã cấu hình. Khi cần định tuyến nhiều channel, hãy quản lý nhiều URL theo khóa định tuyến; khi cần chọn channel linh hoạt, đọc dữ liệu hoặc quản lý message, hãy dùng Web API với scope tương ứng. Trong Java/Spring, đóng gói request trong adapter, kiểm tra phản hồi, xử lý retry có giới hạn và kiểm thử trên channel riêng để thông báo tới đúng nơi mà không làm lộ credential hoặc gây nhiễu.
