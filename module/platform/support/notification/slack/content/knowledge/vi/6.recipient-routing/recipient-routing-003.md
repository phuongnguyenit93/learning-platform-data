# Gửi đến channel riêng tư và điều kiện app được truy cập

Channel riêng tư (private channel) trong Slack chỉ hiển thị với những thành viên được thêm vào channel. Việc cài một Slack app vào workspace không tự động đưa bot user của app vào mọi channel riêng tư. Vì vậy, một ứng dụng Java/Spring có thể có bot token hợp lệ và scope `chat:write` nhưng vẫn không gửi được tin nhắn vào channel riêng tư nếu bot chưa là thành viên hoặc app không được phép truy cập theo chính sách workspace.

Khi định tuyến thông báo đến channel riêng tư, cần kiểm tra đồng thời ba điều kiện: app đã được cài vào đúng workspace, bot user đã được thêm vào đúng channel riêng tư, và credential có scope cần thiết cho thao tác. Nếu ứng dụng nhận sự kiện từ channel đó, cần thêm quyền và đăng ký event phù hợp. Các điều kiện này áp dụng cho cả Slack Web API, Incoming Webhooks và luồng nhận Events API hoặc Socket Mode, dù cách cấu hình từng cơ chế khác nhau.

## 1. Phân biệt cài app vào workspace và thêm bot vào channel

Đây là hai thao tác riêng biệt:

- **Cài app vào workspace:** workspace chấp thuận ứng dụng và cấp installation cùng các quyền OAuth đã yêu cầu. App có thể nhận bot token để thực hiện các thao tác được cấp quyền.
- **Thêm bot user vào channel riêng tư:** một thành viên có quyền phù hợp mời bot vào channel cụ thể. Sau khi được thêm, bot mới có thể truy cập nội dung và thực hiện hành động trong phạm vi quyền được cấp.

Ví dụ, app `support-notifier` đã được cài vào workspace của công ty và bot có scope `chat:write`. Bot có thể gửi tin nhắn tới channel mà nó có quyền truy cập, nhưng việc cài app không có nghĩa bot tự động là thành viên của `#incident-private`. Một thành viên của channel cần mời bot vào channel đó, và chính sách quản trị workspace có thể yêu cầu quản trị viên phê duyệt ứng dụng hoặc thao tác thêm app.

Private channel có cơ chế kiểm soát thành viên riêng. Người không phải thành viên thường không nhìn thấy channel trong danh sách, không đọc được lịch sử và không thể gửi tin nhắn vào đó. App cũng chịu giới hạn này. Không nên xem bot token là quyền truy cập toàn workspace.

## 2. Quy trình cấp quyền truy cập cho app

Trước khi cấu hình định tuyến, hãy xác định đúng workspace, channel và người có quyền quản lý channel.

### Bước 1: Xác nhận app được cài vào workspace

Kiểm tra Slack app đã được cài vào đúng workspace đích, installation còn hiệu lực và bot user đã được tạo trong workspace. Nếu tổ chức hạn chế ứng dụng bên thứ ba hoặc yêu cầu phê duyệt từ quản trị viên, cần hoàn tất quy trình phê duyệt trước.

Không dùng token của app cài ở workspace thử nghiệm để gửi đến channel riêng tư ở workspace production. Token và installation phải tương ứng với workspace nơi channel tồn tại.

### Bước 2: Mời bot vào private channel

Một thành viên đang có quyền truy cập channel mở channel riêng tư, dùng chức năng thêm thành viên và chọn bot/app tương ứng. Tùy cấu hình workspace, việc thêm ứng dụng có thể bị giới hạn bởi chính sách quản trị hoặc quyền của người thực hiện.

Có thể dùng lệnh `/invite` trong channel nếu workspace hỗ trợ cách này và người thực hiện có quyền mời thành viên, ví dụ:

```text
/invite @support-notifier
```

Tên hiển thị của bot có thể khác với tên app. Hãy xác nhận đúng bot user thuộc đúng Slack app và đúng workspace trước khi mời. Nếu app không xuất hiện trong danh sách hoặc thao tác bị từ chối, nhờ workspace/channel admin kiểm tra chính sách ứng dụng và quyền thành viên.

### Bước 3: Lấy channel ID và cập nhật cấu hình

