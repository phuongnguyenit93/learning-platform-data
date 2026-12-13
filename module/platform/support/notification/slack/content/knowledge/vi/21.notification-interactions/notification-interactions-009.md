# Tắt hoặc thay nút sau khi hoàn tất xử lý

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring có thể gửi cảnh báo Slack kèm nút hành động bằng Block Kit. Người trực có thể nhấn nút như **Nhận xử lý**, **Đánh dấu đã khắc phục** hoặc **Mở ticket**. Sau khi thao tác nghiệp vụ hoàn tất, message nên được cập nhật để thể hiện trạng thái mới và loại bỏ nút không còn phù hợp.

Block Kit button không có thuộc tính `disabled` để ứng dụng bật/tắt trực tiếp như một control HTML. Cách xử lý thông thường là gọi Slack Web API `chat.update` để thay thế danh sách blocks: bỏ button khỏi `actions` block, thay khu vực button bằng text trạng thái hoặc dựng lại toàn bộ message ở trạng thái hoàn tất. Tuy nhiên, việc cập nhật giao diện không đủ để chống nhấn lặp. Backend vẫn phải xác thực người nhấn, khóa thao tác và bảo đảm nghiệp vụ chỉ hoàn tất một lần.

## Vì sao cần cập nhật message sau khi xử lý?

Một message có button thể hiện một hành động đang chờ. Khi hành động đã hoàn tất mà button vẫn còn, người dùng có thể tiếp tục nhấn và tạo ra các request trùng. Message cũ cũng khiến người xem khó phân biệt sự cố đang mở, đang xử lý hay đã đóng.

Ví dụ vòng đời:

```text
Incident được tạo
       |
       v
Slack message + nút "Nhận xử lý"
       |
       v
Người trực nhấn nút
       |
       v
Slack gửi block_actions payload tới ứng dụng
       |
       v
Ứng dụng xác thực, ACK và xử lý nghiệp vụ
       |
       v
Nghiệp vụ hoàn tất
       |
       v
chat.update: bỏ nút cũ, hiển thị trạng thái hoàn tất
```

Việc thay đổi message giúp trạng thái nhìn thấy được đồng bộ với trạng thái nghiệp vụ. Ví dụ, button **Nhận xử lý** có thể được thay bằng dòng `Đang xử lý bởi @user`; sau khi sự cố được đóng, toàn bộ action controls được thay bằng `Đã khắc phục` cùng thời điểm và người thực hiện.

## Block Kit button không có thuộc tính `disabled`

Button element của Block Kit hỗ trợ các trường như `text`, `action_id`, `value`, `style`, `url`, `confirm` và `accessibility_label` tùy trường hợp. Không có trường `disabled` tương đương HTML. Không gửi JSON như sau và kỳ vọng Slack vô hiệu hóa button:

```json
{
  "type": "button",
  "text": {
    "type": "plain_text",
    "text": "Đã hoàn tất"
  },
  "action_id": "incident_resolve",
  "disabled": true
}
```

Đây không phải thuộc tính button hợp lệ để khóa thao tác trong Block Kit. Cần bỏ button khỏi message hoặc thay bằng text block. Nếu chỉ đổi nhãn thành `Đã hoàn tất` nhưng vẫn giữ `action_id`, button vẫn có thể được nhấn và backend vẫn có thể nhận action.

Hai cách trình bày phổ biến:

| Trạng thái nghiệp vụ | Message nên hiển thị |
| --- | --- |
| Đang chờ người nhận | Button `Nhận xử lý` và thông tin sự cố |
| Đã có người nhận | Text `Đang xử lý bởi ...`; bỏ button nhận việc |
| Đang thực hiện hành động | Text `Đang cập nhật...`; không để action cũ có thể chạy lại |
| Đã hoàn tất | Text trạng thái hoàn tất, người thực hiện và thời điểm; bỏ các nút không còn hợp lệ |
| Thao tác thất bại | Thông báo lỗi có thể xử lý và button retry mới nếu nghiệp vụ cho phép |

## Tạo message ban đầu có button

Khi gửi message, mỗi button cần `action_id` ổn định để backend nhận diện loại hành động. Trường `value` có thể mang một ID nghiệp vụ không bí mật như incident ID hoặc action reference. Không đặt bot token, webhook URL hay dữ liệu nhạy cảm vào `value`.

