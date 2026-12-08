# Applying a Shared Definition of Done When Multiple Teams Develop One Product

## 1. One Product, Multiple Teams: "My Part Is Finished" Is Not Necessarily Done

An online learning platform may be developed by multiple Scrum Teams working on **one product**. Suppose Team A owns login and authorization, Team B owns lessons and progress, and Team C owns course-page experience. Every team reports its work complete:

- Team A updated authentication and lesson-access APIs.
- Team B added logic finding the next lesson from progress data.
- Team C rendered the "Resume Learning" button in the UI.

However, when combined, the system allows opening lessons via direct URLs without permission checks, or the UI calls a different API version than deployed. **Isolated pieces may run, yet the shared product cannot be used safely.**

This happens when each team interprets "Done" differently: UI only needs local rendering, backend only needs green unit tests, and integration waits until month-end assembly. In Agile, that pushes defects and feedback to the end, undermining incremental delivery.

The **Definition of Done (DoD)** gives members and teams one shared standard to know when an **Increment** genuinely meets required product quality. According to the 2020 Scrum Guide:

> The Definition of Done is a formal description of the state of the Increment when it meets the quality measures required for the product.

The core lesson here: **When multiple Scrum Teams work together on a product, they must mutually define and comply with the same Definition of Done.** Having multiple teams, repositories, or technical components does not split one shared product into independent quality bars.

## 2. Where Does the DoD Sit Among Scrum Artifacts and Commitments?

Scrum has three artifacts and three commitments attached to them:

| Scrum Artifact | Commitment | Role |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | Makes transparent work needed to improve the product and long-term objective |
| **Sprint Backlog** | **Sprint Goal** | Makes transparent the Sprint objective and execution plan |
| **Increment** | **Definition of Done** | Makes transparent mandatory quality level for work to count as complete |

The Product Goal states **what outcome we aim for**, the Sprint Goal states **why the current Sprint is valuable**, and the Definition of Done specifies **quality conditions for a piece of the product to be genuinely complete**. All three commitments reinforce rather than replace one another.

In Scrum, an Increment is a concrete stepping stone toward the Product Goal. Each Increment must be **additive to all prior Increments** and thoroughly verified so all parts work together. An Increment must be **usable** to deliver value. When a Product Backlog Item meets the DoD, an Increment is born; multiple Increments can emerge in the same Sprint.

If a PBI **does not meet the DoD**, it **cannot count as part of a completed Increment, cannot be released as finished, and cannot be presented at Sprint Review as a Done Increment**. Teams can still transparently discuss unfinished work or risks, yet never attach Done labels to hide missing quality. Undone work returns to the Product Backlog for reconsideration.

### DoD Is Not a Ceremonial Check at Sprint End

A team can satisfy the DoD and produce Increments **multiple times within a Sprint**. Sprint Review is not a mandatory release gate; an Increment can be provided to stakeholders before the Sprint ends once relevant conditions are satisfied. Therefore, the DoD must be executed **during development and integration**, rather than crammed into demo day.

~~~mermaid
flowchart TD
    A["Shared Product Goal"] --> B["Shared Product Backlog"]
    B --> C["Scrum Teams select and build PBIs"]
    C --> D["Integrate and verify one shared product"]
    D --> E{"Meets shared DoD?"}
    E -->|"No"| F["Fix defects, finish work, re-verify"]
    F --> D
    E -->|"Yes"| G["Usable Increment added to product"]
    G --> H["Gather feedback, inspect outcomes"]
    H --> I["Adapt Product Backlog"]
    I --> C
~~~

## 3. When Do Multiple Scrum Teams Need One Shared DoD?

The Scrum Guide is clear: if multiple Scrum Teams work together on **a product**, they must **mutually define and comply with the same Definition of Done**. When a Scrum Team grows too large and reorganizes into multiple Scrum Teams focused on that product, they also share the **same Product Goal, Product Backlog, and Product Owner**.

The boundary is the **product boundary**, not department count, repository count, or org charts.

