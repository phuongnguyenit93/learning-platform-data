# `chat.deleteScheduledMessage` và điều kiện hủy trước lúc phát

Ứng dụng Java/Spring có thể lên lịch một thông báo Slack để đăng vào thời điểm tương lai bằng `chat.scheduleMessage`. Khi lịch thay đổi, incident được giải quyết sớm hoặc người dùng rút yêu cầu, ứng dụng cần hủy message đã lên lịch trước khi Slack phát nó. Slack Web API cung cấp `chat.deleteScheduledMessage` cho thao tác này.

Với hệ thống `SUPPORT_NOTIFICATION_SLACK`, hủy lịch là một thao tác có thời hạn: ứng dụng chỉ có thể xóa một scheduled message khi message vẫn còn ở trạng thái chờ phát và request hủy được Slack chấp nhận trước khi lịch chạy. Khi thời điểm phát và yêu cầu hủy xảy ra gần nhau, hai thao tác có thể cạnh tranh. Vì vậy, cần lưu định danh lịch, trạng thái nội bộ và xử lý rõ kết quả không xác định.

## 1. Scheduled message khác message đã được đăng

Slack có hai giai đoạn khác nhau:

1. **Scheduled:** Slack đã chấp nhận yêu cầu lên lịch, message đang chờ tới `post_at`.
2. **Posted:** tới thời điểm đã định, Slack phát message thành một message bình thường trong channel.

`chat.deleteScheduledMessage` chỉ dùng để hủy một lịch đang chờ phát. Đây không phải API xóa một message đã xuất hiện trong channel. Nếu lịch đã được phát, thao tác hủy lịch không thể thu hồi message đã đăng.

| Trạng thái | Có thể dùng `chat.deleteScheduledMessage`? | Hành động phù hợp |
| --- | --- | --- |
| Đã tạo lịch, chưa tới thời điểm phát | Có, nếu message thuộc quyền của credential gọi API và còn tồn tại trong danh sách lịch | Gửi yêu cầu hủy với đúng channel và scheduled message ID |
| Đang sát thời điểm phát | Có thể, nhưng có race condition giữa Slack phát message và request hủy | Gửi hủy sớm nhất có thể và kiểm tra response/trạng thái sau đó |
| Slack đã phát message | Không | Xem message như message bình thường; nếu nghiệp vụ cho phép thu hồi, cần một quy trình riêng dùng API xóa message đã đăng |
| Lịch đã bị hủy trước đó | Không còn lịch để xóa lần nữa | Giữ trạng thái nội bộ `CANCELLED`; xử lý phản hồi lặp theo idempotency |
| Không rõ lịch còn tồn tại hay đã phát | Chưa thể kết luận | Đối soát danh sách scheduled messages hoặc kiểm tra channel theo cơ chế truy vết của ứng dụng |

Không dùng `chat.deleteScheduledMessage` để xóa message đã đăng và không dùng `chat.delete` để thay thế thao tác hủy lịch. Hai API tác động lên hai giai đoạn khác nhau.

## 2. Lưu đúng định danh khi tạo lịch

Khi gọi `chat.scheduleMessage`, Slack trả về thông tin của scheduled message, trong đó ứng dụng cần lưu `scheduled_message_id`, channel và thời điểm dự kiến phát. Định danh này khác với `ts` của một message đã đăng.

Ví dụ tạo lịch bằng Slack Java SDK:

```java
ChatScheduleMessageResponse response = methods.chatScheduleMessage(request -> request
    .channel(channelId)
    .postAt(postAt.getEpochSecond())
    .text("Nhắc nhóm Payments kiểm tra báo cáo đối soát.")
);

if (!response.isOk()) {
    throw new SlackSchedulingException(response.getError());
}

scheduledMessageRepository.save(
    notificationId,
    response.getChannel(),
    response.getScheduledMessageId(),
    postAt
);
```

Tên response accessor có thể khác theo phiên bản Slack Java SDK; hãy kiểm tra model của phiên bản dependency đang dùng. Điều quan trọng là lưu `scheduled_message_id` mà Slack trả về, không tự tạo ID và không thay nó bằng `ts` hoặc `post_at`.

Nên lưu thêm `notificationId` nội bộ, `workspaceId`/installation, người hoặc service tạo lịch, nội dung đã render hoặc tham chiếu tới payload an toàn, và trạng thái hiện tại. Không lưu bot token hoặc webhook URL trong bản ghi lịch.

