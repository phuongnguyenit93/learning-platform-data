# Assessing How Much Knowledge a Consumer Needs to Know

## Learning Objectives

After this lesson, you will be able to:

- Explain why coupling increases when a consumer must know extensive details about a provider's internal structure and rules.
- Distinguish knowledge required to use a capability from superfluous knowledge about how the capability is implemented.
- Apply Information Hiding, the Principle of Least Knowledge, and the Law of Demeter in context.
- Design APIs, commands, queries, and DTOs so consumers receive only the information needed for their responsibilities.
- Recognize signs of abstraction leakage across object graphs, getter chains, ORM entities, and configuration.
- Use coupling metrics, contract tests, and change scenarios to evaluate dependency depth.
- Balance reducing required knowledge against avoiding excessive abstraction layers.

## 1. The Amount of Knowledge a Consumer Needs Is a Form of Coupling

A consumer needs to know certain things about a provider to collaborate: which capability exists, how to invoke it, what data is required, and what the result means. Those elements form the necessary contract.

Coupling increases when the consumer must know additional details outside the stable contract, such as:

- Internal object structure inside the provider.
- The call sequence across multiple internal methods to complete one action.
- Relationships between entities or database tables.
- Undocumented default rules, intermediate states, and configuration flags.
- How the provider caches data, manages transactions, or initializes resources.
- A sequence of steps duplicated across multiple consumers.

For example, a consumer wanting to confirm an order may only need to know the "reserve inventory" capability. If it must know which collections `Order` holds, how `Inventory` stores reservations, which state must be updated first, and which tables to query, the consumer is carrying too much knowledge about the provider.

Every detail a consumer must know can become a point requiring edits when the implementation changes. If the provider alters internal structure while business outcomes remain unchanged, the consumer may still be forced to modify code. That is a sign of unnecessary coupling.

The design goal is for the consumer to know **what is guaranteed and how to request the capability**, while the provider retains authority over how to execute it.

## 2. Distinguishing Necessary Knowledge from Leaked Knowledge

Not all knowledge held by a consumer is bad. A useful contract must publish sufficient semantics for safe use.

### 2.1. Necessary Knowledge

A consumer may need to know:

- Name and purpose of the capability.
- Required inputs, data types, units, and valid ranges.
- Outputs and the meaning of each status.
- Possible errors and how to distinguish retryable from permanent failures.
- Guarantees around transactions, consistency, ordering, or idempotency if they affect usage.
- Access permissions and what data is permitted to be sent.

This is contract knowledge. Without publishing it, consumers must guess or invent assumptions.

### 2.2. Leaked Knowledge

A consumer generally should not need to know:

- How many internal classes the provider uses to carry out an operation.
- Which database tables or ORM relationships an entity maps to.
- Which algorithm generates cache keys.
- Which specific framework, SDK, or database the provider uses.
- Which private fields determine internal state.
- Which sequence of methods an operation requires because the provider failed to encapsulate the workflow.

These details can change without changing the public capability. When they appear in the consumer, the boundary is leaking implementation.

### 2.3. Verification Questions

For each piece of information a consumer needs to know, ask:

1. If the provider changes implementation while preserving contracted outcomes, is this information still necessary?
2. Can the consumer request an action with a meaningful single call instead of orchestrating multiple steps itself?
3. Can the provider convert this information into a stable result or value object?
4. Is the consumer relying on an assumption not protected by documentation or tests?

If the answer to the first question is "no," it may be a leaked implementation detail.

## 3. Information Hiding and Encapsulation

Information Hiding is the principle of keeping volatile design decisions behind a boundary so other components do not have to rely on them. Encapsulation organizes state and behavior inside an abstraction, controlling how outsiders interact with it.

The two concepts reinforce each other:

- Encapsulation protects an object's state and invariants.
- Information Hiding limits which decisions consumers are allowed to know or depend on.

A class can use private fields yet still expose too much knowledge if its public API returns an internal object graph and expects consumers to manipulate individual parts.

For example:

~~~java
public class Order {
    private final List<OrderLine> lines;
    private OrderStatus status;

    public List<OrderLine> getLines() {
        return lines;
    }

    public OrderStatus getStatus() {
        return status;
    }
}
~~~

