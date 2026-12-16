# Reading Tokens and Webhook URLs from Environment Variables or Secret Stores

A Java/Spring application needs credentials to send notifications and receive events from Slack. Values such as the Bot Token, Incoming Webhook URL, Signing Secret, and App-level Token must all be provided from external configuration outside the application—such as environment variables, secrets mounted into containers, or a secret management service. Do not place real values in source code, `application.yml`, committed profile files, or Docker images.

Spring Boot supports binding environment variables and external configuration sources into `@ConfigurationProperties`. With a secret store, you can use platform integrations or Spring Cloud Vault to load secrets at startup. Good design distinguishes credential types, requires only the secrets needed by enabled features, validates configuration early, and avoids leaking values in logs, exceptions, or management endpoints.

## 1. Distinguishing Slack Credential Types

Do not lump all secrets into a single `SLACK_TOKEN` variable. Each credential has a different purpose and scope:

| Credential | What is it used for? | Example environment variable | When is it needed? |
|---|---|---|---|
| Bot Token | Calling the Slack Web API with the bot's permissions in an installation | `SLACK_BOT_TOKEN` | Sending messages via `chat.postMessage`, uploading files, or calling methods requiring a bot token |
| Incoming Webhook URL | Sending one-way payloads to a configured channel | `SLACK_WEBHOOK_URL` | Sending notifications via Incoming Webhooks |
| Signing Secret | Verifying the signature of HTTP requests sent by Slack | `SLACK_SIGNING_SECRET` | Receiving Events API or interactions over HTTP |
| App-level Token | Opening a Socket Mode connection | `SLACK_APP_TOKEN` | Receiving events over WebSocket when using Socket Mode; requires `connections:write` scope |
| OAuth Client Secret | Participating in the OAuth installation flow | `SLACK_CLIENT_SECRET` | Only when the application implements an OAuth flow |

Bot Tokens typically have the `xoxb-` prefix, and App-level Tokens typically have the `xapp-` prefix; Signing Secrets and Webhook URLs should not be identified solely by prefix. Prefixes only help operators recognize the value type and do not replace clear configuration naming.

Credentials are not interchangeable. The Bot Token is used to call the Web API; the Webhook URL is a preconfigured Slack destination; the Signing Secret verifies the origin of incoming requests; the App-level Token opens Socket Mode. If an application only sends Incoming Webhooks, there is no need to provide a Bot Token or Signing Secret just to send messages.

## 2. Putting Non-Sensitive Configuration in `application.yml`

Configuration files in the repository should only declare application behavior, property names, and feature flags. Do not enter real credential values.

Example:

```yaml
slack:
  enabled: true
  delivery-mode: WEBHOOK
  http-events-enabled: false
  socket-mode-enabled: false
```

When running in production with the Web API and receiving Events API over HTTP, the configuration can be:

```yaml
slack:
  enabled: true
  delivery-mode: WEB_API
  http-events-enabled: true
  socket-mode-enabled: false
```

Secrets are supplied separately from the runtime environment. If using `application-dev.yml`, `application-staging.yml`, and `application-prod.yml` profiles, those files can choose `delivery-mode`, timeouts, or feature flags, but must not contain real tokens or webhook URLs.

Do not create fake default values that look valid for tokens or URLs. Placeholder defaults can allow the application to start and only fail later when sending a notification. Missing secrets should be caught during configuration validation before enabling the feature.

## 3. Reading Secrets from Environment Variables

Spring Boot supports relaxed binding: uppercase environment variables with underscores can map to dot-separated, kebab-case properties. For example:

| Environment variable | Spring property |
|---|---|
| `SLACK_BOT_TOKEN` | `slack.bot-token` |
| `SLACK_WEBHOOK_URL` | `slack.webhook-url` |
| `SLACK_SIGNING_SECRET` | `slack.signing-secret` |
| `SLACK_APP_TOKEN` | `slack.app-token` |
| `SLACK_ENABLED` | `slack.enabled` |
| `SLACK_DELIVERY_MODE` | `slack.delivery-mode` |

There is no need to list secrets in YAML using placeholders if the platform already injects the corresponding environment variables. Spring Boot can bind these variables directly into `@ConfigurationProperties`.

