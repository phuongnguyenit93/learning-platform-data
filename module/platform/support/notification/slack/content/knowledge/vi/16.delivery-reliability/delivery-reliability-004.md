# Giới hạn của chống lặp cục bộ khi chưa lưu được kết quả gửi

## Chống lặp cục bộ không chứng minh Slack chưa nhận thông điệp

Một bộ gửi Slack trong ứng dụng Java/Spring thường dùng event ID, `ConcurrentHashMap`, lock hoặc một cờ `sending` để tránh xử lý cùng một sự kiện nhiều lần. Các cơ chế này hữu ích khi hai luồng trong cùng tiến trình cùng nhận một sự kiện. Tuy nhiên, chúng không giải quyết được tình huống khó nhất: Slack đã tạo thông điệp nhưng ứng dụng chưa lưu được kết quả gửi vào database.

Giả sử ứng dụng nhận sự kiện `ticket.escalated`, gọi `chat.postMessage` và Slack đã đăng cảnh báo. Ngay sau đó, kết nối bị timeout hoặc tiến trình dừng trước khi lưu `channel` và `ts`. Khi khởi động lại, database vẫn có thể cho thấy lần gửi đang xử lý hoặc chưa hoàn tất. Nếu worker gửi lại ngay, channel có thể xuất hiện hai cảnh báo cho cùng một sự kiện.

Vấn đề này xuất phát từ việc có hai hệ thống độc lập cùng tham gia một thao tác:

- Database của ứng dụng lưu ý định gửi, trạng thái và kết quả.
- Slack thực hiện side effect bên ngoài là tạo message.

Không có một transaction ACID chung bao trùm cả database và Slack Web API. Vì vậy, việc chống lặp trong bộ nhớ hoặc chỉ ghi một cờ trước khi gọi Slack không thể tự bảo đảm exactly-once.

```mermaid
sequenceDiagram
    participant W as Worker Java/Spring
    participant DB as Database
    participant S as Slack API
    W->>DB: Ghi trạng thái SENDING
    DB-->>W: Commit thành công
    W->>S: chat.postMessage
    S-->>W: Đăng message và trả ok=true
    Note over W,DB: Tiến trình dừng hoặc DB lỗi trước khi lưu kết quả
    W->>DB: Không lưu được channel và ts
    Note over DB: Bản ghi vẫn SENDING hoặc kết quả chưa xác định
    W->>S: Worker phục hồi có thể gửi lại
    S-->>W: Có nguy cơ tạo message trùng
```

## Cửa sổ lỗi giữa Slack và database

Hãy chia một lần gửi thành các mốc để xác định điều gì đã biết và điều gì chưa biết.

| Mốc | Điều đã xảy ra | Cách hiểu trạng thái |
|---|---|---|
| 1. Lưu ý định gửi | Database đã lưu event và delivery record | Có thể phục hồi công việc sau restart |
| 2. Claim công việc | Worker đánh dấu `SENDING` hoặc lấy lease | Một worker đang chịu trách nhiệm xử lý |
| 3. Gửi request | Worker bắt đầu gọi Slack | Chưa thể kết luận Slack đã tạo message |
| 4. Slack chấp nhận | Slack tạo message và có thể trả `ok=true` | Side effect bên ngoài đã xảy ra |
| 5. Lưu kết quả | Database commit `SENT`, `channel` và `ts` | Ứng dụng biết message nào đã được tạo |

Rủi ro nằm giữa mốc 3 và mốc 5. Có nhiều biến thể:

- **Lỗi trước khi request rời client:** nếu xác định chắc chắn chưa gửi, có thể lên lịch thử lại.
- **Slack trả `ok=false`:** ứng dụng có phản hồi rõ ràng rằng method không thực hiện thành công; phân loại mã lỗi để sửa quyền, đích, payload hoặc retry đúng trường hợp.
- **Slack trả `ok=true`, database commit thành công:** ghi nhận `SENT` và lưu `channel`/`ts`.
- **Slack trả `ok=true`, nhưng database không ghi được kết quả:** message đã tồn tại, trong khi trạng thái local chưa phản ánh điều đó.
- **Timeout hoặc connection reset:** ứng dụng không biết Slack đã nhận request, xử lý request hay trả response bị mất.
- **Tiến trình dừng khi trạng thái là `SENDING`:** khi lease hết hạn, hệ thống không thể suy ra rằng request chưa được gửi. Worker cũ có thể đã gửi xong trước khi dừng.

