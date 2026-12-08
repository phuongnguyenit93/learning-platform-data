# Error Formatting and Protecting Public Contracts

## 1. Why Is Error Formatting Part of API Gateway Architecture?

In a microservices architecture, an API Gateway is the shared entry point for web, mobile, partner, or other clients. The gateway may route to multiple services, authenticate, rate-limit, enforce access control, translate protocols, and aggregate results. For that reason, the gateway is also the **public contract boundary**: what clients are allowed to know about the system and can reliably act upon.

Imagine the same commerce application calling three capabilities:

- Catalog Service returns an error structure with `code` and `message` when a product is not found.
- Order Service returns a plain English string when order input is invalid.
- Payment Service returns an internal error message containing an exception class name and a SQL query when something fails.

If the gateway passes these responses through verbatim, clients must parse a different format for every endpoint. Whenever a service swaps frameworks, paths, exceptions, or schemas, mobile apps can break even though the business API has not changed. Internal errors can even leak sensitive data inadvertently.

Therefore, you must design a **public error contract**: a contract specifying how the system exposes errors, including HTTP status, structured error type, stable machine code, human-facing message, allowed detail fields, retry guidance, and a support correlation identifier.

**Core principles:**
1. Clients rely on explicit contract signals, never free-form message parsing.
2. The gateway translates upstream errors into a consistent public representation when needed, without distorting the true nature of the failure.
3. Errors can be diagnosed via internal logs/traces without exposing stack traces or infrastructure internals to the Internet.
4. Error contracts are versioned, tested, and evolved under change control just like success contracts.

This lesson targets REST/HTTP APIs with microservices and API Gateways. The principles of stable codes, security, compatibility, and traceability still apply to GraphQL, gRPC, or message-based APIs, though status and envelope details adapt to each protocol.

## 2. Distinguishing Business Errors, Protocol Errors, and Infrastructure Errors

Do not treat every error as HTTP 500 or every unmet business goal as "the server crashed."

| Category | Example | Semantic Owner | Typical Response |
| --- | --- | --- | --- |
| Invalid input | Missing required field, wrong value type | API contract / receiving service | 400 or 422 per published convention |
| Authentication | Missing token, invalid token | Authentication layer | 401 with appropriate challenge |
| Authorization | Authenticated but lacks permission | Access policy | 403, or 404 when hiding resource existence by policy |
| Not found | Product ID does not exist | Resource-owning service | 404 |
| Business conflict | Stale order version, reservation already used | Domain service | 409 or 412 depending on mechanism |
| Rate limiting | Rate limit / quota exceeded | Gateway or quota owner | 429 |
| Service temporarily unavailable | Downstream maintenance, overload | Gateway / upstream | 503, sometimes 502 depending on exact error |
| Upstream failed to respond in time | Gateway timed out waiting for upstream | Gateway | 504 when semantically accurate |
| Unexpected internal error | Bug, unhandled exception | Service or Gateway | 500 |
| Undetermined outcome | Payment timed out after request dispatch | Operation-owning service | Pending status / query outcome per contract; never auto-mark `FAILED` |

**Key point:** a communication error is not automatically a final business failure. When the gateway times out calling Payment Service, Payment may have finished processing while the response was lost. Never convert the outcome to `PAYMENT_FAILED` without verification.

### 2.1. End Users, Clients, and Operators Need Different Information

An error response serves three audiences:

- **Client application:** needs HTTP status, a stable error code, structured field validation data, and retry guidance.
- **End user:** needs a clear, safe, localizable message and actionable next steps.
- **Operations engineer:** needs `traceId`/`correlationId`, upstream, route, exception details, logs, and metrics for investigation.

Do not cram all technical diagnostics into a single message string sent to the user. Conversely, a generic `"Something went wrong"` is not enough for a client to tell out-of-stock from unauthorized or overloaded.

### 2.2. HTTP Errors Are Not Business States

For example, a payment initiation API returning `202 Accepted` with an `operationId` is a **successful response acknowledging work acceptance**, even though the payment result is still `PENDING`. When queried later, the operation may return business status `SUCCEEDED` or `DECLINED` per defined schema.

Never use HTTP 500 to represent a legitimate provider payment decline; nor return HTTP 200 just because an exception was caught and an error code was stuffed into the body. HTTP status must accurately reflect HTTP-layer processing per contract.

## 3. What Components Belong in a Public Error Contract?

A well-designed error format answers:

1. **HTTP status:** under which HTTP category was the request rejected or failed?
2. **Error type / machine code:** how does the client reliably identify a specific error class?
3. **Human-readable title/detail:** concise text for humans, never used for client control flow.
4. **Instance or operation identifier:** which request/resource did the error attach to?
5. **Validation details:** which fields are invalid, what kind of violation, and how to display them?
6. **Retry guidance:** is retrying allowed, when, and is idempotency required?
7. **Correlation context:** how can support look up logs/traces without leaking internal architecture?
8. **Compatibility rules:** which fields are guaranteed, which are optional, and how are new error types introduced?

Not everything has to live inside the JSON body. For instance, retry timing can use the **`Retry-After`** header, authentication challenges use **`WWW-Authenticate`**, caching uses **`Cache-Control`**, and request tracing uses a dedicated header per policy.

## 4. Using Problem Details for HTTP APIs

A widely adopted standard is **Problem Details for HTTP APIs**, defined in RFC 9457 (replacing RFC 7807). Its JSON media type is:

~~~http
Content-Type: application/problem+json
~~~

Core Problem Details properties:

| Property | Meaning | Notes |
| --- | --- | --- |
| `type` | URI identifying the problem type | Defaults implicitly to `about:blank` if no custom type is given |
| `title` | Human-readable summary for the problem type | Should not be used for client branching logic |
| `status` | HTTP status code associated with this occurrence | Must match the actual HTTP status sent |
| `detail` | Explanation specific to this error occurrence | Must not contain secrets or stack traces |
| `instance` | URI/reference identifying this specific occurrence | Can use an allowed public path or ID |

The standard allows **extension members** as needed. For example, `errorCode`, `traceId`, `invalidParams`, and `retryable` can be defined as contract extensions.

### 4.1. Validation Error Example

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-73c10
~~~

~~~json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Request validation failed",
  "status": 422,
  "detail": "One or more fields are invalid.",
  "instance": "/orders/requests/req-73c10",
  "errorCode": "VALIDATION_ERROR",
  "traceId": "req-73c10",
  "invalidParams": [
    {
      "name": "items[0].quantity",
      "code": "MIN_VALUE",
      "message": "Quantity must be at least 1."
    },
    {
      "name": "shippingAddress.postalCode",
      "code": "INVALID_FORMAT",
      "message": "Postal code has an invalid format."
    }
  ]
}
~~~

In this example, **`errorCode`** is the API's stable contract code; **`message`** and **`detail`** may be translated or reworded. Clients should inspect `invalidParams[].name` and `code` by convention rather than parsing free-form prose.

Choosing 400 vs. 422 for validation errors depends on the contract. Maintain a consistent distinction: 400 commonly covers malformed syntax or framing; 422 applies when syntax is valid but content violates defined semantic rules. Not every API must use 422; what matters is documenting the criteria clearly.

