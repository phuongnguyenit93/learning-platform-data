# Adjusting Plans When Scope, Resources, or Assumptions Change

> **Chapter:** Adaptive Planning  
> **Module:** **AGILE_DEVELOPMENT** — applying Agile values and principles to develop software through early feedback, incremental delivery, and continuous improvement; using user stories, backlogs, Scrum, Kanban, XP, and workflow metrics in context.

A development team planned to deliver an online appointment-booking feature in six weeks. After one trial cycle, users need a clearer confirmation step than initially assumed. At the same time, a member must handle a production incident, and the partner's API does not behave as documented. The team cannot keep all original scope, resources, delivery dates, design, and quality as if nothing changed.

**Adaptive planning** is the ability to **evaluate new information, preserve valuable goals, update execution choices, and communicate impact**. It does not mean "changing the plan every day" or "having no commitments." A good plan shows what is known, what is assumed, which constraints must hold, what conditions trigger forecast updates, and who holds decision authority.

The Agile value "**Responding to change over following a plan**" does not reject the value of planning. What teams must avoid is turning an **initial forecast** into a goal more important than **real value and product quality**.

## 1. Learning Objectives

After this lesson, you can:

1. Recognize common triggers of change: **scope, resources/capacity, assumptions, dependencies, risks, and fixed deadlines**.
2. Distinguish **product goal, projected scope, forecast, commitments, and quality standards** so you do not alter what must be preserved.
3. Follow a plan-adjustment process covering signal detection, verification, impact analysis, option creation, decision, communication, and validation.
4. Formulate **scope – time – capacity** trade-off options rather than defaulting to taking on extra work or demanding overtime.
5. Apply Scrum, Kanban, and XP practices to adapt plans while still delivering incremental software and maintaining quality.
6. Use workflow metrics, assumptions, evidence, and appropriately calibrated forecasts when communicating with stakeholders.

## 2. A Plan Is a Forecast Model, Not a Certain Description of the Future

When writing "feature X will finish in two Sprints," a team is implicitly assuming:

- Requirements are clear enough and real users need that feature.
- People with required skills have enough available working time.
- Partner systems, test environments, and data are ready.
- No severe incidents consume capacity unexpectedly.
- Testing, review, integration, and deployment take similar time to past cycles.
- Required quality is understood and accounted for in estimates.

When an assumption proves wrong, **the plan must be re-evaluated**, rather than quietly keeping every number intact. Still, revising forecasts should rest on evidence rather than reactions to one bad day.

### 2.1. Distinguishing Things Often Lumped Together

| Concept | Nature | Question When Change Occurs |
| --- | --- | --- |
| **Product Goal / desired outcome** | Value direction to achieve for users or the organization. | Does the goal still fit, or was the demand assumption wrong? |
| **Projected scope** | Capabilities, backlog items, and solution options that may be built. | Which part is mandatory for the goal, and what can be split, deferred, or dropped? |
| **Plan / forecast** | Projection of execution order, dependencies, cost, and duration. | Where does new data alter the forecast, and how confident are we? |
| **Commitment** | Agreed obligations or responsibilities, potentially involving contracts, goals, or deadlines. | Which exact obligations must hold, and which changes require authorized sign-off? |
| **Available capacity** | Time, skills, environments, and resources genuinely usable. | How much capacity remains and what work was displaced? |
| **Quality standards / mandatory constraints** | Definition of Done (if using Scrum), security, safety, compliance, correctness. | How do we protect these bars when scope or schedule faces pressure? |

Example: the **Sprint Goal** in Scrum provides a shared objective for a Sprint; it is not identical to the list of individual Product Backlog Items projected to finish. A change may prompt negotiating scope while still protecting the Sprint Goal and quality.

### 2.2. The "Scope – Time – Resources" Triangle and Quality Constraints

A simple way to frame trade-off conversations is looking at three levers:

1. **Scope:** How many capabilities must ship, and how complex or dependent are they?
2. **Time:** When is the outcome needed? Which dates are forecasts and which are truly fixed?
3. **Capacity / cost:** Who is available, with what skills and time; how tight is the budget?

When one lever moves, at least part of the plan must be revisited. **Quality should never be the default "release valve"** to hold all three others frozen. Dropping regression tests, data error handling, or access checks makes dates look nicer while pushing cost and risk onto users.

~~~text
Added scope + Fixed delivery date + Fixed capacity
              |
              v
     Must revisit assumptions, slice, and prioritize
     or negotiate extra time/capacity.
     DO NOT default to: skipping tests, lowering DoD, forcing overtime.
~~~

Adding one person does not cut schedule proportionally: onboarding, coordination, and technical dependencies delay payoff. Capacity is **not fully interchangeable** across backend, security, testing, and operations expertise.

## 3. Identifying Change Types and Questions to Ask

