# Thiết kế SlackNotificationService và kết quả gửi có cấu trúc

Trong ứng dụng Spring Boot, phần nghiệp vụ không nên phải hiểu chi tiết cách gọi Slack Web API, phân tích exception của SDK hoặc tự đoán một message đã được gửi hay chưa. Một `SlackNotificationService` tốt nhận một yêu cầu thông báo rõ ràng, chọn conversation từ cấu hình đã kiểm soát, gọi Slack và trả về một kết quả có cấu trúc để tầng gọi quyết định bước tiếp theo.

Bài học này thuộc chương **Tích hợp Spring Boot** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Trọng tâm ở đây là thiết kế ranh giới service, hợp đồng đầu vào và kết quả giao nhận để ứng dụng có thể lưu trạng thái, retry đúng trường hợp và quan sát lỗi mà không phụ thuộc vào chi tiết nội bộ của Slack SDK.

Sau bài học, bạn có thể:

- Tách yêu cầu thông báo nghiệp vụ khỏi Slack Web API.
- Thiết kế `SlackNotificationService` có trách nhiệm rõ ràng và dễ kiểm thử.
- Trả về `DeliveryResult` với trạng thái, mã sự kiện, conversation ID và message timestamp.
- Phân biệt Slack từ chối request, lỗi cấu hình, rate limit và kết quả chưa xác định.
- Để tầng điều phối quyết định retry, dead-letter hoặc đối soát dựa trên kết quả có cấu trúc.
- Tích hợp service vào Spring Boot bằng configuration properties và dependency injection.

## 1. Vì sao cần một service chuyên trách?

Nếu controller, listener hoặc business service trực tiếp gọi `MethodsClient.chatPostMessage`, nhiều nơi trong ứng dụng sẽ phải tự xử lý cùng một nhóm vấn đề: lấy channel ID, tạo request, kiểm tra `ok`, đọc `ts`, phân loại lỗi và ghi log. Khi cách gửi thay đổi, ví dụ thêm thread hoặc chuyển một số tuyến sang DM, các đoạn gọi rải rác dễ lệch nhau.

`SlackNotificationService` tạo một ranh giới thống nhất. Tầng nghiệp vụ mô tả sự kiện cần thông báo; service chịu trách nhiệm chuyển yêu cầu thành Slack message và trả kết quả. Một tầng điều phối cao hơn có thể lưu kết quả vào outbox, lên lịch retry hoặc phát cảnh báo vận hành.

Một phân chia trách nhiệm thực tế:

| Thành phần | Trách nhiệm |
|---|---|
| Business service / event listener | Xác định sự kiện, mức độ, người hoặc nhóm cần nhận |
| `NotificationCommand` | Mang dữ liệu tối thiểu cần để gửi thông báo |
| `SlackDestinationResolver` | Ánh xạ loại thông báo sang conversation ID được cấu hình |
| `SlackNotificationService` | Tạo request, gọi Slack, phân loại response và trả kết quả |
| `DeliveryResult` | Thể hiện kết quả gửi bằng dữ liệu ổn định, không chứa secret |
| Outbox / delivery coordinator | Lưu trạng thái, chống xử lý trùng, retry hoặc đối soát |
| Slack Java SDK | Thực hiện HTTP request và chuyển đổi response của Slack |

Service không nên tự quyết định nghiệp vụ như ai được phép xem dữ liệu khách hàng hoặc có nên escalation cho người trực hay không. Những quyết định đó thuộc policy và business layer. Service nhận một đích đã được resolver xác định, rồi thực hiện việc gửi trong giới hạn quyền của bot.

## 2. Thiết kế hợp đồng đầu vào

Không truyền một chuỗi message tùy ý cùng channel ID do request bên ngoài cung cấp. Hãy tạo command mô tả sự kiện và loại thông báo; resolver dùng loại thông báo để lấy conversation ID từ cấu hình được quản lý.

Ví dụ enum và command:

```java
public enum NotificationKind {
    SUPPORT_ALERT("support-alert"),
    SECURITY_INCIDENT("security-incident"),
    DEPLOYMENT_UPDATE("deployment-update");

    private final String routeKey;

    NotificationKind(String routeKey) {
        this.routeKey = routeKey;
    }

    public String routeKey() {
        return routeKey;
    }
}
```

```java
public record NotificationCommand(
        String eventId,
        NotificationKind kind,
        String text,
        String parentTs) {
}
```

