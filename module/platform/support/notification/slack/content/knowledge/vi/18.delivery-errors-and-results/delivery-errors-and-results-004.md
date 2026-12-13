# `channel_not_found`, `not_in_channel` và `is_archived` của Web API

## Ba lỗi cùng liên quan tới đích gửi nhưng có nguyên nhân khác nhau

Khi ứng dụng Java/Spring gọi Slack Web API để đăng cảnh báo, Slack cần xác định conversation đích và kiểm tra token có quyền thực hiện thao tác trong conversation đó hay không. Ba lỗi `channel_not_found`, `not_in_channel` và `is_archived` đều có thể khiến `chat.postMessage` không tạo được thông điệp, nhưng chúng chỉ ra những vấn đề khác nhau.

- `channel_not_found`: Slack không thể tìm hoặc không cho token truy cập conversation được chỉ định. Nguyên nhân có thể nằm ở ID, workspace, trạng thái tài nguyên hoặc khả năng nhìn thấy channel.
- `not_in_channel`: conversation được nhận diện nhưng bot chưa là thành viên trong khi thao tác yêu cầu bot tham gia.
- `is_archived`: channel đã được lưu trữ và không nhận được thông điệp mới theo thao tác đang gọi.

Phân loại đúng giúp nhóm vận hành sửa đúng cấu hình hoặc quyền. Retry cùng một request không làm channel xuất hiện, không mời bot vào channel và cũng không mở lại channel đã lưu trữ.

```mermaid
flowchart TD
    A[chat.postMessage] --> B{Slack trả ok?}
    B -->|true| C[Lưu channel và ts]
    B -->|false| D{error}
    D -->|channel_not_found| E[Kiểm tra channel ID, workspace và khả năng truy cập]
    D -->|not_in_channel| F[Kiểm tra bot membership và quyền tham gia]
    D -->|is_archived| G[Xác nhận channel đã archive và chọn hướng xử lý]
    E --> H[Sửa đích hoặc quyền rồi thử lại có kiểm soát]
    F --> H
    G --> H
```

## Hiểu phản hồi Slack Web API trước khi chẩn đoán

Với nhiều lỗi ở cấp Slack API method, Slack có thể trả HTTP `200 OK` nhưng JSON chứa `"ok": false` và trường `error`. Vì vậy, kiểm tra HTTP status một mình không đủ để xác định message đã được đăng.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
```

```json
{
  "ok": false,
  "error": "not_in_channel"
}
```

Trong Slack SDK for Java, hãy kiểm tra `response.isOk()` rồi mới đọc `response.getError()` khi thất bại:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(messageText)
);

if (!response.isOk()) {
    handleSlackError(response.getError(), workspaceId, channelId);
    return;
}

deliveryRepository.markSent(
    eventId,
    response.getChannel(),
    response.getTs()
);
```

Chỉ đánh dấu `SENT` khi `ok` là `true` và đã lưu được các trường kết quả cần thiết. Không lưu `channel` hoặc `ts` giả định khi Slack trả `ok: false`.

HTTP `429`, lỗi HTTP `5xx`, lỗi kết nối và timeout cần được xử lý ở lớp transport/API tương ứng. Chúng không đồng nghĩa với ba lỗi đích gửi đang học. Đặc biệt, HTTP `429` cần tuân thủ `Retry-After`; `channel_not_found`, `not_in_channel` và `is_archived` thường cần thay đổi cấu hình hoặc quyền trước khi gửi lại.

## `channel_not_found`: Slack không tìm thấy hoặc token không truy cập được đích

`channel_not_found` cho biết Slack không thể phân giải conversation được truyền vào theo ngữ cảnh của request. Không nên diễn giải mã lỗi này đơn giản là “channel đã bị xóa”. Có nhiều nguyên nhân cần kiểm tra.

### Các nguyên nhân thường gặp

