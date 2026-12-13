# Tin bị lặp do retry, worker đồng thời hoặc mất kết quả gửi

Một cảnh báo Slack có thể xuất hiện hai lần dù hệ thống chỉ tạo một sự kiện nghiệp vụ. Nguyên nhân thường nằm ở một trong ba điểm: cùng một event được nhận lại, nhiều worker cùng xử lý một delivery, hoặc Slack đã nhận message nhưng ứng dụng mất response trước khi lưu kết quả. Ba tình huống này trông giống nhau ở channel nhưng cần cách khắc phục khác nhau.

Với SUPPORT_NOTIFICATION_SLACK trên Java/Spring, hãy định danh notification và delivery bằng khóa ổn định, ghi yêu cầu gửi vào outbox trong transaction nghiệp vụ, claim job một cách nguyên tử và lưu từng attempt. Khi kết quả network không xác định, chuyển delivery sang trạng thái `UNKNOWN` để đối soát; đừng mặc định timeout có nghĩa Slack chưa tạo message. Không thể tự tuyên bố exactly-once giữa database của ứng dụng và Slack nếu API bên ngoài không cung cấp cơ chế idempotency được bảo đảm cho thao tác gửi.

## 1. Phân biệt ba nguồn gây message trùng

Trước khi sửa retry, xác định message trùng phát sinh ở tầng nào:

| Nguồn | Điều gì lặp lại? | Dấu hiệu thường gặp | Cần kiểm tra |
|---|---|---|---|
| Event bị gửi lại | Cùng event đầu vào được xử lý nhiều lần | Cùng `event_id` tạo nhiều notification | Event receipt, deduplication và transaction tạo outbox |
| Worker đồng thời | Hai worker cùng claim một delivery | Hai request gần như cùng thời điểm với cùng notification | Atomic claim, lease, lock token và batch scheduler |
| Mất kết quả gửi | Slack đã nhận message nhưng ứng dụng không lưu được response | Attempt timeout/crash rồi retry tạo thêm message | Network trace, attempt state, DB commit sau send và quy trình UNKNOWN |

Ngoài ra, có thể có duplicate do nghiệp vụ tạo hai notification riêng cho cùng một incident, do người dùng double-click button, do job replay thủ công hoặc do hai destination mapping trỏ về cùng channel. Đừng gom tất cả thành “Slack gửi trùng”; hãy đối chiếu notification ID, delivery ID, destination, attempt ID và thời điểm gửi.

Một notification có thể được gửi hợp lệ tới nhiều destination. Vì vậy, idempotency thường cần được áp dụng ở cấp **delivery tới một destination**, không chỉ ở cấp notification tổng thể.

## 2. Hiểu giới hạn của exactly-once

Gửi Slack là một side effect ở hệ thống bên ngoài database. Ứng dụng và Slack không cùng tham gia một transaction phân tán có commit/rollback chung. Có một cửa sổ không thể loại bỏ chỉ bằng transaction database:

1. Worker gửi request tới Slack.
2. Slack tạo message và trả success.
3. Process bị crash hoặc kết nối đứt trước khi kết quả được ghi vào database.
4. Khi khởi động lại, database vẫn cho rằng delivery chưa được xác nhận.
5. Worker thử lại và có thể tạo message thứ hai.

Nếu đánh dấu `SENT` trước khi gọi Slack, ứng dụng có thể mất notification khi process crash trước khi gửi. Nếu chỉ đánh dấu `SENT` sau khi nhận response, ứng dụng có thể gửi trùng khi response bị mất. Đây là trade-off giữa at-most-once và at-least-once trong một tích hợp side effect không có transaction chung.

| Chiến lược | Ưu điểm | Rủi ro |
|---|---|---|
| At-most-once: không retry kết quả mơ hồ | Giảm khả năng gửi trùng | Có thể mất cảnh báo nếu Slack chưa nhận request |
| At-least-once: retry kết quả mơ hồ | Tăng khả năng cuối cùng có message | Có thể tạo message trùng |
| UNKNOWN + đối soát | Trì hoãn quyết định đến khi có thêm bằng chứng | Tăng độ phức tạp và có thể cần can thiệp vận hành |

