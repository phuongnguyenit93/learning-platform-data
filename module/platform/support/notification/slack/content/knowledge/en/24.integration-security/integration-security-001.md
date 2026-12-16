# Protecting Bot Tokens, Webhook URLs, Signing Secrets, and OAuth Client Secrets

## 1. Why Does Each Secret Type Need Separate Protection?

Slack integrations use multiple types of credentials. They do not serve the same purpose and are not interchangeable. A bot token allows the application to call the Web API on behalf of the bot; an Incoming Webhook URL allows posting messages to the destination attached to the URL; a Signing Secret is used to verify requests sent by Slack to the backend; an OAuth client secret protects the process of exchanging an authorization code for a token. Socket Mode also uses an app-level token to open connections.

If all of these values are stored in the same configuration file, log, or shared environment variable without privilege separation, a single incident can expose more capabilities than necessary. Leaking a webhook URL can allow unauthorized message posting to the linked channel; leaking a bot token can allow calling APIs within the granted scopes; leaking a Signing Secret can allow forging callbacks if the backend lacks additional protection layers.

In the `SUPPORT_NOTIFICATION_SLACK` module, the Java/Spring application uses Incoming Webhooks, the Slack Web API, the Slack SDK, and Block Kit to send notifications. Integration security must cover both outbound credentials and secrets used to verify inbound requests, along with the OAuth lifecycle, access control, storage, rotation, and response when a secret is leaked.

## 2. Distinguishing Slack Credential Types

Before designing storage, identify what each secret is used for:

| Type | Common Format | Purpose | Do Not Use For |
| --- | --- | --- | --- |
| Bot token | Usually prefixed with xoxb- | Calling the Slack Web API on behalf of the bot, within granted bot scopes. | Verifying Events API or Interaction callback signatures. |
| User token | Usually prefixed with xoxp- | Calling APIs on behalf of the authorized user, within user scopes. | Arbitrarily replacing a bot token. |
| App-level token | Usually prefixed with xapp- | Opening Socket Mode connections or calling supported app-level APIs. | Calling Web APIs that require a bot/user token. |
| Incoming Webhook URL | HTTPS URL on Slack's webhook host | Posting messages to the channel attached to the webhook. | Authenticating Web API calls or verifying inbound callbacks. |
| Signing Secret | Secret string in app configuration | Computing and checking the HMAC signature of requests Slack sends to endpoints. | Calling the Web API or posting messages. |
| OAuth client secret | Slack app secret | Protecting server-side OAuth steps, especially exchanging an authorization code or refreshing via a supported flow. | Acting as a bot token or webhook URL. |
| OAuth refresh token | Token issued by the OAuth flow when token rotation is enabled | Requesting a new access token according to Slack's refresh workflow. | Direct use instead of an access token in every Web API call. |

Prefixes are only identification markers, not a secure verification mechanism. Do not determine permissions solely based on a string starting with `xoxb-`, `xoxp-`, or `xapp-`. Store the credential type, app ID, team/workspace ID, installation ID, and intended purpose in secure metadata.

## 3. Applying the Principle of Least Privilege

Only request the OAuth scopes needed for the current feature. A backend that only posts alerts to a channel may only need a message-writing bot scope or an appropriate Incoming Webhook. Do not request permissions to read history, manage the workspace, or access files if the sending flow does not require them.

- Prefer a bot token for automated notifications sent on behalf of the bot.
- Only use a user token when business logic genuinely needs to act on behalf of an authorized user.
- Only grant an app-level token and the `connections:write` scope if Socket Mode is used.
- Only enable Incoming Webhooks if the application actually uses this transport.
- Separate event-reading scopes from message-sending scopes.
- Separate file-reading scopes from file-upload scopes.
- Review scopes whenever a feature is removed or no longer used.

The broader the scopes, the greater the impact when a token is leaked. However, scopes do not replace resource permissions: the bot still needs access to the appropriate channel, and private channels require corresponding membership/permissions.

## 4. Do Not Hard-Code Secrets in Source Code or Committed Configuration

Do not place tokens, webhook URLs, Signing Secrets, or OAuth client secrets directly in Java source code, YAML, Dockerfiles, Kubernetes manifests, or committed configuration files.

