# Analyzing Number of Types Used and Limitations of Coupling Metrics

**Chapter:** Coupling Metrics  
**Scope:** `SOFTWARE_DESIGN_DESIGN_PRINCIPLE_LOOSE_COUPLING`

When evaluating whether a class or module is tightly coupled, a useful question is: how many external data types must it know about and use? A class that references many repositories, SDKs, entities, framework types, and services typically has more dependency points than a class collaborating only through a few small contracts. The number of types used can therefore serve as an initial signal to find places worth inspecting.

In object-oriented design analysis, **Coupling Between Objects (CBO)** is commonly used to describe the number of other classes with which a class has a dependency relationship. Some tools or project conventions use a variant close to the number of directly referenced types. Specific counting rules are not identical across tools: some count types appearing in signatures, while others also count method calls, annotations, or inheritance relationships. Therefore, before comparing, you must align on scope and counting rules.

This metric is useful for spotting classes with many direct dependencies, but it is not a complete measure of design quality. A class using ten stable, small, abstract types may be easier to change than a class using only three types if all three are volatile concrete implementations that drive business behavior. This lesson explains how to count the number of types used, how to interpret CBO and related metrics, what they do not reflect, and how to combine them with other architectural evidence.

## 1. What Does the Number of Types Used Tell Us?

A class depends on another type when its structure or behavior needs to know that type. For example, an application service might:

- accept `CreateOrderCommand` as a parameter;
- call `OrderRepository` to save the order;
- use `InventoryPort` to reserve stock;
- return `OrderReceipt`;
- use `Clock` to obtain the current time;
- use `BigDecimal` and `Currency` for monetary calculations.

Each referenced type can create a relationship that needs to be managed. If that type changes its signature, semantics, or behavior, the class using it may have to change as well.

The number of types used is usually counted as the **number of distinct types**, not the number of occurrences. If a class uses `OrderRepository` across five methods, distinct-type counting still counts `OrderRepository` as one type, provided the measurement rule examines unique types.

A simple representation:

\[
Types(C)=\{T\mid C\text{ directly references type }T\}
\]

\[
TypeCount(C)=|Types(C)|
\]

In an interpretation close to CBO:

\[
CBO(C)=|\{T\ne C\mid C\text{ is coupled to }T\}|
\]

This is a conceptual model. A specific tool may count only class-to-class coupling across selected relationships, or exclude primitive types, platform libraries, and certain packages. Do not assume every "CBO" report uses the same set of relationships.

### 1.1. Type Count Differs from Call Count

Suppose `OrderService` calls `OrderRepository.findById()` in several branches and calls `OrderRepository.save()` in multiple places. The call count may be high, but the dependency type is still one `OrderRepository`. Conversely, a class might call each dependency only once while referencing a great many distinct types.

The two views answer different questions:

- **Distinct type count/CBO:** how many different types does the class know about and depend on?
- **Call count or usage frequency:** how frequently does the class use that dependency?

A dependency used once on the core execution path can still be critical. Call counts do not replace understanding semantics and impact radius.

## 2. Which Relationships Count as Using a Type?

To count consistently, a team must agree on which relationship kinds create coupling. A static analysis policy can consider the following groups.

| Reference Location | Example | Can It Be Counted? |
|---|---|---|
| Field/attribute | `private OrderRepository orders;` | Yes |
| Method/constructor parameter | `place(CreateOrderCommand command)` | Yes |
| Return value | `OrderReceipt getReceipt()` | Yes |
| Local variable | `PaymentRequest request = ...` | Yes, if the rule counts local types |
| Generic argument | `List<OrderLine>`, `Optional<Customer>` | May count both generic type and type arguments |
| Inheritance/implements | `extends BaseService`, `implements PaymentPort` | Yes |
| Annotation | `@Transactional`, `@JsonProperty` | Depends on tool and measurement goal |
| Exception | `throws PaymentDeclined` or catching `SdkException` | Can be counted |
| Static call | `MoneyFormatter.format(...)` | Can be counted if measuring dependencies via method calls |
| Unused import | `import com.example.LegacyMapper;` without reference | Should not be counted as actual coupling |

