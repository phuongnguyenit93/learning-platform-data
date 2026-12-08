# Engineering Practice: The TDD Loop and Its Relationship to Code Design

A team is building a workshop registration feature. Per requirements, if a session still has seats available, a learner can be confirmed; if full, the system must reject instead of recording an extra registration. A programmer immediately implements multiple processing layers, adds several conditions, and writes tests at the end. When the Product Owner clarifies the zero-capacity case, invalid count data, and two people registering at the same time, the team has to edit multiple places. Bugs appear at the data layer even though individual checks are all "green."

**Test-Driven Development (TDD)** helps teams approach change in small loops: **write a meaningful failing test – write just enough code for the test to pass – improve design without changing behavior**. The power of TDD is not merely having more tests. Forcing behavior to be described from the perspective of the code's caller before implementation produces feedback on **class responsibilities, dependency boundaries, APIs, cohesion, and changeability**.

TDD does not replace understanding requirements, integration testing, security, or validating user value. Nor does it automatically produce good architecture if the test author only checks implementation details. This lesson helps explain **the TDD loop and the mechanisms through which it shapes code design**, accompanied by Java/JUnit examples and a concrete product scenario.

The lesson belongs to the **AGILE_DEVELOPMENT** module, where learners combine Agile principles with user stories, backlogs, Scrum, Kanban, XP, and workflow metrics to deliver software incrementally, receive early feedback, and improve continuously. TDD is an engineering practice, closely associated with Extreme Programming (XP), that enables product feedback loops grounded in sufficiently trustworthy software quality.

## 1. Learning Objectives

After studying this lesson, you can:

1. Explain what **TDD** is and why the **Red – Green – Refactor** cycle is more meaningful than "writing tests after coding is done."
2. Distinguish **a test failing for the right reason**, a test unable to run due to environment issues, and a test failing due to an unrelated error.
3. Carry out a small TDD sequence in Java and JUnit 5 from the first behavior to boundary cases.
4. Explain why the Refactor step can improve **cohesion, coupling, naming, boundaries, and readability** while preserving observable behavior.
5. Use test signals to identify hard-to-test designs, rigid dependencies, hidden state, and ambiguous APIs.
6. Know when to use **test doubles**, dependency injection, simulated clocks, unit tests, integration tests, or acceptance tests.
7. Identify TDD's limitations regarding data concurrency, real UIs, security, performance, and product value.
8. Combine TDD with refinement, Definition of Done, continuous integration, pairing, and Agile feedback loops.
9. Analyze anti-patterns such as tests overly coupled to implementation, slow/flaky tests, and refactoring turned into feature additions.
10. Design a TDD exercise with evaluation criteria for both behavior and code design.

## 2. What Is TDD: A Way of Designing with Fast Feedback

### 2.1. Practical Definition

**Test-Driven Development** is a development approach in which a programmer typically **picks a very small behavior not yet satisfied by the system**, writes an automated test describing that behavior, observes the test fail for the expected reason, implements enough to make it pass, and then improves the code while tests continue to pass.

The core cycle:

~~~mermaid
flowchart LR
    A[Pick a small behavior] --> B[RED: write a test that fails for the right reason]
    B --> C[GREEN: write minimal code so the test passes]
    C --> D[REFACTOR: improve design, preserve behavior]
    D --> E[Run related tests]
    E --> A
~~~

This is a **very short feedback loop at the technical level**, which can happen many times during a coding session. It differs from the feedback loops of a Sprint Review or user trials, though they complement each other.

TDD answers a very concrete question: **"If this code must satisfy the stated behavior, what is the closest automated evidence, and what design satisfies it simply?"**

### 2.2. Why Are Tests Written First?

When writing a test first, the developer temporarily steps into the role of **the caller of the API** for the code about to be created. Design questions emerge early:

- What name should invoke this behavior?
- Which inputs and outputs does the caller need to know?
- How are error cases represented?
- Must an entire external system be constructed just to check this small rule?
- Is the class taking on too many responsibilities?
- Which conditions are invariants of the business domain?
- Which dependencies must be supplied from outside so the behavior can be controlled?

A class whose API is awkward to call in a test is usually **also hard to use, hard to understand, or hard to change** in application code. However, testability is not the sole criterion of good design: correctness, security, performance, operability, and fit with the business domain must still be weighed.

### 2.3. How TDD Differs from "Test After"

| Approach | Typical Sequence | Strengths | Risks to Control |
| --- | --- | --- | --- |
| **TDD** | Red test → green code → refactor, small iterations | Feedback before implementation; API and responsibilities considered early | Misfocused tests can still lead to poor design |
| **Test after implementation** | Write code → write tests to confirm | Can suit exploratory code or existing applications | Easy to merely re-verify what was coded instead of required behavior |
| **Manual testing only** | Implement → try through UI/users | Explores UX and hard-to-automate bugs | Hard to repeat fast, easy to miss regressions |
| **Developing without test feedback** | Implement lots of code then check at end of cycle | Can feel fast initially | Risk of accumulated bugs and late rework |

TDD does not prove that "test first" outperforms "test after" in every situation. Value lies in **a short, accurate, and sufficiently reliable verification loop**, and in using feedback to improve design.

### 2.4. At What Level Does TDD Operate?

In practice there are multiple scopes:
- **Unit-level TDD:** drives a small rule, a single class, or a group of collaborating objects.
- **Outside-in TDD:** starts from behavior across system boundaries, using high-level tests to guide building internal units.
- **Acceptance-test-driven development (ATDD):** the team aligns on acceptance criteria before implementation, usually involving business, testing, and development together.

This lesson focuses on **unit-level TDD and its impact on design**, while explaining how it connects to tests at higher levels.

## 3. Understanding the Three Steps Properly: Red – Green – Refactor

### 3.1. Red: The New Test Must Fail for the Right Reason

**Red** is when you write a test describing something the system **cannot yet do**, then run it to confirm a meaningful failure signal.

For example, suppose we want a rule answering "is a seat available to confirm?":
- The test provides the confirmed count and capacity.
- The expected result is **confirmable** when confirmed count is less than capacity.
- Initially, the implementation lacks this behavior, so the test fails.

**Do not treat every red signal as a successful Red step.** If the test fails to compile because of a mistyped class name, fails to run due to missing config, or fails from an unrelated data-connection drop, it has not verified the business requirement you intended to test.

A good Red step:
1. Has a test name expressing the behavior.
2. Has small, easy-to-understand inputs.
3. Has a clear expected outcome.
4. Fails for the **expected reason**.
5. Does not depend unpredictably on wall-clock time, network, or execution order.

### 3.2. Green: Write Just Enough to Satisfy the Test

In **Green**, the task is to **make the new test and related tests pass** with the simplest reasonable change.

