# Designing Experiments to Validate the Right Approach for Your Team

> **Chapter:** Approach Selection  
> **Module:** **AGILE_DEVELOPMENT** — understand Agile values and principles in adaptive software development via early feedback, incremental product delivery, and continuous improvement; practice user stories, backlogs, Scrum, Kanban, XP, and workflow measurement to select the right coordination mix.

A team building a consultation-booking platform wants to "do Agile better." Someone proposes adopting **Scrum** so the team focuses on goals and meets users regularly. Someone else prefers **Kanban** because support requests and production bugs arrive nonstop, repeatedly disrupting Sprints. A Developer wants **TDD and Continuous Integration** in the spirit of **Extreme Programming (XP)** because regression testing takes days. Management wants to pick one "standard" framework right away and roll it out across every team.

Yet **a method's name is not evidence that it fits**. If the biggest bottleneck is that the team itself does not know product value ordering, setting a WIP limit alone may fall short. If the bottleneck is late-caught integration bugs, prettier Sprint Reviews will not conjure automated tests into existence. If the team fights daily outages, forcing every request into Sprints may create more exceptions than learning.

A responsible way to choose is treating a method as **a set of testable hypotheses**: in this context, changing planning, workflow, feedback, or engineering is likely to improve which outcomes? Where can we test it, **for how long, with what evidence, and which risks must never be traded away**?

**Central message:** Do not ask first "is Scrum or Kanban better?" Ask **"What constraint currently limits our team from creating value, which intervention has a plausible mechanism to ease that constraint, and what evidence will make us keep or change our approach?"**

Examples and figures in this lesson are **hypothetical for learning experiment design**, not field surveys or guaranteed formulas.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **improvement goals, current problems, causal hypotheses, methods, and concrete practices**.
2. Describe conditions making **Scrum, Kanban, XP, or a mix of practices** worth testing without claiming universal fixes.
3. Establish a **baseline** for user outcomes, flow, quality, learning speed, and sustainable pace before switching methods.
4. Write a **falsifiable hypothesis** around a concrete mechanism such as Sprint Goals, WIP limits, regular reviews, CI, or TDD.
5. Design a **bounded experiment** specifying work types, participants, duration, exposure, what stays fixed, stop criteria, and decision authority.
6. Select **primary metrics, whole-system metrics, guardrails, and qualitative data**, avoiding optimizing velocity or ticket counts in isolation.
7. Recognize factors distorting conclusions: **small samples, seasonality, heterogeneous work, selection bias, changing multiple variables, and team-capability differences**.
8. Use **Plan–Do–Study–Act (PDSA)** to examine results, revise hypotheses, and keep, expand, or stop trial methods.
9. Practice designing a deployable pilot for a product team, an interruption-heavy ops team, or a team struggling with technical quality.

## 2. Why Choosing Methods by Habit Fails Easily

### 2.1. A Framework Is Not the Goal

| Inadequate Problem Framing | Outcome Question That Actually Matters |
|---|---|
| "We must run two-week Scrum." | Do we need a cadence to focus on goals, build Increments, and inspect with stakeholders? |
| "We must drop Sprints for Kanban." | Is workflow continuous, interruption-heavy, and hard to forecast? Will WIP limits cut waiting? |
| "We need full-time pair programming." | Which bugs, slow reviews, or knowledge bottlenecks can targeted pairing improve? |
| "Other teams deploy daily so we must too." | Do we have tests, rollback/reconciliation, and reliability safe enough to ship small often? |
| "Pick whichever method gives highest velocity." | Do users receive value faster without hurting quality or sustainable pace? |

**Practices help only when tied to a mechanism and a real problem.** Sprint Planning cannot replace Product Owner authority; a Kanban board does not lower WIP on its own; writing lots of unit tests does not prove safe integration.

### 2.2. Do Not Treat Selection as a Work-Style Popularity Vote

One team prefers Sprint Goal clarity; another prefers pulling work when free. Those preferences **matter** because feasibility and buy-in shape whether a practice actually gets followed. Yet weigh them against:

- Work types and arrival rates.
- Volatility, urgent requests, and cost of delay.
- User/customer value and feedback loop length.
- Technical, testing, integration, and release capability.
- Cross-team dependencies and product ordering authority.
- Forecasting needs and short-term goal stability.
- Quality, data, legal, and operational obligations.

**Majority preference never proves causality.** A popular way of working that raises production bugs or hides blocked time must still be revisited.

### 2.3. Separate Choices Across Three Layers

1. **Goals and principles:** speed early feedback, ship small, collaborate, protect quality, continuously improve. This is Agile direction.
2. **Coordination framework:** Scrum for inspect/adapt via events and commitments; Kanban for managing flow; or another suitable workflow.
3. **Execution engineering:** TDD, CI, refactoring, pairing, contract tests, feature toggles, and safe releasing.

Teams can run **Scrum alongside Kanban/XP practices**. You do not have to pick strictly one label. Still, when calling an approach **Scrum**, understand and apply Scrum's core elements per the Scrum Guide; dropping key roles, events, or commitments while claiming "standard Scrum" misleads everyone.

### 2.4. Not Picking a Framework Immediately Is Also a Testable Choice

A newly formed team with unclassified work and missing flow data can start by:

- Defining work and a Product Goal.
- Making work items visible end-to-end.
- Gathering a baseline over a sensible window.
- Setting baseline tests and minimum quality conditions.
- Interviewing users/stakeholders to understand value.

Then test one intervention likely to make a difference. **Not indefinite delay**—simply clarifying the question before imposing an entire ritual suite.

## 3. Read Team Context Before Picking a Hypothesis

### 3.1. Six Context Dimensions

| Dimension | What to Observe | Plausible Experiment Direction |
|---|---|---|
| **Demand traits** | Arrives in batches or continuously? Many urgent asks? | Sprint Goal/cadence for focus; Kanban flow for continuous arrivals and flexible priority. |
| **Value clarity** | Clear Product Goal and ordered backlog? Stakeholders give feedback? | Strengthen collaboration, refinement, Reviews, discovery before optimizing speed. |
| **Flow bottlenecks** | Work stalling in review/test/deploy? High WIP? | Transparent workflow, WIP limits, explicit policies, blocker handling. |
| **Technical quality** | Regressions, late integration, unstable builds? | TDD, CI, refactoring, pairing/contract tests, smaller changes. |
| **Dependencies & authority** | Must approve every change? One person holds knowledge? | Clarify decision rights, API contracts, cross-functional skills, unblocking paths. |
| **Risk level** | Transactional systems, sensitive data, hard-to-reverse releases? | DoD/test/monitoring safeguards and bounded changes; never test by dropping controls. |

**No column equals a rigid rule "if X then mandate Y."** These indicators seed testable hypotheses.

### 3.2. Pick a Clear Enough Work Unit

Before comparing approaches, separate:

- **Feature/user story:** capability gained by users or systems.
- **Bug:** broken existing behavior, potentially urgent if severe.
- **Discovery/spike:** work reducing uncertainty; outputs evidence/decisions.
- **Technical debt / technical improvement:** work enabling faster or safer edits.
- **Operations/support:** continuous arrivals, often with SLAs and urgency.

If you merely count tickets, a two-day spike and a three-month epic each count as **one item**, distorting throughput and cycle time. Classify items or narrow measurement scope.

### 3.3. Contrast Two Different Work Streams

**Product feature team:** typically has a Product Goal, needs stakeholder inspection, and coordinates multiple slices before release. Can trial Sprint Goals/Reviews for focus and feedback.

**Response/platform team:** faces unpredictable arrivals with varying severity and response policies. Can trial flow visualization and WIP limits paired with explicit incident policies; cannot wait for Sprint end during severe production outages.

**Both still require technical quality.** Nor does this ban ops teams from Scrum or feature teams from Kanban.

### 3.4. Context Changes Over Time

A team initially building an MVP may need tight product-feedback loops; as customer volume grows and support/incidents rise, flow management may need adjustments. Conversely, a stabilizing ops team may invest in longer-horizon roadmap capabilities.

**Do not treat method selection as a permanent contract.** Set review points around **demand mix, outcomes, and risks**, avoiding weekly whiplash between frameworks.

## 4. What Is Actually Tested in Scrum, Kanban, and XP?

### 4.1. Scrum: Empiricism Framework with Accountabilities, Events, and Commitments

Per *The 2020 Scrum Guide*, Scrum is a lightweight framework helping teams generate value through adaptive solutions for complex problems. Core elements include:

- **Scrum Team:** Product Owner, Scrum Master, and Developers.
- **Scrum events:** Sprint containing Sprint Planning, Daily Scrum, Sprint Review, and Sprint Retrospective.
- **Scrum artifacts/commitments:** Product Backlog/Product Goal; Sprint Backlog/Sprint Goal; Increment/Definition of Done.
- **Sprint:** fixed length of one month or less; a new Sprint starts immediately after the previous one.
- **Increment:** must meet quality criteria per DoD; multiple Increments can be built and released within a Sprint.

To test Scrum fairly, teams must implement enough core elements to evaluate **transparency, inspection, and adaptation**. Adding only a Daily Scrum and claiming "we tried Scrum" is **insufficient**.

**Experiment question:** "Do a clear Sprint Goal and regular review/retro cadences help us finish value slices and learn from stakeholders sooner?"

### 4.2. Kanban: Flow Management Strategy, Not Just a Column Board

Kanban focuses on **defining and visualizing workflow, managing WIP, explicit policies, managing flow, and improving via feedback**. Core flow measures typically include:

- **WIP:** work items started yet not finished per workflow boundaries.
- **Throughput:** work items completed per time period.
- **Cycle time:** elapsed time from start to finish of completed items.
- **Work item age:** elapsed time an open item has sat in the workflow.
- **Service Level Expectation (SLE):** expected completion time with suitable percentile/conditions, usually derived from historical flow data.

**Experiment question:** "If we cap active work and prioritize finishing before starting new work, do wait times and predictability improve while keeping incident response and reliability intact?"

Kanban **does not require dropping Sprints**. A Scrum Team can adopt Kanban practices to improve flow, provided it does not mistake them for replacing Scrum's core elements.

### 4.3. XP: Testing Safe Software Changeability

Extreme Programming emphasizes engineering and collaboration practices preserving fast feedback, quality, and adaptability, such as:

- **Test-Driven Development (TDD)** where suitable.
- **Continuous Integration (CI)** and frequent automated checks.
- **Refactoring** to keep design editable.
- **Pair programming** and knowledge sharing.
- **Small releases** and frequent customer feedback.
- **Collective code ownership** within proper accountability bounds.

**Experiment question:** "If we apply TDD and early integration to an error-prone flow, do regressions and fix times drop without hurting sustainable value delivery?"

Do not treat all XP practices as **an all-or-nothing bundle required in week one**. To test an engineering practice, specify **what is being tested**, how it fits current habits, and testing/training standards.

### 4.4. Combining Practices: Pick Mechanisms, Not Brands

A team can:

1. Use **Scrum** for Product Goal, Sprint Goal, and inspect/adapt checkpoints.
2. Use **Kanban** to clarify workflow and control WIP, blockers, and cycle time.
3. Use **XP** to strengthen TDD, CI, and refactoring ability.

This is **intentional practice composition**—calling it "hybrid" does not resolve conflicts on its own. Explicitly state:

- Who decides value, ordering, and scope?
- When urgent work arrives, what are response and replanning policies?
- Which checkpoints and commitments apply?
- What Done/finish definitions and quality standards apply?
- When practices clash, what principle settles it?

