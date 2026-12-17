# Introducing TDD to a Team Through Small Pilot Scopes and On-the-Job Coaching

Introducing Test-Driven Development (TDD) to a team is more than asking everyone to write tests before code. The team needs to understand why to change its workflow, pick a scope small enough to practice, have hands-on coaching during real work, and take time to review what works. Imposing a rigid rule across everything at once without prior success stories makes TDD look like ceremony slowing delivery down. Conversely, holding a single theory workshop and expecting habits to stick rarely carries skills into daily work.

A practical approach starts with a clearly bounded pilot, picks a suitable business flow, runs several Red–Green–Refactor cycles together, and supports learners on real changes. After the pilot, the team evaluates feedback, example quality, feedback speed, and technical blockers before deciding how to expand.

In the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, TDD is practiced by specifying behavior with a failing test, writing minimal code to turn it green, and then refactoring. Bringing this practice to a team requires preserving that rhythm while respecting product context, member experience, and existing architecture. The goal is helping the team build meaningful tests and change code more safely, not hitting a formal compliance quota.

## Start from the Team's Problems

Before picking tools or scheduling workshops, identify the problems the team wants to fix. TDD fits well when a team frequently runs into one or more of these situations:

- Business rules have many edge cases and are easily misunderstood.
- Fixing old bugs often breaks behavior elsewhere.
- Members feel unsure whether small edits violate existing contracts.
- Pure logic is mixed with databases, clocks, networks, or UI, making tests hard to write.
- Reviews repeatedly uncover missing scenarios or require authors to explain unclear behavior.
- Refactoring is postponed because the team lacks a reliable test safety net.

Write down a few concrete examples from recent work. For instance, the team may have updated a free-shipping rule while missing the exact threshold value, or altered a retry policy causing an extra attempt past the limit. Concrete problems show the team which part of their work TDD will actually help.

Avoid starting with slogans like "every line of code must be test-first." Instead, phrase the goal around desired outcomes, such as: "For fee calculation rules, the team wants examples below, at, and above the threshold before changing implementation."

## Pick a Small and Observable Pilot Scope

A pilot is a time-boxed, well-bounded experiment where the team learns TDD without overhauling the entire process at once. A good pilot is realistic enough to yield lessons, yet small enough for coaches to stay close and for the team to evaluate results.

Choose a piece of work with these traits:

- Relatively clear business behavior or rules.
- Fast testing without needing many external systems.
- Observable inputs and outputs.
- Someone on the team understands the domain and can answer questions.
- Changes can finish within one or a few short development cycles.
- Before-and-after practices can be compared with concrete evidence.

Good candidates include a fee policy, order state machine, retry error classifier, expiration calculator, or a validator with clear rules. These typically let you start with unit tests and deterministic data.

The following are usually poor fits for a first pilot if the team lacks experience:

- An end-to-end flow spanning multiple services and hard-to-boot environments.
- A large migration or sweeping architectural change.
- Legacy code with no stable way to run tests and nobody who understands current behavior.
- A feature under an urgent deadline with no room for learning support.
- An area with special security or compliance requirements where the team lacks an appropriate test environment.

This is not a ban list. The team can apply TDD to complex areas once it has gained experience, tooling, and proper support.

| Pilot Selection Criterion | Question to Answer |
|---|---|
| Scope | Can we clearly state what is in scope and out of scope for the pilot? |
| Behavior | Are there observable rules or outcomes to write examples for? |
| Feedback | Can tests run fast enough to support multiple cycles? |
| Support | Are a coach and someone who knows the domain available? |
| Risk | Can the team complete or revert to its current workflow without major disruption? |
| Evaluation | Is there evidence showing better behavioral understanding or earlier bug detection? |

## Agree on Learning Goals and Timebox

Before starting, agree on a learning goal and a short duration. For example, a team might choose a two-sprint or three-week pilot applying TDD to one policy and one bounded handler.

Goals should be concrete and observable:

- Members can write a test describing behavior before implementing.
- The team executes several deliberate Red–Green–Refactor cycles.
- Tests cover key boundary values of the pilot rule.
- The team identifies one dependency to decouple for faster testing.
- Members can explain why an assertion protects a contract.
- The team logs blockers and adjusts practices after each review.

Avoid goals like "reach 90% coverage in the pilot" or "every commit must be test-first." Such targets encourage gaming metrics instead of learning how to specify and protect behavior. If tracking coverage, use it as a supplementary signal rather than the sole success criterion.

Record the start date, scope, participants, coach, goals, and review date. A heavy change program is unnecessary; a short page or ticket note is enough.

## Choose Coaches and Clarify Roles

