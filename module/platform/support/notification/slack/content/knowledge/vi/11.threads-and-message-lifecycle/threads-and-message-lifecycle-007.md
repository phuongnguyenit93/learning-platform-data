# Dùng `chat.getPermalink` để liên kết đến thông báo đã gửi

Sau khi ứng dụng gửi một thông báo vào Slack, người nhận thường cần mở đúng thông điệp để xem ngữ cảnh, trao đổi trong thread hoặc kiểm tra trạng thái xử lý. Slack Web API cung cấp method `chat.getPermalink` để lấy URL cố định dẫn tới một message đã tồn tại. Ứng dụng cần cung cấp channel ID và timestamp (`ts`) của message; Slack trả về permalink để dùng trong log, trang quản trị hoặc một thông báo khác.

Trong hệ thống Java/Spring, hãy lưu `channel` và `ts` từ response của `chat.postMessage` ngay sau khi gửi thành công. Sau đó gọi `chat.getPermalink` với đúng hai giá trị này. Không tự ghép URL từ tên channel hoặc đoán cấu trúc URL của Slack, vì permalink do Slack trả về là nguồn chính xác cho message cụ thể.

```mermaid
flowchart TD
    A[Su kien nghiep vu] --> B[chat.postMessage]
    B --> C{ok true?}
    C -->|Khong| D[Phan loai loi gui]
    C -->|Co| E[Luu channel va ts]
    E --> F[chat.getPermalink]
    F --> G{Lay duoc permalink?}
    G -->|Co| H[Luu permalink]
    G -->|Khong| I[Retry rieng buoc tra cuu link]
    H --> J[Gan link vao Block Kit hoac log]
```

## 1. Permalink là gì?

Permalink là URL Slack tạo để mở một thông điệp cụ thể. Khi người nhận mở liên kết, Slack điều hướng tới workspace và conversation chứa message đó, nếu tài khoản của họ có quyền truy cập. Liên kết giúp người trực mở đúng cảnh báo thay vì phải tìm thủ công giữa nhiều message trong channel.

Permalink hữu ích trong các trường hợp:

- Đưa liên kết tới cảnh báo gốc vào trang incident hoặc ticket nội bộ.
- Lưu đường dẫn Slack cùng mã giao dịch, ticket hoặc incident.
- Tạo nút “Mở thông báo Slack” trong Block Kit.
- Chia sẻ tham chiếu tới một message cụ thể giữa các thành viên cùng workspace.
- Dẫn người xử lý tới thông điệp gốc trước khi họ đọc hoặc trả lời trong thread.

Permalink không cấp quyền truy cập. Nếu message nằm trong channel riêng tư, người mở link vẫn phải đăng nhập vào workspace phù hợp và có quyền xem channel. URL không biến nội dung riêng tư thành công khai.

## 2. Lấy `channel` và `ts` sau khi gửi message

Method `chat.postMessage` trả về thông tin message được tạo, trong đó các trường quan trọng để lấy permalink là:

- `channel`: ID của conversation chứa message.
- `ts`: timestamp định danh message trong conversation.

Ví dụ response:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1712345678.000100",
  "message": {
    "text": "Thanh toán PAY-1042 thất bại trong production."
  }
}
```

Lưu `ts` dưới dạng chuỗi. Không parse thành `float`, `double` hoặc số thập phân để lưu trữ, vì việc chuyển kiểu có thể làm mất độ chính xác và khiến timestamp không còn khớp với Slack. Cũng không tạo lại `ts` từ thời gian hệ thống của ứng dụng.

Ví dụ gọi API bằng Slack Java SDK:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackMessageSender {
    private final MethodsClient methods;

    public SlackMessageSender(MethodsClient methods) {
        this.methods = methods;
    }

    public ChatPostMessageResponse send(String channelId, String text) throws Exception {
        return methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );
    }
}
```

Chỉ tiếp tục lấy permalink khi response có `isOk() == true` và có `channel`, `ts` hợp lệ. Nếu `ok` là `false`, xử lý `error` của lần gửi trước; không gọi `chat.getPermalink` với dữ liệu chưa được Slack xác nhận.

## 3. Gọi `chat.getPermalink`

Method `chat.getPermalink` nhận hai tham số chính:

| Tham số | Ý nghĩa |
|---|---|
| `channel` | Channel/conversation ID chứa message |
| `message_ts` | Timestamp của message cần lấy liên kết |

Request JSON minh họa:

```json
{
  "channel": "C0123456789",
  "message_ts": "1712345678.000100"
}
```

