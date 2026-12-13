# Channel, username, icon gắn với cấu hình webhook và giới hạn ghi đè

Incoming Webhook của Slack là một điểm gửi đã được cấu hình trước. Khi tạo webhook cho một Slack app, người quản trị chọn workspace và channel đích; danh tính hiển thị của thông báo cũng gắn với cấu hình ứng dụng. Vì vậy, một request gửi đến webhook URL không phải là một lệnh có thể tự chọn channel, username hoặc icon cho từng tin nhắn.

Với app-based Incoming Webhooks hiện nay, channel, username và icon được quản lý trong cấu hình Slack app/webhook. Không nên gửi thêm các trường `channel`, `username`, `icon_url` hoặc `icon_emoji` rồi kỳ vọng chúng ghi đè cấu hình đó. Nếu ứng dụng Java/Spring cần chọn channel động theo loại sự kiện, Slack Web API với `chat.postMessage` thường là lựa chọn phù hợp hơn. Nếu cần giữ Incoming Webhooks, hãy tạo và quản lý webhook riêng cho từng đích đã được phê duyệt.

## 1. Webhook URL gắn với một đích gửi

Incoming Webhook cung cấp URL HTTPS để ứng dụng gửi HTTP POST với payload JSON. URL được tạo trong cấu hình Slack app và liên kết với một workspace installation cùng channel đích đã chọn. Khi ứng dụng gọi URL đó, Slack nhận payload và đăng tin nhắn theo cấu hình webhook.

Có thể hình dung cấu hình như một ánh xạ cố định:

```text
Webhook URL A  -> Workspace công ty -> #deployments
Webhook URL B  -> Workspace công ty -> #support-alerts
Webhook URL C  -> Workspace sandbox -> #dev-notifications
```

Mỗi URL đại diện cho một đích gửi đã cấu hình. Payload có thể thay đổi nội dung, blocks, attachments và một số tùy chọn hiển thị được hỗ trợ, nhưng không được xem là nơi thay đổi đích channel hoặc danh tính gửi. Việc có một URL không đồng nghĩa ứng dụng có thể gửi đến mọi channel trong workspace.

Webhook URL cũng là một bí mật. Bất kỳ ai có URL đều có thể cố gắng sử dụng nó để đăng nội dung vào đích đã cấu hình. Hãy lưu URL trong secret manager hoặc secret store của môi trường, không commit vào Git, không ghi vào log và thu hồi/tạo lại nếu bị lộ.

## 2. Channel, username và icon được cấu hình ở đâu?

Ba thuộc tính này quyết định người đọc nhìn thấy thông báo ở đâu và dưới danh tính nào.

| Thuộc tính | Vai trò | Nơi quản lý với app-based Incoming Webhooks | Có thể đổi theo từng payload? |
|---|---|---|---|
| Channel | Conversation nhận tin nhắn | Cấu hình webhook khi kết nối app với workspace và chọn channel | Không |
| Username/display name | Tên hiển thị của app/bot khi đăng | Cấu hình danh tính của app/bot trong Slack | Không |
| Icon/avatar | Hình đại diện hiển thị cạnh tin nhắn | Cấu hình biểu tượng hoặc ảnh đại diện của app/bot trong Slack | Không |

Tên menu cụ thể trong giao diện Slack có thể thay đổi theo phiên bản và quyền quản trị. Nguyên tắc cần giữ là cấu hình đích và danh tính tại Slack, sau đó lưu webhook URL tương ứng ở ứng dụng. Không xây dựng logic định tuyến dựa trên giả định rằng payload có thể thay đổi ba thuộc tính này.

### Channel

Channel được chọn khi tạo webhook. Nếu một nhóm muốn thông báo triển khai vào `#deployments` và cảnh báo hỗ trợ vào `#support-alerts`, có thể tạo hai webhook cho hai channel rồi ánh xạ từng loại thông báo tới URL tương ứng. Bot/app cần được cài vào đúng workspace và được phép đăng ở channel đã chọn theo chính sách Slack.

Tên channel có thể đổi, nhưng webhook vẫn gắn với cấu hình đích mà Slack quản lý. Khi channel được archive, quyền bị thay đổi hoặc webhook bị thu hồi, việc gửi có thể thất bại. Hãy quản lý mapping webhook theo môi trường và kiểm tra lại khi thay đổi channel.

