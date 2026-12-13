# channel, text, blocks và nội dung thông báo

## 1. Cấu trúc một message gửi qua Slack Web API

Khi ứng dụng Java/Spring gửi thông báo bằng Slack Web API, phương thức thường dùng là `chat.postMessage`. Một request cần xác định channel đích và nội dung message. Nội dung có thể là văn bản thuần qua trường `text`, hoặc bố cục có cấu trúc qua `blocks` của Block Kit. Khi dùng blocks, trường `text` cấp message vẫn rất hữu ích để cung cấp nội dung dự phòng và hỗ trợ khả năng truy cập.

Ba thành phần cần phân biệt:

- **`channel`:** xác định cuộc hội thoại mà message sẽ xuất hiện. Nên dùng channel ID đã được cấu hình và kiểm tra quyền.
- **`text`:** nội dung văn bản cấp message. Đây là nội dung chính khi gửi message đơn giản và thường là phần dự phòng khi message có blocks.
- **`blocks`:** danh sách các khối Block Kit dùng để trình bày tiêu đề, nội dung, trường dữ liệu, ngữ cảnh hoặc thành phần tương tác.

Trong module `SUPPORT_NOTIFICATION_SLACK`, các thành phần này giúp hệ thống thông báo vận hành, kết quả tác vụ và cập nhật nghiệp vụ có cấu trúc rõ ràng. Nội dung cần đủ ngữ cảnh để người nhận hành động, đồng thời định tuyến đúng channel hoặc thread, bảo vệ thông tin nhạy cảm và tránh tạo nhiễu.

## 2. Trường `channel`: chọn đúng cuộc hội thoại

`channel` là tham số xác định nơi Slack đăng message. Với `chat.postMessage`, nên truyền channel ID thay vì tên channel. Channel ID là định danh kỹ thuật ổn định hơn tên hiển thị và giúp router kiểm soát đích gửi theo workspace, tenant và recipient key.

Ví dụ request tối giản:

```json
{
  "channel": "C012ABCDEF",
  "text": "Dịch vụ report-service đã khởi động thành công."
}
```

Giá trị `C012ABCDEF` chỉ là dữ liệu minh họa. Trong ứng dụng thực tế, channel ID phải được tra cứu từ cấu hình destination đã được phê duyệt, không nhận trực tiếp từ client hoặc nội dung sự kiện không đáng tin cậy.

Trước khi gửi, cần xác nhận:

- Channel thuộc đúng Slack workspace/installation của token đang dùng.
- Bot đã được thêm vào channel, đặc biệt với private channel.
- Token có scope gửi message cần thiết, thường là `chat:write`.
- Destination được cho phép nhận loại sự kiện và mức phân loại dữ liệu tương ứng.

Token hợp lệ không có nghĩa bot có thể gửi vào mọi channel. Nếu channel không tồn tại, thuộc workspace khác hoặc bot không có quyền truy cập, Slack có thể trả lỗi như `channel_not_found` hoặc `not_in_channel`. Router cần báo lỗi rõ ràng và dừng gửi tới destination sai; không tự chuyển sang một channel mặc định toàn cục.

Với hệ thống nhiều tenant, mapping thường theo cấu trúc `tenantId -> installationId -> recipientKey -> channelId`. Cách này giúp cùng một khóa nghiệp vụ như `report-operations` trỏ tới channel riêng của từng tenant và tránh gửi nhầm dữ liệu giữa các khách hàng.

## 3. Trường `text`: nội dung chính và nội dung dự phòng

Khi message chỉ cần một câu ngắn, `text` là cách đơn giản và dễ đọc nhất:

```json
{
  "channel": "C012ABCDEF",
  "text": "Tác vụ EXP-8241 đã hoàn tất. Đã xử lý 10.000 bản ghi trong 42 giây."
}
```

Một thông báo tốt thường trả lời được các câu hỏi: chuyện gì đã xảy ra, đối tượng nào liên quan, mức độ ảnh hưởng ra sao và người nhận cần làm gì tiếp theo. Tránh nội dung quá chung chung như “Có lỗi xảy ra” hoặc “Job failed” vì người nhận phải tự tìm ngữ cảnh.

