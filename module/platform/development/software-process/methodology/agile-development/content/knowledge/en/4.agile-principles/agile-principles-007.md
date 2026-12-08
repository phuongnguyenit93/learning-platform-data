# Using Working Software as the Primary Measure of Progress

A team can report "90% complete," hold many meetings, create hundreds of tickets, and write vast amounts of code. Yet if users still cannot complete a single end-to-end task with the product, the team has little reliable evidence that the product is genuinely moving toward its goal. That is why one of the 12 principles of the Agile Manifesto emphasizes:

> **Working software is the primary measure of progress.**

This principle does not dismiss the value of design, analysis, documentation, testing, planning, or coordination. It asks a sharper question than activity counts: **What can the software reliably do right now, and what does that allow us to validate?**

Within the **AGILE_DEVELOPMENT** module, this mindset connects with early feedback, incremental delivery, and continuous improvement. User stories articulate needs; the Product Backlog guides what comes next; Scrum creates a cadence for inspecting Increments; Kanban visualizes workflow; XP and engineering practices help produce usable, testable, safely changeable software. Every tool helps only insofar as it brings the team closer to software that **genuinely works** and creates learning opportunities.

## Learning Objectives

After this lesson, you can:

1. Explain why working software is the *primary* measure of progress, and why "primary" does not mean "only."
2. Distinguish busyness, task completion percentage, runnable software, releasability, and usage outcomes.
3. Identify criteria for an Increment to count as working, including behavior, integration, testing, quality, and verifiability.
4. Slice requirements into end-to-end functional slices using acceptance criteria and Definition of Done (DoD) to avoid illusory progress.
5. Combine working-software evidence with workflow metrics, quality signals, and user feedback to adjust priorities.
6. Recognize exceptions and special cases such as technical research, infrastructure changes, data migrations, or regulated systems.

## 1. What Is "Progress" in Software Development?

Progress is the extent to which a team has turned needs or assumptions into usable capability with sufficiently trustworthy evidence to decide the next step. In software work, different layers of information are easily conflated:

| Information Layer | Examples | What It Actually Proves | What It Does NOT Prove |
|---|---|---|---|
| **Activity** | Planning meetings, requirement analysis, coding, PR reviews | The team is doing work | That a feature is finished or users receive value |
| **Intermediate artifacts** | Architecture docs, Figma designs, prototypes, code on feature branches | Ideas, designs, or artifacts exist for discussion | That software integrates and runs under expected conditions |
| **Tasks marked done** | Tickets in Done column, 20 story points closed | Work met the team's tracking status criteria | Whether "done" guarantees usable capability |
| **Working software** | A user flow integrated, tested, meeting quality standards and verifiable | A specific capability genuinely exists in the product | That users will definitely love it or achieve business impact |
| **Usage outcomes** | Users complete tasks better, fewer errors, shorter task time | Signals that the product creates value in practice | Whether the change caused the effect if confounding factors aren't controlled |

These layers are not mutually exclusive. Good design enables clean implementation; right-sized docs support safe operations; flow metrics expose waiting. However, activities and intermediate artifacts are **indirect signals**. Working software proves that design choices and technical assumptions actually work together in a running system.

### 1.1. Why "Primary Measure," Not "Sole Measure"?

The word **primary** places working software first when assessing development progress. It does not demand discarding every other measure. A running feature that is insecure, unmaintainable, or solves no real need is not yet product success.

At least three questions must work together:

- **Capability built:** What can the software do now, under what conditions and quality standards?
- **Delivery and operational readiness:** How safely can that capability be integrated, released, supported, and changed?
- **Desired impact:** What concrete benefit do users or the organization gain; what must be validated next?

This principle highlights working-software evidence because it is harder to dress up than percent-complete reports. Even so, a good-looking demo must still be checked under representative conditions before drawing broad conclusions.

### 1.2. From "90% Complete" to "Which Part Is Usable?"

Suppose a password-reset feature reports: UI 100%, API 95%, email sender 80%, testing 20%, deployment config 0%. Averaging those percentages makes the project feel almost done, yet **no complete password-reset flow exists**. If components fail to integrate, pragmatic completion of the capability users need is still **unmet**.

