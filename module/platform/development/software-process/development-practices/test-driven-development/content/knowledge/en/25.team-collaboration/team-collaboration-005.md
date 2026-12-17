# Recording Red–Green–Refactor Sessions to Reflect on Step Selection

A Test-Driven Development (TDD) session generates many small decisions: choosing which behavior to test first, picking which test layer to use, deciding when a failure is truly Red, writing minimal code for Green, and recognizing when to stop and Refactor. Looking only at the final commit shows what code and tests changed, without showing why the developer chose each step.

Recording Red–Green–Refactor sessions turns those decisions into evidence the whole team can learn from. A good log shows which question was being answered, which test was chosen and why, what the test run revealed, what evidence drove the next choice, and what the team will try improving after the session.

The goal is not to log every keystroke or build an individual surveillance file. Record just enough for a teammate to follow the path from requirement to protected behavior, challenge technical decisions, and continue the work without guessing.

## 1. Why Record a TDD Session?

A TDD session often moves quickly. The author may change direction several times after seeing a test fail, spotting a false assumption, or realizing a test at another layer fits better. Those course corrections are an essential part of design.

A short record helps the team:

- Understand why the first test was chosen.
- Distinguish a meaningful Red from compile, setup, or environment errors.
- See which code was written strictly to achieve Green.
- See the rationale behind the next step rather than adding tests out of habit.
- Recognize when to Refactor and the criteria for preserving behavior.
- Hand off work between teammates or across sessions.
- Spot recurring decision patterns that could improve team workflow.
- Build real examples for onboarding, reviews, and technical coaching.

Records also support post-session reflection: which tests yielded useful information, which were too broad, which assumptions broke, and where the feedback loop can be shortened next time.

## 2. Record Decisions, Not Every Action

A useful TDD log focuses on decision points. There is no need to log every variable rename, every command invocation, or every typed line of code. Record information that changes how the team understands the problem or chooses the next step.

| What to Record | Why It Helps |
|---|---|
| Behavior or rule being clarified | Sets session scope |
| Open questions | Explains why the next test is needed |
| Chosen test and why that layer | Clarifies the feedback strategy |
| Red result and confirmed cause | Proves the test catches the right gap |
| Minimal code reaching Green | Explains the behavioral change |
| Refactoring opportunity and why taken or deferred | Shows design judgment |
| Re-run results after Refactor | Protects behavior |
| Remaining uncertainties | Guides the next step |
| Lessons or experiments for next time | Turns experience into improvement |

No need to record:

- Full terminal history unrelated to decisions.
- Identical passing test runs repeated back-to-back.
- Personal commentary on a teammate's speed or ability.
- Customer data, tokens, passwords, or sensitive content.
- Temporary implementation details that do not affect understanding the session.

If a run failed due to environment issues, note the cause and recovery briefly. If a run changed a technical decision, record the outcome and consequence.

## 3. Structure of a Red–Green–Refactor Session

A session can include one or more small cycles. Each cycle should have a specific behavior and its own evidence.

### Red: Which Question Becomes a Test?

In the Red step, record:

- Expected behavior.
- Initial state and key inputs.
- Chosen test.
- Why a test at that layer is the fastest way to test the assumption.
- Actual output when run against current code.
- Why that result proves the needed behavior is missing.

Confirming the test fails for the right reason is critical. A compile error, database initialization failure, or runner timeout is not automatically a meaningful Red. If a test is red due to a bad fixture, fix the setup before treating it as behavioral evidence.

### Green: What Code Is Minimal?

In the Green step, record:

- The smallest change made.
- Why that change satisfies the test.
- Related tests executed.
- Results after the change.
- Uncovered risks or edge cases.

Green is not a license to add unneeded logic. If the test only requires rejecting invalid quantities, do not build a generalized inventory policy engine.

### Refactor: Which Structure Needs Improvement?

In the Refactor step, record:

- Design smells or duplication observed.
- Chosen structural change.
- Why the change improves clarity, extensibility, or decoupling.
- Which test suite was re-run.
- Evidence that behavior stayed intact.

If no refactoring is needed in that cycle, record "no refactor; current structure is clear enough for this scope" with a brief reason. Do not invent structural edits just to fill all three labels.

## 4. Explicitly Recording Why the Next Step Was Chosen

A key part of reflection is noting why the team chose one step over alternatives. This exposes team reasoning and lets readers evaluate decisions in context.

Examples:

- Chose a unit test first because the rule is pure calculation with no database needed.
- Chose a use-case test because the question lies in the call order of two service ports.
- Used a fake repository because multiple state checks are needed without SQL.
- Used a mock gateway because we must verify an external call does not happen.
- Held off on an acceptance test because high-level flow already has integration coverage and this change only fixes one domain rule.
- Deferred refactoring because there is no evidence yet of duplicated structure or confusing abstraction.
- Paused to clarify requirements because two business examples contradict each other.

You can note an alternative considered and why it was not chosen. Do not list every imaginable option; record only options that genuinely influenced direction.

## 5. Walkthrough Example: Fixing a Stock Reservation Rule

Suppose a ticket requires: reservation quantity must be greater than 0 and not exceed available stock. When rejected, inventory must stay unchanged.

A session might start with the question: "Which behavior is currently unprotected?" The developer inspects the code and notices `reserve` checks whether requested quantity exceeds stock, without blocking negative quantities.

### Cycle 1 — Red: Reproduce Negative Quantity

**Behavior to protect:** reservation requests with quantity less than or equal to 0 must be rejected; available stock remains unchanged.

**Test choice:** unit test on `Inventory` because the rule lives in the domain object and needs no database or network.

**Test added:**

~~~java
@Test
void rejectsNegativeQuantityWithoutChangingAvailableStock() {
    Inventory inventory = new Inventory(10);

    assertThrows(
        IllegalArgumentException.class,
        () -> inventory.reserve(-3)
    );

    assertEquals(10, inventory.available());
}
~~~

**Run result:** test fails because no exception is thrown; available stock rises from 10 to 13.

**Interpretation:** this is a meaningful Red. The test executed the production method and the assertion caught the exact faulty behavior. Not a setup or compile error.

**Reason for choosing this step:** negative quantity is the direct bug condition reported. Blocking it protects the invariant without expanding into transactions or persistence.

### Cycle 1 — Green: Add Guard

The minimal change is validating quantity before subtracting stock:

~~~java
public void reserve(int quantity) {
    if (quantity <= 0) {
        throw new IllegalArgumentException(
            "Quantity must be positive"
        );
    }

    if (quantity > available) {
        throw new InsufficientStockException();
    }

    available -= quantity;
}
~~~

**Run result:** the new test passes. Existing tests for valid reservations and insufficient stock also pass.

**Reason for choosing next step:** the guard handles both 0 and negative numbers. We should confirm the valid boundary to ensure the new condition did not accidentally forbid quantity equal to available.

### Cycle 2 — Red/Green: Confirm Valid Boundary

Additional test:

~~~java
@Test
void canReserveExactlyAllAvailableStock() {
    Inventory inventory = new Inventory(10);

    inventory.reserve(10);

    assertEquals(0, inventory.available());
}
~~~

The test passes immediately under the current guard. This is a boundary contract test, even though it did not produce a Red on the fixed implementation. If the team needs proof that this test distinguishes old and new implementations, they can run it on the pre-fix commit or verify via an isolated test edit in a controlled environment. Do not intentionally break the main working branch just to stage a fake Red.

### Refactor: Does Structure Need Changes?

After two tests, the method remains short and clearly shows check ordering. The team decides not to introduce a new abstraction yet. Reason: only one place owns this rule and no duplication warrants consolidation yet.

**Session outcome:** regression test for negative quantity retained; valid boundary test added; related tests all pass. A possible next step is checking whether other callers pass quantity in the right unit, though that sits outside this change's scope.

## 6. TDD Session Log Template

You can use the following template in a pull request, issue, team doc, or pairing notes. Fill in only relevant sections; not every session needs multiple cycles.

~~~markdown
# TDD Session Log

**Date / session:**
**Participants:**
**Issue / change:**
**Scope:**

## Behavioral Goal
- Behavior to protect:
- Key conditions or examples:
- Open uncertainties:

## Cycle 1

### Red
- Question to answer:
- Chosen test:
- Why this test/layer:
- Actual result:
- Why this is a valid Red:

### Green
- Minimal change:
- Test results:
- Adjacent behaviors checked:

### Refactor
- Structural issue observed:
- Change made or reason not refactored:
- Tests re-run:
- Outcome:

## Cycle 2
- Repeat Red / Green / Refactor if needed.

## Notable Decisions
- Options considered:
- Chosen option:
- Rationale:
- Condition that would trigger revisiting:

## Session Outcome
- New or updated tests:
- Test groups run:
- Results:
- Remaining risks or open questions:

## Reflection
- Which evidence was most useful?
- Which step took too long or yielded too little information?
- Were any assumptions corrected?
- What does the team want to try next time?
~~~

The template is a starting point. For a small bug with one cycle, a short note in the pull request description suffices. For a mob programming session exploring design, you can log multiple cycles and eliminated hypotheses.

## 7. One Line per Key Decision

If the full template is too heavy for daily work, use a decision log format:

| Time | Question | Step Chosen | Evidence | Next Step |
|---|---|---|---|---|
| 09:10 | Does negative quantity alter stock? | Write unit test | Red: stock rose from 10 to 13 | Add guard |
| 09:18 | Does the guard preserve the valid boundary? | Test quantity equal to available | Green: stock becomes 0 | Check adjacent tests |
| 09:25 | Is a new abstraction needed? | Defer refactor | Single rule owner, short code | Keep structure |
| 09:30 | Is the change safe? | Run `Inventory` test class | All pass | Wrap up session |

The table reveals the link between questions, choices, and evidence. It also exposes steps taken without rationale or verification results.

## 8. Recording Options Not Taken

Reflection helps when the team notes a few alternatives that were genuinely weighed. This is not about proving one option always right, but preserving context.

Example:

| Option | Why Considered | Why Not Chosen |
|---|---|---|
| `Inventory` unit test | Pure rule, fast, easy to pinpoint | Chosen |
| Database integration test | Could check persisted inventory | Bug is not in persistence |
| Mock repository | Could control data | No collaborator needed in this test |
| Refactor entire `StockService` | Might reduce future duplication | No evidence yet of needing broad change |

When context shifts, a previously skipped option may become right. For example, if a bug stems from two transactions updating concurrently, a single unit test is insufficient; an integration test with a real database and locking mechanism is then required.

## 9. Recording the Reliability of Red Evidence

Not all test failures carry equal value. Descriptive labels can help:

| Label | Meaning | Example |
|---|---|---|
| Red — behavior | Assertion catches wrong contract outcome | Actual total differs from expected |
| Red — state | Post-operation state is wrong | Order remains `DRAFT` after valid submit |
| Red — interaction | Collaborator called wrongly or omitted | Payment gateway called when stock rejected |
| Red — integration | Real infrastructure fails contract | Migration missing foreign key |
| Test setup failure | Test never reached behavior under test | Fixture fails to construct entity |
| Infrastructure failure | Environment not ready | Database container fails to start |

Only failures reflecting the behavior or contract to change are Red in the TDD sense. Setup and infrastructure failures still matter to note, but should not be treated as proof that a test exposed a code gap.

If a new test fails on multiple assertions, identify which assertion carries the primary signal and clean up setup to reduce noise.

## 10. Recording Test Layer Decisions

A frequent question in TDD is whether to start with a unit test, component test, integration test, or acceptance test. Logs should explain choices based on where the risk boundary sits.

| Situation | Usually Suitable Choice | Rationale to Record |
|---|---|---|
| Pure domain rule | Unit test | Fast feedback, no infrastructure needed |
| Coordinating multiple collaborators | Use-case / component test | Verifies call order and collaboration contract |
| Database constraints or transactions | Integration test | Real database needed to verify |
| Producer/consumer schema | Contract test | Verifies compatibility |
| Cross-system user flow | Selective acceptance / E2E | Verifies user-facing behavior |

Do not write "chose unit test because it's fast" if speed wasn't the main reason. Perhaps the real reason is that this layer isolates the invariant cleanly and diagnoses failures easily. If choosing a slower integration test, note the risk making it necessary.

## 11. Recording Stopping Points Between Green and Refactor

A key skill is knowing when to stop adding tests, when to write code, and when to refactor.

Logs can record:

- What have current tests proven so far?
- Which important cases remain unprotected?
- Does the newly written code contain unnecessary logic?
- Has any duplication or confusing abstraction appeared?
- Would refactoring alter behavior?
- If deferring refactoring, what would trigger revisiting it?

Example:

**Decision:** Do not extract `ReservationPolicy` into an interface yet.

**Rationale:** Currently one simple rule, a single caller, and no policy variants. Extracting an interface now adds structure without solving an observed problem.

**Trigger to revisit:** When multiple warehouse types or differing reservation policies appear.

Recording revisit triggers avoids two extremes: premature refactoring or letting confusing code linger without reason.

## 12. Pair Programming: Recording Shared Thinking

