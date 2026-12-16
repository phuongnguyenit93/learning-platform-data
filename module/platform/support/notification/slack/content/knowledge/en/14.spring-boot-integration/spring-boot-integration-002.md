# `@ConfigurationProperties` for Environment Information and Delivery Destinations

In the `SUPPORT_NOTIFICATION_SLACK` module, the Java/Spring application needs to know which environment it is running in, which Slack installation to use, and which conversation or Incoming Webhook to send alerts to. If tokens, channel IDs, and webhook URLs are scattered across multiple services or read directly from environment variables in each place, configuration becomes hard to validate and easy to misroute to the wrong environment.

Spring Boot `@ConfigurationProperties` groups related values into a typed structure that can be bound from YAML, environment variables, command-line arguments, or other configuration sources. The application can validate configuration at startup and then inject a validated object into the route resolver and Slack sender.

## Distinguishing Environment, Route, and Credential Configuration

Three groups of information typically need to be managed separately:

| Group | Examples | Characteristics |
| --- | --- | --- |
| Runtime environment | `dev`, `staging`, `production` | Selects the profile and corresponding delivery policy |
| Delivery destination (route) | `production-critical`, `staging-notifications`, `channel_id` | Business configuration; use a stable route key and Slack ID as identifier |
| Credential | Bot token, Incoming Webhook URL, signing secret | Secret data; retrieved from a secret manager or deployment environment |

Channel IDs and team IDs are routing metadata, not credentials. Channel names are for display only and can change. Bot tokens and Incoming Webhook URLs are secrets; do not commit them to Git, put them in logs, or return them from user-facing APIs.

An Incoming Webhook URL is bound by Slack to a single configured destination. The Web API uses a bot token and channel ID to select the conversation at runtime. Therefore, the configuration for the two delivery methods may have different fields, even though both are selected via an internal route key.

## Declaring Configuration in YAML

The example below uses the Web API with one bot installation and multiple routes within the same workspace:

```yaml
spring:
  application:
    name: support-notification

notification:
  slack:
    delivery-mode: web-api
    bot-token: ${SLACK_BOT_TOKEN}
    destinations:
      production-critical:
        team-id: ${SLACK_TEAM_ID}
        channel-id: ${SLACK_PRODUCTION_ALERTS_CHANNEL_ID}
      staging-notifications:
        team-id: ${SLACK_TEAM_ID}
        channel-id: ${SLACK_STAGING_ALERTS_CHANNEL_ID}
```

The `${...}` values are supplied from the deployment environment. Do not put real tokens into configuration files. A route key such as `production-critical` is an internal name managed by the application; `channel-id` is the value passed to `chat.postMessage`.

If using an Incoming Webhook for a fixed destination, the configuration might look like:

```yaml
notification:
  slack:
    delivery-mode: incoming-webhook
    destinations:
      production-critical:
        webhook-url: ${SLACK_PRODUCTION_WEBHOOK_URL}
```

Do not assume you can change the channel of an Incoming Webhook by passing `channel_id` in the payload. To send to multiple fixed channels, create and manage one webhook URL per destination in the Slack app configuration; to select channels dynamically by ID, use the Web API.

## Creating a Typed Configuration Class

`@ConfigurationProperties` allows binding the entire `notification.slack` branch into a class or record. The following example uses a Java record and Bean Validation to validate the mode, token, and routes:

```java
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

import java.util.Map;

@Validated
@ConfigurationProperties(prefix = "notification.slack")
public record SlackProperties(
    @NotBlank String deliveryMode,
    String botToken,
    @NotEmpty Map<String, Destination> destinations
) {
    public record Destination(
        String teamId,
        String channelId,
        String webhookUrl
    ) {}

    @AssertTrue(message = "Slack delivery configuration is incomplete")
    public boolean isDeliveryConfigurationValid() {
        if (deliveryMode == null || destinations == null || destinations.isEmpty()) {
            return false;
        }

        if ("web-api".equalsIgnoreCase(deliveryMode)) {
            return hasText(botToken) && destinations.values().stream()
                .allMatch(d -> d != null && hasText(d.teamId()) && hasText(d.channelId()));
        }

        if ("incoming-webhook".equalsIgnoreCase(deliveryMode)) {
            return destinations.values().stream()
                .allMatch(d -> d != null && isSlackWebhookUrl(d.webhookUrl()));
        }

        return false;
    }

    private static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    private static boolean isSlackWebhookUrl(String value) {
        if (!hasText(value)) {
            return false;
        }
        return value.startsWith("https://hooks.slack.com/");
    }
}
```

