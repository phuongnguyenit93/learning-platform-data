# Status Codes, Structured Errors, and Diagnostic Context in Synchronous Microservices Communication

> **Context:** Software Design Architecture → System Architecture → Microservices → Synchronous Communication.  
> **Goal:** Design consistent and useful error response contracts for HTTP APIs when multiple services call each other; distinguish caller errors, business errors, system errors, and dependency errors; use status codes, structured error documents, and correlation context so consumers handle errors properly and operations teams can pinpoint root causes.

## 1. Why Is a Single HTTP Status Code Not Enough?

In Microservices, a user request may traverse an API Gateway, Ordering, Inventory, Payment, and an external provider. Seeing only HTTP 500 at the gateway does not reveal whether the request failed due to invalid input, invalid order state, missing permissions, network timeout, connection pool exhaustion, or a provider executing the transaction while dropping the response.

Example:

~~~text
Mobile Client
    |
    v
API Gateway
    |
    v
Ordering Service ------> Inventory Service
    |
    v
Payment Service -------> External Payment Provider
    |
    v
Order Repository
~~~

A call to Payment may return HTTP 504 at Ordering because the deadline expired. Yet **504 does not prove the provider did not process the payment**. The provider may have succeeded while the response was lost in transit. If the client automatically retries the payment creation command with a new transaction ID, the buyer risks being charged twice.

A good error contract must answer four questions:

1. **Did the request achieve its promised outcome?** If not, is it a confirmed failure or an unknown outcome?
2. **What category is the cause?** Input, authorization, state conflict, load limit, internal bug, or dependency?
3. **What should the consumer do next?** Fix input, log in, re-read the resource, stop, conditionally retry, poll an operation, or contact support?
4. **What trail can operations teams follow?** Request ID, trace ID, stable error code, route, involved dependency, timestamp, and logs/metrics/traces.

Accordingly, an error response in a distributed system has three coordinated layers:

- **HTTP status**: classifies the outcome at the protocol level.
- **Structured error body**: specifies the error type, machine-processable code, semantics, and safely disclosable details.
- **Diagnostic context**: links the external request to internal logs, traces, metrics, and operations.

Never use the body to mask an incorrect HTTP status, nor rely solely on the HTTP status to drive every business branch.

## 2. Separating Protocol Errors, Business Errors, and Infrastructure Errors

| Layer | Question | Example | Expected Output |
|---|---|---|---|
| **Transport/protocol** | Is the HTTP request valid and understood? | Malformed JSON, unsupported Content-Type | 400 or 415 with clear error |
| **Authentication/authorization** | Who is the actor and are they allowed to act on the resource? | Missing token, tenant does not own order | 401, 403, or 404 per policy |
| **Validation/domain rule** | Is the request meaningful and valid for the current state? | Negative quantity, cancelled order cannot be submitted | 422 or 409 per convention |
| **Concurrency/precondition** | Is the data the consumer relied on still fresh? | If-Match uses a stale ETag | 412 or 409 depending on contract |
| **Capacity/rate limit** | Can the system accept more work right now? | Quota exceeded or system shedding load | 429 or 503 with appropriate retry signals |
| **Internal/server failure** | Could the server not fulfill its promise due to an unexpected fault? | Code bug, DB unavailable | 500 or appropriate 5xx code |
| **Downstream failure** | Did a dependent service fail to respond? | Gateway did not receive a valid or timely response | 502/503/504 based on position and semantics |
| **Business outcome** | Did the task conclude with a validly modeled business outcome? | Payment legitimately declined by bank | May be a business outcome, not automatically 500 |

Notice the last point: **payment declined is not automatically HTTP 500**. If the API means "attempt payment and return the decision", a `DECLINED` result can be a valid processed outcome, paired with HTTP 200 and an explicit status. If the API promises "create a paid resource" and the business condition is not met, the contract can use 409/422. Contract consistency matters more than mechanically attaching one status code.

Distinguish three further states:

- **Success confirmed:** Action is confirmed complete per postconditions.
- **Failure confirmed:** Definitely known that the request was rejected or did not complete per rules.
- **Outcome unknown:** Request/response was lost or timed out after side effects may have occurred; requires status lookup, idempotency, and reconciliation.

The unknown state is a defining characteristic of synchronous network communication.

## 3. Map of HTTP Status Code Families

| Family | Core Meaning | Notes for Microservices |
|---|---|---|
| 1xx | Interim protocol-level information | Rarely a business result |
| 2xx | Request succeeded per status semantics | 202 only means accepted, not that the workflow completed |
| 3xx | Redirection or cache conditions | 304 relates to conditional requests, not a business error |
| 4xx | Request cannot be fulfilled under published conditions | Many 4xx responses are expected outcomes; do not log them as outages |
| 5xx | Server or serving component could not complete the request | Measure by endpoint, dependency, and user impact |

**A status must be interpreted alongside method, endpoint, and contract.** For example, 404 on `GET /orders/{id}` means the resource does not exist or is masked by policy. However, if Ordering calls Payment and Payment returns 404 because a transaction ID does not yet exist, Ordering must not blindly forward that raw 404 to the user if the outer endpoint is operating on a real order.

Status reflects **the outcome observed at the current API boundary**, not simply a copy of the status from the deepest dependency.

## 4. Choosing the Right Success Codes

### 200 OK

Appropriate for a successful GET, or a synchronous command that has completed and returns a result body.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "ord-2048",
  "status": "CONFIRMED"
}
~~~

This response promises the order has reached `CONFIRMED` per contract. Never return `CONFIRMED` if the system has only enqueued a message that has not yet been processed.

### 201 Created

Appropriate when the request created a resource. Return `Location` if a resource URI exists for client access.

~~~http
HTTP/1.1 201 Created
Location: /orders/ord-2048
Content-Type: application/json

{
  "id": "ord-2048",
  "status": "DRAFT"
}
~~~

### 202 Accepted

The server accepted the request for processing but has not finished yet. Commonly used with long-running workflows, returning an operation ID and tracking URL.

~~~http
HTTP/1.1 202 Accepted
Location: /operations/op-827
Content-Type: application/json

{
  "operationId": "op-827",
  "status": "PENDING",
  "statusUrl": "/operations/op-827"
}
~~~

202 does not prove Payment was captured or Inventory was reserved. Provide a separate API to query final outcome, completion SLA, retention, and retry policy.

### 204 No Content

Appropriate for a successful operation needing no body. Never attach a JSON body to 204. If consumers need a version, operation, or business state, 200 with a body may be easier to consume.

### 304 Not Modified

Used in conditional GETs to optimize caching when the representation has not changed per request conditions; do not treat this as a business error. `ETag`/`If-None-Match` and cache semantics must be implemented consistently.

## 5. Caller Errors: 400, 401, 403, 404, 405, 415, 422

### 400 Bad Request — Request Not Understood or Syntactically Invalid Input

Examples include broken JSON, unconvertible query parameter types, or missing required structural fields per contract.

~~~http
POST /orders
Content-Type: application/json