Sau khi bot được thêm, lấy channel ID từ thông tin channel hoặc công cụ quản trị phù hợp. Dùng channel ID làm đích định tuyến; không chỉ lưu tên `#incident-private`, vì tên có thể đổi và có thể trùng giữa các workspace.

Channel ID cần được lưu cùng workspace/team ID và môi trường. Cấu hình sai workspace vẫn có thể khiến một ID không hợp lệ hoặc trỏ đến một đích khác trong installation khác. Không suy ra quyền truy cập chỉ từ việc channel ID đã được lưu.

### Bước 4: Kiểm tra quyền gửi

Dùng một thông báo thử nghiệm có nội dung nhận biết được môi trường và gửi đến channel đã phê duyệt. Xác nhận tin nhắn xuất hiện trong đúng private channel, được gửi bởi đúng bot và không lộ dữ liệu nhạy cảm. Nếu kiểm tra thất bại, phân loại lỗi theo token, scope, membership, channel ID và chính sách workspace thay vì cấp thêm mọi scope.

## 3. Scope cần thiết và giới hạn của `chat:write.public`

Scope phải được chọn theo thao tác thực tế. Với Web API, `chat:write` là quyền bot thường dùng để gửi tin nhắn. Nếu cần đọc thông tin channel riêng tư hoặc nhận nội dung tin nhắn, ứng dụng có thể cần các scope đọc tương ứng, chẳng hạn `groups:read` hoặc `groups:history`, cùng event subscription phù hợp.

`chat:write.public` cho phép bot đăng vào public channel mà bot chưa tham gia trong các điều kiện Slack hỗ trợ. Scope này **không cấp quyền vào private channel** và không thay thế việc mời bot vào channel riêng tư. Không thêm scope này với kỳ vọng nó sẽ bỏ qua membership của private channel.

Một số ví dụ về nhu cầu và quyền:

| Nhu cầu | Cấu hình cần xem xét |
|---|---|
| Gửi thông báo bằng Web API | Bot token với `chat:write`; bot là thành viên của private channel đích |
| Đọc metadata private channel | Scope đọc private conversation phù hợp, ví dụ `groups:read`, và app phải có quyền truy cập channel |
| Đọc lịch sử tin nhắn private channel | Scope lịch sử phù hợp, ví dụ `groups:history`, cùng membership và chính sách dữ liệu |
| Nhận event tin nhắn trong private channel | Đăng ký bot event phù hợp, chẳng hạn `message.groups`, cấp scope cần thiết và thêm bot vào channel |
| Gửi đến public channel khi bot chưa tham gia | Xem xét `chat:write.public` nếu phù hợp; không áp dụng cho private channel |

Tên scope và khả năng sử dụng phụ thuộc loại token, cách cài app và API method. Hãy đối chiếu danh sách scope hiện hành của Slack cho từng method/event, chỉ cấp quyền tối thiểu và cài đặt lại app khi thay đổi quyền yêu cầu.

## 4. Gửi tin nhắn vào private channel bằng Slack Web API

Với Web API, ứng dụng gửi channel ID trong request `chat.postMessage`. Bot token phải thuộc installation của workspace chứa channel và bot phải là thành viên của private channel đó.

Ví dụ với Slack SDK cho Java:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(req -> req
    .channel(privateChannelId)
    .text("[PRODUCTION] Đã ghi nhận sự cố, nhóm đang điều tra."));

