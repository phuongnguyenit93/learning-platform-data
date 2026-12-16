# Development, Test, and Production Profiles with Isolated Destinations

In the `SUPPORT_NOTIFICATION_SLACK` module, a Java/Spring application typically runs across multiple environments: local development on a developer's machine, automated testing or staging, and production. Each environment must send alerts to its own Slack workspace and channel. If the same bot token or channel ID is shared across environments, test logs can appear in production channels, while real alerts can end up somewhere few people monitor.

Spring Boot Profiles allow loading separate configuration per environment. Combined with `@ConfigurationProperties`, the application can manage bot tokens, team IDs, channel IDs, and Incoming Webhook URLs by environment while validating configuration before sending. The design should fail closed: when the profile or route is ambiguous, the application does not automatically pick an alternative destination.

## Isolation Goals Across Environments

Each environment should have its own Slack installation and target destinations matching operational policy:

| Environment | Purpose | Suggested Slack destination | Delivery behavior |
| --- | --- | --- | --- |
| `dev` | Feature development and debugging | Workspace/channel for the engineering team | Sending may be enabled for manual checks; data must be test data |
| `test` | Unit tests and integration tests | Mocked by default; if real testing is needed, use a dedicated test workspace/channel | Never send to real Slack in unit tests; integration tests enabled under controlled settings |
| `prod` | Live operational alerts | Production workspace/channel managed by operations | Enabled only with verified production credentials and routes |

Separate at least the following values:

- Bot token or installation credentials.
- Team ID and channel ID for the Web API.
- Incoming Webhook URL if using webhooks.
- Route keys and delivery enablement flags.
- Signing secret if the application receives Events API or interactivity.

Do not use a channel name like `#alerts` as an identifier across environments. Channel names can collide or change; only a channel ID paired with workspace context uniquely identifies a destination. For the Web API, the token must belong to the installation of the target workspace. For Incoming Webhooks, each URL is bound to one specific destination.

## Shared Configuration in `application.yml`

The shared file should hold only non-sensitive settings and safe defaults. Example:

```yaml
spring:
  application:
    name: support-notification

notification:
  slack:
    enabled: false
    delivery-mode: web-api
```

Defaulting `enabled: false` prevents the application from sending to Slack when no environment profile is active. Never declare a production channel as a fallback in the shared file. If no profile is activated or destination configuration is missing, the sender must refuse to send.

## Dedicated Configuration for Development

Create `application-dev.yml` to bind credentials and routes dedicated to development:

```yaml
notification:
  slack:
    enabled: true
    delivery-mode: web-api
    bot-token: ${SLACK_DEV_BOT_TOKEN}
    destinations:
      alerts:
        team-id: ${SLACK_DEV_TEAM_ID}
        channel-id: ${SLACK_DEV_ALERTS_CHANNEL_ID}
```

When running locally, set `SLACK_DEV_BOT_TOKEN`, `SLACK_DEV_TEAM_ID`, and `SLACK_DEV_ALERTS_CHANNEL_ID` in the development environment or a protected local secret store. Never commit real token values to the repository.

If using an Incoming Webhook in dev, switch the mode and use a separate URL:

```yaml
notification:
  slack:
    enabled: true
    delivery-mode: incoming-webhook
    destinations:
      alerts:
        webhook-url: ${SLACK_DEV_WEBHOOK_URL}
```

Never put production webhook URLs onto developer machines. A webhook URL is a credential capable of posting messages into its linked channel.

## Dedicated Configuration for Test

In `application-test.yml`, disable real delivery by default:

```yaml
notification:
  slack:
    enabled: false
```

Unit tests should mock the Slack sending interface or use a fake adapter to verify routes, payloads, and error handling without calling Slack. If real integration tests are needed, create a dedicated profile such as `slack-integration-test` with a separately provisioned test bot token, workspace, and channel. Enable that profile only in controlled pipelines or test environments.

Example integration test configuration:

```yaml
notification:
  slack:
    enabled: true
    delivery-mode: web-api
    bot-token: ${SLACK_IT_BOT_TOKEN}
    destinations:
      alerts:
        team-id: ${SLACK_IT_TEAM_ID}
        channel-id: ${SLACK_IT_CHANNEL_ID}
```

Do not let the test profile reference production environment variables. In CI, if integration test secrets are not supplied, integration tests should be skipped or fail explicitly per pipeline policy—never fall back to default credentials.

