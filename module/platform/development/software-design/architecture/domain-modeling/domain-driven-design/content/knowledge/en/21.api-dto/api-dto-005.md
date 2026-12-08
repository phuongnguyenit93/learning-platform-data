# Mapping Business Errors to Understandable and Actionable Responses

A system may reject a request for many reasons: the order has already been confirmed, the balance is insufficient, the data version has changed, the caller lacks permission, or the storage service is temporarily unavailable. These situations are not the same kind of error and should not be returned with a generic message like "Request failed".

In Domain-Driven Design (DDD), the domain model is responsible for recognizing and expressing business rules. The Application layer orchestrates the use case and determines the outcome of the operation. The API adapter translates that outcome into a protocol the client understands, such as an HTTP status, an error code, and a Problem Details structure.

The goal of this mapping is to help clients understand what happened, what they can do next, and handle the outcome programmatically. The error contract must be stable, avoid leaking internal details, and avoid turning technical failures into fake business decisions.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish business errors, input errors, access control errors, concurrency conflicts, and technical errors.
- Place error detection and translation responsibilities in the right layer.
- Design stable error codes and useful error information for clients.
- Map domain outcomes to HTTP statuses and Problem Details.
- Distinguish `400`, `401`, `403`, `404`, `409`, `412`, `422`, and `5xx` semantically.
- Return per-field validation errors without exposing sensitive data.
- Handle localization, correlation IDs, retries, and idempotency.
- Test error mapping and API contract compatibility.

## 1. Not All Errors Are the Same

An unsuccessful request can stem from several causes:

- **Input error:** the request is missing required fields, has an invalid format, or violates API contract limits.
- **Business error:** the request is syntactically valid but not allowed by domain rules—for example, a delivered order cannot be cancelled.
- **Access control error:** the actor is unauthenticated or not permitted to perform the action.
- **State/concurrency conflict:** the data has changed since the client read it, or a competing operation won.
- **External dependency failure:** the database, broker, or payment provider is temporarily unavailable.
- **Unexpected system error:** a bug, violated internal assumption, or programming error.

If all of these are converted into HTTP `400` with the message "Invalid request", clients cannot tell when to fix input, when to log in, when to reload, or when to retry later.

| Error Type | Example | Client's Next Step |
| --- | --- | --- |
| Input | Missing `orderId` or negative quantity | Fix the request |
| Business | Order already delivered so cannot be cancelled | Display reason or choose another action |
| Permission | User lacks permission to confirm order | Log in or request appropriate permission |
| Conflict | Version is stale | Reload and decide again |
| External dependency | Payment provider timeout | Retry according to policy or check status |
| Unexpected failure | Null pointer or programming error | Show generic error and provide trace ID |

A useful error message answers three questions: what happened, what code identifies it, and what the caller can do next.

## 2. Dividing Responsibilities Between Domain, Application, and API

Entities or Domain Services should not depend on HTTP statuses or JSON structures. A rule like "a delivered order cannot be cancelled" holds true whether the use case is called from a REST API, a message handler, a CLI, or a background job.

Responsibilities can be divided as follows:

- **Domain Model:** detects invariant violations or returns meaningful domain outcomes, such as `OrderCannotBeCancelled`.
- **Application Service:** orchestrates the use case, loads the Aggregate, checks application permissions, processes domain outcomes, and distinguishes dependency failures.
- **API Adapter:** maps application outcomes to HTTP status, response body, headers, and the API's error format.
- **Infrastructure Adapter:** translates database/provider technical errors into integration errors with safe semantics for Application to handle.

```mermaid
flowchart TD
    Client["API Client"] --> Adapter["HTTP Adapter"]
    Adapter --> App["Application Use Case"]
    App --> Domain["Aggregate / Domain Service"]
    Domain -->|"Domain result or violation"| App
    App -->|"Application outcome"| Adapter
    Adapter -->|"HTTP status + error contract"| Client
    App --> Infra["Repository / External Port"]
    Infra -->|"Technical failure"| App
```

### The Domain Should Not Know About HTTP

Do not write logic like:

```java
if (order.isDelivered()) {
    throw new ResponseStatusException(
        HttpStatus.CONFLICT,
        "Order cannot be cancelled"
    );
}
```

