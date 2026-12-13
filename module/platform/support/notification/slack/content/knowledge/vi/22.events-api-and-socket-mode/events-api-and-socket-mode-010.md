# Socket Mode nhận dữ liệu không thay thế Web API gửi thông báo

Socket Mode và Slack Web API giải quyết hai chiều công việc khác nhau. Socket Mode mở một kết nối WebSocket để Slack chuyển Events API payload và tương tác của người dùng tới ứng dụng. Khi ứng dụng cần chủ động gửi thông báo vào channel, DM hoặc thread, nó vẫn gọi Web API qua HTTP, thường là `chat.postMessage` bằng bot token có scope `chat:write`. Một kết nối WebSocket đang hoạt động không tự cấp quyền gửi message và cũng không biến `xapp-` token thành token gọi Web API.

Bài học này thuộc chương **Events API và Socket Mode** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là phân biệt luồng nhận sự kiện với luồng gửi thông báo, cấu hình đúng hai loại token, xử lý Socket Mode envelope và kết hợp receiver với sender trong một ứng dụng Java/Spring.

Sau bài học, bạn có thể:

- Giải thích Socket Mode dùng WebSocket để nhận Events API và interactive payload.
- Phân biệt app-level token `xapp-` với bot token `xoxb-`.
- Cấu hình `connections:write` cho kết nối Socket Mode và `chat:write` cho gửi message.
- Hiểu vì sao Socket Mode không thay thế `chat.postMessage` hoặc Incoming Webhooks.
- Khởi chạy Socket Mode bằng Bolt for Java và Slack Java SDK.
- Acknowledge envelope đúng hạn, lưu sự kiện bền vững và chống xử lý trùng.
- Quản lý reconnect, refresh connection và nhiều WebSocket connection.
- Kết hợp inbound receiver với outbound notification worker trong Spring Boot.

## 1. Phân biệt hai chiều: nhận dữ liệu và gửi thông báo

Một Slack app thường có hai luồng độc lập:

- **Inbound:** Slack gửi sự kiện hoặc thao tác của người dùng tới ứng dụng. Ví dụ: người dùng mention bot, gửi DM, bấm Block Kit button, submit modal hoặc chạy slash command.
- **Outbound:** Ứng dụng chủ động gửi message, cập nhật message, thêm reaction hoặc thực hiện một hành động qua Slack API.

Socket Mode giải quyết luồng inbound bằng một kết nối WebSocket do ứng dụng chủ động mở tới Slack. Web API giải quyết luồng outbound bằng các HTTP request tới những method như `chat.postMessage`, `chat.update` hoặc `conversations.open`.

```text
                 SLACK PLATFORM
                       |
          +------------+-------------+
          |                          |
          | inbound payload          | outbound request
          v                          ^
   Socket Mode WebSocket             | HTTPS Web API
          |                          |
          v                          |
   SocketModeApp / Bolt              MethodsClient
          |                          ^
          v                          |
   Event / Interaction handler       Notification worker
          |                          ^
          v                          |
   Durable inbox / business service -+--- outbox / queue
```

Ví dụ: người dùng mention bot và hỏi tình trạng ticket. Socket Mode chuyển `app_mention` tới listener. Ứng dụng lưu command, acknowledge envelope, tra cứu ticket rồi dùng `chat.postMessage` để trả lời. Phần nhận mention chạy qua WebSocket; phần gửi câu trả lời chạy qua Web API HTTP. Nếu listener gọi `ctx.say()` của Bolt, SDK vẫn thực hiện thao tác gửi qua Slack Web API phía dưới.

Không nên xem Socket Mode như một API gửi message hai chiều tổng quát. Giao thức có phản hồi để acknowledge envelope và có thể mang response payload cho một số interactive request; đó là cơ chế phản hồi tương tác, không thay thế API tạo thông báo độc lập hoặc quy trình gửi message bền vững.

## 2. Socket Mode nhận những loại dữ liệu nào?

Socket Mode cho phép ứng dụng sử dụng Events API và các tính năng tương tác mà không cần public HTTP Request URL cho các payload đó. Khi bật Socket Mode, Slack gửi event và interactive payload qua WebSocket connection của app thay vì HTTP Request URL.

Các payload thường gặp:

| Loại envelope | Ví dụ | Mục đích |
|---|---|---|
| `events_api` | `app_mention`, `message`, `reaction_added` | Slack thông báo một sự kiện đã xảy ra |
| `interactive` | `block_actions`, `view_submission`, `view_closed` | Người dùng bấm button, chọn menu hoặc submit modal |
| `slash_commands` | `/notify`, `/ticket` | Người dùng gọi lệnh của ứng dụng |

