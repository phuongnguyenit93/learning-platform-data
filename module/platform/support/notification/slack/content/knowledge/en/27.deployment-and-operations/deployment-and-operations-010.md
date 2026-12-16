# Procedures for Changing Channels, Swapping Webhooks, Rotating Tokens, and Rolling Back Configuration

Changing a Slack notification destination or credential is an operational change that can drop alerts, post to the wrong channel, or trap workers in retry loops. Execute changes through a versioned process: inspect current configuration, prepare the new destination and credentials, validate before activation, shift traffic in a controlled manner, monitor results, and only then revoke old configuration. If failures occur, roll back to the previous version before old credentials are revoked.

In a Java/Spring application, destination configuration and secrets should be managed separately. Configuration describes channels, transports, priorities, and secret references; the secret manager holds the actual webhook URLs or tokens. Every change produces an immutable config version so workers mid-flight can finish with their claimed snapshot while new workers pick up the active version.

## 1. Change Scopes to Distinguish

A request to "change Slack channel" can refer to several distinct operations:

| Change | Modified Component | What to Verify |
|---|---|---|
| Change Web API target channel | Channel ID in routing config | Bot has access and permission to post to the new channel |
| Change Incoming Webhook channel | New webhook URL bound to new channel | Provision a new webhook and verify the bound channel |
| Replace leaked webhook URL | Secret value/secret version | Disable or revoke the old webhook via Slack-supported mechanisms |
| Rotate bot token | Bot access token, possibly with refresh token | Scopes, installation, workspace, and OAuth flow |
| Rotate app-level token | Token for Socket Mode or app-level APIs | `connections:write` scope and active connections |
| Rotate signing secret | Secret verifying inbound HTTP requests | Every instance uses matching secrets during transition |
| Change thread routing | Channel ID and `thread_ts`/parent message mapping | Parent message exists and belongs to the right channel |

Avoid using generic terms like "token" in change tickets. Specify the exact credential type, Slack app, workspace/installation, environment, owning service account, and consuming components.

## 2. Channel IDs, Channel Names, and Access Permissions

In routing configurations, prefer **channel IDs** over channel names. Channel names can change; IDs let the application target the exact conversation in Web API calls. Channel names remain useful for operational documentation and display, but should never be the sole identifier for sending messages.

Before switching to a new channel, verify:

- The channel belongs to the right workspace and environment.
- The channel ID was obtained from a verified Slack workspace/app.
- The bot user has been invited to the channel if membership is required.
- The bot token holds required scopes, typically including **chat:write** for posting.
- Private channels grant appropriate access; never assume permission just from knowing a channel ID.
- The channel is not archived and is not blocked by internal policies.
- Channel owners know the cutover time and notification purpose.

Do not auto-create channels or auto-invite bots during routing changes unless administrative permissions were explicitly granted. Creation and invitations should be performed by authorized workspace admins and recorded in the change ticket.

## 3. How Incoming Webhooks Bind to Channels

An Incoming Webhook URL is issued to a Slack app installation and bound to a target conversation. The URL acts as a credential capable of posting messages into its configured channel. Therefore, changing channels usually means provisioning a brand-new webhook for the new channel and updating the secret reference used by the sender.

For Incoming Webhooks:

- Never treat a webhook URL as a public API endpoint whose channel changes by editing path parameters.
- Never put webhook URLs into YAML files, source code, tickets, chats, or logs.
- Never assume payloads can override the destination channel bound to a webhook.
- Never delete an old webhook before the new webhook is tested and traffic has shifted.
- Record the channel/workspace returned or displayed by Slack during provisioning to cross-check against routing config.

With Web API **chat.postMessage**, the channel ID sits in the request payload and is controlled by routing config, while the bot token acts as the authentication credential. Verify bot membership and posting permissions for the target channel. Because the two transports change destinations differently, never apply a webhook-replacement runbook verbatim to the Web API.

