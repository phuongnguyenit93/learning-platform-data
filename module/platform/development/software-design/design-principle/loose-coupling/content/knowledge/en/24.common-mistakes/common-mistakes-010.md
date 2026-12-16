# Evaluating Design Quality Solely by Import, Interface, or Module Counts

## Learning Objectives

After this lesson, you will be able to:

- Explain why counting imports, interfaces, or modules is insufficient to conclude a design is loosely coupled.
- Distinguish structural coupling from semantic, data, temporal, deployment, and operational coupling.
- Interpret metrics such as fan-in, fan-out, CBO, afferent/efferent coupling, instability, and cohesion within their true limits.
- Recognize cases where counts are low yet coupling remains high, or counts are high yet boundaries remain sound.
- Combine metrics with ownership, dependency graphs, change scenarios, and contract tests.
- Evaluate an abstraction by how well it protects volatile decisions rather than how many interfaces exist.
- Establish a review and architecture quality tracking process without turning metrics into ceremonial targets.

## 1. Why Counting Imports, Interfaces, or Modules Easily Misleads

A system with few imports is not necessarily loosely coupled. A class might import only a single service, yet that service returns an entire internal object graph and requires consumers to understand multiple states, call orderings, and hidden rules.

Conversely, a module might import many stable data types, each representing a small, clear contract. A higher import count does not automatically make the module harder to change.

Interface count is not a direct measure of abstraction either. An interface might merely rename an implementation's methods without hiding any design decision. A concrete class can already be stable and cohesive enough to be used directly within internal boundaries.

Similarly, splitting an application into many modules does not automatically yield a clean architecture. If those modules always change together, import one another mutually, or share mutable state, module count rises while coordination cost stays high.

Coupling quality must be evaluated through practical questions:

- Which components depend on which design decisions?
- Which contracts are stable, and who owns them?
- When a single decision changes, how many components must be modified and retested?
- Can components swap implementations independently?
- Does a change cross module, team, or deployment boundaries?
- Does each module have a cohesive responsibility and unified reason to change?

Metrics are useful for spotting areas worth investigating. They do not replace understanding semantics and how changes propagate.

## 2. Distinguishing Types of Coupling

Before measuring, identify which kind of relationship you are measuring. A single number may reflect one aspect of coupling while missing others entirely.

| Coupling Type | Relationship | Example |
| --- | --- | --- |
| Structural coupling | Type references, imports, inheritance, or method calls | `Checkout` imports `InventoryService`. |
| Contract coupling | Shared dependence on schemas, method signatures, and semantics | Consumer understands `PaymentResult` has an `Unknown` status. |
| Data coupling | Shared dependence on data structures or data ownership | Two services write to the same table. |
| Temporal coupling | Dependence on timing or execution order | Handler must run after `OrderSubmitted`. |
| Runtime coupling | Dependence on runtime wiring, discovery, or lookups | Global event bus locates subscribers via reflection. |
| Deployment coupling | Must build, release, or restart together | An API change forces simultaneous deployment of multiple services. |
| Operational coupling | Shared resources or mutual operational impact | Two modules share an executor or connection pool. |
| Semantic coupling | Shared reliance on unpublished assumptions or rules | Two consumers independently re-implement the same pricing formula. |

Import counts mostly reflect part of structural coupling. They do not directly measure semantic coupling, temporal coupling, shared-state coupling, or deployment coordination cost.

A solid review states measurement scope explicitly. For example: "Package CBO increased" is a structural signal; "changing the pricing rule forced edits in six consumers" is concrete evidence of change coupling.

## 3. Import Count Does Not Equal Meaningful Dependency Count

One import can represent very different relationships:

- A stable value object like `Money`.
- A consumer-owned interface.
- A persistence entity carrying rich relationships.
- A framework class with a complex lifecycle.
- A concrete class from an external third-party library.

Counting every import equally ignores differences in stability and constraint strength.

For example, two classes may have identical import counts:

~~~java
class CheckoutSummary {
    private final MoneyFormatter formatter;
    private final CurrencyPolicy currencyPolicy;
}
~~~

~~~java
class CheckoutService {
    private final GlobalOrderService orderService;
    private final ApplicationContext context;
}
~~~

