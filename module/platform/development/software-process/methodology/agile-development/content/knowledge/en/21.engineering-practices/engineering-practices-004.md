# BDD and Communicating Behavior Through Business Examples

A requirement can sound crystal clear when stated in a single sentence: "The system must save the learner's study progress." Yet once development begins, everyone interprets it differently. Business stakeholders assume "saved" means data will be restored upon returning. The frontend Developer thinks it just means sending a save request successfully. The backend Developer accounts for stale data arriving late. The tester asks about flaky networks and learners logged in on two devices.

If these discrepancies are only discovered at the end of the Sprint, the team may have built a feature that is **right under one interpretation yet wrong for real needs**. A useful method to reduce that risk is **Behavior-Driven Development (BDD)**: collaboratively describing, exploring, and verifying **observable system behavior** using concrete examples, before and during development.

BDD is not simply "writing tests in Given–When–Then." Its core value is **building shared understanding among people viewing the product from business, development, and testing perspectives**, then using examples as anchors for design, verification, and feedback. Appropriate examples can be automated into executable specifications, yet **tools do not replace conversation**.

This lesson belongs to the **Engineering Practices** chapter of the **AGILE_DEVELOPMENT** module. Its content connects to Agile via early feedback, incremental product delivery, continuous improvement, user stories, Product Backlog, Scrum, Kanban, XP, and workflow measurement.

**After this lesson, you can:**

- Explain BDD as a way to **discover and express expected behavior**, not just a testing framework.
- Turn a vague requirement into **business rules, typical examples, boundary cases, and open questions**.
- Facilitate discussions across **business – development – testing** perspectives (often called *Three Amigos*).
- Write **Given–When–Then** and Gherkin scenarios focused on observable behavior.
- Distinguish BDD from TDD, ATDD, acceptance criteria, Definition of Done, and end-to-end testing.
- Choose an appropriate level of automation, manage test data, and avoid building brittle test suites.
- Use feedback from examples to split Product Backlog Items, clarify scope, and deliver valuable Increments.

## 1. What Is BDD and What Problem Does It Solve?

**Behavior-Driven Development** is a development approach focusing on **the software behavior needed to fulfill a requirement**, shaped through conversation in a shared language and concrete examples. Rather than starting with a list of classes, APIs, or screens to build, the team asks:

> "Under what circumstances, when a user or system performs an action, what business outcome must be observed?"

For example, "Save progress" is a feature name; "When the service has not confirmed saving, the learner must not see a 'Saved' message" is **a verifiable behavior**.

### Three Interconnected Activities

A pragmatic interpretation of BDD consists of three repeatable activities:

1. **Discovery:** Jointly explore goals, rules, examples, edge cases, and unknowns.
2. **Formulation:** Select important examples and write them clearly enough for the whole team to understand; Given–When–Then may be used.
3. **Automation:** Where sensible, turn examples into executable tests so software regularly provides feedback on agreed behavior.

~~~mermaid
flowchart LR
    A["Need / Product Goal"] --> B["Discovery: discuss rules and examples"]
    B --> C["Formulation: observable behavior"]
    C --> D["Automation: verify with software"]
    D --> E["Feedback on outcomes and understanding"]
    E --> B
    E --> F["Useful Increment / backlog adaptation"]
~~~

**Automation is neither the mandatory starting point nor the sole goal.** An unclear example not yet confirmed by the business that gets automated rapidly can turn **a misunderstanding into an always-green test**.

### Which Gaps Does BDD Help Narrow?

| Gap | Common Symptom | How BDD Helps |
| --- | --- | --- |
| **Business – engineering** | "Saved successfully" is interpreted differently | Uses a concrete example to confirm meaning |
| **Requirements – testing** | Testing relies solely on the tester's private guesses | Aligns on expected outcomes before implementation |
| **Design – value** | People debate API structure while forgetting the learner's problem | Starts from user-needed behavior and outcomes |
| **Planning – feedback** | Wrong requirement only noticed at Sprint-end demo | Verifies key assumptions earlier |
| **Knowledge – maintenance** | Newcomers do not know why a condition exists | Clear examples and tests explain the rule |

BDD does not eliminate ambiguity completely; it establishes **a regular way to surface and resolve ambiguity** before correction costs grow large.

## 2. From a Vague Requirement to Observable Behavior

Compare three ways of describing the same need:

| Expression Level | Content | Problem or Benefit |
| --- | --- | --- |
| **Feature name** | "Save study progress" | Too broad; does not state what success means |
| **User story** | "As an in-progress learner, I want to resume from saved progress so I don't have to repeat lessons." | Clarifies who and why, yet still lacks concrete rules |
| **Business example** | "The learner finished step 4 and the system confirmed saving; upon returning to the lesson, the learner resumes at step 4." | Has context, action, and a verifiable outcome |

A user story is a **placeholder for conversation**, not complete documentation of every requirement. BDD helps that conversation go deep enough to uncover cases that affect design or user satisfaction.

### Five Helpful Clarifying Questions

1. **Who** benefits or is affected?
2. Which **initial conditions** matter for understanding behavior?
3. Which **event/action** triggers the rule?
4. What **observable outcome** occurs from the perspective of the user or related system?
5. What **exceptions and boundaries** could change the answer?

Example:

> **Given:** The learner completed step 4 and the service confirmed that progress was saved.
>
> **When:** The learner closes and reopens the lesson on the same device, with the same account.
>
> **Then:** The learner is taken to step 4 according to the agreed restoration rule.

The scenario above is concrete enough to discuss, yet still prompts checking whether "taken to step 4" means **the start of step 4 or the point after finishing step 4**. Small details often uncover forgotten rules.

