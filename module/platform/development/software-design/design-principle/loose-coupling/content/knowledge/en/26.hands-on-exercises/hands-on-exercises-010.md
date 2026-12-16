# Writing Contract Tests Alongside Dependency Failure Scenarios

## Practice Objectives

In this hands-on exercise, you will design and write tests for a consumer using an external payment gateway. You will verify both the collaboration contract and how the system responds when the dependency fails.

Upon completion, you will be able to:

- Distinguish what belongs to the consumer's contract from what is a provider detail.
- Write a port with clear data types and semantics.
- Write shared contract tests applicable across multiple port implementations.
- Write consumer tests with fakes to verify behavior when the provider succeeds, declines, is unavailable, or returns an unknown outcome.
- Write adapter tests verifying translation of provider responses, exceptions, and timeouts.
- Verify retry, idempotency, circuit breaker, and error recovery without creating duplicate transactions.
- Distinguish failures guaranteed not to have executed side effects from failures where the transaction outcome is undetermined.

## 1. Context and Requirements

An e-commerce application has an order payment use case. `CheckoutApplicationService` uses `PaymentGateway` to ask the payment provider to authorize funds.

The design must guarantee:

1. The consumer depends only on an application-owned port.
2. The port describes inputs, business outcomes, and meaningful failure scenarios.
3. Adapters translate the provider's API/SDK into the internal contract.
4. The consumer never marks an order paid when the outcome is unknown.
5. Retrying the same payment intent must use the same idempotency key.
6. Tests can simulate failures without calling a real provider on every run.

Collaboration diagram:

~~~mermaid
flowchart LR
    A[CheckoutApplicationService] --> P[PaymentGateway port]
    P --> D[Payment adapter]
    D --> V[External payment provider]
    A --> O[OrderRepository]
    D --> C[HTTP client / SDK]
~~~

The application service orchestrates the use case. The port defines the contract the consumer needs. The adapter knows how to call the provider. Consumer tests can swap the port with a fake; adapter tests can use a mock server or sandbox.

## 2. Classify Outcomes and Failures Before Writing Tests

An external dependency failure does not always carry the same meaning. You must distinguish at least three cases:

| Situation | What Can Be Concluded | How the Consumer Should React |
| --- | --- | --- |
| Connection refused before request was sent | Transport evidence shows provider never received the request | Keep retryable status; do not mark paid or declined. |
| Provider declines per business rules | Definite rejection outcome | Mark payment declined and return an appropriate reason. |
| Timeout after request may have reached provider | Unknown whether provider processed the side effect | Mark outcome unknown; reconcile or retry with same idempotency key. |

Never turn every exception into `Declined`. Timeout does not mean declined. If the provider already captured funds and the response was lost, treating timeout as `Declined` can let the application allow paying again.

Likewise, HTTP 5xx does not prove a request was not processed. If the provider may have committed the transaction before returning the error, the adapter must expose an unknown outcome or query a lookup API to reconcile.

### 2.1. Internal Outcome Contract

Example in Java 17 or later:

~~~java
public record Money(long minorUnits, String currency) {}

public record PaymentRequest(
    String orderId,
    Money amount,
    String idempotencyKey
) {}

public sealed interface AuthorizationResult {
    record Approved(String paymentReference)
        implements AuthorizationResult {}

    record Declined(String reasonCode)
        implements AuthorizationResult {}

    record Pending(String providerReference)
        implements AuthorizationResult {}
}
~~~

Port:

~~~java
public interface PaymentGateway {
    AuthorizationResult authorize(PaymentRequest request);
}
~~~

Two technical exceptions with distinct semantics:

~~~java
public final class PaymentProviderUnavailableException
        extends RuntimeException {
    public PaymentProviderUnavailableException(String message) {
        super(message);
    }
}

