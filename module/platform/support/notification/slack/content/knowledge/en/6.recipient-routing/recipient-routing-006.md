# Looking Up Users by Email and Evaluating Additional Permission Scopes

When a Java/Spring application needs to send a Slack notification to a specific employee, business data often contains the recipient's email address whereas the Slack Web API requires a user ID to open a direct conversation. The `users.lookupByEmail` method maps an email address to a Slack user profile. Calling this method requires the `users:read.email` scope on the bot token; if the application proceeds to open a DM and send a message, it also needs the permissions corresponding to those two operations.

This lesson belongs to the **Recipient Routing** chapter of the `SUPPORT_NOTIFICATION_SLACK` module. The module guides building a Slack notification system for Java/Spring applications using Incoming Webhooks, the Web API, the Slack SDK, and Block Kit—covering channel or thread routing, token protection, rate limiting, retries, delivery error handling, and testing. The focus here is looking up users by email, understanding what data the additional scope exposes, and deciding when that permission should be granted.

After this lesson, you will be able to:

- Explain why an email address must be mapped to a Slack user ID before opening a DM.
- Use `users.lookupByEmail` with the `users:read.email` scope.
- Distinguish the email-lookup scope from the scopes for opening DMs and posting messages.
- Evaluate privacy risks when an application accesses workspace members' email addresses.
- Handle user-not-found, missing-scope, or DM-open failures without messaging the wrong person.

## 1. Why Is Email Lookup Needed?

Support systems often receive an event from business logic containing assignee information, such as the email of the on-call engineer or ticket creator. The Slack API requires a workspace user identifier to open a DM. Email and Slack user ID are two different kinds of identifiers:

- An email is an attribute in an identity system or user profile. It can change based on organizational or account policies.
- A Slack user ID is a member's identifier within a workspace, typically formatted like `U012ABCDEF0`. The application uses this ID to reference the user via the API.
- A conversation ID is the DM conversation identifier returned by Slack when the application opens a DM. This is the target value passed to `chat.postMessage`.

An individual routing flow typically consists of three steps:

1. Receive the recipient's email from a trusted business data source.
2. Call `users.lookupByEmail` to obtain the Slack user ID.
3. Call `conversations.open` with the user ID to open or retrieve the DM conversation, then use the returned conversation ID to post the message via `chat.postMessage`.

Do not pass an email directly into the `channel` field of `chat.postMessage`. Likewise, do not use a user ID as if it were always a conversation ID. Each step has its own input and permissions: email lookup produces a user ID; opening a DM produces a conversation ID; posting a message consumes a conversation ID.

## 2. `users.lookupByEmail` and the `users:read.email` Scope

The `users.lookupByEmail` method searches for a workspace member by email address and returns the corresponding user profile, including the Slack user ID. The supplied email must match the email address Slack stores for that member. This method requires the `users:read.email` scope on the token being used.

The `users:read.email` scope allows the application to view users' email addresses in the workspace. This is personal data and can be used to link Slack accounts to profiles in external systems. Therefore, grant this scope only when the routing feature genuinely requires email lookup.

Example bot token scope declaration in a Slack app configuration:

```yaml
oauth_config:
  scopes:
    bot:
      - chat:write
      - users:read.email
```

The YAML snippet above illustrates two permissions for a flow involving email lookup and message posting. It is not a complete manifest for every Slack app. Add `users:read.email` only when the application needs to map emails to user IDs; if the application already stores valid user IDs from a managed source and does not perform email lookups, this permission may not be needed.

Distinguishing commonly related scopes:

| Scope | Purpose | When needed |
|---|---|---|
| `users:read.email` | Look up or access member email addresses via supported APIs | When calling `users.lookupByEmail` with a token requiring this permission |
| `users:read` | Read member information via corresponding user methods | When the application also calls profile-reading or user-listing methods requiring this scope |
| `im:write` | Open or create DMs via `conversations.open` | When the application needs to open a DM before sending |
| `chat:write` | Send messages via `chat.postMessage` | When the application posts notifications using the Web API |

Do not add `users:read` just because you added `users:read.email`. The two scopes serve different needs; verify the required scopes for each API method your application actually calls. Similarly, `chat:write.public` does not enable user lookups and does not replace `users:read.email`.

