# Language, Time Zone, and Permitted Data per Recipient

A Slack notification is only useful when recipients understand it correctly and are authorized to see the data inside. The same business event may require different wording depending on the language, time zone, and role of each recipient group. For example, an on-call team in Vietnam needs timestamps in local time while a team in the US needs their own time; operations engineers may need incident IDs and dashboard links, whereas a support channel should see only a masked ticket reference without customer details.

In a Java/Spring system, determine the **recipient context** before rendering any message. This context selects locale, time zone, audience policy, and the set of permitted display fields. The renderer uses those decisions to produce text or Block Kit; the Slack adapter simply delivers the payload to the routed destination. This keeps notifications consistent and prevents templates from making ad-hoc data access decisions.

## 1. Every Delivery Needs a Recipient Context

Do not pass only a raw business event to a renderer and let it guess language, time zone, or detail level. Create an object describing the recipient or recipient group:

| Component | Question to answer |
|---|---|
| Workspace | Which Slack workspace does this notification belong to? |
| Destination | Which approved channel, thread, or DM should receive it? |
| Audience | Is the recipient on-call, support, management, or engineering? |
| Locale | Which language should labels and copy use? |
| Time zone | Which time zone should timestamps use? |
| Allowed fields | Which data fields is this audience permitted to view? |
| Mention policy | Are user or group mentions permitted? |

For example, the same **PaymentFailed** event can produce two presentations:

- The operations channel receives severity, service, timestamp, event ID, and dashboard link.
- The support team receives a masked reference, handling status, and contact guidance—no card numbers, authentication data, or full payment details.

Context must come from application configuration and verified identities. Never accept arbitrary **locale**, **timeZone**, **channelId**, or sensitive field lists from public requests and pass them directly to Slack.

## 2. Selecting Language with a Clear Precedence Order

An operationally sound locale policy needs a clear precedence order:

1. User-selected language preference stored in the application.
2. Managed preference for the recipient group or audience.
3. Default locale of the workspace or destination.
4. Application default locale.

If no valid locale is resolved, fall back to a configured default such as **vi-VN**. Never rely on the JVM or host OS default locale because the same application can run on servers with differing defaults.

Do not guess language from names, email addresses, IP addresses, or geolocation. Slack's UI language is not necessarily the language recipients prefer for operational alerts. Use preferences explicitly chosen by users or administrators.

### Locale Is Not Time Zone

**Locale** governs language, number formatting, and currency conventions. It does not determine time zone. For instance, a user may read Vietnamese (**vi-VN**) while on call in Singapore (**Asia/Singapore**); an English speaker may work in Vietnam.

In Java:

- Use **Locale** for language and formatting conventions.
- Use **ZoneId** for time zones.
- Use **Currency** to identify the business currency code.

Never combine these three concepts into a single configuration string.

## 3. Using Slack Profiles as a Conditional Time Zone Source

Slack user objects can expose time zone fields such as **tz**, **tz_label**, and **tz_offset**. If the application needs time zone metadata from Slack profiles, it can read user info via Web API methods such as **users.info** or user listings, with appropriate scopes and permissions, typically **users:read**.

However, Slack profiles may be incomplete, stale, or out of sync with active on-call schedules. Never treat **tz_offset** as a permanent time zone: offsets shift seasonally in regions observing daylight saving time. Prefer IANA **tz** values such as **Asia/Ho_Chi_Minh**, **America/New_York**, or **Europe/London**, and validate values before use.

Selection rules:

- If the user configured a time zone preference in the app, use it.
- If no app preference exists and the Slack profile provides a valid **tz**, use it per published policy.
- If missing or invalid, fall back to the audience/workspace time zone.
- If still unavailable, fall back to **UTC**.

Do not call **users.info** on every single notification send. Sync allowed metadata on a schedule or cache it for an appropriate TTL, with refresh support when users update profiles. Request **users:read** only if features genuinely require reading user data; do not ask for broad scopes solely to format timestamps.

Manage locale and time zone independently. If Slack profiles do not provide reliable locales for your use case, keep language governed by internal preferences or workspace defaults.

## 4. Representing Time Zones with `ZoneId`

In Java, **ZoneId** relies on the time zone database and automatically handles offset rules per region. Use **ZoneId.of("Asia/Ho_Chi_Minh")** instead of **ZoneOffset.ofHours(7)** when referring to a geographic time zone.

Example:

~~~java
import java.time.Instant;
import java.time.ZoneId;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

