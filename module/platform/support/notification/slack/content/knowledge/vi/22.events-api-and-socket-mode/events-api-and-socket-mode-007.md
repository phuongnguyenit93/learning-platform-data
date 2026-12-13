# Envelope acknowledgment của Socket Mode khác với xác minh HTTP request

Slack có hai cách chuyển Events API và payload tương tác đến ứng dụng: HTTP Request URL và Socket Mode qua WebSocket. Cả hai đều yêu cầu ứng dụng xác nhận đã nhận payload, nhưng giao thức xác nhận và cách xác thực request khác nhau hoàn toàn.

Với **HTTP mode**, Slack gửi một HTTP POST đến endpoint của ứng dụng. Ứng dụng phải xác minh chữ ký `X-Slack-Signature` bằng Signing Secret trên raw request body, kiểm tra timestamp chống replay, rồi trả HTTP 2xx trong thời hạn. Với **Socket Mode**, ứng dụng duy trì một WebSocket đã được xác thực bằng App-level Token; mỗi payload đến trong một envelope có `envelope_id`, và ứng dụng gửi một message acknowledgment trở lại trên chính WebSocket đó. Không cần tính HMAC signature riêng cho từng envelope Socket Mode.

Điểm quan trọng là acknowledgment chỉ xác nhận việc tiếp nhận payload ở tầng giao thức. Nó không tự chứng minh nghiệp vụ đã hoàn tất, message đã được gửi hay người dùng đã được phục vụ. Ứng dụng vẫn cần lưu event bền vững, chống xử lý trùng và quản lý lỗi nghiệp vụ.

## 1. Hai giao thức nhận payload của Slack

| Đặc điểm | HTTP Request URL | Socket Mode |
|---|---|---|
| Kênh truyền | HTTP POST đến endpoint công khai | WebSocket hai chiều do ứng dụng mở tới Slack |
| Kết nối | Request-response ngắn, stateless | Kết nối lâu dài, stateful |
| Điểm nhận | Request URL cố định do ứng dụng cấu hình | WSS URL được cấp động khi gọi `apps.connections.open` |
| Xác thực payload | Xác minh HMAC từ Signing Secret, timestamp và raw body | Kết nối WebSocket đã được xác thực; không xác minh chữ ký HTTP cho từng envelope |
| Acknowledgment | Trả HTTP 2xx, thường là `200 OK` | Gửi JSON response chứa `envelope_id` trên WebSocket |
| Thời hạn phản hồi | Events API và interactive request cần được ack trong khoảng 3 giây | Java SDK hướng dẫn ack envelope trong vòng 3 giây |
| Retry metadata | HTTP retry headers như `x-slack-retry-num`, `x-slack-retry-reason` | Envelope có `envelope_id`; payload Events API có `event_id` để deduplicate |
| Hạ tầng inbound | Cần endpoint HTTPS Slack truy cập được | Không cần public inbound Request URL; ứng dụng cần outbound WebSocket |

Chọn giao thức ở cấu hình Slack app. Khi bật Socket Mode, Slack chuyển Events API và interactive payload qua WebSocket thay vì gửi chúng tới HTTP Request URL. Request URL không cần cấu hình cho các luồng này. Khi tắt Socket Mode, ứng dụng có thể quay lại HTTP Request URL.

## 2. Envelope của Socket Mode có cấu trúc gì?

Mỗi payload Socket Mode được bọc trong một envelope. Các trường quan trọng gồm:

- `type`: loại envelope, ví dụ `events_api`, `interactive` hoặc `slash_commands`.
- `envelope_id`: định danh của envelope hiện tại; ứng dụng phải gửi lại giá trị này khi acknowledge.
- `payload`: dữ liệu Events API hoặc interaction thực tế.
- `accepts_response_payload`: cho biết acknowledgment có thể kèm payload phản hồi hay chỉ xác nhận đã nhận.

Ví dụ envelope của Events API:

```json
{
  "type": "events_api",
  "envelope_id": "b8f7c0b0-1d4c-4c91-a2d0-7f2a6c9e1001",
  "accepts_response_payload": false,
  "payload": {
    "token": "deprecated-verification-token",
    "team_id": "T0123456789",
    "api_app_id": "A0123456789",
    "event": {
      "type": "app_mention",
      "user": "U0123456789",
      "channel": "C0123456789",
      "text": "@notify trạng thái deploy?",
      "ts": "1712345678.000200"
    },
    "event_id": "Ev0123456789",
    "event_time": 1712345678
  }
}
```

`envelope_id` dùng để trả lời Slack cho đúng lần giao payload. Với Events API, `event_id` là định danh event ở cấp nghiệp vụ/giao nhận và phù hợp hơn cho deduplication. Không dùng `envelope_id` thay cho `event_id` trong kho chống trùng dài hạn.

Envelope của slash command hoặc button interaction có cùng lớp ngoài, nhưng `payload` bên trong mang schema riêng của loại tương tác. Không giả định mọi envelope đều có `payload.event` hoặc `event_id`.

## 3. Acknowledge envelope bằng cách nào?

Ứng dụng phải gửi một JSON response có `envelope_id` tương ứng trên WebSocket đã nhận envelope:

```json
{
  "envelope_id": "b8f7c0b0-1d4c-4c91-a2d0-7f2a6c9e1001"
}
```

Đây là acknowledgment tối thiểu. Nếu `accepts_response_payload` là `true`, một số loại interaction cho phép gửi thêm trường `payload` trong response:

```json
{
  "envelope_id": "b8f7c0b0-1d4c-4c91-a2d0-7f2a6c9e1002",
  "payload": {
    "text": "Đã nhận yêu cầu."
  }
}
```

Payload phản hồi tùy thuộc loại tương tác. Ví dụ slash command có thể nhận payload hiển thị message; modal submission có thể nhận `response_action` và view mới; dynamic menu có thể nhận danh sách options. Chỉ gửi response payload khi envelope cho phép và đúng schema của loại tương tác. Với envelope Events API thông thường, `accepts_response_payload` là `false`; chỉ cần acknowledge envelope.

Không gửi một HTTP `200 OK` để acknowledge Socket Mode. Không gọi API `apps.connections.open` để xác nhận từng envelope. Response phải đi qua WebSocket hiện tại và chứa đúng `envelope_id` mà Slack vừa gửi.

## 4. Vì sao Socket Mode không cần xác minh HMAC cho từng envelope?

Socket Mode nhận payload trên WebSocket được mở bằng App-level Token có scope `connections:write`. Ứng dụng kết nối outbound tới Slack và nhận dữ liệu qua kết nối đã xác thực. Slack mô tả đây là kết nối pre-authenticated; vì vậy không cần kiểm tra `X-Slack-Signature` cho từng message trên socket.

Điều này khác với HTTP mode. HTTP endpoint nhận request từ mạng và phải xác minh chữ ký từng request. Không có chữ ký HTTP trên WebSocket envelope để ứng dụng tính lại.

Không cần HMAC per-envelope **không có nghĩa là bỏ mọi kiểm soát bảo mật**. Ứng dụng vẫn phải:

- Bảo vệ App-level Token và chỉ cấp scope `connections:write` cần thiết.
- Chỉ xử lý message nhận trên WebSocket session do ứng dụng/SDK quản lý.
- Kiểm tra `api_app_id`, `team_id`, installation và loại payload theo cấu hình ứng dụng.
- Kiểm tra quyền nghiệp vụ của user trước khi thay đổi dữ liệu hoặc thực hiện thao tác nhạy cảm.
- Validate cấu trúc và kích thước payload trước khi đưa vào service.
- Không tin trường `token` cũ trong payload như cơ chế xác minh hiện đại; dùng giao thức kết nối và authorization phù hợp.
- Không ghi App-level Token, Bot Token, WSS URL tạm thời hoặc nội dung nhạy cảm vào log.

Nếu cùng service còn có HTTP endpoint nhận Slack request, chẳng hạn HTTP Events API hoặc HTTP interactivity, các request HTTP đó vẫn phải xác minh chữ ký theo Signing Secret. Quy tắc Socket Mode chỉ áp dụng cho payload nhận qua WebSocket.