Với cảnh báo quan trọng, thường nên lưu kết quả mơ hồ thành `UNKNOWN`, thử đối soát trước, rồi áp dụng chính sách rõ ràng nếu không thể xác định. Không gọi cơ chế này là exactly-once. Chỉ dựa vào idempotency phía Slack khi tài liệu của method và contract hiện hành bảo đảm rõ hành vi đó; không giả định một field tùy chọn trong payload tự ngăn duplicate.

## 3. Tách event, notification, delivery và attempt

Mỗi lớp cần ID và vòng đời riêng:

- **Event:** sự kiện đầu vào, ví dụ một incident chuyển sang trạng thái `OPEN`; Slack Events API có thể cung cấp `event_id`.
- **Notification:** nội dung nghiệp vụ cần thông báo, ví dụ “incident INC-1042 vừa mở”.
- **Delivery:** một lần gửi notification tới một destination cụ thể, ví dụ workspace A/channel alerts.
- **Attempt:** một lần worker thực sự gọi transport để gửi delivery.

Ví dụ một notification gửi tới hai channel tạo ra hai delivery; mỗi delivery có thể có nhiều attempt:

~~~text
Event EVT-81
  Notification NOTIF-42
    Delivery DEL-42-A -> #alerts (workspace A)
      Attempt 1 -> timeout -> UNKNOWN
      Attempt 2 -> accepted (chỉ sau khi đối soát/policy)
    Delivery DEL-42-B -> #support (workspace B)
      Attempt 1 -> accepted
~~~

Không dùng một `notification_id` làm khóa duy nhất cho mọi destination nếu cùng notification cần gửi tới nhiều nơi. Ngược lại, không tạo ID ngẫu nhiên mới cho mỗi retry; như vậy retry sẽ biến thành delivery mới và vô hiệu hóa deduplication.

## 4. Thiết kế idempotency key ổn định

Idempotency key phải đại diện cho một ý định gửi duy nhất theo nghiệp vụ. Có thể xây từ:

- Tenant hoặc installation scope.
- ID sự kiện nghiệp vụ ổn định, không phải thời điểm worker chạy.
- Loại notification/template.
- Destination key.
- Occurrence/version nếu cùng đối tượng có nhiều lần chuyển trạng thái hợp lệ.

Ví dụ:

~~~text
tenant-42:incident-1042:opened:operations
tenant-42:incident-1042:acknowledged:operations
tenant-42:incident-1042:opened:security
~~~

Hai lần xử lý lại cùng event `incident-1042:opened` cho destination `operations` phải tạo cùng key. Lần chuyển trạng thái `acknowledged` hoặc destination `security` là ý định gửi khác và cần key khác.

Không dùng timestamp hiện tại hoặc UUID sinh mới ở mỗi lần retry làm idempotency key. Nếu source event không có ID ổn định, tạo một business event ID trong transaction tạo event và giữ nguyên ID đó qua queue/retry.

### Ràng buộc unique trong database

Ví dụ schema:

~~~sql
CREATE TABLE slack_delivery (
    tenant_id          UUID NOT NULL,
    delivery_id        UUID NOT NULL,
    notification_id    UUID NOT NULL,
    installation_id    UUID NOT NULL,
    destination_key    VARCHAR(120) NOT NULL,
    idempotency_key    VARCHAR(250) NOT NULL,
    status             VARCHAR(30) NOT NULL,
    attempt_count      INTEGER NOT NULL DEFAULT 0,
    attempt_id         UUID,
    lease_owner        VARCHAR(120),
    lease_token        UUID,
    lease_until        TIMESTAMP WITH TIME ZONE,
    next_attempt_at    TIMESTAMP WITH TIME ZONE,
    last_error_code    VARCHAR(120),
    slack_channel_id   VARCHAR(40),
    slack_message_ts   VARCHAR(40),
    accepted_at        TIMESTAMP WITH TIME ZONE,
    created_at         TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at         TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (tenant_id, delivery_id),
    UNIQUE (tenant_id, installation_id, destination_key, idempotency_key)
);
~~~

