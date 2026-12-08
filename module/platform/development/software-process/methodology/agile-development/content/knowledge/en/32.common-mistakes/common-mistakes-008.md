# Treating Every New Request as Immediate Work Because the Team Uses Agile

## Learning Objectives

After this lesson, you can:

- Distinguish **welcoming requirement changes** from **immediately starting work on every request**; explain why these behaviors are not equivalent in Agile.
- Analyze the impact of **interrupting active work, raising WIP, and constantly shifting priorities** on the Sprint Goal, quality, completion times, and team sustainability.
- Classify new requests into **incidents/risks needing immediate action, changes needing clarification, high-value opportunities, routine requests, and unverified ideas**.
- Describe the role of **Product Goal, Product Backlog, and Product Owner** in deciding what carries greater value, goes first, needs discovery, or waits.
- Apply the Scrum Guide accurately: **the Sprint Goal is a commitment**, Sprint scope may be clarified/renegotiated with the Product Owner as more is learned, **without endangering the Sprint Goal** or **lowering quality**.
- Understand how Kanban supports **intake, pull, WIP limits, urgent-work policies, and flow metrics**, rather than equating Kanban with “pulling whatever anyone asks immediately.”
- Ask about **value, genuine urgency, cost of delay, risk, evidence, dependencies, and opportunity cost** before changing plans.
- Design a lightweight yet responsible **intake → clarification → triage → decision → execution/deferral → feedback → learning** flow.
- Practice on an online learning platform context involving mid-Sprint requests, authorization incidents, marketing asks, product ideas, and learner feedback.
- Communicate prioritization choices transparently, including saying **“not doing now”** or **“must pause other work to handle risk.”**

## 1. Opening Scenario: “We’re Agile—Customer Asked, So Build It Now, Right?”

A Scrum Team developing a Java learning platform is on **day four of a two-week Sprint**. Their agreed Sprint Goal:

> **“Enrolled learners can open their first lesson with valid, safe access permissions.”**

Developers are finishing an integrated slice spanning enrollment, permission checks, and lesson UI. That same morning, eight requests arrive:

1. Marketing wants all course-page colors changed before next week’s campaign.
2. An enterprise client asks for a per-employee progress dashboard.
3. A learner reports old links still open private content **even after access was revoked**.
4. The Product Owner hears the **“Start Learning”** button is hard to spot on mobile.
5. A manager wants to swap frontend frameworks because the current stack isn’t “modern.”
6. Developers discover progress data can overwrite when two devices update simultaneously.
7. Support needs clearer messages when users lack permission yet.
8. Another stakeholder requests “AI next-lesson recommendations” because a competitor launched one.

If the team treats Agile as **“accept and execute every change immediately,”** they might:

- Drop near-Done PBIs to start extra tasks.
- Open 8 code branches, 8 meetings, and 8 rollout schedules.
- Skip permission tests to meet marketing’s campaign.
- Turn the Sprint Goal into a meaningless slogan.
- Feel super responsive at first while **delivering usable software even slower**.

A mature Agile team **welcomes and listens to all eight requests**, yet **never defaults to executing all eight in the current Sprint**. They classify, gather evidence, weigh consequences, clarify decision authority, and pick appropriate actions.

**Key takeaway:**

> **Agile calls for responsible responsiveness to change, not unconditionally rewriting plans or shattering workflow every time a new suggestion arrives.**

## 2. What Does Agile Say About Welcoming Change?

The Agile Manifesto values **“Responding to change over following a plan.”** One principle likewise encourages **welcoming changing requirements, even late in development**, for the customer’s competitive advantage.

Yet neither statement equals:

- “Build everything customers ask for.”
- “New requests always outrank active work.”
- “No priorities needed—just react fast.”
- “Whenever a manager says urgent, everything else halts.”
- “Because we’re Agile, any deadline holds even as scope grows.”
- “Every idea arrives with proven value.”

### 2.1. What Does “Welcoming” Mean?

**Welcoming** means:

1. **Listening** to new facts without dismissing them just because they differ from the plan.
2. **Understanding the user problem** or risk behind a proposal.
3. **Weighing value, urgency, and uncertainty**.
4. **Updating decisions, order, or options** when evidence supports it.
5. **Making trade-offs explicit** against current work, quality, and capacity.
6. **Verifying impact** after acting.

Sometimes the right call is **act immediately**. Other times it is **investigate first**, **place in the Product Backlog**, **defer with rationale**, or **decline** because it misses goals.

### 2.2. Both Sides of the Manifesto Hold Value

The Agile Manifesto values items on the left more while recognizing value on the right. **Responding to change** never means discarding **planning** altogether. A plan is an adaptable coordination hypothesis, not a magic promise generating free capacity for every new wish.

Agile principles also stress:

- **Delivering working software frequently.**
- **Simplicity**—maximizing the amount of work not done.
- **Maintaining a sustainable pace.**
- **Daily collaboration** between product and engineering.
- **Regularly reflecting and adjusting** practices.

If every new ask forces extra open work, overtime, and skipped tests, that way of working **violates multiple Agile principles at once**.

### 2.3. “Agile” Means Changing Direction With Grounds

Picture three response levels:

| Behavior | Impact | Illustration |
| --- | --- | --- |
| **Rigid** | Ignores valuable new facts. | “Sprint is locked, so even severe permission bugs wait until next week.” |
| **Chaotic reaction** | Every suggestion interrupts active work. | “New AI idea arrived—whole team pivots immediately.” |
| **Disciplined adaptation** | Takes input seriously and decides via goals, risk, and opportunity cost. | “Permission leak mitigates now; AI idea undergoes value checks and ordering later.” |

**Flexibility is not absence of boundaries.** Clear boundaries and policies help teams respond rapidly to what matters instead of bowing to the loudest voice.

## 3. Why Building Every Request Immediately Usually Slows Teams Down

### 3.1. Unfinished Work Piles Up While Few Items Reach Done

Suppose a team finishes a relatively steady handful of items weekly. When they constantly **start** extra PBIs, items compete for:

- Developer focus time.
- Test environments and reviewers.
- Business decisions.
- Integration/release windows.
- Scarce domain specialists.
- Dependency-resolution capacity.

Starting many items simultaneously raises **Work in Progress (WIP)** without raising **throughput** (items finishing per period).

Common result: near-Done work stalls, completion times stretch, and stale inventory grows.

### 3.2. Context-Switching Costs Stay Invisible on Ticket Boards

A Developer debugging an authorization flaw who switches to recoloring UI may have to:

- Drop their mental model of the bug’s root cause.
- Switch git branches and rebuild environments.
- Re-read conditions and tests upon returning.
- Re-sync assumptions teammates changed while they were away.

This real overhead **never shows up as extra story points**. It creates the illusion you can add work without dropping anything.

Do not assign one fixed context-switching penalty to every team. Instead inspect **interruption counts, queue waits, and aging items** locally.

### 3.3. Simple Flow Illustration

Suppose over a stable period, a system averages **4 PBIs/week** throughput and **8 PBIs** average WIP. Where conditions hold for Little’s Law, average relationship is:

```text
WIP ≈ Throughput × Average Flow Time

Average Flow Time ≈ 8 PBIs / (4 PBIs/week)
                  ≈ 2 weeks
```

If constant intake pushes WIP to **16 PBIs** while throughput stays around **4 PBIs/week**, the illustration suggests average time shifts toward **4 weeks**, **if the system stabilizes under matching assumptions**.

This is **no guaranteed formula** claiming doubled WIP always doubles every PBI’s wait. When work floods in, systems become **unstable**, item mixes and distributions shift, and simple math cannot forecast individual PBIs.

**Practical lesson:** to deliver faster, usually **finish started work before pulling more**, or address capacity/bottlenecks with evidence—never auto-open every request.

### 3.4. Un-Done Work Is Not Yet an Increment

In Scrum, a PBI short of **Definition of Done (DoD)** never counts as part of a completed Increment. Saying “we’re 90% coded on eight new requests” does not equal delivering eight slices of value.

Distinguish:

- **Starting more PBIs.**
- **Finishing more DoD-compliant PBIs.**
- **Delivering usable Increments.**
- **Users actually achieving outcomes.**

These four are never identical.

## 4. Separating Valuable Changes from Immediate-Action Changes

A request can be **highly important** without needing execution today. Conversely, an obscure flaw can **demand immediate action** without adding a single feature.

### 4.1. Importance vs. Proven Urgency Matrix

| | **Proven High Urgency** | **No Immediate-Action Reason Yet** |
| --- | --- | --- |
| **High value / impact** | Mitigate permission incident, stop progress loss, meet verified mandatory date. | Improve core journeys, expand learner reach, cut major tech debt. |
| **Low or unproven value / impact** | Likely driven by a loud voice; verify urgency grounds before interrupting flow. | UI tweaks, unvalidated ideas, “match competitor” wishes. |