This is a basic configuration-level validation example. In a real system, you can use a dedicated validator to inspect the URL more strictly, restrict hosts according to organizational policy, and validate route keys. Do not rely on a string prefix check as a complete security control for URLs; the secret source itself must still be trusted.

If the project uses Spring Boot 2, validation annotations typically belong to the `javax.validation` namespace; Spring Boot 3 uses `jakarta.validation`. Use the namespace compatible with your Spring Boot version and add the appropriate validation dependency, such as `spring-boot-starter-validation`.

Register the configuration class by adding `@ConfigurationPropertiesScan` to the application class:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class SupportNotificationApplication {
    public static void main(String[] args) {
        SpringApplication.run(SupportNotificationApplication.class, args);
    }
}
```

Or register it explicitly with `@EnableConfigurationProperties(SlackProperties.class)` on a configuration class. When binding or validation fails, the application should fail to start and report the missing or invalid property name; do not start up with an ambiguous default route.

## Using Profiles to Separate dev, staging, and production

Spring profiles help select configuration per environment. You can keep shared settings in `application.yml`, then place environment-specific routes in `application-dev.yml`, `application-staging.yml`, and `application-prod.yml`. Note that map properties such as `destinations` can be merged across configuration sources: profile files override entries with the same key and may add new keys. If each environment must have a completely isolated set of routes, explicitly configure that route set in a higher-priority source or use a separate configuration structure to avoid accidentally retaining routes from the default profile.

Example `application-dev.yml`:

```yaml
notification:
  slack:
    delivery-mode: web-api
    destinations:
      development:
        team-id: ${SLACK_DEV_TEAM_ID}
        channel-id: ${SLACK_DEV_CHANNEL_ID}
```

Example `application-prod.yml`:

```yaml
notification:
  slack:
    delivery-mode: web-api
    destinations:
      production-critical:
        team-id: ${SLACK_PROD_TEAM_ID}
        channel-id: ${SLACK_PROD_ALERTS_CHANNEL_ID}
```

Select the profile at runtime using the `SPRING_PROFILES_ACTIVE=prod` environment variable or the corresponding setting on your deployment platform. Environment variable names are bound according to Spring Boot's relaxed binding rules; using explicit placeholders in YAML helps readers see where values come from.

Do not put production tokens into committed profile files. Profiles only determine routes and environment behavior; credentials are still injected from a secret manager or protected environment variables. Check the active profile carefully in startup logs, but never log the entire `SlackProperties` object because it may contain secrets.

## Injecting Properties into the Route Resolver

Business services should request a route key such as `production-critical`, rather than reading channel names or URLs themselves. The route resolver looks up the corresponding configuration and returns the validated destination:

```java
import org.springframework.stereotype.Component;

@Component
public class SlackRouteResolver {
    private final SlackProperties properties;

    public SlackRouteResolver(SlackProperties properties) {
        this.properties = properties;
    }

    public SlackProperties.Destination resolve(String routeKey) {
        SlackProperties.Destination destination =
            properties.destinations().get(routeKey);

        if (destination == null) {
            throw new IllegalArgumentException(
                "Unknown Slack route: " + routeKey);
        }

        return destination;
    }
}
```

Do not fall back to a default channel when a route key does not exist. An invalid route must be detected explicitly to avoid sending production alerts to a staging channel or vice versa. If a default route exists, select it explicitly in business logic and record the chosen route in logs along with a correlation ID.

Example sender service using the Web API:

```java
public String send(String routeKey, String text) throws IOException, SlackApiException {
    SlackProperties.Destination destination = routeResolver.resolve(routeKey);

    MethodsClient methods = installationClientProvider
        .forTeam(destination.teamId());

    ChatPostMessageResponse response = methods.chatPostMessage(request -> request
        .channel(destination.channelId())
        .text(text));

    if (!response.isOk()) {
        throw new SlackDeliveryException(response.getError());
    }

    return response.getTs();
}
```

`installationClientProvider` is an internal component that selects a `MethodsClient` by installation. This example illustrates a multi-workspace setup; do not use a single bot token if each workspace has its own credentials. The route key must be determined by trusted business logic, not taken arbitrarily from an external request.

## Managing Multiple Workspaces and Installations

For an application installed in a single workspace, one bot token in the secret manager and one set of channel IDs may be enough. In a multi-tenant or Enterprise Grid model, each installation may have its own token, team ID, and policy. In that case, static configuration should only hold route keys, team IDs, and required metadata; tokens should be stored in an encrypted installation store and retrieved by verified installation.

Client selection flow:

1. Business logic selects an allowed route key.
2. The route resolver retrieves the `team_id` and `channel_id` for the route.
3. The installation provider looks up the credentials corresponding to that team/workspace.
4. The provider creates or retrieves a safely cached `MethodsClient` for the installation.
5. The sender calls the Web API with the route's channel ID.

Do not select a token based on a `team_id` self-declared by an external client without verifying tenant ownership. When an app is uninstalled or a token is revoked, mark the installation invalid and stop sending until OAuth/reinstallation is completed.

## Route Naming and Organization Conventions

A route key is an internal name that should be stable, carry business meaning, and not depend on a channel's display name. For example:

| Route key | Meaning | Configured destination |
| --- | --- | --- |
| `production-critical` | Critical production alerts | Channel ID of the production on-call team |
| `production-deployments` | Production deployment results | Channel ID of the release team |
| `staging-notifications` | Staging notifications | Channel ID of the testing team |

Do not use route keys like `#alerts` if the channel name can change. Renaming a channel does not require changing the channel ID; only update display metadata. If a channel is archived or a route is no longer valid, disable the route and require the owner to confirm a replacement destination.