## 5. Xác minh HTTP request bằng Signing Secret

Ở HTTP mode, Slack thêm các header:

- `X-Slack-Signature`: chữ ký HMAC của request.
- `X-Slack-Request-Timestamp`: thời điểm Slack tạo request.

Ứng dụng lấy **raw request body** trước khi JSON/form parser biến đổi dữ liệu. Chuỗi cơ sở để ký có dạng:

```text
v0:{timestamp}:{raw_request_body}
```

Sau đó tính HMAC-SHA256 bằng Signing Secret và so sánh với chữ ký nhận được. Cần dùng phép so sánh constant-time, đồng thời từ chối request có timestamp lệch quá xa đồng hồ hiện tại (Slack hướng dẫn ngưỡng 5 phút) để giảm nguy cơ replay.

Các bước xử lý HTTP request:

1. Đọc `X-Slack-Request-Timestamp` và `X-Slack-Signature`.
2. Kiểm tra timestamp còn trong cửa sổ cho phép.
3. Lấy raw body nguyên vẹn, không deserialize rồi serialize lại trước khi xác minh.
4. Tạo chuỗi `v0:{timestamp}:{body}` và tính HMAC-SHA256.
5. So sánh chữ ký bằng constant-time comparison.
6. Chỉ sau khi xác minh thành công mới parse payload và xử lý nghiệp vụ.
7. Trả HTTP 2xx trong thời hạn; với Events API, Slack yêu cầu phản hồi trong 3 giây.

Không dùng Signing Secret để tạo WebSocket URL và không dùng App-level Token để xác minh HTTP signature. Đây là hai credential và hai mục đích khác nhau.

## 6. HTTP acknowledgment khác Socket Mode acknowledgment

| Trường hợp | HTTP mode | Socket Mode |
|---|---|---|
| Events API event | Trả HTTP 2xx cho POST | Gửi response có `envelope_id` |
| Button/interactive payload | Trả HTTP 200 trong 3 giây; có thể kèm response body phù hợp | Acknowledge envelope; có thể kèm `payload` nếu `accepts_response_payload=true` |
| Slash command | Trả HTTP 200 trong 3 giây; body có thể là phản hồi command | Acknowledge envelope; payload phản hồi có thể được gửi trong ack nếu được cho phép |
| Modal submission | Trả HTTP response đúng schema tương tác | Acknowledge envelope và có thể kèm `response_action`/view nếu được cho phép |
| Xác minh request | HMAC + timestamp trên raw HTTP body | Không HMAC từng envelope; dựa trên kết nối WebSocket đã xác thực |

Trong Bolt for Java, handler thường trả `ctx.ack()`. Bolt adapter biết transport đang chạy ở HTTP hay Socket Mode và chuyển kết quả ack sang giao thức tương ứng. Không tự gửi HTTP response và WebSocket response cho cùng một envelope khi đã dùng Bolt; để framework quản lý acknowledgment.

## 7. Acknowledge vận chuyển không đồng nghĩa hoàn tất nghiệp vụ

Khi gửi ack, ứng dụng chỉ thông báo Slack rằng payload đã được nhận. Nó không có nghĩa:

- Incident đã được xử lý.
- Message đã được gửi bằng `chat.postMessage`.
- File đã upload và chia sẻ xong.
- Button action đã cập nhật thành công database.
- Người dùng đã nhận hoặc đọc phản hồi nghiệp vụ.

Hãy tách hai trạng thái:

| Trạng thái | Ý nghĩa | Ví dụ |
|---|---|---|
| Transport acknowledgment | Slack biết app đã nhận envelope/request | `envelope_id` được ack hoặc HTTP 200 được trả |
| Business completion | Ứng dụng đã hoàn tất công việc theo nghiệp vụ | Incident đã được claim, report đã tạo, notification đã gửi |

Với công việc kéo dài, hãy ghi event/command vào durable queue hoặc inbox trước khi ack, sau đó worker xử lý bất đồng bộ. Việc ghi vào queue phải nhanh và có giới hạn thời gian để vẫn đáp ứng cửa sổ ack. Nếu queue/database không nhận được công việc, không báo ack thành công rồi âm thầm làm mất payload.

