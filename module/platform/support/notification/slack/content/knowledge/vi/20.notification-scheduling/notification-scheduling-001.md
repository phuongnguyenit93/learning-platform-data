# Phân biệt scheduler của ứng dụng với `chat.scheduleMessage`

## 1. Hai nơi có thể chịu trách nhiệm về thời điểm gửi

Một hệ thống thông báo có thể cần gửi message ngay, gửi vào một thời điểm cụ thể hoặc lặp lại theo lịch. Ví dụ: nhắc nhóm vận hành trước giờ bảo trì, gửi báo cáo lúc đầu ngày, thông báo khi một yêu cầu sắp hết hạn hoặc gửi kết quả tác vụ sau khi hoàn tất. Có hai cách phổ biến để trì hoãn việc gửi tới Slack:

- **Scheduler của ứng dụng:** ứng dụng Java/Spring lưu lịch và tự quyết định khi nào chạy công việc. Khi tới hạn, worker gọi Slack Web API hoặc Incoming Webhook để gửi message.
- **Slack `chat.scheduleMessage`:** ứng dụng gửi trước một yêu cầu đặt lịch qua Slack Web API. Slack lưu lịch và chịu trách nhiệm đăng message vào thời điểm đã chỉ định.

Hai cách này không chỉ khác nhau ở nơi chạy timer. Chúng khác nhau về quyền kiểm soát dữ liệu, điều kiện nghiệp vụ, tính bền vững, khả năng retry, khả năng hủy và cách theo dõi kết quả. Chọn đúng nơi sở hữu lịch giúp tránh gửi nhầm thông báo cũ, mất lịch khi ứng dụng khởi động lại hoặc tạo lịch trùng.

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring dùng Incoming Webhooks, Slack Web API, Slack SDK và Block Kit để truyền thông báo tới đúng channel hoặc người nhận. Scheduler là phần quyết định thời điểm; sender/adapter vẫn chịu trách nhiệm định tuyến, bảo vệ credential, xử lý rate limit và ghi nhận kết quả gửi.

## 2. Scheduler của ứng dụng hoạt động như thế nào?

Scheduler ứng dụng giữ lịch ở phía hệ thống của doanh nghiệp. Khi một lịch tới hạn, scheduler đánh thức worker hoặc phát một job vào queue. Worker tải dữ liệu nghiệp vụ mới nhất, kiểm tra điều kiện gửi và gọi transport phù hợp.

Ví dụ một báo cáo gửi mỗi sáng:

1. Quản trị viên tạo lịch `DAILY_REPORT` với múi giờ và giờ gửi.
2. Ứng dụng lưu lịch trong database.
3. Scheduler tìm các lần chạy tới hạn và tạo notification job.
4. Worker xác minh tenant, recipient và trạng thái báo cáo.
5. Renderer tạo nội dung từ dữ liệu hiện tại.
6. Slack adapter gửi qua `chat.postMessage` hoặc Incoming Webhook.
7. Delivery tracker lưu kết quả, retry hoặc lỗi.

Với Spring, `@Scheduled` có thể dùng để kích hoạt poller hoặc công việc định kỳ:

```java
@Component
public class NotificationSchedulePoller {
    private final DueNotificationService dueNotifications;

    public NotificationSchedulePoller(DueNotificationService dueNotifications) {
        this.dueNotifications = dueNotifications;
    }

    @Scheduled(fixedDelayString = "PT10S")
    public void dispatchDueSchedules() {
        dueNotifications.claimAndDispatchDue();
    }
}
```

Đây là ví dụ poller, không phải một hệ thống lưu lịch hoàn chỉnh. `@Scheduled` chỉ kích hoạt phương thức trong tiến trình đang chạy; nó không tự lưu các lần chạy bị bỏ lỡ, không cung cấp distributed lock và không bảo đảm job tồn tại sau khi process dừng. Ứng dụng production cần lưu lịch bền vững, claim job nguyên tử và có quy tắc phục hồi sau restart.

## 3. `chat.scheduleMessage` hoạt động như thế nào?

