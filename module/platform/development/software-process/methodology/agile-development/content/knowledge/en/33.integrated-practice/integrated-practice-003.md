# Turning a Product Goal into Hypotheses and Small Increments

> **Chapter:** Integrated Practice  
> **Module:** **AGILE_DEVELOPMENT** — understanding Agile values and principles in adaptive software development through early feedback, incremental delivery, and continuous improvement; practicing user stories, backlogs, Scrum, Kanban, XP, and workflow measurement to choose an appropriate blend of practices.

A team building a consultation-booking platform is given the goal: **"Customers can successfully book appointments independently and trust the confirmation status without calling support."** That goal sounds reasonable, yet the team could turn it into vastly different to-do lists: redesign the entire booking page, build an SMS system, add a Rebook button, rewrite the Booking API, upgrade the database, or interview users. Not every item has a sound basis for creating the desired outcome.

If the team immediately chooses "build every proposed feature," they might spend months before discovering customers are calling support not for lack of SMS, but because **Pending status is misunderstood as an error**. If the team only builds prototypes without shipping usable software, they may learn a lot without creating value. If they ship a pretty UI while the API can still create duplicate bookings, they produce **output** without yet creating a **safe Increment**.

This lesson connects Agile skills into a practical workflow:

> **Product Goal → Problem/Opportunity → Hypothesis → Evidence to Collect → Ordered Product Backlog → Small Value Slice → Increment Meeting Definition of Done → Real Feedback → Adaptive Decision.**

The key is not marching through steps like a "mini-waterfall," but creating **short learning loops**: hypotheses verifiable before heavy building; when building, software is high enough quality to use; when feedback arrives, plans can change. Each cycle improves both **product understanding** and **delivery capability**.

All characters, figures, and scenarios below are **hypothetical examples for learning purposes**, not real product data, mandatory Scrum rules, or guaranteed performance outcomes.

## 1. Learning Outcomes

After this lesson, you can:

1. Distinguish **Product Goal, outcome, problem/opportunity, solution, hypothesis, Product Backlog Item (PBI), Sprint Goal, Increment, and release**.
2. Translate a broad Product Goal into **evidence-based prioritized user problems**, avoiding jumping straight to a feature list.
3. Write **value, usability, technical feasibility, and risk hypotheses** with clear observation/falsification criteria.
4. Choose **cheap, safe ways to reduce uncertainty** using interviews, prototypes, timeboxed spikes, behavioral data, or a small Increment.
5. Create a **journey/story map** and split work into **end-to-end** slices rather than merely separating UI/API/database.
6. Write **clear user stories or PBIs**, acceptance criteria, error cases, non-functional requirements, and Definition of Done criteria.
7. Order PBIs by **value, risk, cost of delay, learning opportunity, dependencies, and capacity**, not merely point scores or stakeholder opinions.
8. Connect PBI selection with **Scrum Sprint Goal, Sprint Backlog, Kanban flow/WIP**, and **XP/TDD/CI** practices.
9. Distinguish **Done, Increment, deploy, release, and outcome**; avoid counting an unintegrated UI piece as a completed feature.
10. Design **outcome, flow, quality, and guardrail metrics** with clear denominators, properly interpreting percentages, percentage points, and uncertainty.
11. Handle new information: disproven hypotheses, unresponsive partner APIs, production bugs, capacity shortfalls, or conflicting feedback.
12. Independently complete an **integrated practice artifact** with Product Goal, opportunity map, hypothesis backlog, Increment slice, measurement plan, and adaptation decisions.

## 2. The Big Picture: From Goal to a Value-Creation Loop

### 2.1. Thinking Layers That Must Not Be Mixed

| Layer | Question | Example in the Booking Platform |
| --- | --- | --- |
| **Product Goal** | What long-term value state are we working toward? | Customers book reliably on their own with minimal need to call support for confirmation. |
| **Outcome / What Needs to Improve** | What user or system behavior/result should change? | Booking-session confirmation rate rises; status-inquiry calls drop. |
| **Problem / Opportunity** | What blocks that result? | Customers cannot tell whether a request is still Pending or Confirmed. |
| **Hypothesis** | If we change what, why do we expect better results? | If status is displayed clearly, customers will repeat-submit and call less. |
| **Experiment / Evidence** | What reveals early whether the hypothesis holds or fails? | Usability tests and observing sessions using the new status. |
| **Product Backlog Item** | What valuable/risk-reducing work comes next? | Booking request status lookup. |
| **Small Slice** | What scope can be safely finished and verified? | Status lookup for single consultations with three clear statuses. |
| **Increment** | What integrated software meets shared quality? | UI + API + status handling + tests meeting Definition of Done. |
| **Feedback & Decision** | Does new evidence suggest continue, adjust, stop, or expand? | Prioritize timeout reconciliation instead of building SMS. |

**A Product Goal is not a fixed set of PBIs.** **A hypothesis is not a fact.** **Completed tasks do not equal an Increment.** **A Done Increment does not automatically prove customer outcomes were achieved.**

### 2.2. A Learning Loop Can Produce Different Outputs

~~~mermaid
flowchart TD
    G["Product Goal"] --> O["Prioritized problem / opportunity"]
    O --> H["Verifiable hypothesis"]
    H --> Q{"Biggest uncertainty?"}
    Q -->|Demand / usability| R["Bounded research / prototype"]
    Q -->|Feasibility / tech risk| S["Spike / contract test / sandbox trial"]
    Q -->|Value in real use| B["Valuable PBI slice"]
    R --> E["Evidence, limits, and decision"]
    S --> E
    B --> I["Integrated Increment, meets DoD"]
    I --> L["Appropriate release when safe"]
    L --> M["Outcomes, feedback, and guardrails"]
    M --> E
    E --> D{"Continue / adjust / stop / re-order"}
    D --> O
    D --> G
~~~

The diagram loops backward: **not every hypothesis requires building a feature**. Some uncertainties shrink cheaper via research or spikes. Yet when building, the target is a **useful software slice able to integrate and meet standards**, not merely generating technical tasks.

### 2.3. Product Discovery and Product Delivery Continuously Converse

**Discovery** finds the right problem, risks, and evidence for solution choices. **Delivery** builds a quality Increment that enables gathering real-world feedback. These two activities **can overlap and support each other**, rather than becoming "a research department designs everything and hands a giant block to engineering."

Example:

- While adding Pending status to the product, a Developer and Product Owner test customer comprehension of the label "Đang xác nhận" ("Confirming").
- Testing shows customers understand "Đang xác nhận" yet still click submit again because they see no request code. The team adds a lookup code to the nearest PBI.
- While writing contract tests, the team discovers the partner API can return a timeout after processing; the backlog needs reconciliation work.

**Evidence changes subsequent work**, rather than being collected merely for pretty slides.

### 2.4. Integrated Practice Does Not Force One Framework on Every Team

Scrum provides transparency over **Product Goal, Product Backlog, Sprint Goal, Increment, and inspect/adapt cadence**. Kanban visualizes **workflow, WIP, cycle time, throughput, and work item age**. XP contributes **TDD, CI, refactoring, pairing, and small changes** to speed up technical feedback.

Teams combine these practices to fit context. **If calling the approach Scrum**, respect the essential elements in the Scrum Guide; never use Scrum's name to legitimize a process consisting only of Daily Scrums and a task board.

## 3. Distinguishing Goals, Outcomes, and Work Items

### 3.1. A Product Goal Is Not a Feature List

Three different ways of writing:

**An output list is not yet a clear Product Goal:**

> "Build SMS, add a Rebook button, and rewrite the API before quarter-end."

**A standalone KPI does not specify value direction enough:**

> "Raise conversion to 80%."

**A Product Goal expresses a desired future state:**

> "Customers can book valid consultation slots and see trustworthy confirmation statuses right in the app without relying on support calls."

A good Product Goal may connect to **ways to observe progress**, yet should not freeze into a locked solution list immune to feedback.

### 3.2. In Scrum, the Product Goal Is the Commitment of the Product Backlog

Per the **Scrum Guide 2020**:

- **Product Backlog** is an emergent, ordered list of what is needed to improve the product.
- **Product Goal** is the commitment for the Product Backlog, describing a future state of the product as a long-term target for the Scrum Team to plan against.
- **Product Owner** is accountable for maximizing value and effective Product Backlog management, including ordering and ensuring transparency.
- The Scrum Team must fulfill (or abandon) one Product Goal before taking on the next.

Do not declare every OKR or business KPI **automatically a Product Goal**. They may support the Product Goal while serving different purposes and horizons.

### 3.3. Pick Outcomes Reflecting Value, Not Just Team Activity

| Do Not Use Alone | Closer-to-Value Outcome | Caution |
| --- | --- | --- |
| Story points closed | Share of users completing a meaningful task | Never compare velocity across teams or equate closed tasks with value. |
| Book button clicks | Share of sessions reaching authoritative Confirmed status | Distinguish clicks, accepted requests, and Confirmed bookings. |
| SMS messages sent | Share of customers understanding and accessing booking results | SMS is a channel, not the value itself. |
| Sprint Reviews held | Number of product decisions improved via suitable feedback | Do not chase decision-change counts for vanity. |
| PRs merged | End-to-end slices meeting quality and usable | Merged code does not replace DoD. |
| Deployments run | Safe change delivery paired with user value observation | Do not raise release frequency by dropping controls. |

Activity signals still help verify whether an intervention happened, yet must not **be labeled final outcomes**.

### 3.4. Do Not Mix Product Goal, Sprint Goal, and Acceptance Criteria

| Concept | Horizon / Purpose | Example |
| --- | --- | --- |
| **Product Goal** | Long-term goal guiding multiple Increments. | Customers book and check appointments reliably without calling support. |
| **Outcome metric** | Observes meaningful change in results. | Completion rate and confirmation calls per 100 sessions. |
| **Sprint Goal** | Single objective for the Sprint; commitment of the Sprint Backlog. | Customers can look up booking request status on slow networks. |
| **PBI** | Work considered and ordered to improve the product. | Status-lookup API and appropriate UI display. |
| **Acceptance criteria** | Examples/conditions verifying a PBI's behavior. | For PENDING, UI does not display "Booked successfully." |
| **Definition of Done** | Quality standard applied to the Increment. | Applicable integration/testing/security/ops standards met. |

**The Sprint Goal is not a list of all tasks.** Acceptance criteria specify concrete conditions for a PBI; **DoD is a shared quality standard** and should not be replaced by one story's business rules.

## 4. Background Case: A Booking Product with Conflicting Signals

### 4.1. Example Boundaries

The hypothetical platform has:

- Customers selecting a specialist, service, and time slot.
- Booking Service recording requests and coordinating with an external calendar provider.
- UI able to receive **Pending, Confirmed, Rejected**, and occasionally **Unknown** when partner results are unclear.
- Experience, Booking domain, and partner-integration groups participating.
- Support taking calls when customers do not know whether their booking confirmed.

All booking policies, statuses, and metrics in this lesson are **illustrative design**, not an existing API standard.

### 4.2. Hypothetical Baseline Data

A four-week window:

| Signal | Hypothetical Figure / Observation | Caution |
| --- | --- | --- |
| Sessions starting booking flow | **1,000 sessions** | One customer can have multiple sessions. |
| Sessions reaching Confirmed booking within 24h | **680 sessions** | Does not equal 680 unique customers. |
| Sessions with at least one submit | **850 sessions** | Denominator differs from total started sessions. |
| Submitted sessions with repeat submits | **255 sessions** | Repeats may stem from errors or users changing minds. |
| Support contacts asking status | **150 contacts** | One session can generate multiple contacts. |
| Verified duplicate-booking bugs | **2 incidents** | Severity matters more than small percentages. |
| Survey respondents thinking Pending means "failed" | **12/20 people** | Small sample with selection bias. |
| Common complaint | "Don't know if booking succeeded." | Does not prove SMS is optimal. |

Some baseline rates:

\[
\text{24h Confirmed rate}=\frac{680}{1000}\times100\%=68\%
\]

\[
\text{Repeat-submit rate among submitted sessions}=\frac{255}{850}\times100\%=30\%
\]

\[
\text{Support contacts per 100 started sessions}=\frac{150}{1000}\times100=15
\]

**15 contacts/100 sessions** is a **rate**, not automatically "15% of customers had to call," because one session can produce multiple contacts and one customer can have multiple sessions.

### 4.3. Competing Proposals

Stakeholders propose:

1. Send an SMS after every click on Book.
2. Add a **Retry** button when requests are slow.
3. Show status and a request code for lookup.
4. Build a status-reconciliation API with the partner.
5. Completely rewrite the Booking Service.
6. Change Pending copy and test comprehension.
7. Add anti-duplicate and race-condition tests.
8. Let customers reschedule Confirmed bookings themselves.

Do not treat **all proposals as equally valuable** or build them in order of who spoke first. Move from a **solution list** to **problem and value hypotheses**.

### 4.4. Two Things That Cannot Be Experimented On Recklessly

- Verified duplicate-booking bugs can cause harm; they require **triage, mitigation, and fixing** by severity—not unguarded A/B tests.
- Never show "Confirmed" before the system holds an **authoritative result**; inflating click rates never justifies false statuses.

**Fast learning never means learning by exposing users to known bugs.** These guardrails run throughout the lesson.

## 5. Framing a Product Goal Clear Enough to Select Work

### 5.1. A Usable Product Goal Template

> "For [user group], the product helps them [valuable outcome/behavior] in [context], so that [value/impact], while [critical boundaries] remain protected."

Example:

> "For customers booking consultations on mobile, the product helps them create and look up valid appointments with clear confirmation statuses, reducing calls to support, while data and anti-duplicate rules are always protected."

**This is illustrative wording**, not an official mandatory Scrum Guide template.

### 5.2. One Product Goal May Need Multiple Outcomes

In the example:

- **Effectiveness:** Raise the share of sessions reaching Confirmed within 24 hours.
- **Trust / status clarity:** Lower the share of customers misreading Pending as failure.
- **Self-service:** Lower support contacts asking solely for confirmation per 100 sessions.
- **Quality:** No rise in duplicate bookings, wrong statuses, or privacy incidents.
- **Sustainability:** No surge in firefighting or rework beyond team capacity.

Outcomes **can conflict**. Adding extra confirmation steps prevents duplicates yet may hurt completion from friction; clearer labels still cause harm if the API lies. Discuss trade-offs with domain experts and risk owners.

### 5.3. Picking Metrics with Meaningful Denominators