Labels like **Scrumban** help communicate broadly, yet never replace a concrete specification of how the team actually operates.

## 5. Start from Outcomes to Improve, Not Frameworks to Promote

### 5.1. Measurable Problem Statement

Template:

> "Within [scope, timeframe], [work type/users] experience [symptom], leading to [impact], per [evidence source]. We suspect [mechanism], yet need to test before deciding to change ways of working."

Example:

> "Over the past four weeks, small booking-flow bug fixes waited longer in review/testing than in active work. Many work items stayed open while Developers kept starting new ones. We suspect high WIP contributes to long cycle times and want to test a pull policy inside a defined workflow."

**Better than** "Kanban will definitely make us faster": the problem statement does not presuppose the answer.

### 5.2. Separate Symptoms, Causes, and Interventions

| Element | Example |
|---|---|
| **Symptom** | Cycle time for a PBI type climbs; reviews wait days. |
| **Impact** | Customer feedback resolves late; repeat bugs pile up. |
| **Causal hypothesis** | Team starts too much at once; review/test lack intake capacity. |
| **Candidate intervention** | Cap WIP, review item age daily, prioritize finishing first. |
| **Prediction** | Waiting time and cycle time fall; throughput does not worsen markedly. |
| **Guardrails** | Never delay urgent incidents, lower DoD, or raise severe bugs. |

Problems usually have **multiple causes**. If WIP limits fail to improve flow, the culprit may be API dependencies, environment access, or oversized PBIs—not necessarily "Kanban fails everywhere."

### 5.3. Place User Outcomes Beside Team Outcomes

**Product outcome:** customers book/check appointments accurately with fewer support calls.

**Flow outcome:** team ships integrated slices faster and forecasts more reliably.

**Quality outcome:** no rise in double-bookings, outages, rollbacks, or data-permission leaks.

**Capability outcome:** Developers keep a sustainable pace, understand the Product Goal, and clear impediments within clear bounds.

An experiment making boards look tidy without improving **real value delivery** needs revisiting.

### 5.4. Target a Constraint Likely to Move the Needle

If users do not know what they need, low WIP will not fix **wrong demand**. If the team understands demand yet tests keep breaking, extra Sprint Reviews cannot replace test suites. If production constantly catches fire, pushing higher feature counts shifts cost onto support.

**Pick the intervention closest to the best-evidenced constraint.** When the constraint is unknown, a short **observation/discovery test** beats overhauling the entire framework.

## 6. Capture a Baseline Before Changing Anything

### 6.1. What Is the Baseline Comparing Against?

A baseline clearly captures current **outcomes, workflow, quality, and practices** pre-trial. Specify:

- **Time window:** e.g., four to six weeks, depending on item arrival rate.
- **Scope:** which team, work types, systems/flows?
- **Start/finish boundaries:** when does an item count as started/completed?
- **Unit:** ticket, user story, support request, user session?
- **Exclusions:** which items are excluded from apples-to-apples comparison, e.g., urgent outages?
- **Counts and distribution:** how many cases, long tails, blockers?
- **Data quality:** are board logs/timestamps complete and consistent?

### 6.2. Multi-Dimensional Baseline Table Example

Suppose a mixed feature-and-bug team isolates **non-critical bugs** over four weeks (hypothetical figures):

| Metric | Illustrative Baseline | Question to Verify |
|---|---:|---|
| Qualifying bugs completed | 24 items / 4 weeks | Do bugs share the same workflow boundaries and severity? |
| Throughput | 6 items/week | Any seasonality or wildly mismatched bug types? |
| Average WIP in measured stream | 18 items | Are many started items sitting idle? |
| Mean cycle time | 15 working days | What do the distribution and tail look like? |
| Max work item age at period end | 21 days | Where is that open item stuck? |
| Blocked by review/environment | 8 items in period | How long blocked, and what is the real cause? |
| Related severe incidents | 1 | What impact and recoverability? |
| Team feedback | "Hard to finish; constant context switching" | Grounded in real observation and multiple views? |

**Never infer from an average that every item takes exactly 15 days.** Inspect distributions, open work, and work-type differences.

### 6.3. Little's Law Is a Model, Not a KPI Target

In a **sufficiently stable workflow with shared boundaries**, the average relation is:

\[
\text{Average WIP}=\text{Average Throughput}\times\text{Average Time in System}
\]

With WIP 18 items and throughput 6 items/week, average time is roughly **3 weeks/item**, equal to **15 working days** at five working days per week if model conditions hold.

This checks **data consistency and queue relationships**; it does not prove setting WIP limit = 10 makes everything finish in one week. Variability, mixed work, and long-tail waits exist.

### 6.4. Do Not Count Only Done Items

A trial might raise throughput by closing easy tickets while **ten hard tickets rot longer in Blocked**. Track:

- **Work item age** and location of open items.
- Blocked rate/intensity and dependency types.
- Reopened/reworked items.
- Newly started items vs. finished items.
- Cycle time distribution of completed work.

Looking only at Done allows declaring victory while **unfinished work debt balloons**.

### 6.5. Baselines Can Be Qualitative When Quantitative Data Is Lacking

A new team without reliable ticket history can start by:

1. Observing several workdays and logging what interrupts people.
2. Interviewing Product Owner, Developers, support, and stakeholders.
3. Sketching rough workflows and wait points.
4. Defining clean data tracking right from trial start.
5. Stating openly that **no trustworthy quantitative baseline exists yet**, rather than fabricating numbers to compute improvement percentages.

**Never use missing data as an excuse to stall low-risk improvements**, yet stay cautious about certainty in conclusions.

## 7. Write Falsifiable Hypotheses

### 7.1. From Slogans to Testable Predictions

**Weak:** "Scrum increases productivity."  
**Better:** "If the team trials full Scrum across Sprints with a clear Product Goal/Backlog and stakeholder Reviews, the number of integrated, user-verified slices will rise without increasing regression bugs."

**Weak:** "Kanban fits random work."  
**Better:** "If operations defines a workflow and caps WIP for non-urgent requests, work item age and cycle time for those requests will fall while urgent incident SLAs remain intact."

**Weak:** "TDD cuts bugs."  
**Better:** "If the team applies TDD on an error-prone module and integrates tests continuously, regression bug frequency on qualifying changes will drop without worsening lead time or build reliability."

### 7.2. Hypothesis Template

> **If** [a concrete intervention] **is applied to** [a specific scope], **then** [primary outcome] **will change per** [testable prediction], **because** [hypothesized mechanism], **while** [guardrails] **do not degrade**.

Example:

> "If Team Booking caps WIP for routine bugs to a supportable level and inspects work item age daily, review wait times will fall because fewer items compete for the same reviewers, while severe bugs and incident response times do not rise."

### 7.3. State Upfront What Would Falsify the Hypothesis

| Prediction | Observation That Would Refute It |
|---|---|
| WIP limits cut waiting. | WIP drops yet cycle time/blocked duration stay flat or rise; hard items keep aging. |
| Sprint Goals build focus. | Most Sprint Goals fail due to constant urgent/changing inputs despite clear urgent policies. |
| Regular Reviews increase learning value. | Stakeholders skip Reviews or feedback never alters product decisions; creates only extra reports. |
| TDD/CI catches bugs earlier. | Builds/tests turn unstable, production escapes do not drop, maintenance overhead explodes. |

**A falsified hypothesis is learning achieved**, not proof staff are weak or the whole method is worthless.

### 7.4. Distinguish Outcome Metrics from Compliance Metrics

Daily Scrum attendance, PR test counts, or card column moves are **execution/fidelity metrics**. They show whether the intervention actually ran, **not whether it worked**.

A solid plan measures all four together:

1. **Fidelity:** Was the intervention genuinely practiced as designed?
2. **Primary outcome:** Did the targeted constraint improve?
3. **System outcome:** Are users and the whole stream better off?
4. **Guardrails:** Did any new harm appear?

### 7.5. Avoid Goals Both Vague and Impossible

"Improve quality 100% in two Sprints" has no unit. "Cut all production bugs to 0" is unrealistic in dynamic systems; rare events require long windows and engineering proof.

Set **conditional qualitative targets** when data is scarce; if choosing quantitative thresholds, label them **pragmatic decision thresholds**, not statistical guarantees.

## 8. Design Bounded, Real, and Safe Experiment Scope

### 8.1. Five Bounding Dimensions

| Dimension | Question | Example: Trialling Kanban on Booking Team |
|---|---|---|
| **Work type** | Features, bugs, support, or discovery? | Applies only to **non-critical bugs**; incidents follow separate policy. |
| **People/teams** | Who changes behavior; who is consulted? | Team Booking plus reviewers, testers, and PO. |
| **Workflow segment** | Where does intervention apply; Start/Finish points? | From triaged clear bug through Done, including review/test. |
| **Duration** | How long to observe and when to review? | Four-week trial; daily risk checks and periodic outcome review. |
| **Exposure/risk** | Impact on product, production, data, and users? | Internal policy shift; never skip tests or delay incidents. |

**Smallest useful scope** does not mean "one person tries it for an afternoon." Scope must pass enough items through the tested mechanism with real participation.

### 8.2. Distinguish Process Trials from Customer-Facing Feature Trials

**Process trials** include capping WIP, adjusting review workflows, or applying TDD to a module. They impact the team directly and **users indirectly** through shipped software.

**Product feature trials** include usability tests, small-cohort pilots, or percentage rollouts. These require evaluating **privacy, reliability, recoverability, and real-data risk**.

Never ship sub-standard features to real users merely because you are "running an Agile experiment." **DoD, safety, and compliance are guardrails, not variables sacrificed to see what happens.**

### 8.3. Pick One Primary Intervention and What Stays Fixed

Example: trialling **WIP limits**:

- **Intervention:** limit routine bugs in In Progress and prioritize helping near-Done items.
- **Unchanged:** finish criteria, minimum tests, incident triage, Product Goal, and cycle-time definitions.
- **Log:** concurrent staff changes, holidays, marketing spikes, or CI edits.
- **Expected mechanism:** less context switching and smaller review/test queues.
- **Risk:** overly tight WIP may idle mismatched specialists; maintain flexible helper policies and urgent handling.

If you change **WIP, CI, team structure, Done definition, and estimation scale** all at once, nobody knows what caused the shift.

### 8.4. Do Not Run "High-Risk Control Groups"

Comparison can observe matching bug types **before and during the pilot** while logging confounders. Where suitable, watch a similar unchanged workflow; never deliberately keep a user group on **a known unsafe process** just to maintain a control group.

Sound comparisons preserve **guardrails and fairness**, never slapping "experiment" onto fixing confirmed critical bugs.

### 8.5. Who Holds Authority to Approve Scope?

| Decision | Required Participants / Authority |
|---|---|
| Internal practice trial within current limits/standards | Developers/team and workflow owner; PO if priority/value is affected. |
| Full Scrum pilot | Scrum Team, organization providing role/accountability conditions, stakeholders for feedback/cadence. |
| Changing release, access, or data rules | Technical, security, operations, and legal authorities per policy. |
| Extra budget/staff or product-plan shifts | Product Owner and investment/staffing authorities per decision type. |
| Active harmful incident | Incident response path by severity—never wait for pilot end. |

**Delegation must be explicit** so teams can experiment safely; a framework never grants authority to override organizational rules.

## 9. Choose Fitting Observation and Comparison Designs

### 9.1. Simple Before–After: Easy to Start, Weak on Causality

Basic steps:

1. Define consistent work types and workflow.
2. Observe baseline.
3. Apply explicit intervention.
4. Collect pilot data.
5. Compare results; verify guardrails and changed conditions.

