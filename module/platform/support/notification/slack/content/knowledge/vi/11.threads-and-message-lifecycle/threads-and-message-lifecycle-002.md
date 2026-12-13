# Phân biệt `ts` của từng tin với timestamp tin gốc của thread

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring có thể gửi cảnh báo mới hoặc trả lời trong thread bằng Slack Web API và Slack Java SDK. Để nối đúng cuộc hội thoại, cần phân biệt hai giá trị: `ts` định danh thời điểm của một message cụ thể; `thread_ts` trỏ tới timestamp của message gốc mở đầu thread. Hai giá trị đều là timestamp Slack nhưng có vai trò khác nhau.

Một thread có thể chứa message gốc và nhiều reply. Mỗi message có `ts` riêng. Các reply trong cùng thread dùng chung `thread_ts` là `ts` của message gốc. Khi gửi reply tiếp theo, phải truyền timestamp gốc vào `thread_ts`, không lấy `ts` của reply gần nhất làm thread root.

## Hai timestamp có vai trò khác nhau

| Trường | Ý nghĩa | Dùng trong thao tác nào? |
| --- | --- | --- |
| `ts` | Timestamp riêng của một message cụ thể | Nhận diện message đã gửi; cập nhật hoặc xóa đúng message; làm root timestamp nếu message đó mở đầu thread |
| `thread_ts` | Timestamp của message gốc mà một reply thuộc về | Gửi reply vào thread; đọc toàn bộ thread bằng `conversations.replies`; nhóm reply về đúng cuộc hội thoại |

Ví dụ, message gốc có `ts = "1734000000.000100"`. Hai reply có `ts` lần lượt là `"1734000030.000200"` và `"1734000060.000300"`; cả hai reply đều có `thread_ts = "1734000000.000100"`.

```text
Channel: C0123456789

Message gốc
  ts        = 1734000000.000100
  thread_ts = (không có hoặc không cần dùng để xác định root)
       |
       +-- Reply A
       |     ts        = 1734000030.000200
       |     thread_ts = 1734000000.000100
       |
       +-- Reply B
             ts        = 1734000060.000300
             thread_ts = 1734000000.000100
```

Slack thread là mô hình reply vào một message gốc; không dùng timestamp của reply A để tạo một thread con cho reply B. Nếu cần phản hồi trong cùng cuộc hội thoại, mọi reply đều trỏ về root timestamp.

## Lấy root timestamp khi tạo message gốc

Khi ứng dụng gửi message mới bằng `chat.postMessage`, response thành công chứa `ts` của message vừa tạo. Nếu sau đó cần gửi các cập nhật vào thread, hãy lưu `ts` này làm `root_ts` trong dữ liệu nghiệp vụ.

Ví dụ với Slack Java SDK:

```java
ChatPostMessageResponse rootResponse = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Cảnh báo: payment-api có tỷ lệ lỗi tăng cao."));

if (!rootResponse.isOk()) {
    throw new SlackDeliveryException(rootResponse.getError());
}

String rootTs = rootResponse.getTs();
threadStore.saveRoot(channelId, rootTs, incidentId);
```

`rootTs` là timestamp do Slack trả về, không phải thời gian hiện tại do ứng dụng tự tạo. Không dùng `Instant.now()`, epoch milliseconds hoặc ID của channel để điền vào `thread_ts`. Chỉ lưu timestamp sau khi Slack xác nhận gửi thành công và response có giá trị hợp lệ.

Nếu message gốc do người dùng hoặc một hệ thống khác gửi, ứng dụng có thể lấy `ts` từ Slack event hoặc từ kết quả đọc conversation. Với event của một reply, trường `thread_ts` cung cấp root timestamp; `ts` của event đó vẫn chỉ là timestamp riêng của reply.

## Gửi reply bằng `thread_ts`

Để gửi reply, truyền `rootTs` đã lưu vào `.threadTs(...)`. Response trả về `ts` mới cho reply vừa gửi. Giữ cả hai giá trị nếu cần theo dõi message:

```java
ChatPostMessageResponse replyResponse = methods.chatPostMessage(request -> request
    .channel(channelId)
    .threadTs(rootTs)
    .text("Đã xác nhận sự cố. Nhóm đang triển khai bản vá."));

if (!replyResponse.isOk()) {
    throw new SlackDeliveryException(replyResponse.getError());
}

String replyTs = replyResponse.getTs();
threadStore.saveReply(channelId, rootTs, replyTs, incidentId);
```

Trong ví dụ, `rootTs` giữ nguyên qua các lần gửi; `replyTs` thay đổi theo từng message mới. Không gán `replyTs` trở lại `rootTs` khi lưu trạng thái thread, nếu không các reply tiếp theo có thể bị gửi sai ngữ cảnh hoặc không còn được nhóm vào thread ban đầu.

