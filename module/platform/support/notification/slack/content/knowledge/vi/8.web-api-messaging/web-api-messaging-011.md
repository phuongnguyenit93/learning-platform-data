# Message metadata, liên kết nghiệp vụ và phạm vi dữ liệu thành viên workspace có thể đọc

Một thông báo Slack có thể cần mang theo dữ liệu để ứng dụng khác hiểu và xử lý mà không phải phân tích nội dung văn bản. Ví dụ, khi hệ thống hỗ trợ tạo ticket, ứng dụng có thể đăng một message dễ đọc cho nhân viên và đính kèm metadata gồm mã ticket, mức ưu tiên, người phụ trách cùng liên kết về hệ thống quản lý ticket. Slack và các ứng dụng được phép có thể dùng dữ liệu có cấu trúc này để tạo Activity feed, định tuyến công việc hoặc phản hồi qua Events API.

Bài học này thuộc chương **Web API gửi tin** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là thiết kế message metadata, liên kết message với dữ liệu nghiệp vụ và xác định đúng scope khi ứng dụng cần đọc dữ liệu thành viên workspace.

Sau bài học, bạn có thể:

- Phân biệt nội dung message hiển thị với metadata dành cho ứng dụng.
- Thiết kế `event_type` và `event_payload` ổn định để liên kết message với ticket, sự cố hoặc tác vụ.
- Dùng `source.ref_id` và `source.ref_url` để tham chiếu bản ghi trong hệ thống nghiệp vụ.
- Gửi metadata bằng `chat.postMessage`, đọc metadata qua Web API hoặc nhận sự kiện metadata qua Events API.
- Phân biệt scope đọc metadata với scope đọc hồ sơ, email và dữ liệu profile của thành viên.
- Giới hạn dữ liệu cá nhân trong metadata và cấp quyền theo nguyên tắc tối thiểu.

## 1. Metadata bổ sung ngữ cảnh cho message

Message là phần con người đọc trong channel hoặc DM. Metadata là dữ liệu có cấu trúc đi kèm message để Slack và các ứng dụng hiểu sự kiện nghiệp vụ phía sau message đó. Slack định nghĩa metadata với hai trường chính:

- `event_type`: tên loại sự kiện, ví dụ `ticket_created`, `incident_updated` hoặc `notification`.
- `event_payload`: object JSON chứa dữ liệu liên quan đến sự kiện, ví dụ mã ticket, mức ưu tiên, người phụ trách hoặc trạng thái.

Ví dụ, nội dung hiển thị có thể là “Ticket SUP-2041 vừa được tạo, mức ưu tiên cao”. Metadata có thể chứa `event_type: ticket_created`, `ticket_id: SUP-2041`, `priority: high` và Slack user ID của người phụ trách. Một ứng dụng điều phối có thể đọc payload để gửi DM cho đúng người hoặc cập nhật dashboard mà không phải phân tích câu văn.

Hãy phân biệt rõ hai phần:

| Thành phần | Mục đích | Người sử dụng chính |
|---|---|---|
| `text` và `blocks` | Trình bày thông tin, hướng dẫn và hành động cho người đọc | Thành viên Slack |
| `metadata.event_type` | Phân loại loại sự kiện | Slack và ứng dụng tích hợp |
| `metadata.event_payload` | Mang dữ liệu nghiệp vụ có cấu trúc | Ứng dụng tích hợp và quy trình tự động |

Metadata không thay thế `text` hoặc Block Kit. Một message có metadata nhưng nội dung hiển thị quá mơ hồ vẫn khó hiểu với con người. Ngược lại, một message đẹp bằng Block Kit nhưng không có metadata có thể buộc hệ thống khác phải đọc và phân tích văn bản để tìm mã ticket hoặc trạng thái.