| Signal | Example | What to Verify | Common Options |
| --- | --- | --- | --- |
| **Scope grows** | Stakeholder asks for SMS notifications and location filters. | Does it serve the Product Goal? What is mandatory? Cost of delay? | Reorder backlog, slice smaller, negotiate dates, or defer lower-value items. |
| **Scope changes nature** | Users need clearer booking confirmation rather than filters. | Is evidence strong and representative enough? | Swap solution, update user story and acceptance criteria. |
| **Capacity drops** | Member takes unexpected leave or pulls into incident response. | Which skills are lost, for how long, what is in progress? | Trim scope, hand off knowledge, clear bottlenecks, refresh forecast. |
| **Capacity grows** | New teammate joins or test automation speeds up. | Onboarding needs, dependencies, real net payoff? | Add independent work, uphold WIP limits, re-evaluate later. |
| **Technical assumption fails** | Partner API lacks safe retry behavior as expected. | Docs, test results, fallback options? | Timeboxed spike, change design, reduce or defer scope. |
| **Dependency slips** | Partner misses sandbox access delivery. | What can be tested independently? When will input arrive? | Reorder items, bounded mocks, clarify integration risk. |
| **Incident / new law** | Security vulnerability or compliance deadline appears. | Urgency, scope, and authority? | Trigger incident response or prioritize obligation; announce impact on other plans. |
| **Product metric shifts** | Flow completion rate drops after shipping a slice. | Measurement bug, sample shift, or real impact? | Verify data, test a fix slice, revisit solution priority. |

Not every change requires rebuilding the entire roadmap. Identify **blast radius**: daily plan, Sprint, release wave, or product strategy.

### 3.1. Triggers: When Is Replanning Mandatory?

Define **review triggers** upfront, such as:

- Evidence makes a core design assumption unreliable.
- Available capacity drops enough to threaten the Sprint Goal or dependency milestones.
- Mandatory scope expands or a new hard deadline appears.
- An incident leaves the system below safety/quality thresholds.
- Flow metrics show persistent blocking or forecasts clearly diverging.
- Delivered software proves a follow-on feature carries less value than expected.

A trigger does not mean "one day late forces changing the launch date." Normal daily variance sits inside forecast uncertainty; what matters is **substantive impact** on goals and delivery capability.

## 4. Controlled Plan-Adjustment Process

~~~mermaid
flowchart TD
    A["Change or new evidence"] --> B["Verify facts and urgency"]
    B --> C{"Incident / obligation needing immediate action?"}
    C -->|Yes| D["Respond or handle per authority"]
    C -->|No| E["Assess goal, scope, capacity, dependencies"]
    D --> E
    E --> F["Build options and assumption-backed forecasts"]
    F --> G["Accountable roles choose / negotiate"]
    G --> H["Update backlog and plan, communicate impact"]
    H --> I["Ship safe slice, measure, and re-check"]
    I --> B
~~~

### Step 1 — Capture the Change Without Jumping to a Solution

Record clearly:

- **What is new?** Requirement, data, incident, risk, staffing shift, or dependency?
- **Source:** Product analytics, users, partner docs, technical logs, policy?
- **Knowns vs. unknowns:** How do concrete observations differ from inferences?
- **Urgency:** Is active harm occurring or is there a mandatory deadline?
- **Impacted decisions:** Must we change scope, approach, order, milestones, or the goal itself?

Example: "Confirmation API averaged 2.4 seconds across 30 sandbox calls" is a conditional observation; "production will always exceed two seconds" is an inference lacking sufficient proof. Do not scrap an entire roadmap over one unrepresentative test.

### Step 2 — Reconstruct the Current Plan Baseline

Before modifying, establish the **baseline**:

1. Current goal and outcomes needing validation.
2. Key Product Backlog Items, work in progress, and dependencies.
3. Remaining time/capacity forecasts with assumptions.
4. Acceptance criteria, DoD, and other quality requirements.
5. Contractual commitments, compliance dates, partner launch dates.

Without a baseline, explaining what "replanning" changed is hard. A brief note suffices to compare before and after—no need for a 30-page plan document.

### Step 3 — Analyze Impact Across Three Axes

| Axis | What to Clarify |
| --- | --- |
| **Value / scope** | Which capabilities are gained/lost; can customers still get early value via a smaller slice? |
| **Capacity / workflow** | Who remains available; which skills bottleneck; how are WIP, blocked items, and context switching affected? |
| **Time / risk** | How do milestone forecasts shift; are there hard deadlines, cost of delay, or operational hazards? |

If assumptions changed, evaluate **reliability of the new info** and whether a *timeboxed spike* is needed. If capacity dropped, trace items relying on the missing skill rather than subtracting a flat percentage across all hours as if tasks were interchangeable.

### Step 4 — Design Options Instead of Only Announcing a New Date

Compare at least a few valid choices:

- **Keep date, trim scope:** Ship a vertical slice delivering value at quality; defer non-essentials.
- **Keep scope, update time forecast:** When committed capability outweighs negotiable dates.
- **Keep goal, change solution:** Evidence reveals a simpler, lower-risk approach.
- **Targeted capacity boost:** Only when added people bring needed skills, onboarding time, and independent work.
- **Pause to cut risk:** Short spike or incident response when pushing ahead risks major harm.
- **Stop / drop work:** When the value hypothesis has been disproven.

Avoid "only option: everyone works harder." Sustained overtime or dropping quality is not a low-risk plan.

### Step 5 — Select an Option with Clear Decision Authority

In Scrum, the **Product Owner** is accountable for maximizing value and effective Product Backlog management; **Developers** plan Sprint execution, adapt the Sprint Backlog, ensure quality, and build Increments; the **Scrum Master** helps the Scrum Team and organization apply Scrum effectively. Safety, budget, contractual, or release constraints may involve other organizational authorities.

