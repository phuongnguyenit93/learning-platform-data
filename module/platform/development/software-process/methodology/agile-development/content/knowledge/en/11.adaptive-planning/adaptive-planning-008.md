# Handling Dependencies Without Losing the Ability to Pivot

## 1. The Core Challenge of Adaptive Planning

In **Agile** software development, a team needs plans clear enough to coordinate and deliver value, yet flexible enough to adapt when user feedback, technical conditions, or business priorities change. That becomes difficult when one piece of work can finish only after another task, system, or decision is ready.

For example, a team building online checkout for a retail app must integrate with a payment gateway, check inventory status, and clarify failed-transaction policies. If an external service is unready, the team can be blocked even after finishing its own code. If the team rushes to commit the whole feature to a fixed date, any delay at the payment gateway threatens a chain reaction of slippage.

A **dependency** is a relationship where the ability to start, progress, verify, or complete one piece of work relies on another input, output, or decision. Dependencies are not inherently bad: software systems require collaboration and integration. The problem is **hidden dependencies, unowned coordination, or locking rigid commitments around high-uncertainty links**.

This lesson belongs to the **Adaptive Planning** topic of the **AGILE_DEVELOPMENT** module. The goal is using early feedback, small work slices, and workflow improvements to **handle dependencies without sacrificing the option to reprioritize or change solutions**. Being Agile does not require eliminating every dependency; it means knowing which dependencies are mandatory, which can be reduced, and how to manage the rest.

### Learning Outcomes

After this lesson, learners can:

1. Classify dependencies across items, teams, tech, external systems, and business decisions.
2. Map dependencies, distinguishing necessary paths from changeable assumptions.
3. Choose techniques to cut or manage dependencies: value slicing, interface contracts, mocks/stubs, contract testing, feature flags, and timely decisions.
4. Plan across multiple time horizons with risks, warning signals, owners, and fallbacks.
5. Apply coordination patterns suited to Scrum, Kanban, and XP practices while measuring workflow impact.

## 2. Identifying Dependency Types

Never lump every cause of waiting under a single "blocked by dependency" label. Handling a technical dependency differs from handling a legal sign-off or priority decision.

| Dependency Type | Typical Sign | Example | Often Suitable Handling |
| --- | --- | --- | --- |
| **Work sequence** | Item B needs output from A. | Reconciling refunds requires refund events to be logged first. | Check if work can be split, reordered, or partially executed independently. |
| **Data** | Data schema or quality missing or unclear. | Unknown rules for how inventory status updates. | Agree on data contracts, use representative samples, inspect data early. |
| **Technical integration** | Requires another API, system, or environment. | Payment gateway has not provided a stable sandbox. | Verify contracts, use bounded simulation, run real integration tests early. |
| **Cross-team** | Needs another team to build or approve something. | Checkout team needs platform team to grant access permissions. | Align on outputs, owners, target timing, and shared priorities. |
| **Skill / expertise** | One person or scarce skill forms a bottleneck. | Only one engineer knows the legacy reconciliation system. | Pair work, share knowledge, rotate tasks, arrange backup. |
| **Business / decision** | Policy or authority has not confirmed rules. | Undecided when to hold funds vs. refund. | Lay out options, impacts, and name the decision-maker. |
| **Vendor / external** | Timing or output quality sits outside direct control. | Account-verification partner lacks a firm delivery date. | Track commitments and evidence, negotiate phased delivery, build fallbacks. |
| **Compliance & ops** | Needs certification, security review, or release readiness. | Transaction audit trail must be inspected before scaling. | Bake controls in early, define standards, never leave safety for last. |

A single item can carry **multiple dependency types at once**. Payment integration, for example, may need API docs, sandbox credentials, business sign-off on refund rules, and a security review of data storage. Writing only "blocked by payment API" leaves the team unable to act effectively.

### 2.1. Mandatory vs. Self-Inflicted Organizational Dependencies

Distinguish two sources:

- **Business or technically mandatory:** cannot confirm payment before reliable transaction data exists; cannot release while violating mandatory safety obligations.
- **Arising from current design or process:** every UI change must wait for the API team to finish an entire subsystem; every minor decision passes through multiple approval layers.

The first category must be managed carefully; the second often creates opportunities to **redesign coordination, work splitting, or decision authority**. Before accepting a dependency as immutable, ask: "What truly must come first?", "Can part be safely tested earlier?", and "Who needs to decide and why?"

### 2.2. Dependency Does Not Equal Blocker

A **dependency** is an influencing relationship; a **blocker** is an obstacle stopping work from advancing under the current plan. An unready external service may be a known dependency yet not block work while the team builds UI and contract tests. Once real integration arrives and the service is still unready, that dependency turns into a blocker.

Distinguishing them helps teams act early. Waiting until work stalls to log a dependency is usually too late to pivot cheaply.

## 3. Modeling Dependencies Instead of Keeping Them in Your Head

A dependency map lets the team see critical relationships, value paths, and alternative routes. You do not need complex diagrams for every story; visualize just enough to support decisions.

Suppose the goal is **customers place an order and pay with one online method**. Illustrative items:

| Code | Output | Key Relationships |
| --- | --- | --- |
| A | View total amount and confirm order | Needs clear pricing/total calculation rules. |
| B | Create order in pending-payment state | Needs order rules and minimum product data. |
| C | Initiate payment request with partner | Needs API contract and sandbox access. |
| D | Receive and verify payment result | Needs status scenarios and duplicate-handling logic. |
| E | Display order status and notify customer | Needs reliable transaction status; UI can test earlier with simulated data. |
| F | Limited release to initial user group | Needs flow A–E meeting quality criteria and required risk controls. |

~~~mermaid
flowchart LR
    A["A: Order total"] --> B["B: Create order"]
    B --> C["C: Initiate payment"]
    C --> D["D: Verify result"]
    D --> F["F: Limited release"]
    B --> E["E: Order status"]
    D --> E
    E --> F
    X["API contract & sandbox"] -.-> C
    Y["Transaction handling rules"] -.-> D
    Z["Security & ops controls"] -.-> F
~~~

**What the map shows:** the team can build total preview, order creation, and status UI trials before real integration. However, **you must not declare payment working just because a mock returns success**. The path to releasing real-money transactions still requires real integration evidence and safety checks.

### 3.1. Writing an Actionable Dependency Record

A useful record goes beyond "waiting on another team":

~~~text
ID: DEP-PAY-01
Item needing input: D - Verify payment result
Dependency source: Payment gateway integration team
Expected output: Callback contract, signature verification, error/retry examples
Coordinator: Product engineering representative
Provider: Payment integration team
Date needed for current plan: Agreed plan milestone
Status: Clarifying; no real integration evidence yet
Risk: Unable to verify transaction or recording wrong status
Work possible while waiting: Design state machine and contract tests
Trigger to replan: API unstable prior to agreed integration checkpoint
Fallback: Release pending-payment order flow only, without taking real payments yet
~~~

The date inside the record is a **coordination milestone and decision trigger**, not a guarantee the vendor will deliver on time. If timing is unreliable, note the uncertainty explicitly.

### 3.2. Do Not Confuse a Dependency Map with an Org Chart

"Frontend does A, Backend does B" does not show **which output blocks which output**. In reality, two teams can work in parallel once an API contract is aligned. Conversely, two tasks inside one team can suffer severe blocking if split along technical layers that yield no testable software.

Draw arrows between **outputs and preconditions**, not merely between team names.

## 4. How Dependencies Impact Plans and Pivot Ability

Unmanaged dependencies commonly trigger four consequences:

1. **Longer wait times:** work stops even when builders are ready.
2. **Higher WIP and context switching:** instead of finishing active items, members start more items.
3. **End-loaded integration:** parts built in isolation expose mismatches only when wired together late.
4. **Lost pivot options:** plans commit too early to a specific tech, vendor, or handoff date, making adjustments costly.

