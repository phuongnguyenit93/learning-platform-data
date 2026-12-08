# Lean: Making Decisions When You Have Sufficient Information

A team developing a workshop registration system just received a proposal: "We must integrate an SMS gateway immediately to confirm registrations." They could sign a contract, design database tables, and implement SMS in week one. Yet nobody knows whether learners actually need SMS, email, or simply a clear status screen. If the team commits to a vendor too early, they may pay fees and build a low-value feature; if they keep waiting for data right up until registration opens, they will lack time for security checks, integration, and release.

**Lean encourages making decisions when sufficient necessary information exists, yet not so late as to miss opportunities or cause harm.** The principle is commonly expressed as *decide as late as possible* or *defer commitment*: deferring **hard-to-reverse commitments** while actively learning, keeping viable options open, and deciding before the latest point where execution remains responsible (*last responsible moment*).

That **does not mean deferring every decision**. Some things must be decided right away to protect data, meet legal obligations, or preserve dependent schedules; reversible choices can be decided quickly, implemented small, and learned from feedback. The goal is **reducing waste from picking solutions in the dark**, not replacing product delivery with endless meetings.

This lesson belongs to the **AGILE_DEVELOPMENT** module, aiming for adaptive software development through early feedback, incremental value delivery, and continuous improvement. Practices around user stories, backlogs, Scrum, Kanban, XP, and workflow measurement provide the means to **learn enough before committing**, make transparent decisions, and adjust when data changes.

## 1. Learning objectives

After this lesson, you can:

1. Explain why Lean encourages **deferring hard-to-reverse commitments** without encouraging procrastination.
2. Distinguish **start of discovery**, **commitment decision point**, **start of implementation**, and **real feedback point**.
3. Identify reversible decisions, hard-to-reverse decisions, high switching-cost decisions, and urgent-consequence decisions.
4. Determine what information is **sufficient to decide** instead of waiting to "know everything."
5. Set **decision milestones and trigger conditions** based on lead time, dependencies, cost of delay, and risk.
6. Use small experiments, prototypes, vertical slices, option-preserving design, and observational data to reduce uncertainty.
7. Collaborate across Product Owner, Developers, Scrum Master, and stakeholders on product, technical, and process decisions.
8. Evaluate a workshop scenario from request to decision, calculate scenarios, and extract lessons through practice exercises.

## 2. Lean principle: defer commitment, do not defer learning

Among the Lean Software Development principles, *decide as late as possible* emphasizes the benefit of **preserving choice** while important information will soon be uncovered. An early decision can create **rework costs** when initial assumptions prove wrong. Conversely, excessive delay can cause **waiting costs, lost opportunities, accumulating risk**, and leave the team without time to build properly.

### 2.1. Four milestones not to conflate

| Milestone | Meaning | Workshop registration example |
| --- | --- | --- |
| **Start of discovery** | Identify problem, risks, and unanswered questions | Interviewing learners about not knowing their status |
| **Commitment decision** | Pick an option or rollout condition with significant switching cost | Signing an SMS contract or choosing email for phase one |
| **Start of implementation** | Execute work to create an Increment or fulfill obligations | Integrating notifications, writing tests, checking data rights |
| **Real feedback** | Observe working software and user outcomes | Counting follow-up questions, checking if learners grasp status |

These four milestones may sit close together for small changes. For vendor contracts, data design, or infrastructure, they can span weeks apart.

**Learn early, commit on time, deliver value continuously** is a far better framing than "leave everything until the last minute."

### 2.2. Last responsible moment

The *last responsible moment* is **the latest point at which the team still has enough time, capacity, and fallback options to decide and execute safely**. Past that threshold, waiting further can forfeit opportunities or force compromises in quality.

There is no universal "day N of a project" for every decision. It depends on:

- **Deadline when results are needed:** registration open date, contractual obligation, rollout window.
- **Actual lead time:** discovery, procurement, development, review, testing, deployment.
- **Uncertainty level:** what crucial unknowns remain, when new information will arrive.
- **Reversibility:** does reversing lose data, incur penalty fees, or require major effort.
- **Harm of delay:** active security bug, lost revenue, legal risk.
- **Fallback capability:** can the team switch to a simpler option if an experiment fails.
- **Estimate reliability:** holidays, third-party dependencies, workload variability.

### 2.3. Misconceptions to clear away

- **Wrong:** "Undecided means nothing needs doing yet." **Right:** the most important work may already be underway: interviews, experiments, slicing, or designing boundaries that keep options open.
- **Wrong:** "As long as more data exists, keep waiting." **Right:** wait only if incoming data can **change the choice** and its value exceeds the risk of delay.
- **Wrong:** "Lean says decide everything as late as possible." **Right:** decide early on urgent risks, hard-to-recover late items, or mandatory duties; defer unnecessary commitments.
- **Wrong:** "Once decided, it cannot change." **Right:** use new evidence to adapt, while explicitly recording switching costs and decision accountability.
- **Wrong:** "Keeping multiple options means implementing all of them." **Right:** one can preserve **viable technical options** without paying the full build cost for every one.

## 3. Classifying decisions before choosing timing

Not every decision warrants the same research depth.

### 3.1. Easily reversible decisions

Examples:
- Testing phrasing on a registration button for a small user group.
- Reordering two survey questions.
- Changing layout of an internal dashboard when easily undone.
- Testing a Kanban WIP limit for a short period.