Response thành công có trường `permalink`:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "permalink": "https://workspace.slack.com/archives/C0123456789/p1712345678000100"
}
```

URL trên chỉ minh họa hình dạng response. Ứng dụng phải sử dụng nguyên giá trị `permalink` Slack trả về, không tự tạo URL bằng cách ghép channel ID và timestamp.

Với Slack Java SDK, có thể gọi:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatGetPermalinkResponse;

public class SlackPermalinkClient {
    private final MethodsClient methods;

    public SlackPermalinkClient(MethodsClient methods) {
        this.methods = methods;
    }

    public ChatGetPermalinkResponse get(String channelId, String messageTs)
        throws Exception {
        return methods.chatGetPermalink(request -> request
            .channel(channelId)
            .messageTs(messageTs)
        );
    }
}
```

Tên kiểu response và chữ ký SDK cần được đối chiếu với phiên bản dependency mà dự án đang sử dụng. Khi response có `isOk() == true`, lấy URL bằng `getPermalink()`. Nếu `isOk()` là `false`, đọc `getError()` để phân loại. Không đánh dấu permalink đã sẵn sàng nếu trường URL rỗng hoặc thiếu.

## 4. Kết hợp gửi message và lấy permalink trong Spring

Có thể đặt thao tác gửi và lấy permalink trong một service ứng dụng, nhưng vẫn nên giữ hai kết quả độc lập. Gửi message là thao tác tạo dữ liệu trên Slack; lấy permalink là thao tác tra cứu URL cho message đã tạo.

Ví dụ service:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import org.springframework.stereotype.Service;

@Service
public class SlackNotificationService {
    private final MethodsClient methods;

    public SlackNotificationService(MethodsClient methods) {
        this.methods = methods;
    }

    public NotificationResult sendAndResolveLink(
        String channelId,
        String text
    ) throws Exception {
        ChatPostMessageResponse sent = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!sent.isOk()) {
            return NotificationResult.sendFailed(sent.getError());
        }

        String actualChannel = sent.getChannel();
        String messageTs = sent.getTs();
        if (actualChannel == null || messageTs == null) {
            return NotificationResult.sentWithoutLink(actualChannel, messageTs);
        }

        var linkResponse = methods.chatGetPermalink(request -> request
            .channel(actualChannel)
            .messageTs(messageTs)
        );

        if (!linkResponse.isOk() || linkResponse.getPermalink() == null) {
            return NotificationResult.sentWithoutLink(
                actualChannel,
                messageTs
            );
        }

        return NotificationResult.sent(
            actualChannel,
            messageTs,
            linkResponse.getPermalink()
        );
    }
}
```

Mô hình kết quả có thể phân biệt gửi thất bại với gửi thành công nhưng chưa lấy được link:

```java
public record NotificationResult(
    boolean sent,
    String channelId,
    String messageTs,
    String permalink,
    String errorCode
) {
    public static NotificationResult sendFailed(String error) {
        return new NotificationResult(false, null, null, null, error);
    }

    public static NotificationResult sentWithoutLink(
        String channelId,
        String messageTs
    ) {
        return new NotificationResult(true, channelId, messageTs, null, null);
    }

    public static NotificationResult sent(
        String channelId,
        String messageTs,
        String permalink
    ) {
        return new NotificationResult(true, channelId, messageTs, permalink, null);
    }
}
```

Đây là ví dụ minh họa luồng chính. Trong code production, nên giữ cả mã lỗi của bước lấy permalink trong một trường riêng để vận hành có thể điều tra. Không trả `sent = false` chỉ vì bước lấy URL thất bại: Slack có thể đã tạo message thành công và người nhận đã nhìn thấy cảnh báo.

## 5. Lưu tham chiếu message và permalink

Nếu ứng dụng cần liên kết lại thông báo sau này, hãy lưu tham chiếu Slack cùng định danh nghiệp vụ. Một bản ghi có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| `event_id` | ID sự kiện nội bộ dùng chống xử lý lặp |
| `workspace_key` | Workspace đã gửi thông báo |
| `channel_id` | Conversation chứa message |
| `message_ts` | Timestamp của message gốc |
| `thread_ts` | Timestamp của message cha nếu bản ghi là reply trong thread |
| `permalink` | URL Slack trả về từ `chat.getPermalink` |
| `send_status` | Trạng thái gửi message |
| `permalink_status` | Trạng thái lấy URL |
| `created_at` | Thời điểm ứng dụng ghi nhận |

Không phải bản ghi nào cũng có `thread_ts`. Với message cấp channel, `message_ts` chính là timestamp của message đó; nếu đây là reply, lưu thêm timestamp của message cha để biết reply thuộc thread nào.

Nên lưu `channel_id` và `message_ts` ngay sau khi `chat.postMessage` thành công, trước khi phụ thuộc vào bước lấy permalink. Có thể dùng trạng thái `SENT_LINK_PENDING`, sau đó cập nhật thành `SENT_LINK_READY` khi lấy được URL. Nếu API lấy permalink tạm thời thất bại, worker có thể thử lại bước tra cứu mà không gửi lại message.

Ví dụ luồng lưu dữ liệu:

1. Nhận sự kiện và kiểm tra `event_id` đã được xử lý chưa.
2. Gửi message bằng `chat.postMessage`.
3. Nếu `ok: true`, lưu `channel`, `ts` và trạng thái gửi thành công.
4. Gọi `chat.getPermalink` bằng chính hai giá trị vừa lưu.
5. Lưu permalink và đánh dấu trạng thái link sẵn sàng.
6. Nếu bước 4 thất bại, lên lịch tra cứu lại bằng dữ liệu đã lưu.

Thiết kế này tránh gửi trùng khi lần gửi đầu thành công nhưng request lấy permalink bị timeout. Không chạy lại toàn bộ `sendAndResolveLink` theo cách tạo message mới nếu chỉ bước lấy URL thất bại.

## 6. Liên kết tới message gốc và reply trong thread

Slack thread có message gốc và các reply. Khi gửi reply bằng `chat.postMessage`, ứng dụng truyền `thread_ts` là timestamp của message gốc. Response của lần gửi reply vẫn trả về `ts` riêng cho reply đó.

Có hai mục tiêu liên kết khác nhau:

- Muốn mở message gốc và toàn bộ ngữ cảnh thread: dùng channel ID cùng timestamp của message gốc khi gọi `chat.getPermalink`.
- Muốn mở một reply cụ thể: dùng channel ID cùng `ts` của reply đó.

Ví dụ:

```java
String rootTs = "1712345678.000100";