Socket Mode là phương thức vận chuyển. Nó không tự đăng ký tất cả event và không tự cấp OAuth scope. Ứng dụng vẫn phải bật Event Subscriptions, chọn bot/user events cần nhận, cấu hình interactive features và cấp scope phù hợp. Nếu muốn nhận `app_mention`, phải đăng ký event đó và có quyền tương ứng; chỉ bật Socket Mode không đủ.

Socket Mode cũng không tự tạo logic xử lý nghiệp vụ. Listener vẫn phải parse payload, xác định actor, kiểm tra quyền, lưu dữ liệu và quyết định có gửi thông báo tiếp theo hay không.

## 3. Hai loại token có trách nhiệm khác nhau

Đây là điểm dễ nhầm nhất khi cấu hình Socket Mode:

| Token | Prefix thường gặp | Loại token | Scope tiêu biểu | Dùng để làm gì |
|---|---|---|---|---|
| App-level token | `xapp-` | App-level | `connections:write` | Gọi `apps.connections.open` để mở WebSocket Socket Mode |
| Bot token | `xoxb-` | Bot | `chat:write`, event scopes cần thiết | Gọi Web API và gửi message với danh tính bot |
| User token | `xoxp-` | User | `chat:write` hoặc các scope user phù hợp | Gọi Web API thay mặt user khi nghiệp vụ thực sự cần |

`connections:write` là scope của app-level token, cho phép tạo WebSocket URI và kết nối Socket Mode. Nó không phải scope gửi message. `chat:write` là scope của bot token hoặc user token, cho phép gửi message qua Web API. Không truyền `xapp-` token vào `Slack#methods(...)` với kỳ vọng gọi được `chat.postMessage`.

Ứng dụng một workspace thường có hai secret riêng:

```text
SLACK_APP_TOKEN=xapp-...   # Socket Mode connection
SLACK_BOT_TOKEN=xoxb-...   # Web API message sending
```

Đặt hai token trong secret manager hoặc secret environment variables. Không ghi token vào source code, log, exception message hoặc nội dung message. Với app được cài ở nhiều workspace, bot token là token theo từng installation; khi gửi outbound, phải lấy token của đúng workspace nhận thông báo.

## 4. Cấu hình Slack app cho Socket Mode và Web API

Trong Slack app settings, thực hiện các bước sau:

1. Vào **Settings → Basic Information**, tạo App-Level Token với scope `connections:write` và lưu giá trị `xapp-`.
2. Vào **Settings → Socket Mode**, bật **Enable Socket Mode**.
3. Trong **Features → Event Subscriptions**, bật subscription và chọn bot events hoặc user events ứng dụng thực sự cần.
4. Trong **Features → Interactivity & Shortcuts**, bật tương tác cần dùng như Block Kit buttons, shortcuts hoặc modals. Khi dùng Socket Mode, không cần nhập HTTP Request URL cho các interactive payload này.
5. Trong **OAuth & Permissions**, thêm bot scope `chat:write` nếu bot cần gửi message bằng Web API.
6. Cài đặt hoặc cài lại app vào workspace để các scope mới được cấp cho installation.
7. Lấy bot token `xoxb-` từ installation và lưu riêng với app-level token.

Khi bật Socket Mode, Events API và interactive payload sẽ chỉ được gửi qua WebSocket connection, không qua HTTP Request URL. Vì vậy, một app có thể không cần public inbound endpoint cho các payload này. Tuy nhiên, nếu app có OAuth installation flow cho nhiều workspace, redirect/callback endpoint của OAuth vẫn có thể cần được triển khai riêng. Socket Mode chỉ thay thế Request URL nhận event/interaction, không thay thế mọi endpoint HTTP của ứng dụng.

Socket Mode phù hợp khi ứng dụng chạy sau firewall hoặc không muốn mở public endpoint để Slack đẩy payload. Máy chủ vẫn phải có outbound network access tới Slack để gọi `apps.connections.open`, duy trì WSS và gọi Web API HTTPS.

Socket Mode chỉ hỗ trợ app dùng granular permissions. App rất cũ dùng classic permissions có thể cần migrate sang granular permissions trước khi bật. Kiểm tra trạng thái app và chính sách distribution trước khi chọn kiến trúc này.

Lưu ý phân phối: tài liệu Slack hiện ghi Socket Mode apps hiện chưa được phép liệt kê trên public Slack Marketplace. Slack có hỗ trợ triển khai app tới toàn bộ Enterprise organization theo cách phù hợp. Nếu sản phẩm bắt buộc được public Marketplace listing, hãy kiểm tra lại điều kiện phân phối và cân nhắc HTTP Request URL cho Events API/interactivity.

