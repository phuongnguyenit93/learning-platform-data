# Maintaining Transparency of Goals, Work, and Decisions

Three teams are building a Java learning platform: the Product Owner and some Developers are in Vietnam, other Developers are in Europe, and testing and operations have members in North America. On Monday, the PO announces "prioritize Resume Learning" on a call. On Tuesday, the API team finishes coding without integration tests. On Wednesday, the progress-saving rule is changed in a meeting with no written conclusion. On Thursday, the UI team keeps building against the old rule, the work board still shows many items "in progress," and a manager assumes the feature is ready to release immediately.

The issue is not necessarily a lack of effort. The issue is that **goals, work, and decisions no longer form a shared understanding**. Things assumed to be "obvious to everyone" in a shared office can turn into conflicting assumptions when a team does not share a location or time zone.

An effective distributed team does not need to monitor who is online minute by minute. It needs information clear enough so that anyone—even someone starting their workday hours after teammates—can answer:

- **Why are we doing this work?** What user outcome and current priority matter?
- **What is happening right now?** Which PBIs reached Done, which are waiting, and what risks remain open?
- **Which decisions are in effect?** Who decided, why, as of when, and for what scope?
- **Who needs to act next?** Which dependencies are waiting on whom, and when is a response or escalation due?
- **What have we learned?** Which users received the software, what feedback arrived, and what needs adjustment?

The lesson **"Maintaining Transparency of Goals, Work, and Decisions"** belongs to the **Distributed Teams** chapter in the **AGILE_DEVELOPMENT** module. The module aims to understand Agile values and principles through early feedback, incremental delivery, and continuous improvement; and to practice user stories, backlogs, Scrum, Kanban, XP, and workflow metrics. In a distributed setting, transparency is the **capability that makes those practices work**, rather than extra forms designed to police attendance.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **transparency for decision-making and coordination** from ceremonial reporting or individual surveillance.
2. Design clear information across three layers: **goals, work status, and decisions**.
3. Express Product Goals and Sprint Goals in verifiable outcomes rather than ticket counts or story points.
4. Design boards and Definitions of Workflow showing WIP, blockers, dependencies, next-action owners, and evidence of Done.
5. Distinguish the roles of the Product Backlog, Sprint Backlog, Definition of Done, and release reporting.
6. Write decisions as **decision logs/ADRs/RFCs** with context, authority, options, consequences, and review triggers.
7. Choose **asynchronous or synchronous** communication based on risk, urgency, and the need for live interaction.
8. Prepare cross-time-zone handoffs, manage dependencies, and escalate without letting waiting work vanish.
9. Use Scrum, Kanban, XP, and flow metrics for learning rather than policing online hours or ranking individuals.
10. Protect privacy, security, accessibility, and time-zone fairness.
11. Apply examples, templates, exercises, and checklists to improve an actual distributed team's practices.

## 1. What Does Transparency Mean in a Distributed Team?

**Transparency** means making information **accurate, contextualized, timely, understandable, and retrievable** for the people who need it to coordinate or make decisions.

| Attribute | Verification Question | Failing Example |
| --- | --- | --- |
| **Accurate** | Does the info reflect verified state? | Ticket marked Done while authorization integration tests still fail. |
| **Timely** | Does info reach the right people before decisions are impacted? | API changed its contract yesterday, but consumers find out only after code breaks. |
| **Contextualized** | Can someone absent from the call grasp rationale, scope, and impact? | "Agreed to do it the old way" without stating which version "old" means. |
| **Findable** | Is there a trusted place to look up the active version? | A decision sits in a private DM of someone currently on leave. |
| **Actionable** | Do readers know who must do what next? | Marked "Blocked" without naming the cause or who needs to reply. |

Transparency **does not mean exposing all information to everyone**. Learner data, HR matters, secrets, confidential materials, and contractual obligations still require proper access limits. The aim is that **authorized people have sufficient information to make safe decisions**, not erasing privacy boundaries.

### Transparency Differs from Status Reporting

**Ceremonial report:**

> "API 90% done, no major issues."

**Actionable update:**

> "Progress-saving API is merged and unit tests pass. PBI remains In Progress because expired-token integration test fails; DoD not yet met. Identity is confirming the access-denial contract. If unresolved by next sync checkpoint, Sprint Goal is at risk; Developers will discuss scope with the PO."

The second update states **what is verified, what is not Done, risks, and next steps**. Nobody needs to read an entire chat history to understand it.

### Transparency Differs from Surveillance

Mouse-jiggle counts, screenshots, camera-on minutes, online status dots, or message counts do not directly measure **user value, quality, or ability to produce an Increment**. Using them as KPIs encourages performative activity while leaving critical information missing.

Agile transparency serves **improving the system of work**; it does not turn self-management into an obligation to prove minute-by-minute presence.

## 2. Three Layers to Connect: Goals, Work, Decisions

A distributed team may use many tools: goal pages, boards, repositories, CI, chat, video calls, design tools, and dashboards. The problem is not tool count—it is whether **information across them tells the same story**.

### Layer A — Goals

- Who does the product serve and what problem does it solve?
- What is the current Product Goal or equivalent objective?
- What Sprint Goal or near-term flow objective must be met?
- What is prioritized, and what is intentionally left out?
- What evidence shows users achieved better results?

### Layer B — Work

- Is the backlog ordered and are PBIs sufficiently understood?
- Which items are Ready, In Progress, Review, Verify, Blocked, Done?
- Where are the Definition of Done and acceptance criteria?
- Which dependencies remain unresolved, and who can take the next action?
- Has the Increment actually been integrated, deployed, released, or evaluated against feedback?

### Layer C — Decisions

- Which proposals are still under discussion, and which decisions are active?
- Who holds decision authority, and who was consulted?
- Why was this option chosen, and what are the trade-offs and uncertainties?
- Which PBIs, APIs, users, or teams are impacted?
- When must the decision be reviewed or replaced?

| Missing Layer | Common Consequence |
| --- | --- |
| **Goals** | Sites stay busy doing work that does not converge on an outcome. |
| **Work** | PBIs stall invisibly; "In Progress" hides items waiting days for review. |
| **Decisions** | Repeated debates, silent contract changes, absent members building against old rules. |

~~~mermaid
flowchart TD
    A["Product Goal / user value"] --> B["Sprint Goal or flow objective"]
    B --> C["Small PBIs and work order"]
    C --> D["Develop, Review, Test, Integrate, DoD"]
    D --> E["Appropriate Increment / Release"]
    E --> F["User feedback and quality signals"]
    F --> G["Adapt Backlog and decisions"]
    G --> B
    G --> H["Active Decision log / ADR"]
    H --> C
    C --> I["Blocked, dependencies, risks"]
    I --> H
~~~

This is an **information-linkage model**, not a requirement that every organization use the same software or move through boxes in rigid sequence.

## 3. Why Distributed Work Breaks Information Flow

| Condition | Risk | Safeguard |
| --- | --- | --- |
| Non-overlapping hours | Responder is off shift; ticket waits long. | Include full context, recipient, response milestone, and emergency path. |
| Discussions scattered in chat | Unclear what the final conclusion is. | Decision log with status, linked from chat. |
| No shared hallway conversations | One site hears of a change; another does not. | After significant discussions, update the authoritative source. |
| Language and term differences | "Almost Done," "high priority," "approved" mean different things. | Define states, urgency tiers, and concrete examples. |
| Many cross-team dependencies | Each team thinks another is handling it. | Next-step owner, dependency completion criteria, escalation. |
| Decisions made on HQ hours | Other time zones excluded from input. | Gather input asynchronously; rotate awkward meeting times. |
| Duplicated statuses | Board and reports disagree. | Single primary source plus links; avoid duplicate manual entry. |
| Pressure to prove activity | Many updates, little Done work. | Measure flow, quality, and value at the system level. |

