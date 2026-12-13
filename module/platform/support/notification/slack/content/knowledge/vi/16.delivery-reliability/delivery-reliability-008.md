# Dead-letter queue, cách ly payload lỗi và điều kiện phát lại

Không phải mọi thông báo Slack đều có thể gửi thành công ngay lần đầu. Có lỗi tạm thời như HTTP 429, lỗi mạng hoặc HTTP 5xx; có lỗi cấu hình như token thiếu scope hoặc bot chưa tham gia channel; cũng có payload sai cấu trúc mà gửi lại bao nhiêu lần vẫn thất bại. Nếu giữ tất cả các trường hợp trong cùng một vòng retry, worker có thể lặp vô hạn, làm nghẽn queue và che khuất những cảnh báo mới.

Dead-letter queue (DLQ) là nơi cách ly delivery đã hết ngân sách retry hoặc không thể xử lý tự động. Bản ghi DLQ giữ đủ ngữ cảnh để điều tra, sửa nguyên nhân và quyết định có phát lại hay không. Với hệ thống thông báo Slack Java/Spring, DLQ cần hoạt động cùng outbox hoặc message broker, bộ phân loại lỗi, chính sách retry có giới hạn và quy trình replay có kiểm soát.

```mermaid
flowchart TD
    A[Event nghiep vu] --> B[Validate va tao delivery]
    B --> C[Queue / Outbox]
    C --> D[Slack sender worker]
    D --> E{Ket qua gui}
    E -->|Thanh cong| F[SENT va ACK]
    E -->|Loi tam thoi| G[Retry co gioi han]
    G -->|Con ngan sach| C
    G -->|Het ngan sach| H[Dead-letter queue]
    E -->|Payload hoac cau hinh loi| H
    E -->|Ket qua chua ro| I[UNKNOWN / doi soat]
    H --> J[Dieu tra va sua nguyen nhan]
    J --> K{Du dieu kien replay?}
    K -->|Khong| L[Archive / suppress]
    K -->|Co| M[Replay request co audit]
    M --> C
```

## 1. DLQ giải quyết vấn đề gì?

DLQ tách những delivery không thể tiếp tục theo luồng tự động khỏi queue chính. Nhờ vậy, một payload lỗi hoặc một channel cấu hình sai không chiếm worker mãi và không ngăn các thông báo hợp lệ được xử lý.

Một delivery thường đi qua các trạng thái như:

| Trạng thái | Ý nghĩa |
|---|---|
| `PENDING` | Đã lưu bền vững và đang chờ xử lý |
| `IN_FLIGHT` | Một worker đã claim và đang gửi |
| `RETRY_WAIT` | Lỗi có thể tạm thời; đã lên lịch lần thử tiếp theo |
| `SENT` | Slack xác nhận thao tác thành công (`ok: true` với Web API) |
| `UNKNOWN` | Request có thể đã tới Slack nhưng ứng dụng chưa xác định được kết quả |
| `DEAD_LETTERED` | Đã cách ly khỏi luồng retry tự động |
| `SUPPRESSED` | Không còn nên gửi do hết hạn, bị hủy hoặc không còn phù hợp nghiệp vụ |

`UNKNOWN` cần được phân biệt với `DEAD_LETTERED`. Ví dụ, timeout sau `chat.postMessage` không chứng minh Slack chưa tạo message. Đưa delivery thẳng vào DLQ rồi phát lại có thể tạo cảnh báo trùng. Trước tiên cần đối soát hoặc áp dụng chính sách xử lý kết quả chưa xác định.

DLQ không phải nơi chứa mọi lỗi gửi. Lỗi tạm thời còn ngân sách retry nên ở `RETRY_WAIT`; lỗi đã gửi thành công không được đưa vào DLQ; sự kiện hết hạn có thể được `SUPPRESSED`. DLQ dành cho delivery cần điều tra hoặc quyết định thủ công trước khi tiếp tục.

## 2. Phân biệt lỗi tạm thời, lỗi vĩnh viễn và lỗi chưa xác định

Quyết định retry phải dựa trên nguyên nhân, không chỉ dựa trên việc request ném exception.

