# The Role of TDD and Its Limits in Producing Good Design

Test-Driven Development (TDD) supports software design through a short feedback loop: write a test for expected behavior, implement just enough to pass, and then improve code structure. When a component must be called from a test, its interface has to be clear enough to use; when a dependency needs substitution, boundaries between components become more visible. These pressures tend to encourage encapsulated design, clear responsibilities, and controllable dependencies.

Even so, **TDD does not automatically produce good design**. Tests can encode wrong requirements, cover only part of behavior, or become tightly coupled to implementation details. A green test suite does not prove an architecture is scalable, performance meets requirements, the system is secure, or the domain model makes sense. TDD provides feedback and tooling to improve design; final quality still depends on how the team analyzes requirements, evaluates trade-offs, and performs refactoring.

## 1. How Does TDD Influence Design?

In TDD, tests are written before production code. Because a test is the first consumer of the code, it gives an outside-in perspective on the API: the test author must know how to instantiate objects, invoke behavior, and observe results. If usage feels overly complicated, that can signal an awkward design.

The Red–Green–Refactor cycle provides three forms of feedback:

1. **Red:** The test expresses a concrete behavior and shows that it is not yet satisfied. Having to state inputs, preconditions, and results helps clarify the component's contract.
2. **Green:** Just enough code is added to satisfy the behavior. The team can defer generalizations that lack evidence yet.
3. **Refactor:** While tests still guard behavior, the team improves naming, boundaries, structure, and dependency organization.

Small iterations shorten the distance between a design decision and feedback. A small change is usually easier to understand and isolate faults in than a large change written before any tests exist.

## 2. Common Contributions of TDD to Design

### 2.1. Clarifying interfaces and behavioral contracts

When writing tests first, developers must use the component like a real caller. Tests need to know which methods exist, what parameters mean, and how outcomes are observed. This often encourages small APIs, behavior-describing names, and clear contracts.

For example, the requirement "orders from 500,000 VND upward get free shipping" can be described through behavior:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;

class ShippingFeePolicyTest {
    @Test
    void chargesStandardFeeBelowThreshold() {
        var policy = new ShippingFeePolicy();

        assertEquals(30_000L, policy.feeFor(499_999L));
    }

    @Test
    void waivesFeeAtThreshold() {
        var policy = new ShippingFeePolicy();

        assertEquals(0L, policy.feeFor(500_000L));
    }
}
```

The two tests define the `feeFor` interface and two observable outcomes. They also raise questions about negative values, zero-amount orders, and values just above the threshold. From these examples, the team can implement a small, readable policy and add boundary cases as requirements are clarified.

### 2.2. Encouraging clear responsibilities and high cohesion

When a class is hard to test because it calculates, accesses a database, sends emails, and reads the system clock all together, tests typically have to stage many supporting conditions. That can indicate the class holds multiple distinct reasons to change.

TDD creates opportunities to spot behavioral groups worth separating:

- Pure business rules can be verified directly with inputs and outputs.
- Data access can sit behind a repository or gateway.
- Sending notifications can be delegated to a separate component.
- Current time can be supplied via a clock so tests stay controllable.

This separation can increase internal cohesion per component and clarify responsibilities. However, do not split classes solely so each class has one method or to make tests easier to write. Boundaries should reflect meaningful domain concepts and reasons to change.

### 2.3. Exposing dependencies and creating substitution points

A component can be tested independently when its dependencies are passed in or controlled. Constructor injection is a common way to make dependencies explicit:

```java
final class Order {
    // Simple domain model, attributes omitted in this example.
}

interface InventoryGateway {
    boolean hasStock(String sku, int quantity);
}

interface OrderRepository {
    void save(Order order);
}

final class OrderService {
    private final InventoryGateway inventory;
    private final OrderRepository orders;

    OrderService(InventoryGateway inventory, OrderRepository orders) {
        this.inventory = inventory;
        this.orders = orders;
    }

