# Access Tokens, Login Sessions, and Credential Lifecycles

> **Context:** Software Design / Software Architecture / System Architecture / Microservices  
> **Category:** Security  
> **Objective:** Clearly understand how a system authenticates users or services, issues and validates tokens, manages login sessions, renews, revokes, recovers credentials, and limits damage when credentials are exposed.

## 1. Why Distinguish Tokens, Sessions, and Credentials?

A user clicks **Log in** and receives permission to use the system. Behind that button sit at least three objects with distinct lifecycles:

1. **Credential (information used to prove identity):** password, passkey, application private key, OTP code, or another appropriate authentication factor. Credentials are used to **authenticate** an entity and are not necessarily sent on every request.
2. **Login session:** system state recording that a user has authenticated and may continue interacting under policy. A session may live on the server and be looked up via a session ID in a cookie, or be partially represented by tokens.
3. **Access token:** a bounded credential allowing a client to call a defined resource/API. A token conveys authorization context such as subject, issuer, audience, permissions, and validity window. A token is neither the original credential nor the entire login session.

For example: after authenticating via passkey, the browser holds an application session cookie; the backend calls the orders API using a short-lived access token. The user can stay logged in even after an old access token expires, because the session-holding component can issue or obtain a new token per policy.

Several easily confused terms:

| Component | Primary Purpose | Typically Stored By | Key Points to Watch |
|---|---|---|---|
| Password / passkey / service key | Prove identity or possession of a secret/key | Credential manager, device, vault, auth system | Must support change, locking, recovery |
| Session ID | Reference to server-side login state | Browser cookie; record in session store | ID must be unguessable, prevent fixation |
| Access token | Authorize calling a resource server within a specific scope | Client or BFF held for API calls | Usually short-lived, scoped by audience/scope |
| Refresh token | Obtain new access tokens per policy | Authorized client/BFF | High value; requires secure storage and replay protection |
| ID token (OpenID Connect) | Convey authentication outcome to OIDC client | OIDC client | Do not use instead of an access token to call APIs |
| API key | Identify/authenticate an application or integration per contract | Server or secret manager | Does not inherently represent a user or carry OAuth-like standard claims |
| CSRF token | Prevent cross-site request forgery from browsers where applicable | Client/server per CSRF mechanism | Not an access token or proof of identity |

**Authentication** answers "Who is being authenticated?". **Authorization** answers "Is this entity allowed to perform this action on this specific resource?". **Session management** answers "How does the system maintain and terminate authenticated state?".

An access token with a valid signature that lacks permission to view another customer's order must still be rejected at the authorization step.

## 2. Three Common Access Architectures

### 2.1. Browser Using a Backend Session (Server-Side Session)

~~~text
Browser                  Web App / BFF                Session Store
   | POST /login + auth proof          |                    |
   |---------------------------------->| Authenticate       |
   |                                   | Create new session |
   |                                   |------------------->|
   |<--- Set-Cookie: session=<opaque> --|                    |
   |                                   |                    |
   | GET /orders + Cookie              |                    |
   |---------------------------------->| Look up session    |
   |                                   |------------------->|
   |                                   | Check permissions  |
   |<----------------------------------| Return orders      |
~~~

The browser holds only an unguessable session ID in a cookie. The server can directly manage session state, authentication level, device, activity window, and validity. When the server retains access/refresh tokens to call other APIs, this is commonly called the **Backend for Frontend (BFF)** pattern or equivalent.

Benefits: reduces exposure of sensitive tokens to browser JavaScript; centralizes session revocation; fits traditional web apps and BFF-based applications. Trade-offs: requires a highly available session store, cookie/CSRF policies, and an appropriate scaling strategy.

### 2.2. OAuth/OIDC Client Using Access Tokens

~~~text
Browser/Mobile Client          Authorization Server          Resource API
       | /authorize + PKCE ---------->|                             |
       |<---- authorization code -----|                             |
       | code + PKCE verifier ------->|                             |
       |<---- access token -----------|                             |
       | Authorization: Bearer token ------------------------------->|
       |                                             Verify token   |
       |                                             + access rights|
       |<------------------------------------------------ result ---|
~~~

In **OAuth 2.0**, an access token is issued to access resources on behalf of a subject or under client permissions. User login/identification typically uses **OpenID Connect (OIDC)** atop OAuth, along with ID token verification and login flows.

For public clients such as mobile apps or SPAs, **Authorization Code Flow with PKCE** is the foundational choice. Never rely on a client secret embedded in browser/mobile code for security, as that secret can be extracted. Choose where to store refresh tokens based on client type, secret-storage capability, and identity provider policy.

