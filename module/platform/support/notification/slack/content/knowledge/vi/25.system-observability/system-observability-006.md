# Lưu channel, `ts` hoặc file ID làm bằng chứng phản hồi gửi

## Bằng chứng gửi phải gắn với response thực tế của Slack

Một notification service cần trả lời được những câu hỏi vận hành: sự kiện nào đã tạo yêu cầu gửi, ứng dụng đã gọi Slack bằng phương thức nào, Slack phản hồi ra sao, message hoặc file nào được tạo và có thể truy vết kết quả bằng định danh nào. Chỉ lưu một cờ `sent=true` hoặc một dòng log “send success” không đủ để điều tra, cập nhật message, đối soát timeout hay quản lý file về sau.

Với Slack Web API, response thành công thường cung cấp các định danh có thể lưu làm bằng chứng:

- `channel`: channel/conversation mà Slack xác nhận đã nhận message.
- `ts`: timestamp định danh message do Slack tạo.
- `file_id`: định danh file Slack được cấp trong quy trình upload.
- `scheduled_message_id`: định danh một lịch gửi đang chờ, không phải `ts` của message đã đăng.

Các định danh này có ý nghĩa khác nhau. `channel` và `ts` định vị một message; `file_id` định vị một file; `scheduled_message_id` định vị một scheduled message chưa được đăng. Không gộp chúng vào một cột `resource_id` mà không có `resource_type`.

```mermaid
flowchart TD
    A[Event nghiệp vụ] --> B[Delivery record và attempt]
    B --> C{Transport hoặc method}
    C -->|chat.postMessage| D[Slack trả ok, channel, ts]
    C -->|Incoming Webhook| E[Slack trả HTTP/body ok]
    C -->|External file upload| F[Slack cấp file_id]
    C -->|chat.scheduleMessage| G[Slack trả scheduled_message_id]
    D --> H[Lưu evidence theo đúng loại]
    E --> H
    F --> I[Upload bytes và complete upload]
    I --> H
    G --> H
    H --> J[Quan sát, đối soát và vòng đời tài nguyên]
```

Với module `SUPPORT_NOTIFICATION_SLACK`, evidence cần được lưu cùng workspace, đích gửi và event ID để có thể xác minh cảnh báo nào đã được Slack chấp nhận. Bằng chứng này không có nghĩa người dùng đã đọc hoặc nhìn thấy message.

## Phân biệt Slack chấp nhận request với người nhận đã xem message

Một response `ok=true` từ Slack Web API xác nhận method đã thực hiện thành công theo hợp đồng API và trả về resource tương ứng. Nó không chứng minh:

- Tất cả thành viên channel đã nhận notification push.
- Người trực đã đọc hoặc hiểu nội dung.
- Người dùng đã mở link hoặc xử lý ticket.
- File đã được mọi người có quyền truy cập hoặc tải xuống.
- Một hành động nghiệp vụ trong hệ thống nguồn đã hoàn tất.

Do đó, nên dùng tên trạng thái chính xác như `SLACK_ACCEPTED`, `MESSAGE_CREATED` hoặc `FILE_SHARED`. Tránh dùng `READ`, `ACKNOWLEDGED_BY_USER` hay `BUSINESS_COMPLETED` chỉ dựa trên response gửi của Slack.

| Tín hiệu | Có thể kết luận | Không thể kết luận |
|---|---|---|
| `chat.postMessage` trả `ok=true`, `channel`, `ts` | Slack API đã chấp nhận tạo message và cung cấp định danh | Người nhận đã đọc message |
| Incoming Webhook trả HTTP thành công và body `ok` | Webhook endpoint đã chấp nhận request theo response | Channel/`ts` nào đã được tạo nếu response không cung cấp các field đó |
| Upload URL được cấp và có `file_id` | Slack đã cấp thông tin cho một quy trình upload | Bytes đã upload xong hoặc file đã được chia sẻ |
| Upload và `files.completeUploadExternal` thành công | Quy trình upload/hoàn tất đã được Slack xác nhận | Người nhận đã mở hoặc tải file |
| `chat.scheduleMessage` trả `scheduled_message_id` | Scheduled message đã được tạo | Message đã xuất hiện trong channel |
| Event message nhận qua Events API | Ứng dụng đã nhận event mô tả message theo payload | Người dùng đã đọc message hoặc event đến ngay lập tức |

