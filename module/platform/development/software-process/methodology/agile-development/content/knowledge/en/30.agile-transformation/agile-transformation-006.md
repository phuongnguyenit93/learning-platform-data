# Agile Transformation: Adjusting Task Assignment, Evaluation, and Resource Allocation Mechanisms

A company building a workshop registration platform declares it has transitioned to Agile: teams have Kanban boards, hold Daily Scrums, and work in two-week Sprints. Yet department heads still assign tasks directly to individual Developers at the start of the week, with each person serving three projects simultaneously; individual KPIs reward ticket counts and story points; the Product Owner cannot reorder the Product Backlog without clearing three management levels. When a production bug hits, people working on the Sprint Goal are pulled to fix incidents while original commitments remain unchanged. At Sprint end, many tickets are closed, yet the seat-confirmation feature still fails the Definition of Done.

The problem does not lie in meeting names. **Task assignment, evaluation, and resource allocation mechanisms are sending signals that clash with Agile goals.** More work is pushed in than can finish; individual targets reward maximizing task counts over collaborating to build Increments; reshuffling teams inflates wait times and context-switching costs.

Conversely, replacing every mechanism with a slogan of “self-management” is not enough either. Organizations still must choose investments, protect quality, fulfill HR duties, meet financial/legal constraints, and handle urgent priorities. A credible transformation **redesigns daily decisions**: who defines value, who selects work and how to execute it, when a new item may start, what evidence evaluates outcomes, which goals receive stable capacity funding, and how to adjust when needs change.

This lesson belongs to the **Agile Transformation** chapter of the **AGILE_DEVELOPMENT** module. The module's goal is understanding Agile values and principles for adaptive development via early feedback and incremental product delivery; practicing user stories, backlogs, Scrum, Kanban, XP, and workflow metrics for effective coordination. This lesson focuses on **adjusting task assignment, evaluation, and resource allocation** so mechanisms stop undermining value delivery and learning from feedback.

All company figures, budgets, team names, timelines, and templates here are **hypothetical scenarios for learning**. No single budget split, bonus model, or review cycle fits every organization. Changes touching employment contracts, privacy, non-discrimination, unions, or compensation must undergo review under applicable policies and laws; examples do not replace HR or legal counsel.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why task assignment, evaluation, and capacity funding must align with **value, quality, workflow, and continuous improvement**.
2. Distinguish **push assignment**, **pull systems** (pulling by capacity/policy), accountable self-management, and abandoned governance.
3. Design policies for selecting and starting work from the Product Backlog/Ready queue, WIP limits, expedite handling, and unplanned work.
4. Separate roles of **Product Owner, Developers, Scrum Master, leadership, HR, finance, and risk controls** across decisions.
5. Spot KPIs creating perverse behavior when rewarding **task counts, busy hours, story points, or individual velocity**.
6. Design evaluation combining **user outcomes, quality, flow, learning, and collaborative contributions**, never reducing individuals to one metric.
7. Separate **system/team evaluation** from **individual staff capability development**, covering fairness, privacy, and data boundaries.
8. Explain benefits and trade-offs of **stable product teams**, product/value-stream funding, short-term staffing, and milestone project funding.
9. Model **usable capacity**, allocating for product development, operations, mandatory obligations, and buffers with transparent assumptions.
10. Adapt portfolios and decision rights when budgets, demand, or product evidence change.
11. Design an **incremental transformation roadmap** with baselines, experiments, guardrails, review dates, and feedback loops.
12. Analyze workshop cases, calculate examples, and craft an actionable team proposal.

## 2. Three Mechanisms Form One Behavioral System

### 2.1. Task Assignment Governs What Starts

Task assignment answers:
- Who holds authority to set goals and priority order?
- Where does work enter the system?
- When can a person or team pull a new item?
- Who adjusts plans when new facts arrive?
- How are urgent work and external dependencies handled?
- Who is accountable for ensuring a slice meets the Definition of Done?

### 2.2. Evaluation Governs What Counts as Success

Evaluation answers:
- Does the organization measure **output volume** or **user outcomes**?
- How are quality and long-term impact protected?
- Are hard-to-count contributions—support, reviews, mentoring, incident prevention—recognized?
- Is a disproven hypothesis that saved wasted investment judged fairly?
- Is evaluation used to **improve the system** or surveil individuals?
- How are career growth, pay, and individual feedback handled without distorting flow metrics?

### 2.3. Resource Allocation Governs What Is Possible

Resource allocation answers:
- How much **stable capacity** is funded for a product or value stream?
- How do shared specialists serve teams without becoming bottlenecks?
- When priorities shift, do we adjust **goals and backlogs** or constantly shuffle people across teams?
- Is capacity reserved for maintenance, security, operations, tech debt, and incidents?
- At which milestones are budgets reviewed on evidence?
- How are switching, onboarding, and lost-system-knowledge costs accounted for?

### 2.4. A Dysfunctional Feedback Loop

~~~mermaid
flowchart TD
    A[Managers push multiple tasks to individuals] --> B[WIP and context switching climb]
    B --> C[Long cycle times, review and test queues pile up]
    C --> D[Value milestones missed]
    D --> E[Poor ratings based on local task counts/dates]
    E --> F[Incentivizes closing tiny tasks, skipping collaboration]
    F --> G[Integration and quality degrade]
    G --> D
    D --> H[People shifted between projects to firefight]
    H --> B
~~~

This depicts a **plausible recurring loop**, not a claim every company runs this way. Fixing it takes more than changing Daily Scrum format; inspect the **signals, decision rights, and funding streams** driving behavior.

### 2.5. A Sounder Coordination Loop

~~~mermaid
flowchart TD
    A[Product Goal and customer needs] --> B[Transparent, single-ordered Product Backlog]
    B --> C[Stable-capacity team pulls work within WIP]
    C --> D[Increment meets Definition of Done]
    D --> E[Release and inspect feedback]
    E --> F[Outcomes, quality, flow, learning]
    F --> G[Adapt backlog, policies, and funding]
    G --> B
    G --> H[Build capability and clear org impediments]
    H --> C
~~~

Here, evaluation and funding **do not disappear**; they give teams conditions and accountability to do meaningful work.

## 3. Diagnosing Current State Before Changing Mechanisms

Major structural shifts driven by gut feel breed red tape and distrust. Observe **real decisions and actual workflow**, rather than running “are we Agile yet?” surveys.

### 3.1. Current-State Mapping

Trace one recent user story:
1. Where did the request originate? Who verified the user need?
2. Who ordered the backlog? How many parallel priority lists exist?
3. Who assigned individual execution? Can the team organize coordination itself?
4. When did the item start? How many items were open concurrently?
5. How many waits hit review, environments, decisions, or approvals?
6. When interrupted, who updated forecasts and what was paused?
7. When did it meet DoD? Was there another release queue afterward?
8. What value and feedback did users experience?
9. Who was rated high/low across this chain and on what signals?
10. Which funding stream paid for it; was it interrupted for another project?

### 3.2. Three Common Mismatches

| Stated goal | Contradictory actual mechanism | Resulting behavior |
| --- | --- | --- |
| “Focus on the Sprint Goal” | Department heads assign off-Sprint work directly to individuals | Sprint Goal loses meaning; plans shift invisibly |
| “Cross-functional teamwork” | Individual KPIs count closed tickets; helping peers gets zero credit | People grab easy tickets, avoid shared reviews/tests |
| “Ship software continuously” | People staffed on three-week projects; teams reshuffle nonstop | Repeated onboarding/handoffs; weak CI and ownership |
| “Fast feedback” | Minor edits cross the same multi-tier approvals as big data shifts | Late learning, piling backlogs |
| “Quality matters” | Bonuses reward hitting dates regardless of defects or recoverability | Defects pushed to QA/production; tests skipped |
| “Team autonomy” | Managers dictate every task and technical design | Teams cannot adapt to new evidence |

Never assume a KPI **always** triggers these behaviors. Treat them as hypotheses to test with data, observation, and safe talks with practitioners.

### 3.3. Minimal Pre-Change Baseline

| Lens | Data to gather | Question |
| --- | --- | --- |
| **Value** | Task completion rates, user feedback, product goals | Are users actually better off? |
| **Flow** | Throughput, cycle time distribution, WIP, work item age | How does work move through the system? |
| **Quality** | Severe defects, production escapes, rework, recovery | Is quality traded off for speed? |
| **Prioritization** | Priority-churn frequency and off-channel requests | How many competing steering streams exist? |
| **Capacity** | Cross-project staffing churn, onboarding times, shared bottlenecks | Is capacity stable? |
| **Evaluation** | Real bonus/recognition criteria and resulting behaviors | Do incentives fit goals? |
| **Decisions** | Approval tiers, wait times, blocker causes | Which controls add value vs. pure delay? |