## 4. Separating Routing Configuration from Secrets

Routing config should contain metadata and secret references. Actual secret values are resolved only at runtime from the secret manager:

~~~yaml
slack:
  config-version: "2026-12-13.2"
  active-route: "payments-oncall"
  routes:
    payments-oncall:
      transport: incoming-webhook
      workspace-key: "prod-main"
      destination-type: channel
      channel-id: "C0123456789"
      channel-label: "payments-oncall"
      webhook-secret-ref: "secret://prod/slack/payments-oncall/webhook-v2"
      enabled: true
      priority: high
    platform-alerts:
      transport: web-api
      workspace-key: "prod-main"
      destination-type: channel
      channel-id: "C0987654321"
      channel-label: "platform-alerts"
      bot-token-secret-ref: "secret://prod/slack/platform-bot/access-v4"
      enabled: true
      priority: critical
~~~

Secret reference strings here are illustrative, not mandatory syntax for any specific provider. Your application's secret manager adapter must resolve references scoped by environment and service identity.

Never store plaintext secrets alongside secret references in the same file. Never embed actual tokens or webhook URLs inside secret reference names. Configs can live in reviewed config repositories; real credentials must stay in audited, access-controlled secret stores.

## 5. Using Versioned Config and Immutable Snapshots

Every channel, webhook, or token change should produce a new config version. Workers claiming notifications should record the version used to aid investigations and rollbacks:

| Field | Meaning |
|---|---|
| config_version | Selected routing/credential reference version |
| route_key | Logical route name such as payments-oncall |
| transport | incoming-webhook or web-api |
| destination_id | Verified channel ID |
| credential_version | Resolved secret version |
| activated_at | Timestamp when config took effect |
| change_id | Linked ticket or change record |

Never write credential values into outbox rows. Store only `config_version` and `route_key`; workers resolve secrets for that version at send time. For strict audits, record the selected secret version ID or secret reference, never the secret value.

Config snapshots should be fully validated before publishing to runtime. In Spring, wrap configuration in a bean holding an **AtomicReference<ValidatedSlackConfig>**; the loader builds and validates the new object before swapping the reference. Avoid mutating fields piecemeal while other worker threads are reading.

## 6. General Change Workflow

A production change should pass through these gates:

1. **Request:** define reason, scope, owner, environment, and execution window.
2. **Inventory:** confirm active route, transport, workspace, channel ID, and credential version.
3. **Prepare:** provision new channel access or credentials.
4. **Validate:** verify format, scopes, destination, and secret retrieval.
5. **Canary:** send a controlled test notification.
6. **Activate:** switch the route to the new config version atomically.
7. **Observe:** watch success, errors, queue age, 429s, and message destination.
8. **Drain:** let jobs running on the old version finish or handle per policy.
9. **Retire:** revoke old credentials once no consumers remain.
10. **Close:** archive results, approvers, final version, and rollback plan.

Never skip validation/canary gates just because a change seems trivial. A bad webhook URL or missing token scope can push the entire notification queue into retries.

## 7. Preflight Checks Before Changing Channels

Before creating or switching a route, record the baseline:

| Information | Example to Record |
|---|---|
| Slack app | App ID or internal app name |
| Workspace | Workspace/installation key |
| Route key | payments-oncall |
| Transport | Incoming Webhook or Web API |
| Current channel | Channel ID and label |
| Current credential | Secret reference + version |
| Traffic | Notifications/minute, priorities, and message types |
| Owner | Team owning the route and channel |
| Consumers | Pods/services/workers reading the route |
| Rollback | Previous config version and still-valid credential |

Confirm the current route is healthy via recent metrics and logs. Record pending backlog, success rate, terminal failures, 429s, and oldest notification age for post-cutover comparison.

If queues are already backlogged or Slack is throttling, avoid making major routing changes simultaneously. Pick a low-traffic change window or ensure close monitoring.

## 8. Preparing the New Channel

For a new channel:

1. Confirm the channel exists in the right workspace.
2. Confirm its name, purpose, owner, and audience.
3. Obtain the channel ID from Slack or a trusted admin tool.
4. Confirm public/private visibility and membership policies.
5. Invite the bot user if required.
6. Verify the bot can post messages via the selected transport.
7. Record the channel ID and label in the new config version.

Never guess channel IDs from channel names or fabricate IDs. Never check only that the channel exists; posting permissions must be tested using the exact app installation and bot token that will run in production.

If switching channels changes the audience, notify owners of both old and new channels. Verify whether messages containing sensitive data are authorized for the new audience. A technically successful route change is still a security incident if it delivers data to an unauthorized group.

## 9. Provisioning a New Webhook for a New Channel

For Incoming Webhooks, provisioning a new URL depends on how the app is installed and managed. Execute via your organization's Slack app configuration/OAuth installation flow:

1. Identify the exact Slack app and workspace installation.
2. Confirm Incoming Webhooks are enabled and the app holds required permissions.
3. Add or issue a webhook for the target channel via Slack-supported flows.
4. Capture the new URL from the Slack installation flow/response.
5. Verify the bound channel and workspace reported for the webhook.
6. Save the URL in the secret manager under a new secret name/version.
7. Grant read access on the new secret to the notification sender's service account.
8. Never paste the URL into tickets, terminal output, or logs.

If the OAuth flow returns `incoming_webhook` metadata, store `url`, `channel_id`, `channel`, and `configuration_url` separately per internal policy; only `url` needs secret-level protection. Channel metadata helps cross-checking, though it does not replace verifying the live workspace.

Never mutate an old webhook URL by appending a channel ID to query strings. Never assume changing a config label moves a webhook to another channel.

## 10. Verifying the New Webhook Before Activation

Incoming Webhooks have no completely side-effect-free permission check like some read APIs. The reliable check is sending a controlled test message to a test channel or to the target channel after owner approval.

Canary messages should:

- Carry an unmistakable prefix such as `[SLACK ROUTE CANARY]`.
- Include non-sensitive config version and change ID.
- Contain zero customer data or sensitive production details.
- State the expected route/channel.
- Be sent once—avoid blind retries if response timeout is uncertain.

After sending, operators confirm the message appears in the expected channel with proper formatting. If the request times out when the message may have posted, check the channel before sending another canary to avoid spam.

Never treat a canary as proof that end recipients read alerts. A canary confirms only that the transport and destination accept messages.

## 11. Switching Channels When Using the Web API

With the Web API, target channels are normally specified via channel ID in `chat.postMessage` payloads. Route change steps:

1. Confirm the active bot token belongs to the right app installation.
2. Check that the token holds the `chat:write` scope.
3. Verify the bot user can access the new channel.
4. Put the new channel ID into the new config version.
5. Call an appropriate channel/installation check API if needed.
6. Send a canary through the exact sender path and token workers will use.
7. Activate the new config version.

If the new channel is public and the bot has not joined, never assume it can post just because the channel is public. If the app relies on `chat:write.public`, inspect app scopes and policies; the simplest, most controllable approach is usually inviting the bot into the channel.

For threads, routing requires both a valid channel ID and `thread_ts`. `thread_ts` references a parent message inside that specific channel; never carry an old channel's `thread_ts` into a new channel. When switching channels, create or locate the new parent message and update thread mappings to match the new conversation.

## 12. Rotating Webhook URLs (Scheduled or Suspected Leak)

Webhook URL replacement falls into two cases:

- **Scheduled rotation:** old URL is uncompromised, rotated on a credential governance schedule.
- **Emergency rotation:** URL shows signs of exposure in logs/tickets or unauthorized usage.

For scheduled rotations, run two versions briefly in parallel to shift traffic cleanly. For credential leaks, prioritize disabling the exposed credential via Slack-supported mechanisms and accept a controlled interruption if necessary.