1. **Channel ID sai hoặc bị cắt:** ứng dụng truyền nhầm ID, dùng ID của môi trường khác hoặc lưu giá trị không đầy đủ.
2. **Token thuộc workspace khác:** channel ID được lấy từ workspace A nhưng token thuộc installation của workspace B.
3. **Channel không còn tồn tại hoặc không còn khả dụng:** channel đã bị xóa hoặc trạng thái của nó thay đổi.
4. **Channel riêng tư mà token không có quyền nhìn thấy:** Slack có thể không tiết lộ sự tồn tại của private channel cho token không có quyền truy cập. Tùy API method và ngữ cảnh, vấn đề visibility có thể biểu hiện thành `channel_not_found` thay vì một lỗi membership rõ ràng.
5. **Đích được cấu hình bằng tên thay vì ID ổn định:** tên channel có thể thay đổi, trùng giữa workspace hoặc không được phân giải theo cách ứng dụng mong đợi.

Do đó, cần xác minh channel ID, workspace và quyền truy cập cùng lúc. Không chỉ nhìn vào tên `#support-oncall` trong log rồi kết luận channel còn tồn tại.

### Quy trình chẩn đoán

**Bước 1: Kiểm tra nguồn channel ID.** So sánh `channel_id` trong delivery record với cấu hình đã được Slack admin phê duyệt. Không tự dựng ID từ tên channel hoặc cắt chuỗi theo một pattern.

**Bước 2: Kiểm tra workspace của token.** Xác minh Slack app installation và credential được chọn đúng workspace. Trong hệ thống multi-workspace, lookup credential nên dựa trên workspace của delivery, không lấy một bot token mặc định cho mọi tenant.

**Bước 3: Xác minh channel bằng một danh tính có quyền.** Nếu ứng dụng đã có scope đọc phù hợp, có thể dùng API thông tin conversation như `conversations.info` để kiểm tra đích. Nếu token hiện tại không có quyền nhìn thấy private channel, việc API không tìm thấy channel chưa chứng minh channel đã bị xóa. Nhờ Slack admin hoặc thành viên có quyền xác nhận channel tồn tại và trạng thái.

**Bước 4: Kiểm tra cấu hình đích sau thay đổi workspace.** Nếu app được cài lại, chuyển môi trường hoặc thêm workspace mới, xác minh channel ID được lưu cùng đúng workspace. Không dùng channel ID staging trong production.

### Ví dụ cấu hình đích an toàn

Nên lưu khóa định tuyến nội bộ và ID Slack riêng biệt:

```yaml
notifications:
  slack:
    destinations:
      support-oncall:
        workspace-id: ${SLACK_SUPPORT_WORKSPACE_ID}
        channel-id: ${SLACK_SUPPORT_ONCALL_CHANNEL_ID}
```

`support-oncall` là tên logic do ứng dụng quản lý; `channel-id` là ID Slack được cấu hình. Trước khi gửi, kiểm tra installation đang hoạt động và workspace ID của destination khớp workspace ID của token. Không đưa giá trị `channel-id` do request người dùng gửi lên trực tiếp vào lời gọi Slack nếu chưa qua registry và chính sách định tuyến.

### Hướng xử lý

- Nếu ID sai, sửa registry hoặc cấu hình triển khai rồi thử lại delivery đang chờ.
- Nếu token thuộc workspace khác, sửa bước chọn installation/credential.
- Nếu channel đã bị xóa hoặc thay thế, yêu cầu owner/admin cung cấp đích mới và phê duyệt audience.
- Nếu private channel không hiển thị với bot, xác minh membership và chính sách trước khi quyết định mời bot.
- Nếu chưa xác định được channel có tồn tại hay không, giữ delivery ở trạng thái cần can thiệp; không tự chuyển sang `#general` hoặc một channel công khai.

## `not_in_channel`: bot chưa tham gia conversation

`not_in_channel` thường có nghĩa bot token đang gọi một thao tác yêu cầu bot là thành viên của channel, nhưng bot chưa tham gia channel đó. Khác với `channel_not_found`, Slack đã nhận diện conversation trong ngữ cảnh request nhưng điều kiện membership chưa được đáp ứng.