Protect personal data and never attach individual names to infer productivity. **Baselines serve system improvement**, not finding scapegoats.

## 4. Assignment Mechanisms: From “Pushing Tasks to People” to “Pulling Work to Finish”

### 4.1. Push and Pull Differ at When Work Starts

**Push assignment:** coordinators assign multiple tasks upfront per person regardless of active WIP: e.g., “A takes three UI tickets, B takes four API tickets, C takes two bugs.” Open work piles up while people juggle everything in parallel.

**Pull system:** work has clear ordering and readiness criteria; as capacity opens, individuals/teams **pull items per WIP policy and shared goals**, finishing before starting more. Pull does not mean picking random tasks on whim.

| Decision | Typical push | Policy-driven pull |
| --- | --- | --- |
| Which item goes first? | Multiple managers push tasks | Transparent Product Backlog / priority |
| When does it start? | Immediately when assigned, even if overloaded | When capacity frees and pull rules hold |
| WIP | Grows with headcount and requests | Capped at suitable workflow stages |
| Blockers | Individual scrambles alone | Team swarms to unblock per policy |
| Completion | Optimizes individual task closure | Focuses on Increments truly meeting Done |
| Priority shift | Assign extra people or surprise tasks | Transparent trade-offs; responsible replanning |

### 4.2. Pull Does Not Abandon Leadership

Leaders/teams still need:
- Product Goal and value criteria.
- Ordered list of work.
- Explicit Ready/Started/Finished rules.
- Decision authority and blocker owners.
- WIP limits and expedite rules.
- Quality, security, and operational guardrails.
- Outcome inspection and improvement loops.

Saying “everyone just pick whatever” across 100 fuzzy PBIs **is not a mature coordination system**.

### 4.3. Workshop Registration Board Example

~~~text
Intake --> Ready --> Doing --> Review --> Verify --> Done
                      ^ STARTED                     ^ FINISHED

Illustrative conventions:
- Intake: new requests, uncommitted.
- Ready: prioritized with enough info to pull.
- Doing: work actively underway.
- Review/Verify: still counts toward WIP.
- Done: meets agreed Definition of Done.
~~~

Suppose a team tests capping:
- Doing ≤ 3 items.
- Review ≤ 2 items.
- Total WIP from Started to Finished ≤ 5 items.

These are **hypothetical trial caps**, not a formula derived from headcount. If Review fills up, policy calls for **helping finish reviews** before pulling into Doing. If an item blocks, **it stays inside WIP**; bouncing it back to Ready just to look clean hides reality.

### 4.4. Assignment Mechanisms Include Saying No or Reshaping Execution

An accountable team must be able to respond:
- “This story lacks clear acceptance criteria; unsafe to start.”
- “Urgent production issue arrived; let's renegotiate scope.”
- “To meet DoD, we must prioritize tests ahead of the next UI branch.”
- “We can ship a smaller valuable slice sooner.”
- “Capacity cannot hold both goals simultaneously; please choose one.”

**Pushing back with evidence never excuses dropping goals.** Autonomy carries accountability to explain trade-offs, update forecasts, and protect quality.

## 5. Who Decides What? Product Owner, Developers, Scrum Master, and Managers

### 5.1. Accountabilities in Scrum

If using Scrum per Scrum Guide 2020:
- **Product Owner** is accountable for maximizing product value and effective Product Backlog management, including Product Goal and ordering.
- **Developers** are accountable for planning the Sprint Backlog, adapting daily toward the Sprint Goal, upholding quality via Definition of Done, and creating useful Increments.
- **Scrum Master** is accountable for Scrum effectiveness and helping the organization improve Scrum and remove impediments.
- The **Scrum Team** is self-managing and cross-functional, with zero internal sub-teams or hierarchies per framework definition.

Organizational leaders still hold accountabilities for **funding, staffing, strategy, legal compliance, and working conditions**. Those duties do not make them daily task assigners inside a Sprint.

### 5.2. Sprint Goals Are Directional Commitments, Not Rigid Task Lists

In Sprint Planning, the Scrum Team sets the Sprint Goal and selects feasible work. Developers plan execution. When new work arises:
- Do not quietly inject extra tasks while keeping expectations frozen.
- Product Owner and Developers **renegotiate scope** cleanly without endangering the Sprint Goal.
- If new work threatens the Sprint Goal, make trade-offs explicit and adapt coordination.
- If the Sprint Goal turns obsolete due to shifting reality, the Scrum Guide permits **the Product Owner to cancel the Sprint** under proper conditions; this is never a weekly habit for casual interruptions.

**Self-management does not grant Scrum Teams budget or security override powers**, nor does people management entitle managers to secretly rewrite Sprint Backlogs as individual task queues.

### 5.3. Illustrative Decision-Rights Matrix

| Decision | Primary accountable owner | Collaborators | Guardrail |
| --- | --- | --- | --- |
| Product Goal & Product Backlog order | Product Owner | Stakeholders, Developers | Strategic & value transparency |
| Sprint Goal & Sprint work selection | Scrum Team per accountabilities | PO / Developers | Feasibility, DoD, real capacity |
| Technical split, pairing, testing | Developers | PO when scope/value affected | Quality and safety |
| WIP policy & blocker handling | Workflow team per agreement | PO, dependency coordinators | Never hide WIP; clear bounds |
| Multi-product portfolio priority | Portfolio leaders / authorities | Product leadership, finance | Goals and budget |
| Hiring, appraisal, compensation | Authorized managers / HR | Employees, relevant experts | Fairness, privacy, law |
| Data permission or compliance review | Policy-authorized roles | Developers/security/legal | Never drop mandatory controls |
| Severe incident | Incident lead / on-call per process | Impacted stakeholders | Protect users and recover |

This table illustrates **separation of authority**, never replacing any real company's policies. Avoid both extremes: **managers decide every detail**, or **nobody owns final accountability**.

## 6. Policies for Urgent Work, Off-Stream Requests, and Dependencies

### 6.1. “High Priority” Creates Zero Extra Capacity

Suppose a team holds five WIP items and a severe production bug hits. Demanding the bug get fixed while keeping every deadline intact drives overtime or skipped tests.

A sound policy defines:
1. Severity tiers: safety/data risk, service outage, hard external deadlines, routine work.
2. Who has authority to **expedite** an item?
3. When temporary WIP exceptions apply, and which active work **pauses or swaps out**?
4. Who communicates trade-offs to the Product Owner and stakeholders?
5. When the queue is reviewed so everything doesn't get stamped “urgent”?
6. How an independent incident-response track is protected?

**Expedite is a controlled exception**, never a shadow backlog for louder stakeholders.

### 6.2. Capacity Buffers and Demand Types

Teams do more than build new features. Demand spans:
- Product work serving the Product Goal.
- Production support, bugs, and incidents.
- Security, compliance, and dependency upgrades.
- Test automation, refactoring, and tech-debt reduction.
- Skill learning and knowledge sharing.
- Unpredictable urgent requests.

Never schedule 100% of hours to feature coding and call everything else “unproductive.” Reserve buffers from **historical demand, risk, capacity, and goals**, not arbitrary mandatory 10%, 20%, or 30% rules.

### 6.3. Handling Requests from Many Channels

If the Product Owner sets one backlog order while department heads, sales, and operations push tasks straight to Developers, **multiple competing priority systems** emerge. Fix by:
- Creating a clear intake channel with published rules.
- Separating real incidents from new feature proposals.
- Routing product work into one ordered backlog with a clear owner.
- Handling incidents via on-call/runbooks while logging capacity impact.
- Requiring portfolio authorities adding new work to name **what drops or slips**.
- Updating stakeholders and revising forecasts as needed.

## 7. From Individual Task Ownership to Team Outcome Ownership

### 7.1. Finishing a Task Does Not Finish a User Story

For PBI “Learners clearly distinguish pending vs. confirmed seats,” work involves:
- UI displaying accurate labels.
- API returning consistent status.
- Permission and error tests.
- Verifying on high-risk devices.
- Gathering feedback confirming learner comprehension.

If people are judged only on individual tasks, UI/API tickets close while nobody owns **end-to-end integration and verification**.

### 7.2. Dividing Work Is Not Building Silos

Developers actively:
- Pair on tricky sections.
- Help teammates hit by blockers.
- Review each other's code.
- Finish active stories before starting fresh ones.
- Share knowledge to avoid key-person dependencies.
- Collaborate with the PO to slice stories small.