| Situation | How to Apply DoD |
| --- | --- |
| Two Scrum Teams build capabilities of one learning platform | One shared DoD suited to the product; never lower bars between teams |
| One team builds UI, another builds progress service for one product | Technical split does not exempt teams from integration and shared DoD |
| Organization mandates shared security/testing standards | Every Scrum Team follows org standard as **a minimum**, adding per product needs |
| Two distinct products with different contexts and risks | Can use distinct DoDs tailored to each product while honoring org standards |
| One team wants deeper checks for its component | May add fitting practices or checks, provided it never weakens the product's shared DoD |

### Organizational Standards and Product DoD

If the Definition of Done is part of organizational standards, **all Scrum Teams must follow it as a minimum**. Where no org standard exists, the Scrum Team creates an appropriate DoD for the product. With multiple Scrum Teams on one product, teams mutually define and comply with one shared DoD.

Example: the organization requires authorization checks and prohibits sensitive info in logs. The online learning product also needs progress integrity verification. The product's shared DoD must capture both applicable org standards and these product-specific quality needs.

A shared DoD **does not forbid** specialized tests: the payments team tests callback idempotency, while the learning team tests lesson-completion states. Yet critical checks protecting Increment quality must appear in **shared criteria with explicit applicability conditions**, rather than letting one team declare Done while a related risk goes untested.

### Shared DoD Does Not Mean One QA Team Tests for Everyone

The DoD is a **shared quality standard**, not the name of a department or approval queue. Developers across Scrum Teams are accountable for creating Increments meeting the DoD; QA, security, and operations skills can collaborate or advise deeply, yet no late QA gate can substitute for quality built in from the start.

## 4. Distinguishing DoD, Acceptance Criteria, Definition of Ready, and Release

This is the most frequent source of confusion when multiple teams coordinate.

| Concept | Question Answered | Scope and Examples |
| --- | --- | --- |
| **Definition of Done (DoD)** | When does an Increment have enough quality to count as complete? | Applied consistently across the product: integration, tests, security, suitable operability |
| **Acceptance criteria** | What behavior must a specific story/PBI exhibit? | Free enrollment prevents duplicates, checks learning permissions, reports accurate status |
| **Definition of Ready (DoR)**, if used | What understanding is needed before starting a PBI? | Clear user, core rules, dependencies; **not a mandatory Scrum component** |
| **Release checklist / release conditions** | Should we expose this version to users right now? | Business timing, ops, rollout plans, legal or non-Scrum approvals |
| **Task checklist** | Which concrete steps must be executed? | Write API, add UI, create test data, update docs |

**Acceptance criteria** specify item-level behavior; they **do not replace the DoD**. If the "Resume Learning" story navigates nicely in a demo yet skips DoD authorization tests, the story is not Done. Conversely, code meeting generic engineering checks yet failing agreed business behavior is also incomplete.

**DoD and release are two separate decisions.** An Increment meeting the DoD is usable, yet the organization chooses suitable release timing and audiences—for instance, using a feature flag for gradual learner rollout. Not every Sprint end requires a release, nor can "no release scheduled yet" justify marking untested code Done.

For data changes not trivially reversible, toggling off a feature flag will not restore data. Release conditions, data migrations, and recovery plans must be evaluated against real risk.

## 5. How Do Teams Co-Create a Shared DoD?

A useful DoD must be **clear, verifiable, fitted to the product, and understood identically by every team**. Never start by stapling every department's checklist into a massive list where nobody knows what risk each item guards.

### Step 1 — Align on Product Boundaries and Value Flows

Identify which components form a coherent experience. For example, clicking "Resume Learning" involves simultaneously:

- Identity, login sessions, and access permissions.
- Progress data and rules selecting the next lesson.
- UI, navigation, and error messages.
- Event tracking and operational systems.

Testing each system in isolation does not prove a usable experience. **Integrating changes into one shared product** is non-negotiable.

### Step 2 — Identify Mandatory Organizational Standards

Review existing rules on security, privacy, data handling, availability, accessibility, or compliance. The organization may set a shared minimum; teams must never drop a requirement merely because it makes stories harder to finish.

### Step 3 — Gather Product-Specific Quality Risks

Discuss with Developers, the Product Owner, and needed specialists:

- Which bugs directly harm users or business outcomes?
- Where do API contracts between teams typically drift?
- Could learner data face unauthorized access or progress loss during sync?
- Do schema changes or asynchronous deployments risk compatibility failures?
- Can the Increment be verified in a fitting integration environment?

