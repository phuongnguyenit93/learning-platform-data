# Separating Apps, Destination Accounts, and Secrets Across Environments

A Java/Spring application typically runs across multiple environments such as development, staging, and production. Each environment has different data, users, access permissions, and blast radius. The Slack integration must also be separated accordingly: which Slack app is installed, which workspace it operates in, which channels receive notifications, and which set of secrets the application uses.

If staging mistakenly uses a production bot token or Incoming Webhook, a test run can send notifications into a live operational channel. Conversely, if production mistakenly uses a test app, notifications may miss the right workspace or lack required permissions. Therefore, manage the **Slack app**, **destination**, and **authentication secrets** separately for each environment, and verify that they match at application startup.

## 1. Distinguishing App, Workspace, Accounts, and Channels

These concepts are related but cannot be used interchangeably:

- **Slack app:** an integration configuration created in the Slack API. The app defines the bot user, OAuth scopes, Event Subscriptions, interactivity features, Incoming Webhooks, and related settings. An app has an App ID and its own tokens or secrets.
- **Workspace:** the Slack space to which users and channels belong. An app can be installed in one or more workspaces if policies and settings allow.
- **User account:** the identity of a member in a workspace. Users can grant permissions to an app or interact with a bot, but a user account is not the application's bot token.
- **Bot user:** the bot identity used by the app when taking actions in a workspace after the app is installed and authorized.
- **Channel or conversation:** the specific destination receiving messages. Channels have their own IDs; channel names can change and should not be the sole identifier in routing configuration.
- **Installation:** installing an app into a workspace or Slack-supported context. An installation produces credentials and permission scopes bound to the installation target.

For example, `support-notifier-staging` and `support-notifier-production` can be two separate Slack apps. The staging app is installed in a test workspace and posts to a test channel; the production app is installed in the operational workspace and posts to official alert channels. Each app has its own App ID, bot token, Signing Secret, and webhook configuration.

## 2. Why Environment Separation Is Necessary

Separating environments helps control risk and makes test outcomes predictable.

### Prevent Test Notifications from Entering Real Workplaces

Automated tests may generate bursts of events, send mock content, or deliberately trigger errors. If a production webhook is shared, those messages can clutter operational channels and mislead on-call engineers into thinking an incident occurred. A dedicated test workspace or channel lets the team test content, Block Kit, threads, and routing without affecting real recipients.

### Limit Permissions and Blast Radius

The production app should only have the scopes and access needed for production business operations. The development app may need extra testing permissions, which should never automatically appear in the production app. When a token is leaked or needs revocation, separating apps limits the blast radius and allows replacing only the affected environment's credentials.

### Keep Configuration and Data Independent

Workspaces, channels, bot users, event subscription URLs, and interactivity rules can differ between environments. Separating configuration lets staging verify the entire notification path with test data before release.

### Simplify Auditing and Incident Response

When each environment has its own App ID and credentials, logs can record the environment name, App ID, team/workspace ID, and channel ID (without logging tokens). Operations teams can quickly identify which app sent a notification and which credentials need to be revoked or rotated.

## 3. Model for Separating Apps and Workspaces

For applications with independent development environments, the easiest model to control is usually one Slack app per environment and a separate test workspace if the organization can provide one.

| Component | Development | Staging | Production |
|---|---|---|---|
| Slack app | App for coding and testing | App mirroring release configuration | Official operational app |
| Workspace | Sandbox/dev workspace | Testing or sandbox workspace | Organization's operational workspace |
| Bot user | Dev bot | Staging bot | Production bot |
| Target channel | `#dev-notifications` | `#staging-notifications` | Approved operational channel |
| OAuth scopes | Minimal for testing | Matches staging needs | Minimal for production |
| Event/interaction URL | Dev endpoint or controlled tunnel | Staging endpoint | Production endpoint |
| Secrets | Dedicated dev secrets | Dedicated staging secrets | Production secrets with strict access control |

Channel names in the table are examples only. In real configuration, store Slack-issued channel IDs and verify the app has been invited or has access to those channels. Do not infer workspace or access permissions from channel names.

### When Can a Single App Be Shared?

In a small experiment, a team might use a single app with one sandbox workspace and a dedicated channel. However, sharing an app across staging and production increases the risk of mixing up endpoints, mixing up tokens, unintentionally altering scopes, or shipping test configurations into the live environment.

