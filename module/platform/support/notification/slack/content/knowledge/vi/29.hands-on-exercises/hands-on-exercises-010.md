# Hoàn thiện kiểm thử, metrics và quy trình vận hành cho kênh Slack

## Mục tiêu bài thực hành

Bài thực hành này ghép các thành phần của một Slack notification service thành một luồng có thể triển khai và vận hành. Bạn sẽ xây dựng một đường đi hoàn chỉnh từ sự kiện hỗ trợ đến message trong Slack, sau đó chứng minh hệ thống hoạt động đúng bằng kiểm thử tự động, metrics và runbook.

Tình huống xuyên suốt: hệ thống Support nhận event khi ticket được tạo, đổi mức độ ưu tiên hoặc được nhận xử lý. Ứng dụng Java/Spring cần định tuyến event tới đúng Slack workspace và channel, tạo message Block Kit dễ đọc, gửi qua Slack Web API, lưu bằng chứng response và xử lý rate limit hoặc lỗi delivery. Khi có sự cố, người vận hành phải biết message nào đã được Slack chấp nhận, backlog đang tăng ở đâu và cách phục hồi mà không tạo duplicate hoặc alert storm.

Sau bài thực hành, bạn có thể:

- Thiết kế luồng notification có idempotency từ event tới Slack.
- Tách business logic, routing, message formatting, Slack gateway và delivery persistence.
- Kiểm tra request/response bằng WireMock hoặc MockWebServer mà không gửi message thật.
- Mô phỏng HTTP 429, Retry-After, 5xx, timeout và kết quả UNKNOWN.
- Đo accepted throughput, attempt rate, queue age, lỗi và retry amplification.
- Xây dashboard và cảnh báo vận hành có cardinality hợp lý.
- Viết runbook xử lý lỗi xác thực, channel, rate limit, queue backlog và Redis limiter.
- Triển khai theo từng bước và rollback có kiểm soát.

## Bối cảnh và yêu cầu nghiệp vụ

Một nhóm Support vận hành nhiều workspace Slack. Event từ hệ thống ticket có các loại:

| Event | Priority | Hành vi Slack |
|---|---|---|
| Ticket mới mức Critical | P0 | Gửi ngay tới channel on-call đã cấu hình |
| Ticket mới mức High | P1 | Gửi tới channel nhóm phụ trách |
| Ticket được nhận xử lý | P2 | Cập nhật message hiện tại nếu có evidence phù hợp, hoặc gửi reply theo policy |
| Ticket đổi trạng thái liên tục | P2 | Coalesce trạng thái chưa gửi thành snapshot mới nhất |
| Báo cáo hoạt động định kỳ | P3 | Gộp thành digest theo lịch |

Các yêu cầu bắt buộc:

1. Không gửi một event hai lần chỉ vì broker redeliver hoặc worker restart.
2. Không dùng channel name làm định danh; routing phải dựa trên workspace ID và channel ID đã cấu hình.
3. Chỉ dùng installation còn hoạt động, có đúng scope và bot membership.
4. Web API adapter phải trả kết quả có cấu trúc, gồm Slack ok/error, channel và message timestamp khi có.
5. HTTP 429 phải tôn trọng Retry-After và cập nhật cooldown dùng chung.
6. Chỉ một tầng sở hữu retry cho logical delivery.
7. Timeout sau khi request có thể đã tới Slack phải được xử lý như kết quả chưa rõ, không retry mù quáng.
8. Message và credential không được ghi nguyên vẹn vào log.
9. Test tự động không được gọi Slack production.
10. Người vận hành có thể tạm dừng dispatcher, kiểm tra backlog và drain lại có kiểm soát.

Các con số rate, timeout, retry budget và SLO trong bài là ví dụ cấu hình nội bộ. Khi triển khai, xác minh quota Slack hiện hành theo app, workspace, method và transport; luôn ưu tiên response Retry-After thực tế.

## Kiến trúc đích

~~~mermaid
flowchart TD
    A[Ticket service] --> B[Domain event]
    B --> C[Inbox / event consumer]
    C --> D[Idempotency và delivery creation]
    D --> E[Routing resolver]
    E --> F[Installation và destination]
    D --> G[Delivery queue]
    G --> H[Priority scheduler]
    H --> I[Workspace / method limiter]
    I --> J[Channel pacing limiter]
    J --> K[Slack gateway]
    K --> L[Slack Web API]
    L --> M[Response mapper]
    M --> N[Delivery evidence và attempt]
    N --> O[Metrics, logs, traces]
    H --> P[Retry / DLQ / recovery]
    P --> G