After adding scopes to a Slack app, reinstall the application or complete the OAuth flow again so the token receives the new permissions. Updating scope settings while continuing to use an old token does not grant the request additional permissions.

## 3. Evaluating Whether to Grant Additional Permissions

Before adding a scope, determine whether the application truly needs to look up emails at send time.

**When a trusted Slack user ID already exists:** if the identity system or onboarding flow already stores the user ID for the right workspace and updates it when accounts change, the application can use that ID to open DMs. When `users.lookupByEmail` is not called, there is no need to grant `users:read.email` just to post messages.

**When only an email is available:** if the business source only provides an email and has no email-to-Slack-user-ID mapping table, `users.lookupByEmail` is an appropriate lookup mechanism. In that case, `users:read.email` is needed, and lookups should be restricted to emails with legitimate notification needs.

**When a broader directory or profile view is needed:** if the feature also lists members, reads profiles, or syncs a directory, evaluate corresponding read scopes such as `users:read`. Do not grant broad directory-read permissions merely to solve a single email lookup.

**When sending to fixed channels:** if notifications always go to a configured channel, an Incoming Webhook or a bot token with `chat:write` can satisfy the requirement. Email-based user lookup is unnecessary if there are no individual DMs.

Decision matrix:

| Need | Permissions to consider | Decision |
|---|---|---|
| Post to a known channel via Web API | `chat:write` | `users:read.email` not needed |
| Look up email to find a Slack user ID | `users:read.email` | Grant if the feature genuinely needs lookup |
| Open a DM from a user ID | `im:write` | Grant when the application calls `conversations.open` |
| Post a message to an opened DM | `chat:write` | Use the conversation ID returned by Slack |
| Read user lists or profiles via other methods | Appropriate scopes, potentially including `users:read` | Grant only if that feature exists |

Permissions should be evaluated across the entire operation chain. An application that looks up emails, opens DMs, and sends messages needs permissions for all three steps; an application that only posts to channels does not need email-read permissions. Scoping per feature minimizes the personal data accessible to a token.

## 4. Safe Lookup and Routing Workflow

A support application can implement the workflow as follows:

1. Authenticate/validate the event and identify the recipient from the business system or assignment record.
2. Verify the email exists, is well-formed, and originates from an authorized data source.
3. Call `users.lookupByEmail` using a bot token with the `users:read.email` scope.
4. Check for a successful response and extract the user ID from the returned profile.
5. Open a DM via `conversations.open` if no valid conversation ID is already held.
6. Post the message to the conversation ID via `chat.postMessage` using a bot token with `chat:write`.
7. Persist the event ID, user ID, conversation ID, timestamp, and delivery outcome per internal retention policy.

If any step fails, stop the delivery chain and record the appropriate status. Do not substitute a recipient using an approximate search result, do not DM someone with a similar name, and do not divert private content to a shared channel.

Emails should come from verified sources such as an identity system or a validated ticket record. Do not allow arbitrary event submitters to enter a target email and cause the bot to send sensitive information to that address. For user-triggered actions, verify the caller is authorized to request that notification type for the recipient.

## 5. Lookup Example with the Slack Java SDK

With the Slack Java SDK, instantiate `MethodsClient` using a bot token granted the `users:read.email` scope. Tokens should be loaded from environment variables or a secret manager:

```yaml
slack:
  bot-token: ${SLACK_BOT_TOKEN}
```

Example user-ID lookup service:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.users.UsersLookupByEmailRequest;
import com.slack.api.methods.response.users.UsersLookupByEmailResponse;
import java.io.IOException;
import org.springframework.stereotype.Service;

@Service
public class SlackUserDirectory {
    private final MethodsClient methods;

    public SlackUserDirectory(MethodsClient methods) {
        this.methods = methods;
    }

