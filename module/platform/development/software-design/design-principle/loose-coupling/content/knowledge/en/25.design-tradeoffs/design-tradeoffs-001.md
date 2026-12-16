# Reducing Coupling vs. Increasing Layers and Indirection

Reducing coupling often requires a clear boundary: an interface, port, adapter, facade, mapper, or a module that owns the contract. However, every boundary also adds structure that developers must understand, configure, test, and operate. If you add an interface that only forwards methods, an adapter that only renames a class, or a service that only calls another service without protecting any decision that can change, the system may have fewer direct dependencies on a diagram while becoming harder to understand and modify.

Good design must balance two costs: **the cost of change caused by coupling** and **the cost created by new layers of indirection**. An abstraction is worth keeping when it isolates a decision capable of changing independently, clarifies contract ownership, enables testing or substitution, or limits a failure boundary. An intermediate layer without such a purpose usually just makes the control flow longer.

Within the scope of loosely coupled component design, the goal is to reduce cascading impact when implementations change while keeping collaboration contracts clear. This lesson helps you identify coupling dimensions, evaluate the cost of indirection, choose where to introduce abstractions, and know when a direct class or a simple module is the more reasonable choice.

After this lesson, you will be able to:

- Distinguish necessary coupling from coupling that causes widespread change.
- Identify the new costs introduced by interfaces, adapters, mappers, services, and network boundaries.
- Evaluate abstractions based on volatility, ownership, consumers, and substitutability.
- Choose a direct class, port, facade, adapter, or service boundary based on a specific goal.
- Avoid both tightly coupled designs and overengineering with multiple forwarding layers.
- Make evidence-based decisions and re-measure benefits after refactoring.

## 1. Two Costs to Balance

When two components depend directly on each other, changing one side's implementation can force the other side to change as well. That is the cost of coupling. We can reduce it by introducing an abstraction or translation at a boundary.

For example, an application calls a payment provider's SDK directly:

```java
final class CheckoutService {
    private final VendorPaymentClient client;

    CheckoutService(VendorPaymentClient client) {
        this.client = client;
    }

    Receipt checkout(Order order) {
        VendorPaymentResponse response = client.createCharge(
            new VendorChargeRequest(order.total().amount(), order.id().value())
        );
        return new Receipt(response.transactionCode());
    }
}
```

If the provider changes, `CheckoutService` must know the new provider's API, request, response, and errors. An application-owned port paired with an adapter can isolate those details.

However, every added abstraction also carries costs:

- Readers must trace through more types to follow the processing flow.
- Additional contracts, implementations, wiring, and mappings are needed.
- Complex DI configuration, qualifiers, or registries may appear.
- Debugging must traverse more stack frames or processes.
- Mapping can lose information or introduce different semantics.
- A network boundary adds latency, timeouts, retries, and failure modes.
- Every abstraction needs tests and an owner.

Therefore, the question is not "can we add an interface?" but "does the current coupling cost exceed the cost of the new boundary, and does that boundary reduce the exact type of coupling causing the problem?".

## 2. Coupling Has Multiple Dimensions

A system can reduce one kind of coupling while increasing another. You need to identify which kind is causing the cost before choosing a solution.

| Coupling dimension | Manifestation | Potentially suitable mitigation |
|---|---|---|
| Source/compile-time | Consumer imports implementation classes or packages | Interface/port, module API, dependency inversion |
| Structural | Consumer reads internal fields, schemas, or structures | Encapsulation, DTO/contract, mapping |
| Semantic | Consumer relies on unstated rules or assumptions | Explicit contract, invariants, versioning |
| Temporal | Two components must operate at the same time or in a strict order | Queue/event, deadline, workflow state |
| Runtime | Caller depends on a running process/service | Timeout, fallback, bulkhead, circuit breaker |
| Data/state | Multiple components mutate state or share mutable objects | Data ownership, command/API, immutable values |
| Deployment | Multiple modules must be released simultaneously | API evolution, backward compatibility, modular boundary |
| Organizational | Multiple teams must coordinate for a small change | Clear ownership, stable contracts, fewer shared implementations |

An interface can reduce compile-time coupling but does not solve temporal coupling. An event can reduce temporal coupling but increases coupling through message schemas, delivery semantics, and eventual consistency. Splitting a service can reduce deployment coupling between codebases while increasing runtime and operational coupling.