Metadata không phải nơi lưu bí mật. Hãy xem dữ liệu đính kèm message là dữ liệu có thể được các ứng dụng có quyền truy cập conversation hoặc sự kiện tương ứng đọc. Không đưa bot token, mật khẩu, session cookie, thông tin xác thực, dữ liệu thanh toán hoặc nội dung cá nhân không cần thiết vào `event_payload`.

## 2. Thiết kế event type và payload

`event_type` nên mô tả loại sự kiện ổn định, không nên chứa giá trị riêng của từng bản ghi. Ví dụ:

- `ticket_created`: một ticket mới được tạo.
- `ticket_assigned`: người phụ trách ticket thay đổi.
- `incident_updated`: trạng thái sự cố thay đổi.
- `deployment_completed`: một lần triển khai hoàn tất.

Slack chấp nhận chữ cái, chữ số, dấu gạch dưới và dấu gạch nối trong `event_type`; không dùng dấu chấm hoặc dấu câu khác. Nếu `event_type` không hợp lệ, Slack có thể trả warning `invalid_metadata_schema` và bỏ qua metadata. Mã sự kiện cụ thể như `SUP-2041` nên nằm trong `event_payload`, không gắn vào tên event type.

Payload cần có cấu trúc nhất quán. Ví dụ cho một ticket:

```json
{
  "event_type": "ticket_created",
  "event_payload": {
    "schema_version": 1,
    "ticket_id": "SUP-2041",
    "priority": "high",
    "status": "open",
    "assignee_user_id": "U0123456789",
    "source": {
      "ref_id": "SUP-2041",
      "ref_url": "https://support.example.com/tickets/SUP-2041"
    }
  }
}
```

Các nguyên tắc thiết kế:

1. Dùng tên trường nhất quán giữa các message cùng loại.
2. Đưa mã bản ghi từ hệ thống nguồn vào `ref_id` hoặc trường ID nghiệp vụ ổn định.
3. Thêm `schema_version` khi payload có thể thay đổi theo thời gian.
4. Dùng Slack user ID khi cần tham chiếu thành viên; không dựa vào tên hiển thị vì tên có thể thay đổi.
5. Chỉ gửi trường mà ứng dụng nhận cần để xử lý; tránh sao chép toàn bộ bản ghi nghiệp vụ vào Slack.
6. Kiểm tra dữ liệu đầu vào và quyền của người nhận trước khi gửi.

Không đưa giá trị động vào `event_type`. Nếu cần phân biệt mức ưu tiên, loại ticket hoặc trạng thái, đặt chúng trong payload để hệ thống có thể lọc và kiểm tra bằng schema.

## 3. Liên kết message với bản ghi nghiệp vụ

Một message Slack thường chỉ là bản thông báo của một bản ghi tồn tại trong hệ thống khác. `source.ref_id` giúp xác định bản ghi nguồn; `source.ref_url` giúp người đọc hoặc ứng dụng mở đúng trang chi tiết.

Ví dụ, khi ticket `SUP-2041` được tạo, message có thể hiển thị:

```text
Ticket mới: SUP-2041
Mức ưu tiên: Cao
Trạng thái: Đang mở
Người phụ trách: @linh
Chi tiết: https://support.example.com/tickets/SUP-2041
```

Metadata của message giữ cùng tham chiếu:

```json
{
  "event_type": "notification",
  "event_payload": {
    "notification_type": "info",
    "title": "Ticket mới SUP-2041",
    "source": {
      "ref_id": "SUP-2041",
      "ref_url": "https://support.example.com/tickets/SUP-2041"
    },
    "urgency": "normal",
    "category": "alert"
  }
}
```

Slack có schema metadata chuẩn `notification` cho thông báo cần người dùng chú ý nhưng không yêu cầu quyết định. Metadata này có thể giúp Slack hiển thị thông tin trong Activity feed. Các trường thường dùng gồm `notification_type` (`info`, `warning`, `error`, `success`), `title`, `source.ref_id`, `source.ref_url`, `urgency`, `category`, `expires_at` và `context`. `title` có giới hạn độ dài; giữ tiêu đề ngắn, nêu hành động hoặc trạng thái cần biết. Với thông báo tùy chỉnh theo nghiệp vụ, có thể dùng event type riêng như `ticket_created`.

