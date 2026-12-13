# invalid_blocks, invalid_arguments và nội dung vượt giới hạn

Khi gửi Block Kit bằng Slack Web API hoặc Java Slack SDK, một request có thể thất bại vì cấu trúc block không hợp lệ, tham số method sai hoặc nội dung vượt giới hạn Slack cho phép. Các lỗi này thường xuất hiện khi message được dựng từ dữ liệu động như log, tên dịch vụ, mô tả incident, danh sách fields hoặc button. Chúng cần được xử lý như lỗi payload/cấu hình để sửa dữ liệu trước khi gửi lại, không phải lỗi mạng có thể khắc phục bằng retry liên tục.

Với SUPPORT_NOTIFICATION_SLACK, cần kiểm tra cả cấu trúc Block Kit lẫn tham số API trước khi gọi Slack. Khi nhận lỗi, ghi nhận method, error code và thông tin chẩn đoán an toàn; thu hẹp payload để tìm block hoặc tham số gây lỗi; sau đó sửa template, giới hạn độ dài hoặc chuẩn hóa dữ liệu. Không log bot token, webhook URL hay nội dung log nhạy cảm chỉ để tìm nguyên nhân.

## 1. Phân biệt ba nhóm lỗi

### invalid_blocks: cấu trúc Block Kit không hợp lệ

`invalid_blocks` cho biết Slack không chấp nhận danh sách blocks được gửi trong request. Nguyên nhân thường nằm trong schema hoặc cách lồng ghép:

- Block thiếu trường bắt buộc hoặc dùng sai kiểu dữ liệu.
- Dùng block không được hỗ trợ trên bề mặt đích.
- Đặt element vào vị trí không hợp lệ, chẳng hạn dùng một input element như accessory của message.
- Text object có `type` không phù hợp hoặc thiếu `text`.
- Button, select hoặc option thiếu trường bắt buộc.
- Vượt giới hạn số lượng block, element, field hoặc độ dài text.
- `block_id`, `action_id`, option hoặc cấu trúc con không đáp ứng quy tắc của loại block.

Ví dụ JSON sau hợp lệ về cú pháp JSON nhưng sai schema Block Kit vì `button.text` phải là một text object:

~~~json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "Thanh toán đang gián đoạn."
  },
  "accessory": {
    "type": "button",
    "action_id": "ack_incident",
    "text": "Nhận xử lý"
  }
}
~~~

Sửa `text` thành composition object phù hợp:

~~~json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "Thanh toán đang gián đoạn."
  },
  "accessory": {
    "type": "button",
    "action_id": "ack_incident",
    "text": {
      "type": "plain_text",
      "text": "Nhận xử lý"
    },
    "value": "INC-1042"
  }
}
~~~

### invalid_arguments: tham số của method sai

`invalid_arguments` thường cho biết một hoặc nhiều tham số gửi tới method không đúng hợp đồng. Lỗi có thể nằm ngoài mảng blocks:

- Thiếu tham số bắt buộc như `channel` hoặc truyền giá trị không đúng kiểu.
- Truyền `thread_ts` sai định dạng hoặc không thuộc conversation đã chỉ định.
- Truyền `blocks` dưới dạng chuỗi JSON thay vì danh sách block theo model/request.
- Dùng kiểu boolean/string/number không đúng cho một tham số.
- Truyền ID tài nguyên không phù hợp với workspace hoặc method.
- Kết hợp các tham số không được hỗ trợ cùng nhau.

Ví dụ, `chat.postMessage` cần conversation nhận tin nhắn và `thread_ts` phải là timestamp của message gốc trong chính conversation đó. Một payload Block Kit hoàn toàn hợp lệ vẫn có thể thất bại nếu channel hoặc thread reference sai.

`invalid_arguments` là mã tổng quát. Một số method trả thêm thông tin chẩn đoán trong response metadata hoặc thông báo lỗi; các method khác có thể trả mã cụ thể hơn như `missing_argument`, `channel_not_found`, `invalid_blocks` hoặc lỗi chuyên biệt. Không giả định mọi method đều dùng cùng một danh sách mã lỗi.

### Nội dung vượt giới hạn

