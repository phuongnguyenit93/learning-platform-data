# Coordinating Verification, Release, and Customer Feedback Cadences

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the **verification cadence** (inspect/verify), **release cadence** (deploy/release/rollout), and **customer feedback cadence** (feedback/learn); understand why the three must connect without necessarily sharing identical schedules.
- Explain how multiple teams co-create **one useful product**, even when using different workflows or cadences.
- Apply **Product Goal, Product Backlog, Product Owner, and Definition of Done** constraints per the Scrum Guide when multiple Scrum Teams work on **one product**.
- Design a **cross-team value slice**, clarifying dependencies, API contracts, integration duties, cross-system testing, and compatible data.
- Plan coordination for **early verification, frequent integration, risk-based rollouts, and recoverability**, avoiding turning end-of-Sprint demos into the first system assembly.
- Organize customer/user feedback via **qualitative and quantitative signals**, backed by version, cohort, and quality context; translate results into backlog decisions.
- Select **flow, quality, customer-journey, and delivery-capability** metrics while avoiding ranking teams by velocity.
- Spot anti-patterns: **cross-team mini-waterfalls, late integration, conflicting backlogs/priorities, ceremonial release trains, gathering feedback without acting**.
- Practice through a three-team case building an **online learning platform**, covering Sprints, contracts, tests, release plans, canaries, and feedback loops.

## 1. Opening Scenario: Three Teams All “Done,” Yet Learners Still Cannot Use It

An organization developing a Java learning platform has three teams:

- **Team A — Catalog & Enrollment:** course catalog, enrollment, and access rights.
- **Team B — Learning Progress:** recording completed lessons and identifying in-progress lessons.
- **Team C — Learner Experience:** web UI, navigation, and study experience.

The shared product goal is:

> **Learners can enroll in a Java course, start lessons, and safely return to their exact study position.**

During the same window:

- Team A declares the access-check API complete.
- Team B reports the resume-lesson API complete.
- Team C built the **“Resume Learning”** button in the UI.

Yet when combined, the teams discover:

1. Team C sends `learnerId` from the browser, while Team A requires identity from a **trusted authentication session**.
2. Team B returns the most recent lesson **by open timestamp**, while Team C expects the **most recent uncompleted lesson**.
3. Team A changed error codes for expired access, yet Team C’s contract remained un-updated.
4. Team B added a new progress data field that older running client versions do not understand.
5. Each team keeps its own dashboard; zero signal tracks **whether learners opened the right lesson after clicking**.
6. Every team’s demo looked polished, yet no complete learner journey worked.

The root issue is not merely “missing a sync meeting.” Three teams optimized **local outputs** without jointly organizing **product-level verification, release, and customer feedback mechanisms**.

**Core principle of this lesson:**

> **Multi-team coordination must move value across team boundaries: early shared verification, controlled releasing, and learning from real customer feedback rather than stitching together per-team Done lists.**

## 2. Three Cadences That Must Connect Without Needing Identical Calendars

### 2.1. Verification Cadence: Are We Building the Right Thing Properly?

**Verification** spans multiple layers:

- **Business:** what behavior do learners actually need; are examples and acceptance criteria aligned?
- **Technical:** are APIs/schemas/contracts across teams compatible?
- **Quality:** were permissions, data, errors, concurrency, and UX tested?
- **Product:** does the Increment advance part of the shared goal rather than merely finishing isolated modules?
- **Empirical:** do observed results reshape understanding of needs or priorities?

Verification can happen **continuously throughout the day** via tests and integration, **on a Sprint cadence** at inspection points, or **on a product cadence** once enough user feedback arrives.

### 2.2. Release Cadence: When Do Users Access Changes?

A team may deploy code many times while **keeping features hidden**; conversely, a deployed feature can open gradually behind flags.

Distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Integrate** | Merge edits and verify system interactions. | Teams A, B, and C integrate contracts and run end-to-end journeys. |
| **Deploy** | Deliver an application version to an environment. | Push new Progress API to production with feature still dark. |
| **Release** | Make product capability usable by target users. | Enable “Resume Learning” for a learner cohort. |
| **Rollout** | Expand exposure per policy and signals. | Expand from pilot group to wider user segments. |
| **Recover** | Mitigate impact and restore safe service/data on failure. | Disable faulty write path, rollback app, or run verified data repair. |

If release timing depends on external partners or organizational policy, teams still **integrate and verify incrementally beforehand** rather than waiting until “release day” to merge code.

### 2.3. Feedback Cadence: When Is Evidence Sufficient to Learn?

Feedback is not only a Sprint Review or quarterly survey. It comes from:

- Learners trialing features and direct observation.
- Journey data: enrollment, lesson opens, progress saves, resuming.
- Support tickets, user interviews, instructor feedback.
- Production incidents, permission/data bugs, accessibility issues.
- Stakeholders inspecting Increment outcomes at Sprint Review.
- Bounded hypothesis experiments with clear scope and criteria.

**Quality feedback requires full context:** which cohort, which version, valid permissions or not, observation window, measurement rules, and data limits.

### 2.4. Connecting All Three Cadences in a Learning Loop

```mermaid
flowchart TD
    A["Product Goal and value hypothesis"] --> B["Split cross-team value slice"]
    B --> C["Clarify examples and contracts"]
    C --> D["Integrate + verify early, frequently"]
    D --> E{"Meets DoD + release controls?"}
    E -->|Not yet| F["Fix bugs, collaborate to unblock"]
    F --> D
    E -->|Yes| G["Controlled deploy, release, and rollout"]
    G --> H["Observe quality + learner journey"]
    H --> I["Customer feedback + inspect outcomes"]
    I --> J["Adapt Product Backlog order and ways of working"]
    J --> B
    H --> K{"Severe incident?"}
    K -->|Yes| L["Halt, mitigate impact, and recover"]
    L --> J
```

This diagram **does not force every team onto identical calendars**. It illustrates a coordination loop passing information across the three cadences so product choices adapt on reality.

## 3. One Scrum Product: What Must Align?

### 3.1. Do Not Confuse Multiple Scrum Teams with Multiple Independent Products

Per **The Scrum Guide 2020**, when a Scrum Team grows too large, organizations can form multiple cohesive Scrum Teams focused on **one product**. They should then share:

- **One Product Goal.**
- **One Product Backlog.**
- **One Product Owner.**

When multiple Scrum Teams work on one product, they must **mutually define and adhere to one shared Definition of Done**.

This neither jams every Developer into one giant team nor forces every team to use identical tools or take top-down tasks from a project manager. Scrum Teams retain **accountability and self-management** within their work.

### 3.2. Why Does One Shared Product Backlog Matter?

If Team A prioritizes access security, Team B prioritizes progress, and Team C prioritizes UI without **one unified product value order**, they can complete three independent tasks without creating usable learner capability.

A **shared Product Backlog** exposes all items and product-wide priorities, including work driven by dependencies, testing, technical risk, and customer feedback.

The Product Owner is accountable for **effective Product Backlog management and maximizing product value**; drafting/refining details can be delegated while accountability remains with the Product Owner.

### 3.3. Why Does a Shared Definition of Done Matter?

Suppose:

- Team A calls Done when API unit tests pass.
- Team B calls Done when code merges.
- Team C calls Done when UI demos cleanly.

When all three combine outputs, nobody has proven **the learner journey works safely**.

Depending on the product, a shared DoD might require:

- Increment integrated into the system.
- Relevant tests pass, including access rights and data.
- Component contracts remain compatible.
- Applicable quality standards and organizational policies satisfied.
- Already-Done parts of the product continue working together.

