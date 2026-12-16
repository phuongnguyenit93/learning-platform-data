# Building Readable Block Kit Notifications with Appropriate Fallback Text

In this hands-on exercise, you will build an incident notification for Slack using the Java Slack SDK and Block Kit. Channel readers need to see the title, severity, service, status, and remediation guidance in a clear order. At the same time, the message needs top-level fallback text containing the core facts so notification previews and assistive technologies still convey the essential information.

This exercise belongs to the `SUPPORT_NOTIFICATION_SLACK` module: building a Slack notification system for Java/Spring applications using Incoming Webhooks, Web API, Slack SDK, and Block Kit; routing to channels or threads, protecting tokens, handling rate limits, retries, delivery failures, and testing. The hands-on scope here focuses on designing content and sending a Block Kit message via the Web API. You will test both the visual blocks and the fallback text, then verify the Slack response.

## 1. Expected Outcomes

Upon completion, you will be able to:

- Choose an appropriate Block Kit structure for an operational alert.
- Order information so on-call responders can grasp the issue quickly.
- Use `header`, `section`, `fields`, `divider`, and `context` for their intended purposes.
- Write concise yet informative top-level `text` as a fallback.
- Distinguish content rendered in blocks from fallback content.
- Use the Java Slack SDK to call `chat.postMessage`.
- Check `ok`, `channel`, and `ts` in the response.
- Test message content without sending real messages to Slack.
- Avoid putting tokens, sensitive data, or untrusted content into messages.

## 2. Practice Scenario

A Spring application detects that the checkout service is returning elevated HTTP 5xx errors after a deployment. The system needs to send an alert to an operations channel so on-call engineers can identify the incident and open the runbook.

Input data for the exercise:

| Field | Sample value |
|---|---|
| Incident | INC-4821 |
| Title | Checkout API returning 5xx errors |
| Service | checkout-api |
| Environment | PRODUCTION |
| Severity | SEV-2 |
| Status | Investigating |
| Summary | 5xx error rate increased after the latest deployment; some payment requests are failing. |
| Time | 13/12/2026 19:20 ICT |
| Source | deployment-monitor |
| Runbook | https://runbooks.example.test/incidents/INC-4821 |

The values above are illustrative data. In a real application, the incident ID, status, and timestamp come from a domain event or incident service. The runbook URL must come from trusted configuration.

Recipients need to answer five questions at a glance when viewing the message:

1. What incident is occurring?
2. Which service and environment are affected?
3. What are the severity and current status?
4. When did the incident start or get detected?
5. Where can the response guide be opened?

## 3. Designing the Layout Before Writing Code

Block Kit lets you compose multiple blocks. For this alert, use the layout in this order:

1. Header identifying this as a production alert.
2. Section displaying the incident ID and title.
3. Section displaying the summary.
4. Section with fields presenting service, environment, severity, status, and timestamp.
5. Divider separating main content from metadata.
6. Context displaying the detection source and runbook link.

Layout diagram:

~~~text
┌──────────────────────────────────────────┐
│ PRODUCTION ALERT                         │  header
├──────────────────────────────────────────┤
│ INC-4821 — Checkout API returning 5xx    │  section
│ 5xx error rate increased after deploy... │  section
├──────────────────────┬───────────────────┤
│ Service              │ Environment       │
│ checkout-api         │ PRODUCTION        │
│ Severity             │ Status            │  fields
│ SEV-2                │ Investigating     │
│ Time                                     │
│ 13/12/2026 19:20 ICT                     │
├──────────────────────────────────────────┤
│ Source: deployment-monitor               │  divider + context
│ Runbook: Open runbook                    │
└──────────────────────────────────────────┘
~~~

Do not cram all data into one long Markdown paragraph. Headers identify the notification type; sections focus on content; fields make attributes easy to compare; context holds supporting metadata.

Block Kit has limits on item counts and content length. A single message has a maximum of 50 blocks. Section text is limited to 3,000 characters; each section has at most 10 fields, and each field has its own limits. Keep alerts brief and push lengthy instructions into the runbook.

## 4. Understanding the Role of Top-Level Fallback Text

When sending a message with Block Kit, the request can still include a top-level `text` field. In this exercise, `text` is the fallback describing the core alert content.

The fallback should:

- Be self-explanatory when viewed only in a notification preview.
- State the environment and severity.
- Include the incident ID and affected service.
- Briefly summarize the issue and status.
- Include the timestamp and runbook path when appropriate.
- Not merely say "New alert" or "See blocks below".

Fallback example:

~~~text
[PRODUCTION][SEV-2] INC-4821 — Checkout API returning 5xx errors.
Service: checkout-api. Status: Investigating.
5xx error rate increased after the latest deployment; some payment requests are failing.
Time: 13/12/2026 19:20 ICT.
Runbook: https://runbooks.example.test/incidents/INC-4821
~~~

The fallback does not need to mirror the entire visual layout. It must preserve key facts so recipients understand the alert regardless of how blocks are rendered.

**Accessibility note:** when a message includes top-level `text`, screen readers in Slack use that field by default instead of reading individual blocks inside. Therefore, if you provide fallback text, make sure it contains all essential information. If you want screen readers to read the block structure directly, Slack recommends considering omitting top-level `text`, in which case you should carefully test how Slack generates alternative text. This exercise chooses an explicit fallback and places key facts inside it.

Do not treat fallback text as a read receipt or proof that users read the message. It is simply substitute content for a structured message.

## 5. Preparing the Java/Spring Project

Ensure the project has the Slack Java SDK dependency (artifact `com.slack.api:slack-api-client`) and test dependencies such as JUnit 5 and AssertJ. Use the version centrally managed by the project; do not pick a separate ad-hoc version just for this exercise.

Create these components:

~~~text
notification/
  IncidentNotice.java
  SlackIncidentMessageFactory.java
  SlackIncidentNotifier.java

src/test/java/
  SlackIncidentMessageFactoryTest.java
~~~

Class responsibilities:

| Component | Responsibility |
|---|---|
| `IncidentNotice` | Business data of the alert |
| `SlackIncidentMessageFactory` | Builds blocks and fallback text |
| `SlackIncidentNotifier` | Sends requests via the Slack Web API and checks responses |
| `SlackIncidentMessageFactoryTest` | Verifies content, block ordering, and fallback text |

The message factory needs neither a Bot Token nor a Slack connection. Separating the factory makes content testing fast and avoids side effects.

## 6. Creating the Incident Model

Create a record holding the required data:

~~~java
import java.net.URI;

public record IncidentNotice(
        String incidentId,
        String title,
        String summary,
        String serviceName,
        String environment,
        String severity,
        String status,
        String occurredAt,
        String source,
        URI runbookUrl) {
}
~~~

Initialize sample data:

~~~java
import java.net.URI;

IncidentNotice notice = new IncidentNotice(
        "INC-4821",
        "Checkout API returning 5xx errors",
        "5xx error rate increased after the latest deployment; "
                + "some payment requests are failing.",
        "checkout-api",
        "PRODUCTION",
        "SEV-2",
        "Investigating",
        "13/12/2026 19:20 ICT",
        "deployment-monitor",
        URI.create(
                "https://runbooks.example.test/incidents/INC-4821")
);
~~~

In production, controllers should not accept this entire object from a request and forward it directly to Slack. Populate the data from verified domain events and repositories. Fields such as severity, environment, destination, and runbook URL should be determined by server-side policy.

If the summary can contain user-supplied input, enforce length limits and strip secrets before putting it into a notification. Never send access tokens, personal emails, payment data, or sensitive request payloads to an operations channel.

## 7. Building Block Kit with the Java Slack SDK

The Java Slack SDK provides builders for Block Kit models. Use static imports for readability:

~~~java
import com.slack.api.model.block.LayoutBlock;

import java.util.List;

import static com.slack.api.model.block.Blocks.*;
import static com.slack.api.model.block.composition.BlockCompositions.markdownText;
import static com.slack.api.model.block.composition.BlockCompositions.plainText;
~~~

Create the factory:

~~~java
import com.slack.api.model.block.LayoutBlock;

import java.util.List;

import static com.slack.api.model.block.Blocks.*;
import static com.slack.api.model.block.composition.BlockCompositions.markdownText;
import static com.slack.api.model.block.composition.BlockCompositions.plainText;

public class SlackIncidentMessageFactory {

    public List<LayoutBlock> blocks(IncidentNotice notice) {
        String runbookUrl = requireHttpsUrl(notice.runbookUrl());

        return asBlocks(
                header(h -> h.text(
                        plainText("Production alert"))),

                section(s -> s.text(
                        plainText(
                                notice.incidentId()
                                        + " — "
                                        + notice.title()))),

                section(s -> s.text(
                        plainText(notice.summary()))),

                section(s -> s.fields(List.of(
                        plainText("Service\n" + notice.serviceName()),
                        plainText("Environment\n" + notice.environment()),
                        plainText("Severity\n" + notice.severity()),
                        plainText("Status\n" + notice.status()),
                        plainText("Time\n" + notice.occurredAt())
                ))),

                divider(),

                context(c -> c.elements(List.of(
                        plainText("Source: " + notice.source()),
                        markdownText(
                                "Runbook: <"
                                        + runbookUrl
                                        + "|Open runbook>")
                )))
        );
    }

