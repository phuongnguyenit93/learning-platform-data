# Port/adapter cho Slack và các kênh thông báo khác

Khi một ứng dụng Java/Spring gửi thông báo qua Slack, email hoặc một dịch vụ webhook khác, logic nghiệp vụ không nên phụ thuộc trực tiếp vào Slack Java SDK hay một HTTP client cụ thể. Kiến trúc port/adapter đặt một hợp đồng ổn định ở ranh giới ứng dụng: nghiệp vụ yêu cầu gửi thông báo qua một port, còn adapter chuyển yêu cầu đó thành lời gọi tới Slack hoặc nhà cung cấp khác.

Trong module SUPPORT_NOTIFICATION_SLACK, cách tổ chức này giúp thay đổi cách gửi Slack, bổ sung email hoặc webhook khác mà không phải viết lại logic phát sinh cảnh báo. Nó cũng giúp kiểm thử nghiệp vụ không cần kết nối Slack thật. Bài này trình bày cách thiết kế port, adapter, định tuyến, dependency injection, xử lý lỗi và các tính năng riêng của từng kênh trong ứng dụng Java/Spring.

## 1. Vì sao cần tách port và adapter?

Nếu service nghiệp vụ gọi thẳng Slack SDK, nó sẽ phải biết channel ID, token, cấu trúc Block Kit, mã lỗi Slack và cách retry. Khi cần gửi cùng một sự kiện qua email hoặc một kênh khác, service đó dễ biến thành một tập hợp nhánh điều kiện theo nhà cung cấp.

Ví dụ phụ thuộc trực tiếp:

~~~java
@Service
public class IncidentService {
    private final MethodsClient slackMethods;

    public IncidentService(MethodsClient slackMethods) {
        this.slackMethods = slackMethods;
    }

    public void reportIncident(Incident incident) throws IOException, SlackApiException {
        slackMethods.chatPostMessage(request -> request
                .channel("C0123456789")
                .text("Incident " + incident.id() + " needs attention"));
    }
}
~~~

Service nghiệp vụ đang tự quyết định cách gửi và đích Slack. Nếu chuyển channel, thêm email hoặc thay Slack Web API bằng Incoming Webhook, cần sửa trực tiếp class này. Unit test cũng phải mock kiểu của Slack SDK hoặc phụ thuộc vào chi tiết tích hợp.

Với port/adapter, service chỉ gọi một hợp đồng do ứng dụng sở hữu:

~~~mermaid
flowchart LR
    B[Business service] --> P[Notification port]
    P --> R[Notification router]
    R --> S[Slack Web API adapter]
    R --> W[Slack Incoming Webhook adapter]
    R --> E[Email adapter]
    R --> H[Other webhook adapter]
    S --> SL[Slack Web API]
    W --> SW[Slack Incoming Webhook]
    E --> SMTP[Mail provider]
    H --> EXT[External service]
~~~

- **Port** là giao diện mô tả điều ứng dụng cần, ví dụ gửi một thông báo.
- **Adapter** triển khai port bằng công nghệ cụ thể như Slack SDK, HTTP, SMTP hoặc SDK email.
- **Domain/application service** quyết định khi nào cần thông báo và nội dung nghiệp vụ cần truyền đạt.
- **Router** chọn adapter theo chính sách định tuyến và destination đã cấu hình.

Hướng phụ thuộc nên đi từ adapter vào hợp đồng của ứng dụng. Domain không cần import package com.slack.api, Spring WebClient hay thư viện SMTP.

## 2. Xác định hợp đồng thông báo trung lập với nhà cung cấp

Trước tiên, mô hình hóa ý định nghiệp vụ thay vì mô hình hóa request Slack. Ví dụ, một thông báo có thể chứa mã sự kiện, đích logic, tiêu đề, nội dung và mức độ ưu tiên.

~~~java
public enum NotificationSeverity {
    INFO,
    WARNING,
    CRITICAL
}

public enum DeliveryTransport {
    SLACK_WEB_API,
    SLACK_INCOMING_WEBHOOK,
    EMAIL,
    GENERIC_WEBHOOK
}