### Username và icon

Tên hiển thị và icon giúp người đọc nhận diện nguồn thông báo. Với app-based Incoming Webhooks, danh tính này được quản lý trong cấu hình app/bot. Payload gửi đi không phải công cụ đổi tên bot hoặc thay avatar theo từng sự kiện.

Nếu cần phân biệt loại thông báo, hãy thể hiện loại sự kiện bằng nội dung, tiêu đề Block Kit, emoji trong text hoặc một trường ngữ cảnh rõ ràng. Không tạo cảm giác rằng các tin nhắn đến từ những người hoặc bot khác nhau bằng cách cố gửi các trường ghi đè danh tính không được hỗ trợ.

## 3. Vì sao các trường ghi đè trong payload không phải cơ chế định tuyến?

Một số ví dụ cũ trên Internet hoặc tích hợp webhook đời trước có thể chứa trường như `channel`, `username`, `icon_emoji` hay `icon_url`. Với Incoming Webhooks gắn với Slack app hiện nay, không dựa vào các trường này để ghi đè channel hoặc danh tính mặc định. Cấu hình webhook/app quyết định đích và danh tính.

Ví dụ payload sau có thể trông như đang yêu cầu đổi channel và username:

```json
{
  "channel": "#security-alerts",
  "username": "Security Bot",
  "icon_emoji": ":rotating_light:",
  "text": "Phát hiện một sự kiện cần kiểm tra."
}
```

Không nên thiết kế ứng dụng dựa trên kỳ vọng ba trường đầu sẽ thay đổi đích hoặc danh tính của app-based webhook. Chúng không phải giao diện được hỗ trợ để ghi đè các giá trị cấu hình. Nếu cần chọn channel hoặc thay đổi cách hiển thị danh tính, hãy cập nhật cấu hình Slack phù hợp hoặc dùng phương thức API được thiết kế cho yêu cầu đó.

Đặc biệt, không dùng payload để chuyển một webhook sang private channel. Private channel có membership và quyền truy cập riêng; webhook URL không cấp quyền truy cập mới và không vượt qua chính sách channel.

## 4. Tạo nhiều webhook cho nhiều channel

Nếu ứng dụng chỉ cần gửi một chiều và tập hợp đích ổn định, có thể tạo một webhook cho mỗi channel được phê duyệt. Ví dụ:

| Loại thông báo | Môi trường | Webhook cấu hình cho | Tên biến secret gợi ý |
|---|---|---|---|
| Kết quả triển khai | Staging | `#staging-deployments` | `SLACK_STAGING_DEPLOYMENTS_WEBHOOK_URL` |
| Cảnh báo hỗ trợ | Production | `#support-alerts` | `SLACK_PROD_SUPPORT_WEBHOOK_URL` |
| Cảnh báo bảo mật | Production | Private channel của nhóm security | `SLACK_PROD_SECURITY_WEBHOOK_URL` |

Tên channel chỉ để minh họa. Trong cấu hình vận hành, hãy ghi nhận workspace/team ID, channel ID hoặc thông tin nhận diện đích được quản lý, môi trường và chủ sở hữu mapping. Không đưa URL thật vào bảng cấu hình được commit.

### Ưu điểm

- Mỗi URL có đích cố định nên giảm nguy cơ một trường payload vô tình đổi nơi nhận.
- Có thể cấp secret riêng cho từng nhóm dịch vụ hoặc môi trường.
- Thu hồi một webhook ít ảnh hưởng tới các webhook khác.
- Có thể đặt danh tính app thống nhất và phân biệt loại sự kiện bằng nội dung thông báo.

### Giới hạn

- Số lượng URL và cấu hình cần quản lý tăng theo số đích.
- Đổi channel có thể cần cập nhật hoặc tạo webhook mới rồi thay secret trong ứng dụng.
- Không phù hợp nếu người nhận thay đổi linh hoạt theo dữ liệu runtime hoặc người dùng.
- Webhook không cung cấp toàn bộ khả năng quản lý message mà Web API hỗ trợ.

Nếu số lượng channel lớn hoặc cần định tuyến động, hãy cân nhắc Slack Web API thay vì tạo quá nhiều webhook.

## 5. Khi nào chuyển sang Slack Web API?