Unsafe:

~~~java
String botToken = obtainBotTokenFromSecretStore();
String webhookUrl = obtainWebhookUrlFromSecretStore();
~~~

Configuration should only reference secrets injected at runtime. The YAML example below uses illustrative placeholder names and contains no credential values:

~~~yaml
slack:
  app-id: SLACK_APP_ID_FROM_RUNTIME
  bot-token: SLACK_BOT_TOKEN_FROM_SECRET_STORE
  signing-secret: SLACK_SIGNING_SECRET_FROM_SECRET_STORE
  oauth-client-id: SLACK_OAUTH_CLIENT_ID
  oauth-client-secret: SLACK_OAUTH_CLIENT_SECRET_FROM_SECRET_STORE
~~~

Do not commit `.env` files containing real values. For local development, provision separate test secrets and keep local files out of Git via ignore rules; do not copy production tokens onto personal machines or into documentation.

Environment variables are a way to pass secrets into a process, not necessarily a long-term storage vault. In production, prefer a secret manager or workload identity so the application retrieves secrets with the right permissions at the right time.

## 5. Use a Secret Manager and Encryption at Rest

Common options include HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, Google Secret Manager, or the deployment platform's secret management service. The system should fetch secrets at startup or through a controlled refresh mechanism rather than writing secrets into the repository.

If the application stores OAuth installations in a database, tokens should be encrypted at the application layer or use envelope encryption with KMS. The database only stores ciphertext and necessary metadata. Encryption keys must be managed separately, have restricted access, and follow a rotation procedure.

An installation record can store:

| Field | Content |
| --- | --- |
| installation_id | Internal ID of the installation. |
| app_id | Corresponding Slack app. |
| team_id | Workspace where the app is installed. |
| enterprise_id | Organization ID if present and needed. |
| bot_user_id | Bot user ID if identified. |
| credential_ref | Reference to the secret manager or encrypted record. |
| granted_scopes | List of granted scopes, not secrets. |
| token_type | BOT or USER. |
| status | ACTIVE, REVOKED, DISABLED, or corresponding internal status. |
| updated_at | Timestamp when the credential was updated. |

Do not store plaintext tokens in database columns merely because the database has authentication. Restrict credential read access across the database, secret manager, backups, logs, and operational tools.

## 6. Restrict Secret Access Permissions

An application should only read the secrets its functionality requires:

- A notification sender needs the bot token or webhook credential of the selected installation.
- An interaction endpoint needs the Signing Secret to verify callbacks.
- An OAuth callback handler needs the client secret to exchange the code via the server-side flow.
- A Socket Mode connector needs the app-level token.
- A token refresh job needs the access/refresh token of the corresponding installation.

Do not grant read access to the entire secret namespace to every service. Use separate workload identities, IAM roles, Vault policies, or service accounts for each workload. If multiple environments exist, separate dev, staging, and production secrets; do not reuse the same credentials across all of them.

For multi-tenant systems, a request from tenant A must not be allowed to retrieve tenant B's credentials by passing an unverified installation ID. The backend must resolve the tenant and installation from an authenticated context before retrieving the corresponding credential.

## 7. Protect Incoming Webhook URLs

An Incoming Webhook URL is a capability-style secret: anyone possessing the URL can attempt to post messages to the destination attached to the webhook within the bounds permitted by Slack. Therefore, treat this URL as equivalent to a credential and do not expose it publicly.

- Do not write webhook URLs into logs, traces, exceptions, metric labels, or support tickets.
- Do not place the URL in frontends, mobile apps, HTML, JavaScript, or desktop applications distributed to users.
- Do not send the URL in Slack messages or emails.
- Do not accept arbitrary webhook URLs from user requests and POST to them.
- Store `credential_ref` in destination configuration and retrieve the URL from the secret manager when sending.
- Restrict read and update permissions for webhook secrets to channel/team owners.
- When compromise is suspected, revoke or regenerate the webhook via the app management process and update the runtime secret.