| Signal | Illustrative Definition | Warning |
| --- | --- | --- |
| **Completion rate** | Started sessions reaching Confirmed booking within 24h / total started sessions. | May exclude ineligible cases per predefined rules. |
| **Submit-repeat rate** | Submitted sessions with >1 submit for the same request / submitted sessions. | Do not confuse valid edits/reschedules with dangerous repeats. |
| **Support contact rate** | Confirmation-inquiry contacts / 100 started sessions. | Measures contacts, not unique customer share. |
| **State comprehension** | Trial participants correctly interpreting Pending/Confirmed/Unknown / eligible participants. | Small usability samples surface issues; do not generalize blindly. |
| **Duplicate-booking incidents** | Verified duplicate events/bookings per business rules. | Rare events require preventive tests, not just production watching. |
| **Time to value** | Time from eligible request to useful result for customer. | Clear start/end bounds; inspect delays outside code. |

**An outcome metric need not be a hard promise for every Sprint.** It helps track Product Goal progress and ground decisions.

### 5.4. Outcomes Do Not Replace the Product Goal

A Product Goal can span many improvement cycles; an outcome metric might need updating if collection breaks or user behavior shifts. Never chase metrics by:

- Shrinking the denominator to look better.
- Treating Pending as Confirmed.
- Dropping failed sessions from measurement.
- Counting emails sent instead of customer understanding.
- Adding side features that do not improve booking capability.

**Measure what matters to users, keep definitions consistent before–after, and disclose any changes.**

## 6. From Product Goal to a Problem and Opportunity Map

### 6.1. Do Not Jump Straight from Goal to Feature

A common shortcut:

~~~text
Product Goal: "Customers call support less"
               |
               v
     Idea: "Must add SMS"
               |
               v
       Build SMS for everyone
~~~

What's missing is the question: **"Why are customers calling?"** If the cause is wrong statuses, SMS may simply **broadcast wrong statuses on another channel**. If customers lack SMS-capable phones, it misses them. If customers need a booking reference, a lookup page may fit better.

Better thinking path:

~~~text
Product Goal
  └─ Outcome: Customers self-verify booking results
       ├─ Problem: Don't understand Pending
       │   ├─ Hypothesis: Explain status more clearly
       │   └─ Hypothesis: Provide lookup code and live status
       ├─ Problem: API timeout leaves result unclear
       │   ├─ Tech hypothesis: Can reconcile status
       │   └─ Hypothesis: Show Unknown safely and next steps
       └─ Problem: Repeat submits from long waits
           ├─ Hypothesis: Progress feedback reduces repeats
           └─ Risk to fix: Idempotency and no-duplicate invariant
~~~

**One problem can have many solutions; one solution can address many problems; you don't need to build everything to learn.**

### 6.2. Gather Evidence from Multiple Sources

| Source | What It Helps Understand | Limitations |
| --- | --- | --- |
| **Customer interviews** | Customer vocabulary, status interpretation, reasons for calling. | Memory and claims do not always match behavior. |
| **Task-based usability tests** | Can customers self-lookup and grasp Pending/Confirmed? | Small sample; observed sessions differ from natural use. |
| **Controlled behavioral data** | Drop-off paths, repeat submits, response statuses, processing times. | Needs event definitions, data protection; cannot infer causes from clicks alone. |
| **Technical logs** | Timeouts, retries, integration errors, idempotency keys, latency. | Logs alone do not show user feelings/needs. |
| **Support tickets** | Recurring problems, user consequences, response language. | Reflects only people who reached out; selection bias. |
| **Stakeholders / partners** | Business constraints, APIs, policies, obligations. | May push solutions before problems and favor silo priorities. |
| **Technical tests** | True/false boundaries for transactions, concurrency, contracts. | Does not prove a feature creates user value. |

**Triangulation:** cross-check multiple sources to see whether the same issue shows consistently. Not every minor decision needs every source, yet high-impact or high-risk decisions merit stronger evidence.

### 6.3. Evidence-Ordered Opportunity Map

| ID | Problem / Opportunity | Existing Signals | Unknowns | First Trial Direction |
| --- | --- | --- | --- | --- |
| **O1** | Customers misread Pending status. | 12/20 test users misread; support gets status calls. | What wording is clear? Differences across segments? | Usability test copy and statuses. |
| **O2** | Customers cannot look up after leaving page. | Support feedback and drop-off sessions. | Will request code/lookup link cut calls? | Prototype and basic lookup slice. |
| **O3** | API timeouts cause Unknown results. | Timeout logs, technical edge cases. | Does partner support status lookup/idempotency? | Contract spike in sandbox. |
| **O4** | Repeat submits and duplicate bookings. | 30% of submitted sessions repeat; 2 duplicate incidents. | Which repeats are valid? Which transactions fail? | Safe triage/bug fix, race tests; then UX trials. |
| **O5** | Customers want self-service rescheduling. | Requests via support. | Who needs it most? Fee/change policies? | Interviews, policy check, and story map. |

**O4 carries known risk**: mitigating harm and fixing bugs by severity **is not a market hypothesis you wait to measure further**. The remaining UX hypotheses can be tested in appropriate order.

### 6.4. Do Not Equate Complaint Counts with Priority

A data-risk edge case may hit very few people yet prove severe, while a cosmetic request may have many fans without advancing the Product Goal. To order **opportunities**, ask:

- **Which desired outcome is blocked?** What is the impact if unaddressed?
- **Is current evidence strong or weak?** Is there sample bias?
- **What is the cost of delay**—is there a real deadline or a wish?
- **Must safety risks** be handled separately?
- **What are the costs of learning and building?**
- **Which dependencies** mean one small step unlocks several choices?

These questions pick **problems worth solving**, without forcing a fake precision scorecard.

### 6.5. Outcome – Opportunity – Solution Relationship Map

~~~mermaid
flowchart LR
    G["Product Goal: reliable booking"] --> M1["Outcome: Confirmed rate"]
    G --> M2["Outcome: fewer status inquiries"]
    M1 --> O1["O1: Pending misunderstood"]
    M2 --> O1
    M2 --> O2["O2: cannot look up status"]
    M1 --> O3["O3: timeouts and repeat submits"]
    O1 --> S1["S1: clear copy/status"]
    O2 --> S2["S2: request code + lookup page"]
    O3 --> S3["S3: idempotency + reconciliation"]
    O1 --> S2
~~~

This diagram is merely a **map of hypothesized links**, not proven causation. Any branch may be dropped, changed, or split as learning grows.

## 7. Turning Opportunities into Clear, Falsifiable Hypotheses

### 7.1. Four Hypothesis Types Often Needed

| Type | Question | Example |
| --- | --- | --- |
| **Value** | Do customers genuinely need and benefit from it? | Customers will use lookup instead of calling support. |
| **Usability** | Can customers understand and operate it? | Customers understand "Confirming" does not mean "Failed." |
| **Technical feasibility** | Can it be built safely with current systems/dependencies? | Results can be reconciled after timeout without duplicates. |
| **Viability** | Does it fit costs, policies, resources, and obligations? | Status-polling/partner and support costs remain acceptable. |

A feature can be **attractive and easy to use yet unsafe to build**. Or easy to build yet **unwanted**. Reduce critical uncertainties before heavy investment.

### 7.2. Behavioral Hypothesis Template

> "We believe that **[user group]** experiences **[problem]**. If **[intervention]**, then **[observable outcome]** will **[change in predicted direction]**, because **[mechanism]**. We will verify via **[evidence source/window]** and revisit if **[falsification result/guardrail]**."

Example:

> "We believe customers on slow networks repeat-submit not mainly to book twice, but because they don't know if the first request landed. If the UI displays a request code and a lookup-capable Pending status, repeat-submit session rates will drop among eligible users because customers can verify progress without resending. We will check comprehension via usability tests first, then inspect usage data in a safe pilot; if users still misread or duplicate bugs rise, we must change course."

This is **a hypothesis**, not a final verdict on the cause of all 30% repeat submits.

### 7.3. Example Hypothesis Cards

| ID | Hypothesis | Quick Evidence Needed | What Disproves It |
| --- | --- | --- | --- |
| **H1** | Clear Pending wording ensures comprehension. | Task test with two phrasings and user explanations. | Many still think the request failed or Confirmed. |
| **H2** | Lookup code cuts repeat submits and support calls. | Prototype, limited pilot, repeat/contact rates. | Nobody uses lookup; call rate unchanged under clean metrics. |
| **H3** | Partner supports safe idempotency or status queries. | Sandbox contract/API tests, timeouts/retries. | Contract lacks needed capability or differs in practice. |
| **H4** | Free single rescheduling brings enough value to precede SMS. | Support log analysis, interviews, willingness/usage tests. | Low usage or policy/risk outweighs benefit. |
| **H5** | Concurrent booking tests catch bugs pre-release. | Red/green tests with contention and real transactions. | Tests miss error paths or data remains inconsistent. |

**H5 does not replace fixing known bugs.** Testing and bug fixing are quality duties; hypothesis H5 evaluates **whether a preventive practice works**.

### 7.4. Hypotheses Must Be Scoped, Not "All Customers..."

First-time bookers may need more explanation than repeat customers. Weak-network users hit timeouts more than stable Wi-Fi users. Specify:

- Which segment: new, returning, regional/service users?
- Which situation: slow network, Pending request, rejected request?
- Which channel: web, mobile, email, support?
- Which measurement window: 24 hours, 7 days, until appointment time?
- Which exceptions: users validly changing services or submitting a new request?

**Avoid micro-segmenting just to manufacture pretty numbers**; segments must have business meaning and be stated pre-analysis whenever possible.

### 7.5. Value and Technical Hypotheses Can Chain Together

Before building status lookup, the team may need two answers:

1. **Can customers use the lookup page and understand statuses?** → Prototype/usability.
2. **Can the backend know the true status after timeout?** → Partner API spike/test.

If (2) fails, do not ship a "Confirmed" UI simply because (1) tested well. Solve **the authoritative status source**, or design the experience to represent **Unknown/Pending** honestly.

### 7.6. A Hypothesis Is Not an Effectiveness Promise

A threshold like "cut repeat submits by 15%" can be the **minimum impact the team considers worth investing in** given a solid baseline. Never write "must drop 15% or the team isn't Agile," nor treat a small trial as proof of statistical significance.

If results miss predictions, **that is information to change decisions**. Do not alter metric definitions post-pilot just to declare "success."

## 8. Picking the Smallest Useful Evidence Before Heavy Building

### 8.1. Each Uncertainty Needs a Matching Test

| Uncertainty | Test to Choose | Desired Output | Do Not Conclude |
| --- | --- | --- | --- |
| Do customers grasp "Pending"? | Usability test with copy mockups and concrete tasks. | Comprehension successes/failures, user phrasing. | "Every customer understands" from 5 testers. |
| Do customers need a lookup code? | Prototype with instructions, logging behavior/questions. | Usability and barriers. | Real-world adoption rate is proven. |
| What does partner API return on timeout? | Timeboxed spike, sandbox trials, contract inspection. | Retry, lookup, status capabilities, and limits. | Production matches sandbox 100%. |
| Do two requests create duplicates? | Deliberate contention/transaction/constraint tests. | Enforced invariant and regression tests. | Zero future bugs just because one test passed. |
| Does status lookup cut support calls? | Pilot with quality Increment measuring per session. | Outcome signals and guardrails in real use. | Definite causation from before–after alone. |
| Is SMS worth prioritizing? | Interviews, cost estimates, channel/demand surveys. | Decision to keep/lower/drop idea. | "Many clicked like" means sustainable long-term value. |

**The test path must match the question.** Prototypes do not verify transaction safety; transaction tests do not prove users understand UI copy.

### 8.2. A Lean Experiment Canvas

~~~text
HYPOTHESIS ID:
  User group / context:
  Problem, initial evidence:
  Hypothesis and mechanism:
  Biggest unknown:

TEST:
  Method: interview / prototype / spike / small Increment / pilot...
  Scope, duration, and participants:
  What stays constant:
  Evidence to gather:
  Falsification criteria / inference limits:

QUALITY AND SAFETY:
  Affected data / entities:
  Guardrails, authority to decide/stop:
  Incident path:

DECISION:
  Keep, adjust, drop, learn more:
  How Product Backlog is impacted:
  When to revisit:
~~~

Do not turn the canvas into a 20-page dossier for every idea. It keeps **learners from skipping "What would make us change our minds?"**

### 8.3. Spikes Need a Question and a Timebox

A hypothetical spike:

~~~text
ID: SP-01
Question: Does the partner API honor the same idempotency key across timeout/retry?
Timebox: 2 working days with sandbox, if credentials are available.
Evidence needed: contract, repeat-request trials, timeout, status lookup.
Output: technical options, unresolved limits, risks, PBIs needing updates.
Excluded: completing production customer rescheduling flow.
If timebox expires: report unknowns and request next decision; do not extend indefinitely.
~~~

**Never mark a customer feature Done just because a spike finished.** A spike yields **knowledge/risk reduction**; building the Increment may still remain.

### 8.4. Prototypes Need Not Be Throwaway Code or Real Product

Teams can use:

- Paper sketches/clickable mocks to test comprehension.
- Internal pages with dummy data to test presentation rules.
- Sandbox APIs and contract tests for technical verification.
- A tiny real slice when real-usage behavior must be observed.

**Boundaries must be explicit:** Demos can show UI; **only Increments meeting DoD and release rules** belong in appropriate environments. Never use dummy-data prototypes to claim production safety.

### 8.5. Stop Researching Once You Have a Better Decision

No need to interview 100 people once a clear usability flaw is found with low fix cost and low risk. Conversely, liking an idea among 3 internal staff does not justify expanding a sensitive-data feature.

Decision question:

> "Is current evidence sufficient for **this specific decision and risk level**? If not, **what next trial reduces the most valuable uncertainty at low cost and exposure**?"

This balances **fast learning** with **decision reliability**.

## 9. Designing Measurements for Hypotheses and Increments

### 9.1. A Good Metric Needs a Contract

Example measuring repeat submits:

~~~yaml
metric: repeat_submit_session_rate
purpose: "Track repeat submissions of the same booking request"
unit: "Percentage of submitted sessions"
numerator: "Sessions with >=2 submits for the same booking request"
denominator: "Total sessions with at least one eligible submit"
window: "Four weeks, weekly and segmented by slow network when possible"
guardrails:
  - "No rise in duplicate Confirmed bookings"
  - "No rise in unhandled failures/Unknowns"
  - "No rise in support contacts from lost status"
data_rules:
  - "Anonymize/minimize info appropriately"
  - "Do not count two valid distinct requests as repeat"
  - "Keep identical definition when comparing before and after"
~~~