## 3. Tham số của `chat.deleteScheduledMessage`

API cần hai thông tin chính:

| Tham số | Ý nghĩa |
| --- | --- |
| `channel` | ID channel mà scheduled message đã được tạo trong đó |
| `scheduled_message_id` | Định danh scheduled message Slack trả về khi tạo lịch |

Credential dùng để gọi API cần có quyền ghi message phù hợp, thường là scope `chat:write`, và phải có quyền thao tác với scheduled message tương ứng. Nên dùng cùng Slack app/installation và bot identity đã tạo lịch. Không chỉ dựa vào channel ID: scheduled message ID phải khớp với channel và credential liên quan.

Ví dụ gọi API:

```java
ChatDeleteScheduledMessageResponse response = methods.chatDeleteScheduledMessage(request -> request
    .channel(scheduled.channelId())
    .scheduledMessageId(scheduled.scheduledMessageId())
);

if (!response.isOk()) {
    throw new SlackSchedulingException(response.getError());
}
```

`chat.deleteScheduledMessage` thường trả JSON response với `ok`. Kiểm tra `response.isOk()`; việc HTTP request hoàn tất mà không có exception không đủ để kết luận lịch đã được hủy. Tên request/response class và builder có thể khác giữa các phiên bản SDK, nhưng hai trường API cần truyền vẫn là channel và scheduled message ID.

## 4. Điều kiện hủy thành công

Trước khi gọi API, ứng dụng nên xác minh các điều kiện nội bộ:

- Bản ghi lịch tồn tại và thuộc đúng workspace/installation.
- Có `channelId` và `scheduledMessageId` đã được lưu từ response tạo lịch.
- Trạng thái nội bộ đang là `SCHEDULED` hoặc trạng thái cho phép yêu cầu hủy.
- Thời điểm hiện tại chưa vượt quá thời điểm phát dự kiến; nếu đã sát giờ, vẫn phải coi kết quả là có thể cạnh tranh.
- Người gọi có quyền hủy thông báo theo nghiệp vụ, ví dụ người tạo lịch, chủ sở hữu thông báo hoặc quản trị viên được ủy quyền.
- Credential Slack đang dùng là credential phù hợp với lịch đã tạo và có quyền cần thiết.

Việc kiểm tra `now < postAt` chỉ là bước kiểm tra trước khi gửi request, không bảo đảm Slack chưa phát message. Đồng hồ ứng dụng có thể lệch, request có độ trễ mạng và Slack có thể xử lý lịch đúng thời điểm trong lúc request hủy đang truyền đi. Response từ Slack mới là kết quả cần ghi nhận; nếu không nhận được response, trạng thái phải được xem là chưa xác định.

## 5. Thiết kế state machine cho lịch thông báo

Không chỉ dùng một boolean `cancelled`. Một state machine giúp phân biệt yêu cầu hủy, hủy đã được Slack xác nhận và lịch đã được phát:

```text
SCHEDULE_REQUESTED -> SCHEDULED -> CANCEL_REQUESTED -> CANCELLED
                                  |                  -> POSTED
                                  -> POSTED
SCHEDULED -----------------------> POSTED
```

Các trạng thái có thể lưu:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `SCHEDULE_REQUESTED` | Ứng dụng chuẩn bị gọi `chat.scheduleMessage` |
| `SCHEDULED` | Slack đã xác nhận tạo lịch và ứng dụng đã lưu scheduled message ID |
| `CANCEL_REQUESTED` | Đã ghi nhận yêu cầu hủy, đang chờ gọi/nhận kết quả từ Slack |
| `CANCELLED` | Slack xác nhận hủy lịch thành công |
| `POSTED` | Lịch đã tới thời điểm và message đã được phát |
| `CANCEL_UNKNOWN` | Request hủy timeout hoặc response không rõ; cần đối soát |
| `CANCEL_FAILED` | Hủy bị từ chối do lỗi cần xử lý, ví dụ credential hoặc channel không hợp lệ |