Khóa unique ngăn cùng một ý định gửi được insert hai lần trong phạm vi tenant và destination. Chọn phạm vi unique theo mô hình multi-tenant thực tế; nếu destination key không đủ để phân biệt workspace, thêm `installation_id` hoặc `team_id`. Đừng dùng unique key quá rộng khiến hai lần gửi hợp lệ tới hai channel khác nhau bị gộp.

Khi insert gặp conflict, đọc delivery đã tồn tại và trả về trạng thái hiện tại; không tạo delivery mới chỉ vì event được nhận lại.

## 5. Ghi event receipt và outbox trong cùng transaction

Nếu event đầu vào làm thay đổi nghiệp vụ và cần gửi Slack, cập nhật dữ liệu nghiệp vụ, lưu event receipt và tạo outbox/delivery trong cùng transaction database. Điều này ngăn trường hợp nghiệp vụ đã commit nhưng notification request bị mất vì process crash giữa hai thao tác.

Ví dụ luồng:

1. Nhận event và xác minh nguồn.
2. Bắt đầu transaction.
3. Insert event receipt với unique `event_id`.
4. Nếu event đã tồn tại, kết thúc xử lý duplicate mà không tạo side effect lần nữa.
5. Cập nhật trạng thái nghiệp vụ.
6. Insert notification và delivery với idempotency key ổn định.
7. Commit.
8. Worker độc lập đọc delivery từ outbox.

Ví dụ SQL minh họa:

~~~sql
INSERT INTO processed_event (tenant_id, source_event_id, processed_at)
VALUES (:tenant_id, :event_id, CURRENT_TIMESTAMP)
ON CONFLICT (tenant_id, source_event_id) DO NOTHING;
~~~

Ứng dụng phải kiểm tra số dòng insert. Nếu không insert được vì event đã tồn tại, không tiếp tục tạo notification. Việc kiểm tra rồi insert bằng hai câu lệnh không có unique constraint có thể gặp race condition khi hai request đến đồng thời.

Không gọi Slack bên trong transaction nghiệp vụ đang mở. Network call có thể chậm, retry hoặc timeout và giữ lock database quá lâu. Outbox cho phép commit nghiệp vụ nhanh rồi xử lý delivery độc lập.

## 6. Claim delivery nguyên tử để worker không gửi cùng một job

Hai worker không được cùng đọc một record `PENDING` rồi cùng gửi. Việc claim phải là thao tác atomic trong database hoặc queue có semantics tương đương.

Một record có thể có các trường:

| Trường | Mục đích |
|---|---|
| `status` | `PENDING`, `IN_FLIGHT`, `RETRY_WAIT`, `ACCEPTED`, `UNKNOWN`... |
| `lease_owner` | Worker đang sở hữu lần xử lý hiện tại |
| `lease_token` | Token/fencing value riêng cho lần claim |
| `lease_until` | Thời điểm quyền xử lý hết hạn |
| `attempt_count` | Tổng số lần thực sự gọi Slack |
| `attempt_id` | Định danh lần xử lý/gửi hiện tại |
| `last_error_code` | Lỗi gần nhất đã chuẩn hóa |

Với PostgreSQL, có thể claim một batch bằng `FOR UPDATE SKIP LOCKED` trong transaction ngắn:

~~~sql
WITH candidates AS (
    SELECT tenant_id, delivery_id
    FROM slack_delivery
    WHERE status IN ('PENDING', 'RETRY_WAIT')
      AND (next_attempt_at IS NULL OR next_attempt_at <= CURRENT_TIMESTAMP)
      AND (lease_until IS NULL OR lease_until < CURRENT_TIMESTAMP)
    ORDER BY COALESCE(next_attempt_at, created_at), created_at
    FOR UPDATE SKIP LOCKED
    LIMIT :batch_size
)
UPDATE slack_delivery d
SET status = 'IN_FLIGHT',
    lease_owner = :worker_id,
    lease_token = gen_random_uuid(),
    lease_until = CURRENT_TIMESTAMP + INTERVAL '45 seconds',
    attempt_count = attempt_count + 1,
    attempt_id = gen_random_uuid(),
    updated_at = CURRENT_TIMESTAMP
