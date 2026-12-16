# Drawing a Dependency Graph and Choosing a Change Scenario

This hands-on exercise helps you turn a codebase into an analyzable dependency graph, then use the graph to predict the impact of a concrete implementation change. You will distinguish source-code dependencies from runtime call flows, identify directly and transitively affected components, and select one improvement point to reduce ripple effects.

In loosely coupled component design, the goal is to keep collaboration contracts clear so implementations can change without consumers knowing internal details. Drawing the graph is a way to verify whether current contracts and boundaries actually constrain change. A graph does not make design decisions on its own; it provides evidence for choosing the right scenario and explaining trade-offs.

You will work with a hypothetical ordering application. The application currently depends directly on several concrete implementations: a JDBC repository, a payment SDK, and a default tax calculator. Several components share the repository. Your task is to build the current-state graph, choose one meaningful change, determine the impact scope, and propose how to change the boundary.

Upon completion, you will be able to:

- List nodes and dependencies from the given packages/classes.
- Draw a compile-time dependency graph separately from a runtime call graph.
- Distinguish direct edges, transitive edges, and shared resources.
- Predict files, packages, tests, and modules requiring modification under a concrete scenario.
- Select a refactoring scenario based on frequency, impact scope, and risk.
- Propose port/adapter or ownership changes without introducing ceremonial abstractions.
- State how to verify that the change constrained coupling as intended.

## 1. Exercise Context

Assume you are working on the `Order Platform` application. The application accepts order placement requests, calculates tax, collects payment, persists orders, and generates invoice reports.

The current codebase has the following simplified structure:

```text
com.acme.orders
  web
    OrderController
  application
    PlaceOrder
  domain
    Order
    OrderId
    Money
  persistence
    JdbcOrderRepository
  payment
    AcmePayClient
  tax
    StandardTaxCalculator
    TaxRules
  reporting
    InvoiceReport
  bootstrap
    ApplicationConfig
```

The components have the following responsibilities:

| Component | Responsibility | Notable Details |
|---|---|---|
| `OrderController` | Receives HTTP requests and invokes the use case | Does not own ordering rules |
| `PlaceOrder` | Orchestrates the order placement use case | Directly creates `JdbcOrderRepository`, calls `AcmePayClient` and `StandardTaxCalculator` |
| `Order` | Holds order state and invariants | Pure Java domain model |
| `JdbcOrderRepository` | Saves and reads orders | Uses JDBC and `DataSource` |
| `AcmePayClient` | Calls the payment provider | Uses SDK-specific request/response and exceptions |
| `StandardTaxCalculator` | Calculates tax | Uses `TaxRules` and `Order` |
| `InvoiceReport` | Reads orders to generate report data | Directly uses `JdbcOrderRepository` |
| `ApplicationConfig` | Instantiates and wires components | Application composition root |

The following code snippet describes key dependencies in the current state. This is illustrative code for architectural analysis; it does not need to compile into a full application.

```java
final class PlaceOrder {
    private final JdbcOrderRepository orders = new JdbcOrderRepository();
    private final AcmePayClient payments = new AcmePayClient();
    private final StandardTaxCalculator taxes = new StandardTaxCalculator();

    Receipt execute(Order order) {
        Money tax = taxes.calculate(order);
        VendorChargeResponse payment = payments.charge(
            new VendorChargeRequest(order.total().add(tax).amount())
        );
        orders.save(order.confirm(payment.transactionId(), tax));
        return new Receipt(order.id(), payment.transactionId());
    }
}
```

`InvoiceReport` also uses a concrete implementation:

```java
final class InvoiceReport {
    private final JdbcOrderRepository orders = new JdbcOrderRepository();

    InvoiceData create(OrderId id) {
        Order order = orders.findById(id).orElseThrow();
        return InvoiceData.from(order);
    }
}
```

Coupling signals to investigate:

- `PlaceOrder` creates its own repository and payment client.
- Application knows payment vendor request/response types.
- `InvoiceReport` depends directly on the JDBC repository.
- Tests for `PlaceOrder` cannot easily swap out the database and payment SDK without changing code.
- `ApplicationConfig` is not yet the single place deciding implementations because some dependencies are instantiated inside classes.

## 2. Graph Drawing Conventions

