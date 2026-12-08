# Establishing Working Agreements for Remote Teams

An e-learning platform development team has Developers working across two time zones, a Product Owner who frequently meets with customers in the morning, and a testing specialist working on a flexible schedule. Everyone has strong expertise, yet each Sprint keeps running into hard-to-explain obstacles: a pull request waits two days for feedback, two people modify the same authorization rule, a decision to change an API exists only in a call that absent members do not know about, and an "urgent" message arriving at midnight stresses out the entire team.

The problem does not lie solely in geographic distance or the choice of chat application. The team lacks **clear agreements on how to work together**: when direct interaction is needed, when to write asynchronously, where information serves as the trustworthy source, who needs to participate in decisions, how to handle blockers, and when one can expect others to respond.

A **working agreement (*working agreement/team agreement*)** is a set of practical rules discussed together by the people involved and reviewed regularly. It describes **how the team coordinates to create value, ensure quality, and respect one another's time**. For a remote team, a good agreement creates **predictability** without turning into constant surveillance or forcing everyone to stay online all day.

This lesson belongs to the **Distributed Teams** chapter of the **AGILE_DEVELOPMENT** module. Its purpose is to apply Agile values—communication, collaboration, early feedback, delivering Increments, adaptation, and improvement—in an environment with multiple locations, time zones, and ways of working. An agreement does not replace user stories, the Product Backlog, Scrum, Kanban, or XP practices; it helps those practices **operate effectively in a distributed context**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain how a **working agreement** differs from company policies, employment contracts, job descriptions, or meeting schedules.
- Identify the topics that need alignment: **working hours, time zones, communication channels, urgency levels, response expectations, decisions, work status, quality, and conflict resolution**.
- Distinguish between **asynchronous** and **synchronous** communication, and choose the appropriate mode based on complexity, urgency, and interaction needs.
- Design a schedule with a reasonable **overlap window**, without requiring everyone to be present at all times.
- Write asynchronous messages with sufficient **context, request, reasonable response deadline, and links to information sources**.
- Establish a mechanism for **publishing decisions and keeping history** so that people who did not attend a meeting can still continue working.
- Clarify how to use **boards, WIP, blockers, Definition of Done, code reviews, CI, and pairing** in a distributed team.
- Build an **escalation and on-call incident** policy that differs from messaging any individual urgently outside working hours.
- Organize ways to give feedback, critique, and resolve conflicts with **psychological safety**, confidentiality, and fairness across locations.
- Draft a **short working agreement with a steward, effective date, and review milestone**.
- Measure agreement effectiveness using signals such as **wait time, work item age, cycle time, quality, and outcomes**, without using online status as a productivity metric.

## 2. What Is a Working Agreement and What Is It Not?

### 2.1. Pragmatic Definition

A good working agreement answers common questions:

1. When I need help, **where** do I ask and what context do I provide?
2. When can I **expect a response** without creating pressure outside working hours?
3. Which decisions require direct discussion, **where are they recorded**, and who has decision-making authority?
4. How must a blocked item or one that does not yet meet DoD be **surfaced and handled**?
5. When we disagree, how do we **push back respectfully**?
6. When a real incident occurs, **who receives the alert and which process do they follow**?
7. How do we know whether the agreement is useful, and **when do we change it**?

It is a **commitment to observable collaborative behaviors**, not merely a slogan such as "we must respect one another and communicate well."

### 2.2. Things Not to Confuse

| Concept | Role | Relationship to Working Agreement |
| --- | --- | --- |
| **Legal regulations and organizational policies** | Access permissions, security, working hours, leave, compliance | Mandatory boundaries the agreement must respect; the team cannot waive them |
| **Employment contract / individual performance evaluation** | Employment relationship and formal obligations | A working agreement must not be turned into a scorecard for online hours |
| **Team charter** | Purpose, composition, mission, team context | May contain or link to the working agreement |
| **Working agreement** | Day-to-day coordination and obstacle resolution | Rules that can be experimented with, inspected, and revised |
| **Definition of Done (DoD)** | Mandatory quality standard for an Increment in Scrum | Must be referenced, not replaced by a meeting schedule |
| **Definition of Workflow (Kanban)** | Boundaries, states, WIP, flow policies, and SLE | May serve as the source of flow rules linked by the working agreement |
| **Incident response process** | Triage, responsibilities, communication, recovery | The working agreement only needs to specify how to trigger the right process |
| **Meeting schedule** | Scheduled interaction slots | A small part, not the entire agreement |

**In Scrum, a working agreement is not a mandatory artifact or event defined by the Scrum Guide.** It is a collaborative practice that can support a self-managing, cross-functional Scrum Team.

### 2.3. Not "Sign Once and File Away"

Distributed teams change when:

- A new member joins in another time zone.
- A customer or partner changes response hours.
- A new service needs on-call coverage.
- The testing/CI pipeline changes.
- Release frequency increases or the support model changes.
- An old rule causes more meetings than necessary.

Therefore, a working agreement should have an **effective date, version, co-owners/participants who agreed to it, and a review milestone**. Adjusting it is not failure; it is the Agile way to inspect and adapt.

## 3. Principles for Designing an Agreement

### 3.1. Transparency Instead of Guesswork

In an office, people can sometimes see that a colleague is busy or walk over to ask a quick question at their desk. Remotely, those signals disappear. Instead of guessing:

- Important information is **written in a shared place**.
- Every item has a clear **status and blocker**.
- Decisions include **rationale and who was notified**.
- Response expectations have **clear boundaries**.
- An "outside working hours" status is not interpreted as a lack of commitment.

### 3.2. Asynchronous by Default, Synchronous When It Adds Value

**Async-first** means prioritizing preparing information that can be read and responded to without needing everyone at the same time—not banning meetings or pairing. Some issues need immediate dialogue: conflicting interpretations of requirements, architecture whiteboarding, security risks, product crises, or feedback that is hard to convey in text.

A practical guiding question:

> "Which approach helps the people involved **understand, decide, and continue working** with the least waiting and least interruption?"

### 3.3. Respect Time and the Right Not to Respond After Hours

Remote workers are not automatically available at all times. A sustainable agreement needs to:

- Respect working hours, holidays, and time zone differences.
- Limit expectations for immediate replies on non-urgent matters.
- Never use green online indicators to measure contribution.
- Have backup plans for critical work.
- Clearly separate an **agreed on-call schedule** from **expecting anyone to be on call 24/7**.

### 3.4. Prioritize Outcomes and Quality

A team does not perform better simply by adding more meetings. What matters more is that **user stories are clarified, PBIs meet DoD, defects decrease, users receive value early, and team members can collaborate sustainably**.

### 3.5. Testable and Adaptable

A rule is worth keeping if it answers:

- What specific problem does it reduce?
- What behavior needs to be practiced?
- What exceptions and limits apply?
- What proves the rule is helpful?
- When will the team review it?

Avoid writing "everyone must communicate well" without stating how to recognize **when a decision needs to be documented**.

## 4. Start from the Team's Reality, Not a Ready-Made Template

### 4.1. Map Work and Locations

A short working session can gather:

| Information Group | Questions |
| --- | --- |
| **Product goal** | Who does the team create value for? Which changes must be completed together? |
| **Roles and skills** | Who has which expertise? Which areas does only one person know? |
| **Time zones and schedules** | What regular availability window does each person have? Are there flexible schedules or caregiving constraints? |
| **Bottlenecks** | Which parts frequently wait on reviews, testing, business answers, or access permissions? |
| **Tools and access** | Where are the backlog, source code, decisions, documentation, and alerts stored? |
| **Specific risks** | Private data, payment systems, release windows, product incidents? |
| **What already works** | Which practices should be kept to avoid unnecessary churn? |

There is no need to collect **home addresses, family caregiving schedules, or sensitive personal reasons** from everyone. You only need to understand **coordination capacity and time boundaries voluntarily shared by each person**.

### 4.2. Identify Pain Points with Concrete Examples

