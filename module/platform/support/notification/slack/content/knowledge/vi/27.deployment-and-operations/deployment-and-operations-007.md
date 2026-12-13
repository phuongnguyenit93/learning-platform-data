# Phục hồi backlog sau downtime mà không gây bão thông báo

## Khôi phục có kiểm soát thay vì phát lại toàn bộ hàng đợi

Khi notification service hoặc Slack API gián đoạn, các delivery chưa gửi được thường tích tụ trong queue. Sau khi hệ thống hoạt động trở lại, nếu mọi worker cùng lấy backlog và gửi ngay, ứng dụng có thể tạo burst lớn, nhận nhiều HTTP 429, làm tăng retry và tiếp tục gây áp lực lên Slack cũng như database. Một số thông báo cũ còn có thể không còn hữu ích vì ticket đã đổi trạng thái hoặc incident đã được xử lý.

Phục hồi backlog cần giải quyết hai câu hỏi riêng: **delivery nào còn đáng gửi** và **tốc độ gửi lại bao nhiêu là an toàn**. Không phải mọi event đã xếp hàng đều nên được phát lại nguyên văn. Với cảnh báo trạng thái, có thể gộp các thay đổi cũ thành một thông báo trạng thái mới nhất; với sự kiện cần audit hoặc yêu cầu hành động độc lập, phải giữ lịch sử và xử lý theo chính sách đã định.

Trong module SUPPORT_NOTIFICATION_SLACK, quy trình recovery cần duy trì tính bền vững, idempotency, thứ tự cần thiết và giới hạn Slack theo workspace/channel. Mục tiêu là đưa hệ thống về trạng thái ổn định, không tạo một đợt alert storm thứ hai sau downtime.

~~~mermaid
flowchart TD
    A[Slack/API hoặc service phục hồi] --> B[Giữ dispatcher ở chế độ recovery]
    B --> C[Đối soát delivery UNKNOWN]
    C --> D[Phân loại backlog theo tuổi và nghiệp vụ]
    D --> E[Deduplicate, coalesce hoặc expire theo policy]
    E --> F[Queue theo workspace/channel/priority]
    F --> G[Distributed limiter và slow start]
    G --> H[Drain theo batch nhỏ]
    H --> I[Theo dõi queue age, 429 và accepted rate]
    I --> J{Hệ thống ổn định?}
    J -->|Chưa| G
    J -->|Rồi| K[Trở lại tốc độ vận hành bình thường]
~~~

## Phân loại backlog trước khi replay

Một queue thường chứa nhiều loại thông báo với giá trị và thời hạn khác nhau. Trước khi replay, cần phân loại theo loại event, mức ưu tiên, tuổi delivery, trạng thái đối tượng nguồn và khả năng thay thế bằng snapshot mới nhất.

| Nhóm delivery | Cách phục hồi gợi ý | Lý do |
|---|---|---|
| Cảnh báo Critical còn hiệu lực | Gửi sớm theo priority lane, vẫn tuân thủ limiter | Người trực cần biết tình trạng hiện tại |
| Cảnh báo trạng thái đã bị thay thế | Coalesce thành trạng thái mới nhất hoặc đánh dấu superseded | Gửi từng trạng thái cũ gây nhiễu và dễ gây hiểu nhầm |
| Sự kiện giao dịch/audit độc lập | Giữ từng event và replay theo thứ tự nghiệp vụ | Mỗi event có ý nghĩa riêng và có thể cần kiểm toán |
| Digest hoặc báo cáo định kỳ đã quá hạn | Tạo digest mới hoặc bỏ qua theo policy đã phê duyệt | Bản tin cũ có thể không còn giá trị |
| Delivery hết hạn theo SLA | Đánh dấu EXPIRED/SUPPRESSED kèm lý do | Không gửi cảnh báo quá muộn như thể nó còn mới |
| Delivery có kết quả UNKNOWN | Đối soát trước khi retry | Slack có thể đã tạo message dù ứng dụng mất response |
| Delivery lỗi vĩnh viễn | Đưa vào DLQ hoặc yêu cầu sửa cấu hình | Retry không làm thay đổi lỗi quyền, payload hoặc channel |

### Phân biệt event lịch sử và thông báo trạng thái

Một event lịch sử mô tả điều đã xảy ra, ví dụ thanh toán được hoàn tất hoặc một lần phê duyệt được ghi nhận. Một thông báo trạng thái mô tả tình trạng hiện tại, ví dụ queue đang có 500 job hoặc ticket đang ở trạng thái In Progress.

