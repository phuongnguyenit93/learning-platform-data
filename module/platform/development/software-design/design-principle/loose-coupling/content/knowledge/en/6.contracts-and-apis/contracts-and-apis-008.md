# Designing Meaningful Errors and Bounding Caller-Side Error Handling

Errors are part of the collaboration contract between components. When an operation fails, the caller needs to know what happened, whether it can retry, what it can do next, and which component owns the handling responsibility. If an API only returns a generic message like "an error occurred" or exposes raw exceptions from an underlying library, consumers struggle to handle failures properly and easily become coupled to implementation details.

Designing meaningful errors enables a component to report failures in a stable language aligned with the contract it owns. Bounding caller-side handling means each layer only handles errors for which it has sufficient context and decision-making authority. Lower layers can translate technical errors into contract errors; business services decide business behavior; edge APIs translate errors into appropriate protocol responses; UI layers present safe, helpful information.

The goal is to keep errors understandable, observable, and actionable while preventing internal details from leaking across module boundaries.

## 1. Why Do Errors Belong to the Contract?

A contract typically describes inputs, outputs, and behavior when an operation succeeds. In real systems, however, operations can fail due to invalid data, disallowed state, denied permissions, unavailable resources, or external dependency failures. Without describing those cases, consumers must guess from message strings, vendor-specific error codes, or unexpected exceptions.

For example, a payment collection operation might return:

- Success: the request was approved per the contract's defined meaning.
- Pending: the final outcome is not yet available; the consumer needs to poll or wait for an event.
- Declined: the transaction was not approved and must not be automatically resent like a network error.
- Invalid: the amount or request ID fails input conditions.
- Temporarily unavailable: a dependency cannot serve the request right now; bounded retry per policy may apply.

These cases lead to different actions. If all of them are represented by a single generic error string, the consumer cannot distinguish whether to fix inputs, prompt for authentication, wait for results, or retry later.

A clear error contract typically defines:

1. **Error category:** a stable name or code for consumer classification.
2. **Meaning:** which condition caused the error and what the resulting business state is.
3. **Recoverability:** whether the error can be retried, requires changing input, requires re-authentication, or requires manual intervention.
4. **Scope of responsibility:** which component is authorized to decide how to handle it.
5. **Diagnostic information:** a correlation ID or identifier to aid investigation without exposing sensitive data.

Not every internal error needs to become a public error type. The contract should publish the distinctions consumers need in order to act, not expose the system's entire internal exception hierarchy.

## 2. Classifying Errors by Meaning

A practical way to design errors is to separate them by cause and required action. The categories below are suggestions; a system can use its own names and codes as long as semantics remain consistent.

| Error Category | Examples | Typically Appropriate Action |
| --- | --- | --- |
| Input validation error | Missing required field, bad format, negative amount | Return error to sender to fix data |
| Business rule error | Order already cancelled, credit limit exceeded | Explain unmet condition; do not retry unconditionally |
| Authentication or authorization error | Expired token, user lacks permission | Re-authenticate or request appropriate permissions; do not loop indefinitely |
| State conflict error | Stale data version, resource already updated | Read fresh state or prompt to resolve conflict |
| Transient dependency error | Timeout, temporary rate limit, service unavailable | Bounded retry if the operation is safe |
| Configuration or deployment error | Missing config, invalid certificate | Alert operations or fix config; do not ask user to resubmit |
| Unexpected error | Invariant violation from a bug, programming error | Log fully for diagnosis; return safe response |

Crucially, do not infer retryability solely from an error name or HTTP code. For instance, HTTP 503 usually indicates a temporarily unavailable service, yet a payment request may already have been processed before the connection dropped. Resending immediately can create duplicate transactions without idempotency. Conversely, HTTP 409 can represent a conflict requiring re-reading state rather than retrying the same request.

Therefore, the contract must express both the error type and operation context. Error codes are signals to the consumer; retry policies must account for the operation's nature, state that may already have changed, and duplicate-execution protections.

## 3. Creating a Stable Error Model at the Boundary

Do not let consumers depend directly on SDK, database driver, or framework exceptions. Those exceptions reflect how an implementation works, can change across library versions, and often contain information unsuitable for public exposure.

