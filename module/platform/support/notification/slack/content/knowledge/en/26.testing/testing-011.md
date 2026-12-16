# Verifying display and access permissions in a test workspace with explicit destinations

A Slack notification that succeeds at the HTTP layer can still fail for recipients: the bot posts into the wrong channel, the bot lacks permission to view or post into the intended channel, the message renders differently on mobile, links fail to open, mentions do not notify the right group, or Block Kit drops key content on another client.

Therefore, integration testing must verify three things together: **the right workspace, the right destination, and the right recipient experience**. For a Java/Spring Slack notification system, use a dedicated test workspace, configure target channels explicitly by ID, verify bot membership/permissions before sending, and inspect the actual message across supported Slack clients.

This lesson explains how to prepare a test workspace and test destination, verify installations and permissions, validate routes before calling Slack, test Web API and Incoming Webhooks, evaluate Block Kit on desktop/mobile, verify threads, mentions, links, and accessibility, and build repeatable smoke tests without polluting real channels.

## 1. Objectives and scope of the test

An end-to-end Slack notification test must answer:

1. Did the application select the right Slack app installation and workspace?
2. Does the channel or webhook destination match the test configuration?
3. Can the bot access and post messages to that destination?
4. Does the message appear with the right content, formatting, and thread placement?
5. Can intended recipients see, read, and open the links?
6. Did the test create duplicates, mass mentions, or sensitive data exposure?
7. When the destination is wrong or permissions are missing, does the application fail clearly without posting elsewhere?

Do not check only HTTP 200 responses. The Slack Web API typically returns a JSON response with an `ok` field; the application must confirm `ok: true`, matching channel, and a message `ts`. For Incoming Webhooks, a success response is typically HTTP 200 with body `ok`, yet you must still verify the message appears in the channel bound to that webhook.

Tests must distinguish:

- **Unit tests**: verify routing, payloads, permission policies, and error handling without calling Slack.
- **Contract/API tests**: verify requests/responses against the Slack API or a mock server.
- **Smoke tests in a test workspace**: send a real message to a test channel and verify the outcome.
- **Visual/accessibility tests**: testers open the message in Slack clients and verify rendering, readability, and interaction.

Never treat a successful send in a mock server as proof that Slack permissions or client rendering are correct.

## 2. Creating a dedicated test workspace

Maintain a Slack workspace dedicated to integration testing. This workspace can contain channels such as:

| Test channel | Purpose |
|---|---|
| #qa-slack-notifications | Receives routine smoke tests |
| #qa-slack-private | Tests private channels and membership |
| #qa-slack-threads | Tests root messages and thread replies |
| #qa-slack-block-kit | Tests Block Kit, links, and rendering |
| #qa-slack-errors | Tests intentional error cases and test alerts |

Channel names are only for human recognition. In configuration and code, use verified channel IDs.

The test workspace should have:

- A dedicated test Slack app or an installation clearly separated from production.
- A dedicated bot user to test identity and permissions.
- Tester accounts assigned as channel members.
- A private channel to verify controlled access.
- Synthetic test data containing no real customer or incident data.
- A procedure to clean up test messages and revoke credentials after testing ends.

Never use production channels to test payloads, mentions, or intentional permission errors. If your organization lacks a test workspace, request an environment and suitable permissions from a Slack admin before running live smoke tests.

## 3. Destinations must be configured explicitly

Every smoke test run must know exactly where the message will go. Never derive a channel from an implicit default name, never reuse the last successfully posted channel, and never fall back to another workspace.

Spring configuration example:

~~~yaml
app:
  slack:
    test:
      enabled: true
      workspace-key: qa-workspace
      channel-id: C012QA12345
      expected-channel-name: qa-slack-notifications
      allow-mentions: false
      allow-fanout: false
~~~

Values above are illustrative placeholders. `workspace-key` must resolve to the test installation, and `channel-id` must belong to that exact workspace. `expected-channel-name` only helps operators read configuration; the channel ID is the delivery identifier.

A destination can be modeled as:

~~~java
public record SlackTestDestination(
    String workspaceKey,
    String workspaceId,
    String channelId,
    String expectedChannelName,
    boolean allowMentions,
    boolean allowFanout
) {}
~~~

Before sending, verify:

- Test mode is enabled.
- The workspace key is allowlisted for testing.
- The installation belongs to the expected workspace.
- The channel ID belongs to that workspace.
- The channel is not archived.
- The bot has been invited to the channel.
- Test policy forbids out-of-scope fan-out or mentions.