### 4.2. Resource Not Found Example

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store
~~~

~~~json
{
  "type": "https://api.example.com/problems/resource-not-found",
  "title": "Resource not found",
  "status": 404,
  "detail": "The requested order was not found.",
  "errorCode": "ORDER_NOT_FOUND",
  "traceId": "req-94de2"
}
~~~

Never put SQL queries, table names, unexposed internal primary keys, or database addresses into the body.

### 4.3. Internal Error Example

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-f0be1
~~~

~~~json
{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "detail": "An unexpected error occurred. Please try again later.",
  "errorCode": "INTERNAL_ERROR",
  "traceId": "req-f0be1"
}
~~~

Internal logs can capture stack traces and failing upstreams, while public Internet responses provide only what users need and a log lookup ID. Never return raw exception messages in `detail`.

### 4.4. Is Problem Details Mandatory?

No. An organization might already use a legacy envelope like:

~~~json
{
  "error": {
    "code": "ORDER_NOT_FOUND",
    "message": "Order was not found",
    "requestId": "req-94de2"
  }
}
~~~

If many clients already depend on this contract, do not abruptly switch to `application/problem+json` just to chase a standard. Keep the existing contract in active versions, standardize in new versions, or migrate incrementally. **Stability of published contracts outweighs stylistic preference.**

Problem Details also does not force a response body in every situation. Cases like `204 No Content`, `HEAD`, or dropped connections have distinct HTTP semantics. Authentication challenges may rely on headers; the gateway should not blindly force a body against protocol rules.

## 5. Pragmatic HTTP Status Reference for API Gateways

| Status | Common Meaning | Design Notes |
| --- | --- | --- |
| 400 Bad Request | Request violates syntax or contract framing | Never use 500 for malformed client data |
| 401 Unauthorized | Missing or invalid authentication credentials | For HTTP auth schemes, include `WWW-Authenticate` |
| 403 Forbidden | Request understood, access denied | Do not leak internal permission structure |
| 404 Not Found | Resource absent or disclosure disallowed | Can prevent resource enumeration per policy |
| 405 Method Not Allowed | HTTP method unsupported on this resource | Include `Allow` header per HTTP semantics |
| 408 Request Timeout | Server did not receive full request in time | Do not automatically use for upstream timeouts |
| 409 Conflict | Conflicts with current resource state | E.g., order state disallows cancellation |
| 412 Precondition Failed | `If-Match`/`If-Unmodified-Since` unmet | Useful for optimistic concurrency |
| 413 Content Too Large | Payload exceeds limit | Avoid exposing unnecessary internal thresholds |
| 415 Unsupported Media Type | Request `Content-Type` unsupported | Indicate supported formats if safe |
| 422 Unprocessable Content | Syntax valid, content fails domain rules | Use consistently; avoid mixing arbitrarily with 400 |
| 429 Too Many Requests | Caller exceeded rate limit/quota | Include `Retry-After` if meaningful |
| 500 Internal Server Error | Unexpected error at handling layer | Body must be safe and carry a correlation ID |
| 502 Bad Gateway | Gateway received invalid upstream response | Not every upstream 5xx should become 502 |
| 503 Service Unavailable | Service temporarily unavailable/overloaded | Include `Retry-After` when appropriate |
| 504 Gateway Timeout | Gateway timed out waiting on upstream | Does not imply the upstream business op failed |

HTTP status is part of the contract, yet cannot distinguish every case alone. For example, 409 could mean `ORDER_ALREADY_CANCELLED`, `VERSION_CONFLICT`, or `INVENTORY_RESERVATION_CONFLICT`—each requiring different client action.

### 5.1. Do Not Return HTTP 200 for Every REST Error

An anti-pattern:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "success": false,
  "code": "RATE_LIMIT_EXCEEDED"
}
~~~

Consequences include:

- Proxies and caches misinterpret the outcome as a cacheable success.
- Status-based monitoring misses the errors.
- Default SDKs fail to trigger error-handling paths.
- Clients must parse the body of every single response.
- Observability and SLO metrics become distorted.

If maintaining a legacy API under such a special contract, do not break it blindly. For new REST HTTP APIs, use semantically accurate status codes and structured error bodies.

### 5.2. Do Not Use 500 for Every Business Error

An order request missing `quantity` is not a "broken server." An expired coupon can be legitimately rejected. A payment provider declining a card is not automatically an HTTP 500 from the Order API.

Determine **whether the request is valid**, **what the current business state is**, and **which outcome the API contract defines**.

### 5.3. Do Not Turn Upstream Failures into Client Errors

Suppose the gateway calls Inventory and encounters a connection error. The client did not necessarily send a bad request; returning 400 misleads clients from retrying or reporting a temporary outage. Map to an appropriate public error class—typically 5xx when the system cannot finish processing, or an operation pending state if the workflow was durably accepted.

## 6. How Should the Gateway Map Upstream Errors?

At the public boundary, the gateway knows **public endpoints, routes, policies, authentication, rate limits, and expected contracts**, whereas domain services know detailed business errors. Mapping must respect both roles.

Example table:

| Upstream or Gateway Observation | Suggested Public Response | Notes |
| --- | --- | --- |
| Catalog returns `PRODUCT_NOT_FOUND` per contract | 404 + `PRODUCT_NOT_FOUND` | Preserves stable public code |
| Order returns `INVALID_ORDER_ITEMS` | 422 + `VALIDATION_ERROR` or specific code | Follow clear validation conventions |
| Payment returns explicit `PAYMENT_DECLINED` | Respond per public payment contract | Do not turn a declined transaction into 500 |
| Gateway fails token validation | 401 + `AUTHENTICATION_REQUIRED`/`INVALID_TOKEN` per policy | Include proper challenge; avoid leaks |
| Gateway denies access | 403 or 404 + safe public code | Do not reveal unpermitted resource details |
| Gateway rate limit exceeded | 429 + `RATE_LIMITED` | Include `Retry-After` if helpful |
| Gateway times out waiting on service | 504 + `UPSTREAM_TIMEOUT` | Indicate request outcome may not be final |
| Gateway cannot connect to upstream | 502 or 503 per cause/contract | Do not lump every connection error together |
| Service returns invalid HTML exception page | 502/500 generic public problem | Never leak HTML or stack traces |
| Service returns 500 with internal error code | 500 generic public problem | Log correlation for debugging; do not pass raw through |

**This is a guide, not a mechanical lookup table.** For instance, an upstream 404 might be a misconfigured internal route path (a deployment bug), not a missing `orderId`. The gateway must not forward 404 publicly if doing so misrepresents reality.

### 6.1. Do Not Let Infrastructure Errors Leak into Public Contracts

Information that typically must not leak:

- Internal hostnames, pods, containers, namespaces, or internal IP addresses.
- Service names, framework/library versions, and filesystem paths.
- Connection strings, database names, SQL statements, and stack traces.
- Access tokens, API keys, session cookies, secrets, or card data.
- Raw responses from untrusted upstreams, including proxy HTML error pages.
- Details about other users' accounts or resources.