Ví dụ luồng:

```mermaid
sequenceDiagram
    participant Slack
    participant Socket as SocketModeApp
    participant Inbox as Durable inbox/queue
    participant Worker
    participant API as Slack Web API
    Slack->>Socket: Envelope (envelope_id, payload)
    Socket->>Inbox: Persist event/command + dedupe key
    Inbox-->>Socket: Stored
    Socket-->>Slack: AckResponse(envelope_id)
    Worker->>Inbox: Claim pending job
    Worker->>API: Perform business action
    API-->>Worker: Result
    Worker->>Inbox: Mark completed / retry / dead-letter
```

## 8. Chống xử lý trùng và phân biệt các ID

Slack có thể gửi lại event khi không nhận được acknowledgment hoặc khi kết nối gặp sự cố. Ứng dụng cần idempotency ở tầng nghiệp vụ.

| ID | Phạm vi | Dùng cho |
|---|---|---|
| `envelope_id` | Một envelope Socket Mode | Ghép response ack với envelope đang được xử lý |
| `event_id` | Một Events API event | Deduplicate event và bảo vệ side effect khỏi chạy lặp |
| `action_ts` | Một thao tác tương tác cụ thể | Có thể kết hợp với team/user/action/message để tạo khóa dedupe nội bộ |
| `message.ts` | Một message Slack | Tham chiếu message trong API như update/delete/replies |
| `trigger_id` | Một tương tác có thể mở modal hoặc thực hiện thao tác ngắn hạn | Dùng theo đúng thời hạn và mục đích của Slack; không dùng làm ID event bền vững |

Với Events API, ưu tiên `event_id` làm khóa duy nhất trong inbox. Với interaction payload không có `event_id`, tạo khóa nội bộ từ các trường phù hợp như `team_id`, user ID, `action_id`, `action_ts`, channel và message timestamp. Không dùng riêng `envelope_id` làm idempotency key lâu dài vì một lần retry có thể được đóng gói trong envelope mới.

Ví dụ bảng inbox:

```sql
CREATE TABLE slack_event_inbox (
    event_key       VARCHAR(255) PRIMARY KEY,
    workspace_id    VARCHAR(64) NOT NULL,
    envelope_id     VARCHAR(128),
    event_type      VARCHAR(64) NOT NULL,
    payload_json    TEXT NOT NULL,
    status          VARCHAR(24) NOT NULL,
    received_at     TIMESTAMP NOT NULL,
    processed_at    TIMESTAMP
);
```

`event_key` là khóa idempotency do ứng dụng tạo; `envelope_id` chỉ được lưu để đối soát giao thức. Với payload nhạy cảm, giới hạn nội dung lưu, mã hóa dữ liệu phù hợp và đặt retention. Không lưu raw payload vô thời hạn chỉ để debug.

## 9. Java Slack SDK: Bolt tự quản lý envelope ack

Slack Java SDK có module `bolt-socket-mode` để chạy Bolt `App` qua Socket Mode. Cách đăng ký listener gần như giống HTTP mode. Với một workspace cố định, `App` dùng Bot Token để gọi Web API; `SocketModeApp` dùng App-level Token để mở kết nối.

Ví dụ dependency cho Jakarta stack (phù hợp với ứng dụng Java hiện đại dùng Jakarta WebSocket):

```xml
<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>bolt-jakarta-socket-mode</artifactId>
    <version>${slack-java-sdk.version}</version>
</dependency>
<dependency>
    <groupId>jakarta.websocket</groupId>
    <artifactId>jakarta.websocket-client-api</artifactId>
    <version>2.2.0</version>
</dependency>
<dependency>
    <groupId>org.glassfish.tyrus.bundles</groupId>
    <artifactId>tyrus-standalone-client</artifactId>
    <version>2.2.0</version>
</dependency>
```