If the app lacks a reliable **session** concept, define one or switch denominators—then **do not compare directly** against old numbers. A mathematically right metric measuring **the wrong phenomenon** remains dangerous.

### 9.2. Measure Primary, Supporting, and Guardrails

| Metric Group | Examples | Purpose |
| --- | --- | --- |
| **Primary outcome** | 24h Confirmed session rate; successful self-lookup rate. | Track user value. |
| **Supporting / diagnostic** | Repeat submits, status comprehension, time from Pending to outcome. | Explain mechanisms possibly driving outcomes. |
| **Flow** | PBI cycle time, throughput, WIP, work item age, blocked duration. | Observe delivery capability, not just ideas. |
| **Quality guardrails** | Duplicate bugs, wrong statuses, incidents, regressions, data permissions. | Prevent speed or conversion from trading off safety. |
| **Sustainability** | On-call load, overtime, interruptions, CI quality. | Avoid short-term gains weakening the system. |

**Do not pick 25 "primary" metrics.** Each hypothesis needs one or a few decision signals; others provide context and risk protection.

### 9.3. Track Real Users and Off-Product Conditions

If a calendar partner undergoes weekend maintenance, Confirmed rates may fall despite better UI. If marketing brings many new users, total support calls may rise even as **contacts per 100 sessions** drop.

Log:

- Time windows and data sources.
- New/returning user mix, devices/connectivity.
- Policy or vendor changes.
- Incidents and response capacity shifts.
- Completeness of event logging.
- Concurrent interventions.

**Before–after reporting alone never proves causation.** Positive signals may justify continuing verification.

### 9.4. Safety Conditions Cannot Become "Acceptable Error" Thresholds

For booking data, **known duplicate bugs** must follow quality policy—never run an experiment saying "allow at most three duplicate customers to check conversion." Technical thresholds (latency, error budgets, rollouts), if used, must match risk and carry authority approval; never treat lesson examples as production policy.

### 9.5. Set Realistic Statistical Expectations

If a pilot only has 20 sessions, completion rising from 12/20 to 15/20 **may simply be random noise or customer-mix shift**. If a team changed UI, API, and data rules together, attributing everything to one label is hard.

High-confidence decisions require suitable comparison design, sample sizes, and uncertainty analysis. Low-risk improvements can use qualitative evidence and small pilots to **decide whether to continue testing**, while labeling confidence levels honestly.

## 10. From Hypotheses to Story Maps and End-to-End Slices

### 10.1. Story Maps Show the Journey Before Tickets

A simple journey map:

~~~text
CUSTOMER JOURNEY
  Find specialist -> Pick time -> Send request -> Know outcome -> Manage booking
         |              |             |               |               |
    Right service   Valid time    Safe handling   Read Pending   View booking
    Search results  Time zone     Repeat submit   Lookup code    Reschedule
    Readability     Open slot     Timeout         Unknown        Cancel

SLICE 0 - Foundational Safety:
  Never create two conflicting Confirmed bookings; handle repeat submits per policy.

SLICE 1 - Clear Post-Submit Status:
  Customer sends a valid request and accurately sees Pending / Confirmed / Rejected.

SLICE 2 - Look Up Submitted Request:
  Customer gets a request code and checks status without re-submitting.

SLICE 3 - Reconcile Unclear Results:
  On timeout, customer sees honest status and a path to verify next.

SLICE 4 - Basic Self-Reschedule:
  Customer changes a single fee-free slot when open, under transaction protection.
~~~

**This is an illustrative slice map, not a verified release order.** For instance, Slice 1 may depend on backend Unknown handling; check constraints before declaring it ready for real use.

### 10.2. Vertical Slices Instead of Horizontal Layer Splitting

**Horizontal splitting breeds handoffs:**

~~~text
Team A: all reschedule UI (on mocks)
Team B: entire Booking API
Team C: entire partner integration
=> Merged at period end; no end-to-end behavior meets Done.
~~~

**Vertical slicing by valuable behavior:**

~~~text
Slice V1: View status of a valid request
  Status UI + authoritative API + data + access rights + tests

Slice V2: Look up again via request code
  Lookup UI + endpoint/query + permission policy + tests

Slice V3: Timeout reconciliation
  Technical mechanism + Unknown/Pending states + next-step UX + tests
~~~

Each slice may touch multiple layers while **completing meaningful behavior**. Slices need not each release separately if safety dependencies remain; yet they enable **earlier integration and verification** than rigid layer-by-layer splits.

### 10.3. Seven Pragmatic Slicing Techniques

| Technique | Smaller First Slice | Later Extensions |
| --- | --- | --- |
| **By workflow step** | Show status right after submit. | Post-exit lookup, reminders, change/cancel. |
| **By business rule** | Single appointment, fee-free, clear deadline. | Last-minute edits, multi-specialist, refunds. |
| **By data type** | One popular service and time slot format. | Special services/partners with custom rules. |
| **By role/user** | Customer booking for self. | Booking on behalf of others or admins, with suitable rights. |
| **By error condition** | Valid flow with accurate status. | Timeouts, async, recovery — **never deferring mandatory safety**. |
| **By channel** | Web/mobile lookup currently primary. | Email/SMS/push after verifying need and privacy. |
| **By integration scope** | One partner with reliable contract. | Other partners with separate APIs and policies. |

**Condition:** Small scope must still stay **correct and safe**. Never choose "happy path first, duplicate bugs next quarter" if the happy path also faces concurrent requests.

### 10.4. A Slice Need Not Equal One Rigid User Story

A slice may correspond to:

- One PBI with clear acceptance criteria.
- Several PBIs tied to a small goal if each meets DoD meaningfully.
- A risk-reducing spike before a PBI becomes feasible.
- An invariant-protecting technical change needed before or with the slice.

**Do not count stories as Increments.** In Scrum, an Increment is **usable, integrated software meeting the Definition of Done**. A Sprint can have multiple Increments, not necessarily one per story or release.

### 10.5. Test a Slice with Five Questions

1. **Who benefits or avoids risk?** Can the context be stated?
2. **What new end-to-end behavior exists?** Not just "an API was created."
3. **Which hypothesis is verified?** What data is observable?
4. **Are quality and invariants protected?** How are tests, permissions, data, and ops covered?
5. **If finished, is the next choice clear?** Keep, expand, change, or stop?

If unanswered, the item may be a **technical task**, an **oversized feature**, or an **experiment without exit criteria**.

## 11. Writing Product Backlog Items and User Stories from a Slice

### 11.1. User Stories Are Communication Tools, Not Full Contracts

Common template:

> "As **[role]**, I want **[capability]** so that **[value]**."

Example for lookup slice:

> "As **a customer who submitted a booking request**, I want **to view the latest status using my request code** so that **I know whether further action is needed without re-submitting**."

Stories help stakeholders align on **user, behavior, and rationale**, yet do not automatically resolve:

- Post-timeout status policy.
- Who has permission to look up a request.
- When codes issue and how long they remain valid.
- Invalid or missing code handling.
- How much sensitive info appears.
- Integration tests and Done criteria.

**A user story invites joint clarification** via examples, rules, and feedback—not stuffing every safety standard into one sentence.

### 11.2. Product Backlogs Contain More Than User Stories

A PBI can be:

| Type | Example | Desired Evidence / Output |
| --- | --- | --- |
| **User value** | Look up status via request code. | End-to-end behavior meeting criteria and DoD. |
| **Defect** | Repeat requests can create duplicate Confirmed bookings. | Bug fix, regression tests, and reconciliation if needed. |
| **Technical risk** | Verify partner API timeout/retry handling. | Feasibility conclusion, limits, design decision. |
| **Quality improvement** | Automate concurrency tests in CI. | Reliable tests protecting invariants. |
| **Discovery** | Test Pending phrasing with customers. | Comprehension evidence and backlog updates. |
| **Operational capability** | Add safe Unknown-state observability. | Ability to spot and reconcile stuck cases. |

Do not force requests like "As the system, I want CI so I'm happy" just to fit a story template. **Stating the problem and value to protect** clearly is better.

### 11.3. INVEST Is a Heuristic, Not a Formal Gate

A user story is often checked against **INVEST**:

- **Independent:** Cut needless dependencies so ordering stays flexible.
- **Negotiable:** Scope stays open for discussion rather than locked prematurely.
- **Valuable:** Brings user/business value or meaningful risk reduction.
- **Estimable:** Understood enough to forecast in context, without needing exact precision.
- **Small:** Small enough to complete and gain early feedback.
- **Testable:** Behavior or outcome can be verified.

**Not every PBI is completely Independent**: anti-duplication and lookup may share data contracts. Aim to **expose and reduce dependencies**, not fake independence by slicing tasks by department.

### 11.4. Writing Stories at Different Levels

**Oversized epic:**

> "As a customer, I want to self-manage all consultation bookings in all cases."

**Better slice:**

> "As a customer with a Confirmed booking, I want to view its time and status so I know when to attend."

**Next step:**

> "As a customer with a Confirmed booking within the allowed window, I want to switch to an open slot so I can adjust my schedule without calling support."

Slices differ in **conditions and outcomes**. If a story still takes a team many weeks without early integration, split further by **workflow branch, rule, segment, status, or data**.

### 11.5. A Context-Rich PBI Template Without Paperwork Bloat

~~~text
PBI ID: BOOK-STATE-01
Related goal:
  Customers book reliably and verify status themselves.
Problem / user:
  Customers who submitted requests don't know outcomes on slow networks.
Value:
  Look up status without creating duplicate requests.
Behavior:
  View status via a validly issued request code.
Slice scope:
  Single consultation type; Pending/Confirmed/Rejected/Unknown statuses.
Out of scope:
  Rescheduling, SMS, and refunds.
Evidence needed:
  Successful lookup tasks; repeat-submit/contact rates in live use.
Acceptance examples:
  Valid code, bad code, undetermined status, access control.
Dependencies:
  Booking API status contract and lookup policy.
Quality:
  Shared Definition of Done, boundary tests, error observability.
Open assumption:
  Can the partner API re-query results after timeout?
~~~

Do not turn every small, low-risk PBI into a heavy template dossier. **Detail should suffice for understanding, deciding, and verifying**, not maximizing filled fields.

## 12. Acceptance Criteria and Given–When–Then Examples

### 12.1. Four Questions Before Picking Criteria

Good acceptance criteria answer:

1. In what **initial state** is the system/user?
2. When the user or system **takes what action**?
3. What **observable/testable result** must follow?
4. Which **rules, permissions, statuses, data, or errors** must be protected?

**Avoid vague lines like "fast, friendly, bug-free"**; they never tell anyone what behavior passes.

### 12.2. Status Lookup Example

~~~gherkin
Feature: Customer looks up booking request status

Scenario: Request is pending confirmation
  Given a customer has a valid request code in PENDING status
  When the customer looks up the request code
  Then the app displays "Dang xac nhan"
  And the app does not state "Lich da duoc xac nhan"
  And the app offers a safe way to recheck status

Scenario: Request has been confirmed
  Given a valid request code with authoritative CONFIRMED status
  When the customer looks up the request code
  Then the app displays the appointment time and matching confirmed status
  And the app does not create an additional booking request

Scenario: Unknown outcome after timeout
  Given the partner outcome is undetermined
  When the customer looks up the request code
  Then the app shows an inconclusive status
  And the app does not guess CONFIRMED or REJECTED
  And the app guides next steps per reconciliation policy

Scenario: Invalid code or insufficient permission
  Given a user lacks permission to view the request
  When the user looks up the request code
  Then the system does not disclose another person's booking info
  And the error message does not leak sensitive details
~~~

ASCII Vietnamese is used in the code block above for easy copying; these are **requirement examples**. When automated, they must bind to real states, permissions, and policies—not merely string matching.

### 12.3. State Table to Catch Contradictions

| Authoritative Status | Customer Wording | Considered Booked? | Safe Action |
| --- | --- | --- | --- |
| **PENDING** | "Processing request; final outcome not yet ready." | **No** | Recheck via code or await appropriate notification. |
| **CONFIRMED** | "Appointment confirmed." | **Yes**, if data is authoritative. | View details and valid next steps. |
| **REJECTED** | "Request could not be accepted." | **No** | Give non-sensitive explanation and way to pick another request. |
| **UNKNOWN** | "Outcome undetermined; checking." | **No** | Lookup/reconcile or contact support per procedure. |

**UNKNOWN is an illustrative status that distributed systems may need**, not a rule forcing every Booking API to adopt that exact name. The core point is **never equating a missing response with failure or success**.

### 12.4. Acceptance Criteria Go Beyond the Happy Path

In booking transactions, inspect:

- Repeat submits with the same request and idempotency key.
- Two users racing for one slot near-simultaneously.
- Partner timeouts **after** accepting a request.
- Expired data, expired sessions, revoked access.
- Invalid codes, missing codes, repeated bad entries.
- Users in different time zones, date crossings, cancelled slots.
- Slow or out-of-sync state updates across components.
- Accessibility and messaging on weak networks.

Not **every rare edge case belongs in one story**, yet conditions **mandatory for the current slice's safety** cannot be deferred just to look "small."

### 12.5. Distinguishing Acceptance Examples from Definition of Done

**Acceptance criteria** for BOOK-STATE-01 might say:

> "If status is PENDING, UI must not display Confirmed and provides a lookup path."

**Shared DoD** might include:

- Essential automated tests run and pass.
- Code reviewed to standards and contract-compatible.
- Changes integrated into the product.
- Security and data permissions checked appropriately.
- No unresolved critical defects in change scope.
- Observable/recoverable per operational requirements.

**DoD does not dictate business rules per story; acceptance criteria do not replace shared quality standards.** Both must fit context without forcing every team to copy this exact illustrative checklist.

## 13. Definition of Done, Increment, Deploy, Release, and Outcome

### 13.1. States Commonly Mislabeled "Done"

| State | What Exists | What Remains Unproven |
| --- | --- | --- |
| **UI Task Done** | UI runs on mocks/sample data. | Is backend accurate; are real permissions and statuses safe? |
| **API code merged** | Code sits on integration branch. | Do end-to-end behavior, tests, and ops meet standards? |
| **PBI meets criteria & DoD** | Integrated work meets applicable quality criteria. | Have real users accessed it or have outcomes improved? |
| **Increment** | Usable product piece meeting DoD and integrated with prior work. | Automatically released to all customers? |
| **Deployed** | Software sits in an environment. | Exposed to users? Creating value? |
| **Released** | A user segment can access the feature appropriately. | Truly used, understood, and hitting outcomes? |
| **Observed outcome** | Evidence of impact in usage context. | Causation certain from before–after alone? |

