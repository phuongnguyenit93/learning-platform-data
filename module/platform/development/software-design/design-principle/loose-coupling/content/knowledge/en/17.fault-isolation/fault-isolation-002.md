# Designing Error Contracts So Callers Can Make Appropriate Decisions

**Chapter:** Fault Isolation  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

When a component calls a dependency, the result is not always success. The dependency may reject the request, fail to find data, hit a quota limit, be temporarily unavailable, return invalid data, or fail to respond before the deadline. If all these cases are collapsed into a single generic exception or a `False` return value, the caller cannot decide whether to fix input, retry, use substitute data, stop the operation, or request human intervention.

An **error contract** describes the failure situations a component can surface, the meaning of each situation, and how callers are allowed to react. This contract is part of the collaboration API, just like the contract for parameters and success results. It enables callers to handle errors by stable semantics without needing to know the underlying implementation's exceptions, status codes, or SDK details.

In loose coupling design, the goal is not to hide all errors. The goal is to expose enough information for the caller to make the right decision while keeping technology details inside the adapter. This lesson covers classifying errors, designing stable error types and payloads, distinguishing definitive failures from unknown outcomes, deciding between retry/fallback/escalation, and testing error contracts.

## 1. Why Error Contracts Matter

Suppose `CheckoutService` calls `InventoryService.reserve()` to reserve items. A naive implementation might catch every exception:

```python
try:
    inventory.reserve(order_id, items)
except Exception:
    return "Unable to place order"
```

This code does not distinguish among:

- requested quantity exceeding available stock;
- non-existent product SKU;
- caller lacking permission to reserve;
- Inventory being overloaded;
- a request timing out even though Inventory may have succeeded in reserving;
- invalid response data from Inventory.

Those situations require different decisions. Out-of-stock generally should not be retried automatically. Overload can be retried after a delay. A reservation timeout can have an unknown outcome, so immediately resending can create duplicate reservations. Malformed response data may be a contract violation requiring alerting and investigation.

If every error turns into `False`, the caller loses information. If every internal exception is propagated straight up, the caller becomes coupled to specific technologies. An error contract sits between those extremes: it exposes error categories meaningful to the caller without leaking implementation details.

## 2. Classifying Errors by Caller Decision

Exception names or error codes should reflect what the caller needs to know. A practical classification is based on what next action can be taken.

| Error group | Meaning | Typically appropriate decision |
|---|---|---|
| Input / validation error | Request violates rules or lacks data | Do not retry; return error to caller to fix input |
| Not found | Requested resource does not exist or is invisible to caller | Stop operation or handle per business rules |
| Forbidden / unauthorized | Caller lacks permission to perform action | Do not retry; reject and log per security policy |
| Business conflict | Current state does not permit the operation | Refresh state or request a different decision |
| Rate limit / quota | Dependency asks caller to slow down | Wait per `retry_after` if operation is still valid and safe to repeat |
| Temporarily unavailable | Dependency cannot process right now | Bounded retry or circuit breaker; fallback if contract permits |
| Timeout, unknown outcome | Caller does not know whether operation was executed | Look up status or retry with the same idempotency key |
| Contract / invalid data error | Response fails promised schema or semantics | Do not retry blindly; isolate, alert, and investigate |
| Unexpected internal error | Component hit a failure outside published cases | Return safe generic error, log/trace, and investigate |

This classification is not a mandatory list for every system. Choose the groups that callers actually need to distinguish. Avoid creating dozens of distinct error codes that do not lead to different decisions.

### 2.1. Business Errors and Technical Errors

**Business errors** reflect a valid condition in the domain, such as out of stock, order already cancelled, or payment declined. The caller may need to display a message or switch to another flow.

**Technical errors** reflect problems in communication or execution, such as connection refused, timeout, database unavailable, or unparseable response. The caller may retry, fall back, or report temporary unavailability depending on the operation.

Do not turn all technical errors into business errors like `OrderRejected`, because the caller might persist an incorrect business decision. Conversely, do not use technical exceptions like `HttpTimeoutError` as a public contract if callers do not need to know which HTTP library is used.

### 2.2. Recoverable Errors and Non-Retryable Errors

Retryability depends on both the error type and the operation. `ServiceUnavailable` may be transient, but retrying a non-idempotent write can cause duplicate side effects. `Conflict` might be resolved after reading fresh state, whereas resending the exact old request is not necessarily useful.

