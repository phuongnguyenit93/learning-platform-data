# Avoiding Turning Style Choices into Rigid Rules for Every Problem

Test-Driven Development (TDD) has a core rhythm: write a test first to clarify behavior, observe the test fail (Red), implement just enough to make it pass (Green), and then improve the design while preserving correct behavior (Refactor). Within that rhythm, teams can organize work in several ways: starting outside or inside, checking state or interactions, using real objects or test doubles, writing unit tests first or clarifying acceptance criteria first.

These options are commonly called TDD styles. They help teams handle different kinds of problems and levels of uncertainty. However, a style is only an approach suited to a context. Turning it into a rigid rule such as "always mock every dependency," "never use mocks," "always start with acceptance tests," or "every feature must go from domain outward" can create extra work without improving feedback quality.

This lesson helps identify common axes of choice, understand the benefits and limits of each approach, and select or combine styles based on the behavior to build, risks, and real architecture.

## 1. What defines TDD, and what is merely a style choice?

Do not confuse the TDD rhythm with how a single cycle is structured. The core elements remain constant:

- Tests express a meaningful behavior or rule.
- Tests are executed and provide real feedback.
- Red happens because behavior is unmet, not because the test runner or environment is broken.
- Production code is written just enough to reach Green.
- Refactoring improves structure while protected behaviors remain true.

Style determines how the team approaches those steps. For instance, a team might start with a test at the use case boundary and move into the domain; or start with a small domain rule and connect it to a use case later. Both can still be TDD if tests drive design and the team maintains Red–Green–Refactor feedback.

Some common axes of choice:

| Axis of choice | Common directions | Question to answer |
|---|---|---|
| Development direction | Inside-out or outside-in | Should we clarify core rules first or usage flow first? |
| Collaborator isolation | Classical/state-based or London/mockist | Should we check state outcomes or interactions between components? |
| Feedback scope | Unit, component, integration, or acceptance | Do we need fast feedback on one unit or verification of cross-system behavior? |
| Requirement clarification | Combining TDD, ATDD, BDD | Does the team need executable examples, acceptance criteria, or shared business language? |
| Collaboration level | Solo work, pair programming, three-amigos | Who needs to participate to clarify rules and feedback? |

These axes can be combined. For example, a team can use outside-in starting from a checkout behavior, use mocks at the payment gateway boundary, and use state tests for the order domain inside. There is no need to pick a single label for an entire module.

## 2. Inside-out and outside-in: where to start?

These two directions describe the starting point and how design scope expands.

### Inside-out: starting from core rules

Inside-out typically starts with a small rule in the domain or a pure-logic component. After the rule has tests and implementation, the team expands outward to application services, repositories, APIs, or interfaces.

For example, for inventory reservation, the team might start from these rules:

- Requested quantity must be positive.
- Cannot reserve more than available stock.
- When reservation succeeds, available stock decreases accordingly.

The first test can examine the Stock object independently of databases and APIs. Only later does the team wire this rule into the order placement use case.

**Strengths:** fast feedback, business focus, and few dependencies. This fits when domain rules are relatively clear and can be tested independently.

**Limitations:** if requirements are unclear at the usage-flow level, the team may build an elegant domain model that does not match how users actually operate. There is also a risk of introducing unnecessary abstractions before understanding the use case.

### Outside-in: starting from outer behavior

Outside-in typically starts with a test at a boundary observable by users or callers, such as an API, use case, or acceptance scenario. The initial test may fail because inner components do not exist yet. The team identifies collaborators one by one and implements the needed pieces.

For example, start with the behavior "when a customer checks out with a valid cart and payment is approved, the order is confirmed." From this test, the team may discover the need for a CheckoutService, an inventory port, and a payment port. Smaller rules are added via tests at the domain or component layer.

**Strengths:** keeps design anchored to usage flows and surfaces boundaries between components early. This is useful when requirements center on a multi-step workflow or coordinating multiple components.

