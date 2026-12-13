# Socket Mode với app-level token và `connections:write`

Socket Mode cho phép ứng dụng nhận Events API, slash commands và tương tác Block Kit qua một kết nối WebSocket do ứng dụng chủ động mở tới Slack. Cách này phù hợp khi ứng dụng Java/Spring chạy trong mạng riêng hoặc môi trường không thể công khai một HTTP Request URL cho Slack truy cập. Ứng dụng gọi `apps.connections.open`, nhận URL WebSocket động rồi duy trì kết nối hai chiều để nhận các envelope.

Với `SUPPORT_NOTIFICATION_SLACK`, Socket Mode xử lý luồng **nhận** sự kiện và tương tác. App-level token bắt đầu bằng `xapp-` với scope `connections:write` chỉ dùng để mở kết nối Socket Mode. Bot token thường bắt đầu bằng `xoxb-` vẫn cần thiết nếu ứng dụng gọi Web API như `chat.postMessage`, `chat.update` hoặc cần truy cập tài nguyên theo bot scopes. Hai token có mục đích và quyền khác nhau, không thay thế cho nhau.

## 1. Socket Mode giải quyết vấn đề gì?

Ở chế độ Events API HTTP thông thường, Slack gửi request tới Request URL công khai của ứng dụng. Ứng dụng phải vận hành endpoint HTTPS có thể được Slack truy cập, xác minh request signature và phản hồi trong thời gian giới hạn.

Với Socket Mode, ứng dụng tự mở kết nối WebSocket outbound tới Slack. Slack gửi Events API và interactive payload qua kết nối đó. Ứng dụng không cần public Request URL cho các payload này; kết nối WebSocket thay thế đường nhận sự kiện HTTP.

| Tiêu chí | Events API qua HTTP | Socket Mode |
| --- | --- | --- |
| Hướng kết nối | Slack gọi endpoint của ứng dụng | Ứng dụng mở WebSocket tới Slack |
| Public Request URL | Cần endpoint HTTPS có thể truy cập | Không cần Request URL cho Events API/interactive payload |
| Firewall | Cần cho phép kết nối inbound tới endpoint | Cần cho phép kết nối outbound WebSocket tới Slack |
| Nhận event | HTTP request chứa event payload | WebSocket envelope chứa payload và `envelope_id` |
| Xác nhận nhận payload | HTTP 2xx | Gửi acknowledgement chứa `envelope_id` qua WebSocket |
| Vòng đời kết nối | Mỗi event là một request | Kết nối lâu dài, cần reconnect/refresh |

Socket Mode hữu ích cho hệ thống trong private subnet, sau corporate firewall hoặc khi không muốn mở inbound endpoint chỉ để nhận event. Nó không loại bỏ yêu cầu outbound network: runtime phải kết nối được tới Slack API và WebSocket endpoint qua TLS. Nếu egress proxy hoặc firewall chặn WebSocket, ứng dụng vẫn không thể nhận event.

Slack hiện yêu cầu app dùng granular permissions để bật Socket Mode và nêu rằng app dùng Socket Mode chưa thể được liệt kê trong public Slack Marketplace. Nếu sản phẩm cần phân phối qua Marketplace, cần kiểm tra giới hạn phân phối này trước khi chọn kiến trúc.

Khi bật Socket Mode trong app settings, Slack chuyển Events API và interactive payload sang WebSocket. Nếu chuyển chế độ trong lúc ứng dụng chưa có kết nối hoạt động, có thể có khoảng thời gian không nhận được event. Hãy chuẩn bị token, dependency và kết nối trước khi chuyển môi trường production.

## 2. Phân biệt app-level token và bot token

Đây là phần cấu hình quan trọng nhất của Socket Mode:

| Token | Prefix thường gặp | Scope liên quan | Mục đích |
| --- | --- | --- | --- |
| App-level token | `xapp-` (hoặc `xoxe.xapp-` khi bật token rotation) | `connections:write` | Gọi `apps.connections.open` để tạo WebSocket URL và mở Socket Mode connection |
| Bot token | `xoxb-` | Ví dụ `chat:write`, `app_mentions:read` | Gọi Web API theo quyền bot và xử lý nghiệp vụ của Slack app |
| User token | `xoxp-` | User scopes tương ứng | Thực hiện API thay mặt người dùng khi app có use case và quyền phù hợp; không cần cho Socket Mode cơ bản |