Describe the problem along the right dimension. If the issue is "changing an SDK requires modifying many modules", a port/adapter may fit. If the issue is "service B being unavailable causes service A to hold requests", adding an internal interface will not solve it; you need to address deadlines, concurrency, and failure isolation.

## 3. An Abstraction Is Valuable When It Protects a Change Decision

A boundary worth investing in usually hides a decision that consumers do not need to know:

- An external provider or library may change.
- Storage may switch from SQL to another system.
- An algorithm/policy has multiple variants selected by business rules.
- A capability has a different owner than the consumer.
- The consumer needs to run tests independently of the network or database.
- An internal API needs to evolve without forcing all callers to update at the same time.

For example, an application needs to save an order. A port can describe the capability the use case requires:

```java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
```

A persistence adapter maps the port to the database. The application does not need to know the ORM, tables, or queries. The boundary has a clear purpose because the implementation and storage technology can change independently of the use case.

Conversely, a pure Java helper that only formats internal strings and has a single stable implementation can be called directly. Creating a `Formatter` interface and a `DefaultFormatter` implementation in that case may not meaningfully reduce coupling.

## 4. Indirection Is Not Synonymous with Substitutability

Adding an interface does not automatically make implementations safely substitutable. If two classes implement the same interface but differ in how they handle nulls, exceptions, ordering, consistency, or side effects, the caller still has to know which class is being used.

A good abstraction should:

- Describe the capability the consumer needs.
- Have semantics clear enough that callers do not have to guess the implementation.
- Confine provider data types and errors behind the boundary.
- Define relevant preconditions, postconditions, and invariants.
- Enable contract testing across implementations.

If an interface merely copies the method signatures of a vendor SDK, while return types remain vendor objects and exceptions remain vendor exceptions, coupling has not been meaningfully isolated.

## 5. Example: Too Many Forwarding Layers

A simple flow can get expanded into:

```text
Controller
  -> OrderFacade
      -> OrderServiceInterface
          -> OrderServiceImpl
              -> OrderRepositoryInterface
                  -> OrderRepositoryAdapter
                      -> JpaRepository
```

Multiple layers can make sense if each layer represents a distinct boundary: controller adapter, application use case, port, and persistence adapter. However, if `OrderFacade` just calls `OrderService`, the interface merely mirrors the implementation, and the adapter neither translates semantics nor hides infrastructure, the number of layers grows without corresponding benefit.

A cleaner flow might be:

```text
HTTP Controller (inbound adapter)
  -> PlaceOrder (application use case)
      -> OrderRepository (application port)
          <- JpaOrderRepository (outbound adapter)
```

Each component has a distinct role. There is no need to add an intermediate facade or interface if they do not protect an additional decision that can change.

## 6. Cognitive Cost and Code Readability

An abstraction reduces coupling but increases the number of concepts to understand. Readers must know:

- Which package contains the interface and who owns it?
- Where is the implementation selected?
- Does mapping alter semantics?
- How many implementations exist and what are the selection conditions?
- At which layer are errors translated?
- Is the call flow synchronous or asynchronous?

If a small change requires reading through many files without clarifying responsibilities further, the abstraction may increase cognitive load. This is especially evident when an interface, factory, registry, facade, and adapter all simply forward the same command.

Keep the structure readable by naming around capabilities, limiting layer count, establishing a clear composition root, and keeping mapping at the responsible boundary. Fewer files is not an absolute goal; what matters is that each file helps explain a decision or responsibility.

## 7. Wiring and Dependency Injection Costs

Dependency injection lets an object receive its dependencies from the outside, but wiring still needs to be organized. For a simple dependency, constructor injection of a direct class may be enough:

```java
final class InvoiceNumberGenerator {
    String next() {
        return "INV-" + UUID.randomUUID();
    }
}

final class IssueInvoice {
    private final InvoiceNumberGenerator numbers;

    IssueInvoice(InvoiceNumberGenerator numbers) {
        this.numbers = numbers;
    }
}
```

There is no need to create an interface just because the DI container can bind interfaces. If there are multiple strategies or you want to isolate a volatile dependency, an interface may fit. However, when bindings, qualifiers, and registries proliferate, check whether they reflect genuine business choices or merely create indirection.

