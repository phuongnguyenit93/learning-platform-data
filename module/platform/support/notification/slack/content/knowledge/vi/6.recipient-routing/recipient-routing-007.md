# Channel đổi tên, bị lưu trữ hoặc app bị xóa khỏi channel

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring thường lưu channel đích để gửi cảnh báo qua Incoming Webhooks hoặc Slack Web API. Trạng thái channel có thể thay đổi sau khi cấu hình: quản trị viên đổi tên, lưu trữ channel hoặc xóa bot khỏi channel. Nếu hệ thống chỉ lưu tên hiển thị hoặc tiếp tục retry khi quyền truy cập đã mất, cảnh báo có thể bị thất lạc hoặc gửi nhầm nơi.

Nguyên tắc định tuyến là lưu `channel_id` làm định danh chính, lưu tên channel như metadata để hiển thị, và kiểm tra trạng thái khi gửi thất bại. Đổi tên thường không làm thay đổi channel ID. Channel bị lưu trữ hoặc bot mất quyền truy cập cần được xử lý như một thay đổi trạng thái của route, không phải lỗi mạng tạm thời.

## Channel ID và tên channel có vòng đời khác nhau

Tên như `#production-alerts` giúp con người nhận biết đích gửi. Slack có thể cho phép đổi tên channel; ID của conversation vẫn là định danh dùng trong Web API. Do đó, route đã lưu bằng channel ID tiếp tục trỏ đến cùng conversation sau khi đổi tên. Tên cũ trong cấu hình hoặc giao diện chỉ trở thành metadata lỗi thời.

| Dữ liệu | Vai trò trong định tuyến | Cách quản lý |
| --- | --- | --- |
| `channel_id` | Khóa định danh conversation để gọi `chat.postMessage` | Lưu làm khóa chính, không suy ra từ tên và không tự thay đổi khi channel đổi tên |
| `channel_name` | Nhãn dễ đọc cho quản trị viên và log | Làm mới khi nhận được metadata mới; không dùng làm khóa gửi |
| `team_id` | Workspace chứa installation và route | Lưu cùng channel ID để không nhầm giữa nhiều workspace |
| `is_archived` | Cho biết channel đã được lưu trữ hay chưa, nếu metadata API trả về | Dùng để đánh dấu route không còn nhận cảnh báo mới |
| `is_member` | Cho biết bot có tham gia channel hay không, nếu metadata API trả về | Dùng để phát hiện thay đổi membership và chọn quy trình khôi phục phù hợp |

Không tìm channel thay thế chỉ bằng cách so khớp tên. Tên channel có thể được đổi, tái sử dụng hoặc tồn tại ở workspace khác. Nếu route trỏ đến ID cũ mà channel không còn hợp lệ, cần xác minh với người sở hữu route trước khi thay đích.

## Xử lý khi channel đổi tên

Khi channel được đổi tên, channel ID vẫn là định danh conversation. Nếu ứng dụng gửi bằng ID đã lưu, lời gọi `chat.postMessage` vẫn hướng tới channel đó, miễn là channel còn hoạt động và token có quyền gửi.

Để cập nhật tên hiển thị, ứng dụng có thể:

1. Nhận sự kiện đổi tên channel nếu Slack app đã đăng ký subscription và có quyền nhận sự kiện phù hợp.
2. Đọc lại metadata channel bằng `conversations.info` với channel ID đã lưu.
3. Cập nhật trường tên hiển thị trong route store, giữ nguyên channel ID và workspace context.

Event giúp cập nhật gần thời gian thực nhưng không nên là nguồn đồng bộ duy nhất. Event có thể bị bỏ lỡ khi endpoint gián đoạn, subscription thay đổi hoặc app không còn nhận được event. Với hệ thống quan trọng, nên có tác vụ đối soát định kỳ hoặc làm mới metadata khi gửi gặp lỗi.

Ví dụ dữ liệu route sau khi đổi tên:

```yaml
notification:
  slack:
    routes:
      production-critical:
        team-id: T0123456789
        channel-id: C0123456789
        channel-name: production-incidents
```

Trong ví dụ, `channel-id` giữ nguyên; chỉ `channel-name` được cập nhật theo metadata mới. Tên channel trong cấu hình không cần dấu `#`, vì đây là nhãn hiển thị chứ không phải giá trị truyền cho API.

## Xử lý khi channel bị lưu trữ

