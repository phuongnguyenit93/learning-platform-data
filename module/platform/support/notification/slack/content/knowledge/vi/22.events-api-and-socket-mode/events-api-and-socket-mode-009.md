# Bolt for Java để định tuyến event, action và acknowledgment

Bolt for Java là framework của Slack giúp ứng dụng Java nhận request từ Slack, định tuyến event hoặc interaction tới handler phù hợp và trả acknowledgement theo giao thức Slack. Trong ứng dụng Spring, Bolt có thể đảm nhiệm lớp tích hợp Slack; service nghiệp vụ vẫn xử lý phân quyền, cập nhật incident, lưu trạng thái và tạo thông báo.

Với SUPPORT_NOTIFICATION_SLACK, cần phân biệt ba loại luồng: Events API gửi event như mention hoặc message; Interactivity gửi action như button, select và modal submission; Web API được ứng dụng gọi để gửi message, ephemeral response hoặc cập nhật view. Bolt định tuyến request đầu vào tới handler; handler phải xác nhận request đúng hạn, sau đó mới thực hiện hoặc chuyển tác vụ dài sang worker.

## 1. Bolt đứng ở đâu trong kiến trúc?

Một ứng dụng Slack thường có các lớp:

1. **Slack transport:** HTTP Events API hoặc Socket Mode chuyển request/envelope từ Slack tới ứng dụng.
2. **Bolt app:** xác minh request theo cấu hình, parse payload và chọn listener đã đăng ký.
3. **Handler:** xử lý loại event/action cụ thể, lấy dữ liệu actor, conversation và action.
4. **Application service:** kiểm tra quyền, thực hiện nghiệp vụ và lưu trạng thái.
5. **Slack Web API client:** gửi message, ephemeral response, mở/cập nhật modal hoặc thực hiện thao tác Slack khác.

~~~mermaid
flowchart TD
    A[Slack Events API / Interactivity] --> B[HTTP endpoint hoặc Socket Mode]
    B --> C[Bolt for Java App]
    C --> D{Route theo payload}
    D --> E[Event listener]
    D --> F[Action / command / view listener]
    E --> G[Application service]
    F --> G
    G --> H[Database / Outbox]
    G --> I[Slack Web API]
    H --> J[Background worker]
    J --> I
~~~

Bolt giải quyết routing và giao thức Slack. Nó không tự quyết định user nào được nhận incident, không thay thế transaction database và không bảo đảm notification được gửi đúng một lần. Các trách nhiệm đó thuộc service nghiệp vụ và delivery pipeline.

## 2. Khởi tạo Bolt App

Thêm dependency Bolt for Java và chọn adapter theo transport. Dùng cùng một phiên bản tương thích cho các artifact thuộc Java Slack SDK; tránh trộn các phiên bản khác nhau giữa bolt, bolt-servlet hoặc bolt-socket-mode.

Trong single-workspace development app, có thể cấu hình signing secret và bot token qua secret manager hoặc biến môi trường:

~~~java
import com.slack.api.bolt.App;
import com.slack.api.bolt.AppConfig;

public final class SlackBoltConfiguration {

    public App createApp() {
        AppConfig config = new AppConfig();
        config.setSigningSecret(requiredEnv("SLACK_SIGNING_SECRET"));
        config.setSingleTeamBotToken(requiredEnv("SLACK_BOT_TOKEN"));

        return new App(config);
    }

    private String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing configuration: " + name);
        }
        return value;
    }
}
~~~

Đây là cấu hình minh họa cho một installation. Trong production nhiều workspace, dùng cơ chế OAuth/installation store của Bolt và resolve credential theo team hoặc enterprise context của request. Không dùng một bot token cố định cho mọi workspace. Không ghi token hoặc signing secret vào log.

SLACK_SIGNING_SECRET dùng để xác minh request HTTP từ Slack; bot token dùng để gọi Web API với quyền đã được cấp. Hai giá trị có mục đích khác nhau và không thể thay thế nhau.

## 3. Định tuyến Events API bằng event listener

Events API chuyển các sự kiện mà ứng dụng đã subscribe tới endpoint. Bolt cho phép đăng ký handler theo lớp event. Ví dụ, app_mention có thể được xử lý riêng với message event:

~~~java
import com.slack.api.bolt.App;
import com.slack.api.model.event.AppMentionEvent;
import com.slack.api.model.event.MessageEvent;

public class SlackEventRoutes {

    public void register(App app, IncidentEventService incidents) {
        app.event(AppMentionEvent.class, (req, ctx) -> {
            AppMentionEvent event = req.getEvent();

            incidents.handleMention(
                event.getUser(),
                event.getChannel(),
                event.getText(),
                event.getTs()
            );

            return ctx.ack();
        });

        app.event(MessageEvent.class, (req, ctx) -> {
            MessageEvent event = req.getEvent();

            // Chỉ xử lý loại message và conversation mà ứng dụng cần.
            if (event.getSubtype() == null && event.getText() != null) {
                incidents.inspectMessage(
                    event.getUser(),
                    event.getChannel(),
                    event.getText()
                );
            }

            return ctx.ack();
        });
    }
}
~~~

Các event class và getter cần khớp với model của phiên bản Slack SDK đang dùng. Ví dụ minh họa hai route riêng; không có nghĩa ứng dụng nên subscribe mọi message trong workspace. Chỉ đăng ký event cần thiết và cấp OAuth scopes tương ứng.

Một event handler thường cần:

- Lấy user, channel, timestamp và dữ liệu event từ payload đã được Bolt parse.
- Kiểm tra subtype hoặc điều kiện để tránh xử lý message do bot tạo nếu nghiệp vụ không cần.
- Chuyển dữ liệu tối thiểu sang application service.
- Acknowledge request đúng hạn.
- Dùng event ID của envelope làm khóa deduplication nếu sự kiện được lưu hoặc xử lý bất đồng bộ.

Không coi event payload là lệnh đã được ủy quyền. Ví dụ, event nhắc tới một incident chỉ cung cấp ngữ cảnh; service vẫn phải xác minh user có quyền xem incident trước khi trả dữ liệu.

## 4. Định tuyến button và select bằng action listener

Khi người dùng tương tác với Block Kit, Slack gửi interactive payload. action_id là khóa định tuyến tới handler đã đăng ký; value là dữ liệu do ứng dụng gắn vào element để tham chiếu đối tượng nghiệp vụ.

Ví dụ button:

~~~java
ButtonElement ackButton = ButtonElement.builder()
    .actionId("ack_incident")
    .text(PlainTextObject.builder().text("Nhận xử lý").build())
    .value("INC-1042")
    .style("primary")
    .build();
~~~

Đăng ký route:

~~~java
import com.slack.api.bolt.App;

public class SlackActionRoutes {

    public void register(App app, InteractionQueue queue) {
        app.blockAction("ack_incident", (req, ctx) -> {
            var payload = req.getPayload();
            var action = payload.getActions().get(0);

            String actorUserId = payload.getUser().getId();
            String channelId = payload.getChannel().getId();
            String incidentId = action.getValue();

            queue.enqueue(new IncidentAssignmentCommand(
                payload.getTeam().getId(),
                actorUserId,
                channelId,
                incidentId
            ));

            return ctx.ack();
        });
    }
}
~~~

Handler chỉ đưa command tối thiểu vào queue rồi acknowledge. Worker xử lý quyền và trạng thái incident sau đó. Trong triển khai thực tế, kiểm tra null và cấu trúc payload theo loại interaction; không giả định mọi action đều có channel, team hoặc một phần tử trong actions.

Không dùng action_id hay value làm bằng chứng danh tính. action_id là tên route; value là dữ liệu tham chiếu. Danh tính actor lấy từ user trong payload đã được xác minh. Backend vẫn phải kiểm tra actor có quyền nhận incident và incident chưa được người khác nhận.

### Các route tương tác khác

Bolt hỗ trợ các listener riêng cho những loại tương tác khác nhau:

| Loại interaction | Route Bolt thường dùng | Mục đích |
|---|---|---|
| Button, select, date picker trong Block Kit | blockAction(actionId, handler) | Xử lý thao tác từ message hoặc view |
| Slash command | command(commandName, handler) | Nhận lệnh như /incident-status |
| Global/message shortcut | globalShortcut hoặc messageShortcut | Mở một workflow từ Slack |
| Modal submit | viewSubmission(callbackId, handler) | Validate và nhận dữ liệu form |
| Modal close | viewClosed(callbackId, handler) | Dọn trạng thái tạm khi người dùng đóng view |
| App Home mở | Event listener cho app_home_opened | Render hoặc cập nhật Home tab |

Tên method và chữ ký handler có thể thay đổi theo major version. Hãy kiểm tra API của phiên bản Bolt for Java trong dự án trước khi sao chép nguyên ví dụ.

## 5. Acknowledgment là một phần của giao thức

Slack yêu cầu ứng dụng xác nhận request tương tác nhanh; với nhiều loại Events API và interactive request, cửa sổ phổ biến là khoảng 3 giây. Nếu ứng dụng xử lý quá lâu trước khi trả acknowledgement, Slack có thể đánh dấu request timeout và gửi retry hoặc hiển thị lỗi cho người dùng.

Trong Bolt, handler trả về response tạo từ ctx.ack() hoặc overload phù hợp với loại request. Ví dụ:

~~~java
app.command("/incident-status", (req, ctx) -> {
    String userId = ctx.getRequestUserId();
    return ctx.ack("Đã nhận lệnh. Đang kiểm tra trạng thái incident.");
});
~~~

Với block action, acknowledgement rỗng thường là đủ nếu ứng dụng sẽ gửi follow-up riêng:

~~~java
app.blockAction("ack_incident", (req, ctx) -> {
    interactionQueue.enqueue(toCommand(req.getPayload()));
    return ctx.ack();
});
~~~

Acknowledgement không đồng nghĩa với:

- Nghiệp vụ đã commit.
- Message đã được gửi tới channel.
- Người thao tác đã nhận ephemeral.
- Người dùng đã đọc hoặc đồng ý với kết quả.

Hãy dùng nội dung acknowledgement ngắn để báo đã nhận request nếu loại interaction hỗ trợ response hiển thị. Kết quả cuối cùng nên được gửi sau khi service nghiệp vụ xác nhận thành công hoặc thất bại.

## 6. Không thực hiện tác vụ dài trước khi ack

Các việc sau có thể khiến handler vượt thời hạn:

- Truy vấn nhiều hệ thống bên ngoài.
- Chạy báo cáo hoặc truy vấn database nặng.
- Chờ một transaction nghiệp vụ kéo dài.
- Gọi Slack Web API nhiều lần.
- Upload file hoặc dựng payload lớn.
- Chờ người dùng hoặc một service khác phản hồi.

Với tác vụ dài, xác minh request, kiểm tra trường bắt buộc, enqueue công việc và trả acknowledgement. Queue cần bền vững nếu mất interaction là không chấp nhận được; queue trong bộ nhớ có thể mất job khi process restart.

Luồng xử lý đề xuất:

1. Bolt nhận và xác minh request.
2. Handler trích event/action ID, actor, workspace và reference nghiệp vụ.
3. Handler ghi command vào queue/outbox có deduplication.
4. Handler trả ctx.ack() ngay sau khi enqueue thành công.
5. Worker kiểm tra quyền, cập nhật nghiệp vụ và lưu kết quả.
6. Worker gửi ephemeral feedback cho actor hoặc cập nhật message chung tùy kết quả.

Nếu enqueue thất bại, không trả acknowledgement thành công rồi âm thầm bỏ request. Chọn response lỗi phù hợp nếu còn trong thời hạn; đồng thời ghi nhận lỗi queue để vận hành điều tra.

## 7. Xử lý event retry và chống xử lý trùng

Slack có thể gửi lại event khi endpoint timeout hoặc không nhận được acknowledgement. Events API có thể cung cấp event_id trong event envelope và các retry headers như X-Slack-Retry-Num/X-Slack-Retry-Reason. Bolt có thể giúp parse request, nhưng ứng dụng vẫn cần idempotency ở tầng nghiệp vụ.

Với event được lưu để xử lý bất đồng bộ:

- Dùng event_id làm khóa deduplication ổn định cho event envelope.
- Đặt unique constraint trong database thay vì chỉ kiểm tra bằng một câu SELECT trước INSERT.
- Ghi event receipt và command/outbox trong cùng transaction nếu cần bảo đảm bền vững.
- Nếu event đã được xử lý, acknowledge retry mà không lặp lại side effect.
- Ghi nhận retry headers để quan sát nhưng không dùng chúng làm khóa duy nhất.

Với action payload, không phải mọi interaction đều có cùng một event_id như Events API. Có thể dùng interaction reference phù hợp, kết hợp team, user, action, message/view reference và thời điểm action; thiết kế khóa theo nghiệp vụ để double click không phân công incident hai lần.

Ví dụ, một lệnh nhận incident nên có ràng buộc nghiệp vụ trong database:

~~~sql
UPDATE incident
SET assignee_user_id = :actor_user_id,
    status = 'ACKNOWLEDGED'
WHERE incident_id = :incident_id
  AND assignee_user_id IS NULL
  AND status = 'OPEN';
~~~

Kiểm tra số dòng được cập nhật để xác định người dùng có thực sự nhận được incident hay incident đã được xử lý trước đó. Việc chỉ deduplicate Slack event mà không bảo vệ cập nhật nghiệp vụ vẫn có thể gây race condition khi người dùng nhấn button đồng thời.

## 8. Spring Boot với Bolt trong HTTP mode

HTTP mode phù hợp khi ứng dụng có endpoint công khai để Slack gửi Events API và Interactivity request. Bolt cung cấp servlet adapter; ứng dụng Spring Boot có thể đăng ký adapter tại một path như /slack/events. Cách đăng ký cụ thể tùy servlet container và phiên bản Bolt.

Ví dụ cấu hình theo hướng servlet registration:

~~~java
@Configuration
public class SlackBoltHttpConfiguration {

    @Bean
    public App slackBoltApp(
        SlackEventRoutes eventRoutes,
        SlackActionRoutes actionRoutes,
        IncidentEventService incidents,
        InteractionQueue queue
    ) {
        App app = createConfiguredBoltApp();
        eventRoutes.register(app, incidents);
        actionRoutes.register(app, queue);
        return app;
    }

    @Bean
    public ServletRegistrationBean<SlackAppServlet> slackEventsServlet(App app) {
        SlackAppServlet servlet = new SlackAppServlet(app);
        return new ServletRegistrationBean<>(servlet, "/slack/events");
    }
}
~~~

createConfiguredBoltApp() đại diện cho cấu hình App/AppConfig ở phần trước. Import và constructor của SlackAppServlet cần đối chiếu với artifact bolt-servlet và phiên bản đang sử dụng. Nếu dự án đã có servlet container hoặc adapter riêng, giữ một điểm tiếp nhận duy nhất và không đăng ký trùng path.

Trong Slack app configuration, đặt cùng request URL cho Events API và Interactivity nếu adapter Bolt xử lý cả hai loại payload tại endpoint đó. Nếu triển khai hai endpoint riêng, cấu hình route tương ứng và bảo đảm cả hai đi qua Bolt pipeline có xác minh request.

## 9. Socket Mode với Bolt for Java

Socket Mode thay đổi transport giữa Slack và ứng dụng: thay vì Slack gọi HTTP endpoint công khai, ứng dụng mở WebSocket connection tới Slack. Bolt vẫn định tuyến event/action tới cùng các handler đã đăng ký.

Ví dụ khởi động:

~~~java
import com.slack.api.bolt.App;
import com.slack.api.bolt.socket_mode.SocketModeApp;

public class SlackSocketModeRunner {

    public void start(App app) throws Exception {
        String appToken = requiredEnv("SLACK_APP_TOKEN");
        SocketModeApp socketModeApp = new SocketModeApp(appToken, app);
        socketModeApp.start();
    }

    private String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing configuration: " + name);
        }
        return value;
    }
}
~~~

Socket Mode cần app-level token có scope connections:write (thường có tiền tố xapp-) và bot token/installation để gọi Web API. App token và bot token là hai credential khác nhau. Không đưa app token vào nơi dùng bot token hoặc ngược lại.

Khi dùng Socket Mode:

- Bật Socket Mode trong Slack app configuration và cấp app token cần thiết.
- Vẫn subscribe các event cần thiết và cấp bot scopes tương ứng.
- Không cần public Request URL cho Events API/Interactivity theo kiểu HTTP callback.
- Duy trì WebSocket connection, xử lý reconnect và giám sát trạng thái kết nối.
- Không tự xây raw envelope acknowledgement nếu Bolt Socket Mode adapter đã quản lý protocol.

Socket Mode không bỏ yêu cầu xử lý nhanh. Slack gửi envelope có ID và cần acknowledgement qua WebSocket; Bolt adapter quản lý acknowledgement theo kết quả handler. Handler vẫn cần kết thúc nhanh và chuyển tác vụ dài sang worker.

## 10. Chọn HTTP mode hay Socket Mode

| Tiêu chí | HTTP mode | Socket Mode |
|---|---|---|
| Kết nối | Slack gọi endpoint ứng dụng | Ứng dụng mở WebSocket tới Slack |
| Endpoint công khai | Cần URL HTTPS có thể truy cập từ Slack | Không cần public Events API Request URL |
| Credential chính | Signing secret và bot token/installation | App-level token, bot token/installation |
| Phù hợp | Production có ingress/API gateway và endpoint ổn định | Development, mạng nội bộ hoặc môi trường khó expose endpoint |
| Vận hành | TLS, ingress, request timeout, scaling HTTP | WebSocket lifecycle, reconnect, connection health |
| Routing nghiệp vụ | Bolt handlers | Cùng Bolt handlers |

Chọn transport theo hạ tầng và yêu cầu vận hành. Không đăng ký cùng một event đồng thời qua HTTP và Socket Mode cho cùng installation nếu không có chiến lược tránh xử lý hai lần.

## 11. Tách route khỏi service nghiệp vụ

Handler nên mỏng. Nó trích dữ liệu từ Slack payload, tạo command/event và gọi service. Không đặt toàn bộ quy tắc phân công, phân quyền, retry hoặc định tuyến channel vào lambda handler.

Ví dụ cấu trúc package:

~~~text
support/notification/slack/
  config/
    SlackBoltConfiguration.java
    SlackTransportConfiguration.java
  routes/
    SlackEventRoutes.java
    SlackActionRoutes.java
    SlackCommandRoutes.java
  application/
    IncidentEventService.java
    IncidentAssignmentService.java
    InteractionQueue.java
  delivery/
    SlackPrivateFeedbackSender.java
    SlackChannelNotifier.java
    SlackOutboxWorker.java
~~~

Lợi ích của cách tách:

- Có thể test handler routing mà không cần database thật.
- Có thể test nghiệp vụ mà không cần Bolt hoặc Slack.
- Có thể thay HTTP bằng Socket Mode mà không viết lại application service.
- Có thể thay cách gửi ephemeral mà không thay logic phân công incident.
- Có thể áp dụng Outbox, idempotency và retry ở một lớp delivery nhất quán.

Với nhiều workspace, một resolver xác định installation từ request context trước khi tạo Slack client. Không lưu MethodsClient gắn với một token global rồi dùng cho mọi handler nếu app được cài ở nhiều workspace.

## 12. Lỗi thường gặp khi định tuyến và ack

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Handler làm truy vấn/gọi mạng lâu trước ack | Slack timeout và có thể retry event | Enqueue nhanh, trả ack rồi xử lý nền |
| Đăng ký route quá rộng cho message event | Xử lý bot message hoặc message không liên quan | Lọc subtype, channel và điều kiện nghiệp vụ |
| Dùng value làm actor identity | Có thể xử lý dưới danh tính giả mạo | Lấy user từ payload đã xác minh, kiểm tra quyền ở backend |
| Không deduplicate event retry | Side effect hoặc thông báo bị lặp | Dùng event ID và unique constraint |
| Action double click không có idempotency | Hai người hoặc một người cùng nhận incident nhiều lần | Bảo vệ bằng transaction/ràng buộc trạng thái |
| Ack thành công trước khi enqueue bền vững | Interaction có thể mất khi process restart | Enqueue durable hoặc lưu outbox trước ack |
| Gọi Web API đồng bộ trong handler | Handler chậm và vượt SLA | Worker gửi follow-up sau ack |
| Dùng nhầm token giữa workspaces | missing_scope, invalid_auth hoặc gửi sai tenant | Resolve installation đúng theo team context |
| Dùng đồng thời HTTP và Socket Mode không dedupe | Một event có thể chạy hai lần | Chỉ dùng một transport hoặc dùng khóa chung |
| Ghi payload/credential đầy đủ vào log | Lộ response URL, token hoặc dữ liệu riêng tư | Log correlation ID và error code đã làm sạch |