Do not preemptively add classes, options, strategies, or data tables that have no current need. If comparing capacity is all that is needed right now, a simple condition may suffice.

**Green does not mean writing sloppy code or intentionally skipping security.** It is a reminder not to prematurely solve ten hypothetical problems without evidence; essential business constraints and DoD must still be respected.

### 3.3. Refactor: Improve Structure, Do Not Change Behavior

Once tests are green, inspect the code:
- Does the method name accurately state its intent?
- Are there duplicated expressions?
- Does the business rule live in the right class?
- Are there too many conditions inside one function?
- Are there dependencies making tests or callers awkward?
- Is there a step that makes structure clearer **without changing observable results**?

**Refactoring** means changing structure while preserving behavior. If during a "refactor" step you add a new policy, change the API in a business-meaningful way, or alter how error cases are handled, you have **changed behavior**; that requires a new test and an explicit Red–Green cycle.

### 3.4. Why Not Skip Refactor?

If you only repeat Red–Green, code can accumulate:
- Duplicated conditions.
- Ambiguous variable names.
- Large functions holding multiple responsibilities.
- Rigid dependencies added just to "get tests passing."
- Overlapping tests tied to the same implementation details.

**Refactor is what connects TDD to code design.** Having regression tests gives the team more confidence to simplify structure step by step, though incomplete tests do not guarantee every change is safe.

### 3.5. How Small Should One Cycle Be?

A good cycle is small enough that **when a test turns red you know what you just changed**, and when refactoring you know which behavior must be preserved. It might be:
- One new return value.
- One boundary case.
- One valid error type.
- One state-transition rule.
- One dependency that needs introducing via an interface.
- One duplicated block given a clear name.

There is no TDD rule saying each cycle must last exactly one minute or change a single line of code. The larger the cycle, **the harder it is to isolate a failure signal**; adjust according to complexity and the team's learning capacity.

## 4. Java/JUnit Practice: Building a Seat-Availability Rule with TDD

Our running example is **SeatAvailabilityPolicy**, an object deciding whether one more person can be confirmed for a workshop based on **confirmed count** and **capacity**. Initially we deliberately test only the pure rule, without handling database or concurrency concerns.

**Illustrative assumptions:** confirmed count and capacity are both non-negative integers; confirmed count must not exceed capacity. Inputs violating these invariants are considered invalid.

### 4.1. Cycle 1 – Red: Allow When Seats Remain

Write a JUnit 5 test:

~~~java
import static org.junit.jupiter.api.Assertions.assertTrue;
import org.junit.jupiter.api.Test;

class SeatAvailabilityPolicyTest {

    @Test
    void allowsConfirmationWhenOneSeatRemains() {
        SeatAvailabilityPolicy policy = new SeatAvailabilityPolicy();

        boolean allowed = policy.canConfirm(9, 10);

        assertTrue(allowed);
    }
}
~~~

To make the test **compile and fail for the right reason**, create a minimal class with the required API without yet implementing the behavior:

~~~java
public final class SeatAvailabilityPolicy {

    public boolean canConfirm(int confirmed, int capacity) {
        return false;
    }
}
~~~

When running the test, the expected outcome is **failure with actual = false and expected = true**. This is a meaningful Red step: the test pinpoints the missing behavior rather than an environment error.

### 4.2. Cycle 1 – Green: Implement Just Enough

Replace the method with:

~~~java
public boolean canConfirm(int confirmed, int capacity) {
    return confirmed < capacity;
}
~~~

The new test passes with inputs 9 and 10. There is no need yet to create a repository, event bus, notification class, or HTTP layer because **the rule under test does not need them yet**.

Now we must ask: does a single test protect critical boundaries? Not yet.

### 4.3. Cycle 2 – Constraint on Invalid Inputs

The team determines negative inputs are bad data and must be explicitly caught, rather than returning a business result as if the data were normal.

Add a test:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

@Test
void rejectsNegativeConfirmedCount() {
    SeatAvailabilityPolicy policy = new SeatAvailabilityPolicy();

    assertThrows(
        IllegalArgumentException.class,
        () -> policy.canConfirm(-1, 10)
    );
}
~~~

At this point, the previous Green code returns **true** because -1 is less than 10, so the test fails for the right reason: input validation is not yet implemented.

Implement the check:

~~~java
public boolean canConfirm(int confirmed, int capacity) {
    if (confirmed < 0 || capacity < 0) {
        throw new IllegalArgumentException("Seat counts must be nonnegative");
    }
    return confirmed < capacity;
}
~~~

Rerun both tests. Both must pass before changing the design further.

### 4.4. Cycle 3 – Invariant Not to Exceed Capacity

A state with **11 confirmed attendees in a workshop of capacity 10** is invalid data per the illustrative rule. Add:

~~~java
@Test
void rejectsConfirmedCountGreaterThanCapacity() {
    SeatAvailabilityPolicy policy = new SeatAvailabilityPolicy();

    assertThrows(
        IllegalArgumentException.class,
        () -> policy.canConfirm(11, 10)
    );
}
~~~

Before fixing, the code merely returns false, so the test is red. Add the **confirmed > capacity** check to make it green.

Another useful boundary test is:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;

@Test
void refusesConfirmationWhenWorkshopIsFull() {
    SeatAvailabilityPolicy policy = new SeatAvailabilityPolicy();

    assertFalse(policy.canConfirm(10, 10));
}
~~~

This case may **already pass** with the current implementation. It still has value as documentation and a regression test, though it is **not a new Red step driving a missing feature**. Practitioners should not force an already-correct test to turn red by breaking code; pick an unsupported rule for the next cycle.

### 4.5. Refactor: Name the Invariant Clearly

Once tests are green, if conditions grow long or are reused in appropriate spots, input validation can be extracted into a short method:

~~~java
public final class SeatAvailabilityPolicy {

    public boolean canConfirm(int confirmed, int capacity) {
        validateCounts(confirmed, capacity);
        return confirmed < capacity;
    }

    private void validateCounts(int confirmed, int capacity) {
        if (confirmed < 0 || capacity < 0 || confirmed > capacity) {
            throw new IllegalArgumentException("Invalid seat counts");
        }
    }
}
~~~

In this step we **only changed structure** relative to the prior state with equivalent conditions, adding no business rules. Rerunning all related tests must remain green.

**Extracting a method does not always improve design.** If the new name adds no meaning or creates too many forwarding methods, keeping the original simple code may be better.

### 4.6. Step Table of the TDD Sequence

| Cycle | New Behavior | Test at Red | Code at Green | Design Observation |
| --- | --- | --- | --- | --- |
| 1 | Allow when seats remain | 9/10 must be true | Compare confirmed and capacity | Pure rule object, small API |
| 2 | Negative data is invalid | -1/10 must throw error | Check negative values | Input rules must be explicit |
| 3 | Exceeding capacity state is invalid | 11/10 must throw error | Check invariant | Domain invariant expressed |
| Regression | Refuse when full | 10/10 must be false, may already pass | No change needed | Test clearly records boundary case |
| Refactor | Preserve behavior | Suite currently green | Name/extract validateCounts | Design improved under test verification |

