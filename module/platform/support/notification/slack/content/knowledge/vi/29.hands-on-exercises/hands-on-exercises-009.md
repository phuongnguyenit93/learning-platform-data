# Diễn tập Slack lỗi, token bị thu hồi, channel bị lưu trữ và phục hồi backlog

Bài thực hành này mô phỏng một ca vận hành trong đó hệ thống thông báo Slack gặp nhiều sự cố liên tiếp: Slack API tạm thời không phản hồi, bot token bị thu hồi, channel nhận thông báo bị archive và hàng đợi tích tụ nhiều notification. Nhiệm vụ của bạn là giữ trạng thái delivery chính xác, ngăn retry vô ích, khôi phục đúng installation/channel rồi giải phóng backlog theo thứ tự ưu tiên.

Bạn sẽ dùng một Slack simulator hoặc workspace sandbox riêng. Không chạy fault injection, thu hồi token hay archive channel trong workspace production. Kết thúc bài tập, hệ thống phải phân biệt được notification đã gửi, chưa gửi, cần retry, bị chặn bởi cấu hình và có kết quả chưa xác định; việc khôi phục không được tạo message trùng hoặc gửi cảnh báo đã hết hạn.

## 1. Mục tiêu thực hành

Sau khi hoàn thành, bạn có thể:

- Phân biệt lỗi transport như timeout/HTTP 503 với lỗi nghiệp vụ trong Slack Web API response.
- Xử lý `ok: false` và các error code như `token_revoked`, `is_archived`, `missing_scope`.
- Tiếp nhận `tokens_revoked` và vô hiệu hóa đúng token record của installation.
- Chặn worker tiếp tục gửi bằng credential đã bị thu hồi.
- Phân biệt channel bị archive với app bị uninstall hoặc token bị revoke.
- Dừng retry cho lỗi không thể tự phục hồi và giữ retry cho lỗi tạm thời.
- Bảo toàn job trong durable queue khi Slack không khả dụng.
- Phục hồi token, cập nhật channel routing và drain backlog có giới hạn.
- Dùng idempotency, TTL, priority và generation fencing để tránh duplicate hoặc gửi nhầm đích.
- Đọc metrics/logs và lập báo cáo sau sự cố.

## 2. Kịch bản sự cố

Bạn đang trực vận hành một ứng dụng Java/Spring gửi cảnh báo deployment và incident tới Slack. Hệ thống có một workspace sandbox, một bot installation, một channel cảnh báo và một durable queue.

Lúc đầu mọi thứ hoạt động bình thường. Sau đó Slack API có một đợt lỗi tạm thời. Trong khi backlog đang tăng, bot token của workspace bị thu hồi. Một lúc sau, channel nhận cảnh báo cũ bị archive. Khi đội vận hành khôi phục quyền và chọn channel thay thế, queue đã có nhiều notification ở các trạng thái khác nhau.

**Timeline của bài diễn tập**

1. **09:00 — Baseline ổn định:** Queue rỗng, token active, channel mở và notification được gửi thành công.
2. **09:05 — Slack API tạm thời lỗi:** Simulator trả HTTP 503 hoặc timeout; notification bắt đầu tích tụ.
3. **09:10 — Bot token bị thu hồi:** Ứng dụng nhận `tokens_revoked`; các request tiếp theo trả `ok: false` với lỗi xác thực.
4. **09:15 — Channel bị archive:** Một số job có destination cũ gặp `is_archived`.
5. **09:25 — Khôi phục quyền và routing:** Admin cài đặt/ủy quyền lại app trong sandbox và chọn channel thay thế.
6. **09:30 — Drain backlog:** Worker gửi các job còn hiệu lực theo quota, priority và TTL.

Các mốc thời gian là thời gian mô phỏng. Bạn có thể điều chỉnh trong test, miễn giữ đúng thứ tự sự kiện và ghi lại thời điểm từng chuyển trạng thái.

## 3. Môi trường và kiến trúc cần có

Bạn cần một ứng dụng Java/Spring có các thành phần tương đương sau:

| Thành phần | Trách nhiệm |
|---|---|
| `NotificationIngress` | Nhận event/command, validate và ghi job bền vững |
| `NotificationOutbox` hoặc durable queue | Lưu job chờ gửi, retry và lịch xử lý |
| `SlackDeliveryWorker` | Claim job, kiểm tra installation và gửi Slack |
| `SlackGateway` | Adapter gọi Slack Web API hoặc simulator |
| `InstallationRepository` | Lưu workspace, token state, expiry và generation |
| `ChannelRoutingRepository` | Ánh xạ loại notification sang channel đang hoạt động |
| `DeliveryRepository` | Lưu attempt, trạng thái, lỗi và message timestamp |
| `RetryScheduler` | Đưa job tới hạn trở lại worker |
| `RateLimiter` | Giới hạn tốc độ theo workspace/method/channel |
| `Metrics` và structured logging | Theo dõi queue, delivery, retry và lỗi |