Therefore, a single `retryable=true` field is rarely sufficient. The contract should provide the error group, retry conditions, suggested wait time, and guarantees regarding side effects. The caller must also check the deadline and idempotency of the operation.

## 3. Distinguishing Definitive Failures from Unknown Outcomes

This is the most critical distinction when calling a dependency over a network.

Suppose Checkout sends a reservation request to Inventory. Inventory commits the reservation successfully, but the response is lost on the network. Checkout times out and does not know the outcome. From the caller's perspective, the operation did not complete within the wait window; from Inventory's perspective, the reservation may already exist.

Therefore, distinguish:

- **Definitive failure:** the contract indicates the operation was not performed or was rejected. For example, validation failed before mutating data.
- **Unknown outcome:** the caller did not receive sufficient evidence to know whether the operation executed. For example, a timeout after the request was sent.
- **Confirmed success:** the caller received a result satisfying the success conditions defined by the contract.

Never infer that "no response received" equals "no side effect occurred."

### 3.1. Reservation Example

```mermaid
sequenceDiagram
    participant C as Checkout
    participant I as Inventory
    C->>I: Reserve(order, items, idempotency_key)
    I->>I: Commit reservation
    I--xC: Response lost
    Note over C: Timeout - unknown outcome
    C->>I: GetReservationByKey(idempotency_key)
    I-->>C: Reservation was created
```

In this situation, Checkout should look up by idempotency key or resend with the same key if Inventory's contract guarantees repeated requests return the same result. It must not generate a new key and send another reservation request.

### 3.2. Representing Unknown State

You can use a dedicated error like `OperationOutcomeUnknown` or an explicit result type. What matters is that callers understand it must not be treated as a definitive failure.

Example:

```python
class OperationOutcomeUnknown(Exception):
    def __init__(self, operation_id: str, idempotency_key: str):
        self.operation_id = operation_id
        self.idempotency_key = idempotency_key
        super().__init__("operation outcome is not yet known")
```

Callers can use `operation_id` or `idempotency_key` to query status. Do not put secrets or full payloads inside exception messages.

## 4. Designing Stable Error Types at the Boundary

The error contract should belong to the application's language. Adapters translate specific database, HTTP client, or SDK errors into error types that callers understand.

### 4.1. Defining Errors Semantically

Python example:

```python
class InventoryError(Exception):
    """Public error of the Inventory contract."""


class InvalidReservationRequest(InventoryError):
    pass


class ProductNotReservable(InventoryError):
    pass


class InventoryTemporarilyUnavailable(InventoryError):
    def __init__(self, retry_after_seconds: float | None = None):
        self.retry_after_seconds = retry_after_seconds
        super().__init__("inventory is temporarily unavailable")


class ReservationOutcomeUnknown(InventoryError):
    def __init__(self, idempotency_key: str):
        self.idempotency_key = idempotency_key
        super().__init__("reservation outcome is unknown")


class InventoryContractViolation(InventoryError):
    pass
```

Callers can catch `InventoryTemporarilyUnavailable` or `ReservationOutcomeUnknown` without knowing whether Inventory uses PostgreSQL, HTTP, or another provider.

### 4.2. Adapter Translating Technology Errors

```python
class HttpInventoryAdapter:
    def __init__(self, client):
        self._client = client

    def reserve(self, request):
        try:
            response = self._client.post(
                "/reservations",
                json=request.to_payload(),
                headers={"Idempotency-Key": request.idempotency_key},
            )
        except NetworkTimeout as exc:
            raise ReservationOutcomeUnknown(
                request.idempotency_key
            ) from exc
        except ConnectionUnavailable as exc:
            raise InventoryTemporarilyUnavailable() from exc

        if response.status_code == 409:
            raise ProductNotReservable()
        if response.status_code == 429:
            raise InventoryTemporarilyUnavailable(
                retry_after_seconds=parse_retry_after(response.headers)
            )
        if response.status_code == 503:
            # Map to retryable only if the API guarantees the request was not executed.
            if response_has_code(response, "REQUEST_NOT_ACCEPTED"):
                raise InventoryTemporarilyUnavailable()
            raise ReservationOutcomeUnknown(request.idempotency_key)
        if response.status_code >= 500:
            raise ReservationOutcomeUnknown(request.idempotency_key)
        if response.status_code == 400:
            raise InvalidReservationRequest()

        try:
            payload = response.json()
            return Reservation.from_payload(payload)
        except (ValueError, KeyError, TypeError) as exc:
            raise InventoryContractViolation(
                "inventory returned an invalid reservation response"
            ) from exc
```