| Nhóm lỗi | Ví dụ | Hành động |
|---|---|---|
| Rate limit | HTTP 429 | Đọc `Retry-After`, cập nhật cooldown và lên lịch lại |
| Lỗi máy chủ tạm thời | HTTP 5xx | Retry có giới hạn với exponential backoff và jitter |
| Lỗi mạng trước khi request được gửi | DNS/connect failure được xác định rõ | Có thể retry theo ngân sách |
| Xác thực/quyền | `invalid_auth`, `token_revoked`, `missing_scope` | Dừng retry tự động; sửa secret hoặc OAuth scope |
| Quyền channel | `not_in_channel`, `channel_not_found` | Kiểm tra workspace, channel ID và membership |
| Payload | `invalid_blocks`, `invalid_arguments`, `msg_too_long` | Cách ly để sửa formatter hoặc dữ liệu |
| Lỗi cấu hình người nhận | Recipient key không có mapping hoặc mapping inactive | Cách ly hoặc yêu cầu cập nhật registry |
| Kết quả chưa xác định | Timeout sau khi có thể đã gửi request | Đối soát; không retry mù |

Mã lỗi cụ thể phụ thuộc Slack method và response. Với Slack Web API, phải kiểm tra cả HTTP status lẫn trường `ok`; HTTP 200 vẫn có thể đi kèm `ok: false`. Với HTTP 429, thời gian trong `Retry-After` là thời điểm sớm nhất được phép thử lại. Với Incoming Webhooks, phân loại theo HTTP status và response body theo contract của webhook.

Không coi mọi `IOException` là lỗi an toàn để retry. Nếu lỗi xảy ra trước khi gửi byte nào, request có thể chưa tới Slack. Nếu kết nối đứt sau khi request đã được gửi nhưng trước khi nhận response, kết quả có thể chưa xác định. Adapter cần cung cấp đủ ngữ cảnh để phân biệt các trường hợp này khi transport cho phép.

## 3. Xác định khi nào một delivery vào DLQ

Một delivery có thể được cách ly ngay hoặc sau một số lần thử:

- **Cách ly ngay:** payload không serialize được, thiếu field bắt buộc, recipient key không hợp lệ, token bị thu hồi, thiếu scope, channel không được phép hoặc dữ liệu vi phạm chính sách.
- **Retry trước, sau đó DLQ:** lỗi 5xx, lỗi mạng tạm thời hoặc lỗi phụ thuộc dịch vụ khác, khi đã hết số lần thử hoặc tổng thời gian retry.
- **Đối soát trước khi quyết định:** timeout hoặc mất kết nối sau khi Slack có thể đã nhận request.
- **Suppress:** sự kiện đã hết hạn hoặc không còn cần thông báo theo quy tắc nghiệp vụ.

Ví dụ chính sách giới hạn:

| Điều kiện | Ví dụ chính sách | Kết quả |
|---|---|---|
| Số lần retry | Tối đa 5 lần sau lần gửi đầu | Hết ngân sách thì DLQ |
| Tổng thời gian retry | Không quá 30 phút | Hết thời gian thì DLQ hoặc suppress theo loại event |
| 429 | Theo `Retry-After`, có giới hạn tuổi delivery | Retry sau thời điểm Slack cho phép |
| Payload invalid | Không retry payload nguyên trạng | DLQ ngay để sửa |
| Auth/scope | Dừng retry cho tới khi cấu hình được sửa | DLQ hoặc trạng thái blocked có cảnh báo vận hành |

Các con số là ví dụ, cần cấu hình theo mức độ quan trọng và thời hạn hữu ích của từng loại thông báo. Một cảnh báo incident có thể cần thời gian tồn tại dài hơn một thông báo trạng thái deploy; không nên áp dụng một TTL chung mà không xét nghiệp vụ.

## 4. Cách ly payload lỗi trước khi gọi Slack

Một phần lỗi có thể phát hiện trước khi tạo request. Validation tại producer hoặc trước khi worker gửi giúp giảm tải cho Slack và tránh retry những payload chắc chắn bị từ chối.

Các kiểm tra nên thực hiện:

- Event có đủ định danh nghiệp vụ và `eventId`.
- `recipientKey` tồn tại trong allowlist và đang active.
- Workspace key và channel ID thuộc cùng cấu hình workspace.
- Payload serialize thành JSON hợp lệ.
- Block Kit đúng loại block, đúng vị trí và không vượt giới hạn.
- Text không vượt giới hạn của từng field; dữ liệu Unicode không bị cắt hỏng.
- URL được tạo từ domain/route cho phép.
- Mention được tạo từ ID đã xác minh; không có ping ngoài ý muốn.
- Nội dung không chứa token, webhook URL, thông tin xác thực hoặc dữ liệu không được phép chia sẻ.