~~~

Trách nhiệm từng thành phần:

| Thành phần | Trách nhiệm |
|---|---|
| Event consumer | Xác thực nguồn event, parse schema và ghi nhận event ID |
| Delivery creator | Tạo logical delivery với idempotency key |
| Routing resolver | Chọn installation và destination theo workspace, event, priority |
| Message factory | Tạo text fallback và Block Kit payload |
| Delivery scheduler | Claim delivery, chọn retry time và retry budget |
| Distributed limiter | Cấp permit chung giữa các replica |
| Slack gateway | Gọi đúng Web API method và chuẩn hóa response |
| Evidence repository | Lưu attempt, channel, ts, file ID và trạng thái |
| Observability | Xuất metrics, structured logs, traces và dashboard |
| Operations controls | Pause, recovery mode, DLQ replay và runbook |

Không để controller hoặc business service tự gọi Slack HTTP trực tiếp. Mọi đường gửi cần đi qua gateway và scheduler để policy được áp dụng nhất quán.

## Hợp đồng event và định tuyến

### Event đầu vào

Ví dụ event JSON do hệ thống ticket phát ra:

~~~json
{
  "event_id": "evt-2026-004821-created",
  "event_type": "ticket.created",
  "occurred_at": "2026-12-13T09:15:00Z",
  "tenant_id": "support-vn",
  "workspace_id": "T_SUPPORT",
  "ticket": {
    "id": "SUP-4821",
    "title": "Không thể đăng nhập cổng hỗ trợ",
    "priority": "CRITICAL",
    "status": "OPEN",
    "service": "customer-portal",
    "owner_team": "support-platform",
    "url": "https://support.example.com/tickets/SUP-4821"
  }
}
~~~

Đây là payload minh họa. Trong hệ thống thật, event producer cần có schema version, chữ ký hoặc cơ chế xác thực service-to-service, correlation ID và quy tắc retry riêng. Không nhận workspace ID hoặc destination tùy ý từ một client công khai rồi gửi vào Slack mà không kiểm tra tenant.

### Routing configuration

Cấu hình destination theo tenant, workspace, team và priority:

~~~yaml
slack:
  routing:
    support-vn:
      workspace-id: T_SUPPORT
      channels:
        critical: C_ONCALL_CRITICAL
        support-platform: C_SUPPORT_PLATFORM
        default: C_SUPPORT_GENERAL
~~~

Không lưu bot token hoặc webhook URL trong file cấu hình source control. Installation store giữ app/workspace/enterprise context và secret reference. Resolver lấy credential từ secret manager sau khi xác minh installation còn ACTIVE và có scope phù hợp.

### Quy tắc resolver

Resolver nên kiểm tra:

1. Tenant của event có được phép dùng integration này không.
2. Workspace ID có khớp installation được cấu hình không.
3. Priority hoặc owner team ánh xạ tới destination nào.
4. Channel ID có thuộc workspace đích không.
5. Bot có membership và quyền gửi message không.
6. Installation còn ACTIVE và credential reference truy cập được không.

Nếu không tìm thấy route hợp lệ, đánh dấu lỗi cấu hình hoặc đưa vào DLQ theo policy. Không tự fallback sang một workspace khác.

## Thiết kế delivery và idempotency

### Logical delivery khác HTTP attempt

Một event có thể tạo một hoặc nhiều logical delivery nếu fan-out tới nhiều channel. Mỗi logical delivery có thể có nhiều HTTP attempt do retry.

Ví dụ:

~~~text
event_id = evt-2026-004821-created
destination_key = support-vn:critical
notification_type = ticket-created
idempotency_key = event_id + destination_key + notification_type
~~~

Unique constraint trên idempotency key ngăn broker redelivery tạo thêm logical delivery. Attempt record riêng ghi từng lần HTTP call.

Không dùng message text làm idempotency key vì text có thể thay đổi, bị bản địa hóa hoặc trùng giữa các ticket.

### State machine

