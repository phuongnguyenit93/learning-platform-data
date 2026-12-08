# Common Mistake: Performing All Ceremonies Without Feedback and Adaptation

A team building a workshop registration platform holds Sprint Planning regularly, runs 15-minute Daily Scrums, presents polished slides at Sprint Review, collects lots of notes in Sprint Retrospective, and maintains a full-column Kanban board. Yet after three Sprints, learners still mistake the label “Pending Confirmation” for “Seat Reserved.” Support logs complaints, Developers saw the confusion during demos, yet the Product Backlog stays unchanged, no acceptance criteria are added, and the next Sprint follows the old plan. In Retrospective, the team again writes “improve communication,” with no owner or verification evidence.

The team **has Agile ceremonies but lacks feedback leading to adaptation**. Meetings happened; value-creating decisions and learning actions did not. The issue is not that a meeting wasn’t fun enough, nor can it be solved by adding a dashboard or holding more workshops. An observable loop must be restored:

**Clarify goal → build Increment/inspect practice → gather evidence → understand gaps → decide adjustment → execute change → re-measure.**

This lesson belongs to the **Common Mistakes** chapter of the **AGILE_DEVELOPMENT** module. The module focuses on Agile values and principles: adaptive software development via early feedback, incremental product delivery, and continuous improvement; practicing user stories, backlogs, Scrum, Kanban, XP, and workflow measurement to choose fitting coordination. The direct topic here is **“Performing all ceremonies without feedback and adaptation”**: how to recognize, diagnose, and fix a work system that merely “performs Agile” without genuinely practicing **inspect and adapt**.

Examples, numbers, experiment schedules, and status labels in this lesson are **hypothetical for learning**, not descriptions of a real company. Scrum, Kanban, and XP have distinct foundations and rules; this lesson distinguishes their official purposes from adaptable practical suggestions.

## 1. Learning Objectives

After this lesson, you can:

1. Explain the difference between **performing rituals**, **receiving feedback**, **evidence-based inspection**, and **genuine adaptation**.
2. Recognize signs of **cargo-cult Agile**: schedules, roles, boards, and reports exist while behaviors and decisions never change.
3. Distinguish **product feedback**, **technical quality feedback**, and **flow/coordination feedback**.
4. Explain how Scrum events support **transparency, inspection, and adaptation** instead of mere status reporting.
5. Write verifiable user stories and acceptance criteria, connecting user feedback directly to Product Backlog changes.
6. Identify where a loop breaks: not gathering evidence, not processing it, lacking decision rights, failing to execute, or not re-measuring.
7. Choose appropriate **outcome, quality, flow, and learning** metrics; avoid optimizing velocity, meeting count, or action-item count.
8. Craft a **small improvement experiment** from a Retrospective with a hypothesis, owner, review date, guardrails, and stop criteria.
9. Combine Kanban, WIP, cycle time, work item age, CI, TDD, and XP to shorten feedback loops without lowering quality.
10. Handle disagreements, negative signals, sparse data, and changing priorities transparently.
11. Analyze an end-to-end workshop registration scenario and compute basic results.
12. Use templates and checklists to shift from “we met” to “what did we learn and change?”

## 2. Ceremonies Only Matter When They Serve Inspection and Adaptation

### 2.1. Rituals, Signals, and Outcomes Are Three Different Things

- **Ritual/form:** an event happens on schedule with attendees, reports, or boards.
- **Feedback/signal:** information indicating the product, assumptions, or way of working differs from expectations.
- **Inspection:** the team examines signals in context against goals and identifies what needs investigation.
- **Adaptation:** the team **changes a decision or practice** based on what was learned and checks that change’s impact.
- **Outcome:** users receive value, quality is protected, or the team coordinates better.

A Sprint Review with 40 attendees **does not prove** the product meets user needs. A Retrospective with 30 sticky notes **does not prove** the process improved. A neat burn-down chart **does not prove** software meets the Definition of Done.

### 2.2. Scrum Relies on Empiricism, Not Just Event Calendars

The 2020 Scrum Guide states Scrum is founded on **empiricism** and lean thinking; the three pillars of empirical process control are **transparency, inspection, and adaptation**.

- **Transparency:** those who need to decide can see true status, goals, quality, impediments, and results.
- **Inspection:** frequently checking artifacts and progress toward goals, without inspecting so heavily that work is obstructed.
- **Adaptation:** adjusting the process or product **as soon as possible** when inspection reveals deviations from expectations or better ways forward.

Without transparency, teams argue over faulty data. Without inspection, organizations stare at dashboards without learning. Without adaptation, meetings become empty formalities.

### 2.3. Distinguishing Real Improvement from Symbolic Action

| Visible Form | Useful Signal | Testable Adaptation |
| --- | --- | --- |
| Daily Scrum runs on time | Three stories are blocked in Review | Developers adjust the plan and help clear Review |
| Sprint Review has a demo | Learners confuse PENDING with CONFIRMED | Product Owner updates Product Backlog and AC; team tests clearer label |
| Retrospective collects notes | Repeated red CI threatens Sprint Goal | Owner assigned to fix pipeline and monitor test failures/throughput |
| Colorful Kanban board | Review band keeps widening | Team tests WIP policy and tracks age/cycle time |
| Steady velocity reports | Increment not Done due to missing integration | Invest in early integration tests instead of inflating nominal points |
| “Lessons learned” process exists | Same production bug recurs | Preventive actions, tests, and alerts are implemented |

**Feedback is valuable when it leads to responsible choices**, including intentionally **making no change** due to insufficient evidence—provided rationale and a review checkpoint exist. Adaptation is not reacting chaotically to every comment.

## 3. Mapping a Complete Feedback Loop

### 3.1. From Hypothesis to Change

~~~mermaid
flowchart TD
    A[Product Goal / user problem] --> B[Hypothesis and success criteria]
    B --> C[Small user story / Increment meeting DoD]
    C --> D[Demo, controlled release, observation and measurement]
    D --> E[Feedback: outcome, quality, workflow]
    E --> F{Enough evidence to decide?}
    F -->|Not yet| G[Ask questions, gather data, or test smaller]
    G --> D
    F -->|Yes| H{What needs changing?}
    H -->|Product| I[Update Product Backlog / goal / AC]
    H -->|Technical| J[Adjust tests, design, CI, DoD, or release policy]
    H -->|Way of working| K[Adjust WIP, coordination, dependencies, or working agreement]
    H -->|Keep current state| L[Record rationale, monitoring conditions]
    I --> M[Owner, action, check date]
    J --> M
    K --> M
    L --> M
    M --> N[Execute and observe results]
    N --> A
~~~

This diagram is a **learning model**; not every piece of feedback must pass through all steps or heavy documentation. Critical data incidents demand immediate action per runbooks; learning and system updates follow. Small questions can be resolved in minutes when the right decision-maker and clear evidence are present.

### 3.2. Six Points Where Loops Commonly Break

| Breakpoint | Symptom | Diagnostic Question |
| --- | --- | --- |
| **1. Unclear goals** | Full meeting calendar, unclear what is being optimized | What are the Product Goal, Sprint Goal, or desired outcomes? |
| **2. No verifiable Increment** | Only slides, mockups, unintegrated branches | What meets DoD and can be evaluated reliably? |
| **3. Missing/late feedback** | No real users, slow CI, asking managers only | Who or what can provide evidence sooner? |
| **4. Uninterpreted feedback** | Comments dumped into an undifferentiated list | Which are observations, hypotheses, wishes, or risks? |
| **5. No decision authority/owner** | “Feedback noted” yet nobody changes backlog or policy | Who decides, who acts, and by when? |
| **6. Unclosed verification loop** | Actions linger for Sprints without re-measurement | Was the change deployed, and what measures its effect? |