If impact is small, reversal cost is low, and users face no notable risk, the team can **decide quickly, implement small, observe, and adjust**. No multi-tier approval board is needed.

### 3.2. Hard-to-reverse decisions

Examples:
- Signing a platform contract with long-term lock-in and heavy exit fees.
- Choosing a data model making later migration costly and risking data loss.
- Committing a public release date to partners when dependencies remain unconfirmed.
- Designing personal-data storage in ways hard to alter due to legal requirements.
- Migrating all users to a new login flow without a rollback plan.

These decisions usually require **experiments, dependency checks, fallback plans, and clear owners**, along with a firm decision deadline.

### 3.3. Decisions that must happen early due to harm if delayed

Do not postpone:
- Blocking a vulnerability actively exposing data.
- Restoring an outage causing ongoing harm.
- Meeting immovable legal or safety deadlines.
- Scheduling a security assessment if it is a release prerequisite.
- Starting partner discussions when partner turnaround takes long.

Here the Lean principle does not justify waiting for perfect proof. The team can make an **immediate risk-mitigation decision**, then keep learning toward a sustainable solution.

### 3.4. Decision strategy matrix

| Impact / Reversibility | Easily reversible | Hard to reverse |
| --- | --- | --- |
| **Low impact** | Decide fast, test small, review | Assess switching cost, run bounded trial before committing |
| **High impact** | Run controlled trial, set guardrails and rollback | Gather evidence early, assess risk/dependencies, set deadline with buffer |
| **Currently causing severe harm** | Prioritize response, contain impact | Prioritize safety decision with accountable owner; do not wait for long studies |

This is a **practical framework**, not a mandatory Lean table. "Easily reversible" must be assessed technically as well as across **user trust, contracts, privacy, and operating costs**.

## 4. How much information is "sufficient"?

The hardest question is not "do we have lots of data?" but **"What information could change our choice, and if unknown, what is the risk of deciding now?"**

### 4.1. Distinguishing three kinds of information

| Information type | Example | Meaning for the decision |
| --- | --- | --- |
| **Mandatory before deciding** | Seat confirmation rules, data protection obligations, contract deadlines | Missing it risks an invalid or wrong decision |
| **Helpful and gatherable early** | Which notification channel learners truly need; vendor integration fit | Gather via interviews, prototypes, or small trials |
| **Learnable later via safe changes** | Which notification color reads better in live context | Avoid stalling everything for minor details |

Keep **certainty proportional to consequence**. A quick UI button wording only needs sufficient data; a payment-processing mechanism demands far deeper scrutiny.

### 4.2. Minimum decision checklist of questions

1. **What exact decision must be made?** Avoid vague labels like "choose the best tech."
2. **What viable options exist?** Include simpler options or doing nothing yet.
3. **What are success criteria and unbreachable risks?**
4. **What unknown could reverse the ranking of options?**
5. **Is there a cheaper, faster way to learn than building everything?**
6. **What is lost by waiting one more week?**
7. **By what date must we decide to leave enough time to implement and verify?**
8. **Who owns the decision and who must be consulted?**
9. **What conditions would trigger revisiting the decision?**

A responsible decision can state: "We aren't 100% certain, yet we know the key risks, have a fallback path, and have an option aligned with goals; waiting further is unlikely to change the choice." That is **sufficient information**, not absolute certainty.

### 4.3. Distinguishing facts, assumptions, and judgment

Example:

- **Observed fact:** 12 out of 20 trial users asked follow-up questions about registration status.
- **Assumption:** adding SMS will substantially cut follow-up questions.
- **Judgment:** testing clearer on-page status before signing an SMS contract is a sensible option.
- **Missing piece:** do other users need notifications when not looking at the page?

Labeling types of information keeps teams from presenting personal opinions as empirical proof.

## 5. Value of information and cost of delay

### 5.1. Why learning more can pay off

Suppose two solutions both appear to meet needs. If a small test reveals one fits far better, the team avoids integration, maintenance, or data-migration costs of the worse option.

**Value of information** is not merely the count of reports read. Value comes from whether **the information can improve the decision** and prevent costly wrong choices.

An experiment may be worth doing if:
- The question genuinely affects the choice.
- An answer can arrive before the decision deadline.
- Trial cost is proportional to the consequence of choosing wrong.
- Results can be measured reliably enough for the decision.
- It introduces no unacceptable quality, privacy, or safety risks.

### 5.2. What is cost of delay?

**Cost of delay** is value or opportunity lost when delivering results or making decisions is delayed. It can include:
- Users continuing to struggle and rely on manual workarounds.
- Support and bug fixing continuing to drain capacity.
- Missing a launch window, partner commitment, or market milestone.
- Continuing exposure to data, security, or compliance risk.
- Losing chances for real feedback to tune the solution.

Not all costs reliably convert to currency. Teams can use **impact level, evidence, and time bounds** instead of inventing fake precise numbers.

### 5.3. A thinking formula, not a decision machine

A simple trade-off check:

~~~text
Potential benefit of waiting longer
    = lower risk of wrong choice + preserved pivot ability

Potential cost of waiting longer
    = delayed value + risk of missing deadline
    + opportunity cost + unmitigated risk exposure

Wait when incoming information is likely to shift
the choice enough to outweigh waiting costs and risks.
~~~

This is a **qualitative discussion frame**. No such calculation replaces mandatory security, legal, or human-impact reviews.

### 5.4. Hypothetical quantitative example

A team weighs integrating SMS right away vs. testing clear on-screen notifications first:

- Committing to SMS integration immediately could incur **12 person-days**.
- A prototype and small trial cost **3 person-days**.
- If the test shows SMS is unneeded, the team avoids most of those 12 person-days.
- Yet if waiting three days misses a key contractual milestone, actual cost could outweigh saved effort.

**Sensible conclusion:** ask how much time remains before deadline, which scenarios truly need SMS, the cost of a three-day slip, and whether the trial can distinguish options. You cannot conclude "always test for three days" simply because 3 is less than 12.

### 5.5. Expected value example with explicit assumptions

Suppose a team is torn between solutions A and B. Based on preliminary **assumed** estimates, choosing wrong could cause **20 extra person-days** of rework, with a self-estimated **30%** probability. Preliminary expected loss is:

~~~text
Estimated expected loss = 0.30 × 20 = 6 person-days
~~~

A 2-person-day test is **worth considering**, not automatically worth running: the test must detect wrong choices reliably enough, aside from waiting costs and schedule limits.

If the test only distinguishes details irrelevant to the choice, **the value of information may be near zero**. These percentages are hypothetical illustrations of thinking, not real forecast data.

## 6. Determining decision milestones from lead time and risk

### 6.1. One way to estimate the latest commit point

If steps must run **sequentially**:

~~~text
Latest decision milestone
    ≈ Target result date
      − procurement/integration time
      − testing/acceptance time
      − appropriate buffer
~~~

Suppose a team must be ready before launch day. Based on currently known estimates and dependencies:
- Vendor integration after signing: **10 working days**.
- Safety review and post-integration verification: **5 working days**.
- Risk buffer: **3 working days**.

If sequential, the team must decide **at least ~18 working days before the target result date**. This is an **estimate with assumptions**, excluding holidays and scope changes.

Do not mechanically treat 18 working days as 18 calendar days. If steps can overlap, it may shrink; if vendor delays or dependencies exist, the decision may need to happen earlier.

### 6.2. Decision point differs from start of learning

If signing must occur before the 18-working-day mark, the team should launch info-gathering activities **beforehand**:
- Confirm which users need messages when off-app.
- Prototype two ways of communicating status.
- Ask vendors about security, limits, and pricing.
- Test a notification flow decoupled from a specific vendor.
- Define a fallback if integration cannot finish.

A Lean team can be **highly proactive early on** even while keeping final commitment open.

### 6.3. Three trigger conditions to monitor

| Trigger | Example | Action |
| --- | --- | --- |
| **Evidence-based** | Enough feedback confirming SMS need when users go offline | Lock in option per agreed criteria |
| **Time-based** | 18 working days left before target date | Decide using best available data and fallback |
| **Risk-based** | Duplicate confirmation bug appears in production | Respond immediately; do not wait for notification study completion |

Setting time triggers **alongside** evidence triggers prevents "waiting forever for perfection." Risk triggers protect users even when initial plans allow waiting.

## 7. Keeping multiple viable options without building all of them

One way to avoid premature commitment is **set-based thinking/design**: explore several options within a bounded period, eliminate unsuitable ones as evidence arrives, and converge when needed.

### 7.1. Notification options example

| Option | Potential value | Key uncertainty | Cheap test |
| --- | --- | --- | --- |
| **A. Clear on-page status** | Learners check status when opening page | Enough for users who don't return to page? | Prototype, trial observation |
| **B. Email** | Users get updates without visiting site | Inbox delivery, status clarity | Small-scope test send, content check |
| **C. SMS** | Reaches users off email/app | Opt-in consent, cost, security, integration | Demand check, vendor review, bounded tech test |
| **D. No new channel; improve review workflow** | Removes need to ask follow-up questions | Does demand stem from slow processing, not channel? | Observe coordination and response times |

The team does not have to fully build all four. They can:
- Expose the same **business status** through an easily modifiable UI layer.
- Decouple **seat-confirmation rules** from **notification channels**, avoiding locking business logic into SMS.
- Test low-cost, easily reversible options first.
- Add extra channels later if users genuinely need them.

### 7.2. Option-preserving design

Supporting techniques:
- **Clear module boundaries:** status determination does not depend directly on individual notification channels.
- **Interface/adapter:** describe notification sending at a boundary where providers can swap.
- **Feature flags:** toggle or roll out gradually when backed by proper management and rollback.
- **Extensible data fields:** avoid locking business rules into one choice while credible scenarios remain open.
- **Automated tests:** protect core behavior when swapping solutions.
- **Short experiments:** validate technical or UX questions before large commitments.

However, designing for optionality **also has costs**. Do not build intricate abstractions for ten hypothetical vendors with no reason to exist. Preserve optionality only where **likelihood of need and switching cost are significant**.

### 7.3. Convergence points must have criteria

The team can eliminate an option when:
- It fails privacy, safety, or legal standards.
- It cannot finish within the required window.
- Operating costs and risks outweigh expected benefits.
- Trial data shows a simpler approach meets the need well.
- An external dependency renders it unviable.

Once dropped, document **why** so the same debate does not restart from scratch next Sprint.

## 8. Learning fast through small tests before large commitments

### 8.1. Pick the question to answer, not just a feature to demo

A good test starts from a question:
> "Do learners send follow-up messages because they misunderstand status or because they get no updates after leaving the page?"

Two causes lead to two different solutions. Asking only "Do you want SMS?" invites bias toward wanting free extra features.