    // Order placement behaviors are added based on requirements and tests.
}
```

Looking at the constructor, a reader knows `OrderService` needs to check inventory and save orders. In unit tests, fakes or stubs can replace the real inventory system and repository. In the application, adapters connecting to services and databases can be passed in.

This substitution point helps when dependencies are slow, unstable, or outside the current test scope. Yet abstractions should only be created when they express meaningful boundaries. Creating an interface for every class just to mock can fill the system with pass-through layers and make call flows hard to trace.

### 2.4. Supporting safe structural change

When tests protect important behavior, the team can rename, move methods, split classes, or change data structures and re-run tests to catch unintended behavioral changes.

This is especially helpful when:

- Extracting business rules out of a large service.
- Breaking a long function into clearly named steps.
- Changing internal data structures while keeping the observable API intact.
- Changing how dependencies are created or adapters are organized.
- Removing duplication after having enough examples to understand the shared rule.

Tests give fast feedback for refactoring, yet do not automatically verify that the new structure is better. After tests pass, you still need to evaluate clarity, complexity, boundaries, and maintenance cost.

## 3. From Tests to Design: An Evolving Example

Suppose `CheckoutService` handles the entire checkout flow and contains a shipping fee calculation embedded among other steps. When adding a free-shipping policy, the team can start with concrete examples for the fee rule.

**Initial step:** Write tests for the fee below threshold and free shipping at threshold. These tests suggest the rule can be expressed as a function taking an order total and returning a fee.

**Next step:** Add tests for negative totals and values right above the threshold. Once examples confirm an independent rule, the team can extract `ShippingFeePolicy` from `CheckoutService`.

**Afterward:** `CheckoutService` uses the policy to calculate the fee. If the policy only needs input data and has no external dependencies, creating an interface is not strictly necessary. If multiple different fee-calculation strategies genuinely need to be chosen by configuration or delivery zone, then a shared contract can be useful.

Simple implementation example once tests have defined the contract:

```java
public final class ShippingFeePolicy {
    private static final long FREE_SHIPPING_THRESHOLD = 500_000L;
    private static final long STANDARD_FEE = 30_000L;