**DoD does not automatically require releasing every commit to all users.** It defines the **completion bar for an Increment**, while release choices add risk checks and policy conditions.

### 3.4. Must Sprints Be Synchronized?

Scrum requires **each Scrum Team** to run Sprints of one month or less with Scrum events. Yet the Scrum Guide **does not mandate identical Sprint start/end dates across teams**.

Synchronized Sprint calendars **can help** when a product holds heavy dependencies and benefits from shared inspection windows. However:

- Synchronized dates do not fix broken contracts or late integration automatically.
- Unsynchronized calendars can still coordinate via tests, integration policies, and frequent verification checkpoints.
- When sharing one product, teams need **usable integrated Increments and a shared DoD** regardless of calendar choice.
- A **cross-team sync** is a supplemental practice, **not a sixth Scrum event**.

### 3.5. When Teams Build Distinct Products

If Team A supplies a **shared platform service to many products** while B and C build separate products with distinct Product Goals and Product Owners, never mechanically enforce “one Product Backlog for all departments.”

Instead, coordinate through **service agreements, expectations, release plans, cross-product priorities, and feedback loops**. Before picking multi-team governance, identify **product boundaries** and the customer value each team owns.

## 4. Starting from the Learner Journey Instead of Org Charts

### 4.1. Mapping the Value Stream from Need to Feedback

```mermaid
flowchart LR
    A["Learner wants to resume study"] --> B["Discover need"]
    B --> C["Prioritize and slice"]
    C --> D["Design business rules + APIs"]
    D --> E["Build and integrate"]
    E --> F["End-to-end verification"]
    F --> G["Release"]
    G --> H["Observe behavior, support"]
    H --> I["Learn and update backlog"]
```

At every step, ask:

- What **evidence or value** does this step create?
- Must it wait on another person/team? For what legitimate reason?
- Do repeated handoffs lose context?
- Who owns ensuring **cross-boundary decisions** happen?
- Which risk could surface too late?
- Post-release, who knows whether learners **received the right outcome**?

### 4.2. Watching Both Processing Time and Wait Time

Illustrative example:

| Stage | Execution Time | Wait Time Before Starting |
| --- | ---: | ---: |
| Clarify behavior | 0.5 days | 1 day |
| Align API contract | 0.5 days | 2 days |
| Build components | 3 days | 1 day |
| Integration testing | 1 day | 3 days |
| Check and release | 0.5 days | 2 days |

Total execution time here is **5.5 days**, total wait time is **9 days**, yielding **14.5 days** end-to-end if sequential. These are **hypothetical numbers**, not live organizational measurements.

If teams speed up coding from 3 days to 2 while leaving 9 days of waits intact, overall flow gain stays limited.

**Lean** illuminates the whole value stream; **Kanban** visualizes queues, WIP, and age; **Scrum** inspects goals/Increments; **XP and CI** shift integration and technical edits earlier.

## 5. Slicing Value Across Teams for Verifiability

A common mistake splits one feature like this:

- Sprint 1: Team A builds all APIs.
- Sprint 2: Team B builds all data storage.
- Sprint 3: Team C builds all UI.
- End of Sprint 3: test with users for the first time.

This optimizes **per-specialty work** while delaying product evidence.

### 5.1. Slicing by Complete Behavior

For “Resume Learning,” teams could slice:

| Slice | Value / Learning Target | Teams Coordinating | Minimum Verification |
| --- | --- | --- | --- |
| **L1 — Open enrolled lesson** | Entitled learners open lesson one. | A + C; B optional. | Valid access and unauthorized denial; E2E path. |
| **L2 — Single-device progress** | Returning learners open unfinished lesson per clear rule. | B + C; A confirms access boundary. | Progress read/write, navigation, denial on lost access. |
| **L3 — Handle repeat submits** | Reloads or duplicate updates never corrupt progress. | B + C, joint API testing. | Idempotency/consistency by design; L1–L2 regressions. |
| **L4 — Two devices** | Simultaneous updates never overwrite progress wrongly. | B + C; A if identity/rights shift. | Concurrency tests and confirmed conflict rules. |

These are **illustrative slices**. If the product mandates two-device sync safety right from L2, never ship L2 with data-loss bugs promising L4 will fix them later. Define **value boundaries and quality prerequisites** before slicing.

### 5.2. Every Slice Needs One Shared “Verification Path”

Before teams begin, document:

1. **Who uses it?** Which identity and permissions?
2. **What do they do?** Core business scenario and exceptions.
3. **Which components participate?** UI, API, DB, services, external dependencies.
4. **What is Done?** Item Acceptance Criteria and shared DoD.
5. **How is it verified?** Unit, contract, integration, E2E, exploratory checks by risk.
6. **How does it deploy?** Compatible changes, data safety, recoverability?
7. **What do we learn post-release?** Outcome signals, quality, customer feedback.

Without a shared verification path, A, B, and C all claiming “Done” proves only three modules ran separately.

## 6. Cross-Team Dependencies: Classify Before Adding Meetings

A dependency occurs when one team’s progress or quality hinges on another team’s decision/output. Not every dependency warrants a recurring meeting.

### 6.1. Five Common Dependency Types

| Type | Example | Fitting Countermeasure |
| --- | --- | --- |
| **Business / semantic** | “Unfinished lesson” interpreted differently by B and C. | Given–When–Then examples, glossary, brief clarification with PO. |
| **Technical contract** | API renames a field or error code. | Schema/contract versioning, consumer-driven contract tests where apt. |
| **Data and state** | Two services write learner progress. | Define source of truth, transactions/idempotency, reconciliation, migration plans. |
| **Timing / work order** | Team C needs API mocks to build UI before B finishes. | Lock contracts early, verified mocks, regular real integration. |
| **Release and ops** | B edits schema while A/C are not yet compatible. | Shared release plan, expand–migrate–contract, flags, cross-version tests. |

### 6.2. A Dependency Map for the “Resume Learning” Slice

```mermaid
flowchart TD
    PO["Product Owner: goal and backlog order"]
    A["Team A: access permissions"]
    B["Team B: progress state"]
    C["Team C: UI journey"]
    CI["Shared CI and integration tests"]
    REL["Release + observe + recover"]
    FB["Learner feedback"]
    PO --> A
    PO --> B
    PO --> C
    A -->|"Valid rights, error contract"| CI
    B -->|"Selection rules, progress API"| CI
    C -->|"Navigation, user session"| CI
    CI --> REL
    REL --> FB
    FB --> PO
```

The diagram does not mean the Product Owner **assigns individual technical tasks**. The PO steers value and backlog order while Developers coordinate planning and build Increments.

### 6.3. A Concrete Dependency Card

```text
DEPENDENCY: DEP-07
Value slice: L2 — Resume right unfinished lesson

Dependent team: C (Learner Experience)
Providing team: B (Learning Progress)
Needed: contract for GET /courses/{courseId}/resume
Semantics: return unfinished lesson per agreed rule;
           if none exists, return explicit clear status
Verification criteria: consumer & provider contract tests;
                       integration test with valid access
Decision needed by: before building dependent UI flow
Status: Clarifying "multiple unfinished lessons" with Product Owner
Coordinators: API-contract Developer reps from B and C
Next step: example workshop, lock schema, commit contract
```

Such a card **pinpoints the blocker**, unlike “Team B isn’t done yet, let’s meet.”

### 6.4. Managing Dependencies Like WIP