FROM candidates c
WHERE d.tenant_id = c.tenant_id
  AND d.delivery_id = c.delivery_id
RETURNING d.*;
~~~

Đây là ví dụ PostgreSQL; `gen_random_uuid()` và cú pháp thời gian có thể cần điều chỉnh theo phiên bản/schema. Commit transaction ngay sau claim rồi mới gọi Slack. Không giữ row lock trong suốt network call.

Với database khác, dùng cơ chế atomic claim phù hợp như update có điều kiện và kiểm tra số dòng được cập nhật, hoặc queue visibility timeout. Chỉ một worker được phép chuyển một delivery từ trạng thái đủ điều kiện sang `IN_FLIGHT`.

## 7. Lease, heartbeat và fencing token

Lease cho phép hệ thống phục hồi khi worker chết giữa lúc xử lý. Nếu lease hết hạn, worker khác có thể claim lại delivery. Nhưng lease tự nó không bảo đảm không có hai request đồng thời:

- Worker A claim job rồi bị pause lâu hơn lease.
- Lease hết hạn và worker B claim cùng job.
- Worker A hoạt động trở lại trong khi B đang gửi.

Để giảm rủi ro:

- Đặt HTTP timeout ngắn hơn lease duration.
- Gia hạn lease khi xử lý kéo dài và vẫn còn quyền sở hữu.
- Gắn `attempt_id`/`lease_token` cho lần claim.
- Khi ghi kết quả, dùng conditional update yêu cầu token vẫn khớp.
- Nếu gia hạn lease thất bại, worker không được bắt đầu request mới.
- Giới hạn batch size để worker không giữ lease cho job chưa xử lý.

Fencing token ngăn worker cũ ghi đè trạng thái của worker mới. Tuy nhiên, nó không thể thu hồi một HTTP request mà worker cũ đã gửi tới Slack. Nếu request đã rời process, database không thể bảo đảm Slack sẽ bỏ qua nó chỉ vì lease token đã cũ. Vì vậy vẫn cần timeout hợp lý, heartbeat, UNKNOWN state và reconciliation.

### Thu hồi lease đã hết hạn

Một job §IN_FLIGHT§ có lease hết hạn không được đưa thẳng về §PENDING§. Worker có thể đã gửi request rồi mới crash; khi đó trạng thái thực tế là mơ hồ. Một reaper có thể chuyển record hết lease sang §UNKNOWN§:

~~~sql
UPDATE slack_delivery
SET status = 'UNKNOWN',
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE status = 'IN_FLIGHT'
  AND lease_until < CURRENT_TIMESTAMP;
~~~

Đây là bước phục hồi minh họa; trong hệ thống nhiều worker, cần phối hợp với attempt history và transaction/locking để tránh reaper thay đổi record đúng lúc worker còn đang gia hạn lease. Sau đó, reconciliation hoặc policy xử lý §UNKNOWN§ quyết định có thể đóng thành §ACCEPTED§, chuyển sang §MANUAL_REVIEW§ hay cho phép retry. Chỉ retry tự động khi có bằng chứng request chưa được gửi hoặc policy nghiệp vụ chấp nhận rủi ro duplicate.

## 8. Chỉ worker sở hữu attempt mới được ghi kết quả

Sau khi gửi, worker cập nhật delivery với điều kiện `attempt_id` và trạng thái vẫn đúng:

~~~sql
UPDATE slack_delivery
SET status = 'ACCEPTED',
    slack_channel_id = :channel_id,
    slack_message_ts = :message_ts,
    accepted_at = CURRENT_TIMESTAMP,
    lease_owner = NULL,
    lease_token = NULL,
    lease_until = NULL,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant_id
  AND delivery_id = :delivery_id
  AND status = 'IN_FLIGHT'
  AND attempt_id = :attempt_id;
~~~

Nếu số dòng cập nhật bằng 0, worker không còn quyền sở hữu attempt hoặc trạng thái đã thay đổi. Không ghi đè kết quả của attempt mới hơn. Ghi nhận stale completion vào attempt history để điều tra.

