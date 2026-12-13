# `chat.scheduledMessages.list` và theo dõi lịch đã tạo

Khi ứng dụng đã lên lịch gửi một thông báo Slack, cần có cách kiểm tra lịch đó còn chờ gửi hay không, dự kiến gửi lúc nào và liệu nó có còn khớp với trạng thái nghiệp vụ hiện tại. Slack Web API cung cấp `chat.scheduledMessages.list` để liệt kê các message đang được lên lịch trong một channel. Ứng dụng có thể dùng method này để đối soát với lịch đã lưu nội bộ, phát hiện lịch bị thiếu hoặc không còn mong muốn và theo dõi các message sắp đến hạn.

Điểm quan trọng là một scheduled message chưa phải message đã xuất hiện trong channel. Khi tạo lịch bằng `chat.scheduleMessage`, Slack trả về `scheduled_message_id`; sau khi message thực sự được đăng, message có timestamp (`ts`) riêng. Hai định danh này phục vụ hai giai đoạn khác nhau và không được dùng thay thế cho nhau.

```mermaid
flowchart TD
    A[Ung dung tao lich chat.scheduleMessage] --> B[Luu scheduled_message_id va post_at]
    B --> C[Scheduler doi soat theo channel]
    C --> D[chat.scheduledMessages.list]
    D --> E[Phan trang va loc theo cua so thoi gian]
    E --> F[So sanh voi schedule ledger noi bo]
    F --> G{Trang thai lich}
    G -->|Con ton tai va con hieu luc| H[Tiep tuc theo doi]
    G -->|Khong con trong Slack| I[Doi soat event / channel history]
    G -->|Noi dung hoac thoi gian da cu| J[Quy trinh cap nhat hoac huy lich]
    I --> K[Cap nhat trang thai va audit]
    J --> K
    H --> L[Den han: xac nhan message da dang neu can]
    K --> C
```

## 1. `chat.scheduledMessages.list` dùng để làm gì?

Method `chat.scheduledMessages.list` trả về danh sách scheduled message trong một channel mà token có quyền truy cập. Ứng dụng thường dùng method này để:

- Kiểm tra các message đã được lên lịch trước đó.
- Đối chiếu lịch Slack với bản ghi schedule trong database/outbox.
- Tìm lịch theo khoảng thời gian dự kiến đăng.
- Phân trang khi channel có nhiều lịch đang chờ.
- Phát hiện lịch không còn tồn tại hoặc lịch không được ứng dụng nhận diện.
- Hiển thị danh sách lịch sắp tới trong màn hình vận hành.

Method này là thao tác đọc danh sách. Nó không tạo lịch mới, không thay đổi nội dung lịch và không xác nhận message đã được đăng. Để tạo lịch, dùng `chat.scheduleMessage`; để hủy một lịch đã tạo, dùng method hủy lịch tương ứng như `chat.deleteScheduledMessage` với đúng channel và scheduled message ID.

`chat.scheduledMessages.list` là Slack Web API. Incoming Webhook không cung cấp API liệt kê lịch đã tạo; nếu ứng dụng chỉ gửi bằng webhook, ứng dụng cần quản lý lịch ở hệ thống của mình và dùng Web API được cấp quyền phù hợp nếu muốn đối soát lịch trên Slack.

## 2. Phân biệt `scheduled_message_id`, `post_at` và `ts`

Scheduled message có vòng đời riêng. Khi tạo lịch, Slack trả về ID của lịch và thời điểm dự kiến đăng. Khi message được đăng, Slack tạo message thực tế với `ts`.

| Giá trị | Giai đoạn | Ý nghĩa | Dùng ở đâu |
|---|---|---|---|
| `scheduled_message_id` | Trước khi đăng | Định danh lịch đang chờ | Đối chiếu, quản lý hoặc hủy lịch |
| `post_at` | Trước khi đăng | Thời điểm dự kiến đăng, Unix timestamp tính bằng giây | Lập lịch, lọc và tính thời gian còn lại |
| `ts` | Sau khi đăng | Timestamp của message đã xuất hiện trong channel | Reply trong thread, update message hoặc lấy permalink |