### 4.1. Propagating Uncertainty

If feature B starts only after A, and C finishes only once B stabilizes, a shift in A ripples down the chain. That is why teams must inspect **high-risk dependency chains**, not only individual story estimates.

Never compute a final delivery date simply by summing estimates and calling it a firm commitment. Account for parallelizable work, wait times, variability, incidents, and assumptions that may fail.

### 4.2. Critical Path Helps, Yet Is Not Enough

In plans with precedence links, **critical path** identifies the task chain governing total completion time under current assumptions. However, software development faces frequent shifts in scope, complexity, and feedback. Thus, critical path is a **forecast snapshot at a point in time**, not a reason to lock all architecture or priorities.

When dependencies or value shift, recalculate the plan or choose a smaller goal delivering value sooner.

### 4.3. Cost of Delay vs. Cost of Premature Commitment

Weigh both costs together:

- **Cost of delay:** waiting too long keeps value from users, loses business opportunities, or leaves operational risks open.
- **Cost of premature commitment:** locking tech choices, integration contracts, or scope with sparse evidence makes later changes expensive.

Adaptive planning seeks balance: **decide early on mandatory or high-risk elements**, keep unready options open, and refresh forecasts frequently as new facts arrive.

## 5. Multi-Horizon Planning: Concrete Near, Flexible Far

**Rolling-wave planning** specifies near-term work in greater detail while keeping distant work at goal, option, and assumption levels until more info arrives. In Agile, this pairs naturally with backlog prioritization and short feedback loops.

| Horizon | How Clear Should It Be? | How Dependencies Appear |
| --- | --- | --- |
| **Vision / product goal** | Target users, problem, outcomes, major boundaries. | Strategic dependencies, mandatory obligations, key partners and capabilities. |
| **Release / phase plan** | Projected capabilities, value sequence, minimum scope, alternatives. | Integration milestones, risks, input-providing teams, replanning triggers. |
| **Near-term weeks or Sprint** | Small items, examples, acceptance criteria, capacity, order. | Immediate inputs, test environments, decision contacts, active blockers. |
| **Daily** | What is advancing, blocked, needing coordination. | Clearing blockers, helping finish active work before starting new items. |

An adaptive roadmap communicates **direction, relative sequence, confidence, and change triggers**, rather than presenting every future feature as an immutable date contract.

### 5.1. State Forecasts Alongside Assumptions

Instead of:

> "Checkout must finish on the 15th, even though the partner hasn't provided sandbox access."

Express it as:

> "Our goal is trialing checkout in a limited scope once the API contract, integration tests, and error flows are confirmed. If sandbox access is unavailable by the agreed checkpoint, we will complete the pending-payment order flow and update timing for live payment trials."

The second phrasing **does not dodge commitment**: it makes explicit the target outcome, conditions, risks, and action if assumptions fail. With legal deadlines or immovable external obligations, clarifying minimum mandatory value and allowed scope cuts early is even more critical—never sacrifice essential controls.

## 6. Reducing Dependencies by Slicing for Value

A common source of dependencies is slicing backlogs by technical layer: "build full database," "build full API," then "build full UI." This forces layers to wait for one another and delays user feedback.

**Vertical slicing** creates a thin path across all components needed for one user outcome, even if initial scope is small. For example:

| Layer-Based Split | Value-Slice Split |
| --- | --- |
| Sprint 1: full order database schema | Slice 1: customer sees total and creates a valid pending-payment order. |
| Sprint 2: full payment API | Slice 2: customer is routed to one supported payment method in trial scope. |
| Sprint 3: UI, reports, and notifications | Slice 3: customer sees verified transaction status, including failure or pending. |
| Sprint 4: integration and testing | Every slice is integrated and verified early, opened to real users only when safety criteria pass. |

Vertical slicing does not mean skipping architecture or forcing everything into a few-hour feature. Sometimes a spike, platform prep, or security groundwork comes first. What matters is **shortening the gap between forming a hypothesis and testing results**.