## Dedicated Configuration for Production

Create `application-prod.yml` with production credentials and channels:

```yaml
notification:
  slack:
    enabled: true
    delivery-mode: web-api
    bot-token: ${SLACK_PROD_BOT_TOKEN}
    destinations:
      alerts:
        team-id: ${SLACK_PROD_TEAM_ID}
        channel-id: ${SLACK_PROD_ALERTS_CHANNEL_ID}
```

Production credentials should be granted only to the production service account or workload. The secret manager should enforce read access control, auditing, and token rotation. If using Incoming Webhooks, replace the bot token with `${SLACK_PROD_WEBHOOK_URL}` and store the URL exclusively in the secret store.

Never copy `application-prod.yml` verbatim into dev for a "quick check." If production verification is required, follow an approved smoke-test procedure with harmless payloads and a designated verification channel.

## Selecting a Profile at Launch

Spring Boot automatically loads `application-{profile}.yml` when the matching profile is active. Select a profile via environment variable:

```powershell
$env:SPRING_PROFILES_ACTIVE = "dev"
java -jar support-notification.jar
```

In production, the deployment platform sets `SPRING_PROFILES_ACTIVE=prod` and provides the appropriate production secrets. Never hard-code `spring.profiles.active` inside profile-specific files. Profiles should be chosen by deployment configuration so operators know which environment the workload runs under.

Only one environment-representing profile should be active in a deployment—such as `dev`, `test`, or `prod`. Additional technical profiles can be used if needed, but avoid activating `dev` and `prod` simultaneously because configuration sources can override one another.

## Understanding Precedence and Configuration Merging

Spring Boot merges multiple configuration sources in precedence order. Profile-specific files typically override corresponding values in the base file. However, map structures like `destinations` may be merged by key across sources rather than replacing the whole map. If a profile specifies only part of a route, remaining fields can be inherited from a lower-precedence source.

This creates risk when production and dev routes share the same key. For instance, the production profile overrides `channel-id` while omitting `team-id`; the application could retain the `team-id` from the shared file. Therefore:

- Do not place concrete destinations in `application.yml` if destinations must differ per environment.
- Every live-sending profile must explicitly declare all required route fields: team ID, channel ID, and corresponding credentials.
- Reuse a route key like `alerts` only when every field of that entry is explicitly declared in each profile.
- Inspect the effective configuration after Spring merges property sources, not just individual YAML files in isolation.
- Avoid activating multiple environment profiles simultaneously in one workload.

If you need to replace the entire route list instead of merging, use a more suitable configuration structure, a single configuration source per deployment, or controlled route-selection logic. Never assume declaring a new map automatically clears all entries from a prior map.

## Binding Profiles into `@ConfigurationProperties`

A single properties class can serve all environments:

```java
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

import java.util.Map;

@Validated
@ConfigurationProperties(prefix = "notification.slack")
public record SlackProperties(
    boolean enabled,
    String deliveryMode,
    String botToken,
    Map<String, Destination> destinations
) {
    public record Destination(
        String teamId,
        String channelId,
        String webhookUrl
    ) {}
}
```

Register with `@ConfigurationPropertiesScan` on the application class or `@EnableConfigurationProperties(SlackProperties.class)` on a configuration class. For production applications, add Bean Validation or a dedicated validator to enforce mode and required fields. For example, if `enabled=true` and `deliveryMode=web-api`, a bot token and at least one destination with both team ID and channel ID must exist. If `deliveryMode=incoming-webhook`, every destination must have a valid webhook URL. When `enabled=false`, delivery credentials are not required.

A conditional validator can be invoked at startup:

```java
public void validateForSending(SlackProperties properties) {
    if (!properties.enabled()) {
        return;
    }

    if ("web-api".equalsIgnoreCase(properties.deliveryMode())) {
        requireText(properties.botToken(), "notification.slack.bot-token");
        requireNonEmpty(properties.destinations(), "notification.slack.destinations");
        properties.destinations().forEach((key, destination) -> {
            requireText(destination.teamId(), "destinations." + key + ".team-id");
            requireText(destination.channelId(), "destinations." + key + ".channel-id");
        });
        return;
    }

    if ("incoming-webhook".equalsIgnoreCase(properties.deliveryMode())) {
        requireNonEmpty(properties.destinations(), "notification.slack.destinations");
        properties.destinations().forEach((key, destination) ->
            requireText(destination.webhookUrl(), "destinations." + key + ".webhook-url"));
        return;
    }

    throw new IllegalStateException("Unsupported Slack delivery mode");
}
```