Nếu cần xác nhận nghiệp vụ, hãy nhận kết quả từ hệ thống nguồn. Nếu cần xác nhận người nhận đã đọc, phải có một tương tác riêng hoặc cơ chế đo lường được thiết kế rõ ràng; không suy ra từ `ts`.

## Bằng chứng từ `chat.postMessage`: lưu `channel` và `ts`

Khi gọi `chat.postMessage`, Slack trả JSON response. Với request thành công, các field quan trọng thường gồm `ok`, `channel`, `ts` và thông tin message. Ứng dụng nên lưu chính xác `channel` và `ts` từ response thay vì tự dựng chúng từ cấu hình hoặc thời điểm gửi.

Ví dụ response rút gọn:

```json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1734000000.000100",
  "message": {
    "text": "Ticket SUP-4821 cần được xử lý"
  }
}
```

### Giữ `ts` dưới dạng chuỗi

`ts` là giá trị timestamp Slack dùng để định danh message. Lưu nguyên văn dưới dạng `VARCHAR`/string, bao gồm dấu chấm và phần thập phân. Không chuyển sang `double`, không làm tròn, không đổi sang milliseconds rồi dựng lại.

Ví dụ:

```java
String messageTs = response.getTs();
String channelId = response.getChannel();
```

Khi gọi `chat.update` hoặc `chat.delete`, cần đúng `channel` và `ts` của message. Khi trả lời thread, dùng `thread_ts` của message gốc; vẫn lưu `ts` riêng của reply mới. Nếu chỉ lưu timestamp của root, ứng dụng sẽ không xác định được chính xác reply cần cập nhật hoặc xóa.

### Chỉ ghi nhận thành công khi `ok` là true

HTTP `200` không đủ để đánh dấu thành công. Slack Web API có thể trả HTTP `200` với JSON `ok:false` và `error` như `not_in_channel`, `channel_not_found` hoặc `invalid_blocks`.

Ví dụ xử lý:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(destination.channelId())
    .text(messageText)
);

if (!response.isOk()) {
    deliveryRepository.markFailed(
        deliveryId,
        response.getError()
    );
    return;
}

