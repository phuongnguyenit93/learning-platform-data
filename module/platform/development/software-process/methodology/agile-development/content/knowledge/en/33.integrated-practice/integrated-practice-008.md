# Designing a Kanban System with Explicit Policies and WIP Limits

## 1. Practice Objective: Turning a Task Board into a Value-Stream Management System

In the **AGILE_DEVELOPMENT** module, we studied adapting through early feedback, incremental value delivery, user stories, backlogs, Scrum, Kanban, XP, and flow metrics. This **Integrated Practice** asks you to apply that knowledge to design a **Kanban system that can be operated, measured, and improved**, rather than simply drawing three columns: To do – Doing – Done.

An online learning platform development team faces this situation:

- Every week the team starts a great deal of work, yet few features reach a state learners can actually use.
- Tickets marked "Coded" sit for days waiting for review or integration testing.
- Whenever a course-enrollment bug appears, everyone takes on urgent extra work without knowing what to pause.
- The product lead does not know when a request might finish; the whole team keeps reporting "almost done."
- Several blocked items vanish from the Doing column, making reported work in progress look lower than reality.
- Status meetings feature lots of updates yet few decisions that move work to Done.

**Your task:** Design workflow policies, a visual board, WIP limits, a pull mechanism, blocker/expedite rules, and measurement definitions so the team **cuts unfinished work, improves completion reliability, and learns from real data**.

### 1.1. Expected Learning Deliverables

By the end of this practice, learners should be able to create and explain:

1. **A value stream map** for a class of learner needs.
2. **A Definition of Workflow (DoW)** specifying start point, finish point, work item unit, and states.
3. **A Kanban board** showing the true workflow and blocked work items.
4. **Explicit policies**: state entry/exit rules, pulling work, review, quality, blockers, expedite, and replenishment.
5. **WIP limits** proposed from data and capacity rather than chosen arbitrarily.
6. **Measurement definitions** for WIP, Work Item Age, Cycle Time, Throughput, and SLE with clear units and boundaries.
7. **Feedback cadences**: when to pull work, assist aging items, inspect quality, and improve.
8. **Scenario analyses** for full WIP, blocked tickets, urgent demands, and growing review queues.
9. **An improvement experiment plan** with hypothesis, guardrails, data, and review checkpoints.

### 1.2. Completion Criteria for the Practice

A design is strong when anyone can answer without guessing:

- When is a request considered **started** and when is it **Done**?
- How many items may be in progress at each step; **do blocked items still count toward WIP**?
- When a downstream column is full, what **must** people upstream do?
- Which items qualify for urgent priority, and who holds decision authority?
- When an item ages past expectations, how does the team intervene?
- Where do learners and the Product Owner receive feedback in the workflow?
- What evidence proves a policy change improved flow **without degrading quality**?

No single diagram or fixed set of WIP limits fits every team. This guide walks through **evidence-based design and empirical adjustment**.

## 2. Distinguishing the Kanban Method, a Kanban System, and a Kanban Board

A board covered in colored cards helps visualize work, yet **by itself is not enough to form an effective Kanban system**.

The **Kanban Method** is an approach to managing and improving service delivery by visualizing work, limiting WIP, managing flow, making policies explicit, using feedback loops, and evolving improvements collaboratively based on data.

A **Kanban system** in this lesson comprises:

- **Service/Demand:** What types of requests does the team serve, and who are the customers/users?
- **Workflow:** Through which states does work pass to be considered finished?
- **Visual Board:** Represents the workflow and active work at the current moment.
- **WIP Limits:** Bounds on work that has started but not yet finished.
- **Explicit Policies:** Entry/exit conditions per state, pull rules, and exception handling.
- **Flow Metrics & Service Expectations:** Reveal pace, item aging, and predictability.
- **Feedback Loops:** Regular moments to inspect, decide, and tune how work is done.

### 2.1. Three Commonly Confused Maturity Levels

| State | What Exists? | What Is Missing? |
| --- | --- | --- |
| **Three-column task list** | Shows unstarted, in progress, finished tasks | Unclear limits, outcome ownership, and quality bar |
| **Visualized workflow** | Exposes review, testing, blocked, Done | Without policies and measurement, queues still form |
| **Managed Kanban system** | Has DoW, WIP, explicit policies, flow metrics, feedback loops | Still requires continuous evolution; no "permanently finished" model |

### 2.2. Differences from Scrum

Scrum defines accountabilities, events, artifacts, and commitments. Kanban can be used to **improve workflow inside a Scrum team**, in an operations team, or for a continuous-intake service. **Kanban does not require Sprints, story points, or a Product Owner role.**

When a team uses Scrum, WIP limits and Work Item Age help Developers focus on a **Definition-of-Done-compliant Increment**, rather than replacing the Product Goal, Sprint Goal, or Scrum events.

### 2.3. Why Is WIP Central?

If everyone starts a new item whenever they hit a snag, total WIP rises, review and testing split attention across too many items, and users wait longer for outcomes.

**WIP limits create a signal**: instead of starting more work, the team looks for ways to **finish, unblock, review, or integrate** open items. A WIP limit does not automatically guarantee faster speed; it sets a boundary that makes bottlenecks visible so the team can improve the system.

## 3. Choose the Service and Value Boundary Before Designing the Board

Never start by asking "how many columns should the board have?" before knowing which workflow items pass through and where delivery ends.

### 3.1. Illustrative Service

The **Enrollment and Learning Experience** product team is responsible for helping learners:

1. Browse and choose a free course.
2. Enroll in the course under a valid account.
3. Receive reliable confirmation.
4. Open the first lesson according to permissions.
5. Resume progress when returning to study.

**Service input:** Product Backlog Items or improvement requests clarified enough for the team to consider pulling.

**Service output:** A slice of product meeting agreed quality standards, integrated, and **usable** within system boundaries. A separate **released to production** status may be tracked if release gates differ from Definition of Done.

### 3.2. Pick Consistent Start and Finish Points

Multiple valid boundaries exist:

| Measurement Boundary | Start Point | Finish Point | Question Answered |
| --- | --- | --- | --- |
| **Development workflow** | PBI pulled into active development | PBI meets product DoD | How long to produce a Done Increment? |
| **Commitment-to-user workflow** | Request committed into the flow | Users permitted to use post-release | How long from decision to realized value? |
| **Support workflow** | Incident/ticket accepted for handling | Issue resolved per policy | How does the service handle operational demand? |

Choose **one primary boundary** for this exercise; other milestones can be tracked with supplemental metrics. If one ticket marks Done after code review and another after production deploy, Cycle Time statistics become inconsistent.

### 3.3. Example Value-Oriented User Story

> "As a logged-in learner, I want to enroll in a free course and see accurate confirmation status so I can begin studying without confusion."

This item spans UI, API, data transactions, and cross-system testing. Do not turn each technical layer into an independent PBI marked Done while the learner journey still fails.

**Principle:** Flow should aim at **verifiable outcomes**, not maximizing how many technical tickets slide across columns.

### 3.4. Clarify Stakeholders Around Demand

For this team:

- **Direct beneficiaries:** Learners, instructors, or administrators.
- **Value ordering owner (if using Scrum):** Product Owner.
- **Developers:** Those building and verifying the Increment against DoD.
- **Supporting capabilities:** Security, platform, data, and operations per authorization.
- **Dependencies:** Auth service, email service, content repository, and admin system.

Do not treat all stakeholders as holding identical authority. End users provide feedback yet do not hold unilateral authority to alter contract terms.

## 4. Mapping the Real Value Stream

Before finalizing a board, trace how **a recent PBI** moved from selection to Done. Interview the people involved, inspect tickets, PRs, and CI runs, then ask:

- Where does work sit waiting, and why?
- Which technical or authorization handoffs occur?
- Which activities can run in parallel?
- Where do mismatched requirements or API contracts typically show up?
- Is testing feedback early enough to avoid rework?
- Which steps are mandatory controls that cannot be skipped?

### 4.1. Initial Assumed Map

~~~mermaid
flowchart LR
    A["Product demand"] --> B["Clarification"]
    B --> C["Ready"]
    C --> D["UI/API/DB development"]
    D --> E["Code review & CI"]
    E --> F["Integration testing"]
    F --> G["Meets DoD"]
    G --> H["Authorized release"]
    H --> I["Learner feedback"]
    J["Partner API contract review"] -.-> D
    K["Test environment platform"] -.-> F
~~~

This diagram is not yet a Kanban board because it lacks **WIP limits**, pull rules, and blocker policies. It serves as a conversation starter to see the value stream.

### 4.2. Example Work Time vs. Wait Time

Suppose one completed PBI went through **sequential, non-overlapping** intervals:

| Stage | Active Work Time | Wait Time |
| --- | ---: | ---: |
| Behavior clarification & design | 1 day | 1 day |
| Integrated UI/API/data build | 3 days | 1 day |
| Review & CI | 1 day | 3 days |
| Integration testing & bug fixes | 2 days | 2 days |
| **Total** | **7 days** | **7 days** |

In this example, if start is when the team begins work and finish is passing testing to meet DoD, Cycle Time is:

\[
7+7=14\ \text{working days}
\]

The wait-time share on **this item** is:

\[
\frac{7}{14}\times100\%=50\%
\]

Never assume people sat idle 50% of the time. Engineers were likely working on several other PBIs while this one waited in review — precisely the high-WIP symptom worth investigating.

### 4.3. Do Not Remove a Step Just Because It Introduces Waiting

Authorization checks, migration reviews, or environment approvals may be mandatory. Prioritize **early preparation, authorized self-service, clear docs, and sufficient support** before even thinking about removing a control step.

## 5. Choosing the Work Item Unit and Demand Types

A Kanban system must define **what counts as one work item**. Mixing epics, PBIs, subtasks, and bugs in one column renders throughput uninterpretable.

### 5.1. Proposed Unit for Product Workflow

Here, the primary unit is a **product behavior slice (PBI)** small enough to move end-to-end to DoD, carrying its own ID and tracking owner.

Examples:

| ID | Item | Demand Type | Verifiable Outcome |
| --- | --- | --- | --- |
| K-01 | Free course enrollment | User story | Valid enrollment saved, accurate confirmation |
| K-02 | View enrolled courses | User story | List matches authorization rules |
| K-03 | Prevent duplicate Active enrollments | Defect / quality item | Retry/concurrency tests pass |
| K-04 | Improve path to open first lesson | Usability improvement | Learners locate first lesson reliably |
| K-05 | Upgrade auth library version | Technical risk reduction | Behavior unchanged, security/integration tests pass |
| K-06 | Production outage opening lessons | Incident | Service restored per runbook with evidence |

K-06 may belong in a **separate operational workflow**, depending on coupling and measurement needs. If both incidents and feature PBIs share a board, define **distinct classes and policies** rather than lumping everything into one SLE distribution.

### 5.2. How Should Epics and Subtasks Appear?

- **Epics / large capabilities:** Tracked in the Product Backlog/roadmap, never counted alongside small PBIs as work items.
- **PBIs:** Primary unit of value flow pulled into workflow and counted in WIP.
- **Subtasks:** Help Developers coordinate UI/API/test tasks; never summed into PBI throughput or split artificially to pad numbers.
- **Defects:** Can be separate items when tracking effort/risk; linked directly to a parent PBI if preventing it from meeting DoD.
- **Incidents:** Handled by severity and authority; may require a dedicated urgent lane.

### 5.3. Minimum Information on a Work Item Card

A card should include:

- ID, behavior-focused title, and demand type.
- Brief outcome or problem description.
- Coordinator / decision owner when needed.
- Start date per DoW and time spent in current state.
- Blocked flag, reason, who can unblock it, and next check-in time.
- Done criteria and links to appropriate verification evidence.
- Class of service / urgency per policy.

Do not turn cards into bloated bureaucratic forms. Card details must help people **decide and finish work**, not just satisfy oversight.

## 6. Designing the Definition of Workflow (DoW)

A **Definition of Workflow** makes explicit how the Kanban system operates: item types managed, start and finish boundaries, states, how items transition, WIP limits, service policies, and expectations.

For this practice, choose this workflow:

~~~text
Options/Backlog (unstarted, excluded from WIP)
    |
    v
Ready (committed for consideration, not yet pulled into build)
    |
    v  Cycle Time START point
Build & Integrate -> Review & CI -> Verify -> Done (DoD)
                                          ^
                                          |
                                     FINISH point

Blocked = tag/overlay on an item inside its active column,
never a way to remove items from WIP to shrink reported counts.
~~~