In pair programming, two people rotate driver and navigator roles. Logs should reflect shared decisions, not score who had which idea.

You can note:

- The question the pair is tackling.
- Initial hypothesis.
- Evidence that shifted the hypothesis.
- Reason for choosing a test or design.
- A point of disagreement and how it was tested.
- Technical lesson or team convention discovered.

Example:

**Initial hypothesis:** Bug lives in repository because stock was wrong after saving.

**Evidence:** `Inventory` unit test reproduced the bug before repository was ever called.

**Adjustment:** Shifted investigation to domain guard; no need yet to expand integration tests.

Recording how evidence shifted a hypothesis is far more valuable than noting who guessed right first.

## 13. Mob Programming: Recording Group Decisions

In mob programming, multiple members tackle a problem together. Logs can follow a similar structure to pairing while adding:

- The question agreed on by the group.
- Options discussed.
- Evidence used to select an option.
- Decisions needing team-wide consistency.
- Topics needing follow-up research after the session.

There is no need to transcribe the entire conversation. The note-taker can summarize decisions at key moments. When disagreements arise, record the technical issue and experiment chosen to settle it; avoid attributing positions to individuals.

## 14. Post-Session Reflection Using Specific Questions

Spend a few minutes after a session answering targeted questions:

### On Test Selection

- Did the first test address the most important question?
- Did the test layer match the failure boundary?
- Were more mocks or fakes used than necessary?
- Could a broad test be replaced by smaller, easier-to-diagnose tests?

### On Red and Green

- Was the test red for the missing behavior rather than setup?
- Were expected values independent of the implementation?
- Was the Green code truly minimal?
- Was any logic added without a driving test?

### On Refactoring

- Which concrete design smell was addressed?
- Did refactoring preserve observable behavior?
- Was any new abstraction added without real need?
- Can names, structure, or fixtures improve without adding complexity?

### On Collaboration

- Did members share the same understanding of the contract?
- Which decisions should be shared with other teams?
- Does any lesson belong in coding guidelines or onboarding examples?
- What small change does the team want to try next time?

You do not need to answer every question after every session. Pick two or three tied directly to what just happened.

## 15. Turning Reflection into Testable Improvements

A log has value only when the team uses it to adjust practices or confirm current ones work.

A good improvement action should be small and observable. Examples:

- Add a valid-order fixture builder because multiple tests duplicate setup.
- Use a controllable `Future` instead of sleep in async tests.
- Write a contract test for an event schema that frequently causes integration bugs.
- Add test naming rules to guidelines because new tests are hard to locate.
- Trial running a fast unit subset before the integration suite.
- Add an example showing how to verify unchanged state after a rejected command.

Avoid vague conclusions like "we need better tests." Turn them into concrete actions: "Next session, for callback bugs, the team will create two incomplete `Future`s and complete them in reverse order to test stale responses."

Improvements can be tracked in retrospectives or team issues. Do not create tickets for every observation; track only deliberate changes with clear impact.

## 16. Connecting Logs to Pull Requests and Reviews

You do not need a separate document for every session. Logs can be condensed into the pull request when changes are small enough.

A pull request description might include:

- **Behavior:** what was added or fixed?
- **Regression test:** which test reproduces or protects the behavior?
- **Red evidence:** why did the test fail on old code?
- **Implementation:** what minimal change made the test pass?
- **Refactor:** what structural changes followed Green?
- **Validation:** which test groups ran and with what results?
- **Open questions:** what remains unverified?

Do not dump raw internal logs into the pull request. Keep what reviewers need to evaluate the outcome; detailed session logs can stay in team notes if serving long-term learning.

During review, ask:

- Does the new test accurately reproduce the bug or new behavior?
- Was the red test verified against pre-fix code?
- Are any tests checking unnecessary implementation details?
- Did the Green change exceed scope?
- Did refactoring preserve behavior?
- Do any decisions need documenting because they affect other modules?

## 17. Choosing Detail Level by Session Type

Not every session requires the same logging template.

| Session Type | Appropriate Detail Level |
|---|---|
| Small bugfix, one unit test | Short paragraph in PR: behavior, Red, Green, tests run |
| Adding domain rules | Decision log for main test cycles |
| Large refactoring | Characterization tests, transition steps, and evidence |
| Pair programming | Summary of shared hypotheses, decisions, and lessons |
| Mob programming | Group questions, options, and next actions |
| Flaky test investigation | Environment, seed, ordering, synchronization, and replay steps |
| Cross-service contract change | Contract tests, compatibility choices, and risks |

