# Dùng ID ổn định thay vì phụ thuộc tên channel hoặc tên hiển thị

Khi định tuyến thông báo Slack, ứng dụng nên lưu và gửi bằng ID của conversation thay vì dựa vào tên channel như `#support-alerts` hoặc tên hiển thị của người nhận. Tên giúp con người nhận biết channel, nhưng có thể được đổi, trùng giữa các workspace hoặc thay đổi theo hồ sơ người dùng. ID là định danh mà Slack Web API dùng để xác định đúng conversation hoặc user trong phạm vi workspace.

Trong hệ thống Java/Spring, hãy tách ba khái niệm: khóa người nhận logic do ứng dụng quản lý, ID Slack dùng khi gọi API và tên hiển thị chỉ để hỗ trợ vận hành. Nhờ đó, khi channel đổi tên hoặc nhóm trực thay đổi channel, đội phát triển có thể cập nhật mapping mà không sửa logic nghiệp vụ.

```mermaid
flowchart TD
    A[Su kien nghiep vu] --> B[recipientKey: support-on-call]
    B --> C[Recipient registry]
    C --> D[workspaceKey + channelId]
    D --> E[Kiem tra allowlist va trang thai]
    E --> F[Slack Web API: chat.postMessage]
    F --> G[Slack conversation]
    G --> H[Luu channel va message ts]
```

## 1. Vì sao tên channel không phải định danh tốt?

Tên channel được thiết kế để thành viên workspace dễ đọc và tìm kiếm. Người quản trị có thể đổi `#support-alerts` thành `#support-on-call` khi tổ chức thay đổi cách trực. Nếu mã nguồn hoặc cơ sở dữ liệu chỉ lưu tên, một lần đổi tên có thể làm hỏng định tuyến hoặc khiến ứng dụng gửi sai nơi.

Tên cũng không đủ để phân biệt workspace. Một tổ chức có thể có channel `#alerts` trong development, staging và production. Tên giống nhau không có nghĩa chúng là cùng một conversation. Ngoài ra, tên hiển thị của người dùng có thể thay đổi, được đặt giống nhau hoặc khác nhau theo cách viết hoa, dấu cách và ký tự Unicode.

| Giá trị | Dùng cho | Có nên làm khóa định tuyến? |
|---|---|---|
| Tên channel như `support-alerts` | Hiển thị và tìm kiếm cho con người | Không |
| Channel ID như `C0123456789` | Xác định conversation trong Slack API | Có, trong phạm vi workspace tương ứng |
| Tên hiển thị của bot/người dùng | Giao diện và log dễ đọc | Không |
| User ID như `U0123456789` | Xác định user khi cần mention hoặc tra cứu | Có, trong phạm vi workspace/org phù hợp |
| Recipient key như `support-on-call` | Quy tắc nghiệp vụ của ứng dụng | Có, làm khóa logic để tra mapping |

Slack channel ID thường có dạng chuỗi như `C...` hoặc `G...`, nhưng ứng dụng không nên phụ thuộc vào tiền tố hay tự phân tích cấu trúc ID. Hãy xem ID là chuỗi opaque do Slack cấp và lưu nguyên vẹn.

## 2. Tách recipient key khỏi Slack channel ID

Không nên để event nghiệp vụ chứa channel ID hoặc tên channel. Event chỉ cần nói thông báo thuộc nhóm người nhận logic nào. Ví dụ, `PaymentFailed` có thể yêu cầu gửi tới `payments-on-call`; router sẽ tra registry để tìm workspace và channel ID tương ứng.

Ví dụ event và command:

```java
public record PaymentFailed(
    String eventId,
    String paymentId,
    String orderId,
    String severity
) {}

public record NotificationCommand(
    String eventId,
    String recipientKey,
    String text,
    String threadTs
) {}
```

