# Considering Scrum When Shared Goals and Regular Inspection Cadences Are Needed

An online learning platform team receives many requests: improve course enrollment, fix access-permission bugs, redesign the checkout page, and test ways to guide learners into their first lesson. The team has all the skills to build the product, yet each person follows a different priority list. Conversations with learners happen sporadically; after several weeks, stakeholders discover the UI is done while APIs, data, and tests still have not formed a usable journey.

A manager proposes: "Let's switch to Scrum, run two-week Sprints, hold Daily meetings, and require every Sprint to deliver 20 story points." Another member proposes Kanban because work arrives continuously. Both proposals have reasonable parts and unverified parts.

The question to answer is not **"Is Scrum or Kanban more popular?"** but rather:

> **"Does this work stream need a clear product goal, a team capable of creating an Increment, and a fixed cadence to inspect results together and adjust the plan?"**

If yes, **Scrum is worth considering**: it provides a Product Goal, Sprint Goal, clear accountabilities, events creating a transparency–inspection–adaptation cadence, and the requirement for a usable Increment meeting the Definition of Done. However, **Scrum does not by itself solve lack of prioritization authority, untestable engineering, organizational dependencies, or a nonstop stream of urgent incidents**. If those conditions go unaddressed, adding Sprints and meetings may simply create a new reporting schedule.

This lesson belongs to the **Approach Selection** chapter of the **AGILE_DEVELOPMENT** module. The module's overarching goal is to understand Agile values and principles in adaptive software development, delivering software incrementally, getting early feedback, and continuously improving; practicing user stories, backlogs, Scrum, Kanban, XP, and workflow measurement to **choose a coordination approach suited to context**. This lesson focuses on **when to consider Scrum because shared goals and regular inspection cadences are needed**, without treating Scrum as the default choice for every team.

> **Core message:** Choose Scrum to organize **an accountable learning loop around the product and value creation**, not to turn every two weeks into a quota-delivery period. If a shared goal, a Product Owner, a cross-functional team, and a usable Increment do not exist, address those conditions instead of expecting a timebox to manufacture Agile on its own.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the alignment among **Product Goal, Sprint Goal, Sprint, Increment**, and Scrum's inspection–adaptation mechanism.
2. Recognize practical signals showing Scrum is useful: **needing focus on a goal, opportunities to deliver short-term Increments, needing a stakeholder sync cadence, and authority to adapt based on feedback**.
3. Distinguish **a Sprint as a value-creating work loop** from a reporting schedule, mandatory release batch, or a contract freezing all requirements.
4. State accurately the core accountabilities, events, artifacts, and commitments according to **the 2020 Scrum Guide**, without treating story points, Scrum of Scrums, a specific tracking tool, or TDD as mandatory Scrum rules.
5. Compare choosing **Scrum, Kanban, and XP engineering practices**, including combining them to support flow and quality.
6. Analyze situations where Scrum fits poorly or needs supplementation: operational incidents, nonstop urgent backlogs, a Product Owner lacking real authority, layer-split teams, external dependencies, and low quality.
7. Design a Scrum trial with **Product Goal, Sprint Goal, Definition of Done, flow data, outcomes, and guardrails** to verify effectiveness.
8. Practice method selection on an online learning platform scenario, design an illustrative Sprint, and self-test with exercises and answer keys.

## 1. Start from the Coordination Problem, Not the Framework Name

Scrum, Kanban, and XP are not labels that substitute for diagnosing the current state. A team may face different kinds of problems requiring different mechanisms:

| Observed Problem | Question to Clarify | Mechanism Worth Considering |
|---|---|---|
| Everyone works on many tasks without a shared goal | Are Product Goal / user outcomes and ordering clear yet? | Product Goal, Product Backlog, and Sprint Goal in Scrum can help |
| Product feedback arrives only after many weeks | Can small quality Increments be built and inspected regularly? | Sprint Review, DoD, integration, and early feedback |
| Urgent, unpredictable work cuts in every day | Can Sprint Goals be protected, or is urgent work the primary service? | Kanban with pull policies, WIP/expedite, and service reviews |
| High WIP, very little hitting Done | Where is WIP sitting; which items are aging? | Kanban flow metrics, WIP control; can complement Scrum |
| Many regressions and late-cycle integration bugs | Does the team have trusted CI, test strategy, and DoD? | XP practices/TDD/CI/refactoring, DoD, and early verification |
| PO lacks ordering authority; departments assign conflicting work | Who maximizes product value and owns backlog management? | Clarify decision rights; renaming ceremonies is not enough |
| UI, API, and QA teams finish parts separately with no usable product | How are team boundaries and end-to-end capabilities structured? | Cross-functional teamwork, vertical slices, contracts, and integration |

**A framework cannot fix the wrong problem just because it uses the right terminology.** Choose mechanisms targeting where the value flow is obstructed.

### 1.1. Two Layers of Selection Questions

**Layer one — how do we need to learn and deliver value?**

- Is there a product with sufficiently clear users and stakeholders?
- Is the work primarily **developing new/improved product capabilities toward a goal**, or handling continuous requests against service levels?
- Is uncertainty high enough to require **frequent Increment inspection and plan updates**?
- Can **usable slices** be produced within a reasonable short timeframe?

**Layer two — do organizational conditions support Scrum?**

- Is there a real-authority Product Owner with an ordered Product Backlog?
- Is there a Scrum Team with sufficient cross-functional, self-managing capability to create value?
- Can a Definition of Done be agreed upon and quality upheld amid change?
- Are stakeholders willing to inspect real software and adapt rather than merely approving plans?
- Can unexpected work be managed without constantly threatening the Sprint Goal?

If layer-two answers are not yet in place, **do not automatically reject Scrum**. Those may be the capabilities and constraints to improve so Scrum can work. Still, never claim a team "has fully implemented Scrum" when core conditions are unmet.

### 1.2. Choose by Mechanism Rather Than Dogma

Goals a team commonly wants:

- **Focus:** not taking on unlimited requests at once.
- **Transparency:** seeing true work status and quality.
- **Feedback:** inspecting the product and assumptions before error costs grow.
- **Adaptation:** adjusting plans to new data without breaking quality commitments.
- **Conditional predictability:** aligning users/stakeholders under uncertainty.
- **Sustainability:** learning, improving engineering, and delivering value safely over time.

Scrum can support these goals via Sprint structure, yet **is not the only path**. Kanban helps control continuous workflow; XP provides engineering discipline; they can complement rather than exclude each other.

## 2. Why Is a "Shared Goal" a Strong Signal to Consider Scrum?

A team can own a product while executing dozens of unrelated items. When everyone only measures tasks Done, users rarely see clear forward progress. A **shared goal** connects work to a verifiable outcome.

### 2.1. Product Goal: What Future Product State Are We Heading Toward?

In the 2020 Scrum Guide, the **Product Goal** describes a future state of the product, serving as a long-term target for the Scrum Team to plan against; it is the **commitment of the Product Backlog**.

Learning platform example:

> **"Eligible learners can self-complete enrollment in supported courses, receive accurate permissions, and enter the first lesson without manual intervention in standard cases."**

This goal lets the Product Owner, Developers, and stakeholders discuss:

- What blocks learners between enrollment and the first lesson?
- Should we prioritize payment verification or a campaign banner?
- Should we slice the free flow first, or one safe payment method first?
- What data proves learners completed the journey?
- Which permission and data guardrails are non-negotiable?

This is not a list of 30 screens/APIs to build in rigid order regardless of feedback.

### 2.2. Sprint Goal: What Do We Want to Achieve in This Sprint?

The **Sprint Goal** is a single objective for the Sprint, acting as the commitment of the **Sprint Backlog**. It helps Developers focus, collaborate, and retain flexibility in how they implement as they learn more.

Strong example:

> **"Learners can enroll in an eligible free course and enter the first lesson via an end-to-end flow meeting DoD."**

Weak example:

> "Finish 12 tickets, write 4 APIs, fix 8 bugs, and hit 30 story points."

The second statement measures a task list without stating **unified value**. If the team hits 29/30 story points yet learners still cannot enter the lesson, there is no evidence the Sprint Goal was achieved.

### 2.3. Product Goal and Sprint Goal Do Not Replace Each Other

| Level | Role | Question | Example |
|---|---|---|---|
| **Product Goal** | Guides future product state | "Why does the product need to change?" | Self-service enrollment and permissioned lesson entry |
| **Sprint Goal** | Focuses the Scrum Team during one Sprint | "In this short cycle, what is a meaningful step forward?" | Free enrollment and entering first lesson meeting DoD |
| **Product Backlog** | Emergent, ordered list of what is needed for the product | "Which capabilities/risks should be considered in order?" | Free enrollment, PENDING state, payment callback |
| **Sprint Backlog** | Sprint Goal, selected PBIs, and execution plan | "What do we plan to do and how will we adapt?" | PBIs/slices, tests, and required work |
| **Increment** | A concrete stepping stone toward the Product Goal, usable when meeting DoD | "What actually works properly?" | Integrated and verified enrollment flow |

Scrum is useful when the team needs **continuous alignment** across those five questions rather than handling isolated requests.

### 2.4. A Goal Is Not a Promise Never to Learn More

During a Sprint, the Scrum Team learns more about the work. The Scrum Guide specifies:

- No changes are made that would **endanger the Sprint Goal**.
- **Quality does not decrease**.
- The Product Backlog is refined as needed.
- Scope may be **clarified and renegotiated with the Product Owner** as more is learned.

This differs from "on day one of the Sprint every line of code and task is locked and nobody may ask questions." **Focusing on the goal** lets the team adapt *how* to achieve it without arbitrarily changing *why* the Sprint exists.

### 2.5. Shared Goals Require Decision Authority

A Sprint Goal cannot help if five managers assign conflicting work and the Product Owner lacks authority over Product Backlog order.

In Scrum, the Product Owner is **one person, not a committee**, accountable for maximizing value and effective Product Backlog management; they may delegate tasks while remaining accountable. Developers are accountable for creating a usable Increment and the plan to do so; the Scrum Master is accountable for the Scrum Team's effectiveness.

If the organization retains multi-tier approval over everyday product decisions, **remove the authority bottleneck** rather than just telling a Product Owner to "manage stakeholders better."

## 3. Why Is a "Regular Inspection Cadence" a Strong Signal to Consider Scrum?

When a product carries uncertainty, a detailed six-month plan typically rests on many untested assumptions. Scrum creates a **short fixed cadence** so the team both produces Increments and regularly inspects the goal and way of working.

### 3.1. A Sprint Contains All Work Needed to Create Value

According to the 2020 Scrum Guide, Sprints have fixed lengths of **one month or less** and run consecutively; a new Sprint starts immediately after the previous one concludes. It contains all work necessary to achieve the Product Goal, including **Sprint Planning, Daily Scrums, Sprint Review, and Sprint Retrospective**.

Key points:

- A Sprint is not a "coding-only" window.
- A Sprint does not demand completing all product needs.
- A Sprint is not itself a single release batch.
- A Sprint does not force stakeholders to wait until the end to see software; Increments meeting DoD may be delivered earlier.
- A Sprint creates **predictability around inspection–adaptation opportunities**, without guaranteeing every estimated PBI reaches Done on an exact day.

### 3.2. Timeboxes Limit Learning Delay

Suppose:

~~~text
Detailed planning for 3 months
    -> Build for 6 weeks
    -> Integration testing for 3 weeks
    -> First learner review
~~~

If an assumption about payment status is wrong, discovery arrives far too late.

A shorter cadence can look like:

~~~text
Product Goal: Learners self-enroll and enter lessons
    |
Sprint 1: Free enrollment slice meeting DoD
    -> Review results, learner feedback
    |
Sprint 2: Reliable payment-pending state
    -> Review real behavior and issues
    |
Sprint 3: Secure payment confirmation + study permissions
    -> Review, learn, and adjust further
~~~

This is an **illustrative roadmap**, not a promise that three Sprints are always enough or that every system must build a free flow first. Even in Sprint 1, the Increment must meet DoD within its selected scope.

### 3.3. Sprint Review Inspects the Product, Not a Status Slide Deck

The Sprint Review inspects **the outcome of the Sprint** and determines future adaptations. The Scrum Team presents what was accomplished toward the Product Goal; together with stakeholders they discuss progress and what to do next, including changes in environment or demand.

A high-quality Review asks:

- Which parts met DoD and are genuinely usable?
- How far did we advance toward the Sprint Goal?
- What did users or stakeholders observe that differed from expectations?
- Have market, regulatory, operational conditions, or dependencies changed?
- How should the Product Backlog be adjusted?

It is **not a release-approval gate**, a management slide presentation, or task roll-call. If software is ready, you do not need to wait for Review to release; release decisions follow appropriate policies.

### 3.4. Sprint Retrospective Inspects Ways of Working, Not Blame

The Retrospective focuses on increasing quality and effectiveness. The Scrum Team inspects how the Sprint went regarding individuals, interactions, processes, tools, DoD, and misunderstandings, then plans improvements.

Example:

> "Three PBIs were blocked because entitlement contracts were unclear. Next Sprint let's try example-based refinement with Product Owner, Developers, and a testing specialist; add consumer contract tests in CI; and watch work item age and integration bugs afterward."

This beats saying "teams need to communicate more" when nobody knows what concrete change to make.

### 3.5. Sprint Planning and Daily Scrum Keep the Cadence Near the Goal

**Sprint Planning** clarifies why the Sprint is valuable, what can be Done, and how the chosen work gets done. The whole Scrum Team participates; the Product Owner proposes how the product could increase value, and Developers select work and craft the execution plan.

The **Daily Scrum** is a 15-minute event for **Developers** to inspect progress toward the Sprint Goal and adapt the Sprint Backlog. It is not an individual status report to the Scrum Master or managers, though others may support when appropriate.

If every Daily is merely "what I did yesterday" while blocked items stay stuck, the team is not exploiting **inspection and adaptation** even if the event starts on time.

### 3.6. How Long Should a Sprint Be?

The Scrum Guide caps Sprints at one month max, yet **does not mandate two weeks**. Length selection should consider:

| Criterion | Shorter Sprints May Help When... | Longer Sprints May Be Considered When... |
|---|---|---|
| User feedback | Small slices can be built and verified frequently | More time is needed for meaningful evidence, though early checks remain vital |
| Uncertainty | Hypotheses and priorities shift rapidly | Goals are fairly stable yet still need an inspection loop |
| Integration capability | CI/DoD supports small Increments | Capability is insufficient—though this also signals engineering needs improvement |
| Coordination cost | Team benefits from frequent goal updates | Event overhead is relatively high compared to Sprint length |
| Dependencies | Contracts/dependencies can be sliced incrementally | Long dependencies must be reduced or clarified early, not hidden in long Sprints |