Detail level should match uncertainty, risk, and how many people need to understand the decision. A long note is not automatically better than a crisp note with clear evidence.

## 18. Protecting Privacy and Creating a Safe Space for Reflection

TDD logs should serve team learning. If used to grade individuals, count Reds, or compare developer speed, people will avoid recording failures and stop sharing hypotheses.

Principles to agree on:

- Record technical decisions and evidence, not individual rankings.
- Treat Red as normal discovery information.
- Never use red-test counts to evaluate personal performance.
- Never record customer data, secrets, or tokens.
- Share notes within appropriate scope and per internal policy.
- Frame disagreements as testable hypotheses.
- Encourage updating logs when initial assumptions turn out wrong.

A TDD session with many Reds is not necessarily inefficient. The team may be exploring a complex domain where each test narrows the design. What deserves evaluation is information quality and steady progress toward right behavior, not fewest cycles.

## 19. Anti-Patterns in TDD Session Logging

**Copying full terminal output.** Readers struggle to find key decisions. Quote only relevant snippets and link full artifacts if needed.

**Recording only the final commit.** No visibility into which tests drove changes. Note a few Red/Green inflection points that shaped direction.

**Logging Red without stating cause.** Fails to separate assertion failures from environment failures. State expected, actual, and confirmed reason.

**Logging Green without listing tests run.** Reviewers cannot tell verification scope. State test groups and outcomes.

**Always writing "Refactor succeeded" when nothing changed.** State explicitly that no refactor occurred and why; do not fabricate edits.

**Turning logs into individual status reports.** Teammates avoid admitting mistakes. Focus on shared decisions and lessons.

**Overly long and repetitive logs.** Logging becomes a burden. Use a brief template and expand only under uncertainty or risk.

**No action step after reflection.** Lessons fail to change habits. Pick one small experiment for the next session.

**Recording choices without evidence.** "This way is better" explains nothing. Cite tests, data, or risks.

## 20. Lightweight Workflow for Logging During a Session

A lightweight workflow you can adopt:

1. **Open session:** note the issue, behavior to change, and biggest question.
2. **Pick first test:** record the test and why that layer.
3. **Observe Red:** record expected, actual, and failure cause.
4. **Choose next step:** record minimal code or next test based on evidence.
5. **Reach Green:** record tests run and outcomes.
6. **Evaluate Refactor:** state design smells and changes or why deferred.
7. **Verify:** re-run necessary tests after refactoring.
8. **Close session:** note open items and one small lesson or action.
9. **Share:** place needed parts into the PR, issue, or team decision log.

~~~mermaid
flowchart TD
    A["Session goal and question"] --> B["Choose test and record rationale"]
    B --> C["Red: record expected, actual, cause"]
    C --> D["Choose minimal change"]
    D --> E["Green: record tests and results"]
    E --> F{"Structural issue worth addressing?"}
    F -- "Yes" --> G["Refactor and re-run tests"]
    F -- "No" --> H["Record reason not refactored"]
    G --> I["Record behavior-preservation evidence"]
    H --> J["Reflect on choices and lessons"]
    I --> J
    J --> K["Pick one testable improvement"]
~~~

## 21. TDD Session Log Checklist

Before closing a session, check:

- [ ] Behavioral goal and scope are clear.
- [ ] The most important question is recorded.
- [ ] Chosen tests have rationale and appropriate layer.
- [ ] Red results include expected, actual, and cause.
- [ ] Setup or environment failures are categorized separately.
- [ ] Green changes are described clearly enough to understand scope.
- [ ] Related tests ran and outcomes are noted.
- [ ] Refactoring or deferring refactoring has a rationale.
- [ ] Behavior was re-verified after refactoring.
- [ ] Key alternatives are noted where helpful.
- [ ] Unresolved questions and remaining risks are stated.
- [ ] At least one concrete reflection note is included.
- [ ] Improvement action, if any, is small and observable.
- [ ] No sensitive data or individual performance judgments appear.
- [ ] Needed summary is placed in the PR, issue, or team notes.

Recording Red–Green–Refactor sessions helps the team understand not just what code changed, but how decisions were reached. Capture questions, chosen tests, Red evidence, Green changes, and refactoring rationale; then reflect on whether the next step was truly guided by evidence. Keep logs short, honest, and focused on shared learning. Used consistently, they sharpen test selection, reduce uninformed loops, and build confidence when changing code.