If any condition fails, abort the test and report a configuration error. Never pick another channel automatically just to let the test pass.

### 3.1. Guard against accidental production sends

You can add a guard at the sender layer:

~~~java
public void assertTestDestination(
        SlackTestDestination destination,
        Set<String> allowedTestWorkspaces,
        String expectedWorkspaceId
) {
    if (!allowedTestWorkspaces.contains(destination.workspaceKey())) {
        throw new IllegalStateException(
            "Workspace is not allowlisted for Slack integration tests"
        );
    }

    if (destination.channelId() == null
            || destination.channelId().isBlank()) {
        throw new IllegalArgumentException(
            "A test channel ID must be configured explicitly"
        );
    }

    if (!expectedWorkspaceId.equals(destination.workspaceId())) {
        throw new IllegalStateException(
            "Destination belongs to an unexpected Slack workspace"
        );
    }
}
~~~

This guard is a policy example. In real implementations, use a dedicated test configuration type and never let test runners override `workspace-key` or `channel-id` with arbitrary caller-supplied values.

Check mentions and fan-out independently of destination checks:

~~~java
public void assertDeliveryPolicy(
        SlackTestDestination destination,
        int destinationCount,
        boolean messageContainsMention
) {
    if (!destination.allowFanout() && destinationCount > 1) {
        throw new IllegalStateException("Fan-out is disabled for this test");
    }

    if (!destination.allowMentions() && messageContainsMention) {
        throw new IllegalStateException("Mentions are disabled for this test");
    }
}
~~~

Thus, a test can explicitly enable approved mentions while still sending to only one destination; fan-out and mentions are separate permissions.

An additional safeguard is requiring test messages to carry a recognizable prefix such as `[QA SLACK TEST]` and a unique reference. Prefixes help readers recognize test data, but do not replace workspace/destination allowlists.

## 4. Verifying the right installation and workspace

Before checking the channel, verify the credential belongs to the expected Slack app and workspace.

For a bot token, call `auth.test` to validate the current token and retrieve the corresponding team/user info. Compare the returned team ID against the workspace ID configured for the test.

Verification flow:

~~~text
Test configuration
       |
       v
Resolve installation by workspace-key
       |
       v
Load bot credential for that installation
       |
       v
Call auth.test
       |
       v
Compare returned team/app identity
       |
       +--> mismatch --> stop test
       |
       v
Inspect configured channel
       |
       v
Check bot membership and send permission
       |
       v
Post test message
~~~

Never log tokens or Authorization headers when calling `auth.test`. Log only the credential reference, verified workspace ID, and check result.

If the application supports multiple workspaces, checking token validity alone is insufficient. A valid token for workspace A can still post a misrouted notification if routing points to a channel ID in workspace B.

You can resolve via the installation store:

~~~java
SlackInstallation installation =
    installationRepository.findActiveByWorkspaceKey("qa-workspace")
        .orElseThrow(() ->
            new IllegalStateException("QA Slack installation not found")
        );

if (!installation.workspaceId().equals(expectedWorkspaceId)) {
    throw new IllegalStateException("Unexpected Slack workspace");
}
~~~

`SlackInstallation`, repositories, and `expectedWorkspaceId` are application-defined types/values. Take the expected workspace ID from reviewed test configuration, not inferred from a default workspace token.

## 5. Verifying channel existence and type

After verifying the workspace, verify the configured channel ID.

With the Web API, `conversations.info` provides channel details such as ID, name, and archive status. Required read permissions depend on channel type and granted scopes. Do not add broad scopes solely for testing; request only read permissions aligned with destination types the application actually supports.

Verify:

- Returned ID matches the channel ID in test config.
- Channel belongs to the resolved workspace.
- Channel is not archived.
- Display name matches expected name if configured.
- Channel type is public/private matching the test case.
- Channel is not a mistakenly entered production destination.

Abbreviated response example:

~~~json
{
  "ok": true,
  "channel": {
    "id": "C012QA12345",
    "name": "qa-slack-notifications",
    "is_archived": false,
    "is_private": false
  }
}
~~~

The response above is mock illustrative data. In real tests, verify the fields returned by Slack and handle `ok: false`.

If the API returns `channel_not_found`, never automatically search for a channel with the same name and post there. Matching names do not prove an approved destination. Update the channel ID in test config after an administrator confirms the right destination.

## 6. Verifying bot membership and access permissions

A channel existing does not mean the bot can post into it.