Slack áp dụng giới hạn ở nhiều cấp: toàn message, từng block, từng text object và danh sách element/option. Payload có thể đúng schema nhưng vẫn bị từ chối hoặc bị cắt ngắn nếu vượt giới hạn.

Ví dụ, một message có 12 fields trong một section có thể sai dù mỗi field đều có text hợp lệ. Một section có summary dài hơn giới hạn text cũng có thể bị từ chối dù JSON và các trường khác đều đúng.

Vì vậy, cần kiểm tra giới hạn trước khi gửi và thiết kế cách rút gọn hoặc chuyển nội dung dài sang file/link phù hợp. Không đợi tới lúc Slack trả lỗi mới xử lý dữ liệu đầu vào.

## 2. Các giới hạn Block Kit thường cần kiểm tra

Bảng dưới đây tóm tắt các giới hạn phổ biến của message Block Kit. Giới hạn có thể khác theo block, element, method và bề mặt (message, modal, Home tab); khi triển khai, đối chiếu tài liệu Slack hiện hành của đúng loại object.

| Thành phần | Giới hạn phổ biến | Cách xử lý |
|---|---:|---|
| Blocks trong message | Tối đa 50 blocks | Chia message theo mục đích hoặc gửi phần chi tiết vào thread |
| Blocks trong modal hoặc Home tab | Tối đa 100 blocks | Giữ view gọn; phân trang hoặc chia section theo luồng |
| `section.text` | Tối đa 3.000 ký tự | Rút gọn summary và liên kết tới nguồn chi tiết |
| `section.fields` | Tối đa 10 fields mỗi section | Chọn các thuộc tính quan trọng nhất hoặc chia thành section khác |
| Text trong mỗi section field | Tối đa 2.000 ký tự | Cắt theo quy tắc nội dung, không cắt tùy tiện giữa thông tin quan trọng |
| `header.text` | Tối đa 150 ký tự | Dùng tiêu đề ngắn, đưa chi tiết xuống section |
| Elements trong `actions` block | Tối đa 25 elements | Chỉ giữ hành động chính; gom thao tác phụ vào menu phù hợp |
| Elements trong `context` block | Tối đa 10 elements | Chỉ hiển thị metadata cần thiết |
| Nhãn button | Tối đa 75 ký tự | Dùng động từ ngắn, rõ nghĩa |
| `block_id` và `action_id` | Tối đa 255 ký tự | Dùng ID ổn định, ngắn và không nhúng dữ liệu động dài |
| Text message ở cấp `chat.postMessage` | Tối đa khoảng 40.000 ký tự | Không dùng text fallback để nhét toàn bộ log hoặc báo cáo |

Đây không phải bảng thay thế tài liệu schema. Một số object còn có giới hạn riêng cho placeholder, option text/value, confirm dialog, URL, alt text hoặc input. Nếu dùng một block/element không liệt kê ở đây, hãy kiểm tra giới hạn của đúng object trước khi phát hành.

### Không chỉ kiểm tra tổng số ký tự

Một payload có thể có tổng dung lượng nhỏ nhưng vẫn vượt giới hạn ở một trường cụ thể. Ví dụ:

- Một `section.text` dài 3.100 ký tự vẫn vượt giới hạn dù toàn message chỉ có 4.000 ký tự.
- Một section có 11 fields vượt số field cho phép dù mỗi field chỉ chứa vài từ.
- Một `actions` block có 26 buttons vượt giới hạn element dù JSON rất nhỏ.
- Một `header.text` dài có thể vượt giới hạn dù các section khác ngắn.

Validation phải theo từng loại block/element, không chỉ đo tổng kích thước JSON hoặc tổng số ký tự message.

## 3. Phân biệt lỗi Block Kit với lỗi gửi và quyền

Không phải mọi lỗi từ Slack đều là lỗi payload. Hãy phân loại trước khi sửa:

| Dấu hiệu | Nhóm lỗi | Hướng xử lý |
|---|---|---|
| `invalid_blocks` | Schema/layout Block Kit | Kiểm tra block type, trường bắt buộc, vị trí element và giới hạn |
| `invalid_arguments`, `missing_argument` | Tham số method | Kiểm tra tên, kiểu, giá trị và tổ hợp tham số |
| `msg_too_long` hoặc lỗi giới hạn nội dung tương ứng | Nội dung vượt giới hạn | Rút gọn hoặc chia nội dung theo chính sách |
| `missing_scope` | Token thiếu OAuth scope | Cập nhật scope và quy trình cài đặt/ủy quyền |
| `not_in_channel`, `channel_not_found` | Quyền hoặc destination | Kiểm tra installation, channel ID và membership |
| `invalid_auth`, `token_revoked` | Credential | Kiểm tra token/installation và quy trình OAuth |
| HTTP 429 | Rate limit | Tôn trọng `Retry-After` |
| HTTP 5xx hoặc lỗi kết nối | Lỗi tạm thời | Retry có giới hạn và backoff |

Tên error code có thể khác giữa Web API method, Incoming Webhook và lớp HTTP trung gian. Hãy dùng response thực tế của endpoint đang gọi, không ánh xạ mọi lỗi HTTP 400 thành `invalid_blocks` hoặc mọi lỗi 500 thành retry an toàn.

## 4. Đọc đúng response của Slack

### Slack Web API và Java Slack SDK

Slack Web API có thể trả HTTP 200 nhưng JSON chứa `ok: false`. Vì vậy, không chỉ kiểm tra HTTP status. Với Java Slack SDK, kiểm tra `response.isOk()` và đọc `response.getError()` khi thất bại.

Ví dụ:

~~~java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(fallbackText)
    .blocks(blocks)
);

if (!response.isOk()) {
    String errorCode = response.getError();
    // Phân loại errorCode và ghi log an toàn.
    throw new SlackDeliveryException(errorCode);
}
~~~

Nếu phiên bản SDK cung cấp response metadata hoặc thông tin lỗi chi tiết, có thể ghi nhận phần chẩn đoán đã được làm sạch. Không serialize toàn bộ request/response ra log nếu payload có thông tin khách hàng hoặc bí mật.

### Incoming Webhooks

Incoming Webhook có hợp đồng phản hồi khác Web API. Khi thành công, Slack thường trả HTTP 200 với body `ok`; lỗi payload hoặc URL có thể trả status/body khác. Không tìm trường `ok` trong JSON Web API vì response webhook chuẩn thường là văn bản thuần.

Nếu gửi cùng Block Kit qua webhook, kiểm tra HTTP status và body theo hợp đồng webhook. Nếu lỗi cho biết payload không hợp lệ, sửa cấu trúc/nội dung trước khi gửi lại. Nếu timeout, kết quả có thể không xác định; không nhầm timeout với lỗi schema chắc chắn.

### Ghi log có ích nhưng an toàn

Thông tin log nên gồm:

- `notification_id` hoặc correlation ID nội bộ.
- Slack method hoặc loại delivery (Web API/Incoming Webhook).
- Installation ID và destination key, không phải token hay webhook URL.
- HTTP status, `ok` và error code.
- Phiên bản template, số block và kích thước payload.
- Loại block/field đã được validation đánh dấu lỗi nếu ứng dụng xác định được.

Không ghi bot token, signing secret, webhook URL, upload URL, nội dung file hoặc payload đầy đủ khi có thể chứa dữ liệu nhạy cảm. Nếu cần giữ payload để điều tra, dùng kho lưu trữ có kiểm soát truy cập, thời hạn lưu và cơ chế che dữ liệu.

## 5. Quy trình tìm block hoặc tham số gây lỗi

Khi nhận `invalid_blocks` hoặc `invalid_arguments`, không sửa ngẫu nhiên nhiều phần cùng lúc. Thu hẹp phạm vi theo từng bước:

1. Ghi nhận method, error code, response metadata an toàn và template version.
2. Xác nhận JSON được serialize hợp lệ; nếu dùng SDK builder, serialize một bản test để kiểm tra cấu trúc.
3. Kiểm tra tham số ngoài `blocks`: channel, thread timestamp, token context và các option của method.
4. Xác nhận bề mặt đích có hỗ trợ từng block/element được dùng.
5. Kiểm tra từng block: `type`, trường bắt buộc, kiểu dữ liệu và vị trí element.
6. Kiểm tra giới hạn số lượng và độ dài của từng trường.
7. Tạm bỏ các block tùy chọn để gửi một payload tối thiểu.
8. Thêm lại từng block hoặc từng nhóm block cho tới khi lỗi tái xuất hiện.
9. Sửa factory/template và thêm regression test cho trường hợp gây lỗi.
10. Gửi thử lại bằng installation và channel thử nghiệm phù hợp.