**Team ownership of Increments** never erases individual responsibility for quality craft and professional conduct. It simply aligns the finish line around **one shared useful outcome** instead of disconnected task tickets.

### 7.3. Sample Working Agreement for Work Assignment

~~~text
- One Product Backlog with transparent priority order per product.
- Team pulls from Ready when capacity opens and aligned with goals.
- No off-channel task injection except defined incidents/exceptions.
- Blocked items remain in WIP with an owner, reason, and review date.
- Before starting new items, check near-Done items needing help.
- Developers coordinate task splits and pairing inside guardrails.
- Major shifts risking the Sprint Goal stay transparent with PO/Developers.
- Never weaken Definition of Done to lift short-term throughput.
- Every Done item carries appropriate quality evidence.
- Policies are reviewed after an agreed trial window.
~~~

This is an **example policy**, not a rigid mandate for every team.

## 8. Multi-Dimensional Evaluation Instead of Maximizing One Number

### 8.1. Outcome, Output, Flow, and Quality Answer Different Questions

| Lens | Workshop example | Question | What cannot be inferred alone |
|---|---|---|---|
| **Outcome** | Learners grasp status; fewer repeat questions | Did users receive value? | Was one code edit the sole cause? |
| **Output** | 15 user stories Done | What was delivered? | Do all stories hold equal value? |
| **Flow** | WIP, throughput, cycle time, work item age | How does work move through the system? | Who is the “best” employee? |
| **Quality** | Seat-confirmation bugs, availability, rework | Delivered accurately and safely? | Are low bug counts from quality or low traffic? |
| **Learning** | Hypotheses tested, shifted decisions | Are we learning from feedback? | Do many experiments equal higher value? |
| **Capability** | CI, testing, knowledge spread, incident readiness | Can delivery sustain long-term? | Can credit belong to one individual? |

**No single KPI replaces contextual judgment.** Metrics require denominators, windows, confidence levels, and proper access controls.

### 8.2. Why Velocity Is Not an Individual Performance Metric

**Story points** are relative estimates within one team's context and conventions. **Velocity** tracks story points finished per Sprint if a team uses points; it aids forecasting within that same team.

Problematic uses:
- Bonuses tied to individual story points.
- Comparing velocity across teams using different scales.
- Demanding point growth every Sprint despite shifting items and DoD.
- Treating story points as “hours” or “customer value.”
- Forcing ticket splits purely to raise point/ticket counts.

Once points drive pay, estimation, splitting, and item selection skew to game numbers, ruining forecasting utility. **Never use velocity as a productivity leaderboard.**

### 8.3. Throughput Alone Is Not Value Either

Closing 30 tiny tickets instead of 10 medium ones raises throughput, yet fails to prove:
- Users are better off.
- Quality improved.
- Capacity was used effectively.
- Product goals advanced further.
- Aging items were not left behind.

Cross-check item types, sizes, Definition of Done, cycle time distributions, and outcomes.

### 8.4. Inspect Unfinished Items Too

If a team knocks out 20 tiny tickets while 4 older stories stay blocked for weeks, reporting “completed cycle time dropped” omits **unfinished** work. Pair cycle time distributions with **work item age**, queues, and block reasons.

### 8.5. Never Reward Breaking Guardrails

If an outcome metric rises while:
- Data-permission bugs spike.
- Overbooking breaches capacity invariants.
- Production incidents climb.
- Staff work chronic overtime.
- Tech debt grows until edits stall.

then success is unsustainable. Define business invariants, DoD, and safety conditions **before** judging any trial.

## 9. Team Evaluation vs. People Evaluation: Two Distinct Purposes

### 9.1. Flow Metrics Primarily Serve System Improvement

A PBI's cycle time reflects:
- Item difficulty and size.
- Involved systems and specialists.
- Review, testing, and approval queues.
- Priority churn and interruptions.
- CI and environment health.
- How Started/Finished are defined.

Therefore, **never tie item cycle time to an individual's performance rating**. Someone helping reviews, mentoring, or fixing incidents closes fewer personal tickets while contributing hugely to the whole team.

### 9.2. Individual Performance and Growth Reviews Still Matter

Agile **never erases career feedback, professional accountability, or HR governance**. Managers and HR still support:
- Technical craft and skill growth.
- Collaboration, knowledge sharing, and helping teammates.
- Quality, safety rigor, and ownership of negotiated commitments.
- Proactively clarifying uncertainty and surfacing risks.
- Verifiable contributions within role context.
- Career paths, training, and needed support.

Appraisals should rely on **multiple evidence sources, concrete behavioral examples, and dialogue**, with bias checks—never letting a team dashboard automate pay decisions.

### 9.3. Contextual Qualitative Rubric Sample

| Capability / contribution | Useful evidence | What to avoid |
|---|---|---|
| **Craft** | Safe design, tests, code reviews, sound incident fixes | Counting raw commits/PRs |
| **Collaboration** | Pairing, unblocking peers, spreading knowledge | Counting chat messages/meetings |
| **Outcomes** | Contribution to Increments and team goals | Attributing all outcomes to one person |
| **Learning** | Evidence-backed trials, skill growth, feedback receptiveness | Rewarding “courses watched” counts |
| **Quality** | Protecting DoD, catching high-risk bugs, remediation | Individual bug counts ignoring ownership |
| **Accountability** | Surfacing progress/risks early, helping adapt plans | Punishing early blocker reports |
| **Sustainability** | Planned handoffs, rule-compliant on-call support | Glorifying chronic overtime as performance |

This is not a mandatory compensation form. **Formal HR evaluations with real consequences must comply with labor law and policy**, offering appeals, privacy protection, and anti-bias safeguards.

### 9.4. Use 360 or Peer Feedback Carefully

Peer notes can illuminate invisible work like mentoring and dependency clearing. Still:
- Vulnerable to popularity, proximity, or visibility bias.
- Never equate “most votes” with fairness.
- Require concrete behavioral examples rather than personality labels.
- Protect psychological safety and sensitive data.
- Assign accountable owners to synthesize and resolve discrepancies.

Aim for **actionable growth feedback**, not turning teamwork into a popularity contest.

### 9.5. A Failed Experiment Can Create Real Value

Suppose a team tests a new status UI yet users understand no better. If the team:
- Stated a sound hypothesis.
- Designed safe measurement.
- Caught the flat result early.
- Refused to scale a useless feature.
- Shared evidence and updated the backlog.

then the trial was **a valuable learning outcome**, despite missing initial expectations. Never reward “100% of experiments succeed,” or teams will hide unfavorable results.

## 10. Designing a Multi-Dimensional Effectiveness System

### 10.1. Pick Few Signals With Clear Questions

Example dashboard:

| Goal | Signal | Review cadence | Decision supported |
|---|---|---|---|
| Learners understand status | Comprehension rate in appropriate measure | Per release / Review | Keep or revise UX |
| Ship Increments regularly | Product-level throughput | Weekly / Sprint | Are too many items started? |
| Cut wait times | P85 cycle time, WIP, aging WIP | Weekly + mature history | Where do Review/Verify stall? |
| Protect business rules | Capacity-overbooking breaches | Continuous alerts | Halt, reconcile, prevent |
| Sustain capability | CI reliability, rework, incidents | Per release / monthly | Need test or platform investment? |
| Learn from hypotheses | Backlog choices shifted on evidence | Per Review / quarter | Are we funding wrong bets? |
| Reduce interruptions | Urgent share and priority-churn count | Per Sprint / month | Does capacity buffer fit? |

Do not turn every row into a bonus target. Dashboards must drive **discussion and adaptation**, not conflicting quotas.

### 10.2. Example Error-Rate Calculation With Denominator

Hypothetical rollout:
- Old UI branch: 9,000 requests, 45 unexpected errors.
- New branch: 1,000 requests, 15 unexpected errors.

~~~text
Old error rate = 45/9000 = 0.5%
New error rate = 15/1000 = 1.5%
~~~

The new branch shows a higher error rate here; investigate error types and cohort differences before expanding. Do not conclude the new branch **definitely caused** every difference without checking context. **Raw count 15 < 45 does not mean the new branch is safer.**

This ties quality to user outcomes, never serving as a UI Developer's personal KPI.

### 10.3. When One Target Gets Over-Rewarded

Suppose quarter-end bonuses tie directly to individual story points. Behavior shifts:
- Estimates inflate.
- Fewer people help on hard tasks lacking personal points.
- Testing and reviews become unpopular.
- Tasks split artificially to bump counts.
- Teams dodge discovery because experiments risk zero points.

