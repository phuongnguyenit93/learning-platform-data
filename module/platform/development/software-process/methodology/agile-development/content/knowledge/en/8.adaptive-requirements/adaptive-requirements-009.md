# Addressing Unverified Assumptions with Timeboxed Exploration

> **Chapter:** Adaptive Requirements  
> **Module:** AGILE_DEVELOPMENT — adaptive software development through early feedback, incremental product delivery, and continuous improvement; combining user stories, backlogs, Scrum, Kanban, XP, and flow metrics to pick an appropriate way of working.

When clarifying requirements, teams regularly hear confident statements: “Users will love phone-number login,” “The partner API handles a thousand concurrent requests,” “Switching to a new database will fix performance,” “We can finish this feature in one Sprint.” Some statements are evidenced facts; others are still **assumptions**. Turning an unverified major assumption into a commitment on scope, architecture, or delivery date risks discovering the mistake only when fixes are prohibitively expensive.

Agile encourages **early learning to cut risk for the next decision**. One practical approach is **timeboxed exploration** (often called a *spike* in software development): dedicating an agreed window of time and capacity to answer **one specific question**, gather just enough evidence, and then decide whether to proceed, pivot, test further, or stop.

A spike’s purpose is not “research until we know everything.” Its value lies in **reducing uncertainty that significantly impacts a decision**, at reasonable cost. Outputs might be a technical choice, a disproved hypothesis, a prototype, sharper acceptance criteria, or a decision not to invest in a feature yet.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **facts, assumptions, hypotheses, risks, evidence, and decisions** in software requirements.
2. Identify which assumptions warrant early exploration based on uncertainty and consequences if wrong.
3. Frame a timeboxed exploration with a question, scope, timebox, method, collaborators, stop criteria, and verifiable output.
4. Pick suitable methods: interviews, observation, prototype testing, technical spikes, integration experiments, performance benchmarks, or data checks.
5. Turn exploration results into decisions on user stories, the Product Backlog, design, and incremental delivery plans.
6. Avoid using spikes to stall decisions, dodge testing, or disguise building an ill-defined feature.

## 2. Why Adaptive Requirements Need Assumption Management

A requirement typically blends several layers at once:

- **Need:** Which task is the user trying to finish or problem trying to avoid?
- **Proposed solution:** The feature or design stakeholders currently picture.
- **Assumption:** What the team believes is true without sufficient evidence yet.
- **Constraint:** Mandatory limits such as security, legal, contracts, cost, or operability.
- **Success criteria:** Signals showing the solution genuinely improves outcomes.

For instance, a request saying “Add a chatbot to reduce support tickets” contains:

| Component | Phrasing |
| --- | --- |
| Need | Users need accurate answers faster. |
| Proposed solution | Automated chatbot. |
| Value assumption | Most questions can be answered via automated chat. |
| Technical assumption | Lookup system returns accurate enough results and operates safely. |
| Constraint | Never expose personal data; know when to escalate to human agents. |
| Success signal | Users resolve issues and support handling time drops without losing quality. |

Starting with “build a chatbot in four weeks” turns **an unverified solution** into a delivery plan. A timeboxed exploration might reveal that most inquiries simply check order status, and a self-serve status page delivers value faster. That **eliminates unneeded work** through evidence, true to Agile principles.

### 2.1. Five Key Concepts to Distinguish

| Concept | Characteristics | Scheduling Product Example |
| --- | --- | --- |
| **Recorded fact** | Observation or data with specific source and scope; measurement quality still needs scrutiny. | In recorded session logs, 38/100 attempts abandoned at the time-picker step. |
| **Assumption** | Something treated as true for planning without sufficient validation. | Users abandon because the time-picker UI is too confusing. |
| **Testable hypothesis** | Conditional statement, observable prediction, and falsifiable. | If open slots appear earlier, booking completion will rise in the target segment. |
| **Risk** | Possibility that an event or wrong assumption causes adverse harm. | Displaying stale slot availability lets customers double-book and lose trust. |
| **Decision** | Choice made given current evidence and boundaries. | Test the new UI on a small cohort while keeping server-side anti-duplication. |

Numbers like “38/100” here **illustrate data notation**, not findings from real research. Samples can be tiny or biased; drop-off counts alone never prove **root cause**. Exploration questions should target the exact gap between what was observed and what remains unknown.

### 2.2. Four Common Assumption Categories

