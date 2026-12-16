# Verifying Exceptions, States, and Side Effects When Standardizing Interfaces

## Learning Objectives

After this lesson, you can:

- Recognize **Inconsistent Interfaces** when components providing similar functionality have unpredictable names, parameters, return values, error rules, or side effects.
- Distinguish **syntactic differences** from **semantic differences**: two APIs both returning `true` or `SUCCESS` do not necessarily promise the same outcome.
- Verify the three dimensions most prone to regressions during standardization: **exceptions and errors**, **states and lifecycle**, and **side effects and timing**.
- Build meaningful shared contracts using **Adapter/Anti-Corruption Layer** where appropriate without hiding `PENDING` states or unknown outcomes.
- Write **characterization tests, contract tests, state-transition tests, and interaction tests** for invalid data, timeouts, retries, idempotency, and callbacks.
- Choose among **Rename Method, Change Function Declaration, Introduce Parameter Object, Extract Interface, Adapter, Move Method, or keeping separate interfaces** based on evidence; avoid standardizing merely so all APIs "look alike".
- Know when to stop: callers easily understand contracts, states are modeled honestly, errors are classified accurately, and side effects have not shifted silently.

## 1. What Is Inconsistent Interfaces?

A system may satisfy the same business need through multiple APIs, each using a different convention:

```java
boolean submitShipment(ShipmentOrder order);     // What does true mean?
String createTracking(ShipmentOrder order);      // Is it guaranteed shipped?
String enqueueShipment(ShipmentOrder order);     // Returns tracking or job ID?
void scheduleDispatch(ShipmentOrder order);      // How are errors reported?
```

Even from signatures alone, callers have to guess:

- Does `submitShipment` return `true` when the request is **accepted**, when a **waybill is created**, or when **goods are delivered**?
- Does `createTracking` return an immediately usable code or merely a lookup ID for an asynchronous task?
- Does `enqueueShipment` have the side effect of creating a shipping order immediately or only pushing to an internal queue?
- Does `scheduleDispatch` throw exceptions, log, ignore errors, or report results via callback?

**Inconsistent Interfaces** is a code smell when these differences force callers to write implementation-specific logic in multiple places, making swapping implementations and verifying behavior difficult.

However, **not every differing interface needs the same signature**. When two operations genuinely differ in meaning or lifecycle, forcing them into one shared API can be more dangerous than keeping them separate.

> **Core principle:** standardization must be grounded in **observable contracts**, not merely method names, parameter counts, or return types.

In the Code Smell module, the goal is identifying risks to responsibility and maintainability, using context, tests, history, and metrics to verify before refactoring.

## 2. Three Dimensions Especially Prone to Changing During Standardization

### 2.1. Exceptions and Errors

An API might:

- Throw `IllegalArgumentException` on invalid input.
- Throw a dedicated exception when the provider definitively rejects.
- Return a `REJECTED` result instead of throwing.
- Throw a timeout even though the request **may have been processed**.
- Return an error code in the body with HTTP 200.
- Retry certain errors internally before returning.

Converting all of these to `false` or `null` erases distinctions among **definite rejection**, **temporary unavailability**, and **unknown execution status**.

### 2.2. States and Lifecycle

States can carry distinct semantics:

- `VALIDATED`: input has passed validation.
- `ACCEPTED` or `QUEUED`: request was received for later processing.
- `CONFIRMED` or `LABEL_READY`: a shipping label has been created.
- `REJECTED`: the provider declined the request.
- `UNKNOWN_OUTCOME`: outcome could not be determined due to communication failure.

**`ACCEPTED` is not `CONFIRMED`.** And having a tracking number **does not mean goods have been delivered**.

If a shared interface only exposes `boolean success`, callers may trigger the next workflow step prematurely.

### 2.3. Side Effects and Timing

A single call might:

- Create a shipment label at the provider.
- Reserve capacity or deduct quota.
- Enqueue a job for async processing.
- Emit events, write audit logs, or send emails.
- Incur charges at different points in time.
- Be retried or receive duplicate callbacks.

When standardizing, never inadvertently change **call count**, **ordering**, **timing**, **retry mechanisms**, or **authorization to trigger side effects**.

## 3. Contract Verification Table Before Changing Signatures

| Contract Dimension | Question to Answer | Example Standardization Risk |
| --- | --- | --- |
| Naming and inputs | Same units, format, and required fields? | One API uses grams, another uses kg; missing conversion |
| Return values | Which event does the returned ID represent? | Job ID mistaken for tracking ID |
| States | Synchronous completion or merely queued? | `PENDING` merged into `SUCCESS` |
| Invalid data | When and how are errors reported? | Turning parse errors into third-party failures |
| Definite rejection | Can it be retried? | Retrying a permanently rejected request |
| Timeout | Might a shipment already exist? | Retrying blindly and creating two shipments |
| Side effects | What is created/committed/cancelled, and when? | Sending notifications when merely queued |
| Idempotency | Does the provider actually support the key? | Assuming passing a key automatically prevents duplicates |
| Callbacks | Can they arrive late, duplicated, or out of order? | `CONFIRMED` overwritten back to `PENDING` |
| API errors | Which Java types, HTTP statuses, and error codes? | Keeping signature while altering errors consumers rely on |
| Transactions | Where is the commit point? | DB commit succeeds while external API call fails |
| Versioning | Must old and new APIs coexist? | Deleting calls used by external consumers |
| Observability | Do logs/metrics/audits remain accurate? | Losing visibility into unknown outcomes |

**There is no rule that every interface must emit the same exceptions or states.** Standardize only those aspects that truly belong to **one shared contract**.

## 4. Running Example: Two Carriers with Different Completion Timing

Suppose the platform integrates two **fictional** carriers:

**Carrier A — synchronous:** the call creates a shipping label and, on success, returns an **active tracking ID**. If it fails after sending the request and before receiving the response, the outcome may be **unknown**.

**Carrier B — asynchronous:** the call only **enqueues the request** and returns a **submission ID**. The tracking number appears later in a callback or status query.

Lesson assumptions:

- A dispatch command has `orderId`, `destinationCode`, and `idempotencyKey`.
- All of these values are non-blank strings.
- Carrier A can return a tracking ID, reject definitively, or time out with an unknown outcome.
- Carrier B can return `ACCEPTED` with a submission ID or `DECLINED` with a reason; any other state must be handled explicitly.
- Both can produce side effects in the carrier's system.
- No result automatically proves **goods were delivered**, **freight was billed**, or **inventory was deducted**.

**Special assumption on retries:** in this lesson, passing `idempotencyKey` is part of the application contract, yet **does not by itself prove the provider implements deduplication properly**. Safe retry capability must be verified via each provider's documentation and integration tests.

This is a hypothetical scenario for learning standardization, not documentation for any real shipping service.

## 5. Before Refactoring: Fragmented Interfaces and Meanings

Two fictional SDKs:

```java
interface CarrierAClient {
    // Success: returns the created tracking ID.
    String createLabel(
        String orderId,
        String destinationCode,
        String requestKey
    );
}

record CarrierBResponse(
    String state,
    String reference,
    String reasonCode
) {}

interface CarrierBClient {
    // ACCEPTED: reference is submission ID, no tracking yet.
    // DECLINED: reasonCode is the rejection code.
    CarrierBResponse enqueue(
        String orderId,
        String destinationCode,
        String requestKey
    );
}
```

A service lacking a shared boundary might write:

```java
boolean submitToCarrierA(CarrierAClient carrier, ShipmentCommand cmd) {
    String tracking = carrier.createLabel(
        cmd.orderId(), cmd.destinationCode(), cmd.idempotencyKey()
    );
    return tracking != null;
}

boolean submitToCarrierB(CarrierBClient carrier, ShipmentCommand cmd) {
    CarrierBResponse ack = carrier.enqueue(
        cmd.orderId(), cmd.destinationCode(), cmd.idempotencyKey()
    );
    return "ACCEPTED".equals(ack.state());
}
```

This code has a **semantic** problem, not just method naming:

- Carrier A returns `true` when a tracking ID already exists.
- Carrier B returns `true` when the request was **merely received**.
- Callers receive the same `boolean` yet cannot tell whether to issue a warehouse release immediately or wait for a callback.

If a caller writes:

```java
if (submitShipment(order)) {
    warehouse.releaseParcel(order.id());
}
```

then for Carrier B it may **release goods too early**. This is especially dangerous when `releaseParcel` has side effects that are hard to undo.

### 5.1. Using the Same Name `submit` Is Still Not Enough

You could rename both functions to `submit(...)` returning `boolean`. Yet if `true` still has two different meanings, the interface only **looks uniform** while its contract remains inconsistent.

### 5.2. A Default Branch Can Hide Unexpected States

For example:

```java
return "ACCEPTED".equals(ack.state())
    ? SubmissionState.CONFIRMED
    : SubmissionState.REJECTED;
```

Here `ACCEPTED` is misclassified as `CONFIRMED`, and any new state like `PROCESSING` or `RATE_LIMITED` gets lumped into `REJECTED`. A mapping bug like this can make the system ignore callbacks or retry incorrectly.

### 5.3. Catching Every Exception Is Also Unsafe

```java
try {
    carrier.createLabel(orderId, destination, requestKey);
    return true;
} catch (Exception ex) {
    return false;
}
```

If the exception is a **timeout after the carrier received the request**, `false` does not mean "no label created." Resending with a new key can create **two shipments for one order**.

You need an honest model of **known vs. unknown outcomes**, instead of squeezing every failure into one bit.

## 6. Design the Shared Contract from Semantics, Not SDKs

A shared contract could be:

```java
interface ShipmentGateway {
    SubmissionResult submit(ShipmentCommand command);
}
```

However, `SubmissionResult` must express at least three business outcomes:

1. **Confirmed:** the provider confirmed a tracking ID exists.
2. **Pending:** the provider accepted the request and is awaiting the final outcome.
3. **Rejected:** the provider definitively declined according to a reliable response.

Furthermore, cases where **outcome is unknown due to timeout** or **the provider returns an out-of-contract state** must follow a distinct path; never treat them as `Rejected`.

### 6.1. Typed Input with Basic Invariants

Java 17 example:

```java
import java.util.Objects;

record ShipmentCommand(
    String orderId,
    String destinationCode,
    String idempotencyKey
) {
    ShipmentCommand {
        orderId = requireText(orderId, "orderId");
        destinationCode = requireText(
            destinationCode, "destinationCode"
        );
        idempotencyKey = requireText(
            idempotencyKey, "idempotencyKey"
        );
    }

    static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                field + " must not be blank"
            );
        }
        return value;
    }
}
```

`ShipmentCommand` guards conditions true **for all carriers in this example**. If destination codes require vendor-specific rules, adapters can translate individually; do not cram every vendor's format into one domain command.

### 6.2. Result as a Named Variant Set

```java
sealed interface SubmissionResult
    permits Confirmed, Pending, Rejected {}

record Confirmed(String trackingId)
    implements SubmissionResult {
    Confirmed {
        trackingId = ShipmentCommand.requireText(
            trackingId, "trackingId"
        );
    }
}

record Pending(String submissionId)
    implements SubmissionResult {
    Pending {
        submissionId = ShipmentCommand.requireText(
            submissionId, "submissionId"
        );
    }
}

record Rejected(String reasonCode)
    implements SubmissionResult {
    Rejected {
        reasonCode = ShipmentCommand.requireText(
            reasonCode, "reasonCode"
        );
    }
}
```

**Why use variants instead of a single record with multiple nullable fields?**

A record like `(boolean success, String trackingId, String jobId, String error)` permits nonsensical combinations: success with error; pending with tracking ID; rejected without reason. Variants clarify that data **is valid only in its matching state**.

In Java 17, `sealed interface` and `record` express a finite variant set concisely. You are not required to use these constructs if your codebase targets an older Java version; the same contract can be expressed with regular classes.

### 6.3. An Unknown Outcome Is Not a Rejection

In this lesson, `OutcomeUnknownException` denotes a communication failure leaving it **uncertain whether the request was applied**.

```java
final class OutcomeUnknownException extends RuntimeException {
    OutcomeUnknownException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class DependencyUnavailableException
    extends RuntimeException {
    DependencyUnavailableException(String message, Throwable cause) {
        super(message, cause);
    }
}

final class UnexpectedProviderStateException
    extends RuntimeException {
    UnexpectedProviderStateException(String message) {
        super(message);
    }
}
```

This is an **illustrative design choice**: exceptions represent failures at technical boundaries or unclassifiable states. A real system might model `UNKNOWN_OUTCOME` as a result variant, yet either way must **never equate it with `REJECTED`**.

Never automatically retry `OutcomeUnknownException` without a provider-verified status lookup and idempotency mechanism.

## 7. Carrier A Adapter: Synchronous Returning Tracking ID

For illustration, define clearly classified fictional SDK exceptions:

```java
final class CarrierARejectedException
    extends RuntimeException {
    private final String reasonCode;

    CarrierARejectedException(String reasonCode) {
        super(reasonCode);
        this.reasonCode = reasonCode;
    }

    String reasonCode() {
        return reasonCode;
    }
}

final class CarrierATimeoutException extends RuntimeException {
    CarrierATimeoutException() {
        super("Carrier A timeout");
    }
}

final class CarrierARateLimitedException extends RuntimeException {
    CarrierARateLimitedException() {
        super("Carrier A rate limited");
    }
}
```

Business assumptions of the example: `CarrierARejectedException` is a **definite rejection**; `CarrierARateLimitedException` is guaranteed by the vendor to mean the request **was not accepted for execution**; `CarrierATimeoutException` carries **no such guarantee**.

If real documentation does not state such guarantees, the adapter must never assume "retryable" or "no side effect" solely from an exception's name.

```java
import java.util.Objects;

final class CarrierAAdapter implements ShipmentGateway {
    private final CarrierAClient client;

    CarrierAAdapter(CarrierAClient client) {
        this.client = Objects.requireNonNull(client, "client");
    }

    @Override
    public SubmissionResult submit(ShipmentCommand cmd) {
        Objects.requireNonNull(cmd, "cmd");

        try {
            String trackingId = client.createLabel(
                cmd.orderId(),
                cmd.destinationCode(),
                cmd.idempotencyKey()
            );
            return new Confirmed(trackingId);
        } catch (CarrierARejectedException ex) {
            return new Rejected(ex.reasonCode());
        } catch (CarrierATimeoutException ex) {
            throw new OutcomeUnknownException(
                "Carrier A result not confirmed", ex
            );
        } catch (CarrierARateLimitedException ex) {
            throw new DependencyUnavailableException(
                "Carrier A rejected request before acceptance",
                ex
            );
        }
    }
}
```

