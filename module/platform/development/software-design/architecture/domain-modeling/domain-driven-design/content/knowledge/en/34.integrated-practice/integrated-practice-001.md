# Exploring a Sales Domain from Scenarios and Business Rules

Domain-Driven Design (DDD) begins by deeply understanding the business problem and then
translating that understanding into a shared model and language between domain experts
and the development team. This practice exercise walks through a hypothetical sales domain:
from a customer ordering story, discovering events and rules, identifying subdomains
and bounded contexts, to designing entities, value objects, aggregates, repositories,
domain events, and integration flows.

The goal is to practice evidence-based thinking. Every element in the model must
be able to explain which concept it represents, which rule it protects, and which
context owns responsibility for it. The numbers, policies, and boundaries in the example
are hypothetical for practice; a real business needs to confirm them with a domain
expert before using them as business rules.

## 1. Business Context

Suppose an online retailer sells home appliances via a website and an app.
Customers select products, apply promotions, place orders, make payments, and receive deliveries.
The operations team can handle several exceptions such as out-of-stock items, failed payments,
customer cancellation requests, or invalid delivery addresses.

The business wants to improve three outcomes:

1. Customers can place orders with clear prices and conditions.
2. The system does not confirm an order when stock has not been reserved or payment has not been
   approved.
3. Staff can explain why an order was confirmed, rejected, or cancelled.

The exercise scope focuses on one vertical slice: the customer submits an order request, the system
records the order, reserves stock, requests payment authorization, and confirms the order when all conditions
are met. Refunds, returns, and delivery optimization are identified as related
flows but are not implemented in depth in the first slice.

### 1.1. Initial Assumptions to Confirm

| Assumption | Why it needs confirmation |
|---|---|
| Prices are held for a duration while the customer views a quote | Affects when price is locked |
| An order uses only one currency | Affects Money and total amount |
| Each order line has a positive integer quantity | Affects Quantity and validation |
| An order is only confirmed when stock is reserved and payment is authorized | Affects state transitions |
| Authorize is not equivalent to capture | Affects payment workflow |
| Out-of-stock or failed payment stops the confirmation process | Affects compensation |

These are not yet business facts. Mark them as assumptions until a
domain expert confirms them, provides exceptions, or corrects them.

## 2. Start with Scenarios, Not Classes

An initial story might be told as follows:

> Lan selects an air purifier and two replacement filters. The website displays
> prices, delivery fee, and available promotions. Lan confirms the address, submits
> an order request, and chooses card payment. The system records the order, asks the warehouse
> to reserve stock, and asks the payment gateway to authorize the amount to collect. When both
> steps succeed, the order is confirmed and moves to the delivery process.

Do not rush to turn the story into an Order class. First, ask the
business stakeholders:

- How long is the displayed price held?
- When the price changes between viewing and placing, which price applies?
- Can promotions be combined with each other?
- Does the warehouse reserve stock when the customer clicks place order or after payment?
- If the warehouse reserves stock successfully but payment fails, what happens?
- If payment authorization succeeds but the response arrives late, what happens?
- When is an order considered confirmed?
- Who has the right to cancel an order, and up to which stage can it be cancelled?
- What reason does the customer need to see when an order cannot proceed?

These questions uncover rules, exceptions, and responsibility boundaries. They are the
inputs for model discovery.

## 3. Gather Multiple Scenarios

A single happy path is not enough to understand the domain. Gather normal,
failure, boundary, and operational exception scenarios.

| Scenario | Situation | What to discover |
|---|---|---|
| S1 — Successful order | Stock is reserved and payment is authorized | Order confirmation conditions |
| S2 — Out of stock | One line does not have enough quantity | Is partial reservation allowed? |
| S3 — Payment failed | Bank declines authorization | How is stock released? |
| S4 — Delayed response | Payment processed but callback arrives late | Can duplicate events be received? |
| S5 — Expired price | Customer submits order with an expired quote | Ask customer to confirm new price? |
| S6 — Duplicate order request | Client resends same request due to timeout | Are two orders created? |
| S7 — Cancel after confirmation | Customer requests cancellation before handoff to carrier | How to cancel reservation and handle authorization? |
| S8 — Cancel after dispatch | Package has already been handed off to carrier | Is this order cancellation or a return request? |

For each scenario, record the actor, initial conditions, action, expected outcome,
exceptions, and evidence. If two departments give different answers,
keep that disagreement as an open question instead of arbitrarily choosing one interpretation.

## 4. Identify Who Needs to Join Discovery

A sales domain typically has multiple perspectives:

| Role | Knowledge to elicit |
|---|---|
| Sales/Product Owner | Ordering policies and customer experience |
| Pricing/Merchandising | Pricing, promotions, quote expiration |
| Warehouse/Inventory | Available stock, reservation, release |
| Finance/Payment Operations | Authorize, capture, void, refund, reconciliation |
| Fulfillment | Packing, handoff, delivery |
| Customer Support | Exceptions, lookup, and explaining to customers |
| Developer/Architect | Translating rules into models, contracts, and tests |

It is not necessary to invite everyone to every session. Invite the people who understand the decision
being explored and those responsible for confirming that policy.