### Shared Language Is a Team Asset

If business says "saved progress," backend says "request accepted," and UI says "success," we must distinguish:

| Term | Business Definition to Align On |
| --- | --- |
| **Saving** | Request has been sent, without confirmation evidence yet |
| **Saved successfully** | Service has confirmed data met save conditions per agreed contract |
| **Save failed** | System determined the operation did not complete successfully |
| **Unknown outcome** | E.g., timeout: request may have processed, but caller received no confirmation |
| **Progress restored** | Learner sees state matching the persisted data |

**Do not automatically equate a timeout with definitely failing to save.** A request may succeed on the server while the response is lost. Display, retries, and overwrite protection require separate business and technical discussion.

## 3. Who Needs to Join the Discussion: Three Amigos

In BDD, **Three Amigos** usually denotes three **collaborative perspectives**, not necessarily strictly three individuals or three job titles:

- **Business/product:** Someone understanding the problem, value, priorities, and business rules. Could be the Product Owner, business analyst, or user representative.
- **Development/engineering:** Someone understanding feasibility, architecture, data, integration, security, and cost of change.
- **Testing/quality:** Someone proactively seeking counterexamples, boundary cases, abnormal states, and ways to observe outcomes.

A Developer may contribute a testing perspective; a tester may deeply understand the business domain. The essence is **no critical perspective is missing**, not checking off three job titles on a meeting invite.

### Short Conversation Example

**Product Owner:** "Learners must be able to resume right where they left off."

**Developer:** "If the app sends a save request and the connection drops before receiving a response, we may not know whether the server wrote the data."

**Tester:** "Then can we show 'Saved' right when the button is clicked? What if the learner closes the page while status is uncertain?"

**Product Owner:** "We must not claim it is saved without confirmation. The learner needs to understand progress may not be synced yet and have an appropriate way to check again."

The exchange generates **a new rule and a test scenario**, rather than merely polishing wording. That is BDD's value before writing lots of code.

### How to Facilitate an Effective Discussion Session

1. Pick **one Product Backlog Item or slice** that is small enough.
2. Restate **the user and desired outcome**, avoiding starting with technical solutions.
3. Walk through **one normal example**, then situations that alter the outcome.
4. Ask "What condition would make this example no longer true?"
5. Record **rules, examples, open questions, and scope decisions**.
6. Finish once understanding suffices to choose the next step: proceed, split, ask the business, run a technical spike, or defer the item.

Do not turn every Three Amigos session into a rigid, long standing meeting. If everyone already understands and no major uncertainty exists, the conversation can be brief. If a major dependency surfaces, the useful step may be **an experiment or decision outside the meeting**, not further wordsmithing.

## 4. Example Mapping: Putting Rules, Examples, and Questions on One Table

**Example Mapping** is a lightweight conversation technique commonly used in BDD to structure understanding. A common layout uses four card types:

| Card Type | Content | Example |
| --- | --- | --- |
| **Story** | Item or goal under discussion | "Resume lesson from saved progress" |
| **Rule** | Something the system must obey in a context | "Only claim save succeeded once confirmed" |
| **Example** | A concrete scenario illustrating a rule | "Save request pending → display syncing" |
| **Question** | Something not yet decided or unknown | "If response is lost yet server saved, what is shown?" |

Colored index cards or specialized software are not required. A whiteboard, Markdown, or collaboration tool works fine as long as it is easy to view and edit.

### Example Mapping for the Save-Progress Feature

~~~text
STORY: Learner resumes from saved progress

RULE R1: Only confirm save success when service has confirmed
  EXAMPLE E1: Confirmed success -> display "Saved"
  EXAMPLE E2: Confirmation not received -> do not display "Saved"
  EXAMPLE E3: Save rejected -> display unsaved status

RULE R2: Restore according to validly persisted data
  EXAMPLE E4: Step 4 saved -> reopening displays position matching step 4
  EXAMPLE E5: No data -> open per agreed default behavior

QUESTION Q1: How does a timeout differ from a confirmed failure?
QUESTION Q2: Can stale data from another device overwrite newer data?
QUESTION Q3: If a learner intentionally replays an earlier lesson, what is the rule?
~~~

**R1 and R2 are related yet may warrant different slices.** R1 concerns status messaging; R2 concerns restoration. Q2 and Q3 could change multi-device synchronization design. The team should not cram every question into one story simply because all relate to "study progress."

### When Should You Split a Story?

Signs:

- A story contains multiple loosely coupled rules that cannot finish within a reasonable timeframe.
- Each rule involves different user roles, decisions, or data.
- An unresolved question could substantially alter architecture or scope.
- Some examples are already clear enough to deliver value while others require further investigation.

The output of Example Mapping can be **splitting items or reordering the Product Backlog**, not solely producing more tests.

## 5. Given–When–Then: Simple Syntax, Precise Thinking

**Given–When–Then** is a common structure for expressing examples:

- **Given:** Necessary context or initial state.
- **When:** Action or event triggering the behavior.
- **Then:** Observable outcome or rule that must hold.

Read as a clear story:

> **Given** the learner has confirmed saved progress at step 4.
>
> **When** the learner returns to the lesson using the same account.
>
> **Then** the system restores progress corresponding to step 4.

### Distinguishing Inputs, Triggers, and Outcomes

| Element | What to Describe | What to Avoid Overusing |
| --- | --- | --- |
| **Given** | Data and context relevant to the rule | Dozens of technical steps initializing database tables |
| **When** | A meaningful event/action | Every mouse click, animation wait, internal method call |
| **Then** | Observable, verifiable outcome | "Private function X was called three times" when business does not require it |

