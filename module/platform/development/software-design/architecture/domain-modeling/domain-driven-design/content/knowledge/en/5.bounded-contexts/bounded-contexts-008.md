# Validating Boundaries with Cross-Context Business Flows

A Bounded Context is considered to have good boundaries when the model inside it maintains clear meaning and responsibilities while collaborating effectively with other contexts to accomplish business goals. Therefore, inspecting packages, database schemas, or service lists alone is not enough to know whether boundaries are sensible. A more practical validation method is running **cross-context business flows** through the model.

A cross-context business flow begins with a goal that users or the business genuinely care about, then traverses decisions, states, and messages belonging to multiple Bounded Contexts. For example, "customer places an order and receives delivery" may involve Sales, Payment, Inventory, and Fulfillment. Each context should own its part of the decision-making, while the overall flow must have an explicit coordination mechanism.

In Domain-Driven Design, this validation connects strategic design with tactical design. Strategic design helps define contexts and relationships among them; business flows demonstrate how those boundaries behave under real requests. If a simple flow forces multiple contexts to edit one object, share many tables, or jointly decide a single rule, that is a signal to revisit the boundary. Conversely, if each context has clear responsibility, communicates over stable contracts, and rarely leaks internal changes elsewhere, the boundary rests on solid ground.

## 1. Why Validate Using Business Flows?

A context can look neat on a diagram yet still have flawed boundaries. For instance, an architecture may have `order-service`, `payment-service`, and `shipping-service`, yet all three read the `orders` table, update `order.status`, and contain the rule for "when an order is confirmed". Looking at service names, we appear to have separated contexts. Looking at the business flow, decision authority is still shared.

Business flows uncover problems that technical structure makes hard to see:

| Signal in Flow | Boundary Question |
|---|---|
| One rule is enforced across multiple contexts | Which context truly owns the decision? |
| One context must call too many other contexts for a basic action | Are boundaries splitting one cohesive capability into too many pieces? |
| Multiple contexts modify the same data | Who is the owner of the data and decision? |
| One business change forces edits to multiple internal models | Are inter-context contracts too tightly coupled? |
| A context directly receives domain types from another context | Is a model leaking across the boundary? |
| A flow always requires distributed transactions | Is the transaction boundary placed wrongly? |
| Event names mean different things on both sides | Has Ubiquitous Language between contexts been translated clearly? |
| A failure in context A prevents context B from operating even without needing new data | Does the dependency truly need to be synchronous? |

The key point is testing **behavior**, not just checking topology. A system can have few services yet clear boundaries; it can also have many services with entangled domain models.

## 2. Start from a Complete Business Flow

Pick a flow with clear business value. Do not start with endpoints or classes. A good flow has:

- **Trigger:** what initiates the flow, such as a customer submitting an order request.
- **Business goal:** the outcome the business wants to achieve.
- **Actors:** users, staff, or systems involved.
- **Business decisions:** decisions governed by domain rules.
- **State changes:** meaningful states within each context.
- **Cross-context messages:** commands, events, or queries crossing boundaries.
- **Failure paths:** ways the flow can be rejected, delayed, or fail.
- **Completion criteria:** conditions for stating the business goal has been met.

E-commerce example:

> A customer submits a request to place an Order. Sales checks and accepts the order if sales conditions are valid. Payment processes the amount to collect. Inventory reserves or confirms sellable quantities. Fulfillment accepts the fulfillment request when eligible. Finally, the system notifies the customer of the appropriate status.

This flow is large enough to test boundaries because no single context should own all of the decisions above.

### A Flow Is Not a Single Transaction

A business flow can span multiple transactions and multiple contexts. Do not assume the entire flow must be wrapped in one single database transaction. In DDD, each context can have its own transaction boundary; contexts coordinate using commands, events, or other mechanisms.

For example, Sales can commit Order creation before Payment completes. Payment subsequently emits `PaymentAuthorized` or `PaymentFailed`. Sales updates status based on received info. This is one continuous business flow, yet not one system-wide ACID transaction.

## 3. Sketch the Flow by Context Before Looking at Code

A useful technique is writing out the flow as business steps and attaching each step to its owning context.