The code above forces the domain model to depend on Spring Web. If the same rule is invoked from a message consumer or batch job, the domain layer still carries HTTP concepts even though there is no HTTP request.

Instead, the domain expresses the error using a domain type:

```java
public final class OrderCannotBeCancelled
        extends RuntimeException {
    public OrderCannotBeCancelled(OrderId orderId) {
        super("Order cannot be cancelled: " + orderId);
    }
}
```

Or it returns an explicit domain outcome if rejection is a normal branch of the use case. The Application layer or adapter then decides how to represent it externally.

The exception message in the example is for internal use only. Do not return it verbatim to clients by default, as it may contain internal IDs, sensitive data, or implementation details.

## 3. Choosing Between Domain Exceptions and Result Types

There are two common ways to express an action that cannot be performed.

### Using Exceptions for Violations or Exceptional Situations in the Call Flow

Exceptions can fit when an action is requested that violates domain preconditions and the caller cannot continue the current flow:

```java
public void cancel(CancellationReason reason) {
    if (status == OrderStatus.DELIVERED) {
        throw new OrderCannotBeCancelled(id);
    }

    status = OrderStatus.CANCELLED;
    cancellationReason = reason;
}
```

The exception carries domain meaning, not an HTTP code. It should not be used for every normal control branch if rejection is an expected, frequent outcome.

### Using Result Types for Predictable Business Outcomes

If a use case has multiple normal outcomes, it can be expressed with a result type:

```java
public sealed interface CancelOrderOutcome
    permits Cancelled, CancellationRejected, OrderNotFound {}

public record Cancelled(OrderId orderId)
    implements CancelOrderOutcome {}

public record CancellationRejected(
    String reasonCode
) implements CancelOrderOutcome {}

public record OrderNotFound(OrderId orderId)
    implements CancelOrderOutcome {}
```

The Application Service can return these outcomes for the API adapter to map. There is no need to use exceptions to represent a branch already described in the use-case contract.

### Which Should You Choose?

| Criterion | Domain Exception | Result Type |
| --- | --- | --- |
| Expression | Current flow is interrupted | Outcome is an explicit branch |
| Fits when | Precondition violation or inability to continue | Multiple expected business outcomes |
| Caller | Catches typed exceptions at the right boundary | Uses pattern matching or checks the result type |
| Cost | Requires managing exception mapping | Requires defining variants |
| Caveat | Do not use generic exceptions for everything | Do not turn every technical error into a business result |

Both approaches can coexist in the same system. What matters is that the domain does not return HTTP responses and the API adapter does not have to guess meaning from message strings.

## 4. Designing Stable Error Codes

Clients need a stable error code to handle errors programmatically. Do not require clients to compare message text, because messages may be translated, edited, or rephrased.

Example error codes:

| Error code | Meaning | Next Action Possible? |
| --- | --- | --- |
| `ORDER_NOT_FOUND` | Order not found | Check ID or access permissions |
| `ORDER_ALREADY_CONFIRMED` | Order is already confirmed | Do not resend the same action |
| `ORDER_CANNOT_BE_CANCELLED` | Current state does not allow cancellation | Choose another action |
| `ORDER_VERSION_CONFLICT` | Data has changed | Reload and re-evaluate |
| `PAYMENT_PROVIDER_UNAVAILABLE` | Payment provider is temporarily unavailable | Can retry per policy |
| `REQUEST_VALIDATION_FAILED` | Input does not satisfy the contract | Fix the indicated fields |

A good error code has these characteristics:

- Stable across compatible API versions.
- Independent of display language.
- Clear in meaning and not overly generic.
- Free of user IDs, tokens, or sensitive data.
- Suitable for logging, metrics, and searching.
- Documented so clients know how to handle it.

Do not use Java class names as public error codes. Renaming an internal class should not force clients to change. Nor should you expose database error codes like SQLSTATE or provider exception names as public contracts.

### Separating Code, Message, and Detail

- **code:** a stable machine-readable code, e.g., `ORDER_VERSION_CONFLICT`.
- **title:** a short human-readable summary, which may be localized.
- **detail:** a specific explanation within safe bounds.
- **instance:** URI or identifier of the specific error occurrence if needed.
- **correlationId/traceId:** an ID for looking up internal logs, if policy allows exposing it.

