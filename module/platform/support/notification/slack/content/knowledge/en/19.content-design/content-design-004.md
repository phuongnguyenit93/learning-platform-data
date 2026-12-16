# Linking to Authoritative Data Sources or Business Pages

## Notifications Should Direct Recipients to Authoritative Data

Slack notifications help recipients know what just happened and decide whether action is needed. Slack should not become the official system of record for tickets, incidents, orders, or deployment states. The authoritative data source remains in the business system responsible for managing that object.

In a Java/Spring support notification system, each message should contain enough summary for recipients to understand the event plus a stable link to the corresponding business page. When recipients open the link, the source application displays current status, history, and permitted actions according to their access rights.

For example, a ticket alert can display the ticket ID, priority, status, and assignee. The link “Open ticket SUP-4821” takes recipients to the ticket page in the support platform. If status changes after the Slack message is sent, the source page shows the latest state; the Slack message is merely a point-in-time summary when the event fired.

```mermaid
flowchart TD
    A[Business system emits event] --> B[Notification service builds summary]
    B --> C[Build link from object ID and trusted base URL]
    C --> D[Send Slack message or Block Kit]
    D --> E[Recipient opens link]
    E --> F[Source application authenticates user]
    F --> G[Check permissions on object]
    G --> H[Display authoritative data]
```

This design brings three benefits: it reduces duplicate data in Slack, lets recipients see the freshest state, and keeps data mutations inside the system enforcing business rules.

## Identifying Authoritative Data Sources

A business entity can appear across multiple systems: tickets sync to dashboards, incidents go to Slack, reports live in a data warehouse, and summaries go via email. Not every system is authoritative for every field.

Before generating links, engineering teams need to identify which system owns each object type and operation. Example:

| Object or data | Authoritative source to link to | Role of Slack |
|---|---|---|
| Support ticket | Ticket page in support platform | Display ID, priority, status at alert time, and link to open ticket |
| Operational incident | Incident page in incident management system | Summarize impact, severity, and link to timeline/owner |
| Deployment status | Release or deployment page in CI/CD | State environment, version, and result; link to specific deployment |
| Service health | Official status page or operations dashboard | Show signal needing attention; link to charts and incident history |
| Customer record | Approved CRM or customer management system | Show only required reference ID; link to permission-checked record |

Do not link to an export, dashboard screenshot, or generic search page when a stable object detail page exists. An authoritative page must answer: which object is being viewed, what is its current state, which tenant owns the data, and which actions the user is permitted to perform.

### Distinguishing Event Snapshots from Current State

Notifications are typically built from an event at `occurred_at`. When a recipient opens the link minutes or hours later, the object's state may have changed.

Therefore, distinguish:

- **Snapshot in notification:** data captured at event time, explaining why the alert was triggered.
- **Current data on source page:** latest state after subsequent updates.
- **History or event detail:** immutable record showing what happened at a point in time, needed for auditing or investigation.

For example, Slack notifies “Ticket SUP-4821 escalated to P1”. When the recipient opens the ticket, it may already have been downgraded to P2 after triage. The source page should show the current state and, if needed, a change log recording the earlier escalation. Do not rewrite the old message to pretend the P1 event never occurred.

If business workflows require auditability, links can point to an event detail page or a versioned history record with its own ID. Do not use a generic URL showing only the latest state when recipients need evidence of state at alert time.

## Designing Stable URLs for Business Objects

An authoritative link should be constructed from the application's trusted base URL and a validated object ID. Examples:

```text
https://support.example.com/tickets/SUP-4821
https://ops.example.com/incidents/INC-2048
https://deploy.example.com/projects/payments/deployments/dep-93a1
```

URLs should have the following characteristics:

- **Canonical:** each object has one official address, avoiding multiple differing links for the same ticket.
- **Stable:** independent of ephemeral hostnames, pods, internal IPs, or session-scoped URLs.
- **Semantic:** path conveys the object type and a recognizable identifier.
- **Protected:** the destination page authenticates users and authorizes object access on every visit.
- **Credential-free:** never embed access tokens, session IDs, API keys, or signed URLs in path/query.
- **Environment-isolated:** staging links must never be built from production base URLs and vice versa.

Prefer URLs to human-usable business UI pages. Do not send recipients to internal API endpoints like `/api/v1/tickets/SUP-4821` if their goal is viewing or handling the ticket. An API endpoint may return JSON, require separate credentials, or change by version; it is not an authoritative user experience.

