# Distinguishing the Goals and Scope of TDD, BDD, and ATDD

> **Focus:** TDD (Test-Driven Development), BDD (Behavior-Driven Development), and ATDD (Acceptance Test-Driven Development) all support developing software based on early feedback, yet they do not center on the same decision. **TDD** asks: "How do we design and implement this code behavior accurately?". **ATDD** asks: "Which examples prove the feature satisfies agreed acceptance conditions?". **BDD** asks: "Do stakeholders understand the same business behavior, including boundary cases and descriptive language?". The three approaches can reinforce each other; they are not mutually exclusive choices.

## 1. Learning Objectives

After this lesson, you can:

1. Clearly distinguish the **purpose, scope, inputs, outputs, and participants** of TDD, BDD, and ATDD.
2. Explain TDD's **Red–Green–Refactor** loop and the **Discovery–Formulation–Automation** loop commonly used when presenting BDD.
3. Align on **acceptance examples** before writing code per ATDD without assuming every test must run through a browser.
4. Write user stories, acceptance criteria, and Given–When–Then scenarios for a flow covering success, failure, and uncertain states.
5. Describe a TDD cycle in Java/JUnit 5 and define boundaries of unit tests, component tests, contract/integration tests, and end-to-end tests.
6. Recognize **the overlap between BDD and ATDD**, and how TDD can support acceptance tests.
7. Distinguish **acceptance criteria, Definition of Done, Increment, and outcome**.
8. Choose how to combine TDD, BDD, and ATDD with Scrum, Kanban, and XP based on risk level and feedback needs.

## 2. Opening Scenario: One Requirement, Three Questions

A Scrum Team building an online learning platform wants to help learners **save progress** so they can return and continue their lesson.

The Product Owner says:

> "When a learner clicks save, the app must indicate whether progress was saved successfully."

The Developer asks: "Which statuses does the save service return? If it fails, how should the logic respond?". The Tester asks: "If the connection drops before confirmation arrives, what is the app allowed to report?". The product lead adds: "Learners must not receive a saved notification if persistence has not been confirmed."

These are three layers of questions:

| Question | Prominent Approach | Target |
|---|---|---|
| "Does the handler return false success when the data store rejects?" | **TDD** | Code satisfying small behaviors, easy to modify, with fewer regressions |
| "Which scenarios must the feature pass for users/business to accept it?" | **ATDD** | Clear acceptance examples before implementation |
| "What does 'saved' mean when no response has arrived or on duplicate saves?" | **BDD** | Shared understanding, rules, and clear business language |

If only TDD is practiced, service logic may be accurate yet the team still builds the wrong meaning of "saved." If only a browser acceptance test is written, internal code may become hard to maintain. If Given–When–Then is merely written without jointly clarifying rules, true collaboration has still not happened.

The **common ground** is curbing late discovery of discrepancies; the **difference** is the decision layer each approach helps the team make better.

## 3. High-Level Comparison

| Criterion | TDD | ATDD | BDD |
|---|---|---|---|
| Full name | Test-Driven Development | Acceptance Test-Driven Development | Behavior-Driven Development |
| Focus | Code design and implementation via test-first checks | Defining and verifying acceptance conditions before building | Collaboratively exploring and describing behavior in shared language |
| Primary question | "What must this piece of code do?" | "When is the feature accepted?" | "Do we understand the same behavioral rule?" |
| Typical participants | Developers, test authors, sometimes pairing | Product Owner/business, Developers, Tester, relevant specialists | Business reps, Developers, Tester, users or stakeholders |
| Prominent timing | Right before implementing a small behavior; many loops | Aligning on acceptance examples prior to implementation | Before/during clarification and continuing upon feedback |
| Common loop | **Red → Green → Refactor** | **Acceptance examples → failing check → build → pass → re-evaluate** | **Discovery → Formulation → Automation** |
| Typical scope | Small rule or component, fast feedback | Capability/feature/PBI from an acceptance perspective | Business rules, meaningful behaviors across layers |
| Common artifacts/tests | Unit/component tests, refactored code | Acceptance criteria, examples, and acceptance tests | Business examples, rules, shared language, scenarios |
| Possible tools | JUnit, pytest, xUnit, test doubles | API tests, contract tests, UI tests, manual checks | Example Mapping, Gherkin/Cucumber, decision tables |
| What it is not | **TDD is not merely unit testing** | **ATDD is not merely UI end-to-end testing** | **BDD is not merely Given–When–Then** |

Organizations sometimes use these names overlappingly. Notably, many teams practicing BDD also perform ATDD. Therefore, classify by **question and feedback loop**, rather than file extensions or framework names.

## 4. TDD: Tests Driving Code Design

### 4.1. What Problem Does TDD Solve?

**TDD** is a development approach where a Developer writes an automated test for **one small behavior before implementing that behavior**; confirms it fails for the right reason; writes just enough code for it to pass; and then improves structure while keeping tests green.

Benefits:

- Clarifies desired behavior at an implementable and verifiable level.
- Reduces time to catch regressions from small edits.
- Encourages designs with separated responsibilities and testability.
- Supports refactoring by keeping tests protecting behaviors to preserve.
- Avoids guessing weeks later why a conditional branch was written.

TDD **does not directly prove the product creates value for users**. A team can execute TDD skillfully to build a feature nobody needs.

### 4.2. Red–Green–Refactor

~~~mermaid
flowchart LR
    A["RED: test fails for the right reason"] --> B["GREEN: minimal code to pass test"]
    B --> C["REFACTOR: improve design, keep tests green"]
    C --> A
