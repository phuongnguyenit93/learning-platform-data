# Scrumban and Combining Practices Based on Workflow Needs

## Learning Objectives

After this lesson, you can:

1. Explain what **Scrumban** is, why no single universal Scrumban rulebook exists, and how to distinguish it from **Scrum**, **Kanban**, or **Scrum with Kanban practices**.
2. Identify work types, demand variability, dependencies, value delivery capability, and risks to decide whether to keep a **Sprint cadence**, manage a **continuous flow**, or combine both.
3. Design a transparent workflow with **start/finish points, pull policies, Work in Progress (WIP) limits, priority policies, and urgent-work rules**.
4. Combine planning, refinement, review, and improvement cadences with **throughput, cycle time, work item age, WIP**, and product goals.
5. Apply **Extreme Programming (XP)** engineering practices to improve safe integration, testing, and release capability in fast-changing environments.
6. Design, test, and tune a combined working model via **timeboxed experiments and clear evaluation criteria**, without turning practice mixing into disconnected ceremonies.

## 1. Why Combine Practices?

Software teams rarely handle only one type of work. The same team may build new features, fix production bugs, handle partner requests, resolve API dependencies, and maintain platform infrastructure. These work items **do not share the same urgency, predictability, or arrival cadence**.

For example, an online learning platform team pursues the goal "Help learners continue studying across devices without losing progress." Within two weeks, they must build the **"Continue Learning"** slice while receiving progress-loss bug reports, learner reporting asks, and a partner API contract-change notice.

Locking an immutable work list at the start of the period makes reacting to critical bugs hard. Reordering tasks every hour destroys focus needed to finish valuable product capabilities. The question is not whether **Scrum or Kanban is inherently better**, but:

> **Which mechanisms does the team need to preserve value focus while making work flow visible, handling uncertainty, and delivering quality software?**

**Scrumban** is a widely used label for approaches combining ideas and selected practices from **Scrum** and **Kanban**. Teams differ in how much they use Sprints, backlogs, inspection events, pull policies, and flow metrics.

**Note for caution:** Scrumban **is not a single standardized framework** with mandatory roles/events/artifacts like Scrum. Whenever a team says "we do Scrumban," ask **what they actually practice, which commitments they keep, and how they improve workflow**.

## 2. Scrum, Kanban, and Scrumban: Similarities and Differences

| Criterion | Scrum | Kanban for Knowledge Work | Scrumban in Practice |
| --- | --- | --- | --- |
| **Focus** | Create value via Sprints, a self-managing Scrum Team, and empiricism | Manage and improve **value flow** via visibility, policies, and WIP control | Combine goal focus and flow-management mechanisms for team context |
| **Organizing unit** | Fixed-length Sprint, one month or less | Work flow; Sprints not required | May keep Sprints or run independent replenishment and review cadences |
| **Accountabilities** | Product Owner, Scrum Master, and Developers per Scrum Guide | Starts from current structure; needs clear accountability and decision rights | Flexible; if claiming Scrum, Scrum accountabilities must stay intact |
| **Planning** | Sprint Planning, Product Backlog, Sprint Goal, Sprint Backlog | Capacity- and policy-driven replenishment/pull; flow-based forecasting | May keep Sprint Planning, replenish continuously, or combine across horizons |
| **Inspection & improvement** | Daily Scrum, Sprint Review, Sprint Retrospective | Suitable feedback loops reviewing workflow, service quality, and improvement | Pick useful cadences; avoid duplicate meetings producing no decisions |
| **WIP limits** | Prescribes no standard WIP number | Core mechanism controlling started work | Commonly applies WIP limits to active work boards |
| **Metrics** | May use metrics supporting goals and forecasts | WIP, throughput, cycle time, work item age, SLE, related signals | Use flow data to inform decisions and forecasts, never rank individuals |
| **Quality** | Increment must meet Definition of Done | Needs transparent completion and quality policies fit for product | Protect DoD if using Scrum; never lower safety bars under any model |

### Two Non-Identical Phrasings

**"Scrum with Kanban"** typically means a Scrum Team **keeps the full Scrum framework** while adding flow visibility, WIP policies, and Kanban practices to improve value delivery inside Sprints.

**"Scrumban"** is often used more broadly: keeping goals and periodic reviews, yet selecting and pulling work continuously without necessarily keeping all Scrum events or accountabilities.

**Never claim a team practices full Scrum if it deliberately drops the Sprint Goal, Product Owner, or mandatory Scrum events.** A team may freely choose another suitable approach; what matters is naming the practice honestly and understanding trade-offs.

## 3. Start from Workflow Needs, Not Method Labels

Before picking a model, examine **actual needs**:

- Does work arrive **in preparable batches** or **continuously and unpredictably**?
- Does the team need **shared product goals across periods** or primarily serve an **independent request stream**?
- Can items be split into **small, integrated, verifiable slices**?
- How much work requires **immediate reaction** due to production bugs, data safety, or external obligations?
- Do wait times sit in **review, testing, partners, approvals, design**, or elsewhere?
- Who holds authority to decide **value, priority order, and risk**?
- Does the team have consistent enough data for **conditional forecasting**?

### Preliminary Selection Matrix

