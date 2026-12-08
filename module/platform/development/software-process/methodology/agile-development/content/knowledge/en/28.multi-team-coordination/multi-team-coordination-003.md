# Managing the Product-Wide Work List and Priority Order

> **Chapter:** Multi-Team Coordination  
> **Module:** **AGILE_DEVELOPMENT** — understand Agile values and principles in adaptive software development through early feedback, incremental product delivery, and continuous improvement; practice user stories, backlogs, Scrum, Kanban, XP, and workflow measurement to choose effective coordination approaches.

A consultation booking platform has three development teams. Team A handles booking UI, Team B builds reservation logic and payments, and Team C integrates specialist calendars and notifications. Each team keeps its own backlog board, many items are marked **High Priority**, and Sprints are reported as successful. Yet customers still cannot reschedule because the UI finished, the reschedule API awaits an integration contract, and refund-fee rules remain unconfirmed. All three teams are busy, **yet product value stands still**.

This is not merely a task-tracking tool issue. When multiple teams co-develop **one product**, prioritization decisions must sit at the **product level**, rather than optimizing each separate board. Teams must share a unified view of **goals, user needs, value-bearing items, risks, dependencies, and the ability to produce integrated working software**.

In Scrum, the **Product Backlog** is an emergent, ordered list of what is needed to improve the product and serves as the Scrum Team’s single source of work. When multiple Scrum Teams work on **the same product**, per the *Scrum Guide 2020* they should **share the same Product Goal, Product Backlog, and Product Owner**. However, managing a product-wide backlog does not mean imposing top-down task assignment: teams still need technical collaboration authority, item refinement, and self-planning aligned to their accountabilities.

This lesson guides how to build **one coherent product picture**, order work using impact and evidence, surface cross-team dependencies, preserve integration quality, and adapt decisions as new feedback arrives. Practices apply in Scrum, Kanban, or hybrid setups, provided **transparency is never confused with micromanagement**.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the differences among **Product Goal, Product Backlog, roadmap, Sprint Backlog, technical plans, and organizational work lists**.
2. Define **one product’s boundaries** to decide which teams share goals and a backlog, avoiding mechanically merging independent products.
3. Structure a Product Backlog around **user outcomes, capabilities, and small vertical slices**, while making bugs, risks, discovery, and technical debt visible.
4. Route new work through a **clear intake/triage mechanism**, distinguishing product needs from urgent incidents or mandatory obligations.
5. Order work using **value, cost of delay, risk, uncertainty, dependencies, size, and capacity**, applying scoring methods like RICE or WSJF cautiously.
6. Map **cross-team dependencies**, separating removable dependencies from genuine business dependencies and designing early integration slices.
7. Understand **Product Owner, Developers, Scrum Master** responsibilities and coordination agreements when multiple Scrum Teams build one Increment.
8. Use **outcome, flow, quality, and forecasting** metrics to inspect prioritization decisions rather than judging success by busyness or summed story points.
9. Practice an end-to-end example with three teams co-developing a booking system, including reprioritizing when evidence or capacity shifts.

## 2. Why Per-Team Backlogs Can Derail Product Direction

### 2.1. Local Optimization Differs from End-to-End Value Optimization

Team A may finish the reschedule screen; Team B finishes updating the Appointment table; Team C finishes SMS sending. Yet if customers still cannot **reschedule one valid booking** end-to-end, those outputs do not automatically produce a usable feature.

| Local Metric / View | Product-Level Question |
| --- | --- |
| “Team A completed 35 story points.” | Which new user task works, and in which environment? |
| “Team B closed 12 tickets.” | Did those tickets produce an integrated slice meeting quality standards? |
| “Team C has zero backlog left.” | Which work is waiting on contracts, data, or business decisions from other teams? |
| “All three backlogs have Priority 1 items.” | Which outcome should the **whole product** prioritize first given capacity? |
| “The feature is 90% done.” | What missing conditions keep users from safely completing the task? |

A team can use its own **execution board** to track its work. Trouble begins when those boards turn into **three independent, conflicting product priority lists**, leaving nobody accountable for the shared goal.

### 2.2. Multiple Teams on One Product Create Three Types of Dependencies

1. **Business dependencies:** The reschedule button needs cancellation policies and slot-holding rules.
2. **Technical dependencies:** UI needs a clear API contract; data/states must stay compatible.
3. **Coordination dependencies:** One team can only test once another supplies an environment, review, or test data.

Not all dependencies are harmful. Some reflect real domain rules. Yet if each team only sees its own slice, **wait points sitting between teams** easily vanish from reports.

### 2.3. A Shared Product Backlog Does Not Force Everyone to Do the Same Work

A shared Product Backlog establishes **transparency and priority order over what is needed to improve the product**. Teams can still:

- Work on different slices serving one shared goal.
- Keep separate technical boards and near-term execution plans.
- Share integration standards and a Definition of Done when using Scrum on the same product.
- Choose coordination practices that cut waits and test early.

**Never duplicate one Product Backlog into multiple copies and sync them manually each week.** If team-specific views are needed, ensure they are **filtered views of one product decision source**, not competing priority systems.

## 3. Defining Product Scope Before Unifying Backlogs

### 3.1. “Same Company” Does Not Mean “Same Product”

Before requiring teams to share one backlog, clarify:

- Who are the **users/customers and core needs**?
- Which **coherent value proposition or service** does the product deliver?
- Is there a shared **Product Goal** and a way to inspect progress toward it?
- Do teams co-create one outcome needing joint integration or operations?
- Must prioritization decisions **balance trade-offs across teams** for the same outcome?
- Are there distinct product boundaries with independent goals, users, and decision rights?

If two teams build a consumer booking app and another team runs an accounting product sold to different customers, forcing all three into one Product Backlog destroys clarity. Conversely, splitting one booking app into **three products solely because three engineering teams exist** obscures end-to-end outcomes.

### 3.2. Product Goal Is the Destination; Product Backlog Is the Chosen Path

Example Product Goal:

> “Customers can self-book, inspect, and validly reschedule consultations without calling support in standard cases.”

This is the **value target**. Options to advance toward it might include:

- Clarifying Pending/Confirmed statuses.
- Guarding duplicate submissions against creating double bookings.
- Showing available slots by time zone.
- Enabling rescheduling within policy bounds.
- Strengthening integration tests for safer delivery.

The **Product Backlog** evolves in content and order as user understanding, risks, and capacity shift. The Product Goal stops teams from **jumping among flashy items that produce no meaningful progress**.

### 3.3. When an Organization Has Multiple Products

| Level | Focus and Decisions | Should Not Be Confused With |
| --- | --- | --- |
| **Strategy / org / portfolio** | Investment allocation across products, broad business goals, constraints. | Lists of individual team coding tasks. |
| **Product** | Product Goal, user value, ordered Product Backlog, scope decisions. | A ticket queue per specialty. |
| **Development team** | How items are implemented, technical design, execution plan, integration support. | Unilaterally changing product value goals without coordination. |
| **Operations and support** | Incidents, service quality, recovery, ongoing obligations. | A normal queue delaying critical incidents. |

Managing the list at the product level does not mean **every organizational request funnels through one single Product Owner for the entire company**. Scale and decision boundaries differ; identify real products and proper authority.

### 3.4. Product Roadmap vs. Product Backlog

A **roadmap** typically communicates **direction, problems to solve, outcomes, and broad time horizons** with appropriate uncertainty. A **Product Backlog** is the ordered list of items needed to improve the product, refined to varying detail by position.

For example, the roadmap might state “improve booking reliability” for the quarter, while the Product Backlog holds **idempotency**, **status lookup**, **timeout reconciliation**, and **error observability** items. A roadmap **is not a Gantt chart** listing hundreds of tickets with fake exact dates.

## 4. Distinguishing List Types When Multiple Teams Collaborate

### 4.1. Concept Table

| Concept | Purpose | Primary Decision-Maker? | Changes Over Time? |
| --- | --- | --- | --- |
| **Product Goal** | Expresses the future product state to reach. | Product Owner accountable; shaped within product context. | Can change when achieved or when product strategy shifts appropriately. |
| **Product Backlog** | Ordered source of work to improve **one product**. | Product Owner accountable for content, order, and transparency. | **Continuously evolves.** |
| **Product Backlog Item (PBI)** | Something to improve/learn/do, sufficiently clarified. | Product Owner orders; Developers and stakeholders aid refinement. | Split, merged, added, dropped, or reordered as teams learn. |
| **Sprint Goal** | Single objective of a Scrum Team’s Sprint. | Scrum Team crafts during Sprint Planning. | Commitment preserving focus while allowing scope negotiation. |
| **Sprint Backlog** | Sprint Goal, selected PBIs, and Developers’ execution plan. | **Developers** create and adapt the plan. | Updated during the Sprint as learning happens. |
| **Team board / task plan** | Track execution progress and technical work. | Developers/team using board per workflow. | Changes daily; can be a view linked from PBIs. |
| **Roadmap / forecast** | Communicates direction, value milestones, and uncertainty. | Product roles and stakeholders per authority. | Adjusted by evidence, capacity, and risk. |

**Important:** In Scrum, a **Sprint Backlog** is not another name for Product Backlog. When multiple teams share a product, they can hold **each Scrum Team’s Sprint Backlog** while **sharing the product’s Product Backlog**.

### 4.2. Do Not Treat Three List Levels as Three Sources of Truth

~~~mermaid
flowchart TD
    G["Product Goal — shared outcome"] --> PB["Product Backlog — one ordered list"]
    PB --> A["PBIs Team A selects/refines"]
    PB --> B["PBIs Team B selects/refines"]
    PB --> C["PBIs Team C selects/refines"]
    A --> I["Integrated Increment of the product"]
    B --> I
    C --> I
    I --> R["Feedback and real results"]
    R -. "Adjust order and content" .-> PB
~~~

The diagram depicts **value flow**, not a rigid top-down task-assignment pipeline from the Product Owner to individuals. Creating an integrated Increment still requires teams to clarify dependencies, technical boundaries, permissions, and quality bars together. Cross-team PBIs **must not be marked Done** just because one team finished its own piece.

### 4.3. When Is a Team Board Reasonable?

A **team execution board** helps visualize:

- Tasks building APIs, UI, tests, and refactors for a PBI.
- Review outcomes, blocked work, and coordination owners.
- WIP limits and status of work within the team’s control.

It becomes harmful when teams assign **Priority 1** to items misaligned with the Product Goal or mask the truth that “our team’s part is Done yet the product outcome is unusable.”

**Rule of thumb:** Multiple **boards** can exist, provided there is clear clarity on **the product-ordering decision source**, task-to-PBI links, and real integration status.

## 5. Designing a Product-Wide Readable Product Backlog

### 5.1. Ordering Should Express Value, Not Just System Layers

**Lists structured by tech layer** easily create sequential chains:

~~~text
1. Build all UI screens
2. Build entire Booking service
3. Build entire partner integration
4. Write integration tests at the end
~~~

Even while every huge item reads “In Progress,” users still lack even one small working feature to test.

**Value-sliced lists** let teams verify sooner:

~~~text
Outcome: Customers know booking status reliably
  - Confirm one open slot under basic policy.
  - Prevent duplicate bookings when customer resubmits.
  - Display clear Pending/Confirmed/Rejected states.
  - Let customer check status after timeout.
  - Observe confirmation failures and support reconciliation.