Conversely, if the team delivers one small flow—request reset, receive valid link, change password, log in with new password, handle expired link, test critical risks—the team has a concrete capability to validate. It may be smaller than the long-term plan, yet provides far stronger evidence of progress.

Avoid turning that example into math like "one flow done = 20% value," because flows differ in size and risk. What matters is **which capabilities are genuinely finished**, rather than averaging component percentages.

## 2. What Counts as "Working" Software?

"Works on my machine" is a very weak bar. "Demoable" is also insufficient if the demo relies on fake data, skips testing, or hides critical manual steps. What counts as "working" must match product context and key risks.

Reliable working software typically exhibits these properties:

1. **Performs expected behavior accurately.** Key use cases and acceptance criteria are met; both happy paths and appropriate error cases are handled.
2. **Integrates with related systems.** UI, services, data, and dependencies interact along real paths, not only in isolation.
3. **Meets agreed quality standards.** Necessary testing is complete; relevant requirements for security, performance, accessibility, reliability, and observability are satisfied.
4. **Is independently verifiable.** Others can observe behavior, run tests, or use a deployed build in a suitable environment to confirm results.
5. **Hides no unfinished work.** Manual steps, temporary configs, unsupported cases, or significant technical debt are made explicit rather than calling everything Done.
6. **Has clear release readiness.** The team knows which environment it runs in, whether it is releasable, or what conditions remain.

Standards must be **proportionate to risk and purpose**, not identical bureaucracy for every tiny feature. An internal prototype testing a product hypothesis has different requirements from payment processing or sensitive data handling. Either way, never silently lower quality bars just to create the illusion of completion.

### 2.1. Distinguishing Four Easily Confused States

| State | Meaning | Should It Count as Finished Software Evidence? |
|---|---|---|
| **Prototype / proof of concept** | Demonstrates an idea or checks feasibility; may use fake data and partial integration | Valuable for learning, not automatically a finished product Increment |
| **Code written / merged** | Code has been created or merged into a branch | Not enough; must verify behavior, integration, and quality standards |
| **Increment meeting Definition of Done** | Product increment meeting shared quality bar, usable and inspectable | Strong evidence of development progress in Scrum |
| **Released to users** | Software made available within a specific usage scope | Enables gathering real feedback; still requires monitoring value and risk |

In Scrum, **an Increment must meet the Definition of Done to be considered part of the Increment**; an Increment may be made available to stakeholders before the Sprint ends. Sprint Review is an inspect-and-adapt event, **not a mandatory release approval gate**. "Releasable" and "released" are distinct states.

**Definition of Done (DoD)** is a formal description of the Increment's state when it meets quality measures required for the product. If an organization has a DoD standard, Scrum Teams follow it as a minimum; otherwise the Scrum Team defines one suited to the product. Never let individuals define Done purely for the convenience of their own task.

### 2.2. Testing Accompanies Working Behavior

To claim a flow works, teams need fitting evidence:

- **Unit tests:** local logic behaves as expected.
- **Integration tests:** components communicate properly when connected.
- **End-to-end behavioral tests:** critical user journeys run across real components.
- **Non-functional checks:** security, performance, accessibility, error handling, and observability proportionate to risk.
- **User or stakeholder checks:** is the feature understandable, usable, and solving the right scenario?

Not every case requires a huge automated UI test suite. Teams select a balanced, reliable, maintainable test strategy. **Test counts or code coverage percentages** are only supporting info; passing tests can still miss vital behaviors.

## 3. From User Story to a Verifiable Increment

A user story should not be a coding task disguised in an "As a..., I want..." template. It frames a need to spark conversation, clarify value, and define how to verify it.

Example:

> **As** a registered user, **I want** to reset my password when forgotten **so that** I can regain account access without contacting support.

From this story, the team clarifies boundaries: what the user receives, error paths, security rules, and what suffices for the first capability.

### 3.1. Slicing End-to-End Functional Behavior

A **vertical slice** is a small cut passing through all layers needed to produce usable behavior—UI, API, business logic, data, tests, and deployment. It is usually more effective than "horizontal slices" split solely by technical layer.