| State | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| PENDING | Đã tạo, chưa gửi | Scheduler claim |
| IN_FLIGHT | Worker đang xử lý với lease | Chờ kết quả |
| RETRY_WAIT | Đang chờ retry time | Chỉ chạy khi tới hạn |
| ACCEPTED | Slack đã xác nhận thành công | Không gửi lại |
| UNKNOWN | Không biết Slack đã tạo message chưa | Reconciliation |
| FAILED_PERMANENT | Lỗi cần sửa cấu hình hoặc payload | DLQ/điều tra |
| EXPIRED | Notification quá thời hạn hữu ích | Không tự gửi |
| SUPERSEDED | Đã có snapshot mới thay thế | Giữ liên kết audit |

Không chuyển mọi IN_FLIGHT quá lease thành PENDING. Nếu worker chết sau khi Slack nhận request, delivery có thể đã tạo message. Chuyển sang UNKNOWN để đối soát.

### Schema tối thiểu

~~~sql
CREATE TABLE slack_delivery (
    id                 UUID PRIMARY KEY,
    event_id           VARCHAR(128) NOT NULL,
    tenant_id          VARCHAR(128) NOT NULL,
    workspace_id       VARCHAR(64) NOT NULL,
    destination_key    VARCHAR(128) NOT NULL,
    channel_id         VARCHAR(64) NOT NULL,
    notification_type  VARCHAR(64) NOT NULL,
    priority           VARCHAR(16) NOT NULL,
    status             VARCHAR(32) NOT NULL,
    idempotency_key    VARCHAR(256) NOT NULL UNIQUE,
    created_at         TIMESTAMP NOT NULL,
    expires_at         TIMESTAMP,
    next_attempt_at    TIMESTAMP,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    lease_until        TIMESTAMP,
    last_error_code    VARCHAR(128)
);

CREATE TABLE slack_delivery_attempt (
    id                  UUID PRIMARY KEY,
    delivery_id         UUID NOT NULL,
    attempt_number      INTEGER NOT NULL,
    started_at          TIMESTAMP NOT NULL,
    completed_at        TIMESTAMP,
    http_status         INTEGER,
    slack_ok            BOOLEAN,
    slack_error         VARCHAR(128),
    retry_after_seconds INTEGER,
    latency_ms          BIGINT,
    result_status       VARCHAR(32) NOT NULL,
    UNIQUE (delivery_id, attempt_number)
);

CREATE TABLE slack_message_evidence (
    id             UUID PRIMARY KEY,
    delivery_id    UUID NOT NULL,
    workspace_id   VARCHAR(64) NOT NULL,
    channel_id     VARCHAR(64),
    message_ts     VARCHAR(32),
    thread_ts      VARCHAR(32),
    file_id        VARCHAR(64),
    resource_type  VARCHAR(32) NOT NULL,
    created_at     TIMESTAMP NOT NULL
);
~~~

Schema minh họa; thêm foreign key, index, partitioning và kiểu timestamp phù hợp database dự án. Slack message ts phải lưu dạng chuỗi để giữ nguyên phần thập phân. Không lưu bot token, webhook URL, response_url hoặc upload URL trong các bảng này.

## Tạo Block Kit message

Message cần có text fallback và blocks. Nội dung phải ngắn gọn, dễ quét và có đường dẫn tới ticket trong hệ thống nguồn.

Ví dụ payload:

~~~json
{
  "channel": "C_ONCALL_CRITICAL",
  "text": "[CRITICAL] SUP-4821 - Không thể đăng nhập cổng hỗ trợ",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "Critical support ticket"
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "mrkdwn",
          "text": "*Ticket*\nSUP-4821"
        },
        {
          "type": "mrkdwn",
          "text": "*Service*\ncustomer-portal"
        },
        {
          "type": "mrkdwn",
          "text": "*Priority*\nCRITICAL"
        },
        {
          "type": "mrkdwn",
          "text": "*Status*\nOPEN"
        }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Không thể đăng nhập cổng hỗ trợ"
      }
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "action_id": "ticket_open",
          "text": {
            "type": "plain_text",
            "text": "Mở ticket"
          },
          "url": "https://support.example.com/tickets/SUP-4821",
          "value": "SUP-4821"
        }
      ]
    }
  ]
}
~~~

Ví dụ chỉ minh họa Block Kit structure; hãy kiểm tra schema và giới hạn block/element của Slack hiện hành. Escape text do người dùng nhập, không ghép input thô vào mrkdwn nếu có thể chứa markup hoặc mention không mong muốn. Text fallback phải mang đủ ngữ nghĩa khi client không hiển thị blocks.