Slack Web API phù hợp khi ứng dụng cần chọn channel theo từng request. Với `chat.postMessage`, ứng dụng truyền channel ID trong request và xác thực bằng OAuth token có scope phù hợp, thường là `chat:write` cho thao tác gửi tin nhắn.

| Yêu cầu | Incoming Webhooks | Slack Web API |
|---|---|---|
| Gửi một chiều đến channel cố định | Phù hợp | Có thể dùng |
| Chọn channel động theo loại sự kiện | Cần nhiều URL đã cấu hình trước | Truyền channel ID trong method call |
| Gửi vào thread | Có thể dùng `thread_ts` khi được hỗ trợ | Có thể dùng `thread_ts` với `chat.postMessage` |
| Cập nhật hoặc xóa tin nhắn | Khả năng hạn chế | Có method riêng, theo scope và quyền |
| Quản lý bot token và OAuth scopes | Không cần bot token cho lời gọi webhook, nhưng URL là bí mật | Cần token và scope tương ứng |
| Thay username/icon theo từng request | Không được hỗ trợ với app-based Incoming Webhooks | Dùng cấu hình danh tính bot/app; không xem API gửi là cơ chế giả danh tùy ý |

Ví dụ với Slack SDK cho Java:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(destinationChannelId)
    .text("Dịch vụ billing vừa vượt ngưỡng cảnh báo."));

if (!response.isOk()) {
    // Phân loại response.getError(); xử lý retry theo loại lỗi.
}
```

`destinationChannelId` nên đến từ một router hoặc allowlist do ứng dụng kiểm soát, không nhận một channel ID tùy ý từ request bên ngoài. Bot token phải thuộc đúng workspace installation và bot cần có quyền truy cập channel, đặc biệt với private channel.

Chọn Web API khi lợi ích của định tuyến động lớn hơn chi phí quản lý OAuth token, scope, lỗi API và rate limit. Chọn Incoming Webhooks khi đích cố định và yêu cầu gửi đơn giản.

## 6. Payload nên chứa gì nếu đích và danh tính đã cố định?

Vì channel và danh tính không đổi theo từng payload, nội dung nên giúp người đọc hiểu loại sự kiện, mức độ và bước tiếp theo. Một payload đơn giản có thể dùng `text`:

```json
{
  "text": "[STAGING] Bản phát hành billing-service đã hoàn tất. Xem chi tiết: https://internal.example/releases/842"
}
```

Với nội dung có cấu trúc, dùng Block Kit để chia tiêu đề, thông tin chính và liên kết. Ví dụ dưới đây minh họa các block cơ bản:

```json
{
  "text": "[PRODUCTION] Cảnh báo từ billing-service",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Cảnh báo thanh toán"
      }
    },
    {
      "type": "section",
      "fields": [
        {"type": "mrkdwn", "text": "*Môi trường*\nproduction"},
        {"type": "mrkdwn", "text": "*Mức độ*\nHigh"},
        {"type": "mrkdwn", "text": "*Dịch vụ*\nbilling-service"},
        {"type": "mrkdwn", "text": "*Trạng thái*\nĐang điều tra"}
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Tỷ lệ lỗi thanh toán vượt ngưỡng đã cấu hình."
      }
    }
  ]
}
```

Trường `text` ở cấp cao nhất là nội dung dự phòng và có ích cho thông báo push hoặc client không hiển thị đầy đủ blocks. Block Kit chỉ định dạng nội dung; nó không thay đổi channel, username hoặc icon gắn với webhook. Không đưa token, dữ liệu khách hàng hoặc thông tin nhạy cảm vào blocks.

### Gửi phản hồi vào thread

Incoming Webhooks có thể gửi message vào một thread bằng cách cung cấp `thread_ts` của tin nhắn gốc khi trường này được hỗ trợ. `thread_ts` xác định vị trí hội thoại trong channel mà webhook đã gắn; nó không chuyển webhook sang channel khác.

```json
{
  "text": "Đã cập nhật kết quả điều tra.",
  "thread_ts": "1712345678.000200"
}
```

Ứng dụng cần lưu timestamp của tin nhắn gốc từ response hoặc dữ liệu đã nhận được một cách đáng tin cậy. Không tự tạo `thread_ts` hoặc dùng timestamp thuộc channel khác. Nếu cần quản lý thread phức tạp, tìm hoặc cập nhật message, Slack Web API thường linh hoạt hơn.

## 7. Tổ chức cấu hình webhook trong Java/Spring

Không nên đặt một URL duy nhất rồi tự thêm `channel` hoặc `username` vào payload. Hãy biểu diễn rõ mỗi webhook là một đích cố định và ánh xạ loại thông báo sang cấu hình đó.

Ví dụ `application.yml` chỉ chứa tên biến môi trường:

```yaml
slack:
  incoming-webhooks:
    deployment-url: ${SLACK_DEPLOYMENT_WEBHOOK_URL:}
    support-url: ${SLACK_SUPPORT_WEBHOOK_URL:}
    security-url: ${SLACK_SECURITY_WEBHOOK_URL:}
