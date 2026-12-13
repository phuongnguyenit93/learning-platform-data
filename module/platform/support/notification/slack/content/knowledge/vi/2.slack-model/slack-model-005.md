# Message, thread, reply và timestamp `ts`

## 1. Mô hình trao đổi tin nhắn trong Slack

Trong Slack, một **message** (tin nhắn) luôn thuộc về một cuộc hội thoại, thường là channel, tin nhắn trực tiếp giữa hai người hoặc nhóm DM. Tin nhắn có nội dung văn bản, có thể kèm Block Kit, tệp hoặc các dữ liệu hiển thị khác. Mỗi tin nhắn được Slack gán một định danh dạng timestamp gọi là `ts`.

Một tin nhắn có thể đứng độc lập trong channel hoặc làm tin nhắn gốc của một **thread** (chuỗi thảo luận). Thread tập hợp các **reply** (tin nhắn trả lời) quanh một vấn đề. Tin nhắn gốc cung cấp ngữ cảnh; các reply ghi lại câu hỏi, cập nhật và kết quả xử lý. Cách tổ chức này đặc biệt hữu ích cho thông báo vận hành: channel vẫn hiển thị các sự kiện chính, còn diễn biến chi tiết nằm trong thread.

Các khái niệm liên hệ với nhau như sau:

| Khái niệm | Ý nghĩa | Định danh liên quan |
|---|---|---|
| Conversation | Cuộc hội thoại như channel hoặc DM | `channel` trong các API tin nhắn |
| Message | Một tin nhắn trong conversation | `ts` của chính tin nhắn đó |
| Root message / parent message | Tin nhắn đầu tiên mở một thread | `ts` của tin nhắn gốc; giá trị này được dùng làm `thread_ts` cho reply |
| Thread | Tin nhắn gốc cùng các reply gắn với nó | Conversation và `thread_ts` của tin nhắn gốc |
| Reply | Một tin nhắn trả lời trong thread | `ts` riêng của reply và `thread_ts` trỏ về tin nhắn gốc |

Trong Slack, reply gắn trực tiếp với tin nhắn gốc. Khi người dùng trả lời một reply trong giao diện, tin nhắn mới vẫn thuộc thread của tin nhắn gốc; mô hình không tạo một cây thread lồng nhau tùy ý.

## 2. Phân biệt `ts` và `thread_ts`

`ts` là định danh timestamp Slack cấp cho một message. Giá trị thường được biểu diễn dưới dạng chuỗi gồm phần giây Unix và phần thập phân, ví dụ:

```text
"1733834700.000200"
```

Đây là ví dụ minh họa. `ts` không phải chuỗi ngày giờ ISO-8601 như `2026-12-13T10:15:00Z`, cũng không phải số thứ tự do ứng dụng tự tăng. Hãy xem nó là một định danh do Slack cấp và giữ nguyên chuỗi nhận được.

`thread_ts` là trường dùng để chỉ tin nhắn gốc của một thread. Với tin nhắn gốc, ứng dụng dùng `ts` của chính nó làm giá trị `thread_ts` khi tạo reply. Với reply, `ts` là định danh riêng của reply, còn `thread_ts` trỏ về `ts` của tin nhắn gốc.

Ví dụ một thread có một tin nhắn gốc và hai reply:

```text
Channel: C012ABCDEF

Tin nhắn gốc
  ts        = "1733834700.000200"
  thread_ts = (không có hoặc không cần đặt trên tin nhắn gốc)

Reply 1
  ts        = "1733834712.000300"
  thread_ts = "1733834700.000200"

Reply 2
  ts        = "1733834750.000400"
  thread_ts = "1733834700.000200"
```

Do đó, để định vị một reply, cần biết conversation và `ts` của reply. Để truy xuất hoặc tiếp tục một thread, cần biết conversation và `ts` của tin nhắn gốc, được truyền dưới tên tham số `ts` hoặc `thread_ts` tùy API.

### Vì sao phải giữ `ts` dưới dạng chuỗi?

