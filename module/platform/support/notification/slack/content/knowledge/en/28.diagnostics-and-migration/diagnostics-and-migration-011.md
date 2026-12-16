# Migrating legacy integrations to a Slack app with explicit scopes and identities

## 1. Goal of the migration

A legacy Slack integration is often built around a standalone webhook URL, a shared token, or a manually configured workspace custom integration. That setup may work for a long time, yet as a Java/Spring application grows into a notification platform serving multiple teams or workspaces, limitations surface: it becomes hard to tell which installation owns a credential, hard to narrow permissions, hard to separate bot actions from user actions, and hard to rotate secrets without disrupting unrelated flows.

Migrating to a Slack app explicitly models app identity, bot identity, installation, OAuth scopes, and each transport. For the `SUPPORT_NOTIFICATION_SLACK` module, the goal is to consolidate Incoming Webhooks, the Slack Web API, the Slack SDK, and Block Kit into a controllable architecture: posting to the right channel or thread, storing credentials per workspace/installation, scoping permissions per feature, and preserving troubleshooting visibility on failures.

Do not treat migration as swapping one token string in configuration. It is a shift in identity, permissions, routing, and credential lifecycle. You must inventory legacy integrations, capture required behaviors, create an appropriate Slack app, install/authorize it, map destinations, shift traffic incrementally, and decommission legacy integrations only after verification.

## 2. Identify the types of legacy integrations

"Legacy" can refer to several distinct patterns. Before choosing the migration target, identify which model the current system uses:

| Legacy model | Signs | Common migration target |
| --- | --- | --- |
| Custom Incoming Webhook | Application POSTs JSON to a manually created webhook URL | Slack app with Incoming Webhooks or Web API |
| Channel-pinned webhook URL | URL stored in config per environment/channel | App-issued webhook via OAuth installation or Web API with a destination resolver |
| Shared legacy token | One token shared across multiple services or workspaces | Per-workspace OAuth installations and versioned token store |
| Legacy bot/user token | Application calls Web API using an older pre-existing token | Current Slack app with explicit bot/user scopes and reauthorization workflow |
| Outgoing Webhook | Slack sends HTTP callbacks when matching messages appear | Events API with event subscriptions; verify using Signing Secret |
| Legacy slash command or interactive callback | Endpoint receives command, button, or dialog payloads | Slack app with Slash Commands/Interactivity and callback verification |
| RTM or legacy realtime connection | Service maintains a WebSocket to receive events | Events API over HTTP Request URL or Socket Mode depending on environment |

Some legacy integrations may still run in existing workspaces yet are no longer suitable for new creation or scaling. Ongoing availability depends on integration type, Slack policy, and workspace settings. Check actual status in Slack app settings and platform docs before scheduling retirement; never assume all legacy types are already disabled or all can be converted in place.

## 3. Inventory behavior before replacing credentials

Build an inventory of every legacy integration. Capture the behavior the application relies on, not just token names:

- Java/Spring service, environment, and owner.
- Slack workspace/team, plus enterprise context if applicable.
- App or custom integration currently owning the credential.
- Credential type: webhook URL, bot token, user token, or other token.
- Target channels, private channels, DMs, or threads.
- API methods and required scopes.
- Message formats: plain text, Block Kit, files, attachments, or thread replies.
- Inbound callbacks: Events API, slash commands, interactions, or realtime events.
- Retries, rate limits, timeouts, and delivery result persistence.
- Sender attribution and display identity inside Slack.
- Other consumers sharing the same credential.
- Existing operational docs, alerts, and revocation procedures.

The inventory should contain one row per business flow or credential boundary. If one webhook URL is used by three services, list all three consumers. If one token spans multiple workspaces, verify whether that is a legitimate enterprise installation model or an accidental legacy cross-sharing setup.

## 4. Define migration targets per business flow

Group flows to pick the right new transports and permissions:

| Need | Transport or Slack app capability | Primary identity |
| --- | --- | --- |
| Send fixed alerts to one channel | Incoming Webhooks or Web API | Bot/app installation |
| Send to multiple channels by recipient key | Web API via `chat.postMessage` | Installation bot |
| Post replies into a thread | Web API with `channel` and `thread_ts`; Incoming Webhook can use `thread_ts` when the target thread is known | Bot/app installation |
| Update previously sent messages | Web API such as `chat.update` | Bot/user token with appropriate scopes and required message ownership |
| Receive workspace events | Events API or Socket Mode | Slack app, verifying HTTP requests or app-level connection |
| Handle buttons/selects/modals | Interactivity Request URL or Socket Mode | Slack app; enforce actor authorization in the app |
| Handle slash commands | Slash Commands in the Slack app | Slack app and invoking user |
| Upload files | Files API or Slack-supported external upload flow | Token with required file scopes |

