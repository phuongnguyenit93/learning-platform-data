# Đăng ký nhận, tắt thông báo, giờ yên lặng và tùy chọn theo loại sự kiện

Một hệ thống thông báo Slack hữu ích cần cho người nhận quyền quyết định loại thông tin nào họ muốn nhận, nhận ở đâu và vào thời điểm nào. Nếu mọi sự kiện đều được gửi tới mọi người, channel sẽ nhanh chóng trở nên ồn ào; nếu người dùng chỉ có lựa chọn bật hoặc tắt toàn bộ, họ có thể bỏ lỡ cảnh báo quan trọng. Một preference center nên hỗ trợ đăng ký theo loại sự kiện, tắt từng loại, đặt giờ yên lặng theo múi giờ và chọn cách nhận như gửi ngay hoặc gom thành bản tổng hợp.

Bài học này thuộc chương **Thiết kế nội dung** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là thiết kế trải nghiệm đăng ký và quản lý tùy chọn thông báo để người dùng kiểm soát thông tin nhận được mà hệ thống vẫn bảo đảm các cảnh báo bắt buộc theo chính sách vận hành.

Sau bài học, bạn có thể:

- Thiết kế thao tác đăng ký, hủy đăng ký và tắt toàn bộ thông báo từ ứng dụng.
- Tổ chức tùy chọn theo loại sự kiện, mức độ ưu tiên và đích nhận.
- Thiết kế giờ yên lặng có múi giờ, ngày trong tuần và khoảng thời gian qua nửa đêm.
- Phân biệt quiet hours do ứng dụng quản lý với Slack Do Not Disturb.
- Tính chính sách người nhận tại thời điểm tạo và gửi notification.
- Lưu preference bền vững, xử lý thay đổi đồng thời và tránh gửi thông báo ngoài ý muốn.
- Tích hợp Slack slash command, Block Kit và modal vào Spring Boot.
- Kiểm thử unsubscribe, DST, digest, ưu tiên khẩn cấp và quyền riêng tư.

## 1. Preference center giải quyết vấn đề gì?

Một hệ thống hỗ trợ có thể phát ra nhiều loại sự kiện: ticket mới, ticket được giao, thay đổi trạng thái, cảnh báo bảo mật, sự cố production, triển khai hoàn tất và bản tổng hợp hằng ngày. Các sự kiện này không có cùng mức độ quan trọng và cũng không cần gửi cho cùng một nhóm người.

Nếu mọi người đều nhận mọi sự kiện, một nhân viên hỗ trợ có thể nhận hàng trăm message không liên quan tới công việc của họ. Nếu người dùng tắt toàn bộ bot vì quá nhiều thông báo, cảnh báo thực sự cần hành động cũng có thể bị bỏ qua.

Preference center giúp người dùng trả lời các câu hỏi cụ thể:

- Tôi muốn nhận loại sự kiện nào?
- Tôi muốn nhận ngay hay nhận theo bản tổng hợp?
- Tôi muốn nhận trong DM hay ở channel đã đăng ký?
- Trong khoảng giờ nào ứng dụng nên tạm hoãn thông báo không khẩn cấp?
- Tôi có thể tắt một loại thông báo mà vẫn giữ cảnh báo bảo mật hoặc sự cố nghiêm trọng không?
- Làm thế nào để xem lại và khôi phục các lựa chọn đã thay đổi?

Tùy chọn phải có ý nghĩa rõ ràng. Nút **Tắt thông báo** có thể có nghĩa tắt một loại sự kiện, tắt một tuyến nhận hoặc tạm dừng tất cả thông báo của ứng dụng. Không nên dùng cùng một nhãn cho các phạm vi khác nhau.

## 2. Phân biệt đăng ký sự kiện với Slack notification settings

Ứng dụng nên quản lý đăng ký sự kiện của chính nó trong database. Slack không tự biết rằng một thành viên muốn nhận `ticket_assigned` nhưng không muốn nhận `deployment_completed`; đó là chính sách của ứng dụng.

Cần phân biệt ba lớp:

| Lớp | Phạm vi | Ai quản lý |
|---|---|---|
| Subscription của ứng dụng | Loại sự kiện và tuyến nhận từ bot của ứng dụng | Người dùng hoặc quản trị viên theo policy của ứng dụng |
| Quiet hours của ứng dụng | Thời gian ứng dụng tạm hoãn thông báo không khẩn cấp | Người dùng, với giới hạn do policy quy định |
| Slack Do Not Disturb (DND) | Trạng thái DND của tài khoản Slack | Người dùng trong Slack; app chỉ tích hợp khi có quyền và được người dùng cho phép |

Ví dụ, người dùng có thể tắt `deployment_completed` trong preference center của bot nhưng vẫn nhận các thông báo khác từ Slack. Ngược lại, người dùng bật Slack DND nhưng vẫn có subscription `security_incident`; việc Slack có hiển thị notification hay không phụ thuộc cài đặt DND của tài khoản, còn ứng dụng vẫn quyết định có gửi message tới conversation hay không.

Không mô tả nút “Giờ yên lặng của bot” như thể nó thay đổi Slack DND. Nếu ứng dụng chỉ lưu lịch quiet hours riêng, nó chỉ điều khiển thời điểm bot gửi message. Muốn thay đổi DND native phải tích hợp Slack DND API và có quyền tương ứng.

## 3. Xác định danh mục sự kiện

Đừng để người dùng đăng ký theo tên class hoặc tên event nội bộ. Tạo danh mục có tên dễ hiểu, mô tả ngắn và mức độ quan trọng. Một danh mục mẫu:

| Event type | Nội dung người dùng thấy | Mức độ mặc định | Có thể tắt? |
|---|---|---|---|
| `ticket_assigned` | Ticket được giao cho bạn | Bình thường | Có |
| `ticket_status_changed` | Ticket bạn theo dõi thay đổi trạng thái | Bình thường | Có |
| `ticket_created_in_queue` | Có ticket mới trong hàng đợi của nhóm | Bình thường | Có |
| `deployment_completed` | Triển khai hoàn tất | Thông tin | Có |
| `service_degraded` | Dịch vụ bắt đầu suy giảm | Cao | Theo policy |
| `security_incident` | Có sự cố bảo mật cần xử lý | Nghiêm trọng | Có thể bị policy bắt buộc |
| `daily_digest` | Bản tổng hợp hoạt động | Tổng hợp | Có |

Mỗi event type cần có:

- Mã ổn định, không đổi khi sửa câu chữ hiển thị.
- Tên và mô tả ngắn cho preference center.
- Nhóm danh mục như `tickets`, `operations`, `security`.
- Mức độ mặc định và chính sách override.
- Kênh nhận được hỗ trợ, ví dụ DM hoặc channel nhóm.
- Quy tắc gom digest và thời hạn giữ event nếu bị hoãn.

Không tạo một event type riêng cho mỗi ticket hoặc mỗi service. `ticket_assigned` là loại sự kiện; `SUP-2041` và `payment-api` là dữ liệu của một lần phát sinh cụ thể. Danh mục ổn định giúp người dùng hiểu tùy chọn và giúp hệ thống duy trì subscription qua nhiều phiên bản.

## 4. Xác định phạm vi của từng tùy chọn

Một lựa chọn nên chỉ ảnh hưởng tới phạm vi mà người dùng hiểu được. Có thể thiết kế các mức:

1. **Theo loại sự kiện:** bật hoặc tắt `ticket_status_changed`.
2. **Theo nhóm sự kiện:** tắt toàn bộ thông báo ticket nhưng vẫn giữ security.
3. **Theo đích nhận:** không gửi vào DM nhưng vẫn gửi tới channel nhóm đã đăng ký.
4. **Theo lịch:** tạm hoãn thông báo không khẩn cấp trong giờ yên lặng.
5. **Theo hình thức:** gửi ngay, gom digest hoặc tắt.

Khi nhiều mức cùng tồn tại, cần quy tắc ưu tiên rõ ràng. Ví dụ:

| Thứ tự | Quy tắc | Ví dụ |
|---:|---|---|
| 1 | Policy bắt buộc của tổ chức | Sự cố bảo mật phải tới nhóm on-call |
| 2 | Tùy chọn tắt toàn bộ của người dùng, nếu policy cho phép | Người dùng tạm dừng mọi thông báo cá nhân |
| 3 | Override theo event type | Tắt `deployment_completed` |
| 4 | Override theo nhóm sự kiện | Tắt `tickets` nếu không có lựa chọn riêng |
| 5 | Giá trị mặc định | Sự kiện mới mặc định là digest hoặc tắt |

Đây là một thứ tự mẫu; tổ chức phải quyết định policy thực tế và giải thích nó trong giao diện. Nếu một loại sự kiện bắt buộc không thể tắt, phải nói rõ ngay bên cạnh lựa chọn. Không hiển thị nút tắt như thể có hiệu lực khi backend sẽ âm thầm bỏ qua nó.

Một lựa chọn “Tắt tất cả” không nên vô hiệu hóa các cảnh báo bắt buộc mà người dùng có nghĩa vụ nhận. Có thể đặt tên rõ hơn là **Tạm dừng thông báo cá nhân không khẩn cấp** và hiển thị ngoại lệ còn hiệu lực. Nếu policy cho phép tắt hoàn toàn, cần xác nhận phạm vi và cung cấp đường bật lại.

## 5. Chọn mặc định hợp lý

Mặc định quyết định trải nghiệm trước khi người dùng mở preference center. Nếu bật mọi loại sự kiện ngay từ đầu, người dùng dễ bị quá tải. Nếu tắt tất cả, họ không biết bot có hoạt động hay không.

Một cấu hình mặc định tham khảo:

| Nhóm | Mặc định | Lý do |
|---|---|---|
| Ticket được giao trực tiếp | Bật, gửi ngay | Người nhận cần hành động |
| Ticket đổi trạng thái | Digest hoặc chỉ khi đang theo dõi | Tránh nhiều message lặp |
| Ticket mới trong queue | Tùy vai trò hoặc digest | Không phải ai cũng xử lý mọi queue |
| Triển khai hoàn tất | Tắt hoặc digest | Thông tin thường không cần phản hồi ngay |
| Dịch vụ suy giảm | Bật cho nhóm trực | Cần phản ứng theo phân công |
| Sự cố bảo mật | Theo policy bắt buộc | Không nên phụ thuộc vào đăng ký tùy ý nếu vai trò yêu cầu nhận |

Không nên tự động đăng ký một người vào mọi channel hoặc DM chỉ vì họ đã cài app. Hãy dùng vai trò, nhóm phụ trách hoặc hành động đồng ý rõ ràng. Nếu có đăng ký tự động theo vai trò, giải thích nguồn đăng ký và cách người dùng xem lại.