Pros: low overhead, close to real work. Cons: vulnerable to **seasonality, staffing shifts, complexity shifts, incidents, open carry-over**. Report results as **signals/estimates**, never claiming hard causal proof.

### 9.2. Multi-Cycle PDSA Trials

Instead of forcing conclusions after two weeks:

- **Cycle 1:** observe mechanism and check whether policy is even followed in practice.
- **Cycle 2:** tune WIP limits or PBI selection based on blockers.
- **Cycle 3:** verify impact across broader workloads/cases if still safe.

**Document every intervention tweak.** Never lump three process versions into one "Kanban pilot" and average them as if data were uniform.

### 9.3. Compare Comparable Streams When Genuinely Possible

Suppose two bug streams share similar sources, severity, and capability; one trials new WIP limits while the other keeps an **equally safe** old policy. Comparison helps gauge whether changes exceed normal noise.

Still:

- Two streams are rarely identical.
- Shared staff create cross-contamination.
- Different bug-triage norms skew comparisons.
- Shared CI upgrades lift both sides.
- Keeping one group on a known worse/unsafe method is unfair.

**Never claim "having a comparison group guarantees causal proof."**

### 9.4. Randomization Is Conditional, Not Mandatory

In low-risk product or process tests, proper randomization reduces certain biases. Yet in engineering orgs with **only a handful of teams**, differences in skill, products, roles, and learning effects make randomizing teams impractical.

Never randomly assign customers to experience double-bookings, weak data protection, or lower security. **Ethics, legality, quality, and user rights** are prerequisites.

### 9.5. Separate Included Work from Excluded Work

If only **easy-to-fix bugs** enter a pilot, cycle time drops due to lower complexity, not WIP limits.

Record:

- Inclusion criteria for pilot PBIs/bugs.
- Eligible cases excluded and why.
- Items already open/blocked pre-pilot.
- Share of urgent work or exceptions.
- Work traits before and during trial.

**Selection bias** is often far larger than glossy dashboards reveal.

## 10. Pick Trial Duration and Sample Size Wisely

### 10.1. "Two Sprints" Is Not a Statistical Formula

A team shipping a few PBIs monthly may finish only **three items** across two Sprints—far too few to read cycle-time distributions. A support team handling daily tickets may see enough cases in two weeks to observe WIP dynamics.

Trial length depends on:

1. **Speed work traverses the workflow.**
2. **Outcome lag:** CI gives instant feedback; adoption takes weeks.
3. **Volatility and risk levels.**
4. **Learning curve for new practices.**
5. **Decision goal:** feasibility check, signal detection, or solid benefit estimation.

No single Sprint count, headcount, or item count **fits every experiment**.

### 10.2. Three Checkpoints to Include

- **Fidelity check:** after a few days or initial PBIs, do people understand and follow the policy/tests/workflow?
- **Safety check:** if incidents, corrupt data, broken tests, or permission breaches occur, halt immediately.
- **Decision review:** once planned duration and sample pass, compare against hypothesis and decide next steps.

Safety checks **never wait for the final review date**. Timeboxes frame learning; they never license ongoing harm.

### 10.3. What Evidence Supports Which Claim?

| Claim Desired | Minimum Evidence Typically Needed |
|---|---|
| **Can the team execute the practice?** | Team applies it accurately; policies clear; tools/tests work without adding risk. |
| **Is there a positive signal?** | Multiple matching cases within identical boundaries show expected trend while guardrails hold. |
| **Is it likely sustainably effective?** | Multiple cycles/work mixes, confounders checked, ongoing maintenance cost acceptable. |
| **Can it scale to other teams?** | Target teams match context, guardrails fit, coaching exists, re-measurement planned. |
| **Is there strong causal evidence?** | Comparison design fits question, large sample, uncertainty analyzed—never inferred from before–after alone. |

If deciding only "should this team keep going?", you do not need a massive formal study. If rolling out **company-wide** and shifting roles, evidence standards must rise.

### 10.4. Initial Learning-Curve Effects

When first adopting TDD or Sprint Goals, early days often show:

- Slower pace while learning tools/rules.
- Surfacing pre-existing test or backlog flaws previously hidden.
- Adjustment time for PBI slicing and collaboration.

Do not declare "failure" if throughput dips in cycle one. Equally, do not **grant infinite immunity** under "we're still learning." Log **learning costs**, set review points, and enforce guardrails.

### 10.5. Rare Yet Severe Events

A trial might process 20 requests with zero data errors and still fail to prove retry safety. For rare events, run **targeted engineering tests** covering concurrent requests, timeouts, network drops, permissions, rollbacks/reconciliation; production observation **never substitutes for proper technical proof**.

Never use low bug frequency to justify dropping controls when failure consequences are severe.

## 11. Build a Balanced Measurement System: Outcomes, Flow, Quality, Sustainability

### 11.1. Primary Metrics Must Match the Hypothesis

| Intervention Tested | Candidate Primary Metrics | Additional Context Needed |
|---|---|---|
| WIP limits for routine bugs | Cycle time, work item age, blocked duration of qualifying bugs. | Throughput, review/test capacity, incident service levels. |
| Sprint Goal & Scrum Review | DoD-compliant slices matching Sprint Goal + Product Backlog change evidence. | Customer outcomes, urgent volatility, quality, completion. |
| TDD on one module | Regressions, coverage of critical behaviors, bug-fix times. | CI stability, lead time, test maintenance/flake cost. |
| CI with early integration | Integration-bug detection time, build reliability, recovery time. | Release stability, escaped defects, flow to Done/release. |
| Example-based refinement | Rework rate from misunderstood specs and clarification waits. | User feedback, cycle time, clarification rounds needed. |

**A good primary metric reflects the mechanism under test**, never picked merely because it is easy to measure or guaranteed to go up.

### 11.2. Metric Contract

~~~yaml
metric: "Non-critical bug cycle time"
purpose: "Test impact of WIP limits on bug flow"
start: "Bug triaged and active work started"
finish: "Bug meets agreed Done criteria"
unit: "Working days / bug"
included: "Non-critical bugs within one workflow"
excluded: "Urgent incidents handled via separate response process"
aggregation:
  - "Median, mean, and distribution"
  - "Publish sample size"
  - "Inspect open items via work item age"
periods:
  baseline: "4 weeks"
  pilot: "4 weeks"
guardrails:
  - "No increase in severe regressions"
  - "No violations of incident response"
  - "Never alter Done definition to polish numbers"
interpretation_limit: "Before/after comparison alone does not prove causality"
~~~

This example keeps values simple for easy copying across tools; in real practice, tailor wording and standards to your organization. What matters is **clear start/finish, work types, and grouping**, not which metric tool you use.

### 11.3. Measure Distribution Tails and Open Work

A team reports median cycle time dropping from 10 to 6 days, while three items needing specialist input **have waited over 30 days**. Looking only at medians ignores the users suffering worst.

Examine:

- **Median** for typical cases.
- **Mean** to feel the pull of very slow items.
- **High percentiles or tail outliers** when samples allow.
- **Work item age** of unfinished items.
- **Blocked share and duration**, not just a Blocked tag.
- **Work type and urgency** to prevent mixing apples and oranges.

### 11.4. Measure Product Outcomes, Not Button Clicks

In a booking flow:

- **Clicking Book** does not equal a successful appointment.
- **"Success" toast** does not prove backend confirmation.
- **Request accepted** can differ from partner-confirmed.
- **One person** can hold multiple sessions and multiple attempts per session.

To test whether new coordination delivers value, track **share of sessions reaching Confirmed within a clear window** and **related support contacts** with a clean denominator. Never pick clicks as a primary metric merely because they are easy to log.

### 11.5. Do Not Bury Guardrails in Footnotes

Every experiment needs at least three signal types:

1. **Primary outcome** predicted by the intervention.
2. **System outcomes** preventing local optimization.
3. **Mandatory guardrails** such as data errors, security, reliability, incident SLAs, sustainable pace.

A team cutting cycle time while doubling booking-duplicate bugs **fails safety requirements**, even if flow dashboards look green.

### 11.6. DORA and Engineering Measures

When piloting CI/CD and XP practices, reference DORA measures for **change delivery capability and operational stability**, alongside defect detection/fix times and pipeline reliability. Yet:

- Never maximize **deployment frequency** without value or safety.
- Define **lead time for changes** cleanly; do not equate it with idea-to-outcome time.
- Define **change failure/rollback/recovery** consistently and weigh severity.
- Never rank individuals or flatten real system differences with raw scores.

**The goal is safe value delivery, not raw deploy counts.**

### 11.7. Qualitative Data Explains Why Yet Carries Bias

Alongside numbers, ask:

- Do Developers experience less context switching?
- Does the Product Owner see which work is near Done and which value is blocked?
- Do stakeholders get timelier feedback?
- Do support staff see shifting repeat errors or complaints?
- Do incident responders keep sufficient capacity during workflow changes?
- Can quieter members voice difficulties or alternatives?

Never survey only the initiative's champions. **Log disconfirming evidence too**, avoid using feedback to grade individuals, and never pressure people to say they "love Agile."

## 12. Risks, Ethics, and Pilot Stop Conditions

### 12.1. What Is Never an Experiment Variable?

Never test:

- Dropping security or permission controls to measure "speed."
- Pushing non-DoD code to production just to see feedback.
- Intentionally leaving confirmed duplicate-booking bugs unfixed for a "control" user group.
- Granting unneeded customer-data access for pilot analysis.
- Pushing excessive Developer overtime as a short-term productivity boost.
- Cutting incident/recovery duties to preserve Sprint story counts.

**Method experiments exist to learn and improve the system**, never shifting harm onto users or staff.

### 12.2. Incident and Urgent-Work Policy

When piloting Scrum or Kanban on a team with operational duties:

- Define **severity tiers** and active response authority.
- Ensure routine PBIs/bugs never block incident handling.
- Log **incident impact on pilot capacity and flow**.
- Agree on transparent updates when emergencies alter Sprint plans or break forecasts.
- Never mix incidents under the same denominator as routine features to declare bad throughput.

In Scrum, quality never drops; changes never endanger the Sprint Goal, and scope can be clarified/renegotiated with the Product Owner as learning grows. For real outages, **the duty to stop harm never waits on a Scrum calendar**.

### 12.3. Stop Conditions Defined Before Starting

| Condition | Example Action |
|---|---|
| **Data/security guardrail breached** | Halt affected scope, trigger risk response, re-evaluate pilot. |
| **SLAs or incident response badly hurt** | Restore urgent priority rules, lower trial WIP, or narrow scope. |
| **Builds/tests turn untrustworthy** | Pause CI/TDD expansion; fix fixtures and flaky tests first. |
| **Unsustainable workload** | Cut concurrent initiatives; rebalance capacity/timebox. |
| **Insufficient data / broken measurement** | Do not declare victory; fix metric contract before scaling. |
| **Zero benefit after sufficient cycles** | Stop or pivot hypothesis; log lessons and sunk cost. |

Never wait for the timebox to end once **clear risk or harm appears**.

### 12.4. Avoid Unneeded Personal Data

To inspect WIP policies, **timestamps and work item types** suffice; never copy ticket bodies holding customer PII into public research sheets.

If usability or product telemetry is needed:

- Ensure legitimate purpose and data source.
- Minimize data, restrict access, and limit retention.
- Protect participants and honor notice/consent duties.
- Use synthetic or aggregated data wherever possible.
- Separate system analysis from individual performance reviews.

### 12.5. Do Not Force Teams to "Endure a Trial" Without Voice

Pilot teams may lack skills or carry unique risks. To experiment fairly:

1. Clarify **goals and scope**.
2. Consult the people actually changing their daily work.
3. Explain what is fixed vs. open to adjustment.
4. Allocate training, prep time, and needed tools.
5. Maintain safe channels to raise issues.
6. Evaluate results with context and data—**never punish people for falsified hypotheses**.

Staff and stakeholders still carry responsibility to follow agreed rules; **participation and accountability reinforce each other**.

## 13. Clarify Decision Rights and Accountability for Experiments

### 13.1. Who Decides Which Method a Team Uses?

No single answer fits every organization. In Scrum:

- **Product Owner** is accountable for maximizing product value and effective Product Backlog management, not dictating all engineering techniques.
- **Developers** are accountable for planning the Sprint Backlog, building DoD-compliant Increments, and adapting plans and execution.
- **Scrum Master** is accountable for ensuring Scrum is understood/enacted properly and improving Scrum Team effectiveness.
- **Authorized leadership/managers** enable structure, resources, staffing, budgets, standards, and risk governance as needed.

Teams can trial a WIP policy or engineering practice inside delegated bounds; changing **company-wide mandatory processes, large budgets, or release gates** needs fitting organizational authority.

### 13.2. Illustrative Decision Matrix

| Decision | Accountable / Final Decider by Scope | Who Must Be Consulted |
|---|---|---|
| **Which product problem matters most?** | Product Owner in Scrum for Product Backlog/value. | Developers, users, stakeholders, ops. |
| **Which coordination mechanism to trial in one team?** | Scrum Team / group and workflow owner within real authority bounds. | Builders, PO if Product Goal affected, Scrum Master if Scrum. |
| **Where to trial TDD/CI?** | Developers / technical authority per policy. | Quality, CI, and security owners as needed. |
| **Incident triage and response priority?** | Operational/incident authority per process. | Developers, PO, support, impacted parties. |
| **Changing release rights or production data use?** | Security/production/legal authorities. | Product, engineering, ops, data stewards. |
| **Funding training, hiring, or restructuring?** | Resource and staffing authorities. | Team, PO, Scrum Master/coach, functional managers. |
| **Keeping or scaling the pilot?** | Authority owning ways of working and resources, informed by team review. | Trial participants and guardrail owners. |

**Never invent authority from a method name.** A Scrum Master does not become budget approver; a Product Owner cannot waive security tests; Developers remain accountable for surfacing risks rather than blindly obeying orders.

### 13.3. Avoid "Imposed Pilots"

When management forces a practice top-down, builders may:

- Perform rituals superficially without understanding purpose.
- Omit bad data out of fear of evaluation.
- Lack learning time.
- Quietly revert to old habits to ship work.

Teams must co-design **hypotheses and policies**, raise valid concerns, and co-define verification. Sponsors can still pick trial directions within their authority, provided they **explain rationale, guardrails, and feedback rights**.

### 13.4. Compact Decision Charter for a Pilot

~~~yaml
pilot: "WIP limits for routine bugs"
problem: "Many bugs waiting in review and testing"
scope: "Team Booking, non-critical bugs"
decision_rights:
  product_order: "Product Owner"
  workflow_policy: "Team and workflow owner within delegated scope"
  technical_quality: "Developers per testing standards"
  incident_response: "Authorized responder by severity tier"
  extension: "Staffing and cross-team process authorities"
consulted:
  - "Reviewers/testers"
  - "Product Owner"
  - "Operations lead"
guardrails:
  - "Never lower Definition of Done"
  - "Never delay urgent incidents"
  - "Never simulate real-data risk on live users"
review: "At pilot end and immediately if stop conditions hit"
~~~

This template is **illustrative**, not a formal policy document. Small trials need only brief agreements; changes impacting data or contracts need proportionate governance.

## 14. The PDSA Loop to Keep, Adjust, or Drop an Approach

### 14.1. Plan — Define What Needs Learning

Before changing ways of working, log:

1. Context and **evidence-backed problem**.
2. **Intervention** and assumed causal mechanism.
3. **Predictions**, including falsification signs.
4. Scope, duration, expected observation volume.
5. Baseline and **metric contract**.
6. Decision authorities, consulted parties, resources.
7. Guardrails, stop triggers, incident handling.

### 14.2. Do — Run Within Scope and Log Deviations

During the trial:

- Follow the agreed cadence or policies consistently enough to evaluate.
- Record whenever policies were bypassed and **why**.
- Note confounders: leave, traffic spikes, CI edits, partner outages.
- Monitor outcomes, flow, quality, users, and workload.
- Clear urgent impediments immediately rather than waiting for final review.
- If a guardrail breaks, respond/halt per defined authority.

Failing to follow a practice in practice is **data about feasibility**, not proof its underlying mechanism fails.

### 14.3. Study — Compare Predictions Against Data

Ask:

- To what degree was the intervention **actually enacted**?
- Did primary metrics move in the predicted direction?
- Did user outcomes and system flow improve?
- How did guardrails, quality, and sustainable pace hold up?
- Did minor bugs, features, and incidents behave differently?
- Were unfinished items neglected?
- Could **work mix, capacity, seasonality, or concurrent edits** explain shifts?
- Is evidence sufficient for today's decision or must testing continue?

**Never merely check actuals against targets for pass/fail.** Understand mechanisms, context, and limits.

### 14.4. Act — Four Sensible Paths

| Outcome | Decision | Example |
|---|---|---|
| Positive signals, quality holds, feasible | **Keep in trial scope**; consider controlled expansion. | WIP limits cut waiting without hurting incidents; test on similar stream. |
| Helpful yet details need tuning | **Adjust and run another cycle**. | WIP limit too low caused blocks; adjust exception rules. |
| Insufficient data | **Fix measures or extend window/sample sensibly**. | Only two PBIs finished; gather more cases before concluding. |
| Unhelpful or harmful | **Stop/revert to safe baseline**; log lessons. | Dropping mandatory reviews raised bugs; restore controls. |

There is no law saying "once you start Scrum you must keep it forever." Yet if you drop **Scrum's constituent elements**, report honestly "we modified our process and are no longer using intact Scrum," rather than praising/blaming Scrum from a gutted version.

### 14.5. One Improvement Cycle Often Exposes the Next Bottleneck

Suppose capping WIP cuts review wait times. Bugs then pile up at **partner test environments**, where one person still holds access keys. That is not failure of WIP limits; it exposes **the next constraint**. The next PDSA cycle can test safe fixtures/self-service access.

Avoid "every problem means switching frameworks": **improve system mechanisms** while keeping practices already delivering gains.

### 14.6. Layered Experiment Flow

~~~mermaid
flowchart TD
    A["Observe context and problem"] --> B["Pick one mechanism likely to impact"]
    B --> C["Define hypothesis, scope, and guardrails"]
    C --> D["Gather baseline or confirm initial data"]
    D --> E["Trial inside chosen workflow/team"]
    E --> F["Measure outcomes + flow + quality"]
    F --> G{"Results vs. predictions?"}
    G -->|Beneficial, safe| H["Keep and consider expanding"]
    G -->|Insufficient data| I["Fix metrics / keep observing"]
    G -->|Needs adjustment| J["Revise hypothesis / intervention"]
    G -->|Harmful, unhelpful| K["Stop and log lessons"]
    H -. "Next learning loop" .-> A
    I -. "Verify" .-> C
    J -. "Retest" .-> C
    K -. "Pick different constraint" .-> A
~~~

This diagram guides **decisions**, not an added mandatory approval chain inside Scrum.

## 15. Example A: Trialling Kanban on an Interruption-Heavy Team

All numbers here are **constructed to teach analysis**, not predictive benchmarks.

### 15.1. Context and Problem

Team Booking handles:

- Routine bugs from customers/support.
- Urgent production incidents.
- Periodic quality improvements.
- Test environment and partner API dependencies.

They run a scheduled planning cadence, yet bugs constantly get pulled into In Progress while review/test stay overloaded. The problem to improve is **wait times and predictability of non-critical bugs**—not "proving Scrum is bad."

### 15.2. Four-Week Baseline

For routine bugs, bounded from **Started** to **test-verified Done**:

| Hypothetical Data | Pre-Pilot |
|---|---:|
| Qualifying bugs completed | 24 |
| Throughput | 6 bugs/week |
| Average WIP | 18 bugs |
| Mean cycle time | 15 working days |
| Median cycle time | 12 working days |
| Max work item age on final day | 21 working days |
| Bugs blocked during period | 8 |
| Severe incidents logged in period | 2 |

Under steady conditions, \(18/6=3\) weeks, or **15 working days on average**. This is an **average relationship**, not a forecast for individual bugs. Two severe incidents followed **separate incident procedures**, excluded from routine bugs.

### 15.3. Hypothesis and Policies

> "If the team publishes a Definition of Workflow for routine bugs, sets a WIP limit matched to review/test capacity, and prioritizes finishing active bugs before starting new ones, cycle time and work item age will fall while throughput and urgent incident response do not worsen."

**Interventions:**

1. Define **Ready → In Progress → Review → Test → Done**, Blocked logging, and transition rules.
2. Trial a **total WIP limit** low enough to curb scattering without creating pointless idling; initial limit is an **adjustable hypothesis**, not a Kanban constant.
3. Inspect **work item age** daily to catch forgotten bugs.
4. Help finish blocked/near-Done bugs before pulling new ones.
5. Urgent incidents keep a **separate priority policy**, logging capacity impact on the pilot.
6. Keep test standards and start/finish boundaries unchanged.

### 15.4. Design and Guardrails

| Component | Plan |
|---|---|
| **Scope** | Team Booking non-critical bugs; incident path unchanged. |
| **Timebox** | Four weeks observation; daily safety checks. |
| **Primary metrics** | Cycle time and work item age. |
| **Flow context** | Throughput, blocked duration, backlog, unfinished items. |
| **Guardrails** | Regressions, test quality, incident SLAs, on-call load. |
| **Stop/adjust triggers** | Incident response slows, tests skipped, hard bugs age abnormally. |
| **Decision rights** | Team coordinates with workflow owner and incident lead; PO consulted on product impact. |

### 15.5. Hypothetical Pilot Results

| Hypothetical Data | Before (4 weeks) | Pilot (4 weeks) |
|---|---:|---:|
| Qualifying bugs completed | 24 | 28 |
| Throughput | 6/week | 7/week |
| Average WIP | 18 | 11 |
| Mean cycle time | 15 working days | 7.9 working days |
| Median cycle time | 12 days | 7 days |
| Max work item age on final day | 21 days | 13 days |
| Bugs blocked during period | 8 | 5 |
| Severe incidents logged in period | 2 | 2 |

**Mean-model consistency check:** \(11/7 \approx1.57\) weeks, roughly **7.9 working days** at five days/week when Little's Law assumptions hold closely. Throughput rose from 6 to 7 (~**16.7%**); mean cycle time fell from 15 to 7.9 (~**47.3%**) in this hypothetical dataset.

**Do not infer** "Kanban definitely makes every team 47.3% faster." The two windows may differ in bug source, difficulty, capacity, and incidents; this is a **before–after observational trial**, lacking strong causal control. Lower WIP alone also does not prove quality improved.

### 15.6. Study and Decision

The team checks:

- Were bugs across both periods comparable in severity?
- Are any hard items **still unfinished** and aging quietly?
- Were incidents resolved well beyond matching raw counts?
- Did review/test waits actually drop or did cards just shift columns?
- Did members experience less context switching?
- Did test-environment wait times spike after WIP dropped?