Không nên chuyển `ts` thành `double`, `float` hoặc kiểu số dấu phẩy động khác. Những kiểu này có thể làm tròn phần thập phân và khiến định danh bị thay đổi. Cũng không nên cắt bỏ phần sau dấu chấm hoặc tự định dạng lại chuỗi.

Trong Java, hãy lưu và truyền `ts` dưới dạng `String`. Nếu cần hiển thị thời điểm cho con người, có thể phân tích phần giây và phần thập phân bằng kiểu số thập phân chính xác như `BigDecimal`, sau đó chuyển sang `Instant`. Việc chuyển đổi chỉ phục vụ hiển thị; giá trị chuỗi gốc vẫn là định danh cần dùng khi gọi Slack API.

## 3. Đọc cấu trúc message

Một đối tượng message Slack có thể chứa nhiều trường. Các trường thường gặp trong ngữ cảnh thông báo gồm:

| Trường | Vai trò |
|---|---|
| `type` | Loại đối tượng; message thông thường có giá trị `message` |
| `channel` | Conversation chứa tin nhắn, khi trường này được trả về trong ngữ cảnh API hoặc event tương ứng |
| `user` | Người dùng gửi tin nhắn, nếu tin nhắn do người dùng tạo |
| `bot_id` | Định danh bot, khi tin nhắn được gửi bởi bot |
| `text` | Nội dung văn bản; có thể là nội dung dự phòng khi tin nhắn sử dụng blocks |
| `blocks` | Các thành phần Block Kit tạo nên cách trình bày có cấu trúc |
| `ts` | Định danh timestamp của message |
| `thread_ts` | Định danh `ts` của message gốc nếu đây là reply trong thread |
| `reply_count` | Số reply của message gốc, khi Slack cung cấp trường này |
| `latest_reply` | `ts` của reply mới nhất, khi có |
| `reply_users` | Danh sách người dùng đã trả lời, khi có |

Không phải phản hồi API nào cũng chứa tất cả các trường trên. Cấu trúc còn phụ thuộc phương thức API, loại message, quyền của ứng dụng và trạng thái conversation. Vì vậy, code nên xử lý trường tùy chọn một cách an toàn thay vì giả định mọi message đều có `user`, `blocks` hoặc `thread_ts`.

Ví dụ phản hồi rút gọn sau khi gửi tin nhắn gốc bằng Web API:

```json
{
  "ok": true,
  "channel": "C012ABCDEF",
  "ts": "1733834700.000200",
  "message": {
    "type": "message",
    "user": "U012ABCDEF",
    "text": "[SEV-2] billing-api có tỷ lệ lỗi tăng",
    "ts": "1733834700.000200"
  }
}
```

Phản hồi thực tế có thể có thêm trường và có cấu trúc chi tiết hơn. Điểm quan trọng là ứng dụng lấy `channel` và `ts` từ phản hồi gửi thành công để lưu tham chiếu đến message vừa tạo.

## 4. Tạo thread và gửi reply

Khi gọi `chat.postMessage`, nếu không truyền `thread_ts`, Slack tạo một message cấp cao nhất trong conversation. Nếu truyền `thread_ts` bằng `ts` của message gốc, Slack tạo một reply trong thread tương ứng.

Ví dụ yêu cầu gửi tin nhắn gốc:

```json
{
  "channel": "C012ABCDEF",
  "text": "[SEV-2] billing-api có tỷ lệ lỗi tăng"
}
```

Sau khi gửi thành công, giả sử Slack trả về `ts` là `"1733834700.000200"`. Ứng dụng lưu giá trị này làm `root_ts`. Khi cần cập nhật cùng sự cố, gửi reply:

```json
{
  "channel": "C012ABCDEF",
  "thread_ts": "1733834700.000200",
  "text": "Đã xác định nguyên nhân: kết nối đến payment gateway bị timeout."
}
```

Slack cấp một `ts` mới cho reply. `thread_ts` của reply vẫn là `"1733834700.000200"`, tức `ts` của message gốc. Reply mới không thay thế `root_ts` đã lưu.