Luồng gửi nên có dạng:

```mermaid
flowchart LR
    A[Business event] --> B[Ingress]
    B --> C[Durable outbox/queue]
    C --> D[Worker claim]
    D --> E{Installation active?}
    E -->|No| F[Suppress / blocked]
    E -->|Yes| G{Generation matches?}
    G -->|No| F
    G -->|Yes| H[Resolve token + channel]
    H --> I[Rate limiter]
    I --> J[SlackGateway]
    J --> K{API result}
    K -->|ok=true| L[ACCEPTED]
    K -->|Transient| M[RETRY_SCHEDULED]
    K -->|Revoked / archived| N[BLOCKED]
    K -->|Unknown outcome| O[UNKNOWN]
```

Ingress không chờ Slack gửi xong mới acknowledge event. Hãy persist job trước khi ack theo giao thức đang dùng. Worker gửi bất đồng bộ và cập nhật delivery state sau khi nhận kết quả.

### Công cụ gợi ý

- JDK 17 trở lên và Spring Boot.
- JUnit 5 và Mockito cho unit tests.
- H2 hoặc PostgreSQL test database cho trạng thái queue/installation.
- WireMock hoặc một `SlackGateway` giả để mô phỏng HTTP response.
- Micrometer hoặc metrics abstraction tương đương.
- Workspace Slack sandbox nếu muốn kiểm tra cuối cùng trên Slack thật.

Không cần dùng credential thật để hoàn thành phần fault injection. Simulator phải cho phép đặt response xác định theo từng attempt.

## 4. Chuẩn bị dữ liệu ban đầu

Tạo một installation giả lập:

| Trường | Giá trị mô phỏng |
|---|---|
| `app_id` | `A-SANDBOX` |
| `team_id` | `T-SANDBOX` |
| `installation_id` | `inst-sandbox-01` |
| `status` | `ACTIVE` |
| `generation` | `7` |
| `bot_user_id` | `U-BOT-SANDBOX` |
| `token_status` | `ACTIVE` |
| `channel_id` | `C-ALERTS-OLD` |
| `channel_status` | `ACTIVE` |

Token value chỉ là secret giả hoặc token được giữ trong mock. Không ghi token plaintext vào fixture, log hoặc source control.

Tạo ba loại notification:

| ID | Priority | Nội dung | TTL trong bài tập |
|---|---|---|---|
| `N-CRIT-001` | Critical | Production checkout đang down | 2 giờ |
| `N-NORM-001` | Normal | Deployment staging hoàn tất | 4 giờ |
| `N-BULK-001` | Bulk | Báo cáo tổng hợp định kỳ | 30 phút |

Mỗi job cần có `notification_id`, `installation_id`, `installation_generation`, `channel_route_key`, `priority`, `created_at`, `expires_at`, `attempt_count`, `next_attempt_at`, `status` và `idempotency_key`.

Ví dụ bản ghi job:

```json
{
  "notification_id": "N-CRIT-001",
  "installation_id": "inst-sandbox-01",
  "installation_generation": 7,
  "channel_route_key": "production-incidents",
  "priority": "CRITICAL",
  "created_at": "2026-12-13T09:00:00Z",
  "expires_at": "2026-12-13T11:00:00Z",
  "attempt_count": 0,
  "status": "PENDING",
  "idempotency_key": "incident:INC-842:opened"
}
```

Timestamp trên là dữ liệu fixture, không phải thời gian thực. Dùng `Instant`/UTC cho expiry và lưu channel routing dưới dạng key nghiệp vụ để có thể cập nhật destination mà không phải sửa nội dung job cũ.

## 5. Xây dựng Slack simulator

Tạo interface để worker không phụ thuộc trực tiếp vào HTTP client:

```java
public interface SlackGateway {
    SlackSendResult postMessage(
        String accessToken,
        String channelId,
        String text,
        String idempotencyReference
    );
}

public record SlackSendResult(
    int httpStatus,
    boolean apiOk,
    String error,
    String channelId,
    String messageTs,
    Integer retryAfterSeconds
) {}
```

`idempotencyReference` là correlation reference nội bộ trong simulator; Slack Web API không cung cấp idempotency key chung cho `chat.postMessage`. Không được giả định truyền trường này vào Slack sẽ khiến Slack tự deduplicate.

Tạo fake gateway có thể cấu hình chuỗi response theo từng lần gọi:

```java
public final class ScenarioSlackGateway implements SlackGateway {
    private final Queue<SlackSendResult> scriptedResults = new ArrayDeque<>();
    private final List<RecordedSlackRequest> requests = new ArrayList<>();

    public void thenReturn(SlackSendResult result) {
        scriptedResults.add(result);
    }

    @Override
    public SlackSendResult postMessage(
            String token,
            String channel,
            String text,
            String reference) {
        requests.add(new RecordedSlackRequest(channel, text, reference));
        SlackSendResult next = scriptedResults.poll();
        if (next == null) {
            return new SlackSendResult(
                200, true, null, channel, "1700000000.000100", null);
        }
        return next;
    }

    public List<RecordedSlackRequest> requests() {
        return List.copyOf(requests);
    }
}
```