### Vì sao bot cần tham gia channel

Với `chat.postMessage`, bot thường cần là thành viên của channel đích để đăng thông điệp. Việc app đã được cài vào workspace hoặc token có `chat:write` không tự động thêm bot vào tất cả channel.

Ba khái niệm phải tách biệt:

- `chat:write` cho phép bot token gọi thao tác đăng thông điệp trong phạm vi quyền được Slack cho phép.
- Membership cho biết bot có tham gia conversation hay không.
- Chính sách workspace quyết định ai được cài app, mời bot và cho phép tích hợp hoạt động ở đâu.

Một bot có `chat:write` nhưng chưa được mời vào private channel vẫn có thể bị từ chối. Thêm scope không tự biến bot thành thành viên.

### Public channel và `chat:write.public`

Slack có scope `chat:write.public` cho bot token để đăng vào public channel mà bot chưa tham gia, trong phạm vi Slack hỗ trợ. Đây là quyền bổ sung, cần được phê duyệt và cấp qua quy trình OAuth installation phù hợp.

Scope này có giới hạn:

- Chỉ áp dụng cho public channel.
- Không cho bot truy cập hoặc đăng vào private channel mà bot chưa tham gia.
- Không cấp quyền đọc lịch sử hoặc biến bot thành thành viên channel.
- Không ghi đè chính sách quản trị workspace.

Nếu nghiệp vụ cần bot tham gia public channel, có thể dùng quy trình mời hoặc API tham gia public channel với scope phù hợp theo tài liệu Slack hiện hành. Nếu channel là private, thành viên có quyền phải mời bot vào channel. Không dùng `chat:write.public` như cách xử lý `not_in_channel` cho private channel.

### Quy trình xử lý `not_in_channel`

1. Xác minh `channel_id` và workspace đích chính xác.
2. Xác minh token là bot token của đúng app installation.
3. Xác định channel là public hay private bằng cấu hình hoặc thông tin từ admin có quyền.
4. Với private channel, yêu cầu thành viên có quyền mời bot theo quy trình workspace.
5. Với public channel, quyết định dùng membership thông thường hay scope `chat:write.public` dựa trên yêu cầu thực tế và phê duyệt admin.
6. Sau khi quyền thay đổi, kiểm thử gửi một message an toàn trong channel staging hoặc theo quy trình đã duyệt.
7. Chỉ đưa delivery lỗi trở lại hàng đợi sau khi membership/scope đã được xác minh.

Không gọi API tham gia channel một cách tự động cho mọi lỗi. Việc tự join có thể mở rộng sự hiện diện của bot ngoài phạm vi đã được phê duyệt. Hãy để cấu hình định tuyến và chính sách tổ chức quyết định bot có được phép tham gia channel đó hay không.

## `is_archived`: channel đã được lưu trữ

`is_archived` cho biết channel đích đã được archive. Channel đã lưu trữ không phải đích hợp lệ để đăng thông báo mới qua thao tác đang gọi.

Channel có thể được lưu trữ khi nhóm kết thúc dự án, đóng một incident hoặc thay đổi cấu trúc vận hành. Nếu ứng dụng vẫn giữ channel ID cũ trong registry, các delivery mới có thể tiếp tục gửi tới đích không còn hoạt động.

### Phân biệt archive với lỗi membership

`is_archived` chỉ ra trạng thái channel; `not_in_channel` chỉ ra điều kiện tham gia của bot. Mời bot vào một channel đã archive không giải quyết trạng thái archive. Tương tự, unarchive channel không tự động đảm bảo bot đã tham gia hoặc token có scope cần thiết.

Một channel có thể đồng thời có nhiều vấn đề về cấu hình hoặc quyền. Hãy xử lý theo từng phản hồi và xác minh trạng thái thực tế, không giả định chỉ có một thuộc tính duy nhất cần sửa.

### Hướng xử lý