    private String requireHttpsUrl(java.net.URI uri) {
        if (uri == null
                || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null) {
            throw new IllegalArgumentException(
                    "Runbook URL must be an absolute HTTPS URL");
        }
        return uri.toASCIIString();
    }
}
~~~

The factory produces six blocks in the designed order. Dynamic content such as incident title, summary, service name, and status uses `plainText`. This prevents characters supplied by external sources from accidentally being interpreted as Slack Markdown or mention syntax.

The runbook link uses `markdownText` because it needs a labeled hyperlink. The URL must come from trusted configuration or internal data; checking for HTTPS is a baseline requirement, while a production system should restrict hosts against a runbook allowlist.

### Why Use Each Block?

| Block | Role in the notification |
|---|---|
| `header` | Quickly identifies the alert category |
| `section` | Presents the incident and summary |
| `fields` | Places attributes side by side for quick scanning |
| `divider` | Separates main content from metadata |
| `context` | Displays source and supporting links |

Do not put all content inside `header`. Headers should be short and categorical. Do not place severity or incident ID in `context`, because those are primary facts that need higher visibility.

## 8. Building Dedicated Fallback Text

Do not build fallback text by serializing all blocks into a JSON string. Fallback text is an intentional summary.

Add the `java.util.Locale` import at the top of `SlackIncidentMessageFactory.java`, then insert the two methods below inside the class:

~~~java
public String fallbackText(IncidentNotice notice) {
    String summary = compact(notice.summary(), 220);

    return String.format(
            Locale.ROOT,
            "[%s][%s] %s — %s. "
                    + "Service: %s. Status: %s. "
                    + "%s Time: %s. Runbook: %s",
            notice.environment(),
            notice.severity(),
            notice.incidentId(),
            notice.title(),
            notice.serviceName(),
            notice.status(),
            summary,
            notice.occurredAt(),
            requireHttpsUrl(notice.runbookUrl())
    );
}

private String compact(String value, int maxLength) {
    if (value == null || value.isBlank()) {
        return "No summary provided.";
    }

    String normalized = value.replaceAll("\\s+", " ").trim();
    if (normalized.length() <= maxLength) {
        return normalized;
    }

    return normalized.substring(0, maxLength - 3) + "...";
}
~~~

Place both `fallbackText` and `compact` inside the same `SlackIncidentMessageFactory` class. The `requireHttpsUrl` method was already defined in the previous section.

The fallback caps the summary length so notifications do not turn into long log dumps. Verify the actual text length against internal guidelines; when content exceeds limits, store full details in the incident system and send only the summary.

When using top-level `text`, ensure it contains no information that channel recipients are not permitted to see. The fallback is also sent to Slack and may appear in notification previews.

## 9. Sending the Message with chat.postMessage

After constructing blocks and fallback text, create the request using the Slack SDK:

~~~java
import com.slack.api.Slack;
import com.slack.api.methods.MethodsClient;
import com.slack.api.methods.SlackApiException;
import com.slack.api.methods.request.chat.ChatPostMessageRequest;
import com.slack.api.methods.response.chat.ChatPostMessageResponse;

import java.io.IOException;

public class SlackIncidentNotifier {

    private final MethodsClient methods;
    private final SlackIncidentMessageFactory messageFactory;

    public SlackIncidentNotifier(
            String botToken,
            SlackIncidentMessageFactory messageFactory) {
        this.methods = Slack.getInstance().methods(botToken);
        this.messageFactory = messageFactory;
    }

    public ChatPostMessageResponse send(
            String channelId,
            IncidentNotice notice)
            throws IOException, SlackApiException {

        ChatPostMessageRequest request =
                ChatPostMessageRequest.builder()
                        .channel(channelId)
                        .text(messageFactory.fallbackText(notice))
                        .mrkdwn(false)
                        .blocks(messageFactory.blocks(notice))
                        .build();

        ChatPostMessageResponse response =
                methods.chatPostMessage(request);

        if (!response.isOk()) {
            throw new IllegalStateException(
                    "Slack rejected message: " + response.getError());
        }

        return response;
    }
}
~~~

`text` holds the fallback. `mrkdwn(false)` keeps the fallback as plain text; the runbook link inside blocks still uses `markdownText` independently. `blocks` holds the rich layout.

The token is injected from a secret store or protected runtime configuration. Never hardcode tokens in constructor calls, test fixtures, source code, or logs. In a Spring application, register the notifier via dependency injection and build the Slack client for the resolved installation.

