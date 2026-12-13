# Chạy nhiều instance với lease, rate limiter và token store dùng chung

## 1. Vì sao cần thiết kế cho nhiều instance?

Khi Slack notification sender chỉ chạy một process, một số thành phần có thể được giữ trong bộ nhớ: hàng đợi nội bộ, bộ đếm rate limit, token cache hoặc cờ đánh dấu một worker đang xử lý. Khi chạy nhiều instance sau load balancer hoặc tăng số replica trong Kubernetes, mỗi process có bộ nhớ riêng. Nếu mỗi instance tự quyết định độc lập, cùng một notification có thể được gửi nhiều lần, nhiều worker có thể refresh cùng token, hoặc tổng lưu lượng tới Slack vượt giới hạn dù từng instance vẫn nằm dưới ngưỡng cục bộ.

Trong module SUPPORT_NOTIFICATION_SLACK, ứng dụng Java/Spring gửi thông báo bằng Incoming Webhooks, Slack Web API, Slack SDK và Block Kit. Khi triển khai theo chiều ngang, các instance cần phối hợp qua những trạng thái dùng chung: job queue/outbox, lease xử lý, rate limiter và credential/token store. Những trạng thái này phải có một nguồn dữ liệu có thẩm quyền, thao tác nguyên tử và cơ chế phục hồi khi process chết hoặc mạng bị gián đoạn.

Mục tiêu không phải làm mọi instance dùng chung một bộ nhớ JVM. Mục tiêu là để mỗi instance có thể xử lý độc lập nhưng tuân theo cùng một trạng thái phân tán, nhờ đó scale ngang mà không làm mất quyền kiểm soát việc gửi.

## 2. Kiến trúc tổng thể

Một mô hình triển khai thường có các thành phần:

- API instances nhận yêu cầu tạo notification, xác thực caller và ghi Outbox hoặc queue bền vững.
- Worker instances claim job bằng lease, render nội dung và gọi Slack transport.
- Database dùng chung lưu notification state, lease, attempt, installation metadata và audit.
- Redis hoặc một dịch vụ rate limit dùng chung điều phối quota giữa các worker.
- Secret manager hoặc token store mã hóa giữ credential theo app/workspace/installation.
- Slack API/Incoming Webhook là dịch vụ bên ngoài; không tham gia transaction database của ứng dụng.
- Observability thu thập metrics, traces và logs từ tất cả replica.

~~~mermaid
flowchart LR
    C[Application callers] --> LB[Load balancer]
    LB --> API1[Spring API instance A]
    LB --> API2[Spring API instance B]
    API1 --> DB[(Shared database / outbox)]
    API2 --> DB
    DB --> W1[Worker instance A]
    DB --> W2[Worker instance B]
    W1 --> RL[(Distributed rate limiter)]
    W2 --> RL
    W1 --> TS[(Shared token store)]
    W2 --> TS
    TS --> SM[Secret manager / KMS]
    W1 --> SL[Slack Web API or webhook]
    W2 --> SL
    API1 --> OBS[Metrics / traces / logs]
    API2 --> OBS
    W1 --> OBS
    W2 --> OBS
~~~

API và worker có thể chạy cùng một Spring Boot deployment hoặc tách thành deployment riêng. Nếu chạy chung, vẫn cần phân biệt thread pool, readiness và giới hạn tài nguyên. Tăng số replica chỉ tăng năng lực xử lý; nó không tự tạo ra phối hợp phân tán.

## 3. Những trạng thái không được chỉ giữ trong bộ nhớ instance

Các trạng thái sau cần được chia sẻ hoặc có cơ chế đồng bộ:

| Trạng thái | Rủi ro nếu chỉ lưu local | Nơi lưu phù hợp |
| --- | --- | --- |
| Notification/job state | Instance khác không biết job đã được claim hay hoàn tất. | Database hoặc broker có semantics phù hợp. |
| Lease owner và expiry | Nhiều worker có thể cùng nhận một job. | Database transaction hoặc distributed lease service. |
| Rate limit state | Tổng lưu lượng từ nhiều replica vượt quota Slack. | Redis atomic script hoặc rate limiter dùng chung. |
| OAuth token và refresh token | Mỗi instance dùng token cũ khác nhau hoặc refresh đồng thời. | Secret manager và token metadata store dùng chung. |
| Token version/cache invalidation | Instance tiếp tục dùng credential đã rotate/revoke. | Version trong store và invalidation event. |
| Retry schedule | Job retry bị mất khi process restart. | Cột available_at hoặc delayed queue bền vững. |
| Idempotency record | Callback/job trùng tạo side effect nhiều lần. | Unique constraint hoặc idempotency store dùng chung. |

Local cache vẫn hữu ích để giảm độ trễ, nhưng chỉ là bản sao có TTL/version. Không dùng local cache làm nguồn chân lý cho lease, quota hoặc trạng thái credential.

## 4. Chọn nguồn dữ liệu có thẩm quyền

Trước khi viết code, quyết định thành phần nào sở hữu trạng thái:

- Database sở hữu trạng thái nghiệp vụ của notification, lease, attempt, lịch retry và delivery result.
- Rate limiter dùng chung sở hữu token bucket/cửa sổ quota và thời điểm được gửi tiếp.
- Token store/secret manager sở hữu credential version đang active.
- Cache mỗi instance chỉ giữ bản sao có thể loại bỏ và nạp lại.

Tránh lưu một phần lease trong Redis, một phần trong database rồi để cả hai cùng quyết định worker nào là owner. Nếu chọn DB lease thì DB là nguồn quyết định claim/renew/release. Nếu chọn Redis lease, cần thiết kế durability, failover, fencing và đồng bộ với job state thật cẩn thận. Đừng để hai hệ thống độc lập cùng tuyên bố một job thuộc về mình.

Với phần lớn ứng dụng Spring Boot có queue/outbox trong relational database, DB-backed lease là lựa chọn đơn giản để bắt đầu. Có thể dùng Redis cho rate limiting vì thao tác token bucket cần tốc độ và tính nguyên tử cao; đây là hai loại trạng thái có yêu cầu khác nhau.

## 5. Mô hình trạng thái notification và attempt

Một notification có thể đi qua các trạng thái nội bộ:

~~~text
PENDING
  -> PROCESSING
  -> ACCEPTED

PENDING
  -> PROCESSING
  -> RETRY_SCHEDULED
  -> PROCESSING

PROCESSING
  -> FAILED_PERMANENT

PROCESSING
  -> UNKNOWN
  -> RECONCILIATION_REQUIRED
~~~

Các tên trạng thái là quy ước của ứng dụng. ACCEPTED nghĩa Slack transport đã xác nhận chấp nhận request theo response mà ứng dụng nhận được; nó không chứng minh người dùng đã đọc message. UNKNOWN dùng khi request có thể đã tới Slack nhưng client timeout hoặc mất response, nên chưa thể kết luận đã gửi hay chưa.

Nên tách notification/job khỏi delivery attempt. Bản ghi notification giữ mục tiêu, nội dung hoặc reference nội dung, destination key, thời hạn và trạng thái tổng thể. Bản ghi attempt giữ số lần gửi, transport, thời gian bắt đầu/kết thúc, response category và trace reference. Cấu trúc này giúp retry không ghi đè lịch sử lần gửi trước.

## 6. Vì sao dùng lease thay vì khóa giữ vô thời hạn?

Worker có thể chết do OOM, node restart, deployment rollout hoặc mất kết nối database. Nếu chỉ đánh dấu job là PROCESSING mà không có expiry, job có thể bị kẹt vĩnh viễn. Lease gắn quyền xử lý với một khoảng thời gian: worker claim job đến thời điểm hết hạn; nếu worker chết và không renew, worker khác có thể claim lại sau expiry.

Một lease cần ít nhất:

- Owner ID duy nhất cho instance/process hoặc worker execution.
- Thời điểm hết hạn theo đồng hồ của store dùng chung.
- Version/fencing token tăng dần mỗi lần cấp lease.
- Quy tắc renew, release và reclaim.
- Mọi cập nhật trạng thái phải kiểm tra owner/version còn hợp lệ.

Lease không phải bảo đảm exactly-once cho một HTTP request bên ngoài. Nó chỉ điều phối quyền sở hữu công việc trong hệ thống của ứng dụng.

## 7. Schema job và lease trong database

Ví dụ schema PostgreSQL đơn giản:

~~~sql
CREATE TABLE slack_notification_job (
    id                  UUID PRIMARY KEY,
    installation_id     UUID NOT NULL,
    destination_key     VARCHAR(120) NOT NULL,
    status              VARCHAR(32) NOT NULL,
    payload_ref         VARCHAR(240) NOT NULL,
    claim_count         INTEGER NOT NULL DEFAULT 0,
    attempt_count       INTEGER NOT NULL DEFAULT 0,
    available_at        TIMESTAMPTZ NOT NULL,
    lease_owner         VARCHAR(160),
    lease_until         TIMESTAMPTZ,
    lease_version       BIGINT NOT NULL DEFAULT 0,
    last_error_category VARCHAR(64),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_slack_job_ready
    ON slack_notification_job (available_at, created_at)
    WHERE status IN ('PENDING', 'RETRY_SCHEDULED');

CREATE INDEX idx_slack_job_expired_lease
    ON slack_notification_job (lease_until)
    WHERE status = 'PROCESSING';
~~~

Schema minh họa cần được điều chỉnh theo retention, partitioning và query pattern. Không lưu bot token hoặc webhook URL trong payload_ref; đây chỉ là reference tới nội dung được quản lý an toàn. Nếu payload có dữ liệu nhạy cảm, mã hóa hoặc lưu reference tới kho dữ liệu phù hợp.

Lease fields nằm ngay trên job giúp claim và chuyển trạng thái trong cùng transaction. Một hệ thống lớn có thể tách bảng lease riêng, nhưng cần bảo đảm claim job và tạo lease có tính nguyên tử.

## 8. Claim job nguyên tử với SKIP LOCKED

Với PostgreSQL, nhiều worker có thể lấy các job khác nhau bằng SELECT FOR UPDATE SKIP LOCKED trong transaction. Worker khóa các row nó chọn; worker khác bỏ qua các row đang bị khóa thay vì chờ và claim cùng job.

Ví dụ claim một job:

~~~sql
WITH candidate AS (
    SELECT id
    FROM slack_notification_job
    WHERE status IN ('PENDING', 'RETRY_SCHEDULED')
      AND available_at <= now()
      AND (lease_until IS NULL OR lease_until < now())
    ORDER BY available_at, created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE slack_notification_job AS job
SET status = 'PROCESSING',
    lease_owner = :owner_id,
    lease_until = now() + INTERVAL '30 seconds',
    lease_version = lease_version + 1,
    claim_count = claim_count + 1,
    updated_at = now()
FROM candidate
WHERE job.id = candidate.id
RETURNING job.*;
~~~

Đặt transaction ngắn: claim, đọc dữ liệu cần thiết và commit. Không giữ row lock trong lúc gọi Slack qua mạng. HTTP request có thể mất nhiều giây hoặc timeout; giữ transaction mở trong suốt thời gian đó làm tăng lock contention và giữ connection database không cần thiết.

Trong một số thiết kế, job PROCESSING hết lease được claim lại bằng một câu lệnh riêng. Cần kiểm tra lease expiry và tăng lease_version nguyên tử trong cùng thao tác reclaim:

~~~sql
WITH expired AS (
    SELECT id
    FROM slack_notification_job
    WHERE status = 'PROCESSING'
      AND lease_until < now()
    ORDER BY lease_until
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
UPDATE slack_notification_job AS job
SET lease_owner = :new_owner_id,
    lease_until = now() + INTERVAL '30 seconds',
    lease_version = lease_version + 1,
    claim_count = claim_count + 1,
    updated_at = now()
FROM expired
WHERE job.id = expired.id
RETURNING job.*;
~~~

claim_count đo số lần worker nhận quyền xử lý; attempt_count chỉ tăng khi thực sự bắt đầu một lần gọi Slack. Tách hai bộ đếm giúp phân biệt worker crash trước dispatch với một lần gửi đã được thực hiện.

## 9. Heartbeat và gia hạn lease

Nếu một lần gửi có thể mất lâu hơn thời hạn lease, worker cần renew trước khi hết hạn. Heartbeat phải chỉ cập nhật nếu worker vẫn là owner và version vẫn khớp:

~~~sql
UPDATE slack_notification_job
SET lease_until = now() + INTERVAL '30 seconds',
    updated_at = now()
WHERE id = :job_id
  AND status = 'PROCESSING'
  AND lease_owner = :owner_id
  AND lease_version = :lease_version
  AND lease_until > now();
~~~

Nếu số row cập nhật bằng 0, worker đã mất lease hoặc lease hết hạn. Worker phải ngừng nhận thêm bước xử lý có thể ngăn cản worker mới. Không tiếp tục renew bằng cách bỏ qua owner/version vì điều đó cho phép worker cũ chiếm lại job sau khi quyền đã chuyển giao.

Chọn lease duration dựa trên p99 của công việc và thời gian gián đoạn có thể chấp nhận. Heartbeat nên chạy ở khoảng ngắn hơn expiry một cách đủ an toàn, ví dụ mỗi 1/3 thời hạn lease, nhưng cần tránh tạo quá nhiều update. Đây là tham số vận hành cần đo bằng metrics, không phải hằng số đúng cho mọi hệ thống.

## 10. Fencing token ngăn worker cũ ghi đè trạng thái mới

Một lease có thể hết hạn khi worker A đang bị pause bởi GC hoặc mất kết nối. Worker B claim lại job với lease_version mới. Sau đó worker A tỉnh lại và cố cập nhật kết quả. Nếu chỉ kiểm tra job ID, A có thể ghi đè trạng thái của B.

Fencing token là version tăng dần mỗi lần cấp lease. Mọi thao tác ghi kết quả phải có điều kiện owner và version:

~~~sql
UPDATE slack_notification_job
SET status = 'ACCEPTED',
    lease_owner = NULL,
    lease_until = NULL,
    updated_at = now()
WHERE id = :job_id
  AND status = 'PROCESSING'
  AND lease_owner = :owner_id
  AND lease_version = :lease_version
  AND lease_until > now();
~~~

Nếu update ảnh hưởng 0 row, worker không còn quyền cập nhật job. Ghi log/metric cho tình huống stale worker và không ghi đè kết quả mới hơn.

Fencing token chỉ bảo vệ tài nguyên có kiểm tra token. Slack API không biết lease_version của ứng dụng, vì vậy nó không thể ngăn một worker cũ đã bắt đầu HTTP request gửi message sau khi lease hết hạn. Cần kết hợp timeout có giới hạn, kiểm tra lease trước khi dispatch, idempotency nội bộ và trạng thái UNKNOWN khi không xác định được kết quả bên ngoài.

## 11. Xử lý timeout, stale worker và khả năng gửi trùng

Gửi message là side effect bên ngoài database. Có một cửa sổ lỗi không thể giải quyết chỉ bằng transaction nội bộ:

1. Worker A gửi request tới Slack.
2. Slack có thể đã nhận và tạo message.
3. Response bị mất hoặc worker A bị dừng trước khi lưu kết quả.
4. Lease hết hạn, worker B claim lại job.
5. Worker B không biết message trước đã được tạo hay chưa.

Nếu B gửi lại ngay, người nhận có thể thấy hai message. Vì vậy, không tuyên bố exactly-once chỉ vì dùng lease hoặc unique constraint.

Thiết kế thực tế:

- Lưu trạng thái DISPATCH_STARTED trước khi gọi transport.
- Ghi attempt ID và lease version.
- Đặt HTTP connect/read timeout hợp lý.
- Nếu nhận response thành công, cập nhật ACCEPTED bằng owner/version hiện tại.
- Nếu nhận lỗi chắc chắn không gửi, phân loại retryable/permanent.
- Nếu timeout sau khi request có thể đã tới Slack, đặt UNKNOWN và chạy reconciliation theo khả năng của transport.
- Chỉ retry UNKNOWN theo chính sách đã đánh giá duplicate risk và business impact.

Với Incoming Webhooks và chat.postMessage, không mặc định có idempotency key tổng quát để Slack loại bỏ mọi request trùng. Nếu nghiệp vụ không chịu được duplicate, cân nhắc thiết kế message có notification reference để đối soát, hoặc dùng một quy trình cập nhật message có lưu timestamp khi response được nhận.

## 12. Lease và graceful shutdown khi deploy

Khi Kubernetes rollout hoặc process nhận SIGTERM, worker nên dừng claim job mới, hoàn tất công việc đang chạy trong thời hạn grace period và release lease nếu có thể. Nếu không thể hoàn tất, để lease hết hạn để worker khác reclaim.

Quy trình shutdown:

1. Chuyển readiness sang false để không nhận thêm request/traffic không cần thiết.
2. Dừng poller/consumer nhận job mới.
3. Cho các attempt đang chạy hoàn tất trong grace period.
4. Renew lease chỉ khi worker còn tiếp tục xử lý và có thể hoàn tất an toàn.
5. Nếu phải dừng, ghi trạng thái phù hợp và release lease có điều kiện owner/version.
6. Đóng Slack client, executor và database pool sau khi worker đã dừng.
7. Nếu process bị kill đột ngột, lease expiry cho phép recovery.

Không release lease của job đang có HTTP request chưa rõ kết quả rồi lập tức cho worker khác gửi lại mà không đánh dấu UNKNOWN. Graceful shutdown giảm xác suất này nhưng không loại bỏ crash hoặc node failure.

## 13. Rate limit phải dùng chung giữa các instance

Nếu có 5 worker replica và mỗi replica tự giới hạn 1 request/giây, tổng lưu lượng có thể lên tới 5 request/giây. Nếu quota áp dụng cho toàn workspace/app/method hoặc channel, giới hạn local không bảo vệ được quota chung.

Distributed rate limiter cần được đặt trước transport. Mỗi instance hỏi cùng một bộ điều phối quota trước khi gọi Slack. Key nên phản ánh phạm vi giới hạn thực tế, có thể gồm:

- Slack app hoặc installation.
- Workspace/team.
- Web API method.
- Channel khi method có giới hạn theo channel.
- Transport type, nếu chính sách webhook và Web API khác nhau.

Không giả định một bucket toàn cục duy nhất phù hợp mọi API. Slack áp dụng các nhóm rate limit theo method và workspace; một số phương thức gửi message có giới hạn đặc thù theo channel. Dùng tài liệu Slack hiện hành và response thực tế để cấu hình policy.

## 14. Chọn thuật toán rate limiter phân tán

Một số lựa chọn thường gặp:

| Thuật toán | Đặc điểm | Phù hợp khi |
| --- | --- | --- |
| Fixed window | Đếm số request trong cửa sổ thời gian cố định. | Chính sách đơn giản, chấp nhận burst ở biên cửa sổ. |
| Sliding window | Tính lưu lượng trong cửa sổ trượt. | Cần phân bố request đều hơn fixed window. |
| Token bucket | Token được bổ sung theo tốc độ; request tiêu thụ token. | Muốn kiểm soát average rate và burst có giới hạn. |
| Leaky bucket | Xử lý request theo tốc độ thoát ổn định. | Muốn điều tiết lưu lượng thành dòng đều. |
| Semaphore/concurrency limit | Giới hạn số request đồng thời. | Bảo vệ connection pool hoặc downstream concurrency; không thay rate limit theo thời gian. |

Token bucket là điểm bắt đầu hữu ích cho sender. Có thể có bucket cấp workspace/method và bucket cấp channel đồng thời. Một request chỉ được gửi khi tất cả bucket liên quan đều cấp phép. Nếu một bucket không đủ token, tính thời điểm retry và trả job về lịch chờ thay vì giữ worker thread ngủ.

## 15. Cập nhật token bucket nguyên tử bằng Redis

Nếu dùng Redis, thao tác đọc token, tính refill, quyết định cho phép và ghi trạng thái phải nguyên tử. Nếu làm bằng nhiều lệnh GET rồi SET, hai instance có thể cùng thấy một token và cùng gửi.

Có thể dùng Redis Lua script để thực hiện toàn bộ bước trong một thao tác. Redis script chạy nguyên tử trên server; mọi worker cùng key sẽ được tuần tự hóa tại điểm cập nhật.

Mô hình dữ liệu:

~~~text
key: slack:rate:{app}:{team}:{method}:{channel}
fields:
  tokens
  updated_at_ms
TTL: đủ dài để giữ trạng thái bucket trong khoảng không hoạt động
~~~

Script nên lấy thời gian từ Redis server bằng TIME để các JVM không cần đồng bộ đồng hồ chính xác cho phép tính bucket. Công thức cơ bản:

~~~text
elapsed = max(0, now - updated_at)
tokens = min(capacity, tokens + elapsed * refill_rate)
if tokens >= request_cost:
    tokens = tokens - request_cost
    allowed = true
else:
    wait = (request_cost - tokens) / refill_rate
    allowed = false
store tokens and updated_at
~~~

Đây là thuật toán minh họa; script production cần validate tham số, xử lý key mới, TTL và đơn vị thời gian chính xác. Với request cần nhiều bucket, Lua script có thể kiểm tra và tiêu thụ tất cả bucket trong cùng một thao tác nếu các key cùng Redis Cluster hash slot. Nếu không thể atomic trên nhiều key, thiết kế một limiter trung tâm hoặc chấp nhận reservation/compensation có kiểm soát.

## 16. Xử lý HTTP 429 và Retry-After dùng chung

Khi Slack trả HTTP 429, đọc header Retry-After và cập nhật thời điểm được phép gửi tiếp trong shared limiter. Tất cả instance cần nhìn thấy thời điểm đó; nếu chỉ instance nhận 429 trì hoãn, instance khác vẫn có thể tiếp tục gửi và kéo dài rate limit.

Quy trình:

1. Phân loại response là rate limited.
2. Parse Retry-After theo đơn vị giây theo response của Slack.
3. Cập nhật shared cooldown cho đúng rate-limit key.
4. Tính available_at cho job.
5. Trả job về RETRY_SCHEDULED hoặc trạng thái deferred.
6. Worker khác khi acquire quota phải đọc cooldown chung trước khi dispatch.
7. Sau thời gian chờ, thử lại với jitter phù hợp để tránh nhiều worker thức dậy cùng lúc.

Nếu Retry-After không có hoặc không hợp lệ, dùng backoff có giới hạn và policy theo method; không retry liên tục. Không giữ thread worker bằng Thread.sleep trong thời gian chờ dài. Lưu available_at để worker khác xử lý job khác.

## 17. Phối hợp nhiều bucket và tránh head-of-line blocking

Một workspace có thể có nhiều channel. Nếu toàn bộ gửi message dùng chung một bucket nhỏ, một channel bị rate limit có thể chặn mọi channel khác. Nếu chỉ có bucket theo channel, tổng lưu lượng workspace có thể vượt quota chung.

Một thiết kế có thể áp dụng cả hai:

- Bucket method/workspace để bảo vệ quota chung.
- Bucket channel để bảo vệ giới hạn riêng cho channel.
- Cooldown method/workspace khi Slack trả 429 tương ứng.
- Cooldown channel nếu policy/response cho biết phạm vi channel.
- Queue tách partition hoặc scheduling theo destination để một channel không chặn các channel khác.

Cần xác định bucket nào được kiểm tra cho từng method/transport. Không tự động áp dụng cooldown của một channel lên toàn bộ workspace nếu Slack response/policy không yêu cầu. Ngược lại, không bỏ qua cooldown rộng hơn chỉ vì channel bucket còn token.

## 18. Chọn hành vi khi Redis hoặc rate limiter không khả dụng

Khi shared rate limiter mất kết nối, sender cần chính sách rõ ràng:

- **Fail closed:** tạm dừng dispatch vì không thể xác minh quota chung. Phù hợp khi vượt rate limit có tác động lớn hoặc gửi trùng/ồn ào rất rủi ro.
- **Fail open có giới hạn:** dùng local emergency limiter thấp hơn quota dự kiến trong thời gian ngắn. Phù hợp khi availability quan trọng hơn và có thể chấp nhận một mức rủi ro được định lượng.
- **Queue and defer:** giữ job trong database và đợi limiter phục hồi. Đây thường là lựa chọn an toàn cho notification không cần gửi tức thời.

Không để mỗi replica tự chuyển sang quota local tối đa khi Redis lỗi; điều đó biến sự cố limiter thành burst từ toàn bộ fleet. Cần circuit breaker, timeout ngắn, alert và một policy thống nhất. Khi Redis phục hồi, không phát đồng loạt backlog; tiếp tục dispatch theo tốc độ bucket.

## 19. Token store dùng chung theo installation

Token store dùng chung giúp mọi instance lấy đúng credential cho installation tương ứng. Nó không có nghĩa tất cả token phải được lưu plaintext trong một Redis hash.

Metadata installation có thể gồm:

| Field | Ý nghĩa |
| --- | --- |
| installation_id | Khóa nội bộ của installation. |
| app_id | Slack app đã cài. |
| team_id / enterprise_id | Workspace hoặc enterprise context. |
| token_type | BOT, USER hoặc loại credential nội bộ khác. |
| secret_ref | Tham chiếu tới secret manager hoặc ciphertext record. |
| token_version | Version credential hiện hành. |
| scopes | Scope đã được cấp, metadata không nhạy cảm. |
| expires_at | Thời điểm access token hết hạn nếu có. |
| status | ACTIVE, REAUTH_REQUIRED, REVOKED, DISABLED. |
| updated_at | Thời điểm cập nhật. |

Mỗi API call phải resolve installation từ tenant/workspace context đã được xác thực. Không nhận một installation ID tùy ý từ request caller rồi lấy token tương ứng. Kiểm tra status và scopes trước khi tạo client hoặc gọi method.

## 20. Mã hóa token và cache cục bộ có version

Nếu token được lưu trong database, dùng envelope encryption hoặc cơ chế mã hóa được tổ chức phê duyệt. Khóa mã hóa được giữ trong KMS/secret manager; database lưu ciphertext và metadata. Nếu dùng secret manager riêng cho từng installation, database chỉ giữ secret reference.

Mỗi instance có thể cache token để tránh đọc secret store trên mọi request, nhưng cache phải có:

- TTL ngắn phù hợp với token lifecycle.
- token_version đi kèm giá trị cache.
- Invalidation khi token rotate, revoke hoặc status thay đổi.
- Không ghi giá trị token vào log hoặc metric.
- Không dùng cache khi version/status không thể xác minh sau một sự kiện revoke quan trọng.

Khi có thay đổi credential, phát invalidation event qua pub/sub hoặc message bus. Pub/sub có thể mất message khi subscriber offline; do đó TTL/version check vẫn cần làm lớp bảo vệ cuối cùng.

## 21. Refresh token cần lease hoặc lock dùng chung

Khi Slack token rotation được bật, nhiều worker không được refresh cùng installation đồng thời. Nếu cùng dùng một refresh token, một worker có thể thay thế token trong khi worker khác vẫn cố dùng giá trị cũ.

Dùng refresh lease theo installation:

1. Đọc token version và expires_at.
2. Nếu access token còn đủ hạn, dùng token hiện tại.
3. Nếu cần refresh, claim lease cho installation bằng atomic update/lock.
4. Worker sở hữu lease đọc refresh token mới nhất.
5. Gọi OAuth refresh endpoint.
6. Lưu access token, refresh token, expires_at và version mới trong một transaction.
7. Publish invalidation event.
8. Release lease.
9. Worker không sở hữu lease chờ hoặc đọc lại version mới, không tự refresh song song.

Nếu lease hết hạn trong lúc refresh request còn đang chạy, fencing/version check phải ngăn worker cũ ghi đè token version mới. Nếu kết quả refresh không rõ do timeout, không retry mù bằng refresh token cũ; đánh dấu cần đối soát hoặc re-authorization theo policy.

## 22. Token store và rate limiter phải tách mục đích

Hai hệ thống đều dùng chung giữa các instance nhưng có yêu cầu khác nhau:

| Tiêu chí | Token store | Rate limiter |
| --- | --- | --- |
| Dữ liệu | Credential và metadata installation. | Token bucket, cooldown và quota state. |
| Độ nhạy | Rất cao; chứa hoặc tham chiếu secret. | Thường không chứa credential, nhưng có metadata workspace/channel. |
| Durability | Cần bền vững và có backup bảo vệ. | Có thể dùng Redis; cần xác định hành vi khi state mất. |
| Cache | Cache versioned, TTL và invalidation. | Không dựa vào local cache để quyết định quota. |
| Quyền truy cập | Rất hạn chế theo workload. | Chỉ worker/limiter được phép cập nhật key. |
| Rotation | Có vòng đời OAuth/credential. | Refill, cooldown và expiry theo policy. |

Không dùng cùng một keyspace hoặc quyền Redis rộng cho cả hai nếu có thể tách. Token store nên ưu tiên bí mật và durability; rate limiter ưu tiên thao tác atomic, latency thấp và chính sách failover rõ ràng.

## 23. Ví dụ Java/Spring điều phối job theo lease

Ví dụ service ở mức kiến trúc; repository cần triển khai claim bằng transaction và câu lệnh atomic tương ứng với database:

~~~java
@Component
public class SlackJobWorker {
    private final SlackJobRepository jobs;
    private final DistributedRateLimiter limiter;
    private final SlackCredentialResolver credentials;
    private final SlackTransport transport;

    public void pollOnce(String instanceId) {
        jobs.claimNext(instanceId, Duration.ofSeconds(30))
            .ifPresent(job -> process(instanceId, job));
    }

    private void process(String instanceId, ClaimedSlackJob job) {
        LeaseToken lease = job.leaseToken();

        try {
            if (!jobs.renewIfOwner(job.id(), lease, Duration.ofSeconds(30))) {
                return;
            }

            RateLimitDecision decision =
                limiter.acquire(job.rateLimitKeys());

            if (!decision.allowed()) {
                jobs.deferIfOwner(
                    job.id(), lease, decision.retryAt());
                return;
            }

            SlackCredential credential =
                credentials.resolve(job.installationId());

            if (!jobs.markDispatchStarted(job.id(), lease)) {
                return;
            }

            SlackSendResult result =
                transport.send(job.command(), credential);

            jobs.completeIfOwner(job.id(), lease, result);
        } catch (KnownTransientFailure ex) {
            jobs.retryIfOwner(job.id(), lease, ex.retryAt());
        } catch (UnknownDeliveryOutcome ex) {
            jobs.markUnknownIfOwner(job.id(), lease);
        } catch (Exception ex) {
            jobs.failOrClassifyIfOwner(job.id(), lease, ex);
        }
    }
}
~~~

Các method repository phải kiểm tra lease owner và fencing version trong câu lệnh update. Không bắt exception tổng quát rồi retry tất cả lỗi; phân loại lỗi xác thực, thiếu scope, rate limit, timeout và lỗi payload theo policy. Đặc biệt, timeout sau dispatch có thể là UNKNOWN chứ không phải transient failure chắc chắn an toàn để gửi lại.

## 24. Triển khai trên Kubernetes và rollout nhiều replica

Khi chạy trên Kubernetes:

- Dùng Deployment replica cho API và worker; có thể tách worker Deployment để scale độc lập.
- Cấu hình resource requests/limits và thread pool phù hợp để tránh một instance claim quá nhiều job.
- Readiness chuyển false trước khi shutdown; liveness không fail chỉ vì Slack tạm lỗi.
- Dùng terminationGracePeriodSeconds đủ cho worker dừng claim và xử lý attempt đang chạy.
- Secret được inject từ external secret provider hoặc workload identity, không đóng gói vào image.
- Database migration tương thích rolling deployment; không đổi schema theo cách làm pod cũ không đọc được trong lúc rollout.
- Rate limiter và token store endpoint là dịch vụ dùng chung; cấu hình timeout, pool và retry riêng.
- Theo dõi replica count, active leases, expired leases, queue age và 429.
- Không dùng pod name làm installation identity; dùng owner ID duy nhất cho process execution và lease version do store cấp.

Scale worker theo backlog và độ trễ queue, nhưng không chỉ dựa vào CPU. Slack quota có thể là giới hạn chính; tăng replica khi limiter đang defer toàn bộ job sẽ không tăng throughput mà chỉ tạo thêm contention.

## 25. Đồng hồ, network partition và failover

Lease, token expiry, Retry-After và distributed limiter phụ thuộc thời gian. Dùng thời gian do database/Redis server cung cấp khi thực hiện phép so sánh lease hoặc refill bucket để tránh mỗi JVM lệch nhau. Đồng bộ NTP cho log timestamp và timestamp verification inbound.

Khi network partition:

- Worker không truy cập được lease store phải ngừng claim job mới.
- Worker mất kết nối sau khi đã dispatch cần ghi nhận kết quả UNKNOWN nếu không xác định được Slack đã nhận hay chưa.
- Redis limiter không truy cập được phải theo fail policy đã chọn, không tự mở quota không giới hạn.
- Token store không truy cập được thì không lấy credential từ nguồn không xác định hoặc từ cache đã quá hạn/revoked.
- Sau failover, kiểm tra lease hết hạn, refresh operation dở dang và queue backlog trước khi tăng worker concurrency.

Một lease hết hạn không chứng minh worker cũ đã chết; nó chỉ cho phép owner mới tiếp quản theo policy. Fencing token và conditional update bảo vệ state nội bộ, nhưng không thể thu hồi một HTTP request đã gửi tới Slack.

## 26. Observability cho phối hợp phân tán

Theo dõi metrics dùng chung để phát hiện lỗi phối hợp:

| Metric | Ý nghĩa |
| --- | --- |
| slack.jobs.claimed | Số job được claim. |
| slack.jobs.lease_renew_failed | Số lần renew lease thất bại. |
| slack.jobs.lease_expired | Số lease hết hạn. |
| slack.jobs.stale_write_rejected | Số cập nhật bị từ chối do fencing token/owner không còn hợp lệ. |
| slack.rate_limit.allowed | Số lượt limiter cho phép. |
| slack.rate_limit.deferred | Số lượt bị trì hoãn. |
| slack.rate_limit.backend_unavailable | Số lần shared limiter không truy cập được. |
| slack.token.refresh_lock_wait | Thời gian chờ refresh lease. |
| slack.token.refresh_failed | Số lần refresh thất bại. |
| slack.token.cache_version_mismatch | Số lần cache phát hiện version cũ. |
| slack.delivery.unknown | Số delivery có kết quả chưa xác định. |

Metric tags phải có cardinality thấp. Không dùng job ID, installation ID, channel ID hoặc token version làm tag nếu số lượng giá trị có thể lớn. Đưa các ID cần điều tra vào structured log hoặc trace có kiểm soát.

Log nên ghi instance ID, job ID nội bộ, lease version, attempt, rate-limit decision, installation reference, transport và outcome. Không ghi token, webhook URL hoặc nội dung message nhạy cảm.

## 27. Kiểm thử chạy nhiều instance

Các test quan trọng:

- Hai worker đồng thời claim cùng queue chỉ nhận các job khác nhau.
- Worker A giữ lease; worker B không claim job đó trước expiry.
- Worker A chết; sau expiry worker B reclaim được job.
- Worker A tỉnh lại sau khi B reclaim; cập nhật bằng lease version cũ bị từ chối.
- Heartbeat thất bại khiến worker ngừng xử lý hoặc không ghi kết quả.
- Nhiều instance cùng acquire limiter không vượt token bucket đã cấu hình.
- HTTP 429 từ một worker cập nhật shared cooldown và worker khác cũng defer.
- Redis limiter unavailable kích hoạt đúng fail-closed/fail-open policy.
- Hai instance cùng refresh một installation chỉ có một refresh owner.
- Token version mới được publish; cache instance khác được invalidation hoặc hết TTL.
- Revoke token khiến cache cũ không tiếp tục được dùng sau thời gian policy cho phép.
- Rolling shutdown dừng claim mới và để lease phục hồi nếu process bị kill.
- Timeout sau dispatch tạo UNKNOWN thay vì retry mù.

Dùng integration test với database/Redis thật hoặc Testcontainers khi cần xác minh transaction, Lua script, unique constraint và concurrency. Mock đơn thuần không chứng minh được tính nguyên tử của hệ thống phân tán.

## 28. Checklist production

- [ ] Job state và retry schedule được lưu bền vững, không chỉ trong JVM.
- [ ] Lease claim/renew/release là thao tác nguyên tử.
- [ ] Lease có owner, expiry và fencing version.
- [ ] Mọi cập nhật job kiểm tra owner/version; stale write bị từ chối.
- [ ] HTTP call không chạy bên trong transaction giữ row lock.
- [ ] Timeout sau dispatch có trạng thái UNKNOWN và policy reconciliation.
- [ ] Shared rate limiter bao phủ đúng phạm vi app/workspace/method/channel.
- [ ] Các bucket cần thiết được cập nhật nguyên tử.
- [ ] HTTP 429 và Retry-After cập nhật cooldown dùng chung.
- [ ] Worker defer job thay vì ngủ thread trong thời gian chờ dài.
- [ ] Redis/backend limiter có fail policy, timeout và alert rõ ràng.
- [ ] Token store ánh xạ credential theo app/workspace/installation.
- [ ] Token được mã hóa hoặc tham chiếu secret manager; không lưu plaintext tùy tiện.
- [ ] Token cache có TTL/version/invalidation và không log secret.
- [ ] Refresh token được bảo vệ bằng lease/lock và cập nhật nguyên tử.
- [ ] Shutdown dừng claim mới, xử lý attempt và release lease có điều kiện.
- [ ] Có metrics cho lease expiry, stale write, limiter defer, token refresh và UNKNOWN.
- [ ] Có integration test nhiều worker, concurrency, failover và rolling shutdown.

## 29. Nguyên tắc cần ghi nhớ

Khi chạy nhiều instance, lease điều phối quyền xử lý job; fencing version ngăn worker cũ ghi đè trạng thái; distributed rate limiter phối hợp quota giữa các replica; shared token store cung cấp credential đúng installation và đồng bộ việc refresh/rotation. Các trạng thái này cần một nguồn dữ liệu có thẩm quyền, thao tác nguyên tử và quy tắc phục hồi khi instance hoặc mạng gặp lỗi.

Lease không bảo đảm exactly-once cho Slack API. Một request có thể đã tới Slack trước khi worker mất lease hoặc timeout; hãy dùng attempt record, trạng thái UNKNOWN và reconciliation thay vì retry mù. Rate limiter phải chia sẻ giữa mọi worker theo phạm vi quota thực tế, xử lý Retry-After và có fail policy khi backend limiter mất kết nối. Token store cần mã hóa, versioning, cache invalidation và refresh lease. Kết hợp DB-backed job state, lease có fencing, limiter phân tán, token store an toàn và kiểm thử concurrency giúp Java/Spring scale ngang mà vẫn kiểm soát được gửi trùng, rate limit và credential lifecycle.