~~~

**Red:** set a new expectation and run the test to see what is missing. Compilation errors caused by broken configuration are not meaningful Red feedback.

**Green:** implement sufficiently for the case at hand; do not build multiple abstraction layers upfront before need is proved.

**Refactor:** change internal structure, naming, responsibility boundaries, or reduce duplication without intentionally changing verified behavior. Rerun tests.

Each cycle should stay small so that when something fails, the cause is easy to pinpoint. "Writing a hundred unit tests after completing the feature" is not the Red–Green–Refactor experience.

### 4.3. Java TDD Example: Progress Save Status

Suppose a simple contract is agreed: storage returns **clear success or failure**. Small goal: the service must not return a success confirmation if storage rejects.

Write the JUnit 5 test first:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ProgressServiceTest {
    @Test
    void rejectsFalseSuccessWhenStorageFails() {
        ProgressRepository repository =
            (userId, lessonId, position) -> false;
        ProgressService service = new ProgressService(repository);

        SaveStatus status = service.saveProgress("learner-7", 42, 120);

        assertEquals(SaveStatus.FAILED, status);
    }

    @Test
    void confirmsAfterSuccessfulStorage() {
        ProgressRepository repository =
            (userId, lessonId, position) -> true;
        ProgressService service = new ProgressService(repository);

        SaveStatus status = service.saveProgress("learner-7", 42, 120);

        assertEquals(SaveStatus.CONFIRMED, status);
    }
}
~~~

A minimal implementation could be:

~~~java
enum SaveStatus {
    CONFIRMED, FAILED
}

@FunctionalInterface
interface ProgressRepository {
    boolean save(String userId, int lessonId, int position);
}

final class ProgressService {
    private final ProgressRepository repository;

    ProgressService(ProgressRepository repository) {
        this.repository = repository;
    }

    SaveStatus saveProgress(String userId, int lessonId, int position) {
        boolean stored = repository.save(userId, lessonId, position);
        return stored ? SaveStatus.CONFIRMED : SaveStatus.FAILED;
    }
}
~~~

The example focuses on **one small rule**, not complete production code. A real system must also verify authorization, data integrity, network errors, timeouts, duplicate requests, async flows, and cross-device sync. Specifically, **timeouts can leave outcomes undetermined**, rather than always forcing success or failure. When new requirements arise for an undetermined state, the team must clarify the contract and write additional tests before modifying code.

### 4.4. TDD Is Not Synonymous with Unit Tests

**Unit, component, contract, integration, and end-to-end** describe **test boundaries**. **TDD** describes **using tests to drive development**.

- A unit test written first via Red–Green–Refactor is a familiar example of TDD.
- A unit test written afterward to meet a coverage ratio **does not automatically become TDD**.
- A component or contract test written upfront can also guide code in the spirit of TDD.
- Overly slow high-level tests are usually unsuitable for *every* tiny TDD loop; tier checks for fast feedback.

TDD does not replace integration tests, usability testing, security, or user feedback.

### 4.5. When Can TDD Become Less Effective?

| Symptom | Underlying Issue | Adjustment |
|---|---|---|
| Tests assert every internal method call | Coupled to implementation details, hard to refactor | Favor observable behavior and contracts to preserve |
| Tests run too slowly so Developers skip them | Feedback loop stretched out | Separate fast vs. deep test suites appropriately |
| Tests pass yet integrated API fails | Missing boundary verification | Add contract/integration tests |
| Tests cover only the happy path | Missing risk/business coverage | Bring error and boundary examples from BDD/ATDD |
| Refactoring breaks tests even when behavior stays identical | Brittle tests or poorly separated architecture | Improve test writing rather than abandoning refactoring |

## 5. ATDD: Agreeing on Acceptance Conditions Before Building

### 5.1. Characteristic Question of ATDD

**Acceptance Test-Driven Development** begins with the Product Owner/business representative, Developers, Tester, and relevant specialists **agreeing on examples that prove a capability is acceptable prior to implementation**.

Example: "Which conditions prove the save-progress PBI meets the need, including when errors occur?"

ATDD helps:

- Clarify the boundary of a PBI/feature and what counts as sufficient.
- Expose conflicts among what business wants, what code can do, and what Testers plan to verify.
- Create repeatable checks for acceptance examples.
- Curb arguing "is it good enough yet?" only after coding ends.

### 5.2. Three Amigos: Three Perspectives, Not Three Job Titles

In a clarification session, the team can bring three perspectives:

- **Product/business:** value, who uses it, and which scenarios matter?
- **Development:** technical boundaries, data, states, dependencies, and trade-offs?
- **Testing:** which examples prove right/wrong, and which boundary cases are easily missed?

This is commonly called **Three Amigos**, an optional collaborative practice, **not a formal Scrum Event**. People bringing testing or business perspectives may be Scrum Team members or invited external specialists when needed.

### 5.3. Acceptance Example Table

| ID | Context | Action | Required Outcome | Unknowns |
|---|---|---|---|---|
| **AC-01** | Eligible learner, save service works | Save progress | UI shows saved only upon confirmation; data can be read back | At which step is durable confirmation issued? |
| **AC-02** | Service reports explicit error | Submit save request | UI does not report false success; shows proper next action | Should a temporary local copy be kept? |
| **AC-03** | Network drops before result arrives | Learner submitted request | Do not claim saved; show suitable undetermined status | How does reconciliation work after reconnecting? |
| **AC-04** | Unauthorized account | Request to read someone else's progress | Reject, do not disclose data | Specific roles and permission rules |
| **AC-05** | Progress confirmed | Reopen from a supported device | Display per agreed sync policy | How are multi-device conflicts resolved? |