| Context | Direction to Consider | What Must Be Clarified |
| --- | --- | --- |
| Product team advancing short-term goals and shipping regular Increments | **Scrum**, optionally adding WIP limits, work item age, and throughput tracking | Preserve Sprint Goal, DoD, and Scrum accountabilities/events |
| Operations team receiving continuous bugs/support with volatile priorities | **Continuous-flow Kanban** with pull and expedite policies | Start/finish boundaries, priority authority, aging/SLE handling |
| Team balancing goal-driven product work with risky operational interrupts | Intentional blend: **keep goal/review cadences** alongside flow policy for interrupts | Capacity reserved for urgent work, reprioritization rules, quality guards |
| External dependencies cause more waiting than coding capacity | Focus on **Kanban metrics, blocker management, and integration contracts**, regardless of org frame | Never just add meetings or rename board columns |
| Team lacks integration testing and frequently ships defects | Add **XP: CI, TDD, refactoring, pairing, and testing** | Measure whether technical changes improve defects and meet standards |

No universal **headcount, bug-rate, or WIP threshold** dictates the choice. Ratios can frame hypotheses and experiments, never hard laws for all teams.

## 4. Two Typical Combined Models

### 4.1. Model A — Keep Scrum Intact, Add Kanban to Improve Flow

The team preserves:

1. **Product Owner, Scrum Master, and Developers** per Scrum accountabilities.
2. **Product Goal, Sprint Goal, and Definition of Done** tied to Scrum's three artifacts.
3. **Sprint Planning, Daily Scrum, Sprint Review, Sprint Retrospective** inside the Sprint.
4. Sprints capable of producing **multiple usable Increments**, each meeting DoD.

The team adds:

- A board showing real workflow stages, including review/test/blocked.
- Experimental **WIP limits** on bottleneck-prone columns.
- A policy to **"finish started work before starting more."**
- Tracking **work item age, cycle time, throughput** alongside the Sprint Goal.
- A policy handling urgent interrupts and dependencies without hiding Sprint impact.

**Example:** At Daily Scrum, Developers notice three stories waiting in review and two nearing the internal SLE. Rather than pulling fresh backlog items, they adapt the Sprint Backlog to help finish slices advancing the Sprint Goal.

In this model, **applying Kanban never replaces the Sprint Goal** or turns Daily Scrum into merely reading WIP numbers. Flow data informs Scrum inspection and adaptation.

### 4.2. Model B — Flow-First Primary Workflow with Goal and Feedback Cadences

The team decides **not to run Scrum Sprints** because small improvements and support requests arrive continuously. They can:

- Maintain a clear **service/product goal** over an operating window.
- Hold **replenishment** sessions pulling clear items into Ready based on capacity.
- Pull work per policy and WIP limits; prioritize aging and blocked items.
- Review outcomes with users and stakeholders on a fitting cadence.
- Hold periodic improvement sessions close in spirit to retrospectives.

The team can call this **Scrumban** or **Kanban combined with Scrum-inspired practices**, while staying transparent that it is **not necessarily Scrum per the Scrum Guide**.

**Example:** A learning platform support team receives daily asks. Weekly, they check their goal of reducing progress-save errors, replenish work as capacity frees up, and handle urgent incidents under a public policy. They do not force every request to wait for a new Sprint to begin.

### 4.3. Combining Models Is Not "Picking a Little of Everything"

When designing a work system, specify:

> **Which mechanisms do we keep, and for what need? Which do we drop, and what risk does dropping create? What data shows our choices work?**

Borrowing Scrum's name for two-week plans and Kanban's name for a drag-and-drop board without goals, WIP policies, or evidence-based improvement is **just renaming vocabulary**, not creating adaptability.

## 5. Designing a Workflow That Reflects Real Work

A useful workflow shows **where each item sits, why it is waiting, who can help, and when work is genuinely finished**.

Example for an online learning platform team:

~~~text
Ideas/Backlog  ->  Ready  ->  Development  ->  Review  ->  Testing/Integration  ->  Done
                     |            |              |                 |
                   Queue        WIP 3          WIP 2             WIP 2

                  [Blocked flagged directly on stalled items]
~~~

Columns and WIP limits are **illustrative**, not mandatory rules. One system might add "Waiting on Partner," "Deploy," or "Verification"; another may stay simpler. Too many columns unused for decisions turn the board into overhead.

### Necessary Measurement Conventions

| Element | Example Convention | What to Avoid |
| --- | --- | --- |
| **Work item** | A story/bug with clear Done criteria; avoid counting subtasks as deliverable items | Splitting tickets artificially to inflate throughput |
| **Start point** | Moment work is pulled into "Development" | Using ticket creation date inconsistently |
| **Finish point** | Meets DoD/Done policy, integrated and verified | Closing when code merges before testing |
| **Blocked** | Cannot advance due to dependency, decision, environment, or risk | Hiding waits inside a generic "In Progress" column |
| **Reopened** | Returned for failing Done conditions; tracked per consistent policy | Erasing bug/rework history to keep dashboards pretty |
| **Expedite** | Truly urgent item with defined criteria and authorized approver | Treating every ask from senior titles as urgent |

### See the Flow, Not Just Busy People

On the board, prioritize these questions:

- Which item has waited longest?
- Has any column hit capacity requiring **swarming/pairing** to finish?
- Are any items aging beyond normal bounds?
- Which items directly serve the Product Goal / Sprint Goal?
- Is urgent work altering delivery capability for planned work?

Never use the board as a scorecard for "who looks busiest." **Local busyness never guarantees healthy value flow.**

## 6. WIP Limits and Pull Principles

**Work in Progress (WIP)** is the count of started items not yet finished within workflow bounds. WIP limits create a signal to **stop starting new work when finishing capacity is saturated**.

### Why Shouldn't Everyone Open Multiple Tickets?

Suppose four developers have twelve stories open simultaneously:

- Three stories wait on the integration environment.
- Four stories wait for code review.
- Two stories lack clear acceptance criteria.
- Three stories are actively coded in parallel.

Starting even more work increases **context switching and waiting**, slowing user feedback. WIP limits do not magically raise throughput automatically, yet they surface bottlenecks and prompt collaboration.

### Setting a Purposeful Limit

1. Observe current WIP and **finishing capacity per stage**.
2. Pick **experimental** limits rather than copying another team's numbers.
3. Clarify what happens when full: **stop pulling** or handle explicit exceptions.
4. When full, swarm on reviews, testing, unblocking dependencies, or splitting big items.
5. Watch cycle time, throughput, item age, and quality long enough to gather real data.
6. Tune limits from outcomes and urgent-work demands.

**Example:** When Review hits capacity (WIP limit = 2), a developer finishing code must not invent a "Ready for Review" buffer column just to hide congestion. The team collaborates on reviews, keeps the item visible, and honors pull policies consistently.

### Pull Does Not Mean "Nobody Can Request Work"

The Product Owner or priority owner still explains value and order; implementers pull work when **capacity and readiness criteria align**. In Scrum, Developers plan and adapt the Sprint Backlog toward the Sprint Goal. Never use "pull" as an excuse to dodge priority accountability.

## 7. Handling Urgent Work Without Breaking Regular Flow

The hardest challenge for hybrid teams is advancing product work while handling **real incidents**.

### Illustrative Work Classes

| Type | Example | Policy to Trial |
| --- | --- | --- |
| **Standard** | User story improving "Continue Learning" button | Pull by priority order, capacity, and WIP |
| **Urgent / Expedite** | Bug exposing progress data or losing submissions | Handle immediately per severity; authorized sign-off; expose displaced work |
| **Fixed date** | Security audit deadline, event date, contract obligation | Prepare dependencies and checks early; avoid last-minute crunch |
| **Risk discovery** | Spike verifying sync API behavior | Timeboxed; outputs evidence and decision, never called a functional Increment |

*Classes of service* are optional policy choices, **not a mandatory Scrumban taxonomy**.

### Expedite Policies Need Clear Boundaries

Example team agreement:

1. Only incidents meeting defined severity criteria receive the expedite tag.
2. Authority to declare urgency is explicit (e.g., incident lead plus product owner).
3. When expedite activates, the team makes visible **which items pause** and forecast impact.
4. Preserve incident handling, testing, and recovery capacity; never drop safety for speed.
5. Post-incident, inspect root causes, quality, and tune priority policies if issues recur.

**No universal rule mandates "always max one expedite"**; limits depend on context and risk. Still, if almost every item gets tagged "urgent," priorities lose meaning and forecasts collapse.

### When Using Scrum and an Expedite Hits Mid-Sprint

In Scrum, **make no changes that endanger the Sprint Goal** and **never lower quality**. Developers clarify and negotiate scope with the Product Owner as new facts arrive. Severe incidents may force updating forecasts and Sprint Backlog—stay transparent instead of pretending the plan did not shift.

If the Sprint Goal becomes **genuinely obsolete**, **only the Product Owner holds authority to cancel the Sprint**. A story proving harder than estimated or a new request arriving does not by itself justify canceling a Sprint.

## 8. Planning Across Different Time Horizons

Scrumban often helps when teams separate **long-range direction** from **near-term selection** and **daily adaptation**.

| Horizon | Decisions | Tools / Practices to Use |
| --- | --- | --- |
| **Long term** | Product Goal, user outcomes, budget and quality bounds | Outcome roadmap, Product Backlog, user research |
| **Medium term** | Priority themes, dependencies, risks, conditional forecasts | Refinement, experiments, throughput/cycle time analysis |
| **Near term (Sprint-based)** | Sprint Goal, selected items, execution plan | Sprint Planning and Sprint Backlog if using Scrum |
| **Near term (Continuous flow)** | Which items replenish and pull next | Readiness criteria, pull, WIP limits, capacity tracking |
| **Daily** | Which items need unblocking, verification, review, or finishing first | Flow board, work item age, Daily Scrum or flow sync |
| **Post-delivery** | Did value land, is quality holding, how should direction adapt? | Stakeholder reviews, user data, Retrospective / improvement review |

### Separating Cadence from Batch Size

**Meeting every two weeks** does not force code to wait two weeks before integrating, testing, or releasing. Teams can:

- Keep two-week Sprints while shipping multiple Done Increments within each Sprint.
- Gather product feedback early as soon as an Increment is ready.
- Replenish continuous streams if operational model allows.
- Review quality, SLEs, and risks on suitable intervals.

Inspection cadences coordinate people; **never let them become an excuse to batch deliveries into big releases**.

## 9. Using Workflow Data to Guide Decisions

To improve, teams need **sufficiently reliable, properly understood data**, not merely colorful dashboards.

### Four Core Flow Metrics

| Metric | Workflow Definition | Decisions Supported |
| --- | --- | --- |
| **WIP** | Items started but unfinished at measurement time | Are we starting too much? Which column needs help? |
| **Throughput** | Items crossing the Done boundary per period | What is our actual delivery rate? |
| **Cycle time** | Elapsed time from start point to finish point for **completed items** | How long does work usually take, and where is the long tail? |
| **Work item age** | Elapsed time from start point to now for **open items** | Which active items risk dragging and need immediate attention? |

**Lead time** can measure from initial request logged to delivery completed. Always specify start and end points clearly because teams use different boundaries.

### Throughput Calculation Example

A team records six weeks of throughput:

| Week | Completed Items |
| --- | ---: |
| 1 | 4 |
| 2 | 5 |
| 3 | 3 |
| 4 | 4 |
| 5 | 4 |
| 6 | 4 |
| **Total** | **24** |

Average throughput is **24 / 6 = 4 items/week**. With 12 comparably sized items left, a **rough arithmetic scenario** at average pace is **3 weeks**; at 3 items/week it is **4 weeks**, and at 5 items/week it is **2.4 weeks**.

This is **neither a statistical confidence interval nor a promise** that all 12 items finish in three weeks. Scope shifts, staffing changes, dependencies, item sizes, and Done-policy shifts can invalidate forecasts.

### Cycle Time Distribution and SLE

A **Service Level Expectation (SLE)** expresses expected elapsed time for an item to traverse the workflow, typically stated as **a time bound and historical probability** from past data.

Example:

> "Historically for comparable stories, roughly 85% finished within 10 calendar days of starting."

When an open item reaches day 8–9, the team proactively checks for blockers. Yet historical percentages **do not guarantee 85% of future items** will behave identically, especially with small samples, mixed item types, or unstable workflows.

**SLE is not an SLA.** A Service Level Agreement may be a formal service commitment with defined obligations; an SLE is a conditional flow-management expectation.

### Never Use Metrics for Individual Rewards or Punishment

A story taking 12 days while blocked on a partner does not prove the implementer is slow. Instead of mandating "every developer closes N tickets," investigate **wait times, rework causes, and systemic improvements**.

## 10. Little's Law and Its Inference Limits

In a **relatively stable** workflow system with consistent measurement boundaries and no sustained backlog growth or shrinkage, long-run averages relate as:

\[
\text{Average WIP} = \text{Average Throughput} \times \text{Average Cycle Time}
\]

For example, a system sustaining **average WIP of 10 items** and average throughput of **5 items/week** has, under appropriate assumptions, an approximate average cycle time of:

\[
\frac{10\ \text{items}}{5\ \text{items/week}}=2\ \text{weeks}
\]

### Practical Implications

If throughput stays flat while WIP balloons, **cycle time risks stretching out**. Instead of opening extra work so everyone "stays busy," try **helping finish already-started items**.

However:

- Little's Law relates averages under **strict stability conditions**, not a formula predicting individual story completion times.
- Teams with volatile throughput, shifting backlogs, or inconsistent data must exercise caution.
- **Lowering WIP does not automatically preserve throughput**; overly tight caps with bad policies can cause idling, starvation, or missing ready work.
- Never derive individual quotas like "x items/person/week."

Kanban helps when **observing actual effects of adjustments**, rather than using a formula to impose rigid policies.

## 11. Which Inspection Sessions Use This Data?

Avoid doubling Scrum and Kanban meetings. Each feedback loop needs its **own purpose and decision authority**.

| Cadence | Core Question | Decisions Produced |
| --- | --- | --- |
| **Daily Scrum / flow meeting** | Which items are aging? Is the Sprint Goal or service at risk? | Swarm blockers, shift support, update Sprint Backlog if used |
| **Replenishment** | Which items are ready to pull next? Is capacity/WIP free? | Refill Ready queue, split items, or flag further discovery |
| **Refinement** | Are upcoming items clear on value, edge cases, and dependencies? | Add acceptance criteria, risks, slices, and rule owners |
| **Product Review / Sprint Review** | What outcomes did the Increment deliver, and how do users respond? | Adjust Product Backlog priorities or direction |
| **Service / flow review** | How are cycle time, throughput, SLE, and defects trending? | Revise flow policies and conditional forecasts |
| **Retrospective / improvement review** | Which habits slow us down? Did the last experiment work? | Adopt, keep, tweak, or drop experiments |

In **Scrum**, Sprint Planning, Daily Scrum, Sprint Review, and Sprint Retrospective **remain the Scrum events**. Teams weave Kanban data into them rather than spawning extra meetings. Refinement is not a fixed-timebox formal event in the Scrum Guide.

In **flow-first** models, cadences need not carry Scrum names; ensure information drives **clear decisions, empowered owners, and follow-up checks**.

## 12. Accountability and Decision Authority Models

Hybrid systems fail when everyone assumes **someone else** owns priorities or quality. A transparent Kanban board never fixes missing ownership by itself.

### If Operating as a Scrum Team Using Kanban

- **Product Owner** maximizes product value and owns Product Backlog management, including item order.
- **Developers** create the Sprint plan, adapt the Sprint Backlog, and uphold Definition of Done to produce usable Increments.
- **Scrum Master** accounts for establishing Scrum and Scrum Team effectiveness—supporting empiricism, removing impediments, and driving improvement.
- **Entire Scrum Team** collaborates on the Sprint Goal in Sprint Planning and shares accountability for delivering a valuable Increment each Sprint.

Kanban policies support **transparency, collaboration, and delivery capability**, never transferring Product Owner duties to a "board manager" or turning the Scrum Master into a task dispatcher.

### If Operating Flow-First Without Full Scrum

The team must still answer:

1. **Who decides item order and urgency?**
2. **Who decides readiness to pull and Done criteria?**
3. **Who resolves clashes among product goals, incidents, and dependencies?**
4. **Who holds authority to accept risk or approve releases per policy?**
5. **Who leads periodic metric reviews and improvement experiments?**

Role titles vary by company, yet **accountability and authority must stay clear**, especially around personal data, safety, and contractual obligations.

## 13. Combining XP to Lower the Cost of Change

