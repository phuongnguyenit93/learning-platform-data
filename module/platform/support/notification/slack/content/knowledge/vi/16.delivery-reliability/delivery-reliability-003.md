# Khóa chống lặp theo sự kiện, người nhận và mục đích thông báo

Trong module `SUPPORT_NOTIFICATION_SLACK`, một sự kiện nghiệp vụ có thể được phát lại bởi message broker, xử lý lại sau timeout hoặc được nhiều instance Java/Spring tiếp nhận gần như đồng thời. Nếu mỗi lần tiếp nhận đều tạo một message Slack mới, channel sẽ nhận nhiều cảnh báo giống nhau. Bộ gửi cần một khóa chống lặp để nhận diện cùng một ý định thông báo và chỉ tạo một bản ghi gửi cho ý định đó.

Một khóa phù hợp thường được xác định từ ba thành phần: **sự kiện**, **người nhận** và **mục đích thông báo**. Cùng một sự kiện gửi đến hai channel là hai lần giao hợp lệ; cùng một sự kiện gửi một lần thông báo mở sự cố và một lần thông báo khắc phục cũng là hai ý định khác nhau. Ngược lại, broker phát lại cùng sự kiện cho cùng người nhận với cùng mục đích phải được xem là bản lặp.

## Vì sao cần khóa chống lặp?

Nguồn tạo cảnh báo có thể gửi lại một event vì nhiều lý do:

- Message broker giao lại khi consumer chưa ACK hoặc bị khởi động lại.
- API nghiệp vụ nhận request lặp do client retry.
- Worker gửi Slack timeout và không biết Slack đã nhận message hay chưa.
- Nhiều instance xử lý cùng một event trong khoảng thời gian gần nhau.
- Nhân viên vận hành replay một bản ghi để phục hồi sau sự cố.

Nếu không có khóa ổn định, mỗi lần xử lý lại có thể tạo một notification mới. Người nhận thấy cùng một nội dung lặp nhiều lần, khó xác định cảnh báo mới hay chỉ là lần giao lại.

Khóa chống lặp giúp ứng dụng nhận diện cùng một **ý định gửi** trước khi tạo bản ghi notification. Nó không đảm bảo Slack chỉ hiển thị một message trong mọi tình huống: Slack Web API và Incoming Webhooks không cung cấp idempotency key tổng quát cho mọi thao tác gửi. Vì vậy, cần kết hợp khóa ở database, trạng thái gửi và chính sách xử lý kết quả không xác định sau timeout.

## Cấu tạo khóa từ ba thành phần

| Thành phần | Đại diện cho | Ví dụ |
| --- | --- | --- |
| Sự kiện (`event_id`) | Một lần thay đổi nghiệp vụ có danh tính ổn định | `INC-2048:opened:v1`, `DEPLOY-771:completed` |
| Người nhận (`recipient`) | Workspace và đích nhận cụ thể | Team `T0123` cùng channel `C0456`; hoặc user ID trong workspace |
| Mục đích (`purpose`) | Loại thông báo mà ứng dụng muốn gửi | `INCIDENT_OPENED`, `INCIDENT_RESOLVED`, `DEPLOYMENT_FAILED` |

Một khóa logic có thể biểu diễn như sau:

```text
event_id       = INC-2048:opened:v1
team_id        = T0123456789
recipient_type = CHANNEL
recipient_id   = C0123456789
purpose        = INCIDENT_OPENED
```

Nếu cùng bộ giá trị này xuất hiện lần nữa, ứng dụng coi đó là cùng một ý định gửi. Nếu thay đổi một trong các thành phần, đó có thể là ý định gửi khác và cần đánh giá theo nghiệp vụ.

Ví dụ:

| Sự kiện | Người nhận | Mục đích | Kết quả chống lặp |
| --- | --- | --- | --- |
| `INC-2048:opened:v1` | `T1/C1` | `INCIDENT_OPENED` | Tạo một notification |
| `INC-2048:opened:v1` | `T1/C1` | `INCIDENT_OPENED` | Bản lặp, không tạo notification thứ hai |
| `INC-2048:opened:v1` | `T1/C2` | `INCIDENT_OPENED` | Notification riêng cho channel thứ hai |
| `INC-2048:opened:v1` | `T1/C1` | `INCIDENT_RESOLVED` | Mục đích khác, được tạo notification riêng |
| `INC-2048:opened:v2` | `T1/C1` | `INCIDENT_OPENED` | Phiên bản sự kiện khác, nếu nghiệp vụ định nghĩa là lần thông báo mới |