deliveryRepository.recordMessageEvidence(
    deliveryId,
    response.getChannel(),
    response.getTs()
);
```

Đây là ví dụ rút gọn. Cần kiểm tra response có đủ `channel` và `ts` trước khi ghi evidence; nếu `ok=true` nhưng thiếu định danh cần thiết, lưu trạng thái response bất thường để điều tra thay vì tự tạo giá trị. Tên accessor phụ thuộc phiên bản Slack SDK đã pin.

## Incoming Webhook: lưu acknowledgment đúng mức

Incoming Webhooks thường trả HTTP response thành công với body đơn giản như `ok`. Response này không cung cấp `channel` và `ts` như `chat.postMessage`.

Với webhook, evidence phù hợp có thể gồm:

- Transport là `INCOMING_WEBHOOK`.
- Destination key nội bộ và workspace/channel đã cấu hình cho webhook.
- HTTP status.
- Body response đã chuẩn hóa, ví dụ `ok`.
- Thời gian request, thời gian response và latency.
- Delivery ID, event ID và attempt ID.

Không điền `message_ts` bằng thời điểm gửi hoặc tự suy luận từ body `ok`. Không ghi Incoming Webhook URL vào evidence; URL đó là credential. Nếu nghiệp vụ cần `ts` để update/delete/reply, cân nhắc dùng Web API `chat.postMessage` hoặc thiết kế một luồng reconciliation riêng có quyền đọc phù hợp.

Events API có thể gửi event mô tả message sau khi webhook đăng thành công, nhưng đây là luồng bất đồng bộ. Event có thể đến muộn, bị retry hoặc không có đủ thông tin để ghép duy nhất với delivery nếu ứng dụng không gắn correlation reference. Không coi việc chưa nhận event là bằng chứng webhook thất bại.

## File upload: phân biệt `file_id` với trạng thái chia sẻ

Luồng external file upload của Slack thường gồm ba giai đoạn:

1. Gọi `files.getUploadURLExternal` để lấy `upload_url` và `file_id`.
2. Upload bytes tới URL được cấp.
3. Gọi `files.completeUploadExternal` để hoàn tất file và chia sẻ tới conversation nếu request chỉ định channel phù hợp.

`file_id` là định danh resource Slack, nhưng việc nhận được `file_id` chưa chứng minh bytes đã upload hoặc file đã được chia sẻ. Cần lưu tiến trình từng bước:

| Trạng thái nội bộ | Evidence đã có | Ý nghĩa |
|---|---|---|
| `UPLOAD_URL_ISSUED` | `file_id` và metadata upload; upload URL chỉ giữ tạm thời nếu cần | Slack đã cấp một upload target |
| `BYTES_UPLOADED` | Upload endpoint xác nhận nhận bytes | Bytes đã được truyền theo response upload |
| `UPLOAD_COMPLETED` | `files.completeUploadExternal` trả `ok=true` | Slack xác nhận hoàn tất quy trình file |
| `FILE_SHARED` | Response hoàn tất xác nhận chia sẻ tới channel hoặc conversation theo method | File được chia sẻ trong ngữ cảnh đã yêu cầu |
| `UNKNOWN` | Timeout hoặc mất response ở một bước | Cần đối soát trước khi lặp side effect |

Lưu `file_id`, workspace ID, channel ID (nếu đã chia sẻ), source resource ID, tên file đã làm sạch, kích thước, content type và thời điểm hoàn tất. Không lưu upload URL lâu dài vì nó là capability URL tạm thời. Không coi một `file_id` được cấp trước upload là bằng chứng file đã có nội dung.

### Lưu nhiều resource cho một message

Một Slack message có thể chứa nhiều file hoặc tham chiếu nhiều tài nguyên. Không nhồi tất cả file ID vào một cột text không cấu trúc nếu cần cập nhật, xóa hoặc đối soát từng file. Dùng bảng resource riêng với `resource_type`, `resource_id`, trạng thái và quan hệ tới delivery/message.

Một file cũng có thể được chia sẻ ở nhiều conversation tùy API và chính sách. Nếu cần theo dõi từng lần chia sẻ, tách `file_id` khỏi bảng `slack_file_share` để lưu channel, thời gian và kết quả cho từng share operation.

## Scheduled message: `scheduled_message_id` không phải `ts`

Nếu dùng `chat.scheduleMessage`, Slack trả `scheduled_message_id` để định danh lịch chờ. Trước thời điểm đăng, message chưa có `ts` của message đã xuất hiện trong channel. Lưu scheduled ID riêng và trạng thái `SCHEDULED`.

Khi message được đăng, ứng dụng có thể lấy `channel`/`ts` từ event hoặc API phù hợp nếu cần quản lý vòng đời message. Không ghi `scheduled_message_id` vào cột `message_ts`. Khi hủy lịch bằng `chat.deleteScheduledMessage`, sử dụng đúng channel và scheduled ID.

## Thiết kế bảng lưu delivery evidence

Nên tách dữ liệu sự kiện, lần thử gửi và resource được tạo. Một delivery có thể có nhiều attempt; một attempt có thể tạo message hoặc file resource; một message có thể liên quan nhiều file.

### Bảng delivery

```sql
CREATE TABLE slack_delivery (
    id                  UUID PRIMARY KEY,
    event_id            VARCHAR(128) NOT NULL,
    workspace_id        VARCHAR(64) NOT NULL,
    destination_key     VARCHAR(64) NOT NULL,
    transport           VARCHAR(32) NOT NULL,
    method_name         VARCHAR(64),
    delivery_status     VARCHAR(24) NOT NULL,
    created_at          TIMESTAMP NOT NULL,
    updated_at          TIMESTAMP NOT NULL,
    UNIQUE (workspace_id, event_id, destination_key, transport)
);
```

### Bảng attempt

```sql
CREATE TABLE slack_delivery_attempt (
    id                  UUID PRIMARY KEY,
    delivery_id         UUID NOT NULL,
    attempt_number      INTEGER NOT NULL,
    request_started_at  TIMESTAMP NOT NULL,
    response_received_at TIMESTAMP,
    http_status         INTEGER,
    slack_ok            BOOLEAN,
    slack_error         VARCHAR(128),
    response_kind       VARCHAR(32),
    latency_ms          BIGINT,
    attempt_status      VARCHAR(24) NOT NULL,
    created_at          TIMESTAMP NOT NULL,
    UNIQUE (delivery_id, attempt_number)
);
```

### Bảng resource evidence

```sql
CREATE TABLE slack_delivery_resource (
    id                  UUID PRIMARY KEY,
    delivery_id         UUID NOT NULL,
    attempt_id          UUID,
    resource_type       VARCHAR(32) NOT NULL,
    workspace_id        VARCHAR(64) NOT NULL,
    channel_id          VARCHAR(64),
    message_ts          VARCHAR(32),
    thread_ts           VARCHAR(32),
    file_id             VARCHAR(64),
    scheduled_message_id VARCHAR(128),
    resource_status     VARCHAR(24) NOT NULL,
    created_at          TIMESTAMP NOT NULL
);
```

Đây là schema minh họa; kiểu UUID, timestamp, độ dài ID, foreign key và unique index cần điều chỉnh theo database. Có thể bổ sung `source_resource_id`, `payload_version` hoặc `permalink` nếu nghiệp vụ cần. Không lưu token, webhook URL, `response_url`, upload URL hoặc signed URL vào các bảng evidence này.

Các nguyên tắc schema:

- `slack_delivery` mô tả ý định gửi và đích nghiệp vụ.
- `slack_delivery_attempt` mô tả từng lần gọi API/webhook và kết quả transport.
- `slack_delivery_resource` lưu định danh resource Slack được tạo hoặc chia sẻ.
- `message_ts`, `thread_ts`, `file_id` và `scheduled_message_id` là các field khác nghĩa.
- `response_kind` cho biết response là Web API message, webhook acknowledgment, upload hay schedule.
- `slack_error` lưu mã lỗi đã làm sạch, không lưu nguyên response có thể chứa dữ liệu nhạy cảm.

## Lưu response an toàn và đủ để điều tra

Không nhất thiết phải lưu toàn bộ response JSON từ Slack. Response có thể chứa nội dung message, metadata user, file metadata hoặc URL nhạy cảm. Thay vào đó, trích xuất các field cần thiết và chuẩn hóa:

| Field evidence | Có nên lưu? | Ghi chú |
|---|---|---|
| HTTP status | Có | Hữu ích cho transport diagnostics |
| Slack `ok` | Có | Phân biệt method thành công/thất bại |
| `error` code | Có | Lưu mã, không cần response dump |
| `channel` | Có khi response cung cấp | Lưu cùng workspace context |
| `ts` | Có khi message được tạo | Lưu nguyên dạng string |
| `file_id` | Có khi file được cấp/tạo | Kèm trạng thái upload/share |
| `scheduled_message_id` | Có khi tạo lịch | Không nhầm với message ts |
| Latency và thời điểm | Có | Hỗ trợ SLO và điều tra |
| Token, Authorization header | Không | Credential tuyệt đối không lưu trong evidence |
| Webhook URL, `response_url`, upload URL | Không | Capability secret; redact hoàn toàn |
| Toàn bộ message payload | Chỉ khi có nhu cầu và retention rõ | Có thể chứa PII hoặc dữ liệu khách hàng |

Nếu cần giữ bản payload để kiểm toán, dùng kho audit riêng có phân quyền, mã hóa, retention và redaction; không đưa raw payload vào log ứng dụng mặc định. Một bản hash nội dung có thể hỗ trợ xác minh payload, nhưng không thay thế resource ID và không nên chứa dữ liệu có thể bị dò ngược nếu nội dung có entropy thấp.

## Xử lý cửa sổ lỗi khi Slack đã tạo resource nhưng database chưa lưu

Một rủi ro quan trọng xuất hiện khi Slack trả thành công nhưng database không lưu được response. Ví dụ:

1. Worker gọi `chat.postMessage`.
2. Slack tạo message và trả `ok=true`, `channel`, `ts`.
3. Worker dừng hoặc database lỗi trước khi lưu `ts`.
4. Delivery local vẫn ở `SENDING` hoặc `UNKNOWN`.
5. Worker phục hồi có thể gửi lại và tạo message trùng.

Không chuyển mọi delivery `SENDING` quá hạn về `PENDING` rồi retry ngay. Đánh dấu `UNKNOWN`, tìm lại evidence nếu có thể và áp dụng chính sách at-most-once/at-least-once đã chọn.

### Lưu ý định gửi trước side effect

Ghi delivery và attempt trước khi gọi Slack. Transaction database nên kết thúc trước network call; không giữ row lock trong lúc chờ Slack. Sau khi response thành công, mở transaction khác để lưu `channel`/`ts` hoặc `file_id` và chuyển trạng thái.

Outbox bảo đảm ý định gửi không bị mất khi ứng dụng restart, nhưng không tạo transaction nguyên tử giữa database và Slack. Vì vậy, vẫn cần xử lý `UNKNOWN` và reconciliation.

### Đối soát theo loại resource

- **Message qua Web API:** nếu đã có event/correlation reference trong message, dùng dữ liệu đó cùng workspace/channel và khoảng thời gian để tìm đúng message theo API/quyền phù hợp; khi xác định đủ tin cậy, lưu `channel`/`ts`.
- **Webhook:** response không cung cấp `ts`; event message từ Events API có thể giúp tìm message nhưng là luồng bất đồng bộ và cần correlation reference.
- **File upload:** dùng `file_id` đã nhận ở bước cấp upload URL; kiểm tra trạng thái file/upload/complete theo API phù hợp trước khi upload lại.
- **Scheduled message:** dùng `chat.scheduledMessages.list` theo channel và đối chiếu `scheduled_message_id`/metadata; không tạo lịch mới trước khi xử lý trạng thái chưa rõ.

Nếu không thể xác định chắc chắn resource nào đã được tạo, giữ `UNKNOWN` hoặc áp dụng chính sách gửi lại đã được định nghĩa cho loại thông báo. Không tuyên bố exactly-once chỉ vì database có unique constraint.

## Ví dụ Java/Spring: lưu bằng chứng message

Entity có thể biểu diễn message evidence như sau:

```java
@Entity
@Table(name = "slack_delivery_resource")
public class SlackDeliveryResource {
    @Id
    private UUID id;