- Xác nhận channel đã archive với owner/admin hoặc API thông tin conversation nếu token có scope truy cập.
- Xác định archive là chủ ý hay do thao tác nhầm.
- Nếu channel cần tiếp tục nhận cảnh báo, yêu cầu owner/admin unarchive theo chính sách Slack và tổ chức.
- Nếu channel đã kết thúc vòng đời, cập nhật destination registry sang channel thay thế đã được phê duyệt.
- Nếu thông báo chỉ còn giá trị lịch sử, có thể đánh dấu delivery không còn cần gửi thay vì chuyển sang một đích khác.

Không tự động unarchive channel hoặc gửi sang channel gần giống tên. Việc đổi đích có thể làm lộ thông tin cho audience không phù hợp. Đặc biệt, không fallback sang `#general` khi đích on-call bị archive.

## So sánh nhanh ba lỗi

| Error | Slack đang báo điều gì? | Cần kiểm tra trước tiên | Cách khắc phục điển hình |
|---|---|---|---|
| `channel_not_found` | Không tìm thấy hoặc token không thể truy cập conversation | Channel ID, workspace của token, trạng thái và visibility | Sửa ID/installation hoặc xác minh quyền nhìn thấy channel |
| `not_in_channel` | Bot chưa là thành viên trong khi thao tác yêu cầu membership | Bot identity, loại channel, membership | Mời bot vào channel; với public channel có thể đánh giá `chat:write.public` |
| `is_archived` | Channel đã được lưu trữ | Trạng thái archive và chủ sở hữu channel | Unarchive theo phê duyệt hoặc chuyển sang destination mới đã duyệt |

Mã lỗi là tín hiệu chẩn đoán, không phải bằng chứng đầy đủ về toàn bộ trạng thái workspace. Với private channel, Slack có thể hạn chế thông tin mà token không có quyền truy cập nhìn thấy. Nếu kết quả còn mơ hồ, cần nhờ admin xác minh thay vì thử nhiều token hoặc scope tùy tiện.

## Thiết kế bộ phân loại lỗi trong Java/Spring

Nên ánh xạ lỗi Slack sang các nhóm nội bộ để retry scheduler và dashboard vận hành hiểu phải làm gì.

Ví dụ enum:

```java
public enum SlackDeliveryFailure {
    DESTINATION_UNKNOWN,
    BOT_NOT_IN_CHANNEL,
    CHANNEL_ARCHIVED,
    AUTH_OR_SCOPE,
    RATE_LIMITED,
    TRANSIENT_API_FAILURE,
    INVALID_PAYLOAD,
    UNKNOWN
}
```

Hàm phân loại response có thể như sau:

```java
public SlackDeliveryFailure classifySlackError(String error) {
    if (error == null) {
        return SlackDeliveryFailure.UNKNOWN;
    }

    return switch (error) {
        case "channel_not_found" -> SlackDeliveryFailure.DESTINATION_UNKNOWN;
        case "not_in_channel" -> SlackDeliveryFailure.BOT_NOT_IN_CHANNEL;
        case "is_archived" -> SlackDeliveryFailure.CHANNEL_ARCHIVED;
        case "missing_scope", "invalid_auth", "token_revoked" ->
            SlackDeliveryFailure.AUTH_OR_SCOPE;
        case "invalid_blocks", "msg_too_long", "no_text" ->
            SlackDeliveryFailure.INVALID_PAYLOAD;
        default -> SlackDeliveryFailure.UNKNOWN;
    };
}
```

HTTP `429` thường được phân loại từ HTTP status và header ở lớp SDK/transport, không nên phụ thuộc vào switch của JSON `error` này. Tương tự, `5xx`, `IOException` và timeout cần nhánh xử lý riêng. Các mã lỗi trong ví dụ không phải danh sách đầy đủ; hãy bổ sung theo method Slack đang dùng.

### Không retry lỗi đích gửi như lỗi tạm thời

Một policy đơn giản:

| Nhóm nội bộ | Trạng thái delivery gợi ý | Retry tự động? |
|---|---|---|
| `DESTINATION_UNKNOWN` | `FAILED_CONFIGURATION` hoặc `NEEDS_ADMIN` | Không, chờ sửa destination/installation |
| `BOT_NOT_IN_CHANNEL` | `BLOCKED_PERMISSION` | Không, chờ membership hoặc scope được phê duyệt |
| `CHANNEL_ARCHIVED` | `BLOCKED_DESTINATION` | Không, chờ xác nhận unarchive hoặc destination thay thế |
| `AUTH_OR_SCOPE` | `BLOCKED_CREDENTIAL` | Không, chờ sửa credential/authorization |
| `RATE_LIMITED` | `RETRY_WAIT` | Có, sau `Retry-After` |
| `TRANSIENT_API_FAILURE` | `RETRY_WAIT` hoặc `UNKNOWN` | Có giới hạn, có đối soát khi kết quả chưa rõ |
| `INVALID_PAYLOAD` | `FAILED_PERMANENT` | Không gửi lại payload không đổi |

Sau khi admin sửa quyền hoặc destination, có thể chuyển delivery bị chặn về `PENDING` bằng thao tác có audit. Không để một scheduler tự retry liên tục mọi bản ghi `BLOCKED_PERMISSION`; điều đó chỉ tạo log và request lặp.

## Log và thông tin cần thu thập khi chẩn đoán

Log nên giúp vận hành xác định đúng workspace, đích và loại lỗi mà không làm lộ credential hoặc nội dung nhạy cảm.

Nên ghi:

- Event ID/correlation ID của hệ thống nguồn.
- Slack API method, workspace ID và channel ID đã được phép ghi nhận.
- Loại token ở mức `BOT` hoặc `USER`, không ghi giá trị token.
- Mã `error` nguyên dạng do Slack trả về.
- Delivery status, attempt count và thời điểm lỗi.
- Người hoặc nhóm chịu trách nhiệm xử lý cấu hình nếu đã xác định.

Không ghi bot token, user token, Signing Secret, Incoming Webhook URL, header `Authorization` hoặc toàn bộ payload chứa dữ liệu khách hàng. Với private channel, hạn chế hiển thị tên channel trong dashboard nếu người xem không có quyền biết channel đó tồn tại.

Một bản ghi vận hành minh họa:

```text
event_id: evt-7f2a91
workspace_id: T01234567
channel_id: C0123456789
method: chat.postMessage
token_type: BOT
error: not_in_channel
delivery_status: BLOCKED_PERMISSION
attempt_count: 1
```

Thông tin này đủ để nhóm vận hành bắt đầu điều tra mà không cần hiển thị credential hoặc nội dung message.

## Kiểm thử ba lỗi bằng workspace staging

Nên tạo Slack app và channel thử nghiệm riêng để kiểm tra từng điều kiện. Không thử bằng cách đăng vào channel production hoặc tự ý archive/unarchive channel vận hành.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Truyền channel ID không tồn tại | Có lỗi đích phù hợp; delivery không được đánh dấu `SENT` |
| Token thuộc workspace A nhưng channel ID thuộc workspace B | Không gửi nhầm; phát hiện workspace/installation mismatch |
| Bot không có quyền nhìn thấy private channel | Không kết luận channel đã bị xóa; yêu cầu admin xác minh |
| Bot nhìn thấy channel nhưng chưa tham gia | Nhận diện `not_in_channel`; không retry liên tục |
| Bot đã tham gia channel và có scope phù hợp | `chat.postMessage` có thể thành công nếu workspace cho phép |
| Bot chưa tham gia public channel, không có `chat:write.public` | Kiểm tra membership hoặc scope; thao tác có thể bị từ chối |
| Bot chưa tham gia public channel, được cấp `chat:write.public` | Có thể đăng nếu scope được cấp và chính sách workspace cho phép |
| Bot chưa tham gia private channel nhưng có `chat:write.public` | Không được coi scope này là quyền truy cập private channel |
| Channel đã archive | Nhận diện `is_archived`; không retry cùng destination |
| Channel được unarchive sau phê duyệt | Kiểm tra lại membership và gửi một delivery thử nghiệm |
| Channel được thay bằng destination mới | Chỉ gửi tới đích mới sau khi registry và audience được phê duyệt |
| HTTP 429 trong lúc thử nghiệm | Tuân thủ `Retry-After`; không nhầm với lỗi channel |

