# Đổi lịch bằng quy trình hủy, tạo lại và xử lý lỗi giữa hai bước

Trong module `SUPPORT_NOTIFICATION_SLACK`, ứng dụng Java/Spring có thể dùng Slack Web API để lên lịch gửi một thông báo trong tương lai. Khi người dùng đổi thời điểm, Slack không cung cấp thao tác cập nhật trực tiếp một scheduled message theo kiểu sửa `post_at` tại chỗ. Quy trình phổ biến là hủy lịch cũ bằng `chat.deleteScheduledMessage`, sau đó tạo lịch mới bằng `chat.scheduleMessage`.

Hai lời gọi này là hai thao tác độc lập ở Slack. Chúng không nằm trong cùng transaction với database của ứng dụng và không thể rollback nguyên tử. Nếu hủy thành công nhưng tạo lịch mới thất bại, thông báo sẽ không còn lịch cũ. Nếu tạo lịch mới trước rồi hủy lịch cũ nhưng bước hủy thất bại, có thể tồn tại hai lịch và người nhận nhận thông báo trùng. Vì vậy, đổi lịch cần một quy trình có trạng thái, khóa đồng thời, đối soát và chính sách phục hồi rõ ràng.

## Slack scheduled message và các API liên quan

Slack Web API cung cấp các thao tác chính:

| API | Mục đích | Dữ liệu cần lưu |
| --- | --- | --- |
| `chat.scheduleMessage` | Tạo một message sẽ được Slack gửi tại thời điểm `post_at` | `scheduled_message_id`, `channel_id`, `post_at` và nội dung/phiên bản thông báo |
| `chat.deleteScheduledMessage` | Hủy một scheduled message đã tạo | `scheduled_message_id` cùng `channel_id` |
| `chat.scheduledMessages.list` | Liệt kê lịch đã tạo để kiểm tra hoặc đối soát | ID, channel, thời điểm gửi và metadata message Slack trả về |

`post_at` là Unix timestamp tính bằng giây. Trong Java, chuyển từ `Instant` bằng `instant.getEpochSecond()`; không truyền epoch milliseconds. API cần channel ID hợp lệ và token có quyền gửi phù hợp, thường là bot token với scope `chat:write`. Bot/installation cũng phải có quyền truy cập conversation đích.

Slack trả `scheduled_message_id` khi tạo lịch thành công. Đây là ID cần dùng để hủy lịch; không thay bằng timestamp `post_at`, `ts` của message thường hoặc channel ID. Lịch đã đến giờ và được gửi thành message thường không còn là scheduled message để hủy. Vì vậy, trước khi đổi lịch, cần xác minh lịch cũ vẫn còn trong danh sách và chưa được Slack phát đi.

## Vì sao đổi lịch là quy trình hai bước?

Một scheduled message đã tạo có ID riêng. Thời điểm `post_at` gắn với bản ghi lịch đó. Khi người dùng thay đổi thời điểm, ứng dụng cần quản lý một lịch mới và kết thúc lịch cũ:

```text
Lịch hiện tại: scheduled_message_id = SCHED-OLD
                  |
                  v
             Yêu cầu đổi lịch
                  |
                  v
       Hủy SCHED-OLD bằng chat.deleteScheduledMessage
                  |
          thành công?
             /       \
           Có         Không / chưa rõ
           |                 |
           v                 v
      Tạo lịch mới       Đối soát trạng thái cũ
      chat.scheduleMessage       |
           |                    v
           v              Chờ xử lý / phục hồi
     Lưu ID lịch mới
```

Slack không cung cấp transaction bao trùm hai API. Database transaction của Java/Spring cũng không thể rollback thao tác đã thực hiện ở Slack. Hãy lưu ý trạng thái giữa hai bước và thiết kế để worker có thể tiếp tục sau khi tiến trình bị dừng.

## Chọn thứ tự hủy và tạo lịch mới

Có hai chiến lược, mỗi chiến lược có một loại rủi ro:

| Chiến lược | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Hủy lịch cũ trước, tạo lịch mới sau | Giảm khả năng có hai lịch cùng tồn tại và gửi trùng | Nếu tạo lịch mới thất bại sau khi hủy, thông báo không còn lịch |
| Tạo lịch mới trước, hủy lịch cũ sau | Giữ được một lịch nếu tạo mới thành công nhưng hủy cũ gặp lỗi | Hai lịch có thể cùng tồn tại; lịch cũ có thể phát trước khi hủy được |