Instead of adding another meeting, locate the **earliest breakpoint** in the chain. If the team lacks a testable Increment, “collecting lots of surveys” may not help. If user input is plentiful yet decisions await a committee, the issue is not the survey tool.

### 3.3. The Essence of Feedback Loops Is Changing Decisions

Short example:
- **Hypothesis:** using “Pending Confirmation” will reduce learner status confusion.
- **Test:** build a UI slice with authorization and business tests; deploy under control.
- **Observation:** learners still assume their seat is reserved.
- **Inspection:** interview and observe in context; confusion may come from wording, placement, or business policy.
- **Adaptation:** add “Seat not yet reserved” explanation and retest, rather than assuming wording tweaks always solve it.
- **Re-measure:** check comprehension rate, business errors, support requests, and side effects.

A loop can end by **switching approaches or halting a false hypothesis**. That is still progress if it prevents waste and protects users.

## 4. Signs of “Agile on the Calendar, Waterfall in Decisions”

### 4.1. Observable Symptoms

- Sprint Planning merely reads a multi-month fixed plan without negotiating on capacity or new evidence.
- Daily Scrum becomes individual reporting to a manager; blockers go unresolved.
- Sprint Review turns into a showcase or sign-off gate without substantive stakeholder interaction.
- Sprint Retrospective repeats “we need better communication” for Sprints with no concrete action.
- Product Backlog overflows with tickets, lacking a Product Goal or value ordering.
- The team inflates story points to show progress while Increments miss DoD.
- Customers report critical bugs yet the Product Owner cannot adjust the backlog.
- Started work stays blocked while new work keeps getting pulled.
- Tests run only at Sprint end; bugs surface too late to adapt.
- Every metric reports green while Support and users tell a different story.
- “Feedback received” is mistaken for “handled.”
- Disconfirming experiments are treated as personal failure, deterring honest unfavorable evidence.

### 4.2. Do Not Judge by Ceremony Count Alone

A team with few meetings that frequently delivers Increments, inspects feedback, and adjusts quickly **can learn effectively**. However, if claiming **Scrum adoption**, the team must respect Scrum’s purposes, accountabilities, and events rather than calling scattered status messages a complete Daily Scrum lacking shared inspection/adaptation.

Conversely, holding all Scrum events **does not guarantee** empirical process control. Inspect **outputs and behavioral changes** from events, not mere attendance.

### 4.3. Reality-Check Questions

Pick the two most recent Sprints and ask:
1. What was the most important user feedback?
2. Which decision changed because of that feedback?
3. How did the Product Backlog change, on what date, and by whom?
4. Which technical practice changed due to CI, bugs, or incidents?
5. Was one Retrospective action carried out? What resulted?
6. Where is the oldest active item blocked and who is helping?
7. Did the Sprint Goal/DoD genuinely guide work selection?
8. What did the team **decide not to do** after learning?

If the team can only reply “we held all our meetings,” that signals a need to **investigate the learning loop**, not accuse individuals.

## 5. Sprint Planning: Planning Is an Adaptable Forecast

### 5.1. Planning Turned Into a Task-Assignment Ritual

Sprint Planning fails its purpose when:
- A manager brings pre-assigned individual task lists demanding confirmation.
- Developers cannot raise feasibility limits or risks.
- The Sprint Goal is an afterthought label written after picking all items.
- Leave, support, bugs, and dependencies are excluded from capacity.
- Oversized items lacking clear AC are forced in to “fill points.”
- Every minor shift requires manager sign-off despite team context.

In Scrum, Sprint Planning is collaborative across **the entire Scrum Team** addressing **Why, What, How**: why the Sprint is valuable, what can be Done, and how Developers plan the work. The Sprint Goal is the commitment of the Sprint Backlog, not an individual task scoreboard.

### 5.2. Signs of Proper Inspection and Adaptation

During Planning, a team might say:
- “Last Sprint, items with heavy integration dependencies missed Done; let’s pick smaller slices this time.”
- “Next Sprint has support rotation, so we shouldn’t take the same volume.”
- “Users misread status; the Sprint Goal should focus on accurate confirmation signals before adding animations.”
- “We lack data on option A vs. B, so let’s run a small experiment first.”

After Planning, Developers have a clear enough plan to start; as they learn, they adapt the Sprint Backlog. **Do not silently swap the Sprint Goal for a different priority list.** If scope needs negotiation, Product Owner and Developers discuss openly.

### 5.3. End-of-Planning Verification Questions

| Question | If Still Unanswered |
| --- | --- |
| What value does the Sprint Goal deliver? | Clarify the goal; avoid merely bundling tickets |
| Which data/assumptions are we relying on? | Record uncertainty and what needs learning |
| Which items need added contracts/AC? | Refine or select a different slice |
| Are capacity and interruption risks factored in? | Adjust expected scope |
| What are Done conditions and proof? | Clarify tests, integration, safety requirements |
| When new information arrives, who can adapt? | Clarify authority and transparent communication |

Good planning is not **guaranteeing a point total**; it creates a reasonable forecast, shared goal, and capacity to adapt.

## 6. Daily Scrum: From Individual Reporting to Plan Adaptation

### 6.1. Signs of a “Ceremonially Complete but Hollow” Daily Scrum

A team meets promptly for 15 minutes, everyone recites yesterday/today, yet:
- Nobody checks progress toward the Sprint Goal.
- Blocked items sit unmoved.
- Nobody offers review or testing help.
- A manager assigns daily tasks instead of Developers adapting the plan.
- Everyone rushes through their turn to get back to solo work.
- New dependencies never update the Sprint Backlog.

The 2020 Scrum Guide defines the Daily Scrum as a **15-minute event for Developers** to inspect progress toward the Sprint Goal and adapt the Sprint Backlog as necessary. Developers may choose any structure or technique; **answering three fixed questions is not mandatory**.

### 6.2. An Effective Daily Scrum

Suppose the end-of-day board shows:
- Story A: near Done, awaiting review.
- Story B: in progress, lacking integration tests.
- Story C: proposed to start next.
- Sprint Goal: “Learners see reliable registration status.”

In Daily Scrum, Developers might decide:
1. Two people review A first.
2. One person pairs on testing B.
3. **Hold off pulling C** until A/B advance toward Done.
4. If goal risk remains, align with the Product Owner right after Daily Scrum.
5. Agree on who does what and update the board so teammates see it.

What must change is **the plan and coordination**, not the count of people who reported status.

### 6.3. Discuss Technical Details in the Right Place

If debugging CI takes 40 minutes, do not stretch Daily Scrum into a long meeting. Developers can flag the problem and align on who should tackle it, then hold a **huddle/pairing session** right after. Daily Scrum’s brevity keeps focus; its value comes from **adaptive decisions**.

### 6.4. Across Distributed Time Zones

Async updates beforehand can surface blockers, yet one-way status posts cannot substitute for shared inspect/adapt interaction fulfilling the Daily Scrum’s purpose. If team schedules block sustainable coordination, revisit team topology and working conditions rather than expecting daily out-of-hours attendance.

## 7. Sprint Review: Not Just a Demo, but Learning and Adapting the Product Backlog

### 7.1. Mistake: Review = Slide Showcase for Praise

A Sprint Review is hollow when:
- It only displays “completed” PBIs despite many missing DoD.
- Stakeholders mainly listen to reports without examining the Increment.
- No questions probe product goals or real feedback.
- Comments are logged with nobody authorized to update the backlog.
- Review acts as a mandatory **release sign-off gate** rather than inspection/adaptation.
- The team hides edge-case failures to avoid looking bad.
- Real users never appear in any feedback channel.

Sprint Review in Scrum is a **working session** where the Scrum Team and stakeholders inspect Sprint outcomes and determine next adaptations; **it should not be reduced to a one-way presentation**.

### 7.2. Question-Driven Review Structure

