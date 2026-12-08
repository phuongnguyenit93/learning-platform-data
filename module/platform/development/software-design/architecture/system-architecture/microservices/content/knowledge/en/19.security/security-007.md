# Input Validation and Protecting API Communication

> **Topic:** Software Design Architecture → System Architecture → Microservices → Security.  
> **Goal:** Design APIs that treat all data crossing a trust boundary as untrusted until authenticated, validated, authorized, and processed under an explicit contract.

## 1. Problem Statement in Microservices Systems

An e-commerce system consists of an **API Gateway**, **Order Service**, **Payment Service**, **Inventory Service**, and **Notification Service**. Clients send order creation requests via the Gateway, Order calls Inventory and Payment, and finally emits events to Notification.

If Order checks only that a request is valid JSON, an attacker or buggy client can still send:

- **quantity = -5** to create an invalid quantity.
- **price = 0.01** or **discount = 100%** aiming to trick the server into using client-supplied prices.
- Another user's **customerId** to probe unauthorized data access.
- An extremely long string or deeply nested JSON spiking CPU, RAM, and parsing cost.
- A **callbackUrl** pointing to an internal address to attempt SSRF attacks.
- An expired token, wrong **audience**, or missing scope.
- Payloads containing SQL/HTML, path traversal sequences, or other harmful content if forwarded straight to storage, OS commands, or UI layers.

Even when traffic uses HTTPS, these problems persist: **HTTPS protects data in transit**—it does not prove business data is valid or the caller is permitted to perform that action.

Core principle:

**Every API boundary must independently enforce required trust conditions; never assume an external component has already done enough.**

The Gateway is a useful control point, yet Order Service still must authenticate identity properly, enforce resource-level permissions, validate payloads, and avoid trusting that everything forwarded from upstream is accurate.

## 2. Layered Defense Model

A secure API requires multiple independent layers supporting one another:

| Layer | Question Answered | Example |
| --- | --- | --- |
| **Transport security** | Is data in transit encrypted and integrity-protected? | HTTPS/TLS, mTLS when needed |
| **Authentication** | Who is the caller, and is the token/credential valid? | OAuth 2.0 access token, OIDC, workload identity |
| **Authorization** | Is the caller permitted to perform this action on this object? | Scope, role, ownership, tenant boundary |
| **Structural validation** | Does the payload match expected structure, types, sizes, and formats? | DTO, JSON Schema, Bean Validation |
| **Business validation** | Is the content valid under current state and business rules? | Positive quantity, order state allows payment |
| **Safe data handling** | Is data handled safely in downstream sinks? | Parameterized SQL, output encoding, safe file paths |
| **Abuse protection** | Can the system withstand oversized, high-rate, or repeated requests? | Body-size limit, rate limiting, deadline, quota |
| **Monitoring & response** | Is anomalous behavior detected and handled? | Audit events, metrics, alerts, traces |

Layers **do not replace one another**. A valid JWT does not guarantee the token holder owns the order. Regex string checks do not replace parameterized SQL. mTLS verifies workload identity yet does not replace business authorization.

~~~mermaid
flowchart LR
    U[Web / Mobile / Partner] --> TLS[HTTPS + Gateway]
    TLS --> AUTHN[Verify token]
    AUTHN --> AUTHZ[Authorize request / resource]
    AUTHZ --> VAL[Validate DTO & business rules]
    VAL --> APP[Order Service]
    APP --> OUT[Outbound client with TLS + identity + timeout]
    OUT --> PAY[Payment Service]
    APP --> EVT[Event payload validation]
    EVT --> NOTI[Notification Service]
~~~

This is an illustrative logical flow; each step need not live on a separate server. Checks may occur repeatedly across Gateway, services, and consumers.

## 3. Threat Model and Trust Boundaries

Before writing validation code, answer:

1. **Who can send data?** Human users, partner apps, internal services, batch workers, webhooks, or message consumers.
2. **Where does data enter?** Headers, path parameters, query strings, JSON bodies, multipart uploads, cookies, gRPC metadata, message queues, or events.
3. **Which assets need protection?** Orders, payments, personal data, tokens, files, databases, internal services.
4. **Which permissions apply?** Read, create, update, cancel; permissions by owner, organization/tenant, role, or resource state.
5. **When a check fails, how should the API respond?** Return 400, 401, 403, 404, 409, 413, 415, 429, or 503 depending on cause; never use one status code for every failure.

**Trust boundaries** do not exist solely between the Internet and the Gateway. They appear wherever data changes controlling entity: Order receiving JSON, Payment receiving REST requests, consumers reading broker events, workers reading object storage, services handling provider callbacks.