Nếu cần action button thay vì link button, dùng action_id và value phù hợp, cấu hình Interactivity Request URL, xác minh chữ ký và kiểm tra quyền actor ở backend. Không coi value của button là dữ liệu có thẩm quyền.

### Formatter trong Java

~~~java
public record TicketNotification(
    String ticketId,
    String title,
    String priority,
    String status,
    String service,
    URI ticketUri
) {}

public interface SlackMessageFactory {
    SlackMessage create(TicketNotification ticket, String channelId);
}
~~~

Tách formatter khỏi gateway để có thể unit test Block Kit mà không dựng HTTP server. Test formatter kiểm tra text fallback, channel, block types, action_id và escape behavior.

## Slack gateway và xử lý response

Gateway chỉ thực hiện một HTTP attempt cho mỗi lần gọi. Retry do delivery scheduler sở hữu.

Kết quả thành công của chat.postMessage cần lưu channel và ts từ response. HTTP 200 không đồng nghĩa thành công; Slack có thể trả ok=false trong JSON.

~~~java
public record SlackSendResult(
    boolean ok,
    String channelId,
    String messageTs,
    String errorCode,
    Integer retryAfterSeconds
) {}

public interface SlackGateway {
    SlackSendResult postMessage(SlackMessage message);
}
~~~

Quy tắc phân loại:

| Response | Delivery action |
|---|---|
| HTTP 200, ok=true, có channel và ts | Lưu evidence, ACCEPTED |
| HTTP 200, ok=false, not_in_channel | Lỗi membership/cấu hình; không retry liên tục |
| HTTP 200, ok=false, invalid_blocks | Sửa payload; không retry payload cũ |
| HTTP 429 | Lưu Retry-After và defer theo shared cooldown |
| HTTP 5xx | Retry có giới hạn; đánh giá side effect |
| Timeout/connection reset | UNKNOWN nếu Slack có thể đã nhận request |
| Token revoked/invalid_auth | Dừng installation và yêu cầu reauthorization |

Không ghi raw response nếu nó có thể chứa dữ liệu nhạy cảm. Ghi error code, status, method, workspace context và delivery ID.

## Retry và distributed rate limiter

### Một retry owner

Trong bài thực hành, delivery scheduler là retry owner. HTTP client và Slack SDK adapter không được tạo retry loop trùng lặp. Mỗi scheduler attempt tương ứng một HTTP attempt có thể đếm được.

### Hai bucket limiter

Cần điều tiết cả:

- Workspace/method bucket theo quota của Slack Web API.
- Channel posting bucket để kiểm soát nhịp message vào từng channel.

Tất cả replica và service dùng cùng installation cần chia sẻ limiter state. In-memory token bucket riêng trong mỗi pod không đủ.

### Xử lý 429

Khi nhận HTTP 429:

1. Parse Retry-After từ header HTTP.
2. Tính cooldown deadline.
3. Cập nhật shared bucket theo phép max để deadline mới không bị ghi đè bởi deadline sớm hơn.
4. Defer delivery bằng next_attempt_at.
5. Không giữ worker thread ngủ.
6. Không retry trước Retry-After.
7. Thêm jitter dương sau deadline nếu cần phân tán burst.

Không áp dụng cooldown workspace cho HTTP 200/ok=false do payload hoặc membership.

### Timeout và UNKNOWN

Nếu timeout xảy ra sau khi request có thể đã tới Slack, không biết message đã được tạo hay chưa. Đánh dấu UNKNOWN và reconciliation theo evidence/correlation policy. Không tuyên bố exactly-once chỉ dựa trên unique constraint của database.

## Kế hoạch kiểm thử hoàn chỉnh

### Unit tests

| Thành phần | Test cần có |
|---|---|
| Event parser | Schema hợp lệ, thiếu field bắt buộc, schema version không hỗ trợ |
| Idempotency | Cùng event/destination chỉ tạo một delivery |
| Routing resolver | Workspace, priority, team mapping và fallback policy |
| Message factory | Text fallback, Block Kit structure, escape input |
| Retry policy | Retryable/permanent/unknown và retry budget |
| State machine | Chuyển trạng thái hợp lệ, không replay ACCEPTED |
| Metrics mapper | Tăng đúng counter và histogram |

### HTTP contract tests bằng WireMock hoặc MockWebServer

Test server giả lập cần xác minh:

- POST tới đúng method/path.
- Authorization header được gắn từ test credential.
- JSON body có channel, text và blocks mong đợi.
- HTTP 200 với ok=true ánh xạ channel/ts.
- HTTP 200 với ok=false không bị đánh dấu thành công.
- HTTP 429 đọc đúng Retry-After.
- HTTP 5xx, malformed JSON và body rỗng được phân loại.
- Timeout không bị retry tự động ở tầng HTTP.
- Incoming Webhook có contract riêng nếu hệ thống hỗ trợ transport đó.
- Không có request nào đi ra Internet trong automated test.

Ví dụ WireMock rút gọn:

~~~java
slackServer.stubFor(post(urlEqualTo("/api/chat.postMessage"))
    .withHeader("Authorization", equalTo("Bearer test-bot-credential"))
    .withRequestBody(matchingJsonPath("$.channel", equalTo("C_TEST")))
    .willReturn(okJson("""
        {
          "ok": true,
          "channel": "C_TEST",
          "ts": "1734000000.000100"
        }
        """)));
~~~

Credential trên là giá trị giả. Test cần verify số request thực tế và kiểm tra không có retry nội bộ.

### Integration tests

Dùng Spring Boot test context và database test để kiểm tra:

1. Event consumer nhận event.
2. Delivery được lưu với idempotency key.
3. Routing resolver chọn đúng channel.
4. Formatter tạo payload.
5. Gateway gọi mock HTTP server.
6. Evidence channel/ts được lưu.
7. Delivery chuyển ACCEPTED.
8. Broker redelivery không tạo thêm logical delivery.

Dùng Redis test instance/container dùng chung giữa hai limiter client để chứng minh cooldown và permit được chia sẻ. Fake in-memory không chứng minh atomicity của Redis script.

### Failure tests

| Kịch bản | Kết quả mong đợi |
|---|---|
| Broker redeliver event | Không tạo delivery trùng |
| Hai worker claim cùng delivery | Chỉ một worker sở hữu lease |
| Slack trả 429 | Shared cooldown được cập nhật |
| Pod B chưa nhận 429 nhưng Pod A đã nhận | Pod B vẫn bị shared cooldown chặn |
| Redis restart hoặc unavailable | Hành vi fail-mode đúng policy |
| Timeout sau khi mock server nhận request | Delivery UNKNOWN |
| Database lỗi sau Slack accepted | Evidence persistence failure; không gửi lại mù quáng |
| Token revoked | Installation chuyển trạng thái cần reauthorization |
| Bot không ở channel | Permanent/configuration error |
| Backlog sau downtime | Recovery slow start, không tạo burst |
| Message đã superseded | Không gửi snapshot cũ |
| Delivery hết hạn | EXPIRED và lưu lý do |

## Metrics và dashboard

### Metric tối thiểu

| Metric | Type | Ý nghĩa |
|---|---|---|
| slack_delivery_created_total | Counter | Logical delivery được tạo |
| slack_delivery_accepted_total | Counter | Slack xác nhận delivery |
| slack_http_attempt_total | Counter | Tổng HTTP attempt, gồm retry |
| slack_delivery_failed_total | Counter | Delivery lỗi theo nhóm |
| slack_rate_limited_total | Counter | Số HTTP 429 |
| slack_delivery_unknown_total | Gauge/Counter | Delivery có kết quả chưa rõ |
| slack_queue_depth | Gauge | Số delivery đang chờ |
| slack_queue_oldest_age_seconds | Gauge | Tuổi delivery cũ nhất |
| slack_delivery_latency_seconds | Histogram | Từ event tới Slack accepted |
| slack_http_latency_seconds | Histogram | Thời gian một HTTP attempt |
| slack_retry_total | Counter | Số lần retry |
| slack_limiter_wait_seconds | Histogram | Thời gian chờ permit |
| slack_evidence_persist_failure_total | Counter | Slack accepted nhưng DB không lưu evidence |

### Cardinality

Không đưa delivery ID, event ID, message ts hoặc channel ID có thể tăng không giới hạn vào metric labels. Dùng labels hữu hạn như:

- transport: WEB_API hoặc INCOMING_WEBHOOK.
- method: chat.postMessage, files.completeUploadExternal.
- priority: P0, P1, P2, P3.
- result: accepted, rate_limited, permanent_error, unknown.
- environment: dev, staging, production.

Workspace/channel chi tiết nên nằm trong structured logs hoặc traces có kiểm soát, không thành metric label mặc định.