`recipientKey` thuộc miền nghiệp vụ của ứng dụng, ví dụ `support-on-call`, `payments-on-call` hoặc `engineering-digest`. Khóa này nên ổn định theo mục đích nhận thông báo, không gắn với tên channel hiện tại. Khi nhóm hỗ trợ chuyển từ channel A sang channel B, chỉ cần thay mapping của `support-on-call`.

Một mô hình tham chiếu người nhận có thể chứa:

```java
public record SlackRecipient(
    String workspaceKey,
    String channelId,
    String displayName,
    boolean active
) {}
```

`workspaceKey` là khóa nội bộ chọn cấu hình workspace và token tương ứng. `channelId` là định danh dùng trong API. `displayName` chỉ phục vụ màn hình quản trị hoặc log đã kiểm soát; không dùng nó để gửi. `active` cho phép tạm dừng một đích nhận mà không xóa lịch sử cấu hình.

## 3. Lưu mapping theo workspace và channel ID

Với một workspace và vài channel cố định, mapping có thể nằm trong cấu hình Spring. Với nhiều workspace, tenant hoặc channel thay đổi thường xuyên, có thể lưu mapping trong cơ sở dữ liệu và quản lý bằng màn hình quản trị hoặc quy trình cấu hình có kiểm soát.

Ví dụ `application.yml`:

```yaml
app:
  slack:
    workspace-key: production
    recipients:
      support-on-call:
        channel-id: ${SLACK_CHANNEL_SUPPORT_ON_CALL}
        display-name: support-alerts
        active: true
      payments-on-call:
        channel-id: ${SLACK_CHANNEL_PAYMENTS_ON_CALL}
        display-name: payments-alerts
        active: true
```

Các biến môi trường phải chứa channel ID thực được lấy từ workspace đích. `display-name` chỉ là nhãn mô tả cho người vận hành; đổi nhãn này không được làm thay đổi đích gửi. Không đặt tên channel làm giá trị thay thế cho `channel-id`.

Nếu ứng dụng phục vụ nhiều workspace, không nên dùng một map toàn cục chỉ theo recipient key nếu cùng một khóa có thể ánh xạ tới channel khác nhau theo tenant. Có thể dùng khóa kép `(workspaceKey, recipientKey)` hoặc một bảng quan hệ có cả hai trường. Mỗi workspace phải gắn với token được cấp trong chính workspace đó.

Ví dụ bảng dữ liệu:

| Cột | Mục đích |
|---|---|
| `workspace_key` | Chọn workspace và bộ secret |
| `recipient_key` | Khóa logic do ứng dụng quản lý |
| `channel_id` | Conversation ID dùng trong Slack API |
| `display_name` | Tên channel gần nhất để hiển thị |
| `active` | Cho phép hoặc tạm dừng định tuyến |
| `verified_at` | Thời điểm mapping được xác minh gần nhất |
| `updated_at` | Thời điểm thay đổi cấu hình |

Nên đặt unique constraint trên `(workspace_key, recipient_key)` để một recipient key trong một workspace chỉ có một mapping đang hiệu lực, trừ khi nghiệp vụ cho phép gửi tới nhiều đích. Nếu một loại thông báo cần gửi tới nhiều channel, biểu diễn quan hệ một-nhiều một cách tường minh và kiểm thử thứ tự, lỗi từng đích cũng như chính sách retry.

## 4. Lấy và xác minh channel ID

Channel ID có thể được lấy trong giao diện Slack từ chi tiết channel hoặc URL của conversation, hoặc qua Slack Web API với token có scope đọc phù hợp. Khi onboarding một đích nhận, quy trình nên:

1. Xác định workspace cần gửi và xác minh token thuộc workspace đó.
2. Chọn channel bằng giao diện hoặc danh sách channel được phép.
3. Lấy channel ID và lưu nguyên vẹn vào cấu hình.
4. Dùng `conversations.info` để kiểm tra ID nếu ứng dụng có scope đọc cần thiết.
5. Xác nhận bot đã tham gia channel khi luồng gửi yêu cầu membership.
6. Gửi một thông điệp thử nghiệm bằng cấu hình thực tế và xác nhận response.