Theo mặc định, reply hiển thị trong thread. Tham số `reply_broadcast` có thể được đặt thành `true` khi muốn reply đồng thời xuất hiện trong channel. Chỉ nên bật khi cập nhật đó cần được mọi người theo dõi ở luồng chính; nếu bật cho mọi reply, channel sẽ nhanh chóng trở nên ồn ào.

### Ví dụ với Slack SDK cho Java

Đoạn mã sau minh họa cách gửi message gốc và reply bằng Slack Java SDK. Token phải được lấy từ cấu hình bí mật của môi trường chạy.

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackThreadExample {
    private final MethodsClient methods;
    private final String channelId;

    public SlackThreadExample(String botToken, String channelId) {
        this.methods = Slack.getInstance().methods(botToken);
        this.channelId = channelId;
    }

    public String postRootMessage(String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack chat.postMessage failed: " + response.getError()
            );
        }

        // Giữ nguyên ts dạng String để dùng làm thread_ts.
        return response.getTs();
    }

    public String postReply(String rootTs, String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .threadTs(rootTs)
            .text(text)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack thread reply failed: " + response.getError()
            );
        }

        // Đây là ts của reply, không phải ts của message gốc.
        return response.getTs();
    }
}
```

Trong ứng dụng Spring, lớp gửi tin nhắn thường được bọc sau một service hoặc adapter để controller và logic nghiệp vụ không phụ thuộc trực tiếp vào Slack SDK. Mã ví dụ tập trung vào mối quan hệ giữa `ts` và `thread_ts`; hệ thống thực tế còn cần cấu hình timeout, xử lý rate limit, phân loại lỗi và log an toàn.

## 5. Truy xuất thread và lịch sử message

Hai phương thức API thường được dùng cho hai nhu cầu khác nhau:

- `conversations.history` đọc danh sách message trong một conversation. Phương thức này phù hợp để lấy các message cấp cao nhất và thông tin tổng quan của channel.
- `conversations.replies` đọc nội dung của một thread. Yêu cầu cần có `channel` và `ts` của message gốc; kết quả bao gồm message gốc và các reply thuộc thread đó.

Ví dụ yêu cầu đọc thread:

```text
conversations.replies
  channel = "C012ABCDEF"
  ts      = "1733834700.000200"
