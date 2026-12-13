# Quản lý lịch trùng sau retry hoặc khi nhiều instance cùng lập lịch

Khi một hệ thống thông báo Slack chạy trên nhiều instance hoặc phải thử lại message sau lỗi tạm thời, cùng một thời điểm lịch có thể bị xử lý nhiều lần. Nếu mỗi lần retry tạo một bản ghi lịch mới, hoặc mỗi pod tự chạy scheduler mà không có cơ chế claim chung, người nhận có thể nhận nhiều message giống nhau.

Cách xử lý bền vững là tách bốn khái niệm: **lịch định kỳ**, **occurrence của một lần lịch đến hạn**, **delivery tới từng destination**, và **attempt gửi**. Một occurrence chỉ được tạo một lần bằng khóa duy nhất trong database. Mỗi delivery có thể có nhiều attempt, nhưng retry tiếp tục trên cùng delivery đó. Nhiều instance dùng transaction, row lock hoặc lease để chia việc; Slack API chỉ được gọi sau khi đã claim công việc và commit trạng thái claim.

Trong module SUPPORT_NOTIFICATION_SLACK, mô hình này giúp ứng dụng Java/Spring tránh gửi trùng khi retry, restart, autoscaling hoặc nhiều pod cùng chạy @Scheduled. Bài học cũng trình bày cách xử lý misfire, múi giờ, daylight saving time (DST), lease hết hạn và giới hạn thực tế của bảo đảm exactly-once khi gửi tới Slack.

## 1. Phân biệt schedule, occurrence, delivery và attempt

Bốn thực thể này có vòng đời khác nhau:

| Thực thể | Ví dụ | Vai trò |
|---|---|---|
| Schedule | Gửi báo cáo vận hành mỗi ngày lúc 08:00 | Quy tắc và cấu hình lặp |
| Occurrence | Lần chạy của lịch ngày 13/12/2026 lúc 08:00 | Một lần đến hạn cụ thể |
| Delivery | Gửi occurrence đó tới channel OPS_REPORTS | Một đích nhận cụ thể |
| Attempt | Lần gọi chat.postMessage thứ hai của delivery | Một lần thử gửi tới provider |

Ví dụ một schedule gửi báo cáo hằng ngày tới hai channel. Schedule tạo một occurrence cho ngày đó. Occurrence tạo hai delivery: một cho OPS_REPORTS, một cho TEAM_SUPPORT. Nếu delivery đầu tiên gặp HTTP 429 rồi thử lại ba lần, nó vẫn là cùng một delivery với ba attempt. Không tạo occurrence mới cho từng lần retry.

~~~mermaid
flowchart TD
    S[Schedule definition] --> O[One occurrence for a scheduled time]
    O --> D1[Delivery to OPS_REPORTS]
    O --> D2[Delivery to TEAM_SUPPORT]
    D1 --> A1[Attempt 1: HTTP 429]
    D1 --> A2[Attempt 2: accepted]
    D2 --> B1[Attempt 1: accepted]
~~~

Nếu gộp cả bốn khái niệm vào một bảng scheduled_notification, hệ thống dễ nhầm lần chạy định kỳ với lần gửi lại. Khi đó, retry có thể tạo một lịch mới, làm thay đổi next_run_at hoặc gửi lặp cho cùng một kỳ.

Hãy giữ một định danh ổn định cho occurrence và delivery. Mọi lần retry của cùng delivery phải giữ nguyên định danh đó; chỉ attempt_no, trạng thái và thời điểm thử tiếp theo thay đổi.

## 2. Vì sao nhiều instance có thể tạo lịch trùng?

Trong Spring, method có @Scheduled chạy trên từng application instance. Nếu deployment có bốn pod, mỗi pod có scheduler riêng. Cùng một cron expression không có nghĩa chỉ một pod thực thi.

Ví dụ:

- Pod A chạy lịch báo cáo lúc 08:00 và tạo occurrence.
- Pod B cũng chạy lịch lúc 08:00 và tạo occurrence giống hệt.
- Pod C khởi động lại, đọc lịch vẫn đến hạn vì next_run_at chưa được cập nhật và tạo thêm occurrence.
- Worker gửi thất bại tạm thời, retry handler tạo một scheduled job mới thay vì cập nhật delivery cũ.

Các nguyên nhân thường gặp:

| Nguyên nhân | Hậu quả |
|---|---|
| @Scheduled chạy trên mọi replica | Nhiều instance cùng materialize một lần lịch |
| Không có unique constraint cho occurrence | Hai transaction có thể cùng insert bản ghi giống nhau |
| Cập nhật next_run_at tách khỏi insert occurrence | Crash giữa hai thao tác khiến lịch bị tạo lại hoặc bị bỏ qua |
| Retry tạo occurrence mới | Một kỳ lịch có nhiều bản ghi và nhiều message |
| Lease hết hạn trong khi worker cũ còn chạy | Worker mới có thể gửi cùng delivery |
| Scheduler chạy bù không có giới hạn | Sau downtime, nhiều kỳ cũ được phát thành burst |
| Thay đổi múi giờ hoặc DST không có quy tắc | Một slot giờ địa phương có thể bị bỏ qua hoặc chạy hai lần |

Không thể giải quyết tất cả bằng một biến static, synchronized hoặc AtomicBoolean. Các cơ chế này chỉ phối hợp thread trong một JVM. Mỗi pod có heap và lock riêng.

## 3. Tạo occurrence key ổn định

Một occurrence cần có khóa xác định lần chạy logic. Cách phổ biến là kết hợp schedule ID với thời điểm chạy đã được giải quyết:

- schedule_id: định danh lịch.
- scheduled_for: thời điểm occurrence dự kiến chạy, lưu dưới dạng instant UTC.
- occurrence_key: khóa duy nhất được tạo từ schedule và slot lịch.

Nếu một lịch chỉ chạy một lần tại mỗi instant, có thể dùng schedule_id + scheduled_for làm unique key. Nếu lịch có phiên bản hoặc có chính sách DST đặc biệt, khóa cần phản ánh chính sách đó.

Ví dụ:

~~~text
schedule_id = sched-ops-daily
scheduled_for = 2026-12-13T01:00:00Z
occurrence_key = sched-ops-daily:2026-12-13T01:00:00Z
~~~

Không dùng thời điểm worker thực sự bắt đầu xử lý làm occurrence key. Nếu hai pod khởi động lệch nhau vài mili giây, chúng sẽ tạo hai khóa khác nhau dù đang xử lý cùng một slot lịch.

Khóa phải đại diện cho **thời điểm dự kiến của lịch**, không phải thời điểm thực thi hoặc thời điểm retry. Retry không tạo occurrence key mới.

## 4. Thiết kế schema lưu lịch và delivery

Một mô hình dữ liệu có thể gồm các bảng sau. SQL dưới đây dùng cú pháp gần PostgreSQL; cần điều chỉnh kiểu ID, JSON và timestamp theo database của dự án.