{"items": [
~~~

Server can return:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/malformed-request",
  "title": "Malformed request",
  "status": 400,
  "detail": "The JSON request body is not valid.",
  "code": "REQUEST_MALFORMED",
  "requestId": "req-782da"
}
~~~

Do not echo the raw JSON content in the error if it contains personal information, tokens, or payment data.

### 401 Unauthorized — Missing Valid Authentication

Although named Unauthorized, in HTTP it represents **missing or invalid authentication credentials**, not authenticated-but-lacking-permissions. With Bearer tokens, the response and `WWW-Authenticate` header must follow the scheme standard in use.

### 403 Forbidden — Actor Identified, Not Permitted

For example, an employee lacking refund permission or a customer attempting to view an out-of-scope order. Clients should not automatically retry 403 until permissions or user context change.

### 404 Not Found — Resource Does Not Exist or Cannot Be Disclosed

`GET /orders/ord-does-not-exist` may return 404. An API may intentionally return 404 instead of 403 to avoid revealing the existence of sensitive resources; this policy must be consistent and must not leak existence via response timing or error details.

### 405 Method Not Allowed

The endpoint exists, but the method is unsupported—for example, `PUT` on a resource allowing only `GET`/`POST`. The response should advertise the `Allow` header per HTTP semantics.

### 415 Unsupported Media Type

Used when the client sends a `Content-Type` unsupported by the endpoint, e.g., `application/xml` to a JSON-only API.

### 422 Unprocessable Content

An option for expressing that a request is syntactically valid but violates data rules, such as a negative quantity or invalid delivery option. Some organizations use 400 for validation; choose a clear convention, apply it consistently, and publish it in OpenAPI.

Example:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 422,
  "code": "ORDER_INPUT_INVALID",
  "detail": "One or more fields are invalid.",
  "invalidParams": [
    {
      "name": "items[0].quantity",
      "reason": "Quantity must be greater than zero.",
      "code": "POSITIVE_VALUE_REQUIRED"
    }
  ],
  "requestId": "req-782db"
}
~~~

**Never return 500** for an anticipated validation error. Doing so causes monitoring to mistake user errors for server outages and can trigger unnecessary client retries.

## 6. Conflict States: 409 Conflict and 412 Precondition Failed

These two codes frequently appear in systems with multiple consumers and concurrent modifications.

### 409 Conflict — Conflict with Current Business State

Examples:

- Requesting `CancelOrder` when the order is already `FULFILLED`.
- `SubmitOrder` while the same workflow is already running and the system disallows a new action.
- Sending an existing idempotency key with a different payload.
- Creating a reservation that conflicts with stock conditions per contract.

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order cannot be cancelled",
  "status": 409,
  "code": "ORDER_STATE_CONFLICT",
  "detail": "The order is already fulfilled.",
  "currentStatus": "FULFILLED",
  "requestId": "req-782dc"
}
~~~

Expose `currentStatus` only if the actor is authorized to read that state. 409 usually signals that the client should **re-read the resource or adjust behavior**, not automatically retry identically.

### 412 Precondition Failed — HTTP Precondition No Longer Holds

For instance, a client reads Order version 7 and sends a `PATCH` or command with `If-Match: "7"`, but the order now has ETag `"8"`.

~~~http
POST /orders/ord-2048/submit
If-Match: "7"
~~~

The server can return:

~~~http
HTTP/1.1 412 Precondition Failed
ETag: "8"
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/stale-resource",
  "title": "Resource version changed",
  "status": 412,
  "code": "RESOURCE_VERSION_MISMATCH",
  "detail": "Reload the order before submitting it.",
  "requestId": "req-782dd"
}
~~~

If the contract uses `expectedVersion` in JSON instead of HTTP preconditions, an organization may use 409; document the distinction clearly. **Idempotency prevents repeating the same intent, whereas version checks prevent acting on stale state**—they are two distinct mechanisms.

Never "resolve" a conflict by having the client blindly submit the new version without inspecting the business changes that occurred.

## 7. 429 Too Many Requests and 503 Service Unavailable

### 429 — Requestor-Side Limit or Published Quota Exceeded

When a client, tenant, or API key exceeds its quota, return 429. If you can determine when to retry, include `Retry-After`.

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 20
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Too many requests",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "detail": "Request rate exceeds the allowed limit.",
  "requestId": "req-782de"
}
~~~

`Retry-After` can be a number of seconds or an HTTP-date. Clients must still enforce retry caps and deadlines. Do not treat this header as a guarantee that the request will succeed after exactly 20 seconds.

### 503 — Service Temporarily Unavailable

Examples include maintenance, lost processing capacity, an unavailable required dependency, or overload causing the service to shed load. Include `Retry-After` if grounded in a reasonable estimate.

Distinction:

- **429:** the requestor exceeded a limit/quota enforced on the requestor.
- **503:** the server at that moment lacks capacity or is temporarily unable to serve per contract.

Overload errors may require 503; do not force every overload into 429 if it is unrelated to the requestor's quota. Uncontrolled retries on 503 easily worsen load; clients must respect budgets, backoff, and jitter.

## 8. Server/Gateway Errors: 500, 502, and 504

### 500 Internal Server Error

Represents an unexpected failure inside the service: a code bug, broken code invariant, unhandled transaction failure, or unrecoverable internal state.

The public response should be stable and free of stack traces or SQL. Operations teams record details in access-controlled logs with trace IDs.

### 502 Bad Gateway

An intermediary gateway/proxy received an invalid or non-contract-compliant response from an upstream service. For example, a reverse proxy cannot use the reply from a dependent service. It does not mean every upstream HTTP error should be mapped to 502.

### 504 Gateway Timeout

A gateway/proxy did not receive a timely response from upstream. Appropriate when the current server acts as an intermediary and waited past its limit. **A request timeout does not prove the downstream avoided executing side effects.**

### 408 Request Timeout vs. 504

408 typically involves a server waiting for a client to finish sending its request without receiving it in time, whereas 504 is a gateway waiting on upstream. Do not use 408 as a catch-all code for dependency timeouts.

### 502/503/504 in a Call Chain

~~~text
Client -> Gateway -> Ordering -> Inventory

Scenario A: Inventory returns a business 409.
  Ordering must check the contract and map to Ordering's proper outcome,
  not blindly copy 409 mechanically.

Scenario B: Inventory is unavailable; Ordering cannot complete.
  Ordering may return 503 with code DEPENDENCY_UNAVAILABLE.

Scenario C: Ordering operates normally, but Gateway times out
  waiting for Ordering's response.
  Gateway may return 504.

Scenario D: Ordering has an internal bug.
  Ordering returns 500; Gateway typically maps an appropriate status
  and attaches correlation context for its own boundary.
~~~

Choose status codes based on the role and outcome at **the boundary returning the response**, rather than naively copying codes from the deepest layer. Ensure the response status and `body.status` match.

## 9. Designing Structured Errors with Problem Details

For HTTP APIs, **Problem Details for HTTP APIs (RFC 9457)** is a standard error format. Its media type is `application/problem+json`. Core fields:

| Field | Role | Notes |
|---|---|---|
| **type** | URI identifying the problem type | Should be stable; URI can point to documentation |
| **title** | Short, human-readable summary | Should not vary per occurrence of the same `type` |
| **status** | HTTP status code described | Ensure consistency with the actual response status |
| **detail** | Specific explanation of this occurrence | Must not contain secrets/PII or infrastructure details |
| **instance** | URI identifying this specific occurrence | Can be used when it does not expose sensitive data |
| **extension members** | Defined additional properties | E.g., `code`, `requestId`, `invalidParams` |

