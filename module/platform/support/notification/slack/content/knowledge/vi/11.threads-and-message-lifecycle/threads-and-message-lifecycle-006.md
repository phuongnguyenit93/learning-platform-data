# Xóa tin bằng `chat.delete` theo danh tính và quyền tương ứng

## `chat.delete` xóa thông điệp dưới danh tính của token gọi API

Slack Web API cung cấp phương thức `chat.delete` để xóa một thông điệp trong conversation. Với ứng dụng Java/Spring, lời gọi này phải xác định đúng channel và timestamp của thông điệp, đồng thời dùng token có quyền phù hợp. Slack đánh giá thao tác theo danh tính mà token đại diện; có scope gửi tin không có nghĩa token được phép xóa mọi thông điệp trong workspace.

Nguyên tắc quan trọng là **token chỉ có thể xóa thông điệp mà danh tính được xác thực có quyền xóa**. Trong trường hợp thông thường:

- Bot token đại diện cho bot của Slack app. Bot có thể xóa thông điệp do chính bot đó đăng, nếu app còn được cài, token hợp lệ và bot có quyền truy cập conversation.
- User token đại diện cho người dùng đã ủy quyền. Người dùng có thể xóa thông điệp do chính họ đăng theo quyền Slack cấp cho tài khoản đó.
- Một bot token khác hoặc user token của người khác không thể được dùng như quyền quản trị chung để xóa tùy ý thông điệp của thành viên khác bằng `chat.delete`.

Scope OAuth và quyền tác giả là hai điều kiện riêng. `chat:write` là scope thường dùng cho thao tác ghi thông điệp qua Web API, bao gồm `chat.delete`; scope không biến bot thành tác giả của thông điệp do người khác đăng và không thay thế membership hoặc chính sách workspace.

```mermaid
flowchart TD
    A[Ứng dụng yêu cầu xóa message] --> B[Chọn token và workspace]
    B --> C{Token hợp lệ và có chat:write?}
    C -->|Không| D[Lỗi xác thực hoặc missing_scope]
    C -->|Có| E{Danh tính token có quyền xóa message?}
    E -->|Không| F[cant_delete_message hoặc lỗi truy cập]
    E -->|Có| G[POST chat.delete với channel và ts]
    G --> H{Slack API trả ok=true?}
    H -->|Có| I[Ghi nhận đã xóa]
    H -->|Không| J[Phân loại lỗi và xử lý]
```

## Xác định đúng thông điệp cần xóa

`chat.delete` cần hai giá trị chính:

| Tham số | Ý nghĩa |
|---|---|
| `channel` | ID của conversation chứa thông điệp |
| `ts` | Timestamp chính xác của thông điệp cần xóa |

`ts` là giá trị Slack trả về khi đăng thông điệp, ví dụ từ `chat.postMessage`. Hãy lưu nguyên chuỗi timestamp, chẳng hạn `1734000000.000100`; không chuyển thành số dấu phẩy động hoặc làm tròn vì có thể mất độ chính xác và trỏ nhầm thông điệp.

