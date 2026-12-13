# Fields, accessory và bố cục thông tin cô đọng

## 1. Vì sao cần bố cục message cô đọng?

Thông báo vận hành thường chứa nhiều dữ liệu: mức độ nghiêm trọng, môi trường, dịch vụ, mã tác vụ, trạng thái, thời điểm và liên kết xử lý. Nếu ghép tất cả thành một đoạn văn dài, người nhận phải đọc từng dòng mới tìm được thông tin quan trọng. Nếu tạo quá nhiều block, message lại chiếm nhiều diện tích và khiến channel khó theo dõi.

Block Kit cung cấp `section.fields` để trình bày các cặp thông tin ngắn trong một vùng gọn, cùng `section.accessory` để đặt một thành phần trực quan hoặc thao tác ở cạnh section. Kết hợp đúng hai khả năng này giúp message dễ quét, giữ hành động gần dữ liệu liên quan và giảm số block không cần thiết.

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring gửi cảnh báo vận hành, kết quả tác vụ và cập nhật nghiệp vụ qua Slack Web API hoặc Incoming Webhooks. Renderer nên chọn bố cục dựa trên hành động người nhận cần thực hiện, đồng thời cung cấp nội dung dự phòng dễ hiểu, kiểm soát dữ liệu nhạy cảm và kiểm tra payload trước khi gửi.

## 2. `section.fields` dùng để làm gì?

`fields` là danh sách các đối tượng văn bản nằm trong một section block. Slack thường hiển thị chúng thành các cột cạnh nhau, giúp người đọc so sánh nhanh những cặp nhãn và giá trị ngắn. Ví dụ, một cảnh báo có thể đặt `Mức độ` cạnh `Môi trường`, `Dịch vụ` cạnh `Mã tác vụ`, thay vì dành một dòng riêng cho từng trường.

Ví dụ:

```json
{
  "type": "section",
  "fields": [
    { "type": "mrkdwn", "text": "*Mức độ*\nERROR" },
    { "type": "mrkdwn", "text": "*Môi trường*\nproduction" },
    { "type": "mrkdwn", "text": "*Dịch vụ*\nreport-service" },
    { "type": "mrkdwn", "text": "*Mã tác vụ*\nEXP-8241" }
  ]
}
```

Mỗi phần tử trong `fields` là một text object, thường dùng `mrkdwn` để định dạng nhãn và giá trị. Có thể dùng `plain_text` nếu cần hiển thị nguyên văn và không muốn Slack phân tích cú pháp định dạng hoặc mention.

Fields phù hợp với dữ liệu có cấu trúc và ngắn, ví dụ:

- Nhãn và giá trị: `Mức độ / ERROR`, `Môi trường / production`.
- Số liệu: `Thành công / 8.200`, `Thất bại / 12`.
- Trạng thái: `Bắt đầu / 09:10 UTC`, `Kết thúc / 09:15 UTC`.
- Định danh: `Tenant / tenant-42`, `Correlation / corr-a18d2c` nếu người nhận được phép xem.

Không dùng fields để chứa nhiều đoạn giải thích dài, stack trace hoặc nội dung cần đọc liên tục. Với phần diễn giải, dùng `section.text` hoặc một section riêng.

## 3. Quy tắc và giới hạn của fields

Slack giới hạn số lượng và độ dài của fields. Một section block có thể chứa tối đa 10 field; mỗi text object trong `fields` có giới hạn tối đa 2.000 ký tự. Nội dung `section.text`, nếu có, có giới hạn tối đa 3.000 ký tự. Các giới hạn này cần được xác nhận theo tài liệu Block Kit hiện hành khi xây dựng renderer.

Các nguyên tắc thực tế:

- Giữ mỗi field ngắn, thường chỉ gồm nhãn và một giá trị.
- Đặt các field có quan hệ gần nhau cạnh nhau, ví dụ `Thành công` và `Thất bại`.
- Dùng cùng một thứ tự trường giữa các loại message tương tự để người nhận dễ quét.
- Không thêm field rỗng, `null` hoặc dữ liệu không giúp người nhận quyết định.
- Khi có nhiều hơn 10 trường, chọn trường quan trọng nhất và dẫn tới trang chi tiết để xem phần còn lại.
- Không dựa vào việc mọi Slack client luôn hiển thị cùng kích thước cột; bố cục có thể thay đổi theo không gian hiển thị.