## 5. Event Storming for the Ordering Flow

Write events that have happened in past tense. Then find the commands, actors,
policies, and participating systems.

| Order | Command/Trigger | Domain Event that may appear | Interested party |
|---:|---|---|---|
| 1 | SubmitOrder | OrderPlaced | Sales Order |
| 2 | ReserveStock | StockReserved or StockReservationRejected | Inventory |
| 3 | AuthorizePayment | PaymentAuthorized or PaymentAuthorizationFailed | Payment |
| 4 | ConfirmOrder | OrderConfirmed | Sales Order |
| 5 | CreateShipment | ShipmentRequested | Fulfillment |
| 6 | DispatchShipment | ShipmentDispatched | Fulfillment, Sales, Support |

This table is a hypothesis of the event sequence. In a workshop, the order may
differ depending on actual policy. For example, the business might authorize payment
first and then reserve stock, or execute both steps in parallel.

### 5.1. Event Flow Diagram

~~~mermaid
flowchart TD
    A[Customer submits order request] --> B[OrderPlaced]
    B --> C[Process Manager sends ReserveStock]
    B --> D[Process Manager sends AuthorizePayment]
    C --> E[Store reservation result]
    D --> E
    E --> F{Any failure branch?}
    F -->|No| G{Have both succeeded?}
    G -->|Not yet| E
    G -->|Yes| H[ConfirmOrder]
    H --> I[OrderConfirmed]
    F -->|Yes| J{Is the other branch result known?}
    J -->|Not yet| K[Wait for result or timeout]
    K --> J
    J -->|Yes| L[Compensate succeeded branch]
    L --> M[OrderRejected]
~~~

The diagram emphasizes that the two results may not arrive simultaneously. The team needs to define
how to handle when one result arrives first, arrives later, is duplicated, or never arrives.

### 5.2. Find Hotspots

Areas needing deeper exploration might include:

- Does “available stock” include stock already reserved for other orders?
- When a reservation expires, what happens to an order waiting for payment?
- Does a payment timeout mean failure or unknown result?
- Can a callback arrive multiple times?
- Can an order be partially confirmed?
- At what point is the quote price locked?

A hotspot is where the group needs more examples or a decision, not where they need to add a
class immediately.

## 6. Turn Stories into Business Rules

After discovery, separate rules into groups to know where they belong.

### 6.1. Order Rules

| Code | Hypothetical Rule | Type |
|---|---|---|
| ORD-01 | An order must have at least one line item | Order invariant |
| ORD-02 | Quantity of each line must be greater than 0 | OrderLine/Quantity invariant |
| ORD-03 | Lines in an order use the same currency | Order invariant |
| ORD-04 | Line price is a snapshot from an accepted quote | Order creation rule |
| ORD-05 | Order lines cannot be modified after the order is placed | State transition |
| ORD-06 | Only orders pending confirmation can be confirmed | Order invariant |
| ORD-07 | Confirmation requires evidence of stock reservation and payment authorization | Order invariant |

### 6.2. Coordination Rules

| Code | Hypothetical Rule | Where it can be enforced |
|---|---|---|
| FLOW-01 | Only proceed when both Inventory and Payment succeed | Process Manager |
| FLOW-02 | If stock reservation fails, do not confirm the order | Process Manager |
| FLOW-03 | If payment fails after stock reservation, must request stock release | Compensation flow |
| FLOW-04 | If stock reservation fails after payment authorization, must void authorization | Compensation flow |
| FLOW-05 | Duplicate result delivery must not create duplicate side effects | Consumer idempotency |
| FLOW-06 | A timeout is not necessarily a business failure | Integration policy |

### 6.3. Quote Rules

- A quote has an expiration period.
- Prices and promotions in a quote are determined at issuance time.
- When a customer accepts a valid quote, Order stores a commercial snapshot.
- If the quote expires before ordering, the customer needs a new quote per policy.

Do not put every rule into a single Order Aggregate. Intrinsic order rules
belong to Order; pricing policies belong to Pricing; stock belongs to Inventory;
multi-context coordination belongs to a process manager or application workflow.

## 7. Distinguish Invariants, Policies, and Processes

Different types of rules have different enforcement locations:

| Type | Example | Appropriate location |
|---|---|---|
| Invariant | Order cannot have empty lines | Aggregate |
| Value constraint | Quantity must be positive | Value Object |
| Domain policy | Maximum discount per campaign | Pricing Model/Policy |
| Process policy | Wait for both stock reservation and payment authorization | Process Manager |
| Authorization | Which staff can approve exceptions | Application/Security Policy |
| Integration policy | Retry or move message to DLQ | Adapter/Infrastructure |

This is an important step to avoid a giant service containing all conditions
or an Aggregate having to know the internal state of every context.

## 8. Build the Ubiquitous Language

A small glossary for this slice might be:

| Term | Meaning in the example |
|---|---|
| Cart | Set of products a customer is considering, not yet an order |
| Quote | Price quotation with expiration and conditions |
| Order | Commercial commitment recorded after customer places order |
| Order Line | One product type and quantity in an order |
| Reservation | Stock quantity held for a purpose within a time limit |
| Available Stock | Stock available to allocate after subtracting reserved quantities |
| Authorization | Bank/payment provider approves the ability to collect funds |
| Capture | Actually requesting collection of an authorized amount |
| Void | Cancelling an uncaptured authorization |
| Refund | Returning a captured amount |
| Fulfillment | Process of preparing and handing off goods |
| Dispatch | Package has been handed off to the shipping carrier |

These terms may differ across businesses. In particular, do not conflate
authorize with capture, void with refund, or OrderConfirmed with
ShipmentDispatched.

### 8.1. Also Record Terms Not to Use

For example, if the team often calls both authorization and capture “payment success”,
explicitly document why this wording causes ambiguity. A useful glossary not only defines
chosen terms but also points out phrasing that easily leads to misunderstandings.

## 9. Classify Subdomains

Subdomains are a way to partition a domain by business capability. For the hypothetical
retailer, an initial classification might be:

| Subdomain | Role | Hypothetical Classification |
|---|---|---|
| Order Management | Recording and managing purchase commitments | Core |
| Pricing & Promotion | Calculating prices and applying promotions | Core or Supporting |
| Inventory Management | Managing stock and reservations | Supporting or Core |
| Payment Processing | Integrating and managing payments | Generic or Supporting |
| Fulfillment | Preparing and handing off goods | Supporting |
| Customer Identity | Authentication and account management | Generic |

Subdomain types cannot be concluded from names alone. If the business's competitive advantage
is price optimization, Pricing might be Core. If the advantage is fast delivery
with accurate stock, Inventory/Fulfillment might be Core.

Classification must be confirmed by strategy, differentiation capability, and how the business
creates value.

## 10. Propose Bounded Contexts

Subdomain and Bounded Context are not interchangeable concepts. One
subdomain may be implemented by one or more bounded contexts; one
bounded context may support a specific set of capabilities.

For the sales slice, we can examine these contexts:

| Bounded Context | Responsibility | Key Model |
|---|---|---|
| Catalog | Describes products sold | Product, ProductReference |
| Pricing | Calculates quotes and promotions | Quote, Price, Promotion |
| Sales Order | Records purchase commitments | Order, OrderLine |
| Inventory | Stock and reservations | StockItem, Reservation |
| Payment | Authorization, capture, void, refund | Payment, Authorization |
| Fulfillment | Packing and delivery | Shipment, Dispatch |

These boundaries are an initial option to validate. If a small organization can
keep multiple models inside a modular monolith application, there is no need to split
microservices just to have bounded contexts.

## 11. Draw the Context Map

A Context Map illustrates relationships and contract flows between models:

~~~mermaid
flowchart LR
    C[Catalog] -->|Product facts| P[Pricing]
    P -->|Quote| S[Sales Order]
    subgraph Sales["Sales Order Context"]
        S[Order Aggregate]
        PM[Order Process Manager]
        S -->|OrderPlaced| PM
        PM -->|ConfirmOrder| S
    end
    PM -->|ReserveStock| I[Inventory]
    PM -->|AuthorizePayment| Pay[Payment]
    I -->|StockReserved / Rejected| PM
    Pay -->|PaymentAuthorized / Failed| PM
    S -->|OrderConfirmed| F[Fulfillment]
~~~

Order Aggregate and Order Process Manager both reside in the Sales Order Context.
The Aggregate protects order invariants; the Process Manager coordinates the long-running
workflow. Inventory and Payment own their own rules and states. Fulfillment
only receives requests once the order has been confirmed under agreed conditions.

### 11.1. Upstream/Downstream Relationships

In the example:

- Catalog is upstream providing product information to Pricing.
- Pricing provides quotes to Sales Order.
- Sales Order sends requests down to Inventory and Payment.
- Inventory and Payment return results via events.
- Sales Order notifies Fulfillment of OrderConfirmed.

These relationships need defined contracts, ownership, and change-handling procedures.
Do not directly share Entities or database tables of an upstream context.

### 11.2. Using an Anti-Corruption Layer

Sales Order can receive events from Inventory and Payment through adapters. Adapters
translate external contracts into internal types:

- External StockReservedV1 into InventoryReservationConfirmed.
- External PaymentAuthorizedV1 into PaymentAuthorizationConfirmed.

Internal names should reflect Sales Order language. An ACL prevents Sales Order from being
forced to use the raw model or enums of another context.

## 12. Choose an Implementation Slice

To avoid building the entire system at once, choose a use case:

> A customer submits an order request with a valid quote. The system only confirms the order
> when Inventory has reserved sufficient stock and Payment has authorized the exact amount.

This slice is sufficient to validate:

- Quote and price snapshot.
- Order Aggregate.
- Reservation and authorization contracts.
- Process Manager.
- Domain Events and Integration Events.
- Eventual consistency and compensation.
- Repositories and tests.

Features such as product search, account management, dashboards, and delivery
optimization can be integrated later via separate contracts.

## 13. Order State Model

An initial state machine:

~~~mermaid
stateDiagram-v2
    [*] --> PendingConfirmation
    PendingConfirmation --> Confirmed: stock reserved + payment authorized
    PendingConfirmation --> Rejected: prerequisite failed
    Confirmed --> CancellationPending: cancel accepted
    CancellationPending --> Cancelled: compensation completed
    Rejected --> [*]
    Cancelled --> [*]
~~~

In the first slice, focus on PendingConfirmation, Confirmed, and
Rejected. CancellationPending/Cancelled are kept to indicate the direction for extension;
actual cancellation rules must be confirmed by a domain expert, especially when a shipment
has already been dispatched.

An order should not have disconnected boolean flags like isConfirmed, isRejected,
isCancelled if they allow contradictory state combinations. State
must reflect a meaningful lifecycle.

## 14. Define Aggregate Boundaries

An Aggregate is a consistency boundary protecting invariants. In this slice:

### Sales Order Aggregate

Owns:

- OrderId.
- CustomerId or customer reference.
- Quote reference and accepted price snapshot.
- OrderLines.
- Currency and total amount.
- OrderStatus.
- Evidence required to confirm the order.

Does not own:

- Entire Product Catalog.
- Current stock quantities.
- Full payment transactions.
- Shipment and tracking history.

Order only references other Aggregates by ID or necessary snapshot data.
Each context protects its own invariants.

### 14.1. Why Not Create One Giant SalesTransaction Aggregate?

If one Aggregate contained Order, StockItem, Payment, and Shipment, every update
would tend to pass through one consistency boundary. This is unsuitable
when contexts have independent databases, lifecycles, and rates of change.

Multi-context workflows should be coordinated using events/commands and eventual
consistency. Do not force a distributed workflow into an artificial ACID
transaction.

## 15. Create Value Objects for Meaningful Data

Certain values require their own semantics:

- OrderId: order identifier.
- CustomerId: customer identifier.
- ProductReference: product reference.
- Money: monetary amount always paired with currency.
- Quantity: valid quantity.
- QuoteId: quote reference.

Money example:

~~~java
public record Money(BigDecimal amount, Currency currency) {
    public Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount must not be negative");
        }
    }

    public Money add(Money other) {
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException("Currency mismatch");
        }
        return new Money(amount.add(other.amount), currency);
    }

    public Money multiply(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
        return new Money(amount.multiply(BigDecimal.valueOf(quantity)), currency);
    }
}
~~~

In a real system, scale, rounding, tax, and monetary representation rules
must follow the currency and accounting policies. Never casually use double for money.

### 15.1. Quantity

~~~java
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
~~~

Quantity ensures the positive-quantity rule is enforced wherever the value is created.
If the product category allows selling by weight or decimal quantities, the type
and rules must change according to actual business rules.

## 16. Design OrderLine and Order Aggregate

OrderLine is a component belonging to the lifecycle of Order in the example. Unit price
is stored as a snapshot so the order price does not change when Pricing updates later.

~~~java
public record OrderLine(
        ProductReference product,
        String productNameSnapshot,
        Quantity quantity,
        Money unitPrice
) {
    public OrderLine {
        Objects.requireNonNull(product);
        Objects.requireNonNull(productNameSnapshot);
        Objects.requireNonNull(quantity);
        Objects.requireNonNull(unitPrice);
        if (productNameSnapshot.isBlank()) {
            throw new IllegalArgumentException("Product name snapshot is required");
        }
    }

    public Money subtotal() {
        return unitPrice.multiply(quantity.value());
    }
}
~~~

Aggregate:

~~~java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final QuoteId quoteId;
    private final List<OrderLine> lines;
    private final Money total;
    private OrderStatus status;
    private ConfirmationEvidence confirmationEvidence;
    private OrderRejectionReason rejectionReason;

    private Order(
            OrderId id,
            CustomerId customerId,
            QuoteId quoteId,
            List<OrderLine> lines,
            Money total
    ) {
        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.quoteId = Objects.requireNonNull(quoteId);
        this.lines = List.copyOf(lines);
        this.total = Objects.requireNonNull(total);
        this.status = OrderStatus.PENDING_CONFIRMATION;
    }

    public static Order place(
            OrderId id,
            CustomerId customerId,
            QuoteId quoteId,
            List<OrderLine> lines
    ) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("Order must contain a line");
        }

        Currency currency = lines.get(0).unitPrice().currency();
        Money total = new Money(BigDecimal.ZERO, currency);

        for (OrderLine line : lines) {
            if (!currency.equals(line.unitPrice().currency())) {
                throw new IllegalArgumentException("Mixed currencies are not allowed");
            }
            total = total.add(line.subtotal());
        }

        return new Order(id, customerId, quoteId, lines, total);
    }

    public void confirm(ConfirmationEvidence evidence) {
        requireStatus(OrderStatus.PENDING_CONFIRMATION);
        this.confirmationEvidence = Objects.requireNonNull(evidence);
        this.status = OrderStatus.CONFIRMED;
    }

    public void reject(OrderRejectionReason reason) {
        requireStatus(OrderStatus.PENDING_CONFIRMATION);
        this.rejectionReason = Objects.requireNonNull(reason);
        this.status = OrderStatus.REJECTED;
    }

    private void requireStatus(OrderStatus expected) {
        if (status != expected) {
            throw new InvalidOrderState(status, expected);
        }
    }

    public OrderId id() {
        return id;
    }

    public Money total() {
        return total;
    }

    public OrderStatus status() {
        return status;
    }
}
~~~