`requireText` and `requireNonEmpty` are internal validation helpers to implement. The validator must not include secret values in error messages; state only the missing property name. When configuration is invalid, abort startup or keep the sender disabled rather than choosing another route automatically.

## Route Resolver Must Never Fall Back Across Environments

Business services should select a defined route key, such as `alerts`. The route resolver looks up the destination from properties and rejects unknown keys:

```java
public SlackProperties.Destination resolve(String routeKey) {
    if (!properties.enabled()) {
        throw new SlackNotificationsDisabledException();
    }

    SlackProperties.Destination destination = properties.destinations().get(routeKey);
    if (destination == null) {
        throw new IllegalArgumentException("Unknown Slack route: " + routeKey);
    }

    return destination;
}
```

Do not automatically fall back from `alerts` to `default-channel`, do not use a dev channel ID when a production route is missing, and do not accept arbitrary channel IDs from external requests. If a business fallback exists, declare an explicit fallback route per profile, verify recipient permissions, and log the reason for route switching.

With the Web API, the installation client provider must ensure the bot token belongs to the workspace matching `teamId`. You can call `auth.test` in a smoke test or controlled health check and compare the Slack-returned team ID against the configured team ID. Never treat a `teamId` configured in YAML as proof that the token actually belongs to that workspace.

## Separating Profiles for Incoming Webhooks and the Web API

The two delivery mechanisms have different configuration requirements:

| Mechanism | Profile-specific configuration | Destination |
| --- | --- | --- |
| Incoming Webhook | Separate URL per environment and per configured channel | URL bound to a channel in the Slack app |
| Web API | Separate bot token/installation, team ID, and channel ID | Channel ID passed to `chat.postMessage` |

Never pass a webhook URL into the Web API's channel parameter. Never assume you can change an Incoming Webhook's destination using a `channel` field in the payload. For the Web API, use a verified `channel_id`; for webhooks, select the secret URL by route key.

## Testing Each Profile

Verify effective configuration before deployment:

| Case | Expected result |
| --- | --- |
| No live-sending profile active | Slack sender disabled; no default production route exists |
| `dev` active | Dev token and destination are bound |
| `test` active | Sender disabled or uses mock adapter |
| `slack-integration-test` active | Uses only the dedicated test workspace and channel |
| `prod` active | Production token and channel are bound from production secrets/config |
| Missing token when sender enabled | Validation fails at startup |
| Missing channel ID or team ID | Validation fails; no fallback |
| Non-existent route key | Resolver rejects before calling Slack |
| Two environment profiles active simultaneously | Deployment validation catches ambiguous or forbidden configuration |
| Token belongs to a different workspace than the route channel | Smoke test/installation check raises an error and blocks sending |
| Profile-specific map missing one field | Effective configuration test detects unintended inherited field |

You can use `@ActiveProfiles("test")` for unit tests and inject a mock `SlackSender`. For integration tests, use only credentials from a test workspace; verify messages arrive in the right channel, then clean up test data per workspace policy. Never use production channels as test targets.

## Deployment Checklist

- [ ] `application.yml` contains no tokens, webhook URLs, or default production channels.
- [ ] Each live-sending profile has its own bot token/installation and destinations.
- [ ] `test` uses mocks or is disabled by default; integration tests have a dedicated workspace.
- [ ] Only one environment profile is selected per deployment.
- [ ] Verified map merging and property source precedence in effective configuration.
- [ ] Validation rejects configurations missing token, team ID, channel ID, or webhook URL.
- [ ] Route resolver never falls back to another environment's destination.
- [ ] Secret manager enforces access control and separates dev/test/prod credentials.
- [ ] Smoke test verifies token and workspace before enabling production delivery.
- [ ] Logs record only profile, route key, and outcome; never credentials or sensitive payloads.

Separating Slack profiles by environment ensures a Java/Spring application sends alerts to the right workspace and responsible team. When the base file has safe defaults, each profile explicitly declares complete destinations and separate credentials, and the route resolver rejects ambiguous configuration, the system substantially reduces the risk of test notifications leaking into production or real alerts going to the wrong place.
