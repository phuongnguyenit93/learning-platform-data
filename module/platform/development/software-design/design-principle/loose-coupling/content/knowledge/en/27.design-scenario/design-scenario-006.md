# Resolving Two Components Calling Each Other and Jointly Owning a Workflow

When a business workflow spans two components, an initial implementation often lets each side call the other directly. The Order component calls Inventory to reserve stock; Inventory in turn calls Order to update status; when payment fails, Order calls back into Inventory to release stock. This flow can work in the happy path, yet it creates a bidirectional dependency and splits orchestration responsibility in two.

The problem goes beyond an import cycle or two back-and-forth calls. Both components end up jointly deciding step ordering, intermediate states, error handling, and workflow completion. A change on one side can force the other side to change as well. When a call fails or the application stops mid-flight, it is hard to tell which side is responsible for resuming, retrying, or compensating.

The fix is to clarify two distinct kinds of ownership:

- Each component owns its local data and rules. Order decides valid order states; Inventory decides how much stock can be reserved and how reservations are released.
- A workflow or process manager owns the sequence of the cross-component process. It dispatches commands, records results, persists progress, and decides the next step according to published contracts.

As a result, the two components do not need to call each other directly to complete a shared workflow. They can still change internal implementations, while the workflow orchestrates through small, semantically clear ports.

This lesson uses an ordering, inventory reservation, and payment workflow to identify bidirectional call cycles, decide where orchestration belongs, design durable workflows, handle failures, and test boundaries. The goal is to reduce unnecessary coupling while protecting genuine business ownership.

## 1. Scenario: Order and Inventory calling each other

Suppose an application has two components:

- The Order component manages the `Order` aggregate, order status, customer info, and confirm/cancel rules.
- The Inventory component manages `StockItem`, `Reservation`, available stock, and reserve/release rules.

The ordering workflow must execute:

1. Create the order in an awaiting-reservation state.
2. Ask Inventory to reserve the items.
3. If reservation succeeds, proceed to payment.
4. If payment is approved, confirm the order.
5. If payment is declined, cancel the order and release the reservation.
6. If any step has an unknown outcome, continue reconciliation or retry safely.

An implementation that easily emerges is:

~~~java
final class OrderApplicationService {
    private final InventoryApplicationService inventory;
    private final PaymentGateway payment;

    OrderId place(PlaceOrderCommand command) {
        Order order = createPendingOrder(command);

        Reservation reservation =
                inventory.reserveFor(order);

        order.markInventoryReserved(reservation.id());

        PaymentResult result = payment.authorize(order);

        if (result.approved()) {
            order.confirmPayment(result.reference());
            return order.id();
        }

        inventory.release(reservation.id());
        order.cancel("Payment declined");
        return order.id();
    }
}
~~~

On the Inventory side, to update the order directly after reserving stock, code might look like:

~~~java
final class InventoryApplicationService {
    private final OrderApplicationService orders;
    private final ReservationRepository reservations;

    Reservation reserveFor(Order order) {
        Reservation reservation =
                reserveStock(order.lines());

        reservations.save(reservation);
        orders.markInventoryReserved(
                order.id(),
                reservation.id());

        return reservation;
    }
}
~~~

This is a direct call cycle:

~~~mermaid
flowchart LR
    O[OrderApplicationService] --> I[InventoryApplicationService]
    I --> O
    O --> P[PaymentGateway]
~~~

This cycle creates multiple issues:

- Order knows how to call Inventory's API; Inventory in turn knows Order's internal API.
- Calling reserve triggers a callback updating Order, making side effects hard for callers to predict.
- If Order changes state before Inventory finishes, the two sides can observe inconsistent states.
- If the callback fails after the reservation is saved, stock is reserved while the order has not recorded it.
- If payment fails and release also errors out, the workflow stalls in an unclear state.
- Tests for each component must instantiate the other component, pulling unit tests into a dependency web.
- Changing step order can force both modules to be edited and deployed simultaneously.

A call cycle is not always an architectural error. It can be reasonable within a small object graph or a domain model with a single owner. However, when two components have separate data boundaries and lifecycles, bidirectional calls usually signal that orchestration ownership is misplaced.

