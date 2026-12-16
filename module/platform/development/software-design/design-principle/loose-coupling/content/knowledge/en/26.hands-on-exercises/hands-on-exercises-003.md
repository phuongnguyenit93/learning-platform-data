# Designing Contracts Driven by Consumer Needs

**Chapter:** Hands-on Exercises  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

This hands-on exercise helps learners design a contract based on what the consumer actually needs, rather than copying the data structures or API of the providing component. You will analyze a consumer, identify the business decisions it must make, design a port along with application-owned request/result/error types, and then test the contract and map a concrete implementation in an adapter.

The recurring scenario is an order placement flow that needs to reserve inventory. The Inventory system currently exposes a technical API returning persistence-layer entities and exceptions. The Checkout team uses those types directly, causing Inventory schema or implementation changes to leak into Checkout. Your task is to create a small contract that expresses Checkout's exact needs while letting Inventory retain control over its data and reservation rules.

You can complete this exercise in Java 17 or later. The code snippets are illustrative skeletons; package names and framework details can be adapted to your project. Evaluation focuses on contract quality, dependency direction, and verifiability, not on the number of interfaces created.

## 1. Learning Outcomes

After completing this exercise, you should be able to:

1. Identify the consumer, its goal, and the decisions it needs to make.
2. Distinguish data the consumer needs from data the provider stores or exposes.
3. Design a contract with clear inputs, results, errors, and semantics.
4. Choose synchronous or asynchronous communication based on consumer needs.
5. Place the port on the consumer/application side and keep persistence/provider types inside the adapter.
6. Write tests for observable consumer behavior and implementation contracts.
7. Evaluate the ability to change a provider without forcing consumers to know internal details.

## 2. Scenario: Checkout Needs to Reserve Inventory

The e-commerce application has two modules:

- **Checkout** owns the order placement flow and needs to know whether line items can be reserved to proceed to the payment step.
- **Inventory** owns stock quantities, warehouses, reservations, and overselling prevention policies.

Inventory currently has a Spring Data repository and a JPA entity:

```java
@Entity
@Table(name = "inventory_item")
public class InventoryItemEntity {
    @Id
    private UUID id;

    private UUID productId;
    private String warehouseCode;
    private int onHand;
    private int reserved;
    private Instant lastReconciledAt;

    // getters/setters and persistence mapping
}
```

A legacy service exposes the entity and exceptions directly:

```java
@Service
public class InventoryService {
    private final SpringDataInventoryRepository repository;

    public InventoryService(SpringDataInventoryRepository repository) {
        this.repository = repository;
    }

    public InventoryItemEntity reserve(
        UUID productId,
        String warehouseCode,
        int quantity
    ) {
        var item = repository.findByProductIdAndWarehouseCode(
            productId, warehouseCode
        ).orElseThrow(InventoryItemNotFoundException::new);

        if (item.getOnHand() - item.getReserved() < quantity) {
            throw new InsufficientInventoryException();
        }

        item.setReserved(item.getReserved() + quantity);
        return repository.save(item);
    }
}
```

Checkout uses the service as follows:

```java
public class CheckoutService {
    private final InventoryService inventory;

    public CheckoutService(InventoryService inventory) {
        this.inventory = inventory;
    }

    public CheckoutResult checkout(CheckoutCommand command) {
        for (var line : command.lines()) {
            InventoryItemEntity item = inventory.reserve(
                line.productId(), line.warehouseCode(), line.quantity()
            );
            // Checkout reads item.getReserved() and item.getWarehouseCode()
        }

        // continue creating payment request and confirming order
        return CheckoutResult.pendingPayment(command.orderId());
    }
}
```

This design creates several problems:

- Checkout knows `InventoryItemEntity`, column names, and ORM details.
- Checkout depends on the concrete `InventoryService` rather than a capability contract.
- Inventory persistence/domain exceptions can leak into Checkout.
- Checkout may start relying on `reserved`, `warehouseCode`, or entity relationships that it does not own.
- If Inventory changes its schema, switches ORMs, or computes reservations across multiple warehouses, Checkout may have to change even though its business need has not changed.

## 3. Part A — Analyze Consumer Needs Before Writing an Interface

Before designing the contract, write down clearly what Checkout needs to do after requesting a reservation.

### 3.1. Identify the consumer's questions

Checkout needs to know:

- Was the entire requested quantity reserved?
- If not, was the reason insufficient stock, an unsellable product, or Inventory being temporarily unavailable?
- If the reservation succeeded, which reservation ID is used to confirm or release it later?
- Until what time is the reservation valid if the business enforces a TTL?
- Can the same request be retried without creating duplicate reservations?