    public String findUserId(String email)
            throws IOException, SlackApiException {
        if (email == null || email.isBlank()) {
            throw new IllegalArgumentException("Recipient email is required");
        }

        UsersLookupByEmailRequest request =
                UsersLookupByEmailRequest.builder()
                        .email(email.trim())
                        .build();

        UsersLookupByEmailResponse response =
                methods.usersLookupByEmail(request);

        if (!response.isOk() || response.getUser() == null) {
            throw new IllegalStateException(
                    "Slack user lookup failed: " + response.getError());
        }

        return response.getUser().getId();
    }
}
```

The example only trims leading and trailing whitespace before passing the email to the API. Do not rewrite the address into a different email or guess aliases. If the identity system has email normalization rules, apply them at the data boundary and retain the source identifier for traceability.

Do not write full email addresses or entire Slack profiles to logs. When investigation is needed, log the internal event ID, method name, Slack error code, and an identifier masked or hashed according to organizational policy. The sample code throws an exception to clarify the flow; in a production application, translate errors into typed business outcomes rather than letting exceptions containing recipient data propagate into logs.

## 6. Opening a DM and Sending a Message After Lookup

Once a user ID is obtained, the application can open a DM. The `conversations.open` method takes a list of user IDs and returns a channel/conversation ID. Use this ID as the delivery target:

```java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.conversations.ConversationsOpenRequest;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.conversations.ConversationsOpenResponse;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;
import java.io.IOException;
import java.util.List;