Ví dụ response sau khi gửi:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1734000000.000100",
  "message": {
    "text": "Ticket SUP-4821 đã được tiếp nhận"
  }
}
```

Ứng dụng nên lưu cặp `channel` + `ts` cùng event ID hoặc ID nghiệp vụ trong kho dữ liệu của mình. Nhờ đó, một thao tác thu hồi có thể xác định chính xác thông điệp đã được ứng dụng gửi. Không tìm message bằng cách đoán timestamp từ thời gian nghiệp vụ hoặc dùng timestamp của một message khác.

### Message gốc và reply trong thread

Mỗi message trong thread có timestamp riêng. `thread_ts` của reply trỏ tới message gốc, còn `ts` của reply là timestamp của chính reply đó. Nếu cần xóa một reply, truyền `ts` của reply cùng channel. Nếu cần xóa message gốc, truyền `ts` của message gốc.

Không truyền `thread_ts` thay cho `ts` khi mục tiêu là xóa một reply cụ thể. Trước khi xóa message gốc, cần hiểu ảnh hưởng tới ngữ cảnh thread và các reply theo hành vi Slack hiện hành; kiểm thử trên workspace staging với thread mẫu, không giả định rằng xóa message gốc tương đương xóa riêng một reply. Nếu cần giữ lịch sử trao đổi, cân nhắc cập nhật nội dung hoặc đánh dấu trạng thái thay vì xóa cả điểm bắt đầu của thread.

## Quyền OAuth và danh tính của token

### Bot token

Bot token đại diện cho bot user thuộc Slack app. Nếu ứng dụng đã đăng một cảnh báo bằng bot token, cùng bot identity thường là danh tính dùng để thu hồi thông điệp đó. Bot cần có scope `chat:write`, được cài trong đúng workspace và có quyền truy cập conversation liên quan.

Ví dụ: bot đăng cảnh báo tạm thời vào `#support-oncall` rồi phát hiện cảnh báo được tạo từ dữ liệu sai. Nếu bot vẫn có quyền và thông điệp là do bot đó đăng, ứng dụng có thể gọi `chat.delete` với `channel` và `ts` đã lưu.

### User token

User token đại diện cho người dùng đã cấp quyền cho app. Việc dùng user token không tự nâng quyền của ứng dụng lên quyền quản trị; Slack vẫn đánh giá thao tác theo người dùng đó và scope đã được cấp. Nếu người dùng không phải tác giả message, không nên giả định user token của họ có thể xóa message của người khác.

Đối với hệ thống thông báo tự động, bot token thường là lựa chọn phù hợp hơn vì thông điệp được đăng dưới danh tính bot. Chỉ dùng user token nếu có yêu cầu rõ ràng cần hành động thay mặt người dùng và tổ chức đã chấp thuận mô hình đó. Không lưu token cá nhân của nhân viên như một cách dự phòng để vượt qua lỗi quyền của bot.

### Scope không thay thế quyền tác giả

`chat:write` cho phép token gọi các thao tác ghi được scope hỗ trợ. Tuy nhiên, Slack vẫn kiểm tra danh tính sở hữu message. Khi nhận lỗi `cant_delete_message`, thêm scope hoặc cài lại app không biến một message của người khác thành message của bot. Cần xác minh tác giả thực tế, token đang dùng và quy trình quản trị phù hợp.

Nếu cần quản trị viên xóa nội dung do người khác đăng, hãy dùng quy trình moderation hoặc công cụ quản trị được Slack và tổ chức hỗ trợ cho trường hợp đó. Không coi `chat.delete` là API xóa tùy ý và không đổi token sang một danh tính khác để né quyền tác giả.

## Gọi `chat.delete` bằng Slack SDK for Java

Với Slack SDK for Java, có thể gọi method bằng `MethodsClient`. Ví dụ:

```java
public void deleteMessage(String channelId, String messageTs) {
    ChatDeleteResponse response = methods.chatDelete(request -> request
        .channel(channelId)
        .ts(messageTs)
    );

    if (!response.isOk()) {
        throw new SlackDeleteException(response.getError());
    }
}
```

`methods` được tạo từ token của Slack app hoặc user token đã được cấu hình cho đúng workspace. Không truyền token trong tham số của từng lệnh và không ghi token ra log. Kiểm tra `isOk()` và `getError()`; HTTP request có thể được xử lý ở lớp giao thức nhưng Slack API vẫn trả `ok: false` nếu không thể xóa message.

Ví dụ tạo client với bot token được nạp từ secret store:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);
```

Trong ứng dụng Spring, nên inject client qua bean hoặc gateway để có thể mock khi kiểm thử. Không tạo client bằng token hard-code trong source code hoặc file cấu hình được commit.

## Gọi `chat.delete` bằng HTTP

`chat.delete` là Web API method được gọi bằng HTTP POST tới endpoint Slack:

```http
POST https://slack.com/api/chat.delete
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/json; charset=utf-8
```

```json
{
  "channel": "C0123456789",
  "ts": "1734000000.000100"
}
```

Token trong ví dụ chỉ là placeholder. Trong môi trường thật, lấy credential từ secret manager và bảo đảm HTTP client không ghi header `Authorization` vào log hoặc trace.

Phản hồi thành công thường có dạng:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1734000000.000100"
}
```

