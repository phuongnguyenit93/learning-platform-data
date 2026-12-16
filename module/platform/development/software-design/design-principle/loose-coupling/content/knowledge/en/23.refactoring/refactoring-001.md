# Selecting Coupling Points That Cause Clear Change Costs

A system with many dependencies is not necessarily poorly designed. Components must collaborate to complete use cases; the problem arises when a local change forces multiple unrelated components to be modified, tested, deployed, or coordinated at the same time. When that happens, coupling is creating observable cost.

Refactoring to reduce coupling should start where the cost of change has already surfaced. For example: a pricing rule change requires editing multiple modules; an internal API forces multiple consumers to change together when a data structure changes; a small service cannot be tested without booting the entire system; or a simple change has to wait for several teams to deploy in sequence. These signals help identify the seam that needs improvement.

You should not pick a refactoring point solely because a dependency diagram looks complex or a class has many imports. Combine change history, blast radius, deployment time, incidents, and testing experience. The points worth prioritizing are where coupling is increasing the cost or risk of changes that actually occur.

After this lesson, you will be able to:

- Identify coupling that causes change amplification and coordination cost.
- Use change history, dependency graphs, incidents, and test execution time as evidence.
- Distinguish necessary connections from coupling that spreads implementation details.
- Prioritize refactoring seams by change frequency, blast radius, and risk level.
- Set measurable goals before refactoring and verify outcomes after the change.
- Choose the right way to separate contracts, adapters, ownership, or module boundaries based on the root cause.

## 1. Start from observable change costs

Coupling is a dependency relationship between components. A dependency can be reasonable if two components need to collaborate stably through a clear contract. It becomes a problem when a change on one side frequently forces the other side to know too many details or change along with it.

For example, a requirement to add a new payment method can lead to:

- Modifying `CheckoutService` because it instantiates the provider's class directly.
- Modifying `OrderController` because the controller knows the implementation name.
- Modifying `OrderRepository` because it stores a vendor-specific type.
- Modifying tests across multiple packages because tests instantiate the concrete implementation.
- Deploying multiple modules simultaneously because an internal API changed incompatibly.

Cost is not just lines of code. It also includes time spent finding where to edit, the number of components to coordinate, testing difficulty, release wait time, regression risk, and rollback effort.

A coupling point worth examining usually shows one or more signals:

- A small business change causes multiple packages/modules to change together.
- Many components depend on a volatile class or internal schema.
- Modules are frequently edited together despite having different responsibilities.
- Tests require starting multiple components to verify a local rule.
- Changes require simultaneous deployment or cross-team coordination.
- One slow/failing dependency affects unrelated features.
- An implementation cannot be swapped without modifying multiple consumers.

## 2. Distinguish normal dependencies from costly coupling

Having many dependencies does not automatically mean refactoring is required. A use case orchestrating a repository, a payment port, and an event publisher can have several collaborators while remaining easy to change if the contracts are stable and independent.

| Relationship | Characteristics | Assessment |
|---|---|---|
| Collaboration via a stable abstraction | Consumer depends on the required capability; implementation is replaceable | Usually an intentional connection |
| Dependency on internal details | Consumer reads the provider's storage structure or algorithm | Prone to change amplification |
| Multiple modules sharing mutable state | A state change by one side can affect another | Needs review of ownership and consistency |
| Dependency via a clearly versioned API | Consumer and provider can evolve along the contract | Acceptable if migration is managed |
| Synchronous dependency across multiple services | Latency/errors propagate through the call chain | Needs evaluation of failure boundaries |
| Two modules changing together for the same business rule | May be the same capability split incorrectly | Needs review of responsibility boundaries |

A dependency can be necessary yet still expensive. For example, checkout having to query inventory before confirming an order is a real business requirement. The goal is not to remove that call, but to make the contract clear, enforce bounded timeouts, and avoid making checkout depend on inventory's database schema.

## 3. Use change history to find change amplification

Git history, pull requests, and issues show which components frequently change together. If a business change repeatedly touches multiple modules, there may be coupling across boundaries.

Look for:

- Commits or PRs that modify the same group of files across multiple releases.
- Small changes that repeatedly require updating multiple consumers.
- Files that often appear together in commits despite belonging to different packages.
- Changes requiring synchronized updates to schemas, DTOs, mappers, and tests across multiple modules.
- PRs whose scope expands due to unexpected dependencies.

For example, every time the shipping fee policy changes, the team has to modify `CheckoutService`, `OrderMapper`, `InvoiceService`, `ReportingJob`, and `CustomerApi`. If all five components compute or interpret the fee themselves, policy changes are amplified. This is evidence to investigate where the fee rule and data contract should be owned.

