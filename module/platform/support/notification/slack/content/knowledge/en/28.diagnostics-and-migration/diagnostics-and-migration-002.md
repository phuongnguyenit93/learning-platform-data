# Bot can post to public channels but fails on private channels

A Slack bot can successfully post messages to a public channel while failing when posting to a private channel. This situation rarely stems from an error in the message content itself. Common root causes are that the bot has not been invited to the private channel, the token lacks the required scopes, the application is using the wrong installation/workspace, or the destination is configured with an inaccessible channel ID.

The key point to remember is that permission to post to public channels does not automatically grant access to private channels. The `chat:write.public` scope allows a bot to post to public channels it has not joined in Slack-supported cases; this scope does not grant access to private channels. For a private channel, the bot must be added to the channel and the token must belong to the right workspace installation. Adding metadata-reading scopes does not substitute for membership either.

    flowchart TD
        A[chat.postMessage fails on private channel] --> B[Verify token and workspace]
        B --> C[Verify channel ID]
        C --> D{Is bot a member?}
        D -->|No| E[Channel member adds app/bot]
        D -->|Yes| F{Sufficient scopes?}
        E --> G[Retry diagnostic send]
        F -->|No| H[Request minimum scopes and reauthorize]
        F -->|Yes| I[Check channel state and policy]
        H --> G
        I --> J[Send test message]
        G --> J

## 1. Why do public channels work while private channels fail?

Public channels and private channels have different access models. Public channels can be discovered by workspace members according to their permissions; private channels are visible only to users and apps explicitly granted access. A bot token represents a bot user within an installation, so the bot must have access to the target channel.

Common scenarios:

- The bot was invited to a public channel, but has not been added to the private channel.
- The application uses `chat:write.public` and can therefore post to public channels the bot has not joined, but that scope does not open private channels.
- The bot token has `chat:write`, yet the bot is not yet a member of the private channel.
- The token belongs to workspace A while the private channel belongs to workspace B.
- The application stored an old channel ID, the channel was deleted, or the channel belongs to a different workspace.
- An administrator installed the app into the workspace, but nobody added the app to the private channel.
- Workspace/Enterprise Grid policies or Slack Connect restrict which apps can access the channel.
- Scopes were added in the app configuration, but the installation has not been reauthorized, so the current token does not yet carry the new scopes.

Do not conclude that private channels require a different token type. In most bot-messaging flows, you still use the bot token of the right installation; verify membership, channel context, and scopes.

## 2. Distinguish message-sending scopes from membership

Different scopes serve different roles:

| Scope or condition | Role | Automatically grants access to private channels? |
|---|---|---|
| `chat:write` | Allows the bot to call supported message-posting methods | No; the bot still needs access to the channel |
| `chat:write.public` | Allows the bot to post to public channels it has not joined within Slack-supported bounds | No |
| `groups:read` | Reads metadata of private channels visible to the token per the corresponding API | No; does not add the bot to the channel |
| `groups:write` | Allows certain private channel management operations per appropriate method and token | Does not replace the permission/approval required to access the channel |
| Bot membership | The bot is added to the private channel | This is the essential access condition |

Exact scopes also depend on the Slack API method, token type, and app configuration. Always check the required scopes for the method being called. Do not request `groups:read` or `groups:write` just to try fixing a send failure when the sender only needs to post messages and the bot can be invited to the channel.

For a bot posting messages, start with `chat:write`. If the design needs to post to public channels without the bot joining, consider `chat:write.public`. For private channels, ask an authorized channel member to add the app/bot to the channel. Channel-reading scopes cannot replace that action.

## 3. Confirm the right bot token and workspace

Before investigating the channel, verify that the token in use belongs to the right Slack app and installation. A multi-tenant system can hold many bot tokens; picking the wrong token often allows public channels in one workspace to succeed while private channels in another workspace remain inaccessible.

Call `auth.test` using the exact token used by the sender to verify bot identity and workspace context. Cross-check:

- Does the app/bot identity match the installed bot?
- Does the Team ID match the workspace owning the channel?
- Is the Enterprise ID context right if the organization uses Enterprise Grid?
- Is the token an installation bot token rather than an unexpected user token?
- Is the installation still ACTIVE and the token unrevoked?

Example check using the Slack Java SDK:

    MethodsClient methods = Slack.getInstance().methods(botToken);

    AuthTestResponse auth = methods.authTest(request -> request);
    if (!auth.isOk()) {
        throw new SlackCredentialException(auth.getError());
    }

    String authenticatedTeamId = auth.getTeamId();
    String authenticatedBotUserId = auth.getUserId();

Getter names may vary across Slack Java SDK versions. This snippet illustrates how to inspect the response; do not log `botToken`. Store the verified team ID and bot user ID to cross-check against the installation registry.

If `auth.test` shows that the team ID does not match the channel context, stop sending and fix the installation resolver. Do not attempt to use a token from another workspace or look up channels by name to work around the failure.

## 4. Use channel ID instead of channel name

In delivery records, prefer storing the channel ID instead of a name like `#support-private`. Channel names can change, collide across workspaces, and are insufficient to identify a destination.

A destination record should bind the channel ID to an installation:

| Field | Example |
|---|---|
| `tenant_id` | `tenant-acme` |
| `installation_id` | `inst-acme-prod` |
| `team_id` | `T_ACME` |
| `recipient_key` | `support-on-call` |
| `channel_id` | `C_PRIVATE_SUPPORT` |
| `transport` | `WEB_API` |
| `enabled` | `true` |

When sending, resolve the recipient key within the authenticated installation scope. Do not accept a channel ID directly from a browser/client without validating tenant and workspace context.

If the system used channel names in legacy configuration, perform a controlled migration: look up the channel in the right workspace, verify the channel ID and membership, update the destination record, and run a test send. Do not automatically replace a channel name with the first match from `conversations.list`.

## 5. Verify whether the bot is a member of the private channel

This is the most important diagnostic step. A bot can be installed in a workspace without being added to individual private channels. Installing an app in a workspace and adding a bot to a channel are two separate operations.

For a private channel, the bot can only access it after being granted membership according to workspace procedures. Once the bot is invited:

1. Confirm the inviter added the right app/bot to the right private channel.
2. Retrieve the channel ID from channel details or from Slack API data you are authorized to access.
3. Call `conversations.info` with the installation token to inspect channel metadata when scopes and membership permit.
4. Check the membership status if the response provides the `is_member` field.
5. If needed, inspect the member list via `conversations.members` under the appropriate scopes and permissions.
6. Send a safe test message to the channel.

You cannot use `conversations.list` to discover all private channels in a workspace if the bot lacks access. Slack intentionally hides private channel metadata from unauthorized callers; a channel omitted from the list does not prove the channel does not exist.

Example channel check:

    ConversationsInfoResponse info = methods.conversationsInfo(request ->
        request.channel(channelId)
    );

    if (!info.isOk()) {
        throw new SlackDestinationException(info.getError());
    }

    // Check channel metadata and membership if provided by the SDK response.

This is SDK-level pseudo-code; exact response/model accessor names vary by version. If the bot is not yet a member, the method may return a not-found or permission error instead of metadata. Do not infer membership from the presence of a channel name in configuration.

## 6. Add the bot to the private channel

An administrator installing a Slack app into a workspace does not necessarily add the bot to every private channel automatically. An authorized member of the private channel must add the app/bot to that channel.

Common workflow in Slack:

1. Open the right private channel.
2. Open channel info/details and go to Integrations or Apps.
3. Choose to add an app/bot already installed in the workspace.
4. Select the right application's bot and confirm.
5. Verify the bot appears in the channel's member or integration list.
6. Run a test message using the corresponding installation.

UI labels and locations may vary by Slack client and workspace policy. If the user lacks permission to add apps, ask a channel owner/admin or workspace admin to do it. Some organizations require admin app approval before members can add an app to a private channel.

Do not attempt to auto-add the bot to private channels if the app lacks the appropriate scopes and administrative permissions. Do not use someone else's user token to bypass policy. When membership is an administrative action, have an authorized person perform it through the Slack UI or a workspace-approved process.

