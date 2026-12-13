# Kiểm tra thời hạn hữu ích trước mỗi lần gửi lại

Một thông báo Slack có thể vẫn nằm trong hàng đợi khi nội dung đã cũ hoặc sự kiện đã được giải quyết. Nếu worker chỉ dựa vào số lần retry mà không kiểm tra thời hạn hữu ích, hệ thống có thể gửi cảnh báo lỗi thanh toán sau khi giao dịch đã hoàn tất, báo sự cố sau khi dịch vụ đã phục hồi hoặc nhắc người trực về một yêu cầu đã bị hủy. Gửi thành công một thông báo hết giá trị vẫn là một lần giao hàng không tốt.

Với SUPPORT_NOTIFICATION_SLACK, mỗi loại notification cần một chính sách thời hạn rõ ràng. Worker phải kiểm tra thời hạn trước lần gửi đầu tiên và trước mọi lần retry, tính cả thời gian chờ do rate limit và độ trễ của queue. Nếu lần thử tiếp theo không còn đủ thời gian hữu ích, hãy kết thúc delivery theo trạng thái EXPIRED hoặc chuyển sang đối soát nếu lần gửi trước có kết quả không xác định. Không tạo lại deadline từ đầu mỗi khi retry.

## 1. Thời hạn hữu ích là gì?

Thời hạn hữu ích (delivery deadline hoặc useful-until) là mốc thời gian sau đó ứng dụng không nên bắt đầu một lần gửi mới vì thông tin không còn giúp người nhận ra quyết định hoặc hành động đúng lúc. Đây là chính sách của ứng dụng; Slack không tự biết thời hạn nghiệp vụ của từng cảnh báo và không tự hết hạn một request chỉ vì outbox record đã cũ.

Ví dụ:

| Notification | Vì sao có thể hết giá trị? | Chính sách thời hạn có thể dùng |
|---|---|---|
| Mã xác nhận hoặc liên kết thao tác ngắn hạn | Mã đã hết hiệu lực thì người nhận không thể dùng | Hạn theo thời điểm hết hiệu lực của mã |
| Cảnh báo giao dịch đang chờ xử lý | Giao dịch đã hoàn tất, bị hủy hoặc chuyển trạng thái | Hạn theo SLA xử lý hoặc thời điểm trạng thái không còn cần cảnh báo |
| Cảnh báo sự cố đang mở | Dịch vụ đã phục hồi hoặc incident đã đóng | Hạn theo trạng thái incident; có thể supersede bằng thông báo phục hồi |
| Nhắc người trực nhận xử lý | Đã có người nhận hoặc ca trực đã kết thúc | Hạn theo thời điểm cần phản hồi hoặc kết thúc ca |
| Báo cáo định kỳ | Kỳ báo cáo đã qua và dữ liệu đã có bản mới hơn | Hạn theo kỳ báo cáo hoặc bị thay thế bởi phiên bản mới |

Không có một TTL mặc định phù hợp cho mọi thông báo. Một cảnh báo P1 có thể vẫn hữu ích lâu hơn thông báo giao dịch ngắn hạn; một cảnh báo bảo mật có thể cần giữ lại để điều tra dù sự kiện đã cũ. Chính sách phải dựa trên mục đích và vòng đời nghiệp vụ, không chỉ dựa vào loại API Slack.

## 2. Phân biệt deadline, TTL, timeout và số lần retry

Các giới hạn này giải quyết những vấn đề khác nhau:

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| Useful-until / expires-at | Sau thời điểm nào không nên bắt đầu gửi nữa? | Cảnh báo cần được chuyển tới Slack trước thời điểm nghiệp vụ hết giá trị |
| TTL | Một mục dữ liệu hoặc notification được giữ trong hệ thống bao lâu? | Outbox record được lưu 30 ngày để kiểm toán |
| Request timeout | Một lần gọi Slack được phép chờ response tối đa bao lâu? | HTTP client chờ tối đa 8 giây |
| Max attempts | Một delivery được phép thử tối đa bao nhiêu lần? | Tối đa 5 lần |
| Backoff | Khoảng chờ giữa các lần thử tăng như thế nào? | 1 giây, 2 giây, 4 giây, rồi giới hạn |
| Retry-After | Slack yêu cầu chờ tối thiểu bao lâu sau rate limit? | HTTP 429 kèm số giây cần đợi |

