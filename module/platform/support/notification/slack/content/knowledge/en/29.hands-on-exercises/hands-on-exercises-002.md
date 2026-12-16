# Hands-On: Sending and Persisting `chat.postMessage` Results with the Java Slack SDK

In this hands-on exercise, you will build a flow that sends Slack notifications using the Java Slack SDK and stores the returned result in PostgreSQL. When a send succeeds, the application must retain the `channel` and `ts` returned by Slack so it can look up the message, post thread replies, or update the message later. When a send fails, the application must store an appropriate error code and status so operators know whether to fix configuration, permissions, or retry.

This lesson belongs to the **Hands-On Exercises** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module teaches how to build a Slack notification system for Java/Spring applications using Incoming Webhooks, Web API, Slack SDK, and Block Kit; covering channel or thread routing, token protection, rate-limit handling, retries, delivery errors, and testing. This exercise focuses on the `chat.postMessage` Web API, the Java Slack SDK, persisting delivery results, and end-to-end send-path testing.

When finished, you will have a service that accepts a notification command, sends a message to the configured channel, inspects the Slack response, persists `channel_id`, `message_ts`, content, and delivery status to the database, and includes tests proving that both successful messages and errors are handled properly.

## 1. Scenario and Expected Outcomes

Suppose a Spring Boot application needs to send an alert when a support ticket transitions to `URGENT`. The business service creates a notification command containing the ticket ID, title, and target channel. The Slack sender calls `chat.postMessage` using a bot token.

When Slack accepts the message, the API returns a response with `ok: true`, `channel`, and `ts`. The application stores these values alongside the delivery record. `ts` is a string timestamp issued by Slack; it must be kept verbatim as a string and never parsed as a `double` or `float` because that can lose precision.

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

**Minimum exercise deliverables:**

- A Slack bot with permission to post messages to a test channel.
- A `SlackMessageSender` using `MethodsClient` from the Slack Java SDK.
- A database table storing deliveries and Slack results.
- An internal API or use case invoking the sender.
- Unit tests for successful responses, `ok:false`, and transport failures.
- A test run in a Slack sandbox where the message can be located again using the stored `channel_id` and `message_ts`.

## 2. Preparing the Slack App and Test Workspace

Create or select a Slack app for the development environment. Under **OAuth & Permissions**, add the bot token scope:

- `chat:write`: allows the bot to send messages with `chat.postMessage`.

Install or reinstall the app into the workspace to grant the new scope. Add the bot to the test channel and obtain the channel ID from Slack. Use a channel ID such as `C0123456789` in configuration; do not use a name like `#support-alerts` as a long-term storage or routing key.

Store the bot token in a secret manager or the `SLACK_BOT_TOKEN` environment variable. Bot tokens typically start with `xoxb-`; never commit tokens to Git, and never paste tokens into source code, logs, or a Git-tracked `.env` file.

Example environment variables for a local environment:

```text
SLACK_BOT_TOKEN=<bot-token-from-your-workspace>
SLACK_CHANNEL_ID=C0123456789
```

In a private channel, the bot must be invited to the channel. If Slack returns `not_in_channel`, verify membership and invite the bot to the right channel before retrying. If Slack returns `missing_scope`, check the scopes and reinstall the app so the token receives the updated permissions.

## 3. Creating the Spring Boot Project

Environment requirements:

- JDK 17 or higher.
- Maven 3.9 or higher, or Maven Wrapper.
- Spring Boot 3.x.
- PostgreSQL 15 or higher, or an equivalent database supporting transactions and unique constraints.
- A Slack sandbox workspace and test channel.

Add the Slack Java SDK and Spring Data JPA dependencies. Use the same version for all Slack SDK modules across the project. The version below is an example you can pin in `pom.xml`; when upgrading, check the Java SDK Reference and release notes to pick a version compatible with your project.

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

If the project already uses a Spring Boot parent/BOM, you do not need to specify versions for the Spring Boot starters. Do not mix different Slack SDK versions across `slack-api-client`, `bolt`, and other SDK modules if the project uses them together.

## 4. Configuring the Token and Channel

Add configuration to `application.yml`:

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

`ddl-auto: validate` requires the schema to already exist via a migration tool such as Flyway or Liquibase. In this exercise, you can create the table using the SQL in the next section. Do not use `ddl-auto: create` in environments with data you need to keep.

