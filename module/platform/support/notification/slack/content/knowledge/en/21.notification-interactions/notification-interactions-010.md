# Giving Private Feedback to the Actor Without Noising Up the Channel

When someone clicks a button, selects a menu item, or submits a form in Slack, the application often needs to confirm the action, report input validation errors, or return a result privately to that specific person. Posting every response into the channel causes personal details like "you lack permission", "invalid input", or "action received" to clutter the shared conversation. Slack provides ephemeral messages and interaction responses so applications can reply privately within the conversation context.

For SUPPORT_NOTIFICATION_SLACK on Java/Spring, identify the actor from the verified interaction payload, acknowledge the request to Slack quickly, and then send the private result using chat.postEphemeral or the interaction's response_url. Use regular messages or threads when the information needs to be followed by the whole team. Ephemeral messages fit short, single-user feedback; they are not durable audit storage and do not guarantee the user definitely received or read the content.

## 1. Why give private feedback?

An interaction usually produces two categories of information:

- **Shared information:** an incident was claimed, a service status changed, or a decision needs team visibility.
- **Actor-specific information:** your action was recorded, you lack permission, an input field is invalid, or an option does not apply to your account.

Shared information belongs in a channel message or thread. Feedback meant only for the person who just acted should be sent privately. If every interaction posts a new message into the channel, every time a user opens a menu, picks a filter, or hits a validation error, unnecessary noise piles up in the channel.

| Situation | Appropriate response target | Reason |
|---|---|---|
| User clicks "Claim" and succeeds | Ephemeral to clicker; update shared message if status needs sharing | Actor gets confirmation; team sees who owns it |
| User lacks permission to claim incident | Ephemeral | Error concerns only the actor |
| User picks a filter or opens a menu | Ephemeral or view update | No need for a new channel message |
| User submits modal with missing data | Validation errors in modal or private reply | User needs to fix input; channel does not need to know |
| Incident moves to RESOLVED | Channel/thread message or update original message | Shared status change |
| System cannot handle action due to transient error | Ephemeral to actor; logs/metrics for operations | Avoid turning individual errors into channel noise |

A private response does not mean a separate business action was approved. For example, sending an ephemeral "Request received" only confirms intake; only send "You have been assigned the incident" after the assignment transaction commits.

## 2. Two ways to send private feedback

Slack offers two common mechanisms. Pick based on context and response lifecycle.

### chat.postEphemeral

chat.postEphemeral posts an ephemeral message to one user inside a specific conversation. The request requires channel and user; it can send text or Block Kit. This fits when the backend needs to proactively reply after business validation or an asynchronous job.

Characteristics:

- Only the specified user sees the content in that conversation.
- The user must belong to the relevant conversation; the bot needs access to the conversation.
- The bot token requires the proper scope, typically chat:write.
- Ephemeral messages are not persisted like regular messages in channel history.
- Slack does not guarantee an ephemeral message will always be delivered to the user.
- Do not use chat.update or chat.delete to manage ephemeral messages like durable messages.

### response_url from the interaction payload

When Slack sends an interactive payload to the app, the payload may contain response_url. This is a response URL dedicated to that interaction. The app can POST a response to this URL to send an ephemeral message or, if the intent is to notify the whole channel, select response type in_channel.

To avoid cluttering the channel, specify explicitly:

~~~json
{
  "response_type": "ephemeral",
  "text": "Claim request has been recorded."
}
~~~

Without a need for public announcement, never set response_type to in_channel. response_url is tied to a specific interaction and has an expiration and usage limit; do not treat it as a long-lived webhook URL or use it for an unrelated message.

### Quick comparison

| Criterion | chat.postEphemeral | response_url |
|---|---|---|
| Context | Proactively send to a user in a conversation | Reply to the interaction that issued the URL |
| Recipient identification | Pass channel and user | Slack binds the URL to the interaction; response type controls visibility |
| Credential | Bot token of the right installation | Dedicated URL sent by Slack in the payload |
| Use after async processing | Yes, within business and permission bounds | Possible, provided it is still valid and within URL limits |
| Post publicly to channel | Not the purpose of this method | Possible if in_channel is chosen |
| Long-term management | Not suitable | Not suitable |

