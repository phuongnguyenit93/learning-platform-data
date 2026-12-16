# Slack, SlackConfig, and Object Reuse Scope

When integrating Slack into a Java/Spring application, SDK objects should be organized according to an appropriate lifecycle. A notification-sending request exists only for a single call, whereas HTTP configuration, network connections, and clients bound to a bot token are typically reused throughout the application's runtime.

The Java Slack SDK provides the **Slack** class as the client initialization entry point, **SlackConfig** to adjust shared configuration, and **MethodsClient** to call the Slack Web API using a specific credential. Understanding the exact role and reuse scope of each object helps avoid creating excessive connections, avoid mixing tokens across workspaces, and keep configuration consistent in a Spring application.

## 1. Core Components of the Java Slack SDK

A notification integration typically works with the following objects:

| Component | Role | Recommended Lifecycle |
|---|---|---|
| **Slack** | Primary entry point for creating SDK clients | One shared instance for the application's configuration |
| **SlackConfig** | Configures endpoints, HTTP transport, and SDK behavior | Initialized at application startup, then kept stable |
| **MethodsClient** | Client for calling the Web API with a supplied token | Reused per token/workspace |
| Request object or request builder | Describes parameters for a single API call | Created fresh for each call |
| Response object | Result of a single API call | Handled within the scope of that call |
| Token | Credential identifying the principal and API permissions | Retrieved from a secret store; never logged or shared arbitrarily |

**Slack** is neither a bot user nor a token. It is the SDK's façade class. When calling the API, the application obtains a **MethodsClient** from the Slack instance and passes the corresponding bot token.

**SlackConfig** describes how the SDK operates at the client level, such as HTTP configuration or endpoints. It does not replace OAuth scopes, grant permissions to the bot, or turn a user token into a bot token.

**MethodsClient** represents the ability to call the Web API with a specific credential. If two workspaces use two different bot tokens, two separate clients must be maintained so requests do not go to the wrong workspace.

## 2. Initializing the Dependency and Slack Instance

With Maven, the application can add the Java Slack SDK client module:

~~~xml
<dependency>
    <groupId>com.slack.api</groupId>
    <artifactId>slack-api-client</artifactId>
    <version>1.x.y</version>
</dependency>
~~~

Manage the SDK version centrally in a Maven property or dependency management so modules use the same compatible version. Do not declare different versions for Slack modules within the same application.

Create the Slack instance once in the application configuration. Example:

~~~java
import com.slack.api.Slack;
import com.slack.api.SlackConfig;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SlackSdkConfiguration {

    @Bean
    public Slack slack() {
        SlackConfig config = new SlackConfig();

        // Disable pretty response logging in application environments.
        config.setPrettyResponseLoggingEnabled(false);

        return Slack.getInstance(config);
    }
}
~~~

This example uses the configuration API of the Java Slack SDK. Available options and how HTTP transport is configured may vary depending on the SDK version in use; check the API of the exact version in dependency management.

In a Spring application, beans default to singleton scope. Consequently, services can share the Slack instance instead of creating an instance in every method or on every incoming HTTP request to the application.

Avoid calling **Slack.getInstance()** repeatedly on every notification send. Creating a new client per request can increase the number of HTTP objects, reduce connection pooling effectiveness, and scatter configuration.

## 3. SlackConfig Manages Shared Configuration

**SlackConfig** is where SDK behavior and the HTTP communication layer are tuned. Common configuration groups include:

- Endpoints for the Slack Web API and related services.
- The HTTP client or transport used by the SDK.
- Timeouts and connection settings.
- Proxy or specialized network environment settings.
- Response logging behavior and response data handling.
- Compatibility or retry options supported by the SDK version.

Not every SDK version has the same setter names or list of options. When you need to change a specific setting, check the Javadoc/API of the version pinned in the project.

Some configuration guidelines:

1. Initialize configuration once during startup.
2. Read environment values from Spring configuration or a secret/config provider.
3. Do not mutate the shared configuration object while requests are running.
4. Only change endpoints when there is a clear need, such as a test environment or an organization-approved proxy.
5. Disable verbose logging that could expose message content, metadata, or sensitive information in production.

**SlackConfig is not the place to store bot tokens.** Tokens should be managed separately and passed only to the client requiring authentication. This separation allows sharing transport configuration while keeping credentials isolated per workspace.

## 4. Creating and Reusing MethodsClient

Once you have a Slack instance, obtain a MethodsClient with a token:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
public MethodsClient slackMethods(
        Slack slack,
        @Value("${slack.bot-token}") String botToken
) {
    return slack.methods(botToken);
}
~~~

With a fixed workspace and bot token, the MethodsClient bean can be reused by notification-sending services. There is no need to create a new MethodsClient for each call to `chat.postMessage`, `conversations.open`, or `conversations.replies`.

Spring Boot configuration example:

~~~yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
~~~

The `SLACK_BOT_TOKEN` environment variable must be supplied by a secret manager or the runtime environment's secret management mechanism. Never place real tokens in `application.yml` committed to Git.