    public long feeFor(long orderTotal) {
        if (orderTotal < 0) {
            throw new IllegalArgumentException("Order total cannot be negative");
        }
        return orderTotal >= FREE_SHIPPING_THRESHOLD ? 0L : STANDARD_FEE;
    }
}
```

TDD does not force the team to produce this exact class. If the project only has one call site and the rule is tiny, a private method in the existing class may still fit. TDD's value lies in providing examples, feedback, and opportunities to evaluate design at each step.

## 4. TDD Does Not Guarantee Good Design

### 4.1. Tests can encode wrong requirements

TDD can only protect what is expressed in tests. If the author misunderstands a policy, misses examples, or invents expected results, code can be built very accurately against a wrong requirement.

For instance, if the team interprets the free-shipping threshold as "greater than 500,000" instead of "500,000 or greater," tests can cement the discrepancy right at the boundary value. Verify acceptance criteria and examples with domain stakeholders. When requirements change, update tests based on the new decision.

### 4.2. The test suite may cover only part of behavior

Green tests only state that the cases executed passed. They do not prove every input, state, or interaction is right. A test suite may miss:

- Boundary values, unusual inputs, and invalid states.
- Network errors, timeouts, dropped connections, or malformed responses.
- Concurrency scenarios, update contention, and event ordering.
- Error recovery or retry behavior.
- Performance, security, accessibility, and operational requirements.

Combine unit tests with integration tests, system tests, acceptance tests, and verification methods matched to risk.

### 4.3. Tests can become tightly coupled to implementation details

If tests verify internal method call order, private class names, or how many times a helper was called when those details are not part of the contract, refactoring can break tests even while users still observe the exact same behavior.

For example, if the requirement simply says "valid orders are saved," tests should verify persistence outcomes across the proper boundary. They do not necessarily need to assert that `validate`, `calculateTotal`, and `normalize` were called in one specific internal order.

Prefer testing through public APIs and meaningful outcomes. Verify interactions when those interactions belong to the contract, such as ensuring no shipping instruction is sent when payment fails.

### 4.4. Over-mocking can warp design

Mocks help isolate dependencies, yet overuse can make tests mirror how code is written rather than behavior. A class with too many dependencies requiring many mocks to instantiate may hold overly broad responsibilities. Conversely, creating many interfaces just to mock can complicate architecture without yielding useful boundaries.

Consider the right test double type:

- **Stub:** Provides fixed answers to test a processing branch.
- **Fake:** Provides a simple working implementation, such as an in-memory repository.
- **Mock:** Records interactions to verify calls meaningful to the contract.

There is no need to substitute every object. Use real objects for value objects or pure logic when that makes tests clearer. When real integration needs verification, write integration tests instead of relying on mocks to conclude that wiring works.

### 4.5. TDD does not choose the right architecture on its own

TDD helps develop individual behaviors, but it does not decide whether the system should use a modular monolith, microservices, event-driven architecture, or another structure. Those decisions depend on scale, organizational boundaries, data, operations, latency, fault tolerance, and many other constraints.

A team can write lots of green unit tests for individual services and still hit failures in inter-service communication, data consistency, or deployment. Contract tests, integration tests, load testing, and architecture reviews are needed to verify properties beyond the scope of unit tests.

### 4.6. Optimizing for testability can weaken other requirements

A testable design is not synonymous with a good design in every dimension. For example, replacing an atomic operation with multiple public steps to ease mocking can expose intermediate state or introduce concurrency bugs. Splitting a small method into many classes just so each class can be tested separately can also obscure the business flow.

Treat testability as one important design quality alongside correctness, performance, security, reliability, observability, and operability. Do not sacrifice another critical requirement solely to make unit tests easier to write.

## 5. Poor Designs That Can Still Have Green Test Suites

| Design issue | Why TDD does not eliminate it automatically | Additional evaluation approach |
|---|---|---|
| God object or oversized class | Tests may simply verify behaviors implemented inside that class | Examine responsibilities, reasons to change, and cohesion. |
| Premature abstraction | Early tests may be written around abstractions lacking enough examples | Compare multiple real cases; apply YAGNI and Rule of Three as heuristics. |
| Wrong conceptual abstraction | Tests can verify a generic API without catching wrong domain names or boundaries | Review the domain model with domain experts. |
| High coupling via mocks | Tests pass yet depend tightly on internal interactions | Review dependency counts and test at real boundaries. |
| Duplicated logic | Each copy can have its own tests and all be green | Look for rules that must change together; decide whether to extract. |
| Poor performance | Functional tests usually do not measure timing or resource usage | Benchmarking, profiling, and load testing. |
| Concurrency bugs | Sequential tests do not reproduce all execution schedules | Concurrency tests, stress tests, and synchronization analysis. |
| Security risks | Ordinary tests may not model attackers | Threat modeling, security testing, and access control reviews. |

## 6. Combining TDD with Other Design Activities

To achieve good design, place TDD within a broader engineering process.

### Domain analysis and requirement clarification

Before or while writing tests, clarify terminology, invariants, states, boundary cases, and acceptance criteria. Concrete examples help stakeholders uncover differing interpretations before assumptions turn into code.

### Intentional refactoring

After tests pass, evaluate naming, boundaries, cohesion, coupling, duplication, and complexity. Pick a small change, re-run tests, and inspect the code afterward. Do not treat fewer lines or more classes as quality metrics.

### Multi-level testing

| Level | What is verified | Example |
|---|---|---|
| Unit | Small rules and behavior of one unit under controlled conditions | Calculating shipping fee by threshold. |
| Integration | Collaboration among components or with infrastructure | Repository writing and reading orders from a test database. |
| System | Integrated application flow | Creating an order via API and checking the response and persisted data. |
| Acceptance | Behavior meeting user business criteria | Customer sees shipping fee equal to 0 when eligible. |

TDD usually provides the fastest feedback at the unit level, yet test-first thinking applies across broader levels. Keep system test volume matched to risk and execution cost.

### Design and architecture reviews

Code reviews can assess whether abstractions capture the right concepts, dependencies make sense, and changes fit the architecture. For major decisions, record trade-offs and validate with prototypes, measurements, or experiments. A green test suite does not replace these reviews.

### Evaluating non-functional attributes

Define requirements for latency, throughput, security, availability, resilience, observability, and scalability. Use benchmarks, load tests, security reviews, chaos testing, or appropriate methods. These requirements need their own measurable criteria.

## 7. How to Judge Whether TDD Is Improving Design

Do not evaluate solely by test count or code coverage. Observe the following signals across development cycles:

- Can a new behavior be added without modifying many unrelated components?
- Do class, method, and abstraction names express accurate domain concepts?
- Are important dependencies explicit with sensible boundaries?
- Do tests run fast, independently, and report failures clearly?
- Can refactoring proceed step by step with controlled risk?
- Does changing one rule force updating multiple copies?
- Do integration and system tests cover high-risk boundaries?
- Are performance, security, and reliability measured by corresponding methods?

High coverage only indicates many lines or branches were executed under a specific measurement. It does not prove assertions are meaningful, expected values are right, or risky scenarios were modeled. Treat coverage as a signal to spot untested areas, not an independent quality goal.

## 8. Situations Where TDD Needs Adjustment

TDD can be hard to apply directly when:

- Requirements are exploratory and lack stable outcome criteria.
- The system relies on hardware, user interfaces, or external services that are hard to simulate.
- Experimenting with technology or algorithms whose outputs are not yet known upfront.
- Legacy code has tight dependency boundaries and lacks regression tests.
- Building a prototype to answer a technical question before finalizing design.

In these situations, use a spike or prototype with clear scope and time-boxing to learn. Once the problem is understood, turn insights into testable examples, add characterization tests for current behavior where needed, and then apply TDD to subsequent changes. Do not pretend every exploratory decision has exact expected results right from the start.

## 9. A Balanced Practice Workflow

1. **Clarify behavior:** gather examples, acceptance criteria, invariants, and boundary cases.
2. **Pick a small scope:** identify valuable behavior and the appropriate test level.
3. **Write tests first:** use the API like a real caller; observe Red for the right reason.
4. **Implement minimally:** make tests pass without adding unnecessary abstractions.
5. **Refactor:** improve names, responsibilities, coupling, and structure while tests keep passing.
6. **Evaluate boundaries:** add integration or contract tests for real dependencies.
7. **Evaluate non-functional requirements:** measure performance, check security and resilience according to risk.
8. **Review design:** confirm the new structure is understandable, matches domain concepts, and keeps change costs reasonable.

This workflow combines TDD's feedback with analysis, reviews, and measurement. No single technique alone suffices to guarantee every aspect of software quality.

## 10. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| TDD guarantees code has good design. | TDD provides feedback for design to evolve; results depend on requirement quality, tests, and refactoring. |
| A green test suite proves the system has no bugs. | It only confirms that executed cases and checked assertions passed. |
| To make testing easy, every class needs an interface. | Only create abstractions when they represent a meaningful boundary. |
| The more mocks, the better the design. | Over-mocking can couple tests to internals and hide integration gaps. |
| Unit tests are enough to verify the system. | Integration, system, acceptance, and non-functional checks are also needed. |
| High coverage equals high-quality tests. | Coverage does not measure correctness of expectations or assertion quality. |
| Refactoring means making code shorter. | Refactoring improves structure while preserving observable behavior. |

## 11. Practice Exercise

An `OrderService` is responsible for creating orders, checking inventory, saving orders, and sending notifications. Perform the following:

1. Write a test rejecting an empty order and a test for a valid order.
2. Observe the API the tests need to use. Propose which responsibilities belong inside `OrderService` and which dependencies should be passed in.
3. Use fakes for inventory and the repository to test unit logic. Only use mocks when verifying a meaningful interaction, such as not sending notifications when an order is invalid.
4. Write an integration test for saving an order with a test database. Explain why a fake repository cannot prove real mappings and queries work.
5. Propose how to test the case where two requests order the same product while only one unit remains in stock.
6. State at least two design attributes the current test suite cannot prove, such as performance under high load or resilience when the notification service times out.
7. Refactor one part of the code after tests pass and explain what the new structure improves, while noting remaining trade-offs.

The output should demonstrate that TDD helps discover APIs and boundaries, while architectural decisions and system-wide attributes still require evaluation using appropriate methods.

## Conclusion

TDD holds great value for clarifying contracts, delivering fast feedback, surfacing dependencies, and supporting safe refactoring. It can foster usable designs with clear responsibilities and lower coupling when practiced with meaningful tests. Yet TDD does not determine right requirements on its own, cover every risk, or guarantee good architecture. Combine Red–Green–Refactor with domain analysis, multi-level testing, design reviews, and measurement of non-functional attributes to build software that is both behaviorally correct and aligned with long-term goals.
