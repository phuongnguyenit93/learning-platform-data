# Web API với bot token cho định tuyến và quản lý thông điệp

Slack Web API phù hợp khi ứng dụng Java/Spring cần chọn channel theo từng sự kiện, gửi thông điệp vào thread hoặc quản lý những thông điệp đã tạo. Thay vì gửi tới một webhook URL cố định, ứng dụng gọi các method của Slack bằng bot token và chỉ rõ channel ID trong request. Cách tích hợp này cung cấp quyền kiểm soát rõ ràng hơn đối với người nhận và vòng đời thông điệp, nhưng đòi hỏi cấu hình OAuth scope, quyền thành viên channel và bảo vệ token cẩn thận.

Trong hệ thống thông báo Slack, Web API nên nằm sau một lớp tích hợp riêng. Mã nghiệp vụ phát sự kiện như `PaymentFailed` hoặc `SupportTicketEscalated`; lớp thông báo quyết định nội dung và người nhận logic; router ánh xạ người nhận sang channel ID; cuối cùng sender gọi Slack Web API và chuyển response thành kết quả nội bộ.

```mermaid
flowchart TD
    A[Su kien nghiep vu] --> B[Notification service]
    B --> C[Tao NotificationCommand]
    C --> D[Router: recipientKey]
    D --> E[Channel ID duoc phep]
    E --> F[Slack Web API]
    F --> G[chat.postMessage]
    G --> H[Slack workspace]
    H --> I[Response: ok, channel, ts]
    I --> J[Luu ket qua giao nhan]
    J --> K{Thanh cong?}
    K -->|Co| L[Luu ts de cap nhat hoac reply]
    K -->|Khong| M[Phan loai loi va retry neu phu hop]
```

## 1. Web API và bot token hoạt động như thế nào?

Slack Web API là tập hợp các HTTP method để ứng dụng tương tác với workspace. Mỗi method thực hiện một thao tác cụ thể. Ví dụ:

| Method | Mục đích |
|---|---|
| `chat.postMessage` | Tạo thông điệp mới trong channel hoặc thread |
| `chat.update` | Cập nhật thông điệp do ứng dụng quản lý |
| `chat.delete` | Xóa thông điệp mà bot có quyền xóa, thường là thông điệp do chính bot tạo |
| `conversations.info` | Lấy thông tin một conversation khi đã có ID và scope phù hợp |
| `conversations.list` | Liệt kê các conversation mà token có quyền xem |

Bot token thường có tiền tố `xoxb-`. Token được cấp khi cài Slack app vào workspace và đại diện cho bot user của ứng dụng. Mỗi request gửi token trong HTTP header:

```http
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/json; charset=utf-8
```

Ví dụ request tạo thông điệp:

```http
POST https://slack.com/api/chat.postMessage
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/json; charset=utf-8

{
  "channel": "C0123456789",
  "text": "Thanh toán PAY-1042 thất bại. Vui lòng kiểm tra giao dịch."
}
```

Trong ứng dụng thật, không ghi token mẫu hoặc token thật vào source code. Ví dụ trên chỉ minh họa cấu trúc request; token phải được nạp từ kho bí mật của môi trường triển khai.

Response thành công thường chứa `ok: true`, `channel` và `ts` của thông điệp vừa tạo. `ts` là timestamp định danh thông điệp trong conversation và có thể được dùng làm `thread_ts` hoặc tham số khi cập nhật, xóa thông điệp. Một response có HTTP status thành công vẫn có thể chứa `ok: false` cùng mã `error`; do đó, ứng dụng phải kiểm tra nội dung response chứ không chỉ kiểm tra HTTP status.

## 2. Tạo Slack app và cấp quyền tối thiểu

Trước khi gọi API, cần có Slack app được cài vào workspace đích. Quy trình cấu hình tổng quát gồm:

1. Tạo hoặc chọn Slack app trong workspace phù hợp.
2. Bật Bot Token Scopes trong phần OAuth & Permissions.
3. Chọn đúng scope theo các method mà ứng dụng thực sự gọi.
4. Cài đặt hoặc cài đặt lại app vào workspace để áp dụng scope mới.
5. Lấy bot token từ phần OAuth Tokens và đưa vào secret manager của môi trường chạy ứng dụng.
6. Mời bot vào các channel cần gửi thông báo, đặc biệt với channel riêng tư.

