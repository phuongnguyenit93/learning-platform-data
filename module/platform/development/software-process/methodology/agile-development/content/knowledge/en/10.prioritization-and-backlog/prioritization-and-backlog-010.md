# Keeping a Single Clear Source of Work When Multiple Stakeholders Propose Requests

A software product rarely has just one person proposing work. Users want fewer clicks; sales wants selling features; customer support wants complaints fixed; operations needs incidents resolved; engineering needs lower security risk and better maintainability. Every proposal may look reasonable from its own angle, yet **the team cannot do everything at once**.

If work sits scattered across emails, chat messages, departmental spreadsheets, and developers' private lists, the delivery team runs into three problems:

1. **Nobody knows the shared priority.** Two teams both claim their item is “most urgent.”
2. **Nobody sees full demand and capacity limits.** New tasks get slipped in while already-started items remain unfinished.
3. **Decisions cannot be traced.** Submitters do not know whether their idea was logged, accepted, deferred, or declined—or why.

The Agile solution is maintaining **one authoritative, transparent, refined, and ordered source of work**, where proposals from multiple parties are weighed against product goals and real evidence. In **Scrum**, the **Product Backlog** is that emergent, ordered list of what is needed to improve the product; the Scrum Guide describes it as the **single source of work undertaken by the Scrum Team**. For teams using Kanban or other collaboration methods, the same principle works through a unified intake flow and work board with explicit policies.

This lesson belongs to the **Prioritization and Backlog** chapter of the **AGILE_DEVELOPMENT** module. It connects Product Goal, Product Backlog, user stories, refinement, Scrum, Kanban, feedback loops, and workflow metrics to help teams pick **what is worth doing next**, explain decisions, and adapt as new information surfaces.

## 1. Understanding “a single source of work” properly

**A single clear source of work** is where anyone can look up items managed by the product team and see **purpose, order, status, and decisions** consistently. It provides trustworthy answers to:

- What goal is the product currently pursuing?
- Was my request received and who is reviewing it?
- Which items are prioritized right now, and why?
- What is active, blocked, finished, or not yet selected?
- How do new changes affect committed work?
- When can the team verify outcomes and adjust the backlog?

This **does not mean** every conversation, technical log, design doc, incident record, and brainstorm must live inside one giant file. Teams can use specialized tools; what must remain intact is **one authoritative record for work order and status**, with other systems linking back to it rather than creating competing priority lists.

| Concept | Role | Common Confusion |
| --- | --- | --- |
| **Intake channel** | Where users, sales, support, or engineering submit ideas | Treating each channel as authorized to assign priority and work directly |
| **Idea box / triage inbox** | Holds unverified or undecided inputs | Assuming every logged idea is automatically committed work |
| **Product Backlog** | Refined, ordered list of what is needed to improve the product | An immutable list or indiscriminate wish dump |
| **Sprint Backlog** | In Scrum, Sprint Goal, selected PBIs, and execution plan | A place for stakeholders to inject tasks mid-Sprint |
| **Work board / workflow** | Shows which stage an item is in and what it awaits | A second priority list out of sync with the Product Backlog |
| **Decision log / related docs** | Captures context and rationale of major choices | Separate priority source unlinked from work items |

A Product Backlog can hold **features, bugs, quality improvements, research, technical work, security, and risk reduction**. Not all of them must be written as user stories. Their value can lie in better UX or sustaining reliable value delivery in the future.

### A clear source of work is not a “FIFO queue”

**FIFO (first in, first out)** processes requests in arrival order. That may work for simple service tasks, yet **a Product Backlog is ordered by decisions on value, risk, goals, and context**. A bug losing learner study progress may need fixing long before an older UI suggestion.

“Logged” also does not equal “scheduled.” Submitters deserve visibility into where their request sits, while the team must retain the right to evaluate and select work fitting its capacity.

## 2. When multiple stakeholders propose work, where does conflict come from?

Suppose an online learning platform aims at the goal: **new learners can easily start and finish their first lesson**. In the same week, multiple requests arrive:

| Requester | Proposal | Rationale from Their View |
| --- | --- | --- |
| Sales | Build a course promo-code page | Wants to boost paid signups |
| Marketing | Add intro-page animations | Wants stronger campaign appeal |
| Learner support | Fix progress loss on flaky networks | Learners redo lessons and complain |
| Content team | Suggest starter lesson by skill level | New learners struggle choosing |
| Engineering | Harden login and session handling | Security risk or session bugs need fixing |
| Product manager | Track first-lesson start and completion rates | Lacks data pinpointing drop-off causes |

Never judge one side “right” and another “wrong” based on department name. Conflicts arise because each group optimizes a **local goal**. Product management's job is connecting proposals to the **Product Goal**, understanding user impact, checking evidence, risks, and opportunity cost to set a unified order.

**Opportunity cost** is the value delayed when choosing another item. Spending two weeks on intro-page animations may mean the progress-loss bug keeps hurting learners for those two weeks.

### Key rule: everyone gets an entry path, not everyone gets ordering authority

Make it easy for stakeholders to submit ideas along with problems and evidence, while keeping **authority over work ordering crystal clear**. The team should never have to guess whose request counts simply because of seniority or repeated pinging.

## 3. What are the Product Owner's and stakeholders' accountabilities?

In Scrum, the **Product Owner is one accountable person for maximizing product value and effective Product Backlog management**. Management includes developing and communicating the Product Goal, creating and clearly communicating Product Backlog Items, ordering them, and keeping the backlog transparent and understood. The Product Owner may delegate parts of the work yet **remains ultimately accountable**.

The Product Owner **does not need to know everything alone**. They listen to stakeholders, examine data, and partner with Developers to weigh risks, feasibility, and options. In Scrum, the organization must respect the Product Owner's decisions on Product Backlog content and order rather than overriding them via side channels.

| Role / Perspective | Contribution | What Must Stay Clear |
| --- | --- | --- |
| **Users & customers** | Pain points, actual behavior, usage feedback | Feedback needs verifying; solution wishes may mask root needs |
| **Business / marketing / ops stakeholders** | Goals, opportunities, constraints, delay consequences | Can propose and discuss trade-offs; do not unilaterally force order |
| **Product Owner** | Guards goals, weighs value, orders Product Backlog | Single accountable point in Scrum |
| **Developers** | Assess feasibility, dependencies, sizing, quality, technical design | Join refinement and propose options rather than blindly taking orders |
| **Testing, security, operations** | Risks, verification examples, incidents, compliance standards | Mandatory risks must enter decisions on time |
| **Scrum Master** | Helps Scrum Team and organization apply Scrum well, improves collaboration | Does not replace the Product Owner in ordering the Product Backlog |

### Who approves mandatory constraints?

Product prioritization never overrides domain authority in security, privacy, legal, or commercial policy. When a proposal risks violating a mandatory constraint, people with relevant expertise and authority must join the decision.

The cleanest practice is separating **product decisions** from **risk-control approvals**, avoiding two traps: the Product Owner bypassing rules, or trivial tweaks getting stuck in needless approval chains.

## 4. Designing a centralized intake flow from proposal to decision

An intake flow can be simple yet consistent:

~~~mermaid
flowchart TD
    A["Proposals from users / departments / engineering"] --> B["Shared intake point"]
    B --> C["Record problem, context, evidence"]
    C --> D{"Clear enough to understand & classify?"}
    D -->|Not yet| E["Ask more / observe / verify"]
    E --> D
    D -->|Yes| F["Assess goal, value, risk, cost"]
    F --> G{"Decision"}
    G -->|Pick to track & prioritize| H["Ordered Product Backlog"]
    G -->|Not suitable yet| I["Log reason & reply"]
    G -->|Need more learning| E
    H --> J["Refinement / selection / delivery"]
    J --> K["Verify outcome & adjust backlog"]
    K --> F
~~~

A **shared intake point** can be a form, a ticket tag, a synced support channel, or an idea board linked to the backlog. Users do not have to create Product Backlog Items directly in engineering's tracker. The vital principle is **losing no proposals and creating no parallel priority lists**.

