# Defining Boundaries Around Business Capabilities and Owned Decisions

A good software boundary makes each component responsible for a meaningful piece of work, keeps the rules belonging to that work within it, and collaborates with other components through clear contracts. When boundaries are placed arbitrarily along technical layers, folder structures, or team org charts, a small business change can force many modules to be edited together. To reduce cascading impact, components need to be defined around **business capabilities** and **the decisions each component must own**.

In loose coupling design, a boundary is not merely a dividing line in source code. It determines which data and rules belong to a component, which component holds decision-making authority, which contracts parties use to communicate, and which changes can remain internal. A well-placed boundary typically increases internal cohesion and reduces unnecessary coupling between components.

## 1. Starting from Business Capabilities

A **business capability** describes what an organization or system must be able to perform to produce a valuable outcome. For example, an e-commerce system may have capabilities such as product catalog management, order intake, pricing, payment processing, inventory management, and fulfillment/delivery.

Business capabilities answer the question "what must the system be able to do?" rather than "what technology is the system using?" or "which team owns which screen?". Therefore, capabilities are often a useful starting point for discovering software boundaries.

For example, a sales system can be described by the following capabilities:

| Capability | Business outcome to produce | Related rules |
|---|---|---|
| Catalog management | Buyers browse products available for sale | Product publication, categorization, and descriptions |
| Order intake | Purchase requests become valid orders | Item validation, address checks, order status |
| Pricing | Determine the amount the customer must pay | Prices, discounts, taxes, and fees |
| Payment | Record payment capture or refund outcomes | Transaction state, reconciliation, idempotency handling |
| Inventory management | Track stock quantities available for allocation | Reservation, dispatch, restocking |
| Delivery | Deliver ready orders to recipients | Address, shipping method, shipment status |

These capabilities can collaborate with one another, yet each capability has its own goal and rules. You should not assume every row in the table must become a microservice. Capabilities are a basis for discovering responsibilities; deciding whether to split modules, processes, or services also depends on scale, risk of change, deployment requirements, and operational cost.

### Capabilities Differ from UI Features

A single screen can display data from multiple capabilities. For instance, an order details screen might pull order information, payment status, inventory status, and delivery status. The fact that data appears on the same page does not mean it belongs to the same ownership boundary.

Similarly, a single user action can trigger multiple capabilities. Clicking the "Place Order" button might trigger order validation, stock reservation, and payment initiation. Boundaries should reflect the responsibilities and rules of the participating capabilities rather than lumping everything into the button event handler component.

## 2. Identifying Decisions That Must Be Owned

A component needs ownership over the decisions it is responsible for keeping consistent. Decisions here include business rules, state transitions, request acceptance criteria, and how data is interpreted.

For example, the inventory management capability needs to decide whether an item has sufficient stock available for reservation. The ordering service can request a reservation, but it should not directly read and mutate inventory counts to bypass the decision of the component that owns inventory.

You can identify decisions to be owned using these questions:

- Which component best understands this business rule?
- Which component holds the authoritative data to make the decision?
- If the rule changes, which part of the code should be responsible for updating it?
- Which component must protect the data's invariants?
- Who has authority to accept, reject, or transition state?
- Which outcomes do other components need to know to continue their work?

A rule should have one primary place of responsibility. This does not mean the entire system checks the rule at only one point. Other layers may perform preliminary input validation or access-control checks, but the authoritative business decision must reside in the component that owns the rule.

### Example: Who Decides Whether an Order Can Be Confirmed?

Suppose an order can only be confirmed when:

- It contains at least one valid item.
- Prices and discounts are calculated according to current policy.
- Stock can be reserved.
- Buyer information satisfies ordering requirements.

You should not let the UI, payment service, and shipping service each independently conclude whether an order is valid. The order intake capability should own order state and the rules for transitioning an order to the confirmed state. It can request pricing or stock reservation from other components and use their results according to contracts.

The responsibility diagram might look like this:

~~~text
Order request
      |
      v
Order capability
  |       |        |
  |       |        +--> Request stock reservation
  |       +-----------> Request price calculation
  +-------------------> Check order rules
      |
      v
Decision to confirm or reject order
~~~