If `getLines()` returns a mutable collection, the consumer can modify contents directly and break invariants. Even if the collection is immutable, the consumer still must know how to iterate lines, compute totals, and decide confirmation preconditions itself if the API lacks the needed behavior.

A better-encapsulated API:

~~~java
public class Order {
    private final List<OrderLine> lines;
    private OrderStatus status;

    public Money total() {
        return lines.stream()
            .map(OrderLine::subtotal)
            .reduce(Money.zero(), Money::add);
    }

    public void confirm() {
        if (lines.isEmpty()) {
            throw new EmptyOrderException();
        }
        if (status != OrderStatus.PENDING) {
            throw new InvalidOrderStateException(status);
        }
        status = OrderStatus.CONFIRMED;
    }
}
~~~

The consumer asks `Order` to perform meaningful behavior. `Order` protects its own invariants. The API can still provide necessary queries without forcing consumers to reimplement internal rules.

## 4. Principle of Least Knowledge and Law of Demeter

The Principle of Least Knowledge encourages a component to know only the direct collaborators and contracts necessary to fulfill its responsibility.

The Law of Demeter is often expressed with the heuristic "talk only to your immediate friends." A method should generally interact with:

- The current object itself.
- Parameters passed into it.
- Objects it creates.
- Direct collaborators it owns or receives via injection.

It warns against reaching through an object graph to manipulate objects nested inside collaborators.

### 4.1. Getter Chains Expose Structure

For example:

~~~java
String city = order.getCustomer()
    .getAddress()
    .getPostalAddress()
    .getCity();
~~~

The consumer must know that `Order` has `Customer`, `Customer` has `Address`, and `Address` has `PostalAddress`. If the provider refactors from `Address` to `DeliveryLocation`, the consumer is impacted even though all it needed was the delivery city.

A need-oriented API:

~~~java
String city = order.deliveryCity();
~~~

Or if the information belongs to a separate capability:

~~~java
DeliveryDestination destination =
    deliveryAddressQuery.forOrder(orderId);
String city = destination.city();
~~~

The choice depends on ownership. What matters is that the consumer does not need to know the entire intermediate object chain.

### 4.2. Do Not Apply Law of Demeter as a Dot-Counting Rule

An expression with multiple dots is not automatically bad design. For example, chaining calls on a value object owned by the consumer can be completely reasonable.

What requires inspection is whether the consumer is reaching through an abstraction to manipulate internals of a collaborator. Evaluate based on ownership, semantics, and reasons to change—not merely dot counts in source code.

## 5. Tell, Don't Ask: Request Behavior Instead of Fetching Data to Drive Logic

Tell, Don't Ask encourages sending meaningful requests to the object that owns the state, rather than fetching several attributes and having the consumer decide on the object's behalf.

For example:

~~~java
if (order.getStatus() == OrderStatus.PENDING
        && !order.getLines().isEmpty()) {
    order.setStatus(OrderStatus.CONFIRMED);
}
~~~

The consumer must know valid states, line-item preconditions, and how to transition status.

Responsibility can be moved:

~~~java
order.confirm();
~~~

`Order` checks its invariants and updates state itself. The consumer knows it can request confirmation; it does not have to duplicate rules.

### 5.1. When Are Queries Still the Right Choice?

Not every interaction should be turned into a command. A screen displaying a name, total amount, and status may need a query/read model. A report may need data to compute metrics for its own purpose.

Tell, Don't Ask fits best when a consumer retrieves state to make decisions about and mutate state that the provider is responsible for protecting. Queries are appropriate when the consumer genuinely needs data for display or analysis and the contract clearly publishes semantics.

### 5.2. Avoid Turning the Provider into an "All-Knowing Object"

Do not push every piece of logic from consumers into one giant service. Behavior should live where the corresponding invariant or rule is owned. Application services coordinate use cases; domain objects protect their invariants; adapters handle external communication.

## 6. APIs Should Express Capabilities, Not Expose Internal Operation Sequences

An API that forces consumers to call multiple steps in an exact order exposes lifecycle internals:

~~~java
reservation.start();
reservation.loadItems(orderId);
reservation.validateCustomer(customerId);
reservation.calculateAvailability();
reservation.updateRows();
reservation.finish();
~~~