**Reasonable decision:** Keep policy for routine bugs if guardrails held; keep tuning limits and watch further cycles. Do not instantly mandate across all product features or declare Kanban the sole answer from one pilot.

### 15.7. What If Results Worsened?

Suppose WIP fell yet throughput dropped to 4/week and builders idled lacking reviewers. Causes could include:

- WIP limit set too low or lacking ways to help the bottleneck.
- Siloed skills leaving reviewers without backups.
- Oversized PBIs or weak test quality.
- Heavy incident spikes skewing data.

Diagnose the mechanism and **adjust or stop that specific trial**, rather than blaming a framework over one poorly tuned WIP cap.

## 16. Example B: Trialling Scrum to Strengthen Focus and Product Feedback

### 16.1. Context

A booking-experience team has a large backlog yet **no clear short-term goal**. Biweekly demos show disconnected screens, real users have not tested end-to-end tasks, and stakeholders inject new asks mid-week.

The pain is **late value and feedback**, not merely too few meetings. The team considers **trialling intact Scrum** long enough for several inspect/adapt loops.

### 16.2. Hypothesis

> "If the team sets a clear Product Goal, maintains a Product Owner-ordered Product Backlog, uses Sprint Goals to build DoD-compliant Increments, uses Sprint Review with stakeholders and Retrospective to improve, the team will finish and validate more user slices without lowering quality."

**Note:** Running only Sprint Planning and Daily Scrum without a PO, Product Goal, DoD, or usable Increments **is not trialling intact Scrum as defined in the Scrum Guide**.

### 16.3. Design

| Component | Illustrative Content |
|---|---|
| **Product Goal** | Customers self-book and verify confirmation status safely. |
| **Trial window** | Four two-week Sprints, offering enough learning loops. |
| **Work scope** | Product slices serving Product Goal; urgent bugs follow incident response. |
| **Scrum roles** | PO, Developers, Scrum Master with real accountabilities. |
| **Artifacts/commitments** | Product Backlog/Product Goal, Sprint Backlog/Sprint Goal, Increment/DoD. |
| **Events** | Sprint Planning, Daily Scrum, Sprint Review, Sprint Retrospective inside the Sprint. |
| **Primary metrics** | End-to-end slices meeting DoD + evidence of feedback driving decisions. |
| **Guardrails** | Quality, booking invariants, incident capacity, sustainable pace. |

**The Sprint is a Scrum event** containing the other four events, not "a period outside Scrum." Sprints last at most one month; one Sprint can produce multiple Increments and releases when ready.

### 16.4. Baseline and Hypothetical Signals

Suppose over eight weeks pre-trial:

- **5 end-to-end slices** met usable quality standards.
- Only **2** slices were directly inspected with fitting stakeholders/users in period.
- Many items reworked due to differing interpretations of **Pending** status.
- **3 verified severe regressions** occurred.

Over eight trial weeks:

- **8 slices met DoD**, covering status lookup and duplicate prevention.
- **6** slices showed evidence of inspection with fitting stakeholders/users.
- Product Backlog reordered at least twice from documented feedback.
- **2 verified severe regressions** occurred.

**Cautious reading:** Increment and learning signals look promising. Still, periods may vary in difficulty, capacity, and concurrent engineering upgrades like CI; **3 dropping to 2 bugs proves no guaranteed quality jump**, especially with small counts and differing severities.

### 16.5. Questions to Ask Post-Trial

1. Did the Product Goal genuinely steer the backlog, or did the loudest voice still dictate each Sprint?
2. Did Sprint Goals help the team **decline low-value distractions**?
3. Did Increments meet DoD and integrate, or were demos mocked UI?
4. Did Sprint Reviews spark **new product decisions** or merely status slides?
5. Were urgent items handled promptly without hiding Sprint impact?
6. Did Developers own/adapt the Sprint Backlog or take manager-assigned tasks?
7. Did the team hold enough authority and capability, or did bottlenecks sit outside?

**Decisions may be continuing Scrum**, or fixing org conditions/feedback loops. If real workflows stay too fragmented for meaningful Sprint Goals, reconsider alternatives—**never cling to the Scrum name at all costs**.

### 16.6. Do Not Use "Sprint Goal Met" as Sole Proof

Teams can pick trivial Sprint Goals to always pass, or impossible ones to always fail. Inspect:

- User value and Product Goal progress.
- Ability to ship quality Increments.
- Transparency amid change.
- Review outcomes and adaptability.
- Sustainable pace and risk control.

**Ceremony adherence must sit alongside whole-system outcomes**, never replacing them.

## 17. Example C: Trialling XP/TDD/CI to Cut Regressions and Late Integration

### 17.1. Context

Team Booking enforces the invariant **one specialist cannot hold two overlapping Confirmed bookings**. Small edits to timeout/retry handling repeatedly break behavior because integration tests run late and concurrency cases go untested.

Debating "Scrum vs. Kanban" misses the real constraint: **ability to change software safely**.

### 17.2. Hypothesis and Scope

> "If the team applies TDD to anti-duplication rules, runs CI with fitting contract/integration tests on every change, and refactors Booking incrementally, regressions and bug-detection times will drop without markedly slowing safe change delivery."

**Trial scope:** one module/business slice, not rewriting the entire architecture.

**Unchanged:** transaction rules, data permissions, DoD, incident paths, production reconciliation.

### 17.3. Learning Plan

1. With domain experts, write **behavior examples**: open slot booking, duplicate request retry, two competing guests, ambiguous timeouts.
2. Pick a small change; write tests capturing required behavior.
3. Implement minimal passing code; refactor under test protection.
4. Wire key unit, contract, and integration tests into CI.
5. Fix failures so pipelines keep meaning; never delete hard tests to stay "green."
6. Track time from edit to test feedback, regressions, build stability, and end-to-end change duration.
7. Log pairing or tooling learning effort to weigh adoption costs.

### 17.4. Essential Test Cases Example

~~~text
CASE 1 - Valid booking
Given an open time slot
When a guest submits a valid request
Then one Confirmed booking exists per rule

CASE 2 - Resubmitted same request
Given request already processed
When client resends same idempotency key
Then no second Confirmed booking is created

CASE 3 - Two competing requests
Given only one slot remains
When two distinct requests attempt to claim it near-simultaneously
Then no two conflicting Confirmed bookings exist

CASE 4 - Ambiguous timeout
Given the partner may have received the request
When client times out
Then do not display Confirmed without authoritative result
And lookup/reconciliation triggers no dangerous repeat mutations
~~~

These are **behavior examples**, not complete automated suites. Simulate/verify at proper layers including transactions, DB constraints, and live API contracts; **unit tests alone cannot prove concurrency safety**.

### 17.5. Illustrative Before–After Numbers

Suppose matching changes are observed across two sufficient periods:

| Hypothetical Signal | Baseline | During Pilot |
|---|---:|---:|
| Qualifying Booking module changes | 18 | 20 |
| Regressions caught pre-release | 6 | 8 |
| Regressions escaping to production | 4 | 1 |
| Typical build/test feedback time | 90 min | 15 min |
| False/flaky build failures in period | 2 | 3 |
| Median change cycle time | 6 days | 6.5 days |

**Reading the data accurately:**

- Higher **pre-release** catches can reflect **catching bugs earlier**, not necessarily worse code.
- Production bugs falling 4 to 1 is encouraging, yet sample size and severity matter.
- Test feedback clearly sped up under the defined measure.
- Flaky builds rising 2 to 3 warrant investigation as a **guardrail**.
- Median cycle time crept 6 to 6.5 days during the learning curve; do not ignore this cost or assume it automatically drops later.

### 17.6. Pilot Decisions Go Beyond "XP Good or Bad"

The team can **keep TDD on high-risk rules**, fix flaky CI, expand contract tests, and add pairing for tricky areas—without forcing identical test styles everywhere or revamping Sprint/WIP rules simultaneously.

XP practices **complement** Scrum or Kanban whenever the constraint sits in **technical feedback and safe changeability**.

## 18. Combining Scrum, Kanban, and XP Without Losing the Ability to Learn

### 18.1. Why Pick One Primary Intervention per Cycle?

Suppose a team simultaneously tries to:

- Launch Scrum, Sprint Goals, and all Scrum events.
- Set WIP limits and overhaul workflows.
- Enforce TDD, CI, pairing, and refactoring across every module.
- Reorganize teams and swap ticketing tools.
- Change Product Goals and swap Product Owners.

If cycle time drops, nobody knows **what contributed how much**. If quality sinks, pinpointing harm is just as hard. Massive change overload also prevents executing any practice well.

**Pragmatic approach:** prioritize **problem and mechanism** first. Foundational safeguards like tests and data permissions may need immediate action; beyond that, **stage testable interventions in cycles**, recording when each change occurred.

### 18.2. Bounded Combination Roadmap

| Cycle | Evidence-Backed Problem | Primary Intervention | Learning Criteria |
|---|---|---|---|
| **Start** | Backlog lacks clear value; team builds disconnected fragments. | Clarify Product Goal, PO accountability, slicing, review loops. | Are DoD Increments built and does feedback shift choices? |
| **Flow cycle** | Many PBIs started yet stuck waiting for test/review. | Transparent workflow, WIP limits, work item age. | Do cycle time/blockers drop while quality holds? |
| **Engineering cycle** | Regressions surface late. | TDD/CI/contract tests on one technical boundary. | Earlier detection, prod stability, lead time? |
| **Scaling cycle** | Cross-team dependencies drag on. | Shared contracts, early integration, crisp decision rights. | Cross-team Increments and reliability improve? |

**Never follow this table in rigid order.** Active data corruption demands immediate safety fixes first. A team already strong in Product Goals and Reviews need not "re-roll Scrum" just to check boxes.

### 18.3. A Scrum Team Measuring Flow with Kanban

Example: a Scrum Team has Sprint Goal "Customers check booking status safely." Inside the Sprint, Developers visualize In Progress/Review/Test, limit WIP to curb multi-tasking, and use Daily Scrum to inspect Sprint Goal progress and adapt plans. They keep:

- Product Backlog and PO accountability.
- Clear Sprint Backlog and Sprint Goal.
- DoD-compliant Increments.
- Sprint Review for stakeholder outcome checks.
- Retrospective for improvement.

That is **using Kanban practices to aid Scrum flow**, not replacing Scrum with a board. Explain how flow rules **serve the Sprint Goal**, rather than treating WIP as an isolated end.

### 18.4. A Kanban Team Using Periodic Reviews

A support team running continuous flow can hold:

- Brief daily WIP/blocker check-ins.
- Periodic work reviews with customers/stakeholders.
- Retrospectives or flow reviews as needed.
- Capacity planning for systemic improvements.

These gatherings **help without needing the label Scrum**. Without Sprints/Sprint Goals and Scrum commitments/events, never claim full Scrum adoption.

### 18.5. XP Practices Form a Quality Floor for Both

TDD, CI, and refactoring cut regressions in both Scrum and Kanban teams. Still:

- Tests must verify **key behaviors**, not just run fast.
- CI must fix flakiness and shaky environments.
- Pairing needs learning or risk-cutting purpose, not becoming a meeting for trivial edits.
- Refactoring needs test protection and balance against Product Goals.

**Planning cadence and engineering quality are distinct axes**; framing "Scrum vs. XP" as mutually exclusive asks the wrong question.

### 18.6. When Does Combining Turn into Ceremony Stacking?

Warning signs:

- Running long Sprint Planning while re-committing everything daily in a separate Kanban meeting.
- Maintaining two sources of truth and two people reordering work independently.
- Forcing discovery, incidents, and features through identical columns despite differing conditions.
- Increasing reporting time while blockers stay stuck.
- Each group inventing custom metrics nobody can read together.

