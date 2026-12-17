# Evaluating Design Decisions, Test Ordering, and Lessons from a Full TDD Session

A Test-Driven Development (TDD) session does not end when the last test turns green. The team also needs to look back at how it understood requirements, selected examples, ordered tests, made design decisions, and handled failures. Post-session evaluation helps identify which decisions sped up the feedback loop, which added complexity, and which tests are still missing to protect behavior.

Within the module **Practicing Test-Driven Development Following the Red–Green–Refactor Cycle**, this practice brings together skills from writing tests, minimal implementation, refactoring, using test doubles, and verifying boundaries. Learners will conduct a focused TDD session, record test ordering and design decisions, and then use evidence to evaluate the entire session. The goal is improving the approach for next time, not blaming individuals or measuring quality by test count.

## Evaluation Objectives

After a TDD session, the team should be able to answer four questions:

1. **Was the behavior understood properly?** Do tests express requirements using concrete examples, including important conditions and boundary cases?
2. **Did test ordering produce useful feedback?** Did the team start with a small example, observe Red for the right reason, expand tests by risk, and run appropriate test layers?
3. **Were design decisions justified?** Did boundaries, data types, responsibilities, dependencies, and test doubles address real needs without creating unnecessary abstractions?
4. **What did the team learn?** What evidence shows effective practices, what recurring obstacles appeared, and what concrete action will be tried in the next session?

Evaluation should rely on test outputs, diffs, commit history, feedback times, business examples, and discussions during the session. Memory after finishing often makes every decision look more logical than it actually was; taking brief notes during the session makes the retrospective more accurate.

## Preparing Evidence Before the Retrospective

There is no need to write a long report for every small change. Keep just enough evidence to reconstruct the process:

- Selected requirement or user story, together with acceptance criteria.
- List of added or modified tests and the order in which they were written.
- First run of each test: compilation error, assertion failure, or environment failure.
- Implementation changes between Red and Green.
- Refactoring steps and tests rerun after each change.
- Decisions regarding domain model, interfaces, dependencies, test doubles, and error handling.
- Execution times of unit tests, integration tests, and CI if available.
- Open issues, untested risks, and next actions.

A short log can use the following structure:

| Time / Cycle | Test or Decision | Evidence | Lesson Learned |
| --- | --- | --- | --- |
| Red 1 | Eligible member receives discount | Test failed because policy did not exist | Need to clarify applicability threshold |
| Green 1 | Added minimal calculation | Test turned green | No repository or framework needed yet |
| Red 2 | Non-member gets no discount | Test failed when membership check was omitted | Both conditions have independent significance |
| Refactor 1 | Named constant for threshold | All related tests stayed green | Name clarifies policy better than a literal number |

Record observable events, not just conclusions. For example, "unit tests took 18 seconds" is more useful than "tests were slow"; "test failed because expected threshold was 500,000 while code used `>`" is more useful than "logic bug".

## End-to-End Practice: Member Discount Policy

Suppose a store has the following rules:

- An order has a non-negative subtotal.
- Members receive a 10% discount when the subtotal reaches 500,000 VND or more.
- Non-members or orders below the threshold receive no discount.
- The quote-creation use case needs to save the result through a repository.

The scope of the TDD session is implementing the policy and connecting it to the quote-creation use case. Payment details, UI, and the real database are outside this session's scope; they can be verified in separate sessions or test layers.

### Starting with the Smallest Meaningful Test

The first test describes the eligible case:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class MemberDiscountPolicyTest {
    @Test
    void appliesTenPercentWhenMemberReachesThreshold() {
        var policy = new MemberDiscountPolicy();

        long discount = policy.discountFor(500_000, true);

        assertEquals(50_000, discount);
    }
}
```

Initially, the class or method might not exist. Create the minimal structure so the test compiles, run it, and confirm it fails because the behavior is not implemented yet. If the test is not discovered, JUnit is not configured, or dependencies fail to resolve, that is a setup error rather than a requirement Red.

The smallest implementation can be:

```java
final class MemberDiscountPolicy {
    long discountFor(long subtotalVnd, boolean member) {
        if (member && subtotalVnd >= 500_000) {
            return subtotalVnd / 10;
        }
        return 0;
    }
}
```

Rerun the test to confirm Green. At this stage, there is no need to create an interface for the policy, configure rates across multiple layers, or add a dependency injection framework. The current test requires only a pure decision and code should match that scope.

### Expanding Tests by Conditions and Boundary Values

Once the first example is green, add tests one by one to check independent conditions:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class MemberDiscountPolicyTest {
    private final MemberDiscountPolicy policy = new MemberDiscountPolicy();

    @Test
    void appliesTenPercentWhenMemberReachesThreshold() {
        assertEquals(50_000, policy.discountFor(500_000, true));
    }

    @Test
    void givesNoDiscountToNonMemberAtThreshold() {
        assertEquals(0, policy.discountFor(500_000, false));
    }

    @Test
    void givesNoDiscountBelowThreshold() {
        assertEquals(0, policy.discountFor(499_999, true));
    }

    @Test
    void appliesDiscountAboveThreshold() {
        assertEquals(60_000, policy.discountFor(600_000, true));
    }
}
```

