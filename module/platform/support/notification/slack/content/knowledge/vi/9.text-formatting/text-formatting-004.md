# Liên kết, nhãn hiển thị và permalink của thông điệp

## 1. Vì sao thông báo cần liên kết rõ ràng?

Một thông báo vận hành thường cần đưa người đọc đến nơi có thể xem thêm chi tiết: dashboard, log search, runbook, trang triển khai hoặc hồ sơ incident. Nếu chỉ dán một URL dài, người nhận khó hiểu liên kết dẫn đến đâu và message trở nên khó đọc trên thiết bị nhỏ.

Slack hỗ trợ hiển thị liên kết với **nhãn dễ đọc**. Thay vì đưa nguyên URL vào nội dung, ứng dụng có thể hiển thị câu như `Xem dashboard thanh toán` và gắn URL đích phía sau. Khi liên kết trỏ đến một message Slack đã gửi, ứng dụng có thể lấy **permalink** để người nhận mở trực tiếp message đó.

Trong hệ thống `SUPPORT_NOTIFICATION_SLACK`, cần phân biệt ba khái niệm:

- **URL đích:** địa chỉ tài nguyên mà ứng dụng muốn người nhận mở, ví dụ dashboard hoặc runbook.
- **Nhãn hiển thị (display label):** văn bản ngắn mô tả mục tiêu của liên kết, ví dụ `Mở dashboard`.
- **Permalink:** URL do Slack cung cấp để mở một message cụ thể trong Slack.

Nhãn hiển thị giúp người đọc hiểu hành động; URL đích xác định tài nguyên; permalink định vị message Slack. Ba giá trị này có liên quan nhưng không thay thế cho nhau.

## 2. Cú pháp liên kết trong Slack mrkdwn

Slack sử dụng định dạng **mrkdwn** riêng cho văn bản có định dạng. Cú pháp liên kết phổ biến là:

```text
<https://example.com/path|Nhãn hiển thị>
```

Phần trước dấu `|` là URL; phần sau dấu `|` là nhãn người đọc nhìn thấy. Ví dụ:

```text
Xem <https://monitoring.example.com/d/billing|dashboard thanh toán> để biết thêm chi tiết.
Mở <https://wiki.example.com/runbooks/payment-timeout|runbook xử lý timeout>.
```

Slack hiển thị nhãn dưới dạng liên kết có thể nhấp. Nếu không cần nhãn riêng, có thể đặt URL trong dấu ngoặc nhọn:

```text
<https://status.example.com>
```

Slack cũng có thể tự nhận diện một số URL được viết trực tiếp trong văn bản, nhưng cú pháp có nhãn giúp nội dung ngắn và rõ nghĩa hơn. Không dùng cú pháp Markdown tiêu chuẩn `[nhãn](URL)` để giả định Slack sẽ hiển thị giống GitHub; hãy dùng cú pháp mrkdwn của Slack.

## 3. Chọn nhãn hiển thị tốt

Nhãn nên mô tả đích đến hoặc hành động cụ thể. Người đọc cần hiểu mình sẽ mở tài nguyên nào trước khi nhấp.

| URL đích | Nhãn nên dùng | Nhãn nên tránh |
|---|---|---|
| Dashboard theo dõi thanh toán | `Mở dashboard thanh toán` | `Click here` |
| Trang log của một incident | `Xem log của incident` | `Link` |
| Runbook khắc phục lỗi | `Mở runbook xử lý timeout` | `More info` |
| Trang triển khai phiên bản | `Xem lần triển khai` | `Go` |
| Message gốc trong Slack | `Mở thông báo sự cố` | `Slack URL` |

Một nhãn tốt thường có các đặc điểm:

- Ngắn gọn, diễn tả đúng nội dung hoặc hành động.
- Có ngữ cảnh khi message chứa nhiều liên kết.
- Không hứa hẹn điều mà URL không thực hiện, chẳng hạn ghi `Khắc phục lỗi` nếu liên kết chỉ mở dashboard.
- Không chứa token, mã bí mật hoặc thông tin cá nhân.
- Không dùng cùng một nhãn mơ hồ cho nhiều URL khác nhau trong cùng message.

Nếu có nhiều liên kết, hãy đặt mỗi liên kết gần nội dung liên quan. Ví dụ, sau dòng mô tả sự cố có thể đặt `Mở dashboard` và `Xem runbook`; tránh gom một danh sách URL dài ở cuối message mà không giải thích.