### 2.3. Service-to-Service / Machine Identity

Service A calling Service B does not necessarily need a user session. It can use mTLS, OAuth client credentials, or an equivalent workload identity mechanism. Service access tokens must have **appropriate audience, scopes, and permissions**, never mistakenly bound to personal privileges.

If Service A acts on behalf of a user, explicitly design a **delegation / token exchange / on-behalf-of** flow where supported. Avoid forwarding a user's raw bearer token across every service when that token carries an overly broad audience or scope.

## 3. Authentication Lifecycle from a State Perspective

A typical lifecycle:

~~~text
Unauthenticated
    |
    | Verify credentials + MFA / risk policy
    v
Authenticated
    |
    | Create session / issue bounded token
    v
Active
    |   |                 |
    |   | Access token    | Sensitive action
    |   | expired         | → step-up / re-authentication
    |   v                 |
    | Controlled renewal  |
    |_____________________|
    |
    +--> Idle/absolute timeout reached --> Terminate session
    +--> User logs out -----------------> Revoke related state
    +--> Risk detected -----------------> Lock/revoke/require re-auth
    +--> Password or MFA changed -------> Evaluate session revocation
~~~

The lifecycle is more than "login succeeded" and "logout". Specify the events that change state, which component is responsible, and where each change takes effect. **Expiration**, **revocation**, **account disabling**, and **cookie deletion** are four distinct actions.

### 3.1. Credential Creation and Usage

For passwords, the server must never store plaintext passwords or use reversible encryption for verification. Store a **brute-force-resistant password hash** such as Argon2id with periodically reviewed parameters or an algorithm compliant with current policy; use a per-password salt and optionally a secret-store-managed pepper. On verification, validate using the matching hash function, rate-limit attempts, and monitor anomalies.

For passkeys/WebAuthn, the server verifies the challenge, origin/RP ID, signature, and related conditions; the private key stays inside the authenticator model and is never sent to the server. For MFA, distinguish device enrollment, second-factor verification, device removal, recovery codes, and phishing-resistant policies.

### 3.2. Session Establishment

After successful authentication, the server issues a **new session ID** with high entropy, ensuring any pre-authentication ID cannot continue in a privileged state. Rotating the session ID mitigates **session fixation**. Store the minimal required session record: user ID, issued time, last activity time, absolute expiry, revocation status, authentication level, and appropriate device metadata.

### 3.3. Token Issuance

The issuer determines claims, audience, permissions, lifetime, and signing/lookup mechanism. Resource servers must validate tokens against a **specific trust contract**, then enforce authorization by resource and action.

### 3.4. Renewal

When an access token expires, the client may request a new one using a valid refresh token, or a BFF may obtain an API token based on the session and corresponding OAuth flow. Renewal must enforce limits on total lifetime, risk, usage count, and revocation state. Sessions should not be extended indefinitely merely because a client keeps sending requests.

### 3.5. Termination and Revocation

Logout may clear client cookies, delete server session records, revoke related refresh tokens, and/or invalidate grants/tokens at the authorization server. An already-issued self-contained access token may continue to be accepted by some resource servers until expiry if there is no revocation lookup. Explicitly specify the **required immediacy of revocation**.

## 4. Access Tokens: Formats, Bounds, and Verification

### 4.1. Opaque Token or JWT?

An **opaque token** is a string carrying no business meaning for the recipient. The API must query a trusted system or **token introspection** endpoint to learn whether the token is active and what permissions it holds. Advantage: easier centralized state control; trade-off: added dependency on lookup availability, caching, and latency.

A **JWT** (JSON Web Token) normally consists of a header, payload, and signature in a compact format. JWTs allow resource servers to verify signed claims without calling the issuer on every request. Advantage: fewer lookups; trade-off: difficult to revoke immediately if all APIs rely solely on signature and expiry. A **signed JWT does not mean the payload is encrypted**: holders of the token can typically read its claims.

Do not judge a token as "more secure" merely because it is a JWT. Choose the format based on trust model, revocation requirements, lookup needs, number of consumers, and key management.

### 4.2. Key Claims in a JWT Access Token

Illustrative payload example, not a universal contract across all issuers:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "user-123",
  "aud": "orders-api",
  "exp": 1790000900,
  "iat": 1790000000,
  "nbf": 1790000000,
  "jti": "random-unique-token-id",
  "scope": "orders:read orders:create"
}
~~~

| Claim | Verification Role |
|---|---|
| `iss` (issuer) | Token was issued by the expected trusted issuer |
| `aud` (audience) | Token was issued **specifically for this API** |
| `exp` (expiration) | Token has not expired |
| `nbf` (not before) | Not used before the permitted start time |
| `iat` (issued at) | Issuance time, usable for token age policies |
| `sub` (subject) | Subject represented by the token |
| `scope`/`permissions` | Scope of permissions granted for this access |
| `jti` | Token identifier used for tracking or stateful revocation policies |