Liên kết `ref_url` nên trỏ tới trang chi tiết có xác thực của hệ thống nguồn. Người nhấn link vẫn phải đăng nhập và được hệ thống nghiệp vụ kiểm tra quyền. Không nhúng access token, mã phiên hoặc tham số bí mật vào URL. Nếu đường dẫn chứa thông tin định danh cá nhân, hãy cân nhắc dùng mã tham chiếu không nhạy cảm.

Metadata là dữ liệu tương quan, không phải bằng chứng người nhận được phép xem bản ghi nguồn. Ví dụ, payload có `assignee_user_id` chỉ nói rằng hệ thống nguồn gán công việc cho user đó; ứng dụng vẫn phải xác minh phân công hiện tại và quyền của người dùng trước khi gửi nội dung chi tiết qua DM.

## 4. Khai báo schema để kiểm tra payload

Ứng dụng có thể gửi metadata với event type tùy chỉnh mà không cần đăng ký trước tên event type. Nếu muốn Slack kiểm tra cấu trúc `event_payload`, có thể khai báo schema tương ứng trong phần `events` của app manifest.

Ví dụ rút gọn:

```yaml
settings:
  org_deploy_enabled: true

events:
  ticket_created:
    title: Ticket created
    type: object
    properties:
      schema_version:
        type: number
      ticket_id:
        type: string
      priority:
        type: string
      assignee_user_id:
        type: slack#/types/user_id
    required:
      - ticket_id
```

Đây là phần minh họa schema, không phải manifest hoàn chỉnh. Việc khai báo `events` trong manifest yêu cầu cấu hình triển khai toàn tổ chức theo yêu cầu của Slack. Nếu payload không khớp schema đã khai báo, Slack trả warning `invalid_metadata_schema` và bỏ qua metadata. Ứng dụng vẫn nên tự kiểm tra dữ liệu trước khi gọi API để lỗi được phát hiện ngay trong dịch vụ Java/Spring.

Khi thay đổi payload, giữ tương thích với các ứng dụng tiêu thụ cũ. Có thể thêm trường tùy chọn mà không phá hợp đồng hiện tại; nếu đổi ý nghĩa trường hoặc kiểu dữ liệu, tăng `schema_version` và cập nhật consumer theo lộ trình. Tránh đổi tên event type chỉ vì một ticket có trạng thái mới.

## 5. Gửi metadata bằng `chat.postMessage`

Metadata được gửi cùng message qua Web API `chat.postMessage`. Token cần scope `chat:write` và bot phải có quyền gửi vào conversation đích. Nội dung hiển thị vẫn nằm trong `text` hoặc `blocks`; metadata nằm trong trường `metadata`.

Ví dụ request JSON:

```json
{
  "channel": "C0123456789",
  "text": "Ticket SUP-2041 vừa được tạo với mức ưu tiên cao.",
  "metadata": {
    "event_type": "ticket_created",
    "event_payload": {
      "schema_version": 1,
      "ticket_id": "SUP-2041",
      "priority": "high",
      "status": "open",
      "assignee_user_id": "U0123456789",
      "source": {
        "ref_id": "SUP-2041",
        "ref_url": "https://support.example.com/tickets/SUP-2041"
      }
    }
  }
}
```

Ví dụ dưới đây dùng `RestClient` của Spring để thể hiện rõ JSON được gửi tới Web API. Token được nạp từ secret manager hoặc biến môi trường; không ghi token vào source code.

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
  destinations:
    support-alerts: ${SLACK_CHANNEL_SUPPORT_ALERTS}