| Split Style | Example | Verifiability Once Complete |
|---|---|---|
| By technical layer | Week 1 all UI, Week 2 all APIs, Week 3 entire database | Individual parts finish while user flows still cannot run |
| By user behavior | First complete one secure password-reset flow; later improve notifications, supportability, and channels | Each slice delivers end-to-end verifiable behavior |

Not every requirement slices neatly with full immediate value. Teams must weigh dependencies, data, and architecture; sometimes foundational work comes first. The goal is not forcing every ticket into a visible UI feature, but **shortening the time to reliable working evidence**.

### 3.2. Writing Observable Acceptance Criteria

For password reset, acceptance criteria might include:

- User enters registered email and receives reset instructions without exposing account existence to unauthorized parties.
- Reset link expires after the configured window and cannot be reused after a successful reset.
- New password complies with current policy and is stored and handled securely.
- User can log in with the new password; error cases display appropriate messages.
- Activity is auditable and supportable per security policy.

Teams can express part of the behavior using Given–When–Then syntax:

~~~gherkin
Feature: Password reset

  Scenario: Reset password with a valid link
    Given the user requested a password reset
    And the reset link is still valid
    When the user submits a valid new password
    Then the system confirms the change succeeded
    And the user can log in with the new password
    And the old link can no longer be used

  Scenario: Expired reset link
    Given the password reset link has expired
    When the user attempts to set a new password
    Then the system rejects the request
    And guides the user to request a new link
~~~

The example above is a **behavioral specification**, not proof the feature already runs. The team still must implement, test, and check relevant security constraints. Acceptance criteria say *what this story must do*; Definition of Done says *what shared quality bar every Increment must meet*.

### 3.3. Defining DoD Before Calling Work Done

Sample DoD for a web product team (adapt to your system):

| Criteria Group | Verification Questions |
|---|---|
| Code and integration | Code reviewed appropriately, integrated into main branch, and built cleanly? |
| Behavior | Key acceptance criteria verified appropriately? |
| Testing | Necessary tests passing; no unresolved severe defects violating quality standards? |
| Operations | Config, data, logging/monitoring, deployment or rollback plan ready as needed? |
| Security and quality | Relevant security, privacy, accessibility, and performance needs checked? |
| Verifiability | Is there a build or environment where stakeholders can reliably inspect the Increment? |

When DoD is not met, work does not count as a finished Increment regardless of how much code was written. Teams should make gaps transparent, finish missing items, and learn from causes of delay rather than relabeling status to hit targets.

## 4. Measuring Progress With Evidence From Working Software

The principle offers no single progress formula. Products combine varied features, risks, and value; thus screen counts or closed story points poorly represent true progress. Present **capabilities meeting standards** directly, paired with supporting context signals.

### 4.1. Tracking Verified Capabilities

Suppose a team builds an e-learning service targeting "learners purchase and start a course themselves." Instead of reporting "roughly 75% backend done," the team can show:

| User Capability | Current Evidence | Reliable Status | Next Question |
|---|---|---|---|
| View course details | Live page running on real course data with passing tests | Meets DoD | Do users understand enough info to pick a course? |
| Create enrollment order | UI-to-order persistence flow integrated with key error handling | Meets DoD | Are cancellation and duplicate-order cases checked? |
| Payment | UI and standalone API work; partner integration unfinished | **Not yet DoD** | Which dependency must be unblocked to finish safely? |
| Access purchased content | Permissions designed; end-to-end flow untested | **Not yet DoD** | Which slice finishes verifying access control? |

The first two capabilities are inspectable evidence. The last two remain in progress even if subtasks finished. The table avoids forcing two-of-four into **50% total value**, since capabilities differ in size, importance, and risk.

### 4.2. Supporting Metrics—Never Substitutes

| Signal Type | Metric Examples | Appropriate Use | Risk of Misuse |
|---|---|---|---|
| **Completed software capabilities** | Business flows / acceptance criteria meeting DoD and demonstrable | Pinpoints exactly what users can perform | Counting features as if all hold equal value |
| **Goal progress** | How finished capabilities serve Product Goal or Sprint Goal | Keeps focus on outcomes over task lists | Labeling items "done" below quality bar |
| **Workflow** | Work in progress, work item age, cycle time, throughput | Surfaces waits, bottlenecks, and predictability | Using throughput to compare individuals or mismatched teams |
| **Quality & operability** | Production defects, regressions, deploy incidents, recovery time | Ensures progress isn't "bought" via risk or quality debt | Checking test pass counts while ignoring test usefulness |
| **Release & feedback** | Time from completion to feedback; user comments | Checks whether team learns early and adapts | Treating frequent deploys as automatically equal to high value |
| **Usage outcomes** | Task completion rate, interaction steps, user errors, need satisfaction | Checks whether software creates intended value | Claiming causation without adequate data, sample, or context |

