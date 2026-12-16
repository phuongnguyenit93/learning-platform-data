# Measuring Incoming and Outgoing Dependencies by Analysis Level

To evaluate whether a design is loosely coupled, you need to observe who a component depends on and which components depend on it. These two directions are commonly measured using **afferent coupling** (Ca) and **efferent coupling** (Ce). At a simple level, Ca tells you how many other components need to know about a component; Ce tells you how many other components it needs to know about to fulfill its responsibilities.

A class with high outgoing dependencies may be orchestrating too many collaborators. A package with high incoming dependencies may be an important foundation that many modules rely on, so changes there need to be controlled carefully. However, dependency counts alone do not prove good or bad design. You need to measure at the right analysis level, define exactly which dependency edges are counted, and read the results alongside responsibilities, stability, and dependency direction.

This lesson explains how to measure Ca and Ce at the class, module, and package/component levels; how to calculate derived metrics; how to identify cycles and high-impact change areas; and how to use metrics to guide refactoring without turning numbers into superficial targets.

## 1. Understanding Incoming and Outgoing Dependencies

### 1.1. Efferent Coupling (Ce)

Ce is the number of distinct components that a component directly depends on. It indicates how many collaborators or abstractions outside the measured scope the component must know about.

For example, `OrderCheckout` directly calls:

- `OrderRepository` to persist the order.
- `InventoryReservation` to hold stock.
- `PaymentAuthorization` to authorize payment.
- `Clock` to get the current time.

If you are measuring `OrderCheckout` at the class level and counting direct dependencies, Ce is 4. If `Clock` is provided via an internal abstraction, it is still a dependency; using an interface does not eliminate the dependency edge.

A high Ce can signal that a class has too many responsibilities or has to coordinate too many capabilities. However, a genuine orchestrator may need multiple independent collaborators. You need to inspect whether the dependencies serve a single cohesive use case or are pulling unrelated reasons to change into the same component.

### 1.2. Afferent Coupling (Ca)

Ca is the number of other components that directly depend on the component being measured. It indicates how many consumers could potentially be affected if that component changes its contract or behavior.

For example, an `OrderContracts` package is used by:

- Checkout module.
- Fulfillment module.
- Customer Support module.
- Reporting module.

At the package level, Ca of `OrderContracts` is 4 if those four packages have direct dependency edges pointing to it.

A high Ca can indicate that a component plays a shared role with a large impact radius. A breaking change there could force many consumers to adjust. Therefore, components with high Ca generally need stable contracts, versioning, and solid compatibility testing.

### 1.3. Edge Direction Must Follow a Consistent Convention

In this lesson, arrows are drawn from consumer to dependency:

~~~mermaid
flowchart LR
    CHECKOUT[Checkout] --> CONTRACTS[Order Contracts]
    FULFILLMENT[Fulfillment] --> CONTRACTS
    SUPPORT[Customer Support] --> CONTRACTS
    REPORTING[Reporting] --> CONTRACTS
    CHECKOUT --> INVENTORY[Inventory Port]
    CHECKOUT --> PAYMENT[Payment Port]
~~~

With this drawing convention:

- Ca of Order Contracts is the number of components with arrows pointing into it.
- Ce of Checkout is the number of components to which Checkout has outgoing arrows.
- An edge represents a direct dependency relationship, not the number of runtime method calls.

Some tools display graphs in the opposite direction. When reading a report, confirm the convention before interpreting Ca and Ce.

### 1.4. Ca/Ce Is Not Call Count

If Checkout calls `PaymentAuthorization` 100 times in a single request, that is still one direct dependency when counting by distinct components. If ten different classes depend on `PaymentAuthorization`, Ca of that abstraction may be 10.

Distinguish between:

- **Number of distinct dependencies:** the number of directly connected components.
- **Fan-in/fan-out by reference:** the number of types or modules referencing a component.
- **Runtime call frequency:** how many times calls occur over a period.
- **Criticality of dependency:** the consequences when a dependency is unavailable or changes.

Ca and Ce typically measure static dependency structure. They do not replace profiling, tracing, or measuring runtime communication frequency.

## 2. Defining the Analysis Level Before Counting