Never assume a team is "reluctant to speak up" or "slow to decide" based on location or nationality. Clarify **how the actual people communicate** and adjust based on observed signals.

## 4. Authoritative Information Sources: Not Necessarily One Single Tool

**Single source of truth** is best understood as **each information type having one recognized current home**. Other reports and announcements link to it rather than creating multiple copies that all look official.

| Information Type | Illustrative Authoritative Source | What Other Places Should Do |
| --- | --- | --- |
| Product Goal & Product Backlog order | Where the PO manages the Product Backlog. | Link goals/PBIs; never maintain separate local priority backlogs. |
| Sprint Goal & Sprint plan | Sprint Backlog managed by Developers in Scrum. | State the goal and link it in brief updates. |
| Work item & blocked status | Board with Definition of Workflow. | Summarize notable changes only; link the item. |
| DoD & acceptance criteria | Shared DoD; PBI with behavioral examples. | PRs/CI point back to criteria and evidence. |
| Code, tests & integration results | Repository, CI, proper test environments. | Link them; never report tests Green when they actually Failed. |
| Architecture/cross-team rules | Decision log or ADR with owner and status. | Announce decisions with link, not just meeting screenshots. |
| API/event contracts | Schema/contract managed and tested by owners. | PRs, PBIs, and ADRs link to the version. |
| Incidents & operations | Official channel/incident record per policy. | Share impact updates with appropriate permissions; avoid leaking sensitive data. |

### Rule: Discuss Across Channels, Record Conclusions in the Right Home

A decision can emerge during a 15-minute technical call, yet participants must **record status, rationale, scope, and decision owner** in the primary source, then post links where people need to know.

**Sample announcement:**

> "Finalized progress-saving error behavior in DEC-018 [link]. Applies to LEARN-41 starting in contract v2; acceptance criteria and tests updated. Affected teams please review the impact section before implementing."

Chat is a **broadcast channel**; the decision log is the **verifiable record**.

### Avoid Manually Re-Entered Copies

If the board already holds statuses, do not require re-typing the same columns into daily reports, weekly summaries, and rollup pages. Use auto-linked dashboards or dated summaries, ensuring data **traces back to the source**.

## 5. Goal Transparency Lets Teams Decide Without Waiting for an Online PO

When teammates in another location start work after the PO logs off, a clear goal enables them to **choose the right step** without asking permission on every detail.

A strong goal describes:

- **Who** is served?
- What **problem** do they face?
- What meaningful **outcome** must be achieved?
- What **scope boundaries** and quality conditions must hold?
- What **signals** show value was created or direction must shift?

**Weak goal:** "Finish Progress module and 30 story points."

**Valuable goal:**

> "Enable learners who already started Java to return to the exact video they were watching without searching manually, keeping progress and permissions accurate; validate experience with an authorized learner group."

| Goal Level | Example | Used to Decide What? |
| --- | --- | --- |
| **Product Goal** | Learners sustain study effortlessly by resuming right where they stopped. | Long-term product prioritization. |
| **Sprint Goal** | Authorized learners reopen a video from its saved timestamp across login sessions. | Which choices and behaviors matter most this Sprint. |
| **PBIs/Tasks** | Save position, load position, check authorization, handle errors, wire UI, add tests. | Activities needed to reach the goal. |

In **Scrum**, the Product Goal is the commitment attached to the Product Backlog; the Sprint Goal attaches to the Sprint Backlog; Definition of Done attaches to the Increment. A goal is not a granular list of every implementation step.

### Goals Must Be Revisited When Feedback Arrives

If trials reveal learners cannot find the Resume Learning button, the PO may prioritize discoverability before investing in offline sync. When priorities change, **update the Product Backlog in its authoritative home and communicate impacts**, rather than telling just a few people on a call.

### A Sprint Goal Is Not a Scoreboard

Velocity and story points are optional estimation techniques, not mandatory Scrum goals. Saying "we hit 30 points" does not prove learners can resume videos, and can incentivize lowering DoD to hit numbers.

## 6. Work Transparency: The Board Must Show Flow and Waiting Points

A good board does more than assign people to tickets. It shows **what is being finished, what is blocked, where dependencies sit, and who can take the next step**.

~~~text
Product Goal: Learners easily resume in-progress lessons
Sprint Goal: Restore video position across secure login sessions

Ready -> Develop (WIP <= 3) -> Review (WIP <= 2) -> Verify -> Done

LEARN-41   Develop   Save/load progress         Next: test network errors
LEARN-42   Review    "Resume Learning" button   Next: accessibility review
LEARN-43   Blocked   Identity integration       Next: ID-12 confirm auth rule
LEARN-44   Done      No progress yet state      Evidence: tests + CI + DoD
~~~

Columns and WIP limits are **examples only**; each team chooses them to fit capacity and work types. In Kanban, define a clear **Definition of Workflow**: work item types, Started/Finished points, states, WIP policies, and how blocked items are managed.

### What Should a PBI Show?

| Field | Example | Why It Helps Remotely |
| --- | --- | --- |
| **Outcome** | Learners reopen video at saved timestamp. | Others grasp purpose, not just a ticket ID. |
| **Acceptance criteria** | Saved data, no saved data, network error, unauthorized. | Cuts divergence when the PO is offline. |
| **Accurate status** | Verify; integration tests not yet passing. | Prevents confusing code-complete with Done. |
| **Next action/owner** | Identity confirms contract v2. | Clear whom to ask and what question. |
| **Dependencies** | ID-12, expired-token policy. | Teammates spot risks. |
| **Blocked reason + checkpoint** | Waiting for sample response; review at next sync checkpoint. | Prevents tickets stalling endlessly. |
| **Evidence** | PR, CI, contract tests, demo. | Others can verify independently. |
| **Completion criteria** | DoD and accurate integrated behavior. | Protects quality across sites. |

Do not force every tiny task to fill out heavy forms. **Detail level scales with impact, dependencies, and risk.**

## 7. "In Progress" Is Not "Done"

Labels need shared definitions:

- **Ready:** sufficiently understood and eligible to be pulled per policy.
- **In Progress:** work has genuinely started and has not reached Done.
- **Blocked:** cannot proceed with a needed step while waiting on a dependency, decision, or environment; must record reason and next action.
- **Review:** awaiting or undergoing review per agreed criteria.
- **Verify/Integrate:** verifying integrated behavior, risks, and DoD.
- **Done:** PBI/Increment satisfies applicable completion criteria and is usable within product scope.

**"90% coded" is not Done.** If the UI is not integrated with the API or authorization tests fail, users still lack end-to-end behavior meeting DoD. You may note technical progress without altering what Done means.

### Blocked Is Not for Blaming

**Weak:** "Blocked by backend."

**Useful:**

> "LEARN-43 awaits Identity confirmation of expired-token behavior. Learning posted the contract and failing test in ID-12. Identity owns the answer; if still unclear past the next checkpoint, Developers will discuss Sprint Goal impact and prioritize another slice."

Blocked is a **system signal needing resolution**, not a blame tag on an individual or team.

### WIP and Prioritizing Completion

If 12 tickets sit In Progress with zero PBIs Done, starting another ticket slows flow further. A WIP policy helps the team **focus on clearing blockers and finishing**, rather than maximizing open work.

## 8. Definition of Done Is a Shared Standard Across Locations

**Definition of Done (DoD)** ensures Developers, QA, PO, and operations share one meaning for a completed Increment. Example for progress saving:

- Business logic integrated with the existing product.
- Acceptance criteria and key boundary/error cases verified.
- No leakage of other learners' progress data; full authorization checks per policy.
- Never report save success when data was not persisted.
- Appropriate unit/integration tests pass with no regressions.
- Operational errors observable/handleable within required scope.
- User or support documentation updated within feature scope.

