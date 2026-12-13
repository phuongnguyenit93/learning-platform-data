# `chat.postMessage` và cấu trúc request, response

## 1. `chat.postMessage` dùng để làm gì?

`chat.postMessage` là Slack Web API method dùng để tạo một message mới trong channel, group conversation hoặc direct message mà token có quyền truy cập. Với hệ thống `SUPPORT_NOTIFICATION_SLACK`, đây là thao tác cốt lõi để gửi cảnh báo, kết quả tác vụ, báo cáo hoặc cập nhật incident đến đúng conversation.

Một lần gọi API có thể tạo:

- Message gốc trong channel hoặc DM.
- Reply thuộc một thread đã tồn tại bằng `thread_ts`.
- Message có định dạng bằng `mrkdwn` hoặc Block Kit `blocks`.
- Message có các nút hoặc thành phần tương tác nếu app đã cấu hình Interactivity để xử lý chúng.

`chat.postMessage` tạo message mới. Nó không sửa message đã có, không hủy scheduled message và không tự chọn channel dựa trên tên service. Muốn cập nhật message đã gửi, dùng `chat.update`; muốn gửi vào một lịch trong tương lai, dùng `chat.scheduleMessage`; muốn đăng message bằng Incoming Webhook, dùng webhook URL riêng.

## 2. Điều kiện quyền truy cập trước khi gửi

Bot token thường cần OAuth scope `chat:write` để đăng message. Bot cũng cần quyền truy cập conversation đích:

- Với public channel, bot thường phải được mời vào channel. Scope `chat:write.public` có thể cho phép bot đăng vào public channel mà không tham gia channel, nếu app đã được cấp scope đó.
- Với private channel, bot phải được mời vào channel và có quyền phù hợp.
- Với DM, ứng dụng cần conversation hợp lệ và quyền gửi theo loại token/flow đang dùng.

Ưu tiên truyền channel ID như `C012ABCDEF` thay vì tên `#support-alerts`. Tên channel có thể đổi, có thể trùng giữa workspace hoặc cần resolve thêm; ID là định danh ổn định hơn cho request.

Nếu token thiếu scope hoặc bot không có quyền vào channel, Slack có thể trả lỗi như `missing_scope`, `not_in_channel` hoặc `channel_not_found`. Không retry liên tục những lỗi cấu hình này; hãy sửa quyền hoặc mapping đích gửi.

## 3. HTTP request cơ bản

Web API method được gọi bằng HTTP `POST` đến endpoint `https://slack.com/api/chat.postMessage`. Với JSON request, gửi access token trong header `Authorization` và đặt `Content-Type: application/json; charset=utf-8`.

Ví dụ request tối thiểu:

```http
POST /api/chat.postMessage HTTP/1.1
Host: slack.com
Authorization: Bearer xoxb-your-bot-token
Content-Type: application/json; charset=utf-8

{
  "channel": "C012ABCDEF",
  "text": "Dịch vụ billing-api đang hoạt động bình thường."
}
```

Các thành phần cần hiểu:

| Thành phần | Ý nghĩa |
|---|---|
| HTTP method | `POST` |
| Endpoint | `/api/chat.postMessage` |
| `Authorization` | Bot token hoặc user token phù hợp, dạng Bearer |
| `Content-Type` | JSON khi gửi JSON body |
| `channel` | Conversation ID nhận message |
| `text` | Nội dung văn bản chính hoặc fallback text khi dùng blocks |

Không đặt token trong query string, JSON body hoặc log. Lấy token từ secret manager hoặc cấu hình bảo mật của môi trường.

## 4. Request JSON: trường bắt buộc và trường thường dùng

Một request có thể chứa nhiều trường tùy loại message. Các trường thường gặp:

| Field | Kiểu | Vai trò |
|---|---|---|
| `channel` | string | Conversation đích; cần có cho thao tác gửi message |
| `text` | string | Văn bản message hoặc fallback khi dùng blocks |
| `blocks` | array | Danh sách Block Kit blocks để tạo bố cục phong phú |
| `attachments` | array | Legacy message attachments; chỉ dùng khi cần tương thích nội dung cũ |
| `thread_ts` | string | Timestamp của message gốc nếu gửi reply trong thread |
| `reply_broadcast` | boolean | Khi gửi reply, yêu cầu hiển thị reply ở luồng chính của channel |
| `mrkdwn` | boolean | Bật/tắt Slack mrkdwn parsing cho `text` theo nhu cầu |
| `parse` | string | Điều khiển cách Slack phân tích link/formatting của text |
| `link_names` | boolean | Điều khiển việc tự động liên kết tên người dùng/channel trong text |
| `unfurl_links` | boolean | Cho phép Slack mở rộng preview cho URL |
| `unfurl_media` | boolean | Cho phép Slack mở rộng preview cho media URL |
| `metadata` | object | Metadata có cấu trúc gắn với message nếu use case và chính sách cho phép |

Không phải request nào cũng cần mọi field. Với cảnh báo thông thường, `channel` và `text` thường đủ. Khi cần bố cục rõ ràng, dùng `blocks` và cung cấp `text` fallback hữu ích. Khi cần reply, thêm `thread_ts` của message gốc.

## 5. Request đơn giản với văn bản và mrkdwn

Slack hỗ trợ định dạng văn bản bằng mrkdwn. Ví dụ:

```json
{
  "channel": "C012ABCDEF",
  "text": "*SEV-2:* `billing-api` có tỷ lệ lỗi tăng lên 8.4%. Mở <https://monitoring.example.com/d/billing|dashboard> để điều tra.",
  "mrkdwn": true,
  "unfurl_links": false,
  "unfurl_media": false
}
```

Một số cú pháp thường dùng:

| Cú pháp | Hiển thị |
|---|---|
| `*nội dung*` | Chữ đậm |
| `_nội dung_` | Chữ nghiêng |
| `~nội dung~` | Gạch ngang |
| `` `code` `` | Inline code |
| ` ```code``` ` | Khối code |
| `<https://example.com|Mở trang>` | Link có nhãn |
| `<@U012ABCDEF>` | Mention người dùng theo Slack user ID |
| `<!here>` | Mention người đang hoạt động trong channel; dùng thận trọng |

Chỉ tạo mention khi thật sự cần gọi sự chú ý. Một cảnh báo gửi vào channel lớn không nên mặc định dùng `<!channel>` hoặc `<!here>`, vì có thể gây nhiễu nhiều người.

Nội dung động như tên dịch vụ, ticket title hoặc error summary phải được escape đúng cú pháp mrkdwn trước khi chèn. Việc serialize JSON bằng Jackson không thay thế bước escape mrkdwn; đây là hai lớp khác nhau.

## 6. Sử dụng Block Kit trong request

Khi message cần tiêu đề, số liệu, ngữ cảnh và nút thao tác, có thể gửi `blocks`:

```json
{
  "channel": "C012ABCDEF",
  "text": "SEV-2: billing-api vượt ngưỡng lỗi. Tỷ lệ lỗi hiện tại là 8.4%; mở dashboard để điều tra.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Billing API: tỷ lệ lỗi tăng"
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*SEV-2* — tỷ lệ giao dịch thất bại đã vượt ngưỡng cảnh báo."
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "mrkdwn",
          "text": "*Dịch vụ*\nbilling-api"
        },
        {
          "type": "mrkdwn",
          "text": "*Môi trường*\nproduction"
        },
        {
          "type": "mrkdwn",
          "text": "*Tỷ lệ lỗi*\n8.4%"
        },
        {
          "type": "mrkdwn",
          "text": "*Ngưỡng*\n5%"
        }
      ]
    },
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
  ]
}
```

Trong ví dụ, `text` ở cấp cao nhất là fallback và bản tóm tắt dễ đọc. Các block chia message thành tiêu đề, mô tả, fields và hành động. Button có URL chỉ mở liên kết; nếu button cần gửi action payload về ứng dụng, phải cấu hình Interactivity và xử lý interactive payload riêng.

