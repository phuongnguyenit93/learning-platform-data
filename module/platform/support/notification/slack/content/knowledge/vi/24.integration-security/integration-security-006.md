# Giới hạn workspace, channel và người nhận trong cấu hình được phép

## 1. Vì sao phải giới hạn đích nhận?

Một notification service có thể gửi message đến nhiều Slack workspace, channel và người dùng. Nếu request nghiệp vụ được phép truyền tùy ý `team_id`, `channel_id` hoặc danh sách user, một lỗi định tuyến hoặc dữ liệu đầu vào bị thao túng có thể khiến thông báo nội bộ đi nhầm workspace, gửi vào channel đối tác hoặc tiết lộ dữ liệu cho người không được phép.

Với `SUPPORT_NOTIFICATION_SLACK`, đích nhận phải được quyết định từ cấu hình đáng tin cậy của ứng dụng. Mỗi notification chỉ được gửi khi workspace, channel hoặc user recipient đã được cho phép rõ ràng và phù hợp với loại sự kiện.

Các nguyên tắc cốt lõi:

- Allowlist workspace được phép sử dụng Slack installation.
- Allowlist destination theo channel ID và mục đích gửi.
- Allowlist user ID cho DM, mention hoặc các thao tác hướng đến cá nhân.
- Gắn từng destination với đúng workspace và credential installation.
- Từ chối mặc định khi thiếu cấu hình hoặc có thông tin mâu thuẫn.
- Kiểm tra audience trước khi render và gửi nội dung.
- Ghi audit về quyết định định tuyến mà không ghi secret hoặc payload nhạy cảm.

Không coi việc Slack API chấp nhận một channel ID là bằng chứng nghiệp vụ cho phép gửi đến channel đó. Slack kiểm tra quyền của token; ứng dụng phải kiểm tra chính sách người nhận của mình.

## 2. Phân biệt workspace, channel và user recipient

Ba loại định danh đại diện ba phạm vi khác nhau:

| Định danh | Ví dụ | Phạm vi | Mục đích |
|---|---|---|---|
| Workspace ID (`team_id`) | `T012ABCDEF` | Slack workspace | Chọn installation và credential đúng tenant |
| Channel ID (`channel_id`) | `C012ABCDEF` | Conversation trong workspace | Chọn nơi đăng message |
| User ID | `U012ABCDEF` | Thành viên Slack | Chọn người nhận DM hoặc mention |

Trong một số loại conversation, ID có thể có prefix khác nhau. Không nên dùng quy tắc prefix đơn giản làm cơ chế authorization. Hãy lưu ID Slack nguyên vẹn và so sánh chính xác với allowlist đã được quản trị.

Channel ID chỉ có ý nghĩa trong workspace tương ứng. Vì vậy, khóa định tuyến cần bao gồm workspace, chẳng hạn `(workspace_id, channel_id)`. Không giả định một channel ID có thể được dùng chung với installation của workspace khác.

User ID cũng phải được gắn với workspace hoặc installation tương ứng. Nếu một người có nhiều tài khoản Slack ở các workspace khác nhau, không suy ra quyền từ việc hai tài khoản có cùng tên hoặc email.

## 3. Mô hình allowlist theo mục đích

Không nên duy trì một danh sách channel chung mà không có ngữ nghĩa. Hãy đặt tên destination theo mục đích nghiệp vụ, rồi ánh xạ destination key đến workspace và channel ID đã được phê duyệt.

Ví dụ:

| Destination key | Workspace | Channel | Loại nội dung được phép |
|---|---|---|---|
| `support-alerts` | Workspace nội bộ | `C01SUPPORT` | Alert vận hành |
| `support-task-results` | Workspace nội bộ | `C01TASKS` | Kết quả job |
| `customer-updates` | Workspace chia sẻ đã duyệt | `C02CUSTOMER` | Nội dung đã làm sạch cho đối tác |

Tên và ID trong bảng chỉ là dữ liệu minh họa. Trong cấu hình thật, dùng ID workspace/channel chính xác của installation được quản lý.

Destination key là tên logic do ứng dụng kiểm soát. Event nghiệp vụ có thể yêu cầu `support-alerts`, nhưng không được truyền channel tùy ý rồi yêu cầu sender đăng vào đó. Resolver chỉ chấp nhận destination key có trong cấu hình.

## 4. Cấu hình allowlist trong Spring Boot

Ví dụ cấu hình YAML:

```yaml
slack:
  routing:
    allowed-workspace-ids:
      - T012ABCDEF
    destinations:
      support-alerts:
        workspace-id: T012ABCDEF
        channel-id: C01SUPPORT
        allowed-event-types:
          - INCIDENT_OPENED
          - INCIDENT_UPDATED
          - INCIDENT_RESOLVED
        allowed-user-ids:
          - U012ABCDEF
        allow-external-shared-channel: false
      support-task-results:
        workspace-id: T012ABCDEF
        channel-id: C01TASKS
        allowed-event-types:
          - TASK_SUCCEEDED
          - TASK_FAILED
        allowed-user-ids: []
        allow-external-shared-channel: false
    direct-messages:
      enabled: false
      allowed-workspace-ids: []
      allowed-user-ids: []
```