## 2. Distinguish data ownership from workflow orchestration

Avoid two extremes:

- Letting each component call the other and jointly steer the whole workflow.
- Moving all rules from both components into a central service that knows every internal detail.

Good design divides responsibilities by the questions each component has authority to answer.

| Responsibility | Appropriate owner | Example |
|---|---|---|
| Order status and invariants | Order component | An order can be confirmed only when conditions are met |
| Stock levels and reservations | Inventory component | Never reserve more than available stock |
| Payment verification rules | Payment component/provider adapter | Translate partner responses into internal payment outcomes |
| Ordering step sequence | Checkout workflow/process manager | Reserve stock first, authorize payment second |
| Progress of a workflow run | Process store/workflow owner | Awaiting reservation, awaiting payment, or needs compensation |
| Retry and timeout policy | Workflow or adapter per error type | Retry idempotent operations with the same key |
| Local business decisions | Component owning the rule | Order refuses transition from Cancelled to Confirmed |

The workflow can decide that stock must be reserved before payment. Yet it must not directly update inventory tables or mutate internal fields of `Order`. It asks each owner to perform a named action, then uses the result to decide the next step.

A helpful rule of thumb:

- A business component owns its state and invariants.
- A workflow owns progress across multiple components.
- An adapter owns communication details with external technology or systems.

## 3. Spot signs that a workflow is split in two

When reviewing a system, look for these signs:

**Callbacks within the same use case.** A calls B; B calls back into A to report a result or trigger the next step. Check whether that callback is part of a shared workflow or a genuinely independent event.

**APIs accepting another component's context.** Inventory exposes a method taking the whole `Order` entity, or Order passes its own repository to Inventory. That indicates blurred boundaries.

**Hidden side effects.** A `reserve` method sounds like it only reserves stock, yet it also mutates order status. Callers cannot see everything that will change.

**Duplicated intermediate state.** Order stores a reserving-stock state, Inventory stores a reservation state, yet no owner tracks overall progress or how to resolve state divergence.

**Tests must initialize both services.** To test a minor Order rule, the test must construct Inventory; to test reservation, the test must construct Order.

**Small changes require editing both modules.** For instance, adding an address-check step causes Order to add a callback to Inventory, and Inventory to add a return call for confirmation.

**Mid-flow failure has no clear resumption point.** After a timeout or process restart, nobody knows which operation to re-run, which idempotency key to reuse, or whether compensation is needed.

These signs warrant investigating ownership and workflow structure. Do not decide to split services based merely on call counts.

## 4. Choose where orchestration lives: application service or process manager?

Not every workflow needs a dedicated workflow engine or process manager.

| Workflow characteristic | Typically suitable structure |
|---|---|
| One component executes all rules in a local transaction | That component's application service |
| A short use case calling two ports without needing persisted progress after the request | Simple application service/orchestrator |
| A workflow with multiple steps, retries, timeouts, or spanning multiple requests | Process manager with durably persisted state |
| A workflow spanning independent services requiring compensation | Saga/process manager |
| Two data groups actually belong to the same domain and change synchronously | Consider merging into one component/bounded context |
| A component only needs to know an event happened without blocking | Event-driven notification |

An application service fits short, synchronous workflows completable in a single call. A process manager fits workflows with their own lifecycle: needing recovery after restarts, waiting on asynchronous replies, bounded retries, or compensation.

Do not introduce a process manager just to forward a call from class A to class C without independent orchestration responsibility. An empty intermediary merely renames the dependency cycle without solving ownership.

## 5. Define ports around workflow needs

The workflow needs to ask each component to perform an action and receive a meaningful outcome. For example:

~~~java
public interface OrderCommands {
    OrderId open(PlaceOrderCommand command);

    void markReadyForPayment(
            OrderId orderId,
            ReservationId reservationId);

    void confirmPayment(
            OrderId orderId,
            PaymentReference paymentReference);

    void cancel(
            OrderId orderId,
            CancellationReason reason);
}

public interface InventoryCommands {
    ReservationResult reserve(
            ReserveStockCommand command);