While not guaranteed everywhere, these are **predictable perverse-incentive risks** to watch. A metric useful for forecasting loses value once tied to personal payouts.

### 10.4. Disclose Unknowns When Evaluating Changes

Before/after charts can look prettier simply because:
- Later items were smaller and lower risk.
- DoD changed.
- Traffic dropped.
- Release cadences shifted.
- A massive legacy project finished.
- Measurement fixed or tickets bulk-closed.

Never declare “transformation succeeded” off two brief charts. **Lock metrics and comparability rules pre-trial**, then log confounders.

## 11. Rewards, Recognition, and Collaboration Incentives

### 11.1. Never Reward Behaviors Clashing With Goals

| Risky reward mechanism | Unintended incentivized behavior | Signals to add or shift |
|---|---|---|
| Individual ticket counts | Grabbing easy tickets; dodging support | Increment contributions, quality, teamwork |
| Team velocity only | Inflating points, fake output | Outcomes/quality and forecast context |
| Rewarding “100% busy” | High WIP, zero incident buffers | Completion capability and responsiveness |
| Hard fixed ship dates only | Hiding risks, lowering DoD | Honest forecasts and quality |
| Heroizing midnight incident saviors | Hero culture, skipping prevention | Reliability, runbooks, cut repeat outages |
| Short-term revenue only | Deferring security, tests, foundations | Long-term guardrails, ops cost |
| High utilization % only | Splitting people across many projects | Buffered capacity, product-level flow |

### 11.2. Recognize Hard-to-Count Contributions

High-value work often looks like:
- Stopping a design that would leak data.
- Building contract tests letting two teams integrate cleanly.
- Pairing to eliminate a single-person bottleneck.
- Refactoring that prevents bugs across releases.
- Disproving a bad assumption before heavy spending.
- Helping the Product Owner clarify a fuzzy PBI.
- Helping finish a shared story instead of closing three private tasks.

Recognition needs **specific concrete examples**, without turning into performative praise checklists.

### 11.3. Never Promise HR Policy Fixes via One Metric

Pay, bonuses, capability reviews, and performance management carry deep human impact. Agile transformations should:
- Involve HR and authorized leaders directly.
- Keep **system-level flow metrics** separate from individual decisions.
- Publish transparent criteria and feedback channels.
- Audit bias, unequal work conditions, and invisible glue work.
- Respect labor laws, contracts, and data privacy.
- Adjust policies immediately if people hide blockers or game metrics.

**Agile does not mean dropping accountability or replacing every rule with “equal team bonuses.”** Recognition must fit goals, fairness, and organizational realities.

## 12. Resource Allocation: From “Staffing Tasks” to Funding Value-Delivery Capacity

### 12.1. Three Common Allocation Models

| Model | How it works | Potential strengths | Risks to manage |
|---|---|---|---|
| **Short-term per-project staffing** | Each project borrows slices of multiple staff | Flexible for short bursts or scarce skills | Context switching, churn, weak ownership, queues |
| **Funding fairly stable product teams** | Team holds steady capacity for a Product Goal/stream across cycles | Domain mastery, CI, end-to-end ownership, fast feedback | Needs portfolio governance and evidence-based reviews |
| **Shared services / platform / specialist pools** | One capability serves many teams via contracts/policies | Avoids duplicating rare skills; enables self-service | Turns into ticket bottlenecks if every edit queues |

Never force one model enterprise-wide. Long-lived products benefit from **stable teams**; finite migrations may need temporary task forces; shared security services work when enabling proactively instead of gatekeeping every routine edit.

### 12.2. “Resources” Mean More Than Headcount

Delivery capability depends on:
- **People & skills:** business analysis, coding, testing, UX, operations.
- **Time & focus:** low switching across competing backlogs.
- **Infrastructure:** CI, integration environments, test fixtures, observability.
- **Decision rights:** avoiding three approval tiers for low-risk edits.
- **Operating budgets:** cloud, vendors, support, security.
- **Product knowledge:** users, contracts, legacy quirks, architecture.
- **Risk mitigation:** backups, on-call, rollbacks, testing, security.

Adding Developers while the test environment opens to one team on Fridays fails to lift product throughput.

### 12.3. Stable Team Funding Does Not Mean Blank Checks

One practical approach:
1. Portfolio leaders set **investment goals and guardrails**.
2. Product teams retain reasonably stable capacity to pursue a Product Goal.
3. The Product Owner adapts the backlog on value and feedback.
4. Teams choose execution, uphold quality, and manage WIP.
5. Portfolio inspects evidence at set milestones to **continue, scale up/down, or redirect funding**.
6. For major funding shifts, weigh switching costs and obligations to staff.

Unlike requesting people per task, **funding attaches to capability and goals** rather than locking hundreds of tasks upfront. Finance may still require budgets, cost tracking, CapEx/OpEx splits, or regulatory records.

### 12.4. Stable Teams Cut Context-Switching Costs

Suppose a Developer is planned at 50% on product A, 30% on B, 20% on C. That is a **calendar allocation**, never guaranteeing proportional productive output due to:
- Distinct meetings and tools.
- Distinct domains and designs.
- Urgent interruptions across streams.
- Waiting when dependencies sit in another project.
- Relearning overhead on every switch.

Never claim “context switching costs exactly 20%” without measurement. Watch **blocked time, lead time, priority churn, and team feedback**.

### 12.5. Account for Transition Costs When Moving People

Moving staff makes sense when:
- A Product Goal finishes or loses value.
- Demand shifts clearly.
- One team faces sustained capability shortages unfixable via workflow alone.
- Mandatory safety or prolonged incident duties require reinforcement.
- Individual career growth aligns cleanly.

Before moving someone, verify:
- Is there a knowledge handover window and owner?
- Who keeps owning legacy incidents?
- How long until new members contribute safely?
- What happens to active open work?
- Is it temporary or permanent?
- Will shuffling destabilize multiple other teams?

Sound policy usually **reorders work before constantly moving people**, barring compelling reasons.

## 13. Capacity Planning: From Theoretical Hours to Feasible Commitments

### 13.1. Capacity Is a Negotiation Constraint, Not an Output Promise

Suppose an **8-person** team joins technical work over a 4-week cycle, **20 theoretical working days** each. Nominal total:

~~~text
8 people × 20 days = 160 nominal person-days
~~~

Yet in this hypothetical cycle:
- Planned leave and known absences: **16 person-days**.
- Forecasted production support, on-call, and bug fixes: **24 person-days**.
- Planned shared capability work or training: **8 person-days**.

Remaining capacity for **planning other items** under these assumptions:

~~~text
160 − 16 − 24 − 8 = 112 person-days
~~~

**112 person-days does not equal 112 story points, 112 calendar days, or a guarantee of finishing specific PBIs.** It is simply time capacity after known deductions. Skills, dependencies, risk, item sizing, and variation still require empirical flow forecasts.

### 13.2. When Incidents Exceed Forecast

If live production support consumes **40 person-days** instead of 24, remaining capacity becomes:

~~~text
160 − 16 − 40 − 8 = 96 person-days
Variance from initial plan = 96 − 112 = −16 person-days
~~~

Never tell the team “still ship all 112 person-days of planned work” as if 16 vanished days reappear via Agile slogans. Instead:
1. Protect service recovery and data integrity.
2. Product Owner and Developers/teams assess impact on the Sprint or period goal.
3. Adjust scope, priority, and forecasts, stating trade-offs clearly.
4. Log incident root causes to fund prevention.
5. Revisit buffer assumptions against historical support load.

### 13.3. Ratio Splits Are Starting Points Only

An illustrative split of the remaining **112 planned person-days**:
- 70% for Product-Goal feature slices.
- 20% for reliability, foundational engineering, and risk reduction.
- 10% for product discovery and hypothesis validation.

Math:
- Features: **112 × 0.70 = 78.4 person-days**.
- Foundations / quality: **112 × 0.20 = 22.4 person-days**.
- Discovery: **112 × 0.10 = 11.2 person-days**.

Decimals are **planning arithmetic**, not instructions to slice people into 0.4-day chunks. Pick practical units, balance risk, and never force hours onto goals that lost value. **Agile has no mandatory 70–20–10 rule.**

### 13.4. Forecast Delivery Using Actual Flow

Capacity prevents **infinite intake**, while completion forecasts require:
- Historical throughput for comparable item types/DoW.
- Cycle time distributions and variance.
- Current WIP and open item ages.
- Critical-path dependencies.
- Urgent events, leave, and team shifts.
- Definition of Done and release conditions.

