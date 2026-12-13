# Phân biệt cơ chế gửi của ứng dụng với thiết lập thông báo, DND của người dùng Slack

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring gửi cảnh báo tới Slack bằng Incoming Webhooks hoặc Slack Web API. Một request được Slack chấp nhận chỉ chứng minh message đã được đăng vào conversation theo quyền của app. Điều đó **không đồng nghĩa** mọi thành viên sẽ nhận push notification, nghe âm báo hoặc đọc message ngay lập tức.

Slack tách việc đăng message khỏi quyết định thông báo cho từng người dùng. Ứng dụng kiểm soát nội dung, conversation đích, thread, mention và thời điểm gửi theo chính sách của hệ thống. Slack cùng thiết lập của người dùng quyết định cách thông báo được hiển thị trên desktop, mobile hoặc bị tạm dừng bởi Do Not Disturb (DND), lịch yên lặng, channel mute và các tùy chọn cá nhân khác.

Hiểu ranh giới này giúp thiết kế cảnh báo chính xác hơn: gửi đúng channel là một việc; bảo đảm một người chú ý tới cảnh báo là một yêu cầu khác, thường cần quy trình on-call hoặc paging riêng.

## Hai lớp độc lập: đăng message và thông báo cho người dùng

Có thể hình dung luồng như sau:

```text
Ứng dụng Java/Spring
        |
        | Incoming Webhook hoặc Web API
        v
Slack nhận và đăng message vào conversation
        |
        v
Slack áp dụng quy tắc thông báo cho từng thành viên
        |
        +--> Desktop notification (nếu được bật và đủ điều kiện)
        +--> Mobile push (nếu được bật và thiết bị cho phép)
        +--> Không phát thông báo ngay (DND, mute, preference...)
        +--> Message vẫn nằm trong channel/thread để xem sau
```

| Lớp | Ứng dụng kiểm soát được | Ứng dụng không thể bảo đảm |
| --- | --- | --- |
| Gửi message | Payload, channel ID, thread timestamp, blocks, nội dung mention và thời điểm gọi API | Người nhận đã đọc hoặc nhìn thấy message |
| Quyền truy cập | Token, OAuth scopes, installation và quyền gửi vào conversation | Người dùng có đang online hay thiết bị có kết nối hay không |
| Thông báo cá nhân | Có thể tạo mention đúng cú pháp hoặc gửi vào conversation phù hợp | Vượt qua DND, channel mute, thiết lập notification cá nhân hoặc cài đặt hệ điều hành |
| Kết quả API | Xác định Slack có chấp nhận thao tác gửi hay không | Xác nhận push đã đến thiết bị, âm báo đã phát hoặc người dùng đã phản hồi |

Vì vậy, trạng thái `SENT` trong hệ thống Java/Spring nên có nghĩa là Slack đã chấp nhận thao tác gửi theo response của API. Không đặt tên trạng thái như `USER_NOTIFIED`, `PUSH_DELIVERED` hoặc `READ` nếu ứng dụng không có tín hiệu đáng tin cậy chứng minh điều đó.

## Incoming Webhook và Web API quyết định nơi đăng message

Incoming Webhook được Slack gắn với một đích nhận đã cấu hình trong Slack app. Ứng dụng gửi payload `text` hoặc `blocks` tới webhook URL. Webhook phù hợp với cảnh báo một chiều tới channel cố định; URL phải được bảo vệ như secret.

Slack Web API dùng bot token và channel ID để chọn conversation ở runtime. `chat.postMessage` có thể gửi message mới hoặc reply trong thread bằng `thread_ts`. Cơ chế này phù hợp khi ứng dụng cần định tuyến theo tenant, severity, workspace hoặc thread.

Hai cách gửi đều chỉ tạo message. Không có tham số chung trong Incoming Webhooks hay `chat.postMessage` cho phép ứng dụng buộc Slack phát push notification bất kể thiết lập cá nhân của người nhận. Việc gọi API thành công cũng không phải bằng chứng một thiết bị đã nhận notification.

Ví dụ payload Web API đăng message vào channel:

```json
{
  "channel": "C0123456789",
  "text": "Cảnh báo: payment-api đang có tỷ lệ lỗi cao."
}
```

Nếu Slack trả response thành công, ứng dụng có thể ghi nhận message đã được chấp nhận và lưu `ts` trả về. Không suy ra rằng tất cả thành viên channel đều đã được thông báo.

## Mention có thể tạo thông báo, nhưng không vượt qua DND

Trong Slack `mrkdwn`, mention một người dùng bằng user ID:

```text
<@U0123456789> vui lòng kiểm tra cảnh báo payment-api.
```

Có thể dùng mention rộng hơn như `<!here>` hoặc `<!channel>` khi thật sự cần thông báo tới nhóm người trong channel. `<!everyone>` có phạm vi rộng trong conversation phù hợp. Các cú pháp này có thể kích hoạt hành vi notification theo quy tắc Slack và preference của người dùng; chúng không phải lệnh bắt buộc mọi thiết bị phải phát âm báo.

| Cách viết | Ý nghĩa | Cân nhắc khi dùng |
| --- | --- | --- |
| `<@USER_ID>` | Mention một người dùng | Chỉ mention người đang chịu trách nhiệm hoặc cần hành động |
| `<!here>` | Mention những thành viên đang hoạt động trong channel theo định nghĩa Slack | Có thể tạo nhiễu cho cả nhóm; không dùng cho mọi sự kiện |
| `<!channel>` | Mention thành viên channel | Dành cho thông báo thật sự cần cả channel chú ý |
| `<!everyone>` | Mention rộng trong conversation hỗ trợ cú pháp này | Chỉ dùng khi có lý do vận hành rõ ràng |

Notification thực tế vẫn chịu ảnh hưởng từ DND, lịch yên lặng, mute, cấu hình mention và thiết bị. Nếu người dùng tắt hoặc tạm dừng thông báo, app không thể yêu cầu Slack bỏ qua lựa chọn đó. Cũng không nên tự chèn mention từ dữ liệu không tin cậy: lấy user ID từ Slack hoặc directory đã xác thực, rồi tạo cú pháp mention ở tầng ứng dụng.

## DND và thiết lập notification do người dùng quản lý

Do Not Disturb là cơ chế Slack cho phép người dùng tạm dừng notification. Người dùng có thể bật DND thủ công, đặt lịch DND hoặc dùng chế độ snooze trong một khoảng thời gian. Khi DND có hiệu lực, message vẫn có thể được đăng vào channel hoặc DM, nhưng Slack trì hoãn hoặc không phát notification theo hành vi của client và thiết lập liên quan.

Ngoài DND, người dùng còn có thể tùy chỉnh:

- Mức thông báo chung, âm thanh và cách hiển thị trên desktop/mobile.
- Channel nào được thông báo, channel nào bị mute.
- Cách xử lý mention và từ khóa tùy chỉnh.
- Có nhận notification khi có reply trong thread hay không.
- Lịch thông báo, thiết bị đang hoạt động và quyền notification của hệ điều hành.

Workspace admin có thể quản lý một số chính sách hoặc thiết lập mặc định theo gói và cấu hình tổ chức. Tuy nhiên, ứng dụng gửi cảnh báo không nên giả định mình có quyền thay đổi tùy chọn cá nhân của từng thành viên.

App nên tôn trọng DND và notification preferences. Không cố đổi DND, tắt mute, tạo mention rộng hoặc gửi lặp liên tục với mục đích ép người dùng chú ý. Nếu một cảnh báo thực sự khẩn cấp cần xác nhận, hãy dùng quy trình escalation/on-call được tổ chức phê duyệt.

## Message trong thread không đồng nghĩa với notification cho mọi người

Khi gửi reply, ứng dụng truyền `thread_ts` là timestamp của message gốc. Reply được gom vào thread và thường ít làm channel chính bị dày message hơn. Tuy nhiên, việc một thành viên có nhận notification cho reply hay không phụ thuộc họ có tham gia/follow thread, được mention và thiết lập notification cá nhân.

`reply_broadcast` có thể làm reply trong thread được hiển thị thêm ở channel chính. Điều này giúp thành viên channel nhìn thấy cập nhật trong luồng channel, nhưng không nên xem nó là cơ chế bảo đảm push notification tới mọi người. Dùng broadcast chỉ khi cập nhật có giá trị với cả channel; nếu chỉ là tiến độ kỹ thuật, giữ reply trong thread thường ít gây nhiễu hơn.

Ví dụ gửi reply bằng Slack Java SDK:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .threadTs(rootTs)
    .text("Đã xác nhận nguyên nhân và đang triển khai bản vá."));

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Ở đây, API xác nhận reply đã được đăng vào thread. Ứng dụng không biết chắc thành viên nào đã nhận push hoặc đã đọc reply. Nếu cần thông báo một người cụ thể, chỉ thêm mention đã xác thực khi có lý do nghiệp vụ.

## DM và ephemeral message cũng có giới hạn riêng