**Do not choose a long Sprint just to avoid dealing with late testing bugs**; equally, do not shrink Sprints to one week while every Increment still waits a month to become usable and pretend the problem is solved.

### 3.7. Inspection Cadence Is Not Release Cadence

Separate three milestones:

1. **Done:** PBI/Increment meets Definition of Done.
2. **Released/deployed:** software reaches environments/users per applicable policies.
3. **Outcome observed:** users actually achieve results, measured/observed post-delivery.

An Increment can meet DoD before release; deployed software may not yet give users access or produce outcomes. **Sprint Review does not replace DoD verification or release decisions.**

## 4. The 2020 Scrum Guide: What Is Actually Required

Choosing Scrum must rest on **the real Scrum framework**, not a version of "Scrum" consisting only of meetings.

### 4.1. Foundation: Empiricism and Lean Thinking

Scrum is founded on empiricism (knowledge comes from experience and making decisions based on what is observed) and lean thinking (reducing waste and focusing on the essentials). Three pillars of empiricism:

1. **Transparency:** significant aspects must be visible and share a common understanding.
2. **Inspection:** frequently inspect progress and artifacts to detect undesirable variances or anomalies.
3. **Adaptation:** adjust when deviating outside acceptable limits or when new information arises.

The five Scrum values are **Commitment, Focus, Openness, Respect, and Courage**. Without openness about status and quality, a dashboard full of fake "Done" renders inspection worthless.

### 4.2. Scrum Team and Accountabilities

The Scrum Team consists of **one Scrum Master, one Product Owner, and Developers**, with no sub-teams or hierarchies within it. The Scrum Team is **cross-functional** (collectively having all skills needed to create value each Sprint) and **self-managing** (internally deciding who does what, when, and how within appropriate boundaries).

The 2020 Scrum Guide describes a Scrum Team as typically **10 or fewer people**. This is small-team design guidance, not a KPI forcing fixed headcount; when teams grow too large, consider reorganizing into multiple cohesive Scrum Teams around the same product under Scrum's shared rules.

| Accountability | Core Responsibility | What It Is Not |
|---|---|---|
| **Product Owner** | Maximize product value; effective Product Backlog management | A ticket writer or a prioritization committee splitting accountability |
| **Developers** | Create any aspect of a usable Increment each Sprint; plan Sprint Backlog and uphold DoD | Coding to orders and tossing all quality to QA at Sprint end |
| **Scrum Master** | Accountable for Scrum Team effectiveness; establish Scrum and organizational improvement | HR manager / reading each Developer's status at Daily Scrum |

Job titles are insufficient: **decision authority and ability to fulfill accountabilities** must be real.

### 4.3. Artifacts and Commitments

| Artifact | Commitment | Meaning |
|---|---|---|
| **Product Backlog** | **Product Goal** | Ordered list of what is needed to improve the product; aimed at Product Goal |
| **Sprint Backlog** | **Sprint Goal** | Developers' plan during the Sprint, aimed at Sprint Goal |
| **Increment** | **Definition of Done** | Usable stepping stone meeting shared quality standards |

Without a reliable DoD, a Product Backlog item "90% handled" may just be unusable code fragments. Without a Product Goal, Sprints can devolve into an arbitrary pile of tickets.

### 4.4. Scrum Events

| Event | Purpose | Timebox in 2020 Scrum Guide |
|---|---|---|
| **Sprint** | Container for all events, creating Increments toward Product Goal | Fixed length, **one month or less** |
| **Sprint Planning** | Why the Sprint is valuable, what can be Done, how it gets done | Max **8 hours** for a one-month Sprint; usually shorter for shorter Sprints |
| **Daily Scrum** | Developers inspect Sprint Goal progress and adapt plan | **15 minutes** |
| **Sprint Review** | Inspect Sprint outcome with stakeholders and adapt | Max **4 hours** for a one-month Sprint; shorter for shorter Sprints |
| **Sprint Retrospective** | Plan ways to increase quality and effectiveness | Max **3 hours** for a one-month Sprint; shorter for shorter Sprints |

A timebox is a **maximum time limit**, not a quota to consume completely. A 45-minute Sprint Review with real product inspection and solid decisions beats four hours of presentations with no feedback.

### 4.5. Things That Are Not Mandatory Requirements

The Scrum Guide does not prescribe:

- Story points, Planning Poker, or velocity as KPIs.
- A specific task-tracking tool or user story template.
- Scrum of Scrums or formal timeboxed "grooming" ceremonies.
- Mandatory TDD, pair programming, CI/CD, or microservices architecture.
- Releasing exactly once per Sprint.
- Sprint Review acting as a release-approval gate.
- A Scrum Master acting as a task-tracking secretary.
- Requiring all Scrum Teams on the same product to share an **identical Sprint Goal**; they must share Product Goal, Product Backlog, Product Owner, and DoD when working on one product.

Complementary practices like user stories, TDD, Kanban flow metrics, and product discovery can be hugely valuable. The key is **distinguishing Scrum rules from context-appropriate improvement choices**, rather than turning optional choices into universal mandates.

### 4.6. Scrum Is Minimal Yet Cannot Drop Core Parts and Still Claim Integrity

Scrum is purposefully incomplete on implementation details, yet **its defined elements relate to one another**. Dropping Sprint Goal or DoD and keeping only Daily and Planning does not deliver the same empiricism.

If an organization chooses a hybrid process for real contextual reasons, **describe honestly what is being done**—what follows Scrum and what differs—rather than faking a "pure Scrum" label when the system does not fit. Yet if you want full Scrum, understand and support all its core components.

## 5. Practical Conditions for Sprint Goals and Inspection Cadences to Work

Deciding on Scrum should test **feasibility in practice**, not merely management preference for a two-week calendar.

### 5.1. A Clear Enough Product and Users

If a "product" is merely a cluster of APIs with unknown users, the Product Owner struggles to maximize value. Clarify:

- Users/customers and stakeholders.
- Product boundaries.
- Value to create and consequences if missed.
- Applicable quality conditions, risks, and regulations.
- A Product Goal usable for ordering priorities.

The Scrum Guide defines a product as a vehicle to deliver value with clear boundaries, known stakeholders, and defined users/customers. A product may be a service, physical product, or something more abstract; **do not infer products from repository count**.

### 5.2. Product Owner Has Authority to Order the Backlog

If any stakeholder can inject work straight into a Sprint, the Sprint Goal is perpetually threatened. A Product Owner on paper without authority cannot help the team adapt.

When choosing Scrum:

1. Clarify who is accountable for the Product Backlog.
2. Agree on how urgent requests/risks enter consideration.
3. Maintain a path for non-deferrable incidents/legal needs.
4. Give Developers space to plan how to reach the Sprint Goal.
5. Keep trade-offs visible when scope and value shift.

### 5.3. The Team Can Deliver a DoD-Compliant Slice

If every PBI must pass sequentially through UI → API → database → QA and only integrates at quarter end, shrinking Sprints to two weeks **will not magically produce Increments**.

The team may need:

- Cross-functional skills at the Scrum Team level.
- Vertical slices small enough to deliver value.
- Early API/data contracts and integration.
- Appropriate CI, test strategy, and environments.
- Transparent DoD never lowered to look good in reports.

**Scrum does not mandate XP**, yet practices like TDD, pair programming, CI, and refactoring are often practical prerequisites for sustainable Increments.

### 5.4. Stakeholders Are Ready to Learn from Increments

Sprint Review adds little value if stakeholders:

- Only want to see task percentages or slide decks.
- Refuse to adjust Product Backlog order.
- Cannot give meaningful usability feedback.
- Insist on locking every signed requirement despite new evidence.

That does not mean legal or contractual commitments can be altered arbitrarily. Define **flexible scope areas**, change governance, and decision rights so feedback translates into valid action.

### 5.5. Work Does Not Continually Render Goals Meaningless

Scrum can handle urgent bugs, support, or new changes, yet if **most capacity** every day goes to unpredictable incidents, the team will struggle to protect a meaningful Sprint Goal.

Before selecting Scrum, ask:

- What is the planned/unplanned ratio across multiple cycles?
- Does urgent work stem from real service policies or vague prioritization?
- Can incident/support streams be separated from product development?
- Can reasonable capacity be protected for a Sprint Goal?
- If not, is Kanban better suited to control WIP, age, expedite, and service outcomes?

**There is no universal unplanned-work percentage** where Scrum fails. Weigh service nature, disruption level, ability to build Increments, and team goals.

## 6. Decision Framework: Does Scrum Solve the Right Bottleneck?

A comparison table saves teams from debating "I like Sprints more," yet never turn it into a fake-precision scoring algorithm. **Approach selection is a contextual decision and hypothesis** tested against real work and feedback.

### 6.1. Seven Diagnostic Questions

| Assessment Axis | Question | Signal Leaning Toward Scrum | Signal to Consider Alternatives or Fix Conditions |
|---|---|---|---|
| **Value** | Is there one product with a cohesive enough goal? | Has a Product Goal guiding ordering | Mostly isolated requests across independent services |
| **Workflow** | Does the team grow product capability or react to urgent work? | Significant capacity builds/improves product toward goals | Unpredictable incidents/support are the core service |
| **Learning cadence** | Can stakeholders inspect outcomes in short cycles? | Each Sprint's Review shifts decisions meaningfully | Status reporting only, lacking feedback data or authority |
| **Increment** | Can a usable slice reach Done per DoD? | Can integrate/verify within a Sprint | "Done" means code complete; QA waits until quarter end |
| **Accountabilities** | Who owns value and backlog? | Empowered Product Owner; self-managing Developers | Multiple people issue conflicting priority orders |
| **Dependencies** | Does the team control enough conditions to meet a Sprint Goal? | Dependencies clarified early with integration paths | Everything waits weeks on external systems/approvals |
| **Measurement** | Is there outcome and process evidence to inspect/adapt? | Increments/flow/outcomes observable; quality transparent | Only velocity and hours logged; no Done evidence |

**How to use:** discuss using real examples, recording assumptions and missing conditions. One red flag does not always mean "never use Scrum," yet if many foundational conditions are absent, launching ceremonies first easily becomes **Scrum on paper**.

### 6.2. Three Reasonable Selection Conclusions

**Conclusion A — Trial Scrum:** the team works on one product, needs a Product Goal and Sprint Goals for focus, builds small Increments, and stakeholders can inspect/adapt together. Accountability and DoD constraints are feasible.

**Conclusion B — Scrum Is Promising Once Foundations Improve:** product and goal are clear yet frequent integration is missing; or the Product Owner lacks authority, or the team is layer-siloed. Resolve constraints **before or alongside a pilot**, rather than expecting Scrum events to cure missing tests or authority.

**Conclusion C — Another Coordination Model Fits Better Right Now:** the team primarily runs continuous operational services, urgent items arrive in real time, policy and service levels govern ordering, and a stable Sprint Goal carries little meaning. Kanban with Definition of Workflow, WIP, expedite, work item age, and service reviews may be clearer. If conditions shift, the conclusion can change.

### 6.3. Illustrative Decision Tree

~~~mermaid
flowchart TD
    A["Question: what product/value must be delivered?"] --> B{"Are product boundary and goal clear enough?"}
    B -->|"Not yet"| C["Clarify users, outcomes, and ordering authority first"]
    B -->|"Yes"| D{"Can goal-oriented work produce short-term Increments?"}
    D -->|"No"| E["Analyze dependencies, DoD, CI, team boundaries"]
    D -->|"Yes"| F{"Is a Sprint cadence needed to inspect/adapt together?"}
    F -->|"Yes"| G["Consider a complete, context-fit Scrum pilot"]
    F -->|"No or urgent stream dominates"| H["Consider Kanban/pull policies and service feedback"]
    E --> I{"Fix conditions within trial scope?"}
    I -->|"Yes"| G
    I -->|"Not yet"| J["Reduce WIP, cut technical risk, build capability first"]
    G --> K["Measure Increments, Sprint Goal, quality, flow, outcomes"]
    H --> L["Measure service outcomes, WIP, age, throughput, cycle time"]
    K --> M["Inspect & Adapt: keep, adjust, or choose another approach"]
    L --> M
    M -. "New information" .-> A
~~~

A decision tree **never replaces real human decision accountability**. It forces anyone picking Scrum to verify *why use Sprints*, rather than picking a framework name.

### 6.4. When Does a Shared Goal Create More Value Than Request-Type Queues?

Suppose a product team has 12 requests:

- 4 items improving enrollment states.
- 3 items protecting callbacks and study permissions.
- 2 items upgrading integration tests.
- 3 items building banners and unrelated content tweaks.

If the Sprint Goal is **"deliver a reliable enrollment slice,"** the team has grounds to pick items supporting that goal, negotiate scope, and curb WIP. If the team merely pulls from a FIFO queue without examining value relationships, it might finish banners before fixing a critical permission bug.

Conversely, a team handling operational tickets across 20 systems cannot force 12 unrelated requests into a contrived product Sprint Goal just to "do Scrum." Identify the **actual service type**.

### 6.5. Wanting "Regular Meetings" Is Not Enough Reason to Choose Scrum

A team might simply want:

- Friday progress updates.
- A weekly blocker-clearing session.
- A monthly management demo.

Those needs can be met **without adopting the entire Scrum framework**. Choose Scrum when the connection among **goals, Increments, inspection cadence, and adaptation** creates value—not merely when the organization wants a unified meeting calendar.

## 7. Scrum and Kanban: Timeboxed Cadence vs. Continuous Workflow Management

In approach selection, Scrum and Kanban are often oversimplified as "Scrum has Sprints; Kanban has no Sprints." That misses the core mechanisms: **Scrum structures goals and inspection around Sprints; Kanban defines, visualizes, manages, and improves flow**.

### 7.1. Mechanisms and Questions Each Emphasizes

| Criterion | Scrum | Kanban |
|---|---|---|
| **Primary organizing unit** | Scrum Team creating Increments for a Product Goal in Sprints | Workflow/service with an explicit Definition of Workflow |
| **Short-term target** | Sprint Goal — commitment of the Sprint Backlog | Service policies and flow/outcome targets; Kanban Guide does not mandate a Sprint Goal |
| **Work cadence** | Fixed Sprints of one month or less; inspect/adapt events | Continuous pull of work; feedback on policy/demand cadence |
| **Ordering** | Product Owner manages Product Backlog for the Scrum product | Depends on service design and organizational decision rights |
| **Quality** | Increment requires Definition of Done | Workflow requires Finish point and policies; quality must be defined appropriately |
| **Flow metrics** | Optional additions to understand progress | Four minimum metrics: WIP, throughput, work item age, cycle time |
| **Continuous reprioritization** | Protect Sprint Goal; negotiate scope as learning grows | Pull/reorder per policy, capacity, classes of service |
| **Misuse risk** | Sprints become mini-waterfalls or point KPIs | Board acts as task tracker without WIP or quality control |