You do not need both for every operation. Pick one mechanism as the primary feedback path to avoid sending two confirmations for a single click.

## 3. Distinguishing acknowledgement from user feedback

When Slack sends an interaction to the app's endpoint, the endpoint must acknowledge quickly. Slack requires applications to acknowledge interactions within a short window (typically 3 seconds). Acknowledgement tells Slack the app received the request; it does not have to be content the user sees.

There are three separate steps:

1. **Request verification:** verify the Slack signature and workspace context.
2. **Acknowledgement:** return an HTTP response on time so Slack does not treat the interaction as timed out.
3. **User feedback:** send an ephemeral message, use response_url, or update a view so the actor sees the outcome.

Do not wait to call the Slack Web API, query multiple systems, or run long tasks before acknowledging. If business logic takes time, perform minimal verification and input validation, enqueue the job, acknowledge fast, and send the private result upon completion.

Recommended processing flow:

~~~mermaid
sequenceDiagram
    participant U as Slack user
    participant S as Slack
    participant A as Spring endpoint
    participant Q as Job queue
    participant W as Worker
    U->>S: Click button
    S->>A: Interactive payload
    A->>A: Verify signature and workspace
    A->>Q: Enqueue action if long processing needed
    A-->>S: Fast acknowledge
    S-->>U: End interaction waiting state
    Q->>W: Process business logic
    W->>W: Check permissions and update data
    W->>S: Send ephemeral response
    S-->>U: Display private feedback
~~~

Even if business logic can finish very fast, the endpoint should avoid depending on a second Slack network call before acknowledging. Acknowledging first and sending private feedback afterward prevents the endpoint from timing out when the Slack API is slow.

## 4. Identifying the exact actor from the payload

In the interaction payload, user.id identifies whoever triggered the action. That person is the recipient of private feedback. Never take a user ID from a button's value or from a client-supplied field to decide who receives the notification.

Fields commonly needed:

| Payload field | Role |
|---|---|
| user.id | User who acted |
| team.id | Workspace generating the interaction |
| channel.id | Conversation containing the message/action if provided |
| message.ts or container reference | Identifies the associated message/view depending on interaction type |
| actions[].action_id | Routes to the action handler |
| actions[].value | Business reference code set by the app |
| response_url | Response path for the interaction if provided by Slack |

The application must verify the request signature using the signing secret before trusting the payload. In HTTP mode, compute the signature from the raw request body and timestamp header per Slack's rules; ensure the timestamp is fresh enough to resist replay. Then resolve the installation from team.id/enterprise context and verify the user is authorized for the business action.

For example, a button has value = INC-1042. That value only helps the backend look up the incident. The backend still must verify that payload.user.id is permitted to claim that incident and that the incident is still in an assignable state. Never treat action_id or value as proof of authentication or authorization.

## 5. Sending ephemeral messages with the Java Slack SDK

The example below sends private confirmation to the user who just clicked a button. MethodsClient must be resolved using the bot token for the right installation/workspace:

~~~java
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.response.chat.ChatPostEphemeralResponse;

public class SlackPrivateFeedbackSender {
    private final MethodsClient methods;

    public SlackPrivateFeedbackSender(MethodsClient methods) {
        this.methods = methods;
    }

    public void sendPrivateMessage(
        String channelId,
        String actorUserId,
        String message
    ) throws Exception {
        ChatPostEphemeralResponse response = methods.chatPostEphemeral(request -> request
            .channel(channelId)
            .user(actorUserId)
            .text(message)
        );

        if (!response.isOk()) {
            throw new IllegalStateException(
                "Slack ephemeral response failed: " + response.getError()
            );
        }
    }
}
~~~

A true isOk() response indicates Slack accepted the request at the method level; it does not prove the user read or definitely saw the ephemeral message. If Slack returns user_not_in_channel, channel_not_found, missing_scope, or other errors, classify by error code and never retry blindly.

If Block Kit is needed, pass the blocks list along with an appropriate fallback text:

~~~java
List<LayoutBlock> blocks = Blocks.asBlocks(
    SectionBlock.builder()
        .text(MarkdownTextObject.builder()
            .text("*Request received*\nIncident INC-1042 is being checked.")
            .build())
        .build()
);

ChatPostEphemeralResponse response = methods.chatPostEphemeral(request -> request
    .channel(channelId)
    .user(actorUserId)
    .text("Received request to handle incident INC-1042.")
    .blocks(blocks)
);
~~~

Never put secrets, tokens, or sensitive customer data in text, value, or blocks simply because the message is ephemeral. Ephemeral visibility limits who sees the message in the conversation, not a secret vault or app-controlled end-to-end encryption mechanism.

## 6. Using response_url with response type ephemeral

When replying immediately in the interaction context, you can POST to the response_url provided by Slack. The payload can specify response_type: ephemeral with text or blocks.

Request example:

~~~http
POST <response_url>
Content-Type: application/json

{
  "response_type": "ephemeral",
  "text": "You do not have permission to claim this incident. Please contact the on-call team."
}
~~~

Block Kit can also be sent:

~~~json
{
  "response_type": "ephemeral",
  "text": "Cannot claim incident INC-1042.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Cannot claim incident INC-1042*\nYou do not belong to the group assigned to this service."
      }
    }
  ]
}
~~~

A response URL may support fields like replace_original or delete_original in applicable interaction contexts. Use them only when you genuinely want to replace or delete the original interaction message. This is not general permission to edit any message in Slack.

Treat response_url as a short-lived credential:

- Use only for the interaction that supplied the URL.
- Never log the URL, send it to a browser, or store it as long-term configuration.
- Use it promptly within Slack's validity window and usage limits.
- If enqueuing for asynchronous handling, store it temporarily in a secure store with a short TTL and restricted read access.
- If the URL expires, pick another response method only when valid channel, user, and permissions exist; never retry an expired URL indefinitely.

Once the receiving endpoint has returned its acknowledgement, a subsequent reply via response_url is a follow-up. Do not return a second HTTP response for the initial request.

## 7. Designing success and failure flows

An interaction should deliver private feedback for outcomes the actor needs to know:

| Business outcome | Suggested private feedback | Shared information |
|---|---|---|
| Claim succeeded | "You have been assigned INC-1042." | Update original message to "In progress by ..." if team needs to know |
| Incident already claimed | "INC-1042 was already claimed by Alice." | Keep current shared message state |
| User lacks permission | "You are not in a group permitted to claim this incident." | No need to post extra channel messages |
| Incident already closed | "Incident is already closed; action is no longer valid." | Shared message already reflects closed state |
| System processing | "Request received. Result will be sent privately." | Do not post a new channel message |
| Transient error | "Could not complete yet. Please try again later." | Operational logs/metrics and alerts in the proper system |

Feedback must match the committed outcome. If incident assignment failed because someone else just claimed it, never send "You have been assigned." If the transaction committed yet sending the ephemeral message failed, do not roll back the assignment; record the delivery separately and use an appropriate alternative feedback mechanism.

For long tasks, send an ephemeral intake confirmation if needed, then send one follow-up when finished. Avoid spamming repeated progress updates to the same user; update a single response within the interaction context when supported, or send only the final result.

## 8. Avoiding accidental channel posts

Common design mistakes:

- Using chat.postMessage for every validation reply, causing personal errors to appear in the channel.
- Defaulting response_type = in_channel when only a private confirmation was intended.
- Using the wrong user ID and sending the ephemeral message to the message author instead of the user who clicked the action.
- Sending an ephemeral message to every channel member instead of only the actor.
- Posting both an ephemeral and a channel message with identical content for no business reason.
- Automatically falling back to a public channel post when ephemeral fails, exposing private content.

To prevent these:

1. Create a clear interface such as sendPrivateFeedback(actor, conversation, message).
2. Avoid using the same method for ephemeral and in_channel if callers could pick the wrong mode by mistake.
3. Explicitly set the response type to ephemeral.
4. Take the actor ID from the verified payload.
5. Add tests asserting that the private feedback branch never calls chat.postMessage.
6. Only create channel notifications when the content represents a confirmed shared status change.