This format does not require every field to be present. If `type` is omitted, the default semantics is `about:blank`. For APIs with a business taxonomy, design stable `type` URIs and application codes.

Example:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-ID: req-92a1d

{
  "type": "https://api.example.test/problems/order-state-conflict",
  "title": "Order state conflict",
  "status": 409,
  "detail": "The order is not in a state that allows submission.",
  "instance": "/errors/instances/err-3924",
  "code": "ORDER_NOT_SUBMITTABLE",
  "requestId": "req-92a1d",
  "retryable": false
}
~~~

**`type`** identifies the problem class; **`code`** is the machine-processable code in the product's taxonomy; **`requestId`** aids user support and log lookup. The `retryable` field is a contract hint and does not allow clients to ignore deadlines, idempotency, or load conditions.

### How Should the `type` URI Work?

A `type` URI can resolve to documentation describing:

- Error meaning and triggering conditions.
- Typical HTTP status.
- Whether it is retryable and under what conditions.
- What the client should display or do to recover.
- Extension members and their data types.
- Relationship to business workflows or versions.

Keep `type` semantics stable; never use one generic URI for all errors and force consumers to parse the `detail` string. You may define a `type` per error category alongside granular `code` values, provided the taxonomy is published.

### Is a `success=false` Field Needed?

No, if HTTP status and Problem Details already express errors. Forcing every response to have `success=true/false` often leads to returning 200 for errors, confusing gateways, caches, client SDKs, tracing, and monitoring. If a system already has a shared envelope, still keep HTTP statuses and machine-readable codes accurate.

## 10. Catalog of Stable Application Error Codes

HTTP status codes provide only coarse semantics. One endpoint can have several distinct 409 errors: `ORDER_NOT_SUBMITTABLE`, `ORDER_ALREADY_CANCELLED`, `IDEMPOTENCY_KEY_REUSED`. Consumers need to distinguish them via a **stable code**, not by parsing natural-language `detail` text.

Example catalog:

| Code | HTTP | Meaning | Client Action |
|---|---:|---|---|
| `REQUEST_MALFORMED` | 400 | Syntactically invalid body or parameters | Fix request |
| `INPUT_VALIDATION_FAILED` | 422 | Syntactically valid values violating constraints | Display field errors |
| `UNAUTHENTICATED` | 401 | Missing valid authentication | Enter authentication flow |
| `RESOURCE_FORBIDDEN` | 403 | Insufficient permissions | Stop, request appropriate permissions |
| `ORDER_NOT_FOUND` | 404 | Order not found or undisclosed | Notify per policy |
| `ORDER_STATE_CONFLICT` | 409 | Action invalid in current state | Re-read state |
| `IDEMPOTENCY_CONFLICT` | 409 | Existing key reused with different payload | Do not retry same key for a different intent |
| `RESOURCE_VERSION_MISMATCH` | 412 | Stale ETag/version condition | Re-read and decide |
| `RATE_LIMIT_EXCEEDED` | 429 | Rate quota exceeded | Apply backoff and `Retry-After` |
| `DEPENDENCY_UNAVAILABLE` | 503 | Required dependency temporarily unable to serve | Conditional retry if safe |
| `UPSTREAM_TIMEOUT` | 504 | Gateway waited too long on dependency | Check unknown outcome and deadline |
| `INTERNAL_ERROR` | 500 | Unexpected error without exposing internals | Record `requestId`, contact support |

The catalog needs an **owner**, definitions, typical HTTP statuses, retryability, security scope, and contract tests. Never use Java exception class names as public error codes, because refactoring classes changes names even when business semantics stay identical.

One code may appear across multiple endpoints, but never reuse the same code for different meanings. If semantics must change, use a governed migration/versioning process.

## 11. Structured Error Model for Multi-Field Validation

A request may violate several constraints simultaneously: quantity equals 0, invalid currency code, incomplete shipping address. Returning a single generic error tells the client the request is wrong, but UI forms need per-field information to fix it.

Example:

~~~json
{
  "type": "https://api.example.test/problems/validation-failed",
  "title": "Validation failed",
  "status": 422,
  "code": "INPUT_VALIDATION_FAILED",
  "detail": "The request contains invalid values.",
  "invalidParams": [
    {
      "name": "items[0].quantity",
      "code": "GREATER_THAN_ZERO_REQUIRED",
      "reason": "Quantity must be positive."
    },
    {
      "name": "currency",
      "code": "UNSUPPORTED_CURRENCY",
      "reason": "The requested currency is not supported."
    }
  ],
  "requestId": "req-b2c76"
}
~~~

The design must answer:

- Is **`name`** a JSON path, field name, or business field ID? It must be stable for UI mapping.
- Is the per-field **`code`** used for client-side localization?
- Can **`reason`** change language and wording?
- Does the list return all detectable errors or only the first one?
- Cap the number of returned errors to avoid oversized responses or abuse.
- Never echo sensitive values like passwords, tokens, card numbers, or identity numbers.
- Multi-field domain rules should use an object-level code instead of being forced onto an arbitrary field.

Never forward raw error messages from databases or JSON parsers if they might expose internal structures. The API must normalize them into safe messages and codes.

## 12. Diagnostic Context: `requestId`, `correlationId`, `traceId`, and `operationId`

Each identifier serves a distinct purpose.

| ID | Meaning | Where Commonly Used |
|---|---|---|
| **`requestId`** | Identifies one HTTP request at the ingress boundary | Logs, customer support, response headers |
| **`traceId`** | Links spans within one distributed trace | Tracing, log correlation |
| **`spanId`** | Identifies one unit of work within a trace | Per-dependency tracing |
| **`correlationId`** | Links multiple actions within a business journey, if defined by the org | Logs, events, workflows |
| **`operationId`** | Identifies a business task with its own lifecycle | Polling APIs, idempotency/reconciliation |
| **`domain object ID`** | Identifies an order, reservation, or payment | Business queries, authorized audits |

Do not use them interchangeably. One HTTP request can spawn multiple spans. Later retries or lookups have new `requestId`s while sharing the same business `operationId`. A single trace might not span an async workflow lasting several days; links or correlation IDs bridge those milestones.

### Example Flow Across Three Services

~~~text
Request from client:
  X-Request-ID = req-9b10 (issued/validated by ingress)
  traceId      = 4bf92f3577b34da6a3ce929d0e0e4736
  operationId  = submit-ord-2048-v1

Gateway span:
  traceId      = 4bf92f3577b34da6a3ce929d0e0e4736
  spanId       = 00f067aa0ba902b7

Ordering span:
  same traceId, new spanId

Inventory span:
  same traceId, new spanId

Payment span:
  same traceId, new spanId

Later reconciliation:
  new requestId / possibly new trace
  same operationId or business transaction ID
~~~

**W3C Trace Context** specifies propagating `traceparent`/`tracestate` across compatible components. Do not invent custom trace propagation per service if your infrastructure already supports the standard. However, validate and sanitize incoming headers from external boundaries; never let external callers arbitrarily manipulate internal logging/tracing.