Reading according to the contract:

- Returns a valid tracking ID → `Confirmed`.
- Rejected with a reason code → `Rejected`.
- Timeout → `OutcomeUnknownException`; **do not conclude no label was created**.
- Rate limit confirmed before acceptance by vendor → report dependency unavailable so orchestration decides retries by policy.
- Null/blank tracking ID is rejected by `Confirmed` with `IllegalArgumentException`, preventing a "success without tracking ID".

**Never catch all `RuntimeException` and convert them into `Rejected`.** Doing so masks programming bugs, invariant failures, and unfamiliar new SDK behavior.

## 8. Carrier B Adapter: Asynchronous Acceptance

Carrier B returns an acknowledgement with a state code:

```java
final class CarrierBTimeoutException extends RuntimeException {
    CarrierBTimeoutException() {
        super("Carrier B timeout");
    }
}
```

`CarrierBResponse` and `CarrierBClient` were defined in Section 5. New adapter:

```java
import java.util.Objects;

final class CarrierBAdapter implements ShipmentGateway {
    private final CarrierBClient client;

    CarrierBAdapter(CarrierBClient client) {
        this.client = Objects.requireNonNull(client, "client");
    }

    @Override
    public SubmissionResult submit(ShipmentCommand cmd) {
        Objects.requireNonNull(cmd, "cmd");

        final CarrierBResponse response;
        try {
            response = client.enqueue(
                cmd.orderId(),
                cmd.destinationCode(),
                cmd.idempotencyKey()
            );
        } catch (CarrierBTimeoutException ex) {
            throw new OutcomeUnknownException(
                "Carrier B submission result unknown", ex
            );
        }

        if (response == null || response.state() == null) {
            throw new UnexpectedProviderStateException(
                "Carrier B omitted acknowledgement state"
            );
        }

        return switch (response.state()) {
            case "ACCEPTED" ->
                new Pending(response.reference());

            case "DECLINED" ->
                new Rejected(response.reasonCode());

            default ->
                throw new UnexpectedProviderStateException(
                    "Unsupported Carrier B state: "
                        + response.state()
                );
        };
    }
}
```

Here:

- `ACCEPTED` → `Pending`, not `Confirmed`.
- `DECLINED` → `Rejected` **under the hypothetical contract that `DECLINED` is final and created no shipment**.
- Unknown state → dedicated error, never falling back to a "normal" state.
- `response.reference()` must be a valid submission ID in the `ACCEPTED` branch; `reasonCode()` must have a value in the `DECLINED` branch.
- On timeout, the request may still have been queued; never assert `Rejected`.

**One detail to clarify during real integration:** `ACCEPTED` may represent protocol acceptance rather than business acceptance, and may expire. Read vendor documentation and callback schemas carefully before locking mappings.

### 8.1. Why Not Dump Every Vendor State Into One Enum?

In the application domain, what matters is **whether a usable shipping label exists yet**. Carrier B might add `QUEUED`, `PROCESSING`, `ASSIGNED`; Carrier A might use `CREATED` or `READY`.

The domain does not need to know every SDK's states. Adapters translate to **just-enough domain concepts**, preserving raw states needed for diagnostics in safe logging/metadata.

Conversely, never **erase business-meaningful distinctions**. If `PROCESSING` and `QUEUED` need different timeout handling, the shared model may need an extra state or metadata.

## 9. Before and After Diagram: Are Differences Preserved?

```mermaid
flowchart TD
    subgraph Before["Before: two separate integration paths"]
        A["Checkout / Fulfillment"] --> B["Carrier A API: tracking ID"]
        A --> C["Carrier B API: ACK"]
        B --> D["boolean success?"]
        C --> D
    end
    subgraph After["After: shared domain contract"]
        E["Application"] --> F["ShipmentGateway.submit(command)"]
        F --> G["CarrierAAdapter"]
        F --> H["CarrierBAdapter"]
        G --> I["Confirmed(tracking)"]
        H --> J["Pending(submissionId)"]
        G --> K["Rejected(reason) / Unknown outcome"]
        H --> K
    end
```

The goal is not returning an identical value in all cases; the goal is **callers can interpret results without knowing which SDK was invoked** while still distinguishing states with different meanings.

## 10. Application State: `PENDING` Must Not Unlock the Next Step

One way to manage shipment command state:

| Result | Application Shipment State | Usable Tracking ID? | Allowed to Trigger Warehouse Pick? |
| --- | --- | --- | --- |
| Not yet submitted | `NEW` | No | No |
| `Pending(submissionId)` | `SUBMISSION_PENDING` | Not yet | No |
| `Confirmed(trackingId)` | `LABEL_READY` | Yes | Potentially, after other checks |
| `Rejected(reasonCode)` | `SUBMISSION_REJECTED` | No | No |
| Timeout with unknown outcome | `OUTCOME_UNRESOLVED` | Unknown | No, needs reconciliation |
| Valid confirmation callback | `LABEL_READY` | Yes | Potentially, after other checks |

**`LABEL_READY` does not mean `SHIPPED` or `DELIVERED`.** Subsequent statuses belong to a later shipping lifecycle and should not be conflated during standardization.

### 10.1. A Simple State Projection

```java
enum ShipmentState {
    NEW,
    SUBMISSION_PENDING,
    LABEL_READY,
    SUBMISSION_REJECTED,
    OUTCOME_UNRESOLVED
}

final class SubmissionStateMapper {
    ShipmentState afterSubmission(SubmissionResult result) {
        if (result instanceof Confirmed) {
            return ShipmentState.LABEL_READY;
        }
        if (result instanceof Pending) {
            return ShipmentState.SUBMISSION_PENDING;
        }
        if (result instanceof Rejected) {
            return ShipmentState.SUBMISSION_REJECTED;
        }
        throw new IllegalStateException(
            "Unknown submission result"
        );
    }

    boolean mayConsiderWarehouseRelease(ShipmentState state) {
        return state == ShipmentState.LABEL_READY;
    }
}
```

This is an **illustrative mapping**, not a full state machine, transactional workflow, or real authorization check. When a submission throws `OutcomeUnknownException`, the application service must persist `OUTCOME_UNRESOLVED` **using the system's consistent persistence mechanism**, rather than letting the exception escape and losing track of the request.

### 10.2. State Transitions Must Respect Ordering

A Carrier B flow:

```text
NEW
  -> Send request with idempotencyKey
  -> ACCEPTED: SUBMISSION_PENDING
  -> Valid callback + tracking ID: LABEL_READY
  -> Downstream warehouse step, per business rules
```

Late or duplicate events that must be handled:

- A callback may arrive **before the app finishes saving the ACK**.
- A callback may be delivered **twice**.
- Status polling may return older data than a callback.
- A failure callback may arrive after another event; ordering/versioning rules are needed.
- An unauthenticated callback or one unlinked to a request may be invalid data and must not mutate state.

**Never let state regress merely because a delayed update arrived.** Design transition guards, versioning, or an authoritative source of truth suited to the real system.

## 11. Shared Contract Tests for Both Adapters

Contract tests do not mean **every provider must return the same outcome in every scenario**. They protect **shared promises** such as:

- Valid commands are forwarded with the right identity and idempotency key.
- Invalid inputs are rejected before calling the provider.
- Adapters return only meaningful result variants.
- Never promote `Pending` to `Confirmed`.
- Never turn timeouts into definite rejections.
- Never silently retry requests with unknown outcomes.
- Unknown states never silently fall through to defaults.