For example, a payment adapter might receive a timeout from an SDK. The module's contract does not need to pass along the SDK's exception object directly. The adapter can map it to a contract error such as `PaymentTemporarilyUnavailable`, accompanied by a correlation ID for tracing.

~~~java
public enum PaymentErrorCode {
    INVALID_REQUEST,
    PAYMENT_DECLINED,
    PAYMENT_PENDING,
    PROVIDER_UNAVAILABLE,
    PROVIDER_CONFIGURATION_ERROR
}

public record PaymentFailure(
        PaymentErrorCode code,
        boolean retryable,
        String correlationId
) {}
~~~

This is an illustrative model. In a real system, a `retryable` field should only be provided if the provider can reliably determine recoverability per contract. If retryability depends on idempotency, transaction state, or timeout timing, describe those conditions explicitly rather than returning an overly simplistic boolean.

An adapter can map errors:

~~~java
public final class ProviderPaymentAdapter implements PaymentPort {
    private final ProviderClient client;

    @Override
    public PaymentOutcome collect(OrderId orderId, Money amount) {
        try {
            ProviderResponse response = client.collect(
                    orderId.value(),
                    amount.toMinorUnits()
            );
            return PaymentOutcomeMapper.from(response);
        } catch (ProviderTimeoutException ex) {
            throw new PaymentTemporarilyUnavailableException(
                    createCorrelationId(),
                    ex
            );
        } catch (ProviderDeclinedException ex) {
            throw new PaymentDeclinedException(
                    safeProviderReason(ex),
                    ex
            );
        }
    }
}
~~~

In this example, provider-specific exceptions are translated into exceptions belonging to the payment contract. The root cause can be preserved for internal logging, but the original exception's message, stack trace, or sensitive data should not be placed into responses sent to consumers.

Mapping must preserve accurate meaning. Do not turn every error into "provider unavailable" just to simplify the API, as that causes consumers to retry declined transactions or masks configuration errors that need fixing.

## 4. Choosing How to Represent Errors: Exceptions or Explicit Results?

There is no single error representation suitable for every kind of failure. Choose based on the language, codebase conventions, and whether the failure is an expected outcome of the operation.

### Use Exceptions for Situations Where the Operation Cannot Follow Its Normal Flow

Exceptions are typically suited for failures that cannot be handled immediately at the call site or need to propagate to a boundary with sufficient context—for example, database unreachable, missing configuration, or an operation unable to continue due to infrastructure failure.

The advantage is avoiding passing an error branch through every intermediate method. However, exceptions need clear types; do not use one generic class for all failures, and do not catch and swallow them.

### Use Result or Discriminated Types for Expected Outcomes

For ordinary business outcomes such as approved, declined, or pending, an explicit data type helps ensure consumers handle every branch:

~~~java
public sealed interface PaymentOutcome {
    record Approved(PaymentTransactionId transactionId)
            implements PaymentOutcome {}

    record Pending(PaymentRequestId requestId)
            implements PaymentOutcome {}

    record Declined(DeclineReason reason)
            implements PaymentOutcome {}
}

public interface PaymentPort {
    PaymentOutcome collect(
            OrderId orderId,
            Money amount,
            PaymentRequestId requestId
    );
}
~~~

Consumers can handle the statuses explicitly:

~~~java
PaymentOutcome outcome =
        paymentPort.collect(order.id(), order.total(), requestId);

switch (outcome) {
    case PaymentOutcome.Approved approved ->
            order.markPaid(approved.transactionId());
    case PaymentOutcome.Pending pending ->
            order.markPaymentPending(pending.requestId());
    case PaymentOutcome.Declined declined ->
            order.recordPaymentDecline(declined.reason());
}
~~~

This example uses modern Java sealed interfaces; exact syntax depends on the Java version and type conventions in the project. The key idea is modeling business outcomes explicitly so consumers do not confuse valid declines with technical incidents.

A useful rule of thumb:

- Use explicit result types for expected states on which business logic needs to branch.
- Use exceptions for abnormal errors or inability to proceed under the normal contract.
- Avoid representing the same failure mode simultaneously via special values like `null`, exceptions, and string error codes.