Instead of asking broadly "do we communicate well?", ask:

- Which PR waited too long? **Did it wait due to a lack of reviewers or insufficient context?**
- Which decision was interpreted differently? **Where is the source of truth currently located?**
- Which meeting required someone who could not join due to their time zone?
- Which PBI was marked Done even though it failed testing?
- When someone takes leave, does the team know **open work and next steps**?
- Is anyone regularly having to handle non-urgent work after hours?

You can use a **Retrospective or a workshop** with pre-work so everyone has an opportunity to contribute.

### 4.3. Agreements Must Be Co-Created

If a manager writes 40 rules alone and tells everyone to "comply," the agreement easily becomes a one-way control policy. A more collaborative approach:

1. Everyone proposes their own issues and needs.
2. The team groups similar proposals.
3. Discuss trade-offs, especially for those with fewer overlap hours.
4. Select **few but clear** rules.
5. Set a trial duration and a reminder owner for review.
6. Agree on how to handle disagreements and exceptions.

**Not every decision requires a vote.** The team may use consensus, consent, or existing decision-authority mechanisms; what matters is transparency about who is accountable for the outcome.

## 5. Six Steps to Establish a Working Agreement

### Step 1 — State the Purpose

For example:

> "Over the next four weeks, we want to reduce wait times for decisions and reviews, ensure PBIs can reach DoD despite members being across multiple time zones, and avoid creating after-hours on-call expectations."

This purpose is more concrete than "improve remote productivity."

### Step 2 — Identify What Must Be Clear

Prioritize areas currently causing problems:

- Availability schedules and overlap windows.
- Channel rules and urgency levels.
- Structure for help requests.
- Where decisions are recorded and how they are announced.
- Backlog, blocker, and Done status updates.
- Code review, testing, CI, handoffs, and incidents.

### Step 3 — Choose Small, Observable Rules

Poor example:

> "Don't leave PRs hanging."

More useful example:

> "A PR must describe its goal, risks, checks run, and suitable reviewers. If it has not been acknowledged within one working day of the reviewer, the PR author records a blocker on the board and asks in the general dev channel; if it affects the Sprint Goal, Developers discuss how to assign support."

This is **an example policy**, not an SLA suitable for every product.

### Step 4 — Document Exceptions and Priority Levels

For example, a real data-loss incident may require immediate contact with the **assigned on-call responder**; it cannot wait a day like a routine backlog question. Clearly define what counts as **urgent**, who has authority to trigger it, and what is recorded afterward.

### Step 5 — Publish One Easy-to-Find Version

Do not scatter the content across 20 messages. Use **one primary document** linking to:

- Board/backlog.
- Definition of Done.
- Definition of Workflow if using Kanban.
- Coding conventions and CI.
- Decision log/ADR.
- Incident runbooks.
- On-call schedule and onboarding guide.

### Step 6 — Trial and Review

After one or two Sprints or an equivalent period, the team asks:

- Did wait times decrease?
- Are decisions easy to find?
- Are any meetings no longer needed?
- Does any rule create after-hours pressure?
- Did incidents follow the right path?
- Does overlap need adjustment when a new member joins?

```mermaid
flowchart LR
    A["Observe real friction"] --> B["Co-design a few clear rules"]
    B --> C["Record and publish in a shared source"]
    C --> D["Trial in real work"]
    D --> E["Measure quality, wait times, and team experience"]
    E --> F{"Does the rule help?"}
    F -->|Yes| G["Keep and clarify exceptions"]
    F -->|Not yet| H["Revise, simplify, or drop the rule"]
    G --> D
    H --> C
```

The agreement exists to **serve the work and the people**, not the other way around.

## 6. Time Zones: Use a Shared Reference to Avoid Confusion

### 6.1. Do Not Just Write "Meet at 9 o'clock"

If a team spans different regions, "meet at 9" omits at least:

- 9 o'clock in **which time zone**?
- Which calendar day if the offset crosses midnight?
- Is there a **daylight saving time (DST)** shift?
- Does the calendar invite display the right time zone for each person?

Record times using **UTC or a named IANA time zone**, and let the calendar convert to local time. For important dates, include **date, time, time zone, and the offset** as of that date.

### 6.2. Example of Finding an Overlap Window

Suppose two sub-teams work on **illustrative schedules with fixed offsets**:

- Group A: **UTC+7**, illustrative local hours 09:00–18:00.
- Group B: **UTC+2**, illustrative local hours 09:00–17:00.

| UTC Time | UTC+7 (Group A) | UTC+2 (Group B) | Notes |
| --- | --- | --- | --- |
| 08:00 | 15:00 | 10:00 | Both within working hours |
| 09:00 | 16:00 | 11:00 | Suitable for a short meeting |
| 10:00 | 17:00 | 12:00 | Watch out for B's lunch break |
| 11:00 | 18:00 | 13:00 | End of day for A |
| 12:00 | 19:00 | 14:00 | Outside A's assumed hours |

The team can pick **08:00–09:00 UTC** for sessions that require synchronization, if it fits breaks and agreements. **This is not a recommendation that everyone must meet daily.**

The UTC+2 offset in the example is a **fixed assumption**. If real people work in a location with daylight saving time, the offset may shift seasonally; check the calendar on the actual meeting date rather than converting mechanically year-round.

### 6.3. Overlap Hours Are a Scarce Resource

During short overlap windows, prioritize:

- Difficult decisions requiring multiple perspectives.
- Pairing on blocked problems.
- Sensitive conversational feedback.
- Jointly clarifying user stories that lack alignment.
- Scrum events requiring real-time interaction.
- Coordinating incidents or high-risk changes.

Do not fill the entire overlap with status-readout meetings. **Anything that can be read ahead should be prepared asynchronously.**

### 6.4. Fairness Across Time Zones

If one group consistently has to attend late meetings, the agreement can:

- Rotate meeting times when appropriate.
- Allow submitting questions and input beforehand.
- Record conclusions and options after the meeting.
- Use a representative empowered to relay updates without silencing absent members.
- Avoid ad-hoc after-hours meetings outside formal emergency procedures.

Do not treat people in minority time zones as **the ones who must always adjust**. Fairness can mean **intentional sharing of inconvenience**.

## 7. Async-First Is Not Silence

### 7.1. When to Prefer Asynchronous Communication?

Commonly suitable situations:

- Announcing an already-clear plan change.
- Submitting a PR with context and tests.
- Requesting feedback on a proposal with readable documentation.
- Updating blockers and asking for support.
- Summarizing Sprint Review feedback.
- Recording a decision once agreed upon.
- Questions that do not need an answer within minutes.
- Preparing backlog refinement with examples before the discussion.

The benefit is **fewer interruptions and protected focus time**, especially when time zones have minimal overlap.

### 7.2. When Is Synchronous Needed?

- Two people debate across multiple rounds without understanding the same problem.
- An important decision has many conflicting assumptions.
- Pair programming or debugging together.
- Sensitive personal feedback and interpersonal conflict.
- Incidents requiring real-time coordinated action.
- Reviewing a diagram or design impact across multiple specialties simultaneously.

Do not turn async-first into "everything must be resolved via 50 chat messages." When exchange overhead grows, **a short, focused call with a written conclusion** can be more effective.

### 7.3. Rule for Switching from Async to Sync

An example:

> "If a topic has gone through two rounds of Q&A without clarifying assumptions, or is blocking the Sprint Goal, the facilitator proposes a 15–25 minute discussion during overlap hours. Context must be sent beforehand; a written conclusion follows the call."

The two-round threshold is merely a **heuristic**, not an Agile standard. Each team picks a threshold that fits its reality.

### 7.4. Do Not Use Emoji Reactions in Place of Decisions

A "seen" reaction may confirm someone read a message, but it does not necessarily indicate agreement with a decision. For changes affecting data, access permissions, pricing, or APIs:

- Explicitly state the chosen option.
- Identify the decision owner under the actual authority model.
- List who needs to be notified.
- Record next actions.
- State conditions requiring re-evaluation.

