# Managing Destination Configuration, Secrets, and Slack SDK Versions by Environment

A Java/Spring application may run in local, test, staging, and production, but each environment needs to send Slack notifications to a different workspace, channel, and installation. If the bot token, Incoming Webhook URL, or channel ID is shared across environments, an experimental deployment can send notifications into a production channel. If secret configurations reside in source code or committed YAML files, credentials can be exposed and become difficult to rotate. If Slack SDK modules have mismatched versions, compatibility errors may only surface at startup or when handling a specific payload type.

For SUPPORT_NOTIFICATION_SLACK, manage three groups separately: destination configuration, credentials, and dependency versions. Use Spring profiles or deployment configuration to select the destination per environment; fetch tokens/webhooks from a secret manager or securely injected secrets; and pin a consistent Slack SDK version across related artifacts. Before enabling delivery, validate the configuration and workspace mapping, then run a controlled smoke test to prove the environment is using the right installation and channel.

## 1. Three Configuration Groups to Separate

Do not bundle all Slack information into a single YAML block. Categorize by purpose and lifecycle:

| Group | Examples | Suitable Source | When Does It Change? |
|---|---|---|---|
| Destination | Workspace/installation, channel ID, thread policy, delivery mode | Spring configuration or tenant-scoped database | When changing channels, routing rules, or environments |
| Secrets | Bot token, Incoming Webhook URL, signing secret, app-level token | Secret manager/KMS or platform secret injection | When installing the app, rotating, or revoking credentials |
| Library Versions | Slack SDK, Bolt, servlet/socket adapter | Maven/Gradle dependency management | During controlled dependency upgrades |

Values such as channel_id, team_id, profile name, or timeout are usually not secrets, but they can still be operationally sensitive configuration data. Restrict write and read access to them by role. Tokens and webhook URLs are credentials; do not commit them, do not log them, and do not display them in dashboards.

## 2. Each Environment Uses the Right Slack Installation

Local, test, staging, and production should map to separate installations/workspaces, or at least to separately controlled destinations:

| Environment | Installation/Destination | Purpose |
|---|---|---|
| Local | Slack development workspace and test channel | Development, payload debugging |
| Test | Workspace/channel dedicated to integration tests | Testing OAuth, Web API, and delivery |
| Staging | Staging workspace/channel | Testing production-like configuration |
| Production | Managed installation and official operational channel | Sending real alerts |

Do not rely solely on channel names like #alerts-prod; names can change or collide across workspaces. Store the channel ID and verify that it belongs to the right team_id/installation. For multi-tenant applications, the destination must be resolved per verified tenant and installation, never taking an arbitrary channel ID from a request and sending with a global token.

A safe rule is not to give local/staging credentials capable of sending to production. If a production deployment pipeline is needed, production secrets must only be injected into production workloads with the corresponding access permissions.

## 3. Organizing Spring Profiles for Destinations

Spring profiles help select non-secret configuration by environment. You can keep shared configuration in application.yml, then override destinations in application-local.yml, application-staging.yml, and application-prod.yml.

Example shared configuration:

~~~yaml
spring:
  application:
    name: support-notification-slack

notifications:
  slack:
    enabled: true
    connect-timeout: 3s
    request-timeout: 8s
    delivery-mode: web-api
    destinations:
      - name: operations
        team-id: ${SLACK_TEAM_ID:}
        channel-id: ${SLACK_CHANNEL_ID:}
~~~

The local profile can use a test channel:

~~~yaml
# application-local.yml
notifications:
  slack:
    enabled: true
    destinations:
      - name: operations
        team-id: ${SLACK_LOCAL_TEAM_ID:}
        channel-id: ${SLACK_LOCAL_CHANNEL_ID:}
~~~

The production profile uses the production destination:

~~~yaml
# application-prod.yml
notifications:
  slack:
    enabled: true
    destinations:
      - name: operations
        team-id: ${SLACK_PROD_TEAM_ID:}
        channel-id: ${SLACK_PROD_CHANNEL_ID:}