Khi thêm event type mới, không nên mặc định bật cho tất cả người dùng mà không đánh giá mức độ nhiễu. Có thể dùng default theo nhóm vai trò, hoặc để `INHERIT` và hiển thị lựa chọn khi người dùng mở preference center. Dùng các mode `INHERIT`, `IMMEDIATE`, `DIGEST`, `MUTED` thay vì chỉ một boolean nếu cần kế thừa mặc định và hỗ trợ nhiều cách nhận.

## 6. Mô hình dữ liệu subscription

Subscription cần được định danh theo workspace và Slack user ID. Tên hiển thị, email hoặc username có thể thay đổi; Slack user ID ổn định hơn cho định tuyến. Nếu cùng một người tham gia nhiều workspace, mỗi installation có thể có policy và token khác nhau.

Một bảng preference mẫu:

```sql
CREATE TABLE notification_preference (
    id                  UUID PRIMARY KEY,
    workspace_id        VARCHAR(32) NOT NULL,
    slack_user_id       VARCHAR(32) NOT NULL,
    event_type          VARCHAR(100) NOT NULL,
    delivery_mode       VARCHAR(16) NOT NULL DEFAULT 'INHERIT',
    destination_mode    VARCHAR(16) NOT NULL DEFAULT 'DEFAULT',
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by          VARCHAR(32),
    version             BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_notification_preference
        UNIQUE (workspace_id, slack_user_id, event_type),
    CONSTRAINT ck_delivery_mode
        CHECK (delivery_mode IN ('INHERIT', 'IMMEDIATE', 'DIGEST', 'MUTED')),
    CONSTRAINT ck_destination_mode
        CHECK (destination_mode IN ('DEFAULT', 'DM', 'CHANNEL'))
);
```

`delivery_mode` đã biểu diễn đủ trạng thái nên không cần thêm một cột boolean `enabled`. Dùng `MUTED` khi người dùng chủ động tắt, `INHERIT` khi họ khôi phục mặc định, `IMMEDIATE` khi muốn nhận ngay và `DIGEST` khi muốn nhận theo bản tổng hợp. Cách này phân biệt rõ lựa chọn tắt với trường hợp chưa từng thay đổi preference.

Ví dụ model Java:

```java
public enum DeliveryMode {
    INHERIT,
    IMMEDIATE,
    DIGEST,
    MUTED
}

public enum DestinationMode {
    DEFAULT,
    DM,
    CHANNEL
}

public record NotificationPreference(
        String workspaceId,
        String slackUserId,
        String eventType,
        DeliveryMode deliveryMode,
        DestinationMode destinationMode,
        long version) {
}
```

Không lưu `channel_name` làm khóa chính của preference. Nếu người dùng chọn một channel cụ thể, lưu conversation ID và xác minh lại membership/quyền trước khi gửi. Nếu destination được kế thừa từ nhóm hoặc tổ chức, lưu route key và để resolver ánh xạ sang ID thực tế.

Nếu sản phẩm có nút tạm dừng mọi thông báo tùy chọn, lưu trạng thái đó riêng thay vì tạo một preference row cho mọi event type:

```sql
CREATE TABLE notification_user_settings (
    workspace_id        VARCHAR(32) NOT NULL,
    slack_user_id       VARCHAR(32) NOT NULL,
    paused_until        TIMESTAMPTZ,
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_by          VARCHAR(32),
    version             BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (workspace_id, slack_user_id)
);
```

`paused_until` là thời điểm kết thúc tạm dừng theo UTC; `NULL` nghĩa là không tạm dừng. Khi đánh giá event, policy bắt buộc của tổ chức được xét trước. Nếu event không bắt buộc và `paused_until` vẫn ở tương lai, trả `SUPPRESSED`. Không dùng trường này để thay thế lịch quiet hours lặp theo tuần.

## 7. Mô hình giờ yên lặng

Quiet hours là khoảng thời gian ứng dụng không gửi thông báo không khẩn cấp tới người dùng. Người dùng cần chọn:

- Bật hoặc tắt quiet hours.
- Giờ bắt đầu và kết thúc.
- Ngày áp dụng trong tuần.
- Múi giờ IANA, ví dụ `Asia/Ho_Chi_Minh` hoặc `Europe/London`.
- Cách xử lý sự kiện trong khoảng yên lặng: gom digest, gửi sau giờ yên lặng hoặc bỏ qua theo loại sự kiện.

Ví dụ, một người chọn giờ yên lặng từ 22:00 đến 07:00 theo `Asia/Ho_Chi_Minh`, từ thứ Hai đến thứ Sáu. Một cảnh báo ticket thông thường phát sinh lúc 23:15 được đưa vào digest sáng hôm sau; cảnh báo production mức nghiêm trọng có thể đi theo policy on-call đã công bố.

Schema gợi ý:

```sql
CREATE TABLE notification_quiet_hours (
    id                  UUID PRIMARY KEY,
    workspace_id        VARCHAR(32) NOT NULL,
    slack_user_id       VARCHAR(32) NOT NULL,
    enabled             BOOLEAN NOT NULL DEFAULT false,
    start_local_time    TIME NOT NULL,
    end_local_time      TIME NOT NULL,
    timezone_id         VARCHAR(64) NOT NULL,
    days_of_week        SMALLINT[] NOT NULL,
    quiet_action        VARCHAR(16) NOT NULL DEFAULT 'DIGEST',
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    version             BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT uq_notification_quiet_hours
        UNIQUE (workspace_id, slack_user_id),
    CONSTRAINT ck_quiet_action
        CHECK (quiet_action IN ('DIGEST', 'DEFER', 'DROP'))
);
```