    void release(
            ReservationId reservationId,
            ReleaseReason reason);
}

public interface PaymentCommands {
    PaymentResult authorize(
            AuthorizePaymentCommand command);
}
~~~

Request and result types should express exactly what the workflow needs:

~~~java
public record ReserveStockCommand(
        ReservationId reservationId,
        OrderId orderId,
        List<RequestedItem> items,
        String idempotencyKey) {
}

public sealed interface ReservationResult {
    record Reserved(ReservationId id)
            implements ReservationResult {}

    record Rejected(ReservationRejection reason)
            implements ReservationResult {}

    record OutcomeUnknown()
            implements ReservationResult {}
}
~~~

The port does not accept the entire `Order` aggregate. The workflow only passes the data Inventory needs to perform the reservation. Inventory does not need to import the `Order` entity or call `OrderApplicationService`.

Similarly, `OrderCommands` does not return the entire `Inventory` aggregate. It only takes `ReservationId` and the information required to update the order's state.

These ports can be internal interfaces inside the same application or API/message contracts between services. Implementation differs, yet the principle stays identical: contracts are defined around consumer needs without exposing provider internals.

## 6. Place sequencing in a workflow owner

A simple application orchestrator can coordinate the steps:

~~~java
public final class PlaceOrderWorkflow {
    private final OrderCommands orders;
    private final InventoryCommands inventory;
    private final PaymentCommands payments;

    public PlaceOrderWorkflow(
            OrderCommands orders,
            InventoryCommands inventory,
            PaymentCommands payments) {
        this.orders = orders;
        this.inventory = inventory;
        this.payments = payments;
    }

    public CheckoutResult place(PlaceOrderCommand command) {
        OrderId orderId = orders.open(command);

        ReservationId reservationId =
                ReservationId.forOrder(orderId);

        ReservationResult reservation =
                inventory.reserve(
                        new ReserveStockCommand(
                                reservationId,
                                orderId,
                                command.items(),
                                "reserve-" + orderId.value()));

        if (reservation instanceof ReservationResult.Rejected) {
            orders.cancel(
                    orderId,
                    CancellationReason.OUT_OF_STOCK);
            return CheckoutResult.rejected(orderId);
        }

        if (reservation instanceof ReservationResult.OutcomeUnknown) {
            return CheckoutResult.pending(orderId);
        }

        orders.markReadyForPayment(orderId, reservationId);

        PaymentResult payment =
                payments.authorize(
                        AuthorizePaymentCommand.from(command, orderId));

        if (payment instanceof PaymentResult.Approved approved) {
            orders.confirmPayment(orderId, approved.reference());
            return CheckoutResult.confirmed(orderId);
        }

        if (payment instanceof PaymentResult.Declined) {
            inventory.release(
                    reservationId,
                    ReleaseReason.PAYMENT_DECLINED);
            orders.cancel(
                    orderId,
                    CancellationReason.PAYMENT_DECLINED);
            return CheckoutResult.rejected(orderId);
        }

        return CheckoutResult.pending(orderId);
    }
}
~~~

This snippet demonstrates responsibility separation; a production implementation must add progress persistence, idempotency, and per-step error handling. The key point is that Order and Inventory never call each other directly. The workflow is the single place that knows the sequence.

The workflow must not mutate internal component data directly. It calls `OrderCommands` so Order validates its own state transitions; it calls `InventoryCommands` so Inventory validates stock and reservations. Each owner keeps guarding its own invariants.

## 7. Distinguish confirmed failures from unknown outcomes

A critical mistake in multi-component workflows is treating every exception or timeout as a definite failure.

For instance, Inventory receives a reserve command and saves the reservation, yet the response is lost on the network. The caller times out. If the workflow concludes the reservation failed and creates a new reservation with a different key, stock may be reserved twice.

At least three outcome categories must be distinguished:

- **Confirmed success:** the provider returned a reservation/payment reference.
- **Confirmed failure:** the provider confirmed it could not execute, such as out-of-stock or declined.
- **Unknown outcome:** a timeout or connection drop leaves the caller unsure whether the operation executed.