Lưu ý: điều kiện trên bảo vệ database state, không ngăn Slack đã nhận request cũ. Nếu attempt cũ trả success sau khi lease được cấp lại, phải đối soát với attempt mới và không tự động gửi thêm một lần nữa.

## 9. Phân biệt retry an toàn và kết quả mơ hồ

Không phải mọi timeout đều có cùng ý nghĩa:

| Tình huống | Có thể Slack đã tạo message? | Hướng xử lý |
|---|---|---|
| Validate payload thất bại trước khi gửi | Không | Sửa dữ liệu; không retry payload cũ |
| DNS/connect thất bại trước khi kết nối gửi request | Thường chưa | Retry có giới hạn |
| HTTP 429 nhận được response rõ ràng | Request bị rate-limit | Schedule theo `Retry-After` |
| HTTP 5xx sau khi request đã gửi | Có thể không rõ | Theo contract method; cân nhắc UNKNOWN nếu kết quả không xác định |
| Read timeout sau khi gửi body | Có | Chuyển UNKNOWN và đối soát trước replay |
| Slack trả `ok=false` rõ ràng | Method bị từ chối | Phân loại error code; không coi là success |
| Slack trả `ok=true`, process crash trước DB commit | Có | Đối soát; không coi record PENDING là bằng chứng chưa gửi |

Đối với Web API `chat.postMessage`, response thành công thường có channel và message timestamp (`ts`). Lưu cả hai cùng delivery ID ngay khi nhận response. Nếu response bị mất, ứng dụng không có timestamp đó và cần đối soát theo dữ liệu message nếu được cấp quyền.

Incoming Webhook thường chỉ trả body `ok`, không cung cấp channel ID hoặc message timestamp. Vì vậy, khả năng đối soát một lần gửi webhook bị mất response thấp hơn; destination metadata cho biết URL gắn với channel nào nhưng không chứng minh một message cụ thể đã được tạo.

## 10. Dùng trạng thái UNKNOWN thay vì retry mù

Một state machine delivery có thể gồm:

| Trạng thái | Ý nghĩa | Chuyển tiếp thường gặp |
|---|---|---|
| `PENDING` | Đã ghi outbox, chưa claim | `IN_FLIGHT` |
| `IN_FLIGHT` | Worker đang xử lý attempt có lease | `ACCEPTED`, `RETRY_WAIT`, `UNKNOWN`, `FAILED` |
| `RETRY_WAIT` | Được phép retry sau một thời điểm | `IN_FLIGHT`, `EXPIRED`, `DEAD_LETTER` |
| `ACCEPTED` | Slack đã xác nhận method/webhook nhận message | Trạng thái cuối của lần delivery |
| `UNKNOWN` | Request có thể đã được Slack nhận nhưng ứng dụng không biết kết quả | `ACCEPTED`, `RETRY_WAIT` theo policy, `MANUAL_REVIEW` |
| `FAILED_PERMANENT` | Lỗi không thể tự phục hồi bằng retry | Sửa cấu hình/payload rồi tạo hành động mới |
| `EXPIRED` | Notification hết thời hạn hữu ích | Không gửi tự động |
| `DEAD_LETTER` | Cần người vận hành xử lý | Replay có kiểm soát hoặc đóng |

Khi timeout sau khi request đã bắt đầu gửi, ghi attempt là `UNKNOWN` và delivery chuyển `UNKNOWN`. Lưu thông tin:

- Attempt ID và worker ID.
- Thời điểm bắt đầu gửi, thời điểm timeout.
- Transport, API method và destination.
- Request correlation/reference đã redacted.
- Timeout phase nếu HTTP client phân biệt connect/write/read timeout.
- Lease token/version và trạng thái DB tại thời điểm lỗi.

Không tự chuyển `UNKNOWN` thành `PENDING` chỉ vì lease hết hạn. Lease hết hạn chỉ cho biết worker không còn giữ quyền claim; nó không chứng minh Slack chưa tạo message.

## 11. Đối soát message trước khi replay