**Acceptance criteria** describe a single PBI's behavior; **DoD** is the shared quality standard of the Increment. Never move a PBI to Done before applicable criteria pass just because another time zone needs a pretty report.

### Scrum and Multiple Scrum Teams on One Product

Per the Scrum Guide 2020, multiple Scrum Teams working on the same product need **one shared Product Goal, Product Backlog, Product Owner**, and **shared Definition of Done**. Their Increments must work together; each team cannot invent a conflicting Done definition to claim work is finished.

### Done Does Not Mean Released

An Increment meeting DoD may be delivered before Sprint Review when appropriate. Release, however, may depend on security, operational, and authorization gates. Boards should distinguish **Done, Deployed, Released, and Feedback Observed**, instead of telling everyone users already have the feature as soon as a PR merges.

## 9. Decision Transparency: A Proposal Is Not a Final Decision

Many cross-team bugs happen when one team treats a discussion as final while another team was never informed or lacked approval authority.

An important decision should capture:

1. **Problem/context:** what needs solving and based on what evidence?
2. **Viable options:** including keeping the status quo when relevant.
3. **Authorized decision maker:** per product authority, contract ownership, or org policy.
4. **People to consult:** affected teams and risk specialists.
5. **Conclusion, rationale, and trade-offs:** what was chosen and what was given up?
6. **Scope, effective date, and version:** where it applies and starting when?
7. **Work consequences:** which PBIs/PRs/contracts/tests/releases must change?
8. **Review triggers:** what signals should prompt revisiting the decision?

### Decision Statuses

| Status | Meaning |
| --- | --- |
| **Proposed** | Suggested, not yet in effect. |
| **Under review** | Gathering input or awaiting authorized decision maker. |
| **Accepted/Decided** | Finalized within specified scope and effective time. |
| **Rejected** | Considered and declined, with rationale. |
| **Superseded** | Replaced by a newer decision; history preserved. |
| **Expired/Needs review** | Temporary decision or exception requiring re-evaluation. |

Status names can vary by organization, yet **never blur proposals with active policies**.

## 10. Decision Logs, RFCs, and ADRs: Not Everything Needs a Long Document

| Type | Usually Sufficient Record | Example |
| --- | --- | --- |
| Local, easily reversible | PR/issue + rationale and tests. | Renaming an internal method. |
| Short-term work ordering | Product/Sprint Backlog with rationale. | Prioritizing an auth bug over UI polish. |
| Team policy | Working agreement/decision log. | WIP limits and blocker handling channel. |
| Cross-team contract | Short RFC/ADR + schema/contract tests. | `ProgressSaved` API changing error codes. |
| High-risk, hard to reverse | ADR, migration plan, authorized approver. | Transferring ownership of learner data. |
| Urgent incident | Incident record and proper mitigation decision. | Pausing a release risking data exposure. |

**RFCs** typically gather input before a decision. **ADRs** record architectural decisions, rationale, trade-offs, and context. One document may transition from Proposed to Accepted as long as its status is clear.

### Usable Decision Template

~~~text
DECISION-ID: DEC-018
Title: Do not confirm "Saved" before API confirms persistence
Status: ACCEPTED
Effective: YYYY-MM-DD, stated time zone

Problem:
  UI reports "Saved" immediately when learner clicks Pause,
  even if the request fails with a network error.

Options:
  A. Show success immediately, retry in background.
  B. Wait for confirmation or show saving/retry state.

Decision:
  Select B for initial slice per agreed data semantics.

Rationale / trade-off:
  Prevents false success, though UX may wait briefly.

Authority and consultation:
  Decision authority determined by product/technical scope.
  Consulted PO, Learning, UX/QA.

Impact:
  LEARN-41, acceptance criterion AC-3, negative integration tests.

Review triggers:
  Real UX latency data or changing offline strategy.

Links:
  Ticket, API contract, PR, tests, mockups.
~~~

If DEC-018 later changes, create a new record that **supersedes DEC-018**, rather than overwriting history so readers can still see why older code made sense.

## 11. Who Holds Decision Authority? Do Not Create Two Authorities

In Scrum:

- The **Product Owner** is accountable for maximizing value and effective Product Backlog management, including ordering work.
- **Developers** are accountable for creating an Increment meeting DoD, self-managing the technical plan and Sprint Backlog.
- The **Scrum Master** is accountable for Scrum effectiveness, helping the team and organization remove impediments.

Do not let a manager at another site reorder the Product Backlog behind the Product Owner and call it "Agile prioritization." Conversely, the Product Owner cannot unilaterally waive mandatory security standards or pressure Developers to call incomplete work Done.

| Decision | Appropriate Owner | People to Consult |
| --- | --- | --- |
| Product Backlog order | Product Owner in Scrum. | Developers and stakeholders. |
| How to execute the Sprint Goal | Developers. | PO, dependency owners, reviewers. |
| Improving how Scrum is used | Scrum Team, supported by Scrum Master. | Anyone able to remove impediments. |
| Changing an Identity API used by Learning | Contract-owning team per cross-team rules. | Consumers, QA/security/ops per risk. |
| Accepting compliance/risk obligations | Person/unit authorized by organization. | Affected teams. |
| Enabling release to real users | Release authority per policy. | PO, Developers, ops/security. |
| Coordinating severe incident | Incident owner/commander per process. | Service teams and stakeholders. |

**Consultation does not always require unanimity.** Gather input and let the accountable owner finalize. For decisions requiring formal approval, **silence from a consulted party is not automatic approval**.

## 12. Time-Bounded Asynchronous Decision Process

An RFC posted without anyone responding can stall a team indefinitely. A lightweight process needs an **owner and decision milestone**:

1. **Post problem and proposal:** goal, options, trade-offs, evidence, scope.
2. **Identify the right consultants:** affected parties and needed specialists.
3. **State response expectations:** channel, deadline fitting time zones and risk.
4. **Clarify disagreements:** ask about conditions; run a small spike if technical uncertainty remains.
5. **Authorized owner closes:** never rely solely on emoji counts.
6. **Move decision to primary source:** Accepted, rationale, effective date, owner, links.
7. **Update affected work:** backlog, APIs, tests, rollout.
8. **Revisit if conditions change:** preserve history so future readers understand.

~~~mermaid
flowchart TD
    P["Proposal / RFC"] --> C["Gather input from affected parties"]
    C --> D{"Enough info and right authority?"}
    D -->|"Not yet"| Q["Clarify, run small spike, or escalate"]
    Q --> C
    D -->|"Yes"| E["Accepted: rationale, owner, effective date"]
    E --> L["Link backlog, PR, contract, and announce"]
    L --> V["Observe consequences and risks"]
    V --> R{"Need to replace decision?"}
    R -->|"No"| K["Monitor"]
    R -->|"Yes"| N["Create superseding decision, keep history"]
    N --> P
~~~

Distinguish a **comment window** from **mandatory approval**. Security, legal, privacy, or contractual matters must never self-approve merely because a timer expired without a reply.

## 13. Async vs. Sync Communication: Pick the Right Medium

Not everything needs a video call, yet severe incidents should not be dragged through endless comment threads.

| Situation | Usually Suitable Channel | Purpose |
| --- | --- | --- |
| Routine status updates | Board/PBI + brief note. | Others see state as their workday begins. |
| Non-urgent design proposals | Async RFC/ADR. | Time to read, critique, and keep a trail. |
| Clarifying acceptance criteria | Comments on PBI; short call if confusing. | Keep context next to the work. |
| Cross-team contract conflicts | Structured exchange; brief call then ADR. | Break endless debate loops. |
| Severe incidents | Emergency channel/bridge per on-call policy. | Timely, coordinated response. |
| Inspecting product outcomes | Review with stakeholders, data, and goals. | Learn and adapt priorities. |
| Announcing finalized decisions | Decision log + message with link. | Absent members know exactly what is active. |