Do not use an Incoming Webhook URL as a user-selectable target URL. If the backend allows users to supply a URL, the endpoint can be abused as an SSRF proxy or to exfiltrate data outside the organization. Accept an approved `recipientKey`/destination ID and resolve it internally to the webhook secret.

## 8. Protect Bot Tokens, User Tokens, and App-Level Tokens

A bot token can call APIs permitted by bot scopes. A user token acts on behalf of the authorized user and can broaden the impact to that user's data. An app-level token has different permissions and purposes, such as opening Socket Mode. Do not share a vague configuration variable like `SLACK_TOKEN` for all credential types.

Name configuration variables according to their purpose:

~~~text
SLACK_BOT_TOKEN
SLACK_USER_TOKEN
SLACK_APP_LEVEL_TOKEN
SLACK_SIGNING_SECRET
SLACK_OAUTH_CLIENT_SECRET
SLACK_INCOMING_WEBHOOK_URL
~~~

In multi-installation systems, there should not be only a single global `SLACK_BOT_TOKEN`. Use a token resolver based on app, tenant, team ID, and installation. When receiving a token, verify identity/workspace through the appropriate flow, such as `auth.test` for bot/user tokens when needed; do not call `auth.test` using a webhook URL or app-level token.

Do not pass tokens via query strings. Use the `Authorization` header as specified by the Slack SDK/API and let the HTTP client handle headers; do not log request headers. Do not forward a bot token to an upload URL host or any host outside the Slack API.

## 9. Protect the Signing Secret and Verify Inbound Requests

The Signing Secret is used to verify requests sent by Slack to Events API or Interactivity endpoints. The backend must keep this secret confidential and compute HMAC-SHA256 over the raw request body together with the timestamp in the format defined by Slack.

Verification procedure:

1. Read the intact raw body before parsing or deserializing.
2. Extract `X-Slack-Request-Timestamp` and `X-Slack-Signature`.
3. Reject requests missing headers, or with malformed or overly old timestamps.
4. Use a short time window, typically 5 minutes, to mitigate replay attacks.
5. Build the base string in the format `v0:{timestamp}:{raw_body}`.
6. Compute HMAC-SHA256 using the Signing Secret.
7. Compare signatures using a constant-time comparison.
8. Only parse the payload and execute business logic after the signature is valid.

Java example:

~~~java
public boolean verify(
        String signingSecret,
        String timestamp,
        String signature,
        byte[] rawBody,
        Clock clock) throws GeneralSecurityException {

    if (timestamp == null || signature == null || rawBody == null) {
        return false;
    }

    final long requestTime;
    try {
        requestTime = Long.parseLong(timestamp);
    } catch (NumberFormatException ex) {
        return false;
    }

    long now = clock.instant().getEpochSecond();
    if (requestTime < now - 300 || requestTime > now + 300) {
        return false;
    }

    String base = "v0:" + timestamp + ":"
        + new String(rawBody, StandardCharsets.UTF_8);

    Mac mac = Mac.getInstance("HmacSHA256");
    mac.init(new SecretKeySpec(
        signingSecret.getBytes(StandardCharsets.UTF_8),
        "HmacSHA256"
    ));

    byte[] digest = mac.doFinal(base.getBytes(StandardCharsets.UTF_8));
    String expected = "v0=" + HexFormat.of().formatHex(digest);

    return MessageDigest.isEqual(
        expected.getBytes(StandardCharsets.UTF_8),
        signature.getBytes(StandardCharsets.UTF_8)
    );
}
~~~

This example uses `HexFormat`, which requires Java 17 or higher. In production, handle configuration/crypto exceptions separately, enforce body size limits, synchronize clocks via NTP, and verify the correct app/installation after the signature validates. Do not parse JSON and re-serialize it before computing the signature because the raw body will have changed.

Socket Mode has its own WebSocket connection model and envelope ACK mechanism; do not mechanically apply the Request URL HTTP signature verification step to Socket Mode payloads. The app-level token protects opening the Socket Mode connection; bot/user tokens are still used for Web API calls according to their scopes.

## 10. Protect the OAuth Client Secret and OAuth Flow