| Step | Business Behavior | Owning Context | Communication Outcome |
|---|---|---|---|
| 1 | Receive purchase request | Sales | Order created in appropriate state |
| 2 | Validate sales policies | Sales | Order accepted or rejected |
| 3 | Request payment collection | Payment | Payment created |
| 4 | Confirm funds collected/authorized | Payment | `PaymentAuthorized` or `PaymentFailed` |
| 5 | Reserve quantities needed for shipment | Inventory | `StockReserved` or `StockUnavailable` |
| 6 | Create fulfillment request | Fulfillment | `FulfillmentRequested` |
| 7 | Prepare and deliver | Fulfillment | Delivery status updated |

Once this table exists, compare it against the implementation. If step 3 requires Payment to call into a private class of Sales to mutate `Order`, that is a sign of a boundary problem. If Payment simply receives a command or clear contract data and emits an outcome event, ownership is clearer.

## 4. A Cross-Context Flow Should Have One Owner per Decision

One of the strongest criteria for testing boundaries is **decision ownership**.

Suppose there is a rule:

> "An Order is confirmed only when the final price is valid, sales conditions are met, and the business accepts selling to this customer."

If Sales is the context responsible for selling, Sales should own the decision "whether the Order is accepted". Payment can decide "whether Payment can be authorized". Inventory can decide "whether stock can be reserved". Fulfillment decides "whether the fulfillment request can enter the delivery workflow".

Contexts can depend on each other's outcomes, yet they should not simultaneously modify a decision belonging to another context's domain.

A flow can be depicted as follows:

```text
Customer
   |
   | PlaceOrder
   v
[Sales Context]
   | OrderAccepted
   +---------------------> [Payment Context]
   |                         | PaymentAuthorized
   |                         v
   +---------------------- [Sales / Order state]
   |
   +---------------------> [Inventory Context]
                             | StockReserved
                             v
                       [Fulfillment Context]
                             |
                             | FulfillmentRequested
                             v
                         Shipment flow
```

This diagram is only a conceptual model. A real system might use an event broker, direct commands, or orchestration. What to verify is that every arrow has clear business meaning and ownership.

## 5. Distinguishing Commands, Events, and Reference Data

When checking boundaries, ask what each message is saying.

**Command** asks a context to perform an action. For example, `ReserveStock` means "please try to reserve stock". The context receiving the command has the authority to accept or reject it.

**Event** announces a fact that has already happened. For example, `StockReserved` means Inventory has confirmed the stock reservation. Other contexts can react, yet they must not treat the event as a request to modify Inventory's internal data.

**Reference data** is data a context needs to make a decision without owning it. For example, Payment may need `orderId`, `amount`, and currency to create a Payment. It does not need to receive the entire `Order` object from Sales.

A boundary is usually clearer when messages carry **required business meaning** instead of passing internal object graphs.

Bad example:

```java
paymentService.createPayment(order);
```

If `order` is Sales's aggregate and Payment starts relying on dozens of its fields, Sales's model is leaking into Payment.

A clearer approach might be:

```java
paymentService.requestPayment(
    new PaymentRequest(orderId, amount, currency, customerReference)
);
```

Here `PaymentRequest` is Payment's contract. Payment can change its internal model without forcing Sales to know implementation details.

## 6. Test the Happy Path First

Run the successful flow from start to finish. Each step should answer four questions:

1. Which context is making the decision?
2. Which data does that context own to make the decision?
3. What information does it send across the boundary?
4. Can the receiving context process it without knowing the sending context's internal details?

Example:

```text
PlaceOrder
  -> Sales creates Order
  -> Sales emits OrderAccepted
  -> Payment creates Payment
  -> Payment emits PaymentAuthorized
  -> Inventory receives ReserveStock
  -> Inventory emits StockReserved
  -> Fulfillment receives FulfillmentRequested
  -> Fulfillment starts preparing goods
```

If this flow only works when Payment directly calls `Order.markPaid()` or Fulfillment queries the `orders` table, pause and examine the boundary. That might be a valid technical trade-off in a modular monolith, yet if contexts genuinely own separate models, direct access needs scrutiny.

## 7. Failure Paths Are an Even Stronger Test

A boundary can look fine on the happy path yet reveal problems when errors occur. Actively walk through cases such as:

| Scenario | Question to Verify |
|---|---|
| Payment declined | How does Sales context own the Order status decision? |
| Insufficient stock | Should Payment be reversed, and which context orchestrates? |
| Fulfillment rejects request | Does Sales need to know operational error details? |
| Event redelivered | Is the consumer idempotent? |
| Event arrives late | Is the context unsafely relying on message ordering? |
| Payment succeeds but response is lost | Can it be queried or retried without double-charging? |
| One context is temporarily unavailable | Can the flow wait, retry, or transition to a pending state? |

