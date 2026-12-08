# Verifying the Model Against Both Happy Paths and Exception Scenarios

A domain model can look very plausible when you only skim its entities, attributes, and state diagrams. Yet a model is truly useful only when it explains how the business operates in concrete situations. If a model describes only the smoothest path, it can miss critical decisions: when inventory is short, who decides; when payment is declined, what state is the order in; when a request arrives twice, how is it handled; and when an outcome arrives late, what must the system do?

In Domain-Driven Design (DDD), testing a model against **happy paths** and **exception scenarios** is how you verify whether the language, rules, lifecycles, and responsibility boundaries accurately reflect the business. The happy path shows how the model supports the primary value journey. Exceptions expose boundary conditions, decision authority, invariants, and recovery mechanisms that the happy path rarely reveals.

This lesson uses a retail order-processing workflow as a running example. The goal is to show how to pick scenarios, trace behavior through the model, spot gaps, update the design, and turn findings into repeatable tests. The content connects tactical design concepts from `DOMAIN_DRIVEN_DESIGN`—entity, value object, aggregate, repository, and domain event—while paying close attention to bounded context boundaries.

## 1. Why Verify the Model Using Scenarios?

### 1.1. A Model Is More Than a Data Structure

A domain model must express at least the following elements:

- **Concepts:** objects and values used by domain experts, such as Order, Order Line, Price Quote, Payment.
- **Relationships:** how concepts connect and which responsibility scope they belong to.
- **Rules and invariants:** what must always hold true, which conditions allow an action, and who holds authority.
- **Behavior and lifecycle:** how objects are created, modified, transitioned across states, or terminated.
- **Events:** what has occurred and matters to other parts of the business.
- **Boundaries:** which model owns decisions and which data is exchanged with other bounded contexts.

A class diagram might include `Order`, `OrderLine`, `Payment`, and `Shipment`, yet fail to answer whether an order can be confirmed before payment succeeds. An enum with `Pending`, `Confirmed`, and `Cancelled` still does not state who may trigger transitions, which conditions apply, or what happens when an order is partially delivered.

Therefore, do not only ask “does the model have enough classes?”. Ask: **When a user performs an action in a concrete situation, can the model explain valid outcomes and protect business rules?**

### 1.2. The Happy Path Shows How the Model Supports Core Value

The **happy path** (or main success scenario) is the sequence of actions and outcomes that occurs when all expected conditions are met. For example, in retail order processing:

1. Customer selects products and submits an order request.
2. System checks items and generates a valid price quote.
3. Warehouse reserves the required sellable quantity.
4. Payment is confirmed as successful.
5. Order is confirmed and moves to fulfillment.
6. Goods are delivered and the order completes.

This flow checks whether the model supports the primary value-delivering journey. It reveals central concepts, key behaviors, and events that other contexts need to know.

### 1.3. Exceptions Show How Well the Model Holds Up to Reality

An **exception scenario** is a situation where a condition, resource, action, or outcome deviates from the expected flow. Exceptions can halt a process, divert it to an alternative branch, require human judgment, or require compensating part of the work already done.

Examples:

- An item lacks sufficient quantity to reserve.
- Payment is declined.
- Price quote expires before the customer confirms.
- Customer submits the same order request multiple times.
- Warehouse reserved inventory, yet the response timed out.
- Customer cancels the order after goods were handed over to the carrier.
- Only part of the order lines can be delivered.

These scenarios are not minor edge notes. They reveal authorization rules, lifecycle boundaries, handling of uncertain states, or the need to split a model into multiple bounded contexts.

## 2. Preparing Scenarios to Verify the Model

### 2.1. Start from Business Decisions

There is no need to simulate every conceivable possibility upfront. Pick decisions affecting customers, money, inventory, obligations, or data consistency.

For an order workflow, questions may include:

- When does a purchase request become a confirmed order?
- Which conditions permit inventory reservation?
- When is a price quote considered valid?
- What counts as successful payment?
- At which points can a customer cancel an order?
- During partial delivery, how must the order and monetary amounts be represented?
- Who is authorized to approve an exception?

Each question should tie to a role, a point in time, and an observable outcome. If a question remains vague, clarify it using real records or concrete examples with domain experts.

### 2.2. Select a Scenario Set with Good Coverage

An initial scenario set should cover:

| Category | Purpose | Order Example |
|---|---|---|
| Happy path | Verify primary value journey | In stock, valid quote, payment succeeds, full delivery |
| Unmet conditions | Verify rejection rules or requests for further action | Out of stock, expired quote, declined payment |
| Late state transitions | Check behavior when outcomes arrive outside expected timing | Reservation result arrives after customer cancelled |
| Duplicate or out-of-order delivery | Check idempotency and event handling | Same request sent twice, duplicate delivery event |
| Partial success | Check whether the model expresses mixed outcomes | One line delivered, another still short |
| Overrides or approvals | Check authority and decision audit trails | Manager approves exception after reviewing evidence |
| Technical failures | Check recovery and indeterminate states | Timeout after reservation request was already processed |

Prioritize scenarios with high likelihood, high impact, or high potential to expose flawed assumptions. Avoid turning every data combination into a separate scenario; group cases governed by the same rule and split only when outcomes or responsibilities differ.

### 2.3. Document Scenarios in a Clear Structure

A scenario can be captured using a structured template:

```text
Title: Payment declined after warehouse reserved stock
Roles: Customer and order processing system
Preconditions:
  - Price quote is valid
  - Warehouse has reserved sufficient quantity
Action:
  - Customer confirms payment
Observed Outcome:
  - Payment provider returns Declined
Rules to Verify:
  - Order is not yet confirmed
  - Reservation must be released per policy
Open Questions:
  - How should late payment results be handled?
```

Spell out preconditions, actions, outcomes, and rules to verify. This helps domain experts and developers discuss the exact same scenario instead of using vague phrases like “order errored out.”

## 3. Tracing the Happy Path Through the Model

Suppose a customer orders two products, the quote is valid, stock is sufficient, and payment succeeds. Trace each step and identify which model owns responsibility.

### 3.1. Receiving the Order Request

The customer submits lines, quantities, delivery details, and information required for quoting. The model must distinguish an incoming request from a confirmed order. A request may not yet qualify as a sales commitment.

Questions to clarify:

- Can an order be created before final pricing is determined?
- Must quantities be integers, or can fractional units apply?
- Does each submission carry a unique request ID to prevent duplicate orders?
- Which delivery details are locked onto the order and which can change later?

A candidate model might use `OrderRequest` or `DraftOrder` for the unconfirmed stage, and `Order` for an established commitment. Two separate entities are not always required; the choice depends on actual lifecycles and rules. What matters is never confusing an unapproved request with an effective order.

### 3.2. Determining Price and Applicable Terms

Pricing can return a `PriceQuote` containing line prices, promotions, currency, and validity expiration. Sales / Order consumes the quote per agreed contract.

The model must answer:

- Is price locked when creating the quote or when confirming the order?
- Can an expired quote be extended?
- When promotions change, is a confirmed order recalculated?
- Which values does the order store to preserve transaction history?

`Money`, `Currency`, `Quantity`, and `PriceQuoteId` can be value objects or value types in the model. `PriceQuote` may belong to the Pricing context; `Order` saves a snapshot of approved contract values rather than re-evaluating Pricing's promotional rules itself.

### 3.3. Reserving Inventory

Inventory checks allocation capacity and creates a reservation. `Order` receives the outcome and decides the next step.

Clarify the invariant: total reserved quantity for a SKU at a warehouse must not exceed allocatable quantity under Inventory policy. This invariant belongs to Inventory and should not rely on checks inside the Order UI.

`Order` can store `ReservationId` and reservation expiration. It does not need to own overall inventory counts or warehouse allocation rules.

### 3.4. Confirming Payment

Payment receives a request to capture or authorize payment. Clarify what `Authorized`, `Captured`, `Declined`, and `Refunded` mean and which actions are permitted next.

An authorized payment does not necessarily mean funds have been captured. If the business treats those two states differently, the model should not collapse them into `Paid`.

### 3.5. Confirming the Order and Issuing Fulfillment Requests

Once mandatory conditions are met, `Order` transitions to confirmed status and emits an appropriate event, such as `OrderConfirmed`. Fulfillment uses the published details to begin picking, packing, and shipping.

The order should store facts needed to uphold customer commitments—such as order lines, quantities, finalized prices, and policy-relevant delivery info. Fulfillment owns delivery execution rules; `Order` does not need to model delivery routes or warehouse staff shifts.