Example of setting variables in a local/IDE run configuration:

```text
SLACK_ENABLED=true
SLACK_DELIVERY_MODE=WEB_API
SLACK_BOT_TOKEN=<secret obtained from Slack app installation>
SLACK_HTTP_EVENTS_ENABLED=true
SLACK_SIGNING_SECRET=<Signing Secret of the Slack app>
SLACK_SOCKET_MODE_ENABLED=false
```

Strings inside `<...>` are placeholders only, not usable values. Do not include real values in documentation, screenshots, committed scripts, or commands saved in shared shell history.

### Strengths and Limitations of Environment Variables

Environment variables integrate easily with Docker, Kubernetes, CI/CD, and most cloud platforms. Access to variables can be tied to a deployment or service account. However, environment variables still reside in the process environment; anyone with access to the host/container or diagnostic tools can read them. Process dumps, crash reports, or debug commands that print the full environment can also leak secrets.

For production environments, prefer a secret manager or controlled secret-mounting mechanism if supported by the platform. Environment variables remain suitable for some deployments, but require restricting runtime access and avoiding printing full configuration while debugging.

## 4. Binding Configuration with `@ConfigurationProperties`

Do not scatter `System.getenv()` calls across multiple services. Group Slack configuration into a typed object so it is easy to validate, test, and vary by environment.

Example with Spring Boot 3 and a Java record:

```java
package com.example.notification.slack.config;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "slack")
public record SlackProperties(
        boolean enabled,
        DeliveryMode deliveryMode,
        String webhookUrl,
        String botToken,
        boolean httpEventsEnabled,
        String signingSecret,
        boolean socketModeEnabled,
        String appToken) {

    public enum DeliveryMode {
        WEBHOOK,
        WEB_API
    }

    public void validate() {
        if (!enabled) {
            return;
        }

        if (deliveryMode == null) {
            throw new IllegalStateException(
                "slack.delivery-mode must be configured when Slack is enabled");
        }

        if (deliveryMode == DeliveryMode.WEBHOOK) {
            require(webhookUrl, "SLACK_WEBHOOK_URL");
        }

        if (deliveryMode == DeliveryMode.WEB_API) {
            require(botToken, "SLACK_BOT_TOKEN");
        }

        if (httpEventsEnabled) {
            require(signingSecret, "SLACK_SIGNING_SECRET");
        }

        if (socketModeEnabled) {
            require(appToken, "SLACK_APP_TOKEN");
        }
    }

    private static void require(String value, String propertyName) {
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                "Required Slack secret is missing: " + propertyName);
        }
    }
}
```

Register the record with `@ConfigurationPropertiesScan` on the application class:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class NotificationApplication {
    public static void main(String[] args) {
        SpringApplication.run(NotificationApplication.class, args);
    }
}
```

Then validate configuration at startup:

```java
@Configuration
class SlackStartupConfiguration {

    @Bean
    ApplicationRunner validateSlackProperties(SlackProperties properties) {
        return args -> properties.validate();
    }
}
```

This example demonstrates conditional validation: if only Incoming Webhooks are used, `SLACK_WEBHOOK_URL` is required; if the Web API is used, a Bot Token is required; if HTTP Events API is enabled, a Signing Secret is required; if Socket Mode is enabled, an App-level Token is required. If the application has multiple concurrent flows, extend the validator per feature. Not every secret has to exist in every environment.

In systems that need to fail fast before creating token-dependent clients, you can move validation into the configuration properties constructor/validator or a dedicated validation bean running during initialization. The key is not to let a missing required secret go unnoticed until a real event arrives.

## 5. Example `application.yml` and Environment Variable Names

The YAML file can hold flags and operating modes; secrets are injected via environment variables:

```yaml
slack:
  enabled: ${SLACK_ENABLED:false}
  delivery-mode: ${SLACK_DELIVERY_MODE:WEBHOOK}
  http-events-enabled: ${SLACK_HTTP_EVENTS_ENABLED:false}
  socket-mode-enabled: ${SLACK_SOCKET_MODE_ENABLED:false}
  webhook-url: ${SLACK_WEBHOOK_URL:}
  bot-token: ${SLACK_BOT_TOKEN:}
  signing-secret: ${SLACK_SIGNING_SECRET:}
  app-token: ${SLACK_APP_TOKEN:}