**Done and release differ.** In Scrum, once a PBI meets DoD, an Increment is born as a usable part of the product; release can happen before Sprint Review if fitting. Sprint Review **is not a mandatory Scrum release gate**.

### 13.2. Quality Conditions Are Never Negotiated Down for Deadlines

Per the Scrum Guide, within a Sprint **quality does not decrease**. If a slice needs anti-duplication protection, it is not Done after testing only one single request. If timeout reconciliation is missing, expose scope and risks—possibly **withholding the affected flow from release** until safe.

**Narrowing scope can be right**; **lowering quality standards to "get Done" is wrong**.

### 13.3. A Small Increment Does Not Mean Small Production Changes Everywhere

Sometimes a tiny UX tweak requires major protocol/transaction adjustments due to coupled architecture. The team can:

- Use a **technical enabler** to cut coupling.
- Refactor safely in tested steps.
- Clarify API contracts first.
- Avoid building unneeded scenarios yet.
- Integrate frequently, using flags where risk fits.

**Never slice by stripping vital protections.** Aim for verifiable value, not forcing every pull request to have identical line counts.

### 13.4. Feature Flags Control Exposure, Not Corrupt Data

A flag can:

- Let internal staff test status UI.
- Enable for an eligible pilot segment once DoD passes.
- Turn off new display if trouble appears.

Yet flags **cannot undo duplicate bookings written, SMS sent, leaked data, or partner events already fired**. Data-writing changes need appropriate rollback/compensation/reconciliation plans.

### 13.5. Release Plan vs. Sprint Plan

**Release Plan** may describe user cohorts, rollout gates, risks, and evidence before expanding. It is an **optional organizing tool**, not a formal Scrum Guide artifact.

**Sprint Plan / Sprint Backlog** is the plan Developers create to hit the Sprint Goal; it comprises **Sprint Goal, selected PBIs, and execution plan**, adapting as knowledge grows.

One Sprint can produce multiple Increments. One release may combine one or more Increments depending on purpose and conditions. **There is no rule saying "only one release per Sprint."**

### 13.6. Closing the Loop by Observing Value

After release:

1. Monitor errors/incidents and recovery capability.
2. Confirm telemetry tracks intended events and denominators.
3. Observe whether customers find and grasp the new behavior.
4. Read support feedback and unexpected cases.
5. Weigh **keep, adjust, expand, or stop** per guardrails.
6. Update the Product Backlog and hypotheses; never treat "shipped" as the end of learning.

**A finished Increment enables learning from usable software**, yet does not guarantee product outcomes improve automatically.

## 14. Ordering the Product Backlog by Value, Risk, and Learning

### 14.1. Do Not Let "Priority: High" Replace Real Ordering

A Product Backlog must tell participants **which work to consider first given finite capacity**. If everything is marked High while only one group understands Booking transactions, the conflict remains unsolved.

Criteria:

| Criterion | Question |
| --- | --- |
| **Value & Product Goal** | Does the PBI directly advance the priority result? |
| **Impact of delay** | Are there harm, support costs, missed opportunities, real obligations? |
| **Safety / quality risk** | Are there verified bugs needing urgent fix or mandatory controls? |
| **Uncertainty** | Must we learn before building big? |
| **Effort / sliceability** | Can we ship a useful slice at lower cost? |
| **Dependencies / unlocking** | What work unblocks multiple other PBIs? |
| **Capacity & WIP** | Can needed people/teams finish rather than starting too much? |
| **Strategy & deadlines** | Does it align with Product Goal and consequential deadlines? |

**Scores aid conversation, never replace decision accountability.** Serious safety obligations must follow dedicated policies rather than sinking beneath cosmetic features due to low Reach.

### 14.2. An Initial Ordering for the Booking Product

| Illustrative Order | ID | Item | Rationale |
| ---: | --- | --- | --- |
| **1** | **P01** | Fix verified duplicate-booking risk; test concurrency/retry. | Protects customer data and rights; may need urgent response. |
| **2** | **P02** | Spike partner timeout/idempotency contract. | Cuts technical uncertainty blocking multiple solutions. |
| **3** | **P03** | Test Pending/Unknown copy with suitable customers. | Low learning cost; checks status comprehension. |
| **4** | **P04** | Authoritative status and basic lookup behavior. | Slice directly advancing Product Goal. |
| **5** | **P05** | Request code and post-exit lookup. | Cuts repeat submits and support calls. |
| **6** | **P06** | Timeout reconciliation and Unknown handling path. | Safety condition when backend lacks final result. |
| **7** | **P07** | Analyze feedback and repeat, completion, support events. | Learn outcomes/guardrails; safe parts can run in parallel. |
| **8** | **P08** | Simple validated self-rescheduling. | Next value step, depends on policy and status. |
| **9** | **P09** | Confirmation SMS on validated demand. | Lacks evidence SMS solves the root problem. |

**Do not read this as "finish 100% of P01 before reading P02."** P01 triage can start immediately while P02/P03 learn in parallel if capacity exists; P07 instrumentation can start early. Ordering expresses **priority trade-offs**, not a rigid Gantt chart.

### 14.3. Cost of Delay and WSJF Are Optional Heuristics

A relative comparison for sufficiently similar options:

\[
\text{WSJF}=\frac{\text{Relative Cost of Delay}}{\text{Relative Job Size}}
\]

**Purely hypothetical** example on a relative scale:

| PBI | Relative CoD | Relative Size | Illustrative WSJF |
| --- | ---: | ---: | ---: |
| **P02 — Timeout spike** | 12 | 2 | **6.0** |
| **P04 — Status lookup** | 18 | 6 | **3.0** |
| **P09 — Confirmation SMS** | 8 | 5 | **1.6** |

Calculated order: P02, P04, P09. Yet P02 is **solution-unblocking evidence**, not proof it delivers double P04's user value. P01 is a **verified risk**, which cannot sink merely for lacking a Reach score.

**Scrum does not mandate WSJF, RICE, or story points.** They are optional aids to expose assumptions and weigh opportunity costs where fitting.

### 14.4. Balancing Research with Delivery

A Product Backlog may contain:

- Hypotheses needing discovery or prototypes.
- Timeboxed technical spikes.
- PBIs producing usable Increments.
- Bugs and mandatory quality work.
- Observability work enabling real outcome measurement.

**There is no mandatory 20% discovery / 80% delivery split.** Allocation depends on risk, problem clarity, current quality, and Product Goal.

If value hypotheses are weak, building large features wastes effort. If serious data bugs are verified, dragging out UX studies to avoid fixes is improper. **Pick work that informs decisions or delivers next value safely.**

### 14.5. Ordered PBIs Do Not Mean Keeping Everyone 100% Busy

If only one person can test partner APIs, opening five PBIs needing them creates **queues**, not five times the output. Others can assist testing, clear blocking tech debt, or do useful discovery, rather than churning out unintegratable UI.

**Prioritize finishing valuable slices**, not maximizing Started stories.

## 15. From Product Goal to Sprint Goal and Small-Slice Planning

### 15.1. Sprint Goal Is Not a Copy of the Product Goal

Product Goal: **"Customers book and verify appointments reliably without relying on support."**

Illustrative Sprint Goal:

> "Customers submitting a booking request can see accurate status and understand results in a safely integrated flow."

A follow-on Sprint Goal:

> "Customers can recheck status via request code after leaving the page without repeating booking actions."

Sprint Goals are **smaller objectives advancing the Product Goal**, never verbatim copies or full task lists.

### 15.2. In Scrum, Selecting PBIs and Planning Is Collaborative

Sprint Planning answers three topics:

1. **Why:** Why is this Sprint valuable? The Scrum Team defines the Sprint Goal together.
2. **What:** Which PBIs can be Done? Developers discuss with the Product Owner to choose fitting PBIs given capacity and insight.
3. **How:** How will chosen work get done? Developers plan enough to start and adapt as they work.

The Sprint Backlog comprises the **Sprint Goal, selected PBIs, and Increment delivery plan**. Developers own daily planning and adaptation; the Product Owner clarifies value and Product Backlog; the Scrum Master supports Scrum effectiveness.

**Never let the PO or a manager assign individual tasks to Developers and call it Sprint Planning.**

### 15.3. Two-Week Sprint Planning Example — Learning Case Only

Suppose Developers and Product Owner established:

- P01 duplicate bug fix and regression tests are handled as priority risk per required response.
- Spike P02 revealed Unknown must be preserved if the partner has not returned final results.
- The team can finish a **post-submit status** slice in two weeks if contracts and test environments are ready.

Illustrative plan:

| Sprint Backlog Component | Content |
| --- | --- |
| **Sprint Goal** | Customers see accurate booking request results and safe next steps. |
| **Selected PBIs** | Authoritative status and Pending/Confirmed/Rejected/Unknown UI for basic appointment type. |
| **Technical collaboration** | Adapter contract, access control checks, timeout/retry tests, UI accessibility. |
| **Verification** | Acceptance criteria, integration tests, shared DoD, suitable usability review. |
| **Open uncertainties** | Could partner API change semantics? Is request code enough for post-exit lookup? |
| **In-Sprint adaptation** | Developers adapt plans as they learn, negotiating scope with PO without lowering quality or endangering the Sprint Goal. |

**A two-week Sprint does not guarantee a slice finishes in two weeks**; forecasts rest on capacity, engineering, dependencies, and evidence. Never push testing to the next Sprint just to declare a PBI Done.

### 15.4. Release Flow Need Not Wait for Sprint Review

In Scrum:

- Sprint Review inspects the **Sprint outcome and collaborates with stakeholders to adapt future direction**.
- Increments meeting DoD can arise **multiple times per Sprint** and release before Review if release criteria are satisfied.
- Never treat Review as a mandatory Scrum approval gate.
- Retrospective improves Scrum Team quality and effectiveness, not backlog sign-off.

A team can demo a prototype short of DoD **if explicitly labeled a prototype**, never calling it a Done Increment.

### 15.5. When the Sprint Goal Faces Urgent Work

A severe production bug creating duplicate bookings mid-Sprint needs immediate response per policy. Developers and Product Owner inspect **remaining capacity, Sprint Goal, scope, and risks** to adapt.

In Scrum, no changes endangering the Sprint Goal are made; quality does not decrease; scope is clarified/negotiated as more is learned. Only the **Product Owner can cancel a Sprint** if the Sprint Goal becomes obsolete. **Do not cancel Sprints reflexively just over a bug or a delayed PBI.**

### 15.6. Do Not Force All Discovery into Later Sprints

A team can test Pending copy with customers while Developers build the status Increment, given capacity and coordination. New findings refine PBIs or next steps. **Discovery and delivery form a continuous conversation**, not rigid stage gates.

## 16. Using Kanban to Move Value Slices Through the Workflow

### 16.1. Product Backlog Selects Work; Flow Gets It Finished

A well-ordered Product Backlog still fails when:

- Five PBIs sit in design, four wait on review, three wait on testing.
- Developers keep pulling new items to "stay busy."
- Nearly finished PBIs wait on one API specialist.
- Code merges quickly without integrated, verified Increments.

Kanban thinking lets teams see **work items move across real states** and manage **WIP (Work in Progress)** rather than keeping a pretty To Do/Doing/Done list.

### 16.2. Illustrative Definition of Workflow

~~~mermaid
flowchart LR
    A["Ordered Product Backlog"] --> B["Ready to pull when capacity exists"]
    B --> C["In Progress"]
    C --> D["Review and integrate"]
    D --> E["Test / verify DoD"]
    E --> F["Done / Increment"]
    F -. "When release criteria met" .-> G["Released / Observed"]
    C -. "If blocked" .-> H["Blocked: expose reason"]
    D -. "If blocked" .-> H
    H -. "Unblocked" .-> D
~~~

This is an illustrative workflow. Steps like **Review, Test, Integration** vary by technology. What matters is defining:

1. When an item **starts** and **finishes**.
2. States/lanes and **transition policies**.
3. Where items genuinely wait and **who can unblock them**.
4. How **WIP is managed**, including urgent incident rules.
5. How feedback is gathered to **improve flow**.

If cycle time stops at Merge while users wait two more weeks for release, add a supplementary request-to-value measure rather than hiding post-merge waits.

### 16.3. Limit WIP to Finish, Not for Tidy Columns

Suppose Team Booking has four Developers, yet only one knows the partner contract. Starting six PBIs needing that person does not multiply speed sixfold—it builds a **queue**.

A small experiment:

- Pull **new PBIs when bottleneck capacity opens**, rather than everyone starting simultaneously.
- When a PBI awaits review, other Developers **help test/investigate** or clear blockers.
- Track **work item age** to spot stuck items.
- Keep **explicit exceptions for incidents** and mandatory work.
- Revisit WIP thresholds when data shows they are too low or too high.

**There is no "standard" WIP limit for every Scrum Team or product.** Limits are policies shaped by workflow and real completion capability.

### 16.4. Four Flow Metrics and an Example

| Metric | Meaning | Example |
| --- | --- | --- |
| **WIP** | Work items started but not yet finished. | Average 12 PBIs in workflow. |
| **Throughput** | Work items passing Done in a period. | 4 PBIs/week, with consistent PBI definition. |
| **Cycle time** | Time from start point to finish point per item. | Average 3 weeks/PBI in hypothetical workflow. |
| **Work item age** | How long an open item has been in workflow. | PBI-07 is at 11 days; check why. |

In a **sufficiently stable workflow with consistent boundaries**, Little's Law states:

\[
\text{Average WIP}=\text{Average Throughput}\times\text{Average Time in System}
\]

Thus \(12/4=3\) weeks/PBI is a **modeled system average**, not a guarantee every PBI finishes in three weeks. Check work types, arrival changes, open items, and distribution tails.

### 16.5. Do Not Mistake Task Throughput for Value Throughput

A feature split into:

- UI task.
- API task.
- Persistence task.
- Contract-test task.
- QA task.

Five Done tasks **do not automatically equal five Increments**. If the API is unsafe, user behavior is unfinished. Product-level flow should bound **meaningful PBI slices through integrated Done**, while internal tasks aid coordination.

### 16.6. Kanban and Scrum Can Reinforce Each Other

Within Scrum, Developers can use:

- WIP limits while executing PBIs selected for the Sprint Goal.
- Work item age in Daily Scrum to pick which items to finish first.
- Cycle time/throughput in Retrospectives to improve.
- Blocker visualization to resolve cross-team dependencies.

These practices **never replace Sprint Goal, Product Goal, Scrum events, accountabilities, or DoD**. They help create Increments **with less waiting** inside the goal framework.

## 17. Using XP and Engineering Practices to Make Small Slices Truly Safe

### 17.1. You Cannot Deliver Incrementally If Small Changes Break Old Parts