### Minimum fields when receiving a proposal

| Field | Purpose | Example |
| --- | --- | --- |
| **Reference ID** | Trace and prevent duplicates | IDEA-024 |
| **Submitter / contact** | Follow up and share outcomes | Learner support team |
| **Problem & affected users** | Avoid confusing solutions with needs | Learners lose progress when connection drops |
| **Existing evidence** | Gauge confidence | Three support tickets, error logs, repro steps |
| **Impact if delayed** | Spot urgency and fallout | Learners redo lessons; risk losing trust |
| **Related goal** | Link to Product Goal | Reliable first-lesson completion |
| **Status & decision** | Show where proposal stands | Needs clarity / Added to backlog / Deferred |
| **Link to PBI / decision** | Preserve traceability without duplicating data | PBI-108, DEC-012 |

These fields are **suggestions**. Respect access limits when collecting info and avoid copying sensitive customer data from support tickets into broadly visible backlog boards.

### Handling duplicate requests and conflicting proposals

When multiple people report “progress not saving,” merge or link equivalent reports into **one root problem**, keeping counts and contexts to assess severity. Never build five near-identical stories just because five people wrote in.

When two proposals clash—say “auto-play next lesson video” vs. “never auto-play videos”—dig into **needs and context**: mobile users on limited data differ from desktop learners. You may test user preferences or segment needs rather than siding with the louder requester.

## 5. Separating ideas, verified problems, and committed work

A clear source must prevent **suggestions from silently turning into commitments**.

| Stage | Meaning | What the Team Can Tell the Submitter |
| --- | --- | --- |
| **Received** | Input recorded in system | “We logged your input with a tracking ID.” |
| **Investigating** | Problem or evidence unclear | “We are checking scenarios and impact.” |
| **Evaluated** | Reviewed against goals, value, risk, opportunity cost | “Helpful idea, though other issues currently take priority.” |
| **In Product Backlog** | Managed as product-improvement option with relative order | “Added to backlog; order may shift with new info.” |
| **Selected for execution** | Pulled by team under planning process | “In progress under current goal scope.” |
| **Delivered / verifying** | Results being measured or reviewed | “Software updated; watching real-world impact.” |
| **Not pursuing now** | Decided not to build or paused | “Reason is ...; can revisit if conditions change.” |

This is a **suggested status model**, not a standard Scrum workflow. In practice, an unvalidated idea can stay in intake before becoming a Product Backlog Item; maintain **links and traceability** between intake and backlog.

**Entering the Product Backlog is not a promise of a delivery date.** Expected timing should only be shared when backed by scope, capacity, dependencies, and uncertainty context.

## 6. Maintaining transparent ordering instead of calling everything “P0”

The Product Owner can weigh these dimensions when deciding:

1. **Value to users and Product Goal:** Which target outcome does this advance?
2. **Impact and risk:** Does it risk data loss, security breaches, billing errors, or core breakage?
3. **Time criticality:** Is there a hard deadline or fleeting opportunity window?
4. **Evidence and certainty:** Are there metrics and reproducible cases, or just guesses?
5. **Cost, size, and dependencies:** Can a small slice or cheap test run before major investment?
6. **Workflow health:** If started, which active items slow down or lose people?

No single scoring addition automatically gets the order right for every product. **Prioritizing is a trade-off decision** requiring explanation and updates as context changes.

### Example across one e-learning backlog

Suppose the team logs these items; all assessments are **illustrative assumptions**:

| ID | Item | Value / Risk | Evidence | Near-Term Choice |
| --- | --- | --- | --- | --- |
| PBI-101 | Fix progress loss after network drop | Direct impact on lesson completion; data-loss risk | Reproducible bug and support feedback | Investigate and address early |
| PBI-102 | Clarify “Start First Lesson” button | Tied to Product Goal; may cut drop-off | Observed learners missing lesson entry | Test prototype/small slice |
| PBI-103 | Add lesson-completion tracking event | Lets team verify outcomes instead of guessing | Currently missing telemetry | Ship early enough to measure changes |
| PBI-104 | Platform-wide AI course recommendations | Unverified opportunity; high cost and data needs | Just a proposal so far | Validate demand more cheaply first |
| PBI-105 | Advanced promo-code admin page | May drive revenue, unclear link to current Product Goal | Sales estimate, untested | Clarify further, weigh timing |
| PBI-106 | Fix learner profile access flaw | Potentially severe security risk | Technical finding needing severity check | Urgent evaluation with security contact |