Checkout does not need to know:

- Which table Inventory stores entities in;
- how `onHand` and `reserved` columns are calculated or updated;
- whether Inventory uses JPA, JDBC, or another data store;
- how Inventory selects an internal warehouse if the consumer already sent an appropriate policy/location;
- specific objects or exceptions of the persistence provider.

### 3.2. Exercise: write a consumer need statement

Complete the following sentence using business language, without current class or method names:

> When ________, Checkout needs to ________ so that it can ________. If it cannot complete, Checkout needs to distinguish ________ and ________ in order to decide ________.

A sample answer:

> When a customer submits an order placement request, Checkout needs to ask Inventory to reserve the line items and receive an outcome with a reservation ID so that it can proceed to payment. If it cannot complete, Checkout needs to distinguish insufficient stock from a temporary error or unknown outcome in order to decide whether to reject, retry, or query status.

The consumer need statement constrains the contract. If a field does not help Checkout make a decision or take the next step, ask whether that field belongs in the public contract or only in the implementation.

### 3.3. Identify the owner of each piece of data

| Data | Owner | Does Consumer Need It? | Appropriate Exposure |
|---|---|---|---|
| Product ID | Catalog/Order | Yes | `ProductId` or UUID in contract |
| Requested quantity | Checkout/Order | Yes | Positive quantity in request |
| Warehouse selection | Checkout or Inventory rule | Depends on business rules | Send warehouse preference if Checkout is authorized to choose |
| On-hand quantity | Inventory | Usually no | Keep internal |
| Total reserved quantity | Inventory | Usually no | Do not expose storage entity/field |
| Reservation ID | Created by Inventory, referenced by Checkout | Yes if confirm/release is needed | `ReservationId` |
| Reservation expiry | Decided by Inventory | Yes if Checkout needs to display/orchestrate it | `expiresAt` in result if part of contract |
| Last reconciliation timestamp | Inventory | No | Keep internal |

Not all data held by the provider belongs in the contract. Only expose information that is meaningful to the consumer and has a clear owner and clear semantics.

## 4. Part B — Design a Small Contract Shaped Around Checkout's Needs

From the consumer need statement, design a port whose name describes the capability. For example:

```java
public interface InventoryReservationPort {
    ReservationOutcome reserve(ReservationRequest request);
}
```

The name `InventoryReservationPort` expresses the capability Checkout needs. It does not reveal a concrete service, repository, or how the provider implements it.

### 4.1. Design the request type

```java
public record ReservationLine(
    UUID productId,
    int quantity
) {
    public ReservationLine {
        Objects.requireNonNull(productId, "productId");
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }
    }
}

public record ReservationRequest(
    UUID orderId,
    List<ReservationLine> lines,
    String idempotencyKey
) {
    public ReservationRequest {
        Objects.requireNonNull(orderId, "orderId");
        lines = List.copyOf(lines);
        if (lines.isEmpty()) {
            throw new IllegalArgumentException("at least one line is required");
        }
        if (idempotencyKey == null || idempotencyKey.isBlank()) {
            throw new IllegalArgumentException("idempotencyKey is required");
        }
    }
}
```

Decide whether `warehouseCode` is needed in the request. If Checkout is authorized to specify a warehouse, that field belongs in the contract. If Inventory chooses the warehouse according to its own policy, sending a specific warehouse leaks implementation details and restricts the provider's decision-making authority.

`idempotencyKey` matters when the caller can retry the same request after a timeout. The contract must specify that the key remains stable within the scope of one reservation intent; a new business attempt may require a different key per policy.

### 4.2. Design the result around consumer decisions

```java
public record ReservationId(String value) {
    public ReservationId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("reservation id is required");
        }
    }
}

public record ReservationOutcome(
    ReservationStatus status,
    ReservationId reservationId,
    Instant expiresAt
) {}

public enum ReservationStatus {
    RESERVED,
    REJECTED,
    PENDING,
    UNKNOWN
}
```

The consumer needs to distinguish reserved, rejected, in-progress, and unknown outcomes. Do not collapse `PENDING` or `UNKNOWN` into `REJECTED`: if a timeout happens after Inventory already created the reservation but the response was lost, retrying as a new request can reserve inventory twice.

The contract must define the invariants of each status:

| Status | Meaning | What Can Checkout Do? |
|---|---|---|
| `RESERVED` | Inventory reserved stock and issued an ID | Proceed to the next step; store the reservation ID |
| `REJECTED` | Inventory confirmed it cannot reserve stock | Reject or ask the user to update the cart |
| `PENDING` | Request was accepted but no final outcome yet | Keep workflow in waiting state and poll/check status |
| `UNKNOWN` | Caller cannot determine whether the request was executed | Query using idempotency key/correlation ID; do not create a new intent |

If Inventory always processes synchronously and can determine the outcome before replying, `PENDING` can be omitted from the contract. Keep only the statuses the consumer truly needs and the implementation can guarantee.

### 4.3. Design the error contract

There are two common approaches:

1. Return known business outcomes in `ReservationOutcome`, and use exceptions for technical/transient failures.
2. Use a sealed result type to explicitly represent all outcomes, including failures.

Example of the first approach:

```java
public class InventoryTemporarilyUnavailable extends RuntimeException {
    public InventoryTemporarilyUnavailable(String message, Throwable cause) {
        super(message, cause);
    }
}

public class ReservationOutcomeUnknown extends RuntimeException {
    private final String idempotencyKey;

    public ReservationOutcomeUnknown(String idempotencyKey, Throwable cause) {
        super("reservation outcome is unknown", cause);
        this.idempotencyKey = idempotencyKey;
    }

    public String idempotencyKey() {
        return idempotencyKey;
    }
}
```

Do not put `JpaSystemException`, `SQLException`, `HttpClientErrorException`, or SDK exceptions into the port. The adapter must translate them into errors with semantics the consumer can handle.

### 4.4. Write the contract before implementation

Complete the following table before coding:

| Contract Element | Question to Answer | Your Decision |
|---|---|---|
| Port name | Which capability does the consumer need? | `InventoryReservationPort` or appropriate name |
| Request | What data is required to request a reservation? | Product, quantity, order, idempotency... |
| Result | What must the consumer know to decide next steps? | Status, reservation ID, expiry... |
| Business rejection | Which rejections are valid outcomes? | Insufficient stock, unavailable product... |
| Technical failure | Which errors can be retried? | Temporary unavailable, timeout... |
| Unknown outcome | How to look up and retry the same intent? | Idempotency key/correlation ID |
| Timing | Synchronous processing or pending accepted? | State semantics clearly |
| Ownership | Who defines and versions the contract? | Application/Checkout owner |

## 5. Part C — Choose Communication Style Based on Consumer Needs

Consumer-driven contracts do not mean every port must be a synchronous method. Choose the communication style based on what Checkout needs.

### 5.1. Synchronous option

If Checkout needs the reservation outcome immediately to decide whether to call Payment, a synchronous port is straightforward:

```java
ReservationOutcome reserve(ReservationRequest request);
```

Checkout calls the port, receives the outcome, and decides the next step. The implementation may be an in-process adapter or an HTTP/gRPC client; the contract does not expose the transport type.

### 5.2. Asynchronous option

If reservation may take a long time and Checkout accepts a pending workflow, commands/events can be used:

- Checkout sends `ReserveInventory` with `orderId` and `idempotencyKey`.
- Inventory processes it and emits `ReservationConfirmed` or `ReservationRejected`.
- Checkout updates the workflow based on the event and proceeds to payment only upon an appropriate outcome.

In this case, the contract must define correlation ID, pending status, timeout, duplicate delivery, and progress lookup. Never return `RESERVED` immediately when only enqueuing the command.

### 5.3. Selection exercise

Choose an option for the scenario and state your reasoning:

| Condition | Synchronous Usually Fits | Asynchronous Usually Fits |
|---|---|---|
| Caller needs the outcome to complete the current request | Yes | No, unless returning pending status |
| Processing is usually very fast with clear timeouts | Yes | Possible, though may add unnecessary operational overhead |
| Long-running processing where caller accepts checking later | Less suitable | Yes |
| Multiple independent consumers need to know a fact occurred | No need to call each consumer | Events fit well |
| Multi-step workflow with compensation | Orchestrator may call synchronously | Workflow engine/command-event may fit |

Do not choose events just to reduce interface counts or because a message broker already exists. Clearly state the availability, latency, ownership, or fan-out benefits events bring alongside the consistency/observability costs.

## 6. Part D — Place the Contract on the Consumer Side and Implement the Adapter

In a port/adapter architecture, Checkout owns the reservation need, so the port belongs to Checkout's application layer. The Inventory adapter or integration module implements the contract and maps to internal/provider APIs.