**Note on Ready:** In this example, Ready **is outside primary WIP** because Start is defined when pulling into Build & Integrate. If an organization starts measuring at Ready, it must publish and consistently apply that definition.

### 6.1. Why Not Put Every Micro-Step on the Board?

A 20-column board turns work into card-pushing theater. Only create a separate column when:

1. It represents a **meaningful work state**.
2. It has explicit entry/exit conditions.
3. Queues or specific decisions regularly occur there.
4. Making the state visible changes team behavior.

For instance, "Review & CI" gets its own column because PRs frequently wait there; if CI runs automatically inside Build with no queue, a separate column **may not be needed**.

### 6.2. Initial Draft Definition of Workflow

| DoW Component | Initial Decision |
| --- | --- |
| **Work item unit** | Product PBI/slice with ID and type |
| **Start point** | When item is pulled from Ready into Build & Integrate |
| **Finish point** | When item satisfies product Definition of Done |
| **States** | Ready, Build & Integrate, Review & CI, Verify, Done |
| **Blocked** | Overlay tag on current state; still counts toward WIP |
| **WIP limits** | Proposed 3 Build, 2 Review & CI, 2 Verify; active total 5 — explained below |
| **Pull rule** | Pull only when capacity and policies permit |
| **Work Item Age** | Measured from START to now while not yet Done |
| **Cycle Time** | Measured from START to DoD for Done items |
| **SLE** | Established from relevant historical Cycle Time distribution and updated with data |
| **Exceptions** | Blocked, expedite/incident per explicit policies |
| **Feedback** | Daily inspection of aging items, replenishment, periodic service delivery review |

### 6.3. Column Limits and Total WIP Limit Must Align

If Build ≤3, Review ≤2, and Verify ≤2, the **sum of column limits is 7**, not 5. The system can enforce **two tiers of limits simultaneously**:

- **Per-state limits:** Build max 3, Review & CI max 2, Verify max 2.
- **Total active flow limit from START to before Done:** **Max 5 PBIs**.

Thus, even if individual columns appear below capacity, the team **may not pull a sixth PBI** while total WIP sits at 5, unless an authorized exception policy applies and is logged. The total limit must not sit as decoration; it must govern pull checks.

### 6.4. Define DoD Before Using the Word "Done"

In Scrum, **DoD is the commitment of the Increment**, not a subjective customer-liking checkbox. Here, Done requires:

- Code integrated and tested to standard.
- Acceptance examples suitably verified.
- Relevant unit, integration, and contract tests passing.
- Zero unresolved mandatory data or authorization bugs.
- Necessary operational docs and observability updated.
- Increment usable alongside prior work.

**DoD must comply with applicable organizational standards.** If multiple Scrum Teams share one product, they share **one unified DoD**. Never declare Done while a mandatory check is missing; neither assume you must wait for Sprint Review to be Done.

## 7. Drawing the First Kanban Board with Clear WIP Limits

### 7.1. Illustrative Active Board

| Ready (not counted in WIP) | Build & Integrate (≤3) | Review & CI (≤2) | Verify (≤2) | Done |
| --- | --- | --- | --- | --- |
| K-06 — Improve course search | **K-01** — Enroll, 5d | **K-02** — Enrolled list, 7d | **K-03** — Anti-duplicate, 8d | K-00 — View course details |
| K-07 — Progress report | **K-04** — Navigation, 2d | **K-05** — Library upgrade, 4d | | |
| K-08 — Clearer error notices | | | | |

Current **WIP is 5 PBIs**: 2 Build + 2 Review + 1 Verify = 5. Total WIP has reached its ceiling even though Build is below 3.

**Do not pull K-06 into Build** just because Build has an open slot. Total WIP must first drop by finishing an item through DoD or invoking an authorized exception.

### 7.2. When K-03 Meets Done

Suppose K-03 passes DoD:

- Move K-03 to Done.
- Total WIP drops from 5 to 4.
- Check whether downstream items need pulling into Verify.
- If no higher-priority downstream pull remains and total WIP stays below 5, a Ready PBI **may** be pulled into Build per policy.

**Do not automatically pull K-06** if it fails Ready criteria, lacks data permissions, or the team needs hands to review K-02.

### 7.3. When Review & CI Holds 2/2 Items

Do not push K-01 from Build into Review without an open slot. Consider these responses:

1. Help complete review/CI on K-02 or K-05.
2. Break up large PRs and fix failing tests blocking movement.
3. Pair to advance an item into Verify when eligible.
4. If one sole reviewer creates a bottleneck, introduce pairing, authorized backup reviewers, or automated checks.

**Never add an unlimited "Review Pending" buffer column** just to clear Build; the queue remains and becomes harder to see.

### 7.4. Pull Flow Visualization

~~~mermaid
flowchart LR
    A["Options / Ready"] -->|"Pull when total WIP has room"| B["Build & Integrate<br/>WIP ≤3"]
    B -->|"Review has slot"| C["Review & CI<br/>WIP ≤2"]
    C -->|"Verify has slot"| D["Verify<br/>WIP ≤2"]
    D -->|"Meets DoD"| E["Done"]
    F["Total active WIP from Build to Verify ≤5"] -.-> B
    F -.-> C
    F -.-> D
    G["Blocked: overlay tag, still counts in WIP"] -.-> B
    G -.-> C
    G -.-> D
~~~

Arrows labeled **pull** indicate downstream readiness to accept work, not merely an upstream engineer dragging a card to look busy.

## 8. Writing Explicit Policies for Every State

**Explicit policies** publicly state how work actually moves. A good policy is concrete enough that two newcomers treat similar items consistently, yet concise enough that everyone reads it.

### 8.1. Ready Policy

A PBI enters Ready when:

- User problem or story is clearly understood enough for consideration.
- Key acceptance examples are clear enough to start safely.
- Significant dependencies and data risks are identified.
- No mandatory pre-start approval is missing.
- The PBI is right-sized or sliced cleanly, not a vague epic.
- Priority order is confirmed by the value owner.

**Do not demand perfect specification** before entering Ready. "Clear enough to start safely and learn" beats waiting for zero uncertainty.

### 8.2. Build & Integrate Policy

**Entry:** PBI is in Ready; total WIP and Build WIP allow; team has needed capability.

**While in state:**

- Developers collaborate across UI/API/DB/tests.
- Keep PRs small, integrate frequently, and watch CI feedback.
- Tag blocked when waiting on environments, info, or decisions; assign someone who can unblock it.
- Never split one item into fake WIP cards to dodge limits.

**Exit:** Core behavior built with sufficient evidence for review; Review has a slot; remaining gaps are stated transparently.

### 8.3. Review & CI Policy

**Entry:** Scoped change ready, CI runnable, reviewer assigned, and Review WIP has space.

**While in state:**

- Reviewer checks correctness, risk, and maintainability.
- CI runs required builds and test suites.
- If fixes are needed, the item may return to Build per policy while keeping its WIP slot and Age.
- API/data contract questions go directly to relevant peers instead of waiting for next week's meeting.

**Exit:** Required review and CI pass; no blockers prevent moving to Verify.

### 8.4. Verify Policy

**Entry:** Review/CI green, test environment and test data valid, Verify has a slot.

**While in state:**

- Verify acceptance examples, permissions, retries, integrations, and risk-based checks.
- Record failed test runs as evidence; never endlessly rerun hoping for green.
- Defects found route the item back appropriately; never mask with Ready/Done labels.

**Exit:** **Full applicable DoD satisfied**; integrated Increment usable.

### 8.5. Done and Release Policy

**Done** occurs when a PBI satisfies DoD at the defined boundary. Record completion timestamp for Cycle Time and throughput.

**Release** may happen alongside or after Done under operational release policies with distinct milestones and permissions. Sprint Review is not a default release gate. If contractual acceptance applies, maintain a separate process and **never equate "Done" with "Contract Accepted."**

### 8.6. Summary State, Entry/Exit, and Full-Column Actions

| State | Entry | Exit | When Column Is Full |
| --- | --- | --- | --- |
| Ready | Clear value and risk enough to start | Pulled into Build by capacity | Selectively refine; do not push new WIP |
| Build | Column and total slots open; PBI Ready | Integrated change ready for review | Assist aging items; stop starting more |
| Review & CI | Slot open; clear PR and test inputs | Review and CI pass per policy | Review oldest items; help unblock CI failures |
| Verify | Slot open; verifiable integrated build | Meets DoD | Finish tests; resolve test data or flaky checks |
| Done | DoD evidence verified | N/A for this workflow | Observe downstream release/outcomes separately |

## 9. Pull Policy and "Stop Starting, Start Finishing"

**Pull** means more than dragging a card with a mouse. It means admitting new work only when downstream capacity can carry it to completion, rather than stuffing queues.

### 9.1. Working Right to Left

During a daily Kanban check-in, inspect the board from Done backward to Build:

1. Which item in Verify can reach DoD today?
2. Does Review/CI hold items waiting too long or needing help?
3. Is anything in Build ready to move yet blocked by a full downstream column?
4. Is there room under total WIP?
5. If yes, which Ready item offers highest value with manageable risk per priority policy?

This is an **operational heuristic**, not a rule forcing everyone downstream regardless of skill or security permissions.

### 9.2. When an Upstream Column Has a Slot While Downstream Is Full

**Starting fresh work solely to utilize nominal capacity is discouraged.** Instead, team members can:

- Pair on pending reviews and verification tests.
- Prepare test data, tooling, or automation to move older items forward.
- Pair to eliminate single-expert bottlenecks.
- Fix CI flakiness or gather inputs for a blocked item.
- Perform non-WIP work allowed by policy, such as cross-skilling around the bottleneck.

If someone lacks security clearance to approve a sensitive review, they must not bypass access control; **coordinate with authorized reviewers or improve PR inputs**.

### 9.3. When an Item Is Too Large

A PBI reading "Build full course management system" can lock up WIP for a month. Slice into **value-delivering vertical slices that independently reach DoD**, such as:

- Display public course catalog.
- Enroll in a free course.
- View my enrolled courses.
- Open first lesson with authorization check.

Never slice horizontally into "system frontend," "system backend," and "system database" and declare each layer a user-ready Increment.

### 9.4. When Required Skills Are Unavailable Today

If the top Ready PBI needs a schema migration but no authorized approver is available today, **do not pull it just to fill Build**. Clarify the dependency, pull another eligible Ready item, or schedule the authorized review first.

## 10. WIP Limits: Grounded Experimental Bounds

WIP limits are **behavioral policies designed to aid learning about the system**, not sacred constants pulled from a textbook table.

### 10.1. Why Not Start with "Two Items Per Person"?

Headcount does not equal flow capacity:

- Single items often require multi-person collaboration.
- Specialized reviews or verifications carry specific permissions.
- Items vary widely in size and uncertainty.
- Incidents, maintenance, and leave occur continuously.
- External cross-team queues exist.

Per-person WIP ratios are merely **initial guesses**; observe whether a limit accelerates completion or induces artificial gridlock.

### 10.2. Three Ways to Set Initial Limits

**Approach A — From baseline pain points:** Measure average/peak WIP, Work Item Age, review queues, and throughput. Gradually lower open slots to test whether completion improves.

**Approach B — From bottleneck capacity:** If Verify realistically handles two items concurrently at quality, cap Verify ≤2 and improve upstream readiness to avoid pileups.

**Approach C — From team size adjusted to reality:** Start high enough for effective collaboration, then monitor blocked time, flow, and quality; never treat a formula ratio as universal law.

### 10.3. Proposed Experimental WIP Policy

| Scope | Trial Limit | Initial Rationale | Signals to Watch |
| --- | ---: | --- | --- |
| Build & Integrate | 3 | Encourages Developer pairing over excessive parallel PBIs | Build Age, PR size, wait time |
| Review & CI | 2 | Constrains review backlog and focuses attention on broken CI | Queue age, CI failures |
| Verify | 2 | Prevents end-loaded testing bottlenecks | Test lead time, blockers |
| **Active Total** | **5** | Cuts system-wide multitasking | Total WIP, Cycle Time, throughput |

These are **trial bounds**, not proven optima. Schedule review checkpoints and define exception rules upfront.

### 10.4. When Column Limits and Total Limit Conflict

Example:

- Build 2/3.
- Review 2/2.
- Verify 1/2.
- Total WIP 5/5.

Although Build and Verify have open column slots, **pull nothing new** because the total cap is reached. Advance existing items per pull rules, swarm to finish work, or follow documented exception criteria.