Max attempts không thay thế deadline. Một notification có thể mới thử 2 lần nhưng đã hết giá trị vì queue bị nghẽn. Ngược lại, một notification còn thời hạn dài vẫn cần giới hạn số lần retry để tránh tạo tải vô hạn khi credential hoặc destination cấu hình sai.

TTL lưu trữ cũng không đồng nghĩa với thời hạn gửi. Có thể giữ bản ghi EXPIRED trong database thêm một thời gian để điều tra, dù worker không được gửi nó nữa. Không xóa ngay mọi record hết hạn nếu cần audit, đo backlog hoặc phân tích nguyên nhân trễ.

## 3. Tạo deadline từ thời điểm sự kiện, không phải từ mỗi lần retry

Deadline nên được tính một lần khi notification được tạo và lưu trong outbox. Ví dụ, nếu một cảnh báo hữu ích trong 15 phút kể từ lúc sự kiện xảy ra, tính:

~~~text
useful_until = event_occurred_at + 15 minutes
~~~

Không tính lại thành:

~~~text
useful_until = retry_time + 15 minutes
~~~

Nếu reset deadline mỗi lần retry, một cảnh báo cũ có thể tiếp tục được gửi nhiều giờ hoặc nhiều ngày chỉ vì worker liên tục thử lại. Thời hạn phải gắn với sự kiện hoặc chính sách nghiệp vụ ban đầu, không gắn với lịch chạy của worker.

Nên lưu tối thiểu:

| Trường | Ý nghĩa |
|---|---|
| event_occurred_at | Thời điểm sự kiện nghiệp vụ thực sự xảy ra |
| created_at | Thời điểm ứng dụng tạo notification/outbox record |
| useful_until | Thời điểm cuối cùng notification còn được phép gửi theo chính sách |
| next_attempt_at | Thời điểm sớm nhất worker được phép thử lại |
| attempt_count | Số lần request gửi thực sự đã được bắt đầu |
| last_attempt_at | Thời điểm bắt đầu lần thử gần nhất |
| status | Trạng thái delivery hiện tại |

Đối với event đến trễ từ một hệ thống khác, hãy dựa vào event_occurred_at đáng tin cậy để tính deadline. Nếu chỉ dùng created_at, một event đã nằm chờ ở upstream 20 phút có thể được cấp thêm toàn bộ TTL mới dù đã hết giá trị trước khi đến ứng dụng. Nếu upstream không cung cấp thời điểm sự kiện đáng tin cậy, ghi rõ chính sách fallback thay vì giả định thời điểm nhận là thời điểm xảy ra.

## 4. Kiểm tra thời hạn ở nhiều điểm trong worker

Chỉ kiểm tra deadline khi worker lấy record khỏi database là chưa đủ. Giữa lúc claim và lúc gửi có thể có queue delay, thread scheduling, rate limit hoặc một lần xử lý khác cập nhật trạng thái nghiệp vụ.

Worker nên kiểm tra ít nhất ở các điểm:

1. **Khi chọn record:** không lấy notification đã hết hạn vào batch gửi thông thường.
2. **Sau khi claim:** kiểm tra lại vì record có thể đã chờ lâu hoặc trạng thái đã thay đổi.
3. **Ngay trước khi gọi Slack:** kiểm tra lại sau khi lấy token, resolve destination và dựng payload.
4. **Sau lỗi và trước khi schedule retry:** xác định lần retry tiếp theo có còn nằm trong cửa sổ hữu ích không.
5. **Khi worker chạy lại sau restart:** không tin trạng thái RETRY_WAIT cũ nếu useful_until đã qua.