1. **Revisit Product Goal and changed context:** users, market, new risks.
2. **Make Increment transparent:** what meets DoD, what does not; never label unintegrated features “Done.”
3. **Let stakeholders use or observe real scenarios:** status screens, real data rules, business constraints.
4. **Ask validating questions:** what do learners understand? Does evidence differ from expectations?
5. **Discuss options:** keep, change, narrow, stop, or test further; what data is needed?
6. **Product Owner updates the Product Backlog** appropriately and notes open decisions.
7. **Follow-up:** who verifies outcomes, next review or feedback checkpoint.

This does not force a single rigid agenda. **The aim is joint inspection and adaptation**, not another checklist ritual.

### 7.3. Practice Example

Suppose the team demos v2:
- API returns **PENDING** or **CONFIRMED** accurately.
- UI renders “Pending Confirmation” for PENDING.
- During trials, several users still say “so I’ve probably got a seat.”

Feedback should become:
- **Observation:** users misinterpret status.
- **Hypothesis:** missing “seat not yet reserved” phrasing or flow looks too similar to final confirmation.
- **Options:** add explanation, change placement, test alternate copy.
- **Decision:** Product Owner prioritizes an improvement PBI; Developers add AC and tests.
- **Re-verification:** comprehension check, support request volume, confirmation errors.

If Review ends with “thanks for the notes, next Sprint keeps the old plan” without weighing impact, even a great demo means **the feedback loop broke**.

### 7.4. Not Every Stakeholder Comment Becomes a PBI

One stakeholder may want a button color changed; other users hit a severe capacity bug. The Product Owner must **weigh value, risk, confidence, cost, and the Product Goal**. Adapting does not mean shoving every request into the next Sprint.

Good Review outputs include:
- A reordered PBI.
- A hypothesis needing further experiment.
- A risk routed through proper resolution rules.
- A suggestion **declined with rationale**.
- A revised Product Goal when context shifts substantially.

**Recording choices and reasons** keeps feedback collection from becoming performative.

## 8. Sprint Retrospective: Do Not Stop at “Improve Communication”

### 8.1. A Wishlist Is Not an Improvement Plan

Retrospectives ring hollow when:
- The same complaint recurs for Sprints.
- Actions are vague (“do better,” “communicate more clearly”).
- 20 actions get written with zero capacity to execute.
- Owners, check dates, or success conditions are absent.
- The team picks minor tweaks because they lack authority over governance/WIP.
- Defect, wait, and quality data never enter the room.
- Prior Sprint actions are never reviewed.
- Blame culture keeps real issues unspoken.

Sprint Retrospective’s purpose is **to plan ways to increase quality and effectiveness**. High-impact improvements can be enacted as soon as possible, including adding them to the next Sprint Backlog when appropriate.

### 8.2. Turn Complaints Into Testable Hypotheses

Vague statement:

> “Reviews are slow; everyone try to respond faster.”

Testable statement:

> “Over the past three Sprints, stories in Review showed rising age, with five items waiting for reviewers over two working days. If we limit pulling new Doing items when Review is full and pair for 20 minutes on complex PRs, long Review waits will drop while Definition of Done and post-release bugs do not worsen.”

State **which system the baseline belongs to, item count, units, and counting rules**; never treat one snapshot as definitive proof.

### 8.3. Responsible Action Template

| Attribute | Example |
| --- | --- |
| **Problem** | PRs waiting in Review prevent stories finishing before Sprint Goal |
| **Observation** | Review queue age high on items sharing the same dependency |
| **Hypothesis** | Helping review before pulling new work will shrink waiting backlog |
| **Intervention** | Trial WIP policy and short huddles for complex PRs |
| **Owner** | Developers agree who tracks policy |
| **Trial window** | One Sprint, extend if sample size is small |
| **Data** | Review wait, work item age, throughput, and defects |
| **Guardrail** | No skipping tests/DoD, no forced overtime |
| **Review point** | Next Retrospective and mid-Sprint if adverse signals appear |
| **Next decision** | Keep, adjust, or stop based on evidence |

**Not every action needs all ten fields.** Yet at minimum know **who does what and how it is verified**.

### 8.4. Do Not Wait for Retro to Adapt

Scrum runs in Sprints, yet inspection/adaptation is not locked to Sprint end. Developers can adapt plans daily; the PO can clarify or reorder the Product Backlog on new evidence; critical bugs demand immediate action.

Retrospective reveals **systemic patterns and long-term capability improvements**, rather than being the “one day allowed to fix process.”

## 9. Product Backlog: Feedback Must Not Become a Static Idea Warehouse

### 9.1. A Huge Backlog Does Not Mean High Learning

A Product Backlog holding hundreds of uncategorized, unordered, undecided comments from Sprint Reviews:
- Obscures the Product Goal.
- Creates the illusion every request was “accepted.”
- Leaves stakeholders unaware of outcomes.
- Accumulates stale or duplicate work.
- Turns Developers into ticket chasers instead of value seekers.

**A backlog is a decision-management tool**, not a holding bin for messages the organization fears declining.

### 9.2. Illustrative Feedback Intake Flow

~~~text
Feedback arrives
    -> Triage: bug, risk, observation, or request?
    -> Verify context, impact, and reliability
    -> Link to Product Goal / outcome / needed decision
    -> Product Owner considers ordering or experiment
    -> Execute/measure or decline with rationale
    -> Communicate result to relevant parties
    -> Update data and continue learning
~~~

For active harmful incidents, **never wait for routine backlog meetings**; use urgent response paths and report impact.

### 9.3. User Story and Acceptance Criteria Example

**User story:**

> As a **learner** registering for a workshop, I want **to know whether my request is unconfirmed or confirmed**, so that **I do not mistakenly assume registration succeeded before a seat is reserved**.

**Example acceptance criteria:**

1. For **PENDING**, UI displays “Pending Confirmation” and explicitly states **seat not yet reserved**.
2. For **CONFIRMED**, UI displays confirmation only after receiving authoritative business state.
3. On status fetch error/timeout, UI never assumes CONFIRMED.
4. Users cannot view another user’s registration data.
5. Appropriate tests verify status states and access permissions.
6. When wording changes, re-verify user comprehension in usage context.

These criteria link **feedback → requirement update → verification evidence**, rather than “just changing text.”

### 9.4. “Not Doing” Is Also a Product Decision

Sometimes a Product Owner rightly refrains from prioritizing feedback immediately because:
- Sample size is tiny or alternative explanations exist.
- Impact is minor compared to current safety defects.
- An expensive idea can be tested via a smaller experiment.
- Input does not serve the Product Goal.
- Request duplicates an existing PBI.
- Needs shifted, making the old solution irrelevant.

Record **rationale, decision-maker, and revisit triggers** for meaningful impacts. Never force teams to rewrite plans after every remark; that is **knee-jerk reaction**, not evidence-based adaptation.

## 10. Three Feedback Loops Must Connect to One Another

### 10.1. **Product** Feedback

**Question:** “What value do users receive, and do they understand and use it properly?”

Possible sources:
- Task observation with real users.
- Experience and needs interviews.
- Sprint Review feedback.
- Support tickets and product usage behavior.
- Telemetry with clear denominators and privacy controls.
- Cohort/feature-flag UI test results.
- Business data such as valid registration rates and zero overbooking.

**Decisions:** adjust Product Backlog, goals, design, release scope, or experiments.

### 10.2. **Technical Quality** Feedback

**Question:** “Is the Increment correct, safe, and sustainably changeable?”

Sources:
- Unit/integration/contract tests, TDD.
- CI pipelines, build failures.
- Code reviews and pairing.
- Production errors, monitoring, alerts.
- Security/authorization checks.
- Recovery/rollback drills when appropriate.
- Risk-based coverage and recurring-defect tests.

**Decisions:** add regression tests, refactor, fix contracts, control rollout, improve CI, restore services, or update DoD.

### 10.3. **Flow and Coordination** Feedback