Specific claims depend on the issuer contract and token profile in use. A JWT with a completely valid signature yet `aud=payments-api` must not be accepted by the Orders API as its own access token. An ID token whose `aud` targets an OIDC client must likewise never be accepted as an access token for Orders.

### 4.3. Access Token Verification Chain

~~~text
Request to Orders API
    |
    +-- Token present in expected location and format?
    +-- Signature / MAC valid under an allowed algorithm?
    +-- Verification key belongs to a configured trusted issuer?
    +-- iss, aud, exp, nbf, and required claims valid?
    +-- Token active, not revoked or blocked by policy?
    +-- Scope / role permits calling this endpoint?
    +-- User/tenant permitted to act on this specific order?
    |
    +-- If all pass → execute business logic
~~~

Pin/allowlist algorithms appropriate to the issuer and library; never accept algorithms dictated arbitrarily by an unverified token. Never fetch keys from an arbitrary URL inside a JWT header. When selecting keys by key ID (`kid`), pick only from keys belonging to the configured trusted issuer. Cache public keys per policy with refresh capability when the issuer rotates keys; never skip signature verification just because the key endpoint is temporarily unreachable.

Distinguish **API-level permissions** from **object-specific permissions**. Scope `"orders:read"` is insufficient to conclude `user-123` can view an order belonging to `user-456`. Final decisions must rely on ownership, tenant, policy, and business state.

### 4.4. Tokens Are Bearer Credentials

Bearer tokens follow the principle that whoever holds the token can typically use it within its bounds. Therefore:

- Transmit tokens over authenticated HTTPS/TLS connections.
- For HTTP APIs, typically pass access tokens in the `Authorization` header with the `Bearer` scheme; avoid placing them in URL query strings, as URLs easily appear in logs, browser history, `Referer` headers, and observability tools.
- Never write raw access/refresh tokens into application logs, exceptions, tracing attributes, analytics, or support tickets.
- Grant only minimal audience/scopes and appropriate lifetimes.
- For high-risk cases, consider sender-constrained tokens such as DPoP or mTLS-bound tokens as supported by client and server. They reduce replay risk when only the token string leaks, though they still have limitations and require proper proof/binding verification.

## 5. Browser Sessions: Cookies, Timeouts, and Protective Boundaries

### 5.1. Secure Session Cookies

Illustrative header example:

~~~http
Set-Cookie: __Host-session=<random-opaque-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Meaning of attributes:

- **Secure:** cookie is sent only over secure connections per browser rules; the application must still enforce HTTPS and appropriate TLS/HSTS policies.
- **HttpOnly:** JavaScript on the page cannot read this cookie directly. It does not completely stop XSS from performing actions under the user's authority.
- **SameSite:** limits certain cross-site cookie transmissions. Choosing `Lax`/`Strict`/`None` must fit login/redirect requirements; **SameSite does not replace CSRF evaluation**.
- **Path=/:** valid cookie path.
- **`__Host-` prefix:** supporting browsers enforce constraints such as `Secure`, `Path=/`, and no `Domain`; helps reduce cookie-scoping mistakes.

Do not set `Domain` wider than necessary and never place session IDs in query strings. If cross-site cookies are required (e.g., certain integrations), cookie settings and CSRF defenses must be carefully engineered; do not copy the sample cookie above blindly into every context.

### 5.2. CSRF vs. XSS

**CSRF:** the browser automatically sends cookies when another site triggers a request, causing the application to receive an unintended state-changing action. Mitigate with CSRF tokens, `SameSite`, appropriate `Origin`/`Referer` verification, and endpoint policies; never treat CORS as an authorization system.

**XSS:** malicious script running inside the page origin can invoke APIs as the app itself, read authorized responses, and act under the user's privileges. `HttpOnly` reduces direct cookie theft, yet XSS must still be prevented at the source: output encoding, avoiding dangerous DOM sinks, enforcing CSP, and controlling dependencies.

### 5.3. Idle Timeout and Absolute Timeout

Two timeouts serve two different purposes:

| Type | Meaning | Common Mechanism |
|---|---|---|
| Idle timeout | Ends session after a period with no qualifying activity | Track `lastActivity` per policy with bounded updates |
| Absolute timeout | Ends session after a maximum duration since creation, regardless of activity | `createdAt + maxLifetime` |
| Re-authentication / step-up | Demands fresh auth or stronger factor for sensitive actions | Compare auth time and auth level against action requirements |