**Practical rule:** use async when work can wait and benefits from thought; use live interaction when misunderstandings persist or immediate resolution is required; **still document the decision after the call**.

### Do Not Force Immediate Replies from Everyone

Routine messages must not default to demanding instant responses, especially after hours. Teams should define **response expectations for routine work, time-sensitive work, and emergencies**; when a recipient is off-hours, use an appropriate escalation path rather than pinging them relentlessly.

## 14. Time Zones: Transparency for Fairness, Not Forcing One Schedule

When part of a team is in Vietnam and others are in Europe and North America, "convenient for HQ" can be midnight elsewhere. That gives convenient-hour attendees outsized influence while absent members live with unconsulted decisions.

### Policies to Consider

1. Share working hours and normal contact windows **only to the degree needed for coordination**.
2. Use explicit IANA time zones like **Asia/Ho_Chi_Minh, Europe/Berlin, America/Toronto**, or UTC timestamps.
3. Never assume offsets stay fixed year-round because some regions observe **daylight saving time**.
4. When meetings are unavoidable, **rotate inconvenient slots** fairly rather than burdening one site permanently.
5. Send meeting goals and docs beforehand so non-attendees can comment.
6. Log conclusions, owners, deadlines, and links afterward.
7. Never treat after-hours replies as a performance standard outside agreed on-call terms.
8. Maintain a genuine emergency path rather than labeling every ping "urgent."

### Writing Timestamps Without Ambiguity

"9 PM your time" stops being clear if someone travels or DST shifts. Write **date, time, and explicit time zone** or use calendar invites that handle time-zone conversion for readers.

### Fairness Does Not Mean Everyone Joins Every Call

Split into small discussions among problem-solvers plus async comment windows for affected parties. What matters is that **accountable people are not cut out of decisions** and non-attendees still have an accurate source.

## 15. Daily Updates: Write So Others Can Act, Not to Prove You Are Busy

A concise work-focused update saves hours of follow-up questions.

~~~text
WORK UPDATE — YYYY-MM-DD, Asia/Ho_Chi_Minh

Related goal:
  Sprint Goal "Resume learning across login sessions."

Verified:
  LEARN-41: load/save API merged; unit tests pass.
  Not Done: expired-token integration test fails.

Current focus:
  Wire UI to real API and fix error handling.

Blocked / decision needed:
  ID-12: Identity to confirm DENIED semantics.
  Owner: Identity team; checkpoint: next coordination sync.

Risk:
  Until negative tests pass, Sprint Goal does not meet DoD.

Evidence:
  Links to issue, PR, CI, and contract.

Actions for others:
  Identity reply on contract; reviewer check error branch.
  No immediate reply needed outside incident policy.
~~~

If the ticket is already up to date with no major change, skip posting a duplicate long update. **Less duplication, higher actionability** is the criterion.

### Daily Scrum and Asynchronous Updates

In **full Scrum**, Daily Scrum is a **15-minute event for Developers** to inspect progress toward the Sprint Goal and adapt the Sprint Backlog. Members do not have to recite "yesterday/today/blockers" in turn. Teams may prepare async statuses beforehand so Daily Scrum focuses on solving problems.

However, posting async statuses **does not automatically replace the core Daily Scrum event** if claiming full Scrum adherence. A team may adopt another model suited to its time zones, yet must describe its actual practices honestly.

## 16. Cross-Time-Zone Handoffs: Enough Context That the Next Person Does Not Re-Investigate

Working across time zones allows work to continue when one group ends its day. Yet **follow-the-sun does not automatically increase speed**: frequent context-poor handoffs increase wait times, Q&A rounds, and integration bugs.

A good handoff needs at least six elements:

| Part | Content | Recipient's Question |
| --- | --- | --- |
| **Goal** | What behavior or outcome is needed? | Why does this work matter? |
| **Verified state** | What passed and what failed? | What can I rely on? |
| **Evidence** | Links to PR, CI, tests, contract, environment, or redacted logs. | Can I continue without re-investigating? |
| **Next step** | One concrete action and expected result. | What should I do first? |
| **Risks and boundaries** | Unknowns and things never to bypass. | What breaks if I get this wrong? |
| **Owner and feedback path** | Who picks it up, how to reply and escalate. | Whom do I ask if blocked? |

### A Helpful Handoff

~~~text
HANDOFF — LEARN-41: save video progress

Goal:
  Authorized learners reopen at exact position across sessions.
  Never expose another user's private progress.

Verified:
  Read/write API passes unit tests.
  Contract v2 requires revoked tokens to be denied.

Not Done:
  Integration test with Identity fails on cache branch.
  Therefore PBI remains In Progress, not meeting DoD.

Next step:
  Identity checks cache/invalidation policy in ID-12.
  Learning then reruns negative tests and integration suite.

Evidence:
  Links to failing test, PR, contract v2, sanitized logs.

Do not do:
  Do not disable authorization check just to turn tests Green.

Owners:
  Identity for contract confirmation;
  Learning for completing PBI and integration.
  High-severity security issues go straight to incident process.
~~~

The recipient can resume with full context without asking "what happened yesterday?"

### Handoffs Must Preserve End-to-End Ownership

Another team may help resolve a dependency, yet accountability for bringing the PBI to Done must stay clear. "Handed off to another team" **never means nobody is tracking it**.

### When Not to Hand Off

When work requires deep mental context, switching people across time zones can cost more than letting the original owner resume the next morning. Weigh **independence, documentation, verifiability, and ramp-up cost** rather than forcing handoffs just to fill 24 hours.

## 17. Cross-Team Dependencies: Make Blockers and Escalation Paths Transparent

A work item can be blocked because:

- Acceptance criteria lack alignment.
- Another team's API contract changed.
- Integration environment is unavailable.
- Security decision authority is needed.
- Specialist reviews are queued up.
- Required data or learning content is not yet provided.

**Blocked is not an individual's fault.** It is a signal for the team to adjust coordination.

### Sample Dependency Card

~~~text
DEPENDENCY: DEP-014
Source: LEARN-41 needs Identity contract ID-12.

Blocking question:
  Must a revoked token always receive access-denied
  when requesting progress reads?

Evidence:
  Links to contract v2, failing integration test, business scenario.

Provider owner:
  Identity API-owning team.

Integrating owner:
  Learning Developers.

Dependency completion criteria:
  Contract confirmed and negative test passes on matching version.

Impact:
  Cannot verify LEARN-41 DoD; Sprint Goal at risk.

Checkpoint:
  Next technical coordination sync per agreed schedule.

Escalation:
  Authorized contact if overdue or risk rises.
  Severe security issues follow incident process.
~~~

### Practical Escalation Policy

1. **Flag blockers early** with verifiable causes.
2. **Ask the right owner** one specific question plus delay impact.
3. **Track response target** based on urgency and time zone.
4. If unresolved past the target, **escalate to authorized decision makers**.
5. If Product/Sprint Goal is impacted, **notify the PO and discuss scope options**.
6. Once unblocked, **update status and link evidence**.

A response expectation for routine questions is not a promise that anyone replies off-hours. Urgent exceptions require matching **on-call coverage, backups, and authority**.

## 18. Distinguish Decisions, Requests, and Information

In distributed chat, words like "should," "need," "decided," and "could" easily blur together. Clear prefixes help:

| Tag | Usage | Example |
| --- | --- | --- |
| **FYI** | Informational, no action needed. | CI deployed test build to staging. |
| **QUESTION** | Answer needed to understand an issue. | How long can revoked tokens remain cached? |
| **REQUEST** | Someone needed to perform an action. | Identity please update contract v2 and example tests. |
| **PROPOSAL** | Suggestion not yet in effect. | Propose switching error response to HTTP 409. |
| **DECISION** | Finalized by authorized owner; has scope/effective date. | DEC-018 Accepted, effective from v2. |
| **RISK/BLOCKER** | May impact goal or DoD. | Cannot test auth because API confirmation is pending. |
| **INCIDENT** | Incident requiring severity-based response. | Personal progress data leaked via endpoint. |

