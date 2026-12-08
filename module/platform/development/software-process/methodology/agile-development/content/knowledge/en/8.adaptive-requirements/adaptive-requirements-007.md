# Managing Change While Preserving Goals and Decision Trails

> **Core focus:** Agile welcomes requirement changes when new information arrives, yet every significant change must answer: **Why change? Who decided? Which goal is served? What was replaced? How do we know the change produced the desired outcome?** A clear enough trail helps the team adapt without losing direction, repeating old debates, or compromising quality.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why **adaptability** and **decision traceability** reinforce each other in Agile software development.
2. Distinguish **feedback**, **requirement**, **hypothesis**, **decision**, **Product Backlog Item**, **acceptance criteria**, and **verification evidence**.
3. Design a just-enough chain linking **Product Goal → feedback & assumptions → decision → backlog/user story → tests → Increment → product outcome**.
4. Handle new requests inside and outside a Sprint, making trade-offs in scope, value, risk, and capacity explicit.
5. Use a concise **decision log** template, backlog change history, and test links so future teammates understand why changes happened.
6. Coordinate **Scrum, Kanban, and XP** practices to keep goals clear, workflow transparent, and code safe to change.
7. Evaluate change management effectiveness via **product outcomes, workflow, quality, and ability to trace decisions**.

## 2. Why Does Agile Still Need a Trail?

Suppose a team is building email account activation. A stakeholder wants social login added; support reports many verification emails arrive slowly; an operations engineer notices email retries sometimes leave multiple active verification links valid. All three inputs can lead to new requirements, yet **their urgency, value, and impact differ**.

If the team clings rigidly to everything initially planned, it risks ignoring defects directly hurting users. If the team accepts every incoming request immediately, the Sprint Goal loses meaning, team members constantly context-switch, and nobody remembers why items were prioritized.

Responsible change management must do two things simultaneously:

- **Enable learning and adjustment:** new feedback can reshape the Product Backlog, acceptance criteria, implementation, or release plan.
- **Preserve shared team memory:** goals, rationale behind choices, changed scope, remaining risks, and required verification evidence must stay easy to locate.

The Agile Manifesto values **responding to change over following a plan**. That does not render plans, docs, or initial agreements worthless. They remain useful whenever they help teams decide and align. **Traceability in Agile serves decisions and learning**, not necessarily a massive traceability matrix for every tiny detail.

### Illustrating Two Ways to Handle Change

| Situation | Uncontrolled Handling | Traceable Handling |
| --- | --- | --- |
| Users report activation emails often arrive late | Developer patches something somewhere without clear root cause or scope | Log signal and impact; clarify goal; choose fix; update acceptance criteria, tests, and observed outcome |
| Business proposes social login mid-Sprint | Added straight into Sprint because requester holds seniority | Clarify value and deadline; compare against Sprint Goal; decide whether to act now or place in Product Backlog, noting impact on active work |
| Validation rules change due to a new security need | Code tweaked and mentioned verbally | Link security requirement, policy-appropriate approver, acceptance conditions, tests, and release |
| An old decision is questioned three months later | Teammates remember differently and re-argue it | Look up context, assumptions, options weighed, decision, and evidence that prompted the shift |

## 3. Distinguishing Objects in the Change Chain

A common mistake is calling every opinion or wish an “approved requirement.” Separate these layers of information:

| Object | Role | Example |
| --- | --- | --- |
| **Signal / feedback** | What was reported or observed, not yet enough to prescribe a solution | “Users wait a long time for verification emails.” |
| **Problem to solve** | Real impact on users or the organization | “Some people cannot finish activation in time.” |
| **Assumption / hypothesis** | Explanation or prediction needing validation | “Slow email delivery is the main cause of signup drop-off.” |
| **Goal / outcome** | Result the team wants to improve, anchoring priority | “New registrants can activate accounts reliably.” |
| **Change proposal** | One candidate solution option to evaluate | “Add rate-limited resend-email functionality.” |
| **Decision** | Choice with accountable owner, rationale, and trade-offs | “Prioritize fixing email resend bugs; evaluate social login after Sprint.” |
| **Product Backlog Item (PBI) / user story** | Product work described, ordered, and progressively clarified | “As a registrant, I want to resend my verification link when no email arrives.” |
| **Acceptance criteria** | Specific business conditions verifying PBI behavior | “Resending prevents abuse and handles old links per policy.” |
| **Definition of Done (DoD)** | Shared quality bar for an Increment to count as complete | Appropriate tests, clean integration, security controls, and related ops docs |
| **Evidence / outcome** | Observations after experiments, tests, or release | Activation rate, email delivery latency, error count, user feedback |