public class NotificationTimeFormatter {
    public String format(Instant occurredAt, Locale locale, ZoneId zoneId) {
        DateTimeFormatter formatter = DateTimeFormatter
            .ofPattern("dd/MM/uuuu HH:mm:ss XXX '['VV']'", locale);

        return formatter.format(occurredAt.atZone(zoneId));
    }
}
~~~

Output might look like:

~~~text
13/12/2026 09:30:00 +07:00 [Asia/Ho_Chi_Minh]
~~~

Showing both offset and zone ID helps readers distinguish time zones sharing the same local wall clock. For alerts correlated against logs across systems, you can also show UTC in context or include the raw UTC timestamp.

Do not store business timestamps as pre-formatted strings. Keep **Instant** or timezone-aware types in data models, formatting at render time according to recipient context. Avoid **LocalDateTime** when source zone is unknown, as it cannot pinpoint a unique instant across distributed systems.

## 5. Handling Daylight Saving Time and Ambiguous Times

Some regions adjust clocks seasonally. With IANA **ZoneId**, Java applies DST rules when converting **Instant** to local time. With fixed offsets, applications display times off by one hour for part of the year.

Notes:

- Convert **Instant** to **ZonedDateTime** at render time.
- Never manually add or subtract hours from UTC.
- When users schedule reminders or local times, handle gaps (skipped hours) and overlaps (repeated hours) during DST transitions.
- In alert notifications, show the offset or zone name to avoid timestamp ambiguity.

If a channel includes responders across multiple regions, do not format timestamps using one random member's time zone. Choose a channel policy time zone, or display UTC alongside the primary on-call team's zone.

## 6. Formatting Numbers and Currencies by Locale

Monetary amounts must retain their original currency code in business data. Locale changes only decimal/grouping separators and symbol placement; it never performs currency conversion.

~~~java
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Currency;
import java.util.Locale;

public class NotificationMoneyFormatter {
    public String format(
            BigDecimal amount,
            Currency currency,
            Locale locale) {

        NumberFormat formatter = NumberFormat.getCurrencyInstance(locale);
        formatter.setCurrency(currency);
        return formatter.format(amount);
    }
}
~~~

Create a fresh **NumberFormat** per render or manage it thread-safely. **NumberFormat** is not thread-safe; never hold a shared instance inside a singleton Spring bean called concurrently by multiple workers.

If a message includes multiple currencies, display ISO codes like **USD**, **EUR**, or **VND** so recipients do not have to guess from symbols alone. Do not format every amount in the sender's locale if recipients reside in a different region.

Do not round monetary values arbitrarily just to shorten messages. Scale and rounding rules must follow financial domain rules; if dashboard numbers are abbreviated, label them clearly as approximate.

## 7. A Shared Channel Needs a Shared Policy

Messages posted to a channel are read by people with different locales and time zones. An Incoming Webhook or single **chat.postMessage** call produces one shared payload; it cannot dynamically localize text or timestamps per reader of the same channel message.

For shared channels:

- Choose locale per audience or channel configuration.
- Choose time zone per primary accountable team.
- Use consistent terminology and stable event codes.
- When teams span regions, consider showing UTC alongside the primary team's time.
- Never post personalized details into a shared channel if other readers lack permission to view them.

Do not pick the first member's preference in a list as the channel configuration. Channel membership shifts and does not represent the entire audience.

If individuals need tailored content, send DMs or separate destinations after verifying user IDs and receipt permissions. Before fanning out to many DMs, enforce recipient caps, rate limits, membership checks, and revocation handling.

## 8. Determining Permitted Data by Audience

Data visibility rights must be resolved before constructing messages. Start by classifying data:

| Data tier | Examples | Display rule |
|---|---|---|
| Internal public | Service name, environment, incident ID | Can appear in approved internal channels |
| Restricted internal | Transaction reference, processing status, detailed ops metrics | Show only to teams with relevant duties |
| Sensitive | Email, phone number, customer info, private support notes | Show minimum required only to authorized recipients |
| Secrets / credentials | Passwords, access tokens, webhook URLs, API keys, private keys | Never put into Slack messages |
| Restricted payment data | Full PAN, CVV, payment authentication data | Never put into notifications; use safe reference IDs |

A private channel does not automatically mean every member is authorized to view every field. Membership is one layer of access control; the application still needs policies scoped by audience, workspace, and data classification.

An operational notification typically only needs what happened, severity, impact scope, lookup ID, and next action. Do not dump full database rows or raw requests simply because Slack permits long messages.

## 9. Using Field Allowlists Instead of Blacklists

Blacklisting a few sensitive fields easily misses new attributes added to business events later. Explicitly choose the fields allowed for each audience.