Single-vendor cases still require **adapter-specific tests**.

### 11.1. Carrier A Tests with JUnit 5

Types from Sections 5–8 live in the same package so tests can access them.

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

class CarrierAAdapterTest {
    private final ShipmentCommand command =
        new ShipmentCommand(
            "ORD-101", "VN-SG", "REQ-101"
        );

    @Test
    void successfulCreateReturnsConfirmedTracking() {
        CarrierAClient client =
            (order, destination, key) -> "TRACK-A-101";

        ShipmentGateway gateway = new CarrierAAdapter(client);

        assertEquals(
            new Confirmed("TRACK-A-101"),
            gateway.submit(command)
        );
    }

    @Test
    void forwardsTheSameIdempotencyKey() {
        AtomicReference<String> capturedKey =
            new AtomicReference<>();

        CarrierAClient client = (order, destination, key) -> {
            capturedKey.set(key);
            return "TRACK-A-102";
        };

        new CarrierAAdapter(client).submit(command);

        assertEquals("REQ-101", capturedKey.get());
    }

    @Test
    void definiteRejectionHasItsOwnResult() {
        CarrierAClient client = (order, destination, key) -> {
            throw new CarrierARejectedException(
                "INVALID_ADDRESS"
            );
        };

        assertEquals(
            new Rejected("INVALID_ADDRESS"),
            new CarrierAAdapter(client).submit(command)
        );
    }

    @Test
    void timeoutIsUnknownAndNotSilentlyRetried() {
        AtomicInteger callCount = new AtomicInteger();

        CarrierAClient client = (order, destination, key) -> {
            callCount.incrementAndGet();
            throw new CarrierATimeoutException();
        };

        ShipmentGateway gateway = new CarrierAAdapter(client);

        assertThrows(
            OutcomeUnknownException.class,
            () -> gateway.submit(command)
        );
        assertEquals(1, callCount.get());
    }

    @Test
    void rejectsInvalidCommandBeforeCallingProvider() {
        AtomicInteger callCount = new AtomicInteger();

        CarrierAClient client = (order, destination, key) -> {
            callCount.incrementAndGet();
            return "TRACK";
        };

        assertThrows(
            IllegalArgumentException.class,
            () -> new ShipmentCommand(
                "ORD-101", "", "REQ-101"
            )
        );

        assertEquals(0, callCount.get());
    }
}
```

**Note on the final test:** because `ShipmentCommand`'s constructor validates inputs, invalid data cannot construct a command. The test proves bad inputs are blocked prior to vendor invocation on that path; it does not prove no other caller passes malformed data via reflection or external integrations.

### 11.2. Carrier B Tests Preserving Async State

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CarrierBAdapterTest {
    private final ShipmentCommand command =
        new ShipmentCommand(
            "ORD-202", "VN-HN", "REQ-202"
        );

    @Test
    void acceptedMeansPendingNotConfirmed() {
        CarrierBClient client =
            (order, destination, key) ->
                new CarrierBResponse(
                    "ACCEPTED", "JOB-B-202", null
                );

        SubmissionResult actual =
            new CarrierBAdapter(client).submit(command);

        assertEquals(new Pending("JOB-B-202"), actual);
        assertFalse(actual instanceof Confirmed);
    }

    @Test
    void declinedMapsToDefiniteRejection() {
        CarrierBClient client =
            (order, destination, key) ->
                new CarrierBResponse(
                    "DECLINED", null, "ADDRESS_UNAVAILABLE"
                );

        assertEquals(
            new Rejected("ADDRESS_UNAVAILABLE"),
            new CarrierBAdapter(client).submit(command)
        );
    }

    @Test
    void unknownStateDoesNotFallThroughToRejection() {
        CarrierBClient client =
            (order, destination, key) ->
                new CarrierBResponse(
                    "PROCESSING_V2", "JOB-B-202", null
                );

        assertThrows(
            UnexpectedProviderStateException.class,
            () -> new CarrierBAdapter(client).submit(command)
        );
    }

    @Test
    void missingAcknowledgementStateIsNotSuccess() {
        CarrierBClient client =
            (order, destination, key) ->
                new CarrierBResponse(
                    null, "JOB-B-202", null
                );

        assertThrows(
            UnexpectedProviderStateException.class,
            () -> new CarrierBAdapter(client).submit(command)
        );
    }

    @Test
    void timeoutDoesNotMeanTheProviderRejectedTheOrder() {
        CarrierBClient client =
            (order, destination, key) -> {
                throw new CarrierBTimeoutException();
            };

        assertThrows(
            OutcomeUnknownException.class,
            () -> new CarrierBAdapter(client).submit(command)
        );
    }
}
```