If teams hold 15 open dependencies of unknown age, the dependency list itself becomes a bottleneck.

Track:

- Dependencies **new, active, blocked, verified**.
- **Decision wait time** or artifact waits across teams.
- Dependencies **threatening Sprint Goal/DoD**.
- **Semantic disagreements** vs. **technical capacity gaps**.
- Dependencies calling for **ownership boundary shifts** rather than more handoff tickets.

Never enforce WIP limits just to make boards pretty; policies only matter when helping teams **finish and unblock**.

## 7. Shared Contracts and Early Technical Verification

### 7.1. Contract-First Does Not Mean Heavy Documents

If Team C awaits Team B’s API, both can lock **semantics and compact sample payloads** before deep coding.

Illustrative success response:

```json
{
  "courseId": "java-foundation",
  "resumeLessonId": "lesson-05",
  "progressRevision": 12,
  "access": "ALLOWED"
}
```

And when no unfinished lesson exists:

```json
{
  "courseId": "java-foundation",
  "resumeLessonId": null,
  "progressRevision": 0,
  "access": "ALLOWED"
}
```

**These schemas are illustrative**, not production contracts. Clarify:

- Is `progressRevision=0` valid or should it be `null` when zero progress exists?
- Is `access` determined by a **trusted service** or could clients forge it?
- On **unauthorized**, which HTTP code and payload return without leaking private info?
- With multiple unfinished lessons, what rule picks `resumeLessonId`?
- Can older clients parse responses after adding fields?
- Should a `correlationId` header/log aid tracing?

Do not reuse an enum merely because names look similar; **identical field names must carry identical semantics** in active contracts.

### 7.2. Where to Test Beyond Isolated Silos?

| Verification Layer | Primarily Checks | Example |
| --- | --- | --- |
| **Unit / component** | Internal rules of each team. | B picks unfinished lesson per agreed state rules. |
| **Contract test** | Provider and consumer agree on requests/responses and key semantics. | C sends requests B understands; expired-access errors match. |
| **Integration test** | Services/DBs/queues interact accurately together. | A confirms access, B returns progress, C routes properly. |
| **End-to-end / acceptance** | Learner journey works end-to-end. | Learner enrolls then resumes unfinished lesson. |
| **Security / reliability tests** | Permissions, data, retries, concurrency, key risks. | Other users cannot access private lessons; two devices never lose progress. |
| **Production observability** | Real usage and hard-to-repro bugs. | Right-lesson resume rate by cohort/version; update conflicts. |

**Green contracts alone do not prove the whole system is right.** A contract test might confirm `resumeLessonId` is a string while missing that it **picked the wrong lesson**. Verify business logic and journeys at the right layers.

### 7.3. Shared Behavioral Tests

```gherkin
Feature: Learner resumes course

  Scenario: Entitled learner reopens unfinished lesson
    Given Lan is logged in with valid access to "Intro to Java"
    And Lan has an unfinished lesson identified by business rules
    When Lan clicks "Resume Learning"
    Then the system opens Lan's right unfinished lesson
    And displays no progress data from other learners

  Scenario: Learner loses access after saving progress
    Given Lan has prior progress in "Intro to Java"
    And Lan no longer holds access to private content
    When Lan clicks "Resume Learning" or uses an old link
    Then the system denies access to private content

  Scenario: No unfinished lesson yet
    Given Lan still holds access to "Intro to Java"
    And Lan has no unfinished lesson per agreed rules
    When Lan opens the course page
    Then the UI displays the appropriate state
    And does not falsely mark a lesson completed
```

Examples must be **confirmed by the Product Owner/domain experts**. Writing Gherkin does not automatically yield runnable tests; Developers still implement bindings and test environments.

### 7.4. Integrating Earlier Than Demo Day

A sound engineering cadence:

1. Teams lock **semantics and small contracts** before branching away for long stretches.
2. Maintain **integration tests and environments** for relevant changes.
3. Each team integrates frequently, fixing wiring bugs early.
4. Run **end-to-end slices** as soon as minimal components exist, rather than waiting for every team’s full backlog.
5. Keep **regression tests** on earlier slices as new behavior lands.
6. Before release, check **shared DoD** and safety/ops readiness.

**Continuous Integration (CI)** shrinks technical feedback lag, yet green CI proves only what the pipeline actually tests.

## 8. Coordinating Data and Compatibility Across Running Versions

Especially risky when teams evolve schemas/APIs independently while production must remain stable.

### 8.1. Example Migrating Progress Data Types

Old structure:

```text
lesson_progress.completed : boolean
```

New structure:

```text
lesson_progress.status : NOT_STARTED | IN_PROGRESS | COMPLETED
```

If B migrates data and immediately deletes `completed` while A/C or older web clients still read it, the system breaks even though every team “passed its own tests.”

### 8.2. Expand–Migrate–Contract as One Transition Path

Common phased migration:

- **Expand:** add new structures while keeping old paths compatible.
- **Migrate:** backfill/migrate data with checks, handling missing info and logging anomalies.
- **Switch:** shift consumers/producers gradually to new reads/writes; verify coexisting versions.
- **Contract:** delete old structures **after** consumers migrate and recovery options are evaluated.

**Never assume** `completed=false` means `NOT_STARTED`: the learner may have **started without finishing**. If legacy data lacks detail, make an explicit business decision using supplemental sources or a safe unknown state.

### 8.3. Data Is a Shared Contract, Not “Team B’s Private Affair”

Even when B is the source of truth for progress, C must understand **behavioral and UI meaning**, and A must enforce **access rights**. That does not let all three write/edit records freely.

Clarify:

- **Sources of truth** for enrollment, rights, and progress.
- **Concurrency, retries, idempotency**, and error-handling rules.
- Supported API/client versions.
- Who may alter data and how reconciliation runs.
- Conditions for safe rollback/roll-forward.
- Cross-team testing and contacts when drift appears.

High-impact data changes often require earlier review than UI tweaks. **Agile never implies every decision is trivially reversible.**

## 9. Designing Few Sync Points That Produce Real Decisions

Coordination should not mean adding a “Scrum of Scrums” layer just to recite team statuses.

### 9.1. Illustrative Coordination Cadence

| Rhythm | Purpose | Required Attendees | Useful Output |
| --- | --- | --- | --- |
| **Before pulling a slice** | Align Product Goal, value order, boundaries, key dependencies. | Product Owner; knowledgeable Developers. | Small vertical slice, AC, clear dependencies. |
| **Start of work cycle** | Negotiate work order, quality bar, verification path. | Scrum Teams build own Sprint plans, syncing on dependencies. | Team plans and shared integration checkpoints, not top-down tasks. |
| **Daily or on change** | Spot contract drift, blockers, goal threats. | People with real dependencies, not mandatory all-hands. | Technical decisions, unblocking owners, plan tweaks. |
| **When a slice runs** | Verify end-to-end with real data and permissions. | Business, testing, and dev owners. | Quality evidence and remaining gaps. |
| **Before rollout** | Check DoD, versions, observability, recovery. | Technical/ops/release authorities. | Go/pause decision, halt triggers, runbooks. |
| **Post-rollout / feedback** | Understand user behavior and outcomes; reorder product work. | Product Owner, involved teams, right stakeholders. | Backlog choices and next hypotheses. |
| **Retrospectives** | Learn from dependencies, waits, defects, collaboration. | Scrum Teams; add cross-team talks when needed. | Owned improvements with verification evidence. |

These are **suggestions**, not a demand to add seven new meetings. Many exchanges work **asynchronously via artifacts, tests, dependency boards, and status updates**.