Khi dùng blocks, không nên chỉ đặt `text` là `Notification`. Screen reader thường dựa vào text cấp cao nhất làm nội dung thông báo; hãy cung cấp bản tóm tắt truyền đạt ý chính hoặc dùng cấu trúc blocks có thể truy cập theo hướng dẫn Slack.

## 7. Giới hạn và validation của Block Kit

Block Kit có giới hạn số lượng block, số phần tử và độ dài text tùy loại element. Ví dụ, message có giới hạn tổng số blocks; `section` text và fields cũng có giới hạn riêng. Các giới hạn có thể thay đổi theo element và phiên bản tài liệu.

Các nguyên tắc triển khai:

- Validate payload theo schema Block Kit trước khi gửi.
- Giữ nội dung chính ở đầu message.
- Không nhồi toàn bộ log hoặc stack trace vào một section.
- Đưa dữ liệu chi tiết vào dashboard hoặc log có phân quyền.
- Kiểm tra text và fields có vượt giới hạn element không.
- Dùng Block Kit Builder và channel thử nghiệm để kiểm tra hiển thị trên desktop/mobile.

Nếu Slack trả `invalid_blocks` hoặc `msg_too_long`, sửa payload; không retry nguyên request không hợp lệ.

## 8. Fallback text và khả năng tiếp cận

Khi gửi `blocks`, field `text` cấp cao nhất có vai trò quan trọng. Nó có thể được dùng trong push notification, preview và hỗ trợ screen reader. Hãy viết một bản tóm tắt đủ nghĩa ngay cả khi người nhận không xem được toàn bộ block layout.

Ví dụ fallback tốt:

```text
SEV-2: billing-api có tỷ lệ lỗi 8.4%, vượt ngưỡng 5% trên production. Mở dashboard Billing để điều tra.
```

Fallback yếu:

```text
Có thông báo mới.
```

Fallback nên trả lời được sự kiện gì xảy ra, đối tượng nào bị ảnh hưởng và hành động chính ở đâu. Không cần sao chép từng field của blocks, nhưng không được bỏ mất thông tin quan trọng.

## 9. Gửi message trong thread

Để gửi reply vào thread, thêm `thread_ts` bằng timestamp của message gốc:

```json
{
  "channel": "C012ABCDEF",
  "thread_ts": "1797150000.000100",
  "text": "Đã rollback phiên bản mới. Tỷ lệ lỗi đang giảm và nhóm tiếp tục theo dõi."
}
```

`thread_ts` là `ts` của message gốc, không phải ID của reply gần nhất nếu muốn reply tiếp tục nằm trong cùng thread. Nếu không có `thread_ts`, Slack tạo một message gốc mới.

Mặc định reply nằm trong thread và không nhất thiết hiển thị như message mới ở channel. Có thể đặt `reply_broadcast: true` để broadcast reply lên luồng chính:

```json
{
  "channel": "C012ABCDEF",
  "thread_ts": "1797150000.000100",
  "reply_broadcast": true,
  "text": "Incident đã được khôi phục; tỷ lệ lỗi đã trở về dưới ngưỡng."
}
```

Chỉ broadcast những mốc thực sự cần toàn channel chú ý. Nếu mọi cập nhật nhỏ đều broadcast, thread mất tác dụng gom ngữ cảnh và channel dễ bị nhiễu.

## 10. Response thành công có cấu trúc gì?

Slack Web API trả JSON envelope. Ví dụ response thành công của `chat.postMessage`:

```json
{
  "ok": true,
  "channel": "C012ABCDEF",
  "ts": "1797156000.000200",
  "message": {
    "type": "message",
    "user": "U0BOTID",
    "text": "Dịch vụ billing-api đang hoạt động bình thường.",
    "ts": "1797156000.000200",
    "team": "T012ABCDEF"
  }
}
```

Các trường chính:

| Field | Ý nghĩa |
|---|---|
| `ok` | `true` khi Slack chấp nhận thao tác thành công |
| `channel` | ID conversation chứa message |
| `ts` | Timestamp dạng chuỗi, định danh message vừa tạo |
| `message` | Đối tượng message Slack được tạo; field chi tiết phụ thuộc loại message |
| `response_metadata` | Metadata bổ sung nếu API trả về |

`channel` và `ts` là cặp tham chiếu quan trọng để ứng dụng lưu delivery history. Khi gửi reply, response `ts` là timestamp của reply mới; `thread_ts` vẫn là timestamp của message gốc.

Lưu `ts` dưới dạng string. Không parse thành `double`, không làm tròn và không tự tạo timestamp bằng đồng hồ của ứng dụng.

## 11. HTTP 200 vẫn có thể là lỗi API

Không được chỉ kiểm tra HTTP status. Một số lỗi Web API được trả bằng HTTP 200 nhưng JSON body có `ok: false`:

```json
{
  "ok": false,
  "error": "not_in_channel"
}
```

Trong trường hợp này, request đã đến Slack và Slack trả lời hợp lệ, nhưng thao tác gửi bị từ chối. Ứng dụng phải ghi lỗi, không đánh dấu delivery `SENT`.

Quy tắc xác minh:

1. Kiểm tra HTTP response và xử lý các status lỗi ở tầng transport.
2. Parse JSON body.
3. Kiểm tra trường `ok` là Boolean `true`.
4. Với `chat.postMessage`, xác nhận có `channel` và `ts` hợp lệ.
5. Lưu kết quả và tham chiếu message vào database.
6. Chỉ sau khi cập nhật kết quả thành công mới kết thúc delivery ở trạng thái `SENT`.

Nếu `ok: true` nhưng thiếu `channel` hoặc `ts`, Slack có thể đã chấp nhận message nhưng ứng dụng không có đủ tham chiếu để quản lý. Không gửi lại ngay vì có nguy cơ tạo duplicate; hãy ghi trạng thái cần đối soát.

## 12. Một số mã lỗi thường gặp

| Error code | Nguyên nhân thường gặp | Hướng xử lý |
|---|---|---|
| `invalid_auth` | Token không hợp lệ | Kiểm tra credential và installation |
| `token_revoked` | Token bị thu hồi | Cập nhật OAuth installation/secret |
| `missing_scope` | Token thiếu `chat:write` hoặc scope liên quan | Bổ sung scope tối thiểu và cài lại app nếu cần |
| `not_in_channel` | Bot chưa tham gia channel | Mời bot vào channel hoặc sửa route |
| `channel_not_found` | Channel ID sai hoặc bot không thể truy cập | Kiểm tra workspace và channel mapping |
| `is_archived` | Channel đã archive | Chọn destination hợp lệ |
| `msg_too_long` | Text vượt giới hạn | Rút gọn và chuyển chi tiết sang link |
| `invalid_blocks` | Block Kit payload không hợp lệ | Validate schema và sửa block |
| `restricted_action` | Workspace policy không cho phép thao tác | Kiểm tra policy và quyền app |
| `ratelimited` hoặc HTTP 429 | Vượt giới hạn request | Tôn trọng `Retry-After` và retry có kiểm soát |

Không phải mọi lỗi đều retry được. Lỗi token, scope, channel hoặc payload cần sửa nguyên nhân. HTTP 429 là trường hợp cần trì hoãn; không gửi lại ngay.

## 13. Xử lý HTTP 429 và `Retry-After`

Khi Slack trả HTTP 429, response có thể kèm header `Retry-After` cho biết số giây tối thiểu cần chờ trước khi gửi lại. Lưu status và thời gian chờ trong attempt history.

Quy tắc:

- Không retry trước `Retry-After`.
- Có thể thêm jitter nhỏ sau thời điểm Slack cho phép để tránh nhiều worker retry đồng thời.
- Giới hạn tổng số lần thử và deadline của delivery.
- Điều tiết theo channel và workspace; không tạo burst bằng cách tăng worker concurrency.
- Theo dõi tỷ lệ 429 và độ tuổi backlog.