### 6.1. Helpful Slicing Patterns

- **By business case:** cash-on-delivery orders first, then one online gateway.
- **By user group:** trial with internal staff or controlled pilot customers before expanding.
- **By rule variation:** handle one refund type first, then complex edge cases.
- **By journey step:** view status first, then notifications, then edits or cancellations.
- **By risk:** validate flows risking money errors, permission leaks, or data corruption early.

Check whether each slice **delivers clear value or lowers uncertainty** and meets corresponding completion bars. A screen simulating fake payment success is not finished live checkout.

## 7. Reducing Integration Dependencies Without False Safety

Dependencies on APIs, legacy systems, or third-party vendors often cannot be erased completely. Teams can cut wait times and surface risks using the techniques below.

### 7.1. Align on Interface Contracts Early

An **API contract** defines requests, responses, error codes, schemas, permissions, and versioning rules. Two teams can agree on the contract and work in parallel instead of waiting for one side to finish everything.

For a payment verification service, clarify:

- How do transaction IDs and order IDs link?
- Which states can occur: pending, succeeded, failed, refunded?
- Can callbacks arrive multiple times or out of order?
- How are callbacks authenticated and protected against spoofing?
- When network errors hit, how do both sides recover consistent state?

Listing payload fields alone is insufficient; **behaviors and failure modes** belong in the contract too.

### 7.2. Mocks and Stubs for Parallel Development

**Mocks/stubs** simulate responses from an unready system, letting teams build UI, test rules, and handle error flows. For instance, while waiting on a vendor sandbox, the team can simulate "pending," "failed," and "succeeded" states to verify display logic.

However:

> **Simulation reduces wait time but never proves real integration works.**

Teams must plan testing against the real service or a reliable integration environment, especially for authentication, idempotency, failed transactions, and recovery. Actively manage drift between mocks and real contracts.

### 7.3. Contract Testing and Continuous Integration

**Contract testing** checks whether providers and consumers adhere to agreed communication expectations. **Continuous Integration (CI)** verifies code integrated frequently to spot defects early.

Where feasible, teams should:

1. Lock minimal API expectations for the nearest slice.
2. Test both success and failure scenarios.
3. Update tests when contracts evolve; notify affected teams of versions.
4. Run real integration tests on a regular cadence, never saving them for release day.
5. Monitor post-deployment behavior to catch discrepancies test environments cannot mimic.

Not every system needs identical tooling; pick practices matching risk and current capability.

### 7.4. Feature Flags and Partial Releases

**Feature flags** let teams deploy new code while exposing behavior only to a controlled scope. For example, checkout UI can deploy behind a flag, kept hidden from customers until live integration and security checks pass.

Flags **decouple technical deployment from feature activation**, preserving incremental rollout options. Yet flags introduce management cost—testing flag combinations, cleaning up stale flags, and monitoring after enabling. Never use flags to bypass required controls for money, data, or safety.

### 7.5. Defer Hard-to-Reverse Decisions Without Deferring Learning

A hard-to-reverse tech choice can remain open until enough evidence arrives. Yet **deferring commitment never means deferring investigation**. When choosing a payment vendor, teams can early on evaluate contracts, refund support, operational risks, and fees before signing long-term deals.

Building a thin abstraction making vendor swaps cheaper at reasonable cost can be smart. Building a mega-platform supporting ten unrequested providers risks **over-engineering** and slower feedback.

## 8. Reducing Cross-Team and Decision Dependencies

Strong engineering is not enough if work still sits in organizational queues. Cross-team dependencies need **concrete outputs, coordinators, and compatible priorities**.

### 8.1. Commit to Outputs, Not Just Dates

Instead of asking "Platform team finishes payment work next Sprint," agree on:

- Which concrete API or output must exist?
- What are the minimum sample transactions and error scenarios?
- Which piece can ship early so the consuming team can start testing?
- Who confirms the output meets requirements?
- What signals trigger updating agreed timing or content?