For generic types, determine whether both raw types and nested type arguments are counted. For instance, `Map<CustomerId, List<OrderLine>>` might be counted as `Map`, `CustomerId`, `List`, and `OrderLine`, or only a subset depending on tool configuration. What matters is keeping rules consistent across measurement runs.

### 2.1. Imports Are Not Synonymous with Used Dependencies

An `import` line merely helps the compiler resolve type names. An import can be unused, or a wildcard import can obscure the actual number of types. Therefore, counting import lines is not a reliable way to measure coupling.

Conversely, a dependency can appear via a fully qualified name or a static call without an explicit import. Use AST analysis or bytecode/source analysis tools rather than text-line counting.

### 2.2. Platform Types vs. Internal Types

A class using `String`, `UUID`, `Instant`, `BigDecimal`, and `List` does not necessarily carry the same risk as a class using five SDK types from five vendors. Platform types are typically stable, familiar, and have general-purpose semantics. SDK types can bring their own protocols, state, lifecycles, and policies.

You can report separately:

- types within the same module;
- types belonging to other internal modules;
- types belonging to frameworks or third-party libraries;
- language/runtime platform types.

Categorization helps readers understand the source of coupling rather than looking only at one aggregate number.

## 3. Example of Counting Distinct Types in a Class

Consider the following application service:

```java
public final class PlaceOrderService {
    private final OrderRepository orders;
    private final InventoryPort inventory;
    private final PaymentGateway payments;
    private final NotificationPort notifications;
    private final Clock clock;

    public PlaceOrderService(
        OrderRepository orders,
        InventoryPort inventory,
        PaymentGateway payments,
        NotificationPort notifications,
        Clock clock
    ) {
        this.orders = orders;
        this.inventory = inventory;
        this.payments = payments;
        this.notifications = notifications;
        this.clock = clock;
    }

    public OrderReceipt place(CreateOrderCommand command) {
        Instant now = clock.instant();
        Order order = Order.create(command, now);
        Reservation reservation = inventory.reserve(order.lines());
        PaymentOutcome payment = payments.charge(order.total());
        orders.save(order.confirm(reservation, payment));
        notifications.orderConfirmed(order.id());
        return new OrderReceipt(order.id(), payment.status());
    }
}
```

If the type-counting rule includes types explicitly declared in fields, parameters, local variables, return types, and types explicitly named in expressions in the method body (without expanding to every type appearing in the signatures of called methods), the list of distinct types can include:

| Type | Role | Category |
|---|---|---|
| `OrderRepository` | Persist orders | Internal port |
| `InventoryPort` | Reserve inventory | Internal port |
| `PaymentGateway` | Process payment | Internal port |
| `NotificationPort` | Send notifications | Internal port |
| `Clock` | Obtain time | Java platform |
| `CreateOrderCommand` | Use case input | Application type |
| `OrderReceipt` | Use case result | Application type |
| `Instant` | Point in time | Java platform |
| `Order` | Aggregate/domain entity | Domain |
| `Reservation` | Reservation result | Application/domain type |
| `PaymentOutcome` | Payment result | Application type |

Under this illustrative policy, `TypeCount` is 11 types. A CBO tool may report a different number if it excludes local types, excludes platform types, or counts only class-to-class relationships instead of every type reference. When reporting, explicitly document the rule that produced the number 11.

### 3.1. Reading the Number in the Context of Responsibility

The number 11 shows that the class knows about many types, but that is not enough to conclude poor design. The first five dependencies are ports or abstractions with relatively clear responsibilities. Several remaining types are commands, results, and domain models belonging to the use case. This may well be an application service properly fulfilling its role of orchestrating the order placement workflow.

However, `PlaceOrderService` is also coordinating inventory, payment, order persistence, and notification. You should consider whether notifications can be handled via an outbox/event, whether payment and reservation need a saga, and whether the service holds too many policies. The number helps raise questions; analyzing responsibilities and business flows informs the decision.