`chat.scheduleMessage` là Slack Web API method dùng để yêu cầu Slack đăng một message vào một thời điểm trong tương lai. Ứng dụng cung cấp channel đích, thời điểm `post_at` và nội dung message. Khi Slack chấp nhận yêu cầu, Slack trả về thông tin lịch, trong đó có `scheduled_message_id`.

Ví dụ request JSON:

```json
{
  "channel": "C012ABCDEF",
  "post_at": 1797152400,
  "text": "Nhắc lịch: đợt bảo trì bắt đầu sau 15 phút.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Nhắc lịch bảo trì*\nĐợt bảo trì dự kiến bắt đầu sau 15 phút."
      }
    }
  ]
}
```

Channel ID và timestamp trong ví dụ là dữ liệu minh họa. `post_at` là Unix timestamp tính bằng giây, không phải milliseconds. Ứng dụng phải chuyển thời gian đã chọn sang `Instant` rồi dùng `toEpochMilli() / 1000` hoặc `getEpochSecond()` để tạo giá trị phù hợp.

Khi Slack xác nhận đặt lịch, ứng dụng không cần giữ một worker chạy liên tục tới giờ gửi. Slack sở hữu việc chờ và đăng message. Tuy nhiên, ứng dụng vẫn nên lưu lịch nội bộ cùng `scheduled_message_id`, notification ID, tenant, workspace, channel, thời gian dự kiến và trạng thái để có thể quản lý, hủy và đối soát.

`chat.scheduleMessage` là Web API method; Incoming Webhooks không có trường đặt lịch tương đương. Nếu muốn dùng webhook, ứng dụng phải chờ tới thời điểm cần gửi rồi POST payload tới webhook URL.

## 4. Gửi lịch bằng Slack SDK cho Java

Với Slack Java SDK, có thể gọi phương thức bất đồng bộ hoặc đồng bộ. Ví dụ đồng bộ:

```java
long postAt = scheduledAt.getEpochSecond();

ChatScheduleMessageResponse response = slack.methods(botToken)
    .chatScheduleMessage(request -> request
        .channel(channelId)
        .postAt(postAt)
        .text("Nhắc lịch: đợt bảo trì bắt đầu sau 15 phút.")
    );

if (!response.isOk()) {
    throw new SlackSchedulingException(response.getError());
}

String scheduledMessageId = response.getScheduledMessageId();
```

Tên response và builder cần khớp phiên bản Slack SDK đang dùng. Trong triển khai thật, kiểm tra `ok`, lưu `scheduled_message_id`, channel và thời điểm Slack chấp nhận. Không xem việc tạo lịch thành công là bằng chứng message đã được đăng; đó mới là xác nhận Slack đã nhận yêu cầu đặt lịch.

Nếu dùng `AsyncMethodsClient`, xử lý `CompletableFuture` và lưu kết quả sau khi future hoàn tất. Rate limit vẫn áp dụng cho method đặt lịch. Khi nhận HTTP 429, tôn trọng `Retry-After`; không tạo thêm lịch mới trong khi chưa xác định request trước đã được Slack chấp nhận hay chưa.

## 5. So sánh trách nhiệm giữa hai cách

| Tiêu chí | Scheduler của ứng dụng | Slack `chat.scheduleMessage` |
| --- | --- | --- |
| Ai giữ timer? | Ứng dụng, scheduler hoặc queue. | Slack. |
| Ai quyết định gửi khi tới hạn? | Worker ứng dụng kiểm tra điều kiện rồi gửi. | Slack đăng message đã được chấp nhận trước đó. |
| Nội dung được tạo khi nào? | Có thể tạo trước hoặc render tại thời điểm dispatch. | Nội dung được gửi khi tạo lịch; muốn thay đổi cần cập nhật/hủy và tạo lịch khác theo khả năng API. |
| Điều kiện nghiệp vụ động | Dễ kiểm tra ngay trước khi gửi. | Slack không biết điều kiện trong database của ứng dụng. |
| Lịch lặp lại | Có thể hỗ trợ cron, calendar và recurrence. | Method đặt một lần gửi; ứng dụng phải tạo các lần lịch riêng nếu cần lặp. |
| Đổi người nhận/channel | Ứng dụng có thể định tuyến lại theo chính sách trước dispatch. | Lịch đã tạo gắn với channel đã chọn; cần hủy và tạo lịch mới nếu đổi đích. |
| Hủy lịch | Đánh dấu hủy trong database/queue và ngăn worker dispatch. | Dùng Slack API hủy scheduled message nếu lịch còn có thể hủy. |
| Hoạt động khi ứng dụng offline | Phụ thuộc scheduler và hạ tầng queue của ứng dụng. | Slack vẫn giữ lịch đã chấp nhận. |
| Retry và audit | Ứng dụng kiểm soát đầy đủ theo delivery state. | Ứng dụng quản lý việc tạo/hủy lịch; Slack quản lý thời điểm đăng. |
| Transport | Có thể dùng Web API hoặc Incoming Webhook. | Slack Web API. |