If sharing an app is unavoidable, enforce strict controls: target installation and workspace are explicitly identified; secrets are distributed per environment; channel IDs are allowlisted; and the production deployment checks App ID, Team ID, and destination before sending. This approach carries more operational conditions than separating apps.

## 4. Separating Secret Types

Slack has multiple credential types serving different purposes. Do not lump them into a single generic `SLACK_TOKEN` variable, as it becomes easy to misuse a type or grant overly broad permissions.

| Value | Purpose | Identifier example | How to protect |
|---|---|---|---|
| Bot token | Call Slack Web API with bot permissions in an installation | Usually starts with `xoxb-` | Secret manager; restrict read access by environment |
| App-level token | Open Socket Mode connection when the app uses it | Usually starts with `xapp-` | Secret manager; grant only needed scopes such as `connections:write` |
| Signing Secret | Verify HTTP request signatures sent from Slack | Do not rely on a prefix to identify | Secret manager; readable only by callback-receiving services |
| Incoming Webhook URL | Post payloads to a configured channel | HTTPS URL issued by Slack | Treat as a credential; do not log or commit to Git |
| OAuth client secret | Participate in OAuth flow if app implements OAuth installation | App configuration secret | Secret manager; restrict access and rotate per policy |

These values are not interchangeable. The bot token calls APIs; the Signing Secret verifies incoming requests; the app-level token opens Socket Mode connections; the webhook URL posts to a configured destination. Create and distribute only the credential types an environment genuinely needs.

### Do Not Put Secrets in Source Code or Committed Configuration Files

Do not put real values in `application.yml`, committed `.env` files, Docker images, public manifests, guides, or shell commands saved in shared history. Configuration files in the repository should contain only environment variable names or secret references.

The example below uses placeholders and environment variables without real credentials:

```yaml
app:
  environment: ${APP_ENV}

slack:
  app-id: ${SLACK_APP_ID}
  team-id: ${SLACK_TEAM_ID}
  bot-token: ${SLACK_BOT_TOKEN}
  signing-secret: ${SLACK_SIGNING_SECRET:}
  app-token: ${SLACK_APP_TOKEN:}
  webhook-url: ${SLACK_WEBHOOK_URL:}
  destination-channel-id: ${SLACK_CHANNEL_ID}
```

Empty defaults are appropriate only when the corresponding feature is disabled. When production requires the Web API, the application should refuse to start or refuse to activate sending if `SLACK_BOT_TOKEN` is missing. If using the Events API, `SLACK_SIGNING_SECRET` must be present on the callback-receiving service. If using Socket Mode, `SLACK_APP_TOKEN` must be supplied to the listener. Do not silently fall back to another environment's defaults.

## 5. Configuring Spring by Environment

Spring Profiles help select the right configuration when running locally, in staging, or in production. Profiles are a configuration selection mechanism, not a secret store, and they do not isolate credentials on their own.

A possible structure:

```text
src/main/resources/
  application.yml
  application-dev.yml
  application-staging.yml
  application-prod.yml
```

The shared file declares the structure and environment variable names. Profile-specific files can contain non-sensitive values such as timeouts, feature flags, or secret reference names. Actual credentials are injected via a secret manager, runtime environment variables, or the deployment platform's secret mechanism.

Example profile files selecting only environment names and behavior:

```yaml
# application-staging.yml
app:
  environment: staging

slack:
  enabled: true
  delivery-mode: web-api
  allow-direct-message: false
```

```yaml
# application-prod.yml
app:
  environment: production

slack:
  enabled: true
  delivery-mode: web-api
  allow-direct-message: false
```

Values for `SLACK_BOT_TOKEN`, `SLACK_APP_ID`, `SLACK_TEAM_ID`, and `SLACK_CHANNEL_ID` are injected separately when deploying each profile. Do not copy files containing secrets from staging to production.

### Typed Configuration Binding

In Spring Boot, you can group configuration into a class using `@ConfigurationProperties` and validate it on initialization. The example below illustrates the structure; package names and bean registration depend on the project:

```java
@ConfigurationProperties(prefix = "slack")
@Validated
public record SlackProperties(
        boolean enabled,
        String appId,
        String teamId,
        String botToken,
        String signingSecret,
        String appToken,
        String webhookUrl,
        String destinationChannelId,
        String deliveryMode) {

    @AssertTrue(message = "Slack requires a bot token for Web API delivery")
    public boolean isBotTokenConfiguredForWebApi() {
        return !enabled || !"web-api".equals(deliveryMode)
                || (botToken != null && !botToken.isBlank());
    }
}
```

In production code, separate validation by delivery mode and enabled features. For example, require the Signing Secret only if receiving HTTP Events API requests; require the app-level token only if using Socket Mode; require the webhook URL only if sending via Incoming Webhooks. Do not log the entire properties object because it may contain credentials.

## 6. Checking the Destination Before Sending

Having a valid token is not enough to guarantee notifications go to the right place. You must verify alignment across the application environment, Slack app, workspace installation, and channel.

A routing configuration should include at minimum:

- Application environment identifier, such as `development`, `staging`, or `production`.
- App ID corresponding to the Slack app approved for the environment.
- Team ID or workspace ID of the target installation.
- Channel IDs allowlisted for the notification type.
- Delivery mode: Web API or Incoming Webhooks.
- Enabled/disabled sending state and fallback policy if delivery fails.

Before sending, verify the following conditions:

1. The runtime environment is explicitly identified and in the supported list.
2. Configured App ID and Team ID match the installation that issued the credential.
3. The channel ID belongs to the expected workspace and is in the environment's allowlist.
4. Required credentials have been loaded from the secret store and are non-blank.
5. Production must not point to a sandbox workspace or channel, unless this is an approved testing configuration.
6. Development and staging must not use production credentials.

If a critical check fails, block sending and raise a clear configuration error. A notification that fails to send is usually easier to catch than a test notification accidentally appearing in a production channel.

### Routing by Channel ID

Avoid logic like `if (environment.equals("prod")) channel = "#alerts"`. Channel names can change, collide across workspaces, and do not prove the bot has permission to post there. Configure channel IDs separately per environment while verifying the installation and access permissions.

Routing configuration example:

```yaml
slack:
  routing:
    deployment: ${SLACK_DEPLOYMENT_CHANNEL_ID}
    operations: ${SLACK_OPERATIONS_CHANNEL_ID}
    support: ${SLACK_SUPPORT_CHANNEL_ID}
```

These variables must be supplied from each environment's own configuration. For production notifications, use a centrally governed channel ID allowlist that requires approval to change.

## 7. Managing Multiple Workspaces and OAuth Installations

A Slack application can be distributed or installed in multiple workspaces. In that case, a single bot token cannot be assumed to represent every installation. Tokens and installation details can vary by workspace, enterprise, or user context supported by the application.

If the application serves only one fixed workspace per environment, configuring one explicit installation may suffice. If the product lets multiple customers self-install the app, persist installations keyed by the appropriate identifier, such as enterprise/team and user when required by the OAuth context. When receiving events, the application must resolve the right corresponding installation before calling the Web API.

An installation store should manage in a controlled manner:

- App ID and related workspace/enterprise identifiers.
- Bot user ID and bot metadata needed for routing.
- Tokens encrypted or protected by appropriate secret/encryption mechanisms.
- Granted scopes and installation/update timestamps.
- Installation status, revocation, and token rotation if applicable.

Do not write plaintext tokens to log tables or return tokens in admin APIs. Restrict installation store read/write access by service account, encrypt sensitive data at rest and in transit, and maintain an audit trail for installations, scope changes, token updates, and app uninstallations.

With OAuth installations, the callback flow must verify `state` to prevent CSRF, verify workspace/app context, and store the result for the right installation. Do not accept a callback and bind a token to an environment based solely on a workspace name sent by the client.

## 8. Secret Lifecycle: Provisioning, Rotation, and Revocation

Credentials are not immutable configuration. Tokens can leak, administrators can change scopes, apps can be reinstalled, or installations can be revoked. A lifecycle management process is necessary:

### Provisioning

1. Create the Slack app for the right target environment and workspace.
2. Declare OAuth scopes, event subscriptions, and needed features following least privilege.
3. Install the app into the right workspace and confirm the bot user has access to needed channels.
4. Place the token, Signing Secret, or webhook URL into the right environment's secret manager.
5. Grant secret read access only to required service accounts, without sharing broadly across the whole team or pipeline.
6. Run a controlled connectivity test to an approved test channel.

### Rotation