A short sync between providing and consuming teams usually beats each team scheduling separately and hoping dates align.

### 8.2. Clearing Expertise Bottlenecks

When only one engineer understands a legacy module, related items queue behind that person. The team can:

- Pair on high-risk items to spread knowledge.
- Write minimal, findable decision notes and runbooks.
- Involve a second person in testing and incident investigation.
- Split off data prep, contract checks, or docs so teammates can help.
- Avoid stacking overlapping deadlines onto the same specialist.

These steps cost a bit upfront yet cut long-term dependency risk.

### 8.3. Make Decision Paths Transparent

A business dependency is often labeled "pending confirmation" without anyone knowing **what** needs confirming. Record:

| Info | Example |
| --- | --- |
| Question to decide | How long should inventory stay reserved while payment is pending? |
| Available options | Hold briefly; no hold; or hold only with verified pending state. |
| Impact of each option | UX, overselling risk, complexity, and edge-case volume. |
| Accountable owner | Product Owner and warehouse ops rep within respective scope. |
| Needed-by point | Before finalizing inventory-hold rules for the first payment slice. |
| Interim handling | Do not guess hold duration; continue work independent of this rule. |

Clarifying **decision authority** avoids two extremes: engineers inventing business policy, or nobody deciding despite sufficient facts.

## 9. Dependency Risk Management: When Must Plans Change?

An adaptive plan does more than list dependencies—it defines **thresholds and action triggers**. Without pivot conditions, a risk table becomes passive reading.

| Risk | Early Signal | Risk Reduction | Contingency Action |
| --- | --- | --- | --- |
| Payment sandbox delayed | No credentials or test responses by integration prep milestone. | Request minimal output, write contract tests, check status often. | Deliver pending-payment order flow; keep live transactions off. |
| Refund rules unclear | Business gives conflicting answers on identical examples. | Use concrete example tables and a named decision-maker. | Defer complex refunds; keep confirmed scope only. |
| Breaking API change | Schema or error codes diverge from agreed contract. | Contract tests and versioning discipline. | Delay integrating affected part or use verified compatible path. |
| Single specialist overloaded | Multiple stories waiting on one person. | Pairing, knowledge sharing, WIP limits, reprioritization. | Shift support capacity or pick slices independent of that specialist. |
| Integration testing piled at end | Components "code-complete" yet untested together. | Frequent integration, early test environments, solid DoD. | Narrow release scope; prioritize stability and core bug fixes. |
| Security approval takes long | Unclear required evidence or standards. | Engage security early; prepare docs and check incrementally. | Defer non-compliant parts; never skip mandatory controls. |

### 9.1. Replanning Triggers

Set conditional **checkpoints**, such as:

- After the first integration attempt, if the basic flow fails, revisit Sprint scope or release goals.
- If an item stays blocked past the team's agreed threshold, escalate coordination rather than waiting for scheduled meetings.
- If feedback disproves a value hypothesis, stop adding features built on it and revisit the Product Backlog.
- If a severe security risk surfaces, pause releasing affected features and follow security policy.

No universal day count or WIP cap fits every team. Tune thresholds to context, flow data, severity, and service goals.

### 9.2. Reserve Is Not Idle Filler

Teams can protect part of their capacity for incidents, clarifying dependencies, or technical improvements. Reserves must be **discussed openly** rather than silently filled with new feature promises. If risks do not materialize, pull the next prioritized work; if risks hit, the team responds without defaulting to sustained overtime.

## 10. Handling Dependencies in Scrum, Kanban, and XP

### 10.1. Scrum: Protect the Sprint Goal, Negotiate Scope

In Scrum, the **Product Backlog** is refined and ordered by value; **Sprint Planning** lets Developers pick feasible work toward the **Sprint Goal**. When selecting items, inspect key dependencies threatening the ability to create a Done Increment meeting the **Definition of Done**.

Useful practices:

1. **Product Backlog refinement:** invite collaborating teams when confirming contracts, rules, and inputs; split big or risky items.
2. **Sprint Planning:** craft a meaningful goal, check real capacity and near-term dependencies, and avoid filling the Sprint solely with items waiting on another team.
3. **Daily Scrum:** inspect progress toward the Sprint Goal, surface blockers, and coordinate unblocking that day.
4. **Sprint Review:** inspect integrated results with stakeholders and adapt the backlog from feedback, rather than merely reporting status.
5. **Sprint Retrospective:** examine wait trends, rework, and cross-team coordination patterns.

**When dependencies shift mid-Sprint**, Developers and the Product Owner clarify or negotiate scope to protect the Sprint Goal. Do not keep every story unchanged via overtime or lowered quality. If the Sprint Goal loses value, Scrum allows Sprint cancellation where warranted—a Product Owner decision, not a routine response to every blocker.

A Scrum team does not need a separate "dependency Sprint" or wait until Review to tell another team about a broken API. Timely communication cuts wait time and keeps feedback loops intact.

### 10.2. Kanban: Make Blockers Visible and Manage Workflow

Kanban visualizes states, defines workflow policies, and uses **WIP limits** to keep from starting too many items at once.

~~~text
Ready -> In Progress -> Waiting Integration -> Testing -> Done
           WIP: 3             WIP: 2           WIP: 2
~~~

Limits in the diagram are **illustrative**, not rules. If "Waiting Integration" fills up, prioritize unblocking, engaging input providers, or adjusting slicing before pulling more items into "In Progress."

Make visible:

- Which item is blocked, since when, and by what missing input.
- Coordinator and input provider.
- Next action and escalation trigger.
- What independent work can proceed without inflating integration risk.

Kanban does not require Sprints for adaptive planning. Teams can still periodically review priorities, analyze flow metrics, and evolve workflow policies.

### 10.3. XP: Keep Changes Small and Integration Safe

**Extreme Programming (XP)** practices like TDD, pair programming, continuous integration, simple design, and refactoring lower the cost when a contract or rule changes.

For instance, if the payment API changes how "pending" is represented, integration and business-rule tests catch mismatches early. Well-modularized design and small increments let teams swap one piece rather than rewriting the whole system.

XP does not remove partner or business dependencies, yet **makes adapting software far easier** when those dependencies shift.

## 11. Measuring Dependency Impact on Workflow

No single metric shows whether a team handles dependencies well. Combine **wait times, workflow, quality, and value outcomes**.

| Metric / Signal | Pragmatic Definition | How to Use |
| --- | --- | --- |
| **Blocked time** | Total time an item genuinely cannot advance due to a logged dependency. | Find biggest wait sources to reduce or coordinate. |
| **Blocker age** | Time since the active blocker was flagged until inspected. | Catch forgotten blockers before causing long delays. |
| **WIP** | Active items in flight per team policy. | Rising WIP alongside many waiting items signals starting too much. |
| **Cycle time** | Time from starting work to completion per team definition. | Watch variability and input-wait impacts. |
| **Throughput** | Items finished per time unit. | Watch trends on comparable work sizes; never turn into personal quotas. |
| **Work item age** | How long an open item has sat in the workflow. | Spot items risking delay even before completion. |
| **Integration defects / rework** | Bugs or rework from misunderstood contracts and late integration. | Assess effectiveness of slicing, contract tests, and early syncs. |
| **Product outcome** | Meaningful user change post-delivery. | Check whether clearing dependencies yielded real value, not just output. |

**Lead time** also helps when start/end milestones are explicit, such as request intake to delivery. When analyzing dependencies, separate wait time **before starting**, blocked time **after starting**, and active work time.

### 11.1. Example: Reading the Metrics

Suppose a team logs three illustrative cycles:

| Observation | Cycle 1 | Cycle 2 | Cycle 3 |
| --- | ---: | ---: | ---: |
| Average WIP | 6 | 9 | 12 |
| Median cycle time (days) | 5 | 8 | 11 |
| Throughput (items/cycle) | 10 | 10 | 9 |
| Items blocked on integration | 2 | 5 | 7 |