Nếu dùng Incoming Webhooks, payload cũng có thể chứa `thread_ts` khi ứng dụng đã biết timestamp gốc của message trong channel mà webhook gắn với. Tuy nhiên, response webhook thông thường không cung cấp `ts` của message vừa gửi. Khi cần quản lý vòng đời message hoặc phải lấy timestamp response để tạo thread mới, Web API `chat.postMessage` phù hợp hơn.

## Nhận biết root và reply từ Slack event

Một event message có thể chứa `ts` và, nếu là reply trong thread, có `thread_ts`. Cách diễn giải cơ bản:

```json
{
  "type": "message",
  "channel": "C0123456789",
  "user": "U0123456789",
  "text": "Đã kiểm tra log.",
  "ts": "1734000030.000200",
  "thread_ts": "1734000000.000100"
}
```

Đây là reply: `ts` nhận diện message "Đã kiểm tra log", còn `thread_ts` xác định message gốc. Với message cấp cao nhất không có `thread_ts`, `ts` của message đó có thể được lưu làm root timestamp nếu ứng dụng muốn mở thread từ message này.

Trong Java, có thể chuẩn hóa thông tin thread ngay sau khi parse event:

```java
String messageTs = event.ts();
String rootTs = event.threadTs() != null
    ? event.threadTs()
    : event.ts();

messageStore.save(
    event.channel(),
    messageTs,
    rootTs,
    event.text());
```

Đoạn mã giả định `event` đã được xác minh, parse thành công và là loại message phù hợp. Trong triển khai thật, cần xử lý subtype như message edit/delete, bot message và các event không phải message trước khi lưu. Không phải mọi event có cấu trúc giống message thường đều đại diện cho một message mới.

## Lưu timestamp đúng cách trong cơ sở dữ liệu

Nên lưu timestamp Slack dưới dạng chuỗi (`VARCHAR`) để giữ nguyên chính xác giá trị do Slack trả về. Chuỗi thường có dạng giây và phần thập phân, ví dụ `1734000000.000100`. Không parse thành `double` vì số dấu phẩy động có thể làm tròn phần thập phân; cũng không cắt phần sau dấu chấm khi chuyển đổi sang số nguyên.

Một bảng lưu message có thể có các trường:

| Cột | Kiểu gợi ý | Ý nghĩa |
| --- | --- | --- |
| `team_id` | `VARCHAR` | Workspace context của installation |
| `channel_id` | `VARCHAR` | Conversation chứa message |
| `message_ts` | `VARCHAR` | `ts` riêng của message này |
| `thread_root_ts` | `VARCHAR` | Root timestamp chung của thread; với message gốc có thể bằng `message_ts` |
| `incident_id` | `VARCHAR` | Khóa nghiệp vụ để liên kết cảnh báo với sự cố |
| `message_status` | `VARCHAR` | Trạng thái gửi/đồng bộ do ứng dụng quản lý |

Ví dụ bản ghi:

```text
message_ts       = 1734000030.000200
thread_root_ts   = 1734000000.000100
channel_id       = C0123456789
incident_id      = INC-2048
```

Khi truy vấn các reply thuộc cùng thread, dùng `team_id`, `channel_id` và `thread_root_ts` làm ngữ cảnh. Không dùng `message_ts` của reply làm khóa nhóm thread. Nếu ứng dụng hỗ trợ nhiều workspace, không nên giả định `channel_id` một mình đủ để phân biệt toàn bộ installation context.

## Dùng đúng timestamp khi đọc, sửa hoặc xóa message

Mỗi API dùng timestamp theo mục đích riêng:

| Thao tác | Timestamp cần truyền | Ghi nhớ |
| --- | --- | --- |
| Gửi reply bằng `chat.postMessage` | `thread_ts = root_ts` | Mọi reply trong cùng thread dùng root timestamp |
| Đọc thread bằng `conversations.replies` | `ts = root_ts` cùng `channel` | Trả về message gốc và các reply thuộc thread |
| Sửa một message bằng `chat.update` | `ts = message_ts` của message cần sửa | Muốn sửa reply thì dùng ts của reply đó |
| Xóa một message bằng `chat.delete` | `ts = message_ts` của message cần xóa | Xác định đúng message mục tiêu, không mặc định dùng root |

Ví dụ đọc thread:

```java
ConversationsRepliesResponse replies = methods.conversationsReplies(request -> request
    .channel(channelId)
    .ts(rootTs));

if (!replies.isOk()) {
    throw new SlackDeliveryException(replies.getError());
}

for (Message message : replies.getMessages()) {
    String messageTs = message.getTs();
    String parentTs = message.getThreadTs();
    // Lưu hoặc xử lý từng message; không gộp messageTs và parentTs.
}
```

