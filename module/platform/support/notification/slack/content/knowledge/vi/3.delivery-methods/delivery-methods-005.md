# Khi nào chỉ cần Java Slack SDK và khi nào cần Bolt for Java

Khi xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring, lựa chọn thư viện phụ thuộc vào chiều giao tiếp mà ứng dụng cần hỗ trợ. Nếu ứng dụng chỉ chủ động gửi cảnh báo tới Slack, Java Slack SDK thường đã đủ. Nếu Slack cần chủ động gọi ngược vào ứng dụng qua Events API, slash commands, button, modal hoặc shortcut, Bolt for Java giúp xử lý vòng đời request và các listener theo cách có cấu trúc hơn.

Hai lựa chọn không loại trừ nhau. Bolt for Java được xây dựng trên nền Slack SDK và có thể dùng các client của SDK để gọi Web API. Điểm khác biệt chính là tầng xử lý ứng dụng: SDK cung cấp client và mô hình dữ liệu để gọi Slack API; Bolt cung cấp thêm cách tiếp nhận, xác thực, phân phối và phản hồi các request đến từ Slack.

## 1. Phân biệt Java Slack SDK và Bolt for Java

### Java Slack SDK: client để ứng dụng gọi Slack

Java Slack SDK là bộ thư viện Java để tích hợp với Slack. Với dịch vụ thông báo, phần thường dùng nhất là Web API client. Ứng dụng lấy bot token từ nơi lưu secret, gọi phương thức như `chat.postMessage`, kiểm tra phản hồi rồi ghi nhận kết quả gửi.

Ví dụ, một service Spring nhận sự kiện nghiệp vụ `PaymentFailed` và gửi cảnh báo tới channel đã cấu hình. Service tự xác định workspace, channel, nội dung Block Kit và thread (nếu có), sau đó gọi Slack Web API bằng SDK. Slack không cần gọi endpoint của ứng dụng trong luồng đơn giản này.

SDK cũng có client hỗ trợ Incoming Webhooks và các API khác của Slack. Nếu dùng Incoming Webhook, ứng dụng gửi payload tới webhook URL đã được cấp. Nếu dùng Web API, ứng dụng gọi phương thức tương ứng bằng token có scopes và quyền truy cập phù hợp. Cả hai đều có thể được tích hợp trực tiếp trong service Java mà không cần Bolt.

Ví dụ gửi tin nhắn bằng Web API:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackNotificationSender {
    private final MethodsClient methods;

    public SlackNotificationSender(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public void send(String channelId, String message) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(message)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack chat.postMessage failed: " + response.getError()
            );
        }
    }
}
```

> Đoạn mã minh họa cách gọi SDK cho một installation đơn. Trong ứng dụng thật, không truyền token từ controller hay request của người dùng; hãy lấy credential theo installation/workspace từ secret manager hoặc lớp quản lý OAuth. Với ứng dụng đa workspace, không tạo một `MethodsClient` dùng chung cho mọi tenant nếu mỗi workspace có token riêng.

### Bolt for Java: framework xử lý request đến từ Slack

Bolt for Java bổ sung tầng xử lý ứng dụng cho những tương tác mà Slack gửi tới hệ thống. Thay vì tự viết toàn bộ bộ định tuyến cho payload, handler theo loại sự kiện, thao tác xác nhận và phản hồi, ứng dụng đăng ký listener cho các loại tương tác cần hỗ trợ.

Những trường hợp thường phù hợp với Bolt gồm:

- Người dùng nhắc tới bot và ứng dụng cần xử lý App Mention hoặc một Slack event khác.
- Người dùng chạy slash command như `/notify` hoặc `/incident`.
- Người dùng nhấn button, chọn menu hoặc thực hiện action trong Block Kit.
- Ứng dụng mở modal, nhận dữ liệu gửi từ modal hoặc xử lý shortcut.
- Ứng dụng cần tổ chức middleware, xác thực request, authorization và listener theo từng loại tương tác.

Ví dụ đăng ký listener cho App Mention:

```java
import com.slack.api.bolt.App;
import com.slack.api.bolt.AppConfig;
import com.slack.api.model.event.AppMentionEvent;

App app = new App(AppConfig.builder()
    .singleTeamBotToken(botToken)
    .signingSecret(signingSecret)
    .build());