Decision-makers need **trade-offs and evidence**, not just a request to "push two weeks." If customer commitments are impacted, consult and negotiate with the right authorities. A broad group discussion **does not automatically shift sign-off authority** from accountable owners to a facilitator.

### Step 6 — Update Working Artifacts and Publish Changes

Update **the places the team actually uses to work**:

- Product Backlog: order, scope, descriptions, dependencies, and acceptance criteria.
- Sprint plan or Kanban workflow: goal, WIP, blocked items, pull policies.
- Roadmap/release milestones: projected outcomes, timeframes, and confidence.
- Risk/assumption log: what to verify, owner, review date.
- Stakeholder decisions: who signed off, which option won, what deferred and why.

Never update only a slide deck while leaving execution tickets and goals untouched. That creates two conflicting "truths" for one project.

### Step 7 — Deliver Small, Observe, and Adjust Next Time

Ship a sufficiently valuable, safe slice using automated tests, CI, reviews, feature flags, or controlled rollouts where appropriate. Then inspect **outcomes**, defects, reliability, and flow. If new data disproves assumptions again, re-examine the plan. The objective is **learning and adapting faster than the cost of heading the wrong way**, not achieving an eternally static plan.

## 5. Adjusting When **Scope** Changes

Scope change may mean **adding requirements**, **changing expected behavior**, **dropping a low-value capability**, or **clarifying edge cases already required for quality**. These differ in obligations and handling.

### 5.1. Classify Before Accepting or Rejecting

| Change Type | Example | Appropriate Handling |
| --- | --- | --- |
| New feature unrelated to near-term goal | Add calendar color picker. | Capture value, put in Product Backlog to order; do not inject mid-Sprint automatically. |
| Mandatory condition for correctness | Prevent two customers from booking the same slot. | Treat as correctness condition; adjust plan without lowering quality. |
| User feedback shifting assumptions | Users need clear confirmation status rather than filters. | Verify evidence, reorder or swap solution, update acceptance criteria. |
| New obligation | Partner API deprecates old version in one month. | Confirm deadline, dependencies, resources; schedule ahead of cutoff. |
| Unproven request | "Need AI to look modern." | Clarify need, hypothesis, and bounded discovery if investment is large. |

### 5.2. Use Vertical Slicing to Protect the Goal

Suppose the initial plan covers "book appointment, self-reschedule, email notifications, SMS notifications, multi-location filters." If scope must shrink to hit a meaningful milestone, prioritize **valid booking and on-screen confirmation**, saving self-rescheduling and extra notifications for later. This chooses by **value and dependencies**, rather than building all DB this Sprint, all API next Sprint, and UI last while calling each layer usable.

A user story might read:

> "As a consultation guest, I want to pick an open slot and receive a booking confirmation so I know my request was recorded."

Acceptance criteria must cover sold-out slots, slow networks, duplicate submits, and personal data protection. **Reducing scope never means reducing minimum conditions for selected features to operate safely.**

### 5.3. Do Not Apply "Fixed Scope" to Everything

A compliance deadline may mandate specific functions; a market experiment allows far more scope flexibility. Mark items as **mandatory**, **should-have**, or **deferrable** relative to the concrete goal. MoSCoW can aid discussion, though if everything gets labeled "Must have," the tool stops distinguishing anything.

### 5.4. Countering Silent Scope Creep

A request framed as "just add this button" may demand API, schema, permission, and test changes. To curb **scope creep**:

1. Clarify problem and acceptance criteria before estimating.
2. Check dependencies and risks, including deployment/operations.
3. Pick an option: replace another item, defer request, adjust timeline, or allocate real capacity.
4. Update backlog and communicate the choice clearly.

You do not need a change-control board for every tiny tweak. The point is **preventing new work from growing while pretending the old plan is unaffected**.

## 6. Adjusting When **Resources or Capacity** Change

Saying "we're short one person" is only a signal. To replan, you must know **which capacity was lost**, for how long, what work is blocked, and what can substitute.

### 6.1. Distinguishing Headcount from Usable Capacity

Realistic capacity depends on:

- Workdays, leave, customer support, and on-call duties.
- Specialized skills/domain knowledge: someone holding partner-integration know-how can be a unique bottleneck.
- Reviews, testing, deploys, and decision wait times.
- WIP and context-switching overhead across multiple items.
- Readiness of environments, test data, access permissions, and vendors.
- Onboarding and coordination when new people join.

If the sole person knowing the API takes sudden leave, the plan may need **deferring related work**, **pair programming to transfer knowledge**, or **reducing dependencies**. You cannot simply add 20% to every task duration.

### 6.2. Illustrative Capacity Calculation

Suppose a Scrum Team has **4 Developers** in a 10-working-day Sprint, totaling **40 theoretical calendar person-days**. After accounting for recurring coordination, routine support, and known leave, the team forecasts **32 allocatable person-days** for planned items; numbers are purely illustrative, not benchmarks.

| Planned Item | Illustrative Relative Effort |
| --- | ---: |
| Fix confirmation flow and regression tests | 8 person-days |
| Open-slot picker feature | 10 person-days |
| Partner confirmation API spike | 4 person-days |
| Improve booking logs and alerts | 4 person-days |
| Reserve for known uncertainty within projected scope | 6 person-days |
| **Total forecast** | **32 person-days** |