**Question:** “Where does work get stuck, which policies cause waiting, and can the team finish steadily?”

Sources:
- WIP and work item age.
- Throughput and cycle time distribution.
- CFD Doing/Review/Verify bands.
- Blocked reasons and review wait times.
- Cross-team dependency history.
- Feedback from Developers, PO, and stakeholders.
- Unplanned work and interruption data.

**Decisions:** limit WIP, adjust handoffs, boost review capacity, clarify permissions, tune capacity, and refine Working Agreements.

### 10.4. Never Substitute One Loop for Another

| With Only… | The Team May Miss… |
| --- | --- |
| **User feedback** | Hidden technical bugs, queues, and operability issues |
| **Green CI/tests** | Technically correct product solving the wrong need |
| **Lower cycle time** | Eroded quality or lost user value |
| **Higher velocity** | Unintegrated Done work or drift from Product Goal |
| **Happy Retrospectives** | Unexecuted actions or poor quality |
| **Incident reports** | Missing long-term preventive changes |
| **Satisfaction surveys** | Actual behavior differing from survey claims |

**Effective Agile requires mutually reinforcing feedback loops.** A team cannot claim true adaptability just because one chart trends favorably.

## 11. Kanban: See Real Flow, Not Just Colorful Card Boards

### 11.1. A Columned Board Does Not Equal Flow Management

A Kanban board can look pristine while:
- Review queues stretch long.
- WIP keeps growing.
- Assignees only recolor cards before reports.
- Blocked items get pushed back to Ready to hide WIP.
- Nobody checks ages of very old items.
- Pull policies and review cadences are absent.

Kanban emphasizes **workflow definition, visualization, WIP management, flow measurement, and evidence-based improvement**. Column naming is not the end goal.

### 11.2. Define Flow Before Measuring

~~~text
Ready -> Doing -> Review -> Verify -> Done
          ^ STARTED                 ^ FINISHED

WIP(t) = Number of items Started but not yet Finished at time t
Throughput(period) = Number of items Finished during period
Cycle time(Done item) = Finished_at - Started_at
Work item age(open item) = now - Started_at
~~~

If blocking occurs after Started, **waiting time still belongs to flow** under this boundary. To improve, teams must see it rather than hiding it in an “uncounted” state.

### 11.3. CFD and Cycle Time Point Where to Inspect

Suppose:
- Over three weeks, Review items grew from 3 to 9.
- Weekly throughput remained roughly flat.
- p85 cycle time of comparable stories rose from 6 to 10 days.
- Five open items aged beyond typical team history.

These observations **suggest a growing queue**, yet do not prove a reviewer is slow. Check:
- Are items oversized?
- Are tests and context missing?
- Is there only one specialist?
- Is CI or an environment blocking?
- Do ordering rules trigger starting too many new items?
- Did Started/Finished rules change mid-period?

Feedback becomes adaptation when the team **picks one small intervention** and re-measures these signals while upholding quality guardrails.

### 11.4. SLE Helps When Grounded in Suitable Data

A Service Level Expectation may state:

> “Based on historical similar stories, roughly 85% of items finish in 8 calendar days or less from Started.”

This is a **conditional expectation**, not a hard deadline. Disclose boundaries, item types, sample sizes, percentile methods, and workflow changes. Never use it to blame someone holding a 9-day item; use it to **help blocked items** and update forecasts.

## 12. XP and Rapid Technical Feedback: Do Not Wait Until Sprint End to Learn Code Fails

### 12.1. “Tested” Does Not Guarantee a Good Feedback Loop

A team can report “every PBI was QA tested” while handing code to QA on the Sprint’s final day and spending another week fixing integration. The handover ritual occurred, yet **feedback arrived too late for timely plan adaptation**.

Technical practices like **TDD, continuous integration (CI), pair programming, refactoring, and small releases** generate early signals when applied with quality:
- **TDD:** red test → minimal code for green → refactor; still requires integration, data-access, and product verification.
- **CI:** integrating small changes frequently, running automated checks, catching errors while context is fresh.
- **Pair programming:** resolving misunderstandings or tough decisions in the moment while spreading knowledge.
- **Refactoring:** improving design under a reliable test net to preserve changeability.
- **Small releases:** shrinking batch sizes to learn from users sooner.

### 12.2. Technical Feedback Loop

~~~text
Business example -> Behavior-describing test -> Small code change
     -> Code review / pairing -> CI / contract / integration tests
     -> Early error feedback -> Fix and refactor -> Increment meets DoD
     -> Observe in real usage -> Update requirements and tests
~~~

**Green tests do not prove users receive value.** They only supply evidence about what was tested. If tests miss major risks, “green CI” breeds false confidence.

### 12.3. Illustrative Workshop Specification

~~~gherkin
Feature: Workshop registration status

  Scenario: Pending request has no seat reserved
    Given registration has status PENDING
    When learner opens status page
    Then system displays "Pending Confirmation"
    And clearly explains "Seat not yet reserved"

  Scenario: Status API times out
    Given status lookup API fails to respond
    When UI renders notification
    Then UI does not assume status CONFIRMED

  Scenario: Do not expose another user's registration
    Given a registration belongs to learner A
    When learner B accesses A's registration URL
    Then system does not disclose A's personal data
~~~

This is an **illustrative specification**, not confirmation a real system is secure. Teams still need transaction, concurrency, authorization, integration environment, and real user behavior verification as appropriate.

### 12.4. “Faster” Cannot Be Bought by Dropping Quality

If a customer requests urgent fixes after Review, a wrong reaction is cutting tests, bypassing high-risk reviews, marking Done before integration, or releasing without observability/rollback. Then “fast adaptation” actually **shifts costs onto users and operations**. The goal is shortening learning loops **within correctness, safety, and recoverability guardrails**.

## 13. Reliable Feedback Needs Context, Denominators, and Decision Questions

### 13.1. Not All Feedback Is Equal

| Source | Example | What It Reveals | Limitations |
| --- | --- | --- | --- |
| **Task observation** | 8/12 learners don’t understand PENDING | How users actually comprehend | Small samples and recruitment bias |
| **Interviews** | Learners think “Submit” confirms a seat | Mental models and needs | Stated words can differ from behavior |
| **Telemetry** | Many reopen the status page | Behavioral patterns at scale | Cannot infer causes directly |
| **Support** | Frequent questions on seat confirmation | Issues surfacing in operations | Reflects only those who contact Support |
| **Logs/incidents** | Timeouts cause wrong UI display | Technical/reliability flaws | Must weigh severity and traffic |
| **Flow metrics** | Rising cycle time, thick Review band | Suggests queues | Does not pinpoint who slowed down |
| **Stakeholders** | Organizers want SMS | Operational goals and expectations | Proposed solutions may miss root needs |

### 13.2. Separating Observation, Hypothesis, Proposal, and Decision

- **Observation:** “5 of 10 test learners thought PENDING meant seat reserved.”
- **Hypothesis:** “The phrase ‘Registration submitted’ on the prior step may mislead.”
- **Proposal:** “Add ‘seat not yet reserved.’”
- **Decision:** “Test two displays and verify comprehension rate; never show CONFIRMED without authoritative data.”
- **Action:** “PO updates AC; Developers fix/test; researcher gathers results.”

User feedback usually indicates **the problem**, not necessarily **the best solution**. “I want SMS” may reflect needing certainty on results; email, status pages, or in-app notices should also be weighed.

### 13.3. Undefined Metrics Lead to Wrong Adaptations

If a report claims “95% registration success” while:
- Denominator includes only HTTP 200.
- Drop-offs before sending the API call are excluded.
- PENDING is counted alongside CONFIRMED.
- Retries log duplicate events.
- Two periods use different success definitions.

then the metric may **fail to answer product needs**. Before deciding, document definition, timeframe, source, denominator, missing data, and reliability.