Không chuyển `scheduled_message_id` thành `ts`, không tự tạo `ts` từ `post_at` và không dùng scheduled message ID làm `thread_ts`. Khi message đã đăng, cần lấy timestamp của message thực tế từ event hoặc nguồn dữ liệu Slack phù hợp.

Lưu timestamp dưới dạng số nguyên giây hoặc kiểu thời gian có độ chính xác phù hợp khi biểu diễn `post_at`; lưu `ts` message dưới dạng chuỗi nguyên gốc. Tránh chuyển `ts` sang `double` vì có thể mất độ chính xác.

## 3. Tham số của `chat.scheduledMessages.list`

Method nhận channel bắt buộc và các tham số tùy chọn để giới hạn kết quả hoặc phân trang:

| Tham số | Ý nghĩa | Cách dùng |
|---|---|---|
| `channel` | ID channel cần liệt kê scheduled message | Truyền channel ID, không truyền tên hiển thị |
| `oldest` | Mốc thời gian dưới của khoảng truy vấn | Dùng khi chỉ cần lịch từ một thời điểm trở đi |
| `latest` | Mốc thời gian trên của khoảng truy vấn | Dùng để giới hạn lịch trong một khoảng thời gian |
| `limit` | Số phần tử yêu cầu trong một trang | Chọn số phù hợp, không giả định luôn nhận đủ số đó |
| `cursor` | Cursor phân trang do Slack trả về | Truyền nguyên giá trị vào request trang tiếp theo |

`oldest` và `latest` là timestamp dạng chuỗi theo contract API; `post_at` trong response biểu diễn thời điểm dự kiến đăng. Hãy kiểm tra cách method áp dụng bộ lọc thời gian trong tài liệu Slack hiện hành và phiên bản SDK đang dùng. Không tự suy luận rằng một trường thời gian trong request có cùng kiểu Java với trường `post_at` trong response.

Channel là phạm vi truy vấn. Nếu ứng dụng gửi lịch tới nhiều channel, cần gọi method theo từng channel mà token được phép truy cập, hoặc theo nhóm channel mà ứng dụng đã lưu trong registry. Không giả định một lần gọi không có channel sẽ trả toàn bộ lịch của workspace.

## 4. Ví dụ request và response

Request minh họa:

```json
{
  "channel": "C0123456789",
  "limit": 100,
  "oldest": "1797163200",
  "latest": "1797249600"
}
```

Response thành công có thể chứa danh sách `scheduled_messages` và metadata phân trang:

```json
{
  "ok": true,
  "scheduled_messages": [
    {
      "id": "Q0123456789",
      "channel_id": "C0123456789",
      "post_at": 1797206400,
      "date_created": 1797110000,
      "text": "Báo cáo vận hành sẽ được gửi lúc 08:00 UTC."
    }
  ],
  "response_metadata": {
    "next_cursor": "dXNlcl9jdXJzb3JfZXhhbXBsZQ=="
  }
}
```

Các ID và timestamp trong ví dụ là dữ liệu minh họa. Response thực tế có thể chứa thêm thông tin như blocks hoặc metadata tùy nội dung đã lên lịch. Hãy đọc các trường cần thiết và bỏ qua trường không dùng; không yêu cầu mọi scheduled message phải có cùng một tập thuộc tính.

Kiểm tra `ok` trước khi xử lý danh sách. Nếu `ok` là `false`, đọc `error` để phân loại lỗi. HTTP 200 không tự động có nghĩa method thành công. Nếu có `response_metadata.next_cursor`, còn trang tiếp theo cần đọc; nếu cursor rỗng hoặc không có, kết quả phân trang đã hoàn tất theo response.

## 5. Gọi method bằng Slack Java SDK

Slack Java SDK cung cấp wrapper cho Slack Web API. Tên method trong Java thường theo dạng camel case, ví dụ `chatScheduledMessagesList`, trong khi tên endpoint Slack dùng dấu chấm là `chat.scheduledMessages.list`.

Ví dụ liệt kê một trang:

```java
var response = methods.chatScheduledMessagesList(request -> request
    .channel(channelId)
    .limit(100)
);

if (!response.isOk()) {
    throw new IllegalStateException(
        "Không thể liệt kê scheduled messages: " + response.getError()
    );
}

var scheduledMessages = response.getScheduledMessages();
```