### 10.5. A WIP Limit Is Not a Quota to Keep Full

A cap of 5 means **do not exceed 5 under normal operations**, not "maintain 5 cards at all costs." When finishing three key PBIs or mitigating a security incident, running at WIP 2–3 is completely healthy.

**The goal is flowing work to done outcomes**, not maximizing card slots.

## 11. Blocked Policy: Blocked Work Is Still Started Work

A classic anti-pattern occurs when a blocked PBI gets pushed back to Ready or moved into an uncounted "Blocked" column so people can pull fresh work. That **artificially deflates reported WIP**, hides item aging, increases unfinished inventory, and multiplies context switching.

### 11.1. Default Rules for This Practice

- Any PBI past START **continues counting toward WIP** until Done, even while blocked.
- **Work Item Age keeps ticking** throughout blocked periods.
- Keep the card in the column where it stalled, labeled clearly with reason and blocked timestamp.
- Assign an **unblocking owner** and a **next check-in**, rather than slapping on a red sticker and forgetting it.
- Once unblocked, advance the item per policy and risk/value priority.
- To discard an item, use an **explicit cancellation policy** with audit trail and exclude canceled work from Done throughput.

### 11.2. Sample Blocked Card

~~~text
ID: K-02
Title: Enrolled courses list
Workflow: Review & CI
Started: Working day D1
Work Item Age today: 9 working days
Blocked since: D6
Reason: Enrollment API changed meaning of "ACTIVE" status
Impact: Permission checks and UI verification unreliable
Who can unblock: API representative + Enrollment team Developers
Next action: Align response contract and add contract test
Next check-in: Next Daily Kanban
Interim option: Test non-dependent parts with synthetic data;
                never mark PBI Done if DoD requires real API verification.
~~~

Avoid putting personal addresses, sensitive PII, or real learner records onto cards whose board permissions are broad.

### 11.3. When Total WIP Hits 5/5 and One Item Is Blocked

Example:

| Item | State | Age | Blocked? |
| --- | --- | ---: | --- |
| K-01 | Build | 5d | No |
| K-02 | Review & CI | 9d | **Yes** |
| K-03 | Verify | 8d | No |
| K-04 | Build | 2d | No |
| K-05 | Review & CI | 4d | No |

Total WIP remains **5**, not 4. Logical next priorities:

1. Check whether K-03 can reach DoD today.
2. Unblock K-02 with the authorized API contact.
3. Assist review/CI on K-05 so it can advance once Verify opens.
4. **Do not** pull K-06 from Ready into Build just to "avoid idleness."

If a blocker stalls extraordinarily long, the team may review policy or transparently return/pause the item under recorded rules, understanding its impact on flow metrics and commitments. Never use pausing as a daily trick to bypass WIP limits.

### 11.4. When Blockers Sit Outside the Team

A partner API lacking a sandbox environment cannot be fixed unilaterally by Developers. Clarify:

- Decision authority and escalation path.
- Concrete exit criteria proving the dependency is resolved.
- Authorized risk-reduction work achievable in the meantime.
- Contractual or Sprint Goal milestones exposed to delay.
- Thresholds when the Product Owner or contract owner must pivot.

**Never blame individuals solely from high Work Item Age.** Aging signals system behavior, not an individual scorecard.

## 12. Expedite Policy: Handling True Emergencies Without Calling Everything Urgent

A learner locked out of courses or an active cross-account data leak requires immediate response. Kanban must accommodate genuine urgency while keeping **impacts on regular work transparent**.

### 12.1. Distinguish Urgency from Importance

**Important:** a high-value capability helping many learners start courses smoothly.

**Urgent:** delaying action causes active or imminent harm to escalate sharply — e.g., an actively exploited vulnerability or severe production outage.

A valuable recommendation feature without a hard date does not automatically qualify for expedite.

### 12.2. Recommended Expedite Policy

1. Only incidents or risks classified under **pre-agreed severity and authority rules** enter the expedite lane.
2. Allow **at most one expedite item at a time**, unless formal crisis response explicitly dictates otherwise and documents it.
3. Define upfront who can invoke expedite, notification paths, and how support is mobilized.
4. Once invoked, **explicitly record which items are paused/interrupted** and adjust forecasts.
5. Expedite items must still pass applicable safety/quality checks; live incidents follow incident response protocols.
6. Afterward, inspect root cause, interruption cost, and preventive improvements.

### 12.3. Does Expedite Count Toward WIP?

**Yes — by definition it is started active work.** In this practice model, you might define:

- Normal WIP limit: 5.
- One explicit **overflow expedite slot (max 1)**, activated only under authority.
- When invoked, **actual total WIP may reach 6**, reported transparently as 5 normal + 1 expedite.
- Never allow two expedites merely by recoloring another card.
- Post-incident, return to normal limits and recover interrupted work.

This is an **illustrative policy**, not rigid Kanban dogma. Some teams require an expedite to displace an active normal slot; either choice works provided accounting and behavior stay explicit with zero "invisible work."

### 12.4. When Expedite Is Not Warranted

A manager writes: "Make this urgent, I need a demo tomorrow," absent real emergency impact under policy. Discuss value with the product owner, adjust Ready ordering, or agree on authorized trade-offs; **never casually break WIP limits**.

### 12.5. When Incidents Affect Real Users

Follow **incident response** and production/security permissions immediately: contain blast radius, safeguard data, evaluate rollback, log evidence, and recover. Never wait for Daily Kanban or Sprint Review to respond. Kanban creates flow visibility; it does not override operational safety duties.

## 13. Class of Service Policies for Rational Ordering

A Kanban system can apply **classes of service** to articulate expectations and handling policies for different demand profiles. This is a policy tool, not a rigid quota requiring four categories everywhere.

### 13.1. Four Reference Classes

| Class | Purpose | Example | Policy |
| --- | --- | --- | --- |
| **Standard** | Most value-delivering PBIs in priority order | Course search improvement, lesson open | Pull when slot opens; apply standard SLE |
| **Fixed Date** | Work tied to a concrete date or external milestone | Features needed for cohort launch day | Inspect deadline risk, resolve dependencies early; label alone guarantees nothing |
| **Expedite** | Genuine emergencies based on escalating harm | Severe production authorization leak | Follow Section 12 rules; log impact on regular flow |
| **Intangible / Improvement** | Risk-reducing work easily postponed forever | Stabilizing flaky CI tests, targeted refactoring | Deliberately allocate capacity and measure outcomes |

### 13.2. One SLE Cannot Fit Radically Different Work

A critical outage follows a very different response pattern than a standard UX enhancement. Mixing them into one Cycle Time distribution produces a misleading global P85. Separate metrics by **workflow, work type, and sufficiently comparable service expectations**.

### 13.3. Fixed Date Does Not Mean "Wait Until the Last Week and Sprint Hard"

When delivery must be ready for launch day:

1. Clarify exact Done and release criteria.
2. Map external dependencies and their lead times.
3. Monitor Work Item Age, probabilistic forecasts, and early risk signals.
4. Finish a usable quality slice ahead of the date where feasible.
5. Escalate early if hard dates face jeopardy.

A Fixed Date sticker **creates neither extra capacity nor permission to alter contracts**.

## 14. Designing Replenishment Policy: When and What to Pull

**Replenishment** determines which clarified items become eligible and get selected into the system within capacity. Without it, whoever shouts loudest drives WIP and crowds out long-term value.

### 14.1. Questions at Replenishment

- What do the Product Goal and current user needs prioritize?
- Which PBIs are clear, small enough, and eligible next?
- Do both total WIP and column caps leave room?
- Does the work class carry special SLE or policies?
- Would pulling a dependency prematurely block downstream flow?
- Should a large item be sliced before pulling rather than committing an epic?
- Should CI/quality improvements be prioritized to prevent upcoming bottlenecks?

### 14.2. Sample Replenishment Decision

~~~text
Replenishment on Day D:
  Total WIP: 4/5
  Build: 1/3, Review: 2/2, Verify: 1/2

Ready by priority:
  K-06 Improve course search
  K-07 Progress report
  K-08 Clearer error notices

Decision:
  Hold K-07 since report test data is missing.
  Assist Review first because it is full and holds an aging item.
  If K-03 finishes Done today, reconsider pulling K-06.
  Value owner and Developers align backlog updates.
~~~

**Having an open WIP slot is necessary, not automatically sufficient.** If Review is choked, starting fresh work in Build simply worsens congestion.

### 14.3. Replenishment Cadence Does Not Have to Mirror Sprints

Teams can replenish weekly, on-demand as slots open, or when major priorities shift. **No fixed schedule is mandatory.** For Scrum teams, the Product Owner manages the Product Backlog effectively while Developers self-manage work toward the Sprint Goal.

## 15. Daily Kanban: Managing Flow Around the Board, Not Status Roll Call

Daily flow synchronization can be brief, yet must produce **decisions that advance items toward Done**.

### 15.1. Useful Prompts

1. Which items can reach DoD today?
2. Which downstream columns are full, and which items need help?
3. Which active items have the highest Work Item Age, and why?
4. Are there new or lingering blockers needing escalation?
5. Is an active expedite impacting normal work?
6. Did anything violate WIP limits or reveal an unclear policy?
7. Is there safe capacity to pull new work, or should we swarm to finish first?

### 15.2. Walk the Board Right to Left

~~~text
Done <- Verify <- Review & CI <- Build & Integrate <- Ready

Inspect completion opportunities on the right first,
before deciding whether capacity allows pulling from the left.
~~~

Physical proximity to a whiteboard is unnecessary. Distributed teams need only a shared, accurate digital board paired with timely sync/async communication.

### 15.3. Illustrative Dialogue

> **Facilitator:** "K-03 has sat in Verify for 8 days. What's blocking Done?"
>
> **Developer:** "Concurrency tests pass, yet timeout retries still leave inconsistent DB state."
>
> **Facilitator:** "Who can pair on transactions and test verification? Meanwhile Review is 2/2; hold off on pulling new PBIs."
>
> **Second Developer:** "I can pair on the DB constraints. K-05 in Review only has a flaky CI check left; I'll follow up right after."
>
> **Product lead:** "K-06 stays in Ready; I agree to wait so we lock down reliable enrollment first."

The conversation yields **action and swarming**, not scorekeeping over who looks busiest.

### 15.4. Running Daily Scrum and Daily Kanban Together

For Scrum teams, **Daily Scrum is the required event** where Developers inspect progress toward the Sprint Goal and adapt the Sprint Backlog. Developers can **weave the Kanban board and flow questions straight into Daily Scrum**, avoiding redundant daily meetings.

Never turn Daily Scrum into a compliance inspection led by management; Developers self-manage how they run it.

## 16. Multi-Level Feedback Loops

A Kanban system remains effective long-term only when **feedback loops tune policies as data and needs shift**.

### 16.1. Reference Cadence Overview

| Feedback Loop | Core Question | Potential Frequency | Output |
| --- | --- | --- | --- |
| **Daily flow inspection** | What can finish today; where is work stuck? | Daily or as needed | Swarming, unblocking, disciplined pulling |
| **Replenishment** | Which PBIs next maximize value? | When slots open or periodically | Clarified Ready items, transparent priority |
| **Service delivery review** | Is delivery stable and meeting expectations? | Every few weeks or data-driven | Inspect Cycle Time, throughput, age, SLE, quality |
| **Risk / operations review** | Which dependencies, incidents, or capacity risks loom? | Risk-driven | Decisions and escalations |
| **Strategy / product review** | Are product direction and value priorities still sound? | Product cadence | Demand alignment, classes of service, capacity allocation |
| **Operations / retrospective** | Which policies cause drag or help improvement? | Reasonable cycle | Trial one policy change and verify |

These loop names are **design choices**. Small teams need not hold six separate meetings; related questions can merge into fewer sessions whenever the right people attend with enough time.

### 16.2. Every Feedback Loop Needs Decisions

Staring at a CFD and concluding "looks like last week" changes nothing. Clarify:

- What did we observe?
- What evidence supports it?
- What is our causal hypothesis?
- What policy tweak will we test?
- What are our guardrails and review date?
- Who owns resolving or escalating dependencies?

### 16.3. Never Weaponize Flow Metrics Against Individuals

An aging item might stem from an external partner sandbox delay, missing test data, or unclear requirements. Flow metrics diagnose **system stability**, never individual developer rankings.

## 17. Measuring WIP Consistently at a Point in Time