This is condensed illustrative code. In a real implementation, a factory needs to verify that
the quote is authenticated and still valid in the appropriate Application/Domain Policy;
the Aggregate records OrderPlaced upon creation and OrderConfirmed/OrderRejected after
state transitions so the Unit of Work writes events to the Outbox in the same transaction.
The line list and values must be protected as immutable. Do not let the
client send a total that is trusted without recalculating from verified snapshots.

The example total sum only sums line subtotals. If the quote has discounts,
taxes, or delivery fees, those snapshot components must be stored and confirmed Pricing
rules applied instead of treating line sum as the final total.

### 16.1. Confirmation Evidence

~~~java
public record ConfirmationEvidence(
        ReservationId reservationId,
        PaymentAuthorizationId authorizationId
) {
    public ConfirmationEvidence {
        Objects.requireNonNull(reservationId);
        Objects.requireNonNull(authorizationId);
    }
}
~~~

Order is only confirmed when the application workflow has received both successful
evidences. The Aggregate does not call Inventory or Payment directly.

## 17. Do Confirmation Rules Belong to the Aggregate or Process Manager?

There are two levels of rules:

- Order Aggregate protects intrinsic state: only a pending order can be
  confirmed; evidence must include both reservation and authorization.
- Process Manager tracks cross-context progress: which results have been received,
  which results are still pending, when to confirm or compensate.

Do not put all of Inventory's and Payment's states into Order just so the
order can coordinate itself. Process Manager is the right place for long-running
workflow state.

## 18. Design the Process Manager

Process Manager tracks two asynchronous branches:

~~~mermaid
stateDiagram-v2
    [*] --> WaitingForResults
    WaitingForResults --> ReadyToConfirm: both prerequisites succeeded
    WaitingForResults --> FailureObserved: one prerequisite failed
    FailureObserved --> Compensating: other result known or timeout policy applied
    ReadyToConfirm --> Completed: OrderConfirmed
    Compensating --> Failed: compensation completed
~~~

It needs to store:

- OrderId and correlationId.
- Reservation result.
- Payment authorization result.
- Processed eventIds.
- Workflow status.
- Timeout and retry timestamps if needed.

When both succeed, the Process Manager sends ConfirmOrder. When one branch fails,
it must not assume the other branch has stopped. It records the failure, waits for the
remaining result or applies a timeout policy, and then requests releasing the reservation
or voiding the authorization if that operation had succeeded.

### 18.1. Handling Out-of-Order Events

PaymentAuthorized may arrive before StockReserved. The Process Manager stores the payment
result and waits for inventory. When StockReserved arrives, it checks both
conditions before sending ConfirmOrder.

If the same event is redelivered, eventId helps detect duplicates. If two
different events conflict about the same reservation or authorization, the workflow
must apply a conflict-handling policy instead of silently overwriting.

## 19. Domain Events and Integration Events

A Domain Event describes a meaningful event inside the Sales Order Context. An Integration
Event is a contract published to other contexts.

~~~java
public record OrderPlaced(
        OrderId orderId,
        CustomerId customerId,
        Money total,
        List<OrderLine> lines,
        Instant occurredAt
) {
    public OrderPlaced {
        lines = List.copyOf(lines);
    }
}
~~~

Integration Events can use data types independent of the Java domain:

~~~java
public record OrderPlacedV1(
        String orderId,
        String customerReference,
        String totalAmount,
        String currency,
        Instant occurredAt,
        List<OrderLineV1> lines
) {}

public record OrderLineV1(
        String productReference,
        int quantity
) {}
~~~

The payload needs the order lines so Inventory knows which products and quantities to reserve.
An envelope can carry eventId, eventType, schemaVersion, and correlationId; the payload
is OrderPlacedV1. A mapper converts each OrderLine to OrderLineV1. Do not serialize
the Aggregate directly or expose persistence entities to the message broker.

### 19.1. Events Must Express What Happened

Event names should describe events that occurred, such as OrderPlaced, OrderConfirmed,
StockReserved, PaymentAuthorized. Commands like PlaceOrder or ReserveStock
describe a request to perform an action.

Do not name an event ReserveStockRequested if the actual meaning is merely a
command being sent. An event like OrderPlacementRequested can exist if that is truly
a recorded fact, but it must be clearly defined.

## 20. Repository per Aggregate Root

A domain repository provides access to Aggregates without letting Application
depend on database details:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

A repository does not need methods for each table or each OrderLine. If you need
to query lists for UI screens, a separate query service/read model can be used.

## 21. Application Service Orchestrating the Use Case

The Application Service receives a command, fetches a verified quote, creates the Order, and saves
the Aggregate. Cross-context steps are triggered via outbox/events or a
Process Manager.

~~~java
public record PlaceOrderCommand(
        QuoteId quoteId,
        String idempotencyKey
) {}