Choose the transport based on requirements. Incoming Webhooks fit when the target channel is fixed per webhook and the app only needs to post content. The Web API fits when you need dynamic routing, returned `ts` values for updates, thread management, or non-posting methods. There is no need to force every webhook onto the Web API if an app-issued Incoming Webhook satisfies the minimum requirements.

## 5. Distinguish app identity, bot identity, and user identity

Migrations most often break when the legacy system fails to distinguish who is acting.

- **App identity:** identifies the Slack app itself, typically by `app_id`. The app defines settings, OAuth flow, event subscriptions, and the Signing Secret.
- **Bot identity:** the app's bot user within a workspace installation. A bot token calls the Web API as the bot; `bot_user_id` can vary across workspaces.
- **User identity:** an authorizing Slack user. A user token calls APIs on behalf of that user subject to user scopes.
- **Installation identity:** an instance of the app installed in a workspace or enterprise context. This is the core unit for resolving credentials, granted scopes, and installation status.
- **Internal service identity:** the Java/Spring service/job originating the notification. It is not a Slack user and should be captured separately for audits.

Do not swap a user token for a bot token if the workflow genuinely requires acting on behalf of a specific user. Conversely, never use a user token just to make automated bot messages look like a human sender. For automated alerts, a bot identity is clearer; if attribution is needed, put the originating service or requester in message content/audits per policy instead of impersonating a Slack user.

## 6. Build an identity mapping table from legacy to new

Create a reviewed mapping before enabling the new sender:

| Legacy field | Target field | How to determine |
| --- | --- | --- |
| Integration/custom webhook ID | `app_id` + `installation_id` | From the new Slack app and installation |
| Workspace URL/name | `team_id` or `enterprise_id` | From the OAuth installation response and workspace verification |
| Legacy bot name | `bot_user_id` + display name | App's bot user inside the workspace |
| User token owner | Slack user ID + installation context | From OAuth response and identity mapping |
| Webhook URL | `secret_ref` + destination metadata | New URL stored in secret manager |
| Channel name | `channel_id` | Resolved via approved config; never rely on display name |
| Thread reference | `channel_id` + `thread_ts` | Root message timestamp and channel |
| Service owner | `internal_service_id` | Internal ID of producer/consumer |

Channel names can change or collide across workspaces. Use `channel_id` in routing configuration after verifying the workspace. Never auto-map by channel name and send production messages if ambiguous matches exist.

## 7. Design the new Slack app

Create the Slack app inside an appropriate development workspace or managed organization. Give it a clear purpose-driven name—such as "Support Notifications"—and configure consistent bot display names across workspaces. Separate development/test apps from production when operations require it; never mix a test app with production credentials.

App configuration should clearly define:

- App owner and responsible team.
- OAuth Redirect URLs.
- Bot user identity and required bot scopes.
- User scopes only if a use case strictly requires user tokens.
- Incoming Webhooks if the app uses that transport.
- Event subscriptions if consuming the Events API.
- Interactivity if using buttons, selects, or modals.
- Socket Mode if public Request URLs are unavailable or that connection model is required.
- Token rotation if the app uses access/refresh token rotation.
- Signing Secret and app-level tokens managed as separate secrets.

If managing the app via a manifest, keep the reviewed manifest under configuration management. Never commit tokens, Signing Secrets, OAuth client secrets, or webhook URLs into manifests or repositories.

## 8. Design OAuth scopes by feature

Scopes govern API permissions granted to app or user tokens. Start from use cases, then pick minimal scopes. Examples:

| Feature | Possible scope/mechanism | Notes |
| --- | --- | --- |
| Post messages as a bot | `chat:write` | Bot still needs access to the target conversation |
| Post to public channels the bot hasn't joined | `chat:write.public` | Applies only to public channels per Slack conditions; grants no private channel access |
| Use Incoming Webhooks | `incoming-webhook` | OAuth installation returns the corresponding webhook config |
| List public channels | `channels:read` | Request only if the product actually browses/searches channels |
| Read private channel info | `groups:read` or current equivalent scope | Requires a valid use case and access; bot needs membership where required by API |
| Read user info | `users:read` | Do not request merely to display names if Slack user IDs suffice |
| Receive mention events | `app_mention` event subscription and matching scopes per event reference | Event subscriptions and OAuth scopes are related but distinct settings |
| Open Socket Mode | App-level token with `connections:write` | App-level token never replaces a bot token for `chat.postMessage` |
| Upload files | Required file scope per API/flow used | Verify current method and scope requirements before requesting |