Không có cách nào tốt hơn trong mọi trường hợp. Nếu nội dung phải phản ánh dữ liệu và điều kiện mới nhất tại giờ gửi, scheduler ứng dụng thường phù hợp hơn. Nếu message đã hoàn chỉnh, chỉ cần đăng đúng một lần vào giờ cố định và muốn Slack tự giữ lịch, `chat.scheduleMessage` có thể đơn giản hơn.

## 6. Chọn scheduler ứng dụng khi lịch gắn với nghiệp vụ

Scheduler ứng dụng phù hợp khi quyết định gửi phụ thuộc dữ liệu mà chỉ hệ thống của bạn mới biết:

- Gửi nhắc việc nếu ticket vẫn ở trạng thái `OPEN` trước hạn SLA.
- Gửi báo cáo với số liệu được tính tại thời điểm gửi.
- Chỉ gửi nếu tác vụ chưa bị hủy hoặc chưa hoàn tất.
- Chọn người nhận theo ca trực hiện tại, tenant hoặc phân công mới nhất.
- Lặp lại theo lịch làm việc, ngày nghỉ, múi giờ hoặc quy tắc lịch nội bộ.
- Gửi qua nhiều kênh như Slack, email và webhook đối tác.
- Cần audit từng lần chạy, retry theo policy riêng hoặc xử lý kết quả chưa xác định.

Ví dụ, một ticket được lên lịch nhắc sau 30 phút nếu chưa có người tiếp nhận. Khi tới hạn, worker phải đọc trạng thái ticket hiện tại. Nếu ticket đã được nhận, bỏ qua thông báo. Nếu vẫn chưa có người xử lý, worker tạo nội dung mới và gửi tới nhóm phụ trách hiện tại.

Nếu tạo `chat.scheduleMessage` ngay khi ticket mở, Slack sẽ gửi nội dung đã đặt lịch dù ticket đã được nhận sau đó, trừ khi ứng dụng kịp hủy lịch. Với điều kiện động như vậy, để ứng dụng giữ quyền quyết định ở thời điểm dispatch thường rõ ràng hơn.

## 7. Chọn `chat.scheduleMessage` khi nội dung đã cố định

Slack scheduling phù hợp khi:

- Message là thông báo một lần với nội dung đã xác định.
- Channel đích đã biết và không phụ thuộc trạng thái nghiệp vụ tương lai.
- Muốn Slack giữ lịch ngay cả khi ứng dụng tạm offline.
- Không cần tính lại nội dung hoặc chọn recipient tại thời điểm gửi.
- Muốn người quản trị có thể quản lý scheduled message trong Slack theo khả năng của workspace.

Ví dụ: ứng dụng đã tạo xong thông báo “Buổi đào tạo bắt đầu lúc 14:00” và cần đăng vào channel `training-announcements` trước giờ bắt đầu. Nếu lịch và nội dung không thay đổi theo dữ liệu động, có thể tạo scheduled message một lần.

Hãy xác minh giới hạn thời gian đặt lịch, rate limit và các điều kiện của `chat.scheduleMessage` trong tài liệu Slack hiện hành. Không giả định method cho phép đặt lịch vô thời hạn hoặc chấp nhận mọi loại message/block. Cũng không dựa vào burst hoặc quota chưa được Slack cam kết.

## 8. Lịch một lần và lịch lặp lại