This matrix is a **questioning aid**, not an automated priority algorithm. Low-probability, catastrophic-impact risks may demand top priority despite zero prior occurrences.

### 4.2. Five Signs of Justified Urgency

1. **Active or imminent harm:** unauthorized access, data loss, core outage.
2. **Real external deadline:** verified contractual/legal duty, immovable dependency window.
3. **Steep cost of delay:** every day lost causes proven damage or missed opportunity.
4. **Upstream decision dependency:** without locking it, many other items stall or build wrong.
5. **High-value learning chance:** a tiny early test avoids heavy spend on wrong guesses.

Saying “CEO needs it by Friday” gives **stakeholder and constraint context**, yet proves neither **value, capacity, nor trade-off cost**. Clarify consequences and proper decision authority.

### 4.3. “Act Now” Has Many Meanings Beyond Coding Everything Now

Upon receiving a request, an organization can **act immediately** without **building the full solution immediately**:

- **Immediately verify and mitigate** an incident.
- **Same-day clarify** legal constraints or scope.
- **Quickly run a bounded spike/test** to shrink uncertainty.
- **Log promptly** in backlog intake with a follow-up owner.
- **Wait for a clean pull point** to execute formally.
- **Proactively decline** work missing goals or introducing unacceptable risk.

“Not coding now” **never means ignoring the request**.

## 5. Classifying Requests Before Deciding to Build

Teams can align on action-oriented request classes instead of slapping **Urgent** on everything.

| Type | Signals | Fitting Response |
| --- | --- | --- |
| **Safety/data/service incident** | Unauthorized access, progress overwrites, broken billing or core flow. | Triage by impact; **mitigate and recover** per policy, investigate root cause. |
| **Verified mandatory change** | Active regulation, clear contract terms, real deadline. | Verify scope, authority, and plan compliance; prioritize by risk. |
| **Routine product defect** | Behavior deviates from agreed criteria with non-critical impact. | Assess severity, frequency, workarounds; schedule appropriately. |
| **Evidenced new need** | Data shows learners repeatedly blocked at a step. | Product Owner weighs order; test small slice first. |
| **Unverified idea / solution** | “Add AI like competitors,” “recolor boosts conversion.” | Clarify hypothesis and audience; run fitting discovery/test. |
| **Internal improvement work** | Flaky CI, slow dependencies, blocking tech debt. | Assess quality/flow impact; reserve capacity rather than neglecting. |
| **Clarification / info request** | Users ask about permission status or promised updates. | Often solved via **communication/docs**, zero code needed. |
| **Out-of-scope or duplicate** | Capability exists, misses Product Goal, or conflicts with rules. | Explain, point to existing feature, or decline with rationale. |

**Classification never replaces judgment.** A “tiny” UI bug could be an accessibility barrier blocking many learners; a “legal mandate” still needs verifying exact text, scope, and effective dates rather than rumors.

### 5.1. Minimum Triage Checklist

Before inserting work into active execution, ask:

- **Who** is affected, how severely, and how broadly?
- **What** is broken or what value opportunity exists?
- **What evidence** exists vs. pure assumption?
- **If we wait**, what real consequence lands, and when?
- **If we act now**, what pauses or slips?
- What are **permission, data, quality, and obligation risks**?
- **Who holds priority/decision authority** under active governance?
- What is the **smallest verifiable step**?
- **When and how do we update** the requester?

Answering these takes minutes for simple cases—avoid turning it into a multi-day approval form.

## 6. The Product Backlog Is Not a “First-Come, First-Served” Queue

In Scrum, the **Product Backlog** is an emergent, ordered list of what is needed to improve the product. The Product Owner is accountable for **effective Product Backlog management and maximizing value**.

A new proposal might lead to:

- Adding a **Product Backlog Item (PBI)**.
- Updating existing PBI descriptions or order.
- Merging with a similar PBI.
- Splitting a large item into **smaller value slices**.
- Running discovery to cut uncertainty.
- Holding pending fresh evidence.
- Removing from backlog if unneeded.

**Entering the Product Backlog never promises building in the current Sprint—or ever.**

### 6.1. Product Goal Filters Decisions

Suppose the current Product Goal is:

> “Learners can self-enroll and start studying safely.”

Two proposals:

- **A:** fix a bug blocking valid enrolled learners from opening lessons.
- **B:** add a social leaderboard across all courses.

A directly protects **current goal and quality**; B may be a future opportunity yet **remains unproven as higher priority than A**. The Product Owner wants to understand B’s value without breaking current focus automatically.

### 6.2. Order Comes from More Than “Loudest Voice”

Common factors to weigh:

| Factor | Question |
| --- | --- |
| **User value** | Who benefits; is the pain real and severe? |
| **Product Goal fit** | Does this advance the Product Goal? |
| **Risk** | What breaks for users/systems if skipped? |
| **Cost of delay** | Does a real date or event erode value sharply? |
| **Uncertainty** | Do we need a small experiment instead of full build? |
| **Dependencies** | Must this land first so others don’t stall? |
| **Capacity & opportunity cost** | What goes unbuilt if we pick this? |
| **Quality & operability** | Does it affect permissions, data, compatibility, recovery? |

No single prioritization formula is mandated by the Scrum Guide. The Product Owner makes **responsible choices** grounded in value and context, partnering with Developers and stakeholders to grasp options and risks.

### 6.3. All Inputs Are Heard Without Equal Priority Power

Stakeholders, learners, marketing, support, operations, sponsors, and Developers can all **offer valuable input**. Yet they should not **command individual Developers mid-Sprint** and create conflicting agendas.

In Scrum, the Product Owner is **one person**, not a voting committee on backlog order. Writing details can be delegated, yet accountability for backlog effectiveness stays with the PO.

When risks require **incident response**, obey authorized security/escalation protocols; never confuse routine feature ordering with emergency incident handling.

## 7. In Scrum: Scope Adaptation Differs from Breaking the Sprint Goal

### 7.1. Sprint Goal Is Not a Fixed Task Checklist

The **Sprint Goal** is the commitment of the Sprint Backlog, offering **one coherent objective** giving Developers focus and flexibility in how to achieve it.

Sprint Backlog contains:

- **Why:** Sprint Goal.
- **What:** selected PBIs.
- **How:** Developers’ actionable plan to build the Increment.

Plans adjust as teams learn. Thus Scrum is never a timebox “shutting out all new facts” after Sprint Planning.

### 7.2. Guardrails to Uphold During a Sprint

The 2020 Scrum Guide states that during the Sprint:

- **No changes are made that would endanger the Sprint Goal.**
- **Quality does not decrease.**
- The Product Backlog is **refined as needed**.
- Scope may be **clarified and renegotiated with the Product Owner** as more is learned.

It **does not** say:

- Every new request must enter the Sprint.
- Scope can only change at next Sprint Planning.
- The PO can unilaterally pile tasks onto Developers regardless of capacity.
- Developers must work overtime to deliver both old **and** new scope.
- DoD can drop to make “Done” charts look better.

### 7.3. Decision Table When New Requests Arrive

| Situation | Question | Reasonable Action |
| --- | --- | --- |
| Clarification helping achieve Sprint Goal | Does it fit completing the chosen objective? | Developers adapt plan, refine PBI; align with PO if scope shifts. |
| Valuable yet non-urgent new request | Would starting now derail the Sprint Goal? | Product Owner logs, clarifies, and orders in Product Backlog. |
| Newly discovered essential capability | Can scope adjust while keeping Sprint Goal and DoD? | Developers and PO renegotiate scope/plan transparently. |
| Severe permission/data risk found | Does policy demand immediate mitigation? | Mitigate safely; assess plan impact transparently. |
| Sprint Goal turned obsolete | Did the goal lose meaning, not merely become hard? | **Only the Product Owner has authority to cancel the Sprint** per Scrum Guide. |

Sprint cancellation is an exception when the **Sprint Goal becomes obsolete**, never a routine reflex whenever new requests appear or forecasts slip.

### 7.4. “Protect the Sprint Goal” Never Means Hiding Risks

Suppose while building permissions, the team finds an endpoint letting unauthorized users read private content.

User safety may require **immediate mitigation** and instant work shifts. Nobody should argue “Sprint is locked, leave the leak live for six days.”

Yet post-mitigation, **adjust plans transparently**: state what shifted, what can still meet DoD, who decides, and whether the Sprint Goal holds.

### 7.5. “Definition of Ready” Is No Mandatory Hard Gate