app.event(AppMentionEvent.class, (event, context) -> {
    context.say("Mình đã nhận được yêu cầu.");
    return context.ack();
});
```

> Đây là ví dụ khởi tạo Bolt cho một workspace. Với ứng dụng nhiều workspace hoặc Enterprise Grid, cần cấu hình OAuth/authorization để chọn token theo installation; không dùng `singleTeamBotToken` như một token toàn cục cho mọi workspace. Phần triển khai HTTP hoặc Socket Mode cũng cần được cấu hình phù hợp với môi trường chạy.

## 2. Luồng giao tiếp quyết định lựa chọn

Điểm cần xác định đầu tiên là ai khởi tạo giao tiếp.

```mermaid
flowchart TD
    A[Ứng dụng Java/Spring] --> B{Ai khởi tạo giao tiếp?}
    B -->|Ứng dụng gửi thông báo| C[Java Slack SDK hoặc Incoming Webhook]
    C --> D[Slack Web API / Webhook]
    D --> E[Channel hoặc thread]
    B -->|Người dùng hoặc Slack gửi tương tác| F[Slack Events API / Interactivity]
    F --> G[Bolt for Java]
    G --> H[Listener / middleware / ack]
    H --> I[Logic nghiệp vụ]
    I --> J[Slack Web API qua SDK]
```

Ở nhánh gửi đi, ứng dụng chủ động gọi Slack. Ở nhánh nhận vào, Slack gửi event hoặc payload tương tác tới ứng dụng; ứng dụng phải tiếp nhận và phản hồi đúng giao thức. Một sản phẩm có thể cần cả hai nhánh: dùng Bolt nhận tương tác, sau đó dùng client của SDK để gửi thông báo hoặc cập nhật tin nhắn.

## 3. Khi nào chỉ cần Java Slack SDK?

Chọn SDK trực tiếp khi Slack chủ yếu là đích nhận thông báo và ứng dụng không cần xử lý tương tác từ người dùng Slack. Đây là trường hợp phổ biến của một service backend gửi cảnh báo từ luồng nghiệp vụ, lịch chạy hoặc hệ thống giám sát.

Các ví dụ phù hợp:

| Nhu cầu | Vì sao SDK đã đủ |
|---|---|
| Gửi cảnh báo khi đơn hàng lỗi hoặc thanh toán thất bại | Service nghiệp vụ chủ động gọi `chat.postMessage` |
| Gửi báo cáo định kỳ tới channel vận hành | Scheduler trong Spring gọi sender theo lịch |
| Gửi thông báo tới channel được cấu hình theo tenant | Resolver chọn installation và channel rồi gọi Web API |
| Đăng Block Kit để trình bày cảnh báo | SDK gửi payload blocks qua phương thức API hỗ trợ |
| Gửi qua Incoming Webhook | Chỉ cần HTTP client hoặc client webhook phù hợp; không cần framework nhận tương tác |
| Cập nhật tin nhắn trong thread khi có kết quả xử lý | Service lưu `channel_id` và `thread_ts`, sau đó gọi API phù hợp |

Với cách này, cấu trúc Spring có thể đơn giản: controller hoặc consumer nhận sự kiện nghiệp vụ, service tạo thông báo, destination resolver chọn đích và sender gọi Slack. Tách sender khỏi nghiệp vụ để có thể đổi giữa Web API và Incoming Webhook mà không làm thay đổi logic xử lý sự kiện.

```mermaid
flowchart LR
    A[REST API / Scheduler / Message Consumer] --> B[Notification Service]
    B --> C[Destination Resolver]
    C --> D[Slack SDK Client]
    D --> E[Slack Channel]
