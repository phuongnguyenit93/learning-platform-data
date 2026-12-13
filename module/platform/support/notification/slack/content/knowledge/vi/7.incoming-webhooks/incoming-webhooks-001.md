# Cấu trúc webhook URL và lý do phải bảo vệ như bí mật

## Incoming Webhook URL là thông tin xác thực

Incoming Webhooks cho phép ứng dụng bên ngoài gửi thông điệp vào Slack bằng một HTTP POST tới URL do Slack cấp. Với ứng dụng Java/Spring, URL này thường được tạo khi cấu hình Slack app và chọn workspace cùng channel đích.

Điểm quan trọng nhất: **toàn bộ webhook URL phải được xem như một secret**. Người có URL có thể sử dụng nó để đăng thông điệp vào đích Slack được liên kết, ngay cả khi họ không có bot token của ứng dụng. Vì vậy, URL có vai trò như một thông tin xác thực dạng capability: quyền gửi được thể hiện ngay trong việc sở hữu URL.

Webhook URL không phải channel ID, không phải địa chỉ trang channel và cũng không phải bot token. Không thể thay thế URL bằng channel ID rồi gửi HTTP POST; ngược lại, không nên đưa URL vào payload như một trường dữ liệu thông thường.

## Nhận diện cấu trúc URL

Một Incoming Webhook URL thường có dạng như sau:

```text
https://hooks.slack.com/services/REPLACE_WITH_WEBHOOK_URL
```

Đây là chuỗi minh họa đã được thay bằng ký tự giả. URL thực tế do Slack cấp và có thể có các định danh cùng phần bí mật trong đường dẫn. Hãy xem toàn bộ phần path sau hostname là dữ liệu opaque do Slack quản lý. Không tách các đoạn để tự suy ra channel ID, không tự tạo URL bằng cách ghép ID và không dựa vào vị trí của từng đoạn để triển khai logic.

| Thành phần | Ý nghĩa thực tế khi tích hợp |
|---|---|
| `https://` | Giao thức HTTPS bảo vệ dữ liệu truyền trên đường truyền bằng TLS |
| `hooks.slack.com` | Host endpoint Incoming Webhooks của Slack trong ví dụ thông thường |
| `/services/` | Đường dẫn endpoint Incoming Webhooks |
| Các đoạn còn lại trong path | Định danh và dữ liệu xác thực do Slack cấp; coi toàn bộ là opaque secret |

Một số môi trường hoặc dịch vụ Slack đặc thù có thể dùng hostname khác theo hướng dẫn chính thức của Slack. Ứng dụng nên lưu nguyên URL mà Slack cung cấp trong cấu hình bảo mật, thay vì cố định quy tắc phân tích hostname hoặc path trong mã nghiệp vụ.

### URL gắn với đích gửi

Khi cài Slack app và bật Incoming Webhooks, người cấu hình chọn channel mà webhook sẽ gửi thông điệp tới. Slack trả về một URL gắn với cấu hình đó. Ứng dụng gửi POST tới URL để đăng vào đích đã liên kết.

Trong cấu hình OAuth của Slack app, tính năng này thường đi cùng scope `incoming-webhook`. Scope được dùng trong quá trình cấp quyền/cài đặt để tạo webhook cho app. Khi workload gửi một POST tới URL đã được cấp, chính URL là thông tin xác thực của request; không cần đính kèm bot token hoặc `chat:write` chỉ để thực hiện lần gửi webhook đó.

Điều này có một số hệ quả:

- Một URL thường đại diện cho một đích đã cấu hình; nếu cần gửi tới nhiều channel, hãy tạo và quản lý webhook tương ứng cho từng đích được phê duyệt.
- Payload không phải cơ chế định tuyến tổng quát để chọn bất kỳ channel nào trong workspace.
- Đổi channel đích cần thay đổi cấu hình webhook theo quy trình của Slack, sau đó cập nhật secret trong môi trường ứng dụng.
- Nếu cần định tuyến linh hoạt theo dữ liệu nghiệp vụ, cân nhắc Web API với bot token và channel ID thay vì cố thay đổi URL webhook.

