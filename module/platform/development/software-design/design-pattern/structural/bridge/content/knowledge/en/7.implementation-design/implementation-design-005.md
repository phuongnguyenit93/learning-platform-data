# Distinguishing Backend-Specific State from Abstraction Business State

In Bridge, the abstraction holds a reference to the implementor and delegates execution operations to it. Both sides can have their own state, yet they serve different purposes. **Business state** describes where an object in the problem domain stands and what it is permitted to do; **backend state** describes how the implementation component is currently operating in order to carry out requests.

Distinguishing these two kinds of state prevents the abstraction class from depending on infrastructure details, while preventing a shared backend from mistakenly storing data belonging to individual business objects. This lesson uses a subscription service and payment processor example to show which state belongs on each side, how data is passed across Bridge calls, and how results are handled without mixing the two responsibilities.

## 1. Two Kinds of State Answer Two Different Questions

Consider a subscription management system. Each subscription can be renewed by card or bank transfer.

| Side | Question to answer | Example state |
|---|---|---|
| Abstraction (`Subscription`) | What business state is this subscription in? | Subscription ID, service plan, amount due, `ACTIVE`/`PAST_DUE`/`CANCELLED` status, most recent successful payment |
| Implementor (`PaymentProcessor`) | How is the payment processor operating? | Provider endpoint, client/connection pool, connection status, consecutive transport failures, circuit breaker, technical session token |

Business state must be meaningful to product rules. For example, a cancelled subscription must not renew; a past-due subscription may have restricted access rights. These rules remain true even if the system switches from card processing to bank transfer.

Backend state serves operation execution. For instance, a dropped connection, an access token needing refresh, or an open circuit breaker can make a payment request temporarily unexecutable. Those states are meaningful to the processor and system operations, yet they do not automatically mean the subscription has been cancelled or the customer failed to pay.

## 2. Viewing Both Sides in a Bridge Diagram

The following diagram shows how the abstraction and implementor can own different data:

```mermaid
classDiagram
    class Subscription {
        <<Abstraction>>
        -String subscriptionId
        -SubscriptionStatus status
        -long renewalAmount
        -String lastPaymentReference
        -PaymentProcessor processor
        +renew(billingPeriod)
        +cancel()
    }
    class MonthlySubscription {
        <<Refined Abstraction>>
    }
    class AnnualSubscription {
        <<Refined Abstraction>>
    }
    class PaymentProcessor {
        <<Implementor>>
        +charge(request) PaymentResult
    }
    class CardPaymentProcessor {
        <<Concrete Implementor>>
        -String endpoint
        -int consecutiveTransportFailures
    }
    class BankTransferProcessor {
        <<Concrete Implementor>>
        -boolean connectionReady
    }
    Subscription <|-- MonthlySubscription
    Subscription <|-- AnnualSubscription
    PaymentProcessor <|.. CardPaymentProcessor
    PaymentProcessor <|.. BankTransferProcessor
    Subscription --> PaymentProcessor : delegates payment
```

`Subscription` holds the state of one specific subscription. `MonthlySubscription` and `AnnualSubscription` refine the abstraction by billing cycle and fee amount. `PaymentProcessor` is the execution contract; concrete implementors hold the configuration and operational state specific to each backend.

If a backend is shared across many subscriptions, technical state such as a connection pool or circuit breaker can be intentionally shared. Conversely, `subscriptionId`, subscription status, and amount due should not live inside a shared processor. They belong to each individual subscription and must be managed according to its business lifecycle.

## 3. Rules for Placing State in the Right Location

Use the following principles to decide whether a data field belongs to the abstraction or the implementor:

- **Tied to business identity and lifecycle:** place it in the abstraction or the domain object the abstraction represents. Examples: subscription ID, plan, renewal date, cancellation status.
- **Tied to how a service is called or technical resources:** place it in the implementor or the infrastructure component the implementor uses. Examples: endpoint, HTTP client, connection pool, session token, transport failure counter.
- **Exists only for a single execution:** pass it via parameters or an immutable request object. Examples: subscription ID, amount for the current period, and the idempotency key for the renewal attempt.
- **Result of a single execution:** return it via a result object. The abstraction interprets the result according to its business rules.