### 9.2. Should You Hold “Scrum of Scrums”?

Organizations sometimes use **Scrum of Scrums** for cross-team syncs targeting **dependencies, integration risks, impediments, and joint decisions**.

It is **not a mandatory event in the Scrum Guide 2020**. If used, ask:

- Are there **concrete cross-team issues** to resolve?
- Are attendees empowered to decide, rather than merely bearing reports?
- Does the meeting change **plans, contracts, dependencies, or blockers**?
- Can info move into **CI, contract docs, or workflow boards** to skip meeting next time?
- Does it duplicate each team’s Daily Scrum?

If it only recites “what Team A did yesterday” and “what Team B does today,” it adds overhead without cutting dependencies.

## 10. Separating Scrum-Cadence Inspection from Continuous Verification

### 10.1. Sprint Review Inspects the Product, Not Siloed Sign-Offs

A **Sprint Review** adds value when stakeholders and Scrum Teams inspect **real Increments**, Product Goal progress, and contextual shifts to decide next steps.

When multiple Scrum Teams share one product, teams can **jointly show integrated journeys**, avoiding three isolated demos of API, schema, and UI. Exact Review format depends on context; the Scrum Guide mandates no single “Super Review” for every enterprise.

**Sprint Review is not the sole release gate**. Never wait until Review to discover three components fail to talk.

### 10.2. Continuous Verification Complements Review

- Contract tests can run **on every API edit**.
- Integration tests can run **whenever code integrates**.
- Key E2E checks can run **multiple times per Sprint**.
- Permission and data checks run **when risks arise**, never waiting for demo day.
- Pilot user feedback arrives **before or after Sprint Review**.
- Product Goal and user outcomes are reviewed **at meaningful points** rather than strictly on calendar ticks.

If teams must wait for Review just to see an integrated environment run, that signals a **gap in building quality Increments**, not a reason to lengthen Review.

### 10.3. Verifiability Is Cross-Team Work

A slice unable to run end-to-end because A/B/C lacked aligned contracts is a **whole-product risk**. Never tag it “only Team C is blocked” and pretend A and B finished quality duties if the shared DoD fails.

That does not force **all three teams to co-work every single task**. Teams keep autonomy and accountability while **coordinating to yield usable integrated results**.

## 11. Cross-Team Releasing: An Operational Plan

### 11.1. Releases Need Not Match Sprint Endings

A product can:

- Integrate small changes daily.
- Create one or more DoD-compliant Increments per Sprint.
- Deploy continuously via pipelines when policy criteria pass.
- Expose capabilities via **controlled rollouts**.
- Gather product feedback at cadences matching user behavior.

None of this conflicts with Scrum principles. Separate **Sprint inspection cycles** from **user feature-exposure schedules**.

### 11.2. Minimum Release Plan

| Component | Questions to Lock | “Resume Learning” Example |
| --- | --- | --- |
| **Value & scope** | Which capability, users, and risk level? | Active learners return to unfinished lessons. |
| **Increment / DoD** | Integrated slice meeting quality bars? | Rights/progress/navigation and regressions pass DoD. |
| **Versions & contracts** | Are A/B/C and old clients compatible? | Resume API and progress schema on compatible versions. |
| **Data dependencies** | Do migrations preserve data? | Keep legacy fields compatible; reconcile progress. |
| **Rollout** | Who gets it first, when to expand? | Pilot cohort first, expand on supporting evidence. |
| **Observability** | How are tech and business outcomes tracked? | Right-lesson open rate, save conflicts, permission errors. |
| **Guardrails** | Which events force a halt? | Any confirmed unauthorized read or data loss. |
| **Recovery** | How do flag-off/rollback/roll-forward/repair differ? | Flag disables new path without auto-fixing corrupted records. |
| **Decision rights** | Who deploys, who pauses/proceeds, who communicates? | Empowered tech/ops leads coordinating with Product Owner. |
| **Feedback** | When do we inspect data and backlog? | Inspect learner behavior, support tickets, and reprioritize. |

**This is a reference structure.** High-safety or regulated systems need stricter controls; minor UI edits need lighter plans.

### 11.3. Multi-Team Change Flow to Production

```mermaid
flowchart LR
    A["A: Access change"] --> V["CI / Contract / Integration"]
    B["B: Progress change"] --> V
    C["C: UI change"] --> V
    V --> Q{"Meets DoD + release checks?"}
    Q -->|No| X["Fix bugs and re-verify"]
    X --> V
    Q -->|Yes| D["Compatible deploy"]
    D --> F["Enable feature flag / canary"]
    F --> O["Monitor tech + journey signals"]
    O --> R{"Safe with enough evidence?"}
    R -->|Yes| P["Expand rollout"]
    R -->|Unclear| W["Pause, gather more evidence"]
    R -->|No| K["Mitigate impact, recover"]
    W --> O
    P --> L["Feedback -> Product Backlog"]
    K --> L
```

### 11.4. Release Trains: Coordinate With Them, Never Hide Un-Done Work Inside Them

Some organizations run **release trains** or scheduled release cadences to align customers, compliance, and external systems.

Yet if a release train becomes a habit of:

- Pushing sub-DoD code onto the train.
- Waiting until cycle end to run integration tests.
- Reporting “teams boarded the train” instead of proving value.
- Skipping recovery checks because “we cannot miss the train.”

...then the schedule is **hiding risk**, not reducing it. Scheduled releases require **quality gates and authority to pull unready features off** when needed.

## 12. Controlled Rollouts, Feature Flags, and Blast-Radius Limits

### 12.1. Canaries Enable Low-Risk Learning

**Canary releases** expose changes to a small group first and observe before expanding. Across A/B/C changes, ensure:

- Telemetry tags **version, cohort, and flag variant**.
- Monitor the **overall journey** and related services, not just isolated API errors.
- Ensure the canary cohort matches behaviors being tested (e.g., multi-device study).
- Define **pause/halt triggers** and empowered decision-makers.
- Wait for **sufficient sample size and duration**; never declare safety from five minutes without HTTP 500s.

### 12.2. Feature Flags Are Tools, Not Data Undo Buttons

Team C can hide “Resume Learning” when a flag turns off; B can disable new update paths if designed for it.

However:

- **Corrupted or overwritten records** remain corrupted.
- Clients may still hit old URLs, so **servers must still enforce permissions**.
- Multiple service versions may run concurrently, requiring **compatibility**.
- Old flags need owners and **cleanup criteria** to avoid tech debt.

### 12.3. When Is Code Rollback Insufficient?

If the new Progress release only **misread** unfinished lessons without corrupting writes, disabling the flag or rolling back code limits impact.

If it **wrote corrupted progress**, rolling back code stops new damage yet **does not heal broken data**. Teams must scope blast radius, preserve evidence, pick repair sources, verify integrity, and communicate properly.

Cross-team plans must name who owns:

- Service recovery.
- Verifying right access permissions.
- Reconciling progress records.
- Checking web journey health.
- Notifying and supporting learners.

**Never treat a rollback button as an excuse to skip data-safety planning.**

## 13. Customer Feedback: Avoid Listening to Only One Stakeholder Group

Feedback adds value when it tests **value hypotheses**, carries clear context, and drives **real decisions**.

### 13.1. Three Complementary Signal Sources