Các trường có ý nghĩa:

- `eventId`: mã sự kiện duy nhất trong hệ thống nghiệp vụ, dùng để đối soát và chống xử lý trùng.
- `kind`: loại thông báo để resolver chọn tuyến gửi.
- `text`: nội dung dự phòng hoặc nội dung chính của message. Nếu dùng Block Kit, vẫn cung cấp text có ý nghĩa cho notification preview và client không hiển thị đầy đủ blocks.
- `parentTs`: timestamp của message gốc nếu đây là cập nhật cần gửi vào thread; để `null` hoặc chuỗi rỗng nếu là message mới.

Không đưa bot token, Incoming Webhook URL hoặc upload URL vào command. Không nhận `channelId` trực tiếp từ payload công khai rồi chuyển nguyên vào Slack. Nếu nghiệp vụ cần gửi tới DM, hãy xác minh người nhận bằng dữ liệu phân công, mở DM qua `conversations.open`, rồi truyền conversation ID hợp lệ cho lớp gửi.

Command nên được validate trước khi gọi Slack. `eventId`, `kind` và `text` phải có giá trị; `parentTs` chỉ được dùng khi ứng dụng đã lưu timestamp của message gốc trong đúng conversation. Một command thiếu dữ liệu là lỗi đầu vào cục bộ, không phải lỗi Slack và không nên retry.

## 3. Định tuyến conversation bằng cấu hình Spring Boot

Lưu conversation ID trong cấu hình môi trường. Dùng route key ổn định trong code, còn ID cụ thể được cung cấp qua biến môi trường hoặc cấu hình triển khai.

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
  destinations:
    support-alert: ${SLACK_CHANNEL_SUPPORT_ALERT}
    security-incident: ${SLACK_CHANNEL_SECURITY_INCIDENT}
    deployment-update: ${SLACK_CHANNEL_DEPLOYMENT_UPDATE}
```

Ví dụ properties cho Spring Boot 3 và Java 17:

```java
import java.util.Map;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "slack")
public record SlackProperties(
        String botToken,
        Map<String, String> destinations) {
}
```

Đăng ký properties và Slack client:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(SlackProperties.class)
public class SlackConfiguration {
    @Bean
    MethodsClient slackMethodsClient(SlackProperties properties) {
        if (properties.botToken() == null || properties.botToken().isBlank()) {
            throw new IllegalStateException("SLACK_BOT_TOKEN is required");
        }
        return Slack.getInstance().methods(properties.botToken());
    }
}
```

Resolver chỉ trả về ID đã được cấu hình:

```java
import org.springframework.stereotype.Component;

@Component
public class SlackDestinationResolver {
    private final SlackProperties properties;

    public SlackDestinationResolver(SlackProperties properties) {
        this.properties = properties;
    }

    public String channelFor(NotificationKind kind) {
        if (kind == null || properties.destinations() == null) {
            return null;
        }
        return properties.destinations().get(kind.routeKey());
    }
}
```

Trong môi trường production, hãy xác nhận bot đã được mời vào các channel cần gửi. Bot token cần scope `chat:write`; scope này không tự đưa bot vào channel riêng tư. Nếu một tuyến không có ID, service trả lỗi cấu hình để quản trị viên sửa. Không tự chuyển cảnh báo bảo mật sang channel công khai khi tuyến riêng tư bị thiếu hoặc bot mất quyền truy cập.

## 4. Thiết kế DeliveryResult có cấu trúc

Một kết quả gửi tốt phải cho tầng gọi biết điều gì đã xảy ra và hành động tiếp theo nên là gì. Chỉ trả `boolean` là không đủ: `false` có thể có nghĩa token sai, thiếu scope, rate limit, channel không tồn tại hoặc timeout sau khi Slack có thể đã đăng message.

Hãy dùng enum cho trạng thái và record cho dữ liệu kết quả:

```java
public enum DeliveryStatus {
    SENT,
    INVALID_REQUEST,
    CONFIGURATION_ERROR,
    REJECTED,
    RETRYABLE_FAILURE,
    UNKNOWN
}
```

```java
public record DeliveryResult(
        DeliveryStatus status,
        String eventId,
        String conversationId,
        String messageTs,
        String slackError,
        Integer httpStatus,
        Long retryAfterSeconds,
        String diagnosticCode) {

    public boolean sent() {
        return status == DeliveryStatus.SENT;
    }

    public boolean retryAfterDelay() {
        return status == DeliveryStatus.RETRYABLE_FAILURE;
    }
}
```