Với luồng chỉ tạo thông điệp, `chat:write` thường là scope cơ bản cần có. Nếu ứng dụng cần liệt kê hoặc tra cứu channel, cần thêm các scope đọc conversation tương ứng với loại channel và dữ liệu cần truy cập. Nếu cần đăng vào channel công khai mà bot chưa tham gia, Slack có scope `chat:write.public`; chỉ cấp scope này khi có lý do rõ ràng. Với channel riêng tư, bot phải được mời vào channel và token phải có quyền phù hợp.

Không cấp hàng loạt scope chỉ để tránh lỗi trong tương lai. Hãy liệt kê các thao tác ứng dụng cần thực hiện, ánh xạ từng thao tác tới scope, rồi kiểm tra lại sau khi cài app. Khi thay đổi scope, có thể cần cài đặt lại app để token nhận quyền mới. Việc token tồn tại không đồng nghĩa bot đã có quyền gửi tới mọi channel trong workspace.

Bot token và user token có ngữ nghĩa quyền khác nhau. Với hệ thống cảnh báo tự động, bot token thường phù hợp vì thao tác được thực hiện dưới danh tính bot của ứng dụng, thay vì tài khoản cá nhân của một nhân viên. Tránh dùng token người dùng để né cấu hình quyền của bot.

## 3. Định tuyến thông báo bằng channel ID

`chat.postMessage` nhận channel ID trong trường `channel`. Không nên dùng tên hiển thị như `#payments-alerts` làm định danh trong cấu hình gửi vì tên channel có thể thay đổi và có thể không duy nhất theo ngữ cảnh workspace. Channel ID là định danh ổn định hơn cho mục đích tích hợp.

Ứng dụng nên có một khóa người nhận logic độc lập với Slack, chẳng hạn:

| Recipient key | Channel ID trong cấu hình ví dụ | Loại thông báo |
|---|---|---|
| `payments-on-call` | `C01PAYMENT01` | Thanh toán thất bại hoặc cần đối soát |
| `support-on-call` | `C01SUPPORT01` | Ticket hỗ trợ cần xử lý |
| `deployments` | `C01DEPLOY001` | Trạng thái triển khai |
| `engineering-digest` | `C01ENG00001` | Thông tin tổng hợp ít khẩn cấp |

Các ID trong bảng chỉ là dữ liệu minh họa. ID thực phải được lấy từ workspace của tổ chức và lưu trong cấu hình theo môi trường.

Ví dụ cấu hình:

```yaml
app:
  slack:
    bot-token: ${SLACK_BOT_TOKEN}
    channels:
      payments-on-call: ${SLACK_CHANNEL_PAYMENTS}
      support-on-call: ${SLACK_CHANNEL_SUPPORT}
      deployments: ${SLACK_CHANNEL_DEPLOYMENTS}
```

Khi xử lý sự kiện, service chỉ chuyển `recipientKey` đã được xác định bởi chính sách nội bộ. Router tra cứu khóa đó trong allowlist cấu hình để lấy channel ID. Không cho API bên ngoài truyền một channel ID tùy ý rồi dùng trực tiếp để gửi. Cách kiểm soát này tránh việc một endpoint thông báo bị lợi dụng để gửi vào channel ngoài phạm vi được phép.

Ví dụ mô hình lệnh:

```java
public record NotificationCommand(
    String eventId,
    String recipientKey,
    String text,
    String threadTs
) {}
```

Router có thể dùng `Map<String, String>` để ánh xạ khóa người nhận sang channel ID. Nếu không tìm thấy khóa, hãy trả lỗi cấu hình rõ ràng và ghi nhận sự kiện cần xử lý. Không tự động fallback sang channel mặc định vì điều đó có thể làm lộ nội dung cảnh báo sang sai nhóm.

Với nhiều workspace hoặc tenant, mapping phải có phạm vi workspace rõ ràng. Không tái sử dụng channel ID của workspace này trong token của workspace khác. Nếu tổ chức có môi trường development, staging và production, nên tách token và channel mapping tương ứng để tránh cảnh báo thử nghiệm xuất hiện trong channel vận hành thật.

### Quyền truy cập channel

Bot phải có quyền tham gia channel đích. Với channel công khai, người quản trị hoặc thành viên có quyền phù hợp có thể mời bot vào. Với channel riêng tư, bot chỉ truy cập được sau khi được mời. Các lỗi như `channel_not_found` hoặc `not_in_channel` thường chỉ ra vấn đề về channel ID, workspace hoặc membership; retry liên tục không giải quyết được lỗi cấu hình này.