| Assumption Category | Question | Typical Evidence-Gathering Methods |
| --- | --- | --- |
| **Value / desirability** | Do users face this problem and want it solved enough to change behavior? | Observation, past-behavior interviews, usage analytics, value-proposition tests. |
| **Usability** | Can target users understand and finish the task? | Prototype task testing, friction observation, accessibility checks. |
| **Technical feasibility** | Can the system, APIs, and team build it within constraints? | Integration spikes, proof of concept, controlled benchmarks, API contract checks. |
| **Business/operational viability** | Does the solution fit cost, obligations, operations, and business model? | Cost analysis, legal/security consult, support workflow trial, SLA review. |

These four overlap. A feature might delight users yet cost too much or violate privacy. Conversely, a working technical demo **never proves users want the feature**.

## 3. Not Every Assumption Needs a Spike

Exploration consumes capacity too, so use it only when **the value of new information outweighs the cost of gathering it**. A practical filter maps assumptions on two axes:

1. **Uncertainty level:** How confident is the team today? Is evidence strong, recent, representative, and tied to real context?
2. **Consequence if wrong:** How much value, time, data, or operability is lost? How hard and expensive is reversing it?

|  | Low Consequence If Wrong | High Consequence If Wrong |
| --- | --- | --- |
| **Low uncertainty** | Usually proceed and monitor outcomes. | Verify critical limits and quality bars; heavy research rarely needed. |
| **High uncertainty** | Test quickly in a small slice or learn safely post-release. | **Prime candidate for an early timeboxed spike** before committing to a large solution. |

**Example:** Picking copy for a secondary button is easily reversible and low-risk, testable via prototype or A/B check if appropriate. Switching transactional database technology, however, can be hard to reverse and threaten integrity; if migration and recovery remain unclear, a timeboxed technical spike is well worth it.

### 3.1. Questions Before Creating Exploration Work

- If this assumption fails, **which decision** changes?
- How severe is the damage, and is it **reversible**?
- Does evidence already exist in logs, customer data, API docs, or experienced teammates?
- Can it be **tested through a small valuable slice** instead of a standalone exploration item?
- Is there a faster, cheaper path: asking an expert, running one test, reading the API contract?
- Who holds authority to decide on the results, and when is the answer needed?

**Never create a spike merely because a story is unestimated.** If understanding is lacking, start with refinement: clarify business rules, slice smaller, find acceptance examples. A spike fits when **a concrete uncertainty affects solution design or risk** that ordinary conversation cannot resolve.

### 3.2. Focus on “Valuable Uncertainty Reduction”

Absolute certainty before coding is impossible. A spike still succeeds even if its conclusion is “not enough evidence yet to pick option A,” provided it clarifies:

- What is known more firmly than before.
- What remains unknown and why.
- Which options are ruled out or look promising.
- The smallest next step to decide or verify.

If the question changes no decision at all, re-examine **why the exploration exists** before investing more time.

## 4. What a Spike / Timebox Is and Is Not

A **spike** is a scoped investigation, experiment, or trial designed to reduce uncertainty. In XP, *spike solution* originally meant building a tiny technical throwaway to learn before formal design and coding. More broadly across Agile, teams call demand discovery or risk checks *discovery tasks*, *experiments*, or *research tasks*. Names matter less than clear questions and endings.

A **timebox** is a time (and possibly effort or budget) cap agreed **before starting**. At the cap, the team stops to present learnings and decide: act on current findings, change method, fund a **newly approved** follow-up, or accept remaining risks.

| Work Type | Direct Goal | Minimum Output | Completion Criteria |
| --- | --- | --- | --- |
| **Value-delivering user story** | Deliver useful behavior to users | Increment meeting acceptance criteria and quality bars | Behavior integrated and verified per DoD |
| **Technical spike** | Answer a feasibility question or lower build risk | Test evidence, options, and limitations | Question answered enough to decide, or timebox ends with explicit findings/next steps |
| **Demand exploration** | Test problem, value, or usability assumptions | Observation notes, confidence level, conclusions | Enough evidence for next decision, or honest note of insufficiency |
| **Known-cause bug fix** | Restore expected behavior | Code change, tests, deploy/recovery | Defect criteria resolved; no need to label as spike |
| **Open-ended study** | Broaden general knowledge | Possibly notes or skills | Does not automatically belong in a delivery backlog without a decision it supports |

**Note on Scrum:** The Scrum Guide defines no mandatory event or artifact named “Spike.” A Scrum Team may include uncertainty-reducing work in the Product Backlog and Sprint plan if it helps reach goals. However, **a research report is not automatically a product Increment**; an Increment must meet the Definition of Done and form part of usable product value.