For example, if Payment authorizes successfully yet Inventory reports out of stock, do not assume a database `rollback()` spans everything. Instead, the domain needs an explicit compensation policy: Sales can move Order to a pending or cancelled state; Payment can create a refund or void authorization depending on the payment model; Inventory retains authority over stock decisions.

This is where boundaries are tested by **business policy**, not merely by retry mechanisms.

## 8. Checking Consistency Boundaries

Ask where each *invariant* must stay consistent.

For example:

> "An Order cannot contain a line item with quantity less than 1."

This is an invariant of `Order` in Sales and should be protected inside Sales's aggregate or domain model.

Another rule:

> "Do not reserve more stock than sellable quantity."

This is an invariant of Inventory. Sales should not read the quantity itself and decide that stock is sufficient, because changes can happen between reading and reserving. Sales sends a request; Inventory decides.

A sound flow usually takes the form:

```text
Sales: decides Order is valid
        |
        | request
        v
Inventory: decides Stock can be reserved
        |
        | result event
        v
Sales: updates Order progress per Sales policy
```

If Sales has to copy all of Inventory's invariants to pre-validate on its own, there is a risk of rule duplication. Sales can run helpful UX checks or pre-checks, yet the final decision on Inventory invariants belongs to Inventory.

## 9. Checking Data Ownership

Every flow should help clarify who owns data. Data can be replicated across contexts for fast reads, yet copies never become the decision authority.

For example, Sales can store `customerDisplayName` in Order to preserve display history. Customer or Identity Context can still own the primary identity. Fulfillment can store the shipping address finalized when the Order was confirmed. Copying snapshots is reasonable when the domain needs it.

Signs worth reviewing:

- Two contexts update the same attribute without a clear owner.
- One context must open another context's database to find the latest state.
- One context places a foreign key directly onto a table belonging to another context as part of an internal invariant.
- Internal schema changes in one context force another context to change code even though the business contract did not change.

Ask: **"If these two contexts stopped sharing a database tomorrow, which rule would break?"** If the answer is an important business rule, current boundaries may depend on storage rather than the domain.

## 10. Checking Language Across Contexts

Cross-context flows also test Ubiquitous Language. A word may be translated into another term at the boundary.

Example:

| Sales | Inventory | Meaning |
|---|---|---|
| OrderLine | StockItem | Sales talks about an order line; Inventory talks about a stock unit |
| quantity | reservableQuantity | The two contexts care about different aspects |
| OrderAccepted | ReservationRequest | One is a business event, the other is an action request |
| Customer | AccountHolder / Recipient | Names can differ by domain responsibility |

There is no need to force every context to use the same class or name. What matters is that mapping at the boundary is clear.

An Anti-Corruption Layer (ACL) can translate models:

```java
class InventoryOrderTranslator {
    ReservationRequest toReservationRequest(SalesOrderAccepted event) {
        return new ReservationRequest(
            event.orderId(),
            event.lines().stream()
                .map(line -> new StockRequest(line.sku(), line.quantity()))
                .toList()
        );
    }
}
```

This snippet does not mean every event must be mapped with a separate class. The core point is that transformation sits at the boundary, deciding how one context understands information from another.

## 11. Using Flows to Check Bounded Context Size

An overly large context often exposes itself through flows carrying too many disparate responsibilities.

For example, an `OrderContext` that simultaneously:

- decides selling prices,
- reserves stock,
- authorizes payments,
- plans delivery routes,
- manages carrier relationships.

If a carrier change forces the Order domain model to change, or a stock rule must live inside the Order aggregate, the context may be covering too many different models.

Conversely, overly small contexts can produce flows like:

```text
Order -> OrderLine -> Price -> Discount -> Tax -> Customer -> Address
```

with dozens of network calls just to complete one business action. When that happens, boundary splitting may have gone too far. Concepts that change together, share an owning team, and share a transaction boundary may be signals to merge or reorganize.

### Useful Heuristics

Do not ask "how many classes are in the context?". Ask:

- How many distinct domain decisions?
- How many independent reasons to change?
- How many terms carry different meanings?
- How much mandatory communication occurs between parts?
- How many boundaries does one business change cross?

