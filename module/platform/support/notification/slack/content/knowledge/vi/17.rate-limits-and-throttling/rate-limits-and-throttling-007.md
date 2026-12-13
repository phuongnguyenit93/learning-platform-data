# Gộp thông báo, debounce và tạo bản tổng hợp để giảm nhiễu

Một dịch vụ Java/Spring có thể phát ra hàng trăm sự kiện giống nhau trong vài giây: health check thất bại liên tục, một API trả lỗi cho nhiều request, hoặc nhiều node cùng báo một sự cố database. Nếu gửi từng sự kiện thành một Slack message, channel nhanh chóng bị ngập, người trực khó nhận ra vấn đề chính và các cảnh báo quan trọng có thể bị bỏ sót.

Với hệ thống `SUPPORT_NOTIFICATION_SLACK`, nên kiểm soát lượng thông báo trước khi gọi Slack bằng ba kỹ thuật có mục đích khác nhau: **deduplication** loại sự kiện trùng, **debounce/grouping** gom các sự kiện gần nhau thành một nhóm, và **digest** gửi bản tổng hợp theo cửa sổ thời gian. Thiết kế đúng giúp giảm số message mà vẫn giữ được số lượng, thời điểm, mức độ và khả năng truy vết của sự kiện.

## 1. Phân biệt deduplication, grouping, debounce và digest

Các thuật ngữ liên quan nhưng không đồng nghĩa:

| Kỹ thuật | Cách hoạt động | Khi phù hợp |
| --- | --- | --- |
| Deduplication | Nhận diện cùng một sự kiện đã được xử lý bằng `eventId` hoặc fingerprint và không đếm/gửi lại như sự kiện mới | Producer retry cùng event hoặc cùng một alert bị phát lại |
| Grouping | Gom nhiều sự kiện liên quan theo một khóa như service, môi trường, loại lỗi hoặc incident | Nhiều lỗi cùng nguồn cần một cảnh báo chung |
| Debounce | Chờ một khoảng yên lặng sau sự kiện cuối; mỗi sự kiện mới có thể đẩy thời điểm gửi ra sau, thường kèm giới hạn chờ tối đa | Một đợt lỗi tăng nhanh rồi lắng xuống, chỉ cần thông báo khi đã ổn định |
| Digest | Tập hợp các sự kiện trong một cửa sổ cố định và gửi một bản tổng hợp theo lịch hoặc khi cửa sổ đóng | Báo cáo định kỳ, nhiều cảnh báo mức thấp hoặc thống kê theo nhóm |

Ví dụ: một monitor phát 80 sự kiện `database.connection_lost` trong 20 giây. Deduplication loại những lần phát lại cùng `eventId`. Grouping gom các sự kiện còn lại theo `database + prod + connection_lost`. Debounce đợi 10 giây không có sự kiện mới trước khi gửi. Digest có thể tổng hợp các nhóm cảnh báo `WARN` của 5 phút vừa qua thành một message định kỳ.

Không dùng một kỹ thuật thay cho tất cả. Deduplication bảo vệ khỏi sự kiện lặp; grouping quyết định sự kiện nào có quan hệ; debounce quyết định thời điểm phát thông báo sau khi đợt sự kiện lắng xuống; digest quyết định cách báo cáo nhiều sự kiện theo chu kỳ.

## 2. Chọn khóa gộp có ý nghĩa

Khóa gộp (group key) quyết định sự kiện nào sẽ nằm trong cùng một thông báo. Một khóa quá rộng sẽ gộp các vấn đề không liên quan; khóa quá hẹp sẽ gần như không giảm được số message.

Một khóa thường kết hợp:

- `service`: dịch vụ sở hữu sự kiện, ví dụ `payment-api`.
- `environment`: `prod`, `staging` hoặc `dev`.
- `eventType` hoặc `errorFamily`: loại lỗi đã chuẩn hóa, ví dụ `database.connection_lost`.
- `resourceKey`: tài nguyên hoặc dependency bị ảnh hưởng, nếu nó giúp phân biệt các sự cố.
- `routeKey`: nhóm nhận hoặc channel đích đã được xác định bởi routing policy.