One design option is separating two services: SlackPrivateFeedbackSender for actor feedback and SlackChannelNotifier for team announcements. This separation makes it immediately obvious during code review where channel noise could originate.

## 9. Security, permissions, and privacy

Ephemeral feedback still requires the same security discipline as regular messages:

- Verify the signing secret before processing interactive payloads.
- Validate workspace/install identity and user permissions before executing actions.
- Resolve the bot token from the right installation; never use another workspace's token.
- Send only to the relevant user in a conversation they belong to.
- Never place tokens, signing secrets, response URLs, passwords, or payment data into messages.
- Redact customer details and logs/stack traces before sending.
- Never log response URLs or full payloads.
- Bound content to Block Kit schemas and validate URLs if links are included.

Ephemeral reduces who sees content in a channel, but it is not a business data access-control mechanism. The backend must still enforce authorization. If information is too sensitive to display in Slack, return a pointer to an authenticated internal system instead of putting the data into an ephemeral message.

## 10. Error handling and bounded retries

Ephemeral messages are usually tied to a recent action, so their usefulness decays rapidly. Do not apply long retry schedules like you would for durable alerts:

| Error | How to handle |
|---|---|
| missing_scope | Fix scopes and reinstall/reauthorize; do not retry continuously |
| invalid_auth, token_revoked | Restore credentials for the right installation |
| user_not_in_channel | Verify user and conversation; never divert content to the channel |
| channel_not_found | Check channel ID and workspace |
| invalid_blocks, invalid_arguments | Fix payload or parameters before retrying |
| HTTP 429 | Honor Retry-After; retry only if feedback is still useful |
| HTTP 5xx or network error | Short, bounded retry; handle uncertain timeout outcomes |
| response_url expired | Do not retry old URL; consider chat.postEphemeral if context and permissions permit |

chat.postEphemeral does not guarantee delivery. If feedback cannot be delivered, log/meter safely and consider UX-appropriate alternatives, such as updating a view status or letting the user recheck state. Never auto-publish personal errors into the channel to compensate for a failed ephemeral post.

If an action can be clicked multiple times, protect business logic with idempotency or state checks. For example, a "Claim" action must verify the incident is unassigned before updating. Sending an ephemeral reply twice must never cause business assignment to happen twice.

## 11. Spring architectural example: fast acknowledge, delayed feedback

The controller receiving interactions should perform fast steps: verify signature, parse payload, validate minimal fields, enqueue the job, and return an acknowledgement. Calling Slack to send the follow-up runs in a separate service/worker.

~~~java
@RestController
@RequestMapping("/slack/interactions")
public class SlackInteractionController {
    private final SlackSignatureVerifier signatureVerifier;
    private final InteractionParser parser;
    private final InteractionJobQueue jobs;

    public SlackInteractionController(
        SlackSignatureVerifier signatureVerifier,
        InteractionParser parser,
        InteractionJobQueue jobs
    ) {
        this.signatureVerifier = signatureVerifier;
        this.parser = parser;
        this.jobs = jobs;
    }

    @PostMapping(consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE)
    public ResponseEntity<Void> handle(
        @RequestHeader("X-Slack-Request-Timestamp") String timestamp,
        @RequestHeader("X-Slack-Signature") String signature,
        @RequestBody String rawBody
    ) {
        signatureVerifier.verify(timestamp, signature, rawBody);
        String rawPayload = parser.extractPayload(rawBody);

        SlackInteraction interaction = parser.parse(rawPayload);
        jobs.enqueue(interaction);

        return ResponseEntity.ok().build();
    }
}
~~~

This is an illustrative skeleton. How the raw body is read must ensure the signature is computed on the exact bytes/string Slack sent, before any form parser alters the content. enqueue must be fast and handle failures if the queue rejects the job; never return 200 and silently drop the interaction. If using Spring MVC filters/converters, design them to preserve the raw body for signature verification.

