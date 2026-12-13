# Giới hạn cập nhật, xóa và quản lý thông điệp khi chỉ có webhook URL

Incoming Webhook là một cách đơn giản để ứng dụng Java/Spring đăng thông báo vào một channel Slack đã cấu hình. Tuy nhiên, webhook URL là một điểm gửi thông điệp một chiều: nó cho phép ứng dụng đăng payload, nhưng không cung cấp API để đọc lịch sử, tìm message, chỉnh sửa hoặc xóa message đã đăng. Phản hồi thành công của webhook cũng không cung cấp timestamp `ts` của message để ứng dụng quản lý vòng đời sau đó.

Bài học này thuộc chương **Incoming Webhook** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là hiểu giới hạn quản lý message khi chỉ có webhook URL và lựa chọn Web API khi ứng dụng cần kiểm soát vòng đời thông điệp.

Sau bài học, bạn có thể:

- Phân biệt thao tác gửi message bằng Incoming Webhook với thao tác quản lý message bằng Web API.
- Giải thích vì sao webhook URL không đủ để cập nhật, xóa hoặc đọc lại message.
- Thiết kế cách gửi thông báo đính chính khi không thể sửa message cũ qua webhook.
- Chọn Web API và lưu `channel` cùng `ts` khi cần chỉnh sửa hoặc xóa message.
- Quản lý retry, chống gửi trùng, thread và webhook URL an toàn.

## 1. Webhook URL là điểm gửi một chiều

Incoming Webhook cung cấp một URL gắn với ứng dụng Slack và channel đã chọn khi cấu hình. Ứng dụng gửi HTTP POST tới URL đó với payload JSON; Slack tiếp nhận payload và đăng message vào channel tương ứng.

Webhook phù hợp với các thông báo có vòng đời đơn giản, ví dụ:

- Báo một lần khi dịch vụ chuyển sang trạng thái lỗi.
- Thông báo kết quả triển khai đã hoàn tất.
- Gửi một bản tổng hợp định kỳ vào channel vận hành.
- Đăng cảnh báo mà sau khi gửi không cần ứng dụng sửa hoặc xóa message cũ.

Webhook URL không phải một phiên Web API tổng quát. Ứng dụng không thể thêm tham số tùy ý để yêu cầu webhook trả lịch sử, tra cứu message theo nội dung, đổi message đã đăng hoặc xóa message. URL thường được gắn với channel khi cài đặt webhook; hãy quản lý từng URL như một đích gửi cố định thay vì xem nó là bộ định tuyến tới mọi channel.

| Nhu cầu | Chỉ dùng Incoming Webhook URL |
|---|---|
| Đăng message mới | Có |
| Đăng nội dung văn bản hoặc Block Kit | Có |
| Trả lời trong thread khi đã biết `thread_ts` phù hợp | Có, bằng payload có `thread_ts` |
| Đọc lịch sử hoặc tìm message | Không |
| Nhận `ts` của message vừa đăng từ phản hồi webhook | Không |
| Chỉnh sửa message đã đăng qua webhook URL | Không |
| Xóa message đã đăng qua webhook URL | Không |
| Thay đổi channel đích tùy ý cho mỗi request | Không nên giả định; URL được cấu hình cho một đích |

Vì vậy, quyết định dùng webhook cần dựa trên vòng đời của thông báo. Nếu message chỉ cần được đăng và giữ nguyên, webhook thường đủ. Nếu nghiệp vụ cần cập nhật trạng thái, sửa nội dung, xóa message hoặc truy vấn lại message đã gửi, hãy thiết kế luồng gửi bằng Web API ngay từ đầu.

## 2. Vì sao webhook không cập nhật hoặc xóa được message?

Một webhook request chỉ mang payload cần đăng. Slack phản hồi trạng thái tiếp nhận, thường là HTTP `200` với nội dung `ok`, chứ không trả về đối tượng message hoàn chỉnh hay timestamp `ts`. Ứng dụng biết request đã được chấp nhận nhưng không nhận được định danh message để truyền vào các thao tác quản lý.