Không được biến mọi `SENDING` quá hạn thành `PENDING` rồi gửi lại ngay. Một bản ghi cũ có thể đại diện cho side effect đã hoàn tất ở Slack. Hãy chuyển nó sang trạng thái cần đối soát, thường là `UNKNOWN`, rồi áp dụng chính sách phục hồi.

### `UNKNOWN` khác với `FAILED`

`FAILED` nên dùng khi ứng dụng có bằng chứng thao tác không thành công hoặc không thể tiếp tục nếu chưa sửa cấu hình. `UNKNOWN` nghĩa là chưa biết side effect đã xảy ra hay chưa.

Ví dụ, `missing_scope` hoặc `not_in_channel` trong response `ok=false` là lỗi có nguyên nhân rõ ràng. Timeout sau khi request đã gửi là kết quả chưa xác định. Hai trường hợp không nên dùng chung một nhánh retry.

## Giới hạn của `ConcurrentHashMap` và lock trong JVM

Một cách chống lặp thường gặp là lưu event ID trong map:

```java
private final Set<String> inFlight = ConcurrentHashMap.newKeySet();

public void sendOnce(SupportAlert alert) {
    if (!inFlight.add(alert.eventId())) {
        return;
    }

    try {
        slackGateway.send(alert);
    } finally {
        inFlight.remove(alert.eventId());
    }
}
```

Đoạn code chỉ minh họa khóa các lần xử lý đang chạy trong một JVM. Nó có một số giới hạn:

1. **Mất trạng thái khi restart:** map nằm trong bộ nhớ; khi tiến trình khởi động lại, mọi event ID đã ghi nhận đều biến mất.
2. **Không chia sẻ giữa nhiều instance:** hai pod hoặc hai JVM có hai map độc lập và có thể cùng gửi một event.
3. **Không lưu kết quả gửi:** `finally` xóa key dù Slack đã gửi thành công hay thất bại; map không thể giúp phục hồi `channel`, `ts` hoặc trạng thái sau crash.
4. **Không xử lý được khoảng trống side effect:** nếu Slack đã tạo message nhưng process dừng trước khi lưu kết quả, map không còn dữ liệu để chứng minh điều đó.
5. **Có thể chặn nhầm hoặc bỏ qua sự kiện:** nếu giữ key quá lâu, một sự kiện mới hợp lệ có thể bị xem là trùng; nếu xóa key quá sớm, request lặp có thể chạy song song.

Map có TTL hoặc cache local cũng có cùng giới hạn về phạm vi và độ bền. Nó phù hợp để giảm tải hoặc giảm cạnh tranh trong một instance, nhưng chỉ nên là lớp tối ưu hóa. Không dùng nó làm nguồn sự thật về trạng thái gửi.

### Distributed lock cũng không tạo exactly-once

Redis lock hoặc database advisory lock có thể giúp nhiều worker không cùng claim một delivery trong cùng thời điểm. Tuy nhiên, lock chỉ kiểm soát quyền thực thi trong một khoảng thời gian; nó không biến lời gọi Slack và cập nhật database thành một giao dịch nguyên tử.

Ví dụ, worker A lấy lease rồi gọi Slack. Request bị chậm lâu hơn thời hạn lease. Worker B thấy lease hết hạn và claim lại. Cả hai có thể gửi message nếu worker A vẫn đang chạy hoặc request đầu tiên đã được Slack nhận. Fencing token có thể ngăn worker cũ ghi đè trạng thái database của worker mới, nhưng không thể thu hồi một HTTP request đã tới Slack.

Vì vậy, lock cần đi cùng lease có thời hạn, claim nguyên tử và xử lý `UNKNOWN`. Dù dùng Redis, database lock hay queue consumer group, khoảng trống giữa side effect bên ngoài và lưu kết quả vẫn tồn tại.

## Phân biệt chống trùng sự kiện với chống trùng side effect

