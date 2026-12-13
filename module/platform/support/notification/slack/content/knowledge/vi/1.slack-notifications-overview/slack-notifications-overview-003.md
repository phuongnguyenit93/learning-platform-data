# Quan hệ giữa ứng dụng nguồn, bộ gửi, Slack app và người nhận

## Bức tranh tổng thể

Một hệ thống thông báo Slack thường có bốn thành phần với trách nhiệm riêng:

1. **Ứng dụng nguồn** phát hiện sự kiện cần thông báo, chẳng hạn đơn hàng bị lỗi, ticket mới được tạo hoặc một tác vụ nền thất bại.
2. **Bộ gửi thông báo** trong ứng dụng Java/Spring tiếp nhận sự kiện, quyết định có gửi hay không, chọn nơi nhận và tạo nội dung phù hợp.
3. **Slack app** cung cấp danh tính, quyền truy cập và điểm tích hợp để bộ gửi có thể đưa thông điệp vào một workspace Slack.
4. **Người nhận** là thành viên hoặc nhóm thành viên theo dõi channel, cuộc trò chuyện trực tiếp hoặc thread đã chọn.

Luồng cơ bản:

```mermaid
flowchart LR
    A[Ứng dụng nguồn] -->|Sự kiện nghiệp vụ| B[Bộ gửi thông báo]
    B -->|Chọn đích và tạo nội dung| C[Slack app]
    C -->|Đăng thông điệp| D[Channel, DM hoặc thread]
    D --> E[Người nhận]
```

Slack app là cầu nối giữa hệ thống của bạn và workspace Slack. Nó không tự quyết định sự kiện nghiệp vụ nào quan trọng. Quyết định đó thuộc về ứng dụng nguồn và bộ gửi. Tương tự, người nhận thường không phải một địa chỉ email được truyền trực tiếp: thông điệp được đăng vào một đích Slack, rồi những thành viên có mặt và theo dõi đích đó sẽ nhìn thấy thông báo.

## Trách nhiệm của từng thành phần

### Ứng dụng nguồn: tạo ra sự kiện

Ứng dụng nguồn hiểu nghiệp vụ và là nơi biết điều gì vừa xảy ra. Ví dụ, dịch vụ hỗ trợ khách hàng biết một ticket đã chuyển sang trạng thái `URGENT`; dịch vụ thanh toán biết một giao dịch bị từ chối; scheduler biết một tác vụ định kỳ không hoàn thành.

Ứng dụng nguồn nên phát ra dữ liệu mô tả sự kiện, thay vì tự xây dựng chi tiết giao tiếp với Slack. Một sự kiện có thể chứa mã đối tượng, loại sự kiện, mức độ nghiêm trọng, thời điểm xảy ra và liên kết tới màn hình xử lý:

```java
public record SupportAlert(
    String ticketId,
    String title,
    String severity,
    Instant occurredAt,
    URI ticketUrl
) {}
```

Sự kiện này mô tả điều đã xảy ra. Nó không cần chứa bot token, webhook URL hay cấu trúc Block Kit. Nhờ vậy, cùng một sự kiện có thể được dùng cho Slack, email hoặc hệ thống giám sát khác mà không buộc nghiệp vụ phụ thuộc vào một nhà cung cấp thông báo.

### Bộ gửi thông báo: điều phối và chuyển đổi

Bộ gửi là phần nằm trong ứng dụng Java/Spring, đứng giữa sự kiện nghiệp vụ và Slack. Nó thường đảm nhiệm các việc sau:

- Nhận sự kiện qua Spring event, message broker hoặc lời gọi từ một service.
- Áp dụng quy tắc gửi: loại sự kiện nào cần thông báo, mức độ nào cần gửi ngay và trường hợp nào nên bỏ qua.
- Định tuyến: chọn channel, người nhận hoặc thread dựa trên loại sự kiện, nhóm phụ trách hay mức độ nghiêm trọng.
- Chuyển dữ liệu nghiệp vụ thành văn bản hoặc Block Kit dễ đọc.
- Gọi Slack qua Incoming Webhook hoặc Web API/Slack SDK.
- Ghi nhận kết quả, xử lý lỗi, giới hạn tốc độ và retry theo chính sách.

Ví dụ, ticket thông thường có thể vào `#support-queue`, còn ticket nghiêm trọng được chuyển tới `#support-oncall`. Quy tắc chọn channel nên nằm trong cấu hình hoặc lớp điều phối của ứng dụng, để thay đổi cách phân tuyến không làm thay đổi logic xử lý ticket.

Một cách tổ chức đơn giản trong Spring là để listener nhận sự kiện và giao phần điều phối cho service:

```java
@Component
public class SupportAlertListener {
    private final SlackNotificationService notifications;

    public SupportAlertListener(SlackNotificationService notifications) {
        this.notifications = notifications;
    }

    @EventListener
    public void on(SupportAlert alert) {
        notifications.send(alert);
    }
}
```

`SlackNotificationService` có thể chọn đích và định dạng nội dung; một gateway riêng chịu trách nhiệm gọi Slack. Cách chia này giúp kiểm thử quy tắc nghiệp vụ mà không cần gửi thông điệp thật tới workspace.

### Slack app: danh tính và quyền tích hợp

Slack app được tạo và cấu hình trong Slack API. App được cài đặt vào workspace và xác định hệ thống bên ngoài được phép thực hiện những thao tác nào. Tùy cách gửi, app cung cấp một trong hai loại thông tin tích hợp phổ biến:

| Cách gửi | Thông tin dùng để xác thực | Cách xác định nơi nhận |
|---|---|---|
| Incoming Webhooks | Webhook URL được Slack cấp cho app và channel đã chọn | Channel gắn với webhook URL; ứng dụng thường ánh xạ từng URL theo mục đích gửi |
| Web API qua bot token | Bot token của Slack app cùng các OAuth scope được cấp | Bộ gửi truyền channel ID trong lời gọi API; bot phải có quyền đăng vào đích đó |

**Incoming Webhooks** phù hợp khi ứng dụng chỉ cần gửi thông điệp tới một số channel đã cấu hình trước. Mỗi webhook URL gắn với workspace và channel được chọn khi cấu hình. Có thể tạo nhiều webhook cho nhiều channel, nhưng mỗi URL phải được quản lý như một bí mật.

**Web API** phù hợp khi cần điều khiển đích linh hoạt hơn, chẳng hạn chọn channel theo dữ liệu ticket hoặc gửi phản hồi vào một thread cụ thể. Với `chat.postMessage`, bộ gửi cung cấp channel ID và nội dung. Bot token cần scope phù hợp, thường là `chat:write`; bot cũng cần được mời vào channel tương ứng. Scope `chat:write.public` có thể cho phép bot đăng vào public channel mà chưa tham gia, nếu ứng dụng thực sự cần quyền đó và workspace cho phép.

Slack SDK cho Java cung cấp client để gọi Web API từ ứng dụng Java. Ví dụ rút gọn:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(messageText)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Trong ví dụ, `botToken` là bí mật do cấu hình runtime cung cấp; `channelId` là đích đã được bộ gửi chọn. Không ghi token hoặc webhook URL vào source code, log, thông báo lỗi trả về cho người dùng hay kho mã. Nên lưu chúng trong secret manager hoặc cơ chế quản lý bí mật tương đương và chỉ cấp quyền tối thiểu cần thiết.

Slack app cũng có thể bật Block Kit để nhận nội dung có cấu trúc như section, button, context hoặc link. Block Kit quyết định cách thông điệp hiển thị; nó không thay thế cơ chế xác thực hay phương thức vận chuyển. Cùng một nội dung Block Kit có thể được gửi qua Web API hoặc Incoming Webhooks nếu payload và tính năng được hỗ trợ.

### Người nhận: nơi thông điệp được nhìn thấy

Người nhận được xác định gián tiếp thông qua đích Slack mà bộ gửi chọn:

- **Channel** phù hợp với cảnh báo cần cả nhóm cùng theo dõi, ví dụ `#support-queue` hoặc `#incident-alerts`.
- **Tin nhắn trực tiếp (DM)** phù hợp với thông báo dành cho một cá nhân hoặc một nhóm nhỏ, khi app có quyền và thông tin định danh cần thiết.
- **Thread** phù hợp để cập nhật tiếp diễn về cùng một ticket hoặc sự cố, giúp channel chính không bị nhiều thông điệp rời rạc.

Khi dùng Web API, bộ gửi có thể truyền `thread_ts` cùng channel để đăng câu trả lời vào thread đã tồn tại. Khi cần nhắc một thành viên, nội dung Slack thường dùng user ID theo dạng `<@USER_ID>`; không nên dựa vào tên hiển thị vì tên có thể thay đổi hoặc không duy nhất.

Gửi thành công có nghĩa Slack đã chấp nhận yêu cầu đăng thông điệp. Điều đó không chứng minh mọi thành viên đã đọc, đã nhận thông báo đẩy hoặc đã xử lý công việc. Nếu nghiệp vụ cần xác nhận xử lý, ứng dụng phải có một cơ chế phản hồi riêng, chẳng hạn nút tương tác, cập nhật trạng thái ticket hoặc xác nhận trong hệ thống nguồn.

## Luồng xử lý từ sự kiện đến người nhận