For example, steady throughput alongside rising cycle time may signal accumulating complex work, test queues, or dependencies. Use data to tune workflow rather than blaming someone for "working slow." In Scrum, **velocity/story points (if used)** aid forecasting within one team's estimation conventions—not as absolute software-value metrics or team rankings.

### 4.3. Reporting Progress With Evidence Over Gut Percentages

A concise, helpful update:

> **Phase goal:** Learners purchase and access a course.
>
> **Working now:** Course browsing and order creation meet DoD and can be verified in the integrated environment.
>
> **Unfinished:** Payment and access provisioning; awaiting payment-method integration.
>
> **Risks:** Partner dependency may affect forecast; payment failure paths need testing.
>
> **Next choice:** Prioritize payment integration and finish the buy-to-access slice before starting course recommendations.

This states clearly what is proven and where decisions lie. Demos should also use representative configs, data, and behaviors. If mocks, feature flags, or manual steps are used, state limitations upfront: **demoing one scripted scenario** differs from **software working fully under target conditions**.

## 5. How Scrum, Kanban, and XP Support This Principle

Frameworks and practices do not replace the primary measure, yet help teams build and inspect working software more frequently.

### 5.1. Scrum: Inspecting Increments and Goals, Not Just Ticket Counts

Scrum uses the Increment to ground progress in the product. Each Increment must be **usable** and meet the Definition of Done; new Increments build cumulatively on prior ones, thoroughly verified so everything works together as a whole.

- **Product Backlog:** Ordered to serve the Product Goal and current learning. Items should be clear enough to yield verifiable value.
- **Sprint Planning:** The Scrum Team establishes *why* the Sprint is valuable and Developers select and plan feasible work. The Sprint Goal provides an anchor for adaptation.
- **Daily Scrum:** Developers inspect progress toward the Sprint Goal and adapt plans. The key question is "what is needed to produce a Done Increment?" rather than reporting hours worked.
- **Sprint Review:** Scrum Team and stakeholders inspect Sprint outcomes, changing usage context, and future options; the Product Backlog adapts to what is learned.
- **Sprint Retrospective:** The team seeks ways to raise quality and effectiveness for better Increments in upcoming Sprints.

**Scenario:** Two days remain in the Sprint; the new feature UI is done and API nearly complete, yet integration tests fail. The team must not claim "90% Done" or lower DoD to report success. Clarify Sprint Goal impact, debug together, renegotiate scope with the Product Owner if needed, and keep true status transparent. A Sprint can miss its initial forecast; hiding reality weakens learning and forecasting even more.

### 5.2. Kanban: Moving Work From "In Progress" to "Done"

A Kanban board full of colorful cards does not ensure running software. Workflow management creates value by showing **true status**, capping work in progress (WIP), managing flow, and improving policies.

Sample states:

~~~text
Ready -> In Development -> Integration / Testing -> Meets DoD
                |                    |
                +----- Blocked ------+
~~~

Teams should agree on column policies:

1. "In Development" has an appropriate WIP limit; stop pulling new work when open items need help finishing.
2. "Integration / Testing" exposes remaining steps—never call work Done merely because code merged.
3. Blocked items record reason and urgency; teammates actively swarm rather than abandoning them.
4. Move to "Meets DoD" only with evidence matching agreed quality policy.
5. Metrics like work item age and cycle time locate bottlenecks—never reward or punish ticket counts.

Thus workflow management supports steady completion. Cards reaching "Done" are trustworthy only when **"Done" truly means working capability**.

### 5.3. XP: Engineering Practices That Make Software Work Early and Often

In Extreme Programming (XP), practices such as frequent testing, Test-Driven Development (TDD) where suitable, continuous integration, refactoring, pairing, and small releases curb the "works only on my machine" syndrome.