Chỉ đánh dấu message đã xóa khi `ok` là `true`. Nếu HTTP status thành công nhưng JSON có `ok: false`, hãy xử lý như thao tác thất bại ở cấp Slack API. Đối với HTTP `429`, đọc `Retry-After` và tuân thủ thời gian chờ; với timeout, kết quả có thể chưa xác định nên cần đối soát trước khi thử lại.

## Phân loại lỗi khi xóa

Không nên retry mọi lỗi giống nhau. Các phản hồi thường gặp cần được phân loại theo nguyên nhân:

| Lỗi hoặc dấu hiệu | Nguyên nhân có thể | Hành động phù hợp |
|---|---|---|
| `cant_delete_message` | Danh tính token không phải tác giả hoặc không có quyền xóa message | Xác minh message author và token; chuyển quy trình moderation nếu cần xóa nội dung của người khác |
| `message_not_found` | Message không tồn tại, đã bị xóa hoặc timestamp không đúng | Kiểm tra `channel` + `ts`; nếu đã xóa, đồng bộ trạng thái local theo chính sách |
| `channel_not_found` | Channel ID sai, thuộc workspace khác hoặc token không truy cập được | Kiểm tra workspace, channel ID và quyền truy cập |
| `not_in_channel` | Bot không tham gia conversation cần truy cập | Xác minh membership và chính sách channel; không retry liên tục |
| `missing_scope` | Token chưa được cấp scope cần thiết | Rà soát `chat:write` và quy trình authorize/reinstall |
| `invalid_auth` hoặc `token_revoked` | Token không hợp lệ hoặc đã bị thu hồi | Kiểm tra secret và trạng thái cài đặt app; không lặp lại request bằng cùng credential |
| HTTP `429` | Rate limit | Chờ theo `Retry-After`, xếp hàng và retry có giới hạn |
| HTTP `5xx` hoặc timeout | Lỗi tạm thời hoặc không nhận được kết quả | Đánh dấu kết quả chưa xác định khi cần; đối soát trước khi gửi lại |

Tên lỗi cụ thể có thể khác theo method hoặc thay đổi theo Slack API. Hãy lưu mã lỗi đã làm sạch, method, workspace, channel ID và timestamp liên quan để chẩn đoán; không ghi token, webhook URL hoặc dữ liệu nhạy cảm.

### Xử lý message đã bị xóa

Nếu ứng dụng nhận `message_not_found`, có thể message đã được người dùng xóa trước đó, ứng dụng đang dùng sai timestamp hoặc channel không đúng. Không nên mặc định mọi trường hợp đều là thành công. Có thể đánh dấu trạng thái local là `ABSENT` hoặc `ALREADY_REMOVED` sau khi xác minh phạm vi lỗi theo phản hồi và chính sách hệ thống.

Việc xóa không phải lúc nào cũng có thể đảo ngược. Nếu cần giữ audit, lưu bản ghi tối thiểu về yêu cầu xóa, người yêu cầu, đối tượng, thời điểm và kết quả trong hệ thống có chính sách lưu giữ phù hợp. Không sao chép nội dung nhạy cảm của message vào audit chỉ để chứng minh thao tác đã xảy ra.

## Thiết kế quy trình xóa an toàn trong Java/Spring

Không nên cho phép bất kỳ service nào gọi `chat.delete` chỉ bằng cách truyền một timestamp tùy ý. Hãy tạo một service có chính sách rõ ràng, chỉ cho phép xóa message mà ứng dụng quản lý hoặc có căn cứ quyền hợp lệ.

Một bản ghi message do ứng dụng gửi có thể lưu:

| Trường | Mục đích |
|---|---|
| `eventId` | Liên kết message với sự kiện nghiệp vụ nguồn |
| `workspaceId` | Xác định workspace mà token phải thuộc về |
| `channelId` | Conversation đã đăng message |
| `messageTs` | Timestamp nguyên dạng Slack trả về |
| `authorType` / `authorId` | Danh tính đã gửi message, ví dụ bot identity |
| `deliveryStatus` | Trạng thái gửi hiện tại |
| `deletionStatus` | Trạng thái yêu cầu xóa và kết quả |
| `requestedBy` | Người hoặc quy trình yêu cầu xóa |
| `deletedAt` | Thời điểm Slack xác nhận xóa thành công |

Khi nhận yêu cầu xóa, service nên:

1. Tải bản ghi message theo ID nội bộ, không nhận `channel` và `ts` tùy ý từ client không tin cậy.
2. Xác minh workspace và Slack identity của token khớp với message đã lưu.
3. Kiểm tra chính sách nghiệp vụ: lý do xóa, trạng thái hiện tại, thời hạn hoặc vai trò được phép yêu cầu.
4. Gọi `chat.delete` bằng channel và timestamp đã lưu.
5. Kiểm tra `ok` trong response và phân loại lỗi trước khi thay đổi trạng thái local.
6. Ghi audit tối thiểu và cập nhật trạng thái `DELETED`, `FAILED` hoặc `UNKNOWN` phù hợp.

Ví dụ service rút gọn:

```java
public void deleteOwnedMessage(String messageRecordId, Actor requester) {
    SlackMessageRecord record = repository.findById(messageRecordId)
        .orElseThrow(MessageRecordNotFoundException::new);

    deletionPolicy.assertCanDelete(requester, record);
    identityPolicy.assertTokenMatchesAuthor(record, slackIdentity);

    ChatDeleteResponse response = methods.chatDelete(request -> request
        .channel(record.channelId())
        .ts(record.messageTs())
    );

    if (!response.isOk()) {
        throw SlackDeleteException.from(response.getError());
    }

    repository.markDeleted(record.id(), Instant.now());
    audit.logDeletion(requester.id(), record.id(), "DELETED");
}
```

Đây là ví dụ về ranh giới trách nhiệm. `deletionPolicy` kiểm tra quyền của người yêu cầu trong ứng dụng; `identityPolicy` xác nhận token Slack đang dùng khớp với tác giả message; Slack vẫn là nơi quyết định thao tác có được phép hay không. Trong triển khai thật, cần xử lý lỗi transport, trạng thái `UNKNOWN`, giao dịch dữ liệu và khả năng request được gửi lặp lại.

### Chống xóa nhầm và xử lý yêu cầu lặp

Xóa là thao tác có thể làm mất ngữ cảnh trao đổi. Nên có chính sách xác định rõ:

- Chỉ xóa thông điệp do hệ thống gửi khi có lý do hợp lệ, chẳng hạn cảnh báo thử nghiệm hoặc nội dung được xác định là sai.
- Không xóa message chỉ vì ticket đã đóng; có thể cập nhật message thành trạng thái hoàn tất để giữ lịch sử xử lý.
- Với hành động nhạy cảm, yêu cầu xác nhận từ người có quyền và ghi lý do xóa.
- Lưu `channel` và `ts` từ response gửi ban đầu để không nhầm message.
- Dùng ID yêu cầu xóa duy nhất hoặc trạng thái local để tránh nhiều worker cùng thực hiện một lệnh.
- Nếu Slack trả `message_not_found`, đối soát trạng thái trước khi coi yêu cầu đã hoàn tất.
- Không retry vô hạn lỗi quyền, scope hoặc channel; chuyển cho người vận hành xử lý.

Nếu request timeout sau khi Slack có thể đã xóa message nhưng response bị mất, đánh dấu `UNKNOWN` rồi kiểm tra trạng thái theo cách phù hợp. Gửi lại ngay có thể trả `message_not_found`; điều đó không nhất thiết có nghĩa thao tác đầu tiên chưa thành công. Cần đối soát để tránh báo cáo sai và không tạo retry loop.

## Xóa message trong thread

Khi hệ thống đăng cập nhật vào thread, mỗi reply có `ts` riêng. Nếu muốn thu hồi một reply cụ thể, lấy timestamp của reply từ response khi gửi hoặc từ bản ghi message của ứng dụng. Không dùng timestamp gốc của thread cho mọi reply.