The composition root should be the place where implementations are selected. Business services should not look up beans by name in the container just because wiring is complex; that is a sign to revisit the contract or configuration.

## 8. Mapping and Data Conversion Costs

Adapters often need to convert data between internal contracts and provider models. Mapping is beneficial when it hides volatile structures, but it can also introduce:

- Repeated conversion code in multiple places.
- Loss of precision, timezone, nullability, or metadata.
- Semantic differences between request and response.
- Allocation/copy overhead and latency.
- Schema synchronization work across multiple models.
- Difficulty tracing values from input to final output.

Do not create a new DTO for every method if existing data types are already stable and belong to the same boundary. Conversely, if consumers are directly using ORM entities or vendor objects, mapping can be a worthwhile investment.

Place mapping at the right boundary, write contract tests for conversions, and copy only the fields the consumer needs. Do not turn an adapter into a layer containing all business policies; an adapter should translate protocols/representations, while business rules belong to the appropriate owner.

## 9. Runtime Costs When Adding a Service Boundary

Turning an in-process method call into HTTP or RPC is not merely adding an abstraction layer. It changes the failure model:

- The network can be slow, drop connections, or return indeterminate results.
- Callers need timeouts, deadlines, and retry policies.
- Authentication, authorization, tracing, and observability are required.
- Messages/requests require versioning and serialization.
- Deployments, rollbacks, and compatibility must be coordinated.
- Testing requires integration environments or contract tests.
- Data may not be immediately consistent.

Splitting a service solely to reduce import counts can make the system significantly more complex. If two parts are always deployed together, share the same owner, and require shared transactions/invariants, a modular monolith with well-defined package boundaries may be more suitable.

## 10. A Modular Monolith Can Be Loosely Coupled

Loose coupling does not require every capability to become a microservice. An application running in a single process can still have strong boundaries if:

- Modules own their own data and rules.
- Consumers only use published APIs.
- Internal packages are not imported directly.
- Dependency direction is clear and free of cycles.
- Implementations can be swapped behind ports or adapters when needed.
- Module tests can run independently at an appropriate level.

A modular monolith typically reduces operational overhead and network failures compared to splitting services prematurely. When scaling, ownership, or independent deployment needs arise, a module can be extracted later once the contract is already clear.

## 11. Evaluating Change Cost vs. Abstraction Cost

Before introducing a new layer, compare both sides:

| Current coupling cost | New abstraction cost |
|---|---|
| Number of consumers that must change when the implementation changes | Number of contracts, adapters, and mappings to maintain |
| Number of modules/teams that must coordinate | New owners and versioning processes |
| Tests must start real dependencies | Additional contract tests and integration tests |
| Risk of leaking provider details | Risk of incorrect mapping or insufficient contracts |
| Simultaneous deployments | Compatibility and rollout costs |
| Failures cascading through shared resources | New network, queue, or fallback failures if the boundary is distributed |

There is no need to compute an exact formula. List the concrete costs, how frequently they occur, and their impact. An abstraction is worthwhile when the benefit of reducing cascading change or risk outweighs the cost of maintaining it.

## 12. A Prioritization Heuristic

You can use a qualitative model:

```text
Abstraction value increases as:
  implementation volatility increases
  x scope of affected consumers increases
  x current testing/deployment cost increases

Abstraction cost increases as:
  number of forwarding layers increases
  + mapping and wiring become more complex
  + new runtime/operational boundaries appear
  + contracts become harder to understand or maintain
```

This is a heuristic to structure discussion, not a standard measurement formula. If a dependency rarely changes, has only one consumer with the same owner, and changes are easy to fix, an abstraction may be unnecessary. If a vendor API changes frequently and affects many consumers, an adapter can yield substantial benefits.

## 13. When Should You Use a Direct Class?

A direct class is usually reasonable when:

- The class is pure logic and does not access external infrastructure.
- It has a single responsibility and a clear reason to change.
- The consumer and the class belong to the same module/owner.
- There are no implementation variants that need to be swapped.
- Its public API does not expose details that need hiding.
- Tests can instantiate the class directly and verify behavior.
- The cost of change is low and easy to handle.