Mid-Sprint, one Developer spends four days on an incident, reducing available capacity for planned work by **4 person-days** down to roughly **28 person-days** in the illustrative model. If the incident disrupts the whole team, real impact may **exceed four** due to coordination and context switching.

**Three options to discuss:**

1. **Trim scope:** Defer non-mandatory log improvements or split the slot picker into a smaller slice, keeping essential quality intact.
2. **Reorder:** Prioritize work independent of the pulled Developer; protect achievable goals.
3. **Update forecast:** If remaining work is mandatory, surface risk of not finishing in-Sprint and negotiate scope with the Product Owner.

Never default to "everyone works an extra day" to make numbers match. **Person-days are an effort model**, not a guarantee work splits evenly or finishes by a fixed date.

### 6.3. Adding People Rarely Fixes Immediate Bottlenecks

A new member needs access rights, architecture context, and onboarding time. Near delivery dates, adding staff can raise review and mentoring overhead short term. Ask:

- Is there an **independent, clear, low-dependency** item for a newcomer?
- Who owns mentoring and reviews?
- When does net throughput actually increase?
- Would automation or dependency removal beat adding headcount?

Sustainable resilience comes from knowledge sharing, pair programming, automated tests, and removing bottlenecks—not just altering headcount.

## 7. Adjusting When **Assumptions** or Dependencies Change

Agile planning is continuously validating assumptions. A shifted assumption can be **more consequential** than a minor scope tweak because it invalidates why a solution was picked.

### 7.1. Start with High-Impact Assumptions

| Assumption | Current Evidence | Risk If Wrong | How to Test |
| --- | --- | --- | --- |
| Users prefer self-rescheduling over calling support. | Support team impression; no behavioral study yet. | Building rarely used feature. | Task-based interviews, count reschedule requests, prototype test. |
| Partner API supports idempotency keys against duplicates. | Read docs; untested under timeouts. | Duplicate bookings or indeterminate results. | Timeboxed spike testing retries, timeouts, and concurrent requests. |
| Average review turnaround is under one day. | Prior cycle data; ignores upcoming leave. | Stalled flow, delayed integration. | Watch WIP and per-status cycle time in recent weeks. |
| Sandbox mimics production behavior. | Unconfirmed by partner. | Bugs appear only post-release. | Verify contract, test simulatable conditions, monitored rollout. |

When an assumption is disproven, identify **which decisions depend on it**. You do not need to test every unknown upfront; focus on assumptions that are **uncertain and costly if wrong**.

### 7.2. Timeboxed Spikes for Decisions, Not Endless Research

Example spike:

~~~yaml
name: "Verify partner API duplicate-booking prevention"
decision_blocked: "Select retry design on timeouts"
assumption: "Partner API supports idempotency keys"
question: "Does resending the identical request create a second booking?"
timebox: "Max 1 working day with 2 people; review findings at day end"
in_scope:
  - "Read API contract and confirm sandbox version"
  - "Test sequential, concurrent, and timeout retries"
out_of_scope:
  - "Build full production booking system"
  - "Large-scale load testing"
stop_when: "Enough basis to pick an approach or timebox ends"
deliverable: "Evidence, test limits, remaining risks, backlog decision"
~~~

This timebox is a learning example. When time expires, the team can select a controlled option, run an approved follow-on check, or adjust plans. **Never guarantee finding the answer inside the timebox**, nor call unverified prototype code a releasable Increment.

### 7.3. Delayed Dependencies: Reorder Rather Than Sit Idle

If a vendor has not issued API keys yet, the team can:

- Clarify the API contract and business acceptance criteria.
- Write contract tests and use suitable mocks to validate integration interfaces.
- Build independent slices unrelated to the vendor environment.
- Document risks mocks **cannot prove**, especially production behavior, quotas, and network failures.
- Set a gate requiring live environment access before declaring the feature ready.

Mocks keep momentum going without replacing real integration tests. Show dependencies and blocked items on the board so delays stay visible.

## 8. Illustrative Plan Before and After Information Changes

Suppose a team builds a consultation-booking app with the goal: **guests book valid slots on mobile, see clear statuses, and avoid double bookings**. Initial plan aims for a limited release after **three Sprints**, two weeks each.

### 8.1. Baseline Before Change

| Phase | Projected Output | Underlying Assumption |
| --- | --- | --- |
| Sprint 1 | Guests view open slots, submit request, see on-screen confirmation. | API creates bookings and maintains consistency. |
| Sprint 2 | Basic reschedule/cancel, email notices, broader regression tests. | Partner supports modifying bookings via API. |
| Sprint 3 | Location filter, SMS alerts, wider rollout. | Adequate testing/ops capacity and stable core flow. |

This is an **illustrative plan**, not a commitment that every Sprint must complete the list above.

### 8.2. Three New Pieces of Information Arrive

1. **Changed assumption:** Partner API does not support direct booking edits; rescheduling requires canceling and re-creating with race-condition risk.
2. **Capacity drop:** Integration owner spends four days on an incident.
3. **Feedback-driven scope change:** Trial users struggle to read status on slow networks; clarifying confirmation becomes more important than SMS.