Hai mục tiêu này thường bị nhầm lẫn:

| Mục tiêu | Cơ chế có thể hỗ trợ | Giới hạn |
|---|---|---|
| Không tạo nhiều delivery record cho cùng event | Unique constraint trên khóa nghiệp vụ | Không ngăn worker gọi Slack nhiều lần từ một record |
| Không cho hai worker xử lý cùng delivery đồng thời | Atomic claim, lease hoặc lock | Không giải quyết crash sau khi Slack đã tạo message |
| Không gửi lại sau khi đã lưu `SENT` | Đọc trạng thái bền vững trước khi gửi | Nếu không lưu được `SENT`, hệ thống vẫn có khoảng trống |
| Không tạo hai message ở Slack | API idempotency được nhà cung cấp bảo đảm hoặc reconciliation đáng tin cậy | Không thể suy ra từ local event ID hoặc lock đơn thuần |

Một unique key tốt có thể gồm `workspace_id`, `event_id`, loại thông báo và đích gửi. Khóa này ngăn cùng một sự kiện tạo nhiều delivery record ngoài ý muốn. Nhưng khi worker đọc một record và gọi Slack hai lần, unique constraint vẫn chỉ thấy một record; nó không ngăn Slack tạo hai message.

Không coi nội dung text là idempotency key. Hai sự kiện khác nhau có thể tạo nội dung giống nhau; một sự kiện được cập nhật có thể tạo nội dung khác nhưng vẫn là cùng delivery. Hãy dùng event ID ổn định từ hệ thống nguồn và xác định rõ phiên bản hoặc loại thông báo trong khóa.

## Lưu delivery bền vững trước khi gọi Slack

Với cảnh báo cần phục hồi sau restart, hãy lưu ý định gửi trong database bằng transactional outbox hoặc một bảng delivery bền vững. Việc ghi outbox nên cùng transaction với thay đổi nghiệp vụ nguồn để tránh trường hợp nghiệp vụ đã commit nhưng sự kiện gửi không được lưu.

Một schema minh họa:

```sql
CREATE TABLE slack_delivery (
    id                 UUID PRIMARY KEY,
    workspace_id       VARCHAR(64) NOT NULL,
    event_id           VARCHAR(128) NOT NULL,
    notification_kind  VARCHAR(64) NOT NULL,
    destination_key    VARCHAR(64) NOT NULL,
    status             VARCHAR(24) NOT NULL,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    lease_owner        VARCHAR(128),
    lease_until        TIMESTAMP,
    next_attempt_at    TIMESTAMP,
    slack_channel_id   VARCHAR(64),
    slack_message_ts   VARCHAR(32),
    last_error_code    VARCHAR(128),
    created_at         TIMESTAMP NOT NULL,
    updated_at         TIMESTAMP NOT NULL,
    UNIQUE (workspace_id, event_id, notification_kind, destination_key)
);
```

Đây là schema khái niệm; kiểu UUID, timestamp, cú pháp unique constraint và cách xử lý giá trị null cần điều chỉnh theo database. `destination_key` là khóa cấu hình nội bộ của đích, còn `slack_channel_id` lưu ID Slack thực tế sau khi xác nhận gửi.

Các trạng thái nên biểu diễn rõ vòng đời:

| Trạng thái | Ý nghĩa |
|---|---|
| `PENDING` | Delivery đã lưu, sẵn sàng được worker claim |
| `SENDING` | Worker đã claim và đang thực hiện lần gửi |
| `SENT` | Slack xác nhận `ok=true` và kết quả đã được lưu bền vững |
| `RETRY_WAIT` | Lỗi đã được phân loại là có thể thử lại, chờ tới `next_attempt_at` |
| `FAILED_PERMANENT` | Cần sửa quyền, cấu hình hoặc payload trước khi xử lý tiếp |
| `UNKNOWN` | Không xác định được Slack đã thực hiện side effect hay chưa |

Không giữ transaction database mở trong lúc gọi Slack. Worker nên claim delivery trong một transaction ngắn, commit lease, gọi Slack ngoài transaction, rồi mở transaction khác để lưu kết quả. Cách này tránh giữ lock database trong thời gian chờ mạng, nhưng vẫn cần xử lý trường hợp process dừng sau API call và trước transaction ghi `SENT`.