### 3.6. Happy Path Flowchart

```mermaid
flowchart TD
    A[Customer submits order request] --> B[Order validates input]
    B --> C[Pricing provides quote]
    C --> D[Inventory reserves stock]
    D --> E[Payment confirms transaction]
    E --> F[Order confirms order]
    F --> G[Fulfillment executes order]
    G --> H[Order delivered and completed]
```

This diagram shows only the success path. When verifying the model, trace data and events across every boundary, identify which context owns each decision, and examine what happens if any step fails.

## 4. Verifying Exception Scenarios

### 4.1. Insufficient Stock

**Scenario:** Customer requests two products, but Inventory can reserve only one.

**Business questions:**

- Is partial delivery allowed?
- Can another warehouse or later delivery date be proposed?
- Must the customer reconfirm before modifying the order?
- Must a partial reservation be released if the entire request is rejected?

**What to check in the model:**

- Can `Reservation` express per-line results, or only one overall status?
- Does `Order` distinguish requested quantity, reserved quantity, and shortfall quantity?
- Do allocation rules live in Inventory, or were they copied into Order?
- Is the published event `ReservationRejected`, `ReservationPartiallyFulfilled`, or another business-confirmed outcome?

If the business forbids partial delivery, the model must reject the request or ask the customer to choose an alternative. Never convert partial stock into a confirmed order automatically without an explicit rule.

### 4.2. Expired Price Quote

**Scenario:** Customer leaves the checkout page open too long; by confirmation time, the quote has expired.

**Business questions:**

- Is a new quote generated automatically?
- If the price changed, must the customer approve again?
- Does an existing stock reservation remain valid while fetching a new quote?
- Whose clock and time zone govern expiration?

**What to check in the model:**

- Does `PriceQuote` have `ValidUntil` and an `IsValidAt` behavior?
- Does `Order` store the approved quote version or ID?
- Does confirmation re-verify validity at decision time?
- Can `QuoteExpired` be distinguished from a Pricing connectivity error?

An expired quote is a business outcome, not a server error. The model should allow the workflow to request a fresh quote and ask the customer to reconfirm if price or terms changed.

### 4.3. Payment Declined

**Scenario:** Inventory reserved stock, yet Payment returns a declined outcome.

**Business questions:**

- Is the order held in an awaiting-payment state so the customer can retry?
- How long does the reservation remain valid?
- Upon expiration, who releases the stock?
- Is there a maximum number of payment attempts?
- If the customer switches payment methods, must the quote be revalidated?

**What to check in the model:**

- Does `Order` have an `AwaitingPayment` state or business-confirmed equivalent?
- Does Payment own transaction status and decline reasons?
- Does `Order` track transaction IDs and retry counts without duplicating the entire Payment model?
- Is releasing the reservation performed via a traceable action?

Do not lump every decline into a generic error. Some declines allow retrying; others require switching payment methods or contacting the issuer. Specific rules must come from the business and Payment contracts.

### 4.4. Timeout After Sending a Reservation Request

**Scenario:** `Order` sends a reservation request to Inventory but receives no response due to a timeout. Inventory may have succeeded before the connection dropped.

This is a critical scenario because **receiving no response does not mean the operation failed**.

**Questions to answer:**

- Does `Order` carry a unique request ID to query the outcome?
- Does Inventory guarantee idempotent handling upon receiving the same request again?
- Can `Order` look up a reservation by `reservationRequestId`?
- While the outcome is unknown, does the order stay in a pending-verification state?

**What to check in the model:**

- Are `ReservationPending`, `ReservationConfirmed`, and `ReservationRejected` distinguished?
- Are request IDs and known outcomes stored to prevent duplicate operations?
- Are retries safe, or could they reserve stock twice?
- Who is responsible for reconciliation when outcomes cannot be resolved immediately?

Timeouts and network errors belong to technical mechanisms, yet an indeterminate state affects business decisions. The application model must preserve the waiting state rather than prematurely declaring the order failed.

### 4.5. Customer Cancels After Handover to Carrier

**Scenario:** Customer requests cancellation after Fulfillment has handed the parcel over to the shipping carrier.

**Business questions:**