The team creates an impact table:

| Item | Re-evaluation Result | Illustrative Decision |
| --- | --- | --- |
| Booking & retry deduplication | Directly affects correctness; high risk. | Prioritize tests and safe design prior to rollout. |
| Confirmation state on slow network | Direct feedback on task completion. | Split into a small slice to trial next cycle. |
| Reschedule / cancel | Original solution infeasible as projected. | Short spike + revisit scope; drop old commitment. |
| Email confirmation | Helpful, provided it does not delay accurate confirmation. | Keep in backlog; schedule suitably. |
| SMS and multi-location filters | Less urgent than core bugs and uncertainty. | Defer to protect goal and capacity. |

### 8.3. Adjusted Plan by Value and Confidence

| Time Window | Next Goal / Slice | Gate to Advance |
| --- | --- | --- |
| Nearest cycle | Prevent double-booking, clarify statuses; measure on trial group. | Regression tests, timeout handling, no quality violations. |
| Following cycle | Test reschedule/cancel option after spike results. | Real integration evidence, risk review, recoverability. |
| Once core stabilizes | Expand email/SMS or filters per updated value order. | Valid booking rate, support load, stability meet targets. |

The team **does not force "new Sprint 1 must finish all of this" if capacity is short**. The Scrum Team picks a feasible Sprint Goal for current reality; Developers plan to achieve it and adapt scope as they learn.

### 8.4. Evaluating Impact with Data, Not Gut Feel

Suppose during a controlled verification wave, the team observes **hypothetical** figures:

| Signal | Before Change | After Trial Improvement |
| --- | ---: | ---: |
| Valid booking initiation completion rate | 46% | 55% |
| Failed booking request rate | 2.1% | 1.2% |
| Median review wait time | 1.5 days | 0.8 days |

These numbers are purely illustrative, **not real data**, and do not automatically prove causality: user samples, measurement methods, traffic, and test durations may differ. For causal product conclusions, consider controlled experiment designs. Defect and quality signals act as guardrails—never ignore them even if completion rates rise.

**Lesson:** The plan shifted along three axes at once while the Product Goal stayed clear. Lower-value work moved later, broken assumptions got bounded investigation, and lost capacity showed up in forecasts rather than being hidden.

## 9. Forecasting with Uncertainty: Avoiding False Precision

Plans can stay transparent without promising "guaranteed completion on the 14th." Describe **evidence, forecast ranges, conditions, and confidence** matching available data.

### 9.1. Distinguishing Effort, Elapsed Time, and Throughput

- **Effort:** Work volume people or teams invest; often estimated relatively or in person-days.
- **Elapsed time:** Calendar duration from start to finish, including waits for reviews, partners, and decisions.
- **Throughput:** Completed items per period under a consistent definition.
- **Cycle time:** Time from starting an item to finishing within a defined workflow.
- **Lead time:** Time from a defined intake milestone to completion; start point must be agreed.
- **WIP:** Items started but not yet finished.

20 person-days of effort **never guarantees** finishing in five days with four people. Dependencies and WIP limits govern true concurrency.

### 9.2. Example Throughput Forecast

Suppose a team completed **4, 5, 3, 5, 4** backlog items weekly over the past five weeks with fairly consistent sizing. Observed completion spans **3 to 5 items/week**. If **12 similar items** remain, a rough forecast points to **3–4 weeks** under conditions resembling history.

This is **neither a statistical confidence interval nor a promise**. If work type, item size, capacity, WIP, or dependencies shift, that history loses representativeness. With enough suitable data, Monte Carlo simulations on throughput or cycle time can yield probabilistic forecasts; disclose assumptions and never interpret probabilities as guarantees.

### 9.3. Responsible Forecast Phrasing

**Poor:** "We commit these 12 stories will definitely finish by month-end, even without an integration environment yet."

**Better:** "With current slicing and capacity, we forecast roughly 3–4 weeks for 12 items similar to recent weeks. This excludes risk of partner API delays; we will re-check once integration credentials arrive Wednesday and report impact immediately if assumptions fail."

For contractual or regulatory dates, organizations still need **commitment management** and proactive risk mitigation. Transparency about uncertainty never grants unilateral permission to drop obligations.

## 10. Scrum: Adapting Plans Without Losing the Sprint Goal

Scrum supports adaptation through timeboxed Sprints, the Product Goal, Sprint Goal, Product Backlog, and regular inspection.

### 10.1. Before the Sprint

- **Product Backlog refinement:** Clarify items, split stories, inspect dependencies, and assess shifting value and risk.
- **Sprint Planning:** Scrum Team defines the Sprint Goal; Developers plan items and execution based on current facts and capacity.
- **Splitting work:** Prioritize slices with verifiable behavior rather than one unadjustable "all-or-nothing giant story."

### 10.2. During the Sprint When Information Shifts

Per the 2020 Scrum Guide, during a Sprint:

1. **No changes are made that would endanger the Sprint Goal**.
2. **Quality does not decrease**.
3. The Product Backlog is refined as needed.
4. Scope may be clarified and renegotiated with the Product Owner as more is learned.

Developers regularly inspect progress toward the Sprint Goal and adapt the Sprint Backlog. If a story proves harder than forecast, they can renegotiate scope to protect the goal, reorder tasks, or adjust technical approaches.