**Do not infer final priority from row order in the table.** If PBI-106 confirms as severe, remediation can leapfrog feature work. If it is merely an unconfirmed alert, checking severity comes first. If PBI-101 destroys learner progress, it may outrank the promo page even if promo revenue looks tempting.

### Use scores as conversation tools, not replacements for judgment

Some teams use quantitative models like RICE (Reach, Impact, Confidence, Effort) or custom scoring. Their benefit is **exposing assumptions behind ordering**: affected reach, expected effect, confidence, and effort.

Yet scores carry limits:

- Guesses built on weak evidence create false precision.
- Critical security, legal, or operational constraints **must never be demoted just for low “reach” scores**.
- An item cannot start until prerequisite dependencies resolve.
- Scores calculated in different periods shouldn't be compared as equally reliable.

Therefore, record **decision rationale, key assumptions, and review triggers**. Scores aid discussion yet bear zero accountability for outcomes.

## 7. Refinement keeps the backlog clear and actionable

**Product Backlog refinement** is the continuous activity of clarifying and breaking down Product Backlog Items. It adds descriptions, acceptance conditions, order, sizing, and needed context. It is not a mandatory ceremony with a fixed timebox in the Scrum Guide.

Each refinement pass should help answer:

- What specific user or system problem exists?
- Which Product Goal or mandatory risk does the item tie to?
- What does the team know vs. still assume?
- Can it be split to deliver verifiable value earlier?
- Which business rules, data, technical dependencies, or edge cases need clarifying?
- Are acceptance criteria and verification methods ready?

### Example turning a proposal into a user story

Proposal from learner support:

> “Need a super prominent Save Progress button because learners lose lessons.”

Upon investigation, the team finds sessions **fail to save when connectivity drops**. The root problem is save reliability, not button size.

**Refined user story:**

> As a learner partway through a lesson, I want saved progress restored when returning, so that I don't have to redo completed parts.

**Illustrative acceptance criteria:**

1. Once the system confirms progress saved, reopening the lesson displays the recorded position.
2. If connection drops before saving succeeds, the UI never falsely displays “Saved.”
3. When connectivity returns, the system retries per agreed rules without overwriting newer progress with stale data.
4. Learners receive clear feedback while progress remains unsynced.

If multi-device or complex offline sync is involved, clarify conflict rules before committing to that capability. Technical tests prove save/restore mechanics, while learner feedback validates experience and value.

### Using INVEST to question story quality

| Letter | Refinement Question |
| --- | --- |
| **I – Independent** | Can the item be delivered and verified without unnecessary dependencies? |
| **N – Negotiable** | Is the goal clear with room left to negotiate implementation? |
| **V – Valuable** | Who gains value or lower risk, and toward which goal? |
| **E – Estimable** | Does the team understand enough to size usefully, or must uncertainty be tested first? |
| **S – Small** | Is the slice small enough to finish and get feedback in an appropriate period? |
| **T – Testable** | Are examples and evidence clear enough to judge pass/fail? |

INVEST is a **discussion guide for user stories**, not a rule forcing every Product Backlog Item into story format. A technical spike may output **evidence and a decision**, while a security item delivers risk-reduction value.

## 8. Connecting Product Backlog, Sprint Backlog, and active work

In Scrum, each artifact has a distinct purpose and commitment:

| Artifact | Commitment | Role |
| --- | --- | --- |
| **Product Backlog** | **Product Goal** | Long-term direction and work needed to improve the product |
| **Sprint Backlog** | **Sprint Goal** | Sprint objective, selected PBIs, and Developers' plan |
| **Increment** | **Definition of Done** | Product result meeting quality standards |

