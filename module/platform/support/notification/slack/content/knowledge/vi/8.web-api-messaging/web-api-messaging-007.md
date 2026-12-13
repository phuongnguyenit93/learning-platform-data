# unfurl_links, unfurl_media và kiểm soát xem trước liên kết

Khi ứng dụng Java/Spring gửi thông điệp bằng Slack Web API, một URL trong nội dung có thể được Slack hiển thị kèm phần xem trước (link unfurl). Phần xem trước giúp người đọc nhận biết trang đích, tiêu đề hoặc nội dung đa phương tiện mà không cần mở liên kết. Tuy nhiên, quá nhiều preview có thể làm channel dài và khó theo dõi; một số URL còn chứa thông tin không nên được đưa vào quá trình tạo preview.

Hai tham số `unfurl_links` và `unfurl_media` của `chat.postMessage` cho phép ứng dụng điều khiển hai nhóm preview khác nhau. Chọn giá trị theo mục đích thông báo, đồng thời giữ URL có thể nhấp để người nhận vẫn mở được tài liệu cần thiết.

## 1. Link unfurl là gì?

Khi Slack nhận thông điệp có URL, Slack có thể tạo phần xem trước bên dưới nội dung. Tùy loại liên kết và khả năng truy cập, preview có thể hiển thị tên trang, mô tả, hình ảnh hoặc thông tin media. Ví dụ, thông điệp chứa liên kết tới một bài viết có thể xuất hiện thêm thẻ xem trước; liên kết tới video hoặc hình ảnh có thể tạo phần hiển thị media.

Phần xem trước khác với chính URL trong thông điệp:

- URL hoặc liên kết định dạng Slack là nội dung để người dùng nhấp mở trang đích.
- Unfurl là phần nội dung bổ sung do Slack tạo từ liên kết.
- Tắt unfurl chỉ kiểm soát preview; không có nghĩa là xóa URL hoặc cấm người dùng mở trang.

Với cảnh báo vận hành, thông điệp thường chỉ cần tên dịch vụ, mức độ nghiêm trọng, mô tả ngắn và liên kết tới dashboard/runbook. Nếu preview không mang thêm giá trị, có thể tắt để giữ thông báo gọn. Với thông điệp giới thiệu một bài viết hoặc tài liệu mà tiêu đề và ảnh đại diện hữu ích, có thể bật preview phù hợp.

## 2. Phân biệt `unfurl_links` và `unfurl_media`

Hai tham số điều khiển hai dạng nội dung khác nhau trong request `chat.postMessage`:

| Tham số | Phạm vi | Cách dùng |
| --- | --- | --- |
| `unfurl_links` | Unfurl các liên kết chủ yếu là nội dung văn bản, chẳng hạn trang tài liệu hoặc bài viết | Đặt `true` khi muốn Slack tạo preview cho liên kết dạng trang; đặt `false` khi muốn giữ message gọn |
| `unfurl_media` | Unfurl nội dung đa phương tiện, chẳng hạn liên kết tới media | Đặt `false` để tắt preview media; bật khi nội dung media thực sự hữu ích cho người đọc |

Không nên xem hai tham số là một công tắc chung. Ví dụ, một thông báo có thể bật preview của trang runbook nhưng tắt preview media để không làm channel xuất hiện các khung hình lớn. Ngược lại, một thông điệp chia sẻ video có thể cần preview media trong khi các liên kết văn bản khác không cần preview.

Khi muốn kiểm soát rõ hành vi, hãy truyền giá trị boolean tường minh cho cả hai tham số. Đừng dựa vào mặc định của client hoặc giả định cấu hình workspace giống nhau ở mọi môi trường.

## 3. Chọn cấu hình theo mục đích thông báo

Một số cấu hình thường dùng:

| Mục đích | `unfurl_links` | `unfurl_media` | Lý do |
| --- | --- | --- | --- |
| Cảnh báo production có liên kết dashboard/runbook | `false` | `false` | Giữ message ngắn; người nhận vẫn có thể nhấp URL |
| Chia sẻ bài viết hoặc tài liệu cần xem trước tiêu đề | `true` | `false` | Hiển thị preview dạng trang, hạn chế preview media |
| Chia sẻ video hoặc media cần xem ngay trong Slack | `false` | `true` | Cho phép preview media, không bật unfurl cho các liên kết văn bản khác |
| Thông điệp có nhiều URL và cần hiển thị preview | `true` | `true` | Cho phép cả hai nhóm preview khi phù hợp |

Đây là lựa chọn theo mục tiêu nội dung, không phải quy tắc cứng. Slack vẫn có thể không tạo preview nếu URL không hỗ trợ, không truy cập được, bị giới hạn bởi workspace hoặc không có metadata phù hợp. Việc bật tham số là cho phép unfurl, không bảo đảm mọi URL đều có thẻ xem trước.

Với channel cảnh báo, nên bắt đầu từ cấu hình tắt preview rồi chỉ bật cho loại thông điệp có giá trị rõ ràng. Điều này giúp người trực tập trung vào sự kiện, thay vì phải cuộn qua nhiều ảnh hoặc thẻ liên kết.