A debug field helpful in internal logs becomes a security vulnerability inside a public error response.

### 6.2. Should Errors Originate at the Gateway or at Services?

**The gateway should generate errors** for conditions it manages: boundary authentication, global/edge limits, invalid routes, unavailable upstreams, or timeouts.

**Domain services should generate business errors** rooted in domain rules: insufficient inventory, non-cancellable order states, closed payment attempts, and domain validation.

The gateway may normalize public representations and service error codes, yet avoid duplicating domain rules. If rules live only in the gateway, domain changes drift out of sync and the two layers risk making contradictory decisions.

### 6.3. Map by Contract, Not by Exception Strings

Avoid doing:

~~~text
if upstream.message contains "stock":
    return OUT_OF_STOCK
~~~

Message text can change language, wording, wrapping layers, or embed user input. Instead, rely on approved **internal typed error codes**, or map deterministically from status/route/context.

If an upstream lacks a clear contract, the gateway should return a generic public error and log the internal cause rather than guessing a specific business code from free text.

## 7. Designing Stable Client Error Codes

Public error codes are part of the API contract. They must be unambiguous, stable, and documented.

A system might choose:

| `errorCode` | HTTP status | What the Client Should Do |
| --- | ---: | --- |
| `VALIDATION_ERROR` | 400/422 per contract | Highlight fields in `invalidParams` |
| `ORDER_NOT_FOUND` | 404 | Display not-found state or navigate away |
| `ORDER_STATE_CONFLICT` | 409 | Refresh data before attempting a new action |
| `VERSION_CONFLICT` | 409/412 per contract | Fetch latest version and retry safely |
| `PAYMENT_DECLINED` | Per payment contract | Prompt for an alternative payment method |
| `AUTHENTICATION_REQUIRED` | 401 | Trigger login/refresh per auth policy |
| `ACCESS_DENIED` | 403 | Do not auto-retry with the same permissions |
| `RATE_LIMITED` | 429 | Honor `Retry-After`/backoff |
| `SERVICE_UNAVAILABLE` | 503 | Bounded retry if operation is safe |
| `UPSTREAM_TIMEOUT` | 504 | Check operation status if side effects exist |
| `INTERNAL_ERROR` | 500 | Show generic error with correlation ID |

A code must never silently change meaning. If `ORDER_NOT_FOUND` initially means the order does not exist, do not repurpose it for "unauthorized to view order" without reviewing security and compatibility impacts. When semantics change, introduce a new code or clear versioning strategy.

### 7.1. Codes Are for Machines, Messages Are for Humans

Clients should write:

~~~text
if error.errorCode == "VERSION_CONFLICT":
    refreshOrder()
else if error.errorCode == "RATE_LIMITED":
    applyBackoff(error.retryAfter)
else:
    showGenericError()
~~~

Clients should never write:

~~~text
if error.detail == "The order has changed since you opened it":
    refreshOrder()
~~~

`title`/`detail` text can be copy-edited, localized, or changed for UX. Clients must branch on **status, machine codes, and contracted fields**, not English prose.

### 7.2. Should `errorCode` Contain Service Names?

Avoid codes like `INVENTORY_SERVICE_V2_REPOSITORY_TIMEOUT` when infrastructure names are not public concepts. Such codes leak topology and couple clients to service boundaries.

Instead, a public API can return `SERVICE_TEMPORARILY_UNAVAILABLE` or `UPSTREAM_TIMEOUT`, while internal logs record the service, route, cluster, and error class.

For business errors, domain terms like `INVENTORY_OUT_OF_STOCK` are appropriate because they convey meaningful domain concepts to clients, not infrastructure names.

## 8. Validation Errors and Field Path Design

Validation errors often list multiple items. The schema for `invalidParams` must stabilize:

- **`name`/`path`:** pinpoints the invalid input location.
- **`code`:** violation type usable by UI logic.
- **`message`:** human-readable hint, not for branching logic.
- **Optional metadata:** e.g., `min`/`max` if safe to expose and contracted.

Example:

~~~json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Validation failed",
  "status": 422,
  "errorCode": "VALIDATION_ERROR",
  "invalidParams": [
    {
      "name": "items[0].quantity",
      "code": "MIN_VALUE",
      "message": "Quantity must be at least 1.",
      "min": 1
    },
    {
      "name": "shippingAddress.postalCode",
      "code": "REQUIRED",
      "message": "Postal code is required."
    }
  ]
}
~~~

An organization might adopt JSON Pointer like `/items/0/quantity` instead of `items[0].quantity`. Either works, but you must **pick one convention, document escaping/indexing rules, and keep it consistent across all services**.

Never echo raw passwords, tokens, card numbers, or sensitive values inside `invalidParams`. Even logging raw user inputs requires redaction.

### 8.1. 400 or 422?

Choose one consistent convention:

- **400:** missing/malformed data, invalid syntax, failed field constraints.
- **422:** request parsed cleanly, but content cannot be processed per defined validation rules.

Never return 400 in one place and 422 in another for identical errors simply because services use different frameworks. The gateway can normalize them if defined in the contract. Once an API is public, switching 400 to 422 can break SDK/client logic—manage it as a contract change.

### 8.2. Keep Sensitive Policies Out of Validation Messages

Messages like `"Username does not exist"` vs. `"Incorrect password"` during login aid account enumeration. Return threat-model-appropriate auth errors (e.g., invalid credentials) and prevent account existence from being inferred via status, timing, or body differences.

## 9. Authentication and Authorization: Preserving Semantics and Security

**401 Unauthorized** in HTTP indicates missing or invalid authentication. When using HTTP authentication schemes, servers generally return an appropriate **`WWW-Authenticate`** challenge per standards and implementation.

**403 Forbidden** indicates the server understood the request yet refuses authorization. An already-logged-in user can still receive 403 for lacking permissions.

**404 Not Found** may be returned when security policy requires concealing whether a resource exists, provided it aligns with the contract and avoids leaking existence clues through other channels.

Example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Content-Type: application/problem+json
Cache-Control: no-store
~~~

~~~json
{
  "type": "https://api.example.com/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "errorCode": "AUTHENTICATION_REQUIRED"
}
~~~

Auth errors should avoid echoing token contents, signature details, internal algorithms, exact reasons an account exists/does not exist, or sensitive policy evaluation outcomes.

### 9.1. Preventing Leaks via Response Differences

Even with generic bodies, attackers sometimes infer details from status codes, response sizes, or timing differences. Assess your threat model and enforce appropriate rate limits, logging, account lockouts, and challenges. No single JSON error structure solves every side-channel risk alone.

## 10. Rate Limiting and Retry Guidance

Rate limiting is a case where the gateway normally owns the error directly. When limits are exceeded, the gateway returns 429 with a public problem body:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 15
Cache-Control: no-store
~~~

~~~json
{
  "type": "https://api.example.com/problems/rate-limited",
  "title": "Too many requests",
  "status": 429,
  "detail": "Please retry later.",
  "errorCode": "RATE_LIMITED",
  "traceId": "req-0d6f1"
}
~~~