When the "Unknowns" column contains questions affecting results, the team **must confirm or bound scope** before calling an acceptance example agreed. Never invent a sync policy just to write a quick test.

### 5.4. Acceptance Tests Do Not Have to Be Browser E2E Tests

The essence of ATDD is **defining verifiable acceptance conditions before implementation**, not using Selenium, Playwright, or any UI tool.

An acceptance example can be verified at:

- **Component/API level:** when behavior is clearly visible via API or component boundaries.
- **Contract/integration level:** when verifying systems communicate accurately across boundaries.
- **UI/end-to-end level:** for the few user journeys where UI experience determines the outcome.
- **Human verification session:** when meaningful behaviors like comprehension, usability, or special cases are hard to automate.

Teams should pick **the lowest verification level still providing trustworthy behavioral evidence**, adding E2E only where truly warranted. If every acceptance test launches browsers and multiple services, the suite turns slow, flaky, and hard to diagnose.

### 5.5. How ATDD Differs from Testers Writing Tests After Coding

~~~text
ATDD:
  Discuss acceptance examples -> clarify rules -> failing test
  -> implement -> passing test -> verify whole Increment quality

Test-after:
  Implement -> Tester receives handoff -> hunt expectations and try
  -> may discover misunderstandings very late
~~~

Post-implementation testing still matters, particularly exploratory testing or risk evaluation. Yet **ATDD shifts expectation alignment to before building**.

### 5.6. Distinguishing Acceptance Criteria, Acceptance Tests, and DoD

| Concept | Used For What? | Example |
|---|---|---|
| **Acceptance criteria** | State behavioral/result conditions of a PBI | Do not display "Saved" before confirmation |
| **Acceptance test** | Verify a concrete acceptance example | Simulate backend returning error and assert UI does not report success |
| **Definition of Done** | Shared quality standard for an Increment to be considered complete | Integrated, required tests pass, security and operational controls met |
| **Outcome** | User/product result after real usage | Reduced lost-progress incidents and unwanted lesson repetition |

Green acceptance tests **do not automatically make a PBI Done** if DoD is unmet. An Increment meeting DoD **does not automatically prove the Product Goal is met**, since outcomes still require observation.

## 6. BDD: Discovering Behavior in Shared Language

### 6.1. BDD Is More Than Given–When–Then

**Behavior-Driven Development** focuses on **people who understand the product, builders, and testers jointly discovering and aligning on valuable behavior**.

One way to describe the BDD loop:

1. **Discovery:** jointly uncover rules, examples, counterexamples, and unanswered questions.
2. **Formulation:** express concrete, readable behavior in **the shared language of the business domain**.
3. **Automation:** automate appropriate examples to verify across changes; update when rules evolve.

Not every example must be automated. Writing many Gherkin files without Discovery can merely be **testing in BDD syntax**, missing the collaborative benefits BDD emphasizes.

### 6.2. Discovery: Catching an Ambiguous Word

The Product Owner says: "The app must report saved right after the learner clicks Save."

The Developer asks: "Right after clicking the button, or after the backend confirms persistence?".

The Tester asks: "What if a timeout leaves us unsure whether the backend saved or not?".

After discussion, the team aligns:

- **Request sent**: request issued, does not yet mean data is saved.
- **Saving**: processing, insufficient evidence yet.
- **Saved**: valid confirmation per agreed contract.
- **Save failed**: explicit failure result received.
- **Undetermined**: insufficient basis to assert success or failure.

This affects the UI, API, tests, and documentation. **The most important feedback from BDD may be catching a missing rule before coding.**

### 6.3. Gherkin Expressing Observable Behavior

Gherkin enables describing examples with keywords Feature, Scenario, Given, When, Then, and And. Below uses **standard English keywords** with clear domain phrasing. Running automatically requires implementing step definitions, test data, and suitable environments.

~~~gherkin
Feature: Study progress save status feedback
  Learners need to know whether their data has been confirmed as saved.

  Scenario: Save progress succeeds
    Given the learner has access to lesson "Intro to Java"
    And the save service is operating normally
    When the learner requests saving at minute 5
    And the service confirms progress has been saved
    Then the learner sees the status "Saved"
    And confirmed progress can be read back

  Scenario: Service confirms save failed
    Given the learner has unconfirmed progress
    When the learner sends a save request
    And the service returns a failure result
    Then the UI does not display the status "Saved"
    And the learner receives appropriate guidance on next steps

  Scenario: Connection drops before outcome is known
    Given the learner has sent a save request
    When the connection drops before receiving a reliable outcome
    Then the UI does not claim "Saved"
    And the UI displays an appropriate undetermined status
~~~

These scenarios **do not themselves decide reconciliation policy after timeouts**; if undecided, log a question and clarify with authorized people. BDD does not turn an unfounded assumption into a requirement merely because it was written in a Feature file.

### 6.4. Scenarios That Run Yet Lack Business Value

~~~gherkin
Scenario: Click save button
  Given I open the study page
  When I click #save-button
  Then the .toast-green element appears
~~~

That scenario does not answer **when the system is permitted to report success**. It may check a UI detail, yet fails to explain and guard the business rule.

A good scenario prioritizes **conditions, observable behavior, and meaning**, rather than locking readers to CSS class names, element IDs, or internal method call sequences.

### 6.5. Example Mapping: Story, Rule, Example, Question

A helpful technique in BDD Discovery is **Example Mapping**:

| Element | Example |
|---|---|
| **Story** | Learner needs to know whether progress is reliably saved |
| **Rule** | Only say "Saved" upon valid confirmation |
| **Example** | Backend reports success and data reads back |
| **Counterexample** | Backend reports error; UI must not claim success |
| **Rule** | Do not guess outcome when request times out |
| **Example** | Lost response; UI uses undetermined status |
| **Question** | If backend saved yet response was lost, how is reconciliation handled upon reconnect? |

Teams can use paper, an online board, or short notes. **No specialized tool is needed** to achieve useful conversations.

### 6.6. BDD Does Not Require Every Scenario to Be End-to-End

BDD can describe domain rules, API behavior, or user journeys. Choose execution layers accordingly:

- Fee-calculation rules can be checked at component/domain level.
- Access-permission rules need proper integration/security tests.
- "Open lesson → save → reopen" flows may warrant selective E2E tests.

Focus on **meaningful behaviors**, rather than amassing a huge scenario repository that gets ignored because it takes too long to run.

## 7. BDD and ATDD Overlap, Yet Are Not Identical

### 7.1. One Example Can Serve Both

Example: "When the backend confirms save failure, the UI does not report saved successfully."

- It is a **BDD outcome** if it emerged from discussing the meaning of "saved," where stakeholders align on and name the same rule.
- It can be an **ATDD acceptance test** if agreed before coding as a condition required to accept the PBI.

There is no need to write two duplicate tests merely so one carries the BDD label and the other ATDD.

### 7.2. Differences in Emphasis

| Question | BDD Stands Out | ATDD Stands Out |
|---|---|---|
| Why does the conversation start? | Exploring behavior, vocabulary, assumptions, unknowns | Locking criteria sufficient for a capability to be accepted |
| Initial output | Rules, examples, shared language, new questions | Clear, verifiable acceptance examples |
| Scope | From small domain rules to user journeys | Primarily per PBI/feature/capability needing acceptance |
| Must use Gherkin? | No | No |
| Must use UI tests? | No | No |
| Link to TDD | Behavioral examples guide code to create | High-level acceptance tests can drive small TDD cycles |

A team can work **outside-in**: start from a high-level acceptance example, then use TDD on components to make the high-level behavior pass. Yet this is not a rigid sequence for every task.

### 7.3. Combined Diagram

~~~mermaid
flowchart TD
    P["Product Goal / user problem"] --> D["BDD Discovery: rules, examples, language"]
    D --> A["ATDD: acceptance examples prior to implementation"]
    A --> F["Failing acceptance scenario"]
    F --> T["TDD: Red → Green → Refactor small behaviors"]
    T --> I["CI, contract/integration tests"]
    I --> Q{"Acceptance tests and DoD met?"}
    Q -->|"Not yet"| T
    Q -->|"Yes"| N["Usable integrated Increment"]
    N --> O["User feedback and outcomes"]
    O --> D
~~~

This loop is **one way to model combining them**, not a mandatory process. The team can return to Discovery anytime an unclear example appears, or adjust acceptance tests when new business decisions arrive.

## 8. Do Not Confuse Methodology with Test Layer

### 8.1. Four Independent Axes

| Axis | Common Choices | Distinguishing Question |
|---|---|---|
| **Purpose** | Code design, verify acceptance, find bugs, guard regressions | "Why are we checking this?" |
| **Timing** | Before code, during development, post-deployment | "Does feedback arrive early enough?" |
| **Check layer** | Unit, component, contract, integration, E2E, exploratory | "Across which boundaries are we testing?" |
| **Expression/tool** | Java/JUnit, Gherkin, decision table, API test, manual action | "Who can read and trust the outcome?" |

**Example with the same rule:**

- **BDD:** establish that "saved" requires valid confirmation and unknown outcomes must not report success.
- **ATDD:** agree beforehand on UI–API acceptance examples when the backend fails.
- **TDD:** write small tests for the service transitioning result statuses.
- **Contract test:** verify the API returns accurate status semantics so UI interprets consistently.
- **Integration test:** verify the UI–API–storage chain when storage rejects.
- **Exploratory test:** test dropping network at odd moments, double-clicking, switching devices.
- **Production observation:** monitor save failure rates and real progress loss.

No single activity replaces all others. **Green tests do not mean the Product Goal has been achieved**.

### 8.2. Avoid Turning Every Acceptance Test into a Browser Test

If every rule runs through browser, database, API, and multiple services, the test suite becomes:

- Slow for the Red–Green–Refactor loop.
- Prone to environment or unstable-data failures.
- Hard to pinpoint exact root causes on failure.
- Costly to maintain when UI changes while business behavior stays constant.

A pragmatic pattern is usually **many fast checks at small levels**, **contract/integration tests** at critical boundaries, and **a few E2E tests** for high-risk user journeys. Exact proportions depend on the product; no single formula applies to every team.

### 8.3. Automation Does Not Replace All Human Checks

Software also requires **exploratory testing**, usability and accessibility testing, security reviews, operational checks, or user observation depending on risk. An automated acceptance test only proves the described behavior under tested conditions—not all real-world situations.

## 9. End-to-End Scenario: From Save-Progress Request to Usable Increment

### 9.1. Product Goal and User Problem

A Scrum Team building an online learning platform has the **Product Goal**:

> "Learners can start, resume, and complete lessons without losing progress under supported product conditions."

Users report that on weak networks, the UI sometimes displays "Saved," yet upon reopening the lesson, progress was not updated. In some cases, retrying multiple times leaves learners unsure which progress state is newest.

