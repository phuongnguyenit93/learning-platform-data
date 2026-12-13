# Phân biệt Slack chấp nhận thông điệp với người nhận đã đọc hoặc xử lý

Trong hệ thống `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring có thể gửi cảnh báo qua Incoming Webhooks, Slack Web API hoặc Slack SDK, đồng thời dùng Block Kit để trình bày nội dung và tạo nút tương tác. Khi Slack trả về kết quả gửi thành công, điều đó chỉ xác nhận một bước kỹ thuật trong luồng thông báo. Nó không chứng minh một người cụ thể đã nhìn thấy, đọc, hiểu hoặc xử lý cảnh báo.

Phân biệt rõ các kết quả này giúp ứng dụng báo cáo trạng thái trung thực, tránh đóng nhầm sự cố và biết khi nào cần nhắc người nhận.

## 1. Ba mức kết quả cần phân biệt

Một thông báo có thể đi qua ba mức độc lập:

| Mức | Ý nghĩa | Bằng chứng phù hợp | Điều chưa thể kết luận |
| --- | --- | --- | --- |
| Slack chấp nhận | Slack nhận và chấp nhận yêu cầu đăng thông điệp vào cuộc hội thoại đích | Phản hồi thành công từ Incoming Webhook hoặc Web API | Người nhận đã thấy thông báo hoặc thiết bị đã hiển thị thông báo đẩy |
| Người nhận xác nhận | Một người thực hiện hành động xác nhận mà ứng dụng đã định nghĩa | Nút Block Kit, phản hồi trong thread hoặc quy trình xác nhận có định danh người dùng | Công việc đã được giải quyết |
| Công việc hoàn tất | Người phụ trách hoàn thành hành động nghiệp vụ | Trạng thái hoàn tất từ hệ thống xử lý hoặc xác nhận hoàn thành có kiểm soát | Mọi người liên quan đều đã đọc thông báo |

Ví dụ: dịch vụ phát hiện lỗi thanh toán và đăng cảnh báo vào `#payment-alerts`. Slack trả về thành công nghĩa là thông điệp đã được Slack chấp nhận để đăng vào channel. Một kỹ sư có thể chưa mở Slack, đang tắt thông báo hoặc không thuộc channel đó. Khi kỹ sư nhấn **Đã nhận**, ứng dụng mới có bằng chứng về việc xác nhận. Khi sự cố được khắc phục và người phụ trách đánh dấu **Hoàn tất**, ứng dụng mới có bằng chứng về kết quả xử lý.

## 2. Phản hồi gửi thành công chứng minh điều gì?

### Incoming Webhooks

Ứng dụng gửi HTTP POST tới webhook URL đã cấu hình. Khi Slack trả về HTTP `200 OK` với nội dung `ok`, yêu cầu webhook đã được chấp nhận. Phản hồi này không chứa biên nhận đọc của từng thành viên, cũng không xác nhận thiết bị của họ đã nhận thông báo đẩy.

Incoming Webhook thường gắn với một channel đã cấu hình. Vì vậy, cần kiểm tra cấu hình webhook và channel đích khi khởi tạo tích hợp; không nên diễn giải phản hồi `ok` thành “mọi người trong nhóm đã nhận được cảnh báo”.

### Slack Web API

Với `chat.postMessage`, phản hồi thành công thường có `ok: true` cùng thông tin như `channel` và `ts` (timestamp định danh thông điệp). Đây là bằng chứng hữu ích để lưu lại thông điệp đã được đăng vào cuộc hội thoại nào và dùng `ts` khi cần liên kết phản hồi trong thread.

`ok: true` không phải trạng thái đọc. `channel` xác định nơi đăng và `ts` xác định thông điệp; không trường nào trong số đó cho biết thành viên nào đã mở hoặc xử lý nội dung.

### Slack SDK và Block Kit

Slack SDK cung cấp lớp Java để gọi Web API hoặc gửi webhook. SDK giúp ứng dụng làm việc với request và response thuận tiện hơn, nhưng ý nghĩa của phản hồi vẫn theo API nền: thành công ở tầng gửi không phải xác nhận của con người.

Block Kit cũng không tự tạo ra biên nhận đọc. Một message có nút **Đã nhận** chỉ là thông điệp có khả năng tương tác. Chỉ khi Slack gửi sự kiện tương tác sau thao tác của người dùng và backend xác thực, ghi nhận thao tác đó thì ứng dụng mới có bằng chứng xác nhận.

## 3. Thiết kế trạng thái thông báo tách biệt

Không nên dùng một cờ `sent = true` để đại diện cho cả việc gửi, đọc và xử lý. Hãy đặt tên trạng thái theo đúng bằng chứng mà hệ thống đang nắm giữ. Ví dụ:

| Trạng thái | Thời điểm chuyển trạng thái | Ý nghĩa |
| --- | --- | --- |
| `PENDING` | Sự kiện nghiệp vụ được ghi nhận | Đang chờ gửi |
| `SENDING` | Worker bắt đầu gửi | Yêu cầu đang được thực hiện |
| `SLACK_ACCEPTED` | Nhận phản hồi thành công có thẩm quyền từ Slack | Slack đã chấp nhận đăng thông điệp |
| `ACKNOWLEDGED` | Backend nhận và xác thực hành động xác nhận | Một người dùng đã chủ động xác nhận |
| `RESOLVED` | Quy trình nghiệp vụ xác nhận hoàn tất | Công việc đã được xử lý xong |
| `RETRY_WAIT` | Slack trả về giới hạn tốc độ hoặc lỗi tạm thời có thể thử lại | Đang chờ thời điểm thử lại |
| `FAILED` | Nhận lỗi từ chối rõ ràng hoặc lỗi cấu hình không thể tự phục hồi | Lần gửi không thành công |
| `UNKNOWN` | Kết nối bị ngắt hoặc hết thời gian chờ khiến ứng dụng không biết Slack đã xử lý request hay chưa | Kết quả gửi chưa xác định |

`SLACK_ACCEPTED`, `ACKNOWLEDGED` và `RESOLVED` là ba trạng thái khác nhau. Không tự động chuyển `SLACK_ACCEPTED` thành `ACKNOWLEDGED` chỉ vì API trả về thành công. Cũng không chuyển `ACKNOWLEDGED` thành `RESOLVED` nếu quy trình chưa xác nhận công việc hoàn tất.

Ứng dụng có thể lưu các trường như `eventId`, `channelId`, `messageTs`, `status`, `acceptedAt`, `acknowledgedBy`, `acknowledgedAt` và `resolvedAt`. Với Incoming Webhooks, phản hồi không cung cấp `messageTs` như Web API; nếu cần truy vết, hãy lưu mã sự kiện nội bộ và đưa mã tham chiếu phù hợp vào nội dung thông báo.

## 4. Thu thập xác nhận bằng Block Kit

Nếu nghiệp vụ cần biết ai đã nhận cảnh báo, hãy tạo một hành động xác nhận tường minh. Ví dụ, Block Kit có thể hiển thị hai nút:

- **Đã nhận**: người dùng xác nhận đã tiếp nhận cảnh báo.
- **Hoàn tất**: người phụ trách xác nhận đã xử lý xong công việc.

Mỗi nút nên có `action_id` riêng và giá trị liên kết tới mã sự kiện nội bộ. Khi người dùng nhấn nút, Slack gửi payload tương tác tới endpoint của ứng dụng. Backend cần:

1. Xác minh chữ ký request bằng Slack signing secret và kiểm tra timestamp để loại request giả mạo hoặc phát lại.
2. Đọc `action_id`, người dùng, channel và thông tin message trong payload; đối chiếu mã sự kiện với bản ghi thông báo.
3. Ghi nhận người xác nhận và thời điểm xác nhận vào cơ sở dữ liệu. Đặt ràng buộc chống ghi nhận trùng để thao tác lặp không tạo nhiều lần xác nhận.
4. Phản hồi ACK cho Slack trong giới hạn thời gian tương tác (thông thường là 3 giây), sau đó thực hiện các xử lý nghiệp vụ lâu hơn ở nền.

Một nút **Đã nhận** chứng minh người dùng đã chủ động bấm nút; nó không chứng minh người đó đã đọc kỹ hoặc hiểu toàn bộ nội dung. Nếu cần xác nhận mức độ xử lý, hãy định nghĩa bước nghiệp vụ riêng, chẳng hạn **Đang xử lý**, **Cần hỗ trợ** và **Hoàn tất**, cùng quyền thực hiện và điều kiện chuyển trạng thái tương ứng.

Một cách khác là yêu cầu người phụ trách trả lời trong thread của cảnh báo. Khi đăng thông điệp bằng Web API, lưu `channel` và `ts`; khi tạo phản hồi, dùng `thread_ts` để liên kết đúng cuộc hội thoại. Backend cần xác định rõ loại phản hồi nào được xem là xác nhận. Một reaction hoặc câu trả lời bất kỳ không nên tự động được coi là hoàn tất sự cố.

## 5. Xử lý timeout, lỗi và gửi lại

Phản hồi thành công rõ ràng cho phép cập nhật `SLACK_ACCEPTED`. Các tình huống không có phản hồi cần được xử lý cẩn thận:

- **HTTP 429**: Slack đang giới hạn tốc độ. Đọc `Retry-After`, đưa thông báo vào `RETRY_WAIT` và thử lại sau khoảng thời gian được yêu cầu. Không gửi lặp liên tục.
- **Lỗi xác thực, thiếu quyền hoặc channel không hợp lệ**: ghi lỗi cụ thể vào `FAILED`, sửa token, scope hoặc cấu hình đích rồi mới gửi lại.
- **Timeout hoặc mất kết nối sau khi request có thể đã được gửi**: kết quả có thể là `UNKNOWN`. Slack có thể đã đăng thông điệp nhưng phản hồi không về tới ứng dụng. Thử lại ngay có nguy cơ tạo thông báo trùng.
- **Lỗi tạm thời từ dịch vụ**: áp dụng retry có giới hạn, backoff và jitter. Với kết quả không xác định, cần chính sách riêng để kiểm tra hoặc chấp nhận khả năng trùng trước khi gửi lại.

