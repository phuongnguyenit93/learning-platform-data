# Chống nhấp lặp, thao tác đồng thời và cập nhật trạng thái cũ

Thông báo Slack có thể chứa button để người trực xác nhận đã nhận sự cố, chuyển trạng thái incident, yêu cầu chạy lại tác vụ hoặc đánh dấu đã xử lý. Trong một channel có nhiều người cùng xem, hai người có thể nhấp gần như đồng thời; một người cũng có thể nhấp hai lần vì giao diện chưa phản hồi. Ngoài ra, message có thể đã được cập nhật trên Slack trong khi một người vẫn đang thao tác trên bản hiển thị cũ.

Với hệ thống `SUPPORT_NOTIFICATION_SLACK`, cần xem mỗi lần nhấp là một command có thể được gửi lặp, cạnh tranh với command khác và dựa trên một phiên bản trạng thái cụ thể. Chống nhấp lặp bằng idempotency, bảo vệ chuyển trạng thái bằng compare-and-set/optimistic locking, và chỉ render/publish snapshot mới nhất. Việc cập nhật button trên Slack giúp giao diện rõ ràng hơn, nhưng database mới là nguồn sự thật quyết định thao tác có được chấp nhận hay không.

## 1. Vì sao button có thể được nhấp nhiều lần?

Các tình huống phổ biến:

- Người dùng nhấp hai lần vì Slack chưa kịp hiển thị phản hồi.
- Hai người trực cùng nhấn “Acknowledge” cho một incident.
- Một người nhấn “Resolve” trong khi người khác vừa nhấn “Acknowledge”.
- Slack hoặc thành phần trung gian gửi lại cùng interaction request sau lỗi truyền tải.
- Người dùng mở channel trên nhiều thiết bị và thao tác trên hai bản hiển thị khác nhau.
- Message đã được cập nhật nhưng một client vẫn đang hiển thị button thuộc phiên bản cũ.
- Worker xử lý command chậm; người dùng tưởng lần nhấp đầu chưa được nhận và nhấp lại.

Nếu mỗi request đều gọi thẳng `chat.update` hoặc thực hiện side effect nghiệp vụ, hệ thống có thể xử lý cùng hành động nhiều lần, ghi đè trạng thái mới hoặc hiển thị message lùi về trạng thái cũ. Chỉ disable button sau khi xử lý xong không đủ để ngăn các request đã được gửi gần như đồng thời.

## 2. Phân biệt request trùng, hành động trùng và hành động lỗi thời

Ba trường hợp cần được xử lý riêng:

| Trường hợp | Ví dụ | Cách nhận diện và xử lý |
| --- | --- | --- |
| Request delivery bị lặp | Cùng một interaction payload được gửi lại | Idempotency key ở tầng nhận request; trả lại kết quả đã lưu |
| Hành động nghiệp vụ bị lặp | Người dùng nhấp lại button acknowledge đã dùng | Action token dùng một lần hoặc state transition đã hoàn tất; trả kết quả idempotent |
| Hành động lỗi thời | Button trên message cũ mang version 4 nhưng incident đã ở version 6 | So sánh expected version; từ chối thao tác cũ và trả trạng thái mới nhất |

Một request lặp có thể có cùng dữ liệu tương tác; một cú nhấp lặp của người dùng có thể tạo một interaction mới với timestamp khác. Vì vậy, chỉ deduplicate theo request timestamp không đủ. Ngược lại, chỉ kiểm tra trạng thái `ACKNOWLEDGED` cũng không đủ để phân biệt một request replay với một hành động mới không còn hợp lệ.

Thiết kế vững chắc thường dùng nhiều lớp: idempotency key để loại request delivery trùng, action token một lần để chống dùng lại button, và optimistic locking/state machine để bảo vệ nghiệp vụ trước thao tác đồng thời hoặc lỗi thời.

## 3. Hiểu dữ liệu của Slack Block Kit interaction

Khi người dùng nhấn button trong Block Kit, Slack gửi một interaction payload tới Request URL của ứng dụng. Với `block_actions`, payload thường chứa các thông tin như:

| Trường | Ý nghĩa |
| --- | --- |
| `type` | Loại interaction, thường là `block_actions` cho thao tác button |
| `team.id` | Workspace gửi interaction |
| `user.id` | Slack user thực hiện thao tác |
| `channel.id` | Channel chứa message, nếu có |
| `container.message_ts` hoặc message timestamp tương ứng | Định danh message mà người dùng tương tác |
| `actions[].action_id` | Định danh loại hành động do ứng dụng khai báo |
| `actions[].block_id` | Định danh block chứa action |
| `actions[].value` | Giá trị do ứng dụng gắn vào element khi render |
| `actions[].action_ts` | Thời điểm Slack ghi nhận hành động |
| `trigger_id` | Token ngắn hạn cho một số thao tác tương tác tiếp theo |

Không coi các trường này là trạng thái nghiệp vụ đã được xác thực. `value` và `action_id` là dữ liệu do ứng dụng gửi ra giao diện rồi nhận lại; backend vẫn phải kiểm tra action có tồn tại, thuộc đúng message/incident, còn hạn và người dùng có quyền thực hiện hay không.

`trigger_id` có thời hạn sử dụng ngắn và dành cho một số luồng tương tác Slack như mở modal. Không lưu nó làm định danh idempotency lâu dài và không dựa vào nó để xử lý công việc nền sau khi đã acknowledge request.

## 4. Xác thực request trước khi xử lý action

Request URL nhận interaction cần xác thực chữ ký Slack trước khi tin vào payload. Với signing secret, Slack tạo signature từ timestamp và raw request body. Backend cần:

1. Đọc raw body đúng nguyên trạng trước khi parse form hoặc JSON.
2. Lấy `X-Slack-Request-Timestamp` và `X-Slack-Signature` từ header.
3. Tính signature theo quy tắc Slack bằng signing secret của đúng app.
4. So sánh chữ ký bằng phép so sánh constant-time.
5. Từ chối request có timestamp quá cũ theo cửa sổ chống replay mà ứng dụng cấu hình.
6. Chỉ parse và xử lý payload sau khi chữ ký hợp lệ.

Không xác thực bằng cách chỉ kiểm tra `team.id`, `user.id` hoặc một trường bí mật trong payload. Không log raw body, signing secret, `response_url` hoặc token tương tác vì payload có thể chứa dữ liệu nhạy cảm.

Ví dụ controller ở mức khung:

```java
@RestController
@RequestMapping("/slack/interactions")
public class SlackInteractionController {
    private final SlackRequestVerifier verifier;
    private final SlackInteractionParser parser;
    private final InteractionInbox inbox;

    public SlackInteractionController(
        SlackRequestVerifier verifier,
        SlackInteractionParser parser,
        InteractionInbox inbox
    ) {
        this.verifier = verifier;
        this.parser = parser;
        this.inbox = inbox;
    }

    @PostMapping(consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE)
    public ResponseEntity<Void> handle(
        @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
        @RequestHeader("X-Slack-Signature") String signature,
        @RequestBody String rawBody
    ) {
        verifier.verify(timestamp, signature, rawBody);
        SlackInteractionPayload payload = parser.parseFormPayload(rawBody);
        inbox.acceptIfAbsent(payload);
        return ResponseEntity.ok().build();
    }
}
```

`parseFormPayload` cần giải mã field `payload` của form-urlencoded theo đúng encoding; không parse toàn bộ raw body như JSON. `SlackRequestVerifier` cần kiểm tra timestamp, HMAC và constant-time equality. Đây là ví dụ kiến trúc, không thay thế implementation xác minh chữ ký đã được kiểm thử với signing secret của Slack.

## 5. Acknowledge Slack nhanh, xử lý nghiệp vụ sau đó

Slack yêu cầu endpoint phản hồi interaction trong khoảng thời gian ngắn (thường là 3 giây). Nếu controller gọi database phức tạp, cập nhật nhiều dịch vụ hoặc chờ Slack API khác trước khi trả response, Slack có thể xem request là timeout và người dùng không nhận được phản hồi tương tác đúng lúc.

Một luồng xử lý phù hợp:

1. Xác minh chữ ký và timestamp.
2. Parse payload tối thiểu và kiểm tra cấu trúc.
3. Ghi command vào interaction inbox bền vững bằng transaction ngắn, với idempotency key duy nhất.
4. Trả HTTP 200/acknowledgement cho Slack ngay sau khi ghi nhận thành công.
5. Worker xử lý command bất đồng bộ, kiểm tra quyền, action token và version.
6. Worker ghi thay đổi nghiệp vụ và outbox update trong cùng transaction.
7. Publisher cập nhật message Slack sau commit.

Nếu không thể ghi command bền vững, không nên trả thành công như thể command đã được nhận. Thiết kế endpoint và hạ tầng database để bước nhận command hoàn tất nhanh trong deadline của Slack. Không dùng `@Async` trong bộ nhớ làm nơi duy nhất lưu action sau khi đã trả 200; process restart có thể làm mất công việc.

Với action cần phản hồi ngay, có thể trả response tương tác phù hợp trong giới hạn Slack cho phép, nhưng không chờ tác vụ dài. Nếu xử lý nền, cập nhật message gốc hoặc gửi phản hồi theo cơ chế đã thiết kế sau khi kết quả được commit.

## 6. Tạo idempotency key cho interaction

Idempotency key giúp nhận diện cùng một lần interaction được gửi lại. Một khóa có thể được tạo từ các trường ổn định của payload, ví dụ:

```text
teamId | userId | messageTs | actionTs | actionId
```

Có thể hash chuỗi chuẩn hóa này thành một key ngắn. `action_ts` giúp phân biệt hai lần nhấp khác nhau của cùng người dùng; khi cùng payload được gửi lại, các trường này được giữ nguyên. Nếu Slack hoặc transport cung cấp một định danh request đáng tin cậy trong môi trường cụ thể, có thể dùng định danh đó làm thành phần khóa.

Ví dụ bảng inbox:

```sql
CREATE TABLE slack_interaction_inbox (
    id UUID PRIMARY KEY,
    idempotency_key VARCHAR(160) NOT NULL UNIQUE,
    team_id VARCHAR(80) NOT NULL,
    user_id VARCHAR(80) NOT NULL,
    channel_id VARCHAR(80),
    message_ts VARCHAR(40),
    action_id VARCHAR(120) NOT NULL,
    action_ts VARCHAR(40),
    payload JSONB NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'PENDING',
    received_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    processed_at TIMESTAMPTZ,
    result JSONB
);
```

`payload` ở bảng inbox nên chứa DTO đã chuẩn hóa với các trường allowlist cần cho xử lý, không lưu nguyên raw body nếu payload có `response_url`, thông tin profile hoặc dữ liệu không cần thiết. Có thể lưu hash của raw body phục vụ đối soát thay vì lưu toàn bộ request.

Ghi nhận request bằng insert-if-absent:

```sql
INSERT INTO slack_interaction_inbox (
    id, idempotency_key, team_id, user_id, channel_id,
    message_ts, action_id, action_ts, payload
)
VALUES (
    :id, :idempotency_key, :team_id, :user_id, :channel_id,
    :message_ts, :action_id, :action_ts, CAST(:payload AS JSONB)
)
ON CONFLICT (idempotency_key) DO NOTHING;
```

Nếu insert không tạo row mới, request đã được nhận trước đó. Endpoint vẫn có thể acknowledge nếu bản ghi cũ đã được lưu bền vững. Không cần xử lý lại cùng command chỉ vì Slack hoặc proxy gửi lại request.

Idempotency key này chỉ loại delivery trùng của cùng một lần tương tác. Người dùng nhấp lại button thường tạo `action_ts` mới, do đó cần thêm action token dùng một lần và state transition có điều kiện để chống hành động nghiệp vụ lặp.

## 7. Action token dùng một lần và button gắn với version

Khi render button, backend có thể tạo một token ngẫu nhiên, khó đoán và lưu bản hash ở database. Token gắn với:

- Notification/incident ID.
- Loại hành động được phép, ví dụ `ACKNOWLEDGE` hoặc `RESOLVE`.
- Workspace, channel và message dự kiến.
- `expectedVersion` của trạng thái khi button được render.
- Thời hạn sử dụng và actor/group được phép thao tác nếu policy giới hạn.
- Trạng thái token đã được sử dụng hay chưa.