A team with a clean board and sensible WIP limits still delivers slowly if code breaks easily, pipelines flake, or API edits repeatedly shatter working flows.

XP practices supporting workflow health:

| Practice | Possible Effect on Flow | What to Verify |
| --- | --- | --- |
| **TDD / automated testing** | Catches logic bugs early; cuts rework loops and manual QA queues | Do tests reflect real risk, stability, and quality? |
| **Continuous Integration (CI)** | Prevents late integration bugs; fast merge feedback | Does the pipeline test enough, run fast, and stay reliable? |
| **Refactoring** | Keeps change cost low as code structure ages | Do tests preserve behavior in small, safe steps? |
| **Pair programming / swarming** | Shares knowledge, unblocks stuck items, reduces handoffs | Does it cut cycle time or bugs without causing overload? |
| **Simple Design / YAGNI** | Avoids speculative complexity; keeps slices small | Are mandatory security or hard-to-reverse architectural needs still met? |
| **Small releases** | Opens more frequent feedback loops | Is each Increment usable, DoD-compliant, and safely released? |

### Example of a Technical Bottleneck

A team notices **API integration stories suffer long cycle times** because contract errors surface only in end-of-cycle testing. They trial:

1. Three-amigos example discussions (PO, Developer, Tester) before starting a story.
2. Writing **contract tests** for success and failure paths.
3. Integrating small branches frequently via CI.
4. Policy against pulling more items while integration tests stay red.
5. Comparing item age, rework bugs, pipeline stability, and user feedback over several cycles.

**Adding CI alone never proves flow improved.** CI must deliver reliable signals, and the team must check whether wait times and quality actually improved.

## 14. Using Sprint Goal, DoD, and Flow to Prevent "Ticket-Closing Theater"

When combining methods, avoid optimizing a local metric at the expense of whole outcomes.

### Three Layers Needed Together

1. **Product Goal / Sprint Goal:** Which outcome truly matters?
2. **Work flow:** How do items move toward that outcome in terms of WIP, waits, and blockers?
3. **Completion quality:** Is the Increment usable, integrated, and compliant with DoD / Done policy?

Closing 20 tickets as "Done" in a Sprint achieves nothing if "Continue Learning" cannot run because API and UI never integrated. **High ticket throughput** proves neither a Done Increment nor Sprint Goal success.

### Upholding Quality in Every Model

In Scrum, any Product Backlog Item failing **Definition of Done** is not part of a completed Increment. In pure Kanban or flow-first Scrumban, teams still need a meaningful **Done** policy covering testing, permissions, data integrity, and operability.

When a data-exposure defect appears, no method permits **skipping permission tests** to boost throughput. Revisit scope, forecasts, and capacity instead of lowering product standards.

### Separating Release Timing from Planning Cadence

A Done Increment meeting release criteria can ship prior to Sprint Review. Flow-first teams can likewise release on demand. **Release cadence need not match meeting, replenishment, or Sprint boundaries**, provided safety controls and decision authorities stay intact.

## 15. End-to-End Case: An Online Learning Team Evolving from Scrum to a Hybrid Model

### 15.1. Hypothetical Context

A Scrum Team (Product Owner, Scrum Master, Developers) owns:

- Building online learning features.
- Fixing bugs affecting study progress.
- Integrating APIs with enterprise clients.
- Handling production incidents and reporting asks.

The team runs two-week Sprints. Sprint Goals typically target a feature, yet urgent asks arrive mid-Sprint and reviews pile up. Sprints often close with many "code done" tasks and few Increments meeting Definition of Done.

Current **Product Goal**:

> "Learners can resume studying on their preferred devices without losing recorded progress."

### 15.2. Baseline Observations Before Changing

Over four weeks, the team logs illustrative data:

| Week | Throughput: Done PBIs/Bugs | Average WIP | Notable Issue |
| --- | ---: | ---: | --- |
| 1 | 4 | 12 | Many stories awaiting review |
| 2 | 5 | 11 | Late API error discovery |
| 3 | 3 | 13 | Production incident |
| 4 | 4 | 12 | Integration testing crammed at Sprint end |
| **Total / Average** | **16 items / 4 per week** | **12 items** | Multiple hypotheses to probe |

The team lacks grounds to blame "Scrum makes us slow." Causes could be excessive WIP, API dependencies, integration quality, or unclear expedite rules.

### 15.3. Choosing the Model: Keep Scrum, Add Kanban and XP

Because the team can still form coherent Sprint product goals, they keep **the Scrum framework** and run a four-week trial:

- Product Owner continues ordering the Product Backlog.
- Scrum Team crafts a valuable **Sprint Goal** in Sprint Planning.
- Developers keep Sprint Backlog adaptable.
- Board shows **In Progress – Review – Testing/Integration – Done**.
- Set **experimental WIP limits** on In Progress and Review; stop pulling new work when clogged.
- Define an **expedite policy for severe incidents**, logging Sprint Goal and forecast impact.
- Add **contract tests and CI** for progress read/write flows.
- Daily Scrum inspects aging items, blockers, and Sprint Goal progress; Sprint Review inspects real Increments; Retrospective evaluates the trial.

**Note:** This is **Scrum with Kanban**, not "we dropped Scrum because we use a board."

### 15.4. Simple Policy Example

~~~text
GOAL:
  Learners reopen latest lesson with valid permissions and reliable progress data.

START POINT:
  PBI/bug pulled by Developers into In Progress.

FINISH POINT:
  Meets Definition of Done, integrated and verified.