Nếu downtime kéo dài, một đối tượng có thể tạo nhiều event trạng thái liên tiếp. Ví dụ service lần lượt chuyển từ DEGRADED sang DOWN rồi RECOVERED. Khi hệ thống hoạt động lại, gửi cả ba cảnh báo theo thứ tự có thể làm channel tưởng service vẫn đang DOWN. Có thể thay thế chúng bằng một thông báo recovery có kèm khoảng thời gian ảnh hưởng và link tới timeline.

Ngược lại, không được gộp các sự kiện audit độc lập chỉ vì chúng thuộc cùng ticket. Ví dụ ticket được chuyển nhóm, có người nhận xử lý và được đóng là ba hành động khác nhau nếu quy trình cần lưu dấu vết. Quy tắc coalescing phải được định nghĩa theo loại notification, không chỉ theo nội dung text.

### Chính sách tuổi tối đa

Mỗi loại notification nên có một maximum age hoặc expiry policy. Ví dụ, một nhắc việc vận hành có thể chỉ còn hữu ích trong 15 phút, trong khi sự kiện kiểm toán có thể cần replay sau nhiều giờ hoặc nhiều ngày. Các giá trị cụ thể là policy nội bộ, không phải giới hạn do Slack đặt ra.

Khi delivery vượt tuổi tối đa:

- Không xóa âm thầm record.
- Đánh dấu EXPIRED hoặc SUPPRESSED và lưu lý do, thời điểm cùng policy version.
- Nếu cần, tạo một digest tổng hợp số lượng event đã bỏ qua và khoảng thời gian bị ảnh hưởng.
- Giữ event nguồn theo retention của hệ thống nghiệp vụ.
- Cho phép operator truy vấn hoặc replay có kiểm soát khi có lý do nghiệp vụ.

## Mô hình trạng thái delivery phục vụ recovery

Một trạng thái rõ ràng giúp recovery worker không gửi lại mọi record có trạng thái chưa hoàn tất. Có thể dùng tập trạng thái sau:

| Trạng thái | Ý nghĩa | Hành động recovery |
|---|---|---|
| PENDING | Chưa gửi lần nào | Đánh giá eligibility rồi đưa vào queue |
| IN_FLIGHT | Worker đang xử lý | Chờ lease hết hạn hoặc xác minh worker đã dừng |
| RETRY_WAIT | Đang chờ thời điểm retry | Chỉ lấy khi next_attempt_at đã tới |
| UNKNOWN | Không biết Slack đã thực hiện side effect chưa | Reconcile trước khi gửi lại |
| ACCEPTED | Slack đã xác nhận request thành công | Không replay như delivery mới |
| SUPERSEDED | Đã có trạng thái mới thay thế | Không gửi; giữ liên kết tới delivery thay thế |
| EXPIRED | Đã quá thời hạn hữu ích | Không gửi tự động; giữ lý do |
| SUPPRESSED | Được policy chủ động gộp/bỏ qua | Lưu policy và summary reference |
| DLQ | Đã vượt retry budget hoặc lỗi cần can thiệp | Operator sửa nguyên nhân rồi replay có kiểm soát |

Không chuyển mọi IN_FLIGHT quá hạn thành PENDING ngay lập tức. Worker có thể đã gửi request tới Slack nhưng chưa kịp lưu response. Chuyển trường hợp đó thành UNKNOWN và đối soát trước để tránh tạo message trùng.

### Lease và quyền sở hữu delivery

Khi worker claim một delivery, lưu worker/lease token và lease expiry. Nếu worker chết, một recovery worker khác chỉ được claim lại sau khi lease hết hạn. Tuy nhiên, lease hết hạn không chứng minh Slack chưa nhận request; trạng thái side effect vẫn có thể là UNKNOWN.

Một transaction claim có thể dùng row lock hoặc cơ chế compare-and-set. Với PostgreSQL, SELECT ... FOR UPDATE SKIP LOCKED thường được dùng để nhiều worker lấy batch mà không claim trùng; cần điều chỉnh theo database thực tế. Không giữ transaction hoặc row lock mở trong lúc gọi Slack qua mạng.

## Ước lượng tốc độ drain và thời gian phục hồi

Gọi:

- B: số delivery đủ điều kiện đang chờ.
- λ: tốc độ delivery mới tiếp tục đến trong recovery, tính bằng message/giây.
- μ: tốc độ Slack accepted mà hệ thống có thể duy trì an toàn.
- T: thời gian drain backlog.

Nếu nguồn mới vẫn tiếp tục phát sinh delivery và μ lớn hơn λ, thời gian drain lý thuyết xấp xỉ:

\[
T = \frac{B}{\mu - \lambda}
\]

Nếu nguồn mới đã dừng, T xấp xỉ B/μ. Nếu μ nhỏ hơn hoặc bằng λ, backlog không giảm; cần giảm đầu vào, coalesce, tạm ngừng loại notification ít ưu tiên hoặc tăng năng lực trong phạm vi quota Slack cho phép.

Ví dụ có 9.000 delivery đủ điều kiện sau một downtime. Nguồn mới tiếp tục tạo 5 message/giây. Sau khi áp dụng channel pacing và workspace/method quota, hệ thống đặt tốc độ accepted an toàn ở 20 message/giây. Tốc độ giảm backlog là 15 message/giây:

\[
T = \frac{9000}{20 - 5} = 600\ giây
\]

Mô hình lý tưởng cho thời gian khoảng 10 phút. Thời gian thực tế có thể dài hơn do 429, timeout, payload lỗi, DB contention, channel nóng và các delivery cần reconciliation. Hãy dùng accepted throughput thực đo, không dùng số task worker đã lấy khỏi queue.

### Tính riêng theo channel và workspace

Một tổng throughput toàn hệ thống có thể che giấu channel nóng. Với mỗi channel, ước lượng backlog và tốc độ drain riêng. Sau đó kiểm tra tổng request có nằm trong workspace/method quota hay không.

| Bucket | Backlog | Tốc độ đến | Tốc độ accepted mục tiêu | Tốc độ giảm backlog |
|---|---:|---:|---:|---:|
| Workspace Support / channel critical | 1.800 | 1,0/s | 0,8/s | -0,2/s |
| Workspace Support / channel on-call | 900 | 0,2/s | 0,7/s | 0,5/s |
| Workspace Support / channel digest | 3.000 | 0,5/s | 0,5/s | 0/s |

Ví dụ cho thấy channel critical không thể drain nếu arrival rate cao hơn pacing mục tiêu. Cần gộp hoặc giảm event cho channel đó; không thể bù bằng cách tăng tốc độ ở các channel khác. Channel digest cũng không giảm backlog khi tốc độ accepted chỉ bằng tốc độ đến.

## Phục hồi theo từng giai đoạn

### Giai đoạn 1: xác nhận hệ thống và dependency đã ổn định

Trước khi mở dispatcher, xác minh:

- Slack Web API hoặc Incoming Webhook endpoint có thể truy cập và TLS/DNS ổn định.
- Token còn hiệu lực, scope đủ và app vẫn được cài trong workspace đích.
- Bot còn membership trong channel cần gửi.
- Destination mapping đúng workspace/channel; không trỏ nhầm staging hoặc production.
- Database, queue broker, Redis limiter và secret store hoạt động bình thường.
- Đồng hồ máy chủ được đồng bộ để lease, expiry và retry time chính xác.
- Các lỗi cấu hình đã gây downtime được sửa, không chỉ restart service.

Giữ dispatcher ở chế độ pause hoặc recovery-only trong khi xác minh. Nếu bật toàn bộ worker ngay khi pod healthy nhưng credential hoặc Slack API vẫn lỗi, backlog sẽ tạo thêm một đợt retry.

### Giai đoạn 2: đối soát các delivery UNKNOWN

Đối với mỗi delivery UNKNOWN, kiểm tra evidence đã lưu và tìm resource nếu API/quyền cho phép. Ví dụ, message có thể được ghép bằng correlation marker nội bộ trong metadata nếu method và ứng dụng hỗ trợ; file có thể được đối soát bằng file ID đã nhận; scheduled message có thể được tra bằng method list phù hợp.

Không có bảo đảm idempotency chung cho mọi Slack send method. Nếu không thể xác định chắc chắn Slack đã tạo message hay chưa, giữ UNKNOWN và áp dụng chính sách at-most-once hoặc at-least-once đã được chủ sở hữu nghiệp vụ phê duyệt. Không retry mù quáng chỉ vì response bị mất.

### Giai đoạn 3: lọc và chuẩn hóa backlog

Chạy policy engine trên backlog để:

1. Loại khỏi tập gửi tự động các delivery ACCEPTED, SUPERSEDED, EXPIRED và SUPPRESSED.
2. Đối soát UNKNOWN.
3. Chỉ đưa PENDING và RETRY_WAIT đã tới hạn vào tập đủ điều kiện.
4. Gom các event trạng thái có cùng business key thành một snapshot mới nhất.
5. Giữ riêng event audit hoặc hành động độc lập.
6. Đưa lỗi vĩnh viễn vào DLQ cùng mã lỗi và thông tin cần sửa.

Kết quả lọc phải có số liệu: bao nhiêu delivery được replay, coalesce, supersede, expire, đưa vào DLQ và chờ reconciliation. Operator cần biết rõ điều gì sẽ không được gửi trước khi bật recovery.

### Giai đoạn 4: slow start và tăng tốc từng nấc

Bắt đầu bằng một tỷ lệ nhỏ của throughput mục tiêu. Ví dụ, khởi động ở 10% mức accepted rate đã được xác minh, quan sát trong một khoảng thời gian, rồi tăng dần nếu queue, 429, latency và lỗi không vượt ngưỡng. Tỷ lệ này là chiến lược triển khai nội bộ, không phải giới hạn Slack.

Tăng tốc theo các nấc có kiểm soát:

- Mỗi nấc chỉ thay đổi một nhóm limiter hoặc concurrency để dễ xác định nguyên nhân.
- Giữ distributed limiter dùng chung giữa các replica.
- Dùng jitter cho thời điểm worker bắt đầu và retry để tránh mọi pod thức dậy cùng lúc.
- Giới hạn batch size và prefetch để queue broker không giao quá nhiều việc cho mỗi worker.
- Không cho phép priority Critical vượt limiter.
- Dừng tăng tốc nếu 429, queue age, latency hoặc lỗi persistence tăng bất thường.

### Giai đoạn 5: drain backlog và trở lại vận hành bình thường

Khi accepted rate ổn định và backlog giảm theo dự báo, tăng dần tốc độ đến mức vận hành thường ngày. Tiếp tục theo dõi cho tới khi queue age và số delivery eligible trở về baseline.

Sau khi drain xong:

- Xác nhận không còn lease mồ côi hoặc UNKNOWN chưa được xử lý.
- Kiểm tra DLQ và các delivery EXPIRED/SUPPRESSED có summary/audit đầy đủ.
- Tắt chế độ recovery-only và trả scheduler về lịch bình thường.
- Ghi nhận downtime window, số message replay, coalesced, expired và duplicate đã ngăn được.
- Cập nhật capacity plan hoặc policy nếu backlog drain lâu hơn SLO.

## Điều tiết nhiều workspace và channel trong lúc recovery

### Limiter phải dùng chung giữa các replica

Một limiter chỉ lưu trong bộ nhớ JVM sẽ nhân giới hạn theo số pod. Nếu 5 replica đều cho phép một message/giây/channel, tổng tốc độ có thể thành 5 message/giây/channel. Dùng Redis hoặc dispatcher trung tâm để chia sẻ permit theo đúng phạm vi.

Thông thường cần ít nhất hai tầng điều tiết:

1. Channel pacing cho message posting tới từng channel.
2. Workspace/method rate limiter theo quota Slack hiện hành.

Slack có hướng dẫn chung khoảng một message mỗi giây cho việc đăng message vào một channel, nhưng đây là baseline lập kế hoạch; burst và rate limit method có thể khác. Hãy xác minh tài liệu Slack hiện hành và luôn tôn trọng HTTP 429 cùng Retry-After. Không biến con số hướng dẫn thành giả định rằng mọi method hoặc transport đều có quota giống nhau.

### Cooldown chung khi nhận 429

Khi một request nhận HTTP 429, đọc Retry-After và áp dụng cooldown cho bucket tương ứng. Nếu nhiều worker cùng dùng bucket, chúng phải thấy cùng mốc retry; không chỉ defer riêng delivery đã nhận 429.

Trong recovery, tránh để hàng nghìn request cùng được schedule tại đúng thời điểm cooldown kết thúc. Thêm jitter sau mốc Retry-After nếu policy cho phép, nhưng không bao giờ retry sớm hơn thời gian Slack yêu cầu. Jitter phân tán tải trong khoảng sau cooldown, không làm giảm thời gian chờ bắt buộc.

### Fairness và priority