**Limitations:** broad-scope tests can require heavy setup and test doubles, giving slower feedback than unit tests. Starting too high can make bugs hard to pinpoint. Keep iterations small so you do not build the entire system before seeing the first Green.

### No need to pick one direction for an entire project

One use case can start outside-in to define interfaces and boundaries, then go inside-out to develop domain rules. An algorithmic problem can start inside-out because core behavior is clear. A public interface change might need an acceptance test first to avoid optimizing an internal API for the wrong need.

Pick the starting point according to the most important unanswered question.

## 3. Classical TDD and London TDD: checking state or interactions?

A frequently discussed difference is how collaborators are handled in unit tests.

### Classical or state-based TDD

The classical approach generally prefers real objects when they are lightweight and easy to control. Tests invoke behavior and then verify observable state or results. Mocks are used only when isolating a difficult dependency or external side effect.

For example, an in-memory inventory fake lets you verify remaining quantity after reservation:

~~~java
@Test
void reservationReducesAvailableStock() {
    InMemoryStockRepository repository =
        new InMemoryStockRepository(Map.of("SKU-1", 8));

    StockService service = new StockService(repository);

    service.reserve("SKU-1", 3);

    assertEquals(5, repository.available("SKU-1"));
}
~~~

The test focuses on state after the action. If StockService later changes how it calls internal methods while state stays right, the test may not need any changes.

**Strengths:** tests usually depend less on internal call order and fit domain logic with clear state.

**Limitations:** if a dependency has external side effects or a key call must be verified, checking only in-memory state may miss behavior needing protection. Fakes can also diverge from real implementations.

### London or mockist TDD

The London approach typically uses mocks to isolate collaborators and verify messages or interactions between objects. It pairs naturally with outside-in: test the use case first, simulate collaborator responses, then develop each collaborator to meet the needed contract.

For example, when inventory rejects reservation, the use case must not send a payment request:

~~~java
@Test
void doesNotChargeWhenInventoryReservationIsRejected() {
    when(inventory.reserve("SKU-1", 2)).thenReturn(false);

    PlacementResult result = service.place(
        new OrderRequest("SKU-1", 2, "customer-1", 150_000)
    );

    assertEquals(PlacementResult.REJECTED, result);
    verifyNoInteractions(paymentGateway);
}
~~~

Here, "do not send payment when inventory rejects" is a meaningful interaction at the payment boundary. Mocks make verifying that behavior clear.

**Strengths:** makes collaborator protocols, important business ordering, and how a use case coordinates dependencies explicit.

**Limitations:** verifying too many calls couples tests tightly to implementation. A refactor changing internal coordination can turn tests red even though public behavior has not changed.

### Choosing based on what needs proving

| Test question | Commonly suitable direction |
|---|---|
| After the operation, is domain state right? | Real objects or fakes, verify state |
| With what data must an external service be called? | Mock or recording fake |
| What result must a collaborator return to test a branch? | Stub or Mockito stubbing |
| Do multiple collaborating objects produce the right final outcome? | Component/use-case level test, optionally combining state and interaction |
| Could internal structure change frequently? | Prefer assertions on outcomes and stable contracts |

Classical does not forbid mocks; London does not mean mocking every object. Both are test-design tendencies, not mandatory or prohibitive laws.

## 4. What do ATDD and BDD add to TDD?

TDD is typically practiced at the developer or engineering-team level to guide code design. When business requirements are still ambiguous, the team may need a way to clarify examples and acceptance criteria before diving into unit tests.

### Acceptance Test-Driven Development (ATDD)

ATDD focuses on the team agreeing on acceptance criteria before implementation. Product owners, business experts, testers, and developers jointly clarify examples showing when a feature is considered done.

For example, for free shipping, the team agrees:

- Orders of 499,999 VND pay 30,000 VND.
- Orders of 500,000 VND get free shipping.
- Orders of 500,001 VND get free shipping.