The Order capability owns decisions regarding order status. The inventory component owns reservation decisions; the pricing component owns price calculation. Each party provides a capability through a contract, while the order placement workflow coordinates those outcomes.

## 3. Grouping Highly Cohesive Responsibilities

**Cohesion** reflects how well responsibilities inside a component serve a single meaningful goal. A highly cohesive module usually centers on a related set of rules, data, and behaviors.

For example, an inventory module might own:

- Available quantities and reserved quantities.
- Rules for reserving, releasing, and confirming stock dispatch.
- The state of a reservation.
- How duplicate reservation requests are handled.
- Events reflecting inventory changes.

These responsibilities all serve the inventory management capability. If reservation logic is scattered across `OrderService`, `CheckoutService`, and `InventoryService`, multiple components may make decisions about the same state without clear ownership.

A sign of low cohesion is a module containing weakly related functions, each changing for a different set of reasons. For example, a module named `CommonService` that formats currency, decides refund eligibility, sends emails, and updates stock. A generic name can hide the fact that the module bundles multiple different capabilities.

Conversely, you should not group everything related to a noun into a single module. "Order" may touch pricing, payment, inventory, and delivery, yet each part has its own rules and rate of change. Examine specific responsibilities and decisions rather than looking solely at entity names.

## 4. Setting Boundaries by Data Ownership and Invariants

Data often indicates where clear boundaries are needed. The component that owns data must take responsibility for maintaining that data's invariants.

An **invariant** is a condition that must always remain true for valid state. For example:

- Reserved stock quantity must not exceed allocatable quantity.
- Order total must stay consistent with line items, taxes, and discounts under applied policies.
- A confirmed payment transaction cannot be recorded as if it never occurred.
- A delivered order cannot revert to an unprocessed state without a valid business workflow.

If multiple modules write directly to the same table or mutate state concurrently, invariant ownership becomes ambiguous. One component might update data without running the rules of the other component. This increases implicit coupling to table schemas and execution order.

One design approach is to have the data-owning module expose business-meaningful operations:

~~~ts
interface Inventory {
  reserve(
    orderId: string,
    items: Array<{ productId: string; quantity: number }>
  ): Promise<ReserveResult>;

  releaseReservation(orderId: string): Promise<void>;
}
~~~

Consumers request reserving or releasing stock through the contract. Inventory checks availability and protects its own rules. Consumers do not need to know how inventory tables are stored or the formula for calculating sellable quantity.

Data ownership does not necessarily correspond to a separate database. A modular monolith can still share a single physical database, while restricting write and access rights through APIs or the owning module. Logical boundaries must be clear before considering infrastructure separation.

## 5. Distinguishing Business Policy from Execution Mechanism

A boundary often becomes loose and leaky when business policy is mixed with technical details. **Policy** defines what should happen and under what conditions; **mechanism** is how that decision is carried out with concrete technology.

For example:

- Payment policy: only mark an order as paid after receiving a valid confirmation result.
- Payment mechanism: call a payment gateway SDK, send an HTTP request, and transform the response.
- Reservation policy: disallow allocations exceeding available stock.
- Inventory storage mechanism: query and update the database within a transaction.

A business capability should own the policies belonging to it. Technical details should sit behind a contract so they can be changed or replaced without altering business rules.

~~~ts
interface PaymentGateway {
  charge(amount: number, currency: string): Promise<PaymentResult>;
}

class CheckoutService {
  constructor(private readonly gateway: PaymentGateway) {}

  async completePayment(order: Order): Promise<void> {
    const result = await this.gateway.charge(
      order.total,
      order.currency
    );

    if (!result.accepted) {
      throw new PaymentRejectedError();
    }

    order.markPaid(result.transactionId);
  }
}
~~~

`CheckoutService` orchestrates the payment workflow rules and decides when an order is marked paid. `PaymentGateway` provides transaction execution capability through a contract. Concrete adapters can use different payment providers or test environments.

This applies Dependency Inversion: high-level policy depends on an abstraction describing the required capability, while technical adapters implement the contract. Dependency Injection supplies the adapter at the application assembly point. When changing SDKs or environments, the business logic does not need to know the details of that change.

## 6. Identifying Boundaries via Reasons and Pace of Change

Two groups of rules can live in the same module if they typically change together and serve a shared goal. Conversely, if two parts change for independent reasons, have different domain languages, or have different owners, that is a signal to examine the boundary.