public final class PlaceOrderService {
    private final QuoteGateway quotes;
    private final OrderRepository orders;
    private final OrderIdGenerator ids;
    private final CurrentCustomer currentCustomer;

    public PlaceOrderService(
            QuoteGateway quotes,
            OrderRepository orders,
            OrderIdGenerator ids,
            CurrentCustomer currentCustomer
    ) {
        this.quotes = quotes;
        this.orders = orders;
        this.ids = ids;
        this.currentCustomer = currentCustomer;
    }

    public OrderId handle(PlaceOrderCommand command) {
        CustomerId customerId = currentCustomer.id();
        VerifiedQuote quote = quotes.getValidQuote(
                command.quoteId(),
                customerId
        );

        Order order = Order.place(
                ids.next(),
                customerId,
                quote.quoteId(),
                quote.toOrderLines()
        );

        orders.save(order);
        return order.id();
    }
}
~~~

CurrentCustomer obtains CustomerId from the authenticated identity; the API does not trust an
arbitrary customerId sent by the client. The example omits transaction, outbox, and
idempotency handling to clarify the flow.
In a real system, the idempotency check and saving both Order and Outbox Message
must be protected by an appropriate local transaction. QuoteGateway is a port; an adapter
calls the Pricing contract and translates the result into internal types.

## 22. Complete Integration Flow

A sequence might look like:

~~~mermaid
sequenceDiagram
    actor Customer
    participant API as Sales API
    participant Sales as Sales Order
    participant PM as Order Process Manager
    participant Inv as Inventory
    participant Pay as Payment
    participant Ful as Fulfillment

    Customer->>API: Submit order with QuoteId
    API->>Sales: PlaceOrder
    Sales->>Sales: Validate quote and create Order
    Sales-->>PM: OrderPlaced
    PM->>Inv: ReserveStock
    PM->>Pay: AuthorizePayment
    Inv-->>PM: StockReserved
    Pay-->>PM: PaymentAuthorized
    PM->>Sales: ConfirmOrder with evidence
    Sales->>Sales: Order.confirm()
    Sales-->>Ful: OrderConfirmed
~~~

If Inventory or Payment fails, the Process Manager does not send ConfirmOrder.
It sends the appropriate compensation request:

| Existing Result | Failed Result | Compensation |
|---|---|---|
| StockReserved | PaymentAuthorizationFailed | Release reservation |
| PaymentAuthorized | StockReservationRejected | Void authorization |
| Both succeeded | ConfirmOrder fails due to state conflict | Investigate and compensate per policy |

This is a Saga/process workflow with local transactions and compensating actions. It
does not provide atomic rollback across multiple contexts.

## 23. Idempotency and Consistency

Clients may resend PlaceOrder due to timeouts. Brokers may redeliver events.
Payment providers may send callbacks multiple times. The system needs keys and
rules to prevent duplicate side effects:

- idempotencyKey for order placement requests from clients.
- eventId for message deduplication.
- providerTransactionId for payment callbacks.
- reservationId for stock reservation/release operations.
- Appropriate unique constraints in the database.

Strong consistency is protected within each context's Aggregate transaction.
Across contexts, the system typically uses eventual consistency and observable
workflow states.

Do not reply “order confirmed” right when only OrderPlaced has been recorded if the
contract with the customer defines confirmation as both stock and payment being ready. You can
return PendingConfirmation status and update when OrderConfirmed occurs.

## 24. API Reflecting the Use Case

The public API might provide:

~~~http
POST /orders
Idempotency-Key: checkout-2026-0001
Content-Type: application/json
~~~

~~~json
{
  "quoteId": "quote-456"
}
~~~

Initial response:

~~~http
HTTP/1.1 202 Accepted
Location: /orders/order-789
~~~

~~~json
{
  "orderId": "order-789",
  "status": "PENDING_CONFIRMATION"
}
~~~

If confirmation processing is synchronous and fast per business requirements, the response can
be 201 Created. For asynchronous workflows, 202 is appropriate when the resource has been
accepted but the workflow is not yet complete.

Do not let the client send totalAmount and trust it as the price to charge. The client sends
QuoteId; Sales verifies the quote with Pricing and builds a snapshot from the accepted
data.

## 25. Persistence and Transactional Outbox

In Sales Order, saving the Order and writing the OrderPlaced message should happen in the
same local database transaction. Outbox Publisher reads messages after commit and
sends them to the broker.

~~~mermaid
flowchart TD
    A[PlaceOrder use case] --> T[Sales DB transaction]
    T --> O[Save Order]
    T --> B[Insert Outbox OrderPlaced]
    O --> C[Commit]
    B --> C
    C --> P[Outbox Publisher]
    P --> M[(Message Broker)]
    M --> R[Process Manager]
~~~

Outbox avoids the scenario where the Order commits but the message is lost because the application
crashes before publishing. It does not guarantee a message is delivered exactly once.
Consumers still need idempotency.

## 26. Testing from Rules to Integration

Do not write just one large end-to-end test. Layer tests according to
what needs to be proven.

### 26.1. Unit Tests for Value Objects