~~~mermaid
flowchart TD
    A[Claim pending delivery] --> B{Còn trong thời hạn?}
    B -->|Không| X[Mark EXPIRED]
    B -->|Có| C[Resolve installation, token và destination]
    C --> D[Kiểm tra deadline lần nữa]
    D -->|Không đủ thời gian| X
    D -->|Đủ thời gian| E[Call Slack]
    E --> F{Kết quả}
    F -->|Success| G[Mark SENT]
    F -->|Permanent failure| H[Mark FAILED]
    F -->|429 / transient error| I[Compute retry time]
    I --> J{Retry còn trước deadline?}
    J -->|Không| K[Mark EXPIRED hoặc UNKNOWN]
    J -->|Có| L[Schedule RETRY_WAIT]
~~~

Kiểm tra cuối cùng phải nằm sát ranh giới gọi API. Nếu worker đã lấy token hoặc tạo payload rồi bị treo trong queue thêm vài phút, không được gửi ngay chỉ vì lần kiểm tra đầu tiên còn hạn.

## 5. Kết hợp deadline với Retry-After và backoff

Khi Slack trả HTTP 429, header Retry-After cho biết thời gian tối thiểu cần chờ trước lần gọi tiếp theo. Worker phải tôn trọng khoảng chờ đó, kể cả khi backoff nội bộ ngắn hơn.

Thời điểm retry có thể tính theo:

~~~text
retry_at = max(
    now + exponential_backoff_with_jitter,
    now + retry_after
)
~~~

Sau khi tính retry_at, so sánh với useful_until. Nếu thời điểm retry cộng thêm khoảng thời gian tối thiểu cần để thực hiện request đã vượt deadline, không schedule một lần gửi chắc chắn sẽ quá muộn. Chuyển delivery sang EXPIRED nếu lần gửi trước bị từ chối rõ ràng; nếu lần gửi trước timeout và có thể Slack đã tạo message, giữ trạng thái UNKNOWN hoặc UNKNOWN_EXPIRED để đối soát.

Ví dụ:

| Thời điểm hiện tại | Useful-until | Retry-After | Kết quả |
|---|---|---|---|
| 10:00:00 | 10:10:00 | 5 giây | Có thể retry sau thời gian chờ, nếu còn đủ request budget |
| 10:08:00 | 10:10:00 | 30 giây | Retry dự kiến lúc 10:08:30; kiểm tra còn đủ thời gian để gửi |
| 10:09:50 | 10:10:00 | 30 giây | Retry vượt cửa sổ hữu ích; đánh dấu hết hạn nếu lần trước bị từ chối rõ ràng |
| 10:10:01 | 10:10:00 | 0 giây | Không bắt đầu lần gửi mới |

Không giảm Retry-After để cố gửi trước deadline. Nếu Slack yêu cầu chờ lâu hơn thời gian còn hữu ích, hãy để notification hết hạn hoặc chuyển sang một kênh xử lý khác được nghiệp vụ cho phép.

## 6. Ví dụ chính sách deadline trong Java

Có thể inject Clock để kiểm tra thời gian một cách nhất quán và giúp unit test không phụ thuộc đồng hồ thực. Ví dụ sau định nghĩa thời điểm cuối cùng được phép bắt đầu một request, số lần thử tối đa và khoảng thời gian tối thiểu cần còn lại để thực hiện request.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

public class DeliveryDeadlinePolicy {
    public enum Decision {
        SEND,
        EXPIRED,
        MAX_ATTEMPTS_REACHED,
        INSUFFICIENT_TIME
    }

    private final Clock clock;

    public DeliveryDeadlinePolicy(Clock clock) {
        this.clock = clock;
    }

    public Decision beforeAttempt(
        Instant usefulUntil,
        int attempts,
        int maxAttempts,
        Duration minimumAttemptBudget
    ) {
        if (attempts >= maxAttempts) {
            return Decision.MAX_ATTEMPTS_REACHED;
        }

        Instant now = clock.instant();
        if (!now.isBefore(usefulUntil)) {
            return Decision.EXPIRED;
        }

        Duration remaining = Duration.between(now, usefulUntil);
        if (remaining.compareTo(minimumAttemptBudget) < 0) {
            return Decision.INSUFFICIENT_TIME;
        }

        return Decision.SEND;
    }
}
~~~

