# chat.postEphemeral và giới hạn của thông báo không bền vững

Slack Web API có method `chat.postEphemeral` để gửi một thông báo chỉ hiển thị với một người dùng trong một conversation. Đây là cách phản hồi riêng cho một thành viên ngay trong ngữ cảnh channel, chẳng hạn hiển thị kết quả kiểm tra lệnh hoặc hướng dẫn thao tác mà không làm tất cả thành viên khác nhìn thấy nội dung.

Thông báo ephemeral có tính tạm thời. Slack không lưu chúng như tin nhắn thông thường trong lịch sử conversation, không bảo đảm người nhận chắc chắn nhìn thấy và không cung cấp cùng khả năng truy vấn, cập nhật hay đối soát như message được gửi bằng `chat.postMessage`. Vì vậy, `chat.postEphemeral` phù hợp với phản hồi theo ngữ cảnh, không phù hợp làm kênh duy nhất cho cảnh báo quan trọng, giao việc cần xác nhận hoặc bản ghi nghiệp vụ.

## 1. Ephemeral message là gì?

Ephemeral message là thông báo được gửi vào một conversation nhưng chỉ người dùng được chỉ định mới nhìn thấy. Các thành viên khác trong channel không nhìn thấy nội dung đó. Ứng dụng phải chỉ rõ:

- `channel`: conversation đích.
- `user`: Slack user ID của người nhận.
- `text` hoặc `blocks`: nội dung hiển thị, tùy cách trình bày.

Ví dụ, người dùng chạy lệnh kiểm tra trạng thái dịch vụ trong `#support`. Bot có thể trả lời riêng cho người chạy lệnh: “Dịch vụ đang hoạt động bình thường”. Những thành viên khác vẫn thấy channel như cũ và không bị thêm một tin nhắn chung vào luồng trao đổi.

Điểm quan trọng là ephemeral không phải tin nhắn riêng tư độc lập như Direct Message. Nó vẫn gắn với một conversation cụ thể, nhưng chỉ hiển thị cho người nhận được chỉ định trong ngữ cảnh đó.

## 2. So sánh `chat.postEphemeral` với `chat.postMessage`

Hai method có mục đích khác nhau. Chọn sai method có thể khiến người cần biết không nhìn thấy thông tin hoặc làm channel bị nhiễu.

| Tiêu chí | `chat.postEphemeral` | `chat.postMessage` |
|---|---|---|
| Người nhìn thấy | Chỉ user được chỉ định | Các thành viên có quyền xem conversation |
| Đích | Một conversation và một user trong conversation | Một conversation |
| Tính bền vững | Tạm thời, không được lưu như message thông thường | Tin nhắn thông thường trong lịch sử conversation |
| Đọc lại qua lịch sử | Không thể dựa vào `conversations.history` để lấy ephemeral message | Có thể đọc lại theo quyền và scope phù hợp |
| Cập nhật/xóa | Không có vòng đời quản lý message thông thường như message công khai | Có method cập nhật/xóa theo quyền và điều kiện API |
| Xác nhận đã đọc | Không cung cấp xác nhận người dùng đã đọc | Cũng không tự chứng minh người dùng đã đọc |
| Trường hợp phù hợp | Phản hồi riêng, ngắn, gắn với thao tác hiện tại | Thông báo chung, cảnh báo nhóm, nội dung cần lưu trong lịch sử |

Ví dụ lựa chọn:

- Người dùng chạy slash command hỏi trạng thái dịch vụ: trả kết quả riêng bằng ephemeral message.
- Bot thông báo một lần triển khai hoàn tất cho cả nhóm: dùng `chat.postMessage`.
- Cảnh báo production cần nhóm trực theo dõi: dùng hệ thống alerting/paging theo chính sách, có thể gửi thêm message vào channel; không dựa vào ephemeral.
- Kết quả xử lý ticket cần người nhận có thể tra cứu lại: lưu trong hệ thống ticket và gửi message hoặc DM phù hợp.

## 3. Điều kiện để gửi ephemeral message

### App và quyền API