public final class PaymentOutcomeUnknownException
        extends RuntimeException {
    private final String idempotencyKey;

    public PaymentOutcomeUnknownException(
        String idempotencyKey,
        Throwable cause
    ) {
        super("Payment outcome is unknown", cause);
        this.idempotencyKey = idempotencyKey;
    }

    public String idempotencyKey() {
        return idempotencyKey;
    }
}
~~~

`PaymentProviderUnavailableException` is used only when the adapter knows the request was not accepted by the provider or has an equivalent guarantee. `PaymentOutcomeUnknownException` is used when the request may have been processed but the caller did not receive a reliable outcome.

A port may choose to represent these cases via exceptions or dedicated result types. What matters is consistent semantics, documentation, and protection via contract tests.

## 3. Define the Contract Before Writing Tests

Contract tests verify guarantees every port implementation must obey. They should not test internal details of a specific adapter.

For `PaymentGateway`, the minimum contract in this exercise includes:

- Valid requests send order ID, amount, currency, and idempotency key.
- `Approved` results contain a non-blank payment reference.
- Business rejections are represented as `Declined`, never turned into generic infrastructure failures.
- In-progress outcomes are represented as `Pending`.
- Errors where the provider definitely did not receive the request are distinguished from unknown outcomes.
- Repeating the same request with the same idempotency key does not create an additional payment.
- Same idempotency key with a different payload must be rejected or handled per published conflict policy.

Not every provider supports idempotency identically. Include that guarantee in the contract only if adapters can fulfill and verify it. If a provider lacks support, an application-side lookup or tracking mechanism is needed; never promise a guarantee the system cannot uphold.

### 3.1. Test Scenario Matrix

| Category | Scenario | Expected Result |
| --- | --- | --- |
| Success | Provider confirms transaction | `Approved` with valid reference. |
| Business | Provider declines card or limit | `Declined` with normalized reason code. |
| Asynchronous | Provider accepts processing with no final result yet | `Pending` with reference if available. |
| Connection | Connection refused before sending request | `PaymentProviderUnavailableException`. |
| Timeout | Request sent, response did not arrive | `PaymentOutcomeUnknownException`. |
| Server error | Provider returns 5xx, side effect unclear | `Unknown` or classified per provider's official guarantees. |
| Bad payload | Unparseable response after provider may have processed | `Unknown`; do not silently turn into `Declined`. |
| Rate limit | Provider returns 429 with `Retry-After` | Retry only per policy and deadline; keep idempotency key. |
| Duplicate | Same request and same key resent | Same logical outcome, no second side effect created. |
| Key conflict | Same key with different amount/order | Clear conflict error, no new transaction created. |
| Circuit breaker | Circuit is open, request not sent | Reports unavailable/retryable per contract. |
| Recovery | Provider recovers | Request can be safely processed under same key or reconciled. |

## 4. Write Shared Contract Tests for the Port

One contract suite can run against multiple implementations: stateful fakes, adapters using a mock server, and adapters connecting to a sandbox. Thus, all implementations must satisfy the same rules.

JUnit 5 test skeleton:

~~~java
abstract class PaymentGatewayContractTest {

    protected abstract PaymentGateway createGateway();

    protected abstract void resetProviderState();

    @BeforeEach
    void reset() {
        resetProviderState();
    }

    @Test
    void returnsApprovedWhenPaymentIsAccepted() {
        PaymentGateway gateway = createGateway();

        AuthorizationResult result = gateway.authorize(
            new PaymentRequest(
                "order-100",
                new Money(2500, "VND"),
                "pay-order-100"
            )
        );

        assertThat(result)
            .isInstanceOf(AuthorizationResult.Approved.class);
        assertThat(((AuthorizationResult.Approved) result)
            .paymentReference()).isNotBlank();
    }

    @Test
    void returnsDeclinedForBusinessRejection() {
        PaymentGateway gateway = createGateway();

        AuthorizationResult result = gateway.authorize(
            requestForDeclinedPayment()
        );

        assertThat(result)
            .isInstanceOf(AuthorizationResult.Declined.class);
    }