**Sprint Planning** uses the Product Backlog so the Scrum Team discusses why the Sprint is valuable, the Sprint Goal, what can be built, and how to create the Increment. Developers select Product Backlog Items through discussion with the Product Owner; Developers own the implementation plan in the Sprint Backlog.

### When a stakeholder sends a new request mid-Sprint

Never let a department push work into the Sprint Backlog just because it arrived. The team should:

1. Record and understand the problem, blast radius, and evidence.
2. Distinguish important requests from incidents or risks demanding immediate action.
3. Discuss with the Product Owner and Developers impacts on the Sprint Goal, capacity, and active work.
4. If fitting, update the Product Backlog and choose execution timing; if Sprint scope must change, Developers negotiate with the Product Owner while keeping the Sprint Goal safe.
5. Communicate changes transparently to stakeholders, including which work moves back.

In Scrum, **the Sprint Goal provides focus**, yet never forces the team to ignore severe incidents just because they weren't in the initial plan. When circumstances make the Sprint Goal obsolete, **only the Product Owner can cancel the Sprint**.

### Protecting active work from hidden side-requests

A classic trap: an engineer gets a direct chat message asking for a “quick favor” and builds it while the board still shows them working on another story. Days later, velocity looks slow when capacity actually went to unrecorded side work.

Apply a clear principle: **anything impacting delivery capability, priority, or capacity must be visible in the shared work source**. Quick questions or minor help can still happen under team norms, without letting substantial work become a “secret project.”

## 9. Kanban: one visible flow and explicit handling policies

Teams using Kanban do not require Sprints or a Scrum Sprint Backlog. They still need **a clear intake path**, **ordering or selection policies**, **WIP limits**, and **states reflecting actual work**.

Example flow:

~~~text
Proposals / Feedback
         ↓
Intake → Clarify → Ordered Selection → Ready
                                         ↓
                                   In Development
                                         ↓
                                   Review / Testing
                                         ↓
                                      Delivered
                                         ↓
                                  Observe & Learn
~~~

Some teams keep discovery and delivery on two separate boards for clarity, provided they **link items and handoff rules** so two opposing priority lists never form.

### Explicit policies of a workflow

| Decision Point | Sample Policy |
| --- | --- |
| **Intake to Clarify** | Includes problem summary, affected users, contact, and initial evidence |
| **Clarify to Ready** | Value, main acceptance criteria, and major dependencies identified |
| **Start execution** | Pick item matching priority and available WIP capacity |
| **Blocked** | Flag cause, who can unblock, and review date |
| **Done** | Meets agreed quality standards and delivery conditions |
| **Post-delivery** | Path exists to gather feedback and update decisions if needed |

These policies are **examples to tailor**. “Ready” is not a mandatory Scrum artifact; never turn it into a sluggish approval gate when items can be clarified swiftly through direct collaboration.

### WIP limits make prioritization stick

If a team opens ten items simultaneously while testing capacity only handles two, work piles up waiting before reaching users. **Limiting work in progress (WIP)**, helping finish near-done work, and clearing bottlenecks keep flow smooth.

Even a beautifully ordered backlog fails if people drop active work to chase every new request. WIP rules expose **the cost of cutting in line** and prompt explicit trade-off agreements.

## 10. Handling urgent requests transparently

Not everything can wait for routine refinement. Examples like learner data loss, widespread login outages, or confirmed security flaws may demand urgent response mechanisms.

### Separate “called urgent” from “urgently impactful”

| Situation | Appropriate Perspective |
| --- | --- |
| “Exec needs a demo tomorrow afternoon” | Time-constrained; evaluate scope and deferred work |
| “Learners are losing progress unrecoverably” | Risks data/business harm; verify and act early |
| “Competitor just launched feature X” | Market signal; evaluate value and evidence |
| “Flaw exposes other learners' data” | Critical security risk; trigger incident process and proper authority |
| “New idea brought up repeatedly” | Request frequency is data, not automatic proof of value or urgency |