Ý nghĩa của từng trường:

| Trường | Ý nghĩa |
|---|---|
| `status` | Trạng thái giao nhận có ý nghĩa nghiệp vụ |
| `eventId` | Mã sự kiện của hệ thống nguồn |
| `conversationId` | Channel hoặc conversation thực tế được dùng làm đích |
| `messageTs` | Timestamp Slack trả về khi message được đăng thành công |
| `slackError` | Mã lỗi Slack như `not_in_channel` hoặc `missing_scope`, nếu có |
| `httpStatus` | HTTP status khi SDK có response HTTP exception |
| `retryAfterSeconds` | Thời gian chờ từ header `Retry-After` khi có HTTP 429 |
| `diagnosticCode` | Mã chẩn đoán ổn định do ứng dụng định nghĩa |

Không đưa access token, webhook URL, toàn bộ request payload hoặc stack trace vào `DeliveryResult`. Kết quả có thể được lưu trong database, gửi qua message broker hoặc trả về tầng REST; nó phải an toàn để ghi log theo chính sách dữ liệu của ứng dụng.

Các trạng thái được dùng như sau:

- `SENT`: Slack xác nhận `ok: true` và trả về message timestamp.
- `INVALID_REQUEST`: command thiếu event ID, loại thông báo hoặc nội dung bắt buộc.
- `CONFIGURATION_ERROR`: không có route phù hợp hoặc cấu hình conversation ID chưa được cung cấp.
- `REJECTED`: Slack trả `ok: false` hoặc HTTP 4xx cho lỗi không thể khắc phục bằng cách gửi lại ngay.
- `RETRYABLE_FAILURE`: Slack trả HTTP 429; caller có thể lên lịch lại theo `Retry-After`.
- `UNKNOWN`: timeout, lỗi kết nối hoặc HTTP 5xx khiến ứng dụng chưa xác định chắc message đã được tạo hay chưa; cần đối soát trước khi gửi lại.

Phân biệt `RETRYABLE_FAILURE` với `UNKNOWN` là quan trọng. HTTP 429 cho biết Slack đang giới hạn request và cung cấp thời gian chờ; timeout có thể xảy ra sau khi Slack đã tiếp nhận message. Retry một kết quả chưa xác định có thể tạo message trùng.

## 5. Triển khai SlackNotificationService

Service sau dùng `MethodsClient` đồng bộ để minh họa cách tạo request, kiểm tra response và chuyển exception thành `DeliveryResult`. Client có thể được thay bằng async client ở một bài toán khác, nhưng hợp đồng kết quả nên giữ nguyên để tầng nghiệp vụ không phụ thuộc loại client.

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;
import org.springframework.stereotype.Service;

@Service
public class SlackNotificationService {
    private final MethodsClient methods;
    private final SlackDestinationResolver destinations;

    public SlackNotificationService(
            MethodsClient methods,
            SlackDestinationResolver destinations) {
        this.methods = methods;
        this.destinations = destinations;
    }