EXPERIMENTAL WIP:
  In Progress <= 3 PBIs/bugs.
  Review <= 2 PBIs/bugs.
  Limits are local experiments, not universal benchmarks.

WHEN REVIEW IS FULL:
  Prioritize reviews, pairing/swarming, and unblocking.
  Never invent labels to hide WIP or pull extra items.

URGENT WORK:
  Severe data/access incidents per agreed criteria.
  Incident lead coordinates with PO and Developers; log plan impact.

QUALITY:
  Never lower DoD; verify permissions, data, integration, and regression.

INSPECTION:
  Daily Scrum: Sprint Goal, aging items, blocked.
  Sprint Review: Increment and feedback.
  Retrospective: WIP, cycle time, throughput, quality.
~~~

### 15.5. A Mid-Sprint Situation

On day four, the team finds duplicate progress-save requests can corrupt study order. Simultaneously, business asks for an achievement-badge dashboard.

**Intentional handling:**

1. Progress bug severity is assessed under expedite policy immediately, without waiting for Sprint Review.
2. Developers surface the blocker, prioritize restoring data integrity, and rerun integration tests.
3. Product Owner evaluates impact on Sprint Goal, backlog order, and scope if needed.
4. Badge dashboard request enters Product Backlog for refinement and ordering, never injected into the Sprint solely on request.
5. After fixing, the team checks whether the Increment satisfies DoD and usability.

**Sprint Goal** shows what outcome to protect; **Kanban** exposes blocked work; **XP** supplies safe testing and integration.

### 15.6. Hypothetical Trial Outcomes

Over the next four weeks, the team records:

| Metric | Prior 4 Weeks | Next 4 Weeks | Cautious Interpretation |
| --- | --- | --- | --- |
| Throughput | 16 items | 20 items | Up from 4 to 5/week over a short sample |
| Average WIP | 12 items | 8 items | Fewer simultaneous open items |
| Median cycle time | 11 days | 8 days | Encouraging sign; watch long tail |
| Items waiting review past internal threshold | 6 | 3 | Confirm item types and boundaries stayed constant |
| Severe defects escaping to production | 1 | 1 | Small sample shows no clear quality gain yet |

All figures are **illustrative**. Reduced cycle time cannot be credited solely to WIP limits: an API dependency may have cleared, fewer incidents happened, or stories were sliced smaller.

### 15.7. Decision After Two Sprints

A responsible conclusion:

> "WIP and cycle time dropped during the trial, throughput rose modestly, and quality showed no regression. We will extend the WIP policy one more cycle, inspect cycle time distribution and aging open work, and assess contract test impact. Expedite policy and DoD remain unchanged."

This is **data-informed improvement**, not claiming a permanently perfected process.

## 16. Another Context: When to Switch to Flow-First

An API support and bug-fixing team receives almost all asks **unpredictably mid-period**. They tried two-week Sprints, yet constantly rewrote the whole list due to incidents and partner shifts. Their Sprint Goal degraded into "Resolve tickets arriving this Sprint."

The team evaluates:

1. Does a **meaningful shared goal** stay stable enough for Sprints?
2. What share of capacity goes to same-day reactive work, including support?
3. Can priorities, capacity, and quality be managed better via **continuous flow**?
4. Without full Scrum, how are **value accountability and improvement** safeguarded?

They can adopt Kanban as their primary system:

- Short replenishment sessions when Ready runs low.
- Clear expedite rules and suitable WIP limits.
- Explicit start/finish boundaries, SLE, and item classes.
- Service reviews with stakeholders weekly or monthly as needed.
- Improvement experiments targeting reviews, testing, and external dependencies.

This does not make the team "less Agile." **Agility is adapting through value and feedback, not counting Sprint Planning meetings.**

Still, once Scrum's three accountabilities, events, and artifacts are gone, call the approach honestly rather than claiming Scrum Guide compliance.

## 17. Designing a Controlled Transition Experiment

Never overhaul the whole system at once just because "Scrumban" sounds appealing. Treat transitions as **experiments**.

### Experiment Template

| Field | What to Record |
| --- | --- |
| **Problem** | e.g., stories wait too long in review/QA; urgent bugs continually derail plans |
| **Baseline data** | WIP, cycle time distribution, throughput, blocked rate, defects, user feedback |
| **Hypothesis** | Limiting WIP and helping finish aging items before pulling more will cut cycle time |
| **Change** | Which columns get WIP limits, who enforces them, expedite exception rules |
| **Observation window** | e.g., 2–4 weeks or enough item cycles; state why |
| **Primary metrics** | Cycle time, blocked item age, Done ratio, review wait time |
| **Guardrails** | DoD, severe defects, data loss, team overload, user feedback |
| **Decision** | Keep, adjust, drop, or investigate further with context |

### Seven Transition Steps

1. **Observe current reality:** Method names matter less than real queues, bugs, and value.
2. **Clarify improvement goal:** e.g., "ship learner changes faster and safer" instead of "adopt Scrumban."
3. **Keep what already creates value:** Never drop Sprint Goals, user reviews, or CI merely for a rebrand.
4. **Add minimal high-leverage policies:** Start with real workflow stages, WIP, blockers, and priority ownership.
5. **Collect consistent data:** Never alter Done mid-trial and compare throughput anyway.
6. **Check effects alongside quality and outcomes:** Better speed numbers paired with bugs or overtime fail guardrails.
7. **Decide and communicate:** Keep current model, accountabilities, changes, and next review checkpoint transparent.

A disproven experiment **still creates valuable learning** if the team understands why it failed. Never blame the proposer or cling to unproven policies just to save face.