Even data emitted by services in the same system can be malformed due to bugs, version skew during deployments, misconfiguration, or compromised service accounts. Internal is not trusted by default.

## 4. Input Validation: Explicit Contracts

### 4.1. Structural Validation First

Requests must bind to **API-specific DTOs** rather than binding directly into ORM entities or domain aggregates. A DTO should describe strictly the fields callers are allowed to submit.

Common checks:

| Data Type | Validation Conditions | Common Mistakes |
| --- | --- | --- |
| String | Non-empty when required, length bounds, format for identifiers | Checking only non-null, permitting whitespace-only strings |
| Integer | Min/max, non-negative where appropriate, prevent overflow | Allowing negative or huge numbers without bounds |
| Money | Exact decimal, explicit scale/currency | Using floating point or trusting client-sent prices |
| Date/time | ISO 8601, time zone, sensible range | Relying on client clock or arbitrary formats |
| UUID/ID | Type and format, verify existence after binding | Treating valid-format IDs as authorized access |
| Enum | Closed value set; reject unsupported values | Having a default branch silently coerce to another state |
| List | Cap element count; validate each element | 100,000-item lists exhausting RAM and DB queries |
| Nested object | Cap depth and size; validate recursively | Nested DTOs skipping validation |
| File | File type, size, actual content, safe name | Trusting client-supplied extensions or `Content-Type` |
| URL | Allowlist permitted schemes, hosts, and destinations | Turning the server into a proxy into internal networks |

**Domain-specific allowlists** generally outperform generic blacklists. For instance, SKUs might allow only uppercase letters, digits, hyphens, and underscores if that matches product rules; avoid applying that regex to human names or addresses.

### 4.2. Business Validation After Binding

Structural validity is not enough:

- Quantities from 1 to 100 are structurally valid, yet you must verify the SKU exists and stock is available.
- A coupon code may match format rules yet be expired, inapplicable to the item, or exhausted.
- An order in **PAID** state cannot be paid again like a **PENDING** order.
- A user holding **orders.read** cannot automatically read every `orderId`; the service must verify owner or tenant.
- Sale price, chargeable amount, fees, and discount eligibility must derive from trusted business sources, never client-supplied figures.

Distinguish clearly:

- **Syntactic validation:** does data match expected shape, type, and format?
- **Semantic/business validation:** is data valid within the current business context?
- **Authorization:** is the subject allowed to perform that action on that resource?

For example, `orderId` may be a valid UUID yet belong to another tenant; that is an object-level authorization failure, not a data-type error.

### 4.3. Normalization and Canonicalization

When normalization is required, define an explicit order and limits:

1. Decode protocol layers once at the appropriate boundary.
2. Normalize permitted fields per domain rules, e.g., trimming `displayName` if required by business rules.
3. Validate the **final canonical value** that business logic will consume.
4. Persist and log under clear rules; never silently alter critical fields.

Avoid multi-pass decoding that lets percent-encoded strings, slashes, or dot-dot sequences slip past path checks. For file paths, resolve against the permitted root directory and verify the real canonical path. For international usernames/emails, Unicode or case transformations can alter identity; use consistent canonicalization rules instead of normalizing strings arbitrarily.

## 5. Java / Spring Boot Example: DTOs and Bean Validation

In Spring Boot 3.x, use **Jakarta Bean Validation** with DTOs, placing basic bounds right at the entry point. For example, a client creating an order sends only products and quantities; the service calculates pricing.

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import jakarta.validation.constraints.Pattern;

import java.util.List;

public record CreateOrderRequest(
    @NotNull
    @Size(min = 1, max = 50)
    List<@Valid OrderLineRequest> items,

    @NotBlank
    @Size(max = 120)
    String deliveryNote
) {}

public record OrderLineRequest(
    @NotBlank
    @Pattern(regexp = "[A-Z0-9_-]{1,40}")
    String sku,

    @NotNull
    @Min(1)
    @Max(100)
    Integer quantity
) {}
~~~

**Note:** This example marks `deliveryNote` required for illustration; real products may allow empty notes while capping length. DTOs must reflect the actual API contract.

The controller validates inputs and derives identity from the verified principal:

~~~java
import jakarta.validation.Valid;
import org.springframework.http.HttpStatus;
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    @PreAuthorize("hasAuthority('SCOPE_orders.write')")
    public OrderResponse createOrder(
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal Jwt principal
    ) {
        // Service determines prices/stock and enforces permissions per principal.
        return orderService.createForUser(principal.getSubject(), request);
    }
}
~~~

In this example, `OrderService` and `OrderResponse` represent the application's business layer and return DTO. The service checks inventory availability, computes totals, and enforces principal-scoped access; the controller example does not replace those checks.

Key points:

- **@Valid** triggers validation on the input DTO; elements of `List<@Valid OrderLineRequest>` are validated nestedly.
- **@NotNull, @Size, @Pattern, @Min, @Max** constrain structure, length, and values.
- **@PreAuthorize** checks operation scope; enable method security when using this annotation.
- **principal.getSubject()** extracts identity from the verified token rather than trusting a client-sent `userId` field.
- The service still checks resource/tenant permissions. Scope `orders.write` does not prove every object belongs to the caller.
- Field names, limits, permissions, and error responses form part of the API contract and must be tested.

Spring Boot requires the validation starter dependency (typically `spring-boot-starter-validation`). If bean validation is not active under actual runtime configuration, annotations alone do not guarantee requests are blocked.

### 5.1. Preventing Mass Assignment

**Mass assignment** happens when an app binds all client-submitted fields directly onto an entity carrying sensitive fields such as `ownerId`, `role`, `status`, `approved`, or `totalAmount`.

For instance, a profile update API allows editing `displayName` and `avatarUrl`, never `role=ADMIN` even if included in the JSON. Protect against it by:

- Using request DTOs listing strictly editable fields.
- Mapping each valid field explicitly onto entities inside the service.
- For `PATCH`, controlling permitted fields and distinguishing **omitted**, **null**, and **new value**.
- Never copying entire requests onto entities via mappers unconfigured for sensitive fields.
- Considering rejecting unknown fields when the API contract seeks to catch client errors, paired with a clear versioning policy.

Do not rely solely on `@JsonIgnore` on entities as the only line of defense.

## 6. Classifying and Returning Validation Errors

APIs should return structured, stable, safe error payloads. Example for a negative quantity payload:

~~~json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Invalid request",
  "status": 400,
  "detail": "Request payload failed validation",
  "errors": [
    { "field": "items[0].quantity", "message": "must be greater than or equal to 1" }
  ],
  "requestId": "f34822ab"
}
~~~

`type` in this example is an illustrative URL and need not exist in a test app. You can follow **Problem Details (RFC 9457)**. Messages should help clients fix mistakes while avoiding leaking SQL, stack traces, filesystem paths, secrets, tokens, internal config, or raw payloads containing personal data.

Reference convention table:

| Situation | Typically Appropriate HTTP Status | Notes |
| --- | --- | --- |
| Malformed JSON or DTO validation fails | **400 Bad Request** | Distinct from stateful business rule failures |
| Missing or invalid token | **401 Unauthorized** | Include appropriate challenge mechanism |
| Authenticated but lacking permission | **403 Forbidden** | Some APIs intentionally return 404 to hide resources |
| Resource missing / not disclosed | **404 Not Found** | Never reveal another tenant's ownership |
| Version or state conflict | **409 Conflict** | e.g., updating an order from a stale version |
| Body exceeds limit | **413 Content Too Large** | Reject before consuming excessive memory |
| Unsupported media type | **415 Unsupported Media Type** | e.g., endpoint accepts only `application/json` |
| Quota/rate limit exceeded | **429 Too Many Requests** | May include `Retry-After` |
| Dependency temporarily unavailable | **503 Service Unavailable** | Do not misreport as a client validation error |

For invalid inputs, **400** is usually consistent enough. Some APIs use **422 Unprocessable Content** for syntactically valid payloads violating content rules; pick one contract and apply it consistently rather than mixing arbitrarily.

## 7. API Authentication: Who Is Calling?

### 7.1. Client-Facing APIs

For web/mobile/partner clients, common patterns include:

- **OAuth 2.0** to grant and enforce access rights via access tokens.
- **OpenID Connect** when authenticating users and conveying identity claims.
- **JWT access tokens** or opaque tokens; choose based on revocation needs, latency, and trust model.

Resource servers must verify at least:

1. Signature or introspection against a trusted token authority.
2. **issuer (`iss`)** matches an accepted issuer.
3. **audience (`aud`)** contains the receiving API's identifier.
4. **expiration (`exp`)**, **not-before (`nbf`)**, and reasonable clock skew.
5. Required scopes/permissions for the endpoint.
6. Revocation conditions and token lifecycles matching the chosen model.
7. Algorithm and key belong to the configured set; never trust algorithms/keys requested arbitrarily by the token.

Never accept an **ID token** as an API access token. Never merely decode a JWT and trust its claims because parsed fields look valid.

### 7.2. Service-to-Service APIs

Order calling Payment can use **workload identity** via a token minted for Order, or mTLS with verified client identity. Payment must determine:

- Which workload originated the call and whether it is allowed to call the endpoint.
- Whether the token was minted specifically for the Payment API.
- Which user, if any, the call acts on behalf of—explicit **delegation**, never blindly copying user tokens to every downstream service.
- Whether additional authorization is required by tenant, merchant, `orderId`, amount, or workflow state.