if (!response.isOk()) {
    String error = response.getError();
    // Phân loại lỗi, ghi log an toàn và chuyển sang xử lý phù hợp.
}
```

Trong ví dụ, `privateChannelId` được lấy từ cấu hình đã được phê duyệt cho đúng workspace. Không dùng tên channel thay cho ID trong logic gửi. `botToken` được lấy từ secret manager hoặc cấu hình bí mật của runtime; không hard-code token trong mã nguồn.

Nếu API trả `not_in_channel`, bot chưa tham gia channel hoặc trạng thái membership không còn hợp lệ. Hãy yêu cầu channel member/admin thêm bot, sau đó thử lại. Không giải quyết lỗi này bằng cách retry liên tục hoặc cấp `chat:write.public`, vì các hành động đó không tạo membership trong private channel.

Một số lỗi khác có thể xuất hiện:

- `channel_not_found`: channel ID sai, thuộc workspace khác hoặc bot không thể truy cập channel. Với private channel, Slack có thể không tiết lộ channel cho caller không có quyền.
- `missing_scope`: token chưa có scope cần thiết cho method. Bổ sung đúng scope, cài đặt lại app theo quy trình và dùng token của installation mới.
- `invalid_auth` hoặc `not_authed`: token thiếu, sai, hết hiệu lực hoặc không được gửi đúng cách.
- `restricted_action`: chính sách workspace hoặc channel chặn thao tác, ví dụ hạn chế ứng dụng hoặc quyền gửi.
- `is_archived`: channel đã được lưu trữ nên không thể gửi như channel đang hoạt động.

Không nên giả định mọi lỗi đều có cùng nguyên nhân. Log mã lỗi và correlation ID cần thiết, nhưng loại bỏ token, webhook URL và nội dung nhạy cảm trước khi ghi log.

## 5. Dùng Incoming Webhooks với private channel

Incoming Webhook là cơ chế gửi một chiều đến channel được liên kết với webhook URL. URL được tạo cho một Slack app và gắn với một đích nhận đã chọn trong quá trình cấu hình. Payload không được dùng để tùy ý chuyển webhook sang một private channel khác.

Khi muốn gửi vào private channel:

1. Xác nhận app được cài vào đúng workspace.
2. Đảm bảo app/bot được phép truy cập private channel theo quy trình của workspace và channel.
3. Cấu hình Incoming Webhook cho đúng channel đích bằng tài khoản có quyền phù hợp.
4. Lưu webhook URL trong secret manager của môi trường tương ứng.
5. Gửi một payload thử nghiệm và xác nhận thông báo xuất hiện trong đúng private channel.

Webhook URL là credential. Người có URL có thể gửi thông báo đến đích đã cấu hình, vì vậy không commit URL vào Git, không hiển thị trong log và không đưa vào tài liệu hoặc ticket công khai. Nếu URL bị lộ, thu hồi hoặc tạo lại theo quy trình quản trị Slack.

Khác với Web API, Incoming Webhook không nhận `channel` động trong payload để đổi đích tùy ý. Nếu ứng dụng cần chọn giữa nhiều private channel theo loại sự kiện, Web API thường phù hợp hơn vì có thể truyền channel ID đã được allowlist trong mỗi lần gọi. Mỗi webhook vẫn cần được cấu hình và quản lý riêng cho đích tương ứng.

## 6. Nhận sự kiện từ private channel

Nếu bot cần đọc hoặc phản hồi tin nhắn do thành viên gửi trong private channel, việc gửi thông báo thành công chưa đủ. App cần được thêm vào channel, có scope đọc phù hợp và đăng ký event tương ứng.

Với Events API, Slack gửi event đến Request URL sau khi app đã cấu hình Event Subscriptions và được cấp các quyền liên quan. Với Socket Mode, event được chuyển qua WebSocket. Hai cơ chế khác nhau ở cách vận chuyển và acknowledgement, nhưng không bỏ qua giới hạn membership: app chỉ nhận những sự kiện mà nó có quyền truy cập theo subscription, scope và membership.

Ví dụ, để xử lý message event trong private channel, cần xem xét event `message.groups` và scope lịch sử private conversation tương ứng như `groups:history`. App phải được thêm vào private channel để nhận nội dung ở đó. Nếu chỉ muốn gửi cảnh báo vào channel mà không đọc tin nhắn, không nên xin scope đọc lịch sử hoặc đăng ký event không cần thiết.

Khi nhận event, nên xác định `team_id`, `channel` và `event_id`, sau đó ánh xạ installation và chính sách định tuyến phù hợp. Không tin channel name hoặc nội dung payload như một cơ chế cấp quyền. Chỉ xử lý dữ liệu theo quyền đã được cấp và chống trùng lặp event trước khi tạo tác động nghiệp vụ.

## 7. Định tuyến an toàn đến nhiều private channel

Một hệ thống hỗ trợ có thể có các private channel riêng cho sự cố thanh toán, bảo mật, hỗ trợ khách hàng hoặc từng nhóm trực. Không nên cho phép người dùng gửi một channel ID tùy ý vào API nội bộ rồi để bot đăng vào đó. Hãy dùng bảng định tuyến hoặc cấu hình allowlist do quản trị viên kiểm soát.

Ví dụ cấu hình:

```yaml
slack:
  workspace-id: ${SLACK_TEAM_ID}
  routing:
    incident-critical: ${SLACK_INCIDENT_CRITICAL_CHANNEL_ID}
    security-alert: ${SLACK_SECURITY_CHANNEL_ID}
    support-escalation: ${SLACK_SUPPORT_PRIVATE_CHANNEL_ID}