If a language or codebase uses `Result`/`Either` for technical errors as well, it can still be applied consistently. What matters is that consumers can distinguish cases and the compiler or tests help catch unhandled branches.

## 5. Bounding Handling at Each Layer Boundary

An error can travel across multiple layers. Each layer has its own responsibility; handling too early can lose context, while handling too late can expose internal details to consumers.

~~~mermaid
flowchart TB
    A[Provider SDK or Database Driver]
    B[Adapter / Infrastructure Boundary]
    C[Application or Domain Service]
    D[API Boundary]
    E[Client or UI]
    A -->|Technical exception| B
    B -->|Contract error| C
    C -->|Business decision| D
    D -->|Error code and safe response| E
~~~

### Infrastructure or Adapter Layer

This layer knows specific SDKs, drivers, and protocols. It can:

- Catch known exceptions from the library it integrates with.
- Translate them into errors belonging to the module's contract.
- Attach a correlation ID or internal diagnostic info.
- Preserve the root cause for logging or investigation.

This layer normally should not decide which message to show end users, whether to refund an order, or whether to ask users to log in again. It lacks sufficient context for those decisions.

### Application or Domain Layer

This layer knows use cases, current state, and domain policies. It can:

- Choose business branches for pending, declined, or conflict outcomes.
- Execute compensating actions if the workflow requires them.
- Decide whether to retry or wait for an event.
- Propagate errors up to the transport layer if no suitable business action exists.

This layer should not depend on exception names from a specific SDK. It should work with the error types and semantics published by adapters.

### API or Transport Layer

This edge layer translates internal outcomes into a protocol external consumers understand. For HTTP, it can map error types to status codes, stable error codes, response bodies, and correlation IDs. It must avoid sending stack traces, SQL statements, internal file paths, tokens, or unnecessary personal data.

### Consumer or User Interface

The consumer decides actions within its authority: fix input, prompt re-authentication, display status, wait for outcomes, or show a support reference ID. It should not infer behavior from internal message strings or retry endlessly just because an error occurred.

## 6. Handling Errors in HTTP and Public APIs

For HTTP APIs, status codes are part of the contract, yet they are usually not enough on their own. Consumers need a stable error code to distinguish cases sharing the same status code.

For example, an error response might follow this structure:

~~~json
{
  "type": "https://api.example.com/problems/payment-declined",
  "title": "Payment was declined",
  "status": 422,
  "code": "PAYMENT_DECLINED",
  "correlationId": "req-7f31",
  "detail": "The payment provider did not approve this transaction."
}
~~~

This is an illustrative example following problem details structure. Real contracts need to specify which fields are required, the language of `title`/`detail`, stable `code` values, and versioning rules. Do not use `detail` as a logic key because text can be edited or localized.

Some common mappings:

| Situation | Typical HTTP Status | Notes for Consumers |
| --- | --- | --- |
| Invalid request | 400 | Fix request structure or submitted data |
| Unauthenticated | 401 | Supply or refresh credentials |
| Insufficient permissions | 403 | Do not repeat the same request unless permissions change |
| Resource not found | 404 | Verify identifier or resource state |
| State conflict | 409 | Re-read state or resolve the conflict |
| Disallowed by business rule | 422 in some APIs | Inspect error code and specific rule |
| Rate limited | 429 | Respect `Retry-After` if provided |
| Server or transient dependency error | 500, 502, 503, 504 as applicable | Retry only if the operation is safe and policy allows |

There is no single mapping that fits every API. What matters is that a single API uses mappings consistently and documents how consumers should interpret them. For instance, 401 and 403 have different meanings; 409 does not automatically mean the same request can be resent; 500 does not guarantee the operation did not execute.

## 7. Bounding Retries and Preventing Duplicate Execution

Retries can overcome transient errors, but if every layer retries independently, call volume can multiply rapidly. For instance, an API gateway retrying 3 times, an application service retrying 3 times, and an HTTP client retrying 3 times can generate a huge number of calls to a dependency—amplifying load right when the system is already degraded.