minimumAttemptBudget nên phản ánh timeout hoặc thời gian tối thiểu mà ứng dụng cần dành cho một request. Đây là chính sách của ứng dụng, không phải SLA do Slack bảo đảm. Nếu định nghĩa deadline chỉ là thời điểm cuối cùng được phép bắt đầu request, có thể dùng budget nhỏ phù hợp; nếu yêu cầu Slack phải chấp nhận trước mốc đó, cần dành đủ khoảng an toàn cho network timeout và xử lý response.

Ví dụ sử dụng trong worker:

~~~java
public void deliver(NotificationOutbox item) {
    DeliveryDeadlinePolicy.Decision decision = deadlinePolicy.beforeAttempt(
        item.getUsefulUntil(),
        item.getAttemptCount(),
        item.getMaxAttempts(),
        Duration.ofSeconds(8)
    );

    if (decision != DeliveryDeadlinePolicy.Decision.SEND) {
        results.finishWithoutSending(item, decision.name());
        return;
    }

    // Kiểm tra trạng thái nghiệp vụ/superseded và destination thêm lần nữa.
    // Chỉ sau đó mới gọi Slack; request timeout không nên vượt budget còn lại.
    slackSender.send(item);
}
~~~

Ví dụ là khung thiết kế; finishWithoutSending phải phân biệt hết hạn với hết số lần thử. Không tăng attempt_count khi chỉ claim hoặc kiểm tra deadline; chỉ tăng khi thực sự bắt đầu một request gửi. Nếu deadline thay đổi do nghiệp vụ, cập nhật bằng transaction và kiểm tra lại trước khi gọi Slack.

## 7. Lưu deadline và lọc outbox ở database

Outbox record nên lưu thời hạn dưới dạng timestamp tuyệt đối, ví dụ TIMESTAMP WITH TIME ZONE hoặc kiểu tương đương theo database. Lưu và so sánh theo UTC; không lưu giờ địa phương của máy worker làm deadline.

Ví dụ cấu trúc cột:

~~~sql
ALTER TABLE notification_outbox
    ADD COLUMN event_occurred_at TIMESTAMP WITH TIME ZONE,
    ADD COLUMN useful_until TIMESTAMP WITH TIME ZONE,
    ADD COLUMN last_attempt_at TIMESTAMP WITH TIME ZONE;
~~~

Truy vấn claim có thể lọc record còn hạn:

~~~sql
SELECT *
FROM notification_outbox
WHERE status IN ('PENDING', 'RETRY_WAIT')
  AND next_attempt_at <= CURRENT_TIMESTAMP
  AND useful_until > CURRENT_TIMESTAMP
ORDER BY next_attempt_at, created_at
FOR UPDATE SKIP LOCKED;
~~~

Cú pháp khóa phụ thuộc database; SKIP LOCKED chỉ là một ví dụ cho hệ thống hỗ trợ tính năng này. Cần có một tiến trình riêng tìm các record PENDING/RETRY_WAIT đã hết hạn và chuyển sang EXPIRED. Không chỉ lọc bỏ chúng khỏi query, vì nếu không cập nhật trạng thái thì backlog metric và báo cáo vận hành sẽ giữ các record như thể chúng vẫn đang chờ.

Sau khi claim, commit transaction ngắn trước khi gọi Slack. Trước khi network call, đọc lại trạng thái hoặc dùng cơ chế version/lease để tránh worker tiếp tục gửi một record đã bị đánh dấu EXPIRED hoặc SUPERSEDED bởi luồng khác.

## 8. Xử lý notification đã bị thay thế hoặc sự kiện đã kết thúc