The first class depends on two small, stable, explicitly injected contracts. The second has only two imports, yet `GlobalOrderService` may expose sprawling responsibilities while `ApplicationContext` enables hidden runtime dependency lookups.

Equal counts do not imply equal coupling.

### 3.1. Import Types Do Not Reflect Contract Breadth

A single interface can declare dozens of methods, states, and data types. One import can force a consumer to understand a massive surface area.

Conversely, numerous imports might be tiny immutable types carrying no behavior and changing rarely.

During review, inspect:

- Number of methods and responsibilities in the API.
- Data types crossing the boundary.
- States and errors the consumer must understand.
- Internal decisions exposed publicly.
- Change frequency and affected consumer scope.

### 3.2. Static Imports Miss Hidden Dependencies

Import counting also misses dependencies established through:

- Reflection and class names in configuration.
- Service Locator or `ApplicationContext` lookups.
- Static singletons and global registries.
- Topic strings in an event bus.
- Annotation scanning and plugin discovery.
- SQL, stored procedures, or shared database schemas.
- Shared files, environment variables, and cache keys.

A class with very few imports can still depend on many components at runtime. Combine static analysis with configuration inspection, DI graphs, and distributed tracing.

## 4. Interface Count Does Not Measure Abstraction Quality

Interfaces are tools for expressing contracts. They add value when clarifying capabilities, limiting consumer knowledge, or inverting dependency direction. Creating interfaces purely to boost abstraction count makes systems harder to understand.

### 4.1. Interfaces That Merely Rename Implementations

Example:

~~~java
interface OrderService {
    void confirm(String id);
}

class OrderServiceImpl implements OrderService {
    public void confirm(String id) {
        // process order
    }
}
~~~

If there is only one implementation, no boundary to protect, and the interface does not represent a stable capability, it likely only adds indirection.

It does not automatically reduce coupling. Consumers still depend on the same semantics, models, and lifecycle.

### 4.2. Interfaces Have Value When Protecting Volatile Decisions

Example:

~~~java
interface PaymentGateway {
    PaymentResult charge(ChargeCommand command);
}
~~~

The application core needs payment capability. Adapters can use Provider A's SDK, Provider B's REST API, or a fake in tests. Consumers depend on internal contracts rather than provider request/response types.

This interface is valuable because it guards a boundary with an independent reason to change.

### 4.3. Overly Broad Interfaces Still Create Coupling

An interface like `ExternalPlatformManager` might combine payments, email sending, account management, report generation, and data synchronization. A consumer needing one capability still depends on a huge contract.

Interface Segregation encourages contracts shaped around consumer needs. Still, splitting one interface into smaller ones makes sense only when each resulting interface represents a cohesive capability with real consumers.

### 4.4. Not Every Class Needs an Interface

Value objects, internal domain policies, and immutable classes can be used directly when stable and co-owned with their consumers.

Introduce abstractions where a boundary needs protection, multiple meaningful implementations exist, a dependency is volatile, or consumers need contract ownership. Avoid placing an interface in front of every class mechanically.

## 5. Module Count Does Not Measure Independence

Modules organize code, dependencies, builds, or deployments. Good modules help control APIs and ownership, yet a high module count does not prove modularity.

A design split into many modules may still:

- Mutually import each other's implementations.
- Share entities or database schemas.
- Change together whenever a business rule changes.
- Require simultaneous deployments.
- Communicate via a global event bus whose subscribers cannot be enumerated.
- Rely on a `Common` module containing most logic and types.

This is superficial modularity: separated folder structures or build units whose change boundaries are not independent.

Conversely, a larger module can maintain clean internal package boundaries, consistent ownership, and cohesive capabilities. Without a need for independent builds or deployments, splitting further may increase coordination cost without reducing coupling.

### 5.1. Module Count vs. Module Independence

To evaluate independence, ask:

- Does the module expose a small, clear public API?
- Can the module be tested in isolation?
- Do internal implementation changes keep the contract intact?
- Can it build without circular or reverse dependencies?
- Is an owner accountable for its schema and invariants?
- Can it release independently without synchronized coordination?

An independent module need not have zero dependencies. It has well-defined, directional dependencies and sufficiently stable contracts.

## 6. Fan-In and Fan-Out

Fan-in and fan-out help show how widely a component is used and how many collaborators it depends on.