Do not say Kanban **"has no goals"** or Scrum **"does not manage flow."** Every approach must connect to value and learning; they differ in **default structure and commitments**.

### 7.2. Example: Platform Team with Unpredictable Work

A platform team operates CI/CD systems and receives:

- Failing runner incidents.
- Environment creation requests.
- Resource capacity scaling.
- Pipeline version upgrades.
- Security incidents prioritized by severity.

A Sprint Goal like "finish 15 tickets" easily gets displaced by urgent requests. If the primary objective is **service responsiveness** rather than a short-term product Increment, the team can use Kanban:

~~~text
Requested -> Ready -> In Progress -> Verification -> Done
                    |
                    +-- Blocked: clearly display age and owner

Policies:
  - Pull when capacity opens.
  - WIP limits across active steps.
  - Urgent incidents follow published class-of-service rules.
  - Never mark ticket Done without meeting safety conditions.
  - Regular service review using age, throughput, quality, outcomes.
~~~

This does not bar the platform team from developing new capabilities through timebound goals. **Kanban does not forbid goals or regular reviews**; it simply does not require Scrum's Sprint/commitment structure.

### 7.3. When Scrum and Kanban Complement Each Other

A Scrum Team may experience:

- Clear Sprint Goals yet too many PBIs open simultaneously.
- Many items waiting for review or integration tests.
- High work item age while dashboards show only completed story points.

The team can use Kanban practices to:

1. Define the PBI workflow from Started to Done.
2. Visualize WIP and blocked items.
3. Control WIP to help items reach Done.
4. Watch age so aging items finish before pulling new ones.
5. Use historical throughput/cycle time to support forecasts with explicit limits.
6. Inspect bottlenecks during Retrospectives.

When using Scrum, these practices **do not replace the Product Goal, Sprint Goal, or Scrum events**, but bring transparency to workflow to help meet the Sprint Goal.

### 7.4. Do Not Slap On "Scrumban" to Avoid Defining How You Work

A team may combine Sprint cadence with WIP policies, or pick Kanban with periodic product reviews. The label "Scrumban" describes many different setups; the name itself does not specify:

- Who decides priority.
- Whether Sprint Goal/DoD exist.
- What happens when urgent work arrives.
- How WIP is counted.
- When outcomes and quality are inspected.

**Specify concrete policies and accountabilities** instead of using a hybrid label as proof your setup is sound.

### 7.5. A Common Fallacy

> "The team has a Kanban board inside its Sprint, so we are using Kanban instead of Scrum."

Wrong based on tooling alone. A status board alone does not establish a Definition of Workflow, explicit policies, and flow measurement. Similarly, chopping work into two-week chunks in a tool is not Scrum without a Scrum Team, goals, Increments, DoD, and events.

## 8. XP and Engineering: Conditions Enabling Scrum to Produce Quality Increments

Scrum intentionally leaves out coding and testing details. Picking Scrum without investing in engineering capability can turn **a Sprint loop into closing status reports instead of usable software**.

### 8.1. XP Practices Worth Considering

| Practice | Benefit to Sprints and Increments | Pitfall to Avoid |
|---|---|---|
| **Test-Driven Development (TDD)** | Fast feedback on behavior/design at the right layer | Counting unit tests instead of testing real risks |
| **Continuous Integration (CI)** | Integrates small changes early, preventing end-of-Sprint merge pain | Green build while production contracts or envs diverge |
| **Pair programming** | Spreads knowledge, tackles complex design | Forcing 100% pairing without checking purpose or capacity |
| **Refactoring** | Keeps code changeable as feedback arrives | Rewriting architecture without goal or risk focus |
| **Simple design** | Cuts unnecessary complexity, enables slicing | Omitting essential security and recovery requirements |
| **Small releases** | Shortens time to learn from real product usage | Releasing faster than verification/risk mitigation allows |
| **Collective ownership** | Reduces handoffs and single-person bottlenecks | Dropping reviews or ownership of data and contracts |
| **Frequent customer involvement** | Clarifies behavior, gets rapid feedback | Only asking opinions without testing real users |

These practices **work with either Scrum or Kanban**. The Scrum Guide does not mandate TDD/CI, yet **Definition of Done and usable Increments** demand engineering rigor suited to context.

### 8.2. Example of a PBI Thought Done Yet Failing DoD

~~~text
ENR-31: Payment Status

UI done          : Yes
API merged       : Yes
Unit tests pass  : Yes
Contract test    : Fail because provider returns PENDING_AUTHORIZATION
Entitlement test : Missing
Security review  : Not verified per risk
Increment usable : Insufficient evidence
~~~

You cannot count this PBI in a Done Increment just because the top three lines are green. Clarify contracts/states, error handling, and quality verification per DoD before calling it Done.

### 8.3. If CI Is Missing, Should Scrum Wait?

There is no universal answer. Weigh:

- Can an Increment be verified by other suitable means on a small scope?
- What is the risk of slow or manual testing?
- Can **a minimal reliable pipeline** be built during the Scrum pilot?
- Can smaller slices preserve DoD without "pushing QA to next Sprint"?
- If teams still cannot integrate within a month, is the blocker technical or organizational boundaries?

A sensible answer may be **piloting Scrum alongside engineering improvements**, rather than "Scrum replaces tests" or "wait for engineering perfection before learning Scrum."

### 8.4. BDD, Specification by Example, and Real Behavior

A three-perspective conversation (business, development, testing) might yield examples like:

~~~gherkin
Feature: Learner enters lesson after enrollment

  Scenario: Eligible free enrollment
    Given learner A is eligible to enroll in course K
    When A completes the enrollment request
    Then the system records a valid enrollment
    And A has permission to enter the first lesson of K

  Scenario: Payment not yet confirmed
    Given order D is awaiting confirmation from an authoritative source
    When learner A opens a lesson belonging to order D
    Then the system does not grant paid access
    And the UI displays the status truthfully
~~~

These examples clarify the Sprint Backlog and DoD. **Gherkin specs are not by themselves proof tests ran**; implement tests, data, environments, and assertions.

### 8.5. Engineering Makes the Sprint Goal More Flexible

When code has clear tests/contracts, Developers can swap implementations mid-Sprint at lower cost, for example:

- Adjusting UI design based on feedback on PENDING states.
- Splitting a big PBI into smaller slices without lowering quality standards.
- Releasing one Done capability while continuing to verify another payment method.
- Refactoring before expanding to avoid duplicating permission logic.

**The Sprint Goal holds direction**; good engineering makes multiple paths to the goal feasible and safe.

## 9. Contexts Where Scrum Fits Poorly or Requires Adjusted Conditions

Never conclude "Scrum failed" simply because a team has urgent work, deep specialization, or a large system. Inspect **why Sprint Goals, Increments, and inspection cadences are or are not working**.

### 9.1. Incident Response and 24/7 Operations

**Characteristics:**

- Requests cannot be accurately forecast day by day.
- Priority follows severity and service levels.
- Stopping incident response to "protect the Sprint Goal" can be dangerous.

**Potentially better fit:** Kanban with classes of service, WIP, expedite, observability, incident reviews, and reliability-improvement goals over time.

**Where Scrum still fits:** a separate team or stable capacity scope building new operational capabilities (automation, migrations) with product/service Increments to review every Sprint.

You do not always have to split teams mechanically; you may need shift/on-call structures and protected Sprint Goal capacity. Decide from reality rather than forcing one cadence on all work types.

### 9.2. Teams Processing Batches of Independent Small Requests

For example, a team configuring reports for many departments where each request is a small service with clear deadlines and policies.

Without a cohesive product goal to guide Sprint Goals, Scrum may just create arbitrary "this week's tickets" batches. Kanban clarifies **request → delivery**, WIP, age, and service levels better.

If repeated requests reveal an emerging product to build (a self-service dashboard), the organization can form a **Product Goal and product team**, where Scrum becomes worth testing for that new capability.

### 9.3. Highly Uncertain Exploratory Discovery

A team investigates whether learners want an AI note-taking tool inside courses, with unclear behavior, data risks, and value creation.

Short empirical cycles—including Scrum—can work if:

- There is a meaningful Product Goal.
- Verifiable Increments can be built each Sprint.
- Unproven hypotheses are not turned into fake feature commitments.
- Data and user guardrails are enforced.

If work is purely research unable to yield usable software Increments in the short term, **goal-driven discovery loops with separate evidence** may fit better than labeling every prototype a Done Increment.

### 9.4. Regulated or Audited Products

Healthcare, finance, education handling personal data, physical devices, or high-safety systems may require long-cycle audits and evidence. Scrum **never permits bypassing regulations** to ship software quickly.

Useful approaches:

- Define DoD and verification conditions aligned with organizational risk/standards.
- Carve meaningful small slices and continuous evidence where feasible.
- Clarify what can be inspected each Sprint versus activities outside Sprints.
- Separate technically compliant scoped Increments from market-release authorization.
- Never "mark Done" items missing mandatory compliance checks.

If every change requires an indivisible long external test cycle, **Sprint cadence will not shrink that cycle by itself**. Multi-layer planning combining Agile delivery where appropriate with real audit constraints may be needed.

### 9.5. Uncontrolled External Vendor Dependencies

For example, enrollment requires partner callbacks, yet the sandbox stays unavailable for weeks.

Do not put "complete payment via partner B" into a Sprint Goal as if the team controls it, then blame Developers when the partner fails to respond.

How to handle:

- Identify parts completable and verifiable independently.
- Clarify external contracts and risks early.
- Use spikes or contract-backed stubs/mocks to learn, **without calling mocks real integration verification**.
- Revisit Sprint Goals and scope based on real control and capability.
- If dependencies dominate the entire flow, consider suitable flow policies and service plans.

### 9.6. Multiple Products Crammed into One Backlog Because of "Scrum"

A platform team serves five products with distinct users and outcomes. Cramming everything into **one shared Product Backlog** just to "do Scrum" invites priority conflict.

If there truly are **multiple Scrum Teams on one product**, the Scrum Guide requires sharing one Product Goal, Product Backlog, Product Owner, and Definition of Done. When there are **multiple independent products**, establish product boundaries and service contracts rather than misapplying "one product" across the whole company.

### 9.7. A Team Without Self-Managing Authority

If managers must approve every task, Daily Scrum is status reporting, the Product Owner cannot prioritize, and Developers cannot adjust plans, **Scrum's foundation is missing**.

Teams can trial controlled authority improvements:

1. Product Owner manages order of one Product Backlog within clear scope.
2. Developers self-manage execution/plan adjustments toward the Sprint Goal.
3. Security/compliance guardrails are published so the team decides safely inside bounds.
4. Escalate only when decisions exceed authority.

Authority need not mean abandoning all controls, yet you cannot call micromanagement Scrum merely by using event names.

## 10. Designing Product Goals and Sprint Goals Clear Enough to Create Focus

Weak goals are a prime reason Sprints turn into "two-week ticket grinding." To evaluate Scrum fairly, try **writing and using goals on a real product stream**, rather than just checking whether the "Sprint Goal" field in a tool is filled in.

### 10.1. Distinguish Goals, Outputs, and Activities

| Statement | Classification | Issue or Value |
|---|---|---|
| "Upgrade 5 services to newer Java" | Technical output/change | May be vital to protect the system, yet state value/risk |
| "Complete 18 tickets" | Work volume | States no outcome to achieve |
| "Higher rate of valid enrollment and first-lesson entry" | Directional outcome | Needs cohort/window definitions, guardrails, and attribution |
| "Enable end-to-end free enrollment with right permissions in standard flow" | Testable Sprint Goal | Creates a meaningful small Increment |
| "Enable safe self-service enrollment and lesson access for eligible learners" | Directional Product Goal | Guides progress across multiple Sprints |
| "Cut integration wait times via contract tests and self-service environments" | System improvement goal | Useful when tied to Increment delivery and quality |

Goals do not have to be exact KPIs. When data is lacking, frame a **product capability goal** paired with verification evidence and hypotheses to learn.

### 10.2. Five Elements of a Useful Sprint Goal

1. **Concrete value or risk:** what outcome do users/the team need?
2. **Shared focus:** clear enough for Developers to know what serves the goal and what does not?
3. **Verifiable:** how do we know the behavior/capability works?
4. **Does not dictate rigid implementation:** leaves options open so the team adapts upon new discoveries?
5. **Compatible with DoD and Sprint length:** can a quality Increment realistically finish in time?

Example:

> **"Eligible learners enroll in a free course and safely access the first lesson from the registration page."**

If UI framework hurdles arise, the team can change UI design while preserving the behavior. If discovery shows free enrollment makes no sense because the product only sells paid courses, revise the goal from product reality **before committing to it**.

### 10.3. From Product Goal to Sprint Slices

~~~mermaid
flowchart TD
    P["Product Goal:<br/>Learners self-enroll and enter lessons with right permissions"]
    P --> B["Product Backlog ordered by value and risk"]
    B --> S1["Sprint Goal A:<br/>End-to-end free enrollment"]
    B --> S2["Sprint Goal B:<br/>Clear and accurate PENDING state"]
    B --> S3["Sprint Goal C:<br/>One verified payment method"]
    S1 --> I1["Increment A meeting DoD"]
    S2 --> I2["Increment B meeting DoD"]
    S3 --> I3["Increment C meeting DoD"]
    I1 --> F["Review, feedback, usage data"]
    I2 --> F
    I3 --> F
    F -. "Reorder based on evidence" .-> B
~~~

This illustrates **one possible sequence of options**, not three Sprints locked to a rigid schedule. The Product Owner may reorder based on feedback, risk, or emerging needs.

### 10.4. A Sprint Goal Should Not Mash Together Unrelated Goals

**Weak:**

> "Free enrollment, optimize revenue dashboard, fix blog UI, and swap UI library."

Four unrelated efforts make it hard to know what takes priority when disruptions hit.

**Better:**

> "Eligible learners self-enroll and enter the first lesson via a simple DoD-compliant slice."

If upgrading the UI library is genuinely required to reach that goal, include it in the technical plan. Otherwise, the Product Owner and Developers should weigh separate ordering or agreed capacity rather than diluting the Sprint Goal.

### 10.5. A Sprint Goal Does Not Mean Locking Every PBI

Suppose the Sprint Goal is "Learners see reliable PENDING status," and mid-Sprint the team discovers an entitlement contract must change. Developers can:

- Clarify selected PBIs.
- Adjust how work is implemented.
- Renegotiate scope with the Product Owner as learning grows.
- Prioritize activities needed to meet the Sprint Goal and DoD.

What is forbidden is **quietly changing the Sprint Goal to "finish however many tickets"** or dropping key quality criteria to claim success.

### 10.6. A Sprint Goal Does Not Mean No Other Work Happens All Day

In reality, a Scrum Team may allocate capacity to support fixes, maintenance, or necessary tasks outside the Sprint Goal. What matters is not letting them **break focus and render the Sprint Goal meaningless**.