Ứng dụng có thể mở DM bằng API conversation phù hợp rồi gửi message tới conversation ID. DM là một nơi nhận message, không phải bảo đảm người dùng đang online hoặc nhận push ngay lập tức. DND và notification preferences vẫn có thể ảnh hưởng cách Slack thông báo về DM.

`chat.postEphemeral` gửi nội dung chỉ hiển thị cho một người trong một channel và không tạo message bền vững như message thông thường. Ephemeral hữu ích cho phản hồi ngữ cảnh hoặc hướng dẫn thao tác, nhưng không nên dùng làm kênh duy nhất cho cảnh báo quan trọng cần lưu lịch sử. Cũng không nên giả định ephemeral sẽ vượt qua DND hoặc luôn tạo push notification.

Chọn nơi gửi theo mục đích:

| Nhu cầu | Cách gửi phù hợp | Giới hạn cần nhớ |
| --- | --- | --- |
| Cảnh báo chung cho nhóm vận hành | Channel có route và thành viên phụ trách rõ ràng | Không phải mọi thành viên đều nhận push |
| Cập nhật theo một sự cố | Thread của message gốc | Notification reply phụ thuộc follow/mention/preferences |
| Yêu cầu một người xử lý | DM hoặc mention người dùng đã xác thực | DND và thiết lập cá nhân vẫn có hiệu lực |
| Phản hồi tạm thời theo thao tác trong channel | Ephemeral message | Không thay thế message lưu lịch sử hoặc hệ thống paging |
| Sự cố nghiêm trọng cần xác nhận | Slack channel/DM kết hợp hệ thống on-call đã phê duyệt | Cần theo dõi acknowledgement và escalation ngoài kết quả post message |

## Thiết kế cảnh báo để giảm nhiễu và vẫn rõ trách nhiệm

Không dùng mention rộng cho mọi event. Một chính sách thông báo nên xác định severity, người nhận, mục đích và mức độ khẩn cấp:

| Mức | Cách trình bày/gửi gợi ý | Chính sách mention |
| --- | --- | --- |
| Informational | Gửi channel tổng hợp hoặc digest | Không mention |
| Warning | Gửi channel nhóm phụ trách, có context và link runbook | Thường không mention rộng; mention cá nhân nếu cần hành động cụ thể |
| Critical | Gửi channel on-call đã cấu hình, nội dung nêu tác động và bước xử lý | Mention người/on-call group theo chính sách; kích hoạt paging nếu cần acknowledgement chắc chắn |
| Recovery | Reply trong thread sự cố hoặc cập nhật message trạng thái | Tránh mention lại cả nhóm nếu không cần đánh thức thêm người |

Một cảnh báo hữu ích thường trả lời được: chuyện gì xảy ra, dịch vụ/môi trường nào bị ảnh hưởng, mức độ nghiêm trọng, thời điểm, người/nhóm chịu trách nhiệm và bước tiếp theo. Dùng Block Kit để làm nổi bật trạng thái và runbook; đừng dùng emoji hoặc màu sắc làm tín hiệu duy nhất.

Có thể áp dụng deduplication, cooldown, grouping và digest ở tầng ứng dụng trước khi gọi Slack. Điều này giảm số message và mention, trong khi DND vẫn do người dùng kiểm soát. Quiet hours của ứng dụng (nếu có) là chính sách gửi riêng; không nên nhầm nó với DND cá nhân của Slack.

## Khi cần đảm bảo người trực nhận và xác nhận cảnh báo

Slack là một kênh cộng tác, không phải bằng chứng duy nhất rằng người trực đã được đánh thức. Với cảnh báo critical, quy trình đáng tin cậy hơn gồm:

1. Gửi message vào channel on-call đã được xác minh.
2. Tạo incident/page trong hệ thống on-call được tổ chức sử dụng.
3. Chờ acknowledgement từ người chịu trách nhiệm trong thời hạn quy định.
4. Nếu không có acknowledgement, escalation theo lịch trực và chính sách đã phê duyệt.
5. Đồng bộ trạng thái xử lý về Slack thread để nhóm có ngữ cảnh chung.

Trong mô hình này, Slack message là phần thông tin cộng tác; trạng thái acknowledgement đến từ hệ thống on-call hoặc thao tác xác nhận được thiết kế rõ ràng. Không đánh dấu incident đã được tiếp nhận chỉ vì `chat.postMessage` trả `ok: true`.

Nếu tổ chức chỉ dùng Slack cho on-call, cần thiết kế quy trình xác nhận tường minh, kiểm thử trên thiết bị và workspace thật, đồng thời xác định người chịu trách nhiệm khi người dùng bật DND hoặc tắt push. Không có tham số gửi message nào bảo đảm vượt qua mọi thiết lập này.