For example, a session with a 20-minute idle timeout and 12-hour absolute timeout is an **illustrative configuration**, not a universal default for every application. Financial apps, admin portals, internal tools, and consumer services have different risk profiles. Server clocks must be authoritative; never trust timestamps sent by browsers.

Do not extend the idle timestamp on every background poll or health check if doing so prevents users from ever timing out. Qualifying "activity" must be intentional.

### 5.4. Session Fixation and Multi-Device Logins

After login or privilege elevation, generate a new session ID and attach the new authenticated state to it. When logging out of one device, you may invalidate only that session; when "logging out of all devices", the system must locate and revoke all associated sessions/refresh tokens per contract.

Sessions need a stable server-side identifier to track activity. Storing device/login records for user self-management can be useful, but avoid invasive fingerprinting and unnecessary data exposure.

## 6. Refresh Tokens: Renewal and Replay Protection

Refresh tokens allow clients to obtain new access tokens repeatedly without re-entering credentials. Because of their longer lifetime and high value, refresh tokens require stronger protection than typical access tokens.

### 6.1. Issuance and Storage Policies

- Issue only to clients and flows that genuinely need renewal capability.
- Use secure storage suited to the client type, such as a BFF/server vault or OS secure storage on mobile; avoid storing refresh tokens in JavaScript-accessible storage when a server-side option is feasible.
- Bind refresh tokens to the client/grant and appropriate security conditions.
- Enforce maximum lifetime, idle expiry, and revocation events based on risk.
- Never log token values; for stateful lookup tokens, store a **hash or secure lookup identifier** to reduce impact if the DB is read.

### 6.2. Refresh Token Rotation

The rotation pattern issues a **new** refresh token whenever a valid **old** refresh token is used, invalidating the old one. This helps detect unauthorized reuse of a prior token.

~~~text
Client             Authorization Server               Token Store
  | RT-1 + grant ---------->|                               |
  |                         | Check RT-1 is still active    |
  |                         |------------------------------>|
  |                         | Mark RT-1 consumed            |
  |                         | Create RT-2 in same transaction
  |<----- AT-2 + RT-2 ------|                               |
  |
  | RT-1 reused ----------->|                               |
  |                         | Detect reuse; apply policy    |
  |<--- Reject / revoke ----| for token family / grant      |
~~~

**Critical requirement:** the "check and mark consumed" step must be atomic. If two concurrent refresh requests both read `RT-1` as active and both receive new tokens, rotation loses its protection.

Pseudocode for a store supporting transactions or compare-and-swap:

~~~text
begin transaction
  record = lookup_by_hash(hash(presented_refresh_token))

  require record.active
  require not record.expired
  require record.client_id == authenticated_client
  require record.grant still valid

  mark record as consumed atomically
  create successor refresh token record with same family/grant
  issue bounded access token
commit

return new access token + new refresh token
~~~

This is a logical model, not complete identity-provider code. In production, safely handle network timeouts after server commit where the client never receives `RT-2`, concurrent refresh races across browser tabs, and reuse-detection policies. One option is having the client/BFF implement **single-flight refresh** so a single session does not fire concurrent refreshes. Avoid treating every benign client race as an intrusion and locking out legitimate users without policy design.

### 6.3. Token Families and Reuse Detection

Successive refresh tokens belonging to one authorization session can be linked in a **token family**. If an already-consumed RT is presented again, the issuer can reject it and revoke the token family to limit exposure if an attacker holds a copy. Exact behavior must follow the issuer contract and UX goals: reuse does not always prove which party is the attacker, yet it is always a signal requiring action.

Some architectures use sender-constrained refresh tokens as an alternative or complement to rotation. No single recipe fits every client.

## 7. Credential and Secret Lifecycles

Protecting login sessions requires managing both **primary credentials** and the secrets/keys used to issue and verify tokens.

### 7.1. Creation and Enrollment

For user accounts, verify ownership of contact channels per product requirements, protect registration flows against abuse, and initialize passwords/passkeys/MFA via proper protocols. For machines/services, provision workload identities or secrets scoped to the exact service, environment, and permission set.

Never embed long-lived shared secrets in source code, container images, mobile apps, or JavaScript bundles. Place secrets in a secret manager/KMS or appropriate workload identity system.

### 7.2. Storage and Usage

- **Passwords:** store using proper password hashing, never plaintext.
- **API keys and stateful refresh tokens:** reduce DB breach impact by storing secure identifiers/hashes; return raw values only on creation or under controlled contracts.
- **Private signing keys:** store in KMS/HSM or key management systems with access control, auditing, and rotation.
- **MFA recovery codes:** issue independent random strings, show once when appropriate, and store non-reversible verifiers.
- **Passkeys:** manage public-key credentials and verification metadata, and support revoking registered credentials.