public record NotificationCommand(
        String eventId,
        String destinationKey,
        String subject,
        String body,
        NotificationSeverity severity,
        Map<String, String> attributes) {

    public NotificationCommand {
        if (eventId == null || eventId.isBlank()) {
            throw new IllegalArgumentException("eventId is required");
        }
        if (destinationKey == null || destinationKey.isBlank()) {
            throw new IllegalArgumentException("destinationKey is required");
        }
        if (body == null || body.isBlank()) {
            throw new IllegalArgumentException("body is required");
        }
        attributes = attributes == null ? Map.of() : Map.copyOf(attributes);
    }
}
~~~

destinationKey là tên đích logic do ứng dụng quản lý, ví dụ OPS_ALERTS, RELEASES hoặc SUPPORT_TEAM. Nó không phải channel ID, email address hay webhook URL. Adapter sẽ ánh xạ khóa này sang cấu hình tương ứng.

Định nghĩa port:

~~~java
public interface NotificationPort {
    DeliveryTransport transport();

    DeliveryReceipt send(NotificationCommand command, NotificationRoute route);
}
~~~

Kết quả gửi nên diễn tả điều adapter biết được. Ví dụ:

~~~java
public record DeliveryReceipt(
        DeliveryTransport transport,
        String eventId,
        String externalMessageId,
        Instant acceptedAt) {
}
~~~

Với Slack Web API, externalMessageId có thể lưu cặp channel và ts theo một định dạng nội bộ đã quy ước. Với email, nó có thể là provider message ID; với webhook khác, có thể là request/correlation ID nếu nhà cung cấp trả về. Trường này có thể rỗng khi nhà cung cấp không cung cấp định danh. acceptedAt là thời điểm provider chấp nhận request, không có nghĩa người nhận đã đọc thông báo.

Đừng đưa ChatPostMessageRequest, Block, MethodsClient, MimeMessage hoặc WebClient vào NotificationCommand. Những kiểu đó thuộc adapter. Nếu nghiệp vụ cần nội dung phong phú, định nghĩa một mô hình nội dung trung lập, hoặc tạo một port riêng cho capability cụ thể.

## 3. Phân biệt transport, destination và provider

Ba khái niệm này cần được tách riêng:

| Khái niệm | Ví dụ | Ý nghĩa |
|---|---|---|
| Transport | SLACK_WEB_API | Cách kỹ thuật được dùng để gửi |
| Destination key | OPS_ALERTS | Đích logic do ứng dụng quản lý |
| Provider destination | Slack channel ID C... hoặc email nhận | Địa chỉ thực tế adapter tra từ cấu hình |

Một workspace có thể có nhiều destination key cùng dùng Slack Web API. Một destination khác có thể dùng Incoming Webhook vì chỉ cần gửi vào channel cố định. Không nên hardcode channel ID hoặc webhook URL vào service nghiệp vụ.

Có thể mô hình hóa route như sau:

~~~java
public record NotificationRoute(
        DeliveryTransport transport,
        String destinationKey,
        String workspaceKey) {
}
~~~

NotificationRouteResolver chịu trách nhiệm chọn route dựa trên loại sự kiện, workspace/tenant, môi trường và chính sách nội bộ. Ví dụ, cảnh báo production đi tới OPS_ALERTS, còn thông báo deploy thành công đi tới RELEASES. Quy tắc định tuyến nằm trong một nơi có thể kiểm tra và thay đổi có kiểm soát.

Không cho client bên ngoài truyền thẳng transport, channel ID, email tùy ý hoặc webhook URL để quyết định đích gửi. API nghiệp vụ nên nhận loại sự kiện hoặc khóa đích được allow-list; backend xác định route và kiểm tra quyền.

## 4. Đăng ký adapter bằng Spring dependency injection

Một cách đơn giản là mỗi adapter cung cấp transport mà nó hỗ trợ. Registry xây dựng map khi ứng dụng khởi động và phát hiện cấu hình trùng.

~~~java
@Component
public class NotificationPortRegistry {
    private final Map<DeliveryTransport, NotificationPort> ports;

    public NotificationPortRegistry(List<NotificationPort> portList) {
        EnumMap<DeliveryTransport, NotificationPort> registry =
                new EnumMap<>(DeliveryTransport.class);

        for (NotificationPort port : portList) {
            NotificationPort previous = registry.put(port.transport(), port);
            if (previous != null) {
                throw new IllegalStateException(
                        "Duplicate notification port for " + port.transport());
            }
        }

        this.ports = Collections.unmodifiableMap(registry);
    }