`days_of_week` cần quy ước rõ, ví dụ ISO-8601: thứ Hai là 1 đến Chủ nhật là 7. Nếu cần nhiều khoảng quiet hours mỗi ngày, thay unique constraint bằng một bảng lịch có nhiều interval và quy tắc không cho các khoảng chồng lấn.

Lưu timezone ID, không chỉ lưu UTC offset như `+07:00`. Offset không thể mô tả thay đổi giờ mùa hè của các vùng có DST. Với `Asia/Ho_Chi_Minh`, giờ địa phương hiện không đổi theo DST; tuy nhiên, người dùng có thể đổi nơi làm việc hoặc lịch timezone, vì vậy lưu IANA zone vẫn là lựa chọn đúng.

## 8. Tính quiet hours qua nửa đêm và DST

Khoảng quiet hours có thể bắt đầu một ngày và kết thúc ngày tiếp theo. Ví dụ 22:00–07:00 phải được hiểu là:

- Từ 22:00 tới 23:59:59 của ngày đang xét.
- Từ 00:00 tới trước 07:00 của ngày kế tiếp.

Không chỉ so sánh `now.toLocalTime()` giữa start và end vì biểu thức đó sai khi khoảng thời gian qua nửa đêm. Cần xét ngày bắt đầu của interval. Nếu thời điểm hiện tại trước giờ kết thúc buổi sáng, quiet interval có thể đã bắt đầu từ ngày hôm trước.

Java `ZoneId` và `ZonedDateTime` giúp xử lý múi giờ và DST. Không tự cộng cố định 24 giờ để tìm “ngày mai” trong một timezone có DST; một ngày địa phương có thể dài 23 hoặc 25 giờ.

Ví dụ hàm kiểm tra một khoảng qua nửa đêm:

```java
import java.time.DayOfWeek;
import java.time.LocalTime;
import java.time.ZonedDateTime;
import java.util.Set;

public record QuietSchedule(
        LocalTime start,
        LocalTime end,
        Set<DayOfWeek> startDays) {
}

public final class QuietHoursEvaluator {
    private QuietHoursEvaluator() {}

    public static boolean isQuietNow(
            ZonedDateTime now,
            QuietSchedule schedule) {

        LocalTime time = now.toLocalTime();
        DayOfWeek today = now.getDayOfWeek();

        if (schedule.start().equals(schedule.end())) {
            // Quy ước start == end là không có khoảng quiet hours.
            return false;
        }

        if (schedule.start().isBefore(schedule.end())) {
            return schedule.startDays().contains(today)
                    && !time.isBefore(schedule.start())
                    && time.isBefore(schedule.end());
        }

        // Khoảng qua nửa đêm: 22:00 -> 07:00.
        if (!time.isBefore(schedule.start())) {
            return schedule.startDays().contains(today);
        }

        if (time.isBefore(schedule.end())) {
            DayOfWeek previousDay = today.minus(1);
            return schedule.startDays().contains(previousDay);
        }

        return false;
    }
}
```

Đoạn code dùng `startDays` để chỉ ngày bắt đầu của interval. Ví dụ lịch thứ Hai tới thứ Sáu, 22:00–07:00: khoảng bắt đầu lúc 22:00 thứ Sáu sẽ tiếp tục tới 07:00 thứ Bảy, dù thứ Bảy không nằm trong `startDays`.

Khi DST bắt đầu, một số giờ địa phương có thể không tồn tại; khi DST kết thúc, một giờ địa phương có thể xuất hiện hai lần. Hãy để `ZoneRules`/`ZonedDateTime` quyết định cách ánh xạ local time sang instant và định nghĩa rõ chính sách cho giờ không tồn tại hoặc bị lặp. Với lịch quiet hours, cách thực tế là tính khoảng kế tiếp theo timezone người dùng, chuyển thành instant UTC để lưu `next_allowed_at`, rồi tính lại khi lịch hoặc timezone thay đổi.

Không lưu sẵn một UTC offset cố định cho toàn bộ năm. Khi người dùng đổi timezone, tính lại các lần gửi digest và `next_allowed_at` từ lịch địa phương mới.

## 9. Chọn cách xử lý sự kiện trong giờ yên lặng

Quiet hours không nhất thiết có nghĩa bỏ sự kiện. Nên có ít nhất ba hành động:

| Hành động | Ý nghĩa | Phù hợp với |
|---|---|---|
| `DIGEST` | Giữ sự kiện và gom vào bản tổng hợp tiếp theo | Ticket thay đổi, triển khai hoàn tất, thông tin không khẩn cấp |
| `DEFER` | Giữ sự kiện và gửi riêng sau khi quiet hours kết thúc | Công việc cần người nhận biết nhưng không cần ngay trong đêm |
| `DROP` | Không gửi cho người dùng này | Sự kiện tùy chọn, người dùng đã tắt loại đó |

Không dùng `DROP` cho sự kiện chỉ vì nó phát sinh trong giờ yên lặng nếu người dùng mong nhận bản tổng hợp. `DROP` là bỏ hẳn khỏi delivery của người dùng; nếu vẫn cần audit, lưu quyết định suppression trong log giao nhận mà không lưu nội dung nhạy cảm không cần thiết.

Sự kiện mức nghiêm trọng cần có policy riêng. Ví dụ, `security_incident` có thể bỏ qua quiet hours đối với nhóm on-call, trong khi cùng loại thông báo gửi cho người theo dõi không trực có thể được gom digest. Không nên áp dụng một ngoại lệ chung cho mọi người nhận. Ngoại lệ cần dựa trên vai trò hoặc lịch trực đã xác thực, không dựa vào việc người dùng đã bật một checkbox “cho phép khẩn cấp”.