`connections:write` là app-level scope. Nó cho phép tạo WebSocket URI và kết nối Socket Mode thông qua `apps.connections.open`; scope này không cấp quyền đăng message vào channel. Muốn gửi message, bot token phải được cài vào workspace và có bot scope phù hợp, chẳng hạn `chat:write`.

Không truyền app-level token vào `MethodsClient` để gọi `chat.postMessage`. Không truyền bot token vào `apps.connections.open` để mở Socket Mode. Tách cấu hình thành `SLACK_APP_TOKEN` và `SLACK_BOT_TOKEN` giúp tránh nhầm credential và giới hạn quyền khi xoay vòng hoặc thu hồi token.

## 3. Bật Socket Mode trong Slack app

Thực hiện cấu hình trong trang quản lý Slack app:

1. Mở app cần cấu hình và vào **Basic Information**.
2. Trong phần **App-Level Tokens**, tạo token mới.
3. Cấp scope `connections:write` cho app-level token và lưu token vào secret manager. Token thông thường có prefix `xapp-`; nếu bật token rotation, access token có thể có prefix `xoxe.xapp-`.
4. Vào **Socket Mode** và bật **Enable Socket Mode**.
5. Trong **Event Subscriptions**, bật event subscription và chọn bot events mà ứng dụng cần nhận. Ví dụ `app_mention` cần bot scope `app_mentions:read`.
6. Nếu dùng slash command, khai báo command trong phần **Slash Commands** và cấp bot scope `commands` theo cấu hình app.
7. Nếu dùng Block Kit buttons hoặc modal, cấu hình **Interactivity** và các feature tương ứng; Socket Mode sẽ chuyển interactive payload qua WebSocket.
8. Cài đặt hoặc cài đặt lại app vào workspace để các bot scopes mới có hiệu lực và nhận bot token `xoxb-`.

Ví dụ manifest rút gọn:

```yaml
_metadata:
  major_version: 1
display_information:
  name: Support Notification
features:
  bot_user:
    display_name: Support Notification
oauth_config:
  scopes:
    bot:
      - app_mentions:read
      - chat:write
settings:
  socket_mode_enabled: true
  event_subscriptions:
    bot_events:
      - app_mention
```

Manifest trên minh họa cấu trúc cấu hình app và event subscription. App-level token vẫn cần được tạo riêng trong App-Level Tokens với `connections:write`; không đưa giá trị token thật vào manifest hoặc source control. Bổ sung bot scopes và subscriptions theo đúng loại event/interaction ứng dụng cần xử lý.

## 4. Cấu hình dependency cho Spring Boot 3

Slack Java SDK cung cấp Bolt adapter cho Socket Mode. Với ứng dụng Spring Boot 3 dùng Jakarta namespace, có thể dùng `bolt-jakarta-socket-mode` cùng Jakarta WebSocket API và Tyrus 2.x.

Ví dụ Gradle Kotlin DSL:

```kotlin
val slackSdkVersion = providers.gradleProperty("slackSdkVersion").get()

dependencies {
    implementation("com.slack.api:bolt-jakarta-socket-mode:$slackSdkVersion")
    implementation("jakarta.websocket:jakarta.websocket-client-api:2.2.0")
    implementation("org.glassfish.tyrus.bundles:tyrus-standalone-client:2.2.0")
}
```

Trong `gradle.properties`, quản lý `slackSdkVersion` theo phiên bản Slack Java SDK mà dự án đã kiểm tra. Các module Slack SDK như `bolt-jakarta-socket-mode`, `bolt` và `slack-api-client` nên dùng cùng một release version. Tyrus và Jakarta WebSocket client cần tương thích với nhau và với runtime Java.

Nếu ứng dụng dùng Spring Boot 2 hoặc một stack cũ dựa trên `javax.websocket`, SDK cũng có `bolt-socket-mode` và Tyrus 1.x. Không trộn `javax.websocket` với `jakarta.websocket` trong cùng một cấu hình client. Chọn đúng adapter theo namespace của ứng dụng và kiểm tra dependency tree nếu một thư viện khác kéo thêm phiên bản WebSocket không tương thích.