A useful graph must state clearly which relationship it represents. Do not mix source-code dependencies with runtime call flows using the same edge style without a legend.

### Compile-time dependency graph

Use the arrow `A --> B` to state that **A's source code or bytecode depends on B**. For example, `PlaceOrder --> AcmePayClient` means `PlaceOrder` references types or APIs of `AcmePayClient`.

Include relationships such as:

- Imports or type references in fields, parameters, or return types.
- Instantiation of a concrete class.
- Extending or implementing an interface.
- Calling static methods or using annotations with compile-time significance.
- Dependencies on packages/modules declared in the build.

Do not put a dependency that appears only in runtime configuration into the compile-time graph if the source code does not reference it. Note separately if there are dynamic dependencies via reflection or configuration.

### Runtime call graph

Use the arrow `A --> B` to state that **when executing the scenario, A calls or uses B**. Call flow can differ in direction from compile-time dependency. For example, in Dependency Inversion, an adapter implements a port owned by the application; the application depends on the port at compile time, but at runtime calls flow from the application to the adapter.

Include in the runtime graph:

- Method calls in the business flow.
- Database, file, queue, or network access.
- Callbacks/events if present in the scenario.
- Shared resources that may cause failure propagation.

### Recommended Notation

| Notation | Meaning |
|---|---|
| `A --> B` in compile-time graph | A depends on B's type/API |
| `A -.-> B` in runtime graph | A calls or uses B in the scenario |
| Cylinder node | Database or storage resource |
| Adapter node | Integration/infrastructure detail |
| Port/interface node | Contract needed by the consumer |
| Bold line or `change` label | Component requiring change in the scenario |

You may use Mermaid, draw.io, paper, or any tool. What matters is stating arrow directions and relationship types clearly.

## 3. Task A — List Nodes and Direct Edges

Read the context and sample code. Create a table with at least these columns:

| Node | Kind | Directly Depends On | Reason |
|---|---|---|---|
| `OrderController` | Inbound adapter | Fill in | Fill in |
| `PlaceOrder` | Application use case | Fill in | Fill in |
| `Order` | Domain model | Fill in | Fill in |
| `JdbcOrderRepository` | Persistence adapter | Fill in | Fill in |
| `AcmePayClient` | Vendor integration | Fill in | Fill in |
| `StandardTaxCalculator` | Domain/application service | Fill in | Fill in |
| `InvoiceReport` | Reporting component | Fill in | Fill in |
| `ApplicationConfig` | Composition root | Fill in | Fill in |

Distinguish among:

- Dependencies explicitly shown in the code.
- Dependencies inferred from described responsibilities without sufficient evidence in the code.
- Runtime dependencies on resources such as the database or payment endpoint.

Do not invent extra nodes just because they are common in another architecture. If a relationship is unclear, mark `needs verification` and state what evidence to look for.

## 4. Task B — Draw the Current-State Compile-Time Dependency Graph

Draw the package/class graph for the current codebase. Include at least the following edges if supported by the sample code:

- `OrderController` depends on `PlaceOrder`.
- `PlaceOrder` depends on `Order`.
- `PlaceOrder` depends on `JdbcOrderRepository`.
- `PlaceOrder` depends on `AcmePayClient`.
- `PlaceOrder` depends on `StandardTaxCalculator`.
- `StandardTaxCalculator` depends on `Order` and `TaxRules`.
- `InvoiceReport` depends on `JdbcOrderRepository` and required domain types.
- `JdbcOrderRepository` depends on `Order` and JDBC APIs.

Starter graph template for you to check and complete:

```mermaid
flowchart TD
    Controller[OrderController] --> Place[PlaceOrder]
    Place --> Order[Order]
    Place --> Jdbc[JdbcOrderRepository]
    Place --> Pay[AcmePayClient]
    Place --> Tax[StandardTaxCalculator]
    Tax --> Rules[TaxRules]
    Tax --> Order
    Report[InvoiceReport] --> Jdbc
    Report --> Order
    Jdbc --> Order
    Jdbc --> DataSource[JDBC / DataSource API]
```

This is a simplified graph based on the provided data. If the actual codebase has additional dependencies, add them with reasons. If an edge in the graph is not supported by the code or prompt, mark it as an assumption rather than presenting it as fact.