### 13.4. Protect Data and Consent

When gathering user feedback, access only necessary data, obeying organizational consent and retention rules. Never dump emails, phone numbers, or sensitive registration details onto public dashboards for “more transparency.” Agile transparency **never means everyone can view all personal data**.

## 14. When to Adapt, Continue, or Test Further?

### 14.1. Adapting Does Not Mean Changing Course on Every Remark

A team can make the opposite mistake: every stakeholder remark alters the backlog, abandoning prior experiments mid-flight. That is not empiricism; it is **whimsical reaction**.

Ask seven questions before deciding:
1. **Impact:** does it cause harm, major value loss, or mere preference?
2. **Confidence:** is evidence reliable enough, or does it need verification?
3. **Urgency:** does waiting until the next inspection carry unacceptable risk?
4. **Reversibility:** can we test small on a cohort or behind a feature flag?
5. **Cost of delay:** what opportunity is lost by waiting?
6. **Dependencies & guardrails:** safety, data, legal, SLA, compatibility?
7. **Existing commitments:** Sprint Goal, DoD, capacity, operational duties?

### 14.2. Four Responsible Decision Types

| Decision | When Appropriate | What to Record |
| --- | --- | --- |
| **Act immediately** | Harmful production incident or corrupted data | Incident process, mitigation, and verification |
| **Adjust** | Clear evidence, sound solution and risk profile | Backlog/AC/working agreement, owner |
| **Test further** | Unclear cause or two options with trade-offs | Hypothesis, experiment, metrics, timebox |
| **Hold with rationale** | Poor Product Goal fit or weak evidence | Rationale, revisit triggers, communication |

**Making no change** can also be a rigorous inspection result, distinct from ignoring feedback. What matters is **deciding with reasons and monitoring when conditions shift**.

### 14.3. Short Decision Log

~~~text
Feedback/PBI ID:
Related Product Goal:
Observation and source:
Assumptions to verify:
Viable options:
Risk/cost of delay:
Decision: build / test / keep / stop
Decision authority:
Action and owner:
Verification test/metric:
Guardrails, rollback triggers:
Review date and audience:
~~~

Templates are unnecessary for minor copy edits; high-risk or cross-dependency decisions warrant proportional records.

## 15. Who Turns Feedback Into Decisions and Actions?

### 15.1. Feedback Ownership Must Be Clear

- **Product Owner:** maximizes value, manages the Product Backlog and product priority adaptations.
- **Developers:** build Increments, protect quality/DoD, self-adapt technical and coordination plans.
- **Scrum Master:** improves Scrum effectiveness, helps remove impediments to inspect/adapt.
- **Stakeholders and users:** provide context, observations, constraints, and feedback.
- **Leadership/related units:** budgets, cross-team authority, and mandatory controls.

Shared accountability **does not mean everyone approves everything**. Missing decision owners leave feedback bouncing around chat threads.

### 15.2. Sample Accountability Split

| Feedback | Primary Decision Lead | Verifiable Output |
| --- | --- | --- |
| Learners misread PENDING | Product Owner on priority/behavior; Developers execute | PBI/AC, tests, and trial outcomes |
| Red CI after change | Developers and pipeline owner | Tests/guards fixed, healthy build |
| Growing Review queue | Developers and flow managers | WIP policy trial, age/cycle time review |
| Data permission flaw | Incident lead and owners per policy | Mitigation, security tests, post-incident review |
| Product Goal misaligned | Product Owner with stakeholders, leadership if beyond scope | Updated backlog/goal |
| Chronic under-capacity | Leadership with allocation rights, plus PO/Developers | Capacity and priorities with explicit trade-offs |

This table is **illustrative**, not a substitute for real legal responsibilities or company policies.

### 15.3. Closing the Loop with Feedback Providers

A simple workflow:
1. **Acknowledged:** confirm receipt of input.
2. **Triage:** classify and understand context.
3. **Decision:** build, test, stop, or decline with rationale.
4. **Execution:** PBI/tests/policies updated.
5. **Verification:** confirm effectiveness or new risks.
6. **Communication:** share results with relevant parties.

**Acknowledged is not resolved.** Tickets should not be closed merely because text was copied into a backlog without follow-through.

## 16. Across Multiple Teams or Layers, Feedback Easily Gets Lost

### 16.1. Local Completion Does Not Equal Product Completion

Feedback on registration status can travel through:
- Support logs it into UX’s backlog.
- UX waits on backend’s API contract.
- Backend waits on data changes.
- QA catches contract mismatches during end-of-cycle integration.
- Each team holds its own Review claiming “completed,” yet no usable Increment exists.

Every team held every meeting, yet **the product-level feedback loop broke across boundaries**.

### 16.2. Product-Level Questions to Answer

- What are the product boundaries and guiding Product Goal?
- Who is accountable for the Product Backlog?
- What is the Definition of Done for an integrated Increment?
- Does feedback have an end-to-end owner, or split into three queues?
- Are real Increments inspected with stakeholders?
- How much delay stems from contracts/approvals vs. coding?
- When teams disagree, who decides before key milestones?
- Where are decisions and evidence stored as shared truth?

Per the 2020 Scrum Guide, when multiple Scrum Teams work on **one product**, they share **one Product Goal, Product Backlog, and Product Owner**, and follow a single Definition of Done. Separate products require separate boundaries, not mechanical company-wide uniformity.

### 16.3. Do Not Add Meetings When the Problem Is Ownership

A cross-team sync can help clear dependencies, yet a “Scrum of Scrums” where teams just read status becomes another hollow ritual. **Scrum of Scrums is not a mandatory event in the 2020 Scrum Guide.**

Before adding a meeting:
- Clarify Product Backlog and ownership.
- Record feedback/decisions in a shared source of truth.
- Try contract tests and CI.
- Pair across tricky dependency boundaries.
- Lower WIP and prioritize finishing.
- Set escalation paths and decision deadlines.
- Revisit team boundaries if every story crosses three backlogs.

### 16.4. Psychological Safety Enables Transparency

If raising risks triggers punishment, teams may:
- Demo only happy paths.
- Hide blockers or defects.
- Close tickets early for reports.
- Avoid experiments that could fail.
- Push negative feedback into private chats.

Accountability, user protection, and evidence-based evaluation remain essential, yet **never foster a blame culture for surfacing unfavorable facts**. Reality must be shared so teams can inspect and adapt.

## 17. End-to-End Scenario: Three Sprints of Full Ceremonies While Users Still Misunderstand

### 17.1. Product Goal

A workshop platform team’s Product Goal:

> “Learners register and know exact status, never overbooking seats.”

Central user story: learners distinguish PENDING from CONFIRMED.

The team runs Planning, Daily Scrum, Review, Retro, a Kanban board, and CI. However, tests check only API status codes, not whether users grasp UI labels. Support keeps receiving “Do I have a seat?”

### 17.2. Sprint 1 – Ceremonies Held, Learning Loop Broken

- **Planning:** picked new UI polish, yet Sprint Goal was “finish UI,” weakly linked to outcomes.
- **Daily Scrum:** members reported tasks; items stuck in review got no help.
- **Review:** demoed “Pending Confirmation”; stakeholder noted possible confusion; note stayed in a doc.
- **Retrospective:** wrote “communicate better” without owner, deadline, or data.
- **Result:** code merged without comprehension tests; zero Product Backlog changes from feedback.

### 17.3. Sprint 2 – Feedback Repeats, Plan Stays Frozen

- Support supplies real examples.
- Product Backlog still prioritizes animations per the old plan without explanation.
- Developers close local tasks, integrating late.
- Retrospective repeats the same advice.
- Review avoids presenting open uncertainties or fresh data.

Not every complaint must be acted upon, yet **no triage, no recorded decision, and no verification assignment** proves the learning loop is broken.

### 17.4. Switching to a Testable Hypothesis