Fields thường được bố trí theo hai cột, nhưng người đọc có thể thấy cách sắp xếp khác nhau tùy client và kích thước cửa sổ. Vì vậy, nội dung vẫn phải có nghĩa khi được đọc tuần tự. Đừng viết field thứ nhất là “Tên” và field thứ hai chỉ là “Giá trị” nếu người đọc không thể hiểu quan hệ khi layout chuyển sang một cột.

## 4. Chọn `mrkdwn` hay `plain_text` cho field

`mrkdwn` hữu ích khi field cần nhãn in đậm, xuống dòng hoặc định dạng Slack. Ví dụ:

```json
{
  "type": "mrkdwn",
  "text": "*Thời lượng*\n42 giây"
}
```

`plain_text` phù hợp khi dữ liệu cần hiển thị nguyên văn, chẳng hạn mã khách hàng, tên file, nội dung do người dùng nhập hoặc giá trị có thể chứa ký tự giống cú pháp Slack:

```json
{
  "type": "plain_text",
  "text": "Mã tham chiếu: EXP-8241"
}
```

Nếu dữ liệu không đáng tin cậy được ghép vào `mrkdwn`, cần escape ký tự đặc biệt trước khi tạo text object. Không để nội dung do người dùng nhập tự tạo mention, liên kết hoặc định dạng ngoài ý muốn. Chỉ chèn cú pháp mention do ứng dụng tạo từ Slack ID đã xác minh.

## 5. `section.accessory` là gì?

`accessory` là một thành phần bổ trợ được đặt cạnh nội dung của section. Nó giúp người nhận nhìn thấy một hình ảnh, mở liên kết hoặc thực hiện thao tác mà không cần tạo thêm block riêng. Một section có thể kết hợp `text` hoặc `fields` với một accessory phù hợp.

Một số loại accessory thường gặp:

| Loại | Mục đích | Lưu ý |
| --- | --- | --- |
| `image` | Hiển thị ảnh nhỏ bên cạnh section. | Cần URL ảnh truy cập được và `alt_text` mô tả nội dung. |
| `button` | Mở liên kết hoặc kích hoạt một hành động. | Button tương tác cần `action_id`; button URL mở đích đã cấu hình. |
| `static_select` và các select menu | Cho người nhận chọn một giá trị. | Cần cấu hình interactivity và xử lý action payload. |
| `datepicker` | Chọn ngày liên quan tới quy trình. | Cần interactivity để nhận giá trị người dùng chọn. |
| `overflow` | Hiển thị một menu hành động gọn. | Các lựa chọn cần có value và action phù hợp. |
| `radio_buttons` hoặc `checkboxes` | Chọn một hoặc nhiều lựa chọn. | Cần action handler và quy tắc xác thực phía server. |

Không phải mọi thành phần đều phù hợp với mọi loại thông báo. Chọn accessory theo hành động thật sự cần thiết; nếu người nhận chỉ cần đọc thông tin, một liên kết đơn giản trong nội dung có thể đủ.

## 6. Đặt button làm accessory

Một button ở cạnh section giúp người nhận mở trang chi tiết hoặc runbook ngay từ message. Với button có URL, Slack mở liên kết đã cấu hình. Ví dụ:

```json
{
  "type": "section",
  "text": {
    "type": "mrkdwn",
    "text": "*Tác vụ EXP-8241 thất bại*\nĐã xử lý 8.200 trên 10.000 bản ghi. Xem danh sách lỗi để quyết định bước tiếp theo."
  },
  "accessory": {
    "type": "button",
    "text": {
      "type": "plain_text",
      "text": "Xem chi tiết"
    },
    "url": "https://internal.example/tasks/EXP-8241",
    "action_id": "open_task_details"
  }
}
```

URL phải trỏ tới hệ thống đáng tin cậy và áp dụng xác thực, phân quyền ở trang đích. Không nhúng token hoặc dữ liệu bí mật vào query string của URL. Nếu liên kết chứa mã tenant hoặc mã tác vụ, server đích vẫn phải xác minh người truy cập có quyền xem dữ liệu đó.

Button có `url` mở trang đích; nếu button cần gửi lựa chọn về ứng dụng, hãy cấu hình tương tác Slack và xử lý action payload tương ứng. Không nên hiển thị button như một hành động đã hoàn tất: message chỉ cung cấp khả năng thao tác, còn trạng thái nghiệp vụ chỉ thay đổi sau khi backend xác thực và xử lý yêu cầu.

## 7. Accessory tương tác và vòng đời xử lý action

Một select menu, date picker, checkbox hoặc button không có URL có thể gửi action payload về ứng dụng khi người dùng tương tác. Để xử lý, Slack app cần bật Interactivity và cấu hình Request URL tới endpoint backend phù hợp.