Having 112 planned person-days never guarantees “11 stories × 10 person-days will finish,” especially when item sizes and dependencies vary.

### 13.5. Should We Aim for 100% Utilization?

A system with zero slack for incidents, reviews, learning, and improvement sees queues explode whenever demand fluctuates. **Maximizing individual busyness does not maximize Done Increments.**

Of course, excessive unguided slack also carries cost. Size buffers using **demand volatility, risk, SLE commitments, and reality**, then measure and tune.

## 14. Portfolio and Budgeting: From Task Policing to Testing Investment Hypotheses

### 14.1. Separate Three Decision Tiers

| Tier | Question | Organizational owner |
|---|---|---|
| **Portfolio / strategy** | How much to invest in which product/stream and why? | Authorized leaders, finance, product leadership |
| **Product** | Which Product Goal and PBIs create value next? | Product Owner with stakeholders/Developers |
| **Execution** | How to build Done Increments within capacity and guardrails? | Developers/teams with technical ownership |

Budget owners **need not assign tasks**; programmers **do not unilaterally decide enterprise budgets**; Product Owners are not “approvers of technical subtasks” merely because they own value.

### 14.2. Example Constrained Portfolio Allocation

Suppose next period's product capacity budget equals **100 hypothetical investment units**:

| Investment stream | Goal | Initial allocation |
|---|---|---|
| **Workshop registration** | Lift accurate registrations; cut status confusion | 45 |
| **Reliability & data** | Protect seat-capacity invariants; cut incidents | 30 |
| **New-need discovery** | Validate organizer features | 15 |
| **Portfolio risk reserve** | Unplanned mandatory rules and dependencies | 10 |
| **Total** | | **100** |

This shows **illustrative funding allocation**, not splitting every Developer's clock 45% to registration. Teams or capabilities with clear ownership execute streams under proper cost accounting.

After one trial cycle:
- Discovery finds zero demand: **cut or stop funding**, keeping evidence.
- Confirmation incidents spike: **shift funding toward reliability**.
- High-value, smooth-delivering feature: evaluate **expanding capacity** after assessing transition costs.
- Never alter budgets daily off noisy charts; hold steady review rhythms and clear decision rights.

### 14.3. Cost of Delay Is Not a Mechanical Ranking Algorithm

Cost of delay measures **lost value or rising risk when results arrive late**. Examples:
- Fixing an overbooking bug: high risk, likely urgent now.
- Launching ticketing before peak workshop season: clear time window.
- Recoloring a signup button: lower urgency absent value evidence.

Portfolios weigh **cost of delay, duration, risk reduction, and learning value**. Ratio prioritization models (like WSJF in some scaling approaches) work only when:
- Estimates follow consistent definitions.
- Items compare in compatible contexts.
- Mandatory obligations, quality, or sensitive data are never bypassed.
- Authorities apply qualitative judgment alongside scores.

**Never treat prioritization formulas as infallible truth machines.**

### 14.4. Value-Stream Funding Still Preserves Financial Controls

Organizations still maintain:
- Budgets and tiered spending sign-offs.
- Cost tracking by product or program.
- Accounting, CapEx/OpEx rules, contracts, vendor procurement.
- Mandatory audit documentation.
- Security and compliance gates.
- Forecasts vs. actuals at milestones.

Agile adjustment focuses on **funding cadence and decision rights enabling outcome learning**, not abandoning financial accountability.

### 14.5. When to Stop an Investment

Sound signals include:
- The Product Goal no longer aligns with strategy or customer needs.
- Value hypotheses were disproven on solid data.
- Alternative opportunities deliver far greater value per cost/risk.
- A mandatory or urgent obligation overrides current bets.
- Existing capacity creates more value redirected elsewhere.

Even then, weigh **customer obligations, data stewardship, affected staff, handover costs, and live production upkeep**. Never pull funding from a team keeping production alive just because its “new feature” chart looks flat.

## 15. Shared Resource Bottlenecks

### 15.1. Shared Specialists Become Queues

Allocating one data specialist “20% each” across five teams never gives each team timely 20% slices. When all five teams need schema reviews at Sprint end, that person becomes a severe bottleneck.

Symptoms:
- PBIs sit in Review/Approval for days.
- One person gets invited to every meeting.
- Minor edits stall on specialist calendars.
- Leadership hires more Developers on waiting teams while ignoring the queue.
- The specialist works overtime juggling urgent demands.

### 15.2. Alternatives to Try

| Situation | Change to test | What must stay protected |
|---|---|---|
| Repeated schema questions | Contract templates and integration tests | Correctness and compatibility |
| Lone specialist | Pairing, mentoring, clear docs | Avoid rushed handoffs increasing risk |
| Scarce shared test environments | Self-service, isolated envs, CI investment | Data safety and cost |
| Approval required on all edits | Risk tiering; delegate low-risk cases | Independent reviews where warranted |
| Competing requests across teams | Single intake policy, WIP, service classes | Never drop real emergencies |
| Sustained demand exceeds capacity | Grow specialist/platform headcount | Clear ownership, onboarding, sound ROI |

### 15.3. Do Not Clone Every Specialist into Every Team

Putting a dedicated security expert, DBA, SRE, and designer inside every squad may be **impossible** and breeds inconsistency. Balanced design combines:
- **Team self-sufficiency on routine work** via standards and automated tests.
- **Specialist support where real risk demands**.
- **Clear ownership**.
- **Policies preventing one person from becoming a single gate**.

Cut repeat dependencies with **capability and crisp contracts**, without erasing deep expertise.

## 16. Changing Governance: Keep Essential Controls, Drop Non-Value Sign-Offs

### 16.1. Tier Decisions by Impact

| Change | Risk & reversibility | Illustrative governance |
|---|---|---|
| Editing tested UI text/labels | Usually low, easy to reverse | Developer review/test; PO confirms meaning if needed |
| Editing API endpoints with external consumers | Compatibility dependencies | Contract tests, consultation, owner sign-off |
| Data migrations risking data loss | High, hard to reverse | Rehearsal tests, recovery plan, specialist review |
| Changing personal-data access rights | Security / compliance risk | Independent review per policy |
| Large budgets or permanent hiring | Long-term financial/HR impact | Authorized executive sign-off |
| Active harmful incident | Urgent | On-call/incident authority and escalation |

Changing governance never means **eliminating all approvals**. Shift from blanket sign-offs to **risk-tiered evaluation**, automating verifiable checks while keeping real human approval where stakes demand.

### 16.2. Avoid Ambiguous Dual-Authority Systems

An anti-pattern appears when the Product Owner orders the backlog on value while managers privately reorder Developer tasks off-channel, creating two clashing priority systems.

Clarify:
- Who can change portfolio goals?
- Who orders a product's backlog?
- Who can declare urgent incidents or mandatory priorities?
- Who adjusts Sprint plans or WIP policies together?
- Which choices demand independent review?
- Where are decisions logged and published?
- Where do unresolved conflicts escalate?

### 16.3. Never Use “Autonomy” as an Excuse to Abandon Support

Autonomy requires:
- **Clear goals and boundaries**.
- **Needed information** to decide wisely.
- **Execution capability** and specialist support.
- **Intervention authority** against unacceptable risk.
- **Transparent progress** and Q&A paths.
- **Mandatory standards**: DoD, security, recovery, legal compliance.

Calling a team “autonomous” while blocking test-environment access, denying backlog control, and requiring signatures on every PR is **accountability without authority**.

## 17. Incremental Adjustment Roadmap Instead of “Renaming to Agile”

### 17.1. Execution Principles

- Pick **one real problem** tied to a Product Goal.
- Observe live workflows and decision behavior.
- Never overhaul all HR, budget, and framework policies at once; learning disappears.
- Engage Developers, Product Owner, leadership, HR, and finance **within proper scope**.
- Treat HR/compensation edits as high-consequence choices requiring formal processes.
- Test **reversible mechanisms first** and watch side effects.
- Give staff safe feedback channels, especially while old and new KPIs overlap.
- Never use “Agile” to push unlimited hours or blame people surfacing risk.

### 17.2. Illustrative Six-Step Roadmap

| Step | Question | Illustrative action | Evidence / output |
|---|---|---|---|
| **1. Baseline** | Where are real problems? | Sample PBIs, WIP, blockers, current appraisals/priorities | Value-stream map and hypotheses |
| **2. Align goals** | What are value and guardrails? | Align Product Goal, DoD, owners, mandatory risks | Measurable goals and clear rights |
| **3. Test work assignment** | Do pull/WIP cut waits? | One pilot team, clear intake, WIP limits, cut off-stream injections | Item age, quality, feedback |
| **4. Shift evaluation reading** | Do metrics drive right behavior? | Flow/quality/outcome dashboard; contribution dialogues | Metric usage rules and feedback |
| **5. Test capacity allocation** | Do stable teams deliver more value? | Protect one team across cycles; trial product/portfolio cadence | Interruptions, throughput, cost, outcomes |
| **6. Scale / adjust** | What transfers next? | Record lessons, authorize policy edits, keep guardrails | Decision log, owners, review triggers |