### 7.3. Change, Rotation, and Recovery

**Rotation** issues a new value, transitions systems to the new value, and disables the old value in due course. Support an overlap window when consumers still hold old keys, while keeping that window bounded.

**Password reset / account recovery** needs independent verification, sufficiently random single-use short-lived tokens, and protection against leaking reset tokens in logs or open redirects. After a reset, evaluate revoking existing sessions/refresh tokens and requiring MFA/step-up based on risk. Never allow guessable security questions to bypass MFA.

**Email change / MFA enrollment** are also sensitive actions: require re-authentication or step-up, notify the account owner per policy, and prevent a hijacked session from silently altering recovery channels.

### 7.4. Revocation Upon Suspected Exposure

A secret exposure response plan should include: scoping impact, blocking credential usage, issuing new keys/secrets, updating consumers, revoking related tokens/grants, inspecting logs for unauthorized access, and notifying stakeholders per policy. **Changing a password alone may not invalidate active access tokens or sessions** unless the architecture ties password changes to session/token state.

### 7.5. Deletion and End-of-Life

When a user closes an account or a service is decommissioned, disable associated credentials, sessions, refresh tokens, API keys, and permissions. Delete personal data and logs per retention policies; do not keep secret tokens indefinitely merely for "debugging".

## 8. Logout and Token Revocation in Distributed Systems

From a user's perspective, "Log out" usually means: **this device can no longer continue accessing with its prior logged-in state**. Meeting this expectation requires components to agree on revocation scope.

| Component | What Should Happen on Logout? | Limitations to Know |
|---|---|---|
| Browser | Clear session cookie with matching Path/Domain and client-managed tokens | Client-side deletion alone does not block an already-copied token |
| BFF / Session Store | Destroy session record or mark revoked | May need propagation across replicas/caches |
| Authorization Server | Revoke relevant refresh tokens/grants and update state | Depends on issuer capabilities |
| Resource API | Reject new requests once revocation takes effect | Self-contained JWTs may remain valid until `exp` |
| Audit/monitoring | Record logout/forced revocation events without exposing secrets | Do not rely on auditing as an access-blocking control |

**Immediate access token revocation** may require token introspection, `jti` denylists, version/session epochs, or stateful verification when APIs receive requests. These mechanisms add network/cache or state lookups and raise consistency challenges if revocation state propagates slowly. Short-lived access tokens shrink the exposure window, but do not satisfy immediate revocation if business rules demand it.

Specify the maximum allowed revocation propagation delay per service. For example, "logout all devices must block new access within 30 seconds" is verifiable; "logout must be secure" is too vague to implement.

### 8.1. Cache and Clock Issues

Resource servers caching introspection results may continue treating a token as active after the issuer revoked it. With a 60-second cache TTL, that forms part of the revocation delay unless explicit invalidation is built. Similarly, JWT validators permit small clock skew for clock drift, yet overly large skew unintentionally widens the acceptance window for expired tokens.

### 8.2. Connectivity Loss to the Identity Authority

If a resource server cannot fetch public keys or an introspection response:

- With cached keys that remain valid under trust policy, JWT verification can continue per policy.
- For opaque tokens requiring lookup whose status cannot be determined, never assume active by default.
- For sensitive paths, choose appropriate fail-closed behavior. For lower-risk data, any degraded mode must be intentionally pre-designed rather than silently skipping authentication.

## 9. Security Boundaries in Microservices

~~~text
                  +---------------------------+
Browser / Mobile -> API Gateway / BFF         |
                  |  Connection protection, routing
                  +---------------------------+
                          |
            +-------------+--------------+
            |                            |
            v                            v
       Orders API                    Profile API
       - verify token               - verify token
       - verify audience            - verify audience
       - verify scope               - verify scope
       - verify owner/tenant        - verify owner/tenant
            |                            |
            v                            v
      Order Database                Profile Database
~~~

The gateway can reject unauthenticated requests and reduce bad traffic, yet **downstream services must still enforce trust boundaries**. If Orders API can be called internally by other services, trusting a client-supplied `X-User-Id` header alone is dangerous. If identity headers are used, the gateway must strip client headers, re-assert values from verified context, and protect internal channels; downstream services must verify a trusted caller.

### 9.1. Audience and Least Privilege

An access token intended for Billing API should not be accepted at Orders API. On service-to-service paths, request permissions and audience specific to the receiving service. Never issue one "super token" carrying all scopes for every microservice merely to simplify integration.