The same codebase can be measured at multiple levels. A Ca or Ce number is only meaningful when you know what unit is being counted.

### 2.1. Class Level

At the class level, the unit of analysis is a class, interface, or type defined according to the project's convention.

For example:

~~~ts
class PlaceOrder {
  constructor(
    private readonly inventory: InventoryReservation,
    private readonly payment: PaymentAuthorization,
    private readonly orders: OrderRepository,
  ) {}

  async execute(input: PlaceOrderInput): Promise<Order> {
    const reservation = await this.inventory.reserve(input);
    const authorization = await this.payment.authorize(input);

    const order = createConfirmedOrder(
      input,
      reservation,
      authorization,
    );

    await this.orders.save(order);
    return order;
  }
}
~~~

If you only count the types that `PlaceOrder` directly references, its Ce includes `InventoryReservation`, `PaymentAuthorization`, `OrderRepository`, and input/output types if the convention also counts type references. Another report might only count called collaborators and exclude DTOs or primitive types.

Therefore, when measuring at the class level, explicitly state whether you count:

- Constructor parameters.
- Field types.
- Method parameters and return types.
- Inheritance and interface implementation.
- Compile-time-only imports.
- Static/global dependencies.
- Calls to other classes.

To compare across modules, you must use the same convention.

### 2.2. Module Level

At the module level, group classes belonging to the same functional boundary. A module can be a feature folder, an internal package, or a bounded context depending on the repository structure.

For example:

~~~text
checkout/
  PlaceOrder
  CheckoutValidator
  OrderPricing
  CheckoutController

inventory/
  InventoryReservation
  StockRepository

payments/
  PaymentAuthorization
  PaymentAdapter
~~~

If Checkout has four internal classes and they call each other, edges inside Checkout are not counted as outgoing dependencies leaving the module when measuring inter-module coupling. The Checkout module depends externally on Inventory and Payments; if counting only module-level dependencies, Ce of Checkout is 2.

This grouping reveals coupling at module boundaries. It avoids letting the number of internal classes artificially inflate a module's external dependency count.

### 2.3. Package or Component Level

At the package/component level, the unit of analysis is typically a package that can be built, versioned, or deployed relatively independently.

For example:

~~~text
application
  -> domain-contracts
  -> persistence-adapter
  -> payment-adapter

persistence-adapter
  -> domain-contracts
  -> database-driver

payment-adapter
  -> domain-contracts
  -> vendor-payment-sdk
~~~

If `application` depends on `domain-contracts`, `persistence-adapter`, and `payment-adapter`, Ce of `application` is 3 according to the package graph. Ca of `domain-contracts` is 3 if three other packages have direct dependency edges pointing to it.

At the component level, a component can be an independently deployable service. In that case, edges may represent API calls, message contracts, or deployment/runtime dependencies. You must separate these edge types because importing a package and calling a service over the network do not have the same semantics.

### 2.4. Do Not Mix Numbers Across Different Levels

Do not add class Ca with package Ce and compare them as a single metric. The units and scopes are different.

You can create a table by level:

| Level | Counting Unit | Primary Question |
|---|---|---|
| Class | Class/type | How many collaborators does this class know, and how many clients does it have? |
| Module | Internal feature/module | How many other modules does this module depend on? |
| Package | Buildable package | How many packages could changing this package affect? |
| Component/service | Service or deployable component | How many consumers depend on this capability/API? |

When comparing over time, keep the definition of the analysis level and edge identification consistent.

## 3. Consistent Dependency Counting Rules

### 3.1. Count Direct Dependencies

If module A imports B, and B imports C, then A has a direct dependency on B. C is a transitive dependency of A through B, unless A also references C directly.

~~~mermaid
flowchart LR
    A[Module A] --> B[Module B]
    B --> C[Module C]
~~~

At the module level, Ce of A is 1 in this graph. Do not count C toward A's direct Ce merely because C appears in the transitive dependency tree.

You can also measure transitive reachability to understand deep impact scope, but give it a separate name. Do not mix direct and transitive dependencies into the same Ca/Ce number.

### 3.2. Count Distinct Components, Not Repeated References