This list is illustrative rather than an exhaustive manifest for all apps. Slack may update scopes or per-method/event requirements; check current method and event references before requesting permissions. Never add broad history-reading, channel-management, or file scopes "just in case."

## 9. Separate bot scopes from user scopes clearly

OAuth configuration separates bot scopes from user scopes. Bot tokens and user tokens carry distinct identities and permissions; scopes do not convert a bot token into a user token or vice versa.

Key rules:

- Use bot scopes for automated bot-sent notifications.
- Use user scopes only when an API must execute in an authorizing user's context.
- Never store user tokens and bot tokens in the same column without `token_type`.
- Never infer token type purely from string prefixes; use stored OAuth metadata.
- Never pass a bot token to API flows expecting a user token.
- Never share a single user token as a multi-user credential.
- When a user leaves the organization or revokes consent, stop actions relying on their user token.

If the app has no use case needing user tokens, leave user scopes empty. This reduces risk and keeps message sender identity clear to recipients.

## 10. Install the app and persist installation context

When a workspace installs the Slack app via OAuth, the backend receives installation details and tokens. Persist installation metadata using a clear model:

| Field | Purpose |
| --- | --- |
| `installation_id` | Unique internal ID for the installation |
| `app_id` | Installed Slack app |
| `team_id` | Installing workspace, if present in response |
| `enterprise_id` | Enterprise context, if applicable |
| `bot_user_id` | Slack bot user for the installation |
| `token_type` | `BOT` or `USER` |
| `granted_scopes` | Scopes actually granted |
| `credential_ref` | Secret manager reference or encrypted record ID |
| `token_version` | Active credential version |
| `status` | `ACTIVE`, `REAUTH_REQUIRED`, `REVOKED`, or `DISABLED` |
| `installed_at` / `updated_at` | Installation and update timestamps |

Never infer an installation solely from team name or channel name. On Enterprise Grid, an app can be installed at the enterprise or workspace level; store context per actual responses and design resolvers to handle events/installations where `team_id` may be absent.

## 11. Secure the OAuth flow during migration

Migration may require workspace admins or users to reinstall the app to grant new scopes. Your OAuth flow must:

1. Generate a random, short-lived `state` parameter bound to the user session/transaction.
2. Redirect to Slack's authorize URL with `client_id`, `redirect_uri`, and selected scopes.
3. Verify `state` once upon callback return.
4. Verify `redirect_uri` matches the registered configuration.
5. Exchange the authorization code on the backend using the OAuth client secret.
6. Verify app/workspace/enterprise context from the response.
7. Persist credentials securely and store installation metadata.
8. Mark the installation `ACTIVE` only after persistence succeeds.

Never expose the client secret or access tokens to the frontend. Never assume an older legacy token can be silently exchanged for a granular app token. Execute the Slack-supported OAuth authorize/reinstall flow, then verify actual granted scopes in the response.

## 12. Choose Incoming Webhooks or Web API per flow

Incoming Webhooks issued through a Slack app's OAuth flow suit single fixed destinations. The webhook URL is a secret bound to the channel chosen during installation/configuration. It can accept `thread_ts` when replying to a known thread, yet webhooks lack full message lifecycle management.

The Web API fits when the application needs to:

- Pick channels dynamically via a destination resolver.
- Post into threads using `channel` and `thread_ts`.
- Persist `ts` from the response for later updates.
- Call API methods beyond message posting.
- Classify structured responses and handle errors per Slack API contracts.

Never let callers pass arbitrary webhook URLs. Callers should pass only approved recipient keys/destination IDs; the backend resolves the matching installation, channel, and credential.

## 13. Standardize destination mapping

Before shifting traffic, establish a destination registry:

| Field | Example | Rule |
| --- | --- | --- |
| `destination_key` | `support-critical` | Stable application-managed key |
| `installation_id` | `install-tenant-a` | Verified app installation |
| `team_id` | `T...` | Workspace owning the destination |
| `channel_id` | `C...` | Verified Slack channel ID |
| `transport` | `WEB_API` or `INCOMING_WEBHOOK` | Chosen per capability needs |
| `credential_ref` | `secret://...` | Reference, never plaintext secret |
| `thread_policy` | `ROOT` or `REPLY_TO_PARENT` | Threading policy |
| `status` | `ACTIVE` or `DISABLED` | Routing status |