`RecordedSlackRequest` là record nội bộ chứa channel, text và correlation reference; tuyệt đối không lưu token trong request history. Trong test đồng thời, bảo vệ queue/list bằng thread-safe collection hoặc đồng bộ hóa phù hợp.

Chuẩn bị các response fixture:

```java
SlackSendResult success = new SlackSendResult(
    200, true, null, "C-ALERTS-OLD", "1700000000.000100", null);

SlackSendResult transientFailure = new SlackSendResult(
    503, false, "service_unavailable", null, null, null);

SlackSendResult revoked = new SlackSendResult(
    200, false, "token_revoked", null, null, null);

SlackSendResult archived = new SlackSendResult(
    200, false, "is_archived", null, null, null);

SlackSendResult rateLimited = new SlackSendResult(
    429, false, "ratelimited", null, null, 30);
```

Đây là model mô phỏng hai lớp HTTP và Slack API. Trong adapter thật, `retryAfterSeconds` được lấy từ response header `Retry-After`; `apiOk` chỉ được đọc từ JSON Web API body. HTTP 503 không có JSON `ok` đáng tin cậy; simulator đặt `false` chỉ để biểu diễn không có API success.

## 6. Thiết kế delivery state trước khi diễn tập

Dùng trạng thái rõ ràng để mỗi sự cố có hành động riêng:

| State | Ý nghĩa | Có được worker claim tiếp? |
|---|---|---|
| `PENDING` | Job mới, chưa gửi | Có |
| `IN_FLIGHT` | Worker đang xử lý attempt | Không |
| `ACCEPTED` | Slack trả `ok: true` | Không |
| `RETRY_SCHEDULED` | Lỗi tạm thời, có `next_attempt_at` | Khi đến hạn |
| `BLOCKED_AUTH` | Token bị thu hồi hoặc installation cần reauthorize | Không, chờ khôi phục quyền |
| `BLOCKED_DESTINATION` | Channel không hợp lệ/đã archive | Không, chờ cập nhật routing |
| `SUPPRESSED` | Job hết TTL, trùng hoặc bị loại theo policy | Không |
| `UNKNOWN` | Timeout khiến chưa biết Slack đã nhận message chưa | Không gửi lại trước khi đối soát |
| `DEAD_LETTER` | Hết retry budget hoặc cần điều tra | Không, chỉ replay có chủ đích |

Một job chỉ chuyển sang `ACCEPTED` khi Slack Web API trả `ok: true`. HTTP 200 với `ok: false` không được đánh dấu accepted. Incoming Webhooks có response contract khác; bài diễn tập này sử dụng Web API để tập trung vào `ok` và error code.

## 7. Chặng A — Baseline gửi thành công

**Mục tiêu:** xác minh đường gửi bình thường trước khi inject lỗi.

1. Đặt installation `ACTIVE`, generation `7`, token `ACTIVE`.
2. Đặt route `production-incidents` trỏ tới `C-ALERTS-OLD`.
3. Đưa `N-CRIT-001` vào queue.
4. Cấu hình gateway trả HTTP 200, `ok: true`, channel và message timestamp.
5. Chạy một worker attempt.
6. Kiểm tra delivery record và request history.

**Kết quả mong đợi:**

- Job chuyển `PENDING → IN_FLIGHT → ACCEPTED`.
- `attempt_count` bằng 1.
- Lưu `channel_id` và `message_ts` từ response.
- Không có retry job.
- Metric accepted tăng 1; queue depth giảm 1.
- Log có notification ID, method, HTTP status và `ok=true`, không có token hoặc message text nhạy cảm.

Ghi lại baseline latency, queue wait và delivery duration. Những số liệu này dùng để so sánh khi có sự cố.

## 8. Chặng B — Slack API tạm thời lỗi và backlog tăng

**Mục tiêu:** giữ job bền vững, retry đúng thời điểm và tránh giữ worker trong lúc chờ.

1. Tạo thêm 20 job gồm Critical, Normal và Bulk.
2. Cấu hình gateway trả HTTP 503 cho ba attempt đầu.
3. Sau đó cấu hình trả HTTP 200 với `ok: true`.
4. Tạm dừng worker một khoảng ngắn rồi tiếp tục nhận job để queue tăng.
5. Quan sát queue depth, oldest job age, retry count và worker saturation.

**Câu hỏi thực hành:**

- Ingress có tiếp tục nhận event khi Slack API đang lỗi không?
- Job đã được persist trước khi ingress acknowledge chưa?
- HTTP 503 được phân loại transient hay permanent?
- Worker có sleep trong lúc backoff không?
- Retry có `next_attempt_at`, jitter, max attempts và TTL không?
- Job Critical có được xử lý trước Bulk mà vẫn tôn trọng rate limiter không?