```text
checkout/
  application/
    PlaceOrderService.java
    InventoryReservationPort.java
    ReservationRequest.java
    ReservationOutcome.java
  domain/
    Order.java
    OrderLine.java

inventory-adapter/
  InventoryReservationAdapter.java
  InventoryEntityMapper.java
  InventoryProviderClient.java
```

Desired dependency diagram:

```mermaid
flowchart LR
    USECASE["Checkout use case"] --> PORT["InventoryReservationPort"]
    ADAPTER["Inventory adapter"] --> PORT
    ADAPTER --> PROVIDER["Inventory API / persistence"]
```

Both the use case and the adapter depend on the contract; the adapter additionally depends on the implementation/provider. Checkout does not need to import Inventory's internal entities or repositories.

### 6.1. Adapter translates request and result

Example in-process adapter skeleton:

```java
@Component
final class LocalInventoryReservationAdapter
        implements InventoryReservationPort {
    private final InventoryReservationService service;

    LocalInventoryReservationAdapter(InventoryReservationService service) {
        this.service = service;
    }

    @Override
    public ReservationOutcome reserve(ReservationRequest request) {
        try {
            var result = service.reserve(
                request.orderId(),
                request.lines().stream()
                    .map(line -> new InventoryReservationLine(
                        line.productId(), line.quantity()
                    ))
                    .toList(),
                request.idempotencyKey()
            );

            return new ReservationOutcome(
                ReservationStatus.RESERVED,
                new ReservationId(result.reservationReference()),
                result.expiresAt()
            );
        } catch (InsufficientInventoryException ex) {
            return new ReservationOutcome(
                ReservationStatus.REJECTED, null, null
            );
        } catch (InventoryTemporarilyUnavailableException ex) {
            throw new InventoryTemporarilyUnavailable(
                "inventory is temporarily unavailable", ex
            );
        }
    }
}
```

This is a mapping example and must be adjusted to the real API. Do not catch all exceptions and convert them to `REJECTED`; database errors, timeouts, or programming bugs carry different semantics. If `InventoryReservationService` cannot distinguish unknown outcomes, the contract must add a lookup/reconciliation mechanism instead of guessing.

### 6.2. Composition root wires the implementation

Spring can inject the adapter through the port:

```java
@Service
public class PlaceOrderService {
    private final InventoryReservationPort inventory;

    public PlaceOrderService(InventoryReservationPort inventory) {
        this.inventory = inventory;
    }
}
```

The use case does not know whether the actual bean is `LocalInventoryReservationAdapter`, an HTTP adapter, or a test fake. If multiple implementations exist, configuration must pick exactly one bean or use qualifiers according to a clear architectural decision.

## 7. Part E — Test the Contract from the Consumer's Perspective

A contract must be verified through usage examples, not merely by checking that the interface compiles.

### 7.1. Unit test the consumer with a fake port

```java
final class FakeInventoryReservationPort
        implements InventoryReservationPort {
    private ReservationOutcome nextOutcome;
    private RuntimeException nextFailure;
    private ReservationRequest lastRequest;

    @Override
    public ReservationOutcome reserve(ReservationRequest request) {
        lastRequest = request;
        if (nextFailure != null) {
            throw nextFailure;
        }
        return nextOutcome;
    }

    void returnOutcome(ReservationOutcome outcome) {
        this.nextOutcome = outcome;
        this.nextFailure = null;
    }

    void failWith(RuntimeException failure) {
        this.nextFailure = failure;
    }

    ReservationRequest lastRequest() {
        return lastRequest;
    }
}
```

Consumer tests can verify:

- Checkout sends the right `orderId`, product, and quantity;
- when `RESERVED`, Checkout stores the reservation ID and proceeds to the right step;
- when `REJECTED`, Checkout does not initiate payment;
- when temporarily unavailable, Checkout returns an error or retry status per policy;
- when outcome is `UNKNOWN`, Checkout does not create a new reservation intent with a different idempotency key.

### 7.2. Example test for a contract decision

```java
@Test
void doesNotStartPaymentWhenInventoryRejectsReservation() {
    inventory.returnOutcome(new ReservationOutcome(
        ReservationStatus.REJECTED, null, null
    ));

    var result = checkout.place(validCommand());

    assertThat(result.status()).isEqualTo(CheckoutStatus.REJECTED);
    assertThat(payment.lastRequest()).isNull();
}
```

This test protects a commitment of Checkout: only start payment after inventory is reserved. It does not check which helper method Checkout called or which table Inventory queried.

### 7.3. Contract tests for adapters