### Claim công việc một cách nguyên tử

Worker phải claim bằng một thao tác database có điều kiện, không chỉ đọc `PENDING` rồi cập nhật ở hai câu lệnh không khóa. Có thể dùng `UPDATE ... WHERE status = 'PENDING'` và kiểm tra số dòng được cập nhật, hoặc cơ chế `SELECT ... FOR UPDATE SKIP LOCKED` tùy database.

Ví dụ minh họa claim:

```sql
UPDATE slack_delivery
SET status = 'SENDING',
    lease_owner = :worker_id,
    lease_until = :lease_until,
    attempt_count = attempt_count + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE id = :delivery_id
  AND status IN ('PENDING', 'RETRY_WAIT')
  AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP);
```

Chỉ worker nhận được `rows_updated = 1` mới được tiếp tục gửi. Trong hệ thống có nhiều worker, có thể bổ sung điều kiện lease hết hạn, fencing/version hoặc câu lệnh claim phù hợp với database để tránh hai worker cùng sở hữu delivery.

Lease hết hạn không chứng minh worker trước chưa gửi. Một tiến trình phục hồi nên chuyển delivery `SENDING` quá hạn sang `UNKNOWN` hoặc trạng thái cần đối soát, không tự động chuyển thẳng về `PENDING`.

## Vì sao transactional outbox vẫn không bảo đảm exactly-once tới Slack

Transactional outbox giải quyết một vấn đề quan trọng: sự kiện nghiệp vụ và ý định gửi được lưu cùng transaction database. Nếu ứng dụng dừng trước khi worker xử lý, outbox vẫn còn và worker có thể tiếp tục sau restart.

Nhưng outbox thường cung cấp ngữ nghĩa **at-least-once** cho việc gọi bên ngoài:

1. Worker đọc outbox và gửi request tới Slack.
2. Slack tạo message.
3. Worker dừng trước khi đánh dấu outbox là `SENT`.
4. Sau restart, outbox vẫn chưa hoàn tất nên worker có thể gửi lại.

Outbox làm giảm nguy cơ mất sự kiện và tạo nơi quản lý retry; nó không tự loại bỏ cửa sổ lỗi giữa Slack và database. Exactly-once side effect cần một hợp đồng idempotency ở phía nhận hoặc một cơ chế reconciliation đủ tin cậy để xác định message đã được tạo.

### Reconciliation sau trạng thái `UNKNOWN`

Nếu Slack có thể đã nhận request nhưng ứng dụng không lưu được `ts`, cần một quy trình đối soát trước khi quyết định gửi lại:

- Dùng workspace và channel dự kiến để giới hạn phạm vi tìm kiếm.
- Dùng một correlation reference ổn định, không nhạy cảm, gắn với sự kiện nguồn. Có thể đặt trong nội dung hiển thị hoặc metadata nếu API method và cấu hình app hỗ trợ.
- Đối chiếu tác giả, khoảng thời gian, đích, loại thông báo và reference; không chỉ so sánh text vì nhiều message có thể giống nhau.
- Nếu tìm thấy đúng message với độ tin cậy đủ cao, lưu `channel` và `ts`, chuyển delivery sang `SENT`.
- Nếu không tìm thấy, xem xét độ trễ của dữ liệu, quyền đọc, rate limit và khả năng API không trả đủ lịch sử trước khi quyết định retry.
- Nếu không thể xác minh, giữ `UNKNOWN` hoặc chuyển cho chính sách vận hành quyết định giữa nguy cơ mất cảnh báo và nguy cơ gửi trùng.

Việc đọc lịch sử hoặc tìm message cần OAuth scope, membership và quyền phù hợp. Dữ liệu có thể không xuất hiện ngay lập tức, và giới hạn API có thể làm chậm đối soát. Do đó, reconciliation giảm rủi ro nhưng không nên được mô tả như một bảo đảm tuyệt đối nếu nguồn dữ liệu không có hợp đồng nhất quán cần thiết.