Step durations follow **risk, sample size, and absorption capacity**. Never mandate 30/60/90 days for every organization.

### 17.3. Separate “Team Trial” from “Company-Wide Pay Changes”

**You can pilot** a WIP cap, intake rule, or team dashboard with appropriate consent and safety. **Never arbitrarily experiment with cutting or altering one team's pay/bonuses** without authority, legal grounding, consultation, and fairness safeguards. Compensation shifts require formal governance.

### 17.4. When a Change Causes Harm

If a new policy causes:
- Severe user defects to rise.
- Staff assigned work without decision authority.
- Blocked work hidden to polish KPIs.
- A team pushed into chronic overtime.
- Portfolio missing mandatory obligations.

then **pause or roll back part of the policy** and diagnose causes. An Agile experiment must **adapt on evidence**, never turning into a “change by deadline at any cost” mandate.

## 18. Running Case Study: Workshop Platform Changes All Three Mechanisms

### 18.1. Pre-Transformation Context

The organization has:
- **Team Enrollment:** registration, capacity, transactions.
- **Team Experience:** UI, status, user-journey support.
- Shared testing and data specialists serving both teams.
- A Product Owner told to “own value” yet blocked from reordering work against direct manager mandates.
- Staff pulled between the Product Backlog and departmental task tickets.
- Bonuses tied to individual closed tasks and personal due dates.
- Several members split 50% onto another project mid-Sprint.

Product Goal: **learners reserve accurate seats, see trustworthy status, get early feedback, and self-serve smoothly**.

### 18.2. Hypothetical Period Baseline

| Product-level signal | Pre-trial | Notes |
|---|---:|---|
| Throughput | 10 user stories Done/month | Consistent Done rule and item types |
| Average WIP | 18 items | Clear Started/Finished boundaries |
| Cycle time p85 | 14 calendar days | Requires adequate history |
| Open items aging past watch threshold | 6 | Never omit from Done cycle time discussions |
| Median blocked time waiting on review/decisions | 3 working days | Only across items hitting those blocks |
| Severe post-release defects | 2 | Small sample |
| Learners accurately grasping status in test | 20/30 = 66.7% | Only inside hypothetical 30-person sample |
| Members switched goals mid-period | 4 | Causal impact not yet proven |

All figures are **purely hypothetical** for learning. Data cannot yet prove staffing splits were the sole cause of high cycle time.

### 18.3. Three Controlled Trial Policies

**A. Task assignment mechanism**

- Product Owner publishes one ordered Product Backlog for the product.
- Other product requests enter intake; incidents use a separate urgent track.
- Teams pull per Ready/DoW criteria and WIP limits.
- Blocked items stay in WIP with an owner, reason, and review milestone.
- During emergencies, PO/Developers make trade-offs with Sprint Goal and forecasts explicit.

**B. Evaluation mechanism**

- Stop using individual task counts to **judge workflow effectiveness** in team improvements.
- Evaluate product progress via Product Goal outcomes, quality, and flow.
- Recognize support, testing, reviews, and knowledge-sharing contributions.
- HR/managers keep formal career feedback grounded in multi-source evidence.
- Actual bonus/compensation changes occur only via authorized formal governance.

**C. Resource allocation**

- Pilot protecting a stable team for one registration stream across several cycles.
- Curb shuffling people across multiple backlogs absent compelling risk.
- Reserve evidence-backed capacity for production support and test automation.
- Data specialists use pairing/contract tests to cut repeat review queues.
- Portfolio reviews outcomes at agreed milestones instead of moving staff on every stakeholder whim.

### 18.4. A Real Decision Mid-Sprint

Mid-Sprint, the team works on a status UI story. Production hits a bug risking wrong confirmation alerts for learners—a major risk.

**Old mechanism:** manager pushes bug directly to one Developer while demanding every original task still close on time; teammates remain blind to the Sprint Goal threat.

**Adjusted mechanism:**
1. Trigger incident response per policy.
2. Qualified Developers prioritize data protection and incident verification.
3. Product Owner and Developers evaluate Sprint Goal, scope, and forecast impact.
4. Update the backlog and notify impacted stakeholders.
5. Post-fix, schedule tests/systemic hardening to prevent recurrence.
6. In team reviews, value **recoverability and learning**—never penalizing responders for losing task points while handling an outage.

**Never sacrifice safety to keep achievement charts green.**

### 18.5. Post-Trial Data: Positive Signals Without Causal Proof

Suppose a subsequent comparable window yields this hypothetical table:

| Signal | Before | After |
|---|---:|---:|
| Product-level throughput | 10 | 12 items/month |
| Average WIP | 18 | 12 items |
| Cycle time p85 | 14 | 11 calendar days |
| Items aging past threshold | 6 | 3 |
| Median blocked time | 3 | 1.5 working days |
| Severe post-release defects | 2 | 1 |
| Test users grasping status accurately | 20/30 | 24/30 |

Calculations:
- Throughput rose **(12−10)/10 = 20%**.
- Average WIP dropped **6 items**.
- P85 cycle time dropped **3 calendar days**.
- Aging items dropped **by 3** between snapshots.
- Median blocked time dropped **1.5 working days**.
- Sample comprehension rose from **66.7% to 80%**.

**Never claim the three new policies caused 100% of gains:** the later window may have seen fewer incidents, smaller stories, CI tweaks, higher traffic, or shifted DoD. Sample testing is small and does not prove effects for all learners. Check history, item mix, definitions, guardrails, and qualitative feedback.

### 18.6. What If Output Rises While Quality Drops?

Suppose throughput rises from 10 to 15 while severe post-release defects jump from 2 to 7 and night work climbs. Never declare “50% transformation efficiency gain.” Instead:
- Audit bug counting and traffic volume.
- Check which tests/DoD or dependencies were skipped.
- Halt expansion of harmful policies.
- Restore quality and sustainable pace.
- Re-examine whether targets incentivized closing tickets at any cost.

### 18.7. Conditional Next Decision

Responsible conclusion:

> “Pull policies and protecting team stability showed signals of lower WIP and wait times in the trial. We will keep one shared backlog and continue tracking item age and quality, keeping individual velocity out of rankings. Any HR/pay changes go through HR and formal authorities. If data dependencies remain a bottleneck, we will evaluate platform capability or automation before adding headcount. Every decision keeps an owner and review milestone.”

That is **evidence-based adaptation**, not claiming Agile automatically solves every problem.

## 19. Common Mistakes and Fixes

| Mistake | Why harmful | Fix |
|---|---|---|
| Renaming team to Scrum Team while pushing tasks directly | Clashes between accountability and self-management | Align Product Backlog, Sprint Goal, decision rights |
| Every manager keeps a separate backlog | Competing priorities, soaring WIP | Single transparent intake and product order |
| Pushing items whenever someone has a slot | Too much open work, long queues | Pull by capacity and WIP |
| Treating pull as doing whatever anyone wants | Loses value focus | Ready rules, priority, ownership |
| Dropping planning under “Agile flexibility” | Impossible to forecast or manage risk | Adaptive planning and guardrails |
| Keeping old deadlines after adding incidents | Forces overtime or quality cuts | Surface trade-offs; update scope/forecasts |
| Rewarding individual story points | Drives estimation gaming and ticket splitting | Never use points as personal productivity |
| Rewarding closed ticket counts only | Avoids hard tasks, reviews, collaboration | Evaluate Increment, quality, teamwork |
| Comparing velocity across teams | Relative scales are non-comparable | Internal forecasts; contextual flow and outcomes |
| Equating throughput with business value | Items differ wildly in value | Measure user impact and DoD |
| Excluding blocked items from WIP | Hides wait times | Keep started; track age and block reasons |
| Measuring cycle time only on completed items | Ignores stalled backlog items | View aging WIP and histograms together |
| Punishing individuals via flow metrics | Drives hiding blockers | Evaluate systems; appraise people on broad evidence |
| Dropping people reviews due to self-management | Weakens career growth and accountability | Fair HR/manager feedback in context |
| Rewarding only late-night firefight heroes | Breeds hero culture | Recognize prevention, automation, sustainable recovery |
| Splitting people 20% across five projects | Context switching and queues | Protect stable capacity based on real demand |
| Adding Developers when CI bottlenecks | Raises WIP without lifting Done | Invest in platform/testing first |
| Mandating 70–20–10 splits for every team | Ignores actual risk/demand | Tune by data and goals |
| Planning 100% for features | Leaves zero room for incidents/quality | Evidence-backed buffers adjusted to reality |
| Dropping all reviews for speed | Breaches safety or compliance | Risk-tiered reviews; automate routine checks |
| Routing tiny edits through three sign-offs | Inflates decision latency | Delegate inside guardrails |
| Restructuring the entire company at once | Impossible to isolate causes or undo safely | Scoped pilots with owners and learning gates |
| Changing dashboards without changing authority | Prettier charts while work still stalls | Fix governance and ownership |
| Changing pay without HR / legal oversight | Inequity and contractual exposure | Authorized processes, input, fairness |
| Reshuffling teams every new idea | Loses domain mastery; endless onboarding | Invest by product with steady review cadences |
| Declaring victory from one good month | Small samples and confounders | Observe multiple cycles and disclose limits |
| Pushing speed while data bugs rise | Destroys user trust | Quality guardrails and incident policies |
| Treating Scrum/Kanban adoption as the goal | Forgets product outcomes | Measure delivery capability and user feedback |
| Using “autonomy” to drop leadership duty | Leaves teams powerless and unsupported | Leaders supply goals, resources, decisions |
| Tying appraisals to hours online | Micromanagement ignoring results | Evaluate skills, contributions, evidence-backed behavior |