Nếu validation thất bại, lưu delivery cùng mã lỗi như `PAYLOAD_SCHEMA_INVALID`, `RECIPIENT_NOT_CONFIGURED` hoặc `CONTENT_POLICY_REJECTED`. Không gửi request tới Slack. Lưu phiên bản formatter/schema để đội phát triển biết payload được tạo bởi phiên bản nào.

Không ghi raw payload chứa dữ liệu nhạy cảm vào log chỉ để chẩn đoán. Có thể lưu payload đã mã hóa hoặc một tham chiếu tới kho lưu trữ có phân quyền, kèm hash để xác minh nội dung không bị thay đổi.

## 5. Thiết kế bản ghi DLQ

DLQ cần giữ đủ thông tin để người vận hành trả lời được: delivery nào thất bại, dành cho ai, được tạo từ event nào, đã thử bao nhiêu lần, lỗi cuối là gì và có thể phát lại tới đâu.

Một bản ghi có thể gồm:

| Trường | Mục đích |
|---|---|
| `dead_letter_id` | ID duy nhất của bản ghi DLQ |
| `delivery_id` | ID delivery ban đầu |
| `event_id` | Khóa sự kiện nghiệp vụ |
| `workspace_key` | Workspace đích |
| `recipient_key` | Người nhận logic |
| `channel_id` | Channel đã resolve tại thời điểm gửi, nếu có |
| `transport` / `method` | Incoming Webhook hoặc Slack method được gọi |
| `payload_ref` | Tham chiếu tới payload đã mã hóa hoặc lưu an toàn |
| `payload_hash` | Hash để xác minh payload |
| `schema_version` | Phiên bản cấu trúc payload |
| `formatter_version` | Phiên bản code/template tạo nội dung |
| `attempt_count` | Số lần thử đã thực hiện |
| `first_attempt_at` / `last_attempt_at` | Mốc thời gian thử gửi |
| `last_error_class` / `last_error_code` | Phân loại và mã lỗi cuối |
| `http_status` | HTTP status nếu có |
| `slack_request_id` | Request ID từ Slack nếu có |
| `created_at` / `dead_lettered_at` | Thời điểm tạo và cách ly |
| `replay_count` | Số lần replay đã thực hiện |
| `resolution_status` | Trạng thái điều tra và xử lý |

Không lưu bot token, `Authorization` header, webhook URL hoặc upload URL tạm thời trong DLQ. Các secret phải được tra lại từ secret manager khi worker thực hiện replay. Nếu lưu payload, áp dụng mã hóa at rest, kiểm soát quyền đọc, audit truy cập và retention phù hợp với dữ liệu chứa trong thông báo.

## 6. Lưu DLQ trong database hoặc message broker

Có thể triển khai DLQ bằng bảng database riêng, queue chuyên dụng của broker hoặc cơ chế dead-letter routing do broker cung cấp. Lựa chọn phụ thuộc kiến trúc hiện tại; điều quan trọng là dữ liệu không mất khi process restart và việc chuyển trạng thái phải nhất quán.

| Cách lưu | Ưu điểm | Điều cần kiểm soát |
|---|---|---|
| Bảng DLQ trong database | Dễ truy vấn, lọc, audit và xây màn hình vận hành | Dung lượng, retention, transaction và phân quyền |
| Dead-letter topic/queue của broker | Tách luồng xử lý và tận dụng cơ chế broker | Header gốc, schema, retry topic, retention và công cụ replay |
| Kết hợp outbox + DLQ table/topic | Kiểm soát tốt trạng thái nghiệp vụ và chuyển message | Cần bảo đảm publish/move không tạo khoảng trống dữ liệu |

Nếu dùng database, có thể lưu delivery và trạng thái DLQ trong cùng database để chuyển trạng thái bằng transaction. Nếu dùng broker, hãy kiểm tra semantics ACK/reject và dead-letter exchange/topic của broker đang triển khai. Không giả định mọi broker đều có cùng hành vi hoặc tự động bảo toàn đầy đủ header.

Một lỗi thường gặp là ACK message gốc trước khi lưu DLQ. Nếu process dừng giữa hai thao tác, message biến mất khỏi queue nhưng không có bản ghi cách ly. Với database, cập nhật delivery và tạo DLQ record trong cùng transaction. Với broker, dùng transaction/outbox hoặc quy trình publish-confirm-ack phù hợp để bảo đảm không mất bản ghi khi chuyển queue.

## 7. Phân biệt retry queue và dead-letter queue