- **Fan-in:** number of components depending on the component under review.
- **Fan-out:** number of components the component under review depends on.

High fan-in can indicate a widely reused abstraction. If it is stable, cohesive, and well-contracted, it may be valuable reuse. If it changes frequently, every change can ripple to many consumers.

High fan-out can indicate a component knows too many collaborators. However, an application service orchestrating a multi-step use case may reasonably have higher fan-out. Check whether it merely orchestrates or absorbs logic and assumptions from every collaborator.

Example:

~~~text
CheckoutApplication
  -> OrderRepository
  -> PricingPolicy
  -> InventoryReservation
  -> PaymentGateway
  -> ShippingQuote
  -> CustomerNotification
~~~

A fan-out of six is not automatically a flaw. If `CheckoutApplication` simply orchestrates one use case, each collaborator has a clean contract, and tests verify the sequence, the design may be appropriate.

If `CheckoutApplication` must know inventory table schemas, payment SDK exceptions, carrier address formats, and email rules, it carries far too much knowledge. The problem is implementation knowledge leakage, not dependency count alone.

## 7. CBO and Class-Level Coupling Metrics

Coupling Between Objects (CBO) typically estimates how many distinct classes a class is coupled to, according to a specific tool or metric definition.

High CBO can warn that a class:

- Uses too many collaborators.
- Knows too many external data types.
- Is difficult to isolate in tests.
- Has multiple reasons to change.

However, CBO calculation differs across tools—some count type references, fields, method parameters, calls, inheritance, or annotations differently.

A class with high CBO due to using several stable value objects can be far easier to maintain than a low-CBO class coupled to one sprawling global service.

Treat CBO as a prompt to read the code and examine responsibilities, not an absolute quality gate.

## 8. Afferent and Efferent Coupling

At the package or module level, two common metrics are used:

- **Afferent coupling (Ca):** number of external packages/modules depending on the package/module under review.
- **Efferent coupling (Ce):** number of external packages/modules that the package/module under review depends on.

High Ca indicates many consumers; breaking changes to its public contract can ripple widely.

High Ce indicates dependence on many external modules, potentially making independent builds, testing, or implementation swaps harder.

Example:

| Module | Ca | Ce | Initial Reading |
| --- | ---: | ---: | --- |
| `DomainContracts` | 18 | 2 | Many consumers, few outgoing dependencies; guard contract stability closely. |
| `ReportingAdapter` | 2 | 14 | Depends on many modules; check whether too many integrations are bundled. |
| `SharedKernel` | 24 | 11 | Widely used and moderately dependent; check if scope has grown too broad. |

These numbers are illustrative. A `SharedKernel` with high Ca and high Ce can turn into a change-propagation hub. Still, numbers alone do not distinguish stable types from volatile implementations.

### 8.1. Do Not Confuse Ca with Quality

High Ca can reflect a stable abstraction reused well across modules—or an ownership-unclear dumping module every package has to import.

Check whether consumers depend on a minimal API slice or pull in the entire module.

### 8.2. Do Not Confuse Ce with Responsibility Bloat

High Ce can signal an application layer coordinating multiple capabilities—or a module performing unrelated jobs.

Check cohesion, change history, and use cases rather than blindly reducing dependency counts.

## 9. Instability and Abstractness

Some package-level analyses use Instability and Abstractness.

Instability:

$$
I = \frac{C_e}{C_a + C_e}
$$

Where $C_e$ is efferent coupling and $C_a$ is afferent coupling. When $C_a + C_e = 0$, the metric is undefined and tools apply their own convention.

- $I$ near 0: many packages depend on this package while it depends on few outside packages.
- $I$ near 1: the package depends on many outside packages while few depend on it.

Abstractness:

$$
A = \frac{N_a}{N_c}
$$

Where $N_a$ is the count of abstract types/interfaces and $N_c$ is the total type count in the package as defined by the tool. Empty packages require tool-specific handling.

High Abstractness means a higher ratio of abstract types. It does not prove those abstractions are useful.

### 9.1. Distance from the Main Sequence

A common derived package metric is:

$$
D = |A + I - 1|
$$

It measures a package's distance from the balance line between abstractness and instability in this model. Values near 0 sit close to that line; larger values can suggest either a concrete package depended on heavily or an abstract package rarely used.