## 18. Anti-Patterns to Avoid

| Misconception or Anti-Pattern | Consequence | Remedy |
| --- | --- | --- |
| **"Scrumban is just Scrum with a Trello board."** | New label without flow policies | Define start/finish, WIP, pull, blocked, and inspection cadences |
| **"With WIP limits, we don't need product goals."** | Optimizes ticket volume without direction | Keep Product Goal/outcome or owned service objectives |
| **"Scrumban lets us drop Scrum events arbitrarily and still call it Scrum."** | Confuses accountabilities and commitments | Name honestly as Scrum with Kanban or flow-first |
| **"Product Owner must assign daily tasks because urgent work exists."** | Erodes self-management and creates decision bottlenecks | PO owns value/backlog; Developers manage execution |
| **"Cutting WIP means leaving people with less work."** | Confuses flow focus with idleness | Explain finishing priority, pairing on reviews/tests, cutting queues |
| **"Every item is marked expedite."** | Flow stays disrupted; forecasts fail | Enforce genuine severity criteria and review expedite frequency |
| **"High throughput equals team success."** | Incentivizes tiny tickets or skipped QA | Check quality, Increments, outcomes, and counting consistency |
| **"Daily Scrum must read every ticket aloud."** | Wastes time without adapting the plan | Focus on Sprint Goal, aging/blocked items, and next actions |
| **"Kanban teams don't need TDD or CI."** | Integration bugs keep causing queues and rework | Apply engineering practices matched to risk and measure effects |
| **"Cycle time means coding hours."** | Ignores waiting and dependencies | Measure elapsed time from start to finish with clear boundaries |
| **"One week after a change proves success."** | Natural noise mistaken for impact | Inspect multiple cycles, distributions, and confounding shifts |
| **"Sprint plans can never change under any circumstance."** | Ignores new facts or severe bugs | Protect Sprint Goal and DoD while adapting Sprint Backlog |
| **"Code merged means Increment Done."** | Exposes security and quality risks | Call Done only when DoD-compliant and usable |
| **"Switching methods fixes staffing or priority politics."** | Accountability stays fuzzy | Clarify decision rights, collaboration, and systemic risks |

## 19. Self-Assessment Framework for Hybrid Models

When a team claims Scrumban, ask these questions rather than checking "did you follow fixed steps?":

| Lens | Key Question | Evidence Expected |
| --- | --- | --- |
| **Value** | Which user outcomes is the team improving? | Product Goal or service objective, feedback, outcomes |
| **Accountability** | Who orders the backlog, plans work, and ensures quality? | Clear decision rights; minimal disputes or fuzzy handoffs |
| **Flow** | Which stages do items traverse, and where do they stall? | Accurate board, blocked flags, WIP, work item age |
| **Forecasting** | How are historical data and assumptions applied? | Throughput/cycle time with clear bounds; conditional forecasts |
| **Quality** | How do we verify an Increment/item is truly Done? | DoD/quality policy, testing, integration |
| **Urgency** | What justifies bypassing normal order? | Expedite criteria, approver, logged impact |
| **Learning** | What did the last experiment change, and what happened? | Hypothesis, before/after data, guardrails, decision |
| **Sustainability** | Is overtime silently propping up metrics? | Overload signals, defect spikes, attrition, team input |

Without **goals, accountability, flow policies, and quality**, renaming a method rarely fixes anything.

## 20. Practice Exercises

### Exercise 1 — Choosing a Model by Context

Three teams:

1. **Team A:** Builds product features toward quarterly goals, ships Increments every Sprint, rarely sees urgent bugs.
2. **Team B:** Handles continuous API incidents and asks; most tickets arrive mid-period.
3. **Team C:** Holds a clear product goal, yet 30–40% of capacity goes to production support and integration testing.

**Task:** Propose an initial direction for each team: Scrum with Kanban, flow-first, or keeping current practice plus one change. Name **at least two facts to verify** before deciding.

**Hint:** Never rely on a percentage as an absolute rule. Check Sprint Goal viability, capacity, urgency levels, and Increment verification capability.

### Exercise 2 — Designing Workflow and WIP

A team has stages: "Unclear – Ready – In Progress – Review – Test – Done," routinely showing six stories stuck in Review with two available reviewers.

**Task:** Propose:

- Start point and finish point.
- Criteria to pull into "In Progress."
- Experimental WIP limits for "In Progress" and "Review" with rationale.
- Actions when Review is full and blocked rules.
- Two metrics to check impact after several weeks.

**Hint:** No single pre-set WIP number is universally right. Explain why your trial limits fit current bottlenecks and what would trigger adjusting them.

### Exercise 3 — Handling Urgent Work Mid-Sprint

Sprint Goal: "Learners reopen their latest valid lesson." Mid-Sprint, the team receives:

- A bug letting another account read someone else's study progress.
- A request to add achievement badges.
- An internal library upgrade with no immediate security risk.

**Task:** Apply expedite rules and Scrum accountabilities to classify all three. Write a short Daily Scrum update stating priority action, Sprint Backlog impact, and what to discuss with the Product Owner.

**Hint:** Access-control bug requires immediate severity assessment and handling; badges never jump into the Sprint unexamined; mandatory quality bars stay intact.

### Exercise 4 — Reading Flow Data Conditionally

A team finished **4, 5, 3, 4, 4, 4** items across six weeks; **12 roughly comparable items** remain. Average WIP is 10 items.

**Task:** Compute average throughput, two delivery-time scenarios at 3 and 5 items/week, and explain why completion date cannot be guaranteed. Assuming system stability at average throughput, use Little's Law to estimate average cycle time and note its limits.