For example, discount policy may change with marketing campaigns, whereas payment gateway integration changes with technical providers. If both parts sit in one large class, a campaign change could end up touching payment integration code or vice versa.

Some useful signals:

| Signal | Analysis question | Meaning for boundaries |
|---|---|---|
| Reason to change | Do the two parts frequently change for the same requirement? | Independent reasons to change suggest different responsibilities |
| Ubiquitous language | Do owners use the same terms and rules? | Different languages may reflect different models |
| Data ownership | Who has authority to update and protect invariants? | Need to identify the authoritative owner |
| Consistency | Which decisions require the same transaction or immediate state? | Indicates scope requiring tight coordination |
| Deployment cadence | Do parts need independent releases? | May require separate deployment boundaries |
| Access permissions | Are different groups or roles allowed to view/edit data differently? | Boundaries can support access control |
| Load and operations | Does a capability have distinct scaling or availability needs? | May be a reason to separate processes or services |

No single signal determines a boundary by itself. For instance, two different teams do not automatically require two services; two parts with different deployment cadences may still be managed as separate modules within the same application. You must weigh communication, deployment, observability, and error-handling costs simultaneously.

## 7. Boundaries Do Not Mean Microservices

Boundaries can be organized at multiple levels:

- **Functions or classes:** encapsulate small responsibilities and control state access.
- **Packages or modules:** group classes by capability, expose internal APIs, and restrict dependencies.
- **Components in a modular monolith:** have clear owned data and rules, communicating via interfaces or application APIs.
- **Independent services:** can be deployed, scaled, and operated independently, communicating over networks or messaging.

A modular monolith can have well-defined logical boundaries without incurring network overhead. When a capability later needs to be extracted into a service, clear contracts and ownership make that process far less risky.

Splitting into microservices prematurely can increase complexity: network calls, retries, timeouts, authentication, distributed monitoring, data consistency, and independent deployments. If capabilities still need to change together and frequently perform atomic transactions, splitting them into separate services can create a distributed system that is hard to operate when business boundaries are not yet truly independent.

## 8. Example: Boundaries Between Ordering, Inventory, and Payment

Suppose a system initially has an `OrderManager` class that does everything:

~~~ts
class OrderManager {
  async place(order: Order): Promise<void> {
    // Read and update inventory.
    // Calculate discounts and total amount.
    // Call payment gateway.
    // Update order status.
    // Send notification.
  }
}
~~~

This class can grow into a place holding many decisions: whether stock is sufficient, which promotions apply, whether payment is accepted, and when to send notifications. Every business or technical change can impact the same class. Testing is also difficult because many dependencies and states must be set up.

Responsibilities can be separated by capability:

| Component | Owned decisions | Provided contract |
|---|---|---|
| Order | Order validity and status lifecycle | Create order, confirm, cancel |
| Pricing | Price, tax, and discount calculation | Quote for shopping cart |
| Inventory | Ability to reserve, release, and commit stock | Reserve, release, commit |
| Payment | Transaction outcome and reconciliation | Charge, refund, query status |
| Notification | Channels and delivery mechanisms | Send notifications on command or event |

The orchestration workflow can reside in an application service:

~~~ts
class PlaceOrderUseCase {
  constructor(
    private readonly pricing: PricingService,
    private readonly inventory: Inventory,
    private readonly payments: PaymentGateway,
    private readonly orders: OrderRepository
  ) {}

  async execute(command: PlaceOrderCommand): Promise<void> {
    const quote = await this.pricing.quote(command.items);

    const reservation = await this.inventory.reserve(
      command.orderId,
      command.items
    );

    if (!reservation.accepted) {
      throw new InventoryUnavailableError();
    }

    const order = Order.create(command, quote);
    await this.orders.save(order);

    const payment = await this.payments.charge(
      quote.total,
      quote.currency
    );

    if (!payment.accepted) {
      await this.inventory.releaseReservation(command.orderId);
      throw new PaymentRejectedError();
    }

    await this.orders.confirmPayment(order.id, payment.transactionId);
  }
}
~~~