Nếu dùng Web API và có quyền đọc conversation phù hợp, có thể đối soát bằng cách kiểm tra message mới trong channel/thread quanh thời điểm attempt. Cần có một correlation marker ổn định trong nội dung hoặc Block Kit context để phân biệt notification của ứng dụng.

Một marker nên:

- Không chứa token, dữ liệu cá nhân hoặc thông tin bí mật.
- Dựa trên notification/delivery reference ổn định.
- Đủ ngắn để không làm nhiễu message.
- Được tạo nhất quán qua retry và replay.

Ví dụ phần context cuối message:

~~~java
ContextBlock context = ContextBlock.builder()
    .elements(List.of(
        MarkdownTextObject.builder()
            .text("Reference: NTF-7K2P")
            .build()
    ))
    .build();
~~~

`NTF-7K2P` là reference giả lập. Nếu không muốn hiển thị reference cho người dùng, cần đánh giá cơ chế metadata của Slack method và khả năng truy vấn lại; không tự giả định metadata ẩn sẽ xuất hiện trong mọi API response hoặc có thể tìm kiếm.

Quy trình reconciliation:

1. Chọn đúng workspace và channel đã lưu cho delivery.
2. Xác định khoảng thời gian từ lúc attempt bắt đầu đến khi timeout.
3. Đọc message history hoặc thread replies bằng API và scopes phù hợp.
4. Lọc message do bot/app gửi, đúng marker và đúng khoảng thời gian.
5. Nếu tìm thấy đúng một message, lưu channel/ts và chuyển `ACCEPTED`.
6. Nếu tìm thấy nhiều message, ghi nhận duplicate incident và không gửi thêm.
7. Nếu không tìm thấy, xác định API có đủ quyền, pagination và phạm vi thời gian hay không trước khi quyết định replay.

Không tìm thấy message không phải lúc nào cũng chứng minh message chưa được tạo: history có thể thiếu scope, pagination chưa đầy đủ, message có thể ở thread, hoặc message đã bị xóa. Với Incoming Webhook, do response không trả message reference, reconciliation thường khó hơn. Nếu không có bằng chứng đủ mạnh, giữ `UNKNOWN` hoặc chuyển `MANUAL_REVIEW` theo mức độ quan trọng của cảnh báo.

## 12. Giảm duplicate bằng cách cập nhật message đã biết

Khi nghiệp vụ là cập nhật trạng thái của cùng một incident, không nhất thiết mỗi lần thay đổi đều tạo một message mới. Sau khi đã có `channel_id` và `message_ts` từ Web API, có thể dùng `chat.update` để cập nhật message gốc:

- Tạo một root message khi incident lần đầu được mở.
- Lưu channel và timestamp trả về.
- Khi trạng thái thay đổi, cập nhật cùng message bằng `chat.update`.
- Dùng thread reply cho những sự kiện cần lưu lịch sử riêng.

Việc cập nhật cùng message giúp giảm số message gốc và làm trạng thái hiện tại dễ tìm. Tuy nhiên, update và reply vẫn cần xử lý kết quả mơ hồ; không giả định mọi thao tác Slack đều có idempotency guarantee. Incoming Webhook không trả `ts`, nên nếu cần quản lý vòng đời message, Web API thường phù hợp hơn.

Không cập nhật message cũ nếu yêu cầu audit đòi hỏi mỗi transition phải có record riêng. Chọn root update hay thread history theo nhu cầu vận hành và truy vết.

## 13. Chống duplicate từ Slack event và interaction

Events API có thể retry khi Slack không nhận acknowledgement đúng hạn. Dùng `event_id` làm event receipt key và acknowledge duplicate đã được xử lý mà không chạy side effect lần nữa.

Với button/action:

- Lấy actor và action reference từ payload đã xác minh.
- Tạo command với idempotency key gắn với business object và action.
- Kiểm tra trạng thái hiện tại trong transaction trước khi thay đổi.
- Dùng conditional update/unique constraint để hai click đồng thời không cùng thực hiện nghiệp vụ.
- Acknowledge nhanh sau khi command đã được lưu bền vững.
- Không gửi hai follow-up nếu cùng interaction được retry.