This is not a mandatory prefix for **every** message. When cross-team impact or risk exists, explicit tags keep readers from mistaking **a chat suggestion** for **an active decision**.

### Post-Meeting Decision Announcement Example

**Unclear:**

> "Everyone use the new way now."

**Clearer:**

> "DECISION — DEC-018 Accepted: UI only shows 'Saved' after API confirmation succeeds; on error, show retry state. Applies from contract v2 for LEARN-41. Rationale, scope, owner, and tests: [link]."

If key stakeholders were not yet consulted, follow authority rules before promoting from Proposed to Accepted.

## 19. Done, Deployed, Released, and Feedback Observed

A classic misreporting cause: code merged, Product Owner assumes users have the feature, while operations knows the feature flag is still off.

Distinguish:

| Milestone | Meaning | Evidence |
| --- | --- | --- |
| **Done** | Increment meets DoD, usable within defined scope. | Tests, integration, reviews, quality checks. |
| **Deployed** | Build placed on the target environment. | Build/version, deployment records. |
| **Released** | Capability enabled for a specified user group. | Flag, rollout record, appropriate notice. |
| **Feedback Observed** | Real data/feedback available to re-examine hypotheses. | Valid telemetry, interviews, defects, user feedback. |

### Illustrative Release Record

~~~text
Feature: Resume Learning / Increment I1
Done: YES — DoD + negative integration tests passed
Deployed: YES — production version v1.8, feature flag OFF
Released: NO — not yet enabled for learners
Release decision owner: per organizational release policy

Remaining risks:
  Need to check telemetry and support readiness for pilot cohort.

Plan:
  Enable for authorized cohort when criteria met.
  Monitor errors, progress-restore latency, task success.
  Gather qualitative feedback and update Product Backlog.
~~~

In Scrum, **Sprint Review is not a mandatory release gate**. Increments may ship before the Sprint ends when conditions fit; yet actual release remains governed by safety, contractual, and organizational authority conditions.

### Feature Flags Do Not Automatically Protect Data

Turning off a flag hides UI entry points, yet **cannot undo corrupted writes, emitted events, or external side effects**. For progress-saving changes, protect data integrity and keep real recovery plans.

### Feedback Must Flow Back to Goals and the Backlog

If learners report they cannot find "Resume Learning," do not leave that feedback buried in support chat. Record evidence, check Product Goal impact, let the PO discuss PBI ordering with Developers, pick an improvement slice, ship it, and keep observing.

## 20. XP Practices and Testing Make Status Trustworthy

Information is only transparent when **evidence is trustworthy**. Extreme Programming practices reinforce this:

- **Test-driven development (TDD):** clarifies behavior via tests and gives feedback as code changes.
- **Continuous Integration (CI):** integrates frequently, catching regressions and conflicts early.
- **Refactoring:** keeps code changeable without unintended behavior shifts.
- **Pair programming/review:** shares context and exposes differing assumptions.
- **Simple design:** favors what suffices for the Increment without needless dependencies.
- **Small releases:** delivers value to users early when safe.

### Linking PRs, CI, and PBIs

A PBI can be connected like this:

~~~text
PBI LEARN-41
  Goal: Learner resumes video across login sessions
  Acceptance criteria: AC-1, AC-2, AC-3
  PR: #248 — handle saving/reading position
  CI: run 2034 — unit tests PASS
  Integration: run 2035 — access control FAIL
  Status: Verify, NOT Done
  Decision: DEC-018 on "Saved" message
  Next: fix negative case, rerun integration suite
~~~

If updates cite only "PR merged," another site may assume the PBI is Done while tests actually fail. Linking **technical outputs to DoD** prevents misinterpretation.

### Cross-Team Contract Testing

When Identity API changes error code meanings, do not merely chat "it changed." Maintain **versioned contracts** and consumer/provider tests with business scenarios so matching schemas do not mask mismatched semantics.

## 21. Safety, Privacy, and Psychological Safety

Transparency never justifies dumping any data onto a shared board "so everyone can follow."

### Classifying Information by Permission

| Information | Handling |
| --- | --- |
| Product Goal, non-sensitive PBIs, general status | Visible to team and relevant stakeholders. |
| API contracts, architecture decisions | Shared with affected teams using appropriate access controls. |
| Learner data, personal grades, tokens, secrets | Never put in public chat/tickets; redact or use valid synthetic test data. |
| Security incidents | Restricted channels/records; share broader summaries only as needed. |
| Health, personal leave, HR feedback | Protect privacy; share only necessary capacity impact when appropriate. |
| Compliance/contractual records | Follow org retention, classification, and access policies. |

### Psychological Safety Enables Honest Statuses

If someone flagging a blocker gets blamed in front of the team, everyone relabels blockers as "In Progress." If someone asking "what does this rule mean?" is treated as incompetent, they stay silent until integration fails.

Teams should:

- Separate verified facts, hypotheses, and proposals.
- Treat surfacing risks early as helpful behavior.
- Never score individual capability by personal points or online status.
- Discuss defects via system mechanisms and verification.
- Respect critiques from people absent from calls.
- Maintain proper access limits rather than turning transparency into exposing private data.
- Ask and confirm semantics instead of relying on site or cultural stereotypes.

**A system with a polished public board where people fear speaking the truth has no trustworthy transparency.**

## 22. Write So Non-Attendees Understand

Findability alone fails if text relies on jargon, unstated assumptions, or unreadable screenshots.

### Documentation and Announcement Guidelines

- Titles state the **issue or decision**, never just "Update."
- Expand key acronyms on first use.
- Separate **verified facts** from **hypotheses**.
- Link related tests, PRs, PBIs, ADRs, and contracts.
- Use explicit dates and time zones; avoid "yesterday" or "tomorrow" in durable posts.
- Add brief text descriptions to diagrams so assistive-technology users understand them.
- Every action has an owner and completion criteria.
- Include boundaries and context so newcomers do not have to ask everything back.
- Avoid abusing @everyone or rapid micro-pings.
- Provide async input paths for other time zones.

### Avoid Language Bias

A team may select one shared working language for technical decisions, yet must let less-fluent members **ask questions or restate understandings in their own words**. On major decisions, having each group restate what will be built catches semantic drift early.

### Avoid Overly Long Documents Nobody Reads

A 10-line decision log actually used beats a 100-page spec nobody updates. Write **just enough for others to act safely**, adding detail when risk or scope demands it.

## 23. Measure Transparency by Delivery and Learning Ability

Do not measure "transparency" by daily messages or online hours. Use **system-wide** signals:

| Lens | Usable Signals | Avoid Mechanical Misreading |
| --- | --- | --- |
| **Goals** | Sprint Goals deliver meaningful results; progress toward Product Goal. | Do not force 100% easy goals just for green numbers. |
| **Workflow** | Throughput, cycle time, WIP, work item age. | Done ticket count does not equal value or personal productivity. |
| **Dependencies** | Blocked time, PBIs waiting excessively on contracts/decisions. | Do not rank teams "slow to reply" without considering work type and risk. |
| **Decisions** | Time from clear proposal to decision; reopens due to missing context. | Major decisions need not move as fast as trivial ones. |
| **Quality** | Integration bugs, DoD breaches, auth defects, rollback rate. | Never weaken testing to shrink cycle time. |
| **Product feedback** | Time from Done to useful feedback, task success, qualitative notes. | More releases do not prove more value. |
| **Collaboration** | Can newcomers find info; single-person dependency level. | Never turn experience surveys into personal scorecards. |