## 4. CBO and Related Coupling Measurements

CBO is a class-level metric, yet coupling can also be viewed at the module/package level and by dependency direction.

### 4.1. Fan-out and Efferent Coupling

**Fan-out** describes how many other components a component depends on. At the package/module level, the number of outgoing dependencies is often called **efferent coupling (Ce)**.

For example, if the `checkout` module depends on `orders`, `inventory`, `payments`, `pricing`, and `notifications`, then `Ce(checkout)` can be 5 if each package is counted once under the tool's rules.

High fan-out can make a module sensitive to changes from many places. However, a use-case orchestrator may be justified in coordinating several small ports. Check whether dependencies are stable, cohesive, and isolated behind abstractions.

### 4.2. Fan-in and Afferent Coupling

**Fan-in** describes how many components depend on a given component. At the package/module level, the number of incoming dependencies is often called **afferent coupling (Ca)**.

A shared API module has high `Ca` because many modules depend on it. Changes to that module can affect many consumers, so contracts and compatibility must be tightly managed.

High fan-in is not automatically bad. A stable domain module with a small API and strong cohesion can be safely used by many modules. High fan-in becomes concerning when the module changes frequently, has overly broad responsibilities, or lacks a versioning process.

### 4.3. Instability Is Not Dependency Count

A commonly used package-level metric is Instability:

\[
I=\frac{Ce}{Ca+Ce}
\]

Where `Ce` is the number of outgoing dependencies and `Ca` is the number of incoming dependencies under the tool's measurement rules. When both are 0, the metric is undefined; tools may display a special value or omit the package.

- `I` near 0: the package has many incoming dependencies relative to outgoing ones; changing the package can impact many consumers.
- `I` near 1: the package depends on many places and has few consumers depending on it; the package may be structurally easier to change, but it also has many external change sources acting on it.

`I` measures the ratio of dependency direction, not directly the number of types used, complexity, or defect probability. Two packages with the same `I` can have vastly different absolute dependency counts. For example, `Ca=1, Ce=9` and `Ca=10, Ce=90` both have `I=0.9`, yet their scale and operational risk are not the same.

### 4.4. Do Not Mix Measurement Levels

| Metric | Typical Level | Question |
|---|---|---|
| Distinct type count / CBO | Class | How many other types/classes does this class depend on? |
| Fan-out / Ce | Package or module | How many other components does this component depend on? |
| Fan-in / Ca | Package or module | How many components depend on this component? |
| Instability `I` | Package or module | How balanced are incoming and outgoing dependency directions? |
| Dependency cycles | Package/module graph | Are there groups of components in circular dependencies? |

Do not compare a class's CBO with a package's `Ce` as though they shared the same unit. A class with high CBO can live in a package with low `Ce` if those types belong to the same package; a package with high `Ce` can contain many classes with low CBO.

## 5. Same Number of Types, Different Coupling Levels

An aggregate number does not reflect the risk level of each dependency. Compare two classes that both reference four types.

```java
final class InvoiceFormatter {
    private final Clock clock;
    private final Locale locale;
    private final Currency currency;
    private final NumberFormatFactory formats;
}
```

```java
final class PaymentProcessor {
    private final VendorPaymentClient client;
    private final VendorPaymentRequest request;
    private final VendorPaymentStatus status;
    private final VendorPaymentExceptionMapper exceptionMapper;
}
```

Both examples have four type references under simple counting. Yet the first class uses relatively stable platform types or abstractions. The second class is tied directly to a vendor's model; swapping the SDK could alter the request, status, and errors alike.

Raw counts do not tell you:

- whether the dependency is a concrete implementation or an abstraction;
- whether the dependency is stable or changes frequently;
- whether the dependency belongs to the same module or an external vendor;
- whether the dependency sits on the core execution path or serves only an optional branch;
- whether a dependency exposes extensive semantics or lifecycle rules.

Therefore, you may group or assign risk weights in internal analysis, but you must publish the calculation method. A weighted score is no longer standard CBO; it is a team-specific custom metric and should not be compared directly against other tools.