Unknown outcomes require reconciliation or idempotent retries using the exact same operation key. Never automatically run compensation without knowing whether the initial side effect actually occurred.

For example:

~~~java
sealed interface PaymentResult {
    record Approved(PaymentReference reference)
            implements PaymentResult {}

    record Declined(DeclineReason reason)
            implements PaymentResult {}

    record OutcomeUnknown(String operationKey)
            implements PaymentResult {}
}
~~~

The workflow only enters the compensation branch when there is evidence that an operation failed or succeeded in a confirmed state.

## 8. Persist progress for long-running workflows

A workflow storing state only in memory can lose progress when a process restarts. For long-running workflows, progress must be persisted durably.

A state model might be:

~~~java
enum CheckoutState {
    STARTED,
    ORDER_OPENED,
    INVENTORY_PENDING,
    INVENTORY_RESERVED,
    PAYMENT_PENDING,
    PAYMENT_AUTHORIZED,
    COMPENSATION_PENDING,
    COMPLETED,
    REJECTED,
    MANUAL_REVIEW
}
~~~

Process record:

~~~java
public record CheckoutProcess(
        ProcessId id,
        OrderId orderId,
        CheckoutState state,
        ReservationId reservationId,
        PaymentReference paymentReference,
        int attempt,
        Instant updatedAt,
        long version) {
}
~~~

The process store can provide:

~~~java
public interface CheckoutProcessStore {
    Optional<CheckoutProcess> find(ProcessId id);

    void save(CheckoutProcess process);

    boolean updateIfVersionMatches(
            CheckoutProcess process,
            long expectedVersion);
}
~~~

`version` supports optimistic locking to prevent two workers from advancing the same process concurrently and overwriting each other's state.

You do not need to store full component payloads or entities inside the process record. Store only identifiers, state, operation keys, results needed to continue, and minimal data per storage policy.

## 9. Use a state machine to govern transitions

A workflow with multiple branches should explicitly model valid states and transitions. For example:

~~~mermaid
stateDiagram-v2
    [*] --> Started
    Started --> InventoryPending
    InventoryPending --> InventoryReserved
    InventoryPending --> Rejected: Out of stock
    InventoryPending --> ManualReview: Unknown outcome
    InventoryReserved --> PaymentPending
    PaymentPending --> PaymentAuthorized
    PaymentPending --> CompensationPending: Declined
    PaymentPending --> ManualReview: Unknown outcome
    PaymentAuthorized --> Completed
    CompensationPending --> Rejected: Release confirmed
    CompensationPending --> ManualReview: Release unresolved
    Rejected --> [*]
    Completed --> [*]
    ManualReview --> [*]
~~~

A state machine ensures:

- Payment never runs before reservation is confirmed.
- An order is never confirmed twice.
- A reservation that was never created is never released.
- The system knows which step to retry after a restart.
- Terminal states are distinguished from states requiring intervention.
- Tests can target every individual transition.

Every state-changing command must check the current state. For example, Order must reject `markReadyForPayment` if the order has already been cancelled. The workflow issues commands, yet Order remains the guardian of local invariants.

## 10. Compensate when a workflow cannot complete

In a local database transaction, rollback reverts uncommitted changes. However, workflows spanning multiple services or external systems share no single ACID transaction.

If Inventory reserved stock and Payment is declined, the workflow must ask Inventory to release the reservation. This is **compensation**. It is a new business action, not a physical rollback of the previous transaction.

Some action pairs:

| Completed action | Compensation that may be needed |
|---|---|
| Open order | Cancel order or mark incomplete |
| Reserve inventory | Release reservation |
| Authorize payment | Void authorization |
| Capture payment | Refund per policy |
| Schedule delivery | Cancel schedule if still permitted |

Compensation does not always restore the exact initial state. For example, a sent email cannot be unsent; a refund may take time to settle. The workflow must model realistic outcomes and final states.

If compensation fails, do not swallow the exception and mark the workflow complete. Persist `COMPENSATION_PENDING`, retry per policy, and move to `MANUAL_REVIEW` when limits are exceeded.