The tests above **do not prove correctness in a multithreaded or multi-request environment**. That belongs to another system boundary discussed later.

## 5. Through Which Mechanisms Does TDD Influence Code Design?

### 5.1. Designing from the Caller's Perspective

Writing tests first makes the programmer ask **what API a user of this class will need**. If the story is simply checking seat availability, an API like:

~~~java
boolean canConfirm(int confirmed, int capacity)
~~~

is easier to understand than an API requiring you first to instantiate a controller, configure HTTP, connect to a database, and wire multiple services just to ask a business question.

Not every behavior can be reduced to a pure function. Yet starting from usage needs can reveal **which logic does not need to know about storage or communication mechanisms**.

### 5.2. Cohesion: A Clearer Reason to Change

**Cohesion** describes how tightly the responsibilities within a component serve a single purpose. If one class simultaneously:
- Checks capacity.
- Signs an SMS contract.
- Sends emails.
- Logs HTTP traffic.
- Queries the database.
- Formats UI content.

then every business or integration change can bloat that class, dragging along excessive tests and dependencies.

With TDD, a small test for the capacity policy prompts the question: "Do I need all those other responsibilities just to verify this?" If not, separating **business rules** from **wiring and presentation mechanisms** clarifies responsibilities.

### 5.3. Coupling: Easier-to-Change Dependency Boundaries

**Coupling** reflects how strongly one component depends on the details of another. If testing the seat policy requires connecting to a real email server or database, dependencies probably need rethinking.

You can separate:
- **Pure policy** operating on passed-in data.
- **Orchestration service** calling repositories and executing business workflows.
- **Gateway** sending notifications.
- **Adapter** implementing communication with a database or external provider.

The goal is not reducing all coupling to zero; components **must collaborate** to create value. Reduce **unnecessary dependence on hard-to-control details**, while keeping domain-meaningful boundaries.

### 5.4. Naming Is Part of Design

Tests like:

~~~text
test1()
checkValue()
processAll()
~~~

do not state behaviors or rules. Names like:

~~~text
allowsConfirmationWhenSeatRemains()
refusesConfirmationWhenFull()
rejectsNegativeConfirmedCount()
~~~

act as a small specification.

Production code names should stay consistent with business language: **confirmed count**, **capacity**, **pending request**, **confirmed registration**. Avoid abstract terms when the business domain already has clearer phrasing.

### 5.5. The Refactor Step as Emergent Design from Feedback

In TDD, design can **emerge gradually** from understood requirements and concrete tests, often called *emergent design*. This does not mean "no upfront design." The team still considers architecture, security, data quality, and dependencies; it simply avoids locking down overly detailed structures for unknown needs.

A typical progression:
1. Write a test for a clear user behavior.
2. Implement a simple, sufficient structure.
3. Notice duplication or dependencies that just appeared.
4. Refactor when there is evidence the code needs redesign.
5. Run tests to ensure behavior is preserved.
6. Repeat with the next business case.

**TDD provides opportunities for design feedback**, not an automatic generator of optimal design.

## 6. Avoiding Premature Design and Too-Late Design

### 6.1. Premature Design: Abstractions for a Nonexistent Future

If, just to check seat availability, a team immediately builds:
- Twenty strategies for workshop types that do not exist yet.
- An abstract factory just to instantiate one policy.
- An event bus system for comparing two integers.
- A repository interface even though input data is already passed in.
- Dozens of mock tests asserting every call.

those structures can increase reading and modification costs without reducing current risk. **Simple design** encourages structures simple enough **to satisfy known real needs**.

### 6.2. Too-Late Design: "If It Runs, We're Done"

The opposite extreme is leaving every rule inside one huge function even when:
- Many branches are duplicated across handlers.
- Every change breaks unrelated areas.
- Nobody knows which condition represents a business rule.
- Tests require booting many systems outside the scope under verification.

Those are signs to refactor purposefully. **Do not rewrite everything**; pick frequently changing or risky sections, add protective tests, and improve step by step.

### 6.3. Triangulation: Adding Examples to Avoid False Generalization

When only the "9/10 confirmed" test exists, a cheating implementation like **return true** also makes the test green. A second test "10/10 refused" forces the code to handle an additional condition. A third test "-1/10 rejected or throws per contract" clarifies invariants.

Adding meaningful examples helps distinguish **a genuinely general rule** from an implementation fitted to one data point.

However, do not create endless tests with arbitrary numbers that add no insight. Prioritize **equivalence partitioning, boundary values, states, and rules**.

### 6.4. Do Not "Code to the Test" Regardless of Purpose

A test can be wrong:
- Misunderstanding "submitted request" as "confirmed seat."
- Assuming negative numbers are valid even when the domain forbids them.
- Requiring an email send when the Product Owner only asked to show status.
- Ignoring access permissions for other users' data.

When discovering a wrong test, **fix the specification and the test** after business discussion. Never keep a semantically wrong test just because "the test was written first" and force incorrect code to match it.

## 7. TDD Exposes Testability and Dependency Issues

### 7.1. A Hard-to-Test Example: Calling the System Clock Directly

Suppose we need to decide when to send a workshop reminder. If code calls the real clock in multiple places, tests depend on execution time and can fail around midnight rollovers.

Illustrative logic example:

~~~java
public final class ReminderPolicy {

    public boolean shouldRemindNow(java.time.Instant dueAt) {
        return !java.time.Instant.now().isBefore(dueAt);
    }
}
~~~

A test running at any time **cannot directly control current time**. Simply sleeping a few seconds to wait for the deadline makes tests both slow and unstable.

### 7.2. Redesigning to Receive the Dependency Externally

Inject **Clock** into the constructor:

~~~java
import java.time.Clock;
import java.time.Instant;

public final class ReminderPolicy {
    private final Clock clock;

    public ReminderPolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean shouldRemindNow(Instant dueAt) {
        return !Instant.now(clock).isBefore(dueAt);
    }
}
~~~

Tests can use a fixed clock:

~~~java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

class ReminderPolicyTest {

    private final Clock clock = Clock.fixed(
        Instant.parse("2026-04-10T09:00:00Z"),
        ZoneOffset.UTC
    );

    @Test
    void doesNotRemindBeforeDueTime() {
        ReminderPolicy policy = new ReminderPolicy(clock);

        boolean result = policy.shouldRemindNow(
            Instant.parse("2026-04-10T09:01:00Z")
        );

        assertFalse(result);
    }