In our workflow, **WIP at time T** equals the count of PBIs that crossed START and have **not yet reached Done**.

### 17.1. Board Snapshot Dataset

| Item | State | Started? | Done? | Counted in WIP? |
| --- | --- | --- | --- | --- |
| K-01 | Build | Yes | No | **Yes** |
| K-02 | Review, blocked | Yes | No | **Yes** |
| K-03 | Verify | Yes | No | **Yes** |
| K-04 | Build | Yes | No | **Yes** |
| K-05 | Review | Yes | No | **Yes** |
| K-06 | Ready | No | No | **No** |
| K-00 | Done | Yes | Yes | **No** |

**WIP = 5**, including **one blocked item**. Never subtract blocked items from WIP.

### 17.2. Common Counting Mistakes

- Counting UI, API, and DB subtasks plus the parent PBI as four WIP items.
- Counting Ready items prior to START inside WIP when DoW excludes Ready.
- Dropping blocked items from WIP to make column numbers look smaller.
- Holding DoD-complete items in Verify waiting for Sprint Review, distorting Cycle Time boundaries.
- Mixing dissimilar incidents and PBIs into unsegmented throughput charts.

### 17.3. Average WIP Differs from Snapshot WIP

WIP at D10 is 5; that is not automatically the **monthly average WIP**. Computing average WIP requires time-series snapshots or proper sampling across consistent working calendars and boundaries.

One snapshot alone never proves a system continuously stayed at 5.

## 18. Work Item Age: The Strongest Signal for Unfinished Work

**Work Item Age** measures elapsed time from START until now for any item that is **not yet Done**.

Do not confuse it with:

- **Cycle Time:** Computed only for Done items.
- **Lead Time:** Often measured from request/commitment to live availability; must be explicitly defined.
- **Time in column:** Time spent in the current column alone, not total active age.
- **Percent complete:** An age of 9 days does not imply a PBI is 90% finished.

### 18.1. Practical Aging Table

Assume primary WIP carries a reference SLE of **85% of items completing within 10 working days**.

| Item | Age | State | vs. 10-Day Benchmark | Question to Examine |
| --- | ---: | --- | ---: | --- |
| K-01 | 5d | Build | 50% of threshold | Are any blockers forming? |
| K-02 | 9d | Review, blocked | 90% of threshold | Unblock API contract and assist review |
| K-03 | 8d | Verify | 80% of threshold | Prioritize remaining tests for DoD |
| K-04 | 2d | Build | 20% of threshold | Continue if not delaying older items |
| K-05 | 4d | Review | 40% of threshold | Address CI / flaky checks |

The percentage column represents **Age / SLE threshold**, showing proximity to the benchmark — **never completion progress or probability of finishing**.

### 18.2. Why Must K-02 Receive Immediate Focus?

K-02 stands at Age 9 days and blocked in Review. Pulling a fresh item from Ready today leaves K-02 aging further while learners keep waiting. Ask:

- What exactly is the dependency?
- Can the API contract be aligned today?
- Who can pair or review right away?
- Are remaining checks genuine requirements or test flakiness?
- Does this threaten the Product Goal or a milestone?

### 18.3. Never Compute "Remaining Time = SLE − Age"

With Age 12 days and P85 SLE 10 days, writing "remaining -2 days" makes zero mathematical sense. Once an item survives to day 12 unfinished, its remaining-time distribution **is conditional on still being open**, not derived by subtracting a Cycle Time percentile.

An SLE is neither a hard deadline nor a physical upper limit; it is a **probabilistic service expectation rooted in data and policy**.

### 18.4. Aging WIP Chart

An Aging WIP chart plots workflow columns along the horizontal axis and **unfinished item age** vertically, overlaid with historical percentile or SLE reference bands.

The chart exposes where aging items sit; it does not diagnose root causes on its own. Combine visual signals with **blocker tags, complexity context, item type, and direct team conversation**.

## 19. Cycle Time: Measuring Completion Without Hiding Open Work

Under the sample DoW, Cycle Time runs from **pull into Build** to **satisfying DoD**.

### 19.1. Sample Dataset of 20 Done PBIs

Sorted Cycle Times in working days:

~~~text
2, 3, 3, 4, 4, 5, 5, 5, 6, 6,
6, 7, 7, 8, 8, 9, 10, 11, 13, 18
~~~

This dataset is fictional. In practice, confirm item comparability and consistent timestamp hygiene.

### 19.2. Nearest-Rank Percentiles Step by Step

With \(n=20\) items:

**Median:** Ranks 10 and 11 are both 6; median equals **6 working days**.

**Nearest-rank P85:**

\[
r_{85}=\lceil 0.85\times20\rceil=\lceil17\rceil=17
\]

The 17th value is **10 days**.

**Nearest-rank P95:**

\[
r_{95}=\lceil 0.95\times20\rceil=19
\]

The 19th value is **13 days**.

| Metric | Sample Value | Meaning |
| --- | ---: | --- |
| Median | 6 days | Half the sample finished in ≤6 days |
| P85 | 10 days | 17/20 sampled items finished in ≤10 days |
| P95 | 13 days | 19/20 sampled items finished in ≤13 days |
| Max | 18 days | At least one long-tail item occurred |

### 19.3. Do Not Read P85 as an Individual Guarantee

Within the sample, \(17/20=85\%\) finished in ≤10 days. That does not mean **every future PBI holds an exact, independent 85% probability**, especially when WIP, staffing, complexity, work types, or external dependencies shift.

Alternative interpolation formulas yield slightly different percentiles; this guide uses **nearest-rank** for clarity.

### 19.4. Survivor Bias Among Completed Items

Studying only Done items' Cycle Time while ignoring open WIP sitting at 16–25 days paints a falsely rosy picture.

**Always inspect Work Item Age alongside Cycle Time**, particularly ahead of Product Goal milestones or fixed-date events.

## 20. Establishing a Grounded Service Level Expectation (SLE)

In Kanban, a **Service Level Expectation** states a probabilistic forecast for how long an item takes to traverse the defined workflow.

### 20.1. Trial SLE from the Sample

From the 20 Cycle Times above, the team can formulate:

> **Initial Standard PBI SLE:** Roughly 85% of items complete from Build pull to DoD within **10 working days or less**, based on 20 recent comparable items under current workflow boundaries.

This is a **service expectation**, not a contractual SLA or fixed promise. State the item class, boundaries, units, and data source clearly.

### 20.2. When Historical Data Is Sparse

State a **provisional expected SLE** flagged explicitly as uncalibrated until enough consistent historical data accumulates. Never fabricate a precise P85 from three tickets or gut guesses like "two days per developer."

### 20.3. When Lowering WIP Has Not Yet Reflected in History

Cutting WIP may reshape future Cycle Time, yet **does not retroactively alter past data**. Keep the existing SLE as a temporary baseline while collecting fresh post-change observations consistently.

### 20.4. When Item Classes Differ Sharply

Critical incidents or complex migrations behave differently from routine user stories. Separate classes when operational behavior and distributions genuinely diverge — never split categories simply **to make an SLE chart look prettier**.

### 20.5. Responding to Items Approaching or Exceeding SLE

- Inspect Work Item Age and blocked status.
- Swarm around items close to Done.
- Diagnose systemic constraints: review capacity, environments, test data, dependencies.
- Communicate schedule risks early to the Product Owner and stakeholders.
- Log insights for the next service delivery review.

**Never "meet SLE" by weakening DoD, pushing tough cards back to Ready, or closing incomplete tickets.**

## 21. Throughput and Forecasting Under Variability

**Throughput** counts items reaching Done per time interval under DoW. When forecasting, remember item counts alone mask differences in size and demand type.

### 21.1. Six-Week Sample Data

~~~text
Week 1: 3 PBIs Done
Week 2: 5 PBIs Done
Week 3: 4 PBIs Done
Week 4: 2 PBIs Done
Week 5: 6 PBIs Done
Week 6: 4 PBIs Done
~~~

Mean throughput:

\[
\bar T=\frac{3+5+4+2+6+4}{6}=4\ \text{PBIs/week}
\]

With 16 comparable PBIs remaining, dividing \(16/4=4\) weeks gives a **rough reference figure**, not a firm date. Actual weekly counts fluctuated from 2 to 6 PBIs alongside dependencies and DoD gates.

### 21.2. When to Run Simulations

Given representative historical data, **Monte Carlo forecasting** simulates completion distributions from throughput samples:

1. Sample historical throughput from comparable periods.
2. Specify remaining item count and Done criteria.
3. Simulate thousands of future weekly sequences under stated assumptions.
4. Record the week when the target count is reached in each trial.
5. Summarize percentiles while stating model limitations clearly.

Never announce "85% certain to ship in 4 weeks" from a simple arithmetic mean. Forecasts guide **decisions under uncertainty**, not rigid promises.

### 21.3. Higher Throughput Is Not Automatically Better

A team can inflate throughput by splitting trivial slices devoid of end-to-end value, dropping tests, or cherry-picking easy tickets. Read throughput alongside:

- **Increment completeness / DoD adherence.**
- **Cycle Time and Work Item Age.**
- **Defects and operational reliability.**
- **Learner outcomes**: successful enrollment, lesson opens, resumed study.

## 22. Little's Law: Framing WIP Thinking, Not Calculating Deadlines

In a **stable system meeting stationary conditions** under identical boundaries, Little's Law expresses the average relation:

\[
\overline{WIP}
=
\overline{Throughput}
\times
\overline{Cycle\ Time}
\]

If average WIP equals 8 items and average throughput equals 4 items/week, average Cycle Time relates as roughly:

\[
\frac{8}{4}=2\ \text{weeks}
\]

This connects **long-run averages**; it neither yields P85 nor predicts remaining days for a single ticket. Whenever inflow/outflow diverge, queues accumulate, or WIP/Done definitions shift, simple division cannot predict outcomes reliably.

### 22.1. How WIP Limits Help

Trimming concurrent open items typically helps:

- Lower context-switching overhead.
- Focus reviews and verification on active work.
- Expose blockers sooner.
- Increase completion rate before opening new items.

Yet setting WIP limits too low for legitimate parallel work or blocking dependencies can starve throughput. **Measure and tune**, rather than blindly shrinking WIP to 1.

### 22.2. Avoid Assuming "Halving WIP Doubles Throughput"

Little's Law says no such thing. It relates **three averages under stability constraints**. Throughput still depends on skill capacity, complexity, quality safeguards, and external waits.

### 22.3. Guardrails When Tightening Limits

While testing dropping total WIP from 7 to 5, watch:

- Done Cycle Time alongside open Work Item Age.
- Throughput and any intervals starved of valid Ready work.
- Defect counts, production incidents, and DoD compliance.
- Blocker counts and review wait times.
- Sustainable pace and overtime burden.

Never declare victory just because a board holds fewer sticky notes.

## 23. Cumulative Flow Diagram (CFD): Spotting Where Work Piles Up

A **Cumulative Flow Diagram** plots cumulative item counts across workflow states over time. It helps teams see:

- Inventory accumulating in specific stages.
- Widening bands signaling forming queues.
- Shifts between arrival rates and departure rates.
- Triggers to re-examine WIP limits, wait times, and pull rules.

A CFD **never proves root cause by itself**. A widening Review band might stem from scarce reviewers, flaky CI, mandatory compliance reviews, or unusually intricate PBIs.

### 23.1. Sample Daily Snapshots for Discussing CFDs

To prevent confusion over cumulative stacking, the table below lists **end-of-day counts per column** before transforming into cumulative bands:

| Day | Build | Review & CI | Verify | Total WIP | Cumulative Done |
| --- | ---: | ---: | ---: | ---: | ---: |
| D1 | 2 | 1 | 0 | 3 | 0 |
| D2 | 2 | 2 | 1 | 5 | 0 |
| D3 | 2 | 2 | 1 | 5 | 1 |
| D4 | 1 | 2 | 2 | 5 | 2 |
| D5 | 2 | 1 | 1 | 4 | 4 |

These snapshots fit an experiment keeping total WIP ≤5 within column limits. Notice cumulative Done grows as items pass DoD, while arrivals and transitions explain fluctuations.

### 23.2. Converting Snapshots to Cumulative Bands

For a straightforward forward-moving workflow without heavy rework loops, cumulative boundaries at D5 stack from the bottom up:

- Cumulative Done: 4.
- Done + Verify: \(4+1=5\).
- Done + Verify + Review: \(4+1+1=6\).
- Done + Verify + Review + Build: \(4+1+1+2=8\).