```

> Chỉ gửi đi không có nghĩa là bỏ qua vận hành. Sender vẫn phải bảo vệ token, kiểm tra scopes và quyền channel, xử lý `ok=false`, phân loại lỗi, tôn trọng `429`/`Retry-After`, đặt timeout và tránh retry vô hạn. Với gửi bất đồng bộ, cần có idempotency hoặc cơ chế chống gửi trùng phù hợp với nghiệp vụ.

## 4. Khi nào nên dùng Bolt for Java?

Chọn Bolt khi ứng dụng phải nhận và xử lý các tương tác được Slack gửi tới. Nếu chỉ dùng SDK, nhóm phát triển phải tự xây dựng endpoint, kiểm tra chữ ký request trong HTTP mode, phân tích payload, định tuyến theo loại tương tác, xác nhận request đúng hạn và tạo response theo giao thức. Bolt cung cấp cấu trúc listener và các tiện ích để giảm phần mã hạ tầng này.

| Nhu cầu | Giá trị của Bolt |
|---|---|
| Nhận Events API | Đăng ký listener theo loại event và xử lý payload theo cấu trúc |
| Nhận slash commands | Định tuyến command tới handler và gửi acknowledgement/response |
| Xử lý button hoặc select trong Block Kit | Đăng ký action handler theo action ID |
| Nhận modal submission | Định tuyến dữ liệu submit tới listener tương ứng |
| Xử lý shortcut | Đăng ký listener cho shortcut và phản hồi theo ngữ cảnh |
| Dùng middleware hoặc authorization | Tổ chức các bước dùng chung trước khi gọi logic nghiệp vụ |

Ví dụ, một bot hỗ trợ có thể nhận `/incident`, mở modal để người trực nhập mức độ sự cố, rồi khi người dùng nhấn Submit, Bolt chuyển payload tới listener. Listener lưu sự cố vào hệ thống nội bộ và dùng Slack client để đăng thông báo vào channel vận hành. Đây là luồng tương tác hai chiều nên Bolt có ích rõ rệt.

### Acknowledgement phải nhanh

Slack yêu cầu ứng dụng xác nhận nhiều loại request tương tác trong thời gian ngắn (thường là khoảng ba giây). Handler không nên chạy truy vấn dài, gọi hệ thống bên ngoài chậm hoặc thực hiện toàn bộ quy trình sự cố trước khi acknowledgement.

Một mẫu xử lý an toàn là xác nhận request sớm, đưa công việc dài vào queue hoặc executor, rồi cập nhật kết quả sau bằng Web API hoặc response mechanism phù hợp. Cần phân biệt acknowledgement với thông báo kết quả: `ack` xác nhận Slack đã chuyển request tới ứng dụng; nó không tự chứng minh nghiệp vụ đã hoàn thành.

Với Events API, nên lưu `event_id` hoặc một khóa tương đương để chống xử lý trùng khi Slack retry do không nhận được phản hồi. Với interactive payload, cũng cần thiết kế thao tác idempotent để người dùng nhấn lại hoặc request được gửi lại không tạo ra hành động nghiệp vụ lặp ngoài ý muốn.

## 5. HTTP mode và Socket Mode khi dùng Bolt

Bolt có thể tiếp nhận request từ Slack theo các cách triển khai khác nhau. Hai lựa chọn thường gặp là HTTP mode và Socket Mode.

| Tiêu chí | HTTP mode | Socket Mode |
|---|---|---|
| Kết nối | Slack gửi HTTP request tới Request URL của ứng dụng | Ứng dụng mở kết nối WebSocket tới Slack |
| Hạ tầng mạng | Endpoint cần được Slack truy cập qua HTTPS | Thường hữu ích khi không muốn mở public inbound endpoint |
| Xác thực | Cần xác minh request signature bằng signing secret | Dùng app-level token để thiết lập kết nối Socket Mode |
| Token | Bot/user token vẫn dùng cho Web API theo installation | Vẫn cần bot/user token riêng cho hành động Web API; app-level token phục vụ kết nối |
| Vận hành | Cần ingress, TLS, routing và khả năng mở rộng HTTP | Cần quản lý vòng đời WebSocket, reconnect và kết nối hoạt động |

HTTP mode thường phù hợp khi ứng dụng đã có hạ tầng endpoint HTTPS công khai, load balancer và quy trình vận hành HTTP. Socket Mode hữu ích trong môi trường phát triển nội bộ hoặc hạ tầng không nhận inbound traffic trực tiếp. Socket Mode không thay thế bot token: app-level token (thường có tiền tố `xapp-` và scope kết nối tương ứng) phục vụ kết nối Socket Mode, còn bot token (thường có tiền tố `xoxb-`) dùng để gọi Web API theo installation.

Với Spring Boot, hãy quản lý Bolt app hoặc Socket Mode connection như thành phần có vòng đời của ứng dụng. Khởi tạo khi ứng dụng sẵn sàng, đóng kết nối khi shutdown và tránh tạo một kết nối mới cho mỗi HTTP request. Nếu triển khai HTTP mode, sử dụng adapter hoặc integration tương thích với phiên bản Bolt đang dùng để chuyển request tới Bolt handler; không tự giả định tên class adapter giữa các phiên bản là giống nhau.

## 6. Kết hợp SDK và Bolt trong một ứng dụng Spring

Một ứng dụng có cả thông báo tự động và tương tác người dùng có thể dùng Bolt để nhận request, còn các service nghiệp vụ gọi Slack Web API qua SDK. Ví dụ, người trực nhấn nút “Acknowledge” trên cảnh báo. Bolt xác nhận action, gọi service cập nhật trạng thái incident, rồi service dùng SDK cập nhật tin nhắn hoặc đăng phản hồi vào thread.

```mermaid
flowchart TD
    A[Slack Events / Actions] --> B[Bolt Listener]
    B --> C[Acknowledge sớm]
    C --> D[Incident Service]
    D --> E[Database / Queue]
    D --> F[Slack SDK Client]
    F --> G[Update message / Post reply]
    H[Business Event / Scheduler] --> I[Notification Service]
    I --> F
