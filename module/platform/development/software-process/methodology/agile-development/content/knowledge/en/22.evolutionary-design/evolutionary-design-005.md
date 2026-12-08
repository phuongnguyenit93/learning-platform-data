# Keeping Simplicity and Avoiding Pre-Built Unproven Capabilities

A team developing an online learning platform receives a requirement: **"Learners want to resume a lesson from their saved position."** Before delivering a first version for users to try, the team plans a plugin system supporting multiple course types, multi-device offline synchronization, customizable conflict resolution strategies, and a configuration UI for partners who have not signed contracts yet. The plan sounds "future-ready," yet the learner's simple need remains unsolved.

**Evolutionary design** asks a pragmatic question:

> Given the needs and constraints **supported by evidence**, what is the **simplest design that remains correct, safe, understandable, and adaptable**?

Instead of predicting every change, the team builds a **valuable slice**, verifies behavior, learns from feedback, and improves structure as new needs emerge. Two related principles often mentioned are **KISS (Keep It Simple)** and **YAGNI (You Aren't Gonna Need It — do not build upfront what lacks proven demand)**. However, neither permits dropping tests, security, design, or reliability merely to write shorter code.

This lesson belongs to the **Evolutionary Design** chapter in the **AGILE_DEVELOPMENT** module, linking Agile principles of early feedback, incremental software delivery, and continuous improvement with user stories, the Product Backlog, Scrum, Kanban, XP, and workflow measurement.

**Learning objectives:** After this lesson, you will be able to distinguish simplicity from sloppiness; detect designs built on future assumptions; evaluate when to and when not to abstract; use testing, refactoring, and continuous integration to evolve safely; handle hard-to-reverse architectural decisions; and evaluate design using product outcomes, quality, and adaptability.

## 1. "Simple" Does Not Mean "Fewest Lines of Code"

A program with very few lines that is hard to understand, lacks tests, and can corrupt data **is not good simple design**. Simplicity must be judged by the **costs of understanding, changing, verifying, operating, and protecting behavior** across the entire system.

| Interpretation | Example | Assessment |
| --- | --- | --- |
| **Fewest lines of code** | One long function containing every business branch | Fewer files, yet hard to modify and test |
| **Few unnecessary parts** | Not building a plugin framework when only one progress format exists | Reduces relationships to understand |
| **Clear intent** | Function name expressing the rule against overwriting confirmed progress | Helps others edit safely |
| **Few future assumptions** | Supporting one device in the first slice per agreed scope | Avoids investing before knowing demand |
| **Sufficient quality** | Risk-appropriate tests, error handling, and data protection | Never trades correctness for short-term savings |
| **Verifiably easy to change** | Clear boundaries, reliable tests, and small edits | Supports evolutionary design |

### Two Different Kinds of "Simple"

**Approach A:** The system always displays "Saved" as soon as the user clicks the button. That is a very short statement, yet **wrong** if the network drops or the API has not confirmed.

**Approach B:** The system distinguishes **saving, confirmed, and unable to save**, tests every state, and informs the user accurately. Approach B is longer, yet **simpler in business meaning and easy to protect with tests**.

**Principle:** Seek the **least complex design among those meeting behavioral and quality standards**, not the code with the fewest characters.

## 2. KISS, YAGNI, and Simple Design in XP

### KISS — Avoid Complexity That Adds No Value

**KISS** encourages choosing solutions that are easier to understand and carry fewer dependencies **when options meet the same requirement with appropriate quality**.

For example, mapping a confirmed save state to a message via clear rules can be simpler than a dynamic event engine with a messaging plugin system. Conversely, using a stable library solving a hard problem cleanly can be **simpler than re-implementing that mechanism yourself**.

### YAGNI — Without Evidence, Do Not Pre-Build the Future

**YAGNI**, commonly associated with XP, reminds teams not to implement capabilities lacking current need or strong evidence merely to prepare for **a speculative future scenario**.

For example:

- **Needed now:** Learners reliably save and restore progress on the same device.
- **Might be needed:** Offline sync across multiple devices, resolving conflict types.
- **Decision:** Finish the current slice, document unknowns, and clarify multi-device support when genuinely prioritized.

YAGNI does not demand perfect market metrics for every decision. **Known security constraints, data correctness, mandatory contracts, and severe architectural risks** can require upfront investment before users see them directly.

### Simple Design — Clear Enough, Good Enough

In the XP tradition, simple design is commonly guided by four criteria:

1. **Important tests for current behavior pass**.
2. **Code clearly expresses intent**, helping others understand why it exists.
3. **Avoids unnecessary duplication of knowledge or rules**.
4. **Adds no elements, states, or mechanisms beyond current needs**.

These are guiding heuristics, not mechanical formulas. Removing duplication via a complex inheritance hierarchy can work against simplicity if two snippets merely look syntactically alike by coincidence.

| Idea | Question | Example decision |
| --- | --- | --- |
| **KISS** | Is there a less complex way to reach the same goal? | Use clear state rules instead of a configuration engine |
| **YAGNI** | Is this a confirmed need or a future assumption? | Defer offline adapters while offline is out of scope |
| **Evolutionary design** | When evidence changes, can we adjust safely? | Tests, clear boundaries, and verified refactoring |

## 3. Identifying an Unproven Capability

Phrases that often lead to **speculative generality**:

> "Later we'll definitely have ten storage providers."
>
> "Let's build a generic workflow framework for all products upfront."
>
> "We don't have offline customers yet, but we should support every conflict strategy now."
>
> "Make every rule configurable so we never have to touch code again."

These proposals are not automatically wrong. The questions are **evidence, cost, and decision timing**.

| Status | Example | Reasonable response |
| --- | --- | --- |
| **Mandatory in current slice** | Only authorized accounts can read progress | Design and verify immediately |
| **Prioritized need** | Second-device sync is scheduled soon | Clarify rules and plan |
| **Signals exist, not needed yet** | Research hints at offline demand | Record hypothesis, priority trigger, and future change cost |
| **Pure imagination** | Someday ten partners might supply plugins | Do not build fully yet; monitor evidence |
| **Hard-to-reverse risk** | Data identifiers affect long-term migrations | Run bounded research and pick safe boundaries |

### Six Decision Questions

1. **Who needs** this capability and when?
2. **What evidence** supports it: users, contracts, regulations, measurements, or intuition?
3. If we **do not build it now**, is the current system broken or unsafe?
4. If the need arrives later, how large is the **cost of adding it then**?
5. Is this decision **hard to reverse** due to data, public APIs, or operations?
6. Is there a **small, low-cost preparation step** keeping options open?

Decisions may be **build now, defer, slice smaller, or run a bounded spike**. YAGNI does not always mean answering "no."

## 4. Separating Needs, Assumptions, Solutions, and Quality Conditions

One cause of overengineering is initial requirements bundling speculative technologies and scope.

| Information type | Example | Question to ask |
| --- | --- | --- |
| **Problem** | Learners lose progress when returning | What happens, and who is affected? |
| **Outcome** | Learners resume without redoing lessons | How will that outcome be observed? |
| **Assumption** | Everyone studies across multiple devices | Is there supporting data or feedback? |
| **Proposed solution** | Build a two-way sync engine with plugins | Is there a smaller option meeting the need? |
| **Mandatory constraint** | Only authorized accounts read progress | Where must this be verified in every slice? |
| **Quality condition** | Never misreport saves or lose data | What must tests/DoD protect? |

Illustrative user story:

> As a learner in progress, I want to return to my exact successfully saved position so I do not have to repeat completed parts.

The story does not mandate event sourcing, a message broker, or a plugin framework. Those techniques may fit other contexts, yet **require concrete justification from known needs and risks**.

### Two Extremes to Avoid

- **Overengineering:** Building sweeping, ops-heavy machinery to solve a small need.
- **Underengineering:** Skipping error handling, tests, permissions, or correctness for speed.

Evolutionary design seeks **just-enough investment**: neither solving nonexistent problems nor **borrowing quality debt unjustifiably**.

## 5. Defining a Small Enough Value Slice

**Assumed context:** The Product Goal is helping learners complete their first lesson and resume reliably. The team scopes a slice:

- One authenticated account, one device, online connectivity.
- Save **most recently completed step** under linear lesson rules.
- Restore **confirmed** progress.
- Never display success when save confirmation is uncertain.
- Maintain authorization and quality standards.

**Not included yet:** multi-day offline study, multi-device conflict sync, partner progress-policy configuration UI, and customizable workflow engines.

### Key Business Examples

~~~gherkin
Feature: Save and restore learner progress

  Scenario: Restore confirmed saved data
    Given the learner is confirmed to have completed step 4
    When the learner reopens the lesson with the same account
    Then the system restores progress corresponding to step 4

  Scenario: Do not claim success before confirmation
    Given the learner just completed step 5
    And the service has not confirmed progress was saved
    When the learner views status
    Then the UI does not show "Progress saved"
    And the learner sees that saving is not yet confirmed

  Scenario: Reject out-of-range completion events
    Given a lesson has only 8 steps
    When the system receives a request to complete step 12
    Then the system rejects the invalid request
~~~

The team still must clarify whether "restore step 4" means starting step 4 or the position after step 4. **BDD surfaces ambiguities; writing scenarios never turns assumptions into facts.**

### Good-Enough Design

One implementation direction includes:

1. Simple progress rules for **linear lessons**.
2. Reading/writing via the existing data store where appropriate.
3. Accurate save-state contracts.
4. Unit tests for rules, integration tests for read/write, and authorization checks.
5. An Increment meeting the Definition of Done.

What must be protected is **existing behavior**, not an immutable initial architecture.

## 6. Java Example: Current Rules Instead of a Speculative Framework

Suppose within **confirmed scope**, lessons are linear and completed progress **never decreases**: stale events cannot erase completed steps. This rule does not automatically apply to branching lessons, intentional resets, or multi-device sync.

A concise implementation:

~~~java
public final class ProgressPolicy {
    private ProgressPolicy() {
    }

    public static int recordCompletedStep(
            int currentCompleted,
            int newlyCompleted,
            int totalSteps) {

        if (totalSteps < 1
                || currentCompleted < 0
                || currentCompleted > totalSteps
                || newlyCompleted < 1
                || newlyCompleted > totalSteps) {
            throw new IllegalArgumentException("Invalid lesson step");
        }

        // Allow completing the next step or re-recording an earlier step.
        if (newlyCompleted > currentCompleted + 1) {
            throw new IllegalArgumentException("Cannot skip steps");
        }

        return Math.max(currentCompleted, newlyCompleted);
    }
}
~~~

This method expresses only **linear progress rules**. It does not handle permissions, durable storage, concurrency, UI, or networking. In a real application, those concerns must be designed and verified at appropriate boundaries.

### Why Avoid a Chain of Factories and Registries Right Now?

~~~text
ProgressPolicyPlugin
  -> ProgressPolicyRegistry
     -> ProgressStrategyFactory
        -> ReflectionLoader
           -> ProgressPolicyResolver
              -> CurrentProgressPolicy
~~~

When only one policy exists, the structure above increases components and dependency paths **without adding valuable behavior**. Once a confirmed second lesson type appears, the team has evidence to design abstractions around **real differences**.

### Protecting the Rule with Tests

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import org.junit.jupiter.api.Test;

class ProgressPolicyTest {
    @Test
    void completesNextStep() {
        assertEquals(4,
            ProgressPolicy.recordCompletedStep(3, 4, 8));
    }

    @Test
    void oldEventDoesNotLowerProgress() {
        assertEquals(4,
            ProgressPolicy.recordCompletedStep(4, 3, 8));
    }

    @Test
    void cannotSkipAnUnfinishedStep() {
        assertThrows(IllegalArgumentException.class,
            () -> ProgressPolicy.recordCompletedStep(3, 6, 8));
    }

    @Test
    void cannotCompleteStepOutsideLesson() {
        assertThrows(IllegalArgumentException.class,
            () -> ProgressPolicy.recordCompletedStep(3, 12, 8));
    }
}
~~~

The example uses Java and JUnit Jupiter. Actually running it requires a Java project, JUnit dependencies, and test configuration; the snippets are illustrative. **Passing unit tests do not prove durable persistence, authorization, or concurrency handling are correct.**

## 7. When a Second Need Appears: Evolving by Evidence

Suppose after several Increments, the Product Owner confirms and prioritizes **two lesson types**:

- **Linear:** Complete steps 1, 2, 3 in sequence.
- **Branching:** Learners pick a branch; state tracks completed nodes; certain steps may be skipped per policy.

Now a single increasing step counter **no longer adequately expresses the domain**. That is a real reason to evaluate a new design.

### Evolving in Three Steps

**Step A — Keep existing behavior protected.** Tests for linear lessons continue running. The team uses business examples to clarify how branching lessons differ.

**Step B — Separate genuinely distinct concepts.** Do not cram branching progress into one integer or add dozens of boolean flags.

**Step C — Create a shared abstraction only when a meaningful contract exists.** If both progress types share real behavior, consider a suitable interface; if they differ deeply, keeping separate models can be simpler.

~~~text
LessonProgress
  |
  +-- LinearProgress
  |      completedStep, totalSteps
  |
  +-- BranchProgress
         completedNodeIds, selectedBranch

ProgressApplicationService
  -> applies rules per identified lesson type
  -> enforces permissions and durable persistence
~~~

This is a **conceptual diagram**, not a requirement to create an inheritance tree. Separate data types and clear functions can outperform an overly generic interface.

### "Waiting for the Second Case" Is Not a Rigid Law

With only one case, teams usually **guess** what will vary. With two real cases, they know what is shared and what differs. Yet you do not always have to wait for exactly two use cases before creating an interface: boundaries to external systems or confirmed control needs may warrant one immediately. Conversely, three use cases still do not automatically demand a framework.

## 8. Refactoring Keeps Design Simple Over Time

**Refactoring** improves internal structure **without intentionally changing observable behavior**.

Examples:

- Renaming variables to reflect business intent.
- Splitting a long method into parts with clear responsibilities.
- Consolidating duplicated rules in places sharing the same reason to change.
- Separating access control checks from progress calculations.
- Removing unused wrapper layers.

~~~mermaid
flowchart TD
    A["Important behavior and tests exist"] --> B["Spot confusing or duplicated code"]
    B --> C["Choose one small structural change"]
    C --> D["Run necessary tests and integration"]
    D --> E{"Did unintended behavior change?"}
    E -->|Yes| F["Fix or revert the step just taken"]
    F --> C
    E -->|No| G["Integrate small change"]
    G --> H["Continue next slice / refactor as needed"]
~~~

| Refactoring | Rewriting |
| --- | --- |
| Typically small structural edits protected by tests | Can replace most of the implementation |
| Fast feedback, easy to isolate errors | Many behavior differences requiring verification |
| Preserves frequent integration | May need parallel migration plans |
| Fits improving existing structure | May be needed when the old foundation can no longer suffice |

Not every system can evolve purely via small refactors; large migrations are sometimes necessary. Still, **YAGNI is never a reason to delay refactoring** when current code is genuinely hard to understand or error-prone.

## 9. Testing and Technical Feedback Enable Safe Change

If every code edit requires manually testing the entire system, refactoring costs stay high and the team avoids change. For evolutionary design to work, you need a **fast, reliable feedback network**.

| Verification layer | What is protected | Limitations |
| --- | --- | --- |
| **Unit/domain** | Step rules and input validation | Does not prove real data is saved |
| **Contract** | Client–server status contract | Does not prove full user journeys |
| **Integration** | Reading/writing progress for the right account | Requires trustworthy environment/data |
| **Selective end-to-end** | In-progress → save → reload → restore | Slow and UI-fragile if overused |
| **Non-functional checks** | Authorization, concurrency, performance, recovery | Must be selected by risk |
| **Operational observability** | Real incidents and post-release behavior | Does not replace pre-delivery tests |

**TDD (Red–Green–Refactor)** builds one small behavior, writes minimal code, and improves structure. **BDD** aligns business, development, and testing perspectives on **desired behavior** before heavy investment. **Continuous Integration** surfaces integration failures sooner.

~~~text
User story / current need
  -> Discuss business examples
  -> Key tests
  -> Simple, sufficiently correct implementation
  -> Protected refactoring
  -> CI and integration tests
  -> Increment meeting Definition of Done
  -> User and operational feedback
  -> Update understanding / design
~~~

**Note:** Green tests prove what was checked within test scope; they do not prove every product assumption holds or every risk vanished.

## 10. Preparing for Change Differs from Pre-Building Every Change

Certain decisions create **optionality** without implementing speculative features right away:

| Small preparation step | Immediate benefit | What does not need building yet |
| --- | --- | --- |
| Clear domain concept names | Less confusion over states and rules | Domain-wide configuration framework |
| Regression tests | Protects existing behavior | Hundreds of scenarios without use cases |
| Separating authorization from progress rules | Protects safety and clear ownership | Custom authorization system for every partner |
| Semantically accurate API contracts | Lets UI and backend work now | Dozens of hypothetical API versions |
| Controlled data migrations | Protects existing data | Unused generic migration platform |
| Suitable incident recovery paths | Limits blast radius of current changes | Custom orchestration engine without demand |
| Brief architectural decision notes | Helps newcomers grasp current rationale | Documents forecasting every future architecture |

Do not pile on dozens of "small preparation steps" without checking total cost. **Every step still needs a reason and proportionate investment.**

## 11. Easily Reversible vs. Hard-to-Reverse Architectural Decisions

If YAGNI is misunderstood as "never think about the future in any form," teams create **data or API choices that are very hard to fix**.

| Decision type | Example | Guidance |
| --- | --- | --- |
| **Easy to reverse** | Internal helper names, organization of an unexposed module | Pick simple, measure, then adjust |
| **Hard to reverse** | User identifiers, high-volume data schemas, public APIs, permission models | Clarify requirements, verify risks and compatibility paths |

### Data Identifier Example

If progress is stored only by lesson ID, two learners taking the same lesson could overwrite each other's data. Omitting learner identifiers or authorization **is neither KISS nor YAGNI**: it is a **violation of current correctness and data protection**.

Conversely, designing an isolation system for hundreds of nonexistent tenants is speculative scope.

### Short Decision Note and Review Triggers

~~~text
DECISION:
  Store progress keyed by learner account and lesson.

RATIONALE:
  Restore each learner's exact data without cross-account reads.

CONSTRAINTS:
  Authorization, correctness, migration of existing data.

NOT INCLUDED:
  Offline sync or multi-device conflict resolution.

REVISIT WHEN:
  Product Backlog prioritizes confirmed new needs,
  or technical risks alter this decision.
~~~

You do not need a hundred-page architecture specification. What matters is **why the current choice fits, its bounds, and signals to revisit it**.

## 12. YAGNI Is Not a Reason to Skip Controls and Quality

The following can be **mandatory even when they produce no visible UI feature**:

- Authentication, authorization, and personal data protection.
- Input validation and business rules preventing corrupted data.
- Error handling, save confirmation, and required consistency.
- Integration tests at risky boundaries.
- Suitable incident detection and recovery capabilities.
- Confirmed performance, availability, and compliance requirements.
- Definition of Done standards for completed product work.

**Counter-example:** A team skips progress read authorization checks claiming "multi-tenancy is future scope." Privacy between two existing accounts **is not a future feature**.

In Scrum, the **Definition of Done** is the commitment for the Increment. An item lacking required quality **should not be counted as a completed Increment** merely because the UI looks demoable.

**Simplicity does not mean writing a custom security system.** Reusing proven, context-appropriate mechanisms can be simpler and safer than inventing another framework.

## 13. Evolving Data and APIs Without Breaking Running Systems

Once users exist, changing data can be harder to reverse than editing a Java class. Old and new app versions may run simultaneously, external services may call the current API, or progress records must stay accurate across transitions.

A helpful technique is **expand–migrate–contract**:

1. **Expand — compatible extension:** Add new fields or structures while old components continue functioning.
2. **Migrate — incremental transition:** Convert data and update readers/writers through controlled steps, measuring results and checking errors.
3. **Contract — safe cleanup:** Drop old structures only after confirming zero dependents remain and a recovery plan exists.

~~~mermaid
flowchart LR
    A["Active schema and API"] --> B["Expand: add compatible additions"]
    B --> C["Migrate: transition step by step"]
    C --> D["Reconcile data + monitor operations"]
    D --> E{"Any legacy dependencies left?"}
    E -->|Yes| C
    E -->|No| F["Contract: remove legacy parts safely"]
~~~

### Example: Improving Progress Storage

Initially each account–lesson pair stores a single completed step count. Once branching lessons genuinely gain priority, the team needs a way to represent completed nodes.

**Never** convert all data blindly in one step while components still rely on the old format. A controlled plan can:

- Add branching progress structures without breaking existing reads.
- Update the app to read by lesson type while preserving transition compatibility.
- Migrate relevant records and reconcile outcomes.
- Monitor errors, permissions, performance, and recovery paths.
- Remove legacy storage only after proving zero components still depend on it.

This pattern is **not mandatory** for every migration. For irreversible changes, evaluate backups, consistency, permissions, and operational rules. That is **protecting the present**, not overengineering.

## 14. Avoiding Premature Abstraction and Accidental Complexity

Abstraction helps when it shields a **real change boundary**. Created at the wrong time, it forces small requests through excessive files, classes, and policies.

### Signs of Speculative Abstraction

- Single-implementation interfaces existing mainly because "we might have many later."
- Factory, Manager, Resolver, and Registry classes doing little more than forwarding calls.
- Configuration flags for scenarios lacking users or clear behavior.
- Reflection, dynamic discovery, or event buses used for one simple, stable rule.
- Small business edits requiring changes across multiple layers tied to an unbuilt future.
- Newcomers unable to trace "learner clicks save → response" without mastering a whole custom framework.

A single-implementation interface **is not automatically wrong**. It can serve as an intentional boundary isolating external services, shielding the domain from technical coupling, or fulfilling a contract shared across teams. Ask **which problem it solves today**.

| Context | Design direction to consider |
| --- | --- |
| One rule, one implementation, low coupling | Concrete function/class, clear name, and tests |
| Two real variants sharing a stable contract | Consider an interface or strategy |
| Complex external service interaction | Clear adapter/boundary to keep domain free of infrastructure |
| Same business rule duplicated in multiple places | Consolidate into one source of truth when meaningful |
| Two snippets look syntactically similar yet change for different reasons | Likely leave separate for now |
| Variants with deeply different data and rules | Keep separate models; avoid vague shared interfaces |

### DRY Does Not Mean Merging Every Similar Snippet

**DRY (Don't Repeat Yourself)** helps when **the same knowledge or rule** is duplicated and copies risk drifting apart. If two code blocks look alike by coincidence yet change for different reasons, forcing them into one abstraction introduces **accidental coupling**: editing case A breaks case B.

### Cohesion and Coupling in Simple Design

- **Cohesion:** A component has a clear purpose, and its parts relate to the same responsibility.
- **Coupling:** How much one component must know about another's details.

Designs with clear names, focused responsibilities, and few unnecessary dependencies are typically **easier to change** than multi-layered designs built to satisfy an ideal textbook pattern. Yet reducing coupling via hundreds of unneeded adapters does not make code better either.

### A Self-Check Question

> If we remove this abstraction, would any active behavior or current quality requirement be lost? If we keep it, what real risk does the team reduce?

If you cannot answer, the abstraction may be a candidate to **defer or refactor away**.

## 15. Keeping the Ability to Pivot Without Building the Whole Future Product

Small choices can **preserve optionality** without developing speculative capabilities upfront.

| Future risk | Small step to consider | What does not need building yet |
| --- | --- | --- |
| Additional lesson types | Name progress concepts clearly; avoid binding UI to arbitrary schemas | Full plugin framework |
| Multiple client versions | Keep API contracts compatible with active clients | Negotiation layer for every imagined version |
| Swapping external services | Place a clean boundary at existing call sites | Registry for ten unused providers |
| Data growth and migration | Safe identifiers, permissions, and transition paths | Turning every module into a microservice |
| Frequent small releases | Appropriate build/test automation and essential logging | Custom full orchestration platform |

### Recognizing Reversible Choices

A choice changeable via small refactoring and tests rarely warrants weeks of "future-proofing." When changing later risks **losing data, breaking public contracts, or long downtime**, investigate earlier.

The goal is not always "delay decisions as long as possible"; it is **deciding when enough information exists, before delay costs turn dangerous**.

### Qualitative Consideration Table

| Criterion | If the answer is "high" | Response |
| --- | --- | --- |
| Current value | Users are visibly impacted now | Prioritize a deliverable slice |
| Uncertainty | Unclear need or solution | Business examples, pilot, or spike |
| Cost to change later | Heavy data or client migration needed | Design boundaries and compatibility early |
| Cost to build upfront | Weeks of framework and ops work | Avoid without strong evidence |
| Quality risk | Risk of data loss or permission breach | Build controls into design immediately |
| Observability | Cannot measure post-release impact yet | Invest in minimal trustworthy signals |

Do not compute pseudo-precise numeric totals across criteria. **Discussing trade-offs and unknowns** matters far more than a rigid scorecard.

## 16. Checking Design with "Just-Enough" Fitness Functions

As a system grows, the team needs to verify whether design still **satisfies critical properties**. One evolutionary architecture practice uses **architecture fitness functions**—checks or signals showing whether an architectural quality remains protected.

In a small app, a fitness function needs no elaborate tooling. It can be **tests, static analysis rules, operational metrics, or explicit verification checks**.

| Property to protect | Verification example | Limitation |
| --- | --- | --- |
| **Progress correctness** | Tests checking no bad overwrites and accurate restore | Must cover key integration boundaries |
| **Authorization** | Tests ensuring account A cannot read B's data | Needs fuller security risk review where appropriate |
| **Integrability** | Builds and contract tests running in CI | Green tests do not guarantee zero live system bugs |
| **Operational reliability** | Save error rates, latency, incident signals | Must separate normal variance from real failures |
| **Structural modifiability** | Regression tests when refactoring a rule | Fix time still depends on requirement complexity |
| **Feedback speed** | Fast test pipeline yielding useful signals | Do not make tests overly shallow just for speed |

**Do not overbuild architectural telemetry.** Pick a few properties with real risk; expand checks only when problems or new needs arise.

### When Do Fitness Functions Become a Burden?

If every minor edit waits on hundreds of loosely related checks, Developer feedback slows down. Separate checks needed **inside the dev loop**, checks needed pre-release, and post-release monitoring—always preserving mandatory controls.

## 17. Evolutionary Design Needs a Product Feedback Loop

Simple design creates an advantage only when the team knows **what to build next**.

~~~mermaid
flowchart TD
    A["Product Goal / user problem"] --> B["Hypothesis and small slice"]
    B --> C["Simple, correct, safe design"]
    C --> D["Tests + CI + Increment"]
    D --> E["Deliver / pilot / observe"]
    E --> F{"Evidence of needed change?"}
    F -->|Yes| G["Clarify and refactor/extend purposefully"]
    F -->|Not yet| H["Keep design; avoid speculative capabilities"]
    G --> B
    H --> A
~~~

### Feedback Can Change Priorities

The Product Owner plans to build offline sync after progress saving. Yet pilot learners report that **save-status messages are misleading**. The team can prioritize fixing UX and reliability first instead of building offline merely because it sat on a roadmap.

That is **adaptive development**: both the Product Backlog and software structure shift with evidence. Roadmaps guide direction, not immutable contracts for every detail.

### Complementary Feedback Sources

- **BDD / business examples:** Feedback on requirement understanding.
- **TDD and automated tests:** Feedback on code behavior.
- **Continuous Integration:** Feedback on integrability.
- **Sprint Review / user trials:** Feedback on product and value.
- **Operational observability:** Feedback on errors, performance, and reliability.
- **Retrospective / flow analysis:** Feedback on collaboration and change cost.

No single source proves **the product creates sufficient value**. Evolutionary design continually links technical feedback to user outcomes.

## 18. Scrum: Good-Enough Design Toward Sprint Goals and Product Goals

In Scrum, the **Product Owner** is accountable for maximizing value and Product Backlog management; **Developers** are accountable for building a Definition-of-Done-compliant Increment and planning execution; the **Scrum Master** supports Scrum effectiveness across the Scrum Team.

### During Product Backlog Refinement

Business and technical perspectives clarify:

- What is the **mandatory current value**?
- Which quality conditions **cannot be deferred**?
- Which parts are unproven assumptions?
- Can we carve a **vertical slice** for early user trials?
- Do any hard-to-reverse decisions warrant a **bounded spike**?

### Sprint Planning

The Sprint Goal describes a **valuable outcome**, not "finish progress framework v2." Developers select PBIs and plan around capacity, risk, and Definition of Done. A grand design never becomes a Sprint Goal simply because it was planned earlier.

### During the Sprint

Developers implement just enough, refactor, and integrate continuously. Never cite YAGNI to skip tests or quality. As understanding shifts, Developers and the Product Owner clarify and negotiate scope without endangering the Sprint Goal.

### Sprint Review and Retrospective

**Sprint Review** inspects the Increment, user results, and context to adapt the Product Backlog. **Sprint Retrospective** inspects change costs, quality, and collaboration to improve design practices.

**Scrum mandates no specific design pattern, YAGNI rulebook, or fixed refactoring quota.** They are technical practices chosen to deliver value effectively.

## 19. Kanban and Lean: Seeing "Architectural Inventory" That Slows Value Flow

In Lean, work started but undelivered is **work in progress**, creating queues and lengthening time to value. A half-built future framework consumes capacity while users still await a small improvement they need.

~~~text
Ordered Product Backlog
          |
          v
Ready -> Developing -> Awaiting Review -> Testing -> Done
                |
                +-- [BLOCKED: waiting on unprioritized offline decision]
~~~

If the current story only requires saving progress **on one device**, yet code stalls waiting to finalize all offline strategies, ask:

> Is this dependency genuinely required for the active slice, or did we pull an unconfirmed future capability into scope too early?

If unneeded now, decouple the offline question from the current story and finish a valuable slice.

| Signal | Question | Note |
| --- | --- | --- |
| **WIP** | Are items piling up due to broad architecture work? | Never hide blocked cards to fake low counts |
| **Cycle time** | How long from start to Done? | Keep measurement boundaries consistent |
| **Throughput** | How many meaningful items complete? | Splitting tickets smaller inflates raw counts |
| **Decision wait time** | How long is architecture waiting on unclear assumptions? | Escalate real decisions to proper authorities |
| **Rework** | Are large post-feedback rewrites happening due to misunderstanding? | Do not treat every learning loop as failure |
| **Regression bugs** | Is refactoring safe? | Never trade testing for speed |
| **Time to value/feedback** | Do users receive and react sooner? | Distinguish deployment, release, and outcome |

Never use class counts, interface counts, or design pattern counts as architectural KPIs. Those numbers do not directly express correctness, value, or cost of change.

## 20. XP and Continuous Integration Support Safe Design Evolution

XP offers practices reinforcing evolutionary design:

| Practice | Role |
| --- | --- |
| **TDD** | Protects current behavior; steers toward just-enough implementation |
| **Refactoring** | Removes emerging complexity; improves structure |
| **Simple Design** | Avoids unused capabilities |
| **Pair Programming** | Challenges design choices; shares understanding and risk |
| **Collective Code Ownership** | Reduces single-expert bottlenecks when editing structure |
| **Continuous Integration** | Catches integration errors early; encourages small changes |
| **Small Releases** | Tests value and hypotheses early |

### Why Are Small Refactors Usually Less Risky Than Long Overhauls?

A small, tested, early-integrated edit **narrows the search space** if something breaks. A massive rewrite carries many unverified assumptions, behavior shifts, and integration hazards. Large migrations may still be necessary when constraints shift. CI and tests **help manage risk**, not eliminate all risk.

~~~text
Understood needs and rules
  -> Key tests
  -> Sufficiently right implementation
  -> One refactoring step
  -> Run tests + CI
  -> Integrate and finish per DoD
  -> Observe feedback
  -> Expand design only with justification
~~~

If manual testing/deployment pipelines **slow down every current change**, improving them is a real need—not a YAGNI violation. Avoid building a generic custom CI/CD platform beyond current needs and operational capacity.

## 21. Spikes: Reducing Uncertainty Without Building Full Future Features

When a technical choice carries high risk without evidence, run a **spike (targeted, bounded research or experiment)** instead of building an entire framework.

### Progress Sync Spike Example

~~~text
QUESTION:
  If save responses arrive late, can we protect newer
  progress from wrong overwrites in the current system?

SCOPE:
  Simulate one account, one lesson, and read/write
  events arriving in varying orders.

LIMITS:
  Do not build full offline mode, plugin frameworks,
  or configuration UIs.

EVIDENCE:
  Test outcomes, risks, feasible options,
  and business questions needing decisions.

EXIT:
  Drop assumption, slice smaller, or invest further
  if Product Backlog justifies clear priority.
~~~

Spike output is **knowledge informing a decision**, not automatically a usable Increment. If every spike causes the team to sneak unprioritized scope into code, spikes have become a loophole around YAGNI.

### When Is a Spike Unnecessary?

If a question can be answered with one simple test, existing documentation, or a brief conversation with an expert, a multi-day spike may not be worth the cost. Pick the **cheapest method sufficient to answer the key risk**.

## 22. End-to-End Case Study: From Overengineering to Evolutionary Design

**Assumed context:** An online learning platform team wants to cut down on learners having to repeat lessons. The product already has a database and a basic progress API. Clear evidence for multi-device offline mode does not yet exist.

### Phase 1 — Overbroad Initial Proposal

The team plans to build:

- Plugins for multiple storage providers with no customers yet.
- A workflow engine customizing every lesson state.
- A multi-device conflict mechanism supporting every strategy.
- A dedicated event bus for every progress step.
- An admin dashboard to self-configure rules.
- Offline functionality without prioritized research.

**Likely consequences:** Half-finished modules, painful integration testing, knowledge trapped with the framework author, while learners still cannot try basic save/restore.

### Phase 2 — Clarifying Problems and Risks

The Product Owner, Developers, and testing/business perspectives ask together:

1. Where are learners losing value?
2. Which small slice solves part of the problem now?
3. Which data protection and reliability requirements are mandatory?
4. Which future capabilities still lack evidence?
5. Which hard-to-reverse decisions need early study?

The team picks a slice: **save confirmed progress and restore on the same account, with honest error states**. Offline and plugins stay out of initial scope.

### Phase 3 — Implementing, Verifying, and Gathering Feedback

The team:

- Writes acceptance examples for successful save, unconfirmed save, and invalid data.
- Uses clear progress rules and the existing database where suitable.
- Verifies permissions, durability, and error handling per requirements.
- Adds domain unit tests and read/write integration tests.
- Integrates small edits, reviews appropriately, and upholds Definition of Done.
- Releases safely to trial users and observes outcomes.

Feedback arrives: "I can't tell if 'syncing' means it's safe to close the tab." The team clarifies the message **immediately**, without waiting on any progress framework.

### Phase 4 — An Evidenced New Need Emerges

Through observation, the team confirms many learners switch between two devices. The Product Owner prioritizes sync. New business examples include:

- Updates on A appear sensibly on B.
- A stale response never silently overwrites newer data.
- Rules for intentional rewatching are agreed upon.
- Never falsely claim synced when the network fails.

Now Developers hold **evidence of required behavior** and can re-evaluate the progress model, API contracts, and conflict handling. They refactor step by step, run controlled data migrations where needed, and preserve tests for legacy behavior.

### Observed Results

| Perspective | Useful signal | Limitation |
| --- | --- | --- |
| **Learner value** | Progress-loss incidents, resumption rates, status clarity feedback | Influenced by multiple factors |
| **Workflow** | Time to feedback, cycle time, blocked work | Must compare matching work types and boundaries |
| **Quality** | Regressions, data incidents, recovery times | Never drop tests to boost speed |
| **Design adaptability** | Time to add real rules, dependencies touched, team understanding | Never count edited files alone |
| **Architectural cost** | Maintained mechanisms serving zero active needs | Never strip mandatory controls just to cut class counts |

**Conclusion:** Evolutionary design does not pick a perfect architecture on day one. It **invests when evidence arrives, maintains quality discipline, and protects future adaptability**.

## 23. Common Anti-Patterns

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| **Building a framework before real use cases** | Expensive setup, wrong abstractions | Start from real behavior; inspect variation points |
| **Using YAGNI to skip security and tests** | Data hazards, severe defects | Treat quality/safety as present constraints |
| **Equating simplicity with fewest lines** | Unreadable, brittle code | Prioritize clear intent and testability |
| **Creating interfaces for every class** | Forwarding layers, high comprehension cost | Set boundaries with concrete justification |
| **Merging code solely on syntactic similarity** | Coupling between unrelated rules | Inspect shared knowledge and reasons to change |
| **Skipping refactoring because "not needed yet"** | Complexity accumulates, bug fixes slow down | Refactor small when real friction exists |
| **Big refactors without tests** | Silent behavior breaks, hard root-causing | Add protective tests, proceed incrementally |
| **Freezing design upfront** | Fails to adapt to new evidence | Record review triggers for decisions |
| **Changing the whole architecture every Sprint** | Instability and repeated integration overhead | Evolve around real needs and risks |
| **Opening many future features concurrently** | High WIP, few completed Increments | Slice smaller, limit WIP |
| **Picking tech because it is trendy** | Extra ops burden without solving the problem | Assess real costs and requirements |
| **Optimizing modules while ignoring value flow** | Review/testing queues stay long | Measure end-to-end time to feedback |
| **Not documenting rationale for hard-to-reverse choices** | Later teams guess and re-argue | Write brief decision notes |
| **Using feature flags to hide unsafe features** | Risk when enabled, blurry quality | Maintain tests, DoD, and release policies |
| **Treating every requirement change as failure** | Defending obsolete solutions | Separate valid learning from quality defects |

## 24. Practice Exercises: Choosing Just-Enough Design

### Exercise 1 — Classify Current Needs vs. Future Hypotheses

A team is preparing a resume-learning feature:

1. Log in and read back the account's exact progress.
2. API confirms save before UI declares saved.
3. Plugins for ten storage services without customers yet.
4. Block users from reading another account's progress.
5. Unresearched multi-device offline mode.
6. Regression tests for dropped connections and slow responses.
7. Rules-configuration dashboard for unsigned partners.

Classify into **needed immediately**, **needs evidence**, and **needs risk clarification**; explain why YAGNI cannot justify delaying data protection.

**Hint:** Within confirmed scope, (1), (2), (4), (6) apply directly; (3), (5), (7) appear speculative. Update classification if contracts or known risks exist.

### Exercise 2 — Compare Two Designs

**Option A:** A linear domain model with clearly named functions, protective tests, and the existing persistence service.

**Option B:** A plugin framework for every progress type, multiple strategies, and registries even though only one strategy is used.

Evaluate:

- Ability to satisfy current behavior.
- Costs of comprehension, testing, deployment, and maintenance.
- What can change if a second lesson type arrives.
- Which safety controls are mandatory in both.
- **What evidence** would make Option B or a middle path more reasonable.

### Exercise 3 — Test-Based Refactoring

Using the Java method in Section 6:

1. Explain the three parameters.
2. Show why completing a step beyond total steps must be rejected.
3. Add a test proving stale events do not decrease progress.
4. Extract validation logic into a clearly named helper or rename for clarity; re-run tests.
5. Point out behaviors **not proven by unit tests**, such as durable persistence, concurrency, and authorization.

**Evaluation criteria:** Refactoring preserves current behavior; do not build a framework for a small exercise.

### Exercise 4 — Choose When to Abstract

| Situation | Question |
| --- | --- |
| One active storage provider | Does any current boundary genuinely need an adapter? |
| Two lesson types with differing progress | Are commonalities and differences clarified yet? |
| Two functions share syntax yet differ in domain rules | Would merging create wrong coupling? |
| Public API with many clients | What is hard to reverse and needs compatibility? |
| One simple operation passes through ten wrappers | Which real risk does each layer solve? |

Choose **keep concrete code, create purposeful abstraction, clarify business rules, or run a spike**, and justify why.

### Exercise 5 — Design a Bounded Spike

The team worries two-device sync will be needed later yet does not know conflict resolution rules.

Write:

- A **testable** technical/business question.
- A small simulation scope without building full offline mode.
- Evidence to gather: event orderings and resulting data.
- Investment cap and **stopping criteria**.
- Authorized owner to confirm rules.
- Conditions triggering Product Backlog prioritization.

Explain why **a spike yields understanding**, not automatically a usable Increment.

### Exercise 6 — Plan Three Development Iterations

**Iteration 1:** Online save/restore on one device, safely built.

**Iteration 2:** Use learner feedback to refine messages or reliability.

**Iteration 3:** Expand to multi-device only with evidence and clarified rules.

| Iteration | Value to verify | Good-enough design | Protective tests | Signal for next decision |
| --- | --- | --- | --- | --- |
| 1 | ... | ... | ... | ... |
| 2 | ... | ... | ... | ... |
| 3 | ... | ... | ... | ... |

If Iteration 1 reveals learners losing data, explain why **prioritizing reliability fixes** can outweigh expanding features.

### Exercise 7 — Run a Two-Sprint Improvement Experiment

The team has multiple stories blocked on an unfinished shared framework:

~~~text
PROBLEM:
  Small slices depend on a future framework,
  raising WIP and delaying usable Increments.

HYPOTHESIS:
  Removing optional dependencies and designing just enough
  with protective tests speeds up feedback.

EXPERIMENT:
  Complete one safe save/restore flow;
  defer plugins for unconfirmed use cases.

OBSERVATION:
  Cycle time, wait time, data defects,
  code editability, and learner feedback.

GUARDRAILS:
  Definition of Done, integration tests,
  authorization, and post-delivery defects.

REVIEW:
  End of each Sprint; evaluate after two Sprints.
~~~

**Follow-up question:** Why is lower cycle time paired with higher data defects **not** a success for evolutionary design?

## 25. Checklist for Simple Yet Trustworthy Design

- [ ] The team understands **users, problems, and desired outcomes**, not merely technology names.
- [ ] Slice scope and **exclusions** are explicitly noted.
- [ ] Every extra capability rests on concrete **evidence, constraints, or risks**.
- [ ] No plugins, frameworks, or configurations built solely because "we might need them later."
- [ ] **Current** security, data, correctness, and compliance remain protected.
- [ ] Code is easy to **read, verify, and edit**, not merely brief in line count.
- [ ] Abstractions serve real purposes and clear boundaries.
- [ ] Duplication is judged by **business knowledge**, not syntax alone.
- [ ] Hard-to-reverse architectural choices are evaluated and documented.
- [ ] Appropriate tests exist before refactoring important behavior.
- [ ] Changes integrate and verify frequently.
- [ ] Unclear questions can be handled via **bounded spikes** rather than silent scope creep.
- [ ] The Product Backlog adapts upon receiving **real feedback**.
- [ ] Large WIP does not pile up building infrastructure without real use cases.
- [ ] Time, quality, and outcome metrics carry **clear boundaries and context**.
- [ ] Engineering improvements are judged by **valuable Increments**, not pattern counts.

## 26. Review Questions

1. How does "simple design" differ from "writing fewer lines of code"?
2. How do KISS, YAGNI, and evolutionary design reinforce one another?
3. What signals indicate a team is generalizing for a speculative future?
4. What evidence turns a future possibility into a real requirement?
5. Why must YAGNI never justify skipping tests or data protection?
6. In what scenarios does a linear progress policy stop being sufficient?
7. When should abstractions be built from real variants instead of predictions?
8. How does refactoring differ from a full rewrite?
9. How do TDD, BDD, and CI help change design safely?
10. Why do passing unit tests not prove persistence, authorization, or concurrency correctness?
11. What is a hard-to-reverse architectural decision? Give an API or data example.
12. How does expand–migrate–contract reduce schema change risk?
13. Should every syntactically similar code pair be merged under DRY?
14. Which small steps preserve adaptability without building future features?
15. How simple can an architecture fitness function be?
16. When should you run a spike instead of building an entire framework?
17. How do the Product Owner, Developers, and Scrum Master relate to scope and technical decisions?
18. How can Kanban/Lean expose the workflow cost of overengineering?
19. Why is lower cycle time alongside rising data errors not a positive improvement?
20. In the case study, what feedback could prompt the Product Owner to prioritize reliability ahead of offline mode?

**Remember:** **Evolutionary design never means lazy design or ignoring long-term decisions.** It demands investing **enough for evidenced needs and quality**, choosing **simple, expressive, verifiable** solutions, avoiding speculative features per **YAGNI**, and **refactoring safely** when new understanding emerges. Protect hard-to-reverse decisions, data, and quality standards; split products into useful slices, integrate and test early, and measure time alongside user outcomes. Design value lies not in abstraction layers or pattern counts, but in **the sustained ability to create value and steer safely at acceptable cost and risk**.