| Source | What It Reveals | Limit |
| --- | --- | --- |
| **Customers / stakeholders** | Goals, constraints, priorities, business edge cases. | Speakers do not always represent every user segment. |
| **User observation and interviews** | Real friction, mental models, confusing UX. | Small samples risk selection and interpretation bias. |
| **Telemetry and operational support** | Adoption, errors, task times, version-specific repeats. | Numbers alone never explain **why** or prove causality. |

High button clicks can result from **misplacing a button where users tap accidentally**, not feature usefulness. One learner’s latency complaint may be a vital clue without proving a universal trend.

### 13.2. Turning “Customers Are Unhappy” into Verifiable Questions

Example feedback:

> “The Resume Learning button sometimes takes me to the wrong place.”

Clarify:

1. Did the reporter hold valid access rights?
2. Which rule did they expect for “unfinished lesson”? Does the product team share that rule?
3. Did it happen on one device or multiple?
4. Did it occur on the **new version and canary cohort**?
5. Do logs/traces and progress records explain the event?
6. Is it a design bug, data issue, UI state issue, or mismatched expectation?
7. If fixed, what acceptance criteria and regression tests belong in the suite?

Instead of tossing “Team B fix your API,” surface **evidence and cross-team impact**.

### 13.3. Tying Quality Feedback to Decision Loops

```text
Observe / Feedback
  → Triage: impact, urgency, confidence
  → Clarify hypothesis and root cause
  → Product Owner weighs Product Goal and backlog order
  → Teams slice and verify fix/change
  → Release with signals and guardrails
  → Re-check outcomes/quality, update understanding
```

Triage separates:

- **Severe permission/data bugs:** handle under incident policy without waiting in feature queues.
- **New needs/features:** evaluate value, size, evidence, and opportunity cost.
- **Unclear ideas/hypotheses:** run small research/experiments before heavy investment.
- **Operational outages:** restore first, then analyze causes and update improvement backlogs.

### 13.4. Who Has Authority to Change Priorities?

When multiple Scrum Teams build one product, the **shared Product Owner** is accountable for effective Product Backlog management. Developers and stakeholders contribute context, estimates, risks, and technical options.

Prevent:

- Each team lead taking side requests from stakeholders and creating three conflicting priority lists.
- A department ordering a team to alter Sprint Goals without assessing impact.
- Feedback routed to “that owning team” with nobody watching **whole-product value**.
- Management meetings overriding Developer self-management or Product Owner accountability.

This does not bar **delegating backlog drafting** or assigning user-contact liaisons; accountability boundaries simply remain explicit.

## 14. Data Example: A Canary Requiring a Pause to Investigate

Suppose teams release “Resume Learning” to a trial cohort and define:

- **Success:** entitled learner clicks Resume Learning and opens the **right unfinished lesson** per agreed business rules.
- **Incorrect resume:** opens the wrong lesson even when the technical request succeeds.
- **Access incident:** an unauthorized account views private content.
- **Data loss:** a valid update is wrongly overwritten and unrecoverable from trusted sources.

### 14.1. Hypothetical Post-Launch Data

| Signal | Illustrative Period Value | How to Read |
| --- | ---: | --- |
| Valid clicks measured in new cohort | 1,000 | Denominator for cohort measurement. |
| Opens to right lesson | 982 | Evidence of accuracy on measured clicks. |
| Opens to wrong lesson | 18 | **1.8%** of valid clicks misbehaved. |
| API requests returning HTTP 200 | 997 | **99.7%** reflects protocol status only, not business accuracy. |
| Confirmed unauthorized access incidents | 0 | None observed; does not prove impossibility. |
| Progress-overwrite bugs needing investigation | 2 | Must verify whether valid user data suffered. |

These are **purely instructional figures**, describing no real product or industry threshold.

In this example, pre-rollout safety rules stated: **never expand if wrong-lesson opens exceed threshold or unverified data-loss risks appear**. Given 18 wrong opens and two overwrites under investigation, teams **pause rollout** instead of declaring HTTP 200 a victory.

**Never infer 18 distinct learners** from 18 clicks; one learner can retry multiple times.

### 14.2. Why Must A, B, and C Inspect Together?

- **Team A** verifies valid permissions and zero authorization leaks.
- **Team B** inspects lesson-selection rules and whether progress records were overwritten.
- **Team C** checks response consumption and routing logic.
- **Ops / release authority** scopes blast radius, halts flags/rollouts, and prepares recovery.
- **Product Owner** assesses experience impact and adjusts backlog priorities on grounded facts.

Never jump to “Team B’s bug” merely because B returned `resumeLessonId`. Contracts might be ambiguous, UI might read stale cache, or concurrent interactions might mis-write state.

### 14.3. When to Resume Rollout?

Decide from evidence, e.g.:

1. Root cause of wrong lessons is explained and reproduced—or backed by solid evidence.
2. Fix or safe interim policy is **verified across the cross-team journey**.
3. Affected data is **verified/repaired** if needed; code rollback cannot do this automatically.
4. Dashboards, logs/traces, and permission checks let teams monitor the fix.
5. Release authority confirms **go criteria**; expand carefully and keep watching.

Never treat “5% then 25% then 100%” as universal law. Rollout steps, observation windows, and thresholds must **fit risk, traffic volume, and sample representativeness**.

## 15. Illustrative Ten-Working-Day Coordination Plan

This is an **illustrative deployment-window schedule**, not a rule forcing every team into 10-day Sprints or rigid sequential execution.

| Milestone | Coordination Goal | Example Verification and Output |
| --- | --- | --- |
| **Before Day 1** | Product Owner locks value and order; teams scope small slice. | Clear Product Goal, AC, data, and key dependencies. |
| **Days 1–2** | A/B/C align permissions and unfinished-lesson semantics, API contracts. | Gherkin, contracts/schemas, error handling, versions. |
| **Days 2–4** | Build small changes, integrate early. | Unit tests, consumer/provider contract tests, integration env. |
| **Days 4–6** | Verify one end-to-end slice; clear surfaced dependencies. | Entitled learners complete journey; unauthorized denied. |
| **Days 6–8** | Add edge errors, multi-device data, regressions; prep release. | DoD, migrations, dashboards, guardrails, runbooks, recovery. |
| **Days 8–9** | Compatible deploy; open canary if eligible. | Monitor cohort, right-lesson flow, data, permissions. |
| **Days 9–10** | Check feedback, fix bugs, decide next exposure. | Evidence-backed go/pause/rollback; backlog updated. |
| **Per real Scrum cadence** | Review and Retrospective at each team’s Sprint end. | Inspect Increment/value and improve collaboration; never replace tests with demos. |

**Note:** data-affecting changes may need longer observation windows than ten days. Never force release before DoD or drop mandatory steps just to “hit the milestone.”

### 15.1. Illustrating Two Dependency Scenarios

**Scenario 1 — Team C finishes before B’s API:** build UI against a verified contract stub, **never marking the slice Done** until real integration passes DoD.

**Scenario 2 — Team B must alter schema mid-cycle:** apply expand–migrate–contract, test old/new versions, and notify A/C early. Never delete fields just to mark “migration done” while consumers remain unready.

## 16. Minimal Artifacts and Tooling Supporting Coordination

Good coordination **needs no massive documentation warehouse**, yet cross-boundary decisions must stay clear enough for newcomers and people outside meetings.

### 16.1. Lightweight, Useful Artifact Set