~~~

Each slice still requires UI, backend, storage, testing, and integration. The difference lies in **organizing around usable outcomes**, not rejecting technical specialization.

### 5.2. High-Level Structure for Readability Without Rigid Parent–Child Bureaucracy

A Product Backlog might use:

- **Product Goal or outcome:** Desired user achievement.
- **Opportunity/problem:** Need or pain point to validate.
- **Capability/feature:** Product capability serving the outcome.
- **Small PBI:** Part clarifiable, buildable, and verifiable quickly.
- **Tasks/subtasks:** Concrete execution steps, not necessarily managed as independent PBIs.

This is an **optional information model**, not a mandatory five-tier Scrum Guide hierarchy. Organizations may use **epics, initiatives, story mapping, opportunity solution trees**, or other tools; what matters is that **product-level order stays clear, non-duplicative, and linked to value**.

### 5.3. Minimal Information Fields for a PBI

| Field | Question to Answer | Example |
| --- | --- | --- |
| **Title and outcome** | What behavior does the user or system gain? | “Look up processed status of a booking request.” |
| **Value/risk** | Why worth doing? | Cuts duplicate submissions and support calls. |
| **Audience/context** | Who, when used? | Customers booking on mobile over flaky networks. |
| **Acceptance criteria** | When is behavior right? | Repeat submits do not create a second booking; authoritative status is clear. |
| **Evidence/assumptions** | What is known vs. unknown? | Support tickets exist; overall population rate unknown. |
| **Dependencies** | Which contracts/rules/capabilities are needed? | Backend status result and lookup permissions. |
| **Size/risk** | Can it finish and verify in one slice? | Must test partner API before locking details. |
| **Transparent status** | Refining, selected, blocked, or Done? | Retry tests and partner contract not yet ready. |

Far-future PBIs do not need the same field detail as imminent PBIs. **Refinement is evolutionary**, not filling out every field for hundreds of items before delivering value.

### 5.4. “One Source of Truth” Does Not Require One Single Tool

In larger organizations, data lives across support tools, discovery docs, engineering boards, and product analytics. What must be unified:

1. **Who is accountable for product-level ordering?**
2. **Which PBI is the canonical representation of a needed change?**
3. **How are copies or views linked and synced?**
4. **When data sources conflict, what is the resolution rule?**

Buying a new tool will not settle a disagreement among three teams over “what deserves doing first.”

## 6. Product-Wide Intake and Triage Mechanisms

A shared Product Backlog only helps if **incoming work is clarified, deduplicated, and routed into the right decision path**. If sales, ops, legal, and each engineering team push high-priority tickets straight in, product capacity fractures.

### 6.1. Common Sources of Work

| Source | Example | What Needs Clarifying |
| --- | --- | --- |
| **Users/customers** | “Unclear whether my booking request went through.” | Real problem, affected segment, evidence. |
| **Product stakeholders** | “Need SMS confirmation for every customer.” | Goal and value, cost, alternative solutions. |
| **Technical quality** | Duplicate booking bug on retries. | Severity, active incidents, prevention, verification. |
| **Operations/support** | Partner API times out frequently. | Impact scope, logs, safety thresholds, mitigation. |
| **Discovery** | Unknown whether vendor supports idempotency. | Question, blocked decision, timebox. |
| **Tech debt/security** | Status changes break tests; library has vulnerability. | Risk, cost of delay, compliance requirements. |
| **Contractual/regulatory duties** | Mandatory reporting change due by deadline. | Confirming authority, real deadline, minimal safe scope, risk. |

**Never force everything into a “As a user…” template.** Data bugs, compliance work, security patches, and technical spikes need fitting formats while still **exposing capacity cost and goal impact**.

### 6.2. A Pragmatic Intake/Triage Workflow

~~~mermaid
flowchart TD
    A["New request / signal"] --> B["Log source, context, evidence"]
    B --> C{"Urgent risk causing active harm?"}
    C -->|Yes| D["Mitigate/triage per operational policy"]
    C -->|No| E["Separate problem, solution, and assumptions"]
    D --> F["Fix, reconcile, and feed appropriate follow-ups to backlog"]
    E --> G{"Understood enough to prioritize?"}
    G -->|Not yet| H["Timeboxed discovery/spike"]
    G -->|Yes| I["Product Owner orders by value/risk"]
    H --> I
    F --> I
    I --> J["Refine, slice, and align capacity"]
    J --> K["Build Increment / put outcome into use"]
    K --> L["Observe and update Product Backlog"]
~~~

Not every idea deserves a PBI. Teams can **answer a question, decline a low-value proposal, merge duplicates, or park a hypothesis for review**. Intake aims to **select the right work**, not inflate ticket counts.

### 6.3. Separating Product Prioritization from Incident Response

If production creates double bookings or leaks data, trigger **incident response and harm mitigation** per policy. The Product Owner and Developers must see how this affects capacity/forecasts, yet urgent incidents never wait for next week’s backlog refinement.

Post-mitigation, root-cause fixes, regression tests, observability improvements, and durable workarounds can become appropriate PBIs/technical items balanced against product goals.

### 6.4. Sample New-Need Intake Record

~~~yaml
source: "User feedback via call center"
problem: "Customers unsure whether booking requests were confirmed"
user_segment: "Mobile users on unstable networks"
observed_evidence:
  - "Multiple calls asking booking status"
  - "Duplicate submission events logged for same action"
unknowns:
  - "Population-wide occurrence rate"
  - "Ability to query status back from partner API"
risk: "Duplicate records possible if backend fails to guard retries"
candidate_outcome: "Customers know status without resubmitting"
decision_needed: "Fix data safety first, then pick UI/reconciliation slice"
owner: "Product Owner with Developers and ops owner"
~~~

This is an **illustrative template**, not a tool spec or verified dataset. Feedback carrying personal data must follow privacy policies, keeping only minimal needed details in the backlog.

## 7. Product-Wide Refinement: Clear Enough for Multiple Teams to Align

**Product Backlog refinement** is the ongoing act of breaking down and further defining items into smaller, more precise pieces with clear order and sizing. In Scrum, this is **not a formal standalone event** with a mandatory timebox. Refinement serves **upcoming decisions**, rather than perfecting specs for the entire distant future.

### 7.1. Minimum Questions Before Selecting a PBI

1. **Who receives value or avoids risk?** Booking customers, support staff, or operations?
2. **What is the verifiable behavior?** Create valid booking, view open slots, or look up status?
3. **What remains unknown?** Cancellation policy, API contract, retry support?
4. **Which invariants must hold?** No two conflicting confirmed bookings, no data leaks?
5. **Can it split into a smaller slice?** One booking type or basic case first?
6. **Which teams must coordinate?** Who knows domain, APIs, testing, and release?
7. **How do we know the item is complete?** Integrated behavior and quality standards met, not just one team’s code.

### 7.2. Split by User Flow, Not Horizontally by Layer

Suppose the initial item is **“Let customers self-reschedule any booking.”** It bundles too many cases: fee-bearing reschedules, last-minute edits, multi-specialist sessions, partners only supporting cancel-and-rebook, and numerous error states.

**Splitting into value slices:**

| Slice | Illustrative Scope | Completion Evidence |
| --- | --- | --- |
| **S1 — Check reschedule eligibility** | Confirmed, fee-free bookings within allowed window. | Customer sees eligibility and clear reason. |
| **S2 — Basic time change** | Single specialist, single seat, open alternate slot. | Reschedule succeeds; no conflicting slot created. |
| **S3 — Handle repeat submits** | Retrying identical reschedule request. | No double-reschedule or accidental booking loss. |
| **S4 — Handle partner timeouts** | Uncertain reschedule outcome after timeout. | Clear status and reconciliation mechanism exist. |
| **S5 — Fee/refund cases** | Verified financial rules. | Fees and transaction outcomes accurate, fully verified. |

Each slice may touch **UI, domain, persistence, and integration**. Order must factor in safety and dependencies: **do not release S2 to live customers while duplicate protection and critical error handling fail quality bars**. Table items are learning slices, not automatically safe standalone releases in every system.

### 7.3. Story Mapping to View the Whole Product Journey

~~~text
Customer journey:
Find specialist -> View slots -> Book -> Check result -> Reschedule/cancel
                      |          |           |              |
                 Time zones   Valid req  Show Pending   View policy
                 Holidays     No dupes   Check status   Basic time change
                 Service filt Partner ok Timeout recon  Refund fees
~~~

A story map exposes **where end-to-end value breaks**. It does not replace Product Backlog ordering; use it to discuss **release/learning slices** and translate them into ordered PBIs.

### 7.4. Agree Contracts Early Instead of Waiting for Each Team to Finish

A PBI needing both UI and Booking API can stall if both teams implicitly assume different meanings of **“success.”** During cross-team refinement, clarify:

- Does **Success** mean request accepted or booking Confirmed?
- What do **Pending/Unknown** mean?
- On retry, return the prior result or create a new command?
- Which errors are business errors vs. infrastructure errors?
- Who enforces the anti-duplication invariant at write time?
- Which completion criteria cover contract and integration tests?

**Clarifying contracts before splitting tasks** stops three teams from coding three interpretations that fail integration.

### 7.5. Refinement Does Not Promise Every Item Ships on a Fixed Date

Items further down the list carry higher uncertainty. Avoid estimating precisely or writing full acceptance criteria for hundreds of items **that may never be built**.

Instead:

1. Keep distant items at **goal, problem, assumption, and risk** level.
2. Clarify imminent items enough for Developers to forecast and coordinate.
3. Split when dependencies or size grow too large.
4. Delete/merge obsolete PBIs.
5. Reorder when the Product Goal or evidence changes.

## 8. Product-Wide Prioritization: From Value to Delivery Conditions

### 8.1. “High Priority” Only Has Meaning with Order and Trade-Offs

If every team holds ten **Priority: High** PBIs, nobody knows **what finishes first when capacity collides**. An ordered Product Backlog helps the Product Owner explain why item A precedes B given current goals and capacity.

**Note:** Order is not a rigid execution queue for everyone. When a top PBI awaits an API/design or cannot yet be built safely, teams may:

- Run a **timeboxed spike** to shrink uncertainty.
- Tackle a needed **enabler/dependency**.
- Pick another PBI matching idle capacity without hiding risks.
- Adjust scope/forecasts with stakeholders.

Never pick “easy-to-close features” merely to report progress while critical product goals stay blocked with nobody unblocking them.

### 8.2. Balancing Criteria

| Criterion | Priority Question | Example |
| --- | --- | --- |
| **Value / Outcome** | What concrete benefit do customers gain? | Status lookup cuts uncertainty. |
| **Risk and severity** | What harm occurs if delayed? | Retry bug can create duplicate bookings. |
| **Cost of Delay** | What is lost per unit of delay? | More customers call support each week. |
| **Evidence and uncertainty** | What data exists vs. unverified assumptions? | Unknown if partner API supports idempotency. |
| **Size / effort** | Opportunity cost and sliceability? | Multi-team multi-week feature splits into one trial case. |
| **Dependency / unblocking** | Does this unlock other high-value items? | Status contract lets UI and notifications proceed. |
| **Deadlines / obligations** | Hard external obligation or wishful date? | Security requirement due before a milestone. |
| **Strategic alignment** | Does it advance the current Product Goal? | Visual animations unlikely to help booking reliability. |
| **Current capacity and load** | Do teams/people/dependencies have safe bandwidth? | Partner integration is currently constrained. |

