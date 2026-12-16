# OAuth v2, redirect URI, state, and the authorization code exchange

In the `SUPPORT_NOTIFICATION_SLACK` module, a Java/Spring application needs to install a Slack app into a workspace to obtain a bot token and send alerts via the Slack Web API. For a single internal workspace, the token can be preconfigured via a secret manager. When users across multiple workspaces install the same app themselves, the backend needs an OAuth installation flow so Slack can confirm permissions, return an authorization code, and allow the backend to exchange that code for the corresponding installation's credentials.

OAuth v2 consists of two main stages: redirecting the installer to Slack to grant permissions, then receiving the callback and exchanging the authorization code for a token on the backend. `redirect_uri` specifies where Slack sends the callback; `state` binds the callback to the initiated installation session and prevents CSRF. The backend persists the installation only after verifying the callback, successfully exchanging the code, and validating the workspace context.

## OAuth v2 flow overview

Key endpoints:

| Endpoint | Method | Role |
| --- | --- | --- |
| `https://slack.com/oauth/v2/authorize` | Browser GET navigation | Displays Slack's screen for the user to approve app installation and scopes |
| Registered Redirect URI | Slack redirects after user approves or denies | Backend receives `code`/`state` or OAuth error details |
| `https://slack.com/api/oauth.v2.access` | Backend sends POST | Exchanges the authorization code for an access token and installation metadata |

Workflow diagram:

```text
Administrator / app installer
          |
          | 1. Start installation
          v
Java/Spring application
  - generate random state
  - store state + session/tenant + expiry
          |
          | 2. Redirect to oauth/v2/authorize
          v
Slack OAuth
  - authenticate user
  - display workspace and scopes
  - user clicks Allow or Cancel
          |
          | 3. Redirect to redirect_uri
          |    code + state, or error + state
          v
Backend callback
  - verify and consume state once
  - check session/tenant
  - handle denial if present
          |
          | 4. POST oauth.v2.access
          |    client_id + client_secret + code + redirect_uri
          v
Slack OAuth API
          |
          | 5. access_token + scopes + team/enterprise context
          v
Backend
  - validate response
  - encrypt credentials
  - persist installation
  - activate routes after commit
```

The critical point is that the authorization code is exchanged on the backend. The browser must never receive `client_secret`, bot tokens, or refresh tokens. Do not treat the user returning to the redirect URI as proof of a successful installation; only a valid response from `oauth.v2.access` provides the credentials needed to create an installation.

## Preparing the Slack app before implementing OAuth

In the Slack API app configuration, you must:

1. Decide whether the app serves a single workspace or will be distributed for installation across multiple workspaces.
2. Declare exact OAuth Redirect URLs, for example `https://notify.example.com/integrations/slack/oauth/callback`.
3. Select the minimal bot scopes needed for actual features, such as `chat:write` to send messages.
4. Enable Incoming Webhooks or Event Subscriptions only if the product requires those features.
5. Store the Client ID and Client Secret in the backend's secret manager.
6. Configure app distribution/approval according to Slack and organization policies if the app will be installed outside the development workspace.

The Client ID is the app identifier and can appear in the authorize URL. The Client Secret is a confidential credential that only the backend is allowed to read. The Signing Secret is used to verify incoming Slack requests on the Events API/interactivity endpoints; it does not replace the Client Secret in the OAuth code exchange.

The scopes requested in the authorize URL must match the implemented features. `scope` is for bot scopes; `user_scope` is for user token scopes when acting on behalf of a user is genuinely required. Do not request user scopes just to send alerts with a bot token.

## `redirect_uri` must match the registered configuration

`redirect_uri` is the callback URL to which Slack redirects the browser after the user completes the permission screen. This URL must be registered in the Slack app and match the URL used in the OAuth flow exactly.

Example:

```text
https://notify.example.com/integrations/slack/oauth/callback
```

Even minor differences can cause the flow to fail:

- `http` versus `https`.
- Different hostname, subdomain, or port.
- Different callback path.
- Trailing `/` mismatch.
- Inconsistent URL encoding or normalization.

If you send `redirect_uri` in the authorize request, send the exact same value in the `oauth.v2.access` request. If omitted during authorize, Slack applies the configured redirect URL according to endpoint rules; to avoid ambiguity, the application should choose a single fixed, registered redirect URI and use it consistently across both steps.