Declare the properties:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "slack")
public record SlackProperties(
        String botToken,
        String defaultChannelId) {
}
```

Register `@ConfigurationPropertiesScan` on the application class or use `@EnableConfigurationProperties(SlackProperties.class)`.

Create `MethodsClient`:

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

Do not expose the token via configuration endpoints or the actuator environment. The bean keeps the token in memory only to create the API client; do not log the properties object because it holds the secret.

## 5. Designing the Delivery Result Table

Create the `slack_message_delivery` table to store one delivery per notification command and recipient. `idempotency_key` prevents the same business event from creating multiple delivery records when internal requests are retried.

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

Key columns:

| Column | Purpose |
|---|---|
| `id` | Internal delivery ID |
| `idempotency_key` | Unique key of the business notification |
| `channel_id` | Target channel requested by the application |
| `message_text` | Content prepared for sending |
| `status` | Internal delivery status |
| `attempt_count` | Number of times the sender attempted to call Slack |
| `slack_channel_id` | Channel ID confirmed by Slack in the response |
| `message_ts` | Message timestamp issued by Slack, stored as a string |
| `slack_error` | Error code when Slack rejects the request |
| `http_status` | HTTP status if provided by the transport |
| `sent_at` | Timestamp when the application confirmed successful delivery |

Do not use a floating-point type for `message_ts`. A Slack timestamp has a fractional part and serves as the message identifier; store it verbatim for use as `thread_ts` or as a parameter to `chat.update`/`chat.delete` when needed.

## 6. Creating the Entity and Repository

Minimal entity for the exercise:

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

Place `DeliveryStatus` and `SlackMessageDelivery` in two separate Java files because both are public top-level types. In a real project, add constructors, setters/accessors, or Lombok according to the repository's conventions. Do not expose `botToken` on the delivery entity; tokens belong to the installation or credential store, not individual messages.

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

## 7. Writing the Sender Calling `chat.postMessage`

`MethodsClient.chatPostMessage` creates a request to the Slack Web API. Pass the channel ID and text; if the response has `ok:true`, extract `channel` and `ts` from the response. Do not treat HTTP 200 as sufficient because Slack can return `ok:false` in the body.

```java
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;

public interface SlackChatApi {
    ChatPostMessageResponse postMessage(String channelId, String text)
            throws IOException, SlackApiException;
}
```

Adapter calling the SDK:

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

The sender checks the response and translates it into a domain result:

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

Place `SlackPostResult` and `SlackMessageSender` in separate Java files; apply the same rule to public interfaces, adapters, and exceptions in the other examples.

`SlackMessageRejectedException` is a domain exception you create containing the sanitized error code, without any token or request headers:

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

`SlackApiException` represents an HTTP/API transport failure that the SDK could not parse as a normal response; `IOException` represents an I/O failure. For POST requests with side effects, timeouts or dropped responses after sending can leave the outcome uncertain. Do not automatically resend the message right away without knowing whether Slack has already created it.

## 8. Persisting the Delivery Result to the Database

Important rule: never hold a database transaction open while waiting on an HTTP request to Slack. Persist the delivery first, perform the HTTP call outside any transaction, and then persist the response in a separate transaction.

Simple flow for the exercise:

1. Create a `PENDING` delivery with a unique `idempotency_key`.
2. Claim the delivery with a conditional update requiring `status=PENDING`; only the winning worker transitions to `SENDING` and increments `attempt_count`.
3. Call `SlackMessageSender.post(...)`.
4. When receiving `ok:true`, save `slack_channel_id`, `message_ts`, `sent_at`, and status `SENT`.
5. When Slack returns `ok:false`, save the error code and status `FAILED`.
6. On a timeout or I/O failure where it is uncertain whether the request reached Slack, save `UNKNOWN` for reconciliation.

Orchestration service example:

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

Public types such as `NotificationCommand`, `SlackNotificationService`, and `SlackDeliveryStateService` go in separate Java files named after each type. `SlackDeliveryStateService` in the next section is a separate bean, so `@Transactional` public methods are invoked through the Spring proxy. Do not place transactional methods in the same bean and call them internally, because self-invocation bypasses the default transaction proxy.

In the example, `IOException`, `SlackApiException`, and responses missing metadata are transitioned to `UNKNOWN` to prevent blind retries. In a production system, classify `SlackApiException` by HTTP status and response metadata: configuration/4xx errors can become `FAILED`, HTTP 429 can become `RETRY` per `Retry-After`, and timeouts or 5xx after a POST can be `UNKNOWN`. This exercise focuses on persisting outcomes; a full retry policy can be extended in the delivery reliability lesson.

## 9. Creating a Delivery State Service with Explicit Transactions

To avoid self-invocation, separate database update operations:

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

With JPA managed entities, you do not strictly need to call `save` after every field mutation within a transaction; dirty checking writes changes upon commit. In the exercise, you may keep explicit `save` calls if team conventions require them.

## 10. Creating an Internal API for Testing

This API is intended only for development environments or must be protected by internal authentication. Do not expose a public endpoint allowing users to arbitrarily send messages to any channel.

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

Place `SendSlackMessageRequest` and `SlackMessageController` in separate Java files. Likewise, place every public top-level type in the earlier examples in a file matching its class/record/interface name.

In production, validate `idempotencyKey`, bound `text` length, authenticate the caller, check that the channel is in the tenant's allowlist, and prevent callers from picking arbitrary installations or tokens. This example calls the sender synchronously and returns HTTP 200 with the delivery ID; if moved to an asynchronous queue, it can return HTTP 202 immediately after persisting the command.

Example local request:

```http
POST /internal/slack-messages HTTP/1.1
Content-Type: application/json