Các giá trị ID ở trên là placeholder minh họa. Không sao chép chúng vào production. Cấu hình này thể hiện ba chính sách riêng:

- `allowed-workspace-ids` giới hạn installation nào được dùng.
- `destinations` ánh xạ destination key đến đúng workspace/channel và event type được phép.
- `direct-messages` tắt DM theo mặc định; nếu bật, phải khai báo workspace và user allowlist riêng.

Không lưu bot token, app-level token, signing secret hoặc Incoming Webhook URL trong YAML này. Credential cần được lấy từ secret manager hoặc kho credential riêng theo workspace.

## 5. Bind cấu hình thành kiểu Java có kiểm tra

Dùng `@ConfigurationProperties` để bind cấu hình có cấu trúc và Bean Validation để phát hiện thiếu trường khi ứng dụng khởi động:

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

import java.util.Map;
import java.util.Set;

@Validated
@ConfigurationProperties(prefix = "slack.routing")
public record SlackRoutingProperties(
    @NotEmpty Set<@NotBlank String> allowedWorkspaceIds,
    @NotEmpty Map<@NotBlank String, @Valid DestinationPolicy> destinations,
    @Valid DirectMessagePolicy directMessages
) {
    public record DestinationPolicy(
        @NotBlank String workspaceId,
        @NotBlank String channelId,
        @NotEmpty Set<@NotBlank String> allowedEventTypes,
        Set<@NotBlank String> allowedUserIds,
        boolean allowExternalSharedChannel
    ) {}

    public record DirectMessagePolicy(
        boolean enabled,
        Set<@NotBlank String> allowedWorkspaceIds,
        Set<@NotBlank String> allowedUserIds
    ) {}
}
```

Đăng ký properties trong Spring Boot bằng `@ConfigurationPropertiesScan` hoặc `@EnableConfigurationProperties(SlackRoutingProperties.class)`. Đảm bảo dependency Bean Validation được đưa vào ứng dụng. Nếu DM policy có thể vắng mặt trong một số profile, đặt default an toàn trong constructor hoặc dùng cấu hình bắt buộc rõ ràng; không để null làm phát sinh nhánh cho phép ngoài ý muốn.

Validation cấu trúc chỉ kiểm tra trường có mặt và đúng kiểu. Resolver vẫn cần kiểm tra quan hệ giữa workspace, destination, channel, event type và recipient ở runtime.

## 6. Fail closed khi cấu hình thiếu hoặc sai

`Fail closed` nghĩa là nếu ứng dụng không chứng minh được đích gửi hợp lệ thì không gửi message. Các tình huống phải từ chối:

- Workspace không nằm trong `allowedWorkspaceIds`.
- Destination key không tồn tại.
- Destination thuộc workspace khác với workspace của event/installation.
- Event type không nằm trong danh sách được phép của destination.
- User recipient hoặc mention target không nằm trong allowlist tương ứng.
- DM bị tắt hoặc workspace/user không được phép DM.
- Channel được đánh dấu Slack Connect nhưng policy không cho phép external sharing.
- Credential installation không khớp workspace đã chọn.
- Dữ liệu cấu hình không đầy đủ hoặc không thể xác minh.

Không tự động fallback sang channel mặc định khi destination key sai. Fallback kiểu đó có thể biến lỗi routing thành rò rỉ dữ liệu. Ghi lỗi có mã rõ ràng, chuyển delivery sang trạng thái cấu hình không hợp lệ và yêu cầu sửa mapping.

## 7. Không nhận channel ID tùy ý từ request bên ngoài

API nội bộ nên nhận destination key hoặc loại notification đã định nghĩa, không nhận channel ID tùy ý từ client không tin cậy.

Thiết kế rủi ro:

```json
{
  "eventType": "INCIDENT_OPENED",
  "workspaceId": "T012ABCDEF",
  "channelId": "C099UNKNOWN",
  "text": "Incident details..."
}
```

Thiết kế an toàn hơn:

```json
{
  "eventType": "INCIDENT_OPENED",
  "destinationKey": "support-alerts",
  "incidentId": "inc-7f21"
}
```

Server lấy workspace/channel từ cấu hình, tải dữ liệu incident từ nguồn nghiệp vụ có thẩm quyền, kiểm tra audience và render message. Client không được tự quyết định channel hoặc nội dung nhạy cảm sẽ được chia sẻ.

Nếu một use case quản trị thật sự cần chọn channel động, hãy đặt nó sau quyền quản trị, kiểm tra channel ID bằng allowlist hoặc quy trình phê duyệt, xác minh workspace và ghi audit. Không biến endpoint gửi notification thành proxy tùy ý đến Slack.

## 8. Resolver kiểm tra workspace và destination

Ví dụ model command và kết quả resolver:

```java
public record NotificationCommand(
    String workspaceId,
    String destinationKey,
    String eventType,
    java.util.Set<String> recipientUserIds
) {}

