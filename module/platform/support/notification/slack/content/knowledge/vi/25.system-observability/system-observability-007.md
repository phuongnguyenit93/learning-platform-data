# Phân biệt đã gửi, đã tương tác và chưa có bằng chứng người dùng đã đọc

Một hệ thống thông báo Slack cần báo cáo chính xác điều gì đã xảy ra sau khi gửi message. Slack API trả về thành công chứng minh Slack đã chấp nhận thao tác đăng message; một reaction hoặc button callback chứng minh có một tương tác cụ thể; nhưng các tín hiệu đó không chứng minh người nhận đã đọc message. Nếu dashboard gộp ba khái niệm thành một trạng thái “đã nhận”, đội vận hành có thể tưởng rằng cảnh báo đã được đọc trong khi thực tế chỉ có request gửi thành công.

Trong module SUPPORT_NOTIFICATION_SLACK, cần mô hình hóa ba loại bằng chứng riêng:

1. **Đã gửi tới Slack / provider accepted:** Slack xác nhận thao tác đăng message thành công.
2. **Đã có tương tác được quan sát:** Ứng dụng nhận được event hoặc callback tương ứng, chẳng hạn reaction, button click hoặc thread reply.
3. **Chưa có bằng chứng người dùng đã đọc:** Hệ thống không có tín hiệu đáng tin cậy để khẳng định người dùng đã mở và đọc message.

Slack Events API và Block Kit cung cấp nhiều tín hiệu tương tác, nhưng chúng không phải read receipt tổng quát. Vì vậy, trạng thái hiển thị cho người vận hành phải nói đúng điều hệ thống quan sát được. Nếu nghiệp vụ cần xác nhận đã đọc hoặc đã tiếp nhận cảnh báo, hãy yêu cầu một hành động xác nhận rõ ràng, ví dụ nút “Tôi đã tiếp nhận”, rồi ghi nhận đó là acknowledgement do người dùng chủ động gửi.

## 1. Ba mức bằng chứng không thể thay thế cho nhau

Hãy tách câu hỏi về kết quả gửi, tương tác và việc đọc:

| Mức bằng chứng | Tín hiệu quan sát được | Có thể kết luận | Không thể kết luận |
|---|---|---|---|
| Slack chấp nhận message | Web API trả `ok=true`; Incoming Webhook trả HTTP 200 với body `ok` | Slack đã chấp nhận thao tác đăng message | Message đã hiển thị trên thiết bị của mọi thành viên |
| Có tương tác | `block_actions`, `reaction_added`, thread reply hoặc hành động cụ thể khác | Actor đã thực hiện đúng tương tác được ghi nhận | Actor đã đọc toàn bộ message hoặc mọi người nhận đã đọc |
| Có acknowledgement rõ ràng | Người dùng bấm nút xác nhận hoặc gửi lệnh xác nhận được thiết kế riêng | Actor đó đã chủ động xác nhận theo ý nghĩa của hành động | Tất cả người nhận đã đọc hoặc hiểu nội dung |
| Không có tín hiệu tương tác | Chưa nhận được event/callback liên quan | Hệ thống chưa quan sát thấy tương tác | Người dùng chưa đọc message |

Một request thành công chỉ là bằng chứng ở lớp provider. Một callback chỉ là bằng chứng cho action cụ thể. Không được nâng trạng thái `ACCEPTED` thành `READ` chỉ vì message có reaction hoặc người dùng trả lời trong channel.

Cũng không được suy ra người dùng chưa đọc chỉ vì chưa có event. Người dùng có thể đã đọc message trong Slack nhưng không bấm nút, không reaction và không trả lời. Slack không cung cấp cho bot một read receipt tổng quát để xác minh việc đó.

## 2. Hiểu đúng response thành công của Slack

### Slack Web API

Với `chat.postMessage`, response thành công thường có `ok=true` và cung cấp thông tin message như `channel` và `ts`. Ứng dụng có thể lưu hai trường này để tham chiếu message:

~~~json
{
  "ok": true,
  "channel": "C0123456789",
  "ts": "1797142800.000100",
  "message": {
    "text": "Production deployment completed"
  }
}
~~~

Response này cho biết Slack API đã chấp nhận thao tác đăng message và trả về định danh message. Nó không chứng minh thành viên đã mở channel, thiết bị đã hiển thị message hoặc người nhận đã đọc nội dung.

Trong code, chỉ chuyển delivery sang trạng thái accepted sau khi kiểm tra `ok=true`. Lưu `channel` và `ts` đúng như response trả về; không tự tạo timestamp hoặc dùng timestamp của ứng dụng thay thế.

### Incoming Webhooks

Incoming Webhook thường xác nhận thành công bằng HTTP 200 và body văn bản `ok`. Webhook không cung cấp cùng cặp `channel` và `ts` như `chat.postMessage`.

Do đó, với webhook, có thể ghi `provider_accepted=true` hoặc trạng thái `ACCEPTED_BY_SLACK`, nhưng không tạo message reference giả. Nếu nghiệp vụ cần đối soát message cụ thể hoặc gắn interaction vào một message, Web API có thể phù hợp hơn vì response của `chat.postMessage` trả về channel và timestamp.