Ứng dụng cần được cài vào workspace có conversation đích và gọi Web API bằng token hợp lệ. Với bot token, scope `chat:write` thường là quyền cần thiết để gửi tin nhắn. Phải kiểm tra scope theo loại token và cách cài đặt app thực tế; không xin quyền đọc lịch sử nếu ứng dụng chỉ cần gửi phản hồi.

### Người nhận phải thuộc conversation

Tham số `user` là Slack user ID, không phải display name, email hay tên đăng nhập tự đặt. Người dùng được chỉ định cần là thành viên của conversation đích để nhận ephemeral message. Với private channel, bot/app cũng cần quyền truy cập channel theo membership và chính sách workspace.

Không suy ra quyền truy cập chỉ từ việc người dùng đã đăng nhập ứng dụng Java/Spring. Hãy ánh xạ danh tính nội bộ sang Slack user ID đã được xác minh và kiểm tra người đó có quyền sử dụng chức năng tương ứng.

### Chọn đúng conversation

`channel` phải là ID của conversation mà app có thể truy cập. Không dùng tên channel làm định danh ổn định và không nhận channel ID tùy ý từ client nếu điều đó cho phép gửi nội dung vào một conversation ngoài allowlist.

Với một phản hồi cho sự kiện đã nhận từ Slack, có thể lấy channel và user từ payload đã được xác thực. Với yêu cầu khởi tạo từ hệ thống nội bộ, router cần xác định channel và người nhận dựa trên quy tắc nghiệp vụ đã được kiểm soát.

## 4. Gọi `chat.postEphemeral` bằng Slack SDK cho Java

Slack SDK cung cấp method tương ứng để ứng dụng Java gọi Web API. Ví dụ dưới đây gửi phản hồi riêng cho người chạy thao tác trong channel hỗ trợ:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostEphemeralResponse response = methods.chatPostEphemeral(req -> req
    .channel(channelId)
    .user(slackUserId)
    .text("Kiểm tra hoàn tất: dịch vụ billing đang hoạt động."));

if (!response.isOk()) {
    String error = response.getError();
    // Phân loại lỗi và ghi log an toàn, không ghi token hoặc nội dung nhạy cảm.
}
```

`botToken`, `channelId` và `slackUserId` phải đến từ cấu hình bí mật hoặc dữ liệu đã được xác thực. Không hard-code token và không tin user ID do người dùng tự gửi trong request mà chưa kiểm tra quyền.

Response `ok: true` cho biết Slack API đã chấp nhận thao tác ở mức API. Nó không chứng minh người nhận đã mở channel, đã nhìn thấy nội dung hoặc đã thực hiện hành động. Một response có thể chứa `message_ts`, nhưng không nên xem giá trị này như một định danh của bản ghi bền vững có thể đọc lại hoặc cập nhật theo vòng đời message thông thường.

Trong ứng dụng Spring, nên bọc lời gọi trong service riêng, chuẩn hóa kết quả và phân loại lỗi. Controller hoặc lớp nghiệp vụ không cần tự tạo request Slack hay quản lý token.

## 5. Nội dung text và Block Kit

Ephemeral message có thể dùng `text` cho nội dung đơn giản hoặc `blocks` để trình bày có cấu trúc. Ví dụ payload minh họa:

```json
{
  "channel": "C0123456789",
  "user": "U0123456789",
  "text": "Kết quả kiểm tra: dịch vụ billing đang hoạt động.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Kiểm tra hoàn tất*\nDịch vụ `billing` đang hoạt động bình thường."
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "mrkdwn",
          "text": "Môi trường: staging · Kết quả chỉ hiển thị với bạn"
        }
      ]
    }
  ]
}
```

Trong lời gọi Web API, `channel` và `user` là tham số của method; phần JSON trên minh họa dữ liệu đầu vào ở mức khái niệm. Khi gửi blocks, nên cung cấp `text` dự phòng có ý nghĩa để hỗ trợ thông báo và công nghệ hỗ trợ đọc nội dung. Block Kit chỉ quyết định cách hiển thị; nó không làm ephemeral message trở thành tin nhắn bền vững.

Nội dung nên ngắn và gắn với hành động người nhận vừa thực hiện. Tránh gửi toàn bộ stack trace, dữ liệu khách hàng hoặc thông tin bí mật. Việc chỉ một user nhìn thấy tin nhắn trong Slack không thay thế chính sách phân loại và bảo vệ dữ liệu của ứng dụng.

## 6. Gửi ephemeral vào thread

Method hỗ trợ `thread_ts` để gắn phản hồi với một thread trong conversation khi phù hợp. `thread_ts` phải là timestamp của tin nhắn gốc trong cùng channel. Một ephemeral reply vẫn chỉ hiển thị với user được chỉ định; nó không biến thành câu trả lời công khai cho tất cả thành viên trong thread.

Ví dụ tham số:

```java
ChatPostEphemeralResponse response = methods.chatPostEphemeral(req -> req
    .channel(channelId)
    .user(slackUserId)
    .threadTs(parentMessageTs)
    .text("Kết quả kiểm tra đã sẵn sàng cho bạn."));