**Kết quả mong đợi:**

- Job không bị mất khi worker tạm dừng.
- HTTP 503 tạo `RETRY_SCHEDULED` với thời gian thử lại.
- Worker không giữ thread bằng `Thread.sleep()` để chờ retry.
- Queue tăng trong thời gian outage và giảm sau khi gateway phục hồi.
- Job hết TTL được `SUPPRESSED` hoặc chuyển trạng thái theo policy; không gửi cảnh báo lỗi thời.
- Retry không vượt retry budget.

Không đặt một con số throughput giả định làm Slack quota thật. Trong simulator, bạn có thể cấu hình tốc độ xử lý để kiểm tra drain; khi triển khai thật, dùng method-specific rate limits và `Retry-After`.

## 9. Chặng C — Bot token bị thu hồi

**Mục tiêu:** dừng đúng token và không tiếp tục gửi bằng credential đã bị vô hiệu hóa.

Trong sandbox, phát event giả lập:

```json
{
  "type": "event_callback",
  "team_id": "T-SANDBOX",
  "api_app_id": "A-SANDBOX",
  "event_id": "Ev-TOKEN-REVOKED-001",
  "event": {
    "type": "tokens_revoked",
    "tokens": {
      "oauth": [],
      "bot": ["U-BOT-SANDBOX"]
    }
  }
}
```

Event `tokens_revoked` chứa user ID trong mảng `oauth` và `bot`, không chứa access token hoặc refresh token. Handler phải tìm đúng token record bằng app/workspace/token type/user ID.

Các bước:

1. Deduplicate event theo `event_id`.
2. Đánh dấu bot token record `REVOKED`.
3. Tăng version/generation của đúng token record để worker đang giữ credential snapshot cũ bị chặn. Chỉ tăng installation generation nếu policy phải dừng mọi delivery của installation; không vô hiệu hóa token khác còn hợp lệ chỉ vì một bot token bị thu hồi.
4. Xóa token khỏi cache và xóa/thu hồi refresh lease tương ứng.
5. Chuyển job chưa gửi của installation sang `BLOCKED_AUTH` hoặc giữ ở trạng thái chờ reauthorization theo mô hình dữ liệu.
6. Không tiếp tục retry `token_revoked` hoặc `invalid_auth` bằng token cũ.
7. Không tự động chuyển sang user token khác để né việc thu hồi bot token.

**Kết quả mong đợi:**

- Chỉ bot token record được chỉ định bị thu hồi.
- Workspace/installation khác không bị ảnh hưởng.
- Worker claim job cũ bị chặn trước khi gửi.
- Không có request mới sử dụng token đã thu hồi.
- Job còn hiệu lực được giữ để xử lý sau khi quyền được khôi phục.
- Log/audit ghi event ID, workspace alias, token type và user ID phù hợp; không ghi token value.

Phân biệt `tokens_revoked` với `app_uninstalled`: event này chỉ cho biết token cụ thể bị thu hồi. Không xóa toàn bộ installation trừ khi nhận được tín hiệu uninstall hoặc policy xác nhận app đã bị gỡ.

## 10. Chặng D — Channel nhận cảnh báo bị archive

**Mục tiêu:** phân biệt lỗi destination với lỗi token và không retry vô hạn.

Giữ token ở trạng thái active trong một nhánh test riêng, nhưng cấu hình gateway trả HTTP 200 và body `ok: false`, `error: is_archived` khi gửi tới `C-ALERTS-OLD`.

1. Gửi một job tới channel cũ.
2. Xác minh API response được parse thành failure dù HTTP status là 200.
3. Chuyển job sang `BLOCKED_DESTINATION`.
4. Đánh dấu route key cần cập nhật; không tự đoán channel mới.
5. Kiểm tra worker không tiếp tục retry cùng channel ID.

**Kết quả mong đợi:**

- Token vẫn `ACTIVE`; không chuyển installation sang `BLOCKED_AUTH`.
- Job không được đánh dấu `ACCEPTED`.
- `is_archived` được phân loại destination/configuration failure.
- Không retry nguyên trạng cùng channel.
- Routing cần được owner/admin xác nhận trước khi chuyển sang channel khác.

Nếu method trả `channel_not_found`, kiểm tra thêm workspace, channel ID và quyền truy cập. Không kết luận channel đã archive chỉ từ một lỗi chung nếu response không xác nhận điều đó.

## 11. Chặng E — Khôi phục quyền và channel routing

**Mục tiêu:** phục hồi installation theo OAuth hợp lệ, cập nhật đích gửi và giữ nguyên lịch sử job.

Trong sandbox, admin hoàn tất OAuth authorization/reinstall theo cấu hình app. Ứng dụng nhận token mới và cập nhật installation store. Sau đó, owner xác nhận channel mới, ví dụ `C-ALERTS-NEW`, và bot đã được thêm vào channel đó.