Channel đã lưu trữ không còn là đích gửi hợp lệ cho cảnh báo mới. Khi Slack trả lỗi cho biết channel đã được lưu trữ, hoặc metadata cho thấy `is_archived` là `true`, ứng dụng nên ngừng gửi vào route đó. Retry liên tục không thể làm channel tự hoạt động trở lại.

Để phát hiện trạng thái, có thể dùng `conversations.info` với channel ID đã lưu nếu token và scope cho phép. Khi cần đối soát danh sách, `conversations.list` hỗ trợ tùy chọn `exclude_archived`; đặt tùy chọn phù hợp nếu quy trình cần nhìn thấy cả channel đã lưu trữ. Việc đọc metadata vẫn phụ thuộc scope, loại channel và quyền của installation.

Quy trình xử lý nên gồm:

1. Đánh dấu route ở trạng thái `ARCHIVED` hoặc `DISABLED` trong cấu hình định tuyến.
2. Ghi nhận channel ID, workspace, mã lỗi Slack và thời điểm phát hiện; không ghi token hoặc webhook URL.
3. Thông báo cho người sở hữu route qua kênh vận hành phù hợp để xác nhận channel thay thế.
4. Chỉ cập nhật route sang channel ID mới sau khi người có thẩm quyền xác nhận đích nhận.
5. Nếu channel được unarchive, kiểm tra lại metadata, quyền gửi và thử nghiệm trước khi bật route.

Không tự chuyển sang channel có tên gần giống hoặc channel mới được tạo cùng tên. Channel mới có ID khác, có thể có thành viên và chính sách truy cập khác. Cảnh báo production chuyển sang đích mới cần được người sở hữu nghiệp vụ phê duyệt.

## Xử lý khi bot hoặc app bị xóa khỏi channel

Việc xóa bot khỏi channel làm thay đổi membership của bot. Token của app có thể vẫn hợp lệ và app vẫn được cài trong workspace, nhưng bot không còn là thành viên channel đó. Với channel riêng tư, bot cần được mời lại để tham gia và gửi tin theo cơ chế thông thường.

Với channel công khai, scope `chat:write.public` có thể cho phép bot gửi mà không cần tham gia channel. Tuy nhiên, không nên tự động dùng scope này để bỏ qua một thay đổi membership do quản trị viên hoặc thành viên thực hiện. Hãy xác minh chính sách của workspace và ý định của người sở hữu channel trước khi tiếp tục gửi. Nếu bot cần hiện diện trong channel, nhận event hoặc truy cập các chức năng phụ thuộc membership, cần mời bot vào lại.

Phân biệt ba trường hợp:

| Trường hợp | Dấu hiệu thường gặp | Hướng xử lý |
| --- | --- | --- |
| Bot bị xóa khỏi channel | Lời gọi có thể trả `not_in_channel`; token vẫn có thể xác thực được | Kiểm tra membership; yêu cầu mời bot lại hoặc xác nhận chính sách gửi không tham gia cho public channel |
| Channel bị lưu trữ | Metadata có `is_archived: true` hoặc API trả lỗi channel đã lưu trữ | Tạm dừng route; chờ unarchive hoặc phê duyệt channel thay thế |
| Slack app bị gỡ cài đặt khỏi workspace | Token có thể bị thu hồi hoặc không còn hợp lệ; app không còn installation hoạt động | Thực hiện lại quy trình cài đặt/OAuth, cấp quyền và cập nhật credential theo quy trình vận hành |

`chat:write.public` chỉ áp dụng cho channel công khai và không thay thế quyền truy cập channel riêng tư. Nó cũng không khôi phục installation đã bị gỡ cài đặt, không làm token bị thu hồi hợp lệ trở lại và không cấp quyền vượt qua chính sách quản trị của workspace.

## Phân loại lỗi gửi và quyết định phục hồi

Không nên coi mọi lỗi `chat.postMessage` là lỗi tạm thời. Mã lỗi giúp chọn hành động tiếp theo:

| Lỗi hoặc tín hiệu | Diễn giải có thể có | Hành động |
| --- | --- | --- |
| `not_in_channel` | Bot không còn tham gia channel hoặc chưa được mời | Kiểm tra `is_member`/membership và loại channel; yêu cầu mời lại nếu cần |
| `is_archived` | Channel đã được lưu trữ | Đánh dấu route không hoạt động và yêu cầu xác nhận đích thay thế hoặc unarchive |
| `channel_not_found` | ID sai, channel không khả dụng với installation, hoặc channel thuộc workspace khác | Xác minh channel ID và `team_id`; không tự chọn channel khác theo tên |
| `missing_scope` | Token/installation chưa có scope cần thiết | Rà soát OAuth scopes và hoàn tất cài đặt lại app nếu cần |
| `invalid_auth` hoặc `token_revoked` | Token không hợp lệ hoặc đã bị thu hồi, có thể do app bị gỡ cài đặt | Dừng gửi, kiểm tra installation và quy trình OAuth/secret store |
| HTTP `429` | Slack đang giới hạn tốc độ | Chờ theo `Retry-After`, sau đó retry có giới hạn |
| Timeout hoặc lỗi mạng | Chưa rõ Slack đã nhận tin hay chưa | Retry có kiểm soát và dùng correlation/idempotency ở tầng ứng dụng để giảm gửi trùng |

Một số lỗi có thể khác nhau tùy phương thức API, loại token và trạng thái workspace. Hãy lưu mã lỗi Slack thực tế và kiểm tra metadata trước khi quyết định phục hồi. Nếu API trả lỗi quyền hoặc đích không hợp lệ, không đưa yêu cầu vào vòng retry liên tục.

## Mô hình trạng thái route trong ứng dụng

Một route thông báo nên có trạng thái để tầng gửi quyết định có được phép phát cảnh báo hay không. Ví dụ:

```text
ACTIVE
  | channel renamed
  v
ACTIVE (refresh display metadata)

ACTIVE -- channel archived --> ARCHIVED
ACTIVE -- bot removed ------> MEMBERSHIP_REVIEW
ACTIVE -- app uninstalled --> INSTALLATION_INVALID

ARCHIVED -------------> ACTIVE (after unarchive + validation)
MEMBERSHIP_REVIEW ----> ACTIVE (after approved re-invite/policy check)
INSTALLATION_INVALID -> ACTIVE (after reinstall + credential refresh)
```

`channel renamed` chỉ làm mới metadata; route vẫn hoạt động với channel ID cũ. `ARCHIVED`, `MEMBERSHIP_REVIEW` và `INSTALLATION_INVALID` là các trạng thái cần hành động cụ thể trước khi cho phép gửi tiếp. Tên trạng thái là quy ước nội bộ của ứng dụng, không phải giá trị Slack API.

Có thể biểu diễn route bằng một value object:

```java
public enum SlackRouteStatus {
    ACTIVE,
    ARCHIVED,
    MEMBERSHIP_REVIEW,
    INSTALLATION_INVALID,
    DISABLED
}

public record SlackRoute(
    String teamId,
    String channelId,
    String channelName,
    SlackRouteStatus status
) {}
```

Trước khi gửi, route resolver kiểm tra trạng thái và chỉ trả route `ACTIVE`. Nếu gửi thất bại, adapter phân loại mã lỗi, cập nhật trạng thái thích hợp và phát tín hiệu vận hành. Việc cập nhật trạng thái cần có kiểm soát đồng thời để một lần gửi lỗi không ghi đè lên thay đổi cấu hình mới hơn.

## Ví dụ kiểm tra metadata bằng Slack Java SDK

Ứng dụng có thể đọc metadata của channel đã cấu hình trước khi kích hoạt lại route hoặc khi cần làm rõ lỗi gửi:

```java
ConversationInfoResponse info = methods.conversationsInfo(request -> request
    .channel(route.channelId()));

if (!info.isOk()) {
    throw new IllegalStateException("Cannot inspect Slack channel: " + info.getError());
}

Conversation channel = info.getChannel();
if (channel.isArchived()) {
    routeStore.markArchived(route.channelId());
} else {
    routeStore.refreshDisplayName(route.channelId(), channel.getName());
}
```

Đây là ví dụ minh họa; tên lớp hoặc accessor cụ thể có thể thay đổi theo phiên bản Slack Java SDK. Trong triển khai thật, cần xử lý ngoại lệ mạng/API, kiểm tra response trước khi truy cập metadata và chỉ cập nhật trường tên khi response có giá trị. `conversations.info` cần scope đọc phù hợp và chỉ trả thông tin trong phạm vi installation có thể truy cập. Nếu không đọc được metadata, giữ route ở trạng thái cần kiểm tra thay vì đoán channel còn hoạt động.