```

Chỉ dùng `thread_ts` khi có timestamp hợp lệ từ message gốc trong đúng conversation. Không tự tạo timestamp, không dùng timestamp từ channel khác và không giả định mọi người tham gia thread đều thấy ephemeral reply.

Nếu nội dung cần cả nhóm cùng theo dõi, hãy gửi `chat.postMessage` vào thread. Có thể kết hợp hai loại: một message công khai tóm tắt trạng thái cho nhóm và một ephemeral message chứa hướng dẫn cá nhân cho người thực hiện thao tác.

## 7. Giới hạn quan trọng của thông báo không bền vững

### Không có bảo đảm người dùng sẽ nhìn thấy

Ephemeral message là cơ chế hiển thị tạm thời, không phải hệ thống đảm bảo giao nhận. Người dùng có thể không mở Slack, không ở trong channel hoặc không nhìn thấy nội dung trước khi nó không còn hiển thị. API chấp nhận request không phải bằng chứng người dùng đã nhận hoặc đọc.

Với thông báo cần người trực phản hồi trong thời hạn, hãy dùng hệ thống paging/on-call có acknowledgement và escalation. Slack có thể là kênh bổ sung để phối hợp, nhưng không dùng ephemeral làm cơ chế đánh thức duy nhất.

### Không có lịch sử bền vững để truy vấn

Không thiết kế quy trình phụ thuộc vào việc đọc lại ephemeral message từ `conversations.history`, tìm kiếm message sau này hoặc đối soát dựa trên nội dung đó. Nếu cần lưu lịch sử, hãy ghi sự kiện và kết quả vào database, ticketing hoặc incident management; dùng `chat.postMessage` nếu nhóm cần bản tin trong channel.

### Không phù hợp cho audit trail hoặc trạng thái nghiệp vụ

Không dùng ephemeral làm bằng chứng rằng một người đã phê duyệt, hoàn tất ticket hoặc xác nhận xử lý cảnh báo. Nếu cần xác nhận, hãy yêu cầu hành động qua workflow hoặc hệ thống nghiệp vụ, lưu actor, thời điểm, trạng thái và correlation ID ở nguồn dữ liệu chính.

### Không nên dựa vào cập nhật hoặc xóa sau khi gửi

Vì ephemeral message không có vòng đời message thông thường, không xây dựng luồng cần cập nhật nội dung nhiều lần hoặc xóa message theo timestamp như với message được lưu trong conversation. Nếu trạng thái thay đổi liên tục, hãy cập nhật một message công khai bằng `chat.update` theo quyền phù hợp, hoặc hiển thị trạng thái trong ứng dụng/dashboard.

### Timeout có thể tạo kết quả không chắc chắn

Nếu ứng dụng timeout khi chờ response, không thể luôn biết Slack đã tiếp nhận ephemeral message hay chưa. Retry ngay có thể khiến người dùng nhận nội dung trùng. Hãy dùng event ID hoặc correlation ID để deduplicate ở tầng nghiệp vụ, giới hạn số lần retry và ghi nhận trạng thái `UNKNOWN` khi kết quả gửi không xác định được.

## 8. Khi nào nên dùng DM hoặc message công khai?

Ephemeral, Direct Message (DM) và message công khai phục vụ các nhu cầu khác nhau.

| Nhu cầu | Cách phù hợp | Lý do |
|---|---|---|
| Phản hồi riêng cho người chạy lệnh trong channel | `chat.postEphemeral` | Giữ ngữ cảnh channel và không làm nhiễu người khác |
| Gửi thông tin riêng cần người nhận tra cứu lại | DM bằng Web API | Tin nhắn nằm trong conversation riêng và có lịch sử thông thường |
| Cập nhật chung cho nhóm | `chat.postMessage` vào channel | Các thành viên có quyền xem cùng theo dõi |
| Cảnh báo cần xác nhận và escalation | Paging/on-call hoặc incident workflow | Có cơ chế acknowledgement và trạng thái xử lý |
| Nội dung nghiệp vụ cần lưu lâu dài | Database/ticketing/ứng dụng nguồn, có thể gửi Slack làm thông báo | Nguồn dữ liệu chính có thể truy vấn và kiểm toán |

Đừng dùng ephemeral chỉ vì nội dung có vẻ riêng tư. Nếu người nhận cần xem lại sau vài ngày, cần một DM hoặc bản ghi trong hệ thống phù hợp. Ngược lại, đừng dùng DM cho mọi phản hồi lệnh đơn giản nếu ephemeral đủ đáp ứng và không cần lưu lịch sử.

## 9. Xử lý lỗi API và rate limit

Lời gọi `chat.postEphemeral` có thể thất bại vì token, scope, channel, user, membership, payload hoặc giới hạn tần suất. Cần phân loại lỗi thay vì retry mọi trường hợp.

| Lỗi/triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `channel_not_found` | Channel ID sai, thuộc workspace khác hoặc app không truy cập được | Kiểm tra installation, channel ID và quyền truy cập |
| `user_not_found` | Slack user ID không hợp lệ hoặc không thuộc workspace | Ánh xạ lại danh tính từ nguồn đã xác thực |
| `user_not_in_channel` | Người nhận không phải thành viên conversation | Xác minh người nhận và channel; chọn luồng phản hồi phù hợp |
| `not_in_channel` | Bot/app không có membership cần thiết | Yêu cầu channel owner thêm bot hoặc điều chỉnh đích |
| `missing_scope` | Token thiếu scope cho thao tác | Cấp đúng scope tối thiểu, cài lại app nếu cần và nạp token mới |
| `invalid_blocks` hoặc lỗi payload | Cấu trúc blocks hoặc trường dữ liệu không hợp lệ | Validate payload trước khi gọi API |
| HTTP 429 | Bị rate limit | Tuân thủ `Retry-After`, backoff và giới hạn retry |
| `invalid_auth` hoặc `not_authed` | Token thiếu, sai hoặc không còn hiệu lực | Kiểm tra secret và installation; không lặp retry liên tục |

Tên lỗi cụ thể có thể phụ thuộc method và ngữ cảnh. Hãy giữ mã lỗi từ Slack để chẩn đoán, nhưng không log bot token, Signing Secret, webhook URL hoặc dữ liệu người dùng không cần thiết.

Khi nhận HTTP 429, chờ theo header `Retry-After` trước khi thử lại. Với lỗi quyền, user/channel không hợp lệ hoặc payload sai, retry không sửa được nguyên nhân. Khi gặp lỗi mạng tạm thời, dùng backoff có jitter và số lần thử tối đa; nếu kết quả trước đó không xác định, cân nhắc khả năng gửi trùng.

## 10. Thiết kế service trong Java/Spring

Nên tách việc xác định người nhận, xác định channel và gọi Slack API thành các trách nhiệm rõ ràng. Ví dụ dưới đây minh họa một service đơn giản:

```java
@Service
public class SlackEphemeralNotifier {
    private final MethodsClient methods;