```

```java
import java.util.Map;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class SlackMetadataPublisher {
    private final RestClient slack;

    public SlackMetadataPublisher(
            RestClient.Builder builder,
            @Value("${slack.bot-token}") String botToken) {
        this.slack = builder
                .baseUrl("https://slack.com/api")
                .defaultHeader(HttpHeaders.AUTHORIZATION, "Bearer " + botToken)
                .build();
    }

    public String publishTicket(
            String channelId,
            String ticketId,
            String priority,
            String assigneeUserId) {

        Map<String, Object> source = Map.of(
                "ref_id", ticketId,
                "ref_url", "https://support.example.com/tickets/" + ticketId);

        Map<String, Object> eventPayload = Map.of(
                "schema_version", 1,
                "ticket_id", ticketId,
                "priority", priority,
                "status", "open",
                "assignee_user_id", assigneeUserId,
                "source", source);

        Map<String, Object> metadata = Map.of(
                "event_type", "ticket_created",
                "event_payload", eventPayload);

        Map<String, Object> request = Map.of(
                "channel", channelId,
                "text", "Ticket " + ticketId + " vừa được tạo.",
                "metadata", metadata);

        SlackPostMessageResponse response = slack.post()
                .uri("/chat.postMessage")
                .contentType(MediaType.APPLICATION_JSON)
                .body(request)
                .retrieve()
                .body(SlackPostMessageResponse.class);

        if (response == null || !response.ok() || response.ts() == null) {
            String error = response == null ? "empty_response" : response.error();
            throw new IllegalStateException("Slack post failed: " + error);
        }

        return response.ts();
    }

    public record SlackPostMessageResponse(
            boolean ok,
            String error,
            String channel,
            String ts) {}
}
```

Ví dụ yêu cầu Spring Framework có `RestClient` (Spring Framework 6.1 trở lên). Nếu dự án đang dùng phiên bản cũ hơn, có thể dùng `WebClient` hoặc `RestTemplate` với cùng payload JSON. `channelId` phải là conversation ID đã được cấu hình và xác nhận; `assigneeUserId` phải đến từ dữ liệu phân công đáng tin cậy. Trong ứng dụng thực tế, cần kiểm tra định dạng `ticketId`, `priority` và user ID trước khi tạo payload.

Sau khi Slack trả `ok: true`, lưu `channel` và `ts` cùng mã ticket hoặc `event_id` nội bộ để đối soát message. Không cần lưu toàn bộ payload có dữ liệu thành viên nếu chỉ cần mã tham chiếu và trạng thái gửi.

## 6. Nhận metadata qua Events API

Ứng dụng có thể đăng ký các event để phản ứng khi metadata được tạo, cập nhật hoặc xóa. Các event liên quan gồm:

- `message_metadata_posted`: metadata được đăng lên message.
- `message_metadata_updated`: metadata của message được cập nhật.
- `message_metadata_deleted`: metadata của message bị xóa.

Để nhận các event này, bot cần scope `metadata.message:read`. Scope này cho phép đọc message metadata trong các channel mà bot đã được thêm vào. Nó không cấp quyền đọc toàn bộ hồ sơ thành viên, email hoặc lịch sử mọi conversation.

Ví dụ phần `event_subscriptions` trong app manifest:

```yaml
settings:
  event_subscriptions:
    request_url: https://api.example.com/slack/events
    bot_events:
      - message_metadata_posted
      - message_metadata_updated
      - message_metadata_deleted
    metadata_subscriptions:
      - app_id: A0123456789
        event_type: ticket_created
      - app_id: A0123456789
        event_type: incident_updated