Tests right at, just below, and above the threshold catch confusion between `>` and `>=`. The test for non-members proves the membership condition takes effect. Each test has a concrete name and expected value, so when it fails, the team knows which rule is violated.

Next, clarify the negative input policy. If requirements specify negative subtotals are invalid, add the test before editing the implementation:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsNegativeSubtotal() {
    assertThrows(IllegalArgumentException.class,
            () -> policy.discountFor(-1, true));
}
```

After observing Red, add input validation. If requirements do not specify how negative values are handled, do not pick a behavior yourself and treat it as a contract; clarify first.

Once the negative input test exists and turns green, the policy can be updated as follows:

```java
final class MemberDiscountPolicy {
    long discountFor(long subtotalVnd, boolean member) {
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException("subtotal must not be negative");
        }
        if (member && subtotalVnd >= 500_000) {
            return subtotalVnd / 10;
        }
        return 0;
    }
}
```

### Connecting the Policy to the Use Case

Once the policy has its own tests, expand scope to the quote-creation use case. The repository is an I/O boundary, so a small port can be defined:

```java
record Quote(String orderId, long subtotalVnd,
             long discountVnd, long amountDueVnd) {}

interface QuoteRepository {
    void save(Quote quote);
}

final class CreateQuoteService {
    private final MemberDiscountPolicy policy;
    private final QuoteRepository quotes;

    CreateQuoteService(MemberDiscountPolicy policy, QuoteRepository quotes) {
        this.policy = policy;
        this.quotes = quotes;
    }

    Quote create(String orderId, long subtotalVnd, boolean member) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        long discount = policy.discountFor(subtotalVnd, member);
        Quote quote = new Quote(orderId.strip(), subtotalVnd,
                discount, subtotalVnd - discount);
        quotes.save(quote);
        return quote;
    }
}
```

In a complete example, `CreateQuoteService` must ensure valid subtotal data before creating a quote; if `MemberDiscountPolicy` is responsible for validating subtotal, the use case can rely on that contract. If multiple components need this rule, consider a monetary value object or an order object instead of making each use case check independently. What to evaluate is where responsibilities sit and whether there is a single source of truth for the rule.

A fake repository in tests can store quotes in memory:

```java
import java.util.HashMap;
import java.util.Map;

final class InMemoryQuoteRepository implements QuoteRepository {
    private final Map<String, Quote> stored = new HashMap<>();

    @Override
    public void save(Quote quote) {
        stored.put(quote.orderId(), quote);
    }

    Quote find(String orderId) {
        return stored.get(orderId);
    }
}
```

The use case test verifies both the return value and persistence:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class CreateQuoteServiceTest {
    @Test
    void createsAndStoresDiscountedQuote() {
        var repository = new InMemoryQuoteRepository();
        var service = new CreateQuoteService(
                new MemberDiscountPolicy(), repository);

        Quote quote = service.create("ORD-42", 500_000, true);

        assertEquals(new Quote("ORD-42", 500_000, 50_000, 450_000), quote);
        assertEquals(quote, repository.find("ORD-42"));
    }
}
```

A fake is appropriate because the test needs to verify the use case creates and saves the right quote, without verifying SQL statements. When changing a JDBC adapter or migrations, an integration test with a real database is needed. Do not conclude the adapter works merely because the fake repository produced the right result.

## Evaluating Test Ordering

Test ordering has two meanings that should be kept distinct:

- **Test development order during a TDD session:** which test is written first to explore and drive behavior.
- **Execution order in a test suite / CI:** which test groups run first for fast feedback and which run later for broader verification.

