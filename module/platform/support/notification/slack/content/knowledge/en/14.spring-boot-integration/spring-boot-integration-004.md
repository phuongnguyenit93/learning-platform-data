# Configuration Validation and Detecting Missing Permissions or Destinations

A Slack integration in a Java/Spring application can start up successfully and still fail to send notifications. Common causes include missing tokens or webhook URLs in configuration, wrong channel IDs, the bot not being invited to the channel, ungranted OAuth scopes, or revoked credentials.

To catch these errors early, checks are needed at multiple points: when the application binds configuration, before selecting a destination, and when Slack returns an API result. Each validation layer has a different job. Bean Validation catches missing or malformed local configuration; the Slack API confirms the actual credentials and permissions; send-time response handling detects membership, channel, and permission changes after the application is already running.

This lesson is scoped to a Slack notification system for Java/Spring using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit. The goal is to make configuration errors, missing permissions, and missing destinations clearly detectable, traceable, and free of spurious retries or misleading alerts.

## 1. Distinguishing Three Validation Layers

No single check proves the entire Slack integration is ready. Split validation into three layers:

| Layer | What does it check? | Example errors detected |
|---|---|---|
| Local configuration | Are configuration values present and structurally valid? | Missing bot token, blank webhook URL, invalid mode |
| Checking against Slack | Which workspace do credentials belong to; is the app installed with required permissions? | Revoked token, wrong workspace, missing scope |
| Send-time checking | Does the specific destination still exist and can the bot post to it? | Invalid channel ID, bot not in channel, archived channel |

These layers complement each other:

- A non-empty token can still be invalid.
- A successful `auth.test` only confirms the token can authenticate and identifies the workspace/identity; it does not prove the token has `chat:write`.
- An app with `chat:write` still cannot post to a private channel if the bot has not been invited.
- A syntactically valid channel ID may belong to another workspace or reference a deleted channel.
- A properly formatted webhook URL may have been revoked.

Therefore, do not mark the integration as ready merely because Spring bound the properties or because a token has a value.

## 2. Organizing Configuration by Delivery Method

The application may use the Web API or Incoming Webhooks. These two mechanisms require different credentials and destinations.

| Configuration | Web API | Incoming Webhooks |
|---|---|---|
| Credential | Bot token | Webhook URL |
| Primary permission | Bot scopes such as `chat:write` | `incoming-webhook` scope granted at app installation |
| Destination | Channel/conversation ID passed in the request | Channel selected when creating the webhook |
| Multi-channel routing | Can use the same bot token across channels the bot is permitted to access | Usually requires a separate webhook per channel |
| Token verification | `auth.test` and functional API calls | No bot token in the webhook send flow |
| Destination verification | Verify channel ID and membership | Match URL against the associated channel |

Do not force the application to configure both credential types if only one method is used. You can use a `mode` property to choose the transport and validate only the fields belonging to that transport.

Example `application.yml`:

~~~yaml
app:
  slack:
    mode: WEB_API
    web-api:
      bot-token: ${SLACK_BOT_TOKEN:}
      default-channel-id: ${SLACK_ALERT_CHANNEL_ID:}
    incoming-webhook:
      url: ${SLACK_INCOMING_WEBHOOK_URL:}
~~~

In this example, the mode is `WEB_API`, so the bot token and channel ID must have values. The webhook URL can remain blank. When switching mode to `INCOMING_WEBHOOK`, the webhook URL must be configured and the Web API fields are no longer required.

Placeholders with empty defaults let Spring initiate property binding so Bean Validation can emit intentional errors. Real tokens and URLs must be supplied from a secret manager, environment variables, or a secure configuration management platform; do not commit credentials to the repository.

## 3. Using ConfigurationProperties and Bean Validation

Spring Boot supports grouping configuration into a single class instead of scattering `@Value` lookups. Combine `@ConfigurationProperties`, `@Validated`, and Jakarta Bean Validation to fail fast when local configuration is invalid.

With Spring Boot 3 and Java 17, you can use a record:

~~~java
package com.example.notification.slack.config;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import org.springframework.util.StringUtils;

import java.net.URI;