## 5. Luồng kết nối Socket Mode

WebSocket URL của Socket Mode không phải URL tĩnh do ứng dụng tự đặt. App-level token dùng để gọi `apps.connections.open`; Slack trả về một WSS URL có thời hạn và sẽ được refresh định kỳ.

```text
Java application
      |
      | HTTPS POST apps.connections.open
      | Authorization: Bearer xapp-...
      v
Slack Web API
      |
      | response: { ok: true, url: "wss://..." }
      v
Java WebSocket client
      |
      | connect to returned WSS URL
      v
Slack Socket Mode server
      |
      | hello
      | events_api / interactive / slash_commands envelopes
      v
Bolt listeners / SocketModeClient
```

Khi kết nối thành công, Slack gửi `hello` chứa thông tin app và thông tin connection. `approximate_connection_time` có thể giúp ước lượng thời gian connection tồn tại. Không hard-code WSS URL hoặc lưu lại URL cũ để tái sử dụng sau restart; hãy để SDK quản lý việc xin URL mới và kết nối lại.

## 6. Envelope và ACK trong Socket Mode

Một Socket Mode message có cấu trúc bao gồm payload, `envelope_id`, `type` và cờ `accepts_response_payload`:

```json
{
  "envelope_id": "unique-envelope-id",
  "type": "events_api",
  "accepts_response_payload": false,
  "payload": {
    "type": "event_callback",
    "event_id": "Ev123",
    "event": {
      "type": "app_mention",
      "user": "U123",
      "channel": "C123",
      "text": "<@B123> trạng thái ticket SUP-2041?"
    }
  }
}
```

`envelope_id` xác định message mà ứng dụng cần acknowledge. Ứng dụng gửi response qua WebSocket, tối thiểu chứa cùng `envelope_id`:

```json
{
  "envelope_id": "unique-envelope-id"
}
```

Slack yêu cầu acknowledge mỗi envelope để biết ứng dụng đã nhận payload. Với Java Slack SDK, hướng dẫn Socket Mode yêu cầu ACK trong vòng ba giây. Nếu một interactive envelope có `accepts_response_payload=true`, response có thể kèm payload phản hồi phù hợp với loại interaction. Không gửi message thông báo tùy ý qua ACK; dùng Web API cho thông báo độc lập.

ACK là xác nhận đã nhận envelope, không phải xác nhận nghiệp vụ đã hoàn tất. Một ứng dụng có thể acknowledge sau khi đã lưu command bền vững vào inbox, rồi xử lý nghiệp vụ và gửi message qua Web API ở worker khác. Nếu chỉ ACK rồi mới cố lưu công việc, một lỗi database sau ACK có thể làm mất yêu cầu.

Với Events API payload nhận qua Socket Mode, Slack mô tả WebSocket là pre-authenticated nên không cần xác minh HMAC signature cho từng event như khi nhận HTTP Request URL. Điều này chỉ áp dụng cho tính xác thực của kênh WebSocket; ứng dụng vẫn phải kiểm tra schema, app/installation context và quyền nghiệp vụ của người dùng trước khi thực hiện hành động.

## 7. Vì sao ACK nhanh nhưng vẫn cần xử lý bền vững?

Listener không nên giữ envelope mở trong khi gọi nhiều dịch vụ hoặc chờ Web API gửi message. Một luồng xử lý tốt:

1. Nhận envelope.
2. Kiểm tra loại envelope và dữ liệu cần thiết.
3. Ghi event/interaction command vào durable inbox bằng transaction ngắn.
4. ACK envelope trong thời hạn Slack yêu cầu.
5. Worker lấy command đã lưu và thực hiện business logic.
6. Nếu cần gửi thông báo, worker gọi Web API bằng bot token phù hợp.
7. Lưu kết quả gửi, bao gồm channel ID và message timestamp.

Ví dụ, khi nhận `app_mention`, listener chỉ cần lưu event ID, workspace, user ID, channel, text đã làm sạch và thời điểm nhận. Sau ACK, worker phân tích yêu cầu, kiểm tra quyền đọc ticket, tra cứu dữ liệu và gửi câu trả lời bằng `chat.postMessage`.

Sử dụng `event_id` hoặc một khóa idempotency phù hợp để ngăn xử lý một event nhiều lần. Khi không ACK đúng hạn, Slack có thể retry envelope; khi reconnect hoặc worker restart, cùng một nghiệp vụ cũng có thể được phục hồi. Không giả định mỗi event chỉ xuất hiện đúng một lần. Unique constraint ở inbox giúp event trùng không tạo ra hai business command hoặc hai thông báo.