If a class uses three methods from the same repository, it still has one dependency on that repository. If a module imports the same package in ten files, module-level Ce still counts that package once.

This is counting by the set of distinct dependencies:

\[
Ce(X) = |\{Y \mid X \rightarrow Y\}|
\]

\[
Ca(X) = |\{Y \mid Y \rightarrow X\}|
\]

Where X and Y are units at the same analysis level and the arrow represents a direct dependency.

### 3.3. Define Edge Types

Not all relationships carry the same meaning. You can classify them into:

- Compile-time dependency: import or type reference.
- Runtime dependency: object called or used at runtime.
- Data dependency: a module reads or writes another module's data.
- Deployment dependency: a component requires a service or package to be present at deployment.
- Build/plugin dependency: build tools or plugins needed to produce an artifact.
- Test-only dependency: appears only in tests.

An aggregate report can count multiple edge types, but when evaluating business coupling, you need to filter for the right type. For example, a test module using a test framework should not be treated the same as a domain module's runtime dependency.

### 3.4. Distinguish Interface and Implementation Dependencies

If Checkout depends on the `PaymentAuthorization` interface, and the Stripe adapter implements that interface, there are two relationships to distinguish:

- Checkout depends on the abstraction to invoke the capability.
- The Stripe adapter depends on the abstraction to implement the contract.

If Checkout directly imports the Stripe SDK or instantiates `StripePaymentClient`, that is a concrete implementation dependency and increases vendor coupling.

Dependency Injection can change where implementations are wired, but it does not automatically eliminate all edges. You need to measure both source-level references and wiring at the composition root when they are relevant to the question being analyzed.

## 4. Example of Calculating Ca and Ce at the Module Level

Suppose there are five modules:

- Checkout.
- Orders.
- Inventory.
- Payments.
- Notifications.

Direct dependency graph:

~~~mermaid
flowchart TD
    CHECKOUT[Checkout] --> ORDERS[Orders]
    CHECKOUT --> INVENTORY[Inventory]
    CHECKOUT --> PAYMENTS[Payments]
    ORDERS --> NOTIFICATIONS[Notifications]
    INVENTORY --> ORDERS
    PAYMENTS --> ORDERS
~~~

From the graph, count incoming and outgoing edges:

| Module | Ca | Ce | Interpretation |
|---|---:|---:|---|
| Checkout | 0 | 3 | No module in the set depends on Checkout; Checkout uses three modules |
| Orders | 3 | 1 | Checkout, Inventory, and Payments depend on Orders; Orders uses Notifications |
| Inventory | 1 | 1 | Checkout depends on Inventory; Inventory uses Orders |
| Payments | 1 | 1 | Checkout depends on Payments; Payments uses Orders |
| Notifications | 1 | 0 | Orders depends on Notifications; Notifications has no module-level dependencies in the set |

Note: these numbers are only valid for the illustrative graph and the scope of these five modules. If there are other modules outside the set, Ca may change. Edges to external libraries are also excluded from this internal module table.

### 4.1. Interpreting High Ca in Orders

Orders has Ca equal to 3. That indicates three other modules directly depend on it. If you change the Order contract or how state is persisted, Checkout, Inventory, and Payments may need adjustments.

This does not mean Orders must be immutable. Instead:

- Keep APIs and domain contracts stable.
- Add fields in a backward-compatible way when possible.
- Use versioning or adapters for breaking changes.
- Maintain contract tests for consumers.
- Avoid exposing persistence structures to other modules.

High Ca means changes need to be coordinated more carefully.

### 4.2. Interpreting High Ce in Checkout

Checkout has Ce equal to 3. It depends on Orders, Inventory, and Payments. This can be a reasonable level for an order-placement orchestration use case.

If Ce keeps growing because Checkout directly reads Customer, calls Email, writes Analytics, queries Pricing, manipulates the database, and drives multiple SDKs, you need to examine which responsibilities belong to the main workflow and which can be split into capabilities or event consumers.

Do not split solely to lower Ce. If a workflow genuinely must coordinate three mandatory steps, keeping those ports in one use case can make the business flow clearer.

## 5. Metrics Derived from Ca and Ce

### 5.1. Instability (I)