~~~java
@Test
void moneyCannotBeAddedAcrossCurrencies() {
    Money vnd = new Money(
            new BigDecimal("10000"),
            Currency.getInstance("VND")
    );
    Money usd = new Money(
            new BigDecimal("10"),
            Currency.getInstance("USD")
    );

    assertThrows(IllegalArgumentException.class, () -> vnd.add(usd));
}
~~~

### 26.2. Unit Tests for Aggregates

~~~java
@Test
void orderCannotBeConfirmedWithoutPendingState() {
    Order order = anOrderInPendingConfirmation();
    order.confirm(validConfirmationEvidence());

    assertThrows(
            InvalidOrderState.class,
            () -> order.confirm(validConfirmationEvidence())
    );
}
~~~

This test protects against confirming an already Confirmed order again. Add
tests for empty orders, mismatched currencies, invalid quotes, and rejecting
from invalid states.

### 26.3. Testing the Process Manager

Verify:

- StockReserved arrives before PaymentAuthorized: not yet confirmed.
- PaymentAuthorized arrives before StockReserved: not yet confirmed.
- Both arrive: ConfirmOrder sent exactly once.
- One side fails: compensation sent for the succeeded side.
- Duplicate event: no duplicate command sent.
- Late event arriving after workflow has ended: handled per policy.

### 26.4. Contract Tests

Producers verify Integration Events match the schema and semantics. Consumers verify
they can parse supported versions and map to internal commands. Changes to
fields, units, or meaning must be verified with consumers.

### 26.5. Integration Tests

Use an appropriate database and broker to verify:

- Order and Outbox commit/rollback together.
- Publisher dispatches messages after commit.
- Consumer receives messages and records Inbox entries.
- Retry or redelivery does not create duplicate side effects.
- Routing key, topic, serializer, and acknowledgement are properly configured.

## 27. Acceptance Examples for the Slice

The following examples can be used in workshops, specifications, or
acceptance tests:

~~~gherkin
Feature: Confirm an order

  Scenario: Confirm when stock and payment are ready
    Given a valid quote for the customer
    And all requested stock can be reserved
    And payment authorization succeeds
    When the customer places the order
    Then the order eventually becomes Confirmed

  Scenario: Reject when stock is unavailable
    Given a valid quote for the customer
    And at least one order line cannot be reserved
    When the customer places the order
    Then the order does not become Confirmed
    And any successful payment authorization is voided

  Scenario: Release stock when payment authorization fails
    Given a valid quote for the customer
    And all requested stock has been reserved
    When payment authorization fails
    Then the order does not become Confirmed
    And the reservation is released

  Scenario: Retry the same placement request
    Given a placement request with an idempotency key
    When the same request is submitted again
    Then the same order result is returned
    And no second order is created
~~~

These scenarios are specifications of the assumptions in this exercise. A domain expert must confirm
the order, states, and compensation outcomes before using them in production.

## 28. Tracking Progress and Operations

An asynchronous workflow needs to be observable. Record correlationId across
commands, events, and logs to investigate a specific order.

Useful metrics:

- Number of orders in PendingConfirmation.
- Time from OrderPlaced to OrderConfirmed.
- Reservation failure rate.
- Payment authorization failure rate.
- Number of timed-out workflows.
- Retry counts and duplicate events.
- Failed compensations count.
- Number of messages sent to dead-letter queue.

Metrics do not replace the business model. They show how the system is executing
the modeled process and help the team discover new situations to explore.

## 29. Documenting Decisions and Open Questions

After a workshop, do not only save diagrams. Document:

~~~text
Decision:
  Order is confirmed only after stock reservation and payment authorization.

Evidence:
  Operations examples from successful and failed orders.

Model impact:
  Order has PendingConfirmation, Confirmed and Rejected states.
  A process manager coordinates Inventory and Payment.

Open questions:
  Does the business allow partial fulfillment?
  How long may a stock reservation remain active?
  When is payment captured?
  What is the cancellation cutoff?

Owner:
  Sales Operations / Finance / Warehouse, depending on question.
~~~

Decisions should have owners and evidence. Open questions should have someone responsible
for finding the answer; otherwise, assumptions easily linger indefinitely in code.

## 30. Discovery and Implementation Plan by Slice

A feasible plan can be structured as follows:

| Phase | Activities | Output |
|---|---|---|
| 1. Discovery | Interviews, gathering S1-S8, Event Storming | Scenarios and hotspots |
| 2. Language | Aligning terminology, noting ambiguous words | Ubiquitous Language |
| 3. Strategic design | Subdomain classification, proposing contexts | Context Map |
| 4. Rules | Separating invariants, policies, and workflows | Rule catalogue |
| 5. Tactical model | Designing Value Objects, Order Aggregate | Domain model |
| 6. Application | PlaceOrder, Process Manager, repositories | Use case flow |
| 7. Integration | Contracts, Outbox/Inbox, compensation | Integration design |
| 8. Verification | Unit, acceptance, contract, integration tests | Model evidence |
| 9. Feedback | Operational observation, reviewing exceptions | New learning backlog |

This is not a rigid sequence. If while writing tests the team discovers that the
Reservation concept is unclear, return to discovery instead of forcing code completion around
a wrong model.