Product Owner, Developers, and learner support align:

> “If we display ‘Pending Confirmation – Seat not yet reserved’ and explain when CONFIRMED applies, comprehension will rise without increasing display or booking errors.”

The team:
1. Reorders the backlog: defers animations to test the core business risk.
2. Builds a small vertical slice with acceptance criteria and permission/status tests.
3. Deploys safely to an appropriate environment/cohort to avoid harming users.
4. Measures the share of participants **answering accurately** “is your seat reserved?” after real tasks.
5. Monitors data errors, wrong alerts, access permissions, and performance.
6. Assigns an owner to gather results and a checkpoint for the Product Owner’s next decision.

### 17.5. Sprint 3 – Change Executed, Evidence Available to Re-Inspect

Suppose an **illustrative** trial tests two user samples:

| Signal | Before | After |
| --- | ---: | ---: |
| Participants tested | 30 | 30 |
| Understood PENDING correctly | 20/30 | 24/30 |
| Comprehension rate | 66.7% | 80.0% |
| Answered wrongly | 10/30 | 6/30 |
| Severe defects observed in trial | 0 | 0 |

~~~text
Before = 20 / 30 = 66.7% (rounded)
After  = 24 / 30 = 80.0%

Absolute difference = 80.0 - 66.7 ≈ 13.3 percentage points
Relative increase   = (24/20) - 1 = 20%
~~~

**Do not say “increased 13.3%” when meaning 13.3 percentage points.** Nor claim the wording caused the whole gain: two small samples may differ, prompting may vary, or confounders may exist.

Observing zero severe bugs in 30 tries **does not prove zero bugs exist**. Data quality, integration tests, and monitoring remain guardrails.

### 17.6. What Else Remains to Learn?

- Why did 6/30 still misunderstand?
- Did wording, placement, device, or prior steps cause confusion?
- Do trial participants resemble actual learners?
- Did real support requests and errors drop?
- Were older items stalled by reprioritization?
- Did any other behavior worsen after rollout?
- Should we expand samples or keep a feature flag to iterate?

The team can **keep the improvement conditionally and continue gathering evidence**, rather than declaring complete victory.

### 17.7. How Each Event Changed

| Ritual | Before | After Connecting the Learning Loop |
| --- | --- | --- |
| Planning | Pick tasks off old roadmap | Sprint Goal/PBIs reflect hypotheses to test |
| Daily Scrum | Individual reporting | Coordinate work so items reach Done |
| Review | Demo and take notes | Co-inspect Increment, drive backlog actions |
| Retro | Repeat slogans | Pick experiments with owners and review points |
| Backlog | Warehouse of every wish | Value decisions: build/test/decline with reasons |
| CI/tests | Check API existence | Check rules/timeouts/permissions and updated AC |
| Kanban | Flip statuses to report | Watch WIP, item age, and queues |
| Users | Guess comprehension | Trial, measure, and adapt |

**The lesson is not “every Sprint must push metrics up.”** Disconfirming evidence is equally valuable if it prevents wasted spend or catches risk early.

## 18. Retrospective Experiment on Review Queues: Full Example

### 18.1. Illustrative Baseline

A team observes four weeks:
- 14 items entered Review.
- 6 of 14 finished Review after waiting **over two working days**.
- 5 Started items remained un-Finished at period end.
- Developers kept pulling new work while Review was full.
- Unclear whether the cause was reviewer scarcity, oversized items, or flaky CI.

**6/14 is a signal**, not causal proof.

### 18.2. Testable Hypothesis

> “If we restrict pulling new items when Review is full and pair briefly on hard PRs, the share of items waiting over two working days in Review will drop, without worsening Definition of Done or post-release bugs.”

| Attribute | Illustration |
| --- | --- |
| **Intervention** | Check near-Done items before pulling Doing; pair on hard PRs |
| **Owner** | Developers agree on policy tracker |
| **Primary signal** | Share of items with Review wait > 2 working days |
| **Secondary signals** | WIP, work item age, throughput, cycle time |
| **Guardrails** | Tests/DoD, permission/data bugs, CI, working hours |
| **Timebox** | One Sprint to start learning; extend if sample is small |
| **Review point** | Mid-Sprint if adverse; next Retrospective |
| **Stop/change trigger** | Tests skipped, bugs rise, queue simply shifts to Verify |

### 18.3. Hypothetical Result

Suppose during the trial, 15 items finished Review, with 3 waiting over two working days:

~~~text
Before: 6/14 ≈ 42.9%
After:  3/15 = 20.0%
Difference = 20.0 - 42.9 ≈ -22.9 percentage points
~~~

Check further:
- Are items still sitting in Review without final wait times?
- Were later items smaller or less coupled?
- Did Review speed up while Verify slowed down?
- Did unlogged CI bugs appear?
- Was wait time pushed back into Ready before Started?

If conditions were non-comparable, **do not claim the trial certainly cut waits by 22.9 percentage points**. Keep testing, tune the policy, or stop based on outcomes and guardrails.

### 18.4. Difference Between Real Actions and Slogans

A real action contains:
- Problem and signal.
- Hypothesis.
- Executed intervention.
- Owner and trial window.
- Impact measurement.
- Guardrails.
- Next evidence-based decision.

Without those, “Focus more on reviews” is merely a **wish** written in meeting minutes.

## 19. Measuring Learning Loops Without Turning Them Into New Ritual KPIs

### 19.1. Ask What You Need to Know Before Picking Metrics

| Question | Possible Signal | Limit to Remember |
| --- | --- | --- |
| Does feedback arrive early enough? | Time from release/trial to useful signal | More feedback doesn’t mean better |
| Does the team decide on evidence? | Key decisions carry sources, hypotheses, owners | Never count decision logs for points |
| What did actions change? | Outcomes of post-Retro interventions | Closing actions does not equal improvement |
| Is workflow unclogging? | WIP, throughput, cycle time, aging WIP | Never rank individuals |
| Are users better off? | Task completion, comprehension, business errors, support | Needs denominators, context, confounders |
| Is quality preserved? | CI reliability, defects, incidents, recovery | Rare bugs aren’t disproven by small samples |
| Can people speak truth? | Blockers raised early, safe team feedback | Protect sensitive information |
| Does investment adapt? | Reasoned continue, stop, or pivot calls | Don’t swing budgets on one week’s noise |

### 19.2. Watching Feedback Loop Latency

Track milestones:
1. **Signal:** when feedback or event is logged.
2. **Understood:** when problem, scope, and needed facts become clear.
3. **Decision:** when authorized person picks an option.
4. **Changed:** when Increment/policy updates.
5. **Verified:** when impact data arrives.

~~~text
Signal -> Understood -> Decision -> Changed -> Verified
       |             |           |           |
       +-- wait A ---+-- wait B --+-- wait C --+
~~~

Not every wait must be eliminated at all costs: security or data choices may warrant careful checks. Yet if “Decision → Changed” stalls for three Sprints due to zero capacity, **the organization must fix prioritization/execution**, not add another feedback meeting.

### 19.3. Why “Close 10 Actions Every Retro” Is a Bad KPI

When action count becomes a target:
- People pick trivial actions leaving main bottlenecks untouched.
- Hard actions get split into tiny tasks to meet quotas.
- Governance risks get avoided as out-of-scope.
- Unfinished work gets deleted from the board.
- Nobody checks action outcomes.

One meaningful experiment carried out and learned from beats ten decorative actions. **Measure effect, not motion.**

### 19.4. Handling Conflicting Feedback

Support wants fewer calls, Marketing wants more signups, Operations wants stable load, and learners want certainty on seats. You cannot just “average everyone’s opinions.”

Publish the Product Goal, inviolable invariants, trade-offs, data sources, decision owners, safe experiments under uncertainty, and decision deadlines when cost of delay climbs.

## 20. Recurring Mistakes and Fixes