After drawing, answer:

1. Which node has the highest fan-out?
2. Which node has the most direct consumers?
3. Do any dependencies point against the expected direction between application/domain and adapters?
4. Is any concrete implementation known by multiple consumers?
5. Which change could propagate to `InvoiceReport` even though the order placement use case does not change?

## 5. Task C — Draw the Runtime Call Graph for an Order Placement Flow

The compile-time graph shows who knows whose types. Now draw the runtime call graph for a successful `POST /orders` scenario.

Expected flow:

1. `OrderController` receives the request and creates/receives a valid `Order`.
2. Controller calls `PlaceOrder.execute()`.
3. `PlaceOrder` calls `StandardTaxCalculator.calculate()`.
4. `PlaceOrder` calls `AcmePayClient.charge()`.
5. `PlaceOrder` calls `JdbcOrderRepository.save()`.
6. Repository writes to the database.
7. Use case returns a receipt to the controller.

Draw the calls in sequence. Mark operations with side effects and external resources. Also answer:

- If the payment provider times out after accepting the transaction, which state is undetermined?
- If the database fails after payment succeeds, what reconciliation or compensation handling is needed?
- If `StandardTaxCalculator` changes its formula while keeping the same contract, which components need to know?
- In the post-refactor design, how can the runtime graph still call an adapter even though the compile-time graph only knows an interface?

You do not need to redesign the entire payment workflow in this exercise. Record the risks to distinguish structural coupling from temporal/state coupling.

## 6. Task D — Choose a Change Scenario

Select **one** of the following scenarios for deep analysis. You may choose another scenario if you explain your reasoning and keep a comparable scope.

| Scenario | Expected Change | Coupling Signals to Investigate |
|---|---|---|
| A. Replace payment provider | Switch from AcmePay to another provider | `PlaceOrder` knows SDK, vendor request/response, and exceptions |
| B. Replace storage technology | Switch repository from JDBC to a document database | `PlaceOrder` and `InvoiceReport` depend on `JdbcOrderRepository` |
| C. Change tax policy | Add tax policies by region or customer type | `PlaceOrder` depends on concrete `StandardTaxCalculator` |
| D. Change `Order` structure | Add business statuses and change data representation | Consumers may know too many internal fields or states |

To choose a scenario, rate four factors from 1 to 3:

- **Frequency:** how often does this change occur?
- **Scope:** how many direct and transitive nodes are affected?
- **Cost:** how many parts or teams need to modify/test/deploy?
- **Risk:** if a consumer is missed, how severe are the consequences?

Do not pretend to have production metrics. Use the exercise assumptions and state your assumptions explicitly. If two scenarios score similarly, pick the one with stronger concrete coupling evidence in the code.

## 7. Task E — Trace Direct and Transitive Impact

For the chosen scenario, create two lists:

**Direct impact** includes components with a dependency on the changing API/implementation or that directly invoke that capability.

**Transitive impact** includes components that may have to change because a direct component changes, because of leaked contracts, because of tests/configuration, or because of deployment ordering.

Example if choosing payment provider replacement:

| Component | Impact | Reason | Confidence |
|---|---|---|---|
| `PlaceOrder` | Direct | Instantiates and calls `AcmePayClient`, reads vendor response | Shown in code |
| `AcmePayClient` | Direct | Provider implementation being replaced | Shown in code |
| `ApplicationConfig` | Possibly direct | May need config/wiring changes if client is constructed here | Needs actual config check |
| `PlaceOrderTest` | Possibly transitive | May construct SDK client or vendor-specific fixtures | Needs test check |
| `OrderController` | Not necessarily | If it only uses internal `Receipt`, it does not need to know the provider | Depends on current contract |
| `InvoiceReport` | Not necessarily | Does not call payment client per current context | No edge provided |

Do not mark every node as "affected" merely because they are in the same module. Cite a concrete dependency path or reason. Also do not overlook tests, build configuration, secrets, monitoring, and runbooks if they contain vendor details.

## 8. Task F — Propose a Coupling-Reducing Boundary

For the chosen scenario, propose the smallest change that protects consumers from the changing implementation. Describe:

1. What new contract/port is needed or what existing contract needs adjustment?
2. Who owns the contract: application, domain, or integration module?
3. Which package holds the concrete implementation?
4. Which vendor data types must be converted in the adapter?
5. How does dependency injection/the composition root wire the implementation?
6. Which tests prove that the consumer no longer depends on the implementation?
7. Which dependencies still remain and why?

Example for Scenario A:

```java
// Contract owned by application.
public interface PaymentGateway {
    PaymentResult charge(PaymentRequest request);
}

// Adapter holds provider details.
final class AcmePayAdapter implements PaymentGateway {
    private final AcmePayClient client;

    AcmePayAdapter(AcmePayClient client) {
        this.client = client;
    }

    @Override
    public PaymentResult charge(PaymentRequest request) {
        VendorChargeResponse response = client.charge(
            new VendorChargeRequest(request.amount())
        );
        return PaymentResult.accepted(response.transactionId());
    }
}
```

After refactoring, `PlaceOrder` receives `PaymentGateway` via constructor and uses only `PaymentRequest`/`PaymentResult` from the internal contract. `ApplicationConfig` selects `AcmePayAdapter` or the new adapter. When switching providers, changes are concentrated in the adapter and wiring.

Do not copy the SDK interface verbatim into `PaymentGateway` while leaving vendor types in the signature. The contract must express the application's capability rather than renaming the old dependency.

## 9. Task G — Draw the Post-Change Graph

Redraw the compile-time graph and runtime graph after refactoring. For Scenario A, the expected compile-time graph looks like:

```mermaid
flowchart TD
    Controller[OrderController] --> Place[PlaceOrder]
    Place --> Port[PaymentGateway port]
    Place --> Order[Order]
    Adapter[AcmePayAdapter] --> Port
    Adapter --> SDK[AcmePay SDK]
    Config[ApplicationConfig] --> Place
    Config --> Adapter
```

The arrow convention remains "source depends on target". Therefore, `AcmePayAdapter --> PaymentGateway` shows the implementation depending on the abstraction. Runtime calls still flow from `PlaceOrder` through the port to `AcmePayAdapter`, and then to the SDK.

Compare the two graphs and note:

- Which edges were removed?
- Which edges were added?
- Which consumers no longer know the concrete implementation?
- Do any new nodes or abstractions introduce extra cost?
- If replacing AcmePay with another provider, which nodes are expected to change?
- Which runtime failures still exist even though compile-time coupling decreased?

## 10. Worked Example — Payment Provider Replacement Scenario

This section is a reference solution to compare with your work. Complete Tasks A–G before reading this section.

### Pre-refactor graph

```mermaid
flowchart TD
    Controller[OrderController] --> Place[PlaceOrder]
    Place --> Order[Order]
    Place --> Jdbc[JdbcOrderRepository]
    Place --> Acme[AcmePayClient]
    Place --> Tax[StandardTaxCalculator]
    Tax --> Rules[TaxRules]
    Report[InvoiceReport] --> Jdbc
    Jdbc --> DB[(Orders database)]
```

`PlaceOrder` has high fan-out and directly depends on three implementations. `JdbcOrderRepository` has fan-in from both `PlaceOrder` and `InvoiceReport`; therefore, replacing persistence has a broader scope than replacing the payment provider in the current graph.

### Impact when replacing payment

Direct: `PlaceOrder` and `AcmePayClient`. Potentially affected: configuration, tests, secrets, dashboards, alerts, and runbooks tied to the provider. `InvoiceReport` has no payment dependency in the given context, so it should not be placed in the impact list without evidence.

### Post-refactor graph

```mermaid
flowchart TD
    Controller[OrderController] --> Place[PlaceOrder]
    Place --> Order[Order]
    Place --> Port[PaymentGateway]
    Place --> Tax[StandardTaxCalculator]
    Adapter[AcmePayAdapter] --> Port
    Adapter --> Acme[AcmePay SDK]
    Config[ApplicationConfig] --> Adapter
    Config --> Place
    Report[InvoiceReport] --> Jdbc[JdbcOrderRepository]
    Place --> Jdbc
    Jdbc --> DB[(Orders database)]
```