    public NotificationPort get(DeliveryTransport transport) {
        NotificationPort port = ports.get(transport);
        if (port == null) {
            throw new IllegalArgumentException(
                    "No notification adapter configured for " + transport);
        }
        return port;
    }
}
~~~

Spring tự inject các bean triển khai NotificationPort. Registry không cần biết class cụ thể nào là Slack hay email; nó chỉ biết hợp đồng và transport.

Service điều phối có thể dùng resolver và registry:

~~~java
@Service
public class NotificationDispatchService {
    private final NotificationRouteResolver routeResolver;
    private final NotificationPortRegistry registry;

    public NotificationDispatchService(
            NotificationRouteResolver routeResolver,
            NotificationPortRegistry registry) {
        this.routeResolver = routeResolver;
        this.registry = registry;
    }

    public DeliveryReceipt dispatch(NotificationCommand command) {
        NotificationRoute route = routeResolver.resolve(command);
        NotificationPort port = registry.get(route.transport());
        return port.send(command, route);
    }
}
~~~

Command mang destinationKey logic mà use case yêu cầu; resolver xác thực khóa này và trả route đã chọn. Adapter dùng route.destinationKey() cùng workspaceKey để tra đích provider đã được cấu hình. Nếu cần truyền thêm channel ID hoặc secret reference, hãy dùng một ResolvedDestination nội bộ chỉ được tạo sau bước xác thực ở backend.

Nếu cần nhiều adapter cùng transport, chẳng hạn hai Slack Web API client cho hai installation hoặc nhiều nhà cung cấp email, registry nên được khóa theo provider/installation hoặc tên adapter đã cấu hình, không chỉ theo enum transport. Không âm thầm ghi đè bean trước bằng bean sau vì điều đó khiến kết quả phụ thuộc thứ tự khởi tạo.

## 5. Slack Web API adapter

Slack Web API phù hợp khi ứng dụng cần chọn channel động, gửi Block Kit, tạo message trong thread, lưu channel và ts, hoặc thực hiện thao tác tiếp theo trên message.

Adapter nhận port command, tra destination key sang installation và channel ID, lấy bot token từ installation store/secret provider, sau đó gọi Slack SDK.

~~~java
@Component
public class SlackWebApiNotificationAdapter implements NotificationPort {
    private final SlackInstallationProvider installations;
    private final SlackDestinationRegistry destinations;

    public SlackWebApiNotificationAdapter(
            SlackInstallationProvider installations,
            SlackDestinationRegistry destinations) {
        this.installations = installations;
        this.destinations = destinations;
    }

    @Override
    public DeliveryTransport transport() {
        return DeliveryTransport.SLACK_WEB_API;
    }

    @Override
    public DeliveryReceipt send(
            NotificationCommand command,
            NotificationRoute route) {
        SlackDestination destination =
                destinations.resolve(route.destinationKey(), route.workspaceKey());

        MethodsClient methods = installations.methodsClient(
                route.workspaceKey());

        try {
            ChatPostMessageResponse response = methods.chatPostMessage(request -> request
                    .channel(destination.channelId())
                    .text(formatText(command)));

            if (!response.isOk()) {
                throw SlackDeliveryExceptionMapper.fromSlackError(
                        response.getError());
            }

            String channel = response.getChannel();
            String ts = response.getTs();

            if (channel == null || channel.isBlank()
                    || ts == null || ts.isBlank()) {
                throw new UnknownDeliveryOutcomeException(
                        "Slack accepted request but returned no usable message reference");
            }

            return new DeliveryReceipt(
                    transport(),
                    command.eventId(),
                    channel + ":" + ts,
                    Instant.now());
        } catch (IOException | SlackApiException exception) {
            throw SlackDeliveryExceptionMapper.fromException(exception);
        }
    }

    private String formatText(NotificationCommand command) {
        return "[" + command.severity() + "] " + command.body();
    }
}
~~~

SlackInstallationProvider, SlackDestinationRegistry, SlackDestination và exception mapper là thành phần nội bộ minh họa. Trong triển khai thật, cần chọn installation theo workspace của sự kiện và xác minh channel thuộc đúng workspace. Không để destinationKey ánh xạ sang channel của tenant khác.