    @Test
    void preservesIdempotencyForTheSameRequest() {
        PaymentGateway gateway = createGateway();
        PaymentRequest request = validRequestWithStableKey();

        AuthorizationResult first = gateway.authorize(request);
        AuthorizationResult second = gateway.authorize(request);

        assertThat(second).isEqualTo(first);
        assertThat(numberOfCreatedPayments(request.idempotencyKey()))
            .isEqualTo(1);
    }
}
~~~

Helpers such as `requestForDeclinedPayment` and `numberOfCreatedPayments` are supplied by each implementation's fixture. The example illustrates suite structure; tests running against a real provider need a sandbox and provider-supported side-effect verification.

### 4.1. Run the same contract suite against each implementation

Example with a fake:

~~~java
class FakePaymentGatewayContractTest
        extends PaymentGatewayContractTest {

    private InMemoryPaymentProvider provider;

    @BeforeEach
    void setUpProvider() {
        provider = new InMemoryPaymentProvider();
    }

    @Override
    protected PaymentGateway createGateway() {
        return new InMemoryPaymentGateway(provider);
    }

    @Override
    protected void resetProviderState() {
        if (provider != null) {
            provider.clear();
        }
    }
}
~~~

For an HTTP adapter, another test class can start a mock server and return fixture responses. Contract tests keep the same semantic assertions; separate adapter tests verify HTTP mapping.

## 5. Write Consumer Tests with Fakes to Simulate Failures

Consumer tests verify that the use case reacts properly to port outcomes. These tests should not know provider HTTP statuses, SDK exceptions, or JSON schemas.

Suppose use case outcomes are:

~~~java
public enum CheckoutPaymentStatus {
    PAID,
    DECLINED,
    PENDING,
    RETRYABLE_FAILURE
}

public record CheckoutResult(
    CheckoutPaymentStatus status,
    String reference
) {}
~~~

Service:

~~~java
public final class CheckoutApplicationService {
    private final PaymentGateway gateway;
    private final OrderRepository orders;

    public CheckoutApplicationService(
        PaymentGateway gateway,
        OrderRepository orders
    ) {
        this.gateway = gateway;
        this.orders = orders;
    }

    public CheckoutResult pay(String orderId) {
        Order order = orders.getRequired(orderId);
        PaymentRequest request = new PaymentRequest(
            order.id(),
            order.total(),
            order.paymentIdempotencyKey()
        );

        try {
            AuthorizationResult result = gateway.authorize(request);

            if (result instanceof AuthorizationResult.Approved approved) {
                order.markPaid(approved.paymentReference());
                orders.save(order);
                return new CheckoutResult(
                    CheckoutPaymentStatus.PAID,
                    approved.paymentReference()
                );
            }

            if (result instanceof AuthorizationResult.Declined declined) {
                order.markPaymentDeclined(declined.reasonCode());
                orders.save(order);
                return new CheckoutResult(
                    CheckoutPaymentStatus.DECLINED,
                    null
                );
            }

            AuthorizationResult.Pending pending =
                (AuthorizationResult.Pending) result;
            order.markPaymentPending(pending.providerReference());
            orders.save(order);
            return new CheckoutResult(
                CheckoutPaymentStatus.PENDING,
                pending.providerReference()
            );
        } catch (PaymentProviderUnavailableException exception) {
            order.markPaymentRetryable();
            orders.save(order);
            return new CheckoutResult(
                CheckoutPaymentStatus.RETRYABLE_FAILURE,
                null
            );
        } catch (PaymentOutcomeUnknownException exception) {
            order.markPaymentOutcomeUnknown();
            orders.save(order);
            return new CheckoutResult(
                CheckoutPaymentStatus.PENDING,
                null
            );
        }
    }
}
~~~

This is illustrative code. In a real application, persisting orders, publishing events, and making network calls must be designed around appropriate transaction boundaries. Do not hold a database transaction open while waiting on a provider unnecessarily.

A fake can be configured per scenario:

~~~java
final class StubPaymentGateway implements PaymentGateway {
    private AuthorizationResult result;
    private RuntimeException failure;
    private PaymentRequest lastRequest;

    void returns(AuthorizationResult result) {
        this.result = result;
        this.failure = null;
    }

    void throwsException(RuntimeException failure) {
        this.failure = failure;
    }

    PaymentRequest lastRequest() {
        return lastRequest;
    }

    @Override
    public AuthorizationResult authorize(PaymentRequest request) {
        this.lastRequest = request;
        if (failure != null) {
            throw failure;
        }
        return result;
    }
}
~~~

### 5.1. Test when provider has not received the request

~~~java
@Test
void marksPaymentRetryableWhenProviderIsUnavailable() {
    StubPaymentGateway gateway = new StubPaymentGateway();
    gateway.throwsException(
        new PaymentProviderUnavailableException("connection refused")
    );

    CheckoutResult result = serviceUsing(gateway).pay("order-100");

    assertThat(result.status())
        .isEqualTo(CheckoutPaymentStatus.RETRYABLE_FAILURE);
    assertThat(order("order-100").isPaid()).isFalse();
    assertThat(order("order-100").isPaymentRetryable()).isTrue();
}
~~~

The test proves connection errors are not misinterpreted as declined or succeeded payments. It also verifies the order state allows retrying.

### 5.2. Test timeout with unknown outcome

~~~java
@Test
void doesNotTreatUnknownOutcomeAsDeclined() {
    StubPaymentGateway gateway = new StubPaymentGateway();
    gateway.throwsException(
        new PaymentOutcomeUnknownException(
            "pay-order-100",
            new SocketTimeoutException("read timed out")
        )
    );

    CheckoutResult result = serviceUsing(gateway).pay("order-100");

    assertThat(result.status())
        .isEqualTo(CheckoutPaymentStatus.PENDING);
    assertThat(order("order-100").isPaid()).isFalse();
    assertThat(order("order-100").isPaymentDeclined()).isFalse();
    assertThat(order("order-100").requiresPaymentReconciliation()).isTrue();
}
~~~

This is an essential test: the consumer cannot conclude the transaction failed merely because the response was lost.

### 5.3. Test keeping idempotency key across retries

~~~java
@Test
void reusesTheSameIdempotencyKeyForTheSamePaymentAttempt() {
    StubPaymentGateway gateway = new StubPaymentGateway();
    gateway.returns(new AuthorizationResult.Pending("provider-ref"));
    CheckoutApplicationService service = serviceUsing(gateway);

    service.pay("order-100");
    String firstKey = gateway.lastRequest().idempotencyKey();

    service.pay("order-100");
    String secondKey = gateway.lastRequest().idempotencyKey();

    assertThat(secondKey).isEqualTo(firstKey);
}
~~~

The test models the same payment attempt. If the user deliberately starts a new payment attempt after the previous one terminated, the system may generate a new key per business rules. Never generate a new key just because a request timed out.

## 6. Test Adapter Mapping of Provider Errors

Consumer tests do not check which exception HTTP 503 maps to. That is the responsibility of adapter tests.

Suppose the provider API returns:

- 200 with status `APPROVED`.
- 200 with status `DECLINED`.
- 202 with status `PROCESSING`.
- 429 with `Retry-After`.
- 503 or timeout.

The adapter must map according to semantics promised by the provider, not just HTTP status numbers.

Example skeleton:

~~~java
class HttpPaymentGatewayTest {

    @Test
    void mapsApprovedResponseToInternalResult() {
        mockServer.enqueueJson(
            200,
            """
            {"status":"APPROVED","reference":"p-900"}
            """
        );

        AuthorizationResult result = gateway().authorize(validRequest());

        assertThat(result)
            .isEqualTo(new AuthorizationResult.Approved("p-900"));
    }