Ví dụ khóa gộp:

```text
payment-api|prod|database.connection_lost|primary-db|payments-oncall
```

Không đưa các giá trị thay đổi theo từng request như `requestId`, timestamp chính xác hoặc stack trace đầy đủ vào group key. Nếu mỗi sự kiện có một request ID khác nhau, nhóm sẽ bị chia thành nhiều nhóm nhỏ và mất tác dụng. Có thể giữ một vài request ID mẫu trong nội dung digest để điều tra.

Không nên gộp các sự kiện khác severity nếu điều đó làm giảm mức độ chú ý. Một lựa chọn an toàn là severity nằm trong group key, hoặc có quy tắc nâng severity của nhóm khi xuất hiện sự kiện nghiêm trọng hơn. Ví dụ, nhóm đang ở `WARN` phải được nâng lên `CRITICAL` ngay khi có sự kiện critical; không chờ hết debounce thông thường.

## 3. Deduplication bằng event ID và fingerprint

Mỗi sự kiện nghiệp vụ nên có `eventId` ổn định. Nếu producer gửi lại cùng event do retry, hệ thống chỉ ghi nhận một lần bằng ràng buộc duy nhất trong database. Không tạo event ID mới cho mỗi lần retry của cùng một sự kiện.

Ví dụ bảng lưu dấu sự kiện đã nhận:

```sql
CREATE TABLE notification_event_dedup (
    event_id VARCHAR(160) PRIMARY KEY,
    group_key VARCHAR(500) NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
```

Khi nhận event, thử insert `event_id`. Chỉ khi insert thành công mới tăng bộ đếm của nhóm. Nếu event ID đã tồn tại, coi đó là bản phát lại và không tăng count lần nữa.

Nếu nguồn không cung cấp ID ổn định, có thể tạo fingerprint từ các thuộc tính ổn định như `service + environment + eventType + resourceKey + normalizedError`. Cần chọn cửa sổ deduplication phù hợp. Fingerprint không thay thế event ID một cách hoàn hảo: hai sự kiện thực sự khác nhau nhưng cùng fingerprint có thể bị gộp nhầm. Vì vậy, chỉ dùng fingerprint khi ý nghĩa nghiệp vụ cho phép và luôn giữ thời điểm đầu/cuối cùng số lượng.

## 4. Debounce theo khoảng yên lặng

Debounce trì hoãn gửi cho tới khi không có sự kiện mới trong một khoảng thời gian. Ví dụ `quietPeriod = 10 giây`: event đầu tiên mở một nhóm; mỗi event mới cập nhật `lastSeenAt` và đẩy `flushAt` thêm 10 giây. Khi không có event mới trong 10 giây, nhóm đủ điều kiện được gửi.

```mermaid
sequenceDiagram
    participant E as Event producer
    participant A as Accumulator
    participant D as Dispatcher
    E->>A: Event A tại t=0
    A->>A: flushAt = t=5
    E->>A: Event B tại t=3
    A->>A: Đẩy flushAt = t=8
    E->>A: Event C tại t=7
    A->>A: Đẩy flushAt = t=12
    Note over A,D: Không có event mới trong 5 giây
    D->>A: Claim nhóm tại t=12
    A-->>D: Snapshot đã gộp A, B, C
```

Trong ví dụ, event B đến trước khi quiet period của A kết thúc, vì vậy thời điểm gửi được đẩy ra. Event C tiếp tục đặt lại thời điểm gửi; nhóm chỉ được flush sau khi không có event mới trong 5 giây.

### Tránh debounce bị trì hoãn vô hạn

Nếu sự kiện liên tục tới mỗi vài giây, trailing-edge debounce có thể không bao giờ gửi. Thêm `maxWait` (thời gian chờ tối đa tính từ event đầu tiên) để bảo đảm nhóm được phát ra dù luồng sự kiện chưa dừng.

Ví dụ:

- `quietPeriod = 10 giây`.
- `maxWait = 60 giây`.
- `flushAt = min(lastSeenAt + quietPeriod, windowStartedAt + maxWait)`.

Khi một nhóm đã chạm `maxWait`, gửi bản tổng hợp hiện tại và mở cửa sổ mới cho các sự kiện tiếp theo. Không để một nhóm hoạt động liên tục giữ lại cảnh báo mãi mãi.

Debounce phù hợp với burst ngắn. Với cảnh báo `CRITICAL`, không nên chờ quiet period thông thường; hãy gửi ngay theo policy và có thể tiếp tục cập nhật cùng incident sau đó.

## 5. Digest theo cửa sổ thời gian

Digest gom các sự kiện trong một khoảng cố định, chẳng hạn mỗi 5 phút hoặc mỗi giờ. Khác với debounce, thời điểm đóng cửa sổ được xác định từ trước, không bị đẩy ra sau bởi từng event mới.

Ví dụ digest 5 phút cho cảnh báo `WARN`:

```text
Từ 10:00 đến 10:05
- payment-api: 24 lỗi timeout (3 endpoint bị ảnh hưởng)
- inventory-api: 8 lần retry database
- deployment: 2 cảnh báo health check chậm

Tổng: 34 sự kiện trong 3 nhóm.
```

Digest hữu ích khi người nhận cần xu hướng và số lượng hơn là phản ứng với từng event. Có thể chọn cửa sổ tumbling (10:00–10:05, 10:05–10:10) hoặc cửa sổ trượt (5 phút gần nhất tại mỗi lần chạy). Tumbling window dễ giải thích và không đếm trùng giữa các cửa sổ; sliding window hữu ích cho dashboard nhưng cần cẩn thận khi gửi để tránh lặp lại cùng sự kiện trong nhiều digest.

Không đưa mọi severity vào digest định kỳ. `ERROR` có thể cần gửi gần thời gian thực; `CRITICAL` thường phải bypass digest và debounce. Digest nên dành cho thông tin có thể chờ, hoặc là bản tổng hợp bổ sung sau cảnh báo tức thời.

## 6. Chính sách kết hợp theo severity

Một policy thực tế có thể kết hợp các kỹ thuật:

| Severity | Xử lý đề xuất | Ví dụ |
| --- | --- | --- |
| `INFO` | Digest theo chu kỳ, hoặc bỏ qua nếu không có giá trị hành động | Báo cáo deployment thành công theo giờ |
| `WARN` | Grouping + debounce hoặc digest ngắn | Nhiều lần timeout thoáng qua của cùng service |
| `ERROR` | Grouping theo fingerprint, debounce ngắn có `maxWait`; cập nhật thread khi nhóm tăng | Lỗi API liên tục trong production |
| `CRITICAL` | Gửi ngay, không chờ digest/debounce; sau đó cập nhật hoặc gộp thông tin lặp | Database production mất kết nối hoặc dịch vụ ngừng hoạt động |

Khi một nhóm đang debounce và nhận event severity cao hơn, nâng severity và đánh thức flush ngay nếu policy yêu cầu. Không để một event `CRITICAL` bị giữ lại vì nhóm ban đầu được tạo bởi `WARN`.

Ngoài severity, cần có ngoại lệ theo loại sự kiện. Ví dụ, `deployment.completed` có thể được digest; `deployment.failed` cần gửi gần thời gian thực. Quy tắc nên được cấu hình tập trung cùng routing policy, không rải điều kiện trong nhiều listener.

## 7. Lưu bộ tích lũy bền vững

Không nên chỉ giữ debounce state trong `ConcurrentHashMap` hoặc timer của một JVM nếu ứng dụng có nhiều replica hoặc cần phục hồi sau restart. Khi process chết, bộ đếm và lịch flush trong bộ nhớ sẽ mất; hai replica cũng có thể tạo hai nhóm độc lập cho cùng một group key.

Một bảng accumulator có thể lưu:

```sql
CREATE TABLE notification_group_window (
    id UUID PRIMARY KEY,
    group_key VARCHAR(500) NOT NULL,
    window_started_at TIMESTAMPTZ NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    flush_at TIMESTAMPTZ NOT NULL,
    max_flush_at TIMESTAMPTZ NOT NULL,
    event_count BIGINT NOT NULL DEFAULT 0,
    severity VARCHAR(24) NOT NULL,
    sample_events JSONB NOT NULL DEFAULT '[]'::jsonb,
    status VARCHAR(24) NOT NULL DEFAULT 'OPEN',
    lease_owner UUID,
    lease_until TIMESTAMPTZ,
    fencing_token BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_notification_group_due
    ON notification_group_window (status, flush_at);

CREATE UNIQUE INDEX uq_notification_group_open
    ON notification_group_window (group_key)
    WHERE status = 'OPEN';
```

Mỗi cửa sổ có một ID riêng. Có thể đặt unique key phù hợp cho `group_key` và generation đang mở để nhiều instance cùng cập nhật một accumulator. Khi cửa sổ chuyển sang `FLUSHING`, các event mới nên đi vào generation kế tiếp thay vì sửa snapshot đang được gửi. Cách tách generation giúp worker gửi một bản dữ liệu ổn định trong khi event mới vẫn được thu thập.

Khi ghi event, thực hiện trong transaction:

1. Insert `eventId` vào bảng dedup; nếu trùng thì dừng.
2. Tìm và khóa accumulator `OPEN` hiện tại của group key, hoặc tạo generation mới.
3. Tăng `event_count`, cập nhật `last_seen_at`, severity và các mẫu sự kiện.
4. Với debounce, đặt `flush_at = min(now + quietPeriod, max_flush_at)`.
5. Commit transaction.

Giữ danh sách mẫu có giới hạn, ví dụ 5–10 event đại diện; lưu tổng số lượng đầy đủ. Không lưu stack trace hoặc payload nhạy cảm không giới hạn trong JSONB.

## 8. Claim và flush nhóm mà không gửi trùng

Dispatcher định kỳ claim những nhóm đã tới `flush_at` bằng transaction ngắn. Với PostgreSQL, có thể dùng `FOR UPDATE SKIP LOCKED` để nhiều worker chia nhau các nhóm:

```sql
WITH due AS (
    SELECT id
    FROM notification_group_window
    WHERE (
        status = 'OPEN'
        AND flush_at <= clock_timestamp()
    ) OR (
        status = 'FLUSHING'
        AND lease_until < clock_timestamp()
    )
    ORDER BY flush_at
    FOR UPDATE SKIP LOCKED
    LIMIT 50
)
UPDATE notification_group_window AS g
SET status = 'FLUSHING',
    lease_owner = gen_random_uuid(),
    lease_until = clock_timestamp() + INTERVAL '60 seconds',
    fencing_token = g.fencing_token + 1
FROM due
WHERE g.id = due.id
RETURNING g.*;
```

Sau khi claim, commit transaction rồi mới gọi Slack. Không giữ row lock trong lúc chờ HTTP. Worker render một snapshot từ accumulator và gửi một message bằng `chat.postMessage`, hoặc cập nhật message gốc của incident bằng `chat.update` nếu nhóm đang đại diện cho một incident đã tồn tại.

Khi ghi kết quả, chỉ claim hiện tại mới được hoàn tất generation:

```sql
UPDATE notification_group_window
SET status = 'SENT',
    lease_owner = NULL,
    lease_until = NULL
WHERE id = :window_id
  AND status = 'FLUSHING'
  AND lease_owner = :claim_id
  AND fencing_token = :fencing_token
  AND lease_until > clock_timestamp();
```

Nếu câu lệnh cập nhật 0 row, worker đã mất lease hoặc có claim mới tiếp quản; không được ghi trạng thái bằng claim cũ. Partial unique index bảo đảm chỉ có một generation `OPEN` cho một group key; transaction nhận event cần khóa hoặc insert generation mới khi generation trước đã chuyển sang `FLUSHING`.