~~~sql
CREATE TABLE notification_schedule (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    timezone_id VARCHAR(80) NOT NULL,
    recurrence_spec VARCHAR(200) NOT NULL,
    next_fire_at TIMESTAMPTZ NOT NULL,
    misfire_policy VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE notification_occurrence (
    id UUID PRIMARY KEY,
    schedule_id UUID NOT NULL REFERENCES notification_schedule(id),
    occurrence_key VARCHAR(220) NOT NULL,
    scheduled_for TIMESTAMPTZ NOT NULL,
    status VARCHAR(24) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    UNIQUE (schedule_id, occurrence_key)
);

CREATE TABLE notification_delivery (
    id UUID PRIMARY KEY,
    occurrence_id UUID NOT NULL REFERENCES notification_occurrence(id),
    destination_key VARCHAR(120) NOT NULL,
    status VARCHAR(24) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_attempt_at TIMESTAMPTZ,
    lease_owner VARCHAR(120),
    lease_until TIMESTAMPTZ,
    claim_version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL,
    UNIQUE (occurrence_id, destination_key)
);

CREATE TABLE notification_delivery_attempt (
    id UUID PRIMARY KEY,
    delivery_id UUID NOT NULL REFERENCES notification_delivery(id),
    attempt_no INTEGER NOT NULL,
    outcome VARCHAR(24),
    provider_error_code VARCHAR(160),
    http_status INTEGER,
    retry_after_seconds INTEGER,
    attempt_state VARCHAR(24) NOT NULL,
    claimed_at TIMESTAMPTZ NOT NULL,
    request_started_at TIMESTAMPTZ,
    response_received_at TIMESTAMPTZ,
    completed_at TIMESTAMPTZ,
    UNIQUE (delivery_id, attempt_no)
);
~~~

Ý nghĩa của các unique constraint:

- UNIQUE (schedule_id, occurrence_key) ngăn một slot lịch tạo nhiều occurrence.
- UNIQUE (occurrence_id, destination_key) ngăn một occurrence tạo nhiều delivery trùng cho cùng destination.
- UNIQUE (delivery_id, attempt_no) ngăn ghi trùng cùng một số thứ tự attempt.

Nếu một destination cần nhận hai loại thông báo khác nhau trong cùng occurrence, hãy đưa loại thông báo hoặc route variant vào khóa delivery. Không bỏ unique constraint chỉ để xử lý một trường hợp nghiệp vụ chưa được mô hình hóa.

Bảng attempt giữ lịch sử từng lần gọi Slack. Không ghi đè lỗi cũ khi retry thành công; thông tin của lần đầu vẫn cần cho chẩn đoán và đo tỷ lệ rate limit.

## 5. Materialize lịch bằng một transaction

Scheduler không nên gửi message trực tiếp. Nhiệm vụ của nó là tìm schedule đến hạn, tạo occurrence bền vững và cập nhật lần chạy tiếp theo. Worker khác sẽ nhận delivery và gọi Slack.

Với nhiều instance, các pod có thể cùng poll bảng schedule. Database row lock giúp mỗi transaction lấy một nhóm lịch khác nhau. Ví dụ với PostgreSQL:

~~~sql
BEGIN;

SELECT id, timezone_id, recurrence_spec, next_fire_at, misfire_policy, version
FROM notification_schedule
WHERE enabled = TRUE
  AND next_fire_at <= CURRENT_TIMESTAMP
ORDER BY next_fire_at
FOR UPDATE SKIP LOCKED
LIMIT 50;

-- Application calculates due occurrences while holding these row locks.
-- Insert occurrences and delivery rows with conflict-safe unique keys.
-- Advance next_fire_at and increment version.

COMMIT;
~~~

Trong một transaction:

1. Claim các schedule đến hạn bằng FOR UPDATE SKIP LOCKED.
2. Tính các occurrence cần tạo theo recurrence rule và misfire policy.
3. Insert occurrence bằng unique key.
4. Insert delivery cho từng destination bằng unique key.
5. Cập nhật next_fire_at, version và updated_at.
6. Commit.

Insert occurrence nên chịu được việc chạy lại. Ví dụ PostgreSQL:

~~~sql
INSERT INTO notification_occurrence (
    id, schedule_id, occurrence_key, scheduled_for, status, created_at
)
VALUES (
    :id, :schedule_id, :occurrence_key, :scheduled_for, 'PENDING', CURRENT_TIMESTAMP
)
ON CONFLICT (schedule_id, occurrence_key) DO NOTHING;
~~~

Tương tự, insert delivery dùng ON CONFLICT (occurrence_id, destination_key) DO NOTHING. Unique constraint là lớp bảo vệ cuối cùng ngay cả khi có bug hoặc một code path khác bỏ qua row lock.

Điểm quan trọng là insert occurrence và cập nhật next_fire_at nằm trong cùng transaction. Nếu transaction rollback, cả hai cùng rollback. Nếu process chết sau commit, occurrence vẫn tồn tại và worker có thể tiếp tục xử lý sau khi ứng dụng khởi động lại.

Không gọi Slack API trong transaction materialize. HTTP call có thể chậm hoặc timeout; giữ row lock trong thời gian đó làm giảm throughput và gây tranh chấp không cần thiết.

## 6. Tích hợp với Spring @Scheduled

Một method @Scheduled có thể chạy trên mọi replica, nhưng mỗi lần gọi chỉ làm công việc materialize an toàn bằng database:

~~~java
@Component
public class NotificationSchedulePoller {
    private final ScheduleMaterializer materializer;
    private final Clock clock;

    public NotificationSchedulePoller(
            ScheduleMaterializer materializer,
            Clock clock) {
        this.materializer = materializer;
        this.clock = clock;
    }

    @Scheduled(fixedDelayString = "${notification.scheduler.poll-delay:5000}")
    public void poll() {
        materializer.materializeDueSchedules(clock.instant(), 50);
    }
}
~~~

Phương thức materializer chạy transaction:

~~~java
@Service
public class ScheduleMaterializer {
    private final NotificationScheduleRepository schedules;
    private final OccurrenceRepository occurrences;
    private final DeliveryRepository deliveries;
    private final RecurrencePlanner planner;

    @Transactional
    public void materializeDueSchedules(Instant now, int batchSize) {
        List<NotificationSchedule> due =
                schedules.lockDueSchedules(now, batchSize);

        for (NotificationSchedule schedule : due) {
            PlannedOccurrences plan = planner.plan(schedule, now);

            for (Instant scheduledFor : plan.dueInstants()) {
                String key = schedule.id() + ":" + scheduledFor;
                UUID occurrenceId = occurrences.insertIfAbsent(
                        schedule.id(), key, scheduledFor);

                deliveries.insertTargetsIfAbsent(
                        occurrenceId, schedule.destinationKeys());
            }

            schedules.advance(
                    schedule.id(),
                    plan.nextFireAt(),
                    schedule.version());
        }
    }
}
~~~

Các repository method là API nội bộ minh họa. lockDueSchedules phải thực sự khóa hàng trong transaction; insertIfAbsent phải dựa vào unique constraint và luôn trả về ID của occurrence hiện có hoặc mới tạo. Sau đó insertTargetsIfAbsent có thể đối soát delivery rows còn thiếu; unique key bảo đảm không tạo delivery trùng.

version hỗ trợ optimistic concurrency khi cập nhật lịch. Nếu dùng row lock xuyên suốt transaction, version vẫn hữu ích khi có luồng chỉnh sửa schedule khác hoặc khi cập nhật qua một code path không giữ lock.

## 7. Claim delivery để nhiều worker chia việc

Sau khi occurrence và delivery được tạo, nhiều worker có thể lấy delivery đang chờ. Mỗi worker phải claim một bản ghi trong transaction ngắn trước khi gọi Slack.

Một câu lệnh claim theo PostgreSQL có thể dùng CTE:

~~~sql
WITH candidates AS (
    SELECT id
    FROM notification_delivery
    WHERE status IN ('PENDING', 'RETRY')
      AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP)
      AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP)
    ORDER BY COALESCE(next_attempt_at, created_at), created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 25
)
UPDATE notification_delivery d
SET status = 'SENDING',
    lease_owner = :worker_id,
    lease_until = CURRENT_TIMESTAMP + INTERVAL '60 seconds',
    claim_version = claim_version + 1,
    updated_at = CURRENT_TIMESTAMP