**Traceability does not mean every object needs its own separate file.** For small changes, a PBI with rationale, acceptance criteria, and pull request link suffices. For architectural, security, contract, or cross-team shifts, write a clearer decision record.

### Distinguishing Output and Outcome

- **Output:** the team built a “Resend email” button, added an API, or closed three stories.
- **Outcome:** users activate accounts more easily and contact support less often.

If a team only logs “requirement completed” without observing outcomes, it never knows whether the change decision actually solved the problem.

## 4. A Lightweight Traceability Model: From Goal to Evidence

A just-enough link chain can be structured as follows:

~~~mermaid
flowchart TD
    A["Product Goal / user outcome"] --> B["Signals, feedback, hypotheses"]
    B --> C["Prioritization decisions and trade-offs"]
    C --> D["Product Backlog Item / user story"]
    D --> E["Acceptance criteria and tests"]
    E --> F["Increment meeting Definition of Done"]
    F --> G["Release, feedback, and live metrics"]
    G --> H["Evaluate hypothesis, next decision"]
    H --> C
    H --> A
~~~

This diagram shows **traceability logic**, not a rigid waterfall sequence. Sometimes production feedback exposes a defect needing immediate repair; sometimes a technical spike or user interview happens before creating a PBI. Either way, the chain helps ask sharp questions about purpose and evidence.

### 4.1. Link What Is Useful, Avoid Duplicating Docs

A team using an issue tracker and Git can choose:

| Storage Place | Info to Include | Useful Links |
| --- | --- | --- |
| **Product Goal / product objective** | Desired outcome, context, and how progress is recognized | Backlog epic/theme and outcome data source |
| **PBI or user story** | Who needs it, why valuable, status, acceptance criteria | Goal, input feedback, related decisions |
| **Decision log** | Choice made, rationale, options weighed, trade-offs, date, and owner | PBI, policy docs, experiments, or evidence |
| **Pull request, commit, tests** | What changed in the system and how it was verified | PBI ID, acceptance criteria, build |
| **Release notes / dashboard** | What shipped, known impact, observed results | PBI, decisions, and quality/outcome signals |

A **purely illustrative** link chain:

~~~text
PG-01: New users activate accounts successfully
  └── OBS-08: Feedback that verification emails arrive slowly
      └── DEC-017: Prioritize fixing resend flow, defer social login
          └── PBI-184: Controlled verification-link resend
              ├── AC-1: Clear status feedback
              ├── AC-2: Block duplicate resend abuse
              ├── TEST-184: Verify main and error behaviors
              └── PR-245: Implement and test change
                  └── RELEASE-1.8: Deployment with new capability
                      └── METRIC-ACT: Activation rate and resend errors
~~~

These IDs illustrate **the path from rationale → implementation → verification**, not a mandatory naming convention. If your tools already support bidirectional links, leverage them instead of building spreadsheets or copying text across multiple places.

### 4.2. How Much Traceability Is Needed?

| Change Scale | Example | Suggested Minimum Trail |
| --- | --- | --- |
| **Small, narrow scope** | Typo fix or copy tweak without logic change | Issue/PR, brief purpose, how verified |
| **Business-impacting** | Changing account-lock rules or email resend flow | PBI, before/after acceptance criteria, decision, tests, outcome |
| **Cross-team or architectural** | Changing auth mechanism or multi-system API contract | Dedicated decision record, options & trade-offs, consulted owners, migration plan |
| **Safety, security, regulatory, or critical transactions** | Changing access controls or data retention rules | Trail matching org policy and obligations, verification evidence, approvals where required |