Testing can include:
1. Interviews about **real past experiences**, not just asking what users like.
2. Observing a sample of users completing registration with clearer messages.
3. Measuring rate of accurately understanding status and follow-up question count.
4. Testing accurate status updates and access permissions.
5. Gathering input on offline or delayed-notification situations.
6. Locking the decision against pre-published criteria.

### 8.2. Testable hypothesis template

~~~text
DECISION TO SUPPORT:
Must SMS integration be included in version one?

HYPOTHESIS:
Clear status messages and email where appropriate suffice for
most learners to understand results in the test flow.

AUDIENCE:
Trial learners, including infrequent email users.

EXPERIMENT:
Have users register with the prototype and
observe how they interpret status and next actions.

DATA TO RECORD:
Correct understanding count, follow-up questions, notification errors,
users needing updates when off-app.

GUARDRAILS:
No over-confirmed seats or personal data leaks.

DECISION MILESTONE:
Before mandatory deadline for integration, testing, and release.

HOW RESULTS WILL BE USED:
If offline need is substantial, thoroughly evaluate SMS;
if not, prioritize a simple extensible option.
~~~

The example above does not propose a universal percentage threshold. Teams must set criteria matching goals, risk level, sample representativeness, and error consequences.

### 8.3. Do not confuse trials with conclusive proof

If 8/10 trial users understand the status, the team has an **initial signal**, not proof that exactly 80% of all users will understand. Check how users were sampled, whether edge cases went untested, and whether multiple variables changed together.

Qualitative data points to **causes worth investigating**; quantitative metrics aid tracking when definitions and sample sizes fit. Decisions may still happen with remaining uncertainty, yet **record the uncertainty** rather than turning guesses into facts.

## 9. A Lean decision process with an endpoint

### 9.1. Illustrative decision flow

~~~mermaid
flowchart TD
    A[Identify problem and decision needed] --> B[Classify consequences and reversibility]
    B --> C{Ongoing harm or urgent obligation?}
    C -->|Yes| D[Decide immediately to protect users and mitigate risk]
    C -->|No| E[List options and missing assumptions]
    E --> F[Set sufficient-info criteria and decision deadline]
    F --> G{Can new info reverse the choice?}
    G -->|No| H[Decide on existing evidence]
    G -->|Yes, time allows| I[Run small test, keep viable options open]
    I --> J[Evaluate data and cost of continuing to wait]
    J --> K{Sufficient evidence or deadline reached?}
    K -->|No| I
    K -->|Yes| H
    D --> L[Execute and verify results]
    H --> L
    L --> M[Compare against hypothesis, update backlog, learn]
~~~

Test loops must have **timeboxes and stop criteria**. If every failure leads to demanding one more test without altering decisions, the team may be dodging accountability for choosing.

### 9.2. Nine practical steps

1. **Name the specific decision.** E.g., "commit to an SMS vendor for release one?"
2. **Identify who is accountable.** Who decides product value, security constraints, technical design?
3. **List 2–4 genuinely viable options.** Avoid listing two token extremes.
4. **Assess reversibility, impact, and deadline.**
5. **List assumptions that could reorder options.**
6. **Define sufficient info and cost-appropriate collection methods.**
7. **Set the decision milestone before the last responsible moment**, with an owner tracking it.
8. **Decide, deliver a small slice, keep quality, and observe live use.**
9. **Compare results, update decisions/backlog, and share learnings.**

### 9.3. Minimum decision record template

| Field | Question |
| --- | --- |
| **Decision ID** | How to find this decision again? |
| **Problem and goal** | Why must we decide; tied to which user/value? |
| **Options** | What else could be chosen besides the proposed option? |
| **Current info** | What is observation vs. assumption? |
| **Critical uncertainty** | What new info could change the decision? |
| **Risks and non-negotiables** | What cannot be traded off? |
| **Decision deadline** | By when is there still time to implement safely? |
| **Owner** | Who decides, who must be consulted? |
| **Decision and rationale** | Why was this option selected at that time? |
| **Review triggers** | What data or event requires changing course? |

The template only needs enough clarity for decisions to be **traceable**, without turning into heavy paperwork slowing down small changes.

## 10. End-to-end scenario: choosing a workshop confirmation method

### 10.1. Hypothetical context

A team is building a workshop registration product. The **Product Goal** is for learners to find open sessions, submit requests, and understand outcomes, while coordinators control capacity accurately.

In a meeting, marketing proposes:
> "We must have SMS from release one because it looks professional and big clients will love it."

Developers note SMS integration requires:
- Evaluating and signing a vendor contract.
- Checking messaging opt-in rules and contact data policies.
- Integrating APIs, testing retries, handling duplicate notices.
- Setting up incident monitoring and cost caps.
- Handling cases when the vendor is slow or down.

Trial users, however, say their biggest worry is **confusing "request received" with "seat confirmed."**

### 10.2. Separating problem from solution

| Level | Statement | Information type |
| --- | --- | --- |
| **User problem** | Learners don't know if a seat is secured or pending | Verifiable, measurable via testing |
| **Solution hypothesis** | SMS will help learners understand and trust results | Unproven |
| **Alternative solutions** | On-page status, email, improved review workflow | Needs comparison |
| **Constraints** | No false confirmations, no data leaks, contact consent compliance | Must be protected |
| **Decision** | Commit to SMS integration in wave one or not? | Made after weighing evidence and deadlines |