For example:

- Frequent integration exposes component conflicts early.
- Regression suites let teams modify code without breaking working features.
- Refactoring keeps structure changeable as requirements clarify.
- Small vertical slices shrink unverified inventory.
- Safe deployment, observability, and rollback enable feedback with controlled risk.

TDD or automated tests alone do not ensure product-market fit. Teams must still talk to users, verify acceptance criteria, and evaluate results in real contexts. **Engineering creates adaptability; value decisions show which direction to adapt.**

## 6. Running Scenario: Building a Course Enrollment Flow

> **Timelines and numbers below are hypothetical scenarios for analytical practice, not survey benchmarks or universal team standards.**

A team has six weeks to improve course enrollment on an e-learning platform. Initial requests include browsing courses, creating accounts, selecting courses, paying, and entering lessons. Two execution approaches are proposed.

### Option A: Optimize Progress per Layer

The team splits work by layer: frontend, backend, database, testing, and deployment. By week three, status reports:

- Frontend: 100% screens.
- Backend: 80% endpoints.
- Database: 100% tables.
- Integration testing: 10%.
- Test-environment deployment: pending.

These percentages track task progress, yet fail to answer "Can learners enroll in a course yet?" Averaging them further masks cross-layer dependencies. At week three's end, no end-to-end user flow exists, leaving product-progress evidence weak.

### Option B: Deliver Software in Working Slices

The team sequences development by observable capabilities:

| Illustrative Phase | Completed Slice | Progress Evidence | What Can Be Learned |
|---|---|---|---|
| Weeks 1–2 | Browse course list and details in integrated environment, meeting DoD | Course browsing runs stably on realistic data | Do learners understand course info and prerequisites? |
| Weeks 3–4 | Select course and create enrollment order with key error paths, meeting DoD | Flow runs from course page to full enrollment order | Where do learners get confused or drop off? |
| Weeks 5–6 | Payment within supported scope and access to purchased content, meeting DoD and risk controls | End-to-end buy-to-learn flow operates | Do feedback, error rates, and completion rates meet goals? |

Actual sequencing can vary: for example, validating payment or permission risks earlier before polishing screens. The lesson is **slicing to cut risk and gain verifiable capability early**, not forcing every system into a rigid order.

By week four's end, Option B does not have the entire product. Yet the team knows exactly which capabilities meet DoD and are verifiable. When they discover learners misunderstand course pricing, the Product Owner can reorder the Product Backlog before building secondary features.

### 6.1. Why Option B Offers Stronger Progress Evidence

1. Components meet in an integrated environment, surfacing interface bugs early.
2. Part of the experience can be tested by real people instead of reviewing static designs.
3. The team sees clearly which capabilities are finished and which dependencies remain open.
4. Feedback can shift priorities while the cost of change is still low.
5. Quality checks run continuously, avoiding testing pileups at project end.

This **does not prove Option B automatically increases revenue or sign-ups**. To claim impact, observe reliable usage outcomes, compare context, and check constraints. Working software is the primary measure of development progress; **delivered value still needs validation**.

## 7. Using Working Software to Drive Decisions

Having a running Increment is not just for reporting. It must help the team **test reality and decide the next move**.

~~~mermaid
flowchart LR
    A["Goal and hypothesis"] --> B["Select a small slice"]
    B --> C["Develop, integrate, and test"]
    C --> D{"Meets Definition of Done?"}
    D -->|No| E["Clarify gaps and finish"]
    E --> C
    D -->|Yes| F["Inspect running Increment"]
    F --> G["Gather feedback and observe quality"]
    G --> H{"Choose next step"}
    H --> I["Continue / reprioritize / try another option"]
    I --> A
~~~

Each cycle, ask:

- **What actually works right now?** What is the evidence and who verified it?
- **Why do we trust this is usable capability?** Are mocks or unhandled error paths still lurking?
- **What is our biggest uncertainty?** User need, integration, performance, security, or operability?
- **Which risk should the next slice reduce?** New feature, fixing current capability, or clearing a quality bottleneck?
- **When can we get the next feedback?** Release, internal trial, or live user observation?