Nếu một sự kiện bị hoãn, cần giới hạn tuổi tối đa. Một cảnh báo `service_degraded` đã được khôi phục trước buổi sáng có thể không còn hữu ích dưới dạng message riêng. Khi đó, digest nên ghi nhận thời điểm bắt đầu, kết thúc và trạng thái cuối, thay vì gửi cảnh báo cũ như thể sự cố vẫn đang diễn ra.

## 10. Phân biệt giờ yên lặng của app với Slack DND API

Slack có API quản lý trạng thái Do Not Disturb của tài khoản, nhưng đây là chức năng riêng với subscription của ứng dụng:

| API | Scope | Mục đích |
|---|---|---|
| `dnd.info` | `dnd:read` trên bot token hoặc user token | Đọc trạng thái DND của user; có thể chỉ định user và team theo yêu cầu |
| `dnd.setSnooze` | `dnd:write` trên user token | Bật hoặc đổi thời lượng snooze DND cho chính user đang xác thực |

`dnd.setSnooze` nhận `num_minutes`, tức số phút tính từ thời điểm hiện tại. Đây là snooze DND của tài khoản Slack, không phải một lịch lặp theo ngày trong tuần và không thể dùng để lưu preference theo event type. API yêu cầu user token có `dnd:write`; không dùng bot token để tự ý thay đổi DND của thành viên.

`dnd.info` dùng `dnd:read`; các trường snooze chỉ hiển thị khi user được truy vấn cũng là user hiện tại của token. Vì vậy, không giả định bot có thể đọc toàn bộ trạng thái snooze của mọi thành viên để thay thế preference center.

Nếu tích hợp DND native, hãy để người dùng chủ động bấm một hành động rõ ràng như **Tạm bật Slack DND trong 60 phút**, giải thích rằng thao tác này thay đổi cài đặt Slack của chính họ và yêu cầu OAuth user scope phù hợp. Không tự bật DND khi họ chọn quiet hours của bot. Nếu người dùng chỉ muốn ngừng nhận một loại sự kiện, hãy lưu `MUTED` cho event type đó trong database của ứng dụng.

## 11. Giao diện đăng ký trong Slack

Có thể cho người dùng quản lý preference bằng slash command, shortcut, tab Home hoặc message có nút. Một thiết kế đơn giản:

```text
/notifications
  -> mở preference center
  -> chọn danh mục
  -> bật/tắt event type
  -> chọn gửi ngay hoặc digest
  -> chọn quiet hours và timezone
  -> Save
```

Một Block Kit modal có thể hiển thị danh mục và trạng thái hiện tại. Ví dụ nội dung:

```text
Thông báo của bạn

Tickets
  [x] Ticket được giao cho tôi
  [ ] Mọi thay đổi trạng thái ticket
  [x] Ticket mới trong queue của tôi

Operations
  [x] Dịch vụ suy giảm
  [ ] Triển khai hoàn tất

Giờ yên lặng
  [x] Bật
  Từ 22:00 đến 07:00
  Múi giờ: Asia/Ho_Chi_Minh
  Khi yên lặng: Gom digest

                 [Lưu tùy chọn]
```

Đây là bản phác thảo nội dung; trong Block Kit thực tế, dùng input element phù hợp như checkbox group, radio button, time picker hoặc select menu. Modal nên hiển thị trạng thái hiện tại để người dùng biết mình đang thay đổi điều gì. Nút Save chỉ bật khi dữ liệu hợp lệ hoặc có thay đổi.

Khi người dùng thay đổi tùy chọn từ button hoặc modal, Slack gửi interaction payload tới Request URL. Backend cần xác minh chữ ký Slack, kiểm tra `team_id` và `user.id`, rồi acknowledge HTTP 200 trong vòng 3 giây. Xử lý lưu database nên ngắn; nếu cần công việc dài, acknowledge trước rồi đưa tác vụ vào hàng đợi. Không coi payload là dữ liệu đáng tin cậy trước khi xác minh chữ ký.

Sau khi lưu, trả confirmation cho chính người dùng. Có thể dùng response URL hoặc ephemeral response khi phù hợp với ngữ cảnh tương tác, nhưng ephemeral message không được bảo đảm giao tới người dùng, có thể biến mất khi session kết thúc và không phải bản ghi preference. Trạng thái chuẩn phải nằm trong database để người dùng mở lại modal thấy lựa chọn đã lưu.

## 12. Xử lý unsubscribe và thay đổi preference

Hủy đăng ký phải đơn giản như đăng ký. Người dùng nên có thể:

- Tắt một event type ngay trong message bằng nút **Tắt loại thông báo này**.
- Mở preference center để xem các loại đang bật.
- Dùng slash command như `/notifications mute ticket_status_changed`.
- Tạm dừng thông báo không khẩn cấp trong một khoảng thời gian.
- Khôi phục về mặc định thay vì phải bật từng loại thủ công.

Khi người dùng nhấn tắt từ một message, payload cần mang event type và context đủ để định danh subscription. Backend vẫn phải xác minh user và workspace từ interaction payload; không tin `value` của button như quyền truy cập. Sau khi cập nhật, xác nhận rõ phạm vi: “Đã tắt thông báo Ticket thay đổi trạng thái cho bạn trong workspace này”.