Ví dụ cập nhật incident có điều kiện:

~~~sql
UPDATE incident
SET status = 'ACKNOWLEDGED',
    assignee_user_id = :actor_user_id,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :tenant_id
  AND incident_id = :incident_id
  AND status = 'OPEN'
  AND assignee_user_id IS NULL;
~~~

Kiểm tra số dòng được cập nhật. Nếu bằng 0, incident đã được nhận hoặc trạng thái đã đổi; trả phản hồi phù hợp thay vì chạy lại side effect.

## 14. Ghi attempt history và metrics

Không chỉ giữ `attempt_count` trên delivery. Một bảng attempt riêng giúp hiểu chính xác request nào đã được gửi, worker nào thực hiện và kết quả có mơ hồ hay không:

~~~sql
CREATE TABLE slack_delivery_attempt (
    tenant_id          UUID NOT NULL,
    delivery_id        UUID NOT NULL,
    attempt_id         UUID NOT NULL,
    worker_id          VARCHAR(120) NOT NULL,
    started_at         TIMESTAMP WITH TIME ZONE NOT NULL,
    completed_at       TIMESTAMP WITH TIME ZONE,
    outcome            VARCHAR(30) NOT NULL,
    http_status        INTEGER,
    slack_error_code   VARCHAR(120),
    retry_after_sec    INTEGER,
    channel_id         VARCHAR(40),
    message_ts         VARCHAR(40),
    PRIMARY KEY (tenant_id, attempt_id)
);
~~~

Không lưu token, webhook URL hoặc payload nhạy cảm trong attempt history. Có thể lưu payload hash và template version để xác định worker đã gửi nội dung nào mà không lưu nguyên văn dữ liệu.

Metric gợi ý:

| Metric | Ý nghĩa |
|---|---|
| `slack_delivery_duplicate_suppressed_total` | Số insert/command duplicate bị unique key chặn |
| `slack_delivery_concurrent_claim_conflict_total` | Số lần worker không claim được vì job đã có owner |
| `slack_delivery_unknown_total` | Số attempt có kết quả mơ hồ |
| `slack_delivery_reconciliation_total` | Số lần đối soát và kết quả tìm thấy/không rõ |
| `slack_delivery_stale_completion_total` | Worker cũ cố ghi kết quả sau khi mất lease |
| `slack_delivery_retry_total` | Số attempt retry theo nguyên nhân |
| `slack_delivery_duplicate_detected_total` | Duplicate được xác nhận từ message history hoặc audit |

Giữ tag metric có cardinality thấp như transport, method, outcome và error category. Dùng log/tracing có kiểm soát để tra cứu notification ID, delivery ID, attempt ID và tenant cụ thể.

## 15. Kiểm thử duplicate và mất kết quả

Các test phải tái tạo race và crash window, không chỉ kiểm tra sender gọi một lần trong happy path:

1. **Duplicate event:** gửi cùng `event_id` hai lần; chỉ một notification/delivery được tạo.
2. **Concurrent event:** hai request xử lý cùng event đồng thời; unique constraint chỉ cho một request tạo outbox.
3. **Multiple destinations:** cùng notification gửi tới hai destination hợp lệ tạo đúng hai delivery.
4. **Duplicate retry:** cùng delivery được schedule lại nhiều lần nhưng giữ nguyên delivery ID và idempotency key.
5. **Concurrent workers:** hai worker cùng claim; chỉ một worker nhận được lease hợp lệ.
6. **Lease expiry:** worker A hết lease, worker B claim; completion cũ của A không ghi đè trạng thái B.
7. **Slow request:** HTTP timeout và lease/heartbeat không khiến hai worker chủ động gửi cùng lúc.
8. **Slack success, DB failure:** giả lập Slack accepted rồi lỗi trước khi DB commit; delivery thành UNKNOWN và đi qua reconciliation policy.
9. **Read timeout:** không đánh dấu chắc chắn failed; ghi attempt outcome mơ hồ.
10. **Connect failure:** nếu chứng minh request chưa được gửi, retry theo policy.
11. **429:** đọc `Retry-After`, giữ cùng delivery ID và không tạo message retry sớm.
12. **API rejection:** `ok=false` không chuyển ACCEPTED.
13. **Reconciliation finds one:** lưu channel/ts và đóng UNKNOWN thành ACCEPTED.
14. **Reconciliation finds multiple:** báo duplicate và không replay.
15. **Reconciliation inconclusive:** giữ UNKNOWN hoặc MANUAL_REVIEW, không retry mù.
16. **Webhook ambiguity:** không giả định body `ok` có message timestamp để đối soát.
17. **Manual replay:** có audit, kiểm tra idempotency và useful deadline.
18. **Interaction double-click:** hai action không phân công incident hai lần.