Khi message có `blocks`, trường `text` cấp message còn đóng vai trò fallback. Slack và các công nghệ hỗ trợ truy cập có thể dùng trường này để đọc nội dung cho người dùng sử dụng screen reader. Vì vậy, nếu cung cấp `text`, hãy bảo đảm nó tóm tắt đủ thông tin quan trọng có trong blocks; không để fallback chỉ là một tiêu đề chung chung trong khi chi tiết cần hành động chỉ nằm trong giao diện trực quan.

Ví dụ fallback tốt:

```json
{
  "channel": "C012ABCDEF",
  "text": "[ERROR] Tác vụ xuất báo cáo EXP-8241 thất bại trong production. Đã xử lý 8.200/10.000 bản ghi. Xem chi tiết tại trang tác vụ.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "plain_text",
        "text": "Tác vụ EXP-8241 thất bại; đã xử lý 8.200/10.000 bản ghi."
      }
    }
  ]
}
```

Ví dụ trên minh họa fallback đi cùng một block hợp lệ. Khi chỉ gửi văn bản, hãy bỏ hẳn trường `blocks`. Khi đã dùng blocks, hãy viết fallback như một bản tóm tắt độc lập, có thể hiểu được mà không cần nhìn thấy bố cục blocks.

`text` có thể chứa cú pháp `mrkdwn` của Slack, nhưng đó không phải toàn bộ cú pháp Markdown. Nếu muốn trình bày đơn giản, dùng văn bản thuần; nếu cần định dạng, chỉ sử dụng các cú pháp Slack hỗ trợ như in đậm, nghiêng, code, liên kết và xuống dòng.

## 4. Trường `blocks`: trình bày message bằng Block Kit

`blocks` là một mảng các đối tượng mô tả từng khối nội dung. Block Kit cho phép tách thông tin thành các phần dễ quét, chẳng hạn:

- `header`: tiêu đề ngắn của thông báo.
- `section`: đoạn văn hoặc nhóm trường dữ liệu.
- `context`: thông tin bổ sung như service, môi trường hoặc thời điểm.
- `divider`: đường phân cách giữa các nhóm nội dung.
- `actions`: nút hoặc thành phần tương tác khi ứng dụng có xử lý tương tác tương ứng.

Không cần dùng nhiều block cho mọi message. Với thông báo chỉ có một câu, `text` thường dễ đọc hơn. Dùng blocks khi người nhận cần so sánh nhiều trường, nhận biết nhanh severity, hoặc tìm liên kết/hành động tiếp theo.

Ví dụ một message cảnh báo vận hành:

```json
{
  "channel": "C012ABCDEF",
  "text": "[ERROR] report-service không thể xuất báo cáo EXP-8241 trong production. Đã xử lý 8.200/10.000 bản ghi. Xem chi tiết tại https://internal.example/tasks/EXP-8241",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Tác vụ xuất báo cáo thất bại"
      }
    },
    {
      "type": "section",
      "fields": [
        { "type": "mrkdwn", "text": "*Mức độ*\nERROR" },
        { "type": "mrkdwn", "text": "*Môi trường*\nproduction" },
        { "type": "mrkdwn", "text": "*Dịch vụ*\nreport-service" },
        { "type": "mrkdwn", "text": "*Mã tác vụ*\nEXP-8241" }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Đã xử lý 8.200 trên 10.000 bản ghi. Cần kiểm tra danh sách bản ghi lỗi trước khi chạy lại."
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "mrkdwn",
          "text": "Service: report-service | Event: evt-91d8f0 | Correlation: corr-a18d2c"
        }
      ]
    }
  ]
}
```

Trong ví dụ, header nêu sự kiện, section gom các trường cần quét, phần mô tả giải thích tác động và context cung cấp mã truy vết. Fallback `text` có cùng thông tin cốt lõi để người nhận vẫn hiểu message khi không đọc được blocks.

## 5. Chọn `plain_text` hay `mrkdwn`

Nhiều block có trường văn bản với kiểu `plain_text` hoặc `mrkdwn`.

**`plain_text`** phù hợp với dữ liệu cần hiển thị nguyên văn, đặc biệt là tên khách hàng, mã tác vụ, tên file, nội dung do người dùng nhập hoặc chuỗi có ký tự đặc biệt. Kiểu này giảm nguy cơ dữ liệu đầu vào bị diễn giải thành cú pháp định dạng hoặc mention.