A retry policy needs to specify:

- **Retryable error types:** timeouts or load limits may be retryable; invalid input or business declines generally are not.
- **Maximum attempts:** an explicit limit to avoid infinite loops.
- **Wait intervals:** use exponential backoff and jitter to avoid synchronized retry storms across clients.
- **Deadline:** total retry duration must fit within the time budget the consumer can wait.
- **Idempotency:** can the operation be resent without producing duplicate side effects?
- **Where retry lives:** pick one layer with the right context and avoid overlapping retry loops across layers.

For instance, when collecting payment, the client sends a stable request ID for the same payment intent. The provider or adapter needs to use an idempotency key per contract to recognize retries as the same operation. If the connection drops after the provider collected funds but before returning the response, the consumer can query status or resend with the same key under the defined policy.

Do not generate a new request ID on every retry of an old intent. Doing so can cause the provider to treat it as a brand-new transaction. For non-idempotent operations without an outcome lookup mechanism, the consumer may need to stop and trigger reconciliation rather than retrying blindly.

### Bounded Retry Example

~~~java
for (int attempt = 1; attempt <= maxAttempts; attempt++) {
    try {
        return paymentPort.collect(orderId, amount, requestId);
    } catch (PaymentTemporarilyUnavailableException ex) {
        if (attempt == maxAttempts || !deadline.hasTimeRemaining()) {
            throw ex;
        }
        sleep(backoffWithJitter(attempt));
    }
}
throw new IllegalStateException("Unreachable");
~~~

This pseudocode illustrates the policy. In a real application, use non-blocking waiting suited to the runtime, handle cancellation, and preserve the same request ID across all attempts. Only retry errors defined by the contract as safe to retry.

## 8. Do Not Swallow Errors and Do Not Catch Too Broadly

An error that is caught and ignored makes the caller believe the operation may have succeeded. For example, if the system fails to save an order yet only logs a warning and returns a success `Receipt`, order state and payment state can go out of sync.

~~~java
try {
    orderRepository.save(order);
} catch (Exception ex) {
    logger.warn("Could not save order");
}
return Receipt.created(order.id());
~~~

The code above is flawed: every exception is ignored and the method still reports success. The caller has no way to know the save failed.

A better approach is to let errors propagate to a boundary able to decide:

~~~java
try {
    orderRepository.save(order);
} catch (OrderStorageException ex) {
    throw new OrderPersistenceUnavailableException(
            correlationId,
            ex
    );
}
return Receipt.created(order.id());
~~~

If the current layer cannot recover, it should propagate a meaningful error rather than pretending success. Catch only the error types the layer understands and can handle. Catching `Exception` or `Throwable` too broadly often hides programming bugs, severe runtime errors, or conditions that should not be recovered locally.

Some principles:

- Do not use `null`, empty strings, or default values to mask failures.
- Do not log and continue if business state has not been guaranteed.
- Do not catch an error merely to rethrow the same error without adding context or changing responsibility.
- When translating errors, preserve the root cause for internal diagnostics.
- Do not return internal info or sensitive data in messages sent to consumers.
- Use structured logging and correlation IDs to link events across services.

## 9. Handling Partial Failures and Multi-Step Operations

A distributed workflow can complete several steps and then fail on a subsequent step. For example, stock has been reserved, but payment fails; or payment succeeded, while invoice issuance is temporarily unavailable.

In this situation, a generic error is insufficient to describe state. The contract needs to state which steps finished, which steps are pending, and whether compensating actions or continuation will occur.

Techniques that can be used:

- **Transactions:** use when operations lie within a single resource boundary supporting transactions.
- **Compensation:** execute a compensating action for completed steps if a later step fails and business rules allow it.
- **Saga or workflow:** manage state of multi-step workflows over time, including retries and compensation.
- **Outbox/inbox or idempotent processing:** manage data persistence and asynchronous event publishing/consumption.

Do not assume a database transaction can span an external vendor's API. With payments, if funds were captured but the order cannot be confirmed, the workflow may need a reconciliation-pending state or a refund operation. That is a business decision—it cannot be solved merely by catching an exception in a controller.

## 10. Observability and Security When Reporting Errors