Vertical distance between adjacent bands equals WIP in that state. Production analytics pipelines must cleanly handle cancellations, backward moves, consistent units, and state history.

### 23.3. When the Review Band Widens

If across multiple days:

- Build continues pushing work downstream.
- Review & CI cannot pass items into Verify fast enough.
- Total WIP climbs or Review item Age rises.

Investigate **why Review is clogged**: oversized PRs, reviewer bottleneck, unclear API contracts, red CI, or broken test environments? Remedies may include halting new pulls, pair reviews, fixing CI, or slicing smaller PRs.

### 23.4. CFD and Aging WIP Complement Each Other

A CFD reveals **which state is accumulating inventory**, whereas Aging WIP reveals **which individual items are aging out**. A thin band can still conceal a single 25-day blocked item that band thickness hides.

Never cite a CFD as "proof of personal productivity" or infer cause from shape alone.

## 24. Flow Efficiency: Active Work Time vs. Wait Time

Another diagnostic metric is **Flow Efficiency**, measuring the proportion of active work time out of total elapsed time under **clear classification rules**.

From Section 4's example:

- Active work time: 7 days.
- Wait time: 7 days.
- Total elapsed time: 14 days.

\[
\text{Flow Efficiency}
=
\frac{7}{14}\times100\%
=50\%
\]

### 24.1. Define "Active Time" Before Measuring

In reality, tasks often:

- Run concurrently with other items.
- Get interrupted repeatedly mid-day.
- Alternate brief review passes with long waits for reviewers.
- Involve multiple contributors on the same card.

Without consistent capture rules, a 50% ratio is only a rough estimate. **Never force teams into minute-by-minute timesheets** when tracking overhead outweighs analytical value.

### 24.2. Flow Efficiency Is Not a Metric to Maximize Blindly

Mandatory security verification adds elapsed time while preventing production breaches. "Dropping tests to boost Flow Efficiency" is a destructive trade-off. Always evaluate **quality and learner value alongside wait time**.

### 24.3. Concrete Action Often Beats Extra Precision

Knowing "Review waited 3 days due to one reviewer bottleneck" is enough to pilot backup reviewers or smaller PRs. You rarely need two decimal places to take smart action.

## 25. Five-Day Board Operation Simulation

This walkthrough weaves **DoW, WIP limits, pull rules, blockers, SLE, and feedback** into a connected decision sequence.

### 25.1. Initial Conditions

Active policies:

- Build ≤3; Review & CI ≤2; Verify ≤2.
- Total WIP from Build through Verify ≤5.
- Blocked items continue counting in WIP.
- Pull from Ready only when capacity and all limits permit.
- Single overflow expedite allowed solely for authorized high-severity incidents/risks.
- Items meeting DoD move to Done right away without waiting for Sprint Review.

D1 Snapshot:

| Column | Cards |
| --- | --- |
| Ready | K-06, K-07, K-08 |
| Build | K-01, K-04 |
| Review | K-02 |
| Verify | None |
| Done | None |

Total WIP **3/5**.

### 25.2. Day D1 — Open Capacity, Yet Look Downstream First

At Daily Kanban, the team notes K-02 in Review stalled over an unclear API contract. Someone wants to pull K-06 immediately because total WIP sits at 3/5.

**Better response:** First confirm who will resolve K-02's contract and whether K-01 is nearly ready for Review. If capacity genuinely allows and K-06 meets Ready, **pulling K-06 is permitted**. Limits define maximums, not blanket bans on starting work — just do not ignore active blockers.

**Required tracking:** Pulling K-06 raises WIP; K-02 remains in WIP while blocked.

### 25.3. Day D2 — Review Hits Full Capacity

By end of D2:

- Build: K-01 and K-04.
- Review: K-02 and K-05.
- Verify: K-03.
- Total WIP: 5/5.

**Event:** K-01 is ready for review, yet Review stands at 2/2. Creating an unlimited "pending review" column to push K-01 out of Build would break the policy.

**Action:** Help move K-05 into Verify when eligible, fix failing CI if blocking, and help K-03 finish DoD in Verify. Keep K-01 counted in Build WIP without calling it "practically Done."

### 25.4. Day D3 — Verify PBI Reaches DoD

K-03 meets full DoD and moves to Done. Total WIP falls from 5 to 4, and **D3 throughput rises by 1** under the defined finish boundary.

Next steps:

1. Verify now has an open slot.
2. Pull K-05 from Review into Verify **if** Review exit and Verify entry criteria pass.
3. Review now has an open slot, so K-01 can enter Review **if** build evidence is ready.
4. Total WIP stays at 4 while advancing active work.
5. Consider pulling Ready items only after confirming downstream support needs.

### 25.5. Day D4 — API Blocker Remains Unresolved

K-02 carries high Work Item Age while awaiting enrollment status semantics. Even as other cards progress, do not:

- Silently send K-02 back to Ready.
- Prematurely mark K-02 Done.
- Pull extra PBIs to compensate for waiting.

Instead, **escalate to the API owner**, pin down exact unblock criteria, flag Product Goal or date impacts, and complete safe non-dependent checks.

### 25.6. Day D5 — Severe Production Incident Strikes

Learners report viewing enrollment data belonging to other accounts. Under incident policy, the team activates **one expedite** immediately per security/incident authority.

If normal WIP was 4, adding expedite brings **actual WIP to 5**; if normal WIP was 5, policy allows 6 under the explicit exception (5 normal + 1 expedite). The board and reports visibly show the expedite alongside which regular cards paused.

Never abuse "expedite" to bypass authorization testing. During an incident, prioritize data containment, mitigation, recovery, and evidence logging; follow up afterward with blameless root-cause and policy review.

### 25.7. Reviewing the Five-Day Run

Questions to answer after D5:

- How many items truly met DoD?
- Did daily WIP respect both column limits and total caps?
- How many days was K-02 blocked, and who can resolve it?
- How often were people tempted to pull work just because one column looked open?
- Which regular PBIs were interrupted by the expedite?
- What small improvement can happen right away without reorging?
- Did learner outcomes improve, or did cards merely shift around?

## 26. Extended Scenario: Never Trade Enrollment Integrity for Higher Throughput

### 26.1. Business Context

Consider PBI K-03: **"Prevent duplicate Active enrollments caused by retries and concurrency."** One Developer updates the endpoint and sees all standard unit tests pass.

During Verify against a real database in staging, concurrent tests trigger **two Active records** for the same user and course under near-simultaneous requests.

Focused purely on Done counts per week, a team might feel tempted:

> "Move K-03 to Done so throughput stays steady; we'll patch concurrency tests next week."

Doing so breaks **DoD and renders Kanban metrics untrustworthy**.

### 26.2. Acceptance Examples in Gherkin

~~~gherkin
Feature: Reliable free course enrollment

  Scenario: Single valid enrollment
    Given a logged-in learner
    And the course "Intro to Java" is open for free enrollment
    And the learner has no active enrollment in the course
    When the learner submits an enrollment request
    Then the system persists exactly one active enrollment
    And the UI shows a reliable confirmation state

  Scenario: Two near-simultaneous requests
    Given a learner has no active enrollment in the course
    When two enrollment requests for the same course arrive nearly simultaneously
    Then the system does not create two duplicate active enrollments
    And each request response conforms to the agreed API contract

  Scenario: Timeout leaving persistence outcome uncertain
    Given the client does not yet know whether the server completed the write
    When the learner checks enrollment status
    Then the UI does not falsely confirm enrollment success without verification
    And provides a safe status check or retry path

  Scenario: Learner cannot read another account's data
    Given account A is logged in
    And an enrollment belongs to account B
    When A attempts to access B's enrollment
    Then the system denies access per authorization policy
    And discloses no private data belonging to B
~~~

These scenarios specify **expected behavior** — they do not execute themselves. Verify across API–DB boundaries, permissions, data integrity, and realistic staging conditions. While critical tests fail, K-03 **is not Done**, stays in WIP, and gets prioritized to finish.

### 26.3. Kanban Signals to Examine

- How long has K-03 sat in Verify?
- Is it occupying Verify 2/2?
- Should someone experienced with DB transactions pair on it?
- Does the fix affect contracts with another API team?
- Is Work Item Age nearing or exceeding SLE?
- Should new pulls pause until quality fixes land?

### 26.4. Distinguish Defects from New Scope

If K-03 fails DoD on an active PBI, never close the parent PBI and open a deferred "follow-up bug" just to inflate throughput. For genuine defects discovered post-release on earlier features, open a distinct work item classified by severity and risk — **never hide real user harm**.

## 27. Combining Kanban with Scrum, XP, and Value-Based Backlogs

Kanban does not replace Scrum or XP. Flow policies strengthen existing delivery practices.

### 27.1. When Working in Scrum

| Scrum Element | How Kanban Helps | What to Avoid |
| --- | --- | --- |
| **Product Goal** | Shows PBIs serving direction and pace to Increment | Turning Product Goal into a ticket-count quota |
| **Product Backlog** | Keeps options/Ready ordered by value and risk | Letting every backlog idea count as active WIP |
| **Sprint Goal** | Focuses WIP reduction on finishing Goal-aligned PBIs | Pulling unrelated work that jeopardizes the Goal |
| **Sprint Backlog** | Gives Developers visibility into flow, blockers, and adaptations | Turning the board into individual surveillance |
| **Daily Scrum** | Uses Age, blockers, and WIP to inspect progress and adapt | Adding a redundant separate Daily Kanban meeting |
| **Increment / DoD** | Anchors Done to authentic quality readiness | Calling code complete Done or delaying Done for Review |
| **Sprint Review** | Brings delivery metrics and outcomes into inspect & adapt | Treating Review as a release sign-off gate |
| **Retrospective** | Selects policy experiments on WIP, review, testing from data | Hosting gripe sessions with no testable changes |

### 27.2. When Using Continuous Kanban Without Sprints

Teams can replenish whenever capacity opens, hold periodic service delivery reviews, and reprioritize as new demand arrives. They still need **clear service goals, quality gates, and feedback loops**, rather than blindly processing tickets endlessly.

### 27.3. XP Relieves Technical Bottlenecks

- **Continuous Integration:** Surfaces integration conflicts before PRs stagnate.
- **TDD:** Validates business logic at fast, focused layers.
- **Pair programming:** Spreads expertise and unblocks aging work.
- **Refactoring:** Preserves adaptability without breaking verified behavior.
- **Small releases:** Delivers eligible Increments early for real feedback.

Without reliable testing, strict WIP limits just pile bugs up in Verify; **both engineering practices and flow policies** must evolve together.

### 27.4. Lean Preserves Whole-System Outcomes

If frontend hands off 20 screens to backend while learners still cannot enroll, the system produces zero end-to-end value. Lean focuses on optimizing **the entire value stream**, eliminating waiting and rework instead of maximizing local busyness.

## 28. When Multiple Teams Share One Value Stream

An enrollment journey may involve a product team, shared auth, data services, and platform operations. Putting WIP limits on the product team alone cannot solve cross-team queues.

### 28.1. Sample Dependency Map

| Value Stream Need | Dependent Group | What Needs Clarity | Wait-Reduction Strategy |
| --- | --- | --- | --- |
| Course enrollment | Shared Auth | API contracts, permissions, test fixtures | Contract tests, authorized self-serve sandbox |
| Status confirmation | Enrollment Service | Semantics of Active / Cancelled / Retry | Shared behavior examples, clear versioning |
| Open first lesson | Content & Permissions | Account rules and access rights | Integration tests, explicit decision owners |
| Release | Platform / Operations | Pipelines, gates, rollback plans | Early requests, self-service within permissions |
| Migration | DBA / Security | Data safety, approvals, recovery | Rehearsal runs, clear runbooks and schedules |

### 28.2. External Blockers Are Still Real Blockers

If a started PBI stalls awaiting an external environment, it remains active WIP in the measured workflow. Organizations can track **wait time by blocker category** to improve collaboration — never "toss a ticket over the wall" and scrub it off your own dashboard.

### 28.3. Avoid Disconnected Silo Boards

If UI, API, and DB run separate disconnected boards, one customer PBI can show Done in three places while the **integrated Increment still isn't Done**. Use a shared **product-level value stream board**, linking team subtasks where useful, with explicit end-to-end Done ownership.

### 28.4. Multiple Scrum Teams on One Product