This is an illustrative mapping example; `response_has_code()` represents checking a stable error code published by the API provider. Map 503 to a retryable transient error only when the provider guarantees the request was not executed. Likewise, 429 must rely on the contract that rate limiting rejects the request prior to side effects. An arbitrary HTTP 5xx does not prove the operation did not happen: if the request reached the server and the server committed before failing, the outcome can still be unknown. Similarly, a connection error before sending the request can be a definitive transient failure, whereas a read timeout after sending usually must be treated as unknown. The adapter must distinguish transport phases if callers need to make different decisions.

Do not let raw SDK exceptions cross public boundaries. You can keep the original exception as `__cause__` for internal investigation, while ensuring public messages do not leak internal URLs, tokens, queries, or sensitive data.

### 4.3. Do Not Collapse All Errors into One Generic Code

An adapter that catches every exception and throws `DependencyFailed` strips callers of the ability to distinguish:

- invalid input;
- business rejection;
- dependency temporarily unavailable;
- unknown outcome;
- contract-violating response.

Conversely, you do not need a separate class for every provider error code. Map external errors with the same meaning and same handling decision into a single internal error group.

## 5. Error Contracts over HTTP or Messages

When errors cross process boundaries, exceptions cannot be passed directly. Errors must be represented as a stable payload.

### 5.1. Structured Error Responses

For example, an API can return:

```json
{
  "type": "https://api.example.test/problems/inventory-unavailable",
  "title": "Inventory temporarily unavailable",
  "status": 503,
  "code": "INVENTORY_TEMPORARILY_UNAVAILABLE",
  "detail": "The reservation service cannot process the request now.",
  "retry_after_seconds": 3,
  "correlation_id": "req-7f2a"
}
```

Fields should have clear purposes:

- `type` or `code` is a stable identifier for the error category;
- `title` is a short name containing no internal details;
- `status` is the HTTP code appropriate for the API;
- `detail` explains the situation at a level the caller can understand;
- `retry_after_seconds` appears only if there is a meaningful retry hint;
- `correlation_id` helps link to logs and traces without putting sensitive data into the response.

If using the Problem Details standard, follow its schema and semantics; extension fields should be documented. Do not include stack traces, SQL, internal hostnames, access tokens, or raw provider responses in error responses.

### 5.2. HTTP Status Codes Do Not Replace Semantic Contracts

HTTP status codes are part of the transport contract, but callers still need stable error codes and specific meanings. For example:

| Common HTTP status | Transport meaning | Example application error code |
|---|---|---|
| 400 | Invalid request | `INVALID_RESERVATION_REQUEST` |
| 401 / 403 | Unauthenticated / forbidden | `AUTHENTICATION_REQUIRED`, `RESERVATION_FORBIDDEN` |
| 404 | Resource not found | `PRODUCT_NOT_FOUND` |
| 409 | State or resource conflict | `PRODUCT_NOT_RESERVABLE` |
| 422 | Syntactically valid body violating rules | `RESERVATION_RULE_VIOLATION` |
| 429 | Rate limited | `RATE_LIMITED` |
| 503 | Service temporarily unavailable | `INVENTORY_TEMPORARILY_UNAVAILABLE` |
| 500 | Unexpected internal error | `INTERNAL_ERROR` |

This is a reference mapping, not a rigid rule for every API. What matters is keeping semantics consistent. A 500 response after a write has committed can still carry an unknown outcome; callers must not deduce that retrying with a new key is safe.

### 5.3. Error Contracts for Message Consumers

For asynchronous consumers, errors typically determine whether a message is acknowledged, retried, or sent to a dead-letter queue.

- Transient errors such as broker/database unavailability can be retried within limits.
- Schema errors or invalid data typically require isolating the message and alerting the owner.
- Business errors may be recorded as valid processing outcomes, depending on event and consumer semantics.
- Unknown errors after side effects require idempotency and reconciliation before reprocessing.

Do not retry every exception indefinitely. A poison message can block a partition and prevent other messages from advancing.

## 6. Error Contracts Must Specify Retryability

Callers can only retry safely when they know an operation is repeatable and when to try again.