Ví dụ payload Block Kit:

```json
{
  "text": "Sự cố INC-2048 đang chờ người trực nhận xử lý.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*INC-2048 — payment-api*\nTỷ lệ lỗi vượt ngưỡng. Vui lòng xác nhận người xử lý."
      }
    },
    {
      "type": "actions",
      "block_id": "incident_actions_v1",
      "elements": [
        {
          "type": "button",
          "action_id": "incident_claim",
          "text": {
            "type": "plain_text",
            "text": "Nhận xử lý"
          },
          "value": "INC-2048",
          "style": "primary"
        },
        {
          "type": "button",
          "action_id": "incident_open_runbook",
          "text": {
            "type": "plain_text",
            "text": "Mở runbook"
          },
          "value": "INC-2048"
        }
      ]
    }
  ]
}
```

`action_id` xác định hành động ở backend; `block_id` có thể giúp phân biệt phiên bản hoặc vị trí block. `value` là dữ liệu do ứng dụng tạo, nhưng vẫn phải kiểm tra lại với database. Không tin rằng chỉ vì payload chứa một incident ID thì người nhấn có quyền thao tác incident đó.

Khi gửi bằng Slack Web API, lưu `channel` và `ts` của message từ response `chat.postMessage`. Hai giá trị này là đầu vào cần thiết để cập nhật đúng message bằng `chat.update`. Nếu message được gửi trong thread, vẫn lưu timestamp riêng của message có button; khi update, dùng `ts` của message đó.

## Nhận action và ACK Slack đúng hạn

Khi người dùng nhấn button, Slack gửi một interaction payload có thông tin như `actions`, `user`, `channel`, `message` và timestamp. Endpoint interactivity phải được bật trong cấu hình Slack app và Request URL phải trỏ tới backend có thể nhận HTTPS request.

Trước khi xử lý nghiệp vụ, backend cần:

1. Đọc raw request body và xác minh `X-Slack-Signature` bằng signing secret.
2. Kiểm tra `X-Slack-Request-Timestamp` để từ chối request quá cũ theo quy tắc chống replay của Slack.
3. Parse payload và kiểm tra `action_id`, `value`, user ID, channel ID và message timestamp.
4. Xác minh user có quyền thực hiện hành động trên incident tương ứng.
5. ACK interaction trong thời hạn Slack yêu cầu, thông thường khoảng 3 giây.

ACK chỉ xác nhận backend đã nhận interaction; nó không có nghĩa nghiệp vụ đã hoàn tất. Nếu thao tác mất thời gian, ACK trước rồi đẩy công việc sang worker. Khi worker hoàn tất, nó gọi `chat.update` để cập nhật message.

Không thực hiện một lời gọi Slack chậm hoặc transaction nghiệp vụ dài trước khi ACK. Nếu endpoint phản hồi quá thời hạn, Slack có thể hiển thị lỗi tương tác dù backend sau đó vẫn xử lý xong. Xác minh chữ ký trên raw body trước khi parse và không log signing secret hoặc toàn bộ payload có dữ liệu nhạy cảm.

## Cập nhật message bằng `chat.update`

`chat.update` cập nhật message đã được đăng. Với message do bot của app gửi, bot token cần quyền ghi phù hợp, thường là scope `chat:write`. Request cần channel ID và timestamp của message mục tiêu. Khi truyền `blocks`, hãy gửi danh sách blocks hoàn chỉnh mà message cần hiển thị sau cập nhật; đừng chỉ gửi riêng action block nếu muốn giữ lại phần nội dung khác.

Ví dụ JSON cập nhật message sau khi sự cố được nhận xử lý:

```json
{
  "channel": "C0123456789",
  "ts": "1734000000.000100",
  "text": "INC-2048 đang được xử lý bởi on-call.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*INC-2048 — payment-api*\n:large_yellow_circle: Đang xử lý bởi <@U0123456789>."
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Đã nhận lúc 14:32 UTC"
        }
      ]
    }
  ]
}
```