**No automated formula decides everything.** The Product Owner must articulate **rationale, assumptions, authority, and trade-offs** instead of treating scores as unquestionable commands.

### 8.3. Value Is Achieved Impact, Not Loudest Request Count

Example:

- A sales rep wants SMS confirmations added.
- Many customers hit errors misunderstanding Pending.
- Developers discover idempotency is unprotected.

A sound choice may be **fixing the data invariant first**, then improving status clarity and measuring impact, while SMS awaits stronger evidence. This is not about who spoke loudest, but because **data safety and task completion** are foundational.

### 8.4. High Risk with Unknown Solution: Prioritize Learning

If it is unclear whether a vendor returns status after timeouts, committing to build full rescheduling across all cases invites massive rework. A brief **discovery/spike** with clear questions and exit criteria belongs ahead of heavy development.

**Example:**

~~~text
Question: Does partner API recognize retries via idempotency key?
Blocked decision: safe design for reschedule operations.
Timebox: 2 working days in sandbox.
Required evidence: API contract, duplicate submit test, timeout and status query.
Output: approach, limits, unresolved risks, and PBI updates.
Out of scope: building full production rescheduling.
~~~

A spike is **bounded exploratory work**, not a shortcut to push sub-standard features into production.

## 9. Prioritization Aids: RICE, WSJF, and Cost of Delay

Scores help **expose assumptions and compare like options**, yet **never turn subjective guesses into exact truth**. In particular, safety bugs and mandatory obligations must follow proper policies rather than RICE/WSJF scores alone.

### 9.1. RICE Is a Thinking Aid, Not Decision Authority

**RICE** typically comprises:

- **Reach:** Users/tasks likely impacted in a chosen time window.
- **Impact:** Outcome shift per reached subject (usually relative scale).
- **Confidence:** Trust level in estimates/hypotheses.
- **Effort:** Work required, on a consistent estimate unit.

Reference formula:

\[
\text{RICE score}=\frac{\text{Reach}\times\text{Impact}\times\text{Confidence}}{\text{Effort}}
\]

**Purely hypothetical example**, Reach in **impacted accounts per quarter**, Effort in **person-months**, Confidence 0–1, Impact on an agreed relative scale:

| Item | Reach/qtr | Impact | Confidence | Effort | Illustrative Score |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A — Clarify Pending status** | 2,000 | 1.5 | 0.8 | 2 | 1,200 |
| **B — Add reminder SMS** | 1,500 | 1.0 | 0.4 | 3 | 200 |
| **C — Custom UI color themes** | 1,000 | 0.5 | 0.5 | 1 | 250 |

Calculation check: \(A=2000\times1.5\times0.8/2=1200\); \(B=1500\times1\times0.4/3=200\); \(C=1000\times0.5\times0.5/1=250\).

Here A looks preferable over B/C. Yet **you cannot weigh A against a confirmed duplicate-booking bug solely via RICE**: data safety is a boundary condition to uphold, not a decorative feature with low Reach.

### 9.2. Cost of Delay

**Cost of Delay (CoD)** asks: *What do we lose or incur for each unit of time delayed?*

It may include:

- Lost revenue/opportunity.
- Ongoing support or manual handling costs.
- Risk damage and reputation erosion.
- Missed timely feedback/learning.
- Missed mandatory milestones with real penalties.

CoD is **not naturally easy to quantify**. Without reliable dollar data, teams can use grounded relative comparisons. Never invent fake USD numbers just to look scientific.

### 9.3. WSJF — Weighing CoD Against Size

A common **Weighted Shortest Job First (WSJF)** formulation is:

\[
\text{WSJF}=\frac{\text{Relative Cost of Delay}}{\text{Relative Job Size}}
\]

In a common SAFe decomposition, relative CoD sums **business value + time criticality + risk reduction/opportunity enablement**. This is an **optional prioritization technique**, not a Scrum Guide rule.

**Illustrative numerical example**, all scores on one relative scale:

| Item | Business value | Time criticality | Risk reduction / enablement | Total CoD | Job size | WSJF |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **P1 — Booking status lookup** | 8 | 5 | 3 | 16 | 4 | **4.0** |
| **P2 — Retry API discovery** | 3 | 5 | 8 | 16 | 2 | **8.0** |
| **P3 — Add reminder SMS** | 5 | 2 | 1 | 8 | 5 | **1.6** |

Math: P1 \(16/4=4\), P2 \(16/2=8\), P3 \(8/5=1.6\).

P2 may be a **small learning step unlocking a key decision**. If it exists only to inform P1, express that link; **never conclude from WSJF that P2 delivers twice P1’s customer value**.

### 9.4. Scoring Traps

1. **False precision:** “Confidence = 93%” guessed arbitrarily.
2. **Scale drift across teams:** Team A scores Impact 10 for “nice,” Team B scores Impact 10 for “life-safety.”
3. **Ignoring integration risk:** Each team’s job size looks small while dependencies stretch delivery time.
4. **Gaming small tickets:** Slicing into tiny fragments to boost WSJF.
5. **Ignoring opportunity cost:** One item hogging the sole specialist blocks higher-value work.
6. **Masking mandatory work:** Security defects score low due to small current Reach.

Use scorecards to ask **“which assumptions explain the difference?”**, then decide based on goals, risks, and verifiable execution capability.

### 9.5. No Need for One Single “Prioritization Formula” for Every Work Type

| Work Type | Typically Sound Decision Basis |
| --- | --- |
| **Severe production bugs** | Incident/triage policy, blast radius, and safety duties. |
| **Value-competing features** | User value, CoD, evidence, effort, and Product Goal. |
| **Discovery/spikes** | Uncertainty level, blocked decision, investigation cost, needed-by timing. |
| **Technical debt** | Risk, slowdown frequency, change cost, and unlocked features. |
| **Compliance work** | Obligations, real deadlines, risk; clarify minimal safe scope. |
| **Operational improvements** | Reliability, incident frequency, recovery time, maintenance cost. |

One Product Backlog holds diverse work types. What matters is **transparent coordination and capacity choices**, not pretending everything is a “feature with Reach.”

## 10. Balancing Capacity, Dependencies, and Uncertainty

### 10.1. Capacity Is Not the Sum of Story Points Across Teams

Story points (when used) are **each team’s relative estimation scale**. Team A finishing 20 points and Team B finishing 30 points **cannot be summed** into a 50-point product capacity. Scales, work types, and definitions differ.

For product-level forecasting, inspect:

- **Historical throughput** of similarly defined items.
- **Cycle time and duration distributions** to meaningful completion.
- **Constrained specialist capacity** (e.g., only one team knows partner APIs).
- **Incidents, support, and mandatory work** routinely consuming bandwidth.
- **Cross-dependencies**, learning sequence, and integration duration.
- **Uncertainty** in upcoming items.

Never commit exact release dates solely from summed assumed points or 100% busyness.

### 10.2. Example of Heterogeneous Capacity Across Three Teams

Suppose three teams plan across four weeks. Hypothetical data:

| Team | Primary Capability | Known Commitments / Interrupts | Risks to Watch |
| --- | --- | --- | --- |
| **A — Experience** | UI, usability, accessibility. | Support small active release tweaks. | May wait on status contract from B. |
| **B — Booking domain** | No-double-booking invariants, transactions, statuses. | Portion of time spent on production bugs. | Contention point for many top PBIs. |
| **C — Integration** | Partners, sync, notifications. | Partner has scheduled sandbox maintenance. | Retry contract remains uncertain. |

A sensible plan may have **C probe retry APIs early**, **B build invariant-protecting tests**, and **A prototype Pending states**. Once evidence holds and contracts settle, teams select **an integrated slice** rather than letting A build the whole reschedule UI while B/C cannot yet support it.

**Never imply every team must stay 100% busy.** When B is the bottleneck, pushing more work into B raises WIP without increasing shipped features. Spare capacity in A can help testing, discovery, safe refactoring, or independent valuable improvements.

### 10.3. Budgeting for Quality Without Mechanical Quotas

Product Backlogs can include security, tech debt, and reliability work. Teams can keep an **expected capacity budget** for support/ops and engineering improvements when history shows it is needed. Never dictate a rigid “20% tech debt, 60% features, 20% bugs” rule regardless of reality.

A cycle with severe incidents needs more recovery capacity; a quiet cycle with a clear market opportunity can devote more to features. **Ratios are adjustable planning assumptions**, not fixed Agile laws.

### 10.4. Checking Readiness Before Starting Multiple PBIs in Parallel

A PBI needing two teams may require advance coordination:

| PBI | Teams Involved | Key Input | How to Cut Wait |
| --- | --- | --- | --- |
| Show Pending | A, B | Status definitions and API | Co-write examples/contracts first, test UI with tested stub. |
| Prevent retry duplicates | B, C | Partner API support, consistent write mechanism | Early spike and sandbox contention tests. |
| Confirmation notice | B, C | Committed events/statuses | Event contract and notification retry policy. |
| Basic reschedule | A, B, C | Reschedule, hold, timeout rules | Split simple case and run end-to-end test early. |

Opening all four PBIs simultaneously when all need B makes **everything wait**. Backlog order should help teams **finish valuable slices**, not maximize Started items.

### 10.5. Forecasts Include Uncertainty

Instead of promising “full rescheduling ships in exactly three Sprints” off rough estimates, communicate:

> “Basic rescheduling depends on API retry testing and slot-hold rules. After locking the contract and completing the first integrated slice, we will update scope and forecasts using current throughput/cycle time data. Fee-refund and partner-timeout cases lack enough basis to commit to the same milestone.”

This statement **does not dodge accountability**; it transparently states **what is certain, what is not, and what drives the next decision**.

## 11. Managing Cross-Team Dependencies by Reducing, Clarifying, and Verifying

### 11.1. A Product Dependency Map

Suppose the Product Goal is supporting **safe rescheduling**. Related work items:

~~~mermaid
flowchart LR
    RULE["P1: Reschedule policy"] --> DOMAIN["P3: Valid reschedule op"]
    API["P2: Probe partner API"] --> DOMAIN
    API --> REC["P4: Timeout reconciliation"]
    DOMAIN --> UI["P5: Reschedule UI flow"]
    DOMAIN --> NOTIF["P6: Post-reschedule notice"]
    REC --> E2E["Shippable integrated slice"]
    UI --> E2E
    NOTIF --> E2E
    DOMAIN --> E2E
~~~

Illustrative convention: **arrow A → B means info or behavior from A is needed for B to complete within chosen scope**, not that A must finish 100% before B starts.

Teams can co-author contracts and early tests to parallelize **truly independent parts**, while never pretending a neat stub proves production flows work.

### 11.2. Four Ways to Handle a Dependency

| Approach | When Suitable | Example |
| --- | --- | --- |
| **Eliminate via clear boundaries** | Dependency stems from leaked tech details or fuzzy ownership. | UI needs no partner calendar SDK knowledge, only meaningful Booking contracts. |
| **Shrink via slicing** | Only part of behavior needs coordination for initial value. | Fee-free basic reschedule before complex policy tiers. |
| **Clarify via contracts/contract tests** | Stable API or data exchange needs shared understanding. | Pending/Confirmed/Unknown and error codes carry test criteria. |
| **Coordinate by timing** | Real domain dependency or scarce resource cannot vanish immediately. | Refund-rule workshop before building transaction logic. |

