# Cập nhật tin của ứng dụng bằng `chat.update`

## 1. Vì sao cần cập nhật message đã gửi?

Trong một hệ thống thông báo, không phải sự kiện nào cũng có kết quả cuối cùng ngay khi phát sinh. Một tác vụ nền có thể bắt đầu, tiếp tục xử lý, hoàn tất hoặc thất bại. Một sự cố vận hành có thể được phát hiện, đang điều tra, đã giảm ảnh hưởng rồi được khôi phục. Nếu mỗi lần trạng thái thay đổi ứng dụng đều đăng một message mới, channel dễ có nhiều tin rời rạc và người nhận khó biết tin nào là trạng thái hiện tại.

Slack Web API cung cấp `chat.update` để ứng dụng chỉnh sửa message mà ứng dụng đã gửi trước đó. Thay vì đăng một message mới cho mỗi thay đổi, ứng dụng có thể cập nhật nội dung của message gốc, giữ lại cùng một vị trí trong channel hoặc thread. Cách này phù hợp với thông báo tiến trình, trạng thái tác vụ và vòng đời sự cố.

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring dùng Incoming Webhooks, Web API, Slack SDK và Block Kit để đưa thông tin tới đúng người nhận. `chat.update` thuộc Slack Web API; nó cần token phù hợp, channel ID và timestamp của message cần cập nhật. Việc cập nhật phải gắn với một message mà credential hiện tại có quyền chỉnh sửa.

## 2. `chat.update` hoạt động như thế nào?

Phương thức `chat.update` nhận diện message cần chỉnh sửa bằng hai giá trị:

- `channel`: channel ID chứa message.
- `ts`: timestamp của chính message cần cập nhật.

Sau đó request gửi nội dung mới, thường gồm `text` và/hoặc `blocks`. Slack cập nhật message tại vị trí hiện tại trong cuộc hội thoại và trả về kết quả của thao tác.

Ví dụ request:

```json
{
  "channel": "C012ABCDEF",
  "ts": "1734081300.000200",
  "text": "[SUCCESS] Tác vụ EXP-8241 đã hoàn tất.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Tác vụ EXP-8241 đã hoàn tất*\nĐã xử lý 10.000/10.000 bản ghi."
      }
    }
  ]
}
```

Các giá trị channel và timestamp ở trên chỉ là ví dụ. `ts` là chuỗi do Slack trả về khi message được tạo; cần lưu nguyên dạng chuỗi, không chuyển thành số thực vì có thể mất độ chính xác.

`chat.update` không phải thao tác tìm message theo nội dung. Ứng dụng phải giữ lại tham chiếu message từ lần gửi đầu tiên hoặc có cách tra cứu chính xác trước khi cập nhật.

## 3. Lưu `channel` và `ts` khi tạo message

Khi đăng message bằng `chat.postMessage`, Slack trả về thông tin channel và timestamp của message vừa tạo. Ứng dụng cần lưu cặp này cùng định danh nghiệp vụ để những lần cập nhật sau tìm đúng message.

Một bản ghi tham chiếu nội bộ có thể gồm:

| Trường | Ý nghĩa |
| --- | --- |
| `eventId` hoặc `subjectId` | Sự kiện, tác vụ hoặc sự cố mà message đại diện. |
| `tenantId` | Tenant sở hữu sự kiện. |
| `installationId` | Slack app installation dùng để gửi message. |
| `teamId` | Workspace đã xác minh. |
| `channelId` | Channel chứa message. |
| `messageTs` | Timestamp của message cần cập nhật. |
| `threadRootTs` | Timestamp message gốc nếu message nằm trong thread. |
| `status` | Trạng thái đồng bộ message trong ứng dụng. |
| `version` | Phiên bản trạng thái để kiểm soát cập nhật cũ hoặc đồng thời. |

Ví dụ gửi message gốc bằng Slack SDK:

```java
ChatPostMessageResponse response = slack.methods(botToken)
    .chatPostMessage(request -> request
        .channel(channelId)
        .text("Tác vụ EXP-8241 đang được xử lý.")
    );

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}

String messageTs = response.getTs();
String postedChannelId = response.getChannel();

messageReferenceRepository.save(new SlackMessageReference(
    eventId,
    tenantId,
    installationId,
    teamId,
    postedChannelId,
    messageTs,
    null,
    1
));
```

Đây là phác thảo về luồng lưu tham chiếu. Trong triển khai thật, cần lưu tham chiếu bền vững cùng transaction/outbox phù hợp, kiểm tra `response.isOk()` và xử lý trường hợp message đã được Slack nhận nhưng ứng dụng chưa kịp ghi database do timeout hoặc lỗi tiến trình.

Không lưu timestamp trong biến bộ nhớ của một instance duy nhất nếu worker có thể chạy trên nhiều instance hoặc khởi động lại. Mọi worker cần đọc cùng một tham chiếu message bền vững.

## 4. Cập nhật message bằng Slack SDK cho Java

Sau khi có `channelId` và `messageTs`, adapter có thể gọi `chat.update`. Ví dụ:

```java
public SendResult updateTaskMessage(
        String channelId,
        String messageTs,
        String fallbackText,
        List<LayoutBlock> blocks) {

    ChatUpdateResponse response = slack.methods(botToken)
        .chatUpdate(request -> request
            .channel(channelId)
            .ts(messageTs)
            .text(fallbackText)
            .blocks(blocks)
        );

    if (!response.isOk()) {
        return SendResult.failed(response.getError());
    }

    return SendResult.sent(response.getChannel(), response.getTs());
}
```

Tên response và builder cần khớp phiên bản Slack SDK được khai báo trong dự án. Ý chính của request là truyền channel, timestamp của message cần cập nhật, fallback `text` và danh sách blocks mới. Không truyền `thread_ts` thay cho `ts`: `thread_ts` được dùng để đăng reply vào thread; `ts` xác định message cụ thể cần chỉnh sửa.

Với message chỉ có văn bản, có thể gửi `text` mà không có `blocks`. Nếu message trước đó có blocks và muốn giữ hoặc thay bố cục, hãy gửi danh sách blocks mong muốn trong request cập nhật. Hãy tạo payload mới theo trạng thái đầy đủ mà ứng dụng muốn hiển thị, thay vì dựa vào giả định rằng Slack sẽ tự ghép các trường cũ với trường mới.

## 5. Hiểu rõ việc thay thế `text` và `blocks`

Khi cập nhật message, cần quyết định rõ cả nội dung văn bản lẫn bố cục. Các trường nội dung trong request update được dùng để đặt nội dung mới của message. Nếu bỏ trường `text` hoặc `blocks`, phần nội dung tương ứng hiện có có thể bị xóa theo quy tắc của phương thức. Vì vậy, khi message dùng Block Kit, nên gửi cả fallback `text` và danh sách `blocks` mới trong mỗi lần cập nhật.

Ví dụ message hiện tại có tiêu đề, fields và button. Nếu ứng dụng chỉ gửi `text` mới trong request update mà không gửi lại blocks, bố cục blocks cũ có thể bị loại bỏ. Nếu muốn message chuyển thành văn bản thuần, đó có thể là hành vi mong muốn; nếu muốn giữ bố cục, phải render lại blocks.

Một quy tắc dễ áp dụng là xem mỗi lần cập nhật như việc tạo ra **trạng thái hiển thị đầy đủ tiếp theo**:

1. Tính trạng thái nghiệp vụ mới từ nguồn dữ liệu chính thức.
2. Render fallback `text` cho trạng thái đó.
3. Render toàn bộ `blocks` cần có, hoặc quyết định rõ rằng message sẽ là văn bản thuần.
4. Gửi một request update chứa đầy đủ các trường nội dung mong muốn.
5. Kiểm tra response và lưu phiên bản đã đồng bộ.

Không dùng Slack message làm nơi lưu trạng thái nghiệp vụ duy nhất. Database hoặc hệ thống nguồn vẫn là nguồn dữ liệu chính; Slack chỉ phản ánh một bản trình bày của trạng thái đó.

## 6. Cập nhật message gốc và message trong thread