Teams may use readiness guidelines before pulling PBIs, yet **Definition of Ready is not a Scrum Guide artifact or commitment**. Never hide behind “not Ready” to reject valid feedback or urgent risks; conversely, never use Agile to code items **lacking clear behavior and acceptance rules**.

**Right-sized clarification** speeds response without inventing heavy gates.

## 8. In Kanban: Pull and WIP Do Not Mean Accepting Infinite Work

Kanban focuses on **workflow**, explicit policies, WIP control, and data-driven improvement.

Core flow metrics:

- **WIP:** items started but not yet Finished.
- **Work item age:** elapsed time of active items.
- **Throughput:** items finished per unit time.
- **Cycle time:** completion duration of Done items.

Per The Kanban Guide, teams define a **Definition of Workflow (DoW)** covering Start/Finish boundaries, work states, WIP control, explicit policies, and an appropriate **Service Level Expectation (SLE)**.

### 8.1. From Push to Responsible Pull

**Push:** someone dumps more work onto busy people without checking WIP or policy.

**Pull:** when suitable capacity opens and policies permit, the team **pulls the next prioritized item** into the workflow.

An item sitting in intake **need not be pulled immediately**. The aim is helping teams **finish work** instead of starting uncontrollably.

### 8.2. Separate Intake Backlog from Active WIP

```text
Request arrives
   -> Intake / Uncommitted
   -> Triaged, clarified, ordered
   -> Ready for Pull
   -> In Progress (counted in WIP per DoW)
   -> Review / Test (also WIP if inside boundaries)
   -> Done (per Finish criteria)

Items waiting in intake do not automatically count as active work.
```

Never move stuck items outside WIP columns just to lower WIP numbers. **Boundaries and policies must reflect real workflow.**

### 8.3. Urgent Work and Exception Policies

Some workflows use **classes of service**—such as **expedite**, fixed-date, standard, or intangible/improvement—to weigh handling. This is an **optional practice**, not four rules forced on all teams by The Kanban Guide.

If using **expedite**, make policies explicit:

1. What qualifies as expedite?
2. Who verifies severity and triggers it?
3. What WIP caps or trade-off rules apply?
4. What pauses or stops being pulled?
5. When do we review and exit expedite mode?
6. How do we prevent every stakeholder from flagging items “urgent”?

**Expedite never means “skip quality.”** Severe bugs require fast action while upholding authorization/data controls, tests, and safe recovery.

### 8.4. SLE Is No Promise for Unready Requests

**SLE (Service Level Expectation)** expresses expected workflow transit time at a stated probability based on history.

Saying “SLE is 8 days” never implies any fresh marketing idea **will definitely ship in eight days** regardless of size, constraints, or priority. Check **Start point, item class, percentage, and conditions**.

### 8.5. Kanban Helps Say “Not Pulled Yet” Transparently

A constructive reply:

> “Your request is logged and assessed for value. Currently the team has three near-Done items and one blocker to clear first. Under our pull policy, we haven’t started this yet; it sits in our ordered queue and will be revisited as capacity opens or new evidence shifts priorities.”

That is **managing flow**, not resisting change.

## 9. A Lightweight Intake and Decision Process

Effective intake avoids multi-tier approval chains. It needs **one visible intake point, clear triage, right decision owners, and a feedback loop**.

### 9.1. Request Processing Flow

```mermaid
flowchart TD
    A["New request / feedback"] --> B["Log source, impact, evidence"]
    B --> C{"Active safety / data / service hazard?"}
    C -->|Yes / credible suspicion| D["Trigger policy-based triage/response"]
    D --> E["Mitigate impact, protect data, verify"]
    E --> F["Update plans and backlog transparently"]
    C -->|No| G["Clarify value, urgency, cost of delay"]
    G --> H{"Justified immediate action?"}
    H -->|Not yet| I["PO reviews, orders Product Backlog / discovers / declines"]
    H -->|Yes| J{"Safe change preserving Sprint Goal/DoD?"}
    J -->|Yes| K["Developers and PO negotiate scope, update plan"]
    J -->|No / unclear| L["Expose trade-offs, find smaller slice or alternative"]
    L --> I
    K --> M["Execute, verify, gather feedback"]
    I --> N["Reply to requester with review point"]
    F --> M
    M --> O["Learn from outcomes and tune decisions"]
    N --> O
```

Branches represent **thinking logic**, not replacing valid security/incident protocols or Scrum roles. In severe safety hazards, **mitigate before routine product-priority cycles**, following confirmed authority and policy.

### 9.2. Simple Intake Template

```text
REQUEST-ID: RQ-042
Reporter / source: Learner feedback via support
Problem: Eligible users sometimes cannot open lesson 1
Who is affected: Validly enrolled learners on mobile
Evidence: Repro steps, version, verified support tickets
Urgency: Assessing impact; not auto-tagged "P0"
Risks: Permissions, data, correctness
Desired value: Eligible learners open lessons immediately
Unknowns: Frequency and cause by app version
Next step: Triage with PO and Developers; check logs/tests
Decision: [Act now / clarify / backlog / defer / decline]
Coordinator: [person tracking follow-through]
Reply to requester: [channel, expected update, no empty promises]
```

This template is **optional**. If existing tools capture these fields cleanly, avoid adding extra forms.

### 9.3. Three Clear Lanes

- **Incident lane:** high-impact/risk incidents handled under urgent policy.
- **Product discovery/backlog lane:** needs, feedback, and opportunities clarified, ordered, and tested.
- **Delivery lane:** selected work matched to capacity, reaching DoD, shipping, and feeding real learning.

A classic error is dumping **all feedback** into the delivery lane simply because it arrived as a “request.” Separate **receiving information** from **committing to build**.

## 10. Cost of Delay and Opportunity Cost: Ask Better Questions Without Fake Precision

### 10.1. What Is Cost of Delay (CoD)?

**Cost of Delay** examines how **waiting another unit of time** impacts an item’s value or risk.

Examples:

- Delaying a fix exposing private content carries **severe risk** money rarely captures well.
- Delaying a verified registration-event feature may **forfeit a real opportunity window**.
- Delaying a page recolor with zero conversion proof likely has **low or unknown cost**.
- Delaying an API contract fix can force **multiple teams to wait and rework**.

Cost of delay **is rarely linear per day**. Some value drops off a cliff after a fixed date, some lingers, and many risks **lack reliable dollar figures**.

### 10.2. Example Choice Between Two Items

Suppose two items **both carry relatively verified value**:

| Item | Estimated Value Lost Per Week Delayed | Estimated Relative Size | Data Caveats |
| --- | --- | --- | --- |
| A — improve enrollment confirmation step | 10 relative value units/week | 2 relative size units | Revenue/impact assumptions remain uncertain. |
| B — tweak secondary label on profile page | 2 relative value units/week | 1 relative size unit | Unclear whether major users care. |

Comparing **relative CoD over relative size**, where units make sense and data suffices:

```text
A: 10 / 2 = 5
B:  2 / 1 = 2

Signal favors weighing A ahead of B in this example.
```

This merely **illustrates a prioritization heuristic**. Numbers 5 and 2 yield neither completion dates, success probabilities, nor Agile rules. Critical security risks **must never be downplayed** just because dollar estimates are small or elusive.

### 10.3. WSJF Is Optional, Not an “Agile Formula”

In some portfolio approaches, **Weighted Shortest Job First (WSJF)** scores **Cost of Delay / Job Size** to inform ordering.

Cautions:

- Neither Agile nor the Scrum Guide mandates WSJF.
- Numerators and denominators are **relative estimates** carrying uncertainty.
- Teams score differently, making cross-team comparisons **invalid without shared anchors**.
- Risks, dependencies, mandatory obligations, and user journeys may **not compress neatly into one score**.
- Never let a formula override **judgment and safety accountability**.

Use scores as **conversation starters**, never automated engines dictating Developer work.

### 10.4. “What Stops If We Start This?” Is Mandatory

If a Sprint already holds 40 planned units and someone asks to add 8, never say:

> “It’s only 20% more—just do all 48.”

Ask instead:

- Which scope enters and **why**?
- Does it serve the Sprint Goal, or how does it affect it?
- Which PBIs can be renegotiated, split, or moved out?
- Does it add **new WIP and dependencies** delaying near-Done PBIs?
- Must forecasts or stakeholders be updated?
- Does it threaten DoD and quality?

**Never promise both old and new scope just to dodge a hard conversation.**

## 11. From Request to Decision: Clear Accountability Without Bureaucracy

New requests need a **clear decision path**, not private chat detours or tasks forced by the loudest voice.

### 11.1. Stakeholders and Accountabilities Working Together