These two orders are related but not identical. The test written first does not have to run first in every CI run. A good test suite must be order-independent; no test may depend on data or state created by another test.

### Test Development Order in a TDD Session

A sequence that often works well in practice:

1. **Smallest happy path:** one example demonstrating the core value of the requirement.
2. **Decision conditions:** each independent business condition, e.g. membership and monetary threshold.
3. **Boundary values:** just below, right at, and just above thresholds.
4. **Invalid inputs:** missing data, out-of-domain values, or disallowed states.
5. **Dependency error branches:** repository errors, timeouts, or out-of-contract responses if the use case must handle them.
6. **Behavior at boundaries:** persistence, HTTP, queues, or UI when changes touch adapters.
7. **Broader regression:** run related tests and the overall suite per project policy.

This is a suggestion, not a rigid sequence. For security flaws or severe data bugs, tests for rejection branches or data protection may need to be written before the happy path. Prioritize the smallest test that clarifies the biggest risk.

### Test Execution Order in CI

A pipeline can run layers ordered by fast feedback first and expensive verification later:

| Layer | Typical Run Timing | Purpose |
| --- | --- | --- |
| Compile, format, static analysis | Start of pipeline or on save | Catch syntax errors, conventions, and certain static issues early |
| Unit tests | Every small change and early CI | Fast feedback for pure logic and rules |
| Component / service tests | After unit tests or in parallel when appropriate | Verify collaboration within component boundaries |
| Contract / integration tests | Pre-merge or in verification pipeline | Verify adapters, schemas, and inter-component communication |
| End-to-end / smoke tests | After integration environment is ready | Verify critical flows across the system |
| Exploratory / manual testing | By risk and UX changes | Explore hard-to-automate behavior and assess real usage |

Never skip a necessary test layer merely because an earlier layer passed. A green unit test does not prove migrations run; a green contract test does not prove the entire user flow works. CI can run some groups in parallel if they are independent and the environment has sufficient resources.

### Ensuring Order-Independent Tests

Tests must not share mutable state uncontrollably. Each test should prepare its own data, perform its action, and assert results. If test A must run before test B to stay green, the suite has a hidden dependency.

Warning signs to review:

- A test passes only after another test creates a record.
- Tests depend on auto-incrementing IDs or static state retained from a prior run.
- A test passes in isolation but fails when running the full suite.
- Parallel tests delete or overwrite each other's data.
- Results depend on time zones, current time, random numbers, or unguaranteed collection ordering.

Do not use `@TestMethodOrder` to mask state dependencies when tests can be designed independently. JUnit supports intentional execution ordering in certain scenarios, but that should be a real requirement of the scenario, not a workaround for a test suite improperly sharing data.

## Evaluating Design Decisions

After the TDD session, list the decisions that shaped structure and examine whether they addressed real needs. Do not judge a design solely by how many interfaces or classes the code contains.

| Decision | Evaluation Question | Healthy Sign | Sign to Revisit |
| --- | --- | --- | --- |
| Responsibility boundaries | Where do business rules live? | Pure policies free of I/O; use cases coordinate | Controllers or repositories contain duplicated business logic |
| Data model | Do data types express the domain accurately? | Money, statuses, and identifiers have clear semantics | Using `double` for money or indistinguishable primitive types |
| Abstraction / interface | Is there a changing boundary or external dependency? | Ports express application needs | Interface merely forwards a single call without benefit |
| Dependency injection | Can dependencies be controlled during testing? | Constructors explicitly show required collaborators | Services instantiate clients, executors, or clocks internally |
| Test double | Does the double match the goal? | Stubs supply responses; fakes simulate small contracts | Mocking every object and asserting internal details |
| Error handling | Are errors categorized per contract? | Input, business, and infrastructure errors are handled clearly | Catching broad `Exception` and returning default values |
| Naming | Do names speak the business language? | `discountFor`, `amountDue`, `QuoteRepository` | Generic technical names or framework-coupled names |
| Scope | Does design fit current requirements? | Abstractions added only when driven by tests or needs | Building a generic framework for a single simple case |

### Ask "Why" Instead of Only "Could It Be Done Differently?"

For each decision, record:

- Which problem or risk led the team to choose this approach?
- What alternatives were considered?
- What concrete benefit does the current choice bring?
- What new cost or trade-off is accepted?
- What evidence shows the decision is working well?
- What future condition would cause the team to reconsider?