Worker processing business logic:

~~~java
@Component
public class SlackInteractionWorker {
    private final IncidentAssignmentService assignments;
    private final SlackPrivateFeedbackSender feedback;
    private final SlackInstallationResolver installations;

    public void process(SlackInteraction interaction) {
        String actorUserId = interaction.userId();
        String channelId = interaction.channelId();
        String incidentId = interaction.actionValue();

        SlackPrivateFeedbackSender feedbackSender =
            installations.feedbackSenderFor(interaction.teamId());
        try {
            AssignmentResult result = assignments.assignIfAllowed(
                incidentId,
                actorUserId
            );
            feedbackSender.sendPrivateMessage(
                channelId,
                actorUserId,
                result.privateMessage()
            );
        } catch (AccessDeniedException ex) {
            feedbackSender.sendPrivateMessage(
                channelId,
                actorUserId,
                "You do not have permission to claim this incident."
            );
        }
    }
}
~~~

This worker snippet illustrates the flow of responsibilities, not a complete ready-to-compile class. In implementation, resolve the installation and MethodsClient for the right team/enterprise context, classify Slack errors, handle duplicate actions, and ensure ephemeral feedback is never sent before knowing the transaction result. Never pass raw tokens into jobs; store only the installation reference and minimal required data.

## 12. Testing private feedback and channel noise

Tests must verify who sees the feedback and which message types are produced:

1. **Actor receives feedback:** user A clicks button; ephemeral is sent with exact user = A.
2. **Others do not receive feedback:** user B in the same channel is not sent A's ephemeral message.
3. **No channel message created:** private feedback branch never calls chat.postMessage and never selects response_type = in_channel.
4. **Unauthorized:** user lacking permission receives a private error ephemeral; business data remains unchanged.
5. **Success:** assignment transaction commits before sending success confirmation.
6. **Business error:** if the transaction rolls back, never send content claiming the action succeeded.
7. **Acknowledgement:** endpoint returns ack within Slack's deadline, even when the Slack Web API is slow.
8. **Invalid signature:** request is rejected before enqueueing or sending feedback.
9. **Workspace mapping:** token/installation is selected based on the payload's workspace.
10. **response_url:** response type is explicitly set to ephemeral; URL does not appear in logs.
11. **Expired URL:** worker does not retry indefinitely and never diverts private feedback to the channel.
12. **Rate limit:** HTTP 429 honors Retry-After yet skips if feedback has lost value.
13. **Double click:** repeated action does not create two assignments; feedback describes actual state.
14. **Sensitive data:** tokens, secrets, and unnecessary data do not appear in blocks.
15. **Ephemeral is non-durable:** system does not rely on it as an audit record or proof the user read it.

In unit tests, mock MethodsClient to verify chat.postEphemeral receives the right channel/user and content. For response URLs, mock the HTTP client and verify JSON has response_type = ephemeral. Integration tests should use a test workspace with two users in the same channel to confirm private feedback creates no extra public messages.

## 13. Pre-send feedback checklist

- Is this a private outcome for the actor or a change the whole team needs to know?
- Was the actor ID extracted from the verified interaction payload?
- Were request signature, timestamp, and workspace/install identity verified?
- Did the backend verify permissions and business state before reporting success?
- Did the endpoint acknowledge fast without waiting on long network calls?
- Was chat.postEphemeral or response_url chosen appropriately for the context?
- When using response URL, is response type explicitly set to ephemeral?
- Does the bot token belong to the right installation with access to the conversation?
- Does the user belong to the right conversation?
- Does the content avoid secrets and sensitive data?
- Do delivery errors use short retries, honor Retry-After, and never auto-fallback to public posts?
- Are there tests proving private feedback creates no channel messages?

Private feedback helps actors understand outcomes without turning channels into a log stream for every button click. Use chat.postEphemeral when the backend needs to proactively message a user in a conversation, or response_url with response_type: ephemeral for the current interaction. Verify actor and permissions before responding, acknowledge fast, send content matching the committed business outcome, and keep shared updates in channel messages/threads only when the whole team truly needs to follow along.