public String openDmAndSend(
        MethodsClient methods,
        String userId,
        String message) throws IOException, SlackApiException {

    ConversationsOpenResponse openResponse = methods.conversationsOpen(
            ConversationsOpenRequest.builder()
                    .users(List.of(userId))
                    .build());

    if (!openResponse.isOk()
            || openResponse.getChannel() == null
            || openResponse.getChannel().getId() == null) {
        throw new IllegalStateException(
                "Slack could not open recipient DM: " + openResponse.getError());
    }

    String conversationId = openResponse.getChannel().getId();
    ChatPostMessageResponse postResponse = methods.chatPostMessage(
            ChatPostMessageRequest.builder()
                    .channel(conversationId)
                    .text(message)
                    .build());

    if (!postResponse.isOk()) {
        throw new IllegalStateException(
                "Slack rejected DM message: " + postResponse.getError());
    }

    return postResponse.getTs();
}
```

The code above assumes the application has validated the recipient and holds appropriate scopes for opening DMs (`im:write`) and posting messages (`chat:write`). Opening the DM and posting the message can be separated into two services for easier retry control, conversation ID persistence, and testing.

If the system sends multiple notifications to the same recipient, it can store the conversation ID after a successful open for reuse while valid. Bind the conversation ID to the corresponding workspace and user ID; do not use IDs from another workspace or derive IDs from emails. When Slack rejects a request because the conversation is no longer usable, run the verification and re-open workflow under granted permissions.

## 7. Handling Lookup Outcomes and Permission Errors

Email lookup can fail for several reasons. Do not lump every case into a generic send error, as remediation steps differ.

| Error or outcome | Possible meaning | Resolution |
|---|---|---|
| `missing_scope` | Token lacks `users:read.email` or the scope for the invoked method | Verify the right token and scopes; grant least privilege, reinstall the app, and update the token |
| `users_not_found` | No member matches the email in the workspace accessed by the token | Check the email source, workspace, and account status; do not guess a user ID |
| `invalid_email` | Input email is invalid according to the API | Check data from the identity source and normalization rules |
| `invalid_auth` | Token is incorrect, invalidated, or revoked | Check the secret and token issuance flow; do not log the token |
| `team_access_not_granted` or similar access error | Token is not authorized to access the workspace or required data | Verify the workspace and installation/authorization flow |
| HTTP `429` | Slack is rate-limiting API calls | Honor `Retry-After` and perform bounded retries |
| Network error or HTTP `5xx` | Transient error calling the API | Retry with backoff, jitter, and a maximum attempt limit |
| Opening DM failed | Bot cannot open a conversation with the user or lacks the method's scope | Check user ID, workspace, `im:write` permission, and account status |

Exact error names may vary by API method and version; use the `error` field in the Slack response for classification and consult documentation for the method being called. Do not assume every not-found case can be fixed by granting more scopes.

`users_not_found` is typically a business outcome requiring verification of the email or workspace, not a reason to expand permissions. `missing_scope` is the signal to review permissions, after confirming it refers to the scope of the exact method invoked. After adding a scope, reinstall the application and load the new token before retrying.

For `429`, wait according to `Retry-After`. For transient errors, use exponential backoff with jitter and an attempt limit. Never continuously retry `invalid_email`, `users_not_found`, `missing_scope`, or `invalid_auth` without changing data or configuration.

## 8. Privacy and Limits on Email Usage

Email addresses are personal data. Because the `users:read.email` scope can allow an application to access workspace members' email addresses, define its purpose and limit its usage scope.

- Look up an email only when routing a business-authorized notification.
- Prefer emails from verified identity systems or assignment records.
- Do not use email lookup to harvest directories in bulk if the feature does not require it.
- Do not write full email addresses, tokens, or user profiles to standard logs.
- Store user IDs and conversation IDs only when there is a clear operational need; set appropriate retention periods and access controls.
- When employees leave the organization or change accounts, sync recipient status so information is not sent to old accounts.
- Do not use lookup results to infer a person's role, business permissions, or trust level.

A successful lookup only proves Slack found an account matching that email within the token's workspace scope. It does not prove that person is authorized to see every kind of information or permitted to receive every alert. Notification eligibility must be decided from business policy and data classification before calling the Slack API.

If the email is not in the workspace, the recipient may not have been invited yet, may use a different address, or may belong to another workspace. Transition the event to a pending-verification state or assignment queue. Do not automatically send to someone with a similar email, an unverified alias, or a broader channel.

## 9. Testing Lookup and DM Routing

Unit tests should verify the application sends the right email to `users.lookupByEmail`, handles unsuccessful responses, and skips opening a DM when no valid user ID is available. Mock `MethodsClient` to test the method chain without sending real messages.

Cases to test:

1. Valid email with a matching user: extracts the exact user ID from the response.
2. Blank or malformed email: rejected before calling Slack.
3. Slack returns `users_not_found`: marks the recipient unmapped and sends no message.
4. Token lacks `users:read.email`: records a scope error without infinite retries.
5. Opening DM succeeds: uses the conversation ID returned by Slack when posting.
6. Opening DM fails: does not call `chat.postMessage` with a user ID or fallback email.
7. Sending DM succeeds: persists timestamp `ts` and delivery status.
8. HTTP `429`: honors `Retry-After` and caps retry attempts.
9. Logs and exceptions: contain neither bot tokens nor full email addresses.
10. Recipient changes or account is deactivated: refreshes mapping before sending new notifications.

Integration tests should use a test workspace and accounts created specifically for testing. Do not use a list of real employee emails to test bulk lookups. Do not send sensitive content when verifying permissions; use a clearly identifiable test message.

## 10. Example Applied to a Support System

Suppose a ticket management system stores the email of the on-call engineer. When an incident requires that person's acknowledgment, the orchestrator retrieves the email from the verified assignment record. The Slack directory service looks up the email to obtain the user ID. The DM service opens the conversation and sends a concise notification with the incident ID, priority level, and required action.

If lookup succeeds but opening the DM fails, the event moves to a state awaiting permission or recipient resolution. If Slack cannot find the email, the orchestrator requests verification of the assignment data. If the token lacks a scope, an administrator checks whether `users:read.email` is needed or whether the runtime token was not updated after reinstallation. Never post incident details to a public channel as a substitute.

A minimal permission configuration for the complete flow might include:

```yaml
oauth_config:
  scopes:
    bot:
      - users:read.email
      - im:write
      - chat:write
```

This is an example for an application that needs email lookup, DM opening, and message posting. If the application only posts to channels, omit unnecessary scopes. If trusted user IDs and conversation IDs are already available, skip the lookup or DM-open steps accordingly. Each scope should map to a specific feature and be reviewed whenever that feature changes.

Upon successful delivery, store `event_id`, Slack user ID, conversation ID, timestamp `ts`, and delivery status. Avoid storing full email addresses if unnecessary; if reconciliation is needed, use internal reference keys or appropriate data protection mechanisms. This allows the system to trace routing without turning logs into a secondary email directory.

## Conclusion

`users.lookupByEmail` maps an email address to a Slack user ID and requires the `users:read.email` scope. If the application opens DMs, it needs appropriate permissions for `conversations.open`; if it posts messages, it needs `chat:write`. Grant each scope strictly according to actual operations, prefer managed IDs whenever possible, verify recipients from trusted sources, and protect emails as personal data. When lookup or DM opening fails, hold the event in a verification-needed state rather than guessing a recipient or diverting information to a broader destination.