A commonly used package-level metric is Instability:

\[
I = \frac{Ce}{Ca + Ce}
\]

I lies between 0 and 1 when the sum Ca + Ce is greater than 0.

- I near 0: the package has many incoming dependencies and few outgoing dependencies; it is relatively stable structurally.
- I near 1: the package has many outgoing dependencies and few consumers depending on it; it is structurally easier to change.

If Ca = 0 and Ce = 0, the formula is undefined. Do not arbitrarily assign I = 0 or I = 1; record N/A or choose a documented convention.

Instability does not measure defect counts, deployment frequency, or probability of change. It describes relative position in the dependency graph.

### 5.2. Calculating I from the Example

For the Orders module:

- Ca = 3.
- Ce = 1.

\[
I_{Orders} = \frac{1}{3 + 1} = 0.25
\]

Orders has I = 0.25 in the illustrative graph. It has more consumers than outgoing dependencies, so it is structurally relatively stable.

For Checkout:

- Ca = 0.
- Ce = 3.

\[
I_{Checkout} = \frac{3}{0 + 3} = 1
\]

Checkout has I = 1. That does not mean Checkout is poorly designed; it may be a module at the edge of the application that depends on other capabilities and is not used by any internal module.

### 5.3. Abstractness (A) and Distance from Main Sequence (D)

At the package level, you can combine Instability with abstractness:

\[
A = \frac{\text{number of abstract types}}{\text{total number of types}}
\]

\[
D = |A + I - 1|
\]

In common measurement practices, an abstract type can be an interface or an abstract class; classification rules must be aligned with the language and tooling. D near 0 indicates the package lies close to the balance line between abstractness and stability according to this model.

Low D should not be treated as automatic proof of quality. A small, concrete domain package can make sense; an overly abstract package can also make the design hard to understand. This metric is a complementary perspective, not a substitute for evaluating contracts and responsibilities.

### 5.4. Do Not Use a Single Metric as an Overall Quality Score

Ca, Ce, I, and D help ask questions:

- Who depends on this package?
- Who does this package depend on?
- How many consumers could a change propagate to?
- Is a stable package exposing appropriate abstractions?
- Is an edge package accumulating too many responsibilities?

They do not directly answer:

- Is the contract business-accurate?
- Can the dependency be safely replaced?
- Is the module cohesive?
- Can runtime tolerate failures?
- Do tests cover critical boundaries?

You need to combine them with those forms of evidence.

## 6. Measuring at Class, Module, and Package Levels

### 6.1. Example of the Same System at Three Levels

Suppose the Checkout module has four classes:

- `CheckoutController`.
- `PlaceOrder`.
- `CheckoutValidator`.
- `OrderMapper`.

`PlaceOrder` uses `InventoryReservation`, `PaymentAuthorization`, and `OrderRepository`. `CheckoutController` uses `PlaceOrder`. `CheckoutValidator` and `OrderMapper` are used internally within Checkout.

At the class level, `PlaceOrder` may have Ce equal to 3 main collaborators; Ca depends on the number of classes calling it directly.

At the module level, edges between `CheckoutController`, `PlaceOrder`, `CheckoutValidator`, and `OrderMapper` are grouped inside Checkout. If Checkout only depends externally on Inventory, Payments, and Orders, the module's Ce is 3.

At the package level, if those modules are packaged together in a `checkout-app` package, edges can be aggregated further by package. If `checkout-app` only depends on `application-contracts` and adapter APIs, Ce at the package level will differ from Ce at the module level.

The same system produces different numbers because the unit of analysis differs; there is no contradiction.

### 6.2. Illustrative Analysis Table

| Component | Class-level Ca/Ce | Module-level Ca/Ce | Package-level Ca/Ce |
|---|---|---|---|
| PlaceOrder | Ca by calling classes; Ce by direct collaborators | Counted inside Checkout | Counted inside checkout-app |
| Checkout | Not applicable if module has multiple classes | Ca by using modules; Ce by external modules | Ca/Ce by dependent packages |
| Order Contracts | Ca by consumer classes | Ca by consumer modules | Ca by consumer packages |
| Payment Adapter | Ca by classes calling port/adapter | Ca by using modules | Ca by using packages |