`chat.scheduleMessage` đặt một message cho một thời điểm cụ thể. Nó không thay thế một bộ recurrence tổng quát như cron. Nếu cần gửi mỗi ngày, mỗi tuần hoặc vào ngày làm việc cuối tháng, ứng dụng phải tạo từng lần gửi.

Với scheduler ứng dụng, lưu quy tắc lặp và tính lần chạy kế tiếp sau mỗi lần xử lý. Ví dụ:

```text
scheduleId: daily-ops-summary
timezone: Asia/Ho_Chi_Minh
rule: mỗi ngày lúc 08:30
nextRunAt: 2026-12-14T01:30:00Z
```

Nếu muốn kết hợp với Slack scheduling, ứng dụng có thể duy trì recurrence và chỉ tạo lịch Slack cho từng lần kế tiếp trong một khoảng thời gian ngắn. Cách này vẫn cần cập nhật/hủy các lịch Slack đã tạo khi quy tắc lặp thay đổi.

Với recurrence theo múi giờ, xử lý rõ giờ mùa hè (DST) nếu vùng thời gian có áp dụng. Một thời điểm địa phương có thể không tồn tại hoặc xuất hiện hai lần khi đồng hồ đổi. Lưu timezone IANA như `Asia/Ho_Chi_Minh` cùng quy tắc lịch; lưu từng lần chạy đã tính thành `Instant` UTC để worker xử lý chính xác.

## 9. Nội dung tĩnh và nội dung động

Đây là một trong những tiêu chí quan trọng nhất khi chọn cách lập lịch.

**Nội dung tĩnh:** đã biết đầy đủ tại thời điểm tạo lịch, ví dụ thông báo bảo trì đã được phê duyệt với thời gian, channel và hướng dẫn cố định. Có thể gửi lịch trực tiếp tới Slack.

**Nội dung động:** cần dữ liệu mới nhất tại giờ gửi, ví dụ số lượng ticket chưa xử lý, trạng thái incident, danh sách người trực hoặc kết quả báo cáo. Nên để application scheduler chạy đúng giờ, tải dữ liệu và render message ngay trước khi gửi.

Nếu dùng Slack scheduling cho nội dung động, ứng dụng phải cập nhật hoặc hủy lịch khi dữ liệu thay đổi. Nếu không có quy trình đồng bộ này, Slack có thể đăng một snapshot đã lỗi thời.

Không đưa dữ liệu nhạy cảm dài hạn vào một lịch Slack nếu người nhận hoặc quyền channel có thể thay đổi trước giờ gửi. Kiểm tra lại tenant, workspace, destination và phân loại dữ liệu ngay trước khi dispatch là một lợi thế của scheduler ứng dụng.

## 10. Hủy và thay đổi lịch

### 10.1. Hủy lịch ở phía ứng dụng

Với scheduler ứng dụng, việc hủy là cập nhật trạng thái lịch hoặc job trong database. Worker chỉ được claim các bản ghi còn hiệu lực. Cần dùng cập nhật có điều kiện để tránh worker đã claim gửi message trong lúc người dùng vừa hủy.

Một số trạng thái có thể dùng:

```text
SCHEDULED -> CLAIMED -> DISPATCHED -> SENT
     |          |
     v          v
  CANCELLED   CANCEL_REQUESTED
```

Nếu job đã `CLAIMED`, cancellation cần được kiểm tra lại ngay trước khi gọi Slack. Nếu request đã được gửi, không thể bảo đảm thu hồi message bằng cách chỉ đổi trạng thái job.

### 10.2. Hủy lịch do Slack giữ

Với `chat.scheduleMessage`, lưu `scheduled_message_id` Slack trả về. Có thể dùng `chat.deleteScheduledMessage` để hủy một scheduled message còn tồn tại. Tham số thường gồm channel và scheduled message ID.

Ví dụ SDK:

```java
ChatDeleteScheduledMessageResponse response = slack.methods(botToken)
    .chatDeleteScheduledMessage(request -> request
        .channel(channelId)
        .scheduledMessageId(scheduledMessageId)
    );

if (!response.isOk()) {
    throw new SlackSchedulingException(response.getError());
}
```