Kiểu response, getter và builder có thể khác theo phiên bản Slack Java SDK. Đối chiếu dependency đang dùng trước khi chốt import hoặc kiểu model. Trong mọi trường hợp, adapter cần kiểm tra `isOk()`, lấy mã `error` khi thất bại và xử lý `scheduled_messages` khi thành công.

Không tạo `MethodsClient` mới cho từng lần polling. Dùng client được Spring quản lý và lấy token từ secret store/cấu hình bảo mật. Không ghi token hoặc header Authorization vào log.

## 6. Phân trang bằng `response_metadata.next_cursor`

Nếu channel có nhiều scheduled message, response có thể được chia thành nhiều trang. `next_cursor` là chuỗi opaque do Slack cấp; ứng dụng phải truyền lại nguyên giá trị đó, không giải mã, tự tạo hoặc dùng nó cho channel khác.

Luồng phân trang:

1. Gọi lần đầu với `channel` và `limit` phù hợp.
2. Kiểm tra `ok` và xử lý các scheduled message trong trang hiện tại.
3. Đọc `response_metadata.next_cursor`.
4. Nếu cursor còn giá trị, gọi lại cùng method với cùng channel và cursor đó.
5. Dừng khi cursor không còn giá trị hoặc đạt giới hạn thời gian/số trang nội bộ.

Ví dụ Java:

```java
public List<ScheduledMessageView> listAll(String channelId) throws Exception {
    List<ScheduledMessageView> result = new ArrayList<>();
    String cursor = null;

    do {
        final String pageCursor = cursor;
        var response = methods.chatScheduledMessagesList(request -> {
            request.channel(channelId).limit(100);
            if (pageCursor != null && !pageCursor.isBlank()) {
                request.cursor(pageCursor);
            }
            return request;
        });

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack scheduled message list failed: " + response.getError()
            );
        }

        for (var item : response.getScheduledMessages()) {
            result.add(ScheduledMessageView.from(item));
        }

        var metadata = response.getResponseMetadata();
        cursor = metadata == null ? null : metadata.getNextCursor();
    } while (cursor != null && !cursor.isBlank());

    return result;
}
```

`ScheduledMessageView` là DTO nội bộ minh họa; `ScheduledMessage` và getter thực tế cần khớp phiên bản SDK. Với hệ thống có lượng lịch lớn, không nhất thiết phải gom tất cả trang vào một `List`. Có thể xử lý từng trang rồi ghi vào database để giới hạn bộ nhớ.

Đặt giới hạn số trang hoặc thời gian chạy cho một lần reconciliation. Nếu cursor lặp lại bất thường hoặc một trang lỗi giữa chừng, lưu checkpoint phù hợp và tiếp tục theo lịch sau. Không chạy vòng lặp phân trang vô hạn trong một request HTTP phục vụ người dùng.

## 7. Chuyển `post_at` thành thời gian dễ đọc

`post_at` là Unix timestamp tính bằng giây. Trong Java, chuyển sang `Instant` bằng `Instant.ofEpochSecond`, sau đó định dạng theo múi giờ của người nhận.

```java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;

long postAtSeconds = scheduledMessage.getPostAt();
Instant scheduledAt = Instant.ofEpochSecond(postAtSeconds);

DateTimeFormatter displayFormatter = DateTimeFormatter
    .ofPattern("dd/MM/uuuu HH:mm:ss z")
    .withZone(ZoneId.of("Asia/Ho_Chi_Minh"));

String displayTime = displayFormatter.format(scheduledAt);
```

Kiểu getter của SDK có thể là `Long`, `long` hoặc kiểu khác tùy model. Nếu có thể null, kiểm tra trước khi chuyển đổi. Không nhân timestamp giây với 1.000 rồi truyền vào `Instant.ofEpochSecond`; thao tác đó sẽ làm thời gian sai lệch. Nếu dùng `Instant.ofEpochMilli`, khi đó mới cần đơn vị mili giây.

Lưu thời gian trong hệ thống ở UTC hoặc `Instant`; chỉ chuyển sang múi giờ để hiển thị. Khi người dùng tạo lịch theo giờ địa phương, lưu cả timezone ID hoặc quy tắc lịch nếu cần xử lý thay đổi daylight saving time. Không lưu chuỗi “08:00” mà không biết ngày và múi giờ.