Every destination must belong to the right installation and tenant. Private channels require bot membership when required by the transport/method. Public channels do not automatically allow every token to post; verify scopes and Slack conditions. When channels are renamed, `channel_id` remains a stable routing key unlike display names.

## 14. Migrate message formats and Block Kit

Legacy integrations may send plain text, legacy attachments, or custom formats. Moving to Block Kit is an opportunity to standardize, though avoid altering business content simultaneously with cutover unless needed.

Map components:

- Legacy plain text to properly formatted Slack text/`mrkdwn`.
- Legacy `attachments` to Block Kit `blocks` or message text per use case.
- Links and mentions to Slack link syntax and exact user/channel IDs.
- Thread replies to the parent message's `thread_ts`.
- Legacy action buttons to Block Kit `actions` with stable `action_id` values.
- Sensitive fields subject to redaction and access controls.

When using Block Kit interactivity, enable Interactivity in the app, verify request signatures, ACK promptly, and enforce actor authorization on the backend. Never treat hiding/showing a button in a channel as an authorization control.

## 15. Migrate inbound integrations to Events API or Interactivity

If legacy integrations receive messages or callbacks from Slack, migrate inbound flows independently from outbound senders:

- Legacy Outgoing Webhooks: capture trigger conditions, switch to matching Events API subscriptions, and handle payloads per current schemas.
- Legacy buttons/menus/dialogs: migrate to an Interactivity endpoint or Socket Mode.
- Slash commands: configure Slash Commands in the Slack app and command handler endpoints.
- Legacy realtime connections: evaluate Events API over HTTP Request URLs or Socket Mode.

For HTTP Request URLs, verify HMAC-SHA256 using the Signing Secret over raw request bytes and timestamp before parsing payloads. For Socket Mode, connect using an appropriately scoped app-level token and handle envelopes/ACKs per the Socket Mode protocol. Never blindly apply HTTP signature verification to Socket Mode envelopes.

Event subscriptions and OAuth scopes are distinct concepts. Configure the exact event types and grant the OAuth scopes Slack requires for those events. Subscribe only to events the application actually processes.

## 16. Structure the Java/Spring sender behind adapters

Decouple notification business logic from Slack authentication details. A clean architecture might look like:

~~~text
NotificationService
    -> DestinationResolver
    -> InstallationResolver
    -> CredentialResolver
    -> SlackTransport
         -> WebApiTransport
         -> IncomingWebhookTransport
    -> DeliveryTracker
~~~

`NotificationService` accepts notification type and recipient key. `DestinationResolver` returns channel/thread policy. `InstallationResolver` identifies the app/workspace installation. `CredentialResolver` fetches the right credential by token type/version. `SlackTransport` sends via the Slack SDK or HTTP client. `DeliveryTracker` records accepted, failed, deferred, or unknown outcomes.

Never let controllers or business services directly read a global `SLACK_TOKEN` variable. Multi-installation setups must resolve credentials per verified tenant/workspace context.

## 17. Never mix legacy and new credentials in one variable

Name configuration keys explicitly by type and purpose:

~~~yaml
slack:
  app:
    client-id: SLACK_OAUTH_CLIENT_ID
    client-secret-ref: SLACK_OAUTH_CLIENT_SECRET_REF
    signing-secret-ref: SLACK_SIGNING_SECRET_REF
  installation:
    store: SHARED_INSTALLATION_STORE
  transport:
    default: WEB_API
  token-cache:
    ttl-seconds: 120
~~~

This is an illustrative configuration using placeholders, containing no secrets. Bot/user tokens, refresh tokens, and webhook URLs should come from a credential resolver/secret store rather than being embedded in `application.yml`. Never overload a generic `SLACK_TOKEN` name for bot tokens, user tokens, and app-level tokens.

If keeping a legacy sender during transition, isolate legacy credential references, owners, and decommission dates. Never allow new code paths to fall back automatically to legacy credentials when new credentials fail authentication; permission or `token_revoked` errors should surface loudly rather than hiding an incomplete migration.

## 18. Phased cutover plan

A migration can proceed in clear stages:

| Stage | Work | Exit criteria |
| --- | --- | --- |
| 1. Inventory | List legacy credentials, consumers, destinations, and behaviors | No unowned send/receive flows remain |
| 2. App setup | Create app, bot identity, OAuth config, scopes, and endpoints | Manifest/config reviewed |
| 3. Installation | Install app into test/production workspaces per plan | Installation metadata and credentials securely stored |
| 4. Mapping | Map recipient keys, channel IDs, thread policies, and transports | Every destination has an owner and tests |
| 5. Adapter | Implement transport/credential resolvers and delivery tracking | Unit/integration tests pass |
| 6. Canary | Send to test channels or small recipient cohorts | Zero identity, permission, routing, or duplicate errors |
| 7. Cutover | Shift traffic via feature flags or destination groups | Metrics healthy and owners signed off |
| 8. Decommission | Revoke legacy credentials and remove old mappings | Zero consumers remain on legacy integrations |

Never run two senders in parallel for the same production notification without deduplication safeguards. Use shadow mode to compare routing decisions without posting messages, or send canaries to test channels. If dual-running is ever required, enforce an idempotency/cutover key per notification so only one transport executes the side effect.

## 19. Canaries, feature flags, and rollbacks

Use feature flags keyed by tenant, workspace, or destination key to shift gradually. A practical rollout starts with test channels, moves to low-risk notifications, and reaches critical alerts last.

Monitor:

- Accepted/failed rates by transport.
- Slack error codes such as `invalid_auth`, `missing_scope`, `not_in_channel`, or `channel_not_found`.
- HTTP 429 and `Retry-After`.
- Destination mismatches or messages landing in wrong channels.
- Duplicate notifications and `UNKNOWN` states.
- Token refresh/re-authentication events.
- Block Kit rendering success rates.
- Queue age and sender latency.

Rollbacks should flip the feature flag back to the verified stable adapter and stop claiming new jobs on the faulty sender. Never roll back to a compromised or revoked credential. For post-dispatch timeouts, never automatically re-send via the legacy path because Slack may have already accepted the message from the new sender; place the job into `UNKNOWN`/reconciliation first.

## 20. Handle scope mismatches and installation errors

During cutover, common errors include:

| Error | Possible cause | Remediation |
| --- | --- | --- |
| `invalid_auth` | Wrong, revoked, or mismatched-installation token | Verify token type, installation mapping, and OAuth state; reauthorize as needed |
| `missing_scope` | App was not granted the method's scope | Identify exact method/use case, add minimum scope, and complete reinstall/reauthorize |
| `not_in_channel` | Bot has not joined the conversation or lacks access | Invite bot per approved procedure; never assume `chat:write.public` opens private channels |
| `channel_not_found` | Wrong channel ID, deleted channel, or token cannot see channel | Check workspace, installation, and destination mapping |
| `invalid_arguments` | Invalid payload or field | Inspect method schema, Block Kit, and thread context |
| Invalid/revoked webhook URL | Old URL revoked or misconfigured | Issue a new webhook via app installation and update secret reference |
| OAuth state mismatch | Callback does not match initiating session | Reject callback, check session/cookies, and restart OAuth flow |

Never fix `missing_scope` by requesting every scope. Never fix `not_in_channel` by adding channel-reading scopes when the bot simply needs an invitation. Separate authentication, authorization, destination, and payload errors so the right team addresses each.

## 21. Migrate token stores and refresh lifecycles

If legacy tokens live in config files or environment variables, migrate them to a shared installation store:

- Store app ID, team/enterprise context, installation ID, bot user ID, and granted scopes.
- Store credentials as secret manager references or encrypted ciphertext.
- Track token type and token version.
- Persist expiry and refresh metadata when token rotation is enabled.
- Restrict secret-read IAM permissions per workload.
- Use distributed locks/leases when refreshing the same installation.
- Atomically swap new tokens and publish cache invalidations.
- Mark installations `REAUTH_REQUIRED` or `REVOKED` when credentials become invalid.

Never copy a legacy token into a new config key and declare migration done. Execute the current Slack authorize/reinstall flow and confirm the new token matches the app/workspace, carries the right scopes, and works with required methods.

## 22. Protect identity and audits post-migration

After cutover, messages may appear under the new bot identity instead of the legacy integration name. Inform users and operations teams ahead of time so they recognize the legitimate sender.

Audit records should distinguish:

- Internal producer service generating the notification.
- Selected tenant/workspace/installation.
- Slack bot user or user identity executing the API call.
- Destination key, channel reference, and thread reference.
- Transport and method.
- Notification ID, attempt ID, and outcome.
- Scope/version metadata needed for troubleshooting, never secret values.