Translate risks into **verifiable quality conditions**, never stopping at slogans like "ensure high quality."

### Step 4 — Write Verifiable Criteria and Evidence

Replace "fully tested" with concrete conditions: "mandatory automated tests pass on the integrated build, high-risk authorization scenarios are verified, zero open critical defects violate shared policy." Specific performance or security thresholds must align with **product requirements**, not arbitrary numbers forced onto every feature.

### Step 5 — Test the DoD Against a Real Vertical Slice

Take one PBI spanning UI, backend, and data and inspect:

- Is any criterion unverifiable due to missing environments or permissions?
- Is any critical step interpreted differently by Team A and Team B?
- Is there pointless duplicate checking or avoidable wait queues?
- Do criteria catch defects before end-of-Sprint integration?

Adapt work organization and technical capabilities to meet the DoD. Never solve friction by **lowering standards**.

### Step 6 — Publish, Maintain, and Improve in Coordination

Keep the DoD easy to find, explainable with examples, and tied to daily work. When the product's DoD must change, Scrum Teams must **coordinate and align** so Team A does not follow an old version while Team B follows a new one. A data-policy update or production defect may trigger adding a new criterion.

The PO understands implications for value, quality, and order; Developers determine how to meet criteria; Scrum Masters support Scrum effectiveness and remove coordination impediments.

## 6. Example of a Shared Definition of Done for a Learning Platform

The table below is a **reference sample**, not a mandatory Scrum Guide list. A real product must adapt it to risk levels, organizational standards, and architecture.

| Criterion Group | Verifiable Phrasing | Possible Evidence |
| --- | --- | --- |
| **Integration** | Changes integrated into shared version; related components work together | Passing integration build/pipeline and real flow tests |
| **Business behavior** | Relevant acceptance criteria verified; key exceptions handled | Tests, business examples, checks with domain experts |
| **Regression testing** | Mandatory tests at fitting layers pass; existing behavior intact | CI output, unit/integration/contract tests per scope |
| **Authorization & data** | Access enforced at authoritative boundaries; sensitive data protected | Authorization test cases, data review, needed security checks |
| **API compatibility** | Providers/consumers meet contracts and handle transition versions safely | Contract tests, integration and compatibility checks |
| **Data integrity** | Schema changes, retries, errors, and legacy data respect defined rules | Migration tests, retry scenarios, sample data checks |
| **Performance / reliability** | Meets agreed thresholds and quality scenarios when relevant | Load tests, timeouts, suitable recovery checks |
| **Accessibility** | New UI journeys meet accessibility standards applicable to the product | Keyboard checks, control labels, assistive tool tests when needed |
| **Observability & ops** | Ability to detect, diagnose, and respond to critical failures without logging sensitive data | Controlled dashboards/logs/alerts, runbooks, test scenarios |
| **Docs & shared knowledge** | Impacted API, business, or operational docs updated | Brief docs, decision notes, guides for affected users |
| **Code quality** | Changes reviewed per policy; no blocking or unacceptable defects per shared bar | Review records, static analysis, resolved bug list |
| **Usability readiness** | Increment usable under defined conditions without relying on unfinished components lacking operational support | End-to-end flows, integration environment, transition plan if needed |

Some criteria carry an **"as applicable"** note: UI accessibility checks apply only when UI changes occur; data-free changes may skip migrations. Applicability rules must remain transparent and consistent—never abuse "not applicable" to skip real risk checks.

### Writing Clear Criteria Instead of Vague Phrases

| Hard-to-Verify Phrasing | More Useful Phrasing |
| --- | --- |
| "Good quality." | "Zero unresolved blocker/critical defects per shared rules, and all mandatory tests pass." |
| "Tested." | "Relevant acceptance, authorization, and regression scenarios verified on the integrated build." |
| "Backend done." | "API contract aligns with consumers; contract tests and related integration flows pass." |
| "Deployable." | "Integrated build deploys per defined process; data/compatibility changes have fitting handling." |
| "Security OK." | "Identified unauthorized access cases are blocked and applicable policy security checks pass." |