```

Mỗi metadata subscription gắn với cặp `app_id` và `event_type`. Chỉ đăng ký những loại sự kiện mà ứng dụng thực sự xử lý. Slack hỗ trợ wildcard trong một số vị trí, nhưng không nên đăng ký mọi ứng dụng hoặc mọi event type nếu không có nhu cầu rõ ràng; phạm vi rộng làm tăng số dữ liệu ứng dụng phải tiếp nhận và kiểm soát.

Endpoint Events API phải xác minh request theo Signing Secret của Slack, xử lý retry và chống xử lý lặp bằng `event_id`. Không tin nội dung event chỉ vì request đến endpoint. Khi nhận `message_metadata_posted`, kiểm tra `team_id`, `api_app_id`, `event_type`, conversation ID và mã bản ghi trước khi kích hoạt hành động nghiệp vụ.

## 7. Đọc metadata bằng Web API

Nếu cần đọc lại metadata của các message trong một conversation, có thể gọi `conversations.history` với `include_all_metadata=true`. Response sẽ chứa trường `metadata` trong từng message có metadata.

Ví dụ request:

```http
GET https://slack.com/api/conversations.history?channel=C0123456789&include_all_metadata=true
Authorization: Bearer ${SLACK_BOT_TOKEN}
```

Thao tác này cần history scope phù hợp với loại conversation:

| Loại conversation | History scope |
|---|---|
| Public channel | `channels:history` |
| Private channel | `groups:history` |
| DM một-một | `im:history` |
| Group DM | `mpim:history` |

Bot token chỉ đọc được conversation mà bot là thành viên, với scope tương ứng. `metadata.message:read` được dùng cho metadata event triggers; không thay thế history scope khi ứng dụng gọi `conversations.history`. Ngược lại, history scope không tự cấp quyền đọc hồ sơ hoặc email thành viên.

Khi đọc lịch sử, sử dụng cursor để phân trang và giới hạn khoảng thời gian hoặc số message cần lấy. Không quét toàn bộ lịch sử workspace chỉ để tìm một ticket nếu ứng dụng đã lưu `channel` và `ts` của message gốc. Dùng mã tham chiếu nội bộ để định vị dữ liệu hiệu quả hơn và giảm lượng message được xử lý.

## 8. Scope quyết định dữ liệu thành viên workspace có thể đọc

Metadata có thể chứa Slack user ID để liên kết một sự kiện với người phụ trách, nhưng điều đó không tự cấp quyền đọc hồ sơ người đó. Mỗi loại dữ liệu thành viên được kiểm soát bởi scope riêng.

| Scope | Dữ liệu hoặc thao tác | API thường liên quan |
|---|---|---|
| `users:read` | Xem thành viên và các trường hồ sơ cơ bản được API trả về | `users.info`, `users.list`, `users.getPresence`, `bots.info` |
| `users:read.email` | Truy cập địa chỉ email và tra cứu người dùng bằng email | `users.lookupByEmail`; kết hợp `users:read` khi cần trường email từ `users.info` hoặc `users.list` |
| `users.profile:read` | Đọc profile chi tiết, custom profile fields và trạng thái tùy chỉnh | `users.profile.get`, `team.profile.get` |
| `metadata.message:read` | Nhận các sự kiện metadata của message trong channel bot đã tham gia | `message_metadata_posted`, `message_metadata_updated`, `message_metadata_deleted` |
| `channels:history`, `groups:history`, `im:history`, `mpim:history` | Đọc lịch sử message của loại conversation tương ứng | `conversations.history` |

Một số điểm cần nhớ khi cấp scope:

- `users.lookupByEmail` yêu cầu `users:read.email`. Phương thức này trả về hồ sơ người dùng khớp email và user ID.
- `users.lookupByEmail` không hỗ trợ custom bot users; nếu ứng dụng dùng loại bot này, cần một nguồn ánh xạ user ID khác đã được quản lý.
- `users.info` và `users.list` dùng `users:read`. Nếu cần trường email trong các user object này, cần thêm `users:read.email`.
- `users.profile.get` dùng `users.profile:read` để đọc profile chi tiết, bao gồm các custom fields mà workspace cấu hình. Những trường này có thể chứa chức danh, số điện thoại hoặc thông tin khác do thành viên cung cấp.
- `metadata.message:read` chỉ liên quan đến message metadata events. Không dùng scope này để suy ra rằng ứng dụng được phép đọc email, số điện thoại hoặc custom profile fields.
- History scope cho phép đọc message trong conversation mà token có quyền truy cập; nó không tự mở quyền đọc toàn bộ danh bạ workspace.

Slack có bot scopes và user scopes. Bot scope cho phép ứng dụng hành động với danh tính bot; user scope cho phép ứng dụng hành động thay mặt người dùng đã cấp quyền, trong giới hạn dữ liệu người dùng đó có thể truy cập. Khi xây dựng hệ thống cảnh báo, ưu tiên bot scope nếu tác vụ là thông báo tự động của ứng dụng. Không dùng user token để mở rộng quyền đọc dữ liệu cá nhân ngoài mục đích đã được chấp thuận.

## 9. Đánh giá phạm vi dữ liệu trước khi xin quyền

Trước khi thêm scope, lập danh sách thao tác mà ứng dụng thực sự cần thực hiện:

1. Chỉ gửi message kèm metadata: `chat:write`.
2. Nhận metadata events: thêm `metadata.message:read` và đăng ký đúng event type.
3. Đọc metadata từ lịch sử conversation: history scope tương ứng, bot là thành viên và `include_all_metadata=true`.
4. Tra cứu một người theo email: `users:read.email`.
5. Đọc hồ sơ cơ bản hoặc danh sách thành viên: `users:read`.
6. Đọc custom profile fields: `users.profile:read`.

Không xin `users:read`, `users:read.email` hoặc `users.profile:read` chỉ vì metadata payload có trường `assignee_user_id`. User ID đã đủ để nhắc đến người nhận trong một số trường hợp; nếu cần tên hiển thị, hãy cân nhắc nguồn dữ liệu đã có hoặc gọi API profile phù hợp với scope được duyệt.

Ví dụ, ứng dụng chỉ cần gửi ticket mới vào channel hỗ trợ và cho một ứng dụng khác xử lý event type `ticket_created`. Quyền có thể cần là `chat:write` để đăng message và `metadata.message:read` để nhận metadata events trong các channel bot tham gia. Nếu ứng dụng không đọc hồ sơ người dùng hoặc email, không thêm các scope profile chỉ để làm giàu payload.

Nếu ứng dụng cần hiển thị tên người phụ trách, trước hết xác định liệu tên đã có trong hệ thống nghiệp vụ và có thể hiển thị theo chính sách nội bộ hay không. Nếu phải lấy từ Slack, `users:read` có thể phù hợp cho dữ liệu người dùng cơ bản; nếu cần email hoặc custom profile fields, đánh giá thêm scope tương ứng. Chỉ lưu những trường cần thiết và đặt thời hạn lưu rõ ràng.

## 10. Quyền riêng tư và chất lượng dữ liệu metadata

Metadata có thể được dùng bởi nhiều ứng dụng. Vì vậy, hãy áp dụng các nguyên tắc sau:

- Không đặt token, password, cookie, API key hoặc URL có chứa credential trong `event_payload`.
- Tránh gửi email, số điện thoại, địa chỉ hoặc dữ liệu nhân sự nếu mã tham chiếu và user ID đã đủ.
- Không coi metadata là vùng lưu trữ riêng tư hoặc cơ chế phân quyền.
- Chỉ đăng ký event type và app ID cần thiết; tránh wildcard rộng nếu không có yêu cầu cụ thể.
- Xác thực `ref_url` thuộc domain nghiệp vụ đã được cho phép, tránh tạo liên kết tùy ý từ dữ liệu đầu vào.
- Xác thực user ID, mã ticket và quyền nhận trước khi thực hiện hành động tự động.
- Không tin metadata là nguồn sự thật duy nhất; khi cần quyết định nghiệp vụ quan trọng, đối chiếu trạng thái hiện tại trong hệ thống nguồn.
- Giới hạn dữ liệu log; log `event_id`, `event_type`, kết quả xử lý và mã lỗi, không log toàn bộ payload có dữ liệu cá nhân.

Metadata có thể cũ khi ticket đổi người phụ trách hoặc bị đóng sau khi message được đăng. Khi consumer nhận event, hãy đọc lại bản ghi nguồn nếu quyết định phụ thuộc vào trạng thái mới nhất. Metadata là snapshot ngữ cảnh tại thời điểm gửi, không phải bản sao đồng bộ tự động của cơ sở dữ liệu nghiệp vụ.

## 11. Xử lý lỗi và retry

Các lỗi khi gửi hoặc đọc metadata cần được phân loại theo bước:

| Lỗi hoặc trạng thái | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `invalid_metadata_schema` warning | `event_type` sai định dạng hoặc payload không khớp schema đã khai báo | Kiểm tra tên event type, phiên bản payload và manifest schema |
| `missing_scope` | Token thiếu `chat:write`, history scope hoặc `metadata.message:read` cho thao tác tương ứng | Xác định chính xác phương thức thất bại và cấp scope tối thiểu; cài đặt lại app nếu scope thay đổi |
| `not_in_channel` hoặc `no_permission` | Bot không có quyền truy cập conversation | Mời bot vào channel phù hợp hoặc xác minh membership; không chuyển payload nhạy cảm sang channel khác |
| `channel_not_found` | Conversation ID sai, thuộc workspace khác hoặc không còn tồn tại | Kiểm tra cấu hình đích và installation/workspace |
| `invalid_auth` | Token sai, bị thu hồi hoặc không thuộc workspace | Kiểm tra secret và token runtime; không log token |
| HTTP `429` | Vượt rate limit | Tuân thủ `Retry-After`, retry có giới hạn |
| HTTP `5xx` hoặc timeout | Lỗi tạm thời hoặc kết quả chưa xác định | Dùng backoff có jitter, ghi trạng thái `UNKNOWN` khi không xác định được message đã tạo hay chưa |

Events API có thể gửi lại event nếu endpoint không phản hồi thành công đúng hạn. Hãy dùng `event_id` để chống xử lý trùng. Khi consumer tạo ticket hoặc gửi DM, lưu trạng thái xử lý theo event ID hoặc mã bản ghi để một event lặp không tạo hành động lặp ngoài ý muốn.

Khi metadata không hợp lệ, không retry cùng payload vô hạn. Ghi nhận warning hoặc lỗi, sửa schema hoặc dữ liệu nguồn rồi gửi lại theo quy trình kiểm soát. Với HTTP `429`, tôn trọng `Retry-After`; với lỗi mạng, dùng retry hữu hạn và đối soát trước khi gửi lại để tránh thông báo trùng.

## 12. Kiểm thử message metadata và quyền thành viên

Unit test nên xác minh payload được tạo đúng schema, `event_type` ổn định, `source.ref_id` khớp mã nghiệp vụ và `source.ref_url` thuộc domain được cho phép. Có thể kiểm thử serializer JSON mà không cần gửi message thật.

Các trường hợp kiểm thử quan trọng:

1. `chat.postMessage` gửi được `text`, `blocks` và metadata cùng lúc.
2. `event_type` chỉ chứa ký tự hợp lệ và payload có đủ trường bắt buộc.
3. Payload không chứa token, email hoặc dữ liệu cá nhân không cần thiết.
4. Message có `source.ref_id` và `source.ref_url` trỏ tới đúng bản ghi nghiệp vụ.
5. Metadata event chỉ được nhận cho app ID và event type đã đăng ký.
6. Bot chưa tham gia channel không thể đọc metadata từ history của channel đó.
7. `metadata.message:read` thiếu thì metadata event trigger không hoạt động; không nhầm với history scope.
8. `conversations.history` chỉ trả message history theo history scope và membership tương ứng.
9. `users:read.email` không được cấp nếu ứng dụng không cần email; `users.profile:read` không được cấp nếu không đọc custom profile.
10. Event gửi lặp không tạo ticket, DM hoặc cập nhật trùng.
11. HTTP `429` tuân thủ `Retry-After`; lỗi tạm thời có giới hạn retry.
12. Log không chứa token hoặc toàn bộ metadata payload nhạy cảm.

Integration test nên dùng Slack workspace thử nghiệm, channel dành riêng cho bot và một ứng dụng consumer giả lập hoặc endpoint Events API kiểm thử. Kiểm tra cả trường hợp bot đã được mời và chưa được mời vào channel. Không dùng dữ liệu nhân viên thật hoặc channel sản xuất để thử quyền đọc metadata và profile.

## 13. Ví dụ áp dụng trong hệ thống hỗ trợ

Khi hệ thống quản lý yêu cầu tạo ticket `SUP-2041`, dịch vụ Spring gửi message vào channel `#support-alerts`. Phần `text` nêu mã ticket, mức ưu tiên và hành động cần làm; metadata đính kèm `event_type: ticket_created`, `ticket_id`, `priority`, `assignee_user_id` và `source.ref_url`.