~~~

The variables in the examples are placeholders; do not write secret tokens or URLs into profile files. Profile configuration must be managed alongside the release and review process. Do not enable the production profile on a local machine just to troubleshoot a delivery error.

Activate the profile via environment variable or deployment configuration:

~~~text
SPRING_PROFILES_ACTIVE=staging
~~~

Do not leave the production profile activated by default in an image used across all environments. The deployment platform must explicitly specify the profile and include checks so workloads do not accidentally run in the wrong environment.

## 4. Binding and Validating Configuration with @ConfigurationProperties

Do not scatter @Value annotations for individual Slack fields across multiple services. Create a typed configuration object with validation and a single place to check required conditions.

Example with Spring Boot 3:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

import java.time.Duration;
import java.util.List;

@Validated
@ConfigurationProperties(prefix = "notifications.slack")
public record SlackProperties(
    boolean enabled,
    @NotNull Duration connectTimeout,
    @NotNull Duration requestTimeout,
    @NotBlank String deliveryMode,
    @NotNull @Valid List<Destination> destinations
) {
    public record Destination(
        @NotBlank String name,
        @NotBlank String teamId,
        @NotBlank String channelId
    ) {}
}
~~~

Register the properties using @ConfigurationPropertiesScan or @EnableConfigurationProperties(SlackProperties.class) in the application configuration. An appropriate validation dependency is required so the annotations are enforced during binding.

Startup validation should check additional business rules:

- If enabled=false, do not initialize the sender or claim Slack delivery jobs.
- If enabled=true, there must be at least one valid destination.
- Destination names must not be duplicated within the same configuration scope.
- delivery-mode must only accept values supported by the application, such as web-api or incoming-webhook.
- Timeouts must be greater than 0 and within allowed operational limits.
- Destinations of the active profile must belong to an allowed workspace/installation.

Do not log the entire properties object when validation fails because the object may contain credentials or sensitive references. Only report the missing property name and the active profile.

## 5. Separating Destinations from Credentials

A destination describes where to send; a credential proves the application has permission to send. The two are related, but should not share the same field:

~~~yaml
notifications:
  slack:
    delivery-mode: web-api
    destinations:
      - name: operations
        team-id: T01234567
        channel-id: C01234567
~~~

The bot token is injected from the secret store per environment, for example SLACK_BOT_TOKEN. The Incoming Webhook URL must also be retrieved from the secret store and tied to the right installation/channel. The signing secret is used to verify HTTP requests from Slack; the app-level token is used for Socket Mode; do not swap them with the bot token.

If using Web API, the backend resolves MethodsClient from the bot token of the verified installation. If using Incoming Webhook, store the webhook URL per destination/installation and do not derive the URL from the channel ID. A webhook URL is typically tied to a specific installation configuration; when changing channels or reinstalling, re-verify the corresponding webhook.

With multi-tenant setups, do not keep a single global SLACK_BOT_TOKEN if each tenant has its own installation. Use an installation repository/secret reference to resolve credentials per tenant, workspace, and destination.

## 6. Managing Secrets via a Secret Manager

Common credentials in a Slack integration:

| Secret | Purpose | Storage Method |
|---|---|---|
| Bot token (xoxb-...) | Calling Slack Web API with bot scopes | Secret manager, encrypted and access-controlled per installation |
| User token (xoxp-...) if any | Calling API under user authorization | Secret manager, bound to user/installation |
| Incoming Webhook URL | Sending messages via webhook endpoint | Secret manager; treat the entire URL as a credential |
| Signing secret | Verifying HTTP request signatures | Application-level secret manager |
| App-level token (xapp-...) | Opening a Socket Mode connection | Secret manager, restricted to authorized workloads |
| OAuth client secret | Exchanging authorization codes/refresh tokens | Application-level secret manager |
| Refresh token | Requesting a new access token when rotation is enabled | Encrypted and updated atomically after refresh |