Never take the redirect URI directly from a user-supplied query parameter. Use an allowlisted value from server configuration to prevent open redirects and avoid sending authorization codes to untrusted hosts. Production should use HTTPS with a valid certificate. Local development environments can use a separate registered redirect URI permitted by Slack; never use local URLs in production configuration.

## Generating a random `state` to prevent CSRF

`state` is a value generated by the application before redirecting the user to Slack. Slack returns that exact value in the callback so the backend can prove the callback belongs to a flow initiated by the application.

A secure `state` should be:

- Generated using a cryptographic random number generator, never timestamps, counters, or `Math.random()`.
- High entropy; for example, 32 random bytes encoded as unpadded URL-safe Base64.
- Short-lived, typically a few minutes depending on application policy.
- Single-use and consumed atomically.
- Bound to the authenticated login session and internal tenant.
- Free of access tokens, Client Secrets, personal data, or sensitive business data.

Java example:

```java
import java.security.SecureRandom;
import java.util.Base64;

public final class OAuthStateGenerator {
    private static final SecureRandom RANDOM = new SecureRandom();

    public String generate() {
        byte[] bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }
}
```

After generating the state, persist a server-side record before redirecting:

```text
state_hash       = SHA-256(state)
session_id       = login session initiating the install
tenant_id        = authenticated tenant
redirect_uri     = fixed callback URI
requested_scopes = selected bot scopes
expires_at       = expiration timestamp
status           = PENDING
```

You can store a hash of the state rather than the raw value to reduce impact if the state store is read without authorization. When the callback arrives, hash the received value and look up the matching record. The record must be checked for session/tenant binding, expiration, and unused status; the transition from `PENDING` to `CONSUMED` must be atomic so duplicate callbacks cannot be processed twice.

With multiple Spring Boot instances, the state store must use shared storage such as a database or Redis with TTL and atomic consumption. Do not store it only in one node's memory, as a load balancer may route the callback to a different node.

## Building a safe authorize URL

The Slack OAuth v2 authorize endpoint accepts parameters such as:

| Parameter | Meaning |
| --- | --- |
| `client_id` | Slack app Client ID |
| `scope` | Comma-separated list of bot scopes |
| `user_scope` | List of user scopes if the app genuinely needs them |
| `redirect_uri` | Registered callback URI used consistently when exchanging the code |
| `state` | Single-use random value generated by the backend |
| `team` | Optional parameter to suggest/preselect a workspace in some flows; not proof of tenant verification |

Do not construct query strings with manual string concatenation. Use a URI builder to encode values properly:

```java
String authorizeUrl = UriComponentsBuilder
    .fromUriString("https://slack.com/oauth/v2/authorize")
    .queryParam("client_id", slackOAuthProperties.clientId())
    .queryParam("scope", String.join(",", botScopes))
    .queryParam("redirect_uri", slackOAuthProperties.redirectUri())
    .queryParam("state", state)
    .build()
    .encode()
    .toUriString();
```

If using `user_scope`, add it as a separate parameter rather than mixing it into `scope`. Only include `team` when the product wants to suggest a workspace; the backend must still read the team/enterprise context from the verified OAuth response. Never trust a workspace ID from the authorize query string as a security constraint.

The controller can return a redirect:

```java
return ResponseEntity.status(HttpStatus.FOUND)
    .location(URI.create(authorizeUrl))
    .build();
```

Construct the URL exclusively from the fixed endpoint `https://slack.com/oauth/v2/authorize`. Never let external requests alter the host or scheme of the authorize endpoint. Do not log the full URL if it contains `state`; log an internal correlation ID instead.

## Receiving the callback: verify state before using the code

Slack redirects the browser back to the redirect URI. The callback may contain `code` and `state` when the user approves, or `error` and `state` when the user denies or the flow fails.

The backend must execute in order:

1. Verify the callback arrived at the exact registered HTTPS route.
2. Read `state` and look up the server-side state record.
3. Verify the state exists, has not expired, has not been used, and matches the session/tenant.
4. Consume the state once atomically.
5. If `error` is present, record that the user denied/canceled the flow and exit safely.
6. If `error` is absent, verify `code` is non-blank before calling the token exchange.
7. Never render the authorization code or token into HTML, subsequent redirect URLs, or logs.