```

Ứng dụng cần kiểm tra các điều kiện trước khi gửi:

1. `workspace-id` khớp installation đang dùng.
2. Channel ID thuộc danh sách đích đã được phê duyệt cho môi trường.
3. Bot là thành viên của private channel tương ứng.
4. Bot token có scope gửi cần thiết và còn hiệu lực.
5. Loại thông báo được phép đi vào channel đó; ví dụ dữ liệu bảo mật không được định tuyến sang channel hỗ trợ thông thường.
6. Nội dung đã được lọc để không chứa token, mật khẩu, dữ liệu cá nhân hoặc chi tiết khách hàng vượt quá nhu cầu.

Không nên tự động thử gửi cùng một thông báo lần lượt vào nhiều private channel khi đích ban đầu từ chối. Hành vi fallback như vậy có thể làm lộ thông tin sang nhóm không được phép. Nếu channel đích không khả dụng, ghi nhận lỗi và chuyển tới quy trình vận hành đã được phê duyệt.

## 8. Kiểm tra membership và trạng thái quyền

Membership có thể thay đổi sau khi cấu hình ban đầu: bot bị xóa khỏi channel, channel bị archive, app bị gỡ khỏi workspace hoặc quyền bị thay đổi. Vì vậy, không nên chỉ kiểm tra một lần lúc triển khai rồi giả định quyền truy cập tồn tại mãi mãi.

Một số cách kiểm tra phù hợp:

- Khi onboarding, yêu cầu người quản lý channel xác nhận bot đã xuất hiện trong danh sách thành viên của đúng private channel.
- Lưu channel ID, workspace/team ID và app ID đã được phê duyệt trong cấu hình quản trị.
- Nếu token có scope đọc phù hợp, dùng method thông tin conversation để xác minh channel mà app có thể truy cập và kiểm tra metadata membership khi API trả trường đó.
- Thực hiện smoke test có kiểm soát đến channel kiểm thử riêng tư.
- Theo dõi lỗi gửi như `not_in_channel`, `channel_not_found`, `missing_scope` và `restricted_action`; phân loại lỗi cấu hình và quyền để yêu cầu xử lý đúng người.
- Khi phát hiện bot đã bị loại khỏi channel, dừng retry gửi và yêu cầu channel owner/admin khôi phục membership.

Không nên chạy health check bằng cách gửi tin nhắn liên tục vào channel production. Có thể kiểm tra cấu hình và trạng thái credential riêng, sau đó dùng một phép thử ít tần suất hoặc channel kiểm thử được phê duyệt.

## 9. Ví dụ thiết kế service gửi trong Spring

Tách việc chọn đích khỏi việc gọi Slack API giúp kiểm soát quyền truy cập. Router chỉ trả về channel ID đã được allowlist; sender thực hiện lời gọi và phân loại lỗi.

```java
public record SlackDestination(
        String workspaceId,
        String channelId,
        String environment) {}

public interface SlackDestinationResolver {
    SlackDestination resolve(String notificationType);
}

@Service
public class SlackPrivateChannelSender {
    private final MethodsClient methods;
    private final SlackDestinationResolver destinations;

    public SlackPrivateChannelSender(
            MethodsClient methods,
            SlackDestinationResolver destinations) {
        this.methods = methods;
        this.destinations = destinations;
    }