## Không tự động gửi sang channel thay thế

Khi một route không còn hoạt động, ứng dụng có thể ghi cảnh báo nội bộ hoặc đưa thông báo vào hàng đợi chờ xử lý. Không nên tự tìm channel có tên giống nhất, dùng channel mặc định của workspace hoặc chuyển sang DM của người vận hành mà không có chính sách được phê duyệt. Việc thay đổi người nhận có thể làm lộ thông tin sự cố hoặc bỏ sót nhóm chịu trách nhiệm.

Nếu tổ chức có cấu hình fallback được phê duyệt, hãy biểu diễn fallback bằng channel ID rõ ràng, workspace context, chủ sở hữu và điều kiện kích hoạt. Ghi log route ban đầu, route thay thế và lý do chuyển để có thể kiểm toán. Với cảnh báo có dữ liệu nhạy cảm, fallback phải tuân thủ cùng chính sách phân quyền và phân loại dữ liệu.

## Kiểm thử các thay đổi vòng đời channel

Kiểm thử trong workspace thử nghiệm để xác nhận ứng dụng phản ứng đúng với các tình huống sau:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Channel được đổi tên | Gửi bằng channel ID cũ vẫn tới đúng conversation; metadata tên được làm mới |
| Event đổi tên bị bỏ lỡ | Lần đối soát hoặc refresh metadata cập nhật tên mà không thay ID |
| Channel bị lưu trữ | Route được đánh dấu không hoạt động; không retry gửi liên tục |
| Channel được unarchive | Route chỉ hoạt động lại sau khi kiểm tra trạng thái và quyền |
| Bot bị xóa khỏi channel riêng tư | Phát hiện `not_in_channel`; chờ mời bot lại trước khi gửi |
| Bot không tham gia public channel nhưng có `chat:write.public` | Chỉ gửi theo chính sách route đã được phê duyệt |
| App bị gỡ cài đặt khỏi workspace | Phát hiện credential/installation không hợp lệ; yêu cầu cài đặt lại và cập nhật secret |
| Route trỏ tới channel ID thuộc workspace khác | Từ chối gửi và yêu cầu sửa cấu hình |
| Route bị vô hiệu hóa trong lúc có cảnh báo đến | Tầng gửi kiểm tra trạng thái mới nhất trước khi phát tin |
| Timeout sau khi Slack có thể đã nhận tin | Retry có kiểm soát và giảm nguy cơ gửi trùng |

Nên có kiểm thử tích hợp với Slack workspace thử nghiệm và kiểm thử đơn vị cho route state machine. Kiểm thử đơn vị cần xác minh mỗi mã lỗi dẫn đến đúng trạng thái, không gửi fallback ngoài allowlist và không retry lỗi cấu hình. Kiểm thử tích hợp cần xác nhận hành vi thật của token, scope và quyền trong workspace.

## Nguyên tắc vận hành

- Dùng channel ID làm khóa định tuyến; lưu channel name chỉ để hiển thị.
- Gắn channel ID với `team_id` hoặc installation context để tránh nhầm workspace.
- Đổi tên channel chỉ cập nhật metadata; không tạo route mới nếu ID không đổi.
- Channel bị lưu trữ phải được tạm dừng; chỉ bật lại sau khi xác minh trạng thái.
- Khi bot bị xóa khỏi channel, xác minh membership và ý định của người quản lý; không tự động vượt qua thay đổi bằng scope rộng.
- Phân biệt bot bị xóa khỏi channel với Slack app bị gỡ cài đặt khỏi workspace.
- Không tự chọn channel thay thế theo tên; yêu cầu phê duyệt và lưu ID đích mới.
- Xử lý lỗi quyền và lỗi trạng thái như lỗi cấu hình; chỉ retry lỗi tạm thời theo chính sách có giới hạn.
- Theo dõi route bị vô hiệu hóa, thời gian chờ xử lý, tỷ lệ gửi thất bại và số cảnh báo bị giữ lại.

Quản lý vòng đời channel theo ID và trạng thái giúp hệ thống Java/Spring duy trì định tuyến đáng tin cậy khi workspace thay đổi. Channel đổi tên có thể tiếp tục dùng cùng route; channel bị lưu trữ, bot bị xóa hoặc app bị gỡ cài đặt cần được xác minh và khôi phục theo quy trình có kiểm soát để cảnh báo luôn đến đúng người nhận.
