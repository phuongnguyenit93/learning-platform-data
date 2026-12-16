# Choosing Boundaries Aligned with Cohesion of Responsibilities

This lesson belongs to the module SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING, in the **Adoption Process** chapter. The module guides designing loosely coupled components to reduce ripple effects when implementations change, while keeping collaboration contracts clear. Learners identify tight coupling and use encapsulation, Dependency Inversion, dependency injection, and boundary testing to improve maintainability. This lesson presents how to choose class, package, module, and service boundaries based on cohesion of responsibilities: which data, rules, and decisions belong together so changes can be made within a small, understandable, and testable scope.

## 1. What Problem Do Responsibility Boundaries Solve?

As a system grows, code is often split into classes, packages, modules, or services. Splitting folders or repositories does not by itself create good design boundaries. A good boundary must make clear:

- Which business decisions the component is responsible for.
- Which data and invariants the component owns.
- Which operations are allowed from outside.
- Which changes can stay internal without forcing consumers to change.
- Which contracts components collaborate through.

If features that always change together are placed across many modules, a small change may require editing many places. If responsibilities that change independently are lumped into one module, that module gets multiple reasons to change and easily causes unintended side effects.

The goal is to place things that change for the same reason inside one boundary, while keeping responsibilities with different reasons to change behind clear boundaries.

## 2. What Is Cohesion?

Cohesion describes how strongly the elements inside a component serve a single meaningful purpose. A module with good cohesion can be explained by one relatively clear responsibility or capability.

For example, an Order Lifecycle module may own:

- Creating an order.
- Checking valid state before confirmation.
- Transitioning state from Draft to Placed or Cancelled.
- Protecting invariants on total amount and order status.

These operations all serve the order lifecycle. Meanwhile, sending marketing emails, generating financial reports, and syncing product catalogs may have different reasons to change even though all of them are triggered after an order is created.

Cohesion is not merely functions sitting in the same file or accessing the same table. You must examine whether they share the same business language, owned data, and invariants, and whether they typically change together.

## 3. Cohesion and Coupling Complement Each Other

Cohesion looks at internal relationships within a component; coupling looks at dependencies between components.

| Design | Internal cohesion | External coupling | Consequence |
| --- | --- | --- | --- |
| Related responsibilities together, narrow contract | High | Low or controlled | Changes are usually localized within the module |
| Unrelated responsibilities lumped together | Low | Potentially high as many consumers share the module | One change easily affects many callers |
| One responsibility split across many modules | Low in each part | High | One rule requires coordinating many places |
| Cohesive module exposing many details | High | High | Internals are clear, yet consumers still depend on implementation |

Good design generally seeks to increase cohesion and reduce unnecessary coupling. However, you should not maximize one metric at all costs. A module may need to collaborate with several other modules to fulfill its capability; what matters is clear contracts and ownership.

## 4. Identifying Responsibilities by Reasons to Change

A practical way to assess cohesion is to ask: what causes this piece of code to change?

For example, in a commerce system:

- Pricing policy changes when promotion rules or discount calculations change.
- Delivery process changes when carriers, service regions, or tracking methods change.
- Tax policy changes when tax regulations or rounding rules change.
- Order lifecycle rules change when business allows or forbids a state transition.
- Email templates change when communication content or branding changes.

If a single class contains all these decisions, it has multiple independent reasons to change. When updating an email template, you should not have to retest all tax calculation logic simply because two responsibilities live in the same class.

Conversely, do not split one rule across many modules just because you can name multiple classes. If decisions must always change and be tested together to preserve an invariant, they likely belong within the same boundary.

## 5. Using Data, Behavior, and Invariants to Find Boundaries

When examining a group of functions, look for three connections:

1. **Data:** do the operations own or read/write the same group of business data?
2. **Behavior:** do the operations jointly execute one capability or one lifecycle?
3. **Invariants:** are there rules requiring changes to be protected together?