Nếu payload có nhiều block, có thể dùng cách chia đôi danh sách để thu hẹp nhanh: gửi nửa đầu, nửa sau, rồi tiếp tục chia nhóm lỗi. Cách này chỉ là kỹ thuật chẩn đoán; sau khi tìm ra block, vẫn phải kiểm tra quan hệ với các block khác và thứ tự hiển thị.

~~~mermaid
flowchart TD
    A[Slack trả lỗi] --> B[Đọc HTTP status và error code]
    B --> C{Validation hay transient?}
    C -->|429 / 5xx / network| D[Retry policy phù hợp]
    C -->|invalid_blocks / invalid_arguments| E[Không retry mù]
    E --> F[Kiểm tra method arguments]
    F --> G[Validate JSON và Block Kit schema]
    G --> H[Kiểm tra limits]
    H --> I[Thu hẹp payload tối thiểu]
    I --> J[Sửa template và thêm regression test]
    J --> K[Gửi thử lại]
~~~

## 6. Dùng builder và validation phía ứng dụng

Java Slack SDK builder giúp tránh nhiều lỗi do nối chuỗi JSON, nhưng không đảm bảo mọi payload đều được Slack chấp nhận. Builder có thể cho phép tạo một object có kiểu Java nhưng tổ hợp object đó vẫn không hợp lệ với schema của một block hoặc bề mặt cụ thể. Một số giới hạn chỉ được Slack xác minh khi nhận request.

Nên đặt validation trước lớp sender:

- Kiểm tra số lượng blocks theo bề mặt.
- Kiểm tra số fields, actions elements và context elements theo block.
- Kiểm tra độ dài header, section text, field text và button label.
- Kiểm tra các trường bắt buộc và `action_id` của element tương tác.
- Kiểm tra `channel_id` và `thread_ts` được cung cấp đúng kiểu, đúng workspace và cùng conversation.
- Kiểm tra nội dung fallback ở cấp message.

Ví dụ helper đếm code point và kiểm tra giới hạn text:

~~~java
public final class SlackTextLimits {
    private SlackTextLimits() {}

    public static int characterCount(String value) {
        return value == null ? 0 : value.codePointCount(0, value.length());
    }

    public static void requireAtMost(
        String fieldName,
        String value,
        int maxCharacters
    ) {
        int count = characterCount(value);
        if (count > maxCharacters) {
            throw new IllegalArgumentException(
                fieldName + " exceeds " + maxCharacters + " characters"
            );
        }
    }

    public static String truncateAtCodePoint(
        String value,
        int maxCharacters
    ) {
        if (value == null) return "";
        int count = characterCount(value);
        if (count <= maxCharacters) return value;

        int end = value.offsetByCodePoints(0, maxCharacters);
        return value.substring(0, end);
    }
}
~~~

Helper này minh họa cách tránh cắt đôi surrogate pair trong Java. Cần cấu hình `maxCharacters` theo đúng trường Slack đang dùng; không dùng một con số chung cho tất cả text object. Nếu cần thêm dấu `…`, hãy trừ độ dài dấu đó khỏi ngân sách ký tự. Cách đếm code point cũng nên được kiểm chứng với quy tắc giới hạn của object và dữ liệu Unicode thực tế.

Không nên âm thầm cắt nội dung quan trọng. Tốt hơn là validation trả lỗi có tên trường và giới hạn; lớp dựng message quyết định rút gọn theo ngữ nghĩa, bỏ metadata ít quan trọng hoặc chuyển phần chi tiết sang file/log store có quyền truy cập.

## 7. Xử lý nội dung dài mà vẫn giữ thông tin quan trọng

Một cảnh báo vận hành thường kết hợp summary, exception, stack trace, log, URL và metadata. Không nên đưa tất cả vào một section hoặc fallback text. Hãy phân tầng nội dung:

1. **Thông tin cần hành động ngay:** dịch vụ, mức độ, tác động, incident ID và trạng thái.
2. **Tóm tắt lỗi:** một vài dòng có ý nghĩa, đã loại bỏ token/cookie và dữ liệu cá nhân.
3. **Hành động:** nút nhận xử lý, runbook hoặc dashboard đã được kiểm tra.
4. **Chi tiết dài:** file log, report hoặc hệ thống quan sát có kiểm soát truy cập.

Ví dụ, thay vì đưa toàn bộ stack trace 20.000 ký tự vào `section.text`, message có thể hiển thị:

~~~text
P1: payment-api không xử lý được giao dịch.
Incident: INC-1042
Lỗi chính: Connection timed out khi gọi payment-provider.
Chi tiết: mở log đính kèm trong thread hoặc dashboard nội bộ.
~~~

Phần log đầy đủ có thể được tải vào thread bằng cơ chế upload file hiện hành, hoặc lưu trong hệ thống quan sát và đưa link đã kiểm tra quyền truy cập. Không đưa link công khai tới dữ liệu nhạy cảm chỉ để tránh giới hạn Block Kit.

Nếu cần chia message dài thành nhiều phần, giữ mỗi phần có context và thứ tự rõ ràng. Có thể gửi message gốc với summary rồi gửi phần chi tiết trong thread. Đừng chia cắt một JSON payload tùy tiện thành nhiều request mà không xác định ranh giới block và trải nghiệm người đọc.

## 8. JSON escaping và Slack mrkdwn là hai lớp khác nhau

Một chuỗi có thể là JSON hợp lệ nhưng vẫn gây định dạng ngoài ý muốn khi Slack diễn giải `mrkdwn`. Jackson hoặc serializer của SDK xử lý escape JSON như dấu nháy và newline. Nó không tự vô hiệu hóa cú pháp Slack như mention, link hoặc định dạng.

Ví dụ, dữ liệu log không tin cậy chứa chuỗi giống cú pháp mention hoặc markup. Nếu đưa trực tiếp vào `MarkdownTextObject`, Slack có thể diễn giải nó thay vì hiển thị nguyên văn. Đối với nội dung không cần định dạng, ưu tiên `PlainTextObject`. Nếu dùng mrkdwn, escape ký tự đặc biệt theo quy tắc Slack và chỉ tạo mention/link từ ID hoặc URL đã xác thực.

Không dùng escape HTML tổng quát như thể nó là JSON serializer hoặc Slack mrkdwn sanitizer. Mỗi lớp có quy tắc riêng:

| Lớp | Vấn đề cần xử lý | Cách phù hợp |
|---|---|---|
| JSON | Dấu nháy, backslash, newline, Unicode | Jackson hoặc serializer của SDK |
| Block Kit schema | Kiểu object, trường bắt buộc, vị trí lồng | Model/builder và validation theo schema |
| Slack mrkdwn | Mention, link, dấu định dạng và ký tự đặc biệt | Plain text hoặc escape theo cú pháp Slack |
| Business validation | Dữ liệu nhạy cảm, URL, quyền và độ dài theo nghiệp vụ | Allowlist, redaction và validation riêng |

## 9. Không retry lỗi validation như lỗi tạm thời

`invalid_blocks`, `invalid_arguments` và lỗi vượt giới hạn thường không tự biến mất sau vài giây. Retry cùng một payload sẽ tạo thêm request lỗi, tăng log noise và có thể làm worker backlog lớn hơn.

Chính sách gợi ý:

| Kết quả | Retry? | Xử lý |
|---|---|---|
| `invalid_blocks` | Không retry payload cũ | Đưa delivery vào FAILED/dead-letter, sửa template hoặc dữ liệu rồi tạo lần gửi mới có kiểm soát |
| `invalid_arguments` | Không retry payload cũ | Kiểm tra method contract và tham số |
| Nội dung vượt giới hạn | Không retry payload cũ | Rút gọn/chia nội dung hoặc chuyển file/link |
| `missing_scope`, `invalid_auth` | Không retry liên tục | Cấp quyền hoặc khôi phục credential trước khi gửi lại |
| `not_in_channel`, `channel_not_found` | Không retry liên tục | Sửa destination/membership |
| HTTP 429 | Có, sau `Retry-After` | Backoff và giới hạn retry |
| HTTP 5xx hoặc lỗi mạng tạm thời | Có giới hạn | Exponential backoff, jitter và xử lý kết quả UNKNOWN nếu timeout |