### 4.1. A Timebox Does Not Guarantee Finding the Answer

Setting a two-day timebox means spending at most two days **gathering relevant evidence**, not forcing reality to yield every answer in 48 hours. If partner data is required, note dependencies and fallbacks. When the cap expires amid remaining uncertainty, **report uncertainty honestly** rather than inventing answers to tick a box.

### 4.2. A Spike Never Means Building Almost Everything and Calling It Research

If an item titled “investigate how to build registration” spans three Sprints, produces nearly the whole UI and backend, yet lacks a clear question, stop rule, or conclusion, it is likely **misnamed implementation work**.

Prototype or spike code may **deliberately skip safeguards to test feasibility**, so it is rarely secure, tested, operable, or maintainable enough for production. To reuse it, evaluate and rebuild or harden it to full product quality standards before integration.

## 5. Writing a Timeboxed Spike Clearly Enough to Execute

A solid spike fits on one short page. Before starting, complete:

| Field | Questions to Answer |
| --- | --- |
| **Decision context** | Which item or choice is blocked by uncertainty? |
| **Assumption to test** | What does the team currently believe, and why? |
| **Core question** | What question, once answered, shifts the decision? |
| **In scope & out of scope** | Exactly which users, flows, APIs, or data are tested? What is excluded? |
| **Timebox & capacity** | How long, how many people, and when are results reviewed? |
| **Method & evidence** | What is tested, who is observed, what data is used, how is it recorded? |
| **Stop / exit criteria** | When do we know enough to decide? When do we halt if unhelpful or risky? |
| **Options under consideration** | Pick A, pick B, test more, change scope, or stop? |
| **Guardrails & constraints** | Which quality, privacy, cost, ops, or reliability limits must hold? |
| **Accountable roles** | Who runs it, who supports, and who decides on results? |
| **Deliverable** | Evidence summary, demo, decision, backlog updates, or next experiment. |

### 5.1. Example “Spike Brief” for API Integration

Suppose the team is preparing to integrate a partner booking API and does not know whether it supports **duplicate-booking prevention** on retries.

~~~yaml
title: "Spike: Does partner API prevent duplicate bookings on retry?"
decision_blocked: "Choose design ensuring each valid booking request creates at most one booking"
assumption: "Partner API supports idempotency keys or an equivalent mechanism"
question: "When sending the same request twice and after a network timeout, what does the API return?"
timebox: "Max 1 working day for 2 people; review results end of day"
in_scope:
  - "Read API contract and confirm with partner if needed"
  - "Test 3 scenarios: sequential retry, concurrent retry, timeout then retry"
out_of_scope:
  - "Building full production booking flow"
  - "Large-scale load testing"
evidence:
  - "Sanitized request/response logs"
  - "Scenario results, API version, and test environment details"
stop_when: "Sufficient evidence to pick a deduplication mechanism or timebox expires"
options: ["Use partner idempotency key", "Enforce middleware state control", "Switch integration pattern"]
decision_owner: "Engineering team within authority, consulting Product Owner if scope changes"
deliverable: "Option comparison table, remaining risks, and needed stories/tests"
~~~

Limits like “1 day,” “2 people,” and scenario counts are **illustrative only**, not rigid standards. Real timeboxes should fit decision value, deadlines, and dependencies. Finish early whenever sufficient evidence arrives.

### 5.2. Writing Narrow Enough Questions

| Too Broad, Hard to Finish | Specific, Explorable Within a Timebox |
| --- | --- |
| “Research all event-driven technologies.” | “In staging, does Option A preserve ordering for a single order across retries?” |
| “Do user research on the app.” | “Across 5–8 suitably recruited observation sessions, which steps stop target users from finishing booking?” |
| “Investigate system performance.” | “For query flow X and test dataset Y, how do p95 latency and resource usage compare across two options?” |
| “Design a new authorization system.” | “Do the two proposed permission models handle our three hardest current business scenarios?” |
| “Explore using AI.” | “Does the search service return access-compliant booking info against our defined test set?” |

Good spikes seek answers **good enough to pick the next step**. Phrases like “exhaustive study,” “find the optimal solution for all cases,” or “remove all doubt” signal an unbounded scope.

## 6. Process from Assumption to Decision