## 4. Escape ký tự và xử lý URL

Trong Slack mrkdwn, các ký tự `&`, `<` và `>` có ý nghĩa đặc biệt. Khi chúng xuất hiện như văn bản thông thường, cần escape tương ứng:

| Ký tự | Dạng escape |
|---|---|
| `&` | `&amp;` |
| `<` | `&lt;` |
| `>` | `&gt;` |

Ví dụ, nếu nội dung message chứa phép so sánh `latency < 500 ms`, hãy escape dấu nhỏ hơn để Slack không diễn giải nhầm nó là cú pháp đặc biệt:

```text
Latency hiện tại: 320 ms (ngưỡng cảnh báo &lt; 500 ms).
```

Khi tạo liên kết có nhãn, hãy kiểm tra URL được tạo đúng và mã hóa các ký tự dành riêng theo quy tắc URI. Không tự nối chuỗi URL từ dữ liệu không đáng tin cậy. Dùng URI builder hoặc thư viện tương đương để mã hóa query parameter; sau đó mới đưa URL hoàn chỉnh vào cú pháp `<URL|label>`.

Không để ký tự `|` chưa được xử lý trong phần URL vì nó phân tách URL và nhãn trong cú pháp Slack. Nếu URL cần chứa ký tự này, mã hóa theo quy tắc URI trước khi tạo mrkdwn. Nhãn cũng nên ngắn và tránh các ký tự gây khó đọc cú pháp.

Không đặt token, API key, mật khẩu hoặc session ID trong URL query string để tạo liên kết tiện lợi. URL có thể xuất hiện trong Slack, bản xem trước, log proxy, lịch sử trình duyệt hoặc được chuyển tiếp cho người khác. Dùng liên kết yêu cầu xác thực phù hợp và cấp quyền ở hệ thống đích.

## 5. Tạo message có liên kết bằng Slack Web API

Liên kết có nhãn được gửi trong trường `text` hoặc trong phần tử Block Kit có kiểu văn bản `mrkdwn`. Ví dụ payload:

```json
{
  "channel": "C012ABCDEF",
  "text": "[SEV-2] billing-api có tỷ lệ lỗi tăng. Xem <https://monitoring.example.com/d/billing|dashboard thanh toán> và <https://wiki.example.com/runbooks/payment-timeout|runbook xử lý timeout>."
}
```

Khi gọi `chat.postMessage`, request vẫn dùng Bearer token trong header Authorization và JSON body như các bài Web API trước. Cú pháp link chỉ định cách Slack trình bày phần văn bản; nó không thay đổi quyền truy cập của người nhận vào URL đích.

Nếu message sử dụng `blocks`, đặt liên kết trong trường `text` của phần tử có `type: "mrkdwn"`. Phần tử `plain_text` hiển thị văn bản thuần và không phân tích cú pháp mrkdwn. Vì vậy, nếu cần một liên kết có nhãn trong section, hãy dùng loại text phù hợp.

Ví dụ Block Kit rút gọn:

```json
{
  "channel": "C012ABCDEF",
  "text": "Billing alert: error rate increased. Open the dashboard for details.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Billing API alert*\nTỷ lệ lỗi tăng trên production. <https://monitoring.example.com/d/billing|Mở dashboard> để kiểm tra."
      }
    }
  ]
}
```

Trường `text` ở cấp message nên cung cấp bản tóm tắt hữu ích cho thông báo và các trường hợp hiển thị dự phòng. Nội dung block cần tuân thủ giới hạn và cấu trúc Block Kit của Slack.

## 6. Liên kết dạng button trong Block Kit

Khi muốn một hành động nổi bật hơn liên kết nằm trong câu, có thể dùng button element trong Block Kit. Button có thể chứa URL để mở một trang web. Nhãn button cần mô tả rõ hành động, chẳng hạn `Mở dashboard` hoặc `Xem runbook`.

Ví dụ cấu trúc button URL:

```json
{
  "type": "actions",
  "elements": [
    {
      "type": "button",
      "text": {
        "type": "plain_text",
        "text": "Mở dashboard"
      },
      "url": "https://monitoring.example.com/d/billing",
      "action_id": "open_billing_dashboard"
    }
  ]
}
```

