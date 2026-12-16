# Configuring Beans for the Slack Client and Notification Adapter

In a Java/Spring application, business logic should not create a Slack client on its own or call the Slack Web API directly in multiple places. Configure the client once in the Spring context, then provide a notification-sending adapter through an application interface. This organization keeps bot token management centralized, allows testing business logic independently of Slack, and lets you change how messages are sent without modifying the services that emit events.

With `SUPPORT_NOTIFICATION_SLACK`, the adapter can use the Slack Java SDK to send messages to a routed channel. Spring manages the bean lifecycle; runtime configuration supplies credentials; the adapter translates business requests into `chat.postMessage` calls and converts Slack errors into application errors.

## 1. Separating Configuration, Client, and Adapter

A clean separation of responsibilities consists of three parts:

| Component | Responsibility |
| --- | --- |
| `SlackProperties` | Reads and validates Slack configuration from application properties or environment |
| `SlackClientConfiguration` | Creates the `MethodsClient` bean used to call the Slack Web API |
| `SlackNotificationAdapter` | Implements the application's notification-sending interface, builds requests, and handles responses |

The sending flow can be visualized as follows:

```mermaid
flowchart LR
    A[Business service] --> B[NotificationSender]
    B --> C[SlackNotificationAdapter]
    C --> D[MethodsClient bean]
    D --> E[Slack Web API]
    E --> F[Slack channel]
    G[Environment / Secret Manager] --> H[SlackProperties]
    H --> D
```

The business service only knows about the `NotificationSender` interface and notification data. It does not need to know about the bot token, the Slack SDK, or how requests are built. The adapter is the external integration boundary and is responsible for translating between the application model and Slack's API.

## 2. Declaring Runtime Configuration

Do not hard-code bot tokens in Java, `application.yml`, or committed files. Put placeholders in Spring configuration and load the real values from the environment or the deployment platform's secret manager.

Example `application.yml`:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
  default-channel: ${SLACK_DEFAULT_CHANNEL:}
```

`SLACK_BOT_TOKEN` is the bot token of the Slack app installed in the workspace and granted the required scopes, such as `chat:write` for posting messages. `SLACK_DEFAULT_CHANNEL` is only an optional setting; in a system with event-based routing, the channel ID should be provided in the notification object after the resolver selects the destination.

Create a configuration class with input validation:

```java
package com.example.notification.slack;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "slack")
public record SlackProperties(
    @NotBlank String botToken,
    String defaultChannel
) {}
```

With Spring Boot 3, the example uses `jakarta.validation`. If the project does not yet have a validation starter, add the corresponding validation dependency or validate the configuration manually at startup. `@NotBlank` helps the application fail fast when the bot token is missing instead of waiting until the first send attempt to discover it.

If the organization uses a secret manager, integrate the secret manager into Spring configuration so that the `SLACK_BOT_TOKEN` value is provided when the application starts. Do not print the entire `SlackProperties` object to logs because the object contains credentials.

## 3. Creating the `MethodsClient` Bean

The Slack Java SDK provides `Slack` to create a client for the Web API. The `MethodsClient` bean can be declared in a `@Configuration` class:

```java
package com.example.notification.slack;

import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(SlackProperties.class)
public class SlackClientConfiguration {

    @Bean
    MethodsClient slackMethodsClient(SlackProperties properties) {
        return Slack.getInstance().methods(properties.botToken());
    }
}
```

Spring creates the bean at startup and injects it into the adapter via constructor injection. As a result, services do not have to call `Slack.getInstance()` or read the environment themselves. If the application connects to multiple workspaces, design a registry/client provider keyed by installation or team ID to select the right token; do not use one shared bot token for all workspaces.

In an application connecting to a single workspace, one `MethodsClient` bean is usually sufficient for Web API calls. Keep the client in the Spring context rather than creating a new one for each notification. If you need to customize proxy settings, timeouts, or HTTP transport, check the configuration supported by the version of the Slack Java SDK in use and place it in the client configuration class; avoid creating additional clients on every send.

## 4. Defining the Application's Notification Interface

Do not let business classes depend directly on `MethodsClient`. Define a small interface tailored to the application's needs:

```java
package com.example.notification;

public interface NotificationSender {
    void send(NotificationMessage message);
}
```

The notification model contains the data to send, such as channel ID, content, and event ID for traceability:

```java
package com.example.notification;