For example, choosing a fake repository keeps use case unit tests fast without needing a database. The cost is that the fake could diverge from the real adapter if the contract is implemented differently. Therefore, that decision must be paired with integration tests for the JDBC adapter and potentially shared contract tests across repository implementations.

### Do Not Create Abstractions Just to Make Testing Easier

Testability is an important design property, but not the sole reason to add an interface. If a pure policy has no multiple implementations and no infrastructure dependencies, passing the policy directly can be simpler. If a service needs to call a database or HTTP, a port is usually worthwhile because it shields the application core from external details.

After the session, check whether each abstraction has one of these clear reasons:

- Isolating an external dependency or an I/O boundary.
- Expressing a business contract that may have multiple implementations.
- Managing resource lifecycle or concurrency.
- Allowing one part to change without leaking technical details into another.
- Improving readability and testability of a meaningful responsibility.

Without a clear reason, consider removing the abstraction or deferring it until the need arises. Good refactoring typically makes design simpler and clearer, not necessarily increasing class counts.

## Evaluating Test Doubles and Dependency Boundaries

Test doubles should be chosen according to the question the test needs to answer:

| Type | Purpose | Typical Question |
| --- | --- | --- |
| Dummy | Fill an unused parameter | Does the component need this object just to instantiate? |
| Stub | Supply deterministic responses | How does the service behave when a dependency returns result X? |
| Spy | Record interactions for later inspection | Which request did the service send to the port? |
| Mock | Set expectations and verify calls | Does this specific interaction belong to the contract? |
| Fake | Working lightweight implementation | Can the use case store and query data through the contract? |

After the session, check whether tests used the right doubles. If a test only needs a `DECLINED` response, a stub is usually enough. If SQL needs verification, an in-memory fake is insufficient; a real database is needed. If external API call order must be verified, a spy/mock may fit, but avoid locking tests onto unimportant internal calls.

A useful question is: "If I change the implementation while preserving observable behavior, will this test stay green?". If a test fails solely from renaming a private method, changing how many times a helper is called, or moving logic between classes, it may be testing structure instead of contract.

## Evaluating Red–Green–Refactor Quality

### Was Red Triggered for the Right Reason?

A Red is valuable when the test is discovered and fails because the expected behavior does not exist yet or is incorrect. Compile errors from typos, missing dependencies, misconfigured JUnit, or an unstarted database are not behavioral evidence. Record the failure type and confirm the cause before moving to Green.

### Was Green Truly Minimal?

The implementation should solve the current example with the smallest reasonable amount of code. If the first cycle produces numerous unnecessary interfaces, factories, configurations, and abstractions, ask whether tests drove the design or the team anticipated speculative needs.

### Did Refactoring Preserve Behavior?

Refactoring changes structure without changing observable outcomes. After every meaningful edit, run relevant tests. If a test fails, determine whether it is a refactoring bug, a test coupled to internal details, or an unagreed behavioral change.

### Did We Stop at the Right Time?

A session does not need to cover every imaginable scenario. Stop when in-scope behavior has sufficient evidence, the test suite is stable, remaining risks are documented, and the next step is clear. Avoid endless expansion merely to increase test counts or generalize design further.

## Reviewing Test Ordering and Remaining Gaps

After the session, build a short map between requirements and tests:

| Rule / Behavior | Protecting Test | Test Layer | Status |
| --- | --- | --- | --- |
| Member at threshold gets 10% | `appliesTenPercentWhenMemberReachesThreshold` | Unit | Done |
| Non-member gets no discount | `givesNoDiscountToNonMemberAtThreshold` | Unit | Done |
| Order below threshold gets no discount | `givesNoDiscountBelowThreshold` | Unit | Done |
| Order above threshold gets discount | `appliesDiscountAboveThreshold` | Unit | Done |
| Negative subtotal is rejected | `rejectsNegativeSubtotal` | Unit | Needs requirement confirmation and addition if in scope |
| Quote is saved via repository | `createsAndStoresDiscountedQuote` | Service / fake | Done |
| JDBC saves and reads properly | Adapter integration test | Integration | Out of session scope |
| API returns right format | UI / contract test | Contract / UI | Out of session scope |

This map prevents the team from concluding "fully tested" merely because all existing tests are green. It shows which behaviors are protected, at which layer, and which gaps remain. Explicitly mark "out of session scope" rather than letting readers mistakenly assume a behavior was verified.

## Evaluating Session Effectiveness with Evidence