**`mrkdwn`** phù hợp với nội dung do ứng dụng kiểm soát và cần định dạng, ví dụ nhãn in đậm, xuống dòng hoặc liên kết có tiêu đề. Slack hỗ trợ một tập cú pháp riêng; không nên giả định mọi cú pháp Markdown trên GitHub đều hoạt động giống nhau trong message.

Ví dụ:

```json
{
  "type": "section",
  "fields": [
    {
      "type": "plain_text",
      "text": "Mã khách hàng: CUST-4821"
    },
    {
      "type": "mrkdwn",
      "text": "*Mức độ:* `WARNING`"
    }
  ]
}
```

Nếu đưa dữ liệu người dùng vào `mrkdwn`, cần kiểm soát ký tự đặc biệt và không để đầu vào tạo ra liên kết, mention hoặc định dạng ngoài ý muốn. Không nối chuỗi tùy ý từ người dùng vào nội dung có cú pháp Slack. Hãy ưu tiên `plain_text` cho dữ liệu không cần định dạng.

## 6. Thiết kế nội dung theo mục đích thông báo

Các nhóm sự kiện khác nhau cần những trường thông tin khác nhau. Có thể chuẩn hóa nội dung theo loại sự kiện trước khi render.

| Nhóm message | Nội dung nên có | Người nhận cần làm gì |
| --- | --- | --- |
| Cảnh báo vận hành | Severity, service, environment, thời điểm, tín hiệu/ảnh hưởng, correlation ID, dashboard hoặc runbook. | Đánh giá mức độ ảnh hưởng và xử lý sự cố. |
| Kết quả tác vụ | Tên và mã tác vụ, trạng thái, số bản ghi xử lý, thời lượng, số lỗi, liên kết chi tiết. | Xem kết quả, tải dữ liệu hoặc xử lý bản ghi lỗi. |
| Cập nhật nghiệp vụ | Đối tượng nghiệp vụ, trạng thái mới, tác động, người phụ trách hoặc SLA, liên kết hồ sơ. | Phê duyệt, tiếp nhận hoặc thực hiện bước tiếp theo. |
| Khôi phục sự cố | Sự cố được khôi phục, thời điểm, thời lượng ảnh hưởng, trạng thái còn tồn tại nếu có. | Xác nhận dịch vụ ổn định và theo dõi sau khôi phục. |

Không đưa toàn bộ stack trace, request body hoặc bản ghi dữ liệu vào Slack. Message nên tóm tắt sự kiện và cung cấp liên kết tới hệ thống nguồn có xác thực để xem chi tiết. Tránh gửi dữ liệu cá nhân, token, webhook URL, session cookie hoặc thông tin thanh toán.

## 7. Định dạng thời gian, liên kết và mã truy vết

Thời gian nên có múi giờ rõ ràng. Với hệ thống chạy ở nhiều vùng, có thể lưu thời gian nội bộ theo UTC rồi hiển thị theo múi giờ đã thống nhất với người nhận. Tránh hiển thị giờ địa phương không ghi múi giờ vì người đọc có thể hiểu nhầm thời điểm sự kiện.

Liên kết nên trỏ tới dashboard, runbook, trang chi tiết tác vụ hoặc hồ sơ nghiệp vụ đã được kiểm soát truy cập. Trong `mrkdwn`, Slack hỗ trợ dạng liên kết:

```text
<https://internal.example/tasks/EXP-8241|Mở chi tiết tác vụ>
```

Mã `eventId`, `jobId`, `correlationId` hoặc `traceId` giúp người nhận và đội phát triển tìm đúng bản ghi trong hệ thống. Không đưa mã truy vết chứa dữ liệu bí mật hoặc token vào message.

Nếu message cần nhắc tới một Slack user hoặc channel, sử dụng ID đã được xác minh và cú pháp mention phù hợp. Không ghép chuỗi `@here`, `@channel` hoặc mention từ nội dung người dùng nhập vào message một cách tự do. Mention có thể kích hoạt thông báo tới nhiều người và làm tăng nhiễu; chỉ dùng khi quy tắc sự kiện và chính sách recipient cho phép.

## 8. Kiểm soát độ dài, số lượng block và nội dung không hợp lệ