For test channels, invite the bot following administrative procedures. For private channels, the bot must be invited; knowing the channel ID does not grant access automatically.

Checks by channel type:

| Check | Public channel | Private channel |
|---|---|---|
| Channel exists | Yes | Yes, if app holds appropriate read scope |
| Bot membership | Verify bot is in channel | Bot must be invited |
| Tester readability | Verify test account is a member | Tester must be invited |
| Sender can post | Verify via bot permissions and test message | Verify after bot is invited |
| Private content | Use synthetic data | Use synthetic data, limit members |

You can use `conversations.members` when the app holds the appropriate membership read scope to verify the bot user ID is in the member list. Without that scope, rely on administrative confirmation or a controlled message smoke test to verify posting capability. Never request broader member-read scopes than needed solely for testing convenience.

Common errors:

- `not_in_channel`: bot has not joined the channel.
- `channel_not_found`: wrong channel ID, channel unavailable to installation, or bot lacks access.
- `missing_scope`: token lacks required scope.
- `is_archived`: channel is archived.
- `invalid_auth`: token is invalid or no longer accepted.

Error names vary by API method and workspace state; persist sanitized actual Slack error codes for diagnostics.

Never handle permission errors by automatically joining the bot to every channel. Membership is an administrative decision; tests should only verify and report missing permissions.

## 7. Verifying scopes against actual features

Scopes must reflect the app's functionality. Examples:

| Feature | Related scope or configuration |
|---|---|
| Sending messages via Web API | `chat:write` |
| Sending messages via Incoming Webhooks | `incoming-webhook` in OAuth flow |
| Reading channel info | Conversation read scope suited to channel type |
| Reading member list | Membership read scope suited to channel type |
| Using Socket Mode | App-level token with `connections:write` |

This is an illustrative mapping, not a complete scope list for every API. Consult documentation for the actual method and conversation type. Never grant extra user scopes or admin privileges just to simplify a smoke test.

Tests should verify the app uses the right credential type:

- Bot token for Web API message senders.
- Webhook URL for Incoming Webhooks senders.
- App-level token for Socket Mode connections.
- User token only when testing a feature that genuinely acts under user identity.

Never use an app-level token to call `chat.postMessage`, and never treat a webhook URL like a bot token.

## 8. Testing message sending with the Web API

With the Web API, the destination is passed explicitly in the `channel` parameter. Use the test workspace's channel ID.

Sample request:

~~~json
{
  "channel": "C012QA12345",
  "text": "[QA SLACK TEST] Smoke test from notification-service",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*[QA SLACK TEST]* Notification sender connected."
      }
    }
  ]
}
~~~

When calling `chat.postMessage`, verify:

1. HTTP response is received.
2. JSON has `ok: true`.
3. `channel` in response matches configured destination.
4. Message `ts` is present.
5. No unexpected warnings or anomalous response fields require handling.
6. The message actually appears in the expected channel.

Save `channel` and `ts` for thread testing or cleanup per test policy. Never treat HTTP 200 as sufficient if JSON has `ok: false`.

Result verification example:

~~~java
public void assertSlackPostResult(
        SlackPostMessageResponse response,
        SlackTestDestination destination
) {
    if (response == null || !response.ok()) {
        throw new SlackSmokeTestException("Slack rejected test message");
    }

    if (!destination.channelId().equals(response.channel())) {
        throw new SlackSmokeTestException(
            "Slack response channel differs from configured destination"
        );
    }

    if (response.ts() == null || response.ts().isBlank()) {
        throw new SlackSmokeTestException(
            "Slack did not return a message timestamp"
        );
    }
}
~~~

Response DTOs and exceptions are application-defined types. Never include tokens, full sensitive responses, or customer content in exception messages.

### 8.1. Verifying thread replies

After posting the root message, use the root message's `channel` and `thread_ts` to post a reply. Confirm the reply nests under the right root without creating a second root message.

Tests should verify:

- Root message posts to the configured channel.
- Reply uses the exact `thread_ts`.
- Reply content contains the test reference.
- No real groups are mentioned.
- Replies are not broadcast to the main channel unless part of the test case.

A complete thread test should include a root message, an update reply, and a resolution reply. After verification, clean up test messages if workspace policy permits.

## 9. Testing Incoming Webhooks

An Incoming Webhook URL is bound to a destination when configuring/authorizing the app. Webhook payloads are not an arbitrary channel picker like the Web API's `channel` parameter.

Therefore, Incoming Webhook tests must verify:

- The Webhook URL belongs to the test installation.
- The Webhook is bound to the expected test channel.
- Credentials are loaded from a secret store, not test files or logs.
- Messages appear in the exact bound channel.
- No production webhooks exist in test configuration.

Success responses typically return HTTP 200 and body `ok`. However, inspect the Slack client to confirm the actual destination is right. Never log the full URL because the URL itself is a secret.

If the webhook channel must change, follow the webhook installation/configuration flow and store the new URL securely. Never attempt to pass `channel` inside the payload to override a webhook's bound channel.

Keep separate tests for Web API and Incoming Webhooks because destination selection and credentials differ.

## 10. Inspecting Block Kit in Slack clients

Valid JSON payloads do not guarantee readable messages. Block Kit must be checked in real Slack clients, especially when messages include multiple sections, fields, context, buttons, or links.

A sample test message payload can look like:

~~~json
{
  "text": "[QA SLACK TEST] Payment API is being tested in QA workspace. No production impact.",
  "blocks": [
    {
      "type": "header",
      "text": {
        "type": "plain_text",
        "text": "[QA] Notification check",
        "emoji": true
      }
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Service:* payment-api\n*Environment:* qa\n*Impact:* No production impact."
      }
    },
    {
      "type": "section",
      "fields": [
        {
          "type": "mrkdwn",
          "text": "*Severity*\nINFO"
        },
        {
          "type": "mrkdwn",
          "text": "*Owner*\nPayments QA"
        }
      ]
    },
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "<https://example.test/run/123|Open test run>"
      }
    },
    {
      "type": "context",
      "elements": [
        {
          "type": "plain_text",
          "text": "Reference: qa-notification-001"
        }
      ]
    }
  ]
}
~~~

URLs and references are mock test data. Never use production links containing tokens or personal data in query strings.

Inspect these aspects:

- Header is not truncated or misleading.
- Severity and environment are immediately visible.
- Sections and fields follow a scannable order.
- Links have descriptive labels.
- Context contains no sensitive information.
- Message remains understandable when blocks are not rendered in full.
- Emoji is not the sole indicator of severity.
- Long content does not obscure next actions or references.

### 10.1. Checking fallback text

When messages contain `blocks`, top-level `text` should summarize the event and essential info for clients or assistive technologies.

Never use generic fallbacks like `New notification`. Include at least:

- Event or status.
- Service and environment.
- Brief impact.
- Next action or where to view details if applicable.

Compare fallback text against rendered block content. If blocks state an incident has recovered while fallback still says the service is failing, the test must fail.

### 10.2. Checking desktop, mobile, and themes

The same payload can render differently due to screen width, client version, or theme.

Test at minimum:

| Display environment | What to verify |
|---|---|
| Slack desktop | Block order, links, fields, and threads |
| Slack mobile | Headers, long lines, links, and tap targets on buttons |
| Light theme | Colors and status badges have sufficient contrast |
| Dark theme | Content does not depend on background colors |
| Narrow window | Message remains legible without hiding critical info |
| Screen reader | Fallback and reading order preserve context |

Never use colors or emoji as the sole signal. Labels like `HIGH`, `CRITICAL`, and `RESOLVED` should appear in clear text.

## 11. Checking links, buttons, and mentions

Test messages should link to a test page accessible by tester accounts.

Verify:

- Links open the right test hostname and path.
- Tester accounts have view permissions.
- Links do not unexpectedly redirect to production.
- URLs contain no access tokens, webhook URLs, client secrets, or personal data.
- Link labels accurately describe targets.
- Buttons trigger handled actions if the payload uses interactive components.

For mentions, keep them disabled by default in smoke tests. If user-group mentions must be verified, use a dedicated user group in the test workspace with a verified ID. Never mention `@channel`, `@here`, or production on-call groups.

Mention tests should inspect both rendered text and the entity resolved by Slack. Never assume a mention reached the right group solely by checking mention syntax in a string.

## 12. Verifying recipient read access

A bot posting successfully does not guarantee everyone in the target audience can read the message.

Create a tester matrix:

| Test account | Public channel | Private channel | Expected outcome |
|---|---|---|---|
| QA member A | Member | Member | Reads both |
| QA member B | Member | Not invited | Reads public, cannot read private |
| Test bot | Invited | Invited | Posts to both |
| Workspace outsider | Non-member | Non-member | Not treated as valid audience |

Use only organization-managed test accounts. Never test permissions by adding real personnel or external accounts into production channels.