A service can receive MethodsClient via constructor injection:

~~~java
import com.slack.api.methods.MethodsClient;
import org.springframework.stereotype.Service;

@Service
public class SlackNotificationService {
    private final MethodsClient methods;

    public SlackNotificationService(MethodsClient methods) {
        this.methods = methods;
    }

    public void send(String channelId, String text) throws Exception {
        var response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack chat.postMessage failed: " + response.getError()
            );
        }
    }
}
~~~

The request builder is created for each call. The response is the result of that specific call. This organization lets multiple services share the client while keeping parameters for each request independent.

## 5. Reuse Scope of Each Object

A key point is distinguishing long-lived shared objects from objects belonging to a single call.

| Object | Should it be reused? | Reason |
|---|---|---|
| Slack instance | Yes | Holds shared SDK configuration and transport |
| SlackConfig | Yes, after initialization | Shared configuration; should not be dynamically modified while sending |
| MethodsClient | Yes, per token | Avoids repeated client initialization; credential is bound to the client |
| Request builder | No | Parameters must be constructed separately for each API call |
| Response object | No need to store as shared | Represents the result of a single request |
| Message content | Source data may be reused | But the final payload must be built per event |
| Bot token | Kept only within secret/client management scope | Never shared via logs or untrusted inputs |

Example of why you should not create a new client on every send:

~~~java
public void sendBad(String token, String channelId, String text)
        throws Exception {

    Slack slack = Slack.getInstance();
    MethodsClient methods = slack.methods(token);

    methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text)
    );
}
~~~

This approach ties client lifecycle to notification frequency. As traffic grows, the application can create many clients and make it difficult to control configuration, connections, and credentials.

Instead, inject a configured MethodsClient:

~~~java
public class SlackAlertService {
    private final MethodsClient methods;

    public SlackAlertService(MethodsClient methods) {
        this.methods = methods;
    }

    public void sendAlert(String channelId, String text) throws Exception {
        var response = methods.chatPostMessage(request -> request
            .channel(channelId)
            .text(text)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(response.getError());
        }
    }
}
~~~

Do not keep a shared request builder or mutable payload across multiple threads. Build a fresh request for each send so data from two alerts does not overwrite each other.

## 6. Isolating Clients by Workspace and Bot Token

A SaaS application or multi-tenant platform may send notifications to multiple Slack workspaces. Each app installation may issue a different bot token, tied to a separate workspace and bot user.

Do not use a single MethodsClient for all workspaces if workspaces have different tokens. Manage clients by verified installation identifier:

~~~text
Slack SDK configuration
        |
        v
Shared Slack instance
        |
        +-- Installation A -> MethodsClient A -> Bot token A
        |
        +-- Installation B -> MethodsClient B -> Bot token B
        |
        +-- Installation C -> MethodsClient C -> Bot token C
~~~

Example of a simple registry model:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class SlackMethodsClientRegistry {
    private final Slack slack;
    private final ConcurrentMap<String, MethodsClient> clients =
        new ConcurrentHashMap<>();

    public SlackMethodsClientRegistry(Slack slack) {
        this.slack = slack;
    }

    public MethodsClient getForInstallation(
            String installationId,
            String botToken
    ) {
        return clients.computeIfAbsent(
            installationId,
            ignored -> slack.methods(botToken)
        );
    }

    public void evict(String installationId) {
        clients.remove(installationId);
    }
}
~~~

This is an illustrative example of a registry keyed by installation ID. In a real application, the token must be fetched from a verified credential store by installation ID; never accept arbitrary tokens from user requests. Handle lifecycle events when the app is uninstalled, a token is revoked, or a token is rotated.

Do not use the token as the cache key unless necessary, because keys may appear in heap dumps or monitoring tools. Use a controlled installation ID or workspace/install identifier and protect the token value.

If a token changes, the old client may still hold the old token. After updating the secret, replace or evict the corresponding client so subsequent requests use the new credential. Do not mutate the credential on a client currently in use by concurrent requests if the SDK does not support that operation safely.

## 7. Managing HTTP Transport and Connections

The Slack SDK uses an HTTP transport to call APIs. Reusing configuration and clients helps leverage connection pooling, reduces connection setup overhead, and keeps timeouts consistent.

When customizing the HTTP client:

- Use a long-lived transport tied to the SDK configuration.
- Do not create a new HTTP client on every send.
- Set connect timeouts and read timeouts appropriate for the application's SLA.
- Configure proxies per environment if required by the system.
- Ensure the transport is managed and closed properly on application shutdown, following the guidance of the SDK/HTTP client in use.
- Do not change the Slack endpoint to untrusted URLs supplied by external requests.

If the application uses multiple integration types, such as Web API and Incoming Webhooks, keep clients and credentials clearly separated for each mechanism. MethodsClient uses a bot token to call the Web API; Incoming Webhooks send HTTP POST requests to a provisioned webhook URL. Do not pass a webhook URL into MethodsClient or use a bot token in place of a webhook URL.

## 8. Error Handling and Retries at the Service Layer