## 4. Cấu hình bằng Slack Java SDK

Ví dụ dưới đây gửi cảnh báo với URL có thể nhấp nhưng không tạo preview liên kết hoặc media:

```java
String text = "Cảnh báo: payment-api đang có tỷ lệ lỗi cao. "
    + "Runbook: <https://docs.example.com/runbooks/payment|Mở runbook>";

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(text)
    .unfurlLinks(false)
    .unfurlMedia(false)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}

notificationRepository.markSlackAccepted(
    eventId,
    response.getChannel(),
    response.getTs()
);
```

Các phương thức builder `.unfurlLinks(Boolean)` và `.unfurlMedia(Boolean)` là cách biểu diễn các trường Web API trong Slack Java SDK. Tên lớp hoặc builder cụ thể phụ thuộc phiên bản SDK; hãy dùng phiên bản đã khai báo trong dự án. `channelId` phải là channel mà bot có quyền truy cập.

Nếu muốn hiển thị preview cho liên kết văn bản nhưng tắt media, có thể đặt:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Bài hướng dẫn mới: https://engineering.example.com/slack-alerting")
    .unfurlLinks(true)
    .unfurlMedia(false)
);
```

Các giá trị được truyền dưới dạng boolean, không phải chuỗi `"true"` hoặc `"false"`. Việc Slack tạo preview còn phụ thuộc URL và chính sách hiển thị của Slack.

## 5. Sử dụng cùng Block Kit và định dạng liên kết

Block Kit giúp bố trí nội dung thông báo thành section, context, fields, button và các thành phần tương tác. Một message có thể đặt URL trong phần `text` hoặc trong nội dung `mrkdwn` của block. Dù vậy, không nên dựa vào preview để truyền tải thông tin thiết yếu: nội dung chính của block cần đủ rõ ngay cả khi Slack không hiển thị unfurl.

Ví dụ định dạng liên kết Slack trong `mrkdwn`:

```text
<https://status.example.com/services/payment|Xem trạng thái payment-api>
```

Định dạng này hiển thị nhãn thân thiện và vẫn giữ đích URL. Khi tắt unfurl, nhãn liên kết vẫn có thể nhấp mở trang. Với Block Kit, hành vi preview có thể phụ thuộc loại block và cách Slack hiển thị nội dung; hãy kiểm thử trong workspace thực tế nếu preview là một phần quan trọng của trải nghiệm.

Một mẫu bố cục cảnh báo có thể đặt mô tả và liên kết trong section, đồng thời thêm button mở dashboard:

```java
List<LayoutBlock> blocks = List.of(
    SectionBlock.builder()
        .text(MarkdownTextObject.builder()
            .text("*:warning: payment-api có tỷ lệ lỗi cao*\n"
                + "Môi trường: `prod`\n"
                + "Runbook: <https://docs.example.com/runbooks/payment|Mở runbook>")
            .build())
        .build(),
    ActionsBlock.builder()
        .elements(List.of(
            ButtonElement.builder()
                .text(PlainTextObject.builder().text("Mở dashboard").build())
                .url("https://monitoring.example.com/d/payment-api")
                .actionId("open_payment_dashboard")
                .build()
        ))
        .build()
);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .blocks(blocks)
    .text("Cảnh báo payment-api ở production")
    .unfurlLinks(false)
    .unfurlMedia(false)
);
```

Trong ví dụ, `text` là nội dung dự phòng và hỗ trợ thông báo/hiển thị ở những ngữ cảnh không dùng đầy đủ blocks. Nút có URL là một hành động mở trang riêng; nó không cần dựa vào link unfurl. Cần xác minh tên builder và kiểu block theo phiên bản Slack SDK đang sử dụng.

## 6. Kiểm soát preview theo từng loại sự kiện

Không nên đặt một lựa chọn unfurl cố định trong mọi luồng gửi. Có thể đưa chính sách vào cấu hình ứng dụng theo loại thông điệp:

```yaml
slack:
  messaging:
    unfurl:
      operational-alerts:
        links: false
        media: false
      release-announcements:
        links: true
        media: false
      media-sharing:
        links: false
        media: true
```

Service tạo request dựa trên loại thông báo đã xác định:

```java
record UnfurlPolicy(boolean links, boolean media) {}