Chỉ đưa token opaque vào `value`; không nhúng bot token, signing secret, dữ liệu cá nhân hoặc toàn bộ trạng thái nghiệp vụ vào button. Token cần có entropy đủ lớn, được lưu hash nếu có thể và có thời hạn ngắn phù hợp với vòng đời message.

Ví dụ Block Kit:

```java
ButtonElement acknowledgeButton = ButtonElement.builder()
    .actionId("incident_acknowledge")
    .blockId("incident_controls_v12")
    .text(PlainTextObject.builder().text("Acknowledge").build())
    .value(actionToken)
    .style("primary")
    .build();
```

`action_id` xác định loại action trong code; `block_id` có thể phản ánh phiên bản block/message; `value` mang token do server phát hành. Backend không tin `block_id` hoặc `value` nếu chưa tìm được token hợp lệ trong database. Nếu Slack SDK dùng enum cho style hoặc builder khác, điều chỉnh theo phiên bản SDK.

Khi render lại message ở version mới, tạo action token mới gắn với version mới. Button cũ có thể vẫn còn trên một client đang mở; token cũ sẽ bị từ chối vì đã hết hạn, đã dùng hoặc không khớp version hiện tại.

## 8. Chống nhấp lặp bằng consume token nguyên tử

Không kiểm tra token đã dùng bằng một câu `SELECT` rồi sau đó mới `UPDATE`; hai worker có thể cùng đọc trạng thái chưa dùng trước khi một worker ghi lại. Hãy consume token bằng một thao tác atomic có điều kiện:

```sql
CREATE TABLE notification_action_token (
    id UUID PRIMARY KEY,
    token_hash VARCHAR(128) NOT NULL UNIQUE,
    notification_id UUID NOT NULL,
    team_id VARCHAR(80) NOT NULL,
    channel_id VARCHAR(80) NOT NULL,
    message_ts VARCHAR(40) NOT NULL,
    action_type VARCHAR(80) NOT NULL,
    allowed_user_id VARCHAR(80),
    expected_version BIGINT NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    consumed_at TIMESTAMPTZ,
    consumed_by VARCHAR(80),
    outcome JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

UPDATE notification_action_token
SET consumed_at = clock_timestamp(),
    consumed_by = :user_id
WHERE token_hash = :token_hash
  AND team_id = :team_id
  AND channel_id = :channel_id
  AND message_ts = :message_ts
  AND action_type = :action_type
  AND (allowed_user_id IS NULL OR allowed_user_id = :user_id)
  AND consumed_at IS NULL
  AND expires_at > clock_timestamp()
  AND expected_version = :expected_version
RETURNING notification_id, action_type, expected_version;
```

Chỉ một request có thể nhận row từ `RETURNING`. Request khác sẽ không consume được token. Thao tác consume token và thay đổi trạng thái nghiệp vụ phải nằm trong cùng database transaction để tránh token bị tiêu thụ nhưng command không được ghi nhận do process dừng giữa hai thao tác.

Nếu token đã được dùng, tra kết quả xử lý đã lưu và trả phản hồi idempotent như “Yêu cầu này đã được xử lý”. Nếu token hết hạn hoặc version không còn khớp, trả kết quả stale/expired, không chạy side effect.

Không dùng token làm quyền truy cập duy nhất. Vẫn phải xác minh user có quyền thực hiện action trên incident đó. Một token bị lộ hoặc được chuyển tiếp không nên cho phép một người dùng bất kỳ đóng incident.

## 9. Bảo vệ chuyển trạng thái bằng compare-and-set

Ngay cả khi action token khác nhau, hai người vẫn có thể nhấp hai button khác nhau cùng lúc. Ví dụ một người acknowledge và một người resolve. State machine cần xác định chuyển đổi nào hợp lệ và database phải thực thi chuyển đổi theo điều kiện.

Một bảng incident có thể có:

```sql
CREATE TABLE incident_notification (
    id UUID PRIMARY KEY,
    status VARCHAR(24) NOT NULL,
    version BIGINT NOT NULL DEFAULT 1,
    acknowledged_by VARCHAR(80),
    acknowledged_at TIMESTAMPTZ,
    resolved_by VARCHAR(80),
    resolved_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
```