Skipping this separation makes it easy to treat "add SMS" as a fixed requirement, when the problem might be solved at lower cost and risk.

### 10.3. Plan to learn before committing

**Assumption-discovery week:**

1. Product Owner clarifies user segments, desired behaviors, and UX requirements.
2. Developers propose a technical design decoupling enrollment status from notification channels.
3. Build a prototype with explicit "received" and "confirmed" states.
4. Have users walk through registration and explain outcomes aloud.
5. Note situations where users leave the app and truly need alerts.
6. In parallel, check contracting lead times, integration, and legal rules for SMS.
7. At the decision milestone, Product Owner and team review against the Product Goal and risks.

**Key Lean takeaway:** the team **does not wait for research to finish before starting everything**. They can build the registration slice and verify capacity accuracy before committing to a paid notification channel.

### 10.4. Illustrative data to support the decision

In a **hypothetical** small trial:

| Signal | Initial notification version | Clarified status version |
| --- | ---: | ---: |
| Trial users | 20 | 20 |
| Correctly understood "pending confirmation" | 9 | 16 |
| Had to message organizers | 11 | 4 |
| Needed alerts after leaving page | Not clearly asked | 6 cases noted |
| Duplicate confirmation scenario | Unverified risk | Needs independent testing |

Corresponding observed rates: comprehension rose from **45% to 80%** and follow-up questions dropped from **55% to 20%** across the two trial groups. One must not claim the UI change **was the sole cause**, given small samples and potential user differences.

Initial evidence suggests **clarifying status helps**, yet six off-page alert cases show **channel, frequency, and timing** still need exploring. The team may test email first or enable SMS only for a narrow verified case rather than signing a broad contract immediately.

### 10.5. Making a conditional decision

A decision can be recorded:

> **Provisional decision:** Release one will prioritize clear on-screen status, email where fitting workflow, and capacity controls. Do not commit to full-user SMS integration yet. Keep notification integration boundaries swappable across providers.
>
> **Rationale:** The primary verified issue is status misunderstanding; current data does not yet prove SMS is the highest-value option.
>
> **Review triggers:** Through ongoing testing, if target users frequently need off-app alerts or a service obligation requires it, evaluate SMS covering security, cost, opt-in consent, and timelines.
>
> **Boundary:** Never compromise seat-confirmation rules or data protection under any circumstances.

This is an **illustrative scenario choice**, not advice that real products should pick email over SMS. If mandatory business deadlines for SMS exist alongside sufficient data, the decision must adjust accordingly.

### 10.6. Learning from delivered results

After releasing an Increment meeting Definition of Done, the team tracks:
- Rate of learners accurately understanding status.
- Registration completion rate, follow-up question counts.
- Duplicate confirmation bugs, data disclosures, or wrong messages.
- Coordinator time spent processing and confirming requests.
- Feedback on offline or reminder scenarios.

If email and UI satisfy demand, not building SMS avoided waste. If users truly need SMS, an adaptable architecture lets the team decide next with better data.

## 11. Not just product: technical and architectural decisions

### 11.1. When to decide early?

Some architectural choices carry **very high late-change costs** or immediately affect safety:
- Authorization mechanisms and personal-data boundaries.
- Rules preventing over-capacity confirmations.
- Backup/recovery for critical data.
- Mandatory audit or compliance conditions.
- Fallback behavior when critical components fail.

Teams must evaluate risks early while avoiding needless complexity. For instance, define the **no-duplicate-confirmation invariant** from day one, without necessarily picking an entire multi-year notification platform yet.

### 11.2. When to keep technical options open?

Suppose the team does not yet know how high registration traffic will scale. One approach:
1. Identify **currently known load and correctness requirements**.
2. Use a simple architecture sufficient to meet them, backed by monitoring and tests.
3. Design clean boundaries so components can be optimized or swapped when metrics show need.
4. Commit to specialized infrastructure only when bottlenecks, costs, and migration paths are clear.

Do not spend multiple Sprints building a complex distributed system before demand exists just because "it might get huge later." Yet do not wait for production to crash under load before testing capacity.

### 11.3. Short Architecture Decision Record (ADR)

~~~text
ADR-07: Notification channels for workshop registration

Context:
Users misunderstand status; off-app notification demand remains unclear.

Current decision:
Keep status logic channel-independent; defer long-term SMS contract.
Use a simple notification method meeting required checks.

Options considered:
UI status, email, SMS, approval workflow improvements.

Evidence and assumptions:
Small trial shows clearer UI messages cut follow-ups;
full user base's off-app alert need remains unknown.

Risks:
Delayed updates, contact consent, vendor cost, duplicate sends.

Review triggers:
Offline need verified or mandatory contract deadline arrives.

Decision-makers and consultants:
Product Owner on value priority;
Developers and security specialists on design/constraints.

Review date:
Before integration cutoff leaving sufficient build and test time.
~~~

An ADR does not decide on behalf of the team. Its value lies in **preserving context and assumptions**, so when decisions evolve, future teammates understand why the initial choice was made.

## 12. Combining with Scrum, Kanban, and XP

### 12.1. Scrum: each Sprint is a chance to learn and adapt

In Scrum:
- **Product Goal** clarifies the target product state, avoiding optimizing irrelevant solutions.
- **Product Backlog** is ordered and updated as new evidence emerges.
- **Sprint Planning** selects a valuable Sprint Goal and decides based on known info.
- **Daily Scrum** helps Developers inspect progress toward the Sprint Goal, spot blockers, and adapt plans.
- **Sprint Review** inspects the Increment, context, and feedback to adapt the Product Backlog.
- **Sprint Retrospective** helps review decision-making, collaboration, and test improvements.