| Mistake | Why Dangerous | Fix |
| --- | --- | --- |
| Measuring Agile by attendance | Meetings full, value absent | Inspect evidence, decisions, outcomes |
| Daily Scrum as manager report | Sprint Goal uninspected | Developers adapt the plan |
| Planning assigns fixed tasks | Loses capacity adaptability | Why–What–How, Sprint Goal, DoD |
| Review is slide-only demo | No Increment/user check | Stakeholder working session |
| Review as release gate | Mixes feedback and governance | Separate mandatory controls from inspect/adapt |
| Retro writes “better communication” | Untestable, unactionable | Hypothesis, owner, trial window |
| Retro produces too many actions | Capacity overloaded, work abandoned | Pick 1–2 meaningful changes |
| Never revisiting past actions | Learning loop stays open | Check before/after, keep/tune/stop |
| Product Backlog as wish dump | Feedback yields no decisions | Triage, ordering, rationale |
| Swinging everything on latest feedback | Rework, lost focus | Weigh impact and reliability |
| Silence taken as agreement | Unconfirmed decisions | Clear decision rights |
| Treating every wish as a solution | Building wrong thing | Find user need and test hypotheses |
| Calling merge Done | Missing integration/DoD | Shared quality, product verification |
| Green CI means happy users | Tests miss outcomes | Product feedback alongside engineering |
| Testing only at Sprint end | Feedback arrives too late | Early CI, TDD, contract tests |
| Skipping tests to ship fast | Shifts risk to production | Guardrails and small releases |
| Velocity up = value up | Metrics easily distorted | Outcomes, quality, and flow |
| Watching Done items only | Old stuck items vanish | Aging WIP and cycle time |
| Relabeling blocked to lower WIP | Hides bottlenecks | Honest started/finished rules |
| Treating percentiles as hard deadlines | Bad forecasts, blame | SLE with probabilities and limits |
| Teams report local Done separately | No product Increment | Shared product ownership/DoD |
| Adding meetings when lacking authority | Higher cost, stalled feedback | Decision owners and escalation |
| Claiming causality from small samples | Baseless inference | State context and confounders |
| Confusing % and percentage points | Misstates magnitude | Compute accurately with units |
| Requiring every experiment to succeed | Hides adverse evidence | Reward responsible learning |
| Punishing blocker reporters | Transparency dies | Blameless system improvement |
| Waiting for Retro to fix critical bugs | Prolonged harm | Immediate incident response |
| Rewarding closed action count | Encourages empty rituals | Measure real action impact |
| Autonomy without authority | Feedback never changes plans | Clear authority and capacity |
| Agile equals no planning | Fails to manage risk/capacity | Adaptive forecasts, guardrails |

## 21. Guided Practice Exercises

### 21.1. Exercise A – Locate the Breakpoint (10 min)

A team:
- Holds scheduled Planning with a Sprint Goal.
- Logs three critical status-confusion notes at Sprint Review.
- Keeps notes in slides, never converting them into PBIs or decisions.
- Next Sprint keeps the old plan.
- Retrospective notes “handle feedback better.”

Identify the breakpoint, decision owner, data to inspect, and one concrete action.

**Suggested answer:** Breakpoint sits at **triage/decision → backlog/action**. Product Owner weighs value and ordering; Developers verify correctness and implement. Action should specify feedback type, PBI/owner, and review date instead of a slogan.

### 21.2. Exercise B – Goal-Focused Daily Scrum (10 min)

Story A waits in Review lacking reviewers, B sits in Verify with red CI, C sits in Ready. Sprint Goal requires accurate status flow.

Write three decisions Developers can make and an appropriate technical huddle **after Daily Scrum**.

**Answer:** help review A, fix CI on B, hold pulling C while bottleneck is full; set a targeted huddle to debug pipeline and update board. Purpose is plan adaptation, not finishing individual recitations.

### 21.3. Exercise C – Sprint Review Feedback (15 min)

Stakeholder says “demo looks fine,” yet 4/10 test learners misread PENDING. Write:
1. Two questions probing user understanding.
2. How observations differ from hypotheses.
3. Two ways to test a change.
4. Who considers Product Backlog order.
5. Guardrails on permissions and business rules.

**Hint:** Do not blindly build the first suggested fix. Assess user context, test wording/layout, uphold authoritative CONFIRMED rules and privacy.

### 21.4. Exercise D – Writing a Retrospective Action (15 min)

Rewrite “Reviews are slow so communicate better” with:
- Signal and denominator.
- Causal hypothesis.
- Small intervention.
- Owner/timebox.
- Metrics and guardrails.
- Stop or adjust triggers.

**Hint:** trial WIP policy or pairing; track review queue age, item age, throughput, defects. Do not demand 24/7 reviewer chat availability.

### 21.5. Exercise E – Careful Rate Calculation and Interpretation (10 min)

Hypothetical trial: 20/30 understood correctly before, 24/30 after.

1. Before/after rates?
2. Percentage-point change?
3. Relative increase over before?
4. Can you conclude the new label caused the gain?
5. Name confounders.

**Answer:** **66.7% → 80.0%**, **+13.3 percentage points**; relative gain **(24/20−1)×100% = 20%**. Causality unproven with small sample without checking user mix, prompting, devices, and timing.

### 21.6. Exercise F – Reading Kanban and Work Item Age (15 min)

End of day: cumulative Started = 40; cumulative Finished = 25; Doing = 4, Review = 8, Verify = 3. Five open items show high age.

1. Compute WIP two ways.
2. Which band is widest?
3. Can you conclude reviewers cause delays?
4. What extra data is needed?
5. Which policy change would you trial?

**Answer:** WIP = **40−25 = 15** = **4+8+3**. Review holds 8 items at snapshot; cause unproven. Check queue age, item history, blocked reasons, CI, sizes; trial helping review before pulling new work.

### 21.7. Exercise G – Green CI Without Value (15 min)

CI and API tests are green; learners still misread status and some requests time out.

Tasks:
- State CI’s limits.
- Write an AC for PENDING.
- Write a timeout test.
- Choose a user feedback method.
- Explain how product feedback feeds regression tests.

**Hint:** tests only guard specified rules; add checks preventing false confirmation, security tests, and real user observation.

### 21.8. Exercise H – Feedback Triage and Ownership (15 min)

Four signals arrive:
1. “We want SMS.”
2. “PENDING displays like seat reserved.”
3. “Pipeline fails on every PR.”
4. “Three stories waited in review >2 days.”

Assign product/technical/flow category, verification, owner, urgency, and guardrails.

**Hint:** SMS request doesn’t dictate solution; wrong status may need immediate user protection; red CI needs unblocking; thick Review needs workflow inquiry.

### 21.9. Exercise I – Cleaning a Feedback-Driven Product Backlog (20 min)

60 items: 12 verified bugs, 8 duplicates, 20 contextless comments, 10 out-of-goal wishes, 10 testable hypotheses.

Design a workflow:
- Triage severity and incident path.
- Merge duplicates while retaining sources.
- Gather context on vague notes.
- Decline with rationale.
- Select small experiments and checkpoints.
- Notify contributors.

Do not dump all 60 items into the next Sprint.

### 21.10. Exercise J – Designing a Two-Sprint Learning Loop (25 min)

Pick one issue: stories missing DoD, thick Review band, absent users at Review, or Retro actions repeating three Sprints.

Draft:
1. Goal and baseline.
2. One hypothesis.
3. One small change with owner.
4. Product, technical, and flow feedback.
5. Guardrails.
6. Keep/adjust/stop triggers.
7. Confounders and reporting.

**Guidance:** include **real changes and re-measurement**, not just another recurring meeting.

### 21.11. Exercise K – Critiquing a “100% Agile” Dashboard (20 min)

Dashboard shows:
- 100% Scrum events held.
- 98% attendance.
- 120 story points finished.
- 25 Retrospective actions “closed.”