Retry queue chứa công việc sẽ được thử lại tự động vào một thời điểm tương lai. DLQ chứa công việc đã bị cách ly và cần điều tra hoặc quyết định rõ ràng trước khi phát lại.

| Thuộc tính | Retry queue | DLQ |
|---|---|---|
| Mục đích | Thử lại lỗi có khả năng tự hết | Cách ly lỗi cần can thiệp hoặc đã hết ngân sách |
| Thời điểm xử lý | Theo `nextAttemptAt`/backoff | Không tự gửi liên tục |
| Điều kiện rời queue | Retry thành công, hết retry hoặc chuyển DLQ | Có quyết định replay, suppress hoặc archive |
| Người chịu trách nhiệm | Worker tự động | Nhóm vận hành hoặc quy trình replay được phê duyệt |
| Thông tin cần giữ | Attempt, thời điểm retry, lỗi | Toàn bộ lịch sử delivery, lỗi, audit và quyết định xử lý |

Không dùng DLQ làm một retry queue không giới hạn. Nếu worker cứ lấy DLQ rồi gửi lại theo lịch, poison message sẽ quay vòng và tiếp tục gây tải. Replay phải là một hành động riêng có điều kiện và được ghi nhận.

## 8. Phân loại lỗi bằng Java

Nên chuẩn hóa lỗi từ Slack adapter trước khi quyết định retry hoặc DLQ. Không để mỗi worker tự so sánh chuỗi exception theo cách khác nhau.

Ví dụ enum và kết quả:

```java
public enum DeliveryFailureKind {
    RATE_LIMITED,
    TRANSIENT,
    PERMANENT_AUTH,
    PERMANENT_PERMISSION,
    INVALID_PAYLOAD,
    INVALID_RECIPIENT,
    UNKNOWN_OUTCOME
}

public record DeliveryFailure(
    DeliveryFailureKind kind,
    String code,
    Integer httpStatus,
    Long retryAfterSeconds,
    String requestId,
    String safeMessage
) {}
```

`safeMessage` chỉ chứa thông tin đã lọc, không chứa token, webhook URL hoặc raw payload nhạy cảm. Với Web API, adapter kiểm tra `ok` và `error`; với HTTP 429, lấy `Retry-After` từ response header; với lỗi mạng, adapter phân loại dựa trên giai đoạn request nếu HTTP client cung cấp thông tin đó.

Chính sách quyết định có thể được biểu diễn riêng:

```java
public enum DeliveryAction {
    MARK_SENT,
    RETRY_AT,
    MOVE_TO_DLQ,
    MARK_UNKNOWN,
    SUPPRESS
}

public record DeliveryDecision(
    DeliveryAction action,
    java.time.Instant nextAttemptAt,
    String reasonCode
) {}
```

Ví dụ quy tắc:

```java
public DeliveryDecision decide(
    DeliveryFailure failure,
    int attempt,
    java.time.Instant now
) {
    return switch (failure.kind()) {
        case RATE_LIMITED -> {
            Long retryAfter = failure.retryAfterSeconds();
            if (retryAfter == null || retryAfter < 0) {
                throw new IllegalStateException("HTTP 429 thiếu Retry-After hợp lệ");
            }
            yield new DeliveryDecision(
                DeliveryAction.RETRY_AT,
                now.plusSeconds(retryAfter),
                "SLACK_RATE_LIMIT"
            );
        }
        case TRANSIENT -> attempt < 5
            ? new DeliveryDecision(
                DeliveryAction.RETRY_AT,
                now.plusSeconds(backoffSeconds(attempt)),
                "TRANSIENT_RETRY"
            )
            : new DeliveryDecision(DeliveryAction.MOVE_TO_DLQ, null, "RETRY_EXHAUSTED");
        case PERMANENT_AUTH, PERMANENT_PERMISSION, INVALID_PAYLOAD, INVALID_RECIPIENT ->
            new DeliveryDecision(DeliveryAction.MOVE_TO_DLQ, null, failure.code());
        case UNKNOWN_OUTCOME ->
            new DeliveryDecision(DeliveryAction.MARK_UNKNOWN, null, "OUTCOME_UNCERTAIN");
    };
}

private long backoffSeconds(int attempt) {
    return Math.min(300, 1L << Math.min(attempt, 8));
}
```