## 5. Cấu hình token trong Spring

Đặt token ở environment hoặc secret manager, không hard-code trong Java hay file cấu hình được commit.

Ví dụ `application.yml`:

```yaml
slack:
  app-token: ${SLACK_APP_TOKEN}
  bot-token: ${SLACK_BOT_TOKEN}
  socket-mode:
    enabled: true
```

Bind cấu hình bằng `@ConfigurationProperties`:

```java
@Validated
@ConfigurationProperties(prefix = "slack")
public record SlackProperties(
    @NotBlank String appToken,
    @NotBlank String botToken,
    SocketMode socketMode
) {
    public record SocketMode(boolean enabled) {}
}
```

Trong production, không log đối tượng `SlackProperties`, `AppConfig` hoặc Authorization header. App-level token và bot token đều là credential có thể cấp quyền truy cập; giới hạn quyền đọc secret cho process cần dùng và có quy trình thu hồi/xoay vòng.

## 6. Khởi tạo Bolt App và SocketModeApp

Bolt cho Java cho phép đăng ký event, command và interaction handler như ở chế độ HTTP. Phần khác biệt chính là adapter `SocketModeApp` nhận app-level token và duy trì WebSocket connection.

Ví dụ tạo Bolt app cho một workspace:

```java
import com.slack.api.bolt.App;
import com.slack.api.bolt.AppConfig;
import com.slack.api.bolt.jakarta_socket_mode.SocketModeApp;
import com.slack.api.model.event.AppMentionEvent;

@Configuration
@EnableConfigurationProperties(SlackProperties.class)
public class SlackSocketModeConfiguration {

    @Bean
    App slackBoltApp(
        SlackProperties properties,
        NotificationEventInbox inbox
    ) {
        AppConfig appConfig = AppConfig.builder()
            .singleTeamBotToken(properties.botToken())
            .build();

        App app = new App(appConfig);

        app.event(AppMentionEvent.class, (req, ctx) -> {
            inbox.storeIfAbsent(req.getEvent());
            return ctx.ack();
        });

        return app;
    }

    @Bean
    SocketModeApp slackSocketModeApp(
        SlackProperties properties,
        App slackBoltApp
    ) {
        return new SocketModeApp(properties.appToken(), slackBoltApp);
    }
}
```

`NotificationEventInbox.storeIfAbsent` đại diện cho thao tác ghi event bền vững, nhanh và có idempotency key. Không thực hiện truy vấn dài, gọi dịch vụ khác hoặc gửi nhiều Slack API trước khi `ctx.ack()`. Handler cần trả acknowledgement trong thời hạn Slack quy định. Ví dụ dùng `AppMentionEvent` và `app_mention`; nếu ứng dụng nhận event khác, đăng ký đúng event class và bot scope tương ứng.

Khởi động Socket Mode không chặn thread chính bằng `startAsync()`:

```java
@Bean
ApplicationRunner startSlackSocketMode(SocketModeApp socketModeApp) {
    return args -> socketModeApp.startAsync();
}
```

`start()` mở kết nối rồi block thread gọi nó; `startAsync()` phù hợp hơn khi Spring cần tiếp tục khởi động web server và các bean khác. Trong ứng dụng production, gắn vòng đời Socket Mode với Spring lifecycle: khởi động một lần, theo dõi trạng thái kết nối, ngừng nhận công việc mới khi shutdown và đóng client theo API lifecycle của phiên bản SDK đang pin. Nếu dùng primitive `SocketModeClient`, client hỗ trợ `close()` và có thể được quản lý bằng `try-with-resources` hoặc bean lifecycle.

Không tạo `SocketModeApp` mới mỗi lần có event hoặc mỗi lần gửi notification. Socket Mode là một kết nối nhận sự kiện dài hạn; hãy để Spring quản lý một instance theo app installation/connection strategy đã thiết kế.

## 7. App-level token mở kết nối như thế nào?

Ở tầng giao thức, Slack Java SDK thực hiện các bước sau:

1. Gọi `apps.connections.open` với app-level token trong HTTP Authorization header dạng Bearer.
2. Slack xác thực `connections:write` và trả response `ok: true` cùng trường `url` có scheme `wss://`.
3. Client mở WebSocket tới URL được cấp.
4. Slack gửi thông điệp `hello` sau khi kết nối được thiết lập.
5. Slack gửi các envelope chứa Events API payload hoặc interactive payload.
6. Ứng dụng xác nhận từng envelope bằng `envelope_id`.

URL WebSocket được tạo động và được làm mới định kỳ. Không lưu cố định URL vào cấu hình, không hard-code URL mẫu và không dùng lại URL cũ như một endpoint vĩnh viễn. SDK quản lý việc lấy endpoint mới khi cần reconnect.

Ví dụ request ở mức HTTP để hiểu cơ chế:

```http
POST https://slack.com/api/apps.connections.open
Authorization: Bearer xapp-your-app-level-token
Content-Type: application/x-www-form-urlencoded
```

Response thành công có dạng:

```json
{
  "ok": true,
  "url": "wss://wss.slack.com/link/?ticket=temporary-ticket"
}
```

Đây là ví dụ minh họa; ticket và URL thực tế do Slack cấp tại runtime. Không đưa app token vào query parameter hoặc log URL có ticket. Dùng Authorization header theo hợp đồng API.

## 8. Envelope và `envelope_id`

Mỗi payload Socket Mode được bọc trong envelope. Một envelope thường có các trường:

| Trường | Ý nghĩa |
| --- | --- |
| `type` | Loại envelope, ví dụ `events_api`, `interactive` hoặc loại payload tương tác khác |
| `envelope_id` | ID duy nhất dùng để xác nhận đã nhận envelope |
| `payload` | Nội dung Events API hoặc interactive payload |
| `accepts_response_payload` | Cho biết acknowledgement có thể kèm response payload hay không |

Ví dụ envelope sự kiện:

```json
{
  "envelope_id": "dbdd0ef3-1543-4f94-bfb4-133d0e6c1545",
  "type": "events_api",
  "accepts_response_payload": false,
  "payload": {
    "type": "event_callback",
    "event": {
      "type": "app_mention",
      "user": "U123ABC456",
      "text": "<@U999> help",
      "channel": "C123ABC456"
    }
  }
}
```

`envelope_id` là định danh giao thức để Slack biết ứng dụng đã nhận payload. Nó không phải event ID nghiệp vụ và không nên dùng thay cho `event_id` trong Events API hoặc idempotency key nội bộ. Lưu event ID/payload đã chuẩn hóa để chống xử lý trùng khi có retry hoặc reconnect.

Vì payload đến qua WebSocket đã được xác thực bằng kết nối Socket Mode, ứng dụng không xác minh `X-Slack-Signature` cho từng envelope như cách nhận Events API qua HTTP. Điều này không có nghĩa payload được phép thay đổi trạng thái nghiệp vụ mà không kiểm tra: vẫn phải xác minh workspace/installation, user, channel, action token, quyền và cấu trúc dữ liệu trước khi thực hiện command.

## 9. Acknowledge envelope trong thời hạn

Ứng dụng phải gửi acknowledgement cho mỗi envelope để Slack biết payload đã được nhận. Với Socket Mode, acknowledgement được gửi ngược qua WebSocket và chứa `envelope_id`. Slack yêu cầu xác nhận nhanh, trong khoảng 3 giây.

Với Bolt, `ctx.ack()` trong handler thực hiện acknowledgement theo protocol. Không tự gửi một acknowledgement thứ hai bằng `SocketModeClient` nếu Bolt đã quản lý envelope.

Nếu dùng primitive Socket Mode client, Slack Java SDK cung cấp `AckResponse`:

```java
try (SocketModeClient client = Slack.getInstance().socketMode(appToken)) {
    client.addEventsApiEnvelopeListener(envelope -> {
        eventInbox.storeIfAbsent(envelope.getPayload());

        SocketModeResponse ack = AckResponse.builder()
            .envelopeId(envelope.getEnvelopeId())
            .build();

        client.sendSocketModeResponse(ack);
    });

    client.connect();
}
```