Button URL mở tài nguyên được chỉ định. Nếu button cần gửi tương tác về ứng dụng để xử lý, hãy thiết kế interactivity và xác minh request theo cơ chế của Slack; không nhầm button có URL với button thực hiện một workflow phía server. Chỉ dùng button khi có một hành động chính cần được nhấn mạnh; với nhiều liên kết tham khảo, văn bản mrkdwn thường dễ đọc hơn.

## 7. Permalink là gì và khi nào cần dùng?

**Permalink** là URL do Slack tạo để mở một message cụ thể. Đây là liên kết đến message trong Slack, khác với URL dashboard hoặc runbook mà message có thể chứa.

Permalink hữu ích khi:

- Một hệ thống khác cần dẫn người vận hành trở lại message cảnh báo gốc.
- Dashboard incident muốn có liên kết đến cuộc trao đổi trong Slack.
- Một bản tổng hợp hoặc báo cáo cần trỏ đến message đã thông báo.
- Người xử lý muốn chia sẻ chính xác một message hoặc reply với đồng nghiệp có quyền truy cập conversation.

Permalink không cấp quyền truy cập. Người nhấp vẫn phải có quyền xem workspace và conversation chứa message. Nếu người nhận không có quyền vào private channel hoặc channel Slack Connect tương ứng, liên kết không làm họ có quyền đọc nội dung.

## 8. Lấy permalink bằng `chat.getPermalink`

Slack Web API cung cấp phương thức `chat.getPermalink`. Ứng dụng truyền `channel` và `message_ts` để lấy URL của message đã tồn tại:

```http
POST https://slack.com/api/chat.getPermalink
Authorization: Bearer ${SLACK_BOT_TOKEN}
Content-Type: application/json

{
  "channel": "C012ABCDEF",
  "message_ts": "1733834700.000200"
}
```

Phản hồi thành công có thể chứa `ok: true` và trường `permalink`:

```json
{
  "ok": true,
  "channel": "C012ABCDEF",
  "permalink": "https://workspace.slack.com/archives/C012ABCDEF/p1733834700000200"
}
```

Các ID và URL trên chỉ là ví dụ. Hãy dùng đúng `channel` và `ts` nhận được từ phản hồi gửi message; không tự dựng permalink bằng cách ghép chuỗi timestamp. Cách tạo URL có thể có quy tắc riêng của Slack và không nên được tái hiện thủ công trong ứng dụng.

### Ví dụ với Slack Java SDK

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatGetPermalinkResponse;

public class SlackPermalinkService {
    private final MethodsClient methods;