## 20. Practice Exercises With Guided Answers

### 20.1. Exercise A — Spotting Clashing Mechanisms (10 min)

A team has a Product Backlog and Sprint Goal. Mid-Sprint:
- Manager pushes three private tasks per Developer.
- HR rewards closed ticket counts.
- Everyone splits 30% onto another project.
- Product Owner cannot adjust priority on learner feedback.

Tasks:
1. Identify three clashes with incremental value delivery.
2. Assign what belongs to Product Owner, Developers, HR/leadership.
3. Pick the most reversible first change to test.
4. State guardrails and how to verify results.

**Suggested answer:** Multiple priority streams, WIP/context switching, and personal task KPIs all stall flow. Test single intake, protect one Sprint Goal, and log off-stream work transparently. Never unilaterally alter pay without authority.

### 20.2. Exercise B — Setting Pull Policies (15 min)

A board shows Ready = 12, Doing = 5, Review = 4, Verify = 2, Done = 40. Assume Started at Doing and Finished at Done.

1. Compute current WIP.
2. With a flow WIP limit of 9, should the team pull from Ready?
3. If a severe data bug hits, how should the team handle it?
4. Do blocked items in Review still count in WIP?
5. Write a one-sentence rule for when Review is full.

**Answer:** WIP = **5 + 4 + 2 = 11**. Above limit 9, do not pull routine work. Urgent bugs follow an explicit expedite path, making impacted work transparent without sacrificing safety. Blocked items in Review remain in WIP. Prioritize helping near-Done items finish.

### 20.3. Exercise C — Explaining Flawed KPIs (15 min)

Two Developers:
- Person A closed 12 tiny tickets.
- Person B closed 4 tickets while reviewing permission flaws, pairing, and fixing CI so the whole team could release safely.

Tasks:
1. Explain why 12 vs. 4 cannot prove A outperforms B.
2. Propose three additional evidence types.
3. Distinguish team flow evaluation from career evaluation.
4. Describe how to curb bias and gaming.

**Suggested answer:** Account for complexity, quality, ownership, enabling contributions, outcome evidence, and contextual career feedback. Never tie bonuses directly to ticket counts.

### 20.4. Exercise D — Calculating Usable Capacity (10 min)

An 8-person team has 20 theoretical working days each. Planned leave: 16 person-days; forecasted support: 24; shared training/activities: 8.

1. Nominal capacity?
2. Remaining capacity for planning?
3. If actual support hits 40, what remains?
4. Can 112 person-days convert directly into 112 story points?
5. When capacity drops, what should adjust?

**Answer:** Nominal **160**, remaining **112 person-days**; at 40 support days, **96** remain (**−16** shortfall). Never convert to points or rigid story quotas mechanically. Adjust priority/scope, forecasts, and invest in incident prevention.

### 20.5. Exercise E — Splitting Capacity by Goal (10 min)

Take 112 planned person-days. Hypothetical split: 70% features, 20% reliability, 10% discovery.

1. Compute person-days per bucket.
2. Why shouldn't every Developer split identically?
3. During a major outage, what shifts?
4. When should ratios be revisited?

**Answer:** **78.4 / 22.4 / 11.2 person-days**. These are planning allocations, not output guarantees or rigid individual schedules. Tune to demand, risk, and goals.

### 20.6. Exercise F — Flow Metrics and Quality (15 min)

Before trial: throughput 10 items/month, WIP 18, cycle time p85 14 days, 2 severe defects. After: throughput 12, WIP 12, p85 11 days, 1 severe defect.

1. Compute percentage shifts.
2. Can you prove pull caused every gain?
3. Which work-type and DoD checks are needed?
4. If severe defects rose from 2 to 7, what decision follows?
5. Which learner outcome should pair with this?

**Answer:** Throughput **+20%**, WIP **−6**, p85 **−3 days**, severe defects **−1**. Pre/post table alone proves no causation. If quality degrades sharply, halt/adjust and investigate. Outcomes: status comprehension rate and reliable registration completion.

### 20.7. Exercise G — Roles and Decision Rights (15 min)

Four scenarios:
- Marketing wants a promo screen added mid-Sprint.
- An incident risks overbooking seats.
- Developers want to swap logging libraries.
- Leadership wants to trim long-term product budgets.

Tasks:
1. Who decides or collaborates on each?
2. Which enter the Product Backlog?
3. Which trigger urgent paths?
4. Where do security/compliance gates apply?
5. Where must updates be recorded?

**Suggested answer:** PO orders the Product Backlog; Developers own technical implementation and quality; incidents follow policy; budgets belong to investment authority. Never let marketing inject direct Developer tasks as a shadow backlog.

### 20.8. Exercise H — Shared Specialist Allocation (20 min)

One DBA serves five teams listed on a sheet as “20% DBA each.” Every team needs migration sign-off at Sprint end.

Draft a proposal covering:
- Queues and context-switching costs likely to appear.
- Tracking blocked time and request age.
- An intake/priority policy.
- Mentoring and contract-testing options.
- Criteria still requiring independent DBA review.
- When adding specialist headcount makes sense.

**Suggested answer:** Concurrent Sprint-end demand is never solved by summing 5 × 20% on paper. Address real capacity, self-service paths, risk thresholds, and backups.

### 20.9. Exercise I — Portfolio Review (20 min)

Portfolio splits 100 investment units: 45 Enrollment, 30 Reliability, 15 Discovery, 10 Reserve. Mid-period:
- Discovery shows insufficient demand.
- Enrollment shows positive signs.
- A severe data bug strikes.

Tasks:
1. State what gets immediate priority.
2. Propose rebalancing investments without constantly shuffling staff.
3. List decision rights and guardrails.
4. What cannot be inferred from one week of data?
5. Write a decision with a review date.

**Suggested answer:** Protect users and data first; review Discovery hypotheses; weigh long-term capability and ops obligations; never swing budgets off one-week metrics.

### 20.10. Exercise J — Designing a Transformation Experiment (25 min)

A team wants to fix all three mechanisms together. Draft a plan covering:
- Product Goal.
- Problem and baseline.
- Assignment policy to test.
- Group evaluation signals kept separate from career reviews.
- Stable capacity/team commitments.
- HR, finance, and consultation needs.
- Risks and stop criteria.
- Review date and expand/rollback plan.

**Suggested answer:** Favor small, measurable steps; never alter compensation without authority; never lower DoD.

### 20.11. Exercise K — Writing an Executive Summary (15 min)

Write a brief note explaining:
- Why the org has “ceremonial Agile” while running on push?
- Which changes shrink queues without dropping accountability?
- Which data assesses effectiveness?
- Why rewarding individual velocity is risky?
- When stable-team funding makes sense?
- Conditions triggering adjustment or stopping a trial?

**Criterion:** Blameless toward individuals, covers benefits/risks, states evidence limits and next actions.

### 20.12. Self-Assessment Rubric