For example, an internal `MoneyFormatter`, a value object, or a pure calculation can be called directly. If locale or currency needs to be controlled, you can inject the necessary data/configuration instead of creating an interface hierarchy too early.

Using a direct class does not mean relying on globals or calling `new` on every collaborator inside a method. You should still use constructor injection to make dependencies explicit and ensure objects are validly initialized.

## 14. When Should You Create an Interface/Port?

An interface/port is usually appropriate when:

- Consumers need to avoid depending on a vendor, framework, or storage technology.
- A dependency has multiple valid implementations by environment or policy.
- Unit tests need to replace the network/database with semantic fakes or stubs.
- The contract belongs to the consumer/application side, while the implementation lives in an adapter.
- Multiple modules need a stable capability without knowing internal details.
- There is a requirement to evolve the API independently and manage compatibility.

Ports should be small and tailored to consumer needs. Do not copy an entire SDK interface into an internal interface and consider dependencies inverted. Design the contract in the application's language and convert vendor types in the adapter.

## 15. When Should You Use a Facade or Adapter?

A facade can simplify a complex subsystem into an API tailored to the caller. An adapter converts an interface or protocol into the contract the consumer needs.

Use them when:

- Consumers would otherwise have to know too many classes or library call sequences.
- Vendor models/exceptions must not leak into the application.
- Multiple consumers repeat the same mapping or error translation.
- Providers may be swapped without wanting to modify consumers.
- Authentication, retries, timeouts, or observability need to be placed at a unified boundary.

Do not add a facade just to rename a single method if it does not reduce what the caller has to know. Nor should an adapter become a place holding business rules, as that blurs the boundary.

## 16. When Should You Use an Event or Queue?

Events can reduce temporal coupling when the producer does not need to know which consumers handle the work next. However, they increase several other forms of coupling:

- Producers and consumers must agree on event schemas and semantics.
- Delivery may be at-least-once, so consumers need idempotency.
- Ordering, replay, retention, and dead-letter handling require policies.
- Business state may become eventually consistent.
- Debugging requires correlation IDs and asynchronous flow observability.

Only use events when the producer genuinely does not need a synchronous result or there is a clear benefit from decoupling in time. If the caller needs to make an immediate decision based on the outcome, a synchronous port with an explicit timeout can be simpler and more accurate.

## 17. Example: Over-Decoupling Increases Indirection

Suppose a module only needs to calculate a total amount:

```java
interface TotalCalculator {
    Money calculate(List<LineItem> items);
}

final class DefaultTotalCalculator implements TotalCalculator {
    public Money calculate(List<LineItem> items) {
        return items.stream()
            .map(LineItem::subtotal)
            .reduce(Money.zero(), Money::add);
    }
}

final class TotalCalculatorFactory {
    TotalCalculator create() {
        return new DefaultTotalCalculator();
    }
}

final class TotalCalculationService {
    private final TotalCalculator calculator;

    TotalCalculationService(TotalCalculatorFactory factory) {
        this.calculator = factory.create();
    }
}
```

If there are no alternative policies, no plugins, and the calculator has no external dependencies, the factory and interface likely bring no benefit. A direct class is easier to read:

```java
final class TotalCalculator {
    Money calculate(List<LineItem> items) {
        return items.stream()
            .map(LineItem::subtotal)
            .reduce(Money.zero(), Money::add);
    }
}

final class TotalCalculationService {
    private final TotalCalculator calculator;

    TotalCalculationService(TotalCalculator calculator) {
        this.calculator = calculator;
    }
}
```

If multiple calculation strategies under different contracts emerge later, the interface can be reintroduced. Adding abstractions once the need is clear usually yields better contracts than predicting prematurely.

## 18. Example: Abstraction That Truly Reduces Coupling

Conversely, if an application calls a payment SDK directly in multiple places, a port/adapter can reduce widespread change:

```java
public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}
```

```java
final class VendorPaymentAdapter implements PaymentGateway {
    private final VendorPaymentClient client;

    VendorPaymentAdapter(VendorPaymentClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        try {
            VendorResponse response = client.createCharge(
                new VendorRequest(request.amount(), request.reference())
            );
            return PaymentResult.accepted(response.transactionId());
        } catch (VendorUnavailableException ex) {
            return PaymentResult.unavailable();
        }
    }
}
```