    @Test
    void RemindsWhenDueTimeHasArrived() {
        ReminderPolicy policy = new ReminderPolicy(clock);

        boolean result = policy.shouldRemindNow(
            Instant.parse("2026-04-10T09:00:00Z")
        );

        assertTrue(result);
    }
}
~~~

Using **Clock.fixed** makes the test repeatable. The class is also solely responsible for **deciding when**, without being forced to send emails or access the network itself.

Yet dependency injection carries cost: extra constructor parameters, configuration, and sometimes extra structure. For a completely pure function that can accept **now** directly, passing the value may be even simpler. Choose the right boundary rather than injecting everything solely for "testability."

### 7.3. Dependency Injection Is a Means, Not an End

If a class directly instantiates:
- Database connections.
- HTTP clients.
- File readers.
- System clocks.
- Notification gateways.

tests can become hard to isolate, slow, or environment-dependent.

**Dependency injection** allows supplying dependencies externally. **Interfaces** can help decouple behavioral contracts from details, yet not every class needs an interface. Writing an interface for a pure function without replaceable dependencies can merely overcomplicate the architecture.

### 7.4. Choosing Test Doubles Based on Test Goal

| Test Double / Technique | How It Works | When Useful | Risks |
| --- | --- | --- | --- |
| **Stub** | Returns prepared data | Testing logic when a dependency yields a specific state | Responses may differ from reality |
| **Fake** | Simplified working implementation, e.g., in-memory store | Testing multi-step flows without real services | Can mask transaction, data, or concurrency bugs |
| **Spy** | Records interactions that occurred | When a call itself is a meaningful outcome, e.g., sending one notice | Easy to create tests overly sensitive to call counts |
| **Mock** | Configures and verifies interaction expectations | External boundaries with critical contracts | Tests become brittle during internal refactoring |
| **Fixed real values** | Data objects, Clock.fixed, simple collections | Keeps tests realistic, fast, low-setup | Does not capture external integration |

Do not mock addition or every method in a class just to hit "100% dependency injection." Prioritize **verifying observable outcomes** and use test doubles at boundaries that genuinely need control.

## 8. Good Design Is Not Just Unit Testability: Key Limits of TDD

### 8.1. Pure Rules Differ from Concurrent Transactions

In the SeatAvailabilityPolicy example, two requests may read **confirmed = 9, capacity = 10** nearly concurrently, both receive **true**, and then both record confirmations. Unit tests verify the comparison properly, yet **cannot protect atomic data updates**.

A system design requires:
- The business invariant of not exceeding capacity.
- Concurrency control at the storage layer or appropriate transaction mechanism.
- Retry/idempotency and transient-error handling when needed.
- Integration or concurrency tests matching the real storage mechanism.
- Observability and state handling when operations are rejected.

**No number of pure unit tests can prove all concurrency properties of a real system.**

### 8.2. Illustrative Integration Test Scenarios

~~~gherkin
Feature: Do not confirm beyond workshop capacity

  Scenario: Two learners compete for the last seat
    Given a workshop with capacity 10
    And 9 registrations are already confirmed
    When two valid confirmation requests are processed nearly concurrently
    Then total confirmed registrations do not exceed 10
    And each request receives a result consistent with persisted data

  Scenario: Resending the same request due to network failure
    Given a request that was already processed successfully
    When the user resends the same request identifier
    Then the system does not create two confirmations for the same request
~~~

These scenarios are **illustrative specifications**. Implementation and testing must suit the actual database, transaction model, and business rules; you cannot simply spawn two threads with arbitrary timing and conclude all race conditions are verified.

### 8.3. Different Test Layers Answer Different Questions

| Layer | Primary Question | Workshop Example | What Remains Open |
| --- | --- | --- | --- |
| **Unit test** | Does one rule or object respond properly to inputs? | canConfirm(9,10) is true | Whether real transactions preserve invariants |
| **Component/service test** | Do multiple components collaborate across a boundary? | RegistrationService calls repository and returns decision | Whether production config is right |
| **Integration test** | Do real database, queue, or APIs work together? | Two concurrent registrations do not exceed capacity | Whether users understand the outcome |
| **Acceptance/E2E test** | Do user flows and business policies meet requirements? | Learner submits, sees status, and sees only their own data | Real UX across varied contexts |
| **Security/performance/resilience** | Are non-functional constraints and failure cases protected? | Permissions, load, timeouts, retries, recovery | Cannot guarantee absolute zero defects |
| **User research/experiment** | Does the product create real user value? | Do learners ask about status less often? | Causal inference needs proper study design |

TDD focuses on the development feedback loop. A trustworthy quality strategy requires **multiple complementary forms of evidence**, not using a coverage percentage as a zero-bug guarantee.

### 8.4. TDD Does Not Replace Reviews and Architectural Design

A passing unit test suite does not prove:
- APIs match cross-team contracts.
- Data access is secured in deployment.
- The system meets target performance.
- It can recover from incidents.
- Users understand status messages or receive value.
- Architecture is not locked into hard-to-reverse choices.

Therefore, combine informed reviews, risk assessment, appropriate testing, and post-delivery product observation.

## 9. Good Tests Check Behavior, Not Freeze Every Implementation Detail

### 9.1. Behavior Tests Are More Stable Than Line-by-Line Tests

A strong test asks: "When the workshop is full, is confirmation rejected?" A brittle test asks: "Was private method calculateAvailableSeats called exactly three times in this order?" even when call order is not part of the object's contract.

If refactoring changes internal structure while preserving behavior, **behavior tests remain green**. Tests overly coupled to details turn red in droves even when features are unchanged, raising the cost of design changes.

### 9.2. When Should Interactions Be Tested?

Some interactions **are themselves part of the contract**:
- Do not send two notifications for the same event.
- Do not call the payment gateway if confirmation fails.
- Ensure audit logging is requested at a mandatory boundary.
- Do not persist data if access permission is denied.

In those cases, spies/mocks verifying interactions can fit well. Yet verify **the meaning of the interaction**, not every internal method call just because a test framework allows it.

### 9.3. Structuring Tests with Given – When – Then or Arrange – Act – Assert

~~~text
Given / Arrange:
  Workshop has one seat left, valid data.

When / Act:
  Learner requests confirmation.

Then / Assert:
  Rule permits or system saves one valid confirmation.
  Capacity is not exceeded, others' data is not exposed.
~~~

A good test includes enough data for readers to understand **why it failed** without chasing dozens of shared variables.

### 9.4. Signs Tests Are Blocking Refactoring

- Renaming a private method turns many tests red even though API/behavior is unchanged.
- Tests set up excessive mocks for a simple calculation.
- Tests assert incidental logging details rather than business results.
- Tests sleep arbitrarily to wait for network/time.
- One test checks dozens of behaviors, making failures hard to localize.
- Tests pass only when run in a specific order.
- Developers routinely disable a test "because we know it's flaky."