This is a skeleton table for analysis; specific numbers must come from the codebase's dependency graph.

### 6.3. When to Prioritize Which Level?

- Use class-level when a class has an oversized constructor, many collaborators, or is hard to unit test.
- Use module-level when evaluating feature boundaries and dependency levels between parts of an application.
- Use package-level when managing versioning, public APIs, build graphs, or independent releasability.
- Use component/service-level when evaluating network APIs, event contracts, deployment dependencies, and operational impact.

Do not use package-level Ca/Ce to conclude that a specific class has too many responsibilities. Measure at the level that matches the question.

## 7. Analyzing Dependency Direction

### 7.1. Dependency Direction Matters More Than Raw Count

A module with Ce = 5 can be reasonable if it depends on five stable abstractions. A module with Ce = 2 can still be tightly coupled if those two dependencies are highly volatile concrete implementations whose types leak into the public API.

When inspecting each edge, ask:

- Does the consumer depend on an abstraction or an implementation?
- Who owns the contract?
- Does the contract reflect the consumer's needs?
- Is the dependency in a more stable layer?
- Does changing the implementation force the consumer to change too?

Dependency Inversion aims to place abstractions at appropriate boundaries so high-level policies do not depend on infrastructure details.

### 7.2. Dependency Injection Changes Wiring, Not Dependencies

For example:

~~~ts
class PlaceOrder {
  constructor(
    private readonly payments: PaymentAuthorization,
  ) {}
}

class StripePaymentAdapter implements PaymentAuthorization {
  // Implements the contract using the provider's SDK.
}

const placeOrder = new PlaceOrder(
  new StripePaymentAdapter(),
);
~~~

`PlaceOrder` still has a dependency on `PaymentAuthorization`. The composition root has a dependency on `StripePaymentAdapter` to wire the implementation.

What improves is that `PlaceOrder` does not directly depend on the Stripe SDK. The source-level graph and wiring graph need to be read separately to understand both architectural dependency direction and where implementations are selected.

### 7.3. Finding Edges Going Against Layers

For example, Domain directly importing a database adapter or HTTP framework can create dependencies pointing against the intended architectural direction.

~~~mermaid
flowchart TD
    APP[Application] --> DOMAIN[Domain]
    INFRA[Infrastructure] --> DOMAIN
    DOMAIN -. reverse dependency to review .-> INFRA
~~~

In layered or hexagonal architecture, application/domain typically owns ports; infrastructure implements ports. If domain imports an adapter, you may need to move the abstraction inward and have the adapter depend on that abstraction.

Not every cross-layer import is wrong; it depends on the project's architectural conventions. Metrics help surface edges for review, not automatically decide whether an edge is valid.

## 8. Detecting Cycles and Dependency Clusters

### 8.1. Cycles Make Changes Hard to Isolate

A cycle occurs when A depends on B, B depends on C, and C in turn depends on A.

~~~mermaid
flowchart LR
    A[Orders] --> B[Inventory]
    B --> C[Payments]
    C --> A
~~~

Cycles can cause:

- Difficulty determining build or initialization order.
- Difficulty splitting packages or deploying independently.
- Small changes propagating across multiple modules.
- Tests needing to spin up multiple modules together.
- Difficulty replacing one implementation without affecting the rest.

Distinguish compile-time cycles from runtime call loops. The two can be related, but are not necessarily the same.

### 8.2. Use Ca/Ce to Find Central Points, Then Check Cycles

A package with high Ca may be a central hub for many consumers. A group of packages with both high Ce and high Ca may form a dense coupling cluster.

Combine:

- Package-level Ca/Ce.
- Dependency path lists.
- Strongly connected components (SCC) analysis.
- Internal edges versus boundary-crossing edges.
- Historical co-change frequency if data is available.

Not every cycle needs to be eliminated immediately. Packages may be grouped as a shared release unit. However, if a cycle hinders testing, building, or independent changes, consider extracting abstractions or shifting responsibilities.

### 8.3. Breaking Cycles with Abstractions or Events

If Orders and Inventory depend directly on each other, you can:

- Move a stable contract to the appropriate owning module.
- Extract workflow orchestration to the application layer.
- Emit an event when a state has occurred instead of calling back into the source module.
- Use a separate query/read model when only read data is needed.
- Move logic to the module that truly owns that rule.

Do not convert every call into an event just to remove an edge. If the caller needs a synchronous result, an abstraction or orchestration may be more appropriate.

## 9. From Metrics to Refactoring Decisions

### 9.1. Prioritize by Change Impact

A component with high Ca typically has many direct consumers. Before changing it, examine:

- Is there a breaking change?
- Which consumers are affected?
- Can a new API be added in a backward-compatible manner?
- Is an adapter or version transition needed?
- Are there contract tests for major consumers?

A component with high Ce typically has many outgoing dependency sources. Check whether it is coordinating too many responsibilities or depending on volatile implementations.

### 9.2. Combine Metrics with Volatility

A package with high Ca that rarely changes may be stable and well suited as a shared contract. A package with high Ca that changes constantly can be a source of cascading impact.

You can supplement with historical data:

- Number of changes over a time period.
- Number of consumers forced to change for the same modification.
- Number of pull requests touching multiple modules simultaneously.
- Frequency of failures after version upgrades.
- Number of breaking changes or hotfixes.

This data helps separate coupling with real-world risk from coupling that only exists in a static graph.

### 9.3. Do Not Refactor Just to Make Numbers Look Good

For example, reducing a class's Ce by moving all dependencies into an `ApplicationServices` object might drop the Ce number from 8 to 1, but the actual dependencies still exist and become hidden.

Similarly, splitting a module into many small packages can alter Ca/Ce without reducing required knowledge or reasons to change.

Refactoring is valuable when:

- Contracts become smaller and clearer.
- Implementations can be replaced independently.
- Consumers no longer know details outside their responsibility.
- Cycles or reverse dependencies are intentionally eliminated.
- Tests can focus on stable boundaries.
- Real-world changes propagate less.

### 9.4. Example Decision Based on Ca/Ce

Suppose a `SharedModels` package has Ca = 18, Ce = 2, and changes frequently. It contains DTOs, database entities, HTTP response types, and internal enums used by many modules.

This is a signal to investigate because:

- Many consumers depend on the same package.
- The package changes frequently.
- Data types may belong to different bounded contexts.
- A persistence or API change can force many modules to update.

A suitable direction may be splitting contracts by capability, keeping domain contracts stable, mapping data at adapters, and eliminating shared internal entities. After refactoring, re-measure the graph and track how many consumers actually have to be modified.

## 10. Collecting Metrics from Tooling

### 10.1. Source Dependency Analysis

Depending on the language and build system, you can use:

- IDE dependency graph tools.
- Static analysis or architecture testing.
- Package manager dependency trees.
- Import and module boundary analyzers.
- Build graphs from Maven, Gradle, Bazel, or .NET.
- Code metrics tools for classes/packages.

Identify whether the tool counts imports, type references, method calls, or package edges. Reports can differ even when analyzing the exact same repository.

### 10.2. Example Commands to Inspect Dependency Graphs

With Maven:

~~~bash
mvn dependency:tree
~~~

With Gradle:

~~~bash
./gradlew dependencies
~~~

With Node.js:

~~~bash
npm ls --all
~~~

These commands mainly show dependency/build graphs. They do not automatically provide all class- or module-level Ca/Ce values. Use static analysis or export the graph and aggregate it according to your project's conventions.

### 10.3. Verifying Dependencies with Architecture Tests

You can write architectural rules to prevent the domain layer from importing infrastructure or to ensure modules only depend on permitted packages.

Conceptual example:

~~~text
Rule:
  domain/*
  MUST NOT depend on:
    infrastructure/*
    web-framework/*
    vendor-sdk/*
~~~

Architecture tests can verify these rules in CI. When a new violating edge appears, the pipeline fails early before coupling spreads.

### 10.4. Re-measure Against the Same Snapshot

When comparing metrics before and after refactoring:

- Use the same base commit or same branch snapshot.
- Use the same tool version.
- Keep the same filters for source/test/generated code.
- Keep the same grouping for classes/modules/packages.
- Explicitly document which dependencies are excluded from scope.
- Save results to compare over time.

If you change the measurement method, record the methodology version. Do not compare two numbers with different definitions as if they were equivalent.

## 11. Measurement and Evaluation Process

You can run a controlled measurement cycle:

1. **Choose the question:** do you want to evaluate a class, module, package, or service?
2. **Define the unit:** explicitly list which files, classes, or packages are in scope.
3. **Specify edge types:** select compile-time, runtime, API, data, or deployment dependencies.
4. **Filter scope:** decide whether to include generated code, test-only, and third-party dependencies.
5. **Build the graph:** collect direct dependencies and source paths.
6. **Compute Ca/Ce:** count distinct components in incoming and outgoing directions.
7. **Compute derived metrics:** use Instability or Abstractness/Distance where appropriate.
8. **Find cycles and reverse dependencies:** inspect SCCs and layer boundaries.
9. **Combine volatility and ownership:** check who owns contracts, who makes changes, and which consumers are impacted.
10. **Choose action:** keep as-is, improve contracts, split responsibilities, move adapters, or break cycles.
11. **Test:** contract, architecture, integration, and regression tests.
12. **Re-measure:** compare using the same conventions and monitor real-world impact.

## 12. Common Mistakes When Interpreting Metrics

### 12.1. Treating High Ce as Always Bad

A composition root or application orchestrator may intentionally have high Ce. Evaluate the responsibilities and cohesion of its dependencies.

### 12.2. Treating High Ca as Forbidding Change

Packages with high Ca can still change. It simply means the potential consumer impact radius is larger and compatibility needs to be managed better.

### 12.3. Counting Transitive Dependencies in Direct Ce

If A depends on B and B depends on C, do not automatically count C as a direct dependency of A. Report transitive reachability separately if needed.

### 12.4. Counting Call Frequency Instead of Dependency Count

A collaborator called multiple times does not increase the distinct dependency count. If call frequency is needed, use separate runtime telemetry.

### 12.5. Comparing Metrics Across Different Levels

Class-level Ce and package-level Ce do not share the same unit. Do not rank them on the same scale without normalizing the methodology.

### 12.6. Optimizing Numbers Instead of Reducing Actual Coupling

Grouping dependencies into a service locator, creating intermediary packages, or splitting files can make metrics look nicer without changing real dependencies. Evaluate knowledge, contracts, and actual change impact.

### 12.7. Ignoring Runtime or Data Dependencies

Static import graphs may miss calls via reflection, plugins, message brokers, or direct database queries. Supplement with runtime/deployment maps when the question requires it.

## 13. Ca/Ce Evaluation Checklist

- [ ] Has the analysis level (class, module, package, or component) been defined?
- [ ] Is the consumer-to-dependency edge direction convention clear?
- [ ] Do Ca and Ce count distinct direct dependencies rather than mixing repeated references?
- [ ] Are transitive dependencies reported separately instead of added to direct counts?
- [ ] Are compile-time, runtime, data, and deployment edges categorized?
- [ ] Are test-only and generated code handled consistently?
- [ ] Have high-Ca components been reviewed for consumer scope and compatibility?
- [ ] Have high-Ce components been reviewed for responsibilities and cohesion?
- [ ] Are abstraction dependencies distinguished from implementation dependencies?
- [ ] Have reverse-layer dependencies and cycles been checked?
- [ ] Is Instability calculated only when Ca + Ce is non-zero and interpreted in context?
- [ ] Are metrics combined with volatility, ownership, and test evidence?
- [ ] Are there architecture/contract tests protecting critical boundaries?
- [ ] Do before/after comparisons use the same methodology and snapshot?

**Conclusion:** Ca tells you how many components depend on a component; Ce tells you how many other components it directly depends on. Measure at the class, module, package, or component level suited to your question, standardize edge-counting rules, and separate direct from transitive dependencies. Use Instability, Abstractness, and cycle analysis as complementary perspectives, then combine them with volatility, ownership, contracts, and testing. Metrics are useful when they help locate the right boundaries to inspect and reduce real change impact, not when they are optimized merely to achieve nice-looking numbers.