Tên response/builder cần khớp phiên bản SDK. Hủy lịch phải được kiểm tra kết quả; không đánh dấu `CANCELLED` chỉ vì đã gọi API. Nếu thời điểm gửi đã tới và Slack đã đăng message, thao tác xóa scheduled message có thể không còn phù hợp. Khi đó cần xử lý message đã gửi theo quy trình riêng nếu nghiệp vụ cho phép.

## 11. Theo dõi scheduled message trong Slack

Slack cung cấp `chat.scheduledMessages.list` để liệt kê scheduled messages trong channel theo quyền và phạm vi API hỗ trợ. Có thể dùng nó để đối soát danh sách lịch do app tạo hoặc kiểm tra trạng thái khi database và Slack không đồng bộ.

Ứng dụng nên lưu tối thiểu:

| Trường | Ý nghĩa |
| --- | --- |
| `notificationId` | ID thông báo ổn định ở application. |
| `tenantId` và `installationId` | Ngữ cảnh sở hữu lịch. |
| `teamId` và `channelId` | Workspace và channel đích. |
| `scheduledMessageId` | ID lịch do Slack trả về. |
| `postAt` | Thời điểm Slack dự kiến đăng, Unix seconds hoặc `Instant` nội bộ. |
| `state` | `SCHEDULED`, `CANCELLED`, `POSTED`, `UNKNOWN`... |
| `payloadHash` | Dấu vết nội dung đã lên lịch, không lưu secret. |
| `createdAt`, `updatedAt` | Thời điểm tạo và cập nhật bản ghi. |

`scheduled_message_id` không phải timestamp `ts` của message đã đăng. Khi Slack thực sự đăng message, message sẽ có timestamp riêng. Nếu cần cập nhật message sau khi đăng, ứng dụng cần lấy/lưu `ts` thông qua response/event/history phù hợp; không dùng `scheduled_message_id` làm `ts` cho `chat.update`.

## 12. Lập lịch tới thread và các yêu cầu đặc biệt

Không nên giả định mọi tính năng của `chat.postMessage` đều có thể dùng y nguyên với `chat.scheduleMessage`. Nếu muốn đăng vào thread, hãy kiểm tra tài liệu method và phiên bản SDK hiện hành để xác nhận hỗ trợ `thread_ts` và các điều kiện liên quan.

Nếu luồng scheduling hiện tại không hỗ trợ đúng kiểu reply cần thiết, dùng scheduler ứng dụng: tới thời điểm gửi, worker gọi `chat.postMessage` với `channel` và `thread_ts` đã xác minh. Cách này cũng phù hợp khi cần kiểm tra thread còn hợp lệ, trạng thái incident còn mở hoặc người nhận vẫn đúng.

Khi lập lịch cho một thread, lưu riêng channel ID và timestamp gốc. Không nhầm timestamp của reply với timestamp gốc của thread. Nếu thread bị xóa hoặc channel không còn truy cập được trước giờ gửi, worker cần phân loại lỗi và không tự chuyển message sang channel khác.

## 13. Dùng Incoming Webhooks với scheduler ứng dụng

Incoming Webhooks không cung cấp API để đăng một message vào thời điểm tương lai. Nếu hệ thống dùng webhook, scheduler ứng dụng phải giữ job và gọi HTTP POST tới webhook URL khi đến hạn.

Luồng điển hình:

1. Lưu lịch cùng tenant, webhook destination reference và thời gian UTC.
2. Khi tới hạn, worker claim job và kiểm tra lịch chưa bị hủy.
3. Đọc nội dung nghiệp vụ mới nhất nếu message có dữ liệu động.
4. Lấy webhook URL từ secret manager.
5. POST payload và kiểm tra HTTP status/response body theo hợp đồng Incoming Webhooks.
6. Lưu delivery result; phân loại 429, lỗi xác thực/cấu hình và timeout chưa xác định.

Webhook URL là secret và gắn với channel cụ thể. Không lưu URL dạng rõ trong bản ghi lịch hoặc log; chỉ lưu `credentialRef`. Nếu nhiều lịch dùng cùng channel, chúng vẫn phải chia sẻ channel pacing và rate limit coordinator.

