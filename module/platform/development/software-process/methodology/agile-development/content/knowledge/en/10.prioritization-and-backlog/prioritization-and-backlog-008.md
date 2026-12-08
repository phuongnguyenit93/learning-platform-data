# Prioritization and Backlog: Controlling Aged Items, Duplicates, and Unplanned Work

A Product Backlog can grow very quickly: customers submit feature requests, operations reports bugs, engineering proposes tech debt reduction, and managers forward requests from various channels. Without regular clarification and decision-making, the list becomes cluttered with outdated items, multiple cards describing the same issue, and even work already done that never appeared on the board. When that happens, teams struggle to determine **what truly matters, why it must be done, and how reliably they can deliver the product**.

In the **AGILE_DEVELOPMENT** module, Agile aims for adaptive software development through early feedback, incremental value delivery, and continuous improvement. **Managing aged items, duplicates, and unplanned work** is an essential capability for maintaining backlog transparency and priority clarity. User stories articulate the user, need, and benefit; Scrum enables inspection and adaptation around Product Goals and Sprint Goals; Kanban clarifies workflow and WIP limits; XP engineering practices preserve quality when responding to new changes.

The goal is not keeping the backlog “clean” by closing lots of cards or forcing every idea into code. The goal is maintaining **one trustworthy place for priority decisions**, preserving useful context, preventing duplicated effort, and handling urgent shifts without hiding their impact on current commitments.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish requests that are **aged**, **obsolete**, **intentionally deferred**, **duplicated**, **related but distinct in scope**, and **untracked/unplanned work**.
2. Propose an intake, screening, need-validation, linking, and decision workflow that avoids losing valuable feedback.
3. Apply clear criteria to keep, split, merge, close, or schedule reviews for aged requests.
4. Handle urgent requests, emergent interruptions, and mandatory technical work via transparent policies.
5. Apply prioritization principles grounded in **value, cost of delay, risk, effort, and evidence certainty**.
6. Track metrics reflecting backlog health and unplanned-work impact while avoiding vanity metric gaming.
7. Facilitate a practical refinement/triage session in a realistic product setting.

## 2. Separating problems often lumped together as “backlog clutter”

Not every old card is useless, not every two similarly named cards are duplicates, and not every mid-Sprint request must be rejected.

| Situation | Symptoms | Questions to Check | Usually Appropriate Action |
| --- | --- | --- | --- |
| **Aged item** | Created long ago or unreviewed across many cycles | Are the need, requester, and context still valid? | Re-verify, keep, or close with rationale |
| **Obsolete request** | Need disappeared, solution superseded, regulation changed | Would it still create value if built today? | Close/remove from active priority list, keep history |
| **Intentionally deferred** | Valuable, yet less urgent than other work | What event or signal triggers a re-evaluation? | Record re-evaluation condition; avoid baseless delivery dates |
| **Duplicate** | Multiple requests describe the same problem or behavior, same user group, and nearly identical acceptance conditions | Can one outcome satisfy all of these requests? | Pick a canonical item and link sources |
| **Related, not duplicate** | Same area yet different users, permissions, or scenarios | Are there distinct acceptance criteria or benefits? | Keep separate or group under a parent item without deleting distinctions |
| **Untracked / unplanned work** | Requested or done via chat, calls, incidents, helping peers without appearing on main workflow | Who is doing it, and how does it affect goals and capacity? | Log proportionately, classify, coordinate, and review |
| **True urgent issue** | Production incident, security flaw, constraint with immediate fallout if delayed | What is the impact, time boundary, and response plan? | Trigger urgent policy, clarify displaced work, assess fallout |
| **Necessary technical debt** | Accumulated risk or change cost hurting quality or delivery flow | What is being impacted, and how much is enough? | State goal, completion criteria, and prioritize alongside product work |

A **status label** in a tool is not enough to identify the nature of a request. For example, a card marked “Blocked” might be waiting on a business expert, a technical dependency, or a priority decision. Each case calls for a different action.

### 2.1. “Old” is a cue to ask, not an excuse to auto-delete

A six-month-old request may still matter if tied to compliance or core user behavior. Conversely, a request submitted yesterday may already be obsolete because the product just changed. **Item age** only tells you to re-check relevance.

### 2.2. Duplicate feedback differs from duplicate work

Two customers both reporting “can't see order status” may be **two independent feedback signals for the same problem**. The team may only need one backlog item to implement, yet should preserve both sources to see prevalence and usage contexts.

By contrast, “learner views their own registration status” and “coordinator views all pending registrations” share status data yet have **different roles, permissions, and benefits**. Blindly merging them loses essential requirements.

