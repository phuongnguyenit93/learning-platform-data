# Thực hành gửi và lưu kết quả `chat.postMessage` bằng Java Slack SDK

Trong bài thực hành này, bạn sẽ xây dựng một luồng gửi thông báo Slack bằng Java Slack SDK và lưu kết quả trả về vào PostgreSQL. Khi gửi thành công, ứng dụng phải giữ được `channel` và `ts` do Slack trả về để có thể tra cứu message, gửi thread reply hoặc cập nhật message sau đó. Khi gửi thất bại, ứng dụng phải lưu mã lỗi và trạng thái phù hợp để người vận hành biết cần sửa cấu hình, quyền truy cập hay thử lại.

Bài học thuộc chương **Bài tập tổng hợp** của module `SUPPORT_NOTIFICATION_SLACK`. Module hướng dẫn xây dựng hệ thống thông báo Slack cho ứng dụng Java/Spring bằng Incoming Webhooks, Web API, Slack SDK và Block Kit; bao gồm định tuyến tới channel hoặc thread, bảo vệ token, xử lý rate limit, retry, lỗi gửi và kiểm thử. Bài tập tập trung vào Web API `chat.postMessage`, Java Slack SDK, lưu kết quả delivery và kiểm thử đường gửi end-to-end.

Sau khi hoàn thành, bạn sẽ có một service có thể nhận lệnh thông báo, gửi message tới channel đã cấu hình, kiểm tra response Slack, lưu `channel_id`, `message_ts`, nội dung và trạng thái gửi vào database, đồng thời có test chứng minh message thành công và lỗi được xử lý đúng.

## 1. Kịch bản và kết quả cần đạt

Giả sử ứng dụng Spring Boot cần gửi cảnh báo khi một ticket hỗ trợ chuyển sang trạng thái `URGENT`. Business service tạo một notification command gồm mã ticket, tiêu đề và channel đích. Slack sender gọi `chat.postMessage` bằng bot token.

Khi Slack chấp nhận message, API trả response có `ok: true`, `channel` và `ts`. Ứng dụng lưu các giá trị này cùng delivery record. `ts` là timestamp dạng chuỗi do Slack cấp; phải giữ nguyên chuỗi, không parse thành `double` hoặc `float` vì có thể mất độ chính xác.

```mermaid
flowchart TD
    A[Business event: ticket urgent] --> B[Create notification command]
    B --> C[Persist delivery as PENDING]
    C --> D[Slack sender]
    D --> E[MethodsClient.chatPostMessage]
    E --> F{Slack response}
    F -->|ok true| G[Save channel and ts]
    G --> H[Mark SENT]
    F -->|ok false| I[Save error code]
    I --> J[Mark FAILED or BLOCKED]
    E -->|ambiguous transport failure| K[Mark UNKNOWN]
```

**Đầu ra tối thiểu của bài tập:**

- Một bot Slack có quyền gửi message tới channel thử nghiệm.
- Một `SlackMessageSender` sử dụng `MethodsClient` của Slack Java SDK.
- Một bảng lưu delivery và kết quả Slack.
- Một API hoặc use case nội bộ gọi sender.
- Unit test cho response thành công, `ok:false` và lỗi transport.
- Một lần chạy thử trong Slack sandbox, có thể tìm lại message bằng `channel_id` và `message_ts` đã lưu.

## 2. Chuẩn bị Slack app và workspace thử nghiệm

Tạo hoặc chọn một Slack app dành cho môi trường phát triển. Trong **OAuth & Permissions**, thêm bot token scope:

- `chat:write`: cho phép bot gửi message bằng `chat.postMessage`.

Cài đặt hoặc cài lại app vào workspace để cấp scope mới. Thêm bot vào channel thử nghiệm và lấy channel ID từ Slack. Dùng channel ID như `C0123456789` trong cấu hình; không dùng tên `#support-alerts` làm khóa lưu trữ hoặc định tuyến lâu dài.

Lưu bot token trong secret manager hoặc biến môi trường `SLACK_BOT_TOKEN`. Token bot thường có prefix `xoxb-`; không commit token vào Git, không dán token vào source code, log hoặc file `.env` đã được theo dõi bởi Git.

Ví dụ biến môi trường cho môi trường local:

```text
SLACK_BOT_TOKEN=<bot-token-from-your-workspace>
SLACK_CHANNEL_ID=C0123456789
```

Trong channel private, bot phải được mời vào channel. Nếu Slack trả `not_in_channel`, kiểm tra membership và mời bot vào đúng channel trước khi thử lại. Nếu Slack trả `missing_scope`, kiểm tra scope và cài đặt lại app để token nhận quyền mới.

## 3. Tạo project Spring Boot

Yêu cầu môi trường:

- JDK 17 trở lên.
- Maven 3.9 trở lên hoặc Maven Wrapper.
- Spring Boot 3.x.
- PostgreSQL 15 trở lên hoặc một database tương đương hỗ trợ transaction và unique constraint.
- Một Slack workspace sandbox và channel thử nghiệm.

Thêm dependency Slack Java SDK và Spring Data JPA. Dùng cùng một version cho các module Slack SDK trong toàn project. Version dưới đây là ví dụ có thể khóa trong `pom.xml`; khi nâng cấp, kiểm tra Java SDK Reference và release notes để chọn version tương thích với dự án.

