# Designing Small Contracts and Documenting Behavioral Assumptions

A short interface is not necessarily a clear contract. A method signature can show operation names and data types, yet often fails to state what the caller must guarantee, what the provider commits to, what failures can occur, when data is read, or whether the operation is safe to retry.

For example, a stock reservation method has the following signature:

~~~java
Reservation reserve(OrderId orderId, List<OrderLine> lines);
~~~

The signature fails to answer many critical questions: does calling it twice create two reservations; at what point is available stock checked; does the result expire; on a timeout, might the reservation already have been created; is an empty line list allowed; who is responsible for releasing the reservation; and how do out-of-stock failures differ from system errors?

If the consumer and provider interpret these details differently, both components may compile and run separately yet still collaborate incorrectly. Implicit dependencies cause changes on one side to spill over to the other and erode the benefits of loose coupling.

A **small contract** focuses on one capability the consumer genuinely needs, uses semantically meaningful data types, and avoids exposing internal structures. **Documenting behavioral assumptions** makes explicit the conditions and guarantees attached to that capability. A good contract is small enough to swap implementations independently, yet clear enough that different implementations can substitute for one another without forcing the consumer to change how it uses the contract.

This lesson presents how to find the right boundary, write a contract for a business operation, specify preconditions and postconditions, clarify errors and timing, verify substitutability, and adopt it incrementally in an existing system.

## 1. A Contract Consists of Signature and Behavior

A collaboration contract can be viewed as having four parts:

1. **Shape:** operation name, request, response, and data types.
2. **Usage conditions:** valid input data, access permissions, and required state.
3. **Guarantees:** outcomes, side effects, and invariants that the provider ensures.
4. **Operational semantics:** errors, timeouts, retries, idempotency, ordering, consistency, and lifecycle.

For example, the following interface only describes shape:

~~~java
public interface InventoryPort {
    ReservationResult reserve(ReserveStockCommand command);
}
~~~

The consumer does not yet know whether `reserve` holds stock immediately or only creates a request; how long the reservation stays valid; how duplicate commands are handled; or how network errors are represented.

A fuller contract specification might look like this:

| Component | Content to agree upon |
|---|---|
| Purpose | Reserve a quantity of stock for an order for a defined duration |
| Input | Reservation ID, Order ID, list of SKUs and quantities, idempotency key |
| Preconditions | Non-empty list; positive quantity per line; caller authorized to request stock reservation |
| Success | Returns reservation ID, expiration timestamp, and reserved lines |
| Business rejection | Out of stock, unsupported SKU, or invalid request |
| Indeterminate outcome | Timeout when it cannot be known whether the operation was recorded |
| Idempotency | Same key and same payload do not create a second reservation |
| Side effects | Available quantity decreases or is marked as reserved |
| Expiration | Reservation expires at the returned expiry timestamp |
| Ownership | Inventory owns the reservation and decides how it is released |
| Observability | Status can be queried by reservation ID or operation key |

This table exposes assumptions that signatures cannot express. Not every contract needs all rows; select those that affect how the consumer calls the operation and handles outcomes.

## 2. Start from the Consumer's Needs

Contracts should be designed from the job the consumer needs to accomplish. Do not start by copying the provider's classes or APIs.

Suppose Checkout needs to reserve stock before payment. Checkout needs to know:

- Whether the reservation request was approved.
- Which reservation ID was created.
- When the reservation expires.
- Whether out-of-stock can be reported to the user.
- Whether an indeterminate outcome requires reconciliation or retry.

Checkout does not need to know which table Inventory stores stock in, whether it uses Redis or a database, which repository classes exist, or how the stock allocation algorithm works.

A consumer-oriented contract:

~~~java
public interface StockReservation {
    ReservationResult reserve(ReserveStockCommand command);

    ReservationStatus findStatus(ReservationId reservationId);

    void release(
            ReservationId reservationId,
            ReleaseReason reason);
}
~~~

If the current use case does not need status lookup or release, do not add those operations simply because the provider happens to offer them. A small interface may contain only `reserve`; other capabilities can reside in separate ports if they have distinct consumers and lifecycles.

Ask:

- What job is the consumer trying to complete?
- What data does it need to decide the next step?
- Does it need to request an action or only read state?
- Which fields are merely provider details?
- When the provider changes implementation, what must the consumer keep unchanged?