var reply = methods.chatPostMessage(request -> request
    .channel(channelId)
    .threadTs(rootTs)
    .text("Nhóm trực đã bắt đầu kiểm tra giao dịch.")
);

if (reply.isOk()) {
    String replyTs = reply.getTs();
    var rootLink = methods.chatGetPermalink(request -> request
        .channel(reply.getChannel())
        .messageTs(rootTs)
    );
    var replyLink = methods.chatGetPermalink(request -> request
        .channel(reply.getChannel())
        .messageTs(replyTs)
    );
}
```

Ví dụ gọi hai lần chỉ nhằm minh họa hai đích liên kết. Trong ứng dụng thật, chỉ lấy permalink của root hoặc reply khi có nhu cầu. Lưu `rootTs` và `replyTs` dưới dạng chuỗi; không thay `thread_ts` bằng timestamp của reply khi muốn tiếp tục trả lời cùng thread.

Nếu hệ thống gửi nhiều thông báo cho cùng một incident, nên lưu riêng tham chiếu của từng channel và từng message gốc. Một incident có thể có nhiều thread độc lập ở các channel khác nhau.

## 7. Đưa permalink vào Block Kit

Sau khi có permalink, có thể tạo nút URL trong `actions` block để người nhận mở đúng thông điệp Slack. Ví dụ, một trang quản trị nội bộ có thể hiển thị nút “Mở thông báo gốc” trỏ tới permalink đã lưu.

```json
{
  "type": "actions",
  "elements": [
    {
      "type": "button",
      "text": {
        "type": "plain_text",
        "text": "Mở thông báo Slack"
      },
      "url": "https://workspace.slack.com/archives/C0123456789/p1712345678000100",
      "action_id": "open_slack_message"
    }
  ]
}
```

URL trong ví dụ là giá trị minh họa. Khi tạo button, dùng chính permalink đã nhận từ Slack. Button có trường `url` thực hiện điều hướng; nó không cần Interactivity callback chỉ để mở liên kết. Nếu button cần thực hiện thao tác nghiệp vụ, hãy dùng action phù hợp và xác minh request tương tác ở backend.

Có thể chèn permalink vào nội dung mrkdwn dưới dạng liên kết có nhãn:

```text
<https://workspace.slack.com/archives/C0123456789/p1712345678000100|Mở thông báo gốc>
```

Hãy escape dữ liệu động theo quy tắc Slack mrkdwn và không cho client bên ngoài cung cấp URL tùy ý. Link nên được lấy từ kết quả Slack hoặc từ registry tham chiếu đã lưu và xác minh.

## 8. Incoming Webhook và giới hạn khi lấy permalink

Incoming Webhook phù hợp để gửi thông điệp một chiều tới channel đã gắn với webhook. Response thường chỉ xác nhận request được chấp nhận, chẳng hạn body `ok`; nó không cung cấp đầy đủ `channel` và `ts` như response `chat.postMessage`.

Vì `chat.getPermalink` cần channel ID và message timestamp, ứng dụng không thể gọi method này chỉ từ webhook URL hoặc từ nội dung payload. Nếu quy trình bắt buộc phải lưu permalink ngay sau khi gửi, Slack Web API với bot token thường phù hợp hơn vì ứng dụng nhận được `channel` và `ts` sau khi tạo message.

Nếu hệ thống vẫn dùng Incoming Webhook, cần một cơ chế khác để có tham chiếu message, chẳng hạn luồng sự kiện Slack được cấu hình và xử lý để nhận timestamp của message, hoặc chuyển loại thông báo cần permalink sang Web API. Không giả định webhook URL có thể được đảo ngược thành channel ID hoặc timestamp.

## 9. Lỗi khi gọi `chat.getPermalink`

Lấy permalink là một request API riêng và có thể thất bại dù message đã được gửi thành công. Một số tình huống cần phân loại:

| Tình huống | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `ok: false` | Slack từ chối request tra cứu | Đọc `error` và kiểm tra tham số/quyền |
| Channel không tìm thấy | Sai channel ID, token thuộc workspace khác hoặc conversation không truy cập được | Đối chiếu channel ID và workspace đã gửi |
| Message không tìm thấy | `message_ts` sai, message không còn khả dụng hoặc không thuộc channel đã truyền | Dùng `ts` nguyên gốc từ response gửi và channel tương ứng |
| `invalid_auth` | Token không hợp lệ hoặc bị thu hồi | Kiểm tra secret và cài đặt Slack app |
| HTTP 429 | Rate limit | Tôn trọng `Retry-After` |
| Timeout hoặc HTTP 5xx | Lỗi mạng hoặc dịch vụ tạm thời | Retry riêng thao tác lấy permalink với giới hạn |
| Response thành công nhưng thiếu URL | Response không đầy đủ hoặc SDK/API version không tương thích | Ghi nhận lỗi adapter và kiểm tra response thực tế |

Tên mã lỗi cụ thể phụ thuộc method và response Slack. Hãy dựa vào `error` thực tế thay vì giả định mọi trường hợp đều có cùng mã.

Điểm quan trọng là không gửi lại message chỉ vì không lấy được permalink. Hãy giữ trạng thái message đã gửi, channel ID và timestamp; sau đó retry `chat.getPermalink` nếu lỗi có thể tạm thời. Nếu lỗi là dữ liệu hoặc quyền, sửa nguyên nhân trước khi thử lại.

## 10. Retry, rate limit và tính nhất quán

`chat.getPermalink` không tạo message mới, nên có thể được retry độc lập mà không tạo thêm thông điệp trong channel. Dù vậy, vẫn cần giới hạn số lần thử và tuân thủ rate limit.

- Khi Slack trả HTTP 429, đọc header `Retry-After` và lên lịch request sau thời gian được yêu cầu.
- Với HTTP 5xx hoặc lỗi mạng tạm thời, dùng exponential backoff kèm jitter.
- Với lỗi channel/message không tìm thấy, xác minh tham số và quyền trước khi retry.
- Không gọi liên tục cho cùng message nếu permalink đã được lưu và vẫn còn dùng được.
- Ghi nhận `event_id`, `channel_id`, `message_ts`, attempt count và error code để theo dõi.

Không nên giữ một transaction cơ sở dữ liệu mở trong suốt hai request mạng. Có thể lưu trạng thái `SENT_LINK_PENDING`, commit, rồi worker riêng gọi `chat.getPermalink` và cập nhật link. Cách này giảm thời gian giữ transaction và giúp tiến trình phục hồi nếu ứng dụng dừng sau khi Slack đã tạo message.

Nếu lần gửi message timeout và không biết Slack đã tạo message hay chưa, đây là tình huống khác với lỗi lấy permalink. Cần xử lý kết quả gửi chưa xác định bằng event ID, đối soát hoặc cơ chế deduplication; không dùng retry permalink để thay thế việc xác định message đã tồn tại.

## 11. Bảo vệ và chia sẻ permalink

Permalink không phải bot token hay webhook secret, nhưng nó có thể tiết lộ workspace, channel và tham chiếu tới nội dung nội bộ. Hãy xử lý link theo chính sách dữ liệu của tổ chức:

- Chỉ hiển thị cho người dùng được phép xem thông tin incident hoặc ticket tương ứng.
- Không đưa nội dung nhạy cảm vào query parameter của URL nội bộ hoặc link Slack.
- Không dùng permalink làm cơ chế xác thực hoặc thay thế kiểm tra quyền ở ứng dụng.
- Khi gửi link tới email, ticket hoặc hệ thống bên ngoài, xác nhận người nhận có quyền truy cập workspace và channel.
- Không ghi raw message payload hoặc secret cùng với permalink trong log.

Người mở permalink có thể được yêu cầu đăng nhập Slack hoặc chuyển workspace. Nếu họ không phải thành viên của channel riêng tư, Slack sẽ không cấp quyền chỉ vì họ có URL. Ứng dụng nội bộ nên hiển thị thông báo phù hợp khi người dùng không thể truy cập link.

## 12. Kiểm thử việc lấy permalink

Có thể kiểm thử phần lớn logic bằng cách mock `MethodsClient`, không cần gửi message thật tới workspace.

**Unit test cho luồng gửi:** khi `chat.postMessage` trả `ok: true`, service truyền đúng `channel` và `ts` sang `chat.getPermalink`. Khi `ok: false`, service không gọi method lấy link.

**Unit test cho response permalink:** khi `chat.getPermalink` trả `ok: true` và URL, service lưu permalink. Khi trả `ok: false`, service giữ trạng thái đã gửi thành công nhưng đánh dấu link đang chờ hoặc lỗi.

**Test retry:** mô phỏng HTTP 429 và xác nhận worker dùng `Retry-After`; mô phỏng timeout ở bước lấy link và xác nhận không gọi lại `chat.postMessage`.

**Test thread:** xác nhận root link dùng root timestamp, reply link dùng reply timestamp và cả hai request đều dùng cùng channel ID của thread.

**Test quyền:** mô phỏng channel không truy cập được, message không tìm thấy và token không hợp lệ; xác nhận lỗi được phân loại mà không tạo message trùng.

**Integration test:** gửi một thông điệp thử nghiệm tới channel riêng, lấy permalink bằng token của app, mở link bằng tài khoản thành viên và xác nhận nó dẫn tới đúng message. Không dùng nội dung khách hàng hoặc dữ liệu production trong test.

Các tình huống cơ bản:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Gửi thành công, lấy permalink thành công | Lưu channel ID, ts và permalink |
| Gửi thất bại | Không gọi `chat.getPermalink` |
| Gửi thành công, lấy permalink timeout | Giữ trạng thái message đã gửi; retry riêng lookup |
| Sai channel ID hoặc ts | Ghi lỗi tra cứu, không gửi message khác |
| Reply trong thread | Dùng ts của reply hoặc root theo đích liên kết |
| Webhook không trả ts | Không giả định có thể lấy permalink trực tiếp |
| Link tới channel riêng tư | Chỉ người có quyền channel mới mở được nội dung |

## 13. Ví dụ tổng hợp: lưu liên kết cho cảnh báo thanh toán

Giả sử ứng dụng gửi cảnh báo `PaymentFailed` tới channel `payments-on-call` bằng `chat.postMessage`. Slack trả `channel = C0123456789` và `ts = 1712345678.000100`. Ứng dụng lưu hai giá trị này cùng `eventId` và trạng thái `SENT_LINK_PENDING`.

Worker lấy bản ghi đang chờ, gọi `chat.getPermalink` bằng channel ID và timestamp đã lưu. Khi response có `ok: true`, worker lưu permalink và chuyển trạng thái sang `SENT_LINK_READY`. Trang chi tiết payment hiển thị nút “Mở thông báo Slack” dùng URL này. Khi người trực mở link, Slack điều hướng tới đúng cảnh báo nếu tài khoản có quyền vào channel.

Nếu Slack trả 429, worker đợi theo `Retry-After` rồi thử lại thao tác lấy link. Nếu timeout, worker tiếp tục tra cứu với cùng channel và ts. Worker không gửi lại cảnh báo thanh toán. Khi nhóm trực trả lời trong thread, ứng dụng lưu timestamp của reply nếu cần tạo liên kết riêng tới phản hồi đó; nếu chỉ cần dẫn tới cuộc trao đổi gốc, sử dụng timestamp của message cha.

Với cách triển khai này, permalink trở thành tham chiếu có thể lưu và tái sử dụng cho một message đã gửi. Việc tách riêng gửi message, lưu timestamp và tra cứu URL giúp hệ thống Java/Spring tránh gửi trùng, giữ được liên kết chính xác và hỗ trợ người vận hành mở đúng ngữ cảnh trong Slack.