Adapter phải kiểm tra cả response nghiệp vụ của Slack SDK. HTTP 200 không đồng nghĩa ok=true. Nếu response thành công, lấy channel và ts từ Slack để lưu receipt. Giữ ts dưới dạng chuỗi để không mất độ chính xác.

formatText chỉ là ví dụ formatter tối giản. Nếu cần Block Kit, adapter có thể gọi một SlackMessageFormatter riêng để tạo blocks. Nội dung động phải được escape đúng ngữ cảnh mrkdwn; các mention diện rộng chỉ được thêm theo policy được kiểm soát.

## 6. Slack Incoming Webhook adapter

Incoming Webhook phù hợp với luồng gửi một chiều tới channel đã liên kết. Nó không cần bot token cho từng lời gọi, nhưng URL webhook là credential bí mật và thường gắn với một channel cố định. Adapter có thể dùng Spring WebClient và cấu hình URL theo destination key.

~~~java
@Component
public class SlackIncomingWebhookAdapter implements NotificationPort {
    private final WebClient webClient;
    private final SlackWebhookRegistry webhooks;

    public SlackIncomingWebhookAdapter(
            WebClient.Builder builder,
            SlackWebhookRegistry webhooks) {
        this.webClient = builder.build();
        this.webhooks = webhooks;
    }

    @Override
    public DeliveryTransport transport() {
        return DeliveryTransport.SLACK_INCOMING_WEBHOOK;
    }

    @Override
    public DeliveryReceipt send(
            NotificationCommand command,
            NotificationRoute route) {
        URI webhookUri = webhooks.resolve(route.destinationKey());

        Map<String, Object> payload = Map.of(
                "text", "[" + command.severity() + "] " + command.body());

        String responseBody;
        try {
            responseBody = webClient.post()
                    .uri(webhookUri)
                    .contentType(MediaType.APPLICATION_JSON)
                    .bodyValue(payload)
                    .retrieve()
                    .bodyToMono(String.class)
                    .block(Duration.ofSeconds(5));
        } catch (WebClientRequestException exception) {
            throw new RetryableDeliveryException(
                    "Could not reach Slack Incoming Webhook", exception);
        } catch (WebClientResponseException exception) {
            throw SlackWebhookExceptionMapper.fromHttpError(exception);
        }

        if (!"ok".equals(responseBody == null ? "" : responseBody.trim())) {
            throw SlackWebhookExceptionMapper.fromBody(responseBody);
        }

        return new DeliveryReceipt(
                transport(),
                command.eventId(),
                null,
                Instant.now());
    }
}
~~~

Đây là ví dụ đồng bộ để minh họa ranh giới adapter. Trong ứng dụng reactive, hãy compose Mono thay vì gọi block. Cần cấu hình timeout kết nối/response, xử lý HTTP status và phân loại lỗi theo response thực tế. Không ghi webhookUri vào log hoặc exception.

Incoming Webhook thường chỉ trả về xác nhận văn bản ok, không cung cấp cặp channel/ts như chat.postMessage. Vì vậy receipt có thể không có externalMessageId. Nếu nghiệp vụ cần quản lý thread, cập nhật message hoặc lấy permalink, dùng Slack Web API hoặc bổ sung một quy trình khác có đủ dữ liệu.

## 7. Adapter cho email và webhook khác

Port chung cho phép thêm adapter mà không thay đổi service phát sinh sự kiện. Ví dụ email adapter nhận cùng NotificationCommand nhưng chuyển tiêu đề/nội dung sang email:

~~~java
@Component
public class EmailNotificationAdapter implements NotificationPort {
    private final MailSender mailSender;
    private final EmailDestinationRegistry destinations;

    public EmailNotificationAdapter(
            MailSender mailSender,
            EmailDestinationRegistry destinations) {
        this.mailSender = mailSender;
        this.destinations = destinations;
    }

    @Override
    public DeliveryTransport transport() {
        return DeliveryTransport.EMAIL;
    }

    @Override
    public DeliveryReceipt send(
            NotificationCommand command,
            NotificationRoute route) {
        EmailDestination destination =
                destinations.resolve(route.destinationKey());

        SimpleMailMessage message = new SimpleMailMessage();
        message.setTo(destination.address());
        message.setSubject(command.subject());
        message.setText(command.body());

        mailSender.send(message);

        return new DeliveryReceipt(
                transport(),
                command.eventId(),
                null,
                Instant.now());
    }
}
~~~