Webhook URL cũng không cung cấp các phương thức như `chat.update`, `chat.delete`, `conversations.history` hoặc `conversations.replies`. Những thao tác đó thuộc Web API và cần access token có scope phù hợp. Biết webhook URL không đồng nghĩa ứng dụng có quyền gọi các phương thức Web API.

Các hệ quả thiết kế:

1. Không thể chỉ lưu webhook URL rồi kỳ vọng tìm lại message đã đăng.
2. Không có `ts` trong phản hồi webhook để ứng dụng dùng làm tham chiếu cập nhật hoặc xóa.
3. Không thể kiểm tra lịch sử channel bằng webhook URL để xác nhận message trước đó còn tồn tại.
4. Nếu nội dung gửi sai, ứng dụng cần gửi một thông báo đính chính hoặc dùng quy trình quản trị Slack phù hợp; không thể gọi lại webhook để sửa message cũ.
5. Nếu một quy trình bắt buộc phải quản lý message theo mã sự kiện, nên dùng Web API để đăng message gốc và lưu định danh trả về.

Đừng nhầm việc webhook có thể đăng một câu trả lời vào thread với khả năng quản lý message. `thread_ts` chỉ cho Slack biết message mới thuộc thread nào. Nó không cấp quyền sửa hoặc xóa message gốc hay câu trả lời vừa đăng.

## 3. Gửi message mới và trả lời trong thread bằng webhook

Webhook có thể nhận payload chứa `text` và `blocks`. Khi cần trả lời vào một thread đã tồn tại trong channel gắn với webhook, payload có thể thêm `thread_ts` của message gốc.

Ví dụ payload gửi một thông báo mới:

```json
{
  "text": "payment-api đang gặp lỗi kết nối cơ sở dữ liệu."
}
```

Ví dụ payload trả lời trong thread:

```json
{
  "text": "Đã xác định nguyên nhân, nhóm vận hành đang khôi phục kết nối.",
  "thread_ts": "1732100000.000100"
}
```

`thread_ts` phải là timestamp của message gốc trong đúng conversation mà webhook được cấu hình. Nếu timestamp thuộc channel khác hoặc không hợp lệ, Slack không thể đặt message vào thread mong muốn. Nếu message gốc cũng được đăng bằng webhook, ứng dụng không nhận `ts` từ phản hồi webhook; cần có nguồn định danh khác đã được thiết kế và kiểm chứng trước khi gửi reply. Khi không có `thread_ts` đáng tin cậy, gửi message mới thay vì đoán timestamp.

Message trả lời bằng webhook cũng có giới hạn quản lý giống message gốc: phản hồi webhook không cung cấp `ts` của reply để ứng dụng cập nhật hoặc xóa sau này. Nếu mỗi cập nhật phải có trạng thái riêng, cần lưu mã sự kiện và cân nhắc Web API.

## 4. Cách xử lý khi nội dung đã gửi cần sửa

Vì webhook không sửa được message đã đăng, ứng dụng nên có chính sách đính chính rõ ràng. Chẳng hạn:

- Gửi một message mới bắt đầu bằng nhãn **Đính chính** và tham chiếu cảnh báo cũ bằng mã sự kiện.
- Nêu rõ thông tin nào sai và thông tin thay thế là gì.
- Nếu sự kiện đang diễn ra, gửi cập nhật trong thread khi đã có `thread_ts` hợp lệ.
- Đánh dấu sự kiện trong hệ thống nội bộ là đã đính chính để các lần xử lý sau dùng dữ liệu đúng.
- Không gửi lại nguyên văn cảnh báo cũ nếu điều đó làm người đọc hiểu nhầm hoặc tạo thêm nhiễu.

Ví dụ nội dung đính chính:

```text
ĐÍNH CHÍNH — INC-2026-0042
Thông báo trước ghi nhận payment-api mất kết nối cơ sở dữ liệu.
Kiểm tra lại cho thấy lỗi nằm ở dịch vụ định tuyến mạng.
Trạng thái hiện tại: đã khôi phục; vui lòng dùng cập nhật này làm thông tin chính xác.
```

Đính chính là một message mới, không làm thay đổi nội dung cũ. Nếu thông tin cũ chứa bí mật, dữ liệu cá nhân hoặc nội dung bị gửi sai phạm vi, không nên chỉ gửi một message đính chính rồi coi vấn đề đã được xử lý. Hãy kích hoạt quy trình ứng phó dữ liệu và yêu cầu người có quyền trong workspace xử lý message cũ theo chính sách quản trị. Ứng dụng không thể xóa nó bằng webhook URL.

## 5. Khi nào cần chuyển sang Web API?

Hãy dùng Web API nếu message có vòng đời do ứng dụng quản lý. Một số nhu cầu điển hình:

- Cập nhật một cảnh báo khi trạng thái thay đổi từ đang xử lý sang đã khôi phục.
- Xóa một message do ứng dụng đăng khi nghiệp vụ yêu cầu thu hồi và chính sách cho phép.
- Lưu `ts` để mọi cập nhật tiếp theo dùng đúng message gốc.
- Đọc hoặc đối soát lịch sử message theo quyền API đã cấp.
- Định tuyến động giữa nhiều channel hoặc DM.

Với `chat.postMessage`, Slack trả về thông tin message, trong đó có `channel` và `ts` khi thành công. Ứng dụng cần lưu hai giá trị này cùng `event_id` nội bộ. Khi cần sửa, gọi `chat.update` với đúng channel và timestamp. Khi cần xóa, gọi `chat.delete` với cùng định danh. Các thao tác quản lý message cần token và scope phù hợp, đồng thời message phải thuộc danh tính mà token có quyền quản lý, thường là message do chính bot đã đăng.

Ví dụ luồng Web API:

```text
chat.postMessage(channel, text)
        |
        v
Lưu channel + ts + event_id
        |
        +---- trạng thái thay đổi ----> chat.update(channel, ts, new_text)
        |
        +---- cần thu hồi -----------> chat.delete(channel, ts)
```

Không dựa vào khả năng `chat.update` hoặc `chat.delete` để quản lý message đã gửi qua webhook. Nếu cần chỉnh sửa hoặc xóa có kiểm soát, hãy đăng message gốc bằng Web API để ứng dụng nhận và lưu định danh ngay lúc gửi.

## 6. Ví dụ quản lý vòng đời bằng Slack Java SDK

Ứng dụng cần bot token được cấp scope `chat:write`. Token được nạp từ secret manager hoặc biến môi trường, không đặt trực tiếp trong source code:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
```

Ví dụ service gửi message và lưu định danh trả về:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;
import org.springframework.stereotype.Service;

public record SlackMessageRef(String channelId, String ts) {}

@Service
public class ManagedSlackMessageService {
    private final MethodsClient methods;

    public ManagedSlackMessageService(MethodsClient methods) {
        this.methods = methods;
    }

    public SlackMessageRef post(String channelId, String text)
            throws IOException, SlackApiException {
        ChatPostMessageResponse response = methods.chatPostMessage(
                ChatPostMessageRequest.builder()
                        .channel(channelId)
                        .text(text)
                        .build());

        if (!response.isOk()) {
            throw new IllegalStateException(
                    "Slack rejected message: " + response.getError());
        }

        return new SlackMessageRef(response.getChannel(), response.getTs());
    }
}
```

Khi `post` thành công, lưu `SlackMessageRef` vào kho dữ liệu gắn với `event_id`. Không chỉ lưu `ts` vì timestamp chỉ có ý nghĩa cùng conversation và workspace tương ứng. Nếu ứng dụng phục vụ nhiều workspace, khóa dữ liệu nên bao gồm workspace hoặc installation ID.

Ví dụ cập nhật message đã được ứng dụng đăng:

```java
import com.slack.api.methods.request.chat.ChatUpdateRequest;
import com.slack.api.methods.response.chat.ChatUpdateResponse;

public void update(SlackMessageRef ref, String newText)
        throws IOException, SlackApiException {
    ChatUpdateResponse response = methods.chatUpdate(
            ChatUpdateRequest.builder()
                    .channel(ref.channelId())
                    .ts(ref.ts())
                    .text(newText)
                    .build());

    if (!response.isOk()) {
        throw new IllegalStateException(
                "Slack could not update message: " + response.getError());
    }
}
```

Ví dụ xóa message đã được ứng dụng đăng:

```java
import com.slack.api.methods.request.chat.ChatDeleteRequest;
import com.slack.api.methods.response.chat.ChatDeleteResponse;

public void delete(SlackMessageRef ref)
        throws IOException, SlackApiException {
    ChatDeleteResponse response = methods.chatDelete(
            ChatDeleteRequest.builder()
                    .channel(ref.channelId())
                    .ts(ref.ts())
                    .build());

    if (!response.isOk()) {
        throw new IllegalStateException(
                "Slack could not delete message: " + response.getError());
    }
}
```

Các đoạn code là phần minh họa các phương thức SDK; đặt chúng trong cùng service hoặc inject `MethodsClient` theo cấu trúc Spring của dự án. Trước khi gọi update/delete, kiểm tra bản ghi message thuộc đúng workspace và đúng bot installation. Slack vẫn có thể từ chối nếu message không thuộc quyền quản lý của token, channel không còn khả dụng hoặc token thiếu scope.

## 7. Lưu định danh và trạng thái gửi

Khi dùng Web API, nên lưu một bản ghi giao nhận cho mỗi message. Một cấu trúc dữ liệu minh họa:

```text
event_id: INC-2026-0042
workspace_id: T0123456789
delivery_mode: WEB_API
channel_id: C0123456789
message_ts: 1732100000.000100
status: SENT
```

Với webhook, lưu được trạng thái request ở phía ứng dụng nhưng không có `message_ts` từ phản hồi webhook:

```text
event_id: INC-2026-0042
delivery_mode: INCOMING_WEBHOOK
destination_key: support-alerts
payload_hash: sha256:example
http_status: 200
response_body: ok
status: ACCEPTED
```

`ACCEPTED` ở đây có nghĩa endpoint đã phản hồi thành công theo giao thức webhook; nó không phải bằng chứng rằng ứng dụng có thể tìm lại hoặc quản lý message bằng API. Không lưu webhook URL đầy đủ trong bản ghi giao nhận. Chỉ lưu một khóa đích cấu hình như `support-alerts`, còn URL được lấy từ secret manager khi gửi.

Nếu dùng webhook cho thông báo một chiều, có thể đưa mã sự kiện vào nội dung hoặc một phần context của Block Kit để người vận hành đối chiếu với bản ghi nội bộ. Mã tương quan giúp người đọc và đội hỗ trợ nhận ra message, nhưng không thay thế `channel` và `ts` khi cần gọi Web API quản lý message.

## 8. Retry và nguy cơ gửi trùng

Webhook không trả về message timestamp. Vì vậy, khi request timeout sau khi Slack có thể đã nhận payload, ứng dụng không thể dựa vào phản hồi để biết chắc message đã xuất hiện hay chưa. Gửi lại ngay có thể tạo một message trùng.

Thiết kế gửi nên có:

- `event_id` duy nhất cho sự kiện nghiệp vụ.
- Outbox hoặc bảng trạng thái giao nhận để tránh nhiều worker gửi cùng một sự kiện.
- Trạng thái rõ ràng như `PENDING`, `SENDING`, `ACCEPTED`, `FAILED` và `UNKNOWN`.
- Giới hạn retry và backoff có jitter cho lỗi tạm thời.
- Tôn trọng `Retry-After` khi Slack trả HTTP `429`.
- Quy trình đối soát hoặc xử lý thủ công cho timeout có kết quả chưa xác định.