Incoming Webhooks có thể hỗ trợ đăng phản hồi vào thread khi payload cung cấp `thread_ts` hợp lệ cho thread trong channel liên kết. Điều này vẫn không biến URL thành một bộ định tuyến tùy ý sang channel khác.

## Vì sao URL phải được giữ bí mật

Khác với channel ID vốn chỉ định danh một conversation, webhook URL có khả năng thực hiện hành động gửi. Người biết URL có thể tạo request hợp lệ và làm xuất hiện nội dung trong channel đích. Một URL bị lộ có thể bị dùng để gửi spam, nội dung giả mạo hoặc thông điệp làm nhiễu quy trình vận hành.

Hãy áp dụng nguyên tắc sau: **ai không cần gửi thông báo thì không được xem hoặc sử dụng webhook URL**. Việc một nhân viên có quyền đọc channel không đồng nghĩa họ cần được cấp secret dùng để gửi thông điệp tự động.

Các điểm cần lưu ý:

- URL không cần đi kèm bot token để gửi Incoming Webhook; không thêm bot token vào request nếu phương thức webhook không yêu cầu.
- Người sở hữu URL có thể đăng vào đích liên kết, nhưng URL không cấp quyền đọc channel, tìm kiếm tin nhắn hoặc thực hiện các thao tác Web API khác.
- URL không nên được xem là một credential có thể chia sẻ công khai hoặc đặt trong tài liệu onboarding.
- HTTPS bảo vệ request trên đường truyền, nhưng không bảo vệ URL khỏi việc bị ghi vào log, commit vào Git hoặc lộ trong hệ thống giám sát.
- Nếu URL bị lộ, hãy coi đó là sự cố credential và thu hồi/đổi webhook theo quy trình của Slack.

## Những nơi URL thường bị lộ

Webhook URL thường bị lộ do cách vận hành ứng dụng hơn là do thuật toán gửi thông điệp. Các tình huống cần phòng tránh gồm:

| Nguồn rò rỉ | Ví dụ | Cách phòng tránh |
|---|---|---|
| Source code và Git | URL thật được ghi trực tiếp trong Java, YAML hoặc file `.env` được commit | Dùng secret manager hoặc biến môi trường được cấp an toàn; quét secret trước khi push |
| Log ứng dụng | Ghi toàn bộ request URI khi gửi thất bại | Che hoặc loại bỏ webhook URL khỏi log; chỉ ghi mã lỗi và correlation ID |
| Reverse proxy, APM và tracing | Hệ thống quan sát tự động thu thập URL đầy đủ | Cấu hình redact path/credential và giới hạn quyền truy cập dữ liệu trace |
| CI/CD | In biến môi trường trong bước debug hoặc log pipeline | Dùng secret masking, giới hạn ai được sửa pipeline và không bật dump môi trường |
| Shell history và terminal | Dán URL thật vào lệnh `curl` hoặc tham số dòng lệnh | Dùng biến môi trường/secret injection và tránh ghi lại giá trị trong lịch sử lệnh |
| Issue, chat và tài liệu | Chụp màn hình, gửi URL trong ticket hoặc tin nhắn hỗ trợ | Dùng placeholder đã che; chia sẻ trạng thái và mã định danh không nhạy cảm |
| Exception và crash report | Exception chứa URI đầy đủ rồi được gửi tới hệ thống báo lỗi | Chuẩn hóa exception để không đưa URL vào message hoặc metadata |

Khi cần trao đổi về cấu hình, chỉ hiển thị dạng đã che, ví dụ `https://hooks.slack.com/services/***/***/***`. Không đưa một URL hoạt động vào ví dụ tài liệu, ảnh chụp màn hình hoặc báo cáo lỗi.

## Lưu URL an toàn trong ứng dụng Java/Spring

Không hard-code webhook URL trong source code. Nên lưu URL trong secret manager của nền tảng triển khai hoặc cung cấp qua biến môi trường được quản lý an toàn. Cấu hình Spring chỉ tham chiếu tới tên biến, không chứa giá trị bí mật.