`chat.postMessage` thường chịu giới hạn tốc độ theo channel, bên cạnh giới hạn rộng hơn theo workspace/app. Thiết kế sender sao cho không phát nhiều message dồn dập vào cùng channel. Không hard-code một quota tùy ý rồi coi đó là cam kết Slack; kiểm tra tài liệu rate limits hiện hành và vẫn xử lý 429 như nguồn quyết định cuối cùng.

## 14. Java Slack SDK: tạo client và gửi message

Java Slack SDK cung cấp `MethodsClient` để gọi Web API đồng bộ. Nên tái sử dụng client thay vì tạo một client mới cho mỗi message.

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

public class SlackMessageSender {
    private final MethodsClient methods;

    public SlackMessageSender(String botToken) {
        this.methods = Slack.getInstance().methods(botToken);
    }

    public SentSlackMessage send(String channelId, String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
            .unfurlLinks(false)
            .unfurlMedia(false)
        );

        if (!response.isOk()) {
            throw new SlackMessageRejectedException(response.getError());
        }

        if (response.getChannel() == null || response.getTs() == null) {
            throw new SlackAcknowledgementIncompleteException(
                "Slack acknowledged the message without channel/ts"
            );
        }

        return new SentSlackMessage(response.getChannel(), response.getTs());
    }
}

public record SentSlackMessage(String channelId, String messageTs) {}
```

`SlackMessageRejectedException` và `SlackAcknowledgementIncompleteException` là exception do ứng dụng định nghĩa. Trong code production, khai báo chúng trong file riêng và xử lý `SlackApiException` hoặc `IOException` ở lớp điều phối. Không ghi token hoặc raw exception message vào log nếu có thể chứa credential.

## 15. Dựng Block Kit bằng Java Slack SDK

Slack Java SDK cung cấp model builders cho Block Kit. Ví dụ tạo header và section:

```java
import com.slack.api.model.block.Blocks;
import com.slack.api.model.block.composition.MarkdownTextObject;
import com.slack.api.model.block.composition.PlainTextObject;
import com.slack.api.model.block.LayoutBlock;
import com.slack.api.model.block.HeaderBlock;
import com.slack.api.model.block.SectionBlock;

import java.util.List;

List<LayoutBlock> blocks = Blocks.asBlocks(
    HeaderBlock.builder()
        .text(PlainTextObject.builder()
            .text("Billing API: tỷ lệ lỗi tăng")
            .build())
        .build(),
    SectionBlock.builder()
        .text(MarkdownTextObject.builder()
            .text("*SEV-2* — tỷ lệ lỗi hiện tại là 8.4%.")
            .build())
        .build()
);
```

Sau đó gửi:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("SEV-2: billing-api vượt ngưỡng lỗi; mở dashboard để điều tra.")
    .blocks(blocks)
);
```

Các class builder thuộc Slack Java SDK; import và overload có thể khác giữa các phiên bản. Ví dụ chỉ tạo header và section để tập trung vào cấu trúc. Khi thêm button, cần tạo `ActionsBlock` với `ButtonElement`, `PlainTextObject` và `action_id` phù hợp; button tương tác cần cấu hình Interactivity ở Slack app.

## 16. Gửi reply trong thread bằng Java

Khi có `rootTs` của message gốc:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .threadTs(rootTs)
    .text("Đã rollback thành công. Tỷ lệ lỗi đang trở về bình thường.")
    .replyBroadcast(false)
);

if (response.isOk()) {
    String replyTs = response.getTs();
    // Lưu replyTs riêng; rootTs vẫn là timestamp của message gốc.
}
```

Nếu đặt `.replyBroadcast(true)`, reply sẽ được broadcast lên channel theo hành vi Slack. Dùng mặc định `false` để giữ các cập nhật trong thread trừ khi nội dung cần toàn channel nhìn thấy.

## 17. Dùng `AsyncMethodsClient` khi cần bất đồng bộ

Nếu sender cần xử lý nhiều request không chặn thread gọi, có thể dùng `AsyncMethodsClient`. Kết quả là `CompletableFuture`:

```java
import com.slack.api.Slack;
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

