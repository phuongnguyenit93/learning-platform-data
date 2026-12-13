# post_at, Unix timestamp và chuyển đổi múi giờ

Slack Web API lên lịch gửi message bằng method `chat.scheduleMessage`. Tham số `post_at` là Unix timestamp tính bằng **giây** kể từ `1970-01-01T00:00:00Z` (UTC). Slack không nhận một giờ địa phương kèm tên múi giờ trong tham số này; ứng dụng Java/Spring phải chuyển thời điểm người dùng chọn thành một instant tuyệt đối trước khi gọi API.

Đây là điểm dễ gây lỗi khi ứng dụng phục vụ người dùng ở nhiều múi giờ. `2026-12-14 09:00` chưa phải một thời điểm duy nhất nếu thiếu múi giờ. Cùng một giờ trên đồng hồ có thể tương ứng với các instant UTC khác nhau. Hãy yêu cầu múi giờ IANA rõ ràng, chuyển sang `Instant`, rồi dùng `Instant.getEpochSecond()` để tạo `post_at`. Không dùng epoch milliseconds, giờ mặc định của server hoặc tự gắn `UTC` cho một giờ địa phương.

## 1. `post_at` là Unix timestamp tính bằng giây

`chat.scheduleMessage` nhận `channel`, `post_at` và nội dung message. `post_at` là số nguyên biểu diễn giây tính từ Unix epoch theo UTC.

| Giá trị | Ý nghĩa | Có dùng trực tiếp cho `post_at`? |
|---|---|---|
| `Instant` | Một thời điểm tuyệt đối trên timeline UTC | Chuyển bằng `getEpochSecond()` |
| Unix epoch seconds | Số giây kể từ `1970-01-01T00:00:00Z` | Có |
| Unix epoch milliseconds | Số mili giây kể từ Unix epoch | Không; chia đổi sai đơn vị sẽ tạo thời điểm sai rất xa |
| `LocalDateTime` | Ngày giờ trên đồng hồ, chưa có múi giờ/offset | Không; phải xác định zone trước |
| `ZonedDateTime` | Ngày giờ gắn với `ZoneId` và offset cụ thể | Chuyển sang `Instant`, rồi lấy epoch seconds |
| Chuỗi ISO-8601 | Cách biểu diễn ngày giờ, có thể có offset hoặc zone riêng | Parse theo đúng thông tin zone/offset rồi chuyển sang `Instant` |

Ví dụ một thời điểm UTC:

```java
Instant instant = Instant.parse("2026-12-14T02:00:00Z");
long postAt = instant.getEpochSecond();
```

Không dùng `instant.toEpochMilli()` cho `post_at`. `toEpochMilli()` trả số mili giây, thường có 13 chữ số ở các thời điểm hiện đại; Slack cần số giây, thường có 10 chữ số. Không tự chia hoặc nhân số timestamp nếu có thể dùng API thời gian của Java để giữ đúng đơn vị.

## 2. Vì sao phải chuyển múi giờ trước khi gọi Slack?

Slack nhận một thời điểm tuyệt đối. Múi giờ chỉ cần thiết ở bước diễn giải lựa chọn của người dùng. Sau khi chuyển sang `Instant`, giá trị đó không còn phụ thuộc múi giờ hiển thị.

Ví dụ người dùng chọn 09:00 tại Việt Nam:

```text
Giờ người dùng chọn: 2026-12-14 09:00
Múi giờ:             Asia/Ho_Chi_Minh
Thời điểm UTC:       2026-12-14T02:00:00Z
post_at:             Instant.getEpochSecond()
```

Ứng dụng gửi cùng một `post_at` dù server chạy ở Việt Nam, Singapore hay một vùng UTC khác. Slack sẽ đăng message tại đúng instant đó; Slack client của mỗi người có thể hiển thị theo múi giờ cá nhân.

### `LocalDateTime` không có múi giờ

`LocalDateTime` chỉ chứa năm, tháng, ngày, giờ, phút, giây và phần nano. Nó không cho biết đó là giờ ở Việt Nam, London hay New York. Vì vậy, không thể chuyển một `LocalDateTime` sang Unix timestamp chính xác nếu chưa có `ZoneId` hoặc `ZoneOffset`.

Đoạn code sau không đúng nếu `localTime` là giờ địa phương của người dùng:

```java
long postAt = localTime.toEpochSecond(ZoneOffset.UTC);
```

Code trên khẳng định giờ người dùng nhập là UTC. Nếu người dùng chọn giờ Việt Nam, kết quả sẽ lệch 7 giờ. Chỉ dùng `ZoneOffset.UTC` khi dữ liệu đầu vào thực sự được định nghĩa là UTC.

## 3. Dùng `ZoneId` thay cho offset cố định

Java Time cung cấp `ZoneId` để biểu diễn múi giờ theo tên IANA, ví dụ:

| Khu vực | `ZoneId` |
|---|---|
| Việt Nam | `Asia/Ho_Chi_Minh` |
| Singapore | `Asia/Singapore` |
| Nhật Bản | `Asia/Tokyo` |
| London | `Europe/London` |
| New York | `America/New_York` |
| UTC | `UTC` |

Không nên lưu múi giờ chỉ dưới dạng offset cố định như `+07:00` nếu nghiệp vụ cần lịch theo giờ địa phương dài hạn. Offset không chứa quy tắc lịch sử hoặc quy tắc giờ mùa hè (DST). `ZoneId` như `Europe/London` hoặc `America/New_York` mang theo bộ quy tắc thay đổi offset theo ngày.

Ví dụ chuyển một giờ địa phương thông thường:

```java
LocalDateTime localDateTime = LocalDateTime.of(2026, 12, 14, 9, 0);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

ZonedDateTime zonedDateTime = localDateTime.atZone(zone);
Instant instant = zonedDateTime.toInstant();
long postAt = instant.getEpochSecond();
```

Với thời điểm không nằm trong vùng chuyển đổi DST, `atZone(zone)` là cách chuyển đổi ngắn gọn. Tuy nhiên, ở những múi giờ có DST, một giờ địa phương có thể không tồn tại hoặc xuất hiện hai lần. Với lịch quan trọng, hãy xử lý hai trường hợp đó một cách tường minh thay vì phụ thuộc hành vi mặc định của API.

## 4. Xử lý DST: giờ không tồn tại và giờ xuất hiện hai lần

Một số vùng thay đổi đồng hồ theo mùa. Khi chuyển sang giờ mùa hè, đồng hồ có thể nhảy qua một khoảng thời gian; khi quay lại giờ chuẩn, một khoảng thời gian có thể xuất hiện hai lần.

### DST gap: giờ địa phương không tồn tại

Ví dụ tại một vùng có DST, đồng hồ có thể nhảy từ 01:59 lên 03:00. Khi đó, giờ 02:30 trong ngày chuyển đổi không tồn tại. Nếu ứng dụng tự động chuyển giờ này sang một instant khác mà không báo người dùng, lịch có thể được gửi vào thời điểm họ không mong muốn.

Chính sách an toàn là phát hiện giờ không hợp lệ và yêu cầu người dùng chọn một giờ tồn tại. Nếu sản phẩm muốn tự điều chỉnh sang thời gian kế tiếp hợp lệ, phải thông báo rõ quy tắc đó và lưu lại giờ thực tế đã chọn.

### DST overlap: giờ địa phương xuất hiện hai lần

Khi đồng hồ lùi lại, ví dụ 01:30 có thể xảy ra hai lần với hai offset khác nhau. Chỉ có `LocalDateTime` và `ZoneId` vẫn chưa đủ để chọn một instant duy nhất.

Hãy yêu cầu lựa chọn offset hợp lệ, chẳng hạn lần thứ nhất hoặc lần thứ hai. Không để ứng dụng ngầm chọn một offset mà người dùng không biết nếu lịch có ý nghĩa quan trọng.

### Kiểm tra bằng `ZoneRules`

`ZoneRules.getValidOffsets(localDateTime)` trả về:

- Danh sách rỗng: giờ địa phương nằm trong DST gap, không tồn tại.
- Một offset: giờ địa phương hợp lệ và ánh xạ tới một instant duy nhất.
- Hai offset: giờ địa phương nằm trong DST overlap, có hai instant hợp lệ.

Đây là cách kiểm tra trước khi tạo `post_at`:

```java
List<ZoneOffset> offsets = zone.getRules().getValidOffsets(localDateTime);

if (offsets.isEmpty()) {
    throw new DateTimeException("Local time does not exist in this time zone");
}

if (offsets.size() > 1) {
    // Yêu cầu người dùng chọn offset/lần xuất hiện mong muốn.
}
```