{
  "idempotencyKey": "ticket:SUP-2041:urgent:v1",
  "channelId": "C0123456789",
  "text": "[URGENT] Ticket SUP-2041 needs immediate attention."
}
```

## 11. Storing and Querying the Results

After a successful send, the database should hold a record similar to:

| Field | Example |
|---|---|
| `id` | `a1f5...` |
| `idempotency_key` | `ticket:SUP-2041:urgent:v1` |
| `channel_id` | `C0123456789` |
| `status` | `SENT` |
| `attempt_count` | `1` |
| `slack_channel_id` | `C0123456789` |
| `message_ts` | `1765612345.000200` |
| `slack_error` | `NULL` |
| `sent_at` | timestamp of successful delivery |

Query the record:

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

Look up the message in Slack using the stored channel and timestamp. `channel_id` is the conversation where the message was created; `message_ts` identifies the message within that conversation. This pair is also the data required if you later want to reply in a thread using `thread_ts = message_ts`.

Do not treat `ts` as Java epoch milliseconds. It is a string-encoded Slack message timestamp; you may parse it as `BigDecimal` only when sorting or performing calculations, while always keeping the original string for subsequent API calls.

## 12. Handling Delivery Failures

`chat.postMessage` can fail at multiple layers. For Slack JSON responses, check `isOk()` and `getError()`.

| Error/situation | Handling approach |
|---|---|
| `ok:true` | Save `channel` and `ts`; mark `SENT` |
| `not_in_channel` | Add the bot to the channel or fix routing; do not retry continuously |
| `channel_not_found` | Check the channel ID, workspace, and installation |
| `missing_scope` | Add `chat:write`, reinstall the app, and update credentials |
| `invalid_auth` / `token_revoked` | Check credentials/installation; stop retrying for the invalid token |
| HTTP 429 | Respect `Retry-After`; reschedule instead of sleeping on the request thread |
| Timeout after sending request | Mark `UNKNOWN` and reconcile before replaying |
| HTTP 5xx after POST | Outcome may be unclear; apply reconciliation or a controlled retry policy |

Do not log bot tokens, webhook URLs, or full request headers. Log the delivery ID, permitted channel ID, method, error code, HTTP status, and correlation ID. If the message content contains sensitive data, log only a hash or appropriate metadata.

## 13. Do Not Confuse Internal Idempotency with Exactly-Once Delivery

A unique `idempotency_key` prevents the application from creating two delivery records for the same business event. It does not by itself guarantee that Slack creates only one message.

For example, Slack may receive the request and create the message, but the response is lost before the application saves `channel` and `ts`. The database may still be in `SENDING` or `UNKNOWN`. If a worker immediately resends, Slack may create a second message. This is why `UNKNOWN` must be distinguished from `FAILED`.

When encountering an uncertain outcome:

1. Keep the delivery in `UNKNOWN` and record the timestamp, request correlation ID, and attempt.
2. Do not immediately retry as you would for a pre-send connection error.
3. Reconcile according to your application workflow, for instance by checking channel history over a time window if the app has sufficient scopes and read permissions.
4. If the message is confirmed to exist, update to `SENT` with the found channel/ts.
5. If there is evidence the request was never processed by Slack, allow a retry per policy.
6. If it cannot be determined, escalate to manual review or controlled retry based on criticality.

If using `client_msg_id` when supported by the method/SDK version, treat it as an additional deduplication signal and verify Slack's actual behavior; do not replace the application's unique constraints, outbox, or reconciliation.

In the orchestration above, the unique constraint prevents creating two delivery records for the same key; `claimPending` uses a conditional update so only one worker can transition a record from `PENDING` to `SENDING`. These two mechanisms protect the application layer against duplicate requests and concurrent processing. They still cannot guarantee exactly-once delivery on Slack's side if the response is lost after Slack has already created the message.

In production, add a lease or `locked_until` for the `SENDING` state to recover jobs when a process crashes. Only reclaim after the lease expires and apply reconciliation if the previous request may have reached Slack; do not immediately reset stale `SENDING` rows back to `PENDING`.

## 14. Adding a Thread Reply After Saving the Message Timestamp

Once you have `message_ts`, the application can post replies into the thread using `thread_ts`:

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

`parentMessageTs` is the stored `message_ts` of the parent message, not the current machine timestamp. Replies also have their own `ts`; if you need to store the full thread, create a delivery record for each reply and preserve the parent-child relationship.

## 15. Testing the Sender with JUnit and Mockito

Unit tests do not need to call real Slack. Mock the application's `SlackChatApi` interface to verify that the sender handles responses correctly. The `SlackSdkChatApi` adapter is responsible for calling `MethodsClient`; you can test the adapter separately using contract tests with a mock HTTP server or a smoke test in a sandbox workspace.

Example test structure for the success, rejection, and transport failure paths:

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

Because the test mocks `SlackChatApi`, internal overload signatures do not depend on the Slack SDK's builder functions. If the SDK changes `MethodsClient` signatures during a version upgrade, only the `SlackSdkChatApi` adapter needs to be updated and retested.

## 16. Testing Persistence and Idempotency

Use `@DataJpaTest` with PostgreSQL Testcontainers to verify unique constraints and timestamp round-tripping. Minimum assertions:

- A new delivery is saved in `PENDING`.
- After `claimPending`, status transitions to `SENDING` and `attempt_count` increments by one.
- After `markSent`, `status=SENT`, `slack_channel_id`, and `message_ts` are stored verbatim.
- `message_ts` is read back as the exact original string.
- Two deliveries with the same `idempotency_key` cannot create two records.
- When two workers claim the same `PENDING` delivery, only one worker receives a successful claim result.
- `FAILED` preserves the error code.
- `UNKNOWN` is not treated as definitively `SENT` or `FAILED`.

Timestamp assertion example:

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

Do not just mock the repository and conclude the unique constraint works; verify the constraint against a real database in an integration test.

## 17. End-to-End Verification Run

1. Start PostgreSQL and create the `notifications` database.
2. Run the migration creating the `slack_message_delivery` table.
3. Export `SLACK_BOT_TOKEN`, `SLACK_CHANNEL_ID`, `DATABASE_URL`, and database credentials in your local terminal.
4. Start Spring Boot.
5. Send a request to the internal endpoint using `curl` or a REST client.
6. Verify the message appears in the sandbox Slack channel.
7. Query the database by `idempotency_key` and confirm `status=SENT`.
8. Verify `slack_channel_id` matches the target channel and `message_ts` matches Slack's message timestamp.
9. Resend the same idempotency key and verify the application neither creates a new delivery nor sends a second message.
10. Try an invalid channel ID in the sandbox and verify the error is stored accurately.

Example endpoint call:

```bash
curl -X POST http://localhost:8080/internal/slack-messages \
  -H 'Content-Type: application/json' \
  -d '{
    "idempotencyKey": "ticket:SUP-2041:urgent:v1",
    "channelId": "C0123456789",
    "text": "[URGENT] Ticket SUP-2041 needs immediate attention."
  }'