Pragmatic rule: **the more people affected, the higher the reversal cost, or the greater the risk, the clearer the trail needs to be**. Never turn a one-line text edit into a multi-page approval dossier.

## 5. End-to-End Process for Handling Change Requests

Changes can appear anytime; what matters is that the team knows **who decides and how everyone learns of the decision**.

### Step 1 — Capture the Signal Without Rushing to Lock a Solution

When receiving a request, state clearly:

- **Source:** customer feedback, ops observation, metrics, research, regulation change, or internal assumption?
- **Problem:** how are users affected, with what severity and frequency?
- **Confirmed facts:** reproduction examples, relevant logs, data, or domain contact?
- **Unknowns:** what root causes, blast radius, fix options, and risks remain assumptions?

For example, “Add social login right now” is a **proposed solution**, not yet stating the underlying problem. A better question: “Which user segment fails to finish registration with current methods, and what evidence shows it?”

### Step 2 — Triage Required Response Speed

| Category | Prioritization Approach |
| --- | --- |
| **Incident causing data loss, critical failure, or safety risk** | Trigger policy-aligned incident response, act immediately with owners, log impact |
| **Mandatory change with external deadline** | Verify constraints, deadline, and owners; clarify what other work must shift |
| **Feedback altering product hypotheses** | Compare with Product Goal, consider adjusting backlog or experiment scope |
| **Useful but non-urgent idea** | Add to Product Backlog, gather supporting evidence, order appropriately |
| **Technical implementation detail** | Developers discuss and adapt within their scope while meeting criteria and quality bars |

Triaging sets **response cadence**, not excuses to dismiss stakeholders. Urgency must be justified; if everything gets tagged “urgent,” the team loses its ability to protect active work.

### Step 3 — Connect to Goals and Assumptions

Ask:

1. Which **Product Goal**, user goal, or mandatory obligation does this serve?
2. Does it relate to the current **Sprint Goal** or flow policy?
3. If deferred for now, what are the real consequences and opportunity cost?
4. Is the new data strong enough to reverse an earlier decision, or should we run a small experiment?

Not every request outside the Sprint Goal is rejected. It may hold huge value for the Product Backlog, next plan, or separate discovery. Finding **the right spot in the workflow** prevents arbitrary interruptions.

### Step 4 — Weigh Options and Trade-Offs

Never ask only “Do we do it or not?” Sound decisions usually compare at least these options:

- **Do it now** and adapt active work with openly communicated impact.
- **Tackle a small slice** enough to cut risk or test an assumption.
- **Place in the backlog** to refine and order later.
- **Decline for now** due to insufficient evidence, benefit, or feasibility.

Weigh value, urgency, risk, dependencies, capacity, learning potential, and **what must be delayed or dropped**. Estimate just enough to decide; not every proposal warrants a major research project.

### Step 5 — Confirm Decision and Accountability

For the **Product Backlog**, the Product Owner is accountable for maximizing product value and effective Product Backlog management in Scrum; stakeholders contribute input. Developers are accountable for execution planning and work quality within their scope.

For changes touching safety, contracts, data, or regulations, other owners or departments may need consultation or sign-off per policy. **Never assume the Product Owner can unilaterally waive mandatory constraints.**

Record at minimum **choice made, rationale, accountable owner, timestamp, and impact on plans/commitments**.

### Step 6 — Update Only Affected Artifacts

Depending on the case, update:

- **Product Backlog** order and content.
- **Sprint Backlog** or Kanban policies to reflect shifted priorities, scope, or active work.
- **User story and acceptance criteria**, normal examples, boundaries, and errors.
- **Tests**, code, and relevant integration or operational docs.
- **Decision log** if changing solutions or constraints carries major impact.

Do not rewrite every document from scratch. What is essential is **never letting active acceptance criteria diverge from implemented code and tests without an explainable reason**.

### Step 7 — Verify the Increment and Revisit Outcomes