    public DeliveryResult send(NotificationCommand command) {
        if (command == null
                || command.eventId() == null || command.eventId().isBlank()
                || command.kind() == null
                || command.text() == null || command.text().isBlank()) {
            return new DeliveryResult(
                    DeliveryStatus.INVALID_REQUEST,
                    command == null ? null : command.eventId(),
                    null, null, null, null, null, "invalid_command");
        }

        String conversationId = destinations.channelFor(command.kind());
        if (conversationId == null || conversationId.isBlank()) {
            return new DeliveryResult(
                    DeliveryStatus.CONFIGURATION_ERROR,
                    command.eventId(), null, null, null, null, null,
                    "destination_not_configured");
        }

        ChatPostMessageRequest.Builder request = ChatPostMessageRequest.builder()
                .channel(conversationId)
                .text(command.text());

        if (command.parentTs() != null && !command.parentTs().isBlank()) {
            request.threadTs(command.parentTs());
        }

        try {
            ChatPostMessageResponse response = methods.chatPostMessage(request.build());

            if (response == null) {
                return unknown(command, conversationId, null, "empty_slack_response");
            }

            if (!response.isOk()) {
                String error = response.getError();
                if ("ratelimited".equals(error)) {
                    return new DeliveryResult(
                            DeliveryStatus.RETRYABLE_FAILURE,
                            command.eventId(), conversationId, null, error,
                            null, null, "slack_rate_limited");
                }
                return new DeliveryResult(
                        DeliveryStatus.REJECTED,
                        command.eventId(), conversationId, null, error,
                        null, null, "slack_rejected_request");
            }

            if (response.getTs() == null || response.getTs().isBlank()) {
                return unknown(command, conversationId, null,
                        "missing_message_timestamp");
            }

            String actualConversationId = response.getChannel() == null
                    ? conversationId : response.getChannel();

            return new DeliveryResult(
                    DeliveryStatus.SENT,
                    command.eventId(), actualConversationId, response.getTs(),
                    null, 200, null, null);

        } catch (SlackApiException exception) {
            var httpResponse = exception.getResponse();
            Integer httpStatus = httpResponse == null
                    ? null : httpResponse.code();
            String retryAfterHeader = httpResponse == null
                    ? null : httpResponse.header("Retry-After");
            Long retryAfter = parseRetryAfter(retryAfterHeader);

            if (httpStatus != null && httpStatus == 429) {
                return new DeliveryResult(
                        DeliveryStatus.RETRYABLE_FAILURE,
                        command.eventId(), conversationId, null, null,
                        httpStatus, retryAfter, "slack_http_429");
            }

            if (httpStatus != null && httpStatus >= 500) {
                return unknown(command, conversationId, httpStatus,
                        "slack_server_response_uncertain");
            }

            return new DeliveryResult(
                    DeliveryStatus.REJECTED,
                    command.eventId(), conversationId, null, null,
                    httpStatus, null, "slack_http_rejected_request");

        } catch (IOException exception) {
            // Kết quả có thể chưa xác định: Slack có thể đã nhận request trước timeout.
            return unknown(command, conversationId, null,
                    "transport_outcome_unknown");
        }
    }

    private DeliveryResult unknown(
            NotificationCommand command,
            String conversationId,
            Integer httpStatus,
            String diagnosticCode) {
        return new DeliveryResult(
                DeliveryStatus.UNKNOWN,
                command.eventId(), conversationId, null, null,
                httpStatus, null, diagnosticCode);
    }

    private Long parseRetryAfter(String value) {
        if (value == null || value.isBlank()) {
            return null;
        }
        try {
            return Long.parseLong(value.trim());
        } catch (NumberFormatException ignored) {
            return null;
        }
    }
}
```

Đây là ví dụ nền tảng để thể hiện hợp đồng và các nhánh xử lý. Trong dự án thực tế, có thể tách `parseRetryAfter`, error mapper và result factory thành các thành phần riêng; đồng thời thêm timeout, metrics và structured logging. Không log `exception.getMessage()` một cách mặc định vì exception hoặc HTTP client có thể chứa URL, header hoặc dữ liệu request không nên phát tán.

Lưu ý về phân loại: HTTP 429 được xem là có thể thử lại sau thời gian Slack yêu cầu. HTTP 5xx và `IOException` được đưa vào `UNKNOWN` để tầng điều phối đối soát trước, vì ứng dụng chưa thể khẳng định message chưa được tạo. Slack response `ok:false` được xem là lỗi nghiệp vụ của request và thường cần sửa route, scope hoặc membership thay vì retry liên tục.

## 6. Tầng gọi xử lý DeliveryResult như thế nào?

`SlackNotificationService` chỉ trả kết quả. Một coordinator hoặc worker chịu trách nhiệm cập nhật trạng thái outbox và quyết định hành động tiếp theo.

| `DeliveryStatus` | Hành động của caller |
|---|---|
| `SENT` | Lưu `conversationId` và `messageTs`; đánh dấu giao nhận thành công |
| `INVALID_REQUEST` | Đánh dấu lỗi dữ liệu; không retry |
| `CONFIGURATION_ERROR` | Báo lỗi cấu hình hoặc chuyển hàng đợi chờ cấu hình; không đổi sang channel khác |
| `REJECTED` | Lưu `slackError`/`httpStatus`, yêu cầu sửa scope, membership, token hoặc nội dung |
| `RETRYABLE_FAILURE` | Lên lịch retry theo `retryAfterSeconds`, giới hạn số lần thử |
| `UNKNOWN` | Đối soát trạng thái message trước khi gửi lại |

Ví dụ coordinator:

```java
import java.time.Duration;
import org.springframework.stereotype.Component;