When Slack or internal policy requires changing credentials, update the secret in the target environment, deploy or reload via a supported mechanism, verify send/receive succeeds, and then revoke the old credential once safe. If a credential is leaked, prioritize immediate revocation per incident response procedures; do not wait for the next release cycle.

Do not assume every token type shares the same rotation procedure. OAuth tokens, app-level tokens, Signing Secrets, and webhook URLs have distinct administrative workflows. Follow Slack's capabilities and organizational security policies.

### Revocation and App Uninstallation

When an environment is decommissioned or an app is no longer used, revoke credentials and uninstall the installation per procedure. Remove secrets from the secret store, pipeline variables, and related configuration copies. Check deployment logs to ensure no workloads are still using revoked credentials.

## 9. Safe Delivery via CI/CD

Pipelines should separate configuration by environment and allow only authorized jobs to read corresponding secrets. For example, staging jobs receive only staging secrets; production jobs receive production secrets only after organizational approval gates.

Practical principles:

- Never put secrets into build arguments, image layers, artifacts, caches, or pipeline outputs.
- Do not print all environment variables while debugging.
- Use secret references or workload identity when supported by the platform, instead of storing long-lived credentials in the repository.
- Separate service accounts and secret read permissions by environment.
- Deploy production manifests/app configs only from reviewed and approved sources.
- Verify App ID, Team ID, channel allowlist, and environment before enabling sending.
- Use a test channel for smoke tests; do not generate fake notifications in live operational channels.
- Mask tokens, webhook URLs, and Signing Secrets in exceptions, traces, metrics labels, and logs.

A safe check is running a smoke test with an environment-prefixed message, such as `[STAGING] Slack integration check`, to a designated staging channel. Production can verify configuration and permissions with a controlled verification step; send test notifications to a production channel only when operational procedures explicitly allow it.

## 10. Common Configuration Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Staging uses production bot token | Test messages appear in the live workspace | Dedicated secrets per environment and Team ID/App ID checks |
| Production uses staging webhook | Operational notifications go to the wrong channel or workspace | Configure webhooks per environment; check destination before sending |
| Using channel names instead of IDs | Misrouting when names collide or change | Store channel ID and workspace ID |
| Using one `SLACK_TOKEN` variable for all token types | Wrong API calls or failed request verification | Separate names for bot token, app token, and Signing Secret |
| Committing `.env` or `application-prod.yml` with secrets | Credentials exposed via Git, artifacts, or copies | Commit placeholders and secret references only |
| Granting overly broad scopes to production app | Larger blast radius if credentials leak | Least privilege and periodic scope reviews |
| Not checking installation or bot membership | Send API fails or bot cannot enter channel | Verify app installation and bot access to destinations |
| Logging full requests/responses | Tokens, webhooks, or sensitive data appear in logs | Redact sensitive fields and limit log content |
| Sharing an app with mismatched callback configs | Events arrive at the wrong service or environment | Separate apps or callback routing with strict installation checks |

## 11. Checklist Before Enabling Notifications in an Environment

- [ ] Slack app is clearly designated for this environment.
- [ ] App is installed in the right workspace and the installation is active.
- [ ] App ID, Team ID, and bot user ID match expected configuration.
- [ ] OAuth scopes include only needed permissions.
- [ ] Bot has been invited or has access to the target channel.
- [ ] Channel ID belongs to the environment's allowlist.
- [ ] Bot token, Signing Secret, app-level token, and webhook URL are stored separately by purpose and environment.
- [ ] Secrets do not appear in Git, images, artifacts, logs, or CI/CD outputs.
- [ ] Application validates required configuration at startup.
- [ ] Smoke test posts to the right environment's test channel.
- [ ] Processes exist for rotating and revoking credentials.
- [ ] Logs and metrics do not expose secrets.

## 12. Design Principles to Maintain

Each environment requires a verifiable integration identity and destination. The Slack app defines configuration and permissions; the workspace defines the installation space; the channel ID defines the recipient; and credentials define what permissions the application can use. These components must be configured in sync.

In Java/Spring, bind configuration by profile, retrieve secrets from a secret store, verify App ID/Team ID/channel before sending, and restrict service account permissions. For multi-workspace applications, store installations by proper identifiers instead of using a single global token. These controls ensure notifications reach the right recipients and reduce the risk of a change or incident in one environment impacting another.