Co-change history is only a signal, not a conclusion. Two files might change together due to a legitimate cross-cutting requirement. Read the intent of the changes and determine whether they share a single reason to change or are sharing unnecessary details.

## 4. Assess blast radius with a dependency graph

A dependency graph helps visualize how many other components use a given component and how far its changes can propagate.

Indicators to inspect:

- **Fan-in:** the number of components depending on a component. High fan-in means changes to that component can impact many consumers.
- **Fan-out:** the number of dependencies a component must know about. High fan-out can make a component hard to understand, hard to test, and fragile when dependencies change.
- **Transitive reach:** components affected across multiple dependency layers.
- **Cycle:** packages/modules with circular dependencies, causing a change on one side to drag along many others.
- **Public surface:** the number of types, fields, methods, or internal schemas exposed to consumers.

```mermaid
flowchart TD
    Policy[Pricing Policy] --> Checkout[Checkout]
    Policy --> Invoice[Invoice]
    Policy --> Report[Reporting]
    Policy --> Mobile[Mobile API]
    Checkout --> Vendor[Vendor Pricing SDK]
    Invoice --> Vendor
    Report --> Vendor
```

In this diagram, multiple consumers depend on `Vendor Pricing SDK`. If the SDK changes its money type or tax calculation logic, multiple components may need modification. An application-owned abstraction such as `PricingPolicy` or `PriceQuote` can confine vendor types inside a single adapter.

High fan-in/fan-out does not automatically mean bad design. A stable value object like `Money` can reasonably be used by many modules. Combine the graph with volatility and actual change costs.

## 5. Find volatility hotspots

A dependency point only causes major cost if it changes or is impacted frequently. Therefore, examine the volatility of the dependency:

- Does the library or API have frequent releases or breaking changes?
- Do business rules change with policy, market conditions, or regulations?
- Do data structures frequently add or remove fields?
- Does the external system have unstable SLAs or behavior?
- Does a module have a different owner and a different release schedule?

A class with many consumers that is very stable may be lower priority than an API with fewer consumers that changes every sprint and forces multiple teams to redeploy. Refactoring priority should consider both spread and likelihood of change.

Distinguish implementation volatility from contract volatility. An implementation may change often while an adapter keeps the contract stable, so consumers do not need to know. Conversely, if consumers depend on a concrete class, every implementation change creates cascading edits.

## 6. Measure change cost across multiple dimensions

No single metric fully reflects coupling. You can establish a baseline using easily observable figures:

| Dimension | Question | Evidence to collect |
|---|---|---|
| Change amplification | How many modules/files does one requirement touch? | Number of packages/modules changed in representative PRs |
| Coordination cost | How many teams or releases must coordinate? | Number of owners, approval/deployment wait time |
| Test friction | How many dependencies must be booted to test a rule? | Test duration, number of services/containers required |
| Regression risk | How often do changes cause bugs in unexpected areas? | Related incidents, rollbacks, and defects |
| Discovery cost | How long does it take to find where a rule is owned? | Investigation time, number of ticket handoffs |
| Runtime coupling | How many flows are affected when a dependency fails? | Traces, error propagation, and blast radius |
| Release coupling | Must multiple components be deployed simultaneously? | Release dependencies and rollout wait time |

You do not need to collect every metric for every refactor. Pick two or three metrics directly tied to the current problem and record them before making changes.

## 7. Prioritize refactoring candidates

A practical approach is to evaluate each candidate against four factors:

1. **Change frequency:** how often does the problem occur?
2. **Blast radius:** how many components, teams, or flows are impacted?
3. **Cost/risk:** how much time does each change take, or what are the consequences?
4. **Improvability:** can coupling be reduced with a manageable, measurable change?

Example prioritization table:

| Candidate | Frequency | Blast radius | Current cost | Initial priority |
|---|---|---|---|---|
| Vendor payment SDK imported across multiple modules | Medium | High | Multiple modules modified on SDK upgrade | High |
| Pure Java helper used in a few packages | Low | Low | Virtually none | Low |
| Fee policy duplicated across checkout/invoice/report | High | High | Result discrepancies and multi-place edits | Very high |
| Database adapter with many private methods | Low | Low | No impact on consumers | Low |
| Internal API forcing simultaneous deploy of two services | Medium | High | Release waits and complex migrations | High |

The table only aids discussion. Before deciding, confirm the candidate has a concrete architectural root cause and the refactoring approach does not introduce unnecessary abstractions.

## 8. Example: a policy duplicated across multiple modules

Suppose delivery fees are calculated separately in checkout, invoice, and reporting:

```java
// Checkout
Money fee = distance.multiply(rate).add(surcharge);

// Invoice
Money fee = distance.multiply(rate).add(surcharge);

// Reporting
Money fee = distance.multiply(rate).add(surcharge);
```

When the policy changes to enforce a minimum fee, all three modules must be updated. If one module is missed, invoices and reports may mismatch checkout.

The costly coupling point is not just three duplicated snippets; it is multiple modules sharing ownership of a single policy. The policy can be placed into a capability owned by the pricing module:

```java
public interface DeliveryPricing {
    DeliveryQuote quote(DeliveryRequest request);
}
```

Consumers depend on the `DeliveryPricing` contract. The implementation can change the formula, rate table, or provider without consumers knowing. If invoice needs a snapshot of the fee at order placement time, the contract must explicitly capture the timestamp and persisted facts; it should not re-query a live policy and reinterpret historical data.

## 9. Example: multiple consumers depending on an internal structure

A service returns a persistence entity directly:

```java
public JpaOrderEntity findOrder(String id) {
    return repository.findById(id).orElseThrow();
}
```

Consumers start reading ORM fields, lazy relationships, and annotations. When changing the schema or ORM, consumers are affected even though business logic has not changed.

The refactoring point is the public boundary: return an application-owned contract such as `OrderDetails` instead of an internal entity. The adapter is responsible for mapping the entity to a DTO/domain type. Consumers only use published fields.

```mermaid
flowchart LR
    ConsumerA[Checkout] --> Contract[OrderDetails API]
    ConsumerB[Customer Portal] --> Contract
    Adapter[Persistence Adapter] --> Contract
    Adapter --> Entity[ORM Entity]
```

When the database schema changes, the adapter can update the mapping. If a change genuinely affects the semantics of `OrderDetails`, it still needs versioning or controlled migration; an abstraction does not eliminate all changes—it limits changes to the part of the contract that truly requires them.

## 10. Choose seams by change ownership

A good seam usually sits between two responsibilities with different reasons to change. Determine:

- Who owns the business rules?
- Who owns the data and schema?
- Who decides the implementation or vendor?
- Which capability does the consumer need to complete its task?
- Does the consumer need to know structural details, algorithms, or the provider's lifecycle?

If a consumer only needs a capability, placing the port on the consumer side or in the module owning the use case can help invert compile-time dependencies. If multiple consumers need a truly stable domain concept, a small shared contract can be used. If two components always change together for the same business decision, perhaps they belong inside the same boundary rather than being separated by another interface.

Do not place an abstraction based solely on import count. An interface without business meaning that merely forwards every method of an implementation can add a layer without reducing coupling.

## 11. Use co-change data to find misplaced boundaries

Co-change is the phenomenon where multiple files or modules are frequently edited in the same change. It can reflect:

- A business rule that is scattered.
- An internal schema used directly by many consumers.
- An API lacking a compatibility strategy.
- A module owning data without owning the related logic.
- An abstraction placed on the wrong side or made too broad.

Look at several recurring change groups and ask: do these files share a single reason to change? If yes, the current boundary may be splitting a single capability. If no, consumers may be dragged along due to depending on unnecessary details.

For example, `OrderStatus`, `InvoiceStatus`, and `ShippingStatus` all change when a new state "AwaitingDispatch" is added. That does not automatically mean the three statuses should be merged. Check whether the new state has the same meaning across the three bounded contexts or whether each has its own lifecycle. Co-change helps locate where to investigate; it does not decide the structure for you.

## 12. Check test cost and replaceability

A coupling seam often makes tests hard to isolate:

- Unit tests must start a Spring context because the service looks up beans itself.
- Use case tests must hit a real database because logic depends directly on entities/ORM.
- Swapping an HTTP client forces edits to tests across multiple packages.
- Timeouts cannot be simulated because the client is instantiated inside the class.
- One test mutates global state and causes other tests to fail.

This is evidence that dependencies are not expressed through replaceable contracts. Refactoring can pass dependencies via constructor, port, or factory; then use fakes/stubs with representative semantics for testing.

Measure before/after:

- Execution time of related unit tests.
- Number of dependencies that must be booted.
- Number of tests needing edits when an implementation changes.
- Ability to test errors and edge cases without calling real systems.

Do not make reducing mock count the sole goal. Tests must continue verifying important behavior, and fakes need to be checked against the real implementation's contract.

## 13. Evaluate runtime coupling and failure blast radius

Change cost also appears when a dependency fails or slows down. If one service calls several other services synchronously, one dependency can hold caller threads and exhaust the pool.

Examine:

- How many synchronous dependencies does one request call?
- Which dependencies are mandatory, and which are merely auxiliary?
- Are timeouts/deadlines propagated across layers?
- Do retries at multiple layers amplify load?
- Are there bulkheads, circuit breakers, or bounded queues?
- Can one tenant or workload starve resources from another workload?

If the main problem is failure propagation, refactoring the seam may mean separating pools, limiting concurrency, adding a port for an adapter, or moving work to events. Not every runtime issue requires splitting packages; fix the exact type of coupling creating the cost.

## 14. Distinguish symptoms from root causes

A large class or many imports can be a symptom, not an indicator of the best refactoring point. The root cause may be:

- One class doing multiple jobs with different reasons to change.
- One module exposing too many internal details.
- An abstraction placed in the provider module causing consumers to depend backward.
- A shared data type holding multiple responsibilities.
- A process needing orchestration that is scattered across multiple services.
- A dependency instantiated directly, making the implementation unreplaceable.

Before refactoring, describe the problem using a concrete change example: "When policy X changes, modules A, B, and C must be edited because they all read structure Y." This statement is more specific than "class A has too many dependencies" and helps verify whether the solution addresses the real cause.

## 15. Estimate refactoring benefits and costs

Refactoring has costs: designing abstractions, mapping, migration, testing, rollout, and supporting legacy consumers. Expected benefits should outweigh costs and risks.

You can estimate using these questions:

- How often does the current problem occur per quarter or per release?
- How many extra modules/teams must participate each time?
- How long does it take from change to completed deployment?
- Are there defects or rollbacks linked to this coupling?
- Which steps will the refactor eliminate, and what new costs will it introduce?
- Can it be executed incrementally and rolled back safely?

For example, if every payment SDK upgrade takes two days because seven modules must be edited together, a centralized adapter can reduce edit scope to one module and one contract test suite. If the SDK rarely changes and the new adapter adds many unnecessary classes, the benefit may not yet justify the cost.

Absolute forecasting accuracy is unnecessary. Record the baseline and hypothesis so you can compare after refactoring.

## 16. Set success criteria before editing

A refactor should have observable criteria. For example:

| Current problem | Post-refactor target |
|---|---|
| Multiple modules import vendor SDK | Only the integration adapter depends on the SDK |
| A policy is duplicated in multiple places | One module owns the policy; consumers call the contract |
| Use case tests require database and Spring context | Unit tests run with fakes/stubs via constructor |
| Internal schema changes force edits to many consumers | Consumers only use published DTOs/ports |
| One slow dependency exhausts shared thread pool | Workload has dedicated concurrency limit/bulkhead |
| Every change requires simultaneous multi-service deployment | Contract has versioning and compatible rollout |

Choose criteria aligned with the candidate. Do not set goals like "reduce interface count" or "reduce lines of code" if the problem is coordination cost or failure blast radius.

## 17. Refactor one seam at a time, keeping behavior verifiable

Once a coupling point is chosen, changes should proceed in small steps:

1. Record current behavior using characterization tests or contract tests.
2. Identify consumers and the capabilities they actually need.
3. Create a narrow abstraction managed by the party owning the need or appropriate domain.
4. Write an adapter translating from the abstraction to the current implementation.
5. Migrate each consumer to the new contract.
6. Verify old and new consumers can coexist if a multi-phase rollout is needed.
7. Remove the old direct access path once no callers remain.
8. Run architecture tests to prevent the dependency from returning.
9. Re-measure success criteria and document trade-offs.

You do not need to change the entire system at once. One improved and measured seam is usually more valuable than a massive restructuring with unproven benefits.

## 18. When should you merge instead of split?

Not every coupling should be removed with a new interface or service. If two packages always change together because of the same rule, splitting them can increase coordination steps.

Consider merging when:

- Two parts share the same owner and the same reason to change.
- They require shared transactions or invariants that are hard to maintain across a boundary.
- The contract between them has no independent meaning to other consumers.
- Calling through an interface only forwards methods without hiding volatility.
- The coordination cost of splitting modules exceeds the benefit of independence.

Intentional merging does not mean reverting to a giant monolith. Keep encapsulation inside the module and expose only the necessary API. The goal is placing boundaries by responsibility and reasons to change, not maximizing the number of modules.

## 19. Case study: choosing a seam for shipping integration

An ordering application integrates two shipping carriers. Every time a new carrier is added, the team must modify `CheckoutService`, `ShippingController`, `OrderMapper`, `InvoiceService`, and multiple tests. Modules are directly using the carrier SDK's request/response types.

### Evidence