### Use IDs Rather Than Names or User-Provided Input

Ticket titles, incident headings, or customer names may contain spaces, `/` characters, special characters, or untrusted content. Never concatenate those values directly into URLs.

Use format-validated IDs. If the system needs a slug for readability, the slug should only be secondary; the backend must still look up and authorize by canonical ID. Never treat a slug as proof of access permission.

### Avoid Ephemeral URLs and Uncontrolled Redirects

Never use URLs from user requests or event payloads as direct link targets. If data can supply an arbitrary hostname, an attacker could turn notifications into phishing links or open redirects.

Avoid ephemeral URLs pointing to:

- Localhost, container IPs, or developer machines.
- Internal hostnames reachable only from a specific pod or private VPN that recipients lack.
- Short-lived signed URLs when the business app can provide a canonical login-protected link.
- URLs with query strings containing tokens or authentication data.

If the application serves multiple tenants or environments, resolve the base URL from managed configuration, never from the `Host` header of incoming requests to the notification service.

## Authentication and Authorization at the Destination Page

A link in Slack must never act as an authorization mechanism. Recipients can forward the URL, copy it to another browser, or open it from a logged-out device. Therefore, the source page must check identity and permissions on every access.

Typical access flow:

1. Recipient opens the link from Slack.
2. Source application checks login session or redirects to SSO flow.
3. After authentication, application resolves tenant and internal user account.
4. Backend loads the object by ID from the URL.
5. Backend verifies whether the user has permission to view that object within that tenant.
6. Only after checks pass does the application return data or allow actions.

Do not rely on Slack channel membership to grant permission to read a ticket. Slack membership and support platform permissions are separate authorization systems. If Slack user IDs must map to internal accounts, that mapping must be verified and managed; never trust a `user_id` inside a query string or message payload.

### Deep Links and Post-Login Redirects

If the recipient is not logged in, the application can redirect them through SSO and back to the ticket page. Return URL parameters must be restricted to the same application or an allowlist of internal routes. Never accept an arbitrary full redirect URL from a Slack message or user input.

After login, the backend must still enforce object-level authorization on the ticket. A valid URL and valid login session are insufficient if the user does not belong to the tenant or lacks permission to view the object.

If the user lacks permission, the source page should show an appropriate message and instructions for requesting access through formal workflows. Never leak partial data, ticket titles, or customer names merely because the ID exists.

## Embedding Links in Slack Text and Block Kit

Slack supports mrkdwn links in `<URL|label>` format. Labels should clearly state action and target, such as “Open ticket SUP-4821”, rather than “Click here”.

Text example:

```text
*Ticket SUP-4821 requires attention*
Severity: *P1 - Critical*
Status at alert time: Open
Authoritative source: <https://support.example.com/tickets/SUP-4821|Open ticket SUP-4821>
```

In Block Kit, a `button` with a `url` attribute can provide a page-opening action:

```json
{
  "type": "actions",
  "elements": [
    {
      "type": "button",
      "text": {
        "type": "plain_text",
        "text": "Open ticket SUP-4821"
      },
      "url": "https://support.example.com/tickets/SUP-4821",
      "action_id": "ticket_open"
    }
  ]
}
```

A URL button opens a page in the browser. If the backend needs to receive business actions like “Acknowledge” or “Close incident”, use an interactive component with `action_id` and check permissions on the backend; never use a GET link to mutate state simply by opening a URL.

### Choosing Clear Link Labels

Link labels should tell recipients:

- Action: open, view history, inspect deployment, or check dashboard.
- Object: which ticket, incident, deployment, or service.
- Short identifier: `SUP-4821`, `INC-2048`, or release version.

Avoid generic labels like “View more” when a message has multiple links. If there are multiple sources, label the authoritative source and each link's purpose clearly.

### Fallback Text When Using Blocks

When sending Block Kit, the top-level `text` field should include a summary and essential links if needed for notifications or clients without full block support. Fallback content must stand on its own, not just read “New alert”.

If sensitive links should not generate previews, disable unfurling when calling `chat.postMessage`. Disabling previews only changes how Slack displays links; it does not replace authentication or authorization at the source page.

## Building Safe Links in Java/Spring

Base URLs should be managed via per-environment configuration. Example:

```yaml
notifications:
  links:
    support-base-url: ${SUPPORT_BASE_URL}
    operations-base-url: ${OPERATIONS_BASE_URL}
```

Do not store user-submitted hostnames in the database and use them directly as base URLs. Configuration values must be controlled through deployment processes and permit only approved schemes and hosts.

Example factory building ticket links:

```java
@Component
public class SupportLinkFactory {
    private static final Pattern TICKET_ID =
        Pattern.compile("[A-Z0-9-]{1,32}");

    private final URI supportBaseUrl;

    public SupportLinkFactory(
            @Value("${notifications.links.support-base-url}") URI supportBaseUrl) {
        validateBaseUrl(supportBaseUrl);
        this.supportBaseUrl = supportBaseUrl;
    }

    public URI ticket(String ticketId) {
        if (ticketId == null || !TICKET_ID.matcher(ticketId).matches()) {
            throw new IllegalArgumentException("Invalid ticket ID");
        }

        return UriComponentsBuilder.fromUri(supportBaseUrl)
            .pathSegment("tickets", ticketId)
            .build()
            .encode()
            .toUri();
    }

    private static void validateBaseUrl(URI baseUrl) {
        if (!"https".equalsIgnoreCase(baseUrl.getScheme())
                || baseUrl.getHost() == null
                || baseUrl.getUserInfo() != null
                || baseUrl.getQuery() != null
                || baseUrl.getFragment() != null) {
            throw new IllegalArgumentException("Untrusted support base URL");
        }
    }
}
```

This is an illustrative example; projects should validate hosts against a configured allowlist, restrict ports, and enforce path prefix rules if any. `pathSegment` encodes individual path segments, but IDs should still be validated against business format rules. Avoid arbitrary string concatenation or running `URLEncoder` over an entire URL, which can mis-encode URL delimiters.

### Formatting Links in mrkdwn

After the factory builds a URI, the formatter can build a Slack link:

```java
public String ticketLink(String ticketId, URI ticketUri) {
    String label = "Open ticket " + escapeSlackText(ticketId);
    return "<" + ticketUri.toASCIIString() + "|" + label + ">";
}

private String escapeSlackText(String value) {
    return value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;");
}
```

Pass only URIs produced by the factory from trusted base URLs into link syntax. The escape helper applies to label text, not to the combined mrkdwn string afterward. If labels include arbitrary user-entered text, consider `plain_text` in Block Kit instead of inserting directly into mrkdwn.

## Keeping Links Scoped to the Right Tenant and Environment

In multi-tenant systems, the same ticket ID may only be meaningful within a specific tenant or may exist across multiple systems. Links must route recipients to the right tenant and exact record.

Principles:

- Determine tenant from verified business data, not from a URL parameter chosen by the notification sender.
- Use routes with application-managed tenant context; the backend still verifies permissions and tenant after opening.
- If each tenant has a dedicated hostname, map tenant to hostname through a trusted registry.
- Never put secrets or session tokens in subdomains, paths, or queries to “select tenant”.
- Separate development, staging, and production base URLs; never let production notifications point to staging.
- For Slack Connect or channels with external members, check audience before sending links to internal systems.

If recipients open links from outside a VPN, the application needs a valid access mechanism such as SSO or an access gateway. Do not replace a link with a public URL solely to bypass VPN requirements when data is not permitted to be public.

## Business Page vs. API Endpoint?

Notification recipients usually need a UI page, not an API response. Distinguish clearly:

| Target | When to use | Notes |
|---|---|---|
| Business detail page | Recipients need to view and act on ticket/incident | Must authenticate and enforce object-level authorization |
| History / event detail page | Auditing or viewing state at event time needed | Use stable event/version ID |
| Dashboard | Observing multiple correlated signals | Deep links should retain meaningful filters/targets without credentials |
| API endpoint | Machine-to-machine integrations with separate auth | Should not be sent as actionable links for Slack users |
| Documentation / runbook page | Recipients need troubleshooting procedures or runbooks | Use maintained docs with proper access control |

A runbook may be the authoritative source for handling procedures, while the ticketing system is authoritative for ticket status. If a message needs both, label them clearly as “Open ticket” and “Handling runbook” instead of conflating them into one vague link.

## Handling Deleted or Missing Sources and Objects

Links may be opened after a ticket was deleted, an incident was merged, or a project ended. The source page should return a meaningful outcome rather than redirecting to a similar-looking object.