Không gửi một message công khai trong channel để thông báo người dùng đã unsubscribe nếu hành động đó làm lộ preference cá nhân. Dùng confirmation riêng tư, ví dụ response ephemeral trong ngữ cảnh tương tác hoặc một view trong Home tab. Nếu người dùng tắt thông báo trong DM, confirmation có thể trả về cùng DM theo policy của ứng dụng.

Khi thay đổi preference, tăng `version` hoặc ghi audit event để worker đang xử lý có thể nhận ra lựa chọn mới. Một delivery đã nằm trong queue nên được đánh giá lại tại thời điểm dispatch. Nếu user vừa unsubscribe sau khi event được tạo nhưng trước khi worker gửi, worker cần kiểm tra preference mới nhất và chuyển delivery thành `SUPPRESSED` hoặc `MUTED` theo policy. Điều này tránh gửi message muộn sau khi người dùng đã tắt.

Với message đã gửi trước khi unsubscribe, việc tắt subscription không xóa message cũ và không thu hồi thông báo đã được Slack hiển thị. Giao diện cần nói rõ thay đổi có hiệu lực cho các sự kiện gửi sau thời điểm cập nhật.

## 13. Xử lý subscription ở tầng Java/Spring

Nên tách thao tác đọc/ghi preference khỏi logic tạo message. Một service có thể trả về quyết định giao nhận đã được tính theo policy:

```java
public enum NotificationDecision {
    SEND_NOW,
    ADD_TO_DIGEST,
    DEFER,
    SUPPRESSED
}

public record RecipientContext(
        String workspaceId,
        String slackUserId,
        String eventType,
        String destinationKey,
        String timezoneId) {
}

public record PreferenceDecision(
        NotificationDecision decision,
        String reason,
        long preferenceVersion) {
}
```

Service đánh giá policy:

```java
import java.time.Clock;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import org.springframework.stereotype.Service;

@Service
public class NotificationPreferenceService {
    private final PreferenceRepository preferences;
    private final QuietHoursRepository quietHours;
    private final UserNotificationSettingsRepository userSettings;
    private final EventPolicyRegistry policies;
    private final Clock clock;

    public NotificationPreferenceService(
            PreferenceRepository preferences,
            QuietHoursRepository quietHours,
            UserNotificationSettingsRepository userSettings,
            EventPolicyRegistry policies,
            Clock clock) {
        this.preferences = preferences;
        this.quietHours = quietHours;
        this.userSettings = userSettings;
        this.policies = policies;
        this.clock = clock;
    }

    public PreferenceDecision evaluate(RecipientContext recipient) {
        EventPolicy policy = policies.require(recipient.eventType());

        if (!policy.isRecipientEligible(recipient)) {
            return new PreferenceDecision(
                    NotificationDecision.SUPPRESSED,
                    "recipient_not_eligible", 0);
        }

        boolean requiredDelivery = policy.requiresDelivery();
        if (!requiredDelivery && userSettings.find(
                recipient.workspaceId(), recipient.slackUserId())
                .map(settings -> settings.pausedUntil() != null
                        && settings.pausedUntil().isAfter(clock.instant()))
                .orElse(false)) {
            return new PreferenceDecision(
                    NotificationDecision.SUPPRESSED,
                    "user_paused_optional_notifications", 0);
        }

        NotificationPreference preference = preferences.find(
                recipient.workspaceId(),
                recipient.slackUserId(),
                recipient.eventType()).orElse(null);

        long version = preference == null ? 0 : preference.version();
        DeliveryMode selectedMode = preference == null
                ? DeliveryMode.INHERIT : preference.deliveryMode();
        DeliveryMode mode = requiredDelivery
                ? DeliveryMode.IMMEDIATE
                : (selectedMode == DeliveryMode.INHERIT
                        ? policy.defaultMode() : selectedMode);

        if (mode == DeliveryMode.MUTED) {
            return new PreferenceDecision(
                    NotificationDecision.SUPPRESSED,
                    "user_muted_event_type", version);
        }

        if (mode == DeliveryMode.DIGEST) {
            return new PreferenceDecision(
                    NotificationDecision.ADD_TO_DIGEST,
                    "user_selected_digest", version);
        }

        QuietHoursSchedule schedule = quietHours.find(
                recipient.workspaceId(), recipient.slackUserId()).orElse(null);

        if (schedule != null && schedule.enabled()
                && !policy.bypassQuietHours()) {
            ZoneId zone = ZoneId.of(schedule.timezoneId());
            ZonedDateTime now = clock.instant().atZone(zone);
            if (QuietHoursEvaluator.isQuietNow(now, schedule.toEvaluatorSchedule())) {
                return switch (schedule.quietAction()) {
                    case DIGEST -> new PreferenceDecision(
                            NotificationDecision.ADD_TO_DIGEST,
                            "quiet_hours_digest", version);
                    case DEFER -> new PreferenceDecision(
                            NotificationDecision.DEFER,
                            "quiet_hours_defer", version);
                    case DROP -> requiredDelivery
                            ? new PreferenceDecision(
                                    NotificationDecision.DEFER,
                                    "required_delivery_deferred", version)
                            : new PreferenceDecision(
                                    NotificationDecision.SUPPRESSED,
                                    "quiet_hours_drop", version);
                };
            }
        }

        return new PreferenceDecision(
                NotificationDecision.SEND_NOW,
                "preference_allows_delivery", version);
    }
}
```