Do not put all data appearing during payment processing into the backend merely because the backend sees it. A `PaymentRequest` may contain `subscriptionId` and the amount so the backend can send the request to the provider; that does not turn them into state owned by the backend. They are input data for one operation. The backend only needs to use them during the call and should not retain them as the current state of a subscription.

Similarly, a `TEMPORARY_FAILURE` result does not imply that the business status must transition to `PAST_DUE`. A network error or an open circuit breaker only indicates that the payment outcome could not be determined during this call. Business policy may leave the subscription status unchanged and schedule a retry. Only when the provider confirms the transaction was declined does the abstraction decide whether to transition the subscription to `PAST_DUE` or apply another rule.

## 4. Java Example: Backend Keeps Technical State, Subscription Keeps Business State

The following example places the types in a single `BridgeStateDemo.java` file so it is easy to read and compiles as a standalone program. The provider call is simulated with sample results; in a real application, that is where the SDK or HTTP client is invoked.

```java
import java.util.Objects;
import java.util.concurrent.atomic.AtomicInteger;

enum SubscriptionStatus {
    ACTIVE,
    PAST_DUE,
    CANCELLED
}

enum PaymentOutcome {
    APPROVED,
    DECLINED,
    TEMPORARY_FAILURE
}

final class PaymentRequest {
    private final String subscriptionId;
    private final long amountInMinorUnits;
    private final String idempotencyKey;

    PaymentRequest(String subscriptionId, long amountInMinorUnits,
                   String idempotencyKey) {
        this.subscriptionId = Objects.requireNonNull(subscriptionId);
        this.amountInMinorUnits = amountInMinorUnits;
        this.idempotencyKey = Objects.requireNonNull(idempotencyKey);
    }

    String getSubscriptionId() {
        return subscriptionId;
    }

    long getAmountInMinorUnits() {
        return amountInMinorUnits;
    }

    String getIdempotencyKey() {
        return idempotencyKey;
    }
}

final class PaymentResult {
    private final PaymentOutcome outcome;
    private final String providerReference;

    private PaymentResult(PaymentOutcome outcome, String providerReference) {
        this.outcome = Objects.requireNonNull(outcome);
        this.providerReference = providerReference;
    }

    static PaymentResult approved(String reference) {
        return new PaymentResult(PaymentOutcome.APPROVED, reference);
    }

    static PaymentResult declined(String reference) {
        return new PaymentResult(PaymentOutcome.DECLINED, reference);
    }

    static PaymentResult temporaryFailure() {
        return new PaymentResult(PaymentOutcome.TEMPORARY_FAILURE, null);
    }

    PaymentOutcome getOutcome() {
        return outcome;
    }

    String getProviderReference() {
        return providerReference;
    }
}

// Implementor: defines only the payment processing operation.
interface PaymentProcessor {
    PaymentResult charge(PaymentRequest request);
}

// Concrete Implementor: holds configuration and operational state of the card backend.
final class CardPaymentProcessor implements PaymentProcessor {
    private final String endpoint;
    private final AtomicInteger consecutiveTransportFailures = new AtomicInteger();

    CardPaymentProcessor(String endpoint) {
        this.endpoint = Objects.requireNonNull(endpoint);
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        if (consecutiveTransportFailures.get() >= 3) {
            // Circuit breaker is open: do not send request to the provider yet.
            return PaymentResult.temporaryFailure();
        }

        try {
            PaymentResult result = callCardProvider(request);
            if (result.getOutcome() == PaymentOutcome.TEMPORARY_FAILURE) {
                consecutiveTransportFailures.incrementAndGet();
            } else {
                consecutiveTransportFailures.set(0);
            }
            return result;
        } catch (RuntimeException exception) {
            consecutiveTransportFailures.incrementAndGet();
            return PaymentResult.temporaryFailure();
        }
    }

    private PaymentResult callCardProvider(PaymentRequest request) {
        // In a real system, use endpoint to configure the SDK/HTTP client.
        // Sample result only illustrates the flow after the provider responds.
        Objects.requireNonNull(endpoint);
        return PaymentResult.approved("card-" + request.getIdempotencyKey());
    }
}

// Concrete Implementor two: connection state belongs to the bank transfer backend.
final class BankTransferProcessor implements PaymentProcessor {
    private final String endpoint;
    private volatile boolean connectionReady = true;

    BankTransferProcessor(String endpoint) {
        this.endpoint = Objects.requireNonNull(endpoint);
    }

    void updateConnectionHealth(boolean ready) {
        connectionReady = ready;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        if (!connectionReady) {
            return PaymentResult.temporaryFailure();
        }

        // In a real system, endpoint is used to call the bank API.
        Objects.requireNonNull(endpoint);
        return PaymentResult.approved("bank-" + request.getIdempotencyKey());
    }
}

// Abstraction: state of one subscription and renewal business rules.
abstract class Subscription {
    private final String subscriptionId;
    private final long renewalAmount;
    private final PaymentProcessor processor;

    private SubscriptionStatus status = SubscriptionStatus.ACTIVE;
    private String lastPaymentReference;

    protected Subscription(String subscriptionId, long renewalAmount,
                           PaymentProcessor processor) {
        this.subscriptionId = Objects.requireNonNull(subscriptionId);
        if (renewalAmount <= 0) {
            throw new IllegalArgumentException("renewalAmount must be positive");
        }
        this.renewalAmount = renewalAmount;
        this.processor = Objects.requireNonNull(processor);
    }

    public final PaymentOutcome renew(String billingPeriod) {
        if (status == SubscriptionStatus.CANCELLED) {
            throw new IllegalStateException("A cancelled subscription cannot renew");
        }

        String idempotencyKey = subscriptionId + ":" + billingPeriod;
        PaymentRequest request = new PaymentRequest(
                subscriptionId, renewalAmount, idempotencyKey);
        PaymentResult result = processor.charge(request);

        switch (result.getOutcome()) {
            case APPROVED:
                status = SubscriptionStatus.ACTIVE;
                lastPaymentReference = result.getProviderReference();
                break;
            case DECLINED:
                status = SubscriptionStatus.PAST_DUE;
                break;
            case TEMPORARY_FAILURE:
                // No business conclusion yet; keep status unchanged for later retry.
                break;
            default:
                throw new IllegalStateException("Unsupported payment outcome");
        }

        return result.getOutcome();
    }

    public final void cancel() {
        status = SubscriptionStatus.CANCELLED;
    }

    public final SubscriptionStatus getStatus() {
        return status;
    }

    public final String getLastPaymentReference() {
        return lastPaymentReference;
    }
}

// Refined Abstraction: specifies the amount for a monthly cycle.
final class MonthlySubscription extends Subscription {
    MonthlySubscription(String id, PaymentProcessor processor) {
        super(id, 120_000L, processor);
    }
}

// Refined Abstraction: specifies the amount for an annual cycle.
final class AnnualSubscription extends Subscription {
    AnnualSubscription(String id, PaymentProcessor processor) {
        super(id, 1_200_000L, processor);
    }
}

public class BridgeStateDemo {
    public static void main(String[] args) {
        PaymentProcessor cardProcessor =
                new CardPaymentProcessor("https://card-provider.example");
        PaymentProcessor bankProcessor =
                new BankTransferProcessor("https://bank-provider.example");

        Subscription monthly = new MonthlySubscription("sub-101", cardProcessor);
        Subscription annual = new AnnualSubscription("sub-202", bankProcessor);

        monthly.renew("2026-12");
        annual.renew("2026");

        System.out.println(monthly.getStatus());
        System.out.println(monthly.getLastPaymentReference());
        System.out.println(annual.getStatus());
    }
}
```