### 7.1. Do Not Turn "Done" Into a Ticket-Counting Game

When success is judged by closed ticket counts, teams split work into dozens of tiny tasks, skip integration, or relax standards for prettier numbers. Tie completion to a trustworthy DoD and interpret **what finished capabilities mean for the goal**.

One team might complete three small user stories that verify an entire vital workflow. Another might close ten configuration tickets without creating any new usable capability. You cannot rank teams by ticket count or story points.

### 7.2. Evidence Before Judgment

If users report search returns irrelevant results, fast UI loading does not prove successful progress. Reproduce the behavior, inspect result quality, clarify the search tasks users actually need, and decide whether fixing ranking outweighs building new features.

If an Increment works strictly per spec yet misses user-experience goals, that result is still highly valuable: the team now has evidence to revisit its **product hypothesis**. Agile does not require every Increment to prove initial guesses right; it requires learning from inspectable software.

## 8. Common Misconceptions

### Misconception 1: "More lines of code means more progress"

Line count does not measure usability. A small fix removing a critical defect can deliver far more value than a thousand-line feature. Excess code also raises maintenance cost.

**Instead:** state which behavior works, which quality criteria are met, and what users can now do.

### Misconception 2: "Merged to main means Done"

Merging is only one technical step. If end-to-end flows fail, data migrations are unfinished, or crucial security checks are missing, the capability does not yet meet DoD.

**Instead:** apply a shared DoD, integrate and test proportionally to risk, and expose remaining gaps transparently.

### Misconception 3: "One passing demo means working software"

Demos can rely on pre-seeded data, skip integrations, or take manual shortcuts. That proves one scenario under controlled conditions, not operational readiness.

**Instead:** disclose demo conditions, run proper tests, use representative environments, and check key error scenarios.

### Misconception 4: "Released automatically means valuable"

A smoothly running feature might solve the wrong problem or go unused. Working software measures development progress; real feedback and outcomes determine value.

**Instead:** link delivered capabilities to goals, inspect usage metrics, and gather qualitative feedback.

### Misconception 5: "To go fast, cut testing"

Skipping tests can polish short-term reports while raising defect rates, rework, and fear of change. Fragile software cannot sustain steady growth.

**Instead:** choose risk-based tests, automate where worthwhile, and protect quality inside DoD.

### Misconception 6: "Every task must immediately yield a visible UI feature"

Feasibility spikes, infrastructure, security hardening, tech debt reduction, and data migration can be essential for safe operation. Forcing everything into new screens ignores real risks.

**Instead:** tie enabling work to specific capabilities or risks with verifiable completion criteria, returning to usable Increments as soon as reasonable.

### Misconception 7: "More releases always mean more Agile"

Frequent deployment is a useful capability, yet deployments add no value if they fail to improve capability, quality, or learning. Uncontrolled changes can raise incident rates.

**Instead:** monitor delivery cadence alongside change quality and feedback outcomes.

### Misconception 8: "Having a DoD removes the need to talk to users"

DoD mainly checks quality and completion of an Increment; it does not prove all product assumptions hold. Teams must still validate usefulness, usability, and real needs.

**Instead:** combine DoD with product goals, acceptance criteria, and user/stakeholder feedback.

## 9. Special Cases and Limits of Application

Principles require judgment. Some work creates no immediate user-facing feature yet still advances progress. What matters is preventing it from turning into prolonged activity without verifiable evidence.

### 9.1. Research or Uncertain Architecture

A team is unsure whether a new search technology can handle load requirements. They can run a timeboxed **spike**, build a prototype measuring latency on representative data, and document options and remaining risks. A spike provides learning evidence and lowers uncertainty; it **is not automatically a product Increment meeting DoD**. After deciding technically, the team moves toward a running integrated slice.

### 9.2. Infrastructure, Security, Refactoring, and Data Migration

An infrastructure improvement may show nothing on the UI yet make software more reliable. For instance, finishing backup-restore automation and completing a verified restore drill in a suitable environment is far stronger progress evidence than "updated backup docs."

For data migrations, progress criteria might include an accurately transformed sample dataset, integrity verification, normal application read/write checks, a tested rollback plan, and preserved access controls. Never infer from copied row counts alone that the system works post-migration.