**Suggested answer:** Throughput **4 items/week**; **4 weeks** at 3/week and **2.4 weeks** at 5/week. Little's Law under stability assumptions gives average cycle time **10 / 4 = 2.5 weeks**. This never guarantees individual item durations.

### Exercise 5 — Fix the Pipeline or Change the Process?

A team's WIP is low, yet API integration stories wait 7–10 days because the pipeline is flaky, contract tests are missing, and vendors reply slowly.

**Task:** Compare three moves: cut WIP further, add status meetings, or invest in contract tests and pipeline stability. Pick a priority trial, define metrics, guardrails, and what would invalidate your hypothesis.

**Hint:** Low WIP does not mean flow is healthy. Target the observed wait causes directly.

### Exercise 6 — Spotting Inaccurate Method Naming

A team claims "We run Scrum with Kanban" yet has no Product Owner, no Sprint Goal, and skipped Sprint Review and Sprint Retrospective—keeping only a Kanban board and WIP limits.

**Task:** Explain why the claim misleads stakeholders. Propose **two clean options**:

1. Restore missing Scrum essentials alongside Kanban.
2. Call the approach Kanban / flow-first with tailored practices, defining explicit accountabilities and feedback loops.

**Hint:** Neither choice is "inferior"; transparency between label and real operation is what counts.

### Exercise 7 — Designing a Scrumban Transition Experiment

Baseline: 16 items per four weeks, average WIP 12, median cycle time 11 days, frequent integration bugs. The team wants WIP limits, contract tests, and an expedite policy.

**Task:** Plan a four-week trial: goal, interventions, data to collect, guardrails, decision owners, impact review, and review date. Explain the challenge of changing **multiple variables simultaneously**.

**Hint:** Pick clear observable targets; note concurrent changes so before/after shifts are never claimed as pure single-cause proof.

### Exercise 8 — Sketch Your Own Hybrid Model

Pick a hypothetical product combining feature development, operations, and partner dependencies. Sketch:

- Demand sources and priority decision authority.
- Workflow, start/finish points, and trial WIP limits.
- Policies for expedite, fixed-date, and discovery work.
- Cadences for reviewing Product Goal/outcomes, flow, and improvement.
- Technical quality gates required before Done.

**Evaluation criteria:** Your model explains **why** each practice exists, who decides, what evidence verifies it, and risks if a mechanism is dropped.

## 21. Checklist for Intentional Scrumban Adoption

- [ ] Did the team describe a **real workflow problem** rather than just picking a trendy name?
- [ ] Did communication clearly distinguish **Scrum with Kanban** from **flow-first Scrumban**?
- [ ] If claiming Scrum, are Scrum accountabilities, events, artifacts, and commitments intact?
- [ ] Are product/service goals and value criteria clear?
- [ ] Are decision rights clear for **prioritizing, pulling, verifying quality, and releasing**?
- [ ] Does the board show real states, including review queues, testing, and blocked items?
- [ ] Are start point, finish point, and item-counting rules consistently defined?
- [ ] Are WIP limits experimental rather than copied blindly?
- [ ] Does a **"finish before starting more"** policy apply where fitting?
- [ ] Do expedite and fixed-date policies have clear criteria, approvers, and visible impact tracking?
- [ ] Were feedback loops selected cleanly without duplicate meetings serving the same goal?
- [ ] Does the team monitor WIP, throughput, cycle time, and work item age when helpful?
- [ ] Are SLEs/forecasts presented conditionally rather than as statistical guarantees or SLAs?
- [ ] Are CI, testing, refactoring, and XP practices chosen against observed bottlenecks?
- [ ] Is Definition of Done or quality policy preserved instead of trading quality for ticket counts?
- [ ] Are Increments usable, integrated, and protecting access/data?
- [ ] Does each trial define hypothesis, duration, metrics, guardrails, and review decisions?
- [ ] Do before/after comparisons account for item mix, capacity, dependencies, and normal variance?
- [ ] Do metrics drive system learning rather than individual ranking or pressure?
- [ ] Is there a plan to adapt the model when context shifts rather than freezing it forever?

This checklist helps teams **audit internal consistency of their collaboration mechanisms**, not grade how "pure Scrum" or "pure Kanban" they look.

## 22. Summary

- **Scrumban names ways of combining Scrum and Kanban without a single universal rulebook.** Always state which cadences, pull/WIP policies, and decision authorities actually operate.
- **Scrum with Kanban is still Scrum:** never drop Sprint Goal, Product Backlog, Sprint Backlog, Definition of Done, accountabilities, or Scrum events just because Kanban practices are added.
- **Flow-first suits continuous request streams** provided priority ownership, quality, feedback, and improvement stay transparent. Never force artificial Sprints where they hinder work.
- **WIP limits, pull, and item age** expose bottlenecks; throughput and cycle time support conditional forecasting. Never turn flow numbers into value proxies or individual productivity scores.
- **Urgent policies need boundaries.** Handle severe incidents fast while exposing schedule impact, never sacrificing security or data integrity.
- **XP supplies technical delivery capability:** TDD, CI, refactoring, pairing, and small releases cut rework and accelerate feedback when matched to root causes.
- **Combinations must be tested and verified.** Real flow, quality, and outcome evidence matters infinitely more than what you name your board or meetings.

When considering Scrumban, ask: **"Which mechanisms must we keep to create value and protect quality, which must we add so work flows smoothly, and what evidence will test whether the combination actually helps?"**
