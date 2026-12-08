# User Authentication and Distinguishing OAuth 2.0 from OpenID Connect

> **Topic:** Software Architecture · Microservices · Security  
> **Focus:** Determining who is logged in, who is allowed to call APIs, and why OAuth 2.0 is not synonymous with OpenID Connect (OIDC). From there, designing consistent authentication and authorization across an API Gateway and multiple microservices.

## 1. Problem Statement: "Who Is the User?" and "What Are They Allowed to Do?" Are Two Different Questions

A microservices system may include Account Service, Order Service, Inventory Service, and Payment Service. A user logs in once in the web UI, yet their requests traverse multiple services. A security design must solve at least two problems:

- **Authentication:** Determining who an entity (user or service) is and the level of confidence in that verification. For example: Alice logs in via an identity provider and the application receives trustworthy evidence of Alice's identity.
- **Authorization:** Deciding whether an identified entity is permitted to perform a specific action on a specific resource. For example: Alice can view her own orders but cannot view Bob's orders, even though both are validly logged in.

These two concerns are related but do not replace each other. **Being logged in does not mean access to every API.** Possessing a valid access token also does not automatically prove the application authenticated a user via a login protocol.

In practice, further distinctions are needed:

- **Identity:** A stable identity trusted by the system, such as the pair **issuer + subject**.
- **Session:** A login session between a browser and an application, typically represented by a secure cookie or equivalent mechanism.
- **Permission:** Rules specifying what may be done, on which resource, and under which context.
- **Credential/token:** Technical proof used in a communication step. A token is sensitive information, not "unlimited access permission".

## 2. What Problem Does OAuth 2.0 Solve?

**OAuth 2.0 is an authorization framework:** it enables a client to obtain **limited access** to a resource server through an authorization server, rather than receiving the resource owner's password directly.

For example: a calendar management app is granted permission to read a user's calendar. The app receives an **access token** suitable for calling the Calendar API. That permission may cover only calendars, specific scopes, and a defined lifetime. OAuth 2.0 designs the **granting of permission to call resources**; OAuth 2.0 itself does not define a complete standard for a client to verify who the user who just logged in is.

### Key Roles

| Role | Responsibility | Example |
|---|---|---|
| **Resource Owner** | Entity capable of granting access to a resource under the applicable model | User who owns the calendar; in some grants there is no interactive user |
| **Client** | Application requesting access permission | Web app, mobile app, backend job |
| **Authorization Server (AS)** | Authenticates/obtains consent per policy and issues tokens | Identity Provider / Authorization Server |
| **Resource Server (RS)** | API protecting data and checking access permissions | Order API, Calendar API |
| **Access Token** | Credential representing granted access issued to the client | Bearer token sent to an API |

OAuth 2.0 provides different authorization mechanisms, such as **Authorization Code + PKCE** for apps with interactive users and **Client Credentials** for machine-to-machine communication. Not every grant involves an end user. Therefore, **having an access token does not mean an end user has logged in**.

OAuth uses the concept of **scope** to represent the range of requested/granted permissions, such as **orders.read**; how specific permissions are enforced also depends on the resource server and business policy.

## 3. What Does OpenID Connect Add?

**OpenID Connect (OIDC)** is an identity protocol layer built on top of OAuth 2.0 so that clients can **authenticate end users** and receive identity information in a standardized way.

OIDC introduces key concepts:

- **OpenID Provider (OP):** the party performing authentication and issuing identity information; also acts as an authorization server.
- **Relying Party (RP):** the application relying on the OP's authentication result.
- **ID Token:** a JWT-formatted token containing claims about the authentication event and subject, issued to the client/RP; e.g., **iss**, **sub**, **aud**, **exp**, **iat**.
- **Scope openid:** marker requesting an OIDC transaction rather than plain OAuth; may additionally request **profile**, **email** depending on requirements and consent/policy.
- **UserInfo Endpoint:** endpoint that can provide additional user claims when permitted; the client must verify that **sub** from UserInfo matches the ID Token.
- **Discovery/JWKS:** mechanism for publishing provider configuration and public keys for signature verification.