This is a heuristic, not a law of quality. A small business package can reasonably be concrete and stable. A contract package can reasonably be heavily abstract by design. Always read context before refactoring.

## 10. Cohesion: The Counterpart to Coupling

Reducing coupling without considering cohesion can fragment one unified responsibility across many classes or modules.

Cohesion describes how closely elements inside a component work together toward a single purpose or related group of changes.

A well-cohesive module typically:

- Has a responsibility describable by one clear purpose.
- Owns consistent data and invariants.
- Groups methods serving one capability.
- Changes for one cohesive set of reasons.
- Avoids coordinating across many modules just to preserve a simple invariant.

### 10.1. LCOM and Its Limits

Lack of Cohesion of Methods (LCOM) is a family of metrics measuring how much a class's methods share fields or relate to one another. Variants compute this differently.

High LCOM can suggest a class holds unrelated groups of responsibilities. However:

- Stateless classes may share few fields while remaining cohesive around a capability.
- A class whose methods all touch one field might still mix distinct responsibilities.
- Results vary by metric variant and how tools treat inheritance, methods, and fields.

Pair LCOM with qualitative questions: "How many independent reasons does this class have to change?" and "Do these methods serve the same use case or invariant?"

### 10.2. Over-Splitting Can Reduce Cohesion

If a business process with a single invariant is split into multiple services purely to lower fan-out, components end up calling each other across many hops. Class count grows, runtime coupling and orchestration increase, and responsibility fractures.

The goal is one cohesive set of changes per boundary—not optimizing class counts by breaking ownership.

## 11. Measuring Change Coupling and Change Propagation

A more practical evaluation observes how many components must change together when a requirement changes.

For example, changing currency rounding rules:

- If only `MoneyPolicy` and affected adapters change, boundaries are likely protecting consumers well.
- If `Checkout`, `Order`, `Invoice`, `Report`, `Notification`, and `API Controller` all have to edit the formula, the rule is duplicated or leaking.
- If every module changes because of one shared field, the shared contract may be too broad or semantically unstable.

### 11.1. Change Coupling from Version Control History

You can analyze which files frequently change together in the same commits or pull requests. Frequent co-change can indicate:

- A responsibility scattered across files.
- Implicit dependencies between modules.
- An unstable contract rippling to consumers.
- A workflow lacking clear ownership.

Still, co-change alone does not prove direct dependency. Files may change together during a broad feature rollout or large refactoring. Cross-check against the dependency graph and diff contents.

### 11.2. Change Propagation

Pick a representative change and trace:

1. Which component owns the original decision?
2. Which consumers must learn about the change?
3. Did any consumer change only because it relied on an implementation detail?
4. Do any contracts require versioning or migration?
5. How many tests and deployments are affected?

This measures actual maintenance cost far more accurately than a single import count.

## 12. Two Designs with Similar Metrics but Very Different Risk

Suppose two modules both have fan-out of four and two interfaces.

### Design A: Clear Boundaries

- `Checkout` depends on `OrderRepository`, `PricingPolicy`, `InventoryReservation`, and `PaymentGateway`.
- Each dependency has a small consumer-driven contract.
- Adapters hide databases, inventory APIs, and payment SDKs.
- `Checkout` solely orchestrates the use case.
- Tests use fakes for ports; adapters carry separate contract tests.

### Design B: Ceremonial Abstractions

- `Checkout` also depends on four interfaces.
- Those interfaces merely rename concrete implementation classes.
- Provider DTOs pass straight through.
- Consumers manually drive multi-method sequences.
- SDK exceptions are caught across multiple use cases.
- Every module shares and mutates the same `OrderEntity`.

Raw counts look identical, yet Design B carries far higher semantic and data coupling. Swapping the SDK or schema will ripple into consumers.

### 12.1. Quality Comparison Table

| Criterion | Design A | Design B |
| --- | --- | --- |
| Dependency count | 4 | 4 |
| Interface count | 2 | 2 |
| Ownership | Clear by capability | Shared and overlapping |
| Boundary types | Stable internal models | SDK/entity types |
| Error handling | Normalized at adapters | Consumers handle provider exceptions |
| Implementation swap | Mostly adapter edits | Multiple consumer edits |
| Testability | Consumers tested independently | Tests require internal details |
| Change propagation | Contained | Widespread |