public record NotificationMessage(
    String eventId,
    String channelId,
    String text
) {}
```

You can add severity, Block Kit blocks, thread timestamp, or metadata as needed. Keep this model in the domain/application layer and do not let it depend on Slack SDK request/response classes.

## 5. Implementing `SlackNotificationAdapter`

The adapter receives `MethodsClient` via constructor injection, converts `NotificationMessage` into a `chat.postMessage` request, and checks the API response as well. The Slack Web API can return a JSON response with `ok: false` even when the HTTP request succeeded; therefore, the absence of an exception is not enough to conclude that delivery succeeded.

```java
package com.example.notification.slack;

import com.example.notification.NotificationMessage;
import com.example.notification.NotificationSender;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import org.springframework.stereotype.Component;

import java.io.IOException;

@Component
public class SlackNotificationAdapter implements NotificationSender {

    private final MethodsClient methods;

    public SlackNotificationAdapter(MethodsClient methods) {
        this.methods = methods;
    }

    @Override
    public void send(NotificationMessage message) {
        try {
            ChatPostMessageResponse response = methods.chatPostMessage(request -> request
                .channel(message.channelId())
                .text(message.text())
            );

            if (!response.isOk()) {
                throw new SlackDeliveryException(
                    "Slack rejected notification: " + response.getError()
                );
            }
        } catch (IOException | SlackApiException exception) {
            throw new SlackDeliveryException(
                "Could not send notification to Slack",
                exception
            );
        }
    }
}
```

Application-specific exception:

```java
package com.example.notification.slack;

public class SlackDeliveryException extends RuntimeException {
    public SlackDeliveryException(String message) {
        super(message);
    }