Scheduled rotation steps:

1. Provision a new webhook URL for the exact app/workspace/channel.
2. Save the new URL in the secret manager under a new version.
3. Verify the service account can read the new secret.
4. Send a canary using the new secret version.
5. Create a new config version pointing to the new secret reference.
6. Activate the new route.
7. Monitor deliveries and confirm workers resolve the new secret version.
8. Wait for jobs running on old config to complete or expire leases.
9. Revoke/disable the old webhook via Slack admin controls.
10. Mark the change complete and archive evidence.

Never delete the old secret from the secret manager until confirming zero workers, pods, or rollback paths still need it. Disable access first, then destroy per retention policy once the rollback window closes.

## 13. Rotating Bot Tokens When Using the Web API

Bot tokens (`xoxb-`) are issued to an app installation to call Web APIs within granted scopes. When rotating, keep the exact app, workspace, and installation context intact. Tokens can be revoked, lack scopes, or belong to another installation; having the right string prefix never proves a token works for your destination.

Manual or post-reauthorization bot token replacement steps:

1. Identify the Slack app, workspace, and installation to update.
2. Confirm required bot scopes for the sender, e.g., `chat:write`.
3. Run reauthorization/reinstall through app administration procedures.
4. Receive the new token from the Slack OAuth flow.
5. Store the new token in the secret manager under a new version.
6. Validate the new token via an appropriate auth-check API and verify the returned workspace/team.
7. Send a canary to a test channel using the new token.
8. Switch the config/installation pointer to the new version.
9. Watch for `invalid_auth`, `missing_scope`, `not_in_channel`, and destination errors.
10. Revoke the old token once rollout completes and no consumers remain.

Never overwrite all workspaces with a single token when serving multiple installations. Mappings must preserve app/workspace/installation relationships so credentials never cross tenant boundaries.

## 14. OAuth Token Rotation and Refresh Tokens

If a Slack app enables OAuth token rotation, refreshing access tokens follows a different flow from manual reauthorization. Systems typically persist both access tokens and refresh tokens; when an access token needs renewal, call the OAuth token endpoint with the current refresh token to receive a fresh pair.

Principles:

- Use the refresh token belonging to the exact installation.
- Allow only one process to refresh an installation's token at a time; use distributed locks or optimistic versioning.
- Persist the new access token and new refresh token atomically.
- After a successful refresh, use the new refresh token next time; discard the replaced token.
- Never let two pods refresh the same refresh token concurrently.
- If refresh fails because credentials expired or were revoked, mark the installation as needing reauthorization and alert owners.
- Never log OAuth request bodies, access tokens, refresh tokens, or token responses.

Conceptual flow:

~~~text
Installation token record version 8
  access_token_ref  -> secret/access-v8
  refresh_token_ref -> secret/refresh-v8

Acquire refresh lock for installation
  call oauth.v2.access with refresh token v8
  receive access token v9 + refresh token v9
  write both new secrets
  atomically update installation record to version 9
Release refresh lock
~~~

If you save the new access token while losing the new refresh token, the next refresh will fail. If you update the database pointer before new secrets finish writing, records can point to nonexistent secrets. Write new secret versions first, then update pointers/installation records atomically.

Token lifetimes and validity rules depend on Slack app configuration and active OAuth policies. Inspect real API responses and Slack documentation for app token rotation; never hardcode durations or assume refresh tokens are reusable.

## 15. Rotating App-Level Tokens and Signing Secrets

App-level tokens (`xapp-`) open Socket Mode connections; they do not replace bot tokens for `chat.postMessage`. When replacing an app-level token:

1. Confirm the new app-level token holds required scopes such as `connections:write`.
2. Save the new token in the secret manager.
3. Update the Socket Mode connection manager to open a new connection with the new token.
4. Wait for the new connection to receive `hello` and report healthy.
5. Drain/close the old connection within Slack connection limits.
6. Revoke the old token once the new connection stabilizes.