## 14. Xử lý rate limit, retry và kết quả chưa xác định

Tạo scheduled message cũng là một lần gọi Web API và chịu rate limit của method. Khi Slack trả HTTP 429, tôn trọng `Retry-After`. Nếu ứng dụng đang tự điều phối retry, hãy lưu `retryAt` và không tạo lịch thứ hai trong lúc chưa xác định request trước đã được Slack chấp nhận hay chưa.

Có hai giai đoạn lỗi khác nhau:

- **Tạo lịch:** ứng dụng gọi `chat.scheduleMessage`. Nếu response xác nhận thành công, lưu `scheduled_message_id`. Nếu timeout sau khi request được dispatch, lịch có thể đã được tạo nhưng response bị mất; trạng thái cần là `UNKNOWN` và phải đối soát trước khi tạo lịch khác.
- **Đăng message tới giờ:** sau khi Slack giữ lịch, Slack chịu trách nhiệm đăng. Ứng dụng có thể theo dõi bằng lịch sử/sự kiện phù hợp, nhưng không nên giả định mình nhận được callback trực tiếp chỉ vì thời điểm đã tới.

Với scheduler ứng dụng, timeout sau `chat.postMessage` cũng có thể là kết quả chưa xác định. Dùng notification ID ổn định, marker có thể đối soát và trạng thái delivery `UNKNOWN` như các luồng gửi message thông thường. Không retry mù quáng vì có thể tạo duplicate.

## 15. Tránh tạo lịch trùng khi worker chạy nhiều instance

Một scheduler chạy trên nhiều instance có thể cùng đọc một lịch tới hạn. Nếu không claim nguyên tử, cả hai worker có thể cùng gọi `chat.scheduleMessage` và tạo hai lịch Slack.

Các biện pháp cần có:

- Dùng unique key cho một lần chạy, ví dụ `scheduleId + occurrenceAt`.
- Claim job bằng transaction ngắn, optimistic locking, lease hoặc cơ chế atomic phù hợp.
- Lưu trạng thái `CREATING_SLACK_SCHEDULE` trước khi gọi API.
- Lưu `scheduled_message_id` ngay khi nhận response.
- Nếu timeout lúc tạo lịch, chuyển `UNKNOWN` và đối soát trước khi tạo lại.
- Dùng lock/partition key theo lịch để hai worker không cùng xử lý một occurrence.
- Giữ riêng trạng thái của từng destination nếu một lịch gửi tới nhiều channel.

Không dùng một biến boolean trong bộ nhớ JVM làm khóa duy nhất. Biến đó không phối hợp được giữa nhiều instance và mất khi process khởi động lại.

## 16. Mô hình dữ liệu và state machine cho lịch

Một bản ghi lịch của ứng dụng có thể gồm:

| Trường | Nội dung |
| --- | --- |
| `scheduleId` | Định danh lịch. |
| `notificationId` | Định danh notification hoặc template. |
| `tenantId` | Tenant sở hữu lịch. |
| `recipientKey` | Người nhận logic. |
| `scheduledAt` | Thời điểm dự kiến dưới dạng `Instant`. |
| `timezone` | Múi giờ IANA dùng để tính lịch địa phương. |
| `recurrenceRule` | Quy tắc lặp nếu có. |
| `transport` | `WEB_API`, `SLACK_SCHEDULE`, hoặc `INCOMING_WEBHOOK`. |
| `installationId` | Slack installation dùng để gửi/đặt lịch. |
| `destinationId` | Destination đã được phê duyệt. |
| `scheduledMessageId` | Tham chiếu Slack nếu đã tạo lịch ở Slack. |
| `state` và `version` | Trạng thái cùng version để kiểm soát cập nhật đồng thời. |

State machine đơn giản:

```mermaid
stateDiagram-v2
    [*] --> PENDING
    PENDING --> CLAIMED: worker claims due occurrence
    CLAIMED --> DISPATCHING: validate and send/schedule
    DISPATCHING --> SENT: app dispatched and confirmed
    DISPATCHING --> SLACK_SCHEDULED: Slack accepted schedule
    DISPATCHING --> UNKNOWN: timeout after dispatch
    DISPATCHING --> RETRY_WAIT: known retryable error
    CLAIMED --> CANCELLED: cancelled before dispatch
    PENDING --> CANCELLED: cancelled before due
    SLACK_SCHEDULED --> CANCELLED: Slack schedule deleted
    SLACK_SCHEDULED --> POSTED: Slack posted at due time
    UNKNOWN --> RECONCILING: inspect app/Slack state
    RECONCILING --> SLACK_SCHEDULED: scheduled message found
    RECONCILING --> RETRY_WAIT: absence verified and retry allowed
```

Các trạng thái có thể được điều chỉnh theo hệ thống. Điều quan trọng là phân biệt “ứng dụng đã gửi request tạo lịch”, “Slack đã chấp nhận lịch”, “Slack đã đăng message” và “message đã được delivery xác nhận”. Đây là các mốc khác nhau.

## 17. Ví dụ Spring scheduler kiểm tra điều kiện trước khi gửi

Với một nhắc việc phụ thuộc trạng thái ticket, worker nên kiểm tra dữ liệu hiện tại khi tới hạn:

```java
@Service
public class TicketReminderDispatcher {
    private final TicketRepository tickets;
    private final NotificationSender sender;
    private final ScheduleRepository schedules;

    public void dispatch(TicketReminder reminder) {
        if (schedules.isCancelled(reminder.scheduleId())) {
            schedules.markCancelled(reminder.scheduleId());
            return;
        }

        Ticket ticket = tickets.findById(reminder.ticketId())
            .orElseThrow();

        if (ticket.isResolved() || ticket.isAssigned()) {
            schedules.markSkipped(reminder.scheduleId(), "NO_LONGER_APPLICABLE");
            return;
        }

        Notification notification = reminder.toNotification(ticket);
        sender.send(notification);
    }
}
```

Ví dụ này minh họa kiểm tra điều kiện nghiệp vụ ở thời điểm dispatch. Trong production, `ScheduleRepository` cần claim job nguyên tử và bảo vệ chống hai worker cùng gửi. `sender.send` nên trả kết quả delivery có cấu trúc hoặc được thực hiện qua Outbox; không giữ transaction ticket mở trong lúc chờ Slack.

## 18. Chọn phương án theo tình huống

| Tình huống | Khuyến nghị | Lý do |
| --- | --- | --- |
| Thông báo bảo trì một lần, nội dung đã cố định | `chat.scheduleMessage` | Slack có thể giữ lịch mà ứng dụng không cần chạy tới giờ đó. |
| Báo cáo hàng ngày cần tính số liệu lúc 08:00 | Scheduler ứng dụng | Cần truy vấn dữ liệu mới nhất khi đến hạn. |
| Nhắc ticket nếu vẫn chưa được nhận | Scheduler ứng dụng | Phải kiểm tra trạng thái ticket và owner hiện tại trước khi gửi. |
| Thông báo lặp mỗi tuần | Scheduler ứng dụng | Cần recurrence và xử lý múi giờ/ngày nghỉ. |
| Gửi webhook vào thời điểm đã định | Scheduler ứng dụng | Incoming Webhooks không có API đặt lịch riêng. |
| Một message cố định gửi tới channel trong tương lai, muốn Slack giữ lịch | `chat.scheduleMessage` | Slack chịu trách nhiệm đăng message đã được chấp nhận. |
| Cần reply vào thread sau khi xác minh incident vẫn mở | Scheduler ứng dụng, rồi `chat.postMessage` khi tới hạn | Cần kiểm tra điều kiện và thread tại thời điểm gửi; xác minh khả năng schedule thread nếu định dùng Slack scheduling. |
| Lịch phải được quản lý tập trung, audit và retry theo chính sách doanh nghiệp | Scheduler ứng dụng | Ứng dụng sở hữu vòng đời và lịch sử từng lần chạy. |

Có thể kết hợp hai cách. Ví dụ scheduler ứng dụng quản lý recurrence, kiểm tra điều kiện và tạo scheduled message trên Slack cho lần chạy tiếp theo. Khi quy tắc thay đổi, ứng dụng cập nhật hoặc hủy lịch Slack tương ứng.