Codes serve client logic; messages serve human readers. Do not use messages as programmatic control keys.

## 5. Mapping to HTTP Status Codes

HTTP status codes express the outcome category at the protocol level. They are not a one-to-one mirror of domain error codes.

| HTTP status | Semantics | Example |
| --- | --- | --- |
| `400 Bad Request` | Request is invalid at the syntax or contract level | Malformed JSON, missing required parameter |
| `401 Unauthorized` | Missing or invalid authentication credentials | Expired token |
| `403 Forbidden` | Caller is identified but not permitted to perform the action | Lacks permission to confirm order |
| `404 Not Found` | Resource not found or its existence is hidden | Order ID does not exist |
| `409 Conflict` | Conflict with the resource's current state | Order already confirmed, version conflict |
| `412 Precondition Failed` | HTTP condition sent via request header is not met | `If-Match` ETag no longer matches |
| `422 Unprocessable Content` | Content is understood but cannot be processed semantically/by contract | Syntactically valid field violates processing rules |
| `429 Too Many Requests` | Rate limit exceeded | Rate limit |
| `500 Internal Server Error` | Unexpected server failure | Bug or unclassified error |
| `502/503/504` | Gateway or temporary service failure | Upstream error, unavailable, or timeout |

### Distinguishing 400 and 422

A common convention uses `400` for parse or request structure errors and `422` for structurally valid content that cannot be processed. However, an API may choose `400` for all validation errors if the contract defines it consistently. What matters is that clients can identify field details and error codes.

### Distinguishing 409 and 412

If the client sends a version in the body and the application detects a state conflict, `409` is usually appropriate. If the client uses HTTP conditional requests such as `If-Match` and the ETag no longer matches, `412` accurately expresses that the protocol precondition failed.

Do not return `412` just because a database optimistic lock failed when the request had no HTTP precondition. Map according to the contract the client used.

### 401 and 403

`401` means the request lacks credentials or has invalid credentials; the response typically includes a challenge matching the authentication scheme. `403` means the server recognizes the caller but denies permission to act. In some systems, `404` is used instead of `403` to avoid disclosing whether a resource exists. This is a security policy that must be applied consistently.

### Do Not Use 200 for Every Error

Returning HTTP `200` with a body containing `success=false` or `error=true` makes it hard for clients to leverage HTTP semantics, middleware, caching, and monitoring. Only use such a response pattern if a higher-level protocol has its own explicitly designed contract; for standard REST/HTTP, use appropriate status codes.

## 6. Using Problem Details for HTTP Error Responses

RFC 9457 defines Problem Details for HTTP APIs. Responses typically use the `application/problem+json` media type and provide standard fields:

- `type`: a URI identifying the problem type.
- `title`: a short summary of the problem.
- `status`: the HTTP status.
- `detail`: a specific explanation for this occurrence.
- `instance`: an identifier for this specific occurrence.

An API can add extension members such as `code`, `errors`, or `correlationId`. Extensions must be documented and kept compatible. The `status` value in the body must match the actual HTTP status of the response; do not put a status inside JSON while sending HTTP `200`.

Example response when an order cannot be cancelled:

```json
{
  "type": "https://api.example.com/problems/order-cannot-be-cancelled",
  "title": "Order cannot be cancelled",
  "status": 409,
  "detail": "The order has already been dispatched.",
  "instance": "/orders/ORD-204/cancellation",
  "code": "ORDER_CANNOT_BE_CANCELLED",
  "correlationId": "01JQ8M5K7T2W9Y4A"
}
```

The `type` URI should be stable and can point to documentation describing the error type. You do not need a separate page for every single occurrence; `type` identifies the problem category, while `instance` identifies the specific occurrence if the API needs it.

### Per-Field Validation Errors

A validation error can indicate multiple fields at once:

```json
{
  "type": "https://api.example.com/problems/request-validation",
  "title": "Request validation failed",
  "status": 422,
  "code": "REQUEST_VALIDATION_FAILED",
  "errors": [
    {
      "field": "quantity",
      "code": "QUANTITY_MUST_BE_POSITIVE",
      "message": "Quantity must be greater than zero."
    },
    {
      "field": "shippingAddress.postalCode",
      "code": "POSTAL_CODE_INVALID",
      "message": "Postal code format is invalid."
    }
  ]
}
```