```

Tên tham số `ts` trong `conversations.replies` là timestamp của message gốc, không phải timestamp của reply mới nhất. Nếu cần lấy riêng một reply đã biết, ứng dụng có thể dùng định danh message tương ứng với phương thức phù hợp; nhưng để đọc cả thread, hãy truyền `ts` của parent message.

Một thread có thể có nhiều reply. API có thể phân trang kết quả bằng cursor; ứng dụng cần tiếp tục đọc các trang khi phản hồi cho biết còn dữ liệu. Không giả định rằng một lần gọi luôn trả về toàn bộ cuộc thảo luận.

Các trường như `reply_count`, `latest_reply` hoặc `reply_users` giúp hiển thị tóm tắt trên message gốc. Chúng không thay thế việc gọi `conversations.replies` khi cần nội dung chi tiết của từng reply. Quyền truy cập cần thiết phụ thuộc loại conversation và phương thức API; ứng dụng phải được cấp scope phù hợp và có quyền tham gia hoặc truy cập conversation đích.

## 6. Lưu tham chiếu message trong ứng dụng

Ứng dụng thường cần lưu message gốc để tiếp tục cập nhật sự cố về sau. Một bản ghi tham chiếu có thể chứa:

| Thuộc tính ứng dụng | Nội dung |
|---|---|
| `event_id` hoặc `incident_id` | Định danh sự kiện nghiệp vụ hoặc sự cố do ứng dụng quản lý |
| `channel_id` | Conversation nơi message được gửi |
| `message_ts` | `ts` của message Slack đã tạo |
| `thread_ts` | `ts` của message gốc nếu bản ghi đại diện cho reply; với bản ghi gốc có thể để trống hoặc lưu cùng giá trị `message_ts` theo quy ước nội bộ |
| `created_at` | Thời điểm ứng dụng ghi nhận bản ghi, theo kiểu thời gian của hệ thống |
| `delivery_status` | Trạng thái gửi do ứng dụng quản lý, chẳng hạn pending, sent hoặc failed |

Một cách tổ chức đơn giản là lưu một bản ghi gắn `incident_id` với `channel_id` và `root_ts`. Các lần cập nhật tiếp theo đọc bản ghi đó rồi gửi bằng `thread_ts = root_ts`. Nếu cần quản lý từng reply, lưu thêm `message_ts` riêng của mỗi reply.

Ví dụ cấu trúc dữ liệu:

```sql
CREATE TABLE slack_thread_reference (
    incident_id VARCHAR(100) PRIMARY KEY,
    channel_id  VARCHAR(32)  NOT NULL,
    root_ts     VARCHAR(32)  NOT NULL,
    created_at  TIMESTAMP    NOT NULL,
    status      VARCHAR(20)  NOT NULL
);
```

Tên và kiểu dữ liệu có thể điều chỉnh theo cơ sở dữ liệu. Điều cần giữ là `channel_id` và `root_ts` được lưu nguyên vẹn, không chuyển `root_ts` thành kiểu số. `incident_id` là định danh nghiệp vụ của ứng dụng; `root_ts` là định danh message do Slack cấp. Hai giá trị này phục vụ hai mục đích khác nhau và không thể thay thế cho nhau.

Khi lưu message gốc thành công, hãy ghi `channel_id` và `ts` vào kho dữ liệu trước khi cho phép các worker gửi reply phụ thuộc vào message đó. Với xử lý bất đồng bộ, có thể dùng trạng thái như `PENDING`, `SENT`, `RETRY_WAIT` và `FAILED` để worker biết lúc nào đã có `root_ts` hợp lệ.

## 7. Incoming Webhooks và việc lấy `ts`

Incoming Webhooks có thể gửi message đến channel đã được cấu hình. Khi gửi một reply, payload có thể chứa `thread_ts` của message gốc. Tuy nhiên, phản hồi thông thường của Incoming Webhooks chỉ xác nhận bằng nội dung như `ok`; nó không cung cấp đối tượng phản hồi message có `channel` và `ts` giống `chat.postMessage` của Web API.

Điều này ảnh hưởng đến thiết kế: nếu ứng dụng cần lưu `ts` ngay sau khi gửi để chỉnh sửa message, đọc thread hoặc gửi reply tiếp theo, Web API thường thuận tiện hơn. Nếu vẫn dùng Incoming Webhooks, ứng dụng phải có cách lấy `ts` cần thiết, chẳng hạn tiếp nhận sự kiện Slack phù hợp hoặc truy vấn lịch sử conversation với quyền tương ứng. Không được tự tạo một `ts` giả từ thời điểm hệ thống gửi request.

Ví dụ payload webhook dùng để trả lời một thread đã biết:

```json
{
  "thread_ts": "1733834700.000200",
  "text": "Bản cập nhật: dịch vụ đã phục hồi."
}
```

Webhook URL đã được cấu hình cho một đích cụ thể; payload không biến webhook thành API định tuyến tự do đến mọi channel. Hãy bảo vệ URL như một secret và xác minh đích nhận theo cấu hình của môi trường.

## 8. Cập nhật, xóa và liên kết đến message

Khi đã có `channel_id` và `ts`, ứng dụng có thể thực hiện thêm các thao tác trên message nếu token có quyền tương ứng:

- `chat.update` cập nhật nội dung một message đã gửi; yêu cầu định vị message bằng channel và `ts`.
- `chat.delete` xóa message đã gửi khi ứng dụng có quyền và đáp ứng điều kiện của Slack.
- `chat.getPermalink` lấy URL dẫn đến message để đưa vào dashboard hoặc thông tin theo dõi nội bộ.

Với một reply, `ts` cần truyền là `ts` riêng của reply đó. Với message gốc, dùng `ts` của message gốc. Không truyền `thread_ts` thay cho `ts` khi thao tác cần định danh chính xác message cần cập nhật hoặc xóa.

Việc chỉnh sửa message gốc có thể phù hợp để cập nhật trạng thái tổng quát, nhưng không nên xóa mất dấu vết xử lý quan trọng. Với cảnh báo sự cố, thường hữu ích hơn khi giữ message gốc và thêm reply ghi lại từng mốc như đã xác định nguyên nhân, đã triển khai bản sửa và đã xác nhận phục hồi.

## 9. Lỗi thiết kế thường gặp

- **Dùng `ts` của reply làm `thread_ts` cho reply kế tiếp:** điều này có thể tạo ra tham chiếu thread sai. Hãy lưu `root_ts` riêng và luôn dùng nó khi tiếp tục thread.
- **Chỉ lưu `ts`, bỏ quên `channel_id`:** các thao tác API thường cần cả conversation và timestamp để xác định message.
- **Chuyển `ts` sang số dấu phẩy động:** có thể làm thay đổi chuỗi định danh. Giữ nguyên dưới dạng `String`.
- **Dùng timestamp của máy ứng dụng thay cho `ts` Slack:** đồng hồ máy, độ chính xác và định dạng có thể khác; chỉ Slack mới cấp `ts` cho message của nó.
- **Giả định message nào cũng có `thread_ts`:** message độc lập thường không có trường này. Xử lý trường tùy chọn và xác định message gốc theo `ts`.
- **Cho rằng `conversations.history` trả toàn bộ reply:** dùng `conversations.replies` khi cần nội dung thread.
- **Retry gửi message một cách mù quáng sau timeout:** request có thể đã được Slack xử lý nhưng ứng dụng chưa nhận được phản hồi. Hãy dùng `event_id` hoặc `incident_id` để đối chiếu trạng thái và tránh tạo nhiều message gốc cho cùng sự kiện.
- **Tạo reply trước khi message gốc được xác nhận:** worker gửi reply cần có `root_ts` hợp lệ. Hãy lưu kết quả gửi gốc rồi mới phát hành các cập nhật phụ thuộc.

## 10. Ví dụ xuyên suốt: theo dõi một sự cố trong thread

Giả sử `billing-api` phát hiện tỷ lệ lỗi thanh toán tăng trên production. Notification service tạo một cảnh báo gốc trong channel của đội thanh toán. Slack trả về `channel = C012ABCDEF` và `ts = "1733834700.000200"`; ứng dụng lưu cặp tham chiếu này cùng `incident_id`.

Khi đội vận hành xác định được nguyên nhân, ứng dụng gửi một reply với `thread_ts` bằng `"1733834700.000200"`. Khi bản sửa được triển khai, ứng dụng gửi reply tiếp theo với cùng `thread_ts`. Sau khi xác nhận phục hồi, ứng dụng gửi cập nhật cuối cùng. Mỗi reply có `ts` riêng, còn `root_ts` được giữ nguyên trong toàn bộ vòng đời sự cố.

```mermaid
flowchart TD
    A[Phat hien su co] --> B[Gui message goc]
    B --> C[Nhan channel va ts]
    C --> D[Luu channel_id va root_ts]
    D --> E[Gui reply voi thread_ts = root_ts]
    E --> F[Cap nhat nguyen nhan va tien do]
    F --> G[Gui reply ket qua phuc hoi]
```

Mô hình này giúp người đọc tìm được toàn bộ diễn biến tại một nơi, trong khi ứng dụng có thể liên kết incident nội bộ với message Slack một cách ổn định. Khi thiết kế service gửi thông báo, hãy coi `channel_id` cùng `ts` của message gốc là tham chiếu cần lưu, phân biệt nó với `ts` riêng của từng reply và giữ nguyên mọi timestamp Slack dưới dạng chuỗi.