### Should `traceId` Be Returned to Clients?

Returning `requestId` safely in headers and Problem Details bodies helps support lookups. Some organizations also expose `traceId`, depending on their threat model and telemetry access controls. Never expose internal span IDs, internal URLs, hostnames, tokens, or sensitive topology. Public data should only suffice to identify the incident.

## 13. Structured Logging to Correlate One Request Across Services

Instead of free-form logs like "Error processing order", emit structured logs with standard fields:

~~~json
{
  "timestamp": "2026-11-11T14:10:18.200Z",
  "level": "ERROR",
  "service": "ordering-service",
  "environment": "production",
  "route": "POST /orders/{orderId}/submit",
  "method": "POST",
  "httpStatus": 503,
  "errorCode": "DEPENDENCY_UNAVAILABLE",
  "requestId": "req-9b10",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "dependency": "inventory",
  "dependencyOperation": "reserveStock",
  "durationMs": 348,
  "retryAttempt": 1,
  "message": "Inventory reservation dependency unavailable"
}
~~~

These fields enable searching by request, route template, error code, and dependency. Separate two layers:

**Public response:** stable message leaking no internal structure; tells the client what to do.

**Internal logs/traces:** technical cause, root exception, dependency, stack trace when appropriate; accessible only to authorized personnel.

Key rules:

- Never log Access Tokens, `Authorization` headers, cookies, passwords, OTP codes, card numbers, or payment payloads.
- Handle emails, phone numbers, addresses, order IDs, and tenant data carefully; apply masking/hashing/access policies per compliance rules.
- Avoid logging raw request/response bodies indiscriminately.
- Use route templates rather than raw paths containing `userId`/`orderId` as metric labels to avoid high cardinality.
- Define retention, access controls, sampling, and redaction policies for telemetry.
- Use UTC or offset timestamps; ensure sufficient clock synchronization for investigations.
- Do not log the same exception with full stack traces at every layer if it creates noise or multiplies logging costs.

For effective root-cause tracing, log at **the point of action ownership** and **boundary translation points**, rather than spamming the same exception everywhere.

## 14. Safe Error Response Templates for Users and Support Teams

A good error response separates machine-readable fields from display text:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
X-Request-ID: req-ef631
Retry-After: 10

{
  "type": "https://api.example.test/problems/dependency-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "DEPENDENCY_UNAVAILABLE",
  "detail": "The request could not be completed at this time.",
  "requestId": "req-ef631",
  "retryable": true
}
~~~

The client can display "Unable to complete the action right now. Please try again later." and provide `requestId` when contacting support. Never return:

~~~json
{
  "error": "java.sql.SQLTransientConnectionException at com.example.orders.OrderRepository.save(...)",
  "databaseHost": "db-prod-private-01",
  "connectionString": "jdbc:postgresql://...",
  "sql": "SELECT ..."
}
~~~

Even when a technical fault is genuine, those details belong in internal telemetry and would expose infrastructure or sensitive data.

### Content Localization

If an API serves multiple locales, keep **`code`/`type` stable** and let clients localize messages by `code`. Server `detail` may be translated per `Accept-Language` when appropriate, but clients must never match Vietnamese/English strings to decide retry or navigation logic.

For example, `ORDER_STATE_CONFLICT` can map to multiple user-friendly messages while its machine semantics stay unchanged.

## 15. Propagating and Translating Errors Across Multiple Services

When Ordering calls Inventory, it should not blindly forward Inventory's raw error payload to the public API. Analyze the boundary:

~~~text
Client -- POST /orders/{id}/submit --> Ordering
                                         |
                                         +--> Inventory.reserve()
                                                    |
                                                    v
                                              Inventory result
~~~

Cases:

**Inventory returns 409 `OUT_OF_STOCK`:** If "out of stock" is an expected business outcome, Ordering can translate it to `ORDER_STOCK_UNAVAILABLE` (409/422 per contract), preserving the meaning that the order cannot be submitted. Do not expose internal stock tables or error codes outside Ordering's public domain.

**Inventory returns 401 due to invalid internal credentials:** This is a service-to-service authentication configuration failure. An external client who logged in properly should not receive 401 as if they need to log in again. Ordering should return an appropriate 5xx error and log/alert on the internal auth failure.

**Inventory returns 404 for an internal reservation ID:** Do not automatically turn this into a 404 for the order if the order exists. Determine whether this indicates workflow state, inconsistency, or an operational error.

**Inventory times out:** Ordering cannot be sure whether the reserve request occurred. For side effects, it can transition the workflow to a verification state; the external response must accurately reflect the business commitment.

**Inventory returns 500:** Ordering may return 503 for an unavailable required dependency, or 500/502 per boundary semantics, while tracking the internal root cause.

An intermediary layer should normalize error codes into **its own contract** while preserving diagnostic linkage in logs and traces. Avoid two extremes: blindly forwarding every error body across services, or collapsing all known errors into `INTERNAL_ERROR` so clients cannot react properly.

## 16. Error Mapping Matrix for a Service Chain

| Upstream/Downstream Condition | Interpretation at Current Service | Returned to Consumer per Contract |
|---|---|---|
| Malformed request body JSON | Cannot parse this API's own request | 400 `REQUEST_MALFORMED` |
| Invalid quantity | Input validation/domain check | 422 `INPUT_VALIDATION_FAILED` |
| Fulfilled order receives cancel request | Domain state conflict | 409 `ORDER_STATE_CONFLICT` |
| Stale ETag | Conditional request failed | 412 `RESOURCE_VERSION_MISMATCH` |
| Inventory reports `OUT_OF_STOCK` | Business outcome of `ReserveStock` | `ORDER_STOCK_UNAVAILABLE` or published outcome |
| Wrong Inventory auth credentials | Service-to-service failure, not client auth | 5xx; log internal error |
| Inventory connection timeout | Dependency did not respond within deadline | 503/504 matching boundary; account for unknown side effect |
| Provider reports duplicate transaction | Possible idempotency replay | Return stored result or 409 if key/payload conflicts |
| Client exceeds quota | Per-client rate limit | 429 and `Retry-After` if available |
| Server lacks capacity | Temporary unavailability | 503 and appropriate retry policy |
| Unexpected bug | Internal failure | 500 `INTERNAL_ERROR` |

This matrix is a recommended model. Specific contracts must align on methods, statuses, retry semantics, and business consequences for each operation. Never rely solely on an HTTP library's or gateway's default codes.

## 17. Retries Must Depend on Error Type, Deadline, and Idempotency

There is no rule saying "whenever you see 5xx, retry immediately". Retries add load precisely when a dependency may be struggling and risk duplicate side effects on POSTs.

| Outcome | Default Handling | Special Conditions |
|---|---|---|
| 400/422 | Do not retry automatically | Only after the request is fixed |
| 401 | Re-establish authentication | May refresh credentials per flow; do not loop infinitely |
| 403 | Do not retry automatically | Retry only after permissions change |
| 404 | Usually do not retry verbatim | With eventual consistency, a dedicated policy may apply |
| 409 | Re-read state or handle conflict | Idempotency replay follows its own contract |
| 412 | Re-read representation/ETag | Do not force a new version without verification |
| 429 | Bounded retry respecting `Retry-After` | Must obey budget and quota policy |
| 500 | Retry only known-safe transient errors | Must know whether the operation is idempotent |
| 502/503/504 | May retry with backoff/jitter | Must weigh unknown side effects and deadline |
| Network timeout | Outcome may be undetermined | Query operation/idempotency before creating a new effect |