Trong unit test, mock `ChatPostMessageResponse` để kiểm tra ánh xạ `getError()` sang nhóm lỗi. Trong integration test, xác minh workspace, channel và membership bằng app staging. Một bài test không nên phụ thuộc vào channel thật có thể bị admin thay đổi trạng thái ngoài ý muốn.

## Quy trình vận hành khi cảnh báo không gửi được

Khi dashboard báo delivery bị chặn, quy trình nên hướng người xử lý tới đúng hành động:

1. Mở delivery record bằng event ID và xác định workspace cùng destination key.
2. Kiểm tra error code do Slack trả về, không chỉ dựa vào HTTP status.
3. Nếu `channel_not_found`, kiểm tra channel ID, workspace/installation và visibility với admin.
4. Nếu `not_in_channel`, xác nhận channel type và mời bot hoặc xin scope phù hợp theo chính sách.
5. Nếu `is_archived`, xác nhận channel có chủ ý archive hay không; yêu cầu unarchive hoặc cập nhật destination đã phê duyệt.
6. Sau khi thay đổi, gửi một thông điệp kiểm thử an toàn và xác nhận `ok=true`.
7. Chỉ replay các delivery đang chờ sau khi nguyên nhân đã được khắc phục; giữ event ID để tránh tạo bản ghi trùng.
8. Ghi audit người thay đổi destination hoặc quyền và thời điểm replay.

Nếu thông báo khẩn cấp đang bị chặn, hệ thống có thể cần kênh dự phòng đã được phê duyệt trước, chẳng hạn pager hoặc hệ thống on-call khác. Không tự chọn một Slack channel bất kỳ làm fallback. Fallback cũng phải có audience, quyền và quy trình kiểm thử riêng.

## Checklist trước khi phát hành

- [ ] Destination registry lưu channel ID cùng workspace ID.
- [ ] Credential được chọn theo đúng Slack app installation/workspace.
- [ ] Không dùng tên channel làm khóa định tuyến chính.
- [ ] `response.isOk()` được kiểm tra và `getError()` được phân loại.
- [ ] `channel_not_found` dẫn tới kiểm tra ID, workspace, trạng thái và visibility.
- [ ] `not_in_channel` dẫn tới kiểm tra membership; `chat:write.public` chỉ được cân nhắc cho public channel.
- [ ] Private channel được mời bot theo chính sách, không dùng scope public để bỏ qua membership.
- [ ] `is_archived` dẫn tới xác minh archive và quyết định destination có phê duyệt.
- [ ] Không tự fallback sang channel công khai hoặc `#general`.
- [ ] Lỗi cấu hình/quyền không bị retry liên tục.
- [ ] HTTP 429 và lỗi transport có policy riêng.
- [ ] Log có event ID, workspace/channel ID và error code nhưng không có token/secret.
- [ ] Unit test và integration test bao phủ cả ba lỗi trong workspace staging.

## Kết luận

`channel_not_found`, `not_in_channel` và `is_archived` đều chặn việc đăng thông báo nhưng yêu cầu cách khắc phục khác nhau. `channel_not_found` cần kiểm tra channel ID, workspace và khả năng token nhìn thấy đích; `not_in_channel` cần xác minh bot membership và chỉ cân nhắc `chat:write.public` cho public channel; `is_archived` cần xác nhận trạng thái archive và quyết định unarchive hoặc thay destination theo phê duyệt. Trong Java/Spring, hãy kiểm tra `response.isOk()`, phân loại `getError()`, lưu trạng thái bị chặn và chỉ replay sau khi nguyên nhân được sửa. Không retry mù quáng hoặc chuyển cảnh báo sang channel khác vì có thể vừa tạo nhiễu vừa làm lộ dữ liệu.