## 5. Hàm chuyển giờ địa phương thành `post_at` an toàn

Hàm sau nhận giờ địa phương, múi giờ IANA và offset tùy chọn. Với giờ bình thường, offset có thể để `null`; với DST overlap, người gọi phải truyền một offset nằm trong danh sách hợp lệ. Hàm từ chối giờ không tồn tại và không tự chọn một lần xuất hiện trong giờ bị lặp.

```java
import java.time.DateTimeException;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.time.ZonedDateTime;
import java.util.List;

public final class SlackScheduleTime {
    private SlackScheduleTime() {}

    public static long toPostAt(
            LocalDateTime localDateTime,
            ZoneId zone,
            ZoneOffset selectedOffset) {

        if (localDateTime.getNano() != 0) {
            throw new DateTimeException(
                "Slack post_at has second precision; fractional seconds are not accepted");
        }

        List<ZoneOffset> validOffsets =
            zone.getRules().getValidOffsets(localDateTime);

        if (validOffsets.isEmpty()) {
            throw new DateTimeException(
                "The selected local time does not exist because of a DST transition");
        }

        ZoneOffset offset;
        if (validOffsets.size() == 1) {
            offset = validOffsets.get(0);
            if (selectedOffset != null && !selectedOffset.equals(offset)) {
                throw new DateTimeException("Selected offset is invalid for this local time");
            }
        } else {
            if (selectedOffset == null || !validOffsets.contains(selectedOffset)) {
                throw new DateTimeException(
                    "This local time occurs twice; an explicit valid offset is required");
            }
            offset = selectedOffset;
        }

        ZonedDateTime resolved = ZonedDateTime.ofStrict(
            localDateTime, offset, zone);

        Instant instant = resolved.toInstant();
        return instant.getEpochSecond();
    }
}
```

`post_at` là số giây nguyên, vì vậy ví dụ chủ động từ chối phần nano thay vì âm thầm cắt hoặc làm tròn. Nếu giao diện cho phép người dùng chọn mili giây, hãy xác định chính sách làm tròn rõ ràng; với thông báo lịch, thường nên yêu cầu độ chính xác đến giây.

`ZonedDateTime.ofStrict(...)` xác nhận offset đã chọn thực sự hợp lệ với zone và local time. Điều này giúp tránh việc Java tự điều chỉnh một giờ không tồn tại hoặc âm thầm chọn một offset trong giờ bị lặp.

## 6. Parse đầu vào có offset và đầu vào chỉ có giờ địa phương

Giao diện có thể gửi một trong hai dạng dữ liệu. Hãy phân biệt chúng:

### Đầu vào đã có offset

Ví dụ `2026-12-14T09:00:00+07:00` đã chỉ rõ offset. Có thể parse thành `OffsetDateTime`, chuyển sang `Instant` và lấy epoch seconds:

```java
OffsetDateTime requested = OffsetDateTime.parse(
    "2026-12-14T09:00:00+07:00");

long postAt = requested.toInstant().getEpochSecond();
```

Offset xác định được instant, nhưng không nhất thiết cho biết tên múi giờ IANA của người dùng. Nếu lịch cần giữ theo giờ địa phương trong tương lai hoặc cần hiển thị lại vùng đã chọn, lưu thêm `ZoneId` riêng.

### Đầu vào là giờ địa phương và zone riêng

Nếu giao diện gửi `localDateTime` cùng `timeZone`, parse hai giá trị riêng:

```java
LocalDateTime local = LocalDateTime.parse("2026-12-14T09:00:00");
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

long postAt = SlackScheduleTime.toPostAt(local, zone, null);
```

Không lấy múi giờ từ đồng hồ trình duyệt hoặc server một cách ngầm định. Nếu giao diện tự phát hiện zone, hãy gửi giá trị IANA rõ ràng và cho phép người dùng xác nhận trước khi lên lịch.

## 7. Kiểm tra thời điểm trước khi gọi `chat.scheduleMessage`

Sau khi chuyển thành epoch seconds, kiểm tra thời điểm đó còn ở tương lai và nằm trong giới hạn Slack. Slack cho phép đặt lịch tối đa 120 ngày về phía trước. Một thời điểm quá khứ hoặc quá xa có thể bị từ chối với lỗi như `time_in_past` hoặc `time_too_far`.