The DoD does not need to list every test case. It sets the **shared quality level**; item-specific business cases live in acceptance criteria, test suites, and related docs.

## 7. Cross-Team Example: One User Story Spanning Three Components

### 7.1. Product Goal and User Story

Suppose the Product Goal is helping learners maintain early-course momentum through a reliable learning experience. The PO prioritizes a user story:

> "As an authorized learner, I want to resume from the next lesson when returning to the course page so that I do not have to hunt for my place."

Delivering that capability needs at least three components:

- **Team A – learning access:** authentication, enrollment state, lesson access checks.
- **Team B – progress:** determining the valid next lesson per completion rules.
- **Team C – experience:** rendering the resume action and handling success/failure states.

~~~mermaid
flowchart LR
    U["Learner opens course page"] --> UI["Team C: Resume Learning UI"]
    UI --> AUTH["Team A: Verify learning access"]
    AUTH --> PROG["Team B: Query progress"]
    PROG --> NEXT["Determine valid next lesson"]
    NEXT --> UI
    UI --> L["Learner opens exact permitted lesson"]
    AUTH -. "No access" .-> DENY["Block unauthorized access"]
    PROG -. "No lessons left" .-> DONE["Display course completed"]
~~~

If Team C finishes the UI while Team B has not supplied reliable data, **the full-journey user story fails the DoD**. If the progress API finishes yet is not integrated with access checks, **the product Increment is still unproven safe for use**.

### 7.2. Story Acceptance Criteria

~~~gherkin
Feature: Resume learning from the course page

  Scenario: Learner has access and a next lesson exists
    Given the learner is logged in and has course access
    And one lesson is recorded completed per rules
    When the learner opens the course page and chooses "Resume learning"
    Then the system opens the exact valid next lesson
    And does not corrupt current progress state

  Scenario: Unauthorized user uses a direct link
    Given a user lacks access rights to course content
    When the user requests a direct link to a lesson
    Then the system denies access at the authoritative boundary
    And reveals no restricted learning info

  Scenario: Learner completed the final lesson
    Given the learner has access and completed the final lesson
    When the learner opens the course page
    Then the system shows an appropriate completion state
    And does not redirect to a non-existent lesson
~~~

These scenarios illustrate hypothetical policy; domain owners must confirm what "completed" and "next lesson" mean, especially if courses allow non-linear study.

### 7.3. Checking Against Shared DoD Across the Journey

| Shared Condition | Evidence Needed for This Story |
| --- | --- |
| Increment integration | UI, learning access, and progress run on the same integrated build |
| Business verification | Three Gherkin scenarios executed/verified, plus missing-data cases per risk |
| Permission control | Lessons blocked without permission even on direct requests |
| Contract compatibility | Progress API response matches consumer expectations, handles no-more-lessons state |
| Regression | Does not break prior enrollment, lesson opening, or progress saving |
| Operations | Navigation/progress errors diagnosable without exposing sensitive info |
| General quality | Reviews, pipelines, and relevant checks pass with zero blocking bugs |

Creating three tasks across three teams **does not yield three independent Increments for this story**. Teams must evaluate outcomes at the **shared product level**. Work can split into smaller PBIs only when each PBI genuinely produces a usable Increment meeting the DoD; never label an incomplete implementation task a Done PBI just to tally completion points.

## 8. Continuous Integration Prevents Piling "True Done" at the End

When multiple teams change one product, assembling code only at Sprint end creates major risks:

- API contracts between Teams A and B may have drifted.
- Progress data rules no longer match the UI.
- New schemas break currently running versions.
- Each team's local tests stay green while end-to-end flows fail.
- Authorization bugs appear only when components connect.

An engineering setup supporting a shared DoD typically includes **continuous integration (CI)**, multi-layer automated tests, contract checks, change reviews, and a trustworthy integration environment. XP practices like automated testing, refactoring, and small-slice development keep the product adaptable.

### Layers of Verification Evidence

