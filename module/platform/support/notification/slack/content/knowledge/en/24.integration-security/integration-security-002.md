# Never Put Secrets in Source Code, Visible Payloads, or Logs

In the `SUPPORT_NOTIFICATION_SLACK` module, the Java/Spring application uses Slack Incoming Webhooks, the Slack Web API, the Slack Java SDK, and Block Kit to send notifications. These integrations require credentials for authentication, yet messages can be posted to channels visible to many members, and logs and traces can be collected by multiple operational systems. If tokens are put into source code, embedded in Block Kit payloads, or full requests are written to logs, a routine notification can become a leak vector for Slack access.

Core principle: **secrets must only travel through credential management channels, only be read by components that need them, and never be placed into message content or telemetry**. Slack payloads should contain minimal business information and non-sensitive reference IDs. Logs should record outcomes, routes, error codes, and sanitized correlation IDs—not tokens, webhook URLs, authorization codes, or entire requests/responses.

## Identifying Which Data Is Secret

Not every Slack ID is a credential. Proper classification is needed to strongly protect values that can grant access or forge requests, while still allowing necessary operational metadata to be logged.

| Data | Classification | Why It Needs Protection |
| --- | --- | --- |
| Bot access token | Authentication secret | Can call the Web API within granted scopes |
| User access token | Authentication secret | Can perform actions on behalf of the user within granted scopes |
| Refresh token | Lifecycle authentication secret | Can be used to obtain new access tokens when token rotation is enabled |
| Slack app Client Secret | Application secret | Used in backend OAuth token exchange |
| Signing Secret | Request verification secret | Used to verify signatures of Events API, interactivity, and requests from Slack |
| Incoming Webhook URL | Capability URL secret | Anyone with the URL can send messages to the webhook's attached destination |
| Interaction `response_url` | Time-limited capability URL | Can allow responding/updating messages per Slack's permissions and limits |
| OAuth authorization `code` | Sensitive short-lived exchange code | Can be exchanged for credentials if the flow is valid |
| OAuth `state` | Session-sensitive anti-CSRF data | Links the callback to the initiating flow; not an access token, yet should not be logged |
| `Authorization` / `Proxy-Authorization` headers | Authentication secret | Contains tokens or proxy credentials |
| Team ID, channel ID, user ID, app ID | Identifying metadata, usually not secret | Does not grant access on its own, though still internal data that may require restricted exposure |
| Incident details, email, customer ID, attached logs | Potentially sensitive business data | Can reveal operational details or personal data even though it is not a credential |

Distinguish "not a secret" from "safe to make public." A channel ID usually cannot authenticate a request by itself, yet still requires control by tenant and data policy. Log content may contain no tokens yet still expose customer names, IP addresses, stack traces, or vulnerability details.

## Where Credentials Must Never Be Placed

Do not hard-code bot tokens, user tokens, Client Secrets, signing secrets, or webhook URLs in:

- Java source files, test fixtures, resource files, or `application.yml` containing real values.
- `.env` files, local run scripts, or IDE configurations committed to Git.
- Dockerfiles, image layers, build arguments, or packaged artifacts.
- Helm values, Kubernetes manifests, or public deployment configuration files.
- Frontend JavaScript, mobile apps, HTML, URL query strings, or source maps.
- Block Kit `text`, `fields`, `context`, `button.value`, `button.url`, metadata, or file attachments.
- Logs, exception messages, trace spans, metric labels, audit records, or crash reports.

Incorrect configuration example:

```yaml
notification:
  slack:
    bot-token: "xoxb-real-token-would-be-here"
    webhook-url: "https://hooks.slack.com/services/real-secret-path"
```

Do not commit real values even if the repository is private. Repositories can be cloned, backed up, mirrored, fed into CI, or shared across teams; Git history also retains old content after the current file is modified.

## Keeping Secrets Out of Source Code

For Spring Boot applications, configuration files should only reference secret names provided by the deployment environment:

```yaml
notification:
  slack:
    bot-token: ${SLACK_BOT_TOKEN}
    signing-secret: ${SLACK_SIGNING_SECRET}
    client-secret: ${SLACK_CLIENT_SECRET}
```

These are placeholders, not credential values. In production, provide these values from a secret manager or platform-supported secret injection mechanism. Environment variables can pass secrets into a process, but understand that read access to process environments, diagnostic dumps, or container configurations can expose values. In environments with a secret manager/workload identity, prefer fetching secrets via managed mechanisms with restricted permissions and auditing.

A type-safe configuration can bind the required values:

```java
@ConfigurationProperties(prefix = "notification.slack")
public class SlackCredentialProperties {
    private String botToken;
    private String signingSecret;
    private String clientSecret;

    public void setBotToken(String botToken) {
        this.botToken = botToken;
    }

    public void setSigningSecret(String signingSecret) {
        this.signingSecret = signingSecret;
    }

    public void setClientSecret(String clientSecret) {
        this.clientSecret = clientSecret;
    }

    public String botToken() {
        return botToken;
    }

    public String signingSecret() {
        return signingSecret;
    }

    public String clientSecret() {
        return clientSecret;
    }

    // Do not generate a toString() containing credential fields.
}
```

Do not use Lombok `@Data` or a `record` with default `toString()` for objects containing secrets if that object could be logged/debugged automatically. Auto-generated `toString()` usually prints every field. If a record must be used, never log that record and consider a wrapper type with a redacted `toString()`. Do not serialize credential properties to actuator endpoints, admin APIs, or error responses.

## Protecting Secrets in Build and Deployment

Secrets must be protected throughout the pipeline, not just in code:

| Location | Safe Practice |
| --- | --- |
| Git | Commit placeholders only; enable secret scanning; do not treat `.gitignore` as a substitute for secret controls |
| CI/CD | Use the pipeline's secret store; mask output; restrict read access per job; do not print environment or command lines containing secrets |
| Docker build | Do not pass secrets via `ARG`/`ENV` that bake them into image layers; use build-system secret mounts when builds genuinely require credentials |
| Container runtime | Inject from a secret manager/orchestrator; restrict service accounts and read permissions |
| Kubernetes | Restrict RBAC, enable encryption at rest for Secrets, and consider External Secrets/CSI or workload identity |
| Local development | Use separate dev credentials; store outside the repository and do not share via chat/tickets |
| Backups/log archives | Apply appropriate retention, encryption, and access controls; strip credentials from telemetry copies |

Kubernetes Secrets are commonly represented as Base64 in manifests; Base64 is not encryption. Do not put secret values into Git merely because they are encoded. Built Docker images must also be inspected to ensure credentials do not reside in layers, build history, or internal configuration files.

If a secret ever appeared in Git, deleting the line in a new commit is not enough. Revoke/rotate the credential immediately, assess access scope, handle repository history per organizational procedures, and inspect mirrors/caches. Rewriting history does not replace revoking an exposed credential.

## Slack Payloads Are Content Visible to Others

Messages sent to a channel can be viewed by members, users with history-read permissions, or integrated systems. Treat the entire payload as content that can be displayed or retained, including fields not shown directly in the UI.

Do not place secrets in the following locations:

- `text`, `mrkdwn`, `fields`, `context`, and `initial_comment`.
- Button `value`, `action_id`, or `url`.
- Block `metadata`, `alt_text`, accessories, or auxiliary structured data.
- Filenames, file contents, snippets, screenshots, or attached logs.
- Links with query strings containing API keys, signed URLs, session tokens, or credentials.

The `button.value` field is not a place to store secrets just because it is not displayed like primary text. Interaction payloads send this value back to the backend, and anyone permitted to read the message/payload can access the associated data. `metadata` is also not a secret store; it can be retrieved by APIs or events.

Incorrect payload example:

```json
{
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "Deployment token: xoxb-real-token-would-be-here"
      }
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "action_id": "retry_deploy",
          "value": "api_key=real-secret-would-be-here",
          "text": {
            "type": "plain_text",
            "text": "Retry"
          }
        }
      ]
    }
  ]
}
```