Not every behavior needs a direct human actor. A **system event** (such as a save-confirmation response) can also be a When. What matters is stating **the cause-and-effect link clearly**.

### A Good Scenario Does Not Narrate Every UI Detail

Weak example:

~~~text
Given I open Chrome
And I click the button with CSS selector "#save-button"
And I wait 1500 milliseconds
When I click the third element on screen
Then a div with class ".success-green" is displayed
~~~

This scenario is overly tied to DOM, colors, and fixed waits; it breaks easily on UI changes even when business behavior remains right.

Clearer example:

~~~gherkin
Scenario: Notification when save confirmation has not arrived
  Given the learner completed a study step
  And the progress-save service has not confirmed success
  When the learner views save status
  Then the system does not report progress was saved successfully
  And the learner sees an appropriate pending-confirmation status
~~~

The second example is **more independent of implementation**, though the developer/tester pair still must decide how to control service responses so tests remain repeatable.

## 6. Gherkin Is a Scenario Notation, Not All of BDD

**Gherkin** is a structured text syntax commonly used with tools like Cucumber. Common keywords include:

- **Feature:** Capability or group of behaviors described.
- **Rule:** A business rule to satisfy (when tooling supports this keyword).
- **Scenario:** One concrete example.
- **Given / When / Then:** Context, trigger, and outcome.
- **And / But:** Connects additional conditions in the same role.
- **Scenario Outline / Examples:** Expresses the same behavioral pattern across multiple data sets.
- **Background:** Shared context applicable to multiple scenarios in the same scope.

In the examples below, **English keywords** are used to match standard Gherkin tooling. Using localized keywords depends on tool support and configuration. Gherkin is not required to practice BDD: a clear table of examples can support conversations very effectively.

### Feature and Initial Scenarios

~~~gherkin
Feature: Study progress save status notification
  In order not to mistakenly think progress is preserved
  As an in-progress learner
  I want to know when saving actually succeeds

  Scenario: Service confirms save succeeded
    Given the learner completed step 4 of the lesson
    And the service confirmed step 4 progress was saved
    When the learner checks save status
    Then the learner sees the message "Progress saved"

  Scenario: Confirmation not yet received
    Given the learner completed step 4 of the lesson
    And the service has not confirmed progress was saved
    When the learner checks save status
    Then the learner does not see the message "Progress saved"
    And the learner is informed the save is not yet confirmed

  Scenario: Service rejects save
    Given the learner completed step 4 of the lesson
    And the service confirmed the save operation failed
    When the learner checks save status
    Then the learner is informed progress could not be saved yet
    And the system does not claim data has been preserved
~~~

These scenarios describe **observable behavior**. They do not themselves explain how the server emits confirmation states; the team must separately clarify API contracts and integration tests.

### Chosen Scenarios Should Illustrate Rules, Not Repeat Every Variant

If there are 200 input values yielding only three business outcome groups, writing 200 nearly identical scenarios makes specifications hard to read. Select **representative, boundary, exception, and high-risk** cases. Extra technical data combinations can be checked using unit tests or appropriate data-driven tests.

## 7. Scenario Outline and Example Tables

**Scenario Outline** is helpful when **the same rule** is tested across several distinct values. Example:

~~~gherkin
Feature: Displaying progress save status

  Scenario Outline: Message reflects save outcome
    Given the progress-save service has status "<status>"
    When the learner views the save message
    Then the displayed message is "<message>"

    Examples:
      | status    | message                               |
      | CONFIRMED | Progress saved                        |
      | PENDING   | Syncing, save not yet confirmed       |
      | REJECTED  | Unable to save progress               |
~~~

This is an **illustrative table of a display contract**, not a claim that the real system only has these three statuses. In reality, the team must clarify timeouts, authentication errors, cancelled requests, or late updates.

### When Not to Use Scenario Outline?

Do not merge behaviors with **different rules and reasons** into one giant table just to save lines. For example, access-permission validation, progress-conflict resolution, and status messaging may need **separate examples**, because each group explains a distinct business decision.

### Selected Example-Selection Techniques

| Technique | Question | Example |
| --- | --- | --- |
| **Equivalence partitioning** | Which inputs lead to the same rule? | CONFIRMED, PENDING, REJECTED |
| **Boundary values** | At which threshold does the outcome change? | Completing the final step vs. not yet completing it |
| **State transitions** | From which state to which state can the system move? | PENDING → CONFIRMED, PENDING → REJECTED |
| **Exceptions** | What if unauthorized or invalid data occurs? | Learner accesses another person's progress |
| **Event ordering** | What happens if events arrive late or repeat? | Confirmation of an older request arrives after a newer request |
| **Counterexamples** | Which scenario proves the current rule wrong? | UI shows success right after merely sending the request |

There is no need to apply every technique to every story. Prioritize examples with **potential to change design, reliability, or product decisions**.

## 8. From Business Rules to Reliable Test Data

A semantically right example can still turn into an unstable test if **test data or observation timing** is uncontrolled.

### Data Needs Business Meaning

Example:

~~~text
Learner: H1, validly logged in
Lesson: L1
Previously confirmed progress: step 3
Action: complete step 4
Save service result:
  Not yet confirmed -> PENDING
  Confirmed step 4 saved -> CONFIRMED
Expected outcome:
  Display "Progress saved" only after confirmation.
~~~

If the API merely accepts the request without persisting data, the team **must not simulate CONFIRMED** and use UI tests to claim the entire save flow works. UI tests can verify messaging; integration tests must verify confirmation semantics and restoration.