### 6.1. Conditions for a Safe Retry

Before retrying, the caller must verify:

1. Is the error likely transient?
2. Does the request or business deadline still have enough time?
3. Is the operation idempotent or does it use an idempotency key?
4. Is the previous outcome guaranteed not to have occurred?
5. Is there an appropriate `Retry-After` or backoff?
6. Will the retry increase load on an already overloaded dependency?

If safety cannot be confirmed, query status or escalate to manual handling instead of resending an uncontrolled write operation.

### 6.2. Idempotency Keys

For operations creating reservations or payments, the caller generates a stable key for one business intent. Every retry of the same intent reuses that key. The receiving provider or service must ensure the same key does not create multiple independent side effects and returns an appropriate result.

Never generate a new key on each timeout. Doing so turns a retry into a new operation and can create duplicate reservations or duplicate charges.

### 6.3. Backoff and Jitter

Immediate repeated retries can trigger a request storm as a dependency recovers. A common strategy is exponential backoff with jitter and a maximum attempt count. For example, wait times grow as 0.2s, 0.4s, 0.8s, with added randomness and bounded by the deadline.

Do not retry concurrently across multiple layers without coordination. If the API gateway, application service, and SDK each independently retry three times, one operation can produce far more requests than expected. Designate one layer responsible for retries or share a clear retry budget.

### 6.4. Retry-After Is a Hint, Not an Unconditional Command

If the server returns `Retry-After`, the caller must still check deadlines, business limits, and idempotency before waiting. Do not keep an interactive user request open too long just because the server asked to wait. For background tasks, work can be re-queued with a scheduled next processing time.

## 7. Deciding Between Retry, Fallback, Fail Fast, or Escalate

An error contract is useful when it helps callers pick concrete actions.

| Situation | Caller action | What to avoid |
|---|---|---|
| Validation failure | Return error to caller to fix | Retrying the same payload |
| Insufficient permissions | Reject, log per policy | Falling back to broader default permissions |
| State conflict | Re-read state or request appropriate action | Repeatedly retrying the stale request |
| Rate limit | Wait per hint or enqueue | Burst retrying |
| Dependency transiently failing, idempotent op | Bounded retry or open circuit | Infinite retries |
| Dependency transiently failing, non-idempotent op | Look up, use idempotency key, or request reconciliation | Resending with a new key |
| Timeout with unknown outcome | Keep pending/unknown state and look up | Marking as definitive failure |
| Optional dependency failing | Use semantically valid fallback or omit add-on | Corrupting core data |
| Schema-violating response | Isolate, alert, and investigate | Blind retrying like a network glitch |
| Unexpected internal error | Fail safely, record trace, and route to ops | Returning stack traces or swallowing errors |

### 7.1. Fallbacks Must Be Permitted by the Contract

A fallback is appropriate only if the caller can produce a degraded yet valid result. For example, a cached review summary can be shown with an update timestamp if the business accepts stale data. Never use stale product prices to confirm checkout if rules require current pricing.

The contract must state how stale fallback data may be, how degraded mode is indicated, and when to reject instead. Without those conditions, a fallback can turn a technical incident into hard-to-detect data corruption.

### 7.2. Fail Fast and Circuit Breakers

Failing fast stops callers from waiting when a dependency is known to be unable to respond within the deadline or when a circuit breaker is open. It protects caller resources and stops sending load to a failing dependency.

A circuit breaker typically has closed, open, and half-open states. When open, calls are rejected quickly; after a wait period, a limited number of probes are allowed to test recovery. The caller still must decide what to do when the circuit is open: return a temporary error, use a cache, or enqueue the work.

### 7.3. Escalation and Reconciliation

Some errors cannot be resolved automatically. Examples include payment outcomes remaining unknown after multiple lookups, response data violating schemas, or two systems recording conflicting states. Operational contracts must specify when to raise alerts, route to a reconciliation queue, open a ticket, or require human handling.

Escalating does not mean ignoring the error. Preserve the operation ID, correlation ID, idempotency key, and last known state for investigation without logging sensitive data.

## 8. Example: Caller Handling Inventory's Error Contract

Suppose `CheckoutService` needs to reserve products. The port's public contract might be:

```python
from typing import Protocol


class InventoryPort(Protocol):
    def reserve(self, request: ReservationRequest) -> Reservation:
        """Reserve items using the idempotency key issued for the order intent."""
        ...

    def find_by_idempotency_key(self, key: str) -> Reservation | None:
        """Look up the recorded outcome for a reservation intent."""
        ...
```

The caller branches on error semantics:

```python
def reserve_for_checkout(inventory: InventoryPort, request):
    try:
        return inventory.reserve(request)
    except ProductNotReservable:
        raise CheckoutRejected("Product cannot be reserved")
    except InvalidReservationRequest:
        raise CheckoutInputError("Invalid reservation details")
    except ReservationOutcomeUnknown as exc:
        existing = inventory.find_by_idempotency_key(exc.idempotency_key)
        if existing is not None:
            return existing
        raise CheckoutPending("Verifying reservation outcome")
    except InventoryTemporarilyUnavailable as exc:
        raise CheckoutTemporarilyUnavailable(
            retry_after_seconds=exc.retry_after_seconds
        )
```

The code shows the caller making semantic decisions:

- do not retry when the product cannot be reserved;
- ask for corrected data when the request is invalid;
- look up status when the outcome is unknown;
- report temporary unavailability when the dependency hits a recoverable error.

In a real system, a lookup might still find nothing because the original request is still in flight or data has not yet synced. In that case, a pending state, bounded polling, or callbacks are needed. Never treat "not immediately found" as definitive proof that the operation did not happen unless the contract guarantees it.

## 9. Designing Stable Error Contracts Without Leaking Internals

An error contract needs enough information for callers to decide, while avoiding exposing details that aid attackers or couple callers to implementation details.

### 9.1. Information to Expose

- stable error code;
- error category or situation type;
- short caller-oriented description;
- whether retry or status lookup is appropriate, if semantics permit;
- suggested retry time if available;
- operation ID or correlation ID to aid reconciliation;
- data fields usable for business handling.

### 9.2. Information Not to Expose

- full stack traces;
- SQL, table names, or queries;
- internal hostnames, IPs, file paths, and internal topology;
- access tokens, secrets, cookies, or authentication headers;
- unnecessary personal data or sensitive payloads;
- raw provider messages if they contain internal details.

Internal logs may retain original exceptions under appropriate access controls. Public responses should include a correlation ID so operations teams can locate matching logs. Do not log secrets or full sensitive payloads merely for debugging convenience.

### 9.3. Do Not Branch Logic on Error Messages

Callers should never check strings like `if "timeout" in error.message`. Messages can be edited, translated, or changed across versions. Use stable error codes or typed errors; messages are solely for human explanation.

## 10. Versioning and Evolving Error Contracts

An error contract is an API. Removing an error code, changing its meaning, or altering retry conditions can break callers even when the success schema does not change.

Principles:

- Keep published error codes stable and never reuse the same code for a different meaning.
- Add new error types in a way that older callers can safely handle via a broader category.
- Never silently turn a transient error into a business error or vice versa.
- If an operation previously returned definitive failures and can now return unknown outcomes, treat that as a breaking contract change.
- Document extension fields, possible values, and behavior when callers encounter an unknown code.
- Provide a deprecation path when removing error codes or changing schemas.

Callers should have a default branch for unrecognized errors: do not retry blindly, return a safe error, log the correlation ID, and route to the appropriate investigation flow.

## 11. Testing Error Contracts

Tests must prove that each error type leads to the right decision and that implementations do not leak private exceptions.

### 11.1. Unit Tests for Caller Decisions

```python
def test_out_of_stock_is_not_retried(checkout, inventory_fake):
    inventory_fake.raise_on_reserve = ProductNotReservable()

    with pytest.raises(CheckoutRejected):
        checkout.place_order(valid_request())

    assert inventory_fake.reserve_calls == 1


def test_unknown_reservation_outcome_is_looked_up(checkout, inventory_fake):
    inventory_fake.raise_on_reserve = ReservationOutcomeUnknown("key-123")
    inventory_fake.reservation_by_key = existing_reservation()

    result = checkout.place_order(valid_request(idempotency_key="key-123"))

    assert result.reservation_id == inventory_fake.reservation_by_key.id
    assert inventory_fake.reserve_calls == 1
    assert inventory_fake.lookup_calls == 1
```

The first test confirms a business error does not trigger retries. The second test confirms a timeout with an unknown outcome triggers a lookup using the same key.

### 11.2. Contract Tests for Adapters