Với cảnh báo vận hành mà gửi trùng gây nhiễu đáng kể, thường chọn **hủy trước rồi tạo mới**, đồng thời có trạng thái phục hồi nếu tạo mới thất bại. Với thông báo có nguy cơ bị bỏ lỡ rất cao và chấp nhận được duplicate trong thời gian ngắn, có thể cân nhắc tạo trước rồi hủy sau, nhưng phải có deadline, đối soát và cơ chế dọn lịch trùng.

Không có thứ tự nào loại bỏ hoàn toàn cửa sổ lỗi. Quyết định cần dựa trên hậu quả của việc mất thông báo so với việc gửi trùng. Ghi rõ chính sách đó theo loại thông báo, không áp dụng một cách máy móc cho mọi route.

## Mô hình trạng thái cho yêu cầu đổi lịch

Nên quản lý một yêu cầu reschedule riêng với trạng thái của scheduled message. Ví dụ:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `SCHEDULED` | Slack đã xác nhận lịch hiện tại và ứng dụng đã lưu ID |
| `RESCHEDULE_REQUESTED` | Đã nhận yêu cầu đổi thời điểm, đang chờ worker xử lý |
| `CANCEL_PENDING` | Worker chuẩn bị hủy lịch cũ |
| `CANCELLED` | Slack đã xác nhận lịch cũ được hủy |
| `CREATE_PENDING` | Lịch cũ đã hủy, đang chờ tạo lịch mới |
| `RESCHEDULED` | Slack đã xác nhận lịch mới; ID và `post_at` mới đã được lưu |
| `CANCEL_OUTCOME_UNKNOWN` | Request hủy timeout hoặc mất response; chưa biết lịch cũ còn hay không |
| `CREATE_OUTCOME_UNKNOWN` | Request tạo lịch timeout; chưa biết Slack đã tạo lịch mới hay chưa |
| `RESCHEDULE_FAILED` | Không thể hoàn tất đổi lịch theo chính sách; cần retry hoặc thao tác vận hành |
| `EXPIRED` | Thời điểm mong muốn đã qua hoặc không còn đủ điều kiện để tạo lịch |

Luồng trạng thái điển hình:

```mermaid
stateDiagram-v2
    [*] --> SCHEDULED
    SCHEDULED --> RESCHEDULE_REQUESTED
    RESCHEDULE_REQUESTED --> CANCEL_PENDING
    CANCEL_PENDING --> CANCELLED: Slack xác nhận hủy
    CANCEL_PENDING --> CANCEL_OUTCOME_UNKNOWN: Timeout / mất response
    CANCEL_PENDING --> RESCHEDULE_FAILED: Lỗi cố định
    CANCEL_OUTCOME_UNKNOWN --> CANCELLED: Đối soát thấy lịch đã hủy
    CANCEL_OUTCOME_UNKNOWN --> CANCEL_PENDING: Lịch cũ vẫn còn, thử lại có kiểm soát
    CANCELLED --> CREATE_PENDING
    CREATE_PENDING --> RESCHEDULED: Slack trả ID lịch mới
    CREATE_PENDING --> CREATE_OUTCOME_UNKNOWN: Timeout / mất response
    CREATE_PENDING --> RESCHEDULE_FAILED: Lỗi cố định
    CREATE_OUTCOME_UNKNOWN --> RESCHEDULED: Đối soát tìm thấy lịch mới
    CREATE_OUTCOME_UNKNOWN --> CREATE_PENDING: Xác nhận chưa tạo, thử lại
```

Các trạng thái là quy ước nội bộ, không phải giá trị Slack API. Có thể đơn giản hóa tên trạng thái, nhưng phải phân biệt rõ request đã xác nhận, request có kết quả chưa xác định và lỗi có thể phục hồi.

## Lưu dữ liệu lịch và lịch sử thao tác

Một bản ghi lịch nên lưu ID scheduled message hiện tại, thời điểm dự kiến và phiên bản nội dung. Một bảng reschedule operation riêng giúp lưu ý định đổi lịch và tiến độ hai bước.

Ví dụ cấu trúc dữ liệu:

| Trường | Ý nghĩa |
| --- | --- |
| `schedule_id` | ID nội bộ của lịch nghiệp vụ |
| `team_id`, `channel_id` | Workspace và conversation nhận thông báo |
| `slack_scheduled_message_id` | ID lịch hiện tại do Slack trả về |
| `scheduled_at` | Thời điểm gửi hiện tại, lưu dạng `Instant`/timestamp |
| `desired_scheduled_at` | Thời điểm mới mà người dùng yêu cầu |
| `schedule_revision` | Phiên bản tăng dần mỗi lần đổi lịch |
| `status` | Trạng thái lịch hoặc thao tác reschedule |
| `payload_version`, `payload` | Phiên bản và nội dung cần gửi |
| `operation_id` | ID duy nhất của yêu cầu đổi lịch |
| `attempt_count`, `next_attempt_at` | Thông tin retry |
| `last_error_code` | Mã lỗi đã làm sạch gần nhất |
| `created_at`, `updated_at` | Dấu thời gian quản lý |

Không lưu bot token hoặc webhook URL trong bản ghi lịch. Token phải được lấy từ installation/secret store; ID lịch Slack không phải credential.

Ví dụ DDL rút gọn:

```sql
CREATE TABLE slack_schedule (
    schedule_id UUID PRIMARY KEY,
    team_id VARCHAR(80) NOT NULL,
    channel_id VARCHAR(80) NOT NULL,
    slack_scheduled_message_id VARCHAR(120),
    scheduled_at TIMESTAMPTZ NOT NULL,
    desired_scheduled_at TIMESTAMPTZ,
    schedule_revision BIGINT NOT NULL DEFAULT 1,
    status VARCHAR(40) NOT NULL,
    payload JSONB NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE slack_reschedule_operation (
    operation_id UUID PRIMARY KEY,
    schedule_id UUID NOT NULL REFERENCES slack_schedule(schedule_id),
    requested_revision BIGINT NOT NULL,
    old_scheduled_message_id VARCHAR(120),
    new_scheduled_message_id VARCHAR(120),
    desired_scheduled_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(40) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    last_error_code VARCHAR(120),
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    UNIQUE (schedule_id, requested_revision)
);
```

DDL minh họa cần được điều chỉnh theo database và mô hình lưu trữ của dự án. Unique constraint trên `(schedule_id, requested_revision)` ngăn cùng một phiên bản yêu cầu đổi lịch bị tạo thành nhiều operation. Lịch sử operation nên được giữ đủ lâu để điều tra và đối soát.

## Bước 1: xác thực yêu cầu đổi lịch

Trước khi gọi Slack, kiểm tra:

1. Lịch hiện tại tồn tại và thuộc đúng tenant/workspace.
2. Người yêu cầu có quyền đổi lịch đó.
3. Lịch cũ vẫn ở trạng thái có thể hủy, chưa được gửi và chưa hết hạn.
4. Thời điểm mới nằm trong tương lai và đáp ứng giới hạn lập lịch hiện hành của Slack.
5. Channel ID và installation vẫn hợp lệ.
6. Nội dung và route đã được xác định; nếu nội dung thay đổi, lưu phiên bản payload mới.

`post_at` phải là Unix epoch seconds. Ví dụ:

```java
Instant desiredTime = request.desiredScheduledAt();
long postAt = desiredTime.getEpochSecond();

if (!desiredTime.isAfter(clock.instant())) {
    throw new InvalidScheduleTimeException();
}
```

Ví dụ chỉ kiểm tra thời điểm trong tương lai. Ứng dụng còn phải kiểm tra cửa sổ thời gian mà Slack API cho phép tại thời điểm triển khai; không hard-code một giới hạn cũ nếu tài liệu Slack thay đổi. Nếu người dùng chọn thời điểm đã qua trong lúc thao tác đang chờ, chuyển operation sang `EXPIRED` hoặc yêu cầu chọn thời điểm mới.

Tạo `operation_id` và tăng `schedule_revision` trong transaction database trước khi worker thực hiện lời gọi Slack. Khóa bản ghi lịch hoặc dùng optimistic version để hai yêu cầu đổi lịch đồng thời không cùng thao tác trên một scheduled message.

## Bước 2: hủy lịch cũ bằng `chat.deleteScheduledMessage`

Lời gọi hủy cần cả `channel_id` và `scheduled_message_id` đã lưu. Ví dụ với Slack Java SDK:

```java
ChatDeleteScheduledMessageResponse response = methods.chatDeleteScheduledMessage(request -> request
    .channel(schedule.channelId())
    .scheduledMessageId(schedule.slackScheduledMessageId()));

if (!response.isOk()) {
    throw new SlackScheduleException(response.getError());
}
```