### Sources of Unstable Tests

- Direct reliance on a changing shared environment.
- Using uncontrolled real data or sensitive personal data.
- Assuming network operations finish within a fixed wait duration.
- Relying on test execution order to prepare state for a subsequent test.
- Failing to clean up data, causing reruns to yield different results.
- Mocking the entire system to the point real integration is no longer verified.

**Solution:** Establish independent test data, use controlled clocks/stubs/fakes where sensible, wait on observable conditions, and maintain integration tests with real components at critical boundaries.

### BDD Does Not Permit Bypassing Safety Constraints

When scenarios involve learner accounts, do not use unauthorized real data or bypass authentication to "make testing easier." Use **synthetic data, test accounts, least privilege**, and verify data-protection conditions per policy.

## 9. When Multiple Examples Relate: States and Event Sequences

Asynchronous systems often have rules more complex than a single input.

### An Illustrative State Diagram

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Pending: Learner completes step
    Pending --> Confirmed: Valid save confirmation received
    Pending --> Rejected: Save rejection result received
    Pending --> Unknown: Wait timed out without known result
    Unknown --> Confirmed: Check shows already saved
    Unknown --> Rejected: Confirmed definitely not saved
    Confirmed --> Pending: New progress change occurs
    Rejected --> Pending: Retry save per policy
~~~

**The diagram is only an example model**, not a standard state machine for every application. The team must confirm whether "Unknown" is a business state to display, how the system rechecks, and when retries are allowed.

### Three Scenarios Worth Separating for Discussion

1. **Lost response:** Server saved, yet client does not know. Must not assume "failed" without evidence.
2. **Duplicate requests:** Learner clicks save multiple times or client retries. System needs rules preventing unintended duplicate effects, often involving idempotency.
3. **Late stale response:** An older progress-save request finishes after a newer one. Must decide what constitutes a valid update; do not blindly assume "take the highest step number" if learners can intentionally revisit earlier lessons.

These questions may merit **separate items or technical spikes** before expanding to multi-device support. BDD surfaces risks early; it does not guarantee every hard problem is solved with a few lines of Gherkin.

## 10. Automating Examples: Choosing the Right Verification Layer

In practice, automating BDD checks can happen across **multiple layers**:

| Layer | Example to Prove | Benefit | Limitation |
| --- | --- | --- | --- |
| **Domain / unit** | With PENDING, never produce "Saved" message | Fast, few dependencies, easy to localize errors | Does not prove API actually saved real data |
| **Service / API** | Send save request, read progress back per contract | Verifies service and data flow | Does not prove UI display or user interaction |
| **Contract** | Client/server agree on statuses and response semantics | Catches incompatible contracts | Does not verify entire end-to-end journey |
| **UI / end-to-end** | Learner interacts and sees accurate restored status | Close to actual user journey | Often slow and sensitive to environment |
| **Post-release observation** | Do learners lose progress and get confused less often? | Checks real value and operational reliability | Does not replace pre-release testing |

**Not every business scenario needs to run through a browser.** If a rule can be verified at domain/service level with clear signals, running everything through the UI raises cost, wait time, and test flakiness. Critical journeys still warrant selective end-to-end verification.

### Java/JUnit Example: Verifying Display Rules

We use a small pure function to illustrate an agreed rule. **The code only models status display**, without implementing real persistence.

~~~java
enum SaveState {
    CONFIRMED,
    PENDING,
    REJECTED
}

final class SaveStatusText {
    private SaveStatusText() {}

    static String from(SaveState state) {
        return switch (state) {
            case CONFIRMED -> "Progress saved";
            case PENDING -> "Syncing, save not yet confirmed";
            case REJECTED -> "Unable to save progress";
        };
    }
}
~~~

Corresponding tests in JUnit Jupiter:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class SaveStatusTextTest {
    @Test
    void pendingMustNotClaimSaved() {
        assertEquals(
            "Syncing, save not yet confirmed",
            SaveStatusText.from(SaveState.PENDING)
        );
    }

    @Test
    void confirmedCanBeShownAsSaved() {
        assertEquals(
            "Progress saved",
            SaveStatusText.from(SaveState.CONFIRMED)
        );
    }

    @Test
    void rejectedMustNotClaimSaved() {
        assertEquals(
            "Unable to save progress",
            SaveStatusText.from(SaveState.REJECTED)
        );
    }
}
~~~

The example uses **modern Java switch expressions** and JUnit 5 syntax. Running it requires a Java project, appropriate JUnit dependencies, and test configuration. Green tests only prove **the state-mapping function for given inputs**; an integration test must verify the service emits CONFIRMED only per real persistence rules.

### Gherkin and Step Definitions

In tools like Cucumber, each Gherkin step is **bound to executable code (step definitions)**. That code can prepare data, invoke the system, and assert outcomes. Avoid:

- Writing step definitions that merely print "pass" without verifying behavior.
- Stuffing all business logic into Gherkin step code so engineers cannot reuse it.
- Creating overly vague generic steps ("the system works properly") that hide what is observed.
- Using each step to manipulate individual DOM elements instead of speaking business language.

**Executable specifications must verify real behavior**; line counts of Gherkin do not guarantee that on their own.

## 11. BDD, TDD, and ATDD: Related but Not Identical

| Approach | Emphasis | Typical Question |
| --- | --- | --- |
| **BDD** | Collaboratively discovering and expressing meaningful behavior via examples, optionally automated | "In this situation, what must the learner observe?" |
| **TDD** | Technical test-first development cycle, typically Red–Green–Refactor | "What smallest test guides us to the right design and behavior?" |
| **ATDD (Acceptance Test-Driven Development)** | Agreeing on acceptance criteria and tests before or alongside implementation | "How do we know the item meets acceptance expectations?" |
| **Specification by Example** | Using concrete examples to create and maintain shared specifications | "Which examples clarify rules, exceptions, and scope?" |