There is no need to measure everything. Pick a few signals that help the team improve its workflow:

- **Feedback time:** how long do unit tests take; are any tests unusually slow; does CI interrupt the loop?
- **Red quality:** how many times did tests fail due to right behavior vs. environment or broken tests?
- **Test edit frequency:** did expected values have to change because requirements were unclear or assertions were weak?
- **Design clarity:** after refactoring, are there fewer dependencies, clearer responsibilities, or better names?
- **Stability:** do tests give identical results repeatedly and run order-independently?
- **Diagnostic cost:** when a test fails, can the team quickly pinpoint the cause?
- **Confidence level:** can the team explain which behaviors are protected and which risks remain?

Do not use the number of Red–Green cycles or newly added tests as individual productivity metrics. A session with fewer tests that catches a bug at an important boundary can be more valuable than a session adding many redundant tests.

## 15–20 Minute Retrospective Template

After completing a change, a pair or the whole team can spend a brief period reviewing:

| Suggested Time | Activity | Questions |
| --- | --- | --- |
| 2 min | Restate goal and scope | Which behaviors were completed? Did requirements change mid-session? |
| 4 min | Review test order and Red/Green | Was the first test small and red for the right reason? Which test should have been written earlier? |
| 4 min | Review design decisions | Did abstractions, models, dependencies, and test doubles fit the need? |
| 3 min | Review refactoring quality | Which structural changes improved readability? Which tests are overly coupled to implementation? |
| 3 min | Log gaps and risks | Which behaviors remain unverified? What integration or contract tests are needed? |
| 2 min | Choose next action | What single thing will we try differently in the next session? |

This is a flexible framework, not a mandatory meeting for every minor edit. For a short session, questions can be answered in pull request notes. For high-risk changes or when first adopting TDD, the retrospective can run longer.

## Recording Design Decisions So Others Can Understand

Not every choice needs a dedicated Architecture Decision Record (ADR). For minor decisions, one line in a pull request may suffice. For choices affecting multiple modules or hard to reverse, record context, choice, and consequences.

Short decision record template:

| Field | Content |
| --- | --- |
| Context | Problem or requirement motivating the decision |
| Decision | Approach the team chose to implement |
| Alternatives considered | Other options and why they were not chosen |
| Benefits | What improves or which risk is reduced |
| Costs / consequences | Added complexity, maintenance, or accepted limits |
| Evidence | Tests, logs, benchmarks, or feedback supporting the decision |
| Review trigger | What event would cause the team to revisit |

Example: "Used `MemberDiscountPolicy` directly inside the use case because it is pure logic, currently has a single rule, and needs no runtime swapping. Used a port for the repository because it is I/O. If multiple discount policies become configurable per store or schedule, consider a policy abstraction when the requirement arrives." A note like this explains why an interface exists in one place and not in another.

## Common Mistakes When Evaluating a TDD Session

### Turning the Retrospective into Blame

If discussion focuses on who wrote a broken test or who picked a poor design, members will share real issues less openly. Examine decisions, evidence, tools, and process; describe facts without attributing blame to individuals.

### Evaluating Solely by Test Count or Coverage

Counts and coverage do not tell whether assertions are strong enough. Pick a few plausible faulty edits and ask if tests would catch them; review expected values and boundary cases.

### Rationalizing Decisions After Knowing the Outcome

A design can look obvious after the session concludes even if the team tried several directions initially. Record reasoning at the time of decision and what caused the team to pivot.

### Writing Tests in Implementation-Convenient Order

If the team writes tests only after finishing the logic, tests may mirror how the code currently works rather than requirements. Maintain test-first ordering, Red for the right reason, minimal Green, and refactoring.

### Using Test Execution Order to Hide Shared State

Forcing tests to run in a specific order does not fix the root cause of leaking data. Separate fixtures, build fresh state for every test, and confirm the suite runs independently.

### Adding Abstractions Because a Test Felt Hard Once

Before introducing a new interface or framework, check whether constructor injection, a small fake, or a plain real object can work. Abstractions should guard meaningful boundaries.

### Ignoring Out-of-Scope Risks

Green unit tests do not verify databases, APIs, or production configuration. Explicitly record what was not tested and how it will be verified next.

### Failing to Turn Lessons into Actions

A retrospective has value only when it yields small, actionable experiments. Avoid a long wish list of "shoulds"; pick one or two actions, an owner, and a review time.