Run the same test suite against all implementations of `InventoryPort` to verify:

- provider errors are mapped to the right public error types;
- invalid responses become contract violation errors;
- timeouts on write operations are not reported as definitive failures if outcomes may be unknown;
- `retry_after` is parsed per contract and does not accept infinite or malformed values;
- no provider-specific exceptions or payloads leak across the internal API.

### 11.3. Integration Tests for Retries and Idempotency

In a test environment, simulate the provider committing an operation while the response is lost. Resend with the same idempotency key and confirm only one reservation exists. Also test expired keys or keys used outside their scope per system policy.

### 11.4. Testing API Error Responses

Verify status codes, error codes, schemas, and optional fields. Ensure responses contain no stack traces, secrets, SQL, or internal hostnames. Verify callers can handle unrecognized error codes without crashing or retrying infinitely.

## 12. Observing and Operating Errors by Contract

Error contracts need telemetry support so teams can detect and resolve issues.

Track by dependency and error code:

- occurrence counts for each error category;
- rates of transient errors, business errors, and unknown outcomes;
- retry counts and retry success rates;
- operations pending past their expected threshold;
- schema-violating responses;
- messages sent to dead-letter queues;
- circuit breaker open durations and fallback rates;
- time from detection to reconciliation or recovery.

Use protected correlation IDs, operation IDs, and idempotency keys to link related logs. Avoid putting IDs that may contain personal info or secret tokens into high-cardinality metric labels.

When an incident occurs, you need to know which error contract was triggered, how the caller chose retry/fallback/escalate, and whether the dependency executed side effects before failing. That distinguishes execution bugs from caller decision errors.

## 13. Common Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Catching all exceptions and returning `False` | Caller cannot distinguish next actions | Expose meaningful error categories |
| Propagating SDK exceptions across layers | Callers depend on provider tech and version | Map errors at the adapter |
| Treating timeouts as definitive failures | Can duplicate side effects | Use unknown state, lookups, and idempotency |
| Marking all errors as retryable | Retries business errors and causes cascading load | Retry by semantics, deadline, and idempotency |
| Branching logic on message strings | Logic breaks when messages are edited or localized | Use error codes / typed errors |
| Returning stack traces to clients | Leaks internal information | Return safe errors with a correlation ID |
| Using a single `INTERNAL_ERROR` for everything | Loses observability and decision clarity | Maintain proper public error groups, record internal details in logs |
| Unbounded stale-data fallbacks | Returns wrong results that look successful | Publish freshness and fallback conditions |
| Uncoordinated retries across multiple layers | Amplifies load and exceeds deadlines | Choose a retry-owning layer and shared budget |

## 14. Process for Designing an Error Contract

When creating or modifying an API, port, or event handler, follow these steps:

1. **Enumerate failure modes.** Consider validation, permissions, business state, quotas, timeouts, infrastructure errors, and contract-violating responses.
2. **Determine caller meaning.** Which cases must callers distinguish to make different decisions?
3. **Separate known failures from unknown outcomes.** Especially for writes or side-effecting operations.
4. **Define stable error types/codes.** Use the application's language, not copies of provider exceptions.
5. **Document retry and fallback conditions.** State deadlines, idempotency, retry-after, freshness, and attempt limits.
6. **Map errors at the adapter.** Keep technology details outside internal contracts.
7. **Protect sensitive information.** Expose enough context without revealing stack traces, secrets, or topology.
8. **Write contract tests.** Check mappings, caller behavior, response schemas, and idempotency.
9. **Manage versioning and telemetry.** Track usage, new errors, and impact when changes occur.

A good error contract helps callers answer three questions: *What happened? Do I know whether side effects occurred? What is the safe next action?* If callers still need to parse messages or know a specific SDK to answer those, the contract is not clear enough.

## 15. Conclusion

An error contract is part of the collaboration contract. It defines failure situations, their meanings, and the information callers need to decide whether to fix input, stop, retry, fall back, look up status, or escalate. Distinguishing business errors, technical errors, and unknown outcomes is especially critical for operations with side effects.

Define errors in the stable language of the application, map technology exceptions at adapters, publish clear error codes and recovery conditions, and protect internal details. Combine idempotency, deadlines, bounded retries, semantically sound fallbacks, and contract tests so callers can react safely. When both successes and failures have transparent contracts, components can change implementations with far less cascading coupling.