| Check Layer | What Issues Does It Catch? | Key Caution |
| --- | --- | --- |
| **Unit tests** | Next-lesson calculation rules, conditions, edge variants | Fast, yet do not prove services coordinate properly |
| **Component/service tests** | One service's behavior with controlled data and dependencies | Avoid mocks diverging wildly from real environments |
| **API/contract tests** | Compatibility between API providers and consumers | Need checks triggered whenever contracts evolve |
| **Integration tests** | Connecting services, databases, events, and permissions | Higher environment cost; target high-value/high-risk flows |
| **End-to-end tests** | Complete user journeys across components | No need to automate every variant via UI; focus on core journeys |
| **Security/performance/ops checks** | Unauthorized access, sensitive data, load, and observability | Depth and thresholds reflect product risk |

**Scrum has no rule requiring a specific CI/CD tool or fixed coverage percentage.** Teams decide how to fulfill agreed quality criteria, prioritizing checks that deliver fast, reliable feedback.

### Coordinating Cross-Team Changes

If Team B wants to change an API response field from numeric status codes to string statuses, they must:

1. Clarify impact on Team C and other consumers.
2. Agree on contracts or backward-compatibility strategies during transition.
3. Add/update contract and integration tests.
4. Coordinate deployment order if multiple versions coexist.
5. Verify the integrated build meets the DoD before declaring the Increment Done.

If a change forces every system to deploy simultaneously, teams should recognize that risk and consider compatible phased steps. The goal is cutting late-stage coupling, **not adding an approval meeting for every API tweak**.

## 9. Who Is Accountable for Meeting the Shared DoD Across Teams?

Scrum defines Developers as accountable for quality by adhering to the Definition of Done. When multiple Scrum Teams share one product, **all teams comply with one DoD**; there is no excuse to dump quality accountability onto a late "final QA team."

| Coordination Question | Appropriate Approach |
| --- | --- |
| Who clarifies value and PBI order? | Shared Product Owner accountable for effective Product Backlog |
| Who creates Increments and meets DoD? | Developers across Scrum Teams collaborate to build integrated quality software |
| Who resolves design/API dependencies? | Relevant specialists communicate directly, update contracts, and run shared checks |
| Who supports Scrum effectiveness and cross-team impediments? | Scrum Master(s) support Scrum Teams and org aligned with their accountability |
| Who defines domain/safety-specific rules? | Authorized domain experts supply requirements; teams turn them into verifiable criteria |
| Who confirms a PBI is Done? | Based on **meeting the DoD and relevant criteria**, not merely a manager's or late QA sign-off |

### Make Dependencies Transparent Right at Planning

If Team C needs Team B's endpoint, that is a risk to clarify during refinement and Sprint Planning—never wait until demo day. Teams can form a cross-team vertical slice, or prioritize a foundational capability that genuinely integrates and delivers usable value. Developers choose practical coordination; the Product Owner weighs PBI value and order.

### Avoid Unnecessary Coordination Hierarchies

A shared DoD does not mean Team A becomes the "boss" approving Team B, nor does the Scrum Master become a cross-team schedule manager. Architectural, quality, and operational decisions rely on shared standards, direct specialist collaboration, automation, and clear conflict-resolution paths.

## 10. Practicing a Shared DoD in Sprint Planning, Daily Scrum, and Sprint Review

### Refinement and Sprint Planning

When clarifying PBIs, teams must recognize **all work needed to meet the DoD**: not just coding, but integration, testing, access permissions, data, operability, and cross-team dependencies. A seemingly small story may require slicing or a spike if external contracts remain unclear.

Sprint Goals guide work selection and collaboration; the DoD defines non-negotiable quality. Teams serving one product may run separate Sprints inside one product structure, yet **must never use conflicting DoDs** that stop Increments from connecting.

### During the Sprint and Daily Scrum

Daily Scrum lets Developers inspect progress toward the Sprint Goal and adapt the Sprint Backlog. Teams can add lightweight cross-team syncs when needed: aligning API versions, clearing blockers, sharing pipeline signals, and timing integrations. Such mechanisms **do not replace Scrum events** and need not become heavy meeting calendars.

### At Sprint Review

The Scrum Team and stakeholders inspect **Increments meeting the DoD** and Product Goal progress. If "Resume Learning" runs only on mocks without real permission checks, never present it as a completed Increment. Teams can transparently explain unfinished items and backlog impacts without lowering quality just to show more features at Review.

Increments **can be released prior to Sprint Review**. Review inspects results and adapts product direction, not a mandatory release-approval gate.