### 9.3. Highly Regulated Systems

In finance, healthcare, critical infrastructure, or sensitive-data domains, "working" evidence includes safety, security, auditability, and regulatory approvals. Small public releases may pass through strict gates. Agile still works by integrating, testing, and verifying incrementally in suitable environments while honoring legal and risk boundaries.

### 9.4. When End-User Release Is Not Yet Permitted

Contracts or dependencies may temporarily prevent public release. Teams should still produce usable Increments in appropriate environments, run honest demos, test end-to-end, and gather feedback from representative users where possible. Clearly distinguish **releasable** from **released**, and disclose openly what remains unverified under production conditions.

### 9.5. Not Everything Is Measured Solely by Running Software

For discovery research, organizational design, or purely operational work that produces no software artifact, choose measures suited to actual goals. This principle was stated for **software development**; never force a running-software criterion mechanically onto unrelated work.

## 10. Transitioning a Team Out of "Illusory Progress"

A small four-week improvement plan can help a team shift from reporting activities to verifying software:

| Phase | Actions | Expected Outcome |
|---|---|---|
| **Week 1 — Assess current state** | Pick one critical user flow; test it end-to-end on the current build; inspect how the team defines Done | Clear picture of what truly runs and the gap between ticket status and product state |
| **Week 2 — Clarify completion standards** | Agree on acceptance criteria and fitting DoD; split one backlog item into a testable slice | Small goal, clear boundaries, transparent quality bar |
| **Week 3 — Finish the slice** | Prioritize integration, testing, and dependencies; use Kanban or Sprint Backlog to curb opening new work | One capability reaching DoD, or transparent reasons why not |
| **Week 4 — Inspect and improve** | Have stakeholders inspect real capability; watch feedback; review delays and defects; adjust backlog or workflow | Evidence-based next decisions instead of percent-complete reports |

Prioritize a scope small enough to validate. When a team first adopts a strict DoD, planned throughput may dip temporarily to achieve reliable quality. That exposes real progress rather than giving an excuse to lower standards.

### 10.1. Pragmatic Progress Report Template

~~~text
GOAL: [What task must users complete?]
WORKING CAPABILITY: [Specific flow or behavior]
ENVIRONMENT / EVIDENCE: [Where verified, test results]
STANDARD: [Meets DoD? Which key conditions verified?]
UNFINISHED: [Which capabilities or checks remain missing?]
RISKS / DEPENDENCIES: [Blockers and impact]
FEEDBACK: [Users, stakeholders, quality]
NEXT DECISION: [Continue / reprioritize / pivot]
NEXT VERIFICATION POINT: [Milestone or condition]
~~~

Teams can trim this template for daily updates; it is not a mandatory Agile form. Its purpose is helping readers quickly see **which part of the product works, what evidence proves it, and what decisions remain**.

## 11. Practice Exercises

### Exercise 1 — Which Is Stronger Progress Evidence?

A team reports four events:

1. Held 12 meetings this Sprint.
2. Completed 40 planned story points.
3. Users can register accounts and verify email successfully in the integrated environment with quality criteria met.
4. After trial use, the team spotted frequent drop-off at confirmation and decided to simplify instructions.

**Task:** Identify which statement gives the most direct evidence of working software. Which shows the team used that software to learn and adapt? Why can story points alone not prove success?

<details>
<summary>Suggested Answer</summary>

Statement 3 provides the most direct evidence of working software under stated conditions. Statement 4 shows the team observed feedback and adapted decisions. Statement 1 describes activity, and Statement 2 describes how the team logs task volume; neither guarantees the Increment met DoD or created value. Quality checks and environment realism must still be verified before generalizing.

</details>

### Exercise 2 — Design a Vertical Slice

The backlog currently holds three tickets: "Build entire checkout frontend," "Build entire checkout backend," "Design transaction database." The team plans to execute sequentially over three Sprints.

**Task:** Propose a first end-to-end verifiable slice and at least three acceptance criteria. Specify security or correctness rules to preserve.

<details>
<summary>Suggested Answer</summary>