### 11.3. Tests Ensuring Result Consumers Do Not Act Prematurely

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SubmissionStateMapperTest {
    private final SubmissionStateMapper mapper =
        new SubmissionStateMapper();

    @Test
    void pendingMustNotReleaseWarehouseFlow() {
        ShipmentState state = mapper.afterSubmission(
            new Pending("JOB-55")
        );

        assertEquals(
            ShipmentState.SUBMISSION_PENDING, state
        );
        assertFalse(
            mapper.mayConsiderWarehouseRelease(state)
        );
    }

    @Test
    void confirmedCanProceedToOtherBusinessChecks() {
        ShipmentState state = mapper.afterSubmission(
            new Confirmed("TRACK-55")
        );

        assertEquals(ShipmentState.LABEL_READY, state);
        assertTrue(
            mapper.mayConsiderWarehouseRelease(state)
        );
    }

    @Test
    void rejectedDoesNotProceedToWarehouseFlow() {
        ShipmentState state = mapper.afterSubmission(
            new Rejected("INVALID_ADDRESS")
        );

        assertEquals(
            ShipmentState.SUBMISSION_REJECTED, state
        );
        assertFalse(
            mapper.mayConsiderWarehouseRelease(state)
        );
    }
}
```

This test protects only the **label-related prerequisite**. A real application must also check payment, inventory, operator permissions, hold status, and transactions before executing warehouse side effects.

## 12. Which Tests Matter Most for Exceptions and Errors?

Do not merely write `assertThrows(Exception.class, ...)`. Verify what the exception or error result **promises**.

| Situation | Outcome Under Illustrative Contract | What Must Never Be Inferred |
| --- | --- | --- |
| Blank `orderId` | `IllegalArgumentException` when creating command | That the provider was invoked |
| Carrier A rejects with definite reason code | `Rejected(reason)` | That immediate retry will succeed |
| Carrier A times out after sending | `OutcomeUnknownException` | That no label was definitely created |
| Carrier A rate limits before acceptance | `DependencyUnavailableException` | That every rate limit has zero side effects |
| Carrier B `ACCEPTED` | `Pending(jobId)` | That a tracking ID exists |
| Carrier B `DECLINED` | `Rejected(reason)` | That it was queued |
| Carrier B new unknown state | `UnexpectedProviderStateException` | That it can be treated as rejection |
| Carrier B timeout | `OutcomeUnknownException` | That it was not queued |
| SDK throws unrecognized programming error | Never auto-mapped to `Rejected` | That all `RuntimeException`s are business errors |

### 12.1. Do Not Swap Exceptions for Return Values Without Checking Callers

An SDK might throw `CarrierARejectedException`; the adapter maps it to `Rejected`. That is an **intentional error-representation change** at the boundary.

If callers previously **caught the exception** to notify users or trigger retries, switching to a return value requires updating callers and tests. Never call it pure refactoring if a public contract changed.

A safe approach for published APIs: keep a **compatibility adapter** for the legacy contract and provide a **v2 API** for multi-state results under a confirmed versioning policy.

### 12.2. Distinguish Retryable Errors from Unknown-Outcome Errors

`DependencyUnavailableException` may signal a retryable error **if guaranteed to have caused no side effects**. Still, safe retry depends on:

- Is the failure transient?
- Does the provider accept the idempotency key?
- Are there quotas or `Retry-After` headers?
- Could retrying increase fees or create duplicate records?
- Is there a status-lookup mechanism by request key?

`OutcomeUnknownException` further demands **reconciliation** before taking the next step. A single exception class cannot enforce those guarantees by itself.

## 13. Side Effects and Idempotency Rules

Standardizing an operation with side effects requires defining **execution boundaries**.

### 13.1. Sending Twice Is Not Equivalent to Sending Once

Suppose:

```java
try {
    gateway.submit(command);
} catch (OutcomeUnknownException ex) {
    gateway.submit(command);
}
```

This is **unsafe by default**. If the first attempt created a label at Carrier A or enqueued at Carrier B, the second attempt could create a duplicate request.

Passing the same `idempotencyKey` helps **if and only if the vendor guarantees**:

- How keys are matched against request payloads.
- Key TTL / validity window.
- Response when the same key is resent.
- Behavior on timeout, retry, and altered parameters.
- Deduplication scope across vendor regions/clusters.

**Never alter the idempotency key when retrying the same business operation.** Yet never assume every system guarantees exactly-once execution merely because a key exists.

### 13.2. Side-Effect Table by Result

| Observed Result | Side Effects That May Have Occurred | What the Application Should Do |
| --- | --- | --- |
| A's `Confirmed(tracking)` | Label created | Record tracking, advance state, run warehouse checks |
| B's `Pending(job)` | Request queued | Save job ID, await callback / status poll |
| Definite `Rejected(reason)` | Assumed: no label created | Record reason, let user fix input or follow policy |
| Timeout with unknown outcome | May or may not have created/queued | Persist unresolved state, reconcile by key |
| Unknown raw state | Cannot infer safely | Isolate/observe, check contract, never default to success |

**This table holds only once matching vendor assumptions are verified.** With other providers, "REJECTED" might still incur processing fees or secondary side effects; do not erase event logs merely because no tracking ID came back.

### 13.3. Semantics of One Shipment vs. One HTTP Call

- One business dispatch may involve **multiple technical attempts**.
- One HTTP attempt may **time out**.
- One accepted request may process **asynchronously**.
- One callback event may be **redelivered**.
- One shipping label may be created while the parcel is not yet handed off.

Only by separating these levels can you design a shared API without hiding side effects.

## 14. Callbacks, Delayed States, and Transactions

For Carrier B, `Pending` does not end the workflow.

### 14.1. Suggested State-Transition Table

| Current State | Event | Appropriate Transition | What to Verify |
| --- | --- | --- | --- |
| `NEW` | ACK `ACCEPTED` | `SUBMISSION_PENDING` | Which request does the submission ID belong to? |
| `NEW` | Timeout | `OUTCOME_UNRESOLVED` | Was the key persisted for reconciliation? |
| `SUBMISSION_PENDING` | Verified callback confirmed with tracking | `LABEL_READY` | Authentic source, right request, non-duplicate? |
| `SUBMISSION_PENDING` | Verified callback definitively rejected | `SUBMISSION_REJECTED` | Any side effects or fee refunds to handle? |
| `LABEL_READY` | Late ACK `ACCEPTED` | Stay `LABEL_READY` | Prevent state regression |
| `LABEL_READY` | Duplicate confirmed callback | Keep finalized result / handle idempotently | Alert if a different tracking ID arrives? |
| `OUTCOME_UNRESOLVED` | Poll confirms tracking | `LABEL_READY` | Matches the same request key? |
| `OUTCOME_UNRESOLVED` | Poll finds nothing | **Not enough to conclude** | Does the provider guarantee eventual poll consistency? |

**Never transition `OUTCOME_UNRESOLVED → REJECTED` merely because one status poll found nothing**, if the partner system has replication lag or eventual consistency.

### 14.2. Lifecycle Diagram

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> SUBMISSION_PENDING: ACK ACCEPTED
    NEW --> LABEL_READY: Tracking confirmed
    NEW --> SUBMISSION_REJECTED: Definitive rejection
    NEW --> OUTCOME_UNRESOLVED: Timeout / ambiguous
    SUBMISSION_PENDING --> LABEL_READY: Verified callback confirmed
    SUBMISSION_PENDING --> SUBMISSION_REJECTED: Verified callback rejected
    OUTCOME_UNRESOLVED --> LABEL_READY: Reconciliation confirms
    OUTCOME_UNRESOLVED --> SUBMISSION_PENDING: Reconciliation finds queued
    LABEL_READY --> LABEL_READY: Duplicate/late ACK ignored
```

The diagram intentionally **draws no automatic transition to `SHIPPED`**. Having a ready label is only one prerequisite in the warehouse/delivery workflow.

### 14.3. There Is No Simple Distributed Transaction

An application service might:

1. Persist the request with its idempotency key.
2. Send to the carrier.
3. Persist the result or unknown outcome.
4. Publish an internal event once an appropriate state is reached.

If DB commit succeeds yet HTTP fails, or HTTP succeeds yet DB fails, the system needs recovery mechanisms. Consider **transactional outbox, inbox, reconciliation, unique constraints, optimistic locking, or sagas** depending on requirements.

Never claim a wrapper or interface makes a DB-plus-carrier operation **atomic**. Standardizing interfaces only makes contracts easier to govern; **transaction guarantees are a separate concern**.

## 15. Verifying Evaluation Order and Side Effects

A refactoring can alter check ordering:

```java
if (addressValidator.isValid(address)) {
    carrierClient.createLabel(...);
}
```

If rewritten as:

```java
carrierClient.createLabel(...);
if (!addressValidator.isValid(address)) {
    throw new IllegalArgumentException("Invalid address");
}
```

it can **create a label before rejecting the address**. Some tests may still see an exception, yet side effects changed.

Points to watch:

- Validate inputs before side-effecting operations when the contract requires it.
- Never reorder side-effecting network calls just to make code "shorter".
- Never replace lazy `if/else` with **eager** evaluation calling all providers and picking one result.
- Never catch broadly and invoke another provider if the first may have executed.
- Document exact moments of label creation, reservation, billing, event emission, and notifications.

### Example of Eager Evaluation

```java
// Wrong when invoking both side-effecting providers just to pick one result.
SubmissionResult a = carrierA.submit(command);
SubmissionResult b = carrierB.submit(command);

return selectedCarrier == Carrier.A ? a : b;
```

Better when **only one provider is selected**:

```java
return selectedCarrier == Carrier.A
    ? carrierA.submit(command)
    : carrierB.submit(command);
```

In Java, the conditional operator `?:` evaluates only the chosen branch. This **differs** from assigning both results upfront.

Even when two providers implement the same interface, you must never invoke both for a single order.

## 16. API Compatibility: Standardization Can Be a Breaking Change

Suppose a legacy published interface exists:

```java
boolean createShipment(ShipmentOrder order);
```