### Suggested urgent flow

1. **Intake and verify impact.** Who is affected? What evidence exists? Is safety, data, or service availability threatened?
2. **Engage the incident owner.** Use proper incident workflows; don't wait for scheduled backlog meetings when immediate containment is needed.
3. **Expose shifted work and capacity.** Log the incident or PBI in the shared system linked to incident logs; show which items slip.
4. **Fix and verify.** Meet appropriate quality and monitoring checks before calling it resolved.
5. **Post-incident learning.** Document root cause, prevention steps, follow-up backlog items, and revised priorities.

In Scrum, Product Owner and Developers accountabilities plus organizational risk rules still apply. Not every immediate fix needs the Product Owner typing a ticket before protecting the system; yet **the work and plan impacts must be recorded transparently** as soon as possible.

### Be transparent about “not doing” decisions too

A request may be sensible yet not worth current investment. A good reply states:

> “Your AI course-recommendation idea has been logged. Right now the team is prioritizing the progress-loss bug and tracking first-lesson completion because both link directly to our Product Goal. We kept the link to your proposal to revisit once stronger demand evidence arrives.”

This is an **illustrative response**, not a deadline promise. It helps the submitter understand the call and contribute stronger evidence later.

## 11. When multiple teams develop one product

In Scrum, if multiple Scrum Teams work on **one product**, they share **one Product Goal, one Product Backlog, and one Product Owner**. Creating separate independent backlogs per team with clashing priorities drives local optimization at the expense of whole-product outcomes.

Different teams can still organize their own boards, Sprint plans, and engineering tactics. What matters is:

- Seeing the **same product goal** and overall priority order.
- Spotting **cross-team dependencies** before promising dates or slicing work.
- Aligning on **Increment quality definitions** per organizational and product requirements.
- Knowing who decides when priority or scope conflicts arise.
- Avoiding two teams building the same PBI or dropping it because each assumes the other owns it.

If an organization has multiple independent products, **each product can have its own backlog**, as long as product boundaries and decision authority stay clear. “A single source of work” applies **at the appropriate product/team scope**, not dumping an entire company into one giant backlog file.

## 12. Measuring transparency and effectiveness of priority flow

Evaluate via **decision quality, time to feedback, and user outcomes**, not ticket creation counts.

| Metric / Signal | Question It Helps Answer | Limitation |
| --- | --- | --- |
| **Time from intake to decision** | Are proposals forgotten or waiting too long? | Fast calls without evidence can still be wrong |
| **Duplicates / unclear ownership count** | Is the work source synced with clear accountability? | Fewer duplicates could mean users stopped bothering to give feedback |
| **WIP and blocked items** | Is the team opening too much or stuck at one stage? | Low WIP doesn't prove high value |
| **Cycle time** | How long from starting work until agreed completion? | Shrinking it by skipping tests isn't improvement |
| **Lead time** | How long from defined intake point to delivery? | Must agree on start marker, as it may include backlog wait |
| **Interruption rate and impact** | How severely does urgent work disrupt active work? | Not all urgent work is wrong; inspect real impact |
| **Time to feedback / learning** | How fast do we get evidence to adjust product calls? | Releasing builds doesn't prove enough learning happened |
| **Outcomes and guardrails** | Do users reach goals better without rising bugs or risk? | Design contextual measurement; avoid hasty causation |

### Example spotting bottlenecks with data

Suppose a team measures completed items and observes a typical timing breakdown:

| Step | Illustrative Time |
| --- | ---: |
| Waiting for clarity after prioritization | 3 days |
| Development | 2 days |
| Waiting for review and testing | 4 days |
| Deployment | 1 day |
| **Sequential total** | **10 days** |

Telling Developers to code 20% faster saves at best **0.4 days** on the 2-day coding step, while 7 days sit in waiting queues. Higher-leverage improvements are **clarifying items earlier, limiting WIP, supporting reviews, and automating appropriate checks**, then watching trends across many items.

These figures are purely arithmetic illustrations; real data involves overlapping stages, weekends, defects, and high variance. Measure with stable definitions, inspect distributions, and watch quality impacts.