For private channels, confirm both the bot and intended recipients were invited. If recipients lack read access, messages may land in the right channel without reaching the intended audience.

If the application enforces team-based security, check both Slack permissions and source-system permissions. Slack channel membership does not replace authorization in dashboards or incident systems.

## 13. Test data and privacy

Test workspaces must use synthetic data:

- Service and incident IDs with QA prefixes.
- Synthetic emails and user identities.
- No real customer payloads.
- No stack traces containing secrets.
- No tokens or webhook URLs inside messages.
- Links pointing only to test systems or suitable public documentation.

Create an explicit test fixture:

~~~json
{
  "notificationId": "qa-notification-001",
  "service": "payment-api",
  "environment": "qa",
  "severity": "INFO",
  "impact": "No production impact",
  "owner": "Payments QA",
  "reference": "QA-INC-001"
}
~~~

You can use this fixture to test both formatters and senders. Never take a real production incident and merely swap the channel name; the payload may still carry sensitive data.

When cleaning up test data, retain only minimal audit fields such as test run ID, timestamp, destination ID, and outcome. Do not retain full message bodies unless needed for investigation.

## 14. Automating smoke tests in Java/Spring

You can create a dedicated test profile, such as `slack-qa`, enabled only when test destinations are configured.

Properties example:

~~~yaml
spring:
  config:
    activate:
      on-profile: slack-qa

app:
  slack:
    test:
      enabled: true
      workspace-key: qa-workspace
      channel-id: C012QA12345
      allow-mentions: false
      allow-fanout: false
~~~

Tests must abort immediately if `enabled` is false, the workspace is not allowlisted, or the channel ID is unconfigured.

Skeleton integration test example:

~~~java
@SpringBootTest
@ActiveProfiles("slack-qa")
class SlackNotificationSmokeTest {

    @Autowired
    SlackNotificationSender sender;

    @Autowired
    SlackTestDestinationProvider destinationProvider;

    @Test
    void postsToTheConfiguredQaChannel() {
        SlackTestDestination destination =
            destinationProvider.requireExplicitDestination();

        SlackMessage message = SlackMessage.text(
            "[QA SLACK TEST] smoke-test-001"
        );

        SlackDeliveryResult result =
            sender.sendTo(destination, message);

        assertThat(result.ok()).isTrue();
        assertThat(result.channelId())
            .isEqualTo(destination.channelId());
        assertThat(result.messageTs()).isNotBlank();
    }
}
~~~

Classes shown are application-defined examples. Real tests should verify workspace identity before calling the sender, assert response `ok`, channel, and timestamp, and record the reference so testers can open the message in Slack clients.

Do not run live smoke tests in default unit test runs or CI on every pull request unless credentials and test workspaces are properly managed. Separate them into a conditional integration job pulling secrets from a secret manager with its own rate limits.

### 14.1. Separating non-Slack tests from live-Slack tests

| Test | Calls real Slack? | Objective |
|---|---|---|
| Routing unit test | No | Select right workspace/channel per rules |
| Formatter test | No | Correct payload and fallback text |
| Permission policy test | No | Prevent sending to unapproved destinations |
| API adapter contract test | Mock server | Request serialization and response parsing |
| Slack smoke test | Yes | Verify tokens, destinations, and delivery |
| Visual review | Yes | Verify rendering on Slack clients |
| Access review | Yes | Verify recipients can read the channel |

Do not turn unit tests into network tests by making every test post real messages. That makes suites slow, flaky, and noisy in channels.

## 15. Controlled error verification

A good test suite proves the application stops cleanly when workspaces or destinations are misconfigured.

Cases:

| Scenario | How to trigger in test workspace | Expected outcome |
|---|---|---|
| Wrong channel ID | Use dummy ID in test config | Stop before sending or receive clear error |
| Bot not invited | Use separate test channel without inviting bot | Never fall back to another channel |
| Inaccessible private channel | Bot is not a member | Report missing permissions |
| Invalid token | Use revoked test credential | Report auth failure, never log token |
| Missing scope | Use test app lacking required API scope | Report `missing_scope` |
| Archived channel | Use archived test channel | Route blocked |
| Invalid webhook | Use revoked test webhook | Report delivery failure |
| HTTP 429 | Mock Slack API or limiter | Respect `Retry-After` |
| HTTP 5xx | Mock transient error response | Bounded retry |
| Slack `ok` false | Mock JSON error | Do not mark `SENT` |
| Mismatched response channel | Mock channel ID differing from destination | Test fails and never marks success |