Với stack cũ dùng `javax.websocket`, dùng `bolt-socket-mode`, `javax.websocket-api` và Tyrus 1.x theo hướng dẫn của phiên bản SDK; khi đó import `SocketModeApp` từ `com.slack.api.bolt.socket_mode`. Với Jakarta stack ở ví dụ bên dưới, import là `com.slack.api.bolt.jakarta_socket_mode.SocketModeApp`. Không trộn `bolt-socket-mode` và `bolt-jakarta-socket-mode` trong cùng runtime. Tất cả artifact `com.slack.api` nên dùng cùng một phiên bản.

### Tạo Bolt App và SocketModeApp

```java
import com.slack.api.bolt.App;
import com.slack.api.bolt.AppConfig;
import com.slack.api.bolt.jakarta_socket_mode.SocketModeApp;
import com.slack.api.model.event.AppMentionEvent;

String botToken = System.getenv("SLACK_BOT_TOKEN");
String appToken = System.getenv("SLACK_APP_TOKEN");

AppConfig config = AppConfig.builder()
    .singleTeamBotToken(botToken)
    .build();

App app = new App(config);

app.event(AppMentionEvent.class, (req, ctx) -> {
    // Chỉ thực hiện handoff nhanh, bền vững nếu event cần xử lý lâu.
    // Ví dụ: enqueue theo event_id trước khi trả ack.
    return ctx.ack();
});

SocketModeApp socketModeApp = new SocketModeApp(appToken, app);
socketModeApp.startAsync();
```

`SLACK_APP_TOKEN` phải là App-level Token có scope `connections:write` (thường bắt đầu bằng `xapp-`). `SLACK_BOT_TOKEN` là Bot Token được cấp khi cài app vào workspace (thường bắt đầu bằng `xoxb-`) và dùng cho Web API. Hai token không thay thế cho nhau. `start()` chặn thread hiện tại; `startAsync()` phù hợp hơn khi khởi động trong Spring Boot để không chặn Application startup thread.

Trong ứng dụng Spring, tạo `App` và `SocketModeApp` dưới dạng bean, sau đó gọi `startAsync()` trong lifecycle hook như `ApplicationRunner` hoặc `SmartLifecycle`. Quản lý việc dừng client theo API lifecycle của phiên bản SDK đang pin; không tạo một SocketModeApp mới cho mỗi request hoặc mỗi event. Với ứng dụng multi-workspace, cấu hình Bolt authorization/installation store phù hợp thay cho `singleTeamBotToken`.

### Khi tự quản lý SocketModeClient

Nếu không dùng Bolt, SDK cung cấp `SocketModeClient`. Ứng dụng phải đọc envelope, chọn handler, tạo ack response và gửi nó qua client:

```java
import com.slack.api.Slack;
import com.slack.api.socket_mode.SocketModeClient;
import com.slack.api.socket_mode.request.EventsApiEnvelope;
import com.slack.api.socket_mode.response.AckResponse;
import com.slack.api.socket_mode.response.SocketModeResponse;

String appLevelToken = System.getenv("SLACK_APP_TOKEN");

try (SocketModeClient client = Slack.getInstance().socketMode(appLevelToken)) {
    client.addEventsApiEnvelopeListener((EventsApiEnvelope envelope) -> {
        // Persist/handoff nhanh trước khi ack nếu cần đảm bảo không mất event.
        SocketModeResponse ack = AckResponse.builder()
            .envelopeId(envelope.getEnvelopeId())
            .build();

        client.sendSocketModeResponse(ack);
    });

    client.connect();
}
```

Đoạn code minh họa listener cho Events API envelope theo API Socket Mode client trong Slack Java SDK. Nếu tự xử lý interactive/slash command envelope, cần đăng ký listener phù hợp với loại message và chỉ gửi `payload` trong ack khi `accepts_response_payload` cho phép. `SocketModeClient` hỗ trợ đóng tài nguyên qua `close()`; try-with-resources giúp quản lý vòng đời trong ví dụ chạy đồng bộ. Với Jakarta WebSocket, dùng client artifact/backend Jakarta tương ứng (ví dụ `slack-jakarta-socket-mode-client`) theo Javadoc của phiên bản SDK; trong ứng dụng Spring Boot, high-level `bolt-jakarta-socket-mode` thường đơn giản hơn.

## 10. Vòng đời kết nối WebSocket