### Dashboard panels

Dashboard nên có:

1. Accepted messages per minute.
2. HTTP attempts per minute và tỷ lệ attempts/delivery.
3. HTTP 429 và Retry-After distribution.
4. Queue depth và oldest age.
5. Delivery latency p50/p95/p99.
6. UNKNOWN và evidence persistence failures.
7. Retry count theo nguyên nhân.
8. Limiter wait time và permit denied.
9. DLQ depth và delivery expired/superseded.
10. Breakdown theo transport, method và priority.

Accepted throughput thấp trong khi attempt throughput tăng là dấu hiệu retry amplification hoặc lỗi phía Slack. Queue depth tăng cùng oldest age tăng cho biết hệ thống không drain được đầu vào.

## SLO và alert policy

Đặt SLO theo nhu cầu vận hành, không dùng quota Slack làm SLO. Ví dụ ban đầu để nhóm điều chỉnh:

| SLI | Mục tiêu minh họa | Alert |
|---|---|---|
| Critical delivery latency | 95% được Slack accept trong 30 giây | p95 vượt ngưỡng liên tục |
| Normal delivery latency | 95% trong 5 phút | Queue oldest age tăng |
| Delivery acceptance ratio | 99% trong cửa sổ vận hành, loại lỗi permanent đã phân loại riêng | Tỷ lệ giảm đột ngột |
| 429 ratio | Duy trì thấp và không kéo dài | 429 tăng liên tục hoặc cooldown không giảm |
| UNKNOWN backlog | Không tồn đọng quá thời hạn reconciliation | UNKNOWN age vượt ngưỡng |
| DLQ | Có người sở hữu và được xử lý | DLQ depth tăng không có ticket điều tra |

Các ngưỡng trên chỉ là ví dụ. Hiệu chỉnh theo business hours, priority, volume và quota Slack thực tế. Alert nên có severity, owner, runbook link và thông tin workspace/method đã làm sạch.

Tránh alert theo từng HTTP 429 riêng lẻ. Một burst ngắn có thể được limiter xử lý bình thường; alert nên dựa trên tỷ lệ, thời gian kéo dài và tác động tới queue/SLO.

## Structured logs và trace

Một log event hữu ích:

~~~json
{
  "event": "slack.delivery.accepted",
  "delivery_id": "dly-test-4821",
  "event_id": "evt-test-4821",
  "workspace_id": "T_SUPPORT",
  "destination_key": "support-vn:critical",
  "channel_id": "C_ONCALL_CRITICAL",
  "method": "chat.postMessage",
  "attempt": 1,
  "http_status": 200,
  "slack_ok": true,
  "message_ts": "1734000000.000100",
  "latency_ms": 184
}
~~~

Không log message body, bot token, Authorization header, webhook URL, response_url, upload URL hoặc signed URL. Redact query string trong proxy/access logs và error tracker.

Trace có thể liên kết event consumer, delivery creation, scheduler, limiter, Slack gateway và evidence persistence qua correlation ID. Không đưa credential hoặc raw payload nhạy cảm vào span attributes.

## Runbook vận hành

### Runbook A: HTTP 429 tăng liên tục

1. Xác định workspace, method, transport và bucket bị giới hạn.
2. Kiểm tra Retry-After có được đọc và tuân thủ không.
3. So sánh logical delivery với HTTP attempt để phát hiện retry amplification.
4. Xác minh chỉ có một retry owner.
5. Kiểm tra mọi replica dùng cùng Redis limiter key và cooldown.
6. Giảm concurrency nếu cần; không tăng worker để xử lý một bottleneck quota.
7. Drain backlog theo slow start và theo dõi accepted throughput.

### Runbook B: Token invalid hoặc revoked

1. Xác định installation và workspace bị ảnh hưởng.
2. Dừng retry cho installation đó.
3. Xác minh token reference/secret manager và trạng thái installation.
4. Yêu cầu admin reauthorize hoặc cài lại app theo quy trình.
5. Cập nhật secret reference sau OAuth thành công.
6. Chỉ replay delivery còn hiệu lực và chưa ACCEPTED.
7. Không đưa token vào ticket hoặc log điều tra.

### Runbook C: not_in_channel hoặc channel_not_found