## 3. Why aged clutter and untracked work erode adaptability

When a backlog is neglected, teams face predictable consequences:

- **Lost priority signal:** zero-value items sit mixed among critical bugs, obscuring where to invest.
- **Unfounded planning:** items get picked because “they've sat here forever” without clarifying user, benefit, or verification.
- **Duplicated implementation:** two engineers build two fixes for one problem because feedback lived in separate places.
- **Rising WIP and wait times:** work keeps entering via chat messages without explicitly dropping or delaying anything else.
- **Eroding trust:** requesters don't know whether proposals were reviewed or vanished; builders don't see why priorities whip around.
- **Hidden quality debt:** bug fixes, incidents, and ad-hoc support stay off metrics, distorting Sprint capacity or throughput data.

Example: a team plans five stories for a week yet spends three days handling urgent bugs and off-board help requests. Simply reporting “missed plan because the team moved slowly” misses a systemic cause. Emergent work and adjustment decisions must be visible.

## 4. Establishing a reliable intake point and decision trail

A **single source of truth** here means every request needing prioritization **can be traced to and linked with one shared decision record**. It does not require all feedback to arrive through a single app. Teams can still receive input from emails, usability sessions, customer meetings, support desks, or chat.

### 4.1. Reference triage flow

~~~mermaid
flowchart TD
    A[Receive requests across channels] --> B[Log source, problem, and impact]
    B --> C{Incident requiring immediate action?}
    C -->|Yes| D[Trigger urgent policy & record decision]
    C -->|No| E[Classify and search related items]
    D --> H[Track urgent work on board]
    E --> F{Duplicate of same outcome?}
    F -->|Yes| G[Link to canonical item, preserve feedback]
    F -->|No| I[Verify need and benefit]
    I --> J{Still valuable and clear enough?}
    J -->|Unclear| K[Request clarification or set review point]
    J -->|Yes| L[Compare priority, split if needed]
    J -->|No| M[Close with reason & reopen path]
    L --> N[Select into execution flow within capacity]
    H --> O[Verify outcome, log feedback]
    N --> O
    G --> O
    O --> P[Update decisions and backlog]
~~~

This is an **illustrative workflow**, not a fixed Scrum mandate. Teams can use fewer states as long as **who decided, what was decided, why, and when to re-check** remain clear.

### 4.2. Minimum information for a request

| Field | Purpose | Example |
| --- | --- | --- |
| Stable ID or link | Trace, link feedback, avoid creating duplicate cards | WS-142 |
| User / problem | Understand need rather than just feature name | Learners cannot tell received vs. confirmed registration apart |
| Desired outcome | Evaluate value and verification method | Reduce status-inquiry tickets |
| Source and timestamp | Trace context, respect feedback | Usability session day X, learner group Y |
| Impact and urgency | Distinguish opportunities from incidents | Multiple inquiries, no data loss yet |
| Decision status | Know whether to build, clarify, defer, close, or link | Needs clarification |
| Decision owner | Prevent requests from being forgotten | Product Owner / assigned delegate |
| Related links | Spot duplicates, dependencies, history | WS-121, support ticket #87 |
| Review trigger | Prevent deferred cards lingering forever | After 2 pilot cohorts or if demand rises |

Collect customer contact details strictly according to permissions and necessity; do not copy sensitive personal data across multiple cards for search convenience.

### 4.3. Decision roles

In **Scrum**, the **Product Owner** is accountable for maximizing product value and effective Product Backlog management. Refinement tasks may be shared, yet priority accountability never vanishes. **Developers** own the Sprint Backlog and how work is performed toward the Sprint Goal. The **Scrum Master** supports effective understanding and execution of Scrum and helps surface impediments.

Outside Scrum, the team must clarify who holds **prioritization authority** in its operating model. A bug reporter or manager sending a message does not automatically hold authority to cut active work in line. True emergencies require a clear response policy so authority isn't debated mid-crisis.

## 5. Controlling aged items by re-validating value

### 5.1. Schedule reviews by risk, not magic day counts

Teams can inspect long-untouched or unconfirmed items during regular refinement. Base cadence on reality: fast-changing product areas need more frequent checks than long-term infrastructure.

**Example starter policy:** every two weeks, review items slated for the next two cycles; monthly, sample waiting items last verified over 60 days ago. These thresholds are **self-set starting experiments**, not mandatory Agile rules.

Two useful timestamps:
- **Created date:** when the request first appeared.
- **Last value-validation date:** last time evidence confirmed the need still exists and conditions haven't changed.

Editing punctuation on a card yesterday **does not mean** its value was verified yesterday. Relying solely on technical “last updated” timestamps lets long-obsolete requests slip by.