When seeing these signs, the team should **refactor the tests too**: trim setup, clarify names, control dependencies, split cases by behavior, and use appropriate test layers.

### 9.5. Coverage Is Not a Measure of Good Design

**Code coverage** shows how much code ran during tests according to a tool; it **does not show whether assertions are right for the business**. A test invoking a method without checking results still increases coverage.

Do not chase 100% coverage with low-value tests. Prioritize **risks and critical behaviors**, boundary cases, errors, security, and historical regressions.

## 10. Refactoring from Test Signals: Responsibility Boundaries Example

### 10.1. Starting from a Service Doing Too Much

Suppose one class handles:
1. Checking seat availability.
2. Recording confirmation.
3. Sending email.
4. Formatting messages.
5. Logging and HTTP responses.

A test for the capacity policy has to initialize the repository and email gateway. This can be a **coupling signal**: business logic depends on unnecessary details.

### 10.2. Finding Boundaries Split by Behavior

A possible structure:

~~~text
RegistrationController
        |
        v
RegistrationService  ----------> RegistrationRepository
        |
        +-----------------------> NotificationGateway
        |
        v
SeatAvailabilityPolicy
~~~

Meaning:
- **Policy** computes decisions from known data.
- **Service** coordinates rules, transactions, and outcomes.
- **Repository** handles reads/writes under storage contracts.
- **Gateway** dispatches notifications based on confirmed outcomes.
- **Controller** handles the HTTP boundary and data mapping.

This is only **one design option**, not a rule that every project needs all five layers. In particular, data concurrency protection must be designed at the transaction/write boundary; a pure policy must never be treated as the sole locking mechanism.

### 10.3. Unit Tests Guide Service Contract Design

A test might express the intent:

> "When the repository reports that booking the last seat was rejected by an atomic update, the service returns Full and does not request sending a success confirmation."

At this level, the repository can be replaced by a fake/stub to test **how the service reacts to outcomes**; yet an **integration test with a real repository** is required to verify the atomic update mechanism honors the contract.

This shows TDD motivating **clear responsibility boundaries**, rather than creating a web of interfaces merely to mock every method.

### 10.4. Not Every Design Change Originates from Tests

Decisions on data structures, security, scalability, or cross-system communication require dedicated evidence. Tests can express observable constraints and protect refactoring, yet **cannot by themselves decide** whether a distributed architecture is necessary.

Combine:
- Current use cases.
- Safety and operational constraints.
- Likely future changes.
- Cost of abstractions.
- Measurability and verifiability.
- Feedback from Developers, operators, and stakeholders.

## 11. TDD Beyond Pure Rules: Outside-In and Acceptance Criteria

### 11.1. Starting from a User Story with Clear Benefit

Illustrative user story:

> **As a learner** registering for a workshop, I want to know whether my request was received or my seat is confirmed, **so that** I do not have to message organizers after submitting.

This story raises **product value** questions. Acceptance criteria and Product Owner discussions clarify which statuses exist and when each may be shown.

### 11.2. Acceptance Tests Clarify Behavior at the Boundary

~~~gherkin
Feature: Workshop registration status

  Scenario: Seat not yet confirmed
    Given the learner submitted a valid request
    And the coordinator has not yet approved
    When the learner views their registration
    Then the status is "Pending confirmation"
    And the system does not claim a seat is successfully reserved

  Scenario: Successfully confirmed
    Given the request has been validly confirmed
    When the learner views their registration
    Then the status is "Confirmed"

  Scenario: Cannot access another person's registration
    Given a user without permission to view registration X
    When the user accesses registration X
    Then the system does not expose X's private data
~~~

These scenarios **do not replace unit-level TDD**; they clarify what the system must do from a user perspective. Developers can then use small TDD loops to build status-mapping rules, authorization, and orchestration behavior.

### 11.3. How Outside-In Differs from Inside-Out

| Approach | Starting Point | Potential Advantage | Risk |
| --- | --- | --- | --- |
| **Inside-out** | A clear core rule, then wire into system | Small, fast start with few dependencies | Building core APIs misaligned with user flow without context |
| **Outside-in** | Behavior across an external boundary, driving internal design | Keeps focus on outcomes the caller needs | High-level tests can be slow; requires managing fakes and contracts |
| **Intentional hybrid** | Acceptance criteria define target; unit TDD builds parts | Balances product needs with technical feedback | Must clarify what each test layer proves |

No single order fits every problem. Small, clear rules can go inside-out; multi-component service flows may benefit from acceptance tests leading the way.

### 11.4. BDD, ATDD, and TDD Are Related but Distinct

- **TDD** is the development cycle driven by failing tests, green code, and refactoring.
- **BDD (Behavior-Driven Development)** emphasizes describing behavior in shared business-understandable terms, using examples to clarify expectations.
- **ATDD** emphasizes collaboration to define acceptance criteria and checks before implementation.
- **Gherkin** is one notation for writing scenarios; **having Gherkin does not automatically mean effective BDD**.
- **Unit testing** is a test type; **having unit tests does not mean TDD was practiced**.

The right connection: the team understands user goals, aligns on business examples together, and uses TDD to implement small changes with fast feedback.

## 12. TDD in Legacy Code: Starting from Existing Behavior

### 12.1. Without Tests, Editing Code Can Be Very Risky

An old class has many special cases, sparse documentation, and hidden logic. Rewriting it directly for "clean code" without understanding current behavior can break an important business exception.

Safe practice usually looks like:
1. Select the exact part that needs to change.
2. Observe current behavior using verifiable data and examples.
3. Create **characterization tests** capturing existing behavior.
4. Identify which parts are correct behavior to keep and which are bugs to change.
5. Pick a Red–Green cycle for the new behavior.
6. Refactor step by step under test protection.

### 12.2. Characterization Tests Do Not Legitimize Every Bug

A characterization test protects **current behavior** so you know whether refactoring changed anything. If business-incorrect behavior is discovered:
- Clarify desired behavior with the responsible person.
- Write a test describing the right outcome.
- Accept the corresponding red test.
- Fix the code in a TDD cycle.
- Update or remove tests describing the old buggy behavior.

Do not keep buggy code merely because old tests are green.

### 12.3. Creating Test *Seams* Without Rewriting Everything

If an old class directly instantiates an HTTP client, you can:
- Extract the service call behind a clear boundary.
- Preserve behavior in the first refactoring step.
- Add tests protecting important rules.
- Then inject the dependency for fast, controlled testing.
- Protect further with integration tests against a real service or suitable environment.

Each step needs a clear scope and check signal. There is no need to "do pure TDD" by deleting all old code and rewriting from scratch.

### 12.4. When Should You Use a Spike?

A **spike** is a focused, timeboxed exploratory activity aimed at reducing technical uncertainty. For example, the team may not know which mechanism the database supports to protect concurrent updates. They can test a small sample to answer the question before designing the service.