Nếu ứng dụng cần khám phá channel tự động, hãy dùng method conversation tương ứng với scope đọc đã cấp và lọc theo chính sách nội bộ. Không nên liệt kê toàn bộ channel mỗi lần gửi thông báo. Thông thường, channel mapping được quản lý như cấu hình triển khai hoặc được đồng bộ theo một tác vụ riêng có kiểm soát.

## 4. Gửi thông điệp bằng Slack Java SDK

Slack Java SDK cung cấp `MethodsClient` để gọi Web API và ánh xạ response thành các lớp Java. SDK giúp tránh tự ghép HTTP header, endpoint và JSON cho từng method. Nên đóng gói client trong một bean Spring và inject vào service gửi thông báo.

Ví dụ cấu hình dùng constructor injection:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@ConfigurationProperties(prefix = "app.slack")
public record SlackProperties(
    String botToken,
    java.util.Map<String, String> channels
) {}

@Configuration
@EnableConfigurationProperties(SlackProperties.class)
class SlackConfiguration {
    @Bean
    MethodsClient slackMethodsClient(SlackProperties properties) {
        return Slack.getInstance().methods(properties.botToken());
    }
}
```

Trong ứng dụng thực tế, nên kiểm tra token không rỗng và các khóa channel bắt buộc ngay khi khởi động. Không log đối tượng properties vì nó chứa bot token. Tùy cấu trúc dự án, có thể đặt record và configuration class trong các file riêng.

Service gửi thông điệp có thể được triển khai như sau:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.util.Map;
import org.springframework.stereotype.Service;

@Service
public class SlackMessageSender {
    private final MethodsClient methods;
    private final Map<String, String> channels;

    public SlackMessageSender(
        MethodsClient methods,
        SlackProperties properties
    ) {
        this.methods = methods;
        this.channels = Map.copyOf(properties.channels());
    }

    public SendResult send(NotificationCommand command) throws Exception {
        String channelId = channels.get(command.recipientKey());
        if (channelId == null || channelId.isBlank()) {
            return SendResult.failure("unknown_recipient", "Recipient chưa được cấu hình");
        }

        ChatPostMessageResponse response = methods.chatPostMessage(request -> {
            request.channel(channelId).text(command.text());
            if (command.threadTs() != null && !command.threadTs().isBlank()) {
                request.threadTs(command.threadTs());
            }
            return request;
        });

        if (!response.isOk()) {
            return SendResult.failure(response.getError(), "Slack từ chối request");
        }

        return SendResult.success(response.getChannel(), response.getTs());
    }
}
```

Mô hình kết quả nội bộ có thể giữ thông tin cần thiết cho các bước sau:

```java
public record SendResult(
    boolean success,
    String channelId,
    String messageTs,
    String errorCode,
    String errorMessage
) {
    public static SendResult success(String channelId, String messageTs) {
        return new SendResult(true, channelId, messageTs, null, null);
    }

    public static SendResult failure(String code, String message) {
        return new SendResult(false, null, null, code, message);
    }
}
```

Đây là ví dụ tập trung vào luồng chính. Cần đối chiếu tên package và chữ ký method với phiên bản Slack Java SDK được khai báo trong build của dự án. Trong mã production, hãy phân loại ngoại lệ mạng riêng với response API có `ok: false`, đồng thời tránh trả nguyên văn thông tin nhạy cảm trong `errorMessage`.

## 5. Gửi thông điệp vào thread

Thread giúp gom các cập nhật liên quan vào cùng một cuộc hội thoại. Khi tạo thông điệp gốc bằng `chat.postMessage`, Slack trả về `ts`. Lưu timestamp này cùng định danh nghiệp vụ, chẳng hạn `ticketId`, `paymentId` hoặc `incidentId`.

Để trả lời trong thread, truyền `thread_ts` bằng timestamp của thông điệp cha:

```json
{
  "channel": "C0123456789",
  "text": "Đã bắt đầu đối soát giao dịch PAY-1042.",
  "thread_ts": "1712345678.000100"
}
```

`thread_ts` phải thuộc đúng conversation được gửi tới. Vì vậy, nên lưu cả channel ID và timestamp của thông điệp gốc. Chỉ lưu timestamp mà không lưu channel có thể khiến ứng dụng khó xác định đích gửi khi một nghiệp vụ được thông báo tới nhiều channel.

Một bảng liên kết nội bộ có thể có các cột:

| Trường | Ý nghĩa |
|---|---|
| `business_key` | Mã ticket, payment hoặc incident |
| `workspace_key` | Workspace đích |
| `channel_id` | Conversation chứa thông điệp gốc |
| `root_message_ts` | Timestamp của thông điệp cha |
| `created_at` | Thời điểm tạo liên kết |
| `status` | Trạng thái thread theo vòng đời nghiệp vụ |

Mặc định, reply trong thread không cần phát tán thành một thông điệp mới ở cấp channel. Chỉ bật tùy chọn broadcast reply khi người nhận ở cấp channel thật sự cần thấy cập nhật đó. Nếu không, mỗi cập nhật sẽ làm channel chính trở nên ồn ào và làm mất lợi ích gom hội thoại.

Nếu không có timestamp hợp lệ, ứng dụng phải quyết định tạo thông điệp gốc mới hay đánh dấu lỗi liên kết. Không tự dùng timestamp của một nghiệp vụ khác. Cần kiểm tra quyền truy cập channel và trạng thái của thông điệp cha trước khi thiết kế quy trình phát lại.

## 6. Cập nhật và xóa thông điệp

Khi cần cập nhật trạng thái cảnh báo, có thể dùng `chat.update` với channel ID, timestamp thông điệp và nội dung mới. Ví dụ, thông điệp ban đầu ghi “Đang xử lý”, sau đó được cập nhật thành “Đã khắc phục”. Cách này giúp một cảnh báo có vòng đời rõ ràng thay vì tạo nhiều tin nhắn riêng cho cùng một sự cố.

Payload khái quát cho `chat.update`:

```json
{
  "channel": "C0123456789",
  "ts": "1712345678.000100",
  "text": "Sự cố PAY-1042 đã được khắc phục."
}
```

`chat.delete` có thể xóa thông điệp mà bot được phép xóa, thường là thông điệp do chính bot tạo. Không giả định bot có thể chỉnh sửa hoặc xóa thông điệp của người dùng khác. Hãy lưu `channel` và `ts` ngay sau khi gửi thành công để những thao tác vòng đời sau có đủ thông tin.

Chỉ cập nhật hoặc xóa thông điệp khi có quy tắc nghiệp vụ cụ thể. Ví dụ, một cảnh báo có thể được cập nhật khi incident được giải quyết; một thông báo audit hoặc thông báo đã được dùng làm bằng chứng vận hành có thể cần được giữ lại theo chính sách lưu trữ. Hành vi cập nhật và xóa nên được kiểm thử với quyền bot thực tế trong workspace thử nghiệm.

## 7. Tạo nội dung bằng Block Kit

`chat.postMessage` hỗ trợ gửi `text` và `blocks`. Block Kit giúp trình bày cảnh báo có cấu trúc, ví dụ tiêu đề, các trường định danh, mô tả nguyên nhân và nút mở trang xử lý.

```json
{
  "channel": "C0123456789",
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
    }
  ]
}
```

Giữ `text` cấp cao nhất có ý nghĩa để làm nội dung dự phòng khi block không được hiển thị đầy đủ. Dùng `plain_text` cho dữ liệu không cần định dạng; dùng `mrkdwn` khi thực sự cần. Nội dung động cần được chuẩn hóa và giới hạn độ dài. Không nối trực tiếp dữ liệu người dùng vào cú pháp mention; nếu cần mention, chỉ tạo từ danh sách ID đã được ứng dụng cho phép. Tránh đưa token, dữ liệu cá nhân nhạy cảm hoặc thông tin thanh toán bí mật vào block.

## 8. Xử lý response và phân loại lỗi

Khi gọi Web API, cần tách ít nhất ba nhóm kết quả:

1. Thành công: HTTP request hoàn tất và response có `ok: true`.
2. Lỗi nghiệp vụ hoặc quyền: response có `ok: false` và mã `error`.
3. Lỗi giao tiếp: timeout, lỗi DNS, kết nối bị đóng hoặc HTTP status báo lỗi.

Một số mã lỗi thường gặp:

| Mã lỗi | Ý nghĩa thường gặp | Cách xử lý |
|---|---|---|
| `invalid_auth` | Token không hợp lệ hoặc không còn hiệu lực | Kiểm tra secret và trạng thái cài đặt app |
| `missing_scope` | Token thiếu OAuth scope cho method | Bổ sung scope cần thiết và cài lại app |
| `channel_not_found` | Channel ID không tồn tại trong workspace của token hoặc bot không thể truy cập | Kiểm tra workspace, ID và quyền xem channel |
| `not_in_channel` | Bot chưa tham gia channel đích | Mời bot vào channel hoặc điều chỉnh mapping |
| `ratelimited` | Vượt giới hạn tốc độ của method | Tôn trọng `Retry-After` trước khi thử lại |
| `msg_too_long` | Nội dung vượt giới hạn cho phép | Rút gọn nội dung hoặc chuyển chi tiết sang trang ứng dụng |
| `restricted_action` | Workspace hoặc chính sách quản trị không cho phép thao tác | Chuyển cho quản trị viên kiểm tra chính sách |