If urgent work arrives often, the team can:

1. Analyze work types and impact levels.
2. Make capacity consumed by urgent work transparent.
3. Agree on handling/ordering policies within valid authority.
4. Consider splitting a service flow or adding Kanban policies.
5. If goals cannot be protected, revisit **why Scrum was chosen**.

There is no rule requiring every single Sprint hour go strictly to one Sprint Goal, yet **the Scrum Team must genuinely commit to focusing on that goal**.

### 10.7. Missing a Sprint Goal

A missed Sprint Goal **is not by itself proof Scrum does not fit**. It is vital feedback to inspect:

- Did the Sprint Goal depend on too many uncontrollable factors?
- Were PBIs oversized or lacking small slices?
- Were integration testing and DoD pushed too late?
- Did the Product Owner, Developers, and stakeholders envision different outcomes?
- Did genuine emergencies consume capacity?

The team must **transparently report which Increments met DoD** and learn from root causes. Never mark unfinished PBIs as Done or rewrite the goal after the Sprint ends to report artificial success.

### 10.8. Who May Cancel a Sprint?

Under the 2020 Scrum Guide, **only the Product Owner has authority to cancel a Sprint** if **the Sprint Goal becomes obsolete**. That differs from canceling because the team feels slow, velocity dipped, or a shiny new feature appeared.

When a Sprint Goal may be obsolete, the Scrum Team assesses data and context. Canceling has costs; unfinished PBIs are re-evaluated appropriately. Do not turn Sprint cancellation into a daily plan-reset button.

## 11. How a Goal-Driven Sprint with Inspection Cadence Operates

Learners often know Scrum event definitions without picturing **how work flows before, during, and after a Sprint**. Below is a two-week sample on a Scrum product; the two-week timebox is illustrative.

### 11.1. Before the Sprint: Maintain Product Backlog and Clarify PBIs

Throughout product development, the Product Owner and Developers continuously discuss upcoming PBIs:

- User problems and goals.
- Value, risks, and dependencies.
- Acceptance examples and quality guardrails.
- Behavior-based slicing options.
- Required skills and environments.
- Evidence demonstrating a piece meets DoD.

**Product Backlog refinement is an ongoing activity**, not a mandatory Scrum event with a fixed schedule/timebox. Never wait until Sprint Planning to discover partner sandbox access was never requested.

### 11.2. Sprint Planning: Three Topics

Sprint Planning answers:

1. **Why is this Sprint valuable?** The Product Owner proposes how the product increases value; the whole Scrum Team defines the Sprint Goal.
2. **What can be Done this Sprint?** Developers and the Product Owner clarify Product Backlog Items; Developers select how much can be completed within the Sprint.
3. **How will the chosen work get Done?** Developers plan enough to begin and adapt while working.

Example:

**Product Goal:** self-service enrollment and permissioned first-lesson entry.

**Sprint Goal:** "End-to-end free course enrollment meeting DoD for eligible learners."

**PBIs selectable in context:**

| PBI | User Behavior | Risks / Conditions |
|---|---|---|
| ENR-01 | Enroll in eligible free course | Duplicate enrollment checks and durable persistence |
| ENR-02 | After enrollment, learner gets right entitlement | Never grant access violating rules |
| ENR-03 | From confirmation page, learner enters first lesson | Routing, permissions, and accessibility |
| ENR-04 | Learner receives clear message when ineligible | No false success messages; clear support path |

These PBIs are an **illustrative decomposition**, not a guarantee every team finishes all four in two weeks. Developers weigh capacity, experience, work type, and DoD before selecting.

### 11.3. Example Goal-Oriented Sprint Backlog

~~~text
SPRINT GOAL:
  Eligible learners enroll in a free course and enter the first lesson.

SELECTED PBIs:
  ENR-01: Valid enrollment and durable record persistence
  ENR-02: Rule-accurate entitlement provisioning
  ENR-03: First-lesson access from confirmation page

PLAN (maintained and adapted by Developers):
  - Clarify acceptance examples + authz risks
  - Design API/data contracts
  - Test-first for enrollment and entitlement rules
  - Integrate UI/API/DB in small slices
  - Run CI/integration/authorization tests
  - Verify DoD and review on Increment

RISKS:
  - Data migration needs verification
  - Test environment needs suitable user roles
  - Additional learner insights may adjust UX
~~~

The Sprint Backlog is **a plan by and for Developers**. It adapts as learning grows; do not treat day-one task lists as immutable personal contracts.

### 11.4. Early Sprint Days: Build a Small Slice with Evidence

The team can start with a minimal baseline path:

~~~text
User -> Course enrollment request
     -> Validation -> Persist enrollment
     -> Correct entitlement
     -> Access first lesson
~~~

For access permissions, even the initial version must test:

- Eligible users enroll successfully.
- Ineligible users do not receive entitlements.
- Other users cannot access unauthorized records.
- Resubmitting requests does not create duplicate records/permissions if idempotency applies.
- UI reports status accurately.

A prototype with a working button that accesses data wrongly **cannot be called a DoD-compliant Increment**.

### 11.5. Daily Scrum: Inspect Progress Toward the Sprint Goal

Sample Daily Scrum:

> "To complete the lesson-entry flow, we depend on the entitlement API. Contract tests are failing because the status field differs from expectations. Today two Developers are pairing on it without pulling new UI tickets; if the contract isn't resolved, the Product Owner needs to review selected scope."

This information drives Sprint Backlog adaptation.

Conversely:

> "A worked 8 hours yesterday, B worked 7 hours, C will keep coding today."

...does not show progress toward the Sprint Goal or needed actions.

The 15-minute Daily Scrum need not solve every detail on the spot; Developers can continue technical follow-ups right after Daily with the right people.

### 11.6. Mid-Sprint: Learn More and Negotiate Scope

Suppose test learners say post-enrollment status is confusing. The team:

1. Confirms the issue within Sprint Goal scope.
2. Product Owner clarifies value and ordering.
3. Developers propose a minimal fix, checking accessibility and error cases.
4. If needed, renegotiates PBI scope with the Product Owner.
5. Preserves DoD; never "push tests to next Sprint" if calling a PBI Done.

This demonstrates **a relatively stable goal with adaptable details**, unlike locking every task regardless of new evidence.

### 11.7. Before Sprint Review: Keep Real Increment Transparent

The team checks:

- Which PBIs met DoD and genuinely belong to the Increment.
- Which journeys are usable under applicable conditions.
- Which items are unfinished and why.
- Remaining risks affecting users or operations.
- Data/feedback ready to discuss with stakeholders.

Never "fake a demo" with dummy data to make everything appear finished. When using a safe demo environment, explicitly state **scope and differences** from real user experience.

### 11.8. Sprint Review: Inspect Value and Next Options

Interactive questions:

1. "Can someone perform enrollment and enter the first lesson on a DoD-compliant Increment?"
2. "Which learners are supported, and which scenarios are not yet supported?"
3. "What signals differed from our predictions?"
4. "What operational or business changes shift Product Backlog order?"
5. "Which slice should come next toward the Product Goal?"

Review is not merely the team "defending" output before executives. The Product Owner, Developers, and stakeholders **learn about the product together**; the Product Backlog may be adjusted.

### 11.9. Sprint Retrospective: Improve How We Work

Suppose the Sprint Goal was met, yet integration tests caught mismatches late. Retrospective:

~~~text
OBSERVED:
  2 PBIs waited due to unaligned API contracts.
  Integration tests caught bugs late.

HYPOTHESIS:
  If we clarify contracts and error examples early,
  fewer items will block in Verification.

EXPERIMENT:
  Next Sprint, for authz PBIs:
  - Walk through examples with PO/Developers/test specialist.
  - Run contract checks in CI.
  - Watch work item age and late-caught mismatches.

GUARDRAIL:
  Do not lower DoD; do not skip authorization tests.

REVIEW:
  Evaluate after two Sprints using the same metric definitions.
~~~

**Retrospectives work when actions are tested and re-evaluated**, not when generating a list of 20 unowned pieces of advice.

### 11.10. Every Day of a Sprint Moves Toward the Goal, Not a Mini-Waterfall

<table>
<tr><th>Milestone in Illustrative Two-Week Sprint</th><th>What to Focus On</th><th>What Not to Misunderstand</th></tr>
<tr><td>Day 1</td><td>Planning, defining Sprint Goal and plan enough to start</td><td>Permanently locking every task and coding detail</td></tr>
<tr><td>Days 2–3</td><td>Integrate early slices, test key behaviors</td><td>Build all UI first, API next week</td></tr>
<tr><td>Days 4–5</td><td>Inspect first Increment and dependency risks</td><td>Wait until Sprint end to view an integrated build</td></tr>
<tr><td>Days 6–8</td><td>Clarify/adjust scope per feedback and Sprint Goal</td><td>Accept every new request regardless of the goal</td></tr>
<tr><td>Day 9</td><td>Confirm DoD, prepare suitable interactive evidence</td><td>Run QA for the first time with no time left to fix</td></tr>
<tr><td>Day 10</td><td>Review product results, retrospective on ways of working</td><td>Two completion-rate reporting sessions for management</td></tr>
</table>

**This is not an official day-by-day schedule in the Scrum Guide.** Teams can integrate and build multiple Increments on any day; what matters is both creating value and getting feedback within the Sprint cadence.

## 12. End-to-End Scenario: Choosing Scrum for Enrollment Capability, Kanban for Operational Support

> **All team names, figures, and events in this section are hypothetical examples**, not operational data from a specific company or universal benchmarks.

An online learning platform has two work streams:

**Stream A — Enrollment Product Development:** team with Product Owner, Developers, and Scrum Master; needs to improve course selection, valid payments, and first-lesson entry. Has a directional roadmap, while solutions and priorities require learning from users and integration.

**Stream B — Platform Operational Support:** team serving deployments, monitoring, on-call, and continuous environment requests. Work brings many urgent items with impact-based deadlines and service policies.

Leadership initially demanded **both teams run two-week Sprints** to unify dashboards. Upon diagnosis, the group realized the two streams require **different management mechanisms**.

### 12.1. Current-State Data for Selection, Not Grading People

| Hypothetical Signal | Stream A — Enrollment Product | Stream B — Platform Operations |
|---|---|---|
| Work objective | Fairly clear single Product Goal | Maintain reliability and fulfill diverse service requests |
| Scope choice | PO can order PBIs by value/risk | Most work arrives from incidents or support requests |
| Short-term Increment | Can slice behaviors across UI/API/DB/tests | Small usable changes exist, though rarely forming one unified short goal |
| Uncertainty | Product demand/design needs frequent feedback | Workload and urgency fluctuate daily |
| Stakeholder review | Learners, support, course owners can review tasks | Service consumers care about SLE, reliability, response time |
| Bottlenecks | DoD/integration, ordering, user experience | WIP, on-call, environments, and ticket queues |

Preliminary conclusion: **Scrum is worth testing for Stream A** if DoD-Increment capability is built; **Kanban is worth testing for Stream B** with explicit policies, flow metrics, and service reviews. This choice fits demand, **not a judgment of which team is "more Agile."**

### 12.2. A Product Goal for Stream A

> "Eligible learners can enroll in supported courses, receive accurate permissions, and enter the first lesson with clear status without manual intervention in standard cases."

Outcomes to verify:

- Which enrollment flows met DoD?
- Which learner cohorts actually entered the first lesson?
- Were there payment-status, entitlement, or data bugs?
- Which tasks did learners fail to understand even after technical Done?

Do not automatically treat **more PBIs Done** as final proof the Product Goal succeeded.

### 12.3. Why Stream A Chooses Scrum

1. Has one product with shared users and problems.
2. Needs to target **one meaningful short-term outcome** instead of scattered small tasks.
3. Can produce end-to-end Increments once integration/DoD improve.
4. Stakeholders can give feedback via Sprint Reviews.
5. Product Owner can adapt the Product Backlog based on evidence.
6. Team can use Retrospectives to shrink technical/coordination bottlenecks.

**Conditions still needing improvement:** entitlement contracts and integration environments remain weak. Choosing Scrum does not erase risks; the team treats test/CI capability as part of building Increments.

### 12.4. Why Stream B Rejects a Fake Sprint Goal

Stream B handles production outages, build runner fixes, secret-rotation upgrades, and environment requests. A fixed Sprint Goal like "close 25 tickets" ties to no shared product outcome and turns meaningless whenever a major outage strikes.

Team B can define:

~~~text
SERVICE GOAL:
  Support product teams in deploying safely,
  reducing infrastructure wait times and recovering incidents appropriately.

WORKFLOW:
  Requested -> Ready -> In Progress -> Verification -> Done

POLICIES:
  WIP control per real capacity.
  Expedite handles incidents by severity and owner.
  Blocked shown clearly; stays inside WIP within boundary.
  Done must meet service and security standards.

FEEDBACK:
  Service review and incident learning.
  Regularly inspect SLE/age, lead time, reliability, and outcomes.
~~~

Team B still maintains **long-term goals, regular reviews, engineering quality, and learning loops**. The difference is simply not forcing all work into a Sprint Goal commitment ill-suited to its work nature.

### 12.5. Coordinating Both Streams Without Losing Priority Ownership

The enrollment product needs a new test environment from the platform team. Both teams should clarify:

- What capability do service consumers need and when?
- Can self-service APIs/templates work instead of opening tickets?
- What are safety and access conditions?
- Who decides priority if platform must handle an urgent outage?
- How far can the Product Team reduce dependencies or mock against verified contracts?

Never grant the enrollment Product Owner authority to overwrite platform service backlogs when platform serves multiple independent products. They need **contracts, communication paths, and cross-product prioritization** aligned with organizational accountability.

### 12.6. Stream A's First Sprint

**Proposed Sprint Goal:** "Learners enroll for free and enter the first lesson end-to-end meeting DoD."

The Product Owner and Developers select PBIs after refinement. During the Sprint:

- API and UI integrate continuously slice by slice.
- Permission and data conditions are tested early.
- Work item age surfaces if a PBI blocks on a platform contract.
- The team inspects the real Increment in Sprint Review and learns from learners.
- Retrospective picks one integration-contract improvement.

If some PBIs miss Done at Sprint end, the team reports honestly and excludes them from the Increment. The Sprint Goal is assessed honestly as met or unmet rather than altering criteria at the last minute to polish reports.

### 12.7. Signals After Several Sprints

Example hypothetical data for Stream A:

| Signal | Prior Period | Scrum Trial Period | Reading Conditions |
|---|---:|---:|---|
| PBIs meeting DoD across comparable cycles | 12 | 15 | Same PBI type, DoD, timeframe, and work mix? |
| Median cycle time of Done PBIs | 9 days | 7 days | Are any open items aging badly? |
| Items blocked at period end | 6 | 3 | Was Blocked recorded consistently? |
| Rate of eligible learners entering first lesson | 80% | 84% | Same cohort/denominator/window/event tracking? |
| Severe permission bugs in observed scope | 2 | 0 | User/data volume and detection coverage? |