FROM candidates c
WHERE d.id = c.id
RETURNING d.*;
~~~

Transaction claim commit trước khi worker gọi Slack. worker_id nên nhận diện instance và process đủ rõ để điều tra; claim_version tăng mỗi lần claim tạo một fencing version nội bộ.

Sau khi gọi Slack, worker cập nhật kết quả có điều kiện:

~~~sql
UPDATE notification_delivery
SET status = :new_status,
    next_attempt_at = :next_attempt_at,
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :delivery_id
  AND lease_owner = :worker_id
  AND claim_version = :claim_version;
~~~

Nếu số hàng được cập nhật bằng 0, worker không còn sở hữu claim hiện tại. Nó không được ghi đè trạng thái của worker mới hơn. Lưu ý: fencing version này bảo vệ cập nhật database; Slack không nhận version đó nên nó không thể ngăn một request cũ đã chạy tiếp tục tạo message bên ngoài.

Không giữ transaction claim mở trong lúc gọi Slack. Transaction ngắn giúp worker khác tiếp tục claim các delivery khác.

## 8. Retry phải tiếp tục trên cùng delivery

Đây là quy tắc cốt lõi để tránh lịch trùng: retry là một attempt mới của cùng delivery, không phải một occurrence mới và cũng không phải một schedule mới.

Ví dụ:

- Schedule tạo occurrence O-20261213-0800.
- Occurrence tạo delivery D-OPS-REPORTS.
- Attempt 1 bị Slack trả HTTP 429.
- Worker đặt next_attempt_at của delivery thành thời điểm sau Retry-After, tăng attempt_count và ghi attempt 1.
- Khi đến thời điểm đó, worker claim lại chính D-OPS-REPORTS và tạo attempt 2.
- Nếu attempt 2 thành công, delivery chuyển SENT; occurrence hoàn tất khi các destination cần thiết đã có kết quả cuối.

Không tạo O-20261213-0800-retry-1. Không cộng thêm một slot vào next_fire_at. Không gọi recurrence planner để tạo lịch mới chỉ vì một delivery bị lỗi.

Bảng quyết định retry:

| Kết quả attempt | Cách xử lý delivery |
|---|---|
| Slack ok=true | SENT, lưu channel/ts nếu có |
| HTTP 429 | RETRY, đặt next_attempt_at theo Retry-After |
| Lỗi mạng chắc chắn chưa gửi request | RETRY với backoff có giới hạn |
| missing_scope, invalid_auth, channel_not_found | FAILED hoặc BLOCKED, chờ sửa cấu hình/quyền |
| Timeout sau khi request có thể đã tới Slack | RECONCILE, không retry mù |
| Hết số lần thử hoặc quá deadline | FAILED hoặc đưa vào dead-letter workflow |

Ví dụ cập nhật retry:

~~~sql
UPDATE notification_delivery
SET status = 'RETRY',
    attempt_count = attempt_count + 1,
    next_attempt_at = :retry_at,
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :delivery_id
  AND lease_owner = :worker_id
  AND claim_version = :claim_version;
~~~