**`Retry-After`** can be expressed in seconds or as an HTTP-date per HTTP semantics. Clients should apply backoff, jitter, retry budgets, and total duration caps rather than hammering hundreds of immediate retries on 429.

### 10.1. How Does 429 Differ from 503?

- **429:** the caller exceeded a rate/quota policy, typically tied to identity, API key, user, tenant, or plan rules.
- **503:** the service is temporarily unable to serve traffic (overload or maintenance), not necessarily because the caller breached their quota.

A gateway must not convert all upstream failures into 429, unfairly blaming clients. Nor should it convert 429 into 500, distorting retry policies and observability.

### 10.2. Retryable Does Not Mean Every Request Is Safe to Replay

Even when the gateway returns 503 or 504, a POST with side effects might have already been processed upstream. Clients need an idempotency key or status lookup before replaying. A `retryable=true` field must never be interpreted as unconditional permission to replay regardless of operation state.

You can define:

~~~json
{
  "type": "https://api.example.com/problems/upstream-timeout",
  "title": "Request timed out",
  "status": 504,
  "errorCode": "UPSTREAM_TIMEOUT",
  "retryPolicy": "CHECK_OPERATION_STATUS",
  "traceId": "req-d4b82"
}
~~~

`retryPolicy` is an illustrative organization-defined extension, not a mandatory RFC 9457 standard field. It needs a documented enum such as `RETRY_WITH_SAME_KEY`, `CHECK_OPERATION_STATUS`, `DO_NOT_RETRY`, never claiming a business outcome failed.

## 11. Timeouts and Undetermined Outcomes

A sequence:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant O as Order Service
    participant P as Payment Service
    C->>G: POST /orders
    G->>O: Create order
    O->>P: Charge(paymentId)
    P->>P: Persist result
    Note over G,P: Gateway deadline expires before response arrives
    G-->>C: Timeout or pending per contract
    P-->>O: Late PaymentSucceeded
    O->>O: Finalize order status
    C->>G: GET /order-operations/{id}
    G->>O: Query status
    O-->>G: CONFIRMED
    G-->>C: Final result
~~~

If an operation was durably accepted and assigned an `operationId`, the API can return `202 Accepted` with a status URL instead of holding the client open until completion. However, the gateway must have proof that **the operation was genuinely accepted**; never synthesize 202 on an upstream timeout without an authoritative status source.

If the gateway does not know whether the operation was created, the public error response must be honest about the uncertainty. The client can retry with the same idempotency key or poll by `operationId` if issued—never minting a new operation for every network retry.

### 11.1. Deadline Propagation

The gateway can enforce an end-to-end deadline; downstreams receive the remaining budget instead of starting fresh full timeouts. Example:

~~~text
Client budget: 2.0 s
Gateway processing elapsed: 0.2 s
Remaining at Order: roughly 1.8 s
Order validation elapsed: 0.3 s
Remaining at Payment: roughly 1.5 s
~~~

Numbers are illustrative. Cancelling an HTTP request or expiring a deadline does not roll back an already-committed payment. Error contracts must distinguish **response timeouts** from **business state**.

## 12. Protecting Public Contracts When Upstreams Change

Microservices may switch frameworks, split deployments, migrate databases, or alter internal error schemas. Public APIs must not break with every internal change.

An **anti-corruption layer at the Gateway/BFF** maps internal errors to the public error model:

~~~text
Internal error:
  inventory.v3.InsufficientAvailableUnitsException
  details: internal warehouse, connection, inventory row...

Public error:
  HTTP 409
  errorCode: INVENTORY_NOT_AVAILABLE
  detail: Requested quantity is not currently available.
  traceId: req-abc
~~~

However, the public error class must accurately match real business conditions. If a service is unreachable due to a database failure, the gateway must never return `INVENTORY_NOT_AVAILABLE` as if stock were confirmed empty.

### 12.1. Owned Mapping Matrix

Maintain a controlled mapping capturing:

- Public route and API version.
- Upstream service/operation that may emit the error.
- Internal typed error or failure classification.
- Public HTTP status and `errorCode`.
- Vetted public `title`/`detail` templates.
- Retry guidance by operation type.
- Security redactions and permitted extensions.
- Owner of the mapping and contract tests.

When adding a new service, teams must not invent a completely different client envelope for routes belonging to the same public API version.

### 12.2. Preventing Mappings from Duplicating Business Logic

The gateway should not compute stock levels, decide card declines, or cancel orders by parsing arbitrary results. Let domain-owning services emit internal business error codes, and let the gateway guard the public representation at the edge.

Mapping can reside in the gateway, a BFF, or a shared error library depending on architecture. **Location matters less than clear ownership and contract consistency.**

## 13. Versioning and Compatibility of Error Contracts

Clients depend on both success and error responses. A seemingly small edit can be a breaking change.

### 13.1. Changes That Typically Break Clients

- Changing the HTTP status for the same condition when clients branch on status.
- Renaming an `errorCode` or changing its meaning.
- Changing a field's type, e.g., `invalidParams` from array to object.
- Switching from a legacy JSON envelope to Problem Details without versioning/migration.
- Removing a client-used field or making a nullable field required incompatibly.
- Switching field-path syntax from `items[0].quantity` to JSON Pointer unannounced.
- Dropping `Retry-After`, causing clients to hammer retries under old policies.
- Changing auth challenge headers incompatibly with SDKs.

### 13.2. Changes That Are Usually Compatible, Yet Require Testing

- Adding an optional extension field without altering existing fields' semantics.
- Improving `detail` clarity when clients **do not** parse prose.
- Adding a sub-error code if clients fall back cleanly on unrecognized codes.
- Adding sanitized public tracing headers.
- Updating docs and examples without changing wire formats.

Never claim every new field is universally backward-compatible: strict JSON decoders or exhaustive schema validators can reject unknown fields. Contracts must specify whether clients **ignore unknown extensions** or handle open schemas.

### 13.3. Designing for Forward-Compatible Evolution

1. Clients should have a **fallback** for unrecognized `errorCode` values.
2. Required vs. optional fields must be declared in OpenAPI/schemas.
3. New codes may be added under existing status codes when appropriate without altering old codes' meanings.
4. For major shifts, plan API versions or dual-support windows.
5. Use canaries/feature flags/monitoring to detect older client errors.
6. Honor deprecation windows matching real client lifecycles.
7. Assign clear ownership for the public error catalog and review every change.

For mobile apps, older versions remain active long after backend releases; contract evolution must track client lifecycles, not only the latest backend release.

## 14. OpenAPI and Error Schemas

OpenAPI should declare error responses just as rigorously as success responses. A schema component can model Problem Details with stable extensions:

~~~yaml
openapi: 3.0.3
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders:
    post:
      responses:
        "201":
          description: Order created
        "422":
          description: Invalid order input
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/PublicProblem"
        "409":
          description: Order state conflict
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/PublicProblem"
        "429":
          description: Too many requests
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/PublicProblem"
        "500":
          description: Internal error
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/PublicProblem"
components:
  schemas:
    PublicProblem:
      type: object
      required: [type, title, status, errorCode]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
          format: int32
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
        errorCode:
          type: string
        traceId:
          type: string
        invalidParams:
          type: array
          items:
            type: object
            required: [name, code]
            properties:
              name:
                type: string
              code:
                type: string
              message:
                type: string