Chỉ chuyển operation sang `CANCELLED` sau khi Slack xác nhận thao tác thành công hoặc đối soát chứng minh lịch cũ không còn trong danh sách scheduled messages. Nếu Slack báo không tìm thấy lịch, không mặc định rằng lịch đã hủy: nó có thể đã được gửi, đã bị người khác hủy hoặc ID/channel không đúng. Hãy dùng `chat.scheduledMessages.list` và kiểm tra message thường/event tương ứng nếu cần xác định trạng thái.

Nếu request hủy timeout, chuyển sang `CANCEL_OUTCOME_UNKNOWN`. Không tạo lịch mới ngay khi chưa biết lịch cũ còn hay không, trừ khi chính sách chấp nhận duplicate và có bước reconciliation. Hãy kiểm tra danh sách lịch theo channel và so khớp ID cũ.

## Bước 3: tạo lịch mới bằng `chat.scheduleMessage`

Sau khi lịch cũ đã được xác nhận hủy, tạo lịch mới với thời điểm mới. Ví dụ:

```java
ChatScheduleMessageResponse response = methods.chatScheduleMessage(request -> request
    .channel(schedule.channelId())
    .postAt(desiredTime.getEpochSecond())
    .text(payload.text()));

if (!response.isOk()) {
    throw new SlackScheduleException(response.getError());
}

String newScheduledMessageId = response.getScheduledMessageId();
scheduleRepository.markRescheduled(
    schedule.id(),
    operation.operationId(),
    newScheduledMessageId,
    desiredTime);
```

Kiểu response và tên accessor có thể khác theo phiên bản Slack Java SDK; kiểm tra dependency version thực tế. Về mặt API, cần lưu `scheduled_message_id` mà Slack trả về, không tự tạo ID. Chỉ đánh dấu `RESCHEDULED` sau khi response được kiểm tra và database đã ghi nhận ID mới.

Nếu tạo lịch mới trả lỗi cố định như thiếu scope, channel không hợp lệ hoặc `post_at` không hợp lệ, chuyển operation sang trạng thái cần sửa cấu hình. Nếu lỗi tạm thời, có thể retry theo chính sách. Nếu timeout hoặc mất response, chuyển `CREATE_OUTCOME_UNKNOWN` và đối soát trước khi gọi tạo lần nữa để tránh tạo hai lịch mới.

## Xử lý lỗi giữa hai bước

Đây là phần quan trọng nhất của quy trình. Các tình huống thường gặp:

| Tình huống | Trạng thái thực tế có thể có | Hành động phục hồi |
| --- | --- | --- |
| Hủy lịch cũ thành công, tạo lịch mới thành công | Chỉ lịch mới còn hoạt động | Lưu ID mới và đánh dấu `RESCHEDULED` |
| Hủy lịch cũ thành công, tạo lịch mới thất bại | Không còn lịch cho thông báo | Giữ `CREATE_PENDING`/`RESCHEDULE_FAILED`; retry tạo mới nếu còn hạn và lỗi có thể phục hồi |
| Hủy lịch cũ timeout | Chưa biết lịch cũ còn hay đã hủy | Đối soát `chat.scheduledMessages.list`; không tạo mới mù quáng |
| Tạo lịch mới timeout | Có thể lịch mới đã được Slack tạo | Đối soát danh sách lịch trước khi retry |
| Hủy lịch cũ thất bại do quyền hoặc ID sai | Lịch cũ có thể vẫn tồn tại | Dừng quy trình, sửa quyền/route hoặc xác minh lịch đã được gửi |
| Hai yêu cầu đổi lịch đồng thời | Hai worker có thể thao tác cùng ID cũ | Dùng lock/version và chỉ cho một operation hoạt động trên mỗi revision |
| Lịch cũ đến giờ trong lúc đổi lịch | Slack có thể đã gửi message thường | Dừng hủy/tạo theo trạng thái mới; không coi message đã gửi là scheduled message |

Không dùng một transaction database bao quanh cả hai lời gọi Slack. Transaction có thể giữ lock lâu, nhưng không thể hoàn tác thao tác đã xảy ra ở Slack. Hãy dùng operation log/outbox và cập nhật trạng thái sau từng bước.

## Đối soát bằng `chat.scheduledMessages.list`

Khi response bị mất hoặc trạng thái trong database không chắc chắn, dùng API liệt kê scheduled messages để kiểm tra Slack đang giữ những lịch nào. Có thể lọc theo channel nếu API/SDK version hỗ trợ, sau đó phân trang bằng cursor đến khi đủ kết quả.