On-the-job coaching works best when learners can ask questions right while writing a test, reading a failure, or refactoring. A coach does not have to be a manager; it can be a developer experienced in TDD, a tech lead, or a teammate who practices it well.

Roles should be clear:

| Role | Responsibility |
|---|---|
| Sponsor | Ensures the pilot has dedicated time and is not judged solely on short-term delivery speed |
| Coach | Models the workflow, asks guiding questions, helps analyze tests, and unblocks issues |
| Practitioner | Writes tests, implements, refactors, and shares learnings |
| Domain Specialist | Clarifies rules, valid examples, and expected outcomes |
| Reviewer | Evaluates protected behavior, test quality, and implementation coupling |

One person can wear multiple hats in a small team. What matters is that test writers receive feedback on both business correctness and testing technique.

Coaches should resist taking over the keyboard to do everything themselves. Ask: "Which behavior needs protection?", "What is the smallest input exposing the rule?", "Why should this test fail?", and "Which assertion proves that?" Questions help learners build mental models they can reuse next time.

## Coaching One Red–Green–Refactor Cycle on Real Work

Suppose the pilot feature is a free-shipping policy where eligible subtotal of 500,000 VND or more waives shipping, and below that the fee is 30,000 VND. The team must first agree on which subtotal counts toward the threshold and the currency unit.

### Red: Describe Behavior First

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class ShippingFeePolicyTest {
    @Test
    void chargesStandardFeeBelowFreeShippingThreshold() {
        ShippingFeePolicy policy = new ShippingFeePolicy();

        long feeVnd = policy.feeFor(499_999L);

        assertEquals(30_000L, feeVnd);
    }
}
~~~

Run the test and confirm it fails because the class or behavior does not exist yet. If it fails due to missing dependencies, misconfiguration, or unexpected compile errors, that is not a meaningful Red signal yet. The coach should help the team distinguish expected failures from environment issues.

### Green: Implement Just Enough

~~~java
public final class ShippingFeePolicy {
    public long feeFor(long eligibleSubtotalVnd) {
        return eligibleSubtotalVnd >= 500_000L ? 0L : 30_000L;
    }
}
~~~

Re-run the test and confirm it passes. There is no need to design a generic policy framework or add speculative abstractions up front.

### Refactor: Improve Structure While Green

The team can clarify parameter names, extract thresholds into constants, or introduce a money type if the domain warrants it. After each edit, re-run tests to confirm behavior remains unchanged.

### Expand with the Next Examples

~~~java
@Test
void providesFreeShippingAtThreshold() {
    ShippingFeePolicy policy = new ShippingFeePolicy();

    assertEquals(0L, policy.feeFor(500_000L));
}

@Test
void providesFreeShippingAboveThreshold() {
    ShippingFeePolicy policy = new ShippingFeePolicy();

    assertEquals(0L, policy.feeFor(500_001L));
}
~~~

The coach can ask learners to predict which test will fail if `>=` were changed to `>`. That question shows why testing right at the threshold matters far more than merely inflating test count.

## Using Pairing to Transfer Skills on the Job

Pair programming is an effective way to learn TDD because the writer and observer communicate continuously. During a session:

- **Driver** operates the keyboard and writes tests or code.
- **Navigator** tracks behavior, asks questions, looks ahead to the next example, and reminds the pair to keep the Red–Green–Refactor cadence.
- Both swap roles after a short interval or after each TDD cycle.

Early on, 10–15 minute swaps can help, though without turning timers into rigid law. Swap often enough so both practice.

The coach should let learners write most of the code. When a step looks unclear, pause and ask about inputs, outputs, or why a test is green. If the coach constantly gives answers and types for them, the ticket gets done but the skill fails to spread.

Pairing is especially helpful when:

- Someone writes tests before code for the first time.
- The team decouples a dependency to test pure logic.
- A failing test is confusing or contains too many assertions.
- Naming and data conventions need alignment.
- An experienced member wants to demonstrate safe refactoring.

## Running Short Practice Sessions and TDD Dojos

Alongside real work, the team can hold short practice sessions on small problems such as fee calculation, password validation, time-range classification, or cart pricing. A TDD dojo lets participants focus on cadence without feature delivery pressure.

A 45–60 minute session can follow:

1. 5 minutes: introduce rules and business examples.
2. 10 minutes: write the first test together and observe Red.
3. 15 minutes: implement Green and refactor.
4. 10 minutes: swap driver/navigator and add boundary cases.
5. 10 minutes: discuss which tests protect behavior well and what still feels hard.

Each dojo should focus on one skill at a time. For instance, one session covers boundary values; another covers test doubles or test refactoring. Avoid cramming every JUnit annotation and every kind of test double into one session.