Đây là ví dụ đơn giản để minh họa phân loại, chưa bao gồm jitter và giới hạn tuổi delivery. Với HTTP 429, adapter phải đọc `Retry-After`; nếu header thiếu hoặc không hợp lệ, cần ghi nhận lỗi adapter và áp dụng chính sách dự phòng đã định nghĩa rõ, không âm thầm đoán một thời gian chờ. Backoff cho lỗi tạm thời nên thêm jitter. Với `UNKNOWN_OUTCOME`, không dùng retry thông thường cho tới khi đã đánh giá khả năng Slack đã tạo message.

## 9. Lưu trạng thái delivery theo từng người nhận

Một event có thể gửi tới nhiều channel hoặc nhiều workspace. Nếu tất cả đích được gộp thành một delivery, một channel lỗi có thể khiến hệ thống gửi lại cả những channel đã nhận thành công.

Hãy tạo một delivery riêng cho mỗi đích nhận:

| event_id | delivery_id | recipient | trạng thái |
|---|---|---|---|
| `evt-901` | `del-901-a` | `payments-on-call` | `SENT` |
| `evt-901` | `del-901-b` | `support-on-call` | `DEAD_LETTERED` |
| `evt-901` | `del-901-c` | `engineering-digest` | `RETRY_WAIT` |

Khi replay `del-901-b`, chỉ đích đó được gửi lại. Không gửi lại `del-901-a` vì nó đã thành công. Delivery ID duy nhất giúp audit từng đích; event ID liên kết các delivery cùng nguồn nghiệp vụ.

Nếu recipient mapping thay đổi sau lần gửi lỗi, cần quyết định rõ replay dùng channel ID cũ hay resolve recipient key sang channel mới. Đây là quyết định định tuyến có ảnh hưởng tới người nhận. Không tự chuyển sang channel mới chỉ vì mapping hiện tại khác; ghi nhận đích cũ và yêu cầu xác nhận nếu việc đổi đích có thể làm lộ thông tin hoặc thay đổi nhóm chịu trách nhiệm.

## 10. Cách ly payload lỗi và quản lý phiên bản

Payload có thể trở nên không hợp lệ sau khi thay đổi formatter, schema Block Kit hoặc dữ liệu nguồn. DLQ cần lưu phiên bản đã tạo payload để đội phát triển có thể tái hiện lỗi.

Nên lưu các metadata sau:

- `schemaVersion`: cấu trúc event/payload.
- `formatterVersion`: phiên bản formatter hoặc template.
- `payloadHash`: hash nội dung serialize.
- `createdAt`: thời điểm payload được tạo.
- `validationErrors`: danh sách mã lỗi validation đã lọc.
- `sourceEventRef`: tham chiếu tới event gốc nếu cần tạo payload mới.

Có hai cách xử lý khi sửa payload:

1. **Replay nguyên payload:** dùng đúng snapshot đã lưu. Chỉ phù hợp khi payload vốn hợp lệ và lỗi trước đó nằm ở hạ tầng hoặc quyền đã được sửa.
2. **Rebuild từ event gốc:** chạy formatter phiên bản mới để tạo payload đã sửa. Cần ghi nhận phiên bản mới, hash mới và mối liên hệ với delivery cũ.

Không âm thầm ghi đè payload gốc trong DLQ. Giữ snapshot ban đầu để audit và so sánh. Nếu cần rebuild, tạo một replay record mới tham chiếu delivery gốc, ghi rõ lý do, actor và formatter version. Kiểm tra nội dung mới trước khi gửi, nhất là khi event đã cũ hoặc recipient mapping đã thay đổi.

## 11. Điều kiện cần có trước khi replay

Replay không đơn thuần là bấm nút “gửi lại”. Trước khi phát lại, cần xác nhận:

1. **Nguyên nhân đã được xử lý:** token hợp lệ, scope đúng, bot có quyền channel hoặc formatter đã được sửa.
2. **Payload hợp lệ:** JSON/Block Kit qua validation, đúng schema version và không chứa secret.
3. **Sự kiện còn hữu ích:** ticket/incident chưa đóng hoặc thông báo vẫn có giá trị; nếu hết hạn thì suppress.
4. **Người nhận còn đúng:** workspace và channel đã được xác minh; nếu đổi đích, có quyết định rõ ràng.
5. **Không có delivery thành công trước đó:** kiểm tra trạng thái và kết quả chưa xác định để giảm nguy cơ trùng.
6. **Có ngân sách gửi:** replay vẫn đi qua rate limiter, queue và chính sách concurrency như delivery mới.
7. **Có audit:** lưu người yêu cầu, người phê duyệt nếu cần, thời điểm, lý do và replay ID.
8. **Có giới hạn:** replay theo batch nhỏ, có thể dừng, không tạo vòng lặp DLQ tự động.