1. Kiểm tra workspace ID và channel ID từ routing config.
2. Xác minh bot đã được mời vào channel và có quyền cần thiết.
3. Kiểm tra channel đã archive, đổi hoặc bị xóa không.
4. Sửa destination mapping qua quy trình cấu hình có audit.
5. Gửi một smoke test staging hoặc một delivery thử nghiệm được kiểm soát.
6. Replay delivery đủ điều kiện; không tự fallback sang channel khác.

### Runbook D: Queue backlog tăng

1. Kiểm tra queue depth và oldest age theo priority/workspace.
2. So sánh arrival rate, accepted throughput và retry attempts.
3. Kiểm tra 429, Redis limiter, DB và broker.
4. Coalesce notification trạng thái; giữ event audit độc lập.
5. Đối soát UNKNOWN trước retry.
6. Bật recovery mode với batch nhỏ và slow start.
7. Chỉ tăng tốc khi 429, latency và queue age ổn định.

### Runbook E: Slack accepted nhưng database không lưu evidence

1. Đánh dấu delivery UNKNOWN hoặc evidence persistence failure.
2. Không gửi lại ngay.
3. Tìm message/file theo correlation metadata và quyền API phù hợp.
4. Nếu xác định được resource, lưu channel/ts hoặc file ID và chuyển ACCEPTED.
5. Nếu không thể xác định, áp dụng at-most-once/at-least-once policy đã được nghiệp vụ phê duyệt.
6. Ghi nhận sự cố persistence và sửa nguyên nhân database.

## Deployment và rollback

### Chuẩn bị trước deploy

- Kiểm tra OAuth installation, workspace mapping, bot membership và scopes.
- Đưa Signing Secret và bot token vào secret manager.
- Xác nhận endpoint và network egress.
- Chạy unit, HTTP contract, integration và Redis limiter tests.
- Kiểm tra migration database và index idempotency.
- Kiểm tra dashboard, alert và runbook links.
- Xác nhận test profile không thể gọi Slack production.

### Rollout theo giai đoạn

1. Deploy schema và migration tương thích ngược.
2. Deploy code ở chế độ dispatcher PAUSED.
3. Kiểm tra health, Redis, database, secrets và installation resolver.
4. Gửi một smoke test được kiểm soát tới staging channel.
5. Bật một replica hoặc một nhóm destination nhỏ.
6. Quan sát accepted rate, 429, latency, queue age và duplicate.
7. Mở rộng dần destination/worker theo limiter.
8. Chuyển dispatcher sang NORMAL khi SLO đạt.

### Rollback

Nếu 429 tăng, duplicate xuất hiện hoặc evidence không được lưu:

- Pause dispatcher để chặn request mới.
- Giữ nguyên delivery và attempt history.
- Không xóa queue hoặc reset retry count hàng loạt.
- Rollback code nếu cần nhưng giữ schema tương thích.
- Reconcile UNKNOWN trước khi mở lại.
- Bật lại slow start sau khi nguyên nhân được xử lý.

Rollback không đồng nghĩa xóa message đã được Slack chấp nhận. Nếu cần xóa hoặc cập nhật message, phải dùng channel/ts evidence và policy riêng.

## Bài tập cần hoàn thành

Thực hiện theo thứ tự sau trong project thực hành:

1. **Event intake:** định nghĩa event DTO có event ID, tenant, workspace, ticket và schema version.
2. **Idempotency:** tạo delivery record với unique key theo event, destination và notification type.
3. **Routing:** triển khai resolver chọn installation và channel ID từ cấu hình.
4. **Formatting:** tạo text fallback và Block Kit message cho ticket Critical.
5. **Gateway:** triển khai Slack gateway một HTTP attempt, ánh xạ ok/error/channel/ts.
6. **Persistence:** lưu attempt và message evidence trong database.
7. **Rate limit:** triển khai workspace/method limiter cùng channel pacing; shared state dùng Redis.
8. **Retry:** để scheduler làm retry owner, tôn trọng Retry-After và xử lý UNKNOWN.
9. **Testing:** viết unit, WireMock/MockWebServer contract và Redis multi-client integration tests.
10. **Observability:** xuất metrics, structured logs và trace correlation.
11. **Operations:** tạo dashboard, alert policy và runbook cho 429, token, channel, backlog và UNKNOWN.
12. **Recovery drill:** mô phỏng downtime, tạo backlog, phân loại, coalesce và drain bằng slow start.
13. **Deployment drill:** deploy staging, kiểm tra smoke test và thực hành pause/rollback.