`conversations.list` có thể dùng trong công cụ onboarding hoặc tác vụ đồng bộ danh mục channel. API này có pagination và yêu cầu scope đọc phù hợp với loại conversation. Không nên gọi nó trên mỗi lần gửi thông báo. Sau khi đã chọn channel, lưu ID vào registry và dùng trực tiếp trong luồng gửi.

Ví dụ kiểm tra một channel bằng Slack Java SDK:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.conversations.ConversationsInfoResponse;

public class SlackChannelLookup {
    private final MethodsClient methods;

    public SlackChannelLookup(MethodsClient methods) {
        this.methods = methods;
    }

    public ChannelCheck check(String channelId) throws Exception {
        ConversationsInfoResponse response = methods.conversationsInfo(request ->
            request.channel(channelId)
        );

        if (!response.isOk()) {
            return new ChannelCheck(false, null, response.getError());
        }

        var channel = response.getChannel();
        return new ChannelCheck(
            true,
            new ChannelDetails(channel.getId(), channel.getName(), channel.isMember()),
            null
        );
    }

    public record ChannelDetails(String id, String name, Boolean isMember) {}
    public record ChannelCheck(boolean success, ChannelDetails channel, String error) {}
}
```

Đây là ví dụ minh họa; hãy đối chiếu kiểu response và getter với phiên bản Slack Java SDK đang dùng. Với channel công khai và riêng tư, scope đọc conversation cần thiết có thể khác nhau. Nếu chỉ cần gửi thông báo và channel ID đã được quản lý, không cần cấp thêm scope đọc cho service chỉ để tra cứu tên trước mỗi lần gửi.

Kết quả `channel_not_found` không nhất thiết có nghĩa channel đã bị xóa. ID có thể thuộc workspace khác, bot có thể không có quyền xem channel riêng tư hoặc cấu hình có thể sai. Hãy kiểm tra workspace, token và quyền truy cập trước khi sửa mapping.

## 5. Gửi bằng ID qua Slack Web API

Method `chat.postMessage` nhận conversation ID trong trường `channel`. Với Slack Java SDK, router có thể tra recipient key rồi chuyển channel ID cho sender:

```java
public interface RecipientRegistry {
    SlackRecipient find(String workspaceKey, String recipientKey);
}

public class SlackNotificationSender {
    private final MethodsClient methods;
    private final RecipientRegistry recipients;
    private final String workspaceKey;

    public SlackNotificationSender(
        MethodsClient methods,
        RecipientRegistry recipients,
        String workspaceKey
    ) {
        this.methods = methods;
        this.recipients = recipients;
        this.workspaceKey = workspaceKey;
    }