Chuyển trạng thái sang `CANCEL_REQUESTED` trước khi gọi Slack giúp ứng dụng không lên lịch thêm hoặc xử lý cùng một yêu cầu hủy như một thao tác mới. Chỉ chuyển `CANCELLED` sau khi Slack trả `ok: true`. Nếu Slack báo lịch không còn hợp lệ, không tự suy diễn rằng lịch đã hủy thành công; có thể nó đã được phát hoặc đã bị hủy từ nơi khác. Đưa sang đối soát để xác định kết quả.

## 6. Hủy lịch trong service Java/Spring

Một service hủy lịch có thể tách việc kiểm tra quyền nghiệp vụ, ghi nhận yêu cầu và gọi Slack:

```java
@Service
public class ScheduledNotificationService {
    private final MethodsClient methods;
    private final ScheduledMessageRepository repository;

    public ScheduledNotificationService(
        MethodsClient methods,
        ScheduledMessageRepository repository
    ) {
        this.methods = methods;
        this.repository = repository;
    }

    public void cancel(String notificationId) {
        ScheduledMessage scheduled = repository.findById(notificationId)
            .orElseThrow(() -> new ScheduledNotificationNotFoundException(notificationId));

        if (scheduled.status() == ScheduledStatus.CANCELLED) {
            return; // Yêu cầu lặp đã được hoàn tất trước đó.
        }

        if (scheduled.status() != ScheduledStatus.SCHEDULED) {
            throw new ScheduledNotificationStateException(
                "Cannot cancel scheduled notification in state " + scheduled.status()
            );
        }

        if (!repository.markCancelRequestedIfScheduled(notificationId)) {
            throw new ScheduledNotificationStateException(
                "Scheduled notification state changed; reload before retrying"
            );
        }

        try {
            ChatDeleteScheduledMessageResponse response = methods.chatDeleteScheduledMessage(request -> request
                .channel(scheduled.channelId())
                .scheduledMessageId(scheduled.scheduledMessageId())
            );

            if (response.isOk()) {
                repository.markCancelledIfRequested(notificationId);
                return;
            }

            String errorCode = safeErrorCode(response.getError());
            if (isAmbiguousCancellationError(errorCode)) {
                repository.markCancelUnknownIfRequested(notificationId, errorCode);
            } else {
                repository.markCancelFailedIfRequested(notificationId, errorCode);
            }
            throw new SlackSchedulingException(response.getError());
        } catch (IOException | SlackApiException exception) {
            repository.markCancelUnknownIfRequested(notificationId);
            throw new SlackSchedulingException(
                "Could not confirm scheduled message cancellation",
                exception
            );
        }
    }
}
```

`isAmbiguousCancellationError` là hàm phân loại nội bộ: các lỗi cho biết scheduled message ID không còn hợp lệ/còn tồn tại cần chuyển sang đối soát; lỗi xác thực, quyền hoặc channel rõ ràng có thể chuyển `CANCEL_FAILED`. Danh sách mã lỗi phải được xác nhận theo response thực tế của Slack API đang dùng.

Đây là khung minh họa; repository cần triển khai các chuyển trạng thái bằng compare-and-set hoặc optimistic locking. Trong code production, không giữ transaction database mở trong suốt lời gọi Slack. Nên tách thành hai bước: transaction ngắn chuyển `SCHEDULED` sang `CANCEL_REQUESTED`, gọi Slack ngoài transaction, rồi transaction khác ghi kết quả. `safeErrorCode` phải loại bỏ token, URL và nội dung nhạy cảm.

Nếu nhiều request cùng hủy một lịch, chỉ một request được chuyển `SCHEDULED` sang `CANCEL_REQUESTED`. Request còn lại đọc trạng thái mới và trả kết quả phù hợp; không gửi nhiều lệnh hủy song song.

## 7. Xử lý race condition giữa hủy và thời điểm phát

Một lịch có thể được phát đúng lúc người dùng nhấn nút hủy. Hai thao tác diễn ra độc lập:

1. Ứng dụng gửi `chat.deleteScheduledMessage`.
2. Slack scheduler đồng thời tới thời điểm `post_at` và phát message.

Không có transaction chung giữa database ứng dụng và scheduler Slack. Vì vậy, ứng dụng không thể bảo đảm hủy thành công chỉ bằng cách khóa row nội bộ. Cần xử lý theo kết quả thực tế:

```mermaid
sequenceDiagram
    participant U as User/API
    participant A as Spring app
    participant DB as Database
    participant S as Slack
    U->>A: Cancel notification
    A->>DB: SCHEDULED -> CANCEL_REQUESTED
    DB-->>A: State claimed
    A->>S: chat.deleteScheduledMessage
    alt Slack xử lý hủy trước thời điểm phát
        S-->>A: ok=true
        A->>DB: CANCELLED
    else Slack đã phát hoặc lịch không còn pending
        S-->>A: ok=false / error
        A->>DB: CANCEL_UNKNOWN hoặc reconcile
    end
```

Nếu Slack trả `ok: true`, ứng dụng có thể ghi `CANCELLED`. Nếu API báo lịch không tồn tại/không hợp lệ, có thể lịch đã được phát, đã bị hủy trước đó hoặc ID/channel không đúng. Không chuyển ngay thành `CANCELLED` chỉ dựa vào một lỗi chung; đối soát bằng API liệt kê scheduled messages nếu còn trong danh sách, kiểm tra message đã xuất hiện trong channel hoặc yêu cầu người vận hành xác minh.

Nếu request timeout, kết quả cũng là `CANCEL_UNKNOWN`. Request có thể đã được Slack xử lý nhưng response bị mất. Có thể retry cùng lệnh hủy sau khi đối soát; tránh tạo lịch mới hoặc đánh dấu `CANCELLED` khi chưa có bằng chứng.

## 8. Phân biệt hủy lịch với xóa message đã phát

Khi lịch đã được phát, `scheduled_message_id` không còn đại diện cho một message đang chờ. Slack đã tạo một message thông thường có `ts`. Nếu nghiệp vụ cần thu hồi nội dung đã đăng, đó là quy trình khác và phải dùng API xóa message đã đăng (ví dụ `chat.delete`) với `channel` và message `ts`, cùng quyền phù hợp.

Không tự động xóa message đã đăng khi người dùng bấm “Hủy lịch”. UI nên thể hiện rõ trạng thái:

- `Scheduled`: đang chờ phát, có thể hủy.
- `Cancelled`: Slack đã xác nhận lịch bị hủy.
- `Posted`: message đã được phát; không còn là scheduled message.
- `Cancellation pending/unknown`: đang xác minh kết quả; chưa thể khẳng định đã hủy.

Nếu muốn cho phép thu hồi message đã phát, yêu cầu người dùng thực hiện một hành động riêng, có quyền và audit rõ ràng. Xóa message đã đăng có thể làm mất ngữ cảnh hoặc dấu vết trong channel, nên cần policy riêng.

## 9. Lưu dữ liệu lịch và kết quả hủy

Một bảng lưu lịch có thể gồm:

```sql
CREATE TABLE scheduled_notification (
    id UUID PRIMARY KEY,
    event_id VARCHAR(160) NOT NULL UNIQUE,
    workspace_id VARCHAR(80) NOT NULL,
    channel_id VARCHAR(80) NOT NULL,
    scheduled_message_id VARCHAR(120),
    post_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(32) NOT NULL,
    cancel_requested_at TIMESTAMPTZ,
    cancelled_at TIMESTAMPTZ,
    posted_at TIMESTAMPTZ,
    message_ts VARCHAR(40),
    last_error_code VARCHAR(120),
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
```

`scheduled_message_id` được điền sau khi Slack xác nhận tạo lịch. `message_ts` chỉ được điền khi đã xác định message thực sự được phát. Hai trường này không thay thế nhau.

Ràng buộc `event_id` duy nhất ngăn ứng dụng tạo nhiều lịch cho cùng một yêu cầu nghiệp vụ. `version` hoặc optimistic locking bảo vệ các chuyển trạng thái khi request hủy và worker đồng bộ trạng thái cùng lúc. Lưu `workspace_id` để bảo đảm chọn đúng installation/credential khi có nhiều workspace.

Không lưu token trong bảng. Nếu cần lưu nội dung message để đối soát, hãy lọc dữ liệu nhạy cảm và áp dụng thời hạn lưu phù hợp. Log thao tác hủy cần có actor, notification ID, thời điểm, trạng thái trước/sau và mã response an toàn.

## 10. Hủy lịch bất đồng bộ qua outbox

Nếu request API không nên chờ Slack, có thể ghi yêu cầu hủy vào outbox và để worker thực hiện. Luồng này cũng giúp phục hồi nếu process dừng giữa lúc nhận yêu cầu và gọi Slack:

1. Transaction kiểm tra quyền người dùng.
2. Chuyển trạng thái `SCHEDULED` sang `CANCEL_REQUESTED` và insert outbox event `CANCEL_SCHEDULED_MESSAGE` trong cùng transaction.
3. Worker claim event, đọc `channelId` và `scheduledMessageId`, rồi gọi `chat.deleteScheduledMessage` ngoài transaction.
4. Nếu Slack xác nhận `ok: true`, worker đánh dấu lịch `CANCELLED` và outbox `SENT`.
5. Nếu gặp rate limit, tôn trọng `Retry-After` và lên lịch retry.
6. Nếu timeout hoặc Slack nói lịch không còn hợp lệ, chuyển sang `CANCEL_UNKNOWN` để đối soát.

Outbox nên có event ID ổn định và trạng thái retry. Không gửi lại lệnh hủy từ một worker cũ nếu lease đã hết hạn; dùng claim ID/version như các job notification khác. Việc retry lệnh hủy thường ít rủi ro hơn retry `chat.postMessage`, nhưng vẫn cần đối soát khi lịch đã chuyển sang trạng thái posted hoặc ID không còn hợp lệ.

## 11. Xử lý lỗi và phản hồi API

Các nhóm lỗi cần được phân loại:

| Tình huống | Ý nghĩa có thể có | Cách xử lý |
| --- | --- | --- |
| `ok: true` | Slack đã chấp nhận yêu cầu hủy | Đánh dấu `CANCELLED` |
| Scheduled message ID không hợp lệ/không còn tồn tại | Lịch đã bị hủy, đã được phát hoặc ID/channel sai | Đối soát; không kết luận thành công ngay |
| `channel_not_found` | Channel không tồn tại hoặc credential không truy cập được | Kiểm tra channel và workspace mapping |
| `not_in_channel` | Bot không có quyền truy cập channel theo yêu cầu API | Kiểm tra membership/quyền và credential |
| `invalid_auth` hoặc `token_revoked` | Token không hợp lệ hoặc đã bị thu hồi | Dừng retry, cập nhật credential |
| HTTP `429` / `ratelimited` | Slack đang giới hạn tốc độ | Chờ `Retry-After` rồi retry |
| HTTP `5xx` | Lỗi dịch vụ tạm thời | Retry có giới hạn và backoff |
| Timeout/connection reset | Không biết chắc lệnh hủy đã được xử lý hay chưa | Đánh dấu `CANCEL_UNKNOWN`, đối soát trước khi kết luận |

Mã lỗi cụ thể có thể khác theo trạng thái lịch, credential và phiên bản API. Ghi lại HTTP status, Slack error code và request correlation ID nếu có; không ghi token hoặc toàn bộ request header. Với lỗi không nhận diện được, giữ trạng thái chưa xác định và chuyển xử lý thay vì giả định đã hủy.

## 12. Bảo vệ thao tác hủy và audit

Hủy một scheduled message có thể làm mất một nhắc việc hoặc cảnh báo đã được chuẩn bị. Vì vậy, endpoint nội bộ nên xác thực actor và kiểm tra quyền theo ownership:

- Người tạo lịch hoặc chủ sở hữu nghiệp vụ được phép hủy theo policy.
- Quản trị viên có thể hủy lịch theo phạm vi được ủy quyền.
- Không cho phép client gửi tùy ý `channelId` và `scheduledMessageId` để hủy một lịch bất kỳ; chỉ nhận `notificationId` nội bộ rồi tải thông tin đã lưu.
- Ghi audit actor, lý do hủy, thời điểm và kết quả Slack.
- Với lịch cảnh báo critical hoặc lịch bắt buộc theo compliance, có thể yêu cầu lý do và phê duyệt trước khi hủy.
- Không hiển thị bot token hoặc thông tin credential trong response API cho client.

Nếu lịch được tạo từ một incident, trước khi hủy nên xác minh trạng thái incident hiện tại và quyền người yêu cầu. Ví dụ, khi incident đã resolve, có thể hủy reminder tiếp theo; nếu incident vẫn mở, yêu cầu hủy cần có lý do hoặc chuyển sang thay đổi lịch nhắc.

## 13. Kiểm thử điều kiện hủy trước lúc phát