Cases to define:

- **Closed object:** continue displaying detail or history page, while disabling invalid actions.
- **Merged object:** display old page with a link to the replacement object and merge reason if policy allows.
- **Retention-deleted object:** display a data-removed notice or minimal tombstone page; do not restore unofficial copies from Slack.
- **User lost access:** deny access and guide how to request permissions.
- **Source application temporarily unavailable:** display an error page with reference ID or service status; do not create a public fallback URL.

The notification service should store event ID and source ID so operations can trace sent links. If routes change, the source system should maintain controlled internal redirects or versioned routes during transition; avoid breaking all historical messages.

## Testing Authoritative Links

Testing goes beyond verifying URL string formatting. Confirm that recipients reach the exact object, exact tenant, and proper authorization checks when opening links.

| Scenario | Expected outcome |
|---|---|
| Valid ticket ID | Link leads to the exact ticket page in the support platform |
| Ticket ID containing `/`, `?`, or disallowed characters | Factory rejects or handles per ID rules; route is unaltered |
| Base URL not using HTTPS or having unexpected user-info/query | Configuration rejected on startup |
| Base URL pointing to non-allowlisted host | Link not built; configuration error raised |
| Unauthenticated user | Redirected to SSO, then returned to valid route |
| Authenticated user without ticket permission | Source page denies access without leaking data |
| User belonging to different tenant | Backend returns no data from target tenant |
| Ticket state changes after Slack sends | Page shows current state and appropriate history |
| Auditable event | Event detail link displays historical record at exact timestamp |
| Source route changed | Controlled internal redirect or legacy route preserved per policy |
| Slack message with blocks | Button URL and fallback text point to the same target object |
| Link forwarded to unauthorized user | That user is still denied by the source system |

Unit tests for `LinkFactory` should verify scheme, host, port, path segments, and ID validation. Integration tests for the source page should check object-level authorization, tenant isolation, and SSO flows. A staging workspace can verify link labels, buttons, and opening behavior on Slack desktop and mobile.

## Complete Notification Example

A ticket alert can stay brief while linking to the authoritative source:

```text
*Ticket SUP-4821 requires attention*
Severity at alert time: *P1 - Critical*
Status at alert time: Open
Assignee: Unassigned
Authoritative source: <https://support.example.com/tickets/SUP-4821|Open ticket SUP-4821>
```

When using Block Kit, place the title and summary fields in a `section`, then add an “Open ticket SUP-4821” button. Top-level fallback `text` should preserve the ticket ID, severity, and necessary URL/link label so recipients still understand the message when blocks are hidden.

Notifications do not need to copy full customer descriptions or discussion history. Recipients can open the source page if authorized. This keeps Slack channels clean and reduces the risk of stale copies being treated as official data.

## Pre-Release Checklist

- [ ] Each object type has an identified source system and authoritative business page.
- [ ] Messages distinguish point-in-time event snapshots from current state.
- [ ] Links are constructed from per-environment trusted base URLs, never from hostnames in user payloads.
- [ ] URLs use validated object IDs; arbitrary titles or user names are not concatenated into paths.
- [ ] Links lead to appropriate business UIs or event detail pages, not mistakenly to API endpoints.
- [ ] Source pages authenticate users and enforce object-level and tenant authorization.
- [ ] SSO return URLs and redirects are restricted to allowed hostnames and routes.
- [ ] URLs contain no tokens, session IDs, API keys, or signed credentials.
- [ ] Link labels clearly state action and target, e.g., “Open ticket SUP-4821”.
- [ ] Block Kit button URLs and fallback text point to the same authoritative source.
- [ ] Handling exists for closed, merged, deleted objects, or revoked user access.
- [ ] Unit tests cover the URL factory; integration tests cover tenant and object-level authorization.
- [ ] Slack channel audience aligns with the shared data types and links.

## Conclusion

Slack notifications should summarize events and guide recipients to authoritative data sources or business pages. Identify the system of record for each object, distinguish event snapshots from current state, and construct canonical URLs from managed base URLs and validated IDs. Destination pages must authenticate users and check object and tenant permissions; links are neither credentials nor authorization mechanisms. In Java/Spring, centralize link creation in a factory, use clear labels in mrkdwn or Block Kit, and test both URL construction and actual access enforcement. This keeps Slack in its role as a notification channel while official data and actions stay inside the business system.