Ví dụ `application.yml`:

```yaml
notifications:
  slack:
    webhook-url: ${SLACK_WEBHOOK_URL}
```

Giá trị `SLACK_WEBHOOK_URL` được inject tại runtime từ secret store. File YAML mẫu trong repository chỉ chứa placeholder; không commit file cấu hình cục bộ có URL thật.

Một lớp cấu hình có thể giữ URL dưới dạng `URI`:

```java
@ConfigurationProperties(prefix = "notifications.slack")
public record SlackWebhookProperties(URI webhookUrl) {}
```

Ví dụ gửi JSON bằng `RestClient` của Spring:

```java
@Service
public class SlackWebhookSender {
    private final RestClient restClient;
    private final URI webhookUrl;

    public SlackWebhookSender(
            RestClient.Builder builder,
            SlackWebhookProperties properties) {
        this.restClient = builder.build();
        this.webhookUrl = properties.webhookUrl();
    }

    public void send(String message) {
        Map<String, Object> payload = Map.of("text", message);

        String response = restClient.post()
            .uri(webhookUrl)
            .contentType(MediaType.APPLICATION_JSON)
            .body(payload)
            .retrieve()
            .body(String.class);

        if (!"ok".equals(response)) {
            throw new SlackWebhookDeliveryException(
                "Slack did not confirm webhook delivery"
            );
        }
    }
}
```

Đây là ví dụ rút gọn; ứng dụng thực tế cần cấu hình timeout, xử lý lỗi HTTP và xác thực cấu hình lúc khởi động. Không đưa `webhookUrl` vào `toString()`, exception message hoặc log. Khi ghi nhận lỗi, chỉ lưu thông tin cần thiết như loại đích, mã sự kiện, HTTP status và mã lỗi đã được làm sạch.

### Gửi payload JSON

Incoming Webhooks nhận payload JSON. Một thông điệp văn bản đơn giản có thể như sau:

```json
{
  "text": "Ticket SUP-4821 cần được xử lý"
}
```

Nếu cần Block Kit, payload có thể bao gồm `blocks` và trường `text` dự phòng phù hợp để thông điệp vẫn có ngữ cảnh khi được hiển thị trong thông báo hoặc client không trình bày block theo cách mong muốn. Cấu trúc nội dung không làm thay đổi nguyên tắc bảo mật URL: URL chỉ được dùng làm địa chỉ gửi HTTP request, không xuất hiện trong payload.

## Gửi thử mà không làm lộ secret

Trong môi trường thử nghiệm, có thể dùng `curl` với biến môi trường đã được cấp an toàn:

```bash
curl --fail-with-body \
  -X POST \
  -H 'Content-type: application/json' \
  --data '{"text":"Webhook integration test"}' \
  "$SLACK_WEBHOOK_URL"
```

Không thay `$SLACK_WEBHOOK_URL` bằng URL thật trong tài liệu, script được commit hoặc lệnh chia sẻ qua chat. Trên Windows PowerShell, có thể gửi request bằng `Invoke-RestMethod` sau khi biến môi trường đã được nạp từ secret store; vẫn cần tránh in biến đó ra console.

Slack thường phản hồi `ok` khi webhook nhận thông điệp thành công. Hãy kiểm tra cả HTTP status và nội dung phản hồi. Phản hồi thành công cho biết Slack đã chấp nhận thông điệp; nó không chứng minh người nhận đã đọc hoặc xử lý cảnh báo.

## Quản lý vòng đời và thu hồi webhook URL

Webhook URL có thể bị lộ hoặc không còn phù hợp khi đổi channel, thay đổi môi trường, thay nhân sự quản trị hay gỡ Slack app. Cần có quy trình quản lý vòng đời thay vì để URL tồn tại vô thời hạn mà không có chủ sở hữu.

### Cấp phát và phân quyền