    public void send(String notificationType, String message)
            throws SlackApiException, IOException {
        SlackDestination destination = destinations.resolve(notificationType);

        ChatPostMessageResponse response = methods.chatPostMessage(req -> req
            .channel(destination.channelId())
            .text("[" + destination.environment() + "] " + message));

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack delivery failed: " + response.getError());
        }
    }
}
```

Đây là ví dụ cấu trúc, cần bổ sung cách khởi tạo `MethodsClient`, validation workspace/install và xử lý lỗi theo ứng dụng thực tế. Trong triển khai production, không đưa message nhạy cảm vào exception; nên dùng mã lỗi đã chuẩn hóa, correlation ID và log đã redact. Với `not_in_channel`, đánh dấu lỗi cấu hình membership và chuyển cho người quản lý channel thay vì retry tự động.

Nếu hệ thống phục vụ nhiều workspace, `MethodsClient` và token cần được chọn theo installation đích. Không dùng một bot token toàn cục cho mọi workspace. Nếu chỉ phục vụ một workspace trong một môi trường, vẫn cần xác nhận `workspace-id` cấu hình khớp token và channel ID.

## 10. Tình huống thực tế và cách xử lý

### Bot gửi được vào public channel nhưng thất bại ở private channel

Token có `chat:write`, request dùng đúng channel ID, nhưng API trả `not_in_channel`. Điều này thường cho thấy bot chưa là thành viên private channel. Yêu cầu một thành viên có quyền mời bot vào channel, kiểm tra lại danh sách thành viên rồi thử một lần gửi có kiểm soát. Không thêm `chat:write.public` để xử lý lỗi membership private.

### Channel owner đổi tên private channel

Tên channel hiển thị thay đổi nhưng channel ID vẫn là định danh được dùng trong cấu hình. Ứng dụng tiếp tục định tuyến theo ID; dashboard quản trị có thể cập nhật tên hiển thị để dễ đọc. Nếu channel bị xóa và tạo lại, channel mới có ID khác và cần quy trình cập nhật allowlist.

### Bot bị xóa khỏi channel sau khi triển khai

Thông báo bắt đầu lỗi dù token chưa hết hạn. Kiểm tra membership, app installation và mã lỗi API. Khi xác nhận bot đã bị xóa, dừng retry, phát cảnh báo cấu hình cho đội sở hữu channel và chỉ mở gửi lại sau khi membership được khôi phục.

### App có quyền đọc nhưng không nên đọc mọi nội dung

Một nhóm chỉ muốn bot gửi cảnh báo vào private channel. Không cần đăng ký `message.groups` hoặc cấp `groups:history` nếu không có nhu cầu đọc tin nhắn. Quyền tối thiểu giúp giảm dữ liệu ứng dụng có thể truy cập và giới hạn hậu quả nếu credential bị lộ.

### Thông báo nhạy cảm bị định tuyến sai

Nếu resolver chọn channel từ dữ liệu do người gọi truyền vào, người gọi có thể vô tình hoặc cố ý chọn channel không phù hợp. Chỉ cho phép các notification type đã biết ánh xạ tới channel ID cố định hoặc allowlist. Nếu không có mapping, từ chối gửi và ghi nhận lỗi định tuyến; không fallback sang channel rộng hơn.

## 11. Checklist trước khi gửi vào private channel

- [ ] Slack app đã được cài vào đúng workspace.
- [ ] Bot user của app đã được thêm vào private channel đích.
- [ ] Channel owner/admin đã xác nhận quyền truy cập nếu workspace có chính sách hạn chế app.
- [ ] Bot token thuộc đúng installation và có scope `chat:write`.
- [ ] Channel ID và workspace/team ID được cấu hình rõ ràng.
- [ ] Đích nằm trong allowlist theo môi trường và loại thông báo.
- [ ] Không dựa vào `chat:write.public` để truy cập private channel.
- [ ] Nếu dùng Incoming Webhook, webhook được cấu hình cho đúng channel và URL được bảo vệ như credential.
- [ ] Nếu nhận event, app có membership, scope và event subscription cần thiết.
- [ ] Lỗi `not_in_channel`, `channel_not_found`, `missing_scope` và `restricted_action` được phân loại đúng.
- [ ] Không retry vô hạn hoặc fallback sang channel khác khi lỗi quyền truy cập.
- [ ] Smoke test xác nhận thông báo đến đúng private channel và đúng bot.

## 12. Nguyên tắc cần ghi nhớ

Private channel bảo vệ nội dung bằng membership. Cài app vào workspace chỉ cấp installation và quyền ở cấp ứng dụng; nó không tự thêm bot vào mọi private channel. Muốn gửi tin nhắn bằng Web API, bot phải có quyền gửi và là thành viên của channel đích. Muốn nhận nội dung event, app cũng cần membership, scope và đăng ký event phù hợp.

Trong ứng dụng Java/Spring, hãy định tuyến bằng channel ID đã được allowlist, gắn channel với workspace/install đúng, quản lý token theo secret store và xử lý lỗi membership như lỗi cấu hình cần con người khắc phục. Những bước này giúp thông báo riêng tư đến đúng nhóm có quyền xem, đồng thời tránh việc retry hoặc fallback làm lộ nội dung sang channel không được phép.