Ask **which mechanism generates real information and decisions**, cut redundant rituals, and keep core components intact if claiming a full framework.

## 19. Post-Pilot Decision Matrix: Keep, Adjust, Keep Testing, or Pivot

### 19.1. Multi-Dimensional Evaluation Instead of One Score

| Dimension | Question | Example Evidence |
|---|---|---|
| **Problem fit** | Did the intervention ease the identified constraint? | Did mechanism-linked waits/rework drop? |
| **Value** | Do users/stakeholders get better results? | Useful Increments, outcomes, support contacts, usage feedback. |
| **Flow** | Can the team deliver and forecast better? | WIP, cycle time, work item age, throughput, blockers. |
| **Quality** | Were risks and defects held or reduced? | Incidents, regressions, test stability, data integrity. |
| **Feasibility** | Can the team sustain practices within real capacity? | Fidelity, training, meeting time, tool cost. |
| **Learning** | Does the team gather feedback and adapt choices? | Falsified hypotheses, updated backlog/flow decisions. |
| **Dependencies/risk** | Do org conditions support accountable autonomy? | Decision rights, releases, incident policies, resources. |
| **Evidence strength** | Are conclusions backed by fitting data? | Sample size, distributions, confounders, metric definitions. |

A method **must not win based on one green box**. Great flow alongside leaked data means **guardrails failed**.

### 19.2. Illustrative Decision Matrix by Evidence Quality

| Outcome Scenario | Sound Conclusion | Next Step |
|---|---|---|
| WIP policy enacted properly; waits fell; quality held. | Helpful signal within trial scope. | Keep, observe further, conditionally expand to similar streams. |
| Team trialed Scrum, yet PO lacked ordering rights and Increments missed DoD. | **Insufficient conditions** to evaluate Scrum. | Fix organizational/framework conditions before concluding. |
| TDD cut late bugs yet CI turned very flaky. | Mechanism partly helpful; side effect needs fixing. | Stabilize pipeline; keep measuring rather than expanding immediately. |
| Pilot finished only two items, lacking quality data. | Insufficient evidence. | Adjust scope/window/metrics; do not declare victory. |
| WIP fell, throughput crashed, backlog aged. | Intervention ill-fitting or incomplete. | Inspect bottlenecks, adjust policies/training, retry or stop. |
| Production bugs climbed or incidents delayed. | Guardrail breached. | Halt harmful element, mitigate, fix mechanism before continuing. |
| Same results with excessive meeting overhead. | Simpler way to reach goal may exist. | Trim rituals while preserving valuable feedback/checks. |

**Final decisions must state conditions and scope**, never just "Kanban beat Scrum" or "XP is proven."

### 19.3. Comparative Trials Do Not Crown an Overall Winner

Suppose Team A uses Scrum, Team B uses Kanban, and Team C uses XP across **three different products**, differing PBI/incident counts, skills, and metrics. Comparing raw velocity, throughput, or bug counts across A/B/C to rank methods is **ungrounded**.

To test a hypothesis, compare **a problem-aligned intervention within comparable contexts**, noting differences and evidence. Different methods can all succeed because they target **different constraints**.

### 19.4. Structure Conclusions Clearly

Conclusion template:

> "Within [scope] and [timeframe], we tested [intervention]. [Primary metric] moved from [baseline] to [result] across [sample count, limits]. [Whole-flow outcomes] and [guardrails] showed [observations]. Current decision is [keep, adjust, expand, stop], because [mechanism/evidence], while [remaining uncertainties/confounders] remain open. We will revisit when [trigger]."

When data is lacking, **"we don't know yet" is valid** when paired with the next step to reduce uncertainty.

## 20. Anti-Patterns Stopping Method Experiments from Generating Knowledge

| Anti-Pattern | Symptom | Why Wrong | Fix |
|---|---|---|---|
| **Pick method before problem** | "Mandate Scrum because other companies use it." | Unknown which mechanism needs fixing. | State problem and outcome first. |
| **Nonstop framework shopping** | Swap labels/tools every Sprint if results lag. | Too little time/data; team burns out. | Hold one hypothesis and fair timebox before pivoting. |
| **Test Scrum via Daily Scrum only** | 15-min standups without PO/Goals/Increments/Review. | Fails to run the claimed framework. | Honor core Scrum or name the actual practice. |
| **Call a ticket board Kanban** | To Do/Doing/Done columns with unclear WIP. | Manages neither flow nor policies. | Define workflow, WIP, and feedback. |
| **Test XP by mandating 100% coverage** | Counts test lines, skips critical behaviors. | Coverage never guarantees zero bugs. | Pick behavior/risk tests, CI, quality/outcomes. |
| **Change everything at once** | Scrum, Kanban, CI, org structure, PO all swap together. | Impossible to isolate mechanisms; huge churn. | Layer trials; log concurrent variables. |
| **Arbitrary "success" thresholds** | "Everything 50% faster in one week." | Ignorant of baselines and lag times. | Set reasoned decision thresholds with limits. |
| **Keep hard work out of pilots** | Only easy bugs enter trial. | Selection bias manufactures fake pretty metrics. | Define entry rules and log excluded items. |
| **Shift Done rules to boost stats** | Count Done at merge instead of integration tests. | Breaks boundary parity; value unshipped. | Keep Start/Finish consistent and enforce DoD. |
| **Inspect only Completed items** | Hard items rot Blocked for weeks unseen. | Masks queues and risks. | Track work item age, blockers, and WIP. |
| **Use velocity as company KPI** | Compare story points across teams. | Uncalibrated scales invite gaming. | Watch outcomes/flow/quality in context. |
| **Drop guardrails for higher flow** | Skip reviews/tests to close more tickets. | Exports cost to production outages. | Keep tests, safety, incident response fixed. |
| **Use live users to test known bugs** | Leave duplicate-retry bugs unpatched for "data." | Harms users and breaches duty. | Fix/test in sandboxes; ship safely. |
| **Survey only initiative sponsors** | Scrum fans evaluate Scrum. | Confirmation bias and blind spots. | Observe reality; capture dissenting views. |
| **Call correlation causal proof** | Cycle time dropped post-pilot → "framework caused it." | Ignores confounders and parallel changes. | Note limits, match comparisons, keep testing. |
| **Ignore adoption overhead** | Four extra meeting hours weekly per method. | Steals time from value creation. | Weigh meeting cost vs. results; trim bloat. |
| **Lack decision authority** | Team trials WIP yet managers push urgent tickets straight in. | Intervention never actually ran. | Lock decision rights and sponsorship upfront. |
| **Grade individuals on pilot compliance** | Penalize people "less Agile." | Incentivizes hiding data and kills trust. | Measure systems, coach learning, keep professionalism. |
| **Try proving one universal winner** | Pit Scrum vs. Kanban across unlike work. | Wrong context, mismatched units. | Pick by problem, not brand rankings. |
| **Succeed once then decay** | WIP held only while coach watched. | Unsustainable, unscalable gains. | Build team-owned policies, authority, skills. |
| **Leave final decisions unwritten** | Pilot ends, dashboards linger, debates continue. | Never closes the learning loop. | Record keep/adjust/stop, owner, review date. |

### 20.1. A Pretty Dashboard Can Mask Failure

A team lowers WIP from 18 to 9 by **shoving 12 items into a "Waiting Outside Workflow" column** without measuring age there. Cycle time drops from the shifted boundary while users wait even longer.

**How to spot:** trace actual flow from request to value, count all waiting items, check Finish criteria and quality. **Never optimize metrics by sliding cards off-board.**

### 20.2. One Failed Pilot Does Not Disprove Every Form of an Approach

If Sprint Review yields zero feedback because stakeholders never attend, the root issue may be **user access, how Increments are shown, or decision authority**—not "Scrum is useless." Conversely, if intact Scrum still buckles under continuous arrivals, switch to a better-fitting flow model.

A sound conclusion asks: **"Within this context, conditions, and mechanism, what did we observe?"**

### 20.3. More Meetings Never Replace Integration Capability

A team adds Daily Scrums, dependency syncs, and three cross-team meetings while code still integrates at period end, tests lag, and Production breaks. The real lever may be **CI, contract tests, value slicing, env rights, and testing capability**—not extra meetings.

**Measure decisions made and real blockers cleared**, not meeting attendance.

### 20.4. Separate Practice Failures from Organizational Constraints

A Product Owner owns the Product Backlog yet **lacks power to reorder it**; Developers want TDD yet **have no test environment**; a team caps WIP yet **any executive injects urgent tickets**.

When a pilot cannot run as designed, first ask **which condition or delegation is missing**. Trial a small governance adjustment rather than blaming the team for picking a bad method.

## 21. Map for Selecting Experiments by Team Problem

### 21.1. Pick the Question First, Then the Tool

~~~mermaid
flowchart TD
    A["What problem hurts value most?"] --> B{"Demand/ordering unclear?"}
    B -->|Yes| C["Clarify Product Goal, backlog, discovery, feedback"]
    B -->|No| D{"Too much started yet waiting long?"}
    D -->|Yes| E["Trial clear workflow, WIP, work item age, Kanban"]
    D -->|No| F{"Need short-term goal focus and regular reviews?"}
    F -->|Yes| G["Check prerequisites for intact Scrum trial"]
    F -->|No| H{"Technical bugs caught too late?"}
    H -->|Yes| I["Trial XP: TDD, CI, scoped refactoring"]
    H -->|No| J["Investigate dependencies, authority, quality, new signals"]
    C --> K["Hypothesis + baseline + guardrails"]
    E --> K
    G --> K
    I --> K
    J --> K
    K --> L["Pilot -> Study -> Keep, adjust, or stop"]
~~~

This map offers **starting prompts**, not a decision tree outputting "the one absolute framework." Multiple issues often coexist; tackle the **most urgent, addressable constraint** first.

### 21.2. Scenario-to-Experiment Matrix

| Primary Context | First Candidates to Trial | Must Not Forget | Signals to Revisit |
|---|---|---|---|
| **Features with Product Goal, needing regular reviews** | Intact Scrum or stronger feedback/refinement in current setup. | DoD Increments, PO rights, stakeholders. | Reviews turn into demos, Goals fail to order work, high WIP. |
| **Continuous support/bugs, high WIP** | Kanban/flow policies, WIP limits, age reviews. | Incident classes, fitting SLE/SLA, quality. | Age/blocked fail to drop; hard items pushed outside metrics. |
| **Frequent regressions, late integration** | TDD, CI, contract tests, targeted pairing. | Meaningful tests, stable pipelines, prod risk. | Flaky builds rise, escapes fail to drop, high maintenance drag. |
| **Misunderstood specs, heavy rework** | Timeboxed discovery, business examples, refinement, user reviews. | PO/decision rights, real problems over prescribed solutions. | Research drags without decisions. |
| **Cross-team dependencies causing waits** | Integrated slices, API/contracts, decision rights, parallel caps. | Shared Product Goal and DoD if same Scrum product. | Teams mark separate Done while Increment stays unusable. |
| **Infrequent releases despite finished code** | CI/CD and risk-based release controls. | Ops/security authority, rollback/reconciliation. | Incidents spike; feature flags leave bad data states. |
| **No baseline or clear authority** | Observe workflow, metric contracts, compact charter. | Data collection is not the end goal; guard quality. | Nonstop measuring with zero real decisions or changes. |

### 21.3. Separate Coordination Questions from Engineering Questions

If users wait two months across approval boards, inspect **authority and decision flows** before debating Sprint lengths.