Một channel có backlog rất lớn không nên chiếm hết lượt gửi. Có thể dùng weighted round-robin giữa workspace/channel và priority lane trong mỗi bucket. Mục tiêu là bảo đảm Critical được xử lý sớm, nhưng các channel khác vẫn có tiến triển.

Ví dụ policy:

| Priority | Hành vi recovery |
|---|---|
| P0 Critical | Ưu tiên cao, deduplicate theo incident, gửi khi có permit hợp lệ |
| P1 High | Drain sau P0, giữ thứ tự theo ticket/incident nếu cần |
| P2 Normal | Gộp thông báo trạng thái và chia lượt đều giữa channel |
| P3 Digest | Gửi theo batch hoặc lịch tổng hợp; có thể defer lâu hơn |

Priority chỉ quyết định thứ tự chọn việc. Nó không được quyền vượt channel pacing, workspace quota, Retry-After hoặc quyền truy cập channel.

## Retry, jitter và retry budget

### Không retry mọi lỗi theo cùng một cách

| Lỗi | Chính sách recovery |
|---|---|
| HTTP 429 | Tôn trọng Retry-After và cooldown bucket dùng chung |
| HTTP 5xx | Exponential backoff có jitter, giới hạn attempt; đánh giá side effect nếu response mất |
| Timeout/connection reset | Đánh dấu UNKNOWN nếu request có thể đã tới Slack; reconcile trước retry |
| HTTP 200 với ok=false do thiếu scope/membership | Permanent/configuration error; sửa quyền rồi replay có kiểm soát |
| invalid_blocks hoặc msg_too_long | Sửa formatter/payload; không retry cùng payload |
| invalid_auth hoặc token_revoked | Dừng gửi cho installation đó, yêu cầu reauthorization |
| Channel đã archive hoặc không tồn tại | Sửa destination/policy; không chuyển tự động sang channel khác |

### Exponential backoff có jitter

Với lỗi tạm thời không có Retry-After, có thể dùng exponential backoff có full jitter:

\[
d_n = U(0, \min(d_{max}, d_0 \times 2^n))
\]

Trong đó d0 là delay ban đầu, dmax là trần, n là số lần retry và U là phân phối đều từ 0 tới giới hạn. Jitter giúp các worker không retry đồng loạt sau khi dịch vụ phục hồi. Các giá trị d0/dmax cần được cấu hình theo SLO và loại lỗi.

Nếu Slack trả Retry-After, thời điểm retry phải không sớm hơn mốc đó. Có thể thêm jitter dương sau mốc để phân tán tải, không được lấy minimum của backoff và Retry-After theo cách khiến retry sớm.

### Retry budget và DLQ

Mỗi delivery nên có retry budget theo loại lỗi và thời gian tối đa được phép xử lý. Khi vượt budget, chuyển sang DLQ hoặc trạng thái cần can thiệp thay vì lặp vô hạn.

DLQ record cần giữ delivery ID, workspace/destination, event ID, attempt count, mã lỗi đã làm sạch, thời điểm lỗi cuối và policy version. Không lưu bot token, webhook URL hoặc payload nhạy cảm không cần thiết.

Replay từ DLQ phải là thao tác có audit: operator chọn phạm vi, lý do, thời điểm và policy áp dụng. Không tự động replay toàn bộ DLQ sau mỗi lần restart.

## Deduplication, coalescing và bảo toàn thứ tự

### Idempotency key

Tạo idempotency key từ business event và loại notification, ví dụ:

~~~text
workspace_id + event_id + destination_key + notification_type
~~~

Unique constraint giúp tránh tạo hai delivery record cho cùng ý định gửi. Tuy nhiên, nó không tạo exactly-once giữa database và Slack. Nếu Slack đã tạo message nhưng ứng dụng mất response trước khi lưu ts, cần reconciliation.

### Coalescing trạng thái mới nhất

Với thông báo trạng thái, có thể dùng business key như service ID hoặc ticket ID để chỉ giữ một delivery chưa gửi, cập nhật payload thành trạng thái mới nhất và lưu danh sách source event IDs đã gộp. Cần giữ audit trail nội bộ để biết event nào đã được đại diện bởi digest.

Không cập nhật một delivery đã ACCEPTED như thể nó chưa từng được gửi. Nếu cần sửa message đã gửi, dùng thao tác update có định danh message và quyền phù hợp, đồng thời ghi một attempt riêng.

### Bảo toàn thứ tự