Yet zero user data exists, six aging items remain un-Done, CI lacks integration tests, and production defects rise.

Write a fair critique:
- Why ceremony numbers are insufficient?
- Which metrics to add?
- Who holds authority over backlog or WIP?
- Two top actions to prioritize?

**Hint:** avoid blaming attendance; highlight missing evidence → decision → action → verification.

### 21.12. Exercise L – Communicating Disconfirming News to Stakeholders (15 min)

The team shipped a DoD-compliant Increment, yet user data disproved the product hypothesis. Leadership wants to report “success” because all tasks closed.

Write an update covering:
- Increment and quality achieved.
- User evidence.
- What was learned.
- Product Backlog decision.
- Risks and next validation plan.
- Value of catching a false hypothesis early.

### 21.13. Self-Assessment Rubric

| Capability | Not Yet | Competent | Strong |
| --- | --- | --- | --- |
| **Spotting empty rituals** | Counts meetings | Knows each Scrum event’s purpose | Pinpoints exact feedback breaks |
| **Gathering feedback** | Asks general opinions | Uses evidence and context | Combines user, technical, and flow signals |
| **Decisions** | Logs and forgets | Assigns owner, rationale, date | Knows when to test/keep/change/stop |
| **Executing improvements** | Vague actions | Small intervention and re-measure | Checks guardrails and side effects |
| **Reading data** | Watches velocity/attendance | Watches outcome, WIP, age, quality | Understands samples, % points, confounders |
| **Collaboration** | Blames individuals | Focuses on systems | Protects transparency and accountability |
| **Empiricism** | Follows calendar | Inspects and adjusts | Runs sustainable multi-Sprint learning loops |

## 22. Ready-to-Use Templates

### 22.1. Feedback Breakpoint Finder Sheet

~~~text
Product / Product Goal:
Item / Increment:
Hypothesis and success criteria:
Observation, source, sample, and time:
Feedback domain: product / technical / flow:
Breakpoint: gather / interpret / decide / execute / re-measure
Known facts and assumptions:
Decision owner:
Action, owner, deadline:
Guardrails:
Verification milestone:
How to close the loop with contributors:
~~~

### 22.2. Adaptation-Focused Sprint Review Sheet

~~~text
Product Goal:
Truly Done Increment:
Not-Done items and risks:
Changed context or needs:
User/stakeholder feedback:
Evidence and unknowns:
Options:
Product Owner decision:
PBIs added/edited/reordered/stopped:
Declined ideas and rationale:
Verifier, milestone:
Where results are shared:
~~~

### 22.3. Retrospective Action Sheet

~~~text
Systemic problem:
Baseline and metric definition:
Causal hypothesis:
Small intervention:
Owner and supporters:
Trial window:
Primary metric:
Secondary metrics:
Quality/user/people guardrails:
Confounding factors:
Stop/adjust triggers:
Review date:
Actual results and limits:
Decision (keep/adjust/stop):
~~~

### 22.4. User Feedback Sheet

~~~text
Task context and user group:
What they wanted to accomplish:
Observed behavior:
Authorized recorded feedback:
Underlying need, not just proposed solution:
Supporting data sources:
Impact/risk level:
Team hypothesis:
Safe way to test:
Decision owner:
Outcome and communication:
Data protection rules:
~~~

### 22.5. Short Decision Log

~~~text
Decision ID:
Related Feedback/PBI:
Goal:
Known facts:
Assumptions:
Options:
Trade-offs/risks:
Decision-maker:
Rationale:
Action/owner/deadline:
Verification metric or test:
Review trigger:
Who needs notification:
~~~

### 22.6. Learning-Loop Inspection Dashboard

~~~text
Data window, item definition, and goal:
Done Increments:
User outcomes:
Key feedback and sources:
Decisions changed due to feedback:
Retrospective actions executed and outcomes:
WIP, throughput, cycle time distribution:
Work item age and blocked reasons:
CI/tests, defects, and incidents:
Missing data or definition changes in window:
What cannot yet be concluded:
Next choice: keep / test / change / stop
Owner and review date:
~~~

**Templates are not new mandatory rituals.** Keep only enough information to understand, decide, and learn. Small feedback fits in a ticket; security/data decisions require proportional process and evidence.

## 23. Checklist: Is the Team Truly Inspecting and Adapting?

**Goals and transparency**

- [ ] Product Goal and user needs are stated clearly.
- [ ] Sprint Goal or flow goal is meaningful, not just a task name.
- [ ] Items missing DoD are never reported as Done Increments.
- [ ] Blockers, WIP, item age, and bugs are recorded honestly.
- [ ] Metrics specify definitions, denominators, and observation windows.
- [ ] People raising risks can report honestly without blame.

**Planning and Daily Scrum**

- [ ] Planning uses data, capacity, and prior feedback.
- [ ] Developers participate in checking feasibility.
- [ ] Sprint Goal guides choices rather than decorating boards.
- [ ] Daily Scrum helps Developers adapt plans toward the goal.
- [ ] Blockers lead to support rather than merely being repeated.
- [ ] Deep technical debates move to appropriate follow-ups.
- [ ] New facts trigger transparent adjustments instead of covert tasking.

**Sprint Review and Product Backlog**

- [ ] Review inspects Increments and progress toward the Product Goal.
- [ ] Stakeholders/users can give substantive feedback.
- [ ] Facts, hypotheses, wishes, and solutions are separated.
- [ ] Important feedback has an intake owner and decision path.
- [ ] Product Backlog changes, experiments, or stays put with rationale.
- [ ] Product outcomes are verified after changes.
- [ ] Review is not confused with a release-approval gate.

**Retrospective and technical feedback**

- [ ] Prior actions are checked before creating new ones.
- [ ] At least one concrete improvement has a hypothesis, owner, and trial window.
- [ ] Actions do not exceed capacity.
- [ ] Issues beyond team authority have escalation paths.
- [ ] CI/tests provide timely technical feedback.
- [ ] Tests/DoD, security, or recoverability are never dropped to hit KPIs.
- [ ] WIP, age, and un-Done items are watched alongside completed cycle times.
- [ ] Critical defects trigger immediate incident processes.

**Decisions and learning loop**

- [ ] Acknowledgment is never mistaken for resolution.
- [ ] Not every proposal becomes work; triage/prioritization operates.
- [ ] The team knows when to test further vs. act immediately.
- [ ] Guardrails and stop/rollback criteria exist for trials.
- [ ] Outcome, quality, flow, and learning are inspected together.
- [ ] Causality is never claimed from small samples or isolated metrics.
- [ ] Differences in item types, measurement rules, and context are checked.
- [ ] Key feedback crosses team boundaries without losing Product Goal/DoD.
- [ ] Contributors receive updates on decisions and outcomes when appropriate.
- [ ] The team can name **one decision changed by feedback**.
- [ ] Post-action verification data or a follow-up plan exists.

## 24. Summary: Success Does Not Lie in the Number of Ceremonies Held

A team can run Sprint Planning, Daily Scrum, Sprint Review, Sprint Retrospective on schedule and update Kanban daily while still **failing to learn effectively** if user assumptions go untested, technical bugs surface late, queues stay hidden, feedback never updates the backlog, or Retro actions go unexecuted.

Ask five questions:

1. **Which Increment is truly Done and produced value or learning evidence?**
2. **Which new signals differ from our expectations?**
3. **Which decisions changed, held with rationale, or need further testing?**
4. **Who executes this, when, and under what guardrails?**
5. **After the change, how were results re-verified?**

**Ceremonies create inspection opportunities; feedback supplies information; decisions and actions create adaptation.** When product, technical, and workflow loops connect, teams use Scrum, Kanban, and XP for their true purpose: **early feedback, incremental delivery of valuable software, quality protection, and continuous evidence-based improvement**.