Token exchange or delegation grants allow issuing secondary tokens scoped to the exact target service when supported. Effective execution rights must be bounded by user permissions, service permissions, and business policy.

### 9.2. Tenant Isolation and Resource Objects

Enforce tenant/owner checks when accessing records, object storage, events, and caches. If a user in Tenant A holds scope `orders:read` yet an API fetches orders by ID without a tenant boundary, **broken object-level authorization** occurs despite a valid token.

An application pattern: repository queries include both order ID and verified tenant ID; never trust a `tenantId` self-declared in the request body unless bound to verified identity/authorization.

### 9.3. Avoiding Unnecessary Synchronous Dependencies

When every request queries the authorization server across multiple hops, the identity service can become a bottleneck. Bounded public-key caching, local token validation, risk-tuned introspection caching, and HA session stores balance availability with revocation requirements. Never optimize availability by disabling issuer, audience, signature, or sensitive permission checks.

### 9.4. The Session Store as a Failure Domain

Stateful session systems should protect session stores with access control, replication/HA, backups, TTLs, and failure handling. If a single Redis cluster holds sessions for an entire site and goes down, the blast radius may encompass all logged-in users. Separate general caching from security session state or partition by workload when reliability targets require it.

## 10. Choosing Where to Store Tokens by Client Type

| Client | Commonly Suitable Approach | Key Risks |
|---|---|---|
| Web with BFF | Browser holds `HttpOnly` session cookie; BFF holds tokens server-side | CSRF, XSS executing actions, session store availability |
| SPA calling API directly | Authorization Code + PKCE; design token storage and lifecycle per threat model | XSS and token theft in JS environment |
| Native mobile | Authorization Code + PKCE, system browser when appropriate, OS secure storage | Lost device, malicious apps, backup/debug leaks |
| Backend integration | Workload identity, OAuth client credentials, mTLS, or managed secrets | Private key/client secret leakage, over-broad permissions |
| CLI / input-constrained device | Issuer-supported flow such as device authorization or equivalent | Phishing, spoofed verification URIs, tokens saved on shared machines |

Do not treat `localStorage` or `sessionStorage` as a "secret vault", because any JavaScript running in the origin can read them. `HttpOnly` cookies reduce direct JS reads, yet browsers attach cookies automatically on matching requests, requiring CSRF and XSS defenses. There is no universal token storage choice; start from your threat model and client control boundaries.

## 11. HTTP Status Codes and Error Handling in APIs

Common conventions:

- **401 Unauthorized:** request lacks valid credentials or token is expired/unverifiable. May include an appropriate challenge header for Bearer APIs.
- **403 Forbidden:** caller is authenticated but lacks permission for the operation/resource.
- **429 Too Many Requests:** rate limit or anti-abuse policy exceeded; response may include retry guidance.
- **5xx:** infrastructure/execution errors. Do not turn every auth error into 500 or fail open silently.

Avoid leaking internal details such as secrets, stack traces, token values, or account existence on flows exposed to user enumeration. User-facing error messages should be helpful without giving signals to attackers.

### Example Order Authorization Check in an API

~~~text
GET /orders/ord-456
Authorization: Bearer <access-token>

1. Verify TLS and token validity for orders-api.
2. Extract subject and tenant from verified context.
3. Verify orders:read permission.
4. Load order by order ID + tenant boundary from trusted data.
5. Verify owner / business policy and resource state.
6. Return field-filtered response per permissions, or appropriate error.
~~~

Do not use "token was verified at the gateway" as an excuse to skip steps 3–5 in the business API.

## 12. Common Attacks and Defenses

| Risk | Mistake Leading to Risk | Mitigations |
|---|---|---|
| Token leaked in logs/URLs | Logging `Authorization` header or placing access tokens in query strings | Redaction, HTTPS, strip tokens from logs/traces |
| Session hijacking | Stolen session ID, no timeout/revocation | Secure cookies, session limits, risk detection, re-auth |
| Session fixation | Reusing pre-login session ID after login | Regenerate session ID upon authentication |
| CSRF | Browser auto-sends cookies, state-changing endpoints lack protection | CSRF tokens, `SameSite`, appropriate `Origin` checks |
| XSS | Unsafe HTML/JS rendering | Output encoding, avoid dangerous sinks, CSP, dependency control |
| Token replay | Bearer token copied and used elsewhere | Short-lived tokens, rotation/revocation, sender-constraining where suitable |
| Refresh token reuse | Old RT still works or concurrent refreshes are non-atomic | Atomic rotation, reuse detection, single-flight refresh |
| JWT algorithm/key confusion | Trusting algorithm or key source declared by the token | Algorithm allowlist, issuer-bound JWKS, signature verification |
| Token mix-up / wrong audience | API accepts token issued for another client/API | Verify issuer, audience, token type, and claim contract |
| Broken object authorization | Checking only scope while ignoring owner/tenant | Resource-level policy, tenant-bounded queries |
| Credential stuffing | Bulk testing of leaked passwords | Rate limits/risk controls, MFA/passkeys, anomaly monitoring |
| Recovery abuse | Weak reset/MFA recovery flows | Single-use tokens, appropriate proofing, notifications, step-up |
| Secret/key leakage | Keys stored in repos, images, frontend | Secret manager/KMS, least privilege, rotation, audit |
| Overly long token lifetime | Token stays valid long after leak | Risk-based TTL, revocation, monitoring, narrow scopes |