**The goal is not erasing every dependency.** An anti-double-booking invariant must have real enforcement; you cannot “decouple dependencies” by skipping transactions or reconciliation.

### 11.3. A Dependency Board Differs from the Product Backlog

Teams can add a **dependency view** for near-term PBIs:

| Dependency | Serves Which PBIs | Coordinators | Status | Resolution Path |
| --- | --- | --- | --- | --- |
| Pending/Confirmed semantics | P1, P5, P6 | A and B with domain expert | Needs clarity | Business examples + contract tests. |
| Partner API retry | P2, P3, P4 | B and C | Unverified | Timeboxed sandbox spike. |
| Integration env accounts | P3, P4 | C and ops | Blocked | Identify rights/liaison and readiness date. |
| Concurrent booking tests | P3, E2E | B and testers | Designing | Test against real transactions/constraints. |

**Do not create a disconnected “dependency backlog” that everyone assumes gets prioritized separately.** Tie dependencies to product PBIs and factor their cost/delay into ordering.

### 11.4. Coordination Meetings Cannot Replace Boundary Design

A daily cross-team sync can flag blockers, yet if every API edit forces ten consumers to change and deploy together, coupling remains high. Examine **module boundaries, versioning, contract tests, data ownership, and frequent integration**.

Conversely, creating interfaces and microservices without aligning on **what Pending means** still builds the wrong thing. **Product alignment and technical design must reinforce each other.**

### 11.5. Dependencies Need Not Force Long Sequential Chains

For instance, to deliver status lookup:

1. A and B co-write customer states: Pending, Confirmed, Rejected, Unknown.
2. B publishes the API contract and contract tests; A prototypes UI against an accurate stub.
3. C tests partner API mapping, uncovering cases where results are indeterminate.
4. Teams update contracts **early** from evidence.
5. Integrate with real backend and test failures before calling Done.

**Controlled overlapping** instead of “A finishes all UI → hands to B → C integrates last” cuts mismatch discovery time.

## 12. Scrum When Multiple Scrum Teams Build One Product

### 12.1. What the Scrum Guide 2020 Clearly States

When a Scrum Team grows too large, the Scrum Guide recommends organizing into **multiple cohesive Scrum Teams focused on the same product**. They should share the **same Product Goal, Product Backlog, and Product Owner**. If multiple Scrum Teams work together on one product, they must **mutually define and adhere to one Definition of Done**.

Key points:

- **The Product Owner is one person, not a committee**, accountable for maximizing product value and managing the Product Backlog effectively. Execution work may be delegated while ultimate accountability remains.
- **Developers** are accountable for creating the Sprint Backlog plan, executing work, quality, and daily plan adaptation.
- The **Scrum Master** helps the Scrum Team and organization use Scrum effectively, removing impediments and driving improvement.
- Each Scrum Team keeps its Scrum accountabilities and events; **one shared Product Backlog does not mean every team shares one Sprint Backlog**.

These are Scrum elements. **Additional mechanisms** such as technical syncs, contract workshops, dependency reviews, or integration boards are organizational choices, **not mandatory Scrum events**.

### 12.2. One Product Owner Does Not Mean a Bottleneck Deciding Every Detail

The Product Owner decides **Product Backlog order and transparency**. That does not require the PO to:

- Write every SQL condition or every test.
- Assign tasks to individuals.
- Approve every technical pull request.
- Unilaterally dictate architectural solutions.
- Answer every minor question without domain experts’ help.

To avoid bottlenecks, teams clarify examples, acceptance criteria, experiments, and technical details with **knowledgeable peers**. Decision rights over **value/priority** must stay clear, while **implementation** belongs to Developers’ expertise and collaboration.

### 12.3. Each Team’s Sprint Goal Contributes to the Shared Product Goal

Example **hypothetical Sprint**:

| Scrum Team | Illustrative Sprint Goal | Link to Product Goal |
| --- | --- | --- |
| **Team A** | Customers see accurate request status over slow networks in an integrated slice. | Cut booking uncertainty. |
| **Team B** | Booking flow never duplicates when identical requests resubmit. | Raise reliability. |
| **Team C** | Integration distinguishes confirmed from indeterminate partner API results. | Support accurate display/reconciliation. |

Each Sprint Goal is **an objective for that Scrum Team**, not a task list dictated by the Product Owner. If items are heavily interdependent, teams must plan early and integrate continuously so all three never report local Goals met while the Product Goal stalls.

### 12.4. Shared Definition of Done and One Integrated Increment

When multiple Scrum Teams share one product, a **shared Definition of Done** prevents A from calling Done on UI mocks, B on compiling code, and C on finished API mappings.

An illustrative integration standard might include:

- End-to-end behavior meets agreed criteria in a suitable environment.
- Critical unit, contract, and integration tests pass.
- No duplicate data or corrupted business states under retries/timeouts.
- Changes pass applicable security, permission, and quality checks.
- Contract compatibility, data, and operability considered.
- Software qualifies as a usable Increment; unfinished work is reported honestly.

**Scrum does not prescribe this exact checklist for every product.** DoD content comes from organizational standards or Scrum Teams per guidance; what matters is **no conflicting Done bars across teams on one product**.

### 12.5. Scrum Events and Coordination Touchpoints

| Opportunity | Multi-Team Focus |
| --- | --- |
| **Product Backlog refinement** | Clarify upcoming PBIs, business examples, size, and dependencies; ongoing activity, not a mandatory Scrum event. |
| **Sprint Planning** | Each Scrum Team crafts its Sprint Goal, selects PBIs, and plans work; inspects cross-team dependencies. |
| **Daily Scrum** | Each team’s Developers inspect progress toward their Sprint Goal and adapt plans; not a status report to the PO. |
| **Sprint Review** | Inspect product outcomes, stakeholder feedback, and adapt the Product Backlog as needed. |
| **Sprint Retrospective** | Improve quality and effectiveness; can surface cross-team integration/dependency issues. |
| **Extra cross-team syncs** | Use only when genuinely unblocking dependencies; avoid turning into approval layers. |

If an organization adopts a scaling framework like **Nexus**, follow that framework’s rules. Never claim “Scrum of Scrums” is a mandatory event in the core Scrum Guide.

### 12.6. Avoid Hiding Work Allocation Under “Team POs”

Someone can support refinement or represent a domain’s needs, yet if three people **independently order three “Product Backlogs” for the same product**, evaluate that conflict against single Product Owner accountability and a shared Product Goal.

If they are genuinely **three products with distinct goals and users**, separate Product Owners/Backlogs make sense. Start from **product boundaries**, not just org charts.

## 13. Kanban and Product-Level Workflow Management

### 13.1. Product Backlog Is the Selection Pool; Workflow Is Execution Flow

Even within Scrum, teams can use Kanban thinking to track work across stages. Illustrative workflow:

~~~text
Product Backlog (ordered)
        |
        v
Ready for Collaboration
        |
        v
In Progress --> Integration/Test --> Eligible for Release
        |             |                     |
        +-- Blocked --+                     v
                                    Released/Observed
~~~

**Not every item travels the same path:** spikes yield knowledge, urgent bugs follow incident paths, features need release checks. In Kanban, define **clear start/finish points, states, WIP policies, and exit criteria** for the measured flow.

### 13.2. Inter-Team Waits Are Part of Product Cycle Time

Suppose one PBI takes:

- A builds UI in 2 days.
- Waits 5 days for B’s API contract.
- B updates backend in 2 days.
- Waits 4 days for integration environment.
- End-to-end checks take 2 days.

If sequential and non-overlapping, **start-to-finish time is 15 days**, though direct hands-on work is only 6 days. Wait cost (5 + 4 = **9 days**) is a major part of delivery experience.

If A’s dashboard reports only “2 days to finish UI task,” it **misses value-delivery speed**. Product-level flow metrics must declare start and end points meaningful to users, or track time-to-release separately.

### 13.3. Limiting WIP Across Teams

If A, B, and C keep starting new work while older integrated PBIs wait, the Product Backlog may be nicely ordered while **value flow stays congested**.

Teams can set:

- Caps on **cross-team slices in progress**.
- Policies favoring finishing near-Done items first.
- Rules pulling new PBIs only when bottleneck capacity can receive them.
- Explicit blocked signals and contacts with resolution authority.
- Transparent exceptions for urgent incidents or mandatory obligations.

**WIP limits are not ends in themselves.** If set so low that critical work stalls or emergency capacity vanishes, tune them with evidence.

### 13.4. Measuring Flow at the Product Level

| Metric | Question | Caution |
| --- | --- | --- |
| **WIP** | How many items sit inside the defined workflow? | Inspect work types and blocked items. |
| **Throughput** | How many items reach the finish point per period? | Items must have understood size/type; never game tiny tickets as “success.” |
| **Cycle time** | Start-to-finish duration for completed items? | Keep boundaries consistent; do not hide release waits. |
| **Work item age** | How long have open items been in the workflow? | Exposes hard work getting neglected. |
| **SLE** | Service-level time expectation from history/agreement. | Probabilistic expectation, not a 100% promise for every case. |
| **Blocker duration** | How long items wait on APIs, reviews, environments? | Use to fix systemic limits, not blame individuals. |

If the product uses multiple boards, aggregate by **outcome slice**, avoiding **counting three teams’ internal tasks as three independent shipped features**.

### 13.5. Never Use Metrics to Force Maximum Busyness

When B is the bottleneck, A and C having fewer active tickets is an opportunity to help test, lower risk, and finish integration. **High individual utilization** is usually a poor goal in variable knowledge work; starting too much concurrently drives wait times up.

## 14. Technical Coordination: One Product Order Needs Real Integration Capability

### 14.1. “Team’s Part Finished” Does Not Automatically Create an Increment

In a multi-team product, a PBI’s status **must reflect behavioral usability**, not summed completed tasks:

~~~mermaid
flowchart TD
    PBI["PBI: Customer checks booking status"] --> API["B: Authoritative status API"]
    PBI --> UI["A: Lookup UI"]
    PBI --> PARTNER["C: Partner API status mapping"]
    API --> TEST["Contract + integration tests"]
    UI --> TEST
    PARTNER --> TEST
    TEST --> DONE{"Meets integration and quality standards?"}
    DONE -->|Not yet| FIX["Clarify bugs/dependencies and continue"]
    FIX --> TEST
    DONE -->|Yes| INC["Usable Increment"]
~~~

The diagram illustrates a PBI built across multiple people and modules. In Scrum, **it enters the Increment only when meeting the Definition of Done**. “Code merged” is insufficient if quality criteria and integrated behavior fall short.

### 14.2. Contracts Stable in Meaning, Not Just Signatures

Example API payload:

~~~json
{
  "requestId": "req-example-01",
  "bookingStatus": "PENDING",
  "confirmedAppointmentId": null
}
~~~

Payload is illustrative only. Clarify:

- Does `PENDING` mean **received** without a final outcome, or UI-side processing?
- Which state transitions can happen, and within what window?
- Can `confirmedAppointmentId` ever appear before status is `CONFIRMED`?
- On timeout, may the client safely resend the same idempotency key?
- Who holds lookup rights and which users can view info?
- How do contract versions evolve without breaking older consumers?

**A contract that compiles cleanly yet miscommunicates states can still cause severe user errors.** Shared acceptance examples and boundary contract tests are required.

### 14.3. Supporting Engineering Practices

| Practice | Multi-Team Benefit | Limit |
| --- | --- | --- |
| **Continuous Integration (CI)** | Catches cross-module/team build or test breaks early. | CI is only as good as meaningful tests and reliable envs. |
| **Contract tests** | Checks consumer/provider share boundary expectations. | Does not replace end-to-end tests or data invariants. |
| **Feature flags** | Separates some integration steps from controlled rollout. | Turning a flag off does not undo persisted transactions/events. |
| **Refactoring** | Cuts coupling where tiny PBIs touch many parts. | Protect behavior with tests and assess risk scope. |
| **TDD** | Aligns behavior, tests edge cases, enables safe restructuring. | Tests never replace dialogue with domain experts. |
| **Pairing / mobbing** | Spreads knowledge and solves hard cross-team dependencies. | Pick apt problems; never turn every task into group meetings. |
| **Integrated testing** | Proves components combine into product results. | Never defer all tests to cycle end. |
| **Progressive delivery** | Learns from real usage under safe conditions. | Needs guardrails, support, and state/data control. |

Practices tied to XP and modern engineering support Scrum or Kanban teams. **Organizations need not adopt all of XP wholesale** before using TDD, CI, or refactoring.

### 14.4. A Shared Definition of Done Is Hollow Without Execution

Writing “integration tested” on a checklist means nothing if environments are missing, partner APIs are always mocked, and nobody owns investigating failures. Teams need:

- A CI path running meaningful integration checks.
- Key invariant tests, e.g., concurrent bookings.
- Proper synthetic test data isolated from real personal data.
- Clear distinction between “release-eligible” and “released.”
- Shared build-fixing policies instead of blaming the last team.

**An ordered Product Backlog only creates value when the product can reliably ship slices.**

### 14.5. Sharing Knowledge to Avoid Invisible Bottlenecks

If only one specialist in B understands anti-duplication transactions, every feature waits on them. Consider:

- Intentional pairing on critical changes.
- Concise notes on invariants, architecture, and APIs.
- Qualified backup reviewers.
- Contract tests exposing public module behavior to outsiders.
- Narrowing PBI scope to cut concurrent edits needing that person.

**Never remove quality reviews just to cut waits.** The goal is spreading knowledge and capability, not letting unfamiliar editors break invariants casually.

## 15. End-to-End Example: One Product Backlog for Three Teams

All examples, capacities, and figures in this section are **hypothetical for learning**.

### 15.1. Product Goal and Feedback Sources

The booking platform’s Product Goal:

> “Customers can reliably book and look up consultation appointments on mobile without calling support due to missing status info.”

Over the past cycle, teams received:

1. Reports of customers **tapping Book multiple times** on slow networks.
2. QA finding a bug path creating two bookings during retry handling.
3. Support fielding many calls asking **whether bookings were confirmed**.
4. Sales wanting post-booking SMS added.
5. Customers wanting self-service **rescheduling** before sessions.
6. Partner API behavior on timeouts remaining unconfirmed.

Instead of creating six sub-lists assigned per team, the Product Owner, Developers, and domain experts identify **what must be fixed to reach the Product Goal**, blocked decisions, and how to ship a safe Increment.

### 15.2. Initial Ordered List

| Initial Rank | ID | Item | Primary Value / Risk | Involved Teams |
| --- | --- | --- | --- | --- |
| **1** | **P01** | Fix retry path capable of creating duplicate bookings, plus regression tests. | Protects data and reliability. | B, C |
| **2** | **P02** | Verify partner API timeout/idempotency contract. | Shrinks uncertainty blocking design. | C, B |
| **3** | **P03** | Provide authoritative request status for lookup. | Unlocks UX and reconciliation. | B, C |
| **4** | **P04** | Safely display and look up Pending/Confirmed/Rejected. | Customers see results, fewer retries. | A, B |
| **5** | **P05** | Track retry volume and confirmation latency. | Outcome and ops evidence. | A, B, C |
| **6** | **P06** | Basic fee-free reschedule within valid window. | Expands self-service. | A, B, C |
| **7** | **P07** | Send confirmation SMS once suitable statuses exist. | Add-on convenience; needs demand proof. | C, A |

**This order is illustrative, not an absolute rule.** P01 is assessed severe and must be fixed safely; if it is an active production incident, mitigation can start **before a formal Product Backlog ordering session**. P05 could be partially instrumented early for evidence, provided it stays aligned and avoids undue load.

### 15.3. Why Does P02 Rank Ahead of a Display Feature?

If the partner API times out after processing, the UI cannot simply show **Rejected**. Teams must verify whether the backend can query status back, resend the same idempotency key, and reconcile.

A **P02** spike can:

- Inspect API docs/contracts.
- Test repeat requests in sandbox.
- Simulate timeouts, status queries, and consistency.
- Conclude whether **evidence suffices** or an **Unknown** state must be handled.
- Update PBIs, contracts, and tests.

**P02 is not a finished customer feature**; it delivers evidence to pick a safe design and avoid building batches of wrong features.

### 15.4. Clarifying Decision Rights

| Decision | Accountable / Contributing Roles | Bounds |
| --- | --- | --- |
| Where do P01/P02/P04 rank in the Product Backlog? | **Product Owner** accountable for order, informed by Developers and stakeholders. | Urgent incidents follow safety response processes. |
| How does the status API represent Pending/Unknown? | Developers and domain experts collaborate; Product Owner clarifies value/requirements. | Engineering does not unilaterally alter business policies. |
| Which PBIs does each team pull in a Sprint? | **Developers** plan with their Scrum Team in Sprint Planning. | No assigning individual tasks from product rank tables. |
| Does the duplicate bug fix qualify as Done? | Developers verify against **Definition of Done**, safety criteria, and relevant expertise. | Never mark Done just because code compiles. |
| When to launch a pilot? | Empowered release/ops roles per product/org policy with suitable evidence. | Sprint Review is not an automatic mandatory approval gate. |

### 15.5. Sample Coordination Timeline, Not a Date Commitment

~~~text
Short learning/adaptation phase:

Team C: [P02 - test timeout/idempotency] ----> [contract/adapter clear]
Team B: [P01 - fix & test anti-duplication] ---> [P03 - status]
Team A: [prototype Pending UI w/ mock data] ---> [P04 - real API integration]
                                                       |
                                                       v
                         [Contract + integration tests + usability check]
                                                       |
                                                       v
                               [Compliant Increment, observe outcomes]
~~~

Work can **overlap** using contracts and tests, provided integration happens continuously and C immediately surfaces if P02 finds API behavior differs from expectations. A stubbed UI alone never proves P04 Done.

### 15.6. Illustrative Capacity Budget

Suppose in a two-week window, **available work capacity net of leave and recurring duties** is estimated in *person-days* per team:

| Team | Hypothetical Available Capacity | Planned Core Work | Buffer / Coordination |
| --- | ---: | --- | --- |
| **A** | 14 person-days | 5d status UI prototyping/layout; 4d integration; 3d accessibility/testing. | 2d buffer/coordination. |
| **B** | 16 person-days | 6d anti-duplication bug fix; 4d status API; 4d tests/reconciliation. | 2d buffer/incidents. |
| **C** | 12 person-days | 3d API probe; 4d adapter; 3d contract/integration tests. | 2d dependency buffer. |

Sums check: A \(5+4+3+2=14\), B \(6+4+4+2=16\), C \(3+4+3+2=12\). This is an **illustrative budget**, not a mandatory Scrum estimation method, not a promise all PBIs finish in two weeks, and must not be summed to derive an automated critical path.

If P02 yields bad news, C may spend longer on reconciliation, B shifts design, and A adjusts display handling. The Product Owner and Developers must **renegotiate scope/forecasts based on evidence**, rather than pressuring all three teams to “catch up on velocity” by cutting quality.

### 15.7. Verifying Results Instead of Counting Tickets

A useful Increment in this example can demonstrate:

- Customers submitting identical requests repeatedly never create two bookings per policy.
- Customers look up authoritative status without firing extra requests.
- Pending/Confirmed/Rejected/Unknown are expressed accurately in context.
- API and adapters pass contract and integration tests.
- Error/retry monitoring is live to learn safely in production once released.

If A marks UI Done and B marks API Done while C has not resolved timeout invariants, **the whole PBI is not integration-ready**. Product status must reflect that reality.

### 15.8. Example Observing Outcomes After One Delivery Cycle

Suppose two observation windows—**not a controlled experiment**—use consistent metric definitions:

| Hypothetical Signal | Before | After |
| --- | ---: | ---: |
| Booking sessions started | 400 | 500 |
| Sessions reaching Confirmed within 24h | 280 | 375 |
| Session completion rate | **70%** | **75%** |
| Sessions with ≥1 submit | 320 | 400 |
| Sessions with repeat submits | 80 | 64 |
| Repeat-submit rate among submitted sessions | **25%** | **16%** |
| Support contacts about confirmation | 40 | 30 |
| Verified duplicate-booking bugs | 0 | 0 |

Check: \(280/400=70\%\); \(375/500=75\%\); \(80/320=25\%\); \(64/400=16\%\). Support contacts per 100 started sessions drop from **10** to **6**, assuming classification definitions stayed constant.

**Interpretation:** Completion and repeat-submit signals look positive, yet teams changed multiple things at once, traffic volume rose, and sample mix may differ. We cannot claim P04 alone **caused the entire gain**. Zero duplicate bugs across two windows **does not prove rare race risks vanished**; testing and monitoring remain vital.

### 15.9. Product Backlog Adapts After Learning

After limited release and support observation:

- If most users still misread Pending, **copy and UX improvements stay prioritized**.
- If API timeouts happen more often than forecast, **reconciliation/observability can move ahead of rescheduling**.
- If SMS demand proves low relative to cost, **P07 can drop in rank or be removed**.
- If self-service rescheduling for common cases is validated valuable, P06 splits into safe slices.
- If a severe incident strikes, **triage and team plans adapt**.

What changes is the **path to the Product Goal**, not a rigid rule that “every team keeps its locked Sprint board regardless of new evidence.”

## 16. Adapting Priority Order When Information or Capacity Shifts

A shared Product Backlog is not a list frozen at quarter start. Order must adapt **when evidence on value, risk, dependencies, or capacity changes**, yet adaptation must stay transparent so teams are not constantly thrashing without cause.

### 16.1. Four Common Triggers

| Trigger | Example | Potential Impact | Decision to Clarify |
| --- | --- | --- | --- |
| **User feedback** | Customers still hit resend despite added spinner. | Initial UI hypothesis was incomplete. | Test status phrasing or fix API? |
| **Risk / quality** | Confirmed duplicate-booking transaction bug emerges. | Other work may yield capacity to mitigation. | Who owns the fix, which PBIs wait? |
| **Dependency** | Partner cannot query outcomes after timeout. | Reschedule slice cannot assume instant Confirmed. | Run discovery, redesign, or narrow scope? |
| **Capacity** | Team C pulled for a week onto a major incident. | Integration PBIs cannot keep prior forecast. | Reorder independent work or update forecast? |