~~~

This snippet is illustrative, not a full API specification. Problem Details schemas often permit extension members; decide upfront how clients handle unknown fields. Headers like `Retry-After`, `WWW-Authenticate`, and `RateLimit` fields must also be documented if used.

### 14.1. Single Source of Truth for the Error Catalog

Maintain a public error code catalog tracking:

| Field | Example |
| --- | --- |
| `errorCode` | `ORDER_STATE_CONFLICT` |
| HTTP status | 409 |
| `type` URI | `/problems/order-state-conflict` |
| Meaning | Action invalid for current order state |
| Retryability | Do not retry identically; reload state |
| Owner | Order API |
| Public fields | `orderId` if permitted, `traceId` |
| Message | Localizable |
| Introduced in | Specific contract version |
| Change policy | Deprecation and migration if breaking |

Documentation, test fixtures, and handler code should stay synchronized via API governance rather than diverging copies across teams.

## 15. Protecting Sensitive Information in Errors

Errors are often scrutinized less than success payloads, yet can leak even more sensitive data:

- Stack traces revealing vulnerable frameworks and versions.
- SQL errors exposing table names, column names, personal data, or queries.
- Auth errors revealing whether an account exists.
- Payment provider messages containing transaction tokens or personal data.
- Gateway echoing the full request URI containing an access token in the query string.
- Debug headers revealing internal hostnames or topology.

### 15.1. Redaction at Every Layer

Filtering cannot rely on the gateway alone. Require:

1. Domain services classifying which fields are safe for public exposure.
2. Gateway allowlists for permitted extensions/headers.
3. Log/trace redaction policies for secrets and PII.
4. `Cache-Control` headers on error responses matched to sensitivity.
5. Monitoring systems avoiding storing raw requests/responses with protected data.

When the gateway receives untrusted raw upstream errors, never copy raw bodies or headers straight out. Headers such as `Set-Cookie`, `Server`, `Via`, debug metadata, or custom internals need explicit proxy policies distinguishing standard headers to keep from internal headers to strip.

### 15.2. Least-Information Principle

Public responses should give clients just enough data to take the right next step, without exposing unnecessary internals. For example, a user lacking access to an order should never see the owner's name, internal tenant ID, or missing role policies.

A generic message with `traceId` fits unexpected failures. For validation errors, highlight only the **publicly permissible** fields and rules so users can fix inputs.

### 15.3. Can `TraceId` Be Exposed Publicly?

A random correlation ID carrying no personal data and granting no access rights is helpful for support. Never expose full internal tracing metadata, sensitive sampling flags, or identifiers encoding system topology unchecked.

Depending on design, a public `requestId` can map internally to `traceId`, letting users share a support reference without exposing the full tracing context.

## 16. Error Contracts in Multi-Tier Gateway and BFF Systems

A system may have an Edge Gateway, a mobile BFF, and internal services. When multiple tiers wrap errors indiscriminately, "nested errors" appear:

~~~json
{
  "error": {
    "code": "BFF_FAILED",
    "details": {
      "error": {
        "code": "ORDER_FAILED",
        "details": {
          "error": "SQL constraint violation..."
        }
      }
    }
  }
}
~~~

This creates unreadable payloads, internal leaks, and topology coupling. Instead, define one **public error representation** at the outer boundary and an internal mappable error model.

Example:

~~~text
Order Service
  Internal: OrderStateConflict(reason=ALREADY_SHIPPED)

BFF
  Domain mapping: ORDER_STATE_CONFLICT

API Gateway
  Public HTTP 409 + Problem Details
  ErrorCode: ORDER_STATE_CONFLICT
  traceId: req-123
~~~

The gateway does not have to re-map errors that are already standardized. If an upstream is a trusted public API component using the approved schema, controlled pass-through works—while the gateway still guards sensitive data and overall contract compliance.

### 16.1. Who Decides HTTP Status?

For business errors, domain services express internal meanings like `ORDER_ALREADY_PAID`, and the public API owner sets the status per endpoint contract. For edge rate limits, routing, and authentication, the gateway is the natural owner.

If two services both emit internal code `NOT_FOUND`—one meaning missing entity, the other meaning misrouted upstream path—mapping cannot key off the string `NOT_FOUND` alone. **Operation context** and typed failure classification are required.

## 17. Error Handling in Java/Spring Boot

Spring Framework 6 and Spring Boot 3 support **`ProblemDetail`**, usable for Problem Details responses. Example controller advice:

~~~java
import java.net.URI;
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class PublicErrorHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<ProblemDetail> handleNotFound(
            OrderNotFoundException ex) {

        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.NOT_FOUND);

        problem.setType(URI.create(
            "https://api.example.com/problems/order-not-found"));
        problem.setTitle("Order not found");
        problem.setDetail("The requested order was not found.");
        problem.setProperty("errorCode", "ORDER_NOT_FOUND");

        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(problem);
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ProblemDetail> handleUnexpected(
            Exception ex) {

        String publicRequestId = UUID.randomUUID().toString();

        // Log full exception details internally only,
        // along with requestId or related trace context.
        ProblemDetail problem =
            ProblemDetail.forStatus(
                HttpStatus.INTERNAL_SERVER_ERROR);

        problem.setType(URI.create(
            "https://api.example.com/problems/internal-error"));
        problem.setTitle("Internal server error");
        problem.setDetail(
            "An unexpected error occurred. Please try later.");
        problem.setProperty("errorCode", "INTERNAL_ERROR");
        problem.setProperty("traceId", publicRequestId);

        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .body(problem);
    }
}
~~~

This snippet illustrates response construction, not complete security, logging, and tracing. In production:

- Generate `requestId` early at the gateway/request filter, propagate it across layers, and log the same ID—never mint unrelated IDs in multiple places.
- Add dedicated handlers for validation, authentication, authorization, rate limits, and known business exceptions.
- Configure and test `Content-Type` serialization as `application/problem+json` if adopted.
- Log unexpected exceptions with redaction; avoid logging request bodies holding secrets.
- Never pass `ex.getMessage()` directly as public `detail`.
- Avoid catching `Exception` into 500 if the HTTP framework needs to preserve contract errors like 405 or 415.
- With Spring Security, authentication/access-denied failures occur in the filter chain and require dedicated handlers beyond `@RestControllerAdvice`.
- Gateway error mapping must also handle failures occurring **before** requests reach any controller.

### 17.1. Validation Handler

A validation handler collects framework field errors, translates field paths to the public convention, and returns a problem body:

~~~json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Validation failed",
  "status": 422,
  "errorCode": "VALIDATION_ERROR",
  "invalidParams": [
    {
      "name": "quantity",
      "code": "MIN_VALUE",
      "message": "Must be at least 1."
    }
  ]
}
~~~