Không replay một payload chỉ vì đã sửa code. Cần xác định delivery cũ có còn đúng về nghiệp vụ hay không. Một cảnh báo “deployment đang chạy” sau khi deployment đã hoàn tất có thể gây nhiễu nếu phát lại nhiều phút sau đó.

## 12. Idempotency và nguy cơ gửi trùng

Slack `chat.postMessage` không nên được xem là idempotent chỉ vì ứng dụng gửi `eventId` trong nội dung hoặc metadata. Nếu Slack đã tạo message nhưng response bị mất, một lần retry có thể tạo message thứ hai. Idempotency key trong database giúp ngăn tạo nhiều delivery nội bộ cho cùng event/recipient, nhưng không tự bảo đảm Slack chỉ tạo một message.

Các biện pháp giảm trùng:

- Tạo unique key cho `(event_id, workspace_key, recipient_key, notification_type)` theo quy tắc nghiệp vụ.
- Dùng trạng thái `IN_FLIGHT` có lease để tránh hai worker cùng gửi một delivery.
- Lưu response `channel` và `ts` ngay khi nhận được xác nhận thành công.
- Khi timeout sau khi gửi, chuyển `UNKNOWN` và đối soát trước khi replay.
- Nếu nghiệp vụ cho phép, dùng một message gốc và `chat.update` để cập nhật trạng thái thay vì gửi nhiều message mới.
- Giữ `replay_id` riêng để phân biệt lần phát lại với delivery ban đầu.

Nếu không thể xác minh message đã tồn tại, người vận hành cần quyết định chấp nhận khả năng trùng hay bỏ qua lần phát lại. Quyết định phải dựa trên mức độ quan trọng của cảnh báo và hậu quả khi gửi thiếu so với gửi trùng.

## 13. Thiết kế replay service trong Spring

Replay service nên tạo yêu cầu phát lại mới có audit, thay vì cho phép sửa trực tiếp record DLQ rồi xóa lịch sử. Ví dụ mô hình:

```java
public record ReplayRequest(
    String deadLetterId,
    String requestedBy,
    String reason,
    boolean rebuildPayload,
    String approvedRecipientKey
) {}

public record ReplayRecord(
    String replayId,
    String originalDeliveryId,
    String newDeliveryId,
    String requestedBy,
    String reason,
    java.time.Instant requestedAt,
    String status
) {}
```

Service cần kiểm tra quyền của người yêu cầu, trạng thái DLQ, điều kiện replay và recipient được phê duyệt. Sau đó tạo delivery mới hoặc một replay attempt liên kết với delivery gốc, lưu audit, rồi publish vào queue qua outbox.

Ví dụ luồng service:

```java
@Service
public class SlackDeadLetterReplayService {
    private final DeadLetterRepository deadLetters;
    private final DeliveryRepository deliveries;
    private final ReplayAuditRepository audits;
    private final PayloadValidator validator;
    private final OutboxPublisher outbox;

    public ReplayRecord replay(ReplayRequest request) {
        DeadLetterRecord dead = deadLetters.findRequired(request.deadLetterId());
        validateReplayPermission(request.requestedBy(), dead);
        validateStillRelevant(dead);

        SlackDelivery delivery = rebuildOrCopy(request, dead);
        validator.validate(delivery);
        validateRecipient(request, dead, delivery);

        ReplayRecord replay = audits.create(request, dead, delivery);
        deliveries.savePendingReplay(delivery, replay.replayId());
        outbox.publishDelivery(delivery.deliveryId());
        return replay;
    }

    private void validateReplayPermission(String actor, DeadLetterRecord dead) {
        // Kiểm tra role/quyền vận hành và phạm vi workspace.
    }

    private void validateStillRelevant(DeadLetterRecord dead) {
        // Kiểm tra TTL, trạng thái incident/ticket và chính sách suppression.
    }

    private SlackDelivery rebuildOrCopy(ReplayRequest request, DeadLetterRecord dead) {
        // Copy snapshot hoặc rebuild từ event gốc; không sửa snapshot cũ.
        return null;
    }

    private void validateRecipient(
        ReplayRequest request,
        DeadLetterRecord dead,
        SlackDelivery delivery
    ) {
        // Xác minh đích cũ hoặc đích mới đã được phê duyệt.
    }
}
```