Never log tokens, webhook URLs, Signing Secrets, or OAuth client secrets. Never spoof display names/icons to mimic legacy human senders. If context helps, state clearly in the message that it was sent automatically by Support Notifications.

## 23. Test the migration before enabling production

Required test suites:

- **Identity tests:** bot tokens belong to the right app/workspace; user tokens are never misused by bot senders; `bot_user_id` resolves per installation.
- **Scope tests:** each method requests only required scopes; `missing_scope` is classified cleanly.
- **OAuth tests:** state, redirect URI, code exchange, installation mapping, and token rotation.
- **Destination tests:** recipient keys resolve exact channel IDs and workspaces; private channel membership is verified.
- **Transport tests:** Incoming Webhooks post to their bound channels; Web API posts to target channels/threads and stores `ts`.
- **Inbound tests:** Events API signatures, Interactivity ACKs, and Socket Mode envelopes behave properly per transport.
- **Security tests:** webhook URLs/tokens never appear in logs; callers cannot supply arbitrary URLs or pick another tenant's installation.
- **Reliability tests:** 429s, timeouts, retries, duplicates, `UNKNOWN`, and reauthorization.
- **Canary tests:** test messages land in the right place, under the right bot identity, formatted cleanly, with zero duplicates.

Use test workspaces and fake credentials for unit tests. Use a real Slack test workspace to verify platform-enforced behavior such as OAuth installation, app permissions, bot membership, and callback payloads.

## 24. Safely decommission legacy integrations

Decommission only after confirming:

1. All services/workers have cut over to the new adapter.
2. No deployments or scheduled jobs still read legacy secrets.
3. All new destination mappings are verified.
4. Dashboards show zero traffic from legacy senders.
5. Legacy inbound callbacks are replaced by Events API/Interactivity or disabled.
6. Alerts, runbooks, and owners are updated.
7. Legacy credentials are revoked/rotated or legacy webhooks revoked as supported by Slack.
8. Legacy secrets are purged from runtime config, CI/CD, and secret stores per policy.
9. Migration audit records and decommission timestamps are recorded.
10. Operations teams know how to handle future reinstallations or scope updates.

Deleting config files from a repository does not revoke credentials on Slack. Conversely, revoking credentials on Slack does not automatically purge local copies. Handle both sides, audit backups/logs per policy, and retain required audit evidence.

## 25. Production migration checklist

- [ ] Inventoried all legacy integrations, credentials, and consumers.
- [ ] Separated outbound webhooks, Web API, outgoing events, and interactive callbacks.
- [ ] Defined app identity, bot identity, user identity, and installation context.
- [ ] New Slack app has an owner and reviewed configuration.
- [ ] Bot scopes and user scopes are strictly separated and minimal per use case.
- [ ] OAuth state, redirect URI, and server-side code exchange are secured.
- [ ] Installation metadata stores exact app/team/enterprise/bot user context.
- [ ] Tokens and webhook URLs are stored via secret references or encryption.
- [ ] Destination registry maps recipient keys to verified channel IDs.
- [ ] Private channel membership and public channel permissions verified.
- [ ] Incoming Webhooks vs. Web API chosen based on required capabilities.
- [ ] Inbound Events API/Interactivity enforces signature verification and timely ACKs.
- [ ] Java/Spring sender uses installation-aware adapters and credential resolvers.
- [ ] Canary, feature flags, metrics, and rollback plans are ready.
- [ ] Timeouts/`UNKNOWN` never trigger duplicate-causing legacy fallbacks.
- [ ] Legacy credentials revoked only after consumers cut over, unless compromise demands immediate containment.
- [ ] Verified zero remaining traffic or consumers on legacy integrations.
- [ ] Runbooks, audits, and ownership updated.

## 26. Key takeaways

Migrating from a legacy integration to a Slack app moves from ad-hoc credentials to structured app, installation, identity, and permission modeling. Start with a behavioral inventory, choose transports per flow, and clearly separate app, bot, user, and installation identities. Next, create the app, request minimal scopes, install via OAuth, store credentials securely, and map recipient keys to verified channel IDs.

In Java/Spring, use `DestinationResolver`, `InstallationResolver`, `CredentialResolver`, and transport adapters to decouple business logic from concrete credentials. Shift traffic with canaries/feature flags, watch scope errors, routing, rate limits, and duplicate risks, and decommission legacy credentials only when zero consumers remain. Never assume old tokens convert directly, never interchange bot and user tokens, and never roll back to revoked credentials. This installation- and scope-driven architecture keeps Slack notifications identifiable, least-privileged, and maintainable long-term.