Never expose Java class names like `MethodArgumentNotValidException` or unstable internal constraint names to clients. Handle localized field labels in the presentation layer or per API contract.

### 17.2. How Does an API Gateway Differ from Controller Advice?

A gateway rarely has Java controllers for every endpoint. Errors occur during route matching, filters, upstream proxying, circuit breaking, or rate limiting. You need an error translator in the gateway pipeline adhering to the same public schema.

With Spring Cloud Gateway, Envoy, NGINX, or managed gateways, error customization mechanisms differ. Never assume a downstream `@RestControllerAdvice` handles timeouts generated by the gateway itself.

## 18. Handling Upstream Responses in a Controlled Way

A gateway can apply this pipeline:

~~~mermaid
flowchart TD
    A["Receive client request"] --> B["Auth / policy / rate limit"]
    B --> C{"Gateway rejects?"}
    C -- "Yes" --> D["Generate public problem per contract"]
    C -- "No" --> E["Call upstream within deadline"]
    E --> F{"Upstream outcome?"}
    F -- "Success" --> G["Return success response per contract"]
    F -- "Known domain error" --> H["Map typed error to public code/status"]
    F -- "Invalid/internal response" --> I["Sanitize -> generic public problem"]
    F -- "Timeout / connect failure" --> J["Classify gateway error; do not guess business outcome"]
    D --> K["Attach requestId, safe headers, metrics"]
    H --> K
    I --> K
    J --> K
~~~

Successes and failures in this pipeline must be consistently observable via status codes, traces, and metrics. If an upstream response body is oversized or unparseable, enforce memory limits, timeouts, and safe fallbacks rather than attempting unbounded parsing.

### 18.1. Fallback When Upstream Responses Violate Schema

If a downstream returns an HTML error page or unexpected JSON, never pass the raw body to clients. Emit a generic public problem and log route/trace internally. This is why **contract tests between the gateway and upstreams** are needed alongside client–gateway tests.

### 18.2. Fallbacks Must Never Fabricate Business Outcomes

If Payment Service does not respond, the gateway must never guess `PAYMENT_DECLINED` or `PAYMENT_SUCCEEDED`. Returning a generic `UPSTREAM_TIMEOUT`/`UNKNOWN` communication status with instructions to check operation status is honest. With state tracking, a BFF or Order workflow can safely expose `PENDING`.

## 19. Documenting Retryability and Idempotency

Clients need to know which errors can be retried. Yet retryability depends on both **error class** and **operation type**.

Examples:

- GET product returning 503: usually safe for budgeted retries.
- POST order creation returning 504: order might already exist; retry safely only with the same idempotency key or status polling.
- 422 validation: fix input; never retry the identical payload.
- 409 state conflict: fetch fresh state before issuing another action.
- 429: honor `Retry-After` and rate-limit policies.
- 401: re-authenticate per flow; avoid refresh loops.
- 403: never increase retries to bypass missing permissions.

Maintain a public retry policy table:

| `errorCode` | Default Retry | Condition |
| --- | --- | --- |
| `VALIDATION_ERROR` | No | Fix input data |
| `ACCESS_DENIED` | No | Permissions must change |
| `RATE_LIMITED` | Bounded | Honor `Retry-After`/backoff |
| `SERVICE_UNAVAILABLE` | Conditional | Only replay-safe operations |
| `UPSTREAM_TIMEOUT` | Conditional | Query operation or reuse same idempotency key |
| `VERSION_CONFLICT` | Do not retry blindly | Refresh state and verify action |
| `INTERNAL_ERROR` | Operation-dependent | Never auto-replay unknown side effects |

Document this alongside endpoints; never claim "all 5xx errors are retryable."

### 19.1. `Idempotency-Key` in Public Contracts

If POST APIs support idempotency, document explicitly:

- Key scope across tenant/account/operation.
- How many retries the key remains valid across.
- Behavior if the same key is sent with a different payload.
- Behavior when the initial request is still in-flight.
- Key retention window.
- How to query results after a client timeout.

A header named `Idempotency-Key` does not guarantee deduplication on its own; the operation-owning service must enforce durable, concurrency-safe idempotency.

## 20. One Error Response Format Does Not Mean One Message for Everyone

For UX, clients can map error codes to localized messages:

~~~text
ORDER_NOT_FOUND -> "Order not found"
RATE_LIMITED -> "You are sending requests too fast, please try again later"
INTERNAL_ERROR -> "The system is experiencing an issue, please try again later"
~~~

Messages maintained in apps or localization catalogs can evolve without breaking public `errorCode`s.

If servers localize `detail` via `Accept-Language`, keep machine-readable fields stable and prevent `detail` text from becoming branching keys. Escape untrusted user data rendered inside error UIs to avoid injection vulnerabilities.

### 20.1. Error Codes Need Clear Lifecycles

Classify error codes into:

- **Public stable:** clients may branch on them in code.
- **Public generic:** display-only; clients need minimal branching.
- **Internal diagnostic:** restricted to logs/traces, never sent externally.

If an internal code leaks publicly across releases, clients may quietly depend on it as a de facto contract even if undocumented. Control responses from day one.

## 21. Testing Error Contracts

A well-formatted unit-test error does not prove the gateway protects the contract end-to-end. Test across layers:

### 21.1. Unit Tests

- Domain exceptions map to exact public status/code/body.
- Validation converters format field paths and codes consistently.
- Unknown errors yield a safe `INTERNAL_ERROR`.
- Responses exclude `ex.message`, stack traces, SQL, and secrets.
- `Retry-After` and `WWW-Authenticate` headers appear when appropriate.
- `Content-Type` is accurate.
- Optional fields omit or populate per contract.

### 21.2. Gateway ↔ Downstream Contract Tests

- Upstreams emit known typed errors and the gateway maps them stably.
- Upstreams alter error text while keeping codes; public behavior stays intact.
- Upstreams return 404 due to wrong internal route; gateway does not infer `ORDER_NOT_FOUND`.
- Upstreams return HTML errors; gateway emits a generic public problem.
- Upstreams return malformed schemas; gateway falls back safely.
- Upstreams time out; gateway emits 504/appropriate response without claiming operation failed.
- Internal headers/secrets do not leak through the proxy.

### 21.3. Public API ↔ Client Contract Tests

- Every endpoint's error responses are declared in OpenAPI.
- Clients fall back gracefully on unknown `errorCode` values.
- Clients do not parse `title`/`detail`.
- Clients handle 400/401/403/404/409/422/429/5xx per HTTP semantics.
- Clients obey `Retry-After` and retry budgets.
- Older mobile versions do not crash when new optional fields appear.
- `type`/`status`/`detail`/`invalidParams` schemas match documentation.

### 21.4. Security Tests

- Auth errors do not allow account enumeration.
- 403/404 responses do not leak other users' resource info.
- Bearer tokens, cookies, and card details are never echoed back.
- 5xx responses exclude stack traces and internal hostnames.
- Raw upstream bodies with sensitive details are stripped.
- Correlation IDs contain no private information.
- Sensitive error responses are never inadvertently publicly cached.

### 21.5. Fault-Injection Tests