Message sau cập nhật không còn `actions` block, nên button cũ đã được bỏ khỏi giao diện. `text` cấp message vẫn cung cấp nội dung dự phòng phù hợp. Nếu muốn giữ button **Mở runbook** nhưng bỏ button **Nhận xử lý**, tạo lại actions block chỉ với button còn hợp lệ.

Ví dụ thay trạng thái sau khi hoàn tất:

```json
{
  "channel": "C0123456789",
  "ts": "1734000000.000100",
  "text": "INC-2048 đã được khắc phục.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*INC-2048 — payment-api*\n:large_green_circle: *Đã khắc phục*\nNgười xử lý: <@U0123456789>"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Hoàn tất lúc 14:48 UTC · Thời gian xử lý: 16 phút"
        }
      ]
    }
  ]
}
```

Không truyền `actions` block trong danh sách mới nếu mục tiêu là loại bỏ toàn bộ button. Nếu cần giữ một hành động khác, chỉ đưa button đó vào danh sách blocks mới sau khi kiểm tra nó vẫn hợp lệ ở trạng thái hiện tại.

## Ví dụ cập nhật bằng Slack Java SDK

Có thể xây dựng danh sách `LayoutBlock` mới rồi gọi `chatUpdate`. Ví dụ dùng builder của Slack Java SDK:

```java
import static com.slack.api.model.block.Blocks.asBlocks;
import static com.slack.api.model.block.Blocks.section;
import static com.slack.api.model.block.Blocks.context;
import static com.slack.api.model.block.composition.BlockCompositions.markdownText;
import static com.slack.api.model.block.composition.BlockCompositions.plainText;
import static com.slack.api.model.block.composition.BlockCompositions.asElements;

List<LayoutBlock> completedBlocks = asBlocks(
    section(s -> s.text(markdownText(
        "*INC-2048 — payment-api*\n:large_green_circle: *Đã khắc phục*"))),
    context(c -> c.elements(asElements(
        plainText("Hoàn tất bởi on-call · 14:48 UTC")
    )))
);

ChatUpdateResponse response = methods.chatUpdate(request -> request
    .channel(channelId)
    .ts(messageTs)
    .text("INC-2048 đã được khắc phục.")
    .blocks(completedBlocks));

if (!response.isOk()) {
    throw new SlackMessageUpdateException(response.getError());
}
```

Đây là ví dụ rút gọn; kiểm tra package, builder và kiểu response theo phiên bản Slack Java SDK trong dự án. `channelId` và `messageTs` phải là giá trị của message do ứng dụng có quyền cập nhật. Không tạo `messageTs` từ đồng hồ ứng dụng và không dùng root timestamp nếu button nằm trên một reply khác trong thread.

Nếu muốn giữ một button còn hiệu lực, tạo `actions` block mới với `action_id` tương ứng. Backend vẫn phải kiểm tra trạng thái trước khi thực hiện action đó; việc button còn hiển thị không cấp quyền nghiệp vụ.

## Xử lý click lặp và nhiều người nhấn gần như đồng thời

Việc bỏ button khỏi message diễn ra sau khi backend nhận click và xử lý. Có một khoảng thời gian giữa lúc Slack phát interaction và lúc `chat.update` thành công. Trong khoảng đó, người dùng khác có thể nhấn button hoặc Slack có thể gửi lại payload. Vì vậy, chống lặp phải nằm ở backend.

Một quy trình an toàn:

1. Xác minh chữ ký Slack và parse interaction.
2. Tạo khóa idempotency từ action/event ID nếu có, hoặc từ tổ hợp nghiệp vụ ổn định như incident ID, action type và revision.
3. Trong transaction, kiểm tra incident đang ở trạng thái cho phép action và claim thao tác bằng optimistic lock hoặc atomic update.
4. Nếu đã được xử lý, ACK interaction và trả về trạng thái hiện tại; không chạy lại side effect.
5. Nếu claim thành công, lưu action request/outbox rồi ACK nhanh.
6. Worker xử lý nghiệp vụ và cập nhật message bằng `chat.update`.

Ví dụ atomic update ở database:

```sql
UPDATE incident
SET status = 'CLAIMED',
    assigned_user_id = :slack_user_id,
    version = version + 1,
    updated_at = now()
WHERE id = :incident_id
  AND status = 'OPEN'
  AND version = :expected_version;
```