Quy trình khôi phục:

1. Xác minh OAuth callback và state theo luồng cài đặt của ứng dụng.
2. Lưu token mới cùng refresh token/expiry nếu token rotation được bật.
3. Kiểm tra token mới có scope cần thiết, ví dụ `chat:write`.
4. Cập nhật token record và trạng thái installation thành `ACTIVE`.
5. Tạo installation generation mới (ví dụ `8`) để phân biệt job cũ và installation đã khôi phục.
6. Kiểm tra bot đã tham gia channel mới và channel ID thuộc đúng workspace.
7. Cập nhật route key `production-incidents → C-ALERTS-NEW` theo quy trình phê duyệt.
8. Xóa cache cũ và phát event invalidation cho các replica.
9. Chạy một notification canary có nội dung rõ là test.
10. Chỉ sau khi canary được Slack chấp nhận mới mở consumer drain backlog.

Không ghi token mới vào job cũ. Job chỉ giữ `installation_id` và route key; worker resolve token hiện hành và channel hiện hành tại thời điểm gửi. Nếu cần giữ destination lịch sử, lưu `resolved_channel_id` riêng ở từng attempt để audit.

### Xử lý event đến trễ

Một `tokens_revoked` hoặc `app_uninstalled` cũ có thể đến sau khi app đã được cài lại. Handler phải kiểm tra `event_id`, thời điểm và installation generation để tránh event cũ xóa nhầm token mới. Nếu không thể xác định generation từ payload, giữ tombstone và đưa tình huống mơ hồ vào đối soát; không xóa credential mới chỉ dựa trên `team_id`.

## 12. Chặng F — Phân loại backlog trước khi drain

Không replay toàn bộ queue một cách mù quáng. Trước khi mở worker, chia job thành nhóm:

| Nhóm | Điều kiện | Hành động |
|---|---|---|
| Có thể gửi | Còn TTL, installation active, route đã xác nhận, generation hợp lệ | Đưa vào drain queue |
| Chờ quyền | Token/installation chưa active | Giữ `BLOCKED_AUTH`; chờ OAuth hoàn tất |
| Chờ destination | Channel cũ archive hoặc route chưa xác nhận | Giữ `BLOCKED_DESTINATION`; không tự chuyển đích |
| Hết hạn | `expires_at` đã qua | `SUPPRESSED` hoặc dead-letter theo policy |
| Trùng | Idempotency key đã được accepted | Suppress duplicate và liên kết với delivery cũ |
| Kết quả chưa rõ | Request trước timeout sau khi có thể đã tới Slack | Đối soát trước khi retry |
| Bulk có thể gộp | Nhiều update cùng incident/resource và chỉ trạng thái mới nhất còn hữu ích | Coalesce thành summary theo policy |

### Ví dụ snapshot backlog

| Job | Priority | Trạng thái trước recovery | TTL còn? | Quyết định |
|---|---|---|---|---|
| `N-CRIT-001` | Critical | `BLOCKED_AUTH` | Có | Gửi sau canary |
| `N-NORM-001` | Normal | `RETRY_SCHEDULED` | Có | Gửi sau critical |
| `N-BULK-001` | Bulk | `RETRY_SCHEDULED` | Không | Suppress vì hết hạn |
| `N-CRIT-002` | Critical | `UNKNOWN` | Có | Đối soát trước |
| `N-NORM-002` | Normal | `BLOCKED_DESTINATION` | Có | Gửi sau khi route được xác nhận |
| `N-NORM-003` | Normal | `ACCEPTED` | Có | Không replay |

Đây là dữ liệu minh họa. Trong bài thực hành, tự tính quyết định từ `status`, `expires_at`, `idempotency_key`, installation state và route version; không hard-code quyết định theo ID.

## 13. Drain backlog có kiểm soát

Sau khi token, route và canary đều hợp lệ:

1. Mở một worker nhỏ hoặc một consumer partition trước.
2. Claim job theo priority nhưng vẫn công bằng giữa workspace/channel.
3. Kiểm tra installation status và generation ngay trước khi gửi.
4. Resolve channel từ route key và xác minh route version.
5. Áp rate limiter trước mỗi request.
6. Gửi notification còn TTL và chưa accepted.
7. Lưu `channel_id`, `message_ts`, response code và attempt.
8. Khi gặp HTTP 429, đọc `Retry-After`, block bucket tương ứng và đưa job về delayed queue.
9. Khi gặp `ok:false` permanent, chuyển sang blocked state; không retry nguyên trạng.
10. Tăng concurrency từ từ khi queue age và error rate ổn định.

Không đặt worker concurrency cao chỉ để làm queue về 0 nhanh. Tổng tốc độ phải tuân thủ rate limit theo method/workspace/channel. Nếu backlog lớn, có thể mất thời gian drain; điều đó an toàn hơn việc tạo thêm 429, duplicate hoặc spam channel.

### Công thức theo dõi drain