## 11. Idempotency makes retries safe

A step may be dispatched multiple times due to timeouts, message redelivery, or worker restarts. To prevent duplicate side effects, each operation can use a stable idempotency key.

For example:

- Reserve key: `reserve-{orderId}`
- Payment key: `authorize-{orderId}`
- Release key: `release-{reservationId}`

Keys must be derived from a stable identifier of a business operation, never regenerated on each retry.

Providers need to persist results keyed by idempotency key or implement duplicate detection. If the same key is sent again with a different payload, reject it or handle it per explicit rules; never silently run a new operation.

Workflows must distinguish retrying the same operation from starting a new checkout attempt. Reuse the same key for retries within one process; allocate a new process/order ID for a fresh business request.

## 12. Do not hold transactions open across network calls

A common mistake is wrapping the entire workflow in one long database transaction:

~~~java
@Transactional
public CheckoutResult place(PlaceOrderCommand command) {
    OrderId orderId = orders.open(command);
    ReservationResult result = inventory.reserve(...);
    PaymentResult payment = payments.authorize(...);
    // ...
}
~~~

If Inventory or Payment takes several seconds, the transaction holds connections and locks throughout the wait. If a provider times out, the database transaction may roll back while external side effects have already committed.

Split each step into short local transactions:

1. Record the process state or command to execute.
2. Call the external adapter outside any long database transaction.
3. Receive the outcome.
4. In a short transaction, update process state and outbox/events if needed.
5. Proceed to the next step.

For asynchronous workflows, an outbox records process state and outgoing messages in the same local transaction. A dispatcher publishes messages after commit; consumers handle them idempotently.

There is no global transaction across services. Design for eventual consistency and observable intermediate states.

## 13. Choose orchestration or choreography

There are two common ways to coordinate multiple components:

**Orchestration:** a workflow owner dispatches commands and decides the next step based on outcomes. This makes sequence, state, and compensation for a specific workflow easy to inspect.

**Choreography:** a component publishes events after local state changes; other components subscribe and react. No single coordinator directly drives every step.

| Criterion | Orchestration | Choreography |
|---|---|---|
| Who decides the next step | Workflow/process manager | Consumers reacting to events |
| Progress tracking | Centralized in process state | Must be aggregated across multiple events/consumers |
| Dependencies | Workflow knows relevant ports/commands | Consumers know event contracts |
| Debugging | Inspectable via process state machine | Requires correlation IDs and traces across handlers |
| Best suited for | Workflows with clear ordering and compensation | Independent reactions needing minimal central coordination |
| Risk | Coordinator bloats | Business flow becomes scattered and hard to see |

Do not use events merely to disguise a synchronous return-call cycle. If A emits an event, B handles it and then calls A's API to continue the same workflow, the coordination cycle still exists even without a direct call stack.

When reactions are independent, events reduce temporal coupling. When precise coordination of a stateful workflow is needed, a process manager is typically easier to control.

## 14. When should two components be merged?

Not every call cycle should be resolved by adding an orchestrator. Sometimes two components actually share one responsibility, and splitting them creates an artificial boundary.

Consider merging or reorganizing when:

- The two components always change together.
- They require the same transaction to guard an indivisible invariant.
- Each side frequently accesses the other's internal data.
- APIs between them merely forward calls without creating meaningful abstractions.
- Two teams cannot release independently because tiny changes always require coordination.
- There is no clear domain, ownership, scaling, or security reason to maintain the boundary.

Conversely, keep them separate and use a workflow when:

- Each component owns distinct data and invariants.
- They can be deployed or have implementations swapped independently.
- The workflow coordinates multiple capabilities without sharing a database.
- Individual steps can fail, retry, or require separate compensation.
- Progress must be tracked across multiple requests or services.

Merging components is not a failure of loose coupling. Good boundaries reflect true ownership and reasons to change, not maximizing the number of classes or modules.

## 15. Test the workflow and each component independently

After extracting the workflow, each responsibility can be tested at the right layer.

**Order component unit tests** verify valid state transitions, such as refusing to confirm a cancelled order.