Slack áp dụng giới hạn về kích thước message và cấu trúc cho từng loại block. Nếu nội dung quá dài hoặc block không đúng schema, API có thể từ chối request hoặc nội dung có thể bị cắt. Vì giới hạn phụ thuộc loại block và thay đổi theo tài liệu Slack, renderer nên kiểm tra payload trước khi gửi và tham chiếu giới hạn hiện hành của từng loại block.

Một số nguyên tắc thực tế:

- Giữ tiêu đề ngắn, có thể nhận biết khi channel có nhiều message.
- Giới hạn số trường hiển thị; chỉ đưa những dữ liệu giúp người nhận quyết định.
- Cắt bớt phần mô tả dài và dẫn tới trang chi tiết thay vì nhồi toàn bộ nội dung.
- Không tạo block rỗng hoặc trường bắt buộc có giá trị null.
- Kiểm tra URL, kiểu block và số lượng phần tử trước khi gọi API.
- Cung cấp `text` fallback dễ hiểu khi dùng `blocks`.
- Dùng cùng một quy ước severity và nhãn giữa các loại thông báo.

Renderer nên trả lỗi validation nội bộ trước khi gọi Slack nếu payload không hợp lệ. Không retry cùng một payload sai vì retry không thể sửa schema hoặc nội dung.

## 9. Gửi message bằng Slack SDK cho Java

Slack SDK cho Java cung cấp `MethodsClient` để gọi Web API. Có thể đóng gói gửi message trong adapter và nhận channel ID cùng nội dung đã render từ lớp ứng dụng.

Ví dụ gửi văn bản đơn giản:

```java
public SendResult sendText(String channelId, String text) {
    ChatPostMessageResponse response = slack.methods(botToken)
        .chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
            .unfurlLinks(false)
            .unfurlMedia(false)
        );

    if (!response.isOk()) {
        return SendResult.failed(response.getError());
    }

    return SendResult.sent(response.getChannel(), response.getTs());
}
```

Tắt unfurl trong ví dụ giúp hạn chế Slack tự mở rộng preview liên kết khi message chỉ cần một URL tham chiếu. Nếu preview hữu ích cho người nhận, có thể bật lại theo chính sách của loại message.

Với Block Kit, renderer tạo danh sách `LayoutBlock` rồi adapter truyền vào request:

```java
public SendResult sendBlocks(
        String channelId,
        String fallbackText,
        List<LayoutBlock> blocks) {

    ChatPostMessageResponse response = slack.methods(botToken)
        .chatPostMessage(request -> request
            .channel(channelId)
            .text(fallbackText)
            .blocks(blocks)
            .unfurlLinks(false)
            .unfurlMedia(false)
        );

    if (!response.isOk()) {
        return SendResult.failed(response.getError());
    }

    return SendResult.sent(response.getChannel(), response.getTs());
}
```

Các kiểu `ChatPostMessageResponse`, `LayoutBlock` và cách cấu hình builder cần khớp phiên bản Slack SDK trong dự án. Ví dụ tập trung vào ranh giới trách nhiệm: renderer tạo blocks, router xác định channel, adapter gọi Slack và kiểm tra `ok`. Không để service nghiệp vụ tự ghép JSON hoặc quản lý token.

Khi response thành công, lưu channel và timestamp `ts` do Slack trả về. Timestamp này hữu ích khi cần truy vết message hoặc gửi cập nhật tiếp theo trong thread bằng `thread_ts`.

## 10. Xử lý response và lỗi khi gửi

Slack Web API có thể trả HTTP 200 nhưng trường `ok` trong JSON là `false`. Vì vậy, cần kiểm tra cả lỗi HTTP ở tầng transport và trạng thái API ở response. Một số lỗi thường gặp:

| Lỗi | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `channel_not_found` | Channel ID sai, channel không thuộc workspace của token hoặc bot không thể truy cập. | Kiểm tra mapping và workspace/installation. |
| `not_in_channel` | Bot chưa tham gia channel. | Mời bot vào channel và thử lại sau khi quyền được cập nhật. |
| `missing_scope` | Token thiếu scope cho phương thức gửi. | Kiểm tra OAuth grant, bổ sung scope tối thiểu và cấp quyền lại. |
| `invalid_auth` | Token sai, bị thu hồi hoặc nạp nhầm secret. | Xác minh credential và workspace identity. |
| `invalid_blocks` hoặc lỗi validation tương tự | Block Kit payload sai schema hoặc trường không hợp lệ. | Sửa renderer và kiểm tra payload trước khi gửi. |
| HTTP 429 | Rate limit. | Tôn trọng `Retry-After`, backoff và giới hạn retry. |