**Avoid misunderstanding:** "Every Sprint is a mandatory contract for all selected stories." Equally avoid thinking Scrum lets the Product Owner inject demands nonstop until the Sprint Goal collapses.

### 10.3. When the Sprint Goal Truly Becomes Obsolete

Per the Scrum Guide, **only the Product Owner has authority to cancel a Sprint** if the Sprint Goal becomes obsolete. That is an exceptional case, not a reflex to every new request. For normal changes, discuss, negotiate scope, and stay focused on valuable goals.

### 10.4. After the Sprint

In **Sprint Review**, the Scrum Team and stakeholders inspect the Increment, Product Goal progress, and contextual shifts to adapt product direction. In **Sprint Retrospective**, the team examines improvements: why forecasts missed, where WIP and waits built up, and what testing or collaboration needs work.

Review is not merely reporting "how many tickets closed." Retrospective is not hunting who estimated poorly to assign blame.

## 11. Kanban: Reordering While Keeping Workflow Smooth

Kanban helps teams managing continuous streams of small features, defects, ops support, discovery, and improvements. **Visualization, WIP limits, and explicit policies** expose the cost of reprioritizing.

~~~text
Ideas / Requests -> Ready -> In Progress [WIP: 3] -> Review [WIP: 2] -> Done
                                  |                        |
                              Blocked?                   Full?
~~~

WIP limits in the diagram are illustrative. When a new request arrives:

1. Check urgency and intake policies.
2. Check current WIP, nearly-finished items, and review queues.
3. If non-urgent, reorder the intake queue and **pull** when capacity opens.
4. If genuinely urgent, apply expedite or incident policy, making explicit which active work is disrupted.
5. Re-measure cycle time, throughput, blocked time, and unplanned-work ratio.

**Starting more work does not mean finishing faster.** After losing a teammate, lowering WIP to focus on completing valuable slices often beats keeping old "In Progress" column limits unchanged.

Some teams use **classes of service** (expedite, fixed date, standard) for distinct work needs. These are optional designable policies, not mandatory Agile lists. If everything is marked expedite, the policy loses meaning.

## 12. XP and Technical Capability Enable Safe Plan Changes

When revising scope or solutions, **the technical cost of pivoting** depends on code quality, tests, and design. **Extreme Programming (XP)** practices support this:

| Practice | Benefit When Plans Change |
| --- | --- |
| **Test-driven development (TDD)** | Expresses expected behavior in tests; catches regressions when requirements change. |
| **Continuous integration (CI)** | Integrates frequently, catching broken links early instead of waiting until release. |
| **Refactoring** | Keeps code easy to modify as new insights arrive, without changing observable behavior. |
| **Pair programming** | Spreads knowledge, reducing single-person dependencies when capacity shifts. |
| **Simple design** | Avoids heavy investment in unproven future features. |
| **Small steps** | Shrinks change size and recovery cost, supporting limited rollouts. |

**Example:** If duplicate-booking prevention must move from UI validation to server-side transaction locking, having tests for duplicate submits and concurrency makes the switch far safer. If logic is scattered and untested, paper replanning alone cannot make the team pivot fast.

Never use new deadline pressure as an excuse to drop CI or the Definition of Done. Technical quality is **what keeps future replanning possible**.

## 13. Communicating Plan Changes Without Misunderstandings

Saying "feature delayed because we got busy" rarely helps stakeholders decide. A good update specifies **new facts, impact, options, decision, and next review point**.

### 13.1. Short Stakeholder Update Template

~~~text
Current goal      : Let guests book valid slots and get reliable confirmation.
Previous plan     : Limited rollout after Sprint 2 with booking/reschedule and email.
New information   : API lacks direct reschedule; 1 Developer on incident 4 days;
                    trial showed confirmation step is confusing.
Impact            : Reschedule design and current capacity forecast no longer fit.
Option A          : Keep limited rollout delivering safe booking only; defer reschedule.
Option B          : Keep reschedule scope, shift milestone per spike results.
Quality preserved : No double bookings, regression tests, data security.
Decision          : Prefer A; Product Owner confirms backlog order,
                    release authority confirms rollout conditions.
Deferred work     : Advanced reschedule, SMS, location filters.
Review signals    : API spike findings, booking success rate, post-rollout errors.
Next update       : After scheduled integration test results arrive.
~~~

This template is an example, not a mandate for every team. What matters is helping readers **separate verified facts, open assumptions, and approved decisions**.

### 13.2. Clarify the Status of Projected Dates

Use terms consistently:

- **Mandatory milestone:** Grounded in contract, regulation, or immovable dependency.
- **Target milestone:** Date the team aims for while tracking risks.
- **Forecast:** Time estimate built from data, conditions, and uncertainty.
- **Checkpoint:** Date to inspect evidence and decide next steps.

Avoid stamping "commitment" onto every forecast; equally avoid hiding behind "it was just a forecast" to evade customer promises.

### 13.3. Keep Just-Enough Decision History

~~~text
Decision ID       : PLAN-12
Date recorded     : ...
Decision-maker    : ...
New information   : ...
Assumptions hit   : ...
Options weighed   : ...
Chosen option     : ...
Rationale / risks : ...
Backlog changes   : ...
Impacted commits  : ...
Who to notify     : ...
Review trigger/dt : ...
~~~