A viable slice is "user completes one test transaction in the integrated environment, system persists outcome accurately, and displays clear status." Criteria could cover: (1) request reaches test payment gateway; (2) success/failure outcomes are handled and stored consistently; (3) user receives accurate status message; (4) no prohibited sensitive data stored, plus duplicate-transaction protection (idempotency); (5) key error paths tested with appropriate reconciliation. Note scope boundary: succeeding in a sandbox environment does not yet prove live production payment readiness.

</details>

### Exercise 3 — Reviewing a "100% Complete" Sprint

A team closes every ticket in the Sprint, yet password reset only runs with a hardcoded email; users receive no real emails and link-expiration tests are missing. The report says "Sprint 100% achieved."

**Task:** Explain which part of the report might be accurate, which part misleads, and how the team should report instead.

<details>
<summary>Suggested Answer</summary>

It may be true the team closed all tasks as tickets were currently sliced. Yet if real email delivery and expiration fall under DoD and acceptance criteria, the feature is not a complete Increment. The team should explicitly state what works, what is mocked, unmet criteria, risks, and integration/test plan. If ticket splitting causes misleading Done states, fix slicing and status policies rather than presenting 100% as finished product proof.

</details>

### Exercise 4 — Handling Foundational Work

A team spends two weeks refactoring the authorization system without adding new screens. A manager claims zero progress because "no features shipped."

**Task:** Propose how to demonstrate this work's value without equating refactoring with new user features.

<details>
<summary>Suggested Answer</summary>

State the concrete risk or capability enabled by refactoring—for example, eliminating unauthorized-access bugs, removing duplicated permission rules, or enabling safe role expansion. Provide evidence such as permission test suites, regression passes, intact existing flows, verified defect fixes, and an integrated slice leveraging the cleaner structure. This represents essential technical progress, even though distinct from a new user feature.

</details>

## 12. Self-Check on How Your Team Measures Progress

Discuss these questions in planning, review, or retrospective as appropriate:

1. Can we **open the product and demonstrate a real user flow** working right now?
2. What evidence—beyond tickets marked Done—shows capabilities meet acceptance criteria and DoD?
3. Are unintegrated, untested, or mocked parts clearly disclosed?
4. Do we regularly combine small pieces into usable Increments, or integrate and test only near release day?
5. Do we assess progress against Product Goals or Sprint Goals rather than individual task counts?
6. Do WIP, cycle time, defect, and feedback data actually shift priorities or remove bottlenecks?
7. When users show a feature does not solve their problem, do we revise hypotheses or the backlog?
8. Does foundational work have verifiable criteria clearly linked to product risk or capability?
9. Can a leader or stakeholder tell "code written," "meets DoD," "releasable," and "released" apart from our reports?
10. If progress goes unverified for long stretches, what blocks us: slicing, architecture, testing, dependencies, or decision-making?

When answering, cite real product examples and name the next action. These questions build real observability, not individual grading or cross-team comparisons across different contexts.

## 13. Key Takeaways

- **Working software is the primary measure of development progress** because it directly tests whether a capability exists, integrates, and meets quality standards.
- **Activities, documentation, story points, and ticket counts cannot replace running-software evidence.** They help manage work when interpreted within their limits.
- **"Working" requires concrete meaning.** Use acceptance criteria, Definition of Done, testing, and representative environments; openly state whatever remains simulated.
- **Incremental delivery via verifiable slices** lowers integration risk, surfaces early feedback, and preserves room to pivot when reality differs from plans.
- **Running software does not automatically equal valuable product.** Keep observing users, quality, and outcomes to guide next choices.
- **Scrum, Kanban, and XP support the same purpose via distinct mechanisms:** inspecting Increments, managing workflow, and sustaining engineering capability for reliable software.

When receiving any progress report, ask: **"What can the software do right now that it could not do before, how did we verify it, and what next decision does that evidence drive?"** Concrete, verifiable answers reveal true progress better than any "90% complete" number.

## References

- [Manifesto for Agile Software Development — Principles](https://agilemanifesto.org/principles.html): the principle "Working software is the primary measure of progress."
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html): Increment, Definition of Done, Sprint Goal, Sprint Review, and Scrum accountabilities.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/): workflow, WIP limits, and flow metrics.
- [Extreme Programming — Agile Alliance](https://agilealliance.org/glossary/xp/): engineering practices supporting quality software and fast feedback.