After the change, `PlaceOrder` no longer has a compile-time dependency on `AcmePayClient` or vendor DTOs. `AcmePayAdapter` depends on the port and SDK. When replacing the provider, create another adapter implementing the same port and update wiring. `PlaceOrder` and its unit tests do not need to know the vendor.

### Verification

- Unit tests for `PlaceOrder` use a fake `PaymentGateway` to verify success, declined, and unavailable cases.
- Contract tests verify that the adapter maps amount, transaction reference, and errors with the right semantics.
- Integration tests run against the provider's sandbox/stub server to verify the real protocol.
- Architecture tests forbid `application..` from depending on `com.acme.pay.sdk..`.
- A trial provider swap only requires modifying the adapter and composition root; the number of consumer packages needing edits decreases.

### Remaining trade-offs

- The adapter requires mapping and contract tests.
- Timeout errors after the provider receives a transaction still require idempotency/reconciliation.
- Credential configuration, webhooks, and monitoring still change per provider.
- The `PaymentGateway` contract must be expressive enough for unknown outcomes, not just accepted/declined.

The key point is that compile-time coupling decreases, but integration costs do not disappear. Distinguish what the boundary isolates from what remains an operational responsibility.

## 11. Reference Solution — If Choosing Persistence Replacement

If you choose Scenario B, the impact graph shows that both `PlaceOrder` and `InvoiceReport` depend on `JdbcOrderRepository`. Determine whether both consumers share the same repository needs or execute different queries.

A port can be defined by capability:

```java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
```

However, `InvoiceReport` may need reporting queries by date range, totals, or pagination. Do not cram every query into one general-purpose interface. You can separate `OrderRepository` for the use case and `InvoiceReadModel`/`InvoiceReportQuery` for reporting if their needs and optimization strategies differ.

After refactoring, JDBC or document database adapters implement the appropriate ports. Verify transaction, consistency, ordering, and pagination semantics; changing storage technology is not just swapping classes.

## 12. Reference Solution — If Choosing Tax Policy Replacement

If you choose Scenario C, determine whether `StandardTaxCalculator` is a volatile detail or a stable domain rule. If multiple policies exist by region or customer type, a strategy may be appropriate:

```java
public interface TaxPolicy {
    TaxResult calculate(TaxContext context);
}
```

`PlaceOrder` or a domain service uses `TaxPolicy`, while the composition root selects the right policy. The contract must express currency, rounding, exemptions, jurisdiction, and effective date. If there is only a single simple formula with no expected variants, a direct class may suffice.

Do not create a strategy simply because the prompt mentions interfaces. Demonstrate that multiple valid rules exist or that an independent boundary of change is present.

## 13. Task H — Verify the Hypothesis with Tests

For your chosen scenario, identify which tests prove that impact has been reduced:

| Check Type | Question to Answer |
|---|---|
| Unit test | Can the consumer run without instantiating concrete implementations? |
| Contract test | Do implementations adhere to the same semantics? |
| Adapter integration test | Are mapping/protocol with the real dependency correct? |
| Architecture test | Does the consumer still import forbidden implementations? |
| Build/module test | Do dependencies between modules point in the right direction? |
| Change simulation | Does replacing the implementation force edits to the consumer? |

You do not need to write full test code in your submission if the exercise asks only for design. However, specify the test names, boundaries verified, and expected outcomes. If providing sample code, state clearly whether it is a unit, contract, or integration test.

## 14. Task I — Record Trade-offs and Residual Risks

Every refactoring has a cost. Record at least:

- Benefits: which dependency edges were removed, and which consumers are isolated?
- New costs: which interfaces, adapters, mappers, wiring, or tests must be maintained?
- Risks: what semantics might the contract miss? Which data could mapping drop?
- Runtime: which timeouts, retries, consistency issues, or side effects remain?
- Ownership: which team owns the port, adapters, and contract changes?
- Rollback: can you revert to the old implementation or maintain compatibility during rollout?

A strong proposal never claims "coupling has been eliminated." It states clearly which coupling decreased, which coupling remains, and why the trade-off is acceptable.

## 15. Submission Template

You may use the following template to present your results:

```text
1. Chosen change scenario:
2. Rationale (frequency/scope/cost/risk):
3. Nodes in compile-time graph:
4. Key compile-time edges:
5. Runtime flow for the scenario:
6. Direct impact:
7. Transitive impact:
8. Assumptions to verify:
9. Proposed boundary/contract:
10. Post-change graph:
11. Verification tests:
12. Trade-offs and residual risks:
13. Measurable success criteria:
```

Graphs may be attached as Mermaid diagrams or images. If using Mermaid, keep node names consistent between the before and after graphs so reviewers can compare easily.

## 16. Evaluation Rubric

| Criterion | Satisfactory When |
|---|---|
| Node/edge accuracy | Edges have evidence from code or are explicitly marked as assumptions |
| Compile-time/runtime separation | Both graphs are kept distinct; arrow directions are explained |
| Scenario selection | Justified using volatility, impact, cost, or risk |
| Impact analysis | Distinguishes direct/transitive impact and avoids arbitrary node inclusion |
| Boundary proposal | Contract has the right owner and does not expose unnecessary implementation details |
| Trade-offs | Documents benefits, new costs, and residual risks |
| Verification | Includes concrete tests/metrics proving the change achieves its goal |

A submission does not have to pick the same scenario as the worked example. Another scenario still passes if the graph is accurate, impact paths are explained, and the proposal addresses the root cause of coupling.

## 17. Common Pitfalls

| Pitfall | Why It Is Incorrect | How to Fix |
|---|---|---|
| Drawing all dependencies with one arrow type | Fails to distinguish compile-time type knowledge from runtime calls | Separate compile-time graph and runtime call graph |
| Marking every class in the same package as affected | Lacks a dependency path or change reason | Trace direct/transitive edges and cite evidence |
| Inspecting only production code, ignoring tests/config | Changing implementations can break wiring/tests/secrets | Add tests, build, config, and operations to the impact list |
| Creating interfaces for every class | Adds indirection without protecting a boundary | Create ports only for capabilities with consumers and clear reasons to change |
| Counting imports only | Fails to reflect semantics, runtime, or deployment coupling | Combine volatility, ownership, co-change, and risk |
| Assuming replacing a repository is just swapping classes | Schema, transactions, and consistency also change | Check data contracts and integration behavior |
| Concluding adapters eliminated all coupling | Side effects, credentials, and protocols still remain | Document residual risks and corresponding tests |

## 18. Extension — Analyzing Change Scenarios Along Two Dimensions

After completing one scenario, test a second change on paper purely for comparison:

- An implementation change where the contract stays unchanged.
- A semantic change that forces the contract to evolve.

For example, with payment:

- Replacing the AcmePay SDK with another SDK while supporting the same `PaymentGateway`: mainly changes the adapter and wiring.
- Adding an `OutcomeUnknown` status because timeouts can occur after the provider receives a transaction: contract and consumers must be reviewed because semantics changed.

This comparison distinguishes implementation changes that a boundary should hide from contract changes that consumers need to know about. Loose coupling does not mean consumers never change; it ensures changes propagate only to parties that genuinely depend on the new semantics.

## 19. Post-Exercise Self-Review

Answer each question in one or two sentences:

1. Which edge in the current-state graph creates the greatest coupling for your chosen scenario?
2. Is there any edge you thought needed removal that is actually a legitimate business dependency?
3. Is the new contract placed on the side with the need and appropriate ownership?
4. Was any new class added that merely forwards methods without reducing what the consumer must know?
5. Can implementation changes be tested without calling external systems?
6. Which semantics must the consumer still know and why?
7. What will you measure after refactoring to prove that the impact scope decreased?

If you cannot answer question 7 with a concrete metric or test, add a measurable success criterion before considering your proposal complete.

## Key Takeaways

Draw the compile-time dependency graph and runtime call graph separately, explicitly noting arrow directions, nodes, and assumptions. Use the graph to trace direct/transitive consumers, shared resources, and components likely to change when an implementation changes. Choose a scenario based on frequency, impact scope, cost, and risk; do not place nodes in the impact list without a concrete dependency path or reason. Propose boundaries by capability and ownership, then redraw the graph to show removed and added edges. Verify with appropriate unit, contract, integration, and architecture tests. Finally, document benefits, indirection costs, runtime risks, and semantics that must remain shared. A graph is a decision-support tool; quality lies in how you explain the evidence and scope a clear change.
