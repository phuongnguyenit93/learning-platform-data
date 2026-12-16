# Distinguishing OAuth client secret, signing secret, and webhook URL

In a Slack notification system for a Java/Spring application, several secret strings appear at different stages of the integration. `OAuth client secret`, `signing secret`, and `Incoming Webhook URL` must all be protected, yet they serve three distinct purposes: authenticating the app in the OAuth flow, verifying requests sent from Slack to your application, and allowing your application to post notifications to a configured conversation.

Confusing these values can break OAuth, cause your receiving endpoint to accept forged payloads, or expose message-posting privileges. When implementing the `SUPPORT_NOTIFICATION_SLACK` service, each secret must be named, stored, used, and rotated according to its specific role. The usage context covers Incoming Webhooks, the Slack Web API, the Slack SDK, and Block Kit; the choice of delivery mechanism does not alter credential protection principles.

## 1. Quick comparison

| Value | What is it used for? | Who holds and uses it? | If compromised |
|---|---|---|---|
| OAuth client secret | Proves the app's identity during server-side OAuth steps, such as exchanging an authorization code for a token | Backend performing OAuth | An attacker could impersonate the app in OAuth steps where they meet the required conditions |
| Signing secret | Generates and verifies the HMAC signature of HTTP requests Slack sends to the application | Backend receiving Events API, slash commands, or interactions over HTTP | An attacker could craft forged requests with valid signatures |
| Incoming Webhook URL | Allows POSTing notification payloads to the Slack conversation bound to that webhook | Backend sending notifications | An attacker could post unwanted content to the webhook's destination |

These three values are not interchangeable. A client secret does not verify request signatures; a signing secret does not grant permission to post messages; a webhook URL cannot exchange an OAuth code or call Web API methods that require a bot token.

## 2. OAuth client secret: authenticating the app in the OAuth flow

### Role

A Slack app has a `client_id` to identify the app and a `client_secret` to authenticate the app in OAuth steps performed on the backend. For example, after an administrator or user approves permissions, Slack redirects the authorization code to the registered redirect URI. The backend uses the app's OAuth credentials, including the client ID and client secret, to call Slack's OAuth endpoint and exchange the code for an access token and installation metadata.

The client secret represents the application, not a specific workspace, and is not the token used to call `chat.postMessage`. The token issued after OAuth is the credential used for the corresponding APIs. For apps supporting multiple workspaces, the backend stores installation details and tokens per installation; the client secret remains part of the Slack app configuration.

### High-level OAuth flow

```mermaid
sequenceDiagram
    participant Admin as Slack app installer
    participant Slack
    participant Backend as Java/Spring backend
    Admin->>Slack: Approve scopes and install app
    Slack->>Backend: Redirect to URI with authorization code and state
    Backend->>Backend: Validate state and redirect context
    Backend->>Slack: Exchange code at OAuth endpoint using client credentials
    Slack-->>Backend: Access token and installation metadata
    Backend->>Backend: Store token per installation in secure vault
```

In this flow, the client secret is sent only from the backend to Slack over HTTPS. Never embed the secret in frontend JavaScript, mobile apps, HTML pages, redirect URLs, or browser-readable parameters. Never log it when OAuth fails.

### Safeguards

- Keep the client secret in a secret manager or equivalent secrets management system; the application reads the secret only when needed.
- Never commit secrets into `application.yml`, Docker images, deployment scripts, or the repository. Environment variable names or secret references may be committed, but never real values.
- Use a random, unpredictable `state` bound to the OAuth initiation session to prevent CSRF-style forged requests.
- Accept only registered redirect URIs and verify that the callback matches the pending installation flow.
- Perform the authorization code exchange exclusively on the backend; never send the client secret to clients.
- Restrict secret read permissions strictly to the services and operational personnel that require them.

The client secret may need to be replaced when an administrator rotates app credentials or when exposure is suspected. The change must be rolled out in sync with the running backend so the OAuth flow is not disrupted. If the application uses refresh tokens, handle them through the appropriate OAuth mechanism and store new tokens securely; never use the client secret in place of a refresh token.