Signing secrets verify inbound HTTP requests from Slack. When rotating signing secrets, all ingress instances must switch synchronously. If your Slack/app workflow lacks dual-secret overlap support, schedule a clean cutover and avoid mixed rollouts where one pod accepts a request while another rejects it.

If implementing an overlap verifier during transition, permit only server-configured old/new secrets for a bounded overlap window. Drop the old secret after cutover. Never accept candidate secrets from request bodies or headers.

## 16. Activating Config Versions Atomically in Spring

Load new configs into a separate object and validate all routes, secret references, transports, and destinations before publishing. Structural example:

~~~java
import java.util.concurrent.atomic.AtomicReference;
import org.springframework.stereotype.Component;

@Component
public class SlackRouteConfigProvider {
    private final AtomicReference<ValidatedSlackConfig> active =
        new AtomicReference<>();

    public ValidatedSlackConfig current() {
        ValidatedSlackConfig config = active.get();
        if (config == null) {
            throw new IllegalStateException("Slack routing is not initialized");
        }
        return config;
    }

    public void activate(ValidatedSlackConfig candidate) {
        candidate.validate();
        active.set(candidate);
    }
}
~~~

`ValidatedSlackConfig` is an application-defined immutable object. File loading, secret metadata lookup, and validation must complete before `activate`. If validation fails, preserve the currently active config and alert; never publish partial configs.

Workers should snapshot config at the start of an attempt and record `config_version` on the attempt row. If a route changes mid-send, the active attempt can finish with its claimed snapshot while subsequent workers pick up the new version.

Never mutate Maps or nested properties shared across threads. Never reload files key-by-key in ways that let workers read half-old, half-new configuration.

## 17. Canaries and Gradual Rollouts

With multiple pods or routes, roll out new configs like a canary:

1. Load the new secret/config version onto one instance or small group.
2. Run config validation and smoke tests.
3. Switch a test route or small slice of non-critical notifications.
4. Observe responses, target channels, rate limits, latency, and queue age.
5. Expand scope in gated checkpoints.
6. Cut over all routes once metrics meet pass criteria.

Never split traffic randomly if critical alerts might land in an unapproved channel. For routing, base canaries on explicitly chosen routes or notification types—not random sampling of critical alerts.

Never dual-send all traffic to both old and new channels "just to be safe." Dual-sending creates duplicates, leaks messages to outdated audiences, and adds noise. Only dual-send for approved, time-bounded canaries with clear test content.

## 18. Draining Jobs Running on Old Config

Once a new config version activates, workers may still be processing jobs claimed under the previous version. Define an explicit policy:

- **Snapshot per attempt:** started attempts finish using the old config version; new jobs use the new version.
- **Re-evaluate before send:** workers recheck the active route right before the HTTP request; if the version changed, release the lease and reclaim under the new config.
- **Force drain:** stop claiming new jobs, drain in-flight attempts, then switch config.

For channel or webhook changes, snapshot-per-attempt is easy to audit and avoids changing destinations mid-flight. However, if an old destination must halt immediately due to leaked credentials or wrong audience, stop workers, revoke credentials, and handle in-flight jobs via incident procedures.

Never change destinations after an HTTP request starts and then log results as if sent to the new destination. Attempt records must accurately reflect the exact route and credential version used.

## 19. Post-Cutover Monitoring Criteria

Compare against pre-change baseline:

| Metric | What to Confirm |
|---|---|
| Sent/accepted rate | No unexpected drop |
| Terminal failure rate | No spike from auth, scope, or destination errors |
| HTTP 429 | No abnormal spike from rollout bursts |
| Timeouts/unknown | No sudden jump |
| Pending backlog | No sustained growth |
| Oldest notification age | Remains within SLA |
| Destination mismatch | Zero messages sent to wrong channels |
| Secret resolution failures | Zero instances lacking access to new secret |
| Config version distribution | All instances converged on target version |
| OAuth refresh failures | Zero installations stuck on old tokens |