## 6. Limitations of Type Count / CBO Metrics

The number of types used is a helpful structural measurement, but it has major limitations.

### 6.1. Does Not Measure Dependency Stability

A class depending on five stable interfaces may carry less risk than a class depending on two volatile concrete SDK types. CBO counts relationships; it does not assess how likely a dependency is to change or the impact when it changes.

To understand risk, examine owner, release cadence, API compatibility, change history, and replaceability of each dependency.

### 6.2. Does Not Measure Contract Depth or Complexity

A single `PaymentGateway` type could hide a simple contract or a complex state machine with many states, timeouts, retries, and reconciliation. Both are counted as one type.

Conversely, a DTO with many nested types that carries only immutable data can produce many type references without making callers depend on extensive behavior.

### 6.3. Does Not Measure Runtime Frequency or Criticality

Static coupling metrics do not tell you whether a dependency is called once a day or thousands of times per second. Nor do they show whether the dependency sits on the critical path, causes tail latency, or fails entire requests when unavailable.

To evaluate runtime coupling, supplement with distributed tracing, service maps, latency, error rates, availability, and incident history.

### 6.4. Does Not Measure Semantic Coupling

Two modules may not import any of each other's classes yet still depend on the same hidden conventions: status strings, database column names, environment configuration, timestamp formats, or event processing order. Referenced type counts can be low while semantic changes still cause cascading impact.

For example, two services both read `orders.status` directly from a shared database. There is no direct type reference between them, yet both depend on the schema and meaning of the status column. Source-code CBO may miss this relationship.

### 6.5. Does Not Fully Measure Temporal and Availability Coupling

A class referencing only a single `WorkflowCoordinator` may still depend on the call order and runtime availability of many downstream services behind it. CBO sees one type, while the runtime dependency graph can be very broad.

Similarly, a single facade can synchronously call multiple services; the caller's type count is low, yet availability coupling remains high. You need to read contracts and trace across layers to understand this.

### 6.6. Misses Dynamic and Configuration Dependencies

Reflection, bean-name dependency injection, service locators, plugin registries, dynamic class loading, scripts, environment variables, and route configurations can create runtime relationships not fully visible from static type references.

A module can call another service via a URL string or topic name; CBO does not necessarily record that service as a class dependency.

### 6.7. Type Count Does Not Reflect Cohesion

A class with few dependencies can still hold multiple unrelated responsibilities. A class with many dependencies can be an orchestrator designed to coordinate a well-bounded use case.

Evaluating cohesion requires inspecting whether methods serve a single purpose, whether data and rules fit together, and whether the class has a unified reason to change. Cohesion cannot be concluded from CBO alone.

### 6.8. Tools May Count Differently

Different tools may:

- include or exclude platform types;
- count fields, parameters, local variables, and return types differently;
- count inheritance, annotations, exceptions, or method calls;
- count nested generic types or only raw types;
- count direct or transitive dependencies;
- analyze source code, bytecode, or build dependency graphs.

Hence, a threshold such as "CBO above 10 is bad" has no universal meaning without knowing the tool, language, counting rules, and module category being evaluated.

## 7. Reading Metrics Through a Comparative Example

Suppose an analysis report covers three classes:

| Class | Distinct type count | Initial observation |
|---|---:|---|
| `Money` | 4 | Likely reasonable if the types all serve value representation |
| `OrderApplicationService` | 12 | Need to check whether this is an intentional orchestrator or accumulating too many responsibilities |
| `LegacyPaymentManager` | 5 | The count is not high, yet it may be risky if it depends directly on an SDK and shared database |

Do not rank the three classes solely by the number. Open each class's dependency list and ask:

1. Which types belong to stable contracts, and which are concrete implementations?
2. Which dependencies change frequently or are owned by other teams?
3. Which dependencies have many consumers and require compatibility management?
4. Which dependencies lie on the core execution path?
5. Are there hidden relationships via database, messages, configuration, or call ordering?
6. Do the types used serve a single responsibility?

### 7.1. Comparing by Dependency List