Incoming Webhooks thường trả phản hồi đơn giản `ok` và không cung cấp `channel`/`ts` như `chat.postMessage`. Điều đó khiến việc ghép một webhook request bị timeout với message cụ thể khó hơn. Nếu cần cập nhật, xóa hoặc đối soát message theo timestamp, cân nhắc Web API và lưu response thành công.

## Chọn chính sách: at-most-once hay at-least-once

Khi không thể xác định chắc chắn kết quả, hệ thống phải chọn cách xử lý theo mức độ quan trọng của thông báo.

| Chính sách | Cách xử lý `UNKNOWN` | Đánh đổi |
|---|---|---|
| At-most-once | Không gửi lại khi không xác định được request trước đã thành công hay chưa | Giảm nguy cơ trùng, nhưng có thể mất cảnh báo nếu Slack chưa nhận request |
| At-least-once | Gửi lại sau timeout hoặc khi hết lease | Giảm nguy cơ mất cảnh báo, nhưng có thể tạo message trùng |
| Effectively-once | Dùng durable outbox, khóa nghiệp vụ, reconciliation và thao tác xử lý trùng ở downstream | Giảm mạnh xác suất trùng nhưng vẫn phụ thuộc vào khả năng đối soát và hợp đồng API |

Với cảnh báo P1 hoặc sự cố cần người trực nhận biết, tổ chức có thể ưu tiên at-least-once và chấp nhận xử lý duplicate bằng correlation ID hoặc nội dung có version. Với thông báo ít quan trọng, có thể chọn at-most-once để tránh channel bị nhiễu. Quyết định phải được ghi thành chính sách theo loại thông báo, không để mỗi worker tự chọn.

Không tuyên bố exactly-once chỉ vì đã có `ConcurrentHashMap`, Redis lock, unique constraint hoặc transactional outbox. Nếu Slack method không cam kết idempotency cho một request key cụ thể, việc gửi lại vẫn có thể tạo side effect mới.

## Xử lý response Slack theo từng loại

Một bộ gửi đáng tin cậy phải phân biệt phản hồi rõ ràng với kết quả chưa xác định:

| Kết quả | Trạng thái nên lưu | Hướng xử lý |
|---|---|---|
| `chat.postMessage` trả `ok=true`, database commit được | `SENT` | Lưu `channel` và `ts`; không gửi lại delivery đã hoàn tất |
| JSON `ok=false` do `missing_scope`, `not_in_channel`, `channel_not_found` | `FAILED_PERMANENT` hoặc trạng thái chờ cấu hình | Sửa quyền/đích; không retry payload không đổi |
| HTTP 429 kèm `Retry-After` | `RETRY_WAIT` | Chờ đúng thời gian Slack yêu cầu rồi thử lại có giới hạn |
| HTTP 5xx sau khi request đã gửi | `UNKNOWN` hoặc trạng thái retry có đối soát | Đánh giá khả năng Slack đã xử lý trước khi retry |
| Timeout hoặc connection reset sau khi gửi | `UNKNOWN` | Reconcile hoặc áp dụng chính sách at-most/at-least-once đã chọn |
| Lỗi chắc chắn trước khi request được gửi | `RETRY_WAIT` | Retry theo backoff và giới hạn |
| Slack trả `ok=true` nhưng DB không commit được | `UNKNOWN` trong lần phục hồi | Tìm kết quả đã ghi nếu commit thực ra thành công; nếu không, reconcile Slack trước khi gửi lại |

Với HTTP 429, tôn trọng `Retry-After` và không giữ worker bằng `Thread.sleep()`. Với lỗi xác thực hoặc payload, sửa nguyên nhân trước khi gửi lại. Với timeout và lỗi 5xx, không tự giả định rằng Slack chưa tạo message.

## Ví dụ Java/Spring xử lý trạng thái chưa xác định

Gateway nên trả kết quả có ý nghĩa thay vì chỉ `boolean`:

```java
public sealed interface SlackSendOutcome {
    record Sent(String channelId, String messageTs)
        implements SlackSendOutcome {}

    record Retryable(Instant retryAt, String errorCode)
        implements SlackSendOutcome {}

    record PermanentFailure(String errorCode)
        implements SlackSendOutcome {}

    record Unknown(String attemptId, String reason)
        implements SlackSendOutcome {}
}
```