```

The empty defaults here only allow the application to bind configuration when the Slack feature is disabled. The validator will refuse to start if Slack is enabled without the corresponding credentials. Do not use empty defaults as a way to hide configuration errors in production.

For example, a deployment that only sends webhooks needs `SLACK_ENABLED=true`, `SLACK_DELIVERY_MODE=WEBHOOK`, and `SLACK_WEBHOOK_URL`. `SLACK_BOT_TOKEN`, `SLACK_SIGNING_SECRET`, and `SLACK_APP_TOKEN` do not need to be set if their related features are disabled.

## 6. Loading Secrets from Mounted Files with Spring Config Data

Another option is for the platform to mount each secret as a file inside the container. Spring Boot supports `configtree:` to read files in a directory as a property source.

Declare in `application.yml`:

```yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"

slack:
  enabled: true
  delivery-mode: WEB_API
  http-events-enabled: true
  socket-mode-enabled: false
```

The mount directory can contain files such as:

```text
/run/secrets/
  slack.bot-token
  slack.signing-secret
```

The filename becomes the configuration key; the file contents become the value. For example, the file `slack.bot-token` binds to `slack.bot-token`. Thus, code continues to use the same `SlackProperties`, whether secrets come from mounted files or environment variables.

`optional:` only prevents a missing directory from causing an immediate failure during config loading. It does not mean required secrets can be skipped. The validator must still fail fast if an enabled feature is missing its required mounted secret file.

Secret files should have minimal read permissions restricted to the user running the application. Do not copy secret files into working directories, image layers, logs, or artifacts. If the platform supports `tmpfs` or a secure secret-mounting mechanism, follow the platform's guidance.

## 7. Using a Secret Manager or Vault

For production systems, a centralized secret manager helps control access, auditing, rotation, and per-workload credential distribution. Common options include HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, Google Secret Manager, or the deployment platform's secret store.

Spring Cloud Vault can integrate Vault into Spring Boot via Config Data. Conceptual configuration example:

```yaml
spring:
  config:
    import: "vault://"
```

To use this, the project needs the Spring Cloud Vault dependency matching the Spring Boot/Spring Cloud versions in use, along with the Vault endpoint and authentication method configured. Do not put Vault tokens, cloud access keys, or bootstrap credentials in `application.yml`. Prefer workload identity, Kubernetes auth, cloud IAM roles, or short-lived platform-issued authentication mechanisms.

A secret manager can supply secrets directly into Spring's `Environment` or mount them as files. Choose one consistent distribution approach and keep the same property names that `SlackProperties` binds to. Each provider's documentation governs import syntax, authentication, and refresh behavior; do not copy another provider's configuration blindly.

### Separating Secrets by Environment and Application

Do not share the same Slack Bot Token or Webhook URL across development, staging, and production. Each environment should have its own Slack app/installation, destination channels, and secrets. Name secrets to reflect the environment and purpose, for example:

```text
/notification/slack/dev/bot-token
/notification/slack/staging/bot-token
/notification/slack/prod/bot-token
/notification/slack/prod/webhook-url
/notification/slack/prod/signing-secret
```

Path names are illustrative conventions only. Read permissions should be bound to the service account of the corresponding environment; a staging job must not be able to read production secrets. Do not grant read access to the entire secret store to every developer or workload.

## 8. Avoiding Logging Secrets or Exposing Them via Management Endpoints

A common mistake is printing the entire properties object for debugging. If the object contains tokens and webhook URLs, logs become an unintended credential store.

Rules to apply:

- Do not call `log.info("Slack config: {}", properties)` if the object has secret fields.
- Do not include tokens or URLs in exception messages, trace attributes, metric labels, audit events, or health details.
- Do not enable debug HTTP wire logging for Slack requests in production if logs may capture the `Authorization` header or webhook URL.
- Do not print all of `System.getenv()` or `Environment` during diagnostics.
- Do not return credentials through administrative REST endpoints or configuration pages.
- Mask sensitive values in approved logs; preferably log only the property name and `configured/missing` status.

If using Spring Boot Actuator, expose only necessary endpoints and protect them with authentication and network policies. You can explicitly disable displaying values on configuration endpoints:

```yaml
management:
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
```

Do not expose `/actuator/env` or `/actuator/configprops` publicly for debugging convenience. Even when values are masked, these endpoints can reveal property names, configuration structure, and operational details; grant access only to those who need it.

## 9. Protecting CI/CD and Containers

Pipelines should only provide secrets to jobs that need them. Build, test, and image-creation steps generally do not need production Slack credentials. Only deploy steps or runtime workloads should be permitted to read the secrets of their respective environments.

In Docker/Kubernetes and CI/CD:

- Do not use `ARG` or `ENV` in a Dockerfile to bake credentials into an image.
- Do not include secrets in build logs, saved command-line histories, or artifacts.
- Do not commit `.env`, secret YAML files, or configuration files with real values.
- Use masked secret variables in CI, but do not treat masking as a substitute for access control.
- Prefer workload identity or secret volumes/managers over long-lived credentials stored in pipelines.
- Restrict service accounts to reading only secrets for their corresponding environment.
- Separate production secret access from developer workflows and untrusted pull request jobs.
- Do not dump the entire environment when a container fails to start.

A local Compose example can reference externally supplied environment variables:

```yaml
services:
  notification-service:
    image: example/notification-service:latest
    environment:
      SLACK_ENABLED: "true"
      SLACK_DELIVERY_MODE: "WEB_API"
      SLACK_BOT_TOKEN: ${SLACK_BOT_TOKEN}