~~~mermaid
flowchart LR
    A["New requirement / signal"] --> B["Separate facts and assumptions"]
    B --> C{"High-impact and unclear assumption?"}
    C -->|No| D["Refine / build small slice and measure"]
    C -->|Yes| E["Write question, timebox, and method"]
    E --> F["Gather evidence safely"]
    F --> G["Assess confidence and limitations"]
    G --> H{"Enough basis to decide?"}
    H -->|Yes| I["Pick option, update backlog"]
    H -->|No| J["Log unknowns, weigh stopping / next spike"]
    J --> I
    D --> K["Deliver incremental value"]
    I --> K
    K --> L["Measure outcomes and keep learning"]
    L --> B
~~~

### Step 1 — Record the Problem and Unknowns

Separate request wording, desired outcomes, constraints, and assumptions. Ask: **Which decision is blocked?** If the team already knows enough to ship a safe slice and test directly, skip the spike.

### Step 2 — Prioritize High-Impact Assumptions

Weigh uncertainty and error consequences. Avoid researching merely out of curiosity or novelty. If assumptions touch data safety or legal duties, verify with authorized owners.

### Step 3 — Choose Method and Boundaries

Specify question, data, test options, timebox, participants, and stop points. For user interviews, define target user criteria and personal-data safeguards. For technical spikes, record environment, versions, data scale, and reproduction steps.

### Step 4 — Execute Exploration and Log Evidence

Separate **raw observations** from **interpretations**. A demo passing once is narrow evidence; a single error rarely proves an option impossible. Log test conditions, samples, limits, and potential confounders.

### Step 5 — Stop at the Timebox and Analyze

At the agreed cutoff, present:

- Which assumptions were supported, refuted, or remain unclear.
- Which evidence backs each finding, and where it is strong or weak.
- Recommended options and core trade-offs.
- Remaining risks and conditions to verify during delivery.
- Whether further exploration is warranted; if so, state the **new question and added cost**.

Never automatically extend until a “pretty” answer appears. Extending a timebox is a **fresh investment decision**.

### Step 6 — Use Results to Update Backlog and Action

Exploration succeeds only when it moves real work: reordering the backlog, writing acceptance criteria, splitting stories, choosing designs, revising forecasts, dropping low-value paths, or launching a follow-up experiment. Never leave research docs gathering dust while delivery keeps building on old assumptions.

## 7. Choosing the Right Evidence-Gathering Method

| Question to Learn | Usually Useful Method | Evidence Produced | Limitations to Remember |
| --- | --- | --- | --- |
| What friction do users face? | Past-experience interviews, behavior observation, support analysis. | Friction stories, context, motivation. | Recall bias; small interview samples are not statistically representative. |
| Can users complete the flow? | Usability tests with prototype or slice. | Failed steps, confusion, UX fixes needed. | Measures test-setting behavior; does not prove long-term retention. |
| Does the change improve outcomes? | Limited rollout, before/after tracking, controlled trials where feasible. | Outcome and stability signals. | Before/after invites noise; A/B tests need proper sample sizing and criteria. |
| Does the API support business rules? | Contract reading, vendor Q&A, integration prototype. | Payloads, limits, errors, workarounds. | Sandboxes often differ from production load and config. |
| Does the design meet latency targets? | Controlled benchmarks / load tests. | Latency, resource usage, bottlenecks under test setup. | Depends heavily on data shape, config, traffic mix, sample size. |
| Does the option meet security/compliance? | Threat modeling, policy review, expert consult, targeted tests. | Risk list, requirements, required controls. | Working prototypes never prove safety or legality. |
| Where does workflow stall? | Map workflow, inspect WIP/cycle time, team interviews. | Bottlenecks and flow-improvement hypotheses. | Metric shifts can stem from item sizes or intake mix. |

### 7.1. Never Use One Evidence Type to Answer a Different Question

- “Users **say** they’ll use it” does not prove real adoption under live costs and friction.
- “The prototype **runs**” does not prove stability under real load.
- “Conversion rose two days post-launch” does not prove the launch caused it.
- “No bugs found in ten manual checks” does not mean zero defects.
- “An expert thinks it’s fine” is valuable input, yet still needs context checks.

Method and evidence depth must match the **intended decision**. For hard-to-reverse, high-stakes choices, a slick demo falls short.

### 7.2. Conduct Exploration Safely and Ethically

Never dump real personal user data carelessly into prototypes, logs, or third-party tools. Obtain proper consent when observing users, collect only needed data, and minimize identifiers. For security testing, stick strictly to authorized environments and permissions. Fast exploration never lowers user-protection duties.