| Party | Primary Contribution | Should Not Do |
| --- | --- | --- |
| **Users / stakeholders** | Share problems, context, impact, real dates, feedback. | Assign tasks directly into Developers’ Sprint. |
| **Product Owner (Scrum)** | Manage Product Backlog effectively, maximize value, keep order transparent. | Promise endless scope without weighing capacity/quality with Developers. |
| **Developers (Scrum)** | Surface risks, estimate/design options, self-manage plans for DoD Increments. | Silently absorb extra work then drop goals or hide un-Done work. |
| **Scrum Master (Scrum)** | Coach Scrum understanding, remove impediments, improve collaboration. | Act as “sole request gatekeeper” or unilaterally assign Developers. |
| **Authorized incident responders** | Verify and mitigate technical/user risks per policy. | Wait for routine feature triage during active hazards. |
| **Dependent teams** | Supply contracts, risks, integration options, aligned capacity. | Break APIs/data silently without notifying consumers. |

**Roles depend on context.** Non-Scrum teams hold equivalent decision rights without forcing Scrum labels. Shared multi-product services need dedicated service-level agreements and priority boundaries.

### 11.2. “Message Received” Is Not a Commitment

Distinguish states clearly:

- **Received:** logged.
- **Clarifying:** verifying impact, goal, or evidence.
- **Triaged:** classified by type and relative urgency.
- **Prioritized:** positioned in an ordered list.
- **Selected/Committed:** pulled into execution within capacity and policy.
- **In Progress:** active work underway.
- **Done:** meeting applicable completion criteria.
- **Released/Observed:** exposed to users with real signals.
- **Rejected/Deferred:** declined or postponed with rationale.

These nine states are **illustrative**, not nine mandatory columns. What matters is **never phrasing “received” so requesters hear “committed.”**

### 11.3. Concise Decision Record

```text
REQUEST: RQ-050 — Reorder recommended lessons

Source: Feedback from 6 learners via support
Problem: "Recommended next" differs from unfinished lesson
Evidence: 6 contextual cases; full-cohort rate unknown
Impact: Navigation confusion, likely raises search time
Urgency: Insufficient grounds for critical incident tag
Goal fit: Yes; requires clarifying "unfinished" business rule
Decision: Run discovery / tiny verification slice; hold API changes for now
Trade-off: Keep active permission fix as top priority
Coordinators: PO + Progress/UI Developers
Review trigger: After reproducing and checking segment data
Reply to requester: Confirm logged, explain what is being checked
```

Requesters feel **taken seriously** even before a line of code changes.

## 12. Communicating With Stakeholders When Work Cannot Start Immediately

Saying **“not doing now”** does not reject the need. State **why, what trade-offs apply, review triggers, and next steps**.

### 12.1. Four-Part Response Formula

1. **Acknowledge the issue:** “We understand what is impacted.”
2. **State verification status:** “Here is what we know and what remains unclear.”
3. **Explain trade-offs and current call:** “If done today, what risks slipping or missing DoD?”
4. **Propose next steps and update date:** “Who reviews it, what tiny check can run, and when will you hear back?”

### 12.2. Script for a Non-Urgent Request

> “We’ve logged the AI lesson-recommendation idea. Currently this Sprint focuses on ensuring enrolled learners open the right lesson with valid permissions, and we don’t yet have evidence that AI recommendations outrank fixing access. The Product Owner will review it in the Product Backlog and clarify target learners and expected outcomes. Before committing to a full build, we can test a simpler recommendation option to validate value. We’ll update you after clarification; we can’t promise a release date yet.”

**Avoid:** “No, Agile forbids changing the Sprint.” Scrum allows adaptation; the reason is **insufficient urgency and capacity to outrank active work today**.

### 12.3. Script When Sprint Scope Must Adjust

> “The newly confirmed access flaw carries serious learner impact, so we must fix it before expanding features. To protect the Sprint Goal and Definition of Done, Developers and the Product Owner are reviewing active PBIs to adjust scope and update our forecast. A secondary UI polish item may leave this Sprint; we’ll report clearly what reaches Done and what stays open.”

**Avoid:** “Boss said urgent, everyone work overtime to keep everything.” That hides **opportunity cost** and pushes quality risk onto users.

### 12.4. Script During Suspected Incidents

> “The report of content access after revoked enrollment is under urgent risk verification. Responders are checking scope and applying mitigations per policy. We cannot confirm root cause or affected user counts until evidence lands. Rollout plans and updates will follow impact and safety checks.”

Never promise “fixed” just for flipping one flag before **verifying data and alternate API paths**.

### 12.5. Helpful Negotiation Questions

Instead of “Yes or no?”, ask:

- “If needed **before a specific date**, what happens if it slips?”
- “Among these three asks, **which drives the single most important outcome**?”
- “If scope adjusts, **what can wait** while still hitting the core goal?”
- “Is there a tiny slice solving the main pain first?”
- “Can we **test demand** via prototype/interviews before building fully?”
- “Are there mandatory **security, permission, data, or contract** constraints still unclarified?”
- “What trigger would make ‘not now’ require **immediate reconsideration**?”

**Scope negotiation clarifies value and limits**, not haggling to win.

## 13. End-to-End Scenario: Handling Eight Requests Inside the Java Learning Sprint

Returning to the Sprint Goal:

> “Enrolled learners can open their first lesson with valid, safe access permissions.”

Suppose Developers selected a fitting PBI set and stand on **day 4 of 10 working days**. Numbers are **illustrative**, not a real project.

### 13.1. Request List and Grounded Decisions

| Code | Incoming Request | Evidence / Urgency | Grounded Decision |
| --- | --- | --- | --- |
| **R1** | Marketing wants full course-page color change. | Campaign next week, zero proof color affects current goal. | Clarify impact and date; backlog it, do not interrupt permission work. |
| **R2** | Client wants per-employee progress dashboard. | Potential B2B value; data/admin permission scope unclear. | Discovery and privacy/permission check; order by Product Goal and opportunity. |
| **R3** | Old link opens lesson after access revoked. | Unauthorized-access hazard needing urgent check. | **Triage/mitigate immediately per policy**, check permissions, data, Sprint impact. |
| **R4** | “Start Learning” button hard to spot on mobile. | Real feedback, scale unclear; ties directly to Sprint Goal journey. | Verify quickly via observation/data; if essential tiny fix, negotiate scope with PO. |
| **R5** | Swap frontend library because stack isn’t “trendy.” | Zero proven user impact or technical risk. | Decline immediate start; ask for concrete technical problem if proposing later. |
| **R6** | Concurrent multi-device writes overwrite progress. | Data risk; verify whether live now or only on unreleased branch. | Triage severity, protect data; ensure safe handling before rollout. |
| **R7** | Unpermitted users need clearer messages. | Directly aids journey; may cut support tickets. | Clarify acceptance examples; consider inside current value slice if Goal/DoD hold. |
| **R8** | Add AI recommendations to match competitor. | Unverified value hypothesis, no real deadline. | Research demand if strategically aligned; **do not commit immediate build**. |

**Crucial note:** R3 and R6 hold no rigid “absolute scores.” R6 becomes an immediate emergency if causing live production loss, or gets fixed **before opening new write paths** if confined to an unreleased branch. Base calls on **evidence and impact policies**.

### 13.2. Decision Order in Triage

A brief sync among informed, authorized owners:

1. **Mitigate R3 first:** protect learners, inspect real revocation enforcement and related endpoints.
2. **Assess R6 severity:** live data loss or unreleased write path; pause rollout if needed?
3. **Protect the Sprint Goal:** which parts of “open lesson safely” must finish for a usable Increment?
4. **Check R4 and R7:** can either resolve within the slice cheaply with direct value?
5. **Product Owner orders remaining items:** R1, R2, R5, R8 weighed by goals, value, evidence, real deadlines.
6. **Expose changes transparently:** document reasons, impacts, and updated forecasts when scope shifts.
7. **Notify requesters:** confirm input was heard and state next steps.

Not all eight become PBIs. Some are incidents, discovery questions, or declined ideas.

### 13.3. Illustrative Sprint Scope Adjustment Table

Suppose the Sprint started at **40 internal estimate units**. Some PBIs already hit Done. After reviewing risks and goals, team and PO adjust:

| Event | Sprint Scope | Notes |
| --- | ---: | --- |
| Day 0 — initial plan | 40 units | Permission and lesson-open slice; clear Sprint Goal. |
| Day 4 — add R3 revocation check in scope | 46 units | **+6 units** over plan; never equate units to fixed hours. |
| Day 4 — return non-essential secondary UI polish to Product Backlog | 41 units | **−5 units** un-Done; never counted as finished. |
| Day 7 — clarify R7, re-slice item without altering measured scope total | 41 units | Adjust implementation without fabricating extra points. |