Không dùng riêng nội dung message làm khóa. Hai sự kiện khác nhau có thể tạo ra văn bản giống nhau; ngược lại, cùng một sự kiện có thể được render lại với timestamp hoặc cách diễn đạt khác nhau. Khóa phải dựa trên danh tính nghiệp vụ, không dựa trên chuỗi hiển thị.

## Chọn định danh sự kiện ổn định

`event_id` cần được tạo một lần ở nguồn phát sinh sự kiện và giữ nguyên qua mọi lần giao lại. Nếu message broker cung cấp event ID ổn định, hãy dùng ID đó cùng tenant hoặc nguồn phát sinh. Nếu ứng dụng tự tạo event, lưu ID trong cùng transaction với thay đổi nghiệp vụ và outbox.

Không tạo UUID mới mỗi lần consumer nhận lại message. Nếu làm vậy, mỗi lần retry sẽ trông như một sự kiện hoàn toàn mới và khóa chống lặp không còn tác dụng.

Khi hệ thống nguồn không có event ID, hãy tạo một khóa nghiệp vụ ổn định từ danh tính đối tượng và lần chuyển trạng thái. Ví dụ `incident_id + transition_sequence` có thể nhận diện một lần mở hoặc đóng sự cố. Không dùng thời điểm hiện tại làm thành phần duy nhất, vì cùng một sự kiện được xử lý lại sẽ nhận timestamp khác nhau.

Nếu một đối tượng có nhiều lần chuyển trạng thái cùng loại, phải có sequence hoặc version để phân biệt. Ví dụ một sự cố được mở, đóng, rồi mở lại cần các event ID khác nhau. Dùng chỉ `incident_id + INCIDENT_OPENED` sẽ vô tình chặn lần mở lại hợp lệ.

## Xác định người nhận theo ID Slack

Người nhận phải được chuẩn hóa thành định danh ổn định trong đúng workspace:

- Với channel: dùng `team_id` cùng `channel_id`.
- Với người dùng: dùng `team_id` cùng `user_id`, hoặc conversation ID nếu nghiệp vụ định nghĩa đích là một DM cụ thể.
- Với Incoming Webhook: dùng một recipient key nội bộ ổn định gắn với cấu hình webhook đã quản lý; không dùng chính webhook URL làm khóa vì URL là secret.

Không dùng tên channel như `#alerts`, tên hiển thị hoặc email làm định danh chính. Tên có thể thay đổi hoặc không duy nhất giữa workspace. Với Web API, `channel_id` là giá trị truyền vào `chat.postMessage`; với DM, cần xác định rõ ứng dụng đang chống lặp theo user hay theo conversation để không tạo hai ý nghĩa recipient khác nhau.

Nếu route key `production-critical` được ánh xạ sang channel ID, cần quyết định khóa chống lặp theo route logic hay theo đích thực tế. Thông thường, dùng team ID và recipient ID thực tế giúp cùng một channel không nhận trùng chỉ vì route alias đổi tên. Nếu nghiệp vụ cần coi hai route alias là hai mục đích khác nhau, đưa route key vào thành phần purpose hoặc route scope một cách có chủ đích.

## Mục đích thông báo phải có mã ổn định

`purpose` mô tả lý do gửi, không phải nội dung văn bản. Nên định nghĩa enum hoặc mã nghiệp vụ ổn định, ví dụ:

```java
public enum SlackNotificationPurpose {
    INCIDENT_OPENED,
    INCIDENT_UPDATED,
    INCIDENT_RESOLVED,
    DEPLOYMENT_STARTED,
    DEPLOYMENT_COMPLETED,
    DEPLOYMENT_FAILED
}
```

Không dùng tiêu đề hiển thị như `"Cảnh báo production"` làm purpose. Nội dung và ngôn ngữ có thể thay đổi, nhưng mã purpose cần giữ ổn định để dữ liệu cũ vẫn đối chiếu được.

Nếu cùng một loại thông báo cần gửi lại có chủ đích, hãy biểu diễn lần phát mới bằng event version, occurrence number hoặc resend request ID được audit. Không thêm thời gian hiện tại vào khóa mỗi lần gửi chỉ để né cơ chế chống lặp.

## Biểu diễn khóa bằng các cột riêng trong database