Ví dụ trên minh họa listener cho Events API envelope. Nếu tự xử lý protocol ở mức thấp, phải xử lý và acknowledge cả các loại envelope mà app đăng ký nhận, bao gồm interactive payload và command; không chỉ xử lý `events_api`. Với envelope có `accepts_response_payload = true`, ứng dụng có thể gửi payload phản hồi tương tác phù hợp. Với event thông thường, acknowledgement đơn giản chỉ cần `envelope_id`.

Không chờ thao tác nghiệp vụ dài trước khi ack. Một mẫu phù hợp là validate payload tối thiểu, ghi vào durable inbox/queue bằng transaction ngắn, ack ngay, rồi worker xử lý nghiệp vụ và ghi kết quả. Nếu ghi bền vững thất bại, không giả vờ command đã được nhận; cần có chiến lược lỗi và quan sát rõ ràng.

## 10. Xử lý Events API và interactive payload qua cùng kết nối

Socket Mode hỗ trợ cả Events API và tương tác:

| Payload | Ví dụ | Xử lý |
| --- | --- | --- |
| Events API | `app_mention`, `message`, `reaction_added` | Đăng ký event subscription và bot/user scopes tương ứng |
| Slash command | `/support-status` | Khai báo command và xử lý command payload |
| Block Kit action | Button `Acknowledge`, `Resolve` | Đăng ký interactivity và xử lý `block_actions` |
| Modal | `view_submission`, `view_closed` | Xử lý submission/close và trả response action khi envelope cho phép |
| App Home | `app_home_opened` | Xử lý event mở tab và cập nhật view nếu cần |

Socket Mode thay đổi transport nhận payload, không thay đổi cấu trúc nghiệp vụ của event hoặc interaction. Payload bên trong envelope tương tự payload mà ứng dụng nhận qua HTTP mode. Các quy tắc xác thực quyền người dùng, idempotency, kiểm tra stale button và xử lý business state vẫn phải áp dụng.

Khi dùng Bolt, các listener như `app.event(...)`, `app.command(...)` và action handlers vẫn được đăng ký như khi chạy HTTP mode. Adapter Socket Mode nhận envelope và chuyển payload vào Bolt. Đây là lý do nên dùng Bolt nếu ứng dụng có nhiều loại interaction; nó quản lý phần protocol và dispatch handler.

## 11. Kết hợp Socket Mode với Slack Web API

Socket Mode chỉ là đường nhận sự kiện. Khi ứng dụng cần trả lời mention, đăng cảnh báo hoặc cập nhật message, vẫn gọi Slack Web API bằng bot token:

```java
MethodsClient methods = Slack.getInstance().methods(botToken);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("Đã nhận yêu cầu hỗ trợ. Mã sự kiện: " + eventId)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}
```

Tách luồng nhận và luồng gửi:

- Socket Mode connection nhận event và interaction bằng app-level token.
- Bolt handler xác nhận envelope nhanh và ghi event vào inbox.
- Worker đọc inbox/outbox, áp dụng nghiệp vụ và gửi message bằng bot token.
- Web API response được lưu để truy vết channel, `ts` và kết quả gửi.

Không thực hiện HTTP Web API call đồng bộ kéo dài bên trong handler trước khi ack. Nếu cần trả lời trực tiếp cho interaction, dùng response payload được hỗ trợ và acknowledgement trong giới hạn thời gian; tác vụ dài nên chuyển sang worker.

Incoming Webhooks vẫn có thể được dùng như cơ chế outbound riêng. Socket Mode không thay thế webhook URL, cũng không làm webhook URL trở thành token dùng để mở WebSocket.

## 12. Reconnect và refresh connection

Socket Mode connection không phải kết nối vĩnh viễn. Slack có thể yêu cầu refresh định kỳ hoặc ngắt kết nối vì cấu hình app thay đổi, network interruption hay lý do vận hành. Ứng dụng cần sẵn sàng mở endpoint mới và tiếp tục nhận payload.

Các thông điệp điều khiển thường gặp:

| Thông điệp | Ý nghĩa | Hành động |
| --- | --- | --- |
| `hello` | Kết nối WebSocket đã được thiết lập | Đánh dấu connection hoạt động và ghi nhận metadata an toàn |
| `disconnect` với `reason: warning` | Slack cảnh báo kết nối sắp bị đóng | Chuẩn bị tạo connection mới |
| `disconnect` với `reason: refresh_requested` | Slack yêu cầu làm mới session | Lấy endpoint mới và reconnect |
| `disconnect` với `reason: link_disabled` | Socket Mode đã bị tắt trong app settings | Dừng reconnect vô hạn và báo lỗi cấu hình |
| WebSocket error/close | Lỗi mạng hoặc connection đã đóng | Dùng reconnect/backoff theo SDK và theo dõi trạng thái |

Slack có thể gửi warning trước khi đóng connection và có thể gửi `refresh_requested`; ứng dụng vẫn phải xử lý trường hợp không có warning. Java SDK `SocketModeClient` có `connectToNewEndpoint()` để lấy endpoint mới và kết nối lại. Khi dùng Bolt `SocketModeApp`, để adapter quản lý reconnect theo phiên bản SDK đang dùng; không xây thêm một vòng reconnect cạnh tranh với SDK nếu chưa có lý do cụ thể.

Không retry reconnect liên tục không có backoff khi token sai hoặc Socket Mode bị tắt. Phân loại lỗi credential/configuration với lỗi mạng tạm thời. Theo dõi connection state và readiness; một process chỉ được xem là sẵn sàng nhận event khi kết nối đã mở thành công.

## 13. Nhiều WebSocket connection và triển khai nhiều replica

Slack cho phép tối đa 10 WebSocket connections đang mở đồng thời cho một app. Khi có nhiều connection, mỗi payload có thể được chuyển tới bất kỳ connection nào; ứng dụng không nên giả định Slack sẽ broadcast cùng payload tới tất cả connection hoặc phân phối theo thứ tự cố định.

Điều này ảnh hưởng cách triển khai:

- Một instance đơn giản có thể duy trì một Socket Mode connection.
- Nhiều replica có thể mở nhiều connection để tăng khả năng sẵn sàng hoặc throughput, nhưng cần tính tổng connection trên toàn app và không vượt giới hạn Slack.
- Mọi replica phải ghi command/event vào inbox dùng chung hoặc broker bền vững.
- Idempotency và deduplication vẫn cần thiết vì event có thể được gửi lại khi acknowledgement không hoàn tất.
- Không dùng bộ nhớ local của từng replica làm nguồn trạng thái duy nhất cho interaction hoặc incident.
- Khi rolling deploy, mở connection mới và xác nhận hoạt động trước khi đóng instance cũ nếu chiến lược triển khai cần giảm gián đoạn.

Nhiều connection không có nghĩa là mỗi event được xử lý nhiều lần trên từng replica; Slack phân phối payload tới một connection. Tuy nhiên, hệ thống vẫn cần idempotency để chống retry, redelivery hoặc command lặp từ người dùng. Thiết kế database inbox với unique event key và worker claim nguyên tử giúp các replica phối hợp an toàn.

## 14. Socket Mode trong Spring Boot lifecycle

Socket Mode là một client chạy lâu dài, vì vậy nên quản lý vòng đời cùng Spring ApplicationContext:

1. Bind và validate app-level token cùng bot token khi khởi động.
2. Tạo Bolt `App` và đăng ký event/command/action handlers.
3. Tạo một `SocketModeApp` cho app installation/connection strategy.
4. Khởi động bằng `startAsync()` sau khi Spring context sẵn sàng.
5. Expose trạng thái connection để readiness/health check phản ánh khả năng nhận event.
6. Khi shutdown, ngừng nhận công việc mới, để inbox/outbox giữ lại công việc chưa xử lý và đóng WebSocket client theo lifecycle API của phiên bản SDK.

Không coi việc Spring Boot web server đã mở port là bằng chứng Socket Mode đang hoạt động. Có thể ứng dụng trả health endpoint HTTP bình thường trong khi WebSocket đã mất kết nối. Nên có health indicator riêng cho connection state, thời điểm kết nối gần nhất và số event đang chờ xử lý.

Nếu ứng dụng chạy nhiều replica, readiness cần được đánh giá theo thiết kế phân phối connection. Không cho tất cả replica tự restart đồng loạt khi một health probe tạm thời thất bại; có thể tạo reconnect storm hoặc vượt giới hạn connection. Dùng backoff, jitter và rolling restart có kiểm soát.