import java.util.concurrent.CompletableFuture;

AsyncMethodsClient methods = Slack.getInstance().methodsAsync(botToken);

CompletableFuture<ChatPostMessageResponse> future = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Báo cáo đồng bộ đã hoàn tất.")
);

future.whenComplete((response, failure) -> {
    if (failure != null) {
        recordTransportOrApiException(failure);
        return;
    }

    if (response.isOk()) {
        markSent(response.getChannel(), response.getTs());
    } else {
        recordSlackApiError(response.getError());
    }
});
```

`recordTransportOrApiException`, `markSent` và `recordSlackApiError` là hàm minh họa. Trong hệ thống nhiều replica, cần hiểu phạm vi metrics datastore và rate-limit behavior của SDK. Không coi future đã được tạo là message đã gửi; chỉ cập nhật `SENT` sau khi response được xác minh và kết quả được lưu bền vững.

## 18. Phân biệt lỗi transport và lỗi API

Hai nhóm lỗi cần được xử lý khác nhau:

- **Lỗi transport/HTTP:** timeout, DNS, TLS, connection reset, HTTP 429 hoặc HTTP 5xx. Có thể chưa nhận được response JSON đầy đủ.
- **Lỗi API ở body:** HTTP response có thể là 200 nhưng `ok: false` và có `error` như `not_in_channel` hoặc `invalid_blocks`.

Với Slack Java SDK, response có `isOk() == false` là API rejection. SDK cũng có thể ném `SlackApiException` hoặc `IOException`; hãy kiểm tra status/response có sẵn để phân loại. Không gom mọi exception thành lỗi retry được.

Nếu request timeout sau khi Slack có thể đã tạo message, trạng thái phù hợp là `UNKNOWN` hoặc cần đối soát. Retry ngay có thể tạo message trùng. Nếu có bằng chứng request chưa rời khỏi ứng dụng, có thể xử lý như lỗi truyền tải có thể retry.

## 19. Lưu `channel` và `ts` sau khi gửi thành công

Sau response `ok: true`, lưu ít nhất:

- `workspace_id` để xác định installation.
- `channel_id` từ response.
- `message_ts` từ response.
- `thread_ts` gốc nếu message là reply.
- `notification_id`, `delivery_id`, `event_id` nghiệp vụ nếu có.
- Thời điểm gửi và template ID/version nếu hệ thống dùng template.

Ví dụ schema tối giản:

```sql
CREATE TABLE slack_message_reference (
    delivery_id       UUID PRIMARY KEY,
    workspace_id      VARCHAR(80) NOT NULL,
    channel_id        VARCHAR(80) NOT NULL,
    message_ts        VARCHAR(40) NOT NULL,
    thread_ts         VARCHAR(40),
    sent_at           TIMESTAMPTZ NOT NULL,
    template_id       VARCHAR(120),
    template_version  INTEGER
);

CREATE UNIQUE INDEX uq_slack_message_reference
    ON slack_message_reference (workspace_id, channel_id, message_ts);