Ví dụ acknowledge chỉ thành công khi incident vẫn `OPEN` và version khớp:

```sql
UPDATE incident_notification
SET status = 'ACKNOWLEDGED',
    acknowledged_by = :user_id,
    acknowledged_at = clock_timestamp(),
    version = version + 1,
    updated_at = clock_timestamp()
WHERE id = :incident_id
  AND status = 'OPEN'
  AND version = :expected_version;
```

Nếu `rowCount = 1`, command đã thắng và version mới tăng lên. Nếu `rowCount = 0`, một command khác đã cập nhật trạng thái hoặc button đã lỗi thời. Đọc lại incident và phân biệt:

- Đã acknowledge bởi người khác: trả “incident đã được nhận xử lý bởi …”.
- Đã resolve: trả “incident đã được giải quyết”; không chuyển ngược về `ACKNOWLEDGED`.
- Version khác nhưng trạng thái vẫn cho phép action: yêu cầu người dùng refresh hoặc phát button mới theo policy.
- Trạng thái không cho phép action: trả conflict rõ ràng.

Không dùng phép gán trạng thái không điều kiện như `UPDATE incident SET status = :status WHERE id = :id`; nó có thể cho phép action cũ ghi đè kết quả mới.

## 10. Dùng optimistic locking với Spring Data JPA

Nếu ứng dụng dùng JPA, `@Version` hỗ trợ phát hiện hai transaction cùng cập nhật một entity:

```java
@Entity
public class IncidentNotification {
    @Id
    private UUID id;

    @Version
    private long version;

    @Enumerated(EnumType.STRING)
    private IncidentStatus status;

    private String acknowledgedBy;
    private Instant acknowledgedAt;
}
```

Service cập nhật trạng thái trong transaction:

```java
@Transactional
public ActionResult acknowledge(
    UUID incidentId,
    long expectedVersion,
    String slackUserId
) {
    IncidentNotification incident = repository.findById(incidentId)
        .orElseThrow(IncidentNotFoundException::new);

    if (incident.getVersion() != expectedVersion) {
        return ActionResult.stale(incident.getStatus(), incident.getVersion());
    }

    if (incident.getStatus() != IncidentStatus.OPEN) {
        return ActionResult.conflict(incident.getStatus());
    }

    incident.acknowledge(slackUserId, Instant.now());
    entityManager.flush(); // Optimistic lock conflict được phát hiện trong transaction.
    outbox.save(IncidentMessageUpdate.from(incident));
    return ActionResult.accepted(incident.getVersion());
}
```

`@Version` được kiểm tra khi JPA flush/commit. Khi có `OptimisticLockException`, transaction phải rollback; xử lý exception ở ranh giới transaction bên ngoài, đọc lại trạng thái mới và trả kết quả phù hợp. Không bắt exception rồi tiếp tục ghi outbox trong cùng transaction đã bị đánh dấu rollback-only.

Ví dụ dùng `Instant.now()` để minh họa. Trong production, inject `Clock` để kiểm thử thời gian ổn định. `expectedVersion` lấy từ action token đã xác thực, không lấy một cách tin cậy từ chuỗi do client tùy ý gửi.

## 11. Xử lý hai action khác nhau cùng lúc

Giả sử incident ở `OPEN`, version 12. Hai người nhấp:

- Người A nhấn `Acknowledge`, token gắn `expectedVersion = 12`.
- Người B nhấn `Resolve`, token cũng gắn `expectedVersion = 12`.

Database chỉ cho phép một chuyển đổi thắng nếu cả hai cùng yêu cầu version 12. Nếu A thắng và chuyển thành `ACKNOWLEDGED`, version tăng thành 13. Request của B không thể tiếp tục dùng version 12. B cần đọc lại trạng thái và áp dụng policy: có cho phép `ACKNOWLEDGED -> RESOLVED` hay không, và có cần button mới hay xác nhận bổ sung không.

State machine có thể quy định:

| Trạng thái hiện tại | Action | Trạng thái tiếp theo | Ghi chú |
| --- | --- | --- | --- |
| `OPEN` | `ACKNOWLEDGE` | `ACKNOWLEDGED` | Chỉ một người nhận xử lý đầu tiên |
| `OPEN` | `RESOLVE` | `RESOLVED` | Chỉ cho phép nếu quy trình cho phép resolve trực tiếp |
| `ACKNOWLEDGED` | `ACKNOWLEDGE` | Giữ nguyên | Idempotent; trả người đã acknowledge |
| `ACKNOWLEDGED` | `RESOLVE` | `RESOLVED` | Có thể hợp lệ với version mới và quyền phù hợp |
| `RESOLVED` | `ACKNOWLEDGE` | Không đổi | Từ chối action lỗi thời |
| `RESOLVED` | `RESOLVE` | Giữ nguyên | Trả kết quả đã resolve |

Không dựa vào thứ tự enum để quyết định trạng thái. Kiểm tra bảng chuyển đổi rõ ràng và thực thi bằng compare-and-set hoặc transaction có khóa phù hợp.

## 12. Cập nhật button sau khi action được chấp nhận

Sau khi database commit trạng thái mới, ứng dụng có thể gọi `chat.update` để:

- Thay button `Acknowledge` bằng text “Đã được nhận bởi @user”.
- Loại bỏ button không còn hợp lệ.
- Hiển thị trạng thái `RESOLVED` và thời điểm xử lý.
- Render button mới với action token gắn version mới nếu còn hành động tiếp theo.

Không gọi `chat.update` trước khi transaction nghiệp vụ commit. Nếu Slack update thất bại, trạng thái nghiệp vụ vẫn phải giữ nguyên; outbox publisher có thể retry việc cập nhật giao diện.

Slack `chat.update` không cung cấp compare-and-set theo version do ứng dụng tự định nghĩa. Nếu hai publisher gửi version 13 và 14 đồng thời, request version 13 có thể tới sau và làm message lùi về trạng thái cũ. Vì vậy, serialize update theo `teamId + channelId + messageTs` hoặc notification ID. Publisher đọc snapshot mới nhất từ database trước khi gửi và bỏ qua event có version thấp hơn `lastPublishedVersion`.

Ví dụ outbox event:

```java
record IncidentMessageUpdate(
    UUID incidentId,
    String channelId,
    String messageTs,
    long version
) {}
```

Worker publish theo thứ tự:

1. Claim message key bằng queue partition hoặc distributed lease.
2. Đọc trạng thái incident mới nhất, không render từ payload cũ trong outbox.
3. Nếu version nhỏ hơn hoặc bằng `lastPublishedVersion`, bỏ qua event cũ.
4. Render text/blocks và action token từ cùng snapshot.
5. Gọi `chat.update` ngoài transaction database.
6. Chỉ cập nhật `lastPublishedVersion` nếu publisher vẫn giữ quyền và version đã gửi phù hợp.

Nếu request timeout, kết quả Slack có thể chưa xác định. Retry snapshot mới nhất; không retry payload cũ khi database đã có version mới hơn.

## 13. Phản hồi cho người nhấp và xử lý stale action

Khi action đã được xử lý trước đó, phản hồi nên giúp người dùng hiểu kết quả thay vì hiển thị lỗi chung:

| Kết quả | Phản hồi phù hợp |
| --- | --- |
| Action vừa được chấp nhận | “Đã ghi nhận bạn nhận xử lý incident.” |
| Cùng action token đã được dùng | “Thao tác này đã được xử lý trước đó.” |
| Người khác đã acknowledge | “Incident đã được nhận bởi @user.” |
| Incident đã resolve | “Incident đã được giải quyết lúc …” |
| Button thuộc version cũ | “Trạng thái đã thay đổi; hãy xem cập nhật mới nhất trong message.” |
| Người dùng không có quyền | “Bạn không có quyền thực hiện thao tác này.” |
| Token hết hạn hoặc không hợp lệ | “Button đã hết hạn; hãy dùng message mới nhất.” |

Không trả lời “thành công” chỉ vì request được nhận vào inbox. Cần phân biệt trạng thái `RECEIVED`, `PROCESSING`, `APPLIED`, `DUPLICATE`, `STALE`, `REJECTED` và `FAILED`. Nếu xử lý bất đồng bộ, message có thể hiển thị “Đang xử lý” rồi cập nhật kết quả sau commit.