Đối soát nên dựa trên các dấu hiệu theo thứ tự tin cậy:

1. `scheduled_message_id` đã lưu, nếu biết ID.
2. Channel ID và thời điểm `post_at`.
3. Nội dung/phiên bản payload hoặc một correlation reference ổn định được đưa vào message theo chính sách nội dung.
4. Thời điểm tạo và lịch sử operation trong database.

So khớp bằng channel, thời điểm và text chỉ là heuristic nếu có thể tồn tại hai message giống nhau. Nếu không thể xác định chắc chắn lịch mới đã được tạo hay chưa, giữ trạng thái cần đối soát hoặc chuyển cho vận hành; không tự tạo thêm lịch với giả định rằng lần gọi trước thất bại.

Nếu lịch cũ không còn trong danh sách, cần phân biệt nó đã bị hủy hay đã đến giờ và được đăng thành message thường. Kiểm tra lịch sử conversation hoặc Events API trong phạm vi quyền cho phép để tìm message tương ứng. Không xóa hoặc gửi lại message thường chỉ dựa trên suy đoán.

## Retry an toàn và idempotency ở tầng ứng dụng

Slack không cung cấp một transaction chung hay idempotency key tổng quát cho chuỗi hủy rồi tạo lịch mới. Ứng dụng phải tạo tính idempotent cho **yêu cầu đổi lịch** bằng `operation_id` và `schedule_revision`:

- Mỗi yêu cầu đổi lịch có một `operation_id` duy nhất.
- Unique constraint ngăn tạo hai operation cho cùng lịch và revision.
- Worker claim operation bằng lock/lease trước khi gọi Slack.
- Sau mỗi bước, lưu trạng thái và ID Slack trả về.
- Retry tiếp tục cùng operation, không tạo operation mới cho cùng yêu cầu.
- Trước khi lặp lại lời gọi có kết quả không xác định, đối soát Slack.

Ví dụ pseudocode worker:

```java
public void process(RescheduleOperation operation) {
    switch (operation.status()) {
        case CANCEL_PENDING -> cancelOldAndPersist(operation);
        case CREATE_PENDING -> createNewAndPersist(operation);
        case CANCEL_OUTCOME_UNKNOWN, CREATE_OUTCOME_UNKNOWN -> reconcile(operation);
        default -> { /* Trạng thái khác không được worker này xử lý. */ }
    }
}
```

Các hàm nội bộ phải kiểm tra operation version/lease trước khi cập nhật database. Nếu worker cũ trả response sau khi lease hết hạn, nó không được ghi đè trạng thái của operation mới hơn. Lưu từng attempt với thời gian, request type, kết quả và mã lỗi đã làm sạch.

## Xử lý lịch cũ đã đến giờ trong lúc đổi lịch

Một race condition đặc biệt xảy ra khi thời điểm gửi cũ đến gần lúc người dùng đổi lịch. Trong lúc ứng dụng đang gọi hủy, Slack có thể đã chuyển scheduled message thành message thường. Lúc này `chat.deleteScheduledMessage` có thể không còn tìm thấy lịch.

Quy trình nên:

1. Kiểm tra `scheduled_at` so với clock hiện tại trước khi bắt đầu.
2. Dùng lock để tránh hai operation đổi lịch cạnh tranh.
3. Gọi hủy với timeout hữu hạn.
4. Nếu không hủy được hoặc kết quả không rõ, liệt kê scheduled messages và kiểm tra message đã đăng.
5. Nếu message cũ đã được gửi, áp dụng chính sách nghiệp vụ: giữ message đã gửi và tạo lịch mới chỉ khi người dùng thực sự yêu cầu một lần gửi khác.

Không tự động xóa message đã đăng chỉ vì người dùng đổi lịch. Hủy scheduled message chỉ tác động tới lịch chưa được gửi; xóa message thường là một thao tác khác và cần quyền, xác nhận cùng audit riêng.

## Bảo vệ nội dung, quyền và dữ liệu lịch

Bot token dùng để gọi các API schedule/delete/list cần được lưu trong secret manager và gắn với đúng Slack installation. Không ghi token, webhook URL hoặc header Authorization vào operation log. Lưu channel ID, team ID, scheduled message ID và thời điểm là metadata vận hành, nhưng vẫn cần phân quyền truy cập theo tenant.