### 5.2. Five questions to process an aged backlog item

1. **Do users still face this problem?** What recent feedback confirms it?
2. **Has the desired outcome changed?** Did a new process already solve most of it?
3. **What are current urgency and impact?** Any safety, contractual, quality, or operational risks?
4. **Does another item already handle or plan to handle the same outcome?** If so, link instead of building twice.
5. **If not doing it now, what condition triggers revisiting and who decides?**

### 5.3. Valid decisions

| Decision | When Used | Minimum Record |
| --- | --- | --- |
| **Keep and clarify** | Still valuable yet lacks examples/context | Open questions, people to consult, review milestone |
| **Keep, re-prioritize** | Value verified, compare against current backlog | Rationale for order shift, impact on other items |
| **Split** | Request too broad, bundles multiple behaviors, hard to test | Resulting slices and link to parent |
| **Conditionally defer** | Valuable yet not needed now | Activation trigger, watcher, review point |
| **Link to canonical item** | Same problem/behavior already logged | Canonical ID, feedback source, details to preserve |
| **Close as no longer relevant** | Problem vanished, zero value left, superseded | Rationale, evidence, how to reopen if things shift |
| **Close as resolved** | An existing feature or fix already met the need | Link to delivered item and verification note |

Do not permanently purge closed requests that hold useful context and feedback. They can be **hidden from the active priority list** while retaining history per organizational data retention policies.

### 5.4. Closing old requests responsibly

Example response:

> “Your earlier request for weekly registration count reports was recorded. After reviewing with coordinators, this need currently sits below higher-value priorities. We are keeping the context archived and will revisit if recurring reporting demand is confirmed. Feel free to add new scenarios to the saved record.”

If company policy requires confirming with the requester before closing, follow it. Avoid hollow promises like “definitely next quarter” without real capacity or priority commitment.

## 6. Spotting and handling duplicates without losing customer signal

### 6.1. Classifying degrees of similarity

| Type | Example | How to Handle |
| --- | --- | --- |
| **Exact duplicate** | Two cards with identical user, behavior, conditions, and defect | Keep one to build; close duplicate with two-way links |
| **Same problem, different wording** | “Can't see registration” and “don't know if I got in” both stem from unclear status | Verify root cause; consolidate around one problem if identical |
| **Same topic, different users** | Learner checks own registration; coordinator views all pending requests | Keep separate or group under parent to protect permissions & distinct needs |
| **Subset scope** | “Manage registrations” and “let learners cancel before deadline” | Link parent–child; avoid counting both as separate value deliveries |
| **Technical dependency** | “Prevent double registration” needs data constraint logic | Link dependency; merge only if the combined slice stays small enough |
| **Different solutions for one need** | “Add SMS” vs. “add confirmation email” so users know results | Clarify underlying need and constraints; compare options before dual commitments |

Searching by keywords, system components, roles, and behaviors is a starting point. **Identical titles do not prove duplication**; different titles do not prove distinct goals.

### 6.2. Selecting a canonical item

A straightforward handling sequence:

1. Pick the item stating the **problem, user, and desired outcome** clearest as the canonical item—not necessarily the lowest ticket ID.
2. Link duplicate requests to the canonical item, noting sources, timestamps, report count, and variant contexts.
3. Migrate missing acceptance criteria or critical constraints onto the canonical item.
4. Mark duplicates as **linked/closed as duplicate**, logging the decision so submitters can still trace it.
5. Once the canonical item finishes, verify whether the scenarios from linked sources were genuinely satisfied.
6. If a linked source later reveals an unaddressed distinct need, open a linked follow-up item rather than assuming it is done.

Never merge personal user data or wipe original tickets without checking access rights and retention rules. **Consolidating work** does not mean dumping private data into one shared bucket.

### 6.3. Avoid prioritizing by raw vote count

An issue reported by five people may deserve attention over one reported once, yet:
- Five reports may stem from one vocal subgroup.
- A rare bug causing data loss must be prioritized by risk.
- Quiet users or those lacking feedback channels may suffer the same issue silently.

Hence, duplicate count is **one demand signal**, not an ordering formula. Combine frequency with impact, severity, business opportunity, and user evidence.

### 6.4. Example consolidating registration-status requests

Suppose the backlog holds:
- **WS-101:** “Send email right after registration.”
- **WS-128:** “Learners ask whether their seat is reserved.”
- **WS-149:** “Submission page must clearly show pending approval.”
- **WS-152:** “Coordinators need a waitlist view to approve.”