A small contract does not mean a single-method interface in every situation. It means the methods in the contract serve one cohesive capability and share reasons to change.

## 3. Do Not Leak the Provider's Internal Model into the Contract

A common design mistake that creates tight coupling is exposing the provider's entity or DTO directly:

~~~java
public interface CheckoutInventory {
    InventoryReservationEntity reserve(
            OrderJpaEntity order);
}
~~~

The consumer must know JPA entities and Inventory's persistence model. If the provider changes schema, ORM, or reservation representation, the consumer must also change.

Replace it with dedicated contract types:

~~~java
public record RequestedStock(
        Sku sku,
        int quantity) {
}

public record ReserveStockCommand(
        ReservationId reservationId,
        OrderId orderId,
        List<RequestedStock> items,
        String idempotencyKey) {
}

public sealed interface ReservationResult {
    record Reserved(
            ReservationId reservationId,
            Instant expiresAt) implements ReservationResult {}

    record Rejected(
            ReservationRejection reason) implements ReservationResult {}

    record OutcomeUnknown(
            String operationKey) implements ReservationResult {}
}
~~~

Adapters translate between the contract and internal or external system models. The provider still owns its entities and persistence models; consumers depend only on the published types.

You do not need a mapping layer for every trivial case. However, when data types cross module or process boundaries, there must be a clear translation point to prevent leaking implementation details.

## 4. Name Contracts by Business Meaning

Generic names force readers to guess:

~~~java
Object execute(Map<String, Object> data);
~~~

Capability-oriented names express intent:

~~~java
ReservationResult reserve(ReserveStockCommand command);
~~~

Similarly:

- Use `AuthorizePayment` instead of `process`.
- Use `FindOrderSummary` instead of `getData`.
- Use `PublishOrderShipped` instead of `send`.
- Use `ReleaseReservation` instead of `update`.
- Use `CalculateShippingQuote` instead of `executeRule`.

Names should describe what the caller requests without exposing the provider's algorithm. Avoid technology-specific names like `RedisReservation` or `PartnerXOrderLookup` when those reflect a concrete implementation.

Request/result types should also carry semantics. If a field represents money, express currency and unit. If a value is an identifier, distinguish `OrderId` from `ReservationId`. If a result has multiple states, use a named type rather than an ambiguous boolean.

## 5. Specify Preconditions and Caller Responsibilities

A precondition is a condition that must hold before the provider performs the operation. Some conditions can be expressed through types and validation; others must be documented in specifications or schemas.

For stock reservation, preconditions might include:

- The request contains at least one line item.
- Each SKU has a valid format.
- Quantity is greater than 0.
- Order ID and Reservation ID are valid.
- The idempotency key is non-empty.
- The caller is authorized to request stock reservation for that order.
- The request is sent within the permitted business window.

Classify the conditions:

| Category | Example | Where checked |
|---|---|---|
| Structural | Non-null list with at least one element | Constructor/validation at boundary |
| Value domain | Positive quantity, valid SKU | Value object or provider |
| Access control | Caller permitted to act on order | Authentication/authorization boundary |
| Business state | Order is eligible for stock reservation | Owner of order state or workflow |
| Resource condition | Sufficient available stock exists | Inventory provider |

Do not push all validation onto the consumer. The provider must still validate inputs and protect invariants because requests can arrive from multiple consumers. The consumer is responsible for sending structurally valid requests and handling published outcomes.

Avoid overly broad preconditions such as "the caller must ensure all data is valid." Each condition should be concrete, testable, and clearly owned.

## 6. Specify Postconditions and Invariants

A postcondition is what the provider guarantees after the operation completes along a given result branch. An invariant is what must always remain true for the state the provider owns.

For `reserve`:

- If `Reserved` is returned, the reservation is recorded per Inventory policy.
- Each reserved line has a quantity not exceeding the requested quantity.
- Total reserved quantity does not make available stock negative.
- The reservation ID can be used to query status and release stock.
- The expiration time is clearly defined.
- If `Rejected` is returned, no new reservation is created by that operation.
- If `OutcomeUnknown` is returned, the consumer must not assume no side effect occurred.

Inventory must protect stock invariants itself. Workflows must not read the stock table and subtract quantities on Inventory's behalf.