Socket Mode không dùng một WSS URL cố định được lưu trong cấu hình. Slack tạo URL tại runtime qua `apps.connections.open`; URL có thể được refresh định kỳ. Khi dùng SDK, `SocketModeApp`/`SocketModeClient` quản lý phần lớn chi tiết này. Nếu tự triển khai protocol, cần xử lý:

1. Gọi `apps.connections.open` bằng App-level Token trong Authorization header.
2. Kiểm tra response `ok` và lấy WSS URL.
3. Kết nối WebSocket đến URL vừa nhận.
4. Xử lý message `hello` để xác nhận session đã mở.
5. Nhận envelope, xử lý và gửi ack bằng đúng `envelope_id`.
6. Theo dõi message `disconnect` và lý do như `warning`, `refresh_requested` hoặc `link_disabled`.
7. Khi cần refresh, xin WSS URL mới và kết nối lại; không dùng URL cũ đã hết hiệu lực.

Slack có thể cảnh báo khoảng 10 giây trước khi ngắt kết nối bằng message `disconnect` có reason `warning`. Ngay cả khi không có cảnh báo, ứng dụng vẫn phải sẵn sàng xử lý `refresh_requested` và các lần ngắt kết nối bất ngờ. Dùng reconnect có backoff/jitter, giới hạn số lần thử và quan sát trạng thái kết nối.

Socket Mode hỗ trợ tối đa 10 WebSocket connection đồng thời cho một app. Khi có nhiều connection, Slack có thể gửi mỗi payload đến bất kỳ connection nào; không giả định payload được phân chia cố định theo instance. Nếu mở nhiều replica, cần thiết kế queue và dedupe dùng chung, đồng thời theo dõi số connection để không vượt giới hạn.

## 11. So sánh retry của HTTP với việc ack Socket Mode

Trong HTTP Events API, Slack xem lần giao thất bại nếu không nhận HTTP 2xx trong 3 giây. Slack có thể retry tối đa ba lần theo lịch tăng dần; các request retry có header `x-slack-retry-num` và `x-slack-retry-reason`. Vì vậy, HTTP handler nên ack sớm và deduplicate theo `event_id`.

Trong Socket Mode, Slack yêu cầu ack từng envelope để biết ứng dụng đã nhận payload. Envelope có `envelope_id` cho response tương ứng. Đừng áp dụng HTTP retry headers vào WebSocket envelope; đó là metadata của HTTP delivery. Dù transport khác nhau, ứng dụng vẫn phải thiết kế idempotent vì event có thể được giao lại khi acknowledgment hoặc kết nối bị gián đoạn.

| Vấn đề | HTTP mode | Socket Mode |
|---|---|---|
| Ack thất bại | Slack retry HTTP request; xem retry headers | Slack có thể giao lại payload; ack envelope để xác nhận receipt |
| Deduplication Events API | Dùng `event_id` | Dùng `event_id`, không dùng `envelope_id` làm khóa lâu dài |
| Định danh ack | Không có envelope ID; phản hồi cho request đang mở | `envelope_id` bắt buộc trong ack |
| Lỗi kết nối | HTTP timeout/5xx/redirect/TLS | WebSocket disconnect, refresh hoặc reconnect failure |
| Khôi phục | HTTP endpoint tiếp tục nhận request sau khi phục hồi | Mở lại kết nối bằng WSS URL mới và tiếp tục nhận envelope |

Ack không phải cơ chế exactly-once. Nếu ứng dụng ghi database thành công nhưng mất kết nối trước khi ack, Slack có thể giao lại event. Nếu ứng dụng ack trước khi ghi event bền vững rồi process chết, công việc có thể mất. Vì vậy, thứ tự phù hợp cho tác vụ quan trọng là: dedupe + persist vào inbox/queue, ack, sau đó xử lý bất đồng bộ.

## 12. Chọn HTTP hay Socket Mode?

Socket Mode phù hợp khi ứng dụng phát triển local, chạy sau firewall hoặc không thể công bố endpoint nhận HTTP. Nó giúp ứng dụng chủ động mở kết nối outbound và vẫn nhận Events API cùng interactive payload.