Prefer the platform's or cloud provider's secret manager, KMS, Vault, or an equivalent mechanism. Workloads should only have read access to the secrets needed for their environment/tenant. Use workload identity or machine-to-machine authentication instead of baking secret manager credentials into the image.

If the platform only supports environment variable injection, provide secrets at runtime via deployment secrets; do not write real values into Dockerfiles, committed Compose files, public Helm values, or shell history. Restrict read access to the process environment and do not dump the entire environment when debugging.

Example secret references in configuration:

~~~yaml
notifications:
  slack:
    bot-token: ${SLACK_BOT_TOKEN:}
    signing-secret: ${SLACK_SIGNING_SECRET:}
    app-token: ${SLACK_APP_TOKEN:}
~~~

The empty default values in the example cause the application to fail startup if the profile requires those credentials. If the configuration uses Secret Manager directly, bind a secret reference and resolve it via a provider instead of storing plaintext secrets in application.yml.

## 7. Preventing Secrets from Appearing in Logs or Artifacts

Places where credentials are often accidentally exposed:

- Logging HTTP requests/responses containing the Authorization header.
- Logging the full Incoming Webhook URL when an exception occurs.
- Printing SlackProperties or environment variables at startup.
- Passing secrets via command line, build arguments, or Docker image layers.
- Saving tokens in a .env file and committing it.
- Attaching tokens to exception messages or telemetry tags.
- Sending full response URLs or interactive payloads to the logging system.

Create a redaction policy for fields such as token, authorization, secret, webhook_url, response_url, and client_secret. Do not rely on the production log level being INFO to protect secrets; HTTP client errors or temporary debug settings can still print data.

When diagnostics are needed, log the installation ID, log-safe team ID, method, HTTP status, Slack error code, and correlation ID. Do not log tokens or webhook URLs. You can log a one-way fingerprint of the credential version if you need to distinguish rotations without exposing the credential.

## 8. Rotating Credentials Safely

Credentials need a lifecycle: create, distribute, use, rotate, revoke, and delete. For a bot token or webhook URL, the change process may include:

1. An administrator performs a reinstall/reauthorization or creates a new webhook through Slack-supported mechanisms.
2. Receive the new credential via a secure OAuth/API response.
3. Verify the installation, workspace, scopes, and destination.
4. Write the new credential to the secret manager or installation store, incrementing credential_version.
5. Update the secret reference for the workload or invalidate the client cache.
6. Run a smoke test to a verified test/target channel.
7. Shift traffic to the new credential.
8. Revoke the old credential once no workers or requests still need it.

Do not delete the old credential before the new credential is stored and verified. If Slack token rotation is enabled, the refresh token may be rotated on every refresh; update the new access token and refresh token in the same transaction/version change. Do not use refresh token rotation to request new scopes.

If a token is unexpectedly revoked, mark the installation as needing reauthorization, stop infinite retries, and notify administrators via an appropriate operational channel. Do not automatically redirect delivery to another workspace's token.

## 9. Pinning Consistent Slack SDK Versions

The Java Slack SDK has multiple artifacts that can coexist in an application:

- com.slack.api:slack-api-client for the Web API client.
- com.slack.api:slack-api-model for request/response models.
- com.slack.api:bolt for the Bolt framework.
- com.slack.api:bolt-servlet for the HTTP servlet adapter.
- com.slack.api:bolt-socket-mode for the Socket Mode adapter.

Only add the artifacts you need. If using Bolt HTTP or Socket Mode, keep related Slack SDK artifacts on the same compatible release line. Do not let transitive dependencies pull a different version into runtime.

### Maven

Manage versions centrally using a property:

~~~xml
<properties>
    <slack-sdk.version>PINNED_VERSION</slack-sdk.version>
</properties>