In the example, `Subscription` holds `status` and `lastPaymentReference` because they describe the business condition of the subscription. `CardPaymentProcessor` holds the endpoint and consecutive transport failures; `BankTransferProcessor` holds connection readiness. Both backends can be replaced or extended without altering the `renew()` rules.

The circuit breaker portion in the example only illustrates where the counter is owned and how the backend temporarily rejects calls once a threshold is exceeded. A production circuit breaker also needs an open-duration policy, half-open state, recovery probes, and a reset mechanism. Similarly, the `catch` block should catch specific transport exceptions from the SDK/HTTP client; do not turn every `RuntimeException` into a network error, because doing so can mask programming bugs.

`PaymentRequest` carries the data needed for one call. It is not where the backend stores subscription state. `PaymentResult` carries the returned outcome. The Abstraction reads the outcome and applies domain rules: if approved, record the reference and keep the subscription active; if declined, transition to past due; if temporary failure, keep the business state unchanged so a retry workflow can handle it later.

## 5. What Happens If State Is Placed on the Wrong Side?

A common mistake is storing subscription state inside the implementor:

```java
final class CardPaymentProcessor implements PaymentProcessor {
    private String currentSubscriptionId;
    private SubscriptionStatus currentStatus;
    // ...
}
```

If one `CardPaymentProcessor` is shared across multiple subscriptions, the next call can overwrite `currentSubscriptionId` or `currentStatus` from the previous call. Business state becomes dependent on call order and can cause bugs under concurrency. Even if each backend currently serves only one subscription, this placement tightly couples the backend to a specific business domain and reduces reusability.