In Scrum, multiple Scrum Teams building one product share **one Product Goal, one Product Backlog, one Product Owner, and one Definition of Done**; each team manages its own Sprint Goal and Sprint Backlog. Cross-team Kanban flow visibility aids coordination, yet **never invents separate component POs** or breaks Scrum accountability structure.

### 28.5. Cross-Team WIP Limits

A product-level WIP limit is not simply the arithmetic sum of component team limits. When two teams work in parallel on subtasks for one PBI, track **one value work item** once in product-level WIP rather than counting child subtasks as multiple PBIs. Local technical WIP may be watched separately without mixing units.

## 29. Prioritization Under Deadlines, Contracts, and Safety Risks

Three demands hit the team simultaneously:

- **A:** An authorization flaw exposing learner data in production.
- **B:** A mandatory report requiring verification before an upcoming contract acceptance date.
- **C:** A stakeholder proposal for redesigned confirmation emails.

### 29.1. How to Respond

**A:** Trigger incident response immediately under security/operations authority; if using expedite, show capacity impact openly and log interrupted work. **Never wait for scheduled replenishment.**

**B:** Verify exact deadline and required evidence, inspect Work Item Age, blockers, feasibility, and milestone flexibility. Treat as Fixed Date and raise early warnings if forecasts show risk.

**C:** Clarify value, user need, and scope. A verbal wish is not automatically an urgent PBI; if it alters contract obligations, route through formal change control.

### 29.2. Distinguish Deadlines from SLE

An SLE of "roughly 85% of items in ≤10 days" does not promise Report B will hit a contractual milestone. Hard dates carry distinct consequences; manage them proactively with forecasts and scope trade-offs within authority.

### 29.3. Never "Expedite Everything"

Slapping red urgent tags on A, B, and C destroys prioritization. Clear policies separating **harm severity, fixed dates, and business value** allow rational trade-offs rather than yielding to whoever shouts loudest.

## 30. 120-Minute Workshop: Building Your First Kanban System

This is a **team workshop format** runnable in person or remotely. Durations and group sizes are flexible guidelines.

### 30.1. Preparation

**Inputs:**

- One value stream with clear user demand.
- At least 8–12 sample PBIs, defects, and technical items (or authorized real data).
- Description of how work currently flows through the team.
- Sample Cycle Time, throughput, and active WIP records (if available).
- Product Goal and an example DoD / quality checklist.
- Participants covering technical skills, Product Owner / value perspective, and dependency knowledge.

**When historical data is absent**, use the exercise's synthetic dataset and explicitly mark initial **SLEs and WIP limits as working hypotheses**, never proven benchmarks.

### 30.2. Practice Agenda

| Segment | Duration | Activity | Output Evidence |
| --- | ---: | --- | --- |
| 1. Goal & service | 10 min | Identify users, outcomes, stream scope | Service statement |
| 2. Map current flow | 15 min | States, queues, DoW start/finish | Value stream map |
| 3. Work unit & DoD | 15 min | PBIs vs. tasks, demand types, quality | Work item policy |
| 4. Board & WIP limits | 20 min | Columns, column/total limits, pull rules | Board draft |
| 5. Blocked/expedite/replenishment | 15 min | Authority, exceptions, card template | Explicit policies |
| 6. Flow metrics & SLE | 15 min | Compute Age, CT, P85, throughput | Metric definitions |
| 7. Simulate three scenarios | 20 min | Full WIP, blocker, incident | Decision log |
| 8. Trial plan & review | 10 min | Guardrails, checkpoint date, owner | Experiment brief |
| **Total** | **120 min** | | |

### 30.3. Simulation Roles

Optional roles (not mandatory Scrum roles):

- **Facilitator:** Challenges moves against policies, logs decisions.
- **Value advocate:** Keeps PBI ordering tied to learner outcomes.
- **Build perspective:** Proposes small vertical slices.
- **Review/CI perspective:** Calls out PR readiness and queue pressure.
- **Verify perspective:** Checks DoD and quality rigor.
- **Flow observer:** Counts WIP, Age, and policy breaches.
- **Incident challenger:** Injects expedite triggers and tracks interruptions.

Participants may rotate roles to build empathy across bottlenecks. **Never use role-play outcomes to evaluate individuals.**

### 30.4. Three Ready-to-Use Scenario Cards

**Card 1 — Review full:** Build has an open slot, Review sits at 2/2, total WIP is 5/5. A Developer wants to pull another feature. Ask what the team must do, what policies forbid, and who can help.

**Card 2 — Aging blocked card:** K-02 stands at Age 12 days against a P85 SLE of 10 days; partner API hasn't confirmed status contracts. Ask whether it may return to Ready to clear WIP, who must escalate, and what safe work continues meanwhile.

**Card 3 — Security incident:** Learners can see other accounts' records. Ask when expedite applies, who holds authority, how WIP reflects it, and which quality/safety standards cannot bend.

### 30.5. Deliverable Summary

Produce a concise **1–3 page equivalent brief** containing:

- Kanban board and DoW.
- Value stream map and work item taxonomy.
- WIP limits and rationale for initial trials.
- Explicit policies for pull, blocked, expedite, and replenishment.
- Definitions for all four flow metrics and SLE.
- At least three documented simulation decisions.
- Improvement trial plan with guardrails.

Grading never depends on **having more or fewer columns**. Assess coherence and decision clarity.

## 31. Exercise A: Reading the Board and Making Pull Decisions

Given this board:

| Ready | Build (≤3) | Review (≤2) | Verify (≤2) | Done |
| --- | --- | --- | --- | --- |
| K-06 | K-01, Age 5 | K-02, Age 9, blocked | K-03, Age 8 | K-00 |
| K-07 | K-04, Age 2 | K-05, Age 4 | | |
| K-08 | | | | |

Rules: **total WIP ≤5**, blocked counts toward WIP, Done requires meeting DoD, Ready precedes START. No expedite is active.

### Questions

1. Calculate WIP for Build, Review, Verify, and total active flow.
2. May the team pull K-06 from Ready into Build right now? Why?
3. Does Review have space to receive K-01 from Build?
4. If K-03 passes DoD today, how do total WIP and throughput change?
5. After K-03 finishes Done and K-05 passes Review exit criteria into Verify, does total WIP change?
6. After K-05 moves to Verify, Review opens up and K-01 moves from Build to Review. Does total WIP change?
7. Since K-02 is blocked on an API confirmation, may the team move it back to Ready to free WIP?
8. K-02 is at Age 9 days against an SLE of 85% ≤10 days. Does that mean K-02 is 90% done?
9. If a stakeholder asks to "rush K-07," what questions must you ask first?
10. Write a three-sentence Daily Kanban action plan for this board.

### Solutions

**Q1:** Build holds 2, Review 2, Verify 1, totaling \(2+2+1=5\). Ready (3 items) and Done (1 item) sit outside active WIP.

**Q2:** **No**, because total WIP is 5/5 even though Build sits at 2/3. First finish work or invoke an authorized exception.

**Q3:** No, Review is already at 2/2; advance a Review item downstream per entry/exit rules first.

**Q4:** Total WIP drops from 5 to 4; period throughput increases by **1 Done PBI**, assuming K-03 genuinely meets DoD.

**Q5:** Total WIP remains **4**, since advancing an open PBI between active states changes neither START nor Done counts.

**Q6:** Total WIP remains **4**; K-01 stays active work, moving from Build to Review.

**Q7:** No under current policy. K-02 stays in WIP and keeps aging until Done or formally canceled with clear tracking. Resolve the blocker or make an explicit product decision rather than fudging counts.

**Q8:** No. \(9/10=90\%\) merely compares **elapsed Age to a reference threshold**, not work completion percentage or remaining probability.

**Q9:** What makes K-07 urgent? Is there a real deadline/agreement, clear harm, and decision authority? Does it satisfy expedite policy or simply call for reordering Ready? How does shifting priority affect Sprint Goal, Product Goal, and obligations?

**Q10 — Sample plan:** "Focus on getting K-03 through Verify to DoD today to relieve Verify and drop total WIP; pull K-05 into Verify once entry checks pass. Pair with the API owner to unblock K-02 and refrain from pulling K-06. Re-inspect Work Item Age and DoD readiness at tomorrow's Daily check-in."

## 32. Exercise B: Computing Flow Metrics and Writing a Proper SLE

Sample of 20 Cycle Times (working days):

~~~text
2, 3, 3, 4, 4, 5, 5, 5, 6, 6,
6, 7, 7, 8, 8, 9, 10, 11, 13, 18
~~~

Six-week throughput:

~~~text
3, 5, 4, 2, 6, 4 PBIs Done/week
~~~

The team holds one unfinished PBI currently at Work Item Age 12 days. Assume DoW runs Build → DoD and PBIs are reasonably comparable.

### Questions

1. Find the median Cycle Time.
2. Compute nearest-rank P85 and P95.
3. Draft an SLE specifying item class, boundary, percentage, duration, and units.
4. How many sampled items finished in ≤10 days?
5. Compute average weekly throughput.
6. With 16 similar PBIs remaining, what is the rough division estimate in weeks?
7. Can you guarantee shipping within that exact number of weeks?
8. For the open PBI at Age 12 days, can you say "it is 2 days past SLE, so -2 days remain"?
9. Why must you monitor Work Item Age alongside Cycle Time?
10. If the team weakens DoD to raise Done counts, do flow metrics still reflect the same quality?

### Solutions

**Q1:** Positions 10 and 11 are both 6, so median = **6 days**.

**Q2:**

\[
\text{P85 rank}=\lceil20\times0.85\rceil=17\Rightarrow10\ \text{days}
\]

\[
\text{P95 rank}=\lceil20\times0.95\rceil=19\Rightarrow13\ \text{days}
\]

**Q3:** "For standard PBIs measured from pull into Build through DoD under our defined workflow, roughly **85% complete within 10 working days or less**, based on 20 recent comparable PBIs."

**Q4:** **17/20 items**, or 85% of the sample.

**Q5:** \((3+5+4+2+6+4)/6=24/6=4\) PBIs/week.

**Q6:** \(16/4=4\) weeks serves as a **rough reference estimate**.

**Q7:** No. Account for weekly variance (2–6 PBIs/week), item sizing spread, current WIP, blockers, staffing shifts, quality checks, and external obligations. Forecast uncertainty instead of giving fixed guarantees.

**Q8:** No. Cycle Time percentiles do not calculate remaining duration for an item that has already survived to day 12.

**Q9:** Cycle Time captures only finished items and ignores open work quietly aging out; Work Item Age provides live intervention signals.

**Q10:** No. Changing DoD shifts the Finish boundary and lowers quality; before/after throughput comparisons become invalid unless redefined transparently. **Never lower DoD just to boost numbers.**

## 33. Exercise C: Designing Blocked and Expedite Policies

A team sits at total WIP 5/5:

- K-01: Build, awaiting test data.
- K-02: Review, blocked on API contract.
- K-03: Verify, failing learning-permission test.
- K-04: Build, progressing normally.
- K-05: Review, awaiting CI.

Three demands arrive simultaneously:

1. **INC-01:** Account A can view Account B's enrollment data in production.
2. **FIX-02:** A required compliance report needs verification evidence before an upcoming acceptance milestone.
3. **IDEA-03:** A stakeholder wants a personalized learner dashboard added.

### Questions

1. May the team drop K-02 from WIP because it is blocked?
2. Which item clearly belongs in the expedite path, and who must respond?
3. Under a policy of 5 normal slots + 1 expedite overflow slot, what is actual WIP once INC-01 triggers?
4. Should any regular PBIs pause during incident handling? How should that be logged?
5. Does FIX-02 qualify as expedite merely because it carries a deadline?
6. Should IDEA-03 enter Build right away because the stakeholder wants it badly?
7. Can K-03 move to Done while authorization tests fail?
8. Name three actions to clear blockers within authority.
9. After resolving INC-01, what should the team review?
10. Draft a concise 4–6 sentence expedite policy.

### Suggested Answers

**Q1:** No; under our DoW, blocked work stays in WIP. Assign an unblocking owner and check-in checkpoint.

**Q2:** INC-01 is an active production data-exposure bug requiring immediate response per security/incident policy under proper authority — never wait for a routine meeting.

**Q3:** With all 5 normal slots occupied plus one authorized overflow exception, actual WIP displays **6 active items**: 5 normal + 1 expedite.

**Q4:** Teams may pause or shift capacity off regular PBIs without scrubbing them from WIP. Record paused items, incident responders, and forecast impacts transparently.