```

`message_ts` và `thread_ts` là chuỗi. Khi reply trong thread, `message_ts` là timestamp của reply mới, còn `thread_ts` là timestamp của message gốc. Việc lưu cả hai giúp cập nhật, xóa hoặc liên kết conversation chính xác.

## 20. Idempotency và nguy cơ gửi trùng

`chat.postMessage` không nên được coi là thao tác exactly-once chỉ vì ứng dụng có `delivery_id`. Database có thể bảo đảm một delivery logic không bị tạo trùng bằng unique idempotency key, nhưng không thể rollback message Slack nếu Slack đã tạo message và response bị mất.

Ví dụ tình huống:

1. Worker gọi `chat.postMessage`.
2. Slack tạo message thành công.
3. Kết nối bị ngắt trước khi ứng dụng nhận `ts`.
4. Database vẫn chưa có message reference.
5. Worker retry ngay và có thể tạo message thứ hai.

Để giảm rủi ro:

- Ghi attempt `STARTED` trước khi gọi Slack.
- Lưu `channel` và `ts` ngay khi nhận response thành công.
- Dùng idempotency key ở tầng ứng dụng để chặn tạo delivery logic trùng.
- Nếu timeout không rõ kết quả, chuyển `UNKNOWN` và đối soát trước khi retry.
- Dùng correlation marker không nhạy cảm nếu cần tìm message trong conversation.
- Không tuyên bố exactly-once nếu Slack không cung cấp cơ chế idempotency phù hợp cho use case.

Nếu dùng `client_msg_id` theo API contract của phiên bản đang triển khai, hãy hiểu rõ ý nghĩa và giới hạn của nó; không mặc định đây là bảo đảm exactly-once hoặc thay thế durable delivery state.

## 21. Tách request builder khỏi sender và nghiệp vụ

Một thiết kế Spring dễ bảo trì nên chia thành các lớp:

1. **Notification service:** quyết định có cần gửi và gửi cho audience nào.
2. **Message renderer:** tạo `text` fallback và `blocks` từ dữ liệu đã được kiểm soát.
3. **Slack gateway:** xây dựng request `chat.postMessage` và gọi SDK.
4. **Delivery repository:** lưu attempt, trạng thái, `channel` và `ts`.
5. **Retry scheduler:** xử lý rate limit, lỗi tạm thời và trạng thái chưa xác định.

```mermaid
flowchart TD
    A[Business event] --> B[Notification service]
    B --> C[Message renderer]
    C --> D[Slack gateway]
    D --> E[MethodsClient / AsyncMethodsClient]
    E --> F[Slack chat.postMessage]
    F --> G[Verify response: ok, channel, ts]
    G --> H[Delivery repository]
    H --> I[SENT / FAILED / RETRY_WAIT / UNKNOWN]
```

Không để controller nghiệp vụ tự ghép JSON và gọi Slack trực tiếp. Tách gateway giúp mock API trong unit test và thay đổi transport mà không làm rò rỉ chi tiết Slack vào domain service.

## 22. Kiểm thử request và response

Các test quan trọng:

1. Request có đúng channel ID và text.
2. Request Block Kit có fallback text và block schema hợp lệ.
3. Reply có `thread_ts` là root message timestamp.
4. `reply_broadcast` chỉ bật theo chính sách.
5. Response `ok: true` lưu `channel` và `ts` nguyên vẹn.
6. HTTP 200 với `ok: false` không chuyển delivery sang `SENT`.
7. `missing_scope`, `not_in_channel` và `channel_not_found` được phân loại là lỗi cần sửa cấu hình.
8. `invalid_blocks` và `msg_too_long` không bị retry nguyên payload.
9. HTTP 429 lưu `Retry-After` và không gửi lại sớm.
10. Timeout không rõ kết quả chuyển `UNKNOWN`, không retry mù.
11. Database lỗi sau khi Slack xác nhận không kích hoạt một lần gửi mới ngay lập tức.
12. Log không chứa bot token, webhook URL hoặc dữ liệu nhạy cảm.

Có thể dùng MockWebServer hoặc WireMock để kiểm tra request body, header, status và response JSON. Integration test nên dùng Slack app thử nghiệm, channel riêng và token có scope tối thiểu. Dùng Block Kit Builder để xem bố cục và kiểm tra accessibility/fallback trước khi phát hành.

## 23. Ví dụ xuyên suốt: gửi cảnh báo và cập nhật thread

Giả sử `billing-api` vượt ngưỡng lỗi. Notification service tạo một delivery đến channel vận hành:

1. Renderer tạo fallback text và Block Kit blocks.
2. Gateway gọi `chat.postMessage` với `channel` và nội dung.
3. Slack trả `ok: true`, `channel` và `ts`.
4. Repository lưu `channel_id`, `root_ts` và delivery state `SENT`.
5. Khi nhóm phát hiện nguyên nhân, sender dùng `chat.postMessage` lần nữa với `thread_ts = root_ts` để thêm cập nhật.
6. Response của reply trả `ts` mới; ứng dụng lưu timestamp reply riêng và vẫn giữ `root_ts` của thread.
7. Khi incident phục hồi, một reply cuối cùng ghi trạng thái resolved; nếu cần toàn channel chú ý, có thể broadcast có chủ đích.

```mermaid
sequenceDiagram
    participant Service as Notification service
    participant Slack as Slack Web API
    participant DB as Delivery database
    Service->>Slack: chat.postMessage(channel, text, blocks)
    Slack-->>Service: ok=true, channel, ts=root_ts
    Service->>DB: Save root_ts and SENT
    Service->>Slack: chat.postMessage(channel, thread_ts=root_ts, text=update)
    Slack-->>Service: ok=true, ts=reply_ts
    Service->>DB: Save reply_ts and thread_ts