Khi handler trả lỗi, phân biệt lỗi xác minh request, lỗi queue, lỗi nghiệp vụ và lỗi gửi Slack. Không retry tất cả như một nhóm. Event đã được xử lý nhưng response ack bị mất cần deduplicate; Web API 429 cần tôn trọng Retry-After; lỗi invalid_blocks cần sửa payload.

## 13. Kiểm thử Bolt routing và acknowledgment

Nên kiểm thử ở nhiều lớp:

### Unit test cho handler và service

- Event app_mention được chuyển tới đúng event service.
- Message subtype không được xử lý nếu không nằm trong phạm vi.
- Button ack_incident tạo command với đúng actor, workspace, channel và incident ID.
- Action ID không được nhận diện thì không chạy nghiệp vụ ngoài ý muốn.
- User không đủ quyền không làm thay đổi incident.
- Hai action đồng thời không phân công incident hai lần.

### Kiểm thử acknowledgement

- Handler trả response ack ngay sau khi enqueue thành công.
- Tác vụ chậm không làm handler chờ Slack Web API.
- Queue không nhận job thì ứng dụng không giả vờ đã nhận xử lý bền vững.
- Với command, response ack phù hợp với loại request và không tiết lộ thông tin không cần thiết.
- Với modal submission, validation error được trả qua response phù hợp thay vì đóng view sai cách.

### Kiểm thử transport

- HTTP mode xác minh signing secret và từ chối request giả mạo.
- Raw request body được dùng đúng trong signature verification.
- Socket Mode kết nối bằng app token đúng và reconnect khi mất kết nối.
- Không xử lý cùng một event hai lần khi retry hoặc khi có nhiều instance.
- Web API client dùng đúng installation.

### Kiểm thử tích hợp Slack

Dùng workspace thử nghiệm để gửi một event và một action thật. Xác nhận Bolt route được gọi, acknowledgement được Slack chấp nhận và worker gửi phản hồi đúng user/channel. Không dùng channel production để thử button có thể thay đổi phân công thật.

## 14. Checklist triển khai

- Tạo Bolt App với signing secret và token/installation phù hợp.
- Chọn HTTP adapter hoặc Socket Mode và cấu hình transport tương ứng.
- Subscribe đúng event và cấp scopes tối thiểu.
- Đăng ký handler theo event class, action ID, command hoặc callback ID.
- Lấy actor/workspace/channel từ payload đã xác minh.
- Xác thực quyền nghiệp vụ trước khi thay đổi dữ liệu.
- Trả acknowledgement nhanh; không chờ tác vụ dài hoặc Slack Web API.
- Lưu command/event bền vững trước ack nếu không được phép mất interaction.
- Deduplicate event bằng event_id; bảo vệ action bằng idempotency nghiệp vụ.
- Gửi ephemeral cho phản hồi riêng; dùng channel/thread cho thông tin chung.
- Resolve token theo đúng installation/workspace.
- Log correlation ID và error code; không log secret hoặc response URL.
- Kiểm thử routing, ack, retry, double click, reconnect và nhiều workspace.

Bolt for Java giúp tập trung cách tiếp nhận và định tuyến request Slack trong một App, với handler riêng cho event, action, command và view. Hãy giữ handler ngắn, xác minh actor và workspace, lưu công việc cần xử lý bền vững trước acknowledgement khi cần, rồi để application service và worker thực hiện nghiệp vụ hoặc gửi follow-up. Cùng một bộ route có thể chạy qua HTTP mode hoặc Socket Mode; transport thay đổi nhưng quy tắc ack nhanh, deduplication, phân quyền và delivery vẫn phải được giữ nhất quán.