Một mẫu xử lý trong tầng dịch vụ Java có thể diễn đạt như sau (tên phương thức là minh họa theo lớp repository của ứng dụng):

```java
try {
    var response = slackClient.postMessage(request);

    if (response.isOk()) {
        notificationRepository.markSlackAccepted(
            eventId,
            response.getChannel(),
            response.getTs()
        );
    } else {
        notificationRepository.markRejected(eventId, response.getError());
    }
} catch (SocketTimeoutException ex) {
    // Không đủ bằng chứng để khẳng định Slack đã đăng hay chưa.
    notificationRepository.markUnknown(eventId, ex.getMessage());
}
```

Đây là ví dụ cho Web API; kiểu response thực tế phụ thuộc phiên bản Slack SDK đang dùng. Với Incoming Webhooks, hãy kiểm tra mã HTTP và body phản hồi theo hợp đồng webhook. Không đánh dấu `SLACK_ACCEPTED` ngay khi ứng dụng chỉ mới đưa sự kiện vào hàng đợi hoặc bắt đầu gọi HTTP.

Để giảm thông báo trùng, hãy dùng transactional outbox hoặc cơ chế lưu sự kiện bền vững, gắn một `eventId` ổn định cho mỗi sự kiện nghiệp vụ và lưu lịch sử từng lần gửi. Dùng mã này để đối chiếu log, nội dung cảnh báo và hành động xác nhận. Việc gửi lại sau `UNKNOWN` cần dựa trên chính sách nghiệp vụ: có thể chấp nhận một cảnh báo trùng có mã tham chiếu rõ ràng, hoặc chuyển sang bước kiểm tra thủ công. Không giả định Incoming Webhooks tự cung cấp khóa idempotency cho ứng dụng.

## 6. Kiểm thử theo từng loại bằng chứng

Kiểm thử cần xác nhận ứng dụng chuyển trạng thái dựa trên đúng tín hiệu:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Incoming Webhook trả `200 OK` và `ok` | Ghi nhận Slack chấp nhận; chưa có xác nhận người dùng |
| `chat.postMessage` trả `ok: true` | Lưu channel và `ts`; trạng thái là `SLACK_ACCEPTED` |
| Chưa có ai bấm nút hoặc trả lời thread | Không chuyển sang `ACKNOWLEDGED` |
| Người dùng hợp lệ bấm **Đã nhận** | Ghi người dùng và thời điểm; chuyển sang `ACKNOWLEDGED` |
| Người dùng bấm **Hoàn tất** theo đúng quyền và điều kiện | Chuyển sang `RESOLVED` |
| Slack trả HTTP 429 | Tôn trọng `Retry-After`; chuyển sang `RETRY_WAIT` |
| Request hết thời gian chờ sau khi có thể đã tới Slack | Chuyển `UNKNOWN`; không báo chắc chắn là đã gửi hoặc thất bại |
| Cùng một payload tương tác được gửi lại | Không tạo bản ghi xác nhận trùng |

Trong vận hành, theo dõi riêng số lượng Slack chấp nhận, số thông báo `UNKNOWN`, tỷ lệ người dùng chủ động xác nhận và thời gian từ lúc xác nhận đến khi hoàn tất. Những chỉ số này trả lời các câu hỏi khác nhau. Không gọi tỷ lệ Slack chấp nhận là tỷ lệ đã đọc; nếu không có tín hiệu xác nhận tường minh thì trạng thái đọc vẫn chưa biết.

## 7. Nguyên tắc áp dụng

- Dùng `SLACK_ACCEPTED` cho phản hồi thành công từ Slack và lưu bằng chứng như channel, timestamp hoặc mã tham chiếu.
- Dùng `ACKNOWLEDGED` khi backend nhận được hành động xác nhận hợp lệ từ người dùng.
- Dùng `RESOLVED` khi hệ thống nghiệp vụ xác nhận công việc đã hoàn tất.
- Giữ trạng thái `UNKNOWN` khi kết quả gửi không thể xác định; xử lý retry theo chính sách có xét tới khả năng gửi trùng.
- Thiết kế cảnh báo quan trọng với người phụ trách, thời hạn xác nhận và quy tắc nhắc lại rõ ràng. Việc đăng thành công vào Slack không thay thế quy trình tiếp nhận và xử lý sự cố.

Khi tách biệt được phản hồi của Slack, xác nhận của con người và kết quả nghiệp vụ, ứng dụng Java/Spring có thể báo cáo đúng những gì đã xảy ra, định tuyến cảnh báo tới đúng channel hoặc thread và nhắc đúng người khi chưa có xác nhận cần thiết.