Sau khi gửi thành công, ghi trạng thái `SENT`, `channel`, `ts` và thời điểm gửi. Nếu request timeout, kết quả có thể chưa xác định; không tạo message mới vô điều kiện vì Slack có thể đã nhận request. Dùng event/window ID để đối soát và chấp nhận chính sách duplicate phù hợp.

Lease hết hạn cho phép worker khác tiếp quản khi process chết. Các thao tác complete/retry phải kiểm tra claim ID hoặc version để worker cũ không ghi đè kết quả của worker mới. Vì Slack không kiểm tra fencing token tùy chỉnh, cần tuần tự hóa publish theo group/window key và đọc snapshot mới nhất trước khi gửi.

## 9. Render bản tổng hợp dễ đọc trong Slack

Một digest tốt nên trả lời: có bao nhiêu sự kiện, nhóm nào bị ảnh hưởng, trong khoảng thời gian nào, mức nghiêm trọng cao nhất là gì và người nhận cần làm gì tiếp theo.

Ví dụ nội dung văn bản:

```text
*Tổng hợp cảnh báo production — 10:00 đến 10:05 UTC*
*34 sự kiện trong 3 nhóm*

• *payment-api* — 24 lỗi timeout, 3 endpoint bị ảnh hưởng
• *inventory-api* — 8 lần retry database
• *deployment* — 2 cảnh báo health check chậm

Mức cao nhất: WARN
Chi tiết: https://monitoring.example.com/alerts
```

Có thể dùng Block Kit để chia header, section, fields và button mở dashboard. Top-level `text` vẫn nên tóm tắt ý chính để notification preview và screen reader hiểu được digest.

Khi nhóm có quá nhiều event, không đưa toàn bộ danh sách vào một message. Giữ số lượng và một số mẫu đại diện, sau đó liên kết tới dashboard/log để xem chi tiết. Slack giới hạn kích thước message và số block; ứng dụng nên đặt giới hạn nội dung riêng thấp hơn ngưỡng API để tránh payload quá lớn.

Nếu dùng `chat.update` để cập nhật digest đang mở, lưu `channelId` và `messageTs`. Nếu gửi digest định kỳ mới, dùng `chat.postMessage` và lưu ID của cửa sổ để retry không tạo nhiều bản tổng hợp ngoài ý muốn.

## 10. Debounce và digest trong Java/Spring

Không nên tạo một `ScheduledFuture` riêng cho mỗi event nếu hệ thống có lưu lượng lớn hoặc nhiều replica. Timer trong JVM khó phối hợp giữa các instance và mất khi restart. Hãy để database lưu `flush_at`; một scheduled dispatcher chỉ cần tìm các cửa sổ đến hạn.

Một interface nghiệp vụ có thể tách việc ghi nhận khỏi việc gửi:

```java
public interface NotificationAggregator {
    void record(NotificationEvent event);
}

public interface NotificationDigestPublisher {
    void publish(DueNotificationGroup group);
}
```

Service ghi event và cập nhật accumulator trong transaction:

```java
@Service
public class SlackNotificationAggregator implements NotificationAggregator {
    private final NotificationGroupRepository groups;
    private final EventDedupRepository dedup;
    private final RoutingPolicy routing;

    public SlackNotificationAggregator(
        NotificationGroupRepository groups,
        EventDedupRepository dedup,
        RoutingPolicy routing
    ) {
        this.groups = groups;
        this.dedup = dedup;
        this.routing = routing;
    }

    @Transactional
    public void record(NotificationEvent event) {
        if (!dedup.insertIfAbsent(event.eventId())) {
            return; // Sự kiện đã được ghi nhận trước đó.
        }

        Route route = routing.resolve(event);
        if (event.severity() == Severity.CRITICAL) {
            groups.enqueueImmediate(event, route);
            return;
        }

        GroupKey key = GroupKey.from(event, route);
        groups.accumulate(
            key,
            event,
            Duration.ofSeconds(10),
            Duration.ofMinutes(1)
        );
    }
}
```

Các repository method là abstraction cần triển khai bằng câu lệnh atomic/locking tương ứng; ví dụ minh họa không phải implementation đầy đủ. Nhánh `CRITICAL` cần đi vào luồng gửi tức thời đã có outbox/dispatcher, không gọi Slack trực tiếp trong transaction ghi accumulator.