## 8. Dùng Bolt for Java để nhận sự kiện

Slack Java SDK cung cấp `bolt-socket-mode` để kết nối Bolt `App` với Socket Mode. Với ứng dụng Spring Boot 3 dùng Jakarta APIs, có thể dùng `bolt-jakarta-socket-mode`. Chọn một biến thể tương thích với stack WebSocket của dự án; không đưa đồng thời hai adapter `javax` và `jakarta` vào cùng ứng dụng.

Ví dụ dependency Maven cho Spring Boot 3/Jakarta:

```xml
<properties>
    <slack-sdk.version>1.59.0</slack-sdk.version>
</properties>

<dependencies>
    <dependency>
        <groupId>com.slack.api</groupId>
        <artifactId>bolt</artifactId>
        <version>${slack-sdk.version}</version>
    </dependency>
    <dependency>
        <groupId>com.slack.api</groupId>
        <artifactId>bolt-jakarta-socket-mode</artifactId>
        <version>${slack-sdk.version}</version>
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
</dependencies>
```

Các module Slack Java SDK nên dùng cùng một version. Version `1.59.0` ở đây minh họa theo dependency sample của hướng dẫn Socket Mode; khi tạo dự án mới, hãy chọn một release tương thích hiện hành từ Java SDK Reference và khóa version thống nhất. Nếu dùng Spring Boot 2 hoặc stack `javax.websocket`, chọn `bolt-socket-mode` cùng các dependency `javax` tương ứng thay cho adapter Jakarta.

Ví dụ cấu hình môi trường:

```yaml
slack:
  app-token: ${SLACK_APP_TOKEN}
  bot-token: ${SLACK_BOT_TOKEN}
  app-id: ${SLACK_APP_ID}
```

## 9. Khởi tạo Bolt App và SocketModeApp

Với app cài trong một workspace, `AppConfig.singleTeamBotToken` cấu hình bot token để Bolt gọi các Web API khi cần. `SocketModeApp` nhận app-level token để mở WebSocket connection.

```java
import com.slack.api.bolt.App;
import com.slack.api.bolt.AppConfig;
import com.slack.api.bolt.jakarta_socket_mode.SocketModeApp;
import com.slack.api.model.event.AppMentionEvent;

public final class SlackSocketModeBootstrap {
    private SlackSocketModeBootstrap() {}

    public static SocketModeApp create(
            String botToken,
            String appToken,
            InboundEventInbox eventInbox) {

        AppConfig appConfig = AppConfig.builder()
                .singleTeamBotToken(botToken)
                .build();

        App app = new App(appConfig);
        app.event(AppMentionEvent.class, (req, ctx) -> {
            // Persist before ACK; a worker handles the longer business flow.
            eventInbox.accept(req);
            return ctx.ack();
        });

        return new SocketModeApp(appToken, app);
    }
}
```

`InboundEventInbox` là interface của ứng dụng, được inject vào factory. Nó nhận Bolt request để lưu cả event và metadata cần cho đối soát, đặc biệt là `event_id` khi request có cung cấp. Nếu muốn chạy standalone, gọi `start()` để mở connection và block thread hiện tại; trong Spring hoặc process có lifecycle riêng, `startAsync()` tránh block thread khởi động. Khi dừng ứng dụng, hãy đóng Socket Mode client theo lifecycle API của phiên bản SDK đang dùng để giải phóng WebSocket và thread nền.

`ctx.ack()` xác nhận envelope. `eventInbox.accept(...)` phải lưu event bền vững trước khi ACK. Nếu lưu thất bại, không trả ACK thành công; xử lý lỗi theo chính sách retry của listener và bảo đảm inbox có idempotency key. Không gọi `ctx.say()` hoặc chờ `chat.postMessage` trước ACK nếu công việc có thể kéo dài; hãy để worker gửi phản hồi sau.

## 10. Tích hợp receiver vào Spring Boot

Trong Spring Boot, tách cấu hình Bolt app khỏi thành phần khởi chạy Socket Mode. Ví dụ:

```java
import com.slack.api.bolt.App;
import com.slack.api.bolt.AppConfig;
import com.slack.api.bolt.jakarta_socket_mode.SocketModeApp;
import com.slack.api.model.event.AppMentionEvent;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackSocketConfiguration {
    @Bean
    App slackBoltApp(
            @Value("${slack.bot-token}") String botToken,
            InboundEventInbox eventInbox) {

        AppConfig config = AppConfig.builder()
                .singleTeamBotToken(botToken)
                .build();

        App app = new App(config);
        app.event(AppMentionEvent.class, (req, ctx) -> {
            eventInbox.storeAppMention(req);
            return ctx.ack();
        });
        return app;
    }

    @Bean
    SocketModeApp slackSocketModeApp(
            @Value("${slack.app-token}") String appToken,
            App slackBoltApp) {
        return new SocketModeApp(appToken, slackBoltApp);
    }
}
```