@ConfigurationProperties(prefix = "app.slack")
@Validated
public record SlackProperties(
        @NotNull DeliveryMode mode,
        WebApi webApi,
        IncomingWebhook incomingWebhook
) {
    public enum DeliveryMode {
        WEB_API,
        INCOMING_WEBHOOK
    }

    public record WebApi(
            String botToken,
            String defaultChannelId
    ) {}

    public record IncomingWebhook(
            String url
    ) {}

    @AssertTrue(message =
        "Slack configuration is incomplete for the selected delivery mode")
    public boolean isSelectedTransportConfigured() {
        if (mode == null) {
            return true;
        }

        if (mode == DeliveryMode.WEB_API) {
            return webApi != null
                && StringUtils.hasText(webApi.botToken())
                && isConversationId(webApi.defaultChannelId());
        }

        return incomingWebhook != null
            && isSlackWebhookUrl(incomingWebhook.url());
    }

    private static boolean isConversationId(String value) {
        return StringUtils.hasText(value)
            && value.matches("[A-Z0-9]+");
    }

    private static boolean isSlackWebhookUrl(String value) {
        if (!StringUtils.hasText(value)) {
            return false;
        }

        try {
            URI uri = URI.create(value.trim());
            return "https".equalsIgnoreCase(uri.getScheme())
                && "hooks.slack.com".equalsIgnoreCase(uri.getHost())
                && uri.getPath() != null
                && uri.getPath().startsWith("/services/");
        } catch (IllegalArgumentException ex) {
            return false;
        }
    }
}
~~~

Register the properties using `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(SlackProperties.class)` on a configuration class:

~~~java
@SpringBootApplication
@ConfigurationPropertiesScan
public class NotificationApplication {
    public static void main(String[] args) {
        SpringApplication.run(
            NotificationApplication.class,
            args
        );
    }
}
~~~

Add the validation dependency if the project does not already include it:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
~~~

The example above illustrates validation based on the selected transport. `isConversationId` is only a preliminary format check according to the application's configuration contract; the Slack API is the authority confirming whether the ID exists and is accessible. Do not use this pattern check to assert that a channel is active.

With Spring Boot 2, validation packages typically use `javax.validation` rather than `jakarta.validation`, and constructor binding behavior may differ by version. Use the namespace matching your project's Spring Boot version.

## 4. Conditional Configuration Validation by Mode

When only one delivery method is enabled, create only the beans needed for that method. This avoids errors caused by the application attempting to initialize a Web API client while running Incoming Webhooks.

Example creating `MethodsClient` when the mode is Web API:

~~~java
@Configuration(proxyBeanMethods = false)
@ConditionalOnProperty(
    prefix = "app.slack",
    name = "mode",
    havingValue = "WEB_API"
)
public class SlackWebApiConfiguration {

    @Bean
    MethodsClient slackMethods(
            Slack slack,
            SlackProperties properties
    ) {
        return slack.methods(
            properties.webApi().botToken()
        );
    }
}
~~~

The `Slack` bean is created via shared SDK configuration. The `MethodsClient` bean is present only when mode is `WEB_API`. For Incoming Webhooks, create a separate webhook sender using the validated URL.

Do not reuse a single `token` field to store both a bot token and a webhook URL. Clear property names prevent accidentally passing the wrong credential into an HTTP client or the Slack SDK.

If the application supports sending simultaneously over both transports, replace the single `mode` with two `enabled` flags and validate each group independently. In that case, define explicit priority and fallback behavior; do not automatically switch to the other transport on failure if data policy does not allow it.

## 5. Detecting Wrong Tokens and Verifying the Workspace

With the Web API, you can call `auth.test` when the application starts under an active-check mode, or inside a controlled diagnostic task. This method verifies that the token can authenticate and returns information such as the workspace/team and active user/bot.

`auth.test` results help detect:

- A malformed or invalid token.
- A revoked token.
- A token belonging to a different workspace than expected by routing configuration.
- An app/bot running under a different identity than expected.

However, `auth.test` does not prove all required app scopes have been granted. Do not use a successful `auth.test` call to conclude that `chat:write`, `users:read`, or other permissions are ready.

Example identity check via the Slack SDK:

~~~java
public SlackIdentity verifyCredential(
        MethodsClient methods,
        String expectedTeamId
) throws Exception {

    var response = methods.authTest(request -> request);

    if (!response.isOk()) {
        throw new SlackCredentialException(
            "Slack authentication failed: " + response.getError()
        );
    }

    if (!expectedTeamId.equals(response.getTeamId())) {
        throw new SlackCredentialException(
            "Slack token belongs to an unexpected workspace"
        );
    }

    return new SlackIdentity(
        response.getTeamId(),
        response.getUserId(),
        response.getUser()
    );
}
~~~