Kiểm thử cả API response và race condition:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Lịch `SCHEDULED`, API trả `ok: true` | Chuyển `CANCELLED`, lưu thời điểm hủy |
| Lịch đã `CANCELLED`, request hủy lặp | Trả kết quả idempotent, không gọi Slack lần nữa |
| Lịch đã `POSTED` | Từ chối hủy scheduled message; hướng người dùng tới quy trình riêng nếu cần thu hồi message |
| Không có `scheduled_message_id` | Không gọi API; báo lỗi trạng thái dữ liệu |
| Channel ID không khớp bản ghi lịch | Từ chối thao tác trước khi gọi Slack |
| Request hủy ngay trước `post_at` | Gửi hủy, xử lý response và race theo trạng thái thực tế |
| Slack phát message trước khi nhận lệnh hủy | Không đánh dấu `CANCELLED`; đối soát thành `POSTED` nếu xác nhận được |
| Slack trả lỗi ID không còn hợp lệ | Chuyển `CANCEL_UNKNOWN` và đối soát |
| Request timeout | Giữ `CANCEL_UNKNOWN`, không khẳng định hủy thành công |
| Slack trả 429 | Retry sau `Retry-After`, không chặn request thread |
| Hai request cùng hủy một lịch | Chỉ một request claim chuyển trạng thái sang `CANCEL_REQUESTED` |
| Worker chết sau khi ghi outbox | Worker khác tiếp tục xử lý yêu cầu hủy |

Trong unit test, mock `MethodsClient` để kiểm tra request truyền đúng channel và scheduled message ID. Trong integration test, dùng database thật/Testcontainers để kiểm tra compare-and-set, version và outbox. Dùng mock Slack server hoặc workspace thử nghiệm để mô phỏng lịch đang chờ, lịch đã phát, 429 và timeout. Không dùng lịch production để thử race condition.

## 14. Theo dõi lịch và thao tác hủy

Theo dõi các metric sau:

- Số scheduled message đang chờ phát theo workspace/channel.
- Số yêu cầu hủy thành công, thất bại và chưa xác định.
- Độ trễ từ lúc nhận yêu cầu hủy tới lúc Slack xác nhận.
- Số request hủy xảy ra sát thời điểm `post_at`.
- Số lịch đã phát trong khi ứng dụng đang ở `CANCEL_REQUESTED`.
- Số lỗi 429, 5xx, token và channel.
- Số bản ghi `CANCEL_UNKNOWN` quá lâu chưa được đối soát.

Đặt cảnh báo khi số lịch `CANCEL_UNKNOWN` tăng hoặc worker hủy bị backlog. Có quy trình reconcile định kỳ để so sánh trạng thái nội bộ với danh sách scheduled messages của Slack và message đã đăng. Nếu Slack không còn hiển thị lịch pending, cần xác định lịch đã phát hay đã bị hủy bởi tác nhân khác trước khi sửa trạng thái nội bộ.

## 15. Nguyên tắc áp dụng

- Lưu `scheduled_message_id` và `channel` từ response `chat.scheduleMessage`.
- Dùng `chat.deleteScheduledMessage` chỉ cho scheduled message còn chờ phát.
- Không nhầm `scheduled_message_id` với `ts` của message đã đăng.
- Chỉ đánh dấu `CANCELLED` khi Slack xác nhận `ok: true`.
- Chuyển sang `CANCEL_UNKNOWN` khi timeout hoặc response không đủ để kết luận.
- Chấp nhận race condition khi lệnh hủy đến sát `post_at`; không dựa riêng vào so sánh thời gian local.
- Gọi Slack ngoài transaction database; dùng compare-and-set và outbox nếu cần xử lý bền vững.
- Tách quy trình hủy lịch khỏi quy trình xóa message đã phát.
- Xác thực quyền người yêu cầu, lưu audit và không nhận channel/message ID tùy ý từ client.
- Theo dõi backlog, 429, lỗi API và lịch chưa được đối soát.

`chat.deleteScheduledMessage` chỉ hủy được lịch khi Slack vẫn còn xem đó là một scheduled message có thể xóa. Khi thiết kế lưu định danh, state machine, outbox và đối soát race condition, ứng dụng Java/Spring có thể xử lý yêu cầu hủy rõ ràng và tránh báo thành công khi message thực tế đã được phát.
