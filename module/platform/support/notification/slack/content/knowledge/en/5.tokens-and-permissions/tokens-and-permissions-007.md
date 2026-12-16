# `auth.test` and verifying a token's workspace and identity

## 1. Why verify a token before sending notifications?

A Java/Spring application can read an environment variable containing a Slack token and still fail to send notifications. The secret might belong to a different workspace, have been revoked, have expired, or not be the type of credential the code expects. In systems with multiple environments or multiple workspaces, a syntactically valid token can still route notifications to the wrong place.

Slack provides the `auth.test` Web API method to verify token-based credentials and return identifying information for the submitted token. The application can use this result to confirm that the token represents the expected workspace and identity before starting to send alerts.

In the `SUPPORT_NOTIFICATION_SLACK` module, identity verification is part of token and permission management. The system uses Incoming Webhooks, the Web API, the Slack SDK, and Block Kit to send notifications from Java/Spring; therefore, it is necessary to distinguish bot tokens, user tokens, and webhook URLs, verify the right workspace, keep credentials secret, and test posting rights in target channels.

`auth.test` is an identity and authentication check. It does not post messages, does not grant additional scopes, and does not prove that the bot has been added to a specific channel. Those checks require separate steps.

## 2. What does `auth.test` check?

`auth.test` is a Slack Web API method at the endpoint:

```text
https://slack.com/api/auth.test
```

The application sends the token in the `Authorization: Bearer ...` header. Slack validates the token and returns identifying details tied to that authentication. For a bot token, the response typically includes workspace and bot user details; for a user token, the identity corresponds to the authorizing user.

Common response fields include:

| Response field | Meaning | How to use |
| --- | --- | --- |
| `ok` | Indicates whether the method succeeded at the Slack API level. | Proceed only if the value is `true`. |
| `team_id` | Workspace ID associated with the token. | Compare against the configured workspace ID. |
| `team` | Workspace name. | Display in operational logs or diagnostics. |
| `url` | Workspace URL. | Helps identify the workspace in admin tools. |
| `user_id` | User or bot user ID associated with the token. | Verify the identity expected by the application. |
| `user` | Returned username or identity string. | Informational only; do not use as the primary identifier key. |
| `bot_id` | Bot ID if the token represents a bot. | Confirm the token belongs to the expected bot. |
| `enterprise_id` | Enterprise organization ID if applicable. | Supports matching in Enterprise Grid environments. |
| `is_enterprise_install` | Indicates whether the app is installed org-wide if present in the response. | Helps select configuration logic for org-level installations. |

An illustrative response using placeholder data:

```json
{
  "ok": true,
  "url": "https://example-workspace.slack.com/",
  "team": "Example Workspace",
  "user": "notification-bot",
  "team_id": "T012AB3CDE",
  "user_id": "U012ABCDEF",
  "bot_id": "B012ABCDEF",
  "is_enterprise_install": false
}
```

Not every installation type returns every field. Handle optional fields safely and rely on the declared token type and installation model. In standard workspace setups, `team_id` is the primary value for confirming the destination. For certain Enterprise-level installations, also cross-check organization metadata and how Slack returns workspace context.

## 3. Distinguishing tokens from Incoming Webhook URLs

`auth.test` checks tokens used to authenticate against the Slack Web API, such as bot tokens or user tokens. An Incoming Webhook URL is a different credential used directly as an HTTP POST target to post messages into a linked channel.

| Credential | Used with | Can be verified with `auth.test`? |
| --- | --- | --- |
| Bot token | Slack Web API, e.g. `chat.postMessage` | Yes. |
| User token | Slack Web API in an authorizing user's context | Yes. |
| Incoming Webhook URL | HTTP POST to the Slack-issued webhook URL | No. |

Never pass a webhook URL into the Bearer header of `auth.test`, and never use a bot token as a webhook URL. If the application uses only Incoming Webhooks, verify the webhook by sending a test payload to a staging channel and checking the response. There is no reason to call `auth.test` with a webhook URL.

Token prefixes like `xoxb-` or `xoxp-` can help identify credential types in some cases, but never rely solely on prefixes to drive processing flows. Declare credential types explicitly in configuration and store tokens in a secret manager.

## 4. Calling `auth.test` over HTTP

You can use `curl` for a quick token check without sending a message:

```bash
curl --silent --show-error --request POST \
  --header "Authorization: Bearer ${SLACK_BOT_TOKEN}" \
  https://slack.com/api/auth.test
```

`SLACK_BOT_TOKEN` must be loaded from a secure environment or secret manager. Never substitute real tokens into documentation, shared shell histories, tickets, or CI logs. Never put tokens in query strings because URLs can be recorded by proxies, logs, or network observability tools.

A successful response has `ok: true`. The application must read the identifying fields and compare them against expected configuration. A successful HTTP status alone is insufficient to conclude the API call succeeded: the Slack Web API can return HTTP 200 with JSON containing `ok: false` and an `error` field explaining the reason.

An error response might look like:

```json
{
  "ok": false,
  "error": "invalid_auth"
}
```

