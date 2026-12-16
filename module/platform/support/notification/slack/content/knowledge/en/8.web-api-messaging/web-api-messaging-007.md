# `unfurl_links`, `unfurl_media`, and Controlling Link Previews

When a Java/Spring application sends a message using the Slack Web API, a URL in the message content can be displayed by Slack with an expanded preview (link unfurl). Previews help readers recognize the destination page, title, or media content without opening the link. However, too many previews can make a channel long and hard to follow; some URLs also contain information that should not enter the preview-fetching process.

The two `chat.postMessage` parameters `unfurl_links` and `unfurl_media` let the application control two distinct preview groups. Choose values based on the notification's purpose while keeping URLs clickable so recipients can still open needed resources.

## 1. What is Link Unfurling?

When Slack receives a message containing a URL, it can generate a preview beneath the message text. Depending on the link type and accessibility, the preview may display a page name, description, image, or media player. For example, a message linking to an article might display a preview card; a link to a video or image might render a media embed.

The preview is separate from the URL itself in the message:

- The URL or Slack-formatted link is the clickable content users open to visit the target page.
- Unfurling is the supplementary content Slack generates from that link.
- Disabling unfurling only suppresses the preview; it does not remove the URL or prevent users from opening the page.

For operational alerts, messages usually only need the service name, severity, short description, and a link to a dashboard/runbook. If previews add no extra value, turn them off to keep alerts compact. For messages sharing an article or document where the title and thumbnail are helpful, enable the appropriate preview.

## 2. Distinguishing `unfurl_links` and `unfurl_media`

The two parameters control two different kinds of content in a `chat.postMessage` request:

| Parameter | Scope | Usage |
| --- | --- | --- |
| `unfurl_links` | Unfurling primarily text-based links, such as documentation pages or articles | Set `true` when you want Slack to generate previews for page links; set `false` to keep messages compact |
| `unfurl_media` | Unfurling multimedia content, such as links to media files | Set `false` to disable media previews; enable when media previews genuinely help readers |

Do not treat the two parameters as a single switch. For example, a notification might enable previews for a runbook page while disabling media previews to prevent large frames from cluttering the channel. Conversely, a message sharing a video might need media previews while other text links do not need previews.

When you want explicit control over behavior, pass explicit boolean values for both parameters. Do not rely on client defaults or assume workspace configurations are identical across all environments.

## 3. Choosing Configuration by Notification Purpose

Some common configurations:

| Purpose | `unfurl_links` | `unfurl_media` | Reason |
| --- | --- | --- | --- |
| Production alert with dashboard/runbook links | `false` | `false` | Keeps messages concise; recipients can still click the URLs |
| Sharing an article or doc needing title preview | `true` | `false` | Shows page-style previews while suppressing media embeds |
| Sharing a video or media to view inline in Slack | `false` | `true` | Allows media previews without unfurling other text links |
| Message with multiple URLs needing previews | `true` | `true` | Permits both preview types when appropriate |

These are content-driven choices, not rigid rules. Slack may still refrain from generating a preview if a URL is unsupported, unreachable, restricted by workspace settings, or lacks suitable metadata. Enabling the parameter permits unfurling; it does not guarantee every URL will produce a preview card.

For alert channels, start with previews disabled and enable them only for message types with clear value. This keeps on-call engineers focused on incidents instead of scrolling past large images or link cards.

## 4. Configuring with the Slack Java SDK

The example below sends an alert with a clickable URL without generating link or media previews:

```java
String text = "Alert: payment-api has a high error rate. "
    + "Runbook: <https://docs.example.com/runbooks/payment|Open runbook>";

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text(text)
    .unfurlLinks(false)
    .unfurlMedia(false)
);

if (!response.isOk()) {
    throw new SlackDeliveryException(response.getError());
}

notificationRepository.markSlackAccepted(
    eventId,
    response.getChannel(),
    response.getTs()
);
```

The builder methods `.unfurlLinks(Boolean)` and `.unfurlMedia(Boolean)` represent these Web API fields in the Slack Java SDK. Exact class or builder names depend on the SDK version; use the version declared in the project. `channelId` must be a channel the bot has permission to access.

To show previews for text links while disabling media, set:

```java
ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .text("New guide: https://engineering.example.com/slack-alerting")
    .unfurlLinks(true)
    .unfurlMedia(false)
);
```

Values are passed as booleans, not strings `"true"` or `"false"`. Whether Slack renders a preview still depends on the URL and Slack's display policies.

## 5. Using Alongside Block Kit and Link Formatting

Block Kit structures notification content into sections, context, fields, buttons, and interactive components. A message can place URLs in `text` or inside a block's `mrkdwn` content. Even so, do not rely on previews to convey essential information: the main block content must be clear even when Slack displays no unfurl.

Example of Slack link formatting in `mrkdwn`:

```text
<https://status.example.com/services/payment|View payment-api status>
```

This format displays a friendly label while preserving the target URL. With unfurling disabled, the link label remains clickable to open the page. With Block Kit, preview behavior can depend on block type and how Slack renders content; test in a real workspace if previews are an important part of the experience.

An alert layout template might place a description and link in a section while adding a button to open a dashboard:

```java
List<LayoutBlock> blocks = List.of(
    SectionBlock.builder()
        .text(MarkdownTextObject.builder()
            .text("*:warning: payment-api has a high error rate*\n"
                + "Environment: `prod`\n"
                + "Runbook: <https://docs.example.com/runbooks/payment|Open runbook>")
            .build())
        .build(),
    ActionsBlock.builder()
        .elements(List.of(
            ButtonElement.builder()
                .text(PlainTextObject.builder().text("Open dashboard").build())
                .url("https://monitoring.example.com/d/payment-api")
                .actionId("open_payment_dashboard")
                .build()
        ))
        .build()
);

ChatPostMessageResponse response = methods.chatPostMessage(request -> request
    .channel(channelId)
    .blocks(blocks)
    .text("payment-api alert in production")
    .unfurlLinks(false)
    .unfurlMedia(false)
);
```

In this example, `text` serves as fallback content and supports notifications/display in contexts that do not render full blocks. A button with a URL is an independent page-opening action; it does not rely on link unfurling. Verify builder names and block types against the Slack SDK version in use.

## 6. Controlling Previews per Event Type

Do not hard-code a single fixed unfurl choice across every send flow. Move the policy into application configuration by message type:

```yaml
slack:
  messaging:
    unfurl:
      operational-alerts:
        links: false
        media: false
      release-announcements:
        links: true
        media: false
      media-sharing:
        links: false
        media: true
```

The service constructs requests based on the determined notification type:

```java
record UnfurlPolicy(boolean links, boolean media) {}

ChatPostMessageResponse sendMessage(
    String channelId,
    String text,
    UnfurlPolicy policy
) throws SlackApiException, IOException {
    return methods.chatPostMessage(request -> request
        .channel(channelId)
        .text(text)
        .unfurlLinks(policy.links())
        .unfurlMedia(policy.media())
    );
}
```

In Spring, bind this configuration using `@ConfigurationProperties` and inject the policy into the sending service. Restrict options using enums or reviewed configuration rather than letting arbitrary event data enable previews. If changing policy at runtime, log the configuration version so you can explain why a given message did or did not generate a preview.

## 7. Security and Privacy Considerations

Unfurling can cause Slack or link-processing infrastructure to fetch the URL to retrieve metadata. Therefore, consider what data is present in the URL and how accessible the target page is:

- Do not place access tokens, API keys, passwords, verification codes, or personal data in query strings of URLs sent to Slack.
- Avoid generating URLs with one-time tokens or signatures if preview fetching could consume the URL before a user clicks it.
- For internal dashboards, use URLs requiring login and enforce authorization on the target system; do not treat seeing a link in Slack as proof a user is authorized to view the data.
- For sensitive content, disable both `unfurl_links` and `unfurl_media`, and send only vetted, safe links.
- Do not put sensitive data into page metadata titles or descriptions because those may appear in previews.

Disabling unfurling does not replace target-page access controls. Users can still click the URL; therefore, endpoints must enforce their own authentication and authorization. Likewise, never rely on secret URLs as the sole protection for documents.

## 8. Factors That Can Affect Preview Display

Even when unfurl parameters are enabled, Slack may not show previews in several situations:

- The target page is unreachable from metadata-fetching infrastructure or requires authentication the preview system lacks.
- The page lacks appropriate metadata, or the content type is not supported by Slack for unfurling.
- Workspace or user preferences restrict link preview display.
- Content is sent inside a block type or attachment with distinct rendering behavior.
- The URL redirects, expires, or returns an error when Slack fetches metadata.

Consequently, the main message text must explain the event and the purpose of the link on its own. Previews are strictly visual supplements; never rely on them as business data sources or confirmation that a notification was read.

## 9. Testing `unfurl_links` and `unfurl_media`

Test both requests and visual rendering in a sandbox workspace. Your test suite should cover:

| Scenario | Configuration | What to verify |
| --- | --- | --- |
| Alert with runbook link | `false`, `false` | URL remains visible and clickable; no preview requested |
| Article with page metadata | `true`, `false` | Slack can generate text preview if URL supports it |
| Media link | `false`, `true` | Media preview permitted when Slack supports the content |
| Message without URLs | Any | No preview generated |
| Multiple URLs in one message | Boolean combinations | Previews do not obscure main content or create clutter |
| Login-protected URL | `true`, `true` | Do not assume Slack can access it; verify no sensitive metadata leaks |
| Block Kit content with links | Boolean combinations | Verify rendering in the Slack clients in use |
| Message in a thread | Boolean combinations | Message previews do not alter thread routing or send status |

In unit tests, verify the request builder receives the exact two booleans from policy. In integration tests, post representative URLs to a test channel and observe results on Slack desktop/mobile. Do not test with URLs containing real credentials or sensitive production data.

## 10. Application Principles

- Understand that `unfurl_links` controls previews for text-based links and `unfurl_media` controls media previews.
- Pass explicit booleans in `chat.postMessage` to keep display policy consistent.
- For operational alerts, generally disable both to keep channels compact; enable previews only when they help readers understand content.
- Keep URLs or Slack-formatted links in messages so recipients can still open pages when previews are off.
- Use Block Kit to present essential information; do not depend on previews to explain alerts.
- Keep secrets out of URLs and always protect target pages with authentication and authorization.
- Test each parameter combination with your application's actual URLs and block types.

By independently controlling `unfurl_links` and `unfurl_media`, a Java/Spring application can balance rich link previews with clean channels. Recipients retain direct links to dashboards and runbooks while notifications remain free of unnecessary visual clutter.