Để test worker đồng thời, dùng hai thread/worker và database test thật hoặc containerized database có hỗ trợ locking. Mock repository không chứng minh `FOR UPDATE SKIP LOCKED` hay unique constraint hoạt động đúng khi có race.

## 16. Runbook khi channel xuất hiện message trùng

Khi phát hiện một alert xuất hiện nhiều lần:

1. Thu thập marker/reference trong message, channel, workspace và timestamp.
2. Tìm delivery ID, notification ID và toàn bộ attempt history liên quan.
3. So sánh `event_id` và idempotency key để xác định event có bị xử lý lặp.
4. Kiểm tra worker ID, attempt ID, lease expiry và thời điểm claim.
5. Đối chiếu HTTP request/response, timeout phase và DB commit log.
6. Xác định duplicate đến từ event replay, concurrent claim, ambiguous timeout hay replay thủ công.
7. Tạm dừng retry/replay cho phạm vi bị ảnh hưởng nếu còn nguy cơ tạo thêm message.
8. Nếu có message reference, cân nhắc cập nhật/xóa message thừa theo policy và quyền được cấp; lưu audit.
9. Sửa unique key, claim, lease, timeout hoặc reconciliation tùy nguyên nhân.
10. Chạy test race/crash window trước khi resume worker.

Không xóa hàng loạt delivery record hoặc reset `attempt_count` để làm queue chạy lại. Giữ lịch sử để tìm ra request nào đã tới Slack và tránh lặp lại side effect.

## 17. Checklist chống message trùng

- Event, notification, delivery và attempt có ID riêng.
- Idempotency key ổn định qua retry và có phạm vi tenant/destination phù hợp.
- Database có unique constraint bảo vệ insert đồng thời.
- Event receipt, thay đổi nghiệp vụ và outbox được commit trong cùng transaction.
- Worker claim job nguyên tử bằng lock/lease hoặc queue semantics đã kiểm chứng.
- Lease có heartbeat/timeout hợp lý và attempt ID dùng để fencing cập nhật DB.
- Network call thực hiện ngoài transaction database.
- Chỉ attempt còn quyền sở hữu mới được ghi kết quả.
- Timeout sau khi gửi được phân loại UNKNOWN thay vì chắc chắn FAILED.
- UNKNOWN được đối soát trước khi replay khi có thể.
- Web API lưu channel/ts khi success; webhook được hiểu là thiếu message reference.
- Retry tôn trọng 429/Retry-After và không tạo delivery ID mới.
- Interaction double-click và event retry được bảo vệ ở tầng nghiệp vụ.
- Attempt history, metric và audit đủ để tìm nguồn duplicate.
- Replay thủ công kiểm tra trạng thái, idempotency, useful deadline và quyền.
- Có test concurrent workers, crash sau Slack success, stale lease và reconciliation.

Tin Slack bị lặp thường là hệ quả của việc hệ thống không phân biệt event trùng, worker cùng claim và kết quả gửi mơ hồ. Hãy dùng outbox cùng idempotency key để chống tạo delivery lặp, claim nguyên tử và lease/fencing để kiểm soát worker, rồi lưu attempt history để điều tra. Khi Slack có thể đã nhận request nhưng ứng dụng mất response, chuyển sang UNKNOWN và đối soát trước khi quyết định replay. Cách làm này giảm duplicate và giữ được tính trung thực của trạng thái delivery mà không hứa hẹn exactly-once vượt quá khả năng của API bên ngoài.