```

Do not pass a real token on the command line if terminal history or process lists can be read by others. In environments with a secret manager, inject the token into the process via the platform's secret mechanism.

## 18. Completion Criteria

Mark the exercise complete when all of the following conditions are met:

- [ ] The Slack app has the `chat:write` bot scope and the bot has joined the test channel.
- [ ] The bot token is retrieved from an environment variable or secret manager.
- [ ] `MethodsClient` is configured with the bot token.
- [ ] The sender calls `chat.postMessage` with channel ID and text.
- [ ] The sender checks `response.isOk()`.
- [ ] On success, the application stores `channel`, `ts`, and the sent timestamp.
- [ ] `message_ts` is stored as a string without floating-point conversion.
- [ ] When `ok:false`, the error code is stored and the record is not marked `SENT`.
- [ ] When the POST outcome is uncertain, there is no blind retry; `UNKNOWN` is recorded.
- [ ] `idempotency_key` prevents duplicate delivery records.
- [ ] Unit tests cover success and `ok:false`.
- [ ] Unit tests verify the sender propagates transport errors to orchestration for `UNKNOWN` handling.
- [ ] Persistence tests verify timestamps and the unique constraint.
- [ ] A real message is sent in the Slack sandbox and cross-checked with the database.

## 19. Post-Exercise Extensions

Once the basic flow works, you can extend it in these directions:

- Use an outbox worker to decouple the business transaction from calling Slack.
- Add `Retry-After`, exponential backoff, and retry budgets for HTTP 429.
- Add `BLOCKED_CREDENTIAL` when a token is revoked or missing scopes.
- Persist sanitized response metadata for error investigation.
- Use Block Kit to display the ticket, priority, and a button opening an internal page.
- Store parent `message_ts` to send thread replies.
- Use `chat.update` to update the message after the ticket is handled.
- Separate a `SlackChatApi` interface from the SDK to make mocking and version upgrades easier.
- Resolve the bot token by workspace installation when the application supports multiple workspaces.

## 20. Common Pitfalls During Practice

**Using channel names instead of IDs.** Retrieve the channel ID from the workspace and store it in route configuration.

**Forgetting to add the bot to the channel.** Check for `not_in_channel` and invite the bot to the test channel.

**Checking only HTTP 200.** Always inspect `response.isOk()` and `response.getError()`.

**Not saving `ts`.** After a successful send, store both `channel` and `ts` so you can operate on the message later.

**Converting `ts` to a floating-point number.** Store the timestamp verbatim as a string to avoid altering its value.

**Writing tokens into the delivery database or logs.** Credentials belong to the installation store and secret manager; delivery records should only hold data needed for auditing.

**Holding transactions open while calling Slack.** Create the delivery first, call the API outside the transaction, and then persist the result in a separate transaction.

**Retrying every exception.** Distinguish deterministic errors, rate limits, and uncertain outcomes; a timeout after POST may have already created the message.

**Assuming a unique idempotency key guarantees exactly-once delivery in Slack.** It prevents internal duplicate records; you still need `UNKNOWN` handling and reconciliation.

## References

- [Slack API: `chat.postMessage`](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack Java SDK: Web API basics](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
- [Slack Java SDK: Reference](https://docs.slack.dev/tools/java-slack-sdk/reference/)
- [Slack: Web API rate limits](https://docs.slack.dev/apis/web-api/rate-limits/)
- [Slack: OAuth scopes](https://docs.slack.dev/reference/scopes/chat.write/)
- [Spring Data JPA reference](https://docs.spring.io/spring-data/jpa/reference/)
- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/)
- [Testcontainers for Java](https://java.testcontainers.org/)

## Conclusion

The exercise is complete when the Java/Spring application successfully calls `chat.postMessage` with a bot token, checks `ok`, persists `channel` and `ts` verbatim to the database, and clearly records errors when Slack rejects a request or the transport outcome is uncertain. Separate delivery records from credentials, use an idempotency key for business events, and never blindly retry a POST that may have already created a message. Once you have the `(channel_id, message_ts)` pair, the system has the foundation to look up messages, send thread replies, and manage the subsequent notification lifecycle.