## 8. Communication Channel Matrix

Teams should prevent "one issue having four sources of truth." A suggested matrix:

| Information Type | Primary Home | How to Use |
| --- | --- | --- |
| **Product goals and work order** | Product Backlog / work management tool | Each PBI has context, acceptance criteria, and status |
| **Technical discussion on code changes** | Pull request / related issue | Record rationale, verification, review, and direct decisions |
| **Short Q&A, team support** | Topic-based chat channels | Ask questions with links; move important conclusions back to the primary source |
| **Long-lived architecture decisions** | Decision log or ADR | Record choice, context, trade-offs, and review trigger |
| **Operational documentation** | Runbook / managed documentation space | Incident steps, access permissions, and recovery per policy |
| **Work schedules and sync sessions** | Time-zone-aware calendar | State purpose, required attendees, pre-read materials |
| **Sensitive feedback** | Appropriate private channel | Do not put personal criticism into public channels where it causes harm |
| **Real incidents** | Incident channel / on-call alerting tool | Engage on-call responder, log timeline and recovery status |

**Chat channels should not become the sole storage place for a binding decision.** Message history is hard to search, and new joiners may lack access to older history.

### 8.1. Three-Step Channel Selection Rule

1. **Impact and urgency:** routine work, blocker, or real incident?
2. **Information durability:** will others need to look it up weeks later?
3. **Required audience:** who needs to decide, and who only needs to be informed?

Example for a learner-authorization bug: the ticket records impact and reproduction steps **without exposing private data**; the PR records the fix and tests; the incident channel is used if there is an active leak risk; and the backlog is updated with remaining work.

## 9. Response Expectations: Clear, Yet Not 24/7 On-Call

### 9.1. Set "Response Expectations" by Request Type

An **illustrative table for the team to adapt**:

| Request Type | Suggested Channel | Initial Expectation | If No Response Yet |
| --- | --- | --- | --- |
| **Routine question, non-blocking** | Ticket or topic chat | Acknowledge within roughly one working day of the recipient | Add more context, follow up at next coordination cadence |
| **PR needing review to finish a PBI** | PR + board | Reviewer acknowledges within one working day per agreed schedule | Surface blocker on board, find a qualified backup reviewer |
| **Decision affecting Sprint Goal** | Ticket + team channel | Discuss in the nearest suitable overlap window | Developers/PO adjust plan and participants |
| **Severe production incident** | Incident alert per on-call roster | Per on-call policy and incident severity | Escalate to next tier in runbook |
| **Leave / absence notice** | Calendar / work status | Announce ahead of absence when possible | Backup owner takes over handed-off work |

A "response" can mean **received, when it will be handled, or who else is needed**—not necessarily full resolution on the same day.

### 9.2. Count by the Recipient's Working Hours

A message sent at 18:30 in the recipient's time zone should not automatically be judged late if there is no reply by 08:30 the next morning. For flexible schedules, agree on **a practical public availability window**, without forcing individuals to justify every personal break.

For example:

> "Normal questions: acknowledge within one working day based on posted availability; no expectation to reply after hours. If genuinely urgent, follow the incident process instead of using @all."

### 9.3. Urgency Must Be Based on Impact, Not Formatting

A message containing **URGENT** does not automatically make an issue an incident. Define:

- Is there risk of data loss/exposure, service outage, or severe user impact?
- Is there a compliance deadline or real-time transaction impact?
- Is there a safe temporary mitigation?
- Who has authority to declare severity and page the on-call responder?
- How must decisions and events be logged?

Avoid overusing @everyone for routine questions, as it dilutes the signal of genuinely urgent alerts.

## 10. Actionable Asynchronous Message Template

A useful message provides enough facts so a teammate in another time zone **does not have to wait an extra round just to ask clarifying questions**.

### 10.1. General Template

```text
[Topic / PBI / Link]
Context: what are we doing and toward what goal?
Current state: what has been tried/checked, and what were the results?
Issue or decision needed: what is the specific question?
Proposed options: A/B and trade-offs if already identified.
Impact / deadline: which item is blocked; when is a response needed?
Who needs to respond: who has the information or decision authority?
If no response yet: what safe work can still continue?
```

Not every short message needs all eight lines. **Information depth should match the cost of misunderstanding.**

### 10.2. Vague Message vs. Actionable Version

**Vague:**

> "API has an issue. Someone look at this right away please."

**Actionable:**

> "PBI LP-42 – 'Resume lesson': integration test where account B reads account A's progress is failing at endpoint `GET /learning-progress/{id}`. I checked the policy unit tests (passing) and reproduced the bug in staging without using real user data. I suspect `learnerId` is being read from the request instead of the session; I need someone familiar with authentication to pair during tomorrow's overlap window. PR and test results are linked in the ticket. This item is currently blocked and I will add test cases A/B in the meantime."

The second message helps the recipient **understand the need, risk level, and next step** even when replying hours later.

### 10.3. Distinguish "FYI" from "Action Required"

A small, helpful convention:

- **FYI:** informational only; no response needed unless you spot a risk.
- **Input requested:** feedback needed before an appropriate milestone.
- **Decision requested:** authorized person needed to choose an option.
- **Blocked:** cannot safely proceed with this piece of work.
- **Incident:** goes through the on-call incident channel, not a normal ticket.

Do not rely solely on emojis or text color to convey **mandatory information** that assistive-technology users might miss.

## 11. Documentation and Decisions: One Easy-to-Find Source of Truth

### 11.1. Why Verbal Decisions Get Lost

Suppose during a call three people decide **to enforce course access checks in the backend rather than the frontend**. Two absent members continue updating the API under the old assumption. Without a written conclusion, the same team can build two conflicting designs.

A decision record source should contain:

- Problem and context.
- Options considered.
- Chosen option and rationale.
- Impact, risks, and assumptions.
- Person or group accountable for the decision.
- Effective date and conditions for review.
- Links to related PBIs/PRs or documentation.

### 11.2. Short Decision Record Template

```text
Decision ID: DR-07
Topic: Identity source for the learning progress API
Context: client may send untrusted learnerId
Choice: extract identity from server-side authentication mechanism;
        authorization policy uses the same authenticated learnerId
Rationale: prevent cross-account progress access and reduce endpoint divergence
Impact: API update, account A/B tests, legacy data check
Participants: Developers, security specialist as needed, PO on behavior
Decided by: person/group delegated design authority per policy
Effective date: date recorded in document
Review when: authentication mechanism or API contract changes
Links: related PBI, PR, tests, and security guidelines
```

This template is an example, not a mandatory format. A minor variable rename rarely needs an ADR; decisions affecting multiple modules or hard to reverse are worth documenting thoroughly.

### 11.3. After a Meeting, Absent Members Must Still Be Able to Proceed

After a meeting that yields decisions:

1. Record the **conclusion and owner of next steps**.
2. Record what remains unclear.
3. Link it to the ticket/board.
4. Notify the right audience, avoiding broadcasting to the whole organization unnecessarily.
5. Allow absent members to raise new impacts within an agreed response window.

**A meeting recording does not replace a readable decision.** A 60-minute video is inefficient to search and can pose privacy risks; appropriate recording and consent policies are required.

## 12. Scrum Events in a Remote Team

### 12.1. Keep the Purpose of Scrum Events, Not Turn Them into Status Reports

If the team uses Scrum:

- **Sprint Planning** clarifies why the Sprint is valuable, which PBIs can be completed, and how to get the work done.
- **Daily Scrum** is a 15-minute event for Developers on every working day of the Sprint to inspect progress toward the Sprint Goal and adapt the Sprint Backlog.
- **Sprint Review** inspects the outcome with stakeholders and adapts product direction.
- **Sprint Retrospective** examines ways to increase quality and effectiveness.
- **Refinement** is an ongoing activity to clarify the Product Backlog, not a separate timeboxed official event in the Scrum Guide.

Do not cram every detail into one call just because overlap hours are limited.