A safer payload contains only non-sensitive reference IDs:

```json
{
  "text": "Deployment failed for release REL-2048.",
  "blocks": [
    {
      "type": "section",
      "text": {
        "type": "mrkdwn",
        "text": "*Release REL-2048*\nDeployment failed. View details in the authenticated deployment system."
      }
    },
    {
      "type": "actions",
      "elements": [
        {
          "type": "button",
          "action_id": "deployment_retry",
          "value": "REL-2048",
          "text": {
            "type": "plain_text",
            "text": "Open release"
          }
        }
      ]
    }
  ]
}
```

The backend must still authenticate the user, tenant, permissions, and release status before handling `action_id`. A reference ID is neither a credential nor proof of authorization. If a message needs to link to an internal system, use a URL without tokens in the query string and require login/authorization on the target system.

## Filtering Business Data Before Posting Messages

Besides credentials, payloads can inadvertently contain sensitive data from logs or exceptions. Before rendering Block Kit, apply a normalization and redaction step:

1. Select only the fields needed by recipients to handle the incident.
2. Strip passwords, API keys, access tokens, refresh tokens, cookies, authorization headers, and secret configs.
3. Mask personal data or customer identifiers according to data policy.
4. Limit the length of log excerpts and stack traces; do not attach full logs by default.
5. Include a link to an authenticated log viewer instead of copying sensitive content into Slack.
6. Check filenames, titles, alt text, and URLs before uploading or posting.

Do not rely on a single regex to scrub every secret. Secrets can have varying formats, be encoded, or reside in nested structures. It is better to design an allowlist of fields permitted to appear in messages and use redaction only as a defense-in-depth layer.

Example DTO dedicated to notifications:

```java
public record DeploymentAlertView(
    String releaseId,
    String serviceName,
    String environment,
    String sanitizedSummary,
    URI authenticatedRunbookUri
) {}
```

Do not pass an entire `Environment`, `HttpRequest`, exception object, or application configuration directly into a Slack template. Create a view model containing only fields approved for display.

## Do Not Log Credentials in Logs, Traces, or Metrics

Leakage bugs appear more often in telemetry than in business log statements. For example:

- HTTP client wire logging writing full request headers, including `Authorization`.
- Debug logging printing the full Incoming Webhook URI, where the path contains the secret.
- Exception messages containing the request URL or OAuth form body.
- Trace spans recording `http.url`, query strings, request headers, or bodies.
- Controllers logging full interaction payloads containing `response_url`.
- `toString()` of a properties object printing the bot token or Client Secret.
- Metric labels inadvertently containing URLs or tokens.

Use allowlist logging. Only record necessary fields such as:

```text
event=slack_delivery
notification_id=NTF-2048
route=production-critical
workspace_id=T0123456789
http_status=200
slack_ok=true
duration_ms=184
attempt=1
```

Do not log `Authorization`, `Proxy-Authorization`, bot tokens, Client Secrets, signing secrets, refresh tokens, full webhook URLs, `response_url`, OAuth `code`, OAuth `state`, or raw request/response bodies. For webhooks, if destination identification is needed, log an internal `webhook_config_id` instead of the URL.

Example of safe logging in Java:

```java
log.info(
    "Slack delivery completed: notificationId={}, route={}, status={}, durationMs={}",
    notification.id(),
    route.key(),
    deliveryResult.status(),
    deliveryResult.duration().toMillis());
```

Avoid patterns like these:

```java
log.debug("Slack properties: {}", slackProperties);
log.debug("Request headers: {}", request.headers());
log.error("Webhook call failed: " + webhookUrl, exception);
log.info("OAuth response: {}", oauthResponse);
```

Even if the current logger masks some fields, do not rely on default formatters. Redaction must be verified across the application logger, HTTP client, reverse proxy, tracing agent, APM, and centralized log storage.

## Sanitizing Exceptions and HTTP Diagnostics