Một thread có thể có message gốc và nhiều reply. Mỗi message được Slack cấp timestamp riêng. Khi muốn cập nhật message gốc, dùng timestamp của message gốc. Khi muốn cập nhật một reply, dùng timestamp của reply đó. Cả hai trường hợp đều truyền channel ID chứa message.

| Mục tiêu | `channel` | `ts` trong `chat.update` |
| --- | --- | --- |
| Cập nhật message độc lập | Channel chứa message | Timestamp của message đó. |
| Cập nhật message gốc của thread | Channel chứa thread | Timestamp của message gốc. |
| Cập nhật một reply trong thread | Channel chứa thread | Timestamp của reply cần chỉnh sửa. |
| Thêm reply mới vào thread | Dùng `chat.postMessage` | Truyền `thread_ts` là timestamp của message gốc; không dùng `chat.update`. |

Ví dụ, ứng dụng đăng message gốc “Tác vụ bắt đầu” và lưu `rootTs`. Khi tác vụ có tiến độ mới, ứng dụng có thể cập nhật message gốc bằng `ts=rootTs`. Nếu muốn giữ lịch sử từng mốc tiến độ, ứng dụng có thể đăng reply bằng `chat.postMessage` với `thread_ts=rootTs`. Nếu một reply cụ thể cần sửa, dùng timestamp riêng của reply đó với `chat.update`.

`chat.update` không chuyển message sang channel khác hoặc đổi message thành reply của thread khác. Nếu cần đăng ở channel/thread khác, hãy tạo message mới theo đúng đích và xử lý quan hệ giữa message cũ và mới trong ứng dụng.

## 7. Chọn cập nhật hay đăng reply mới

Hai cách đều hữu ích nhưng phục vụ mục đích khác nhau.

**Cập nhật message hiện tại** phù hợp khi người nhận chỉ cần nhìn trạng thái mới nhất, ví dụ tiến trình tác vụ hoặc trạng thái hiện tại của một sự cố. Channel ít bị lấp bởi nhiều message, nhưng lịch sử chi tiết của từng thay đổi không còn hiển thị trong nội dung message đó.

**Đăng reply mới trong thread** phù hợp khi cần lưu dấu các mốc quan trọng, ví dụ bắt đầu điều tra, xác định nguyên nhân, áp dụng biện pháp giảm ảnh hưởng và khôi phục. Các reply giữ lại diễn biến theo thời gian, trong khi channel vẫn chỉ có một chủ đề gốc.

Có thể kết hợp hai cách: cập nhật message gốc để thể hiện trạng thái hiện tại, đồng thời đăng reply cho những mốc cần lưu lịch sử hoặc cần người nhận phản hồi. Tránh vừa update vừa đăng reply cho mọi heartbeat hoặc mỗi phần trăm tiến độ vì điều đó vẫn tạo nhiễu.

| Tình huống | Cách phù hợp |
| --- | --- |
| Tác vụ xuất báo cáo đang chạy, chỉ cần trạng thái mới nhất | Cập nhật message gốc theo các mốc tiến độ đáng kể. |
| Sự cố production có nhiều bước xử lý và người phụ trách | Giữ message gốc, đăng reply cho các mốc quan trọng; cập nhật tiêu đề/trạng thái gốc nếu hữu ích. |
| Tác vụ hoàn tất hoặc thất bại | Cập nhật message trạng thái hoặc đăng reply kết quả tùy yêu cầu lưu lịch sử. |
| Cần gửi nội dung tới channel khác | Tạo message mới ở channel đích đã được định tuyến. |

## 8. Quyền và điều kiện để cập nhật message

`chat.update` cần token có quyền gọi phương thức và message phải thuộc phạm vi mà credential được phép chỉnh sửa. Trong mô hình bot thông thường, bot có thể cập nhật message do chính bot đăng. Bot không thể tùy ý sửa message của người dùng khác chỉ vì nó có quyền gửi message vào channel.

Các điều kiện cần kiểm tra:

- Token thuộc đúng workspace/installation chứa message.
- Token có scope phù hợp, thường là `chat:write` cho thao tác ghi message.
- Bot có quyền truy cập channel và message cần chỉnh sửa.
- `channel` và `ts` tham chiếu tới đúng message, không bị ghép từ hai bản ghi khác nhau.
- Message không thuộc loại hoặc trạng thái mà Slack không cho phép cập nhật, chẳng hạn message ephemeral.

Nếu message được tạo bằng Incoming Webhook, không nên mặc định webhook URL có thể dùng để gọi `chat.update`. Incoming Webhooks là cơ chế đăng message; việc cập nhật message cần Slack Web API với token và quyền phù hợp. Nếu ứng dụng cần quản lý vòng đời message, hãy sử dụng Web API ngay từ đầu hoặc thiết kế thêm cơ chế xác định và quản lý message bằng API.

## 9. Xử lý response và lỗi thường gặp

Slack Web API có thể trả HTTP 200 nhưng trường `ok` trong JSON là `false`. Adapter cần kiểm tra `isOk()` hoặc trường `ok`, sau đó phân loại lỗi:

| Lỗi/triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `message_not_found` | Channel hoặc timestamp không đúng, message không còn tồn tại hoặc token không truy cập được message. | Kiểm tra bản ghi tham chiếu, workspace và channel. |
| `cant_update_message` | Message không thuộc bot/user đang xác thực hoặc loại message không cho phép cập nhật. | Xác minh chủ sở hữu message và loại message; nếu cần, đăng message mới. |
| `channel_not_found` | Channel ID sai hoặc không thuộc workspace của token. | Kiểm tra mapping channel và installation. |
| `not_in_channel` | Bot không còn ở trong channel hoặc không có quyền cần thiết. | Khôi phục quyền/membership rồi thử lại theo chính sách. |
| `missing_scope` | Token chưa được cấp scope ghi message phù hợp. | Kiểm tra OAuth grant và hoàn tất cấp quyền lại nếu cần. |
| `invalid_ts` | Timestamp sai định dạng hoặc không xác định được message. | Dùng nguyên chuỗi `ts` Slack trả về; không parse thành số. |
| HTTP 429 | Slack rate limit. | Tôn trọng `Retry-After`, backoff và giới hạn retry. |

Không retry vô hạn với lỗi quyền, channel sai hoặc message không thể cập nhật. Những lỗi này cần sửa cấu hình hoặc chuyển sang luồng tạo message mới. Với timeout, cần lưu ý Slack có thể đã áp dụng update dù ứng dụng chưa nhận được response; có thể đọc lại trạng thái nếu có cơ chế phù hợp hoặc gửi lại cùng trạng thái mong muốn một cách có kiểm soát.

## 10. Đồng bộ trạng thái và xử lý cập nhật đồng thời

Một tác vụ có thể được nhiều worker quan sát hoặc cập nhật gần như cùng lúc. Ví dụ worker A gửi trạng thái “Đang xử lý 80%”, trong khi worker B đã ghi nhận “Hoàn tất”. Nếu request của A tới Slack sau request của B, nội dung cũ có thể ghi đè trạng thái mới.

Để hạn chế tình huống này:

1. Mỗi sự kiện hoặc đối tượng nghiệp vụ có một phiên bản trạng thái tăng dần.
2. Trước khi gửi, worker đọc trạng thái mới nhất và phiên bản tương ứng.
3. Serialize việc cập nhật theo `messageTs` hoặc khóa nghiệp vụ, hoặc dùng cơ chế compare-and-set trong kho dữ liệu.
4. Chỉ cho phép phiên bản mới hơn ghi trạng thái lên message.
5. Sau khi Slack xác nhận, lưu `lastSyncedVersion` để biết phiên bản nào đã được phản ánh.

Slack `chat.update` không nên được xem là một phép compare-and-set theo version của ứng dụng. Nếu nhiều worker gửi cùng lúc, ứng dụng phải tự kiểm soát thứ tự cập nhật. Một hàng đợi có partition key theo message hoặc khóa phân tán có thể giúp tuần tự hóa các update liên quan.

Ví dụ dữ liệu trạng thái:

| `messageTs` | `version` | `status` | Ý nghĩa |
| --- | ---: | --- | --- |
| `1734081300.000200` | 1 | `RUNNING` | Message ban đầu đã đăng. |
| `1734081300.000200` | 2 | `RUNNING` | Đã cập nhật tiến độ đáng kể. |
| `1734081300.000200` | 3 | `SUCCEEDED` | Trạng thái hoàn tất mới nhất. |

Nếu worker cũ đang giữ version 2 sau khi version 3 đã được ghi nhận, worker đó phải bỏ qua update cũ. Không dựa vào thời gian request đến Slack để quyết định trạng thái nào mới hơn.

## 11. Retry, timeout và tính lặp an toàn

Một request update lặp lại cùng `channel`, `ts` và nội dung mong muốn thường có thể hội tụ về cùng một trạng thái hiển thị. Tuy vậy, cần kiểm soát retry để không tạo tải không cần thiết và không để worker cũ ghi đè update mới.

- Với HTTP 429, chờ theo `Retry-After` trước khi gửi lại.
- Với lỗi mạng hoặc lỗi máy chủ tạm thời, dùng exponential backoff kèm jitter và số lần thử tối đa.
- Với `missing_scope`, `cant_update_message` hoặc `channel_not_found`, dừng retry tự động và yêu cầu sửa quyền/cấu hình.
- Với `message_not_found`, xác minh tham chiếu và trạng thái message; chỉ đăng message mới khi chính sách nghiệp vụ cho phép.
- Với timeout không rõ Slack đã nhận request hay chưa, kiểm tra trạng thái lưu nội bộ và chỉ gửi lại phiên bản mới nhất.

Lưu `eventId`, `messageTs`, version, số lần thử và mã lỗi để truy vết. Nếu ứng dụng quyết định tạo message thay thế khi không cập nhật được message cũ, cần đánh dấu tham chiếu cũ đã đóng và lưu liên kết tới message mới để tránh mỗi lần retry lại tạo thêm một message.

## 12. Bảo vệ nội dung khi cập nhật

Message có thể được cập nhật nhiều lần khi trạng thái thay đổi. Mỗi phiên bản nội dung vẫn phải tuân thủ chính sách dữ liệu và quyền truy cập của channel. Không đưa thêm thông tin nhạy cảm vào update chỉ vì message ban đầu đã được đăng thành công.

Trước khi render trạng thái mới, kiểm tra:

- Tenant và workspace của message tham chiếu vẫn khớp với sự kiện.
- Channel còn được phép nhận loại dữ liệu này.
- Nội dung mới không chứa token, webhook URL, thông tin xác thực hoặc dữ liệu cá nhân không cần thiết.
- Mention chỉ dùng người/nhóm đã được xác minh và được phép nhận thông báo.
- Liên kết vẫn trỏ tới hệ thống đáng tin cậy và có kiểm soát truy cập.

Nếu quyền channel thay đổi hoặc message cần chuyển sang một đích khác, không cố cập nhật bằng tham chiếu cũ. Hãy áp dụng quy trình định tuyến mới, xác định đích được phê duyệt và xử lý message cũ theo chính sách lưu trữ.

## 13. Ví dụ vòng đời một tác vụ nền

Giả sử người dùng yêu cầu xuất báo cáo `EXP-8241`. Ứng dụng đăng một message ban đầu vào channel báo cáo:

```text
[RUNNING] Tác vụ EXP-8241 đang được xử lý.
Đã nhận yêu cầu; kết quả sẽ được cập nhật tại message này.
```

Slack trả về `channel` và `ts`. Ứng dụng lưu chúng cùng `tenantId`, `installationId` và mã tác vụ. Khi worker xử lý được một mốc tiến độ đáng kể, renderer tạo nội dung mới và gọi `chat.update` với cùng channel và timestamp. Khi tác vụ hoàn tất, ứng dụng cập nhật message thành:

```text
[SUCCESS] Tác vụ EXP-8241 đã hoàn tất.
Đã xử lý 10.000/10.000 bản ghi trong 42 giây.
Mở trang chi tiết để tải báo cáo.
```