A successful dojo is not measured by lines of code or who finishes first. Evaluate whether participants understand why tests went red, why implementation was minimal, and which refactorings preserved behavior.

## Integrating TDD into Daily Reviews and Workflow

Once members have practiced, gently bring TDD questions into code reviews. Reviewers can ask:

- What behavior does this test describe?
- Are there examples at critical boundaries?
- Do assertions verify contract outcomes?
- Can tests run independently with fast feedback?
- Can logic be invoked directly without waiting on schedulers or external services?
- Did refactoring preserve behavior protected by tests?

Do not require every test to share the exact same structure or assertion count. A short test with one solid assertion can outperform a sprawling test covering multiple behaviors. Focus on clarity and bug-catching value.

The team can add a lightweight workflow habit: when a ticket alters behavior, the author notes which test describes the new behavior or fixed bug. This encourages clarifying requirements before coding without adding heavy forms.

## Handling Legacy Code and Hard-to-Test Areas

Not every part of the codebase supports immediate TDD. Legacy code may rely heavily on singletons, databases, file systems, system clocks, or external APIs. In a pilot, pick a narrow path and write characterization tests to capture current behavior before refactoring.

A cautious sequence:

1. Identify externally observable inputs and outcomes.
2. Write characterization tests for existing behavior, even imperfect behavior that must be understood first.
3. Run tests to confirm they reflect the current system accurately.
4. Decouple one boundary dependency, such as injecting `Clock` or `Repository` via constructor.
5. Write new tests for the rule being changed.
6. Refactor in small steps and re-run tests.

If an area cannot be tested without booting the entire system, record that as an architectural obstacle. Avoid forcing TDD by mocking every internal class; that binds tests tightly to current structure and makes refactoring harder.

## Preparing the Environment for Fast Feedback

TDD relies on short test loops. If each run takes minutes, developers naturally skip running tests after small edits. Before the pilot, check:

- Unit tests can run individually by class or package.
- IDEs and build tools recognize the JUnit engine properly.
- Tests avoid external services when tested behavior does not depend on them.
- Test data is deterministic and contains no production data.
- Clocks, randomness, and schedulers are controllable where needed.
- CI runs the same test suite and gives clear failure reports.
- Tests do not depend on execution order or shared state.

If integration tests are slow, separate them into dedicated tasks or suites per project setup. Do not discard needed integration tests; keep unit tests fast for the TDD loop and run integration tests at suitable pipeline stages.

## Evaluating the Pilot with Evidence and Feedback

At the end of the pilot, review both technical outcomes and day-to-day experience. Useful signals include:

| Signal | How to Observe | Evaluation Question |
|---|---|---|
| Requirement clarity | Inspect tests and review discussions | Did examples clarify rules before implementation? |
| Early bug detection | Review bugs caught by tests during work | Were discrepancies caught before integration? |
| Test quality | Review data, assertions, and independence | Do tests protect behavior or couple to implementation details? |
| Feedback speed | Time commonly run test groups | Is the Red–Green cadence fast enough to sustain? |
| Refactorability | Inspect a structural change covered by tests | Is the team more confident improving design? |
| Participation | Gather feedback from practitioners and reviewers | Who needs more coaching or better tooling? |
| Coordination cost | Note pairing/review time and blockers | Does on-the-job support fit workload capacity? |

Do not judge solely by production bug counts during a short pilot; that number is affected by change size and many external factors. Combine quantitative evidence with concrete examples and participant feedback.

### Retrospective Questions

- What helped writing tests first feel more natural?
- Which step of Red–Green–Refactor was most often skipped?
- Were any tests hard to read or overly coupled to implementation?
- Which part of the codebase slowed feedback down?
- Did coaching arrive at the right moments?
- Which conventions or tools need adjusting before the next pilot?
- Was any missing or misunderstood behavior discovered thanks to writing tests first?

Record at most a few improvement actions with owners and review dates. A long list without follow-through rarely changes anything.

## Sample Three-Week Pilot Plan

The following plan is only an example for teams to adapt to their sprints and schedule:

| Timeframe | Activities | Expected Outcomes |
|---|---|---|
| Pre-pilot | Select policy/handler, agree on goals, ready test runner and coach | Scope, examples, and environment ready |
| Week 1 | Pair on a small behavior; coach models one Red–Green–Refactor cycle | Members practice one full cycle |
| Week 2 | Members rotate driver/navigator on real changes; review tests alongside production code | TDD applied to regular work |
| Week 3 | Members work independently with coach support as needed; gather evidence and feedback | Assess autonomy and remaining obstacles |
| End of Week 3 | Retrospective; decide to continue, adjust, or expand | Decision grounded in pilot learnings |