## 19. Kiểm thử lịch và vòng đời gửi

Unit test cho scheduler ứng dụng:

- Tính đúng `Instant` từ timezone và recurrence rule.
- Không dispatch lịch đã hủy hoặc đã hết hiệu lực.
- Kiểm tra trạng thái nghiệp vụ mới nhất trước khi gửi.
- Chỉ một worker claim được một occurrence.
- Worker phục hồi sau restart không gửi lại occurrence đã xác nhận.
- Retry theo `Retry-After` và không retry timeout mơ hồ một cách mù quáng.
- Nội dung được render ở thời điểm phù hợp với yêu cầu động/tĩnh.

Integration test cho `chat.scheduleMessage`:

- `post_at` là Unix seconds và nằm trong giới hạn Slack hiện hành.
- Slack trả `scheduled_message_id` và ứng dụng lưu đúng tham chiếu.
- Lỗi `ok: false`, thiếu scope, channel sai và HTTP 429 được phân loại.
- Hủy lịch dùng đúng channel và scheduled message ID.
- Timeout khi tạo lịch chuyển sang `UNKNOWN` và reconciliation không tạo lịch trùng.
- Lịch được tạo ở workspace/channel đúng tenant.

Với Incoming Webhooks, kiểm thử worker POST đúng thời điểm, xử lý timeout và 429. Dùng workspace/channel thử nghiệm; không tạo nhiều scheduled messages hoặc cố tình vượt rate limit trong production.

## 20. Checklist trước khi triển khai notification scheduling

- [ ] Xác định ai sở hữu timer: ứng dụng hay Slack.
- [ ] Phân biệt lịch một lần với lịch lặp lại.
- [ ] Xác định nội dung là tĩnh hay phải tính lại tại thời điểm gửi.
- [ ] Lịch ứng dụng được lưu bền vững; không chỉ dựa vào `@Scheduled` trong bộ nhớ.
- [ ] Claim job có tính nguyên tử và hỗ trợ nhiều instance.
- [ ] `chat.scheduleMessage` dùng `post_at` Unix seconds và lưu `scheduled_message_id`.
- [ ] Không nhầm `scheduled_message_id` với timestamp `ts` của message đã đăng.
- [ ] Có quy trình hủy/đổi lịch và xử lý race với worker đang dispatch.
- [ ] Kiểm tra scope, workspace, channel membership và rate limit của Slack.
- [ ] Incoming Webhooks được gửi bởi scheduler ứng dụng tại thời điểm tới hạn.
- [ ] Timeout khi tạo lịch hoặc gửi message được xử lý như kết quả chưa xác định khi phù hợp.
- [ ] Lịch lặp có timezone IANA, quy tắc DST và thời hạn hữu ích.
- [ ] Có audit, metrics, delivery state và kiểm thử phục hồi sau restart.

## 21. Nguyên tắc cần ghi nhớ

Scheduler của ứng dụng giữ lịch và quyết định tại thời điểm dispatch; nó phù hợp với recurrence, nội dung động, điều kiện nghiệp vụ, nhiều transport và yêu cầu audit/retry riêng. Slack `chat.scheduleMessage` chuyển quyền chờ và đăng một message đã xác định cho Slack; nó phù hợp với lịch một lần, nội dung tĩnh và channel đã biết. Incoming Webhooks không tự đặt lịch, nên phải được gọi bởi scheduler ứng dụng khi đến hạn.

Hãy chọn theo nơi cần giữ quyền quyết định. Nếu trạng thái ticket, dữ liệu báo cáo, người nhận hoặc chính sách có thể thay đổi trước giờ gửi, để ứng dụng kiểm tra lại ngay trước khi gửi. Nếu nội dung đã cố định và muốn Slack tự đăng ngay cả khi ứng dụng offline, có thể dùng `chat.scheduleMessage`. Trong cả hai trường hợp, lưu lịch và trạng thái bền vững, kiểm soát nhiều worker, tôn trọng rate limit, xử lý timeout chưa xác định và quản lý hủy lịch rõ ràng.