<dependencies>
    <dependency>
        <groupId>com.slack.api</groupId>
        <artifactId>slack-api-client</artifactId>
        <version>${slack-sdk.version}</version>
    </dependency>
    <dependency>
        <groupId>com.slack.api</groupId>
        <artifactId>bolt</artifactId>
        <version>${slack-sdk.version}</version>
    </dependency>
</dependencies>
~~~

PINNED_VERSION is a placeholder; replace it with a tested and approved version. If the project uses servlet or Socket Mode, add the corresponding adapter on the same version line. Do not use LATEST, open version ranges, or uncontrolled snapshots for production.

### Gradle

Versions can be managed centrally using a version catalog:

~~~toml
[versions]
slackSdk = "PINNED_VERSION"

[libraries]
slack-api-client = { module = "com.slack.api:slack-api-client", version.ref = "slackSdk" }
slack-bolt = { module = "com.slack.api:bolt", version.ref = "slackSdk" }
~~~

When adding bolt-servlet or bolt-socket-mode, declare the same version reference if the corresponding artifact is used. Do not repeat version declarations across multiple modules, as that easily causes version drift during upgrades.

## 10. Slack SDK Upgrade Process

Do not upgrade dependencies directly in production without compatibility testing. The process should include:

1. Review the Slack SDK release notes/changelog and breaking changes.
2. Check which Java and Spring Boot versions the new release supports.
3. Upgrade related Slack SDK artifacts together.
4. Inspect the dependency tree to detect overridden or duplicate versions.
5. Run unit tests for request builders, response parsing, and error classification.
6. Run Bolt event/action routing tests if the application uses Bolt.
7. Run integration tests against a test Slack workspace.
8. Package the image and deploy to staging.
9. Monitor startup errors, API rejections, 429s, timeouts, and delivery latency.
10. Only promote to production when smoke tests and metrics meet criteria.

Command to inspect the dependency tree:

~~~bash
mvn dependency:tree -Dincludes=com.slack.api
~~~

With Gradle:

~~~bash
./gradlew dependencyInsight --dependency slack-api-client --configuration runtimeClasspath
~~~

These commands are for operators/build pipelines checking dependencies; use the exact configuration and artifact names in your project. Record the deployed version in build metadata/SBOM so it can be cross-referenced during production investigations.

## 11. Example Environment Configuration and Secret Injection

A deployment can inject non-secret configuration variables and secrets separately:

~~~text
SPRING_PROFILES_ACTIVE=prod
SLACK_PROD_TEAM_ID=T01234567
SLACK_PROD_CHANNEL_ID=C01234567
SLACK_BOT_TOKEN=<injected-secret>
SLACK_SIGNING_SECRET=<injected-secret>
~~~

Placeholders in the example are not real values. Secrets are retrieved by the platform from the secret manager and injected when the workload starts. Do not put real values into committed manifest files.

If using Kubernetes, you can reference Secrets via secretKeyRef or CSI Secret Store per cluster policy. Restrict the service account to read only the required secrets. If using a cloud secret manager, grant permissions via workload identity and resolve only the secret path matching the environment.

With multi-tenant setups, deployment configuration only holds bootstrap information; each installation's bot token and webhook URL should reside in the installation store/secret vault and be resolved per tenant/workspace. Do not try to stuff all tenant tokens into a fixed set of environment variables.

## 12. Validating Configuration Before Enabling the Sender

Startup validation should detect missing or incorrect configuration early:

- The active profile is clearly identified.
- enabled=true with no destinations: fail startup.
- Web API mode missing bot token/installation resolver: fail startup or mark integration unavailable per policy.
- Incoming Webhook mode missing webhook secret for a destination: do not enable that destination.
- HTTP Events/Interactivity mode missing signing secret: do not accept callbacks.
- Socket Mode missing app-level token: do not start the Socket Mode connection.
- Channel ID does not belong to the configured workspace/installation: fail health check or keep the integration disabled.
- Timeout, retry, and queue configurations are within valid bounds.
- SDK artifacts do not have unexpected version mismatches.