Suppose UI clarifies Pending, yet a Booking Service change causes repeat requests to create extra bookings. The team might ship "small slices" on paper while repair costs climb, trust erodes, and further releases stall.

Technical practices associated with **Extreme Programming (XP)**—**Test-Driven Development (TDD), Continuous Integration (CI), refactoring, pairing, and small releases**—give fast engineering feedback as the product grows incrementally.

### 17.2. TDD Within Technical Hypotheses

When fixing the anti-duplicate invariant, a team can start from behavioral examples:

~~~text
Given exactly one slot remains for specialist at 14:00
When two different requests attempt to confirm that slot simultaneously
Then at most one booking is Confirmed per rules
And the other request receives a valid status/handling path

Given request R1 was already accepted
When client resends R1 with the same idempotency key
Then the system does not create a second booking

Given partner outcome is unknown after timeout
When client looks up R1 status
Then the system does not guess Confirmed without basis
~~~

The team writes **failing tests first**, builds the minimal fix, and refactors under test protection. Still:

- Unit tests alone do not prove transaction race safety in real environments.
- Data constraints, integration, and contract checks must run at suitable layers.
- Reconciliation/compensation may be needed when external actions already occurred.
- Never use "green tests" to bypass applicable security/operational standards.

### 17.3. CI Shortens the Mismatch-Detection Loop

With UI, Booking API, and partner adapter changing together, CI can run:

1. Unit tests for business rules.
2. Contract tests for status APIs.
3. Integration tests for critical interaction paths.
4. Appropriate static/security checks.
5. Migration/schema tests if needed.
6. Building and packaging integratable software.

**No pipeline guarantees zero bugs.** If CI stays flaky or tests miss Pending/Unknown semantics, improve both tests and business contracts.

### 17.4. Pairing to Reduce Knowledge Silos

If only one Developer understands idempotency, they bottleneck every Increment. Purposeful pairing helps:

- Align on anti-duplicate rules.
- Build reliable regression tests.
- Share partner sandbox/environment know-how.
- Create reviewers with full context.

**Pairing does not force everyone to sit in pairs on all tasks.** Judge value by quality, maintainability, and shorter waits—not "hours paired."

### 17.5. Refactoring and Technical Debt Tied to Product Goal

A coupled Booking Service may turn every tiny status change into edits across dozens of files. Technical improvement PBIs have value when they:

- Lower bug risk in critical features.
- Enable smaller, more frequent slices.
- Cut integration testing/review time.
- Reduce reliance on a single specialist or environment.

**Not every "rewrite architecture" pitch outweighs direct user value.** Present evidence-backed risks and opportunity costs, and refactor incrementally under test safety.

### 17.6. Engineering Also Needs Hypothesis–Evidence Loops

Example:

> "If we add booking-status contract tests to CI, adapter semantic mismatches will be caught before late integration, reducing UI rework."

Measure:

- Time from change to defect detection.
- Contract mismatches caught pre-integration.
- Pipeline reliability and false failures.
- Cross-team slice cycle time.
- Contract defects escaping to real environments.

**Technical results serve the Product Goal when they enable safer value delivery**, not merely raising coverage metrics.

## 18. Integrated Walkthrough: Four Small Cycles Toward the Product Goal

The cycles below show a **hypothetical roadmap** illustrating how learning and delivery connect. They are **not four mandatory Sprints**, nor is each guaranteed to take two weeks.

### 18.1. Starting with Baseline and Safety Decisions

Product Goal:

> "Customers book and look up consultation appointments reliably, with minimal support calls to check outcomes."

Hypothetical baseline: 1,000 started sessions; 680 Confirmed in 24h; 255/850 submitted sessions repeated; 150 status inquiries; 2 verified duplicate incidents.

**Mandatory early handling:** Assess and mitigate duplicate-booking risk by severity, protect data, and stop false statuses. This may require immediate incident action rather than waiting for UX A/B test results.

### 18.2. Cycle 0 — Protect Invariants, Reduce Uncertainty

**Purpose:** Establish a safe foundation so subsequent Increments do not amplify bugs.

| Element | Content |
| --- | --- |
| **Problem** | Repeat/concurrent requests can create duplicate Confirmed bookings; partner timeout behavior unclear. |
| **Work needed** | Triage/bug fixes, concurrency tests, timeout/idempotency contract spike. |
| **Tech hypothesis** | Invariants can be enforced at the authoritative write point, exposing Unknown when unresolved. |
| **Output** | Verified anti-duplication mechanism and clear API/reconciliation findings; software meets DoD where changed. |
| **Measure** | Invariant tests, regressions, incident monitoring, sandbox API results. |
| **Next decision** | What status-lookup scope is buildable and which guardrails stay essential? |

**Never claim "new customer value delivered" just for finishing a spike.** Value may be **risk reduction and safe-delivery readiness**; state the work honestly.

### 18.3. Cycle 1 — Understand and Display Post-Submit Status

**Hypothesis H1:** Clear status wording helps customers read Pending/Confirmed/Rejected/Unknown accurately.

**Evidence before heavy building:** Prototype test with eligible customers:

- Present a slow-network scenario right after clicking Book.
- Ask customers to explain what they think happened.
- Observe whether they re-click or want to call support.
- Check comprehension of **"Confirming; final result not yet ready."**
- Note points of confusion and unexpected cases.

**Planned Increment:** Post-submit status UI + authoritative API for single appointment type + access controls + accurate statuses + needed integration and operational checks.

**Out of scope this cycle:** SMS to everyone, self-rescheduling, refunds.

**Must hold true:** On Unknown, UI never says Confirmed or Rejected. If backend cannot guarantee this, fix design or keep the slice out of production.

### 18.4. Cycle 2 — Lookup and Cutting Repeat Submits

**Hypothesis H2:** Customers given a request code and lookup path will repeat-submit less.

**Slice:**

1. Upon valid request acceptance, customer receives an appropriate request code.
2. Customer leaves and returns, looking up status per policy.
3. Lookup never spawns a new booking request.
4. Never exposes another customer's data.
5. When results remain unknown, system clearly states wait/reconcile guidance.

**Acceptance examples:** Valid code, invalid code, unauthorized access, resolved/unresolved status, re-sent request.

**Measure:** Pilot lookup tasks, repeat-submit rate, support contact rate, quality guardrails.

**Next decision:** Is code lookup enough, or do customers still need proactive alerts? If SMS is needed, **demand is backed by data**, not opinions alone.

### 18.5. Cycle 3 — Timeout Reconciliation and Broader Rollout

**Risk/hypothesis:** Partner may process a request even if the client times out. Safe sync/reconciliation is needed to avoid duplicates or wrong statuses.

**Slice:**

- On timeout, Booking Service records a consistent internal state.
- Query/reconciliation path per real contract or suitable handling workflow.
- Clients never receive Confirmed without an authoritative result.
- System flags Pending/Unknown items stuck too long.
- Support has **authorized** lookup info to assist without triggering duplicates.

**Measure:** Share of Unknown statuses unresolved past threshold, blocks/support load, data defects, delivery cycle time.

**Release gate:** Contract and integration tests pass, security/ops obligations met, monitoring/recovery owners assigned.

### 18.6. Cycle 4 — Evidence-Based Next Self-Service Capability

Suppose feedback from prior cycles shows:

- Fewer status questions.
- One customer group still calls support to change appointment times.
- Policy permits changing **one single appointment, fee-free, before a clear cutoff**.

The team can prioritize **basic rescheduling**:

> "As a customer with an eligible Confirmed appointment, I want to switch to an open slot so I don't call support when personal plans shift."

Before building, inspect:

- Change/cancel/slot-holding rules.
- Transactions and consistency across two slots.
- Timeouts/retries and compensation/reconciliation if needed.
- Access permissions and notifications.
- Cases disallowed from changing.

**Do not open full multi-rule rescheduling immediately**, nor call rescheduling "small" if invariants could break.

### 18.7. Connecting Product Goal – Hypothesis – Slice – Evidence

| Cycle | Hypothesis or Risk | Small Work Piece | Verification Evidence | Post-Cycle Decision |
| --- | --- | --- | --- | --- |
| **0** | Repeats can be safely blocked; API timeout uncertain. | Fix/test invariants, timeout spike. | Concurrency tests, sandbox contract, monitoring. | Which status paths are safe to build? |
| **1** | Clear Pending copy aids understanding. | Safely integrated post-submit status. | Usability + semantic correctness/tests. | Needed lookup code? Which copy works? |
| **2** | Lookup cuts repeats and support calls. | Request code and post-exit lookup. | Repeat rate, contact rate, permissions/bugs. | Keep, tweak UX, or test proactive alerts? |
| **3** | Reconciliation cuts stuck Unknowns safely. | Reconciliation/observability for one partner. | Unknown age, tests, safe production data. | Expand partners or revise design? |
| **4** | Customers need self-rescheduling for common cases. | Policy-compliant single reschedule. | Reschedule task completion, errors, support. | Expand rules or stop? |

**Ordering can shift** with evidence. Cycle 3 is sometimes a **safety prerequisite before Cycle 1 or 2**, never deferred for demo speed. This table shows learned and layered capabilities, **never permission to ship unsafe features**.

### 18.8. An Incremental Roadmap Is Not a Scope-Locked Gantt

~~~text
Product Goal: Customers book and verify appointments reliably
  |
  +-- [Protect data / clarify contracts]
  |
  +-- [Post-submit status] --> [Feedback: do customers understand?]
  |
  +-- [Code lookup] ---------> [Feedback: repeats/calls reduced?]
  |
  +-- [Reconcile Unknown] ---> [Feedback: stuck queue/risk cut?]
  |
  +-- [Basic reschedule?] ---> [Only if demand & policy fit]

Each step:
  hypothesis + options + slice + quality + metrics + next decision
~~~

**Question marks on future steps are intentional.** A roadmap shows intent and options, not an obligation to build features whose value is disproven.

## 19. Reading Post-Release Metrics Without Fooling Yourself

### 19.1. A Hypothetical Before–After Dataset

After shipping safety fixes, status explanations, and basic lookup, the team observes another four-week window. Suppose:

| Hypothetical Signal | Baseline (4 Weeks) | Post-Release (4 Weeks) |
| --- | ---: | ---: |
| **Booking sessions started** | 1,000 | 1,200 |
| **Sessions with Confirmed booking in 24h** | 680 | 900 |
| **Sessions with >= 1 submit** | 850 | 990 |
| **Sessions with repeat submit for same request** | 255 | 198 |
| **Status-inquiry support contacts** | 150 | 108 |
| **Verified duplicate-booking incidents in period** | 2 | 0 |
| **PBI slices meeting DoD** | 4 | 6 |
| **Integrated PBIs median cycle time** | 15 working days | 11 working days |

**Note:** These illustrative figures **do not come from a controlled experiment**, and multiple changes likely ran concurrently. Definitions, windows, and scope must truly match to compare; precise-looking tables do not guarantee real-world data reliability.

### 19.2. 24h Confirmed Rate

Baseline:

\[
\frac{680}{1000}\times100\%=68\%
\]

Post-release:

\[
\frac{900}{1200}\times100\%=75\%
\]

**Difference: 7 percentage points** (75% − 68%).

**Relative increase:** \((75-68)/68\times100\%\approx10.3\%\).

Do not write "rate increased 7%" when you mean **7 percentage points**. They mean different things.

### 19.3. Repeat-Submit Rate

Calculated only over **sessions with at least one submit**, not total started sessions:

\[
\text{Baseline}=\frac{255}{850}\times100\%=30\%
\]

\[
\text{After}=\frac{198}{990}\times100\%=20\%
\]

A drop of **10 percentage points**, or a **33.3% relative reduction** from the initial 30%.

This may support the hypothesis "clear status and lookup codes reduce repeat submits," yet still cannot separate effects of:

- New UX copy.
- Idempotency/duplicate-blocking logic.
- Faster API response times.
- Changed share of new customers or devices/networks.
- A logging change altering repeat-submit classification.

**Never credit all 10 percentage points to lookup alone** without suitable design and evidence.

### 19.4. Support Contacts per 100 Sessions

\[
\text{Baseline}=\frac{150}{1000}\times100=15\ \text{contacts/100 sessions}
\]

\[
\text{After}=\frac{108}{1200}\times100=9\ \text{contacts/100 sessions}
\]

A drop of **6 contacts/100 sessions**, or a **40% relative reduction** in this rate.

**Never write "40% fewer customers called"**: the denominator is **contacts per session**, not unique customers. Also examine new-user share, repeat callers, support issue breakdowns, and cases still needing help despite lookup.

### 19.5. Zero Duplicate Incidents Is a Signal, Not Absolute Proof

Verified incidents fell from 2 to 0 across two windows. Encouraging, yet ask:

- Was booking volume or risk exposure comparable?
- Is detection thorough enough to catch rare incidents?
- Were incidents classified and reconciled consistently?
- Do concurrency and idempotency tests still run and pass?
- Is there handling if a wrong post-timeout status surfaces?

**One clean window never proves bugs are impossible.** Keep testing, monitoring, and incident response matched to risk.

### 19.6. Shorter Cycle Time May Have Causes Outside the Feature

Integrated PBI median cycle time fell from 15 to 11 working days, a \((15-11)/15\times100\%\approx26.7\%\) relative drop.

Yet that is a **delivery-process metric**, whereas completion is a **user metric**. Improving CI or lowering WIP—not the status UI—likely sped up Done PBIs. Check:

- PBI counts and complexity across both periods.
- Any very old unfinished PBIs?
- Did start/finish bounds or DoD change?
- Was there post-Done release wait time?
- Did the team handle unusual incidents?

Never mash two changes together and claim "the lookup feature raised Developer productivity 26.7%."

### 19.7. An "Observation – Inference – Decision" Conclusion Table

| Observation | Reasonable Inference / Hypothesis | Cannot Yet Conclude | Next Decision |
| --- | --- | --- | --- |
| Completion 68% → 75%. | Experience/reliability may have improved. | Status UI alone caused all change. | Funnel analysis, segmentation, usage feedback. |
| Repeat submits 30% → 20%. | Customers may face less ambiguity submitting. | Customers all used lookup codes. | Measure lookup success; further usability checks. |
| Status contacts 15 → 9 per 100 sessions. | Customers may self-resolve more cases. | 40% of unique customers stopped calling. | Inspect remaining call reasons, segments, real needs. |
| Duplicate incidents 2 → 0. | Fixes/tests likely cut risk. | Duplicates can never happen again. | Keep tests/monitoring; watch exposure. |
| Cycle time 15 → 11 days. | Flow/integration may have improved. | One framework was the sole cause. | Inspect WIP, blockers, PBI mix, CI, capacity. |