A good postcondition can be verified by tests. If a description is vague, such as "the system handles it reasonably," rewrite it as observable state or outcomes.

## 7. Distinguish Business Outcomes, Technical Errors, and Indeterminate Outcomes

Do not collapse every situation into `null`, `false`, or one generic exception.

For reservations, you can distinguish:

~~~java
public sealed interface ReservationResult {
    record Reserved(
            ReservationId id,
            Instant expiresAt) implements ReservationResult {}

    record Rejected(
            ReservationRejection reason) implements ReservationResult {}

    record OutcomeUnknown(
            String operationKey) implements ReservationResult {}
}
~~~

Meaning:

- `Reserved`: the provider confirmed the operation succeeded.
- `Rejected`: the provider confirmed it could not execute per business rules.
- `OutcomeUnknown`: the caller cannot tell whether the operation was recorded, typically due to timeout or connection loss after sending the request.

Technical errors such as misconfiguration or programming bugs can be represented by exceptions according to application policy. The contract must state which exceptions can occur and what the consumer should do.

Do not turn a timeout into `Rejected` if the provider might already have created the reservation. Doing so can cause the workflow to ignore a real reservation or issue duplicate operations. Indeterminate outcomes require lookup or retry using the same idempotency key.

## 8. Specify Idempotency and Retries

Idempotency is the guarantee that repeating the same logical request does not produce unintended additional side effects.

A contract must state clearly:

- Is the operation idempotent?
- Does the caller generate the key or does the provider issue it?
- How long is the key retained?
- How is the same key with a different payload handled?
- Does a retry return the previous result or re-execute?
- Can the consumer query status using the key?

For example, the same reservation ID and idempotency key with the same request can return the same reservation. If that key is sent with a different item list, the provider should reject it due to payload mismatch.

~~~java
ReservationResult first = inventory.reserve(command);
ReservationResult retry = inventory.reserve(command);

assertEquals(first, retry);
~~~

This illustrates the test idea; the concrete contract must define what counts as the same request and the key retention window. Do not assume every operation is naturally idempotent. For instance, a command to send an email or record a new transaction may produce side effects each time unless deduplication exists.

Retry policies must also distinguish retryable errors, non-retryable business failures, and indeterminate outcomes needing reconciliation. Do not place arbitrary retries in the consumer, adapter, and HTTP client simultaneously, as that multiplies call volume.

## 9. Clarify Time, Freshness, and Expiration

A contract should state what point in time data reflects and how long it remains valid.

For reservations:

- Is `expiresAt` an absolute timestamp or a duration from creation?
- Are expired reservations released automatically or via a job?
- Can the consumer use a reservation after expiration?
- Which clock is the authoritative source?
- If a response arrives late, how should the consumer handle it?
- Can a reservation be extended?

Use `Instant` for absolute timestamps and `Duration` for time intervals. Do not use unnamed integers where units can be misinterpreted.

Example:

~~~java
public record Reservation(
        ReservationId id,
        Instant createdAt,
        Instant expiresAt) {
}
~~~

If the consumer needs the latest state, provide a dedicated query contract. If the consumer needs a snapshot at operation time, return snapshot data in the result. Do not leave consumers guessing that a returned object always reflects current live state.

## 10. Specify Consistency and Observation Ordering

Two components may understand differently when data becomes visible.

Questions that must be answered:

- After `reserve` returns `Reserved`, does querying status see the reservation immediately?
- Is an event emitted before or after transaction commit?
- Can consumers receive duplicate or out-of-order events?
- Is there lag between the write model and the read model?
- Does a query return a consistent snapshot or data from mixed timestamps?
- If eventual consistency applies, what is the expected convergence window?

Example contract:

| Guarantee | Description |
|---|---|
| Write visibility | When `reserve` returns `Reserved`, the reservation is already committed in Inventory |
| Read visibility | Status queries may lag up to the published SLA when served from a read replica |
| Event order | Events for the same reservation carry a sequence/version so consumers can detect ordering |
| Duplicate delivery | Consumers must process events by event ID idempotently |
| Failure | If commit cannot be guaranteed, the provider does not return `Reserved` |

You do not need to promise strong consistency if the system cannot provide it. What matters is accurately describing the consistency level consumers can rely on.

## 11. Specify Concurrency and Data Ownership