**mTLS** both encrypts and mutually authenticates certificates, yet does not know business roles, transaction owners, or end-user permissions.

For example, Order may be allowed to call `POST /payments`, yet Payment must still cross-check amount/order against trusted sources and prevent duplicate processing.

## 8. Configuring Spring Security for a Resource Server

A stateless API relying strictly on **Bearer tokens in the `Authorization` header**, without cookies/sessions for request authentication, can start with:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiFilterChain(HttpSecurity http) throws Exception {
        http
            .sessionManagement(session ->
                session.sessionCreationPolicy(SessionCreationPolicy.STATELESS)
            )
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .anyRequest().authenticated()
            )
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults())
            );

        return http.build();
    }
}
~~~

~~~yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://identity.example.com/realms/shop
~~~

**Limitations of this illustrative configuration:**

- Only **disable CSRF** when authentication truly uses non-cookie tokens and does not rely on ambient browser credentials. If sessions/cookies authenticate requests, keep or implement matching CSRF protection.
- Configuring `issuer-uri` enables the decoder to verify issuer and tokens per library behavior, yet **the application must configure audience checks** for its own API if not built in for that version/setup. Never assume audience is checked automatically.
- Configure trusted JWKS/identity provider sources, handle key rotation, TLS, and identity provider failures.
- **@EnableMethodSecurity** enables method-level authorization annotations; domain/service checks remain essential.
- If the API exposes other public endpoints, list them explicitly and restrict exposed data. Never use broad `permitAll` wildcards just for testing.
- CORS, security headers, sessions, OAuth scopes, and error formatting must match real clients.

### 8.1. Resource- and Tenant-Level Authorization

**Broken Object Level Authorization (BOLA)** occurs when an API only checks that the caller is logged in, then reads a resource using an ID supplied by the caller.

Unsafe example: a service calls the repository for `orderId` and returns results immediately for any valid token.

Proper approach:

- Query data by `orderId + ownerId/tenantId` or enforce policy before disclosing data.
- Authorize **read**, **update**, **cancel**, and **export**; checking once on a list API does not protect detail APIs.
- Enforce **tenant isolation** in the service/data layer rather than trusting client-supplied `X-Tenant-Id` headers.
- Distinguish **function-level authorization** from object-level authorization.
- Enforce field-level authorization as well: someone allowed to update a shipping address is not automatically allowed to update payment status.

When Service A calls Service B, design service identity and end-user context explicitly. Never blindly forward an unsigned/unverified `X-User-Id` header and treat it as trusted identity.

## 9. Protecting Communication Channels

### 9.1. HTTPS, TLS, and Certificate Verification

- Use HTTPS/TLS for traffic crossing networks, including east-west traffic where required by the threat model.
- Prefer TLS 1.3 and retain hardened TLS 1.2 where compatibility demands; disable weak protocols and ciphers.
- Clients must verify hostnames and certificate chains; **never disable certificate verification** to fix environment errors.
- Where a reverse proxy or Gateway terminates TLS, examine how the hop to backend services is protected; re-encrypt if trust boundaries require it.
- Trust `Forwarded`/`X-Forwarded-For`/`X-Forwarded-Proto` only from controlled proxies. Client-sent headers not stripped/overwritten by proxies corrupt identity, scheme, IP, and redirects.
- Manage private keys/certificates centrally, rotate before expiry, and never commit keys into source.

### 9.2. mTLS and Service Meshes

mTLS helps authenticate two workloads and protect inter-service traffic. Service meshes can automate mTLS policies and certificate rotation, yet applications still enforce business policies.

Do not conclude "inside a private VPC means no TLS needed" when handling sensitive data, multi-team shared infrastructure, or threat models covering lateral movement.

### 9.3. Headers, Cookies, CORS, and CSRF

- Treat `Authorization` bearer tokens as secrets; never log raw tokens or forward them indiscriminately.
- **CORS** is a browser mechanism governing cross-origin JavaScript response reading, not an API authentication layer. Specify exact origin allowlists for browsers; never use wildcards with credentials.
- If authenticating via cookies, enforce `Secure`, `HttpOnly`, appropriate `SameSite`, and CSRF defenses on state-changing operations.
- Stateless APIs using Bearer `Authorization` headers are less exposed to CSRF, yet XSS in web apps can still steal tokens or act on the user's behalf.
- Guard against header injection, response splitting, and client-controlled redirect targets.
- Enable HSTS on public HTTPS endpoints where appropriate for the domain and rollout plan.

## 10. Preventing Injection and Unsafe Data Handling