Inspect logs/traces by `change_id` and `config_version`. You do not need to log full message bodies or tokens to verify cutover; use route keys, destination IDs, internal attempt IDs, and response categories.

Keep canary channels and test workflows isolated from production alert streams to avoid distracting responders.

## 20. Rollback Triggers

Roll back when any predefined trigger fires:

- Delivery success rate drops below threshold during the observation window.
- `invalid_auth`, `missing_scope`, `not_in_channel`, or webhook errors spike clearly.
- Canaries appear in the wrong channel or wrong workspace.
- Queue age exceeds SLA while backlog keeps climbing.
- One or more instances fail to resolve the new secret from the secret manager.
- Config versions fail to converge or runtime holds invalid routes.
- Alert content reaches an unauthorized audience.

For wrong-audience leaks or exposed credentials, prioritize halting sends on the affected route and initiating incident response. Never keep a canary running to "gather more data" when every message risks leaking information.

Before executing a change, verify the rollback version is usable: old config is saved, old secrets remain unrevoked (if rollback needs them), old channels still exist, and bots retain access.

## 21. Rolling Back Channels or Webhooks

If the new channel stops receiving messages:

1. Halt rollout and prevent workers from claiming jobs under the bad config version.
2. Switch the active config pointer back to the previous version.
3. Confirm all instances reloaded the old version.
4. Verify the old channel and old secret reference remain valid.
5. Send a single canary if policy permits.
6. Monitor queue backlog and handle jobs claimed under the bad version.
7. Reconcile messages that may have already posted to the new channel prior to rollback.

Never automatically resend all jobs that succeeded on the new channel during rollback—that creates duplicates. Only redrive jobs confirmed unsent or explicitly approved for resend; reconcile timeout/unknown jobs first.

If the old webhook was already revoked, rolling config back to the old secret reference will not restore delivery. Provision a fresh webhook or switch to a tested fallback Web API route. Configuration rollback and credential rollback are distinct operations.

## 22. Rolling Back Tokens or OAuth Installations

If a new token lacks scopes or belongs to the wrong workspace:

1. Stop activating the new token version.
2. Point the installation record back to the previous token version if still valid.
3. Verify the old token belongs to the right workspace/team via an appropriate API.
4. Confirm workers no longer hold the new token in caches.
5. Revoke the mistaken new token if revocation is supported.
6. Fix scopes/installation, then repeat the validation sequence.

With OAuth token rotation, the old refresh token may have been invalidated upon successful refresh. Never assume rolling back to an old refresh token will work. If a new token pair is lost or unusable, run Slack's OAuth reauthorization flow to issue a fresh valid pair.

During rollback, never commit token values to config repositories. Switch only to verified secret references/installation versions.

## 23. Config Rollback in Java/Spring

Config stores should keep history of validated versions. Rollback re-selects an immutable version rather than mutating the active object backward:

~~~java
public void rollbackTo(String version) {
    ValidatedSlackConfig previous = configRepository
        .loadValidatedVersion(version)
        .orElseThrow(() ->
            new IllegalArgumentException("Unknown config version")
        );

    previous.validate();
    secretResolver.verifyReferences(previous);
    routeValidator.verifyDestinations(previous);
    routeConfigProvider.activate(previous);
}
~~~

This snippet is pseudocode; the repository, secret resolver, and route validator are application-implemented. Rollback must also revalidate current secret references and destinations. Never activate a version solely because it used to be valid if its credential was revoked or its channel was archived.

Write an audit event capturing actor, timestamp, prior version, new version, change ID, and reason. Never log secret values or full configs containing sensitive data.

## 24. Emergency Rotation When a Webhook or Token Leaks

When a webhook URL or token appears in logs, tickets, source control, or unauthorized locations, treat it as compromised:

1. Identify the credential type and affected Slack app/workspace.
2. Stop or restrict affected routes if abuse risk exists.
3. Use Slack/app admin controls to revoke/disable the compromised credential or installation.
4. Provision a replacement credential.
5. Save the new credential in the secret manager.
6. Update runtime config and verify destinations.
7. Review audit logs and credential usage history if available.
8. Scrub/rotate secret copies in logs, tickets, repos, and artifacts per incident procedures.
9. Verify every pod/worker stopped using the old credential.
10. Document the incident/change record and preventive controls.

Never wait for scheduled rotation when a credential is exposed. If revocation interrupts notifications, notify owners and fail over to an approved backup route. Never paste webhook URLs or tokens into incident reports.

## 25. Pre-Publish Configuration Checks

Validators should verify at minimum:

- Config version is populated and does not collide with previously published versions.
- Route keys are unique and destination IDs are non-empty.
- Transports are supported.
- Incoming Webhook routes use secret references, never plaintext URLs.
- Web API routes specify token/installation references and channel IDs.
- Destinations belong to configured workspaces/installations.
- Priorities and enabled flags are valid.
- Secret references exist and the service identity holds read permissions.
- No production route points mistakenly to dev/staging secret namespaces.
- Thread routes reference parent message mappings inside the same channel.
- No secret values appear in serialized configs, exceptions, or diffs.

If any critical route is invalid, reject publishing the entire config version or disable that exact route under explicit policy. Never silently fall back to a shared catch-all channel if doing so could expose sensitive data.

## 26. Pre- and Post-Deployment Testing

Tests should cover configuration, credentials, and runtime behavior:

1. Load a new config version with valid secret references.
2. Invalid or unreadable secret references fail validation clearly.
3. New webhooks deliver canaries to the exact bound channel.
4. New bot tokens authenticate the right app/workspace.
5. Missing scopes or missing channel membership are caught before cutover.
6. New routes publish only after all validations pass.
7. Workers processing old snapshots record the old config version on attempts.
8. New workers pick up the newly active version.
9. Pointer rollback restores the old version when old secrets remain valid.
10. Revoked old secrets cause rollback validation to fail explicitly.
11. Concurrent OAuth refreshes on the same installation allow only one winner.
12. New token pairs finish saving before installation pointers switch versions.
13. Failed config reloads never wipe out the active runtime config.
14. Zero secrets appear in logs, metrics, traces, or exceptions.
15. Queue backlog and oldest age stay within thresholds after cutover.
16. Canary messages are not duplicated on response timeouts.

Use test workspaces or canary channels for live checks. Unit tests only verify validators and config transitions; they cannot prove the Slack workspace granted permissions or that a webhook truly binds to the expected channel.

## 27. Channel and Webhook Change Runbook

| Step | Owner | Completion Evidence |
|---|---|---|
| Confirm request and audience | Route owner + requester | Approved change record |
| Verify new channel | Workspace admin/owner | Channel ID, workspace, and membership |
| Provision new webhook | App/workspace admin | New secret version created |
| Validate secret access | Platform/SRE | Service identity resolves secret |
| Canary | Notification operator | Test message posted to right channel |
| Activate config | Release owner | New active config version |
| Observe | On-call | Delivery metrics stable |
| Drain old version | Platform/SRE | Zero attempts using old secret |
| Revoke old webhook | App/workspace admin | Old credential no longer works |
| Close change | Change owner | Audit and rollback records complete |

When switching channels via the Web API, replace the webhook-provisioning step with verifying bot tokens, scopes, and channel membership. Keep all other checkpoints intact.

## 28. Token Rotation Runbook

| Step | Action | Control Point |
|---|---|---|
| 1 | Identify installation and token type | Do not confuse xoxb/xapp/signing secret |
| 2 | Issue or refresh new credential | Exact app, workspace, and scopes |
| 3 | Persist new secret version | Zero plaintext written to config |
| 4 | Validate credential | Auth check and canary |
| 5 | Activate config/installation pointer | Atomic version switch |
| 6 | Monitor workers | Zero spike in `invalid_auth`/`missing_scope` |
| 7 | Drain old consumers | Zero requests using old token |
| 8 | Revoke old credential | Only after rollback window closes |
| 9 | Audit | Record actor, version, and timestamp |