Các method nội bộ trong ví dụ là placeholder để thể hiện các bước kiểm soát. Không giữ transaction database mở trong lúc gọi Slack. Việc tạo replay audit, delivery mới và outbox event nên nằm trong transaction ngắn; worker gửi sau khi transaction commit.

## 14. Replay phải đi qua cùng pipeline gửi

Không gửi trực tiếp từ màn hình DLQ bằng một HTTP call riêng. Delivery được replay cần quay lại pipeline chuẩn để vẫn áp dụng:

- Recipient allowlist và workspace mapping.
- Kiểm tra payload/schema và chính sách nội dung.
- Rate limiter phân tán theo workspace/method/channel.
- Queue và concurrency limit.
- Timeout, retry, phân loại lỗi và DLQ lần tiếp theo.
- Lưu kết quả `channel`, `ts`, permalink hoặc metadata cần thiết.
- Metrics và audit.

Nếu replay bỏ qua rate limiter, một đợt phát lại lớn có thể tạo burst và khiến Slack trả 429. Nếu replay bỏ qua validation, payload lỗi có thể quay lại DLQ ngay lập tức. Nếu replay bỏ qua recipient check, dữ liệu có thể được gửi tới channel không còn phù hợp.

Replay cũng cần giới hạn batch và tốc độ. Ví dụ, người vận hành chọn 20 delivery thuộc cùng một nhóm lỗi, hệ thống hiển thị preview, sau khi xác nhận mới tạo replay request và đưa vào queue theo tốc độ bình thường. Không cung cấp thao tác “replay all” không giới hạn cho DLQ lớn.

## 15. Retention, archive và quyền truy cập DLQ

DLQ có thể chứa payload, mã khách hàng, đường dẫn nội bộ và thông tin lỗi. Nó cần được bảo vệ tương tự dữ liệu notification ban đầu.

- Chỉ cấp quyền đọc payload cho nhóm vận hành/phát triển cần điều tra.
- Phân biệt quyền xem metadata với quyền xem nội dung đầy đủ.
- Mã hóa payload nhạy cảm và không lưu secret trong record.
- Đặt retention theo loại dữ liệu và chính sách tổ chức.
- Archive hoặc xóa record hết hạn theo lịch có audit.
- Ghi nhận mọi thao tác xem payload, replay, suppress, export hoặc delete nếu yêu cầu kiểm soát nội bộ.
- Không giữ DLQ vô thời hạn mà không có kế hoạch dung lượng.

Khi retention hết hạn, có thể giữ metadata tối thiểu phục vụ audit theo chính sách và xóa payload nhạy cảm. Không xóa record đang được điều tra hoặc đang có replay pending. Trước khi xóa, kiểm tra trạng thái và liên kết tới ticket/incident.

## 16. Monitoring và cảnh báo DLQ

DLQ cần được quan sát như một phần của độ tin cậy giao nhận, không chỉ là nơi chứa lỗi.

Metric hữu ích:

- Số delivery mới vào DLQ theo error class và method.
- Số lượng DLQ hiện tại và tuổi của record cũ nhất.
- Tỷ lệ delivery vào DLQ trên tổng số delivery.
- Số retry trung bình và tỷ lệ retry thành công.
- Số delivery `UNKNOWN` chưa đối soát.
- Số replay được yêu cầu, thành công, thất bại và bị từ chối.
- Số delivery bị suppress do hết hạn.
- Backlog retry và độ trễ từ lúc event được tạo tới lúc gửi.

Alert nên phản ánh mức độ ảnh hưởng. Một record payload sai trong môi trường thử nghiệm không nhất thiết cần paging; nhiều cảnh báo production vào DLQ do `invalid_auth` hoặc `missing_scope` cần được báo ngay cho nhóm sở hữu tích hợp. Dùng label có cardinality thấp như workspace tier, method và error class; không dùng event ID, channel ID hoặc raw message làm metric label.

Log có cấu trúc nên ghi `deliveryId`, `eventId`, `deadLetterId`, `errorCode`, `attemptCount`, `workspaceKey`, `recipientKey` và `replayId` khi có. Không log bot token, webhook URL, raw Authorization header hoặc payload chưa được lọc.

## 17. Kiểm thử retry, DLQ và replay

Kiểm thử cần chứng minh rằng lỗi đúng loại được đưa đúng luồng và replay không bỏ qua kiểm soát.

**Test phân loại lỗi:** mô phỏng 429, 5xx, `missing_scope`, `not_in_channel`, `invalid_blocks`, timeout trước gửi và timeout sau gửi. Xác nhận từng loại có action phù hợp.