| Artifact / Signal | Question It Answers | Agreed Updater? |
| --- | --- | --- |
| **Product Goal + Product Backlog** | What are the product’s goal and value priority? | Product Owner accountable; teams contribute. |
| **Story map / value slices** | Which user journeys are completing across teams? | Developers and Product Owner collaborate. |
| **Acceptance examples / glossary** | Do teams share definitions of “access,” “unfinished,” “done”? | Domain experts and involved Developers. |
| **API / event contracts** | What are cross-team data structures and meanings? | Provider/consumer verify together. |
| **Dependency board** | What blocks work, who owns next steps, when is a decision due? | Dependency coordinators update. |
| **Shared DoD & test evidence** | Does the integrated Increment meet quality bars? | Scrum Teams apply jointly; Developers supply evidence. |
| **Release plan + runbook** | What are go/pause rules, rollback/repair, and decision rights? | Empowered release roles and involved teams. |
| **Outcome / quality dashboard** | Are learners getting value safely? | Product/tech teams with clear ownership. |
| **Brief decision log** | Why did scope, contracts, or schedules shift? | Decision-makers note rationale, impact, unknowns. |

### 16.2. Decisions Can Be Very Short Notes

```text
DECISION: D-12 — Rule for picking unfinished lesson
Context: B and C interpreted "most recent lesson" differently.
Decision: Use PO-confirmed business rule;
          do not treat "last opened" as synonymous with "not completed."
Impact: API contract, acceptance tests, UI label.
Participants: PO, Developers from B and C.
Required evidence: Test multiple unfinished lessons and lost-access cases.
Review trigger: After learner feedback from trial slice.
```

A **decision log** preserves rationale and impact without turning small choices into new approval meetings.

### 16.3. Caution with RACI/DACI Charts

RACI, DACI, or decision matrices can help across **multiple organizations/partners** with complex approvals. They are **not mandatory Scrum Guide components**.

If used, avoid:

- Giving multiple people “A” on the same decision with no tie-break rule.
- Turning the Product Owner into a voting committee where nobody is accountable.
- Using charts to **assign every task** to Developers, destroying self-management.
- Leaving sensitive-data release rights fuzzy.

**Assign roles only to the extent that speeds and safeguards decisions.**

## 17. Measuring Cross-Team Coordination: Value, Flow, and Quality

Organizations easily slip into unhelpful comparisons:

> “Team A’s velocity is 60 while Team B’s is only 30, so Team B is slowing releases.”

That comparison lacks foundation because **story points are internal scales** across differing work types, complexity, and risks. A team guarding critical permissions may log fewer points while preventing severe losses.

### 17.1. Useful Metric Groups

| Group | Examples | Decision It Supports |
| --- | --- | --- |
| **Customer outcome** | Enroll-and-open-lesson rate; time finding unfinished lessons; support contacts. | Are we solving the right learner problems? |
| **Shared quality** | Access bugs, lost/wrong progress, cross-module regressions, post-release defects. | Are Increments and releases safe? |
| **End-to-end flow** | Lead time from PBI start to journey Done; WIP, cycle time, work item age. | Where is work stuck and which policies should change? |
| **Dependencies** | Dependency age, handoff count, decision wait time, contract breaks. | Where do coordination bottlenecks sit? |
| **Delivery capability** | Fitting deploy frequency, lead time for changes, post-deploy incidents, recovery. | Can we ship small changes to users safely? |
| **Learning** | Hypothesis-driven experiments and results; time from feedback to backlog decisions. | Are teams learning and shifting priorities? |
| **Collaboration health** | Interruption rate, single-person reliance, decisionless meeting hours. | Is our coordination sustainable? |

### 17.2. Defining Consistent Measurement Boundaries

Suppose Team A’s `cycle time` starts when A picks a task and ends at PR merge, while Team C measures from story start to product release. **Those two metrics cannot be compared directly**.

For cross-team flow, agree on:

```text
Start = moment a cross-team PBI/slice truly begins active work
Finish = moment the integrated slice meets shared DoD

Cross-team cycle time = Finish - Start
Work item age = time from Start to now if not yet Finished
```

To measure **time until customers receive value**, add a separate **Release/Exposure** milestone rather than conflating it with DoD.

### 17.3. Example of a Cross-Team Bottleneck

Suppose slice L2 involves:

- 2 days execution in A.
- 3 days execution in B.
- 2 days execution in C.
- 5 days waiting for contract alignment.
- 4 days waiting for integration environment.
- 2 days waiting for release approval.

Do not mechanically sum all execution days if **A, B, and C work in parallel**. Whole-flow lead time requires **actual milestone timestamps** and dependency paths. Still, prominent wait blocks highlight where to investigate first: **contracts and integration**, rather than merely demanding faster coding.

### 17.4. Good Metrics Serve Conversations

A multi-team dashboard helps when it answers:

- Which value slices are **integrated and DoD-compliant**?
- Which dependencies are oldest, threatening Sprint Goals/Product Goals?
- Which learner outcomes shifted post-release?
- Which bugs or risks are **non-negotiable**?
- Which data remains **insufficient** to commit dates or expand rollouts?

**Never use data to rank teams by points**, or to mask that one team gets stuck with all the hardest testing.

## 18. When Teams Use Scrum, Kanban, or XP Differently

Inside one enterprise, not every team uses the exact same framework:

- Product teams may run **Scrum**.
- Ops/support teams with continuous arrivals may run **Kanban**.
- Dev teams practice **XP** techniques like TDD, pair programming, and CI.
- **Lean** thinking illuminates whole value streams and queues.

What must align **is not ceremony names**, but:

1. User behavior/value and linked goals.
2. Quality criteria and boundary contracts.
3. Support intake/request policies and priorities.
4. Verification/integration checkpoints and diagnostic data.
5. Release authority and recovery paths.
6. Product feedback and incident intake routes.
7. Cross-team improvement mechanisms.

### 18.1. Separating a Scrum Product from Cross-Product Services

If two Scrum Teams truly co-build one product, apply the **shared Product Goal, Product Backlog, Product Owner, and DoD** rules from section 3.

If an ops team serves multiple products, it can use fitting **Kanban workflows, WIP limits, and Service Level Expectations (SLE)** alongside service contracts with product teams. Never force them into matching dev Sprints solely to “synchronize Agile.”

### 18.2. Scaling Frameworks: Nexus, LeSS, SAFe

Approaches like **Nexus, Large-Scale Scrum (LeSS), and Scaled Agile Framework (SAFe)** offer multi-team coordination models. They are **not mandatory parts of the Scrum Guide** and differ in structure, roles, events, and governance scope.

This lesson does not assume a specific framework. Before adopting one, analyze:

- Do we genuinely need multiple teams on the same product?
- Do dependencies come from **architecture, team splits, product choices, or policies**?
- Would clear integration and backlogs clear bottlenecks without adding governance layers?
- How will the framework improve **value, integration, decision rights, and learning**?
- Are added meeting and coordination costs justified?

Never use “scaling” to justify **multiplying control roles**.

## 19. Common Mistakes

### 19.1. “Every Team Done Means the Product Is Done”

False when parts are unintegrated, contracts mismatch, or shared DoD fails. **Local Done does not automatically create a useful Increment.**

**Fix:** verify cross-team slices and shared quality.

### 19.2. “Matching Sprint End Dates Solves Dependencies”

False. Matching calendars will not fix API semantics, schemas, or bad data.

**Fix:** lock contracts early, integrate frequently, track dependencies.

### 19.3. “Scrum of Scrums Is a Mandatory Scrum Event”

False. It is an optional coordination practice.

**Fix:** use only when driving real decisions and unblocking impediments, never as a status-reading meeting.

### 19.4. “Each Team on One Product Should Have Its Own Product Backlog and Product Owner”