Nếu cần lưu lịch sử các mốc xử lý, ứng dụng đăng reply vào thread thay vì cập nhật mọi tiến độ lên message gốc. Khi tác vụ thất bại, message có thể được cập nhật thành `ERROR` với mã lỗi an toàn và liên kết tới trang chi tiết. Không gửi stack trace hoặc dữ liệu nhạy cảm vào channel.

Luồng này giữ một message dễ tìm cho trạng thái hiện tại. Database vẫn lưu lịch sử tác vụ và các lần chuyển trạng thái; Slack chỉ phản ánh kết quả mới nhất hoặc những mốc được chọn để chia sẻ.

## 14. Kiểm thử `chat.update`

Unit test nên xác minh:

- Ứng dụng lưu đúng `channel` và `ts` từ response của `chat.postMessage`.
- Update dùng timestamp của đúng message, không dùng `thread_ts` thay thế.
- Cập nhật message gốc và reply dùng đúng timestamp tương ứng.
- Fallback `text` và `blocks` được render đầy đủ theo trạng thái mới.
- Trường nội dung bị bỏ khỏi request không vô tình xóa phần bố cục cần giữ.
- Worker có version cũ không thể ghi đè trạng thái mới.
- Lỗi quyền và message không thể cập nhật không bị retry vô hạn.
- Retry sau timeout không tạo message thay thế trùng lặp ngoài chính sách.

Integration test nên dùng bot token và channel thử nghiệm. Tạo một message do bot đăng, lưu `ts`, cập nhật nó rồi xác minh message có nội dung mới và timestamp vẫn là tham chiếu của message đó. Kiểm tra riêng trường hợp bot không phải chủ sở hữu message, channel không hợp lệ, thiếu scope và 429 bằng mock hoặc môi trường thử nghiệm phù hợp.

## 15. Checklist trước khi đưa update vào production

- [ ] Message gốc được tạo bằng Web API và ứng dụng lưu `channel` cùng `ts`.
- [ ] Tham chiếu message gắn với tenant, installation và workspace đúng.
- [ ] Credential có scope ghi message và message thuộc quyền chỉnh sửa của app.
- [ ] `chat.update` dùng `ts` của message cần sửa; `thread_ts` chỉ dùng khi đăng reply mới.
- [ ] Renderer gửi đầy đủ `text` fallback và `blocks` mong muốn.
- [ ] Cập nhật đồng thời được tuần tự hóa hoặc kiểm soát bằng version trong ứng dụng.
- [ ] Retry tôn trọng `Retry-After`, có backoff và giới hạn số lần thử.
- [ ] Timeout và lỗi không rõ kết quả được xử lý để tránh tạo message trùng.
- [ ] Log lưu event ID, message timestamp, version và trạng thái nhưng không chứa secret.
- [ ] Unit/integration test bao phủ message gốc, reply, quyền, lỗi và cập nhật cũ.

## 16. Nguyên tắc cần ghi nhớ

`chat.update` chỉnh sửa một message đã tồn tại bằng `channel` và timestamp `ts` của chính message đó. Hãy lưu hai giá trị ngay sau `chat.postMessage`, giữ `ts` dưới dạng chuỗi và gắn tham chiếu với tenant cùng installation. Với message trong thread, cập nhật message gốc bằng timestamp gốc hoặc cập nhật reply bằng timestamp của reply; dùng `thread_ts` khi cần tạo reply mới.

Mỗi update nên thể hiện đầy đủ trạng thái hiển thị mong muốn, gồm `text` fallback và `blocks` nếu dùng Block Kit. Xác minh quyền chỉnh sửa, kiểm tra response `ok`, tuần tự hóa update và bỏ qua phiên bản cũ để tránh ghi đè trạng thái mới. Khi cần lịch sử diễn biến, đăng reply trong thread; khi chỉ cần trạng thái hiện tại, cập nhật message gốc. Cách chọn đúng giúp channel dễ theo dõi và vòng đời thông báo phản ánh chính xác trạng thái nghiệp vụ.