WS-128 and WS-149 may both point to **learners not understanding status after submitting**. WS-101 is a **proposed solution** for the same issue that requires checking whether email actually fixes it. WS-152 is an **operational need for a different role** and likely stays separate. Ask learners and coordinators before finalizing links.

## 7. Unplanned work: turning hidden costs into decision data

Unplanned work enters teams via:
- Direct messages asking for a “quick 5-minute fix.”
- Management requesting an extra report mid-Sprint.
- Production defects, security alerts, or integration failures.
- Customer support, business questions, or unblocking another team.
- Important engineering tasks done by the team without putting them on the board.
- Repeated ad-hoc meetings, manual checks, or operational chores.

Not every brief chat needs a full ticket. The goal is **capturing work that meaningfully affects capacity, priorities, quality, or predictability**. Teams can agree on a practical threshold—such as work taking over 30 minutes, affecting the Sprint Goal, blocking other work, or requiring cross-person tracking. Such thresholds are team experiments, not universal rules.

### 7.1. Mechanism for handling an interruption

~~~mermaid
flowchart TD
    A[New request arrives mid-cycle] --> B{Severe risk needing immediate action?}
    B -->|Yes| C[Trigger incident response, assign coordinator]
    B -->|No| D[Route to intake and evaluate]
    D --> E{Worth changing current priority?}
    E -->|No| F[Log in backlog, reply with review timing]
    E -->|Yes| G[Consult decision authority and delivery team]
    G --> H[Agree what stops, shrinks, or defers]
    C --> I[Show urgent work and impact on board]
    H --> I
    I --> J[Execute, verify, update outcomes]
    J --> K[Review disruption and improve policies]
~~~

Distinguish three decision paths:

**Normal:** add to backlog, clarify user and benefit, compare priority at next refinement.

**Time-sensitive yet non-incident:** e.g., a newly confirmed launch requiring priority changes. Authorized owner and team adjust scope, recording displaced items and feedback timing.

**Urgent incident:** data loss, outage in core flows, or active security threat hurting users. Trigger proper incident response and log the decision; never wait for a scheduled backlog meeting while damage continues.

### 7.2. Define “urgent” by impact, not requester

A policy might weigh:
- **Blast radius:** how many users or critical workflows are affected?
- **Ongoing harm:** actively happening and worsening, or merely hypothetical?
- **Immovable deadline:** legal, safety, or real external dependencies?
- **Mitigation options:** can service be temporarily restored or impact contained?
- **Cost of delay:** what happens if delayed a day or a week?

Avoid treating “an executive just pinged” or “a big customer asked” as automatic top-severity incidents. Those requests may matter, yet still require impact checks and trade-offs against active work.

### 7.3. Impact on Scrum Sprints

In Scrum, the **Sprint Goal** provides shared direction. The **Sprint Backlog** is the plan owned by Developers and updated as more is learned. When new requests arise, the Product Owner and Developers can negotiate scope **without losing the Sprint Goal**. Never unilaterally pile on extra tasks while demanding original commitments stay unchanged.

If circumstances shift so fundamentally that the Sprint Goal becomes obsolete, the **Product Owner has the authority to cancel the Sprint** in Scrum. That differs sharply from frequently aborting Sprints for every new idea; weigh real context and impact on active work.

In practice, teams should log:
- The emergent request and urgency rationale.
- Which item was deferred, trimmed, or reassigned.
- Impact on the Sprint Goal and team adjustments.
- Resolution outcome, testing, and user feedback.
- Lessons for capacity forecasting and intake policies.

### 7.4. Impact on Kanban

Kanban exposes work via boards and **WIP limits**. Teams can define an expedite **class of service** with strict conditions, yet if every request gets tagged expedite, standard queues starve.

Example trial policy:
- At most **one expedite item at a time**, unless major incident procedures escalate.
- Every expedite item requires rationale, decision owner, scope limits, and a review point.
- If WIP is full, finish, unblock, or explicitly pause lower-priority work before pulling more.
- After incidents or cycles, inspect expedite impact on cycle time, throughput, quality, and delayed items.

A limit of one item is an **illustrative starter rule**, not a mandatory Kanban quota. Tune by observing real flow.

## 8. Re-prioritizing the backlog by value and risk

An ordered backlog forces **choices**. Marking every item “high” is not prioritization.

### 8.1. Key factors