A concise decision log keeps teams from re-arguing old ground when new members join or data evolves. Do not turn tiny choices into heavy paperwork.

## 14. Measuring the Quality of Replanning

Never use **count of plan changes** to score "how Agile we are." A team changing constantly may lack direction; a team changing rarely may have valid assumptions—or may be ignoring feedback.

| Perspective | Useful Signals | What Not to Infer |
| --- | --- | --- |
| **Product outcomes** | Task completion rate, adoption, reduced user pain, qualitative feedback. | Shipping all scheduled features proves value was created. |
| **Quality / stability** | Severe defects, regressions, latency, incidents, recovery time. | Few logged bugs means bug-free (could be weak detection). |
| **Workflow** | WIP, lead time, cycle time, throughput, blocked time. | Item count directly measures complexity or personal output. |
| **Forecast reliability** | Forecast vs. actuals, variance, and assumptions that shifted. | One missed forecast proves bad planning. |
| **Learning capability** | Assumptions validated/disproven, justified backlog shifts, feedback latency. | Meeting or spike count proves useful learning occurred. |
| **Sustainability** | Urgent-work ratio, chronic WIP/bottlenecks, unplanned support load. | High short-term throughput means no hidden technical debt. |

### 14.1. Ask "Why Did the Forecast Miss?" Rather Than "Who Estimated Wrong?"

Categorize causes:

- Wrong demand assumption.
- Unseen technical/quality risk.
- Capacity consumed by incidents or narrow skills.
- Delayed external dependency or decision.
- Overly large items, high WIP, waiting on review or testing.
- Reprioritization sparked by valuable new facts.

Each cause calls for a different fix: earlier discovery, testing, lower WIP, unblocking dependencies, or clearer communication. Calling everything "bad estimation" stops teams from improving.

### 14.2. DORA and Outcome Metrics

**DORA** research and guidance examine software delivery performance and operational stability. They complement product **outcome** metrics rather than replacing them. If code reaches production faster yet users still abandon bookings, plans need better value choices—not merely faster deploys.

**Velocity / story points**, when used internally for forecasting, do not measure user value or benchmark teams. When scope shifts, comparing point totals misses most of the real story.

## 15. Common Mistakes When Adjusting Plans

| Misconception or Behavior | Consequence | How to Improve |
| --- | --- | --- |
| "Agile needs no plans; just work the latest item." | Missing goals, whiplash priorities, rising unfinished work. | Keep goals and an ordered Product Backlog; adapt from evidence. |
| "Once locked, plans cannot change." | Continuing low-value features or broken solutions. | Treat plans as forecasts; state adjustment conditions openly. |
| "Adding one small story won't affect anything." | Silent scope creep, rising WIP, unreliable schedules. | Clarify impact and what gets displaced or deferred. |
| "Losing 25% of staff delays everything by 25%." | Ignores skills, dependencies, and non-substitutable capacity. | Inspect bottlenecks, parallelism, handoffs, and WIP. |
| "Adding people guarantees hitting the date." | Onboarding and review overhead drag short-term results. | Pick independent items, support pairing, verify real impact. |
| "Skip a few tests to keep the date." | Production defects and debt climb, cutting future agility. | Trim scope or negotiate timelines; keep DoD and mandatory bars. |
| "Updating a plan means only changing slide dates." | Backlog and execution plans contradict each other. | Sync goals, backlog, dependencies, forecasts, and stakeholder info. |
| "Any variance requires rebuilding the whole roadmap." | Wasted effort, confusion, loss of focus. | Assess impact radius; adjust only the needed planning layer. |
| "One tiny trial proves the assumption certain." | Over-investing on unrepresentative evidence. | Note sample limits/conditions; validate further if risk is high. |
| "Replanning means changing the Sprint Goal constantly." | Destroys short-term focus and meaningful inspection. | Protect Sprint Goal; negotiate scope. Only PO cancels obsolete Sprints. |
| "Everyone must agree unanimously before changing." | Delays decisions even with clear accountability. | Gather impact input, honor decision authority, inform transparently. |
| "Protect all commitments with sustained overtime." | Burnout, rising defects, weaker future forecasts. | Maintain sustainable pace; negotiate options and cut low-value work. |

## 16. Practice Exercises and Scenarios

### Scenario A — Scope Grows While Release Date Stays Fixed

A team forecast releasing basic sign-up in two weeks. Business asks to add social login and custom UI themes before launch day. Neither has evidence linking to registration completion rate.

**Questions:**

1. What are the Product Goal and minimum slice to protect?
2. How do you separate mandatory needs from new wishes?
3. If the date must hold, what three scope options can be presented?
4. What evidence and authority are needed to decide?

**Reference approach:** Check desired outcomes and launch obligations. Keep basic sign-up accurate and safe; log the two new ideas in the Product Backlog, considering small tests if value is unclear. State explicitly what must defer or require extra time if all three ship together. Never cut registration testing to make time for UI theming.

### Scenario B — Resources Drop Mid-Sprint

The Sprint Goal is "let customers book a valid slot and receive confirmation." An integration Developer spends three days on an incident; a secondary search-history story is also active.

**Questions:**