### At Sprint Retrospective

When integration defects repeat, teams inspect causes in contracts, environments, tests, or work design and pick concrete experiments. For example:

- Run contract tests whenever APIs change.
- Add a cross-component authorization test into the integration pipeline.
- Reduce waiting times for test environments.
- Slice stories smaller for daily integration.

**Improving how we meet the DoD** differs from **reducing DoD standards**. If finishing steadily fails, locate bottlenecks and build technical capability rather than marking subpar work Done.

## 11. Handling Difficult Cases: Local Done, Exceptions, and Releases

| Situation | Can Shared PBI/Increment Count as Done? | Handling |
| --- | --- | --- |
| UI runs on mocks; real API unintegrated | **No**, if integrated behavior is part of the PBI | Complete connection and verify per DoD |
| Each team's unit tests pass, yet E2E fails | **No** | Fix coordination bugs and run regressions |
| Passes acceptance criteria yet leaks another learner's data | **No** | Fix authorization, assess incident, run security checks |
| Integrated and meets DoD, yet feature flag off for broad users | **Can be Done**, if Increment is usable and DoD met | Separate release/rollout choice from quality status |
| Coding done, yet mandatory data migration untested | **No** | Verify migration, compatibility, and operational plans |
| Non-UI component skips UI accessibility tests | **Can skip UI criterion**, if DoD defines applicability clearly | Verify remaining criteria fitting component scope |
| API team adds deeper specialized security checks | **No conflict**, if shared DoD is still met | Continue risk-specific checks and share lessons |
| Manager approves skipping mandatory security checks | **Signature cannot replace DoD** | Resolve risk via proper governance before declaring Done |

### What If a Genuine Exception Arises?

Sometimes verification is blocked by unavailable external environments or tools. Teams must **keep unmet DoD conditions transparent** and reassess scope/execution. An emergency incident-response release under org rules does not retroactively make software a DoD-compliant Increment. Never invent "silent exceptions" per Sprint to pretty up completion metrics.

If a DoD criterion is worded too vaguely, misfits the product, or resists verification, teams should **jointly improve the definition and verification method**, preserving org standards and needed product quality. Updating the DoD must stay transparent and never retroactively mark prior incomplete items Done.

## 12. Using Metrics to Improve Shared DoD Adherence

A well-written DoD can still hide large integration queues or post-release bugs in practice. Combine engineering evidence with workflow data:

| Metric / Signal | What Can Be Observed? | Pitfall to Avoid |
| --- | --- | --- |
| **Late integration defects** | Issues with cross-team contracts or shared tests | Blaming one team immediately without inspecting the system |
| **Test/integration wait time** | Environments, pipelines, or dependencies forming bottlenecks | Cutting critical tests to shrink numbers |
| **Cycle time** | Time for a PBI from start to completion per policy | Altering Done definition to artificially shrink cycle time |
| **Work item age** | Which PBIs sit too long and risk stalling | Tracking only Done items while ignoring stuck work |
| **WIP** | Too many items open concurrently? | Pushing work into "locally done" states to hide WIP |
| **Throughput** | Completed items per time period | Comparing teams with vastly different item sizes as equal units |
| **Post-release defects** | Whether real quality stays protected | Counting bugs without considering user impact severity |
| **Product outcomes** | Do learners enroll and continue studying better? | Equating higher Done ticket counts with higher value |

Teams can visualize flow via Kanban—"In Progress → Testing → Integration → Done"—limit WIP, and watch aging items. Still, **Done on the board** must match the **product DoD**; never maintain separate per-team Done columns and add them up as finished Increments.

**Velocity/story points**, if used for internal forecasting, are never productivity comparisons across Scrum Teams. Different teams estimate differently; rising point totals do not prove a better product.

## 13. Suggested Coordination Model for Multiple Scrum Teams

A lean operating rhythm can follow these loops:

1. **Before execution:** Product Owner clarifies Product Goal, Product Backlog, and priorities; Developers across teams slice work, surface dependencies, and align on acceptance criteria and DoD conditions.
2. **During development:** integrate small changes frequently, run fitting automated tests, check cross-team contracts, and clear blockers directly.
3. **As a PBI nears Done:** verify real user journeys against shared criteria, rather than just summing individual team task states.
4. **Once an Increment exists:** confirm DoD met, release when appropriate, and collect feedback evidence.
5. **After observing:** Scrum Team and stakeholders inspect outcomes at Sprint Review, PO updates backlog order; teams refine engineering/collaboration in Retrospectives.
6. **When new risks emerge:** jointly revisit the DoD and checks rather than silently creating conflicting local rules.

~~~mermaid
flowchart TD
    A["One Product Owner + Product Goal + Product Backlog"] --> B["Scrum Teams select valuable slices"]
    B --> C["Develop in parallel yet integrate continuously"]
    C --> D["Verify shared DoD at product level"]
    D --> E{"All applicable criteria met?"}
    E -->|"No"| F["Fix defects / resolve dependencies together"]
    F --> C
    E -->|"Yes"| G["Usable Increment"]
    G --> H["Release as fitting and inspect feedback"]
    H --> I["Improve backlog and coordination"]
    I --> B
~~~

This is an **illustrative practical model**, not a Scrum rule adding mandatory events. Organizations can pick different tools and sync cadences provided transparency, self-management, usable Increments, and one shared DoD remain intact.

## 14. Anti-Patterns When Multiple Teams Share One Product

| Anti-Pattern | Consequence | Remedy |
| --- | --- | --- |
| **Each team keeps an incompatible Done definition** | Nobody knows how complete the product really is | Co-create and uphold one shared product DoD |
| **Done = code merged into team repo** | API, access, and data mismatches surface only when combined | Test on integrated builds and cross-component journeys |
| **Piling all integration tests at Sprint/quarter end** | Bugs appear late; no steady Increments | Integrate continuously; verify contracts and key flows early |
| **Dedicated QA team acting as quality gate for Developers** | Delays, diffused quality ownership | Developers build quality in; engage specialists collaboratively |
| **DoD is a long checklist without evidence** | Inconsistent sign-offs, opaque quality | Write verifiable criteria and automate appropriately |
| **Lowering DoD to make demo** | Growing technical debt, false Done | Cut functional scope or adjust plans instead of dropping quality |
| **Confusing acceptance criteria with DoD** | Story passes one scenario yet lacks safety/operability | Combine business behavior and shared quality standards |
| **Confusing DoD with release decision** | Delayed value delivery or assuming released means Done | Separate Increment quality from rollout timing |
| **Changing API contracts without informing consumers** | Breaks integration despite green local tests | Test compatibility, publish changes, coordinate versions |
| **Counting local tickets to measure value** | Three Done tasks reported as three valuable Increments | Measure usability, shared DoD, and outcomes |
| **Using vague bars like "fully tested"** | Every team interprets differently | Define test layers and clear applicability rules |
| **Treating DoD changes as one team's private decision** | Fragmented standards, friction, dependency failures | Align changes together and honor org standards |

The aim of a shared DoD is not guaranteeing zero bugs ever. It makes quality **transparent and inspectable**, cutting risk when multiple teams touch one product so Increments ship reliably.

## 15. Practice Exercise: Designing a Shared DoD for Three Scrum Teams

### 15.1. Context

Three Scrum Teams co-develop an online learning platform:

- **Team Identity:** accounts, login, access permissions.
- **Team Learning:** lessons, progress, completion status.
- **Team Experience:** course page, navigation, learner interaction.

Product Goal: enable learners to start, return, and resume learning safely with accurate progress.

In the past Sprint:

1. Team Experience finished the "Resume Learning" UI and frontend unit tests.
2. Team Learning finished the next-lesson API, yet did not check contracts with the new UI.
3. Team Identity updated authorization policies, yet has not deployed them to the integration environment.
4. A local demo worked using mock data, yet testing real direct URLs risks bypassing access checks.
5. Each team uses a different Done checklist.

### 15.2. Tasks

1. Explain **why the three teams cannot call the full "Resume Learning" user story Done** from those five facts.
2. Write **one shared DoD** with at least six verifiable criteria covering integration, business logic, authorization, regression, data, and operations.
3. Separate **three story acceptance criteria** from shared quality criteria.
4. Specify **evidence** verifying each condition rather than writing "QA approved."
5. Propose **one CI/integration change** to catch errors earlier.
6. Explain what to do if the UI is done yet the API contract is wrong: how should work status be logged and discussed at Sprint Review?
7. Pick one flow metric and one product metric to see whether better coordination delivers value.