## 8. Two Spike Examples with Clear Stop Criteria

### 8.1. Technical Spike: Preventing Duplicate Bookings on Flaky Networks

**Context:** A booking system calls a partner API to reserve slots. The API can time out after persisting data. If the user clicks retry, the system risks creating two bookings.

**Unverified assumption:** The API supports idempotency keys or status queries to detect prior success.

**Blocked decision:** How to design retries and recovery on connection drops.

**Illustrative timebox:** One working day, covering contract review and sandbox test cases with dummy data.

| Test | Data to Record | Interpretation |
| --- | --- | --- |
| Send same request twice sequentially. | Responses, booking IDs, resulting data state. | Whether simple retries produce duplicates. |
| Send two requests near-simultaneously. | Timestamps, request IDs, booking counts, errors. | Whether deduplication protects against concurrency. |
| Simulate timeout then retry. | First-call backend state, retry response, final count. | Whether post-timeout status polling is required. |
| Reuse same key with altered payload. | Error code or API behavior. | Idempotency key validation rules and error handling. |

**Stop criteria:** Enough evidence gathered to pick a mechanism and write key test requirements, or timebox ends with unknowns explicitly listed. If sandbox differs from production, document limits and pre-release checks.

**Sample output (hypothetical):**

> “API accepts idempotency keys and sandbox tests created zero duplicates on sequential retries. Insufficient evidence on concurrent load and edge timeouts. Recommend per-action client keys, storing request state in middleware, adding concurrency tests, and monitoring limited rollout.”

This conclusion is valuable **even with remaining uncertainty**: the team knows a workable design, added tests, and residual risks. Never claim “the API is proven always safe” from a handful of trials.

**Post-spike backlog:** User story “book one valid slot without duplicates on retry”; acceptance criteria for retry/timeout; error observability work; if heavy load testing is needed, open a separate scoped spike.

### 8.2. Demand Exploration: Why Do Users Abandon the Booking Flow?

**Context:** Analytics show high abandonment at mobile time selection.

**Assumption:** Users abandon because the slot list is too long; the team considers building complex location filters.

**Blocked decision:** Should we build filters, simplify the screen, or reorder steps?

**Illustrative timebox:** Two days to prepare scripts, observe an appropriately recruited group of target users, and synthesize findings. Participant count varies by question, user diversity, and capacity; **never treat tiny samples as statistically representative**.

**Method:**

1. Recruit participants matching real user context; obtain proper consent.
2. Assign a realistic task: “Book a consultation slot fitting your schedule.”
3. Observe actions and spontaneous questions, avoiding leading hints.
4. Note pauses, confusion, and stated reasons; cross-check against product analytics.
5. Sketch two small alternatives for quick re-testing, avoiding simple “do you like it?” polling.

**Illustrative outcome:** Users did not struggle with too many times; they doubted whether listed slots were genuinely open and missed the confirmation button. The team decides to **defer filters** and test clearer availability badges and confirmation states.

**Stop criteria:** Qualitative evidence suffices to identify top friction and pick the next test, or timebox expires. State findings strictly as “in observed sessions, we noticed…” rather than extrapolating exact percentages across all users without representative measurement.

**Post-spike backlog:** One or two user stories on availability indicators and confirmation clarity; plan to track completion rate, error count, and duplicate rate during limited rollout.

### 8.3. Why Not Research Everything Before Shipping?

The team may still not know whether users need in-app booking cancellation. If core booking is safe and deliverable, shipping that slice first lets real usage inform cancellation priorities. **Discovery and delivery run in parallel**, targeting the sharpest risks for the decision right ahead.

## 9. Turning Evidence into Requirements and Product Backlog Updates

Exploration yields value when it shifts one or more of the following:

- **Product Goal / outcomes:** Should priority problems or value hypotheses adjust?
- **Product Backlog order:** What comes first, drops off, or gets tested next?
- **User stories:** Did roles, needs, or benefits shift? Should slices shrink?
- **Acceptance criteria:** Which boundary cases, errors, permissions, or limits need writing down?
- **Design and risks:** Which architecture, tests, monitoring, or recovery plans are needed?
- **Plans and forecasts:** Which estimates proved off, which dependencies surfaced, and who needs updating?

### 9.1. Example from Spike to User Story

**Before exploration:**

> “As a customer, I want to book via mobile so I don’t have to call support.”

This story leaves retry behavior and slot status ambiguous.

**After technical and demand exploration:**