```java
import com.slack.api.bolt.jakarta_socket_mode.SocketModeApp;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public class SlackSocketModeRunner implements ApplicationRunner {
    private final SocketModeApp socketModeApp;

    public SlackSocketModeRunner(SocketModeApp socketModeApp) {
        this.socketModeApp = socketModeApp;
    }

    @Override
    public void run(ApplicationArguments args) {
        socketModeApp.startAsync();
    }
}
```

`InboundEventInbox.storeAppMention` nên ghi event cùng metadata cần thiết như event ID, workspace, user và channel vào database hoặc durable queue trong một thao tác ngắn. Với app đa workspace, không dùng `singleTeamBotToken`; cấu hình OAuth installation store và resolve bot token theo workspace/enterprise installation. Socket Mode app-level token vẫn xác định app-level connection, còn bot token outbound được chọn theo installation tương ứng.

Trong production, thêm health indicator cho trạng thái WebSocket, structured logging không chứa token, graceful shutdown, giới hạn concurrency và giám sát reconnect. `ApplicationRunner` ở trên chỉ minh họa khởi động; phần dừng cần gọi API lifecycle phù hợp với version SDK được khóa trong dự án.

## 11. Gửi thông báo bằng Web API sau khi nhận event

Socket Mode listener không gửi message chỉ bằng cách ACK envelope. Để tạo thông báo mới, dùng `MethodsClient` hoặc `AsyncMethodsClient` với bot token.

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackWebApiConfiguration {
    @Bean
    MethodsClient slackMethods(
            @Value("${slack.bot-token}") String botToken) {
        return Slack.getInstance().methods(botToken);
    }
}
```

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import org.springframework.stereotype.Service;

@Service
public class SlackNotificationSender {
    private final MethodsClient methods;

    public SlackNotificationSender(MethodsClient methods) {
        this.methods = methods;
    }

    public String send(String channelId, String text) throws Exception {
        ChatPostMessageResponse response = methods.chatPostMessage(req -> req
                .channel(channelId)
                .text(text));

        if (!response.isOk()) {
            throw new IllegalStateException(
                    "Slack rejected message: " + response.getError());
        }
        return response.getTs();
    }
}
```

Lời gọi trên là HTTP Web API request tới `chat.postMessage`, dùng bot token có `chat:write`. Slack trả `ok` để biểu thị kết quả nghiệp vụ; HTTP 200 không tự bảo đảm `ok=true`. Khi gửi thành công, lưu `channel` và `ts` để cập nhật message hoặc trả lời trong thread sau này.

Trong ứng dụng đa workspace, `MethodsClient` phải được tạo hoặc lấy từ token của installation đúng workspace. Không dùng một bot token của workspace A để gửi tới channel thuộc workspace B. Nếu gửi tới channel riêng tư, bot phải có quyền truy cập channel; nếu gửi DM, phải mở hoặc có conversation ID phù hợp.

## 12. Dùng AsyncMethodsClient cho worker gửi thông báo

Trong hệ thống có nhiều event, worker có thể gửi thông báo bằng `AsyncMethodsClient` để không giữ thread chờ HTTP response. Đây vẫn là Web API HTTP, không phải WebSocket Socket Mode.

```java
import com.slack.api.Slack;
import com.slack.api.methods.AsyncMethodsClient;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.util.concurrent.CompletableFuture;

public class AsyncSlackSender {
    private final AsyncMethodsClient methods;

    public AsyncSlackSender(String botToken) {
        this.methods = Slack.getInstance().methodsAsync(botToken);
    }

    public CompletableFuture<String> send(String channelId, String text) {
        return methods.chatPostMessage(req -> req
                        .channel(channelId)
                        .text(text))
                .thenApply((ChatPostMessageResponse response) -> {
                    if (!response.isOk()) {
                        throw new IllegalStateException(response.getError());
                    }
                    return response.getTs();
                });
    }
}
```

Async client có cơ chế hàng đợi và hỗ trợ rate limit. Worker vẫn cần kiểm tra `response.isOk()`, xử lý exception, lưu kết quả và áp dụng retry budget. Không đánh dấu outbox `SENT` ngay khi tạo `CompletableFuture`; chỉ cập nhật sau khi future hoàn tất với response thành công.

Với thông báo quan trọng, lưu event vào outbox trước khi xử lý. Socket Mode nhận event và ghi inbox; business service tạo notification command; worker gửi bằng Web API; kết quả giao nhận được lưu lại. Như vậy, việc Socket Mode disconnect không làm mất các notification command đã được lưu bền vững.