    @Test
    void mapsBusinessDeclineWithoutLeakingProviderException() {
        mockServer.enqueueJson(
            200,
            """
            {"status":"DECLINED","reason":"LIMIT_EXCEEDED"}
            """
        );

        AuthorizationResult result = gateway().authorize(validRequest());

        assertThat(result).isEqualTo(
            new AuthorizationResult.Declined("LIMIT_EXCEEDED")
        );
    }
}
~~~

`mockServer` is an HTTP mock fixture; its exact API depends on WireMock, MockWebServer, or whichever test server the project uses.

### 6.1. Test connection refused

Have the client call a port with no listening server or use a transport simulating connection failure before sending the body.

Verify:

- The adapter throws `PaymentProviderUnavailableException`.
- No provider reference is created.
- No logs contain credentials or sensitive data.
- Retry policy only retries up to configured limits.

Classify as unavailable only when the adapter has evidence the request was not accepted. If the transport cannot determine whether the request reached the server, use outcome unknown.

### 6.2. Test timeout after server received request

Use a test server that records the idempotency key and request body, then delays or closes the connection before returning a response.

Verify:

- The adapter does not convert the timeout into `Declined`.
- The adapter throws `PaymentOutcomeUnknownException` or an equivalent `Unknown` status.
- The idempotency key in the exception/request is preserved.
- Subsequent calls use the same key or execute a reconciliation query.
- The provider fixture creates only one side effect for the same key.

This scenario simulates the most dangerous case: the server may have processed the request, yet the caller does not know the outcome.

### 6.3. Test HTTP 5xx

Do not assume all 5xx responses share the same semantics:

- If the provider guarantees a request was not processed when returning a specific error code, the adapter may classify it as retryable.
- If the provider may have processed the request before encountering an error, the adapter must represent an unknown outcome.
- If provider documentation is unclear, the safe design is never issuing a new charge with a new key; query or reconcile using the old key.

Tests must reflect the provider's actual guarantees.

### 6.4. Test malformed responses

A provider can return JSON missing fields, an unrecognized status, or an unparseable body. If the request may have been processed, a parse error does not mean the transaction was declined.

Verify the adapter:

- Does not default to `Approved`.
- Does not create `Declined` merely because the parser failed.
- Returns `Unknown` or an exception with equivalent semantics.
- Logs a correlation ID and technical error code without logging sensitive full payloads.

## 7. Test Retry, Backoff, and Circuit Breaker

Retries help recover from transient failures but can produce duplicate side effects if misused.

### 7.1. Retry policy

A retry policy must specify:

- Which failures are retried.
- Maximum number of attempts.
- Backoff between attempts.
- Overall deadline.
- Whether the idempotency key is preserved.
- When to stop and transition to reconciliation.

Never retry indefinitely. Never retry business failures such as `Declined`. Never generate a new key for the same payment intent.

### 7.2. Circuit breaker

A circuit breaker prevents repeatedly calling a provider when the dependency is failing. Typical states include:

- **Closed:** allows requests through and tracks failures.
- **Open:** blocks requests during recovery time.
- **Half-open:** allows a limited number of probe requests to test whether the provider has recovered.

When the circuit is open, the request is not sent. The consumer can receive an unavailable/retryable error per contract. In half-open, only permitted probes reach the provider.

### 7.3. Test circuit breaker

A test should verify:

1. After consecutive failures exceed the threshold, the circuit transitions to `Open`.
2. Subsequent requests do not call the provider.
3. Consumers receive an unavailable/retryable outcome with clear semantics.
4. After the wait duration, the circuit permits a probe in `Half-open`.
5. A successful probe transitions the circuit back to `Closed`.
6. A failed probe transitions the circuit back to `Open`.

Use a fake clock or controllable scheduler so tests stay deterministic. Avoid long sleeps in unit tests.

### 7.4. Bulkhead and resource limits

If all requests share one unbounded executor, a slow provider can exhaust threads and degrade other use cases. A bulkhead caps concurrent requests or isolates pools per dependency.