Dispatcher chạy theo lịch:

```java
@Component
public class NotificationDigestScheduler {
    private final NotificationGroupRepository groups;
    private final NotificationDigestPublisher publisher;

    @Scheduled(fixedDelayString = "${notification.digest.poll-delay:1000}")
    public void flushDueGroups() {
        List<DueNotificationGroup> due = groups.claimDue(50);
        for (DueNotificationGroup group : due) {
            publisher.publish(group);
        }
    }
}
```

Trong môi trường nhiều instance, `claimDue` phải dùng locking/lease và chuyển trạng thái nhóm nguyên tử như phần trước. `publisher` gửi ngoài transaction, sau đó cập nhật kết quả theo claim/version. Cấu hình poll interval không thay thế debounce: thời điểm đủ điều kiện vẫn do `flush_at` quyết định.

## 11. Ngăn mất sự kiện ở ranh giới flush

Một race condition dễ gặp: dispatcher vừa claim nhóm để gửi thì event mới tới. Nếu event mới được cộng vào snapshot đã claim, worker có thể gửi bản cũ rồi đánh dấu toàn nhóm đã gửi, làm mất event mới. Ngược lại, nếu worker gửi xong rồi event mới cập nhật cùng row, hệ thống có thể gửi lại toàn bộ nhóm và đếm trùng.

Giải pháp là tách cửa sổ/generation:

1. Nhóm `OPEN` nhận event mới và được cập nhật `flush_at`.
2. Khi đến hạn, transaction đổi generation đó sang `FLUSHING` và cố định snapshot.
3. Event mới cùng group key tạo hoặc cập nhật generation `OPEN` tiếp theo.
4. Worker gửi snapshot `FLUSHING` rồi đánh dấu `SENT` theo ID/version của generation đó.
5. Generation tiếp theo được flush độc lập khi tới hạn.

Với cách này, mỗi event thuộc một generation cụ thể và không bị thay đổi sau khi snapshot đã claim. Ràng buộc duy nhất trên `eventId` ngăn event được đưa vào hai generation. Nếu cần gộp các generation vào cùng một Slack thread, lưu `rootMessageTs` theo incident/group key nhưng vẫn giữ ID riêng cho từng batch.

## 12. Giới hạn nội dung và kiểm soát nhiễu

Gộp sự kiện không có nghĩa là gửi một message khổng lồ. Cần đặt giới hạn:

- Số mẫu sự kiện hiển thị trong một digest.
- Số ký tự của summary và từng trường.
- Số nhóm tối đa trong một message; nếu vượt, chia thành nhiều message hoặc chỉ gửi nhóm ưu tiên cao.
- Tần suất digest theo channel/workspace.
- Số message tối đa cho một incident trong một khoảng thời gian.
- Thời gian giữ dữ liệu accumulator và dedup record.

Khi đạt giới hạn, giữ tổng số lượng và các mẫu có giá trị cao nhất; ghi nhận số event đã lược bớt. Không cắt bỏ thông tin về severity cao nhất, thời điểm đầu/cuối hoặc liên kết tới chi tiết. Với thông báo lặp lại liên tục, có thể cập nhật cùng một message gốc thay vì tạo message mới cho từng batch.

Nếu Slack trả HTTP 429, tôn trọng `Retry-After` và giữ nguyên snapshot đang chờ gửi. Không tạo digest mới cho cùng generation trong lúc lần gửi trước có kết quả chưa xác định. Giới hạn tần suất phía ứng dụng nên phối hợp với rate limit của Slack; grouping không thay thế rate limiter.

## 13. Kiểm thử deduplication, debounce và digest