This **illustrative adjustment** is valid only if the Sprint Goal stays intact and quality holds. If an incident invalidates the Sprint Goal entirely, follow Scrum Guide cancellation rules rather than hiding behind point math.

### 13.4. Why Report Both Scope and Done?

Before adjusting:

```text
Day 3:
Scope = 40 units
Done  = 12 units
Remaining = 28 units
```

End of day 4:

```text
Day 4:
Scope = 41 units (initially +6, then -5)
Done  = 16 units
Remaining = 25 units
```

Thus:

```text
Done increased by 4 units.
Net scope increased by 1 unit.
Remaining fell by 3 units (28 -> 25).
```

A Burndown dropping 3 units **does not mean only 3 units finished**, because net scope rose 1 unit that day. A Burnup plotting **Done and Total Scope** reveals scope changes clearly.

**Avoid KPI distortion:** 40/41 units illustrate internal sizing, never dollars or fixed per-Developer quotas.

### 13.5. End-of-Sprint Checks

Inspect:

- Does the Increment let **eligible learners open the right lesson** while blocking revoked links?
- Which PBIs **genuinely meet DoD**, including critical tests?
- Does R3 still pose any user or data exposure?
- Was R6 adequately resolved before enabling progress writes?
- Did R4/R7 improve experience per feedback or checks?
- Were removed items **properly returned** to the Product Backlog if still valuable?
- What did the team learn about intake, dependencies, and blockers?

Success is **not** “saying yes to every request”; success is **responsible decisions and shipping a quality Increment with clear goals and feedback**.

## 14. Severe Incidents: Never Use the Product Backlog to Delay Safety

The opposite extreme of “build everything immediately” is **citing a locked Sprint to ignore active harmful incidents**.

### 14.1. Warning Sign Requiring Immediate Action

Suppose a learner reports:

> “I lost access to a paid course, yet my old bookmark still opens private lessons.”

This signals unauthorized-access risk. Never wait for a monthly prioritization meeting to **verify and mitigate** per safety policy.

Equally, avoid assuming total system compromise before **verifying**. Act systematically:

1. **Log** and verify with authorized data/observations.
2. **Assess scope:** which endpoints, versions, and user segments?
3. **Trigger incident response** if severity criteria hold.
4. **Mitigate:** disable leaky route, patch controls, restrict access per authority.
5. **Verify behavior** across happy and unauthorized paths—never just HTTP 200.
6. **Repair/recover data** if corrupted, under a dedicated plan.
7. **Update stakeholders, Sprint plan, and backlog** with knowns/unknowns.
8. **Learn post-incident:** missing tests, flawed choices, earlier detection.

**Never dilute quality** for speed; match **verification rigor to risk and mitigation steps**.

### 14.2. Triage Must Not Tag Every Ambiguity as P0

If a user says “button looks faint,” listen seriously. Yet tagging it **P0** without severity criteria causes:

- Real incidents buried under “urgent” noise.
- Constant context-switching across the team.
- Unrealistic expectations for instant fixes lacking facts.
- Urgent labels losing meaning while WIP climbs.

Define **severity criteria** by impact, blast radius, timing, workaround availability, and obligations. For suspected data leaks, **verify rapidly** instead of waiting for high complaint counts.

### 14.3. Urgent Mitigation Differs from Long-Term Fixes

Stopping harm and fixing root causes are often **distinct stages**:

- **Mitigation:** halt ongoing harm, e.g., disable the leaky route.
- **Repair/Recovery:** fix corrupted state and verify accuracy.
- **Permanent fix:** redesign or update policy to prevent recurrence.
- **Learning:** add tests, observability, runbooks, ADRs, or backlog improvements.

Never close an “Incident Done” merely for flipping a flag while **data or legacy routes remain exposed**.

## 15. Clarify Requests With Examples Before Reacting With Code

Many deceptively simple asks carry **unaligned semantics**. Coding too soon generates rework.

### 15.1. From Vague Wish to Real Problem

Request:

> “Resume Learning must automatically open the most recent lesson.”

Questions to clarify:

- Does “most recent” mean **last opened**, **last unfinished**, or system-recommended?
- Can learners switch across **two devices**?
- If the previous lesson **lost access**, what happens?
- If no unfinished lesson exists, where does it go?
- What if saved progress is corrupted, missing, or overwritten?
- How many steps or what pain does this remove for learners?

Coding without answers leads team B to serve one lesson, team C to render another, costing an extra Sprint to reconcile.

### 15.2. User Story With Purpose and Acceptance Examples

Example:

> **As an enrolled learner**, I want **to return to my unfinished lesson that I still have access to**, so that **I can resume studying without searching manually**.

Scenarios:

```gherkin
Feature: Resume eligible lesson

  Scenario: Learner has access and an unfinished lesson
    Given Lan is logged in and retains access to "Intro Java"
    And the system has an unfinished lesson for Lan per confirmed rules
    When Lan selects "Resume Learning"
    Then the system opens Lan's exact unfinished lesson
    And displays no data from other learners

  Scenario: Lesson access was revoked
    Given Lan previously recorded progress in "Intro Java"
    And Lan no longer holds permission for private lessons
    When Lan uses an old link or selects "Resume Learning"
    Then the system denies access to private content

  Scenario: No unfinished lesson
    Given Lan holds access to "Intro Java"
    And no unfinished lesson exists per business rules
    When Lan opens the course page
    Then the system displays appropriate course-start guidance
```

Gherkin aids shared example dialogue; **writing Gherkin does not automatically create executable tests**. Confirm semantics, wire real tests, and meet DoD.

### 15.3. Sometimes New Requests Need Design Tweaks, Not Heavy Engineering

If learners already have “Resume Learning” yet miss it due to an unclear label:

- Test placement/wording with a small group.
- Gather feedback and observe usage.
- Improve guidance or support copy.
- Ship a tiny verified UI slice.

No need to build a **brand-new AI recommendation service** just because a button was hard to find.

## 16. Cross-Team New Requests Carry Higher Trade-Off Risk

A new ask can touch Catalog, Enrollment, Progress, UI, and Operations at once. If one team dives in solo, others may lack ready **contracts, data rules, or release windows**.

### 16.1. Permission-Rule Change Example

Stakeholder asks:

> “If a learner ever bought a course, keep access open forever even after a refund.”

This is no simple frontend `if` edit. Verify:

- Do business policies and contracts allow it?
- How does it impact refund data, permissions, and other users?
- Which service holds authoritative access truth?
- How do older clients check permissions?
- Do unauthorized-access and revocation tests exist?
- If approved, how do versioning and migration/rollback work?
- Who holds authority to approve the policy and risk?

**“We’re Agile, change it now” answers none of those questions.**

### 16.2. Clarify Dependencies Early

A concise dependency card:

```text
DEP-12 — Verify post-refund access

Requesting team: Learner Experience
Providing team: Enrollment/Access
Unclear rule: access after refund
Decision source: Product Owner + active policy
Affected contract: GET /lesson-access
Risk: private content leak / wrongly blocking valid learners
Pre-rollout gates: contract tests + integration tests
Coordinators: Developers A/C
Next step: align on examples and pick lowest-risk option
```

The goal is **resolving dependencies and protecting data**, not adding meetings to announce “the other team is busy.”

### 16.3. Adding More Work Never Creates Cross-Team Capacity

Pulling another PBI still waits on:

- PO confirming rules.
- Access team updating contracts.
- Progress team keeping data consistent.
- QA/integration environments.
- Ops release authority.

Faster responsiveness comes from **clearing real bottlenecks**, contracts, and early testing—not flipping Priority to **Highest**.

## 17. Protecting Sustainable Pace When Priorities Shift

### 17.1. “Everything Is Priority One” Means Nothing Is Prioritized

When every item is P0, **nothing has clear relative priority**. Developers guess what matters most today while requesters ping nonstop for updates.

Fixes:

- Reserve **severity levels** for incidents, never every idea.
- Maintain a **true ordered** Product Backlog.
- Cap active WIP appropriately.
- Clarify who can **reorder** vs. clarify risks.
- Name **displaced work** whenever exceptions enter.
- Log **deferred or declined** calls with rationale instead of vague limbo.

### 17.2. Never Treat Overtime as “Elastic Agility”

If a Sprint is full and daily requests keep entering, defaulting to **evening overtime** temporarily ships more while causing:

- Shortened testing.
- More bugs and rework.
- Slower responses from fatigue.
- Zero capacity for engineering improvements.
- Burnout, attrition, and single-person dependencies.

Agile’s principle of **sustainable development** calls for a pace teams can maintain indefinitely. When adding work, **rebalance scope, order, and capacity**—never assume infinite human elasticity.

### 17.3. Reserve Capacity for Quality and Improvement