    public SendResult send(NotificationCommand command) throws Exception {
        SlackRecipient recipient = recipients.find(
            workspaceKey,
            command.recipientKey()
        );

        if (recipient == null || !recipient.active()) {
            return SendResult.failure("recipient_unavailable");
        }

        var response = methods.chatPostMessage(request -> {
            request.channel(recipient.channelId()).text(command.text());
            if (command.threadTs() != null && !command.threadTs().isBlank()) {
                request.threadTs(command.threadTs());
            }
            return request;
        });

        if (!response.isOk()) {
            return SendResult.failure(response.getError());
        }

        return SendResult.success(response.getChannel(), response.getTs());
    }
}
```

Trong ví dụ này, sender không cần biết tên channel. Tên chỉ xuất hiện ở lớp quản trị hoặc giao diện cấu hình. `MethodsClient` phải được tạo bằng token của đúng workspace đã chọn; không dùng channel ID của workspace A cùng token của workspace B.

Mô hình `SendResult` có thể lưu channel và timestamp Slack trả về:

```java
public record SendResult(
    boolean success,
    String channelId,
    String messageTs,
    String errorCode
) {
    public static SendResult success(String channelId, String messageTs) {
        return new SendResult(true, channelId, messageTs, null);
    }

    public static SendResult failure(String errorCode) {
        return new SendResult(false, null, null, errorCode);
    }
}
```

Chỉ đánh dấu gửi thành công khi response API có `ok: true`. Lưu channel ID và `ts` từ response, vì Slack có thể trả về channel ID thực tế đã xử lý và timestamp của thông điệp. Không dùng tên hiển thị để suy ra timestamp hoặc ghép ID từ các chuỗi khác.

## 6. Dùng ID người dùng thay cho tên hiển thị

Định tuyến có thể cần nhắc một cá nhân hoặc một nhóm trực trong nội dung. Khi đó, nên dùng Slack user ID hoặc group ID tương ứng thay cho tên hiển thị, email hoặc chuỗi `@username` tự đoán. Tên hiển thị có thể trùng hoặc thay đổi; ID giúp Slack xác định đúng đối tượng.

Trong Slack `mrkdwn`, mention một user có dạng `<@U0123456789>`. Hãy tạo cú pháp này từ user ID đã được xác minh và cho phép trong registry. Không nối chuỗi do người dùng nhập trực tiếp vào cú pháp mention, vì nội dung có thể kích hoạt mention ngoài ý muốn hoặc nhắc nhầm người.

Nếu cần tìm user ID, dùng công cụ quản trị hoặc Slack Web API với scope phù hợp, sau đó lưu ID cùng workspace/org context theo mô hình dữ liệu của ứng dụng. Khi người dùng rời tổ chức hoặc bị vô hiệu hóa, mapping người nhận cần được cập nhật; một ID ổn định không có nghĩa tài khoản luôn còn hoạt động hoặc có thể nhận thông báo.

Tương tự channel, giữ tên hiển thị như dữ liệu cache để người vận hành đọc được. Nếu tên thay đổi, cập nhật nhãn hiển thị mà không thay khóa ID. Không dùng email làm định danh gửi Slack vì email có thể thay đổi và có thể không được API trả về nếu thiếu scope hoặc chính sách quyền riêng tư.

## 7. Kết hợp channel ID với thread timestamp

Khi gửi một thông điệp gốc, Slack trả về `ts`. Để gửi cập nhật vào thread, dùng `thread_ts` bằng timestamp của thông điệp cha. Timestamp chỉ có ý nghĩa trong conversation tương ứng, vì vậy phải lưu cặp channel ID và thread timestamp.

Ví dụ bản ghi liên kết:

| Trường | Ví dụ | Ý nghĩa |
|---|---|---|
| `workspace_key` | `production` | Workspace đã gửi thông báo |
| `channel_id` | `C0123456789` | Conversation chứa thread |
| `root_message_ts` | `1712345678.000100` | Timestamp của thông điệp gốc |
| `business_key` | `INC-1042` | Incident được theo dõi |

Không lưu `thread_ts` một mình rồi giả định có thể dùng ở bất kỳ channel nào. Khi một incident được thông báo tới nhiều channel, mỗi đích có thể có một thông điệp gốc và timestamp riêng.

## 8. Quản lý đổi tên và thay đổi channel

Khi channel được đổi tên, channel ID thường vẫn là định danh conversation để API sử dụng. Vì vậy, thông báo tiếp tục đến đúng channel nếu mapping ID còn hợp lệ. Có thể cập nhật `displayName` để giao diện quản trị hiển thị tên mới. Không cần sửa recipient key hoặc event nghiệp vụ chỉ vì channel được đổi tên.

Khi tổ chức chuyển thông báo sang một channel khác, đây là thay đổi đích nhận thực sự. Hãy cập nhật mapping từ recipient key sang channel ID mới qua quy trình có kiểm soát. Nên lưu lịch sử thay đổi gồm người thực hiện, thời điểm, giá trị cũ/mới và lý do để có thể kiểm tra khi thông báo đi sai nơi.

Nếu channel bị archive, bot bị xóa khỏi channel hoặc app mất quyền, mapping có thể còn trong cấu hình nhưng gửi sẽ thất bại. Đánh dấu recipient là inactive hoặc cập nhật sang đích mới sau khi owner xác nhận. Không tự động tìm channel có tên gần giống rồi chuyển thông báo sang đó; cách làm này có thể gửi dữ liệu vào một nhóm không được phép.

Channel ID cần được xem trong phạm vi workspace. Khi di chuyển app sang workspace khác, không giả định ID cũ dùng được ở workspace mới. Hãy tạo hoặc chọn channel ở workspace đích, lấy ID mới, xác minh membership và cập nhật mapping. Giữ lại `workspaceKey` trong registry để tránh trộn ID giữa các môi trường.

## 9. Không tin channel ID do client bên ngoài cung cấp

Nếu ứng dụng có REST endpoint cho phép một hệ thống khác yêu cầu gửi Slack, không nên chấp nhận `channelId` bất kỳ từ request rồi chuyển thẳng tới `chat.postMessage`. Một client bị lỗi hoặc bị xâm nhập có thể gửi thông báo vào channel ngoài phạm vi được phép.

Thay vào đó, API nội bộ nhận một loại thông báo hoặc recipient key được cho phép. Backend kiểm tra quyền gọi, xác định workspace và tra channel ID trong registry. Nếu nghiệp vụ thật sự cần chọn trong nhiều channel, hãy dùng danh sách recipient key đã được cấp quyền cho caller đó.

Ví dụ request nội bộ:

```json
{
  "eventId": "evt-2026-00142",
  "recipientKey": "support-on-call",
  "message": "Ticket SUP-8821 cần được ưu tiên xử lý."
}
```

Backend tra recipient key và không cần client biết channel ID. Cách này cũng cho phép đổi channel mà không phải cập nhật mọi hệ thống gọi API.

## 10. Đồng bộ danh mục channel và xử lý lỗi

Nếu registry được cập nhật thủ công, cần có bước xác minh khi thay đổi mapping. Nếu registry được đồng bộ tự động, hãy dùng Slack API có pagination, scope đọc phù hợp và giới hạn tần suất. Lưu ID là khóa chính; tên, loại channel và trạng thái membership là metadata có thể cập nhật.

Các lỗi thường gặp khi định tuyến:

| Lỗi hoặc tình huống | Nguyên nhân có thể | Hành động |
|---|---|---|
| `channel_not_found` | Sai ID, sai workspace, channel riêng tư không thể truy cập hoặc channel đã bị archive | Xác minh workspace, ID và quyền với channel owner |
| `not_in_channel` | Bot chưa tham gia channel | Mời bot vào channel và thử lại có kiểm soát |
| `missing_scope` | Token thiếu scope | Cập nhật OAuth scope và cài lại app khi cần |
| `invalid_auth` | Token sai hoặc không còn hiệu lực | Kiểm tra secret và workspace của token |
| Recipient key không có mapping | Cấu hình chưa được đăng ký | Đánh dấu lỗi cấu hình; không fallback sang channel tùy ý |
| Mapping trỏ tới channel cũ | Channel đã được thay thế | Owner xác nhận channel mới và cập nhật mapping |

Không retry vô hạn các lỗi cấu hình hoặc quyền. Với HTTP 429, tôn trọng `Retry-After`; với lỗi mạng tạm thời, dùng retry có giới hạn và backoff. Khi timeout làm kết quả gửi chưa rõ, áp dụng cơ chế deduplication theo event ID và đối soát để hạn chế thông điệp trùng.

Incoming Webhook là trường hợp khác: webhook URL được tạo cho một đích channel đã cấu hình. Không thể xem tên channel hoặc một trường `channel` tùy ý trong payload là cơ chế định tuyến tổng quát. Nếu ứng dụng cần chọn đích động theo recipient key và channel ID, dùng Slack Web API với bot token.

## 11. Kiểm thử định tuyến bằng ID ổn định

Kiểm thử nên xác nhận router không phụ thuộc tên channel và không tự chọn đích khi mapping thiếu.

**Unit test cho registry:** cùng một recipient key trả về channel ID đã cấu hình; thay đổi display name không làm thay đổi channel ID; mapping inactive hoặc không tồn tại bị từ chối.

**Unit test cho sender:** mock `MethodsClient` và xác nhận request truyền đúng channel ID, nội dung và `thread_ts`; không có request nào dùng display name làm trường `channel`.

**Test đổi tên channel:** cập nhật metadata tên hiển thị nhưng giữ channel ID; thông báo tiếp theo vẫn gửi tới cùng conversation.

**Test chuyển channel:** cập nhật mapping sang ID mới đã được xác minh; event nghiệp vụ vẫn giữ recipient key cũ và sender sử dụng ID mới.

**Test nhiều workspace:** cùng recipient key ở hai workspace có thể trỏ tới hai channel ID khác nhau; sender luôn dùng token đúng workspace.

**Test quyền:** mô phỏng `channel_not_found`, `not_in_channel`, `missing_scope` và `invalid_auth`; xác nhận lỗi được phân loại, không retry vô hạn và không fallback sang channel khác.

Một số trường hợp có thể đưa vào bảng kiểm thử:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Channel đổi tên, ID giữ nguyên | Thông báo vẫn đến đúng conversation |
| Hai workspace có channel cùng tên | Mỗi workspace dùng ID và token riêng |
| Recipient key chưa cấu hình | Trả lỗi, không gửi tới channel mặc định |
| Mapping chuyển sang ID mới | Thông báo dùng ID mới sau khi xác minh |
| Thread timestamp thuộc channel khác | Từ chối hoặc ghi nhận lỗi; không gửi nhầm thread |
| Client gửi channel ID ngoài allowlist | Backend không chấp nhận ID đó |

## 12. Ví dụ hoàn chỉnh: định tuyến cảnh báo hỗ trợ

Giả sử ứng dụng nhận `SupportTicketEscalated` và cần gửi tới nhóm trực hỗ trợ. Handler tạo `NotificationCommand` với `recipientKey = support-on-call`. Registry tra mapping `(production, support-on-call)` và trả về channel ID đã được xác minh. Sender dùng `MethodsClient` khởi tạo từ bot token của workspace production để gọi `chat.postMessage` với ID đó.

Nếu channel được đổi tên từ `#support-alerts` sang `#support-on-call`, Slack vẫn nhận request theo channel ID cũ; nhóm quản trị chỉ cập nhật tên hiển thị trong registry. Nếu nhóm trực chuyển sang channel mới, owner xác nhận channel mới, mời bot vào, lấy channel ID và cập nhật mapping. Mã nghiệp vụ vẫn phát cùng recipient key.

Khi Slack trả `ok: true`, ứng dụng lưu `channel` và `ts` cùng event ID. Nếu cần đăng cập nhật trong thread, lưu cả channel ID và timestamp gốc. Nếu nhận `not_in_channel`, yêu cầu channel owner thêm bot; nếu nhận `channel_not_found`, kiểm tra workspace, ID và trạng thái channel. Những lỗi này cần được xử lý như vấn đề cấu hình hoặc quyền, không tự chuyển cảnh báo sang một channel có tên tương tự.

Với thiết kế này, tên channel chỉ hỗ trợ con người đọc và quản trị. Recipient key giữ ổn định quy tắc nghiệp vụ, còn workspace và channel ID xác định chính xác nơi Slack nhận thông báo. Điều đó giúp việc đổi tên, chuyển nhóm trực và vận hành nhiều môi trường được kiểm soát mà không buộc mã nghiệp vụ phụ thuộc vào cấu trúc hiển thị của Slack.