Nếu arrival rate thấp hơn completion rate, backlog có thể giảm. Tốc độ giảm ròng gần đúng:

\[
\text{drain rate} = \text{completion rate} - \text{new arrival rate}
\]

Ví dụ trong simulator: backlog có 90 job hợp lệ, worker hoàn tất 2 job/giây và job mới đến 0,5 job/giây. Drain rate xấp xỉ 1,5 job/giây; thời gian lý tưởng để xử lý backlog khoảng 60 giây. Thực tế sẽ lâu hơn do rate limit, lỗi, retry và priority. Đây là phép tính cho simulator, không phải quota Slack.

## 14. Xử lý notification có kết quả `UNKNOWN`

Một request có thể timeout sau khi body đã gửi. Slack có thể đã tạo message nhưng response bị mất. Không được tự động tạo message mới chỉ vì client không nhận được response.

Quy trình đối soát:

- Giữ job ở `UNKNOWN` và lưu attempt ID/correlation ID.
- Kiểm tra response/log/request ID nếu có.
- Nếu method và quyền cho phép, tìm message tương ứng trong channel/time window bằng dữ liệu an toàn; không giả định tìm kiếm luôn có thể xác định duy nhất.
- Nếu xác nhận message đã tồn tại, cập nhật `ACCEPTED` và lưu `channel_id`/`ts`.
- Nếu xác nhận chưa có side effect và notification còn TTL, đưa lại `RETRY_SCHEDULED`.
- Nếu không thể xác định, yêu cầu quyết định vận hành hoặc dùng policy chấp nhận rủi ro duplicate cho loại notification đó.

Không tuyên bố delivery exactly-once nếu không có cơ chế idempotency được Slack method hỗ trợ. Idempotency key nội bộ giúp ngăn ứng dụng tạo nhiều job cùng nghiệp vụ, nhưng không tự làm Slack deduplicate mọi request `chat.postMessage`.

## 15. Code khung xử lý kết quả Slack

Ví dụ dưới đây minh họa cách worker phân biệt thành công, lỗi token, lỗi destination và lỗi tạm thời. Các repository và enum là abstraction nội bộ.

```java
public void handleResult(NotificationJob job, SlackSendResult result) {
    if (result.httpStatus() == 429) {
        Duration delay = result.retryAfterSeconds() != null
                && result.retryAfterSeconds() > 0
            ? Duration.ofSeconds(result.retryAfterSeconds())
            : retryPolicy.fallbackDelay(job);
        retryScheduler.schedule(
            job.id(),
            clock.instant().plus(delay));
        deliveryRepository.markRetryScheduled(job.id(), "ratelimited");
        return;
    }

    if (result.httpStatus() >= 500) {
        retryPolicy.scheduleTransient(job, "http_" + result.httpStatus());
        return;
    }

    if (result.httpStatus() == 200 && result.apiOk()) {
        deliveryRepository.markAccepted(
            job.id(), result.channelId(), result.messageTs());
        return;
    }

    String error = result.error() == null ? "unknown_error" : result.error();
    switch (error) {
        case "token_revoked", "invalid_auth", "not_authed" -> {
            installationService.blockCredential(
                job.installationId(), job.tokenType(), job.userId());
            deliveryRepository.markBlockedAuth(job.id(), error);
        }
        case "is_archived", "channel_not_found", "not_in_channel" ->
            deliveryRepository.markBlockedDestination(job.id(), error);
        case "missing_scope" ->
            deliveryRepository.markBlockedPermission(job.id(), error);
        case "invalid_blocks", "invalid_arguments", "msg_too_long" ->
            deliveryRepository.markPermanentFailure(job.id(), error);
        default ->
            deliveryRepository.markUnknownOrDeadLetter(job.id(), error);
    }
}
```

Code là khung logic, cần hoàn thiện response validation, retry budget, TTL, transaction và error classifier theo SDK/HTTP client thực tế. `retryPolicy.fallbackDelay(job)` phải trả về khoảng chờ có giới hạn khi response 429 không có header hợp lệ; trong thực tế ưu tiên `Retry-After` do Slack trả. `blockCredential` nhận token type và user ID để chỉ vô hiệu hóa đúng token record. `not_in_channel` có thể là vấn đề membership thay vì channel archive; nhóm lỗi destination ở đây chỉ nhằm dừng retry tự động và yêu cầu kiểm tra route/membership. Với `token_revoked`, hãy revoke đúng token record được xác định từ response/event, không khóa tất cả workspace nếu token scope hẹp hơn.

## 16. Kiểm thử tự động cho toàn bộ diễn tập

Viết integration test với database test và `ScenarioSlackGateway`. Mỗi test nên kiểm tra cả kết quả API, delivery state, queue state và side effect.