**Do not conclude** "Scrum increased productivity by exactly 25%" from PBI counts alone or "Scrum raised outcomes by 4 percentage points" amid concurrent changes. You may say **there are signals worth continuing to inspect**, alongside assumptions/limits and the next trial decision.

### 12.8. Signals from Stream B

Kanban must not be judged solely by closed tickets either. Stream B watches:

- Work item age of waiting requests.
- WIP per class of service.
- Throughput per same request type.
- Cycle time to service-standard Done.
- SLE with duration and percentile.
- Reliability/deployment incidents and recovery times from sound data sources.
- Time Product Teams wait for usable environments/tooling.

If platform "closes" requests quickly by flipping status to Resolved before the consumer can use them, dashboards look prettier while **the service worsens**. Like Scrum, Kanban requires **clear Done definitions and value**.

### 12.9. When Might Either Stream Re-Adjust Its Approach?

If Stream B reduces outages and begins building a major platform capability with a clear Product Goal, they might form a Scrum team for that capability development. If Stream A shifts mostly into maintenance and surprise incidents, they must re-evaluate Sprint Goal viability and workflow management.

**Approach selection is a data-informed decision to revisit**, not a permanent department badge.

## 13. Targeted Scrum Pilot: Test the Hypothesis Before Broad Rollout

Adopting Scrum in an organization does not require "switching 20 teams to Sprints at once." Where a product stream has clear boundaries, **trial it within a limited scope**, keep quality and data honest, and evaluate.

### 13.1. State a Hypothesis Before the Pilot

Example:

> "If the enrollment team uses a Product Goal and Sprint Goals to focus on end-to-end slices, alongside stakeholder Sprint Reviews and clear CI/DoD, they will catch wrong assumptions earlier and produce usable Increments more frequently without raising permission risks."

This hypothesis specifies:

- **Problem:** scattered work, late integration and feedback.
- **Change mechanism:** focused goals, inspection cadence, integration quality.
- **Expected outcome:** earlier feedback and usable Increments.
- **Guardrails:** do not worsen security, permissions, or data correctness.

Do not write:

> "If the team uses Scrum, velocity will rise 30%."

Velocity is an internal relative sizing unit; it proves neither productivity nor outcomes, and invites gaming if tied to KPIs.

### 13.2. Select Pilot Scope

A useful scope typically has:

1. **Clear product boundary**, without waiting for company-wide restructuring.
2. Product Owner able to manage the Product Backlog in scope.
3. Scrum Team capable of creating Increments or planning capability growth inside the pilot.
4. Stakeholders/users able to provide real feedback.
5. Risks and dependencies visible enough to manage responsibly.
6. Never treating real users as unprotected safety guinea pigs.

If a pilot picks only one superstar team with dedicated specialists and zero dependencies, results may **fail to scale** elsewhere. Document special conditions from the start.

### 13.3. Prepare Product Backlog and DoD Before Sprint 1

You do not need detailed refinement of the entire product. You need enough for:

- Product Goal guiding choices.
- Initial PBIs in valuable slices.
- Key error/boundary cases clarified.
- DoD and integration conditions trustworthy enough to call Increments Done.
- Early dependencies like sandboxes, test data, and permissions identified.

**Do not wait for perfect information before starting a Sprint**; Scrum supports learning by doing. Yet do not launch with zero Product Goal, zero prioritization authority, and zero definition of Done, expecting Sprint Review to fix everything.

### 13.4. Trial Window and Evaluation Points

A sample window might be **three to six Sprints**, depending on Sprint length, work type, and feedback speed. This is **not a Scrum rule**; merely a suggestion to avoid concluding from one abnormal Sprint.

Evaluate:

- **After each Sprint:** which Increments were created, what Review taught us, what Retro chose, is the Sprint Goal still relevant?
- **After several Sprints:** did the mechanisms improve focus and feedback latency?
- **After the trial period:** keep/adjust this way of working or try another approach for this stream?

Never promise an improvement percentage before baseline data warrants it.

### 13.5. Five Non-Negotiable Conditions During a Pilot

| Condition | Why It Matters | Sign It Was Violated |
|---|---|---|
| **Empowered Product Owner** | One meaningful Product Backlog order | Managers assign individual tasks straight into Sprints |
| **Focused Sprint Goal** | Team knows what to protect and what to negotiate | Sprint Goal is "close N tickets" |
| **DoD and usable Increment** | Inspection rests on product truth | Code Complete reported Done; tests pushed to next Sprint |
| **Events drive inspection/adaptation** | Regular learning loop | Review reads slides; Retro trials zero improvements |
| **Honest data and guardrails** | Never game metrics by creating risk | Hiding blocked items; underreporting permission bugs |

If these conditions are absent during the pilot, **report implementation condition gaps** instead of claiming "Scrum was tried and failed."

### 13.6. Illustrative Pilot Plan Table

| Phase | Action | Completion Evidence |
|---|---|---|
| **Preparation** | Define Product Goal, PO, DoD, small PBIs, flow baseline | Product boundary and decisions documented |
| **Sprint 1** | Create first usable Increment within scope | DoD evidence and Review learnings |
| **Sprint 2** | Focus on fixing Sprint 1 blockers | Mismatches/blocks resolved earlier if data supports |
| **Sprint 3** | Product feedback adjusts backlog | Evidence-backed value decision |
| **Sprint 4+ if needed** | Observe sustainability, tech debt, and workload | Multi-cycle data and open risks |
| **Evaluation** | Decide to keep, fix conditions, or switch approach | Report with limits, owner, and next step |

Sprint 1 need not complete every selected PBI. What matters is **not hiding truth, holding quality, and learning root causes**.

### 13.7. Concurrent Changes Can Distort Conclusions

During a pilot, an organization might also:

- Change team size or add a specialist.
- Upgrade CI/test environments.
- Shift from hard payment integrations to easy UI bugs.
- Change PBI slicing.
- Raise the Definition of Done.
- Fix analytics tracking.
- Run a marketing campaign shifting learner demographics.

If cycle time or outcomes change, **you cannot credit Scrum alone**. Log concurrent changes and analyze alongside work type, DoD, and workflow/cohort boundaries where possible.

### 13.8. What If the Pilot Shows No Improvement?

A pilot may fail to show clear gains. Avoid knee-jerk conclusions:

- "People aren't Agile yet; force more Scrum training."
- "Scrum never works."
- "Just make Sprints longer."

Instead, distinguish:

1. **Were Scrum conditions missing?** Powerless PO, missing DoD, no Increments.
2. **Was it misapplied?** Review skipped inspection; Daily was status reporting.
3. **Right execution, wrong problem fit?** Service needs continuous flow, not Sprint Goals.
4. **Engineering and dependencies limiting?** CI, code coupling, environments, or partners.
5. **Flawed evaluation data?** Item units, windows, quality, or work mix shifted.

Final conclusions must match **observed causes**, neither defending a framework for prestige nor discarding it after one tough Sprint.

## 14. Measuring Scrum by Value Mechanisms, Not Ceremony Compliance

A team can hold every event on time and still deliver zero usable Increments. Therefore **meeting attendance is not Scrum's ultimate measure**.

### 14.1. Four Groups of Evidence

| Evidence Group | Question | Example Signals | Limitations |
|---|---|---|---|
| **Goals and product choices** | Does Sprint Goal focus on value? | Selected PBIs serve the goal; Product Backlog shifts after feedback | "Sprint Goal attainment rate" can be gamed with trivial goals |
| **Increment and quality** | Is usable DoD-compliant software delivered? | Integrated Increments, contract tests, incidents, reliability | Test counts or passing builds do not prove user value |
| **Flow and finishing** | How smoothly does work hit Done? | WIP, throughput, work item age, cycle time, SLE if used | Work types and Done must share consistent definitions |
| **User outcomes and learning** | Are users achieving better outcomes? | Valid enrollments, first-lesson entry, support feedback | Cohorts, denominators, seasonality, and confounders affect numbers |

Never collapse four groups into **"Scrum score = 87/100"** for bonuses or penalties. A severe permission leak cannot be "offset" by higher velocity.

### 14.2. Sprint Goal Completion Rate Is Not a Management KPI

Teams can track Sprint Goals met/missed to **improve goal selection**. Yet if management sets a KPI "100% of Sprint Goals must be met," teams are incentivized to:

- Set vague or trivially easy goals.
- Lower DoD at Sprint end.
- Hide blockers/risks.
- Avoid valuable yet uncertain product experiments.
- Rewrite the goal at Sprint end to "match numbers."

Inspect **whether goals were meaningful, Increments were real, and what the team learned**, watching trends over multiple Sprints.

### 14.3. Velocity Supports Internal Forecasting, Not Cross-Team Productivity Comparison

Suppose:

- Scrum Team A hits 45 story points/Sprint.
- Scrum Team B hits 25 story points/Sprint.

Story points are team-calibrated relative estimates; no universal scale proves A is "80% more productive." Even within one team, changing sizing scales or PBI slicing changes velocity without changing value or quality.

If using velocity, limit it to **forecasting work volume for that same team using stable history**, never for rewards/punishments or individual comparison.

### 14.4. Four Kanban Flow Metrics Illuminate Progress

In a Scrum Team with a defined Definition of Workflow:

| Metric | Basic Definition | Retrospective Question |
|---|---|---|
| **Work in Progress (WIP)** | Items Started and not yet Finished in the workflow | Is the team starting too many things at once? |
| **Throughput** | Items Finished in a time period | Do Done items share the same unit/DoD? |
| **Work Item Age** | Time an open item has spent in the workflow | Which blocked items are aging and need help finishing? |
| **Cycle Time** | Elapsed time from Started to Finished of completed items | Which wait steps inflate duration? |

With **SLE** (Service Level Expectation), state duration and percentile from sound data/assumptions—for example "85% of type-X PBIs finish within 12 calendar days" if grounded. An SLE does not turn every PBI into an ironclad promise.

### 14.5. Work Item Age Example Preventing False Done Conclusions

This Sprint has five Done PBIs with cycle times **2, 3, 4, 5, 6 days** (median 4 days), while three unfinished PBIs carry work item ages of **12, 17, and 22 days**.

Do not write:

> "Everything now takes just four days; Scrum solved the bottleneck."

A grounded conclusion:

> "Median cycle time across five Done PBIs is four days. Three open PBIs sit at ages 12, 17, and 22 days; investigate dependencies/blockers and DoD criteria. One Sprint's data cannot establish a trend."

Looking only at Done items introduces **survivorship bias** and hides hard items.

### 14.6. Metric Contracts Make Data Trustworthy

Example `CycleTime.PBI.v1`:

~~~text
METRIC:
  Cycle Time of Product Backlog Items

POPULATION:
  PBIs/bugs defined in workflow; excludes subtasks.

START:
  First time item is pulled into In Progress.

DONE:
  Item genuinely meets product DoD within observation phase.

WINDOW:
  Calendar days; timezone and data cutoff published.

REOPEN:
  Define rework policy and final Done.

EXCLUSIONS:
  Canceled / duplicate per consistent rule.

CHECK:
  Missing, negative timestamps, repeated Done events.

CONTEXT:
  Work type, granularity, workflow version, dependency complexity.
~~~

Before–after dashboards are invalid if week one defined Done as "code merged" and week two defined Done as "meets DoD." **Never splice numbers sharing the same label yet differing in meaning** to claim Scrum improved things.

### 14.7. Quality and Outcomes Are Guardrails

When choosing Scrum, do not ask only:

> "How many PBIs hit Done each Sprint?"

Also ask:

- Did those PBIs meet the Definition of Done?
- Did post-release incidents rise, and at what severity?
- Can users complete tasks with accurate permissions?
- Were key tests disabled to keep pipelines green?
- Can the team sustain frequent change without burnout?
- Are affected error-hitting users counted in metrics?

Examples:

| Good-Looking Signal | Missing Question |
|---|---|
| PBI throughput rose 20% | Same work type, granularity, DoD, and quality? |
| CI runs in 4 min instead of 10 min | Were critical risk-guarding tests removed? |
| Enrollment conversion rose | Same cohort, denominator, window, free/paid mix? |
| Fewer production bugs | Did monitoring, traffic, or logging change? |
| Sprint Goals always met | Were goals meaningful or definitions lowered? |

### 14.8. Do Not Prove Causality from Before–After Alone

If post-pilot Scrum cycle time drops, inspect:

- Was CI upgraded during the same period?
- Did Developer headcount or seniority change?
- Did work mix shift from complex integrations to small UI bugs?
- Did the Product Owner gain authority?
- Were PBIs sliced vertically better?
- Did an external partner fix its outages?

You may conclude "after several pilot changes, flow showed improvement signs within measured bounds"; **do not attribute everything to Scrum** without ruling out alternative explanations.

### 14.9. Review Feedback Beats a Single Chart

In Sprint Review, a learner tests:

1. Pick a course.
2. Complete valid enrollment.
3. Receive proper permissions.
4. Enter first lesson.

That feedback adds value beyond a "13 story points Done" chart. Combining **behavioral observation and quantitative data** helps the Product Owner decide next steps. Still, testing two people does not prove population success rates; respect sample limits.

## 15. Tough Decisions When Using Scrum in Real Organizations

Reasons for choosing Scrum face pressure in real situations. Below is how to separate **what to protect, what to negotiate, and what organizationally must change**.

### 15.1. Stakeholder Injects a New Request Mid-Sprint

**Situation:** Marketing wants a promo banner immediately while the Sprint Goal focuses on fixing study-permission flows.

**Do not:** have the Product Owner accept everything and force tasks into the Sprint Backlog as mandatory quotas, stripping Developers of plan adaptability.

**How to handle:** clarify value/urgency; the Product Owner manages the Product Backlog. If non-urgent, order it for future consideration. If genuinely justified, the Scrum Team discusses Sprint Goal and scope impact; **never lower DoD to cram extra work in**.

### 15.2. Severe Production Incident

**Situation:** broken authorization exposes other learners' orders mid-Sprint.

**Do not:** refuse to fix it because "it isn't in the Sprint Backlog," or drop controls to meet a deadline.

**How to handle:** mitigate harm per incident/security process, keep Sprint Goal impact visible, and adapt plans within Scrum Team authority. If urgent interruptions recur constantly, review capacity, routing, and whether another approach fits better.

### 15.3. Unready API Dependency

**Situation:** a PBI needs a payment sandbox the vendor has not provisioned; the Sprint Goal demands live transactions.

**Do not:** treat a mock returning SUCCESS as real integration proof or commit based on uncontrollable partner promises.