**Inventory component unit tests** verify reservations do not exceed available stock, releases affect only the targeted reservation, and duplicate requests do not double-reserve.

**Workflow unit tests** use fakes for `OrderCommands`, `InventoryCommands`, `PaymentCommands`, and `ProcessStore`. They verify step ordering, branching, and process state without a database or network.

**Adapter integration tests** verify SQL, HTTP, brokers, and mappings against real technologies or test servers.

**Contract tests** verify implementations conform to the same port semantics.

Example unit test for the payment-declined branch:

~~~java
@Test
void releasesReservationWhenPaymentIsDeclined() {
    FakeOrderCommands orders = new FakeOrderCommands();
    FakeInventoryCommands inventory =
            FakeInventoryCommands.reserved("RES-10");
    FakePaymentCommands payments =
            FakePaymentCommands.declined();
    FakeCheckoutProcessStore processes =
            new FakeCheckoutProcessStore();

    PlaceOrderWorkflow workflow =
            new PlaceOrderWorkflow(
                    orders,
                    inventory,
                    payments,
                    processes);

    CheckoutResult result = workflow.place(sampleCommand());

    assertTrue(inventory.wasReleased("RES-10"));
    assertTrue(orders.wasCancelled());
    assertEquals(
            CheckoutResult.Status.REJECTED,
            result.status());
}
~~~

Test for unknown outcome:

~~~java
@Test
void doesNotReleaseReservationWhenPaymentOutcomeIsUnknown() {
    FakeInventoryCommands inventory =
            FakeInventoryCommands.reserved("RES-10");
    FakePaymentCommands payments =
            FakePaymentCommands.outcomeUnknown();

    PlaceOrderWorkflow workflow =
            workflowWith(inventory, payments);

    CheckoutResult result = workflow.place(sampleCommand());

    assertFalse(inventory.wasReleased("RES-10"));
    assertEquals(
            CheckoutResult.Status.PENDING,
            result.status());
}
~~~

Assertions should reflect the application's specific business policies. In particular, do not release the reservation when the payment outcome is unknown if the payment might have been approved; reconcile first.

## 16. Test mid-step failures and recovery

A reliable workflow must be tested at unexpected stopping points:

| Failure point | Possible state already committed | Recovery action |
|---|---|---|
| After opening Order | Order already exists | Resume same process or cancel per policy |
| After Inventory reserves but before saving result | Reservation may already exist | Query/retry with same idempotency key |
| After recording `PAYMENT_PENDING` | Unclear whether Payment received command | Resend same payment operation key or reconcile |
| Payment approved but Order unconfirmed | Funds may be authorized | Complete confirmation; if impossible, void per policy |
| Payment declined but release errors | Stock may still be reserved | Mark `COMPENSATION_PENDING` and retry |
| Worker processes same process twice | Risk of duplicate step execution | Optimistic lock, lease, and idempotency |
| Message redelivered | Consumer receives duplicate event | Deduplicate by event ID/process step |

Fault injection in integration tests can simulate timeouts, broker unavailability, or database restarts. You do not need to test every failure combination end-to-end; place tests near the failure-producing boundaries and add a few key recovery flows.

## 17. Prevent the workflow from becoming a god object

Once orchestration is extracted, the workflow risks absorbing too many details from every module. Keep it focused on sequencing and progress.

Signs a workflow is bloating:

- Contains fee calculation, tax calculation, or stock-checking rules.
- Accesses internal repositories of multiple components.
- Knows database schemas or provider SDKs.
- Branches extensively on specific implementations.
- Instantiates or mutates entities belonging to other modules.
- Accumulates dozens of dependencies and unrelated helper methods.

How to keep the workflow lean:

- Each port expresses an action or query needed by the workflow.
- Providers enforce their own invariants.
- Specific business policies are encapsulated in domain services or owned policies.
- External model mappings stay inside adapters.
- Process state holds only the data required to resume.
- Steps can be split into small handlers if lifecycle and testing benefit.
- Orchestration decisions are expressed via a state machine rather than sprawling `if/else` chains.

A well-designed workflow knows what step comes next and whom to call; it does not need to know how Inventory calculates available stock or how Payment signs HTTP requests.