The application service only knows `PaymentGateway` and internal data types. The adapter contains vendor requests, responses, and exceptions. If the SDK changes, mapping stays localized in the adapter; unit tests for use cases use a fake gateway.

This boundary has costs: mapping, adapter tests, wiring, and contract maintenance. However, if the payment SDK is a volatile dependency used by multiple use cases, those costs may be lower than modifying multiple consumers every time the provider changes.

## 19. Abstractions Can Increase Semantic Coupling

An intermediate layer sometimes hides information the caller needs. For example, an adapter translates all provider errors into a generic `PaymentFailed`. The caller cannot distinguish between:

- Transaction explicitly declined.
- Provider unavailable before receiving the request.
- Request received but response timed out.
- Indeterminate outcome requiring reconciliation.

If the contract loses these distinctions, the caller might retry a transaction that was already charged or falsely report a failure. A good abstraction must preserve meaningful semantics, not merely reduce the number of exception types.

Evaluate contracts against success, error, timeout, duplicate, and recovery scenarios. If the consumer still needs to know provider details to handle things safely, the boundary is incomplete.

## 20. Do Not Create a Microservice Just to Reduce Compile-Time Dependencies

A package dependency can be resolved with module boundaries, public APIs, or in-process ports. Turning it into a networked service adds:

- Network latency and partitions.
- Service-to-service authentication/authorization.
- Retries, timeouts, circuit breakers, and load shedding.
- Serialization, schema evolution, and observability.
- Separate deployment, scaling, and incident response.
- Data consistency and workflows/reconciliation.

If two modules share the same lifecycle, belong to the same team, and require shared transactions, splitting processes may increase cost beyond the benefit. Try modularizing within the same application first if the goal is reducing source-level coupling.

Splitting a service makes sense when independent ownership/deployment/scaling is needed or the business boundary genuinely fits distributed operation. It is an operational and data decision, not merely a package organization decision.

## 21. Measure Benefits After Adding Indirection

Before refactoring, record a few metrics tied to the problem:

- Number of packages/modules that must be modified when a provider changes.
- Number of teams or releases that must be coordinated.
- Test execution time and number of dependencies that must be started.
- Number of tests that must change when an implementation changes.
- Number of vendor/framework types appearing in public APIs.
- Number of bugs or regressions related to the dependency.
- Latency, failure rate, and operational cost if a network boundary is added.

After refactoring, measure the same type of change again. If the number of modules to edit decreases while debugging time spikes due to many mapping layers, revisit the structure. If tests run faster while contract tests do not verify the real adapter, confidence may drop.

A successful abstraction usually makes where to edit clearer, limits the number of affected consumers, and keeps semantics stable. Do not evaluate solely by an increase in interfaces or a reduction in imports.

## 22. Decision Matrix: Add a Layer or Not?

| Question | If the answer is "yes" | Direction to consider |
|---|---|---|
| Does the implementation change independently of the consumer? | The consumer may be dragged along | Port/interface or adapter |
| Does the consumer only need a small capability? | The current API may be too broad | Facade or narrow port |
| Are there genuinely multiple policies/strategies? | Implementation selection is needed | Strategy/registry |
| Is the dependency pure and stable logic? | A separate boundary may be unnecessary | Direct class |
| Does the new layer only forward methods? | No clear benefit yet | Do not add or remove the layer |
| Does mapping lose important semantics? | The contract is insufficient | Preserve information or redesign the contract |
| Is a network boundary being added? | New operational/failure costs arise | Split only with clear deployment/ownership reasons |
| Do tests need to swap out an external dependency? | A real testing seam exists | Constructor injection and fake/stub |

Do not use this table as a rigid rulebook. Combine it with change frequency, ownership, risk, and overall system maintainability.

## 23. Signs of Overengineering

Reconsider the design if:

- A simple operation must pass through multiple facades/services/managers without independent responsibilities.
- Interfaces and implementations always change together.
- A factory only instantiates a single fixed class and encapsulates no creation logic.
- A generic registry allows arbitrary lookups instead of expressing a concrete capability.
- DTOs are created and mapped across multiple layers without hiding any schema.
- An internal module is split into a service without independent ownership or deployment needs.
- DI configuration and qualifiers are harder to understand than the business flow.
- Readers cannot answer what each intermediate layer protects.