Ví dụ worker:

```java
public void process(Delivery delivery) {
    Claim claim = repository.claim(delivery.id(), workerId);
    if (!claim.acquired()) {
        return;
    }

    String attemptId = UUID.randomUUID().toString();
    try {
        ChatPostMessageResponse response = slackGateway.post(delivery);

        if (response.isOk()) {
            repository.markSent(
                delivery.id(), claim.leaseToken(),
                response.getChannel(), response.getTs(), attemptId
            );
        } else {
            repository.recordApiFailure(
                delivery.id(), claim.leaseToken(), response.getError(), attemptId
            );
        }
    } catch (IOException e) {
        repository.markUnknown(
            delivery.id(), claim.leaseToken(), attemptId, "IO_OUTCOME_UNKNOWN"
        );
    }
}
```

Đây là ví dụ rút gọn về luồng trạng thái. Trong production, cần bắt và phân loại `SlackApiException`, xử lý HTTP 429/`Retry-After`, lỗi khi ghi database và lỗi parse response. Nếu database cũng đang lỗi, `markUnknown` có thể thất bại; lease cùng trạng thái `SENDING` quá hạn phải được bộ phục hồi chuyển sang `UNKNOWN`. `leaseToken` hoặc fencing version giúp ngăn worker cũ ghi đè kết quả của worker mới, nhưng không ngăn Slack đã nhận request cũ.

Không giữ transaction database mở xuyên suốt `slackGateway.post`. Claim và ghi kết quả nên là các transaction ngắn riêng biệt. Nếu `markSent` gặp lỗi kết nối database, trước khi thử gửi lại cần truy vấn record theo delivery ID để xác định transaction commit trước đó có thực sự thất bại hay chỉ mất acknowledgement.

## Đặt correlation reference để hỗ trợ đối soát

Một correlation reference nên ổn định qua mọi lần thử của cùng delivery, ví dụ `evt-7f2a...`. Reference này không phải token, không chứa dữ liệu cá nhân và không cấp quyền truy cập. Có thể lưu nó trong database và gắn vào message theo cách phù hợp với chính sách nội dung.

Nếu đưa reference vào text, hãy chọn một vị trí ít gây nhiễu, chẳng hạn context block hoặc dòng mã tham chiếu nhỏ. Nếu dùng message metadata, xác minh Slack method, schema và quyền truy cập metadata theo tài liệu hiện hành. Không giả định mọi công cụ tìm kiếm message đều truy vấn được metadata.

Khi đối soát, chỉ so khớp event ID là chưa đủ nếu cùng một event cố ý gửi nhiều loại thông báo. Khóa đối soát nên bao gồm workspace, channel, event ID, notification kind và version. Nếu không thể xác định duy nhất một message, không tự động chọn message gần nhất rồi đánh dấu `SENT`.

## Giảm tác hại của duplicate ở tầng nghiệp vụ

Khi chính sách chọn at-least-once, duplicate vẫn có thể xảy ra. Có thể giảm tác hại bằng cách:

- Dùng tiêu đề và reference ổn định để người nhận nhận ra các message thuộc cùng một sự kiện.
- Cập nhật một message hiện có bằng `chat.update` khi đã lưu được `channel`/`ts`, thay vì luôn tạo message mới cho mỗi lần cập nhật trạng thái.
- Đưa các cập nhật tiếp theo vào cùng thread bằng `thread_ts` của message gốc.
- Tránh mention `@here` hoặc `@channel` trong mỗi lần retry; mention diện rộng có thể gây nhiều thông báo đẩy.
- Phân loại loại cảnh báo và mức độ; chỉ gửi lại cảnh báo quan trọng theo chính sách.
- Theo dõi tỷ lệ duplicate và số delivery ở trạng thái `UNKNOWN` để điều chỉnh timeout, lease và quy trình đối soát.

Không thể dùng `chat.update` nếu ứng dụng chưa biết timestamp của message đã tạo. Đây là lý do cần lưu response ngay khi nhận được và có reconciliation khi bước lưu bị gián đoạn.

## Ma trận kiểm thử cho giới hạn chống lặp