Nếu số hàng được cập nhật là `1`, thao tác claim đã thắng. Nếu là `0`, incident có thể đã được người khác nhận, đã đóng hoặc version đã thay đổi. Backend trả trạng thái hiện tại và không chạy side effect lần nữa. Chỉ cập nhật UI sau khi trạng thái nghiệp vụ được lưu thành công.

Không dựa vào việc button biến mất để bảo đảm một lần xử lý. Hai request click có thể đến đồng thời trước khi message được cập nhật. Unique constraint cho action request hoặc conditional update trong database là cơ chế chống tranh chấp đáng tin cậy hơn.

## Cập nhật giao diện theo từng trạng thái

Không nhất thiết phải đợi toàn bộ quy trình dài mới thay đổi message. Có thể cập nhật theo các trạng thái nghiệp vụ:

| Trạng thái | Blocks nên hiển thị | Button |
| --- | --- | --- |
| `OPEN` | Nội dung sự cố và thông tin tác động | `Nhận xử lý`, `Mở runbook` |
| `CLAIMED` | Người nhận việc và thời điểm nhận | Bỏ `Nhận xử lý`; có thể giữ `Mở runbook` |
| `IN_PROGRESS` | Tiến độ và người phụ trách | Chỉ giữ hành động còn hợp lệ |
| `RESOLVED` | Kết quả, người hoàn tất và thời điểm | Bỏ các nút xử lý; có thể giữ link tài liệu nếu cần |
| `FAILED` | Lý do thất bại đã làm sạch | Có thể thêm `Thử lại` nếu backend cho phép retry và có idempotency |

Nếu xử lý bất đồng bộ, có thể cập nhật message thành `Đang xử lý...` ngay sau khi claim thành công, rồi cập nhật lần nữa khi hoàn tất. Mỗi lần cập nhật cần xây dựng blocks đầy đủ cho trạng thái mới để tránh mất nội dung hoặc để lại action cũ.

## Dùng `response_url` hay `chat.update`?

Interaction payload có thể chứa `response_url` để ứng dụng phản hồi về message liên quan theo cơ chế Slack quy định. `response_url` hữu ích cho phản hồi tương tác và có thể được dùng để thay thế message gốc khi phù hợp. Tuy nhiên, URL này có thời hạn và giới hạn số lần sử dụng; cần quản lý như thông tin nhạy cảm.

Với quy trình cập nhật trạng thái bền vững, `chat.update` thường dễ kiểm soát hơn vì ứng dụng chủ động dùng bot token, channel ID và message timestamp đã lưu. Nó phù hợp với worker nền, retry và audit theo message. Dù chọn cơ chế nào, vẫn phải xử lý lỗi cập nhật và không đánh dấu giao diện hoàn tất nếu update chưa được Slack xác nhận.

Không lưu `response_url` lâu dài trong bảng nghiệp vụ nếu không cần thiết. Không log URL này. Nếu response URL hết hạn hoặc hết lượt sử dụng, dùng Web API theo quyền của app để cập nhật message.

## Khi thao tác nghiệp vụ thành công nhưng `chat.update` thất bại

Có thể database đã ghi incident là `RESOLVED`, nhưng Slack từ chối cập nhật message do timeout, token bị thu hồi hoặc lỗi mạng. Khi đó, trạng thái nghiệp vụ đã hoàn tất nhưng message vẫn còn button cũ.

Hãy tách kết quả nghiệp vụ khỏi kết quả đồng bộ UI:

- Lưu trạng thái nghiệp vụ hoàn tất trước hoặc trong transaction nghiệp vụ.
- Tạo một outbox event yêu cầu cập nhật Slack message.
- Worker cập nhật blocks và bỏ button.
- Nếu update lỗi tạm thời, retry có giới hạn theo chính sách.
- Nếu message đã bị xóa hoặc không còn cập nhật được, ghi nhận lỗi đồng bộ và phát tín hiệu vận hành.
- Backend action handler luôn kiểm tra trạng thái incident; click cũ không thể chạy lại hành động đã hoàn tất.

Không rollback việc đóng incident chỉ vì Slack message update thất bại. Slack là bề mặt hiển thị; database nghiệp vụ mới là nguồn trạng thái chuẩn. Khi message được đồng bộ lại, nó phải phản ánh trạng thái hiện tại từ database, không dựa vào payload click cũ.