Tests should verify that when the pool is full, new requests fail fast according to published semantics without starving resources for the rest of the application.

## 8. Contract Tests for Failure Semantics

Contract tests do not verify only the happy path. Port implementations must share consistent representation of critical failure situations.

| Condition | Contract Must Guarantee |
| --- | --- |
| Provider declines | Return `Declined` and internal reason code. |
| Provider is processing | Return `Pending`, never assume completion. |
| Request definitely not sent | Report unavailable/retryable. |
| Request may have been sent and processed | Report outcome unknown, keep key for reconciliation. |
| Resent with same key and same payload | Create no extra side effect if contract guarantees idempotency. |
| Same key, different payload | Report conflict per contract. |
| Unknown new response | Do not default to success; handle safely and observably. |

If the fake and real adapter have different semantics, consumer tests can pass while production fails. Therefore, the contract suite should run against both fakes and adapters, and adapters should have additional integration tests with a sandbox whenever possible.

## 9. Design Error Recovery Workflows

A dependency failure needs a path to continue work.

### 9.1. When the request was definitely not sent

1. Persist a retryable payment status.
2. Retain the payment attempt ID and idempotency key.
3. Retry within the retry budget.
4. If the deadline is exceeded, show an error state or allow resuming later.

### 9.2. When the outcome is unknown

1. Persist status `PAYMENT_OUTCOME_UNKNOWN`.
2. Prevent creating a new charge with a different key for the same attempt.
3. Query the provider using the reference or idempotency key if the API supports it.
4. Wait for webhook/confirmation events if supported by the provider.
5. If still unresolved, route to a reconciliation queue or operational workflow.
6. Transition to `Paid` or `Declined` only upon reliable evidence.

### 9.3. When the provider recovers

Do not replay all waiting requests simultaneously in a thundering herd. Limit concurrency, keep keys, apply backoff, and track outcomes. For critical workflows, use an outbox or durable jobs so requests are not lost on process restarts.

### 9.4. Do not hold database transactions across long network calls

Typically, persist the payment attempt first, execute the external call outside long transactions, then persist the outcome in a new transaction. Design intermediate states and optimistic locking or versioning to prevent two workers from processing the same attempt.

## 10. Step-by-Step Practice Scenario

Execute the exercise in order:

### Step 1: Read the Current Contract

- Identify the port the consumer currently uses.
- List inputs, outputs, exceptions, and side effects.
- Document idempotency and timeout semantics.
- Check whether provider data types leak through the port.

### Step 2: Write Contract Tests for Happy Path

- `Approved` returns a valid reference.
- `Declined` returns a reason code.
- `Pending` is not misinterpreted as completed.
- Requests forward order ID, amount, currency, and key accurately.

### Step 3: Write Consumer Tests for Failures

- Connection refused.
- Timeout after the request may have been processed.
- Provider unavailable while circuit is open.
- Provider returns an unknown outcome.

Verify the order is never erroneously marked `Paid` or `Declined`.

### Step 4: Write Adapter Tests

- Map HTTP success to `Approved`/`Declined`/`Pending`.
- Map connection and timeout errors with accurate semantics.
- Handle 429/5xx per provider policy.
- Handle malformed responses safely.
- Never let SDK exceptions leak to consumers.

### Step 5: Verify Idempotency and Retry

- Send the same request twice with the same key.
- Verify only one side effect occurs.
- Simulate timeout after the provider recorded the request.
- Retry or query with the same key.
- Verify no second charge is created.

### Step 6: Verify Recovery

- Simulate provider outage.
- Verify retryable or unknown status is persisted durably.
- Restore provider availability.
- Verify worker/reconciliation processes the stale attempt.
- Verify final state matches the provider outcome.

## 11. Acceptance Criteria

The exercise is complete when:

- [ ] Consumer depends only on an internal port.
- [ ] Port exposes no SDK types or HTTP response types.
- [ ] Contract tests run against at least one fake implementation.
- [ ] Adapter tests verify mapping of `Approved`, `Declined`, and `Pending`.
- [ ] Connection refused is distinguished from unknown outcome.
- [ ] Timeout after request receipt is not treated as `Declined`.
- [ ] Same payment attempt preserves the same idempotency key on retry.
- [ ] Tests prove duplicate requests create no second side effect when the provider contract supports idempotency.
- [ ] Open circuit breaker sends no requests to the provider.
- [ ] Malformed responses are handled safely.
- [ ] Consumer never marks an order `Paid` when the outcome is unknown.
- [ ] A reconciliation or tracking mechanism exists for unknown attempts.
- [ ] Tests do not rely on long sleeps or production providers.

## 12. Post-Practice Analysis Questions

1. Why should connection refused and read timeout not map to the same status?
2. If the provider returns HTTP 500 after recording payment, what must the consumer do?
3. Where should the idempotency key be generated and how long should it live?
4. When a provider does not support idempotency, what mechanisms can reduce duplicate risk?
5. What should contract tests verify across all adapters, and what belongs specifically to the HTTP adapter?
6. Does an `Open` circuit breaker mean the provider declined the transaction? Why?
7. Why is a fake returning only success and decline insufficient to test failure semantics?
8. If a response is unparseable, under what condition can you conclude the request was not processed?
9. Should HTTP 429 be retried? Which headers, deadlines, and semantics must be checked?
10. How do you know a payment attempt stuck in `unknown` has been reconciled?

## 13. Common Pitfalls When Writing Contract Tests

**Testing only the happy path.** Consumers may handle steady providers correctly while failing on timeouts or pending states. Add a failure matrix.

**Mocking the SDK directly in consumer tests.** Tests become tied to provider types and HTTP details. Consumers should mock/fake the internal port.

**Fakes that do not enforce idempotency.** Tests fail to catch duplicate side effects. Fakes must simulate the guarantees published by the contract.

**Treating timeouts as declines.** Responses can be lost after the provider processed them. Use unknown outcomes and reconciliation.

**Retrying with a new key.** Each attempt can create a new transaction. Keep the key stable for the same payment attempt.

**Retrying all 5xx errors.** Providers may have committed side effects before failing. Classify according to documentation and verified behavior.

**Using sleep to test circuit breakers.** Tests become slow and flaky. Use a fake clock or controllable scheduler.

**Testing adapters only with mock success responses.** Error mapping and malformed payloads remain untested. Add failure fixtures.

**Allowing fakes and adapters to have different semantics.** Consumer tests pass while production behaves differently. Run the contract suite on multiple implementations.

**Not persisting recovery state.** Process restarts can lose pending attempts. Use durable state, an outbox, or reconciliation jobs.

## 14. Final Review Checklist

- Does the contract describe both business outcomes and infrastructure failures?
- Does the consumer distinguish unavailable, declined, pending, and unknown?
- Does the adapter hide provider types and exceptions?
- Do contract tests run on multiple implementations?
- Do consumer tests cover failure paths without needing network access?
- Do adapter tests verify request/response mapping and transport errors?
- Are retries bounded and do they preserve the idempotency key?
- Are timeouts that could cause undetermined side effects handled?
- Do circuit breakers and bulkheads have understandable semantics?
- Is there a reconciliation mechanism when outcomes are unknown?
- Are metrics/logs/traces sufficient for investigation without exposing sensitive data?
- Are tests deterministic and runnable in CI?

## Conclusion

Contract testing must verify both normal collaboration and how consumers respond when dependencies fail. Ports should publish clear semantics so consumers stay independent of specific SDKs or protocols. Adapters translate provider responses and errors. In particular, you must distinguish errors where a request was definitely not sent from timeouts that may occur after the provider executed a side effect. Contract tests, consumer tests, and adapter tests complement one another; idempotency and reconciliation protect workflows when outcomes are unknown. When these guarantees are tested, the system can swap implementations and recover from failures while keeping collaboration contracts stable.