Ví dụ kiểm tra bằng `Clock` để có thể kiểm thử:

```java
public static void validatePostAt(long postAt, Clock clock) {
    Instant scheduledAt = Instant.ofEpochSecond(postAt);
    Instant now = clock.instant();

    if (!scheduledAt.isAfter(now)) {
        throw new IllegalArgumentException("Scheduled time must be in the future");
    }

    if (scheduledAt.isAfter(now.plus(Duration.ofDays(120)))) {
        throw new IllegalArgumentException("Slack scheduling window is at most 120 days");
    }
}
```

Ứng dụng có thể đặt thêm khoảng đệm tối thiểu giữa thời điểm hiện tại và thời điểm gửi, ví dụ 30 hoặc 60 giây, để tránh request đến Slack quá sát giờ do độ trễ mạng và sai lệch đồng hồ. Đây là chính sách vận hành của ứng dụng; hãy phân biệt với giới hạn do Slack công bố.

Không dùng `LocalDateTime.now()` theo múi giờ mặc định để kiểm tra một `post_at` đã là instant. Dùng `Clock`/`Instant` cho so sánh tuyệt đối. Đồng bộ đồng hồ hệ thống bằng NTP hoặc cơ chế của nền tảng để tránh clock skew giữa các instance.

## 8. Gửi lịch bằng Slack Java SDK

Sau khi tính và kiểm tra `postAt`, truyền giá trị epoch seconds vào builder `postAt(...)` của Slack Java SDK:

```java
long postAt = SlackScheduleTime.toPostAt(local, zone, selectedOffset);
validatePostAt(postAt, clock);

ChatScheduleMessageResponse response = methods.chatScheduleMessage(req -> req
    .channel(channelId)
    .postAt(postAt)
    .text("Nhắc nhóm kiểm tra báo cáo vận hành."));

if (!response.isOk()) {
    throw new SlackScheduleException(response.getError());
}

String scheduledMessageId = response.getScheduledMessageId();
```

`channelId` phải là channel ID của workspace/installation tương ứng và bot phải có quyền truy cập. Method cần scope `chat:write`. Lưu `scheduledMessageId`, `channelId`, `postAt` và workspace ngay khi nhận response. `scheduled_message_id` là ID của lịch chờ; nó không phải timestamp `ts` của message sau khi được đăng.

Không gọi API nếu bước chuyển đổi zone hoặc validation thất bại. Hãy trả lỗi có thể hiểu được cho người dùng, ví dụ “Giờ đã chọn không tồn tại do chuyển đổi giờ mùa hè” hoặc “Thời điểm phải nằm trong 120 ngày tới”, thay vì gửi một timestamp không rõ nghĩa.

## 9. Lưu dữ liệu lịch để có thể hiển thị và đối soát

Với lịch một lần, nên lưu cả instant đã gửi cho Slack và thông tin giờ địa phương ban đầu. Ví dụ schema:

```sql
CREATE TABLE slack_notification_schedule (
    schedule_id          VARCHAR(64) PRIMARY KEY,
    workspace_id         VARCHAR(64) NOT NULL,
    channel_id           VARCHAR(64) NOT NULL,
    requested_local_time TIMESTAMP NOT NULL,
    zone_id              VARCHAR(64) NOT NULL,
    resolved_offset      VARCHAR(8),
    scheduled_instant    TIMESTAMP WITH TIME ZONE NOT NULL,
    post_at_seconds      BIGINT NOT NULL,
    scheduled_message_id VARCHAR(64),
    status               VARCHAR(32) NOT NULL,
    created_at           TIMESTAMP NOT NULL
);
```

Schema là ví dụ; kiểu `TIMESTAMP WITH TIME ZONE` và cách lưu instant phụ thuộc database. Có thể lưu `scheduled_instant` dưới dạng UTC `TIMESTAMP` theo quy ước thống nhất. `post_at_seconds` giữ đúng số giây đã gửi Slack; `zone_id` giúp hiển thị lại theo múi giờ người dùng; `resolved_offset` ghi nhận lựa chọn trong trường hợp DST overlap.

Vì sao lưu cả local time và instant?