## 13. Anti-patterns to avoid

| Anti-pattern | Consequence | Improvement |
| --- | --- | --- |
| Every department runs its own “priority #1” backlog | Developers get conflicting orders | Create one authoritative ordering source per product |
| Every idea automatically becomes committed work | Bloated backlog, misaligned expectations | Separate intake, evaluation, prioritization, and commitment |
| Prioritizing by requester title | Ignores evidence and Product Goal | Make criteria, decision authority, and trade-offs explicit |
| PO becomes a bottleneck for every tiny question | Work stalls waiting for shareable info | Empower appropriate clarification while PO keeps Product Backlog accountability |
| Never logging why requests were deferred or declined | Submitters re-send repeatedly; trust erodes | Record decisions and review triggers |
| Merging duplicates into one overly generic line | Loses user segment and impact data | Link reports, keep evidence and context |
| Backlog filled with isolated technical tasks | User value flow disappears | Tie tasks to goal-aligned slices/PBIs |
| Every item is P0 | Zero real ordering; team overcommits | Assess impact, urgency, opportunity cost |
| Letting scores make every decision | False precision, misses mandatory risks | Use scores for dialogue; log exceptions and rationale |
| Injecting tasks via private messages | Kills predictability, work vanishes off boards | Sync capacity-affecting work into shared source |
| Closing tickets as soon as coding ends | Users see no value, bugs go uncaught | Separate DoD completion, delivery, and outcome measurement |
| Never updating backlog after learning | Team follows stale plan despite changed evidence | Run feedback loops and update decisions |
| “Single source” = one massive file holding everything | Hard to search, leaks sensitive info, slows teamwork | Keep one authoritative record linked to specialized sources |

## 14. Practice exercise: handling six proposals for one product

**Context:** An e-learning platform team has the Product Goal: “New learners can reliably start and complete their first lesson within week one.” Capacity is finite and short-term selections are approaching.

### Task 1 — Classify inputs

Proposals:

1. **Learner support:** Reports of progress loss over mobile networks.
2. **Marketing:** Wants homepage animations before next month's campaign.
3. **Content team:** Wants new users guided to the right first lesson.
4. **Security:** Alert about learner profile access permissions needing verification.
5. **Sales:** Wants customer-segment promo codes.
6. **Product analytics:** Wants tracking events for first-lesson completion.

For each proposal, note:

- **Who is affected** and the root problem to solve?
- Is this **existing evidence**, an **assumption**, or a **solution suggestion**?
- Any **mandatory risk** or real deadline?
- Does it contribute directly, indirectly, or unclearly to the Product Goal?
- **Who to consult** and what is the **smallest verification step**?

### Task 2 — Build a transparent decision table

Initial example record:

| Proposal | Evidence-Based Next Step | Rationale |
| --- | --- | --- |
| Progress loss | Reproduce bug, gauge impact, handle by severity | Risks losing learner study progress |
| Homepage animations | Record campaign goal and expected evidence | Unproven impact on lesson completion |
| First-lesson suggestion | Interview/observe new learners; test small slice | Fits Product Goal yet solution needs validation |
| Access permission alert | Urgent check under security process; mitigate if confirmed | Data risk can outrank feature priorities |
| Promo codes | Assess revenue impact, timing, opportunity cost | Valid for another goal, must weigh against current goal |
| Completion tracking event | Define “complete,” implement reliable tracking | Lets team observe whether changes create outcomes |

These are **action suggestions**, not a fixed final ranking. If the security alert confirms severe, handle under proper authority. If progress loss affects only a retired legacy version, priority may drop.

### Task 3 — Write two clear Product Backlog Items

**PBI A — Progress recovery:**

> As a learner partway through a lesson, I want to resume from my last successfully saved progress when returning, so that I don't have to redo work.

**Acceptance example:** When the system confirms progress saved at checkpoint A, reloading displays checkpoint A; when saving fails due to network loss, the UI never falsely shows saved.

**PBI B — Start first lesson:**