Khi người dùng đổi lịch, xác minh họ có quyền trên schedule và recipient. Không cho phép thay channel ID tùy ý qua request nếu không qua route resolver. Nếu nội dung thay đổi cùng thời điểm, ghi rõ payload version để worker không gửi nội dung cũ vào lịch mới.

`chat.scheduleMessage` là Web API; Incoming Webhooks không cung cấp cùng quy trình quản lý scheduled message. Nếu hệ thống đang dùng webhook cho gửi tức thời, có thể dùng scheduler nội bộ để chờ tới thời điểm rồi gọi webhook, nhưng khi đó ứng dụng phải tự quản lý queue, cancel, retry, deadline và idempotency. Không nhầm lịch nội bộ với scheduled message được Slack quản lý.

## Kiểm thử quy trình đổi lịch

Kiểm thử unit và integration cần mô phỏng lỗi sau từng bước, không chỉ kiểm thử trường hợp thành công:

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Đổi lịch thành công | Lịch cũ được hủy, lịch mới có ID và `post_at` mới được lưu |
| Thời điểm mới không hợp lệ hoặc đã qua | Từ chối trước khi gọi Slack |
| Hủy lịch cũ trả lỗi quyền | Không tạo lịch mới; operation chuyển trạng thái lỗi phù hợp |
| Hủy lịch cũ thành công, tạo mới trả lỗi tạm thời | Operation giữ `CREATE_PENDING` và retry tạo mới theo chính sách |
| Hủy lịch cũ timeout | Chuyển `CANCEL_OUTCOME_UNKNOWN`, đối soát trước khi tiếp tục |
| Tạo lịch mới timeout nhưng Slack đã tạo | Reconciliation tìm lịch mới và lưu ID, không tạo thêm lịch |
| Tạo lịch mới timeout và Slack chưa tạo | Reconciliation xác nhận không có lịch rồi mới retry |
| Hai yêu cầu đổi lịch cùng lúc | Chỉ một operation/revision được xử lý |
| Lịch cũ đến giờ trong lúc hủy | Phát hiện message đã đăng; không coi nó còn là scheduled message |
| Worker chết giữa hai bước | Worker khác tiếp tục từ trạng thái đã lưu |
| Lịch mới nằm ngoài thời gian cho phép của API | Validation chặn trước khi gọi Slack |
| Route thuộc workspace khác | Resolver từ chối trước khi gọi API |

Unit test nên mock `chat.deleteScheduledMessage`, `chat.scheduleMessage` và `chat.scheduledMessages.list`, xác minh thứ tự gọi và mọi nhánh lỗi. Integration test dùng workspace thử nghiệm để tạo lịch ở thời điểm gần, hủy và tạo lại; kiểm tra lịch hiển thị trong Slack và xác nhận chỉ một lịch còn hiệu lực. Không dùng channel production cho test đổi lịch.

## Nguyên tắc triển khai

- Đổi lịch bằng `chat.deleteScheduledMessage` rồi `chat.scheduleMessage` theo thứ tự đã chọn rõ ràng.
- Lưu `scheduled_message_id`, channel ID, `post_at`, revision và operation ID.
- Xác minh lịch cũ chưa được gửi trước khi hủy.
- Xem hai API là hai thao tác độc lập; không giả định database transaction có thể rollback Slack.
- Phân biệt lỗi đã xác nhận với kết quả timeout chưa xác định.
- Dùng `chat.scheduledMessages.list` để đối soát trước khi retry thao tác tạo/hủy không rõ kết quả.
- Dùng lock/lease và revision để ngăn hai yêu cầu đổi lịch cạnh tranh.
- Không tạo lịch mới khi chưa biết lịch cũ đã hủy hay chưa, trừ khi chính sách chấp nhận duplicate.
- Không tự xóa message thường đã được gửi khi scheduled message đến hạn.
- Giữ audit trail và kiểm thử lỗi giữa hai bước, worker restart và race condition.

Quy trình hủy rồi tạo lại giúp ứng dụng Java/Spring đổi thời điểm gửi một cách có kiểm soát. Khi mỗi yêu cầu có operation ID, trạng thái được lưu sau từng bước, worker biết cách đối soát kết quả chưa xác định và route được xác minh trước khi gọi Slack, hệ thống có thể phục hồi sau lỗi giữa hai API mà không âm thầm bỏ lịch hoặc tạo nhiều thông báo trùng.