A **product-level** shift can affect each Scrum Team’s plan. In Scrum, the Sprint Goal remains a focus-preserving commitment; when adaptation is needed, Developers and Product Owner negotiate scope without lowering quality or treating Sprint Goals as meaningless.

### 16.2. Evidence-Based Adjustment Workflow

~~~mermaid
flowchart TD
    A["New evidence or obstacle"] --> B["Identify what changed"]
    B --> C["Assess impact on Product Goal, risks, and dependencies"]
    C --> D["Inspect active PBIs, WIP, capacity, and safety bounds"]
    D --> E["Weigh options: reorder, shrink slice, run probe, hold steady"]
    E --> F["Product Owner updates Product Backlog as needed"]
    F --> G["Teams adapt execution plans appropriately"]
    G --> H["Communicate trade-offs and update forecasts"]
    H --> I["Verify via Increment and outcomes"]
~~~

Not every small change requires pulling every team into a meeting. If a critical security defect is live, incident response **fires immediately per policy**, with plans updated afterward. If editing an unstarted distant PBI, the Product Owner handles it lightly.

### 16.3. Avoiding “Priority Ping-Pong”

If every stakeholder can push their team’s ticket straight to the top without explaining trade-offs, teams suffer **constant whipsawing**. Results are usually high WIP, unfinished work, and few usable Increments.

A simple policy can include:

- Every new request states **problem, value, risk, and evidence**.
- Dedicated path for **urgent incident triage**.
- Product Owner is accountable for product PBI order and shares rationale openly.
- Developers provide **size, risk, dependencies, and completion feasibility**.
- Changing active PBIs weighs **interruption cost, Sprint Goal, and Definition of Done**.
- Significant shifts announce **both which PBI moved up and which moved down**.

**Order can change frequently when warranted; arbitrary unreasoned shuffling is not Agile adaptability.**

### 16.4. Sample Reorder Announcement

> “Partner API testing revealed timeouts can occur after a reschedule request is accepted. Due to duplicate-request risk, the Product Backlog is moving status verification/reconciliation ahead of SMS notifications. Team C will clarify API limits; Team B will protect statuses and transactions; Team A continues UX testing with contract-accurate mock data. We are not committing a reschedule release date until Unknown handling is verified. Scope and forecast impacts will be reviewed at the next checkpoint.”

The notice centers on **evidence, rationale, trade-offs, and decisions**, not just “new priority is 1.”

### 16.5. Do Not Turn Fake Deadlines into Hard Constraints

If a stakeholder says “we must have SMS by Friday” with no real consequence to slipping, clarify **actual urgency**. A binding contractual obligation differs from an internal wish. Either way, expose **minimal scope, quality risks, and trade-offs** rather than demanding overtime to mask an ungrounded plan.

## 17. Coordination Cadences and Decision Rights

### 17.1. A Lean Mechanism Keeping Teams Unblocked

There is no mandatory meeting count for every organization. A coordination cadence can include:

| Activity | Purpose | Who Needs to Attend? | Output |
| --- | --- | --- | --- |
| **Signal-based intake/triage** | Classify incidents, issues, ideas, or discovery. | Intake owner plus product/tech leads per work type. | Immediate handling or add to backlog pipeline. |
| **On-demand refinement** | Clarify near-term PBIs, dependencies, tests, slices. | Product Owner, relevant Developers/domain experts. | Items clear enough for upcoming choices; risks visible. |
| **Short dependency sync** | Unblock cross-team waits. | People **actually** part of the dependency. | Owner, next step, and check time. |
| **Sprint/flow planning** | Pick work aligned to goals and real capacity. | Per Scrum Team or active workflow roles. | Feasible plan, transparent active work. |
| **Increment & feedback review** | Learn about outcomes, quality, next steps. | Scrum Teams and relevant stakeholders. | Evidence, backlog adjustments as needed. |
| **Retrospective / flow review** | Inspect dependencies, WIP, tests, ways of working. | Affected parties within improvement scope. | A few targeted experiments with tracked outcomes. |

**Do not create a daily “sync everything” meeting** if most attendees share no dependencies. Brief meetings with the right people, clear contracts, and transparent boards outperform layered reporting.

### 17.2. Decision Rights vs. Participation Rights

| Decision | Who Holds Primary Accountability? | Who Joins to Clarify? |
| --- | --- | --- |
| Value and PBI order in Scrum | **Product Owner**. | Developers, stakeholders, users/domain experts. |
| Sprint Backlog and execution | **Developers** of the Scrum Team. | Product Owner to clarify value and scope. |
| Data protection and technical design | Developers/technical authorities; meets quality/org standards. | Business, ops, security specialists when apt. |
| Production mitigation | Per **incident process** and empowered responders. | Product Owner and coordinating teams for product impact. |
| Investment across **different products** | Organizational strategy/portfolio level. | Product owners and involved teams. |
| Halt/expand release | Empowered release/ops authority per policy. | Product Owner, Developers, support, needed stakeholders. |

Do not use this table to invent mandatory non-Scrum job titles. It highlights **defining decision points**: value choices, architectural shifts, and incident response carry different authorities.

### 17.3. Choosing “Scrum of Scrums” Intentionally

Many organizations use a cross-team exchange called **Scrum of Scrums** for dependencies and integration. It can help, yet **is not a mandatory event in the core Scrum Guide**.

It works better when:

- Concrete **dependencies and empowered actors** are listed.
- Discussion focuses on **impediments to resolve**, not reciting individual updates.
- Product value decisions are not hijacked by whoever speaks first.
- Info flows back to teams and updates Product Backlog/forecasts appropriately.

If the meeting mostly reads tool statuses without clearing dependencies, **clean up the board and discuss only blocked items**.

### 17.4. Do Not Fix Every Problem by “Adding a Coordinator”

When a feature forces three teams to edit the same schema, hiring someone to maintain a “who waits on whom” list makes problems visible yet **cannot fix architectural boundaries and data contracts**. Analyze why schema edits spread: ownership, coupling, versioning, or shared invariants.

**Organizational coordination and engineering improvements must move together.** Bottlenecks shrink via pairing and training, or cleaner API boundaries—not necessarily more approval layers.

## 18. Measuring Product-Wide Prioritization Effectiveness

A neatly ordered Product Backlog is useless if the product still fails needs, quality drops, or waits stay huge. **Measure outcomes, flow, and quality together**.

### 18.1. Three Signal Layers

| Layer | Example Signals | Question |
| --- | --- | --- |
| **Product outcomes** | Booking success rate, customer status self-lookup rate, support contacts. | Is the product solving the right major problems? |
| **End-to-end flow** | PBI cycle time to Done/integrated; wait time; throughput; work item age. | Are multiple teams moving valuable slices faster? |
| **Quality and sustainability** | Incidents, regression bugs, bad data, recoverability, on-call load. | Is speed harming customers or burning out teams? |

Metrics need **definitions, data sources, observation windows, and limits**. Never use them to rank individuals or compare teams doing different work.

### 18.2. Example Calculating Blocked Ratio

Suppose at a consistent weekly checkpoint:

- **20 PBIs** sit in the product workflow.
- **7 PBIs** are blocked on dependencies.
- Of those 7, **4 PBIs** await API contracts and **3 PBIs** await integration environments.

Snapshot blocked ratio:

\[
\frac{7}{20}\times100\% = 35\%
\]

This **does not mean 35% of total work hours were lost**: it is an **item-count snapshot**, not duration measurement. Knowing true cost requires **blocked duration, work item age, and position along the delivery path**.

### 18.3. Example Separating Throughput from Outcomes

In one week, three teams close **30 technical tasks**, yet the product finishes only **3 PBIs meeting the Definition of Done**—one security fix and two new capabilities. Never claim “we shipped 30 features.”

If next week teams close 20 tasks yet deliver 5 integrated useful PBIs without hurting reliability, results may be better depending on size, value, and quality. **Counting tasks cannot measure value** when tasks are merely internal steps.

### 18.4. Measuring Time from Decision to Value

An item may:

1. Await Product Owner clarification.
2. Get selected for development.
3. Cross multiple teams.
4. Integrate to Done.
5. Wait for release.
6. Reach users and yield outcome evidence.

Each interval asks a different question. Measuring **coding time** alone misses waits in refinement/QA/release. Measuring **request-to-release lead time** requires agreeing when “request starts” and how discovery or discarded items are handled.

There need not be one single “lead time” for every level. **State boundaries and units** for every metric to prevent misinterpretation.

### 18.5. Little’s Law and Cautious Flow Forecasting

For a stable system inside a consistent boundary, Little’s Law states:

\[
\text{Average WIP}=\text{Average throughput}\times\text{Average time in system}
\]

If product-level average WIP is **12 PBIs** and average throughput is **4 PBIs/week**, modeled average time is roughly **3 weeks/PBI**. This is **not a guarantee** every PBI finishes in three weeks; variance can be wide and systems may be unstable.

If teams “cut WIP” by pushing integration waits past the declared finish line, the math looks prettier while **users receive value no faster**. Inspect boundaries and Done criteria.

### 18.6. Combining Qualitative and Quantitative Data When Reordering

A falling completion rate could stem from scarce consultation slots, slow networks, or confusing UI. Numbers **do not name root causes alone**. Interviews, usability tests, and technical logs help. When updating Product Backlog order, expose:

- **Observed:** Which metric shifted, in which segment?
- **Inferred:** What hypothesized cause?
- **Confidence:** Is data complete, or are confounders present?
- **Decision:** Fix now, trial small, watch longer, or stop idea?

A strong Product Backlog is not an immutable rank table; it is a **map of best bets given current knowledge**.

## 19. Anti-Patterns in Managing Backlogs Across Multiple Teams