Kiểm thử phải tái hiện các điểm dừng giữa side effect Slack và ghi kết quả local, không chỉ kiểm tra hai lời gọi đồng thời trong một JVM.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Hai thread cùng xử lý một event trong một JVM | Local guard có thể giảm xử lý đồng thời; database vẫn là nguồn trạng thái bền vững |
| Hai instance cùng claim một delivery | Chỉ một claim nguyên tử thành công |
| Restart khi delivery còn `PENDING` | Worker khác có thể tiếp tục xử lý |
| Restart khi delivery `SENDING` và chưa gọi Slack | Chuyển sang `UNKNOWN`/đối soát; không suy luận chỉ từ lease |
| Slack tạo message nhưng response bị mất | Ghi `UNKNOWN`; reconcile trước khi quyết định retry |
| Slack trả `ok=true`, DB commit `SENT` thành công | Lần chạy sau thấy `SENT` và không gửi lại |
| Slack trả `ok=true`, DB save thất bại | Không giả định gửi thất bại; phục hồi bằng reconciliation hoặc chính sách đã chọn |
| DB commit thành công nhưng client mất acknowledgement | Đọc lại record theo delivery ID trước khi gọi Slack lần nữa |
| Lease hết hạn trong lúc request cũ còn chạy | Worker mới không được coi lease hết hạn là bằng chứng request cũ chưa tạo side effect |
| Slack trả `ok=false` do quyền | Không retry tự động cùng token/đích |
| Slack trả HTTP 429 | Tôn trọng `Retry-After` và lên lịch retry |
| At-most-once được cấu hình cho loại thông báo | `UNKNOWN` không tự động gửi lại; có metric về nguy cơ bỏ lỡ |
| At-least-once được cấu hình cho cảnh báo quan trọng | Retry theo chính sách; duplicate được nhận diện bằng correlation reference |

Nên dùng test hook hoặc fake gateway để mô phỏng việc Slack đã tạo message nhưng worker ném exception trước khi lưu `SENT`. Với integration test, dùng workspace staging và message thử nghiệm; không cố tình tạo duplicate trong channel production.

## Checklist thiết kế chống lặp

- [ ] Có event ID ổn định và khóa delivery bao gồm workspace, loại thông báo và đích.
- [ ] Lưu ý định gửi bền vững trước khi worker xử lý.
- [ ] Có unique constraint để ngăn tạo delivery record trùng.
- [ ] Worker claim bằng thao tác nguyên tử và lease có thời hạn.
- [ ] Không coi `ConcurrentHashMap` hoặc local lock là nguồn sự thật.
- [ ] Không coi Redis lock hoặc lease là bảo đảm side effect exactly-once.
- [ ] Lưu `SENT`, `channel` và `ts` ngay sau response `ok=true`.
- [ ] Phân biệt `FAILED` với `UNKNOWN`.
- [ ] Worker phục hồi không tự động gửi lại mọi bản ghi `SENDING` quá hạn.
- [ ] Có reconciliation bằng correlation reference khi khả thi.
- [ ] Đã chọn chính sách at-most-once hoặc at-least-once cho từng loại cảnh báo.
- [ ] Tôn trọng `Retry-After`; không retry lỗi quyền hoặc payload không đổi.
- [ ] Có metric cho duplicate, `UNKNOWN`, lease hết hạn và lỗi lưu kết quả.
- [ ] Không ghi token, webhook URL hoặc dữ liệu nhạy cảm vào reference/log.

## Kết luận

Chống lặp cục bộ chỉ giảm xử lý đồng thời trong phạm vi một tiến trình; nó không lưu trạng thái qua restart, không phối hợp giữa nhiều instance và không giải quyết khoảng trống sau khi Slack tạo message nhưng database chưa lưu được kết quả. Unique constraint và transactional outbox bảo vệ ý định gửi, còn lock và lease điều phối worker; không cơ chế nào trong số đó tự bảo đảm exactly-once cho side effect Slack. Hãy lưu delivery bền vững, phân biệt `SENT`, `FAILED` và `UNKNOWN`, đối soát bằng correlation reference khi có thể, rồi chọn rõ at-most-once hoặc at-least-once theo mức độ quan trọng của thông báo.
