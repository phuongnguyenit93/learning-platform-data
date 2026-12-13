# Xử lý payload lỗi, điều kiện phát lại và lưu lịch sử thao tác vận hành

Trong hệ thống thông báo Slack, không phải mọi lỗi đều có thể giải quyết bằng cách gửi lại request. Payload sai cấu trúc sẽ tiếp tục thất bại dù retry nhiều lần; event đã hết hạn có thể tạo cảnh báo gây hiểu nhầm nếu được phát lại; request timeout sau khi Slack đã tạo message có thể tạo duplicate nếu worker gửi lại mù quáng. Đội vận hành cũng cần biết ai đã xem payload lỗi, ai quyết định phát lại, dữ liệu nào được sửa và kết quả cuối cùng ra sao.

Với SUPPORT_NOTIFICATION_SLACK, cần thiết kế quy trình có thể phân loại lỗi, cách ly payload không hợp lệ, chỉ phát lại khi thỏa điều kiện an toàn và ghi lịch sử thao tác có thể kiểm toán. Bài này trình bày pipeline xử lý payload, dead-letter queue, replay gate, quyền operator, audit history và cách triển khai bằng Java/Spring cùng PostgreSQL.

## 1. Phân loại payload lỗi trước khi quyết định xử lý

Một lỗi gửi Slack có thể xuất hiện ở nhiều lớp. Phải phân biệt lỗi dữ liệu, lỗi cấu hình, lỗi tạm thời và kết quả không xác định vì mỗi nhóm cần hành động khác nhau.

| Nhóm lỗi | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| Payload không hợp lệ | JSON hỏng, thiếu service hoặc severity, field sai kiểu, message vượt giới hạn | Quarantine hoặc dead-letter; sửa nguồn dữ liệu rồi xác thực lại |
| Payload không tương thích schema | Event dùng schema version consumer chưa hỗ trợ | Giữ payload, ghi schema version và chuyển xử lý tương thích; không tự đoán field |
| Lỗi nghiệp vụ | Incident đã đóng, route không tồn tại, recipient không hợp lệ | Từ chối hoặc yêu cầu cập nhật dữ liệu; chỉ replay sau khi điều kiện thay đổi |
| Lỗi xác thực/quyền | Bot token bị thu hồi, thiếu scope, bot không có quyền vào channel | Dừng retry tự động; sửa credential hoặc membership |
| Rate limit | Slack trả HTTP 429 và Retry-After | Lên lịch retry sau thời điểm Slack yêu cầu |
| Lỗi dịch vụ tạm thời | HTTP 5xx, DNS tạm thời, connection failure có thể retry | Backoff có jitter và giới hạn số lần thử |
| Kết quả không xác định | Request có thể đã tới Slack nhưng response bị mất | Đánh dấu UNKNOWN và đối soát trước khi replay |
| Event trùng hoặc quá cũ | Event ID đã xử lý, timestamp ngoài freshness window | Deduplicate hoặc đánh dấu stale; không phát lại như cảnh báo mới |

Không gộp tất cả vào một trạng thái FAILED. Nếu chỉ có một mã lỗi chung, operator khó biết nên sửa payload, cấp lại scope, chờ rate limit hay đối soát message đã có thể được đăng.

## 2. Pipeline tiếp nhận và xác thực payload

Hãy đặt các bước kiểm tra theo thứ tự để payload lỗi không đi sâu vào hệ thống:

1. Kiểm tra giới hạn kích thước, content type và encoding.
2. Với HTTP request từ Slack, xác minh request signature trên raw body trước khi parse.
3. Parse JSON hoặc form payload; từ chối cú pháp không hợp lệ.
4. Validate schema version, trường bắt buộc, kiểu dữ liệu và giới hạn độ dài.
5. Chuẩn hóa các trường enum như severity, event type và environment.
6. Xác minh workspace/installation, service ownership và routing configuration.
7. Kiểm tra event ID, freshness và idempotency.
8. Ghi event vào inbox bền vững cùng trạng thái xử lý ban đầu.
9. Chỉ sau commit mới acknowledge nguồn gửi hoặc đưa công việc vào worker.

Ví dụ DTO có thể dùng Bean Validation:

~~~java
public record NotificationEvent(
    @NotBlank @Size(max = 160)
    String eventId,
    @NotBlank @Size(max = 100)
    String service,
    @NotBlank @Pattern(regexp = "dev|staging|prod")
    String environment,
    @NotBlank @Size(max = 120)
    String eventType,
    @NotNull
    Severity severity,
    @NotBlank @Size(max = 3000)
    String summary,
    @Size(max = 12000)
    String details,
    @NotNull
    Integer schemaVersion
) {}
~~~