Khi có thể, lưu từng thành phần thành cột và đặt unique constraint trên tổ hợp. Cách này dễ truy vấn, dễ kiểm tra xung đột và tránh lỗi do nối chuỗi bằng dấu phân cách.

Ví dụ PostgreSQL:

```sql
CREATE TABLE slack_notification_intent (
    id UUID PRIMARY KEY,
    tenant_id VARCHAR(100) NOT NULL,
    event_id VARCHAR(200) NOT NULL,
    team_id VARCHAR(80) NOT NULL,
    recipient_type VARCHAR(20) NOT NULL,
    recipient_id VARCHAR(120) NOT NULL,
    purpose VARCHAR(80) NOT NULL,
    event_version VARCHAR(80) NOT NULL DEFAULT '1',
    payload JSONB NOT NULL,
    payload_hash VARCHAR(64) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    UNIQUE (
        tenant_id,
        event_id,
        team_id,
        recipient_type,
        recipient_id,
        purpose,
        event_version
    )
);
```

Các cột trong unique constraint xác định một ý định gửi. `tenant_id` ngăn hai tenant độc lập có cùng event ID vô tình chặn nhau. `event_version` cần thiết nếu cùng một event có các phiên bản thông báo riêng; nếu `event_id` đã bao gồm version, có thể bỏ trường này để tránh lưu trùng thông tin.

Nếu muốn tạo một chuỗi `idempotency_key` để truyền giữa các service, hãy serialize các thành phần theo định dạng canonical có quy tắc rõ ràng rồi hash, ví dụ SHA-256. Không nối chuỗi tùy tiện bằng dấu `:` nếu các thành phần có thể chứa dấu đó. Dù dùng hash, vẫn nên lưu các thành phần gốc để điều tra và đặt unique constraint ở database trên khóa đã chuẩn hóa.

## Tạo notification nguyên tử để chống race condition

Hai instance có thể cùng nhận một event và cùng kiểm tra rằng khóa chưa tồn tại. Nếu cả hai đều insert mà không có ràng buộc duy nhất, hai notification sẽ được tạo. Mẫu `check-then-insert` ở tầng Java không đủ an toàn khi có concurrency.

Hãy để database quyết định tính duy nhất bằng unique constraint và thao tác insert nguyên tử:

```sql
INSERT INTO slack_notification_intent (
    id, tenant_id, event_id, team_id, recipient_type, recipient_id,
    purpose, event_version, payload, payload_hash, status, created_at
)
VALUES (
    :id, :tenant_id, :event_id, :team_id, :recipient_type, :recipient_id,
    :purpose, :event_version, CAST(:payload AS JSONB), :payload_hash,
    'PENDING', now()
)
ON CONFLICT (
    tenant_id, event_id, team_id, recipient_type, recipient_id,
    purpose, event_version
)
DO NOTHING
RETURNING id;
```

Nếu câu lệnh trả về ID, notification mới đã được tạo. Nếu không trả hàng nào, một ý định gửi có cùng khóa đã tồn tại. Ứng dụng có thể đọc bản ghi hiện có để xác định trạng thái và trả kết quả xử lý trùng cho consumer.

Không xóa bản ghi hiện có rồi insert lại chỉ vì event được giao lần nữa. Nếu bản ghi cũ đã `SENT`, việc insert lại có thể tạo message trùng. Nếu bản ghi cũ `PENDING` hoặc `FAILED`, áp dụng quy trình state machine và replay có kiểm soát thay vì bỏ qua khóa duy nhất.

## Kết hợp transactional outbox

Khi notification phát sinh từ thay đổi nghiệp vụ trong cùng database, tạo intent/outbox trong cùng transaction:

```java
@Transactional
public void openIncident(Incident incident, String eventId) {
    incidentRepository.save(incident);

    for (SlackRecipient recipient : recipientPolicy.forIncident(incident)) {
        SlackNotificationIntent intent = SlackNotificationIntent.pending(
            incident.getTenantId(),
            eventId,
            recipient.teamId(),
            recipient.type(),
            recipient.id(),
            SlackNotificationPurpose.INCIDENT_OPENED,
            incident.getVersion(),
            incident.toSlackPayload());

        intentRepository.insertIfAbsent(intent);
    }
}
```

`insertIfAbsent` cần dựa trên unique constraint hoặc `ON CONFLICT DO NOTHING`, không phải truy vấn tồn tại rồi insert trong hai bước không khóa. Nếu cùng event được broker giao lại, database giữ nguyên một intent cho từng recipient và purpose.