For example, changing an order's state and recording its confirmation timestamp may need to happen in the same transaction to prevent a confirmed state lacking a timestamp. These two operations should reside within the same business boundary or the same use case owning the invariant.

Conversely, sending a confirmation email is usually not an invariant of the order creation transaction. An order can be validly created even if the email provider is temporarily unavailable. Sending notifications can be handled via a separate event/outbox.

Do not take two functions using the same table as sole proof that they belong in the same module. Identify who owns the data and who has authority to change the invariant.

## 6. Example of a Module with Overly Broad Responsibilities

An `OrderService` class may start simple and gradually accumulate responsibilities:

~~~java
public class OrderService {
    public Order placeOrder(PlaceOrderRequest request) {
        // Validate customer and order lines.
        // Calculate discounts and tax.
        // Reserve inventory.
        // Authorize payment.
        // Persist order.
        // Create shipment.
        // Send confirmation email.
        // Update analytics.
        return null;
    }

    public void calculateMonthlyRevenue() {
        // Reporting logic.
    }

    public void sendMarketingCampaign() {
        // Marketing communication.
    }
}
~~~

This class contains order lifecycle, pricing, inventory, payment, shipping, notification, reporting, and marketing logic. Those responsibilities change on different schedules and have different failure semantics.

Consequences:

- An email change may force building and testing the order processing module.
- A change to report calculations grows the business class despite having nothing to do with placing orders.
- Tests require many dependencies just to check a small rule.
- Multiple teams may edit the same class and create conflicts.
- Callers struggle to tell which methods are core capabilities and which are merely utilities.

This is a sign the module is grouped by development history or a generic noun rather than cohesion of responsibilities.

## 7. Split by Capability, Not Mechanically by Verb

Splitting every method into its own service does not automatically create cohesion. For example, `PlaceOrderService`, `ValidateOrderService`, `CalculateOrderService`, and `SaveOrderService` can form a chain of tiny classes while still forcing callers to orchestrate every step.

Group by meaningful capability and keep orchestration where the use case is owned:

~~~java
public final class PlaceOrder {
    private final OrderRepository orders;
    private final PricingPolicy pricing;
    private final InventoryReservation inventory;

    public PlaceOrder(
        OrderRepository orders,
        PricingPolicy pricing,
        InventoryReservation inventory
    ) {
        this.orders = orders;
        this.pricing = pricing;
        this.inventory = inventory;
    }

    public OrderId execute(PlaceOrderCommand command) {
        // Validate command and coordinate the order placement use case.
        // Domain invariants stay with the Order aggregate.
        return placeAccordingToBusinessRules(command);
    }
}
~~~

In this example, `PlaceOrder` is a use case responsible for orchestration. `PricingPolicy` and `InventoryReservation` are collaborators representing distinct capabilities. The `Order` aggregate holds invariants belonging to the order lifecycle. There is no need to extract extra classes for every line of code if they lack independent responsibilities or reasons to change.

## 8. Distinguishing Layers from Responsibility Boundaries

Layers are usually divided by technical role:

- Presentation/API.
- Application/use case.
- Domain.
- Infrastructure.

Layers help control dependency direction, but they do not by themselves define business cohesion. An infrastructure package may hold adapters for many different capabilities; a domain layer may span multiple bounded contexts or modules.

For example, having all repository implementations in an infrastructure package does not mean they must belong to one module. You can organize by feature/capability so Order code does not depend on Marketing implementations.

Layers answer what kind of code something is and what it is allowed to depend on. Responsibility boundaries answer which component owns which business decisions and which changes should be localized there.

## 9. Choosing Class and Object Boundaries

At the class level, cohesion usually shows in fields and methods serving one responsibility together.

Signs of low class cohesion:

- Multiple groups of methods use disjoint groups of fields.
- Certain methods only make sense in specific states or conditional branches.
- The class has many constructors or optional settings for different functional groups.
- Class names rely on generic words like `Manager`, `Helper`, or `Util` because the responsibility is hard to express.
- Changes to one group of methods rarely relate to the remaining methods.