| Factor | Question | Example |
| --- | --- | --- |
| **User value** | Who benefits, how big is the gain, what evidence exists? | Fewer learners confused over status |
| **Risk or severity** | If skipped, could data loss, privacy breaches, or business errors occur? | Overbooking past seat capacity |
| **Cost of delay** | What is lost by waiting another period? | Feature needed before an announced workshop |
| **Certainty** | How verified are the need and solution? | Multiple feedback sources and usability observations |
| **Effort, dependencies, capacity** | Can smaller value ship first; which people/prerequisites are needed? | Split status display from advanced reports |
| **Impact on current goals** | Does it serve the Product Goal / Sprint Goal? | Finish core registration flow before secondary extras |

Teams may reference **MoSCoW**, **RICE**, or **WSJF** to aid discussion. These are **decision-support aids**, not substitutes for the Product Owner, user feedback, or risk evaluation.

**WSJF (Weighted Shortest Job First)** compares estimated cost of delay against job size where appropriate; relative scores mean little unless rating rules are agreed. When a bug causes a severe incident, never let score numbers with missing data delay needed action.

### 8.2. Explained comparison example

Suppose the workshop product has four non-urgent items:

| Item | Value Signal | Risk if Waiting | Rough Scope | Recommendation |
| --- | --- | --- | --- | --- |
| Clarify registration status notice | Observed repeated learner status inquiries | Poor UX, rising support load | Small | Prioritize early validation |
| Search workshops by date | Some users scroll long lists | Harder to find matching sessions | Medium | Evaluate after confirmation slice |
| Organizer advanced reports | No clear usage demand yet | Unproven opportunity cost | Large | Ask for business examples, safe to defer |
| Add homepage visual templates | Mostly internal ideas | Low currently | Medium | Do not prioritize yet |

If a bug appears confirming bookings past capacity, priority shifts immediately due to business risk. That is justified adaptation, not “undisciplined” backlog churn.

### 8.3. Trade-off conversation rule

When new work demands immediate attention, the priority owner should answer: **“What moves up, what moves down, why, who is impacted, and what evidence would reverse this call?”**

Without explicit trade-offs, teams fall into **adding tasks without subtracting capacity**. That drives stress, higher WIP, and quality erosion even while dashboards pretend the original plan still holds.

## 9. End-to-end scenario: cleaning a workshop registration backlog

A four-person team is building workshop registration. The product goal is helping learners pick available sessions, submit requests, and understand status without manual back-and-forth.

### 9.1. Initial list

| ID | Initial Content | Hypothetical Source / Timing | Signal to Check |
| --- | --- | --- | --- |
| WS-011 | Send email right after registration | Internal idea 5 months ago | Old solution, unclear user need |
| WS-034 | Learners don't know if confirmed | Interviews 3 weeks ago | Real problem needing clarification |
| WS-041 | Display clear “pending confirmation” line | Learner usability test last week | Likely same problem as WS-034 |
| WS-052 | Revenue report by instructor | Request 7 months ago | Context, user, and benefit need re-verifying |
| WS-063 | Export attendance roster | Coordinator asked 2 weeks ago | Distinct operational need |
| WS-078 | Auto-add users to waitlist when full | Suggestion after pilot | Business rules unknown |
| WS-081 | Prevent two users claiming the last seat | Bug reproduced in testing | Data risk, needs priority |
| WS-093 | Change register button color | Private message yesterday | Solution lacking user evidence |

This is **illustrative triage data**, not a live product backlog.

### 9.2. Classification and recommended actions

**WS-034, WS-041, and WS-011:** all three revolve around **learners misunderstanding post-submit status**. Pick WS-034 as the canonical need item, link WS-041 as a UI proposal, and link WS-011 as a notification option to verify. Do not build both email and inline notice automatically if tests show one suffices.

**WS-052:** aged, lacking recent evidence. Ask finance/organizers whether a real use case still exists. If covered in another system, close as obsolete. If true reconciliation obligation exists, keep and note risks.

**WS-063:** likely an independent coordinator need; do not merge into learner stories simply because both touch workshop data.

**WS-078:** must clarify waitlist eligibility, priority order, and open-seat promotion rules. If unconfirmed, record questions and conditionally defer.

**WS-081:** inspect early because it risks false confirmations. Verify capacity rules, test concurrent requests, and protect data integrity.