## 7. Distinguish `channel_not_found` from `not_in_channel`

The Slack API can return different error codes depending on the method, token, channel state, and caller permissions. Pay close attention to these two errors:

| Error code | Common interpretation | Action |
|---|---|---|
| `channel_not_found` | Channel ID does not exist in this context or the token is not allowed to see the channel | Verify team/workspace, channel ID, and private-channel membership |
| `not_in_channel` | Bot is not a member of the channel being operated on | Invite the bot to the channel if it is private; verify membership |

For private channels, Slack may return `channel_not_found` to avoid revealing the channel's existence to unauthorized callers. Therefore, do not treat this code as definitive proof that the channel was deleted.

Other errors also need classification:

| Error code/group | Likelihood | Action |
|---|---|---|
| `missing_scope` | Token lacks the method's scope | Identify minimum scope, update app, and reauthorize the installation |
| `invalid_auth` / `token_revoked` | Wrong or revoked token | Stop send retries; refresh/reauthorize per configuration |
| `is_archived` | Channel is archived | Pick an active destination or ask the owner to unarchive |
| `restricted_action` | Workspace policy prohibits the operation | Have an admin/owner review policies and app permissions |
| `ratelimited` / HTTP 429 | Request exceeded rate limit | Honor `Retry-After` and schedule retry |
| `team_access_not_granted` or similar context error | Token/app lacks access in the workspace context | Check installation and organization permissions |

Exact error codes depend on the Slack method and token type. Record `response.error`, HTTP status, and request ID if available; do not collapse every error into "private channels are not supported."

## 8. Step-by-step diagnostic procedure

Follow these steps in order to isolate the root cause:

1. **Confirm method and transport:** is the request calling `chat.postMessage` via the Web API or posting to an Incoming Webhook?
2. **Confirm installation:** does the token belong to the right app, team/workspace, and tenant?
3. **Confirm channel ID:** was the channel ID obtained from the right workspace rather than inferred solely from channel name?
4. **Check membership:** has the bot been added to the private channel?
5. **Check scopes:** does the token have `chat:write`; and if calling metadata-reading methods, the corresponding scopes?
6. **Check installation version:** were newly added scopes granted to the current token?
7. **Check channel state:** is the channel archived, deleted, policy-restricted, or in another Slack Connect context?
8. **Send a test message:** use benign content, and record the response and Slack request ID if present.
9. **Verify retry policy:** permission/membership errors must not be continuously retried like transient network errors.

Every step should produce structured logs with internal installation ID, loggable team ID, channel ID, method, error code, and correlation ID. Never log tokens, `Authorization` headers, or webhook URLs.

## 9. Verify that scopes were actually granted

Adding a scope in the Slack app configuration does not automatically update previously issued tokens. After changing OAuth scopes, a workspace installation typically must be reauthorized/reinstalled via Slack's flow for the token to receive the new permissions.

Procedure:

1. Identify the failing method and the minimum scope it requires.
2. Check current scopes from the OAuth installation record or appropriate auth/permission response.
3. Add the required scope to the proper Bot Token Scopes or User Token Scopes section in the Slack app configuration.
4. Run the OAuth authorize flow so a workspace admin/authorized user approves the new permissions.
5. Persist the new token and scope response to the right installation.
6. Increment the credential/config version and invalidate stale client caches if needed.
7. Confirm the installation remains active and bot membership in the private channel is intact.
8. Send a test message.

Do not request all private-channel read/write scopes to work around a post-message failure. If the bot only needs to send messages and can be invited to the channel, prefer minimal permissions for `chat.postMessage` plus the required membership.

## 10. `chat:write.public` does not open private channels

The `chat:write.public` scope is frequently misunderstood when public channels work. This scope lets a bot post to public channels it has not joined under Slack policy. It does not let a bot read or post to private channels it has not been added to.

Example:

| Channel | Bot is a member? | Scope | Expected result |
|---|---:|---|---|
| Public channel A | No | `chat:write.public` | Can send if other conditions hold |
| Public channel B | Yes | `chat:write` | Can send if token and channel are valid |
| Private channel C | No | `chat:write.public` | Access denied; bot must be added to the channel |
| Private channel C | Yes | `chat:write` | Can send if installation and policy allow |

Do not add `chat:write.public` hoping to fix private-channel errors. That scope does not substitute for membership and does not expand private-channel visibility.

## 11. Incoming Webhooks have their own destination limits

If the sender uses an Incoming Webhook, the webhook URL is usually bound to the channel selected during installation. A webhook issued for a public channel cannot be used like a general-purpose token to pick any private channel by swapping the `channel` field in the payload.

With webhooks:

- Confirm the webhook URL belongs to the intended installation and destination.
- Confirm the channel selected when authorizing the Incoming Webhook.
- If you need to post to another private channel, configure a webhook/destination issued for that channel via Slack-supported flows, or switch to the Web API with a bot token invited into the channel.
- Do not attempt to override the destination by adding a channel ID to JSON when the Incoming Webhook does not support that field in the current configuration.
- Do not write webhook URLs to logs or exceptions.

If the application needs thread replies, message updates, or dynamic routing to many private channels, the Web API is usually a better fit than Incoming Webhooks. Even with the Web API, the bot still needs to be invited to each target private channel.

## 12. Slack Connect and Enterprise Grid

A private channel may be an internal channel or a shared channel via Slack Connect. In Slack Connect, users in this workspace can see the shared channel, but that does not automatically mean an app in this workspace has permission to post across every context of that channel.

Check:

- Which team/workspace owns the channel?
- Which workspace holds the app installation?
- Was the bot added to the shared channel in accordance with participating organizations' policies?
- Does an external workspace have policies blocking the app or restricting integration permissions?
- Do the event/destination carry the appropriate team ID and enterprise context?

With Enterprise Grid, do not rely solely on the enterprise ID. A specific channel still belongs to a team/workspace context; use the right channel ID and an installation with access. If the app is installed at the enterprise level, adhere to the method's and app configuration's team-context requirements. Do not assume an enterprise token can post to every private channel in the organization.

## 13. Java example: send and classify errors

The sender should retain the resolved channel ID, call the Web API with the installation's token, and classify the response instead of merely logging a generic exception.

    public SlackSendResult sendToChannel(
        MethodsClient methods,
        String channelId,
        String text
    ) {
        ChatPostMessageResponse response = methods.chatPostMessage(request ->
            request.channel(channelId).text(text)
        );

        if (response.isOk()) {
            return SlackSendResult.sent(
                response.getChannel(),
                response.getTs()
            );
        }

        String error = response.getError();
        return switch (error) {
            case "not_in_channel", "channel_not_found" ->
                SlackSendResult.blocked("CHANNEL_ACCESS_REQUIRED");
            case "missing_scope" ->
                SlackSendResult.blocked("SCOPE_REQUIRED");
            case "invalid_auth", "token_revoked" ->
                SlackSendResult.blocked("CREDENTIAL_REAUTH_REQUIRED");
            case "is_archived" ->
                SlackSendResult.failed("CHANNEL_ARCHIVED");
            default ->
                SlackSendResult.failed("SLACK_API_ERROR");
        };
    }

This is a condensed example. Enum names, response classes, and error accessors depend on the Slack Java SDK version; check both HTTP status and response body according to your SDK. Some rate-limit errors surface at the HTTP layer/response headers rather than a simple error branch as shown above. Never log tokens or raw requests.

If the SDK throws an exception on HTTP errors, the adapter must catch the proper exception type, read the status/`Retry-After`, and normalize the error. Do not retry `channel_not_found`, `not_in_channel`, `missing_scope`, or `token_revoked` with normal exponential backoff; fix the configuration or membership first.

## 14. Example: check membership and run a test send