The Product Owner brings a PBI:

> **User story:** "As an in-progress learner, I want to know for sure whether progress saved successfully, so I can leave a lesson and return without losing work."

**Illustrative Sprint Goal:** learners can open the first lesson and receive reliable save-progress statuses in defined scenarios.

The team agrees not to solve full multi-device sync and extended offline support in a single Sprint while those policies remain unclear.

### 9.2. BDD Discovery Exposes Key Assumptions

Perspectives discuss together:

| Perspective | Example Question | Clarification |
|---|---|---|
| Product Owner | When can learners safely leave a lesson? | Only when progress is confirmed saved per contract |
| Developer | Is sending a request proof of saving? | No; must separate sending requests from persisting data |
| Tester | If connection drops before response, do we know the outcome? | Maybe not; need an undetermined status |
| Operations | How to diagnose errors without logging unnecessary personal data? | Need log/tracing checks and access policy |

The team aligns on core language:

- **Saving:** operation is currently processing.
- **Saved:** valid save confirmation exists.
- **Save failed:** failure confirmation exists.
- **Undetermined:** insufficient evidence to conclude success or failure.

Items still needing clarification, like reconciliation after lost responses, are logged. Do not assume timeouts always mean data failed to persist.

### 9.3. ATDD Locks Acceptable Examples

For the first slice, stakeholders agree on three conditions:

1. **Success:** after the API confirms save, UI can display "Saved"; confirmed data must read back consistently.
2. **Failure:** when backend returns an explicit error, UI avoids false success and shows guidance.
3. **Undetermined:** when network drops prevent a reliable result, UI does not claim saved; displays status per agreed rule.

Some checks can run at service/integration level; one UI flow is selected to verify learners actually see the right status.

These acceptance examples are agreed **before implementation**. If multi-device conflict rules are still undecided, the team bounds test scope rather than writing tests asserting an unapproved policy.

### 9.4. TDD Implements Small Rules One by One

Developers begin with a failing test for when storage rejects, then write code to make it green. Next comes a test for success. After agreeing on the undetermined status, they add tests and design a result type richer than a boolean.

A short-cycle progression:

~~~text
RED 1:
  When repository returns failure, service must not return CONFIRMED.
GREEN 1:
  Map failure result to FAILED.
REFACTOR 1:
  Clarify status names and separate dependency for testability.

RED 2:
  When repository confirms success, service returns CONFIRMED.
GREEN 2:
  Implement confirmation branch.
REFACTOR 2:
  Remove duplication and keep code clear.

RED 3 (after agreeing on contract):
  When outcome is undetermined, must not return CONFIRMED.
GREEN 3:
  Represent UNKNOWN status or suitable equivalent.
REFACTOR 3:
  Separate reconciliation/display formatting from business rules.
~~~

**TDD helps manage code design**, while acceptance tests ensure combined components preserve business intent. Never use a unit test with a fake repository as proof that UI or production data works properly.

### 9.5. Integration, Verification, and Definition of Done

| Verification Level | What Needs to Be Observed |
|---|---|
| Unit/component | Status transition rules match outputs and inputs |
| Contract/API | UI and API agree on CONFIRMED, FAILED, and UNKNOWN meanings |
| Integration | Real storage in test environment, simulating service errors and dropped-connection responses |
| Selective end-to-end | Learner opens lesson, requests save, sees accurate status, and restores confirmed progress |
| Security/operations | Data permissions protected; logs and incident handling meet standards |
| DoD | Changes integrated and meet shared Increment quality standards |

If happy-path acceptance tests pass yet a mandatory access-permission check stays red, **the PBI has not met the Definition of Done**. The Scrum Team must keep unfinished work transparent and adjust plan or scope if needed, rather than claiming "Done" because the Sprint is nearly over.

### 9.6. Sprint Review and Usage Outcomes

At Sprint Review, the team presents an Increment **genuinely meeting DoD** and invites stakeholders to inspect meaningful behaviors. If learner trials show clearer notices yet many still do not return to finish lessons, the team must investigate content or study experience further.

An illustrative signal set:

| Signal | Question |
|---|---|
| Defined save-error rate | Are there fewer failures under comparable conditions? |
| Verified lost-progress reports | Do learners have to redo work less often? |
| Post-release related regressions | Did TDD/CI and acceptance tests guard the changed area? |
| CI feedback time and flaky tests | Is the feedback loop fast and trustworthy enough? |
| Rate of learners returning to lessons | Is the change tied to product value? |
| First-lesson completion rate | Are there signs of progress toward the Product Goal? |

Do not infer causality from a single observation window. If user volume, device mix, or traffic sources shifted, examine those factors before concluding.

### 9.7. How Did the Feedback Layers Connect?

| Step | Prominent Approach | Useful Output |
|---|---|---|
| Clarify meaning of "saved" | BDD | Shared vocabulary, rules, examples, and questions to decide |
| Lock conditions for PBI | ATDD | Verifiable acceptance examples |
| Implement status-handling rules | TDD | Unit/component tests, code, and refactoring |
| Verify system working together | Complementary test layers | CI, contract/integration/E2E tests, and DoD quality |
| Verify outcomes with users | Agile feedback | Outcome evidence, adapted Product Backlog |

**TDD helps build changeable code; ATDD helps define what counts as the right feature; BDD helps ensure the team is talking about the same behavior.**

## 10. How Do Scrum, XP, and Kanban Use the Three Approaches?

### 10.1. In Scrum