**WS-093:** lacks grounds for immediate action. Ask the sender about the actual problem (can't find button, confused status, mobile UX?) and link to a problem-focused item if valid.

### 9.3. Unplanned work arrives

Mid-Sprint, three inputs surface:

1. **Incident:** in production, the system allowed two bookings for the final seat in a real session.
2. **Manager request:** build a slide-ready revenue chart before tomorrow's meeting, unclear if within product team scope.
3. **Peer help:** someone needs ~1 hour of help fixing a test environment setup.

Reasonable responses:
- For the incident, trigger severity response, protect users/data, coordinate with owners, and log the work item plus impact on current goals. Fix must include concurrency tests and proper environment verification.
- For the chart request, clarify decision-maker, goal, real deadline, and displaced work. Unless justified above current priorities, place in backlog or route to the right team.
- For test environment help, assist under team collaboration norms; if it seriously hits capacity or recurs, log time/causes and consider improving docs or automation.

There is no reason to dump all three into the same “urgent” bucket. Reaction depends on consequences and decision authority.

### 9.4. Post-triage decisions

A decision table could look like:

| Item | Triage Outcome | Rationale |
| --- | --- | --- |
| WS-081 | Prioritize via incident handling and verify rules | Real data corruption risk |
| WS-034 | Keep as primary need to validate | Multiple reports of confusing status |
| WS-041 | Link to WS-034, keep test example | Same need, one presentation option |
| WS-011 | Link to WS-034, hold on email solution | Need to verify which channel solves problem |
| WS-052 | Await value confirmation with owner | Old request; unclear target outcome |
| WS-063 | Keep separate and compare against current goal | Different role/benefit |
| WS-078 | Needs clarification, set review milestone | Unconfirmed business rules |
| WS-093 | Clarify underlying problem or close solution idea | No evidence supporting color change |

The team keeps links and feedback sources rather than wiping history. After handling the incident, the team discusses deferred items, checks Sprint Goal feasibility, and updates plans accordingly.

## 10. Measuring backlog health and interruption impact

These metrics are **not mandatory Agile KPIs**. They help teams spot areas to inspect and evaluate intake/backlog policies.

| Metric | Illustrative Definition | Question to Answer |
| --- | --- | --- |
| **Aged items** | Items without value validation past a team-chosen threshold | Which items rely on stale info during planning? |
| **Verified duplicate rate** | New requests linked as duplicates / total triaged new requests in period | Do intake channels cause repeated re-entry of one problem? |
| **Time to triage decision** | Time from intake logging to initial decision | How long do submitters wait to know their request was reviewed? |
| **Unplanned work ratio** | Unplanned items/hours added post-commitment, using consistent denominators | How much capacity goes to emergent work? |
| **Goal-disrupting interruptions** | Times planned work stopped or re-scoped | Is the expedite policy being overused? |
| **WIP and work item age** | Active items and age of unfinished work | Are interruptions causing work to stall unfinished? |
| **Cycle time & throughput** | Completion duration and finished count per period | Is workflow becoming more predictable? |
| **Quality & value** | Post-release bugs, complaints, user task completion rate | Is the team actually delivering useful, safe results? |

Counting “closed cards” does not measure backlog hygiene. Closing cards just to look neat alienates users with real needs and destroys trust.

### 10.1. Monthly calculation example

Suppose a team has **20 triaged new requests** in a month, of which **5 are confirmed duplicates** of existing needs:
- **Duplicate rate:** 5 / 20 = **25%** of triaged requests.
- **12 items lacked recent value validation**, yet after review only 3 were truly obsolete; 5 were conditionally deferred and 4 remained valuable needing clarification.
- Of **80 tracked development hours** allocated in a period, **16 hours** went to mid-plan interruptions—i.e., **16 / 80 = 20%** of tracked time.
- Three urgent interrupts varied in duration, severity, and impact; inspect each separately instead of letting an average mask a major incident.

These are **hypothetical figures**. A 25% duplicate rate does not automatically mean intake is broken: a new launch generating many similar complaints can be an important demand signal. A 20% unplanned ratio isn't automatically bad either, especially for ops-heavy teams; what matters is whether emergent work is classified, reflected in capacity, and handled by value.

### 10.2. Keep measurement definitions consistent

To compare periods:
- Standardize **units**: request count, story count, or hours—never mix them.
- Keep definitions of **duplicate**, **urgent**, **started**, and **done** consistent across periods.
- Separate product work from incidents when time distributions differ wildly.
- Pair flow metrics with output, stability, and actual delivered value instead of optimizing “fewer cards.”

Shortening triage time by stamping every request “read” with no real decision makes metrics look great while submitters remain clueless. Measure **decision quality**, not just status-click speed.

## 11. Connections to Scrum, Kanban, and XP

### 11.1. Scrum: Product Backlog as an ordered, updated list

In Scrum, the **Product Backlog** is an ordered list of what is needed to improve the product; it evolves as the team learns. The **Product Owner** is accountable for effective backlog management; the team collaborates in refinement to split and clarify PBIs.

When old requests lose value, the Product Owner can reorder or remove them from the active backlog. For duplicates, the team aligns on one target outcome while keeping feedback sources. When mid-Sprint items arrive, parties discuss impact on the **Sprint Goal** and Developers' plan. **Sprint Review** inspects the Increment and adjusts direction; **Sprint Retrospective** inspects working policies, such as why unplanned work keeps recurring.

### 11.2. Kanban: visible flow and explicit policies

A Kanban board might use columns like **Intake → Clarifying → Ready → In Progress → Verify → Done**, paired with decision states for **deferred/duplicate/closed**. Closed items do not belong in active WIP columns; distinguish **request intake flow** from **active execution flow**.

WIP limits and aging-item checks help teams finish started work. When expedite items occur, policies clarify criteria, allowed concurrent urgent items, and how to prevent other items from starving forever.

### 11.3. XP: reducing unplanned work from recurring bugs

XP practices such as **test-driven development**, **pair programming**, **continuous integration**, and **refactoring** reduce recurring defects and enable safe changes. If double-booking bugs interrupt every Sprint, ask why tests and design are not protecting business invariants.

Turning incident lessons into automated tests, code fixes, and process improvements lowers future interruptions. Still, strong testing cannot substitute for validating user needs or product priorities.

## 12. Collaboration norms and leadership for transparency

Backlog policies fail when team members fear saying “no capacity,” requesters receive no replies, or senior leaders routinely bypass process.

### 12.1. Agree on decision rights, communication, and response windows

A team agreement might specify:
- Who is accountable for **evaluating value and order** of product requests?
- Who coordinates **immediate-response incidents**?
- Who updates work plans after priority shifts?
- What minimum info must submitters provide?
- Within what timeframe will the team **give an initial intake decision**? (Not a build-completion promise.)
- How can submitters add evidence, challenge decisions, or request reopening?

Response windows must match capacity. “Review regular requests at weekly triage” commits to a **review cadence**, not building every request that week.

### 12.2. Transparent phrasing examples

When spotting a duplicate:

> “We already logged this scenario under WS-034. I'll link your feedback and add the mobile status detail so the team inspects them together and avoids conflicting fixes.”

When unable to build right away:

> “This issue is valuable, yet currently ranks behind protecting registration data from duplicates. We saved it with a review trigger; if impact grows or new evidence arrives, order can shift.”

When receiving an interruption:

> “This may need priority. To tackle it in the current Sprint, we need to agree which story moves out or trims scope, since total capacity hasn't grown. I'll confirm impact with the backlog owner and Developers.”

During an incident:

> “We are handling the live registration bug under incident procedures and logging disrupted items. Once stable, we will verify the fix, update the plan, and prevent recurrence.”

Phrasing like this preserves transparency, avoids vague promises, and turns priority disagreements into evidence-based conversations.

## 13. Practice exercise: a 45–60 minute backlog triage session

### 13.1. Context and data

Sprint Goal: **“Pilot learners can self-register for an open session and understand the result.”**

Initial Sprint selections: show open sessions, submit request, show status message, test sold-out cases.

Mid-week, **hypothetical** inputs arrive:

1. Learner A reports “registered yet unsure if seat is reserved”; WS-034 already describes a similar issue.
2. Learner B wants a confirmation email; old card WS-011 proposed this long ago.
3. A manager demands a revenue-chart export for tomorrow morning's meeting.
4. Support reports a production bug: two learners just got confirmed for the same final seat.
5. A minor admin-screen UI glitch was reported, not affecting registration flows.
6. WS-052, a seven-month-old reporting request, remains unverified.
7. An engineer spent two hours fixing broken test-environment config caused by outdated docs.

### 13.2. Task A – Classify (10 min)

For each input, determine:
- New, duplicate, related, aged needing verification, or untracked work?
- Immediate-response incident? Based on what impact?
- What info is still missing before deciding?

### 13.3. Task B – Decide (15 min)

Create a table with columns: **ID/source – problem & user – impact level – decision – linked item – owner – review milestone**.

Specify clearly:
- Which item requires urgent action and quality checks.
- Which item links to WS-034 instead of coding two solutions simultaneously.
- Which item gets kept/deferred/closed after check, rather than auto-deleted for age.
- Which work must be logged as disruption or environment-improvement need.

### 13.4. Task C – Adjust plan (10 min)

Three small stories remain scheduled for the rest of the Sprint. The duplicate-seat incident will likely occupy one Developer for most of the remaining time.

Discuss:
1. Which item pauses or trims scope?
2. Can the Sprint Goal still hold? Why?
3. What changes must the Product Owner and Developers negotiate?
4. What evidence proves the incident is safely resolved?
5. When will the team re-check impact and inform stakeholders?

Do not answer “everyone works overtime to keep everything” as a default fix. Adaptive plans rest on real capacity and real risk.

### 13.5. Task D – Measure (10 min)

Suppose over the past month:
- The team triaged 24 requests.
- Six requests were verified duplicates of existing items.
- Eight items went unreviewed for over 60 days; after verification, 3 stayed active, 2 were conditionally deferred, and 3 were obsolete.
- At review time, 5 items are active, with 2 blocked waiting for business clarification.
- Two incidents pushed back testing on a feature.

Questions:
1. What is the duplicate rate among triaged requests?
2. Can we conclude all eight aged items were useless?
3. What signals suggest lowering WIP or clarifying requirements earlier?
4. If next month duplicates drop while severe bugs rise, how should the team interpret it?
5. Pick two operational metrics and one user-value signal to test whether the new policy works.

**Self-check hint:** duplicate rate is **6 / 24 = 25%**. Among the eight aged items, only three were obsolete; purging all eight as “unneeded” would lose valid needs. Two blocked items call for root-cause inspection rather than pulling new work. If severe bugs rise, examine quality and risk; fewer duplicate requests do not prove overall improvement.

### 13.6. Rubric

| Criterion | Needs Work | Proficient | Strong |
| --- | --- | --- | --- |
| **Classification** | Treats all old items as junk and all new ones as urgent | Separates aged, duplicate, related, and untracked work | Evidence-backed and knows what still needs verification |
| **Context preservation** | Deletes duplicates without keeping feedback | Links sources to canonical item | Preserves distinct scenarios, permissions, and key criteria |
| **Prioritization** | Follows loudest requester | Uses value, risk, and Cost of Delay | Makes trade-offs and reversal conditions explicit |
| **Collaboration** | Quietly stuffs extra work into Sprint | Discusses impact and updates plans | Protects goal transparency and timely feedback |
| **Verification** | Counts closed cards only | Measures backlog health, WIP, and bugs | Combines quality, value, and policy review |

## 14. Ready-to-use templates

### 14.1. Request intake template

~~~text
ID / LINK:
Date received:
Feedback source:
Affected role / user:
Observed problem:
Desired outcome:
Illustrative scenario / evidence:
Impact level & real deadline (if any):
Active incident occurring? Symptoms:
Similar items or dependencies:
Open questions to clarify:
Triage owner:
Decision response date:
~~~

### 14.2. Aged or duplicate item decision template

~~~text
Item:
Review date:
Most recent value evidence:
Users still affected:
Item with identical outcome? ID:
Details to preserve:
Decision: keep / re-prioritize / split / defer / link / close
Rationale & impact:
Decision-maker:
Reopen trigger / review date:
How to reply to submitter:
~~~

### 14.3. Unplanned work log template

~~~text
Date & source:
Description of emergent work:
Urgent? By which criterion:
Coordinator / implementer:
Start and end time:
Active work paused or changed:
Impact on Sprint Goal / WIP / users:
Quality check or fix verification:
Lesson learned:
How to prevent recurrence or lower future cost:
~~~

These templates only need enough data to support decisions; never make paperwork heavier than a small task itself.

## 15. Healthy backlog maintenance checklist

- [ ] Requests across intake channels can be traced and linked to one priority decision point.
- [ ] Key requests state user/problem, desired outcome, and feedback source.
- [ ] Priority ordering reflects real choices rather than marking everything “High.”
- [ ] Items lacking recent value confirmation follow context-appropriate review policies.
- [ ] Requests are never auto-deleted purely due to age.
- [ ] Duplicates link to a canonical item while retaining scenarios and feedback sources.
- [ ] Items sharing only a topic yet differing in role, permissions, or criteria are not blindly merged.
- [ ] Significant unplanned work is recorded and brought into coordination.
- [ ] Policies separate standard requests, time-sensitive needs, and urgent incidents.
- [ ] Adding urgent work explicitly identifies what gets deferred, trimmed, or paused.
- [ ] Sprint Goal or Kanban policies are revisited whenever priorities shift.
- [ ] Clear decision owners, submitter feedback loops, and review triggers exist.
- [ ] Backlog metrics are interpreted alongside WIP, wait times, quality, and user value.
- [ ] Retrospectives or regular improvement cadences inspect why unplanned work recurs.
- [ ] Policy changes are tested in reasonable scope and checked against real outcomes.

**Controlling aged items, duplicates, and unplanned work** keeps a backlog **trustworthy, actionable, and adaptive**. When teams know which requests still hold value, which needs are truly the same, which interruptions are genuinely urgent, and what must shift in plans, they focus capacity on useful software, deliver incrementally, and learn from feedback instead of drowning in an endlessly growing task list.