- Downstream drops connections mid-request.
- Timeouts occur after upstream commits an operation.
- DNS or TLS failures on a route.
- Gateway enforces rate limits.
- Circuit breakers open and close.
- Upstream returns unparseable or oversized bodies.
- After recovery, client retries produce no duplicate side effects.

**Verification extends beyond HTTP status codes**: also verify data integrity, operation state, audit logs, and business invariants whenever errors touch transactions.

## 22. Observability: Public Errors Must Be Traceable to Internal Causes

Correlation IDs connect client-visible errors to internal logs and traces.

A structured internal log line might contain:

~~~json
{
  "requestId": "req-94de2",
  "traceId": "trace-abc123",
  "routeId": "orders-public-api",
  "upstreamService": "orders",
  "internalError": "DbConnectionPoolExhausted",
  "publicStatus": 503,
  "publicErrorCode": "SERVICE_UNAVAILABLE",
  "durationMs": 840
}
~~~

This is an internal log example, never a client payload. In production, redact secrets and PII. If `routeId` or `upstreamService` is sensitive per threat model, restrict it to access-controlled observability systems.

### 22.1. Metrics to Track

| Metric | Purpose |
| --- | --- |
| Public 4xx by route/`errorCode` | Spot validation/auth/quota issues and client UX friction |
| Public 5xx by route/`errorCode` | Detect infrastructure faults and regressions |
| Gateway ↔ upstream status mapping | Spot discrepancies between internal and public errors |
| Upstream connect/read timeouts | Diagnose network/deadline issues |
| Rate-limit rejection rate | Evaluate quotas and capacity |
| Error translation failures | Catch unsupported internal schemas |
| Unknown public error codes | Detect client/contract drift |
| p95/p99 response latency | Correlate latency spikes with errors and retries |
| Pending business operations | Ensure accepted async work isn't stranded |
| Duplicate side effects | Catch business bugs caused by retries |

When computing SLOs, explicitly define which client-caused 4xx responses are excluded from availability denominators. Never "hide" 5xx failures by converting them to 200 just to keep dashboards green.

### 22.2. Trace Sampling During Errors

Many tracing systems sample traffic, so not every request retains a full trace. When returning a public `traceId`, ensure logs/correlation remain searchable even if detailed spans were unsampled. Do not guarantee users can look up full traces by ID if retention/sampling drops them.

## 23. Caching, Proxies, and Overlooked Side Effects

HTTP statuses and headers affect CDNs, proxies, and caches:

- Returning 200 when rate-limited risks caching error payloads as valid responses.
- Some caches store 404s by default or configuration; sensitive APIs need explicit policies.
- User-specific public errors should normally carry `Cache-Control: no-store`.
- Never alter statuses in ways that break conditional requests like 304 or 412.
- Never copy upstream headers blindly; they may carry `Set-Cookie` or debug metadata.

If a user-specific API error gets shared-cached across users, both security and correctness fail. Align caching policies across URLs, authorization, `Vary`, and gateway-managed headers.

## 24. How Do GraphQL and gRPC Differ?

Stable codes, security, and retry classification still apply, though wire representations differ from REST.

### 24.1. GraphQL

GraphQL typically reports errors in a structured `errors` array, often over HTTP 200 because GraphQL processed the request at the protocol layer. Never force REST 4xx/5xx rules blindly onto every GraphQL response. Document `errors[].extensions.code`, `path`, partial data rules, auth handling, and logging policies.

Distinguish transport/protocol errors from resolver errors and business errors. Never expose stack traces via `errors[].extensions`.

### 24.2. gRPC

gRPC defines status codes like `INVALID_ARGUMENT`, `NOT_FOUND`, `PERMISSION_DENIED`, `UNAVAILABLE`, and `DEADLINE_EXCEEDED`. A gateway translating gRPC to REST must map semantically, not mechanically.

For instance, `DEADLINE_EXCEEDED` does not prove a side effect never happened. If mapped to HTTP 504, preserve the contract indicating undetermined state and how to poll operation status.

### 24.3. Event/Message APIs

Message handlers usually lack synchronous HTTP responses. Use typed failures, retry policies, DLQs, idempotency, and stable status event schemas. Never publish internal stack traces into partner-facing events. A processing failure caused by downstream overload is not the message sender's fault if the message schema was valid.

## 25. Complete Example for an Ordering System

Assume the public endpoint is `POST /orders`. The gateway authenticates the client, forwards to Order Service, and Order calls Inventory and Payment.

### Scenario A — Missing `quantity` Field

Order emits a typed validation error. Gateway returns 422 per contract:

~~~json
{
  "type": "https://api.example.com/problems/validation-error",
  "title": "Validation failed",
  "status": 422,
  "errorCode": "VALIDATION_ERROR",
  "invalidParams": [
    {
      "name": "items[0].quantity",
      "code": "REQUIRED",
      "message": "Quantity is required."
    }
  ],
  "traceId": "req-a101"
}
~~~

Client highlights the field and does not retry the identical payload.

### Scenario B — Insufficient Stock

Inventory detects insufficient stock and returns a domain error. Order rejects placement and the gateway returns public code `INVENTORY_NOT_AVAILABLE` per business contract. This is an explicit business failure, not a timeout.

Client suggests lowering quantity or picking another item.

### Scenario C — Slow Payment Provider

Order persisted `operationId`, yet payment confirmation is pending. If the contract supports async processing, the client receives `202` + `operationId` with status `PENDING` and polls status. If the gateway genuinely cannot tell whether the operation was created, it must return an honest communication error instead of fabricating `payment declined`.

### Scenario D — Overloaded Gateway

Gateway returns 503 or equivalent policy response, optionally with `Retry-After`. Never remap this to `VALIDATION_ERROR` or blame a valid client request.

### Scenario E — Service Changes Internal Error Schema

Order Service upgrades its framework and alters exception wording. The gateway still emits the same public code, status, and schema because the contract did not change. Contract tests catch unmapped errors early, while a safe generic fallback covers anything unrecognized.

## 26. Process for Establishing an Organizational Error Contract

**Step 1 — Define the public API surface:** Which endpoints/versions face external clients? Who owns each API?

**Step 2 — Choose representation:** Problem Details or existing envelope, required/optional fields, `Content-Type`, related headers.

**Step 3 — Standardize status semantics:** Agree on 400/401/403/404/409/422/429/5xx and domain-specific edge cases.

**Step 4 — Build the public error catalog:** Stable codes, type URIs, statuses, descriptions, retry guidance, owners.

**Step 5 — Design internal-to-public mapping:** Classify failures first, map by route/operation and typed code, with a safe generic fallback for unknown errors.

**Step 6 — Security policy:** Field allowlists, redaction, auth handling, caching, headers, and secret controls.

**Step 7 — Write OpenAPI/contracts:** Shared schemas; document examples for key errors and optional extensions.

**Step 8 — Build appropriate libraries/middleware:** Share serialization, `traceId` propagation, and known-error mapping without forcing all domains into one rigid exception hierarchy.

**Step 9 — Test across tiers:** Unit, Gateway–upstream contract, consumer contract, security, and fault-injection tests.