For example, an admin application needs to know which user is logging in. The app uses the **OIDC Authorization Code Flow**; after authentication at the OP, the RP receives an **ID Token**, validates the ID Token, and establishes its own login session. When the RP needs to call an API, it uses an **access token** appropriate for that API.

**Key takeaway:** **OAuth 2.0 = delegated authorization to access resources**; **OIDC = standardized user login authentication and identity on top of OAuth 2.0**. An application using OIDC typically uses OAuth 2.0 components as well, but cannot use an arbitrary OAuth flow to conclude user identity on its own.

## 4. Comparison Table: OAuth 2.0 vs. OpenID Connect

| Criterion | OAuth 2.0 | OpenID Connect |
|---|---|---|
| Primary question | Which resources may the client access? | Who is the authenticated user, and via which OP? |
| Goal | Delegated authorization | Federated authentication/identity |
| Participating parties | Client and Resource Server | Relying Party and OpenID Provider |
| Typical artifact | Access token | ID token; access token is still used for APIs |
| Requires an interactive user? | No; Client Credentials is an example | Typically involves an authenticated end user |
| Must the token be a JWT? | Access token may be opaque or JWT; depends on profile/AS | ID Token is a JWT per OIDC |
| Typical scopes | `orders.read`, `payments.create` | `openid`, `profile`, `email` |
| How resource servers use it | Validate token intended for the API and check permissions | Must not use an ID Token directly as API access authorization |
| Standardized identity info | Insufficient on its own to define login | ID Token, UserInfo, claims, and validation rules |
| Misconception risk | Treating an access token as proof of login | Treating an ID token as an access token for every service |

An access token sometimes contains **sub** and user details. That **does not turn an access token into an ID Token**: the purpose, audience, intended recipient, and validation rules differ.

## 5. Three Common Token Types

### 5.1. ID Token — Intended for the Client/Relying Party

An ID Token helps the RP determine that a login event was verified by the OP and for which subject. **Illustrative payload** example, not a real signed JWT token:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-7342",
  "aud": "web-client",
  "exp": 1730003600,
  "iat": 1730000000,
  "nonce": "random-login-nonce",
  "auth_time": 1729999980
}
~~~

- **iss:** issuer/OP; must match trusted configuration.
- **sub:** subject identifier at the issuer. For storing internal identity, use **(iss, sub)**, avoiding email as primary key because email addresses can change.
- **aud:** client for which the token was issued; the RP must check that its own `client_id` is present.
- **exp/iat:** expiration/issuance timestamps, checked within a reasonable clock skew window.
- **nonce:** if the client sent a nonce in the authorization request, it must verify the returned nonce to prevent replay/mix-up under the applicable model.
- **auth_time/amr/acr:** authentication time/method/level information if present and supported by the OP; rely on them only after verifying the contract and policy.

**An ID Token must not be sent as a Bearer token to access the Order API**. The ID Token's audience is normally the client, not the Order API.

### 5.2. Access Token — Intended for the Resource Server

An access token represents granted API access. Its content can be an **opaque string** requiring introspection or a **JWT** whose signature and claims the resource server validates directly against trusted configuration.

Illustrative payload of a JWT access token:

~~~json
{
  "iss": "https://id.example.com",
  "sub": "user-7342",
  "aud": ["orders-api"],
  "scope": "orders.read orders.create",
  "exp": 1730001800,
  "iat": 1730000000,
  "client_id": "web-bff"
}
~~~

Exact claims depend on the profile/provider. Not every JWT access token uses **scope** or **client_id** in one fixed format; the resource server needs explicit mapping configuration. The API must verify that the token **was issued for that specific API** and holds appropriate permissions.