After implementation, confirm:

- Delivered work **meets Definition of Done** and applicable quality constraints.
- New behavior satisfies agreed acceptance criteria.
- Existing required behavior did not regress, especially critical safety and business flows.
- Post-release data validates the original hypothesis without harmful side effects.

If outcomes fall short, keep learning and updating decisions rather than declaring “ticket is Done.”

## 6. Short, Reusable Decision Log Template

You do not need lengthy minutes for every tweak. For significant decisions, a **decision log / decision record** fits onto one short card or page:

~~~markdown
## DEC-017 — Prioritize Stabilizing Email Verification

- Date: 2026-11-23 (illustrative example)
- Status: Selected, awaiting outcome verification
- Accountable decision maker: Product Owner
- Related goal: PG-01 — New registrants activate successfully
- Signal: OBS-08 — Verification emails arrive slowly in some cases
- Problem: Users abandon before activating; root cause not yet fully clear
- Options considered:
  1. Build social login immediately in this Sprint
  2. Fix email resend flow and measure outcome
  3. Keep current scope unchanged
- Decision: Choose (2); move social login to backlog to clarify value
- Rationale: Aligns with Sprint Goal; tackles signal blocking main flow
- Trade-offs: Defer social login evaluation; trim secondary UI polish
- Verification criteria: PBI-184, AC-1..AC-3, TEST-184
- Monitoring: Activation rate, resend errors, support feedback
- Review point: Once sufficient usage data arrives for next decision
- Links: PBI-184, PR-245, related ops docs
~~~

IDs and dates in the template are **illustrative**. A team may keep only 5–7 fields if the rest lives in the issue tracker. What matters is that any reader can tell **what was decided, on what grounds, and when to revisit**.

### 6.1. Decisions Can Change, Yet History Must Stay Readable

When new evidence arrives, **do not silently overwrite an old decision with the new one** as if the team always knew. Instead:

- Mark the old record as **“superseded”** and link to the new record.
- Briefly note the **new evidence** prompting the pivot.
- Update related PBIs, acceptance criteria, and tests.

Example: DEC-017 prioritized email. After gathering enough data, the team finds a user segment lacks timely email access; a new decision prioritizes an alternative verification method. Both decisions can be **sound in their own time** under differing conditions and evidence.

### 6.2. Distinguishing Product vs. Architectural Decision Records

If a change affects UI, user behavior, and product priorities, decisions usually link straight to PBIs and outcomes. If a change involves **long-lived architecture** (e.g., migrating an event platform), an **Architecture Decision Record (ADR)** captures technical context, options, constraints, consequences, and migration path.

Do not force every minor question into an ADR. Nor leave multi-year architectural choices buried in private chat messages.

## 7. Managing Change in Scrum: Stable Goals, Adaptive Scope

Scrum rests on **transparency, inspection, and adaptation**. The Product Backlog is an emergent list updated as understanding grows. The Sprint Backlog holds the Sprint Goal, selected PBIs, and an actionable plan; Developers adapt the plan as they learn.

### 7.1. Three Elements to Distinguish

| Element | Stability and Adjustment Mechanism | Meaning When Requirements Change |
| --- | --- | --- |
| **Product Goal** | Longer-term objective guiding the Product Backlog; revisited on major context shifts | Ask whether the change serves the product outcome |
| **Sprint Goal** | Single objective for the Sprint, creating focus | Never accept changes that endanger the Sprint Goal mid-Sprint |
| **Detailed scope / Sprint Backlog** | Clarified, updated, and negotiated as learning grows | Developers and Product Owner negotiate scope while protecting the Sprint Goal |

Per the Scrum Guide, **no changes are made that would endanger the Sprint Goal and quality does not decrease**. If the Sprint Goal becomes obsolete, **the Product Owner has the authority to cancel the Sprint**. That mechanism is for genuine context shifts, not routine interruption handling.

Mid-Sprint, evaluate new requests against the goal. Fixing an email-sending bug may support the Sprint Goal; adding social login likely fractures focus unless proven essential for the current objective.