**How to handle:** clarify early in refinement, use contract/spike tests where fit, pick a DoD-achievable slice without overclaiming evidence, and renegotiate scope with the Product Owner. If dependencies render Sprint Goals unrealistic, improve goal selection.

### 15.4. QA Demands a Separate "Testing Sprint"

**Situation:** Developers write code in Sprint A, testers verify in Sprint B, release happens in Sprint C.

**Do not:** call Code-Complete PBIs in Sprint A a DoD-compliant Increment while promising to test later.

**How to handle:** fix slicing and capability: involve testers early, build automated tests, environments, contracts, and integration into work toward DoD. If an external audit cannot finish inside a Sprint, distinguish **usable scoped Increments** from extra release gates, without misreporting Done.

### 15.5. Product Owner Demands Promising Every Selected PBI

**Situation:** the team selects seven PBIs in Planning; mid-Sprint two prove harder than expected.

**Do not:** keep all seven by skipping tests or forcing prolonged overtime to meet "100% scope commitment."

**How to handle:** Developers update plans, clarify/negotiate scope with the Product Owner, and preserve the Sprint Goal and DoD. **The Sprint Backlog's formal commitment is the Sprint Goal**, not a rigid guarantee that every initial volume forecast is certain.

### 15.6. Vague Sprint Goal

**Situation:** Sprint Goal = "improve platform."

**Do not:** mark it met simply because any random task closed.

**How to handle:** specify a verifiable outcome—for instance "eligible learners enroll in free courses and enter lesson one via a DoD-compliant Increment"—or a concrete technical capability tied to the Product Goal.

### 15.7. Overly Ambitious Sprint Goal

**Situation:** the team wants to swap payment providers, redesign permissions, migrate databases, and launch a new mobile app in two weeks.

**Do not:** call this "Agile ambition" and pretend plans are certain.

**How to handle:** pick one verifiable value step, slice risks by priority, run discovery/spikes if needed, and log unproven assumptions. A Sprint Goal should stay focused enough for Developers to collaborate around a meaningful target.

### 15.8. A Sprint Delivers Only a Prototype

**Situation:** the team built a mock UI with fake data, no API integration, and unmet DoD.

**Do not:** call that mock a DoD-compliant product Increment. It is **discovery/design** evidence useful for demand learning, yet distinct from usable software.

**How to handle:** label evidence honestly. If Scrum is used for product development, build capability for usable Increments; if current work is pure research, pick appropriate discovery loops rather than labeling every experiment "Done."

### 15.9. Sprint Review Has Only Managers and Slides

**Situation:** attendees watch 30 velocity slides with zero Increments or Product Backlog adaptation.

**Do not:** judge the Review successful merely because it ran on schedule.

**How to handle:** bring real product results and feedback, invite relevant stakeholders, and discuss Product Goal progress and adaptation. Review is not a one-way closed presentation.

### 15.10. Daily Scrum Turns into Roll Call

**Situation:** each Developer reports minute-by-minute tasks so managers can track utilization.

**Do not:** turn Daily into individual micromanagement. It fails to examine Sprint Goal progress or blockers.

**How to handle:** Developers inspect their plan, surface Sprint Goal impediments, and coordinate adjustments; deep technical topics move right after Daily with the right people.

### 15.11. Leadership Compares Velocity Across Two Scrum Teams

**Situation:** one team hits 40 points, another 20; management concludes the first team works twice as fast.

**Do not:** compare points across distinct internal estimation scales, work mixes, and DoDs.

**How to handle:** use team-local history for forecasting when helpful; evaluate Increments, quality, outcomes, flow, and dependencies rather than ranking teams by story points.

### 15.12. Team Starts Many PBIs So "Nobody Is Idle"

**Situation:** mid-Sprint there are 14 PBIs In Progress and zero completed.

**Do not:** open even more work just to keep everyone busy.

**How to handle:** watch WIP/age, focus on finishing items near Done, clear blockers, swarm/pair where useful, and clarify capacity allocation. Local busyness never equals good flow.

### 15.13. Sprint End Date Extended Because Work Was Unfinished

**Situation:** whenever goals slip, management extends the Sprint by a week to report "all delivered."

**Do not:** stretch Sprint calendars ad hoc when claiming fixed-length Scrum Sprints.

**How to handle:** keep the Sprint cadence fixed, keep Done and unfinished work transparent, inspect causes, and adapt Sprint Planning/Backlog; never blur data by shifting timeboxes post hoc.

### 15.14. Scrum Master Becomes Task Approver

**Situation:** every Developer must ask the Scrum Master before reordering technical tasks.

**Do not:** turn accountability for Scrum effectiveness into Sprint Backlog micromanagement.

**How to handle:** Developers self-manage plans within the Sprint; the Scrum Master supports improvement and impediment removal. The Product Owner owns value/backlog; quality guardrails follow professional standards and applicable policies.

### 15.15. Company Renames Kanban as Scrum for a Contract

**Situation:** an operations team still pulls tickets continuously by SLA with zero Sprint Goals or product Increments, yet client reports read "Scrum Sprints."

**Do not:** mislabel processes to project fake maturity.

**How to handle:** describe real methods and evidence on service flow/quality; if clients want regular reviews, schedule purposeful reviews without pretending the entire workflow is Scrum.

## 16. Boundary Cases Requiring Clear Decisions When Choosing Scrum

In organizations with many teams and work types, **choosing Scrum for one product team** does not mean the entire company must operate identically. The boundary cases below often cause confusion leading to superficial Scrum.

### 16.1. Multiple Scrum Teams on One Product

When a Scrum Team grows too large, the 2020 Scrum Guide recommends organizing into **multiple cohesive Scrum Teams focused on the same product**. Teams sharing a product must share:

- **One Product Goal.**
- **One Product Backlog.**
- **One Product Owner.**
- **One Definition of Done.**

Increments must integrate and be usable. That differs from UI, API, and QA each having separate POs, backlogs, and DoDs and trying to "stitch results" at month end.

However, the Scrum Guide **does not require every Scrum Team to share an identical Sprint Goal**. Each team crafts a Sprint Goal fitting its Sprint Backlog while advancing the shared Product Goal without conflicting Increments.

### 16.2. Scrum of Scrums Does Not Replace a Product Owner or DoD

An organization may hold a Scrum of Scrums or cross-team sync to surface dependencies. This is **not a mandatory Scrum Guide event** and will not fix:

- Two Product Owners giving conflicting priorities for one product.
- Nobody owning API contracts.
- Unintegrated CI.
- Mismatched DoDs pushing testing to period end.

A useful sync addresses **what blocks the Increment, who helps unblock, which decision is needed now, and verification conditions**, rather than reciting "Team A 70%, Team B 80%."

### 16.3. Multiple Independent Products with Dependencies

Examples:

- **Learner product:** enrollment and studying.
- **Content management product:** authoring and course publishing.
- **Developer Platform:** deployment and monitoring for teams.

Each product has its own users, goals, and prioritization rights. If they are **truly independent products**, do not cram everything into one giant Product Backlog just to "Scrum everything."

Establish API/data contracts, service levels, release rights, versioning, and dependency escalation paths. If the platform serves multiple products, the learner-product Product Owner cannot unilaterally dictate platform backlog order.

### 16.4. One Team Handling Two Products

A small team may be asked to improve two products with separate users and needs. Weigh:

- Are there clear capacity and ordering rights for both?
- Can the team **focus on one Product Goal** within its chosen Scrum scope?
- Do demands from both products constantly collide over Sprint Goals?
- Can authority, capacity, or team boundaries be reorganized?

Without answers, cramming everything into a vague Sprint Goal hides conflicts. Clarify service boundaries/priorities or accountability structures before choosing Scrum.

### 16.5. Fixed-Date Contracts Where Scope Can Adapt

A product must be ready for a fixed-date term start. Scrum helps **inspect and adapt scope** across Sprints:

- Product Goal anchors vital outcomes.
- PBIs ordered by value/risk.
- Usable Increment after each Sprint.
- Forecasts include uncertainty and quality criteria.
- Priority scope decisions as the date approaches.

Never promise **fixed date + all fixed features + unchanged quality + fixed resources** as if Scrum erases uncertainty.

If scope is non-negotiable, evaluate **feasibility, risks, capacity, and contractual controls** explicitly; Scrum cannot turn unrealistic commitments into reality.

### 16.6. Deadlines and Sprint Timeboxes Are Two Different Constraints

A **business deadline** is when a capability must exist by obligation. A **Sprint** is a cycle to build Increments and learn in Scrum. A deadline might fall mid-Sprint, after several Sprints, or before an external audit.

Teams must not assume "every Sprint end equals a scheduled release" or "the deadline is at quarter end so Sprints must last three months." Design Increment, release, and verification strategies matching both constraints.

### 16.7. When the Product Goal Is Not Clear Enough

Some product teams do not yet know which problem is worth solving; immediately loading internal feature requests turns Sprint Goals into output tracking.

Improvements:

1. Clarify target users and valuable opportunities.
2. Pick high-risk hypotheses.
3. Run discovery for evidence.
4. Shape a Product Goal clear enough to select Increments.
5. If using Scrum, tie discovery to delivery and DoD; do not call every prototype an Increment.

Never treat the Product Goal as a write-once forgotten document. It must guide **what to do first and why**.

### 16.8. Team Tries Scrum While Backlog Is Controlled Externally

A vendor team receives a fixed scope list from a client where any change requires approval. The team can organize Sprints to deliver small parts, yet **Product Owner accountability and Product Backlog authority** must be settled within the client relationship.

Negotiate:

- A Product Owner with real authority.
- Outcome review checkpoints and scope-change workflows.
- Contractual/quality guardrails and vendor duties.
- Developers' self-management over implementation.
- Conditional risk/forecast reporting.

If Scrum conditions cannot exist, honestly describing a batched development and review cadence beats calling every meeting "Sprint" and pretending it is Scrum.

### 16.9. Value Measurement Arrives Slower Than Sprint Cadence

Outcomes like **full-course completion rate** can take weeks post-enrollment; one two-week Sprint lacks data for final results.

Scrum can still fit if the team:

- Produces usable Increments every Sprint.
- Watches suitable leading indicators and qualitative evidence.
- Follows cohorts long enough for delayed outcomes.
- Never fabricates "conversion rose" from demos alone.

**Short inspection cadences do not mean every outcome is instantly measurable.** Separate Increment evidence, early behavioral signals, and long-term outcomes.

### 16.10. Changing Approaches Without Blaming the Framework

After several cycles, a team may discover:

- Urgent requests consume most time, making Sprint Goals unviable.
- The Product Goal shifted into a continuous service.
- Organizational dependencies cannot resolve inside Scrum Team bounds.
- A pull workflow with service policies delivers better responsiveness.

The team may switch from Scrum to Kanban or blend suitable practices, **keeping what already works**: clear value ownership, feedback, DoD/quality, engineering rigor, reviews, and improvement. Never smear Scrum to justify pivoting.

## 17. Templates for Scrum Decisions and Implementation

The templates below are **suggested practical aids**, not extra official Scrum Guide artifacts. When choosing Scrum, Product Backlog, Sprint Backlog, and Increment with their commitments remain the framework's artifacts/commitments; templates simply clarify conditions and capture evidence.

### 17.1. Approach Selection Canvas

~~~text
PRODUCT / SERVICE BOUNDARY:
  [Value for whom, which boundary?]

PROBLEM TO SOLVE:
  [Lost focus? slow feedback? WIP? DoD? incidents?]

PRIMARY WORK NATURE:
  [Product development / service maintenance / mixed]

GOAL TO PURSUE:
  [Product Goal / service outcome]

INSPECT / ADAPT OPPORTUNITIES:
  [Who inspects results, when, what decisions?]

INCREMENT / DEFINITION OF DONE:
  [Can usable software be built at what quality standard?]

DECISION RIGHTS:
  [Product Owner, Developers, service owners, guardrail roles]

DEPENDENCIES / CAPACITY:
  [Capacity, WIP, vendors, QA, platform]

METHOD EXPERIMENT:
  [Scrum / Kanban / complementary practices and why]

SUCCESS SIGNALS:
  [Goal focus, Increment, quality, flow, outcome]

MISFIT SIGNALS:
  [Goals repeatedly obsolete, fake Done, long waits, uncertainty...]

DECISION:
  [Adopt, fix conditions, try another way]

REVIEW MILESTONE:
  [After several cycles or a meaningful event]
~~~

### 17.2. Product Goal Card

~~~text
PRODUCT:
  [Users / customers / stakeholders]

PRODUCT GOAL:
  [Valuable future state]

UNCERTAINTIES TO LEARN:
  [Users, business rules, engineering, dependencies]

GUARDRAILS:
  [Security, privacy, accessibility, reliability, DoD]

PROGRESS SIGNALS:
  [Increments, feedback, defined outcomes]

BACKLOG CONNECTION:
  [PBIs/work types currently ordered]

REVIEW TRIGGER:
  [New feedback, Product Goal achieved or abandoned]
~~~

### 17.3. Sprint Goal Test

Before starting a Sprint, the team can test:

~~~text
SPRINT GOAL:
  [One meaningful objective for the Sprint]

WHY IT IS VALUABLE:
  [Advances Product Goal / reduces risk]

VERIFIABLE:
  [Behavior/rule/capability expected]

INCREMENT / DOD:
  [Usable software and quality conditions]

WHAT THE TEAM CAN ADAPT:
  [Technical approach, clarified PBI scope]

WHAT IS NON-NEGOTIABLE:
  [DoD, security, correctness]

DEPENDENCIES:
  [APIs, vendors, environments, decisions]

IF UNMET:
  [Report truth, inspect and adapt]
~~~

If "why it is valuable" says only "to hit velocity" or "verifiable" says only "dragged 20 tickets to Done," revise the Sprint Goal.

### 17.4. Sprint Review Evidence Sheet

~~~text
PRODUCT GOAL CONTEXT:
  [Long-term outcome]

SPRINT GOAL:
  [Short-term objective]

INCREMENTS MEETING DOD:
  [PBIs/capabilities and build evidence]

UNFINISHED SCOPE:
  [Parts missing DoD, reasons, risks]

REAL FEEDBACK:
  [What did users/stakeholders observe?]

CHALLENGED ASSUMPTIONS:
  [What differed from predictions?]

ENVIRONMENT CHANGES:
  [Partners, regulations, engineering, data]

PRODUCT BACKLOG DECISIONS:
  [Next priorities owned by whom?]

GUARDRAILS:
  [Quality, security, release considerations]
~~~

This sheet does not turn Sprint Review into bureaucratic line-by-line reporting. It simply guards against **Reviews lacking Increment evidence or producing zero adaptation**.

### 17.5. Retrospective Experiment Card

~~~text
OBSERVED PROBLEM:
  [Blocked items, late tests, queues, handoffs...]