Not every multi-layered setup is overengineering. Controller adapters, use cases, ports, and infrastructure adapters can be meaningful boundaries. Evaluate roles, not merely layer counts.

## 24. Signs That Coupling Has Not Been Reduced Enough

Conversely, revisit the design if:

- The application imports vendor SDKs or ORM entities.
- Multiple modules read the same table or internal structure without a contract.
- Changing an implementation forces consumer edits even when semantics have not changed.
- Use case tests require calling a real database/network.
- One failing dependency exhausts resources for other features.
- Consumers must know method call ordering or provider lifecycles.
- Packages/modules have dependency cycles.
- Implementations sharing an interface behave so differently that callers must branch on concrete classes.

In these cases, adding an abstraction may be necessary, but the coupling dimension and contract must be identified before implementation.

## 25. Process for Balancing Coupling and Indirection

When considering a new abstraction layer or removing an existing one, follow these steps:

1. **Describe the current cost.** Use a specific change, bug, or test to demonstrate the coupling.
2. **Identify the coupling dimension.** Source, structural, semantic, temporal, runtime, data, or deployment.
3. **Identify consumers and owner.** Who needs the capability, who owns the contract, and who changes the implementation?
4. **Assess volatility and blast radius.** Change frequency, number of consumers, number of modules/teams, and risk.
5. **Propose the minimal boundary.** Direct class, port, facade, adapter, strategy, event, or module API.
6. **List the new costs.** Mapping, wiring, testing, latency, observability, versioning, and operations.
7. **Check semantics.** Does the new contract preserve the necessary outcomes, errors, invariants, and states?
8. **Compare trade-offs.** Do the coupling-reduction benefits outweigh the indirection costs?
9. **Implement in small steps.** Migrate consumers, maintain compatibility when needed, and remove the old path last.
10. **Re-measure.** Verify the number of places needing edits, test friction, runtime behavior, and ownership clarity.

## 26. Decision Example: A Module or a Service?

Suppose `Invoice` and `Order` currently reside in two packages. Both are developed by the same team, always deployed with the same application, and require a shared transaction when confirming an order. A proposal suggests splitting `Invoice` into a microservice simply because the `orders` package imports the `invoices` package.

Before splitting processes, consider:

- Can we publish an `InvoiceApplicationPort` and keep the implementation within the same deployable?
- Do the two modules truly have independent ownership and lifecycles?
- If split, what workflow/saga will replace the shared transaction?
- Are eventual consistency and reconciliation required?
- Will network failures make the order confirmation flow harder to handle?
- Are scaling or independent deployment needs large enough to offset operational costs?

If the issue is solely a source dependency, a modular monolith with ports may suffice. If invoicing has its own owner, independent load, and requires independent releases, a service boundary may make sense; in that case, design the API, events, data ownership, and failure handling thoroughly.

## 27. Document Decisions and Avoid Trendy Abstraction

For high-impact decisions, briefly record:

- The specific coupling problem and evidence.
- Consumers and owner of the boundary.
- The chosen abstraction and the details it hides.
- The new costs accepted.
- Alternative options considered.
- Re-evaluation criteria when consumer count or volatility changes.

An ADR is not needed for every small interface. However, for splitting services, creating shared contracts, or introducing shared frameworks/registries, decisions should be documented so future teams understand the rationale.

## Key Takeaways

Reducing coupling can increase layers, mapping, wiring, testing, and operational costs. An abstraction is valuable when it hides an independently changing decision, keeps contracts with the right owner, enables implementation substitution, or limits failure boundaries. For pure, stable logic with the same owner, a direct class is often easier to understand than a ceremonial interface. Distinguish source coupling from semantic, temporal, runtime, data, and deployment coupling; choose a solution matching the exact dimension rather than adding interfaces for every problem. Before adding indirection, state the current cost, consumers, volatility, and expected benefits; then account for new mapping, wiring, observability, and operational costs. A modular monolith can be loosely coupled without splitting into microservices. Evaluate by real changes and meaningful tests, not by the count of interfaces or layers. Good design maintains just enough boundaries to isolate change while keeping the collaboration flow easy to understand.