## 8. Theo dõi lịch bằng schedule ledger nội bộ

Không nên dùng kết quả `chat.scheduledMessages.list` làm nguồn dữ liệu duy nhất cho toàn bộ vòng đời lịch. Ứng dụng cần lưu ý định gửi, người tạo, loại thông báo, event liên quan và thời hạn hữu ích trong database. Slack list giúp đối chiếu trạng thái lịch đang chờ ở phía Slack.

Một schedule ledger có thể gồm:

| Trường | Ý nghĩa |
|---|---|
| `schedule_job_id` | ID công việc lịch nội bộ |
| `event_id` | Sự kiện nghiệp vụ liên quan |
| `workspace_key` | Workspace Slack đích |
| `recipient_key` | Người nhận logic |
| `channel_id` | Channel đã resolve |
| `scheduled_message_id` | ID lịch do Slack trả về |
| `post_at` | Thời điểm dự kiến đăng, lưu UTC |
| `created_at` | Thời điểm ứng dụng tạo lịch |
| `status` | Trạng thái lịch nội bộ |
| `payload_hash` | Hash payload đã lên lịch |
| `payload_version` | Phiên bản formatter/schema |
| `message_ts` | Timestamp của message thực tế sau khi được đăng, nếu xác nhận được |
| `last_checked_at` | Lần đối soát gần nhất |
| `last_error_code` | Mã lỗi gần nhất nếu có |

Trạng thái nội bộ có thể gồm `PENDING_CREATE`, `SCHEDULED`, `DUE`, `POSTED`, `CANCELLED`, `MISSING`, `UNKNOWN` và `FAILED`. Định nghĩa rõ chuyển trạng thái để không suy ra `POSTED` chỉ từ việc lịch không còn xuất hiện trong danh sách Slack.

Lưu `scheduled_message_id` ngay khi `chat.scheduleMessage` trả thành công. Nếu response tạo lịch bị timeout, kết quả có thể chưa xác định; cần đối soát danh sách trước khi tạo một lịch mới để tránh lên lịch trùng.

## 9. Đối soát danh sách Slack với ledger

Một lần reconciliation lấy danh sách lịch từ Slack theo từng channel rồi so sánh với các bản ghi nội bộ. Có thể phân loại như sau:

| Ledger nội bộ | Có trong Slack list? | Diễn giải và hành động |
|---|---|---|
| `SCHEDULED` | Có, cùng ID và thời gian | Lịch vẫn tồn tại; cập nhật `last_checked_at` |
| `SCHEDULED` | Không | Chuyển `UNKNOWN`/`MISSING_PENDING_RECONCILIATION`; kiểm tra lịch đã đăng, bị hủy hoặc không còn truy cập được |
| `CANCELLED` | Có | Lịch có thể chưa được hủy thành công; kiểm tra và xử lý theo policy |
| Không có bản ghi | Có | Lịch không được ứng dụng nhận diện; kiểm tra nguồn tạo, sau đó import hoặc báo vận hành |
| `POSTED` | Không | Bình thường nếu message đã được đăng; giữ message reference riêng |
| `FAILED` | Có | Đối chiếu lại trạng thái trước khi tạo lịch mới |

Điểm quan trọng: một scheduled message không còn trong danh sách không tự động chứng minh nó đã được đăng. Nó có thể đã được đăng, bị hủy bởi người dùng khác, bị xóa hoặc không còn nhìn thấy qua token hiện tại. Cần đối chiếu với event message, lịch sử channel hoặc dấu vết nội bộ phù hợp trước khi kết luận.

Nếu phát hiện lịch trong Slack mà ledger không có, không tự động xóa. Có thể lịch được tạo thủ công bởi người dùng hoặc ứng dụng khác. Ghi nhận ID, channel và thời gian, sau đó áp dụng chính sách sở hữu dữ liệu để import hoặc báo người quản trị.

## 10. Theo dõi lịch sắp đến hạn và lịch quá hạn

Scheduler nội bộ có thể so sánh `post_at` với thời gian hiện tại để phân nhóm:

- **Upcoming:** còn đủ thời gian trước khi đăng.
- **Due:** đã đến hoặc vừa qua thời điểm dự kiến.
- **Overdue:** đã qua một khoảng grace period mà chưa xác nhận kết quả.
- **Expired:** thông báo không còn hữu ích theo nghiệp vụ.

Không nên dùng một ngưỡng overdue chung cho mọi loại thông báo. Một lời nhắc cuộc họp có thể cần xử lý ngay khi trễ vài phút; một digest hằng ngày có thể chấp nhận độ trễ dài hơn. Đặt `gracePeriod` và `expiresAt` theo loại notification.

Ví dụ truy vấn lịch cần kiểm tra:

```sql
SELECT schedule_job_id, workspace_key, channel_id,
       scheduled_message_id, post_at, status
FROM slack_schedule
WHERE status IN ('SCHEDULED', 'DUE', 'UNKNOWN')
  AND post_at <= :now
ORDER BY post_at ASC
LIMIT :batchSize;
```

Query này chỉ lấy các lịch nội bộ đã đến hạn hoặc cần đối soát. Nó không thay thế `chat.scheduledMessages.list`; một lịch nội bộ có thể đã bị hủy hoặc chỉnh sửa trực tiếp trên Slack. Cần so sánh với Slack để xác định tình trạng phía remote.

## 11. Xác nhận message đã được đăng

`chat.scheduledMessages.list` giúp quan sát các lịch đang chờ, nhưng không phải nhật ký lịch sử đã gửi. Khi đến thời điểm `post_at`, scheduled message có thể được Slack đăng thành message thông thường. Ứng dụng cần cơ chế khác để xác nhận message đã xuất hiện nếu yêu cầu nghiệp vụ đòi hỏi delivery confirmation.

Các lựa chọn có thể gồm:

- Đăng ký Events API và xử lý event message phù hợp cho channel mà app được phép theo dõi.
- Đọc lịch sử conversation bằng method phù hợp với scope và quyền truy cập, rồi đối chiếu nội dung/metadata và khoảng thời gian.
- Dùng mã tham chiếu nghiệp vụ duy nhất trong metadata hoặc nội dung có kiểm soát để hỗ trợ đối soát.
- Nếu Slack API response/event cung cấp message timestamp, lưu `ts` cùng channel và schedule job.

Không chỉ tìm theo text vì nhiều scheduled message có thể có nội dung giống nhau. Dùng event ID hoặc marker nội bộ không nhạy cảm để liên kết message với schedule. Nếu cần xác minh bằng channel history, giới hạn khoảng thời gian và xử lý pagination; không quét toàn bộ lịch sử channel theo chu kỳ ngắn.

Khi đã xác nhận message được đăng, cập nhật ledger thành `POSTED`, lưu `message_ts` và có thể lấy permalink bằng `chat.getPermalink` nếu cần liên kết tới message. Không dùng `scheduled_message_id` làm timestamp để gọi `chat.getPermalink`.

## 12. Theo dõi lịch bị thay đổi hoặc hủy ngoài ứng dụng

Người dùng có thể hủy scheduled message từ giao diện Slack hoặc một hệ thống khác. Khi đó ledger nội bộ có thể vẫn ghi `SCHEDULED` trong khi `chat.scheduledMessages.list` không còn trả lịch đó.

Quy trình xử lý nên:

1. Đánh dấu bản ghi cần đối soát, không kết luận ngay là đã đăng.
2. Kiểm tra event message hoặc channel history trong khoảng thời gian quanh `post_at`.
3. Nếu tìm thấy message tương ứng, cập nhật `POSTED` và lưu `ts`.
4. Nếu có bằng chứng lịch đã bị hủy, cập nhật `CANCELLED_EXTERNAL` hoặc trạng thái tương đương.
5. Nếu không xác định được, giữ `UNKNOWN` và báo vận hành theo mức độ quan trọng.

Nếu payload hoặc thời gian trong Slack khác ledger, kiểm tra lịch có bị chỉnh sửa từ client khác không. Có thể cập nhật snapshot remote và ghi audit thay đổi; không ghi đè payload gốc mà ứng dụng đã yêu cầu nếu cần giữ dấu vết.

## 13. Lập lịch polling và tránh gọi API quá thường xuyên