These numbers are not hard thresholds. They simply prompt questions when flows show unusual coupling.

## 12. Testing Variations of the Same Flow

A good flow should be tested against a matrix of scenarios rather than just one happy path.

| Flow Case | Sales | Payment | Inventory | Fulfillment | What to Verify |
|---|---|---|---|---|---|
| Success | Accepted | Authorized | Reserved | Started | Flow completes |
| Payment fail | Accepted | Failed | Not reserved | Not started | Clear cancel/pending policy |
| Stock fail | Accepted | Authorized | Unavailable | Not started | Clear compensation |
| Fulfillment delay | Accepted | Authorized | Reserved | Pending | Order is not lost |
| Duplicate event | Processed | Processed | Reserved | Not started | Idempotent consumer |
| Late event | Newer state | Newer state | Newer state | Older state | Proper version/guard exists |

If each case requires contexts to directly access each other's databases, boundaries may be too tight. If every case can be expressed using clear contracts and each context's state machine, boundaries rest on firmer ground.

## 13. Validating Flows with Acceptance Tests

A cross-context acceptance test should describe **business outcomes**, without locking down implementation details.

Example:

```gherkin
Feature: Ordering with payment and stock reservation

  Scenario: Order is accepted when both payment and inventory succeed
    Given the customer can purchase SKU "A-100"
    And SKU "A-100" has 3 sellable units
    When the customer orders 2 units of SKU "A-100"
    And payment is authorized successfully
    And inventory confirms reserving 2 units
    Then the Order is considered ready for Fulfillment processing
    And 2 units are reserved for the Order
```

This test can run against a real message broker, contract tests, or a test harness in a modular monolith. Execution mechanics are a technical choice; success criteria should remain at the business level.

A good test can also indirectly check ownership. For example, if changing Inventory's reservation algorithm leaves Sales's acceptance tests untouched without contract edits, boundaries exhibit stronger stability.

## 14. Distinguishing Contract Tests from End-to-End Tests

Cross-context flows do not mean everything must be tested via a slow end-to-end test.

**Unit tests** check invariants and rules inside each context.

**Component tests** check a context with its own adapters, database, or message handlers.

**Contract tests** verify both sides agree on schema, semantics, and minimal interaction behavior.

**Integration tests** verify connectivity with brokers, databases, or real external systems.

**End-to-end business flow tests** validate a critical business journey from start to finish.

A sensible strategy keeps most tests close to each context's boundary and uses a few cross-system flow tests for high-value journeys. The aim is protecting flow semantics without turning every internal change into a whole-system test.

## 15. Testing Versioning and Independent Changeability

A good boundary lets a context change its implementation without forcing other contexts to change. Take a running flow and simulate a change.

For example, Payment wants to add a `wallet` payment method. If the contract between Sales and Payment simply says "request collecting `amount` for `orderId`" and Payment manages payment methods internally, Sales may not need any changes.

Conversely, if Sales has to pass:

```json
{
  "paymentProviderClass": "StripeWalletAdapter",
  "gatewayEndpoint": "...",
  "retryCount": 3
}
```

then Payment's implementation details have leaked into Sales.

When testing flows, try changing:

- internal class names,
- database schemas,
- payment providers,
- fee calculation algorithms,
- state persistence mechanisms,
- retry handling.

If the business contract stays unchanged, the other context should not need to know about internal changes.

## 16. Testing Asynchronous Flows and Eventual Consistency

Many Bounded Contexts communicate asynchronously. The flow is then no longer a linear chain of function calls.

Example:

```text
Sales
  | OrderAccepted
  v
Message Broker
  +---------> Payment
  |             |
  |             +---- PaymentAuthorized
  |
  +---------> Inventory
                |
                +---- StockReserved
```

Check cases such as:

- message redelivery,
- out-of-order delivery,
- slow consumer processing,
- producer emits message while database commit fails,
- consumer commits database while message acknowledgement fails,
- one context temporarily unavailable.

These scenarios do not necessarily prove boundaries are wrong. They test whether boundaries are designed with an appropriate consistency model.

If the domain requires "goods cannot be released before payment is definitively confirmed", the flow must explicitly model pending states and transition conditions. Do not hide that requirement behind infinite retries.

## 17. Orchestration and Choreography Over the Same Flow

Two contexts can coordinate in different ways.

In **orchestration**, a process manager or application service coordinates:

```text
Order Process Manager
   |
   +--> Request Payment
   +--> Request Stock Reservation
   +--> Request Fulfillment
```

In **choreography**, each context reacts to events:

```text
OrderAccepted
   +--> Payment -> PaymentAuthorized
   +--> Inventory -> StockReserved

PaymentAuthorized + StockReserved
   --> Fulfillment
```

Both can be appropriate. When validating boundaries, do not fixate on pattern names; examine whether the process manager starts absorbing business rules belonging to other contexts, or whether choreography creates a confusing web of events where nobody knows who owns decisions.

Good orchestration coordinates progress while keeping domain decisions inside owning contexts. Good choreography keeps events meaningful and consumer responsibilities clear.

## 18. Complete Example: Order to Fulfillment

Suppose the system has four Bounded Contexts:

| Context | Primary Responsibility | Should Not Decide on Another's Behalf |
|---|---|---|
| Sales | Sales policy and Order lifecycle | Stock reservation rules |
| Payment | Collect, authorize, refund funds | Whether Order is valid for sale |
| Inventory | Inventory and reservations | Whether to accept a sales transaction |
| Fulfillment | Prepare and deliver goods | Reservable stock quantity |

Flow:

```mermaid
sequenceDiagram
    participant C as Customer
    participant S as Sales
    participant P as Payment
    participant I as Inventory
    participant F as Fulfillment

    C->>S: PlaceOrder
    S->>S: Validate sales policy
    S-->>P: RequestPayment
    P->>P: Authorize
    P-->>S: PaymentAuthorized
    S-->>I: ReserveStock
    I->>I: Check reservable stock
    I-->>S: StockReserved
    S-->>F: FulfillmentRequested
    F->>F: Create fulfillment work
    F-->>C: Shipment progress
```

Let us test three questions.

**Who owns `Order.status`?** Sales. Payment and Inventory emit their own outcomes; Sales decides how those outcomes affect the Order lifecycle.

**Who owns `StockReservation`?** Inventory. Sales can know whether reservation succeeded, yet it should not manage invariants inside the reservation itself.

**Who owns `FulfillmentOrder`?** Fulfillment. Sales sends necessary information; Fulfillment translates it into its own model.

If implementation aligns with this ownership, contexts can change internals relatively independently.

### Case: Payment Fails

Payment emits `PaymentFailed`. Sales receives the event and applies policy. Sales can move the Order to `PaymentFailed`, allow the customer to retry, or cancel the Order. Inventory has not been asked to reserve stock if the flow is ordered this way.

### Case: Stock Fails After Payment Succeeds

Sales receives `StockUnavailable`. Depending on the domain, Sales can cancel the Order and ask Payment to void/refund. Payment decides how to process the funds under Payment policies. Inventory does not need to know refund details.

Notably, "cancel Order" and "refund Payment" are two decisions in two contexts. The flow can coordinate them without turning them into a single shared transaction.

## 19. Signs Boundaries Need Splitting, Merging, or Clarification

After running multiple flows, classify the findings.

### Consider Splitting

- Two different term groups share the same model.
- One part has its own lifecycle and release cadence.
- One context contains multiple independent reasons to change.
- A flow constantly has to work around direct access to another part's internals.
- A business area has a clear owner and can define a stable contract.

### Consider Merging

- Two contexts always change together.
- Most flows bounce back and forth between them to complete a simple decision.
- They share the same model and language with very little difference.
- Separation creates network calls without creating business autonomy.

### Clarify Boundaries Before Splitting or Merging

- Unclear which context owns a decision.
- Same term is used without agreed meaning.
- Data is replicated without knowing which copy is source of truth.
- Failure policies are not yet defined.
- Unclear which flows actually matter to the business.

DDD does not demand boundaries be perfect on the first try. A boundary is an architectural hypothesis that can be validated and refined with domain insight.

## 20. Practical Workflow from Discovery to Code

The following workflow can be used for a new flow.

**Step 1: Pick a business goal.** Write a sentence like "Customer successfully places an order and the order enters fulfillment."

**Step 2: List business steps.** Write decisions and outcomes in the language of domain experts.

**Step 3: Assign contexts.** Each step needs an owner. If a step has two owners, ask why.

**Step 4: Define contracts.** For each boundary, specify commands, events, or queries; minimum data to pass; and semantics.

**Step 5: Check invariants.** Identify which context each rule belongs to and where that rule is enforced.