> “As a customer booking on mobile, I want to see genuinely available slots and receive clear confirmation after one submit, so I know my appointment is recorded without submitting repeatedly.”

**Example acceptance criteria:**

~~~gherkin
Feature: Booking and outcome feedback

  Scenario: Valid and available time slot
    Given the customer views an available time slot
    When the customer submits a valid booking request
    Then the system creates one appointment
    And the customer sees confirmation with the booking ID

  Scenario: Customer retries same request after network timeout
    Given the initial request was already recorded by the system
    When the customer retries the same request per designed flow
    Then the system does not create a second appointment
    And the customer receives an understandable final outcome

  Scenario: Slot is no longer available
    Given the slot was already booked by another customer
    When the customer attempts to confirm that slot
    Then the system creates no duplicate booking
    And the customer is guided to choose another slot
~~~

These criteria are examples; real timeouts, ID viewing permissions, concurrency, time zones, data protection, and undetermined outcomes still need clarification. A spike reveals **what to ask and verify**, without replacing detailed design or production testing.

### 9.2. An Exploration Outcome Can Be “Do Not Build”

If trials show a proposed feature fails to solve a meaningful need or carries ops costs outweighing benefits, the Product Owner may decide not to prioritize it. That is a valuable win: avoiding building, shipping, and maintaining low-value software. Log the rationale and conditions that could reopen the decision later.

### 9.3. Recording Concise, Traceable Results

Post-spike summary template:

~~~text
ID / Topic            : SPIKE-17 — Verify duplicate-booking prevention
Decision supported    : Pick retry mechanism when partner API times out
Timebox used          : 1 day
Initial assumption    : API supports idempotency keys
Method                : API contract + 4 sandbox test scenarios
Evidenced observations: ...
Test limitations      : Sandbox, low load, not full production mirror
Conclusions           : Supported / refuted / insufficient evidence per assumption
Recommended option    : ...
Remaining risks       : ...
Decision owner        : ...
Backlog updates       : Story A, test B, drop option C
Review trigger        : Upon partner confirmation or rollout metrics
~~~

Keep sources and reproduction notes clear enough for peers to audit the reasoning. Never turn every spike into dozens of pages when a crisp decision table and demo suffice.

## 10. Organizing Exploration Across Scrum, Kanban, and XP

### 10.1. Scrum: Exploration Serving Goals and Increments

In Scrum, the Product Backlog is an ordered list clarified as understanding grows. The Product Owner is accountable for maximizing value and effective backlog management; Developers plan execution toward the Sprint Goal. Exploration work belongs in the Product Backlog or Sprint Backlog when it **reduces uncertainty needed to achieve goals**.

Examples:

- In **refinement**, the team spots uncertainty over API reservation support and defines a short spike to unblock design.
- In **Sprint Planning**, the Scrum Team checks whether the spike serves the Sprint Goal; if needed, Developers include it in the plan.
- During the Sprint, the team executes the spike, shares findings with the Product Owner, and adjusts plans on new evidence without cutting quality.
- In **Sprint Review**, the team discusses the Increment, shifting context, and learnings with stakeholders to adapt the backlog.
- In **Retrospective**, the team inspects whether exploration drags out, blocks on external dependencies, or creates queues, and tries improvements.

**Key distinction:** Scrum defines no formal artifact named “spike” and does not require every spike to emit an Increment. Without software meeting Definition of Done, research notes must never be presented as a Done feature. Depending on goals, discovery may happen outside or alongside delivery; always keep consumed capacity transparent.

### 10.2. Kanban: Visualizing Discovery and Limiting WIP

Teams running flow-based systems can visualize exploration cards alongside other work using explicit policies:

~~~text
Idea / Assumption -> Needs Exploration -> Exploring [WIP: 1] -> Decision -> Ready for Delivery
                                                |                    |
                                            Blocked?         Evidence / Risks?
~~~

A WIP limit of “1” is illustrative, not a universal rule. If everyone starts multiple spikes without finishing them, research queues pile up just like coding queues. Kanban helps:

- Set explicit policies for when an assumption enters exploration.
- Cap concurrent explorations to protect finishing rate.
- Expose blockers like “awaiting partner confirmation” rather than letting tasks linger silently.
- Track **cycle time** from start to finish of exploration per agreed boundaries.
- Track how many explorations drive concrete decisions rather than counting report pages.

A spike ending in a decision **not to build** is a risk-reduction success, not a throughput failure.