These approaches **overlap**. A team may use BDD to clarify behavior, write acceptance criteria via ATDD, and use TDD to develop functions or services upholding those behaviors. Do not debate "which method a scenario belongs to" more than its value for decision-making.

### BDD Does Not Mean "Just Write Gherkin First"

If the Product Owner does not help clarify rules, Developers guess outcomes, testers automate, and everyone only watches green reports, the team can have **many BDD tests yet little shared understanding**.

Conversely, a team can practice BDD effectively using example tables and clear discussions even without adopting Cucumber. Proper automation keeps rules checked repeatably, yet **does not define the essence of the conversation**.

## 12. Acceptance Criteria, Definition of Done, and BDD Examples

Three concepts complement each other without replacing one another.

| Concept | Answers | Example |
| --- | --- | --- |
| **Acceptance criteria** | What are the specific behaviors or conditions of a Product Backlog Item? | "When the service has not confirmed saving, do not display a saved-successfully status." |
| **BDD example** | A concrete situation illustrating a rule and outcome | "Learner completes step 4; save response still pending; UI shows syncing." |
| **Definition of Done (Scrum)** | What quality standard must an Increment meet to be considered complete? | Appropriate tests, integration, data controls, and quality meeting team/org standards |

A Product Backlog Item can pass three BDD scenarios yet **still fail the Definition of Done** if essential integration tests or security standards are unmet. Conversely, a clean technical pipeline does not guarantee the team chose **the right value-creating behavior**.

### Is a "Definition of Ready" Needed?

Some teams use criteria to refine PBIs before selecting them, yet **Definition of Ready is not an official commitment of the Scrum Guide**. BDD and Example Mapping help the team assess understanding and uncertainty; they should not become rigid approval gates forcing all learning to happen before the Sprint.

### Acceptance Examples Are Not Immutable Contracts

When users or the team uncover new evidence, the Product Owner and Developers can discuss and adjust scope or examples appropriately. Changes must be **transparent, explain their rationale, and protect shared goals**, never silently tweaking tests just to make the build green.

## 13. Limitations of BDD and Additional Verification Responsibilities

BDD helps describe behavior, yet **does not automatically cover every quality attribute**:

- **Performance:** Response times when many learners study concurrently.
- **Security:** Only authorized accounts may view or modify progress.
- **Resilience:** Service continues or recovers after infrastructure failures.
- **Accessibility:** Status notices can be perceived by users relying on assistive technologies.
- **Data consistency:** Progress is not overwritten wrongly under multiple updates.
- **Observability:** Logs, metrics, and signals exist to catch real errors.
- **Regulation/compliance:** Personal data is processed per applicable policy.

Some conditions can be framed as BDD examples, yet generally require **specialized testing, risk analysis, operational observability, and engineering policies**. Do not cram every non-functional requirement into a long Gherkin scenario.

### Explicitly Document Example Scope Boundaries

An example "restore progress after reload on the same device" **does not prove** "offline sync across all devices." When conflict-resolution rules do not yet exist, record them as **open questions** instead of letting default code behavior fill the gap.

### Green Scenarios Do Not Prove Outcomes

Even when all acceptance tests pass, learners might still misunderstand the phrase "syncing." Real feedback and usage behavior must be observed; BDD provides a **feedback loop on correctness**, not a full substitute for **the feedback loop on value**.

## 14. End-to-End Scenario: Clarifying the Progress Feature Across Three BDD Cycles

**Hypothetical context:** An online learning platform receives reports of learners losing progress or mistakenly believing saves succeeded. The Product Goal is helping learners resume study reliably. The Product Owner picks a small slice: accurately reporting save status and restoring confirmed progress on the same account when online.

### Cycle 1 — Discovering the Real Need

An initial request:

> "Add a save-progress notification when the learner finishes a step."

The team discusses and records:

| Finding | Type | Impact |
| --- | --- | --- |
| Learners only need confidence finished work won't be lost | **Goal** | Focus on reliability, not just pretty UI |
| UI currently reports success right when the request is sent | **Risky wrong assumption** | Must distinguish sending a request from save confirmation |
| Service may respond slowly | **Technical uncertainty** | Need to clarify unconfirmed state |
| Learners want to know when to retry | **Need** | Design clear messaging and appropriate actions |
| Multi-device sync rules unclear | **Out-of-first-slice question** | Record and review separately |

The most important output is not document count, but **an agreed rule**:

> Only state "Saved" once the system has valid save confirmation; when outcome is unknown, communicate honestly without assuming success.

### Cycle 2 — Formulating Examples and Splitting

The team creates three typical examples:

| Scenario | Confirmed Outcome | What Must Not Happen |
| --- | --- | --- |
| Service confirms save | Display "Progress saved" | Do not keep showing a false pending state |
| Request pending / unknown outcome | Indicate not yet confirmed | Do not claim it is saved |
| Service confirms rejection | Indicate unable to save yet and appropriate next steps | Do not let users think data is preserved |

After discussion, the team realizes several **multi-device sync** questions can wait. The first slice must still maintain accurate notifications and protect related data. The Product Owner updates the Product Backlog, and Developers identify how to test.

### Cycle 3 — Automating Verification and Gathering Feedback

Developers and testers:

1. Write domain tests for status display rules.
2. Write contract tests distinguishing server statuses.
3. Run integration tests saving/reading data on the same account.
4. Test timeout, network loss, or delayed responses in a controlled environment.
5. Select one or a few end-to-end UI tests for the critical journey.
6. Integrate changes via CI and evaluate against the Definition of Done.

Once the Increment meets quality standards, the team can roll it out to a suitable pilot scope per release procedures. In Sprint Review, stakeholders try the scenarios. A learner remarks: "I still don't know if 'syncing' means it's safe to close the page." The team records this, clarifies, and considers a new business example.

### What Changed Across the Three Cycles

| Before Discussion | After Example-Based Clarification |
| --- | --- |
| "Progress save notification" was a vague feature name | Has a confirmation rule and three concrete cases |
| Frontend and backend guessed what "success" meant | Both use a verified status contract |
| Tests only checked that a notice appeared | Tests verify the notice **matches actual save outcome** |
| All capabilities lumped into one huge progress epic | Has an initial slice and deferred questions |
| Feedback mostly arrived when learners complained | Feedback arrives in conversation, automated checks, and pilot trials |

**BDD's value lies in the chain conversation → clarification → verification → further learning**, not the number of Gherkin scenarios created.

## 15. Integrating BDD with Scrum

In Scrum, BDD can help the Scrum Team **turn Product Backlog Items into behaviorally accurate Increments**, without replacing Scrum's accountabilities or events.

### Product Backlog Refinement

The Product Owner and Developers can collaborate with domain/testing perspectives to:

- Clarify the value and rules of priority PBIs.
- Pick typical examples plus high-risk scenarios.
- Identify uncertainties affecting estimates or ordering.
- Split items into slices that can be completed, verified, and delivered.

Product Backlog refinement is an ongoing activity as needed, **not an official Scrum event** in the Scrum Guide 2020.

### Sprint Planning

The Scrum Team defines **why the Sprint is valuable**, selects suitable items, and Developers plan execution. BDD examples help assess whether a slice is understood well enough to start and how completion will be proved. However, **the Sprint Goal is not a total count of Gherkin scenarios**.

### During the Sprint

Developers use examples to design, write tests, integrate, and adjust plans when unknowns arise. Daily Scrum inspects progress toward the Sprint Goal; it is **not a status meeting to read scenario counts to the Scrum Master**.

### Sprint Review and Retrospective

**Sprint Review:** The Scrum Team and stakeholders inspect the actual Increment, examine business outcomes, and adapt the Product Backlog. BDD examples help demonstrate supported scenarios, yet Review should not become a marathon test-runner demo devoid of value discussion.

**Sprint Retrospective:** The team evaluates whether BDD reduced misunderstandings, rework, and clarification waits, then tries improvements to collaboration.

The **Product Owner** remains accountable for value and Product Backlog management; **Developers** for creating the Increment and quality; the **Scrum Master** for Scrum Team effectiveness. BDD is a **collaborative and engineering practice**, creating no new role with authority over these accountabilities.

## 16. Combining BDD with Kanban, Lean, and XP

### Kanban and Lean: Clarifying Early So Work Does Not Sit Waiting

A Kanban workflow might look like "Ready → In Progress → Review → Testing → Done." If many cards block due to unclear business rules, BDD surfaces and resolves **wait sources** before work goes deep into development.

This does not mean the team must write **every example for the entire project upfront**. Per Lean, clarify **just in time, just enough for a valuable slice**, gather feedback, and adapt; avoid waste from detailing specifications for items that may never be built.

### XP and TDD: A Feedback Loop from Business to Code

BDD helps the whole team pick **needed behaviors**. TDD helps Developers implement small steps and protect design with tests. Pair programming supports discussing rules and boundary cases right while coding. Continuous Integration ensures checks run regularly.

~~~mermaid
flowchart LR
    A["Agreed business examples"] --> B["Acceptance / rule checks"]
    B --> C["TDD and small-slice development"]
    C --> D["CI + quality checks"]
    D --> E["Usable Increment"]
    E --> F["User / operational feedback"]
    F --> A
~~~

### Do Not Create a New Bottleneck Out of Automation

If writing one Gherkin scenario requires three layers of approval, an expensive UI environment, and 30 minutes per tiny change, the suite can **slow the feedback loop**. Ask:

- Can the rule be verified faster at the domain/service layer?
- Is browser end-to-end needed for every data combination?
- Which examples carry long-term value worth keeping?
- Can test data and environments be managed more efficiently?

Effective BDD means **right behavior, timely feedback, and reasonable maintenance cost**.

## 17. Managing Specifications and Tests When Requirements Change

Business examples should reflect **current agreed understanding**, not immutable documents. When the Product Owner adjusts scope or users reveal an old assumption was wrong, the team must update both scenarios and test code.

### A Transparent Specification-Update Process

1. Confirm the **evidence or rationale** for changing a rule.
2. Separate **wrong old behavior** from **newly added behavior**.
3. Discuss new illustrative examples with relevant perspectives.
4. Update acceptance criteria and executable scenarios.
5. Update product and tests at appropriate layers.
6. Rerun regression checks, ensuring still-valid rules remain intact.
7. Record key decisions or impacts to communicate to stakeholders.

### Do Not Edit Tests Just to Make the Pipeline Green

When a BDD check fails, at least three possibilities exist:

- **Product is wrong** relative to agreed behavior.
- **Specification is outdated** because rules intentionally changed.
- **Test is broken** due to environment, data, or automation issues.

The team must find the root cause. Deleting or loosening assertions just to get a green build can hide a real product defect. Conversely, keeping outdated scenarios creates waste and misleading information.

### Keep Examples Organized So Newcomers Can Read Them