Tên lỗi và ngữ cảnh cụ thể cần được đọc từ response thực tế. Không ánh xạ mọi lỗi thành “Slack unavailable”, vì cách đó làm mất thông tin cần thiết để sửa cấu hình.

Lỗi token, thiếu scope, sai channel và payload không hợp lệ thường không tự hết khi retry. Hãy đánh dấu là lỗi cấu hình hoặc dữ liệu, ghi log có kiểm soát và thông báo cho người phụ trách. Retry vô hạn các lỗi này chỉ làm tăng tải và tạo log nhiễu.

## 9. Rate limit và retry an toàn

Slack áp dụng rate limit theo method và workspace. Khi vượt giới hạn, API có thể trả HTTP 429 và header `Retry-After` cho biết thời gian cần chờ trước khi gửi lại. Worker phải tôn trọng header này; không retry ngay và không tự đặt một khoảng chờ ngắn hơn.

Với lỗi mạng tạm thời hoặc HTTP 5xx, có thể dùng exponential backoff kèm jitter. Đặt giới hạn số lần thử, tổng thời gian retry và số request đồng thời. Khi hết giới hạn, chuyển bản ghi sang trạng thái cần xử lý hoặc dead-letter queue để có thể điều tra và phát lại có kiểm soát.

Ví dụ chính sách:

| Tình huống | Hành động |
|---|---|
| HTTP 429 | Chờ theo `Retry-After`, sau đó thử lại nếu còn trong ngân sách retry |
| HTTP 5xx | Backoff tăng dần, thêm jitter và giới hạn số lần thử |
| Timeout trước khi biết kết quả | Đánh dấu kết quả chưa xác định; đánh giá nguy cơ gửi trùng trước khi retry |
| `invalid_auth` hoặc `missing_scope` | Dừng retry và yêu cầu sửa cấu hình quyền |
| `not_in_channel` hoặc `channel_not_found` | Kiểm tra membership và channel mapping |
| Payload không hợp lệ | Sửa formatter hoặc dữ liệu trước khi gửi lại |

Timeout cần được xử lý thận trọng: Slack có thể đã tạo thông điệp nhưng response không đến được ứng dụng. Nếu gửi lại ngay, người nhận có thể thấy hai cảnh báo giống nhau. Dùng `eventId` hoặc khóa thông báo duy nhất để deduplicate ở phía ứng dụng, lưu trạng thái từng lần thử và có quy trình đối soát khi kết quả chưa xác định. Khóa nội bộ giúp tránh xử lý lặp cùng sự kiện; nó không tự làm cho `chat.postMessage` trở thành thao tác idempotent ở phía Slack.

Rate limit cũng cần được điều phối giữa nhiều worker. Nếu mỗi worker tự retry mà không chia sẻ trạng thái, tất cả có thể gửi lại cùng lúc sau một đợt 429. Một hàng đợi có kiểm soát concurrency hoặc bộ điều phối theo workspace/method sẽ giúp giảm hiện tượng này.

## 10. Bảo vệ bot token

Bot token cho phép thực hiện các thao tác theo quyền đã cấp cho ứng dụng. Nếu token bị lộ, người khác có thể sử dụng các quyền đó để tương tác với workspace. Vì vậy:

- Lưu token trong secret manager hoặc kho secret của nền tảng triển khai.
- Chỉ cấp quyền đọc secret cho service cần gọi Slack.
- Không commit token vào Git, file cấu hình chia sẻ, Docker image hoặc script triển khai.
- Không log token, header `Authorization`, object cấu hình chứa token hay URL debug có thể tiết lộ bí mật.
- Tách token theo workspace và môi trường; không dùng chung token staging với production.
- Cấp OAuth scope tối thiểu và định kỳ rà soát quyền của Slack app.
- Có quy trình thu hồi và thay token khi nghi ngờ bị lộ; cập nhật secret và khởi động lại hoặc reload service theo cơ chế triển khai.

Ví dụ nạp token qua biến môi trường:

```yaml
app:
  slack:
    bot-token: ${SLACK_BOT_TOKEN}
```

Biến môi trường chỉ là cách truyền cấu hình vào tiến trình; ở production, giá trị nên được cấp bởi secret manager hoặc nền tảng quản lý secret. Không ghi giá trị token mặc định vào file cấu hình. Khi token không hợp lệ, hãy kiểm tra trạng thái app, workspace và quy trình cài đặt thay vì in token ra log để chẩn đoán.

## 11. Kiểm thử tích hợp Web API

Có thể kiểm thử phần lớn logic mà không gửi tin nhắn tới workspace thật.

**Unit test cho router:** xác nhận `payments-on-call` được ánh xạ tới channel ID cấu hình, khóa không tồn tại bị từ chối và không có đường đi cho channel tùy ý từ request bên ngoài.

**Unit test cho service gửi:** mock `MethodsClient` để xác nhận request có đúng channel ID, text, blocks và `thread_ts`; kiểm tra response `ok: true` lưu lại `channel` và `ts`; kiểm tra `ok: false` được chuyển thành lỗi nội bộ.

**Test quyền và lỗi API:** mô phỏng `invalid_auth`, `missing_scope`, `not_in_channel`, `channel_not_found` và `ratelimited`. Xác nhận lỗi cấu hình không bị retry vô hạn và lỗi rate limit sử dụng thời gian chờ từ response.

**Integration test:** nếu cần xác minh Slack app thực sự hoạt động, dùng workspace thử nghiệm, bot token riêng và channel dành riêng cho test. Không sử dụng channel trực production trong test tự động. Sau test, kiểm tra thông điệp đã được tạo đúng channel và xóa hoặc giữ lại theo chính sách của workspace.

Các kịch bản quan trọng:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Sự kiện thanh toán thất bại | Gửi tới channel thanh toán được cấu hình |
| Recipient key không tồn tại | Trả lỗi cấu hình, không gửi tới channel mặc định |
| Bot chưa tham gia channel | Ghi nhận lỗi quyền và yêu cầu sửa membership |
| Gửi thông điệp gốc thành công | Lưu channel ID và `ts` |
| Reply có `thread_ts` | Thông điệp xuất hiện trong thread đúng |
| API trả `ok: false` với HTTP thành công | Ghi nhận lỗi API, không đánh dấu `SENT` |
| API trả 429 | Chờ đúng `Retry-After` trước khi retry |
| Timeout sau khi gửi | Đánh dấu kết quả chưa xác định và áp dụng chống gửi trùng |

## 12. Ví dụ hành trình hoàn chỉnh

Giả sử hệ thống hỗ trợ phát sự kiện `SupportTicketEscalated` với `eventId`, `ticketId`, mức độ ưu tiên và đường dẫn xử lý. Notification service tạo nội dung ngắn, chọn recipient key `support-on-call` và chuyển command cho sender. Router tìm channel ID trong cấu hình của workspace production. Slack Java SDK gọi `chat.postMessage` bằng bot token đã nạp từ secret manager.

Nếu response có `ok: true`, ứng dụng lưu `channel` và `ts` cùng ticket ID. Khi ticket có cập nhật tiếp theo, ứng dụng sử dụng timestamp đã lưu làm `thread_ts` để trả lời trong đúng thread. Khi ticket được giải quyết, tùy chính sách, bot có thể cập nhật thông điệp gốc bằng `chat.update` để thể hiện trạng thái cuối cùng.

Nếu API trả 429, worker lên lịch thử lại sau thời gian trong `Retry-After`. Nếu response báo `not_in_channel`, ứng dụng ghi nhận lỗi quyền và yêu cầu mời bot vào channel. Nếu token thiếu scope, quản trị viên cập nhật OAuth scope và cài lại app theo quy trình. Nếu timeout khiến không rõ Slack đã nhận thông điệp hay chưa, hệ thống đánh dấu trạng thái chưa xác định và đối soát trước khi gửi lại để hạn chế cảnh báo trùng.

Với cách tổ chức này, mã xử lý ticket chỉ phát sự kiện và chọn người nhận logic. Phần tích hợp Slack chịu trách nhiệm ánh xạ channel, xác thực bằng bot token, gửi và quản lý thông điệp, theo dõi response cũng như xử lý lỗi. Khi đổi channel hoặc điều chỉnh quy tắc định tuyến, ứng dụng có thể cập nhật cấu hình và chính sách mà không phải sửa luồng nghiệp vụ phát sinh sự kiện.