    public SlackEphemeralNotifier(MethodsClient methods) {
        this.methods = methods;
    }

    public EphemeralSendResult send(
            String channelId,
            String slackUserId,
            String message) throws SlackApiException, IOException {

        ChatPostEphemeralResponse response = methods.chatPostEphemeral(req -> req
            .channel(channelId)
            .user(slackUserId)
            .text(message));

        if (!response.isOk()) {
            return EphemeralSendResult.failed(response.getError());
        }

        return EphemeralSendResult.accepted();
    }
}
```

`EphemeralSendResult` là kiểu kết quả do ứng dụng định nghĩa. Tên và chữ ký constructor có thể cần điều chỉnh theo phiên bản Slack SDK đang dùng. Trạng thái `accepted` chỉ có nghĩa API trả thành công; không đặt tên là `delivered` hoặc `read` vì ứng dụng không có xác nhận đó.

Một luồng nghiệp vụ có thể được tổ chức như sau:

```mermaid
flowchart TD
    A[Người dùng thực hiện thao tác trong Slack] --> B[Nhận và xác thực request/event]
    B --> C[Ánh xạ Slack user ID và channel ID]
    C --> D{Người nhận có quyền và thuộc channel?}
    D -->|Không| E[Trả lỗi hoặc hướng dẫn phù hợp]
    D -->|Có| F[Kiểm tra loại nội dung có phù hợp ephemeral?]
    F -->|Có| G[chat.postEphemeral]
    F -->|Không| H[Message công khai, DM hoặc workflow]
    G --> I[API response và ghi trạng thái gửi]
    H --> I