Errors such as invalid tokens, revoked tokens, or missing authentication must be classified so operators can inspect secrets and installation state. If Slack returns HTTP 429, honor `Retry-After`; do not repeatedly poll to verify the same token.

## 5. Checking expected workspace and identity

Do not check only `ok: true`. A token may authenticate successfully yet belong to a staging workspace while the application is running in production. Using that token with another workspace's channel ID will fail delivery or target the wrong context.

Store expected workspace identifiers alongside environment configuration, for example:

```yaml
slack:
  expected-team-id: ${SLACK_EXPECTED_TEAM_ID}
  expected-bot-id: ${SLACK_EXPECTED_BOT_ID:}
  bot-token: ${SLACK_BOT_TOKEN}
```

`team_id` should be the primary comparison key rather than comparing workspace names alone. Workspace names can change or fail to be unique in the way the application assumes; IDs are much more stable keys. In multi-workspace architectures, store expected ID configuration per credential set.

For bot tokens, you can additionally verify `bot_id` or `user_id` if the system knows the expected bot identity. This catches cases where a secret was accidentally replaced with another Slack app's token in the same workspace. Do not use the `user` field as a primary key because display names can change.

Example verification logic:

```java
if (!response.isOk()) {
    throw new SlackAuthenticationException(response.getError());
}

if (!expectedTeamId.equals(response.getTeamId())) {
    throw new SlackWorkspaceMismatchException(
        "Slack token belongs to an unexpected workspace"
    );
}

if (expectedBotId != null && !expectedBotId.isBlank()
        && !expectedBotId.equals(response.getBotId())) {
    throw new SlackIdentityMismatchException(
        "Slack token belongs to an unexpected bot"
    );
}
```

This is post-`auth.test` check logic; handle missing optional ID fields appropriately based on the active installation type. Exception messages must never contain tokens or webhook URLs.

## 6. Integrating `auth.test` with the Slack SDK for Java

In Java applications, use the Slack SDK to call the method instead of hand-building HTTP requests. The example below illustrates verifying a token at startup:

```java
public SlackIdentity verifyToken(
        String token,
        String expectedTeamId,
        String expectedBotId) throws SlackApiException, IOException {

    MethodsClient methods = Slack.getInstance().methods(token);
    AuthTestResponse response = methods.authTest(req -> req);

    if (!response.isOk()) {
        throw new IllegalStateException(
            "Slack auth.test failed: " + response.getError()
        );
    }

    if (!expectedTeamId.equals(response.getTeamId())) {
        throw new IllegalStateException(
            "Slack token belongs to an unexpected workspace"
        );
    }

    if (expectedBotId != null && !expectedBotId.isBlank()
            && !expectedBotId.equals(response.getBotId())) {
        throw new IllegalStateException(
            "Slack token belongs to an unexpected bot"
        );
    }

    return new SlackIdentity(
        response.getTeamId(),
        response.getTeam(),
        response.getUserId(),
        response.getBotId()
    );
}
```

`MethodsClient`, `AuthTestResponse`, and builder call syntax may vary slightly depending on the Slack SDK version. The snippet highlights the sequence: create a client from the token, call `auth.test`, check `ok`, match workspace and bot identity, and return only the needed identifying fields.

An internal type can store the verification outcome:

```java
public record SlackIdentity(
    String teamId,
    String teamName,
    String userId,
    String botId
) {}
```

Do not store the token inside `SlackIdentity`. The verification component should return only the verified identity; credentials remain managed by a secret provider or dedicated security configuration component.

## 7. Integrating verification into the Spring application lifecycle

For a Slack integration mandatory to operations, verify the token at application startup or when the notification component initializes. An `ApplicationRunner` or dedicated health indicator can run the check and update readiness status.

Sketch example:

```java
@Component
public class SlackStartupVerifier implements ApplicationRunner {
    private final SlackTokenVerifier verifier;
    private final SlackProperties properties;

    public SlackStartupVerifier(
            SlackTokenVerifier verifier,
            SlackProperties properties) {
        this.verifier = verifier;
        this.properties = properties;
    }

    @Override
    public void run(ApplicationArguments args) {
        verifier.verify(
            properties.botToken(),
            properties.expectedTeamId(),
            properties.expectedBotId()
        );
    }
}
```

If Slack is required for the application to meet operational requirements, you can choose to fail fast when the token is invalid or the workspace mismatches. If Slack is only a secondary notification channel, consider allowing the core app to start while marking the integration degraded, queuing notifications, and raising an alert through another monitoring channel. This decision depends on the product's availability requirements.

Do not call `auth.test` before every message. Doing so increases request volume without providing better channel-permission checks. Verify at startup, after token rotation, or on a reasonable operational cadence if detecting revoked credentials is required. Message sending must still handle errors because a token can be revoked after the last check.

## 8. `auth.test` does not replace scope and channel checks

A successful `auth.test` result only confirms that Slack accepts the token and returns its identity. It does not prove the token holds scopes for every method, that the bot has joined target channels, or that the workspace permits posting to those channels.