Một số workflow yêu cầu thứ tự, ví dụ message mở incident phải xuất hiện trước reply cập nhật owner. Có thể partition queue theo business key hoặc thread root để một key được xử lý tuần tự. Những key khác vẫn chạy song song.

Khi coalesce, kiểm tra sequence/version của event. Không để event cũ đến muộn ghi đè trạng thái mới hơn. Nếu source event có aggregate version hoặc sequence number, chỉ áp dụng update có version lớn hơn trạng thái đã xử lý.

## Ví dụ schema và recovery dispatcher

Một delivery record có thể lưu các trường phục vụ replay:

~~~sql
CREATE TABLE slack_delivery (
    id                  UUID PRIMARY KEY,
    workspace_id        VARCHAR(64) NOT NULL,
    destination_key     VARCHAR(128) NOT NULL,
    event_id            VARCHAR(128) NOT NULL,
    notification_type   VARCHAR(64) NOT NULL,
    priority             VARCHAR(16) NOT NULL,
    status               VARCHAR(24) NOT NULL,
    created_at           TIMESTAMP NOT NULL,
    expires_at           TIMESTAMP,
    next_attempt_at      TIMESTAMP,
    attempt_count        INTEGER NOT NULL DEFAULT 0,
    lease_until          TIMESTAMP,
    superseded_by        UUID,
    last_error_code      VARCHAR(128),
    UNIQUE (workspace_id, event_id, destination_key, notification_type)
);
~~~

Schema là ví dụ; kiểu dữ liệu và unique key cần điều chỉnh theo database và nghiệp vụ. Có thể tách attempt/evidence sang bảng riêng để lưu từng lần gọi Slack. Không giữ access token hoặc capability URL trong delivery row.

### Policy eligibility

~~~java
public enum RecoveryDecision {
    SEND,
    COALESCE,
    SUPERSEDE,
    EXPIRE,
    RECONCILE,
    DEAD_LETTER
}

public interface RecoveryPolicy {
    RecoveryDecision decide(Delivery delivery, Instant now);
}
~~~

Policy nên dựa trên notification type, priority, expiresAt, source state/version và delivery status. Không chỉ dựa vào tuổi hoặc text message.

### Dispatcher theo batch nhỏ

~~~java
public void recoverBatch(int batchSize) {
    Instant now = clock.instant();
    List<Delivery> batch = repository.claimEligibleBatch(batchSize, now);

    for (Delivery delivery : batch) {
        RecoveryDecision decision = recoveryPolicy.decide(delivery, now);
        switch (decision) {
            case SEND -> dispatcher.enqueueForRateLimitedSend(delivery.id());
            case COALESCE -> coalescer.mergeIntoCurrentSnapshot(delivery.id());
            case SUPERSEDE -> repository.markSuperseded(delivery.id());
            case EXPIRE -> repository.markExpired(delivery.id());
            case RECONCILE -> reconciliation.enqueue(delivery.id());
            case DEAD_LETTER -> deadLetterService.move(delivery.id());
        }
    }
}
~~~

Đây là skeleton minh họa. Claim phải nguyên tử và có lease; việc chuyển sang send queue phải bền vững. Không giữ transaction database trong lúc gọi Slack. Dispatcher gửi sau đó qua distributed limiter theo workspace/method và channel.

## Java/Spring: chế độ recovery và slow start

Có thể cấu hình dispatcher ở các mode:

~~~yaml
slack:
  recovery:
    mode: PAUSED
    batch-size: 50
    initial-rate-factor: 0.10
    max-in-flight: 4
    max-delivery-age-seconds: 900
    enable-coalescing: true
~~~

Các giá trị trên chỉ là ví dụ nội bộ. Mode PAUSED ngăn gửi; RECOVERY giới hạn batch và rate; NORMAL dùng policy vận hành thông thường. Không để ứng dụng tự tăng rate không giới hạn chỉ vì queue depth còn cao.

Một state machine đơn giản:

~~~java
public enum DispatcherMode {
    PAUSED,
    RECOVERY,
    NORMAL
}

public boolean mayDispatch(DispatcherMode mode) {
    return mode == DispatcherMode.RECOVERY || mode == DispatcherMode.NORMAL;
}
~~~

Cần bổ sung config refresh có kiểm soát, audit khi đổi mode, metric theo mode và cơ chế rollback về PAUSED nếu 429/latency/queue age vượt ngưỡng.