For example, `CustomerProfile` can own profile details and profile update rules. Sending marketing campaigns to customers should be orchestrated by the Marketing capability, using a contract as needed to retrieve contact information.

Do not split a class solely because a method has only a few lines. A small method can be a natural part of the invariant or abstraction the class owns.

## 10. Choosing Package and Module Boundaries

At the package/module level, check whether classes need to change, build, version, and be tested together.

A module with good cohesion typically has:

- A small public API expressing the module's capability.
- Encapsulated internal implementation.
- Data and invariants with clear owners.
- Tests focused on the behavior the module commits to.
- Consumers that do not need to import internal classes to use the capability.
- Implementation changes that do not couple consumers to directory structure.

A package with many classes does not necessarily lack cohesion. Conversely, a package with only two classes can still have the wrong boundary if they belong to two different reasons to change.

Evaluate by contracts and change flows, not file counts.

## 11. Choosing Service and Bounded Context Boundaries

When considering extracting deployable services, be more cautious because network communication, operations, observability, security, and data consistency costs rise.

A bounded context in Domain-Driven Design is a boundary within which a model and business language have consistent meaning. A word like `Customer` can mean different things in Sales, Billing, and Support. Do not force contexts to share one model merely because they call the entity `Customer`.

A service can align with a bounded context or a capability with clear ownership. However, there is no rule requiring every bounded context to be a microservice. A context can be a module within the same application when the need for independent deployment is not yet strong enough.

Before extracting a service, answer:

- Who owns the data and business decisions?
- Can it be deployed and operated independently?
- Do changes frequently require cross-service transactions?
- Is the contract between the two sides stable and small enough?
- Is there a team clearly accountable for the service?
- Are latency, retry, observability, and incident costs acceptable?

## 12. Keeping Invariants Where Data Is Owned

A key rule when picking boundaries is placing behavior that protects invariants close to the protected data.

For example, the `Order` aggregate can ensure:

- Empty orders are not confirmed.
- No transition from `Cancelled` to `Shipped`.
- Totals match line items and policies applied at placement time.
- Only valid state transitions are allowed.

If these invariants are scattered across multiple services and each service updates its own database, the system needs coordination protocols to prevent contradictory states. A small change may then require multiple transactions and compensations.

This does not mean all related data must sit inside one huge aggregate. Keep together in the same boundary only the invariants that must be protected atomically. Long-running processes across multiple owners can be modeled as sagas or workflows with explicit states and compensation.

## 13. Data Cohesion Does Not Mean a Shared Database

Two modules reading the same table do not necessarily have good cohesion if they own two different business rules. Conversely, one capability may coordinate multiple tables and still have high cohesion because the tables serve the same invariant.

Risk appears when multiple modules write directly to one another's tables:

- It is unclear which module owns the schema and migrations.
- A column change forces multiple consumers to update.
- Business rules can be bypassed by direct write code.
- Transactions and locking become hidden dependencies.
- Tests struggle to identify which module is responsible for bad data.

Establish data ownership. The module owning the data provides operations or contracts for other modules to request changes. Consumers can receive suitable read models, events, or APIs without modifying the provider's internal tables directly.

## 14. Evaluating Cohesion Using Change History

Code structure shows static relationships; Git history shows which files frequently change together.

A practical check:

1. Select a representative time period or group of releases.
2. Group files by capability/module.
3. Inspect commits touching each file group.
4. Find files or file groups frequently edited together.
5. Determine whether they share the same business reason or merely happened to sit in one large feature.
6. Check changes that forced edits across many modules and the dependency reasons behind them.

If `OrderPolicy`, `OrderState`, and `OrderRepository` frequently change together due to order lifecycle rules, that is a signal they may belong to the same capability. If `EmailTemplate` changes independently without altering order rules, placing it in the Order module may signal an overly broad boundary.