| What to verify | Appropriate check |
| --- | --- |
| Valid token and workspace identity | Call `auth.test`, inspect `ok`, `team_id`, and expected identity. |
| Token holds required scopes | Inspect the OAuth grant in app/workspace settings and run the corresponding API call in a test environment. |
| Bot has permission to post in channel | Verify the bot was added to the channel and send a test message to a test channel. |
| Webhook URL still active | Send a test payload through the webhook URL itself and inspect the HTTP response. |
| Replying to the right root message in thread | Use valid channel ID and `thread_ts`; inspect the response of the send operation. |

For example, `auth.test` can return `ok: true` while `chat.postMessage` still returns `missing_scope` if the token lacks `chat:write`. Likewise, a token with proper scopes can still get `not_in_channel` when the bot has not joined the channel. Never attempt to resolve those errors by calling `auth.test` repeatedly.

For Incoming Webhooks, verify separately with a test message. Webhook URLs have no token identity to inspect via `auth.test`; the target channel is bound to the webhook during creation and authorization.

## 9. Diagnosing authentication and workspace-mismatch errors

| Outcome or symptom | Possible cause | Resolution path |
| --- | --- | --- |
| `invalid_auth` | Wrong or revoked token, belongs to no valid workspace, or wrong secret loaded. | Check secret source, workspace installation, and token state; re-issue credential if needed. |
| `not_authed` | Request did not send token properly or Authorization header is missing. | Check HTTP client configuration and Bearer header; never place token in URL. |
| `ok: true` but `team_id` mismatches | Token belongs to another workspace, e.g., staging instead of production. | Halt sending, fix secret or expected ID configuration for the environment. |
| Right workspace but `bot_id` mismatches | Token belongs to another bot/app in the same workspace. | Check app installation and secret mapping; swap to the intended bot's token. |
| `auth.test` succeeds but send API returns `missing_scope` | Token is valid but lacks the scope for the send operation. | Check OAuth scopes and complete re-authorization if needed. |
| `auth.test` succeeds but send API returns `not_in_channel` | Bot has not joined the channel or lacks appropriate conversation access. | Invite the bot to the channel and check workspace policies. |
| Webhook URL fails to send | URL revoked, wrong environment, wrong channel, or invalid request payload. | Inspect created webhook, runtime secret, and webhook HTTP response. |
| HTTP 429 | Slack is rate-limiting requests. | Honor `Retry-After`, bound retries, and avoid continuous verification calls. |

When detecting a workspace or bot identity mismatch, block sending immediately. Continuing could post alerts into the wrong audience's workspace or leak operational information. Log environment codes and expected/actual IDs per internal logging policy, but never log the token.

## 10. Multi-environment and multi-workspace verification

A system may maintain separate credential sets for development, staging, and production. Each set should pair an expected workspace ID, expected bot identity, and channel mappings belonging to that exact workspace.

Example per-environment setup:

| Environment | Expected workspace | Credential | Test or operational target |
| --- | --- | --- | --- |
| Development | Development workspace ID | Development bot token | Sandbox channel. |
| Staging | Staging workspace ID | Staging bot token | Notification test channel. |
| Production | Production workspace ID | Production bot token | Approved operational channels. |

Never copy production tokens onto developer machines. At deployment, the app must confirm the loaded token matches that environment's `expected-team-id`. In multi-workspace architectures, each installation requires its own credential and identity configuration; the router must select the right credential set before picking a channel ID.

With Slack Enterprise Grid or org-level installations, clarify whether the app is installed at workspace scope or organization scope. Certain response fields may be optional or vary by installation model. Persist IDs according to the actual deployment topology and avoid assuming a single `team_id` applies to every Enterprise context.

## 11. Pre-deployment token verification checklist

- [ ] Credential is explicitly declared as a bot token, user token, or Incoming Webhook URL.
- [ ] Web API tokens are loaded from a secret manager or secure secret source.
- [ ] `auth.test` returns `ok: true` for bot/user tokens.
- [ ] `team_id` matches the environment's expected workspace ID.
- [ ] `bot_id` or `user_id` matches expected identity if the application configures identity matching.
- [ ] Required scopes are verified separately against the actual APIs called.
- [ ] Bot has access in the test channel and a test message sends successfully.
- [ ] Webhook URLs, if used, are tested via a separate HTTP POST.
- [ ] Tokens and webhook URLs never appear in logs, exceptions, committed config files, or CI artifacts.
- [ ] After token rotation, re-verify identity and test delivery before enabling production traffic.

## 12. Key principles to remember

`auth.test` is a fast check to confirm whether Slack accepts a token and which workspace, user, or bot it represents. Compare `team_id` against environment configuration; when needed, also verify `bot_id` or `user_id`. Workspace names help when reading logs, while IDs are the authoritative matching keys.

An `auth.test` result does not prove scopes, channel membership, or thread-posting access. Verify grants separately and test sending in a sandbox channel. For Incoming Webhooks, test the URL directly with a test payload because a webhook URL is not a token for `auth.test`. Run verification at startup or after credential changes rather than before every message; keep secrets out of logs and halt sending on identity mismatches so notifications always go to the right workspace.