## 31. Questions to Bring Back to Domain Experts

Before considering the model trustworthy, confirm:

1. How long is a quote held, and what invalidates a quote?
2. Can prices change after a customer submits PlaceOrder?
3. Can a single order contain multiple currencies?
4. Is partial quantity reservation allowed?
5. How are expired reservations handled?
6. Can a payment timeout be queried again or must it be re-authorized?
7. When are funds captured?
8. Under what circumstances is order cancellation allowed?
9. After dispatch, is the process cancellation or return?
10. How long does a customer see the PendingConfirmation state?
11. Who has authority to override an automatic failure?
12. Which decisions require audit logging and reasons?

This is a discovery checklist, not pre-made answers. A good model
must reflect the business's confirmed answers.

## 32. Common Design Mistakes in This Practice

### Starting from the Database Schema

A list of tables does not clarify events, actions, and invariants. Start from
scenarios and rules.

### One Order Aggregate Containing Every Context

Order should not own stock, payment transactions, and shipments. Keep
Aggregate boundaries aligned with ownership and consistency.

### Confirming the Order Immediately on Request

OrderPlaced and OrderConfirmed are two different business facts in this example.
Do not merge them when asynchronous conditions remain.

### Using a Generic Payment Status

Authorize, capture, void, and refund have different meanings. Use the right terms to
avoid mishandling money.

### Putting Workflow Logic in the Aggregate

Aggregates protect intrinsic invariants. Process Managers track progress across
multiple contexts.

### Calling Another Context's Database Directly

Communicate through contracts and adapters. Do not access internal tables to take a
shortcut.

### Treating a Message Broker as Exactly-Once

Design for redelivery, retries, and idempotency. Do not rely on the assumption that a message
arrives only once.

### Splitting Microservices Too Early

A Bounded Context is a model boundary. Multiple contexts can be deployed inside a
modular monolith before there is an operational reason to split services.

## 33. Practice Exercises

Use the case above to complete a full DDD cycle yourself:

### Exercise A — Discovery

- Write three additional exception scenarios.
- Conduct hypothetical interviews with three roles: Sales, Warehouse, and Finance.
- Record at least five questions lacking evidence.

### Exercise B — Language

- Create a glossary for at least ten terms.
- Find three words that could have different meanings between two contexts.
- Propose naming for events and commands.

### Exercise C — Strategic Design

- Reclassify subdomains based on a specific retailer's strategy.
- Draw a Context Map and mark upstream/downstream.
- Explain why each context owns its own model.

### Exercise D — Tactical Design

- Define Order invariants.
- Write Money, Quantity, and OrderLine.
- Choose Aggregate boundaries.
- Write tests for confirm and reject.

### Exercise E — Integration

- Design the event contract for OrderPlaced.
- Write the Process Manager flow.
- Describe compensation when one branch fails.
- Define idempotency keys and eventId.

### Exercise F — Review

- Pick one initial assumption and replace it with new evidence.
- Describe how the model changes.
- Update the acceptance examples and corresponding tests.

## 34. Comprehensive Model Evaluation Checklist

~~~text
Discovery
  [ ] Clear business outcome and scope
  [ ] Happy paths, failure paths, and edge cases covered
  [ ] Rules confirmed by domain expert
  [ ] Assumptions and open questions recorded separately

Strategic design
  [ ] Subdomains classified with justification
  [ ] Bounded Contexts have clear model ownership
  [ ] Context Map shows contracts and dependencies
  [ ] Microservices not inferred solely from context boundaries

Language
  [ ] Terms have definitions and examples
  [ ] Commands distinguished from events
  [ ] Authorize/capture/void/refund are unambiguous

Tactical design
  [ ] Entities have meaningful identity
  [ ] Value Objects enforce value constraints
  [ ] Aggregates protect invariants
  [ ] Repositories operate per Aggregate Root
  [ ] Domain Events reflect business facts

Integration
  [ ] Cross-context contracts are versioned
  [ ] Asynchronous workflows have durable state
  [ ] Retries and duplicates are handled
  [ ] Compensation has clear rules
  [ ] Outbox/Inbox considered

Verification
  [ ] Unit tests protect invariants
  [ ] Acceptance tests express scenarios
  [ ] Contract tests protect integration
  [ ] Integration tests verify adapters

Continuous learning
  [ ] Decisions have evidence and owners
  [ ] Production feedback returns to learning backlog
  [ ] Model, code, tests, and documentation are updated together
~~~

## 35. Conclusion

Exploring a sales domain with DDD is a journey from real scenarios to
rules, from rules to a shared language, from language to model boundaries, and
from the model to code and tests. Event Storming helps the team see behavior;
subdomains and bounded contexts help establish focus and ownership; tactical
design helps protect invariants; Integration Events and Process Managers help
contexts coordinate without sharing a giant Aggregate.

The model in this article is a testable practical hypothesis, not a
blueprint applicable to every retailer. The value of DDD lies in the team continuously
confirming, refining, and deepening the model with domain experts based on business
evidence. When every decision has corresponding language, examples, code, and tests,
the development team can change the system while preserving business meaning.