## Turning Lessons into Concrete Actions

Each action should specify:

- **Observation:** what happened, and what is the evidence?
- **Impact:** how did it slow work down, increase risk, or cause confusion?
- **Experimental change:** what will the team do differently in the next session?
- **Owner:** who will prepare or track the change?
- **Review point:** when will the team know if the experiment helped?

Example:

| Observation | Action to Try | How to Evaluate |
| --- | --- | --- |
| First test included both logic and database so Red was slow | Start the next session with pure policy tests, then add adapter tests | Compare time to first feedback and diagnostic clarity |
| Two tests shared data and depended on order | Create isolated fixtures inside each test | Run tests individually, as a suite, and in parallel if supported |
| Mock repository verified too many internal calls | Try a fake repository for the use case and keep integration tests for the adapter | Assess whether tests are easier to read and break less during refactoring |
| Business threshold was unclear so expected values had to be revised | Clarify boundary examples with owner before starting | Track how often requirements/tests change mid-session |

Not every action needs to add more tests. Sometimes the best improvement is clarifying requirements, cutting environment startup time, or improving test runner failure messages.

## Team Practice Exercise

Run a 45–60 minute TDD session for a small rule, such as a discount policy, retry limit, or reservation state machine.

1. Pick a behavior with clear acceptance criteria and write two to four input/output examples.
2. Write the first test, run it, and record Red evidence.
3. Implement the minimal code, rerun, and record Green evidence.
4. Rotate test writer and implementer in subsequent cycles if pairing.
5. Add boundary cases, invalid data, and error branches within scope.
6. Refactor one thing with a concrete reason; rerun related tests.
7. If external dependencies exist, choose stubs/fakes for unit tests and identify needed integration tests.
8. Spend 15 minutes evaluating test ordering, design decisions, feedback cost, and remaining risks.
9. Pick at most two improvement actions for the next session.

### Self-Assessment Criteria

| Criterion | Check Question |
| --- | --- |
| Behavior | Do tests express requirements using concrete data? |
| Red | Did tests fail due to missing/wrong behavior rather than environment? |
| Green | Is the implementation small enough and within scope? |
| Refactor | Is structure easier to understand while behavior remains protected? |
| Test order | Did tests progress from small examples to important conditions/risks? |
| Design | Does every abstraction and dependency have a clear reason? |
| Test double | Do doubles fit the questions the tests need to answer? |
| Independence | Can tests run individually and in any order? |
| Evidence | Does the team know which behaviors were tested and which remain open? |
| Learning | Is there a concrete action to improve the next session? |

Do not grade the team by counting checked boxes. Use criteria to guide discussion, cite evidence, and select improvements.

## Practice Roadmap

| Stage | Activity | Signs of Progress |
| --- | --- | --- |
| 1. Session logging | Save test ordering, Red/Green results, and key decisions | Can reconstruct how the team moved from requirements to implementation |
| 2. Evaluate test ordering | Classify happy path, conditions, boundaries, errors, and integration tests | Can explain why tests were written in that order |
| 3. Review design | Revisit responsibilities, abstractions, data types, and dependencies | Can state benefits, costs, and review triggers for each decision |
| 4. Audit test suite | Confirm strong assertions and order-independent tests | Tests fail on wrong behavior and do not leak state |
| 5. Retrospective | Evaluate feedback, diagnostics, and remaining risks | Draws evidence-based conclusions without blaming individuals |
| 6. Track actions | Try one or two improvements in the next session | Knows whether improvements worked or need adjustment |

## Checklist for Concluding a TDD Session

- Behavior and completion scope are clearly described.
- Key tests were observed Red for the right reason before implementation.
- Implementation was kept to the minimum needed in each cycle.
- Refactoring occurred while relevant tests were green and was re-verified afterward.
- Test development ordering is justified by behavior and risk.
- Test suite is independent of execution order and other tests' data.
- Decisions on models, abstractions, dependencies, and test doubles have stated benefits and costs.
- Unit, integration, contract, or end-to-end tests are chosen at appropriate boundaries.
- Unverified gaps and risks are recorded.
- Retrospective produced one or two concrete actions for the next session.

Evaluating a full TDD session helps the team see the connection between requirements, test ordering, design decisions, and feedback quality. By recording Red–Green–Refactor evidence, verifying test independence, examining abstraction costs, and turning lessons into small actions, a team not only finishes a change cleanly but also improves how it approaches future changes.