### 7.2. Discussions Across Scrum Events

- **Sprint Planning:** use feedback and priority decisions to define why the Sprint is valuable, pick work, and plan how to achieve the Sprint Goal.
- **Daily Scrum:** Developers inspect progress toward the Sprint Goal, spot blockers, and adapt their plan. Do not turn it into a permission gate for every technical adjustment.
- **Sprint Review:** inspect the Increment and current context with stakeholders; new insights can lead to Product Backlog adaptations.
- **Sprint Retrospective:** inspect collaboration effectiveness, including how new requests arrive, decision wait times, and priority-shift impacts; pick actionable improvements.

Note: **Backlog refinement** can happen continuously to clarify and split PBIs, though it is not a fixed official Scrum event in the Scrum Guide.

## 8. Managing Change with Kanban and XP

### 8.1. Kanban: Making Workflow Impact Visible

When work arrives continuously, teams can use a board:

~~~text
Unprioritized -> Ready -> In Progress -> Verifying -> Done
                   |          WIP         |
                   +--- Blocked items shown ---+
~~~

Column names and WIP limits are **context-specific agreements**, not mandatory templates. When an urgent request arrives, ask:

1. Does this genuinely need to jump ahead of active work?
2. If pulled immediately, **what must pause or wait**, and who needs to know?
3. Which active items are blocked waiting on decisions?
4. Is the expedited-work policy clearly documented and applied consistently?

Kanban helps measure **WIP, cycle time, throughput, and work item age**. A supposedly “quick” priority swap that ages multiple other items or spikes context-switching becomes visible. Never use completed-item count alone to pressure the team into taking more requests.

### 8.2. XP: Changing Requirements While Protecting Behavior

Requirement changes usually trigger code changes. **Extreme Programming (XP)** practices lower cost and risk:

- **Behavioral tests and TDD where helpful:** express new rules via verifiable examples.
- **Continuous Integration:** spot conflicts and regressions quickly as changes merge.
- **Refactoring:** keep code easy to modify without accidentally breaking still-valid behavior.
- **Pair programming / code review:** share understanding and clarify business/design boundaries.
- **Incremental release and observation:** limit change blast radius where the system supports it.

Lots of automated tests alone do not confirm **product value**. Technical tests confirm rules execute as specified; post-release metrics and feedback confirm those rules actually solve user problems.

## 9. End-to-End Scenario: A New Request Arrives Mid-Sprint

### 9.1. Context Before Change

A team is building an online learning platform. The current **Product Goal** is helping new learners activate accounts and start their first lesson smoothly. In a two-week Sprint, the **Sprint Goal** is:

> “New registrants can verify their email through a clear, reliable flow and know what to do if the email has not arrived.”

Related PBIs include showing verification status, rate-limited email resend, and clear error messages. The team has an agreed Definition of Done covering tests, security, and operability.

Mid-Sprint, **two signals** arrive:

- **Signal A:** support shares cases of late verification emails or confusing duplicate resends.
- **Signal B:** sales asks to add social login because an enterprise prospect expressed interest.

Both signals deserve a hearing, yet **neither automatically becomes work inside the current Sprint**.

### 9.2. Analysis and Options

| Option | Link to Goal | Impact / Risk | Recommendation |
| --- | --- | --- | --- |
| Keep every plan detail untouched, ignore Signal A | Sticks to initial list but ignores a direct user blocker | Risk shipping a feature that still frustrates users | Do not choose |
| Build social login immediately due to Signal B | Potentially valuable long-term; unclear alignment with Sprint Goal | Adds integration, security, tests, dependencies, and context switching | Clarify need, place in Product Backlog |
| Clarify A and adjust resend flow within Sprint Goal | Directly serves current outcome | Requires updating criteria and tests; may trim secondary UI | **Prioritize after checking impact** |
| Cancel Sprint to pivot entirely | Warranted only if Sprint Goal is genuinely obsolete | Severe disruption; no evidence supporting obsolescence | Unwarranted |