```xml
<properties>
    <java.version>17</java.version>
    <slack-sdk.version>1.59.0</slack-sdk.version>
</properties>

<dependencies>
    <dependency>
        <groupId>com.slack.api</groupId>
        <artifactId>slack-api-client</artifactId>
        <version>${slack-sdk.version}</version>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>

    <dependency>
        <groupId>org.postgresql</groupId>
        <artifactId>postgresql</artifactId>
        <scope>runtime</scope>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-test</artifactId>
        <scope>test</scope>
    </dependency>
</dependencies>
```

Nếu project đã có Spring Boot parent/BOM, không cần khai báo version cho các starter của Spring Boot. Không đưa Slack SDK version khác nhau vào `slack-api-client`, `bolt` và module SDK khác nếu project dùng chúng cùng lúc.

## 4. Cấu hình token và channel

Thêm cấu hình vào `application.yml`:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
  default-channel-id: ${SLACK_CHANNEL_ID}

spring:
  datasource:
    url: ${DATABASE_URL:jdbc:postgresql://localhost:5432/notifications}
    username: ${DATABASE_USERNAME:notifications}
    password: ${DATABASE_PASSWORD}
  jpa:
    hibernate:
      ddl-auto: validate
```

`ddl-auto: validate` yêu cầu schema đã được tạo bởi migration tool như Flyway hoặc Liquibase. Trong bài thực hành, bạn có thể tạo bảng bằng SQL ở phần tiếp theo. Không dùng `ddl-auto: create` cho môi trường có dữ liệu cần giữ.

Khai báo properties:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "slack")
public record SlackProperties(
        String botToken,
        String defaultChannelId) {
}
```

Đăng ký `@ConfigurationPropertiesScan` trong class ứng dụng hoặc dùng `@EnableConfigurationProperties(SlackProperties.class)`.

Tạo `MethodsClient`:

```java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import java.time.Clock;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackClientConfiguration {
    @Bean
    MethodsClient slackMethodsClient(SlackProperties properties) {
        if (properties.botToken() == null || properties.botToken().isBlank()) {
            throw new IllegalStateException("SLACK_BOT_TOKEN is required");
        }
        return Slack.getInstance().methods(properties.botToken());
    }

    @Bean
    Clock applicationClock() {
        return Clock.systemUTC();
    }
}
```

Không expose token qua endpoint cấu hình hoặc actuator environment. Bean chỉ giữ token trong memory để tạo API client; không log properties object vì nó chứa secret.

## 5. Thiết kế bảng lưu kết quả gửi

Tạo bảng `slack_message_delivery` để lưu một delivery cho mỗi notification command và recipient. `idempotency_key` ngăn cùng một business event tạo nhiều delivery record do request nội bộ được gửi lặp.

```sql
CREATE TABLE slack_message_delivery (
    id                  UUID PRIMARY KEY,
    idempotency_key     VARCHAR(160) NOT NULL UNIQUE,
    channel_id          VARCHAR(32) NOT NULL,
    message_text        TEXT NOT NULL,
    status              VARCHAR(24) NOT NULL,
    attempt_count       INTEGER NOT NULL DEFAULT 0,
    slack_channel_id    VARCHAR(32),
    message_ts          VARCHAR(32),
    slack_error         VARCHAR(128),
    http_status         INTEGER,
    sent_at             TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_slack_delivery_status
        CHECK (status IN (
            'PENDING', 'SENDING', 'SENT', 'FAILED', 'UNKNOWN'
        ))
);

CREATE INDEX ix_slack_delivery_status_created
    ON slack_message_delivery (status, created_at);

CREATE INDEX ix_slack_delivery_channel_ts
    ON slack_message_delivery (slack_channel_id, message_ts)
    WHERE message_ts IS NOT NULL;
```

Các cột quan trọng:

| Cột | Mục đích |
|---|---|
| `id` | ID nội bộ của delivery |
| `idempotency_key` | Khóa duy nhất của notification nghiệp vụ |
| `channel_id` | Channel đích mà ứng dụng yêu cầu gửi |
| `message_text` | Nội dung đã chuẩn bị để gửi |
| `status` | Trạng thái delivery nội bộ |
| `attempt_count` | Số lần sender đã thử gọi Slack |
| `slack_channel_id` | Channel ID do Slack xác nhận trong response |
| `message_ts` | Timestamp message do Slack cấp, lưu dưới dạng chuỗi |
| `slack_error` | Error code khi Slack từ chối request |
| `http_status` | HTTP status nếu transport cung cấp |
| `sent_at` | Thời điểm ứng dụng xác nhận gửi thành công |

Không dùng `message_ts` kiểu floating-point. Slack timestamp có phần thập phân và là định danh message; lưu nguyên văn để dùng làm `thread_ts` hoặc tham số của `chat.update`/`chat.delete` khi cần.

## 6. Tạo entity và repository

Entity tối giản cho bài tập:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.time.Instant;
import java.util.UUID;

public enum DeliveryStatus {
    PENDING, SENDING, SENT, FAILED, UNKNOWN
}

@Entity
@Table(name = "slack_message_delivery")
public class SlackMessageDelivery {
    @Id
    private UUID id;

    @Column(name = "idempotency_key", nullable = false, unique = true)
    private String idempotencyKey;

    @Column(name = "channel_id", nullable = false)
    private String channelId;

    @Column(name = "message_text", nullable = false, columnDefinition = "text")
    private String messageText;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private DeliveryStatus status;

    @Column(name = "attempt_count", nullable = false)
    private int attemptCount;

    @Column(name = "slack_channel_id")
    private String slackChannelId;

    @Column(name = "message_ts")
    private String messageTs;

    @Column(name = "slack_error")
    private String slackError;

    @Column(name = "http_status")
    private Integer httpStatus;

    @Column(name = "sent_at")
    private Instant sentAt;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    protected SlackMessageDelivery() {
    }

    public static SlackMessageDelivery pending(
            String idempotencyKey,
            String channelId,
            String messageText,
            Instant now) {
        SlackMessageDelivery delivery = new SlackMessageDelivery();
        delivery.id = UUID.randomUUID();
        delivery.idempotencyKey = idempotencyKey;
        delivery.channelId = channelId;
        delivery.messageText = messageText;
        delivery.status = DeliveryStatus.PENDING;
        delivery.attemptCount = 0;
        delivery.createdAt = now;
        delivery.updatedAt = now;
        return delivery;
    }

    public void markSent(String channel, String ts, Instant now) {
        this.status = DeliveryStatus.SENT;
        this.slackChannelId = channel;
        this.messageTs = ts;
        this.sentAt = now;
        this.updatedAt = now;
        this.slackError = null;
    }

    public void markFailed(String error, Integer statusCode, Instant now) {
        this.status = DeliveryStatus.FAILED;
        this.slackError = error;
        this.httpStatus = statusCode;
        this.updatedAt = now;
    }

    public void markUnknown(String error, Instant now) {
        this.status = DeliveryStatus.UNKNOWN;
        this.slackError = error;
        this.updatedAt = now;
    }

    public UUID getId() { return id; }
    public String getIdempotencyKey() { return idempotencyKey; }
    public String getChannelId() { return channelId; }
    public String getMessageText() { return messageText; }
    public DeliveryStatus getStatus() { return status; }
    public int getAttemptCount() { return attemptCount; }
    public String getSlackChannelId() { return slackChannelId; }
    public String getMessageTs() { return messageTs; }
    public String getSlackError() { return slackError; }
}
```

Đặt `DeliveryStatus` và `SlackMessageDelivery` trong hai file Java riêng vì đây là hai public top-level type. Trong project thật, thêm constructor, setters/accessors hoặc Lombok theo convention của repository. Không expose `botToken` trong entity delivery; token thuộc installation/credential store, không thuộc từng message.

Repository:

```java
import java.util.Optional;
import java.util.UUID;
import java.time.Instant;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface SlackMessageDeliveryRepository
        extends JpaRepository<SlackMessageDelivery, UUID> {

    Optional<SlackMessageDelivery> findByIdempotencyKey(String idempotencyKey);

    @Modifying(clearAutomatically = true, flushAutomatically = true)
    @Query("""
        update SlackMessageDelivery d
           set d.status = :sending,
               d.attemptCount = d.attemptCount + 1,
               d.updatedAt = :now
         where d.id = :id and d.status = :pending
        """)
    int claimPending(
            @Param("id") UUID id,
            @Param("pending") DeliveryStatus pending,
            @Param("sending") DeliveryStatus sending,
            @Param("now") Instant now);
}
```

## 7. Viết sender gọi `chat.postMessage`

`MethodsClient.chatPostMessage` tạo request tới Slack Web API. Truyền channel ID và text; nếu response `ok:true`, lấy `channel` và `ts` từ response. Không coi HTTP 200 là đủ vì Slack có thể trả `ok:false` trong body.

```java
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;

public interface SlackChatApi {
    ChatPostMessageResponse postMessage(String channelId, String text)
            throws IOException, SlackApiException;
}
```

Adapter gọi SDK:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;
import org.springframework.stereotype.Component;

@Component
public class SlackSdkChatApi implements SlackChatApi {
    private final MethodsClient methods;

    public SlackSdkChatApi(MethodsClient methods) {
        this.methods = methods;
    }

    @Override
    public ChatPostMessageResponse postMessage(String channelId, String text)
            throws IOException, SlackApiException {
        return methods.chatPostMessage(req -> req
                .channel(channelId)
                .text(text));
    }
}
```

Sender kiểm tra response và chuyển thành kết quả domain:

```java
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;
import org.springframework.stereotype.Component;

public record SlackPostResult(
        String channelId,
        String messageTs) {
}

@Component
public class SlackMessageSender {
    private final SlackChatApi chatApi;

    public SlackMessageSender(SlackChatApi chatApi) {
        this.chatApi = chatApi;
    }

    public SlackPostResult post(String channelId, String text)
            throws IOException, SlackApiException {

        ChatPostMessageResponse response = chatApi.postMessage(channelId, text);

        if (!response.isOk()) {
            throw new SlackMessageRejectedException(response.getError());
        }

        if (response.getChannel() == null || response.getTs() == null) {
            throw new IllegalStateException(
                    "Slack returned success without channel or message timestamp");
        }

        return new SlackPostResult(
                response.getChannel(), response.getTs());
    }
}
```

Đặt `SlackPostResult` và `SlackMessageSender` trong hai file Java riêng; áp dụng quy tắc tương tự cho interface, adapter và exception public ở các ví dụ khác.

`SlackMessageRejectedException` là exception domain do bạn tạo, chứa error code đã làm sạch, không chứa token hoặc request headers:

```java
public class SlackMessageRejectedException extends RuntimeException {
    private final String errorCode;

    public SlackMessageRejectedException(String errorCode) {
        super("Slack rejected chat.postMessage: " + errorCode);
        this.errorCode = errorCode;
    }

    public String getErrorCode() {
        return errorCode;
    }
}
```

`SlackApiException` biểu thị lỗi HTTP/API transport mà SDK không thể trả thành response bình thường; `IOException` biểu thị lỗi I/O. Với request POST có side effect, timeout hoặc mất response sau khi gửi có thể khiến kết quả chưa xác định. Không tự động phát lại message ngay nếu chưa biết Slack đã tạo message hay chưa.

## 8. Lưu kết quả gửi vào database

Quy tắc quan trọng: không giữ một database transaction mở trong lúc chờ HTTP request tới Slack. Ghi delivery trước, thực hiện HTTP call ngoài transaction, sau đó lưu response trong transaction riêng.

Luồng đơn giản cho bài tập:

1. Tạo delivery `PENDING` với `idempotency_key` duy nhất.
2. Claim delivery bằng một câu lệnh update có điều kiện `status=PENDING`; chỉ worker claim thành công mới đổi sang `SENDING` và tăng `attempt_count`.
3. Gọi `SlackMessageSender.post(...)`.
4. Khi nhận `ok:true`, lưu `slack_channel_id`, `message_ts`, `sent_at` và trạng thái `SENT`.
5. Khi Slack trả `ok:false`, lưu error code và trạng thái `FAILED`.
6. Khi timeout hoặc I/O failure không xác định request đã tới Slack chưa, lưu `UNKNOWN` để đối soát.

Ví dụ orchestration service:

```java
import java.io.IOException;
import java.util.UUID;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.stereotype.Service;
import com.slack.api.methods.SlackApiException;

public record NotificationCommand(
        String idempotencyKey,
        String channelId,
        String text) {
}

@Service
public class SlackNotificationService {
    private final SlackMessageDeliveryRepository deliveries;
    private final SlackDeliveryStateService states;
    private final SlackMessageSender sender;

    public SlackNotificationService(
            SlackMessageDeliveryRepository deliveries,
            SlackDeliveryStateService states,
            SlackMessageSender sender) {
        this.deliveries = deliveries;
        this.states = states;
        this.sender = sender;
    }

    public UUID send(NotificationCommand command) {
        SlackMessageDelivery delivery = createOrLoad(command);

        if (delivery.getStatus() == DeliveryStatus.SENT) {
            return delivery.getId();
        }
        if (delivery.getStatus() != DeliveryStatus.PENDING) {
            throw new IllegalStateException(
                    "Delivery is not ready to send: " + delivery.getStatus());
        }

        if (!states.claimPending(delivery.getId())) {
            throw new IllegalStateException(
                    "Delivery was claimed by another worker or is no longer pending");
        }

        try {
            SlackPostResult result = sender.post(
                    command.channelId(), command.text());
            states.markSent(delivery.getId(), result);
        } catch (SlackMessageRejectedException rejected) {
            states.markFailed(delivery.getId(), rejected.getErrorCode());
        } catch (IOException | SlackApiException | IllegalStateException uncertain) {
            // A POST may have reached Slack before the response was lost.
            states.markUnknown(
                    delivery.getId(), uncertain.getClass().getSimpleName());
        }

        return delivery.getId();
    }

    private SlackMessageDelivery createOrLoad(NotificationCommand command) {
        var existing = deliveries.findByIdempotencyKey(command.idempotencyKey());
        if (existing.isPresent()) {
            SlackMessageDelivery delivery = existing.get();
            if (!delivery.getChannelId().equals(command.channelId())
                    || !delivery.getMessageText().equals(command.text())) {
                throw new IllegalArgumentException(
                        "Idempotency key was reused with a different payload");
            }
            return delivery;
        }

        try {
            return states.create(command);
        } catch (DataIntegrityViolationException duplicate) {
            SlackMessageDelivery delivery = deliveries
                    .findByIdempotencyKey(command.idempotencyKey())
                    .orElseThrow(() -> duplicate);
            if (!delivery.getChannelId().equals(command.channelId())
                    || !delivery.getMessageText().equals(command.text())) {
                throw new IllegalArgumentException(
                        "Idempotency key was reused with a different payload");
            }
            return delivery;
        }
    }
}
```

Các kiểu public như `NotificationCommand`, `SlackNotificationService` và `SlackDeliveryStateService` được đặt trong file Java riêng theo tên kiểu. `SlackDeliveryStateService` ở phần kế tiếp là bean riêng, nên các public method `@Transactional` được gọi qua Spring proxy. Không đặt các method transaction trong cùng bean rồi gọi nội bộ vì self-invocation không đi qua proxy transaction mặc định.

Trong ví dụ, `IOException`, `SlackApiException` và response thiếu metadata được đưa sang `UNKNOWN` để tránh retry mù. Trong hệ thống production, phân loại `SlackApiException` theo HTTP status và response metadata: lỗi cấu hình/4xx có thể thành `FAILED`, HTTP 429 thành `RETRY` theo `Retry-After`, còn timeout hoặc 5xx sau POST có thể là `UNKNOWN`. Bài tập yêu cầu lưu kết quả; chính sách retry đầy đủ có thể được mở rộng ở bài delivery reliability.

## 9. Tạo delivery state service với transaction rõ ràng

Để tránh self-invocation, tách các thao tác cập nhật database:

```java
import java.time.Clock;
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SlackDeliveryStateService {
    private final SlackMessageDeliveryRepository repository;
    private final Clock clock;

    public SlackDeliveryStateService(
            SlackMessageDeliveryRepository repository,
            Clock clock) {
        this.repository = repository;
        this.clock = clock;
    }

    @Transactional
    public SlackMessageDelivery create(NotificationCommand command) {
        return repository.save(SlackMessageDelivery.pending(
                command.idempotencyKey(), command.channelId(),
                command.text(), clock.instant()));
    }

    @Transactional
    public boolean claimPending(UUID id) {
        return repository.claimPending(
                id, DeliveryStatus.PENDING, DeliveryStatus.SENDING, clock.instant()) == 1;
    }

    @Transactional
    public void markSent(UUID id, SlackPostResult result) {
        SlackMessageDelivery delivery = repository.findById(id).orElseThrow();
        delivery.markSent(result.channelId(), result.messageTs(), clock.instant());
    }

    @Transactional
    public void markFailed(UUID id, String errorCode) {
        SlackMessageDelivery delivery = repository.findById(id).orElseThrow();
        delivery.markFailed(errorCode, null, clock.instant());
    }

    @Transactional
    public void markUnknown(UUID id, String category) {
        SlackMessageDelivery delivery = repository.findById(id).orElseThrow();
        delivery.markUnknown(category, clock.instant());
    }
}
```

Với JPA managed entity, không nhất thiết phải gọi `save` sau mỗi field mutation trong transaction; dirty checking sẽ ghi thay đổi khi commit. Trong bài tập, có thể giữ `save` rõ ràng nếu team convention yêu cầu.

## 10. Tạo API nội bộ để chạy thử

API này chỉ dành cho môi trường development hoặc đã được bảo vệ bằng authentication nội bộ. Không tạo endpoint public cho phép người dùng tùy ý gửi message vào bất kỳ channel nào.

```java
import java.util.UUID;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

public record SendSlackMessageRequest(
        String idempotencyKey,
        String channelId,
        String text) {
}

@RestController
@RequestMapping("/internal/slack-messages")
public class SlackMessageController {
    private final SlackNotificationService notifications;
    private final SlackProperties properties;

    public SlackMessageController(
            SlackNotificationService notifications,
            SlackProperties properties) {
        this.notifications = notifications;
        this.properties = properties;
    }

    @PostMapping
    public ResponseEntity<UUID> send(
            @RequestBody SendSlackMessageRequest request) {
        String channelId = request.channelId() == null
                || request.channelId().isBlank()
                ? properties.defaultChannelId()
                : request.channelId();
        if (channelId == null || channelId.isBlank()) {
            throw new IllegalStateException("slack.default-channel-id is required");
        }
        UUID deliveryId = notifications.send(new NotificationCommand(
                request.idempotencyKey(),
                channelId,
                request.text()));
        return ResponseEntity.ok(deliveryId);
    }
}
```

Đặt `SendSlackMessageRequest` và `SlackMessageController` trong các file Java riêng. Tương tự, mỗi public top-level type trong những ví dụ trước được đặt trong file trùng tên class/record/interface.

Trong production, validate `idempotencyKey`, giới hạn độ dài `text`, xác thực caller, kiểm tra channel nằm trong allowlist của tenant và không cho caller chọn installation/token tùy ý. Ví dụ này gọi sender đồng bộ nên trả HTTP 200 cùng delivery ID; nếu chuyển sang queue xử lý bất đồng bộ, có thể trả HTTP 202 ngay sau khi lưu command.

Ví dụ request local:

```http
POST /internal/slack-messages HTTP/1.1
Content-Type: application/json

{
  "idempotencyKey": "ticket:SUP-2041:urgent:v1",
  "channelId": "C0123456789",
  "text": "[URGENT] Ticket SUP-2041 cần được xử lý ngay."
}
```

## 11. Lưu và truy vấn kết quả

Sau khi gửi thành công, database cần có một record tương tự:

| Field | Ví dụ |
|---|---|
| `id` | `a1f5...` |
| `idempotency_key` | `ticket:SUP-2041:urgent:v1` |
| `channel_id` | `C0123456789` |
| `status` | `SENT` |
| `attempt_count` | `1` |
| `slack_channel_id` | `C0123456789` |
| `message_ts` | `1765612345.000200` |
| `slack_error` | `NULL` |
| `sent_at` | thời điểm gửi thành công |

Truy vấn record:

```sql
SELECT id,
       idempotency_key,
       status,
       channel_id,
       slack_channel_id,
       message_ts,
       slack_error,
       attempt_count,
       sent_at
FROM slack_message_delivery
WHERE idempotency_key = 'ticket:SUP-2041:urgent:v1';
```

Tra cứu message trong Slack bằng channel và timestamp đã lưu. `channel_id` là conversation nơi message được tạo; `message_ts` định danh message trong conversation đó. Cặp này cũng là dữ liệu cần có nếu sau này muốn reply trong thread bằng `thread_ts = message_ts`.

Không coi `ts` là thời gian Java epoch milliseconds. Nó là Slack message timestamp dạng chuỗi; có thể parse thành `BigDecimal` chỉ khi cần sắp xếp/tính toán, nhưng luôn giữ giá trị gốc để gọi API tiếp theo.

## 12. Xử lý lỗi gửi

`chat.postMessage` có thể thất bại ở nhiều lớp. Với response JSON của Slack, kiểm tra `isOk()` và `getError()`.

| Error/tình huống | Hướng xử lý |
|---|---|
| `ok:true` | Lưu channel và ts; đánh dấu `SENT` |
| `not_in_channel` | Thêm bot vào channel hoặc sửa route; không retry liên tục |
| `channel_not_found` | Kiểm tra channel ID, workspace và installation |
| `missing_scope` | Bổ sung `chat:write`, cài lại app và cập nhật credential |
| `invalid_auth` / `token_revoked` | Kiểm tra credential/installation; dừng retry cho token lỗi |
| HTTP 429 | Tôn trọng `Retry-After`; lên lịch lại, không sleep trong request thread |
| Timeout sau khi gửi request | Đánh dấu `UNKNOWN` và đối soát trước khi phát lại |
| HTTP 5xx sau POST | Kết quả có thể chưa rõ; áp dụng reconciliation hoặc retry policy có kiểm soát |

Không log bot token, webhook URL hoặc toàn bộ request headers. Log delivery ID, channel ID đã được phép ghi log, method, error code, HTTP status và correlation ID. Nếu nội dung message chứa dữ liệu nhạy cảm, chỉ log hash hoặc metadata phù hợp.

## 13. Không nhầm idempotency nội bộ với exactly-once delivery

Unique `idempotency_key` ngăn ứng dụng tạo hai delivery record cho cùng business event. Nó không tự bảo đảm Slack chỉ tạo một message.

Ví dụ: Slack đã nhận request và tạo message, nhưng response bị mất trước khi ứng dụng lưu `channel` và `ts`. Database vẫn có thể ở `SENDING` hoặc `UNKNOWN`. Nếu worker gửi lại ngay, Slack có thể tạo message thứ hai. Đây là lý do cần phân biệt `UNKNOWN` với `FAILED`.

Khi gặp kết quả chưa xác định:

1. Giữ delivery ở `UNKNOWN` và ghi thời điểm, request correlation ID, attempt.
2. Không tự retry ngay như lỗi connect trước khi gửi.
3. Đối soát theo quy trình ứng dụng, ví dụ kiểm tra lịch sử channel trong một khoảng thời gian nếu app có đủ scope và quyền đọc.
4. Nếu xác định message đã tồn tại, cập nhật `SENT` với channel/ts tìm được.
5. Nếu có bằng chứng request chưa được Slack xử lý, cho phép retry theo policy.
6. Nếu không thể xác định, chuyển manual review hoặc retry có kiểm soát theo mức độ quan trọng.

Nếu dùng `client_msg_id` khi method/SDK version hỗ trợ, hãy coi nó là một tín hiệu deduplication bổ sung và kiểm tra hành vi thực tế của Slack; không thay thế unique constraint, outbox hoặc reconciliation của ứng dụng.

Trong orchestration ở trên, unique constraint ngăn tạo hai delivery record cho cùng key; `claimPending` dùng một câu lệnh update có điều kiện để chỉ một worker chuyển được record từ `PENDING` sang `SENDING`. Hai cơ chế này bảo vệ tầng ứng dụng trước request trùng và xử lý đồng thời. Chúng vẫn không thể bảo đảm exactly-once ở phía Slack nếu response bị mất sau khi Slack đã tạo message.

Trong production, bổ sung lease hoặc `locked_until` cho trạng thái `SENDING` để phục hồi job khi process chết. Chỉ reclaim sau khi lease hết hạn và áp dụng reconciliation nếu request trước có thể đã tới Slack; không chuyển `SENDING` cũ về `PENDING` ngay lập tức.

## 14. Thêm thread reply sau khi đã lưu message timestamp

Sau khi có `message_ts`, ứng dụng có thể gửi reply vào thread bằng `thread_ts`:

```java
public String replyInThread(
        MethodsClient methods,
        String channelId,
        String parentMessageTs,
        String text) throws Exception {

    var response = methods.chatPostMessage(req -> req
            .channel(channelId)
            .text(text)
            .threadTs(parentMessageTs));

    if (!response.isOk()) {
        throw new SlackMessageRejectedException(response.getError());
    }
    return response.getTs();
}
```

`parentMessageTs` là `message_ts` của message cha đã lưu, không phải timestamp hiện tại của máy. Reply cũng có `ts` riêng; nếu cần lưu toàn bộ thread, tạo một delivery record cho từng reply và giữ quan hệ parent-child.

## 15. Kiểm thử sender bằng JUnit và Mockito

Unit test không cần gọi Slack thật. Mock interface `SlackChatApi` của ứng dụng để kiểm tra sender xử lý đúng response. Adapter `SlackSdkChatApi` có trách nhiệm gọi `MethodsClient`; có thể kiểm thử adapter riêng bằng contract test với HTTP server giả hoặc smoke test trong workspace sandbox.

Ví dụ cấu trúc test cho nhánh thành công:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class SlackMessageSenderTest {
    @Mock
    SlackChatApi chatApi;

    @Test
    void returnsChannelAndTimestampWhenSlackAcceptsMessage() throws Exception {
        ChatPostMessageResponse response = new ChatPostMessageResponse();
        response.setOk(true);
        response.setChannel("C0123456789");
        response.setTs("1765612345.000200");

        when(chatApi.postMessage("C0123456789", "Ticket SUP-2041 is urgent"))
                .thenReturn(response);

        SlackMessageSender sender = new SlackMessageSender(chatApi);
        SlackPostResult result = sender.post(
                "C0123456789", "Ticket SUP-2041 is urgent");

        assertEquals("C0123456789", result.channelId());
        assertEquals("1765612345.000200", result.messageTs());
    }

    @Test
    void rejectsOkFalseResponse() throws Exception {
        ChatPostMessageResponse response = new ChatPostMessageResponse();
        response.setOk(false);
        response.setError("not_in_channel");

        when(chatApi.postMessage("C0123456789", "test"))
                .thenReturn(response);

        SlackMessageSender sender = new SlackMessageSender(chatApi);

        SlackMessageRejectedException error = assertThrows(
                SlackMessageRejectedException.class,
                () -> sender.post("C0123456789", "test"));

        assertEquals("not_in_channel", error.getErrorCode());
    }

    @Test
    void propagatesTransportFailureForDeliveryLayerToRecordAsUnknown() throws Exception {
        when(chatApi.postMessage("C0123456789", "test"))
                .thenThrow(new IOException("simulated read timeout"));

        SlackMessageSender sender = new SlackMessageSender(chatApi);

        assertThrows(IOException.class,
                () -> sender.post("C0123456789", "test"));
    }
}
```

Vì test mock `SlackChatApi`, chữ ký overload nội bộ không phụ thuộc vào builder function của Slack SDK. Nếu SDK thay đổi chữ ký `MethodsClient` khi nâng version, chỉ adapter `SlackSdkChatApi` cần được cập nhật và kiểm thử lại.

## 16. Kiểm thử persistence và idempotency

Dùng `@DataJpaTest` với PostgreSQL Testcontainers để kiểm tra unique constraint và round-trip timestamp. Các assertion tối thiểu:

- Delivery mới được lưu ở `PENDING`.
- Sau `claimPending`, trạng thái chuyển sang `SENDING` và `attempt_count` tăng một.
- Sau `markSent`, `status=SENT`, `slack_channel_id` và `message_ts` được lưu nguyên văn.
- `message_ts` được đọc lại đúng chuỗi ban đầu.
- Hai delivery cùng `idempotency_key` không thể tạo hai record.
- Hai worker cùng claim một delivery `PENDING` chỉ có một worker nhận được kết quả claim thành công.
- `FAILED` giữ lại error code.
- `UNKNOWN` không bị coi là `SENT` hoặc `FAILED` chắc chắn.

Ví dụ assertion về timestamp:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.dao.DataIntegrityViolationException;

@DataJpaTest
class SlackMessageDeliveryRepositoryTest {
    @Autowired
    SlackMessageDeliveryRepository repository;

    @Test
    void persistsSlackTimestampWithoutFloatingPointConversion() {
        String ts = "1765612345.000200";
        SlackMessageDelivery delivery = SlackMessageDelivery.pending(
                "ticket:SUP-2041:urgent:v1",
                "C0123456789",
                "Ticket SUP-2041 is urgent",
                Instant.parse("2026-12-13T10:00:00Z"));
        delivery.markSent("C0123456789", ts,
                Instant.parse("2026-12-13T10:00:01Z"));

        repository.saveAndFlush(delivery);
        SlackMessageDelivery loaded = repository.findById(delivery.getId()).orElseThrow();

        assertEquals(ts, loaded.getMessageTs());
    }

    @Test
    void onlyOneClaimCanMovePendingDeliveryToSending() {
        Instant now = Instant.parse("2026-12-13T10:00:00Z");
        SlackMessageDelivery delivery = SlackMessageDelivery.pending(
                "ticket:SUP-2042:urgent:v1",
                "C0123456789",
                "Ticket SUP-2042 is urgent",
                now);
        repository.saveAndFlush(delivery);

        int firstClaim = repository.claimPending(
                delivery.getId(), DeliveryStatus.PENDING, DeliveryStatus.SENDING, now);
        int secondClaim = repository.claimPending(
                delivery.getId(), DeliveryStatus.PENDING, DeliveryStatus.SENDING, now);

        assertEquals(1, firstClaim);
        assertEquals(0, secondClaim);
        SlackMessageDelivery loaded = repository.findById(delivery.getId()).orElseThrow();
        assertEquals(DeliveryStatus.SENDING, loaded.getStatus());
        assertEquals(1, loaded.getAttemptCount());
    }

    @Test
    void rejectsDuplicateIdempotencyKey() {
        Instant now = Instant.parse("2026-12-13T10:00:00Z");
        repository.saveAndFlush(SlackMessageDelivery.pending(
                "ticket:SUP-2043:urgent:v1", "C0123456789", "First payload", now));

        SlackMessageDelivery duplicate = SlackMessageDelivery.pending(
                "ticket:SUP-2043:urgent:v1", "C0123456789", "First payload", now);

        assertThrows(DataIntegrityViolationException.class,
                () -> repository.saveAndFlush(duplicate));
    }
}
```

Không chỉ mock repository rồi kết luận unique constraint hoạt động; kiểm tra constraint trên database thật trong integration test.

## 17. Chạy thử end-to-end

1. Khởi động PostgreSQL và tạo database `notifications`.
2. Chạy migration tạo bảng `slack_message_delivery`.
3. Export `SLACK_BOT_TOKEN`, `SLACK_CHANNEL_ID`, `DATABASE_URL` và credential database trong terminal local.
4. Khởi động Spring Boot.
5. Gửi request tới endpoint nội bộ bằng `curl` hoặc REST client.
6. Kiểm tra message xuất hiện trong channel Slack sandbox.
7. Truy vấn database bằng `idempotency_key` và xác nhận `status=SENT`.
8. Xác nhận `slack_channel_id` khớp channel đích và `message_ts` khớp message timestamp của Slack.
9. Gửi lại cùng idempotency key và xác minh ứng dụng không tạo delivery mới hoặc gửi message thứ hai.
10. Thử một channel ID không hợp lệ trong sandbox và xác minh lỗi được lưu đúng.

Ví dụ gọi endpoint:

```bash
curl -X POST http://localhost:8080/internal/slack-messages \
  -H 'Content-Type: application/json' \
  -d '{
    "idempotencyKey": "ticket:SUP-2041:urgent:v1",
    "channelId": "C0123456789",
    "text": "[URGENT] Ticket SUP-2041 cần được xử lý ngay."
  }'
```

Không dùng token thật trong command line nếu terminal history hoặc process list có thể bị người khác đọc. Trong môi trường có secret manager, inject token vào process bằng cơ chế secret của nền tảng.

## 18. Tiêu chí hoàn thành

Đánh dấu bài thực hành hoàn thành khi tất cả điều kiện sau đạt:

- [ ] Slack app có bot scope `chat:write` và bot đã vào channel thử nghiệm.
- [ ] Bot token được lấy từ environment/secret manager.
- [ ] `MethodsClient` được cấu hình bằng bot token.
- [ ] Sender gọi `chat.postMessage` với channel ID và text.
- [ ] Sender kiểm tra `response.isOk()`.
- [ ] Khi thành công, ứng dụng lưu `channel`, `ts` và thời điểm gửi.
- [ ] `message_ts` được lưu dạng chuỗi, không chuyển qua floating-point.
- [ ] Khi `ok:false`, lưu error code và không đánh dấu `SENT`.
- [ ] Khi kết quả POST chưa xác định, không retry mù; ghi `UNKNOWN`.
- [ ] `idempotency_key` ngăn duplicate delivery record.
- [ ] Unit test bao phủ success và `ok:false`.
- [ ] Unit test xác minh sender truyền lỗi transport lên orchestration để xử lý `UNKNOWN`.
- [ ] Persistence test xác minh timestamp và unique constraint.
- [ ] Một message thật được gửi trong Slack sandbox và đối chiếu với database.

## 19. Mở rộng sau bài tập

Khi luồng cơ bản hoạt động, có thể mở rộng theo các hướng:

- Dùng outbox worker để tách business transaction khỏi việc gọi Slack.
- Thêm `Retry-After`, exponential backoff và retry budget cho HTTP 429.
- Thêm `BLOCKED_CREDENTIAL` khi token bị thu hồi hoặc thiếu scope.
- Lưu response metadata đã làm sạch để điều tra lỗi.
- Dùng Block Kit để hiển thị ticket, mức độ ưu tiên và nút mở trang nội bộ.
- Lưu parent `message_ts` để gửi thread reply.
- Dùng `chat.update` để cập nhật message sau khi ticket được xử lý.
- Tách `SlackChatApi` interface khỏi SDK để mock và thay version dễ hơn.
- Resolve bot token theo workspace installation khi ứng dụng hỗ trợ nhiều workspace.

## 20. Những lỗi thường gặp khi thực hành

**Dùng tên channel thay vì ID.** Lấy channel ID từ workspace và lưu trong route configuration.

**Quên thêm bot vào channel.** Kiểm tra `not_in_channel` và mời bot vào channel thử nghiệm.

**Chỉ kiểm tra HTTP 200.** Luôn kiểm tra `response.isOk()` và `response.getError()`.

**Không lưu `ts`.** Sau khi gửi thành công, lưu cả `channel` và `ts` để có thể thao tác với message sau này.

**Chuyển `ts` thành số thực.** Lưu timestamp nguyên dạng chuỗi để tránh thay đổi giá trị.

**Ghi token vào database delivery hoặc log.** Credential thuộc installation store và secret manager; delivery record chỉ giữ dữ liệu cần cho audit.

**Giữ transaction mở trong khi gọi Slack.** Tạo delivery trước, gọi API ngoài transaction, rồi lưu kết quả trong transaction riêng.

**Retry mọi exception.** Phân biệt lỗi xác định, rate limit và kết quả chưa rõ; timeout sau POST có thể đã tạo message.

**Cho rằng unique idempotency key bảo đảm exactly-once ở Slack.** Nó ngăn duplicate record nội bộ; vẫn cần xử lý trạng thái `UNKNOWN` và reconciliation.

## Tài liệu tham khảo

- [Slack API: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack Java SDK: Web API basics](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Slack Java SDK: Reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)
- [Slack: Web API rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack: OAuth scopes](https://docs.slack.dev/reference/scopes/chat.write/)
- [Spring Data JPA reference](https://docs.spring.io/spring-data/jpa/reference/)
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/)
- [Testcontainers for Java](https://java.testcontainers.org/)

## Kết luận

Bài thực hành hoàn thành khi ứng dụng Java/Spring gọi được `chat.postMessage` bằng bot token, kiểm tra `ok`, lưu `channel` và `ts` nguyên dạng vào database, đồng thời ghi rõ lỗi khi Slack từ chối hoặc kết quả transport chưa xác định. Tách delivery record khỏi credential, dùng idempotency key cho sự kiện nghiệp vụ và không retry mù một POST có thể đã tạo message. Khi có cặp `channel_id` và `message_ts`, hệ thống đã có nền tảng để tra cứu message, gửi thread reply và quản lý vòng đời thông báo tiếp theo.