```

Nên giữ ranh giới trách nhiệm rõ ràng:

- **Bolt listener** tiếp nhận request, xác nhận và chuyển dữ liệu hợp lệ sang use case.
- **Application service** thực hiện quy tắc nghiệp vụ, kiểm tra quyền người dùng và cập nhật trạng thái.
- **Slack client adapter** gửi tin nhắn, cập nhật message hoặc gọi API; nó không quyết định quy tắc nghiệp vụ.
- **Installation/destination resolver** chọn token và đích gửi theo workspace hoặc tenant.
- **Secret provider** lấy token và signing secret từ kho bí mật; log không được chứa giá trị bí mật.

Thiết kế này cũng giúp kiểm thử độc lập: test listener với request giả lập, test service nghiệp vụ không cần gọi Slack thật và test adapter bằng mock Slack client hoặc môi trường tích hợp riêng.

## 7. Các điểm cần cân nhắc trước khi chọn

| Câu hỏi | Nếu câu trả lời là “không” | Nếu câu trả lời là “có” |
|---|---|---|
| Slack chỉ nhận thông báo từ ứng dụng? | Xem xét Bolt nếu cần nhận request từ Slack | SDK thường đủ |
| Có slash command, button, modal hoặc shortcut? | Không cần Bolt chỉ vì muốn gửi Block Kit | Bolt là lựa chọn phù hợp để quản lý listener |
| Đã có endpoint HTTPS công khai? | Có thể cân nhắc Socket Mode | HTTP mode với Bolt có thể tích hợp vào hạ tầng hiện có |
| Ứng dụng phục vụ nhiều workspace? | Cấu hình token đơn workspace có thể phù hợp | Cần OAuth/authorization và registry installation; lựa chọn SDK hay Bolt không loại bỏ yêu cầu này |
| Có quy trình nghiệp vụ dài sau khi nhận action? | Xử lý trực tiếp nếu thao tác nhanh và an toàn | Acknowledge sớm rồi đưa tác vụ dài vào queue/executor |

Đừng chọn Bolt chỉ vì ứng dụng sử dụng Block Kit. Block Kit là định dạng nội dung message; một service chỉ gửi Block Kit vẫn có thể dùng SDK hoặc Incoming Webhook. Bolt trở nên hữu ích khi cần nhận và điều phối tương tác từ Slack.

## 8. Checklist triển khai

Trước khi đưa tích hợp vào môi trường thật, xác nhận các điểm sau:

1. **Xác định chiều giao tiếp:** liệt kê rõ event nào ứng dụng gửi đi và loại tương tác nào Slack gửi vào.
2. **Chọn thư viện theo nhu cầu:** SDK cho client gọi API; thêm Bolt khi cần listener và request handling.
3. **Chọn phương thức nhận request:** HTTP mode hoặc Socket Mode; kiểm tra adapter và phiên bản thư viện.
4. **Cấu hình quyền:** khai báo scopes tối thiểu, event subscriptions và interactivity/command settings cần thiết trong Slack app.
5. **Quản lý installation:** lưu token theo workspace, hỗ trợ OAuth nếu cài đặt nhiều workspace và không dùng token của workspace này cho workspace khác.
6. **Bảo vệ bí mật:** lưu bot token, app-level token và signing secret trong secret manager; che chúng khỏi log và exception.
7. **Xử lý request đúng hạn:** acknowledgement sớm, tách tác vụ dài khỏi listener và xử lý retry/idempotency.
8. **Xử lý lỗi gửi đi:** phân biệt lỗi xác thực, thiếu quyền, channel không hợp lệ, rate limit và lỗi mạng; retry có giới hạn theo chính sách.
9. **Kiểm thử:** xác nhận event/action được định tuyến đúng, request giả mạo bị từ chối trong HTTP mode, duplicate không tạo hành động lặp và thông báo đi đúng workspace/channel/thread.
10. **Quan sát vận hành:** ghi nhận loại event, workspace, channel, thời gian xử lý và kết quả API ở mức an toàn; tuyệt đối không ghi token hay webhook URL.

Với một backend Java/Spring chỉ phát cảnh báo, bắt đầu bằng Java Slack SDK hoặc Incoming Webhook sẽ giữ kiến trúc gọn và dễ vận hành. Khi sản phẩm cần bot tương tác với người dùng Slack, thêm Bolt for Java để quản lý luồng request đến; tiếp tục dùng Slack SDK cho các thao tác Web API trong logic nghiệp vụ.