The opposite mistake is letting the abstraction hold operational details:

```java
abstract class Subscription {
    private int consecutiveSocketTimeouts;
    private boolean providerCircuitOpen;
    // ...
}
```

Then the abstraction must understand timeouts, sockets, and circuit breakers even though these concepts relate only to how a particular backend operates. If the backend is swapped, those technical fields and branches can become dead or misleading code.

Data placement can be summarized as follows:

| Data | Appropriate owner | Reason |
|---|---|---|
| `subscriptionId`, service plan, cancellation status | Abstraction / domain object | Describes one specific subscription |
| Amount and renewal period | Abstraction / domain object | Follows business pricing and cycle rules |
| Endpoint, HTTP client, connection pool | Implementor or infrastructure component | Depends on provider and integration mechanism |
| Circuit breaker, consecutive transport failures | Implementor or infrastructure library | Controls backend health and stability |
| Idempotency key for a billing period | Per-call request | Transactional data to pass, not shared backend state |
| Confirmed transaction ID required by business records | Abstraction / domain object or business data store | Audit trail of a recorded business outcome |

## 6. A Stateful Backend Does Not Mean Business State

An implementor is not required to be stateless. A backend may need to maintain connection pools, caches, failure counters, session tokens, or circuit breaker state. This is valid state because it helps implement the `PaymentProcessor` contract efficiently and safely.

What to avoid is letting the backend become the owner of state belonging to individual abstraction objects. If one backend serves many subscriptions, data specific to each renewal should be passed in `PaymentRequest` or stored in an appropriate data store. Shared operational state must be protected under concurrent access; for example, counters use `AtomicInteger`, while connection flags may need `volatile` or proper synchronization. Those concurrency mechanisms only protect backend state; they do not replace business transactions or subscription-level locks.

A backend may return an indeterminate technical outcome such as a timeout. Do not infer from a timeout that payment was declined: the provider may have received the request while the response was lost. The system needs stable idempotency keys and a query/reconciliation workflow to confirm the transaction before retrying, avoiding double charges. The abstraction should only update business state when there is a sufficiently certain result according to the contract and domain rules.

## 7. How to Verify State Boundaries When Designing Bridge

Before finalizing the design, try answering these questions:

1. If the concrete implementor is replaced, which data fields must stay because they describe the business object?
2. If one implementor is shared across multiple abstractions, could any field be overwritten or leak data between objects?
3. Which data only needs to exist for a single call and should be passed in a request object?
4. Is the result returned by the backend a technical status, a business outcome, or merely a transient signal? How should the abstraction interpret it?
5. Are any timeout, disconnection, or circuit breaker branches misplaced inside the abstraction?
6. Are any business rules placed inside the implementor, which would therefore have to be duplicated for each backend?

A useful test is replacing `CardPaymentProcessor` with `BankTransferProcessor` inside the same `Subscription`. Business code must still know which subscription is active, past due, or cancelled; the backend only changes how requests are sent and how it manages its own technical health. If swapping the implementor forces migrating or reconstructing business state, the responsibility boundary needs to be revisited.

Bridge allows the abstraction and implementation to evolve independently when each side holds the state belonging to its own responsibility. The abstraction owns business state and rules; the implementor owns operational state required for execution. Requests and results pass information across that boundary without turning a shared backend into the storage location for every business object's state.