Một ứng dụng triage đăng ký `ticket_created` qua Events API. Khi nhận metadata, ứng dụng kiểm tra `event_id`, `team_id`, app ID và event type, sau đó đọc lại ticket từ hệ thống hỗ trợ để xác nhận ticket vẫn mở và người phụ trách chưa thay đổi. Nếu cần gửi DM, ứng dụng xác minh user ID và quyền nhận trước khi mở conversation. Nếu cần hiển thị tên người phụ trách, nó chỉ gọi API hồ sơ với scope đã được cấp cho mục đích đó.

Nếu dashboard chỉ cần đọc metadata từ channel, nó có thể dùng `conversations.history` với `include_all_metadata=true` và history scope phù hợp. Bot phải là thành viên của channel. Dashboard không cần `users.profile:read` nếu chỉ hiển thị user ID; chỉ xin scope profile khi thực sự phải lấy tên, chức danh hoặc custom field từ Slack.

Thiết kế này giúp message giữ được ngữ cảnh nghiệp vụ, hệ thống khác có thể xử lý theo event type và quyền truy cập dữ liệu thành viên vẫn được kiểm soát riêng. Khi ticket thay đổi, hệ thống nguồn là nơi xác nhận trạng thái hiện tại; metadata chỉ giúp các ứng dụng tìm đúng bản ghi và hiểu sự kiện đã phát sinh.