Field names must match the API contract, not necessarily the property names in the Domain Model. Do not echo back sensitive values received in the request if they could contain personal information or secrets.

## 7. Creating an Error Contract in Java

Errors at the application boundary can be standardized using an HTTP-independent data type:

```java
public record ApplicationError(
    String code,
    String messageKey,
    Map<String, Object> parameters,
    ErrorCategory category
) {}

public enum ErrorCategory {
    VALIDATION,
    NOT_FOUND,
    FORBIDDEN,
    BUSINESS_RULE,
    CONFLICT,
    TEMPORARY_DEPENDENCY,
    INTERNAL
}
```

The Domain can use typed exceptions or domain results. The Application layer translates them into `ApplicationError` or corresponding outcomes. The API adapter maps `ApplicationError` to HTTP status and Problem Details.

Example mapper:

```java
public final class HttpErrorMapper {
    public HttpStatus statusFor(ApplicationError error) {
        return switch (error.code()) {
            case "REQUEST_MALFORMED" -> HttpStatus.BAD_REQUEST;
            case "REQUEST_VALIDATION_FAILED" ->
                HttpStatus.UNPROCESSABLE_ENTITY;
            case "ORDER_NOT_FOUND" -> HttpStatus.NOT_FOUND;
            case "ACCESS_DENIED" -> HttpStatus.FORBIDDEN;
            case "ORDER_ALREADY_CONFIRMED",
                 "ORDER_CANNOT_BE_CANCELLED",
                 "ORDER_VERSION_CONFLICT" -> HttpStatus.CONFLICT;
            case "PRECONDITION_FAILED" -> HttpStatus.PRECONDITION_FAILED;
            case "PAYMENT_PROVIDER_UNAVAILABLE" ->
                HttpStatus.SERVICE_UNAVAILABLE;
            default -> HttpStatus.INTERNAL_SERVER_ERROR;
        };
    }
}
```

This is an example policy mapping by public error code and API semantics. `ErrorCategory` remains useful for grouping logs and metrics, yet is too broad to automatically dictate status codes for all cases: a `BUSINESS_RULE` may be `409` or `422` depending on meaning and contract. Codes not explicitly mapped should pass through a safe fallback and be logged so developers can add a mapping.

### Keep Mapping in the Adapter

Controller advice or an exception handler can centralize converting application outcomes to HTTP:

```java
@RestControllerAdvice
public final class ApiExceptionHandler {
    private final ProblemDetailsFactory problems;

    public ApiExceptionHandler(ProblemDetailsFactory problems) {
        this.problems = problems;
    }

    @ExceptionHandler(OrderCannotBeCancelled.class)
    public ResponseEntity<ProblemDetail> handle(
        OrderCannotBeCancelled exception
    ) {
        ProblemDetail problem = problems.create(
            HttpStatus.CONFLICT,
            "ORDER_CANNOT_BE_CANCELLED",
            "The order cannot be cancelled in its current state."
        );

        return ResponseEntity
            .status(HttpStatus.CONFLICT)
            .body(problem);
    }
}
```

The handler does not return `exception.getMessage()` directly. It selects the public error code and controlled text. If the Application Service returns a Result Type instead of throwing an exception, the presenter/controller can pattern-match the variants and use the same `ProblemDetailsFactory`.

## 8. Error Messages, Localization, and Stability

Messages can be translated into the user's language. Error codes must remain stable so clients do not have to alter logic when messages change.

A contract may include an internal `messageKey` such as `order.cannot-cancel`. The API adapter uses the resolved locale to pick the appropriate text. However, do not force clients to translate internal `messageKey` values unless the API publishes them as part of the contract.

Distinguish between:

- **Public error code:** stable, intended for the client.
- **Localized message:** intended for the human user.
- **Internal exception message:** intended for debugging, not automatically made public.
- **Log detail:** operational information, which may contain sensitive data and thus requires protection policies.

If the client needs to branch on an error, use `code` and structured extension fields—do not parse Vietnamese or English sentences.

## 9. Do Not Leak Internal or Sensitive Information

Error responses are an API surface and must be controlled just like success responses. Never return:

- Stack traces or internal package/class names.
- SQL, table names, connection strings, or database details.
- Access tokens, API keys, passwords, or secrets.
- Other people's personal data.
- Information that reveals a resource's existence when policy requires hiding it.
- Infrastructure configuration details or topology.

In production, unexpected errors typically return a generic message and a `correlationId`. Internal logs record the original exception with an appropriate trace and controlled access permissions.

Example:

```json
{
  "type": "https://api.example.com/problems/internal-error",
  "title": "An unexpected error occurred",
  "status": 500,
  "code": "INTERNAL_ERROR",
  "correlationId": "01JQ8M5K7T2W9Y4A"
}
```

Clients can provide the `correlationId` when contacting support. Do not use `correlationId` as a substitute for authentication or authorization.

## 10. Retries and Guidance on Next Actions

An error response should help clients know whether to retry. However, not every error can be retried safely.

| Situation | Retry? | Guidance |
| --- | --- | --- |
| Validation failed | No | Fix the data |
| Business rule rejected | Usually no | Change conditions or choose another action |
| `401` | After re-authenticating | Refresh credentials per auth flow |
| `403` | Do not auto-retry | Request appropriate permissions |
| `409` conflict | Do not blindly retry the same request | Load latest state and decide again |
| `412` precondition failed | Do not retry with stale ETag | Read the new representation |
| `429` rate limit | Yes, possibly | Honor `Retry-After` |
| `503` temporary unavailable | Yes, possibly | Backoff, jitter, and retry cap |
| Timeout with unknown outcome | Must verify | Use idempotency key or query status |

### Retry-After

For rate limits or temporarily unavailable services, the server can return `Retry-After` to suggest when to try again. Clients should respect this value, use exponential backoff and jitter where appropriate, and cap the number of retries.

### Do Not Automatically Retry Business Errors

If `OrderCannotBeCancelled` occurs because the order is already delivered, retrying one second later will not change the condition. Clients should show the reason or guide the user to choose another action.

### Timeouts May Leave Outcome Unknown

If a client calls payment confirmation and times out before receiving a response, the server may have already executed the transaction. The client should not create a new request with a different idempotency key. Resend with the same key or query the status via an operation/payment reference.

## 11. Correlation ID, Logging, and Observability

A Correlation ID links a request with logs, events, and downstream processing steps. It helps operations teams find root causes without exposing stack traces in the public API.

An error response can return `correlationId` or `traceId` if security policy allows. This value should be generated or validated at the middleware/gateway, rather than blindly trusting an arbitrary client-supplied value as an internal identifier.

Logs should record:

- Error code and error category.
- Correlation/trace ID.
- Use case or operation name.
- Aggregate/resource identifier in an allowed format.
- Outcome and processing duration.
- Dependency information on technical failures.

Avoid logging full request bodies, tokens, passwords, or personal data. Distinguish routine business errors from system failures so monitoring does not fire false alerts.

## 12. Keeping the Error Contract Compatible Over Time

Clients may depend on error codes and extension fields. Therefore, error contract changes must be managed just like success response changes.

Principles:

- Do not change the meaning of a published error code.
- Do not reuse an old code for a different situation.
- Optional extension fields can be added if older clients ignore unknown fields.
- Do not remove required fields or change types without a versioning plan.
- Document statuses, codes, trigger conditions, and handling guidance.
- Maintain consistent mappings across endpoints that share the same semantics.

If an old error is split into more granular cases, new codes can be added while retaining the old code for clients that do not yet distinguish them. Avoid breaking older clients merely because messages were reworded.

## 13. Testing Error Mapping

Tests must cover both domain semantics and the communication contract.

### Domain Model Tests

- Delivered orders reject cancellation with the right domain error or result.
- Valid orders can be cancelled.
- The Domain Model does not import HTTP or web frameworks.
- Exceptions do not expose secrets in the public contract.

### Application Service Tests

- Domain rejections are translated into the right application outcome.
- `NotFound`, `Forbidden`, and `Conflict` are distinguished.
- Database/provider errors are not misclassified as business errors.
- Transactions roll back when write operations fail.
- Idempotency preserves the original outcome when requests are resent.

### API Adapter Tests