Avoid a repository of thousands of duplicate scenarios. The team can:

- Group scenarios by **rule or product capability**.
- Name scenarios after behaviors, not merely ticket IDs.
- Keep Given sections short, containing only necessary context.
- Use Scenario Outline when one rule applies across multiple data sets.
- Push detailed technical combinations down to unit/integration tests.
- Retire redundant examples that no longer provide new signal.

A high-quality specification suite is **easy to understand, linked to business intent, and reliable when run**, not necessarily the one with the most files.

## 18. Common Anti-Patterns When Applying BDD

| Anti-Pattern | Why Harmful? | How to Improve |
| --- | --- | --- |
| **BDD = buying a Gherkin tool** | Syntax without shared understanding | Start from discussing rules and examples |
| **Tester writes all scenarios alone** | Lacks business and engineering perspectives | Involve needed perspectives at the right time |
| **Writing scenarios after coding just to legitimize it** | Misses chance to catch misunderstandings early | Discuss examples before or alongside development |
| **Given–When–Then describes clicks/selectors** | Scenarios break easily on UI edits | Write in terms of observable behavior |
| **One scenario spans a multi-month journey** | Hard to read, diagnose, and slow to run | Split by rule and valuable slice |
| **Hundreds of nearly identical examples** | Raises maintenance cost and noise | Pick representative, boundary, and high-risk cases |
| **Every example runs through the UI** | Slow and unstable suite | Use appropriate domain/API/contract layers |
| **Mock everything, zero integration tests** | Green tests while real contracts fail | Verify critical boundaries |
| **Reverse-engineering business rules from existing code** | Risks automating buggy behavior | Confirm expected behavior with authorized people |
| **Timeout assumed to mean save failed** | Can misreport data state | Separate "unknown outcome" and verification rules |
| **Running only happy-path examples, skipping exceptions** | Bugs surface only in real usage | Hunt counterexamples, states, and dependencies |
| **Treating Gherkin as the entire Definition of Done** | Skips security, performance, integration, and quality | Combine specific criteria with DoD |
| **Editing scenarios to mask failing tests** | Loses bug evidence and transparency | Identify wrong product, stale spec, or broken test |
| **Forcing long BDD meetings for every PBI** | Increases queues and coordination overhead | Scale conversation to uncertainty and risk |
| **Measuring only scenario count** | Encourages ceremonial tests | Evaluate shared understanding, feedback speed, and quality |

## 19. Measuring Effectiveness of Behavior Communication and Feedback Loops

BDD should be evaluated by its ability to **reduce misunderstandings and generate reliable feedback**, not by feature file count.

| Signal | Question to Answer | Caution |
| --- | --- | --- |
| **Requirement clarification wait time** | How long are PBIs blocked waiting on missing rules? | Do not force-close questions before decisions exist |
| **Defects from business misunderstandings** | Are late-discovered behavioral bugs decreasing? | Defect classification must remain consistent |
| **Rework after testing/acceptance** | Do early examples reduce late changes? | Do not blame every change on lacking BDD |
| **Pipeline feedback time** | Is verification fast enough to use frequently? | Fast yet low-quality tests are useless |
| **Test stability** | Do failing scenarios genuinely signal issues? | Flaky tests lead people to ignore warnings |
| **Readability** | Can Product Owner, tester, and Developer explain the rules? | Do not measure merely by page counts |
| **Cycle time, WIP** | Does work block less and reach Done faster? | Account for differing item sizes and risks |
| **User outcomes** | Does the built behavior solve the need? | Outcomes are influenced by multiple factors |

### A Conditional Improvement Experiment

The team notices many defects are discovered only after UI and API integration. They pilot **short Example Mapping sessions for PBIs with complex state rules** for two Sprints.

~~~text
Hypothesis:
  Clarifying risky rules and examples early
  will reduce decision waits and integration misunderstanding bugs.

Scope:
  Select 3-5 PBIs with multiple states/exceptions;
  do not force long rituals onto every task.

Change:
  Discuss business, development, and testing perspectives together;
  record rules, examples, and questions;
  automate key examples at suitable layers.

Observation:
  Frequency of re-asking business rules,
  blocked duration, behavioral defects,
  test duration and stability,
  post-delivery feedback.

Review:
  End of each Sprint and after two Sprints;
  keep, adjust, or stop based on evidence.
~~~

One cannot be certain all improvement came from BDD: better story slicing, stable environments, or experienced staff also influence results. **Record context and observe across multiple cycles**.

## 20. Practice Exercises: From Vague Requirements to Verifiable Specifications

**Context:** An online learning platform must help learners resume from saved progress; currently, a bug displays "Saved" before system confirmation.

### Exercise 1 — Finding Business Questions

Initial requirement:

> "After a learner finishes a step, the system automatically saves progress and displays a notification."

List at least **six questions**. Hints:

1. At what exact moment is "finishing a step" determined?
2. When is the word "Saved" allowed?
3. If the network drops right after the action, what is displayed?
4. If the server finishes processing yet the response is lost, how does the system learn the outcome?
5. If the user reloads the page while pending, which state is restored?
6. If an old request arrives late, how does the system prevent overwriting newer progress?
7. How are permissions protected against viewing/editing another account's progress?
8. Does the first slice need offline or multi-device support?

**Open answer:** Good questions are those capable of changing behavior, scope, risk, or verification criteria—there is no single fixed set.

### Exercise 2 — Creating an Example Map

Fill in the table:

| Card | Content to Fill |
| --- | --- |
| **Story** | Learner knows whether progress is saved and resumes safely |
| **Rule 1** | ... |
| **Example 1** | ... |
| **Example 2** | ... |
| **Rule 2** | ... |
| **Example 3** | ... |
| **Question 1** | ... |
| **Question 2** | ... |

**Hint:** Rule 1 could be "report success only upon confirmation." Rule 2 could be "restore accurately from saved data." Open questions can involve timeouts or conflicts; do not invent answers if the business has not decided.

### Exercise 3 — Writing Given–When–Then Scenarios

Write three scenarios covering:

- Service confirms save succeeded.
- Request is currently pending.
- Service confirms save rejected.

Each scenario needs clear **Given, When, Then** and must avoid CSS selectors or fixed waits. Then discuss with a domain expert which exact messages are approved.

### Exercise 4 — Looking for Counterexamples

Someone proposes the rule:

> "If the save request returns HTTP 200, always show 'Saved'."

Ask:

1. Per the API contract, what does HTTP 200 confirm: request accepted or durable save?
2. If the response is lost yet the server saved, how should the UI handle it?
3. If an older request receives its response after a newer one, which status is right?
4. At **which layer** do tests prove the API contract truly holds?
5. Should the Product Owner be consulted on the business rule before deciding?

**Key point:** BDD scenarios cannot substitute for defining contracts and data sources of truth.

### Exercise 5 — Classifying Test Layers

| What Needs Proof | Suggested Layer | Why? |
| --- | --- | --- |
| PENDING does not generate a "Saved" message | **Unit/domain** | Display rule can be verified fast |
| API confirms only per real save semantics | **Service/API + integration** | Must verify data source and persistence |
| Client/server share status codes | **Contract** | Catches contract mismatches |
| Learner reloads and restores exact progress | **Selective end-to-end** | Journey spans multiple components |
| Learners understand "syncing" status | **Usability check / real feedback** | Automated tests do not fully measure user comprehension |

Explain why **you should not run UI tests for every data combination**, nor mock every layer.

### Exercise 6 — Designing a Two-Sprint Improvement

Suppose over three recent Sprints, the team had to rework save-progress logic repeatedly due to mismatched rule understanding among PO, backend, and frontend. Design a BDD experiment:

- Select PBIs with complex states or exceptions.
- Invite business, development, and testing perspectives.
- Use Example Mapping to record rules, examples, and questions.
- Automate a few high-value scenarios at appropriate layers.
- Measure clarification wait time, behavioral bugs, rework, and test stability.
- Review outcomes at Retrospective and decide whether to continue or adjust.

**Success is not writing many scenarios**, but the team sharing behavioral understanding, catching errors early, and delivering higher-quality Increments.

## 21. Checklist for Communicating Behavior with Business Examples

- [ ] Start from **users, value, and problems**, not just a list of components to build.
- [ ] Include **business, development, and testing perspectives** for important rules.
- [ ] Distinguish **goals, rules, examples, assumptions, and open questions**.
- [ ] Every example has **context, event, and observable outcome**.
- [ ] Scenarios use **business language**, avoiding DOM details or internal methods unless needed.
- [ ] Include **typical, boundary, and exception** examples proportional to risk.
- [ ] Unresolved questions are **assigned to authorized decision-makers**, never silently guessed.
- [ ] Scope and what is **excluded** from the slice are stated explicitly.
- [ ] Acceptance criteria and examples support **behavioral alignment**, not replace Definition of Done.
- [ ] Automated examples sit at the **appropriate test layer**, avoiding pushing everything through UI.
- [ ] Tests use trustworthy, independent data and **do not expose sensitive information**.
- [ ] Passing tests are understood within their scope of proof; integration checks exist at required boundaries.
- [ ] When rules change, **specifications and tests** are updated with rationale.
- [ ] Team does not delete assertions to hide defects or retain stale examples forever.
- [ ] Outcomes are evaluated via **shared understanding, feedback time, quality, and user outcomes**, not scenario counts.

## 22. Self-Check Questions

1. What problem does BDD solve before a Developer starts writing code?
2. Why is BDD not synonymous with using Cucumber or Gherkin?
3. How do discovery, formulation, and automation relate?
4. Is Three Amigos three mandatory job titles or three perspectives? What are they?
5. What types of information does Example Mapping help distinguish?
6. How does a valuable user story differ from a Given–When–Then example?
7. What should Given, When, and Then describe, and what dependencies should they avoid?
8. When is Scenario Outline appropriate, and when should scenarios be split?
9. Why cannot a timeout automatically be treated as a guaranteed save failure?
10. Which examples need testing when stale responses arrive late or actions repeat?
11. Does a unit test for the CONFIRMED message prove the server durably persisted data? Why or why not?
12. How do BDD, TDD, and ATDD differ in emphasis?
13. How do acceptance criteria differ from Definition of Done?
14. Why can a BDD scenario running through the UI be slower and more brittle than domain/API checks?
15. How do you distinguish an outdated specification, a broken test, and a product defect?
16. Through which mechanisms can BDD support Product Backlog refinement, Sprint Planning, and Sprint Review?
17. When should an open question be split into a research item or spike?
18. Which signals are more useful than Gherkin file counts for evaluating BDD effectiveness?

**Takeaway:** **BDD is a collaborative activity to discover and agree on expected behavior through business examples**, not merely a syntax or testing toolset. People who understand product, development, and quality jointly identify **rules, typical scenarios, exceptions, and unknowns**; express them as observable examples; and automate suitable examples for early feedback. Use BDD to **clarify user stories, reduce misunderstandings, build reliable Increments, and adapt from real outcomes**—not to turn user needs into hundreds of unreadable scenarios or a green test report that is semantically wrong.