An adapter must be tested to verify it fulfills the contract:

| Input/Condition | Expected Contract Behavior |
|---|---|
| Valid request, sufficient stock | `RESERVED` with reservation ID |
| Insufficient stock | `REJECTED` |
| Provider temporarily unavailable | Contract-level transient error or clear retry status |
| Timeout after request may have been processed | `UNKNOWN` or lookup by idempotency key |
| Same idempotency key resent | Does not create duplicate reservation per published semantics |
| Provider adds internal fields | Consumer contract stays unchanged if fields are not part of contract |

If there are multiple adapters, run the same contract test suite against each implementation. This verifies they are interchangeable within the promised semantics.

## 8. Part F — Verify Provider Replaceability

Suppose Inventory changes its implementation:

- from JPA to JDBC;
- from a single inventory table to a multi-warehouse allocation service;
- from a local call to an HTTP service;
- replacing `InventoryItemEntity` with another internal model.

Determine which files must change. With a well-designed contract, persistence/provider changes should stay within the Inventory implementation or adapter. Checkout should only need modification if business needs or the contract itself genuinely change.

### 8.1. Exercise: simulate a change

Pick one of the following hypothetical changes:

1. Inventory no longer returns `InventoryItemEntity`, returning only a reservation reference.
2. Inventory renames the `reserved` field to a per-warehouse allocation structure.
3. Inventory uses an external provider and returns status `QUEUED` when there is no final result yet.
4. Inventory supports partial reservations instead of only all-or-nothing.

Answer:

- Is the current contract sufficient for Checkout to handle the change?
- Which adapter must be modified?
- Must the request/result/error contract change?
- If the contract changes, can legacy consumers continue operating?
- Which test would detect a breaking change?

For example, if the provider replaces `reserved` with multi-warehouse allocation, yet Checkout only needs to know whether reservation succeeded and the reservation ID, the adapter can absorb the change without modifying the contract. If Inventory adds partial reservations, that may be a new capability affecting Checkout's decisions; clear semantics must be designed before adding it to the contract.

## 9. Contract Evaluation Criteria

A good contract does not necessarily have the fewest fields. It has the exact information the consumer needs and avoids exposing details the consumer should not know.

| Criterion | Evaluation Question | Good Sign |
|---|---|---|
| Consumer-driven | Whose needs did the contract start from? | Every field/method maps to a consumer decision or action |
| Ownership | Who defines and maintains the contract? | Clear owner; provider cannot arbitrarily alter semantics |
| Minimality | Are any fields only serving the implementation? | No entities, repositories, or SDK models exposed |
| Semantics | Do statuses and errors have clear meanings? | Consumer knows whether to proceed, reject, retry, or query |
| Stability | Can the provider change implementation independently? | Mapping and provider-specific types stay inside the adapter |
| Testability | Can consumer and adapter be tested separately? | Concrete examples of fake ports and contract tests exist |
| Compatibility | How are field additions/edits managed? | Versioning/deprecation policy exists when needed |
| Timing | Are sync/async semantics clear? | Accepted is not confused with completed |
| Observability | Can requests be traced? | Appropriate request/correlation/idempotency IDs exist |

## 10. Design Mistakes to Avoid

| Mistake | Consequence | Fix |
|---|---|---|
| Copying the full provider DTO as the contract | Contract carries unnecessary details and churns with the provider | Keep only data the consumer needs |
| Returning a JPA entity across a port | Consumer depends on persistence schema and lifecycle | Return an application-owned result/DTO |
| Creating an interface that still uses SDK types | Dependency leakage remains | Create neutral request/result/error types |
| Collapsing all errors to `false` | Caller cannot distinguish decline, retry, and unknown | Use an error/status contract with clear semantics |
| Returning success when only enqueuing a command | Caller mistakenly assumes the request is complete | Return accepted/pending and an operation ID |
| Omitting idempotency on retry | May create duplicate reservations or side effects | Define an idempotency key in the contract |
| Letting the provider dictate the consumer's API | Contract mirrors provider structure over usage needs | Let the consumer/application own the port |
| Creating one generic abstraction for all providers | Contract becomes overly broad and hard to understand | Start from the consumer's specific capability |
| Adding speculative fields "just in case" | Expands contract surface and compatibility obligations | Add fields only with a clear use case and owner |
| Having no contract tests | Swapping adapters can silently alter semantics | Shared contract tests for each implementation |

## 11. Practice Deliverables

Complete the following deliverables for the Checkout–Inventory scenario:

1. **Consumer need statement:** 1–3 sentences describing Checkout's needs and decisions.
2. **Dependency leakage inventory:** list exposed provider/ORM types and where they are used.
3. **Contract proposal:** port, request, result, status, and error contract; explain each field.
4. **Interaction choice:** choose synchronous or asynchronous, state reasoning, and explain pending/timeout semantics if applicable.
5. **Dependency diagram:** show Checkout application, port, adapter, and Inventory implementation.
6. **Consumer tests:** at least one success case, one rejection case, and one meaningful error/unknown outcome case.
7. **Adapter contract tests:** prove mapping from provider to application contract.
8. **Change scenario:** explain the impact when the provider changes schema or implementation.
9. **Decision note:** specify what belongs to the contract, what is implementation, and who owns each part.

## 12. Condensed Reference Answer

An acceptable design:

```java
public interface InventoryReservationPort {
    ReservationOutcome reserve(ReservationRequest request);
}

public record ReservationRequest(
    UUID orderId,
    List<ReservationLine> lines,
    String idempotencyKey
) {}

public record ReservationOutcome(
    ReservationStatus status,
    ReservationId reservationId,
    Instant expiresAt
) {}

public enum ReservationStatus {
    RESERVED,
    REJECTED,
    PENDING,
    UNKNOWN
}
```

Key points expected in the solution:

- The port sits at Checkout's application boundary because Checkout is the consumer needing the capability.
- The request contains only order, product, quantity, and idempotency key if those fields are needed for reservation decisions.
- Entities, repositories, ORM exceptions, and provider DTOs do not appear in signatures.
- `RESERVED` is returned only when Inventory confirms reservation; `PENDING`/`UNKNOWN` are never treated as success or rejection.
- The adapter maps provider results/errors to the contract and keeps persistence/provider details inside.
- Checkout tests against the port; the adapter has separate contract/integration tests.
- If async is used, there must be a correlation/operation ID, pending status, and lookup mechanism; do not simply publish an event and assume reservation completed.

This is not the only answer. Another contract may be better if it accurately expresses consumer needs, clarifies semantics, and has test evidence. If Checkout needs partial allocation or warehouse selection, the contract must express those capabilities; do not copy all Inventory fields just to avoid thinking through needs.

## 13. Self-Assessment Rubric

| Level | Description |
|---|---|
| Unsatisfactory | Contract mostly copies provider entity/DTO; consumer decisions undefined; errors and statuses ambiguous |
| Partially satisfactory | Has separate port and DTOs but still leaks provider types, lacks clarity on timeout/idempotency, or lacks consumer tests |
| Satisfactory | Contract follows Checkout's needs, isolates provider types, defines error/status semantics, and tests core behavior |
| Good | Includes owner/version strategy, shared adapter contract tests, unknown outcome handling, and provider change simulation |
| Excellent | Minimal yet sufficient contract with consumer, compatibility, and observability evidence; clearly explains sync/async trade-offs |

## 14. Review Checklist Before Accepting a Contract

- [ ] The consumer and decisions to be made are described in business language.
- [ ] Every method/field in the contract has a concrete consumer use case.
- [ ] Request/result types contain no JPA entities, SDK DTOs, or unnecessary framework types.
- [ ] Provider-specific exceptions are mapped to the error contract.
- [ ] Success, rejection, pending, and unknown statuses are properly distinguished when needed.
- [ ] Idempotency and retry have clear semantics for operations with side effects.
- [ ] Sync/async is chosen based on outcome needs and consistency requirements.
- [ ] The port resides in the module needing the capability; the adapter depends on the port.
- [ ] Consumer tests do not lock down internal implementation details.
- [ ] Adapter tests verify mapping and can run across multiple implementations.
- [ ] An owner and contract change management approach exist.
- [ ] You can describe which files/modules will change if the provider changes implementation.

## 15. Conclusion

Designing consumer-driven contracts starts by asking what the consumer needs to do and what it needs to know to make decisions. From there, define minimal data, results, errors, timing semantics, and retry behavior; place the port on the consumer/application side; and keep entities, repositories, SDKs, and provider details inside the adapter.

A good contract is not a scaled-down replica of the provider's API. It is a commitment with an owner, clear semantics, and tests, sufficient for the consumer to do its job while the provider can evolve its implementation independently. When choosing between synchronous and asynchronous interaction, clarify when the caller needs the result and what consistency is acceptable. Validate the contract with consumer tests, adapter tests, and a provider-change scenario to prove the boundary truly reduces ripple effects.