- The last three carrier additions or upgrades all modified the same five packages.
- Checkout tests must construct an SDK client and configure dummy credentials.
- One provider renamed an address field, forcing both invoice and reporting to be edited.
- Provider timeouts occurred, yet callers could not distinguish timeouts from business rejections.

### Selecting the coupling point

The problem lies at the integration boundary: vendor types and error semantics have leaked into consumers. You do not need to start by splitting every package. Define `ShippingGateway` and application-owned types such as `ShipmentRequest`, `ShipmentQuote`, and `ShippingFailure`.

```mermaid
flowchart TD
    Checkout[Checkout] --> Port[ShippingGateway]
    Invoice[Invoice] --> Port
    AdapterA[Carrier A adapter] --> Port
    AdapterB[Carrier B adapter] --> Port
    AdapterA --> SDK_A[Carrier A SDK]
    AdapterB --> SDK_B[Carrier B SDK]
```

### Outcomes to measure

- Only the adapter changes when upgrading an SDK or adding a provider.
- Consumer tests use a fake `ShippingGateway` instead of an SDK client.
- Timeout errors and business errors are clearly mapped.
- The number of packages modified per provider change decreases.
- No vendor classes appear in the application's public API.

If invoice needs to retain the shipping quote as of confirmation time, the contract must carry an appropriate snapshot/quote reference. Invoice should not re-query live pricing and alter historical data.

## 20. Anti-patterns when selecting refactoring points

| Wrong selection | Why it is ineffective | Better approach |
|---|---|---|
| Refactor the class with the most imports | Import count does not reflect change cost | Check change history and affected consumers |
| Split every large package into small modules | Increases communication and coordination cost | Split by ownership and reasons to change |
| Create an interface for every class | May only add indirection | Create a port when there is a boundary/capability to protect |
| Pick a refactor because the diagram looks messy | Does not prove an actual problem | Use concrete PRs, incidents, or release friction |
| Put all shared code into `common` | Creates a central dependency and wide public surface | Place small shared contracts with clear owners |
| Change multiple seams at once | Hard to attribute causes and roll back | Split changes into small steps and measure each |
| Measure only file count after refactoring | Does not reflect coordination, runtime, or test cost | Compare metrics tied to the initial problem |

## 21. Process for selecting a coupling point to refactor

When there are multiple candidates, follow this process:

1. **Gather real change examples.** Pick a few PRs, incidents, or releases with unusually high cost.
2. **Trace dependency paths.** Identify source, target, consumers, and direct/transitive propagation paths.
3. **Identify reasons to change.** Which components change together due to a shared rule or detail?
4. **Find volatility.** Which dependencies change frequently or exhibit unstable behavior?
5. **Measure current cost.** Record module/team count, test/deploy duration, and related regressions.
6. **Determine owner and boundary.** Who owns the capability, data, and contract?
7. **Propose the smallest seam.** Which port, adapter, DTO, event, registry, or module boundary addresses the exact cause?
8. **Evaluate trade-offs.** Check new mapping, latency, consistency, versioning, and operational costs.
9. **Set success criteria.** Choose observable before/after metrics.
10. **Refactor incrementally.** Keep tests, migrate consumers, remove old paths, and guard boundaries with architecture tests.

## 22. Follow up after refactoring

After the change, verify whether the costs that drove the refactoring decision actually decreased:

- How many modules does a similar change still touch?
- Are multiple teams or synchronized releases still required?
- Can tests run independently of real dependencies?
- Does swapping an implementation still require editing consumers?
- Does the public API expose fewer internal details?
- Are runtime failures better contained?
- Does the new mapping or abstraction introduce significant overhead?

If a metric does not improve, revisit the hypothesis. The seam may be misplaced, the abstraction may not be narrow enough, or the real cause may lie in ownership/coordination rather than code dependencies.

Do not track only a single metric after refactoring. An adapter may reduce the number of modules needing edits while increasing latency or complicating transactions. Evaluate both the expected benefits and trade-offs.

## Key takeaways

Choose refactoring points from observable change costs: multiple modules edited together, consumers depending on volatile details, hard-to-isolate tests, simultaneous deployments required, or errors propagating across dependencies. Combine co-change history, fan-in/fan-out, volatility, ownership, incidents, and release friction to find the root cause; do not decide based solely on import count or class size. Prioritize seams with significant frequency and blast radius alongside a manageable improvement path. Establish baselines and success criteria before editing; then refactor incrementally using an appropriate port, adapter, contract, or boundary. Re-measure the number of modules changed, testing/deployment time, and runtime risk. A refactor is valuable when it reduces the cost of real-world changes while keeping collaboration contracts clear.