No single mechanism replaces the other layers. For example, PKCE protects parts of the authorization code flow, yet does not render a leaked access token harmless in client runtime.

## 13. Designing Lifetime and Revocation Policies

Instead of copying fixed numbers, pose concrete requirements:

1. **How sensitive are the data and actions?** Reading public data, viewing profiles, transferring money, and changing MFA may require different assurance levels.
2. **Can the client keep secrets?** Browser JS, mobile, BFF, and backends present different attack surfaces.
3. **For how long can a leaked token cause harm?** Access token TTL and revocation rules must match risk limits.
4. **How long can a session live?** Specify idle and absolute timeouts, "remember me" policies, and shared-device risks.
5. **How quickly must revocation take effect?** Immediately, within seconds, or upon access token expiry? Each option affects caching, API latency, and availability.
6. **Is re-authentication required for sensitive steps?** Require re-auth for password changes, adding MFA factors, large payments, or bulk exports per policy.
7. **Can users manage their devices?** Allow viewing active sessions and logging out one or all sessions if required by the product.
8. **Does the system behave safely if the issuer/session store fails?** Choose fail-closed behavior, safe caching, and tested recovery strategies.

### Illustrative Policy Example

Consider a retail web app using a browser with a BFF:

- Web sessions use `HttpOnly` + `Secure` cookies; server-side records enforce idle and absolute timeouts.
- Access tokens calling Orders API have short lifetimes, audience set to Orders API, and scopes limited to needed operations.
- BFF stores refresh tokens server-side if issued, applying rotation and single-flight refresh protection.
- On logout, BFF destroys the session and revokes related credentials/tokens per contract.
- Changing email, password, or MFA requires step-up auth and evaluates revoking other sessions.
- If Recommendations API fails, secondary feature fallback may be acceptable; if identity state cannot be verified, never bypass authorization for Orders/Payment.

This is **one architectural example**, not a universal rule. Actual lifetimes and revocation methods must be validated against threat models, SLOs, regulatory requirements, and Identity Provider capabilities.

## 14. Observability and Operations

### 14.1. Recommended Signals

| Signal | Operational Meaning |
|---|---|
| Login success/failure rate by reason | Detect auth bugs or password-guessing spikes |
| MFA challenge, step-up, recovery frequency | Monitor usability and risk |
| 401/403 by endpoint and tenant | Detect token errors, permission issues, or config changes |
| Refresh success/failure, token reuse detection | Detect rotation bugs, races, or suspected token theft |
| Active/revoked/expired sessions | Verify logout and lifecycle policy enforcement |
| Issuer/JWKS/introspection latency and error rate | Detect slow or failing auth dependencies |
| Token validation rejections by `iss`/`aud`/`exp`/signature | Detect integration errors or mis-targeted tokens |
| Key rotation progress | Ensure new keys are adopted and old keys age out safely |
| Revocation propagation delay | Verify effective enforcement time across APIs |
| Rate-limited requests and anomalies per client | Detect abuse and credential stuffing |

Never place raw tokens, passwords, OTPs, refresh tokens, or secrets into metric labels or logs. For correlation, use request IDs, internal session record IDs, or transformed/access-restricted IDs rather than bearer credentials.

### 14.2. Incident Investigation Questions

- Did the failure originate in the identity provider, BFF, session store, gateway, or business API?
- How many sessions/accounts/tenants were affected, and during which window?
- Did tokens fail due to wrong issuer/audience, expiration, not-before, invalid signature, or revoked state?
- Did key rotation leave APIs caching stale JWKS too long?
- Was there a mass concurrent refresh spike, retry storm, or anomalous traffic saturating the issuer?
- Did logout/forced revocation take effect across all services?
- Did any sensitive data or tokens accidentally appear in logs, traces, or URLs?

A system with a high login success rate can still harbor broken object authorization; track authentication and authorization metrics separately.