With a **Bearer token**, anyone holding a valid token can present it within its granted scope. Therefore, tokens must be protected in transit, storage, and logs; proof-of-possession mechanisms such as mTLS-bound tokens or DPoP can reduce risk if supported and properly configured end-to-end.

### 5.3. Refresh Token — Used to Obtain New Access Tokens

A refresh token enables a client to obtain new access tokens without forcing the user to re-authenticate every time an access token expires, if permitted by the AS. It is a sensitive secret, must not be sent to resource servers, and should not be issued by default to every client type. For public clients, protections such as **refresh token rotation** or sender-constraining mechanisms should be applied per policy/provider; if unauthorized reuse is detected, revoking the entire token family may be necessary.

Distinguish **access token lifetime**, **refresh token lifetime**, and **session lifetime**: expiration of one token does not always mean the user has logged out of the application or OP.

## 6. Common Login Flow: Authorization Code + PKCE with OIDC

Consider a web app using a backend/BFF logging in via an OP. The application registers a **client_id** and one or more exact **redirect_uri** values. Each login initiation generates sufficiently random **state**, **nonce**, and **code_verifier**; it computes **code_challenge = BASE64URL(SHA256(code_verifier))** using method **S256**.

~~~text
Browser          Web App / BFF           OpenID Provider
   |                    |                        |
   |--- GET /login ---->|                        |
   |                    |-- generate state, nonce, PKCE
   |<--- redirect -------|                        |
   |---------------- authorize?response_type=code,
   |                  scope=openid profile,
   |                  client_id, redirect_uri,
   |                  state, nonce,
   |                  code_challenge, method=S256 -->|
   |<----------- Login / Consent at OP ------------|
   |<--- redirect to callback?code=...&state=... --|
   |--- callback ------>|                        |
   |                    |-- verify state         |
   |                    |-- POST token: code, code_verifier,
   |                    |   redirect_uri; client auth if applicable
   |                    |----------------------->|
   |                    |<-- ID Token, access token, ... |
   |                    |-- verify ID Token      |
   |                    |-- create local session |
   |<--- Set-Cookie: secure session --------------|
   |--- GET /orders with session cookie --------->|
~~~

Key sequence:

1. **Initiate login:** RP redirects the browser to the **authorization endpoint** of the correct issuer; requests scope **openid** to use OIDC.
2. **Authenticate at OP:** OP authenticates the user (password, passkey, MFA, etc. per configuration) and handles consent if needed. The application does not need to collect OP passwords itself.
3. **Receive authorization code:** OP redirects to the registered redirect URI with **code** and **state**. The app checks that **state** matches the original request before exchanging the code.
4. **Exchange code for tokens:** backend/client exchanges the code at the **token endpoint**, along with the matching **code_verifier**. PKCE makes stolen authorization codes difficult to exchange without the verifier.
5. **Verify ID Token:** verify signature, issuer, audience, expiration, nonce, and additional protocol conditions.
6. **Establish session:** app establishes a secure session for the browser. Whether the browser uses a session cookie or tokens depends on architecture; a BFF typically keeps tokens server-side to minimize direct browser exposure to tokens.

**State and nonce serve different purposes:** `state` binds the redirect response to the login request and helps prevent CSRF at the callback; `nonce` binds the authentication event/ID Token to the OIDC request and prevents token-level replay. **PKCE** protects the authorization code exchange step. One mechanism must never be substituted for another.

**Redirect URIs** should be matched strictly per registration rules; avoid unnecessary wildcards or open redirects that can leak codes. Never pass access tokens in query strings or persist tokens in URLs.

## 7. Microservices Architecture: Who Authenticates, Who Authorizes?

A common architecture:

~~~text
                         +----------------------+
                         |  OpenID Provider /   |
                         |  Authorization Server|
                         +-----------+----------+
                                     ^
                                     | OIDC login / OAuth token
                                     |