Scrum defines the **Product Goal, Sprint Goal, and Definition of Done**, rather than mandating TDD, BDD, or ATDD.

Useful integration points:

- **Product Backlog refinement:** BDD/ATDD discussions to split and clarify PBIs near execution; refinement is not a mandatory Scrum Event.
- **Sprint Planning:** Sprint Goal guides PBI selection; Developers review acceptance criteria, risks, and verification methods to plan.
- **During the Sprint:** Developers use TDD, CI, and acceptance tests to create the Increment; adapt Sprint Backlog upon new insights and negotiate scope with the Product Owner when needed.
- **Daily Scrum:** inspect progress toward the Sprint Goal, not merely report unit-test counts.
- **Sprint Review:** inspect the Increment and gather stakeholder feedback; do not turn demos into rubber stamps for non-DoD work.
- **Sprint Retrospective:** examine which tests were too slow, which requirements caused confusion, and improve collaboration.

Per the Scrum Guide, **quality must not decrease during a Sprint**. Scope may be renegotiated to protect the Sprint Goal, yet never call a PBI Done when DoD is unmet.

### 10.2. In XP

XP emphasizes **TDD, refactoring, simple design, pair programming, collective code ownership, CI, small releases, and customer collaboration**.

- TDD builds a safety net for refactoring.
- Pair programming supports clarifying behavior and sharing testing skills.
- CI catches early when small changes break integration.
- Small releases yield usage feedback, prompting new BDD questions or ATDD acceptance criteria.
- Sustainable pace preserves feedback loops instead of cutting tests under deadline pressure.

Not every change needs continuous pairing or a Gherkin file. Choose practices to address concrete risks, not to boost a count of "adopted XP items."

### 10.3. In Kanban

Kanban makes workflow visible across **clarification → implementation → review → testing → done**, exposing bottlenecks and variability.

The team watches:

- **WIP:** how many items are started but not finished?
- **Work item age:** how long has a PBI waited for acceptance examples or test environments?
- **Cycle time:** how long from start until reaching Done?
- **Throughput:** how many items genuinely complete per week?

When many PBIs stall at integration testing, WIP limits can help the team **finish open work before pulling more**. If the root cause is ambiguous acceptance criteria, adding automated tests alone is insufficient; BDD/ATDD conversations must improve.

Flow metrics do not themselves measure user value. They reveal waiting time, rather than replacing the Product Goal.

## 11. When Should You Prioritize TDD, BDD, or ATDD?

### 11.1. Prioritize TDD When the Issue Lies in Code Design and Regressions

Commonly suited situations:

- Fee, discount, reward-point, or state-transition rules with clear examples.
- Code hard to refactor due to missing protective tests.
- Modules with many decision branches needing fast feedback after every edit.
- Logic needing design decoupled from DB/API to verify in seconds.

Example: pricing rule forbidding negative totals. However, **whether the business rule itself is right still needs confirmation**, especially when refund vouchers exist or negative values carry special meaning.

### 11.2. Prioritize ATDD When Acceptance Conditions Still Differ

Commonly suited situations:

- Debate over "what does done mean?" among Product Owner, Developers, and Tester.
- PBIs with multiple error cases or business risks.
- Features touching API contracts or multiple teams needing consistent verification.
- Needing clear passing cases before breaking work into code.

Example: resending verification emails with rate limits, service failures, and already-verified user states.

### 11.3. Prioritize BDD When Language and Rules Are Unclear

Commonly suited situations:

- A business term carries multiple meanings: "paid," "delivered," "saved."
- Multiple stakeholders hold conflicting needs or interpretations.
- Boundary cases expose rules never agreed upon.
- The team needs readable example documentation updated as the product evolves.

Example: payment system hits a timeout yet the transaction may already have been recorded. BDD asks the right conditional questions before a precise acceptance test is possible.

### 11.4. When to Combine All Three?

A capability spanning UI, API, data, and critical safety constraints often benefits when:

1. BDD clarifies behavior and terminology.
2. ATDD establishes agreed acceptance examples before code.
3. TDD implements small rules in short cycles.
4. CI and appropriate boundary tests protect quality.
5. Product feedback confirms outcomes with users.

**Do not turn this into heavy ceremony for minor edits.** Detail should match risk, reversibility, and requirement uncertainty.

## 12. Common Mistakes and Misconceptions

| Misconception | Why Dangerous? | Accurate Understanding |
|---|---|---|
| "TDD means writing unit tests after coding finishes." | Loses design-guiding feedback loop | TDD uses Red–Green–Refactor |
| "TDD is just unit testing." | Confuses practice with test level | TDD often uses small tests, yet can support outside-in |
| "100% coverage means bug-free code." | Tests may miss behavior and integration | Look at meaningful tests, quality, and real risks |
| "BDD only requires Gherkin files or Cucumber." | Lacks Discovery and shared language | BDD centers on conversation and examples |
| "BDD is only for UI." | Neglects business rules and APIs | Express behavior at appropriate layers |
| "ATDD means QA writes tests at Sprint end." | Criteria clarified far too late | Roles agree on examples before implementation |
| "ATDD is always browser E2E testing." | Slow, brittle, hard to diagnose | Verify at meaningful boundaries |
| "BDD and ATDD require two separate test suites." | Duplication, high maintenance | Reuse examples when serving both discovery and acceptance |
| "BDD and ATDD are completely identical." | Misses emphasis on language discovery vs. locking criteria | Distinguish conversation focus from verification agreement |
| "Acceptance tests suffice; unit tests are unneeded." | Slow code feedback and hard refactoring | Combine layers per risk |
| "Unit tests pass so PBI is Done." | Skips DoD, integration, and security | Confirm Increment meets quality standards |
| "Every scenario must be automated." | Brittle tests, poor cost-benefit | Automate high-value scenarios and pick suitable verification |
| "Automated tests replace Testers." | Loses exploratory testing and domain insight | Combine people and automation |
| "If requirements are unclear, just write tests yourself." | Freezes wrong assumptions in code | Log questions and seek authorized confirmation |
| "Changing requirements means old tests must remain unchanged." | Docs/tests no longer reflect business | Update examples and tests via transparent decisions |
| "To meet a deadline, lower the DoD." | Ships risky product and falsely reports Done | Adjust scope/dates, protect quality |