The consumer must know the ordering, which steps are mandatory, and what happens if one step fails. Different consumers may duplicate the same sequence with inconsistent error handling.

If this is a meaningful use case, encapsulate it into a capability:

~~~java
ReservationResult reserve(ReserveInventoryCommand command);
~~~

The provider orchestrates internal steps, transactions, and invariants within its boundary. The consumer only handles the result per the contract.

If a workflow genuinely spans multiple services and requires intermediate states, do not pretend it is a simple synchronous method. Publish workflow states, commands/events, and progress-tracking mechanisms. A good contract does not hide business-meaningful asynchrony.

## 7. Designing Ports in the Consumer's Language

Dependency Inversion lets consumers depend on abstractions shaped around their needs. A port should describe the capability and outcomes the consumer needs, rather than mirroring the entire API of a library or service provider.

For example:

~~~java
public interface InventoryReservation {
    ReservationResult reserve(ReserveInventoryCommand command);
}

public record ReserveInventoryCommand(
    String orderId,
    List<ReservationLine> lines
) {}

public record ReservationLine(
    String sku,
    int quantity
) {}
~~~

The consumer does not need to know:

- Whether Inventory uses JPA or JDBC.
- Whether reservations are stored in one table or several.
- How many repositories the provider has.
- Which specific SDK or message broker is used.

It needs to know whether the reservation was accepted or rejected, which reference code is returned, and whether the outcome is retryable.

### 7.1. Contracts Should Not Be Overly Generic

An interface like `GenericProcessor.process(Object data)` reduces method count without reducing required knowledge. The consumer still has to know which object type to pass, which fields are required, and what result will emerge.

Capability names and data types should express business meaning clearly. Overly generic abstractions shift complexity onto consumers instead of hiding it.

### 7.2. Avoid Letting Contract Modules Become Catch-All Bins

A shared module holding entities, repositories, services, enums, configuration, and helpers for every domain creates a broad dependency hub. Publish only types genuinely needed across boundaries with stable semantics.

## 8. DTOs, Read Models, and Object Graph Leakage

DTOs (Data Transfer Objects) can limit the data a consumer receives. A good DTO is designed around a use case or contract, not auto-mirrored from a database entity.

For example, an order screen might need:

~~~java
public record OrderSummary(
    String orderId,
    String displayStatus,
    Money total,
    String deliveryCity
) {}
~~~

The consumer receives exactly the data needed for rendering. It does not need to load the full Customer entity, Payment entity, Address entity, and ORM relationships.

### 8.1. Why Returning ORM Entities Can Increase Coupling

When an API returns entities directly:

- Consumers can become tied to field names and persistence relationships.
- Lazy loading can trigger unexpected queries.
- Serialization can traverse deep or cyclic object graphs.
- Schema changes can alter the API.
- Consumers might mutate state that the provider must control.
- Internal fields or sensitive data can be exposed.

DTOs establish an explicit translation boundary. Entities can evolve while the response contract stays intact.

### 8.2. DTOs Are Not Always Necessary

Within a small module sharing ownership and lifecycle, using domain objects directly can be sensible. Creating DTOs for every internal method adds mapping overhead and type proliferation without meaningfully lowering coupling.

Use DTOs when you need to protect a boundary, shape data for consumers, or decouple external schemas from internal models.

## 9. Reducing Knowledge of State and Rules

Consumers often end up needing to know more than expected when providers expose overly granular state or make consumers assemble rules themselves.

For example, instead of returning internal flags:

~~~java
public record InventoryDetails(
    int onHand,
    int reserved,
    int damaged,
    int pendingAdjustment,
    boolean warehouseLocked
) {}
~~~

The consumer may have to compute sellable stock using a formula only Inventory Service truly understands.

If the consumer only needs to decide whether an order can be placed, the contract can return the outcome:

~~~java
public record AvailabilityResult(
    boolean available,
    int quantityCanBeReserved,
    String reasonCode
) {}
~~~

If a consumer needs detailed analytics, provide a separate read model with clear semantics. Do not force every consumer onto the same granular response.

### 9.1. Avoid Exposing Internal Enums

If a provider returns an enum containing technical states like `NEW_ROW`, `LOCK_PENDING`, `RETRY_2`, or `DB_SYNCED`, consumers become bound to internal lifecycle mechanics.