### Không giữ worker ngủ khi limiter từ chối

Nếu limiter báo chưa đến lượt, ghi nextAttemptAt và trả delivery về scheduler. Không gọi Thread.sleep trong worker và không giữ connection/lease lâu hơn cần thiết. Khi Retry-After được cập nhật, reschedule các delivery trong bucket liên quan.

### Phối hợp nhiều replica

Mode recovery và tốc độ không nên được cấu hình độc lập theo từng pod. Dùng centralized configuration hoặc database/Redis control record để mọi replica nhìn thấy cùng mode, rate factor và cooldown. Nếu một pod chạy NORMAL trong khi các pod khác chạy RECOVERY, tổng tốc độ có thể vượt mục tiêu.

## Quan sát recovery và tiêu chí tăng tốc

Theo dõi các metric sau:

| Metric | Ý nghĩa | Dấu hiệu cần chú ý |
|---|---|---|
| slack_backlog_eligible | Số delivery còn đủ điều kiện gửi | Không giảm dù accepted rate cao |
| slack_backlog_oldest_age_seconds | Tuổi delivery đủ điều kiện cũ nhất | Tăng liên tục hoặc vượt SLO |
| slack_recovery_accepted_total | Số delivery được Slack chấp nhận trong recovery | Thấp hơn nhiều so với attempt |
| slack_recovery_attempt_total | Tổng request, gồm retry | Tăng nhanh nhưng accepted không tăng |
| slack_rate_limited_total | Số HTTP 429 | Tăng sau mỗi lần nâng rate |
| slack_unknown_delivery_total | Số delivery chưa rõ kết quả | Không được giảm sau reconciliation |
| slack_coalesced_total | Số delivery được gộp | Tăng đột biến cần kiểm tra policy |
| slack_expired_total | Số delivery hết hạn | Có thể phản ánh downtime dài hoặc SLO quá ngắn |
| slack_dlq_depth | Số delivery trong DLQ | Tăng liên tục hoặc không được xử lý |
| slack_recovery_drain_eta_seconds | Thời gian drain ước lượng | Lớn hơn mục tiêu vận hành |

Không dùng workspace ID, channel ID hoặc delivery ID làm label metric cardinality cao. Dùng log có cấu trúc hoặc trace để tra cứu từng delivery; metric nên dùng label hữu hạn như priority, transport, method, decision và result.

### Tiêu chí tăng tốc

Chỉ tăng rate factor khi:

- Accepted throughput ổn định trong khoảng quan sát đã định.
- HTTP 429 không tăng bất thường và mọi Retry-After được tuân thủ.
- Queue oldest age giảm theo dự báo.
- Database, broker và Redis limiter không có saturation.
- UNKNOWN được đối soát hoặc có policy xử lý rõ.
- Không có duplicate spike hoặc lỗi thứ tự.
- Channel priority thấp vẫn có tiến triển.

Nếu bất kỳ điều kiện nào không đạt, giữ nguyên hoặc giảm tốc. Khi 429 tăng, hạ tốc độ ở đúng bucket bị giới hạn thay vì tắt toàn bộ workspace nếu không cần thiết.

## Runbook phục hồi sau downtime

1. **Pause dispatch:** bật mode PAUSED hoặc RECOVERY-only để ngăn burst khi service vừa khởi động.
2. **Xác nhận dependency:** kiểm tra Slack API, credential, scope, membership, DB, broker, Redis và secret store.
3. **Chốt downtime window:** xác định thời điểm bắt đầu/kết thúc và các nguồn event bị ảnh hưởng.
4. **Đối soát UNKNOWN:** tìm message/file/schedule đã được Slack tạo nhưng ứng dụng chưa lưu evidence.
5. **Phân loại backlog:** chia theo workspace, channel, priority, age, notification type và source version.
6. **Áp dụng policy:** replay, coalesce, supersede, expire hoặc DLQ; lưu lý do từng quyết định.
7. **Bật slow start:** bắt đầu ở mức thấp, batch nhỏ và limiter dùng chung.
8. **Quan sát:** theo dõi accepted/attempt rate, 429, queue age, drain ETA, DLQ và duplicate.
9. **Tăng tốc có điều kiện:** chỉ nâng từng nấc khi tiêu chí ổn định đạt.
10. **Hoàn tất recovery:** xác minh backlog eligible đã về baseline, UNKNOWN đã được xử lý và mode trở lại NORMAL.
11. **Báo cáo hậu sự cố:** lưu số event replay, coalesced, superseded, expired, DLQ, duplicate tránh được và thời gian drain.