Nếu template đã được sửa, tạo payload mới và ghi nhận template version mới. Không ghi đè lịch sử delivery thất bại thành công giả; giữ error code và liên kết giữa lần gửi cũ với lần gửi lại đã sửa.

## 10. Kiểm thử để ngăn lỗi quay lại

Nên kiểm thử ở ba tầng:

### Unit test cho factory và validator

- Mỗi template tạo đúng loại block và đúng trường bắt buộc.
- Section không vượt 3.000 ký tự; field text và header được kiểm tra theo giới hạn riêng.
- Số fields, actions elements, context elements và tổng blocks không vượt giới hạn tương ứng.
- Nội dung tiếng Việt, emoji, dấu nháy, newline và ký tự Unicode serialize hợp lệ.
- Dữ liệu log không tạo mention/link/markup ngoài ý muốn.
- Button/select có `action_id`, option có `text` và `value` hợp lệ.
- `channel_id` và `thread_ts` không bị tráo hoặc ghép từ hai conversation khác nhau.

### Contract/integration test

- Gửi payload mẫu tới workspace thử nghiệm bằng đúng installation.
- Xác nhận Web API response `ok=true`; không chỉ kiểm tra HTTP 200.
- Xác nhận Incoming Webhook trả status/body thành công theo hợp đồng webhook.
- Thử payload cố ý sai schema để xác nhận error được phân loại là validation failure.
- Thử payload gần giới hạn và vượt giới hạn để xác nhận validator chặn trước khi gọi Slack.

### Regression test

Khi thêm một field hoặc button mới, kiểm tra lại thứ tự block, action ID, fallback text và giới hạn. Lưu các payload fixture nhỏ đã biết là hợp lệ và không hợp lệ; dùng chúng để bảo đảm thay đổi template không tái tạo lỗi cũ.

Không cần gửi mọi trường hợp lỗi tới Slack thật. Phần lớn validation nên được kiểm tra cục bộ; integration test chỉ cần một số trường hợp đại diện trong workspace thử nghiệm.

## 11. Checklist xử lý khi nhận invalid_blocks hoặc invalid_arguments

1. Ghi lại method, HTTP status, `ok`, error code và correlation ID.
2. Xác định lỗi đến từ Web API hay Incoming Webhook vì response contract khác nhau.
3. Kiểm tra tham số method ngoài `blocks`: channel, thread timestamp và kiểu dữ liệu.
4. Parse/serialize payload bằng công cụ chuẩn; không ghép JSON bằng chuỗi.
5. Kiểm tra block type, trường bắt buộc, composition object và vị trí element.
6. Kiểm tra giới hạn từng trường, số lượng fields/elements và số blocks theo bề mặt.
7. Rút payload về mẫu tối thiểu, sau đó thêm lại từng phần để tìm lỗi.
8. Kiểm tra dữ liệu động, Unicode, mrkdwn, URL và secret redaction.
9. Sửa factory/template và thêm unit/regression test.
10. Không retry payload cũ khi lỗi là validation hoặc giới hạn.
11. Gửi lại payload đã sửa bằng đúng installation và destination.
12. Giữ log chẩn đoán an toàn, không ghi token, webhook URL hoặc payload nhạy cảm.

Khi Slack trả `invalid_blocks`, hãy kiểm tra schema và giới hạn của từng block; khi trả `invalid_arguments`, kiểm tra hợp đồng tham số của method; khi nội dung vượt giới hạn, rút gọn hoặc chuyển phần chi tiết sang file/link phù hợp. Builder và Java Slack SDK giảm lỗi cấu trúc nhưng không thay thế validation trước khi gửi. Phân loại đúng lỗi, sửa payload và thêm regression test sẽ giúp hệ thống thông báo ổn định mà không lãng phí retry hoặc tạo nhiễu trong channel vận hành.