- Is cancellation still allowed at this stage?
- Can delivery interception be requested?
- If interception is impossible, what is the return or refusal-at-delivery workflow?
- Who decides refunds and who bears any incurred fees?

**What to check in the model:**

- Does `Order` restrict `Cancel` behavior by state and authority?
- Can Fulfillment reject a cancellation request once a parcel is handed over?
- Is cancellation a coordinated request rather than an immediate state flip?
- Does the model distinguish `CancellationRequested`, `CancellationAccepted`, and `CancellationRejected` if the business needs them?

A “Cancel Order” button in the UI does not mean every order can be cancelled instantaneously. The model must reflect timing, execution state, and existing commitments.

### 4.6. Partial Delivery

**Scenario:** An order has three lines; two are delivered, and one is out of stock or fails delivery.

**Business questions:**

- When is the order considered complete?
- Are multiple delivery waves allowed?
- Does the customer pay once or per shipment?
- Is the undelivered portion kept open, cancelled, or refunded?

**What to check in the model:**

- Does `Order` have an overall status while still tracking execution status per line or per shipment?
- Can Fulfillment publish multiple outcomes for one Order?
- Can Payment and Refund handle partial amounts?
- Is `OrderCompleted` emitted only when policy-defined completion criteria are met?

If the business permits multi-shipment delivery, a single `Shipped` status may not suffice. The model needs to distinguish order state, line-item state, and individual shipments.

### 4.7. Duplicate Requests or Repeated Event Delivery

**Scenario:** Customer clicks place-order repeatedly due to slow page response, or a `PaymentCaptured` message is redelivered.

**Questions to answer:**

- Do two requests share an idempotency key, or are they treated as two distinct orders?
- Can the same event be reprocessed without producing extra side effects?
- Where does the system store processing records and detect duplicates?
- If two requests arrive concurrently, which invariant must be protected?

**What to check in the model:**

- Do requests and transactions have suitable business identifiers?
- Do confirmation or payment-recording behaviors avoid duplicate effects?
- Does the aggregate protect invariants under concurrent updates?
- Do consumers store event IDs or deduplication guards?

Idempotency is a behavioral requirement at integration and application boundaries. Never solve it solely by disabling a UI button, since requests can be resent over networks, devices, or message brokers.

### 4.8. Summary Table of Scenarios and Items to Verify

| Scenario | Possible Business Outcomes | Model Parts to Verify |
|---|---|---|
| In stock, payment succeeds | Order confirmed | Confirmation conditions and `Order` invariants |
| Insufficient stock | Reject, propose substitutes, or partial ship | `Reservation`, per-line quantities, allocation policy |
| Quote expired | Request fresh quote and reconfirmation | `PriceQuote`, validity period, and price version |
| Payment declined | Await retry or terminate per policy | Payment status, Order status, reservation TTL |
| Timeout during reservation | Await outcome verification | Idempotency, status lookup, reservation request |
| Cancel after handover | Reject cancellation or switch to return workflow | `Order`, `Fulfillment`, and `Return` lifecycles |
| Partial delivery | Order stays open or completes under rules | Order line, `Shipment`, partial fulfillment |
| Duplicate request or event | Exactly one business effect | Identity, idempotency, duplicate event handling |

## 5. Distinguishing Business Exceptions from Technical Errors

Not every anomaly should become a business state. Proper classification keeps the domain language clear instead of turning it into an error-code list.

| Category | Nature | Examples | Typical Handling |
|---|---|---|---|
| Business exception | Business conditions disallow an action or require a different decision | Out of stock, expired quote, past deadline | Return business outcome, offer alternatives, or request approval |
| Operational exception | Workflow needs human intervention or special coordination | Application requires manual review, sudden warehouse closure | Queue for review, assign owner, record reason |
| Transient technical error | System cannot complete an operation due to a recoverable fault | Timeout, dropped connection, temporary outage | Controlled retry, circuit breaker, outcome query, monitoring |
| Data error or contract violation | Input is malformed or violates contract | Missing currency code, invalid status | Reject at boundary, log, handle contract error |
| Indeterminate outcome | Unclear whether the remote side completed the operation | Timeout after Inventory created reservation | Hold pending state, query by request ID, reconcile |

A business exception typically needs modeling through named domain outcomes and rules. Infrastructure errors are handled by technical mechanisms. However, when a technical failure leaves business state uncertain, the application model must preserve that uncertainty to avoid making wrong decisions.