| Test | Setup | Assertion chính |
|---|---|---|
| Baseline success | HTTP 200, `ok:true` | `ACCEPTED`, lưu channel và ts |
| Slack 503 | HTTP 503, sau đó 200 `ok:true` | Retry có lịch; cuối cùng accepted; không mất job |
| HTTP 200 + `ok:false` | `not_in_channel` | Không đánh dấu accepted |
| Token revoked event | `tokens_revoked.bot` có bot user ID | Chỉ token record đúng bị revoked; worker cũ bị chặn |
| Revoked token response | `token_revoked` | Không retry cùng credential |
| Archived channel | HTTP 200, `ok:false`, `is_archived` | `BLOCKED_DESTINATION`, không retry cùng channel |
| Missing scope | `ok:false`, `missing_scope` | Chờ reauthorization, không retry liên tục |
| Rate limit | HTTP 429, `Retry-After: 30` | `next_attempt_at` không sớm hơn 30 giây |
| Expired job | `expires_at` trong quá khứ | Suppress; không gọi SlackGateway |
| Duplicate event | Cùng `event_id` hai lần | Một lần side effect |
| Duplicate notification | Cùng idempotency key | Không tạo hai job độc lập |
| Stale generation | Job generation 7, installation generation 8 | Worker suppress trước khi gửi |
| Unknown outcome | Timeout sau khi gửi | Không retry ngay; chuyển `UNKNOWN` |
| Recovery | Token/route active và canary thành công | Chỉ job hợp lệ được drain |
| Cross-workspace isolation | Workspace B active khi A bị revoked | Job B vẫn gửi được |

### Ví dụ test token bị thu hồi

```java
@Test
void revokedBotTokenBlocksOldInstallationJobs() {
    installationRepository.activate("inst-sandbox-01", 7);
    tokenRepository.markActive("inst-sandbox-01", "BOT");
    queue.enqueue(job("N-CRIT-010", "inst-sandbox-01", 7));

    revocationHandler.handle(tokensRevokedEvent(
        "T-SANDBOX", "U-BOT-SANDBOX"));

    worker.processNext();

    assertEquals(TokenStatus.REVOKED,
        tokenRepository.findBot("inst-sandbox-01").status());
    assertEquals(0, slackGateway.requests().size());
    assertEquals(DeliveryStatus.BLOCKED_AUTH,
        deliveryRepository.find("N-CRIT-010").status());
}
```

Helper `job(...)`, `tokensRevokedEvent(...)` và repository là fixture nội bộ. Test cần xác minh handler đã tăng generation hoặc vô hiệu hóa credential snapshot, không chỉ thay status trong database.

### Ví dụ test channel archive

```java
@Test
void archivedChannelDoesNotCauseInfiniteRetry() {
    gateway.thenReturn(new SlackSendResult(
        200, false, "is_archived", null, null, null));

    worker.process(job("N-NORM-020", "inst-sandbox-01", 8));

    assertEquals(DeliveryStatus.BLOCKED_DESTINATION,
        deliveryRepository.find("N-NORM-020").status());
    assertEquals(1, gateway.requests().size());
    verify(retryScheduler, never()).schedule(any(), any());
}
```

Nếu policy có cơ chế chờ owner sửa routing, job có thể giữ trạng thái blocked thay vì dead-letter. Điều quan trọng là không retry vô hạn cùng channel đã archive.

## 17. Dashboard và tiêu chí hoàn thành

Trong diễn tập, theo dõi tối thiểu các metric:

| Metric | Cần quan sát |
|---|---|
| `slack_queue_depth` | Queue tăng trong outage và giảm sau recovery |
| `slack_queue_oldest_age_seconds` | Job lâu nhất có còn trong TTL không |
| `slack_delivery_total{status}` | Accepted, retry, blocked, suppressed, unknown |
| `slack_api_errors_total{error}` | Phân biệt token, destination, scope, payload và transient |
| `slack_retry_total{reason}` | Retry chỉ cho lỗi có thể phục hồi |
| `slack_token_state` | Token revoked không còn được worker sử dụng |
| `slack_route_state` | Route cũ bị block; route mới đã được xác nhận |
| `slack_worker_active` | Worker không vượt concurrency cấu hình |
| `slack_rate_limit_wait_seconds` | Worker tôn trọng Retry-After/bucket |
| `slack_duplicate_suppressed_total` | Job trùng không tạo message thứ hai |

**Bài tập đạt yêu cầu khi:**

- Không mất job đã được ingress acknowledge.
- Không gửi request bằng token đã bị thu hồi.
- Không retry liên tục `is_archived`, `missing_scope` hoặc `invalid_blocks`.
- Không chuyển notification sang channel khác khi chưa có routing approval.
- Job cũ có generation không hợp lệ bị chặn.
- Job `UNKNOWN` được đối soát trước khi gửi lại.
- Job hết TTL hoặc đã accepted không bị replay.
- Backlog giảm theo tốc độ có kiểm soát và không tạo burst vượt quota.
- Workspace khác không bị ảnh hưởng bởi sự cố của installation sandbox.
- Log không chứa token, refresh token, webhook URL hoặc Signing Secret.