**Test retry bounded:** xác nhận attempt count và tuổi delivery không vượt chính sách; hết ngân sách thì tạo DLQ record đúng một lần.

**Test cách ly payload:** payload sai schema không gọi Slack; record DLQ giữ schema version, formatter version, payload hash và lỗi validation.

**Test chuyển trạng thái nguyên tử:** mô phỏng crash khi chuyển từ queue sang DLQ. Xác nhận không mất delivery và không tạo nhiều DLQ record cho cùng lần cách ly.

**Test UNKNOWN:** giả lập timeout sau khi request có thể đã được gửi; xác nhận hệ thống không tự replay như một lỗi mạng thông thường.

**Test replay:** người không có quyền bị từ chối; payload phải validate; recipient phải được xác minh; replay có audit và đi qua limiter/queue chuẩn.

**Test fan-out:** một event gửi tới nhiều recipient, một delivery vào DLQ không làm gửi lại những delivery đã `SENT`.

**Test retention:** record hết hạn được archive/xóa theo chính sách; record đang replay hoặc điều tra không bị xóa ngoài ý muốn.

| Kịch bản | Kết quả mong đợi |
|---|---|
| HTTP 429 có `Retry-After` | Retry được lên lịch sau thời điểm Slack yêu cầu |
| HTTP 5xx hết retry | Delivery được chuyển DLQ |
| `missing_scope` | Dừng retry tự động và cách ly |
| Payload Block Kit không hợp lệ | Không gọi Slack; lưu lỗi validation trong DLQ |
| Timeout sau khi có thể đã gửi | Trạng thái `UNKNOWN`, chờ đối soát |
| Một recipient thất bại trong fan-out | Chỉ delivery đó bị cách ly |
| Replay khi channel mapping chưa xác minh | Từ chối replay |
| Replay payload mới | Lưu formatter version/hash mới và liên kết delivery gốc |
| Replay batch lớn | Bị giới hạn theo batch/concurrency/rate policy |
| Worker crash trong lúc chuyển DLQ | Không mất record, không tạo bản ghi trùng không kiểm soát |

## 18. Ví dụ tổng hợp: payload cảnh báo bị Slack từ chối

Giả sử ứng dụng nhận `PaymentFailed`, tạo Block Kit nhưng formatter đưa vào `section.fields` nhiều phần tử hơn giới hạn. Validator trước khi gửi phát hiện lỗi và gắn mã `PAYLOAD_SCHEMA_INVALID`; delivery được lưu vào DLQ mà không gọi Slack. Bản ghi giữ `eventId`, recipient key, schema version, formatter version, payload hash và lỗi validation.

Nhóm phát triển sửa formatter để chỉ hiển thị các trường quan trọng và đưa dữ liệu còn lại vào trang chi tiết. Họ tạo payload mới từ event gốc, chạy validation và xác nhận recipient `payments-on-call` vẫn là đích hợp lệ. Người vận hành có quyền yêu cầu replay với lý do và mã thay đổi. Hệ thống tạo replay ID mới, lưu audit và delivery mới, rồi publish qua outbox.

Worker lấy delivery replay, kiểm tra rate limiter theo workspace/channel, gọi `chat.postMessage` và nhận `ok: true`, `channel` cùng `ts`. Delivery mới chuyển `SENT`; DLQ record ban đầu vẫn giữ lịch sử lỗi và được đánh dấu đã xử lý. Nếu Slack lại trả `invalid_blocks`, delivery mới được cách ly với lỗi mới; hệ thống không tự quay vòng replay.

Một trường hợp khác là `chat.postMessage` timeout sau khi request đã có thể tới Slack. Delivery chuyển `UNKNOWN`, không được replay ngay. Nhóm vận hành đối soát theo dữ liệu sẵn có hoặc quyết định theo chính sách chấp nhận rủi ro trùng. Cách xử lý này giữ rõ sự khác nhau giữa “chắc chắn chưa gửi”, “đã gửi thành công” và “chưa biết Slack đã tạo message hay chưa”.

DLQ chỉ phát huy tác dụng khi đi cùng retry có giới hạn, trạng thái delivery bền vững, phân loại lỗi và replay có audit. Với thiết kế đó, hệ thống Java/Spring có thể cách ly poison payload, giữ queue chính thông suốt, phục hồi lỗi sau khi sửa nguyên nhân và hạn chế gửi trùng hoặc gửi cảnh báo đã hết giá trị.