Avoid adding states like `NetworkError`, `DatabaseUnavailable`, or `Http500` to domain entities when they describe pure infrastructure. Conversely, do not throw a generic `Exception` for a business outcome like `InsufficientStock` or `QuoteExpired` if users need to understand it and choose a next step.

## 6. Using Scenarios to Check Tactical Design Components

Once you have a scenario set, check whether each model component holds up under real branches.

### 6.1. Entity: Are Identity and Lifecycle Clear?

An entity retains continuous identity across changes. When walking through scenarios, ask:

- Which objects must be tracked across multiple steps?
- Does the identifier stay unchanged when status changes?
- Must an order request be distinguished from a confirmed order?
- Is a payment attempt a separate object?
- Can one order have multiple shipments or multiple refunds?

For example, `Order` preserves identity from creation through completion or cancellation. `PaymentAttempt` may need its own identity to distinguish multiple payment tries. `Shipment` may represent a single dispatch since one order can ship in multiple batches.

If an entity accumulates many optional fields solely for unrelated stages, revisit its lifecycle and model boundaries. Do not split an entity just because it has many fields; it needs a distinct identity, lifecycle, or responsibility.

### 6.2. Value Object: Are Values and Units Protected?

A value object represents a concept defined by values rather than identity. Exception scenarios frequently reveal values needing checks:

- `Money` needs amount and currency; never add two amounts with different currencies without conversion rules.
- `Quantity` needs amount and unit of measure; not every item is sold solely in whole integers.
- `DateRange` or `ValidityPeriod` must define start, end, and boundary rules.
- `Address` may need to be frozen at placement time so profile edits do not alter past orders.
- `ReservationId`, `OrderId`, and `IdempotencyKey` must be distinguished in purpose and uniqueness scope.

Validate values upon creating the value object or at the appropriate boundary. Never let an invalid value travel deep into the model only to fail inside an exception path.

### 6.3. Aggregate: Which Invariants Must Be Protected Together?

An aggregate is the consistency boundary of a domain model. When checking scenarios, look for conditions that must be protected together in a single business change.

For `Order`, sample invariants include:

- A cancelled order cannot transition directly to delivered.
- An order is confirmed only when mandatory policy conditions are met.
- Finalized order lines must preserve quantities and committed amounts at confirmation time.
- Order total must stay consistent with lines, taxes, and discounts under agreed rules.

These invariants are examples; actual business rules must be confirmed. Do not cram all related data into one giant aggregate. Stock reservation rules belong to `Inventory`; detailed shipping statuses belong to `Fulfillment`; payment capture transactions belong to `Payment`. `Order` can store references and reflect only the outcomes relevant to its own lifecycle.

### 6.4. Repository: Retrieving Objects per Domain Need

A repository provides loading and saving for aggregates without coupling the domain model to the database. Verification scenarios reveal real retrieval needs:

- Load `Order` by ID to process a cancellation command.
- Look up a request by idempotency key to prevent duplicate orders.
- Load `PaymentAttempt` by transaction ID to handle late-arriving callbacks.
- Find expiring pending reservations to run release workflows.

Do not build a catch-all repository packed with arbitrary queries just because one scenario reads data. Identify which aggregate owns the state and which lookups genuinely belong to the context's responsibility.

### 6.5. Domain Event: Do Events Accurately Describe What Happened?

A domain event represents a meaningful business fact that has happened, typically named in the past tense. Happy paths and exceptions help pinpoint meaningful events:

- `OrderPlaced`: order request has been recorded.
- `OrderConfirmed`: order was confirmed per policy.
- `ReservationRejected`: reservation request was declined.
- `PaymentDeclined`: payment transaction was declined.
- `OrderCancellationRequested`: customer requested cancellation.
- `OrderCancellationRejected`: cancellation request was denied.
- `ShipmentPartiallyDelivered`: part of the shipment was delivered.

Never emit an event asserting something that has not happened yet. For example, `OrderCancelled` should fire only when the order is actually cancelled; a customer submitting a request may produce only `OrderCancellationRequested`.

Avoid technical event names like `UpdateOrderStatus`. Name events in the business language and clarify timing, subject, and payload needed by consumers. If events cross bounded context boundaries, establish publishing contracts and versioning policies.