You can build a diagnostic service that runs only on administrator demand, never continuously on an automated loop:

    public PrivateChannelDiagnostic diagnose(
        MethodsClient methods,
        String channelId
    ) {
        ConversationsInfoResponse response =
            methods.conversationsInfo(request -> request.channel(channelId));

        if (!response.isOk()) {
            return PrivateChannelDiagnostic.fromError(response.getError());
        }

        SlackChannel channel = response.getChannel();
        return new PrivateChannelDiagnostic(
            channel.getId(),
            channel.getName(),
            channel.isMember(),
            "CHANNEL_VISIBLE"
        );
    }

This is pseudo-code; the `isMember` accessor and channel type may differ by SDK version. The diagnostic service must check response nullability and metadata-read permissions. If `conversations.info` does not return the channel because the bot lacks permission, the result should be `ACCESS_UNKNOWN_OR_DENIED`, without asserting that the channel does not exist.

Once the owner adds the bot, send a test message with clear content such as "Slack integration check — please ignore." Never send customer data or sensitive information. Confirm the message appears in the right private channel and the delivery record logs the right installation/channel ID.

## 15. Do not auto-retry membership or scope errors

Retries only help when an error can resolve itself. Private channel membership and OAuth scopes are configuration states; resending the same request will not make the bot a member.

| Error | Auto-retry? | Action needed |
|---|---|---|
| `not_in_channel` | No | Ask a channel member to add the bot |
| `channel_not_found` | Do not blind-retry | Verify channel ID, workspace, and visibility permissions |
| `missing_scope` | No | Grant minimum scope and reauthorize |
| `token_revoked` / `invalid_auth` | Not with current token | Refresh or reauthorize per OAuth mode |
| `is_archived` | No | Pick an active channel or handle archiving |
| HTTP 429 | Yes, after `Retry-After` | Schedule retry and rate-limit |
| HTTP 5xx / timeout | Bounded | Backoff with jitter; reconcile if outcome is unclear |

When a destination is blocked, save a state such as `BLOCKED_MEMBERSHIP` or `REAUTH_REQUIRED`, alert the integration owner, and hold deliveries per policy. Once membership/scope is fixed, allow an operator to retry or the scheduler to resume non-expired deliveries. Never retry infinitely, as that fills queues and creates log noise.

## 16. Tests reproducing "public succeeds, private fails"

A small test suite can reproduce the exact scenario:

| Fixture | Membership | Scope | Result |
|---|---|---|---|
| Public channel A | Bot not joined | `chat:write.public` | Send succeeds per Slack policy |
| Private channel B | Bot not joined | `chat:write.public` | Access denied |
| Private channel B | Bot not joined | `chat:write` | Access denied |
| Private channel B | Bot joined | `chat:write` | Send succeeds if other conditions hold |
| Private channel B | Bot joined | Missing `chat:write` | `missing_scope` or corresponding permission error |
| Private channel B | Bot joined, but token from another workspace | Installation mismatch | Not found / unauthorized |

In mock tests, simulate both `channel_not_found` and `not_in_channel` since Slack may return different errors depending on channel visibility. Tests must also verify the sender never falls back to another tenant's token.

## 17. Test OAuth scope upgrades

Adding a scope to Slack app configuration does not mean the running token automatically acquires that scope. You must test the entire reauthorization loop:

- Before the upgrade, the installation lacks the scope and the sender classifies `missing_scope`.
- The OAuth authorize flow requests the minimal new scope.
- The callback verifies `state` and exchanges the code.
- The installation persists the new scopes alongside the credential for the right workspace.
- The secret is updated and stale client caches are invalidated when needed.
- New requests use the new credential/version.
- Destinations remain bound to the right installation.
- Older deliveries are retried only once the installation is active and policy permits.

Never write OAuth codes, client secrets, bot tokens, or refresh tokens to test output. If the new scope is rejected by an admin, the installation must remain in an action-required state and the sender must not try credentials from another workspace.

## 18. Operator runbook

When receiving a report that "the bot posts to public channels but private channels fail," follow these steps:

1. Gather delivery ID, installation ID, team ID, channel ID, and error code.
2. Confirm the token is resolved from the right installation using safe metadata; do not display the token.
3. Call `auth.test` to verify team/bot identity.
4. Verify the channel ID in the right workspace.
5. Ask the channel owner/admin whether the app/bot has been added to the private channel.
6. If not, have them add the bot via the Slack UI in accordance with organizational policy.
7. If it is already a member, verify `chat:write` and the scopes required by the method.
8. If scopes were just added, reauthorize the installation and verify the new scope response.
9. Check whether the channel is archived, as well as Slack Connect and Enterprise Grid context.
10. Send a safe test message, inspect the response, and confirm the right channel.
11. Put blocked deliveries into controlled retry after the configuration is fixed.

Document the root cause and remediation in the internal ticket/runbook. Do not write tokens, webhook URLs, or private message contents into diagnostic logs.

## 19. Observability for private-channel errors

To distinguish membership errors from authentication or network errors, logs and metrics must include sufficient fields without leaking secrets.

Structured logs can include:

- Event name such as `slack_delivery_blocked`;
- Internal installation ID;
- Loggable tenant key;
- Team ID and channel ID per data policy;
- Transport and Slack method;
- Normalized error code;
- Delivery ID, attempt ID, and correlation ID;
- HTTP status and Slack request ID if available;
- Verified membership status or `UNKNOWN`.

Metrics should use low-cardinality labels:

    slack_delivery_failures_total{transport="web_api",error_class="membership"}
    slack_delivery_failures_total{transport="web_api",error_class="missing_scope"}
    slack_destination_blocked_total{reason="private_channel_access"}

Do not place channel ID, team ID, tokens, or correlation IDs in metric labels. When investigating a specific delivery, query the log/audit store by delivery ID or correlation ID with appropriate access controls.

## 20. End-to-end example: fixing a private channel failure for workspace Acme

Workspace Acme installs the Slack app, and the bot successfully posts to the public channel `#deployments`. When the application posts to the private channel `#support-on-call`, the Slack API returns `channel_not_found`. Initially, the engineering team suspects missing private-channel read scopes and considers adding several administrative scopes.

The operations team runs `auth.test` using the installation's actual token and confirms the bot user and team ID match workspace Acme. The destination record also contains the exact channel ID from the provided configuration. Next, the channel owner confirms the bot has not yet been added to the private channel. This is the crucial distinction: the app was installed in the workspace, but the bot did not yet have membership in the channel.

The channel owner opens the private channel and adds the app/bot via Integrations in accordance with workspace policy. Afterwards, a diagnostic request can see the channel metadata and confirms the bot is a member. The sender uses the existing bot token with `chat:write` to call `chat.postMessage`; the test message appears in the channel.

There is no need to add `chat:write.public`, because that scope only serves public channels. Nor is there any need to grant `groups:write` once an authorized user added the bot via the Slack UI and the app does not need to manage channels via API. Previously failed deliveries were held in `BLOCKED_MEMBERSHIP` and were only released for retry by an operator after access was confirmed. Other errors such as revoked tokens or archived channels retain their own distinct states.

If the same system serves other tenants, the installation resolver continues selecting tokens and channels per tenant. Adding the bot to Acme's private channel does not alter permissions in other workspaces. Whenever a new private channel is configured, repeat the verification process for channel ID, membership, scopes, and test sending.

## 21. Verification checklist before resuming delivery

- [ ] Token belongs to the right installation and team/workspace.
- [ ] Channel ID belongs to the right workspace context.
- [ ] Bot has been added to the private channel.
- [ ] `chat:write` scope has been granted to the bot token.
- [ ] If new scopes were needed, the installation was reauthorized and the new scope response saved.
- [ ] Channel is not archived or blocked by an unresolved policy.
- [ ] Slack Connect/Enterprise Grid context has been verified if applicable.
- [ ] Test message delivered successfully to the right private channel.
- [ ] Blocked deliveries are retried in a controlled manner.
- [ ] Logs contain no tokens, webhook URLs, or sensitive content.

When a bot can post to public channels but fails on private channels, check workspace identity, channel ID, and membership first. `chat:write.public` does not grant access to private channels; the bot must be added to the channel by an authorized person. Classifying errors by membership, scope, installation, and channel state helps fix the true cause, avoids over-provisioning permissions, and prevents futile retries.