`SlackIdentity` and `SlackCredentialException` are application-defined types. In production code, handle nulls and field getters according to the Slack SDK version in use. Do not log or include the token or `Authorization` header in exceptions or logs.

With Incoming Webhooks, there is no `auth.test` step using the webhook URL. You must validate the URL configuration and perform an intentional smoke test to a test channel. Do not post a test message to a production channel merely to verify connectivity at startup.

## 6. Detecting Missing OAuth Scopes

Scopes are granted during Slack app installation. Declaring scopes in the App Manifest or Dashboard is not enough; an installer must approve the permissions and the app must be reinstalled when new scopes are added.

Commonly involved permissions:

| Feature | Permission to check |
|---|---|
| Sending messages via `chat.postMessage` | Bot scope `chat:write` |
| Creating an Incoming Webhook | `incoming-webhook` scope and webhook created for workspace/channel |
| Opening a DM via `conversations.open` | `im:write` |
| Reading DM history | `im:history` |
| Reading member profiles | `users:read` |
| Reading member emails | `users:read.email` along with required profile permissions |
| Uploading files | `files:write` |

Do not request every scope in this table if the application only posts alerts to channels. Choose permissions based on the APIs actually called.

When the Web API returns **`missing_scope`**, you should:

1. Identify the API method that just failed.
2. Check the required scopes for that method in the Slack API documentation.
3. Inspect the bot scopes for the right app and workspace.
4. Add the missing scope if the feature genuinely requires it.
5. Reinstall the app and approve the new permissions.
6. Update credentials in the secret store if reissuing the token is required by your process.
7. Retry a single request in a controlled manner.

Do not retry continuously with a token lacking the scope. This is a configuration/permission error, not a transient network failure.

Also distinguish `missing_scope` from `not_in_channel`. `missing_scope` indicates the token lacks the API permission; `not_in_channel` typically indicates the bot is not a member of the target channel. Adding a scope does not automatically invite the bot into a channel.

## 7. Detecting Wrong Channel IDs or Missing Bot Access

With the Web API, the `channel` field of `chat.postMessage` should receive a Slack-issued conversation ID. Do not take a display name, `#channel-name`, or arbitrary configuration name and treat it as an ID.

Common cases:

| Error | Possible cause | Resolution |
|---|---|---|
| `channel_not_found` | Wrong ID, ID belongs to another workspace, deleted channel, or app cannot see channel | Verify workspace, ID, and access permissions |
| `not_in_channel` | Bot has not been invited to the channel | Invite the bot to the target channel per workspace policy |
| `is_archived` | Channel has been archived | Confirm whether the channel should be unarchived or replaced |
| `missing_scope` | Token lacks scope for the called API | Add the required scope and reinstall the app |
| `invalid_auth` or `token_revoked` | Token is invalid or revoked | Inspect the installation and update the secret |

`channel_not_found` alone does not prove the channel was deleted. For private channels, the bot cannot see the channel if it has not been invited. Verify using the app/token for the right workspace and consult the channel owner when needed.

If the application already holds an appropriate metadata read scope, you can use `conversations.info` to inspect channel details and `is_archived` status. Do not add read scopes solely for a check if the product does not need them; read permissions should not be broader than necessary.

A successful metadata check also does not replace a test send. A channel may exist while the bot still lacks permission to post. For new deployments, run a smoke test to a team-managed test channel and confirm the message is actually received.

## 8. Validating Dynamic Destinations and Routing Tables

If the application routes alerts by service, environment, or severity, validate the entire routing configuration rather than checking only a single `default-channel-id`.

Example:

~~~yaml
app:
  slack:
    routing:
      payment-api:
        production: C012PAYMENT
        staging: C012PAYMENTTEST
      support-api:
        production: C012SUPPORT
~~~

At startup, verify:

- The routing table is non-empty if business requirements mandate at least one destination.
- Service and environment keys are non-blank.
- Each destination has an ID value.
- No two keys collide after normalization.
- No unresolved placeholders remain.
- Destinations belong to workspaces managed by the current installation.
- Required routes for production are declared.

Do not invent a fallback destination when a mapping is missing. If no channel can be resolved for an alert, raise an explicit routing error and move the event to a pending-configuration state.