**Study findings need not always prove causation.** They must stay honest enough for Product Owner/Developers to pick the next step or design a sharper uncertainty-cutting trial.

### 19.8. When Stronger Evidence Is Needed

Before heavy investment or broad rollout, you may need:

- Comparing sufficiently similar groups/flows with guardrails.
- Tracking multiple periods rather than one lucky week.
- Segment analysis and confounder tracking.
- Qualitative feedback from customers who failed desired outcomes.
- Inspecting effect size and uncertainty intervals.
- Separate security/data risk reviews—never replaced by conversion A/B tests.

A well-designed A/B test helps some **UI or value** questions, yet never randomize whether real users get **mandatory transaction protections**.

## 20. What to Do When Hypotheses Fail or Impediments Emerge

### 20.1. Four Choices After a Learning Cycle

| Result | Appropriate Action | Example |
| --- | --- | --- |
| **Good hypothesis signals, guardrails hold** | Maintain and consider controlled expansion. | Lookup codes work easily; comprehension rises, support drops. |
| **Value exists, solution misses** | Revise approach / write new hypothesis. | Customers want lookup but forget codes; test secure alternative access. |
| **Insufficient evidence** | Sharpen questions; measure or test further properly. | Tiny usability sample; incomplete access logs. |
| **No value or causes harm** | Stop/reopen options; mitigate risk. | SMS doesn't help status, adds cost, or fires at wrong times. |

**Never keep building a large feature merely because some code is already written.** Sunk cost never makes remaining work valuable.

### 20.2. A Disproven UX Hypothesis

The team believed adding "Please wait" would stop repeat submits. Usability testing reveals users still cannot distinguish **processing** from **failed**.

Possible decisions:

1. Stop expanding a text-only fix.
2. Ask how customers understand final outcomes and verification needs.
3. Trial request codes, authoritative statuses, and a lookup path.
4. Update PBIs/acceptance criteria instead of polishing the old screen.

**Wrong hypotheses prevent building the wrong thing**, if the team is empowered to pivot.

### 20.3. An Unmet Technical Hypothesis

A spike reveals the partner API **cannot query outcomes after timeout** as hoped. Displaying Confirmed after timeout is therefore unsafe.

Options to weigh:

- Negotiate contract/capabilities with the partner.
- Use Unknown status and reconciliation processes meeting obligations.
- Restrict the slice to a partner/flow with reliable confirmation.
- Adopt async handling or compensation if business-valid and safe.
- Defer or drop the feature if it cannot be made safe at acceptable cost.

**Never hide spike findings to protect a roadmap.** Product Owner, Developers, domain experts, and risk owners must update decisions together.

### 20.4. An Oversized or Heavily Dependent PBI

If "self-reschedule any appointment type" takes three teams many weeks, ask:

- Can we start with **viewing reschedule eligibility/policy** before live edits?
- Can we support **one fee-free single appointment type** first?
- Can we test **one verified partner API** first?
- Do we need a **transaction and compensation** enabler/spike first?
- Can feature flags or controlled rollout guard exposure?

**Smaller does not mean weaker safety.** Completed slices must be verified across their declared scope.

### 20.5. Incidents Do Not Wait for Planning Meetings

If production creates duplicate bookings, trigger **incident response** by severity: contain harm, reconcile data, notify appropriately, fix, and verify. Afterward, Product Owner and Developers review **priorities, capacity, Sprint Goal/flow, and forecasts**.

In Scrum, only the Product Owner cancels a Sprint if the Sprint Goal becomes obsolete; **never auto-cancel over one blocker or changed PBI**. Quality never drops to pay for incident response.

### 20.6. When Outcomes Improve Yet Costs Prove Unsustainable

Suppose SMS reduces status questions for one segment, yet operational costs spike, messages double-send, and support faces new complaints. Weigh **net value, cost of delay, operational cost, privacy risks, and alternatives**.

Never decide solely on "how many clicked the SMS link." **The Product Goal aims at reliable self-verification**, not mandating SMS.

### 20.7. Writing a Concise Decision Log

~~~text
Decision: D-BOOK-07
Date / context: Post status-lookup pilot
Related Product Goal: Reliable booking and outcome verification
Hypothesis: Request codes reduce repeat submits and support calls
Evidence: Completion, repeat rate, contact rate, tests/guardrails
Limitations: Before/after window, shifting user mix, concurrent backend edits
Options:
  A. Expand safely
  B. Improve code access flow
  C. Trial proactive alert channel
  D. Stop if risk or value is poor
Decision / decision authority:
PBIs re-ordered or re-scoped:
Review triggers:
~~~

Decision logs capture **rationale and boundaries** without turning minor choices into heavy approval bureaucracy. Handle sensitive info per policy; never paste customer data into public logs.

## 21. Coordinating Multiple Teams to Still Create One Product Value

### 21.1. Splitting Implementers Should Not Split the Product Goal

Suppose:

- **Team A — Experience:** Status UI and usability.
- **Team B — Booking domain:** Anti-duplication rules, transactions, authoritative status.
- **Team C — Integration:** Partner API contracts, alerts, reconciliation.

If three teams independently optimize "finish my part," A calls UI Done, B calls API Done, C calls adapter Done—yet **customers still cannot check post-timeout status**.

The organization needs a **shared Product Goal, transparent product-level value ordering, and integration standards**. In Scrum, multiple Scrum Teams sharing one product **share one Product Goal, one Product Backlog, one Product Owner**, and must **mutually define and comply with one Definition of Done**.

### 21.2. A Dependency Map for the Lookup Slice

~~~mermaid
flowchart LR
    H["Hypothesis H2: lookup cuts repeats"] --> P["PBI: customer looks up status"]
    P --> A["A: Status and code UI"]
    P --> B["B: Authoritative API & permissions"]
    P --> C["C: Partner mapping / reconciliation"]
    A --> X["Contract + integration tests"]
    B --> X
    C --> X
    X --> D{"Meets shared DoD?"}
    D -->|Not yet| F["Fix dependencies / risks"]
    F --> X
    D -->|Yes| I["Integrated Increment"]
    I --> R["Safe release, observe outcomes"]
~~~

Arrows do not mean waiting **100% until one team finishes** before another starts. Teams can **align contracts early, test UI against contract-accurate stubs, integrate frequently**, and verify with the real adapter before claiming Done.

### 21.3. Cross-Team Refinement Serves Slices, Not Task Assignment

In a refinement session for the lookup PBI:

1. Product Owner explains **why** the item matters for the Product Goal.
2. Support/researchers show how customers currently misread Pending.
3. Developers align on **semantics**: accepted, Pending, Confirmed, Rejected, Unknown.
4. Team C states partner API conditions and timeout cases.
5. Team B explains the source of truth and idempotency safeguards.
6. Team A proposes status display and comprehension checks.
7. Everyone clarifies **acceptance criteria, slice bounds, tests, and dependencies**.
8. The PBI updates scope/order as new evidence emerges.

**Refinement is an ongoing activity, not a mandatory formal Scrum event.** Clarify enough to select and build valuable work without scripting next year's details.

### 21.4. Decision Rights Differ by Question

| Decision Type | Appropriate Accountability / Authority |
| --- | --- |
| **Product Goal and Product Backlog order in Scrum** | Product Owner is accountable for value and effective Product Backlog management; consults Developers/stakeholders. |
| **Sprint Backlog and execution** | Developers own the plan and adaptation inside the Scrum Team. |
| **Technical quality and contracts** | Developers/technical authorities coordinate with affected parties, upholding standards and DoD. |
| **Security, sensitive data, over-limit budgets** | Relevant organizational authorities per policy. |
| **Release, rollback, incidents** | Organization-authorized roles per risk and ops; PO/Developers engage where relevant. |
| **Cross-team blocker removal** | Capable/authorized owners for impediments; sponsors when exceeding team boundaries. |

**A Product Owner does not approve every technical commit; a tech lead does not unilaterally reorder product value; a Scrum Master does not assign tasks to individual Developers.**

### 21.5. Use a Dependency View Without Creating a Second Product Backlog

| PBI | Dependency | Collaborators | Unblock Signal |
| --- | --- | --- | --- |
| Status lookup | Pending/Unknown contract | A + B + C | Shared business examples and contract tests. |
| Timeout reconciliation | Partner API, sandbox credentials | B + C + partner liaison | Conclusive spike, clear error path. |
| Anti-duplicate booking | Transaction/constraint & concurrency tests | B + suitable testers | Regression tests passing in meaningful environment. |
| Single reschedule | Cancel/hold rules & payment if linked | PO + domain experts + Developers | Safe scope and clear acceptance criteria. |

**A dependency view highlights blockers for PBIs already in the Product Backlog**, rather than letting three teams re-prioritize off a competing dependency list.

### 21.6. Measuring the Value Stream at Product Level

If A takes 2 days on UI, waits 5 days on B, B takes 2 days on API, waits 4 days on C, then takes 2 days integrating/testing, sequential elapsed time is:

\[
2+5+2+4+2=15\ \text{days}
\]

Direct active work is only \(2+2+2=6\) days; wait time is \(5+4=9\) days. Reporting "A finished UI in two days" **hides true time to value**.

Inspect **blocked duration, work item age, end-to-end cycle time, and Increments meeting DoD**, rather than summing three teams' task counts as delivered features.

### 21.7. One Product vs. Multiple Products

If three teams genuinely build **three distinct products** with separate users, value, goals, and delivery paths, they may need separate Product Goals/Backlogs/POs and portfolio-level funding. Do not cram the entire company into one Product Backlog just because "we share an organization."

**Product boundaries must follow outcomes and value delivery**, not org charts or team headcount.

## 22. Anti-Patterns When Turning Goals into Hypotheses and Increments

| Anti-Pattern | Symptom | Consequence | Correction |
| --- | --- | --- | --- |
| **Product Goal as feature list** | "Ship SMS, loyalty, new UI this quarter." | Team lacks clarity on which user task needs improvement. | Frame desired future value state and outcomes. |
| **Solution before problem** | "Customers call support, so build SMS." | Solves the wrong root cause. | Opportunity map, interviews, data, hypothesis testing. |
| **Unfalsifiable hypothesis** | "Customers will love this." | No signal to pivot. | Write observation/falsification criteria and guardrails. |
| **Endless discovery without decisions** | Constant interviews, no clear next question. | Burns capacity, ships no value. | Timebox; gather evidence enough for concrete decisions. |
| **Spike treated as Done feature** | Sandbox trial counted as customer capability. | Confuses knowledge with Increment. | Record discovery output and remaining PBIs. |
| **Layer splitting UI/API/DB** | Three teams Done separately, no end-to-end behavior. | Late integration, slow feedback. | Vertical slices with integration criteria. |
| **"Small" by dropping safety** | Happy path only; retry/concurrency later. | Data risk and DoD violations. | Shrink business scope/rules; keep guardrails. |
| **Every hypothesis needs code** | Every idea spawns a full feature build. | High learning cost, waste. | Use prototypes, spikes, or research first when fitting. |
| **Measuring clicks only** | Book clicks rise, backend isn't Confirmed. | Misleads outcomes; may raise failed actions. | Measure authoritative statuses per session. |
| **Changing denominator post-launch** | Drop failed sessions to boost completion. | Invalid before–after comparison. | Metric contract; keep definitions and disclose changes. |
| **Confusing percentage points with relative %** | 68% → 75% reported as "7% increase." | Ambiguous or misleading impact size. | Specify 7 percentage points or 10.3% relative per formula. |
| **Gaming dashboards via Done rule** | Done meant tested before, merged now. | Pretty cycle time, undelivered value. | Keep DoD and start–finish bounds consistent. |
| **Counting tasks instead of Increments** | 30 tasks closed while UI lacks API hookup. | Optimizes output without usable software. | Count integrated DoD slices and outcomes. |
| **Starting many, finishing few** | High WIP, PBIs wait weeks for review. | Long cycle times, waiting users. | Kanban flow, finish-first focus, cut blockers. |
| **Review just "demo for boss"** | No feedback or Product Backlog decisions. | Fails to close learning loop. | Inspect outcomes with stakeholders, adapt. |
| **Ship feature, never check outcome** | Close ticket upon release. | Never know if hypothesis created value. | Telemetry, usability, support feedback, review dates. |
| **Good numbers equal certain causation** | Before–after improved, credited solely to UI. | Risks scaling the wrong fix. | Log confounders; use suitable comparison design. |
| **Ignoring open items** | Hard PBIs wait forever outside Done reports. | Hides risk and work debt. | Track work item age, blocked items, WIP. |
| **Ignoring incidents for Sprint Goal** | Duplicate bug pushed to next Sprint. | Customer harm, data/security risk. | Respond per policy; adapt plan transparently. |
| **PO approves tech or Dev changes value** | Overlapping decision rights. | Delays, conflict, dropped accountability. | Clarify PO, Developers, risk/investment authority. |
| **Changing everything at once** | Scrum, Kanban, XP, UI, and arch all swap same day. | Impossible to tell what worked. | Staged learning cycles; log concurrent changes. |
| **Scaling before quality is ready** | Broad rollout because prototype was liked. | System lacks safety or operability. | DoD, contract tests, release guardrails, monitoring. |
| **Decisions locked by roadmap** | New evidence clashes with plan, built anyway. | Sunk cost and product drift. | Update PBIs/scope/forecasts toward Product Goal. |
| **Every stakeholder inserts tickets** | Order flips daily for loudest voice. | Context switching, few Increments. | Intake, PO authority, transparent trade-offs. |
| **Copying another team's Sprint** | Ignores urgent work, dependencies, or capacity. | Rituals fail to improve flow. | Choose Scrum/Kanban/XP blend by context and evidence. |

### 22.1. "MVP" Does Not Mean Unsafe Trial

A **Minimum Viable Product (MVP)** or small verification slice aims to learn at reasonable cost. It **grants zero exemptions for security, data safety, or critical correctness**.

Valid trials:

- Dummy-data prototypes to check comprehension.
- Limited pilots meeting DoD and guardrails.
- One simple appointment type before all types.

Invalid trials:

- Letting a customer group use transactions with known duplicate risk.
- Showing one customer another's data to "test permissions."
- Sending false Confirmed statuses to raise completion rates.

**Limiting features cuts scope—never user-protection duty.**

### 22.2. Do Not Force Every Improvement into a Customer Story Template

Items like **concurrency testing** or **fixing CI** may be vital for the Product Goal without starting "As a customer, I want green pipelines." Document:

- Which technical issue blocks value?
- What risk or wait time has evidence?
- Minimum improvement scope?
- Quality/flow acceptance criteria?
- How it balances against other PBIs?

A healthy backlog holds **features, bugs, enablers, discovery, and quality work**, provided ordering and rationale stay transparent.

### 22.3. Do Not Let Arbitrary Targets Cancel Valid Goals

If a pilot drops repeat submits from 30% to 24% against a 20% target, do not dismiss it as "zero value," nor move the goalpost to declare victory. Ask:

- Does a 6-percentage-point drop matter for users/costs?
- What are the denominator and uncertainty?
- Are guardrails intact?
- Is another low-cost intervention more promising?

**A decision threshold aids trade-offs**, not a scientific law or license to twist numbers.

### 22.4. You Can Stop a Feature While Advancing the Product Goal

Suppose after several loops, customers use lookup well and SMS adds little while cost/opt-in friction blocks adoption. The Product Owner can **drop SMS from near-term ordering**, shifting capacity toward evidence-backed reconciliation or self-rescheduling.

**The Product Goal stays intact** while the solution set adapts. That is feedback-driven adaptability, not lack of commitment.

## 23. Case Exercises and Guided Solutions

Cases work individually, in pairs, or in groups. On product-decision questions, **multiple reasonable answers exist** when backed by clear evidence, boundaries, and verification rules.

### Exercise 1 — Product Goal or Just an Output List?

A team writes:

> "Next quarter's Product Goal: build SMS, add specialist filters, launch new UI, and finish 70 story points per Sprint."

**Questions:**

1. What distinct categories are mixed here?
2. Rewrite a Product Goal for the booking platform.
3. Name two outcomes and one quality guardrail.

**Guidance:** The original mixes features, outputs, and internal capacity metrics. A better Product Goal: "Customers can select, book, and self-verify valid consultation appointments without relying on support calls." Outcomes could be session completion rate and status-inquiry contacts/100 sessions. Guardrails: no duplicate Confirmed bookings per rules, no data leaks or false statuses.

### Exercise 2 — Pick the Problem Before the Feature

Stakeholders demand immediate SMS because many ask "Did my booking finish?" Data shows users leave pages when Pending appears; partner API contracts can timeout.

**Questions:**

1. At least three distinct causal hypotheses?
2. One quick check for each hypothesis?
3. What must not go into an uncontrolled A/B test?

**Guidance:** (1) Customers misread Pending, (2) lack a lookup code, (3) backend lacks status post-timeout. Checks: (1) usability test, (2) prototype/behavior observation, (3) sandbox API/contract test. Never intentionally expose customers to duplicate/false-status transactions to measure conversion.

### Exercise 3 — Writing a Falsifiable Hypothesis

Proposal:

> "Customers like SMS because it's convenient. Building SMS will make the product succeed."

**Questions:**

1. What remains vague?
2. Rewrite with user segment, behavior, evidence, and limits.
3. Name signals that would require revising the hypothesis.

**Guidance:** Clarify user group, reason for calling support, mechanism, and measurement denominator. Example: "Among mobile bookers opted into policy-compliant alerts, sending confirmation upon authoritative status will reduce status-inquiry contacts/100 sessions because customers have out-of-app proof. We will inspect costs, privacy, deliverability, and never send false statuses." If comprehension fails or contacts don't drop, revisit.

### Exercise 4 — Slice by Layer or by Value?

Epic "Self-reschedule consultations" is split:

- Story A: build all reschedule screens.
- Story B: build all endpoints.
- Story C: create database tables.
- Story D: integration testing at quarter-end.

**Questions:**

1. Why does this delay feedback and Increments?
2. Propose three vertical slices.
3. Which conditions cannot wait even in the first slice?

**Guidance:** Layer stories can reach local Done without usable behavior. Slices could be: (1) check reschedule eligibility, (2) change one single slot within valid window, (3) handle timeout/reconciliation and broader rules. Still, anti-duplication and accurate statuses **must exist before or with any slice hitting risk-exposed production**—never defer all safety bugs to step 3.

### Exercise 5 — From Story to Acceptance Criteria

Story:

> "As a customer who booked, I want to look up status by request code so I don't re-submit booking actions."

**Questions:**

1. Write at least four acceptance examples.
2. Name one criterion belonging to DoD rather than story business logic.
3. Give one privacy case.

**Guidance:** Pending must not say Confirmed; Confirmed shows authoritative result; Unknown guides lookup/reconciliation; invalid code leaks no data; lookup creates no new booking. Automated/contract/integration tests per team standard belong to DoD. Unauthorized users cannot view others' bookings by guessing codes.

### Exercise 6 — Is a Spike an Increment?

Team C spends two days testing the partner API and concludes: "No post-timeout status query API exists." The Product Owner says: "Great, we finished part of rescheduling."

**Questions:**

1. What is the spike's output?
2. Can the customer feature count as finished?
3. How might PBIs and design need adjusting?

**Guidance:** The spike yields **knowledge of API limits** to guide decisions, not customer rescheduling capability. Update PBIs, risks, Unknown statuses, and options like reconciliation/redesign/scope cuts before safe implementation.

### Exercise 7 — Done, Deploy, and Release

Lookup UI runs on mocks; the endpoint merged; real contracts went untested. The team reports "Done and deployed to test environment."

**Questions:**

1. Is there a Scrum Increment yet?
2. What evidence is missing?
3. When can it release to real customers?

**Guidance:** Insufficient basis for an Increment without shared DoD, integrated behavior, and safety verification. Missing contract/integration tests, data permissions, real statuses, and operability. Release once DoD and applicable release/compliance conditions pass; Sprint Review is not a mandatory Scrum gate.

### Exercise 8 — Calculating Completion Rate with the Right Denominator

Across two hypothetical windows:

| Metric | Before | After |
| --- | ---: | ---: |
| Sessions started | 500 | 600 |
| Confirmed sessions in 24h | 325 | 420 |

**Questions:**

1. Completion rate per period?
2. Increase in percentage points and relative percentage?
3. Why can't one feature claim full credit?

**Answer:** \(325/500=65\%\); \(420/600=70\%\). Up **5 percentage points**, or \((70-65)/65\times100\%\approx7.7\%\) relative. Periods may differ in user mix, traffic, policies, APIs, and concurrent changes; inspect quality/samples/confounders.

### Exercise 9 — Do Not Confuse Support Contacts with Customers

Before: 90 status calls across 450 started sessions. After: 72 calls across 600 sessions.

**Questions:**

1. Calls/100 sessions before and after?
2. Absolute and relative change in rate?
3. Can we claim "40% of customers stopped calling"?

**Answer:** Before \(90/450\times100=20\); after \(72/600\times100=12\) calls/100 sessions. Down **8 calls/100 sessions**, or **40% relative drop**. Never infer 40% of unique customers, as one user/session can generate multiple calls.

### Exercise 10 — Safety Dropped from a "Small" Slice

A team wants to ship "basic booking in two days" and defer double-submit protection to next Sprint. QA proves two requests can confirm duplicate slots.

**Questions:**

1. Is this valid scope cutting or quality cutting?
2. What other small slice could work?
3. How should leadership/PO decide?

**Guidance:** It drops an **essential safety invariant**. Triage/fix the invariant by severity, run concurrency tests, and withhold unsafe write behavior. You can test UX via prototypes/sandboxes or build a safe read-status slice instead of putting unprotected writes in production. PO orders value within safe bounds; Developers uphold DoD and craft.

### Exercise 11 — Ordering by Score or by Risk?

Hypothetical WSJF table:

| PBI | Relative CoD | Job Size | WSJF |
| --- | ---: | ---: | ---: |
| **A — API timeout spike** | 15 | 3 | ? |
| **B — Confirmation SMS** | 9 | 6 | ? |
| **C — Basic lookup page** | 18 | 6 | ? |

Alongside this, a duplicate-booking bug is verified.

**Questions:**

1. Calculate WSJF and score-based order.
2. How should the duplicate bug be handled?
3. Why can a spike precede a feature?

**Answer:** A \(15/3=5\); B \(9/6=1.5\); C \(18/6=3\). Heuristic order: A, C, B. Duplicate bugs require risk/obligation triage and fixing; never use scores to delay active incidents. Spikes can **unlock safety/feasibility decisions** for C without directly delivering more end-user value.

### Exercise 12 — A Useful Sprint Goal

Product Goal: customers verify bookings reliably themselves. Three Sprint Goal candidates:

- A: "Finish 20 tasks."
- B: "Deliver UI, API, SQL, monitoring."
- C: "Customers can check request status post-submit without clicking Book again."

**Questions:**

1. Which candidate is closest to an outcome-oriented Sprint Goal?
2. What must be verified for C to be feasible?
3. If C fails because the API is unsafe, can Done tasks count as an Increment?

**Guidance:** C aligns closest to value. Clarify authoritative statuses, dependencies, capacity, acceptance criteria, and DoD. Unintegrated tasks failing DoD **cannot count as a quality Increment**; keep forecasts and backlogs transparent.

### Exercise 13 — Is Flow Measuring the Right Slice?

In one week, Team A closes 12 tasks, Team B closes 9, Team C closes 7. The product gains only two integrated PBIs meeting DoD.

**Questions:**

1. Can we report "28 features delivered"?
2. What else should be measured?
3. One way to try cutting waiting?

**Guidance:** No: \(12+9+7=28\) tasks, not 28 features. Measure product-level PBI cycle time, blocked duration, work item age, PBI throughput, and user outcomes. Align contracts/integration earlier, lower WIP on cross-team slices, and relieve reviewer/CI bottlenecks.

### Exercise 14 — Little's Law on a Sufficiently Stable Flow

A workflow has average WIP **15 PBIs**, throughput **5 PBIs/week**. Assume valid boundaries and model conditions.

**Questions:**

1. Modeled average time in system?
2. If WIP drops to 10 while throughput stays 5, approximate result?
3. Can we promise every PBI finishes in two weeks?

**Answer:** \(15/5=3\) weeks; \(10/5=2\) weeks. **Never** promise every PBI finishes in two weeks from an average law alone; inspect distributions, work types, stability, and open items.

### Exercise 15 — An Unconfirmed Hypothesis

After adding lookup codes, repeat-submit rates stay flat; logs show customers received codes yet could not find where to look up after leaving the page.

**Questions:**

1. Which hypothesis is challenged?
2. Must we abandon the Product Goal?
3. Next slice or trial?

**Guidance:** H2 (lookup code cuts repeats) lacks support in the current implementation. Do not drop the Product Goal just because one solution missed. Test an easier-to-find entry point, check customer comprehension, measure lookup task success, and preserve permission and status boundaries.

### Exercise 16 — Multi-Team Sharing One PBI

Team A built status UI, B built booking API, C built partner adapter. A/B report Done; C finds timeouts lack authoritative outcomes.

**Questions:**

1. Is the product-level PBI Done?
2. Which contracts need clarifying?
3. If teams on one product use Scrum, what do they share?

**Guidance:** Not Done until integrated behavior and safe statuses hold. Clarify Pending/Confirmed/Rejected/Unknown contracts, access rights, retry/reconciliation, and end-to-end tests. Scrum Teams on one product share **Product Goal, Product Backlog, Product Owner**, and one **Definition of Done**.

### Exercise 17 — A Good Pilot Does Not Prove Certain Causation

Confirmed rate rises from 68% to 75%. Simultaneously, status UI changed, API retry was fixed, and a partner improved stability.

**Questions:**

1. What can be stated accurately?
2. What cannot be claimed?
3. What is needed to isolate the UI's effect?

**Guidance:** You can state the observed rate rose **7 percentage points** across two consistently defined windows. You cannot credit UI alone. Use suitable comparison design, guardrails, segment/network breakdowns, and sufficient data; test usability or controlled risk-appropriate rollouts.

### Exercise 18 — Keeping the Product Goal Even When Roadmap Shifts

A team spent three weeks on SMS, yet new research shows customers mainly want status reconciliation, not another channel. A director says "we started, so finish it."

**Questions:**

1. What decision trap is this?
2. What options should the Product Owner present?
3. What can stay constant?

**Guidance:** Sunk-cost fallacy. Weigh remaining costs vs. benefits of SMS, prioritize reconciliation where evidence points, narrow or stop SMS if unworthy of investment, honoring any real contracts. The **Product Goal of reliable self-verification** stays while solutions/backlog adapt.

### Exercise 19 — From Unverified Feature to Experiment Canvas

New request: "All customers must have a Rebook Now button upon timeout."

**Questions:**

1. What serious risk does this solution carry?
2. Write a causal hypothesis instead of locking the feature.
3. State a test and guardrails.

**Guidance:** Uncontrolled rebooking risks duplicate slots if the first request actually succeeded. Better hypothesis: customers need to know request progress and how to verify outcomes. Trial status wording/lookup codes on dummy data, test idempotency/retries in sandbox; guardrails: zero duplicates, no false Confirmeds. Expose Retry safely only once contracts and transactions permit.

### Exercise 20 — What Should a Sprint Retrospective Produce?

After three Sprints, many lookup PBIs stall at integration testing. Retrospective concludes only "everyone try harder."

**Questions:**

1. Why is that action hard to verify?
2. One concrete improvement and measurement?
3. Should the Product Goal change?

**Guidance:** "Trying harder" fixes no bottlenecks or verification mechanisms. Trial early contract tests, safe data fixtures, and clear test-environment owners; measure blocked duration, cycle time, build stability, and bugs. No need to drop the Product Goal over delivery issues, yet update the Product Backlog/plan for needed technical improvements.

## 24. 90–120 Minute Workshop: From Product Goal to Hypotheses and First Increment

### 24.1. Prompt and Conditions

Suppose you are a Scrum Team or Agile group serving the consultation-booking product. Proposed Product Goal:

> "Customers can book independently and know for sure the status of valid appointments without calling support."

Stakeholders supply **hypothetical** data:

- 1,000 started sessions; 680 Confirmed within 24 hours.
- 850 submitted sessions; 255 repeat-submitted the same request.
- 150 status inquiries; 2 verified duplicate-booking bugs.
- 12/20 participants in a usability session read Pending as failure.
- Partner API experiences timeouts; lookup/idempotency support unknown.
- Experience team wants SMS; Booking wants transaction fixes; Integration wants API contract checks.

**Mission:** Turn the Product Goal into **opportunities, hypotheses, and an incremental slice sequence**. Never ignore known bugs or claim outcomes without evidence.

### 24.2. Roles in the Activity

With multiple participants, assign viewpoints:

| Discussion Role | Responsibility in Exercise |
| --- | --- |
| **Product Owner / value lead** | Clarify Product Goal, prioritize opportunities/PBIs, explain trade-offs. |
| **Developers** | Propose slices, dependencies, tests, DoD, and execution capacity. |
| **Scrum / flow facilitator** | Keep focus on hypotheses, transparent blockers, and improvement. |
| **Customer / support rep** | Supply user questions, behaviors, and consequences. |
| **Technical / ops specialist** | Raise invariants, timeouts, security, release, and incident paths. |
| **Challenger / reviewer** | Ask what disproves hypotheses and which data is missing. |

If studying solo, **write answers sequentially from each viewpoint** rather than thinking solely as a Developer or Product Owner.

### 24.3. Practice Rounds

| Time | Activity | Output |
| --- | --- | --- |
| **0–10 min** | Draft Product Goal, user group, outcomes, guardrails. | One goal and 3–5 key signals. |
| **10–25 min** | Triage data, build opportunity map; flag incidents needing response. | 3–5 ordered problems and data gaps. |
| **25–40 min** | Write value, usability, feasibility hypotheses and falsification rules. | Three hypothesis cards, each with a test. |
| **40–55 min** | Draw story map, select one end-to-end slice. | User journey, in/out scope for slice. |
| **55–70 min** | Write PBI, user story, Given–When–Then, and DoD. | One implementable/verifiable item. |
| **70–85 min** | Order backlog; pick fitting Sprint Goal or flow policy. | Top backlog and realistic coordination plan. |
| **85–100 min** | Design outcome/flow/quality metrics and release guardrails. | Metric contract and decision milestones. |
| **100–120 min** | Inject new info cards; adapt hypotheses and order. | Keep/adjust/stop decisions with evidence and trade-offs. |

You can fit 90 minutes by trimming critique or prepping ahead. **Real projects need not run meetings by these exact minutes**; preserve the core questions and outputs.

### 24.4. One-Page Template: Product Goal → Hypothesis → Slice → Evidence

~~~text
PRODUCT GOAL
  User group:
  Desired value / future state:
  Outcome indicators:
  Safety boundaries and obligations:

OPPORTUNITIES
  O1 - Problem:
       Evidence:
       Unknowns:
  O2 - Problem:
       Evidence:
       Unknowns:
  O3 - Problem:
       Evidence:
       Unknowns:

HYPOTHESES
  H1 - If ... then ... because ...
       Evidence sufficient for which decision:
       What can disprove it:
       Test:
       Guardrails:
  H2 - ...
  H3 - ...

PRODUCT BACKLOG TOP ITEMS
  ID | Value/risk | Order & rationale | Dependencies | Collaborators

NEXT SMALL SLICE
  User / behavior:
  In scope:
  Out of scope:
  User story or PBI description:
  Acceptance examples:
  Applicable Definition of Done:
  Technical contracts & tests:
  Conditions allowing release:

PLAN
  Sprint Goal / fitting flow policy:
  Waiting items, WIP & capacity:
  Blocking risks:
  Who decides what:

EVIDENCE
  Primary outcome / denominator:
  Diagnostic / flow:
  Quality and guardrails:
  Window & data sources:
  Inference limits:
  When to revisit:

DECISION
  Observed:
  Keep / adjust / expand / stop / learn more:
  Product Backlog changes:
  Next step and rationale:
~~~

**This template is not a mandatory Scrum artifact.** It helps learners connect practices into one grounded narrative rather than disconnected tables.

### 24.5. Condensed Sample Submission

**Product Goal:** Customers book and verify status reliably with minimal support calls.

**Primary outcomes:** 24h Confirmed session rate, repeat-submit rate per submitted session, status inquiries/100 sessions.

**Guardrails:** No duplicate Confirmed bookings, no unverified Confirmed displays, uphold data permissions and operability.

**Chosen opportunity:** Customers misunderstand post-submit status.

**Hypothesis H1:** "Displaying Pending/Unknown with clear copy and a lookup path will improve result comprehension and cut repeat submits, as users won't retry just to check receipt."

**Quick test:** Usability test on status mockups; never expose unsafe transaction bugs to real customers for testing.

**PBI slice:** Customer submitting a single-slot request sees accurate status from authoritative API, receives request code, and has a safe lookup path.

**Acceptance examples:** Pending != Confirmed; Unknown never implies success; invalid code leaks no data; lookup creates no booking.

**DoD:** Integrated UI + API + tests + security/ops per shared standard; no unfinished work marked Done.

**Dependencies:** Timeout spike findings and idempotency policy; known invariants safeguarded.

**Order:** Address duplicate risk by severity first; test partner API; clarify copy/status; only then evaluate SMS or self-rescheduling.

**Execution plan:** Pick a status-focused Sprint Goal or flow policy, sizing to real capacity; never lock fake story-point promises.

**Post-release evidence:** Compare rates using consistent denominators, usability/support feedback, check incidents/tests, disclose confounders.

**Decision:** If comprehension improves yet support calls don't fall, inspect post-exit lookup usability and special user segments before expanding SMS.

### 24.6. Three Event Cards to Stress-Test Plans

**Card A — Verified Incident:** During demo prep, QA finds two Confirmed bookings on the same slot upon retry. Learners must specify **incident response, quality accountability, no-release criteria, and Sprint Goal/backlog impact**.

**Card B — Disproven Hypothesis:** Customers understand Pending after copy tweaks yet still call because they cannot look up after closing the page. Learners must **keep Product Goal, revise hypothesis/solution, slice lookup**, and name needed evidence.

**Card C — Partner Change:** API contract cannot query post-timeout statuses. Learners must **state technical limits, slice bounds, Unknown/reconciliation paths, decision rights, and forecasts**—never guessing Confirmed to make release.

### 24.7. Workshop Evaluation Criteria

| Criterion | Meets Expectations When… | Needs Work When… |
| --- | --- | --- |
| **Product Goal** | States valuable outcome, audience, and measurement direction. | Just a feature list or ticket count. |
| **Opportunities & Hypotheses** | Cites evidence, unknowns, mechanisms, and falsifiers. | Features assumed self-evident. |
| **Tests** | Fits question and risk; produces decision output. | Prototype treated as production safety proof. |
| **Slices** | End-to-end behavior, small scope, clear dependencies. | Split only by UI/API/DB or strips critical bug fixes. |
| **Acceptance / DoD** | Verifiable examples exist; shared quality intact. | Merged code called Done; status/permissions untested. |
| **Ordering & Plan** | Explains value, safety, learning, and capacity. | Everything High or chosen by loudest voice. |
| **Measurement** | Clear denominators, bounds, guardrails, inference limits. | Counts clicks only or shifts definitions on bad results. |
| **Adaptation** | Concrete keep/adjust/stop decisions and backlog updates. | Clings to features due to sunk cost despite feedback. |

### 24.8. How Facilitators Should Give Feedback

Do not ask only "are the boxes filled?" Ask questions capable of flipping decisions:

- **"Which hypothesis could be wrong?"**
- **"If the backend doesn't know the status yet, what does the customer see?"**
- **"Why is this slice valuable without finishing the whole epic?"**
- **"When must we withhold release even if every Developer finished coding?"**
- **"What numbers would make you drop SMS?"**
- **"Are we measuring submit attempts or sessions?"**
- **"If two teams finish separately yet aren't integrated, how do you report it?"**
- **"Who decides ordering changes and who owns quality?"**

**The workshop builds evidence-based decision-making and quality verification**, not an unchanging "perfect plan."

## 25. Checklist Before, During, and After Each Small Increment

### 25.1. Before Selecting an Item

- [ ] **Product Goal** states value and future product state, not just a feature list.
- [ ] Identified users, tasks/journeys, and problems to solve.
- [ ] At least one evidence source exists for the problem, or it is explicitly flagged as an assumption.
- [ ] **Outcomes and guardrails** link directly to the Product Goal.
- [ ] Distinguished **problem/opportunity** from **proposed solution**.
- [ ] Opportunity map and reasonable options exist, not one imposed solution.
- [ ] Verified critical bugs receive **triage/response** instead of waiting on market tests.
- [ ] Product Owner, Developers, and risk/funding authorities share clear scope responsibilities.
- [ ] Product Backlog is ordered by value, risk, uncertainty, dependencies, and capacity.

### 25.2. Before Testing a Hypothesis

- [ ] Hypothesis specifies user segment, context, intervention, and predicted outcome.
- [ ] Conditions capable of **disproving or weakening** the hypothesis exist.
- [ ] Suitable test chosen: interview, prototype, spike, or real Increment.
- [ ] Unready prototypes never hit production merely to gather data.
- [ ] Timebox, scope, participants, data source, and decision output defined.
- [ ] Metric contract covers denominators, window, start/end boundaries, work types.
- [ ] Guardrails cover security, data, quality, operations, and user duty of care.
- [ ] Named authority to halt/alter trials and trigger incident response.
- [ ] "Researched" is never equated with feature DoD completion.

### 25.3. When Slicing and Refining PBIs

- [ ] Story map reflects user journey and behavior, not technical org charts alone.
- [ ] Slice brings **meaningful value or risk reduction** and integrates early.
- [ ] **In-scope / out-of-scope** boundaries stay explicit.
- [ ] Essential safety checks are never stripped to shrink slice size.
- [ ] PBIs/stories capture purpose, actor, behavior, and open assumptions.
- [ ] Acceptance criteria cover success, failure, undetermined states, and permissions as fitting.
- [ ] Business rules and invariants are clarified with domain experts.
- [ ] API, data, environment, skill, and team dependencies are visible.
- [ ] Shared **Definition of Done** remains distinct from single-PBI acceptance criteria.
- [ ] Discovery, spikes, bugs, and enablers are described honestly rather than disguised as fake user stories.

### 25.4. When Planning and Building an Increment

- [ ] Sprint Goal or flow policy focuses the team on **finishing value**.
- [ ] If using Scrum, PO/Developer/SM accountabilities, events, artifacts, and commitments are upheld.
- [ ] Developers create and adapt the Sprint Backlog in Scrum rather than taking unnegotiable task lists.
- [ ] If using Kanban, workflow, WIP, queues, and work item age carry clear policies.
- [ ] If using XP/TDD/CI, tests are meaningful, pipelines trustworthy, and technical risks reduced.
- [ ] Early status contracts and integration checks align UI/Booking/partners.
- [ ] **Merged code, Done tasks, DoD Increments, and releases** are never conflated.
- [ ] Multiple Scrum Teams on one product share Product Goal, Product Backlog, Product Owner, and DoD.
- [ ] Critical tests or known data bugs are never deferred to another Sprint just to declare Done.
- [ ] Release occurs once quality/ops/legal gates pass; Sprint Review is not treated as a mandatory Scrum gate.
- [ ] Data/transaction recovery paths exist; feature flags are never mistaken for full rollbacks.

### 25.5. After Gathering Feedback

- [ ] Outcomes are measured by authoritative behavior/states, not clicks alone.
- [ ] Denominators and windows stay consistent before–after.
- [ ] Percentage points vs. relative percentages are calculated and labeled accurately.
- [ ] Unfinished items, blocked items, WIP, and long waits are inspected.
- [ ] Guardrails checked: errors, security, wrong statuses, support load, operations.
- [ ] Qualitative feedback from customers and builders is read, including disconfirming evidence.
- [ ] Concurrent changes, seasonality, incidents, and sample shifts are noted.
- [ ] Causation is not inferred solely from simple before–after data.
- [ ] Concrete decision reached: **keep, adjust, test more, expand safely, or stop**.
- [ ] Product Backlog and forecasts update when evidence alters choices.
- [ ] Falsified hypotheses are valued as **waste-saving knowledge**, not hidden to protect roadmaps.
- [ ] Next cycle focuses on **Product Goal and current limits**, not chasing story-point optics.

## 26. Core Takeaways

A good Product Goal does not become Increments automatically just by slicing into many tickets. Connect **value goal → real problem → falsifiable hypothesis → fitting test → valuable slice → quality Increment → feedback and next decision**.

Six practical principles:

1. **Start from user outcomes, not features.** SMS, Retry buttons, or new screens are only options; reliable booking and self-verification are what matter.
2. **Reduce big unknowns before heavy investment.** Prototypes, interviews, or timeboxed spikes can disprove assumptions early; yet only software meeting DoD forms a proper Increment.
3. **Slice vertically by value, not horizontally by layer.** UI, API, data, contracts, and tests together create verifiable end-to-end behavior.
4. **Small never means low quality.** Never postpone idempotency, data permissions, authoritative statuses, or known incident fixes.
5. **Measure outcomes, flow, and quality together.** Completion, repeats, support contacts, cycle time, and guardrails carry distinct denominators and boundaries; avoid crediting one feature for all before–after shifts.
6. **Let evidence change the backlog.** When hypotheses fail, adjust or drop options; when new risks or dependencies emerge, adapt scope and forecasts rather than freezing feature lists.

**Scrum** aligns teams via Product Goal, Product Backlog, Sprint Goal, Increment/DoD, and inspect/adapt cycles. **Kanban** manages WIP, flow, and wait times. **XP** protects incremental changeability through TDD, CI, refactoring, and technical collaboration. No framework replaces **understanding users, deciding from evidence, and upholding product quality**.

> **A strong Agile cycle need not deliver more features. It delivers a small, safe slice of value, clarifies what was learned, and helps the team make a smarter next choice.**

### Foundational References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — Agile values: individuals and interactions, working software, customer collaboration, responding to change.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — frequent valuable delivery, collaboration, technical quality, sustainable pace, and self-improvement.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Product Goal/Product Backlog, Sprint Goal/Sprint Backlog, Increment/Definition of Done, Scrum events, and accountabilities.
- [The Kanban Guide](https://kanbanguides.org/) — Definition of Workflow, WIP, throughput, cycle time, work item age, and flow improvement.
- [Scrum.org — The Kanban Guide for Scrum Teams](https://www.scrum.org/resources/kanban-guide-scrum-teams) — using Kanban strategies to support Scrum while keeping Scrum's elements intact.
- [DORA](https://dora.dev/) — capabilities for software delivery performance and operational stability.
- Jeff Patton (2014), *User Story Mapping* — journey mapping and incremental value slicing.
- Teresa Torres (2021), *Continuous Discovery Habits* — linking outcomes, opportunities, solution hypotheses, and continuous testing.
- Kent Beck (2004), *Extreme Programming Explained: Embrace Change*, 2nd ed. — XP principles and practices.
- Nicole Forsgren, Jez Humble, and Gene Kim (2018), *Accelerate* — software delivery capability and organizational quality.
- Don Reinertsen (2009), *The Principles of Product Development Flow* — value stream thinking, queues, cost of delay, and trade-offs.