## 18. Báo cáo sau diễn tập

Sau khi hoàn tất, viết một báo cáo ngắn theo mẫu:

```text
Incident: Slack delivery disruption drill
Environment: sandbox
Start / end time:

Impact:
- Jobs created:
- Jobs accepted:
- Jobs retried:
- Jobs blocked by auth:
- Jobs blocked by destination:
- Jobs suppressed/expired:
- Jobs left UNKNOWN:

Timeline:
- Slack transient failure detected:
- Bot token revocation processed:
- Archived channel detected:
- OAuth recovery completed:
- New route approved:
- Backlog drain started/completed:

Root causes:
- Transport/API errors:
- Credential state:
- Destination state:

What worked:
- Durable queue:
- Token fencing:
- Destination validation:
- Retry and rate limiting:

Gaps:
- Missing metrics/tests/runbook:
- Duplicate or unknown deliveries:

Follow-up actions:
- Owner / due date / acceptance criteria:
```

Số liệu phải lấy từ queue/delivery store của bài tập. Không tự ước lượng số job đã gửi dựa trên số request HTTP; chỉ `ok:true` mới được tính là Slack API accepted.

## 19. Câu hỏi tự đánh giá

1. Vì sao HTTP 200 không đủ để kết luận `chat.postMessage` thành công?
2. `tokens_revoked` chứa token string hay user ID? Handler cần dùng trường nào để tìm đúng token record?
3. Vì sao `token_revoked` không nên được retry bằng cùng credential?
4. `is_archived` khác `token_revoked` ở phạm vi và cách phục hồi như thế nào?
5. Tại sao không tự động chuyển mọi notification sang channel khác khi channel cũ bị archive?
6. Vì sao cần kiểm tra installation generation ngay trước khi worker gửi?
7. Job timeout sau khi gửi cần vào `UNKNOWN` trong trường hợp nào?
8. Làm thế nào để tránh replay job đã `ACCEPTED` hoặc hết TTL?
9. Khi backlog lớn, tại sao không nên tăng worker concurrency vô hạn?
10. Những metric nào chứng minh backlog đã drain mà không tạo duplicate hoặc vi phạm rate limit?

## 20. Mở rộng bài tập

Sau khi hoàn thành kịch bản cơ bản, thử các tình huống bổ sung:

- **Event đến trễ:** `tokens_revoked` của generation cũ đến sau khi app đã reinstall. Xác minh handler không xóa token mới.
- **Hai replica cùng xử lý:** hai worker claim cùng một job. Kiểm tra atomic claim và idempotency.
- **429 trong lúc drain:** simulator trả `Retry-After`; bucket của workspace/channel phải chặn các worker khác tương ứng.
- **Channel mapping sai workspace:** route trả channel ID thuộc installation khác; worker phải chặn trước khi gửi.
- **Database unavailable:** worker không ghi được kết quả sau response `ok:true`; xử lý trạng thái uncertain và đối soát.
- **Bulk flood:** nhiều notification cùng incident đến liên tục; coalesce theo policy và giữ critical alert.
- **Shutdown giữa attempt:** pod nhận SIGTERM khi request đang in-flight; job không được mất hoặc retry mù quáng.

Với mỗi tình huống, ghi rõ trạng thái trước/sau, số lần gọi SlackGateway, side effect được phép và bằng chứng từ log/metric.

## 21. Tài liệu tham khảo

- [Slack: `tokens_revoked` event](https://docs.slack.dev/reference/events/tokens_revoked/)
- [Slack: `app_uninstalled` event](https://docs.slack.dev/reference/events/app_uninstalled/)
- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: Web API errors](https://docs.slack.dev/reference/methods/)
- [Slack: Rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack: Events API](https://docs.slack.dev/apis/events-api/)
- [Slack Java SDK: Web API](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api/)
- [Spring Boot: Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html)

## 22. Nguyên tắc cần ghi nhớ

Trong diễn tập này, lỗi tạm thời như HTTP 503 được retry có giới hạn; token bị thu hồi chuyển sang `BLOCKED_AUTH`; channel archive chuyển sang `BLOCKED_DESTINATION`; timeout sau khi request có thể đã tới Slack chuyển sang `UNKNOWN`. Các trạng thái này cần hành động khôi phục khác nhau. Không retry lỗi permanent, không gửi bằng token cũ và không tự đổi channel khi chưa xác nhận routing.

Sau khi OAuth được khôi phục và channel mới được phê duyệt, hãy canary trước rồi phân loại backlog theo TTL, priority, idempotency và generation. Chỉ drain job còn hợp lệ, tôn trọng rate limit và lưu response `ok:true` cùng `channel`/`ts`. Kết thúc bằng dashboard và báo cáo diễn tập có số liệu thực tế. Cách làm này giúp hệ thống Java/Spring chịu được sự cố Slack mà vẫn bảo toàn notification, tránh duplicate và khôi phục có kiểm soát.