```mermaid
sequenceDiagram
    participant S as Ứng dụng nguồn
    participant N as Bộ gửi Spring
    participant A as Slack app / Slack API
    participant C as Channel hoặc thread
    participant U as Người nhận
    S->>N: Phát SupportAlert
    N->>N: Kiểm tra quy tắc và chọn đích
    N->>N: Tạo text hoặc Block Kit
    N->>A: Gửi webhook hoặc Web API
    A-->>N: Kết quả chấp nhận hoặc lỗi
    A->>C: Đăng thông điệp
    C-->>U: Hiển thị cho thành viên theo dõi
```

Theo luồng này, một cảnh báo ticket khẩn cấp có thể được xử lý như sau:

1. Dịch vụ ticket phát `SupportAlert` khi ticket chuyển sang mức khẩn cấp.
2. Listener trong Spring chuyển sự kiện tới `SlackNotificationService`.
3. Service áp dụng quy tắc và chọn `#support-oncall`; nếu đây là cập nhật của một sự cố đang mở, nó có thể chọn thread tương ứng.
4. Service tạo nội dung có mã ticket, lý do, thời điểm và liên kết xử lý; nếu cần, nội dung được biểu diễn bằng Block Kit.
5. Slack gateway gọi Incoming Webhook hoặc `chat.postMessage` bằng thông tin xác thực của Slack app.
6. Slack trả kết quả. Bộ gửi ghi nhận thành công hoặc phân loại lỗi để xử lý; thành viên trong channel hoặc thread nhìn thấy thông điệp theo quyền truy cập và cài đặt thông báo của họ.

## Chọn cách tích hợp phù hợp

| Nhu cầu | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Chỉ gửi cảnh báo tới một channel cố định | Incoming Webhooks | Cấu hình đơn giản, đích đã gắn với webhook |
| Chọn channel theo loại sự kiện hoặc nhóm phụ trách | Web API/Slack SDK | Có thể truyền channel ID cho từng lần gửi |
| Gửi cập nhật vào thread của ticket hoặc sự cố | Web API/Slack SDK | Có thể chỉ định `thread_ts` khi đăng thông điệp |
| Dùng thông điệp có nút hoặc bố cục phong phú | Block Kit kết hợp phương thức gửi phù hợp | Tách cấu trúc hiển thị khỏi cơ chế vận chuyển |
| Cần quản lý nhiều thao tác Slack và phản hồi API | Web API/Slack SDK | Có thể gọi các phương thức Slack khác theo scope được cấp |

Không cần cấp bot token với nhiều scope nếu một Incoming Webhook đáp ứng đủ yêu cầu. Ngược lại, khi ứng dụng cần định tuyến động, thao tác theo thread hoặc tương tác với Slack, Web API thường đem lại quyền kiểm soát cần thiết hơn. Quyết định nên dựa trên hành vi cần hỗ trợ và quyền tối thiểu mà app cần có.

## Các điểm cần giữ đúng khi triển khai

- **Giữ ranh giới trách nhiệm rõ ràng:** ứng dụng nguồn phát sự kiện nghiệp vụ; bộ gửi quyết định chính sách và đích; Slack app xác thực và thực hiện thao tác; channel hoặc thread phân phối nội dung tới người nhận.
- **Đừng trộn cấu hình đích với bí mật:** channel ID có thể được quản lý như cấu hình; bot token và webhook URL phải được bảo vệ như secret.
- **Xử lý lỗi theo phản hồi Slack:** phân biệt lỗi xác thực hoặc thiếu quyền, channel không hợp lệ, lỗi mạng và rate limit. Khi nhận HTTP 429, tôn trọng `Retry-After`/thời gian chờ Slack trả về; không retry liên tục theo vòng lặp ngắn.
- **Retry có kiểm soát:** chỉ retry lỗi tạm thời, đặt giới hạn số lần và khoảng chờ tăng dần. Với sự kiện quan trọng, cân nhắc lưu trạng thái gửi hoặc mã sự kiện để tránh tạo nhiều thông báo trùng khi ứng dụng gửi lại.
- **Không làm chậm luồng nghiệp vụ ngoài ý muốn:** nếu gửi Slack không phải điều kiện để hoàn tất giao dịch nghiệp vụ, hãy cân nhắc xử lý bất đồng bộ qua hàng đợi hoặc event listener phù hợp.
- **Kiểm thử ở đúng ranh giới:** kiểm thử quy tắc định tuyến và nội dung bằng mock gateway; kiểm thử tích hợp riêng cho xác thực, quyền app, channel và payload trên workspace thử nghiệm.

Khi có thể lần theo một sự kiện từ ứng dụng nguồn, qua quyết định của bộ gửi và danh tính Slack app, tới channel hoặc thread cụ thể, ta đã xác định được đường đi của thông báo. Đây là nền tảng để cấu hình quyền, bảo vệ token, xử lý rate limit và kiểm thử việc gửi thông báo trong các bài tiếp theo.