Critical non-feature work includes:

- Permission and data tests.
- CI improvements.
- Cutting flakiness and rework.
- Paying down blocking technical debt.
- Better post-release recovery and observability.
- User research to avoid building wrong features.

If new requests seize 100% of capacity instantly, these investments starve, **degrading future adaptability**.

The Scrum Guide sets no rule requiring “20% for tech debt every Sprint.” Teams and accountable owners adjust investments by **risk, goals, and actual conditions**.

## 18. Measuring the Impact of Constant Reprioritization

Fitting metrics reveal **whether teams adapt usefully or merely get whipsawed**.

### 18.1. Balanced Signal Set

| Question | Possible Metric / Observation | Limitation |
|---|---|---|
| How heavy is new demand? | Incoming requests by type, source, impact. | Higher feedback volume can simply reflect better intake channels. |
| How much work starts without capacity? | WIP snapshots, shifts in In Progress count. | Needs clear Start/Finish and workflow bounds. |
| Are near-Done items dragging out? | Work item age, cycle time, long-tail spread. | PBI types/sizes/definitions may vary. |
| Do interruptions break goals? | Sprint Goal, DoD Increments, unfinished essentials. | Story points do not directly measure Goal attainment. |
| Are urgent tags used honestly? | Expedite count, activation reasons, resolution effect. | Avoid KPIs pressuring teams to hide real incidents. |
| Do new requests create value? | Learner outcomes, permission errors, journey completion. | Requires clean denominators, cohorts, telemetry. |
| Was quality traded away? | Post-release bugs, rework, skipped tests, bad data. | Bug counts can rise initially from better detection. |
| Is the team sustainable? | Qualitative feedback, interruptions, aggregated on-call/overtime trends. | Never use for individual monitoring or rankings. |

### 18.2. Incoming Demand vs. Done Example

Over four hypothetical weeks:

| Week | Untriaged New Requests | PBIs Started | PBIs Meeting DoD | End-of-Week WIP |
| --- | ---: | ---: | ---: | ---: |
| 1 | 5 | 5 | 4 | 7 |
| 2 | 12 | 10 | 4 | 13 |
| 3 | 15 | 12 | 5 | 20 |
| 4 | 9 | 8 | 5 | 23 |

With unchanged workflow boundaries, WIP jumping from 7 to 23 signals **more work starts than finishes**—threatening age and cycle time.

Yet this table **alone** cannot prove incoming requests caused it. Inspect:

- Starting WIP and whether items were canceled or moved off-board.
- Whether PBI types/sizes differed.
- Where items stalled.
- Whether DoD and recording stayed stable.
- Whether urgent incidents pulled capacity into mitigation.

In the table, if initial week-1 WIP was **6**, then `6 + 5 - 4 = 7`, matching week 1; next `7 + 10 - 4 = 13`, then `13 + 12 - 5 = 20`, and `20 + 8 - 5 = 23`. The equation holds **assuming no other removals or cancellations**:

```text
WIP_end = WIP_start + Started - Finished
```

If teams **canceled or returned active items to backlog**, track those separately—never label them Finished to inflate throughput.

### 18.3. An “Intake” List Need Not Be Driven to Zero

A team may hear 100 ideas, select 5 worthy problems, and decline the rest. That represents **healthy value governance**, not “95 overdue backlog debts.”

Never judge a team by **count of unbuilt items** without asking:

- Is it actually needed?
- Do items share deadlines?
- Were they clarified and ordered?
- Did items turn obsolete?
- Should requests be answered with information instead of code?

Good process ensures **visibility, decisions, and replies**, not building every idea.

## 19. Designing a Change-Intake Policy With Periodic Review

A sound mechanism lets teams **decide fast when needed**, without turning daily work into permission-seeking bureaucracy.

### 19.1. Sample Policy for a Scrum Team

Teams can adapt principles like:

1. **One easy-to-find product intake channel:** stakeholders know where to submit needs and feedback.
2. **Important items get tracked IDs:** status, evidence, and replies remain visible.
3. **Product Backlog managed effectively by the PO:** stakeholders contribute without injecting tasks mid-Sprint.
4. **Developers self-manage plans and execution:** negotiate scope with PO as needed, protecting Sprint Goal and DoD.
5. **Dedicated urgent incident triage lane:** driven by impact and real authority, never waiting in routine queues.
6. **Conscious pull:** avoid opening endless items when WIP runs high.
7. **Unproven proposals start as small discovery:** never immediate full-build commitments.
8. **Deferrals/declines include reasons:** note review triggers instead of silent neglect.
9. **Major shifts communicated clearly:** expose effects on goals, scope, quality, and forecasts.
10. **Post-delivery follow-up:** check outcomes and risks rather than stopping at ticket Done.

This is a **reference starter**, not a mandatory Scrum Guide document. Start leaner and tune around real queues.

### 19.2. When Should Backlog and New Requests Be Reviewed?

Not everything awaits one fixed meeting:

- **Immediately:** credible safety or severe incident reports needing triage.
- **During PBI clarification:** feedback on behaviors inside active work.
- **Routine refinement/prioritization:** new ideas and non-urgent needs.
- **Mid-Sprint on new evidence:** weigh Sprint Goal impact and negotiate if needed.
- **Sprint Review:** inspect Increment and shifted context with stakeholders, adapting Product Backlog.
- **Retrospective:** evaluate whether intake caused interruptions, high WIP, waits, or authority conflicts.

The Scrum Guide **never limits Product Backlog updates to one specific day**. What matters is authorized, transparent, goal-aligned decisions.

### 19.3. A Proper Urgent-Request Policy

Suppose a team defines an expedite class for **incidents harming permissions or data**.

```text
Illustrative "expedite" policy

Triggers when:
- Verified incident or credible suspicion of unauthorized access,
  data loss, core outage; or binding external obligation with verified
  urgent consequence.

Authority:
- Authorized responders verify impact;
  PO is notified of value/plan consequences.

Workflow:
- Assess active work; pause/stop pulling lower-priority work as needed.
- Right owners focus on mitigation, verification, recovery.
- Never lower quality or permission checks merely because it is expedite.

Tracking:
- Trigger time, affected user scope, status, owner,
  recovery choice, exit criteria.

Closure:
- Verify safety and data integrity, update stakeholders;
  restore normal ordering and capture post-incident learning.
```

Policies must align with **real company rules and duties**—never turning into a pass overriding security or legal controls.

### 19.4. A Policy Litmus Test

> “If three stakeholders all shout ‘urgent’ this week, does our policy help us **pick what matters, state trade-offs, and keep quality**, or merely trigger three phone calls interrupting Developers?”

If outcomes still hinge on **who messages an online Developer first**, intake and priority rights need clarification.

## 20. Common Misconceptions and Anti-Patterns

### 20.1. “Welcoming change means building every request”

**False.** Welcoming begins with understanding and weighing new facts; building depends on goals, value, risk, and trade-offs.

**Fix:** log, triage, pick a responsible step, and reply.

### 20.2. “First requested means first built”

**Not value-based prioritization.** A newly reported severe vulnerability outranks yesterday’s cosmetic request.

**Fix:** separate intake queue order from execution priority and verify urgency.

### 20.3. “Senior requester automatically means urgent”

**Unfounded.** Decision authority varies by context, yet impact, constraints, and opportunity cost must still be clarified.

**Fix:** ask about consequences, goals, evidence, and displaced work instead of letting rank decide blindly.

### 20.4. “Once a Sprint starts, all change is forbidden”

**False.** Sprint Backlog and scope can adapt as teams learn per Scrum rules, protecting Sprint Goal and quality.

**Fix:** renegotiate with the Product Owner when needed, preserving transparency.

### 20.5. “The PO can add unlimited tasks mid-Sprint”

**Violates Scrum self-management.** The PO manages the Product Backlog; Developers own and adapt Sprint execution plans.

**Fix:** align on scope, goals, capacity, dependencies, and trade-offs together.

### 20.6. “Refusing extra active work makes us inflexible”

**False.** Keeping sane WIP and finishing slices often lets teams pivot **faster** than having half-finished tasks everywhere.

**Fix:** measure item age, throughput, and interruption cost before judging.

### 20.7. “Every request needs a user story to prove we listened”

**Unnecessary.** Incidents, support questions, research spikes, or declined ideas need not force feature story templates.

**Fix:** manage items by type and next action rather than forcing one mold.

### 20.8. “Entering the Product Backlog promises delivery”

**False.** The Product Backlog is an ordered, evolving list—not a contract guaranteeing every idea ships.

**Fix:** distinguish Received, Prioritized, Selected, Done, and Released.

### 20.9. “Newest requests carry highest value”

**False.** Recency never proves value.