    private UUID deliveryId;
    private String resourceType;
    private String workspaceId;
    private String channelId;
    private String messageTs;
    private String threadTs;
    private String resourceStatus;

    // Getter/setter hoặc constructor theo chuẩn dự án.
}
```

Lưu timestamp Slack bằng `String`. Có thể dùng enum cho `resourceType` và `resourceStatus` để tránh giá trị tự do. Nếu cùng delivery có nhiều message, mỗi message cần record riêng.

Service rút gọn:

```java
public void sendMessage(Delivery delivery) throws IOException, SlackApiException {
    DeliveryAttempt attempt = attemptRepository.start(delivery.id());

    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(delivery.channelId())
        .text(delivery.text())
    );

    if (!response.isOk()) {
        attemptRepository.recordFailure(
            attempt.id(), response.getError()
        );
        deliveryRepository.markFailed(delivery.id());
        return;
    }

    if (response.getChannel() == null || response.getTs() == null) {
        attemptRepository.markUnknown(attempt.id(), "SUCCESS_WITHOUT_MESSAGE_IDS");
        deliveryRepository.markUnknown(delivery.id());
        return;
    }

    transactionTemplate.executeWithoutResult(status -> {
        resourceRepository.saveMessage(
            delivery.id(),
            delivery.workspaceId(),
            response.getChannel(),
            response.getTs()
        );
        attemptRepository.markSlackAccepted(attempt.id());
        deliveryRepository.markSlackAccepted(delivery.id());
    });
}
```

Đây là skeleton minh họa. Cần bắt lỗi database sau khi Slack đã trả thành công và đánh dấu/recover trạng thái chưa đồng bộ; nếu việc ghi trạng thái cũng thất bại, delivery phải được phục hồi từ attempt/lease quá hạn. Không gọi lại Slack chỉ vì transaction lưu evidence thất bại.

## Đưa evidence vào log, metric và trace

Evidence trong database phục vụ truy vết từng delivery; metrics phục vụ nhìn xu hướng toàn hệ thống; logs/traces phục vụ chẩn đoán từng request. Không dùng một loại thay thế cho loại còn lại.

### Log có cấu trúc

Một log event an toàn có thể gồm:

```json
{
  "event": "slack.delivery.accepted",
  "delivery_id": "dly-9f2a",
  "event_id": "evt-7f2a",
  "workspace_id": "T0123456789",
  "channel_id": "C0123456789",
  "method": "chat.postMessage",
  "slack_ok": true,
  "message_ts": "1734000000.000100",
  "attempt": 1,
  "latency_ms": 184
}
```

Ví dụ này chỉ chứa metadata đã chọn. Không log message body, token, webhook URL, `response_url` hoặc upload URL. Nếu channel ID được xem là dữ liệu nhạy cảm trong tổ chức, dùng quyền truy cập log phù hợp hoặc tokenized identifier.

### Metrics

Các metric có thể theo dõi:

| Metric | Ý nghĩa |
|---|---|
| `slack_delivery_attempt_total{method,result}` | Số lần gọi theo method và kết quả |
| `slack_delivery_slack_accepted_total{transport}` | Số request Slack xác nhận thành công |
| `slack_delivery_unknown_total{method}` | Số delivery chưa xác định kết quả |
| `slack_delivery_evidence_persist_failure_total` | Số lần Slack phản hồi nhưng DB không lưu được evidence |
| `slack_delivery_latency_seconds{method}` | Thời gian từ gửi request tới nhận response |
| `slack_file_upload_total{stage,result}` | Kết quả theo từng giai đoạn upload/complete/share |
| `slack_delivery_missing_resource_id_total{method}` | Response success nhưng thiếu ID cần thiết |

Tránh đưa `delivery_id`, `event_id`, channel ID hoặc message `ts` thành metric label vì cardinality cao. Các ID chi tiết nên ở log có cấu trúc hoặc trace span được kiểm soát.

### Trace

Một trace có thể liên kết event source, delivery, attempt và lời gọi Slack bằng correlation ID. Span attribute chỉ nên có method, transport, kết quả, latency và resource type. Không đặt URL capability hoặc payload nhạy cảm vào span attribute. Khi response thành công, có thể gắn `channel_id`/`message_ts` nếu chính sách observability cho phép và không làm tăng cardinality metric.

## Kiểm thử bằng chứng gửi

| Kịch bản | Kết quả mong đợi |
|---|---|
| `chat.postMessage` trả `ok=true`, channel và ts | Lưu chính xác workspace, channel và `ts` nguyên dạng |
| `chat.postMessage` trả HTTP 200 nhưng `ok=false` | Không ghi `SLACK_ACCEPTED`; lưu mã lỗi |
| Response `ok=true` nhưng thiếu channel hoặc ts | Đánh dấu bất thường/`UNKNOWN`, không tự dựng ID |
| Timestamp có phần thập phân | Read/write không thay đổi chuỗi |
| Incoming Webhook trả `ok` | Lưu HTTP/body acknowledgment; không giả lập `ts` |
| Upload URL cấp `file_id` nhưng bytes chưa upload | Trạng thái chỉ là `UPLOAD_URL_ISSUED` |
| Bytes upload thành công nhưng complete thất bại | Không đánh dấu `FILE_SHARED` |
| `completeUploadExternal` thành công | Lưu `file_id`, channel và trạng thái hoàn tất theo response |
| Scheduled message được tạo | Lưu `scheduled_message_id` riêng với `message_ts` |
| Slack thành công nhưng database save lỗi | Ghi nhận `UNKNOWN`/evidence persistence failure và đối soát trước retry |
| Timeout không rõ Slack đã tạo message chưa | Không retry mù quáng; đi qua reconciliation policy |
| Event callback đến sau webhook | Ghép theo correlation reference nếu đủ tin cậy; không coi event chưa tới là gửi thất bại |
| Response chứa capability URL | URL bị redact khỏi logs, traces và database evidence |
| Một delivery tạo nhiều file | Mỗi file có resource record riêng và cùng liên kết delivery |

Unit test nên mock response của Slack SDK và repository để kiểm tra mapping field. Integration test trên workspace staging có thể xác nhận `channel`/`ts`, file ID và response thực tế. Không dùng channel production hoặc file chứa dữ liệu khách hàng để kiểm thử update/delete/upload.

## Checklist trước khi phát hành

- [ ] Mỗi delivery có event ID, workspace, destination, transport và trạng thái bền vững.
- [ ] Mỗi lần gọi Slack có attempt record và latency/result.
- [ ] Web API message success lưu `channel` và `ts` từ response `ok=true`.
- [ ] `ts` được lưu nguyên dạng chuỗi; `thread_ts` được lưu riêng.
- [ ] Incoming Webhook chỉ lưu HTTP/body acknowledgment nếu không có message ID.
- [ ] Không tự dựng `channel`, `ts` hoặc `file_id` từ thời gian/tên channel.
- [ ] File upload lưu `file_id` và trạng thái từng bước; không coi upload URL là evidence lâu dài.
- [ ] `scheduled_message_id` không bị nhầm với `message_ts`.
- [ ] Evidence không chứa bot token, webhook URL, `response_url` hoặc upload URL.
- [ ] Phân biệt Slack accepted với người nhận đã đọc và nghiệp vụ đã hoàn tất.
- [ ] Có trạng thái `UNKNOWN` và reconciliation khi response hoặc DB commit bị mất.
- [ ] Có metric về accepted, unknown, lỗi lưu evidence và latency.
- [ ] Không dùng resource IDs làm metric labels có cardinality cao.
- [ ] Có test cho HTTP 200/`ok=false`, missing IDs, file completion và persistence failure.

## Kết luận

Bằng chứng phản hồi gửi phải lấy từ response thực tế và giữ đúng ngữ nghĩa của từng Slack method. Với `chat.postMessage`, lưu `channel` và `ts` nguyên dạng; với Incoming Webhooks, lưu acknowledgment HTTP/body mà không tự tạo timestamp; với file upload, lưu `file_id` cùng trạng thái upload và complete; với scheduled message, lưu `scheduled_message_id` riêng. Gắn evidence với workspace, delivery, event và attempt để có thể truy vết, đối soát và quản lý vòng đời resource. Response thành công chỉ chứng minh Slack đã chấp nhận thao tác theo API, không chứng minh người nhận đã đọc hoặc nghiệp vụ đã hoàn tất. Khi Slack đã tạo resource nhưng database chưa lưu response, đánh dấu `UNKNOWN` và đối soát trước khi retry để hạn chế duplicate.