A good report does not just state `CBO = 12`. It should show the list of types, their sources, and the counted relationships. For example:

| Dependency | Source | Relationship | Review Priority |
|---|---|---|---|
| `OrderRepository` | Internal port | Constructor/field | Low if contract is stable |
| `InventoryPort` | Internal port | Constructor/field | Review reservation and error semantics |
| `PaymentGateway` | Internal port | Constructor/field | Review idempotency and unknown outcomes |
| `VendorPaymentClient` | External SDK | Method body | High if exposed outside adapter |
| `VendorPaymentStatus` | External SDK | Return mapping | High if persisted or published directly |
| `Clock` | Java platform | Constructor/field | Usually stable, easy to substitute in tests |

This list helps pinpoint the cause of coupling. If SDK types appear in the application layer, an adapter may be needed. If many dependencies are small, stable ports, a high count does not necessarily require refactoring.

## 8. Combining Type Counts with Other Evidence

To meaningfully evaluate coupling, use multiple perspectives instead of a single score.

| Evidence | What It Adds |
|---|---|
| CBO/distinct type count | Number of directly dependent types/classes |
| Fan-in/Ca | Number of consumers depending on a package/module |
| Fan-out/Ce | Number of packages/modules a component depends on |
| Dependency graph and cycle detection | Dependency direction, circular dependencies, and connected clusters |
| Change history | Files/modules that frequently change together |
| Ownership and release cadence | Coordination capacity when a dependency changes |
| Contract tests | Ability to swap implementations without breaking callers |
| Distributed traces | Runtime dependencies, latency, and critical path |
| Incident/SLO data | Impact radius and availability coupling |
| Cohesion/responsibility review | Whether the types serve a common purpose |

### 8.1. Change Coupling

If two modules frequently have to be modified together in pull requests despite having no direct type dependency, semantic coupling or a hidden contract may exist. Change history helps uncover this relationship. However, changing together does not prove one module caused the change in the other; both may be responding to a larger business requirement.

### 8.2. Dependency Graph

Dependency graphs show the direction and structure of relationships. A group of modules forming a cycle can be hard to test and release independently. A central module with high fan-in may be a critical shared contract or an overly broad dependency point.

### 8.3. Runtime Traces

Traces identify calls occurring in an actual request, including dependencies through gateways or service discovery that source-level CBO cannot see. Combining traces with dependency graphs helps separate compile-time dependencies from dependencies actually sitting on the execution path.

## 9. Using Metrics to Find Places to Inspect, Not to Minimize Counts at All Costs

When a class has high CBO, do not immediately split it into numerous interfaces or extract every call into a new service. First, review the dependency list and why the class needs to know them.

Several courses of action may be suitable:

- **Keep dependencies behind ports:** if an application service depends directly on an SDK, define a port around application capabilities and move the SDK into an adapter.
- **Narrow contracts:** replace overly broad interfaces with small ports tailored to the capabilities callers actually need.
- **Split responsibilities:** if a class has multiple dependency groups serving different reasons to change, extract cohesive use cases or domain services.
- **Hide internal data types:** do not put entities, provider DTOs, or framework types in public signatures.
- **Remove unnecessary dependencies:** delete unused imports, fields, parameters, or services.
- **Keep intentional orchestrators:** if a use case genuinely must coordinate multiple ports, do not split it just to make numbers look nicer.

### 9.1. Example of Meaningful Coupling Reduction

Before extraction, `CheckoutService` directly used `StripeClient`, `PaymentIntentCreateParams`, `PaymentIntent`, `StripeException`, and `RequestOptions`. Those types forced the use case to understand the SDK.

After introducing application-owned `PaymentGateway`, `PaymentRequest`, `PaymentOutcome`, and error contracts, Stripe types appear only inside `StripePaymentGateway`. `CheckoutService`'s CBO may drop or shift depending on how tools count, but the main benefit is that the dependency now sits behind a stable, replaceable contract.

### 9.2. Example of Lowering Numbers While Worsening Design