### 6.6. Domain Service and Application Service

A business rule may coordinate multiple concepts without naturally belonging to one entity or value object. A domain service can fit there. An application service orchestrates the use case: loading aggregates, calling domain behaviors, coordinating repositories and integration ports, saving outcomes, and publishing events per the architecture.

For instance, an order confirmation application service might call Pricing for a quote, Inventory to reserve stock, and Payment to confirm payment. Internal rules such as “a cancelled order cannot be confirmed” still belong inside the `Order` model. Avoid moving all rules into the application service merely because it coordinates the flow.

## 7. Illustrating How to Check Aggregate Behavior

An `Order` aggregate can expose explicit behaviors instead of letting external code mutate status arbitrarily. Condensed Java illustration:

```java
public final class Order {
    private final OrderId id;
    private OrderStatus status;
    private final List<OrderLine> lines;
    private PriceQuoteId acceptedQuoteId;
    private CancellationReason cancellationReason;

    public void acceptQuote(PriceQuote quote, Instant now) {
        if (status != OrderStatus.DRAFT) {
            throw new InvalidOrderTransition("Only a draft order can accept a quote");
        }
        if (!quote.isValidAt(now)) {
            throw new QuoteExpired(quote.id());
        }
        if (!quote.covers(lines)) {
            throw new QuoteDoesNotMatchOrder(quote.id());
        }

        this.acceptedQuoteId = quote.id();
        this.status = OrderStatus.AWAITING_CONFIRMATION;
    }

    public void confirm(Reservation reservation, PaymentResult payment) {
        if (status != OrderStatus.AWAITING_CONFIRMATION) {
            throw new InvalidOrderTransition("Order is not awaiting confirmation");
        }
        if (!reservation.isActiveFor(id, lines)) {
            throw new ReservationNotValid(reservation.id());
        }
        if (!payment.isAccepted()) {
            throw new PaymentNotAccepted(payment.reference());
        }

        this.status = OrderStatus.CONFIRMED;
    }

    public void requestCancellation(CancellationReason reason) {
        if (!status.canRequestCancellation()) {
            throw new CancellationNotAllowed(id, status);
        }
        this.cancellationReason = reason;
        this.status = OrderStatus.CANCELLATION_REQUESTED;
        // Approving or rejecting the request still depends on the outcome from Fulfillment.
    }
}
```

This snippet merely demonstrates grouping rules into aggregate behaviors. A real design must clarify:

- Whether `Reservation` and `PaymentResult` are passed as verified data or fetched through integration ports.
- How confirmation proceeds after related contexts return outcomes.
- How domain events are recorded and published.
- Whether checking state and saving the aggregate protect against concurrent updates.
- How compensation or continuation is coordinated when a cross-context step fails midway.

What must be verified is that no public `setStatus` method exists to let callers bypass invariants. Every major state transition should pass through a named behavior with clear preconditions.

## 8. Turning Scenarios into Repeatable Tests

Once the model is refined, turn critical scenarios into tests. This ensures the model continues holding true as code evolves.

### 8.1. Using Given–When–Then

A happy-path test example:

```gherkin
Scenario: Confirm order when quote, reservation, and payment are all valid
  Given an order awaiting confirmation
  And a valid price quote matching the order lines
  And Inventory has reserved sufficient stock for the order
  And Payment confirms a successful transaction
  When the system confirms the order
  Then the order moves to Confirmed status
  And the OrderConfirmed event is emitted
```

An exception example:

```gherkin
Scenario: Do not accept an expired quote
  Given an order in Draft status
  And the price quote has expired
  When the system accepts the quote
  Then the order remains in Draft status
  And the business outcome is QuoteExpired
  And no reservation request has been sent to Inventory
```

Adjust these examples to match real quote policies. If the business permits extending quotes or accepting a new price through another flow, the outcome will differ. That exact difference must be confirmed with domain experts.

### 8.2. Testing Aggregate Invariants

An invariant should be testable independently of the UI:

```java
@Test
void cannotAcceptExpiredQuote() {
    Order order = anOrderDraft();
    PriceQuote quote = anExpiredQuote();

    assertThrows(QuoteExpired.class,
        () -> order.acceptQuote(quote, fixedNow()));
}
```

This is a condensed example. Real tests should establish valid initial state, check outputs, and verify that the aggregate is not partially mutated when behavior fails.