Worker sau đó claim intent, gửi bằng Incoming Webhook hoặc Web API, rồi cập nhật trạng thái. Retry phải sử dụng cùng intent và cùng khóa. Mỗi lần gọi Slack có thể có attempt ID riêng, nhưng attempt ID không được đưa vào idempotency key vì như vậy mỗi retry lại trở thành một ý định mới.

## Xử lý cùng khóa nhưng payload khác nhau

Một trường hợp cần phát hiện là cùng một bộ event, recipient và purpose nhưng payload lại khác. Có thể do nguồn event tái sử dụng ID sai, dữ liệu nghiệp vụ thay đổi sau lần tạo đầu hoặc template được render khác nhau.

Lưu `payload_hash` hoặc version của payload để nhận biết tình huống này. Khi khóa đã tồn tại:

- Nếu payload hash giống nhau, coi là bản giao lại bình thường.
- Nếu payload hash khác nhau, ghi nhận conflict và kiểm tra nguyên nhân.
- Chỉ cập nhật payload hiện có nếu nghiệp vụ định nghĩa rõ chính sách coalesce/latest-wins và notification chưa được gửi.
- Nếu cần gửi một cập nhật mới, tạo event version hoặc purpose mới thay vì sửa lịch sử của intent cũ.

Không âm thầm ghi đè payload của notification đã `SENT`. Nếu message Slack cần được cập nhật thay vì tạo message mới, dùng quy trình cập nhật message riêng với `channel_id` và `ts` của message đã gửi, cùng quyền API phù hợp.

## Phân biệt chống lặp khi tạo intent và chống gửi trùng sau timeout

Hai vấn đề thường bị nhầm:

1. **Duplicate event/intent:** cùng event được consumer xử lý nhiều lần. Unique key ở database ngăn tạo nhiều intent.
2. **Duplicate delivery:** Slack có thể đã nhận message nhưng ứng dụng timeout trước khi lưu trạng thái `SENT`. Nếu worker retry, Slack có thể nhận thêm một message.

Khóa chống lặp theo event, recipient và purpose giải quyết tốt vấn đề thứ nhất. Nó không tự giải quyết vấn đề thứ hai vì Slack không nhận khóa đó như một idempotency token tổng quát cho `chat.postMessage` hoặc Incoming Webhook.

Để giảm rủi ro duplicate delivery:

- Lưu intent trước khi gọi Slack và quản lý attempt riêng.
- Khi timeout, đánh dấu kết quả chưa xác định thay vì giả định chắc chắn thất bại.
- Đưa correlation ID hoặc event reference ngắn vào message để người vận hành nhận diện bản trùng.
- Đối soát message nếu có thể và phù hợp với scope/quyền đọc.
- Chọn chính sách retry rõ ràng: ưu tiên không mất cảnh báo hay ưu tiên hạn chế gửi trùng, theo mức độ quan trọng của loại thông báo.

Không tuyên bố exactly-once delivery chỉ vì database có unique constraint. Unique constraint bảo đảm một intent logic; nó không thể tạo transaction phân tán nguyên tử giữa database và Slack.

## Replay thủ công và lần gửi lại có chủ đích

Replay là thao tác vận hành có thể cần thiết sau khi sửa token, scope hoặc channel. Cần phân biệt replay một intent chưa gửi thành công với tạo một thông báo mới có chủ đích:

| Tình huống | Cách xử lý |
| --- | --- |
| Event được broker giao lại | Giữ nguyên event ID, recipient và purpose; không tạo intent mới |
| Intent `PENDING` được worker retry | Giữ nguyên khóa; tạo attempt mới trong cùng intent |
| Intent `FAILED` sau khi đã sửa cấu hình | Dùng thao tác replay có audit và chính sách trạng thái rõ ràng |
| Muốn gửi lại thông báo đã `SENT` theo yêu cầu vận hành | Tạo resend request/generation riêng, ghi người yêu cầu và lý do |
| Sự kiện nghiệp vụ có lần chuyển trạng thái mới | Tạo event ID/version mới hoặc purpose mới theo mô hình nghiệp vụ |

Không thêm timestamp hiện tại vào khóa để mọi thao tác replay tự động vượt qua deduplication. Cách đó làm mất ý nghĩa của khóa và có thể khiến một vòng retry tạo vô hạn message.