Không coi mọi HTTP lỗi là có thể retry. Lỗi payload, URL bị thu hồi hoặc cấu hình đích sai cần sửa nguyên nhân. Với timeout, đặt trạng thái `UNKNOWN` nếu không thể xác định request đã được Slack tiếp nhận hay chưa; quyết định retry cần cân nhắc nguy cơ gửi trùng và mức độ quan trọng của cảnh báo.

Nếu ứng dụng phải có khả năng xác nhận chính xác message nào đã được tạo, chỉnh sửa nó hoặc xóa nó sau đó, Web API cung cấp luồng quản lý phù hợp hơn: gửi bằng `chat.postMessage`, nhận `channel` và `ts`, lưu định danh rồi thực hiện thao tác tiếp theo.

## 9. Bảo vệ và luân chuyển webhook URL

Webhook URL là bí mật dạng bearer: bất kỳ ai có URL đều có thể thử đăng nội dung vào đích mà webhook được gắn với. URL không cấp quyền đọc lịch sử channel, nhưng nếu bị lộ có thể bị lợi dụng để spam hoặc đăng nội dung giả mạo trong channel.

- Lưu URL trong secret manager hoặc biến môi trường, ví dụ `SLACK_INCOMING_WEBHOOK_URL`.
- Không commit URL vào Git, file cấu hình chia sẻ, log, ticket hoặc tài liệu công khai.
- Không hiển thị URL trong exception, tracing span hoặc thông báo lỗi.
- Phân tách webhook theo môi trường và đích gửi; không dùng URL thử nghiệm trong production.
- Khi URL bị lộ, thu hồi hoặc xoay vòng webhook trong cấu hình ứng dụng Slack, cập nhật secret và xác nhận URL mới hoạt động.
- Giới hạn quyền đọc secret cho đúng dịch vụ cần gửi.

Nếu webhook URL bị lộ và message sai đã được đăng, xoay vòng URL chỉ ngăn việc tiếp tục sử dụng URL cũ; nó không tự xóa các message đã xuất hiện. Việc xử lý message cũ cần người có quyền trong Slack hoặc quy trình quản trị riêng. Không nhầm lẫn thu hồi thông tin xác thực với thu hồi nội dung đã gửi.

## 10. Lựa chọn kiến trúc theo nhu cầu quản lý

| Yêu cầu | Cách triển khai phù hợp | Dữ liệu cần lưu |
|---|---|---|
| Chỉ đăng cảnh báo một lần vào channel cố định | Incoming Webhook | `event_id`, khóa đích, trạng thái HTTP và payload hash |
| Gửi cập nhật vào thread đã biết | Webhook có `thread_ts` hoặc Web API | Conversation ID và timestamp gốc đã được xác nhận |
| Cần sửa message khi trạng thái thay đổi | Web API `chat.postMessage` + `chat.update` | Workspace, channel ID và message `ts` |
| Cần xóa message theo nghiệp vụ | Web API `chat.postMessage` + `chat.delete` | Workspace, channel ID và message `ts` |
| Cần đọc lại hoặc đối soát message | Web API và scope đọc tương ứng | ID message và quyền truy cập cần thiết |
| Cần chọn channel hoặc DM theo từng sự kiện | Web API và bộ định tuyến | Installation/workspace, conversation ID, người nhận và kết quả gửi |

Một hệ thống có thể dùng cả hai cách: webhook cho cảnh báo cố định, một chiều; Web API cho message có trạng thái và cần quản lý. Hãy phân biệt hai luồng trong cấu hình và dữ liệu giao nhận để không gọi nhầm thao tác quản lý lên message chỉ có tham chiếu webhook.

## 11. Kiểm thử giới hạn webhook và luồng quản lý Web API

Kiểm thử cần xác nhận ứng dụng hiểu đúng khả năng của từng cơ chế gửi.

Với Incoming Webhook:

1. Gửi payload hợp lệ và xác nhận HTTP status cùng response body `ok`.
2. Xác nhận ứng dụng không chờ `ts` hoặc message ID trong phản hồi webhook.
3. Xác nhận cấu hình không cho phép chọn một channel tùy ý ngoài đích đã gắn với webhook.
4. Gửi reply với `thread_ts` hợp lệ trong đúng channel và kiểm tra message xuất hiện trong thread.
5. Gửi payload có `thread_ts` sai và xác nhận lỗi được ghi nhận, không retry vô hạn.
6. Mô phỏng timeout để kiểm tra trạng thái `UNKNOWN` và chính sách chống gửi trùng.
7. Xác nhận log và exception không chứa webhook URL.

Với Web API:

1. Gọi `chat.postMessage`, xác nhận response thành công và lưu `channel` cùng `ts`.
2. Gọi `chat.update` với đúng cặp định danh và xác nhận nội dung thay đổi.
3. Gọi `chat.delete` cho message thử nghiệm do bot đăng và xác nhận kết quả.
4. Kiểm tra lỗi khi sử dụng `ts` không thuộc channel hoặc message không thuộc quyền quản lý của bot.
5. Kiểm tra token thiếu scope và xử lý lỗi mà không lộ token.
6. Xác nhận trạng thái nội bộ thay đổi chỉ sau khi Slack trả kết quả tương ứng.

Chạy integration test trên workspace thử nghiệm và channel dành riêng cho kiểm thử. Không dùng channel production để thử xóa message. Không dùng message thật của người dùng khác để kiểm tra quyền update/delete.

## 12. Ví dụ chọn cơ chế cho cảnh báo vận hành

Giả sử hệ thống hỗ trợ gửi cảnh báo khi `payment-api` bắt đầu suy giảm. Nếu yêu cầu chỉ là đăng một thông báo vào `#support-alerts`, Incoming Webhook là lựa chọn đơn giản. Ứng dụng gửi payload một lần, lưu `event_id`, khóa đích và kết quả HTTP. Khi có thông tin mới, ứng dụng gửi một message cập nhật hoặc trả lời trong thread nếu đã có timestamp gốc đáng tin cậy.

Nếu yêu cầu nghiệp vụ là một message duy nhất phải thay đổi theo trạng thái, ví dụ nội dung ban đầu là “Đang điều tra”, sau đó đổi thành “Đã khôi phục”, hãy dùng Web API. Ứng dụng đăng message gốc bằng `chat.postMessage`, lưu `channel` và `ts`, rồi gọi `chat.update` mỗi khi trạng thái thay đổi. Nếu sự kiện bị hủy và cần xóa message theo chính sách, ứng dụng có thể gọi `chat.delete` trên message do bot quản lý.

Nếu ứng dụng hiện chỉ có webhook URL nhưng yêu cầu sản phẩm mới phát sinh khả năng chỉnh sửa hoặc xóa, cần thay đổi cách gửi và cấp quyền Web API phù hợp. Không thể bổ sung chức năng quản lý message chỉ bằng cách thêm trường vào payload webhook hoặc lưu lại URL. Hãy xác định rõ message nào thuộc luồng một chiều và message nào cần vòng đời được quản lý trước khi triển khai.

## Kết luận

Incoming Webhook URL phù hợp để đăng message một chiều vào đích đã cấu hình. Nó không cung cấp lịch sử, message timestamp hoặc thao tác chỉnh sửa và xóa; `thread_ts` chỉ giúp đăng reply vào thread đã biết. Khi cần quản lý vòng đời message, hãy dùng Web API để đăng message gốc, lưu workspace, channel ID và `ts`, sau đó gọi `chat.update` hoặc `chat.delete` bằng token có quyền phù hợp. Thiết kế rõ hai loại luồng gửi, bảo vệ webhook URL và kiểm soát retry giúp hệ thống thông báo vận hành an toàn, dễ truy vết và ít gây nhiễu.