## Ví dụ thiết kế message có mention có chủ đích

Ví dụ sau tạo mention từ user ID đã được xác minh và nội dung động đã được escape trước khi ghép `mrkdwn`:

```java
String trustedMention = "<@" + validatedOnCallUserId + ">";
String safeService = SlackMrkdwnEscaper.escape(serviceName);
String safeSummary = SlackMrkdwnEscaper.escape(summary);

String text = trustedMention
    + " cần kiểm tra cảnh báo *" + safeService + "*\n"
    + safeSummary
    + "\nRunbook: " + trustedRunbookUrl;

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(onCallChannelId)
    .text(text));

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Đây là ví dụ về cách tạo message, không phải cơ chế đảm bảo push. `validatedOnCallUserId`, `onCallChannelId` và `trustedRunbookUrl` phải đến từ cấu hình/directory đã xác thực. Không lấy cú pháp mention hoặc URL trực tiếp từ dữ liệu không tin cậy. Nếu người dùng đang bật DND, Slack vẫn có thể trì hoãn notification.

## Kiểm thử nội dung và hành vi notification

Nên tách kiểm thử API delivery khỏi kiểm thử notification behavior:

| Kịch bản | Điều ứng dụng có thể xác minh | Điều không nên kết luận |
| --- | --- | --- |
| `chat.postMessage` trả `ok: true` | Message được Slack chấp nhận | Mọi thành viên channel đã nhận push |
| Message chứa `<@USER_ID>` hợp lệ | Payload có mention đúng user ID | Người dùng chắc chắn nghe âm báo |
| User đang bật DND | Message vẫn có thể xuất hiện trong conversation | App có thể buộc Slack bỏ qua DND |
| Channel bị mute | API vẫn có thể đăng message nếu quyền hợp lệ | Thành viên sẽ được thông báo như channel không mute |
| Reply trong thread | Reply gắn đúng `thread_ts` | Tất cả thành viên channel đều nhận notification |
| `reply_broadcast` được bật | Reply được hiển thị thêm ở channel theo hành vi Slack | Broadcast bảo đảm push tới mọi người |
| `chat.postEphemeral` thành công | Nội dung ephemeral được gửi cho user trong channel | Nội dung được lưu như message thường hoặc vượt DND |
| On-call system ghi nhận acknowledgement | Có tín hiệu xác nhận theo quy trình on-call | Chỉ riêng response Slack chứng minh người trực đã tiếp nhận |

Unit test kiểm tra route, nội dung mention, thread timestamp, mức severity và quy tắc chống spam. Integration test xác nhận message xuất hiện trong đúng channel/thread của workspace thử nghiệm. Kiểm thử DND, mute và push nên được thực hiện thủ công trong workspace test với tài khoản/thiết bị được kiểm soát; không dùng kết quả API send làm đại diện cho trạng thái notification trên thiết bị.

## Nguyên tắc triển khai

- Xem `ok: true` là Slack đã chấp nhận message, không phải người dùng đã nhận hoặc đọc notification.
- Tách cấu hình gửi của app khỏi DND, mute và notification preferences của từng thành viên.
- Dùng mention trực tiếp hoặc mention rộng có chủ đích; không lạm dụng `<!here>`, `<!channel>` hay `<!everyone>`.
- Không tìm cách thay đổi hoặc vượt qua DND và lựa chọn notification cá nhân.
- Dùng thread để giữ cập nhật theo sự cố; chỉ broadcast reply khi cả channel cần thấy nội dung.
- DM và ephemeral message vẫn chịu các giới hạn notification; ephemeral không thay thế lịch sử bền vững.
- Áp dụng deduplication, grouping, cooldown và digest để giảm nhiễu.
- Với cảnh báo cần acknowledgement chắc chắn, tích hợp hệ thống on-call/paging và escalation riêng.
- Đo lường delivery API, acknowledgement và resolution thành các tín hiệu riêng biệt.

Phân biệt cơ chế gửi của ứng dụng với thiết lập notification và DND của người dùng giúp hệ thống Java/Spring đặt đúng kỳ vọng. Ứng dụng chịu trách nhiệm gửi nội dung tới đúng conversation và chọn mention phù hợp; Slack cùng người dùng quyết định notification được hiển thị như thế nào. Khi cần bảo đảm có người tiếp nhận cảnh báo, hãy xây dựng acknowledgement và escalation rõ ràng thay vì xem một response gửi thành công là bằng chứng người trực đã được đánh thức.