```

Giá trị thật được cấp qua secret manager hoặc cơ chế bí mật của môi trường triển khai. Không commit URL webhook thật vào repository, file `.env` dùng chung hoặc image.

Có thể tạo một sender đơn giản bằng Spring `RestClient`:

```java
@Service
public class SlackWebhookSender {
    private final RestClient restClient;
    private final SlackWebhookProperties properties;

    public SlackWebhookSender(
            RestClient.Builder builder,
            SlackWebhookProperties properties) {
        this.restClient = builder.build();
        this.properties = properties;
    }

    public void sendDeployment(String text) {
        Map<String, Object> payload = Map.of("text", text);

        restClient.post()
            .uri(properties.deploymentUrl())
            .contentType(MediaType.APPLICATION_JSON)
            .body(payload)
            .retrieve()
            .toBodilessEntity();
    }
}
```

Đây là ví dụ minh họa; cần khai báo `SlackWebhookProperties`, validation URL khi bật tính năng và xử lý exception theo chính sách của ứng dụng. Không log URI đầy đủ vì URI chứa secret. Nên giới hạn timeout, ghi nhận mã đích logic như `deployment` thay vì URL, và kiểm tra response body khi cần chẩn đoán lỗi webhook.

Nếu có nhiều đích, tạo phương thức hoặc resolver chọn một property đã định nghĩa trước. Không nhận URL tùy ý từ người dùng hoặc dữ liệu sự kiện bên ngoài, vì điều đó có thể biến sender thành một điểm gửi tới endpoint không được phê duyệt.

## 8. Đổi channel, username hoặc icon sau khi triển khai

Khi nhóm muốn chuyển thông báo từ channel A sang channel B, quy trình cần thay đổi cấu hình webhook ở Slack và cập nhật secret tương ứng trong môi trường triển khai. Không chỉ sửa payload để thêm `"channel": "#channel-b"`.

Quy trình thay đổi có kiểm soát:

1. Xác nhận channel mới, workspace, owner và quyền app/bot.
2. Tạo hoặc cấu hình webhook mới cho channel đích theo quy trình Slack.
3. Lưu URL mới vào secret manager với tên rõ ràng và quyền đọc phù hợp.
4. Cập nhật mapping trong ứng dụng hoặc deployment config.
5. Chạy smoke test tới channel mới đã phê duyệt.
6. Theo dõi gửi thành công, sau đó thu hồi webhook cũ nếu không còn sử dụng.

Khi đổi username hoặc icon, cập nhật danh tính app/bot trong Slack theo quyền quản trị. Thay đổi đó có thể ảnh hưởng các webhook khác dùng cùng danh tính app. Nếu cần hai danh tính tích hợp riêng biệt, cân nhắc hai Slack app riêng thay vì giả định mỗi request có thể đổi avatar.

Không xoay vòng URL bằng cách gửi thử vào channel production nhiều lần. Dùng channel kiểm thử hoặc một phép thử có kiểm soát theo quy trình vận hành.

## 9. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Tin nhắn vẫn vào channel cũ dù payload có `channel` mới | Incoming Webhook gắn với channel đã cấu hình | Tạo webhook cho channel mới và cập nhật mapping URL |
| Username/icon trong payload không thay đổi danh tính | App-based webhook không hỗ trợ ghi đè theo request | Cập nhật danh tính app/bot trong Slack |
| Webhook trả lỗi khi channel bị archive | Đích gửi không còn khả dụng | Chọn channel hoạt động, tạo/cấu hình webhook mới và cập nhật secret |
| Gửi sai workspace | Dùng URL webhook của installation khác | Tách URL theo môi trường và xác minh workspace đích |
| HTTP request thất bại hoặc Slack trả lỗi | URL sai, webhook bị thu hồi, payload không hợp lệ hoặc chính sách chặn | Phân loại status/body, sửa nguyên nhân và không retry lỗi cấu hình vô hạn |
| Thông báo trùng sau timeout | Client retry dù Slack có thể đã tiếp nhận request | Thiết kế idempotency/correlation và xử lý trường hợp kết quả không chắc chắn |
| Webhook URL xuất hiện trong log | Log URI hoặc exception đầy đủ | Redact URL, dùng mã đích logic và thu hồi URL nếu đã lộ |

Incoming Webhooks có thể trả phản hồi dạng văn bản đơn giản như `ok` hoặc thông báo lỗi. Không giả định response luôn là JSON. Ứng dụng nên kiểm tra HTTP status và nội dung response theo tài liệu Slack, đồng thời ghi log an toàn để phân biệt lỗi payload, URL, channel và chính sách.

Khi gặp lỗi tạm thời hoặc rate limit, retry cần có giới hạn, backoff và jitter. Không retry vô hạn với URL sai, webhook đã bị thu hồi, channel không còn hoạt động hoặc payload không hợp lệ. Nếu timeout xảy ra sau khi gửi request, cần cân nhắc khả năng Slack đã nhận tin nhắn để tránh tạo thông báo trùng.

## 10. Kiểm thử và vận hành

Kiểm thử cần xác minh cả nội dung lẫn đích thực tế. Một request HTTP thành công không đủ để chứng minh mapping và danh tính đúng như mong đợi.

- **Kiểm thử đích:** gửi một thông báo có tiền tố `[DEV]` hoặc `[STAGING]` và xác nhận nó xuất hiện trong đúng channel đã cấu hình.
- **Kiểm thử danh tính:** xác nhận tên app/bot và icon hiển thị theo cấu hình Slack; kiểm tra payload không được dùng để đổi danh tính.
- **Kiểm thử giới hạn ghi đè:** gửi payload thử có trường `channel`, `username`, `icon_url` hoặc `icon_emoji` trong môi trường sandbox và xác nhận thiết kế không dựa vào các trường này.
- **Kiểm thử nhiều webhook:** mỗi loại thông báo đi đúng URL và đúng channel mapping.
- **Kiểm thử thread:** dùng `thread_ts` hợp lệ trong channel gắn với webhook và xác nhận reply nằm trong đúng thread.
- **Kiểm thử lỗi:** mô phỏng URL bị thu hồi, payload sai, channel archive, timeout, HTTP 429 hoặc lỗi mạng theo môi trường kiểm thử phù hợp.
- **Kiểm thử bí mật:** xác nhận URL không xuất hiện trong log, exception, trace, artifact hoặc output CI/CD.
- **Kiểm thử đổi đích:** thay URL qua secret/config, xác nhận mapping mới rồi thu hồi webhook cũ theo quy trình.

Nên theo dõi số lần gửi thành công/thất bại, loại thông báo, môi trường, mã đích logic và thời gian gửi. Không dùng webhook URL hoặc nội dung nhạy cảm làm metric label. Nếu thông báo là bắt buộc cho quy trình, lưu trạng thái gửi trong hệ thống nghiệp vụ hoặc hàng đợi bền vững thay vì chỉ dựa vào log.

## 11. Quy tắc lựa chọn

Hãy dùng Incoming Webhooks khi channel và danh tính app được xác định trước, luồng gửi chủ yếu một chiều và số đích có thể quản lý bằng các URL riêng. Channel, username và icon là cấu hình của webhook/app; payload tập trung vào nội dung thông báo.

Hãy dùng Slack Web API khi cần chọn channel động, điều khiển message/thread hoặc cần các thao tác mà Incoming Webhooks không cung cấp. Với Web API, ứng dụng phải quản lý OAuth token, scopes, quyền membership, rate limit và response API.

Trong cả hai trường hợp, hãy quản lý đích theo workspace và channel được phê duyệt, giữ bí mật ngoài mã nguồn, kiểm thử đúng môi trường và tránh fallback sang channel khác khi không có quyền. Đây là cách bảo đảm thông báo từ hệ thống Java/Spring đến đúng nhóm nhận và giữ được danh tính tích hợp nhất quán.