### 12.2. Daily Scrum When Time Zones Barely Overlap

Supporting practices:

- Pick a brief synchronous slot within a reasonable overlap window.
- Have Developers update the board beforehand so the event focuses on **the plan and impediments**.
- Hold deep technical discussions after the Daily Scrum with only the relevant people.
- Record meaningful plan adjustments in the Sprint Backlog.

**A thread of "what I did yesterday, what I'll do today" messages does not automatically fulfill the purpose of Daily Scrum** if Developers are not jointly inspecting progress and adapting their plan. Teams using Scrum must protect the purpose and requirements of the event while choosing a suitable format.

If a team's time zones have virtually no overlap, that is a **real organizational impediment** requiring a conversation about Scrum Team structure, working schedules, or coordination model—do not simply label any async update feed "Daily Scrum."

### 12.3. Sprint Planning Does Not Start from a Blank Call

Before the meeting:

- The PO prepares Product Backlog ordering and goals to discuss.
- Developers review context, risks, dependencies, and expected capacity.
- Questions answerable beforehand are written on the PBI.
- People unable to join part of the session have a way to submit context ahead of time.

During the meeting, focus on deciding the **Sprint Goal, feasible work, and how to start**. Afterward, the Sprint Backlog is clear to members in other locations.

### 12.4. Sprint Review Needs Two-Way Feedback

A video demo is insufficient if the team merely presents slides and ends the call. Instead:

- Share a usable Increment under appropriate conditions.
- Ask stakeholders to share usage scenarios, business impact, and external changes.
- Let absent stakeholders submit feedback through an agreed channel.
- Record new questions and options in the Product Backlog.

**Sprint Review is not a release approval gate**, nor is it a showcase for individuals to present their personal work.

### 12.5. Retrospective Creates Real Space for Improvement

Remote teams need mechanisms so quieter members or those outside the dominant time zone can speak up:

1. Allow writing individual input before the meeting.
2. Group themes without blaming individuals.
3. Discuss impacts and what can be changed.
4. Pick at most a few feasible experiments.
5. Assign a steward and a review milestone.
6. Publish outcomes somewhere easy to find.

For sensitive topics, do not default to putting every piece of feedback verbatim on a public board; respect policies and participant safety.

## 13. Boards, WIP, and Making Blockers Visible

### 13.1. The Board Is for Viewing Work, Not Monitoring People

An example workflow:

```text
Product Backlog -> Ready -> In Progress -> Review -> Verification -> Done
                              ____________ WIP ___________/
```

The team agreement can link to the **Definition of Workflow (Kanban)** and clarify:

- Where do Start and Finish sit?
- When does a PBI transition states?
- How is Blocked marked?
- Which columns or whole system do WIP limits apply to?
- Does the Done state truly tie to DoD?
- Who coordinates when WIP is high or an item ages?
- What exceptions apply for urgent intake?

The board does not need an "online users" column or keystroke-hour counters.

### 13.2. Blockers Must Not Disappear When the Owner Is Off

An illustrative rule:

> "When a PBI is blocked for a noticeable portion of a working day, the person handling it records the blocker, impact, and needed support on the board; when going on leave or ending a shift, record the next step and who can pick it up."

Specific thresholds are chosen by the team based on service type. The key is **enough information for work to continue**, not minute-by-minute logging.

### 13.3. When WIP Rises, Prioritize Finishing

Distributed teams easily start new items "so nobody sits waiting." Yet doing so can congest review, QA, and integration.

When the board shows many items waiting:

- Check the oldest item and its relation to the Sprint Goal.
- Ask who can pair, test, or review to move the item to Done.
- Stop pulling new work when WIP policy requires it.
- Choose smaller slices and integrate early.
- Communicate forecast adjustments to stakeholders.

**WIP limits are a system-wide collaboration mechanism**, not an individual control target.

## 14. Code Review, Pairing, and Quality in Distributed Teams

### 14.1. Collective Code Ownership Needs Understandable Trails

In XP, **collective code ownership** enables Developers to improve needed code according to team standards, reducing dependence on the original author. Across distance, that requires:

- Consistent coding conventions.
- A reliable test suite.
- CI running on relevant changes.
- PRs describing intent and risks.
- Module-familiar peers available to pair or assist with reviews.
- Appropriate access permissions and approvals for sensitive areas.

**Anyone being able to contribute code fixes does not mean anyone can bypass quality checks or security permissions.**

### 14.2. Async-Friendly Pull Request Template

```text
Goal / PBI: learner opens the exact in-progress lesson
Key changes: update policy selecting progress by account
Out of scope: no expansion to multi-device sync
Risks: A/B access permissions, legacy progress data, client API
Verification: unit tests, API integration tests, CI
How to test: test link / suitable environment
Reviewers needed: backend familiar with authentication, API tester
Decision needed: keep backward compatibility for legacy field?
If help is needed: ticket link and proposed overlap window
```

That way a reviewer in another time zone can evaluate the PR **without opening a call just to ask what the PR is about**.

### 14.3. Remote Pair Programming

Pairing can happen via screen sharing or collaborative coding tools, with care for:

- Picking a concrete problem and appropriate duration.
- Stating the goal and how to recognize completion.
- Swapping driver/navigator roles when helpful.
- Using the same tests/CI to verify.
- Recording key decisions after the session.
- Avoiding sharing screens that expose secrets or unnecessary personal data.

A good pairing session is not **the senior drives and talks while the newcomer only watches**. Both should have room to ask questions, explain, and build reusable knowledge.

### 14.4. Do Not Turn Review into a Single Expert's Queue

If every PR requires one specific person's approval regardless of low risk, that person becomes a bottleneck whenever they take leave. The team can:

- Classify reviews by risk.
- Cultivate qualified backup reviewers.
- Use pair reviews for complex areas.
- Automate formatters/linters so humans focus on behavior.
- Document shared technical decisions to reduce dependency.
- Keep mandatory specialist approvals for data, payments, and safety.

**Review time should be observed alongside quality**, never using merge speed as an excuse to skip necessary checks.

## 15. Cross-Time-Zone Handoffs: Send Context Ahead of People

### 15.1. When Is a Handoff Needed?

*Handoffs* are especially important when:

- One person ends their workday before someone in another time zone starts.
- An incident needs continuation across an on-call rotation.
- Multiple specialties collaborate on one PBI.
- A reviewer spots an issue the author cannot immediately address.
- A member goes on leave or switches tasks.

Handoffs do not mean **work must always be passed sequentially across time zones**. Too many handoffs increase wait times and lose context. For work requiring deep shared design, direct pairing may be better.

### 15.2. Six-Item Handoff Template

```text
Item and goal: LP-42 – enforce correct progress access permissions
Current status: PR open, A/B tests still red
What was checked: policy unit tests green; API integration test failing
Hypothesis / risk: learnerId is taken from request instead of session
Next safe step: inspect authentication gateway and add tests
Support needed / stakeholders: backend reviewer, security if contract changes
Links: ticket, PR, CI results, decision record
```

Never put tokens, credentials, or real learner data in handoff notes.

### 15.3. Avoid Promising "Follow-the-Sun" Before Conditions Are Met

*Follow-the-sun* can sustain progress across time zones if work is **clearly partitioned, verifiable, and low on live-discussion dependencies**. But if each group spends two hours re-learning context and fixing handoff mistakes, the system is merely adding transfer overhead.

Before adopting this model, ask:

- Are tests and documentation strong enough?
- Is the next path clear?
- Are access permissions properly provisioned?
- Is there an explicit receiving owner?
- How are unexpected failures escalated?
- Does it force anyone to work after hours regularly?

## 16. Decisions and Self-Management: Who Needs to Be Involved?

### 16.1. A Self-Managing Team Does Not Mean Everyone Approves Everything

In Scrum, **Scrum Teams are self-managing**: they decide internally who does what, when, and how to create value within Scrum boundaries. The **Product Owner** is accountable for ordering the Product Backlog and maximizing product value; **Developers** are accountable for creating an Increment that meets DoD; the **Scrum Master** is accountable for Scrum effectiveness and supporting the team.