```

Trước khi gọi API, cần xác thực nguồn request, kiểm tra quyền người dùng đối với hành động, lấy Slack user ID từ dữ liệu tin cậy và giới hạn channel theo allowlist. Không cho client tự truyền user ID/channel ID để gửi nội dung tùy ý vào Slack.

## 11. Kiểm thử

Kiểm thử cần chứng minh đúng người nhận, đúng channel và xử lý đúng giới hạn không bền vững.

- **Kiểm thử hiển thị:** gửi ephemeral vào channel sandbox và xác nhận user mục tiêu nhìn thấy, một user khác không nhìn thấy.
- **Kiểm thử membership:** người nhận không thuộc channel hoặc bot không có quyền truy cập thì xử lý lỗi đúng, không retry vô hạn.
- **Kiểm thử danh tính:** dùng Slack user ID đã xác thực; không dùng display name hoặc email làm tham số `user`.
- **Kiểm thử nội dung:** text và Block Kit hợp lệ; có fallback text khi dùng blocks.
- **Kiểm thử thread:** gửi ephemeral reply với `thread_ts` hợp lệ và xác nhận chỉ user mục tiêu thấy nội dung.
- **Kiểm thử không bền vững:** không dựa vào `conversations.history` để truy vấn ephemeral; lưu trạng thái nghiệp vụ riêng.
- **Kiểm thử timeout:** mô phỏng timeout sau khi gửi và xác minh cơ chế deduplication tránh lặp tác động.
- **Kiểm thử rate limit:** mô phỏng 429 và xác nhận client tuân thủ `Retry-After`.
- **Kiểm thử bảo mật:** token và nội dung nhạy cảm không xuất hiện trong log, exception hoặc metric label.
- **Kiểm thử lựa chọn method:** cảnh báo nhóm và thông tin cần tra cứu lâu dài được chuyển sang message công khai, DM hoặc hệ thống lưu trữ phù hợp.

Trong test unit, có thể mock `MethodsClient` để kiểm tra đúng `channel`, `user`, `thread_ts` và nội dung. Trong integration test, dùng workspace/channel sandbox để xác nhận hành vi hiển thị thực tế. Không gửi test lặp vào channel production.

## 12. Quy tắc lựa chọn

Dùng `chat.postEphemeral` khi phản hồi chỉ dành cho một người dùng, gắn với thao tác hiện tại và không cần lưu lại trong lịch sử conversation. Hãy xác định đúng Slack user ID, channel ID, membership và scope trước khi gửi.

Dùng `chat.postMessage` khi nhóm cần cùng nhìn thấy và có thể xem lại tin nhắn; dùng DM khi cần trao đổi riêng có lịch sử; dùng paging hoặc workflow khi cần acknowledgement, escalation hay audit trail. Dù chọn cách nào, hãy lưu trạng thái nghiệp vụ ở hệ thống nguồn và không diễn giải API success thành bằng chứng người dùng đã đọc.

Với hệ thống thông báo Slack cho Java/Spring, ranh giới này giúp phản hồi cá nhân không làm nhiễu channel, đồng thời giữ cảnh báo quan trọng và dữ liệu cần truy vết trong những cơ chế có độ tin cậy phù hợp.