This is a simplified illustration of orchestration; order confirmation methods and payment outcomes are shown conceptually. A real-world workflow must specify how stock reservations are released when payment fails, how timeouts or indeterminate outcomes are handled, and how duplicate executions are prevented. If the payment gateway captured funds but recording the result on the order failed, the system needs an appropriate reconciliation or compensation mechanism. Those rules must be assigned to the responsible components and described in their contracts. You should not assume a single database transaction can span all remote services.

The example shows how boundaries can be defined from decision ownership: Pricing owns price calculation; Inventory owns availability and stock reservation; Payment owns transaction state; Order owns the order lifecycle. The use case orchestrates the collaboration sequence and handles workflow-level outcomes.

## 9. Testing Boundaries with Hypothetical Changes

A practical way to evaluate boundaries is to simulate plausible changes:

- Switch payment providers.
- Change discount policies.
- Add a shipping method.
- Change inventory storage mechanisms.
- Modify order cancellation conditions.

For each change, ask:

1. Which component needs editing because it owns the changing rule or detail?
2. Which components simply continue using the existing contract?
3. Does any module have to read internal data or directly mutate another module's state?
4. Which contracts need to change and which consumers are affected?
5. Can the affected component be tested using a fake or alternative adapter?

If switching the payment provider forces Pricing and Inventory to be edited, check for leaked implementation details. If changing a discount policy forces `PaymentGateway` to alter its interface even though payment capability did not change, the contract may be bundling unrelated responsibilities.

A good boundary does not guarantee every change touches only one file. It confines changes to the rightful owner and only requires consumers to update when the guarantees they rely upon actually change.

## 10. Testing to Protect Boundaries

Boundary tests should verify that components own the right decisions and consumers collaborate through published contracts.

**Unit tests for business owners** verify rules and invariants—such as inventory rejecting reservations when stock is insufficient, or `Order` disallowing transitions from delivered back to newly created.

**Consumer tests** use fakes or stubs to verify that the component sends proper requests and handles results, errors, and timeouts according to the contract.

**Contract tests** verify that different implementations fulfill the same guarantees. For example, a SQL repository and a fake repository must obey the behaviors `OrderService` relies upon.

**Integration tests** verify that adapters and real infrastructure work properly: database access, API calls, authentication, transactions, or event delivery.

Some helpful testing questions:

- Does any component mutate state owned by another module?
- If the provider is replaced with a fake, can the consumer be tested without changing code?
- When the provider returns an error or times out, does the consumer maintain consistent state?
- Do different implementations share the same interpretation of success, failure, and data?
- Do any tests depend on internal structure rather than the public contract?

Tests should focus on behavior and guarantees. If a module changes how it stores internal data while preserving its contract, consumer tests should not fail solely due to that internal change.

## 11. Process for Finding and Validating Boundaries

You can apply the following process when analyzing an existing system or designing a new module:

1. **List business capabilities:** describe outcomes the system must produce in business language.
2. **Find decisions and rules:** identify acceptance conditions, state transitions, calculations, and invariants belonging to each capability.
3. **Identify authoritative data:** specify which component owns the data and has authority to change it.
4. **Group related responsibilities:** place rules that frequently change together and serve a shared goal inside one boundary.
5. **Define collaboration contracts:** publish required capabilities, data, outcomes, errors, and semantics.
6. **Invert and inject dependencies:** have policies depend on appropriate abstractions; supply implementations at the assembly point.
7. **Simulate changes:** test the impact of business and technical changes on the chosen boundaries.
8. **Test and adjust:** protect invariants, contracts, and substitutability; adjust when boundaries cause circular dependencies or overly complex orchestration.

As you carry this out, document the rationale for boundary choices and any unverified assumptions. Boundaries are design decisions that can evolve as understanding of the domain, load, teams, or operations changes. Having clear evidence and criteria helps the team adjust deliberately rather than splitting or merging modules by gut feeling.

## Conclusion

Boundaries should be placed around business capabilities and the decisions a component is responsible for upholding. Components owning rules, authoritative data, and invariants should expose their capabilities through clear contracts; consumers use contracts instead of accessing internal details. Combining high cohesion, encapsulation, Dependency Inversion, Dependency Injection, and boundary testing helps contain the impact of change. Sensible boundaries do not have to be independent services; what matters is that decision ownership and inter-component collaboration are clearly defined.