Co-change is correlational evidence, not causal proof. A large commit may touch many files for refactoring or formatting. Read the reasons for change and verify with someone who understands the domain.

## 15. Use Metrics as Signals, Not Targets

Several metrics can assist evaluation:

| Metric | Observation hint | Limitation |
| --- | --- | --- |
| Fan-in | How many modules depend on this module | High fan-in may indicate a stable foundational capability |
| Fan-out | How many direct dependencies the module needs | Dependencies may be small with stable contracts |
| Transitive dependency count | Network of dependencies the module is exposed to | Does not reflect level of contract exposure |
| Co-change frequency | Files/modules frequently changing together | Can be noisy from large commits |
| Change failure propagation | How often a change here breaks other consumers | Requires classifying actual failures and changes |
| LCOM | Whether methods share fields | Measures only one structural aspect, unaware of business meaning |

LCOM (Lack of Cohesion of Methods) has multiple formula variants. Results depend on how methods, fields, access, and inheritance are defined. A domain class with multiple methods not directly touching the same fields can still be cohesive because they protect one invariant together. Do not set a single LCOM threshold as an automatic rule to split classes.

Use metrics to find areas worth reviewing, then evaluate contracts, ownership, invariants, and change history.

## 16. Good Boundaries Shrink Change Scope

One way to evaluate a boundary is to test several hypothetical changes:

- If Order's database adapter changes, which consumers must be modified?
- If the discount policy changes, which modules are affected?
- If the shipping carrier changes, must the `Order` domain model change?
- If the email provider changes, must the pricing module be rebuilt?
- If audit storage changes, does it affect the order placement use case?

If an implementation change forces edits across many consumers even though the contract did not change, there may be an implementation leak or an incorrect dependency direction.

If a real business change causes multiple capabilities to update together, the boundary may be splitting a shared invariant too finely. Not every multi-file change is bad coupling; distinguish technical changes from business rule changes.

## 17. Example Boundary Split for a Sales System

A system might start with these capabilities:

| Capability | Owned responsibility | Typical data/invariants |
| --- | --- | --- |
| Catalog | Product descriptions and sellable availability status | Product identity, attributes, publication |
| Pricing | Price calculation and pricing policy application | Price rules, discount eligibility, rounding |
| Ordering | Order lifecycle management | Order state, order lines, placement rules |
| Inventory | Reserving and releasing stock | Available quantity, reservation state |
| Payment | Tracking authorization/capture/refund | Payment state, provider reference |
| Fulfillment | Coordinating packing and delivery | Shipment state, tracking reference |
| Notification | Delivering messages to recipients | Delivery requests, channel preferences |

Each capability does not have to be a microservice. Initially they can be independent modules inside one application. When independent deployment, scaling, or ownership needs arise, certain modules can be extracted into services.

What matters is that capabilities have clear owners and contracts before deciding deployment topology.

## 18. When Should Two Responsibilities Be Merged?

Two functional groups may belong in the same boundary when:

- They jointly protect an invariant requiring atomicity.
- They share the same business language and the same owner.
- Most changes in one group always require changes in the other.
- Splitting creates many network calls or distributed transactions without yielding clearer ownership.
- One group makes no sense independently of the other.
- The contract between the two groups would simply duplicate internal models.

For example, checking transition conditions and updating `Order` status usually belong inside the same aggregate or use case owning the order lifecycle. Splitting them into two remote services can create a gap between check and update.

## 19. When Should Two Responsibilities Be Split?

Splitting boundaries can be appropriate when:

- Responsibilities have different reasons to change.
- One group can be reused or replaced independently.
- One group has its own data and invariants.
- A group has a different security boundary or ownership.
- A group has distinct scaling, availability, or deployment requirements.
- The contract can remain stable and sufficiently small.
- Benefits of independence outweigh communication and operational costs.

For example, Notification can change SMTP providers or templates without changing pricing rules. If Notification owns retries, delivery statuses, and channel preferences separately, it can be a distinct module. Split it into a separate service only when operational/ownership needs justify that cost.