@Component
public class NotificationDeliveryCoordinator {
    private final SlackNotificationService slack;
    private final DeliveryStore deliveryStore;

    public NotificationDeliveryCoordinator(
            SlackNotificationService slack,
            DeliveryStore deliveryStore) {
        this.slack = slack;
        this.deliveryStore = deliveryStore;
    }

    public void deliver(NotificationCommand command) {
        DeliveryResult result = slack.send(command);

        switch (result.status()) {
            case SENT -> deliveryStore.markSent(
                    result.eventId(),
                    result.conversationId(),
                    result.messageTs());
            case RETRYABLE_FAILURE -> deliveryStore.scheduleRetry(
                    result.eventId(),
                    Duration.ofSeconds(result.retryAfterSeconds() == null
                            ? 1 : result.retryAfterSeconds()));
            case UNKNOWN -> deliveryStore.markForReconciliation(
                    result.eventId(), result.diagnosticCode());
            case INVALID_REQUEST, CONFIGURATION_ERROR, REJECTED ->
                    deliveryStore.markFailed(
                            result.eventId(),
                            result.status().name(),
                            result.slackError(),
                            result.diagnosticCode());
        }
    }
}
```

`DeliveryStore` là interface minh họa của ứng dụng, không phải API Slack. Phần lưu trạng thái cần được thực hiện bền vững. Nếu hệ thống dùng transaction, ghi outbox trước khi gửi; không giữ transaction database mở trong suốt thời gian chờ mạng. Khi Slack trả kết quả, cập nhật bản ghi giao nhận bằng một transaction ngắn.

Nếu `retryAfterSeconds` không có giá trị, caller phải dùng chính sách mặc định có giới hạn và ghi nhận việc thiếu header. Không biến giá trị `null` thành một vòng retry vô hạn. Với lỗi cấu hình hoặc quyền, cần hành động sửa nguyên nhân trước khi job được đưa trở lại hàng đợi.

## 7. Vì sao kết quả UNKNOWN cần được đối soát?

Một request có thể tới Slack, message được đăng thành công, nhưng kết nối bị ngắt trước khi ứng dụng nhận response. Ứng dụng thấy `IOException` hoặc timeout, nhưng message có thể đã xuất hiện trong channel. Nếu retry ngay, người đọc có thể nhận hai message giống nhau.

Đây là lý do `UNKNOWN` khác `RETRYABLE_FAILURE`. `UNKNOWN` không nói rằng Slack đã từ chối; nó nói ứng dụng chưa có đủ bằng chứng để xác định kết quả. Quy trình đối soát có thể dùng:

- `eventId` được đưa vào nội dung message hoặc metadata để tìm dấu vết.
- Conversation ID và khoảng thời gian gửi.
- Message history hoặc dữ liệu message đã lưu nếu ứng dụng có scope đọc và quyền truy cập phù hợp.
- Nhật ký request nội bộ đã che dữ liệu nhạy cảm.
- Một thao tác xác nhận thủ công với các cảnh báo có tác động cao.

Không giả định `chat.postMessage` cung cấp idempotency key chung để Slack tự loại message trùng. Nếu nghiệp vụ cần chống trùng, hãy tạo khóa duy nhất ở phía ứng dụng, ví dụ `(eventId, destinationKey, notificationVersion)`, và bảo đảm chỉ một worker được quyền xử lý một delivery job tại một thời điểm.

Nếu đối soát không tìm thấy message, caller có thể quyết định gửi lại theo chính sách. Nếu tìm thấy, lưu `messageTs` và chuyển trạng thái `SENT`. Nếu không thể đối soát do thiếu quyền đọc hoặc lịch sử đã thay đổi, giữ trạng thái `UNKNOWN` và chuyển cho quy trình vận hành; không âm thầm coi là thành công hoặc thất bại.

## 8. Ghi log và metrics mà không làm lộ dữ liệu

Kết quả có cấu trúc giúp log nhất quán giữa các tuyến gửi. Một log event có thể gồm:

```json
{
  "eventId": "INC-2026-0042",
  "destinationKey": "support-alert",
  "status": "SENT",
  "conversationId": "C0123456789",
  "messageTs": "1732100000.000100",
  "durationMs": 420
}
```

Chỉ ghi `conversationId` và `messageTs` khi chính sách log cho phép. Không ghi bot token, webhook URL, upload URL, toàn bộ payload có dữ liệu khách hàng hoặc exception message không được làm sạch. Với lỗi, ưu tiên `diagnosticCode`, `slackError` và HTTP status.

Các metrics có ích:

- Số message gửi thành công theo destination key.
- Số lỗi theo `DeliveryStatus` và mã lỗi Slack.
- Tỷ lệ HTTP 429 và thời gian chờ retry.
- Số delivery job ở trạng thái `UNKNOWN` và tuổi của chúng.
- Độ trễ từ lúc tạo event đến lúc nhận kết quả gửi.
- Số lần retry trung bình và số job chuyển sang dead-letter.

Đừng gắn `eventId`, email hoặc user ID làm label có cardinality cao trong metrics. Dùng label giới hạn như `destination`, `status` và `error_category`; lưu mã sự kiện trong log hoặc trace để tra cứu từng trường hợp.

## 9. Kiểm thử SlackNotificationService

Service có thể được kiểm thử mà không gọi Slack thật bằng cách mock `MethodsClient` và `SlackDestinationResolver`. Tập trung vào hợp đồng kết quả và việc tạo request.

Các trường hợp unit test quan trọng:

1. Command hợp lệ và Slack trả `ok:true`: kết quả `SENT` có conversation ID và `messageTs`.
2. Command thiếu `eventId`, `kind` hoặc `text`: `INVALID_REQUEST`, không gọi Slack.
3. Route chưa cấu hình: `CONFIGURATION_ERROR`, không gọi Slack.
4. Command có `parentTs`: request có `thread_ts` đúng timestamp.
5. Command không có `parentTs`: request tạo message mới, không truyền thread timestamp.
6. Slack trả `ok:false` với `not_in_channel`: `REJECTED`, giữ mã lỗi để xử lý membership.
7. Slack trả `ok:false` với `missing_scope`: `REJECTED`, không retry tự động.
8. Slack trả HTTP 429: `RETRYABLE_FAILURE` và lấy `Retry-After` nếu có.
9. Slack trả HTTP 5xx: `UNKNOWN`, yêu cầu đối soát.
10. Lỗi kết nối hoặc timeout: `UNKNOWN`, không retry ngay một cách mù quáng.
11. Response `ok:true` nhưng thiếu `ts`: `UNKNOWN`, không đánh dấu đã gửi.
12. Không có token hoặc token rỗng khi khởi động: Spring context không khởi tạo Slack client.

Một số test nên xác minh request gửi đúng `channel`, `text` và `thread_ts`. Nếu không muốn phụ thuộc vào builder class của SDK trong test, có thể bọc `MethodsClient` sau một interface nhỏ của ứng dụng, ví dụ `SlackMessageGateway`, rồi fake gateway để kiểm tra service. Integration test riêng sẽ xác minh adapter gọi Slack SDK đúng.

## 10. Kiểm thử coordinator và vòng đời delivery

Ngoài service, cần kiểm thử cách caller xử lý từng kết quả:

| Kết quả giả lập | Hành vi cần xác minh |
|---|---|
| `SENT` | Lưu `messageTs` và đánh dấu delivery hoàn tất |
| `INVALID_REQUEST` | Đánh dấu lỗi dữ liệu, không tạo retry job |
| `CONFIGURATION_ERROR` | Báo cấu hình thiếu, không dùng fallback channel |
| `REJECTED` | Lưu lỗi và chờ sửa quyền hoặc cấu hình |
| `RETRYABLE_FAILURE` | Lên lịch sau thời gian Slack chỉ định, giới hạn retry |
| `UNKNOWN` | Chuyển trạng thái đối soát, không phát lại ngay |

Kiểm thử thêm hai worker cùng nhận một `eventId` để xác minh khóa idempotency hoặc cơ chế claim job chỉ cho phép một worker gửi. Với thông báo cần bảo đảm không mất, test luồng restart sau khi ghi outbox nhưng trước khi Slack phản hồi; sau khi ứng dụng khởi động lại, job phải được khôi phục theo trạng thái đã lưu.

Integration test nên dùng Slack workspace và channel thử nghiệm. Xác minh bot có `chat:write`, đã tham gia đúng channel và response thật có `ok:true`, `channel` cùng `ts`. Không thử lỗi membership hoặc retry storm trên channel production.

## 11. Mở rộng sang Block Kit, DM và AsyncMethodsClient

Thiết kế `DeliveryResult` nên độc lập với cách tạo message. Hôm nay service có thể gửi text; sau này có thể gửi Block Kit bằng cách mở rộng command với danh sách blocks và vẫn giữ `text` dự phòng. Kết quả vẫn chứa status, conversation ID và timestamp.

Nếu cần DM, thêm một bước định tuyến người nhận: xác minh user ID, gọi `conversations.open`, rồi dùng conversation ID trả về để gửi. Không đưa user ID trực tiếp vào trường channel nếu API đang yêu cầu conversation ID. Nếu cần cập nhật thread, dùng `parentTs` thuộc đúng conversation.

Nếu chuyển sang `AsyncMethodsClient`, service có thể trả `CompletableFuture<DeliveryResult>` nhưng không nên thay đổi ý nghĩa của các trạng thái. Future hoàn tất bình thường vẫn cần kiểm tra response `ok`; future hoàn tất bất thường cần được phân loại thành `RETRYABLE_FAILURE`, `REJECTED` hoặc `UNKNOWN` tùy HTTP status và nguyên nhân. Tầng điều phối vẫn chịu trách nhiệm lưu kết quả và retry.

Không để một interface vừa lúc trả `DeliveryResult`, lúc khác trả `CompletableFuture<DeliveryResult>` tùy cấu hình runtime. Chọn một hợp đồng nhất quán cho mỗi adapter hoặc cung cấp interface riêng cho sync và async để caller hiểu rõ cách sử dụng.

## 12. Ví dụ luồng hoàn chỉnh trong ứng dụng hỗ trợ

Khi monitoring phát hiện `payment-api` suy giảm, event listener tạo `NotificationCommand` với `eventId`, `SUPPORT_ALERT`, nội dung cảnh báo và không có `parentTs`. Outbox ghi job trước khi worker xử lý. `SlackNotificationService` dùng resolver lấy conversation ID của channel hỗ trợ và gọi `chat.postMessage`.

Nếu Slack trả `ok:true`, service trả `SENT` cùng `channel` và `ts`; coordinator lưu các giá trị này. Khi có cập nhật cùng sự cố, event listener tạo command mới với `parentTs` là timestamp message gốc đã lưu, để message tiếp theo xuất hiện trong thread. Nếu Slack trả HTTP 429, kết quả có `RETRYABLE_FAILURE` và `retryAfterSeconds`; coordinator lên lịch lại sau thời gian được chỉ định. Nếu kết nối timeout, kết quả `UNKNOWN`; hệ thống đối soát trước khi quyết định gửi lại.

Nếu channel bảo mật chưa được cấu hình, service trả `CONFIGURATION_ERROR`. Coordinator đánh dấu lỗi cấu hình và báo vận hành. Nó không chuyển cảnh báo sang channel hỗ trợ công khai. Khi quản trị viên cấu hình đúng ID và xác nhận bot có quyền truy cập, job có thể được đưa trở lại hàng đợi theo quy trình kiểm soát.

Thiết kế này giữ cho business layer chỉ cần hiểu một command và một result. Chi tiết Slack API được gom trong adapter/service; việc bền vững, retry, chống trùng và đối soát được quản lý ở tầng giao nhận. Khi thay đổi cách gửi, hợp đồng có cấu trúc giúp các phần còn lại của ứng dụng tiếp tục hoạt động ổn định.

## Tài liệu tham khảo

- [Slack: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: Web API errors](https://docs.slack.dev/reference/methods/)
- [Slack: Web API rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack Java SDK: Web API basics](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Spring Boot: Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Java: CompletableFuture](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/CompletableFuture.html)

## Kết luận

`SlackNotificationService` nên nhận một command nghiệp vụ, lấy conversation ID từ resolver được cấu hình, gọi Slack và trả `DeliveryResult` có cấu trúc. Kết quả cần phân biệt gửi thành công, đầu vào sai, thiếu cấu hình, Slack từ chối, rate limit và trạng thái chưa xác định. Tầng điều phối dùng kết quả đó để lưu `messageTs`, lên lịch retry theo `Retry-After`, sửa quyền hoặc đối soát timeout trước khi gửi lại. Tách rõ service, resolver, result và delivery coordinator giúp tích hợp Spring Boot dễ kiểm thử, dễ quan sát và tránh gửi trùng hoặc chuyển cảnh báo sang sai người nhận.