- Domain/application errors map to the right HTTP status.
- Problem Details contain `type`, `title`, `status`, `code`, and `correlationId` per contract.
- Validation errors indicate the right fields and codes.
- Responses contain no stack traces or internal details.
- Localization does not alter error codes.
- `Retry-After` headers are returned when policy requires.

### Sample Test Matrix

| Scenario | Expected status | Expected code |
| --- | ---: | --- |
| Invalid JSON | 400 | `REQUEST_MALFORMED` |
| Missing required field | 400 or 422 | `REQUEST_VALIDATION_FAILED` |
| Unauthenticated | 401 | `AUTHENTICATION_REQUIRED` |
| Unauthorized | 403 or 404 per policy | `ACCESS_DENIED` |
| Order not found | 404 | `ORDER_NOT_FOUND` |
| Cannot cancel due to state | 409 | `ORDER_CANNOT_BE_CANCELLED` |
| `If-Match` no longer matches | 412 | `PRECONDITION_FAILED` |
| Rate limit | 429 | `RATE_LIMIT_EXCEEDED` |
| Provider temporarily down | 503 | `PAYMENT_PROVIDER_UNAVAILABLE` |
| Unexpected failure | 500 | `INTERNAL_ERROR` |

The statuses and codes in the table are examples for an API contract. A system must publish and maintain a consistent convention.

## 14. Common Mistakes

- **Returning 400 for every error:** clients cannot distinguish validation, permissions, conflicts, and server errors.
- **Returning 200 for errors:** violates HTTP semantics and complicates middleware/monitoring.
- **Returning exception messages verbatim:** can leak internal information or sensitive data.
- **Using messages as error codes:** changing wording or language breaks client logic.
- **Letting the Domain Model know HTTP statuses:** couples the domain model to adapters.
- **Mapping errors solely by class name:** the same exception may need different handling depending on the use case or protocol.
- **Lumping business rejections with infrastructure failures:** clients might retry an action that can never succeed.
- **Using 409 and 412 arbitrarily:** clients cannot tell whether the conflict stems from domain state or an HTTP precondition.
- **Exposing stack traces and SQL:** increases information disclosure risks.
- **Omitting correlation IDs:** makes tracing failures across multiple services difficult.
- **Not versioning error codes:** clients rely on an unstable contract.
- **Infinitely retrying every 5xx or timeout:** can duplicate side effects and overload the system.

## 15. Error Contract Design and Review Workflow

When designing an API or use case, follow this sequence:

1. List predictable failure outcomes from the business domain.
2. Classify each outcome: validation, authorization, business rule, conflict, or technical failure.
3. Define public, stable, documented error codes.
4. Place domain errors/results inside the domain model without HTTP dependencies.
5. Pass outcomes across the application boundary with clear semantics.
6. Map to HTTP status and Problem Details at the adapter.
7. Define field-level errors, localization, and correlation metadata.
8. Specify retry rules, `Retry-After`, idempotency, and next actions.
9. Audit what data could leak in `detail`, logs, and traces.
10. Write contract tests for each error scenario.
11. Review compatibility before changing published codes or response structures.

Checklist:

- [ ] Domain Model does not depend on HTTP or JSON.
- [ ] Business errors are distinguished from technical errors.
- [ ] Error codes are stable and independent of messages.
- [ ] HTTP statuses reflect protocol semantics accurately.
- [ ] Problem Details follow a consistent structure.
- [ ] Validation errors clearly indicate appropriate fields and codes.
- [ ] Responses contain no stack traces, SQL, or secrets.
- [ ] Correlation IDs can be linked to internal logs.
- [ ] Retry policy matches idempotency capabilities.
- [ ] Error contracts are documented and tested for compatibility.

## Conclusion

Mapping business errors to API responses is a responsibility at the application boundary, not a reason to bring HTTP into the Domain Model. The Domain expresses rules and domain outcomes; the Application Service orchestrates the use case; the API adapter translates them into status codes, error codes, and Problem Details suited to the protocol.

A good error contract helps clients distinguish what needs fixing, what was rejected, conflicts requiring a reload, and errors that can be retried. Keep error codes stable, messages safe and localizable, provide correlation IDs for tracing, and govern retries and idempotency based on real side effects. When done well, errors become a predictable and testable part of the API rather than unexpected messages that are hard to handle.