**Illustrative decision:** Product Owner and Developers collaborate, choosing to investigate and handle resend edge cases threatening the Sprint Goal. They negotiate trimming minor UI polish to protect time for integration testing. The Product Owner places social login in the Product Backlog to validate value, constraints, and future priority.

### 9.3. Updating User Story and Acceptance Criteria

**Clarified user story:**

> As someone who just registered an account, I want to know what to do if my verification email has not arrived so that I can finish activation without receiving confusing duplicate links.

**Example acceptance criteria after discussion:**

~~~gherkin
Feature: Controlled verification email resend

Scenario: Unverified user requests a resend
  Given the account is in unverified status
  And the user is eligible to resend per current policy
  When the user requests a verification email resend
  Then the system confirms the request was accepted without leaking sensitive data
  And records processing outcomes for error monitoring

Scenario: Consecutive requests exceed limit
  Given the user has exceeded the resend limit per current policy
  When the user requests another resend
  Then the system does not send unlimited emails
  And displays appropriate guidance without revealing security internals

Scenario: Account already verified
  Given the account has already been verified
  When a verification link resend is requested
  Then the system does not issue an unnecessary new verification flow
  And displays the appropriate account status

Scenario: Email delivery service fails
  Given the email delivery service experiences a temporary failure
  When a resend request is processed
  Then the system logs the failure and follows the retry policy
  And does not claim the email was sent without corresponding evidence
~~~

Sending limits, token expiration policies, testability, and error copy must align with real security rules. Never hardcode specific numbers like “max three resends per hour” unless business and security constraints were verified.

### 9.4. Recording Before/After Traceability

| Traceability Question | Before Feedback | After Decision |
| --- | --- | --- |
| **Goal** | New users verify email reliably | **Unchanged** |
| **New info** | Lacked concrete resend failure examples | Added Signal A and reproduction cases |
| **Scope** | Display flow, basic resend, error messages | Clarified duplicate handling, rate limits, failures; deferred secondary UI |
| **Other proposal** | No social login in Sprint | Logged Signal B, placed in Product Backlog for discovery |
| **Acceptance criteria** | Vague on error states and repeated sends | Added boundaries and appropriate feedback |
| **Testing** | Mostly happy-path checks | Added tests for retries, verified accounts, service errors |
| **Decision** | Pre-feedback Sprint plan | Recorded decision maker, rationale, impact, PBI/test links |
| **Outcome evidence** | No post-change data yet | Plan to track verification rate, resend errors, support volume |

### 9.5. Checking Outcomes Post-Release

The team does not declare success merely because the “Resend” button works. Monitor metrics such as:

- Share of new accounts activating within a consistently defined timeframe.
- Resend error rates, repeat requests, and abuse signals.
- Support tickets related to verification emails, normalized by time and user volume.
- Critical defects, delivery service stability, and real user feedback.

If numbers improve, the team gains evidence to keep or expand the solution. If send errors drop yet activation rates stay flat, revisit hypotheses around drop-off causes and inspect other registration steps.

**Lesson learned:** traceability is an explainable chain from **signal → goal → decision → behavior → evidence**, not merely a ticket edit log.

## 10. Avoiding Two Extremes: Chaotic Change vs. Heavy Bureaucracy

| Extreme | Symptoms | Consequence | Fix |
| --- | --- | --- | --- |
| **Ad-hoc changes** | Requests dropped straight into active work via DMs | Rising WIP, unclear priority, nobody knows why scope shifted | Route through shared intake and transparent prioritization |
| **Frozen requirements** | Crucial new info ignored because “the spec was signed off” | Ships exact old spec while missing real needs | Evaluate changes on evidence and value |
| **Too little recording** | Decisions live only in calls | Absent teammates misunderstand; debates repeat | Summarize rationale, owner, impact, and links in a searchable spot |
| **Excessive recording** | Every copy tweak needs multi-page forms | Long wait times, duplicated stale docs | Match trail depth to risk and impact |
| **HIPPO prioritization** | Loudest or highest-ranking voice jumps the queue | Product goals and backlog lose meaning | Require problem statement, evidence, and trade-offs |
| **Rewriting AC post-hoc to legitimize incomplete work** | Criteria altered to turn unfinished work into “Done” | Loss of objective evaluation baseline | Discuss changes openly, preserve history, re-verify |
| **Changing code without updating tests** | New behavior lacks confirmation checks | Regressions and recurring misunderstandings | Keep stories, acceptance criteria, and tests synced |
| **Treating every change as urgent** | Priority rules bypassed constantly | Workflow gridlock, zero predictability | Define service classes / expedite rules and review afterward |