A working agreement should help people know:

- Who receives Product Backlog prioritization decisions.
- Who owns technical implementation and task breakdown decisions.
- When security, data, or operations specialists must be involved.
- Who is authorized to release or act on production per policy.
- Who only needs to be informed after a decision.

**Do not turn everything into a team-wide vote**, especially when feedback is needed while time zones do not overlap.

### 16.2. State Feedback Deadlines Clearly When Needed

An asynchronous decision example:

> "Proposal to rename field `lastLessonId` to `resumeLessonId` in API v2. Client impact and compatibility plan are described in the ticket. API consumers please comment before 09:00 UTC Thursday. If unresolved risks remain, we will hold a 20-minute call; the delegated decision owner will publish the final choice."

**An expired feedback window does not automatically mean everyone agreed**, especially for people on leave or decisions with mandatory approval rules. Follow the agreed decision-authority mechanism.

### 16.3. Reversible vs. Hard-to-Reverse Decisions

You do not need the same level of ceremony for:

- Renaming a variable inside a tested module.
- Changing a public API contract.
- Migrating user data.
- Switching authentication mechanisms.
- Changing data retention policies.

The harder to reverse or higher the risk, the more **evidence, review, and recorded trade-offs** are needed. Async-first must never be used to bypass legitimate controls.

## 17. Psychological Safety and Handling Disagreements Across Rooms

### 17.1. Text Easily Misrepresents Tone

A terse remark like "This design is wrong" can be read as judging the person rather than critiquing the approach. When communicating in writing:

- State **concrete observations**.
- Explain impacts, risks, or tests demonstrating the issue.
- Ask about assumptions you may not understand.
- Propose a way to verify.
- Use private channels for sensitive personal feedback.
- Avoid inferring motives from slow replies.

Examples:

| Hard-to-Collaborate Feedback | More Helpful Version |
| --- | --- |
| "You don't understand this code." | "The API path doesn't check account A/B yet; shall we add an integration test before merging?" |
| "Why are you only replying now?" | "This is blocking the PBI. Can we agree on a backup reviewer or time-zone-appropriate response window?" |
| "Writing docs like this is useless." | "The decision record is missing why option B was rejected; can we add that so the next shift understands?" |
| "Everyone must turn on their camera." | "This session needs active interaction. We can use voice, chat, or the shared board, respecting everyone's connection constraints." |

### 17.2. Set Rules for Tense Moments

An agreement can state:

1. Avoid personal attacks in public channels.
2. Switch to facilitated direct conversation when text creates persistent misunderstanding.
3. Summarize points **agreed upon** and **still in disagreement**.
4. Use evidence and decision criteria rather than individual seniority when appropriate.
5. If unsafe behavior, harassment, or discrimination is involved, use **organizational protection and reporting processes** instead of forcing people to mediate informally.

**Psychological safety does not mean no critique or no accountability.** It helps team members speak honestly about risks and mistakes early enough.

### 17.3. Never Force People to Disclose Private Circumstances

A member may decline video due to bandwidth, home privacy, personal reasons, or accessibility. The agreement should focus on **participation capability and session outcomes**, never treating camera-off as lack of commitment.

## 18. Inclusion, Accessibility, and Security

### 18.1. Include People with Different Working Conditions

Consider:

- Ability to read and respond across multiple time zones.
- Uneven network quality.
- Users of assistive technology, captions, or keyboard navigation.
- Language differences and speaking confidence on calls.
- Local holidays and working schedules.
- Caregiving responsibilities or validly agreed other commitments.
- New members unfamiliar with acronyms and historical context.

Recording clear conclusions, providing summaries, and not locking information inside videos helps more people **without needing to know their private reasons**.

### 18.2. Security Principles in Remote Collaboration

- Never paste secrets, tokens, or passwords into chat or PRs.
- Never use real user data in screenshots without authorization.
- Do not record all meetings by default.
- Protect document links with appropriate access controls.
- Do not move internal documents to personal services against policy.
- During pairing screen-sharing, check which windows and data will be visible.
- Use organization-required devices, VPNs, and access workflows.
- Revoke access when roles change or members leave per policy.

**A team agreement cannot override security and privacy policies.** Code handling sensitive data requires review and verification proportionate to risk.

### 18.3. Meeting Recordings and AI Summaries Need Boundaries

If using meeting recording or AI summary tools:

- Check organizational policy and consent requirements.
- Know where data is stored, who can view it, and retention limits.
- Never feed secrets or private data into unauthorized tools.
- Have participants confirm important decisions, as automated summaries can be wrong.
- Ensure those who cannot use the tool can still access conclusions.

Automated transcripts or summaries **are not an unverified source of truth**.

## 19. Real Incidents vs. Routine Requests Need Two Separate Paths

### 19.1. Distinguish "Blocked" from "Service Incident"

Examples:

- **Development blocker:** waiting on API details to finish a PBI; needs support during working hours or overlap.
- **Production incident:** signs that account A's progress is exposed to B; requires activating user-protection workflows and the assigned on-call responder.
- **Urgent business request:** a stakeholder wants a button label changed before a presentation; assess goal and priority—not automatically an incident.
- **Systemic risk:** CI fails to run due to a broken runner; impact depends on delivery capability and may need infrastructure support per policy.

Using one "urgent" label for everything causes **alert fatigue** and slows response to real incidents.

### 19.2. Escalation Agreement Template

```text
1. Discoverer assesses impact without exposing sensitive data.
2. If it meets severe incident criteria:
   - trigger the incident channel and assigned on-call responder;
   - provide system, timestamp, symptoms, and impact;
   - follow the runbook to mitigate impact and protect data.
3. Incident coordinator logs timeline, decisions, and action owners.
4. If shift handoff is needed, hand over with clear status and next steps.
5. After recovery, clarify root causes and appropriate preventive measures.
6. If it is only a normal blocker, use the board/support channel during working hours.
```

This is a **communication-organization template**, not a sufficient technical procedure for every incident. Real systems must follow the organization's incident-response plan and legal obligations.

### 19.3. On-Call Rotations Must Be Assigned and Sustainable

If a product requires after-hours support:

- Maintain a clear on-call schedule and backup responder.
- On-call responders know which impact levels require action.
- Necessary access permissions and runbooks are in place.
- Compensatory rest or organizational policies are established.
- Shift handoffs and unreachable-responder procedures exist.
- Do not default on-call duty to "whoever wrote the module."

**24/7 asynchronous availability from the entire team is not a requirement for doing Agile.**

## 20. Complete Working Agreement Template to Adapt

This section is an **illustrative agreement template** for a Scrum Team building a learning platform. Times and thresholds are not mandatory standards. Real teams must agree on them, check organizational policies, and substitute appropriate conditions.

### 20.1. Version Metadata and Purpose

```text
Name: Working Agreement – Learning Platform Team
Version: 1.0 (trial)
Effective: starting next Sprint
Purpose:
  - reduce wait times in review/verification;
  - make decisions and blockers transparent across time zones;
  - keep Increments meeting DoD;
  - protect rest hours and reduce unnecessary alerts.
Participants: entire Scrum Team
Review steward: rotating team member chosen by the team
Review date: after two Sprints at Retrospective
Scope: product work and team collaboration
Limits: does not replace access permissions, org policies, or DoD
```

### 20.2. Operational Clauses