## Thời gian lưu khóa và dữ liệu chống lặp

Nếu xóa intent hoặc deduplication record quá sớm, một event cũ được replay sau đó có thể tạo notification mới. Thời gian giữ khóa phải dài hơn khoảng thời gian nguồn có thể phát lại event, retry của worker, thời gian xử lý dead-letter queue và cửa sổ replay vận hành.

Với hệ thống cần giữ lịch sử lâu, có thể lưu một deduplication ledger/tombstone nhỏ sau khi archive payload. Giữ các trường định danh và trạng thái kết thúc đủ lâu để chặn bản lặp; xóa hoặc ẩn payload theo chính sách lưu trữ dữ liệu riêng. Nếu partition bảng theo thời gian, cần bảo đảm unique constraint vẫn có hiệu lực trên phạm vi chống lặp mong muốn; một số cách partition có thể buộc khóa unique phải bao gồm partition key và làm thay đổi ngữ nghĩa chống lặp.

Không đặt TTL ngắn hơn retry horizon chỉ để giảm dung lượng. Nếu khóa hết hạn trước khi broker dừng replay, cùng một event có thể lại được xem như mới.

## Kiểm thử khóa chống lặp

Unit test nên xác minh cách chuẩn hóa thành phần và quy tắc tạo khóa. Repository integration test cần chạy đồng thời để xác nhận unique constraint hoạt động thực tế.

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Cùng event, recipient và purpose được nhận hai lần | Chỉ một intent được tạo |
| Cùng event gửi đến hai channel khác nhau | Hai intent riêng được tạo |
| Cùng event/recipient nhưng purpose khác | Hai intent riêng được tạo |
| Cùng event nhưng tenant khác | Không chặn nhầm giữa hai tenant |
| Event được broker giao lại với cùng ID | Khóa giữ nguyên và không tạo notification mới |
| Cùng khóa, payload hash khác | Ghi nhận conflict theo chính sách |
| Hai worker insert đồng thời | Unique constraint chỉ cho phép một bản ghi |
| Retry một intent | Giữ nguyên idempotency key, tạo attempt mới |
| Resend có chủ đích | Có generation/request ID riêng và audit |
| Xóa payload nhưng giữ tombstone | Event cũ vẫn bị nhận diện là bản lặp trong retention window |
| Channel đổi tên nhưng ID không đổi | Khóa recipient không đổi |
| Route chuyển sang channel ID mới | Recipient identity thay đổi theo đích thực tế; chính sách cho phép intent mới được xác định rõ |

Với concurrency test, khởi chạy nhiều transaction cùng insert một composite key và xác nhận chỉ một transaction tạo được bản ghi. Với integration test Slack, xác nhận retry ở tầng ứng dụng không tạo intent thứ hai; kiểm thử timeout cần mô phỏng riêng vì kết quả giao nhận thực tế có thể không xác định.

## Nguyên tắc triển khai

- Tạo khóa từ event ID ổn định, recipient đã chuẩn hóa và purpose có mã cố định.
- Bao gồm tenant/workspace context để tránh xung đột giữa các phạm vi độc lập.
- Dùng team ID cùng channel ID hoặc user ID; không dùng tên channel hay webhook URL làm recipient identity.
- Dùng unique constraint và insert nguyên tử; không dựa riêng vào check-then-insert trong Java.
- Giữ nguyên khóa qua mọi lần retry; attempt ID chỉ định danh một lần thử.
- Phát hiện cùng khóa nhưng payload khác và xử lý theo chính sách rõ ràng.
- Giữ deduplication record lâu hơn event replay/retry window.
- Audit replay và resend có chủ đích bằng generation hoặc request ID riêng.
- Phân biệt chống lặp intent với duplicate delivery sau timeout; không tuyên bố exactly-once nếu Slack không hỗ trợ bảo đảm đó.

Khóa chống lặp theo sự kiện, người nhận và mục đích tạo ra một định nghĩa rõ ràng về “cùng một thông báo”. Khi danh tính sự kiện ổn định, recipient được chuẩn hóa bằng ID Slack, purpose được mã hóa cố định và database bảo vệ tổ hợp bằng unique constraint, ứng dụng Java/Spring có thể xử lý event replay và nhiều worker mà không tạo hàng loạt notification trùng. Phần giao nhận tới Slack vẫn cần state machine, retry có kiểm soát và cách xử lý riêng cho timeout không xác định.