## Tài liệu tham khảo

- [Slack: Using message metadata](https://docs.slack.dev/messaging/message-metadata/)
- [Slack: `metadata.message:read` scope](https://docs.slack.dev/reference/scopes/metadata.message.read/)
- [Slack: `users:read` scope](https://docs.slack.dev/reference/scopes/users.read/)
- [Slack: `users:read.email` scope](https://docs.slack.dev/reference/scopes/users.read.email/)
- [Slack: `users.profile:read` scope](https://docs.slack.dev/reference/scopes/users.profile.read/)
- [Slack: `conversations.history` method](https://docs.slack.dev/reference/methods/conversations.history/)

## Kết luận

Message metadata giúp ứng dụng gắn event type và payload có cấu trúc vào message để liên kết với ticket, sự cố hoặc tác vụ trong hệ thống nghiệp vụ. `source.ref_id` và `source.ref_url` tạo đường tham chiếu ổn định về bản ghi nguồn; `text` và Block Kit vẫn đảm nhiệm nội dung con người đọc. Hãy dùng `metadata.message:read` cho metadata event triggers, history scope để đọc message history và các scope `users:read`, `users:read.email`, `users.profile:read` đúng theo dữ liệu thành viên cần truy cập. Metadata không phải cơ chế bảo mật hay nguồn sự thật duy nhất; chỉ gửi dữ liệu cần thiết, xác minh quyền người nhận và đối chiếu trạng thái hiện tại trong hệ thống nguồn trước khi thực hiện hành động.