- Chỉ người có trách nhiệm quản trị Slack app mới tạo hoặc thay đổi webhook.
- Gắn mỗi URL với mục đích rõ ràng, ví dụ cảnh báo hỗ trợ hoặc cảnh báo vận hành; tránh dùng một URL chung cho nhiều hệ thống không liên quan.
- Lưu secret trong kho có kiểm soát quyền truy cập và audit; chỉ cấp cho workload cần gửi.
- Tách secret giữa development, staging và production. Không dùng URL production để thử nghiệm.
- Ghi lại metadata không nhạy cảm như chủ sở hữu, môi trường, channel đích, ngày tạo và quy trình thu hồi. Không ghi giá trị URL vào metadata.

### Khi nghi ngờ URL bị lộ

1. **Xác định phạm vi:** URL thuộc app, workspace và channel nào; workload nào đang sử dụng nó.
2. **Thu hồi hoặc tạo lại:** dùng cấu hình quản lý Incoming Webhooks của Slack app để vô hiệu hóa webhook bị lộ hoặc tạo credential thay thế theo quy trình hiện hành.
3. **Cập nhật secret:** thay giá trị trong secret manager và triển khai lại workload phụ thuộc.
4. **Xác minh URL cũ:** kiểm tra rằng URL cũ không còn gửi được; không thử nghiệm bằng cách đăng nội dung nhạy cảm.
5. **Kiểm tra dấu vết:** rà soát Git, CI/CD, log, tracing, ticket và các kênh đã chia sẻ để xác định nơi cần xóa hoặc redact bản sao.
6. **Theo dõi sau thay đổi:** kiểm tra cảnh báo gửi thành công bằng URL mới và giám sát các lần gửi lỗi.

Nếu URL bị commit vào repository, chỉ xóa dòng đó trong commit mới là chưa đủ vì secret vẫn có thể tồn tại trong lịch sử Git, bản clone và log pipeline. Hãy thu hồi URL trước, sau đó làm sạch các bản sao theo quy trình xử lý secret của tổ chức.

### Khi cần đổi channel hoặc môi trường

Webhook URL gắn với đích đã cấu hình. Khi chuyển thông báo sang channel khác, tạo hoặc cấu hình webhook cho đích mới được phê duyệt, cập nhật secret tương ứng và kiểm thử. Khi chuyển từ staging sang production, dùng URL production riêng và xác nhận quyền truy cập, người nhận cùng chính sách channel trước khi bật gửi.

Không đổi URL bằng cách thay một đoạn path, không ghép channel ID vào URL và không dùng URL của môi trường khác để tiết kiệm cấu hình. Các thao tác đó có thể làm request thất bại hoặc gửi dữ liệu sang đích không mong muốn.

## Checklist bảo vệ webhook URL

- [ ] URL chỉ được lấy từ cấu hình Incoming Webhooks do Slack cấp.
- [ ] URL được lưu trong secret manager hoặc biến môi trường được bảo vệ.
- [ ] Repository chỉ chứa placeholder, không chứa URL hoạt động.
- [ ] Log, tracing, APM, exception và CI/CD không ghi lại URL đầy đủ.
- [ ] Quyền đọc secret chỉ cấp cho workload và người vận hành có nhu cầu.
- [ ] Mỗi môi trường và mục đích gửi có secret riêng.
- [ ] Có người chịu trách nhiệm và quy trình thu hồi/đổi URL khi rò rỉ.
- [ ] Payload không chứa webhook URL hoặc credential khác.
- [ ] Kiểm thử gửi không dùng URL production và không in secret ra terminal.

## Kết luận

Incoming Webhook URL là một credential có khả năng đăng thông điệp vào channel đã liên kết. Hãy coi toàn bộ URL là dữ liệu bí mật, không phân tích hoặc tự tạo các đoạn path, lưu nó trong secret store và loại bỏ khỏi log cùng các hệ thống quan sát. Nếu URL bị lộ, thu hồi hoặc thay thế nó, cập nhật secret ở workload liên quan và kiểm tra lại luồng gửi. Cách quản lý này giúp thông báo Slack hoạt động ổn định mà không biến URL webhook thành một điểm rò rỉ quyền gửi trong hệ thống Java/Spring.