These examples can become automated acceptance tests or manual verification criteria. Developers then use unit-level TDD to build logic meeting those examples.

### Behavior-Driven Development (BDD)

BDD emphasizes describing behavior in a shared language understood by both business and technical roles. Given–When–Then is one way to express scenarios:

~~~gherkin
Feature: Free shipping

  Scenario: Order reaches free-shipping threshold
    Given the subtotal is 500000 VND
    When the system calculates the shipping fee
    Then the shipping fee is 0 VND
~~~

BDD is not simply writing tests in Gherkin syntax. Its primary value lies in conversations that uncover ambiguous terminology, missing examples, and unagreed boundary rules. You can practice BDD without a Gherkin framework; conversely, you can use Gherkin without gaining BDD benefits if you merely translate prose into tests without collaboration.

ATDD, BDD, and TDD can complement one another:

- ATDD aligns acceptance conditions.
- BDD expresses behavior in a shared language.
- TDD evolves design and implementation through small tests.

Not every internal change needs an acceptance scenario. A small algorithm fix with an already clear contract may only need unit tests. Cross-team business workflows benefit far more from aligning acceptance examples upfront.

## 5. Combined-style example: inventory reservation and payment

Suppose the requirement is: a customer is charged only after inventory reserves sufficient quantity. When inventory rejects, the order is rejected and the payment gateway is never called.

The team can follow a flexible sequence:

1. With business stakeholders, agree on acceptance examples: stock 8, request 3 succeeds; request 9 is rejected.
2. Write an acceptance test or use case test for checkout behavior from the caller's view.
3. Use outside-in to discover that CheckoutService must call an inventory port and a payment port.
4. Use a mock or recording fake to verify the payment gateway is not called when inventory rejects.
5. Use inside-out to write unit tests for the Stock rule prohibiting reserving past available stock.
6. Use a fake repository to verify in-memory state and integration tests to verify atomic database updates.
7. Refactor classes while keeping related tests passing.

Illustrative diagram:

~~~mermaid
flowchart TD
    A["Agree on acceptance examples (ATDD/BDD)"] --> B["Use case test from outside"]
    B --> C["Identify boundaries and collaborators"]
    C --> D["Mock or recording fake at boundaries"]
    D --> E["Test domain rules from inside"]
    E --> F["Use real objects or fakes for state"]
    F --> G["Integration tests for real transactions"]
    G --> H["Refactor while behaviors remain protected"]
~~~

This is not a mandatory sequence for every feature. If the team already understands inventory rules well, it can start from domain unit tests first. If the primary risk is calling payment at the wrong time, use case and interaction tests can take priority first.

## 6. Factors determining which style to choose

Do not pick a style merely because the team knows a framework or because an article claimed one way is "right." Evaluate specific factors.

### Clarity of rules

- If rules are small, clear, and independent, inside-out with state-based tests usually yields fast feedback.
- If requirements are vague at the user-flow level, acceptance examples or outside-in can help clarify them first.
- If it is unclear how components should coordinate, a small use case test can help discover boundaries.

### Number and nature of dependencies

- Few dependencies, pure-logic objects: prefer real objects and state tests.
- Hard-to-control external dependencies: use stubs/fakes to isolate.
- External interaction is a commitment: mocks or recording fakes to verify.
- Complex or high-risk integration: add integration/contract tests.

### Architectural stability

- When boundaries are unstable, avoid mocking every internal class since tests can prematurely lock immature structure.
- When APIs or ports are stable contracts, verifying interactions across boundaries can be helpful.
- When the domain model is unclear, a few small tests can explore the model before locking in abstractions.

### Required feedback speed

- Unit tests fit short Red–Green loops.
- Component or integration tests fit verifying cross-part interactions.
- Acceptance tests are broader and slower, so keep an appropriate number for high-value flows.