### HTTP 200 chưa chắc là API success

Với Web API, phải kiểm tra cả response body. Slack có thể trả HTTP 200 nhưng JSON có `ok=false` và `error` chứa mã lỗi. Đừng đánh dấu accepted chỉ dựa trên HTTP status.

Với Incoming Webhook, kiểm tra cả status và body theo giao thức webhook. Một HTTP response thành công từ reverse proxy hoặc một body không đúng `ok` không đủ làm bằng chứng provider đã chấp nhận message.

## 3. Thiết kế trạng thái delivery không hàm ý người dùng đã đọc

Trạng thái delivery nên phản ánh vòng đời gửi tới provider. Không trộn các trạng thái tương tác vào cùng một enum:

~~~java
public enum DeliveryStatus {
    PENDING,
    SENDING,
    ACCEPTED_BY_SLACK,
    RETRY_SCHEDULED,
    FAILED,
    UNKNOWN
}

public enum InteractionType {
    BUTTON_ACTION,
    REACTION_ADDED,
    THREAD_REPLY,
    SLASH_COMMAND,
    EXPLICIT_ACKNOWLEDGEMENT
}
~~~

Ý nghĩa:

- `PENDING`: delivery đang chờ worker.
- `SENDING`: worker đã claim và đang thực hiện request.
- `ACCEPTED_BY_SLACK`: Slack xác nhận thao tác đăng message thành công.
- `RETRY_SCHEDULED`: lần gửi có thể thử lại theo policy.
- `FAILED`: lỗi đã được phân loại là không tự retry hoặc đã hết giới hạn retry.
- `UNKNOWN`: request có thể đã tới Slack nhưng ứng dụng không nhận được kết quả xác định.

`InteractionType` là loại quan sát riêng, không phải trạng thái delivery. Một delivery có thể được Slack chấp nhận, sau đó có một hoặc nhiều tương tác được ghi nhận. Một message có thể có nhiều reaction hoặc nhiều button action; mỗi interaction cần là một record riêng.

Không thêm enum `READ` vào delivery chỉ để làm dashboard trông hoàn chỉnh. Nếu ứng dụng có acknowledgement tường minh, hãy lưu nó như một loại tương tác riêng, có actor và thời điểm.

## 4. Mô hình dữ liệu cho delivery và interaction

Một mô hình có thể gồm ba bảng: notification delivery, provider attempt và interaction observation. Ví dụ SQL dưới đây dùng cú pháp PostgreSQL:

~~~sql
CREATE TABLE slack_notification_delivery (
    id UUID PRIMARY KEY,
    event_id VARCHAR(120),
    workspace_key VARCHAR(120) NOT NULL,
    destination_key VARCHAR(120) NOT NULL,
    provider_method VARCHAR(80) NOT NULL,
    delivery_status VARCHAR(32) NOT NULL,
    slack_channel_id VARCHAR(80),
    slack_message_ts VARCHAR(40),
    accepted_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE slack_delivery_attempt (
    id UUID PRIMARY KEY,
    delivery_id UUID NOT NULL
        REFERENCES slack_notification_delivery(id),
    attempt_no INTEGER NOT NULL,
    outcome VARCHAR(24) NOT NULL,
    http_status INTEGER,
    provider_error_code VARCHAR(160),
    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    UNIQUE (delivery_id, attempt_no)
);

CREATE TABLE slack_interaction_observation (
    id UUID PRIMARY KEY,
    delivery_id UUID
        REFERENCES slack_notification_delivery(id),
    source_event_id VARCHAR(120),
    interaction_key VARCHAR(180) NOT NULL,
    interaction_type VARCHAR(40) NOT NULL,
    workspace_key VARCHAR(120) NOT NULL,
    slack_channel_id VARCHAR(80),
    slack_message_ts VARCHAR(40),
    actor_key VARCHAR(120),
    action_id VARCHAR(120),
    observed_at TIMESTAMPTZ NOT NULL,
    safe_details JSONB,
    UNIQUE (workspace_key, interaction_key)
);
~~~

Các điểm quan trọng:

- Delivery lưu kết quả gửi tới Slack.
- Attempt lưu lịch sử từng lần gọi provider.
- Interaction observation lưu tín hiệu đến từ Slack sau đó.
- `slack_message_ts` được lưu dạng chuỗi để giữ nguyên định dạng timestamp Slack.
- Unique constraint trên interaction key ngăn một lần giao lại tạo interaction record trùng. Với Events API, key có thể dựa trên `event_id`; với Block Kit callback, dùng khóa ổn định của payload như `action_ts` kết hợp action, actor và message/operation reference.
- `source_event_id` có thể để NULL với interactive callback không có Events API event ID; `interaction_key` luôn phải có để dedup.
- `delivery_id` trong interaction có thể nullable vì không phải event nào cũng ánh xạ được về một delivery cụ thể.

Nếu một app cài trong nhiều workspace, phạm vi khóa event nên phù hợp với mô hình installation. `workspace_key` ở đây là khóa nội bộ đã resolve, không phải giá trị tự do dùng để chọn credential.

Không xóa lịch sử attempt khi delivery thành công. Nếu attempt đầu bị timeout nhưng attempt thứ hai được Slack chấp nhận, lịch sử đó giải thích vì sao có thể tồn tại nguy cơ message trùng.

## 5. Liên kết interaction với message đã gửi

Với Web API, `chat.postMessage` trả về `channel` và `ts`. Lưu cặp này cùng delivery để có thể đối chiếu các event tương tác về sau.

Một event `reaction_added` thường có thông tin về reaction, user và item được reaction. Nếu item là message, ứng dụng có thể dùng channel và timestamp của item để tìm delivery tương ứng.

Một Block Kit action callback có thể mang thông tin message/container và action. Dùng các trường message reference được Slack cung cấp trong đúng loại payload để liên kết callback với message. Không giả định mọi loại callback đều có cùng shape.

Với Incoming Webhook, response không trả message timestamp. Nếu cần liên kết interaction một cách đáng tin cậy, có thể cân nhắc Web API hoặc thiết kế message có một reference opaque do ứng dụng quản lý. Reference đó chỉ hỗ trợ correlation; nó không phải credential và không được xem là bằng chứng quyền.

Ví dụ lookup:

~~~sql
SELECT id
FROM slack_notification_delivery
WHERE workspace_key = :workspace_key
  AND slack_channel_id = :channel_id
  AND slack_message_ts = :message_ts;
~~~

Nếu không tìm được delivery, vẫn có thể lưu interaction như một observation chưa liên kết. Không bỏ event chỉ vì không tìm thấy message trong bảng delivery: interaction có thể thuộc message do người dùng hoặc một app khác tạo.

Không dùng riêng `channel_id` để liên kết. Một channel có thể chứa hàng nghìn message. Cặp workspace/channel/message timestamp hoặc một correlation reference cụ thể mới đủ để định danh message.

## 6. Những tín hiệu nào thực sự chứng minh có tương tác?

Các event và callback khác nhau chứng minh các hành động khác nhau:

| Tín hiệu | Điều có thể ghi nhận | Không nên diễn giải thành |
|---|---|---|
| `block_actions` | Một actor đã kích hoạt action trong Block Kit | Actor đã đọc toàn bộ message |
| `reaction_added` | Một actor đã thêm reaction vào một item | Actor đã đọc hoặc hiểu nội dung |
| `reaction_removed` | Một actor đã gỡ reaction | Actor chưa đọc message |
| Thread reply / message event trong thread | Có một message mới trong thread | Mọi thành viên trong thread đã đọc message gốc |
| Slash command | Actor đã gửi command tới Slack app | Actor đã đọc một alert cụ thể, trừ khi command được thiết kế làm acknowledgement và có reference hợp lệ |
| Shortcut | Actor đã khởi chạy shortcut | Actor đã xác nhận tiếp nhận incident |
| `app_home_opened` | Actor đã mở App Home | Actor đã đọc message trong channel |
| `message_changed` | Message đã được chỉnh sửa | Người nhận đã thấy phiên bản mới |

Event chứng minh một hành động đã xảy ra trong Slack. Ý nghĩa nghiệp vụ của hành động phụ thuộc vào cách ứng dụng thiết kế action và nội dung người dùng nhìn thấy.

Ví dụ, reaction `eyes` có thể được team quy ước là “đã xem”, nhưng đó là quy ước nội bộ. Hệ thống chỉ chứng minh actor đã thêm reaction `eyes`; không thể chứng minh người đó đã đọc kỹ hoặc hiểu nội dung. Nếu dùng quy ước này, hãy ghi nhãn rõ `ACK_BY_REACTION` và tài liệu hóa rằng đây là acknowledgement theo quy trình nội bộ, không phải Slack read receipt.

## 7. Muốn biết người dùng đã tiếp nhận, hãy thiết kế acknowledgement tường minh

Với cảnh báo quan trọng, một nút Block Kit “Tôi đã tiếp nhận” tạo ra bằng chứng rõ ràng hơn reaction thông thường. Tuy vậy, nó vẫn chỉ chứng minh actor đã chủ động bấm nút.

Một message có thể có nút như sau:

~~~json
{
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Incident INC-9001*\nAPI production đang trả lỗi 5xx. Vui lòng kiểm tra."
      }
    },
    {
      "type": "actions",
      "block_id": "incident_ack_v1",
      "elements": [
        {
          "type": "button",
          "action_id": "ack_incident",
          "text": {
            "type": "plain_text",
            "text": "Tôi đã tiếp nhận"
          },
          "value": "opaque-operation-reference"
        }
      ]
    }
  ]
}
~~~

Giá trị `value` nên là reference opaque trỏ tới operation record phía server, không nhúng token, thông tin nhạy cảm hoặc quyền. Khi callback tới:

1. Xác minh Slack request signature trên raw body.
2. Resolve đúng installation và workspace.
3. Xác định actor từ callback.
4. Tìm operation/delivery bằng reference.
5. Kiểm tra actor có được phép acknowledge cảnh báo đó không.
6. Kiểm tra operation còn hiệu lực và chưa bị xử lý theo cách không cho phép lặp.
7. Ghi acknowledgement cùng transaction và idempotency key.
8. Trả response interaction nhanh theo hợp đồng Slack.