**Practical principle:** change fast where easily reversible with low risk; record and verify more thoroughly where impact is high, reversal is hard, or specific compliance rules apply.

## 11. Measuring Change Management Effectiveness

Closing lots of “change requests” does not prove a team manages change well. Examine **decision clarity, workflow impact, quality, and product value**.

| Signal | Question It Helps Answer | Careful Usage |
| --- | --- | --- |
| **Decision wait time** | How long does a well-formed request wait for a go/no-go decision? | Separate true waiting from necessary investigation time |
| **Count / age of items blocked on vague requirements** | Does the team frequently stall for missing owners or criteria? | Analyze root causes; avoid blaming individuals |
| **WIP, cycle time, throughput** | Does reprioritization cause bottlenecks and context switching? | Keep measurement definitions stable across work types |
| **Reopen rate from misunderstood requirements** | How much rework arose from vague decisions or criteria? | Separate misunderstanding rework from valuable learning pivots |
| **Post-release defects** | Did requirement shifts introduce regressions or new risks? | Weigh severity, blast radius, and observation window |
| **Decision retrievability** | Can a new teammate find why a rule exists? | Spot-check key decisions rather than forcing logs for every click |
| **Product outcome** | Did changes actually improve the stated user problem? | Inspect before/after, segments, confounders, and confidence |
| **Sprint Goal disruption rate** | Do changes repeatedly derail team focus? | Do not label every mid-Sprint change wrong; inspect cause and value |

### A Process Improvement Experiment

**Observation:** the team has to re-ask business rules across many PBIs; several decisions exist only in private chats.

**Hypothesis:** for high-business-impact PBIs, recording a brief **goal, decision owner, two edge cases, and test links** will cut clarification waits and misunderstanding reopens.

**Experiment:** apply the lightweight template to select PBIs across two cycles, without forcing extra forms on minor edits.

**Measure:** wait times, reopens from unclear criteria, related defects, and time spent documenting.

**Evaluate:** if documentation time climbs without lowering re-asking or defects, adjust the template or practice; never assume more docs automatically help.

Durations and metrics here are **experiment design suggestions**, not universal standards for every team.

## 12. Practical Checklist When Receiving a Change

Ask these before pulling a change into active work:

1. **What is the real problem?** What examples, signals, or evidence exist, and what remains an assumption?
2. **Which goal does it serve?** Which Product Goal, Sprint Goal, user outcome, or mandatory constraint?
3. **How urgent is it?** If not done right now, what is the actual consequence?
4. **Who is accountable to decide?** Who needs to be consulted?
5. **What are the options and trade-offs?** What must be delayed, dropped, split, or redirected?
6. **What must be recorded for future readers?** Rationale, date, status, PBI links, superseded decisions?
7. **How do behavior and tests change?** Have acceptance criteria, Definition of Done, and regression risks been reviewed?
8. **When do we review outcomes?** Which metrics confirm value; which signals trigger stopping or pivoting?

If a request’s goal is unclear, clarify before investing heavily. During severe incidents, act urgently as duty requires, then record rationale, risks, and post-incident follow-ups appropriately.

## 13. Applied Exercises

### Exercise 1 — Triaging Mid-Sprint Requests

A team has the Sprint Goal “New users can register and verify accounts successfully.” Three requests arrive:

1. A discovery that some verification links can be reused against security policy.
2. Marketing wants to change an icon color on the homepage.
3. A customer suggests adding social login, with no data yet on how many users are affected.

**Task:** classify response urgency, identify who participates in deciding, state Sprint Goal impact, and pick where to record results.