    public SlackPermalinkService(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public String getPermalink(String channelId, String messageTs)
            throws Exception {
        ChatGetPermalinkResponse response = methods.chatGetPermalink(request -> request
            .channel(channelId)
            .messageTs(messageTs)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack chat.getPermalink failed: " + response.getError()
            );
        }

        return response.getPermalink();
    }
}
```

Đây là ví dụ gọi SDK tập trung vào việc lấy permalink. Trong ứng dụng thực tế, xử lý timeout, lỗi xác thực, scope, quyền truy cập conversation và retry theo cùng chính sách của Slack adapter. Không log bot token hoặc header Authorization.

## 9. Lưu permalink cùng tham chiếu message

Khi gửi message gốc thành công, Slack trả về `channel` và `ts`. Ứng dụng có thể lưu cặp này cùng `incident_id`, sau đó gọi `chat.getPermalink` để lấy permalink. Có thể lưu permalink ngay trong cùng bản ghi hoặc tạo khi cần.

Ví dụ cấu trúc dữ liệu:

| Trường | Vai trò |
|---|---|
| `incident_id` | Định danh sự cố trong hệ thống nghiệp vụ |
| `channel_id` | Conversation chứa message |
| `message_ts` | `ts` do Slack cấp cho message |
| `thread_ts` | `ts` của message gốc nếu bản ghi là reply hoặc thuộc thread |
| `permalink` | URL Slack trả về cho message cụ thể |
| `created_at` | Thời điểm ứng dụng lưu tham chiếu |

Không dùng permalink làm khóa chính thay cho `channel_id` và `message_ts`. Hai định danh này là dữ liệu cần thiết để gọi các API message; permalink phục vụ điều hướng người dùng. Nếu permalink chưa được lấy hoặc API tạm thời lỗi, ứng dụng vẫn có thể giữ cặp channel/ts để thử lại sau.

Với reply, có thể gọi `chat.getPermalink` bằng `ts` riêng của reply để lấy liên kết đến reply đó. Nếu muốn dẫn đến message gốc của thread, dùng `ts` của message gốc. Cần xác định rõ liên kết trong giao diện nhằm mở thông báo gốc hay cập nhật cụ thể.

## 10. Permalink với Incoming Webhooks

Incoming Webhooks thường trả về nội dung xác nhận gửi như `ok`, không trả về đối tượng message có `channel` và `ts` như `chat.postMessage`. Vì vậy, nếu ứng dụng cần permalink ngay sau khi gửi, Web API thường thuận tiện hơn.

Nếu vẫn sử dụng Incoming Webhooks, ứng dụng cần một cách khác để có `channel` và `ts` trước khi gọi `chat.getPermalink`, chẳng hạn nhận sự kiện Slack phù hợp hoặc truy xuất message bằng API với scope và quyền cần thiết. Không tự tạo timestamp từ đồng hồ ứng dụng và không giả định response `ok` của webhook chứa permalink.

Hãy chọn phương thức gửi theo yêu cầu thực tế:

- Chỉ cần đăng thông báo vào một channel cố định: Incoming Webhooks có thể đáp ứng.
- Cần lưu `ts`, gửi reply, cập nhật message hoặc lấy permalink ngay từ phản hồi: dùng Slack Web API thường thuận tiện hơn.

## 11. Unfurl và bản xem trước liên kết

Khi message chứa URL, Slack có thể hiển thị bản xem trước (unfurl) cho một số liên kết. Bản xem trước giúp người đọc có thêm ngữ cảnh, nhưng cũng có thể làm message dài hoặc hiển thị nội dung không cần thiết.

Trong `chat.postMessage`, ứng dụng có thể điều khiển một số hành vi bằng các trường như `unfurl_links` và `unfurl_media`:

```json
{
  "channel": "C012ABCDEF",
  "text": "Mở <https://monitoring.example.com/d/billing|dashboard thanh toán>.",
  "unfurl_links": false,
  "unfurl_media": false
}
```

Tắt unfurl giúp giảm phần xem trước trong những thông báo cần gọn. Tuy nhiên, nó không biến URL thành riêng tư và không thay thế kiểm tra quyền truy cập của tài nguyên. Người nhận vẫn có thể sao chép hoặc chia sẻ URL theo quyền của hệ thống đích.

## 12. Bảo mật và kiểm soát liên kết

Trước khi đưa URL vào message, hãy kiểm tra nguồn tạo URL, giao thức, host và quyền truy cập:

- Ưu tiên HTTPS.
- Chỉ cho phép host hoặc domain đã được phê duyệt nếu URL được tạo từ dữ liệu đầu vào.
- Không đưa token, API key, mật khẩu, session cookie hoặc chữ ký có thời hạn dài vào URL.
- Không tin cậy URL do người dùng hoặc hệ thống bên ngoài cung cấp mà chưa xác thực.
- Tránh link rút gọn không rõ đích vì người nhận khó biết mình sẽ mở trang nào.
- Kiểm tra audience: một link dashboard nội bộ có thể không phù hợp trong channel Slack Connect.
- Đảm bảo tài nguyên đích yêu cầu xác thực và kiểm tra quyền riêng; permalink Slack không cấp quyền cho dashboard hoặc ngược lại.

Nếu message được gửi vào channel có người ngoài tổ chức, cần tạo nội dung và URL dành riêng cho audience đó. Một permalink đến private channel nội bộ có thể không mở được với đối tác, nhưng bản thân URL hoặc tên tài nguyên vẫn có thể tiết lộ thông tin. Không dùng lỗi truy cập của người nhận làm biện pháp bảo mật cho dữ liệu đã đưa vào message.

## 13. Kiểm thử liên kết và permalink

Kiểm thử nên bao gồm cả cú pháp hiển thị và quyền truy cập:

1. Nhãn hiển thị mô tả đúng đích URL và không gây hiểu nhầm.
2. URL được mã hóa hợp lệ, dùng HTTPS và không chứa secret.
3. Slack hiển thị liên kết mrkdwn đúng trong message và trong Block Kit.
4. Văn bản chứa `&`, `<` hoặc `>` được escape để không phá cú pháp.
5. `plain_text` không được dùng ở nơi cần Slack phân tích cú pháp mrkdwn.
6. `chat.getPermalink` được gọi với đúng channel ID và message `ts`.
7. Response `ok: false`, timeout hoặc thiếu trường `permalink` được xử lý rõ ràng.
8. Người có quyền xem channel mở được permalink; người không có quyền không được cấp quyền mới qua liên kết.
9. Link dashboard, runbook và permalink được kiểm tra riêng theo audience nội bộ hoặc bên ngoài.
10. Khi unfurl bị tắt, URL vẫn hoạt động và message vẫn có đủ ngữ cảnh.

Trong kiểm thử tích hợp, gửi message vào channel thử nghiệm, lấy permalink bằng API rồi mở bằng một tài khoản có quyền truy cập. Không dùng channel production hoặc đưa dữ liệu nhạy cảm vào URL thử nghiệm.

## 14. Ví dụ xuyên suốt: cảnh báo có dashboard và permalink

Giả sử `billing-api` phát hiện tỷ lệ lỗi tăng. Notification service tạo message gốc với một liên kết có nhãn đến dashboard và một liên kết đến runbook. Sau khi `chat.postMessage` thành công, ứng dụng lưu `channel` và `ts`, rồi gọi `chat.getPermalink` để lấy URL Slack của thông báo.

Khi đội vận hành cập nhật sự cố, các reply được gửi vào thread bằng `thread_ts` của message gốc. Nếu cần chia sẻ một reply cụ thể, ứng dụng có thể lấy permalink cho `ts` của reply đó. Hệ thống lưu liên kết trong bản ghi incident để dashboard nội bộ có thể dẫn trở lại cuộc trao đổi Slack.

```mermaid
flowchart TD
    A[Su co billing-api] --> B[Tao message co link nhan]
    B --> C[chat.postMessage]
    C --> D[Nhan channel va ts]
    D --> E[Luu tham chieu message]
    E --> F[chat.getPermalink]
    F --> G[Luu permalink]
    G --> H[Hien thi lien ket tren incident dashboard]