ChatPostMessageResponse sendMessage(
    String channelId,
    String text,
    UnfurlPolicy policy
) throws SlackApiException, IOException {
    return methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text)
        .unfurlLinks(policy.links())
        .unfurlMedia(policy.media())
    );
}
```

Trong Spring, có thể bind cấu hình này bằng `@ConfigurationProperties`, sau đó inject policy vào service gửi. Nên giới hạn các lựa chọn bằng enum hoặc cấu hình đã review, thay vì cho phép dữ liệu sự kiện tùy ý bật preview. Nếu thay đổi chính sách trong runtime, lưu phiên bản cấu hình cùng log để có thể giải thích vì sao một thông điệp có hoặc không có preview.

## 7. Lưu ý bảo mật và quyền riêng tư

Unfurl có thể khiến Slack hoặc hệ thống xử lý liên kết truy cập URL để lấy metadata. Vì vậy, cần cân nhắc dữ liệu có trong URL và khả năng truy cập của trang đích:

- Không đặt access token, API key, mật khẩu, mã xác thực hoặc dữ liệu cá nhân trong query string của URL được gửi vào Slack.
- Tránh tạo URL chứa chữ ký hoặc token dùng một lần nếu preview có thể tiêu thụ URL trước khi người dùng nhấp.
- Với dashboard nội bộ, dùng URL yêu cầu đăng nhập và kiểm tra quyền ở hệ thống đích; không coi việc người dùng nhìn thấy link trong Slack là bằng chứng họ được phép xem dữ liệu.
- Nếu nội dung nhạy cảm, tắt cả `unfurl_links` và `unfurl_media`, chỉ gửi liên kết an toàn đã được kiểm tra.
- Không đưa dữ liệu nhạy cảm vào tiêu đề hoặc mô tả metadata của trang vì phần đó có thể xuất hiện trong preview.

Tắt unfurl không thay thế kiểm soát truy cập của trang đích. Người dùng vẫn có thể nhấp URL; do đó, endpoint phải tự xác thực và phân quyền. Đồng thời, không dùng URL bí mật như cơ chế duy nhất để bảo vệ tài liệu.

## 8. Các yếu tố có thể ảnh hưởng việc hiển thị preview

Ngay cả khi tham số bật unfurl, Slack có thể không hiển thị preview trong một số tình huống:

- Trang đích không truy cập được từ hạ tầng lấy metadata hoặc yêu cầu xác thực mà hệ thống preview không có.
- Trang không cung cấp metadata phù hợp, hoặc loại nội dung không được Slack hỗ trợ để unfurl.
- Workspace hoặc người dùng đã thay đổi thiết lập hiển thị liên kết.
- Nội dung được gửi trong một loại block hoặc attachment có cách hiển thị riêng.
- URL bị chuyển hướng, hết hạn hoặc trả lỗi khi Slack lấy metadata.

Vì thế, nội dung văn bản chính phải tự giải thích sự kiện và mục đích của liên kết. Preview chỉ là phần bổ sung về mặt hiển thị; không dùng nó làm nguồn dữ liệu nghiệp vụ hoặc điều kiện xác nhận thông báo đã được đọc.

## 9. Kiểm thử `unfurl_links` và `unfurl_media`

Kiểm thử request và giao diện hiển thị trong workspace thử nghiệm. Bộ kiểm thử nên bao gồm:

| Tình huống | Cấu hình | Điều cần xác nhận |
| --- | --- | --- |
| Cảnh báo có liên kết runbook | `false`, `false` | URL vẫn hiển thị và nhấp mở được; không yêu cầu preview |
| Bài viết có metadata trang | `true`, `false` | Slack có thể tạo preview văn bản nếu URL hỗ trợ |
| Liên kết media | `false`, `true` | Preview media được phép khi Slack hỗ trợ nội dung |
| Không có URL trong message | Bất kỳ | Không phát sinh preview |
| Nhiều URL trong một message | Các tổ hợp boolean | Preview không làm nội dung chính bị che khuất hoặc gây nhiễu |
| URL yêu cầu đăng nhập | `true`, `true` | Không giả định Slack truy cập được; kiểm tra không lộ metadata nhạy cảm |
| Nội dung Block Kit có link | Các tổ hợp boolean | Xác minh cách hiển thị trong client Slack đang dùng |
| Thông điệp trong thread | Các tổ hợp boolean | Preview của message không làm thay đổi định tuyến thread hoặc trạng thái gửi |

Trong kiểm thử đơn vị, xác nhận request builder nhận đúng hai boolean theo policy. Trong kiểm thử tích hợp, gửi các URL đại diện tới channel thử nghiệm và quan sát kết quả trên Slack desktop/mobile. Không kiểm thử bằng URL có credential thật hoặc dữ liệu production nhạy cảm.

## 10. Nguyên tắc áp dụng

- Hiểu `unfurl_links` là điều khiển preview của liên kết dạng văn bản và `unfurl_media` là điều khiển preview media.
- Truyền boolean tường minh trong `chat.postMessage` để chính sách hiển thị nhất quán.
- Với cảnh báo vận hành, thường tắt cả hai để giữ channel gọn; chỉ bật preview khi nó giúp người đọc hiểu nội dung.
- Giữ URL hoặc liên kết định dạng Slack trong message để người nhận vẫn mở được trang khi preview bị tắt.
- Dùng Block Kit để trình bày thông tin thiết yếu; không phụ thuộc preview để giải thích cảnh báo.
- Không đưa bí mật vào URL và luôn bảo vệ trang đích bằng xác thực, phân quyền.
- Kiểm thử từng tổ hợp tham số với URL và loại block thực tế của ứng dụng.

Khi kiểm soát riêng `unfurl_links` và `unfurl_media`, ứng dụng Java/Spring có thể cân bằng giữa khả năng xem trước nội dung và độ gọn của channel. Người nhận vẫn có đường dẫn để mở dashboard hoặc runbook, trong khi thông báo không bị chiếm chỗ bởi những preview không cần thiết.