Trước khi xóa message gốc, đánh giá tác động tới toàn bộ cuộc trao đổi và khả năng người đọc mất điểm tham chiếu. Nếu chỉ cần sửa một cập nhật sai, xóa đúng reply hoặc dùng `chat.update` để thay nội dung theo chính sách. Nếu cần xóa cả chuỗi trao đổi, phải xác định rõ phạm vi và xác minh hành vi Slack hiện hành trên workspace thử nghiệm trước khi thực hiện.

## Kiểm thử quyền và vòng đời xóa

Kiểm thử nên xác minh cả danh tính token và phản hồi API, không chỉ kiểm tra HTTP request đã được gửi.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Bot token có `chat:write` xóa message do chính bot đăng | Slack chấp nhận nếu bot và channel còn hợp lệ |
| Bot token thử xóa message do thành viên khác đăng | Bị từ chối; không đổi token hoặc mở rộng scope để né quyền tác giả |
| User token xóa message do chính người dùng đăng | Thành công nếu scope và quyền truy cập đáp ứng |
| User token thử xóa message của người khác | Bị từ chối theo quyền tác giả |
| Token thiếu `chat:write` | Lỗi scope; không retry tự động |
| Channel ID hoặc timestamp sai | Lỗi đích/message; kiểm tra bản ghi nguồn |
| Message đã bị xóa trước đó | Phân loại `message_not_found` và đối soát trạng thái local |
| HTTP 429 | Tuân thủ `Retry-After` và retry có giới hạn |
| Timeout khi xóa | Đánh dấu kết quả chưa xác định và đối soát trước khi gửi lại |
| Message là reply trong thread | Dùng `ts` của reply, xác nhận đúng channel và phạm vi xóa |

Trong test tự động, mock Slack SDK để kiểm tra cách service phân loại `ok=false`, đồng thời kiểm tra chính sách không cho xóa message không thuộc danh tính ứng dụng. Trên workspace staging, dùng message thử nghiệm do bot tạo; không dùng message thật của người dùng hoặc dữ liệu production để kiểm tra quyền xóa.

## Checklist trước khi đưa chức năng xóa vào vận hành

- [ ] Xác định rõ token là bot token hay user token và thuộc workspace nào.
- [ ] Token có `chat:write` và đã được cài đặt/ủy quyền hợp lệ.
- [ ] Bản ghi lưu chính xác `channel` và `ts` của message do ứng dụng quản lý.
- [ ] Danh tính token khớp với tác giả message có thể xóa.
- [ ] Chính sách ứng dụng xác định ai được yêu cầu xóa và trong trường hợp nào.
- [ ] Phân loại `cant_delete_message`, `message_not_found`, `missing_scope` và lỗi truy cập riêng.
- [ ] HTTP 429 tôn trọng `Retry-After`; timeout được xử lý như kết quả chưa xác định.
- [ ] Yêu cầu lặp không tạo retry vô hạn hoặc trạng thái local sai.
- [ ] Thread root và reply được nhận diện bằng timestamp riêng.
- [ ] Audit lưu đủ thông tin thao tác nhưng không chứa token hoặc nội dung nhạy cảm không cần thiết.
- [ ] Kiểm thử quyền xóa trên workspace staging với message do bot thử nghiệm tạo.

## Kết luận

`chat.delete` xóa message theo danh tính của token gọi API và quyền mà Slack cấp cho danh tính đó. Bot token thường chỉ xóa được message do chính bot đăng; user token hành động theo người dùng đã ủy quyền và cũng không trở thành quyền quản trị xóa mọi message. Hãy lưu chính xác `channel` và `ts`, yêu cầu `chat:write`, kiểm tra `ok` trong response, phân loại lỗi quyền và xử lý timeout có đối soát. Với ứng dụng Java/Spring, đặt thao tác xóa sau một chính sách nghiệp vụ rõ ràng, xác minh tác giả, ghi audit tối thiểu và kiểm thử riêng message gốc cùng reply trong thread.