Một bảng acknowledgement có thể lưu:

~~~sql
CREATE TABLE slack_notification_ack (
    id UUID PRIMARY KEY,
    delivery_id UUID NOT NULL
        REFERENCES slack_notification_delivery(id),
    workspace_key VARCHAR(120) NOT NULL,
    actor_key VARCHAR(120) NOT NULL,
    acknowledgement_type VARCHAR(40) NOT NULL,
    interaction_key VARCHAR(180) NOT NULL,
    acknowledged_at TIMESTAMPTZ NOT NULL,
    UNIQUE (delivery_id, actor_key, acknowledgement_type),
    UNIQUE (workspace_key, interaction_key)
);
~~~

Unique constraint trên delivery/actor/type giúp cùng một người bấm lặp không tạo nhiều acknowledgement giống nhau. Nếu quy trình cần ghi nhận nhiều lần xác nhận hoặc thay đổi trạng thái, dùng event history riêng thay vì ghi đè record.

Không hiển thị “đã đọc” khi người dùng bấm nút “Tôi đã tiếp nhận”. Nên hiển thị “đã xác nhận tiếp nhận bởi [actor] lúc [time]”. Tên gọi chính xác giúp người vận hành biết họ đang có bằng chứng nào.

## 8. Một message có thể được nhiều người tương tác

Message trong channel thường được gửi tới một nhóm người. Một interaction của một thành viên không chứng minh các thành viên còn lại đã xem.

Vì vậy, không nên lưu một boolean `interacted=true` trên delivery nếu nghiệp vụ cần biết ai đã tương tác. Hãy lưu từng actor observation:

| Delivery | Actor | Observation | Thời điểm |
|---|---|---|---|
| D-100 | U-01 | `BUTTON_ACTION:ack_incident` | 10:05 |
| D-100 | U-02 | `REACTION_ADDED:eyes` | 10:07 |
| D-100 | U-03 | Chưa có observation | — |

Dòng cuối có nghĩa “chưa có tương tác được ghi nhận cho U-03”. Nó không có nghĩa U-03 chưa đọc message.

Nếu một cảnh báo cần một người trực xác nhận, policy có thể coi acknowledgement của một actor đủ điều kiện là hoàn tất. Nếu cần nhiều người hoặc một nhóm cụ thể, định nghĩa quorum/required roles rõ ràng. Đừng lấy tổng reaction count làm số người đã đọc.

Có thể phân biệt các metric:

- `slack_notification_interactions_total`: tổng interaction event hợp lệ.
- `slack_notification_acknowledgements_total`: số acknowledgement nghiệp vụ.
- `slack_notification_ack_actors`: số actor duy nhất đã xác nhận trong một phạm vi thời gian hoặc delivery.
- `slack_notification_pending_acknowledgements`: số delivery còn thiếu acknowledgement theo policy.

Không tạo metric `users_read` nếu hệ thống không có read receipt đáng tin cậy.

## 9. Đo thời gian từ gửi đến tương tác

Với những message có correlation rõ ràng, có thể đo thời gian từ lúc Slack chấp nhận message tới lúc nhận interaction. Chỉ tính khi cả hai timestamp đã được ghi nhận và thuộc cùng delivery:

\[
interaction\_latency = observed\_at - accepted\_at
\]

Đối với acknowledgement tường minh:

\[
ack\_latency = acknowledged\_at - accepted\_at
\]

Các chỉ số này đo thời gian phản hồi của một tương tác đã quan sát. Chúng không đo thời gian người dùng đọc message vì thời điểm đọc không được quan sát. Trong một số tình huống callback được xử lý trước khi worker gửi kịp commit response `accepted_at`, observation có thể đến trước delivery record. Hãy lưu observation chưa liên kết rồi đối soát sau; chỉ tính latency khi có hai mốc thời gian cùng hệ quy chiếu và thứ tự hợp lệ. Nếu không xác định được mốc bắt đầu đáng tin cậy, để latency không có giá trị thay vì tạo số âm hoặc suy đoán.

Ví dụ:

- Slack chấp nhận message lúc 10:00.
- Một người bấm “Tôi đã tiếp nhận” lúc 10:04.
- `ack_latency = 4 phút`.

Dashboard có thể báo “thời gian tới acknowledgement đầu tiên: 4 phút”. Không nên báo “người dùng đọc sau 4 phút”.

Với nhiều actor, có thể đo thời gian tới acknowledgement đầu tiên, thời gian tới đủ quorum hoặc tỷ lệ delivery có acknowledgement trước deadline. Mỗi metric phải ghi rõ mẫu số, phạm vi actor và điều kiện đủ.

## 10. Structured logging để truy vết bằng chứng

Log có cấu trúc giúp nối request gửi, response Slack và event tương tác. Một log record nên có các trường như:

- `delivery_id`: định danh nội bộ của delivery.
- `attempt_no`: lần gọi provider.
- `provider`: slack.
- `method`: `chat.postMessage` hoặc `incoming_webhook`.
- `workspace_key` và `destination_key`: khóa nội bộ đã resolve.
- `slack_channel_id` và `slack_message_ts`: nếu provider trả về.
- `delivery_status`: trạng thái gửi hiện tại.
- `event_id`: ID của event inbound, nếu có.
- `interaction_type`, `action_id`, `actor_key`: nếu là tương tác.
- `correlation_id` và `trace_id`: nối các bước trong hệ thống.
- `duration_ms`, `http_status`, `provider_error_code`: chẩn đoán.

Ví dụ log gửi được Slack chấp nhận:

~~~json
{
  "event": "slack_delivery_accepted",
  "delivery_id": "del-100",
  "attempt_no": 1,
  "provider": "slack",
  "method": "chat.postMessage",
  "workspace_key": "ops-prod",
  "destination_key": "INCIDENT_ALERTS",
  "slack_channel_id": "C0123456789",
  "slack_message_ts": "1797142800.000100",
  "delivery_status": "ACCEPTED_BY_SLACK",
  "duration_ms": 184,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

Ví dụ log interaction:

~~~json
{
  "event": "slack_interaction_observed",
  "delivery_id": "del-100",
  "interaction_type": "EXPLICIT_ACKNOWLEDGEMENT",
  "action_id": "ack_incident",
  "actor_key": "actor-482",
  "slack_event_id": "Ev123ABC456",
  "observed_at": "2026-12-13T10:04:00Z",
  "correlation_id": "del-100"
}
~~~

Log thứ hai chứng minh một acknowledgement event đã được ghi nhận. Không thêm field `read=true`. Cần che token, Signing Secret, Incoming Webhook URL, `response_url`, `trigger_id`, raw payload và nội dung message có dữ liệu nhạy cảm.

Dùng actor key nội bộ hoặc pseudonymous key trong log/metric nếu không cần tên thật. Chỉ truy xuất danh tính actor khi người vận hành có quyền và có lý do nghiệp vụ.

## 11. Metrics cho delivery, interaction và acknowledgement

Metrics nên đo từng giai đoạn, tránh gộp mọi thứ vào `slack_messages_sent_total`.

Một bộ metric gợi ý:

| Metric | Loại | Ý nghĩa |
|---|---|---|
| `slack_delivery_attempts_total` | Counter | Số lần gọi Slack provider |
| `slack_delivery_accepted_total` | Counter | Số delivery được Slack xác nhận chấp nhận |
| `slack_delivery_failures_total` | Counter | Số delivery chuyển sang trạng thái `FAILED` |
| `slack_delivery_unknown_total` | Counter | Số kết quả không xác định sau timeout hoặc lỗi transport |
| `slack_delivery_duration_seconds` | Histogram | Thời gian từ bắt đầu request đến nhận kết quả |
| `slack_delivery_queue_age_seconds` | Gauge/Histogram | Tuổi công việc đang chờ xử lý |
| `slack_retry_scheduled_total` | Counter | Số lần lên lịch retry |
| `slack_rate_limited_total` | Counter | Số lần Slack trả HTTP 429 |
| `slack_interactions_observed_total` | Counter | Số interaction event đã xác minh và ghi nhận |
| `slack_acknowledgements_total` | Counter | Số acknowledgement nghiệp vụ hợp lệ |
| `slack_ack_latency_seconds` | Histogram | Thời gian từ provider accepted đến acknowledgement |
| `slack_events_deduplicated_total` | Counter | Số event inbound trùng bị loại bằng idempotency |

Định nghĩa metric cần rõ về đơn vị. `delivery_accepted_total` đếm delivery duy nhất được chấp nhận; `delivery_attempts_total` đếm request attempts; `delivery_failures_total` đếm delivery cuối cùng chuyển sang `FAILED`, không đếm mọi lần attempt lỗi. Nếu cần theo dõi số attempt lỗi, tạo counter riêng `slack_delivery_attempt_failures_total`. Nếu một delivery retry ba lần rồi thành công, nó là một delivery accepted, ba attempts và không phải delivery failed.

Không dùng các label có cardinality cao như `event_id`, `delivery_id`, `actor_id`, `message_ts` hoặc raw channel ID. Những giá trị này thuộc log/trace hoặc bảng dữ liệu. Metric labels nên dùng tập nhỏ như `provider_method`, `outcome`, `error_category`, `environment` và logical destination class.

## 12. Ví dụ Spring Boot với Micrometer

Một adapter có thể ghi counter và timer quanh lời gọi provider:

~~~java
@Component
public class SlackDeliveryMetrics {
    private final MeterRegistry registry;

    public SlackDeliveryMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public Timer.Sample start() {
        return Timer.start(registry);
    }

    public void accepted(
            String method,
            String destinationClass,
            Timer.Sample sample) {
        registry.counter(
                "slack.delivery.accepted",
                "method", method,
                "destination", destinationClass)
            .increment();

        sample.stop(registry.timer(
                "slack.delivery.duration",
                "method", method,
                "outcome", "accepted"));
    }

    public void failed(
            String method,
            String errorCategory,
            Timer.Sample sample) {
        registry.counter(
                "slack.delivery.failures",
                "method", method,
                "error_category", errorCategory)
            .increment();

        sample.stop(registry.timer(
                "slack.delivery.duration",
                "method", method,
                "outcome", "failed"));
    }

    public void unknown(
            String method,
            String reason,
            Timer.Sample sample) {
        registry.counter(
                "slack.delivery.unknown",
                "method", method,
                "reason", reason)
            .increment();

        sample.stop(registry.timer(
                "slack.delivery.duration",
                "method", method,
                "outcome", "unknown"));
    }
}
~~~

Tên metric Micrometer được chuyển đổi theo registry/exporter. Hãy thống nhất naming convention và tránh tạo tag bằng dữ liệu tự do từ request.

Adapter sử dụng metrics:

~~~java
public DeliveryResult send(SlackMessageCommand command) {
    Timer.Sample sample = metrics.start();

    try {
        SlackResponse response = slackClient.send(command);

        if (response.accepted()) {
            metrics.accepted(
                    command.methodName(),
                    command.destinationClass(),
                    sample);
            return DeliveryResult.accepted(response);
        }

        metrics.failed(
                command.methodName(),
                response.errorCategory(),
                sample);
        return DeliveryResult.rejected(response);
    } catch (TimeoutException exception) {
        metrics.unknown(
                command.methodName(),
                "transport_timeout",
                sample);
        return DeliveryResult.unknown();
    }
}
~~~

Đây là API nội bộ minh họa. Trong triển khai thật, phân biệt timeout trước khi gửi với timeout sau khi request có thể đã tới Slack; trường hợp sau phải là `UNKNOWN`, không gộp vào `FAILED` chắc chắn. Nếu metrics method có thể được gọi từ nhiều nhánh, bảo đảm mỗi sample chỉ được stop một lần.

Interaction listener ghi metric riêng sau khi xác minh request và dedup event:

~~~java
public void recordInteraction(
        VerifiedSlackInteraction interaction) {
    registry.counter(
            "slack.interactions.observed",
            "type", interaction.type().name())
        .increment();
}
~~~

Chỉ tăng counter sau khi request được xác minh và event được chấp nhận vào inbox. Nếu event trùng, có thể tăng một counter riêng `slack.events.deduplicated` nhưng không tăng `interactions_observed` như thể đó là một tương tác mới.

## 13. Distributed tracing qua queue và Slack adapter

Một notification thường đi qua nhiều thành phần:

1. Domain event phát sinh.
2. Scheduler hoặc service tạo notification.
3. Outbox/queue giữ công việc.
4. Worker claim delivery.
5. Slack adapter gọi Web API hoặc webhook.
6. Slack chấp nhận message hoặc trả lỗi.
7. Events API/Socket Mode gửi event tương tác về.
8. Interaction handler cập nhật observation/acknowledgement.

Dùng OpenTelemetry để tạo span cho các bước nội bộ và truyền trace context qua message queue. Các span có thể đặt tên như:

- `notification.create`
- `notification.outbox.publish`
- `notification.delivery.claim`
- `slack.chat.postMessage`
- `slack.incoming_webhook`
- `slack.interaction.receive`
- `notification.acknowledgement.record`

Slack không tự động tiếp tục trace context W3C của ứng dụng trong mọi message/event. Không giả định inbound callback sẽ mang lại `traceparent` của lần gửi. Hãy nối outbound và inbound bằng `delivery_id`, `channel + ts`, `operation_reference` hoặc correlation ID opaque do ứng dụng quản lý.

Nếu cần correlation ID trong Block Kit, có thể đặt một operation reference ngẫu nhiên trong `value` và resolve về database. Không nhúng dữ liệu bí mật hoặc quyền vào reference. Nếu dùng message metadata, kiểm tra method và khả năng API đang dùng hỗ trợ; Incoming Webhook không nên được giả định có cùng response/reference capability với Web API.

Trace attributes không nên chứa raw payload, bot token, webhook URL, user email hoặc nội dung message nhạy cảm. Dùng logical destination key và error category.

## 14. Dashboard nên trình bày funnel bằng ngôn ngữ chính xác

Một dashboard vận hành hữu ích có thể chia thành ba khu vực:

**Provider delivery**

- Số delivery được xếp hàng.
- Số request đang gửi.
- Số delivery Slack đã chấp nhận.
- Số delivery thất bại và kết quả chưa xác định.
- Số lần retry và HTTP 429.
- Tuổi queue và thời gian tới provider acceptance.

**Tương tác được quan sát**

- Số button action.
- Số reaction.
- Số thread reply liên quan.
- Số acknowledgement tường minh.
- Thời gian tới acknowledgement đầu tiên.
- Số delivery chưa có acknowledgement theo policy.

**Giới hạn bằng chứng**

- Slack accepted không đồng nghĩa người nhận đã xem.
- Chưa có interaction không đồng nghĩa chưa đọc.
- Interaction của một actor không đại diện cho mọi người trong channel.
- Acknowledgement chỉ có ý nghĩa theo hành động và policy đã định nghĩa.

Ví dụ nhãn UI:

| Nên hiển thị | Tránh hiển thị |
|---|---|
| Slack đã chấp nhận | Đã tới mọi người |
| Đã có reaction | Đã đọc |
| Đã bấm “Tôi đã tiếp nhận” bởi actor A | Đã đọc bởi actor A |
| Chưa ghi nhận tương tác | Chưa đọc |
| Chưa có acknowledgement theo deadline | Người nhận bỏ qua |
| Kết quả gửi chưa xác định | Gửi thất bại chắc chắn |

Nếu người vận hành cần biết cảnh báo có người chịu trách nhiệm hay chưa, hiển thị acknowledgement theo actor/role/deadline. Đừng dùng một chỉ số “read rate” giả định để thay thế.

## 15. Đặt SLO cho những điều hệ thống thực sự kiểm soát

SLO nên dựa trên provider acceptance, độ trễ xử lý và acknowledgement nghiệp vụ nếu có. Tránh SLO “99% người dùng đọc message trong năm phút” vì hệ thống không quan sát được read receipt tổng quát.

Ví dụ:

| SLO | Định nghĩa | Có thể đo? |
|---|---|---|
| Provider acceptance success | Tỷ lệ delivery có Slack xác nhận trong số delivery đủ điều kiện | Có |
| Queue processing latency | Thời gian từ enqueue đến bắt đầu gửi | Có |
| Provider response latency | Thời gian từ request start đến response Slack | Có |
| Explicit acknowledgement within deadline | Tỷ lệ cảnh báo cần ACK có actor đủ quyền xác nhận trước deadline | Có, nếu có ACK flow |
| User read rate | Tỷ lệ người dùng đã đọc message | Không thể đo đáng tin cậy bằng Slack read receipt tổng quát |

Ví dụ SLO nội bộ:

- 99% delivery đủ điều kiện nhận được kết quả provider xác định trong 30 giây.
- 95% delivery được worker bắt đầu xử lý trong 10 giây kể từ khi enqueue.
- 95% cảnh báo critical có acknowledgement từ một actor thuộc nhóm on-call trong 5 phút.

Đây là ví dụ mục tiêu, không phải cam kết do Slack bảo đảm. Cần xác định rõ loại message, workspace, lịch trực, thời gian maintenance và cách xử lý delivery `UNKNOWN`.

Với acknowledgement SLO, mẫu số chỉ gồm cảnh báo thực sự yêu cầu ACK. Không tính tất cả message thông thường như thể chúng đều cần người dùng xác nhận.

## 16. Alerting dựa trên lỗi gửi và acknowledgement quá hạn

Alert nên kích hoạt theo tình trạng mà hệ thống có thể hành động:

- Queue age vượt ngưỡng.
- Tỷ lệ provider acceptance giảm.
- Số kết quả `UNKNOWN` tăng.
- HTTP 429 tăng bất thường.
- Token bị revoke hoặc app thiếu scope.
- Events API callback liên tục retry do endpoint chậm.
- Cảnh báo critical chưa có acknowledgement khi hết deadline.

Một alert “không ai đọc Slack” không thể được chứng minh bằng dữ liệu này. Nếu nghiệp vụ cần người trực nhận trách nhiệm, hãy cảnh báo “chưa có acknowledgement hợp lệ” và có escalation route khác sau deadline.

Ví dụ policy escalation:

1. Gửi cảnh báo tới channel on-call.
2. Chờ acknowledgement từ actor có role phù hợp trong thời hạn.
3. Nếu chưa có ACK, gửi nhắc hoặc route sang người trực dự phòng.
4. Ghi lại từng lần escalation và kết quả.
5. Nếu Slack delivery `UNKNOWN`, xử lý đối soát trước khi gửi lặp để tránh spam.

Không tự động retry hoặc gửi lại message chỉ vì chưa có interaction. Người nhận có thể đã đọc mà chưa phản hồi; gửi lặp liên tục sẽ gây nhiễu. Retry chỉ nên dựa trên lỗi delivery hoặc policy escalation đã định nghĩa.

## 17. Xử lý dữ liệu trùng và event đến muộn trong observability

Events API có thể retry cùng một event. Với loại payload này, interaction listener xác minh request, lấy `event_id` và ghi inbox với unique constraint trước khi cập nhật metric hoặc nghiệp vụ. Block Kit interactive callback không nhất thiết có `event_id`; dùng một interaction key ổn định theo payload, chẳng hạn `action_ts` kết hợp action ID, actor và message/operation reference. Ngoài dedup lần giao lại, acknowledgement nghiệp vụ còn cần unique key theo delivery/actor/type để chặn thao tác lặp có chủ đích.

Luồng xử lý:

~~~mermaid
flowchart TD
    A[Slack event or interaction callback] --> B[Verify request]
    B -->|Invalid| C[Reject and audit safely]
    B -->|Valid| D[Derive event or interaction key]
    D --> E[Insert inbox with unique key]
    E -->|Duplicate| F[ACK duplicate; do not repeat effects]
    E -->|New event| G[Resolve message/delivery reference]
    G --> H[Store interaction observation]
    H --> I[Update acknowledgement policy if applicable]
    I --> J[Emit metrics and structured log]
~~~

Chỉ ghi nhận interaction sau khi event đã được xác minh và dedup. Nếu event đến muộn, lưu `observed_at` và timestamp nghiệp vụ do Slack cung cấp nếu phù hợp; không ghi đè một acknowledgement mới hơn bằng event cũ.

Event có thể không liên kết được với delivery do message được tạo bằng Incoming Webhook, reference đã hết hạn hoặc message không thuộc app. Ghi nó vào observation chưa liên kết và giữ diagnostic để điều tra. Không tự gắn nó với delivery gần nhất trong channel.

## 18. Kiểm thử trạng thái và cách diễn giải bằng chứng

Các test quan trọng cần xác nhận hệ thống không suy luận vượt quá dữ liệu:

1. Web API `ok=true` và có channel/ts: delivery chuyển `ACCEPTED_BY_SLACK`, lưu message reference.
2. Incoming Webhook HTTP 200 body `ok`: delivery được chấp nhận nhưng không tạo channel/ts giả.
3. Web API HTTP 200 với `ok=false`: không đánh dấu accepted.
4. Timeout sau khi request có thể tới Slack: trạng thái `UNKNOWN`, không khẳng định failed hoặc sent.
5. `block_actions` hợp lệ: ghi nhận button action của actor, không ghi read receipt.
6. `reaction_added`: lưu reaction và actor, không chuyển thành `READ`.
7. Thread reply: ghi nhận reply, không suy ra mọi thành viên đã đọc message gốc.
8. `app_home_opened`: ghi nhận App Home được mở, không coi là channel message read.
9. Duplicate Events API `event_id` hoặc duplicate interactive `interaction_key`: chỉ một interaction observation được tạo cho cùng một lần giao.
10. Event đến muộn: không ghi đè acknowledgement mới hơn hoặc state mới.
11. Một actor ACK: chỉ actor đó được ghi nhận; không tăng số người đã đọc của cả channel.
12. Nhiều actor ACK: áp dụng quorum/policy chính xác.
13. Chưa có interaction: UI hiển thị “chưa ghi nhận tương tác”, không “chưa đọc”.
14. Chưa có ACK khi hết deadline: tạo escalation theo policy, không gửi lặp vô hạn.
15. Metric labels không chứa event ID, user ID, message timestamp hoặc token.
16. Log/trace không chứa Signing Secret, bot token, webhook URL, response URL hoặc raw payload nhạy cảm.

Dùng mock Slack client và payload fixture đã loại bỏ dữ liệu thật. Dùng database integration test để xác minh unique constraints, liên kết delivery/message và event dedup.

## 19. Checklist triển khai

- [ ] Tách trạng thái delivery khỏi interaction observations.
- [ ] `ok=true` của Web API được hiểu là Slack chấp nhận thao tác đăng message.
- [ ] Incoming Webhook chỉ được đánh dấu accepted khi HTTP 200 và body xác nhận `ok`.
- [ ] Không gọi provider acceptance là bằng chứng message đã hiển thị trên thiết bị.
- [ ] Lưu channel/ts khi Web API trả về; không tạo reference giả cho webhook.
- [ ] Liên kết interaction bằng workspace, channel và message timestamp hoặc operation reference.
- [ ] Dedup Events API bằng `event_id`; dedup interactive callback bằng interaction key phù hợp payload và unique constraint.
- [ ] `block_actions`, reaction và thread reply chỉ được diễn giải theo action thực tế.
- [ ] Không suy ra read receipt từ reaction, reply hoặc App Home open.
- [ ] Nếu cần xác nhận tiếp nhận, cung cấp acknowledgement action tường minh.
- [ ] Ghi actor, thời điểm và loại acknowledgement.
- [ ] Không coi một actor tương tác là đại diện cho toàn channel.
- [ ] Metrics phân biệt attempt, accepted delivery, interaction và acknowledgement.
- [ ] Metric labels không dùng định danh có cardinality cao.
- [ ] Log và trace có correlation ID nhưng không chứa credential hoặc payload nhạy cảm.
- [ ] Dashboard dùng nhãn “chưa ghi nhận tương tác”, không “chưa đọc”.
- [ ] SLO chỉ đo provider acceptance, latency và acknowledgement có thể quan sát.
- [ ] Escalation dựa trên acknowledgement deadline, không dựa trên read rate không có bằng chứng.
- [ ] Đã kiểm thử duplicate, timeout, event đến muộn và nhiều actor.

Slack chấp nhận message, người dùng tương tác và người dùng đọc là ba sự kiện khác nhau. Observability tốt phải giữ nguyên ranh giới đó: lưu response provider làm bằng chứng gửi tới Slack, lưu callback/event làm bằng chứng cho action cụ thể, và ghi rõ khi hệ thống chưa có bằng chứng đọc. Nếu cần xác nhận trách nhiệm tiếp nhận cảnh báo, hãy thiết kế acknowledgement tường minh và đo thời gian phản hồi của acknowledgement đó.

## Tài liệu Slack tham khảo

- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Block Kit interactivity](https://docs.slack.dev/interactivity/handling-user-interaction/)
- [Events API](https://docs.slack.dev/apis/events-api/)
- [reaction_added event](https://docs.slack.dev/reference/events/reaction_added/)
- [Java Slack SDK Events API guide](https://docs.slack.dev/tools/java-slack-sdk/guides/events-api/)