Luồng xử lý cơ bản:

1. Người dùng chọn giá trị hoặc nhấn button trong message.
2. Slack gửi payload tương tác tới Request URL đã cấu hình.
3. Backend xác minh request theo cơ chế ký của Slack, kiểm tra timestamp và chữ ký trước khi tin cậy payload.
4. Backend xác thực người dùng, workspace, tenant và quyền đối với đối tượng nghiệp vụ.
5. Backend xử lý hành động, lưu kết quả và phản hồi Slack trong thời hạn yêu cầu.
6. Nếu cần, ứng dụng cập nhật message hoặc gửi kết quả vào thread để người nhận thấy trạng thái mới.

Action payload là dữ liệu đầu vào từ bên ngoài. Không tin `user.id`, `team.id`, `channel.id`, `value` hoặc `action_id` chỉ vì chúng xuất hiện trong payload; phải kiểm tra chúng với mapping và quyền nội bộ. Không thực hiện thao tác nhạy cảm chỉ dựa vào một button click mà không kiểm tra quyền nghiệp vụ.

Nếu ứng dụng chỉ dùng Block Kit để trình bày và các button đều mở URL, không cần bật Interactivity chỉ để hiển thị button liên kết. Chỉ cấu hình endpoint và xử lý callback khi thực sự có hành động cần backend nhận.

## 8. Kết hợp fields và accessory trong một cảnh báo

Fields cung cấp dữ liệu có cấu trúc, accessory cung cấp hành động gần dữ liệu đó. Ví dụ cảnh báo tác vụ có thể đặt severity, môi trường, service và mã tác vụ trong fields; phần text tóm tắt tác động; button mở trang chi tiết.

```json
{
  "channel": "C012ABCDEF",
  "text": "[ERROR] report-service thất bại khi xử lý tác vụ EXP-8241 trong production. Đã xử lý 8.200/10.000 bản ghi. Nhóm vận hành cần kiểm tra danh sách lỗi.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Tác vụ xuất báo cáo thất bại*\nĐã xử lý 8.200 trên 10.000 bản ghi. Cần kiểm tra danh sách lỗi trước khi chạy lại."
      },
      "fields": [
        { "type": "mrkdwn", "text": "*Mức độ*\nERROR" },
        { "type": "mrkdwn", "text": "*Môi trường*\nproduction" },
        { "type": "mrkdwn", "text": "*Dịch vụ*\nreport-service" },
        { "type": "mrkdwn", "text": "*Mã tác vụ*\nEXP-8241" }
      ],
      "accessory": {
        "type": "button",
        "text": {
          "type": "plain_text",
          "text": "Mở tác vụ"
        },
        "url": "https://internal.example/tasks/EXP-8241",
        "action_id": "open_export_task"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "mrkdwn",
          "text": "Event: evt-91d8f0 | Correlation: corr-a18d2c"
        }
      ]
    }
  ]
}
```

Message có fallback `text` độc lập với blocks. Người nhận có thể hiểu sự kiện ngay cả khi không nhìn thấy button hoặc bố cục fields. Button chỉ là liên kết mở trang tác vụ; quyền xem và hành động tiếp theo vẫn do hệ thống nội bộ kiểm tra.

## 9. Bố cục cho kết quả tác vụ và cập nhật nghiệp vụ

Không phải mọi thông báo đều cần cùng một bố cục. Hãy chọn fields theo câu hỏi người nhận cần trả lời.

| Loại thông báo | Fields gợi ý | Accessory phù hợp |
| --- | --- | --- |
| Cảnh báo vận hành | Severity, môi trường, dịch vụ, thời điểm hoặc correlation ID. | Button mở dashboard hoặc runbook. |
| Kết quả tác vụ | Mã tác vụ, trạng thái, số thành công, số lỗi, thời lượng. | Button mở trang chi tiết hoặc tải kết quả. |
| Cập nhật nghiệp vụ | Mã hồ sơ, trạng thái, người phụ trách, hạn xử lý. | Button mở hồ sơ; select chỉ khi cần chọn người phụ trách hoặc trạng thái. |
| Khôi phục sự cố | Dịch vụ, thời điểm khôi phục, thời lượng ảnh hưởng, trạng thái hiện tại. | Button mở trang sự cố hoặc dashboard. |