Kiểm thử nên xác nhận cả số liệu tổng hợp lẫn thời điểm gửi:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Cùng `eventId` được gửi hai lần | Chỉ tăng count một lần |
| Hai event cùng group key trong quiet period | Được gom vào cùng generation |
| Event mới tới trước `flush_at` | Debounce đẩy `flush_at` ra sau |
| Event liên tục tới | `maxWait` vẫn buộc nhóm được flush |
| `CRITICAL` tới trong nhóm `WARN` | Severity được nâng và cảnh báo critical bypass debounce theo policy |
| Digest tumbling window đóng | Một bản tổng hợp cho đúng khoảng thời gian |
| Process restart trước flush | Accumulator bền vững vẫn được worker gửi sau restart |
| Hai dispatcher claim cùng lúc | Chỉ một worker sở hữu mỗi generation |
| Event đến khi generation đang `FLUSHING` | Event thuộc generation mới, không bị mất khỏi snapshot đang gửi |
| Slack timeout sau khi có thể đã đăng | Xử lý `UNKNOWN` và nguy cơ duplicate; không flush lại mù quáng |
| Digest vượt giới hạn payload | Nội dung được rút gọn/chia nhóm theo policy |
| Slack trả 429 | Giữ batch và chờ theo `Retry-After` |

Trong unit test, dùng `Clock` giả lập để kiểm tra quiet period, max wait và ranh giới cửa sổ. Dùng database thật hoặc Testcontainers để kiểm tra transaction, unique event ID, upsert và `SKIP LOCKED`. Mock Slack API để xác nhận mỗi generation chỉ tạo request theo policy. Kiểm thử race condition bằng hai worker và barrier để ép event đến đúng lúc dispatcher chuyển nhóm sang `FLUSHING`.

## 14. Metrics và vận hành

Theo dõi các chỉ số sau để biết grouping có giảm nhiễu mà vẫn giữ được thông tin:

- Tổng số event đầu vào và số event bị deduplicate.
- Số group/generation được tạo và số message Slack thực sự gửi.
- Tỷ lệ gộp: số event đầu vào trên số message đã gửi.
- Độ trễ từ event đầu tiên/cuối cùng tới lúc digest được gửi.
- Số nhóm chạm `maxWait`, số nhóm quá hạn chưa flush và tuổi nhóm `OPEN` lâu nhất.
- Số event được nâng severity hoặc bypass debounce/digest.
- Số mẫu bị lược bớt do giới hạn payload.
- Số lần Slack trả 429, retry và generation chuyển `UNKNOWN`/`DEAD`.

Đặt cảnh báo nếu nhóm `CRITICAL` bị đưa vào digest, accumulator bị kẹt ở `FLUSHING`, hoặc oldest due group vượt SLA. Log cần có `groupKey` đã chuẩn hóa, generation ID, event count, window start/end, route và Slack message ID; không ghi payload nhạy cảm hoặc token.

## 15. Nguyên tắc áp dụng

- Dùng event ID ổn định để deduplicate trước khi tăng bộ đếm.
- Chọn group key theo service, môi trường, loại lỗi và route; tránh khóa theo request ID hoặc timestamp riêng lẻ.
- Dùng debounce cho burst ngắn, luôn đặt `maxWait` để không trì hoãn vô hạn.
- Dùng digest cho cảnh báo có thể chờ và báo cáo định kỳ; không giữ `CRITICAL` trong digest.
- Lưu accumulator bền vững để phối hợp nhiều replica và phục hồi sau restart.
- Tách generation khi flush để event mới không sửa snapshot đang gửi.
- Claim batch nguyên tử, gửi Slack ngoài transaction và xử lý timeout/429 theo chính sách reliability.
- Giới hạn số mẫu, kích thước message và tần suất theo channel.
- Đo tỷ lệ gộp, độ trễ, số event bị lược và số cảnh báo bypass để đánh giá chất lượng.

Deduplication loại bản phát lại, grouping gom các sự kiện có quan hệ, debounce chờ đợt sự kiện lắng xuống và digest tạo báo cáo theo chu kỳ. Kết hợp các cơ chế này với lưu trữ bền vững, generation rõ ràng và ngoại lệ severity giúp ứng dụng Java/Spring giảm số message Slack mà vẫn giữ được cảnh báo quan trọng và khả năng điều tra.