## 3. Signing secret: verifying incoming HTTP requests from Slack

### Role

The signing secret is issued to the app by Slack so the backend can verify that an incoming HTTP request was genuinely signed by Slack. This protects the inbound communication path from Slack to your application, commonly used with the Events API, slash commands, and Block Kit interactivity when the app receives requests over an HTTP endpoint.

Slack sends headers such as `X-Slack-Request-Timestamp` and `X-Slack-Signature`. The backend uses the signing secret to compute an HMAC-SHA256 hash over a base string formatted as:

```text
v0:{timestamp}:{raw_request_body}
```

The backend then compares the computed signature against the value in `X-Slack-Signature`. The body must be the raw payload received on the HTTP request. If you parse the JSON or form body and re-serialize it before computing the signature, whitespace, field ordering, or encoding may change and break signature verification.

### Verification steps

1. Extract the raw timestamp and signature values from the headers.
2. Check that the timestamp is valid and within the allowed time window. Slack recommends limiting the skew to around five minutes to reduce replay risk.
3. Read the raw request body intact.
4. Construct the string `v0:{timestamp}:{raw_body}` and compute HMAC-SHA256 using the signing secret.
5. Prepend `v0=` to the hex result and compare it against the received signature using constant-time comparison.
6. Parse the payload and dispatch to handlers only after the signature is verified as valid.

Example verification function in Java:

```java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.time.Instant;
import java.util.HexFormat;
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SlackSignatureVerifier {
    private static final long MAX_AGE_SECONDS = 300;
    private final String signingSecret;

    public SlackSignatureVerifier(String signingSecret) {
        this.signingSecret = signingSecret;
    }

    public boolean isValid(String timestamp, String signature, String rawBody) {
        if (timestamp == null || signature == null || rawBody == null) {
            return false;
        }

        final long requestTime;
        try {
            requestTime = Long.parseLong(timestamp);
        } catch (NumberFormatException ex) {
            return false;
        }

        long now = Instant.now().getEpochSecond();
        if (requestTime < now - MAX_AGE_SECONDS
                || requestTime > now + MAX_AGE_SECONDS) {
            return false;
        }

        try {
            String baseString = "v0:" + timestamp + ":" + rawBody;
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(
                signingSecret.getBytes(StandardCharsets.UTF_8), "HmacSHA256"
            ));
            byte[] digest = mac.doFinal(baseString.getBytes(StandardCharsets.UTF_8));
            String expected = "v0=" + HexFormat.of().formatHex(digest);

            return MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.US_ASCII),
                signature.getBytes(StandardCharsets.US_ASCII)
            );
        } catch (Exception ex) {
            return false;
        }
    }
}
```

This is a core example for Java 17 and above. In a real application, inject the signing secret from a secret store rather than constructing the verifier with a hardcoded value. The controller must pass the intact raw body into the verifier before parsing the payload. When verification fails, return an appropriate error response and do not invoke business listeners.

### Timestamp validation does not replace deduplication

Restricting the timestamp blocks old requests replayed after the allowed window, but it does not by itself guarantee that a valid request is processed only once within that window. For the Events API, store the `event_id` or an appropriate idempotency key to detect duplicate deliveries. For slash commands or interactions, design business operations to be idempotent whenever possible.

The signing secret is not a password for sending notifications. It is used strictly to verify incoming request signatures in HTTP mode. If the application uses Socket Mode, Slack sends envelopes over a WebSocket connection authenticated with an app-level token; the signing secret is not the credential used to open that connection. A bot token is still used separately when the application needs to call the Web API.

## 4. Incoming Webhook URL: credential for posting notifications

### Role

An Incoming Webhook URL is a secret HTTPS address to which the backend sends HTTP POST payloads to post content into a Slack conversation bound to that webhook. The URL typically uses the `hooks.slack.com` domain; the entire URL must be treated as a credential because anyone holding it can post messages to the corresponding destination.