Không cần gọi `chat.scheduledMessages.list` mỗi vài giây. Chọn tần suất theo số lịch, mức độ quan trọng và thời gian chấp nhận để phát hiện thay đổi ngoài ứng dụng.

Một cách tiếp cận:

- Poll định kỳ theo channel với khoảng thời gian có cấu hình.
- Chỉ truy vấn khoảng thời gian lịch cần theo dõi bằng `oldest`/`latest` khi phù hợp.
- Phân trang và lưu kết quả từng trang.
- Cache snapshot ngắn hạn nếu nhiều màn hình cùng đọc dữ liệu.
- Dùng Events API hoặc sự kiện nội bộ để cập nhật trạng thái khi có tín hiệu phù hợp.
- Poll lại nhanh hơn chỉ khi có lịch gần đến hạn hoặc trạng thái `UNKNOWN` cần đối soát.

Tần suất ví dụ có thể là mỗi vài phút cho channel ít lịch, với một vòng kiểm tra gần thời điểm đăng cho các notification cần xác nhận nhanh. Đây là policy ứng dụng, không phải cam kết SLA từ Slack. Luôn theo dõi rate limit của method và xử lý HTTP 429 bằng `Retry-After`.

Nếu một workspace có nhiều channel, không tạo một job polling riêng chạy đồng thời cho tất cả channel mà không có giới hạn. Dùng scheduler có concurrency hữu hạn, phân vùng theo workspace và ưu tiên channel có lịch sắp đến hạn.

## 14. Xử lý lỗi của `chat.scheduledMessages.list`

Method list có thể thất bại do xác thực, quyền truy cập, tham số hoặc rate limit. Phân loại response trước khi cập nhật ledger.

| Tình huống | Hướng xử lý |
|---|---|
| `ok: true` và có danh sách | Xử lý trang và cursor |
| `ok: true`, danh sách rỗng | Không có lịch phù hợp với channel/filter hiện tại; không kết luận mọi lịch đã hoàn tất |
| `ok: false` | Đọc `error`, không ghi đè snapshot gần nhất bằng danh sách rỗng giả |
| Channel không truy cập được | Kiểm tra channel ID, workspace và quyền bot |
| Token không hợp lệ hoặc thiếu quyền | Sửa secret/app configuration; không retry liên tục |
| HTTP 429 | Tôn trọng `Retry-After`, trì hoãn polling trong phạm vi phù hợp |
| HTTP 5xx hoặc lỗi mạng | Retry có giới hạn với backoff và jitter |
| Cursor lỗi hoặc pagination không tiến triển | Dừng lần scan, lưu lỗi và thử lại theo policy |

Không xóa snapshot remote hiện tại chỉ vì một lần gọi list thất bại. Giữ `lastSuccessfulSyncAt` và trạng thái `STALE` để giao diện vận hành biết dữ liệu không mới. Nếu list trả rỗng nhưng request thành công, mới xem đó là kết quả quan sát hợp lệ cho channel và filter đã truy vấn.

## 15. Java service để liệt kê và chuẩn hóa scheduled message

Nên chuyển response SDK thành DTO nội bộ thay vì để tầng ứng dụng phụ thuộc trực tiếp vào model SDK. Ví dụ:

```java
import java.time.Instant;

public record ScheduledMessageView(
    String scheduledMessageId,
    String channelId,
    Instant postAt,
    Instant createdAt,
    String text
) {
    public static ScheduledMessageView from(SlackScheduledMessage item) {
        return new ScheduledMessageView(
            item.getId(),
            item.getChannelId(),
            Instant.ofEpochSecond(item.getPostAt()),
            Instant.ofEpochSecond(item.getDateCreated()),
            item.getText()
        );
    }
}
```

`SlackScheduledMessage` ở đây là tên model adapter nội bộ giả định; thay bằng kiểu model thực tế từ phiên bản Slack Java SDK đang dùng. Kiểm tra null và kiểu số của `post_at`/`date_created` trước khi gọi `Instant.ofEpochSecond`. Nếu message được tạo bằng blocks và text rỗng, DTO có thể giữ metadata cần thiết hoặc lưu payload snapshot riêng thay vì chỉ dựa vào text.