A spike does not replace product completion standards. When turning exploratory code into production code, harden design, tests, and appropriate quality; do not assume a prototype is a production solution.

## 13. TDD, CI, and a Sustainable Pace of Change

### 13.1. TDD Needs Reliable and Sufficiently Fast Feedback

If one Red–Green cycle takes 20 minutes because it boots the entire system, Developers struggle to maintain a small-rule cadence. If tests sometimes pass and sometimes fail due to unstable timing, the signal loses value.

A unit test suite supporting TDD should:
- Run **fast enough to run frequently**.
- Produce **repeatable** results.
- Be independent of execution order.
- Set up clear data without polluting shared environments.
- Focus on important behaviors.
- When failing, help isolate the root cause.

Not every system test must run in milliseconds. Tier feedback loops: fast unit tests constantly; integration and E2E at appropriate points, especially before release.

### 13.2. Continuous Integration Extends Feedback

**Continuous integration (CI)** encourages integrating changes frequently and running automated checks, catching conflicts between changes early.

Example sequence:
1. Run several Red–Green–Refactor cycles locally.
2. Run related unit tests, then the appropriate check suite.
3. Integrate small changes into the shared branch per team policy.
4. Pipeline runs build, unit, and relevant integration/quality checks.
5. If the pipeline turns red, prioritize investigating and restoring trustworthiness.
6. After meeting DoD and operational conditions, produce a deliverable Increment.

Do not treat "green CI" as the sole proof of quality: a pipeline only checks what it was designed and configured to check.

### 13.3. Refactor Alongside Tests, Do Not Wait for a "Cleanup Sprint"

With protective tests, Developers can rename, extract methods, reduce duplication, and improve structure right while working on a story. Larger improvements still weigh risk and priority, yet refactoring need not be piled into a special end-of-project phase.

**Keeping code changeable is continuous work.** If every design improvement is deferred, each subsequent story can cost more than the previous one despite similar functionality.

### 13.4. TDD and Sustainable Pace

TDD may **increase initial cost** in an unfamiliar code area, yet is expected to bring:
- Defect detection close to when code is written.
- Reduced rework at the end of a cycle.
- Safer support for design changes.
- Living behavioral documentation.
- Helping newcomers understand testable rules.

These benefits must be **observed in real context**. Do not promise TDD automatically boosts velocity or eliminates production bugs completely.

## 14. TDD in Scrum, Kanban, and XP: The Right Place for a Practice

### 14.1. Scrum: A Technique Supporting Definition of Done

Scrum does not mandate TDD. Scrum defines accountabilities, events, artifacts, and commitments; Developers are accountable for creating an **Increment that meets the Definition of Done**.

TDD can help a Scrum Team:
- Clarify a Product Backlog item case during refinement.
- Create small slices aligned with the Sprint Goal.
- Maintain continuous verification during the Sprint instead of bunching at the end.
- Perform refactoring protected by tests.
- Present at Sprint Review an Increment meeting standards, not an unintegrated demo.
- Use Retrospective to check whether technical practices reduced bugs or wait time.

**Do not substitute test count for the Sprint Goal.** Tests and code are means; the product must deliver valuable outcomes for users.

### 14.2. Kanban: Seeing Impact on Workflow

Kanban helps teams define workflow, control WIP, and observe **cycle time, work item age, and throughput**. TDD can affect these metrics in two directions:
- **Early phase:** work items may take slightly more time to build tests and safe design.
- **Over multiple cycles:** less defect rework, smoother reviews/integration, and better predictability when practiced well.

To evaluate fairly, keep the **Definition of Workflow** and item mix relatively consistent. Do not redefine Finished from "merged" to "met DoD" and blame TDD for increased cycle time.

### 14.3. XP: One Part of a Reinforcing Practice Set

In XP, TDD usually goes alongside:
- **Pair programming:** two people jointly express tests, challenge assumptions, and share understanding.
- **Simple design:** implement enough to solve the current problem.
- **Refactoring:** improve structure regularly under test protection.
- **Continuous integration:** detect defects when changes combine.
- **Collective ownership:** anyone can improve code areas per shared standards.
- **Small releases:** deliver software in small slices, receive fast feedback.
- **Sustainable pace:** avoid relying on firefighting and extended late nights.

Applying TDD alone while skipping CI, reviews, integration tests, or user story clarification can limit its benefits. Look at **the synergy among practices**, not just their names.

## 15. Complete Scenario: From Backlog to Feedback-Driven Code Design

### 15.1. Context

A Scrum Team develops a workshop application. The Product Goal is for learners to self-register and receive clear outcomes, while coordinators never confirm beyond seat capacity.

The Product Backlog contains:
- WS-11: submit registration request.
- WS-12: display "pending" and "confirmed" statuses.
- WS-13: prevent confirming beyond capacity.
- WS-14: send result notifications via a value-validated channel.

The team selects the WS-13 slice because duplicate confirmations directly harm user trust and data integrity. Notifications can follow once confirmation rules stabilize.

### 15.2. Clarifying Behavior Before Coding

The Product Owner and Developers confirm:
1. **One remaining seat** can be confirmed for at most one request.
2. Invalid requests must not be recorded as confirmations.
3. When no seats remain, users see an accurate status; never say "seat secured."
4. Registration data can only be viewed by authorized people.
5. When connections drop or retry, the system must not generate two confirmations for one valid request.

The team distinguishes **pure rules** from **system conditions**:
- Unit TDD for capacity comparisons and input checks.
- Integration tests for concurrent transactions and storage.
- Acceptance tests for user outcomes and messaging.
- Security checks for access-permission boundaries.

### 15.3. A Concrete TDD Slice

~~~text
Step 1: RED
Test "when 9/10 seats are confirmed, one seat remains".
Test fails for the right reason.

Step 2: GREEN
Write minimal comparison condition.
Related test suite passes.

Step 3: RED
Test negative counts must be rejected.
Test fails because code does not verify invariant yet.

Step 4: GREEN
Add input validation without expanding functionality beyond need.

Step 5: REFACTOR
Name validateCounts, remove duplicate expressions, keep API clear.
Rerun all related tests.

Step 6: INTEGRATION
Design transaction not confirming beyond capacity.
Test two concurrent requests against real storage.

Step 7: PRODUCT QUALITY
Verify displayed statuses, access permissions, and retries.
Check against Definition of Done before considering the Increment complete.
~~~

**Key point:** TDD does not require checking only via unit tests. A useful slice needs **accumulated evidence across different risk boundaries**.

### 15.4. How Was the Design Adjusted?

Before doing TDD, Developers planned to put everything into RegistrationController. While writing tests, they realized capacity checks were hard to run if HTTP, database, and email had to be spun up.