Example routing service:

~~~java
public String resolveChannel(
        String serviceName,
        String environment
) {
    String channelId = routingProperties.find(
        serviceName,
        environment
    );

    if (!StringUtils.hasText(channelId)) {
        throw new MissingSlackDestinationException(
            "No Slack destination configured for service/environment"
        );
    }

    return channelId;
}
~~~

The error message should include the service key, environment, and correlation ID for operational tracing; do not include the bot token or webhook URL.

With Incoming Webhooks, the URL is bound to a channel at creation time. A routing table can map service/environment to a configured webhook key, but the payload cannot switch the webhook's channel. If no webhook exists for the requested route, raise a missing-destination error instead of posting to an unrelated default URL.

## 9. Checking Permissions and Destinations by Transport

### 9.1. Web API

Before calling the API:

1. Select the right installation/workspace.
2. Fetch the bot token from the secret store by installation ID.
3. Resolve the channel ID from the routing table.
4. Verify the channel ID is non-blank and belongs to the expected workspace configuration.
5. Call the API and classify the response.

Example response handling:

~~~java
var response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(message)
);

if (!response.isOk()) {
    switch (response.getError()) {
        case "missing_scope" ->
            throw new SlackPermissionException("Missing Slack scope");
        case "not_in_channel" ->
            throw new SlackMembershipException("Bot is not in destination");
        case "channel_not_found" ->
            throw new SlackDestinationException("Slack destination not found");
        case "is_archived" ->
            throw new SlackDestinationException("Slack destination is archived");
        case "invalid_auth", "token_revoked" ->
            throw new SlackCredentialException("Slack credential is invalid");
        default ->
            throw new SlackApiException("Slack API request failed");
    }
}
~~~

The exceptions in the example are application-defined. In production code, guard against a null `getError()` and retain the raw error code in safe metadata to aid diagnostics.

### 9.2. Incoming Webhooks

For webhooks:

- Validate that the URL uses HTTPS, a valid Slack host, and a path matching an issued webhook format.
- Store the URL in a secret manager.
- Identify routes by webhook key; never accept arbitrary URLs from payloads or external requests.
- Cross-check the key against the destination channel confirmed by the team.
- Send a test message to a test channel after configuration changes.
- Classify responses such as `no_service`, `no_service_id`, `invalid_payload`, `action_prohibited`, and HTTP errors.

A webhook normally returns `ok` when accepting a payload, and provides no general dry-run API to prove the URL is still active without posting a message. Therefore, a smoke test is a real send; use a test channel and clearly identifiable text.

Do not pass `channel` in the payload to override the channel linked to a webhook. To change channels, create a new webhook and update the mapping/secret.

## 10. Distinguishing Configuration Errors from Transient Errors

Retry policies must be driven by root cause:

| Error category | Examples | Retry automatically? |
|---|---|---|
| Missing configuration | Empty bot token, webhook URL, or channel ID | No; fix configuration |
| Invalid/revoked credential | `invalid_auth`, `token_revoked`, `no_service` | No with the old credential |
| Missing scope | `missing_scope` | No; grant permission and reinstall app |
| Invalid membership/destination | `not_in_channel`, `channel_not_found`, `is_archived` | Do not retry blindly; verify destination and membership |
| Invalid payload | `invalid_payload`, `no_text` | No; fix payload |
| Rate limit | HTTP 429, `ratelimited` | Yes, respecting `Retry-After` |
| Transient service error | HTTP 5xx | Limited retries with backoff and jitter |
| Timeout with unknown outcome | No response received | Reconcile to avoid duplicates |

Do not collapse every failure into a generic "Slack unavailable" exception. Separate classification enables operational dashboards to surface actionable causes.

Do not include credentials in exception messages. If storing response bodies, truncate length and sanitize data before logging.

## 11. Placing Checks at Startup, Readiness, and Send Time

Each check timing serves a distinct purpose.

**Startup validation:** validates local configuration, such as mode, required token/URL, routing table, and ID format. Fail fast on missing required configuration so errors surface immediately during deployment.

**Remote preflight:** can call `auth.test` to verify the bot token and workspace. Run according to operational configuration—such as in a deployment smoke test or a bounded verification task. Do not make application startup strictly depend on Slack network availability if the service can still handle other tasks.