Browser / Mobile --> Frontend / BFF / Client
                             |
                             | Access token for API
                             v
                      +-------------+
                      | API Gateway |
                      | routing, TLS |
                      +------+------+
                             |
                    +--------+----------+
                    |                   |
                    v                   v
              +-----------+       +------------+
              | Order API | ----> | Payment API|
              | Resource  |       | Resource   |
              | Server    |       | Server     |
              +-----------+       +------------+
~~~

**OpenID Provider / Authorization Server** issues tokens and performs user authentication according to identity policy. It may be a centralized IAM product, though it is not necessarily the sole service deciding every business permission.

**Frontend/BFF/client** initiates login, maintains OIDC state, and manages sessions/tokens appropriate to the client type. With a BFF, the browser typically uses only a session cookie when communicating with the BFF.

**API Gateway** may perform preliminary Bearer token checks, rate limiting, routing, TLS, and coarse-grained policies. However, the gateway is not the sole security perimeter: **the microservice owning the resources must independently verify caller identity and enforce its own authorization**, or sit within an equivalent tightly engineered and operated trust architecture. Simply trusting an `X-User-Id` header arbitrarily sent by a client is a vulnerability.

**Resource Server** (Order/Payment) validates an access token matching the API's audience, maps authorities properly, checks scopes, and enforces business conditions such as ownership, tenant, and order state. A service may only trust identity headers from a gateway when mTLS/infrastructure controls prevent spoofing, restrict access paths, and guarantee the header issuer.

**Service-to-service communication** can use **Client Credentials**, token exchange, or on-behalf-of/delegation depending on whether user context must be preserved. Do not blindly forward the browser's ID Token to every service.

## 8. Token Verification: Minimum Conditions at Each Receiver

### 8.1. RP Verifying an ID Token

An application logging in via OIDC must at a minimum:

1. Identify the **trusted issuer** from properly sourced configuration/Discovery, not by choosing an issuer from an arbitrary client-supplied URL.
2. Verify the **JWT signature** with allowed algorithms and the issuer's public keys; use JWKS with a refresh mechanism upon key rotation.
3. Verify **iss** equals the configured issuer.
4. Verify **aud** includes the RP's `client_id`; apply **azp** checks when required by the case and applicable provider/spec.
5. Verify **exp**, **iat**, clock skew, and authentication age rules if required by the RP.
6. Match **nonce** if a nonce was sent.
7. For applicable flows/contracts, verify additional required claims such as **auth_time**, **acr**, **amr**, **at_hash** according to flow rules and policy.

Never simply **Base64-decode** the payload and trust its contents. Decoding is reading data, **not verifying signature or provenance**. A token from an arbitrary issuer does not automatically become valid for the client.

### 8.2. API Verifying an Access Token

A resource server must distinguish two formats:

- **JWT access token:** verify signature/algorithm, issuer, token lifetime, **correct audience for the API**, token type/profile checks if applicable, along with scopes/roles. JWT validation logic must not skip audience verification simply because the signature is valid.
- **Opaque access token:** look up via **token introspection** or an equivalent trusted mechanism at the AS, checking active status, resource/audience, permission scope, and caching per policy.

**An ID Token with `aud = web-client`** must not be treated by an API as a valid access token for `aud = orders-api`, even when from the same issuer and containing a **sub** claim. Distinguishing token type/audience defends against **token substitution** and **confused deputy** attacks.

### 8.3. Clear HTTP Responses

- **401 Unauthorized:** missing or unacceptable authentication credentials for the resource. For Bearer auth, the API can return `WWW-Authenticate: Bearer` with appropriate error info while limiting disclosure.
- **403 Forbidden:** entity is authenticated but not permitted to perform the action in the requested context.
- Never return resource data when only a validly signed token with the wrong audience/scope/tenant is presented.

Depending on information protection policy, an API may hide the existence of a resource by returning 404 to unauthorized callers; this behavior must be consistent and never replaces authorization checks.

## 9. Spring Boot / Spring Security: API as a Resource Server