Các interface như `PreferenceRepository`, `QuietHoursRepository`, `UserNotificationSettingsRepository`, `EventPolicyRegistry` và `EventPolicy` thuộc ứng dụng minh họa. `EventPolicy.defaultMode()` phải trả về một mode đã được giải quyết như `IMMEDIATE`, `DIGEST` hoặc `MUTED`, không trả `INHERIT`. Trong triển khai thật, cần quyết định thứ tự precedence đầy đủ giữa policy tổ chức, role, event type, người dùng và quiet hours. Đoạn code nhấn mạnh việc trả một quyết định rõ ràng; nó không tự gửi Slack hoặc giữ transaction mở trong lúc gọi mạng.

Nếu mode là `INHERIT`, service dùng default từ `EventPolicy`. Nếu mode là `IMMEDIATE`, service tiếp tục xét quiet hours. Nếu mode là `DIGEST`, service đưa event vào digest queue. Nếu mode là `MUTED`, service suppress event tùy chọn. `requiresDelivery()` biểu diễn sự kiện người nhận bắt buộc phải nhận và ghi đè lựa chọn mute/digest; nếu quiet hours đang bật, policy có thể hoãn tới sau giờ yên lặng nhưng không được bỏ event. `bypassQuietHours()` dành cho cảnh báo phải gửi ngay cả trong quiet hours. Hai policy này cần được cấu hình nhất quán và hiển thị rõ trong preference center.

## 14. Xử lý sự kiện đã xếp hàng và digest

Subscription có thể thay đổi giữa lúc event phát sinh và lúc worker gửi. Vì vậy, nên lưu `event_id`, event type, recipient ID và thời điểm tạo trong delivery job; trước khi dispatch, worker đọc lại preference hiện tại hoặc xác minh `preferenceVersion` chưa thay đổi.

Một digest job có thể gom các sự kiện theo:

- Workspace và Slack user ID.
- Danh mục hoặc event type.
- Khoảng thời gian digest, ví dụ mỗi sáng lúc 08:00.
- Timezone của người nhận.
- Số lượng tối đa item và thời gian giữ tối đa.

Không gom các sự kiện nhạy cảm hoặc cần hành động khẩn cấp vào digest chỉ để giảm số message. Digest nên tóm tắt trạng thái hiện tại, loại bỏ bản ghi đã đóng hoặc đã được supersede và giới hạn số mục để người nhận có thể đọc nhanh.

Ví dụ nội dung digest:

```text
Tổng hợp hỗ trợ — 08:00, Asia/Ho_Chi_Minh

• 3 ticket mới trong queue của bạn
• 2 ticket được giao trực tiếp
• 1 ticket đổi trạng thái sang Waiting for customer

Mở dashboard để xem chi tiết.
```

Nếu người dùng tắt một loại sự kiện trong lúc event đang nằm trong digest, bỏ loại đó khỏi bản tổng hợp kế tiếp. Nếu một ticket đã được đóng, digest không nên gửi một cảnh báo “ticket đang chờ xử lý” cũ. Dùng dữ liệu snapshot cho lịch sử, nhưng đọc trạng thái mới nhất khi nội dung phụ thuộc vào trạng thái hiện tại.

## 15. Tránh spam và bảo đảm người dùng có thể kiểm soát

Preference center không tự giải quyết mọi vấn đề về độ nhiễu. Cần kết hợp với chính sách nội dung và delivery:

- Gộp các thay đổi liên tiếp của cùng một ticket trong một khoảng thời gian ngắn.
- Chỉ gửi khi trạng thái có ý nghĩa thay đổi, không gửi mỗi lần một trường không quan trọng được cập nhật.
- Dùng thread cho các cập nhật tiếp theo của cùng sự cố khi đã có message gốc.
- Dùng digest cho thông tin tổng hợp và sự kiện không cần phản hồi ngay.
- Áp dụng cooldown theo event key để tránh lặp cùng một cảnh báo.
- Cho phép mute một event type ngay từ message, nhưng xác nhận rõ phạm vi.
- Đưa link preference center vào footer hoặc context của bot để người dùng luôn tìm lại được.
- Không gửi lại lời mời đăng ký sau mỗi lần người dùng từ chối.

Một nút “Tắt thông báo này” nên xác định rõ đó là tắt event type, tắt riêng nguồn sự kiện hay tắt một tuyến. Ví dụ, tắt thông báo cho `INC-2026-0042` có thể chỉ mute sự cố đó; tắt `service_degraded` sẽ ảnh hưởng tất cả sự cố cùng loại. Hai thao tác cần nhãn khác nhau.

## 16. Quyền riêng tư và audit preference

Preference là dữ liệu gắn với một người dùng và có thể tiết lộ vai trò, lịch làm việc hoặc sở thích nhận thông tin. Chỉ lưu dữ liệu cần thiết:

- Workspace ID và Slack user ID.
- Event type và delivery mode.
- Timezone, khoảng giờ và ngày quiet hours.
- Destination mode hoặc conversation ID khi người dùng đã chọn.
- Thời điểm cập nhật, phiên bản và nguồn thay đổi.

Không cần lưu email hoặc tên hiển thị nếu Slack user ID và workspace ID đã đủ để định tuyến. Nếu có audit log, lưu ai thay đổi, thay đổi gì và khi nào; tránh ghi toàn bộ interaction payload hoặc response URL. `response_url` là URL có khả năng phản hồi message, không phải dữ liệu preference và không nên lưu lâu dài.

Nếu quản trị viên đặt policy bắt buộc, lưu nguồn policy và hiển thị rõ trong preference center. Không âm thầm ghi đè lựa chọn người dùng mà không giải thích. Nếu tổ chức có yêu cầu xóa dữ liệu, cần có quy trình xóa hoặc ẩn danh preference theo chính sách lưu trữ và audit.