Input validation is one layer; **safe sink handling** determines whether data remains safe when consumed.

### 10.1. SQL/NoSQL Injection

Never concatenate input directly into queries:

~~~java
// UNSAFE: input can alter SQL query structure.
String sql = "SELECT * FROM orders WHERE id = '" + orderId + "'";
~~~

Use parameterized queries:

~~~java
String sql = "SELECT * FROM orders WHERE id = ?";
Order order = jdbcTemplate.queryForObject(
    sql,
    orderMapper,
    orderId
);
~~~

Values can be parameterized, whereas **table names, column names, and `ORDER BY` fields** cannot be safely accepted arbitrarily from users and bound as values. For sort fields, map from a fixed allowlist. For NoSQL, avoid letting users supply raw query operators/objects without strict necessity.

### 10.2. XSS and Output Encoding

Strings such as display names or order notes may contain HTML characters. Keep data as plain text and **encode for the exact output context** when rendering into HTML, attributes, JavaScript, or URLs. Never write custom regexes to "strip `<`" as a general XSS fix; use safe text-rendering APIs or dedicated sanitizers when rich HTML is genuinely permitted.

### 10.3. Path Traversal

Never concatenate input directly into file paths like `uploads/ + filename`. Use server-generated filenames, resolve within an authorized directory, and verify canonical paths and filesystem permissions. For uploads, validate size, actual file format, scan for malware when required by the threat model, and store in non-executable locations.

### 10.4. SSRF and Client-Supplied URLs

If a service fetches external URLs on a client's request, attackers can target metadata endpoints, `localhost`, private IPs, or internal hosts.

Prefer **server-defined destinations** or strict host/scheme/port allowlists. Never rely on naive regexes over raw URLs; parse canonically, block redirects to forbidden targets, validate resolved DNS/IPs in network context, and bound timeouts, response sizes, and rates. If the business feature does not need arbitrary URLs, **do not build an arbitrary URL-fetching endpoint**.

### 10.5. Deserialization, Content Types, and Size Bounds

- Accept only designed media types such as `application/json`; never let serializers infer arbitrary types outside the contract.
- Cap HTTP body size, array element counts, JSON nesting depth, multipart sizes, and decompression ratios.
- Never enable broad polymorphic deserialization on user-controlled type names.
- Verify actual content type of files and payloads rather than trusting filenames or `Content-Type` headers alone.
- Limit concurrency and parse/IO timeouts so one malformed request cannot exhaust resources.

## 11. API Gateway: Role and Limitations

The Gateway can centralize:

- TLS termination, initial token verification, and routing.
- Throttling/rate limiting by client, API key, or tenant.
- Request size bounds, method/content-type restrictions, and select WAF rules.
- Standardized tracing, correlation IDs, and route metadata.
- Shared CORS policies for browser APIs.

Yet backend services must still:

- Verify identity/authorization per trust architecture, or verify gateway identity via an explicit trust mechanism.
- Check resource-level permissions, state transitions, and business values.
- Validate events, jobs, and internal APIs that do not traverse the Gateway.
- Directly protect internal communication paths and downstream calls.

Never use "only the Gateway can reach this service" as a reason to drop all authorization; network changes, mesh rules, or service accounts can expose paths unexpectedly.

## 12. Outbound Communication: Preserving Contracts Downstream

A request from Order to Payment is not automatically safe just because Order verified it. Payment needs its own contract:

- Order sends payment data computed and verified by trusted business logic.
- Payment authenticates Order's identity and call permissions.
- Payment verifies `orderId`, `amount`, `currency`, `merchantId`, and relationships among them.
- HTTP clients enforce TLS verification, connect timeouts, response timeouts, connection limits, and controlled retries.
- Never blindly retry operations with side effects. Use **idempotency keys**, persisted processing state, and reconciliation.
- Forward only allowlisted headers; never blindly proxy all client headers.
- Parse and validate downstream responses per contract; never feed returned data straight into DBs or HTML unchecked.

Failure mode example: Order times out after Payment has already captured funds. Retrying without an idempotency key can charge twice. API communication security covers **business and state integrity**, not merely connection authentication.

## 13. Preventing Replay and Duplicate Requests

APIs with side effects such as creating payments, placing orders, or issuing refunds must distinguish:

- **Valid retry:** client does not know whether the prior attempt succeeded.
- **Malicious replay:** attacker re-sends a captured request/token/signature to repeat an action.
- **Duplicate delivery:** message brokers or webhooks may deliver messages more than once under at-least-once semantics.

Context-appropriate controls:

1. Idempotency keys scoped per caller and operation, bound to a hash of payload/critical business fields.
2. Persist processing results with explicit TTL/retention and concurrency synchronization.
3. For signed webhooks, verify signatures with the right secret/public key, check timestamps within an acceptable window, and track nonces/event IDs against replay.
4. Never rely solely on timestamps without duplicate detection within the valid window.
5. Never store or log raw secrets during debugging.

Idempotency does not replace authorization. An attacker with a valid token lacking permission still cannot reuse an old key to replay someone else's transaction.

## 14. Event-Driven and Asynchronous APIs Also Require Validation

In microservices, data frequently flows over Kafka/RabbitMQ/SQS or webhooks. Consumers must treat messages as **untrusted input** governed by an explicit contract/version, even when the producer is internal.

Example `OrderPaid` event:

~~~json
{
  "eventId": "c9be09be-51de-4a81-8fb3-32bd49495fea",
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "occurredAt": "2026-11-12T02:00:00Z",
  "orderId": "7dde5db1-b3d2-45dc-a2a9-a5f5b62059d2",
  "paymentId": "20a7cc77-7c2e-41c2-ae42-3fc6fb5dd299",
  "currency": "VND",
  "amountMinor": 150000
}
~~~

Consumers must:

- Check supported schema versions; reject or route malformed payloads to a DLQ per policy.
- Check `eventId` and deduplicate if actions must not repeat.
- Check semantics: do `orderId`/`paymentId` exist, and does current state allow proceeding?
- Never trust `amountMinor` from an arbitrary event to alter ledgers unless the event originates from a verified, authorized source.
- Bound message sizes and retry counts; distinguish permanent schema errors from transient downstream failures.
- Never infinitely requeue poison messages into endless loops.

Schema registries / Protobuf / Avro govern shape and compatibility, yet **do not** automatically perform business authorization.

## 15. Secrets, Tokens, and Sensitive Data

Even an API with thorough validation can leak information when:

- Logging `Authorization`, access tokens, cookies, passwords, secrets, or full requests containing PII.
- Returning stack traces, SQL statements, or internal paths in error responses.
- Storing secrets in source code, images, or public configs.
- Sharing one service credential across all microservices.
- Forwarding user tokens to services that do not need that identity.

Manage secrets via a secret manager or controlled issuance mechanism, restricting permissions, rotating regularly, and maintaining revocation processes. Grant each service only needed permissions.

For tracing/logging, log `requestId`, `traceId`, `service`, `route template`, `outcome`, and `error category`. Avoid placing card numbers, passwords, tokens, health data, or raw payloads in metric labels and default logs. Where audits are needed, define retention, access controls, and allowed fields explicitly.

## 16. Rate Limiting, Resource Limits, and Abuse Prevention

No validation saves an API receiving one million valid requests per minute from one client. Plan capacity and abuse prevention:

| Mechanism | Protects Against | Trade-offs |
| --- | --- | --- |
| **Rate limiting** | Request bursts per client/tenant/route | Requires trusted, fair partitioning keys |
| **Body size limit** | Parsing massive payloads | Requires explicit exceptions for valid uploads |
| **Max concurrent requests / Bulkhead** | One slow downstream exhausting workers/connections | Requires fast-fail/business fallback when full |
| **Timeout/deadline** | Unbounded downstream waiting | Timeouts do not guarantee side effects were aborted |
| **Pagination/limits** | Unbounded queries or responses | Requires trusted cursors/filters and max page sizes |
| **Cost-based quota** | Abuse of heavy search/compute APIs | Hard to estimate exact cost |
| **Caching** | Downstream call load | Must scope cache keys by tenant/auth for private data |

**Rate limiting** is not **authorization**. A caller under quota can still request unauthorized data. Conversely, legitimate requests may hit 429 when exceeding quota.

## 17. Designing Error Responses Without Leaking System Internals

When an API rejects a request, balance debuggability with security:

- Clients see which **field** failed and which public rule was violated.
- Never return raw exceptions, stack traces, database queries, file paths, tokens, or secrets.
- For another user's resources, consider returning 404 instead of 403 to avoid confirming resource existence; still write internal audits.
- Avoid distinguishing "email exists" vs. "email does not exist" in password-reset flows; enforce anti-enumeration policies.
- Use stable error codes and `requestId` to assist support and investigation.
- Server logs record layered causes while redacting personal data and secrets.

For example, a Spring MVC handler can map `MethodArgumentNotValidException` to Problem Details. JSON parsing failures (`HttpMessageNotReadableException`) need a separate handler or equivalent default to return 400 consistently.

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

import java.util.List;
import java.util.Map;

@RestControllerAdvice
public class ApiValidationErrorHandler {