- `scheduled_instant`/`post_at_seconds` cho biết Slack được yêu cầu gửi vào thời điểm tuyệt đối nào.
- `requested_local_time` và `zone_id` cho biết người dùng đã chọn gì trên đồng hồ địa phương.
- `resolved_offset` giải thích lần xuất hiện nào được chọn khi một giờ địa phương xảy ra hai lần.
- `scheduled_message_id` giúp hủy hoặc đối soát lịch đang chờ.

Khi người dùng đổi múi giờ trong hồ sơ sau khi đã lên lịch, không tự động thay đổi instant đã lưu. Hãy giữ nguyên thời điểm đã xác nhận hoặc yêu cầu người dùng chủ động chỉnh lịch.

## 10. Lịch một lần và lịch lặp lại có múi giờ

Với lịch một lần, sau khi người dùng xác nhận giờ địa phương và zone, chuyển thành `Instant` và lưu `post_at`. Thay đổi timezone profile sau đó không nên âm thầm đổi thời điểm đã được xác nhận.

Với lịch lặp lại theo giờ địa phương, ví dụ “mỗi ngày lúc 09:00 tại London”, không lưu một epoch timestamp cố định rồi cộng `86_400` giây mỗi ngày. Ngày chuyển DST có thể dài 23 hoặc 25 giờ theo giờ địa phương. Hãy lưu:

- Quy tắc lặp lại (ví dụ mỗi ngày, mỗi thứ Hai hoặc biểu thức lịch đã được xác thực).
- `LocalTime` hoặc local date/time cần dùng.
- `ZoneId` IANA.
- Chính sách cho DST gap và overlap.
- Instant tiếp theo đã tính để đưa vào Slack schedule.

Mỗi lần đến chu kỳ, tính local occurrence tiếp theo trong zone, giải quyết DST theo chính sách, chuyển sang `Instant`, kiểm tra giới hạn 120 ngày rồi tạo lịch Slack. Nếu cần duy trì lịch lặp dài hạn, ứng dụng phải tiếp tục tạo từng scheduled message trong cửa sổ Slack cho phép; Slack scheduled message không thay thế một recurrence engine.

## 11. Lỗi thời gian thường gặp

| Lỗi | Nguyên nhân | Cách khắc phục |
|---|---|---|
| Message lệch vài giờ | Dùng UTC cho `LocalDateTime` hoặc dùng sai zone | Yêu cầu `ZoneId` rõ ràng và chuyển qua `ZonedDateTime`/`Instant` |
| Message lệch 1.000 lần | Gửi epoch milliseconds thay vì seconds | Dùng `Instant.getEpochSecond()` |
| Message được gửi ngay hoặc ở quá khứ | Tính sai đơn vị, clock skew hoặc người dùng chọn thời điểm đã qua | Validate bằng `Clock` và đồng bộ đồng hồ |
| `time_in_past` | `post_at` không còn ở tương lai khi Slack nhận request | Tính khoảng đệm vận hành và kiểm tra ngay trước khi gọi |
| `time_too_far` | Thời điểm vượt cửa sổ 120 ngày | Giới hạn lịch trong cửa sổ Slack cho phép |
| Giờ DST gap bị tự động đổi | Dùng `LocalDateTime.atZone()` mà không kiểm tra zone rules | Phát hiện `getValidOffsets()` rỗng và yêu cầu giờ khác |
| Giờ DST overlap chọn nhầm lần | Không yêu cầu offset khi có hai offset hợp lệ | Cho người dùng chọn lần xuất hiện/offset |
| Server và người dùng hiển thị khác giờ | Dùng default timezone của server hoặc lưu local time không kèm zone | Lưu `Instant` cùng `ZoneId` ban đầu |
| Lịch lặp lệch sau DST | Cộng cố định 24 giờ/86.400 giây | Tính từng occurrence theo local time và `ZoneId` |

## 12. Kiểm thử chuyển đổi thời gian

Không chỉ kiểm tra Slack API trả `ok: true`; cần kiểm tra thời điểm đã chuyển có đúng với ý định người dùng.