Counts do not reveal relationship quality. Evaluate semantics, ownership, and changeability.

## 13. How Metrics Can Be Gamed Wrongly

When a metric becomes a rigid target, teams tend to optimize the number instead of improving the design.

### 13.1. Reducing Imports with a Service Locator

Replacing constructor injection with:

~~~java
var payment = GlobalContext.get(PaymentService.class);
~~~

Import or constructor parameter counts drop, yet dependencies are now hidden in runtime lookups and harder to test.

### 13.2. Inflating Interface Count with Empty Wrappers

Creating an interface per class where the implementation merely forwards every method raises interface counts without creating new boundaries, clear consumer contracts, or real swappability.

### 13.3. Increasing Module Count by Splitting Folders

Moving classes into new modules while retaining mutual imports or shared databases boosts module count without making the dependency graph independent.

### 13.4. Lowering CBO by Stuffing Everything into One Facade

A single facade makes consumers import just one type, while the facade becomes a central hub of mixed responsibilities, shared state, and unrelated reasons to change.

### 13.5. Lowering Fan-Out with a Global Event Bus

Replacing multiple method calls with one `publish` call lowers static fan-out of the publisher, yet obscures the subscriber graph and side effects without catalogs and tracing.

A lower metric after refactoring does not prove coupling truly decreased. Inspect which dependencies disappeared versus which merely shifted to runtime.

## 14. Combining Metrics with Dependency Graphs

Dependency graphs reveal dependency directions and tightly linked clusters. Metrics help prioritize areas with heavy edges or high consumer counts.

When analyzing a graph, ask:

- Are nodes classes, packages, modules, or services?
- Do edges represent imports, type references, runtime calls, events, data, or deployments?
- Are there direct or indirect cycles?
- Which modules have high fan-in or fan-out?
- Is there a hub module everything depends on?
- Is there a small module acting as a change-propagation choke point?
- Do dependencies point from consumers toward stable abstractions?

### 14.1. High Fan-In Requires Stable Contracts

Modules with many consumers need small APIs, clear semantics, and compatibility policies. Internal changes should not force all consumers to update.

### 14.2. High Fan-Out Requires Checking Responsibilities

A module depending on many others may be a legitimate application orchestrator. If it embeds rules belonging to providers, split ownership and push logic back where it belongs.

### 14.3. Cycles Require Dedicated Analysis

Even a sparse graph can harbor cycles. A cycle A → B → C → A can lock build order, startup order, or change order. Strongly connected components (SCC) and topological sorting catch these.

Never use total edge counts as a substitute for cycle detection.

## 15. Evaluating Through Change Scenarios

This is the most practical way to verify whether abstractions protect consumers.

Pick a likely-to-change decision and simulate or execute the change:

| Scenario | What to Observe |
| --- | --- |
| Swap payment SDK | Must consumers import new types or exceptions? |
| Swap database adapter | Must domain/application learn new SQL or ORM concepts? |
| Change pricing formula | How many modules must edit the same rule? |
| Add an event subscriber | Are fan-out, side effects, and schemas visible? |
| Change entity schema | Are consumer APIs impacted even when semantics stay unchanged? |
| Add a new implementation | Can the composition root wire the adapter without editing consumers? |
| Split a deployable module | Do runtime dependencies or shared state force simultaneous releases? |

Record:

- How many modules and files actually required edits.
- How many consumers had to alter contracts.
- Which tests broke and why.
- Whether data or schema migrations were required.
- Whether synchronized deployments were needed.
- Whether new assumptions or hidden dependencies surfaced.

Not all broad changes are bugs. If contract semantics change, consumers should update. What we want to minimize is ripple effects from implementation detail changes while the contract stays stable.

## 16. Using Contract Tests and Architecture Tests Alongside Metrics

### 16.1. Contract Tests

Contract tests verify guarantees consumers depend on:

- Valid inputs and boundaries.
- Outputs and semantics.
- Error categories and retry behavior.
- Timing, ordering, or idempotency where required.
- Public data types and compatibility.

When an adapter swaps implementations and the contract suite continues passing, that is concrete evidence the boundary protects consumers.

### 16.2. Architecture Tests

Architecture tests can enforce:

- Domain does not import persistence or web frameworks.
- Modules do not depend on internal implementation packages of other modules.
- Dependency directions introduce no cycles.
- UI does not expose ORM entities.
- Adapters implement ports while the application core depends only on ports.
- Shared contracts contain no service implementations.

These rules turn boundaries into automated CI checks.

### 16.3. Substitution Tests

Tests can run consumers against fake adapters or multiple implementations. When a new provider arrives, running the same contract suite against the new implementation uncovers semantic mismatches early.

Tests cannot measure all coupling, yet they reveal quickly whether consumers are bound to implementation details.

## 17. Process for Evaluating Coupling Quality

1. **Define scope:** class, package, module, service, or system.
2. **Choose relevant metrics:** imports, CBO, fan-in, fan-out, Ca, Ce, instability, or cohesion.
3. **Understand tool definitions:** note how type references, calls, inheritance, and package boundaries are counted.
4. **Draw the dependency graph:** include runtime, event, and data edges within scope.
5. **Map ownership:** who owns each capability, schema, invariant, and contract?
6. **Inspect semantics:** how many states, fields, call orders, and rules must consumers know?
7. **Assess cohesion:** does each class or module have a unified reason to change?
8. **Check change history:** which components routinely change together?
9. **Run a change scenario:** swap an implementation while holding the contract steady.
10. **Run contract and architecture tests:** verify boundaries and dependency directions.
11. **Prioritize hotspots:** focus on areas with heavy change propagation or unclear ownership.
12. **Track trends:** compare metrics and change evidence across releases.

### 17.1. Document Metric Context for Interpretability

A metric report should state:

- Metric names and definitions.
- Tools and versions used.
- Analyzed source/module scope.
- Exclusions for generated code, tests, or frameworks.
- Baseline and measurement timestamp.
- Alert thresholds, if any.
- Known limitations and assumptions.

Never compare two reports directly if tools, scopes, or calculation rules differ without normalization.

## 18. Common Mistakes

**Using import counts as a quality score.** Imports do not capture semantics or stability. Inspect dependency types and change propagation.

**Assuming more interfaces are always better.** Empty or mirrored interfaces only add indirection. Create abstractions where boundaries need protection.

**Assuming more modules mean better modularity.** Modules can still depend circularly, share state, or release together. Evaluate independence and ownership.

**Lowering fan-out with a global event bus.** Subscriber graphs and side effects get hidden. Maintain event catalogs, contracts, and tracing.

**Applying one CBO threshold to every class.** Application services, adapters, and domain entities carry different responsibilities. Tailor thresholds by role and context.

**Treating high Ca as inherently good or bad.** Many consumers can mean either a crucial stable contract or an overly broad shared module. Inspect API surface and stability.

**Splitting classes purely to lower LCOM without considering use cases.** Breaking a unified invariant scatters logic. Evaluate cohesion by responsibility and reasons to change.

**Optimizing metrics without running change scenarios.** Numbers can improve while consumers still break. Test swapping an implementation and observe impact.

**Comparing metrics calculated differently.** Numbers lose meaning across mismatched scopes or tools. Document methods and baselines explicitly.

## 19. Review Checklist

- Is it clear which kind of coupling the metric actually measures?
- Do import counts miss hidden dependencies via reflection, registries, or config?
- Are imports targeting stable contracts or provider implementation details?
- Do interfaces represent genuine capabilities and contracts?
- Must consumers know excessive methods, states, or call orderings?
- Does each module have clear ownership and a unified reason to change?
- Do fan-in and fan-out reflect real consumer/provider roles?
- Are Ca, Ce, instability, abstractness, and cohesion interpreted within proper bounds?
- Are there dependency cycles or shared-state couplings missed by aggregate metrics?
- Which components frequently change together?
- When swapping an implementation while keeping the contract, must consumers change?
- Do contract tests and architecture tests enforce boundaries?
- Do reports record tool versions, scopes, and definitions?
- Is the team reducing real cost of change rather than optimizing raw numbers?

Import, interface, and module counts help describe parts of system structure, yet they do not directly measure collaboration quality. One dependency exposing extensive internal state and rules can constrain consumers far more than many small, stable dependencies. Combine coupling metrics with cohesion, ownership, dependency graphs, change history, and implementation-swap scenarios. Coupling quality shows most clearly when internal decisions can evolve while consumers continue relying safely on stable contracts.