For OAuth token rotation, replace step 2 with an installation-locked refresh flow saving the new access/refresh token pair atomically.

## 29. Change Record Template

Use the template below in your change management system:

~~~text
Change ID:
Environment:
Slack app / workspace:
Route key:
Change type: channel | webhook | bot-token | app-token | signing-secret
Current config version:
New config version:
Current destination ID:
New destination ID:
Current secret reference/version:
New secret reference/version:
Owner / approver:
Canary result:
Activation time:
Observation window:
Rollback version:
Rollback credential still valid: yes/no
Old credential revoked at:
Final result:
~~~

This template records only references/versions and metadata. Never enter tokens, refresh tokens, signing secrets, or webhook URLs into change records.

## 30. Common Operational Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Changing channel name without updating ID/mapping | Messages still hit old channel or fail | Use channel IDs and validate destinations |
| Reusing old webhook for a new channel | Messages land in the wrong channel | Provision a new webhook bound to the new channel |
| Revoking old credentials before cutover | Rollback cannot deliver | Keep old credentials through the rollback window |
| Rotating tokens without preserving workspace mapping | Wrong installation used | Version tokens per app/workspace installation |
| Two pods refreshing one refresh token concurrently | Token pair race or refresh failure | Distributed lock/CAS per installation |
| Updating only the access token | Next refresh fails | Persist access/refresh token pair atomically |
| Reloading config field-by-field | Workers read mixed old/new state | Validate snapshot, then atomic swap |
| Re-sending canary repeatedly after timeouts | Channel spam | Inspect channel before redriving |
| Dual-sending all traffic | Duplicates and audience leaks | Bounded canary on one route at a time |
| Rolling back config after revoking secret | Old route fails | Validate credentials before rollback |
| Logging webhook URLs | Credential exposure | Redact and use a secret manager |
| Not tracking config versions | Hard to tell which pod ran which config | Attach version to attempts/logs |

## 31. Change Closure Checklist

- [ ] Change has an owner, approver, scope, and execution window.
- [ ] Channel ID, workspace, and audience are verified.
- [ ] Bot membership and scopes match the transport.
- [ ] New webhook is provisioned for the exact target channel.
- [ ] New token belongs to the exact app installation.
- [ ] Secret values reside solely in the secret manager.
- [ ] New config version passed full validation.
- [ ] Canary appeared in the right channel with zero sensitive data.
- [ ] Config activated via an atomic swap.
- [ ] Worker attempts record config/credential versions.
- [ ] Delivery, failure, 429, timeout, and queue-age metrics are stable.
- [ ] Jobs running on old versions drained or handled per policy.
- [ ] Rollback version and credentials remain valid for the required window.
- [ ] Old credentials revoked only after rollout/rollback window completed.
- [ ] Zero old secrets remain in logs, tickets, config diffs, or artifacts.
- [ ] Change record contains final outcomes and completion evidence.

Changing channels, swapping webhooks, and rotating tokens are related changes with distinct lifecycles. Manage routing with config versions, credentials with secret versions, verify destinations before activation, and preserve a working rollback path until the rollout stabilizes. When problems arise, switching config back is safe only if the previous version's credentials and permissions are still valid.

## References

- [Slack: Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Slack: chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack: OAuth token rotation](https://docs.slack.dev/authentication/using-token-rotation/)
- [Slack: OAuth v2 access](https://docs.slack.dev/reference/methods/oauth.v2.access/)
- [Slack: Installing with OAuth](https://docs.slack.dev/authentication/installing-with-oauth/)
- [Spring Boot: Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Java: AtomicReference](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/atomic/AtomicReference.html)