HTTP thường phù hợp hơn cho production cần vận hành đơn giản, mở rộng ngang và phân phối rộng. Slack khuyến nghị HTTP cho độ tin cậy kết nối production; ứng dụng muốn xuất hiện trên public Slack Marketplace phải dùng HTTP thay vì Socket Mode. Socket Mode là stateful, cần quản lý reconnect và số connection; HTTP stateless dễ định tuyến qua load balancer/proxy hơn.

| Tiêu chí | Chọn Socket Mode khi | Chọn HTTP khi |
|---|---|---|
| Network | Không thể mở inbound endpoint; outbound WebSocket được phép | Có thể cung cấp HTTPS Request URL ổn định |
| Môi trường | Local development, mạng nội bộ, sau firewall | Production service có ingress và load balancer |
| Scaling | Có thể quản lý connection state và giới hạn 10 connections/app | Cần scale stateless theo HTTP request |
| Marketplace | Không phù hợp với public Slack Marketplace hiện tại | Bắt buộc nếu muốn public Marketplace |
| Vận hành | Có đội ngũ theo dõi reconnect/refresh và WebSocket health | Muốn tận dụng HTTP observability, proxy và autoscaling thông thường |

## 13. Kiểm thử acknowledgment và xác thực

### Kiểm thử Socket Mode

- Envelope nhận được có `envelope_id` và app gửi ack chứa đúng ID đó.
- Events API envelope với `accepts_response_payload=false` chỉ nhận ack tối thiểu.
- Slash command/modal/dynamic menu chỉ nhận response payload khi flag cho phép và schema đúng loại tương tác.
- Handler ack trong thời hạn 3 giây.
- `event_id` được dùng để deduplicate event; envelope retry không tạo side effect trùng.
- App-level Token có `connections:write`; Bot Token chỉ dùng cho Web API.
- App xử lý `hello`, `warning`, `refresh_requested`, `link_disabled` và disconnect bất ngờ.
- WSS URL không bị lưu/log như một endpoint cố định.
- Nhiều instance không mở connection vượt giới hạn hoặc bỏ qua coordination.
- Không yêu cầu HTTP Signing Secret verification cho envelope nhận trên WebSocket đã xác thực.

### Kiểm thử HTTP mode

- Request chữ ký hợp lệ được chấp nhận; chữ ký sai bị từ chối.
- Raw body được dùng trước khi deserialize.
- Timestamp cũ hơn cửa sổ cho phép bị từ chối để chống replay.
- HTTP Events API nhận 2xx trong 3 giây.
- Retry headers được ghi nhận và `event_id` chống xử lý lặp.
- HTTP interaction trả acknowledgment trong 3 giây và body đúng schema nếu có response.
- Nếu cùng service có cả endpoint HTTP khác, mỗi endpoint Slack HTTP vẫn xác minh chữ ký riêng.

### Kiểm thử nghiệp vụ

- Queue/database ghi bền vững trước khi ack.
- Nếu queue không khả dụng, app không báo nhận thành công một cách giả tạo.
- Worker xử lý event sau ack và có retry/dead-letter riêng.
- Duplicate event không gửi hai Slack message hoặc thay đổi trạng thái hai lần.
- Log không chứa App-level Token, Bot Token, Signing Secret, WSS URL hoặc raw payload nhạy cảm.