### 10.3. XP: Small Technical Spikes for Learning and Quality

In Extreme Programming, spike solutions test technical risks in the smallest possible way. Other XP practices convert knowledge into delivery:

- **Test-driven development (TDD):** turn newly learned behaviors into tests before formal build.
- **Continuous integration:** integrate frequently, catching incompatibilities and regressions early.
- **Pair programming:** co-observe experiments and spread design understanding.
- **Refactoring:** keep structure adaptable as assumptions are validated.
- **Simple design:** avoid building speculative architecture for imaginary needs just because a spike could not erase every uncertainty.

**Spike code can be throwaway code.** Until it passes product testing, security, quality, licensing, and operational bars, never copy it straight into production merely because “it worked once.”

## 11. Sizing, Timeboxes, and Metrics to Watch

A timebox should stay short enough to revisit decisions promptly while leaving room for a meaningful test. There is no “standard two-day spike” or “max eight story points.” Bounds depend on risk, method, data access, and answer value.

### 11.1. Distinguishing Exploration Metrics from Delivery Metrics

| What to Understand | Metric or Signal | How to Use It |
| --- | --- | --- |
| Does exploration drive decisions? | Share of items ending in clear conclusions/actions; decisions reflected in backlog. | Track whether outputs get used rather than just written. |
| Where are bottlenecks? | Wait times on experts/partners, WIP, spike cycle time. | Spot dependencies and streamline evidence gathering. |
| Is forecasting improving? | Major unknowns caught pre-commitment; rework rate from wrong assumptions. | Watch trends across cases; avoid attributing everything to one spike. |
| Does the product deliver value? | Task completion, feature adoption, customer feedback. | Validate post-delivery; never infer from spike memos. |
| Is quality protected? | Regressions, error rates, latency, incidents, recovery time. | Act as guardrails when testing novel approaches. |

**Never optimize for completed spike counts.** Rewarding teams for research memo volume spawns trivial questions that affect no decisions. Punishing teams when hypotheses get disproved incentivizes hiding bad news.

### 11.2. When to Stop or Extend?

A spike can finish early once enough evidence is gathered. At the timebox boundary, pick one outcome:

1. **Decide with current evidence:** choose an option and build with controls.
2. **Refute assumption and pivot:** drop or reorder backlog items to prevent wasted investment.
3. **Insufficient evidence yet acceptable risk:** ship a smaller slice, monitor closely, adapt on live signals.
4. **Insufficient evidence and high risk:** hold big commitments; expose dependencies and propose a follow-up with a fresh question and timebox.
5. **No longer worth exploring:** close item, log reason, and note conditions to reopen.

Extensions are never automatic; prioritization owners must weigh the opportunity cost of delaying other value.

## 12. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| “Research tech X” without a decision question. | Unclear when it is finished. | State the blocked decision, assumption, and testable question. |
| Setting a timebox yet keeping it running past deadline. | Exploration cost spirals, backlog stalls. | Stop, synthesize evidence, decide whether to fund a fresh timebox. |
| Treating a working demo as proof of production safety. | Security, load, data, or ops flaws surface late. | State environment limits, evidence gaps, tests, and rollout controls. |
| Claiming market-wide percentages from tiny interview samples. | Decisions overreach actual data. | Use qualitative sessions to spot issues; use proper metrics to size impact. |
| Investigating every risk before delivering anything small. | Slow real-world learning and delayed value. | Tackle high-impact assumptions first; deliver safe slices for continuous learning. |
| Writing conclusions while leaving the backlog unchanged. | Exploration yields zero decision impact. | Close with decisions, action items, and accountable owners. |
| Turning every hard-to-estimate task into a spike. | Masks poor refinement and weak story slicing. | Clarify requirements first; use spikes for concrete unknowns unsolvable via talk. |
| Promoting prototype code straight to production. | Imports missing tests, security, and maintainability. | Reassess, rebuild, or harden per DoD and system standards. |
| Confusing facts with hypotheses. | Team cherry-picks data to “prove” preconceived beliefs. | Record sources, test setup, alternative hypotheses, and disconfirming evidence. |
| Counting spike story points as delivered user value. | Progress reports conflate research with Increments. | Separate learning outputs from product Increments; highlight remaining risks. |

## 13. Practice Scenarios

### Scenario A — Choosing a New Database

A team wants to migrate all order data to another DBMS because someone claims “it will be faster.” No benchmarks exist yet on typical queries and data; migration is hard to reverse.

**Questions:**