Speed is no excuse for skipping a critical risk. If a transactional decision can lose data or charge the wrong amount, appropriate integration tests are necessary even though they run slower than unit tests.

### Diagnosability when tests fail red

Ask yourself: if a test fails, can developers quickly tell whether the bug sits in domain rules, collaborator coordination, or infrastructure integration? Scope tests so outcomes are localizable. A single acceptance test cannot replace unit tests that isolate logic; hundreds of unit tests do not prove the cross-system flow works.

### Team experience and collaboration habits

A team new to TDD can start with simple unit tests and clear conventions. As the team matures, it can adopt outside-in, mockist, or ATDD where suitable. Pair programming or mob programming helps exchange ideas quickly when design choices are unclear, though it is not mandatory for every cycle.

## 7. Suggestion matrix by problem type

The table below is a starting point for discussion, not an automatic formula:

| Problem type | Often helpful starting point | Commonly suitable isolation | Additions to consider |
|---|---|---|---|
| Pure algorithm or calculation rule | Inside-out | Real objects, verify outcomes | Boundary values, property-based tests |
| Stateful domain model | Inside-out | Real objects or small fakes | Invariants, operation sequences |
| Use case orchestrating multiple ports | Outside-in or from use case | Stubs/mocks at boundaries | State and integration tests |
| Third-party service integration | From adapter contract | Stubs for errors, mocks/recording fakes for outbound requests | Contract tests, sandbox integration |
| Multi-party business workflow | ATDD/BDD first, then TDD | Acceptance tests and unit tests per part | Example workshops, selective end-to-end tests |
| Legacy code with coupled dependencies | From observable behavior | Characterization tests, fakes at existing seams | Incremental refactoring, gradually reducing coupling |
| User interface | From user flow or component | Component tests with controlled collaborators | Acceptance/E2E for critical journeys |

For instance, a tax calculation algorithm does not need a mocked class for every arithmetic step. Conversely, an orchestration service sending emails and payments may need verification that the message is sent exactly once when the transaction confirms. The right style depends on what the test needs to prove, not on a project-wide label.

## 8. Signs the team is applying a style too rigidly

A helpful style becomes a burden when the team obeys it even after context changes. Some warning signs:

**Mocking every collaborator.** Tests must configure many mocks for plain data objects or simple logic. Internal structural changes turn many tests red even though behavior remains right. Use real objects when possible and mock at meaningful boundaries.

**Banning mocks in every case.** Tests accidentally call networks, write databases, or send real messages. External dependencies make tests slow and flaky. Isolate effects outside test scope with stubs, fakes, or mocks.

**Always starting from acceptance tests.** A tiny change in a pure function must traverse layers of setup and broad tests before giving feedback. For clear rules, starting with unit tests can be more efficient.

**Writing only unit tests.** Every class passes green yet real transactions, APIs, or configurations fail. Add integration, contract, or acceptance tests at risky boundaries.

**Writing only outside-in.** The team introduces many abstractions from a high-level flow before understanding the domain. Pause at one small test and develop core rules as they are needed.

**Writing only inside-out.** Domain classes are polished while nobody verifies whether the use case meets user needs. Use an application-level or acceptance test when the full flow needs verification.

**Equating BDD with Gherkin syntax.** The team accumulates feature files without conversations to clarify rules. Focus on examples and shared language; tools are only a medium.

**Enforcing one convention across every module.** Calculation modules, integration modules, and UI modules have different traits. Align on shared principles while choosing specific practices based on risk.

## 9. How to switch styles without losing TDD rhythm

The team does not need a major debate every time a new test comes up. A short decision loop works well:

1. **State the unanswered question.** For example: is the inventory rule right, or does the service call payment at the right time?
2. **Choose the smallest test answering that question.** If it is a domain rule, write a unit test; if coordination, write a use case test; if an external contract, write a contract or integration test.
3. **Choose just enough isolation.** Use real objects, fakes, stubs, mocks, or real systems in a controlled environment.
4. **Observe feedback.** Does the test run fast, stably, and pinpoint the right discrepancy?
5. **Adjust when evidence emerges.** If tests are brittle, reduce internal interaction checks; if tests miss key interactions, add assertions or boundary tests.
6. **Keep valuable tests across multiple layers.** Unit tests protect rules, integration tests protect integration, and acceptance tests protect critical journeys.

Decisions can be noted in reviews or brief ADRs if a choice affects multiple modules. No ADR is needed per test; the goal is helping the team understand why a practice is applied broadly.

## 10. Selection examples across three scenarios

### Scenario A: calculating cart total

Requirement is clear: total equals the sum of unit price times quantity across all lines. No external dependencies.

- Starting point: inside-out.
- Tests: empty cart, single line, multiple lines, boundary quantities.
- Isolation: use real Cart and OrderLine.
- Reason: pure rule with instant feedback; mocks add no value.

### Scenario B: sending payment after reserving stock

Requirement has business ordering: send payment only after inventory accepts reservation.

- Starting point: outside-in at OrderService or use case.
- Test: when inventory declines, result is rejected and payment gateway is not called.
- Isolation: stub inventory, mock or recording fake for payment gateway.
- Additions: unit tests for reservation rules; integration tests for real inventory transactions.
- Reason: the key question is cross-boundary coordination, followed by digging into each rule.

### Scenario C: clarifying a refund workflow

Requirements are still vague: full or partial refunds, how settled transactions are handled, what notifications users receive.

- Starting point: ATDD/BDD to align examples with the business.
- Tests: acceptance examples for expected states and outcomes.
- Development approach: use TDD in domain and use case, mock payment gateway to simulate outcomes, integration/contract tests for adapters.
- Reason: before optimizing code design, the team must agree precisely on behavior.

All three scenarios follow the same Red–Green–Refactor rhythm, yet differ in starting point, test scope, and test doubles.

## 11. Shared principles for consistency without rigidity

Not enforcing a single style does not mean every developer acts arbitrarily. The team still needs shared principles:

- Tests must describe meaningful behavior and be automated where appropriate.
- Expectations must be independent of implementation.
- Red must come from unmet behavior.
- Green should be minimal code conforming to the agreed contract.
- Refactoring must not silently alter behavior.
- Test doubles should be used only when they provide isolation or observation value.
- Tests must be independent, stable, and have clear diagnostic messages.
- High-risk boundaries must be tested at the appropriate layer.
- Style decisions should be explainable by need, not preference alone.

The team can align on conventions for test naming, directory structure, libraries, test execution, and review criteria. Those conventions provide consistency without forcing every problem into the same tactic.

## 12. Checklist for choosing a style for a specific problem

Before starting a TDD cycle, ask:

1. Is the behavior to build clear at the domain, use case, or acceptance level?
2. Is the most important question right now an internal rule, coordination, or external integration?
3. At which level can we start with a small test to get fast feedback and easy fault localization?
4. Which dependencies can safely be real, and which need stubs/fakes/mocks?
5. Does the test need to verify final state or an interaction truly belonging to the contract?
6. Is the boundary being mocked stable or merely an internal structure likely to change?
7. Are there ambiguous business requirements needing ATDD/BDD examples to clarify?
8. Are there transaction, data, security, or integration risks needing tests at a broader layer?
9. If the test turns red, can the team identify the cause quickly?
10. When context shifts, is the team ready to adjust approaches while keeping Red–Green–Refactor?

No single TDD style is optimal for every problem. Inside-out can clarify the domain, outside-in can guide usage flows, state-based tests can protect state, mockist tests can verify interactions, and ATDD/BDD help teams align behavior before implementation. Choose based on the question to answer and the risk being managed; combine approaches when they complement each other, then adjust based on real feedback quality. What must remain consistent is that tests drive behavior and design through Red–Green–Refactor, while style is the tool serving that goal.