## Bảo mật và quyền xử lý action

Khi nhận interaction, backend cần xác minh:

- Request signature hợp lệ bằng signing secret và timestamp không quá cũ.
- `action_id` thuộc danh sách action mà ứng dụng hỗ trợ.
- User ID có quyền thao tác incident theo vai trò và tenant.
- Channel ID, message timestamp và incident ID khớp với bản ghi đã lưu.
- Incident vẫn ở trạng thái cho phép hành động.
- Giá trị `value` không được dùng như bằng chứng xác thực hoặc quyền truy cập.

Khi cập nhật message, dùng bot token từ secret store và đúng installation/workspace. Không cho client gửi channel ID hoặc message timestamp tùy ý để cập nhật message khác. Ghi audit người nhấn, action, incident, kết quả và correlation ID; không ghi signing secret, bot token hoặc response URL.

## Kiểm thử việc bỏ hoặc thay button

Kiểm thử cả payload ban đầu, interaction handler, trạng thái nghiệp vụ và message sau update:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Message ban đầu có button `incident_claim` | Button xuất hiện với `action_id` và `value` hợp lệ |
| Interaction hợp lệ, claim thành công | Backend ACK nhanh, nghiệp vụ chuyển `CLAIMED` |
| Sau claim, `chat.update` thành công | Button nhận việc bị bỏ; text người phụ trách được hiển thị |
| Incident được resolve | Message mới không còn action controls đã hết hiệu lực |
| Button được nhấn hai lần | Chỉ một thao tác nghiệp vụ thành công |
| Hai user nhấn đồng thời | Conditional update/lock chỉ cho một user claim |
| Interaction chữ ký sai hoặc timestamp cũ | Request bị từ chối trước khi chạy nghiệp vụ |
| User không có quyền | Không thay đổi incident; trả phản hồi phù hợp |
| `chat.update` timeout sau khi nghiệp vụ hoàn tất | Outbox giữ yêu cầu đồng bộ; backend không chạy lại action |
| Message update thất bại do `missing_scope` | Ghi lỗi quyền và phát cảnh báo vận hành |
| Retry cập nhật message | Blocks phản ánh trạng thái database mới nhất, không phục hồi button cũ |
| Button còn hiển thị trong lúc update chậm | Backend từ chối click lặp theo trạng thái và idempotency |

Unit test có thể kiểm tra danh sách blocks gửi vào `chat.update` không chứa action đã hoàn tất. Integration test trong workspace thử nghiệm xác nhận button biến mất hoặc được thay bằng text sau thao tác. Cần kiểm thử đồng thời ở tầng database để chứng minh hai click không tạo hai side effect.

## Nguyên tắc triển khai

- Không dùng thuộc tính `disabled` cho Block Kit button; thay đổi danh sách blocks bằng `chat.update` để bỏ hoặc thay button.
- Lưu channel ID và `ts` của đúng message cần cập nhật.
- ACK interaction nhanh, thông thường trong khoảng 3 giây; xử lý công việc dài ở worker nền.
- Xác minh Slack signature, timestamp, action ID, user, channel và quyền nghiệp vụ.
- Chống click lặp bằng idempotency key, unique constraint hoặc conditional update trong database.
- Xem database nghiệp vụ là nguồn trạng thái chuẩn; message Slack là phần hiển thị cần đồng bộ.
- Nếu nghiệp vụ xong nhưng update message lỗi, dùng outbox/retry để đồng bộ UI.
- Mỗi lần `chat.update` gửi đầy đủ blocks cần hiển thị; không để action cũ tồn tại ngoài ý muốn.
- Không log bot token, signing secret hoặc `response_url`.
- Kiểm thử click lặp, nhiều người nhấn đồng thời, update timeout và retry.

Thay button bằng trạng thái text sau khi hoàn tất giúp message Slack phản ánh đúng tiến độ xử lý và tránh mời người dùng thực hiện hành động đã hết hiệu lực. Kết hợp `chat.update` với xác thực interaction, khóa nghiệp vụ và outbox đồng bộ UI sẽ giữ cho cả trạng thái backend lẫn message hiển thị nhất quán ngay cả khi có click lặp hoặc lỗi mạng.