Suppose an Order Service uses Spring Boot 3 / Spring Security 6 and receives JWT access tokens from a trusted issuer. Typical configuration:

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://id.example.com
~~~

Requires the `spring-boot-starter-oauth2-resource-server` dependency and corresponding JWT support. Configuring `issuer-uri` helps the resource server locate metadata/JWKS and validate the issuer under Spring Security; real applications must **add audience validation** and permission mapping aligned with the token contract.

Example endpoint protection:

~~~java
@Configuration
@EnableWebSecurity
class ApiSecurityConfig {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
            .csrf(csrf -> csrf.disable()) // Only appropriate for stateless Bearer APIs,
                                         // without auto-sent cookies on these endpoints.
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/orders/**")
                    .hasAuthority("SCOPE_orders.create")
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

This is an illustrative configuration example, not a replacement for production policy. **CSRF should not be disabled mechanically** for applications using browser cookies/sessions or mixing cookies with APIs. If the same application hosts a BFF with session cookies, separate security chains and CSRF handling must be designed per endpoint.

Spring typically maps JWT scopes to authorities formatted as `SCOPE_...`, though claim names, delimiters, and mapping can differ by provider. Permissions here still require ownership verification at the business layer:

~~~java
@GetMapping("/orders/{id}")
OrderDto getOrder(@PathVariable UUID id, JwtAuthenticationToken auth) {
    String subject = auth.getToken().getSubject();
    Order order = orders.findById(id).orElseThrow(NotFoundException::new);

    if (!order.ownerIdentity().equals(subject)) {
        throw new AccessDeniedException("No access to this order");
    }
    return orderMapper.toDto(order);
}
~~~

The snippet above assumes **subject** is properly bound to the owner within the same issuer/tenant. With multiple issuers or tenants, compare **issuer + subject + tenant**—never rely on **sub** alone, as two issuers may share identical `sub` values. Real systems typically centralize this rule in an authorization policy/service to avoid duplication and prevent data leakage.

To validate **audience**, configure an `OAuth2TokenValidator<Jwt>` checking `jwt.getAudience().contains("orders-api")` combined with the default validator for issuer/expiration; exact library and configuration APIs vary by version. Never accept a token meant for another API just because the signature from the same OP is valid.

## 10. Choosing the Right Flow for Each Client Type

| Scenario | Appropriate Mechanism | Key Protections Needed |
|---|---|---|
| Web app with backend/BFF | **OIDC Authorization Code + PKCE**, browser session cookie | Keep client secret (if any) on backend, state/nonce/PKCE, Secure/HttpOnly/SameSite cookies, CSRF |
| Pure browser SPA | **OIDC Authorization Code + PKCE** for public client | No client secret in JavaScript; limit long-lived token storage, XSS protection, proper CORS |
| Native/mobile app | **OIDC Authorization Code + PKCE** via system browser and proper redirect | Store tokens in secure storage, protect deep links/app links, do not embed secrets |
| Backend job calling API | **OAuth 2.0 Client Credentials** | Verify machine identity, narrow scope, right audience; do not impersonate an end user |
| Service B calling Service C on behalf of user | Token exchange / on-behalf-of if supported by AS/contract | Scoped delegation, audience C, privileges do not escalate automatically |
| Internal API using mTLS only | Mutual TLS for workload identity, paired with proper authorization | Verify service identity, do not equate it with user login by default |

**Authorization Code + PKCE** is the standard choice for public clients and also a beneficial safeguard for confidential clients. Legacy approaches such as **Implicit Flow** or passing **username/password directly to third-party apps (Resource Owner Password Credentials)** should not be chosen for new designs. OIDC login does not require applications to handle OP passwords directly.

## 11. Two Distinct Flows in the Same System

### 11.1. User Logs In and Views Orders

~~~text
1. Alice opens the web app, with no session yet.
2. The web app redirects Alice to the OP using OIDC.
3. The OP authenticates Alice and returns an authorization code to the callback.
4. The RP exchanges the code for tokens and verifies the ID Token:
   issuer=https://id.example.com, sub=user-7342, aud=web-client.
5. The RP creates a session for Alice.
6. The BFF calls the Order API using an access token:
   aud=orders-api, scope=orders.read, sub=user-7342.
7. The Order API verifies the access token and checks that the order belongs to Alice.
8. The API returns the permitted order details.
~~~

**Step 4 answers "Who is Alice?"**; **steps 6–7 answer "Is this request allowed to access that order?"**. This is where OIDC and OAuth 2.0 work together while retaining distinct responsibilities.

### 11.2. Billing Worker Running a Reconciliation Job

~~~text
1. Billing Worker has its own workload/client identity.
2. Worker requests an access token from the AS via Client Credentials.
3. AS issues a token for aud=billing-api, scope=billing.reconcile.
4. Worker calls Billing API with the Bearer token.
5. Billing API verifies issuer, audience, token lifetime,
   client identity, and scope; enforces business policy.
~~~

In this flow **there is no end-user login session**, no ID Token is needed to "authenticate a user", and actions should not be attributed to a fake user. Audits should record the executing service principal, job ID, and trigger source.

## 12. Token Propagation and Service-to-Service Authorization

When Order API calls Payment API, several options exist; choose based on business responsibility:

**A. Communicating under service identity.** Order API requests a Client Credentials access token with `aud=payment-api` and restricted permissions such as `payments.reserve`. Payment API identifies Order Service as the caller. If recording the initiating user is required, pass a verified **business actor reference** through a trusted mechanism and write it to audit logs; do not rely on spoofable headers as authentication proof.

**B. Communicating on behalf of a user.** Order API exchanges tokens or obtains a delegated token issued by the AS for `payment-api`, carrying the required audience, scopes, and actor info. Never convert an `aud=orders-api` token into a Payment API token simply by forwarding it verbatim. A delegation mechanism agreed upon by the AS and both services is required.

**C. Requests that do not require synchronous calls.** A transaction message carries actor, correlation ID, and minimal permissions/context persisted reliably. Consumers verify message origin via transport/workload controls and evaluate policy at processing time per contract; do not by default reuse short-lived user access tokens that may expire in the queue.

The principle of **least privilege** applies to both users and services: each token should carry only the intended recipient and necessary scopes. Never pass refresh tokens to downstream resource microservices. Never log tokens for debugging.

## 13. Scopes, Roles, Tenants, and Resource Ownership

An application may authorize across multiple layers:

- **Scope:** permission granted by the AS to a client/token, e.g., `orders.read`, `orders.write`.
- **Role:** business permission group, e.g., `CUSTOMER`, `SUPPORT`, `ADMIN`. There is no universal standard placing roles in the exact same claim across all providers.
- **Tenant/organization:** data/configuration space an entity may access; must be verified from a trusted source rather than accepting a client-supplied tenant ID verbatim.
- **Ownership/resource policy:** checking whether a specific order belongs to the user or falls within delegated work scope.
- **ABAC/policy:** evaluating attributes such as order status, approval limits, region, or whether a transaction is locked.

For example, Alice holds a valid access token with scope `orders.read` yet sends:

~~~http
GET /orders/ORDER-OF-BOB
Authorization: Bearer <access-token>
~~~

If only `orders.read` is checked while ignoring owner/tenant, the API risks **BOLA/IDOR** (unauthorized object access). The system must enforce object-level authorization after verifying the token. Even an `ADMIN` role in a token must be bounded to the appropriate tenant/scope and product policy.

To avoid scattered, inconsistent authorization checks, define clear authorization policies, enforce them in every resource server, and write negative tests for under-privileged callers.

## 14. Sessions, Logout, and Token Lifecycle

**OIDC login** and **application session** do not necessarily share the same lifecycle:

- **RP session:** session between browser and application. May live in a backend-managed `HttpOnly`/`Secure`/`SameSite` cookie; requires session fixation protection and timeouts.
- **OP session:** login session at the provider; not fully controlled by the RP.
- **Access token:** expires faster and is re-issued per policy.
- **Refresh token:** can obtain new tokens, subject to rotation/revocation rules, kept secret in authorized components.
- **Logout:** may clear only the RP session, may require logging out at the OP, and may need OIDC front-channel/back-channel logout if supported by OP/RP.

**Deleting a local cookie does not automatically revoke every issued access token.** For offline self-contained JWTs, resource servers typically see expiration only via **exp**; if immediate revocation is required, design short lifetimes, introspection, denylists, or other mechanisms. For opaque tokens, introspection helps determine active status, but introduces availability dependencies and cache TTL trade-offs.

Re-authenticating must not silently unlock higher privileges merely because a user holds a session; sensitive operations may require **step-up authentication** (MFA or appropriate `auth_time`/`acr`), re-checking permissions, and auditing.

## 15. Common Security Risks and Mitigations

| Design Flaw | Consequence | Mitigation |
|---|---|---|
| API accepts ID Token instead of access token | Token meant for RP is misused at an API | Check token purpose/type and **audience** matching the resource server |
| Only decoding JWT without verifying | Forged tokens can be trusted | Verify signature, algorithm allowlist, issuer, exp, aud |
| Trusting every JWT from the same issuer | Token for another API can be abused | Verify specific audience and scopes |
| Checking only scope, ignoring owner/tenant | Users read/modify others' data | Object-level/tenant authorization for every operation |
| Trusting `X-User-Id` header from the Internet | Users claim arbitrary identities | Use only verified identity; strip/overwrite headers at trust boundaries |
| Embedding client secret in SPA/mobile | Secret can be extracted | Use public client + PKCE; store secrets on backend if needed |
| Omitting state, nonce, PKCE | CSRF/replay/code injection | Generate and verify per-login values in their proper roles |
| Wildcard redirect URI or open redirect | Codes/tokens leak to other domains | Strict URI allowlist, prevent open redirects |
| Logging URLs/tokens or careless token storage | Bearer credential leakage | Redact logs, TLS, secure cookies/storage, reduce lifetimes |
| Overly broad or long-lived access tokens | Token leak causes wide blast radius | Narrow scopes/audience, bounded lifetimes, rotation/revocation |
| Gateway is the only enforcement point | Internal requests bypassing gateway evade policy | Resource servers also verify/authorize; mTLS/network policies |
| Mis-mapping roles/scopes from provider | Under- or over-granting permissions | Contracted mappings, test real role/tenant cases |
| Allowing arbitrary algorithms/JWKS | Algorithm/key confusion | Pin issuer and algorithms; fetch JWKS from trusted metadata |
| Treating CORS as authorization | Non-browser clients still access the API | Rely on tokens + server-side policy; configure CORS strictly for browsers |

These vulnerabilities are not solved by HTTPS alone or by running inside a private VPC. Network segmentation and TLS protect the transport channel; authorization must still govern permissions on every resource.

## 16. Discovery, Key Rotation, and Operability

OIDC providers commonly publish metadata at `.well-known/openid-configuration`, listing issuer, authorization endpoint, token endpoint, JWKS URI, and supported capabilities. Resource servers or RPs must load metadata only for **pre-configured, trusted issuers**—never query an arbitrary issuer URL from untrusted input.

When an OP rotates signing keys:

1. Tokens carry a **kid** header hinting at the signing key; the verifier selects keys from the **trusted JWKS**.
2. The JWKS cache must refresh per policy and support fetching updates when a new `kid` appears.
3. The verifier still checks signature/algorithm/issuer/audience; never download a public key from an arbitrary header URL and trust it blindly.
4. The system must account for outages at resource server startup, when the provider is offline, or when caches expire.

JWT verification can be performed locally once valid keys and metadata are available; opaque tokens require introspection or equivalent lookup. Each approach trades off immediate revocation against real-time AS dependency and operational cost.

Useful metrics: 401/403 rate per API, JWKS/discovery errors, login callback failures, nonce/state mismatches, token audience mismatches, refresh-token reuse/revocation counts, introspection latency, policy denials, and blocked cross-tenant attempts. Log **requestId, issuer, policy-compliant subject, client_id, audience, and authorization decision**; never log raw tokens or sensitive data.

## 17. Test Scenarios for Microservices Systems

| Scenario | Expected Result |
|---|---|
| RP receives ID Token with valid signature, issuer, aud, exp, nonce | Creates session for the right user |
| RP receives ID Token with valid signature but another client's aud | Rejects login |
| RP receives ID Token missing/mismatched required nonce | Rejects, creates no session |
| Authorization callback has mismatched state | Rejects callback |
| Authorization code reused or wrong `code_verifier` | Token exchange fails |
| Order API receives access token with right aud and `orders.read`, user owns order | Allows read |
| Order API receives ID Token with `aud=web-client` | Returns 401/invalid token |
| Order API receives access token for `payments-api` | Rejects due to wrong audience |
| Expired token, wrong issuer, or invalid signature | Rejects |
| Valid access token lacking `orders.read` | Returns 403 |
| Has `orders.read` but order belongs to another user/tenant | Rejects; leaks no data |
| Service uses Client Credentials to call machine API | Evaluates service identity/scope without faking user login |
| Token signed after OP key rotation with valid new key | JWKS refresh validates properly |
| Old refresh token used after unauthorized rotation | Reuse detection/revocation policy triggers |
| Gateway bypassed via internal route | Resource server still enforces policy |
| User logs out of RP while access token has not expired | RP session is invalidated; remaining token validity follows published revocation policy |

Include **integration tests against an Identity Provider configured close to production**, testing callbacks/PKCE/state/nonce, JWT signature/claims, audience mismatch, and tenant/ownership authorization. Use synthetic test tokens or contract-accurate mocks; never place real tokens in logs or public fixtures.

## 18. Design Decision Guidelines

1. **Need to authenticate user login?** Use **OIDC** with a trusted OP, Authorization Code + PKCE; verify the ID Token at the RP and establish an appropriate session.
2. **Need a client to call a protected API?** Use an **OAuth 2.0 access token** intended for the resource server; check signature/introspection, issuer, audience, lifetime, and permissions.
3. **No user involved, only service calling service?** Consider **Client Credentials** or workload identity/mTLS per architecture; audit under machine identity.
4. **Service calling on behalf of a user?** Define delegation, downstream API audience, and permissions explicitly; use token exchange/on-behalf-of when supported rather than forwarding another service's token indiscriminately.
5. **Microservice owns its own resources?** Enforce authorization at the resource boundary, including tenant/ownership; the gateway should not decide all business rules alone.
6. **Browser needs to maintain a session?** Choose BFF/secure session or public client with PKCE based on risk; protect against CSRF/XSS and secure token storage.
7. **Multiple issuers/tenants?** Configure an issuer allowlist, map identity as **(issuer, subject)**, isolate audiences, enforce tenant policy, and test cross-tenant access.
8. **Need fast revocation?** Design lifetimes, introspection/denylist/rotation, and session/logout rules consistently.

### Two Self-Check Questions

- **"Who was this token issued for?"** If the answer is `web-client`, it is not automatically acceptable to the Order API; check the exact token type, audience, and contract.
- **"Is the authenticated identity enough to access this resource?"** No. The API must also check scope/role, tenant, owner, and applicable business conditions.

A sound microservices design uses **OIDC to authenticate users at the Relying Party**, **OAuth 2.0 to authorize API calls**, and **authorization in each resource server** to protect data. These three parts work together while maintaining distinct trust boundaries and responsibilities.