Lỗi cấu hình như channel sai, thiếu scope hoặc blocks không hợp lệ không nên retry liên tục. Lỗi tạm thời như timeout hoặc một số lỗi máy chủ có thể retry có backoff và jitter. Timeout có thể xảy ra sau khi Slack đã nhận message, vì vậy retry có nguy cơ tạo message trùng; lưu `eventId` và trạng thái delivery để hỗ trợ đối soát.

## 11. Kiểm thử nội dung và định tuyến

Nên kiểm thử renderer độc lập với Slack. Unit test có thể xác minh:

- Sự kiện `TASK_FAILED` tạo tiêu đề, severity, mã tác vụ và liên kết đúng.
- Fallback `text` chứa đủ thông tin cốt lõi khi message có blocks.
- Trường dữ liệu do người dùng nhập được render dưới dạng `plain_text` khi không cần định dạng.
- Nội dung dài được rút gọn theo quy tắc và không vượt giới hạn block.
- Mention chỉ xuất hiện khi được cho phép và dùng Slack user ID đã xác minh.
- Router chọn đúng channel ID theo tenant và `recipientKey`.
- Payload sai schema bị từ chối trước khi gọi Slack.

Integration test nên dùng workspace và channel thử nghiệm. Kiểm tra response `ok`, channel và timestamp `ts`; mô phỏng `missing_scope`, `not_in_channel`, `channel_not_found`, 429 và lỗi mạng bằng HTTP stub hoặc mock adapter. Không dùng channel production hoặc secret production trong test tự động.

## 12. Mẫu nội dung theo loại sự kiện

### 12.1. Cảnh báo vận hành

```text
[CRITICAL] payment-service không xử lý được giao dịch
Môi trường: production
Thời điểm: 2026-12-13 09:15 UTC
Ảnh hưởng: yêu cầu thanh toán mới đang bị trì hoãn
Correlation ID: corr-72ab19
Hành động: kiểm tra dashboard và runbook thanh toán
```

### 12.2. Kết quả tác vụ

```text
[SUCCESS] Tác vụ xuất báo cáo EXP-8241 đã hoàn tất
Đã xử lý: 10.000 bản ghi
Thất bại: 0 bản ghi
Thời lượng: 42 giây
Kết quả: mở trang chi tiết để tải báo cáo
```

### 12.3. Cập nhật nghiệp vụ

```text
[ACTION REQUIRED] Yêu cầu hỗ trợ CS-2048 sắp vượt SLA
Nhóm phụ trách: Customer Operations
Hạn xử lý: 2026-12-13 16:00 UTC
Hành động: mở hồ sơ và cập nhật người xử lý
```

Các mẫu trên minh họa cấu trúc nội dung. Giá trị thật cần lấy từ sự kiện đã được xác thực, tuân thủ phân quyền và chính sách dữ liệu của channel nhận.

## 13. Nguyên tắc cần ghi nhớ

`channel` xác định cuộc hội thoại, `text` cung cấp nội dung chính hoặc fallback, còn `blocks` định hình cách trình bày. Hãy chọn channel ID từ router đã kiểm tra workspace và quyền, viết `text` đủ rõ để hiểu độc lập, và chỉ dùng Block Kit khi bố cục có cấu trúc giúp người nhận hành động nhanh hơn.

Trong Java/Spring, chuẩn hóa sự kiện trước khi render, ưu tiên `plain_text` cho dữ liệu không cần định dạng, kiểm soát `mrkdwn` và mention, kiểm tra giới hạn payload, rồi gửi qua adapter dùng Slack SDK. Kiểm tra `ok` và lỗi response, lưu channel cùng `ts`, xử lý rate limit và retry có giới hạn. Một message tốt giúp người nhận biết điều gì xảy ra, mức độ ảnh hưởng, ai cần quan tâm và bước tiếp theo mà không làm channel trở thành luồng log ồn ào.