```

## 24. Những lỗi thường gặp

- **Dùng channel name thay channel ID trong mapping lâu dài:** tên channel có thể thay đổi; lưu ID.
- **Chỉ kiểm tra HTTP 200:** Web API có thể trả `ok: false` trong JSON.
- **Không lưu `ts`:** mất tham chiếu để reply, update, delete hoặc tạo permalink.
- **Lưu `ts` dưới dạng số:** có thể làm mất độ chính xác; giữ chuỗi.
- **Dùng reply timestamp làm `thread_ts` cho root:** các reply sau có thể không còn ở đúng thread dự kiến.
- **Broadcast mọi reply:** làm channel bị nhiễu.
- **Không cung cấp fallback text cho Block Kit:** thông báo và screen reader có thể thiếu ngữ cảnh.
- **Đưa raw stack trace vào message:** dễ lộ dữ liệu và làm message khó đọc.
- **Retry mọi lỗi:** lỗi scope, channel và payload không tự hết khi retry.
- **Retry ngay sau timeout:** có thể tạo duplicate message.
- **Tạo Slack client cho từng request:** tăng overhead và làm quản lý kết nối khó hơn.
- **Hard-code token trong source:** dễ lộ credential và khó xoay vòng.
- **Cho rằng `delivery_id` bảo đảm exactly-once ở Slack:** nó chỉ kiểm soát định danh nội bộ.

## 25. Nguyên tắc triển khai

Gọi `chat.postMessage` bằng HTTP POST với token trong Authorization header, truyền channel ID và nội dung cần gửi. Dùng `text` cho message đơn giản; dùng Block Kit khi cần cấu trúc và luôn cung cấp fallback text có ý nghĩa. Với reply, truyền `thread_ts` của message gốc và chỉ broadcast khi có chủ đích.

Sau khi gọi, kiểm tra `ok` trong JSON chứ không chỉ HTTP status. Khi thành công, lưu `channel` và `ts` dạng chuỗi; khi thất bại, phân loại lỗi để sửa quyền, sửa payload hoặc retry theo `Retry-After`. Với timeout không rõ kết quả, giữ trạng thái `UNKNOWN` và đối soát trước khi gửi lại. Tách renderer, gateway và delivery persistence để message nhất quán, có thể kiểm thử và truy vết.

## 26. Tài liệu tham khảo

- [Slack API: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/) — request parameters, response và lỗi của method gửi message.
- [Slack API: Sending messages](https://docs.slack.dev/messaging/sending-and-scheduling-messages/) — hướng dẫn gửi message, thread và formatting.
- [Slack API: Block Kit](https://docs.slack.dev/block-kit/) — cấu trúc blocks và thành phần giao diện.
- [Slack API: Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/) — giới hạn Web API và cách xử lý HTTP 429.
- [Slack Java SDK](https://docs.slack.dev/tools/java-slack-sdk/) — SDK Java cho Slack Web API và Block Kit.