**Q5:** Not automatically; Fixed Date items call for proactive risk management. Expedite triggers only if emergency harm rules under policy apply.

**Q6:** No; clarify value, scope, and authority first, then prioritize into Ready per capacity. If contractual terms shift, trigger change control.

**Q7:** No. When DoD requires valid access control, failing permission tests mean the PBI is not Done.

**Q8:** Pair with the API team to align semantics, write contract tests with mock fixtures, coordinate with environment owners for authorized test data — while swarming on reviews for nearly-Done items.

**Q9:** Conduct blameless root-cause review, inspect detection coverage, tighten tests/policies, assess interruption cost, WIP impact, user harm, and milestone slippage.

**Q10 — Sample policy:** "The expedite lane opens solely for incidents or risks classified as urgent by authorized decision-makers. At most one expedite runs concurrently; it counts in real WIP via a single publicly tracked overflow slot. Upon activation, the coordinator notes which active items pause and communicates schedule risks. Emergency fixes must still uphold security, data protection, and rollback rules. Afterward, the team reviews root causes, quality checks, and disruption to normal flow."

## 34. Exercise D: Diagnosing a Review Bottleneck and Designing an Experiment

A team runs workflow Build → Review & CI → Verify → Done. Over four weeks, they observe:

| Illustrative Metric | Week 1 | Week 2 | Week 3 | Week 4 |
| --- | ---: | ---: | ---: | ---: |
| Average Review WIP | 2 | 3 | 4 | 4 |
| PBIs reaching Done | 4 | 3 | 2 | 2 |
| Max Review Age at week end | 5 | 8 | 11 | 15 |
| Integration bugs caught late | 1 | 2 | 3 | 4 |

Previously, the team had **no explicit Review WIP limit**, PRs ran huge, and only one lead reviewer held merge access.

### Questions

1. Which signals suggest Review & CI may be a bottleneck?
2. Can we conclude the reviewer is "lazy" or "unskilled"?
3. Propose an initial Review WIP limit and how to test it.
4. If the team caps Review ≤2 while Build dumps cards into an unlimited "Waiting Review" lane, is that real improvement?
5. List two technical improvements and two policy improvements to try.
6. Define guardrails so faster reviews never skip mandatory checks.
7. Does four weeks of data prove strict causation?
8. Outline a two-week PDSA cycle to test the hypothesis.
9. If Review WIP drops yet throughput stays low, what should the team investigate next?
10. If security policy mandates review by an authorized person, how should the team adapt?

### Suggested Answers

**Q1:** Review WIP climbed from 2 to 4, max Review Age jumped from 5 to 15 days, throughput fell from 4 to 2, and late defects grew. Strong diagnostic clues, though not proof of a single cause yet.

**Q2:** No. Oversized PRs, single-reviewer bottlenecks, flaky CI, competing priorities, and missing support all contribute. Investigate the system with the team.

**Q3:** Trial Review ≤2 while monitoring **total WIP**, blocked time, Cycle Time, and completion rate. If cards back up waiting inside Build, swarm on the bottleneck or tune limits empirically.

**Q4:** No. The queue just got renamed. Measure WIP continuously across START to Done including waiting buffers.

**Q5:** Technical: smaller PRs, stable CI, automated contract tests; Policy: authorized backup reviewers, reviewing aging PRs before pulling new work, enforced WIP caps, and pairing.

**Q6:** Preserve DoD and mandatory security/integration checks; watch post-release defects, rollbacks, flaky tests, and data incidents.

**Q7:** No. Check item mix, team capacity, holidays, complexity shifts, and concurrent changes. Trends show correlation worth exploring, not deterministic proof.

**Q8:** **Plan:** "Splitting smaller PRs and capping Review ≤2 will lower queue age without hurting quality." **Do:** Run for two weeks with authorized reviewer coverage, tracking Age. **Study:** Compare throughput, Cycle Time, WIP, defects, and guardrails against baseline. **Act:** Keep, adjust limits, or tackle the next constraint.

**Q9:** Check Ready starvation, Verify congestion, DoD rework, tougher upcoming work, or rising age on remaining open items. Never evaluate from Review WIP alone.

**Q10:** Keep authorized review intact. Improve flow by shipping smaller PRs, cross-training authorized backups, scheduling dedicated review windows, and automating pre-review checks.

## 35. Submission Template: Kanban System Design Brief

This **learning template** verifies operational completeness. It is neither an official Kanban nor Scrum artifact.

~~~text
KANBAN SYSTEM DESIGN BRIEF

1. Service / Value Stream:
   - Users:
   - Outcome:
   - Demand types served:

2. Definition of Workflow:
   - Work item unit:
   - START point:
   - FINISH point:
   - States:
   - How Blocked is shown:
   - Cancellation / pause accounting:

3. Definition of Done / Quality Standard:
   - ...

4. Board and Limits:
   - Build: ...
   - Review: ...
   - Verify: ...
   - Total WIP: ...
   - Expedite slot (if any):
   - Rationale for initial limits:

5. Explicit Policies:
   - Ready:
   - Entry / exit per state:
   - Pull:
   - When downstream is full:
   - Blocked:
   - Expedite:
   - Replenishment:
   - Class of service / Fixed Date:

6. Metrics:
   - WIP and snapshot cadence:
   - Work Item Age / units:
   - Cycle Time START -> FINISH:
   - Throughput / period:
   - SLE and derivation basis:
   - Supplemental metrics:

7. Feedback Loops:
   - Daily flow check:
   - Replenishment decision:
   - Service delivery review:
   - Improvement / retrospective:

8. Dependencies, Authority, and Safety:
   - API / partners:
   - Release / contracts:
   - Security / privacy:

9. Simulation Snapshot Data:
   - Current WIP:
   - Oldest active item:
   - Blockers:
   - Decision when total WIP full:
   - Decision when expedite arrives:

10. Experiment Plan:
    - Current problem:
    - Improvement hypothesis:
    - Specific change:
    - Target metrics:
    - Guardrails:
    - Review checkpoint:
    - Owners / collaborators:
~~~

### 35.1. How to Apply the Template

Specify **verifiable rules**. Instead of writing "everyone helps each other," write "when Review hits 2/2, stop pulling new PBIs and capable peers assist authorized reviews." Instead of "SLE is 10 days," include **percentage, item class, workflow bounds, and units**.

### 35.2. Never Force Overnight System Rewrites

Kanban starts **with how work actually runs today and evolves incrementally**. This brief guides discussion — never use it to force instant tool replacements, reorgs, or skipped safety controls overnight.

## 36. Controlled Improvement Trial: Lowering WIP and Reviewing After Two Weeks

A team observes Review holding 3–5 PBIs, total WIP averaging 8–10, aging items piling up, and late bugs. They trial **Review ≤2 and total WIP ≤5** across two comparable weeks.

### 36.1. Plan — Stating a Testable Hypothesis

> "Reducing concurrent open PBIs and prioritizing completing reviews/Verify before starting new work will lower Review wait times and Cycle Time across comparable PBIs without hurting throughput or quality."

**Baseline:** Record DoW bounds, daily WIP, weekly Done PBIs, Cycle Time, Work Item Age, and defect counts — explicitly tracking open work to prevent survivor bias.

### 36.2. Do — Executing Small Shifts

1. Publish Review and total WIP policies visibly.
2. Keep blocked cards inside WIP rather than returning them to Ready.
3. Before pulling new PBIs, ask how to finish nearly-Done items.
4. Shrink PR batch sizes, add needed tests, and align API contracts early.
5. Log all expedite exceptions, incidents, and policy violations.
6. Prepare evidence and coordinate early when mandatory safety gates create waits.

### 36.3. Study — Sample Post-Trial Data

Assume two samples of 12 Done items each under consistent Cycle Time definitions:

~~~text
Pre-trial (working days):
3, 4, 4, 5, 5, 6, 7, 8, 9, 11, 13, 15

Post-trial (working days):
2, 3, 3, 4, 4, 5, 5, 6, 7, 8, 9, 11
~~~

Approximate summary:

| Metric | Before | After | Interpretation |
| --- | ---: | ---: | --- |
| Sampled Done items | 12 | 12 | **Does not prove throughput gain** if periods differed in length |
| Median Cycle Time | \((6+7)/2=6.5\)d | \((5+5)/2=5\)d | Positive trend; verify work comparability |
| Nearest-rank P85 | Rank 11 → **13d** | Rank 11 → **9d** | Small sample; percentiles shift easily |
| Max Cycle Time | 15d | 11d | Does not eliminate tail risks |

Nearest-rank P85 for 12 items:

\[
\lceil0.85\times12\rceil=\lceil10.2\rceil=11
\]

### 36.4. Non-Negotiable Guardrails

- DoD tests stay green without cutting authorization checks.
- Post-release critical defects do not climb.
- CI stays reliable without rerun gaming.
- Tough items are not left rotting in open WIP while cherry-picking easy cards.
- Overtime does not spike to keep WIP numbers down.
- Real learner value improves rather than just task reporting.

### 36.5. Act — Evidence-Based Decisions

If open item Age falls, Cycle Time shrinks, and quality holds, extend the policy. If Review WIP shrinks while Verify balloons, **the bottleneck shifted downstream**; rebalance automation, test environments, and policy accordingly.

Never claim "WIP limits proved a 4-day P85 drop" purely from two small samples. Work mix, staffing, environment stability, and testing effort may all have changed.

### 36.6. Improvement Never Stops at Week Two

Kanban is an ongoing way to manage and evolve service capability. Whenever Product Goals, workflows, or policies shift, revisit DoW, classes of service, WIP limits, and SLEs against fresh evidence.

## 37. Common Mistakes When Designing a Kanban System

**1. "Having To do – Doing – Done means we run Kanban."** You need item definitions, DoW, explicit policies, WIP management, and flow feedback.

**2. "More columns look more professional."** Split states only when meaningful decisions or queues occur there.

**3. "Ready always counts in WIP."** Depends on DoW START; in this practice Ready lies outside active WIP.

**4. "Remove blocked items from WIP to free slots."** Under our policy, blocked cards remain in WIP and keep aging.

**5. "Both UI subtasks and parent PBIs count toward throughput."** Mixing units fabricates Done metrics.

**6. "Column WIP limits alone suffice without a total limit."** Align how column and aggregate caps interact if both exist.

**7. "Build has one empty slot, so pull more."** If total WIP is full or downstream is choked, pulling more adds congestion.

**8. "WIP limits must always stay maxed out."** Limits are ceilings, not targets.

**9. "Lower WIP is always better."** Over-restricting WIP kills legitimate concurrency and starves throughput.

**10. "Just set WIP equal to team size × 2."** No universal formula fits all; check skill mix, bottlenecks, and empirical data.

**11. "A blocked item signals poor developer effort."** Causes often stem from cross-team waits, missing access, environments, or tech constraints.

**12. "An unlimited Pending Review column relieves Build."** It simply disguises an unaddressed queue.

**13. "Expedites sit outside WIP."** Active started work must stay visible and counted, exceptions included.

**14. "Anyone shouting 'urgent' gets expedite."** Without harm-based policies, prioritization breaks down.

**15. "Fixed Date means wait near the deadline then rush."** Track dependency risk, forecasts, and progress early.

**16. "Technical improvements create zero user value, so give them no capacity."** CI, testing, and security health sustain flow; allocate capacity intentionally.

**17. "Daily Kanban is reading what each person did yesterday."** Inspect aging cards, blockers, WIP, and what can reach Done.

**18. "More meetings equal better flow."** Feedback loops require decisions and action, not endless updates.

**19. "Cycle Time starts when a ticket is created."** Measure from defined START; creation dates may sit idle for weeks.

**20. "Code complete means Done."** Whenever DoD requires integration and tests, code complete falls short.

**21. "Sprint Review decides Done."** Scrum never uses Review as a release gate; DoD defines Done.

**22. "Work Item Age measures percent finished."** Age tracks elapsed time only.

**23. "An SLE of P85 ≤10 days means every card finishes by day 10."** SLE expresses a probabilistic expectation across a distribution, not an individual guarantee.

**24. "Age 12 minus SLE 10 leaves -2 days."** Never subtract percentiles from survivor age to forecast remaining duration.

**25. "Cycle Time of Done items tells the whole story."** Ignoring open aging and blocked cards induces survivor bias.

**26. "Throughput equals merged PRs."** True only if your DoW unit is PRs; PBI throughput means DoD-compliant value items.

**27. "Slice cards arbitrarily tiny to boost throughput."** Preserve vertical value slices and full quality.