### 8.3. Testing Contracts Between Contexts

For cross-context scenarios, verify that:

- Producers publish the agreed schema and semantics.
- Consumers handle known values and have a policy for unknown values.
- Retried requests do not create duplicate business effects.
- Late or repeated events do not roll states backward in violation of rules.
- Timeouts are not mistaken for guaranteed failures.
- Contract changes are caught before deployment breaks consumers.

Do not turn every case into slow, hard-to-diagnose end-to-end tests. Test aggregate behavior at the domain level, use cases at the application level, contracts at boundaries, and keep only representative integration flows.

## 9. How to Find Gaps When the Model Cannot Explain a Scenario

When a scenario cannot pass through the current model, do not immediately add a new attribute or status. Diagnose the root cause in order:

1. **Missing domain understanding:** the team does not yet know the real rule or has not asked the right decision-maker.
2. **Missing terminology:** a concept is hidden under generic labels like `Failed`, `Completed`, or `Valid`.
3. **Missing behavior:** the model holds data only and cannot express decisions or state transitions.
4. **Misplaced invariant:** a rule lives in an aggregate or context that does not own it.
5. **Wrong boundary:** an aggregate or bounded context owns too much or reaches directly into another model.
6. **Missing intermediate state:** the workflow has a waiting, approval, or indeterminate step, yet the model only has success/failure.
7. **Missing recovery mechanism:** the model and use cases fail to explain retries, reconciliation, compensation, or duplicate event handling.

After pinpointing the cause, update the language and rules first, then adjust model structure. A scenario may show the need for a new behavior, aggregate change, value object, contract tweak, or split of responsibilities—not always a new entity.

## 10. Avoiding Two Extremes When Modeling Exceptions

### 10.1. Modeling Only the Happy Path

Overly simplistic models often have a `Pending` state, a `Success` state, a `Failed` state, and a few optional attributes. When real-world cases arrive, developers add flags like `isPaymentFailed`, `isStockUnavailable`, `isPartiallyShipped`, and scattered `if` branches.

As a result, states contradict each other—such as `isCancelled = true` while `isShipped = true` with unclear meaning. Define concepts and transitions in business language and verify which combinations are valid.

### 10.2. Modeling Every Technical Failure as a Domain Branch

At the opposite extreme, the model absorbs every HTTP code, database exception, network glitch, and provider error string. This pollutes domain language with infrastructure details and makes technology changes painful.

Put only business-meaningful outcomes inside the domain model. Handle technical failures in appropriate layers while ensuring uncertain outcomes or potential side effects are safely represented in application workflows.

### 10.3. Selecting Exceptions by Verification Value

A good scenario suite is not the longest one. Prioritize:

- Exceptions that change business decisions.
- Exceptions affecting money, goods, entitlements, or customer commitments.
- Exceptions capable of creating contradictory data or duplicate effects.
- Exceptions that occur frequently or cause heavy losses.
- Exceptions that expose responsibility boundaries across contexts.

Rare cases with severe consequences still require examination. However, do not complicate the model just to represent an event lacking business meaning or better handled at the technical layer.

## 11. Iterative Model Review Process

Apply this loop during a modeling workshop:

```mermaid
flowchart TD
    A[Select business decision] --> B[Write happy path]
    B --> C[Write key exceptions]
    C --> D[Role-play through current model]
    D --> E{Does model explain accurately?}
    E -->|No| F[Spot gaps in terms, rules, behaviors, or boundaries]
    F --> G[Adjust model and record assumptions]
    G --> D
    E -->|Yes| H[Turn scenarios into examples and tests]
    H --> I[Confirm with domain experts]
    I --> J[Update model and agreed decisions]
```

During the workshop, have participants role-play scenarios: customer, sales rep, warehouse manager, accountant, or external system. For each action, record:

- Who has authority to perform it?
- Which facts are used?
- Which rules apply?
- Which object changes state?
- Which event occurred?
- Which context owns the outcome?
- If the action fails midway, what state remains?

If roles disagree on interpretations, preserve the disagreement for exploration instead of forcing premature consensus. It often signals unaligned terminology or multiple context-specific policies.

## 12. Outputs After Verifying the Model

A verification round should produce artifacts usable in ongoing design and development:

1. **Scenario catalog:** happy paths, exceptions, preconditions, actions, and expected outcomes.
2. **Decision tables:** confirmed conditions, outcomes, authority, and exceptions.
3. **Updated domain model:** entities, value objects, aggregates, behaviors, invariants, and domain events.
4. **State map:** valid states, transitions, preconditions, and terminal states.
5. **Updated context map or contracts:** responsibilities and data exchanged between bounded contexts.
6. **Assumptions and open questions list:** unconfirmed items, owners, and review dates.
7. **Verification test suite:** domain tests, use-case tests, contract tests, and representative integration flows.

A scenario template can be written in YAML:

```yaml
scenario_id: ORDER_PAYMENT_DECLINED
name: "Payment declined after stock reservation"
type: business_exception
context: SalesOrder
given:
  - "Order is awaiting confirmation"
  - "Price quote is valid"
  - "Inventory created reservation"
when:
  - "Payment returns Declined outcome"
then:
  - "Order is not yet confirmed"
  - "Payment outcome is recorded per contract"
  - "Reservation is handled per confirmed policy"
rules_to_verify:
  - "Are payment retries allowed?"
  - "How long does the reservation remain valid?"
evidence:
  - "Historical order records"
  - "Payment and reservation policy"
owner: "Sales and Payment business owners"
confidence: "Needs confirmation"
```

## 13. Checklist and Self-Check Questions

Before considering a model ready to implement a major use case, verify:

- [ ] Described the happy path with concrete end-to-end scenarios.
- [ ] Selected exceptions impacting decisions, money, inventory, or customer commitments.
- [ ] Distinguished business exceptions from technical failures and indeterminate outcomes.
- [ ] Identified roles, facts, conditions, and authority for every decision.
- [ ] Verified entity lifecycles and valid state transitions.
- [ ] Identified value objects, units of measure, expirations, and boundary values to protect.
- [ ] Placed invariants inside the owning aggregate or bounded context.
- [ ] Tested duplicate requests, repeated events, late arrivals, and concurrent updates.
- [ ] Clarified recovery, retry, reconciliation, or compensation behaviors where needed.
- [ ] Verified semantics and contracts across contexts.
- [ ] Turned critical scenarios into repeatable tests.
- [ ] Confirmed rules and terminology with domain experts.

Self-check questions:

1. Why is a model that only handles the happy path not enough to call it a good model?
2. A customer cancels an order after goods are handed over to the carrier. Why should `Order` not always transition immediately to `Cancelled`?
3. Inventory times out after creating a reservation. Why should `Order` not conclude that reservation failed?
4. Which model should own the rule “do not reserve beyond allocatable quantity,” and why?
5. An order is delivered in two batches. Which concepts or states need to be examined?
6. Why can `PaymentDeclined` be a business outcome whereas `HttpTimeout` is usually a technical error?
7. A consumer receives the same domain event twice. What must the model and integration mechanism protect?

**Suggested answers:**

- Question 1: The happy path does not reveal boundary conditions, approval authority, waiting states, recovery, or invariants when workflows deviate from expectations.
- Question 2: Fulfillment may have already handed over the parcel, so cancellation must check state and may become a coordinated request, a rejection, or a switch to a return workflow.
- Question 3: A timeout only indicates `Order` received no reply. Inventory may have succeeded; query using the request ID and ensure idempotent retries.
- Question 4: It belongs to Inventory because that context owns quantities, reservations, and allocation rules. `Order` only consumes reservation results via contract.
- Question 5: Examine separate `Shipment` or `Fulfillment` records per batch, line-level statuses, `Order` completion conditions, and payment capture/refund handling.
- Question 6: `PaymentDeclined` expresses a payment decision that can lead to business choices. `HttpTimeout` describes a communication failure without confirming whether the partner completed the action.
- Question 7: The consumer must process idempotently or record processed event IDs; aggregates and workflows must never produce duplicate business effects.

## Conclusion

Verifying a model against happy paths confirms that it supports the primary business journey. Verifying against exceptions uncovers missing rules, states, permissions, invariants, and recovery mechanisms. When you clearly separate business outcomes from technical errors, assign responsibilities properly across entities, value objects, aggregates, and bounded contexts, and turn key scenarios into tests, the model reflects reality more faithfully and can keep evolving alongside organizational knowledge.