Never exchange the code before verifying the state. If the state is invalid, expired, or already consumed, reject the callback and persist no credentials. If the user denies access, the backend should display a controlled message and allow starting a new flow; do not create an empty installation.

Condensed controller example:

```java
@GetMapping("/integrations/slack/oauth/callback")
public ResponseEntity<String> callback(
        @RequestParam String state,
        @RequestParam(required = false) String code,
        @RequestParam(required = false) String error,
        HttpSession session) {

    PendingOAuthState pending = stateStore.consumeOnce(
        state,
        session.getId(),
        clock.instant());

    if (error != null) {
        return ResponseEntity.badRequest().body("Slack authorization was not completed.");
    }

    if (code == null || code.isBlank()) {
        return ResponseEntity.badRequest().body("Missing authorization code.");
    }

    SlackOAuthInstallation result = oauthClient.exchange(
        code,
        pending.redirectUri());

    installationService.activate(pending.tenantId(), result);
    return ResponseEntity.ok("Slack workspace connected.");
}
```

`stateStore.consumeOnce` must verify the hash, expiration, session binding, and atomic state transition. In production implementations, also handle missing session cookies, duplicate callbacks, and Slack errors. The response to the browser should show only the connection status; never return the access token or full OAuth response.

## Exchanging the authorization code with `oauth.v2.access`

After verifying the callback, the backend sends a POST to `https://slack.com/api/oauth.v2.access`. Key parameters:

- `client_id`: the app's Client ID.
- `client_secret`: the Client Secret readable only by the backend.
- `code`: the authorization code received from the callback.
- `redirect_uri`: the exact callback URI used in the authorize request if the flow specified one.

Send the data as `application/x-www-form-urlencoded`. Never call this endpoint from browser JavaScript and never expose the Client Secret to the frontend.

Example with Spring `WebClient`:

```java
public SlackOAuthResponse exchange(String code, String redirectUri) {
    MultiValueMap<String, String> form = new LinkedMultiValueMap<>();
    form.add("client_id", properties.clientId());
    form.add("client_secret", properties.clientSecret());
    form.add("code", code);
    form.add("redirect_uri", redirectUri);

    SlackOAuthResponse response = webClient.post()
        .uri("https://slack.com/api/oauth.v2.access")
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .body(BodyInserters.fromFormData(form))
        .retrieve()
        .bodyToMono(SlackOAuthResponse.class)
        .block(Duration.ofSeconds(8));

    if (response == null || !response.ok()) {
        String error = response == null ? "empty_response" : response.error();
        throw new SlackOAuthException(error);
    }

    return response;
}
```

`SlackOAuthResponse` is an internal DTO that must map Slack's exact JSON field names, for example using `@JsonProperty("access_token")`, `@JsonProperty("bot_user_id")`, and `@JsonProperty("is_enterprise_install")`. The `WebClient` configuration must use normal TLS verification, finite timeouts, and never log request/response bodies containing credentials. `retrieve()` handles HTTP errors; after receiving the body, you must still check the `ok` field because the Slack Web API can return JSON representing a business/API error.

Do not infinitely retry an authorization code after a timeout. Codes are short-lived and used in the exchange step; if the request may have reached Slack but the response was lost, it is uncertain whether the code is still usable or a token was already issued. Mark the flow as exchange outcome unknown, handle it via a safe reconciliation process, or ask the user to start a new OAuth flow. Do not log the code for manual retries.

## Validating and interpreting the OAuth response

A successful OAuth v2 response may contain fields such as:

| Field | Purpose |
| --- | --- |
| `ok` | Result of the OAuth API call |
| `access_token` | Bot access token for the installation when issued |
| `token_type` | Token type |
| `scope` | Granted bot scopes |
| `bot_user_id` | Bot user ID in the installation |
| `app_id` | Installed Slack app |
| `team` | Team ID/name if the installation is bound to a specific workspace |
| `enterprise` | Enterprise ID/name if an Enterprise context is present |
| `is_enterprise_install` | Indicates an enterprise-level installation |
| `incoming_webhook` | Webhook details if requested by the app and granted by Slack |
| `authed_user` | User authorization details if the flow requested user scopes |
| token expiry/refresh fields | May appear when token rotation is enabled |