Example:

| Field | On-call | Support | Management |
|---|---:|---:|---:|
| Service name | Yes | Yes | Yes |
| Severity | Yes | Yes | Yes |
| Event ID | Yes | Yes | Yes |
| Masked transaction reference | Yes | Yes if needed | Optional |
| Customer email | No by default | Only if authorized and needed | No by default |
| Aggregated amount | Yes | As needed | Yes |
| PAN / CVV / token | No | No | No |
| Dashboard link | Per access rights | Link to appropriate view | Link to appropriate report |

Allowlists should be modeled with typed enums or policy definitions, not free-form field name lists passed by callers. If a new field is added to an event, it must not automatically appear in Slack until policy explicitly permits it.

## 10. Projecting Business Data into Safe View Models

Never pass raw JPA entities, request objects, or full events directly to templates. Build a view model holding only permitted, sanitized fields.

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;

public record PaymentEvent(
    String eventId,
    String serviceName,
    BigDecimal amount,
    Currency currency,
    Instant occurredAt,
    String transactionReference,
    String reason
) {}

public enum DisplayField {
    EVENT_ID,
    SERVICE_NAME,
    AMOUNT,
    OCCURRED_AT,
    TRANSACTION_REFERENCE,
    REASON
}

public record RecipientPolicy(
    String audienceKey,
    java.util.Locale locale,
    java.time.ZoneId zoneId,
    java.util.Set<DisplayField> allowedFields
) {}
~~~

Example renderer projecting only allowlisted fields:

~~~java
import java.text.NumberFormat;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.List;

public class PaymentNotificationRenderer {
    public String render(PaymentEvent event, RecipientPolicy policy) {
        List<String> lines = new ArrayList<>();
        lines.add("Payment failed");

        if (policy.allowedFields().contains(DisplayField.SERVICE_NAME)) {
            lines.add("Service: " + event.serviceName());
        }
        if (policy.allowedFields().contains(DisplayField.EVENT_ID)) {
            lines.add("Event: " + event.eventId());
        }
        if (policy.allowedFields().contains(DisplayField.TRANSACTION_REFERENCE)) {
            lines.add("Transaction: " + maskReference(event.transactionReference()));
        }
        if (policy.allowedFields().contains(DisplayField.AMOUNT)) {
            NumberFormat money =
                NumberFormat.getCurrencyInstance(policy.locale());
            money.setCurrency(event.currency());
            lines.add("Amount: " + money.format(event.amount()));
        }
        if (policy.allowedFields().contains(DisplayField.OCCURRED_AT)) {
            DateTimeFormatter time = DateTimeFormatter
                .ofPattern("dd/MM/uuuu HH:mm:ss XXX '['VV']'", policy.locale());
            String formatted = time.format(
                event.occurredAt().atZone(policy.zoneId())
            );
            lines.add("Occurred at: " + formatted);
        }
        if (policy.allowedFields().contains(DisplayField.REASON)) {
            lines.add("Reason: " + safeReason(event.reason()));
        }

        return String.join("\n", lines);
    }

    private String maskReference(String reference) {
        if (reference == null || reference.length() <= 4) {
            return "Unavailable";
        }
        return "..." + reference.substring(reference.length() - 4);
    }

    private String safeReason(String reason) {
        return reason == null || reason.isBlank()
            ? "No additional details"
            : reason;
    }
}
~~~

This illustrates data projection; in production, labels such as **Payment failed**, **Service**, **Amount**, and **Occurred at** should be resolved from Spring **MessageSource** using **policy.locale()**. The view model carries no customer emails or credentials, making accidental exposure in the renderer impossible. Fetch sensitive fields at view-model assembly time only when the specific policy allows them with clear business justification.

Mappers must verify that **policy** comes from trusted configuration. Never allow external JSON callers to construct arbitrary **allowedFields** sets.

## 11. Using `MessageSource` to Localize Copy

In Spring Boot, **MessageSource** decouples labels from rendering logic. You can create resource bundles such as **messages_vi_VN.properties** and **messages_en_US.properties**.

Example contents:

~~~properties
# messages_vi_VN.properties
slack.payment.failed.title=Thanh toán thất bại
slack.payment.failed.service=Dịch vụ
slack.payment.failed.amount=Số tiền
slack.payment.failed.occurredAt=Thời điểm

# messages_en_US.properties
slack.payment.failed.title=Payment failed
slack.payment.failed.service=Service
slack.payment.failed.amount=Amount
slack.payment.failed.occurredAt=Occurred at
~~~

Resolve messages using the resolved locale:

~~~java
String title = messageSource.getMessage(
    "slack.payment.failed.title",
    null,
    recipientPolicy.locale()
);
~~~

If a translation is missing for a locale, configure and test an explicit fallback. Never mix Vietnamese labels and English labels randomly in the same message. Event IDs, service names, and technical identifiers usually stay unlocalized for consistent cross-team lookup.

## 12. Configuring Audience Policies in Spring Boot

Locales, time zones, and allowed fields can be managed via per-audience configuration:

~~~yaml
notifications:
  slack:
    default-locale: vi-VN
    default-zone: Asia/Ho_Chi_Minh
    audiences:
      oncall:
        locale: vi-VN
        zone: Asia/Ho_Chi_Minh
        allowed-fields:
          - EVENT_ID
          - SERVICE_NAME
          - AMOUNT
          - OCCURRED_AT
          - TRANSACTION_REFERENCE
          - REASON
      support:
        locale: vi-VN
        zone: Asia/Ho_Chi_Minh
        allowed-fields:
          - EVENT_ID
          - SERVICE_NAME
          - OCCURRED_AT
          - TRANSACTION_REFERENCE
          - REASON
      management:
        locale: en-US
        zone: America/New_York
        allowed-fields:
          - EVENT_ID
          - SERVICE_NAME
          - AMOUNT
          - OCCURRED_AT
~~~

These values are examples. Use **@ConfigurationProperties** to bind config into validated **Locale**, **ZoneId**, and enum sets. Reject arbitrary time zone strings if the system supports only an approved list of zones.

Separate audience policy from destination mapping:

- **Audience policy** governs language, time zone, and permitted data.
- **Destination mapping** governs permitted channels, threads, or DMs.
- **Credentials** define the app installation and workspace send permissions.

Do not let a single destination key automatically grant visibility into every field. The same channel may receive multiple notification types with differing detail levels.

## 13. Dedicated Context for DMs vs. Shared Context for Channels

For DMs, recipient preferences can apply once the user is authenticated and authorized to receive that notification type. Verify the user ID belongs to the workspace, the app has DM permissions, and the recipient mapping is valid.

For channels:

- Use the channel or operational group's audience policy.
- Verify the bot/app has channel access.
- Do not use one member's preference as a proxy for the whole channel.
- Do not post an individual's private data to a channel merely because that person is a member.

When fanning out an event to multiple people, build individual recipient contexts for each DM and re-render per person's locale, time zone, and allowed fields. Cap concurrency and honor Slack rate limits; never spawn unbounded requests when an event has many recipients.

Do not send a private message to a shared channel just to save API calls. Balance delivery cost against privacy and recipient expectations.

## 14. Restricting Mentions and Personalized Content

Mentions are disruptive and reveal who is tied to an event. Generate mentions only when:

- User ID is verified within the target workspace.
- That person is accountable or explicitly designated to receive the alert.
- Audience policy permits mentions.
- Event type and severity genuinely warrant direct notification.

Never build mention strings from user-submitted names or emails. Use verified Slack user IDs; avoid **@channel**, **@here**, or **@everyone** by default. When on-call responders just need awareness, rely on explicit destinations and group mention policies.

Personalized content must not leak other people's data into DMs. For instance, a DM to a support agent may include the ticket ID assigned to them, without including full customer lists or unrelated discussion history.

## 15. Protecting Data Across Text, Block Kit, and Links

Data policies must cover the entire payload, not just the **text** field:

- Fallback text must not contain sensitive fields stripped from blocks.
- Sections, context blocks, fields, button labels, URLs, and metadata must all pass through the same policy.
- Dynamic data inside **mrkdwn** requires escaping Slack special characters.
- Use **plain_text** for identifiers and unformatted content.
- Buttons/links must target only allowlisted hosts and access-controlled pages.
- Do not attach files or images containing data beyond the audience's clearance.

Hiding a field from Block Kit while leaving it in fallback text is still a leak. Build one filtered view model and render both text and blocks from that same model.

Dashboard links do not replace dashboard access control. Recipients can open links outside Slack; the target app must independently authenticate and authorize them.

## 16. Controlling Data Before Logging

Do not log entire business events or Slack payloads in production. Logs can capture personal details, transaction references, support notes, and internal URLs.

Safe to log:

- Event ID or correlation ID.
- Sanitized audience key and destination key.
- Resolved locale and time zone.
- Template name and version.
- List of permitted field keys, without logging values.
- Delivery outcome and classified error code.

Never log:

- Tokens, webhook URLs, passwords, or secrets.
- PAN/CVV or payment authentication data.
- Full emails or phone numbers unless strictly necessary for diagnostics.
- Raw requests or responses containing business payloads.
- URLs with query parameters carrying tokens or personal data.

When reproducing rendering bugs, use synthetic fixtures or masked data. Access to internal logs must also follow least privilege; internal logs are not automatically readable by every employee.

## 17. When Do Preference and Policy Changes Take Effect?

Locales and time zones can change per user; audience policies can change with roles or channel membership. Decide when changes apply:

- **Render-time policy:** workers read the latest preferences and policies when sending. Appropriate when current access rights matter more than creation-time snapshots.
- **Event-time snapshot:** persist locale, time zone, or audience version at event creation. Appropriate when reproducing exact intended copy at event time matters.
- **Hybrid:** snapshot business facts, yet verify current access permissions right before sending.

For data visibility rights, prefer checking current permissions before sending so removed members do not receive restricted data. If policies change, re-render from the business snapshot under the new policy if needed. Never use stale snapshots to bypass access revocation.

Record policy version and template version when investigating why a recipient saw specific content. Do not store sensitive preferences beyond what is needed.

## 18. Testing Locale, Time Zone, and Data Policy

Test mappers, resolvers, and renderers independently of live Slack:

1. Valid user preferences override workspace defaults.
2. Invalid locales fall back to configured defaults.
3. Differing JVM default locales do not alter rendered output.
4. Missing time zones use fallbacks; invalid zones are rejected or replaced per policy.
5. Same **Instant** formats accurately in two different time zones.
6. DST is handled by **ZoneId**, not fixed offsets.
7. Currencies format per locale without changing underlying numeric values or currency codes.
8. **NumberFormat** instances are not shared across threads.
9. Non-allowlisted fields never appear in text, blocks, links, or attachments.
10. Sensitive fields never leak into fallback text or logs.
11. Shared channels use shared policy rather than the first member's preferences.
12. DMs go only to verified, authorized recipients.
13. Mentions appear only when audience policy allows.
14. URLs target only allowlisted hosts.
15. Policy version updates take effect according to defined rules.

Time formatting test example:

~~~java
@Test
void formatsSameInstantInRecipientTimeZones() {
    Instant instant = Instant.parse("2026-12-13T02:30:00Z");
    var formatter = new NotificationTimeFormatter();

    String vietnam = formatter.format(
        instant, Locale.forLanguageTag("vi-VN"),
        ZoneId.of("Asia/Ho_Chi_Minh")
    );
    String newYork = formatter.format(
        instant, Locale.US,
        ZoneId.of("America/New_York")
    );

    assertNotEquals(vietnam, newYork);
    assertTrue(vietnam.contains("Asia/Ho_Chi_Minh"));
    assertTrue(newYork.contains("America/New_York"));
}
~~~

This is a unit test for the formatter. Add tests covering instants near DST transitions for supported zones. Live Slack integration tests should use only sandbox workspaces, test channels, and sanitized synthetic data.

## 19. Pre-Send Per-Recipient Checklist

- [ ] Locale resolved from trusted preferences or policies with clear fallback.
- [ ] Locale and time zone managed independently.
- [ ] Time zones use IANA **ZoneId** instead of fixed offsets whenever possible.
- [ ] Source timestamps remain **Instant** or timezone-aware types.
- [ ] Monetary values keep original currency and format by locale.
- [ ] Shared channels enforce shared locale/timezone policies.
- [ ] DMs use verified recipient contexts.
- [ ] Audience policy enforces a field allowlist before rendering.
- [ ] New event fields do not automatically surface in Slack.
- [ ] Fallback text, Block Kit, links, and attachments share the same filtered view model.
- [ ] Mentions use only verified user IDs permitted by policy.
- [ ] No secrets or restricted payment data are sent.
- [ ] Logs contain only needed metadata and no sensitive payloads.
- [ ] Tested locale fallbacks, time zones, DST, and access revocation.

Language, time zone, and permitted data are part of recipient policy. Resolve recipient context before rendering, apply **Locale** and **ZoneId** appropriately, project business events into allowlisted view models, and only then generate text or Block Kit. Every team then receives clear information scoped accurately to their authorization.

## References

- [Slack User object](https://docs.slack.dev/reference/objects/user-object/)
- [users.info](https://docs.slack.dev/reference/methods/users.info/)
- [Slack scopes](https://docs.slack.dev/reference/scopes/)
- [Java Locale](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Locale.html)
- [Java ZoneId](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/time/ZoneId.html)
- [Spring MessageSource](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html)