1. Which assumptions need separating from known facts?
2. Which decision is blocked, and what is the cost if wrong?
3. What tests belong in a timeboxed spike?
4. What conclusion justifies piloting a small component rather than migrating everything?

**Suggested direction:** Identify actual slow queries, measure baseline and targets; test on safely anonymized representative data under comparable configs; check ops, migration, compatibility, and rollback costs. Conclusions should cover latency, resources, test bounds, unknowns, and a limited trial before full switch.

### Scenario B — Asked to “Add AI to the Product”

A stakeholder wants AI added to support to cut staffing, without yet knowing top recurring questions or acceptable accuracy.

**Questions:**

1. What are the value, technical, and operational assumptions?
2. What exploration should run before integrating a model?
3. How must data and privacy be safeguarded?
4. Is concluding “a lookup page beats a chatbot” a failure?

**Suggested direction:** Review recurring support topics and user needs, then benchmark a simple approach alongside an AI approach on an authorized evaluation set. Assess answer quality, escalation paths when uncertain, cost, and privacy risks. Choosing not to use AI when it adds no superior value is a positive result.

### Scenario C — Timebox Expires Before Partner Replies

A team spent two days checking API quotas, yet the partner still has not replied. One teammate suggests extending indefinitely; another suggests mocking unlimited quotas.

**Questions:**

1. What has evidence, and what does not?
2. Which choices are valid at the end of the timebox?
3. When can fallback designs proceed, and when must commitments pause?

**Suggested direction:** End the timebox and log the unresolved dependency. You can prototype load-shedding, request throttling, or fallbacks, yet never infer real quotas from a mock. Update backlog risks, assign partner follow-up, and decide whether to fund more investigation based on failure impact.

### Group Exercise — Writing a Spike Brief

Pick an ambiguous requirement in your own project and fill in:

| Question | Answer |
| --- | --- |
| What decision is currently blocked? | ... |
| Which assumption lacks enough evidence? | ... |
| If wrong, what are the impact and reversibility? | ... |
| Smallest testable question? | ... |
| Method, data source, and participants needed? | ... |
| Timebox and scope bounds? | ... |
| Stop criteria and triggers for follow-up? | ... |
| Which decisions could each outcome drive? | ... |
| How must user stories, backlog, or tests change? | ... |

Review the brief with the Product Owner, Developers, domain experts, or relevant specialists. If peers cannot explain **what decision this spike unlocks**, rewrite it before starting.

## 14. Pre- and Post-Exploration Checklist

### Before Starting

- [ ] Assumptions separated from evidenced facts.
- [ ] A concrete decision is tied to the assumption.
- [ ] Uncertainty and error consequences justify exploration investment.
- [ ] Narrow question, clear scope, owner, and timebox defined.
- [ ] Method matches the category of assumption being tested.
- [ ] Stop criteria, reporting rules for insufficient evidence, and safety bounds set.
- [ ] Decision maker for post-result action identified.

### Upon Finishing

- [ ] Stopped and presented findings at timebox end, even if incomplete.
- [ ] Observations, interpretations, test setup, and evidence limits separated clearly.
- [ ] Options compared on value, cost, risk, and reversibility.
- [ ] Clear decision or explicitly scoped next learning step recorded.
- [ ] User stories, backlog, acceptance criteria, tests, or plans updated.
- [ ] Prototypes failing DoD are not treated as production Increments.
- [ ] Post-delivery signals identified to confirm choices in real usage.

## 15. Core Takeaways

Adaptive requirements begin by **admitting what the team does not yet know**. Timeboxed spikes are a lean way to test vital assumptions before heavy commitments. A good spike has **a decision to support, a narrow question, an appropriate method, clear limits, sourced evidence, and actionable conclusions**.

In Scrum, exploration clarifies the Product Backlog and Increment plans; in Kanban, it stays visible within flow and WIP limits; in XP, technical spikes test risks ahead of sustainable implementation. Regardless of workflow, **the ultimate value of exploration lies in better decisions and safely delivered useful software**, never in research hours logged or memos filed.

### Further Reading

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — valuing feedback, working software, and responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — frequent delivery, welcoming change, technical excellence, and simplicity.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Product Backlog, Sprint Goal, Increment, Definition of Done, and empiricism.
- [The Kanban Guide](https://kanbanguides.org/) — managing workflow, WIP, and flow metrics.
- [Agile Alliance: Spike](https://agilealliance.org/glossary/spike/) — reference for the spike concept in Agile practice.