This is **hypothetical data for learning analysis**, not a standard Agile team benchmark. The pattern suggests open work and completion duration are rising while throughput stagnates. The team should inspect integration waits, cut WIP, negotiate smaller outputs with partner teams, and test if things improve.

Keep metric definitions consistent over time. A cycle with larger items or deliberate platform work can temporarily raise cycle time too. Never draw conclusions from one metric stripped of context.

## 12. Illustrative Case Study: Pivoting When the Payment Gateway Slips

**The scenario below is strictly hypothetical.** A six-person team is building online ordering for a retail business. Initial release goal is "customers order and pay successfully using one new method." The team must integrate a partner payment gateway and pull inventory hold status from the warehouse system.

### 12.1. Initial Plan and Hidden Dependencies

Initially, the team split work as:

| Group / Work | Initial Plan | Problem |
| --- | --- | --- |
| Frontend | Build entire checkout UI | Does not yet know API transaction states and errors to design messages. |
| Backend | Write full partner integration | No sandbox yet and unclear if callbacks can repeat. |
| Testing | Test full flow at phase end | Contract and data bugs surface too late. |
| Operations | Prep release right before target date | Lacks reconciliation, proper logging, and feature toggle controls. |

The biggest risk is not lines of code on the checkout page. **The integration and transaction-verification dependency chain** was left unmapped, while the plan assumed the partner would deliver sandbox access on time.

### 12.2. Remapping Dependencies and Minimum Goal

After aligning business, dev, QA, and integration leads, the team decides:

1. Deliver **order total and pending-payment order creation** first, with confirmed minimum inventory rules.
2. Use **draft contracts and simulated responses** to test status UI logic, clearly marking it as unintegrated.
3. Verify real **callbacks, duplicate handling, source authentication, status logging, and failures** before taking money.
4. Assign a **named owner confirming inventory-hold rules** while payment is pending.
5. If the partner is unready at the checkpoint, **keep live payment off**; instead demo verifiable order placement and update forecasts.

Instead of treating all of checkout as one monolith, the team picks clear slices and checks.

### 12.3. Adjusted Plan

| Work Slice | Verifiable Output | Key Dependencies | Gate to Proceed |
| --- | --- | --- | --- |
| **Slice 1 — Order confirmation** | Customer sees total and creates pending-payment order. | Pricing rules, minimum inventory. | Acceptance criteria and data checks pass. |
| **Slice 2 — Integration prep** | Payment status flow and contract tests with mocks. | API contract, sample payloads, business rules. | Main states and errors modeled; tests run. |
| **Slice 3 — Live verification** | Verify real transactions in permitted environment, handle duplicate/error callbacks. | Sandbox, security, payment team, warehouse system. | Integration test evidence and required controls pass. |
| **Slice 4 — Limited trial** | A pilot user group accesses the new payment method. | Ops readiness, monitoring, rollback procedure. | Outcomes and guardrails monitored; kill switch ready. |

When sandbox slips, the team can still **finish Slice 1 and part of Slice 2**, gaining early feedback on totals and order placement. Slices 3–4 adjust on new evidence, never mistaking mock results for live payment readiness.

### 12.4. Conversation When a Dependency Slips

Suppose checkpoint day arrives without partner sandbox access:

| Role | Question / Decision |
| --- | --- |
| **Product Owner / business** | "What value can ship safely first? Would we release pending-payment orders for internal users?" |
| **Developers** | "What was verified independently? What used mocks only? What risks remain in real integration?" |
| **Testing perspective** | "Which behaviors have evidence, which cannot yet be verified? Which guardrails are mandatory before enabling?" |
| **Partner integration team** | "When is the environment ready or what minimal test cases can be confirmed? Any alternative technical support?" |
| **Ops and security** | "What conditions are needed to process live money, monitor, and handle errors safely?" |

The conversation should not conclude with merely "push deadline one week" without evidence. Update **scope, checkpoints, assumptions, forecast confidence, and release conditions**.