Attempt record nên được insert trong cùng transaction cập nhật delivery. Đảm bảo attempt_no tăng theo delivery và unique constraint ngăn hai worker ghi cùng attempt. Nếu worker mất quyền sở hữu trước khi lưu kết quả, cần lưu thông tin attempt ở nơi phù hợp và đưa delivery vào đối soát thay vì ghi đè trạng thái mới.

## 9. Vì sao lock hoặc lease không đủ để bảo đảm gửi đúng một lần?

Distributed lock giúp các instance phối hợp claim công việc. Nhưng một lock không thể làm Slack và database cùng commit trong một transaction.

Tình huống nguy hiểm:

1. Worker A claim delivery.
2. A gửi chat.postMessage.
3. Slack tạo message và trả response.
4. A bị crash trước khi lưu SENT.
5. Lease hết hạn.
6. Worker B nhận lại delivery và gửi lần nữa.

Slack có thể nhận hai message dù database chỉ có một delivery row. Unique constraint không ngăn được side effect đã xảy ra ở provider.

Một tình huống khác: A bị pause lâu hơn lease, B lấy lease mới, nhưng A tiếp tục chạy sau khi tỉnh lại. claim_version ngăn A ghi đè trạng thái database của B; nó không ngăn request Slack mà A đang thực hiện.

Vì vậy:

- Lease nên dài hơn timeout request dự kiến và có heartbeat nếu tác vụ dài.
- Worker phải kiểm tra còn sở hữu claim trước khi bắt đầu gửi nếu có khoảng chờ giữa claim và send.
- Khi lease hết hạn trong trạng thái SENDING, mặc định chuyển sang RECONCILE nếu không biết request đã được gửi hay chưa.
- Không tự động biến mọi SENDING hết lease thành PENDING.
- Lưu attempt state như CLAIMED, REQUEST_STARTED, RESPONSE_RECEIVED để phân biệt crash trước và sau khi gọi provider.
- Nếu Slack method không cung cấp idempotency key cho thao tác đó, không tuyên bố hệ thống có exactly-once delivery.

Có thể thêm correlation ID của occurrence vào message metadata hoặc nội dung phù hợp để hỗ trợ tìm kiếm và đối soát. Correlation ID giúp nhận diện message cùng sự kiện; nó không khiến Slack tự loại bỏ request trùng.

## 10. Xử lý retry theo HTTP 429 và lỗi tạm thời

Slack có thể trả HTTP 429 cùng header Retry-After. Worker phải lưu thời điểm retry và không gửi sớm hơn thời điểm đó.

Cách tính:

~~~java
Instant retryAt = clock.instant()
        .plusSeconds(retryAfterSeconds)
        .plus(jitterDuration);
~~~

jitterDuration chỉ được cộng thêm thời gian chờ, không được làm lần thử sớm hơn Retry-After. Với lỗi tạm thời không có header, có thể dùng exponential backoff có giới hạn:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^{n-1}) + jitter
\]

Cần giới hạn số lần thử, tổng thời gian retry và deadline nghiệp vụ. Một báo cáo hàng ngày có thể chấp nhận retry lâu hơn một cảnh báo sự cố khẩn cấp.

Không retry lỗi vĩnh viễn như token bị revoke hoặc payload không hợp lệ. Không retry timeout có kết quả chưa xác định mà chưa có quyết định đối soát.

Nếu nhiều delivery cùng workspace/channel bị rate limit, cần phối hợp limiter theo workspace và channel như bài học rate limiting. Mỗi delivery có next_attempt_at riêng, nhưng limiter vẫn phải kiểm soát tốc độ tổng để nhiều worker không cùng gửi ngay sau khi hết thời gian chờ.

## 11. Lease hết hạn và quy trình phục hồi

Worker có thể chết sau khi claim. Một reaper job định kỳ tìm delivery SENDING có lease_until đã qua.

Không nên mặc định đưa tất cả về PENDING. Hãy xem attempt state:

| Trạng thái attempt gần nhất | Hành động khi lease hết hạn |
|---|---|
| Chưa bắt đầu request, chỉ mới claim | Có thể đưa về RETRY/PENDING |
| Đã đánh dấu REQUEST_STARTED, không có response | RECONCILE vì provider có thể đã nhận |
| Đã lưu response chấp nhận nhưng chưa cập nhật delivery | Phục hồi từ attempt record và hoàn tất SENT |
| Đã lưu response lỗi có thể retry | Đặt RETRY theo thời điểm đã tính |
| Đã lưu lỗi vĩnh viễn | FAILED hoặc BLOCKED |