Never intentionally revoke production credentials or archive production channels for test cases. Create dedicated resources inside the test workspace and clean them up afterward.

## 16. Verifying outcomes and cleaning up test messages

Smoke tests should tag messages with a unique reference, such as `qa-run-20261213-001`, so testers can locate exact messages.

After sending:

1. Verify API response.
2. Open the right test workspace.
3. Open the configured channel.
4. Locate the message by reference.
5. Inspect content, blocks, links, and threads.
6. Log in with a tester recipient account to verify read permissions.
7. Record results and message timestamp.
8. Delete or retain messages per test workspace retention policy.

If using `chat.delete`, verify the bot has permission and owns the message. Never delete user-created messages or messages outside the test run. Messages can be left in place if the test workspace uses short retention and the channel is dedicated to QA.

Never clean up by bulk-deleting channels or conversations. Delete only the exact message IDs/references created by the test run.

## 17. Test result reporting

A smoke test report should include enough details for reproducibility:

~~~text
Test run: qa-notification-001
Application: notification-service
Slack app: support-notifier-qa
Workspace key: qa-workspace
Workspace ID: T012QA12345
Destination: C012QA12345
Channel: qa-slack-notifications
Transport: Web API
Credential type: bot
Auth check: PASS
Channel check: PASS
Bot membership: PASS
Post response: ok=true
Message timestamp: 1765600000.000100
Thread reply: PASS
Desktop render: PASS
Mobile render: PASS
Reader access: PASS
Mentions: DISABLED
Fan-out: DISABLED
Result: PASS
~~~

Never record access tokens, refresh tokens, webhook URLs, or client secrets in reports. If credential correlation is required, use an internal credential ID or token version.

Store reports in CI or test management systems. Use controlled `workspace_id`, `channel_id`, and test run IDs; never include real people's names or customer data.

## 18. Checklist before enabling Slack notifications in production

- [ ] Test workspace is separated from production.
- [ ] Dedicated test installation and credentials are configured.
- [ ] Test destination specifies explicit workspace key and channel ID.
- [ ] Sender enforces guards blocking non-allowlisted workspaces/channels.
- [ ] Bot is invited to target test channels.
- [ ] Testers hold read permissions in test channels.
- [ ] Scopes cover only features requiring verification.
- [ ] Web API and Incoming Webhooks are tested separately.
- [ ] `ok` response, channel ID, and message timestamp are verified.
- [ ] Thread replies point to the right root message.
- [ ] Block Kit is inspected on desktop and mobile.
- [ ] Fallback text provides sufficient context.
- [ ] Links and buttons open the right test systems.
- [ ] Mentions and fan-out are disabled by default in smoke tests.
- [ ] Test data contains no secrets or customer information.
- [ ] Token, scope, membership, channel, and rate-limit errors are tested.
- [ ] Test reports contain no credentials.
- [ ] Test messages are cleaned up or retained per retention policy.
- [ ] Production routes are enabled only after workspace and destination tests PASS.

## 19. Implementation principles

Slack notification testing must verify the right workspace, right channel or webhook destination, right bot permissions, and right recipient experience. Use a dedicated test workspace, configure channel IDs explicitly, and verify installation and membership before sending. If a route is wrong or the bot lacks permissions, fail clearly without falling back elsewhere.

Test Web API and Incoming Webhooks under their own mechanisms, checking both responses and actual posted messages. Open messages on desktop/mobile to check Block Kit, fallback text, links, mentions, threads, and tester read access. Use synthetic data, restrict fan-out, disable mentions by default, and keep secrets out of reports.

Enable production routing only after smoke tests, visual reviews, and access reviews pass. That ensures notifications are not only accepted by Slack, but reach the right people in the right place in a readable, actionable form.

## 20. Official references

- [Slack auth.test](https://docs.slack.dev/reference/methods/auth.test/)
- [Slack conversations.info](https://docs.slack.dev/reference/methods/conversations.info/)
- [Slack conversations.members](https://docs.slack.dev/reference/methods/conversations.members/)
- [Slack chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Slack Incoming Webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks/)
- [Slack Block Kit](https://docs.slack.dev/block-kit/)
- [Slack message formatting and accessibility](https://docs.slack.dev/messaging/formatting-message-text/)
- [Slack OAuth scopes](https://docs.slack.dev/reference/scopes/)
- [Java Slack SDK Web API basics](https://docs.slack.dev/tools/java-slack-sdk/guides/web-api-basics/)