Callers may interpret `true` as **a ready label exists**. If a new implementation folds in Carrier B and returns `true` on ACK `ACCEPTED`, that is a **semantic breaking change** even though the signature did not change.

### 16.1. Do Not Keep an Ambiguous Boolean for All Providers

A new interface:

```java
SubmissionResult submit(ShipmentCommand command);
```

expresses meaning better, yet callers must migrate to handle `Confirmed`, `Pending`, and `Rejected`.

Options to consider:

- **V2 API** returning the new result type; legacy API supported for a defined window.
- **Compatibility adapter** for legacy providers and cases where `boolean` semantics remain true.
- **Reject incompatible configuration** when an async provider cannot fulfill the old contract.
- **Implement a confirmation-waiting flow** if business genuinely requires it, with explicit timeouts and contracts; never pretend it is always synchronous or guaranteed to succeed.

Never return `true` in place of `Pending` just to "avoid breaking the API".

### 16.2. Compatibility Dimensions to Check

| Dimension | Question |
| --- | --- |
| Source compatibility | Do Java callers still compile with the new names/types? |
| Binary compatibility | Do prebuilt libraries still link to the right methods/interfaces? |
| Wire compatibility | Did HTTP fields, JSON enums, error codes, or statuses change? |
| Behavioral compatibility | Do identical inputs still promise the same state and side effects? |
| Temporal compatibility | Do results complete at the same point or turn async? |
| Operational compatibility | Do retries, callbacks, rate limits, timeouts, metrics, and audits still hold? |
| Data compatibility | How are orders saved under legacy states read and transitioned forward? |

Changing `boolean` to a sealed result in Java is a public signature change requiring a migration plan. **Keeping the method name does not guarantee behavioral compatibility.**

## 17. Standardizing Does Not Mean Homogenizing Every API

Some differences belong **in adapters or separate interfaces**.

### 17.1. When a Shared Contract Adds Real Value

When multiple providers fulfill **the same business intent** (submitting a shipment request) and map honestly to domain outcomes, `ShipmentGateway` is a reasonable abstraction.

### 17.2. When One Interface Cannot Work Without Losing Meaning

If one API only **estimates fees** while another **creates a billed shipment**, giving both `executeShipment()` is wrong. They are not two implementations of the same behavior.

Likewise, an API **saving a draft** and an API **capturing payment** must never be merged simply because both accept `Order`.

In such cases you can:

- Keep **two interfaces expressing distinct intents**.
- Extract shared value objects or conversion helpers where justified.
- Have an application service orchestrate distinct steps.
- Let callers select capabilities through explicit contracts instead of an ambiguous `commitNow` flag.

### 17.3. Avoid Interfaces with Too Many Optional Capabilities

A catch-all interface such as:

```java
interface UniversalCarrierGateway {
    // Implementations lacking support throw
    // UnsupportedOperationException in multiple places.
    String createLabel(...);
    String enqueue(...);
    void cancel(...);
    String track(...);
    void printPaperLabel(...);
}
```

This is a **sketch**, not valid complete Java because `...` stands in for parameters. It illustrates the danger: forcing differently capable providers into one fat interface, only to discover missing support at runtime.

A better path is **small capability-specific contracts** or **adapters with pre-verified capabilities**. Do not multiply interfaces for speculative futures; split when real consumers or variants exist.

## 18. Verifying with Source Code, Tests, History, and Metrics

A diagnostic hypothesis might read:

> "Two carriers are invoked via differently named APIs. Callers map results into booleans, yet Carrier A returns a created tracking ID while Carrier B returns an async ACK. I will verify error types, states, side effects, and retries per provider, write characterization/contract tests, and standardize on a domain result that preserves the CONFIRMED/PENDING distinction."

### 18.1. Inspect Source Code and Callers

Check:

1. Which interfaces are invoked for the same functionality?
2. How do callers **interpret return values**?
3. Which paths trigger warehouse release, notifications, billing, or status updates next?
4. Do SDKs report errors via exceptions, status codes, or response bodies?
5. Are there `catch (Exception) { return false; }` blocks?
6. Are there timeout-then-retry paths lacking reconciliation?
7. Is the idempotency key propagated across every adapter?
8. Which states are terminal and which are intermediate?
9. Do callbacks verify signatures, request identity, ordering, and versions?
10. Do external consumers, DI registrations, or reflection depend on legacy APIs?

Do not search only for matching method names. Many bugs hide in **consumers misinterpreting results**, not inside SDK layers.

### 18.2. Build a Concrete Provider Matrix

| Property | Fictional Carrier A | Fictional Carrier B | Application Contract |
| --- | --- | --- | --- |
| Initial success | Tracking created | Request queued | `Confirmed` or `Pending` |
| Response ID | Tracking ID | Submission ID | Data bound to the right variant |
| Definite rejection | Exception with reason | `DECLINED` with reason | `Rejected(reason)` |
| Timeout | Outcome unknown | Outcome unknown | Outcome unresolved |
| Callback | Not needed for tracking | Required for final state | Dedicated workflow handling |
| Side effects | Label created on success | Enqueued and processed later | Never equate the two timings |
| Retry | Verify API idempotency | Verify API idempotency | Never auto-retry unknown |
| Unknown state | SDK error to analyze | Unknown ACK state | No fake fallback |
| Tracking | Tracking ID | Initial submission ID | Requires mapping and reconciliation |

This matrix rests on **lesson assumptions**. For a real system, fill it from vendor docs, code, logs, and integration tests; never treat this matrix as a default description of any real carrier.

### 18.3. Tests with Strong Proof Value

- **Input and contract:** null, blank, unsupported codes, bad IDs, units, and types.
- **Definite outcomes:** `Confirmed` with tracking, `Rejected` with reason.
- **Intermediate state:** `Pending` never triggers `Confirmed`-only actions.
- **Unknown outcome:** timeout never becomes `Rejected` and never retries unconditionally.
- **New states:** unknown provider states never silently fall into defaults.
- **Side effects:** call counts, idempotency keys, validation before network calls.
- **Callbacks:** duplicates, late arrivals, mismatched requests, invalid payloads, version conflicts.
- **Integration:** real adapters, response schemas, DI wiring, timeouts/rate limits.
- **Compatibility:** legacy consumers and stored data handled per plan.

### 18.4. Change History

Inspect commits/PRs, incidents, logs, or traces:

- Were there bugs from `ACCEPTED` being treated as `COMPLETED`?
- Did an SDK upgrade alter exceptions or status codes without updating callers?
- Were there incidents creating duplicate labels after timeout retries?
- Were there bugs releasing warehouse stock before tracking existed?
- Are there business reasons for two providers to retain different contracts?
- Are there public callers that must preserve legacy error handling?

Bug-fix history helps pinpoint risk; one commit touching many files does not by itself prove **Shotgun Surgery**. Verify whether **the same decision is scattered**.

### 18.5. Supporting Metrics — Without Mechanical Thresholds