Service Spring có thể nhận `channelId`, gọi adapter list, lưu snapshot và cập nhật `lastSuccessfulSyncAt`. Không để controller web tự phân trang qua nhiều request Slack đồng bộ nếu số lượng lịch lớn; chạy reconciliation nền và cung cấp kết quả đã lưu cho giao diện.

## 16. Hủy hoặc điều chỉnh lịch sau khi đối soát

Nếu phát hiện một lịch không còn phù hợp, ứng dụng có thể cần hủy rồi tạo lịch mới. Hủy lịch cần dùng đúng channel và `scheduled_message_id` theo method tương ứng; không dùng `ts` của message đã đăng.

Trước khi hủy:

- Xác minh lịch vẫn còn trong Slack list hoặc trạng thái remote đã được đối soát.
- Xác minh lịch thuộc ứng dụng hoặc có quyền thay đổi theo policy.
- Kiểm tra event nghiệp vụ vẫn còn hiệu lực và nội dung thay thế đã sẵn sàng.
- Ghi audit lý do hủy và người/tiến trình thực hiện.
- Nếu cần thời gian mới, tạo lịch thay thế và lưu ID mới sau khi Slack xác nhận.

Không giả định có thể sửa trực tiếp mọi thuộc tính của scheduled message. Nếu cần đổi nội dung hoặc thời gian, luồng thường là hủy lịch cũ rồi tạo lịch mới, theo API và quyền được hỗ trợ. Giữ liên kết giữa schedule cũ và schedule thay thế trong ledger để truy vết.

## 17. Bảo mật và quyền truy cập

Danh sách scheduled message có thể chứa nội dung thông báo nội bộ, channel ID, thời gian và metadata nghiệp vụ. Cần bảo vệ kết quả list tương tự các dữ liệu notification khác:

- Chỉ dùng token thuộc đúng workspace và có quyền cần thiết.
- Không log bot token hoặc Authorization header.
- Giới hạn người có thể xem lịch của channel riêng tư.
- Không đưa raw payload hoặc nội dung nhạy cảm vào metric label.
- Che dữ liệu cá nhân nếu giao diện chỉ cần thời gian, channel và trạng thái.
- Lưu payload snapshot ở nơi có phân quyền nếu cần đối soát nội dung.
- Không chia sẻ snapshot của channel riêng tư tới người không có quyền.

`scheduled_message_id` không phải secret xác thực, nhưng vẫn là định danh nội bộ cần quản lý cùng workspace/channel. Không dùng ID này như bằng chứng người dùng có quyền xem hoặc hủy lịch.

## 18. Monitoring và cảnh báo lịch bất thường

Một màn hình vận hành nên cho biết số lịch đang chờ, số lịch gần đến hạn, số lịch quá hạn, số lịch không khớp ledger và thời điểm đồng bộ Slack gần nhất.

Metric hữu ích:

- Số scheduled message theo workspace/channel và trạng thái.
- Số lịch sắp đến hạn trong các cửa sổ 5 phút, 1 giờ hoặc 24 giờ.
- Số lịch overdue và tuổi quá hạn.
- Số bản ghi `UNKNOWN` hoặc `MISSING` cần đối soát.
- Số lịch bị hủy ngoài ứng dụng.
- Thời điểm lần polling thành công gần nhất và độ trễ đồng bộ.
- Tỷ lệ lỗi `chat.scheduledMessages.list` theo error class.
- Số HTTP 429 và thời gian `Retry-After` đã áp dụng.

Không dùng scheduled message ID, channel ID hoặc nội dung message làm label metric nếu số lượng giá trị có thể tăng không giới hạn. Dùng workspace tier, method, trạng thái và error class; chi tiết từng lịch để trong log hoặc bảng dữ liệu có phân quyền.

Ví dụ log có cấu trúc:

```json
{
  "event": "slack_schedule_reconciliation",
  "workspaceKey": "production",
  "channelKey": "payments-on-call",
  "listedCount": 12,
  "matchedCount": 11,
  "unknownCount": 1,
  "nextCursorPresent": false,
  "syncStatus": "PARTIAL"
}
```

Các giá trị là minh họa. Không ghi token, raw payload hoặc nội dung nhạy cảm vào log. Nếu có lỗi ở một trang, đánh dấu lần đồng bộ là `PARTIAL` thay vì báo thành công toàn phần.