## 13. Incoming Webhooks cũng là một đường gửi riêng

Ngoài Web API, Slack còn hỗ trợ Incoming Webhooks. Webhook URL là một endpoint HTTPS riêng, gắn với cấu hình channel đã cấp khi cài đặt. Ứng dụng có thể POST payload tới URL này để gửi message mà không cần dùng `chat.postMessage`.

Incoming Webhooks cũng không chạy qua Socket Mode. Chúng là một cơ chế outbound độc lập:

| Cơ chế | Chiều dữ liệu | Cách gọi | Đích gửi |
|---|---|---|---|
| Socket Mode | Inbound | WebSocket connection từ app tới Slack | Slack gửi event/interaction tới app |
| Web API `chat.postMessage` | Outbound | HTTPS POST tới `slack.com/api/chat.postMessage` | Channel hoặc conversation ID được chỉ định |
| Incoming Webhook | Outbound | HTTPS POST tới webhook URL | Channel đã gắn với webhook configuration |

Nếu cần định tuyến linh hoạt theo channel, mở DM, cập nhật message hoặc quản lý thread bằng conversation ID và timestamp, Web API thường phù hợp hơn. Nếu chỉ cần gửi tới một channel cố định bằng URL đã cấu hình, Incoming Webhook có thể đơn giản hơn. Cả hai cách đều độc lập với Socket Mode.

Không nhầm app-level token `xapp-` với Incoming Webhook URL. Webhook URL là secret có khả năng gửi message tới đích đã cấu hình; phải bảo vệ như credential, không log hoặc commit vào repository.

## 14. Event subscriptions vẫn cần được cấu hình

Socket Mode chỉ thay thế transport tới Request URL; nó không tự quyết định Slack sẽ gửi event nào. Trong app settings, vẫn phải khai báo bot events hoặc user events cần nhận và cấp scope tương ứng.

Ví dụ:

| Nhu cầu | Event/subscription ví dụ | Scope hoặc cấu hình cần kiểm tra |
|---|---|---|
| Nhận mention bot | `app_mention` | `app_mentions:read` và đăng ký bot event |
| Nhận DM tới bot | `message.im` | Event subscription và quyền đọc DM phù hợp |
| Nhận reaction | `reaction_added` | Event subscription và scope đọc nội dung liên quan nếu cần |
| Nhận button click | `block_actions` | Bật Interactivity; không phải bot event subscription thông thường |
| Nhận slash command | Slash command đã khai báo | Bật command và xử lý payload tương tác |
| Nhận modal submit | `view_submission` | Bật Interactivity và xử lý modal callback |

Tên scope cụ thể phụ thuộc loại event và loại token; chỉ xin quyền tối thiểu cần thiết. Khi thay đổi scope, cài đặt lại app nếu Slack yêu cầu để installation nhận quyền mới.

## 15. Reconnect và refresh connection

Socket Mode connection không tồn tại vô thời hạn. Slack yêu cầu ứng dụng chuẩn bị cho connection refresh định kỳ, thường sau vài giờ. Ứng dụng có thể nhận disconnect reason như `warning`, `refresh_requested` hoặc `link_disabled`.

| Tín hiệu | Ý nghĩa | Hành động |
|---|---|---|
| `hello` | Connection đã thiết lập | Đánh dấu receiver connected và ghi connection metadata |
| `disconnect` với `warning` | Slack cảnh báo connection sắp bị đóng | Chuẩn bị mở connection mới nếu cần duy trì liên tục |
| `disconnect` với `refresh_requested` | Slack yêu cầu refresh connection | Xin WSS URL mới và reconnect |
| `disconnect` với `link_disabled` | Socket Mode đã bị tắt trong app settings | Báo cấu hình và không retry vô hạn |
| Network close/error | Kết nối bị ngắt ngoài dự kiến | Dùng reconnect/backoff, quan sát lỗi và khôi phục subscription |

Không lưu một WSS URL lâu dài; lấy URL mới bằng SDK hoặc `apps.connections.open`. Slack cho phép tối đa 10 WebSocket connections đồng thời cho một app. Khi mở nhiều connection, payload có thể đến bất kỳ connection nào; không giả định phân phối round-robin hoặc một event luôn quay lại cùng process.

Nhiều connection có thể hỗ trợ rolling restart hoặc tăng khả năng xử lý, nhưng không thay thế durable inbox và idempotency. Nếu chạy nhiều replica, tất cả replica cần dùng chung kho event/inbox và cơ chế claim để tránh xử lý cùng event hai lần.