## 15. Bảo vệ app-level token và bot token

App-level token `xapp-` có quyền mở Socket Mode connection. Bot token `xoxb-` có quyền API theo bot scopes đã cấp. Cả hai đều phải được bảo vệ:

- Lấy token từ secret manager hoặc environment được bảo vệ.
- Không commit token vào `application.yml`, Gradle file, manifest hoặc repository.
- Không log Authorization header, app token, bot token hoặc URL WebSocket chứa ticket.
- Cấp `connections:write` cho app-level token và chỉ các bot scopes cần thiết cho bot token.
- Giữ mapping token theo đúng Slack app/workspace installation.
- Thu hồi và tạo token mới khi nghi ngờ bị lộ; triển khai secret mới theo rolling restart hoặc cơ chế refresh được hỗ trợ.
- Nếu bật token rotation, xử lý access token và refresh token theo quy trình Slack; không giả định app-level token luôn bất biến nếu tổ chức đã bật rotation.

App-level token không phải bot identity và không nên được dùng làm bằng chứng user/installation cho business authorization. Khi nhận event, lấy `team.id`, installation context và user ID từ payload đã được SDK parse; xác minh chúng khớp dữ liệu installation mà ứng dụng quản lý.

## 16. Xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `apps.connections.open` trả `missing_scope` | App-level token thiếu `connections:write` | Tạo/cập nhật app-level token đúng scope |
| `invalid_auth` khi mở connection | Dùng bot token thay app token, token sai hoặc đã thu hồi | Kiểm tra token `xapp-` và secret source |
| Slack không gửi event | Chưa bật Socket Mode, chưa subscribe event hoặc app chưa cài lại sau đổi scope | Kiểm tra app settings, event subscription và installation |
| WebSocket không kết nối được | Egress firewall/proxy chặn WebSocket hoặc URL tạm thời đã hết hiệu lực | Kiểm tra outbound TLS/WebSocket và để SDK lấy URL mới |
| Nhận event nhưng Slack báo timeout/retry | Envelope không được ack trong thời hạn | Kiểm tra handler latency, queue/database latency và `envelope_id` ack |
| Message không gửi được sau khi nhận event | Bot token thiếu `chat:write`, bot chưa vào channel hoặc channel sai | Kiểm tra bot scopes, membership và Web API response |
| Event bị xử lý hai lần | Redelivery, interaction click lặp hoặc inbox thiếu unique key | Dùng event ID/idempotency key và transaction atomic |
| Socket Mode ngắt theo chu kỳ | Slack yêu cầu refresh hoặc mạng không ổn định | Theo dõi `disconnect` reason và reconnect behavior của SDK |
| Spring Boot khởi động nhưng không nhận event | `startAsync()` chưa chạy, token sai hoặc connection chưa ready | Kiểm tra startup log và health indicator Socket Mode |
| Dependency conflict `javax`/`jakarta` | Chọn sai adapter hoặc WebSocket implementation | Dùng đúng `bolt-jakarta-socket-mode` với Jakarta/Tyrus 2.x cho Spring Boot 3 |

Không ghi token hoặc URL có ticket vào log khi điều tra. Chỉ log error code, connection state, app/workspace ID an toàn và correlation ID cần thiết.

## 17. Kiểm thử Socket Mode

Kiểm thử nên bao gồm cấu hình app, giao thức envelope, reconnect và tích hợp Spring:

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| App-level token có `connections:write` | `apps.connections.open` trả URL WebSocket |
| Dùng bot token để mở Socket Mode | Bị từ chối; test xác nhận không trộn token |
| Socket Mode bật và app đã subscribe `app_mention` | Handler nhận event mention |
| Envelope được nhận | Ứng dụng ack đúng `envelope_id` trong deadline |
| Envelope lặp | Inbox deduplicate; nghiệp vụ không chạy hai lần |
| Interactive button payload | Action handler nhận payload và kiểm tra quyền/version |
| Handler ghi inbox chậm hoặc DB lỗi | Không báo nhận thành công nếu command chưa được lưu bền vững |
| `refresh_requested` | Client lấy endpoint mới và kết nối lại |
| WebSocket close/network interruption | SDK reconnect theo policy; health state phản ánh mất kết nối |
| Token bị thu hồi | Connection không hoạt động và cảnh báo cấu hình được phát |
| Nhiều replica | Tổng connection nằm trong giới hạn; inbox dùng chung và xử lý idempotent |
| Spring context shutdown | Client dừng có kiểm soát, công việc chưa xử lý vẫn nằm trong inbox |