**Product Owner** is accountable for maximizing value and effective Product Backlog management; **Developers** own technical plans, quality, and the Increment; **Scrum Master** enables effective Scrum practice. Do not treat the Product Owner as unilaterally dictating technical details or Developers as replacing product prioritization.

**Note:** Scrum does not require every decision to wait for Sprint Review. When evidence warrants an early decision to protect users, the team must adapt appropriately.

### 12.2. Kanban: keeping flow transparent under uncertainty

Kanban supports by:
- **Defining workflow** with clear start/end points.
- Visualizing **discovery/experiment** and **delivery/implementation** items if both need coordination.
- **WIP limits** to avoid opening too many experiments or changes simultaneously.
- **Work item age** and blocked flags to spot stalled decisions or tests.
- **Cycle time, throughput, SLE** to gauge completion capability without equating it to value.
- Clear **expedite** policy for genuinely urgent incidents.

If a team "keeps options open" by launching three giant builds concurrently, rising WIP slows everything. Lean and Kanban alike suggest **test enough to learn, then finish useful parts** before expanding.

### 12.3. XP: lowering pivot cost through technical quality

**Test-driven development**, **pair programming**, **continuous integration**, **refactoring**, and simple design support safe changeability:
- Regression tests allow swapping options without breaking existing rules.
- Frequent integration surfaces issues early.
- Intentional refactoring keeps code modifiable as understanding grows.
- Pairing checks technical assumptions and shares knowledge.
- Small-slice releases gather feedback before the next commitment.

XP **does not replace** product decision accountability or security controls. Yet when change costs drop, teams can **defer heavy design commitments** while still delivering value incrementally.

### 12.4. Connecting to user stories and backlogs

A user story expresses **who needs what and why**; it does not prescribe a solution. For example, "learners want to know their status" can be served by several UI/channel choices. Product Backlogs let the Product Owner reorder as data clarifies value.

A Product Backlog item can represent a **learning experiment** with clear questions and completion criteria, yet discovery outcomes must not be presented as shipped user functionality. Distinguish **what was learned** from **which Increment met Definition of Done**.

## 13. Distinguishing responsible deferral from indecision and unfinished work

### 13.1. When deferring is sensible

- A specific question exists that can change the choice.
- A cost-proportional data-gathering activity has an accountable owner.
- A decision milestone exists prior to the last responsible moment.
- Viable options are identified.
- Delay risk sits within acceptable limits.
- Independent valuable pieces still ship and collect feedback.
- Experiment stop criteria are clear enough to avoid endless research.

### 13.2. When deferring becomes waste

- Nobody holds final decision authority.
- The team keeps demanding more data without explaining how it alters the choice.
- Evidence is clear enough yet people avoid taking responsibility.
- A lingering dependency blocks all work.
- No deadline, owner, or review conditions exist.
- Decisions stall until no time remains for testing and safe release.
- "Keeping options" is misread as pre-building every option, inflating cost and WIP.

### 13.3. Quick recognition table

| Statement | Likely nature | Useful response |
| --- | --- | --- |
| "Unsure if email suffices; trial finishes Thursday, contract cutoff in two weeks." | Planned deferral | Track experiment and decision milestone |
| "Keep researching, not sure when it ends." | Open-ended indecision | Define unknowns, sufficiency criteria, hard cutoff |
| "Sign SMS now because competitors have it." | Speculative early commitment | Ask about need, impact, contract, alternatives |
| "Bug is losing data but let's survey customers first." | Dangerous delay | Trigger immediate incident response, mitigate risk |
| "Build SMS, email, and push so we don't have to choose." | WIP/cost spike from misreading optionality | Keep design boundaries, test hypotheses, converge conditionally |
| "This small feature is easy to undo; ship trial with guardrails and measure." | Controlled fast decision | Clarify rollback, quality, and learning metrics |

**Never use "Lean" to hide tough accountability questions.** Decisions need an owner, evidence, timing, and result verification.

## 14. Measuring whether decision-making is improving

No single KPI measures how "Lean" decisions are. Useful signals must be read alongside user value, quality, cost, and waiting time.

| Signal | Question | Caution |
| --- | --- | --- |
| **Time from problem recognition to decision** | Are we waiting too long? | Fast does not equal right |
| **Reversed decisions and causes** | Committing too early, or learning and adapting? | Reversing is not always failure |
| **Rework cost from wrong assumptions** | How much work was discarded due to early commitment? | Cost estimates may be incomplete |
| **Dependency wait time** | What work sits idle awaiting a decision? | Distinguish valid data waits from bottlenecks |
| **Experiment and delivery WIP** | Is too much work open simultaneously? | Cutting WIP alone does not create value |
| **Cycle time and throughput** | Is workflow improving? | Depends on workflow definitions |
| **Rate of validated hypotheses** | Are we learning things that shift priority? | More tests do not guarantee better |
| **Product outcomes** | Are users completing tasks better? | Must verify sample and context |
| **Quality guardrails** | Did data bugs, access errors, or incidents rise? | Never sacrifice safety for speed of decision/delivery |

For example, cutting vendor-selection time from four weeks to two days only to switch vendors repeatedly later is no clear improvement. Conversely, spending three weeks validating a key assumption can pay off if it avoids a huge commitment without missing deadlines.