**28. "Little's Law predicts P95 deadlines."** It connects long-term averages under steady-state conditions.

**29. "A CFD proves reviewers caused delays."** Charts show inventory buildup; diagnosing cause requires investigation.

**30. "Push Flow Efficiency higher by cutting tests."** Quality guardrails are non-negotiable.

**31. "Tightening WIP lets us promise exact ship dates."** Uncertainty and changing dependencies still require probabilistic forecasts.

**32. "One SLE fits incidents, feature PBIs, and migrations alike."** Segment classes when service profiles diverge significantly.

**33. "Skip cancellation rules; just drag cards back to Ready."** Dropped/paused work needs transparent tracking separate from throughput.

**34. "More card colors make management easier."** Color coding helps only when limited, consistent, and legible.

**35. "Adopting Kanban forces dropping Scrum."** Kanban flow practices complement Scrum seamlessly.

**36. "Scrum Teams sharing one product can keep different DoDs."** Scrum requires a shared DoD per product.

**37. "If a platform team is slow, product teams don't count that blocked time."** External waits still delay end-to-end value flow.

**38. "A tidy board proves users got value."** Track adoption outcomes, quality, and usable Increments.

**39. "Test tighter WIP limits with no guardrails."** Apparent speedups may hide defects or team burnout.

**40. "Two good weeks prove WIP limits caused the gain."** Small samples alone cannot isolate causation.

**41. "Security data bugs can wait until tomorrow's Daily Kanban."** Handle incidents right away per severity and authority.

**42. "Security and compliance are red tape to delete for flow."** Keep mandatory controls; streamline evidence readiness and collaboration instead.

**43. "Strict WIP limits eliminate the need for CI/TDD."** Engineering quality practices prevent rework and queues.

**44. "Reorganize the whole company before trying Kanban."** Start with current structures and evolve empirically.

**45. "Open card counts measure individual productivity."** WIP describes system state, not personal performance.

## 38. Competency-Based Kanban Design Assessment Rubric

Rather than grading column counts, colors, or card volume, evaluate whether the learner designed a **coherent decision-making system**.

### 38.1. 100-Point Criteria Table

| Competency | Max Points | Evidence of Mastery |
| --- | ---: | --- |
| **Service & value stream understanding** | 10 | Clear users, outcomes, flow boundaries, and risks |
| **Definition of Workflow** | 15 | Explicit item unit, START/FINISH, states, and DoD |
| **Board & WIP limits** | 20 | Coherent column/total limits and full-state actions |
| **Explicit policies** | 15 | Practical Ready, pull, blocked, expedite, service classes, entry/exit |
| **Flow metrics & SLE** | 15 | Accurate WIP, Age, CT, throughput, P85/SLE, and units |
| **Simulation decisions** | 10 | Unblocks work, swarms downstream, never hides WIP |
| **Quality & value integration** | 10 | DoD, CI/tests, data rights, learner feedback |
| **Improvement experiment** | 5 | Testable hypothesis, baseline, guardrails, review checkpoint |
| **Total** | **100** | |

Scores provide a **study self-assessment guide**, not an official Kanban certification rubric.

### 38.2. Three Submission Quality Tiers

**Needs Improvement:**

- Has column boxes yet lacks clear START/Done definitions.
- WIP limits lack enforcement or get bypassed via hidden buffer columns.
- Excludes blocked cards from WIP or lacks expedite authority rules.
- Miscomputes Age or Cycle Time.
- Promises "faster delivery" lacking DoD, evidence, or risk controls.

**Satisfactory:**

- Clear flow boundaries, work units, and DoD.
- Board mirrors real state with aligned column and total WIP limits.
- Actionable pull, blocked, and expedite policies.
- Accurate definitions across all four flow metrics plus reasoned/assumed SLE.
- Handles full-WIP scenarios without marking unfinished work Done.

**Strong:**

- Anchors board design directly to the Product Goal and learner feedback.
- Ties limits to bottleneck evidence, permissions, and capability constraints.
- Frames falsifiable WIP experiment hypotheses.
- Balances quality, security, data privacy, and sustainable pace guardrails.
- Integrates Scrum, XP, and Kanban cleanly without ceremony bloat.
- Specifies clear criteria to **keep, adjust, or halt** policies.

### 38.3. Three Blocking Failures

Even neatly formatted designs fail assessment if they:

1. **Permit marking unfinished DoD work as Done** to boost throughput or hit targets.
2. **Bypass mandatory security or data privacy checks** to speed up expedites.
3. **Hide WIP or blocked items** so flow metrics no longer mirror reality.

These flaws break both Kanban fundamentals and Agile's core promise of reliable software delivery.

## 39. Handover Checklist for Testing a Kanban System in Practice

### A. Value and Service Scope

1. **Service:** Does the team know which demand types it serves?
2. **Users:** Is it clear who benefits once an item reaches Done?
3. **Outcome:** Are there goals beyond raw ticket completion counts?
4. **Boundaries:** Are START and FINISH defined and applied consistently?
5. **Product:** When using Scrum, are Product Goal and Product Backlog respected?
6. **Work types:** Are PBIs, incidents, defects, and subtasks clearly separated?
7. **Right-sizing:** Can large work be split into thin vertical value slices?

### B. Board and Definition of Workflow

8. **States:** Does every column mark an observable, meaningful step?
9. **Ready:** Are entry criteria practical rather than bureaucratic?
10. **Build:** Do Developers know when to pull in and when to hand off to review?
11. **Review:** Are code quality, CI checks, and security reviews covered?
12. **Verify:** Are risk-based integration, data, and acceptance tests performed?
13. **Done:** Is DoD a real quality threshold rather than a meeting schedule?
14. **Release:** Are Done, production release, and contract acceptance distinct?
15. **Blocked:** Do stalled items remain visible in WIP with an unblocking owner?
16. **Cancellation / pause:** Are dropped items logged separately from throughput?
17. **Rework moves:** Are backward transitions visible while preserving WIP tracking?

### C. Limits and Pulling Work

18. **Column WIP:** Are column caps grounded in queues and capacity?
19. **Total WIP:** If used, is the aggregate cap enforced alongside column limits?
20. **No artificial filling:** Are WIP limits respected as ceilings rather than quotas?
21. **Pull discipline:** Does the team check downstream capacity before starting anew?
22. **When full:** Does the team swarm and unblock rather than spawning hidden buffers?
23. **Exception policy:** Are expedite slot counts and activation rights explicit?
24. **Expedite in WIP:** Are urgent items tracked transparently inside real WIP?
25. **Fixed Date:** Are deadline risks surfaced early rather than crammed late?
26. **Improvement work:** Is capacity allocated sensibly for CI, tests, and tech debt?
27. **Replenishment:** Are selection rules from Ready clear and value-driven?

### D. Measurement and Service Expectations

28. **WIP:** Does point-in-time WIP count all started, unfinished items accurately?
29. **Age:** Is Work Item Age actively monitored, especially on blocked work?
30. **Cycle Time:** Measured strictly START → FINISH for completed items only?
31. **Throughput:** Counted cleanly per period using uniform value units?
32. **Units:** Are calendar vs. working days stated explicitly?
33. **SLE:** Includes percentile, duration, boundaries, item class, and assumptions?
34. **Percentiles:** Calculated using a declared method such as nearest-rank?
35. **Sparse data:** Avoids claiming tight probabilistic certainty from tiny samples?
36. **Open work visibility:** Uses Work Item Age alongside Cycle Time?
37. **Forecasting:** Avoids converting average throughput into hard date promises?
38. **Anti-gaming:** Guards against relabeling, micro-splitting, or weakening DoD?
39. **Charts:** Uses CFDs and aging charts for inquiry, never blame?

### E. Quality, Safety, and User Feedback

40. **Definition of Done:** Honors product and organizational standards?
41. **CI / XP:** Applies early integration and risk-appropriate testing?
42. **Permissions / data:** Protects learner records under proper access control?
43. **Concurrency / retries:** Tests failure modes capable of corrupting data?
44. **Release gates:** Preserves mandatory operational controls?
45. **Outcomes:** Tracks whether learners actually enroll and open lessons?
46. **Feedback:** Feeds research and Review findings back into the Product Backlog?
47. **Customer / contracts:** Separates backlog ordering from contract-change authority?

### F. Collaboration and Continuous Improvement

48. **Daily flow:** Reviews aging cards, blockers, and finishing chances?
49. **No duplicate meetings:** In Scrum, merges flow review cleanly into Daily Scrum?
50. **Dependencies:** Assigns owners and follow-up dates for external blockers?
51. **Service delivery review:** Inspects stability, quality, and SLE trends?
52. **Experiment hypothesis:** Grounds policy shifts in an observed problem and falsifiable forecast?
53. **Guardrails:** Tracks production defects, data integrity, DoD, and sustainable pace?
54. **Review checkpoints:** Sets concrete dates/conditions to revisit WIP changes?
55. **Causation humility:** Avoids declaring definite causation from small trials?
56. **Willingness to pivot:** Adapts or rolls back policies when evidence contradicts assumptions?

**This checklist is an inspection guide, not extra red tape requiring sign-off before pulling a PBI.** Tailor detail to actual risk and team bandwidth.

## 40. Summary: From Task Board to an Improvable Value Delivery System

Designing a Kanban system with explicit policies and WIP limits brings together **product thinking, workflow mechanics, technical quality, measurement, and collaboration**. The goal is not keeping everyone busy, but **reliably moving high-value work to usable outcomes while exposing waits and shrinking backlogs**.

| Merely Building a Board | Designing & Operating a Kanban System |
| --- | --- |
| Add columns whenever pain hits | Define DoW and state policies around real flow |
| Mix arbitrary ticket sizes | Separate PBIs, subtasks, defects, incidents, and demand classes |
| Start work whenever available | Pull by capacity, value priority, and WIP limits |
| Hide blocked cards out of Doing | Keep blocked cards visible, aging in WIP, with clear owners |
| Label everything urgent | Enforce service classes, authorized expedites, and disruption logs |
| Call "coded" Done | Mark Done only when DoD and usability hold |
| Count finished tasks alone | Track WIP, Age, Cycle Time, throughput, quality, and outcomes |
| Treat SLE as a hard deadline | Treat SLE as probabilistic distribution expectation with bounds |
| Keep pushing into full Review | Stop pulling upstream, swarm downstream, fix root causes |
| Count WIP once and forget it | Monitor flow live and tune policies from feedback |
| Pit Kanban against Scrum | Complement Scrum flow alongside XP/CI practices |
| Tweak WIP numbers for looks | Run hypothesis-driven trials with before/after metrics and guardrails |

### 40.1. Core Operational Loop

~~~mermaid
flowchart TD
    A["Understand users, service, and value"] --> B["Define Workflow: unit, START/FINISH, DoD"]
    B --> C["Visualize board, set WIP and explicit policies"]
    C --> D["Pull work by capacity and priority"]
    D --> E["Swarm to finish; manage blocked/expedite under authority"]
    E --> F["Track WIP, Age, Cycle Time, throughput, SLE, quality"]
    F --> G["Gather user and team feedback"]
    G --> H["Run small improvement trials with guardrails"]
    H --> C
~~~

### 40.2. Three Core Takeaways

**First — Boundaries and policies must be explicit.** Without clear agreement on when work starts, finishes Done, or becomes blocked, metrics distort and pull decisions turn arbitrary.

**Second — WIP limits exist to shift behavior, not decorate boards.** When Review fills and total WIP hits its cap, teams swarm to finish, clear blockers, and help downstream rather than pulling fresh work to appear busy.

**Third — Metrics must serve value and quality.** Cycle Time and throughput never replace the Product Goal, DoD, data privacy, or real learner outcomes. Whenever forced to choose between prettier charts and a trustworthy Increment, **protect quality and keep risks transparent**.

Within **AGILE_DEVELOPMENT**, this practice bridges **user stories and Product Backlogs** to user needs; **Scrum** to goals, transparency, and Done Increments; **XP/CI** to rapid technical validation; and **Kanban** to visible WIP, Work Item Age, Cycle Time, throughput, and pull discipline. Grounded in **Lean and continuous learning**, teams start from real workflow, test reasoned limits safely, measure real impacts, and adapt on evidence.

**Conclusion:** A great Kanban system is not the one shifting the most cards — it is the one enabling teams to **deliver meaningful value slices steadily, expose and resolve impediments early, respect real capacity bounds, and continuously learn how to serve users better**.