| Metric / Signal | Suggestion | Limitation |
| --- | --- | --- |
| Adapters defining custom status/error mappings | Rules may be scattered | Each provider legitimately needs its own mapping |
| Callers comparing raw status strings directly | Vendor logic leaking into application | Could be in-flight migration or specialized adapter |
| Timeout / unknown-outcome rate | Need for reconciliation and observability | Does not prove the bug is in API abstraction |
| Duplicate submissions per request key | Risk of repeated side effects | Must distinguish valid retries from real duplicates |
| Late / duplicate / out-of-order callbacks | Need for explicit state machine | Depends on log completeness and sampling |
| Broad catch blocks returning `false` | Risk of losing error semantics | Must read callers and real contracts |
| Consumers edited per SDK change | Degree of vendor detail leakage | Public contracts may legitimately change with features |
| Incompatible public methods | Migration cost | Multiple methods may serve distinct purposes |
| State-transition test coverage | Scope of states tested | High coverage does not guarantee right assertions |
| Complexity, LOC, co-change | Prioritize areas to verify | Does not measure semantic correctness directly |
| Latency/throughput after adding adapters | Performance trade-offs | Measure on real workloads, do not guess from adding a layer |

**There is no universal threshold** like "two differently named APIs require Extract Interface" or "just map to an enum." Metrics only help prioritize investigation.

## 19. Refactoring Techniques and Selection Criteria

| Confirmed Issue | Improvement Direction | Risk to Avoid |
| --- | --- | --- |
| Two methods with same meaning, differing only in name | **Rename Method / Change Function Declaration** | Breaking external APIs or reflection |
| Parameters represent same concept in different order | **Introduce Parameter Object / value object** | Hiding unit differences or invariants |
| Callers need one intent across multiple providers | **Extract Interface + Adapter** | Squeezing distinct states into a boolean |
| SDKs report errors differently | **Translate errors at boundary** | Turning timeouts into definite rejections |
| SDKs have different sync/async lifecycles | **Sealed result / explicit state model** | Treating pending as completed success |
| One provider supports only a subset of features | **Segregate capability / separate interface** | Fat interface throwing `UnsupportedOperationException` everywhere |
| Domain logic scattered in callers | **Move Method / Extract Policy** | Pushing I/O into unsuitable entities |
| Adapter mostly forwards yet holds a stable contract | **Keep adapter, improve contract** | Removing Middle Man and leaking vendor details |
| Legacy API has active consumers | **Version/compatibility adapter** | Deleting or silently altering semantics |
| Two behaviors truly differ in purpose | **Keep separate interfaces** | Fake generalization or overly broad `mode` flags |

### 19.1. Distinguishing Error Normalization from Error Swallowing

An adapter can map `CarrierARejectedException` and Carrier B's `DECLINED` response to the same `Rejected` **if they share the same business meaning**.

It must never turn every exception into `Rejected("PROVIDER_ERROR")`, because doing so masks timeouts, flaky networks, and programming errors.

### 19.2. Distinguishing Name Standardization from Behavior Standardization

If two interfaces already share a contract and differ only in `get`/`find`, renaming may suffice.

If they differ in **completion point**, model distinct result types or split operations. Never use an Adapter merely to paper over semantic mismatches.

### 19.3. Avoiding Premature Generalization

You do not need a framework of registries, plugin loaders, reflection, 20 interfaces, and a "universal shipment manager" for two fictional carriers.

One narrow interface and two well-contracted adapters can suffice. If in reality only one vendor is used with no boundary needing isolation, even creating an interface must be justified by testability or layering dependencies.

## 20. Verified Interface-Standardization Workflow

A pragmatic path:

1. **Scope one business intent.** E.g., "submit a request to create a shipping label"—do not bundle tracking, cancellation, and freight refunds.
2. **Map existing callers and interfaces.** Record names, types, inputs, outputs, exceptions, and side effects.
3. **Document semantics of each outcome.** Separate accepted, confirmed, rejected, and unknown.
4. **Build a table of errors and side-effect timing.** What happens before and after the caller receives a response?
5. **Specify data and idempotency contracts.** What request corresponds to a key; who persists and reconciles?
6. **Write characterization tests for old behavior.** Even suspicious behavior—do not erase it by changing expected results quietly.
7. **Confirm which differences can unify.** Use vendor docs, logs, tests, business owners, and compatibility constraints.
8. **Define a minimal domain contract.** Group only states with matching meanings; do not hide meaningful states.
9. **Write a dedicated adapter per provider.** Map results, errors, units/formats, and side effects per contract.
10. **Make callers handle states explicitly.** Pending never releases warehouse stock, unknown requires reconciliation, rejected never retries blindly.
11. **Verify callbacks and integration.** Replays, delayed states, concurrency, transactions, and DI.
12. **Migrate callers on a schedule.** Protect published APIs; pick versioning/deprecation.
13. **Measure cost and evaluate stopping point.** Has vendor-specific caller logic dropped? Were pointless abstractions introduced?
14. **Stop once semantics are transparent.** Some differing APIs should stay separate when their true intents differ.

### Decision Flowchart

```mermaid
flowchart TD
    A["Encounter interfaces that look inconsistent"] --> B{"Do they fulfill the same business intent?"}
    B -->|"No"| C["Keep separate interfaces; share only truly common rules"]
    B -->|"Unclear"| D["Read callers, vendor contracts, history/tests"]
    D --> B
    B -->|"Yes"| E["Build matrix of inputs, errors, states, side effects"]
    E --> F{"Is an honest shared contract possible?"}
    F -->|"No"| G["Split capabilities or express multi-step workflow"]
    F -->|"Yes"| H["Pick minimal input/result types and adapters"]
    H --> I["Test Confirmed/Pending/Rejected/Unknown and retries"]
    G --> I
    I --> J["Verify state machine, callbacks, transactions"]
    J --> K{"Callers and legacy APIs contract-compatible?"}
    K -->|"No"| L["Migration/versioning/compatibility adapter"]
    K -->|"Yes"| M["Evaluate coupling, tests, operations, and stopping point"]
    L --> M
```

Do not turn the diagram into an automated rulebook. A payment, shipping, or event system may require higher safety safeguards depending on risk.

## 21. Relationship to Other Code Smells

| Code Smell | Relationship to Interface Standardization |
| --- | --- |
| **Duplicate Code** | Callers repeat vendor state and error mappings; centralize rules when genuinely shared |
| **Feature Envy** | Callers inspect deep SDK responses to make domain lifecycle decisions |
| **Shotgun Surgery** | Changing one vendor state forces edits across multiple services due to leaked vendor details |
| **Long Method** | One use case packs parsing, retries, state mapping, transactions, and notifications |
| **Large Class** | A universal adapter absorbs every feature of every vendor |
| **Middle Man** | Forwarding-only adapters may be redundant without a boundary, whereas contract-enforcing adapters may be worth keeping |
| **Inappropriate Intimacy** | Domain knows raw SDK codes, fields, or internal lifecycles |
| **Primitive Obsession** | Using `boolean success`, `String state`, `String id` with unclear semantics |
| **Data Clumps / Long Parameter List** | `orderId`, `destination`, `requestKey` traveling together can become a command with invariants |
| **Mutable Data / Global Data** | Retry state, request keys, and provider config shared without control |
| **Repeated Conditionals** | `if ("ACCEPTED")` trees duplicated across controllers, workers, and emails |
| **Premature Generalization** | Building a multi-vendor framework before multiple variants or valuable contracts exist |
| **Comments masking problems** | A comment like "true means only enqueued for B" masking an ambiguous interface |

One symptom can relate to several smells, yet **the fix must target the root cause**. Never shove every state and exception into one "clean" class if doing so loses business information.

## 22. Common Mistakes