Để làm được điều này, attempt cần có attempt_state như CLAIMED, REQUEST_STARTED, RESPONSE_RECEIVED hoặc COMPLETED, cùng các timestamp claimed_at, request_started_at, response_received_at và completed_at. outcome có thể để NULL cho tới khi có kết quả provider. Ghi dấu REQUEST_STARTED ngay trước khi gửi request, nhưng lưu ý crash giữa việc ghi dấu và thực sự gửi vẫn có thể khiến trạng thái bảo thủ hơn cần thiết. Đó là lựa chọn an toàn để tránh gửi trùng.

Reaper phải dùng update có điều kiện theo lease/version. Nếu worker cũ vừa hoàn thành và đã gia hạn lease, reaper không được thay đổi bản ghi mới hơn.

## 12. Lập lịch bù sau downtime: misfire policy

Khi ứng dụng ngừng hoạt động một thời gian, nhiều slot lịch có thể đã qua. Hệ thống cần quy tắc rõ ràng cho những slot bị lỡ:

| Chính sách | Hành vi | Phù hợp khi |
|---|---|---|
| CATCH_UP_ALL | Tạo occurrence cho mọi slot bị lỡ, có giới hạn batch | Mỗi kỳ đều có ý nghĩa nghiệp vụ |
| COALESCE | Gộp nhiều slot bị lỡ thành một occurrence tổng hợp | Báo cáo hoặc trạng thái có thể tổng hợp |
| SKIP_MISSED | Bỏ slot quá hạn, chuyển tới lần chạy tương lai | Thông báo thời điểm cũ không còn hữu ích |
| CATCH_UP_LATEST | Chỉ chạy slot gần nhất đã lỡ | Cần trạng thái mới nhất, không cần lịch sử từng kỳ |

Không để scheduler tạo hàng nghìn occurrence cùng lúc sau một lần downtime dài. Đặt giới hạn số occurrence bù mỗi chu kỳ, giới hạn tuổi tối đa của slot và điều tiết delivery queue.

Misfire policy áp dụng cho việc tạo occurrence bị lỡ. Nó không thay đổi cách retry một delivery đã được tạo. Retry của delivery vẫn tiếp tục trên cùng bản ghi, kể cả khi schedule đã chuyển sang kỳ tiếp theo.

## 13. Múi giờ và daylight saving time

Lịch 08:00 mỗi ngày là giờ địa phương, không phải một khoảng cách cố định 24 giờ. Nếu cộng 24 giờ vào instant trước đó, thời điểm local có thể thay đổi khi DST bắt đầu hoặc kết thúc.

Lưu cả:

- timezone_id, ví dụ Asia/Ho_Chi_Minh hoặc America/New_York.
- Recurrence rule theo giờ địa phương.
- scheduled_for dưới dạng instant UTC sau khi đã giải quyết timezone.
- Chính sách xử lý thời gian local không tồn tại hoặc xuất hiện hai lần khi DST chuyển đổi.

Ở vùng có DST, một giờ địa phương có thể không tồn tại khi đồng hồ tiến lên, hoặc xuất hiện hai lần khi đồng hồ lùi lại. Ứng dụng phải chọn chính sách: bỏ qua slot, đẩy tới giờ hợp lệ tiếp theo, chọn instant đầu tiên hoặc chạy cả hai instant. Occurrence key cần nhất quán với chính sách đã chọn.

Với Asia/Ho_Chi_Minh, lịch thông thường không có DST trong quy tắc hiện hành, nhưng nên lưu ZoneId thay vì hardcode offset +07:00. Điều này giúp cấu hình lịch di chuyển giữa các khu vực và chịu được thay đổi quy tắc timezone trong tương lai.

Không lưu lịch định kỳ chỉ bằng chuỗi cron và timezone thiếu kiểm tra. Hãy kiểm thử ngày chuyển DST của các timezone mà hệ thống hỗ trợ.

## 14. Khi nào dùng ShedLock hoặc Quartz?

Có thể dùng thư viện điều phối lịch thay vì tự viết toàn bộ cơ chế claim, nhưng cần hiểu chính xác điều gì được bảo đảm.

### ShedLock

ShedLock dùng lock lưu trong database hoặc một store dùng chung để hạn chế một instance chạy task tại cùng thời điểm. Nó phù hợp với scheduled poller hoặc một số job ngắn.

Tuy nhiên, ShedLock không tự tạo unique occurrence, không lưu lịch sử delivery và không bảo đảm Slack chỉ nhận một message. Nếu task chết hoặc lock hết hạn, job có thể chạy lại. Vẫn cần unique constraint, transaction và idempotency ở tầng occurrence/delivery.