    public SlackDeliveryException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

The illustrative package and class names should be adjusted to match the project structure. `MethodsClient.chatPostMessage` in the Slack Java SDK can throw `IOException` or `SlackApiException`; the response must also be checked with `isOk()`. Do not include the bot token or the full request containing credentials in the exception message.

## 6. Using the Adapter from a Business Service

The business service only injects the interface:

```java
package com.example.payment;

import com.example.notification.NotificationMessage;
import com.example.notification.NotificationSender;
import org.springframework.stereotype.Service;

@Service
public class PaymentAlertService {

    private final NotificationSender notificationSender;

    public PaymentAlertService(NotificationSender notificationSender) {
        this.notificationSender = notificationSender;
    }

    public void reportFailure(String eventId, String channelId, String paymentRef) {
        String text = "Payment failed. Reference code: " + paymentRef;
        notificationSender.send(new NotificationMessage(eventId, channelId, text));
    }
}
```

In a real application, `channelId` should come from a router that checks event type, environment, and severity. Do not accept an arbitrary channel from a public request and send directly to Slack. If `paymentRef` may contain sensitive data, mask it or replace it with an internal lookup code before putting it into the message.

Injecting the interface also makes it possible to swap the adapter in tests or when running locally. For example, a fake implementation can record notifications in test memory instead of calling real Slack.

## 7. Default Configuration and Channel Routing

If the system only sends one kind of notification to one channel, `defaultChannel` can be used as a fallback. However, for a system with multiple recipient groups, separate destination selection from the adapter:

```java
public interface NotificationRouteResolver {
    String resolveChannel(NotificationEvent event);
}
```

The orchestration service selects the channel before calling `NotificationSender`. The adapter only receives the selected channel ID. This avoids placing business logic about environment, severity, or service ownership inside the adapter.

If `defaultChannel` is used, verify that the value is non-empty before sending and do not silently fall back to the default channel for production alerts when the resolver fails. The case where no route exists should become an `UNROUTED` error that can be observed and handled according to its own policy.

## 8. Testing Beans and the Adapter Without Sending to Real Slack

You can test the configuration with a Spring context test and test the adapter by mocking `MethodsClient`. Example with Mockito:

```java
@ExtendWith(MockitoExtension.class)
class SlackNotificationAdapterTest {

    @Mock
    MethodsClient methods;

    @Test
    void rejectsApiResponseWhenSlackReturnsNotOk() throws Exception {
        ChatPostMessageResponse response = new ChatPostMessageResponse();
        response.setOk(false);
        response.setError("channel_not_found");

        when(methods.chatPostMessage(any(Function.class))).thenReturn(response);

        SlackNotificationAdapter adapter = new SlackNotificationAdapter(methods);
        NotificationMessage message = new NotificationMessage(
            "evt-100", "C_INVALID", "Test notification"
        );

        assertThrows(SlackDeliveryException.class, () -> adapter.send(message));
    }
}
```

The Mockito snippet above illustrates how to test the branch where the API returns `ok: false`; the generic type of `Function` and setter availability on the response depend on the Slack SDK version, so it may need adjustment to match the actual model or use a builder/constructor provided by the SDK. In addition, test a successful response, `IOException`, `SlackApiException`, and verify that the request uses the expected channel and text.

Configuration tests should verify:

- A missing `SLACK_BOT_TOKEN` prevents the Spring context from starting successfully.
- With a valid token, `MethodsClient` is created and injected into the adapter.
- There are no duplicate `NotificationSender` beans causing unexpected ambiguous injection.
- The adapter does not call Slack when tests only use a fake implementation.
- Logs and exceptions do not contain tokens or webhook URLs.

Integration tests must use a test workspace, a separate bot token, and a non-operational channel. Verify the `chat:write` permission, that the bot has joined the channel, and the `channel`/`ts` response fields if the application needs to store message identifiers.

## 9. Distinguishing Delivery Errors from Business Errors

The adapter should translate integration errors into `SlackDeliveryException`, but it should not decide the business status of the underlying operation itself. For example, Slack rejecting a message with `channel_not_found` does not mean the payment failed a second time; it means the notification step failed to deliver.

Two separate statuses should be tracked:

| Status | Example |
| --- | --- |
| Business outcome | `PAYMENT_FAILED`, `DEPLOYMENT_SUCCEEDED` |
| Slack delivery outcome | `PENDING`, `SLACK_ACCEPTED`, `RETRY_WAIT`, `REJECTED`, `UNKNOWN` |

For `429`, the delivery worker should read `Retry-After` and schedule a retry after the interval specified by Slack. For configuration errors such as missing scopes or an invalid channel, do not retry indefinitely. For timeouts, the outcome may be uncertain; use an event ID, an outbox, and a deduplication policy. These policies belong in the notification service or publisher, and should not be hidden inside a simple synchronous adapter.

If `send` is called directly inside a user request flow, Slack errors can affect latency or the business response. For alerts that do not need synchronous delivery, write the notification event to a transactional outbox/queue and let a worker invoke the adapter. That way, the business service does not have to wait for Slack and retries can be tracked independently.

## 10. Protecting Credentials and Bean Lifecycle

A bot token is a credential capable of posting messages according to its granted permissions. Apply the following principles:

- Load tokens from a secret manager or protected environment; do not commit tokens to Git.
- Do not log `SlackProperties`, `MethodsClient`, or requests containing tokens.
- Grant only the scopes required for the API methods the application uses.
- Configure tokens per workspace/installation if the application supports multiple workspaces.
- Establish a token revocation and rotation procedure; after updating a secret, ensure the client is recreated or updated according to the configuration mechanism supported by the application.
- Do not create a new client for each message; let Spring manage the bean and integration lifecycle.

The `MethodsClient` bean is configured from the token at startup. If the token changes at runtime, simply changing the secret in the environment will not necessarily make the existing bean pick up the new value automatically. You need an explicit client refresh/recreate mechanism or a rolling restart according to your deployment procedure.

## 11. When to Split into Multiple Adapters

Incoming Webhooks and the Slack Web API have different authentication, responses, and routing capabilities. If the application uses both, you can share a common `NotificationSender` interface while implementing separate adapters:

| Adapter | Suitable when |
| --- | --- |
| `SlackWebApiNotificationAdapter` | Dynamic routing is needed, or storing `channel`/`ts`, creating threads, or updating messages |
| `SlackWebhookNotificationAdapter` | The destination is fixed and only requires POSTing a payload to a webhook URL |

Do not cram both mechanisms into a single class with many configuration-checking branches. A shared interface keeps the business layer independent of transport, while each adapter handles its own responses, errors, and credentials properly. If both adapters are registered as `NotificationSender` beans, select the implementation with `@Qualifier`, `@Primary`, or conditional configuration to avoid errors from multiple beans of the same type.

## 12. Integration Checklist

- [ ] `SlackProperties` binds the configuration prefix and validates required tokens.
- [ ] Bot token is loaded from a secret manager or environment, not stored in source control.
- [ ] `MethodsClient` is created as a Spring bean and injected via constructor.
- [ ] The adapter implements the application interface and checks `response.isOk()`.
- [ ] `IOException`, `SlackApiException`, and API-level errors are translated into clear integration errors.
- [ ] Channel ID is selected and verified by a resolver before sending.
- [ ] Business status is separated from Slack delivery status.
- [ ] Retries, rate limits, timeouts, and outbox handling are managed at the appropriate orchestration layer.
- [ ] Unit tests use mocks; integration tests use a test workspace and channel.
- [ ] Logs do not contain bot tokens, signing secrets, or Incoming Webhook URLs.

By configuring `MethodsClient` as a bean and placing Slack calls behind an adapter implementing an application interface, Spring Boot manages credentials and client lifecycle while business logic remains decoupled from the Slack SDK. This design creates a central point for testing, routing, error observability, and extending to Incoming Webhooks when needed.