**Step 6: Walk failure paths.** Payment fail, stock fail, timeout, duplicate message, late message, consumer unavailable.

**Step 7: Test changes.** Try an internal change in each context and see whether remaining contexts must be edited.

**Step 8: Choose test levels.** Protect rules with unit/component tests, contracts with contract tests, and critical business journeys with flow tests.

**Step 9: Document decisions.** Context Map, contracts, and ownership should be clear enough for a new member to understand the flow without reading all code.

## 21. Checklist for Validating a Cross-Context Flow

Before concluding boundaries are sound, ask:

- [ ] Does the flow start from a specific business goal?
- [ ] Does every business decision have a clear owner?
- [ ] Does each context protect the invariants under its responsibility?
- [ ] Is data owned by an explicit context?
- [ ] Do contexts avoid directly accessing internal models of other contexts?
- [ ] Do contracts convey necessary business meaning instead of internal object graphs?
- [ ] Are commands and events clearly distinguished?
- [ ] Does mapping exist when the same concept is understood differently in two contexts?
- [ ] Does the happy path work end-to-end across the flow?
- [ ] Do failure paths have explicit policies?
- [ ] Are duplicate and out-of-order messages considered if using asynchronous messaging?
- [ ] Is eventual consistency reflected in business states?
- [ ] Can internal implementation changes avoid forcing other contexts to change if contracts hold?
- [ ] Do tests protect contracts and at least critical business flows?
- [ ] Are boundaries evaluated by domain rather than class, table, or service counts?

If many boxes remain unchecked, do not rush to conclude more microservices are needed. First clarify domain, ownership, and contracts.

## 22. Common Anti-Patterns

**Validating boundaries with service diagrams.** Two boxes connected by arrows do not reveal who owns decisions. Run a real business flow.

**Using a shared database as an integration contract.** Reading another context's tables creates schema coupling and erodes data ownership.

**Passing aggregates across boundaries.** Aggregates are internal context models. Contracts should carry the data and meaning the receiver needs.

**Letting one context decide on another's behalf.** For example, Sales calculates whether stock is sufficient and calls a "confirm" API just to save the result. Inventory must still own the reservation decision.

**Testing only the happy path.** Boundaries usually expose flaws around timeouts, duplicates, compensation, and eventual consistency.

**Using events as remote setters.** Emitting `OrderUpdated` and making another context copy every Order field turns events into model replication. Identify which business event the event describes and what info consumers need.

**Splitting contexts mechanically by team or endpoint.** Team boundaries can offer clues, yet the domain model remains the basis for deciding Bounded Contexts.

## 23. Self-Check Exercise

A food delivery platform has contexts: Ordering, Payment, Restaurant, Delivery. The main flow is "customer orders food and receives delivery".

Create a table with columns `Step`, `Decision`, `Owner`, `Message`, `Failure` for these steps:

1. Customer submits Order.
2. Ordering validates dishes and prices.
3. Payment authorizes funds.
4. Restaurant accepts or rejects the order.
5. Delivery receives delivery request.
6. Restaurant reports food is ready.
7. Delivery completes delivery.

Then answer:

1. Which context should own `Order.status`?
2. Should Restaurant directly update Payment status?
3. If Restaurant rejects after Payment authorized, which context decides refund or void?
4. Does Delivery need the entire `Order` or just a delivery request contract?
5. If Delivery is unavailable for 10 minutes, what state should the flow represent?
6. If the `FoodReady` event is delivered twice, which context needs idempotency?
7. If switching payment providers, which context should have to change?

Suggested answers: Ordering should own the Order lifecycle; Payment owns authorization/refund; Restaurant owns acceptance decisions and food preparation status; Delivery owns delivery work. Ordering can coordinate outcomes without making domain decisions on other contexts' behalf. Contracts between contexts should stay small enough that internal implementation changes do not propagate coupling.

## Conclusion

Validating Bounded Contexts with cross-context business flows turns a boundary from a diagram hypothesis into an observable design. Start from a business goal, trace each decision, identify owners, data, contracts, and failure policies. Then walk the same flow through variations of success, failure, retries, and changes.

A boundary has value when each context has a clear enough model and responsibility to protect its own domain, while having clear enough contracts for contexts to collaborate. Business flows show exactly where those two demands meet. When flows repeatedly break ownership, force model sharing, or trigger unrelated edits, treat that as evidence to adjust boundaries.