Do not assume `team` always has a value. With Enterprise Grid or org-wide installations, store `enterprise_id`, `team_id` if present, and `is_enterprise_install` from the actual response. Do not take the team ID from the `team` parameter on the authorize URL as a substitute for the data Slack returns.

Verify that:

- `ok` is `true`.
- `app_id` matches the app managed by the backend.
- The workspace/enterprise context matches the tenant and initiated flow.
- A bot token is present if the functionality requires the bot API.
- Granted scopes include all required permissions; store the actual granted scopes, not only the requested scopes.
- `incoming_webhook` is optional; store it only if the app needs it and the response contains valid data.
- If token rotation is enabled, store the expiry and refresh token according to the corresponding schema.

A successful OAuth flow does not mean the bot is automatically a member of every channel. Before sending, you still need to verify the channel ID and appropriate access/membership.

## Safely persisting the installation after code exchange

Persist the installation only after token exchange and validation succeed. A record may contain:

```text
installation_id
app_id
tenant_id
team_id (nullable for applicable enterprise installs)
enterprise_id (nullable)
is_enterprise_install
bot_user_id
bot_access_token_ciphertext
granted_scopes
webhook_url_ciphertext (if present)
token_expires_at / refresh_token_ciphertext (if rotation is enabled)
status = ACTIVE
credential_version
installed_at / updated_at
```

Encrypt tokens before storing them in the database using KMS or an encryption-at-rest mechanism with separate key management. Client Secrets, bot tokens, refresh tokens, and webhook URLs must never be logged, returned to the browser, or placed in exception messages. Restrict read access to the installation store by service role; only the sender and OAuth service need access to credentials.

When the callback succeeds but saving to the database fails, do not report that the connection is complete. Record the error with a correlation ID and without logging any token for diagnosis. Require reinstallation or execute a controlled recovery flow; never create an `ACTIVE` installation missing its credentials.

## Organizing OAuth layers in Spring Boot

Separate responsibilities to keep components testable:

| Component | Responsibility |
| --- | --- |
| `SlackOAuthController` | Initiates redirect and receives callback |
| `OAuthStateStore` | Stores state, session binding, tenant, expiry, and consumes once |
| `SlackOAuthClient` | Builds authorize URL and calls `oauth.v2.access` |
| `SlackOAuthProperties` | Client ID, Client Secret reference, redirect URI, and scopes |
| `SlackInstallationService` | Validates OAuth response, binds tenant, and persists installation |
| `SlackInstallationStore` | Reads/writes installations and encrypted credentials |
| `SlackClientProvider` | Provides `MethodsClient` per installation/credential version |

Example properties without hardcoded secret values:

```yaml
slack:
  oauth:
    client-id: ${SLACK_CLIENT_ID}
    client-secret: ${SLACK_CLIENT_SECRET}
    redirect-uri: https://notify.example.com/integrations/slack/oauth/callback
    bot-scopes:
      - chat:write
      - files:write
```

Only request `files:write` if the application actually uploads files. For other scopes, add them based on required features and review processes. In code, the Client Secret should be bound from a secret provider and have no getter serialized to administrative endpoints.

## Common OAuth errors

| Error / situation | Possible cause | Resolution |
| --- | --- | --- |
| `redirect_uri` mismatch | URI does not match registered value or differs between authorize and access | Compare scheme, host, port, path, and trailing slash; use one fixed property |
| `invalid_client_id` / client authentication failure | Wrong Client ID or Client Secret, or wrong app used | Check environment secrets/config; do not log credentials |
| `invalid_code` or expired/used code | Stale callback, code already exchanged, or code from another flow | Start a new flow; do not arbitrarily replay codes |
| `access_denied` | User declined permissions | Display canceled status; create no installation |
| Missing/expired state | Callback does not match a flow, session lost, or state TTL too short | Reject callback and allow restarting |
| State already consumed | Duplicate callback or request replay | Do not exchange the code a second time; return already-processed status |
| OAuth succeeded but missing scopes | App requested wrong scopes or installer did not grant expected permissions | Inspect granted scopes; require re-authorize/reinstall if needed |
| Missing `team` | Enterprise install or response without workspace context | Handle `enterprise` and `is_enterprise_install` per schema |
| Callback failed to save installation | Database or encryption service error | Do not report ACTIVE; log sanitized error and recover safely |