### Sample Blocked-Time Calculation

A team logs blocked time across 10 completed cross-team PBIs (in working days):

| PBI | Blocked time |
| --- | ---: |
| A | 0.5 |
| B | 1.0 |
| C | 0.0 |
| D | 2.0 |
| E | 1.5 |
| F | 0.0 |
| G | 3.0 |
| H | 1.0 |
| I | 0.5 |
| J | 1.5 |

Total:

\[
0.5+1+0+2+1.5+0+3+1+0.5+1.5=11\ \text{working days}
\]

Mean:

\[
\frac{11}{10}=1.1\ \text{working days/PBI}
\]

This is a **descriptive statistic**, not a guarantee the next PBI will be blocked 1.1 days. Inspect the distribution: one PBI waited 3 days while two did not wait at all. Investigate long waits: unclear contracts, overloaded approvers, or missing leave backups.

**Note:** summing blocked days across PBIs **does not equal project calendar delay** because multiple PBIs run concurrently.

### WIP and Little's Law

In a sufficiently stable system with consistent measurement boundaries, an approximate relationship holds:

\[
\overline{WIP} \approx \lambda \times \overline{CycleTime}
\]

Here \(\lambda\) is **average throughput** in the same time unit. If WIP rises while throughput does not, cycle time tends to lengthen. The formula illuminates flow—**it is not a time commitment for an individual Developer**.

## 24. End-to-End Example: Distributed Team Delivering "Resume Learning"

Suppose a Java learning product is developed by:

- **Product/UX** in Vietnam.
- **Learning Developers** in Vietnam and Europe.
- **Identity, QA, and operations** with members in North America.

This is a pedagogical scenario; it does not prescribe mapping each location to a fixed department.

### Shared Goals

**Product Goal:**

> "Help active learners easily locate interrupted lessons and resume smoothly, with accurate and protected progress data."

**Sprint Goal:**

> "Authorized learners can reopen a video from its saved timestamp across login sessions, with clear behavior when no data exists or an error occurs."

**Out of initial slice:** complex offline sync, AI recommendations, and course-wide analytics. These stay in the Product Backlog for ordering after feedback.

### Linked PBIs

| PBI | Outcome or Contract | Dependencies | Done Criteria |
| --- | --- | --- | --- |
| **LEARN-41** | Save/restore video timestamp across sessions. | Identity token policy, progress storage. | Positive/negative integration tests, DoD. |
| **LEARN-42** | "Resume Learning" entry point for active lesson. | Accurate LEARN-41 data. | Usable UI, accessibility checks, DoD. |
| **ID-12** | Progress permission-check contract. | Identity owner and Learning consumer. | Agreed contract, tests. |
| **OBS-05** | Observe save/read failures without leaking PII. | Telemetry policy. | Appropriate log/metric checks. |

### Cross-Time-Zone Update

~~~text
SPRINT STATUS — YYYY-MM-DD
Goal: Authorized learners reopen videos across login sessions.

DONE:
  ID-12: contract v2 active, negative tests passing.

IN PROGRESS:
  LEARN-41: unit tests passing, integrating with UI.
  LEARN-42: UI code reviewed, awaiting real-API check.

BLOCKED/RISKS:
  OBS-05: telemetry not yet verified PII-free.
  Until met, release is not safe.

DECISION:
  DEC-018: Show "Saved" only after API confirmation.

NEXT:
  Learning/QA complete integration and DoD.
  PO prepares pilot group; hold release until checks pass.
~~~

Teammates elsewhere immediately see **goals, facts, risks, decisions, and next steps**.

### Testable Acceptance Criteria

~~~gherkin
Feature: Resume video across login sessions

Scenario: Authorized learner restores saved position
  Given the learner has access to "Java Lesson A"
  And the system saved position 05:20 for that learner and lesson
  When the learner reopens the lesson in another login session
  Then the video can resume from the saved position per agreed rules
  And does not expose another account's progress

Scenario: Progress save fails
  Given the learner has permission to view the video
  And the progress-writing service cannot complete the operation
  When the app sends the new position
  Then the UI does not falsely report save success
  And displays an appropriate status and error handling

Scenario: Unauthorized progress read
  Given an account not permitted to view another learner's progress
  When that account requests to read another learner's progress
  Then the system denies per policy
  And does not disclose private progress data

Scenario: No saved position yet
  Given the learner is permitted to view the lesson
  And no position was ever saved for that lesson
  When the learner opens the lesson
  Then the video starts from the beginning
  And no restored-position notice is shown
~~~

Gherkin **clarifies behavior**; it does not replace integration, security, performance testing, or an appropriate DoD.

### From Increment to Feedback

Once the Increment truly meets DoD, the team can enable it for an authorized pilot cohort per release policy. Observe:

- Do learners find the "Resume Learning" button?
- Is the restored position accurate across sessions?
- Does the "Saving" indicator cause confusion?
- Are there unauthorized-access bugs, data corruption, or incidents?
- Do learners want offline sync or simply a more visible lesson shortcut?

Findings feed back into the Product Backlog. A pilot report **is not the end of the feedback loop**.

## 25. Anti-Patterns: "Lots of Information" Yet Poor Coordination

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| **Decisions only in DMs** | Absent members build on stale info. | Decision log/ADR with status and links. |
| **Each site keeps its own priority backlog** | Product fractures into competing directions. | Single authoritative Product Backlog. |
| **"90% Done" instead of DoD** | Reports look green while Increment is unusable. | Condition- and evidence-based status. |
| **Every ticket In Progress at once** | Bottlenecks and near-Done items obscured. | WIP control, blocker policy, focus on finishing. |
| **Daily Scrum as roll call** | Developers stop inspecting the Sprint Goal. | Board holds status; event focuses on inspect/adapt. |
| **Long updates to prove activity** | Heavy reading, slow decisions. | Summarize changes, risks, evidence, next actions. |
| **Always meeting on HQ hours** | Other sites excluded from decisions. | Rotate times and gather async input before/after. |
| **No owner on proposals** | Discussions never close. | Assign decision authority, deadline, escalation. |
| **Silence treated as approval** | Risky work ships without authorization. | Distinguish consultation from mandatory sign-off. |
| **Online hours as KPI** | Performative presence, low trust. | Measure flow, quality, outcomes. |
| **Large calls for every issue** | Fragmented focus and higher waits. | Async first; sync tightly where fast decisions matter. |
| **Every message tagged urgent** | Real incidents lost in noise. | Urgency tiers and incident channel. |
| **Blaming people when blocked** | Teams hide risks. | Treat dependencies as workflow problems. |
| **Done before auth checks** | Data leaks or broken releases. | Appropriate DoD and negative tests. |
| **Reporting Done = Released** | Stakeholders think users already have it. | Separate Done, Deploy, Release, Feedback. |
| **Sensitive data inside tickets** | Security and privacy exposure. | Access controls and redacted evidence. |
| **ADRs missing status/effective date** | Unclear which decision applies. | Versions, Accepted/Superseded, owner, scope. |
| **Permanent "temporary" exceptions** | Guardrails permanently eroded. | Record expiry, owner, review trigger. |
| **Shift change without handoff** | Repeated investigation, rising waits. | Evidence, next action, owner, risks. |
| **Goals measured in points/tickets** | Optimizes output count over value. | Anchor to user outcomes and DoD. |

## 26. Two-Sprint Improvement Experiment: Cross-Team Decision Transparency

A team notices PBIs regularly block 1–3 days on API changes. Decisions live in chat, and consumers learn late.

### Hypothesis

> "If every cross-team contract change has an owner, a brief decision log, and contract tests linked from the PBI, information-wait blocked time will drop without increasing post-merge integration bugs."

### Experiment Design