public record ResolvedSlackDestination(
    String workspaceId,
    String channelId,
    String destinationKey,
    java.util.Set<String> allowedUserIds,
    boolean allowExternalSharedChannel
) {}
```

Resolver thực hiện kiểm tra tập trung:

```java
import java.util.Set;

public final class SlackDestinationResolver {
    private final SlackRoutingProperties properties;

    public SlackDestinationResolver(SlackRoutingProperties properties) {
        this.properties = properties;
    }

    public ResolvedSlackDestination resolve(NotificationCommand command) {
        if (command == null
                || command.workspaceId() == null || command.workspaceId().isBlank()
                || command.destinationKey() == null || command.destinationKey().isBlank()
                || command.eventType() == null || command.eventType().isBlank()) {
            throw new DestinationNotAllowedException("routing_request_incomplete");
        }

        if (!properties.allowedWorkspaceIds().contains(command.workspaceId())) {
            throw new DestinationNotAllowedException("workspace_not_allowed");
        }

        var policy = properties.destinations().get(command.destinationKey());
        if (policy == null) {
            throw new DestinationNotAllowedException("destination_not_configured");
        }

        if (!policy.workspaceId().equals(command.workspaceId())) {
            throw new DestinationNotAllowedException("destination_workspace_mismatch");
        }

        if (!policy.allowedEventTypes().contains(command.eventType())) {
            throw new DestinationNotAllowedException("event_type_not_allowed");
        }

        Set<String> rawUsers = command.recipientUserIds() == null
            ? Set.of()
            : command.recipientUserIds();
        if (rawUsers.stream().anyMatch(userId -> userId == null || userId.isBlank())) {
            throw new DestinationNotAllowedException("recipient_id_invalid");
        }
        Set<String> requestedUsers = Set.copyOf(rawUsers);
        Set<String> allowedUsers = policy.allowedUserIds() == null
            ? Set.of()
            : policy.allowedUserIds();

        if (!allowedUsers.containsAll(requestedUsers)) {
            throw new DestinationNotAllowedException("recipient_not_allowed");
        }

        return new ResolvedSlackDestination(
            command.workspaceId(),
            policy.channelId(),
            command.destinationKey(),
            allowedUsers,
            policy.allowExternalSharedChannel()
        );
    }
}
```

`DestinationNotAllowedException` là exception nghiệp vụ do ứng dụng định nghĩa. Ví dụ này kiểm tra chính sách cấu hình; trong production cần thêm xác minh installation/credential, trạng thái channel và membership khi use case yêu cầu. Không đưa raw command vào exception hoặc log nếu có thể chứa dữ liệu riêng tư.

## 9. Gắn Slack installation và token với workspace

Một ứng dụng có thể được cài vào nhiều workspace. Không dùng một token mặc định cho mọi `team_id`.

Khi xử lý event hoặc tạo delivery:

1. Xác định workspace ID từ nguồn event hoặc cấu hình tenant đã xác thực.
2. Kiểm tra workspace nằm trong allowlist.
3. Tra installation record theo workspace và Slack app ID.
4. Lấy bot token từ credential store của installation đó.
5. Xác nhận destination policy cũng thuộc cùng workspace.
6. Gọi Web API bằng credential đã chọn.

Không tin `team_id` do client tự gửi nếu client không có quyền chọn tenant. Với inbound Slack event, trước khi xử lý phải xác minh chữ ký request và đối chiếu `api_app_id`/`team_id` với app installation đã quản lý.

Credential store nên có khóa logic như `(slack_app_id, workspace_id, token_type)`. Mã ứng dụng chỉ nhận credential sau khi authorization đã chọn đúng installation; token không được đưa vào `NotificationCommand`, destination YAML hoặc audit event.

## 10. Phân biệt allowlist với Slack OAuth scopes

OAuth scopes và allowlist giải quyết hai lớp khác nhau:

| Cơ chế | Câu hỏi được trả lời |
|---|---|
| OAuth scope | Token được phép gọi loại Slack API nào? |
| Workspace allowlist | Ứng dụng có được phép dùng installation/workspace này không? |
| Channel allowlist | Nghiệp vụ có được phép gửi loại nội dung này đến channel này không? |
| User allowlist | Nghiệp vụ có được phép DM hoặc mention người dùng này không? |
| Audience policy | Nội dung cụ thể có được chia sẻ với nhóm người nhận đó không? |

Một bot có scope `chat:write` và được mời vào channel vẫn có thể bị ứng dụng từ chối gửi nếu channel không nằm trong allowlist. Ngược lại, channel nằm trong allowlist nhưng token thiếu scope hoặc bot không có membership thì Slack vẫn từ chối request.

Không dùng việc cấp scope rộng để thay thế chính sách định tuyến. Cấp scope tối thiểu cần thiết và giữ allowlist ở tầng ứng dụng.

## 11. Kiểm tra channel thực tế trước khi gửi

Channel ID trong cấu hình có thể trở nên không hợp lệ nếu channel bị archive, app bị remove hoặc installation thay đổi. Với hệ thống cần kiểm soát chặt, có thể kiểm tra channel qua Slack Web API như `conversations.info` và kiểm tra membership bằng API phù hợp.

Những thuộc tính có thể cần xác minh:

- Channel có tồn tại trong workspace đã chọn không?
- Channel có bị archive không?
- Bot installation có thể truy cập conversation không?
- Channel có phải shared/Slack Connect channel không?
- Policy hiện tại có cho phép nội dung và audience được gửi đến channel đó không?

Không cần gọi `conversations.info` trước mỗi message nếu việc đó tạo thêm latency và rate limit không cần thiết. Có thể xác minh khi khởi động, khi thay đổi cấu hình hoặc theo cache có TTL; nhưng khi Slack trả `channel_not_found`, `is_archived` hoặc `not_in_channel`, phải dừng retry và làm mới trạng thái route.

Cache channel metadata phải được phân vùng theo workspace và có thời hạn. Không cache kết quả authorization vô thời hạn vì channel membership và sharing state có thể thay đổi.

## 12. Kiểm soát Slack Connect và external workspace

Slack Connect cho phép một conversation được chia sẻ giữa các workspace. Điều này hữu ích cho hỗ trợ khách hàng hoặc phối hợp đối tác, nhưng làm thay đổi audience của message: nội dung có thể được nhìn thấy bởi người dùng ngoài tổ chức.

Chính sách an toàn:

- Mặc định không cho phép destination Slack Connect nhận dữ liệu nội bộ.
- Chỉ bật `allowExternalSharedChannel` cho channel đã được phê duyệt.
- Dùng template và data contract riêng cho audience bên ngoài.
- Không đưa hostname nội bộ, stack trace, link runbook riêng, access token hoặc dữ liệu khách hàng không cần thiết vào message chia sẻ.
- Xác minh sharing state từ Slack conversation metadata và kiểm tra lại khi thay đổi cấu hình.
- Audit người phê duyệt, mục đích chia sẻ, workspace và channel ID.

Không dựa vào tên channel như `customer-support` để kết luận channel là nội bộ. Channel có thể đổi tên hoặc được chia sẻ ra ngoài sau khi route được tạo.

## 13. Allowlist người nhận cho mention

Mention trong Slack text thường dùng dạng `<@USER_ID>`. Nếu chèn user ID từ dữ liệu đầu vào không tin cậy, ứng dụng có thể vô tình gọi chú ý của người không liên quan hoặc tạo spam.

Trước khi render mention:

1. Lấy user ID từ nguồn nghiệp vụ đã xác thực hoặc cấu hình.
2. Kiểm tra user ID nằm trong allowlist của destination hoặc policy tương ứng.
3. Kiểm tra user thuộc workspace phù hợp và còn hợp lệ nếu nghiệp vụ yêu cầu.
4. Giới hạn số người được mention trong một message.
5. Không cho phép input tự do tạo `<!channel>`, `<!here>` hoặc `<!everyone>`.

Ví dụ:

```java
public String renderMention(String userId, Set<String> allowedUserIds) {
    if (userId == null || !allowedUserIds.contains(userId)) {
        throw new DestinationNotAllowedException("mention_target_not_allowed");
    }
    return "<@" + userId + ">";
}
```

Hàm trên chỉ minh họa việc kiểm tra allowlist. Trong ứng dụng thật, user ID phải được xác minh từ installation/workspace tương ứng và nội dung khác vẫn cần escape mrkdwn. Không coi việc user ID tồn tại là bằng chứng người đó cần được mention trong mọi alert.

## 14. Allowlist cho Direct Message

DM có thể đưa thông tin trực tiếp đến một cá nhân. Vì vậy, chính sách DM nên tách khỏi channel allowlist và tắt mặc định nếu sản phẩm không có yêu cầu rõ ràng.

Nếu bật DM:

- Chỉ cho phép workspace đã được cấu hình cho DM.
- Chỉ cho phép user ID nằm trong allowlist.
- Xác minh user thuộc workspace/installation đó.
- Dùng `conversations.open` với user ID để mở hoặc lấy DM conversation phù hợp.
- Dùng channel ID trả về từ `conversations.open` khi gọi `chat.postMessage`.
- Cấp OAuth scope cần thiết cho việc mở conversation và gửi message.
- Không tạo DM đến user ID lấy trực tiếp từ query parameter hoặc webhook không xác thực.

Không suy ra DM channel ID bằng cách ghép user ID. Dùng API Slack để mở conversation và xử lý các lỗi như user không hợp lệ hoặc không thể mở DM.

Một bước kiểm tra policy riêng có thể viết như sau:

```java
public void assertDirectMessageAllowed(
        SlackRoutingProperties.DirectMessagePolicy policy,
        String workspaceId,
        String userId) {

    if (policy == null || !policy.enabled()) {
        throw new DestinationNotAllowedException("direct_messages_disabled");
    }
    if (workspaceId == null || policy.allowedWorkspaceIds() == null
            || !policy.allowedWorkspaceIds().contains(workspaceId)) {
        throw new DestinationNotAllowedException("dm_workspace_not_allowed");
    }
    if (userId == null || policy.allowedUserIds() == null
            || !policy.allowedUserIds().contains(userId)) {
        throw new DestinationNotAllowedException("dm_recipient_not_allowed");
    }
}
```

Sau khi policy cho phép, sender dùng `conversations.open` với user ID, nhận DM conversation ID từ Slack rồi mới gọi `chat.postMessage`. Nếu cần xác minh người dùng còn thuộc workspace, kiểm tra bằng API/dữ liệu directory phù hợp và cache có TTL; allowlist chỉ chứng minh người đó đã được phê duyệt, không bảo đảm tài khoản vẫn còn hoạt động.

## 15. Không nhầm người nhận nghiệp vụ với người gửi event

Trong một số workflow, người tạo ticket hoặc người gửi Slack event không phải người được phép nhận nội dung kết quả. Ví dụ, một message đến từ thành viên external trong Slack Connect không tự động có quyền nhận log vận hành nội bộ.

Hãy phân biệt:

- **Actor:** người hoặc hệ thống tạo event.
- **Recipient:** người hoặc conversation được chọn nhận notification.
- **Approver/owner:** người có quyền duyệt route hoặc thay đổi allowlist.
- **Installation identity:** Slack app/bot đại diện cho thao tác gửi.

Không dùng actor ID làm recipient mặc định. Recipient phải được xác định theo quy tắc nghiệp vụ và allowlist của destination. Với event inbound, xác minh người gửi có quyền thực hiện hành động trước khi cho phép event tạo notification hoặc thay đổi routing.

## 16. Kiểm soát nội dung theo audience

Allowlist destination chỉ xác định nơi được phép gửi; nó không tự chứng minh mọi trường dữ liệu đều phù hợp với nơi đó.

Hãy phân loại field trước khi render:

| Loại dữ liệu | Channel nội bộ được duyệt | Slack Connect/đối tác |
|---|---|---|
| Tên dịch vụ, trạng thái dịch vụ | Theo policy nội bộ | Có thể chia sẻ nếu đã phê duyệt |
| Incident ID nội bộ | Theo quyền truy cập | Chỉ khi được phê duyệt |
| Stack trace và hostname nội bộ | Chỉ nhóm vận hành cần thiết | Không chia sẻ mặc định |
| Token, signing secret, webhook URL | Không bao giờ | Không bao giờ |
| Dữ liệu khách hàng hoặc thanh toán | Tối thiểu hóa và phân quyền | Chỉ chia sẻ khi có căn cứ và phê duyệt |
| Runbook nội bộ | Theo quyền truy cập | Không đưa link không thể truy cập hoặc nội dung nội bộ |

Nên tạo renderer hoặc DTO riêng cho từng audience. Không render một message nội bộ rồi gửi nguyên văn sang channel external. Kiểm tra audience trước khi tạo blocks, fallback text, button URL và file attachment.

## 17. Kiểm tra recipient trong channel

Một channel có thể có nhiều thành viên và membership có thể thay đổi. Nếu notification chỉ được gửi đến một nhóm cụ thể, cần quyết định chính sách ở cấp conversation:

- Cho phép mọi thành viên channel đã được phê duyệt xem nội dung; hoặc
- Chỉ gửi nội dung khi membership/channel policy đáp ứng điều kiện cụ thể; hoặc
- Chọn DM cho user allowlist thay vì đăng vào channel rộng.

Không coi channel allowlist là bảo đảm danh sách thành viên cố định. Nếu policy yêu cầu channel chỉ có một nhóm người, cần kiểm tra membership qua API phù hợp hoặc quy trình quản trị channel, và có cơ chế phát hiện thay đổi membership.

Khi kiểm tra membership bằng API, nhớ phân trang kết quả nếu endpoint hỗ trợ pagination. Không chỉ kiểm tra trang đầu rồi kết luận danh sách thành viên đầy đủ.

## 18. Kiểm soát mention toàn channel

Các token mention như `<!here>`, `<!channel>` và `<!everyone>` có thể gọi sự chú ý của nhiều người. Đây là hành vi có tác động lớn hơn mention một user cụ thể.

Đề xuất policy:

- Mặc định cấm mention toàn channel.
- Chỉ cho phép trong destination chuyên dùng cho incident khẩn cấp.
- Ràng buộc theo event type và severity đã xác minh.
- Yêu cầu approver hoặc rule rõ ràng nếu severity cao.
- Ghi audit mỗi lần sử dụng mention rộng.
- Không cho phép message text do người dùng nhập tự do đưa mention rộng vào payload.

Nếu chỉ cần đánh dấu một cảnh báo, dùng nhãn văn bản severity và gửi đến channel chuyên trách. Không dùng `<!channel>` để bù cho routing không chính xác.

## 19. Cấu hình theo môi trường và quản lý thay đổi

Dev, staging và production thường có workspace/channel khác nhau. Không nên dùng chung allowlist mà không phân biệt môi trường.

Ví dụ cấu trúc:

```text
application.yml
application-dev.yml
application-staging.yml
application-prod.yml
```

Mỗi profile chỉ tham chiếu destination của môi trường tương ứng. Khi khởi động production, có thể kiểm tra rằng mọi workspace/channel đều nằm trong registry production đã phê duyệt và không chứa ID của workspace sandbox.

Thay đổi allowlist cần có quy trình:

1. Yêu cầu thay đổi nêu mục đích, workspace, channel/user và loại nội dung.
2. Kiểm tra channel/recipient thuộc đúng workspace.
3. Đánh giá audience, Slack Connect và phân loại dữ liệu.
4. Phê duyệt bởi owner phù hợp.
5. Triển khai cấu hình có version và khả năng rollback.
6. Ghi audit ai thay đổi, khi nào và vì sao.

Không cho phép một event nghiệp vụ thông thường tự ghi thêm channel hoặc user vào allowlist. Cấu hình routing là ranh giới bảo mật và phải được quản trị riêng.

## 20. Kiểm tra cấu hình lúc khởi động

Ngoài Bean Validation, có thể chạy một startup validator để kiểm tra tính nhất quán:

- Mọi destination có `workspaceId` thuộc workspace allowlist.
- Mọi destination key duy nhất và không rỗng.
- Không có channel ID bị ánh xạ sang workspace mâu thuẫn.
- Event type là một giá trị được ứng dụng hỗ trợ.
- Recipient allowlist không chứa giá trị trống hoặc placeholder.
- DM bị tắt nếu danh sách workspace/user chưa được khai báo đầy đủ.
- External shared channel chỉ được bật ở destination đã có phê duyệt.
- Credential store có installation tương ứng với workspace được cấu hình.

Nếu cấu hình production không hợp lệ, nên fail startup hoặc vô hiệu hóa rõ ràng destination bị lỗi theo chính sách. Không âm thầm bỏ qua một phần allowlist rồi tiếp tục gửi vào default channel.

Ví dụ validator logic:

```java
public void validateRoutingConfiguration(SlackRoutingProperties properties) {
    properties.destinations().forEach((key, destination) -> {
        if (!properties.allowedWorkspaceIds().contains(destination.workspaceId())) {
            throw new IllegalStateException(
                "Destination " + key + " references a workspace outside the allowlist"
            );
        }
    });
}
```

Trong hệ thống thật, bổ sung kiểm tra channel uniqueness, event type registry, installation existence và approval state. Không gọi Slack API đồng bộ cho một số lượng lớn destination trong constructor bean nếu điều đó làm startup phụ thuộc mạng không cần thiết; có thể dùng health/readiness check hoặc job kiểm tra riêng.

## 21. Kiểm tra tại runtime ngay trước khi gửi

Startup validation không thay thế runtime authorization. Destination có thể bị thay đổi, channel bị archive hoặc installation bị thu hồi sau khi ứng dụng khởi động.

Trước khi gửi, kiểm tra:

1. Notification command đến từ nguồn nghiệp vụ đã xác thực.
2. Workspace nằm trong allowlist.
3. Destination key tồn tại và thuộc workspace đó.
4. Event type được destination cho phép.
5. Recipient/mention IDs nằm trong allowlist phù hợp.
6. Audience policy cho phép dữ liệu trong payload.
7. Installation/credential thuộc đúng workspace và app.
8. Channel vẫn được phép sử dụng theo trạng thái cache/validation.
9. Payload không chứa field hoặc URL bị cấm.

Sau đó mới tạo request Slack. Nếu Slack trả lỗi quyền truy cập hoặc channel không hợp lệ, dừng retry và đánh dấu route cần kiểm tra. Không tự đổi destination để cố gửi cho bằng được.

## 22. Không cho phép URL hoặc webhook endpoint tùy ý

Nếu hệ thống hỗ trợ Incoming Webhooks, webhook URL là credential gắn với một destination. Không nhận URL webhook từ request client hoặc event payload.

Hãy lưu webhook credential theo một khóa destination đã phê duyệt và chỉ để sender lấy URL từ credential store sau khi resolver xác nhận destination. Không cho phép caller cung cấp URL HTTP tùy ý; điều đó có thể biến sender thành một HTTP proxy/SSRF primitive và gửi dữ liệu ra host không được phép.

Đối với Web API, endpoint Slack nên được cố định theo SDK/API configuration. Không ghép hostname hoặc base URL từ dữ liệu bên ngoài. Nếu dùng proxy doanh nghiệp, cấu hình proxy ở tầng HTTP client được quản trị.

Không log webhook URL, kể cả khi Slack trả lỗi. URL có thể chứa secret và cho phép người nắm giữ nó đăng message vào channel được liên kết.

## 23. Audit quyết định routing

Mỗi lần sender chấp nhận hoặc từ chối một route nên có audit metadata đủ để điều tra:

| Trường | Mục đích |
|---|---|
| `decision_id` | ID của quyết định routing |
| `event_id` / `delivery_id` | Liên kết event và delivery |
| `workspace_id` | Workspace được yêu cầu hoặc được chọn |
| `destination_key` | Route logic |
| `channel_id` | Channel đã chọn nếu có |
| `recipient_count` | Số recipient/mention được yêu cầu |
| `policy_version` | Phiên bản allowlist/policy áp dụng |
| `decision` | `ALLOWED` hoặc `DENIED` |
| `reason_code` | Mã lý do ổn định |
| `actor_type` / `actor_id` | Nguồn yêu cầu hoặc người phê duyệt nếu phù hợp |
| `occurred_at` | Thời điểm quyết định |

Không ghi token, webhook URL, signing secret hoặc raw message payload vào audit. Nếu cần biết nội dung đã gửi, lưu template ID/version và payload reference theo retention/access policy.

Reason code nên ổn định như `workspace_not_allowed`, `destination_not_configured`, `recipient_not_allowed`, `external_channel_not_approved` hoặc `installation_mismatch`. Tránh dùng exception message tùy ý làm mã audit.

## 24. Xử lý thay đổi workspace, channel hoặc người nhận

Allowlist không phải cấu hình bất biến. Một channel có thể bị archive, đổi audience hoặc được chuyển sang workspace khác; user có thể rời workspace; app có thể bị uninstall.

Khi có thay đổi:

- Vô hiệu hóa route cũ trước khi trỏ sang đích mới nếu audience khác nhau.
- Không tự suy ra channel mới từ tên cũ.
- Xác minh lại channel ID và workspace.
- Đánh giá lại Slack Connect và membership.
- Cập nhật recipient allowlist qua quy trình phê duyệt.
- Xoay vòng hoặc thu hồi credential nếu installation thay đổi.
- Ghi policy version và audit trail.

Nếu một delivery đang chờ retry nhưng destination đã bị thu hồi, không gửi theo cấu hình cũ. Chuyển delivery sang trạng thái cần kiểm tra cấu hình hoặc hủy theo chính sách.

## 25. Kiểm thử allowlist và tenant isolation

Kiểm thử nên xác nhận mọi đường gửi đều đi qua resolver/policy check:

1. Workspace được allowlist và destination hợp lệ: route được chấp nhận.
2. Workspace không được phép: từ chối trước khi gọi Slack.
3. Destination key không tồn tại: từ chối, không fallback.
4. Destination thuộc workspace khác: từ chối.
5. Event type không được phép ở destination: từ chối.
6. Channel ID không khớp mapping: không dùng ID do caller gửi.
7. User recipient ngoài allowlist: từ chối DM/mention.
8. DM bị tắt: không gọi `conversations.open`.
9. Slack Connect channel chưa phê duyệt: từ chối.
10. Channel bị archive hoặc bot bị remove: dừng retry và báo lỗi cấu hình.
11. Token installation workspace A không được dùng cho workspace B.
12. Incoming Webhook URL không thể được truyền từ client.
13. Config thiếu hoặc chứa placeholder: startup validation thất bại.
14. Policy thay đổi trong khi delivery chờ: runtime check áp dụng policy mới.
15. Audit ghi đúng policy version và reason code, không chứa secret.

Unit test có thể mock credential store và Slack API. Integration test nên dùng ít nhất hai workspace thử nghiệm hoặc hai installation tách biệt để xác nhận không có cross-tenant routing. Không dùng channel production để thử các trường hợp từ chối.

## 26. Ví dụ xuyên suốt: cảnh báo nội bộ và cập nhật đối tác

Giả sử một incident trong `billing-api` cần thông báo cho đội vận hành và khách hàng bị ảnh hưởng.

Ứng dụng tạo hai delivery logic:

- `support-alerts`: workspace nội bộ, channel nội bộ, event type `INCIDENT_OPENED`, cho phép nội dung kỹ thuật.
- `customer-updates`: workspace/channel Slack Connect đã được phê duyệt, chỉ cho phép event type `CUSTOMER_IMPACT_UPDATE` và DTO đã làm sạch.

Hai delivery có thể cùng tham chiếu một incident nhưng có destination, audience và payload khác nhau. Resolver xác nhận từng route độc lập. Nếu destination đối tác không còn được phê duyệt, delivery đối tác bị từ chối hoặc giữ lại để xử lý; delivery nội bộ vẫn có thể được gửi.

```mermaid
flowchart TD
    A[Incident event] --> B[Build internal delivery]
    A --> C[Build customer-safe delivery]
    B --> D[Resolve internal workspace + channel]
    C --> E[Resolve approved external destination]
    D --> F{Allowlist and audience pass?}
    E --> G{Allowlist and audience pass?}
    F -->|Yes| H[Internal Slack sender]
    F -->|No| I[Reject and audit]
    G -->|Yes| J[External Slack sender]
    G -->|No| K[Reject and audit]