| Anti-Pattern | Symptom | Consequence | Pragmatic Adjustment |
| --- | --- | --- | --- |
| **One product, three competing Product Backlogs** | Each team prioritizes with no shared anchor. | Isolated parts finish while user journeys stay broken. | Define Product Goal, one product order source, and linked execution boards. |
| **Renaming a board “Product Backlog”** | New tool yet unchanged duties and conflicts. | Cosmetic transparency, priorities still fractured. | Clarify product boundaries, decision rights, and triage. |
| **Everything is High Priority** | Nobody states what must wait. | Capacity spreads thin; hard to decide amid risk. | Order strictly and expose trade-offs when changing order. |
| **Top-down PO task assignment** | Product Backlog becomes a developer task list. | Erodes self-organization and technical design. | PO owns value/order; Developers plan execution within accountability. |
| **One PO for the entire org regardless of products** | Unrelated apps queue into one bucket. | Muddy choices detached from specific Product Goals. | Define product boundaries before unifying backlogs. |
| **Per-team POs with separate orders for one product** | Cross-requests constantly fight for priority. | Lost unified accountability and goal clarity. | Restore single Product Owner accountability in single-product Scrum. |
| **Splitting purely by tech layer** | UI builds all screens; backend builds all APIs. | Late integration; requirement bugs caught at the end. | Slice by valuable behavior and collaborate cross-functionally early. |
| **Marking Done when team tasks finish** | Mocked UI works while real API is unsafe. | Fake % Done reporting, no Increment. | Shared integration/DoD standards and real PBI status. |
| **Over-refining distant future PBIs** | Specifying work for next year this month. | Waste; specs rot quickly. | Refine progressively by rank and uncertainty. |
| **Summing story points across teams** | A 20, B 30 → product “50 points/week.” | Forecasts lack consistent units. | Use flow data and capacity/dependency-aware forecasting. |
| **Prioritizing by stakeholder vote count** | Loudest or most popular requests win. | Low-voice yet high-risk needs get skipped. | Ground decisions in value, risk, evidence, and opportunity cost. |
| **Scoring without safety checks** | Security defect gets low Reach score and waits. | Harm and mandatory compliance breaches. | Triage incidents/obligations separately; scores aid comparing valid options. |
| **Counting spikes as shipped features** | API probe counted as usable user behavior. | Technical output mistaken for outcome. | Expose knowledge output and remaining build/verification work. |
| **Pulling new WIP whenever any team is idle** | Idle staff start new tickets while old PBIs await integration. | High WIP, climbing cycle times. | Prioritize finishing, unblocking, and managing cross-team WIP. |
| **Hiding dependencies behind “Blocked by Team B” tags** | Red flags without decisions, owners, or due dates. | Status fails to drive resolution. | State blocking condition, liaison, next step, and review time. |
| **Replacing clear contracts with long meetings** | Endless syncs interpreting APIs verbally. | High overhead, still broken at integration. | Business examples, contract tests, clear owners, targeted talks. |
| **Quarter-end big-bang integration** | Every team passes in its own sandbox. | Late risk discovery, delayed early value. | Frequent CI, integration tests, and small slices. |
| **Reordering by whoever shouts loudest** | Stakeholders inject Sprint tickets daily. | Broken Sprint Goals, heavy context switching. | Transparent intake/triage, incident lane, trade-off talks. |
| **Hitting deadlines by lowering DoD** | Skip retry tests to make a demo date. | Data/trust damage costs far more later. | Cut scope, update forecasts, never drop safety checks. |
| **Green dashboards while users get no value** | Every team 100% utilized, features unintegrated. | Local optimization, lost outcomes. | Measure Product Goal, end-to-end flow, and quality. |

### 19.1. A Shared Product Backlog Must Not Become Micromanagement

If the Product Owner must sign off on every refactor task or approve class names, the Product Backlog becomes an engineering bottleneck. The Product Owner is accountable for **maximizing value and ordering product work**; Developers own designing/adapting plans and upholding quality.

A healthy conversation sounds like:

> “Status lookup is next in order. We need a technical contract edit to handle Unknown safely; it is a prerequisite for this slice. Scope/forecast will update once the partner spike returns.”

This clarifies product impact without asking the Product Owner to dictate code details.

### 19.2. Technical Specialists’ Work Also Deserves Product-Wide Visibility

If the infra team needs to upgrade CI because every PBI waits on testing, do not force a fake “As a user, I want to run builds.” State:

- **Problem:** Integration tests regularly wait on environments, inflating cycle time.
- **Evidence:** Repeated blocked duration and environment failures across cycles.
- **Benefit:** Cuts wait times and raises verification reliability.
- **Small scope:** Fixtures and CI rules for one booking flow.
- **Criteria:** Wait time drops without degrading tests/quality.

Product Owner and Developers can weigh this against features because it **unlocks value delivery**, without pretending it is a customer-facing screen.

### 19.3. Never Compare Team Velocity as a Leaderboard

Team A builds UI, Team B protects transactions, and Team C probes partner APIs. Team A “closing more points” proves nothing about A outperforming B. Story points and velocity, if used, are **context-specific planning tools**, never universal KPIs for ranking people or teams.

Ask **how far the product advanced toward the Product Goal, which bottlenecks shrank, and whether users received safe value**. A team proving an API lacks assumed retry support can **save weeks of wasted coding**, even with zero extra story points closed.

## 20. Case Exercises and Guiding Answers

### Scenario A — Three Teams, Three Priority Ones

Team A prioritizes rescheduling UI, B prioritizes transaction refactoring, and C prioritizes SMS integration. Current Product Goal is **reliable booking and clear status lookup**. A test just caught retries potentially creating duplicate bookings.

**Questions:**

1. What goes wrong when looking only at each team’s backlog?
2. Which issue needs immediate safety triage?
3. What is a sound initial Product Backlog order?
4. What can A/C work on without inflating pointless WIP?

**Guidance:** Teams lack shared value ordering. The duplicate-booking bug requires immediate severity triage/mitigation. Next verify retry/status APIs, build status-lookup slices and clear UX; SMS awaits value evidence. A can test UI against contract-accurate mock data and C can probe partner APIs and help testing, while both coordinate with B for an integrated Increment.

### Scenario B — “Product” Defined by Org Chart

A company has two teams building a consumer booking app and one team building a standalone accounting product. Management orders all three into one Product Backlog because “same company.”

**Questions:**

1. Are there grounds to treat this as one product?
2. What must be asked before deciding?
3. How does a portfolio mechanism differ from a Product Backlog?

**Guidance:** Same company is insufficient. Inspect users, value, Product Goals, delivery/ops modes, and decision rights. A shared Product Backlog fits teams building the booking product, with a separate backlog for accounting. Portfolio level allocates investment **across products**, never managing individual coding tasks.

### Scenario C — Summing Story Points Across Teams

Team A forecasts 24 story points, B 18, and C 30 in a Sprint. A report states “the whole product will definitely deliver 72 points.” Team C uses a different point scale and must handle two API incidents.

**Questions:**

1. Why does 72 not represent comparable capacity?
2. What data works better for product-level forecasting?
3. Where should incident impact appear?

**Guidance:** Points are team-relative with no shared unit; operational duties shift capacity. Look at throughput/cycle time for consistently bounded items, distributions, dependencies, and actual availability. Incidents need a triage path while keeping their impact on forecasts and PBI feasibility transparent.

### Scenario D — WSJF Scores for Build vs. Discovery Items

A team uses relative CoD and Job Size across options:

| Item | CoD | Job Size |
| --- | ---: | ---: |
| A — Status lookup experience | 18 | 6 |
| B — Spike verifying retry API | 12 | 2 |
| C — Add icon pack | 5 | 5 |

**Questions:**

1. Compute WSJF.
2. Purely by math, what is the order?
3. Why can you not conclude B delivers more user value than A?

**Answer:** A \(18/6=3\); B \(12/2=6\); C \(5/5=1\). Heuristic order is **B, A, C**. B is discovery work **unlocking** A, not a usable user feature; scores built on relative estimates neither prove value nor guarantee delivery duration.

### Scenario E — One PBI, Three Done Statuses

UI merged, Booking API has an endpoint, and Adapter runs against mocks. Real contracts can return Unknown on timeout; no concurrency tests exist. All three teams mark their parts Done.

**Questions:**

1. Is the product-level PBI Done?
2. Which criteria and tests are needed?
3. How to reduce repeat risk?

**Guidance:** Insufficient grounds. Needs proper end-to-end Pending/Unknown handling, contract tests, idempotency, concurrency tests, access rights, and shared DoD criteria. Integrate/test early slice-by-slice and separate public PBI status from team task status.

### Scenario F — A New Stakeholder Demands High Priority

Sales demands SMS sending by week’s end while B/C are fixing Pending states and reconciliation. Zero data shows customers actually need SMS.

**Questions:**

1. Is the SMS request currently a need or a proposed solution?
2. What evidence is needed before reordering?
3. If Friday’s deadline were a real contractual obligation, what must happen?

**Guidance:** Mainly a proposed solution. Clarify users, value over current channels, cost, privacy, and impact on active PBIs. If a real obligation exists, verify authority/deadline/minimal scope, discuss risks, and adapt plans transparently—never silently lower DoD.

### Scenario G — Lingering Dependency Nobody Solves

A reschedule PBI carries **Blocked by Team C** for two weeks. Team C says it is waiting on the partner API. A manager orders two-hour daily all-hands meetings.

**Questions:**

1. What info is missing from the dependency view?
2. Will long meetings fix technical limits?
3. What is a sound response?

**Guidance:** Needs exact API questions, blocked decision, partner contact, check date, scope-cut options, and spike outputs. Targeted meetings with the right people help, yet teams must probe contracts/adapters, test sandboxes, and check if another slice can advance without false assumptions. Expose order/forecast impacts.

### Scenario H — End-to-End Latency vs. Processing Time

A slice runs sequentially without overlap: design 1 day, dev 3 days, review wait 4 days, testing 2 days, release wait 5 days.

**Questions:**

1. Total time from start to release?
2. Total hands-on processing time (excluding waits)?
3. If dev drops from 3 to 2 days, what is max lead-time impact in this model?

**Answer:** Lead time \(1+3+4+2+5=15\) days; processing time \(1+3+2=6\) days; cutting one dev day while everything else holds leaves **14 days**. Lesson: attacking **large waits** often beats squeezing coding speed alone.

### Scenario I — Three Teams Want Identical Sprint Goals

Someone proposes every Scrum Team share the exact Sprint Goal “Complete rescheduling,” even though Team A can only prototype UI, B is fixing anti-duplication bugs, and C lacks partner sandbox access.

**Questions:**

1. Does the Scrum Guide force every Scrum Team to share identical Sprint Goals?
2. How should the shared Product Goal and each team’s Sprint Goal relate?
3. What prevents teams from falsely assuming their parts are done?

**Guidance:** No rule requires identical Sprint Goals; teams on one product share Product Goal, Product Backlog, Product Owner, and DoD. Each Scrum Team sets a feasible Sprint Goal advancing the shared objective. Contracts, dependencies, and integrated Increments must stay explicit.

### Scenario J — Mid-Sprint Reordering During an Incident

Mid-Sprint, production creates duplicate bookings requiring response. Teams A/B/C were mid-way through three PBIs. A manager says “no reordering because the plan is locked.”

**Questions:**

1. What must happen immediately?
2. How should backlog decisions and Sprint plans adapt?
3. Can quality tests be skipped to protect planned PBI counts?

**Guidance:** Mitigate and protect users per policy. Product Owner and Developers clarify impacts on capacity, PBIs, Sprint Goal, and forecasts; scope can be negotiated appropriately without cutting quality. Incomplete work remains transparent—never fake Done.

### Scenario K — A “Non-Value” PBI Helping Multiple Teams Ship Faster

Teams propose automating test-data creation for the booking flow. The Product Owner worries “that’s not a user story.” History shows A/B/C PBIs wait four days on average for environments.

**Questions:**

1. Can this work appear transparently in the Product Backlog?
2. How to frame its value?
3. What would a small experiment and guardrail look like?

**Guidance:** Express it as product-capability improvement tied to wait days and unblocking PBIs. Trial sandbox fixtures on one flow and measure blocked/cycle time; guardrails cover test reliability, data security, and maintenance cost. No need to disguise it as a fake user feature.

### Scenario L — Product Backlog and Roadmap Diverge

The roadmap promises “Next quarter prioritizes self-service rescheduling,” yet the top of the Product Backlog is full of SMS work and dashboard color tweaks—with zero notice of why direction changed.

**Questions:**

1. What risk does this signal?
2. Which evidence should be checked?
3. If the Product Goal shifted, how should it be communicated?