Cấu hình lockAtMostFor phải dài hơn thời gian chạy tối đa dự kiến. Nếu task có thể chạy lâu hơn, cần cân nhắc heartbeat/lease phù hợp. Không đặt thời gian khóa quá dài đến mức sự cố khiến lịch ngừng hoạt động lâu.

### Quartz clustered với JDBC JobStore

Quartz có thể chạy clustered với JDBC JobStore để nhiều scheduler instance phối hợp trigger và job qua database. Nó hữu ích khi cần quản lý trigger, misfire và lịch phức tạp.

Dù dùng Quartz, thao tác gửi Slack vẫn là side effect bên ngoài database. Job có thể được chạy lại sau recovery hoặc timeout. Do đó, occurrence/delivery vẫn nên có khóa duy nhất và attempt history. Không coi cluster scheduler là cơ chế exactly-once cho provider API.

### Chọn cách triển khai

| Nhu cầu | Lựa chọn |
|---|---|
| Poll schedule đơn giản, có database sẵn | @Scheduled + row lock + unique constraint |
| Muốn giới hạn một poller chạy tại một thời điểm | ShedLock kết hợp unique occurrence |
| Lịch phức tạp, trigger và misfire cần quản lý tập trung | Quartz clustered + JDBC JobStore |
| Worker xử lý delivery nhiều và cần backpressure | Database outbox hoặc message queue |
| Chống tạo occurrence/delivery trùng | Unique constraint và idempotent insert trong mọi trường hợp |

Không cần thêm distributed lock nếu row locking và unique key đã giải quyết được vấn đề. Một lock bổ sung có thể làm hệ thống phức tạp hơn mà không tăng bảo đảm thực tế.

## 15. Sửa hoặc tắt schedule khi đã có occurrence

Khi người dùng chỉnh cron, timezone, destination hoặc nội dung, cần quy định ảnh hưởng tới occurrence đã được tạo:

- Occurrence PENDING có thể được giữ, hủy hoặc cập nhật theo policy.
- Delivery SENDING không nên bị xóa; cần chờ kết quả hoặc đưa vào reconciliation.
- Delivery RETRY có thể tiếp tục theo cấu hình cũ hoặc bị hủy nếu thay đổi schedule có hiệu lực ngay.
- Occurrence SENT là lịch sử, không được tạo lại chỉ vì schedule được chỉnh.
- Tắt schedule ngăn tạo occurrence tương lai; không tự động xóa các delivery đã materialize.

Có thể lưu schedule_version hoặc snapshot các thuộc tính cần thiết vào occurrence để biết message được tạo theo cấu hình nào. Nếu một thay đổi phải tạo một lần gửi mới ngay lập tức, hãy tạo event nghiệp vụ mới với idempotency key riêng, không tái sử dụng occurrence key của kỳ cũ.

## 16. Giữ thứ tự gửi khi có nhiều occurrence

Nếu lịch tạo occurrence mỗi phút nhưng delivery trước đó đang retry, delivery sau có thể được gửi trước. Đây là hành vi hợp lệ nếu thông báo độc lập, nhưng có thể gây nhầm với chuỗi cập nhật trạng thái.

Nếu cần giữ thứ tự theo destination:

- Partition queue theo workspace + destination key.
- Chỉ claim delivery tiếp theo khi không còn delivery trước đó đang chờ hoặc đang xử lý.
- Lưu scheduled_for và sequence_no để sắp thứ tự ổn định.
- Không để một destination lỗi chặn toàn bộ workspace nếu các destination khác độc lập.
- Đặt giới hạn thời gian chờ và chính sách bỏ qua/cách ly delivery bị kẹt.

Không nhất thiết giữ thứ tự toàn cục cho tất cả channel. Thứ tự nên được xác định theo phạm vi nghiệp vụ, ví dụ theo incident hoặc destination.

## 17. Kiểm thử chống lịch trùng và retry trùng

Unit test trong một JVM không đủ để xác nhận nhiều instance không tạo trùng. Cần test với database thật hoặc Testcontainers và nhiều transaction/worker đồng thời.

Các kịch bản quan trọng:

1. Hai scheduler instance cùng poll một schedule đến hạn: chỉ có một occurrence cho cùng occurrence_key.
2. Hai transaction insert cùng occurrence: unique constraint cho một bản ghi; transaction còn lại xử lý conflict an toàn.
3. Một occurrence có hai destination: mỗi destination chỉ có một delivery.
4. Retry ba lần: vẫn cùng delivery ID và occurrence ID, attempt number tăng lần lượt.
5. Slack trả 429: next_attempt_at tuân thủ Retry-After, không tạo schedule hoặc occurrence mới.
6. Worker crash trước khi gọi Slack: lease hết hạn có thể phục hồi an toàn.
7. Worker crash sau khi request đã gửi nhưng trước khi lưu response: delivery vào RECONCILE, không tự retry mù.
8. Lease hết hạn và worker cũ tỉnh lại: claim_version ngăn worker cũ ghi đè trạng thái database.
9. Reaper chạy đồng thời với worker hoàn thành: update có điều kiện bảo vệ trạng thái mới.
10. Transaction materialize rollback: occurrence và next_fire_at cùng rollback.
11. Downtime dài: misfire policy tạo số occurrence đúng theo cấu hình và giới hạn catch-up.
12. Schedule chạy theo timezone có DST: slot trùng hoặc không tồn tại được xử lý theo policy.
13. Schedule bị disable: không tạo occurrence tương lai nhưng delivery đã tạo vẫn theo policy.
14. Nhiều pod cùng xử lý queue: tổng attempt không bị nhân đôi do claim race.
15. Timeout sau khi Slack chấp nhận: reconciliation nhận diện trạng thái chưa xác định.

Dùng clock có thể thay thế trong test để mô phỏng thời gian. Không dùng Thread.sleep() để kiểm tra lịch; test sẽ chậm và không ổn định. Với SQL lock, cần ít nhất hai connection/transaction độc lập để kiểm tra cạnh tranh thật.

## 18. Theo dõi và vận hành

Theo dõi các metric giúp phát hiện duplicate hoặc scheduler backlog trước khi người nhận phản ánh:

- Số schedule đến hạn và số schedule bị trễ.
- Số occurrence được materialize trong mỗi poll.
- Số occurrence bị conflict khi insert.
- Số delivery theo trạng thái PENDING, SENDING, RETRY, SENT, FAILED, RECONCILE.
- Số attempt trung bình trên mỗi delivery.
- Số lease hết hạn và số claim bị từ chối do version không khớp.
- Số HTTP 429 và thời gian chờ theo workspace/channel.
- Số occurrence được tạo theo misfire policy.
- Số delivery có cùng correlation ID được phát hiện ở Slack khi đối soát.

Log nên có schedule_id, occurrence_id, delivery_id, attempt_no, destination_key, worker_id và claim_version. Không log bot token, webhook URL hoặc nội dung nhạy cảm. Correlation ID giúp truy dấu một message qua các lần retry và các instance.

Nếu phát hiện hai message trùng, hãy xác định trùng ở lớp nào: schedule materialize hai occurrence, một occurrence tạo hai delivery, hay một delivery có nhiều attempt mà lần trước đã được Slack chấp nhận nhưng response bị mất. Ba nguyên nhân này cần cách khắc phục khác nhau.

## 19. Checklist trước khi triển khai

- [ ] Đã tách schedule, occurrence, delivery và attempt.
- [ ] Mỗi occurrence có khóa ổn định theo slot lịch dự kiến.
- [ ] Database có unique constraint cho (schedule_id, occurrence_key).
- [ ] Mỗi destination chỉ có một delivery cho một occurrence theo khóa đã định.
- [ ] Insert occurrence và cập nhật next_fire_at nằm trong cùng transaction.
- [ ] Nhiều scheduler instance dùng row lock hoặc cơ chế claim dùng chung.
- [ ] Worker claim delivery bằng transaction ngắn và commit trước khi gọi Slack.
- [ ] Kết quả cập nhật delivery được bảo vệ bằng owner/version.
- [ ] Retry cập nhật cùng delivery, không tạo occurrence mới.
- [ ] HTTP 429 tôn trọng Retry-After; lỗi permanent không retry vô hạn.
- [ ] Timeout có thể đã tới Slack được chuyển sang reconciliation.
- [ ] Lease hết hạn không tự động biến mọi SENDING thành PENDING.
- [ ] Misfire policy và giới hạn catch-up đã được xác định.
- [ ] Recurrence dùng ZoneId và có quy tắc xử lý DST.
- [ ] ShedLock/Quartz, nếu dùng, không bị coi là thay thế unique key và idempotency.
- [ ] Đã kiểm thử nhiều transaction, nhiều instance, crash và retry.
- [ ] Log và metric có đủ ID để truy vết nhưng không lộ secret.

Một lịch chỉ nên tạo một occurrence cho mỗi slot dự kiến; mỗi occurrence chỉ tạo một delivery cho từng destination; delivery có thể có nhiều attempt nhưng vẫn giữ cùng định danh. Khi kết hợp unique constraint, transaction, claim/lease và quy trình đối soát, ứng dụng Java/Spring có thể chịu được retry, restart và nhiều instance mà giảm đáng kể nguy cơ gửi Slack trùng.