```

Không gửi cùng một payload cho hai destination. Channel đối tác chỉ nhận nội dung đã được phê duyệt; thông tin kỹ thuật nội bộ vẫn ở channel nội bộ.

## 27. Những lỗi bảo mật thường gặp

- **Tin channel ID do client gửi:** caller có thể chọn channel ngoài chính sách.
- **Dùng channel name làm allowlist key:** tên có thể đổi và không đủ để xác định workspace.
- **Chỉ kiểm tra OAuth scope:** scope cho phép API call, không quyết định audience nghiệp vụ.
- **Dùng token mặc định cho mọi workspace:** có thể gửi bằng sai installation hoặc sai tenant.
- **Không gắn channel với workspace:** dễ xảy ra cross-workspace routing.
- **Mặc định fallback channel khi route lỗi:** biến lỗi cấu hình thành nguy cơ rò rỉ dữ liệu.
- **Cho phép DM đến mọi user ID:** mở đường spam hoặc gửi dữ liệu riêng tư sai người.
- **Cho phép mention tự do:** có thể gọi chú ý người không liên quan hoặc toàn channel.
- **Coi Slack Connect như channel nội bộ:** người ngoài tổ chức có thể xem nội dung.
- **Dùng một payload cho mọi audience:** có thể tiết lộ stack trace, hostname hoặc dữ liệu khách hàng.
- **Nhận webhook URL từ caller:** có thể gửi dữ liệu đến endpoint không được phép và làm lộ credential.
- **Chỉ kiểm tra cấu hình lúc startup:** route hoặc membership có thể thay đổi khi ứng dụng đang chạy.
- **Không audit thay đổi allowlist:** khó xác định ai đã mở rộng phạm vi gửi.
- **Không test tenant isolation:** lỗi mapping giữa workspace có thể không bị phát hiện.

## 28. Nguyên tắc triển khai

Hãy quản lý workspace, channel và user recipient bằng ID chính xác trong allowlist có version. Destination key chỉ là tên logic; server ánh xạ nó sang workspace/channel đã được phê duyệt và credential của đúng installation. Từ chối mặc định khi workspace, event type, recipient, sharing state hoặc audience không hợp lệ; không fallback sang một channel khác.

Tách OAuth scope khỏi authorization nghiệp vụ, kiểm tra Slack Connect và DM bằng policy riêng, không nhận channel ID hoặc webhook URL tùy ý từ client. Kiểm tra cấu hình lúc startup và route ngay trước khi gửi, ghi audit reason code cùng policy version, và kiểm thử tenant isolation với nhiều installation. Cuối cùng, render nội dung theo audience: một channel được phép nhận message không có nghĩa mọi dữ liệu đều được phép chia sẻ ở đó.

## 29. Tài liệu tham khảo

- [Slack API: Conversations API](https://docs.slack.dev/apis/web-api/using-the-conversations-api/) — quản lý conversation, channel và quyền truy cập.
- [Slack API: `conversations.info`](https://docs.slack.dev/reference/methods/conversations.info/) — đọc metadata conversation để xác minh đích.
- [Slack API: `conversations.open`](https://docs.slack.dev/reference/methods/conversations.open/) — mở hoặc lấy DM conversation theo user.
- [Slack API: OAuth scopes](https://docs.slack.dev/scopes/) — quyền truy cập của bot/user token.
- [Slack API: Slack Connect](https://slack.com/help/articles/115004151203-What-is-Slack-Connect-) — khái niệm conversation chia sẻ với tổ chức bên ngoài.
- [Spring Boot: Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html) — quản lý cấu hình theo môi trường và `@ConfigurationProperties`.