EVIDENCE:
  [Item history, DoD, observations, incidents]

HYPOTHESIS:
  [If we change mechanism X, we expect signal Y]

SMALL EXPERIMENT:
  [In what scope, who helps, when?]

METRIC DEFINITIONS:
  [Start/Done, work type, window, data quality]

GUARDRAILS:
  [Never lower DoD, never hide bugs]

POSSIBLE OTHER CAUSES:
  [Work mix, capacity, CI, vendors...]

REVIEW:
  [Keep, adjust, stop, expand]
~~~

### 17.6. Decision Record When Choosing Scrum Over Kanban

~~~text
DECISION:
  Trial Scrum for the enrollment product team;
  use Kanban for the platform support stream.

RATIONALE:
  Product team needs Product Goal + Sprint Goal +
  Increments + inspection cadence.
  Support team has continuous arrivals and needs flow policies.

CONDITIONS:
  PO ordering authority, DoD, CI, user feedback,
  WIP policies, and other risk controls.

EXPERIMENT:
  Product team across several Sprints with evidence;
  Support team managing WIP/SLE and service reviews.

MEASUREMENT:
  Product outcomes/Increments/quality/flow;
  Support service outcomes/quality/WIP/age/cycle time.

DO NOT CONCLUDE:
  Do not use story points to compare the two teams.

REVIEW TRIGGER:
  Work shape changes, DoD fails to hold,
  or meaningful signals fail to improve.
~~~

### 17.7. Honest Progress Update Template

**Poor update:**

> "We are 100% Scrumified, hit 42 velocity points, and held all four events."

**More useful update:**

> "The team is piloting Scrum to focus on the self-service enrollment Product Goal. In the latest Sprint, the free-enrollment flow Increment met DoD; the paid flow missed DoD because partner contracts remain unverified. Sprint Review showed PENDING statuses still confuse learners. The Product Owner prioritized clarifying states and permission rules; the team is adding contract tests in CI to reduce late bug detection. Outcome data lacks a wide enough window to judge whole-product effectiveness yet."

The second update tells leadership **what value exists, what risks remain open, and what decisions need support**.

## 18. 90-Minute Workshop: Choosing Scrum by Goals and Inspection Cadence, Not Preference

This workshop is **a suggested learning activity**, not a Scrum event or prerequisite to using Scrum. Run it with the Product Owner, Developers, Scrum Master or facilitator, quality/ops leads, and relevant stakeholders.

### 18.1. Scenario Prompt

A company has two teams:

**Product Team A — Course Enrollment:**

- Has a draft Product Goal not yet validated with learners.
- Backlog has 30 requests, mostly disconnected UI/API pieces.
- Can complete small behaviors within one to two weeks if environments stay stable.
- Stakeholders are willing to review the product every two weeks.
- Study permissions frequently fail during integration.

**Service Team B — Platform Support:**

- Handles build runner outages, environment requests, and continuous deployment support.
- Urgent requests arrive unpredictably.
- Primary users are product teams.
- Team can measure wait times, service quality, and WIP.
- Some new capabilities need development on a separate roadmap.

Leadership wants **both teams running two-week Scrum Sprints and reporting velocity** for easy comparison.

**Learner task:** propose an approach for each team, stating hypotheses, prerequisites, and evaluation evidence. Proposing "Scrum for A, Kanban for B" **passes only if reasoned**; alternative choices may be valid if assumptions and constraints are argued consistently.

### 18.2. Workshop Phases

| Time | Activity | Output |
|---|---|---|
| **0–10 min** | State user/service problems and how value is created | Product/service boundaries |
| **10–25 min** | Apply the seven diagnostic questions | Conditions and uncertainty table |
| **25–40 min** | Select approach, justify by mechanism | Decision record |
| **40–55 min** | For Scrum team: draft Product Goal, Sprint Goal, DoD, feasible Increment | Meaningful Sprint structure |
| **55–65 min** | For flow team: define workflow, WIP/age/expedite | Illustrative service policies |
| **65–75 min** | Pick metrics and guardrails; critique gaming risks | Balanced scorecard |
| **75–85 min** | Design pilot and review triggers | Hypothesis, owner, timing |
| **85–90 min** | Share unknowns and missing conditions | Conclusions with explicit limits |

### 18.3. Twist Cards

**Card A — Powerless Product Owner:** the marketing manager can assign work straight to Team A Developers mid-Sprint.

Ask the group: can the Sprint Goal still be protected? What decision rights must change before/during the pilot?

**Card B — Changed DoD:** previously Done meant Code Complete; starting this week Done requires integration/security checks.

Ask the group: how do you compare before–after cycle time/throughput without drawing false conclusions?

**Card C — Critical Platform Outage:** Team B gets an incident blocking company-wide deployments.

Ask the group: what are expedite policies and response duties? Should a fixed Sprint Goal be kept if the team is fundamentally an incident service?

**Card D — Missing Entitlement Contract:** Team A's UI is Done, yet the Learning API misinterprets PENDING status.

Ask the group: is there a DoD-compliant Increment? What technical and coordination capabilities are needed?

**Card E — Delayed Outcomes:** learners take 24 hours post-enrollment to enter lessons; reports close at end of day immediately.

Ask the group: how do you avoid counting immature cohorts as failures?

**Card F — Fixed Deadline:** the school must open enrollment before term start, yet two payment methods remain unverified.

Ask the group: how can Sprint-by-Sprint inspection and scope negotiation protect DoD and the deadline?

### 18.4. Evaluation Rubric

| Criterion | Needs Work | Meets Expectations | Strong |
|---|---|---|---|
| **Diagnosis** | Picked because popular/familiar | States goals, work types, and conditions | Includes flow data, authority, dependencies, and risks |
| **Scrum understanding** | Only describes Sprint/Daily | Includes PO, Product Goal, Sprint Goal, DoD, Review | Distinguishes artifacts, commitments, releases, inspection |
| **Kanban understanding** | Only draws columns | Includes workflow, WIP, and policies | Includes age, cycle time, SLE, and quality |
| **Increment** | Mock demos called Done | Usable slices meeting DoD | Verifies risks, CI, and user feedback |
| **Authority & dependencies** | "Everyone owns everything" | Clear decision-makers and owners | Separates products, services, and guardrails |
| **Metrics** | Only compares velocity/ticket counts | Includes flow and outcomes | Metric contracts, cohorts, quality, uncertainty |
| **Pilot** | Instant company-wide rollout | Small experiment with review | Keep/adjust/stop criteria, scaling limits |

**The best output is not the most Scrum jargon**, but an actionable decision matching the product/service with clear review evidence.

### 18.5. Closing Workshop Pitch Template

> "We chose to trial **[Scrum/Kanban/alternative]** for **[product/service boundary]** because the core problem is **[scattered goals / continuous flow / integration quality]**. The expected mechanism is **[Sprint Goal and Review / WIP–pull–feedback / CI and tests]**. Missing conditions are **[authority, DoD, environments, contracts]**. Over **[several Sprints / flow periods]**, we will inspect **[Increments, quality, work item age, outcomes]** using **[metric definitions and guardrails]**, then decide to keep or adjust based on results."

This pitch helps leadership support **the right constraints**, rather than demanding every team reach "100% compliance with one framework."

## 19. Practice Exercises

### Exercise A — Identifying Why Scrum Fits

A learning-app team has an empowered Product Owner, a clear Product Goal, and capability to build usable slices every one to two weeks. Learners and course owners are ready to inspect results regularly.

**Task:** state at least three reasons Scrum is worth considering and two non-negotiable conditions.

<details>
<summary>Suggested Answer</summary>

Scrum fits because the team needs shared focus (Product Goal/Sprint Goal), can produce small Increments, stakeholders can inspect and adapt regularly, and the PO can adjust the Product Backlog on feedback. Keep a self-managing/cross-functional Scrum Team in real scope and a Definition of Done producing usable Increments; hold meaningful Scrum events. Simply running Daily meetings is not enough.

</details>

### Exercise B — Should an Incident Stream Force a Sprint Goal?

An operations team continuously receives incidents of varying severity. 70% of work in one period consists of urgent requests; there is no stable short-term product goal.

**Task:** propose an approach and one thing that might shift the decision later.

<details>
<summary>Suggested Answer</summary>

Kanban with Definition of Workflow, WIP policies, classes of service/expedite, work item age, throughput, cycle time, and service reviews may fit better because the primary service handles continuous arrivals. The 70% figure is contextual, not a universal cutoff. If the team later gains dedicated capacity to build a platform product with a Product Goal, Increments, and regular stakeholder reviews, Scrum may be worth testing for that development scope. Quality/reliability guardrails remain required.

</details>

### Exercise C — Product Goal and Sprint Goal

A team writes:

~~~text
Product Goal: 30 APIs and 12 screens
Sprint Goal: Complete 50 story points
~~~

**Task:** rewrite as verifiable value-oriented goals for the learning platform.

<details>
<summary>Suggested Answer</summary>

Example Product Goal: "Eligible learners self-enroll and enter their first lesson with proper permissions across supported flows." Sprint Goal: "An eligible learner enrolls in a free course and enters the first lesson via an integrated Increment meeting DoD." A team offering only paid courses should pick a valid paid slice instead of a contrived free flow. Outcome, correctness, cohort, and DoD signals must be defined properly; points are not a goal.

</details>

### Exercise D — What Is the Commitment of the Sprint Backlog?

In Sprint Planning, Developers select six PBIs with Sprint Goal "Learners see reliable order statuses." Two PBIs later prove larger than expected.

**Task:** can the team clarify/negotiate scope? What must be protected?

<details>
<summary>Suggested Answer</summary>

The Sprint Goal is **the commitment of the Sprint Backlog**. As more is learned, scope can be clarified and renegotiated with the Product Owner while Developers adapt the plan toward the Sprint Goal. Do not make changes endangering the goal or lowering quality. Do not pretend every selected PBI is an unbreakable contract, nor casually abandon the goal or mark unfinished items Done.

</details>

### Exercise E — Distinguishing Sprint Review from Release

An Increment meets DoD on day six of a two-week Sprint. Product Owner and Developers can release safely. A manager insists on waiting for Sprint Review on day ten because "Scrum only releases after Review."

**Task:** explain Scrum's actual rule and what still needs checking.

<details>
<summary>Suggested Answer</summary>

The Scrum Guide does not treat Sprint Review as a release gate. An Increment meeting DoD can be delivered before Sprint end; multiple Increments can occur within one Sprint. However, releasing still follows policies, legal, security, operations, and applicable approval rights. Done, released, and observed user outcomes are three distinct milestones. Meeting DoD does not automatically mean deploying to all users.

</details>

### Exercise F — Timeboxes in Scrum

A team runs two-week Sprints. Someone claims the Scrum Guide mandates a four-hour Sprint Review and Daily Scrum must be status reporting to the Scrum Master.

**Task:** correct both claims.

<details>
<summary>Suggested Answer</summary>

The Daily Scrum is a **15-minute event for Developers** to inspect progress toward the Sprint Goal and adapt the Sprint Backlog—not individual status reporting to the Scrum Master. Sprint Review is timeboxed to **a maximum of four hours for a one-month Sprint**, usually shorter for shorter Sprints; consuming all four hours is not mandatory. Quality of inspection/adaptation matters more than filling minutes.

</details>

### Exercise G — Missed Sprint Goal

A team misses its Sprint Goal due to a missing API contract. Management proposes editing the Sprint Goal in the closing report to match the two Done PBIs and score 100% Sprint Goal attainment.

**Task:** explain why not to do that and a better response.

<details>
<summary>Suggested Answer</summary>

Rewriting goals post hoc destroys transparency, prevents inspection, and incentivizes fake goals. Report honestly that the Sprint Goal was not met, which Increments/PBIs genuinely met DoD, where the API blocker came from, how to clarify dependencies earlier in refinement, and pick an improvement experiment. A missed Sprint Goal is evidence to learn from, not proof everyone failed.

</details>

### Exercise H — Can You Keep Sprint Goals Amid Unplanned Work?

A team is building an enrollment slice when a severe production access-permission bug surfaces.

**Task:** must the team keep the Sprint Backlog unchanged at all costs? Does Scrum forbid handling incidents?

<details>
<summary>Suggested Answer</summary>

Scrum does not forbid handling severe incidents. Mitigate harm per proper process, keep Sprint Goal impact transparent, and adapt plans with the Product Owner as needed. Quality must not drop. If frequent outages continually make meaningful Sprint Goals impossible, revisit policies, on-call capacity, or another flow approach. A single outage does not prove Scrum is unsuitable.

</details>

### Exercise I — Mandatory Shared Elements for Multiple Scrum Teams on One Product

Three Scrum Teams build one learner product. UI Team, API Team, and QA Team have three separate Product Owners and three prioritized backlogs.

**Task:** if this is genuinely one Scrum product, what must be shared per the Scrum Guide? Must all three teams share an identical Sprint Goal?

<details>
<summary>Suggested Answer</summary>

Scrum Teams on one product must share **one Product Goal, one Product Backlog, one Product Owner, and one Definition of Done**. The Product Owner is one person accountable for value, who may delegate tasks rather than splitting into three independent accountabilities. Teams must produce an integrated, usable Increment. The Scrum Guide does not require identical Sprint Goals; each team sets its own Sprint Goal aligned with the shared Product Goal and DoD. Check team boundaries and cross-functional capability to avoid layer silos creating queues.

</details>

### Exercise J — Can Kanban Complement Scrum?

A Scrum Team has a clear Sprint Goal yet has eight PBIs in In Progress simultaneously and three PBIs blocked for over ten days.

**Task:** name three fitting Kanban practices that preserve Scrum events/commitments.

<details>
<summary>Suggested Answer</summary>

Clarify workflow Started/Finished points, visualize WIP and blocked work; apply WIP controls and prioritize finishing near-Done items; track work item age alongside cycle time/throughput and data-backed SLEs to expose bottlenecks. Feed insights into Daily Scrum and Retrospective to adapt plans and policies. Do not turn the Sprint Goal into "raise throughput," count subtasks as Increments, or drop Scrum events while claiming Scrum.

</details>

### Exercise K — Median Cycle Time Hiding Open Items

A Scrum Team has five Done PBIs with cycle times **2, 3, 4, 5, 6 days**, and three open PBIs with work item ages **12, 17, 22 days**.

**Task:** compute median cycle time of Done items and write an honest summary.

<details>
<summary>Suggested Answer</summary>

Median of the five Done PBIs is **4 days**. Report alongside the three open items aged 12/17/22 days, inspect blockers/DoD and work types. Do not claim "everything takes four days" or "Scrum eliminated bottlenecks," as the sample includes only finished items and risks survivorship bias. Track across multiple cycles under a consistent metric contract.

</details>

### Exercise L — Velocity Across Teams

Team A averages 42 points, Team B 24 points. A director wants to multiply by a ratio to reward Team A.