Deadline theo thời gian là một lớp bảo vệ; trạng thái nghiệp vụ có thể làm notification hết giá trị sớm hơn. Ví dụ, cảnh báo “dịch vụ đang lỗi” được tạo lúc 10:00, nhưng dịch vụ phục hồi lúc 10:02. Đến 10:05, cảnh báo cũ vẫn chưa hết TTL 15 phút nhưng không còn đúng với trạng thái hiện tại.

Nên hỗ trợ trạng thái SUPERSEDED hoặc CANCELLED cho notification đã bị thay thế/hủy:

- Khi incident đóng, đánh dấu các notification chưa gửi về trạng thái phù hợp hoặc tạo thông báo phục hồi riêng.
- Khi một báo cáo mới thay thế báo cáo cũ, đánh dấu bản cũ SUPERSEDED.
- Khi giao dịch bị hủy, hủy các reminder chưa gửi của giao dịch đó.
- Khi một người đã nhận xử lý, hủy reminder “chưa có người nhận” nếu nội dung đó không còn đúng.

Trước khi gửi, worker có thể kiểm tra trạng thái hiện tại của aggregate hoặc một version number đã lưu. Nếu nội dung được tạo từ snapshot cũ, không gửi nó sau khi aggregate đã chuyển sang trạng thái mới hơn. Với sự kiện audit bắt buộc phải giữ lại, không xóa event; hãy gửi loại thông báo tổng kết phù hợp hoặc giữ nó trong hệ thống audit mà không phát cảnh báo thời gian thực đã lỗi thời.

## 9. Khi hết hạn nhưng lần gửi trước có kết quả không xác định

Không phải mọi notification hết hạn đều có thể đánh dấu EXPIRED một cách chắc chắn. Nếu worker chưa từng bắt đầu request nào, hoặc lần thử cuối nhận lỗi từ chối rõ ràng, có thể đánh dấu EXPIRED vì không có message được chấp nhận trong lần đó.

Nếu lần thử cuối timeout sau khi Slack có thể đã tạo message, trạng thái thực tế vẫn chưa rõ. Hết deadline chỉ có nghĩa không được bắt đầu thêm lần gửi mới; nó không chứng minh message chưa xuất hiện.

| Trạng thái trước khi hết hạn | Hành động khi deadline qua |
|---|---|
| PENDING, chưa gửi lần nào | EXPIRED |
| RETRY_WAIT sau HTTP 429 hoặc lỗi từ chối rõ ràng | EXPIRED |
| Đã vượt max attempts với kết quả từ chối rõ ràng | FAILED hoặc EXPIRED theo chính sách |
| UNKNOWN sau timeout có thể đã được Slack xử lý | UNKNOWN_EXPIRED hoặc RECONCILIATION_REQUIRED |
| Đã có response thành công | SENT, kể cả khi response được quan sát sau mốc deadline; ghi nhận độ trễ để điều tra |

Nếu dùng Web API và response có channel/ts, có thể lưu message reference khi response thành công. Với Incoming Webhook, response chuẩn chỉ cho biết Slack chấp nhận request, không trả timestamp message; không tự tạo một ts giả để đánh dấu message. Nếu cần đối soát, dùng correlation ID và quyền đọc phù hợp, hoặc chuyển trường hợp mơ hồ sang quy trình vận hành.

## 10. Deadline và timeout của request

Không đặt HTTP timeout dài hơn toàn bộ thời gian hữu ích còn lại. Trước khi gửi, tính thời gian còn lại và đặt timeout của request không vượt quá budget mà chính sách cho phép. Điều này tránh một worker giữ thread quá lâu cho một cảnh báo gần hết hạn.

Tuy nhiên, timeout ở client không hủy chắc chắn thao tác ở phía Slack. Nếu client timeout, Slack vẫn có thể đã nhận và tạo message. Vì vậy:

- Timeout ngắn giúp giải phóng tài nguyên, nhưng có thể làm tăng số kết quả UNKNOWN.
- Deadline chặn lần gửi mới sau khi thông báo hết giá trị, nhưng không thể thu hồi request đã gửi.
- Nếu response thành công về sau, ghi nhận kết quả theo response; không gửi thêm một message khác chỉ vì thời gian đã trôi qua.
- Nếu response không về, áp dụng chính sách UNKNOWN và đối soát; không coi timeout là bằng chứng chắc chắn Slack chưa nhận.

Với yêu cầu “Slack phải chấp nhận trước thời điểm T”, hãy dành một khoảng an toàn trước T để bắt đầu request. Không thể bảo đảm thời điểm Slack xử lý chỉ bằng cách đặt useful_until = T và khởi chạy request đúng sát mốc đó.

## 11. Đồng hồ, múi giờ và sai lệch thời gian

Deadline cần được so sánh nhất quán giữa các instance và database:

- Lưu thời điểm tuyệt đối bằng UTC/Instant, không lưu chuỗi giờ địa phương không có offset.
- Đồng bộ đồng hồ máy chủ bằng NTP hoặc cơ chế tương đương.
- Dùng Clock được inject trong Java để test và kiểm soát thời gian hiện tại.
- Dùng đồng hồ monotonic cho đo duration hoặc timeout trong một process nếu cần; không lưu monotonic timestamp vào database vì không có ý nghĩa giữa các process/restart.
- Khi claim bằng database time nhưng kiểm tra cuối bằng app time, theo dõi clock skew và chọn một nguồn thời gian nhất quán cho chính sách.

Không cộng TTL vào thời điểm worker chạy nếu event đã xảy ra trước đó. Cũng không dùng múi giờ của người nhận để quyết định deadline kỹ thuật; múi giờ chỉ nên ảnh hưởng cách hiển thị thời gian trong message.

## 12. Quan sát thông báo hết hạn

Thông báo hết hạn là một kết quả delivery cần được đo lường, không nên bị bỏ khỏi báo cáo như thể chưa từng tồn tại. Một số metric hữu ích:

| Metric | Ý nghĩa |
|---|---|
| notification_expired_total | Số notification hết hạn trước khi được gửi |
| notification_superseded_total | Số notification bị thay thế bởi trạng thái mới |
| notification_deadline_remaining_at_attempt | Thời gian còn lại khi bắt đầu request |
| notification_queue_age | Tuổi notification khi worker claim |
| notification_retry_after_beyond_deadline_total | Số lần Retry-After đẩy lần thử kế tiếp ra ngoài cửa sổ hữu ích |
| notification_unknown_expired_total | Số notification hết hạn sau lần gửi có kết quả không xác định |
| notification_late_success_total | Số lần nhận response thành công sau mốc hữu ích theo đồng hồ ứng dụng |

Log nên có notification ID, event ID, destination key, event occurred time, useful-until, attempt count, next attempt time và kết quả đã chuẩn hóa. Không log token, webhook URL hoặc payload chứa dữ liệu nhạy cảm. Dashboard cần phân biệt EXPIRED với FAILED: EXPIRED có thể là hành vi đúng theo chính sách, còn FAILED thường cho biết delivery không thành công vì lỗi.

Nếu tỷ lệ hết hạn tăng, điều tra queue backlog, worker concurrency, Slack rate limit, timeout và TTL được chọn. Không đơn giản kéo dài deadline để làm metric đẹp hơn; xác nhận thông báo còn hữu ích sau khoảng thời gian mới trước khi thay chính sách.

## 13. Kiểm thử deadline và retry

Nên dùng Clock.fixed hoặc clock giả để kiểm tra thời gian xác định, không dùng Thread.sleep để chờ deadline thật.

Các trường hợp cần kiểm thử:

1. **Còn đủ thời gian:** notification PENDING được gửi khi useful-until còn xa.
2. **Đã hết hạn trước lần đầu:** worker đánh dấu EXPIRED và không gọi Slack.
3. **Hết hạn sau khi claim:** worker kiểm tra lại và không gửi.
4. **Hết hạn khi resolve destination:** kiểm tra cuối trước network call ngăn request cũ được gửi.
5. **Retry trước deadline:** lỗi tạm thời tạo next-attempt-at nằm trong cửa sổ hữu ích.
6. **Retry-After vượt deadline:** không schedule lần thử mới; đánh dấu EXPIRED nếu lần trước bị từ chối rõ ràng.
7. **Backoff vượt deadline:** không tiếp tục retry chỉ vì attempt count chưa đạt giới hạn.
8. **Queue backlog:** worker chạy trễ phải bỏ qua hoặc supersede notification đã cũ.
9. **Event đến trễ:** deadline được tính từ event occurred time theo chính sách, không reset từ lúc nhận.
10. **Aggregate đã đổi trạng thái:** notification cũ bị SUPERSEDED hoặc CANCELLED trước khi gửi.
11. **Timeout không rõ kết quả:** hết deadline chuyển UNKNOWN_EXPIRED/đối soát, không khẳng định message chưa được tạo.
12. **Request đang in-flight:** client timeout không khiến worker gửi lại ngay hoặc giả định request phía Slack đã bị hủy.
13. **Clock boundary:** tại đúng useful_until, quyết định không bắt đầu request mới.
14. **Max attempts:** hết số lần thử được xử lý riêng với hết deadline.
15. **Clock skew:** các instance và database so sánh thời gian theo nguồn thống nhất.

Một unit test cho policy có thể kiểm tra:

~~~java
@Test
void doesNotStartAttemptAtOrAfterDeadline() {
    Instant deadline = Instant.parse("2026-12-13T10:00:00Z");
    Clock clock = Clock.fixed(deadline, ZoneOffset.UTC);
    DeliveryDeadlinePolicy policy = new DeliveryDeadlinePolicy(clock);

    var decision = policy.beforeAttempt(
        deadline,
        0,
        5,
        Duration.ofSeconds(2)
    );

    assertEquals(DeliveryDeadlinePolicy.Decision.EXPIRED, decision);
}
~~~

Test này xác nhận ranh giới thời gian: khi now bằng useful-until, không bắt đầu request mới. Các test riêng cần xác nhận Retry-After, max attempts và trạng thái UNKNOWN được xử lý đúng.

## 14. Checklist trước mỗi lần gửi lại

- Notification có useful_until được tính từ sự kiện hoặc chính sách nghiệp vụ ban đầu không?
- Deadline có bị reset ngoài ý muốn sau mỗi retry không?
- Worker đã kiểm tra thời hạn khi claim, sau claim và ngay trước network call chưa?
- Trạng thái aggregate có cho biết notification đã bị hủy hoặc supersede không?
- Số lần thử còn trong giới hạn và request còn đủ thời gian thực hiện không?
- Retry-After đã được tôn trọng và next_attempt_at có còn trước deadline không?
- Nếu retry vượt deadline, kết quả lần trước là từ chối rõ ràng hay UNKNOWN?
- Nếu UNKNOWN, hệ thống có giữ trạng thái đối soát thay vì giả định Slack chưa tạo message không?
- Request timeout có phù hợp với thời gian còn lại không?
- Record EXPIRED/UNKNOWN_EXPIRED có được lưu để đo lường và audit không?
- Metric và log có phân biệt hết hạn, thất bại, superseded và late success không?

Kiểm tra thời hạn trước mỗi lần gửi lại giúp hệ thống tránh phát cảnh báo đã cũ, tôn trọng rate limit và dành tài nguyên cho những thông báo còn giá trị. Hãy tính deadline một lần từ thời điểm sự kiện, lưu cùng outbox record, kiểm tra lại sát thời điểm gọi Slack và không retry nếu khoảng chờ mới vượt cửa sổ hữu ích. Khi lần gửi trước có kết quả không xác định, hết hạn chỉ ngăn lần gửi tiếp theo; nó không chứng minh Slack chưa tạo message. Phân biệt rõ các trạng thái này giúp Java/Spring gửi thông báo đúng lúc mà không tạo thêm nhiễu.