Trong unit test, kiểm thử Bolt handlers với payload mẫu và mock inbox/service. Trong integration test, dùng Slack app/workspace thử nghiệm với app-level token riêng; kiểm tra kết nối thật, nhận event, acknowledgement và gửi Web API bằng bot token. Không dùng token production trong test log hoặc CI. Có thể mô phỏng reconnect bằng cách đóng WebSocket hoặc dùng chế độ debug reconnect nếu SDK/Slack docs của phiên bản hiện tại hỗ trợ.

## 18. Metrics và vận hành

Theo dõi cả kết nối lẫn quá trình xử lý event:

- Trạng thái Socket Mode connection: connecting, connected, reconnecting, disconnected.
- Thời điểm `hello` gần nhất và thời lượng mỗi connection.
- Số lần `refresh_requested`, reconnect, WebSocket error và thời gian reconnect.
- Số envelope nhận được theo loại `events_api`, `interactive` và command.
- Thời gian từ lúc nhận envelope tới lúc ack; tỷ lệ ack trễ hoặc thất bại.
- Số event trong inbox, tuổi event pending và số lần deduplicate.
- Thời gian xử lý handler/worker và tỷ lệ lỗi theo action/event type.
- Số Web API call lỗi sau khi nhận event, tách riêng khỏi lỗi Socket Mode transport.
- Số connection đang mở trên toàn app và cảnh báo khi gần giới hạn.

Log nên có `envelope_id`, event ID, workspace ID, payload type, connection state và correlation ID. Không log raw payload chứa `response_url`, trigger ID hoặc dữ liệu cá nhân không cần thiết. Alert khi connection mất lâu hơn ngưỡng vận hành, acknowledgement latency tăng hoặc inbox backlog vượt SLA.

## 19. Nguyên tắc áp dụng

- Dùng app-level token `xapp-` có scope `connections:write` để mở Socket Mode.
- Dùng bot token `xoxb-` với bot scopes như `chat:write` cho Web API; không trộn hai token.
- Bật Socket Mode, khai báo event subscriptions/interactivity và cài app với scopes cần thiết.
- Với Spring Boot 3, chọn `bolt-jakarta-socket-mode` cùng Jakarta WebSocket/Tyrus 2.x tương thích.
- Dùng Bolt `SocketModeApp` nếu cần xử lý Events API, slash commands và Block Kit interactions; để Bolt quản lý envelope protocol.
- Acknowledge mỗi envelope trong thời hạn, không chờ tác vụ nghiệp vụ dài.
- Ghi event vào inbox/queue bền vững và dùng idempotency để xử lý redelivery an toàn.
- Không hard-code WebSocket URL; để SDK lấy endpoint mới và xử lý refresh/reconnect.
- Quản lý connection theo Spring lifecycle, health check và graceful shutdown.
- Giới hạn số connection, phối hợp nhiều replica bằng inbox dùng chung và giám sát backlog.
- Bảo vệ app token, bot token và URL có ticket; theo dõi connection, ack latency và reconnect.

Socket Mode với `connections:write` tạo một đường nhận event chủ động qua WebSocket, phù hợp với ứng dụng Java/Spring không muốn mở public Request URL. Khi tách đúng app-level token khỏi bot token, dùng SDK quản lý connection, acknowledge envelope nhanh và lưu event bền vững trước khi xử lý nghiệp vụ, hệ thống có thể nhận Slack events và interactions ổn định trong môi trường nhiều replica.

## Tài liệu tham khảo

- [Slack Developer Docs — Using Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Slack Developer Docs — Socket Mode for Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/guides/socket-mode/)
- [Slack Developer Docs — `connections:write` scope](https://docs.slack.dev/reference/scopes/connections.write/)
- [Slack Developer Docs — Tokens and app-level token rotation](https://docs.slack.dev/authentication/tokens/)