`conversations.replies` có thể trả kết quả phân trang tùy số lượng message; hãy tiếp tục dùng cursor cho đến khi hết trang. API cũng yêu cầu quyền đọc conversation phù hợp với loại channel và installation.

Ví dụ sửa một reply cần dùng timestamp của reply đó:

```java
ChatUpdateResponse update = methods.chatUpdate(request -> request
    .channel(channelId)
    .ts(replyTs)
    .text("Đã xác nhận và hoàn tất xử lý."));
```

Nếu sửa message gốc, truyền `rootTs` vào `.ts(...)`. `thread_ts` không phải tham số để sửa hoặc xóa một message cụ thể; các thao tác vòng đời message cần `ts` của đúng message mục tiêu.

## Các lỗi thường gặp khi nhầm `ts` và `thread_ts`

| Biểu hiện | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Reply xuất hiện thành message mới ở channel | Request thiếu `.threadTs(rootTs)` hoặc truyền sai giá trị | Lấy `ts` của message gốc và truyền vào `.threadTs(...)` |
| Reply không nằm trong thread dự kiến | Dùng `ts` của một reply làm root timestamp | Đọc `thread_ts` của reply hoặc tra root message, sau đó lưu `root_ts` |
| Không đọc được thread | Truyền `ts` của reply vào `conversations.replies` | Truyền timestamp của message gốc cùng channel ID |
| Sửa/xóa nhầm message | Dùng root timestamp thay cho `message_ts` của reply mục tiêu | Lưu và sử dụng timestamp riêng của từng message |
| Timestamp không khớp sau khi lưu DB | Parse timestamp thành `double`, làm tròn hoặc cắt phần thập phân | Lưu nguyên chuỗi Slack trả về |
| Thread bị tách thành nhiều nhóm trong ứng dụng | Ghi đè `thread_root_ts` bằng timestamp của reply mới nhất | Giữ nguyên root timestamp cho toàn bộ message thuộc thread |

Nếu Slack trả lỗi, kiểm tra cả `channel_id`, `ts` và quyền của token. `ts` không thể dùng thay channel ID, và một root timestamp chỉ có ý nghĩa trong conversation tương ứng. Khi dữ liệu cũ thiếu `thread_ts`, cần đối soát với Slack bằng API phù hợp trước khi tự suy đoán root.

## Kiểm thử vòng đời thread

Kiểm thử trong workspace thử nghiệm các tình huống sau:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Gửi message gốc | Lưu `response.ts` làm `root_ts` |
| Gửi reply đầu tiên | Request dùng `thread_ts = root_ts`; lưu `reply.ts` riêng |
| Gửi reply tiếp theo | Vẫn dùng cùng `root_ts`, không dùng `reply.ts` gần nhất |
| Nhận event của reply | Lưu `ts` của reply và `thread_ts` của root |
| Nhận event của message cấp cao nhất | Dùng `ts` của message làm root khi nghiệp vụ mở thread |
| Đọc thread | `conversations.replies` nhận root timestamp và đúng channel ID |
| Sửa reply | `chat.update` dùng timestamp riêng của reply |
| Xóa reply | `chat.delete` dùng timestamp riêng của reply |
| Timestamp có phần thập phân dài | Giá trị được lưu và gửi lại nguyên vẹn |
| Channel cùng tên ở hai workspace | Thread được truy vấn theo đúng workspace context và channel ID |

Unit test nên xác minh root timestamp không đổi khi có nhiều reply, message timestamp được lưu riêng và serializer không chuyển timestamp thành số. Integration test xác nhận Slack gom reply vào đúng thread và trả về timestamp riêng cho từng message.

## Nguyên tắc triển khai

- `ts` là timestamp của một message cụ thể; `thread_ts` là timestamp của message gốc trong thread.
- Khi gửi message gốc, lưu `response.ts` làm `root_ts` nếu cần tiếp tục hội thoại.
- Khi gửi reply, truyền `root_ts` vào `.threadTs(...)` và lưu `response.ts` của reply ở trường riêng.
- Với event reply, dùng `thread_ts` để tìm root; không dùng `ts` của reply làm root.
- Đọc thread bằng root timestamp; sửa hoặc xóa message bằng timestamp riêng của message mục tiêu.
- Lưu timestamp dưới dạng chuỗi chính xác, không parse qua `double` hoặc làm tròn.
- Luôn ghép timestamp với channel ID và workspace/installation context.
- Không retry lỗi timestamp hoặc quyền vô hạn; phân loại lỗi và đối soát dữ liệu khi cần.

Phân biệt `ts` và `thread_ts` giúp ứng dụng Java/Spring giữ đúng cấu trúc hội thoại Slack qua nhiều lần gửi, đọc và cập nhật. Lưu root timestamp ổn định, giữ timestamp riêng cho từng message và truyền đúng trường cho từng API sẽ tránh tình trạng reply bị tách khỏi thread hoặc thao tác nhầm message.