### 15.3. Reference Solution

**Why not Done?** New parts work locally, fail to prove end-to-end usability together, and miss safe access controls; moreover, the three teams lack a unified DoD for evaluating Increments.

**Candidate shared DoD:**

| Condition | Expected Evidence |
| --- | --- |
| Integrated build of relevant changes works | Passing integration build/pipeline and real user-flow test |
| Key acceptance scenarios verified | Test results for lesson-available, course-completed, and unauthorized cases |
| Server-side access control cannot be bypassed | Tests hitting direct unauthorized links and other learners' data |
| Cross-team APIs stay compatible in integration build | Passing contract tests between providers and consumers |
| Progress never read or written wrongly per agreed rules | Legacy data, retry, and missing-data tests when applicable |
| Mandatory regression tests and quality reviews pass | Green CI, review records, blocking bugs resolved |
| Critical errors diagnosable without leaking personal data | Checked logs/metrics and fitting incident handling |

**Story-specific acceptance criteria:** (1) authorized learners open the exact next lesson; (2) learners finishing the final lesson are not redirected wrongly; (3) unauthorized users are blocked, including direct links. These specify **business behavior**, while the shared DoD sets the **quality level** for all related Increments.

**Technical improvement:** run contract tests when Team Learning alters APIs and Team Experience updates consumers; run an end-to-end journey with authorization verification in CI. You do not have to automate every UI path, yet must protect high-risk journeys.

**Status reporting:** UI tasks may satisfy task criteria, yet the shared PBI/Increment is **not Done**. At Sprint Review, state findings and blockers honestly rather than presenting a mocked demo as a ready-to-use Increment. Undone PBIs go back to the Product Backlog; PO and Developers align on next steps.

**Measurement:** use **cross-team PBI cycle time** to watch integration wait drops; simultaneously measure **percentage of eligible learners opening the next lesson** while monitoring authorization/progress-loss bugs as guardrails. Shortening cycle time means nothing if quality or outcomes fall.

This solution is only a starting point. Real DoDs must be agreed upon by Scrum Teams and accountable owners based on organizational standards, product risks, and current verification capabilities.

## 16. Shared DoD Adoption Checklist

- [ ] Defined **one product's boundaries**, avoiding confusing them with repositories or departments?
- [ ] If multiple Scrum Teams share a product, do they share **one Product Goal, Product Backlog, and Product Owner** per Scrum?
- [ ] Have teams **mutually defined and complied with one Definition of Done**?
- [ ] Does the DoD honor **organizational standards as a minimum** where applicable?
- [ ] Are quality criteria written **verifiably**, with clear applicability rules?
- [ ] Separated **DoD, acceptance criteria, DoR, and release decisions**?
- [ ] Is work evaluated as **integrated, usable Increments**, not merely local tasks?
- [ ] Are API contracts, data changes, and versioning between teams verified properly?
- [ ] Are **authorization, data, performance, and operational** risks protected per product needs?
- [ ] Do teams integrate continuously and catch drift early instead of waiting until Sprint end?
- [ ] Are PBIs failing the DoD **transparently kept undone**, never stamped Done for prettier reports?
- [ ] Do Scrum Teams share quality accountability instead of pushing everything onto a late QA gate?
- [ ] Are DoD updates **coordinated and applied consistently** across teams?
- [ ] Are **WIP, cycle time, integration bugs, and outcomes** used to improve rather than rank staff?
- [ ] Can Increments meeting the DoD be evaluated for release appropriately without treating Review as a sign-off gate?

**Takeaway:** When multiple Scrum Teams develop one product, a **shared Definition of Done** guarantees everyone holds the same standard for Increment quality. Finishing UI, APIs, or databases separately is not enough; changes must **integrate, verify, and work together** at the product level. Upholding shared standards, aligning early, and improving workflow let Agile deliver incremental value with trustworthy feedback—instead of piling up "locally finished" pieces that never form a cohesive product.