If duplicate bookings reach production, inspect **invariants, transactions, concurrency tests, and operations**—neither a Kanban board nor a Sprint Goal fixes that alone.

If Product Goals/feedback are missing, extra tests simply produce **bug-free software built to the wrong spec**; pair user insight with technical rigor.

**Each method touches specific problems**; few fix every constraint in a system alone.

### 21.4. Trial Order Reflects Risk and Learnability

When unsure what to tackle first:

1. **Respond and protect mandatory obligations** if active incidents exist.
2. **Retire huge uncertainty** via a low-risk discovery/spike.
3. **Trial an intervention near the bottleneck** with crisp boundaries and metrics.
4. **Learn from outcomes**, weighing risks and costs.
5. **Choose the next step** around emerging constraints, not method brands.

Never force a rigid sequence when problems differ. A team with strong CI lacking a Product Goal starts from **value/priority**, not re-testing CI.

## 22. Scenario Exercises and Guided Answers

### Scenario A — Debating Scrum vs. Kanban Without Data

Team A has a Product Owner, builds features, and occasionally supports production. Half wants Scrum for stable planning; half wants Kanban due to frequent arrivals. Nobody knows urgent ratios, WIP, cycle time, or Increment cadence.

**Questions:**

1. Is there enough evidence to pick a superior framework yet?
2. Which baseline metrics/evidence should be gathered first?
3. What could a low-risk first experiment look like?

**Guidance:** Not yet. Separate features/bugs/incidents, measure flow and blockers, clarify Product Goal and feedback loops. Start by defining workflow and observing WIP/work item age over a fitting window, or set clear Sprint Goals if Scrum conditions already hold. Include hypotheses and guardrails; avoid company-wide mandates.

### Scenario B — Daily Scrum Fails to Clear a Bottleneck

A team holds crisp 15-minute Daily Scrums yet PBIs still wait four days for integration tests because one person controls environment provisioning.

**Questions:**

1. Does this prove Daily Scrum is useless or that improvement conditions are missing?
2. What leverage points are worth trialling?
3. Name one fitting metric and one guardrail.

**Guidance:** Daily Scrum helps Developers track Sprint Goal progress—it does not grant environment permissions. Trial safe test fixtures / authorized self-service or backup provisioners; track blocked duration and cycle time; guard test reliability and data permissions. If using Scrum, preserve Scrum elements without turning Daily into a manager wait-report.

### Scenario C — WIP Limits Lower Busyness Utilization

After capping WIP, Developers hold fewer In Progress tickets, yet Done PBIs rise and waits fall. Management complains "100% utilization isn't met."

**Questions:**

1. Is utilization a primary Agile goal?
2. Which metrics carry more meaning?
3. Should the WIP limit be removed?

**Guidance:** Not automatically. In variable knowledge work, maximizing active tasks inflates queues and context switching. Inspect throughput, cycle time, work item age, outcomes, quality, and incident responsiveness. Keep/tune WIP by outcomes, not busyness.

### Scenario D — Reading Little's Law

A hypothetical stable workflow averages **16 open items** and finishes **8 items/week**.

1. How many weeks average time in system does the model indicate?
2. If WIP drops to 12 with constant throughput, how many weeks?
3. Can you promise every item finishes in 1.5 weeks?

**Answers:** (1) \(16/8=2\) weeks; (2) \(12/8=1.5\) weeks; (3) no—this is an **average relationship** requiring fitting conditions and boundaries. Inspect distributions, work types, inflow/outflow, and long tails.

### Scenario E — Cycle Time Looks Better After Redefining Done

Pre-pilot, Done meant integration tests passing and release-ready. Mid-pilot, Done shifted to "code merged to main." Reports show cycle time plunging from 12 to 5 days.

**Questions:**

1. Are the two numbers directly comparable?
2. How should the metric contract adjust?
3. What level of claim is honest?

**Guidance:** No, boundaries shifted. Restore consistent measurement or recompute from raw logs tracking time to DoD-compliant/released Increments. Never claim the method cut value-delivery time in half from mismatched metrics.

### Scenario F — Trialling Scrum When the PO Cannot Decide

A team runs every Scrum event while a project manager reorders the Product Backlog monthly and refuses feedback adjustments. Reviews exist only to beg approvals.

**Questions:**

1. Was Scrum trialed under valid conditions?
2. What needs clarifying about accountability and governance?
3. What is one small organizational experiment?

**Guidance:** Product Owner accountability is likely unrespected; ritualistic events miss real empiricism. Clarify Product Goal, PO authority within investment bounds, and Review as inspection/adaptation rather than an approval gate. Trial removing one redundant approval step with guardrails and measure decision latency/flow.

### Scenario G — TDD Catches More Bugs Pre-Release

After a TDD/CI pilot, bugs caught **before** release climbed from 5 to 9 while production escapes fell from 5 to 2. The Product Owner says "code quality got worse because there are more bugs."

**Questions:**

1. How else can these two figures be read?
2. What extra data is needed before concluding?
3. Could TDD still be helpful?

**Guidance:** Rising pre-release catches often reflect better early testing rather than worse coding. Check change volume, complexity, severity, false failures, lead times, and fix durations. It is a promising signal, yet insufficient alone for causal or long-term proof.

### Scenario H — Endless Pilot Without Decisions

A team calls a practice a "six-month trial" with zero hypotheses or review checkpoints. Every cycle they say "we need more data."

**Questions:**

1. What is missing from the experiment design?
2. When is waiting for more data justified?
3. When must the team stop or change the hypothesis?

**Guidance:** Missing problem statement, predictions, sufficiency criteria, guardrails, and decision-makers. Extending is valid when samples are small or outcome lags apply—provided reasons and review dates are logged. Once enough cases run without gains or at high cost, stop or adjust instead of stalling indefinitely.

### Scenario I — Comparing Velocity Across Two Different-Product Teams

A web Scrum team reports 40 velocity points; an integration Kanban team closes 20 tickets. Management wants to impose the method of "whichever team has the bigger number."

**Questions:**

1. Do both figures share units and meaning?
2. What question should guide approach selection instead?
3. Is there a less flawed way to compare?

**Guidance:** Story points and tickets cannot compare directly, especially across different work types and products. Each team defines its own problems and baselines, trials fitting interventions, and tracks outcomes/flow/quality within crisp boundaries. Comparisons make sense only across genuinely similar workflows/items with explicit caveats.

### Scenario J — Pilot Breaks Incident Response

A support team imposes a hard WIP limit of three items with no urgent incident rule. A severe production outage sits waiting for a free slot.

**Questions:**

1. Does the flaw lie in Kanban or the trial policy?
2. What immediate action is required?
3. What is a sounder WIP/urgent policy?

**Guidance:** Policy omitted guardrails and severity triage. Respond immediately per authority, fix incident prioritization, and build transparent exceptions plus impact logging into routine WIP limits. Never delay active harm for an experiment.

### Scenario K — Team Likes It Yet Customer Outcomes Stay Flat

Under a new cadence, Developers report higher satisfaction and fewer meetings. Yet customer self-booking rates remain unchanged and partner API wait times stay high.

**Questions:**

1. What may have improved?
2. Why can you not declare whole-product success?
3. Which bottleneck warrants investigating next?

**Guidance:** Sustainability or internal experience may have improved—worth noting. Yet whole-system flow/outcomes failed to move. Inspect APIs, partner permissions, integration, and Product Backlog choices rather than adding rituals just to prove the cadence worked.

### Scenario L — Two Simultaneous Changes

A team sets WIP limits and launches a new CI pipeline on the exact same day. Four weeks later, cycle time drops 30% and regressions drop.

**Questions:**

1. Can you isolate individual contributions of WIP vs. CI?
2. How should reports frame this?
3. What if you must learn which mechanism to scale?

**Guidance:** Not from simple before–after data. Report both changes and combined results without splitting percentages. To scale wisely, trial one mechanism on another comparable scope or inspect queue waits vs. test-feedback latency with clear guardrails and context.

### Scenario M — Can Scrum and Kanban Coexist?

A Scrum Team already has a PO, Sprint Goals, DoD, and Scrum events. They want WIP limits and Daily Scrum work-item-age checks to cut unfinished work. Someone objects: "In Scrum you can't use Kanban."

**Questions:**

1. Is there any inherent conflict between these practices?
2. How should the pilot hypothesis be phrased?
3. Which Scrum elements must stay intact during evaluation?

**Guidance:** Kanban practices can support flow management inside Scrum; they are not mutually exclusive labels. Trial WIP caps for one PBI type and track cycle time/age/blockers while safeguarding Sprint Goals, Product Goal, DoD, and intact Scrum events. Never elevate WIP caps above quality or urgent incident response.

### Scenario N — Splitting One Story into Four Tickets to Raise Throughput

Pre-trial, the team counted each end-to-end PBI as one item. Mid-pilot, UI, API, SQL, and tests each counted as separate Done tickets. Throughput jumped from 6 to 18/week while usable Increments stayed flat.

**Questions:**

1. Can you claim product throughput tripled?
2. How did measurement boundaries shift?
3. Which metrics should be added?

**Guidance:** No—the unit changed. Compare end-to-end PBIs against end-to-end PBIs, or separate technical task counts from product results. Watch DoD-compliant Increments, value lead/cycle time, outcomes, and quality instead of optimizing ticket counts.

### Scenario O — Percentages vs. Percentage Points

In a hypothetical pilot, booking completion rose from **60%** to **72%**; median review wait dropped from **5 days** to **3 days**.

**Questions:**

1. By how many **percentage points** did completion rise?
2. What is the **relative percentage** increase in completion?
3. What is the **relative percentage** reduction in review wait?
4. Do the results prove the method caused the change?

**Answers:** (1) \(72-60=12\) percentage points; (2) \((72-60)/60\times100\%=20\%\) relative increase; (3) \((5-3)/5\times100\%=40\%\) relative drop; (4) no—check denominators, difficulty, concurrent changes, missing data, and guardrails.

### Scenario P — Champion Refuses to Stop a Pilot

A team trials a new coordination meeting series for six weeks. Meeting hours climbed, blockers stayed flat, and focus suffered. The sponsor insists rolling out company-wide is needed "for it to really work."

**Questions:**

1. Does current evidence support scaling or revisiting?
2. Can any useful piece be retained?
3. How do you communicate stopping without attacking anyone?

**Guidance:** Zero grounds exist to scale when pilots show no benefit. Keep whichever channel actually unblocked dependencies while cutting overlap—perhaps async or targeted attendees. Report that the hypothesis "more meetings reduce blockers" **was not supported** in observed scope and pivot/stop based on outcomes rather than judging the sponsor.

## 23. 75–90 Minute Workshop: Designing Your Own Approach-Selection Experiment

### 23.1. Shared Scenario Prompt

An Agile team builds a booking product with a Product Owner, Developers, and partial production support duties. Over six weeks:

- Key features linger in Review/Testing.
- Support bugs interrupt feature work.
- Many PRs merge at period end; integration tests break often.
- Sprint Reviews sometimes show mocks customers cannot use yet.
- Stakeholders demand more shipped features without stating a clear Product Goal.
- One Developer wants XP/TDD, one wants Kanban, and another wants stricter Scrum.

**Task:** Pick **one high-impact constraint and one primary intervention**. Design a pilot to determine whether the proposed approach is helpful, safe, and sustainable.

### 23.2. Suggested Workshop Flow