## 20. Avoiding Over-Decomposition

Over-decomposition occurs when a system is split into too many tiny modules or services where each piece lacks a sufficiently independent responsibility.

Signs:

- A simple use case must call through many services.
- Services are always deployed together.
- One contract change forces updates across all services.
- Multiple services write to the same database or co-own one entity.
- Each module merely forwards calls without protecting invariants or providing a capability.
- Tracing, retry, versioning, and operational costs exceed separation benefits.

If two components always change together and have no independent reason to exist separately, they may have been split prematurely. Consider keeping them in the same process/module with clear internal interfaces.

## 21. Avoiding Under-Decomposition

Under-decomposition occurs when a module becomes a dumping ground for unrelated capabilities out of convenience or history.

Signs:

- A class or package has multiple method groups sharing no data/rules.
- A small change frequently affects multiple teams.
- The module needs dependencies on many different frameworks/providers.
- Test setup is huge even when checking a single small behavior.
- Public API is overly broad, with many callers using only a slice.
- Different parts require different scaling or security policies.

You do not need to jump straight to services. Start with package boundaries, internal modules, ports/adapters, and data ownership. Move a boundary to a separate process only when independent deployment is justified.

## 22. Team Ownership Is a Supplementary Signal

Software boundaries are usually easier to maintain when owners are clear. A capability can have one team accountable for contracts, data, operations, and changes.

If multiple teams edit one large module, changes can collide and ownership decisions blur. Conversely, splitting services by team without business cohesion can create artificial boundaries and increase organizational communication overhead.

Use team ownership as a supplementary signal after understanding the domain and invariants. Do not split modules just so every team gets its own repository.

## 23. Process for Choosing Boundaries from Real Responsibilities

A practical process:

1. **List use cases:** record the actions and decisions the system must support.
2. **Group by business language:** find concepts and rules belonging to the same capability.
3. **Identify data ownership:** who is the authoritative data source and who can change it?
4. **Record invariants:** which rules must be protected inside the same transaction or aggregate?
5. **Find reasons to change:** which functional groups tend to change for the same decision?
6. **Draw the dependency graph:** identify consumers, providers, dependency directions, and exposed contracts.
7. **Evaluate cohesion/coupling:** use code review, co-change, and metrics as signals.
8. **Choose boundary level:** class, package, in-process module, or deployable service.
9. **Define the public contract:** expose only the capability consumers need.
10. **Design boundary tests:** business tests, contract tests, and adapter integration tests.
11. **Try a representative change:** check the scope of code needing edits when an implementation or policy changes.
12. **Observe after refactoring:** monitor co-change, build impact, incidents, and change completion time.

You do not need to finish a full architecture diagram before starting. Pick an area with a clear pain point, define the smallest meaningful boundary, and verify it with a real change.

## 24. Process Example: Separating Notification from Ordering

Suppose the Ordering module directly calls an SMTP client after creating an order. Changing email providers frequently forces the Ordering team to edit code and tests.

You can do the following:

1. Identify the capability Ordering owns: creating orders and managing order state.
2. Identify what Notification owns: channels, templates, delivery attempts, and retries.
3. Define an `OrderPlaced` event or `NotificationRequest` port matching the needed contract.
4. Write the event/outbox in the order-creation transaction if notifications must not be lost.
5. Notification consumer receives the event, checks idempotency, and creates a delivery request.
6. SMTP/HTTP providers are encapsulated inside Notification adapters.
7. Test Ordering independently of providers; contract/integration tests protect the Notification adapter.
8. Measure whether template/provider changes still require editing Ordering.

If notification is simply a pure function in the same module with no independent reason to change, there is no need to split it into a service. The boundary can start as a module or package.

## 25. Refactoring Boundaries Safely

When moving responsibilities between modules:

- Write characterization tests for current behavior.
- Identify which owner owns which data and invariants.
- Create the public API/port before moving callers.
- Move the implementation in small steps.
- Avoid letting two modules write to the same data source during transition without clear sync rules.
- Use temporary compatibility adapters if multiple callers cannot migrate at once.
- Update contract tests and integration tests.
- Remove old internal access paths once no consumers remain.
- Monitor logs, metrics, and errors at the new boundary.

Do not rename packages or move files and call it boundary refactoring if ownership, contracts, and dependency directions remain unchanged.

## 26. Testing Cohesion and Boundaries

Tests should reflect the boundary's responsibilities:

| Test type | What to verify |
| --- | --- |
| Domain test | Domain invariants and rules are protected |
| Use case test | Capability is coordinated properly through ports |
| Contract test | Consumer and provider understand the same semantics |
| Adapter integration test | Mapping, protocol, persistence, and technical errors are correct |
| Architecture test | Dependency direction between modules obeys boundaries |
| End-to-end test | Critical flows work after assembly |

Architecture tests can prevent Ordering from directly importing internal classes of Notification or Catalog. Yet structural tests cannot prove business cohesion on their own; combine them with reviews and change history.

Do not write tests solely for individual methods and conclude the boundary is sound. Tests must prove the contracts and invariants the module owns.

## 27. Common Anti-Patterns

**Splitting by class count:** one class per method complicates the object graph without creating ownership. Split by capability and reason to change.

**Grouping by generic noun:** putting everything related to Order into one module despite differing reasons to change. Analyze lifecycle, pricing, fulfillment, and notification separately.

**Splitting services by team before understanding the domain:** creates organizational boundaries mismatched with invariants. Establish business ownership first.

**Using a shared database to pretend boundaries exist:** multiple modules writing directly to the same tables exposes schemas and creates coupling. Establish data owners and access contracts.

**Splitting an invariant across a network call:** checking in one service and updating in another creates a race window. Keep invariants inside the owner or use intentional workflows/compensation.

**Relying on LCOM or fan-out alone:** metrics do not understand semantics. Combine contracts, co-change, and domain review.

**Creating an interface for every dependency:** unnecessary abstraction makes code hard to navigate. Create ports at boundaries with reasons to change or control needs.

**Not measuring after refactoring:** a new boundary may reduce code coupling while increasing latency and operational cost. Measure actual change impact.

## 28. Self-Assessment Checklist

Before finalizing a boundary, confirm:

- [ ] The component's responsibility can be described as one clear capability.
- [ ] Data and invariants have specific owners.
- [ ] Internal behaviors share the same language and reasons to change.
- [ ] Decisions that change independently are not arbitrarily lumped together.
- [ ] A single invariant is not unnecessarily split across multiple boundaries.
- [ ] Consumers depend only on the required public contract.
- [ ] Implementation and framework details are encapsulated.
- [ ] Dependency direction creates no unintended cycles or inverted dependencies.
- [ ] The boundary is chosen at an appropriate class/package/module/service level.
- [ ] Network, transaction, deployment, and observability costs have been weighed.
- [ ] Tests cover domain invariants, use cases, contracts, and adapters.
- [ ] Co-change and metrics are used as signals, not sole criteria.
- [ ] An implementation or policy can change without modifying unrelated consumers.
- [ ] After refactoring, there is a way to observe whether change scope truly shrank.

## 29. Conclusion

Appropriate boundaries are defined by cohesion of responsibilities: which data, behavior, invariants, and decisions belong under the same owner so changes are safe. High cohesion gives a module a clear purpose; low coupling prevents consumers from needing to know internal details. Both factors must be evaluated together.

Start from use cases, business language, data ownership, invariants, and reasons to change. Use co-change history, dependency metrics, and architecture tests as supporting evidence rather than substitutes for domain judgment. Choose the smallest meaningful boundary level: class, package, in-process module, or independent service depending on actual cost and need. A good boundary allows responsibilities to evolve internally while external contracts stay stable, thereby reducing the number of components that must coordinate on every change.