```

This is an example for a local/dev environment only. `.env` files containing real values must stay outside Git and have restricted file permissions. For production, use the platform's secret mechanism instead of distributing `.env` files manually.

## 10. Rotating and Revoking Credentials

Credentials can be exposed, expire, change scopes, or be revoked when an app is reinstalled. Establish a rotation procedure per credential type:

1. Generate or issue a new credential via the Slack app/installation or secret manager following the approved process.
2. Write the new value to the right secret path or environment variable for the target environment.
3. Redeploy or refresh configuration according to the mechanism supported by the runtime.
4. Verify connectivity with a smoke test to a sandbox channel or approved test destination.
5. Confirm the application is using the new credential and no workload still depends on the old value.
6. Revoke the old credential once cutover is safe; if compromised, revoke immediately under the incident response procedure.

Do not assume updating a secret in Vault or a Kubernetes Secret automatically updates an in-memory `@ConfigurationProperties` object. Many applications only read configuration at startup. If restartless refresh is required, design an explicit reload mechanism, recreate/update the Slack client, and synchronize across instances. If that mechanism does not exist, perform a controlled rolling restart.

Webhook URLs, Bot Tokens, App-level Tokens, Signing Secrets, and OAuth Client Secrets have different lifecycles. Rotate each according to Slack's and your provider's capabilities; do not substitute one type for another.

## 11. Validating Configuration at Startup

The application should fail fast if Slack is enabled but required credentials are missing. Conversely, if the Slack feature is disabled in an environment, the absence of Slack credentials should not cause unrelated parts of the application to fail.

A good startup check should:

- Verify that `delivery-mode` is declared.
- Verify `webhook-url` when sending via Incoming Webhook.
- Verify `bot-token` when sending via the Slack Web API.
- Verify `signing-secret` when receiving HTTP Events API or interaction requests.
- Verify `app-token` when Socket Mode is enabled.
- Verify that the webhook URL format is HTTPS and belongs to an allowed Slack endpoint per application policy.
- Never print secret values when reporting missing or invalid configuration.
- Never automatically fall back to credentials from another environment when current configuration is missing.

If the application supports multiple delivery modes simultaneously, the validator should check each enabled feature rather than only one primary mode. For example, a service might use the Web API to send messages, HTTP Events API to receive callbacks, and Socket Mode in dev; in that case, Bot Token, Signing Secret, and App-level Token may all be needed.

## 12. Testing Secret Loading and Protection

Configuration tests do not need to put real tokens in logs or test reports. Non-authenticating dummy values can be used in unit tests:

- `SLACK_BOT_TOKEN` binds to `slack.bot-token`.
- `SLACK_WEBHOOK_URL` binds properly and the validator requires it when `delivery-mode=WEBHOOK`.
- `SLACK_SIGNING_SECRET` is required only when HTTP Events API is enabled.
- `SLACK_APP_TOKEN` is required only when Socket Mode is enabled.
- When `slack.enabled=false`, the application can start without Slack secrets.
- When Slack is enabled but required credentials are missing, startup fails with a message naming only the property.
- `configtree` or secret manager sources bind to the same properties as environment variables.
- Secrets do not appear in logs, exceptions, Actuator responses, test snapshots, or CI artifacts.
- Rotating a credential according to the procedure does not leave the application unexpectedly using the old value.

Example unit test for the validator:

```java
@Test
void webhookModeRequiresWebhookUrl() {
    SlackProperties properties = new SlackProperties(
        true,
        SlackProperties.DeliveryMode.WEBHOOK,
        " ",
        null,
        false,
        null,
        false,
        null
    );

    assertThrows(IllegalStateException.class, properties::validate);
}
```

The test uses a blank string instead of a real credential. Do not store real secrets in test fixtures or test reports.

## 13. Common Configuration Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Putting a token in `application-prod.yml` and committing it | Secret is stored in Git and all repository clones | Revoke/rotate credential, remove from history per procedure, and move to a secret store |
| Sharing a Bot Token between dev and production | Tests may post to a real workspace; larger blast radius if leaked | Separate apps/installations and secrets per environment |
| Using Bot Token instead of Signing Secret | Cannot verify Slack HTTP requests | Use a separate `SLACK_SIGNING_SECRET` |
| Using App-level Token to call `chat.postMessage` | Wrong credential type and purpose | Use a Bot Token with the appropriate scopes |
| Sending Incoming Webhook without a URL | Send calls fail at runtime | Validate `SLACK_WEBHOOK_URL` at startup |
| Leaving empty secret defaults without validation | Application starts and silently drops notifications or fails late | Fail fast based on enabled features |
| Printing the properties object when debugging | Token or URL appears in logs | Log configuration status, not values |
| Exposing Actuator `env`/`configprops` publicly | Outsiders can view configuration structure or values if unmasked | Restrict endpoints and set `show-values: never` |
| Updating the secret store without reload/restart | Instances keep using the old credential | Use controlled refresh or rolling restart |
| Granting read access to the entire secret store | One compromised workload can access multiple environments | Apply RBAC/least privilege by secret path and service account |

## 14. Pre-Deployment Checklist

- [ ] Identified which Slack features are enabled in the environment.
- [ ] Each credential has its own property name and matches its purpose.
- [ ] Secrets are supplied from environment, `configtree`, or a secret manager.
- [ ] No real values exist in Git, images, artifacts, logs, or documentation.
- [ ] Dev, staging, and production secrets are separated.
- [ ] Service accounts read only the secrets they need.
- [ ] `@ConfigurationProperties` binds with proper types and the validator checks required credentials.
- [ ] HTTP Events API uses Signing Secret; Socket Mode uses App-level Token.
- [ ] Actuator and debugging tools do not expose configuration values.
- [ ] Procedures exist to rotate, revoke, and reload/restart credentials.
- [ ] Smoke test sends to the channel for the right environment after loading secrets.

## 15. Key Principles to Remember

Spring Boot can read Slack credentials from environment variables, mounted files via `configtree:`, or a secret manager integrated with Spring. Keep `application.yml` for non-sensitive configuration, bind values into a single `@ConfigurationProperties` type, and validate based on enabled features. Bot Token, Webhook URL, Signing Secret, and App-level Token must each have separate names, permissions, and lifecycles.

Do not log secrets, put them into repositories or images, expose them through Actuator, or share credentials across environments. When rotating, verify the application is using the new value before revoking the old one; if a secret is compromised, revoke it immediately. This management approach keeps Slack integration in Java/Spring secure, straightforward to deploy, and maintainable across environments.