1. **"Matching signatures equals consistent interfaces."** State, error, and side-effect semantics also matter.
2. **"Every `SUCCESS` means the task finished."** `ACCEPTED`/`QUEUED` may only be an intermediate step.
3. **"Timeout means failure and nothing happened."** The outcome may be indeterminate.
4. **"Map every exception to `false`."** Destroys distinctions between definite rejection, transient error, and programming error.
5. **"Use a default when the provider returns an unknown state."** Can mask meaningful protocol changes.
6. **"Having an idempotency key guarantees exactly-once."** Must verify how the provider handles keys and deduplication scope.
7. **"Callbacks always arrive once and in order."** Account for duplicates, delays, out-of-order delivery, and spoofing.
8. **"Pending can unlock warehouse dispatch."** Can ship goods before a valid label exists.
9. **"Having a tracking ID means delivered."** Those are distinct states.
10. **"Adapters fix all transaction bugs."** DB and network do not automatically become atomic inside one Java method.
11. **"Catching all `RuntimeException` in adapters stabilizes the API."** Swallows programming bugs and hides incidents.
12. **"Only happy-path tests are needed."** Major risks live in timeouts, bad data, callbacks, and boundary states.
13. **"Adding an enum solves all state issues."** Mappings and validity points must still be defined.
14. **"Changing boolean to enum is not a breaking change."** Breaks both caller source and semantics.
15. **"Keeping the old method while changing `true`'s meaning is compatible."** Behavioral compatibility matters as much as signature.
16. **"Every provider must expose every method."** Differing capabilities may require separate interfaces.
17. **"Putting validation only in controllers is enough."** Workers or other jobs can bypass core invariants.
18. **"Retrying every error improves reliability."** Can trigger duplicate tasks and unintended costs.
19. **"Sending the request suffices to mark the order complete."** Must verify terminal state per contract.
20. **"Changing API and workflow together is still pure refactoring."** Separate structural changes from behavioral changes.
21. **"Multiple result types means over-engineering."** When the real domain has distinct states, expressing them clearly reduces bugs.
22. **"Fewer lines of code is the top priority."** A short adapter lacking error handling shifts the burden onto every caller.
23. **"Passing unit tests prove external integration is safe."** Contract/integration tests, reconciliation, and operational checks are needed.
24. **"A rate-limit exception is retryable just from its name."** Verify when the provider considers a request accepted.
25. **"Standardizing by always blocking for callbacks is simpler."** Introduces timeouts, resource exhaustion, and altered response times.

## 23. Application Exercises

### Scenario A — Two APIs Returning `boolean` with Different Meanings

One carrier returns `true` when a shipping label is created; another returns `true` when the request is added to a queue.

Questions:

1. Can both meanings share a single `success` field?
2. Which domain states should exist?
3. When is the warehouse allowed to proceed?
4. If the second provider returns `false` when temporarily out of quota, should that count as final rejection?
5. Which tests prove callers do not treat `Pending` like `Confirmed`?

**Hint:** identify what real event actually occurred before naming the result.

### Scenario B — Timeout Followed by Automatic Retry

```java
try {
    carrier.createLabel(orderId);
} catch (RuntimeException ex) {
    carrier.createLabel(orderId);
}
```

Questions:

1. If the first call succeeded at the carrier yet the response was lost, what can happen?
2. Should the idempotency key bind to the order, the request, or each HTTP attempt?
3. Is there a mechanism to query outcome before retrying?
4. Which exception type clearly expresses *unknown outcome*?
5. Which test proves the adapter does not automatically retry after a timeout?

### Scenario C — Unknown State in Callback

Carrier B sends a callback:

```json
{
  "submissionId": "JOB-B-202",
  "state": "PROCESSING_V2",
  "trackingId": null
}
```

Questions:

1. Can this state be mapped to `REJECTED` or `CONFIRMED`?
2. Should the raw state be stored for reconciliation and monitoring?
3. How do you distinguish a state **not yet supported by the app version** from **invalid data**?
4. Which security checks must run before accepting the callback?
5. If the callback arrives late after `LABEL_READY`, how should the app protect state?

### Scenario D — Adapter Changes Error Reporting

The legacy SDK throws `InvalidAddressException`; the new SDK returns `Result(REJECTED, "INVALID_ADDRESS")`. A legacy caller uses `catch (InvalidAddressException)`.

Questions:

1. If the new adapter returns a result instead of throwing, will the legacy caller still work properly?
2. When is a compatibility adapter or v2 API needed?
3. Which tests guard source/behavioral compatibility?
4. Should every `Exception` be mapped to `Rejected`?
5. How does definite rejection differ from a timeout?

### Scenario E — Side Effects Altered When Extracting a Helper

Before refactoring, the app validated addresses before calling the carrier. After refactoring, a helper creates the label first and the controller validates afterward.

Questions:

1. Can both versions throw the same exception while producing different side effects?
2. Which interaction tests are needed to record call order?
3. Is compensation/label cancellation needed if a label was created before error detection?
4. At which boundary should validation live so all entry points are protected?
5. When is this change a bug fix versus a contract change?

### Scenario F — Overly Broad Interface

An interface has `quote()`, `createLabel()`, `cancel()`, `track()`, and `schedulePickup()`. Several providers do not support cancel or pickup and throw `UnsupportedOperationException`.

Questions:

1. Which behaviors genuinely belong to one capability?
2. Can interfaces be split by consumer purpose?
3. When is an intentional "not supported" API appropriate?
4. When using decorators/adapters, how do you avoid creating unnecessary Middle Men?
5. Which historical and test signals indicate the new split helps?

### Capstone Exercise — Interface Standardization Dossier

Pick two fictional APIs serving one business intent. Complete the table:

| Item | Evidence to Record |
| --- | --- |
| Business intent | Which operations are genuinely identical? |
| Inputs and units | Required fields, formats, default values |
| Return values | What real event occurred upon "success" |
| Intermediate states | Accepted, pending, confirmed, rejected, unknown |
| Exceptions | Definite, transient, unknown outcome, programming errors |
| Side effects | What is created/sent/reserved/deducted, before or after response |
| Idempotency | Keys, deduplication, retries, reconciliation |
| Callbacks/events | Ordering, duplicates, authentication, versioning |
| Consumers | Controllers, workers, UI, warehouse, billing, partners |
| Public compatibility | Signatures, errors, wire format, states, and timing |
| Tests | Characterization, contract, mapping, interaction, integration |
| Metrics/history | Bugs from drift, timeouts, duplicate requests, co-change |
| Resolution | Adapter, v2 API, split capabilities, or keep separate |
| Stopping point | Callers understand states accurately, clear policies, no lost info |

Conclude with one of: **STANDARDIZE VIA ADAPTER / SPLIT CONTRACTS / KEEP SEPARATE INTERFACES / NEED MORE EVIDENCE**. Explain at least **one exception risk, one state risk, and one side-effect risk**.

A conclusion to "keep separate" can be the best outcome if the two operations genuinely differ in intent or completion point.

## Key Takeaways

**Standardizing interfaces does not mean making every method share the same name and return type.** Verify **which exceptions confirm rejection and which leave outcomes unknown; which states are completed and which are merely accepted; and which side effects occurred and when**. Use domain contracts and Adapters when they preserve meaningful differences, and write tests for timeouts, pending states, callbacks, retries, bad data, and API compatibility. If a shared interface forces you to hide important differences, **split the interface instead of forcing uniformity**. The goal is clear responsibility, accurate caller handling, and safe refactoring—not mechanical syntactic edits.