DTO này minh họa event nội bộ của ứng dụng. Payload Slack Events API có cấu trúc riêng; không deserialize trực tiếp mọi Slack envelope thành DTO nghiệp vụ này. Dùng adapter để chuyển payload Slack hoặc event từ hệ thống nguồn thành notification event đã chuẩn hóa.

Bean Validation chỉ kiểm tra cấu trúc và giới hạn field. Các quy tắc như service có tồn tại, severity có được phép với event type đó, channel có thuộc workspace hay không và event có còn mới cần được kiểm tra ở lớp nghiệp vụ.

## 3. Không retry payload sai cấu trúc

Retry chỉ có ích khi nguyên nhân có thể tự biến mất. JSON thiếu dấu ngoặc, severity không nằm trong enum hoặc channel ID sai sẽ không tự sửa sau vài giây.

Quy tắc xử lý:

- Lỗi parse/schema: chuyển INVALID hoặc DEAD_LETTER, giữ payload và lỗi validation.
- Thiếu route hoặc recipient: chuyển NEEDS_CONFIGURATION; chỉ xử lý lại sau khi mapping được sửa.
- Token/scope bị lỗi: chuyển AUTH_BLOCKED và yêu cầu sửa credential/quyền.
- HTTP 429: RETRY_WAIT theo Retry-After.
- HTTP 5xx: retry có giới hạn bằng exponential backoff và jitter.
- Timeout sau khi request có thể đã được gửi: UNKNOWN; không tự chuyển thành retry an toàn.
- Event trùng: trả kết quả duplicate/no-op theo idempotency policy.

Không đặt mọi lỗi 4xx vào một nhóm nếu API có mã lỗi chi tiết. Lỗi token và lỗi channel cần hành động khác nhau. Tương tự, HTTP 2xx không đủ để kết luận Web API thành công nếu JSON body có ok=false.

## 4. Dead-letter queue và quarantine

Dead-letter queue (DLQ) là nơi lưu event không thể xử lý tiếp bằng retry thông thường. Quarantine dùng để cách ly payload cần kiểm tra bảo mật hoặc dữ liệu. Hai khái niệm có thể dùng chung bảng lưu trữ nhưng nên có reason code và quy trình truy cập rõ ràng.

Một payload nên được đưa vào DLQ khi:

- Vượt retry budget cho lỗi tạm thời.
- Schema không được hỗ trợ hoặc validation thất bại.
- Lỗi cấu hình chưa thể tự khắc phục.
- Kết quả gửi không xác định cần operator đối soát.
- Event quá cũ hoặc đã hết thời hạn nghiệp vụ.

Không lưu payload nhạy cảm nguyên dạng nếu không cần thiết. Có thể lưu raw payload đã mã hóa, bản đã redact, hash của raw body và các trường allowlist đủ để điều tra. Nếu cần giữ payload gốc, mã hóa at rest, giới hạn quyền đọc và đặt retention rõ ràng.

Ví dụ bảng DLQ:

~~~sql
CREATE TABLE notification_dead_letter (
    id UUID PRIMARY KEY,
    event_id VARCHAR(160),
    workspace_id VARCHAR(80),
    service_name VARCHAR(100),
    payload_schema_version INTEGER,
    payload_hash VARCHAR(128) NOT NULL,
    payload_ciphertext BYTEA,
    sanitized_payload JSONB,
    failure_category VARCHAR(40) NOT NULL,
    failure_code VARCHAR(120) NOT NULL,
    failure_detail TEXT,
    first_failed_at TIMESTAMPTZ NOT NULL,
    last_failed_at TIMESTAMPTZ NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    status VARCHAR(32) NOT NULL DEFAULT 'OPEN',
    next_review_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE INDEX idx_notification_dlq_open
    ON notification_dead_letter (status, last_failed_at);
~~~

payload_hash giúp đối chiếu các bản ghi mà không cần đọc payload gốc. sanitized_payload chỉ chứa field đã được chọn và loại bỏ token, URL bí mật, dữ liệu cá nhân hoặc nội dung không cần thiết. Không lưu Authorization header, bot token, app token, signing secret hay Incoming Webhook URL.

DLQ không phải nơi operator có thể tùy ý sửa JSON rồi bấm gửi. Mỗi lần chỉnh sửa cần tạo một bản payload mới có version/hash mới và ghi rõ ai đã sửa, lý do gì, trường nào thay đổi.

## 5. Thiết kế trạng thái xử lý và phát lại

Một state machine giúp worker và operator thống nhất ý nghĩa của mỗi bản ghi:

~~~text
RECEIVED -> VALIDATING -> READY -> SENDING -> SENT
                 |          |        |        |
                 v          v        v        v
             INVALID     RETRY_WAIT UNKNOWN  FAILED
                 |                   |
                 v                   v
             DEAD_LETTER        RECONCILING
                                     |
                         +-----------+-----------+
                         v           v           v
                       SENT      RETRY_WAIT  MANUAL_REVIEW

DEAD_LETTER -> REPLAY_REQUESTED -> VALIDATING -> READY
~~~

| Trạng thái | Ý nghĩa |
| --- | --- |
| RECEIVED | Đã nhận và lưu event |
| VALIDATING | Đang kiểm tra schema và nghiệp vụ |
| READY | Payload hợp lệ, sẵn sàng gửi |
| SENDING | Worker đã claim và đang gọi Slack |
| SENT | Slack đã xác nhận thành công và kết quả được lưu |
| RETRY_WAIT | Có thể thử lại vào thời điểm đã lên lịch |
| INVALID | Payload hoặc điều kiện nghiệp vụ không hợp lệ |
| DEAD_LETTER | Đã cách ly để operator xem xét |
| UNKNOWN | Request có thể đã tạo message nhưng ứng dụng chưa nhận response |
| RECONCILING | Đang tìm bằng chứng để xác định kết quả |
| MANUAL_REVIEW | Cần quyết định của operator |
| REPLAY_REQUESTED | Operator đã yêu cầu phát lại, đang chờ validation và worker |

Không chuyển UNKNOWN thẳng về READY chỉ vì worker lease hết hạn. Lease hết hạn chỉ cho biết worker cũ không còn giữ quyền xử lý; nó không chứng minh Slack chưa tạo message.

## 6. Điều kiện an toàn trước khi replay

Replay là thao tác tạo lại một lần xử lý từ event đã lưu. Trước khi cho phép, hệ thống cần kiểm tra tối thiểu:

- **Nguyên nhân đã được giải quyết:** payload đã được sửa, route đã được cấu hình, token/scope đã được khôi phục hoặc dependency đã hoạt động.
- **Schema hợp lệ:** payload hiện tại qua cùng validator dùng cho event mới.
- **Đúng workspace và recipient:** installation, channel, service owner và routing policy vẫn hợp lệ.
- **Event còn giá trị:** event chưa hết hạn, incident chưa resolve hoặc thông báo vẫn còn cần thiết.
- **Không có side effect trước đó:** kiểm tra trạng thái gửi và reconciliation; nếu kết quả UNKNOWN thì cần xử lý theo policy riêng.
- **Idempotency được bảo toàn:** cùng một event không tạo hai side effect nghiệp vụ ngoài ý muốn.
- **Rate limit được tôn trọng:** bucket không còn cooldown và job không vượt deadline.
- **Operator có quyền:** người yêu cầu được phép replay loại event đó.
- **Có lý do và audit:** lưu reason, actor, payload hash, trạng thái trước/sau và replay ID.

Một event hợp lệ về schema vẫn có thể không an toàn để replay. Ví dụ, cảnh báo database mất kết nối từ 30 phút trước có thể gây hiểu nhầm nếu database đã phục hồi. Ngược lại, một event báo cáo thất bại thanh toán có thể vẫn cần xử lý dù đã qua một khoảng thời gian. Freshness phải theo nghiệp vụ và severity, không chỉ dựa vào một TTL chung.

## 7. Phân biệt replay sau lỗi chắc chắn và replay sau kết quả UNKNOWN

Đây là quyết định quan trọng:

| Tình huống lần gửi trước | Bằng chứng | Điều kiện replay |
| --- | --- | --- |
| Validation fail trước khi gửi Slack | Chưa tạo outbound attempt | Sửa payload hoặc cấu hình, validate lại rồi replay |
| HTTP 429 | Slack trả rõ rate limit | Chờ hết Retry-After; retry theo cùng notification job |
| HTTP 5xx có response | Slack trả lỗi dịch vụ | Retry theo backoff và budget |
| Lỗi kết nối trước khi request được gửi, có bằng chứng transport | Request chưa tới server | Có thể retry |
| Timeout/connection reset sau khi gửi body | Không biết Slack đã tạo message hay chưa | Đối soát trước; nếu không thể xác định, manual review hoặc policy at-least-once đã được phê duyệt |
| Slack trả ok=true nhưng DB chưa ghi SENT | Slack đã xác nhận, local commit bị lỗi | Reconcile từ response/attempt log; không gửi message mới ngay |
| Event đã SENT | Có channel và ts hoặc xác nhận thành công | Không replay như message mới; chỉ tạo action follow-up có chủ đích |

Không xem “không tìm thấy message khi tìm kiếm” là bằng chứng tuyệt đối rằng Slack chưa nhận request. Quyền đọc, eventual consistency, thời gian tìm kiếm và nội dung đã render có thể làm đối soát không đầy đủ.

## 8. Idempotency khi phát lại

Giữ event ID gốc xuyên suốt các lần retry. Mỗi lần xử lý có thể có attempt ID riêng, nhưng không tạo event ID mới chỉ để né unique constraint.

Tách ba định danh:

- **source_event_id:** định danh event gốc từ hệ thống nguồn.
- **notification_id:** định danh ý định thông báo trong hệ thống Slack integration.
- **attempt_id/replay_id:** định danh một lần thử gửi hoặc một yêu cầu operator replay.

Unique constraint trên source_event_id hoặc notification_id giúp tránh tạo nhiều ý định gửi do event redelivery. attempt_id lưu lịch sử các lần thử. replay_id liên kết hành động vận hành với event gốc.

Ví dụ:

~~~sql
CREATE TABLE notification_delivery (
    id UUID PRIMARY KEY,
    source_event_id VARCHAR(160) NOT NULL,
    notification_key VARCHAR(200) NOT NULL UNIQUE,
    workspace_id VARCHAR(80) NOT NULL,
    channel_id VARCHAR(80) NOT NULL,
    status VARCHAR(32) NOT NULL,
    expires_at TIMESTAMPTZ,
    version BIGINT NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE notification_replay_request (
    id UUID PRIMARY KEY,
    delivery_id UUID NOT NULL REFERENCES notification_delivery(id),
    replay_number INTEGER NOT NULL,
    operator_request_key VARCHAR(160) NOT NULL UNIQUE,
    requested_by VARCHAR(120) NOT NULL,
    reason TEXT NOT NULL,
    source_payload_hash VARCHAR(128) NOT NULL,
    corrected_payload_hash VARCHAR(128),
    status VARCHAR(32) NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    completed_at TIMESTAMPTZ,
    UNIQUE (delivery_id, replay_number)
);
~~~

Nếu event trước đó chưa gây side effect và chỉ bị lỗi validation, có thể tạo replay request mới nhưng vẫn liên kết với delivery/event gốc. Nếu event đã SENT, replay không được tự động tạo một notification mới. Nếu nghiệp vụ thật sự cần gửi một thông báo mới, hãy tạo notification mới có lý do và correlation link tới event gốc; đó là hành động nghiệp vụ riêng, không phải retry kỹ thuật.

## 9. Xử lý payload sai mà vẫn giữ bằng chứng gốc

Không chỉnh sửa trực tiếp bản payload ban đầu. Quy trình sửa nên:

1. Đọc bản payload đã redact hoặc giải mã theo quyền operator.
2. Ghi lại payload hash ban đầu.
3. Tạo corrected payload mới hoặc một transformation version có thể tái lập.
4. Chạy validator và business validation trên bản mới.
5. Lưu corrected payload hash và schema version.
6. Ghi actor, lý do và các field được sửa.
7. Chỉ sau khi validation pass mới cho phép tạo replay request.

Ví dụ transformation có thể chuẩn hóa severity alias từ nguồn legacy sang enum nội bộ, hoặc map service alias sang service name chính thức. Không tự sửa nội dung tùy ý như thay channel, giảm severity hoặc xóa thông tin lỗi mà không có rule được quản trị.

Không cho operator sửa payload đã ký của Slack rồi giả định signature vẫn hợp lệ. Request signature chỉ xác minh request gốc từ Slack. Khi đã chuyển thành event nội bộ, mọi transformation cần có nguồn, version và audit riêng.

## 10. API vận hành để xem và replay DLQ

Không expose endpoint replay công khai cho mọi người dùng ứng dụng. Tạo API quản trị riêng có authentication, role authorization và audit:

~~~text
GET  /ops/notifications/dead-letters/{id}
POST /ops/notifications/dead-letters/{id}/validate
POST /ops/notifications/dead-letters/{id}/replay
POST /ops/notifications/dead-letters/{id}/suppress
GET  /ops/notifications/{id}/history
~~~

Hành vi đề xuất:

- GET detail chỉ trả payload đã redact và metadata cần thiết.
- validate chạy kiểm tra schema, route, freshness, permission và trạng thái delivery mà không gửi Slack.
- replay yêu cầu reason, idempotency key cho thao tác operator và có thể cần approval tùy severity.
- suppress đánh dấu event không cần xử lý nữa, phải lưu lý do.
- history chỉ đọc audit log theo notification ID hoặc DLQ ID.

Endpoint replay không nên nhận một Slack channel ID tùy ý rồi gửi tới channel đó. Nó chỉ nhận DLQ/delivery ID nội bộ; backend tải bản ghi, xác thực quyền và lấy route theo policy hiện tại. Nếu operator muốn đổi route, đó phải là thay đổi cấu hình hoặc quyết định được audit riêng.

## 11. Java/Spring service thực hiện replay có điều kiện

Ví dụ service tách validation và enqueue khỏi thao tác gửi Slack:

~~~java
@Service
public class NotificationReplayService {
    private final DeadLetterRepository deadLetters;
    private final NotificationValidator validator;
    private final ReplayRepository replays;
    private final NotificationOutbox outbox;
    private final OperatorAuthorization authorization;
    private final AuditWriter audit;

    @Transactional
    public ReplayResult requestReplay(
        UUID deadLetterId,
        Operator actor,
        String reason,
        String operatorRequestKey
    ) {
        authorization.requireCanReplay(actor);
        if (reason == null || reason.isBlank()) {
            throw new IllegalArgumentException("Replay reason is required");
        }

        ReplayRequest previous = replays.findByOperatorRequestKey(operatorRequestKey)
            .orElse(null);
        if (previous != null) {
            return ReplayResult.existing(previous.id(), previous.status());
        }

        DeadLetter item = deadLetters.findForUpdate(deadLetterId)
            .orElseThrow(DeadLetterNotFoundException::new);

        // Recheck after acquiring the row lock: another request may have committed while this one waited.
        ReplayRequest committedWhileWaiting = replays.findByOperatorRequestKey(operatorRequestKey)
            .orElse(null);
        if (committedWhileWaiting != null) {
            return ReplayResult.existing(
                committedWhileWaiting.id(), committedWhileWaiting.status()
            );
        }

        ReplayEligibility eligibility = validator.checkReplayEligibility(item);
        if (!eligibility.allowed()) {
            audit.recordReplayRejected(actor, item, reason, eligibility.code());
            return ReplayResult.rejected(eligibility.code());
        }

        if (!deadLetters.markReplayRequestedIfEligible(item.id(), item.version())) {
            throw new ReplayStateConflictException();
        }

        ReplayRequest replay = replays.createIfAbsent(
            item.id(), actor.id(), reason, operatorRequestKey,
            item.payloadHash()
        );

        if (replay.isAlreadyCreated()) {
            return ReplayResult.existing(replay.id(), replay.status());
        }

        outbox.enqueueReplay(replay.id());
        audit.recordReplayRequested(actor, item, replay, reason);
        return ReplayResult.queued(replay.id());
    }
}
~~~

Đây là khung kiến trúc; repository cần triển khai khóa/compare-and-set và unique constraint cho operatorRequestKey. Transaction chỉ ghi replay request, outbox và audit; worker mới validate lại snapshot và gửi Slack ngoài transaction. Không gọi Slack Web API trong transaction đang khóa DLQ row.

Validation ở lúc operator nhấn replay không thay thế validation ở worker. Cấu hình route hoặc trạng thái incident có thể thay đổi giữa hai thời điểm; worker phải kiểm tra lại các điều kiện có thể thay đổi trước khi gửi.

## 12. Phân quyền operator và phê duyệt

Quyền xem payload không đồng nghĩa quyền replay. Có thể tách role:

| Role | Quyền đề xuất |
| --- | --- |
| Observer | Xem trạng thái và metadata đã redact |
| Support Operator | Xem chi tiết được phép, validate, yêu cầu replay các notification thông thường |
| Service Owner | Phê duyệt replay liên quan service của mình hoặc thay đổi route trong phạm vi sở hữu |
| Incident Commander | Quyết định replay/escalation cho incident nghiêm trọng theo runbook |
| Security/Administrator | Xem audit và xử lý payload nghi ngờ chứa dữ liệu độc hại theo quy trình bảo mật |

Với cảnh báo CRITICAL, thông báo bảo mật hoặc thao tác có thể ping một channel rộng, có thể yêu cầu approval thứ hai. Không nên áp dụng approval cho mọi event nhỏ nếu điều đó làm backlog vận hành tăng không cần thiết; hãy xác định theo severity, blast radius và loại thao tác.

Kiểm tra quyền ở server cho từng API call. Không tin role hoặc service name do client gửi. Ghi lại principal thực tế, nhóm quyền tại thời điểm thao tác và policy version đã dùng để quyết định.

## 13. Lưu lịch sử thao tác vận hành dạng append-only

Audit history cần trả lời được:

- Ai đã xem, validate, sửa, replay, suppress hoặc đóng DLQ item?
- Thao tác xảy ra khi nào và từ giao diện/API nào?
- Lý do vận hành là gì?
- Payload hash trước và sau thay đổi là gì?
- Policy/validator version nào đã được sử dụng?
- Replay request nào được tạo từ event gốc?
- Kết quả cuối cùng là SENT, FAILED, UNKNOWN hay bị từ chối?

Không chỉ cập nhật một field last_modified_by trong DLQ row. Cần một bản ghi riêng cho mỗi thao tác để giữ được lịch sử đầy đủ.

~~~sql
CREATE TABLE notification_operations_audit (
    id UUID PRIMARY KEY,
    aggregate_type VARCHAR(40) NOT NULL,
    aggregate_id UUID NOT NULL,
    action VARCHAR(60) NOT NULL,
    actor_id VARCHAR(120) NOT NULL,
    actor_role VARCHAR(80),
    reason TEXT,
    before_status VARCHAR(32),
    after_status VARCHAR(32),
    source_payload_hash VARCHAR(128),
    result_payload_hash VARCHAR(128),
    replay_id UUID,
    policy_version VARCHAR(80),
    correlation_id VARCHAR(160),
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX idx_notification_ops_audit_aggregate
    ON notification_operations_audit (aggregate_type, aggregate_id, occurred_at);
~~~

Append-only nghĩa là ứng dụng chỉ insert audit record; không sửa hoặc xóa record cũ trong luồng vận hành thông thường. Có thể giới hạn quyền database role để service chỉ INSERT/SELECT, còn quyền retention hoặc purge nằm ở quy trình quản trị riêng. Nếu yêu cầu compliance cao, xuất audit sang storage bất biến hoặc dùng hash chaining/tamper-evident log.

Không ghi raw token, webhook URL, signing secret, response_url hoặc payload nhạy cảm vào metadata. Lưu hash, ID và mã lý do; nếu cần nội dung chi tiết, tham chiếu tới bản payload mã hóa có access control.

## 14. Ghi audit và thay đổi trạng thái trong cùng transaction

Một thao tác replay được chấp nhận nên ghi replay request, outbox và audit record trong cùng transaction database. Nhờ vậy, hệ thống không rơi vào trạng thái đã enqueue replay nhưng không có audit, hoặc audit nói replay thành công trong khi outbox chưa được tạo.

~~~text
BEGIN
  lock DLQ row
  validate current state and operator permission
  insert replay request
  insert outbox event
  insert audit: REPLAY_REQUESTED
COMMIT

worker:
  claim outbox event
  revalidate payload and route
  call Slack outside transaction
  persist delivery outcome and audit result
~~~

Không giữ transaction mở khi gọi Slack. Remote call có thể timeout hoặc bị rate limit; transaction dài làm giữ lock và tạo contention. Worker ghi kết quả sau khi nhận response hoặc chuyển UNKNOWN nếu kết quả không rõ.

Audit của request bị từ chối cũng hữu ích. Ví dụ operator cố replay một event đã SENT hoặc đã hết hạn; ghi action REPLAY_REJECTED cùng reason code giúp đội vận hành hiểu vì sao thao tác không được thực hiện.

## 15. Xử lý đồng thời và chống replay operation lặp

Operator có thể nhấp nút replay hai lần hoặc hai người cùng thao tác trên một DLQ item. Dùng idempotency key cho command quản trị và optimistic locking cho bản ghi:

- Mỗi lần submit từ UI có operatorRequestKey ổn định.
- Unique constraint ngăn tạo hai replay request cho cùng key.
- Khóa DLQ row hoặc dùng version để chỉ một command thay đổi trạng thái tại một thời điểm.
- Kiểm tra status hiện tại ngay trong transaction; không dựa vào status UI đã tải trước đó.
- Ghi audit cho request đầu tiên; request trùng trả về replay request đã có.
- Worker dùng outbox ID/claim token để không xử lý cùng replay command đồng thời.

Ví dụ compare-and-set:

~~~sql
UPDATE notification_dead_letter
SET status = 'REPLAY_REQUESTED',
    version = version + 1
WHERE id = :id
  AND status IN ('OPEN', 'READY_FOR_REPLAY')
  AND version = :expected_version;
~~~

Nếu update ảnh hưởng 0 row, trạng thái đã thay đổi hoặc command cũ. Đọc lại và trả conflict phù hợp. Không tự động tạo replay request mới bằng cách tăng version cho tới khi update thành công; điều đó có thể bỏ qua trạng thái SENT hoặc SUPPRESSED.

## 16. Chính sách hết hạn và replay event cũ

Event freshness phải gắn với ý nghĩa thông báo:

- Alert trạng thái tức thời như CPU cao hoặc service mất kết nối có thể hết giá trị sau vài phút.
- Kết quả xử lý thanh toán hoặc audit event có thể cần giữ lại để điều tra lâu hơn.
- Reminder có thể vẫn hữu ích nếu incident còn mở, nhưng không nên phát sau khi incident đã resolve.
- Thông báo deployment có thể cần replay để cập nhật hồ sơ release, nhưng không nên gửi như cảnh báo mới nếu release đã hoàn tất.

Mỗi event type nên có TTL hoặc freshness policy riêng. Trước replay, kiểm tra event time, incident state, current service state và mục tiêu gửi. Có thể biến một alert cũ thành summary cập nhật trạng thái hiện tại thay vì phát lại nguyên văn thông báo lỗi cũ.

Không thay timestamp gốc để làm event trông mới hơn. Lưu original occurred_at và replay_requested_at riêng. Nếu tạo một thông báo follow-up mới, ghi rõ đó là bản cập nhật hiện tại và liên kết tới event gốc.

## 17. Vận hành khi payload có dữ liệu nhạy cảm hoặc đáng ngờ

Payload lỗi có thể chứa access token, thông tin khách hàng, URL có chữ ký, stack trace hoặc dữ liệu không nên hiển thị trong Slack. Quy trình DLQ cần:

- Redact secret và dữ liệu cá nhân trước khi hiển thị trong console.
- Giới hạn operator nào được xem payload đã giải mã.
- Ghi audit khi payload được mở hoặc export nếu policy yêu cầu.
- Không copy payload trực tiếp vào Slack để hỏi hỗ trợ.
- Không thực thi URL, command, template hoặc expression có trong payload.
- Quét/kiểm tra file đính kèm nếu hệ thống có xử lý file.
- Dùng retention và purge policy cho cả payload gốc, bản đã redact và audit reference.

Nếu payload có dấu hiệu tấn công, chuyển quarantine và báo quy trình Security; không replay chỉ vì schema hợp lệ. Schema validation không chứng minh nội dung an toàn.

## 18. Kiểm thử quy trình DLQ, replay và audit

Kiểm thử nên bao gồm cả quyết định được chấp nhận và bị từ chối:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| JSON không parse được | Quarantine/DLQ; không gọi Slack |
| Thiếu field bắt buộc hoặc sai schema | INVALID; lưu validation code |
| Schema version chưa hỗ trợ | Giữ payload và chuyển needs-upgrade/manual review |
| Route không tồn tại | NEEDS_CONFIGURATION; không retry liên tục |
| Token/scope sai | AUTH_BLOCKED; yêu cầu sửa credential |
| HTTP 429 | RETRY_WAIT theo Retry-After |
| HTTP 5xx | Backoff có giới hạn |
| Timeout sau khi Slack có thể đã nhận | UNKNOWN; yêu cầu reconcile/policy |
| Event đã SENT | Replay bị từ chối hoặc yêu cầu một notification follow-up mới |
| Event đã hết freshness window | Replay bị từ chối hoặc chuyển summary theo policy |
| Payload được sửa | Hash mới, validator chạy lại, audit ghi payload hash trước/sau |
| Operator không có quyền | 403 và audit REPLAY_REJECTED |
| Operator nhấp replay hai lần | Một replay request; lần sau trả request hiện có |
| Hai operator cùng replay | Chỉ một command thắng compare-and-set |
| Worker crash sau khi enqueue | Outbox được tiếp tục; không mất replay request |
| Replay thành công | Lưu attempt, Slack response reference và audit kết quả |
| Replay vẫn thất bại | Cập nhật DLQ state và giữ nguyên lịch sử các lần thử |
| Payload chứa token/secret | UI/log chỉ hiển thị bản đã redact |

Unit test dùng Clock giả lập cho freshness/TTL và validator cho schema. Integration test với PostgreSQL/Testcontainers xác minh unique constraint, row lock, outbox và audit trong cùng transaction. Test concurrency dùng hai transaction cùng replay một item để chứng minh chỉ một request được tạo. Test worker crash xác nhận outbox tiếp tục được xử lý sau restart.

## 19. Metrics và dashboard vận hành

Dashboard nên thể hiện cả quy mô lỗi lẫn khả năng xử lý:

- Số payload nhận, hợp lệ, invalid và dead-letter theo service/event type.
- DLQ open count, oldest item age và phân bố failure category.
- Số replay request được tạo, bị từ chối, thành công và thất bại.
- Tỷ lệ replay thành công theo failure code và schema version.
- Số job UNKNOWN và thời gian trung bình tới reconciliation.
- Số replay bị chặn do stale event, duplicate hoặc thiếu quyền.
- Thời gian từ khi DLQ item được tạo tới khi được xử lý.
- Số thao tác vận hành theo actor/role và action type.
- Outbox backlog, worker lease expiry và số lần worker takeover.

Đặt cảnh báo khi DLQ tăng nhanh, oldest item vượt SLA, nhiều replay thất bại cùng failure code hoặc có replay CRITICAL bị treo. Không đưa payload, event ID hoặc actor ID cardinality cao vào metric labels; dùng structured logs và audit query cho điều tra chi tiết.

## 20. Quy trình vận hành mẫu

Khi một cảnh báo không gửi được do channel mapping sai:

1. Worker phân loại lỗi là NEEDS_CONFIGURATION, không retry vô hạn.
2. DLQ lưu payload hash, workspace, service, channel dự kiến và failure code.
3. Operator xem bản payload đã redact và xác nhận service owner.
4. Service owner sửa routing mapping trong cấu hình được quản trị.
5. Operator chạy validate; hệ thống kiểm tra schema, workspace, channel access và freshness.
6. Operator nhập lý do và gửi replay request.
7. Transaction ghi replay request, outbox và audit.
8. Worker đọc lại cấu hình mới nhất, claim replay, gửi Slack ngoài transaction.
9. Nếu Slack trả ok=true, ghi SENT, channel/ts và audit kết quả.
10. Nếu timeout, ghi UNKNOWN và chuyển reconciliation; không tự tạo thêm message.

Nếu payload gốc sai schema, cần tạo corrected payload version và lưu hash trước/sau. Nếu event đã quá cũ, operator nên suppress hoặc tạo summary hiện tại thay vì phát lại cảnh báo cũ.

## 21. Nguyên tắc áp dụng

- Phân loại payload invalid, lỗi cấu hình, lỗi tạm thời và UNKNOWN riêng biệt.
- Không retry payload sai cấu trúc hoặc lỗi quyền chưa được sửa.
- Cách ly payload không thể xử lý trong DLQ; lưu dữ liệu đã redact/mã hóa và hash để đối chiếu.
- Chỉ replay khi nguyên nhân đã được khắc phục, schema/route/permission hợp lệ và event còn giá trị.
- Đối soát UNKNOWN trước khi replay; không coi lease expiry là bằng chứng request chưa tới Slack.
- Giữ source event ID và notification ID ổn định; tách attempt ID và replay ID để audit.
- Không sửa payload gốc; tạo corrected version và lưu hash trước/sau.
- Bảo vệ API vận hành bằng RBAC, reason bắt buộc và approval theo mức độ ảnh hưởng.
- Ghi replay request, outbox và audit trong cùng transaction; gọi Slack ngoài transaction.
- Dùng unique key, compare-and-set và worker claim để chống thao tác replay lặp hoặc đồng thời.
- Lưu audit append-only với actor, role, reason, status transition, payload hash, policy version và kết quả.
- Theo dõi DLQ backlog, replay outcome, UNKNOWN age và audit activity.

Một quy trình replay an toàn phải chứng minh được vì sao event cần gửi lại, điều kiện nào đã được sửa và ai chịu trách nhiệm cho quyết định đó. Khi kết hợp validation, DLQ, idempotency, freshness policy, RBAC và audit append-only, ứng dụng Java/Spring có thể phục hồi payload lỗi có kiểm soát mà không tạo thêm thông báo trùng hoặc làm mất dấu lịch sử vận hành.