Ví dụ giả định ứng dụng đã cấu hình Spring Mail và MailSender. Email adapter không cần biết Slack channel, Block Kit hay Slack token.

Một generic webhook adapter có thể serialize event theo schema của hệ thống nhận. Adapter đó cần allow-list hostname, HTTPS, xác thực và timeout riêng. Không xây một adapter nhận URL bất kỳ từ NotificationCommand, vì điều đó có thể biến dịch vụ thông báo thành proxy gửi request tới địa chỉ không đáng tin.

Không phải mọi adapter đều cần hỗ trợ cùng tính năng. Email có subject và recipient; Slack có channel và thread; webhook khác có thể có event schema riêng. Port chung chỉ nên chứa phần giao nhau thực sự cần thiết.

## 8. Tách capability riêng thay vì ép mọi kênh hỗ trợ mọi tính năng

Slack có các khả năng như reply trong thread, cập nhật message, upload file và Block Kit. Email hoặc một webhook khác có thể không có khái niệm tương đương. Nếu thêm tất cả phương thức vào NotificationPort, các adapter sẽ phải ném UnsupportedOperationException hoặc triển khai giả.

Giữ port gửi thông báo tối thiểu, rồi tạo port riêng cho capability cụ thể. Ví dụ:

~~~java
public interface SlackThreadPort {
    DeliveryReceipt reply(
            SlackMessageReference parent,
            NotificationCommand command);
}

public record SlackMessageReference(
        String workspaceId,
        String channelId,
        String threadRootTs) {
}
~~~

SlackThreadPort thuộc boundary của tích hợp Slack hoặc application service cần thread. Adapter Slack triển khai nó bằng chat.postMessage với thread_ts. Email adapter không phải implement interface này.

Tương tự, có thể tạo SlackFilePort cho upload file hoặc SlackMessageManagementPort cho update/delete message. Chỉ thêm capability khi có use case thực tế. Không biến port chung thành bản sao toàn bộ Slack API.

Một nguyên tắc hữu ích là: nghiệp vụ cần một capability thì phụ thuộc vào port mô tả capability đó; adapter nào không hỗ trợ capability sẽ không được đăng ký cho use case ấy.

## 9. Định tuyến theo sự kiện, môi trường và workspace

Router quyết định adapter và destination dựa trên chính sách. Ví dụ:

| Sự kiện | Môi trường | Transport | Destination key |
|---|---|---|---|
| Incident nghiêm trọng | Production | Slack Web API | OPS_ALERTS |
| Deploy thành công | Production | Slack Incoming Webhook | RELEASES |
| Ticket hỗ trợ mới | Production | Email | SUPPORT_TEAM |
| Báo cáo định kỳ | Staging | Slack Web API | TEST_NOTIFICATIONS |

Một resolver có thể đọc cấu hình route từ database hoặc configuration store. Với hệ thống đa workspace, route phải chứa hoặc suy ra installation/workspace rõ ràng. Không dùng một channel ID hoặc token mặc định cho mọi tenant.

Cũng cần xác định chính sách fallback. Ví dụ, nếu Slack adapter lỗi tạm thời, có thể retry Slack; nếu lỗi cấu hình vĩnh viễn, có thể gửi email cảnh báo cho nhóm vận hành theo policy. Tuy nhiên, timeout sau chat.postMessage tạo kết quả chưa xác định: Slack có thể đã đăng message. Tự động gửi email fallback ngay có thể khiến người nhận nhận hai thông báo. Chỉ failover khi có quy tắc rõ ràng cho trạng thái UNKNOWN, hoặc khi event có cơ chế dedup/đối soát phù hợp.

Không để router tự động chọn adapter dựa trên việc bean nào khởi tạo trước hoặc adapter nào trả lỗi đầu tiên. Quy tắc route phải xác định, có thể quan sát và kiểm thử.

## 10. Chuẩn hóa lỗi giữa các adapter

Mỗi nhà cung cấp có mã lỗi riêng. Adapter nên chuyển lỗi kỹ thuật thành các nhóm mà application service hiểu được, đồng thời giữ lại provider code đã làm sạch để chẩn đoán.

Ví dụ các nhóm lỗi nội bộ:

~~~java
public class RetryableDeliveryException extends RuntimeException {
    public RetryableDeliveryException(String message) {
        super(message);
    }

    public RetryableDeliveryException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class PermanentDeliveryException extends RuntimeException {
    public PermanentDeliveryException(String message) {
        super(message);
    }
}

public class UnknownDeliveryOutcomeException extends RuntimeException {
    public UnknownDeliveryOutcomeException(String message) {
        super(message);
    }
}

public class RateLimitedDeliveryException extends RetryableDeliveryException {
    private final Instant retryAt;

    public RateLimitedDeliveryException(String message, Instant retryAt) {
        super(message);
        this.retryAt = retryAt;
    }

    public Instant retryAt() {
        return retryAt;
    }
}
~~~

Bản đồ lỗi tham khảo:

| Nhóm lỗi | Ví dụ | Xử lý |
|---|---|---|
| Retryable | Timeout kết nối, HTTP 5xx | Retry giới hạn với backoff và jitter |
| Rate limited | HTTP 429, Slack ratelimited | Tôn trọng Retry-After hoặc thời điểm retry do provider trả |
| Permanent | Payload không hợp lệ, thiếu scope, destination sai | Đánh dấu lỗi và yêu cầu sửa cấu hình/dữ liệu |
| Reauthorization | Token bị revoke hoặc installation bị gỡ | Chuyển installation sang trạng thái cần ủy quyền lại |
| Unknown outcome | Timeout sau khi POST có thể đã được xử lý | Đối soát trước khi retry hoặc failover |

Không chuyển mọi lỗi thành RetryableDeliveryException. Retry vô hạn một token bị revoke hoặc payload sai sẽ làm queue tắc và tạo tải không cần thiết. Ngược lại, lỗi mạng tạm thời không nên bị đánh dấu permanent ngay.

Lỗi missing_scope và channel access cần được phân biệt. Token có thể hợp lệ nhưng thiếu quyền hoặc bot chưa có mặt trong channel. Adapter nên giữ provider error code trong metadata đã làm sạch để đội vận hành biết phải sửa scope hay membership.

## 11. Đặt retry và Outbox ở tầng điều phối

Adapter chịu trách nhiệm gọi provider và chuyển đổi response. Chính sách retry, lịch gửi lại và lưu trạng thái thường thuộc application service hoặc worker, nơi có thể phối hợp với queue/database.

Với thông báo quan trọng, ghi sự kiện outbox trong cùng transaction với nghiệp vụ:

~~~mermaid
sequenceDiagram
    participant Biz as Business service
    participant DB as Database
    participant Worker as Notification worker
    participant Router as Router
    participant Adapter as Provider adapter
    participant Provider as Slack / Email
    Biz->>DB: Commit business change + outbox
    Worker->>DB: Claim pending notification
    Worker->>Router: Resolve transport and destination
    Router->>Adapter: Send normalized command
    Adapter->>Provider: Provider API request
    Provider-->>Adapter: Response
    Adapter-->>Worker: Delivery receipt or normalized error
    Worker->>DB: Persist status and receipt
~~~

Worker có thể quản lý các trạng thái PENDING, SENDING, SENT, RETRY, FAILED và UNKNOWN. Các trạng thái này là mô hình nội bộ, không phải trạng thái provider.

Không giữ transaction database mở trong lúc chờ HTTP call. Claim công việc trong transaction ngắn, gọi adapter ngoài transaction, rồi lưu kết quả trong transaction khác. Nếu worker chết sau khi Slack nhận message nhưng trước khi receipt được lưu, kết quả là chưa xác định; không thể bảo đảm exactly-once chỉ bằng outbox. Cần idempotency key nội bộ, đối soát và chính sách xử lý message có khả năng trùng.

Đặt retry ở một nơi thống nhất để các adapter không tự retry lồng nhau. Nếu SDK, WebClient và worker cùng retry độc lập, số lần gọi thực tế có thể tăng theo cấp số nhân. Adapter nên trả lỗi đã phân loại; worker quyết định thời điểm và số lần thử.

## 12. Cấu hình và bảo mật adapter

Mỗi adapter cần cấu hình riêng, nhưng secret không thuộc domain model.

| Cấu hình | Nơi quản lý phù hợp | Lưu ý |
|---|---|---|
| Slack bot token / refresh token | Secret manager hoặc installation store mã hóa | Gắn với workspace/installation cụ thể |
| Incoming Webhook URL | Secret manager | Không commit vào Git, không ghi log |
| Slack Signing Secret | Secret manager | Dùng xác minh callback đi vào, không dùng làm bot token |
| Email credentials | Secret manager hoặc mail provider configuration | Không đưa password vào NotificationCommand |
| Generic webhook credential | Secret manager | Gắn với endpoint đã allow-list |

Dùng ConfigurationProperties hoặc constructor injection để cấu hình adapter. Có thể bật/tắt adapter theo môi trường, nhưng startup nên phát hiện thiếu cấu hình bắt buộc thay vì chờ tới lúc có cảnh báo mới thất bại.

Destination registry nên ánh xạ khóa logic sang ID hoặc secret reference đã được kiểm soát. Không trả URL webhook hoặc token từ registry ra controller, DTO hoặc log. Không cho phép người dùng cuối chọn một hostname tùy ý để adapter gửi request.

Khi đổi provider hoặc xoay vòng secret, adapter có thể được cấu hình lại mà không thay đổi domain. Tuy nhiên, cần kiểm tra installation, scopes, channel membership và secret version trước khi chuyển route production.

## 13. Kiểm thử port và adapter độc lập

Tách port khỏi adapter giúp tạo các lớp kiểm thử khác nhau.

### Unit test cho nghiệp vụ

Dùng fake hoặc mock NotificationPort để xác nhận nghiệp vụ phát ra đúng ý định:

~~~java
@Test
void incidentServiceRequestsCriticalNotification() {
    RecordingNotificationPort port = new RecordingNotificationPort();
    IncidentNotificationService service =
            new IncidentNotificationService(port);

    service.notifyCriticalIncident("INC-4821");

    assertEquals(1, port.commands().size());
    assertEquals(
            NotificationSeverity.CRITICAL,
            port.commands().get(0).severity());
}
~~~

RecordingNotificationPort là fake test do ứng dụng định nghĩa. Test này không cần Slack token, workspace hoặc network. Nó kiểm tra nghiệp vụ chọn nội dung và mức độ cảnh báo.

### Unit test cho router

Kiểm tra các route:

- Incident production chọn Slack Web API và OPS_ALERTS.
- Deploy thông thường chọn route đã cấu hình cho release.
- Tenant/workspace không có mapping bị từ chối rõ ràng.
- Destination key không nằm trong allow-list không thể chọn URL hoặc channel tùy ý.
- Adapter thiếu cấu hình được phát hiện trước khi gửi.

### Adapter test

Slack Web API adapter cần kiểm tra request có channel ID đúng, text/blocks đúng và response ok được ánh xạ thành receipt với channel/ts. Các phản hồi missing_scope, token_revoked, ratelimited, 5xx và timeout cần được phân loại riêng.

Incoming Webhook adapter cần kiểm tra POST JSON, Content-Type, body text, response ok và xử lý HTTP lỗi. Email adapter cần kiểm tra recipient, subject và body. Dùng mock HTTP server hoặc mock provider client để không gửi message thật.

### Contract test chung

Có thể tạo một bộ contract test cho mọi NotificationPort:

- Không nhận command thiếu event ID hoặc body.
- Trả receipt gắn với đúng event ID khi provider chấp nhận.
- Không trả receipt thành công khi provider từ chối request.
- Chuyển lỗi theo nhóm retryable/permanent/rate limited.
- Không để secret xuất hiện trong exception hoặc log.
- Không thay đổi destination ngoài cấu hình đã xác thực.

Các adapter có khả năng khác nhau nên có test riêng cho capability port như thread hoặc file upload. Không ép email adapter phải giả lập Slack thread chỉ để vượt qua một contract không phù hợp.

## 14. Quan sát hoạt động xuyên nhiều kênh

Log và metric nên dùng cùng một correlation/event ID để theo dõi thông báo xuyên suốt từ nghiệp vụ đến adapter. Có thể ghi:

- event_id nội bộ.
- Loại sự kiện và mức độ severity.
- Transport đã chọn.
- Destination key nội bộ.
- Workspace/tenant theo chính sách log.
- Trạng thái SENT, RETRY, FAILED hoặc UNKNOWN.
- Provider error code đã làm sạch.
- Thời gian gửi và số lần thử.

Không ghi bot token, refresh token, webhook URL, Signing Secret, mật khẩu email hoặc payload chứa dữ liệu nhạy cảm. Tránh đưa channel ID, email hoặc tenant ID vào metric label có cardinality cao nếu hệ thống quan sát không được thiết kế cho việc đó.

Các metric hữu ích gồm số lần gửi theo transport, tỷ lệ thành công, độ trễ, số lỗi theo nhóm, số message đang chờ retry và số kết quả UNKNOWN. Theo dõi theo provider giúp biết lỗi chỉ xảy ra ở Slack hay ảnh hưởng tới toàn bộ hệ thống thông báo.

## 15. Những lỗi thiết kế thường gặp

| Cách làm | Hệ quả | Cách sửa |
|---|---|---|
| Domain service gọi thẳng Slack SDK | Nghiệp vụ phụ thuộc provider | Phụ thuộc vào NotificationPort |
| Port chứa ChatPostMessageRequest hoặc Block Kit model | Adapter khác không thể triển khai tự nhiên | Dùng command trung lập |
| Một interface bắt mọi adapter hỗ trợ thread, file, update | Adapter phải giả lập hoặc ném unsupported | Tách capability port |
| Destination là URL do client truyền vào | Có nguy cơ gửi tới endpoint không tin cậy và lộ secret | Dùng destination key allow-list |
| Router chọn adapter theo thứ tự bean | Hành vi khó đoán khi cấu hình thay đổi | Định tuyến tường minh bằng policy |
| Mỗi adapter tự retry không giới hạn | Retry storm và gửi trùng | Điều phối retry tập trung |
| Timeout được coi chắc chắn là thất bại | Có thể gửi trùng hoặc failover kép | Dùng trạng thái UNKNOWN và đối soát |
| Receipt tuyên bố người nhận đã đọc | Sai ngữ nghĩa của provider response | Chỉ ghi nhận provider đã chấp nhận request |

Không cần trừu tượng hóa mọi chi tiết ngay từ đầu. Nếu sản phẩm chỉ gửi Slack và không có kế hoạch hỗ trợ kênh khác, một Slack sender nhỏ có thể đủ. Port/adapter trở nên có ích khi ứng dụng có nhiều provider, nhiều cách gửi hoặc cần kiểm thử nghiệp vụ độc lập. Giữ abstraction nhỏ theo use case hiện tại và mở rộng khi có nhu cầu thật.

## 16. Checklist trước khi triển khai

- [ ] Domain/application service chỉ phụ thuộc port của ứng dụng, không import Slack SDK.
- [ ] NotificationCommand mô tả ý định nghiệp vụ và không chứa token, webhook URL hoặc provider request.
- [ ] Destination key là khóa logic được allow-list và ánh xạ ở backend.
- [ ] Mỗi adapter chuyển đổi command sang request của provider và chuẩn hóa kết quả/lỗi.
- [ ] Slack Web API adapter kiểm tra ok, lưu channel/ts khi có.
- [ ] Incoming Webhook adapter kiểm tra HTTP status và body xác nhận.
- [ ] Adapter email hoặc webhook khác chỉ triển khai capability phù hợp.
- [ ] Thread, file upload và thao tác message nằm ở capability port riêng khi cần.
- [ ] Router chọn transport/destination bằng policy rõ ràng.
- [ ] Retry, backoff, rate limit và trạng thái UNKNOWN được điều phối tập trung.
- [ ] Outbox/queue lưu công việc cần tồn tại qua restart.
- [ ] Secret được quản lý bên ngoài domain và không xuất hiện trong log.
- [ ] Unit test nghiệp vụ chạy với fake port; adapter có test riêng và contract test phù hợp.
- [ ] Đã kiểm thử failover để tránh gửi trùng khi kết quả provider chưa xác định.

Port/adapter tạo ranh giới ổn định giữa quyết định nghiệp vụ và cách thông báo được chuyển tới người nhận. Giữ port nhỏ, route rõ ràng, adapter chịu trách nhiệm chuyển đổi provider và capability riêng cho các tính năng đặc thù sẽ giúp ứng dụng Java/Spring mở rộng từ Slack sang email hoặc webhook khác mà vẫn kiểm soát được lỗi, quyền truy cập và hành vi gửi.