Với cập nhật nghiệp vụ, chỉ đặt select hoặc button hành động khi người nhận thực sự cần thực hiện bước tiếp theo. Nếu message chỉ thông báo rằng một hồ sơ đã được phê duyệt, không cần thêm select “Phê duyệt” một lần nữa. Điều khiển không còn phù hợp với trạng thái hiện tại sẽ gây nhầm lẫn và có thể khiến người dùng lặp lại hành động.

## 10. Thiết kế bố cục responsive và dễ tiếp cận

Slack hiển thị message trên desktop, trình duyệt và thiết bị di động. Chiều rộng có thể thay đổi, do đó renderer không nên dựa vào một số cột cố định hoặc giả định accessory luôn có cùng kích thước.

Một số hướng dẫn:

- Đặt thông tin quan trọng nhất trong phần text của section, không chỉ trong fields hoặc button.
- Nhóm các cặp fields có quan hệ; tránh tạo danh sách field dài khó quét.
- Dùng nhãn ngắn, rõ nghĩa và nhất quán giữa các message.
- Accessory nên có mục đích rõ ràng, ví dụ mở chi tiết hoặc chọn một giá trị cần xử lý.
- Với image accessory, cung cấp `alt_text` mô tả ý nghĩa của ảnh; không dùng ảnh chỉ để trang trí.
- Không dùng màu button làm tín hiệu duy nhất cho trạng thái hoặc mức độ nghiêm trọng; hãy ghi nhãn bằng chữ.
- Đảm bảo fallback `text` truyền đạt cùng thông tin quan trọng với bố cục trực quan.

Với message nhiều trường, hãy kiểm tra trên cả desktop và mobile trong workspace thử nghiệm. Nếu fields trở nên khó đọc trên màn hình hẹp, giảm số trường hoặc tách thành hai section có tiêu đề rõ ràng.

## 11. Tạo fields và accessory bằng Slack SDK cho Java

Slack SDK cho Java cung cấp builder cho section block, text object và block element. Ví dụ dưới đây minh họa cách tạo section có fields và một URL button accessory:

```java
List<LayoutBlock> blocks = List.of(
    SectionBlock.builder()
        .text(MarkdownTextObject.builder()
            .text("*Tác vụ xuất báo cáo thất bại*\n"
                + "Đã xử lý 8.200 trên 10.000 bản ghi.")
            .build())
        .fields(List.of(
            MarkdownTextObject.builder()
                .text("*Mức độ*\nERROR")
                .build(),
            MarkdownTextObject.builder()
                .text("*Môi trường*\nproduction")
                .build(),
            MarkdownTextObject.builder()
                .text("*Mã tác vụ*\nEXP-8241")
                .build(),
            MarkdownTextObject.builder()
                .text("*Thời lượng*\n42 giây")
                .build()
        ))
        .accessory(ButtonElement.builder()
            .text(PlainTextObject.builder()
                .text("Mở tác vụ")
                .build())
            .url("https://internal.example/tasks/EXP-8241")
            .actionId("open_export_task")
            .build())
        .build()
);

ChatPostMessageResponse response = slack.methods(botToken)
    .chatPostMessage(request -> request
        .channel(channelId)
        .text("Tác vụ xuất báo cáo EXP-8241 thất bại; cần kiểm tra kết quả.")
        .blocks(blocks)
    );

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Tên builder và kiểu dữ liệu có thể thay đổi theo phiên bản Slack SDK trong dự án. Đoạn mã thể hiện cấu trúc: tạo text object cho section, tạo danh sách fields, gắn accessory và gửi qua `chat.postMessage`. Cần kiểm tra import và API của phiên bản SDK đang dùng khi tích hợp.

Nếu accessory là thành phần tương tác không có URL, cần thêm `actionId` phù hợp và bật Interactivity ở Slack app. Backend phải xác minh chữ ký request, quyền người dùng và trạng thái nghiệp vụ trước khi xử lý action.

## 12. Kiểm tra payload và xử lý lỗi

Trước khi gửi, renderer nên xác thực các điều kiện sau:

- Mỗi section có nội dung `text` hoặc `fields` hợp lệ theo schema.
- `fields` không vượt quá số lượng và độ dài cho phép.
- Text object có `type` phù hợp (`mrkdwn` hoặc `plain_text`) và có nội dung.
- Accessory là loại element được hỗ trợ trong section và có các trường bắt buộc.
- URL button dùng URL hợp lệ, thuộc domain được phép và không chứa secret.
- Interactive element có `action_id` duy nhất trong phạm vi cần thiết và backend đã cấu hình nhận action.
- Message có fallback `text` dễ hiểu khi dùng blocks.

Các lỗi thường gặp:

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `invalid_blocks` | Section hoặc text object sai schema. | Kiểm tra JSON/SDK model và validate trước khi gửi. |
| Fields không hiển thị như dự kiến | Quá nhiều nội dung, field rỗng hoặc bố cục không phù hợp client. | Rút gọn nội dung, giảm field và kiểm tra trên nhiều thiết bị. |
| Button không mở đúng trang | URL sai, hết hiệu lực hoặc người nhận không có quyền. | Kiểm tra domain, route và quyền ở trang đích. |
| Select/button không gửi action | Interactivity chưa bật, thiếu action ID hoặc Request URL không hoạt động. | Kiểm tra cấu hình app và endpoint nhận callback. |
| Message bị từ chối | Token thiếu scope, bot không có quyền channel hoặc rate limit. | Phân loại lỗi xác thực, quyền và 429; retry chỉ với lỗi tạm thời. |

Không retry payload sai schema hoặc URL sai. Với HTTP 429, tôn trọng `Retry-After`; với lỗi mạng hoặc lỗi máy chủ tạm thời, dùng backoff và jitter có giới hạn. Timeout có thể xảy ra sau khi Slack đã nhận message, nên cần lưu `eventId` và trạng thái delivery để hỗ trợ phát hiện message trùng.

## 13. Kiểm thử bố cục fields và accessory

Unit test nên kiểm tra cấu trúc renderer mà không gọi Slack thật:

- Cảnh báo có đúng các field cần thiết và nhãn nhất quán.
- Giá trị dài được rút gọn hoặc chuyển sang trang chi tiết.
- Không có field rỗng, field vượt giới hạn hoặc block không hợp lệ.
- Accessory được chọn đúng loại theo mục đích của message.
- URL button trỏ tới domain cho phép và không chứa secret.
- Interactive element có action ID và được xử lý bởi endpoint phù hợp.
- Fallback `text` vẫn đủ thông tin khi không hiển thị blocks.
- Dữ liệu tenant hoặc khách hàng không được đưa vào destination không được phép.

Integration test nên dùng workspace/channel thử nghiệm để xác minh message hiển thị đúng trên Slack. Với accessory tương tác, kiểm thử cả payload callback, xác thực chữ ký, phân quyền và xử lý trạng thái. Không kiểm thử thao tác thay đổi dữ liệu nghiệp vụ trên hồ sơ production.

## 14. Checklist thiết kế message cô đọng

- [ ] Fields chỉ chứa dữ liệu ngắn, có cấu trúc và cần so sánh nhanh.
- [ ] Các cặp field được sắp xếp theo nhóm có ý nghĩa.
- [ ] Nội dung chính vẫn dễ hiểu khi fields được đọc tuần tự hoặc hiển thị trên mobile.
- [ ] Accessory có một mục đích rõ ràng và không lặp lại thông tin trong message.
- [ ] URL button mở trang đích có xác thực và phân quyền.
- [ ] Interactive element có `action_id`, Interactivity và backend handler phù hợp.
- [ ] Image accessory có `alt_text` mô tả nội dung.
- [ ] Fallback `text` truyền đạt đầy đủ sự kiện và hành động tiếp theo.
- [ ] Payload được kiểm tra giới hạn, schema và dữ liệu nhạy cảm trước khi gửi.
- [ ] Bố cục được kiểm tra trên desktop và thiết bị di động trong workspace thử nghiệm.

## 15. Nguyên tắc cần ghi nhớ

`section.fields` giúp trình bày các cặp dữ liệu ngắn theo bố cục cô đọng; `section.accessory` đặt hình ảnh hoặc thao tác liên quan cạnh nội dung section. Hãy dùng fields cho nhãn và giá trị, giữ số lượng trong giới hạn Block Kit, chọn `mrkdwn` hoặc `plain_text` theo mức độ tin cậy của dữ liệu và không dựa vào một bố cục cố định trên mọi thiết bị.

Accessory chỉ nên xuất hiện khi giúp người nhận làm bước tiếp theo. URL button mở trang đích; button hoặc select tương tác cần Interactivity, xác minh request và kiểm tra quyền ở backend. Trong Java/Spring, xây dựng fields và accessory trong renderer, kiểm tra payload trước khi gọi Slack SDK, lưu kết quả gửi và kiểm thử trên workspace riêng. Một message tốt trình bày đủ thông tin để quét nhanh, giữ hành động gần ngữ cảnh và không làm người nhận phải đọc quá nhiều block.