There is no need to force every ticket during those three weeks through TDD. Choose changes fitting the pilot scope and note why unsuitable ones were excluded.

## Expanding After the Pilot

Expand only once the team has success examples, understands the costs, and has ways to support newcomers. Scale incrementally:

1. Add another component or feature with traits similar to the pilot.
2. Pair experienced practitioners with newcomers for a few sessions.
3. Share sample tests and lessons in brief technical syncs.
4. Add review questions that protect behavior and test independence.
5. Monitor feedback speed and infrastructure bottlenecks.
6. Revisit conventions periodically and drop parts no longer helping.

Do not announce an organization-wide switch to TDD on a single date. Teams can progress at different paces depending on product type, risk, and current capacity. The shared goal is spreading principles and lessons, not imposing identical mechanics on every context.

## Common Obstacles and How to Support Them

| Obstacle | Likely Cause | How to Support |
|---|---|---|
| "Writing tests first slows us down" | Unfamiliar with small examples or heavy test setup | Start with one small behavior and make unit tests fast |
| Not knowing what first test to write | Vague requirements or component with too many responsibilities | Clarify one input/output example with a domain specialist |
| Tests check only internal details | Hard-to-observe design or confusing mocks with contracts | Ask about public outcomes; use real domain objects where suitable |
| Tests fail due to environment | Database, network, clock, or shared data dependencies | Decouple adapters; use test doubles or deterministic integration setups |
| Refactoring breaks tests | Tests tightly bound to structure or internal call order | Shift assertions to contract behavior and outcomes |
| Newcomers hesitate to ask | Lack of psychological safety in pairing or judgmental reviews | Coach models asking questions and treats failures as learning |
| Pilot runs out of time | Delivery work crowds out learning time | Limit scope, allocate explicit time, and secure sponsor backing |
| Team chases coverage | Quotas used instead of quality | Evaluate examples, assertions, and defect-catching strength |

When facing pushback, ask what makes it hard for practitioners to apply. Often the root issue is not attitude, but slow builds, hard-to-isolate code, or missing domain input. Improving working conditions works better than telling everyone to try harder.

## Mistakes When Introducing TDD to a Team

- **Mandating across everything at once:** the team lacks experience and support. Start with a small pilot and expand based on evidence.
- **Holding only a one-off training:** learners lack feedback on real code. Combine dojos with pairing and on-the-job reviews.
- **Measuring success by coverage or test count:** drives weak tests and quota-chasing. Look at protected behaviors, bugs caught, and team feedback.
- **Coach taking over the work:** learners never build muscle memory. Rotate roles and keep learners at the keyboard.
- **Picking an overly complex scope:** time goes into infrastructure instead of learning TDD. Pick a policy or handler with fast feedback.
- **Requiring test-first for every change:** ignores risk and task type. Use judgment and explain exceptions.
- **Over-mocking to isolate code:** tests lock implementation structure and block refactoring. Separate responsibilities, use fakes at boundaries, and test behavior.
- **Ignoring test execution time:** slow feedback loops make TDD unsustainable. Invest in test runners and unit/integration separation.
- **Skipping retrospectives:** the team repeats the same obstacles. Capture lessons and assign a couple of owned improvements.
- **Turning conventions into rigid laws:** members focus on formatting over behavior. Keep shared principles and allow reasoned exceptions.

## Pilot Preparation and Evaluation Checklist

- [ ] The team identified concrete problems TDD should help solve.
- [ ] Pilot scope is small, bounded, and completable within the chosen timebox.
- [ ] Behavior is observable and a domain specialist is involved.
- [ ] A coach is available for pairing and on-the-job feedback.
- [ ] Members understand the Red–Green–Refactor cadence and have sample tests.
- [ ] Unit tests run fast, stably, and individually.
- [ ] Pilot goals emphasize skill, example quality, and feedback, not just coverage.
- [ ] Driver/navigator roles rotate so everyone practices.
- [ ] Code reviews ask about behavior, data, and assertions.
- [ ] The team logs technical blockers and participant feedback.
- [ ] A retrospective is held with a few concrete improvement actions.
- [ ] Expansion decisions rely on evidence and available coaching capacity.

## Conclusion

Introducing TDD to a team works best when starting with a small scope, choosing rapidly testable behavior, and providing on-the-job coaching during real work. Pairing, dojos, behavior-focused reviews, and retrospectives turn techniques from theory into daily habits. Evaluate the pilot through example quality, bug-catching capability, feedback speed, and team experience rather than relying on a single metric. Once the team sees the benefits, recognizes blockers, and supports newcomers, expand step by step so TDD becomes a sustainable collaborative capability.