### 14.1. Post-decision review questions

After a product cycle, a team can ask:
1. Which assumption mattered most and what data changed our view?
2. Was any decision **locked too early**, causing heavy rework?
3. Was any decision **locked too late**, losing opportunity or forcing quality cuts?
4. Did we wait for key data or chase nonexistent certainty?
5. Could a smaller test have revealed this sooner?
6. In a similar situation next time, how should **milestones and decision owners** change?

## 15. Common mistakes and how to adjust

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Mistaking principle for "as late as possible literally" | Missed deadlines, lost chances, rising risk | Use last responsible moment and realistic buffers |
| Equating "solution undecided" with "do nothing" | Slow learning, slow Increment delivery | Run discovery and independent slices early |
| Signing long-term contracts on assumptions | High switching cost and waste | Gather proportional proof, check terms and alternatives |
| Waiting for data impossible to obtain pre-release | Decisions hang indefinitely | Separate pre-launch essentials from safe post-launch learning |
| Building multiple full options in parallel | Rising WIP, slow delivery | Bounded set-based exploration, no full parallel builds |
| No clear owner | Endless re-arguing the same question | Clarify product, technical, and compliance authority |
| Skipping recording assumptions or review triggers | New evidence fails to drive action | Use concise decision logs / ADRs |
| Treating speculative scores as exact truth | False sense of quantitative proof | Record sources, uncertainty ranges, and risks |
| Treating small-sample trials as universal law | Premature broad rollout causing bugs | Respect data limits, stage rollouts, keep guardrails |
| Preserving options via over-abstracted architecture | Slow development, hard maintenance | Keep boundaries at high-value risk points, avoid imaginary futures |
| Delaying fixes for severe bugs | Harm to users, data, trust | Prioritize immediate mitigation and protective decisions |
| Dropping tests to meet commit dates | Quality drops, rework ensues | Set decision cutoffs early enough for DoD, testing, and release |
| Watching only deadlines, ignoring cost of delay | Deciding too late or too soon | Weigh info value against losses from waiting |
| Measuring only decision speed | Fast yet aimed at wrong goals | Evaluate outcomes, quality, and switching cost |
| Not updating backlog after feedback | Continuing on stale assumptions | Set checkpoints, re-prioritize, communicate transparently |

## 16. Practice exercise: timely decisions in an Agile team

### 16.1. Context and facts

A team is about to open workshop registration. The Product Goal is for learners to find open sessions, register, and understand results.

Three proposals exist:
- **A:** improve on-page status, estimated effort **4 person-days**.
- **B:** integrate email for certain status changes, estimated effort **7 person-days**.
- **C:** sign vendor and integrate SMS, estimated technical effort **12 person-days**, excluding negotiations and extra reviews.

**Purely illustrative** assumptions:
- Safe working registration is needed **25 working days** from now.
- Option C—counting contracting, build, test, and buffer—needs **18 working days** after decision if sequential.
- A user observation round to clarify alert needs takes **3 working days**.
- Stakeholders want to "lock in C now for peace of mind."
- There is no proof SMS matters more than clear on-page status.
- A latent bug risks **confirming two people for the last single seat**, not yet adequately tested.

### 16.2. Task A — Classify decisions (10 minutes)

For each item, identify **easy/hard to reverse** and **decide early vs. can wait**:

1. Wording of the "received" message on screen.
2. Signing a long-term SMS contract with heavy exit fees.
3. Rule preventing over-capacity seat confirmations.
4. Picking a secondary color on an experimental screen.
5. Deciding before an immovable contractual deadline.

Write **rationale** based on consequences, switching costs, and when new data arrives. Do not use rules like "technical always waits" or "business always decides now."

### 16.3. Task B — Calculate the decision window (10 minutes)

Per section 16.1, option C needs 18 working days after decision to finish safely, with 25 working days until needed.

Questions:

1. **At latest, after how many working days from now** must C be decided to keep 18 working days?
2. If running a three-working-day experiment starting today, how many working days remain before the latest decision point?
3. Can we conclude "definitely pick C" simply because time allows?
4. If the vendor reports needing 10 extra working days that cannot shrink, what must change?

**Hint:** slack before the latest decision milestone is **25 − 18 = 7 working days**. A three-day test leaves **4 working days** before that milestone assuming no surprises. If lead time jumps 10 days to 28 days, **25 − 28 = −3**, meaning approach C no longer fits the current plan; revisit solution, scope, milestone, or fallback—do not drop testing.

### 16.4. Task C — Pick what to learn (15 minutes)

Propose a small experiment answering:

> "Which notification helps learners accurately understand their status without asking follow-ups?"

Requirements:
- Trial users and context.
- Two options showing observable difference.
- How behavior is recorded, not just liking ratings.
- Success signals and data limits.
- Guardrails on permissions and data.
- How results inform A/B/C.
- Decision milestone no later than the calculated window.

### 16.5. Task D — Handling conflicting priorities (15 minutes)

On day two, Developers spot the bug that can double-confirm a single seat while marketing pushes to sign SMS.

Write a short decision clarifying:
1. What needs **immediate inspection or fixing** due to user risk?
2. What can continue testing to **keep options open**?
3. Who owns product value decisions and who owns technical solutions?
4. Should any work stop or reorder?
5. When must the SMS decision happen?
6. How to update stakeholders without promising unverified dates?

### 16.6. Task E — Calculating and interpreting value of information (10 minutes)