A webhook URL is tied to a specific webhook configuration and receiving conversation. It is not an OAuth client secret, not a signing secret, and not a bot token. It permits posting through that webhook; it does not grant permission to read history, list channels, or arbitrarily call Slack Web API methods.

Example simple payload:

```json
{
  "text": "Alert: payment service is experiencing errors."
}
```

The backend sends the JSON payload to the URL retrieved from the secret manager. The payload can use Block Kit when supported by the webhook and Slack app configuration. The `blocks` content only controls visual layout; it does not change the webhook's permissions or the destination bound to the URL.

### Routing and management

If the system sends alerts to multiple channels or workspaces, store a separate secret reference for each destination webhook. Do not select a webhook solely by channel name; bind it to explicit routing metadata such as environment, workspace, channel, and notification type. When using the Web API instead of webhooks, select the bot token by installation and pass a valid channel ID.

Never write the full URL into logs, traces, metric labels, exception messages, tickets, or configuration screenshots. If tracing is needed, log an internal destination code or a masked identifier, never the path containing the credential. Never send a webhook URL in responses to the frontend or end users.

If a URL is compromised, revoke or delete the affected webhook in the Slack app settings, create a replacement webhook through the governance process, update the secret manager and destination mapping, and verify delivery to the intended channel. Do not merely delete the URL from logs and continue using the exposed credential.

## 5. Distinguishing from common Slack tokens

Beyond the three values above, applications may encounter bot tokens, user tokens, and app-level tokens. Each has its own purpose:

| Credential | Primary purpose | Prefix example / notes |
|---|---|---|
| OAuth client ID | Identifies the Slack app in OAuth; usually not a secret | May appear in client configuration |
| OAuth client secret | Authenticates the app during server-side OAuth steps | App secret; never use as a bearer token to call APIs |
| Bot token | Calls Web APIs under the bot's identity and granted scopes | Typically prefixed with `xoxb-`; stored per installation |
| User token | Calls APIs under a user's identity and granted permissions | Typically prefixed with `xoxp-`; use only when the use case requires it |
| App-level token | Authenticates certain app-level features such as Socket Mode | Typically prefixed with `xapp-`; requires appropriate scope, e.g. `connections:write` for Socket Mode |
| Signing secret | Verifies HTTP request signatures sent by Slack | Uses HMAC-SHA256 with timestamp and raw body |
| Incoming Webhook URL | Posts content to the conversation bound to the webhook | Secret URL; send only to the webhook endpoint |

Prefixes are only identification hints, not an authentication mechanism. Do not infer scopes, workspace, or access rights solely from a prefix. Always store installation metadata and granted permissions alongside the corresponding token.

## 6. Secure configuration in a Spring Boot application

A configuration can reference environment variables or a secret manager as follows:

```yaml
slack:
  oauth:
    client-id: ${SLACK_CLIENT_ID}
    client-secret: ${SLACK_CLIENT_SECRET}
  signing-secret: ${SLACK_SIGNING_SECRET}
  webhooks:
    support-alerts: ${SLACK_SUPPORT_ALERTS_WEBHOOK_URL}
```

Placeholders allow the same artifact to run across multiple environments with different secrets. In production, provide secrets directly via a secrets management platform or controlled injection mechanism. Never store `.env` files containing real secrets in the repository, never bake secrets into build arguments or image layers, and never enable HTTP client debug logging if it could print sensitive URLs or headers.

Configuration can be organized into separate groups to prevent misuse:

```java
@ConfigurationProperties(prefix = "slack")
public record SlackSecurityProperties(
    OAuth oauth,
    String signingSecret,
    Webhooks webhooks
) {
    public record OAuth(String clientId, String clientSecret) {}
    public record Webhooks(String supportAlerts) {}
}
```

This is a configuration structure example, not a place to store secrets. In a multi-workspace system, bot tokens should be managed in an installation registry or credential store keyed by installation; never put one shared token in default configuration and use it across all tenants. Webhook URLs should also be looked up by destination key rather than sharing one URL for every notification type.