A **retry policy** must include:

- Max attempts and total elapsed time.
- Deadline propagation and remaining budget.
- Exponential backoff with jitter.
- Retry budget or rate limiter to prevent retry amplification.
- Retry conditions by status, code, and operation.
- Stable idempotency key for write operations.
- Stop condition when the request deadline expires or the client cancels.
- Telemetry distinguishing original attempts, retry attempts, and final outcomes.

For example, if Gateway, Ordering, and Inventory each retry up to three attempts on the same operation, deepest call volume could reach **3 × 3 × 3 = 27** in the worst case. Designate the primary retry-owning layer rather than multiplying uncoordinated retries at every hop.

## 18. Timeouts Do Not Mean Transactions Failed

Consider a payment creation command:

~~~text
1. Ordering sends Payment.authorize(operationId=op-827).
2. Payment forwards request to Provider.
3. Provider authorizes successfully.
4. Network drops the response.
5. Ordering times out.
~~~

If Ordering returns `PAYMENT_FAILED` and immediately allows a new authorization attempt, duplicate charges or holds can occur. Correct behavior distinguishes:

- **Confirmed success:** transaction confirmed complete.
- **Confirmed decline/failure:** provider declined or guaranteed no processing occurred.
- **UNKNOWN/PENDING:** request may have been processed; query via idempotency key/operation ID.

The contract can let users poll the operation, receive `PENDING`, and update later. If the API promises a synchronous final result, design deadlines and unknown-outcome handling upfront; risk cannot be eliminated by HTTP status codes alone.

**HTTP 504 describes the communication boundary, not the final outcome of a side-effecting transaction.** Structured errors can include `operationId` or `statusUrl` if a record has already been durably stored, sparing the consumer from guessing.

~~~http
HTTP/1.1 202 Accepted
Location: /operations/op-827
Content-Type: application/json

{
  "operationId": "op-827",
  "status": "PENDING_RECONCILIATION",
  "statusUrl": "/operations/op-827"
}
~~~

Return 202 only when the server has actually received and persisted the operation per contract; never arbitrarily turn a network error into 202 when you do not know whether the request was saved.

## 19. Idempotency Keys and Duplicate Request Errors

Idempotency protects clients when retrying after lost responses. Example:

~~~http
POST /payments
Idempotency-Key: pay-ord-2048-v1
Content-Type: application/json

{
  "orderId": "ord-2048",
  "amount": "850000.00",
  "currency": "VND"
}
~~~

Define the contract:

1. Scope the key by actor/tenant and operation to avoid collisions across users.
2. Bind the key to a fingerprint of the meaningful payload; never reuse an old key for a new intent.
3. Same key and same payload replays safely: return the stored result or current operation status.
4. Same key with a different payload: return a conflict error, typically 409 `IDEMPOTENCY_CONFLICT`.
5. Concurrent requests with the same key must coordinate atomically; never run two side effects.
6. Specify key retention TTL, expiration behavior, and how clients query state.
7. When downstream may have succeeded while the response was lost, rely on provider idempotency/lookup or reconciliation.

A structured error code must distinguish **`IDEMPOTENCY_CONFLICT`** from **`ORDER_STATE_CONFLICT`** even though both may return 409. Consumers must handle these two errors differently.

## 20. Java/Spring Boot Design: Mapping Domain Exceptions to Problem Details

Illustrative example using Java 21 and Spring Boot 3.x with Spring MVC. The goal is separating domain exceptions from the HTTP layer while keeping public responses safe.

~~~java
package com.example.ordering.api;

public final class OrderStateConflictException extends RuntimeException {
    private final String orderId;

    public OrderStateConflictException(String orderId) {
        super("Order is not in a submittable state");
        this.orderId = orderId;
    }

    public String orderId() {
        return orderId;
    }
}
~~~

In the domain/application service, check state before submitting:

~~~java
public void submit(String orderId, String actorId) {
    Order order = orderRepository.findById(orderId)
            .orElseThrow(() -> new OrderNotFoundException(orderId));

    authorizationPolicy.requireCanSubmit(actorId, order);

    if (!order.canSubmit()) {
        throw new OrderStateConflictException(orderId);
    }

    order.submit();
    orderRepository.save(order);
}
~~~

Depending on concurrency requirements, optimistic locking, transactions, and idempotency must be applied. This snippet focuses only on where the business exception arises.

### `@RestControllerAdvice` Mapping to `ProblemDetail`

~~~java
package com.example.ordering.api;

import jakarta.servlet.http.HttpServletRequest;
import java.net.URI;
import org.slf4j.MDC;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public final class ApiErrorHandler {

    @ExceptionHandler(OrderStateConflictException.class)
    public ResponseEntity<ProblemDetail> onOrderStateConflict(
            OrderStateConflictException ex,
            HttpServletRequest request) {

        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.CONFLICT);

        problem.setType(URI.create(
                "https://api.example.test/problems/order-state-conflict"));
        problem.setTitle("Order state conflict");
        problem.setDetail("The order cannot be submitted in its current state.");
        problem.setProperty("code", "ORDER_STATE_CONFLICT");
        putDiagnosticId(problem);

        return ResponseEntity.status(HttpStatus.CONFLICT)
                .contentType(MediaType.valueOf("application/problem+json"))
                .body(problem);
    }

    @ExceptionHandler(Exception.class)
    public ResponseEntity<ProblemDetail> onUnexpectedError(
            Exception ex,
            HttpServletRequest request) {

        // Log root cause to controlled internal telemetry;
        // do not expose ex message/stack trace in the public body.
        ProblemDetail problem =
                ProblemDetail.forStatus(HttpStatus.INTERNAL_SERVER_ERROR);

        problem.setType(URI.create(
                "https://api.example.test/problems/internal-error"));
        problem.setTitle("Internal server error");
        problem.setDetail(
                "The request could not be completed at this time.");
        problem.setProperty("code", "INTERNAL_ERROR");
        putDiagnosticId(problem);

        return ResponseEntity.status(HttpStatus.INTERNAL_SERVER_ERROR)
                .contentType(MediaType.valueOf("application/problem+json"))
                .body(problem);
    }

    private void putDiagnosticId(ProblemDetail problem) {
        // Meaningful only when observability properly populates MDC.
        String traceId = MDC.get("traceId");
        if (traceId != null && !traceId.isBlank()) {
            problem.setProperty("traceId", traceId);
        }
    }
}
~~~

This is a mapping pattern, **not a complete production error handler**. Add handlers for validation, authentication/authorization, optimistic locking, rate limits, and upstream failures; enforce a global logging policy to avoid swallowing or duplicating logs; use Spring Security exception handling at the appropriate security filter chain layer. The `request` parameter in the example is where normalized gateway/filter attributes can be read; omit it if unused.

Never expose `ex.getMessage()` directly to the public for unclassified exceptions. System error details can leak SQL, hostnames, or internal class names.