## 13. Measuring Effectiveness Without Turning Tests into KPIs

A team can write more tests yet deliver slowly or miss user needs. Do not rely solely on **test counts, coverage, scenarios, or pairing hours**.

| Signal Type | Examples | Question |
|---|---|---|
| **Requirement understanding** | PBIs reopened due to misunderstood rules, clarification wait time | Do BDD/ATDD reduce pre-code misunderstandings? |
| **Technical feedback** | CI duration, test stability, regression bugs | Do TDD/tests catch and fix bugs earlier? |
| **Test maintenance** | Flaky tests, tests broken by behavior-preserving refactors | Do tests reflect behavior or implementation details? |
| **Workflow** | WIP, work item age, cycle time, throughput | Does work progress to Done more smoothly? |
| **Product quality** | Severe post-release defects, recovery time | Are user-facing risks decreasing? |
| **User outcomes** | Lesson-resume rate, completion rate, lost-progress reports | Are we progressing toward the Product Goal? |
| **Team health** | Review overload, overtime pressure, test runtime burden | Is the way of working sustainable? |

### 13.1. Sample Metrics and Cautious Interpretation

Suppose a team trials BDD/ATDD and TDD on saving progress. Data is **purely illustrative**:

| Indicator | Before | After | Caution |
|---|---:|---:|---|
| PBIs reopened from misunderstood acceptance criteria | 6 | 2 | Were counting rules and PBI mix comparable? |
| Post-release save-progress regressions | 8 | 3 | Did user count and observation duration change? |
| Median CI feedback time | 18 min | 7 min | Were critical tests disabled to run faster? |
| Rate of learners returning to finish lessons | 27% | 30% | Did content or user acquisition sources change simultaneously? |

Indicators suggest an improving direction yet **do not prove causality**. Examine sample size, duration, event definitions, concurrent changes, and qualitative feedback before concluding.

### 13.2. Verifiable Improvement Experiment

~~~text
Observation:
  Save-progress PBIs frequently reopen due to vague error-state descriptions.
  Unit tests pass while integration bugs still surface late.

Hypothesis:
  BDD Discovery + pre-code ATDD acceptance examples
  and TDD for small state rules will reduce misunderstandings.

Scope:
  Several data-persistence PBIs in upcoming Sprints.

Actions:
  - 15–30 minutes discussing high-risk examples.
  - Lock acceptance cases at appropriate test layers.
  - Use Red–Green–Refactor for small logic.
  - Run integration checks in CI and protect DoD.

Signals:
  Reopened PBIs, regression defects, CI feedback time, work item age.

Guardrail signals:
  Flaky tests, test speed, post-release quality, team workload.

Review:
  During Retrospective and once reliable user data arrives.

Decision:
  Keep, adjust, or stop practice based on evidence.
~~~

## 14. Practice Checklist

### Before Writing Code

1. What **product problem or risk** does the PBI solve?
2. Are any **business terms** interpreted differently?
3. Have **important success, failure, and boundary examples** been stated?
4. Are there unclear rules needing Product Owner or specialist decisions?
5. Are **acceptance examples** concrete enough to verify before building?
6. Can we split a **small, usable slice** for early feedback?

### During Implementation

7. For suitable logic, do we create small **Red–Green–Refactor** loops?
8. Do tests verify **behavior** rather than internal method-call sequences?
9. Are **contract/integration** checks present at critical boundaries?
10. Does CI give fast, stable feedback and get fixed when red?
11. When discovering new rules, does the team return to **BDD/ATDD** clarification instead of guessing?

### When Marking a PBI Done

12. Have key in-scope acceptance examples been verified?
13. Is the new part **integrated and meeting Definition of Done**?
14. Are mandatory security, data, and operational cases properly verified?
15. Is non-compliant work **reported accurately**?
16. Is there a plan to observe **user outcomes** after delivering the Increment?
17. Are examples and tests updated from feedback rather than becoming stale docs?

Checklists serve decision-making, not as a license to turn every PBI into endless meetings, approvals, and hundreds of needless scenarios.

## 15. Application Exercises

### Exercise 1 — Classify by Goal

Classify each activity as **TDD, BDD, ATDD**, or complementary testing:

1. Developer writes a failing unit test for a non-negative price rule, then implements code.
2. Product Owner, Tester, and Developer discuss what "paid" means when a partner returns a timeout.
3. Team agrees prior to coding on three acceptance examples for activation-email resending.
4. Tester writes a browser test after feature completion to check the login button.
5. Team writes many Gherkin scenarios without ever asking business about error cases.
6. Developer refactors class structure after green tests and reruns tests.

**Hint:** (1) TDD; (2) BDD Discovery; (3) ATDD; (4) complementary testing, not automatically ATDD; (5) BDD syntax without discovery; (6) part of the TDD loop.