**Guidance:** Signals broken strategy-to-choice alignment—or a justified Product Goal shift where the roadmap went stale. Product Owner and stakeholders review outcomes, data, risks, capacity, and opportunity cost; update Product Goal/roadmap/backlog per real accountability, explaining what changed and which forecasts no longer hold.

## 21. 75–90 Minute Workshop: Creating a Product-Wide Backlog and Order for Multiple Teams

### 21.1. Practice Prompt

A booking platform has three teams:

- **Team A:** Customer web/mobile experience.
- **Team B:** Booking domain, transactions, and statuses.
- **Team C:** Partner APIs, notifications, and integration.

Current state:

- Product Goal aims to cut support calls when customers book/reschedule.
- Customers report Pending messages are confusing.
- Some requests resubmit on slow networks.
- Partner API timeout contract remains uncertain.
- Proposals exist for SMS and self-service rescheduling.
- Integration tests routinely wait on data and environments.
- Every team keeps its own backlog full of “High Priority” items.

**Task:** Design a unified product view, grounded priority order, and coordination plan delivering **one safe integrated slice**.

### 21.2. Agenda

| Duration | Activity | Expected Output |
| --- | --- | --- |
| **0–10 min** | Define product boundaries and Product Goal. | One verifiable goal statement; users/teams co-creating outcome. |
| **10–20 min** | Gather and triage requests across teams. | One PBI source, deduplicated items, separate incident lane. |
| **20–35 min** | Rewrite top items by problem/outcome; slice an epic. | Five to eight PBIs with clear value and risks. |
| **35–50 min** | Debate order by value, CoD, evidence, risk, effort. | Proposed order with rationale/assumptions. |
| **50–65 min** | Draw dependency map and spot capacity bottlenecks. | Blocked PBIs, contracts to clarify, overlap options. |
| **65–75 min** | Pick early integrated slice, AC/DoD, and guardrails. | Verifiable plan without fake Done. |
| **75–90 min** | Stress-test with a surprise disruption and update forecast. | Adaptation plan when data/capacity differs from expectations. |

### 21.3. One-Page Template for Product-Level Backlog Management

~~~text
PRODUCT BOUNDARY
  Users / customers:
  Core outcome / service:
  Teams building the product:

PRODUCT GOAL
  Desired outcome:
  Evidence showing progress toward goal:

PRODUCT BACKLOG - TOP ITEMS
  ID / Behavior or outcome:
  Problem and impact:
  Evidence, unverified assumptions:
  Ordering rationale:
  Acceptance and quality criteria:
  Dependencies / coordinators:
  Slicing approach:
  Forecast direction / uncertainty level:

INTAKE AND RISK
  Need intake path:
  Incident / urgent handling:
  Decision rights and change notice method:

COORDINATION
  Shared contracts and business examples:
  Early integration / testing approach:
  WIP / blocked policy:
  Dependency review cadence:

MEASUREMENT
  Outcomes:
  End-to-end flow:
  Guardrails:
  Missing data / inference limits:

NEXT REVIEW
  Evidence to gather:
  Accountable owner:
  Review date or trigger:
  Decisions open to change after learning:
~~~

### 21.4. Sample Ordered Product Backlog

| Rank | PBI or Activity | Priority Rationale | Dependencies to Unblock |
| ---: | --- | --- | --- |
| **1** | Guard retries against duplicate bookings; related tests. | Verified data risk. | Slot-hold rules and authoritative write point. |
| **2** | Spike partner timeout/status contract. | Cuts uncertainty for next slices. | Sandbox account, API expertise. |
| **3** | Status lookup API with clear semantics. | Unlocks UX and support. | Spike output and Pending/Unknown model. |
| **4** | UI helping customers understand and check status. | Tied to Product Goal, user feedback. | Contracts, accessibility, integration tests. |
| **5** | Observe retry rate, errors, and completion. | Post-delivery learning. | Event definitions, privacy protection. |
| **6** | Basic reschedule under clear policy. | Grows self-service; needs slicing. | Cancel/hold rules and partner integration. |
| **7** | Confirmation SMS for needy segment. | Value not yet sufficiently validated. | Demand proof, cost, and privacy. |

**Another order can be equally valid** if rationale, Product Goal, or risks differ. What matters is **explaining trade-offs**, not forcing unanimous consensus on every slot.

### 21.5. Stress-Testing with a Surprise Disruption

After the workshop, the facilitator deals a card:

> “Partner API does not guarantee idempotent results on timeout. Vendor has no status-query API yet. Meanwhile, Team B loses one week of capacity to a production incident.”

Participants must:

1. Identify **which PBIs cannot safely deploy as planned**.
2. Propose **scope reductions** or **status/reconciliation design pivots**.
3. Name **independent work that can proceed** without inflating useless WIP.
4. Update **Product Backlog order and forecasts** per real accountability.
5. Draft a brief notice stating **evidence, rationale, affected items, and next check**.
6. Uphold **Definition of Done and guardrails**, forbidding false Confirmed notices.

**Guiding response:** Team C continues clarifying reconciliation options or vendor alternatives; Team B prioritizes incident mitigation and invariants; Team A prototypes Unknown UX states with synthetic data without calling the integrated PBI Done. The Product Owner updates order/forecasts and clearly states production rescheduling cannot commit until Unknown handling is safe.

### 21.6. Practice Evaluation Criteria

- Distinguishes **product from teams**, never merging/splitting purely by org chart.
- Defines an outcome-linked **Product Goal**, not just a feature list.
- Expresses PBIs as needed behaviors, risks, or capabilities.
- Order reflects **value, safety, evidence, and opportunity cost**.
- Keeps a dedicated incident lane without delaying severe bugs for scorecards.
- Describes dependencies via **blocking conditions and resolution paths**, not blaming team names.
- Delivers one **integrated, verified slice**, never substituting Done tasks for product results.
- Forecasts and communications reflect **uncertainty levels**.
- Separates Product Owner, Developers, and technical/release authorities.
- Uses outcomes/flow/quality learning to adapt the Product Backlog.

## 22. Product-Wide Prioritization Checklist

### Defining Product and Goals

- [ ] Teams building **one product** are grouped by users/value, not just org charts.
- [ ] A shared Product Goal/value direction and progress tracking exist.
- [ ] Product Backlog is ordered as the **product’s** work source, not split into conflicting priorities.
- [ ] Multiple execution boards link cleanly without uncontrolled separate priority copies.
- [ ] Roadmap, Product Backlog, and team plans are distinct in purpose, certainty, and accountability.

### Intake and Clarification

- [ ] Channels ingest needs from customers, stakeholders, ops, and Developers.
- [ ] Severe incidents triage/mitigate appropriately without awaiting backlog voting.
- [ ] Key PBIs show **problem/outcome, evidence, risk, and audience**.
- [ ] Bugs, discovery, and tech debt are not forced into fake user stories just to fit tools.
- [ ] Duplicate items merge; ungrounded ideas are clarified or parked appropriately.
- [ ] Near-term PBIs are refined enough; distant items avoid over-specification.
- [ ] Value slices and acceptance criteria align against user journeys.

### Ordering and Trade-Offs

- [ ] Rationale explains why item A sits ahead of B for the Product Goal.
- [ ] Value, risk, cost of delay, uncertainty, and effort are all weighed.
- [ ] Scoring aids discussion only; never overrides safety or mandatory rules.
- [ ] Dependencies and discovery unlocking key choices stay visible.
- [ ] Quality/tech-debt work states clear value and opportunity cost.
- [ ] Real capacity and ops load are budgeted; team story points are never summed as equal units.
- [ ] When reprioritizing, deprioritized PBIs and impact/reasons are communicated too.

### Coordination and Integration

- [ ] Near-term PBIs have a dependency map with liaisons and unblocking steps.
- [ ] Too many slices requiring the same bottleneck capacity are not started at once.
- [ ] Teams align states, data, APIs, and invariants via examples/contract tests as needed.
- [ ] Contracts are tested and integrated frequently, never waiting for quarter-end.
- [ ] Multi-team Scrum on one product shares Product Goal, Product Backlog, Product Owner, and one DoD.
- [ ] Sprint Backlogs and technical plans remain properly owned by Developers.
- [ ] PBIs are never marked Done solely on UI mocks, endpoints, or single-team tasks.
- [ ] Paths exist for incident response, security, permissions, and safe releases.

### Measurement and Improvement

- [ ] Product outcomes sit alongside flow and quality, not just ticket counts.
- [ ] Cycle time, WIP, throughput, and work item age have clear boundaries and units.
- [ ] Blocked and open items stay visible rather than hidden from dashboards.
- [ ] Velocity or story points never rank different teams.
- [ ] Forecasts expose uncertainty, dependency prerequisites, and review points.
- [ ] Disproven hypotheses or low-value features can be removed from the backlog.
- [ ] Product Owner, Developers, and stakeholders use real feedback to adapt decisions.
- [ ] Coordination improvements target **shipping integrated slices**, not merely adding meetings.

## 23. Core Takeaways

When **multiple teams co-develop one product**, the crucial question is not “how many tickets is each team busy with?”, but:

> **“Given current value, risk, and capacity, which piece of work should finish next so the whole product delivers a useful, quality outcome and learns from feedback?”**

Five principles to remember:

1. **One product goal guides choices.** Define product boundaries properly and view the Product Backlog from user outcomes, not team org charts.
2. **One clear order source, multiple execution views as needed.** Multiple boards work fine when Product Backlog and product decision rights stay unified.
3. **Prioritization is transparent trade-offs, not High/Medium/Low tags.** Value, safety, Cost of Delay, evidence, dependencies, and capacity must balance.
4. **Value arrives only when an integrated slice meets quality.** Team tasks Done do not equal a Product Backlog Item or Increment Done; contracts, tests, and Definition of Done are vital.
5. **Order must adapt as learning grows.** Use outcomes, flow, quality, user feedback, and emerging risks to revisit Product Backlog and forecasts.

**Scrum** provides Product Goal, Product Backlog, Product Owner accountability, Sprint Goals, and Increments; when multiple Scrum Teams build one product, they share Product Goal, Product Backlog, Product Owner, and one Definition of Done. **Kanban** helps manage cross-team flow, WIP, and wait times. **XP** brings TDD, CI, refactoring, and engineering practices making contract/integration changes safe.

The ultimate aim is not turning teams into queues awaiting orders, but **keeping product decisions unified, enabling proactive collaboration, and shipping small verifiable value frequently**.

### Foundational References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — Agile values prioritizing collaboration and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — frequent software delivery, daily collaboration, simplicity, and continuous improvement.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Product Goal, Product Backlog, Product Owner, Increment, Definition of Done, and multiple Scrum Teams on one product.
- [The Kanban Guide](https://kanbanguides.org/) — Definition of Workflow, WIP, throughput, cycle time, work item age, and flow improvement.
- [Scrum.org — Evidence-Based Management](https://www.scrum.org/resources/evidence-based-management-guide) — using value and value-delivery evidence to support product decisions.
- [DORA](https://dora.dev/) — reference metrics for change delivery capability, stability, and operational software quality.
- Jeff Patton, *User Story Mapping* (2014) — structuring user journeys and incremental value-delivery slices.
- Don Reinertsen, *The Principles of Product Development Flow* (2009) — product development flow thinking, queues, Cost of Delay, and economic trade-offs.