**Fix:** assess Product Goal fit, user impact, risk, cost of delay, and displaced work.

### 20.10. “Tagging Expedite speeds work without hurting anything else”

**False.** Expedites consume finite capacity, disrupt focus, and delay other items.

**Fix:** explicit trigger criteria, caps, and transparent reporting of delayed work.

### 20.11. “WIP limits vanish when stakeholders yell urgent”

**Insufficient.** Valid exception rules may apply, yet changing labels never adds hours to capacity.

**Fix:** explicitly pause competing work and inspect flow effects.

### 20.12. “A scoring formula calculates urgency perfectly”

**Not always true.** Scores guide discussion, yet safety risks, legal duties, and uncertainty rarely reduce cleanly to one number.

**Fix:** treat scores as signals while preserving human judgment and proper authority.

### 20.13. “We can keep adding scope and hit the original date”

**Unfounded without altering capacity/approach.** Added scope impacts forecasts, WIP, and quality.

**Fix:** surface dropped/deferred items, smaller slices, and uncertainty—never promise via story points.

### 20.14. “Story points equal hours, so +3 points = +3 hours”

**False.** Story points are relative team estimates without universal time conversion.

**Fix:** rely on technical analysis, dependencies, and fitting historical data for forecasts.

### 20.15. “Accepting every idea maximizes customer satisfaction”

**Uncertain.** Learners often prefer **one reliable journey** over ten broken half-features; one requester’s wish can harm other users.

**Fix:** verify outcomes and prioritize around real user goals.

### 20.16. “Coding finished means the new request is solved”

**False until meeting DoD, integrating, and reaching target users.**

**Fix:** verify Increments, release rules, and outcome feedback.

### 20.17. “Urgent incidents belong in the normal feature backlog”

**Dangerous.** Active permission/data hazards may require dedicated immediate response.

**Fix:** maintain an incident lane with mitigation, recovery, and communication policies.

### 20.18. “Rejecting all new mid-Sprint ideas protects the Sprint Goal”

**Also wrong.** Some discoveries clarify how to hit the goal or expose false assumptions and deserve open review.

**Fix:** separate knee-jerk rejection from informed scope negotiation.

### 20.19. “Kanban just means throwing everything into Doing”

**False.** Kanban requires explicit workflows/policies, WIP control, and flow metrics.

**Fix:** separate intake backlog from Started items and manage pull.

### 20.20. “Low feature usage means build more features onto it”

**Not necessarily.** Evidence may reveal **it’s time to stop investing** and understand users first.

**Fix:** run discovery/experiments to decide continue, pivot, or stop.

### 20.21. “Saying not now disappoints customers”

**Not always.** Transparent rationale, review triggers, and helpful alternatives build more trust than broken promises.

**Fix:** communicate risks, opportunity costs, and concrete next steps.

### 20.22. “When new asks arrive, overtime handles it”

**Unsustainable.** Fatigue raises defects and rework, shrinking future agility.

**Fix:** balance order, scope, and quality; monitor team sustainability while respecting privacy.

## 21. Practice Exercises

### Exercise A — Separating Welcoming Change from Immediate Build

Mark each statement **true / false / insufficient context** and explain:

1. “Agile encourages responding to change over following a plan.”
2. “Every customer change must be coded in the current Sprint.”
3. “A new request can be heard, analyzed, and declined.”
4. “If a severe data bug surfaces, the team may need to respond before Sprint Review.”
5. “Teams should pull extra work to stay 100% busy.”
6. “Sprint scope can be renegotiated upon new learning, keeping Sprint Goal and quality intact.”
7. “An item logged in the Product Backlog guarantees a release date.”
8. “Declining an unproven feature can be a responsible Agile decision.”

**Suggested answers:** (1) true; (2) false; (3) true; (4) true depending on impact policy; (5) false as a default; (6) true per Scrum Guide; (7) false; (8) true if value was weighed and feedback stays transparent.

### Exercise B — Triaging Eight Learning-Platform Requests

Using **R1–R8 from section 13**, build a table:

| Code | Type | Missing Evidence | Impact If Delayed | Displaced Work If Built Now | Decision / Owner | Reply Date |
| --- | --- | --- | --- | --- | --- | --- |
| R1 | ... | ... | ... | ... | ... | ... |
| R2 | ... | ... | ... | ... | ... | ... |
| R3 | ... | ... | ... | ... | ... | ... |

**Requirement:** do not label everything “urgent”; for R3/R6 distinguish **confirmed live production impact** from **unreleased technical risk**. Draft a fitting reply for R8.

### Exercise C — Negotiated Sprint Backlog Adjustment

A Sprint Goal is “Authorized learners open lesson 1 safely.” Starting scope is **40 internal units**.

On Day 4:

- The team discovers an unprotected access-revocation case needing **6 units** of work.
- A secondary UI polish item (**5 units, not Done**) looks non-essential for the Sprint Goal.
- The team has completed **16 units** to Done by day’s end under current counting rules.

Tasks:

1. Draft the conversation between **Developers and Product Owner**.
2. Compute updated scope after adding 6 and dropping 5 **if agreed**.
3. Compute Remaining from end-of-day scope and Done.
4. Explain why **cutting 5 scope units is not finishing 5 units**.
5. What happens if the removed PBI was actually **essential to the Sprint Goal**?
6. Explain why DoD must not drop to “stay on plan.”

**Suggested answer:** scope = `40 + 6 − 5 = 41`; remaining = `41 − 16 = 25`. The 5-unit PBI left Sprint scope rather than becoming Done; valid choices must protect the Sprint Goal.

### Exercise D — Seeing Impact on WIP

Sample table:

| Week | Started | Finished |
| --- | ---: | ---: |
| 1 | 5 | 4 |
| 2 | 10 | 4 |
| 3 | 12 | 5 |
| 4 | 8 | 5 |

Initial WIP at week-1 start is **6 items**. Assume **no off-workflow transfers or cancellations**.

Tasks:

1. Compute end-of-week WIP for each week.
2. Assess Started vs. Finished trends.
3. Propose two questions to locate bottlenecks.
4. Why doesn’t “working on many items” prove faster value delivery?
5. If three items returned to backlog mid-week, what extra data is needed?
6. Propose one experimental pull/WIP policy **without claiming universal WIP numbers**.

**Suggested answer:** WIP = **7, 13, 20, 23**; watch age, cycle-time distributions, wait states, and work types; off-workflow returns must be tracked separately, never faked as Finished.

### Exercise E — Designing an Expedite Policy

An ops team handles both feature requests and incidents. Every week marketing tags banner tweaks Expedite while a progress-loss bug sits in the normal queue.

Design:

1. Valid triggers for **justified urgent expedite**.
2. Who confirms severity and holds activation rights.
3. How active WIP/work adjusts.
4. Guardrails protecting data and permissions.
5. Updates sent to Product Owner and stakeholders.
6. Exit conditions from expedite status.
7. How to review mislabeled requests **without scaring staff away from reporting real incidents**.

### Exercise F — Writing Non-Committal Feedback Responsibly

An enterprise customer writes:

> “We need a per-employee progress dashboard by Friday. You’re Agile so you can add it immediately.”

Write a **5–8 sentence** response:

- Acknowledge the need and stated deadline.
- Ask **what breaks if late** and actual impact.
- Note permission/privacy rules needing alignment for employee data.
- State current Sprint focus and likely trade-offs.
- Propose the **smallest verifiable next step**.
- Do not promise Friday without evidence.
- Name who reviews it and when they will reply.

### Exercise G — Choosing Between Act Now, Research, and Backlog

Scenarios:

- G1: one learner cannot open lessons due to an outdated client version.
- G2: one customer suggests AI lesson summaries with zero supporting data.
- G3: an API may expose another account’s progress; credible report just arrived.
- G4: swap database engines to cut tech debt without bottleneck metrics.
- G5: an upcoming exam carries a verified contract deadline while needed features remain unbuilt.
- G6: PO receives feedback that a button label confuses many users.

Propose **immediate appropriate action** for each, distinguishing **incident triage, clarification, ordering, discovery, and build**.

**Guidance:** G3 needs rapid verification/mitigation; G2/G4 need problem validation before big bets; G5 needs obligation, impact, and trade-off assessment against active work.

### Exercise H — Separating Cost of Delay from “Feeling Urgent”

Three requests:

- H1: fix a confirmed authorization flaw carrying severe security impact.
- H2: add an event banner ending in two weeks, unproven benefit.
- H3: improve onboarding step showing measurable drop-off.

Tasks:

1. Explain why **H1 should not be forced into a simplistic revenue score**.
2. For H2, what evidence is needed before labeling it fixed-date?
3. For H3, which signals estimate delay cost/value?
4. Pick one item **sliceable for quick learning**.
5. Explain why WSJF scores are not mandatory Scrum rules.
6. Distinguish **absolute value, cost of delay, and opportunity cost**.

### Exercise I — Handling Ambiguous Semantics

Stakeholder says:

> “Resume Learning must open the most recent lesson.”

Tasks:

1. Draft at least five questions on **business rules and permissions**.
2. Write three **Given–When–Then** scenarios.
3. Identify involved teams, APIs, and data.
4. Propose one option **testing demand without building new features yet**.
5. Identify scenarios risking data loss or leaks.
6. Show how to log in the Product Backlog **without promising a delivery date**.

### Exercise J — Picking Fit Metrics

Leadership claims “team is more Agile” because:

- New opened tickets jumped 80%.
- Priority shifts doubled.
- Every request carries `Urgent`.
- Velocity jumped 20%.
- Learners still complain of long waits.

Tasks:

1. Explain why the first four signs **fail to prove improvement**.
2. Choose two **flow metrics** and two **outcome/quality metrics**.
3. Explain how to audit baselines and Definition of Done.
4. Identify one **metric gaming** risk.
5. Propose one small experiment to cut interruptions.
6. State what remains unproven regarding **why** waits stay long.

### Exercise K — Protecting the Sprint Goal Amid Major Changes

A Scrum Team pursuing a Sprint Goal encounters two asks:

- A business refinement helping **achieve the Sprint Goal more accurately**.
- A hot new business opportunity **unrelated to the current goal**.

Outline how Developers and PO should align on:

- What can adapt inside Sprint Backlog?
- When scope must be renegotiated?
- Why quality and DoD stay intact?
- When a Sprint Goal truly becomes **obsolete**?
- **Who holds Sprint cancellation rights**?
- What to reply promptly without promising instant build?

**Suggested answer:** Sprint Goal guides adjustments; scope clarifies/renegotiates with PO; only the PO cancels a Sprint if the Sprint Goal becomes obsolete.

### Exercise L — Designing a One-Week Intake Experiment

Five Developers and one PO get bombarded via direct DMs. Design a one-week experiment covering:

1. One easy-to-use **intake path**.
2. Criteria identifying **critical incidents**.
3. Triage owners and ordering authority.
4. How to signal “received, not yet committed.”
5. How WIP/pull protects near-Done items.
6. Two metrics watching **wait times and interruptions**.
7. Two guardrails for quality and sustainability.
8. Week-end triggers to **keep, adjust, or stop**.
9. Handling a stakeholder who disputes ordering transparently.

**Hint:** avoid long forms or new daily governance meetings if a clear policy and board suffice.

## 22. Workplace Application Checklist

### 22.1. When Receiving a New Request

| Check | Action Question |
| --- | --- |
| **Value & users** | Who needs what, and what real pain exists? |
| **Source & evidence** | Feedback, telemetry, incident, or pure assumption? |
| **Risk** | Does it affect permissions, data, quality, operations? |
| **Urgency** | If delayed, what concrete harm lands and when? |
| **Goal fit** | How does it relate to Product Goal / Sprint Goal? |
| **Trade-off** | If started now, what suffers across WIP, items, DoD? |
| **Authority** | Who orders priorities or triggers incident response? |
| **Small step** | Can we clarify, test, or mitigate before full build? |
| **Feedback** | Does the requester know status and review date? |
| **Learning** | Post-decision/rollout, what outcome gets measured? |

### 22.2. Compact Decision Tree

```text
New request arrives
  |
  +-- Credible or active severe risk?
  |     |
  |     +-- Yes: triage/mitigate, protect data, verify,
  |              expose plan impact transparently.
  |
  +-- No:
        |
        +-- Unclear problem/value? -> clarify / tiny experiment.
        |
        +-- Clear value, not urgent? -> order in Product Backlog.
        |
        +-- Valid grounds to alter active scope?
              |
              +-- Scrum: Developers + PO inspect Sprint Goal,
              |          scope, DoD, and capacity.
              |
              +-- Kanban: check pull policy, WIP, capacity,
                          service class, and ordering.
              |
              +-- If unsafe to pull now:
                    state trade-offs, pick alternative,
                    defer, or decline with rationale.
```

**This tree never replaces applicable incident, security, or legal policies.** High risks must never wait in routine priority queues.

### 22.3. End-of-Lesson Self-Check

| Question | Sign of Proper Understanding |
| --- | --- |
| Does Agile require building every change immediately? | No; welcome input and decide via value and risk. |
| “Welcoming” differs from “committing”? | Listening and assessing never equals committed execution. |
| Is the Product Backlog FIFO? | No; an actively ordered list driven by value and context. |
| Who manages the Product Backlog effectively in Scrum? | Product Owner. |
| Can Sprint scope be clarified/renegotiated mid-Sprint? | Yes upon learning, preserving Sprint Goal and quality. |
| Who holds authority to cancel a Sprint? | Only the Product Owner, when the Sprint Goal becomes obsolete. |
| How does Kanban handle new asks? | Via explicit workflow, pull, WIP, and service-level policies. |
| Does expedite waive DoD? | No; fast handling still protects quality and risks. |
| Why ask “what drops if we start this now?” | Capacity/WIP are finite; changes carry opportunity cost. |
| Must unproven requests be rejected? | They can be clarified or tested small without big commitments. |
| When to mitigate instead of queuing? | When severe incidents/hazards demand policy action. |
| Which metrics expose chronic interruptions? | WIP, age, cycle time, throughput, goals, defects, and defined feedback. |
| What makes a strong “not now” decision? | Rationale, clear state, review owner/trigger, transparent reply. |

## 23. Core Takeaways

1. **Welcoming change is a decision-making capability**, not an obligation to code every new request immediately.
2. **Agile does not discard planning**; it lets plans adapt to evidence while protecting value, quality, and sustainability.
3. **Starting everything immediately spikes WIP and context switching**, stretching cycle times and yielding fewer Done increments.
4. **Requests are not all alike:** permission/data incidents, mandatory duties, routine bugs, evidenced needs, and untested ideas demand distinct responses.
5. **The Product Backlog is ordered by value**, not first-in-first-out or loudest rank. The Product Owner is accountable for backlog management in Scrum.
6. **The Sprint Goal anchors flexibility:** scope clarifies and renegotiates with the PO as learning occurs, without endangering the Sprint Goal or lowering quality.
7. **In Kanban, pull and WIP help finish work.** Conditional expedite policies are no license for endless urgent interruptions.
8. **Immediate action need not mean full-build coding:** verify, mitigate, clarify, spike, or slice small.
9. **Every addition carries opportunity cost.** Before pulling new work, name what delays, what shifts, and open uncertainties.
10. **Transparent “not yet” beats false promises:** record problem, evidence, decision, review checkpoint, and reply to the requester.
11. **Measure real outcomes:** DoD-compliant Increments, user outcomes, quality, flow, and learning—never intake volume or velocity rankings.
12. **Improving intake is part of Agile:** keep policies right-sized, observe impact, adapt, or discard what stops helping.

Before letting a new change interrupt active work, ask:

> **“What decision does this information require right now, who benefits or faces risk, what work gets displaced, and what is the smallest safe step to create value or cut harm?”**

## References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) — “Responding to change over following a plan,” alongside working software, collaboration, and individuals.
- [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — welcoming changing requirements, frequent delivery, simplicity, and sustainable development.
- [The Scrum Guide (2020)](https://scrumguides.org/scrum-guide.html) — Product Owner, Product Backlog, Product Goal, Sprint Goal, Sprint Backlog, mid-Sprint scope negotiation, Definition of Done, and Sprint cancellation authority.
- [The Kanban Guide](https://kanbanguides.org/the-kanban-guide/) — Definition of Workflow, WIP, throughput, work item age, cycle time, SLE, and data-driven improvement.
- [Kanban University](https://kanban.university/) — Kanban Method practices, workflow policies, and handling request classes appropriately.
- [Scrum.org — Evidence-Based Management](https://www.scrum.org/resources/evidence-based-management-guide) — value/evidence-based decisions and improvement, avoiding vanity output optimization.
- [DORA](https://dora.dev/) — safe, stable software delivery capabilities, exploring interplay of releases, quality, and change speed.
- [Martin Fowler — Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — early change integration and verification, lowering pivot risk.
- [Cucumber — Gherkin Reference](https://cucumber.io/docs/gherkin/reference/) — expressing behavioral examples with Given–When–Then to clarify requirements before coding.
- John D. C. Little, “A Proof for the Queuing Formula: L = λW,” *Operations Research*, 1961 — theoretical basis for Little’s Law under suitable conditions; never used to promise completion dates for individual PBIs.