**Hint:** (1) likely needs immediate handling based on risk and policy; (2) usually enters the backlog for later ordering absent other constraints; (3) clarify the problem and evidence first before prioritizing.

### Exercise 2 — Mapping Traceability from Goal to Verification

A ticketing system has the Product Goal “Reduce incomplete ticket bookings.” Users report ticket prices changing after entering payment details. The team decides to display the final price clearly and require confirmation right before payment.

**Task:** build a link chain containing:

- Product Goal and initial signal.
- Decision, rationale, and one option considered but not chosen.
- One user story and at least three acceptance criteria.
- Related tests and post-release metrics to monitor.

**Hint:** cover what happens when price shifts or price feeds are unavailable; never confirm payment at a price the user has not approved.

### Exercise 3 — Writing a Replaceable Decision Record

Suppose a team uses email verification and receives a proposal to switch to SMS OTP. Write a decision record under 200 words covering: context, goal, options, security/cost risks, decision owner, rationale, verification criteria, and review triggers.

One month later, suppose new evidence shows SMS fails for a key user segment. Add **a new decision record linking back to the old one**, without erasing historical rationale.

### Exercise 4 — Spotting Heavyweight Process

A team requires every UI copy tweak to carry a five-page dossier and three approval tiers. Simple message bugs wait over a week, while major security changes have no links to tests.

**Task:** propose a **risk-based traceability policy** distinguishing minor fixes, business changes, and security changes. Name two metrics to test whether the new policy works.

**Hint:** minor tasks can use issues/PRs; high-impact changes need decision records and evidence; measure decision wait time alongside defects or rework.

### Exercise 5 — Auditing a Real Change

Pick a requirement that changed in your own project and fill in this template:

~~~text
Original requirement:
Product Goal / user problem:
New info prompting review:
Confirmed facts / remaining assumptions:
Options considered:
Decision and accountable owner:
Rationale, trade-offs, deferred/dropped work:
Affected PBIs and acceptance criteria:
Tests/docs/release updates needed:
Post-change evidence to observe:
Decision review timing and conditions:
~~~

**Self-check criterion:** could someone who missed the original meeting use this trail to explain **why the requirement changed, what currently holds true, and how outcomes must be verified**?

## 14. Summary

Agile manages change neither by discarding plans nor by defending plans blindly against feedback. An adaptive team needs **a clear path from goals to decisions and from decisions to outcomes**.

Remember:

- **Separate feedback from committed requirements:** listen to users, clarify the problem, check evidence, and weigh options.
- **Anchor on goals:** Product Goal and Sprint Goal clarify when to shift scope and when to protect focus.
- **Record rationale and trade-offs just enough:** decisions, owners, links, and review triggers matter far more than page counts.
- **Keep behavior synced with criteria and tests:** changes must flow through acceptance criteria, Definition of Done, and proper verification.
- **Expose the cost of interruptions:** Kanban and flow metrics reveal impacts on WIP, wait times, and completion capability.
- **Use XP engineering practices to pivot safely:** CI, tests, refactoring, and technical collaboration reduce regression risk.
- **Close the feedback loop:** observe post-release outcomes, preserve history, and stay ready to supersede old decisions when stronger evidence arrives.

> **Guiding question:** “If someone asks six months from now why the team chose this path over another, can they find the goal, evidence, decision maker, implemented changes, and outcomes to judge for themselves?”

### References

- [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [12 Principles](https://agilemanifesto.org/principles.html) — valuing responding to change, collaboration, incremental software, and continuous improvement.
- [The Scrum Guide](https://scrumguides.org/scrum-guide.html) — Product Goal, Product Backlog, Sprint Goal, Sprint Backlog, inspection/adaptation, Definition of Done, and Scrum accountabilities.
- [The Kanban Guide](https://kanbanguides.org/) — workflow definition, flow policies, WIP, and work-tracking metrics.
- [Agile Alliance — Extreme Programming](https://agilealliance.org/glossary/xp/) — technical practices lowering the cost of change and accelerating early feedback.