Do not display raw Slack errors or callback query strings to users if they may contain sensitive data. Log sanitized error codes, flow IDs, and correlation IDs.

## Protecting callbacks and preventing authorization code leaks

The authorization code appears in the callback's query string. Some access logs, reverse proxies, tracing agents, or analytics middleware may record full URLs. Configure redaction for the `code` and `state` query parameters across ingress, application logs, and tracing.

Additional measures:

- Accept callbacks only over HTTPS in production.
- Never place `code` or `state` in HTML pages, analytics, subsequent redirect URLs, or frontend logs.
- Use single-use state bound to an authenticated session/tenant.
- Configure session cookies with `Secure`, `HttpOnly`, and `SameSite` appropriate for the flow.
- Disallow post-install redirects to arbitrary URLs from query parameters; use a return path allowlist.
- Limit size and validate callback parameters.
- Do not enable broad CORS on the OAuth callback; it is a server-side browser redirect endpoint.
- Protect the Client Secret and signing secret in a secret manager.

If using a reverse proxy, ensure the proxy forwards the correct internal scheme/host and that the application still uses the registered public redirect URI rather than constructing URIs from an untrusted `Host` header.

## End-to-end OAuth v2 testing

Test success, denial, and forged callback scenarios:

| Scenario | Expected result |
| --- | --- |
| Start OAuth | Random state is stored before redirect |
| Authorize URL | Contains properly encoded client ID, bot scopes, redirect URI, and state |
| Redirect URI off by one character | Test catches configuration mismatch before deployment |
| Callback with valid state | State is consumed once and bound to the right session/tenant |
| Callback with wrong or expired state | Rejected; `oauth.v2.access` is not called |
| Callback with already-used state | Replay rejected; code is not exchanged a second time |
| User denies consent | Flow ends safely; no installation is created |
| Valid code | Backend POSTs form to `oauth.v2.access` and checks `ok` |
| Slack returns `ok=false` | No ACTIVE installation is saved |
| OAuth response has team context | Correct `team_id` and granted scopes are saved |
| Enterprise installation | `enterprise_id` and install flag saved from response; no forced team ID |
| OAuth response has Incoming Webhook | Encrypted URL and channel metadata saved if feature uses webhooks |
| Missing Client Secret | Flow fails safely without leaking secrets |
| Duplicate callback delivered | State consumed once and code processed once |
| Token exchange timeout | No blind retries; outcome flagged for handling or new flow required |
| Reverse proxy access logs | Do not record `code`, `state`, or tokens |

Unit tests mock `SlackOAuthClient`, the state store, and the installation store. Integration tests use a test Slack app/workspace to verify the real redirect URI, consent screen, callback, scopes, and token exchange. Never use production Client Secrets or tokens in tests.

## Implementation principles

- Use the OAuth v2 authorize endpoint and `oauth.v2.access` for the Slack app installation flow.
- Register the exact redirect URI and use the same value across both authorize and access steps.
- Generate `state` with `SecureRandom`, store it server-side, bind it to session/tenant, set a TTL, and consume it atomically once.
- Verify state before processing `code`; handle `error` when the user denies consent.
- Exchange the authorization code only on the backend via POST form; keep the Client Secret out of the browser.
- Verify `ok`, app ID, team/enterprise context, and actual granted scopes before creating an installation.
- Encrypt access tokens, refresh tokens, and webhook URLs; do not log callback queries or credentials.
- Handle duplicate callbacks, expired codes, exchange timeouts, and database failures as distinct states.
- Test OAuth with a test workspace and verify redaction in both proxy and application logs.

OAuth v2 establishes a trust boundary between the Slack workspace and the Java/Spring application. When the redirect URI is fixed, state is verified once, and the authorization code is exchanged only on the backend, the system can bind the right tenant to the installation, store credentials securely, and select the right token for subsequent Slack deliveries.