> As a new learner, I want a clear path to an appropriate starter lesson right after signing up, so that I don't have to search the whole catalog.

**Acceptance example:** For learners in the agreed onboarding segment, the post-signup page displays the starter lesson; if personalization data is missing, it shows a default choice agreed by the Product Owner and content experts.

Discuss **INVEST** for both stories: which dependencies remain, is the solution negotiable, is it verifiable, and is the first slice small enough?

### Task 4 — Rehearse an interruption request

Mid-Sprint, the head of sales messages:

> “We need the promo-code page today. Have a developer pause progress-saving work and build it first.”

Write the team's reply covering:

1. Acknowledge the need and clarify consequences of not doing it today.
2. Route the request through the **priority owner** instead of hidden work assignment.
3. State the current Sprint Goal and impact of changing scope.
4. Discuss proper handling with the Product Owner and Developers.
5. Record the decision, displaced work, and review point.

**Sample reply:**

> “We logged the promo-code request and need its goal, real deadline, and deferral impact. Right now the Sprint focuses on letting learners resume from saved progress. The Product Owner will evaluate this with Developers to determine feasible scope and trade-offs; we'll update the shared item so everyone can track the outcome.”

### Task 5 — Select tracking metrics

Propose at least three metrics, including:

- One **intake transparency** metric (e.g., time from intake to decision).
- One **workflow** metric (e.g., cycle time or blocked time).
- One **product value** metric (e.g., seven-day first-lesson completion rate paired with progress-save error rate).

Explain sample definitions and how to avoid misinterpreting each metric. Never treat “closed 50 tickets” as standalone proof the product improved.

## 15. Checklist for running a shared work source

Before closing a backlog review or planning session, check:

- [ ] One **authoritative record** of work and order exists at product scope.
- [ ] Submission channels have a **clear intake point and traceable links**.
- [ ] Proposals stay clearly distinct from **prioritized or selected work**.
- [ ] The Product Goal or equivalent target explains choices.
- [ ] Ordering accountability and relevant approval authorities are clear.
- [ ] Duplicates are linked without losing impact evidence.
- [ ] Upcoming items clearly state value, risks, dependencies, and acceptance criteria.
- [ ] Technical, quality, and security work are visible when needed.
- [ ] Active work, blocked items, and interruptions show transparent status.
- [ ] Submitters receive **decisions and rationale**, including when deferred.
- [ ] Delivered outcomes are verified and feedback returns to the backlog.

This checklist is a self-review aid. Scale or tailor it to team size while preserving the ability to answer **“who is deciding what, on what basis, and what comes next?”**

## 16. Review questions

1. Does “a single source of work” mean every project detail must sit in one file? Why or why not?
2. In Scrum, what is the role of the Product Backlog and who is accountable for managing it effectively?
3. Why shouldn't whoever submits a request automatically dictate work order?
4. What separates a logged intake request, an ordered Product Backlog Item, and Sprint-selected work?
5. If three departments submit three requests all labeled “urgent,” what evidence and criteria help evaluate them?
6. Why might fixing a data-loss bug outrank a new UI feature even if fewer people notice the visual change?
7. How do you consolidate duplicate reports without losing impact magnitude?
8. If a stakeholder asks to swap work mid-Sprint, how do Product Owner and Developers exercise their accountabilities?
9. In Kanban, how do WIP limits and transition policies preserve clarity?
10. When multiple Scrum Teams build one product, what must be shared?
11. Why can't formula-computed priority scores replace every human decision?
12. Which metrics show backlog clarity is improving **learning and value**, not just ticket-closing counts?

**Key takeaway:** When many stakeholders propose work, Agile needs **a clear intake path and one authoritative work source to see, order, and adapt decisions**. In Scrum, the Product Backlog provides transparency for the Scrum Team's work and the Product Owner is accountable for effective management. Strong collaboration does not mean accepting every request; it means **listening broadly, evaluating by value and evidence, surfacing opportunity costs, protecting workflow, and feeding decisions back to stakeholders**. As real usage updates understanding, the backlog adapts too so the team keeps moving toward product value.