**Task:** critique and propose a better evaluation approach.

<details>
<summary>Suggested Answer</summary>

Story points are usually internal relative scales differing in estimation norms, work mix, DoD, and context; you cannot infer Team A is \((42/24-1)\times100\%=75\%\) more productive from these numbers. Examine product outcomes, usable Increments, quality, flow within matching boundaries, and risks/bottlenecks. Velocity can aid one team's internal forecasting when history is stable, never as a leaderboard.

</details>

### Exercise M — One PBI Split into Four Tasks

Before a transformation, a team counted **10 Done PBIs**. Afterward, similar work was split into UI/API/database/test tickets and dashboards showed **28 Done tickets**.

**Task:** can you claim throughput rose 180%? How should you compare?

<details>
<summary>Suggested Answer</summary>

You cannot compare 10 PBIs to 28 tasks as identical units. Define the measured unit (DoD-compliant PBI or Definition-of-Workflow work item), avoid double-counting parents and subtasks, and compare equal work types/DoDs/windows. Smaller tasks may aid flow and feedback, yet the honest statement is "more broken-down tickets closed," not 180% productivity or value gain.

</details>

### Exercise N — Scrum Pilot with Too Many Simultaneous Changes

Over three Sprints, a team switches from Kanban to Scrum while adding two Developers, upgrading CI, and shifting to small UI bugs. Median cycle time falls.

**Task:** write a balanced evidence statement and next learning plan.

<details>
<summary>Suggested Answer</summary>

Example: "During the Scrum trial, median cycle time of Done items fell, yet staffing, CI, and work mix also changed; the full drop cannot be credited to Scrum. Propose comparing PBIs of matching type/DoD, checking work item age of open items, quality/outcomes, and whether Sprint Reviews drove product decisions. Revisit over additional cycles to keep or adjust based on evidence." Avoid saying "Scrum sped us up by exactly X%" without causal proof.

</details>

### Exercise O — Immature Outcome Window

The outcome is the share of learners entering lesson one within **24 hours after enrollment confirmation**. Reports cut off Friday at 17:00 and count someone confirmed at 16:58 as "failed to enter within 24 hours."

**Task:** what is the measurement error, and how do you fix it?

<details>
<summary>Suggested Answer</summary>

This is an immature cohort lacking sufficient follow-up window, often called **immature cohort / right censoring**. Someone confirmed two minutes ago cannot be marked a 24-hour failure. Restrict cohort samples to those with the full defined window or apply time-appropriate methods; publish cutoffs, late events, numerators/denominators, and consistent exclusions. Never tweak exclusions after peeking at results to polish numbers.

</details>

### Exercise P — Distinguishing Increment from Prototype

A Sprint demos payment status using mock data without permission tests or real API checks. Stakeholders praise the nice UI.

**Task:** what is useful here, and what must not be reported Done?

<details>
<summary>Suggested Answer</summary>

The prototype supplies discovery or usability feedback helping refine design. Yet without meeting product DoD and integrating permissions/APIs, it must not be reported as a Done Increment. The team can use feedback to improve the Product Backlog while maintaining engineering and risk-verification plans before Increments become usable or released.

</details>

### Exercise Q — Fixed Deadline and Uncertainty

A school must open enrollment on September 1. Initial scope lists five payment methods, a new mobile app, and a revenue dashboard; the fifth payment partner lacks a technical contract.

**Task:** what can Scrum help with and what can it not guarantee? Propose responsible prioritization.

<details>
<summary>Suggested Answer</summary>

Scrum helps align around a Product Goal, slice PBIs, produce DoD-compliant Increments, inspect/adapt every Sprint, and clarify valuable scope toward the deadline. It cannot guarantee every feature hits Done with fixed resources/dates amid unverified dependencies. Prioritize minimal safe enrollment flows for mandatory paths, clarify partner contracts, separate optional items where permitted, forecast using evidence, and uphold quality/contract guardrails. If scope cannot shrink, negotiate resources/dates/risk via authorized owners.

</details>

### Exercise R — Conditions to Replace Scrum with Another Approach

After many Sprints, a team sees nearly all work consists of surprise urgent service requests. Sprint Goals keep going obsolete and meeting service expectations matters most, yet the team still wants monthly reviews.

**Task:** can the team pick Kanban and still hold periodic reviews? Which values/practices should stay?

<details>
<summary>Suggested Answer</summary>

Yes. Kanban fits continuous request streams using Definition of Workflow, WIP, explicit policies, age/throughput/cycle time, SLEs, and service reviews; periodic reviews can run as needed without calling them Scrum Sprint Reviews. Keep service/user goals, quality, CI/tests, feedback, and retrospectives/improvements where useful. State ways of working, decision rights, and review criteria honestly rather than treating a framework pivot as personal failure.

</details>

## 20. Self-Assessment Checklist Before Choosing Scrum

Use this checklist in conversations on **selecting an approach or evaluating a pilot**. It is not a "Scrum purity test," employee scorecard, or mandatory maturity model. Answer for **one concrete product/service stream**, noting evidence and unknowns.

### 20.1. Product, Users, and Goals

1. Can the team identify a clear **product** with boundaries, users, and stakeholders?
2. Is there a **Product Goal** describing a valuable future state if using Scrum?
3. Are user outcomes distinguished from lists of APIs, screens, or closed tickets?
4. Does the Product Owner hold **real authority over Product Backlog order**?
5. Do stakeholders have proper feedback channels and accept reordering when new evidence appears?
6. Can the team clarify user stories/acceptance criteria around behavior and risk?
7. Can PBIs be divided into **valuable vertical slices** rather than UI–API–DB–QA tasks?
8. Have security, data, legal, and accessibility obligations been identified?

### 20.2. Need for Sprint Goals and Inspection Cadence

9. Does **a meaningful short-term goal** focus the team better than pulling random tasks?
10. Are Sprint Goals phrased as outcomes/capabilities, not "N tickets/points"?
11. Does the Sprint Goal advance the Product Goal and align with DoD?
12. Can the team adapt plan details without breaking Sprint Goal intent?
13. Does workflow allow protecting goals across most Sprints even amid reasonable unexpected work?
14. Can stakeholders inspect **real Increments and Sprint outcomes** at a reasonable Sprint cadence?
15. Can Review feedback actually drive **Product Backlog changes** with proper authority?
16. Can Sprint Retrospectives produce concrete improvements in quality/effectiveness?
17. Is Sprint length chosen for learning opportunities and delivery ability, not just company reporting calendars?
18. Is it clear that **Sprint timeboxes do not equal single release dates**?

### 20.3. Scrum Team and Accountabilities

19. Does the Scrum Team have a Product Owner, Scrum Master, and Developers as defined in Scrum?
20. Is the team collectively **cross-functional** enough to create value every Sprint?
21. Do Developers have authority to self-manage Sprint plans/how-to within safe bounds?
22. Does the Scrum Master support Scrum effectiveness rather than collecting status updates?
23. Do stakeholders distinguish PO maximizing value, Developers creating Increments, and Scrum Master fostering Scrum effectiveness?
24. If multiple Scrum Teams share one product, do they share **Product Goal/Backlog/PO/DoD**?
25. If handling multiple independent products, are **service contracts and per-product ordering rights** separate rather than crammed into one backlog?
26. Are API, data, environment, specialist, and partner dependencies surfaced early?

### 20.4. Increment, DoD, and Engineering

27. Can the team state clearly when a PBI **meets DoD** rather than merely "Code Complete"?
28. Can a usable Increment be built and verified **each Sprint** within product constraints?
29. Are CI/integration/contract tests and environments aligned with risk, or backed by a feasible improvement plan?
30. Are authorization, correctness, and data safeguards preserved when scope shifts?
31. Does the team separate **Done, released, and outcome observed**?
32. Does Sprint Review inspect real software rather than slides or velocity?
33. Are PBIs failing DoD reported truthfully rather than counted in Increments?
34. When a Sprint Goal is missed, does the team report honestly and learn instead of rewriting the goal afterward?
35. Are complex changes sliced and verified early rather than assuming a final "integration Sprint"?

### 20.5. Work Type and Alternatives

36. Does work mostly target a product outcome, or mostly unpredictable **service requests/incidents**?
37. If urgent work is frequent, do severity-based routing and priority policies exist?
38. Does the team understand that Kanban provides **Definition of Workflow, WIP control, explicit policies, and flow metrics**?
39. Were complementary Kanban practices considered inside Scrum when WIP/blockers impede Done?
40. Were XP practices like TDD/CI/refactoring considered to safeguard Increment quality?
41. Did the team avoid copying another department's approach or chasing a trendy framework name?
42. When combining approaches, are **real working agreements and accountabilities** documented instead of merely labeling it "hybrid"?

### 20.6. Data and Pilot Evaluation

43. Is a **Scrum selection hypothesis** recorded covering goals, Increments, feedback, and outcomes?
44. Do baselines match post-trial data on item definitions, Started/Done, windows, and DoD?
45. Are WIP and work item age of unfinished items tracked alongside Done cycle time?
46. Does throughput avoid mixing tickets, subtasks, parents, and DoD-compliant PBIs?
47. If SLE is used, are duration, percentile, and applicability conditions stated clearly?
48. Are story points/velocity restricted to internal team use, never comparing teams or individuals?
49. Are quality, incidents, and guardrails tracked so high throughput never masks failures?
50. Do user outcomes specify cohorts, numerators/denominators, windows, events, and cutoffs?
51. Were concurrent shifts in work mix, staffing, CI, dependencies, and seasonality checked?
52. Did the team avoid attributing all gains to Scrum solely from before–after numbers?
53. After several Sprints, can the team cite **which Increments shipped and which feedback changed decisions**, not just which events occurred?
54. Is there a plan and authorized owner to keep/adjust/stop the pilot rather than scaling merely to standardize calendars?
55. If Scrum proves unsuitable, can the team switch while **keeping Agile values: early feedback, working software, continuous improvement, and quality**?

**If many foundational conditions are absent**, the starting point is usually not renaming meetings. Pick **one product, one Product Goal, one verifiable Sprint Goal**, or pick **one service workflow** if work is mostly continuous requests. Clarify authority, DoD, dependencies, and data, then pilot an appropriate coordination model at small scale.

## 21. Summary

- **Choose Scrum for shared goals and learning cadences**, not to multiply meetings or chase velocity KPIs. Scrum fits when Product Goals and Sprint Goals focus work, Increments are produced, and regular inspection–adaptation matters.
- **The Product Goal guides the product; the Sprint Goal focuses one Sprint.** Product Goal is the commitment of the Product Backlog; Sprint Goal is the commitment of the Sprint Backlog; Definition of Done is the commitment of the Increment.
- **Scrum rests on empiricism**, requiring transparency, inspection, and adaptation. Regular Sprints matter only when real outcomes are inspected and teams hold authority to adapt.
- **A Scrum Team has a Product Owner, Scrum Master, and Developers** with distinct accountabilities, operating cross-functionally and self-managing. A "paper Product Owner" and Developers barred from adapting plans are genuine blockers.
- **Sprints are fixed-length cycles of one month or less running back to back.** Planning, Daily Scrum, Review, and Retrospective serve distinct purposes; none should degrade into status reporting.
- **Sprint Review is not a release gate.** DoD-compliant Increments may be delivered whenever appropriate; Done, released, and outcomes are separate milestones.
- **Scope can be clarified/renegotiated as learning grows**, without endangering the Sprint Goal or lowering quality. Initial PBI forecasts are not unconditional promises.
- **Scrum needs engineering capability to deliver Increments.** TDD, CI, contract tests, refactoring, and XP practices cut defects and change costs; they are practical aids, not Scrum Guide mandates.
- **Kanban may fit continuous request streams better** and complements Scrum when WIP, blockers, and service expectations need control. There is no rule that "every team must use the same framework."
- **Scrum struggles without product boundaries, prioritization authority, DoD, or integration ability.** Separate fixable impediments from work whose nature does not need Sprint Goals.
- **Measure effectiveness by goals, Increments, flow, quality, and outcomes**, not meeting counts, gamed Sprint Goal rates, or cross-team story points.
- **A pilot is a hypothesis to test.** Document conditions, practices, guardrails, concurrent changes, and review points to decide whether to keep, adjust, or switch approaches.

When facing the choice **"Should we use Scrum?"**, ask:

> **"Does the team have a clear enough product and shared goal to focus on? Can it produce DoD-compliant Increments on a short cadence? Are stakeholders and decision rights in place to inspect results and adapt? If not, which bottleneck must be fixed—or do Kanban and another setup fit this workflow better?"**

Answering those questions with **real goals, products, data, and authority** turns Scrum into an engine for value delivery and learning rather than an imposed meeting calendar.

## Guiding References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/): four foundational Agile values emphasizing individuals/interactions, working software, customer collaboration, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html): frequent delivery, business–engineering collaboration, technical excellence, sustainable pace, and continuous self-improvement.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html): official source on the Scrum Team, accountabilities, Sprints, Scrum events, artifacts, commitments, Product Goal, Sprint Goal, Increment, and Definition of Done.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/): Definition of Workflow, WIP, throughput, work item age, cycle time, and Service Level Expectation.
- [Scrum.org — The Kanban Guide for Scrum Teams](https://www.scrum.org/resources/kanban-guide-scrum-teams): guidance on applying Kanban practices to improve flow inside Scrum without dropping Scrum accountabilities and events.
- [Scrum.org — Evidence-Based Management](https://www.scrum.org/resources/evidence-based-management): empirical perspective on value and ability to deliver value when evaluating improvements.
- **Kent Beck & Cynthia Andres — _Extreme Programming Explained: Embrace Change_** (2nd ed.): XP engineering and collaboration practices shortening feedback and making code change safer.
- **Kent Beck — _Test-Driven Development: By Example_**: using the Red–Green–Refactor loop to verify behavior and design.
- **Daniel S. Vacanti — _Actionable Agile Metrics for Predictability_**: analyzing WIP, cycle time, work item age, throughput, and bounded flow forecasting.
- **Jeff Patton & Peter Economy — _User Story Mapping_**: mapping user journeys, carving value slices, and managing the Product Backlog.
- **Teresa Torres — _Continuous Discovery Habits_**: connecting user discovery with product decisions revisited on evidence.
- **Matthew Skelton & Manuel Pais — _Team Topologies: Organizing Business and Technology Teams for Fast Flow_**: team boundaries, cognitive load, and interactions between stream-aligned and platform teams.
- [DORA](https://dora.dev/): reference on software delivery capability and reliability; apply metric definitions per version/context when measuring.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/): Given–When–Then structure clarifying behavior and acceptance examples, not a substitute for running real tests.
- [W3C Web Accessibility Initiative](https://www.w3.org/WAI/): web accessibility resources useful when Definition of Done must protect experiences across diverse user groups.