## 16. Xử lý event và notification trong cùng kiến trúc

Một kiến trúc thực tế có thể tách bốn phần:

| Thành phần | Trách nhiệm |
|---|---|
| Socket Mode receiver | Duy trì WebSocket, nhận envelope và dispatch tới Bolt listener |
| Inbound event inbox | Ghi event ID, workspace, loại event và payload đã chuẩn hóa; chống trùng |
| Business processor | Kiểm tra actor, quyền, dữ liệu nghiệp vụ và tạo notification command |
| Outbound sender | Gửi qua `MethodsClient`, `AsyncMethodsClient` hoặc Incoming Webhook; lưu kết quả |

Ví dụ luồng mention:

1. Slack gửi `app_mention` qua Socket Mode.
2. Bolt listener nhận event và ghi inbox bằng `event_id`.
3. Listener ACK envelope.
4. Worker đọc inbox và kiểm tra user, workspace, nội dung cùng quyền truy cập ticket.
5. Worker tạo câu trả lời và notification command.
6. Outbox publisher gọi `chat.postMessage` bằng bot token có `chat:write`.
7. Khi response `ok:true`, lưu `channel` và `ts`.

Nếu event tạo ra một cập nhật ticket và cần thông báo nhiều channel, tạo delivery record riêng cho từng đích. Không để listener giữ WebSocket callback chờ tất cả outbound request hoàn tất.

## 17. Ví dụ sender có xử lý lỗi

Web API có thể trả HTTP 200 với `ok:false`, hoặc request có thể thất bại do network/HTTP error. Sender cần phân biệt các nhóm này:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;

public class SlackMessageGateway {
    private final MethodsClient methods;

    public SlackMessageGateway(MethodsClient methods) {
        this.methods = methods;
    }