Contracts also need to clarify how concurrent requests on the same resource are handled.

For example, two checkouts simultaneously request the last unit of a SKU. Inventory must guarantee reservations never exceed stock. Consumers cannot protect this invariant themselves by reading stock first and calling `reserve` afterward, because another request may arrive in between.

The provider must perform checks and record reservations using an atomic mechanism suited to its storage. The contract should describe possible outcomes: one request succeeds, while the other is rejected or receives a pending status.

Questions to document:

- Are concurrent requests supported?
- Is the same reservation ID treated as one operation or two?
- If two requests update the same version, does one fail with a conflict?
- Does the provider guarantee ordering per key?
- Is the consumer allowed to retain mutable objects after the call returns?

Do not put internal locking or transaction mechanisms into the contract if consumers do not need to know them. Describe observable guarantees instead, such as "no two active reservations exceed total available quantity."

## 12. Specify Side Effects and Ownership

An operation may do more than produce its return value. Publish side effects that affect consumers:

- Does it create or update data?
- Does it emit events?
- Does it call external providers?
- Does it deduct quota or charge fees?
- Does it hold resources until expiration?
- Can it leave state requiring compensation?

At the same time, identify owners:

- Inventory owns `Reservation` and decides its state.
- Checkout owns progress of the checkout workflow.
- Order owns `Order` state and invariants.
- Payment owns payment transaction state.

Workflows can request releasing a reservation, but must not modify the reservation table directly. Consumers may receive a `ReservationId`, but must not treat it as ownership of the internal object.

If side effects require compensation, the contract must describe the compensating action and its possible outcomes. Compensation is a separate business action; it can also fail or have an indeterminate outcome.

## 13. Keep Contracts Small Without Creating Chatty APIs

An overly broad contract couples consumers to too many details. Yet an overly granular contract can force consumers into many round trips to accomplish a simple goal.

Overly chatty example:

~~~java
ReservationId createReservation(OrderId orderId);
void addReservationItem(ReservationId id, Sku sku, int quantity);
void addReservationItem(ReservationId id, Sku sku, int quantity);
void activateReservation(ReservationId id);
~~~

Consumers must know the call sequence and may leave half-finished reservations if one step fails.

If the business operation is reserving the full item list as one action, provide a meaningful command:

~~~java
ReservationResult reserve(ReserveStockCommand command);
~~~

Conversely, do not create an `InventoryService` interface with dozens of unrelated methods like `reserve`, `updateCatalog`, `calculateTax`, `createShipment`, and `exportReport`. Split by capability and owner.

A small contract is cohesive, not necessarily minimal in method count. One operation may carry multiple fields because together they express one business request. Do not split requests into tiny calls if doing so leaks internal sequencing or creates hard-to-recover intermediate states.

## 14. Write Testable Behavioral Contracts

Behavioral descriptions should be turned into tests. For example, the contract for `reserve` covers these scenarios:

| Scenario | Input | Expected outcome |
|---|---|---|
| Sufficient stock | Valid request, sufficient available stock | `Reserved` with ID and `expiresAt` |
| Insufficient stock | Valid request, insufficient available stock | `Rejected` with out-of-stock reason |
| Empty request | No items | Validation failure per contract |
| Invalid quantity | Quantity zero or negative | Validation failure |
| Resend same key | Same key and payload | Returns same result, creates no new reservation |
| Same key, different payload | Old key with different quantities | Conflict/rejection |
| Timeout after send | Unknown whether provider committed | `OutcomeUnknown` or error with equivalent semantics |
| Two concurrent requests | Same last SKU unit | Does not over-allocate stock |
| Release twice | Same reservation and reason | Idempotent outcome per contract |
| Expired reservation | Query after `expiresAt` | Expired status per policy |

You can create shared contract tests for all implementations:

~~~java
abstract class StockReservationContractTest {
    protected abstract StockReservation createPort();

    @Test
    void reservationHasValidExpiry() {
        ReservationResult result =
                createPort().reserve(validCommand());

        ReservationResult.Reserved reserved =
                assertInstanceOf(
                        ReservationResult.Reserved.class,
                        result);

        assertTrue(reserved.expiresAt().isAfter(Instant.now()));
    }