| Element | Illustrative Practice |
| --- | --- |
| **Scope** | Learning and Identity PBIs altering auth contracts. |
| **Changes** | Dependency cards, status-tracked decisions, linked contract tests. |
| **Held constant** | Sprint Goal, DoD, auth testing, org obligations. |
| **Stewards** | Contract owner and flow-improvement facilitator. |
| **Flow metrics** | Contract-blocked time, work item age. |
| **Guardrails** | No rise in integration bugs, auth incidents, or rework. |
| **Qualitative feedback** | Can members across time zones locate decisions and next actions? |
| **Review** | After two Sprints or once enough similar PBIs are observed. |
| **Action** | Keep, simplify, adjust, or revert the policy. |

### What Could Skew Results?

- Different work types or complexity between periods.
- Concurrent changes to pipelines or owners.
- Incident spikes altering capacity.
- Changing how blocked time is logged, breaking consistency.
- Small sample sizes insufficient for causal proof.

**True improvement** is not merely lower blocked time; verify whether Increments reach users sooner, quality stays solid, and decisions improve.

## 27. Sample Working Agreement for a Distributed Team

A brief agreement prevents newcomers from asking "how do we work?" across ten channels.

~~~text
WORKING AGREEMENT — version / effective date / owner

1. GOALS:
   Where do Product Goal and Sprint Goal / flow goals live?
   Who updates priorities? When are changes announced?

2. WORK:
   Primary board, states, WIP, blocked policy, DoD.
   Acceptance criteria and links to Done evidence.

3. DECISIONS:
   Which are local, cross-team, or require approval?
   Where do RFCs/ADRs/decision logs live?
   Proposed/Accepted/Superseded statuses and review milestones.

4. COMMUNICATION:
   What goes async; when do we hold brief syncs?
   Channels for reviews, dependencies, incidents, stakeholder feedback.

5. TIME ZONES:
   Standard calendar time zone; normal contact hours.
   Rotation of awkward calls; rule against after-hours expectations.

6. HANDOFFS:
   Goal, verified status, evidence,
   next action, owner, and risks.

7. RELEASE:
   DoD, CI, release policy, Done/Deployed/Released/Feedback.
   Never skip safety gates to save time.

8. MEASUREMENT:
   Cycle time, WIP, blockers, quality, user feedback.
   Never rank by online time or individual points.

9. IMPROVEMENT:
   When is the agreement reviewed, who updates it, how is it versioned?
~~~

An agreement helps when it is **short, findable, active, and actually used**. If it becomes a form required for trivial actions without guiding decisions, simplify it.

## 28. Case Study Exercise: A Sprint Lacking Transparency

A distributed team builds a **Java tutoring booking** feature. The Product Owner is in Vietnam, Developers span two time zones, and QA and ops are elsewhere. The team claims full Scrum with two-week Sprints.

**Exercise facts:**

1. The Product Goal on a slide says "Become the best learning platform," with no concrete outcome.
2. The Sprint Goal says "Close 25 story points."
3. The board has seven PBIs In Progress and two Done, yet one of the two skipped concurrent-booking tests.
4. The PO changed priorities after a small call without updating the Product Backlog.
5. The API team changed duplicate-booking error responses from HTTP 409 to HTTP 200 with a body error code; UI was not notified.
6. One Developer wrote "backend done," yet the endpoint still has an authorization bug.
7. Teammates elsewhere open chat to 60 messages, unable to tell which is a decision.
8. A production "double booking" incident was posted only in a general channel with no incident owner.
9. A manager asks for online status screenshots every two hours.
10. A build is deployed with the feature flag off; a report claims "released."
11. The team does not track blocked time, cycle time, or work item age.
12. Last Retrospective noted slow reviews, yet nobody owns an improvement.

### Questions

1. Identify at least **six transparency gaps** and their impact on learners or the team.
2. Rewrite the **Product Goal** and **Sprint Goal** around verifiable outcomes.
3. Design a **board** with statuses, blocked policy, and at least one illustrative WIP limit.
4. Which PBI **must not be called Done** without proper tests? Why?
5. Design the API 409/200 decision: owner, consumers, contract tests, status, compatibility plan.
6. Write an **async update** so other time zones know the next action.
7. Design a handoff for the double-booking incident with an emergency channel and proper authority.
8. Distinguish **Done, Deployed, and Released** in this scenario.
9. Pick two flow metrics, two quality guardrails, and one learner outcome.
10. Respond to the online-screenshot proposal using Agile transparency principles.
11. Pick **one small improvement experiment** for next Sprint and data to evaluate it.
12. If the team drops Daily Scrum completely due to time-zone friction while still claiming full Scrum, what needs clarifying?

## 29. Reference Solution Guide

### 29.1. Problems and Goals

| Problem | Consequence |
| --- | --- |
| Vague Product Goal and points-based Sprint Goal. | Unclear which learner experience matters. |
| Marked Done without concurrency testing. | False status, double-booking risk. |
| Backlog order changed in private call. | Time zones build to different priorities. |
| API status changed without decision/contract. | UI could mistake errors for success. |
| "Backend done" before auth checks. | Risk of data leak or unauthorized actions. |
| Chat overload without active decisions. | Later readers guess, creating rework. |
| No incident owner. | Slow response to severe incidents. |
| Feature flag off yet reported released. | Stakeholders assume learners already have it. |
| No flow metrics. | Wait points and WIP stay invisible. |
| Online monitoring. | Encourages performative presence over outcomes. |

**Sample Product Goal:**

> "Learners can book Java tutoring reliably without double bookings or unauthorized access."

**Sample Sprint Goal:**

> "Learners can select a valid slot, book without duplicates even under concurrent requests, and receive accurate confirmation feedback."

### 29.2. Board and Done Criteria

~~~text
Ready -> Develop (WIP <= 3) -> Review (WIP <= 2) -> Verify -> Done

Blocked:
  State cause, evidence, owner, next action, and checkpoint.

Definition of Done:
  - Disallow rule-breaking duplicate bookings under concurrent requests.
  - Enforce authorization checks for actions and viewing schedules.
  - API/UI follow agreed success/error contract.
  - Appropriate integration/regression tests pass.
  - Never report booking success when persistence fails.
~~~

A PBI lacking concurrency tests must be **marked not Done** if that check belongs to DoD or required criteria. Never weaken DoD just to keep reports green.

### 29.3. API 409/200 Decision

- **Source:** versioned API contract owned by the API team, with UI as consumer.
- **Problem:** switching 409 to 200 risks the UI reporting false success.
- **Options:** keep 409 with standard body, or change contract with a safe migration plan; evaluate semantics thoroughly.
- **Authority:** contract-approval owner per org rules, consulting UI, QA, PO, and stakeholders.
- **Verification:** contract tests and acceptance tests for booking conflicts.
- **Status:** Proposed until finalized; Accepted with effective date/version once approved.
- **Rollout:** preserve consumer compatibility or phase versions; monitor errors.

You cannot simply say "changed it" and assume other teams share the same understanding.

### 29.4. Sample Async Update

~~~text
Goal: Learners book accurately without duplicates and get valid confirmation.

Status:
  BOOK-17 is in Verify; concurrent-booking test fails.
  PBI is not Done and not eligible for release.

Blocked:
  API conflict-status contract not yet finalized.
  Links: proposal + failing contract test.

Next:
  API owner and UI consumer align on contract.
  QA adds negative test; Developers fix and verify DoD.

Risk:
  Sprint Goal at risk; PO notified.
  Do not enable feature for learners while quality criteria fail.
~~~

### 29.5. Incidents and Metrics

Double-booking defects must be triaged by severity with an **incident record, coordinator, and dedicated on-call channel**. Handoffs state impact, affected systems, sanitized evidence, current state, and next steps. Do not demand everyone stay online after hours if not on call.