### Exercise 2 — Three Feedback Layers for a Payment Rule

Rule: "Do not report payment succeeded until the payment gateway confirms a valid outcome."

**Requirements:**

1. Write three BDD Discovery questions clarifying when "paid" may be stated.
2. Write three ATDD acceptance examples: success, explicit failure, and timeout.
3. Pick two small service tests for TDD.
4. State one needed contract/integration test.
5. Explain why **automatic retries must not occur** without idempotency or partner reconciliation rules.

### Exercise 3 — Fix an Overly UI-Focused Scenario

~~~gherkin
Scenario: Payment
  Given I am on /checkout
  When I click #pay
  Then .toast-green is displayed
~~~

Point out at least three ambiguities; rewrite into a scenario **with business outcomes** and add a counterexample for failure when the payment provider declines.

**Hint:** focus on confirmed payment state, not element IDs or notification colors.

### Exercise 4 — Distinguish Acceptance Tests and Definition of Done

PBI: "Learners can resend an activation email if they did not receive the message."

1. Write acceptance criteria for successful send, duplicate requests, and send-service failure.
2. Propose two API/component-level acceptance tests needing no browser.
3. State four DoD conditions covering integration, regression, security, and operations.
4. Explain why if acceptance tests pass yet mandatory access-permission checks fail, the PBI is still not Done.

### Exercise 5 — Designing a TDD Loop for a Calculation

A ticketing app has an illustrative rule: final price cannot be negative; original price and discount are measured in the smallest currency unit.

1. Write three examples with discount less than, equal to, and greater than original price.
2. Describe three Red–Green–Refactor cycles.
3. Note what must be clarified regarding negative inputs and money data types.
4. State why passing unit tests do not prove the ticket-purchase flow works end-to-end.

### Exercise 6 — Tests Green Yet Users Still Lose Progress

A team has 90% coverage and green CI, yet when network drops the UI often falsely displays "Saved."

Design a brief BDD Discovery session, two ATDD acceptance examples, TDD unit tests, and one necessary integration test. State one post-release observation signal.

**Hint:** coverage does not fully reflect **the quality of verified examples**.

### Exercise 7 — Slicing Outside-In

Epic: "Sync progress across all devices, full offline support, conflict management, and history."

Split into three valuable slices. For the first slice, fill in:

~~~text
Product Goal:
Users and expected outcome:
Knowns / unknowns:
BDD Discovery examples:
ATDD acceptance examples:
Small TDD tests:
Contract/integration/E2E checks:
Definition of Done:
Intentionally excluded:
Feedback to collect:
~~~

### Exercise 8 — Designing a Team Improvement Experiment

A team faces many reopened PBIs from misunderstood requirements, slow tests, and hard refactoring. Design a multi-Sprint experiment combining **purposeful BDD Discovery + selective ATDD + TDD for risky rules**.

~~~text
Problem and baseline evidence:
Experiment PBI types:
Who joins Discovery and why:
How rules / examples / questions are recorded:
Acceptance examples and check layers:
Small rules needing TDD:
CI and flaky-test handling:
Misunderstanding, regression, and cycle-time metrics:
Quality / workload guardrail signals:
Review point and keep / adjust / stop conditions:
~~~

**Self-check:** can you explain **why each approach is needed and how they reinforce one another**, rather than merely listing tools used?

## 16. Summary

In Agile software development, TDD, BDD, and ATDD jointly promote **early clarification, early verification, and safer change**, yet differ in emphasis:

1. **TDD** drives **code design and implementation** via Red–Green–Refactor; typically uses small, fast-feedback tests, not just unit tests.
2. **ATDD** aligns on **acceptance conditions and examples prior to implementation**; examples need not all execute through browsers.
3. **BDD** fosters **conversations discovering rules, language, and behavior**; Given–When–Then is only one notation.
4. **BDD and ATDD overlap:** business examples can simultaneously serve as acceptance conditions; do not duplicate tests merely for different method names.
5. **TDD supports ATDD:** small code loops help high-level acceptance scenarios pass while remaining easy to refactor.
6. **Test layer is an orthogonal axis:** unit, component, contract, integration, E2E, and exploratory verify different boundaries; never bind one layer exclusively to one methodology.
7. **Definition of Done protects Increment quality:** never equate green tests with Done or user outcomes.
8. **Combine by context:** Scrum holds goals and completion standards, Kanban illuminates workflow, and XP strengthens technical quality and feedback.

> **Guiding question:** "Does the team currently need to clarify **business behavior** (BDD), agree on **acceptance conditions** (ATDD), or design **accurate, changeable code** (TDD)—and what evidence connects these three layers to user value?"

### References

- Kent Beck, *Test-Driven Development: By Example* — foundation of Red–Green–Refactor, small tests, and incremental design.
- [Martin Fowler — Test-Driven Development](https://martinfowler.com/bliki/TestDrivenDevelopment.html) — TDD mindset and feedback loop.
- [Dan North — Introducing BDD](https://dannorth.net/introducing-bdd/) — background behind Behavior-Driven Development thinking.
- [Cucumber — Behavior-Driven Development](https://cucumber.io/docs/bdd/) — discovering and specifying behavior through collaboration.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/) — Feature, Scenario, Given, When, Then structure.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Product Goal, Sprint Goal, Increment, Definition of Done, and inspect/adapt.
- [The Kanban Guide](https://kanbanguides.org/) — Definition of Workflow, WIP, work item age, throughput, and cycle time.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [12 Principles](https://agilemanifesto.org/principles.html) — adaptive development, collaboration, and technical excellence.