Reusing MethodsClient does not eliminate the requirement for error handling. Every API call must still inspect the response:

~~~java
var response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(text)
);

if (!response.isOk()) {
    String error = response.getError();

    // Classify the error according to application policy.
    // Do not log tokens or full credential-bearing requests.
    throw new IllegalStateException(
        "Slack message was not accepted: " + error
    );
}
~~~

Common errors should be classified:

| Error | Handling Direction |
|---|---|
| missing_scope | Check OAuth scopes and reinstall the app if necessary |
| not_in_channel | Check bot membership and target channel |
| channel_not_found | Check workspace, channel ID, and access permissions |
| invalid_auth or token_revoked | Check secret and token lifecycle |
| ratelimited / HTTP 429 | Honor Retry-After and throttle the queue |
| HTTP 5xx | Bounded retry with backoff and jitter |
| Timeout with unknown outcome | Reconcile before resending to reduce duplicate message risk |

Do not place an infinite retry loop inside every service method. Retry policy should be managed centrally at the notification-sending layer or queue to prevent multiple layers from retrying and multiplying requests.

If the SDK version has a rate-limit retry option, clarify whether the SDK retries automatically or the application retries itself. Avoid enabling multiple mechanisms simultaneously without understanding the total number of attempts. When Slack returns Retry-After, the retry timing must comply with Slack's limit.

## 9. Logging Configuration and Credential Protection

Useful diagnostic information includes the API method, workspace/install ID, channel ID, correlation ID, HTTP status, and Slack error code. These data points help identify root causes without logging tokens.

Do not log:

- Bot tokens or user tokens.
- Incoming Webhook URLs.
- Signing Secrets.
- Authorization headers.
- Payloads containing unnecessary personal data or sensitive content.

Do not enable pretty response logging in production without evaluating what data the SDK might write. Full request/response logs can contain notification contents, user information, or business data.

Use a wrapper class or service gateway to centralize sanitized logging, error classification, and retries. Business services simply call the send method and receive the appropriate result, without logging credentials themselves or implementing divergent retry policies.

## 10. Testing Client Lifecycle and Reuse

Testing can be conducted at three levels:

**Unit tests:** Mock the gateway or MethodsClient wrapper to verify that the service constructs requests with the correct channel and content and handles error responses. There is no need to call real Slack in unit tests.

**Spring context tests:** Verify that configuration creates the expected number of Slack and MethodsClient beans according to the chosen workspace model. For a single installation, the client should be managed as a shared bean.

**Integration tests:** Use a test Slack app and test workspace to call `auth.test`, send a test message, and verify bot identity. Do not run tests that send messages into production channels.

Cases to test:

1. Multiple services sending concurrently without sharing a request builder.
2. One Slack instance is reused across multiple calls.
3. MethodsClient always uses the right bot token for the corresponding installation.
4. A revoked token is classified as an authentication error.
5. When a token is rotated, the old client is replaced.
6. HTTP timeouts and rate limits do not create infinite retry loops.
7. Logs do not contain tokens or webhook URLs.
8. The application shuts down cleanly and releases HTTP resources per transport configuration.

## 11. Common Design Mistakes

| Practice | Consequence | Fix |
|---|---|---|
| Calling Slack.getInstance() on every request | Initialization and configuration become scattered | Create a shared Slack bean |
| Creating a new MethodsClient for each message | Increases client count and complicates lifecycle management | Reuse client per token |
| Using one MethodsClient across multiple workspaces | Requests may use the wrong credential | Isolate clients per installation |
| Sharing a request builder across threads | Request parameters can be overwritten | Create a new builder for each API call |
| Modifying SlackConfig during sends | Inconsistent client behavior | Configure once at startup |
| Logging tokens for debugging | Credentials may be exposed | Log installation ID and sanitized error codes |
| Updating a secret while keeping the old token client | Requests continue using the old credential | Evict/recreate client per installation |
| Retrying at multiple layers | Request count multiplies unexpectedly | Centralize retry policy in a single layer |

## 12. Implementation Guidelines in Java/Spring

In a single-workspace application, create one **Slack** bean, configure **SlackConfig** once, and create one **MethodsClient** from a securely injected bot token. Business services receive the client via constructor injection and create a separate request builder for each call.

In a multi-workspace application, the Slack instance and transport configuration can be shared, but MethodsClient must be separated per installation/token. When an app is uninstalled or a token is revoked/rotated, update the registry and remove the old client according to the defined lifecycle.

Keep SDK configuration stable, manage tokens separately, reuse clients appropriately, and inspect the response of every API call. This structure makes Slack integration easier to test, improves credential control, and reduces connection creation overhead when the system sends high volumes of notifications.

## 13. Official References

- [Java Slack SDK](https://slack.dev/java-slack-sdk/)
- [Java Slack SDK API documentation](https://javadoc.io/doc/com.slack.api/slack-api-client/latest/index.html)
- [Slack Web API methods](https://docs.slack.dev/reference/methods/)
- [Slack API authentication](https://docs.slack.dev/authentication/)
