# Delivering Working Software Frequently With an Appropriate Cadence

A development team can spend months writing documentation, designing screens, building APIs, and testing individual components yet still not know whether **users can complete their jobs using the product**. When software is only shown to users at the end of a project, wrong assumptions about needs, workflows, or engineering are often discovered very late.

A foundational **Agile** principle is **delivering working software frequently**, preferring shorter timescales suited to the context. This principle establishes a rhythm of learning through real software: the team deploys a useful piece, observes results, gathers feedback, and adjusts subsequent parts.

In the **AGILE_DEVELOPMENT** module, this bridges Agile values with concrete practices such as user stories, Product Backlogs, Scrum, Kanban, XP, flow metrics, and continuous improvement. Understanding the principle properly helps teams choose **collaboration methods and delivery cadences** based on value, risk, and responsiveness, rather than merely following a fixed meeting calendar.

## 1. What Does This Principle Say?

Among the 12 principles behind the [Agile Manifesto](https://agilemanifesto.org/principles.html), the principle on frequent delivery cites a timescale of **from a couple of weeks to a couple of months**, with a **preference to the shorter timescale**. That phrasing reflects the era in which Agile emerged; with today's tooling and infrastructure, a team can produce Increments or deploy software multiple times a day when doing so is genuinely useful and safe.

There are four key ideas:

1. **Delivery:** Putting a concrete result into the hands of relevant people to use, test, or evaluate; having evidence of what the software can actually do.
2. **Working software:** Functionality complete enough and integrated to execute a meaningful usage flow, meeting agreed quality standards.
3. **Frequently:** Creating multiple opportunities to receive information and adapt throughout development, rather than deferring all validation to the end.
4. **Appropriate cadence:** Choosing a delivery rhythm short enough to reduce late-feedback risk yet feasible given quality, deployment, user, and real-world constraints.

Therefore, **delivering frequently does not mean shipping lots of screens, nor pushing arbitrary code to production as many times as possible**. Each delivery should help the team answer more clearly: *What value does the product currently create, what is still wrong, and what should we do next?*

### Key Terms to Distinguish

| Concept | Meaning | Workshop Registration Example |
| --- | --- | --- |
| **Commit / code merge** | Putting changes into the repository; may not yet create usable behavior | Adding a function to check remaining seats |
| **Successful build / test** | Code packaged or passing technical checks | Pipeline builds artifacts and runs automated tests |
| **Complete Increment** | Product addition integrated with current state, meeting completion standards and usable | Learner views a workshop, registers for a valid seat, and gets confirmation |
| **Delivery** | Putting an Increment into an environment or hands of people who can evaluate or use it | Letting business staff and a learner cohort try the new version |
| **Deployment** | Installing a software version into an operational environment, possibly not yet exposed to users | Pushing a version with the new feature to production behind a feature flag |
| **Release** | Giving a user group access to new behavior or capability | Opening registration to all eligible learners |

These events **can happen at the same time**, but they are not the same thing. A team can deploy many times before releasing a new feature; it can also let users trial an Increment in a restricted environment before wide release. Conversely, slide decks or unintegrated mockups can help explore requirements, yet **do not replace evidence from working software**.

## 2. What Counts as "Working Software"?

The word *working* must be judged by **user behavior and required quality levels**, not merely whether code runs on a developer's machine.

Consider a learning platform building a workshop registration feature:

- A polished workshop listing page where the **Register** button does not save data yet is incomplete UI.
- A finished registration API not yet wired to screens, database, and error handling does not form a complete user flow.
- A feature allowing registration that can overbook seats, lose data, or leak personal information is **not safe enough to release**, even if it appears to work in a demo.
- A small flow allowing a learner to view a workshop, claim one valid seat, and see clear confirmation status—having passed necessary tests—is a good candidate for a complete Increment.

Not every Increment must include the full ultimate product vision. An Increment can be small in **feature scope** while still being right in **behavior, data, and quality** within that scope.

A **Definition of Done (DoD)** agreement might cover:

| Quality Dimension | Verification Examples |
| --- | --- |
| Function and business rules | Accurate seat count; consistent confirmation state; handling full workshops |
| Integration | UI, API, database, and related services run together |
| Testing | Automated tests and required manual checks for identified risks |
| Security and privacy | Access control; no sensitive data leakage; input validation |
| Usability and accessibility | Clear error messages; primary flow usable on target devices |
| Operations | Error observability and rollback mechanism if release hits issues |
| Necessary documentation | Operational runbooks, changelogs, or API contracts updated appropriately |

The exact DoD depends on the product and organization. You do not need an arbitrary test count for every feature, but you cannot omit conditions needed to call an Increment complete.

## 3. Why Does a Frequent Delivery Cadence Make a Difference?

### 3.1. Receiving Feedback While the Cost of Change Is Still Low

Suppose a team believes learners want to pick workshops from a monthly calendar. By letting learners try a basic registration flow after a short cycle, the team may quickly discover they only want to see workshops with open seats and start times. That insight prevents over-investing in UI that adds no value.

When months pass before first use, the same discovery can require changing UI, APIs, guides, and test plans. **Early delivery shortens the lifespan of unvalidated assumptions.**

### 3.2. Shortening the Distance From Idea to Observed Result

A need written in a backlog is still a hypothesis. Only when learners actually register can the team observe whether they find the right workshop, which step causes confusion, how many requests fail, and why.

A steady delivery cadence turns user conversations into a **series of evidence-based decisions**, rather than mere idea-approval meetings.

### 3.3. Reducing Batch Size and Integration Difficulty

Small changes integrated and tested continuously usually make defect sources easier to isolate than large changes bundled into one delivery. The team also uncovers real-environment issues sooner: configuration, permissions, data, performance, compatibility, or service dependencies.

High frequency **does not automatically** make a system stable. Benefits appear only when the team maintains proper testing, limits work in progress, controls changes, and has observability and incident-response capability.

### 3.4. Enabling Reprioritization While Retaining Usable Value

If budget or goals shift in week three, a team with three usable Increments typically has more options than a team that only finished three disconnected technical layers. Completed capabilities can continue being used, evaluated, or extended in the new direction.

### 3.5. Making Progress Transparent Through Real Results

Working software is concrete evidence of value-creation capability. Closed tasks, written specs, or percent-complete figures can aid coordination, yet cannot substitute for seeing a business flow operate under appropriate conditions.

## 4. Running Example: Building a Workshop Registration Feature

A team is developing a training platform. The business goal is: **learners find and register for suitable workshops themselves, clearly know whether they have a seat, and organizers do not have to manually resolve double-bookings**.

Initially, stakeholders request a full bundle: monthly calendar, topic filters, registration page, waitlist, emails, cancellations, promo codes, and an admin dashboard. The team could build UI, API, and data layers sequentially and deliver everything after many weeks. Until then, users cannot test the core flow.

### Slicing Into Deliverable Increments

The illustrative example below assumes the team can integrate, test, and involve reviewers. Each cycle in the table lasts **one week to illustrate slicing**, not as a universal standard for every team.

| Illustrative Cycle | Deliverable Slice | Feedback or Risk to Validate |
| --- | --- | --- |
| **1** | Learner views a workshop, registers within remaining seat limits, and receives clear success or failure status | Is the basic flow easy to understand? Do overbooking checks work properly? |
| **2** | Learner views their registrations and cancels per policy; seat counts stay consistent | Does self-cancellation reduce manual support? Are there data inconsistency cases? |
| **3** | Add confirmation and reminder notifications, with handling for delivery failures | Do fewer learners miss workshops? Are notices sent to the right people at the right time? |
| **4** | Expand workshop search/filtering and admin capabilities based on observed needs | Which filters actually help learners pick a workshop? |

In Cycle 1, never skip access checks or concurrent last-seat handling just to "ship fast." The team can limit the number of workshops or pilot users to **narrow release scope**, while preserving correctness for the exposed flow.

After Cycle 2, if cancellations are low yet learners complain they do not know whether they are confirmed, the team can prioritize status clarity and notifications before adding an admin dashboard. That is the value of **frequent delivery paired with feedback**: plans update as you learn.

### Delivery-to-Learning Loop Diagram

~~~mermaid
flowchart LR
    A["Define desired outcome"] --> B["Select small value slice"]
    B --> C["Build, integrate, test"]
    C --> D["Deliver working Increment"]
    D --> E["Observe usage and gather feedback"]
    E --> F["Evaluate outcomes and adjust backlog"]
    F --> B
~~~

If the **observe and adjust backlog** step is skipped, the team is merely repeating feature production without capturing Agile's learning purpose.

## 5. Slice by Usable Value, Not by Technical Layer

A common mistake is calling each finished technical layer an "Increment":

| Layer-Based Split (*horizontal slicing*) | Limitation |
| --- | --- |
| Week 1: design all registration UI screens | Users see screens but cannot actually register |
| Week 2: write all APIs | APIs may not yet integrate with UI and data |
| Week 3: finish database schema | No complete business behavior to evaluate |
| Week 4: integrate and fix bugs | Only now are mismatched assumptions across layers uncovered |

A **vertical slice** prioritizes one small flow passing through all needed layers:

~~~mermaid
flowchart TD
    A["Learner selects workshop"] --> B["UI submits request"]
    B --> C["API validates and checks business rules"]
    C --> D["Persist registration consistently"]
    D --> E["Return confirmation status"]
    E --> F["Learner knows the outcome"]
~~~

The first slice might support only **one** workshop, **one** registration method, and **one** confirmation flow, if that suffices for a user group to complete the task. Additional options are added by priority.

### Pragmatic Slicing Techniques

- **By scenario:** Start with the common case, then add rare or complex cases; never defer error handling that could lose data or violate constraints.
- **By user group or usage scope:** Release to one learner cohort or workshop type first, then expand once evidence is gathered.
- **By rule complexity:** Support free registration first; payments and refunds are built as complete separate flows when needed.
- **By decision to learn:** If unsure whether learners prefer a list or monthly calendar, validate with a prototype before heavy investment; then choose the software slice to build.
- **End-to-end journey:** A user story must have acceptance criteria specifying user behavior, data, and key exception cases.

An illustrative user story:

> **As** a learner wanting to attend a workshop, **I want** to register for an open seat and receive confirmation status, **so that** I know for sure I can attend.

Acceptance criteria could be:

~~~gherkin
Feature: Workshop registration
  Scenario: Successful registration when seats are available
    Given workshop A has seats available and the learner is eligible
    When the learner submits a valid registration request
    Then the system saves the registration and displays confirmed status

  Scenario: Two requests compete for the last seat
    Given workshop A has only one seat left
    When two different learners request registration nearly simultaneously
    Then the system does not confirm more than the allowed capacity
    And the unsuccessful request receives a clear message
~~~

This is a behavioral description for discussion and testing, not a prescription for a specific implementation. In a real system, hold policies, attendance limits, idempotency, cancellation rights, and concurrency cases must be defined explicitly.

## 6. How to Choose an Appropriate Delivery Cadence

There is no single optimal cycle length for every team. **A good length is one that generates useful feedback at acceptable cost and risk.** Shorter cycles bring more validation chances, but if so short that teams repeatedly cut quality, lack evaluation time, or disrupt users, the approach backfires.

### Six Factors to Consider

| Factor | Guiding Question | Implication for Cadence |
| --- | --- | --- |
| **Requirement uncertainty** | Which assumptions need early testing to avoid building the wrong thing? | Rapidly changing needs generally favor shorter feedback loops |
| **Time to build a value slice** | How small can we slice while keeping complete behavior? | Large slices signal a need to revisit work breakdown or dependencies |
| **Integration and test capability** | Can we build, test, deploy, and roll back reliably? | If releasing is hard or risky, invest in engineering capability |
| **Feedback availability** | Who evaluates? How soon does meaningful usage data appear? | Release cadence and evaluation cadence may differ |
| **Cost and user impact** | Do changes disrupt users, require training, or migrate data? | Changes can be batched into appropriate release windows |
| **External constraints** | Are there sign-offs, safety checks, or cross-system coordination? | Keep required controls; shorten wait times and build internal verifiable Increments |

### Common Cadences

| Illustrative Cadence | When It May Make Sense | How to Mitigate Risk |
| --- | --- | --- |
| Multiple times daily or on demand | Digital services with strong testing, automation, and deploy/rollback capability | Operational monitoring, gradual rollouts, feature flags, and change controls |
| Weekly or every 1–2 weeks | Product teams able to build small value flows and get fairly quick feedback | Dedicate time to inspect Increments and usage outcomes |
| Every few weeks per release batch | Products tied to customer schedules, approvals, or multiple systems | Still integrate and test frequently inside the cycle; avoid piling work until release day |
| Longer cycles due to special constraints | Hardware, regulatory workflows, migration windows, or restricted maintenance | Keep runnable builds, trials, intermediate evaluations; proactively reduce dependencies where possible |

These are **example options**, not a rule that "Agile = 2 weeks." Teams should start with a sustainable cadence, measure real consequences, and adjust.

### Three Questions to Check Cycle Length

1. **If a critical assumption is wrong, how long until we find out?** Excessively long cycles keep hidden risk alive longer.
2. **Can we finish at least one small slice inside the cycle without lowering quality standards?** If not, slice smaller or resolve bottlenecks.
3. **Does post-delivery feedback arrive in time to influence the next decision?** If feedback arrives after the entire backlog is built, short cadence loses much of its benefit.

## 7. Coordinating Two Rhythms: Building Increments and Learning From Use

Not every change needs immediate public release. Think in terms of two rhythms:

- **Technical cadence:** Integrating code, testing, producing builds, keeping the product releasable. This should happen continuously or frequently enough that integration defects do not pile up.
- **Value/feedback cadence:** Putting Increments before the right evaluators, observing usage, analyzing results, and deciding next priorities.

For example, a team might integrate and test daily, show a working build to business staff weekly, and release a new feature to users in small waves. **There is no need to force all three into the same day** if their purposes and conditions differ.

However, if a team integrates continuously yet users never receive value or feedback never alters the plan, the team only satisfies part of the principle.

### What Feedback Is Actually Useful?

Combine multiple information sources:

| Feedback Source | What It Helps the Team Learn | What to Watch Out For |
| --- | --- | --- |
| Users trying a new flow | Can they complete the task, understand messages, and where do they struggle? | A handful of trial users may not represent the whole user base |
| Business staff feedback | Are business rules and exception cases handled correctly? | One person's opinion does not replace observing end users |
| Product data | Completion rates, business errors, task time, support tickets | A single metric needs context; higher usage does not guarantee value |
| Technical and ops data | Errors, latency, stability, recoverability | Focusing only on stability can miss "building the right thing" |

A useful feedback loop ends with an **actionable decision**: keep as is, adjust, prioritize further validation, or stop an approach.

## 8. Frequent Delivery Requires an Engineering Foundation

Increasing delivery cadence is sustainable only when verification and release costs do not outgrow team capacity.

### Continuous Integration and Appropriate Testing

Continuous Integration (*CI*) catches incompatibilities while changes are still small. Depending on the product, checks may include unit tests, integration tests, API contract tests, security checks, or a few key end-to-end scenarios. No fixed code coverage percentage is needed for every situation; what matters is that **significant risks are protected by reliable checks**.

### Designing for Changeability

Readable code, clear responsibility boundaries, data structures with migration strategies, and a habit of *refactoring* help teams introduce new changes without breaking existing behavior. XP emphasizes engineering practices like testing, frequent integration, and design improvement to sustain long-term speed of change.

### Controlled Deployment and Recovery

When releasing to real users, teams must consider monitoring, backups, feature activation conditions, canary/cohort rollouts, and incident response plans. *Feature flags* decouple deployment from feature exposure, though flags must be managed and cleaned up to avoid accumulating hard-to-test behavioral branches.

### Definition of Done and Acceptance Criteria

**Acceptance criteria** explain what behavior a user story must exhibit. **Definition of Done** defines the shared quality bar for work to become a complete Increment. Both complement each other: meeting behavior without meeting quality is not done; passing technical checks while missing user needs fails to deliver the desired outcome.

### Keeping Work in Progress Under Control

Teams working on too many items concurrently lengthen wait times for verification, integration, and feedback. Limiting *work in progress (WIP)*, finishing started work before pulling more, and resolving bottlenecks shorten time from start to delivery.

## 9. Applying the Principle in Scrum, Kanban, and XP

### Scrum: Sprints Create a Cadence of Inspection and Adaptation

In Scrum, a Sprint is **one month or less** and establishes a regular rhythm toward the Sprint Goal. Increments must meet the Definition of Done. A team can create **multiple Increments within a Sprint**, and can deliver value **before the Sprint ends** if appropriate.

**The Sprint Review is not a mandatory release approval gate.** It is an event where the Scrum Team and stakeholders inspect results, discuss what was learned, and adapt direction. A two-week Sprint does not mean releasing only once every two weeks.

### Kanban: Managing Continuous Workflow

Kanban does not require all work to wait for a Sprint boundary before delivery. Teams pull work according to capacity, limit WIP, and improve flow. Watch **item completion time**, waiting stages, and delivery stability; review and replenishment cadences can be organized on their own rhythm.

### XP: Keeping Small Changes Safe

Extreme Programming (XP) contributes practices like testing, continuous integration, *refactoring*, simple design, and rapid customer feedback. The goal is to lower the cost of changing direction and keep the system ready for further evolution.

Approaches can be combined: a team may use Scrum to align goals and stakeholder conversations, XP techniques to keep Increments reliable, and Kanban flow visibility to spot bottlenecks.

## 10. Measuring to Improve the Delivery Cadence

Frequent delivery must be verified through **workflow, quality, and user outcomes**, rather than chasing a single metric.

| Measurement Area | Suggested Metrics | Questions It Can Answer |
| --- | --- | --- |
| Workflow | **Lead time** from request intake to completion per agreed definition | How long must requesters wait to receive value? |
| Workflow | **Cycle time** from starting work to completion | How long does started work take to move through the process? |
| Workflow | **Throughput** per time unit; current **WIP** | Is the team finishing steadily or bottlenecked by too much concurrent work? |
| Release capability | Deployment frequency; time from code change to target environment | How quickly can the team move verified changes to the target environment? |
| Reliability | Change failure rate for severe defects; time to restore service | Does the release cadence come with stable operations? |
| User value | Registration completion rate, double-booking errors, support requests, satisfaction | Is the software helping users perform better? |

Start and end definitions must be agreed before comparing numbers. For example, if one team measures lead time from ticket creation and another from development start, the two figures are not directly comparable.

### Example of Reading Metrics Properly

Suppose over four consecutive weeks, a team **deploys more frequently**, yet **cycle time increases** and post-release incidents also rise. The reasonable conclusion is not "the team is more Agile because it deploys more," but to inspect work batch size, WIP, testing queues, and change quality.

Conversely, if a cycle is slightly longer while users receive complete slices, task completion rises, and incidents fall, the team has reason to consider keeping that rhythm. Never use deploy counts or story points as individual productivity leaderboards: that invites artificial work splitting or skipping quality.

## 11. Anti-Patterns Easily Mistaken for Frequent Delivery

| Symptom | Why It Misses the Goal | Adjustment |
| --- | --- | --- |
| Weekly demos of screens disconnected from the system | Has not validated working software flow | Prioritize end-to-end slices that run and can be tested |
| Reporting many "finished" tasks each Sprint with no Increment meeting DoD | Task progress does not equal delivered value | Agree on DoD, finish each slice before starting more work |
| Releasing continuously while never asking users or checking data | Release cadence lacks a learning cadence | Set review points, feedback owners, and decisions tied to outcomes |
| Forcing every feature to production on a short calendar | May violate approvals, disrupt users, or raise risk | Keep Increments releasable, decouple deployment from release, respect constraints |
| Deferring bug fixes, docs, and testing to a final "quality Sprint" | Earlier Increments were not truly complete | Build quality work into every slice and DoD |
| Waiting until the whole feature is complete before user trials | Feedback arrives late, change cost is high | Test prototypes early and put small real software into use when safe |
| Measuring release count as the sole goal | Easy to inflate deploy counts without adding value | Measure usage effectiveness and reliability alongside delivery |

In particular, **prototypes** and **Increments** serve different purposes. A prototype can quickly test UI or workflow assumptions, but if unintegrated and below quality standards, it does not count as ready-to-use functionality. Both are useful at the right time.

## 12. Step-by-Step Adoption for an Active Team

### Step 1. Pick a Sufficiently Specific User Outcome

Example: "Learners can independently register for an available workshop and receive a clear result," rather than a vague goal like "Finish workshop module." State critical constraints such as capacity, access permissions, and registration eligibility.

### Step 2. Build a Product Backlog Ordered by Value and Risk

Separate distinct needs into prioritizable items. Work vital to the desired outcome or holding high-risk assumptions should be validated early. A backlog is an adaptation tool, not a promise to build every item regardless of feedback.

### Step 3. Slice Work Completable Within the Cycle

Ask: *After this cycle, what can a user or stakeholder actually do that they could not do before?* If the answer is only "UI is done" or "database is done," revisit the slicing.

### Step 4. Lock In Acceptance Criteria and Definition of Done

Clarify expected behavior, critical error cases, quality, integration, and security requirements. These align the whole team on what **done** means.

### Step 5. Integrate, Test, and Keep the Increment Deliverable

Do not let code branches diverge for long; catch incompatibilities frequently; review and test proportionally to risk. When severe defects surface, fix them before announcing new features.

### Step 6. Deliver to the Right Audience and Gather Evidence

Choose the right environment and evaluators: business staff, controlled pilot users, or wider users. Measure behavior and quality, and log what needs testing next. If public release is not possible, still find ways to evaluate the running Increment under representative conditions.

### Step 7. Decide and Tune the Cadence

Based on feedback, the team may keep the approach, fix a flow, reprioritize the backlog, or drop low-value parts. Review whether the cadence catches misalignments early enough, where work gets stuck, and whether quality is slipping.

## 13. Application Exercise

**Scenario:** A team has six weeks to build a **learning progress tracking** feature. Stakeholders initially ask for chart dashboards, badges, reminder emails, a leaderboard, and instructor reports. Many learners currently do not know how many lessons they have finished or which lesson to take next.

Design **three consecutive deliveries** using these questions:

1. What is the core user goal? Which items on the list are merely one solution option?
2. Which technical layers must the first slice pass through so learners see **real** progress?
3. What criteria are required to call that slice "working"?
4. After each delivery, who gives feedback and what will the team observe?
5. If the planned cycle is two weeks and an item stalls in testing, should the team slice smaller, fix the bottleneck, or skip testing? Why?

**Suggested solution direction:** Delivery 1 can show learners a list of completed lessons and the next lesson using real data, tested for accuracy and permissions. Delivery 2 adds detailed progress status and resuming an in-progress lesson, then checks whether users find the next lesson faster. Delivery 3 trials a controlled study reminder if data shows a need. Multi-chart dashboards or leaderboards are not necessarily first priority. If testing becomes a bottleneck, reduce item size, improve automation, or rebalance capacity; **skipping quality checks to hit a delivery calendar is a dangerous trade-off**.

## 14. Key Takeaways and Self-Check

The principle **delivering working software frequently with an appropriate cadence** does not aim to maximize release counts. It asks teams to continuously turn understanding into **verifiable software**, put it before the right evaluators, gather evidence, and update decisions. Each delivery should be complete within a small scope, protected by technical quality, and paced to create real value.

Self-check:

1. How does a demo with UI and mock data differ from a working Increment?
2. Why does a two-week Sprint not force a team to release only once every two weeks?
3. If a team pushes code to production daily without receiving user feedback, is this principle fully satisfied?
4. When a system has strict release controls, how can a team still shorten its learning loop?
5. Distinguish **acceptance criteria**, **Definition of Done**, **deployment**, and **release** using a concrete example.
6. Why should you look at cycle time, post-release defects, and usage outcomes instead of only counting deployments?

When practicing this principle, regularly ask: **"What is the smallest valuable piece we can safely deliver, and what decision will feedback from that delivery inform?"** That question connects incremental delivery with Agile's adaptability and continuous improvement.