A team **assumes** picking the wrong technical option has a 25% likelihood, causing 16 person-days of rework; a small trial costs 2 person-days.

1. Compute preliminary expected loss without extra info.
2. Is there enough data to assert the trial should always run?
3. If the trial cannot distinguish the two options, what is the real value of information?
4. If a two-day delay misses a crucial opportunity, how might the decision change?

**Hint:** 0.25 × 16 = **4 expected person-days** under the assumptions. You must know how reliable the test is, cost of delay, and other constraints before comparing against 2 person-days. Never turn that multiplication into scientific proof of an unverified 25% probability.

### 16.7. Task F — Write a decision record (10 minutes)

Record the intended decision covering:
- User goal.
- Options and risks.
- Known evidence and remaining unknowns.
- Immediate learning activity.
- Final decision milestone.
- Accountable owner.
- Rationale for choice.
- Review triggers and post-delivery verification.

Ask another teammate to read it and ask: **"If I took over in three weeks, would there be enough info to understand why the team chose this?"**

### 16.8. Self-assessment rubric

| Criterion | Needs work | Proficient | Strong |
| --- | --- | --- | --- |
| **Understand Lean principle** | Mistakes it for delaying everything | Distinguishes early learning and timely commit | Explains via value of info, reversibility, and cost of delay |
| **Timing choice** | No cutoff or decides by gut feel | Sets milestones by lead time and risk | Includes buffers, dependencies, and clear trigger conditions |
| **Sufficient info** | Waits for all data or decides without evidence | Identifies questions able to change choice | Picks cost-proportional tests, knows data limits |
| **Safety and quality** | Lets critical bugs wait or skips testing | Protects data, DoD, and incident response | Has guardrails, rollback plan, and post-release checks |
| **Collaboration and improvement** | Unclear decision owner, unrecorded rationale | Clear ownership and decision log | Combines Scrum/Kanban/XP and uses feedback to adapt choices |

## 17. Ready-to-use templates

### 17.1. One-page Lean decision template

~~~text
DECISION ID:
Date recorded:
Product Goal / target outcome:
Decision needed:
Option 1:
Option 2:
Other option / do nothing yet:
Reversibility and switching cost:
Safety, legal, quality constraints:
Known facts (evidence source):
Assumptions and choice-reversing unknowns:
Info needed / collection method:
Trial cost and expected learning value:
Cost of delay if waiting:
Target result deadline:
Lead time and buffer:
LAST RESPONSIBLE MOMENT:
Accountable decision-maker:
People to consult:
Decision / rationale / decision date:
Review or rollback triggers:
Actual post-release outcomes:
~~~

### 17.2. Small experiment card template

~~~text
Learning question:
Why the question affects the decision:
Options to compare:
Audience and context:
Test method and scope:
Sampling approach / sample limits:
Quantitative metrics and qualitative feedback:
Quality and privacy guardrails:
Stop criteria:
Result deadline:
Action if hypothesis confirmed:
Action if hypothesis falsified:
Next decision owner:
~~~

### 17.3. Stakeholder communication template

~~~text
Recorded need:
Related Product Goal:
What the team knows for sure:
What the team does not yet know:
Risk if deciding immediately:
Risk if waiting:
Work underway to gather info:
Decision date or trigger condition:
Fallback option:
Accountable owner:
Next update time:
~~~

Templates support decisions—they are **not mandatory Lean or Scrum procedures**. For a small reversible change, a clear note suffices. For high-risk decisions, proper records and specialist reviews per real policies are required.

## 18. Checklist for applying timely decision principles

**Understanding the decision:**

- [ ] Distinguished user problem from proposed solution.
- [ ] Know which decisions are reversible vs. high switching cost.
- [ ] Clear final owner for each decision scope.
- [ ] Not delaying action on active harm, safety, or mandatory duties.
- [ ] Explicitly listed genuinely viable options, including simpler ones.

**Learning and timing:**

- [ ] Know which unanswered questions could alter the choice.
- [ ] Separated must-know-beforehand info from safe post-launch learning.
- [ ] Have small, cost-appropriate tests with clear stop criteria.
- [ ] Have decision milestones grounded in deadlines, lead time, dependencies, and buffers.
- [ ] Track both learning value and cost of continued waiting.
- [ ] Do not wait for perfect proof when waiting further adds no value.
- [ ] Have fallback options if key assumptions fail or deadlines shift.

**Implementation and verification:**

- [ ] Independent slices can move forward even before large solutions lock in.
- [ ] Keeping options open does not mean building full parallel solutions.
- [ ] Technical decisions respect DoD, testing, and data protection.
- [ ] Product Backlog and priorities update when new evidence arrives.
- [ ] Workflow and WIP stay visible to prevent sprawling unfinished trials/builds.
- [ ] Outcomes are verified via user outcomes and quality guardrails, not just story counts or meeting speed.
- [ ] Decision log captures rationale, assumptions, owner, and review triggers.
- [ ] Team reviews both too-early and too-late decisions to improve ways of working.

**Conclusion:** In Lean, **making decisions when sufficient information exists** is a balancing capability: **learn as early as useful, preserve worthwhile choices amid uncertainty, yet commit early enough to deliver safely and on time**. When combined with value-ordered backlogs, Sprint Reviews, Kanban workflow, XP quality practices, and user feedback, decisions cease to be one-off guesses and become **an evidence-based, accountable, and adaptive sequence of choices**.