Do not verify credentials by sending a production message every time the application starts. You can check formats/references and resolve secrets; check actual permissions via a health check or intentional smoke test, separated from the startup path if needed to avoid generating traffic.

### Health Checks and Readiness

Distinguish:

- **Liveness:** the process is alive; does not depend on Slack API availability.
- **Readiness:** the application has loaded required configuration, connected to the database/queue, and is ready to accept work.
- **Slack integration health:** credentials/installation/destination can call Slack; can be checked on a schedule or via a controlled smoke test.

Do not let temporary Slack unreachability fail the liveness probe and cause a continuous restart loop. If the integration is not ready, readiness can reflect status according to product policy; workers should keep jobs in the queue and retry per delivery policy.

## 13. Post-Deploy Smoke Test

The smoke test confirms the newly deployed workload is using the right environment:

1. Read the active profile and selected destination key.
2. Resolve the installation/credential for the correct environment.
3. Verify team_id and channel mapping before sending.
4. Send a clearly labeled test message to the designated test/ops channel.
5. Check Web API ok=true or the Incoming Webhook success response contract.
6. Record the message reference and result in the redacted deployment log.
7. Confirm no test message appeared in another environment's workspace/channel.

Do not run a production smoke test by sending fake notifications to user channels without an approved policy. You can use a dedicated health-check channel or a non-message-creating permission check if an appropriate API exists. Smoke tests must be idempotent or clearly identifiable so operators know it is a deployment check.

## 14. Rolling Back When Configuration or SDK Causes Errors

When a new deployment causes delivery errors:

- Identify whether the error stems from profile, destination, credential, scope, or SDK version.
- Stop or pause the sender if there is any risk of sending to the wrong workspace/channel.
- Keep the outbox and attempt history; do not clear the queue to hide errors.
- If the error is caused by configuration, restore the last known-good configuration version.
- If the error is caused by the SDK, roll back the artifact/image to a tested version.
- If a token has already been rotated, do not restore the old revoked token; complete the new OAuth/credential flow.
- Invalidate client caches after rollback or token change.
- Re-run the smoke test in the proper environment.
- Monitor backlog, 429s, API-level ok=false, and delivery latency before resuming workers.

Keep configuration and image versions independently rollbackable. Do not let an image rollback accidentally overwrite a new secret or restore another environment's channel destination.

## 15. Environment Deployment Checklist

- Each environment has a clearly defined profile and Slack destination.
- Local/test/staging do not hold credentials capable of sending to production channels.
- Destinations use channel IDs and are verified to belong to the right workspace/installation.
- Tenant/workspace mapping is checked before sending.
- Bot tokens, webhook URLs, signing secrets, app tokens, and OAuth secrets reside in a secret manager or secret injection.
- Secrets are absent from source code, build args, images, logs, and exceptions.
- Credentials have an owner, version, and rotation/revocation procedure.
- Spring ConfigurationProperties binds configuration centrally and startup validation catches missing/invalid entries.
- delivery-mode and corresponding credentials are validated consistently.
- Slack SDK artifacts are pinned and kept on the same compatible version line.
- Dependency tree/SBOM is checked in the build pipeline.
- Upgrades include unit tests, Bolt routing tests, integration tests, and staging smoke tests.
- Liveness/readiness do not cause restart loops when Slack temporarily fails.
- Smoke tests confirm the right workspace/channel after deployment.
- Rollbacks preserve valid new credentials and do not delete the outbox.
- Logs/metrics record only redacted diagnostic information.

Managing destinations, secrets, and SDK versions by environment prevents notifications from going to the wrong workspace, reduces credential exposure risk, and makes deployments and rollbacks predictable. Use profiles to select destinations, a secret manager to supply credentials to the right workloads, ConfigurationProperties to validate configuration, and a consistently pinned Slack SDK version. After each change, verify the installation/channel, run a controlled smoke test, and monitor delivery before enabling full traffic.