Operational principles to enforce:

- Isolate secrets across development, staging, and production environments; never copy production credentials onto personal machines.
- Restrict secret read access by service identity and operational role; enable access audit logs if supported by the platform.
- Use TLS for connections to Slack and encrypt secret data at rest.
- Mask secret values in logs, traces, crash reports, and admin dashboards; never put them into metric labels.
- Maintain a process for rotating, revoking, and deploying new secrets; avoid leaving multiple app versions running with invalidated credentials.
- Audit minimal scopes for bot tokens and enable only necessary Slack app features.

## 7. Rotation and handling secret exposure

Each credential type has a different lifecycle. Do not apply the same rotation procedure to all three.

| Credential | On rotation or exposure | What to verify after the change |
|---|---|---|
| OAuth client secret | Generate or obtain a new secret via app admin workflow, update the secret manager, and deploy the backend with the new secret; revoke the old value once cutover completes | New app installations and authorization code exchanges work; no secret leaks in logs |
| Signing secret | Rotate per the Slack app's security workflow, update the backend, and coordinate cutover timing so the endpoint continues verifying correctly | Valid requests are accepted; forged requests or invalid old signatures are rejected |
| Incoming Webhook URL | Revoke the exposed webhook URL, create a new URL, update the secret and destination mapping | Notifications reach the intended channel; the old URL is no longer accepted |

When exposure is suspected, identify the exact credential type before acting. For a webhook URL, inspect the target channel for unexpected messages. For a signing secret, audit incoming endpoint requests and check for possible forgery. For a client secret, audit OAuth activity and unexpected installations. Record the timestamp, blast radius, and affected credentials; then revoke, replace, and re-verify the corresponding flow.

Never send credentials over chat, email, or tickets to ask someone else to check them. When sharing configuration details, send only the secret name or reference ID so authorized personnel can inspect it in the secret vault.

## 8. Testing to catch credential misuse

Integration tests should verify that each secret is used only in its intended communication direction:

1. **OAuth:** the backend exchanges the authorization code using client credentials; the client secret never appears in HTML, JavaScript, callback URLs, or logs.
2. **State:** callbacks with missing or mismatched state are rejected before processing the installation.
3. **Valid signature:** Slack requests with a fresh timestamp and valid HMAC are accepted.
4. **Tampered body:** changing a single character in the raw body invalidates the signature.
5. **Stale timestamp:** requests outside the allowed time window are rejected.
6. **Replay/duplicate:** re-delivering the same event does not trigger duplicate business actions.
7. **Correct webhook destination:** the URL for destination A is used only for notifications routed to A; verify the receiving channel in a test environment.
8. **Revoked webhook:** delivery failures are recorded safely without infinite retries.
9. **Redaction:** logs and traces contain no client secrets, signing secrets, bot tokens, or full webhook URLs.
10. **Environment isolation:** staging configuration cannot accidentally pull production secrets.

In unit tests for `SlackSignatureVerifier`, generate HMAC signatures from fixtures using a test secret, then test both valid cases and invalid timestamp, body, or signature cases. Never use a production signing secret in tests. For webhooks, mock the HTTP client to verify the URL is pulled from the right destination reference and the payload is formatted properly.

## 9. Takeaways when implementing a notification system

Think of the three credentials along three distinct axes: the OAuth client secret lets the backend prove the Slack app's identity during installation or authorization; the signing secret lets the backend verify inbound HTTP requests from Slack; and the Incoming Webhook URL allows the backend to post notifications to the conversation bound to that webhook. Bot tokens and app-level tokens are separate credentials serving Web API calls and Socket Mode connections according to their granted permissions.

By keeping purposes distinct, storing each value in an appropriate secrets vault, restricting access, and testing each flow properly, a Java/Spring application can send alerts via Incoming Webhooks or the Web API while safely receiving Slack interactions without mixing authentication boundaries across components.