When the Slack API returns an error, log error codes such as `missing_scope`, `not_in_channel`, `invalid_auth`, or the HTTP status alongside a correlation ID. Do not log the full response if the response could contain URLs, payloads, or sensitive details.

An internal exception can retain the cause for debugging while only exposing a sanitized message:

```java
try {
    return slackSender.send(route, message);
} catch (SlackDeliveryException e) {
    log.warn(
        "Slack delivery failed: notificationId={}, route={}, errorCode={}",
        notification.id(),
        route.key(),
        e.safeErrorCode());
    throw new NotificationDeliveryException(
        "Slack delivery failed", e);
}
```

Do not concatenate secrets into exception messages. If raw responses must be saved for investigation, store them only after filtering data, encrypting, and restricting permissions/retention; by default, save the error code, HTTP status, and request ID if returned by Slack.

For OAuth, configure reverse proxies and access logs to redact `code` and `state` query parameters. For Slack interactivity, do not log raw bodies containing `response_url` or button values. For HTTP clients, disable wire logging in production or configure verifiable header/body masking.

## Separating Permissions and Limiting Secret Scope

Not every service needs every credential. Separate permissions by function:

| Component | Credentials Needed | Should Not Be Granted |
| --- | --- | --- |
| Slack sender | Bot token of the installation sending the message | Client Secret if not performing OAuth; signing secret if not receiving Slack requests |
| OAuth callback service | Client Secret and installation credential store | Read access to all unrelated business data |
| Interaction endpoint | Signing Secret and required business access mechanism | Bot token if the endpoint only ACKs/enqueues jobs and a separate worker performs updates |
| Message update worker | Installation-scoped bot token | Client Secret if not refreshing/installing |
| Build pipeline | Permissions to fetch dependencies and build artifacts | Production bot tokens or webhook URLs if the build does not need to call Slack |
| Local developer | Restricted dev/test credentials | Default production credentials |

With multiple workspaces, retrieve tokens based on the authenticated installation and tenant context. Do not use a single global token environment variable for all tenants if each installation has its own credentials. Encrypt tokens at rest in the database, restrict decryption rights, and audit credential reads/refreshes.

Use minimal OAuth scopes. If only sending messages, request only appropriate sending permissions; do not request permissions to read entire conversations or upload files if features do not need them. Broad scopes increase impact when a token leaks.

## Rotation and Revocation When Secrets Are at Risk

Credentials require a clear lifecycle:

- Record creation date, installation, secret version, and update timestamp.
- Have a process to rotate bot/user tokens according to the OAuth mechanism enabled on the app; do not assume all tokens share the same expiry.
- If token rotation is enabled, update the new access token and refresh token atomically.
- When a webhook URL is leaked, disable/revoke the webhook according to Slack app administration capabilities and create/reissue a new URL.
- When a Client Secret or signing secret is leaked, execute the rotation procedure in the Slack app and deploy the new secret in coordination.
- When an app is uninstalled or a token is revoked, mark the installation inactive and stop retrying with the old credential.

If a credential is suspected of leaking into source code, payloads, or logs:

1. Revoke or rotate the leaked credential immediately according to its credential type.
2. Disable affected routes/installations during remediation.
3. Inspect audit logs and usage history to determine access scope.
4. Search for the credential in Git history, CI artifacts, container images, logs, traces, tickets, and backups.
5. Delete or restrict access to copies per organizational procedures; remember copies may exist in multiple places.
6. Update the secret store, restart/refresh client caches, and verify the sender uses the new credential.
7. Document the security incident and improve secret scanning/redaction to prevent recurrence.

Do not merely delete the log line or commit containing a token and continue using the old credential. Once a secret has leaked, assume it may have been copied.

## Testing to Detect Secret Leakage

Security tests should verify both sent payloads and all observability channels. Use fake secrets with unique markers in tests; never use real credentials:

| Scenario | Expected Result |
| --- | --- |
| Bot token bound from secret provider | Token does not appear in source, committed config, or API responses |
| Logging properties object | No credential values appear in output |
| HTTP client debug/wire logging | `Authorization` header and webhook URL are not logged |
| OAuth callback | `code` and `state` are redacted from access logs/tracing |
| Interaction payload | `response_url` and button data do not appear in raw logs |
| Block Kit rendering | Payload does not contain token, password, cookie, or API key test markers |
| Button value | Contains only non-sensitive reference IDs; backend still checks permissions |
| File/log attachment | Secret test marker is stripped before upload |
| Exception path | Exception message and logs contain only sanitized error codes |
| Trace/metric export | No tokens, capability URLs, or sensitive message content |
| Git/CI scan | Secret scanner detects an intentional marker fixture and pipeline enforces policy |
| Rotation | Sender uses the new credential version; old credential is no longer used |

You can write unit tests that capture logger output to search for fake markers, payload serializer tests to scan visible fields, and interceptor tests to confirm sensitive headers are redacted. Secret scanning should run pre-merge and in CI; false positives must be handled via reviewed allowlists rather than disabling the scanner repository-wide.

Simple test example verifying the rendered payload string does not contain a marker:

```java
@Test
void slackPayloadDoesNotContainCredentialMarker() {
    String fakeSecret = "TEST_ONLY_SECRET_MARKER_9F3A";
    String rawSummary = "Deployment failed; Authorization: " + fakeSecret;
    DeploymentAlertView view = new DeploymentAlertView(
        "REL-2048",
        "payment-api",
        "staging",
        sanitizer.sanitize(rawSummary),
        URI.create("https://internal.example/runbooks/payment-api"));

    String payload = slackPayloadRenderer.render(view);

    assertThat(payload).doesNotContain(fakeSecret);
}
```

In real tests, inject fake markers into the input log source and verify the sanitizer strips them—do not test only a payload that never contained the marker. Also verify that useful content such as the release ID and runbook link remains intact.

## Pre-Deployment Checklist

- [ ] Source code and configuration files contain only secret placeholders, no real credentials.
- [ ] Git history, CI artifacts, and container images contain no secrets.
- [ ] Secrets are provisioned via a secret manager or protected injection with least privilege.
- [ ] `toString()`, debug logs, and serialization do not print credential properties.
- [ ] Block Kit payloads do not contain tokens, passwords, cookies, API keys, or signed URLs.
- [ ] Button `value`, metadata, and `response_url` are not used as secret storage.
- [ ] Logs/traces do not record `Authorization` headers, webhook URLs, OAuth code/state, or raw bodies.
- [ ] Incident content is filtered by allowlist and data policy.
- [ ] Tokens and webhooks have rotation/revocation procedures; installations are disabled when credentials expire/die.
- [ ] Secret scanning and log-redaction tests run in CI.
- [ ] Developers only use dev/test credentials; production secrets are restricted to production workloads.

## Implementation Principles

- Treat bot/user tokens, refresh tokens, Client Secrets, signing secrets, Incoming Webhook URLs, and interaction `response_url` as sensitive data.
- Never hard-code secrets in Java, YAML, Docker images, CI configs, frontends, payloads, or logs.
- Fetch credentials from a secret manager or protected injection channel; encrypt at rest and restrict read permissions.
- Do not log properties objects containing secrets; avoid auto-generated `toString()` methods that print all fields.
- Only include filtered business data in Slack; use reference IDs instead of credentials.
- Treat `button.value`, metadata, URLs, and file attachments as accessible data, not secret zones.
- Use logging allowlists and redaction across application logs, HTTP clients, proxies, tracing, and APM.
- Isolate credentials by installation/tenant and grant minimal OAuth scopes.
- Maintain rotation/revocation procedures and incident response workflows when secrets leak.
- Test payloads, logs, traces, images, and Git/CI scanning using fake secrets.

Keeping secrets out of source code, visible payloads, and logs protects both Slack access and organizational operational data. When credentials are managed separately, messages contain only what recipients need, and logs retain only sanitized metadata, the Java/Spring application can operate and investigate incidents without turning the notification system itself into a leak source.