The team chose to:
- Extract the capacity policy into a pure **domain policy**.
- Let the application service coordinate operations under contracts.
- Delegate concurrency protection to an appropriate **data/transaction mechanism** verified with integration tests.
- Separate notifications from capacity decisions, sending only after state is consistently confirmed.
- Keep the Controller as a presentation boundary rather than holding all business conditions.

This decision stemmed from **testability, domain responsibilities, and system risks**, not merely a desire to "have many layers."

### 15.5. Verifying the Practice's Impact

After several cycles, the team can observe:
- Seat-confirmation defects in test environments and production.
- Cycle time of comparable user stories.
- Rework frequency after review or release.
- Pipeline feedback time and stability.
- Percentage of learners accurately understanding registration outcomes.
- Code areas dependent on a single individual.

**Useful data requires context:** if the team simultaneously raised the DoD or took on harder stories, cycle time may shift even while practices are improving. Do not attribute all fluctuations directly to TDD.

### 15.6. Retrospective Discussion Example

> "In this Sprint, unit tests clarified capacity rules well, yet the concurrency bug was only caught by integration tests. Next Sprint, we will flag items with data invariants early and build concurrency integration tests into our workflow. We will check whether similar bugs are caught before review/release."

That is a verifiable improvement action, unlike claiming "TDD solved everything."

## 16. Common Mistakes and How to Fix Them

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Writing all code first, adding tests later, and calling it TDD | Loses pre-implementation design feedback | Practice writing one red test for the right reason before each new behavior |
| Red caused by unrelated setup or config error | Unclear which behavior is missing | Make test compile/run, verify expected failure |
| Writing too many tests before reaching Green | Slow feedback, hard to pinpoint missteps | Pick one small case, get green, then continue |
| Reaching Green via complex architecture beyond need | Wasted effort, tighter coupling, lower readability | Implement simply enough to satisfy test and quality |
| Skipping Refactor in every cycle | Accumulates duplication, bad names, vague responsibilities | Inspect improvement opportunities while tests are green |
| Using Refactor to silently add new behavior | Hard to tell which change introduced bugs | Separate behavior changes into a Red–Green cycle |
| Unit tests tied to private method call order | Tests break on design changes despite unchanged behavior | Prioritize contracts and observable results |
| Mocking every dependency including simple calculations | Complex tests, hard to maintain | Use test doubles only at boundaries needing control |
| Using only unit tests for concurrency issues | Misses transaction/race-condition bugs | Add integration/concurrency tests on suitable systems |
| Thinking 100% coverage means zero bugs | Misses assertion quality, security, and usability | Select tests by risk, include required verification layers |
| Using real time and sleep in unit tests | Slow, flaky, or time-zone-dependent tests | Use Clock.fixed or controllable time values |
| Tests dependent on run order and shared data | Non-reproducible outcomes | Isolate fixtures, clean up state, verify independence |
| Not checking red after writing/editing a test | Test may fail to actually verify new behavior | Run and observe failure before implementing |
| Judging programmers solely by test counts | Encourages superficial tests, drops quality | Evaluate team outcomes and valuable behaviors |
| Writing premature abstractions because "TDD needs interfaces" | Unnecessary architectural complexity | Separate only when responsibility boundaries or real change needs exist |
| Ignoring acceptance criteria and Product Goal | Green tests for wrong-need behavior | Discuss business examples and verify outcomes after delivery |
| Disabling flaky tests so CI stays green | Creates false confidence and missed regressions | Investigate root cause, quarantine unstable tests under control |
| Starting on legacy code with a full rewrite | Breaks poorly understood behavior | Add characterization tests and improve incrementally |
| Assuming TDD automatically boosts productivity | Unrealistic expectations causing pressure to skip tests | Measure flow, quality, and outcomes in proper context |

## 17. Practice Exercise: An Explainable TDD Sequence

### 17.1. Context

A team develops a workshop registration service. Basic policy:

- If confirmed seats are fewer than capacity, additional confirmation may be considered.
- If full, reject.
- Negative counts or confirmed counts greater than capacity are invalid data.
- A real request must have concurrency control so confirmations never exceed capacity.

You will implement **SeatAvailabilityPolicy** using Java/JUnit 5 and analyze how tests influence design. You do not need a full API or email system in this initial exercise.

### 17.2. Task A – Write the First Red Cycle (10 minutes)

1. Write a test named **allowsConfirmationWhenOneSeatRemains** with data 9/10.
2. Create a class and method with a simple signature so the test compiles.
3. Make the test fail with **false instead of true**.
4. Explain why this is an expected behavioral failure, not a JUnit configuration error.
5. Write minimal code and rerun.

**Guided answer:** signature can be boolean canConfirm(int confirmed, int capacity); test needs assertTrue for 9 and 10. A stub returning false produces a meaningful Red; Green returns confirmed < capacity in the initial example.

### 17.3. Task B – Boundary Cases and Invariants (15 minutes)

Add scenarios:

| Input | Desired Behavior |
| --- | --- |
| confirmed = 9, capacity = 10 | true |
| confirmed = 10, capacity = 10 | false |
| confirmed = 0, capacity = 0 | false |
| confirmed = -1, capacity = 10 | IllegalArgumentException |
| confirmed = 1, capacity = -1 | IllegalArgumentException |
| confirmed = 11, capacity = 10 | IllegalArgumentException |

Requirements:
1. Choose which scenario is **currently failing** to drive the next Red cycle.
2. Write the test and run it before editing code.
3. Make it green with the minimal change.
4. Check whether tests overlap pointlessly.
5. Clearly state why confirmed > capacity is treated as a data invariant.

**Hint:** a new test that already passes because existing code happens to handle it can still be kept for regression. Do not break code just to make a test red; look for missing behavior instead. Invariants must be agreed with the business rather than imposed silently.

### 17.4. Task C – Refactor While Preserving Behavior (15 minutes)

Suppose the function contains several conditions. Do the following:
- Rename variables meaningfully.
- Decide whether a private **validateCounts** method is needed.
- Remove helpful duplication.
- **Do not change** the public signature without need.
- Rerun all tests after each small edit.
- Write one sentence explaining **why the new structure is easier to understand**.

**Criterion:** not just "tests green," but being able to point out that what changed was **design**, not business logic.

### 17.5. Task D – Making Time Testable (15 minutes)

A ReminderPolicy class must answer "is it time to remind yet?".

1. Explain why calling Instant.now() directly in multiple tests can cause flakiness.
2. Write a test using Clock.fixed set one minute before the deadline.
3. Write a test at the exact deadline instant.
4. Implement a constructor accepting Clock or a method accepting now per reasonable design.
5. Analyze the complexity cost of dependency injection.
6. Separate **deciding when** from **sending notifications over the network**.

**Hint:** at 09:00 UTC, a 09:01 deadline has not arrived; a 09:00 deadline has arrived per the illustrative rule. Real rules must align on time zones and how many times reminders send.