    @ExceptionHandler(MethodArgumentNotValidException.class)
    ProblemDetail invalidRequest(MethodArgumentNotValidException ex) {
        ProblemDetail problem = ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
        problem.setTitle("Invalid request");
        problem.setDetail("Request payload failed validation");

        List<Map<String, String>> errors =
            ex.getBindingResult().getFieldErrors().stream()
                .map(error -> Map.of(
                    "field", error.getField(),
                    "message", error.getDefaultMessage() == null
                        ? "invalid value" : error.getDefaultMessage()
                ))
                .toList();

        problem.setProperty("errors", errors);
        return problem;
    }
}
~~~

When exposing Bean Validation messages, use only application-controlled constraints and messages; avoid echoing downstream errors or raw user inputs into responses. This snippet omits `requestId`, parse-error handling, and authorization mapping, which should be configured in production APIs.

## 18. Security-Matrix Testing

Validation must be tested at the **entry point**, through the Gateway, and on internal call paths. Recommended cases:

| Test | Request / Condition | Expected Result |
| --- | --- | --- |
| Required fields | Missing `items` | 400, no order created |
| Boundary values | `quantity=0`, `quantity=101` | 400, clear constraint |
| Oversized list | `items` exceeds 50 elements | 400 or matching body limit |
| Invalid schema | Wrong type, malformed JSON | 400, no stack trace |
| Unknown fields | Add `role`/`price`/`admin` | Ignored; rejected if contract requires |
| SQL/XSS | Strings with special characters | Never alters query or executes script |
| Missing token | No `Authorization` header | 401 |
| Invalid/expired token | Invalid signature, issuer, audience, or `exp` | 401 |
| Missing scope | Valid token lacking `orders.write` | 403 |
| Wrong owner | User A calls User B's `orderId` | Denied, no data leaked |
| Cross-tenant | Tenant X accesses Tenant Y resource | Blocked at service/data layer |
| Replay request | Same idempotency key sent multiple times | No duplicate side effects |
| Downstream timeout | Payment responds slowly | Correct status/state; no double charge |
| Broken TLS | Wrong certificate hostname | Client refuses connection |
| Forged proxy header | Client injects `X-Forwarded-*` | Does not alter identity/source trust |
| Invalid event | Unsupported `schemaVersion` or duplicate `eventId` | Routed to DLQ / deduplicated per contract |
| Overload | Burst traffic, huge payloads | Resource limits enforced with appropriate status |

Prioritize **integration tests** covering real authn/authz paths—such as a valid token missing a scope, another user's token, and another tenant's resource. Validator unit tests verify field rules, yet **do not prove** `SecurityFilterChain`, Gateway, and data scoping are wired properly.

For OAuth/JWT, do not merely mock "logged in"; include at least one integration path verifying real signatures/issuer/audience using test keys or a simulated authorization server.

## 19. Practical Scenario: Securing Create Order End-to-End

Consider this request:

~~~http
POST /api/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: create-order-req-017
~~~

~~~json
{
  "items": [
    { "sku": "BOOK-101", "quantity": 2 },
    { "sku": "JAVA-021", "quantity": 1 }
  ],
  "deliveryNote": "Deliver during business hours"
}
~~~

**Recommended processing path:**

1. **Edge/Gateway:** accept TLS, enforce body size and rate limits, route request to Order.
2. **Authentication:** Order or trust layer validates access token; issuer/audience/time/signature must be valid.
3. **Authorization:** check caller holds `orders.write`. Derive tenant/user identity from verified source.
4. **Parsing/DTO validation:** valid JSON, 1–50 items, valid SKU format, quantity 1–100.
5. **Business validation:** SKU active for sale, stock permitted, price calculated server-side—never trust client-sent `totalAmount`.
6. **Resource authorization:** cart, address, and voucher belong to caller/tenant.
7. **Idempotency:** detect duplicate requests scoped by subject and operation; never create a second order on retry.
8. **Outbound calls:** Inventory/Payment receive requests over TLS with explicit identity, contract, timeouts, and safe retry policies.
9. **Persistence:** parameterized queries, transactions, and consistent order-state handling.
10. **Response:** return only permitted data, structured error codes, no leaked tokens/payment secrets.
11. **Observability:** record outcomes, traces, validation failures, auth rejections, abuse rejections, and dependency errors.

**Key reminder:** if step 4 succeeds yet step 6 fails, the request must still be blocked. A properly formatted payload is never automatically an authorized operation.

## 20. Common Mistakes