```

Người nhận nhìn thấy nhãn `Mở dashboard thanh toán`, `Xem runbook` và có thể mở permalink của message Slack. Mỗi liên kết phục vụ một mục đích khác nhau: điều tra sự cố, xử lý theo quy trình và quay lại thông báo đã phát đi.

## 15. Những lỗi thường gặp

- **Dùng Markdown `[label](url)` thay cho cú pháp Slack:** dùng `<URL|label>` trong mrkdwn.
- **Đảo vị trí URL và nhãn:** URL đứng trước dấu `|`, nhãn đứng sau.
- **Dùng `plain_text` cho liên kết mrkdwn:** plain text không phân tích cú pháp link; chọn text object có `type: "mrkdwn"` khi cần.
- **Đặt nhãn mơ hồ:** `Click here` hoặc `Link` không cho biết đích đến.
- **Không escape ký tự đặc biệt:** `&`, `<` và `>` có thể làm hỏng nội dung hoặc cú pháp.
- **Tự ghép permalink:** có thể tạo URL sai; lấy từ `chat.getPermalink`.
- **Dùng `ts` của reply khi muốn mở message gốc:** chọn đúng timestamp theo mục tiêu liên kết.
- **Cho rằng permalink cấp quyền:** người đọc vẫn cần quyền truy cập workspace và conversation.
- **Cho rằng webhook response có `ts` hoặc permalink:** webhook thường không trả đối tượng message như Web API; cần cách khác nếu cần tham chiếu.
- **Đưa secret vào URL:** URL có thể bị ghi log, xem trước hoặc chuyển tiếp; không dùng query string để truyền thông tin xác thực.
- **Gửi link nội bộ vào channel chia sẻ với đối tác:** phân loại audience và tạo URL phù hợp trước khi gửi.

Khi xây dựng thông báo Slack cho Java/Spring, hãy dùng mrkdwn để gắn nhãn rõ ràng cho URL, dùng Block Kit khi cần nhấn mạnh một hành động, và lấy permalink từ Slack sau khi có `channel` cùng `ts`. Lưu các định danh message và URL điều hướng riêng biệt, đồng thời kiểm tra quyền truy cập của cả channel lẫn tài nguyên đích.