## 14. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Gửi HTTP 200 nhưng Slack không nhận ack Socket Mode | Dùng nhầm giao thức; Socket Mode cần response WebSocket có `envelope_id` | Gửi `AckResponse`/response envelope qua socket |
| Tính HMAC cho Socket Mode envelope | Áp dụng nhầm HTTP verification vào WebSocket | Dựa vào authenticated WebSocket; kiểm tra authorization và payload ở tầng ứng dụng |
| Không gửi `envelope_id` hoặc dùng ID sai | Slack không ghép được ack với envelope | Echo đúng `envelope_id` nhận được |
| Ack sau khi gọi Web API hoặc truy vấn chậm | Vượt thời hạn acknowledgment | Persist nhanh rồi ack; chuyển công việc dài sang worker |
| Dùng `xoxb-` để gọi `apps.connections.open` | Nhầm Bot Token với App-level Token | Dùng App-level Token `xapp-` có `connections:write` |
| Dùng `xapp-` để gọi `chat.postMessage` | App-level Token không thay Bot Token | Dùng Bot Token/user token có scope phù hợp cho Web API |
| `invalid_auth` khi mở socket | App token sai, bị thu hồi hoặc thiếu scope | Cấp lại App-level Token và kiểm tra `connections:write` |
| Kết nối ngắt sau vài giờ | WSS URL được refresh định kỳ hoặc Slack gửi disconnect | Xin URL mới và reconnect; dùng SDK hoặc xử lý refresh đúng protocol |
| Xử lý event hai lần | Không dedupe theo `event_id` hoặc ack bị mất | Inbox unique key và idempotent worker |
| Spring Boot tạo nhiều kết nối ngoài ý muốn | Nhiều replica hoặc bean khởi tạo nhiều lần | Quản lý lifecycle và số connection theo deployment |
| HTTP request bị từ chối chữ ký | Dùng body đã deserialize, timestamp cũ hoặc secret sai | Xác minh raw body, clock và Signing Secret |

## 15. Quy trình triển khai an toàn

1. Quyết định HTTP hay Socket Mode dựa trên network, scaling và yêu cầu phân phối app.
2. Nếu dùng Socket Mode, bật Socket Mode trong Slack app settings và tạo App-level Token với `connections:write`.
3. Cài app để nhận Bot Token nếu listener cần gọi Web API.
4. Đăng ký event subscriptions và bật Interactivity/Slash Commands cần thiết; không điền Request URL cho các luồng chuyển qua Socket Mode.
5. Nạp `SLACK_APP_TOKEN` và `SLACK_BOT_TOKEN` từ secret store; không ghi vào repository.
6. Tạo `App` và `SocketModeApp` bằng Slack Java SDK; quản lý start/stop theo Spring lifecycle.
7. Ack envelope nhanh, ghi event vào inbox bền vững và deduplicate bằng ID phù hợp.
8. Theo dõi kết nối, refresh, reconnect, queue age và lỗi xử lý.
9. Nếu dùng HTTP mode, cấu hình HTTPS Request URL, xác minh HMAC raw body và trả HTTP 2xx trong 3 giây.
10. Kiểm thử duplicate, timeout, disconnect, token revoke, reconnect và lỗi queue trước khi triển khai production.

## 16. Tài liệu tham khảo

- [Slack: Using Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Slack: Comparing HTTP & Socket Mode](https://docs.slack.dev/apis/events-api/comparing-http-socket-mode/)
- [Slack Java SDK: Socket Mode](https://docs.slack.dev/tools/java-slack-sdk/guides/socket-mode/)
- [Slack: Verifying requests from Slack](https://docs.slack.dev/authentication/verifying-requests-from-slack/)
- [Slack: The Events API](https://docs.slack.dev/apis/events-api/)
- [Slack Java SDK: Reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)

## 17. Nguyên tắc cần ghi nhớ

Socket Mode acknowledgment là một response trên WebSocket chứa `envelope_id`; HTTP verification là việc xác minh HMAC chữ ký của từng HTTP request bằng Signing Secret, timestamp và raw body. Hai cơ chế không thay thế cho nhau. Với Socket Mode, kết nối đã được xác thực bằng App-level Token có `connections:write`, nên không cần HMAC từng envelope; với HTTP mode, phải xác minh chữ ký và trả HTTP 2xx trong thời hạn.

Ack chỉ xác nhận Slack đã giao payload đến ứng dụng. Hãy persist công việc trước khi ack, xử lý bất đồng bộ, deduplicate theo `event_id` hoặc khóa tương tác phù hợp và không dùng `envelope_id` làm khóa nghiệp vụ dài hạn. Dùng Bolt Java để framework quản lý ack, bảo vệ hai loại token riêng biệt và chuẩn bị reconnect khi WebSocket được refresh. Những nguyên tắc này giúp ứng dụng Java/Spring nhận Events API và tương tác Slack an toàn mà không nhầm xác nhận vận chuyển với hoàn tất nghiệp vụ.