    @Test
    void repeatedCommandDoesNotCreateAnotherReservation() {
        StockReservation port = createPort();
        ReserveStockCommand command = validCommand();

        ReservationResult first = port.reserve(command);
        ReservationResult second = port.reserve(command);

        assertEquals(first, second);
    }
}
~~~

Real tests should fix the clock or use clock injection to avoid depending on execution time. For adapter contract tests, provide appropriate fixtures and environments. Do not run concurrency or integration tests against production databases.

Contract tests detect implementations that violate shared guarantees. They do not replace dedicated tests for adapter mapping, timeouts, transactions, or protocols.

## 15. Distinguish Guarantees, Assumptions, and Policies

The word "assumption" is easily used ambiguously. When writing contracts, distinguish:

- **Caller obligation:** what the caller must do, such as supplying a stable idempotency key on retry.
- **Provider guarantee:** what the provider commits to, such as not creating duplicate reservations for the same key and payload.
- **Environmental assumption:** what the system assumes about the environment, such as clocks synchronized within a defined bound.
- **Business policy:** product-level business decisions that may change, such as a 15-minute reservation hold duration.
- **Operational target:** operational goals, such as p95 response under 300 ms; this is not a hard guarantee unless defined as an SLA.

You can record them in the contract as follows:

| Category | Content | How verified/monitored |
|---|---|---|
| Caller obligation | Retries use the same operation key and payload | Consumer unit/contract tests |
| Provider guarantee | No duplicate reservations created for same key | Contract tests and database integration |
| Environmental assumption | Clock skew does not exceed operationally accepted threshold | Monitoring and infrastructure |
| Business policy | Default reservation duration is 15 minutes | Policy unit tests and config |
| Operational target | Target p95 latency 300 ms | Metrics and load tests |

Do not write an assumption as if it were a guarantee. If a consumer relies on a condition to work properly, identify who is responsible for maintaining it. If there is no owner, that is a risk to address.

## 16. Managing Versions and Contract Changes

Even a clear contract can evolve. Classify changes by consumer impact:

| Change | Risk | Approach |
|---|---|---|
| Add optional field | Likely compatible if parsers ignore unknown fields | Check schema compatibility |
| Add enum value | Old consumers may fail to handle it | Provide clear unknown/fallback branch |
| Rename field | Usually breaks consumers | Version or alias/deprecation window |
| Change unit | Can cause severe business errors | New field/version and migration |
| Change timeout semantics | Consumers may retry incorrectly | Publish behavioral change and test |
| Change idempotency guarantee | Can cause duplicate side effects | Treat as breaking change |
| Remove operation | Active consumers will fail | Deprecation and removal plan |

For distributed APIs or events, schema versioning and compatibility policies are required. For internal interfaces within one codebase, compile-time checks catch many structural changes, but not semantic changes. Contract tests and consumer reviews remain necessary.

Do not version every minor change. Version when consumers need concurrent support for old/new contracts or when changes are incompatible. For compatible changes, extend the contract under clear rules and test old consumers.

## 17. Complete Example: Stock Reservation Contract

A fairly complete contract can be described as follows.

~~~java
public interface StockReservation {
    ReservationResult reserve(ReserveStockCommand command);

    ReservationStatus status(ReservationId reservationId);

    ReleaseResult release(
            ReservationId reservationId,
            ReleaseReason reason);
}
~~~

**Purpose:** reserve stock quantities for an order during the reservation window.

**Caller obligations:**

- Send at least one line item.
- Each quantity must be a positive integer.
- Send a stable reservation ID and idempotency key for a logical operation.
- Do not use an expired reservation to proceed with payment.

**Provider guarantees:**

- Never reserve beyond available stock.
- Same key and same payload do not create duplicate reservations.
- Returns reservation ID and `expiresAt` upon success.
- Rejects invalid or out-of-stock requests using defined business outcomes.
- Does not return `Reserved` before reservation state is persisted per published guarantees.

**Failure semantics:**

- `Rejected` indicates a deterministic business failure.
- `OutcomeUnknown` indicates it is unknown whether the operation committed.
- Technical errors are mapped according to the published error list or exceptions.
- Consumers use the same key to retry or query status before creating a new operation.

**Ownership:**

- Inventory owns reservation, expiry, and release.
- Checkout owns progress of the checkout flow.
- Order owns order state.
- No consumer modifies Inventory's persistence model directly.