Errors need enough information for operations and user support, without leaking sensitive data. Information can be split into two layers:

| Internal Info for Logs/Traces | Public Info for Consumers |
| --- | --- |
| Stack trace and root cause | Stable error code |
| Service name, host, and specific dependency | Safe description, not exposing infrastructure |
| Request ID, trace ID, span ID | Correlation ID or support reference |
| Controlled diagnostic details | Guidance appropriate for the consumer |
| Retry and timeout details | Retry status or retry window if contract permits |

Avoid logging tokens, passwords, card numbers, full personal data, or sensitive payloads. When needed for diagnosis, mask or hash identifiers appropriately, restrict log access, and set retention periods. Messages for users should be clear enough for them to know their next action without revealing details that could aid attacks or expose another user's data.

A correlation ID helps support locate logs for a request. It should not be used as proof of authentication or as a substitute for a transaction ID. Avoid returning stack traces or raw exception messages through public APIs.

## 11. End-to-End Example: Ordering API Calling Payment Service

Suppose a user submits an order request. Orders validates input, reserves stock, and calls `PaymentPort`. The error contract and responsibility boundaries can be designed as follows:

1. **Payment adapter:** receives timeout or provider error, maps it to a contract error such as `PAYMENT_PROVIDER_UNAVAILABLE` or `PAYMENT_RESULT_UNKNOWN`. Preserves root cause in internal logs.
2. **Order application service:** knows whether stock has been reserved and decides to mark payment pending, release stock, or start reconciliation according to policy.
3. **API controller:** maps domain errors to public status codes and error codes; does not decide reservation or refund rules itself.
4. **Client:** relies on error code and status to show messages, prompt data fixes, re-authenticate, or query status. The client does not resend a payment request with a new key.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant API as Orders API
    participant O as Order Service
    participant P as Payment Adapter
    participant V as Provider
    U->>API: POST /orders
    API->>O: createOrder(command)
    O->>P: collect(orderId, amount, requestId)
    P->>V: provider request
    V--xP: timeout / unknown result
    P-->>O: PaymentResultUnknown
    O->>O: mark payment pending / schedule reconciliation
    O-->>API: OrderPaymentPending
    API-->>U: 202 Accepted + order reference
    U->>API: GET /orders/{id}
    API-->>U: current payment status
~~~

This diagram illustrates one possible policy when payment outcome is unknown. In a real system, status codes and order states must accurately reflect the contract. If the system cannot guarantee the request was durably accepted for asynchronous processing, it should not return `202 Accepted` merely because a timeout occurred.

This example shows error-handling boundaries divided by decision authority. The adapter understands provider errors; the Order Service understands the order workflow; the API understands HTTP protocol; the client understands user experience.

## 12. Error Contract Design Checklist

Before publishing an API or interface, verify:

- Have important failure cases been classified by meaning?
- Can consumers distinguish input errors, business errors, permission errors, conflicts, and transient errors?
- Are error codes stable and independent of message wording?
- Does the contract clarify post-error state and retry conditions?
- Is the operation safe to resend; is an idempotency key needed?
- Are SDK or driver exceptions prevented from leaking outside the boundary?
- Does each layer handle only the errors for which it has context and decision authority?
- Are any errors swallowed, turned into fake successes, or caught too broadly?
- Do logs include correlation IDs and preserve root causes without recording sensitive data?
- Can consumers test error branches with contract tests or integration tests?

You do not need to publish dozens of error codes if consumers only make a few distinct decisions. Choose a level of granularity sufficient for consumers to act correctly, keep deep diagnostics internal, and maintain consistent semantics across implementations.

## 13. Conclusion

Designing meaningful errors means designing an essential part of the contract: consumers know the failure category, related state, and valid next actions. Errors should be classified by semantics, mapped across boundaries to hide implementation exceptions, and published with stable codes and safe information.

Bounding caller-side handling lets each layer do its proper job: adapters understand technical failures, business services decide rules and state, APIs translate to public protocols, and consumers act within their own scope. When retries, compensation, idempotency, and observability are clearly specified, the system can recover better without coupling components to each other's internal details.