- Cùng một local time và zone tạo ra cùng `post_at` trên các máy có default timezone khác nhau.
- `Instant.getEpochSecond()` được gửi, không phải `toEpochMilli()`.
- `LocalDateTime` thiếu zone bị từ chối ở API boundary nếu nghiệp vụ yêu cầu zone.
- `Asia/Ho_Chi_Minh` chuyển đúng offset theo quy tắc của zone.
- Một giờ trong DST gap bị từ chối hoặc được xử lý theo policy đã công bố.
- Một giờ trong DST overlap yêu cầu offset rõ ràng và hai lựa chọn tạo ra hai instant khác nhau.
- Fractional seconds được từ chối hoặc xử lý theo quy tắc làm tròn đã định nghĩa.
- Thời điểm quá khứ và quá 120 ngày bị chặn trước khi gọi Slack.
- Clock giả được dùng để test ranh giới tương lai mà không phải chờ thời gian thực.
- Response `ok:false` với `time_in_past`/`time_too_far` được hiển thị thành lỗi validation phù hợp.
- `scheduled_message_id`, `post_at_seconds`, `zone_id` và `scheduled_instant` được lưu nhất quán.
- Lịch lặp tính từng lần theo zone thay vì cộng cố định 24 giờ.

Ví dụ test đơn vị cho việc không nhầm giây và mili giây:

```java
@Test
void convertsLocalTimeToEpochSeconds() {
    LocalDateTime local = LocalDateTime.of(2026, 12, 14, 9, 0);
    ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

    long postAt = SlackScheduleTime.toPostAt(local, zone, null);
    Instant result = Instant.ofEpochSecond(postAt);

    assertEquals(Instant.parse("2026-12-14T02:00:00Z"), result);
}
```

Ví dụ test này xác nhận giờ 09:00 tại `Asia/Ho_Chi_Minh` tương ứng với 02:00 UTC trong ngày được chọn. Có thể bổ sung test DST bằng các zone có chuyển đổi giờ mùa hè như `Europe/London` hoặc `America/New_York`.

## 13. Quy trình lập lịch an toàn

1. Nhận ngày giờ người dùng chọn và `ZoneId` IANA rõ ràng.
2. Nếu đầu vào đã có offset, parse thành `OffsetDateTime`; nếu là giờ địa phương, kiểm tra zone rules.
3. Phát hiện DST gap và overlap; yêu cầu lựa chọn tường minh khi cần.
4. Chuyển thành `Instant` và `post_at` epoch seconds.
5. Kiểm tra thời điểm còn trong tương lai và nằm trong cửa sổ Slack cho phép.
6. Kiểm tra channel, workspace, token và scope `chat:write`.
7. Gọi `chat.scheduleMessage` với `post_at` kiểu số giây.
8. Lưu `scheduled_message_id`, channel, workspace, instant, zone và local input.
9. Hiển thị lại giờ theo zone đã chọn để người dùng xác nhận.
10. Theo dõi response và xử lý `time_in_past`, `time_too_far`, rate limit hoặc lỗi quyền theo từng loại.

## 14. Tài liệu tham khảo

- [Slack: chat.scheduleMessage](https://docs.slack.dev/reference/methods/chat.scheduleMessage/)
- [Slack: Scheduling messages](https://docs.slack.dev/messaging/scheduling-messages/)
- [Java: Instant](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/Instant.html)
- [Java: ZoneId](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/ZoneId.html)
- [Java: ZoneRules](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/zone/ZoneRules.html)

## 15. Nguyên tắc cần ghi nhớ

`post_at` là Unix timestamp tính bằng giây UTC. Hãy chuyển giờ người dùng chọn qua `ZoneId` và `Instant`, rồi dùng `getEpochSecond()`; không gửi epoch milliseconds và không dùng múi giờ mặc định của server. Với vùng có DST, kiểm tra giờ không tồn tại và giờ xuất hiện hai lần bằng `ZoneRules`, yêu cầu người dùng chọn rõ khi cần.

Lưu cả instant đã lên lịch và thông tin local time/zone để hiển thị, kiểm toán và xử lý thay đổi. Kiểm tra thời điểm tương lai, cửa sổ tối đa 120 ngày, channel và quyền `chat:write` trước khi gọi `chat.scheduleMessage`. Với lịch lặp, tính từng lần theo múi giờ IANA thay vì cộng cố định 24 giờ. Những bước này giúp message xuất hiện đúng thời điểm người dùng mong muốn dù ứng dụng chạy ở nhiều vùng thời gian khác nhau.