### Framework Error Handling Considerations

JSON parse, binding, and Bean Validation errors are often thrown by Spring MVC before application use cases run. You can extend `ResponseEntityExceptionHandler` and override relevant methods to keep a uniform Problem Details shape. Avoid catching `Exception` and returning 500 for `MethodArgumentNotValidException` when 400/422 is required; ensure specific exception handlers take precedence.

With Spring WebFlux, use reactive-stack exception handling rather than copying Servlet APIs and `HttpServletRequest` directly.

## 21. Java Example: Per-Field Validation Errors

Assume Jakarta Bean Validation:

~~~java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

public record OrderItemRequest(
        @NotBlank String sku,
        @Min(1) int quantity
) {}
~~~

Controller:

~~~java
@PostMapping("/orders")
public ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {
    return ResponseEntity.status(HttpStatus.CREATED)
            .body(createOrderUseCase.execute(request));
}
~~~

Annotations and types must be imported/configured for the actual application, including the validation starter dependency. When validation fails, a handler can translate `BindingResult` into `invalidParams`:

~~~java
@ExceptionHandler(MethodArgumentNotValidException.class)
public ResponseEntity<ProblemDetail> onValidation(
        MethodArgumentNotValidException ex) {

    ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.BAD_REQUEST);
    problem.setType(URI.create(
            "https://api.example.test/problems/validation-failed"));
    problem.setTitle("Validation failed");
    problem.setDetail("One or more request fields are invalid.");
    problem.setProperty("code", "INPUT_VALIDATION_FAILED");

    var fields = ex.getBindingResult().getFieldErrors().stream()
            .map(error -> Map.of(
                    "name", error.getField(),
                    "code", error.getCode() == null
                            ? "INVALID_VALUE" : error.getCode()))
            .toList();
    problem.setProperty("invalidParams", fields);

    return ResponseEntity.badRequest()
            .contentType(MediaType.valueOf("application/problem+json"))
            .body(problem);
}
~~~

This snippet requires importing `Map`, `MethodArgumentNotValidException`, `ProblemDetail`, `HttpStatus`, `URI`, `MediaType`, `ResponseEntity`, and `ExceptionHandler` in real code. It uses 400 for binding/validation errors; if your contract selects 422 for semantic validation, separate parse errors (400) from domain rules (422) and adjust the handler status accordingly.

Never return `rejectedValue` from Bean Validation to clients if it may contain sensitive data. Also avoid sending raw validator messages if their wording is uncontrolled.

## 22. Designing API Clients to Handle Structured Errors

Callers should not collapse every non-2xx into a single meaningless exception. Separate:

- **HTTP response failure:** server replied with a status and possibly Problem Details.
- **Network failure:** no HTTP response received (DNS, connection reset, timeout).
- **Decode/contract failure:** unparseable response or unexpected `Content-Type`.
- **Business result:** HTTP succeeded, yet body reports `DECLINED`/`PENDING` per workflow.

Pseudocode:

~~~text
response = httpClient.send(request, deadline)

if response.is2xx:
    parse documented success schema
    return business outcome

if content-type is application/problem+json:
    parse safe fields: type, status, code, requestId
else:
    synthesize a local UNKNOWN_REMOTE_ERROR with observed status

switch code/status:
    INPUT_VALIDATION_FAILED -> ask caller to fix input
    RESOURCE_VERSION_MISMATCH -> fetch latest version
    ORDER_STATE_CONFLICT -> show current permitted actions
    RATE_LIMIT_EXCEEDED -> consider bounded wait/retry
    DEPENDENCY_UNAVAILABLE -> retry only if operation is safe
    otherwise -> surface generic failure and diagnostic ID

if no response:
    classify transport failure; for side effect, outcome may be unknown
~~~

**Never parse the `detail` string** for control flow. `detail` may change language or phrasing. Also handle legacy servers or proxies that do not emit Problem Details; clients must not crash on an empty 502 body or an HTML error page from a proxy.

## 23. `Retry-After`, Deadlines, and `retryable` Hints

Some APIs add `retryable` or `retryAfterMs` extensions. When HTTP `Retry-After` is present, prefer that standard header for applicable statuses. Custom extensions must be defined and tested to avoid contradictions.

Retrying is a conditional decision:

~~~text
mayRetry =
    errorIsTransient
    AND operationRetrySafe
    AND idempotencyProtectedIfSideEffect
    AND attemptsRemaining > 0
    AND deadlineRemaining > backoff + expectedCallTime
    AND retryBudgetAvailable
~~~

`retryable=true` does not mean the client should definitely retry. For example, a 503 response may report `retryable=true` when only 50 ms remain on the user's deadline; calling a dependency that usually takes 300 ms will make things worse.

Especially with 504, know **which layer timed out** and whether side effects may have run. In payments, looking up status by a stable operation ID is often safer than repeating POST.

## 24. Logging and Status Severity Levels

Not every 4xx status is a severe production outage:

| Scenario | Suggested Log Level | Rationale |
|---|---|---|
| 400 invalid JSON | INFO or metrics | Common request error; avoid logging sensitive payloads |
| 401/403 | INFO/WARN per security policy | Detect abuse without excessive log spam |
| 404 missing resource | DEBUG/INFO | Not an outage when expected |
| 409 state conflict | INFO | Normal business outcome |
| 412 stale ETag | INFO or metrics | Expected concurrent update behavior |
| 429 quota | INFO/WARN by volume | Monitor limits and retry storms |
| 503 load shedding | WARN/ERROR when SLO affected | Capacity or dependency signal |
| 500 bug | ERROR with controlled internal stack trace | Requires root-cause investigation |
| 504 upstream timeout | WARN/ERROR by impact | Analyze latency, retries, and dependency health |

These levels are suggested guidelines; actual severity must reflect SLOs, traffic volume, and user impact. A sudden spike in 401s may indicate an authentication outage, a surge in 404s may be a bot scan, and 409s may be normal under contention. Avoid rigid rules like "never alert on 4xx" or "always page immediately on every 5xx".

### Do Not Duplicate Logs at Every Layer

When Inventory fails, Inventory should log the technical root cause. Ordering can log that `ReserveStock` failed with `traceId`, dependency name, and normalized error code. Gateway records status metrics and the request trace. If all three log the identical full stack trace on every retry, telemetry becomes noisy and expensive.

Follow a log ownership policy: the origin logs the root cause, boundary translators log mappings and context, and tracing connects them.

## 25. Metrics, SLIs/SLOs, and Error Budgets

Good error bodies still need telemetry. For every critical API, track:

- Total requests, outcomes, and latency histograms by route template, method, and HTTP status family.
- Business success rate per SLI definition, not merely 2xx rate.
- 4xx rate by error code to catch UX/consumer issues without automatically counting every 4xx as a platform outage.
- 5xx/timeout rates and availability by user journey and dependency.
- Retry attempts, backoff, load shedding, and open circuit breakers.
- Upstream latency, connection pool waits, and queue times.
- Counts of long-lived `UNKNOWN`/`PENDING` operations and reconciliation completion rates.
- Newly appearing/unexpected error codes after deploys and breaking contract incidents.

Example SLO:

~~~text
SLO: 99.9% of valid checkout requests receive a contract-compliant
     outcome within a 30-day window.

Numerator:
  valid requests completing per contract within deadline.

Denominator:
  all valid requests per policy (explicitly document exclusions).

Error budget:
  0.1% of denominator may fail to meet the target.
~~~

With 1,000,000 valid requests, the error budget is **1,000 requests**. You cannot claim "SLO met" just because the API returned 200 while the actual business operation failed or stalled.

**Error budget burn rate** can drive alerts on error consumption speed. Never place raw `requestId`, `userId`, or `orderId` into metric labels due to high cardinality; keep them in access-controlled logs and traces.

## 26. Security and Bounding Diagnostic Disclosure

Diagnostic details are both helpful and a potential data leak vector.

**Do not expose:**

- Stack traces, source paths, internal class names, or SQL statements.
- Hostnames, internal IPs, database URIs, sensitive bucket/file paths, or deployment metadata.
- Tokens, cookies, session IDs, API keys, passwords, secrets, or private keys.
- Payment details, card numbers, PII, or other tenants' resource data.
- Full upstream payloads or raw provider responses.
- Detailed authorization rules sufficient for attackers to enumerate resources.

**Safe for controlled disclosure:**

- HTTP status, `type`, and stable `code`.
- User-safe `title`/`detail`.
- Request ID for support reference.
- Validation field names without echoing sensitive values.
- `Retry-After` within sensible bounds.
- `statusUrl`/`operationId` when the actor is authorized to query it.

Apply consistent access control and tenancy checks on operation lookup APIs. A high-entropy `operationId` does not replace authorization. When populating `instance` URLs in Problem Details, avoid embedding sensitive IDs or query tokens in public URIs.

### Do Not Blindly Trust Incoming Correlation Headers

Gateways may receive `X-Request-ID`/`traceparent` from clients, but must validate length, format, trust level, and sampling policies. Allowing arbitrary input to flow into logs lets attackers inject forged lines, inflate observability costs, or confuse investigations. Generate a fresh ID at the public edge and link it to trusted trace context only after validation.

## 27. Designing a Cross-Service Error Taxonomy

Organizations should separate two scopes:

1. **Global technical error codes:** e.g., `INTERNAL_ERROR`, `RATE_LIMIT_EXCEEDED`, `DEPENDENCY_UNAVAILABLE`, `REQUEST_MALFORMED`.
2. **Domain-specific error codes:** e.g., `ORDER_STATE_CONFLICT`, `INVENTORY_RESERVATION_REJECTED`, `PAYMENT_AUTHORIZATION_DECLINED`.

Do not force every service to bundle all domain enums into one shared Java library, as that couples releases and deployments. Standardize the shape and rules of error codes at the contract/catalog level, while each bounded context owns its domain codes.

Each error type/code should document:

| Attribute | Content |
|---|---|
| Code/type | Stable machine identifier |
| Owner | Responsible team or bounded context |
| Meaning | Exact triggering conditions |
| HTTP status | Primary value and allowed variants |
| Retry policy | Not retryable / exact retry conditions |
| Client guidance | Fix input, reload, authenticate, poll, contact support |
| Security class | Which fields may be disclosed |
| Schema | Extension members and data types |
| Observability | Required logs/metrics |
| Version/deprecation | Change rules and sunset schedule |

`type` URI documentation should be easy to look up. If you decide to change a code's meaning, consider introducing a new code and migrating consumers rather than breaking them.

## 28. OpenAPI: Publishing Error Responses as Part of the Contract

OpenAPI must document the statuses an endpoint may return, media types, and error schemas. Abbreviated example:

~~~yaml
openapi: 3.0.3
info:
  title: Ordering API
  version: 1.0.0
paths:
  /v1/orders/{orderId}/submit:
    post:
      operationId: submitOrder
      summary: Submit an order
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
        - name: Idempotency-Key
          in: header
          required: true
          schema:
            type: string
      responses:
        "202":
          description: Command accepted; track operation status
        "409":
          description: Order state or idempotency conflict
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "422":
          description: Invalid business input
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "503":
          description: Required dependency unavailable
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
        "500":
          description: Unexpected server error
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/ApiProblem"
components:
  schemas:
    ApiProblem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        instance:
          type: string
          format: uri-reference
        code:
          type: string
        requestId:
          type: string
        retryable:
          type: boolean
~~~

This is an **abbreviated sample**, omitting auth, validation, success schemas, and 404/412/429/502/504. Production APIs must include all realistically reachable responses and examples.

Avoid declaring only `"default": error` for every failure when clients have distinct logic for 409, 412, 429, or 503. Contract tests must verify media type, status, schema, and code mappings after implementation.

## 29. Systematic Error Contract Testing

Add test cases for endpoints and dependency chains, not just happy paths.

| Test | What to Verify |
|---|---|
| Malformed JSON | 400, Problem Details with clear code, no parser stack trace |
| Field validation | 400/422 per contract, `invalidParams` matches schema |
| Missing token | 401 with appropriate authentication challenge |
| Cross-tenant actor | 403/404 per policy, no data disclosure |
| Order state conflict | 409 with right domain code, data unchanged |
| Stale ETag | 412 and resource not overwritten |
| Same idempotency key, same payload | No second side effect created |
| Same key, different payload | 409 `IDEMPOTENCY_CONFLICT` |
| Quota exceeded | 429, valid `Retry-After` when provided |
| Inventory unreachable | Proper 5xx mapping, trace/log correlated |
| Inventory returns internal 401 | Not turned into 401 forcing client re-login |
| Provider timeout after side effect | `UNKNOWN`/`PENDING` or proper lookup/reconciliation |
| Gateway upstream timeout | 504 with request ID for investigation |
| Unexpected exception | 500, safe public detail, root cause logged |
| Upstream returns HTML error page | Client adapter does not crash parsing JSON |
| Older consumer version | Tolerates new extensions, code semantics unchanged |
| Load/retry storm | Retries stay within deadline/budget; pools do not exhaust unboundedly |

### Consumer-Driven Contract Testing

A consumer may rely on `RESOURCE_VERSION_MISMATCH` to reload an order; if the provider changes it to `INTERNAL_ERROR`, the client breaks. Contract tests must cover the error outcomes consumers depend on, not just success JSON schemas.

Mock/stub downstreams can simulate timeouts, 429, 503, 409, or malformed error bodies; real integration tests verify security, tracing, header propagation, and gateway configuration.

## 30. Walkthrough Scenario: Tracing a `SubmitOrder` Error

Suppose a user calls:

~~~http
POST /orders/ord-2048/submit
Idempotency-Key: submit-ord-2048-v1
X-Request-ID: req-ef631
~~~

Ordering calls `Inventory.reserveStock`, then `Payment.authorize`.

### Scenario A: Inventory Out of Stock

Inventory returns 409 `INVENTORY_INSUFFICIENT_STOCK`. Ordering recognizes this as a business outcome and returns a public code:

~~~http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
X-Request-ID: req-ef631

{
  "type": "https://api.example.test/problems/order-stock-unavailable",
  "title": "Order cannot be submitted",
  "status": 409,
  "code": "ORDER_STOCK_UNAVAILABLE",
  "detail": "One or more items are no longer available.",
  "requestId": "req-ef631"
}
~~~