    public ChatPostMessageResponse post(String channelId, String text)
            throws IOException, SlackApiException {

        ChatPostMessageResponse response = methods.chatPostMessage(req -> req
                .channel(channelId)
                .text(text));

        if (!response.isOk()) {
            // Business/API error such as channel_not_found or missing_scope.
            throw new IllegalStateException(
                    "Slack API rejected the message: " + response.getError());
        }
        return response;
    }
}
```

Trong triển khai production, không chỉ ném một exception chung rồi retry tất cả. `missing_scope`, `not_in_channel` hoặc `channel_not_found` cần sửa quyền/route. HTTP 429 cần tuân thủ `Retry-After`; timeout sau khi gửi request có thể tạo kết quả chưa xác định và cần đối soát trước khi retry. Dùng outbox và lưu `event_id` để xử lý bền vững.

## 18. Kiểm thử Socket Mode và Web API riêng biệt

Kiểm thử receiver và sender như hai adapter độc lập, sau đó kiểm thử luồng tích hợp:

| Nhóm kiểm thử | Tình huống | Kết quả mong đợi |
|---|---|---|
| Token | App token thiếu `connections:write` | Không mở được Socket Mode connection; lỗi cấu hình được báo rõ |
| Token | Dùng `xapp-` cho `chat.postMessage` | Web API không xác thực như bot token; sender test phải phát hiện cấu hình sai |
| Token | Bot token thiếu `chat:write` | Web API trả lỗi scope; không đánh dấu gửi thành công |
| Receiver | Nhận `hello` | Receiver chuyển sang trạng thái connected |
| Receiver | Nhận `events_api` envelope | Listener lưu event và ACK đúng envelope ID |
| Receiver | Nhận `interactive` envelope | Bolt dispatch đúng action/view handler và ACK |
| Receiver | Không ACK trong thời hạn | Test quan sát retry/redelivery và idempotency |
| Receiver | Connection refresh/disconnect | Client reconnect và tiếp tục nhận payload |
| Receiver | Hai connection cùng hoạt động | Event có thể đến connection bất kỳ; inbox chống trùng |
| Sender | `chat.postMessage` trả `ok:true` | Lưu channel ID và message timestamp |
| Sender | Response `ok:false` | Ghi mã lỗi, không đánh dấu SENT |
| Sender | HTTP 429 | Retry theo `Retry-After` và rate limit policy |
| Sender | Timeout sau khi gửi request | Đưa trạng thái UNKNOWN/đối soát theo chính sách |
| Integration | Mention bot dẫn tới câu trả lời | Inbound qua Socket Mode, outbound qua Web API |
| Integration | Slack WebSocket mất kết nối nhưng outbox còn job | Sender vẫn xử lý job đã lưu khi Web API hoạt động |

Mock `SocketModeClient` hoặc Bolt listener để kiểm tra dispatch/ACK mà không cần kết nối workspace thật. Dùng mock HTTP server hoặc mock `MethodsClient` để kiểm tra outbound response và lỗi. Một integration test với workspace sandbox nên xác nhận app settings, event subscription, bot scope, channel membership và message thật.

## 19. Các hiểu nhầm thường gặp

**Socket Mode tự gửi message được.** Socket Mode nhận event và interaction qua WebSocket. ACK chỉ xác nhận envelope; message mới vẫn cần Web API hoặc Incoming Webhook.

**App-level token có thể gọi mọi Web API.** `xapp-` với `connections:write` mở Socket Mode connection. `chat.postMessage` cần bot/user token với `chat:write`.

**Bật Socket Mode là đủ để nhận mọi event.** Vẫn phải bật Event Subscriptions, chọn event và cấp scope phù hợp.

**Không cần public endpoint nghĩa là ứng dụng không cần HTTP.** App vẫn gọi Web API HTTPS outbound; OAuth install/redirect endpoint có thể vẫn cần public HTTP URL.

**ACK envelope nghĩa là nghiệp vụ đã hoàn tất.** ACK chỉ xác nhận đã nhận. Hãy persist command trước ACK rồi xử lý nghiệp vụ và gửi message ở worker.

**WebSocket connection không bao giờ ngắt.** Slack refresh connection định kỳ; ứng dụng phải hỗ trợ reconnect và graceful shutdown.

**Nhiều connection luôn chia event đều.** Slack có thể gửi payload tới bất kỳ connection đang mở; không dựa vào thứ tự hoặc affinity.

**Socket Mode loại bỏ authorization.** Kênh WebSocket được xác thực, nhưng actor vẫn phải được kiểm tra quyền nghiệp vụ trên tài nguyên trước mutation.

**`ctx.say()` gửi qua Socket Mode.** Bolt cung cấp helper tiện lợi, nhưng việc gửi message vẫn dùng Web API phía dưới.

## 20. Ví dụ hoàn chỉnh: nhận sự kiện và gửi cảnh báo

Giả sử hệ thống monitoring gửi một cảnh báo vào backend qua message broker nội bộ. Worker lưu incident và tạo notification command. Đồng thời, nhân viên có thể mention bot trong Slack để hỏi trạng thái incident.

Khi nhân viên mention bot, Socket Mode chuyển `app_mention` tới Bolt listener. Listener lưu event vào inbox rồi ACK envelope. Business processor xác minh workspace và user, tra cứu incident, rồi tạo câu trả lời. Outbound sender dùng `MethodsClient` với bot token `xoxb-` có `chat:write` để gọi `chat.postMessage` vào channel hoặc thread phù hợp.

Khi monitoring tạo incident mới, notification worker cũng gọi `chat.postMessage` qua Web API. Nó không cần chờ Socket Mode nhận event nào. Nếu WebSocket đang reconnect nhưng Web API HTTPS vẫn hoạt động, worker vẫn có thể gửi cảnh báo. Ngược lại, nếu Web API bị lỗi nhưng Socket Mode vẫn nhận mention, receiver vẫn có thể ACK và lưu yêu cầu; sender sẽ retry theo outbox khi API phục hồi.

Kiến trúc tách hai luồng giúp ứng dụng nhận được dữ liệu tương tác mà không cần public inbound endpoint, đồng thời vẫn gửi thông báo chủ động bằng API có scope và token phù hợp.

## Tài liệu tham khảo

- [Slack: Using Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)
- [Slack Java SDK: Socket Mode](https://docs.slack.dev/tools/java-slack-sdk/guides/socket-mode/)
- [Slack Java SDK: Using the Web API](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Slack: `apps.connections.open`](https://docs.slack.dev/reference/methods/apps.connections.open/)
- [Slack: `connections:write` scope](https://docs.slack.dev/reference/scopes/connections.write/)
- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: `chat:write` scope](https://docs.slack.dev/reference/scopes/chat.write/)
- [Slack Java SDK: Reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)

## Kết luận

Socket Mode là transport inbound: Slack đẩy Events API và interactive payload tới app qua WebSocket được mở bằng app-level token `xapp-` có `connections:write`. Web API là transport outbound: ứng dụng gọi các method HTTPS như `chat.postMessage` bằng bot token `xoxb-` có `chat:write`. Listener cần ACK từng envelope đúng hạn và lưu công việc bền vững trước ACK; worker gửi thông báo qua Web API rồi lưu `channel` và `ts`. Khi tách rõ receiver, inbox, business processor và sender, ứng dụng có thể nhận tương tác sau firewall mà vẫn gửi cảnh báo chủ động, kiểm soát quyền, retry và trạng thái giao nhận.