## 14. Java service xử lý action idempotent

Ví dụ dưới đây minh họa ranh giới transaction: consume action token, kiểm tra quyền, áp dụng state transition có version và ghi outbox cùng transaction.

```java
@Service
public class IncidentActionService {
    private final ActionTokenRepository tokens;
    private final IncidentRepository incidents;
    private final IncidentOutboxRepository outbox;
    private final IncidentAuthorization authorization;

    @Transactional
    public ActionResult apply(AcceptedSlackAction action) {
        ActionToken token = tokens.consumeIfValid(
            action.tokenHash(),
            action.teamId(),
            action.userId(),
            action.channelId(),
            action.messageTs()
        ).orElse(null);

        if (token == null) {
            return tokens.findPreviousResult(action.tokenHash())
                .orElseGet(ActionResult::invalidOrExpired);
        }

        authorization.requireCanAct(
            action.teamId(), action.userId(), token.incidentId(), token.actionType()
        );

        int changed = incidents.applyIfVersionAndStateAllow(
            token.incidentId(),
            token.expectedVersion(),
            token.actionType(),
            action.userId()
        );

        if (changed == 0) {
            ActionResult stale = ActionResult.stale(
                incidents.loadCurrentState(token.incidentId())
            );
            tokens.saveOutcome(token.id(), stale);
            return stale;
        }

        IncidentSnapshot latest = incidents.loadCurrentSnapshot(token.incidentId());
        ActionResult accepted = ActionResult.applied(latest.status(), latest.version());
        tokens.saveOutcome(token.id(), accepted);
        outbox.enqueueMessageUpdate(latest);
        return accepted;
    }
}
```

`consumeIfValid` phải là thao tác atomic như câu lệnh `UPDATE ... WHERE consumed_at IS NULL`, và `applyIfVersionAndStateAllow` phải dùng compare-and-set hoặc state machine transaction. Các thao tác trên cùng database transaction; nếu transaction rollback, token consumption và thay đổi nghiệp vụ cũng rollback. `findPreviousResult` chỉ trả kết quả đã commit của token đó. Khi action bị stale, có thể vẫn consume token cũ và lưu kết quả stale để lần nhấp lặp nhận cùng phản hồi.

Trong triển khai thực tế, không tải lại entity bằng nhiều query không nhất quán nếu cần snapshot nguyên tử. Có thể trả trực tiếp trạng thái/version từ câu SQL update hoặc đọc trong cùng transaction với isolation phù hợp. Nếu `authorization.requireCanAct` thất bại, transaction rollback để token không bị tiêu thụ bởi người không có quyền; tùy policy có thể ghi audit từ một transaction riêng.

## 15. Bảo vệ quyền và dữ liệu của action

Chữ ký Slack chứng minh request được ký bởi Slack app tương ứng, nhưng không chứng minh người dùng được phép thực hiện mọi hành động trong domain. Backend cần kiểm tra:

- `team.id` thuộc đúng workspace/installation đã cấu hình.
- `user.id` là người dùng hợp lệ và có vai trò phù hợp với incident/service.
- Channel và message timestamp khớp với notification/incident được lưu.
- Action token tồn tại, chưa dùng, chưa hết hạn và khớp loại action.
- Version trong token khớp trạng thái kỳ vọng.
- Action được phép trong state machine hiện tại.

Không tin `user_name`, display name hoặc nội dung button để quyết định quyền. Dùng Slack user ID và mapping vai trò được quản lý. Nếu user group on-call được phép acknowledge, backend cần kiểm tra membership hoặc quyền theo dữ liệu đã đồng bộ và có thời hạn rõ ràng.

Không đặt thông tin nhạy cảm trong `value`; người dùng có thể nhìn thấy payload qua công cụ debug hoặc log nếu hệ thống ghi không đúng cách. `response_url` cũng là URL có khả năng phản hồi message; không ghi ra log và không lưu lâu hơn nhu cầu.

## 16. Kiểm thử nhấp lặp, cạnh tranh và trạng thái cũ