1. Which work directly impacts the Sprint Goal?
2. How can the team reduce WIP and dependency bottlenecks?
3. How should Developers and the Product Owner coordinate?
4. What updates must go into stakeholder forecasts?

**Reference approach:** Inspect remaining work and available skills. Prioritize valid booking, tests, and confirmation; consider pausing/deferring search history if it does not serve the goal. Developers adapt the Sprint Backlog and negotiate scope with the Product Owner as needed without dropping quality. Surface the incident, impact, and remaining risks transparently.

### Scenario C — API Assumption Disproven Late

After two weeks of design, the team finds the partner system cannot update orders directly; changes require creating a new order and canceling the old one. The partner has not committed to processing latency or rollback guarantees.

**Questions:**

1. Which design choices relied on the old assumption?
2. What bounded spike provides the most value?
3. Which slice can ship independently for feedback?
4. When is renegotiating scope or milestones mandatory?

**Reference approach:** Log consistency and duplicate-transaction risks; check contracts and test timeout/concurrency in sandbox. Never claim production safety from mocks. Ship status viewing or basic order placement if independent and safe; if order editing is mandatory yet lacks a reliable solution, update forecasts and notify accountable decision-makers.

### Scenario D — Plan Looks On Schedule Yet Creates No Value

A team completed 90% of tickets for an advanced search feature. Early trials show users need simple lookup by order ID, while the new filters barely help task completion.

**Questions:**

1. Why is "90% done" not enough reason to keep investing?
2. Which costs should be compared **from now forward**?
3. What options protect customer value?

**Reference approach:** Compare remaining cost, projected value, and risk—do not fall for sunk cost. Stop expanding filters, deliver order-ID lookup, measure outcomes, and update the backlog. Finishing old tickets means little once the user problem is understood differently.

### Group Exercise — 20-Minute Replanning

Given an illustrative plan:

- Goal: guests complete valid booking.
- Projected capacity: 30 person-days.
- Remaining work: confirmation flow 10; email 5; duplicate protection 6; filters 7; integration testing 4 person-days.
- New info: lost 5 person-days to incident support; user research shows email is less urgent than clear confirmation.

**Tasks:**

1. Compute total projected effort (**32 person-days**) and new capacity (**25 person-days**). The **7 person-day** gap is only an initial signal; consider dependencies and estimate certainty.
2. Propose at least **two distinct plans**: one prioritizing delivery date, one prioritizing scope.
3. Specify deferred items, non-negotiable quality conditions, dependencies, and risks.
4. Draft a stakeholder update covering decision, rationale, and review timing.
5. Pick two outcome/quality metrics to verify after delivery.

**Suggested solution:** Keep confirmation flow (10), duplicate protection (6), and integration testing (4)—totaling 20 person-days roughly—while holding 5 person-days for uncertainty/related work before launch, deferring email and filters. That is only **one option** and may shift if real dependencies block it. Keeping full scope requires negotiating dates or genuinely available capacity. Never use a 7 person-day gap to skip mandatory tests.

## 17. Checklist When Facing Change

### Before Changing the Plan

- [ ] Concrete signal and evidence source exist, distinguishing facts from inference.
- [ ] Checked whether an incident, safety rule, or mandatory obligation needs immediate action.
- [ ] Preserved goals, projected scope, forecasts, and commitments are clearly separated.
- [ ] Genuinely available resources and bottlenecked skills/dependencies are known.
- [ ] Impact assessed across value, capacity, time, risk, and quality.
- [ ] At least one scope-reduction/slicing option and one forecast/solution option exist.

### When Deciding and Executing

- [ ] Accountable decision-makers reviewed evidence and trade-offs.
- [ ] Explicitly identified what defers, shrinks, or drops when new priorities enter.
- [ ] Updated Product Backlog, Sprint Backlog/workflow, dependencies, and forecasts where the team works.
- [ ] Stakeholders understand decisions made, remaining uncertainty, and next review checkpoints.
- [ ] Definition of Done, safety, security, and correctness are not sacrificed for dates.
- [ ] Items are sliced small enough to verify value without bloating WIP.
- [ ] Outcome, quality, and workflow metrics are set up to learn post-delivery.

## 18. Core Takeaways

**Adjusting Agile plans is not polishing schedules to look neat.** It means feeding new facts into decisions: when **scope** shifts, re-examine value and slice smaller; when **resources** shift, check real skills/capacity and bottlenecks; when **assumptions** fail, test the riskiest piece and update solutions. Those changes must appear in backlogs, forecasts, and stakeholder updates.

An adaptable team **never promises everything stays unchanged regardless of reality**; instead it explains what is worth keeping, what can be negotiated, what stays uncertain, and what signals trigger the next decision. Scrum provides inspection cadences and goals, Kanban exposes workflow and WIP, and XP lowers change costs through engineering quality. Combining them appropriately lets teams deliver software incrementally, usefully, and reliably.

### Foundational References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — valuing responding to change over following a plan.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — welcoming changing requirements, frequent delivery, and sustainable pace.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Product Goal, Sprint Goal, Sprint Backlog, Scrum Team accountabilities, scope adaptation, and Sprint cancellation.
- [The Kanban Guide](https://kanbanguides.org/) — workflow, WIP, and flow metrics.
- [DORA](https://dora.dev/) — research on software delivery performance and operational stability.