| Time | Activity | Output |
|---|---|---|
| **0–10 min** | Define Product Goal, users, risks, and urgent issues. | One target outcome and separate incident path. |
| **10–20 min** | Separate symptoms, causal hypotheses, and methods. | Evidence-backed/measurable problem statement. |
| **20–35 min** | Sketch workflow, baseline, work types; spot actionable bottleneck. | Metric contract and missing-data list. |
| **35–50 min** | Pick Scrum/Kanban/XP candidate or concrete practice. | Falsifiable hypothesis and predicted mechanism. |
| **50–65 min** | Bound scope, duration, volume, authority, and guardrails. | One-page experiment canvas. |
| **65–75 min** | Design Study/Act and refutation triggers. | Keep/adjust/stop criteria, decision-makers. |
| **75–90 min** | Cross-critique; stress-test against outages or surprises. | Refined plan and next learning step. |

**Adjust durations** to complexity; never use workshops to delay active harmful production outages.

### 23.3. One-Page Experiment Canvas

~~~text
1. CONTEXT / PRODUCT GOAL
   Key users / outcomes:
   Team, work mix, interruption level, dependencies:

2. PROBLEM
   Symptoms:
   Impact:
   Evidence and baseline:
   Unknowns:

3. CAUSE HYPOTHESIS
   Suspected cause:
   Supporting / refuting data:
   Mechanism to verify:

4. APPROACH
   Scrum / Kanban / XP / hybrid / concrete practice:
   Primary intervention:
   What stays unchanged:
   If Scrum: are accountabilities, events, artifacts/commitments intact?

5. EXPERIMENT SCOPE
   Work types:
   Workflow steps:
   Involved teams/people:
   Environment / exposure:
   Duration and expected sample count:
   Out of scope:

6. MEASURES
   Primary outcome and decision threshold:
   End-to-end outcomes:
   Quality / guardrails:
   Work item age / blocked:
   Qualitative data:
   Metric contract (start/finish/unit):

7. SAFETY AND GOVERNANCE
   Decision rights:
   Incident / release authority:
   Stop conditions:
   Personal data handling:

8. STUDY / ACT
   Predictions:
   Falsification conditions:
   Confounding variables:
   Review date / trigger:
   Keep / adjust / expand / stop:
   How lessons will be shared:
~~~

This template is merely a **thinking aid**. Brief technical trials fit on one page; high-risk changes require proportionate formal reviews and records.

### 23.4. Three Options for Group Discussion

**Option A — Flow Focus:**

> Core bottleneck is too many open bugs/PBIs waiting in Review/Test. Trial explicit workflow and WIP limits for routine bugs, protect incident channels, and measure cycle time/age/throughput and quality.

**Option B — Value & Feedback Focus:**

> Core bottleneck is slices failing to form useful Increments. Clarify Product Goal, PO rights, PBI slicing, and trial intact Scrum (Sprint Goal, Review, Retro, DoD); measure Increments/outcomes and quality.

**Option C — Engineering Focus:**

> Core bottleneck is late-caught integration bugs. Trial TDD, CI, and contract tests on the Booking module; measure test feedback time, regressions, lead time, and pipeline stability.

**There is no "single right answer"** lacking baseline reality. Learners must **explain why one option goes first and what data will test it**, never stating mere preference.

### 23.5. Complete Plan Example

**Selected problem:** Routine booking bugs sit days in Review/Test because high parallel starts delay customer fixes.

**Hypothesis:** An explicit workflow and WIP cap will cut routine-bug cycle time and age without degrading incident response or quality.

**Scope:** One team, non-critical bugs, four-week trial post-baseline, Done criteria untouched.

**Intervention:** Pull policies, team-discussed initial WIP cap, daily work-item-age checks, unblocking before pulling more bugs.

**Metrics:** Cycle time, WIP, work item age, throughput, blocked duration; test quality, incident SLAs, and user feedback serve as guardrails.

**Decision mechanism:** Team and workflow owner self-manage within bounds; PO consulted on Product Goal impact; incidents keep separate channel.

**Prediction:** Waiting times should drop. Do not promise an exact percentage until baselines settle.

**Stop point:** Incidents mishandled, quality bypassed, untrustworthy metrics, or users left unprotected.

**Study/Act:** Compare equal work types and boundaries, watch open items, log exceptions and external shifts; decide keep/adjust/stop once sufficient cases complete.

### 23.6. Stress-Test Against Four Surprise Events

**Event 1 — Production outage:** Double-booking bug erupts mid-pilot. Team must identify authorized responder, update capacity notes, and explain why outages never wait for WIP slots or Sprint Reviews.

**Event 2 — Pretty numbers from shifted boundaries:** Cycle time halves because Done shifted from "tests pass" to "code merged." Team must fix the metric contract and refuse claiming victory.

**Event 3 — Half the team ignores policy:** Reviewers keep pulling items outside policy. Team must separate **fidelity** failures from mechanism failures—clarifying authority and support without blaming one person.

**Event 4 — Concurrent CI upgrade:** Another team upgrades pipelines in week two, speeding integration tests. Team must log the confounder and avoid crediting everything to WIP limits.

### 23.7. Exercise Evaluation Criteria

A solid plan helps anyone answer:

1. **Which concrete problem** (user/flow/quality) is addressed?
2. Why does the **chosen intervention** make causal sense here?
3. What are the **hypothesis, prediction, and refutation signs**?
4. Do scope and timebox generate evidence without **widening risk**?
5. Are baseline, metric contract, outcomes/flow, and **guardrails** defined?
6. Are unfinished work, blockers, and confounders tracked?
7. Who holds **authority** to approve, stop, and decide next steps?
8. For outages, is there a **separate response path**?
9. Are **Scrum/Kanban/XP** evaluated accurately without mixing labels?
10. Can the pilot end in a real **keep/adjust/stop** decision rather than more meetings?

## 24. Checklist for Designing and Evaluating Approach-Selection Experiments

### 24.1. Before Choosing a Method

- [ ] Identified a problem impacting users, flow, or quality—not just a method label.
- [ ] Separated symptoms, causal hypotheses, and solutions.
- [ ] Understood work mix, interruption level, Product Goal clarity, risks, and dependencies.
- [ ] Have usable baseline/evidence or documented missing data explicitly.
- [ ] Clarified Product Goal boundaries and product-ordering authority.
- [ ] Avoided picking a framework just because peers use it, leadership likes it, or for certification.
- [ ] Triggered incident response first if any active harmful outage exists.

### 24.2. When Writing the Hypothesis

- [ ] Stated one **primary intervention** clearly enough to execute.
- [ ] Explained the mechanism expected to produce the result.
- [ ] Stated testable predictions and falsification conditions.
- [ ] Separated trialling **intact Scrum** from trying one ceremony like Daily Scrum.
- [ ] Separated trialling **Kanban flow policies** from merely drawing columns.
- [ ] Separated trialling **XP/TDD/CI** from merely counting test lines.
- [ ] Avoided expecting one method to solve all work types instantly.
- [ ] Tied primary outcomes directly to the mechanism.

### 24.3. When Bounding Scope and Risk

- [ ] Defined work types, workflow steps, participants, environments, and timebox.
- [ ] Ensured expected observation volume suffices for the decision.
- [ ] Specified what stays **unchanged** and external changes to log.
- [ ] Locked consistent start/finish, Done, and quality standards.
- [ ] Secured incident/urgent policies and pilot stop authority.
- [ ] Ensured trials never expose users to known bugs or skip mandatory controls.
- [ ] Clarified data, security, budget, and release rights per authority.
- [ ] Gave builders learning time and policy-feedback rights.

### 24.4. When Measuring

- [ ] Created a metric contract: unit, start/finish, source, timeframe, work types.
- [ ] Tracked **user outcomes**, end-to-end flow, quality, and sustainability.
- [ ] Defined guardrails with actions upon violation.
- [ ] Tracked work item age and blockers on open items, not just Done tickets.
- [ ] Never compared story points/velocity across teams with distinct scales.
- [ ] Never altered formulas mid-way between baseline and pilot without explanation.
- [ ] Collected qualitative feedback broadly, including dissenting voices.
- [ ] Logged sample counts, work types, staffing/CI/seasonal shifts, and outages.
- [ ] Refused calling before–after correlations hard causal proof.
- [ ] Rejected "pretty metrics" if data errors, security risks, or overload grew.

### 24.5. When Reviewing and Deciding

- [ ] Verified whether the intervention actually ran as designed or lacked org support.
- [ ] Checked results against **initial predictions**, not altered post-hoc targets.
- [ ] Inspected guardrails, tail outliers, and unfinished items.
- [ ] Distinguished local gains from whole-product outcomes.
- [ ] Stated confidence levels and small-sample/confounder limits honestly.
- [ ] Reached a clear **keep, adjust, conditionally expand, or stop** decision.
- [ ] Named owners for approval and next execution steps.
- [ ] Logged unsuccessful trials as knowledge without blaming people.
- [ ] Embedded helpful practices into workflows, coaching, and tooling.
- [ ] Re-evaluated context and guardrails before scaling elsewhere instead of copy-pasting rituals.

## 25. Key Takeaways

**Selecting an Agile approach is not a contest over which framework is most famous or ritual-heavy.** It is a decision grounded in **concrete problems, team capability, uncertainty levels, quality, and real feedback**.

Remember six questions:

1. **What must the team improve?** User value, focus, flow, quality, or decision authority?
2. **Which practices touch that constraint?** Scrum for inspect/adapt cadence and goals, Kanban for flow/WIP, XP for technical feedback and changeability—often complementing each other.
3. **How do we test safely?** Clear intervention, bounded scope, guardrails, and incident paths.
4. **What evidence informs decisions?** Baselines, metric contracts, outcomes, flow, quality, qualitative feedback, and unfinished work.
5. **What could mislead us?** Small samples, mixed work, changing multiple variables, selection bias, shifted Done rules, and quality trade-offs.
6. **What comes after the pilot?** Keep, adjust, keep testing, or stop; capture lessons and revisit as context evolves.

In **Scrum**, focus on empiricism through Product Goals, Sprint Goals, DoD-compliant Increments, and inspect/adapt checkpoints. In **Kanban**, watch Definition of Workflow, WIP, flow, and work item age. With **XP**, apply TDD, CI, refactoring, pairing, and small releases where appropriate to safeguard changeability. **PDSA** structures learning loops across approaches without hardening hypotheses into dogma.

**A successful experiment need not crown "one best method." Success means having sufficient evidence to choose a better next step, deliver valuable software more safely, and improve sustainably inside your real context.**

### Foundational References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — Agile values: individuals/interactions, working software, customer collaboration, responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — frequent delivery, collaboration, technical excellence, sustainable pace, and regular self-reflection.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Scrum Team, Scrum events, artifacts/commitments, Sprint Goal, Product Goal, Increment/DoD.
- [The Kanban Guide](https://kanbanguides.org/) — workflow, WIP, cycle time, throughput, work item age, service level expectations, and improvement.
- [Scrum.org — The Kanban Guide for Scrum Teams](https://www.scrum.org/resources/kanban-guide-scrum-teams) — guidance on applying flow practices inside Scrum.
- [DORA](https://dora.dev/) — research on software delivery performance and operational stability.
- [Lean Enterprise Institute](https://www.lean.org/) — value-stream thinking, problem solving, and evidence-based improvement.
- [The W. Edwards Deming Institute](https://deming.org/) — systems thinking, variation, and the Plan–Do–Study–Act cycle.
- Kent Beck (2004), *Extreme Programming Explained: Embrace Change*, 2nd ed. — foundational XP principles and practices.
- Nicole Forsgren, Jez Humble, and Gene Kim (2018), *Accelerate* — research on software delivery capability and organizational performance.