`channelId` must be resolved from a server-side logical destination such as `INCIDENT_ALERTS`, then mapped to the channel ID configured for the corresponding workspace. Never take an arbitrary channel ID from a user request to send with a Bot Token.

If Slack returns `ok=false`, the response may still arrive with HTTP 200. Always check `response.isOk()` and handle `response.getError()`. Transport errors such as `IOException` must be propagated to the delivery/retry layer; do not log tokens or full requests containing sensitive information.

## 10. Checking the Response and Saving the Message Reference

When `chat.postMessage` succeeds, the response typically contains:

- `ok=true`: Slack accepted the message post operation.
- `channel`: the channel ID returned by Slack.
- `ts`: the timestamp identifying the message.

Save `channel` and `ts` if the system needs to send follow-ups to the thread, reconcile interactions, or update the message. Never synthesize `ts` from the application's clock.

Example:

~~~java
ChatPostMessageResponse response = notifier.send(channelId, notice);

String acceptedChannelId = response.getChannel();
String messageTs = response.getTs();

deliveryRepository.markAccepted(
        deliveryId,
        acceptedChannelId,
        messageTs);
~~~

`ACCEPTED_BY_SLACK` only means Slack accepted the post operation. It does not prove every member of the channel saw or read the message.

With Incoming Webhooks, a success response does not provide the same message reference as the Web API. This exercise uses the Web API so that channel and timestamp can be saved.

## 11. Testing Fallback Text and Block Structure

The message factory is pure code and needs no Slack client. Write unit tests to guarantee the fallback contains the core facts and the blocks match the expected count and order.

JUnit 5 and AssertJ example:

~~~java
import com.slack.api.model.block.LayoutBlock;
import org.junit.jupiter.api.Test;

import java.net.URI;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

class SlackIncidentMessageFactoryTest {

    private final SlackIncidentMessageFactory factory =
            new SlackIncidentMessageFactory();

    private final IncidentNotice notice =
            new IncidentNotice(
                    "INC-4821",
                    "Checkout API returning 5xx errors",
                    "5xx error rate increased after the latest deployment; "
                            + "some payment requests are failing.",
                    "checkout-api",
                    "PRODUCTION",
                    "SEV-2",
                    "Investigating",
                    "13/12/2026 19:20 ICT",
                    "deployment-monitor",
                    URI.create(
                            "https://runbooks.example.test/incidents/INC-4821")
            );

    @Test
    void fallbackContainsEssentialIncidentFacts() {
        String fallback = factory.fallbackText(notice);

        assertThat(fallback)
                .contains("PRODUCTION")
                .contains("SEV-2")
                .contains("INC-4821")
                .contains("checkout-api")
                .contains("Investigating")
                .contains("5xx error rate")
                .contains("13/12/2026 19:20 ICT")
                .contains("https://runbooks.example.test/incidents/INC-4821");
    }

    @Test
    void blocksHaveExpectedCount() {
        List<LayoutBlock> blocks = factory.blocks(notice);

        assertThat(blocks)
                .extracting(LayoutBlock::getType)
                .containsExactly(
                        "header",
                        "section",
                        "section",
                        "section",
                        "divider",
                        "context");
        assertThat(blocks).hasSizeLessThanOrEqualTo(50);
    }