Kiểm thử phải ép các request xảy ra đồng thời thay vì chỉ gọi service tuần tự:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Cùng interaction payload được nhận hai lần | Một inbox command; request còn lại nhận kết quả idempotent |
| Cùng action token được nhấp/gửi lại hai lần | Chỉ một lần consume token và áp dụng side effect |
| Hai người acknowledge cùng version | Một người thắng; người còn lại nhận kết quả đã được acknowledge |
| Acknowledge và resolve đồng thời | State machine/CAS chỉ chấp nhận chuyển đổi hợp lệ theo version |
| Button cũ có expected version 12, DB đã ở version 14 | Action bị từ chối là stale; không thay đổi nghiệp vụ |
| Token hết hạn | Không thực hiện action |
| User không có quyền | Không consume thành công và không thay đổi incident |
| Request signature sai hoặc timestamp quá cũ | Từ chối trước khi parse/ghi command |
| DB inbox ghi thành công rồi process restart | Worker tiếp tục xử lý command pending |
| Slack update version 13 đến sau version 14 | Publisher bỏ qua snapshot cũ; message cuối vẫn version mới nhất |
| Slack `chat.update` timeout | Retry snapshot mới nhất và theo dõi kết quả chưa xác định |
| Action đã áp dụng nhưng phản hồi người dùng bị mất | Lần gửi lại trả kết quả đã lưu, không lặp side effect |

Trong unit test, dùng `Clock` cố định và mock Slack adapter. Trong integration test, dùng PostgreSQL/Testcontainers để kiểm tra unique constraint, atomic token consume và optimistic locking. Tạo hai thread test cùng chờ tại barrier rồi cùng áp dụng một action để xác nhận chỉ một transaction thắng. Test publisher bằng hai event version đảo thứ tự và xác nhận version cũ bị bỏ qua.

## 17. Metrics và audit

Theo dõi chất lượng interaction:

- Số interaction nhận được, request trùng và action token bị dùng lại.
- Tỷ lệ action `APPLIED`, `DUPLICATE`, `STALE`, `REJECTED` và `FAILED`.
- Số optimistic lock conflict và state transition bị từ chối.
- Thời gian từ lúc Slack gửi interaction tới lúc endpoint acknowledge.
- Thời gian từ lúc acknowledge tới lúc worker hoàn tất nghiệp vụ.
- Số outbox update bị retry và số lần publisher bỏ qua version cũ.
- Số request có chữ ký không hợp lệ hoặc timestamp ngoài cửa sổ.

Audit record nên lưu `teamId`, `userId`, `incidentId`, `actionId`, action token ID (không lưu raw token), expected version, version kết quả, thời điểm và outcome. Không ghi signing secret, bot token, raw payload hoặc response URL. Metrics cần được phân nhóm theo action type và service nhưng tránh đưa user ID hoặc incident ID làm label có cardinality quá cao.

## 18. Nguyên tắc áp dụng

- Xác thực Slack signature trên raw request body trước khi tin payload.
- Acknowledge interaction trong deadline Slack; ghi command bền vững trước khi trả thành công.
- Deduplicate delivery bằng idempotency key và unique constraint.
- Dùng action token opaque, dùng một lần, gắn với message, actor, action và expected version.
- Kiểm tra quyền người dùng ở backend; không tin `value`, display name hoặc markup từ client.
- Bảo vệ chuyển trạng thái bằng state machine và compare-and-set/optimistic locking.
- Trả kết quả idempotent cho action đã xử lý; báo stale khi button thuộc version cũ.
- Ghi nghiệp vụ và outbox update trong cùng transaction; gọi Slack ngoài transaction.
- Tuần tự hóa `chat.update` theo message key và chỉ publish snapshot mới nhất.
- Kiểm thử hai người nhấp đồng thời, click lặp, stale button, timeout và worker restart bằng database thật.
- Theo dõi duplicate, stale action, lock conflict, acknowledgement latency và outbox backlog.

Khi mỗi button mang một quyền hành động có thời hạn và gắn với version cụ thể, backend có thể từ chối thao tác lặp hoặc lỗi thời một cách nhất quán. Idempotency, atomic state transition và publisher có thứ tự giúp message Slack phản ánh trạng thái đã commit, ngay cả khi nhiều người cùng tương tác hoặc nhiều worker xử lý đồng thời.