## 19. Kiểm thử `chat.scheduledMessages.list` và reconciliation

Unit test cho adapter nên bao phủ:

- Truyền đúng channel ID.
- Truyền `oldest`, `latest` và `limit` theo yêu cầu.
- Xử lý `ok: false` mà không xóa snapshot thành công gần nhất.
- Đọc `response_metadata.next_cursor` và tiếp tục trang tiếp theo.
- Dừng khi cursor rỗng hoặc null.
- Không lặp vô hạn nếu cursor không tiến triển.
- Chuyển `post_at` từ Unix seconds sang `Instant` đúng.
- Giữ scheduled message ID dưới dạng chuỗi.

Test reconciliation nên bao gồm:

- Lịch trong Slack và ledger khớp ID/thời gian.
- Lịch trong ledger biến mất khỏi Slack list.
- Lịch trong Slack không có ledger nội bộ.
- Lịch bị hủy bên ngoài.
- Lịch đến hạn nhưng chưa xác nhận message đã đăng.
- Lịch đã đăng và có message `ts`.
- Một lần polling lỗi không làm snapshot bị xóa.
- HTTP 429 trì hoãn polling theo `Retry-After`.

Integration test nên dùng workspace thử nghiệm, channel riêng và nội dung không nhạy cảm. Tạo một scheduled message với thời điểm phù hợp, gọi list để xác nhận ID và `post_at`, sau đó kiểm tra message đã đăng bằng event hoặc channel history theo quyền được cấp. Không dùng channel production để tạo lịch thử hoặc hủy lịch của người dùng.

## 20. Ví dụ tổng hợp: theo dõi lịch gửi báo cáo hằng ngày

Giả sử ứng dụng Spring lên lịch gửi báo cáo thanh toán tới channel `payments-on-call` lúc 08:00 theo múi giờ Việt Nam. Khi gọi `chat.scheduleMessage` thành công, Slack trả `scheduled_message_id` và `post_at`. Ứng dụng lưu hai giá trị cùng workspace key, channel ID, event ID, payload hash và trạng thái `SCHEDULED` trong ledger.

Một scheduler chạy reconciliation theo chu kỳ. Nó gọi `chat.scheduledMessages.list` cho channel, đọc mọi trang bằng `next_cursor` và chuẩn hóa mỗi lịch thành DTO. Lịch có ID trùng ledger và cùng `post_at` được đánh dấu còn tồn tại. Nếu ledger có lịch nhưng Slack không trả về, ứng dụng đánh dấu `UNKNOWN` rồi kiểm tra event message hoặc channel history trong khoảng thời gian tương ứng; nó không tạo ngay lịch mới vì có thể message đã được đăng hoặc lịch đã bị hủy.

Nếu người quản trị hủy lịch từ Slack, lần đối soát tiếp theo phát hiện ID không còn trong danh sách. Ứng dụng xác minh không có message đã đăng rồi cập nhật `CANCELLED_EXTERNAL`, ghi lại thời điểm phát hiện. Nếu event nghiệp vụ vẫn cần gửi, policy có thể yêu cầu tạo lịch mới sau khi xác nhận, lưu ID mới và liên kết với bản ghi cũ.

Khi message thực sự xuất hiện trong channel, Events API hoặc bước đối soát lịch sử cung cấp bằng chứng và timestamp `ts`. Ứng dụng cập nhật ledger thành `POSTED`, lưu `message_ts` và có thể lấy permalink bằng `chat.getPermalink`. Scheduled message ID vẫn được giữ như định danh của lần lên lịch ban đầu; timestamp mới dùng cho các thao tác với message đã đăng.

Với mô hình này, `chat.scheduledMessages.list` là một nguồn quan sát phía Slack để kiểm tra các lịch còn chờ, còn schedule ledger giữ ý định nghiệp vụ và lịch sử xử lý. Hai nguồn được đối chiếu theo channel, scheduled message ID và thời gian; trạng thái `UNKNOWN` được xử lý rõ ràng; polling có giới hạn và tuân thủ rate limit. Nhờ đó, ứng dụng Java/Spring có thể theo dõi lịch đã tạo, phát hiện thay đổi ngoài ứng dụng và xác nhận kết quả gửi mà không nhầm một lịch đang chờ với một message đã đăng.