### 12.5. What Is Preserved When Pivoting?

The team does not throw away prior work. They keep:

- Order placement and total calculation flows ready for evaluation.
- Knowledge of rules, schemas, contracts, and failure modes.
- Test suites for clarified behaviors.
- Ability to safely expose partial scope independent of the partner.
- Ready options when new facts arrive.

That is **the ability to pivot**: changing delivery order or scope based on evidence while preserving quality and agreed value goals.

## 13. Counterproductive Ways to Handle Dependencies

| Practice | Why Risky? | How to Improve |
| --- | --- | --- |
| Using any dependency as an excuse to start nothing. | Delays work that could teach or deliver value independently. | Find value slices, spikes, or independent test prep. |
| Hiding dependencies until work is blocked. | Leaves no time to negotiate or trim scope. | Log needed outputs and early checkpoints during backlog refinement. |
| Planning to hard dates without assumptions. | Creates false certainty causing cascading delays. | Forecast from evidence and conditions; update as risks change. |
| Splitting teams by technical layer and integrating late. | Increases wait time and late defect discovery. | Slice vertically, align contracts, integrate often. |
| Treating mocks as proof integration is finished. | Contract drift and real bugs remain untested. | Plan real integration tests; separate "mocked" from "integrated." |
| Starting many extra stories when one is blocked. | Raises WIP, context switching, and unfinished work. | Prioritize unblocking, support integration, limit WIP. |
| Using feature flags to skip security/quality checks. | Risks remain live once toggled on. | Enable only for qualified scope with monitoring and rollback. |
| Over-building abstractions to "future-proof everything." | Design and maintenance costs exceed real payoff. | Invest in flexibility only at clear value or risk points. |
| Each team optimizes its own schedule without aligning outputs. | Clashing commitments fail to yield an end-to-end flow. | Align shared goals and cross-team handoff criteria. |
| Relying on overtime as the default backup plan. | Short-term pace fails to sustain; quality and responsiveness drop. | Transparently adjust scope, capacity, and priority order. |

## 14. Checklist for Work Items with Dependencies

Before pulling an item with dependencies into a near-term plan:

- [ ] Are the user goal and desired value clear?
- [ ] Are **genuinely required dependencies** listed, not just names of other teams?
- [ ] Are **concrete outputs**, providers, and coordinators known for each critical dependency?
- [ ] Are known dependencies, active blockers, and testable assumptions distinguished?
- [ ] Can we slice vertically, trim scope, or verify a piece sooner?
- [ ] For integrations, are API contracts, error states, sample data, and real test plans clear enough?
- [ ] Should any architectural or business decisions stay open until more evidence arrives?
- [ ] Are mandatory security, privacy, quality, and operational controls identified?
- [ ] Do **replanning triggers** and fallback options exist?
- [ ] Do stakeholders know what is verified versus simulated?
- [ ] Can the work reach the **Definition of Done** and gather feedback at a suitable cadence?
- [ ] Is there a way to track blockers, wait times, and post-delivery outcome impact?

This checklist guides conversation, **not a rigid approval gate**. For discovery items, the goal itself may be clarifying an unknown dependency; align on learning outcomes and time limits rather than demanding all answers upfront.

## 15. Summary

**Handling dependencies in Agile planning** does not mean deleting every link among tasks, teams, and systems. What matters is **turning hidden dependencies into actionable facts**—clarifying outputs, coordinators, risk levels, checkpoints, and alternatives.

The ability to pivot stays intact when teams plan near-term work in detail while keeping distant work flexible, slice for value, use early feedback and integration, log assumptions, limit WIP, and continually refresh forecasts. Scrum supports goals and inspect-and-adapt cycles; Kanban supports workflow visibility and blocker management; XP keeps code safe to change when inputs or contracts shift.

A good plan is not one that **never changes**. It is a plan showing **what value to achieve, what bounds choices, and how the team will act when new facts emerge**, continuing to ship useful software without sacrificing essential quality.