- **Flow:** cycle time Started → Done, blocked time awaiting contracts/reviews, monitor WIP as needed.
- **Guardrails:** zero invalid double bookings, zero unauthorized schedule actions or false confirmations.
- **Outcome:** rate of learners completing valid tutoring bookings in clearly defined tests or live flows.
- **Release:** deployed with flag off **is not Released**; unresolved DoD bugs **are not Done**.

Replace online screenshots with **clear goals, transparent boards, DoD, blocked policies, and flow/quality metrics**.

### 29.6. One Small Improvement Experiment

Two-Sprint trial: every consumer-facing API change must have a **brief decision log, owner, and contract tests linked from the PBI**. Watch blocked time, integration bugs, and practitioner sentiment; preserve security gates and DoD.

If claiming full Scrum, **Daily Scrum is a core event**—15 minutes for Developers to inspect the Sprint Goal and adapt the Sprint Backlog. Formats can adapt and include async prep. Dropping it completely while still claiming full Scrum requires describing actual practices more honestly; an alternative model may work yet is no longer complete Scrum Guide Scrum.

## 30. Self-Check Questions

**Q1.** Does transparency mean everyone must display online status continuously?

**A:** No. Transparency provides accurate, timely, contextualized, retrievable info for decisions within privacy/security bounds—not minute-by-minute presence tracking.

**Q2.** Why is "90% Done" insufficient for other teams to decide next steps?

**A:** It hides what is verified, whether DoD is met, which blockers exist, and who must act. Real status, evidence, and next actions are needed.

**Q3.** Does a goal of "Close 20 points" describe user value?

**A:** No. Points are an optional internal estimation technique; product/Sprint goals should target meaningful, usable outcomes.

**Q4.** What can decisions made in private chat lead to?

**A:** Absent members using stale info, incompatible code, or re-debating the same topic. An authoritative, linked decision record is needed.

**Q5.** Can an RFC in Proposed state count as Approved because nobody objected?

**A:** Not automatically. Authorized owners are required, and for mandatory approvals silence does not grant permission.

**Q6.** When should async comments switch to live sync?

**A:** When repeated misunderstandings occur, fast decisions are needed, or an incident is active. Still record decisions and actions after the call.

**Q7.** What minimum elements belong in a cross-time-zone handoff?

**A:** Goal, verified state, evidence, next step, risks, owner, and response/escalation path.

**Q8.** Must every person answer three fixed questions in Daily Scrum?

**A:** No. Scrum defines the purpose and timebox; the format is flexible. In full Scrum it remains a Developers event, not a management roll call.

**Q9.** Can a merged PBI with failing authorization tests be marked Done?

**A:** Not if it fails DoD. Fix and verify behavior first.

**Q10.** How do Done, Deployed, and Released differ?

**A:** Done means the Increment meets DoD; Deployed means it is on an environment; Released means enabled for specific users. Feedback is observed separately.

**Q11.** Should blocked time be used to rank "which site is slowest"?

**A:** No. Blocked time is a flow signal; inspect work type, authority, urgency, dependencies, and capacity before intervening.

**Q12.** Why is linking an authoritative source better than manual copies?

**A:** Reduces version drift, makes evidence easy to verify, and clarifies current state.

**Q13.** What should happen if two teams interpret "lesson completed" differently?

**A:** Clarify the business-rule owner, record the active decision, and test behavioral examples; adding more tickets alone will not fix divergent meanings.

**Q14.** When an old decision no longer fits, should history be deleted?

**A:** No. Create a superseding decision and preserve old context to explain design history and avoid repeating mistakes.

**Q15.** If meetings drop yet integration bugs rise and newcomers struggle to find decisions, is that an improvement?

**A:** Insufficient grounds to claim improvement. Evaluate flow, quality, and coordination; you may need better documentation or adjusted communication modes.

## 31. Transparency Maintenance Checklist

### Goals

- [ ] Current Product Goal/product objective is easy to find with a clear owner.
- [ ] Sprint Goal/short-term flow goal states user outcomes, not only points.
- [ ] Product Backlog is updated in the primary source when priorities shift.
- [ ] Remote sites understand both top priorities and deliberate exclusions.
- [ ] User feedback has a clear path back to decisions and the backlog.

### Work

- [ ] Authoritative board has clear states and Definition of Workflow.
- [ ] Ready, Started, Review, Verify, and Done share one meaning.
- [ ] PBIs include acceptance criteria and needed verification links.
- [ ] Blocked items state cause, owner, next action, checkpoint, and escalation.
- [ ] WIP controls support finishing work rather than merely starting more.
- [ ] Shared DoD is upheld without silent weakening across time zones or teams.
- [ ] "Nearly finished" percentages are not used as evidence of Done.

### Decisions

- [ ] Cross-team decisions have an authorized owner closing them.
- [ ] Proposed, Accepted, and Superseded are clearly distinguished.
- [ ] Context, options, rationale, scope, and effective date are recorded.
- [ ] Affected parties have a chance to be consulted.
- [ ] Decisions link from backlog items, PRs, contracts, or tests.
- [ ] Silence is not treated as approval when policy requires confirmation.
- [ ] Review triggers exist and change history is preserved.

### Time Zones and Communication

- [ ] Schedules and response milestones specify time zones clearly.
- [ ] Difficult calls rotate or offer fair async commenting.
- [ ] Async updates are brief, evidence-backed, and actionable—not attendance logs.
- [ ] Urgent matters use an incident channel, on-call shift, and authorized owner.
- [ ] Handoffs carry goal, status, evidence, risks, and next actions.
- [ ] Absent members can look up conclusions without reading all of chat.

### Quality and Improvement

- [ ] Done, Deployed, Released, and Feedback Observed are distinguished.
- [ ] Authorization/data tests and relevant risk checks pass.
- [ ] Sensitive data is excluded from tickets or chat lacking proper permissions.
- [ ] Cycle time, WIP, blocked time, and work item age are tracked when useful.
- [ ] Nobody is ranked by online time, message volume, or individual points.
- [ ] Run small improvements, observe outcomes, and keep/revise/revert based on evidence.

Checklists help teams **reduce uncertainty and coordinate better**, not create an approval gate for every tiny update. If a field goes unused or drives no decisions, consider simplifying it.

## 32. Key Takeaways

- **Transparency means accurate, timely, contextualized, findable information**—not policing who is online.
- **Three layers must connect:** user goals, evidence-backed work status, and active decisions.
- **Every info type has an authoritative home**; chat and reports link there rather than keeping conflicting copies.
- **Product Goals and Sprint Goals enable aligned autonomy** instead of ticket or story-point targets.
- **Boards must expose WIP, blockers, dependencies, next actions, and true DoD.** Code complete is not a finished Increment.
- **Decision logs/ADRs need context, options, authority, effective dates, and review triggers**; never confuse Proposed with Accepted.
- **Async excels when structured; sync excels for fast decisions or untangling complex misunderstandings.** Still record conclusions after calls.
- **Cross-time-zone handoffs carry evidence and owners**; never let work become "someone else's problem."
- **Respecting time zones, privacy, language, and psychological safety** empowers people to raise risks early.
- **Scrum anchors inspection/adaptation to goals and DoD; Kanban clarifies WIP/flow; XP builds early testing and integration.** These complement one another toward delivering reliable Increments.
- **Distinguish Done, Deployed, Released, and Feedback Observed** to know what users actually received.
- **Measure improvement via flow, quality, and outcomes**, not chat volume or camera-on minutes.

Good transparency does not force anyone to write more or meet more. It ensures **anyone in any location knows what value the team pursues, where work truly stands, which decisions are active, and what next step to take**. When goals, flow, and decisions tie directly to evidence, distributed teams can deliver software incrementally, learn from early feedback, and continuously improve without sitting in the same room or time zone.