**Testing:**

- Unit tests for policy and validation.
- Contract tests for idempotency, expiry, and result semantics.
- Integration tests for transactions and concurrent reservations.
- Adapter tests for databases or external providers.

This description is sufficient for two different implementations to satisfy the contract without consumers needing to know which implementation is active.

## 18. Process for Adopting Small Contracts in an Existing System

When an existing dependency has a broad interface or implicit behavior, transition step by step:

1. **Pick one concrete consumer:** start from a single use case depending on the provider.
2. **Observe usage:** find called methods, read fields, side effects, and errors handled by the consumer.
3. **Classify ownership:** identify which data and invariants belong to the provider versus the consumer.
4. **Express the capability:** describe one action or query the consumer needs.
5. **Design request/result:** use semantic types containing only necessary data.
6. **Document behavioral assumptions:** preconditions, postconditions, failures, timeouts, idempotency, consistency, ordering, and lifecycle where relevant.
7. **Extract an adapter:** translate between the contract and internal/external models at the boundary.
8. **Add intentional fakes or stubs:** test consumer logic without infrastructure dependencies.
9. **Write contract tests:** verify implementations uphold shared guarantees.
10. **Verify integration:** verify real database, HTTP, broker, transaction, or serialization behavior.
11. **Switch the consumer:** replace the old dependency with the new port while preserving committed behavior.
12. **Remove the old API:** only after all callers have migrated and an appropriate compatibility path has run.
13. **Monitor after the change:** observe contract errors, affected consumer count, and co-change history.

Do not split dozens of interfaces upfront before understanding how they are used. A small contract should emerge from a real need with identified consumers.

## 19. Common Mistakes

- **Writing only signatures without behavioral descriptions:** callers must still guess timeouts, retries, and side effects.
- **Designing around the provider:** contracts include implementation class names, DTOs, or SDK types.
- **Overly broad interfaces:** consumers depend on unrelated capabilities.
- **Overly small and chatty interfaces:** one use case requires multiple calls and intermediate states.
- **Not distinguishing business failures from technical errors:** callers handle them wrongly or retry unsafely.
- **Treating timeouts as definite failures:** side effects may already have occurred.
- **Omitting idempotency:** retries can create duplicate operations.
- **Omitting timing and freshness:** consumers misunderstand data age or expiration.
- **Omitting consistency:** consumers assume read-after-write is always immediately up to date.
- **Calling assumptions guarantees:** no owner is accountable for upholding the condition.
- **Putting all implementation details into the contract:** makes the contract hard to evolve.
- **Not testing behavioral contracts:** adapters compile identically yet behave differently.
- **Over-versioning:** creates maintenance overhead without real compatibility needs.
- **No deprecation plan:** old consumers break when providers change.

## 20. Contract Design Checklist

- [ ] Specific consumer and capability are identified.
- [ ] Port name expresses business need, uncoupled from providers.
- [ ] Requests and results have clear types, names, and units.
- [ ] Contract does not leak internal entities, schemas, or SDKs.
- [ ] Methods have clear preconditions and validation.
- [ ] Postconditions and invariants are observable.
- [ ] Success, rejection, technical error, and unknown outcome are distinguished.
- [ ] Idempotency, retry, and deduplication are documented when side effects exist.
- [ ] Timeout, expiry, freshness, and clock semantics are clearly noted where relevant.
- [ ] Consistency, ordering, and concurrency guarantees are published.
- [ ] Side effects, ownership, and lifecycle are defined.
- [ ] Caller obligations, provider guarantees, environmental assumptions, and business policies are kept distinct.
- [ ] Contract tests exist for shared behavior.
- [ ] Integration tests exist for infrastructure-dependent guarantees.
- [ ] Versioning and deprecation reflect real compatibility needs.
- [ ] Contract is cohesive without forcing callers through fragmented steps.
- [ ] A plan exists to migrate consumers and retire the old contract.

Designing small contracts and documenting behavioral assumptions enables components to collaborate on understandable and verifiable commitments. Signatures specify data and operations; behavioral contracts clarify conditions, outcomes, errors, timing, side effects, and each party's responsibilities. When ports reflect consumer needs, adapters contain implementation details, and guarantees are verified by appropriate tests, systems can swap implementations with fewer ripple effects while keeping behavior consistent.