| ID | Illustrative Behavioral Agreement | How to Verify |
| --- | --- | --- |
| **WA-01** | Availability schedules by time zone are shared as needed; no replies expected after hours | New joiners know suitable windows; no pressure to answer non-urgent pings off-hours |
| **WA-02** | Use UTC in shared invites; calendars display local time; review when DST shifts | No missed meetings due to time-zone confusion |
| **WA-03** | Routine questions are logged on tickets/topic channels with clear context and asks | Recipients do not have to ask multiple clarifying rounds |
| **WA-04** | Routine questions are acknowledged within roughly one working day of recipient; Sprint Goal blockers are flagged clearly | Reduced unacknowledged wait times |
| **WA-05** | Durable decisions are recorded in the decision log and linked to PBIs | Absent teammates can continue working |
| **WA-06** | Board reflects real state; blocked items stay visible; Done complies with DoD | No "fake Done" items or hidden blocked work |
| **WA-07** | PRs state goal, tests, and risks; reviewed per risk policy with backups when appropriate | Review wait drops without defects rising |
| **WA-08** | During overlap, prioritize interactive work; send pre-reads before, write conclusions after | Short meetings with clear decisions and actions |
| **WA-09** | Production incidents use the incident channel and on-call roster; never @all for routine blockers | Critical alerts reach the right person |
| **WA-10** | Critique targets behaviors and evidence; switch to live dialogue when text causes misunderstanding | Members feel safe raising risks; conflicts resolve |
| **WA-11** | Never share secrets/private data in chat, PRs, or calls; record only per policy | Security and privacy maintained |
| **WA-12** | After two Sprints, inspect blocked item age, review time, quality, and team feedback to adjust | Agreement evolves rather than becoming a dead document |

### 20.3. Channels, Overlap Windows, and Exceptions

```text
Authoritative channels:
- Backlog/board: goals, work, status, blockers
- PR/issue: technical changes, tests, reviews
- Decision log/ADR: durable decisions and rationale
- Team channel: short Q&A linking back to authoritative sources
- Incident channel: real incidents per runbook
- Calendar: sync schedule and leave/absence as needed

Sync hours (illustrative):
- Display time zones: UTC and local time
- Shared sessions mainly scheduled in 08:00–09:00 UTC overlap
- Do not assume daily meetings filling the entire overlap
- If scheduling outside someone's hours, discuss suitable options

Expectations:
- Routine work: initial response within recipient's working day
- PRs: reviewer states when they will look, or delegates to backup
- Blockers: visible on board with impact and needed support
- Incidents: follow on-call roster and severity, not normal chat rules

Exceptions:
- Leave or illness: update status and hand off as appropriate
- Incidents: follow runbook, log decisions/timeline with access control
- Security/compliance rules: always take precedence
```

### 20.4. What Does Not Belong in the Template?

The template does not require:

- Turning cameras on in every session.
- Being online during the manager's hours.
- Replying to chat within minutes.
- Screenshots or hourly reports to prove work.
- Unanimous team approval for every technical decision.
- Skipping reviews/CI to "improve response time."
- Sharing detailed personal schedules.
- Calling someone unannounced after hours regardless of on-call duty.

**Teams must adapt the template together**, rather than copying it verbatim and judging people against unagreed thresholds.

## 21. End-to-End Scenario: Working Across Two Time Zones

All names, dates, and numbers in this section are **fictional for learning purposes**, not data from a real company.

### 21.1. The Team and the Problem

A Scrum Team developing a coding learning platform consists of:

- **Product Owner:** typically discusses product requirements during UTC+7 hours.
- **Two backend Developers:** UTC+7, handling learning progress data flows and authentication.
- **Two frontend/integration Developers:** UTC+2, handling UI and API integration.
- **One testing specialist:** flexible schedule, collaborating with Developers.
- **Scrum Master:** supports the Scrum Team in removing impediments and improving collaboration.

Over the past three Sprints:

- Two different places check learning progress permissions differently.
- PRs frequently wait for reviewers in the other time zone.
- An API decision was only spoken on a call.
- The word "urgent" appeared in both routine questions and incidents.
- Several members felt obligated to keep chat open all evening.

### 21.2. Illustrative Baseline Data

| Signal | Fictional Observation |
| --- | --- |
| Median cycle time of Done PBIs | 8 calendar days |
| Oldest open PBI work item age | 15 days |
| PR wait for initial feedback | Median ~2 working days |
| Clarifying follow-ups needed due to missing context in one week | 9 recorded cases |
| New access-permission data incidents | 1 case needing handling |
| Team feedback | Many non-urgent messages arrive after hours |

These metrics only point to **opportunities to investigate**. One cannot conclude that all delays stem from remote work or any individual.

### 21.3. Agreement Design Workshop

Before the call, everyone writes down:

- Top friction points from the week.
- Windows when they can participate effectively in discussions.
- What they need from technical decisions.
- Work that should not be interrupted.
- Ideas to reduce waiting while protecting quality.

During overlap, they pick **four priorities**:

1. One authoritative source for API and data decisions.
2. A PR template and qualified backup reviewers.
3. Blocker/response rules separate from incident rules.
4. Fewer status-readout meetings; use the board before interacting.

### 21.4. First Week of Application

PBI **"Resume lesson with proper authorization"** requires an API change. Developers write the ticket with:

- User story and acceptance criteria.
- Account A/B edge cases.
- Expired course-access condition.
- Explicit exclusion of multi-device sync.
- Legacy client compatibility risk.

A UTC+2 frontend Developer posts the new field proposal asynchronously before overlap. UTC+7 backend Developers read it beforehand and prepare two options. The team holds a short call to finalize the design, then records a decision record. **Absent members do not have to rely on memory or a video recording to know the decision.**

### 21.5. Two-Shift Reviews Without After-Hours Pressure

A backend Developer creates a PR with A/B tests and a description. At the end of the UTC+7 shift, the ticket notes:

> "PR ready for review; unit and API tests ran; one open question on client compatibility. UTC+2 folks can review during their working hours; if a security decision is needed, suggest pairing in tomorrow's overlap. No reply needed tonight."

A UTC+2 Developer reviews during their working hours, notes a contract issue, and does not merge while mandatory checks remain unmet. The next day they coordinate verification and complete the PBI per DoD.

**Speed comes from clear context and solid verification, not from someone staying up late.**

### 21.6. A Real Incident Takes a Different Path

Suppose the system detects a risk where learner B can read learner A's progress. This is a privacy risk; the team does not leave the ticket "until tomorrow because of async-first."

Per organizational policy:

1. Activate the incident channel and assigned on-call responder.
2. Assess scope, mitigate impact, and protect data.
3. Log events and decisions in a suitably access-controlled place.
4. If a shift handoff is needed, hand over full status.
5. After recovery, evaluate technical root causes and improve tests/conventions.

This **does not create an expectation that every Scrum Team member is online 24/7**.

### 21.7. Retrospective After Two Sprints

A fictional post-trial table:

| Signal | Baseline | After Trial |
| --- | ---: | ---: |
| Median cycle time of Done PBIs | 8 days | 6 days |
| Max age of open PBIs | 15 days | 11 days |
| PR wait for initial feedback | 2 working days | 1 working day |
| Context-missing follow-up rounds/week | 9 | 4 |
| Recorded regressions in period | 1 | 1 |

There are **positive signals**, yet one cannot claim the working agreement was the sole cause. The team might also have split PBIs smaller, stabilized CI, or avoided major incidents. Check:

- Were the PBI types comparable?
- Did DoD remain unchanged?
- Was data recorded consistently?
- Do people across time zones feel less pressure?
- Were quality and users adversely affected?

A pragmatic conclusion:

> "Keep decision records and the PR template because the team finds them helpful. Try cutting one more status meeting by moving content to the board; keep monitoring blockers and regressions for two more Sprints."

## 22. Onboarding and When a Member Is Absent

### 22.1. The Working Agreement Is a Map for Newcomers

A newcomer to a distributed team needs to know:

- The product goal and who the users are.
- Working hours and reasonable ways to reach teammates.
- Where the board and backlog live.
- What counts as Start, Blocked, and Done.
- How to run tests and open a PR.
- Where technical decisions are stored.
- When pairing or specialist review is needed.
- The incident process and who is authorized to access data.
- How to propose changes to the agreement.

A **buddy** can help during the first few weeks. Newcomers should not have to deduce every rule from chat history.

### 22.2. Leave Requires Risk-Based Handoff

A pre-absence checklist:

- Unfinished PBIs and their latest status.
- Pending decisions.
- Risks to watch and failing tests.
- Capable backup contacts when truly needed.
- Permissions and on-call duties adjusted on the schedule.
- Dates when the absent member **cannot respond**.

Never expect someone on leave to remain available. A healthy system **continues operating when a member is away** thanks to shared knowledge and proper escalation paths.

### 22.3. Organizational Distribution Differs from Intra-Team Distribution

If multiple Scrum Teams work on one product, coordination may require:

- One shared Product Goal, Product Backlog, and Product Owner per the *Scrum Guide* if they are truly Scrum Teams on one product.
- One shared **Definition of Done** for the same product.
- API/contract agreements and cross-team integration practices.
- Dependency handling that avoids unbounded queues.
- Decision sources accessible to relevant teams.

Each team may still keep its own working agreement for hours and communication; however, **local agreements must not contradict shared quality constraints**.

## 23. Measuring Agreement Effectiveness Without Surveilling People

### 23.1. Signals Worth Tracking

| Signal | Question to Answer | Limitations |
| --- | --- | --- |
| **Work item age** | Is any PBI open too long and needing support? | Does not reveal root cause without reading blockers |
| **Cycle time** | Has time from Start to Done shifted? | Affected by PBI size and work type |
| **WIP** | Is the team opening too many parallel items? | Must include blocked items, never hide them |
| **Throughput** | How many PBIs truly reach Done per period? | Item count alone does not measure value |
| **Review/decision wait time** | Are communication bottlenecks shrinking? | Must separate active work from waiting |
| **Missing-context follow-ups** | Are message/doc templates helping? | Qualitative signal; recording habits can vary |
| **Regressions / incidents** | Was quality traded off for speed? | Frequency depends on traffic and reporting |
| **Team feedback on focus** | Are interruptions and after-hours pressure dropping? | Requires safe inquiry, not inference from online hours |
| **User outcomes** | Does the Increment improve user experience? | Cannot be inferred from chat/board alone |

### 23.2. Metrics Not to Use for Individual Ranking

Avoid single-number individual quotas such as:

- Hours marked "available" or green chat dots.
- Messages sent per day.
- Meetings attended.
- Camera-on frequency.
- Minute-by-minute message response times ignoring work schedules.
- Commits or tickets Done per person.

Such metrics incentivize **performative busyness, constant interruptions, and avoiding hard work**, running counter to delivering valuable software.

### 23.3. Contextual Before–After Evaluation

A working agreement experiment should record:

1. Initial observed problem.
2. Specific rule change.
3. Expected signals of improvement.
4. Guardrails that must not degrade.
5. Potential confounding factors.
6. Review milestone and post-trial decision.

**No meeting is good just because it starts on time; it is good when it helps the team decide, coordinate, and deliver software more reliably.**

## 24. Four-Week Adoption Plan

| Week | Goal | Practical Activities | How to Know Progress Was Made |
| --- | --- | --- | --- |
| **1 — Observe** | Identify distribution friction and existing strengths | Gather examples of review waits, lost decisions, unfair meeting hours, hidden blockers; set baseline | 3–5 concrete problems and clear goals identified |
| **2 — Co-create agreement** | Pick few, workable rules | Overlap workshop; align channels, hours, response expectations, decisions, PR/DoD, and incidents; publish v1 | Everyone knows where to find the doc, agrees to trial it, and understands exceptions |
| **3 — Trial on real PBIs** | Test coordination in practice | Use async/PR templates, log decisions, pair as needed, address aging WIP | Fewer clarifying rounds; blockers and owners are clear |
| **4 — Inspect and adapt** | Decide keep/revise/drop | Review review wait, work item age, quality, and member feedback; drop disruptive rules | v1.1 published alongside evidence-based improvements |

This is an **experimental roadmap**, not an obligation for every team to finish in exactly four weeks. For high-risk products, safety controls must be upheld immediately rather than waiting until next week.

## 25. Common Mistakes

| Myth / Anti-Pattern | Why It Causes Harm | Adjustment |
| --- | --- | --- |
| "Good remote work means everyone online at the same hours." | Ignores time zones, focus time, and flexible schedules. | Use sufficient overlap windows; default to context-rich async. |
| "Sending a message completes communication responsibility." | Recipient may lack context or clear next steps. | Provide context, ask, deadline, and relevant links. |
| "Every question needs a reply in 5 minutes." | Causes constant interruption and informal on-call pressure. | Set expectations by urgency and recipient's working hours. |
| "Camera off means not participating." | Disregards privacy, bandwidth, and accessibility. | Evaluate contribution quality; offer multiple participation modes. |
| "More meetings prove better collaboration." | Cuts focus time and creates time-zone unfairness. | Meet when interaction adds value; prepare ahead and log conclusions. |
| "Async-first means never meeting." | Complex issues drag across endless message threads. | Switch to short sync calls when clearly beneficial. |
| "A verbal conclusion on a call is enough." | Absent members miss it; decisions become untraceable. | Record a decision record/summary in a shared source. |
| "Whoever is in the room decides." | Can exclude accountable roles or critical expertise. | Publish decision authority and consultation rules. |
| "Agreement means everyone must approve every decision." | Creates queues and blurs accountability. | Delegate decisions sensibly; share context and outcomes openly. |
| "Daily Scrum just needs three lines of status." | Loses inspection of the Sprint Goal and plan adaptation. | Protect the interactive purpose of the Scrum event; use async to support it. |
| "A PBI is Done once code is written." | Skips testing, integration, and DoD. | Uphold shared quality boundaries. |
| "Move Blocked items back to Backlog to keep WIP low." | Hides waiting work and loses history. | Display blockers transparently and address the real work. |
| "Only the author may review/edit a module." | Creates bottlenecks when the author is away. | Pair, share knowledge, and build qualified backup reviewers. |
| "One person must be on call 24/7 because they wrote the code." | Unsustainable and violates work boundaries. | Establish on-call rosters, runbooks, and backups by policy. |
| "Not urgent, yet tag @everyone for speed." | Dilutes genuine critical alerts. | Use clear channels and urgency tiers. |
| "Video recordings replace written decisions." | Hard to search, creates storage/privacy risk, loses context. | Summarize conclusions in writing. |
| "Record every meeting by default." | May violate privacy and organizational policy. | Record only when appropriate with proper permissions/consent. |
| "One template fits every team." | Ignores risks, time zones, product, and process. | Co-design from real problems and review regularly. |
| "Once signed, the agreement never changes." | Rules quickly go stale. | Use versioning, trials, and retrospectives. |
| "Many messages/day means high productivity." | Rewards surface activity over outcomes. | Measure flow, quality, value, and collaboration experience. |

## 26. Self-Assessment Checklist

### 26.1. Before Publishing the Agreement

- [ ] Consulted affected members, including minority time zones.
- [ ] Included real friction examples and a clear purpose.
- [ ] Checked security, HR, and compliance policy boundaries.
- [ ] Set working-hour, overlap, and leave rules without imposing 24/7 availability.
- [ ] Included a channel matrix by information type and urgency.
- [ ] Distinguished routine questions, blockers, and incidents.
- [ ] Defined source-of-truth boundaries for backlog, PRs, decisions, and runbooks.
- [ ] Defined how DoD and WIP/board visibility are maintained.
- [ ] Included mechanisms for disagreements, including sensitive feedback.
- [ ] Assigned a review steward and concrete review milestone.

### 26.2. In Daily Work

- [ ] When requesting async feedback, messages include sufficient context and asks.
- [ ] Meetings have a clear purpose and the right attendees.
- [ ] Decisions have written conclusions linked back to the work.
- [ ] When an item is blocked, the board reflects reality.
- [ ] When a PR needs review, it includes tests, risks, and appropriate backups.
- [ ] When a member is away, critical work has right-sized handoffs.
- [ ] Non-on-call members are not expected to answer off-hours incidents.
- [ ] Sensitive data is kept out of unauthorized collaboration spaces.
- [ ] Every Increment still meets quality standards and DoD.