The OAuth client secret belongs to the Slack app and is used on the backend during server-side OAuth steps according to Slack's supported flow. Do not send the client secret to browsers or frontend applications. The authorization code must be exchanged on the server and only after verifying that the callback belongs to an OAuth session initiated by the application.

A secure flow requires:

- Generating a random, unpredictable, short-lived `state` before redirecting the user to Slack.
- Storing `state` bound to the OAuth session or transaction; checking it once on callback return to prevent CSRF.
- Verifying that the redirect URI matches the registered configuration.
- Exchanging the authorization code only after `state` is validated.
- Sending the client secret from the backend to Slack over TLS; never logging the code, secret, or token.
- Checking the app ID, team/workspace, and installation details in the response.
- Storing the token in a secret manager or encrypted database.
- If the OAuth flow includes a refresh token, managing refreshes according to the enabled token rotation policy.

Do not treat `state` as a long-lived secret; it is a one-time nonce for the OAuth transaction. Do not include the access token in the redirect URL back to the frontend. If the frontend needs to know that installation has completed, the backend should only return a status or an internal session reference.

## 11. Manage OAuth Token Rotation and Refresh Tokens

If the Slack app enables token rotation, the access token and refresh token have separate lifecycles. The backend must use the refresh token flow supported by Slack and persist the new credentials. Do not assume a refresh token can be reused indefinitely or that an access token always remains long-lived.

A secure refresh workflow:

1. A worker checks whether an access token is nearing expiration or receives a policy-driven signal to refresh.
2. Claim a refresh lock for the installation so only one worker executes it.
3. Retrieve the current refresh token from the secret store.
4. Call the OAuth token endpoint over TLS with client ID, client secret, and refresh token according to Slack's flow.
5. Verify the response and installation/workspace.
6. Write the new access token, new refresh token, expiry, and version in a single atomic operation.
7. Only allow other workers to use the new credential after persistence succeeds.
8. If refresh fails, classify the error and require re-authorization when necessary.

If multiple workers concurrently refresh the same installation, a race condition can cause one worker to use a refresh token that has already been replaced. Use a distributed lock or version-based compare-and-set. Do not log full OAuth requests/responses; redaction must apply to both HTTP client loggers and tracing middleware.

## 12. Configure Spring Boot Without Exposing Secrets

Secrets can be bound from the environment or a secret manager using `@ConfigurationProperties`, but do not use Lombok `@Data` or a `record` whose automatic `toString` prints all sensitive fields.

Example configuration class with a redacted `toString`:

~~~java
@ConfigurationProperties(prefix = "integrations.slack")
public class SlackSecretProperties {
    private String botToken;
    private String signingSecret;
    private String oauthClientId;
    private String oauthClientSecret;

    public String getBotToken() {
        return botToken;
    }

    public void setBotToken(String botToken) {
        this.botToken = botToken;
    }

    public String getSigningSecret() {
        return signingSecret;
    }

    public void setSigningSecret(String signingSecret) {
        this.signingSecret = signingSecret;
    }

    public String getOauthClientId() {
        return oauthClientId;
    }

    public void setOauthClientId(String oauthClientId) {
        this.oauthClientId = oauthClientId;
    }

    public String getOauthClientSecret() {
        return oauthClientSecret;
    }

    public void setOauthClientSecret(String oauthClientSecret) {
        this.oauthClientSecret = oauthClientSecret;
    }

    @Override
    public String toString() {
        return "SlackSecretProperties[botToken=REDACTED,"
            + " signingSecret=REDACTED,"
            + " oauthClientId=" + oauthClientId
            + ", oauthClientSecret=REDACTED]";
    }
}
~~~

This example illustrates redaction; a real class must register configuration properties and validate required fields per profile. Do not serialize this configuration object to JSON or embed it in exceptions. If libraries or frameworks automatically introspect beans, restrict actuator endpoints and ensure config props are not publicly exposed.

## 13. Protect Secrets in Logs, Traces, and Monitoring

Many credential leaks come not from source code, but from request logs, debug traces, exceptions, or monitoring systems. An HTTP client logger might print the `Authorization` header; an exception might contain the full URL; a debug configuration might expose the entire environment.

Establish multi-layer redaction:

- Mask `Authorization`, `Cookie`, and any internal headers containing secrets.
- Redact webhook URLs, Signing Secrets, OAuth client secrets, access tokens, and refresh tokens.
- Do not log OAuth token exchange queries/bodies.
- Do not log `response_url`, `trigger_id`, or short-lived upload URLs.
- Do not record full interaction/event payloads if they contain personal data.
- Do not put secrets into metric labels, span attributes, or error-tracking breadcrumbs.
- Restrict log access permissions and set appropriate retention periods.
- Use credential reference IDs or internal fingerprints for correlation without exposing values.

Avoid enabling wire logging in production. When request investigation is needed, log the method, status, duration, Slack error code, team ID, installation ID, and notification ID; omit sensitive headers/bodies.

## 14. Protect the Destination Resolver and Prevent SSRF

Do not allow callers to pass arbitrary channel IDs, webhook URLs, or API endpoints without verification. An internal API such as `/send-to-slack?url=...` can be exploited to send data to an attacker-controlled endpoint or access the internal network.

Instead:

1. The caller provides a recipient key or destination ID.
2. The backend authenticates the tenant and caller permissions.
3. The destination resolver looks up an approved channel/webhook for the installation.
4. The credential resolver retrieves the corresponding secret.
5. The transport only calls fixed Slack endpoints or stored/controlled webhook URLs.
6. Record audit logs with the tenant, destination, and notification ID.

Do not construct URLs from user input. If supporting multiple Slack regions or special environments is required, use a configured and strictly controlled host allowlist. Do not follow arbitrary redirects when sending secret-bearing requests; do not forward `Authorization` headers across redirects to different hosts.

## 15. Protect Secrets in CI/CD and Deployment Environments

Secrets can be exposed in build logs, pipeline variables, artifacts, container images, or manifests.

- Do not pass secrets via build arguments that get baked into image layers.
- Use the CI/CD secret store and grant access only to jobs that need it.
- Do not print the environment or command lines containing tokens in pipelines.
- Do not include secret files in artifacts, caches, or source maps.
- Do not share the same secret across dev, staging, and production.
- Kubernetes Secrets must be protected with encryption at rest, strict RBAC, and restricted read permissions; base64 encoding itself is not encryption.
- Prefer external secret stores/workload identity when supported by the platform.
- Scan repositories and Git history to detect accidentally committed secrets.
- Block merges/deployments when a secret scanner detects a potentially real credential.

If a secret was ever committed, deleting the line in a new commit does not make the old credential safe. That value must be rotated/revoked and repository history handled according to organizational policy.

## 16. Zero-Downtime Secret Rotation

Each secret type has a different rotation procedure. Do not replace all secrets simultaneously unless necessary, because it becomes difficult to identify which component caused a failure.

| Secret | Rotation Action | Post-Rotation Verification |
| --- | --- | --- |
| Bot/user access token | Use OAuth/reinstallation or the token rotation flow per app configuration. | Verify the new token belongs to the right installation and can call required methods. |
| Refresh token | Use the refresh flow; persist the new token and version atomically. | Check that no worker is using the old token. |
| Incoming Webhook URL | Create/reissue the webhook via the Slack app process and update the secret reference. | Send a test message to a test channel and revoke the old URL when appropriate. |
| Signing Secret | Perform rotation via the mechanism Slack provides for apps and coordinate updating the backend verifier. | Verify signatures within the transition window supported by Slack. |
| OAuth client secret | Rotate via the app configuration page and current Slack flow. | Test OAuth exchange/refresh on a test installation. |
| App-level token | Generate or rotate the token via Socket Mode/app-level API configuration. | Verify the WebSocket reconnects and event ACKs work. |

A rotation plan typically includes creating a new version, granting workload permissions, deploying, verifying health/identity, shifting traffic, revoking the old version, and auditing. If Slack does not support an overlap period for a specific secret type, coordinate the change timing to avoid downtime; do not assume both old and new secrets are valid simultaneously.

## 17. Handling Leaked or Suspected-Leaked Secrets

When a secret is found in Git, logs, tickets, chat, or screenshots, treat the credential as compromised. Do not wait for evidence of unauthorized use before acting.