Translate them into meaningful public states like `AVAILABLE`, `RESERVED`, `REJECTED`, or `PROCESSING`. If new states are added in the future, consumers need a policy for handling unknown values.

### 9.2. Expose Necessary Reasons, Not the Entire Decision Engine

Reason codes help consumers display messages or pick next actions. Yet you do not need to expose the entire rule engine, fraud score, thresholds, or internal configuration contents.

Explanatory information should suffice for the consumer to act properly while keeping sensitive decision logic with its owner.

## 10. Timing, Consistency, and Error Knowledge Are Also Part of the Contract

Reducing required knowledge does not mean making the contract vague. Consumers need to know semantics that directly affect their decisions.

For example, if an inventory reservation API returns `Accepted`, the consumer needs to know:

- Is stock durably reserved or merely availability-checked?
- Does the reservation expire?
- Does repeating a request with the same key create a second reservation?
- Can a timeout yield an `Unknown` outcome?
- Must the consumer call confirm/release afterward?

If these are left unpublished, consumers must guess and typically build logic coupled to how the provider happens to behave today.

### 10.1. Do Not Hide Eventual Consistency

If a query returns a projection that may lag, the contract must specify freshness or version. Consumers should not assume the data is always up-to-the-moment.

You can return `version`, `updatedAt`, or sync status when consumers need to know. You do not need to expose the entire projection-update pipeline.

### 10.2. Distinguish Business Errors from Technical Errors

Consumers need to know whether a request was rejected due to a business rule or because infrastructure left the outcome undetermined. They do not need to know the entire exception hierarchy of a database driver or HTTP client.

Adapters can map internal errors into stable categories: invalid request, rejected, unavailable, retryable failure, and unknown outcome.

## 11. Configuration and Implicit Assumptions Can Increase Required Knowledge

Consumers sometimes have to know rules absent from the API signature:

- Must call `init()` before the main method.
- Must configure timeouts in two places.
- Must create a separate thread per instance.
- Must send a special header or flag.
- Must call `close()` after a sequence of operations.
- Must retry after a specific error code even if documentation omits it.

This is lifecycle and operational knowledge. When necessary, encapsulate it inside a factory, builder, adapter, or centralized configuration. When consumers must perform steps manually, publish them as an explicit contract and test them.

For example, instead of having every consumer instantiate its own HTTP client:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(2))
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
~~~

The application can provide a gateway pre-configured per policy:

~~~java
PaymentGateway gateway = paymentGatewayFactory.create();
~~~

The consumer knows only the payment capability. The factory/adapter handles client configuration, credentials, timeouts, and lifecycle.

## 12. Evaluating with Coupling Metrics

How much knowledge a consumer must know cannot be measured precisely by a single number. Metrics help locate areas for inspection; contract reviews and change scenarios reveal whether that coupling causes practical impact.

### 12.1. Coupling Between Objects (CBO)

CBO typically counts the number of distinct classes a class is coupled to under a tool or measurement method's definition. High CBO can suggest the class knows or uses many collaborators.

Limitations:

- A class with many small, stable dependencies can remain easy to understand.
- A class depending on only one service yet having to know dozens of its internal details can still have high semantic coupling.
- Results depend on how the tool counts fields, method calls, inheritance, and type references.

### 12.2. Fan-out and Efferent Coupling

Fan-out or efferent coupling describes how many components a component depends on. High fan-out can expose the consumer to changes across multiple providers.

Check whether the consumer genuinely needs each dependency or is using them to execute a workflow that belongs encapsulated in another abstraction.

### 12.3. Afferent Coupling

Afferent coupling describes how many components depend on a component. A module with many consumers must keep its contract more stable because changes can ripple widely.

If an API is used by many consumers, manage versioning, semantics, and compatibility carefully. Yet a high consumer count does not automatically mean bad design; a stable abstraction can be widely reused.

### 12.4. Instability

A common package-level metric is:

$$
I = \frac{C_e}{C_a + C_e}
$$

Where:

- Ce is efferent coupling, the number of packages the examined package depends on.
- Ca is afferent coupling, the number of packages depending on the examined package.
- I ranges from 0 to 1 when the denominator sum is non-zero.