If you bundle ten dependencies into an `ApplicationFacade` with hundreds of methods, callers may reference only one type. Type count drops, yet the facade becomes a massive hub that can accumulate many responsibilities and cause changes in one capability to affect unrelated callers.

Similarly, using `Object`, `Map<String, Object>`, or `String` parameters to avoid declaring multiple types does not eliminate semantic coupling. It merely weakens the contract, makes verification harder, and introduces runtime errors.

## 10. Setting Thresholds and Tracking Trends

An organization can set warning thresholds for CBO or type count, but thresholds should be calibrated to the codebase.

Helpful principles:

- Compare classes with the same role and architectural layer.
- Track a class's trend across multiple versions rather than looking at a single snapshot.
- Use thresholds to prompt review or explanation, not to automatically conclude bad code.
- Document the tool, version, package scope, and counting rules.
- Separate internal, platform, and third-party dependencies if that aids interpretation.
- Prioritize hotspots with frequent changes, many defects, or many impacted consumers.
- Do not set a goal to reduce CBO if reduction introduces unnecessary abstractions or obscures semantics.

For instance, a team might warn when a class exceeds an agreed internal threshold, then ask the PR author to explain the dependency groups and responsibility rationale. That threshold is a project policy, not a universal law for every language or architecture.

## 11. Process for Analyzing Number of Types Used

When reviewing a class or module, follow this sequence:

1. **Identify the measurement unit.** Are you analyzing a class, package, or module?
2. **Choose counting rules.** Which relationships are included: fields, parameters, returns, locals, generics, inheritance, annotations, exceptions, or method calls?
3. **Count distinct types.** Do not confuse import count or call count with the number of distinct types.
4. **Classify dependency sources.** Internal, platform, framework, SDK, or external system.
5. **Inspect signatures and roles.** Which types belong to contracts, and which are leaked implementations?
6. **Check dependency direction.** Supplement with fan-in, fan-out, Ca, Ce, and dependency graphs at the appropriate level.
7. **Check hidden coupling.** Inspect database schemas, events, configuration, shared state, call ordering, and runtime traces.
8. **Cross-reference change history.** Check whether dependencies frequently change together or cause incidents.
9. **Choose action by root cause.** Keep, swap ports, narrow contracts, split responsibilities, or leave unchanged if the current structure is sound.
10. **Monitor after refactoring.** Verify that tests, replaceability, and actual change scope improve.

An analysis report should record at least: unit of measurement, tool and version, counting rules, metric value, list of key dependencies, risk assessment, and rationale for proposed actions. Numbers without accompanying measurement methodology are easily misinterpreted.

## 12. Questions to Ask When Reading a Coupling Report

- Is the reported number distinct type count, CBO, fan-out, or a custom metric?
- Are platform types and third-party library types counted identically?
- Does the tool count nested generic types, local variables, and method calls?
- Are dependencies stable interfaces or concrete implementations?
- Could a single dependency hide multiple services or responsibilities behind it?
- Is there coupling via database, event schemas, global config, or call timing that the metric misses?
- Does the class have many dependencies because of one unified use case or multiple unrelated reasons to change?
- Is there evidence from change history, contract tests, traces, or incidents supporting the assessment?
- Does a proposal to lower the metric actually improve changeability, testability, and replaceability?

## 13. Conclusion

Number of types used and CBO provide a structural signal: they show how many other types or classes a class references under chosen measurement rules. They help identify classes with many direct dependencies, compare trends, and locate where contracts or responsibilities need review.

However, a single number does not tell you how stable dependencies are, whether they are abstractions or implementations, whether they sit on the critical path, or whether semantic and temporal coupling hide behind them. Fan-in, fan-out, dependency graphs, change history, contract tests, and runtime traces add those missing perspectives.

Use metrics to ask questions and guide reviews, not as standalone optimization targets. Only refactor once you have identified the cause: leaked SDK types, overly broad contracts, non-cohesive responsibilities, or unnecessary dependencies. Loose coupling is judged by the ability to change and replace with controlled impact; type count is only one piece of evidence toward that conclusion.