If genuinely **one Scrum product**, the Scrum Guide points to a **shared Product Goal, Product Backlog, and Product Owner**, plus shared DoD.

**Fix:** clarify product boundaries, ordering authority, and accountability.

### 19.5. “One Team Builds All APIs First, Another Tests Later Is Faster”

May maximize short-term utilization while delaying integration and inflating wait times.

**Fix:** vertical slices, contract-first, early journey checks.

### 19.6. “Passing Contract Tests Means Users Get Right Value”

Insufficient. Schemas can match while `resumeLessonId` selects the wrong lesson.

**Fix:** add risk-based acceptance and integration/E2E tests.

### 19.7. “Sprint Review Is the Release Gate”

False per the Scrum Guide. DoD-compliant Increments can release before Review when release conditions hold.

**Fix:** decouple Scrum inspection cycles from deploy/rollout cadences.

### 19.8. “Feature Flags Eliminate Need for Data Rollback”

False. Disabling a new path does not auto-repair corrupted records.

**Fix:** data-protection/reconciliation plans, compatibility tests, and recovery.

### 19.9. “200 OK Dashboard Means Learners Opened the Right Lesson”

False. Wrong business results still return HTTP 200.

**Fix:** monitor correctness, permissions/data, and user journeys.

### 19.10. “The Low-Velocity Team Is the Bottleneck”

Baseless when point scales, work types, and scopes differ.

**Fix:** inspect end-to-end flow, work item age, dependencies, and product results.

### 19.11. “Scheduled Releases Must Ship Every Planned Feature”

False when parts fail DoD or pose unacceptable risks.

**Fix:** transparent scope, ability to toggle/exclude unready features, quality gates.

### 19.12. “Customer Feedback Only Arrives at Sprint Review”

False. Gather feedback during live usage, support, interviews, and telemetry.

**Fix:** diverse feedback channels, reliable sources, clear backlog routing.

### 19.13. “Every Piece of Feedback Must Enter the Current Sprint”

False. Triage by risk, Product Goal, evidence, and priority authority; severe incidents follow incident policy.

**Fix:** distinguish safety outages, product defects, new hypotheses, and feature requests.

### 19.14. “More Sync Meetings Equal Better Coordination”

Not necessarily. Decisionless meetings raise WIP and wait times.

**Fix:** favor contracts, tests, policies, and brief written decisions; meet when right people must solve problems.

### 19.15. “Once Released, Feedback Belongs to Another Department”

Without paths back to the Product Backlog and bug fixing, teams keep building on wrong assumptions.

**Fix:** assign outcome tracking, incident owners, and production learning loops.

### 19.16. “Skipping Mandatory Tests Speeds Up the Release Train”

False when bugs, data loss, or DoD violations follow.

**Fix:** automate and test early, cut idle waits, never trim required quality.

## 20. Practical Process: Building a Small Multi-Team Coordination Loop

Teams can improve coordination **without rolling out a massive enterprise framework overnight**.

### Step 1 — Lock Product Boundaries and Value

Clarify **users, Product Goal, priority authority, and value streams**. If multiple Scrum Teams share one product, verify alignment with Scrum Guide rules on shared Product Goal, Product Backlog, Product Owner, and DoD.

### Step 2 — Map Journey and Pick One Vertical Slice

Choose a small enough behavior to integrate and verify, e.g.:

> “Enrolled learners open the right unfinished lesson; learners losing access are denied.”

Note parts needed from A/B/C, edge cases, assumptions, and Done criteria.

### Step 3 — Identify the Fewest Highest-Impact Dependencies

Do not list hundreds of links. Record dependencies **likely to block the value slice**: permissions, API contracts, data states, release prerequisites, security risks.

Assign a **coordinator and next step** per dependency; flag blockers clearly.

### Step 4 — Lock Examples/Contracts and Verification Paths

Write a few Given–When–Then scenarios confirmed by domain leads. Align data, APIs, error codes, and boundary checks.

Set up **integration tests** before waiting for any team to finish an entire feature.

### Step 5 — Integrate and Verify in Small Edits

Keep CI and tests reliable. Prioritize finishing older slices when blockers hit rather than opening extra PBIs just to look busy.

If teams run differing Sprint schedules, pick **event-based technical verification checkpoints** rather than forcing identical rituals needlessly.

### Step 6 — Build a Release Plan with Guardrails and Recovery

Pre-rollout, verify DoD, schema/client compatibility, permissions, and data. Pick technical/business signals, go/pause authority, and fitting rollback/roll-forward/repair paths.

Never expand rollout when **key signals go blind** or severe bugs remain unexplained.

### Step 7 — Gather Contextual Feedback and Decide Backlog Updates

Combine learner feedback, support, metrics, logs/traces, and outcomes. Separate:

- Firmly observed facts.
- Unverified hypotheses.
- Impact of reordering.
- Needed test/recovery additions.
- Next value slice to tackle.

### Step 8 — Improve the Coordination Mechanism Itself

Inspect lead time, aging dependencies, contract bugs, integration waits, and decisionless meetings. Trial **one verifiable tweak** such as earlier contract tests or capping dependency WIP.

Never judge improvement by meeting counts or chart counts.

## 21. Practice Exercises

### Exercise A — Distinguishing the Three Cadences

A team performs these activities:

1. Runs contract tests after an API edit.
2. Deploys Progress code to production behind an off flag.
3. Enables the feature for one learner cohort.
4. Discusses the Increment in Sprint Review.
5. Inspects data on learners clicking Resume Learning and opening the right lesson.
6. Revises the assumption that “most recent lesson” always means “unfinished lesson.”
7. Repairs data after catching an overwrite bug.
8. Runs E2E access tests in the integration environment.

**Task:** map each to **verification, release, feedback/learning, or recovery** cadences; explain why some serve multiple cadences. Never equate deploy with release, Sprint Review with first testing, or feedback with immediate build demands.

### Exercise B — Designing a Vertical Slice Across A/B/C

Product Goal:

> “Learners self-enroll and safely resume learning.”

Design a small initial slice, then answer:

1. What value/hypothesis needs verification?
2. Which behaviors do A, B, and C contribute?
3. Which contracts must lock early, and who are providers/consumers?
4. Write at least **five acceptance examples** covering happy path, lost access, no prior progress, duplicate submits, and multi-device.
5. Which tests are unit/contract/integration/E2E?
6. Which risks does the shared DoD guard?
7. How do we know the slice is truly usable rather than just merged modules?

### Exercise C — Reading a Dependency Table

Dependencies:

| ID | Issue | Status | Wait Age |
| --- | --- | --- | ---: |
| D1 | Team C lacks Team A’s expired-access error code. | Blocked. | 5 days |
| D2 | Team B wants to alter schema before old clients are checked. | Unverified. | 3 days |
| D3 | Team C awaits integration environment. | Blocked. | 7 days |
| D4 | Product Owner has not locked “unfinished lesson” semantics. | Needs decision. | 2 days |

Tasks:

1. Order handling **by slice impact and risk**, not wait age alone.
2. Identify **decision authorities** and collaborators.
3. State one verifiable next step per dependency.
4. Propose preventing D1 or D4 repeats using contracts/acceptance examples.
5. Explain why moving D3 to “Resolved” just after submitting an env request is wrong.

### Exercise D — Designing Coordination Without Useless Ceremonies

Three Scrum Teams on one product run different Sprint lengths. They have CI yet run end-to-end testing only monthly.

Design a mechanism covering:

- Shared **Product Goal, Product Backlog, Product Owner, and DoD** rules.
- Pre-build dependency clarification checkpoint.
- Appropriate technical verification cadence/signals.
- How to run Sprint Review without replacing integration.
- Separating release decisions from Review.
- Routing user feedback into Product Backlog order.
- One duplicate meeting/activity to drop or trim.

**Hint:** no need to force identical calendars without proven benefit; **usable integrated Increments** are non-negotiable.

### Exercise E — Verifying One Contract

Two teams disagree on `GET /courses/{courseId}/resume`. Team B returns the latest opened lesson; Team C wants the latest unfinished lesson by curriculum order. Team A warns about lost access.

Tasks:

1. Write at least **three Given–When–Then examples** clarifying semantics.
2. Propose API responses for **unfinished lesson present, none present, and unauthorized**.
3. Explain how **contract** and **business** tests differ.
4. Point out where trusted identity checks belong.
5. State how to evolve contracts without breaking older clients.
6. Write one **short decision log** for the chosen option.

### Exercise F — Reading Canary Data and Making Go/Pause Calls

Using the illustrative table in section 14:

- 1,000 valid measured clicks.
- 982 opened the right lesson.
- 18 opened the wrong lesson.
- 997 API calls returned HTTP 200.
- Two progress-overwrite bugs require investigation.

Answer:

1. What is the right-lesson open rate?
2. Why cannot HTTP 200 rate replace right-lesson rate?
3. Can we conclude 18 distinct learners were affected?
4. Which conditions force pausing rollout?
5. What evidence must Teams A/B/C supply?
6. Why might code rollback fail when data is corrupted?
7. Which signals are needed before resuming expansion?

**Guiding answer:** measured right-lesson rate is **98.2%**, wrong-lesson rate **1.8%**, HTTP 200 rate **99.7%**. Rates measure different phenomena; click count does not equal unique users. Never expand while unverified data-loss risks or guardrail breaches remain.

### Exercise G — Distinguishing One Product from Multiple Products

Examine two scenarios:

**Scenario 1:** Three Scrum Teams build one Java learning app for one learner audience, split by Catalog, Progress, and Web capabilities.

**Scenario 2:** One team runs a shared auth service used by the Java app, a commerce app, and an admin portal; each product holds distinct goals.

Tasks:

- Analyze why **shared Product Goal, Product Backlog, Product Owner, and DoD** apply differently.
- Propose service contracts and priority policies for cross-product dependencies.
- Separate Product Owner accountability from Developer self-management choices.
- Explain why “multiple teams” never automatically dictates one single scaling framework.

### Exercise H — Measuring Flow Without Ranking Velocity

Team A reports 60 Done story points, Team B 30, Team C 45. Releases still drag because integration testing and contract checks routinely take days.

Tasks:

1. Explain why you cannot conclude Team B is slower than Team A.
2. Propose **three cross-team metrics or observations** to locate bottlenecks.
3. Propose **two quality and outcome signals** protecting learners.
4. Write a small improvement hypothesis, e.g., **running contract tests earlier**.
5. Define what to measure to judge effectiveness plus confounding factors.

### Exercise I — Writing a Stakeholder Notice

Teams launched a canary yet had to pause because some learners opened wrong lessons, with possible data loss unconfirmed. Write a **6–8 sentence** notice:

- State feature, trial scope, and observed issue.
- Separate **known facts** from **under investigation**.
- State actions halting expansion and mitigating impact.
- Avoid blaming one team without evidence.
- Never claim rollback repaired data before verification.
- Note verification steps and conditions for revisiting rollout.
- Explain how feedback feeds into Product Backlog/test updates.

### Self-Assessment Checklist

| Question | Sign of Clear Understanding |
| --- | --- |
| How do the three cadences differ? | Knows quality verification, user release, and feedback connect without needing identical calendars. |
| What do Scrum Teams on one product share? | Shared Product Goal, Product Backlog, Product Owner, and DoD. |
| Is Sprint synchronization mandatory? | Not a Scrum Guide rule requiring identical start/end dates. |
| Why slice vertically across teams? | Delivers complete user behavior and early verification instead of isolated module Dones. |
| Do contract tests alone prove value? | No; semantics, integration, permissions, and journeys must still be checked. |
| Can releases happen before Sprint Review? | Yes, once Increments meet DoD and applicable release conditions hold. |
| Do canaries/flags replace data planning? | No; dedicated data protection and recovery remain essential. |
| Where does feedback go? | Triaged into accountable backlog decisions or incident fixes. |
| How measure coordination? | End-to-end flow, dependencies, quality, outcomes, delivery capability—never team velocity rankings. |

## 22. Summary

1. **Multi-team coordination is value-stream coordination**, not summing local progress reports.
2. **Verification cadence** confirms behaviors, contracts, and Increments; **release cadence** delivers changes safely to users; **feedback cadence** reveals real user value and needed pivots.
3. The three cadences **must connect via data and decisions**, without needing identical Sprint, deploy, or survey dates.
4. When multiple **Scrum Teams build one product**, they share **Product Goal, Product Backlog, Product Owner, and Definition of Done** per the Scrum Guide.
5. **Vertical slices, acceptance examples, contract tests, integration/E2E tests, and CI** catch cross-team mismatches pre-release; separate team demos never suffice.
6. **Dependencies span semantics, engineering, data, timing, and ops**; manage proactively by risk, owner, and next step rather than multiplying meetings.
7. **Release plans** require scope, quality, version compatibility, rollout, observability, guardrails, and recovery; **toggling flags or rolling back code never heals corrupted data**.
8. **Customer feedback** blends qualitative, quantitative, behavioral, and safety signals; triage results into backlog choices instead of filing reports away.
9. **Cross-team measurement** inspects whole-flow speed, dependencies, quality, and outcomes; team velocities are never leaderboards.
10. **Never mechanically adopt a scaling framework** before understanding product boundaries, team splits, architecture, and real bottlenecks.
11. **Continuous verification and learning** let multiple teams still ship products as **one coherent user experience**.

Before wrapping any multi-team coordination cycle, ask:

> **“Which end-to-end learner outcome has been verified usable, how do we release it safely, and what customer evidence will guide what changes next?”**

## References

- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — multiple Scrum Teams on one product, Product Goal, Product Backlog, Product Owner, Definition of Done, Increment, and Sprint Review.
- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — early feedback, collaboration, frequent software delivery, and continuous improvement.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/) — workflows, WIP, throughput, work item age, cycle time, and service expectations.
- [Scrum.org — Nexus Guide](https://www.scrum.org/resources/nexus-guide) — reference option for coordinating multiple Scrum Teams building an integrated Increment; not Scrum Guide mandatory.
- [LeSS — Large-Scale Scrum](https://less.works/) — reference on Scrum principles at multi-team scale and product-oriented organization.
- [Scaled Agile Framework](https://scaledagileframework.com/) — reference on enterprise-scale coordination models; not automatically suitable for every context.
- [Martin Fowler — Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — frequent integration and automated testing.
- [Martin Fowler — Evolutionary Database Design](https://martinfowler.com/articles/evodb.html) — controlled, compatible data changes.
- [Martin Fowler — Feature Toggles](https://martinfowler.com/articles/feature-toggles.html) — decoupling deployment from feature exposure and managing flag risk.
- [DORA](https://dora.dev/) — research on change-delivery capability and operational stability.
- [OpenTelemetry — Observability Primer](https://opentelemetry.io/docs/concepts/observability-primer/) — logs, metrics, traces, and system observability.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/) — expressing cross-team business examples with Given–When–Then.