## 17. Kiểm thử subscription, quiet hours và thay đổi lịch

Kiểm thử cần bao gồm hành vi người dùng và các trường hợp thời gian khó.

| Trường hợp | Kết quả mong đợi |
|---|---|
| Người dùng đăng ký `ticket_assigned` | Lưu `IMMEDIATE` hoặc mode đã chọn cho đúng workspace/user/event type |
| Người dùng tắt `deployment_completed` | Chỉ event type đó bị `MUTED` |
| Người dùng khôi phục mặc định | Xóa override hoặc đặt `INHERIT` |
| Người dùng tắt tất cả thông báo tùy chọn | Các event type không bắt buộc bị suppress theo policy |
| Event bắt buộc phát sinh | Được xử lý theo policy đã công bố, không bị mute tùy chọn làm mất |
| Quiet hours 22:00–07:00 | Thời điểm 23:00 và 06:00 thuộc quiet; 07:00 không thuộc quiet |
| Lịch áp dụng thứ Hai–thứ Sáu | Quiet bắt đầu tối thứ Sáu tiếp tục tới sáng thứ Bảy |
| Người dùng đổi timezone | Tính lại `next_allowed_at` theo timezone mới |
| DST tạo giờ địa phương không tồn tại | Áp dụng chính sách ZoneRules đã định nghĩa, không crash |
| DST tạo giờ địa phương lặp | Chỉ tạo một lần digest theo instant/idempotency key |
| Unsubscribe sau khi event đã vào queue | Worker kiểm tra preference mới và suppress trước dispatch |
| Hai lần bấm Save cùng lúc | Optimistic locking/version ngăn ghi đè âm thầm |
| Interaction payload sai chữ ký | Từ chối, không thay đổi preference |
| Handler xử lý quá 3 giây | ACK ngay và chuyển công việc dài sang queue |
| Digest chứa event đã supersede | Loại bỏ hoặc cập nhật theo trạng thái hiện tại |

Dùng `Clock` có thể thay thế trong unit test để kiểm tra quiet hours mà không phụ thuộc đồng hồ máy. Dùng timezone database thật trong test cho các vùng có DST, không chỉ kiểm thử `Asia/Ho_Chi_Minh`. Integration test Slack nên dùng workspace thử nghiệm để xác nhận modal, button và slash command; unit test vẫn phải bao phủ logic policy và persistence.

## 18. Ví dụ luồng hoàn chỉnh

Một nhân viên hỗ trợ mở `/notifications`. App gửi modal thể hiện danh mục hiện tại. Người dùng bật `ticket_assigned`, chọn digest cho `ticket_status_changed`, tắt `deployment_completed` và đặt quiet hours 22:00–07:00 theo `Asia/Ho_Chi_Minh`.

Backend nhận `view_submission`, xác minh chữ ký Slack, kiểm tra workspace và user ID, validate thời gian cùng timezone, rồi lưu preference trong transaction ngắn. App acknowledge tương tác trong thời hạn Slack yêu cầu và trả confirmation riêng tư. Database lưu subscription; không gọi `dnd.setSnooze` vì người dùng chỉ thay đổi lịch thông báo của bot.

Khi ticket được giao trực tiếp, notification policy trả `SEND_NOW` và worker gửi DM hoặc route đã chọn. Khi ticket đổi trạng thái lúc 23:30, policy trả `ADD_TO_DIGEST`; event được gom vào bản tổng hợp sáng hôm sau. Khi triển khai hoàn tất, event bị suppress vì người dùng đã mute loại đó. Nếu sự cố bảo mật nghiêm trọng phát sinh, policy tổ chức xác định nhóm on-call bắt buộc nhận; preference center hiển thị rõ ngoại lệ này.

Nếu người dùng tắt `ticket_assigned` sau khi một delivery đã vào queue nhưng trước khi worker gửi, worker đọc preference mới nhất và suppress delivery. Các message đã gửi trước khi thay đổi vẫn còn trong Slack; unsubscribe chỉ điều khiển các lần gửi tiếp theo. Người dùng có thể mở lại preference center bất cứ lúc nào để xem trạng thái đã lưu và khôi phục mặc định.

## Tài liệu tham khảo

- [Slack: Handling user interaction](https://docs.slack.dev/interactivity/handling-user-interaction/)
- [Slack: `dnd.info`](https://docs.slack.dev/reference/methods/dnd.info/)
- [Slack: `dnd.setSnooze`](https://docs.slack.dev/reference/methods/dnd.setSnooze/)
- [Slack: `chat.postEphemeral`](https://docs.slack.dev/reference/methods/chat.postEphemeral/)
- [Slack: Block Kit](https://docs.slack.dev/block-kit/)
- [Java: `ZoneId`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/ZoneId.html)
- [Java: `ZonedDateTime`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/ZonedDateTime.html)

## Kết luận

Preference center nên cho người dùng đăng ký hoặc tắt từng loại sự kiện, chọn gửi ngay hay digest và đặt quiet hours theo múi giờ cùng ngày trong tuần. Subscription và quiet hours của ứng dụng phải được lưu trong database và áp dụng ở thời điểm dispatch; chúng không tự thay đổi Slack DND. Nếu tích hợp DND native, chỉ thực hiện theo hành động rõ ràng của người dùng với user scope phù hợp. Xử lý đúng precedence, timezone, DST, unsubscribe và event đang nằm trong queue giúp bot gửi đúng thông tin vào đúng thời điểm mà vẫn tôn trọng lựa chọn của người nhận.