| Criterion | Not yet | Developing | Solid |
|---|---|---|---|
| **Assignment** | Managers push all tasks | Clear intake, pull, order, WIP | Transparent expedite, blockers, Sprint Goals |
| **Evaluation** | Individual points/tickets | Separates outcome, flow, quality | Fair contributions, zero gaming, staff protected |
| **Resources** | Splits staff across projects | Planned capacity and stable teams | Evidence-backed portfolio weighing switching costs |
| **Decision rights** | Fuzzy or manager decides all | PO/Developers/HR/finance clear in scope | Risk-tiered reviews, delegation, escalation |
| **Data** | Counts outputs only | Tracks WIP, age, cycle time, outcomes, bugs | Sample sizes, confounders, guardrails explicit |
| **Transformation** | Big-bang mandates | Small trials with baselines & reviews | Stop/adjust/scale on evidence sustainably |

## 21. Templates for Teams and Organizations

### 21.1. Current-Mechanism Diagnostic Sheet

~~~text
Product name / Product Goal:
Service & Definition of Workflow:
Request sources & ordering authority:
Who assigns tasks / alters plans:
Sprint Goal / DoD decision rights:
Parallel backlogs / intake channels:
WIP, work item age, blocked reasons:
Throughput & cycle time distribution:
Metrics currently tied to personal rewards:
Observed unintended behaviors:
Staffing splits & project-switching counts:
Shared specialist dependencies:
Quality / risk approval paths:
Outcome & quality guardrails:
Unknowns & data to verify:
~~~

### 21.2. Assignment and Prioritization Working Agreement

~~~text
Product Goal / Sprint Goal (if applicable):
Single source of truth for Product Backlog:
Who determines priority order:
Definitions of Ready / Started / Finished:
Pull criteria from Ready:
WIP limits and adjustment rules:
Blocked rules & support for aging items:
Normal demand intake channel:
Incident / expedite channel & trigger rights:
When urgent work hits, what pauses/shifts:
How PO & Developers update forecasts:
Definition of Done & quality protection:
Stakeholders to notify:
Policy review date:
~~~

### 21.3. Product Outcome Review Sheet

~~~text
Time window:
Product Goal / hypothesis:
User outcomes & data sources:
Outputs / Increments meeting DoD:
WIP, throughput, cycle time, aging WIP:
Quality: defects, data invariants, security:
Reliability, incidents, recovery:
Lessons learned & backlog updates:
Shifts in item types / measurement rules:
Unfinished items excluded from completed distributions:
Key systemic contributions (no individual ranking):
Open risks & unverified assumptions:
Decision (keep / adjust / stop):
~~~

### 21.4. Individual Capability Development Feedback Sheet

~~~text
Role & review cycle per policy:
Work scope & actual conditions:
Concrete craft / quality examples:
Collaboration, mentoring, unblocking examples:
Handling risks & accountability cases:
Learning & growth evidence:
Contextual peer/stakeholder feedback:
Strengths & support needs:
Growth opportunities & next goals:
Bias checks / measurement limits:
Feedback & appeal process:
Privacy, access limits, retention per policy:
~~~

This template supports **coaching dialogue and growth** only; it creates no new pay rules or legal obligations.

### 21.5. Capacity Allocation Sheet

~~~text
Product team / value stream:
Planning window:
Headcount & nominal working days:
Planned leave / absences:
Historical support / incident demand:
Mandatory security, training, ops duties:
Remaining capacity for other goals:
Goals & priority order:
Buffers & unplanned-demand assumptions:
Shared specialists & dependencies:
Current WIP & aging items:
Uncertainty-banded forecast:
Who decides trade-offs on demand shifts:
Capacity review date:
~~~

### 21.6. Portfolio Investment Decision Sheet

~~~text
Product Goal / value stream:
Strategy & expected outcomes:
Current capacity / cost:
Options: continue / grow / shrink / pivot / stop:
Outcome / flow / quality evidence:
Cost of delay & risk:
Staff transition / onboarding / handover costs:
Shared capability demand:
Legal, security, financial, people guardrails:
Authorized decider:
Consulted roles:
Effective date & communication plan:
Conditions to revisit or reverse:
~~~

### 21.7. Transformation Experiment Card

~~~text
Experiment ID:
Real problem & Product Goal:
Clashing mechanism:
Hypothesis:
Team / item-type scope:
Baseline & units:
New assignment policy:
New evaluation interpretation:
Approved resource adjustments:
Product/Engineering/HR/Finance owners (as relevant):
Guardrails on DoD, data, incidents, sustainable pace:
Stop / rollback triggers:
Duration & evidence collection:
Confounders:
Review date & decision authority:
Results & limits:
Next step (keep / adjust / stop / expand):
~~~

These templates are not required by Scrum, Kanban, or XP. Keep only fields **helping accountable owners make evidence-based decisions**, avoiding turning transformation into extra paperwork.

## 22. Checklist: Do These Three Mechanisms Support Agile Yet?

**Task assignment mechanism**

- [ ] Product Goal and user value clearly described.
- [ ] Single transparent priority/backlog source per product.
- [ ] Rights separated across Product Owner, Developers, leadership, and controls.
- [ ] Teams choose and coordinate execution inside guardrails.
- [ ] Work pulls on Ready/WIP conditions rather than infinite push.
- [ ] Blocked items stay logged and prioritized for support.
- [ ] Incidents and expedites follow policy without creating shadow backlogs.
- [ ] When urgent demand spikes, scope/forecasts renegotiate transparently.
- [ ] Definition of Done and quality never drop to boost ticket counts.

**Evaluation mechanism**

- [ ] Outcomes, outputs, flow, quality, and learning distinguished.
- [ ] Velocity/story points kept out of individual productivity scoring.
- [ ] Throughput and cycle time read by definitions and work types.
- [ ] Work item age of unfinished items never ignored.
- [ ] Dashboards drive system improvement, not staff rankings.
- [ ] Testing, reviews, mentoring, and dependency clearing get recognized.
- [ ] Pay/HR shifts follow proper authority and formal procedures.
- [ ] Career evaluations combine multi-source evidence and dialogue.
- [ ] Privacy and bias risks actively checked.
- [ ] Unfavorable experiment results shared for learning rather than hidden.

**Resource allocation mechanism**

- [ ] Usable capacity calculated after leave, ops, and mandatory duties.
- [ ] Avoid planning 100% of everyone purely on feature coding.
- [ ] Curb shuffling people across backlogs without strong cause.
- [ ] Product teams keep reasonably stable ownership and skills where suited.
- [ ] Platform/shared specialists maintain clear intake and service policies.
- [ ] Budget/portfolio reviews follow Product Goals and evidence.
- [ ] Onboarding, handover, and ops costs factor into decisions.
- [ ] Person-days never equated to story points or output promises.
- [ ] Security, reliability, and foundational engineering stay funded.
- [ ] Financial/legal duties and labor rights protected.

**Transformation and governance**

- [ ] Baselines collected prior to policy shifts.
- [ ] Hypotheses and trial scopes clear.
- [ ] Avoid changing too many mechanisms simultaneously to preserve learning.
- [ ] Guardrails set for quality, data, safety, and sustainable pace.
- [ ] Teams give input on changes affecting their work.
- [ ] Decision rights and escalation paths published.
- [ ] Review dates and adjustment/rollback mechanisms defined.
- [ ] Before/after conclusions log sample sizes, confounders, and unknowns.
- [ ] Ultimate aim is **useful Increments, adaptability, and user value**, not ceremony counts.

## 23. Summary: Change Mechanisms to Change Behavior, Not Just Ceremonies

**Task assignment, evaluation, and resource allocation are three interlocked levers.** When a Product Owner is asked to maximize value while managers push direct tasks; when Developers are urged to collaborate while bonuses reward private tickets; when teams are told to ship Increments continuously while split across projects, the company builds **systemic contradiction**. Renaming meetings or task boards will not resolve it.

Responsible transformation focuses on:

1. **Goal- and completion-driven assignment:** transparent backlog, clear rights, pull/WIP, explicit urgent trade-offs, DoD protection.
2. **Multi-dimensional evaluation:** outcomes, quality, flow, and learning at product level; fair evidence-based career feedback, avoiding mechanical personal velocity rewards.
3. **Value-capability allocation:** stable teams where suited, buffered capacity, self-service shared capabilities, portfolio funding adapted on evidence.
4. **Experiment and adapt:** start from real problems, track proper metrics, protect guardrails, learn from results, and fix policies instead of making people absorb the cost of flawed systems.

New mechanisms only deliver value when they help teams **gather feedback faster, ship quality slices more often, shrink wait times, and sustain long-term capability**. That moves Agile transformation from **ceremony** to **an adaptive work system**.