### 17.6. Task E – State Unit Test Limitations (15 minutes)

Suppose two requests concurrently read confirmed = 9 and capacity = 10.

Answer:
1. Why does canConfirm returning true for both requests fail to guarantee final data correctness?
2. Which boundary must protect the atomic update invariant?
3. Propose **one integration test** against a suitable real database for two requests competing for the last seat.
4. When a request is rejected, what must the status returned to the user reflect?
5. Where must authorization to view registration data be checked?
6. Why do these tests complement, rather than invalidate, unit-level TDD?

**Hint:** integer-comparing unit tests alone cannot create an atomic transaction. Updates must be designed and tested against real data mechanisms; exact mechanisms depend on infrastructure.

### 17.7. Task F – Choosing Behavior-Focused Tests (10 minutes)

Two proposals exist:
- **Test X:** "canConfirm(9,10) returns true."
- **Test Y:** "private method validateCounts is called exactly once."

Explain:
1. Which test is generally more durable during refactoring?
2. When is a specific interaction a contract worth testing?
3. Why does high coverage not replace concurrency tests?
4. If Test Y fails while API outcomes remain unchanged, what would you re-examine?

### 17.8. Task G – Planning Team Learning and Improvement (15 minutes)

Design an experiment spanning **two Sprints or an equivalent Kanban period**:
- Pick a small, error-prone code area suitable for trying TDD.
- Gather baselines on defects, rework, completion time, and modifiability.
- Start from behavioral tests, practice Red–Green–Refactor.
- Arrange pairing to support newcomers when needed.
- Add checks to CI at appropriate layers.
- Record constraints: story types, capacity changes, initial time cost of writing new tests.
- Review results and decide whether to keep, adjust, or expand the practice.

**Avoid targeting only higher test counts or higher velocity.** Measure whether the team delivers useful features with lower risk and less rework.

### 17.9. Self-Assessment Rubric

| Criterion | Not Yet Met | Met | Strong |
| --- | --- | --- | --- |
| **TDD cycle** | Writes tests only after coding or skips running Red | Red for right reason, minimal Green, Refactor | Picks small cycles and explains design signals at each cycle |
| **Test quality** | Tests depend on implementation details or are flaky | Clear behavioral tests, repeatable, includes boundary cases | Picks right test layers, mock boundaries, and test data |
| **Code design** | Splits classes purely by habit | Clear APIs, cohesive responsibilities, reasonable dependencies | Balances simplicity with real change and verified refactoring |
| **Technical limits** | Assumes unit tests prove everything | Recognizes concurrency, database, permissions, and users | Builds complementary test strategy and risk-based priorities |
| **Agile & quality** | Uses test count as KPI | Connects DoD, CI, and user story value | Reads flow–quality–outcome in context and improves via data |

## 18. Practice Templates

### 18.1. Red – Green – Refactor Cycle Sheet

~~~text
Small behavior to add:
Related user story / user problem:
New test and test name:
Given data:
When action:
Then result:
At Red, test fails because:
Minimal Green code:
Related tests executed:
What to Refactor:
Evidence behavior is unchanged:
Risks not tested at this layer:
What the next cycle needs to learn:
~~~

### 18.2. Testability and Code Design Identification Sheet

~~~text
Object under test:
Primary responsibility:
API the caller truly needs:
Existing dependencies:
Which dependencies are external details:
Which objects are easy to test with pure data:
Is dependency injection / an interface needed, and why:
Any hidden state or system time:
Any duplicate code or ambiguous naming:
Which tests are coupled to implementation:
One small refactoring to try:
What must stay unchanged per contract:
~~~

### 18.3. Boundary Limits and Test Strategy Checklist Sheet

~~~text
Business rule to protect:
What unit tests are checking:
What component/service tests need:
What integration tests need:
What concurrency / transaction / retry cases need verification:
Permissions and data requiring protection:
Acceptance criteria from user perspective:
Definition of Done conditions:
What unit tests cannot prove:
Who must review risks and inspection points:
~~~

### 18.4. Post-TDD Experiment Review Template

~~~text
Code area and work type:
Why try TDD here:
Baseline and data limitations:
Number of cycles or behavioral cases executed:
Design points clarified:
Dependencies reduced or increased:
Defects / rework / delivery time observed:
CI quality and test reliability:
What benefit users received:
What remains inconclusive:
Decision: continue / adjust / expand / stop experiment:
Next review milestone:
~~~

Templates should only be used when they help the team **learn and make decisions**, not to create extra paperwork for every few lines of code.

## 19. Checklist Before Considering a TDD and Design Cycle Complete

**Red – Green – Refactor:**

- [ ] A small, useful behavior is identified and properly understood from requirements.
- [ ] New test is written before the required implementation.
- [ ] Red test **fails for the right reason**, not merely setup or environment errors.
- [ ] Green uses a simple implementation sufficient for the new behavior.
- [ ] Prior tests still pass after Green.
- [ ] Refactor improves structure only, without sneaking in behavior changes.
- [ ] Tests are rerun after refactoring to protect behavior.
- [ ] When a test already passes, the team does not break code artificially, choosing a missing new behavior instead.

**Design quality:**

- [ ] API is easy to understand from the caller's perspective.
- [ ] Object/method names reflect business language.
- [ ] Each component has a sufficiently clear responsibility; avoid mixing core business and unnecessary external details.
- [ ] Dependencies cross appropriate boundaries when valuable, without creating ceremonial interfaces.
- [ ] Tests favor observable results over locking down private structure.
- [ ] No abstractions built for unsubstantiated future needs.
- [ ] Small refactorings are supported by tests; tests are also refactored when hard to read.

**Limits and integration:**

- [ ] Unit tests are not treated as complete proof for transactions or concurrency.
- [ ] Integration tests exist when data, network, or inter-component contracts matter.
- [ ] Access permissions, personal data, error cases, and retries are evaluated by risk.
- [ ] Tests do not depend uncontrollably on wall-clock time or shared state.
- [ ] Important tests are included in CI and pipeline signals are trustworthy.
- [ ] Acceptance criteria and Definition of Done are distinguished and jointly satisfied in scope.
- [ ] Useful Increments are verified with users; green tests do not equal achieving the Product Goal.
- [ ] Improvement is evaluated via flow, quality, and product outcomes, not just test count or coverage.

**Conclusion:** TDD is most useful when practiced as **a feedback loop for both behavior and code design**. **Red** clarifies what is missing; **Green** produces simple behavior; **Refactor** turns testing confidence into opportunities to reduce duplication, improve boundaries, and keep code changeable. Combined with integration tests, CI, pairing, Definition of Done, and user feedback, TDD supports Agile's aim: **delivering valuable software in small steps, catching deviations early, and sustaining adaptability without compromising quality**.