    @Test
    void rejectsNonHttpsRunbookUrl() {
        IncidentNotice invalidNotice = new IncidentNotice(
                notice.incidentId(),
                notice.title(),
                notice.summary(),
                notice.serviceName(),
                notice.environment(),
                notice.severity(),
                notice.status(),
                notice.occurredAt(),
                notice.source(),
                URI.create("http://example.test/runbook")
        );

        assertThatThrownBy(() -> factory.blocks(invalidNotice))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

If you want to verify the exact types and order of every block, serialize the blocks using a JSON serializer configured compatibly with the Slack SDK and assert the `type` fields in order. Do not rely on pretty-printed JSON strings or property order; assert on the data structure.

Add tests for these cases:

- Empty or whitespace-only summary.
- Summary exceeding the `compact` length limit.
- Runbook URL missing a host or not using HTTPS.
- Content containing `&`, `<`, `>`, or Slack mention-like strings.
- Missing incident ID or severity.
- Fallback not exceeding the application's configured content limit.

In production, validate input data before building the message so configuration errors are caught before calling Slack.

## 12. Verifying the Message in a Slack Sandbox

After unit tests pass, run a targeted integration test against a sandbox workspace and channel.

Preparation:

- Sandbox Slack app installed into the test workspace.
- Sandbox Bot Token with the `chat:write` scope.
- Bot invited to the sandbox channel.
- Channel ID loaded from sandbox configuration.
- Token provided via a secret store or protected job environment variable.
- Test content labeled `[TEST]` so on-call staff recognize it.

Send and verify:

1. Call the notifier with a dummy `IncidentNotice`.
2. Verify `response.isOk()` is true.
3. Record `channel` and `ts` from the response.
4. Open the sandbox channel and inspect the rendered message.
5. Cross-check the title, summary, fields, and runbook link.
6. Check the notification preview to verify the fallback is sufficiently informative.
7. If you have a screen reader or accessibility tool, verify the read-out fallback text includes all core facts.

Never run this integration test against a production Bot Token or production channel. If no sandbox credentials are available, stop at unit tests and HTTP mocks; the exercise can still be evaluated on content generation and request construction.

## 13. Common Errors and How to Handle Them

| Symptom | Possible cause | How to check |
|---|---|---|
| Slack returns `ok=false` with `channel_not_found` | Wrong channel ID or bot lacks channel access | Check workspace, channel ID, and bot membership |
| Slack returns `missing_scope` | App lacks the required OAuth scope | Check granted scopes and reauthorization workflow |
| Message shows only fallback, no blocks | Request did not send validly formatted blocks or payload was altered | Inspect JSON request in the HTTP mock |
| Preview shows only a generic line | Fallback is too short or only says "New alert" | Add incident, severity, service, and status |
| Content formatted unexpectedly | Dynamic data was placed in `mrkdwn` | Use `plainText` for dynamic content |
| Runbook link does not open | Invalid URL or not HTTPS | Check URI and host allowlist |
| Duplicate message after timeout | Request may have reached Slack while client missed the response | Record unknown status and reconcile before resending |
| Test posted to wrong channel | Destination came from request or unisolated config | Resolve logical route and check allowlist before network call |

Do not retry `missing_scope`, `channel_not_found`, or configuration errors as if they were network failures. Retries must follow error classification and a dedicated delivery policy.

## 14. Exercise Completion Criteria

The exercise is considered complete when:

- [ ] The `IncidentNotice` model holds all scenario data.
- [ ] The factory produces the six blocks in the exact order.
- [ ] Dynamic content is placed inside `plainText`.
- [ ] The runbook link uses a trusted HTTPS URL.
- [ ] The fallback states environment, severity, incident ID, service, status, summary, and timestamp.
- [ ] The fallback is understandable without looking at the blocks.
- [ ] The request uses `chat.postMessage`, `text`, and `blocks`.
- [ ] The code checks `response.isOk()`.
- [ ] On success, `channel` and `ts` from the Slack response are saved.
- [ ] Unit tests require no Slack token.
- [ ] Unit tests verify fallback text and block structure.
- [ ] Integration tests run only against a sandbox Slack app/workspace/channel.
- [ ] No tokens or sensitive payloads appear in logs.

## 15. Extensions

After finishing the basic version, pick one or two extensions:

**A. Add an Open Incident button**

Add a URL button pointing to the incident detail page in the internal system. A URL button requires no callback handler. The URL must come from trusted configuration and use HTTPS.

**B. Send follow-ups in a thread**

After saving `channel` and `ts` from the `chat.postMessage` response, send progress updates in subsequent requests with `thread_ts` set to the parent message's timestamp. Keep the follow-up's fallback self-contained so recipients understand it independently.

**C. Add an acknowledgement button**

Create an "Acknowledge" button. When interactivity is enabled, the callback must verify the Slack signature, resolve the installation and actor, check business permissions, and deduplicate the interaction before storing the acknowledgement. Do not treat the presence of a button on a message as proof that someone acknowledged it.

**D. Add a webhook variant**

Generate the same block payload for an Incoming Webhook. Compare the response contract: webhooks do not return `channel` and `ts` like the Web API. Do not assume a webhook response can be used to store message references.

**E. Add content quality checks**

Create validation rules ensuring the fallback always contains incident ID, severity, and environment; the summary does not exceed configured length limits; and the message contains no tokens, emails, or sensitive data. Run these checks before sending to Slack.

## References

- [Block Kit building blocks](https://docs.slack.dev/reference/block-kit/blocks/)
- [Block Kit composition objects](https://docs.slack.dev/reference/block-kit/composition-objects/)
- [chat.postMessage](https://docs.slack.dev/reference/methods/chat.postMessage/)
- [Message formatting](https://docs.slack.dev/messaging/formatting-message-text/)
- [Accessibility in Slack messages](https://docs.slack.dev/messaging/formatting-message-text/#accessibility)
- [Java Slack SDK](https://docs.slack.dev/tools/java-slack-sdk/)