**Step 10 — Operate and evolve:** Track metrics, `errorCode` drift, SLAs/SLOs, deprecations, and breaking-change workflows.

A shared library helps standardize conventions, but avoid turning the gateway into the sole owner of all business logic.

## 27. Common Mistakes to Avoid

1. **Returning HTTP 200 with `success=false` for all REST errors.** Breaks HTTP semantics, caches, metrics, and SDKs.
2. **Returning 500 for every error.** Prevents clients from distinguishing invalid input, auth, conflicts, rate limits, and real outages.
3. **Passing raw upstream bodies publicly.** Leaks stack traces, SQL, hostnames, tokens, or other users' data.
4. **Using `ex.getMessage()` as public `detail`.** Exception strings are rarely safe for end users or security boundaries.
5. **Branching client logic on message prose.** Localization and copy edits break clients.
6. **Naming public codes after classes/frameworks.** Couples clients to internal technology choices.
7. **Changing `errorCode` or status without compatibility management.** Breaks older clients.
8. **Ignoring `Retry-After` and retry budgets.** Clients trigger retry storms.
9. **Treating upstream timeouts as business failures.** Causes duplicate payments or orders.
10. **Conflating 401 and 403 arbitrarily.** Corrupts authentication refresh flows and permission handling.
11. **Lacking fallbacks for unknown errors.** Gateway leaks HTML or unparseable internals.
12. **Putting every internal error into the public catalog.** Expands attack surface and compatibility burden unnecessarily.
13. **Not testing `invalidParams` schemas.** Web/mobile cannot highlight invalid fields reliably.
14. **Failing to block public caching on sensitive error responses.** Risks proxy/CDN data leaks.
15. **Testing only controller-thrown errors.** Gateways, reverse proxies, and auth filters also generate errors.
16. **Omitting traceable `traceId`/`requestId` values.** Support cannot pinpoint root causes.
17. **Allowing old clients to crash on unknown codes.** Blocks safe API evolution.
18. **Marking all 5xx responses `RETRYABLE`.** Risks replaying non-idempotent side effects.
19. **Guessing domain errors from text strings at the gateway.** Breaks when wording or schemas change.
20. **Misaligning `type`/`status`/`errorCode` between logs and responses.** Makes debugging ambiguous.

## 28. Hands-On Exercises

### Exercise A — Standardizing Errors Across Three Services

Catalog returns:
~~~json
{"error":"missing product","id":"P01"}
~~~

Order returns:
~~~json
{"code":"ERR_ORDER_STATE","message":"cannot cancel"}
~~~

Payment returns:
~~~json
{"exception":"SQLTimeoutException","sql":"SELECT ..."}
~~~

Design a public error envelope and mappings for these cases. Specify exactly what **must not** leak externally. Define stable `errorCode`s and retry policies.

### Exercise B — Migrating a Legacy API to Problem Details

An older mobile app expects HTTP 200 with an `errorCode` field in the body. Propose a migration plan to accurate HTTP statuses and `application/problem+json` without breaking un-updated apps. Address versioning, feature rollouts, compatibility tests, and deprecation.

### Exercise C — Returning 404 or 403?

User A calls `GET /orders/{id}` with User B's order ID. Discuss when to return 403 vs. 404 to prevent resource disclosure. Cover enumeration risks, logging, and contract consistency.

### Exercise D — Gateway Timeout After Payment

Client sends `POST /payments` with an idempotency key; Payment may have processed it, yet Gateway returns 504. Design the `errorCode`, retry guidance, status lookup, and client UI for the undetermined state. Never conclude payment failed from a timeout alone.

### Exercise E — Automated Contract Tests

Write at least five test cases verifying:
- public schema accuracy;
- unknown errors are sanitized;
- 429 includes retry guidance;
- 401 includes an auth challenge;
- older clients handle newly introduced codes;
- error bodies leak neither secrets nor topology.

## 29. Self-Check Questions

1. Why is error formatting part of the public contract rather than just a UI concern?
2. Which error types should the API Gateway generate directly?
3. Which error types should domain services own?
4. What are the core fields of RFC 9457 Problem Details?
5. How does `errorCode` differ from `title` and `detail`?
6. When does 400 differ from 422 under a contract?
7. How do 401, 403, and 404 differ in security roles?
8. Should a gateway always forward an upstream 404 as a public 404?
9. Why does 504 not prove a payment transaction failed?
10. How should clients react to 429?
11. Why must raw exception messages not appear in responses?
12. How can changing an `errorCode` or status become a breaking change?
13. How should clients handle an unrecognized public error code?
14. Which `Content-Type` applies when using Problem Details?
15. Why must `traceId` exclude private data or system topology?
16. What must Gateway–upstream contract tests verify when an upstream changes its schema?
17. How can an error response leak sensitive data via caching?
18. How do GraphQL and gRPC differ from REST in representing errors?
19. When should `202`/`PENDING` be returned instead of a guessed business result?
20. Give an example where a generic public error is preferable to a detailed error message.

## 30. Implementation Checklist

- [ ] API publishes a documented error representation and matching `Content-Type`.
- [ ] HTTP status codes accurately reflect error semantics.
- [ ] Public `errorCode`/`type` values are stable, documented, and owned.
- [ ] Clients never parse `title`/`detail` for logic.
- [ ] Validation fields follow a uniform path schema.
- [ ] Authentication challenges, authorization, and status codes are handled accurately.
- [ ] Rate limits return 429 with `Retry-After` where appropriate.
- [ ] 5xx/timeouts are never auto-converted into business failures.
- [ ] Retry policies require idempotency/status lookup for side effects.
- [ ] Unknown upstream errors map safely to a generic public problem.
- [ ] Stack traces, SQL, hostnames, tokens, and PII are stripped from responses.
- [ ] Public `requestId`/`traceId` supports debugging without leaking secrets.
- [ ] Headers, cookies, caching, and proxy policies are controlled.
- [ ] OpenAPI schemas include common errors, examples, and optional extensions.
- [ ] Compatibility, deprecation, and versioning rules are established.
- [ ] Contract tests cover the gateway, services, clients, and auth filters.
- [ ] Fault tests cover upstream timeouts, 502/503/504, and malformed schemas.
- [ ] Metrics track public statuses, `errorCode`s, and upstream causes.
- [ ] Existing error formats are never changed without a migration plan.

## 31. Conclusion

**An API Gateway must protect the public contract rather than accidentally exposing internal errors from backend microservices.** A solid public error contract provides accurate HTTP statuses, stable machine codes, clear yet safe descriptions, documented extensions, valid retry guidance, and usable correlation IDs.

Problem Details is a useful standard, yet preserving API semantics and backward compatibility for published consumers matters far more. The gateway should map internal errors by typed contract, apply safe generic fallbacks for unknown failures, never infer business failure from timeouts, and block infrastructure details from leaking through bodies or headers.

When error codes, schemas, mappings, security, versioning, and contract tests are designed cohesively, teams can evolve internal services freely while web, mobile, and partner clients continue seeing **a reliable, stable contract they can handle automatically**.