### 26.3. During Review

- [ ] Which rules reduced wait times or clarified decisions?
- [ ] Which rules added unnecessary overhead?
- [ ] Do members across time zones have fair opportunities to participate?
- [ ] Has after-hours pressure decreased?
- [ ] What trends appear in cycle time, aging WIP, review wait, and regressions?
- [ ] Can newcomers find context independently without repeatedly asking one person?
- [ ] What needs updating due to changes in tools, team composition, or product?
- [ ] Did the team decide to **keep, revise, or drop** rules based on evidence?

## 27. Practical Exercises

### Exercise 1 — From Slogans to Rules

A team has three statements:

1. "Everyone must communicate proactively."
2. "Never let PRs sit for long."
3. "Always respect each other's time."

Rewrite them into three **observable** rules, specifying channel, behavior, exceptions, and how to evaluate after two Sprints.

### Exercise 2 — Two-Time-Zone Schedule

Group A works 09:00–18:00 in UTC+7; Group B works 09:00–17:00 in UTC+2, assuming **illustrative fixed offsets**.

- Convert both windows to UTC.
- Find at least one overlap window.
- Propose a suitable 30-minute meeting slot.
- If Group B shifts to a seasonal offset, what must be checked?
- How do you avoid forcing the same inconvenience onto one group permanently?

### Exercise 3 — Context-Poor Message Scenario

A Developer writes: "I'm blocked on the backend, need urgent help," and ends their shift.

Rewrite the message using the async template so someone on another shift can **read, reproduce, and propose a safe next step** without waiting for the sender to wake up. Do not use real user data.

### Exercise 4 — Choosing Async vs. Sync

Classify and explain how to handle:

1. Asking for feedback on a documented API rename.
2. Two Developers arguing across three rounds without agreeing on access permissions.
3. Sharing that a Sprint Review recording has been posted.
4. Someone reporting feeling insulted in a review comment.
5. A small bug-fix PR with complete unit tests.
6. A production incident risking exposure of learner progress.

State when a **short call, private channel, or incident channel** is required.

### Exercise 5 — Working Agreements and Scrum

A Scrum Team uses two-week Sprints. The team turns Daily Scrum into an automated status form, with no opportunity for Developers to jointly adapt their plan.

- What is the core purpose of Daily Scrum?
- Why can a form support the event yet fail to replace it?
- Propose how to create interaction within overlap while respecting schedules.
- If no realistic overlap exists, what organizational impediment must the team surface?

### Exercise 6 — Review Without Single-Person Dependency

An authentication module has only one senior reviewer. Routine PRs wait three days; the senior reviewer is now on leave.

Propose:

- How to classify changes by risk.
- Backup reviewers or pairing to spread knowledge.
- Mandatory tests/CI checks.
- How to record and escalate blockers.
- What must never be skipped for security-related changes.

### Exercise 7 — Lost Decision

Three people agreed on a call to rename `lastLessonId`, but the client team was never notified and kept using the old contract.

Write a **short decision record** covering compatibility plan, who needs to know, review trigger, and verification steps.

### Exercise 8 — After-Hours Incident

Someone discovers a risk where account B can read account A's progress at midnight their local time. Nobody is assigned on-call, yet a manager demands calling the entire team.

Analyze the gaps in the working agreement and propose a **sustainable incident/on-call policy**, including permissions, backups, documentation, user protection, and working-hour boundaries.

### Exercise 9 — Reading Metrics Without Blame

After two Sprints, cycle time drops from 8 to 6 days and review wait drops from 2 to 1 day; regressions stay flat. Someone suggests "just require everyone to reply to chat under 10 minutes to go even faster."

Evaluate:

- What do the current metrics support?
- What confounding factors exist?
- What side effects would a 10-minute reply rule create?
- What smaller, more useful experiment could be tried instead?
- How do you combine flow, quality, and team-experience signals?

### Exercise 10 — Draft a Short Agreement

Write a **maximum one-page working agreement v1.0** for an Agile team across two time zones whose PBIs require frontend/backend/testing coordination. Include:

- Goal and scope.
- Overlap hours and no off-hours on-call expectation.
- Channels by information type.
- Response expectations for routine/blocker/incident items.
- Decision log and source of truth.
- Board/WIP and DoD.
- PRs, pairing, and CI.
- How to give feedback and handle disagreements.
- Two-Sprint review milestone and one success signal.

Explain why **one usable page** beats 20 pages nobody opens.

### Exercise 11 — Onboarding a New Member

A new Developer in another time zone is only given an old chat link and told to "just ask anyone." After a week, they missed an architecture decision and do not know how to run integration tests.

Create a **10-item onboarding checklist**, categorizing each item under working agreement, technical documentation, access permissions, or buddy support.

### Exercise 12 — Retrospective to Improve the Agreement

The team notices overlap hours are scarce yet they hold three status meetings per week. PRs remain slow, blocked PBIs go un-updated, and the second time zone often joins late meetings.

Propose **two experiments for the next two Sprints**, specifying:

- Hypothesis for reducing friction.
- Rule to change.
- Who stewards tracking (without "owning other people").
- Signals and guardrails.
- How absent members still have a voice.
- When to keep, revise, or drop the experiment.

## 28. Key Takeaways

**A working agreement for a remote team is a co-created, transparent, and revisable set of coordination practices**—not a policy sheet for policing online hours. It should be clear enough on **time zones, overlap, async/sync, channels, response expectations, decisions, board and blockers, review/test/DoD, handoffs, incidents, security, and handling disagreements**.

The guiding practice is **default to asynchronous when possible, interact live when it resolves problems, store conclusions in a shared source, and protect rest hours**. People in other time zones should not be shut out of decisions; deep specialists should not become bottlenecks; real incidents need a dedicated emergency path rather than forcing the whole team onto perpetual stand-by.

In **AGILE_DEVELOPMENT**, working agreements help Scrum Teams stay self-managing and deliver Increments meeting DoD, apply Kanban to surface blockers and WIP, and use XP practices like pairing, CI, and collective code ownership to reduce technical waiting. **The ultimate goal is the ability to deliver value, get early feedback, and improve continuously**—not maximizing meetings, messages, or hours spent online.

A useful working agreement should be **concise, easy to find, tested in real work, measured by impact, and changed when it stops fitting**.

## References

1. [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — communication, collaboration, frequent interaction, technical quality, and adaptation.
2. [The Scrum Guide](https://scrumguides.org/scrum-guide.html), November 2020 edition — self-managing/cross-functional Scrum Team, Sprint Goal, Daily Scrum, Sprint Review, Retrospective, Definition of Done.
3. [The Kanban Guide](https://kanbanguides.org/english/) — Definition of Workflow, WIP, work item age, cycle time, throughput, and explicit flow policies.
4. Kent Beck & Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd edition (2004) — XP values, pairing, collective code ownership, CI, feedback, and incremental delivery.
5. [Agile Alliance — Working Agreements](https://agilealliance.org/glossary/working-agreements/) — the concept of working agreements as a collaborative practice.
6. [Agile Alliance — Distributed Teams](https://agilealliance.org/glossary/distributed-teams/) — communication and coordination challenges in distributed teams.
7. Matthew Skelton & Manuel Pais, *Team Topologies: Organizing Business and Technology Teams for Fast Flow* (2019) — collaboration boundaries, flow of work, and cross-team coordination overhead.
8. Jason Fried & David Heinemeier Hansson, *REMOTE: Office Not Required* (2013) — perspectives on remote work, communication, focus time, and coordination discipline.
9. John O'Duinn, *Distributed Teams: The Art and Practice of Working Together While Physically Apart* (2018) — practices for working across locations and time zones.
10. [Google Engineering Practices — Code Review Developer Guide](https://google.github.io/eng-practices/review/) — how to evaluate and discuss code changes during review.
11. [Martin Fowler — Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — frequent integration, automated checks, and technical feedback loops.