Không gửi một message thông báo “đã phục hồi” cho mỗi event cũ nếu chỉ cần một digest. Một recovery summary có thể nêu thời gian gián đoạn, phạm vi ảnh hưởng, trạng thái hiện tại và link tới incident report.

## Kiểm thử recovery mà không gây tải lên Slack thật

Dùng WireMock hoặc MockWebServer để kiểm thử dispatcher, limiter và retry. Mock server có thể mô phỏng response thành công, HTTP 429 với Retry-After, 5xx, timeout, connection reset và response bị mất sau khi request đã đến server.

Các kịch bản quan trọng:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Restart nhiều worker cùng lúc | Jitter và distributed limiter ngăn burst đồng thời |
| Backlog có event trạng thái cũ | Coalescer giữ snapshot mới nhất theo policy |
| Event audit độc lập | Replay từng event, giữ thứ tự cần thiết |
| Delivery hết expiresAt | Chuyển EXPIRED và lưu lý do |
| Delivery UNKNOWN | Reconciliation chạy trước retry |
| Slack trả 429 | Cooldown bucket dùng chung, không worker nào retry sớm |
| Nhiều channel cùng workspace | Channel pacing và workspace/method quota cùng được áp dụng |
| Channel backlog lớn | Fair scheduler vẫn cấp lượt cho channel khác |
| Retry budget hết | Delivery vào DLQ, không loop vô hạn |
| Worker chết sau claim | Lease hết hạn; record được kiểm tra UNKNOWN trước khi claim lại |
| DB lỗi sau Slack accepted | Evidence persistence failure được phát hiện; không gửi lại mù quáng |
| Recovery mode chuyển về NORMAL | Tất cả replica dùng cùng cấu hình và limiter state |

Dùng fake Clock để test expiry, lease, Retry-After và drain ETA. Không dùng Thread.sleep dài. Load test trước với mock server; chỉ thực hiện smoke test staging giới hạn sau khi policy recovery đã được xác minh. Không chạy replay test tải lớn trên workspace production.

## Checklist trước khi phát hành

- [ ] Có policy phân loại event lịch sử, trạng thái, digest và notification hết hạn.
- [ ] Delivery có status rõ ràng, expiresAt, nextAttemptAt, attempt count và lease.
- [ ] IN_FLIGHT quá hạn được chuyển sang UNKNOWN khi side effect chưa rõ, không tự replay ngay.
- [ ] UNKNOWN được reconcile trước retry.
- [ ] Có tính toán backlog drain theo arrival rate và accepted rate.
- [ ] Có limiter dùng chung theo channel và workspace/method giữa mọi replica.
- [ ] Slow start, batch size, max in-flight và recovery mode được cấu hình tập trung.
- [ ] HTTP 429 áp dụng Retry-After cho bucket liên quan.
- [ ] Retry tạm thời dùng jitter và retry budget; lỗi vĩnh viễn không retry vô hạn.
- [ ] Dedup/coalescing không làm mất event audit độc lập.
- [ ] Queue partition/fairness giữ tiến triển giữa các workspace/channel.
- [ ] DLQ có metadata và thao tác replay có audit.
- [ ] Metric có queue age, eligible depth, accepted/attempt rate, 429, UNKNOWN, DLQ và drain ETA.
- [ ] Có runbook pause, validate, reconcile, classify, slow start và return to normal.
- [ ] Recovery test chạy với mock server; staging/production không bị dùng làm load-test target.

## Kết luận

Phục hồi backlog sau downtime cần lọc delivery theo giá trị nghiệp vụ và drain theo tốc độ Slack chấp nhận được. Hãy phân biệt event lịch sử với thông báo trạng thái, áp dụng expiry, dedup và coalescing có audit, đồng thời đối soát UNKNOWN trước khi retry. Ước lượng drain ETA từ backlog, tốc độ event mới và accepted throughput; điều tiết bằng limiter phân tán theo channel cùng workspace/method, tôn trọng Retry-After và tăng tốc theo từng nấc. Trong Java/Spring, dùng recovery mode, batch nhỏ, lease, retry budget, DLQ và metric queue age để giữ phục hồi có kiểm soát. Một quy trình runbook rõ ràng giúp hệ thống trở lại bình thường mà không biến backlog cũ thành bão thông báo mới.