With Incoming Webhooks, a route key can point to a secret reference such as `SLACK_PRODUCTION_WEBHOOK_URL`; do not store the actual URL value in YAML. With the Web API, a route key points to a team ID and channel ID, while the installation provider supplies the bot token. Both route types should be represented clearly so a webhook URL is never passed to the Web API or a channel ID into a webhook payload.

## Protecting Secrets and Preventing Configuration Leaks

The following values must be treated as secrets:

- Slack app OAuth bot token.
- Incoming Webhook URL.
- Signing secret used to verify requests from Slack when Events API or interactivity is enabled.

Store these values in a secret manager or the deployment platform's secret store. Grant secret read permissions following least privilege per service account; separate secrets across dev, staging, and production; and maintain a rotation and revocation procedure in case of suspected exposure.

Do not log `SlackProperties`, and do not include tokens in exceptions, metric labels, trace attributes, or actuator endpoints. When logging configuration, record only the mode, profile, route key, and non-sensitive metadata. If an endpoint exposes runtime configuration, strip all credentials before returning the response.

Do not accept webhook URLs from user requests. Only use URLs configured by administrators in the secret store to avoid turning the application into an HTTP proxy to arbitrary addresses. Likewise, do not let users pass arbitrary channel IDs and bypass tenant checks, route allowlists, and recipient permissions.

## Testing Binding and Validation

`@ConfigurationProperties` can be tested with `ApplicationContextRunner` or `@SpringBootTest` using property tests. Verify the following cases:

| Case | Expected result |
| --- | --- |
| `delivery-mode=web-api` with valid bot token and routes | Context starts successfully |
| Missing bot token in Web API mode | Validation fails at startup |
| Web API route missing team ID or channel ID | Validation fails; does not send using an implicit default route |
| `delivery-mode=incoming-webhook` with valid webhook URL | Context starts successfully |
| Incoming Webhook missing URL | Validation fails at startup |
| Unsupported delivery mode | Validation fails |
| Non-existent route key | Route resolver explicitly rejects |
| Production profile active | Profile values override matching keys; verify effective route set after merge |
| Secret not provided at runtime | Application reports missing property without printing secret value |
| Multi-tenant selects wrong installation | Provider rejects token not belonging to the route's workspace |

Unit tests for the route resolver should verify valid routes, missing routes, and no unintended fallback. Integration tests can use a Slack test workspace to verify that the channel ID and token actually match. Do not use production tokens in tests or logs.

## Implementation Principles

- Group Slack configuration into a typed `@ConfigurationProperties` class with validation.
- Use profiles to separate dev, staging, and production routes.
- Use stable internal route keys; pass channel IDs for the Web API and webhook URLs for Incoming Webhooks according to each mechanism.
- Retrieve bot tokens, webhook URLs, and signing secrets from a secret manager or protected deployment environment.
- Do not log configuration objects containing secrets or expose credentials through observability endpoints.
- For multiple workspaces, associate routes with a team/installation and fetch tokens from an installation store.
- Reject non-existent routes; do not automatically switch to a default channel.
- Validate configuration at startup and test binding, route resolution, and actual Slack permissions.

`@ConfigurationProperties` establishes a clear configuration boundary between environment, delivery destinations, and credentials. When route keys map to the right team/channel or webhook secret, configuration is validated at startup, and secrets are managed separately, a Java/Spring application reduces the risk of sending to the wrong workspace and becomes easier to operate across multiple environments.