## 15. Testing Token and Session Lifecycles

| Scenario | Expected Outcome |
|---|---|
| Access token with valid issuer but wrong audience | API rejects |
| Expired JWT or invalid signature | API rejects, never silently ignores |
| ID token sent in place of access token | Resource API rejects per contract |
| Valid token accessing another tenant's order | API rejects at authorization layer |
| Pre-login session ID reused after login | Does not inherit authenticated session |
| Browser cookie missing a required security flag | Caught by tests/deployment checks |
| Idle or absolute timeout exceeded | Session expires per policy |
| User logs out of one device | That session is blocked; others behave per contract |
| User logs out of all devices | All related sessions/refresh tokens are revoked |
| Old refresh token reused | Rejected; reuse policy triggers and emits investigation signal |
| Two tabs refresh concurrently | Client handles race cleanly without minting multiple valid chains from the same consumed RT |
| Password change / account recovery | Step-up and session revocation rules execute |
| Authorization Server temporarily unavailable | Security and availability behavior matches design |
| JWT signed with old key after key rotation | Accepted/rejected according to controlled rotation window |
| Client-supplied identity header | Not trusted as user identity |
| Access token appearing in logs/tracing | Redaction check detects and blocks |

Testing should include **race conditions**, multi-instance distribution, slight clock skew, network outages, and recovery. Testing login/logout on a single local process does not cover the full lifecycle.

### Self-Analysis Scenario

An SPA stores refresh tokens in `localStorage`, with 30-minute access tokens. Three microservices APIs accept any JWT validly signed by the issuer without checking audience; logout only clears `localStorage`. Users can view data by order ID without the API checking tenant.

Identify:

1. What risks arise from storing refresh tokens there and from potential XSS?
2. Why is a valid signature insufficient for an API to accept a token?
3. What can still happen after logout if a token was copied?
4. Why is a token carrying scope `"orders:read"` insufficient to protect another tenant's orders?
5. If redesigned with a BFF, server-side sessions, issuer-bound validation, audiences, and a revocation policy, which component owns each decision?

**Hint:** risks include token theft, token confusion/wrong audience, ineffective revocation, and broken object-level authorization. Address each at the proper trust boundary: client storage, session management, issuer/resource server validation, and business authorization.

## 16. System Design Checklist

Before shipping login/token mechanisms to production, the engineering team should clearly define:

- **Subjects:** human users, machines, applications, or delegated actors?
- **Identity sources:** which issuers are trusted, which auth protocols are used, and whether MFA/step-up applies?
- **Token types:** what roles do session IDs, JWT/opaque access tokens, refresh tokens, and ID tokens play, and who may hold each?
- **Verification rules:** signature/key, issuer, audience, lifetime, revocation state, permissions, and resource object checks.
- **Storage boundaries:** cookies, server stores, OS secure storage, vaults/KMS; can tokens leak into browser JS, URLs, or logs?
- **Lifetimes:** idle/absolute session timeouts, access token TTL, refresh lifetime, key rotation overlap, and re-authentication intervals.
- **Renewal:** refresh rotation, atomicity, reuse detection, and concurrent refresh handling.
- **Revocation:** per-device/all-device logout, credential resets, account locks, compromise response, propagation SLAs.
- **Authorization:** tenant/record-level permission checks, not merely coarse roles/scopes.
- **Availability:** session store, JWKS, introspection, issuer outages; fail-closed behavior and recovery.
- **Observability:** metrics, audits, anomaly detection, redaction; never store secrets.
- **Testing:** happy paths, expiry, wrong audience, token replay, concurrency, logout, recovery, and key rotation.

## 17. Key Takeaways

1. **Credentials, login sessions, and access tokens are three distinct concepts.** Authenticating identity, maintaining sessions, and authorizing resource access each require their own policies and lifecycles.
2. **A valid token does not automatically prove permission on a specific resource.** APIs must check issuer, audience, timestamps, signature, scopes, and record/tenant-level authorization.
3. **Access tokens and refresh tokens carry different risk profiles.** Refresh tokens need especially strong storage, controlled renewal, and replay/rotation protection.
4. **Logout must have an explicit revocation contract.** Clearing tokens on the client does not invalidate copies already obtained by another party.
5. **Session protection requires defense in depth:** secure cookies, CSRF/XSS controls, session rotation, timeouts, re-authentication, secret management, and observability.
6. **In microservices, gateway authentication does not replace service authorization.** Audience checks, tenant boundaries, and object-level permissions are mandatory enforcement boundaries.
7. **Design the lifecycle from the start:** issuance, storage, usage, renewal, rotation, revocation, expiration, recovery, and exposure handling all directly determine system security and availability.