## Tiêu chí nghiệm thu

Bài thực hành chỉ được xem là hoàn tất khi chứng minh được tất cả điều kiện sau:

- [ ] Một event redelivery không tạo logical delivery trùng.
- [ ] Một event có thể định tuyến tới đúng workspace và channel.
- [ ] Message có text fallback và Block Kit hợp lệ.
- [ ] Gateway kiểm tra Slack ok flag, không chỉ HTTP status.
- [ ] Response thành công lưu đúng channel và ts dưới dạng chuỗi.
- [ ] Một logical delivery chỉ có một retry owner.
- [ ] HTTP 429 cập nhật shared cooldown và không retry trước Retry-After.
- [ ] Hai limiter client dùng chung Redis không cấp vượt permit.
- [ ] Timeout mơ hồ chuyển UNKNOWN và reconciliation chạy trước retry.
- [ ] Automated tests không gọi Slack thật và không chứa credential thật.
- [ ] Metrics phân biệt logical delivery, HTTP attempt và accepted result.
- [ ] Dashboard thể hiện queue age, 429, latency, retry và UNKNOWN.
- [ ] Log/trace không làm lộ token, webhook URL hoặc capability URL.
- [ ] Runbook có bước kiểm tra, hành động, tiêu chí phục hồi và rollback.
- [ ] Recovery drill không tạo burst hoặc duplicate ngoài policy.
- [ ] Staging smoke test xác nhận app installation, scope và membership.

## Bằng chứng cần nộp

Tập hợp các bằng chứng sau để reviewer có thể kiểm tra kết quả:

| Artifact | Nội dung |
|---|---|
| Architecture diagram | Event, queue, resolver, limiter, gateway và evidence |
| Configuration | Destination mapping, secret references và rate policy không chứa secret |
| Database migration | Delivery, attempt, evidence và idempotency constraints |
| Source code | Event consumer, routing, formatter, gateway, scheduler và limiter |
| Test report | Unit, HTTP contract, Spring integration và Redis multi-client |
| Dashboard screenshot/export | Accepted rate, attempts, 429, queue age, latency và UNKNOWN |
| Runbook | 429, token revoked, channel error, backlog và persistence failure |
| Recovery drill report | Backlog trước/sau, số replay/coalesced/expired và thời gian drain |
| Deployment record | Staging smoke test, rollout decision và rollback procedure |

Không đưa token, Signing Secret, webhook URL hoặc signed URL vào artifact nộp. Dùng workspace/channel ID thử nghiệm và dữ liệu ticket giả.

## Tự đánh giá sau bài thực hành

Trả lời các câu hỏi sau bằng dữ liệu từ bài thực hành:

1. Tỷ lệ HTTP attempts trên logical deliveries là bao nhiêu? Khi nhận 429, tỷ lệ này thay đổi thế nào?
2. Làm sao chứng minh hai pod cùng nhìn thấy một cooldown deadline?
3. Khi Slack trả HTTP 200 nhưng ok=false, delivery chuyển sang trạng thái nào?
4. Khi timeout xảy ra sau khi request tới mock server, vì sao không thể tự động gửi lại ngay?
5. Dashboard nào giúp phân biệt Slack quota bottleneck với database hoặc worker bottleneck?
6. Nếu Redis limiter không khả dụng, hệ thống fail-open hay fail-closed theo policy nào?
7. Khi backlog có cả event audit và trạng thái cũ đã bị thay thế, policy recovery xử lý ra sao?
8. Bằng chứng nào cho biết Slack đã chấp nhận message? Bằng chứng nào cho biết người dùng đã đọc hoặc xử lý ticket?

Một câu trả lời tốt phải viện dẫn test result, metric, log hoặc evidence record; không chỉ mô tả kỳ vọng.

## Kết luận

Bài thực hành hoàn chỉnh một Slack notification channel bằng cách nối event intake, idempotent delivery, routing, Block Kit, gateway, evidence persistence, rate limiting, retry và recovery thành một quy trình có thể kiểm chứng. Unit/contract/integration tests chứng minh request và failure handling; metrics và dashboard cho thấy accepted throughput, retry, 429, queue age và UNKNOWN; runbook hướng dẫn operator xử lý lỗi và phục hồi. Chỉ bật production traffic sau khi nghiệm thu được các điều kiện về credential, destination, limiter dùng chung, không duplicate, observability và rollback.