1. Identify the secret type, app, workspace, installation, and scope of impact.
2. Revoke or rotate the credential using the corresponding Slack mechanism.
3. Update the secret manager and deploy workloads using the new version.
4. Disable untrusted installations or webhooks if necessary.
5. Inspect audit logs and unusual Slack activity during the potentially affected timeframe.
6. Check logs, CI/CD, repositories, artifacts, and backups to determine the leak path.
7. Delete or restrict access to records containing the secret per internal procedures; remember that deleting logs does not replace rotation.
8. Document the incident, discovery timestamp, revocation actions, and post-remediation verification.

Do not paste the leaked secret back into a ticket to indicate which value leaked. Use a credential reference or safe fingerprint. Do not send incident notifications using the very webhook suspected of compromise.

## 18. Security Testing for Slack Integration

Tests should verify both how secrets are used and where secrets are forbidden from appearing:

- Source scan: no tokens, webhook URLs, Signing Secrets, or client secrets in the repository.
- Config test: dev/test profiles use separate credentials; production retrieves secrets from an approved provider.
- Log test: logs and exceptions do not contain secret values or `Authorization` headers.
- Signature test: valid signatures are accepted; invalid signatures, missing headers, and stale timestamps are rejected.
- Replay test: resending the same callback does not execute business logic twice.
- OAuth test: invalid/expired `state` is rejected; client secret does not appear in the frontend or redirect URL.
- Tenant isolation: tenant A cannot select tenant B's installation or webhook.
- Destination test: requests cannot pass arbitrary URLs to create SSRF.
- Rotation test: workloads pick up the new secret version and stop using the old version after cutover.
- Revocation test: a revoked token transitions the integration into a clear error state without infinite retries.
- Socket Mode test: the app-level token is only used for connection; the bot token is used for Web API calls per scope.

Use test Slack apps and workspaces. Do not test by revoking production tokens or putting real secrets into test fixtures.

## 19. Pre-Production Credential Protection Checklist

- [ ] Distinguished bot token, user token, app-level token, webhook URL, Signing Secret, and OAuth client secret.
- [ ] Each secret is granted only to the workloads that need it.
- [ ] OAuth scopes follow the principle of least privilege.
- [ ] No secrets exist in source code, Git, images, artifacts, or committed configuration files.
- [ ] Production secrets are retrieved from a secret manager or secure runtime provisioning mechanism.
- [ ] Database tokens are encrypted and encryption keys are managed separately.
- [ ] Installations are isolated by app, tenant, and workspace.
- [ ] Webhook URLs are treated as secrets and arbitrary URLs from callers are rejected.
- [ ] Signing Secret is used to verify HMAC over the raw body; timestamps are checked.
- [ ] OAuth client secret exists only on the backend; anti-CSRF `state` is verified.
- [ ] Refresh tokens are handled synchronously and new versions are persisted atomically.
- [ ] Logs, traces, metrics, and exceptions have redaction.
- [ ] CI/CD does not print environments or bake secrets into images.
- [ ] Plans exist for rotation, revocation, and secret-leak incident response.
- [ ] Tests cover tenant isolation, signatures, replay, SSRF, and secret leakage.

## 20. Key Principles to Remember

Bot tokens, user tokens, app-level tokens, Incoming Webhook URLs, Signing Secrets, and OAuth client secrets are distinct credentials. Place the right credential in the right flow: tokens call APIs, webhook URLs post messages to attached channels, Signing Secrets verify inbound requests, client secrets protect server-side OAuth, and app-level tokens open Socket Mode. Do not use token prefixes as an authorization mechanism and do not share a single `SLACK_TOKEN` variable for every secret type.

Store secrets in a secret manager or encrypted store, restrict read permissions by workload/installation, never hard-code, and never log them. Apply minimal OAuth scopes, verify signatures on the raw body, validate OAuth `state`, protect destination resolvers from arbitrary URLs, manage token rotation, and prepare revocation procedures for leaks. For multi-tenant Java/Spring systems, binding credentials to the correct app, workspace, and installation is just as important as keeping the secret value confidential.