I near 0 indicates a package depended on by many others with few outgoing dependencies; I near 1 indicates a package depending on many others with few internal consumers.

Instability does not directly measure abstraction quality or the amount of knowledge consumers must know. Use it to ask questions about dependency direction, not as a standalone quality score.

### 12.5. Combined Evaluation

When a consumer has high fan-out or CBO, also examine:

- How many dependencies are stable APIs versus implementation details?
- Are there getter chains or object graph traversals?
- Must a use case invoke multiple collaborators in a fixed order?
- Does the consumer duplicate the same rule in multiple places?
- Does swapping one provider force updates across many consumers?
- Do consumer tests need to know how the provider persists data?

Metrics help choose where to investigate. The primary evidence is whether implementation can change without editing the consumer while the contract holds.

## 13. Real-World Scenario: Consumer Must Know Too Much About Orders

Suppose a checkout screen needs to display the order total and decide whether the order can be confirmed. Initial implementation:

~~~java
if (order.getStatus() == OrderStatus.PENDING
        && !order.getLines().isEmpty()
        && order.getCustomer().getAccount().isActive()
        && order.getPayment().getAuthorization().isValid()) {
    order.setStatus(OrderStatus.CONFIRMED);
}
~~~

Checkout knows:

- `Order` has status and lines.
- `Customer` has `Account`.
- `Payment` has `Authorization`.
- Which statuses count as valid.
- Confirmation rules and how to update status.

When the structure of `Customer` or `Payment` changes, Checkout must change even though the use case has not changed.

### 13.1. Identify the Owner of Each Decision

- `Order` owns order state transition preconditions.
- `Customer`/`Account` owns account status.
- `Payment` owns authorization outcomes.
- Checkout/Application Service orchestrates retrieving the needed outcomes.

Do not move every decision into `Order` if they belong to other owners. Obtain outcomes from each capability through clear contracts.

### 13.2. Create Semantic Capabilities and Results

~~~java
public interface OrderConfirmationPolicy {
    ConfirmationDecision evaluate(String orderId);
}

public record ConfirmationDecision(
    boolean allowed,
    String reasonCode
) {}
~~~

The implementation coordinates the necessary capabilities and returns a standardized decision. If the policy is an application-layer use case, it can call `Order`, `Customer`, and `Payment` ports. Modules do not need to call back into one another.

`Order` still protects its internal invariants upon state transition:

~~~java
order.confirm(decision);
~~~

Depending on the model, `decision` may simply be a verified outcome rather than replacing invariants that `Order` must enforce itself.

### 13.3. Re-evaluating Consumer Knowledge

Checkout now knows:

- There is a capability evaluating confirmation conditions.
- The outcome consists of `allowed` and `reasonCode`.
- If allowed, it asks `Order` to confirm per the contract.

Checkout does not need to know the internal object graphs of `Customer` and `Payment`. The collaborator count may still exist inside the application service, yet details no longer leak to the UI or other consumers.

## 14. Testing How Much Knowledge a Consumer Needs

There is no direct assertion for "consumer knows too much," yet you can design tests to expose coupling through behavior and boundaries.

### 14.1. Consumer Contract Tests

Verify that the consumer needs only published inputs/outputs:

- The consumer can invoke the capability using valid commands or queries.
- Results are interpreted via stable statuses and reason codes.
- The consumer does not read internal entities or tables.
- The provider can swap implementations without changing consumer tests.

### 14.2. Provider Contract Tests

Run the same contract suite across different adapters or implementations. If a provider swaps its SDK or database and consumer tests still pass, the abstraction is shielding part of the change.

### 14.3. Architecture Tests

You can verify:

- UI does not import persistence entities.
- Domain does not depend on frameworks or adapters.
- Consumer modules do not import provider implementation packages.
- Contract modules do not contain repositories or internal classes.
- Inter-module dependencies follow prescribed directions.

### 14.4. Change-Oriented Tests

Ask a practical question: if you swap the ORM, aggregate structure, provider SDK, or caching strategy while preserving the contract, which tests must be edited?

If consumer tests have to change merely because internal fields or classes changed, the consumer may be coupled too deeply. If only adapter/provider tests change, the boundary is doing its job.

## 15. Process for Evaluating a Consumer