## 18. Workflow for refactoring a bidirectional call cycle

When encountering two components calling each other, proceed in order:

1. **Draw the call graph:** document calls, callbacks, and side effects on both sides.
2. **List ownership:** identify which component owns which data, invariants, and lifecycles.
3. **Write down the business workflow:** describe steps, states, error branches, and completion criteria in business language.
4. **Pick a process owner:** choose an application service or process manager based on duration and recovery needs.
5. **Design small ports:** each component exposes only the commands/queries the workflow needs.
6. **Remove bidirectional callbacks:** move sequencing to the workflow; components do not call back into the coordinator on the same call stack.
7. **Keep invariants with owners:** all state changes still go through methods on the owning component.
8. **Model outcomes:** distinguish success, rejection, and unknown outcomes.
9. **Add idempotency and compensation:** protect retries and handle committed side effects.
10. **Persist progress if needed:** use a process store, versioning, and outbox for long/asynchronous workflows.
11. **Test every boundary:** unit, adapter integration, contract, and recovery tests.
12. **Re-measure coupling:** inspect imports/call graphs, co-change frequency, and touchpoints when changing a step.

Do not refactor by merely moving both calls into a new class. Transfer actual decision-making over sequence and progress, while keeping data at the right owners.

## 19. Common mistakes

- **Letting two application services call each other:** dependency cycles persist and side effects become unpredictable.
- **Passing internal entities from one component to another:** consumers couple to provider internals and ownership.
- **Putting all rules into the process manager:** workflow turns into a god object and breaks encapsulation.
- **Creating an orchestrator just to forward a single call:** adds indirection without establishing real ownership.
- **Using events to hide a call cycle:** consumer still calls back into producer to advance the same process.
- **Treating timeouts as definite failures:** risks duplicate side effects or improper compensation.
- **Omitting idempotency keys:** retries can reserve stock or charge customers multiple times.
- **Not persisting long workflow progress:** restarts leave the system unsure where to resume.
- **Holding transactions open across network calls:** increases lock/connection retention and cannot roll back external side effects.
- **Treating compensation like rollback:** compensation can fail or only partially restore prior state.
- **Sharing a database to avoid writing contracts:** creates schema coupling and cross-write hazards.
- **Lacking a manual review state:** unrecoverable errors get dropped silently.
- **Never testing crash points:** tests cover only the happy path.
- **Splitting components despite shared ownership and invariants:** introduces unnecessary distributed workflow complexity.

## 20. Design checklist

- [ ] The call graph captures all bidirectional calls and callbacks.
- [ ] Each component has clear ownership of its data and invariants.
- [ ] The workflow sequence has a single workflow owner.
- [ ] Application service vs. process manager was chosen based on lifecycle and recovery needs.
- [ ] Ports are defined around consumer needs.
- [ ] Internal aggregates or persistence entities are not passed across boundaries.
- [ ] Components do not call back into the workflow to continue the same call stack.
- [ ] Success, rejection, and unknown outcomes are distinguished.
- [ ] Retries use stable idempotency keys.
- [ ] Compensation has explicit states and retry policies.
- [ ] Long workflows persist progress and can resume after restarts.
- [ ] Local transactions are short; no transaction stays open across network calls.
- [ ] Outbox/consumer idempotency are considered for message flows.
- [ ] Local invariants remain protected by owning components.
- [ ] Unit tests verify the workflow with fakes; integration tests verify adapters and persistence.
- [ ] Tests cover mid-step failures, duplicate commands, and recovery.
- [ ] The workflow contains no internal component logic or SDK/provider dependencies.
- [ ] Merging components was considered if current boundaries do not reflect real ownership.

When two components call each other and participate in a shared workflow, separate state ownership from sequence orchestration. Each component continues guarding its data and invariants; the workflow or process manager drives steps through ports, persists progress when needed, and handles retries/compensation under clear semantics. If the workflow actually belongs to one domain and shares invariants, merging components may be the right choice. Good boundaries are those that make change and recovery intentional—not merely removing a cycle on a diagram.