**Readiness:** if Slack functionality is required before accepting business traffic, verified credential/destination state can be included in readiness. Use a time-bounded cached result or scheduled check; do not call Slack on every health probe.

**Liveness:** do not tie liveness to Slack. Temporary Slack unreachability does not mean the JVM or application is hung; repeated restarts can make things worse.

**Send-time validation:** always handle the response from the actual send API. Membership, channel state, and permissions can change after the most recent preflight check.

Do not post a message to a production channel on every application startup. If a smoke test is needed, use a test channel or a controlled deployment workflow.

## 12. Spring Boot Configuration Testing Example

Use `ApplicationContextRunner` or `@SpringBootTest` to test configuration cases. The example below illustrates testing a missing bot token:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(SlackProperties.class)
class SlackPropertiesConfiguration {
}

class SlackPropertiesTest {

    private final ApplicationContextRunner contextRunner =
        new ApplicationContextRunner()
            .withUserConfiguration(SlackPropertiesConfiguration.class)
            .withPropertyValues(
                "app.slack.mode=WEB_API",
                "app.slack.web-api.default-channel-id=C012ABCDEF"
            );

    @Test
    void missingBotTokenFailsValidation() {
        contextRunner.run(context -> {
            assertThat(context).hasFailed();
        });
    }
}
~~~

`SlackPropertiesConfiguration` in the example registers `SlackProperties` via `@EnableConfigurationProperties`. Tests should load Bean Validation and Spring configuration matching the real application. Additional cases to cover:

| Test case | Input values | Expected result |
|---|---|---|
| Missing mode | Mode not declared | Context validation fails |
| Web API missing token | Blank token | Context validation fails |
| Web API missing channel | Blank channel ID | Context validation fails |
| Webhook URL wrong host | URL points to another host | Context validation fails |
| Webhook URL not HTTPS | HTTP scheme | Context validation fails |
| Valid webhook mode | Properly formatted URL | Local configuration valid |
| Valid Web API | Token and channel ID present | Local configuration valid |

These unit tests verify only local validation. They do not prove the token is still active, scopes were granted, or the channel can receive messages. Those cases require controlled integration tests against a Slack test workspace.

## 13. Diagnostic Checklist When Delivery Fails

When an alert does not reach Slack, check in order:

1. Is the running mode `WEB_API` or `INCOMING_WEBHOOK`?
2. Has the corresponding credential been bound from the secret store?
3. For Web API, does `auth.test` confirm the expected workspace and bot user?
4. Was the app reinstalled after adding scopes?
5. Which scopes does the called API method require?
6. Was the channel ID taken from the configuration of the right workspace?
7. Has the bot joined the private channel or target channel?
8. Is the channel archived or deleted?
9. For Incoming Webhooks, is the URL still active and bound to the right channel?
10. Is the response a permission error, payload error, rate limit, or network error?
11. Do logs contain correlation ID, API method, and error code without secrets?
12. Do retries honor `Retry-After` and avoid creating duplicate messages?

A good operational failure report should record: installation/workspace ID, service key, environment, destination key, API method, Slack error code, HTTP status, and correlation ID. Never record the bot token, webhook URL, Signing Secret, or `Authorization` header.

## 14. Implementation Principles

Validate local configuration as soon as Spring binds properties; verify credentials and workspace through controlled preflight; verify permissions and destinations through app configuration, membership, and actual send-time responses. Keep `missing_scope`, `not_in_channel`, `channel_not_found`, `is_archived`, and credential errors distinct so operators know what to fix.

With the Web API, the bot token, OAuth scopes, and channel ID must belong to the same installation/workspace. With Incoming Webhooks, the URL must be managed as a secret and tied to a confirmed channel. Do not fall back to another channel when a mapping is missing, do not retry configuration errors, and do not treat `auth.test` as proof that all permissions are granted.

This structure helps a Java/Spring application detect missing configuration early, distinguish permission failures from destination failures, and maintain an operable, testable, and traceable notification flow.

## 15. Official References

- [Spring Boot Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot Validation](https://docs.spring.io/spring-boot/reference/io/validation.html)
- [Slack auth.test](https://docs.slack.dev/reference/methods/auth.test/)
- [Slack chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack conversations.info](https://docs.slack.dev/reference/methods/conversations.info/)
- [Slack OAuth scopes](https://docs.slack.dev/reference/scopes/)
- [Slack Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