The consumer prompts the user to update the cart. Do not retry the same request endlessly because Inventory confirmed insufficient stock.

### Scenario B: Payment Provider Drops Response

The provider may have authorized successfully, yet Payment returns a timeout or `UNKNOWN`. Ordering must not return "Payment declined" when the outcome is undetermined.

One approach is having durably persisted the workflow and returning 202 with `statusUrl`, while the system queries/reconciles in the background. Another is returning a transient error containing a queryable `operationId` per contract if the server guarantees lookup. The key rule: **do not let the client create duplicate operations while the outcome is unclear**.

### Scenario C: Service-to-Service Token Expired

Ordering calls Inventory with an invalid internal token. Inventory returns 401. This is an internal operational/identity error; Ordering must not forward raw 401 to a properly authenticated customer. Log dependency, error code, and trace ID; return an appropriate 5xx error and alert if SLO is impacted.

### Scenario D: User Already Submitted on Another Device

The order transitioned from `DRAFT` to `PENDING_PAYMENT`. A second device sends submit with the stale version. Ordering returns 412 or 409 per contract. The client reloads the order instead of auto-submitting on the new state without user confirmation.

### Scenario E: Retries Trigger Cascading Timeouts

Inventory returns 503 under overload; Ordering retries three times, Gateway retries three times, and Mobile retries three times. A single user action can multiply traffic dramatically. Assign retry ownership to one layer, enforce deadlines, jitter, retry budgets, load shedding, and metrics. Returning 503 with `retryable=true` does not replace that policy.

## 31. Exercise: Error Classification and Design

**Context:** endpoint `POST /v1/orders/{id}/cancel` faces these possibilities:

1. Malformed JSON request.
2. Unauthenticated user.
3. User guesses another user's order ID.
4. Order already delivered successfully.
5. Client sends `If-Match` for an older version.
6. Too many requests in a short window.
7. Payment refund provider times out after possibly issuing a refund.
8. Code inside Ordering throws an unexpected `NullPointerException`.

**Task:** select status code, `code`, public `detail`, client action, and diagnostic context for each case.

### Solution Hints

| Case | Suggested Status | Code | Client Action |
|---|---:|---|---|
| Malformed JSON | 400 | `REQUEST_MALFORMED` | Fix request |
| Unauthenticated | 401 | `UNAUTHENTICATED` | Perform authentication |
| Another user's order | 403 or 404 per policy | `RESOURCE_FORBIDDEN` / `ORDER_NOT_FOUND` | Stop, disclose nothing further |
| Delivered order | 409 | `ORDER_CANCELLATION_NOT_ALLOWED` | Show return/refund policy |
| Stale If-Match | 412 | `RESOURCE_VERSION_MISMATCH` | Re-read state |
| Quota exceeded | 429 | `RATE_LIMIT_EXCEEDED` | Wait bounded duration |
| Unknown refund timeout | Do not claim `FAILED` | `REFUND_OUTCOME_UNKNOWN` or `PENDING` operation | Poll/reconcile, avoid duplicate refund |
| Unexpected bug | 500 | `INTERNAL_ERROR` | Send `requestId` to support |

Even when public responses are minimal, internal logs must record protected `traceId`, dependency, `operationId`, and exception class/stack. For refund timeouts, choosing 202 vs. 5xx depends on whether the workflow was persisted and queryable per contract; never return 202 arbitrarily.

## 32. Service Error Classification and Operations Template

A practical error catalog can be structured as follows:

| Column | Description |
|---|---|
| API | Method and route template |
| Business action | Behavior and expected outcome |
| HTTP status | Code per published semantics |
| Type URI | Problem type identifier |
| Stable code | Machine code for client logic |
| Detail policy | Safe public information |
| Retry guidance | Safe conditions, attempts, and backoff |
| Idempotency | Key, scope, fingerprint, retention |
| Diagnostics | `requestId`, `traceId`, `operationId`, dependency |
| Logging | Level, where root cause is logged, redaction |
| Metrics/SLO | Affected SLIs and error budgets |
| Test cases | Contract, concurrency, timeout, upstream failure |
| Owner | Team maintaining contract and incident response |
| Version policy | Deprecation and migration rules |

Whenever adding a new error code, define what the client will do with it; do not add codes to an enum solely for convenient logging. Errors with no consumer impact can remain purely in internal logs/telemetry.

## 33. Pre-Release Checklist for HTTP APIs

### HTTP Semantics and Business Contract

- [ ] Every endpoint distinguishes success, accepted, failure, and unknown outcomes.
- [ ] 201/202/204 are used accurately, never reporting success when a workflow has only started.
- [ ] 400/422/409/412 clearly separate validation, state conflicts, and preconditions.
- [ ] 401 is not used for internal service credential errors when the client authenticated properly.
- [ ] 404/403 adhere to resource existence protection policies.
- [ ] 429/503 provide sensible retry guidance, load limits, and backoff.
- [ ] 502/504 reflect gateway/upstream failures accurately per role.
- [ ] Domain outcomes are modeled explicitly rather than forcing every business rejection into 500.

### Structured Error Responses

- [ ] Uses `application/problem+json` or a published consistent error contract.
- [ ] `type`/`title`/`status`/`detail`/`instance` have stable semantics; body status matches HTTP status.
- [ ] Stable codes provided for consumers; no free-form `detail` parsing required.
- [ ] Validation returns safe field codes/paths without echoing sensitive data.
- [ ] Unexpected errors do not leak stack traces, DB schemas, tokens, or internal URLs.
- [ ] Error documentation and OpenAPI are current and backed by contract tests.
- [ ] Localization does not alter machine-readable codes.
- [ ] Error codes have owners and versioning/deprecation policies.

### Diagnostics, Retries, and Operations

- [ ] `requestId` or `traceId` links responses to logs/traces.
- [ ] Correlation/operation IDs exist for long workflows and unknown states.
- [ ] Logs capture root cause at the right boundary without duplicating stack traces across layers.
- [ ] Metrics use route templates/status/codes with bounded cardinality.
- [ ] Errors are categorized by SLO impact with appropriate alerts.
- [ ] Retries obey deadlines, idempotency, backoff/jitter, and retry budgets.
- [ ] Timeouts after side effects are handled via lookup/reconciliation rather than blind retries.
- [ ] Upstream 401/404/429/503/504 and malformed error bodies have been tested.
- [ ] Telemetry enforces redaction, retention, and access control.
- [ ] Cross-service error mapping has been tested at gateway and service boundaries.

## 34. Practical Conclusion

In synchronous Microservices communication, **HTTP status classifies the outcome at the API boundary; structured errors tell the consumer what kind of error occurred and how to react; diagnostic IDs link incidents to logs, metrics, and traces**. These three layers must stay consistent while serving different audiences: application clients, domain owners, and operations teams.

A solid design starts by understanding business outcomes before picking status codes, keeps machine error codes stable, uses Problem Details, and prevents internal leaks. As requests traverse services, translate errors according to the current boundary's responsibility; remember timeouts never prove side effects failed; and tie retries to deadlines and idempotency. Together, these practices keep systems integrable, data-safe, and debuggable when distributed failures occur.