When reviewing a collaboration relationship, follow this sequence:

1. **Identify consumer responsibility:** which use case or query must it complete?
2. **List knowledge currently used:** classes, fields, states, call ordering, config, exceptions, and data shapes.
3. **Classify knowledge:** necessary contract or implementation detail?
4. **Identify owners:** which component owns the data, invariants, and decisions?
5. **Spot redundant paths:** getter chains, service call chains, shared entities, or multi-step call sequences.
6. **Design a minimal contract:** capability, command, query, result, or DTO shaped around consumer needs.
7. **Preserve important semantics:** errors, timing, consistency, idempotency, authorization, and lifecycle.
8. **Place implementation behind an adapter:** map internal models, exceptions, and resources at the boundary.
9. **Measure and test:** inspect CBO/fan-out, contract tests, architecture rules, and scenario tests.
10. **Try a change:** swap the implementation while keeping the contract to see if the consumer needs edits.

## 16. Balancing Knowledge Reduction and Abstraction Creation

Reducing how much knowledge a consumer needs does not mean creating interfaces, facades, or DTOs for every class.

New abstractions carry costs:

- Additional data types and mappings.
- Indirection when reading code.
- Need for owners and versioning policies.
- Potential loss of expressiveness for a capability if designed too generically.
- Risk of hiding error or consistency semantics if the contract is incomplete.

Introduce abstractions when they protect a volatile decision, isolate an unstable dependency, or express a meaningful capability. Keep direct interactions when components share ownership, change together, and have no boundary worth protecting.

A good facade reduces the number of concepts a consumer must understand. A bad facade merely bundles many methods into one class while still forcing consumers to know internal ordering, state, and rules.

## 17. Common Mistakes

**Counting methods instead of examining semantics.** An API with few methods can still force consumers to know extensive state and assumptions. Inspect inputs, outputs, timing, and side effects.

**Treating every getter chain as wrong.** A value object can legitimately supply data. Focus on whether the consumer reaches through a collaborator's abstraction.

**Applying Tell, Don't Ask to every query.** Screens and reports need data for display or analysis. Move behavior to the owner only when it protects invariants or rules owned there.

**Returning full entities for consumers to pick fields.** This exposes object graphs, persistence models, and unneeded data. Use use-case-specific DTOs/read models.

**Creating overly generic interfaces.** Consumers still must know hidden data types and rules. Design capabilities and contracts with clear semantics.

**Putting all logic into a facade.** The facade can turn into a catch-all hub of responsibilities. Keep invariants with owners and use application services to orchestrate.

**Using coupling metrics as the sole goal.** Low CBO does not prove a good contract. Combine metrics with reviews and change-oriented tests.

**Hiding consistency or error semantics.** Consumers do not know outcomes can be stale, time out, or become unknown. Publish necessary guarantees without exposing implementation.

**Creating overly broad shared modules.** Every consumer ends up depending on a huge type set. Share only stable and necessary contracts.

## 18. Review Checklist

- Does the consumer know only the capability and semantics it actually needs?
- Must it know internal object structures, tables, or ORM entities?
- Are there getter chains or method chains reaching through collaborators?
- Is the consumer duplicating the provider's invariants or rules?
- Does an action require multiple ordered steps that the provider should encapsulate?
- Is the port/API designed around consumer needs?
- Do DTOs/read models contain only needed data and avoid exposing PII/internal state?
- Are error, timing, consistency, retry, idempotency, and lifecycle semantics published where needed?
- Does the consumer depend on provider SDKs/frameworks or provider configuration?
- Do coupling metrics indicate fan-out or CBO worth inspecting?
- Can contract tests run against multiple implementations?
- Does changing an implementation while preserving the contract force consumer edits?
- Does a new abstraction protect a volatile decision and preserve cohesion?

How much knowledge a consumer must know is an important indicator of coupling. A good contract provides sufficient semantics for safe consumer action while keeping object structures, internal rules, and infrastructure details behind the boundary. Look for getter chains, states, and call sequences forcing consumers to understand providers too deeply; identify owners and replace them with semantically clear capabilities, commands, queries, or DTOs. Coupling metrics help pick where to investigate, while contract tests and implementation-swap scenarios prove whether the boundary truly shields the consumer.