1. **Validating only at the Gateway:** events, batch jobs, or internal callers may bypass the Gateway; services still need their own checks.
2. **Using ORM entities as request DTOs:** clients can overwrite sensitive fields via mass assignment.
3. **Checking only that a JWT decodes:** skips signature, issuer, audience, expiry, and scope verification.
4. **Authorizing routes while forgetting resources:** any logged-in user can read someone else's `orderId`.
5. **Trusting client-supplied proxy headers:** corrupts request origin, HTTPS detection, or identity.
6. **Using regex instead of escaping/parameterized queries:** leaves SQL injection/XSS open when data hits dangerous sinks.
7. **Disabling TLS verification to "quick-fix" cert errors:** opens MITM exposure.
8. **CORS allow-all with credentials:** permits unintended browser access; CORS also never replaces auth.
9. **Disabling CSRF for cookie-authenticated apps:** strips a core defense on state-changing requests.
10. **Omitting body/array/JSON depth limits:** validly formatted requests exhaust memory/CPU.
11. **Trusting internal service data completely:** buggy or compromised producers corrupt consumers.
12. **Logging raw tokens or personal data:** creates leak channels without attacking the API directly.
13. **Retrying payment calls without idempotency:** timeouts cause duplicate charges.
14. **Exposing verbose details in 4xx/5xx errors:** leaks stack traces, SQL, paths, and internal endpoints.
15. **Reusing stale validation results after state changes:** enforce domain invariants inside transactions or protect against races/TOCTOU.

## 21. Project Adoption Workflow

When securing a microservice API, follow this order:

1. **Inventory endpoints and contracts:** methods, paths, request/response DTOs, required fields, lengths, array and body bounds.
2. **Mark trust boundaries:** public ingress, service-to-service, webhooks, broker consumers, file ingestion.
3. **Define authn/authz:** issuer, audience, scopes, owner/tenant policies, workload identities.
4. **Separate validation:** structural in DTOs, business invariants in domain/service, policy in authz/service.
5. **Audit sinks:** SQL, HTML, shell, file paths, URL fetches, message publishing, logs.
6. **Secure outbound calls:** TLS, cert verification, service identity, timeouts, concurrency, retries/idempotency.
7. **Bound abuse:** bodies, pagination, rates, quotas, queues, file sizes, request deadlines.
8. **Standardize errors and audits:** statuses, Problem Details, correlation IDs, secret redaction.
9. **Test the security matrix:** bad inputs, bad tokens, cross-tenant, resource ownership, replay, overload, and downstream timeouts.
10. **Monitor:** 400/401/403/413/429 rates, authz denials, 5xx errors, latency, anomaly alerts, and sensitive-access audits.

Every policy change needs regression tests. Whenever a new endpoint is exposed, default rules must **deny by default** for authenticated APIs rather than guarding only a known endpoint list.

## 22. Self-Check Questions

**1. If a JSON payload matches the schema and the token is valid, is the API secure?**  
No. You must also enforce object/tenant permissions, business rules, resource limits, and safe sink handling.

**2. Why not accept `totalAmount` from the client and validate that it is positive?**  
Because `totalAmount` is business data that must be computed from server-controlled prices, products, and promotions. A positive number can still be fraudulent.

**3. Does mTLS replace order-level authorization?**  
No. mTLS tells you which workload is calling; it does not tell you whether that workload or end user is authorized for a specific `orderId`.

**4. Why verify a JWT's audience?**  
To prevent a token minted for another API from being accepted by this API, even when signed by a trusted issuer.

**5. Does CORS stop an attacker from sending direct HTTP requests?**  
No. CORS is primarily a browser policy for cross-origin JavaScript; the server still needs authentication, authorization, and request validation.

**6. What is the reliable defense against injection when querying databases?**  
Use parameterized queries/safe ORMs and allowlists for dynamic query structure; input validation is a supporting layer.

**7. Why must webhooks and broker events be re-validated?**  
Because they cross separate trust boundaries and may have invalid schemas, duplicates, spoofing, or business-invalid data.

**8. When a timeout happens on `POST /payments`, can you assume the payment did not execute?**  
No. You must enforce idempotency, status querying, and reconciliation to avoid duplicate charges or records.

## References

- OWASP API Security Top 10 (2023): https://owasp.org/API-Security/editions/2023/en/0x11-t10/
- OWASP Input Validation Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html
- OWASP REST Security Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html
- OWASP Authorization Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html
- OWASP SSRF Prevention Cheat Sheet: https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html
- Spring Framework — Validation: https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html
- Spring Security — OAuth 2.0 Resource Server JWT: https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html
- RFC 9457 — Problem Details for HTTP APIs: https://www.rfc-editor.org/rfc/rfc9457
- RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens: https://www.rfc-editor.org/rfc/rfc9068

**Key takeaway:** Secure APIs must verify **what data is sent**, **who sends it**, **what they are permitted to do**, **where the data is used**, and **what happens when the system fails or overloads**. These questions must be answered at every trust boundary in a microservices system.