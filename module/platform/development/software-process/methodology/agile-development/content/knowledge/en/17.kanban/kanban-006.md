# Clarifying State Transition Policies and Completion Criteria

## 1. Why a Kanban Board with Columns Is Still Not Enough

A software development team can set up a board with **To Do → In Progress → Review → Done** in minutes. Yet if each person holds a different view of when a card moves columns, the board fails to reflect actual work status:

- One member moves a card to **Review** the moment a pull request is opened; another moves it only after automated checks pass.
- One person marks **Done** upon finishing coding; another waits for integration, testing, and release.
- A blocked card gets pushed back to **To Do** so it "doesn't count toward WIP," even though work already started.
- A card sits in **Review** for days with no owner while the team keeps pulling new work.
- A post-release bug triggers arbitrarily "reopening" items, altering published throughput metrics.

In that situation, the board stays colorful yet fails to help the team **control workflow (flow)** or determine when value can be delivered.

**Workflow transition policies** are explicit rules specifying when an item may be accepted, started, pulled forward, queued, reworked, or finished. **Completion criteria** define what evidence is required before calling an item Done. Together they ensure everyone sees **the same truth about work**, collaborates on evidence, and improves continuously.

In the **AGILE_DEVELOPMENT** module, Kanban supports adaptive software development by visualizing work, limiting work in progress (WIP), establishing delivery cadence, and measuring flow. Clear policies link these goals to user stories, backlogs, early feedback, XP engineering practices, and quality commitments adopted by the team.

> **Core Message:** Cards move columns because **transition conditions are satisfied**, not merely because someone wants to signal they are busy or finished their personal piece.

## 2. How Does Kanban Manage Work?

### 2.1. Three Core Practices

As framed in *The Kanban Guide*, Kanban is a strategy for optimizing **value flow** through a workflow using three core practices:

1. **Define and visualize a workflow:** define and visualize how work moves from start to finish.
2. **Actively manage items in a workflow:** proactively manage items moving through the flow, watching WIP limits, blocked work, and completion opportunities.
3. **Improve the workflow:** enhance flow based on observation and real metrics.

Kanban **is not just a board**. The team must define how its work system operates, test it on real work, and adapt whenever waiting, bottlenecks, or quality issues surface.

### 2.2. Definition of Workflow (DoW)

A **Definition of Workflow (DoW)** describes how a team defines and runs its workflow. Key components include:

| Component | Question to Agree On | Example |
| --- | --- | --- |
| **Work items** | Which item types flow through the system? | User stories, production defects, technical improvements. |
| **Started point** | When does work begin counting as started? | First pulled from Ready into Developing. |
| **Finished point** | When does work exit flow and count as finished? | Verified and delivered to the target environment per policy. |
| **Workflow states** | Which states exist between those two milestones? | Developing, Review, Verify. |
| **WIP controls** | How does the team limit unfinished work? | Max 3 items in Developing, 2 in Review. |
| **Explicit policies** | What rules govern intake, movement, blocking, exceptions, and completion? | Move to Verify only after review passes and test build is ready. |
| **Service Level Expectation (SLE)** | How long is an item expected to take, at what probability? | From history: roughly 85% of similar items finish in 8 days or less. |

These are **policies of the work system**, not an immutable document. Teams can start lean, publish them openly, and adjust with evidence. Kanban does not force every team to use identical column names, WIP limits, or staffing structures.

### 2.3. Work States Differ from People States

Kanban columns should describe **an item's condition in the value-creation process**, not merely who currently holds the ticket.

For instance, "Waiting for QA" and "In Testing" can be distinct states if waiting is a major bottleneck. Conversely, a small team testing right inside development may not need both columns.

Too few states hide wait times; too many states create administrative overhead. Pick granularity **sufficient to spot where work stalls and where decisions are needed**.

## 3. Clarifying Start Points, Finish Points, and System Boundaries

Before writing transition policies, agree **which workflow is being measured**.

### 3.1. Distinguishing Unaccepted Requests from Started Work

Suppose a team selects this workflow:

~~~mermaid
flowchart LR
    B["Backlog"] --> R["Ready"]
    R --> D["Developing"]
    D --> C["Review"]
    C --> V["Verify"]
    V --> F["Done"]
    C -. "Needs fixes" .-> D
    V -. "Failed verification" .-> D
~~~

**Illustrative conventions:**

- **Backlog:** needs or opportunities not yet pulled into execution flow.
- **Ready:** items clear enough for the team to pull when capacity opens; not yet counted as started.
- **Developing:** item has been pulled into execution; **this is the Started point**.
- **Review:** result awaits or undergoes inspection against agreed standards.
- **Verify:** integrated behavior and completion conditions are verified.
- **Done:** item satisfies the workflow's delivery criteria; **this is the Finished point**.

Teams may use other intermediate columns. What matters is **clear Started and Finished points applied consistently when logging metrics**.

### 3.2. How Far Does "Done" Actually Go?

In practice, **Done** gets interpreted many ways:

1. Code written.
2. Pull request approved.
3. Integration testing passed on staging.
4. Product ready for release.
5. Released to target users and verified operating.

Those milestones **are not equivalent**. The team must pick a Finished point matching its service type and measurement goal.

Throughout this lesson's running example, **Done means capability has been deployed and verified for pilot learners on the agreed target environment**, meeting acceptance criteria and mandatory quality standards. If an organization stops Done at release-ready, it should **separate internal completion metrics from time spent waiting for users to receive value**.

No Kanban rule forces Done to mean production; however, **what Done means must be published clearly**. Right after changing the Done definition, never compare prior and subsequent data periods directly without noting the change.

### 3.3. Three Milestones to Measure Consistently

An item may have three noteworthy timestamps:

~~~text
Request created: 01/06
Started:         04/06  (pulled into Developing)
Finished:        10/06  (met conditions for Done)
~~~

If measured in calendar days using timestamp differences:

- **Time from request creation to completion:** 9 days (01/06 → 10/06).
- **Cycle time:** 6 days (04/06 → 10/06).
- **Wait time before start:** 3 days (01/06 → 04/06).

These numbers hold only under **the stated milestones, calendar rules, and precision**. Another team might use business days or hourly timestamps. Never alter milestones arbitrarily to flatter cycle time.

## 4. Writing Explicit Policies for Each State

A useful policy answers: **when an item enters a column**, **when it exits**, **who verifies**, **where evidence lives**, and **how exceptions work**. You don't need giant checklists for every card, yet at critical handoffs rules must be concrete enough for multiple people to apply uniformly.

### 4.1. Example Policies for a Web Development Team

| State | Entry Criteria | Exit / Transition Criteria | Notes |
| --- | --- | --- | --- |
| **Backlog** | Need recorded with source/context. | Prioritized and clarified enough for Ready. | Stale or low-value ideas may be deferred or dropped. |
| **Ready** | User goal, core behavior, boundaries, and major dependencies clear enough; no blocking prerequisite preventing start. | WIP capacity open, owner/collaborators ready; pull into Developing. | Ready does not mean every detail is known upfront. |
| **Developing** | Item pulled under pull policy and Started logged. | Change eligible for review, relevant local/CI checks green; context and verification steps provided. | Do not move merely because a branch was created or partial code written. |
| **Review** | Change and preliminary check evidence ready for inspection. | Blocking comments resolved, authorized reviewer approves; integration build for Verify ready. | If fixes needed, return to Developing or show rework per rule. |
| **Verify** | Change reviewed and integrated into suitable verification environment. | Acceptance criteria, required tests, access controls, data, and delivery conditions pass. | If tests fail, return for fixes with clear state visibility. |
| **Done** | Evidence confirms all completion conditions met and capability delivered at chosen Finished point. | Exits workflow. | If defects surface post-Done, apply transparent defect/reopen policy. |

In an operations team with mandatory safety or release sign-offs, policies can add fitting states or conditions. Never skip organizational controls solely to reduce column counts.

### 4.2. Writing Verifiable Rules

**Vague:** "Move to Review when dev is nearly done."

**Clearer:** "Move to Review when changes are pushed to the review branch, include behavior notes, evidence of unit tests or suitable checks, and no known build failures block reviewer inspection."

**Vague:** "Mark Done after QA says OK."

**Clearer:** "Done when acceptance criteria and mandatory controls pass on the integrated build, data states are valid, no severe policy-violating defects remain, and capability has reached the target environment/users defined for Finished."

Avoid unverifiable phrases like **"basically done," "looks okay," "almost ready," or "someone glanced at it"** as sole transition conditions.

### 4.3. Evidence Need Not Always Be Manual Paperwork

Evidence can include:

- Test pipeline results and build links.
- Pull request and review with recorded decision.
- Contract/integration test results in the designated environment.
- User scenarios confirmed with the Product Owner or business owner.
- Deployment success signals and smoke tests on the target environment.
- Brief notes on remaining exceptions/assumptions.

When automated tools verify criteria, automate to avoid repetitive manual steps. However, **green automated checks do not replace confirming the right business need**, especially where tests miss vital behaviors.

## 5. Pull Policies and WIP Limits

### 5.1. Pull Means Accepting Work Only with Capacity

In a Kanban system with **pull**, the next step accepts an item only when appropriate capacity exists and entry conditions are met. This contrasts with **pushing** work into the next column despite overload there.

For instance, Review has a WIP limit of 2. If two items currently sit in Review, the team does not simply push a third item there because "coding is done." Instead, they can:

- Prioritize helping clear pending reviews.
- Check whether impediments or a single approver became a bottleneck.
- Collaborate to finish one item before pulling the next.
- Invoke a transparent exception policy if a genuine emergency arises.

**A WIP limit is a flow-control policy**, not a measure of who works hardest.

### 5.2. Example Per-Step WIP Limits

| State | Illustrative Limit | Current | Decision |
| --- | ---: | ---: | --- |
| Developing | 3 | 2 | May consider pulling if Ready and capacity allow. |
| Review | 2 | 2 | Do not pull into Review under normal policy; help finish reviews. |
| Verify | 2 | 1 | Room available once an item meets entry conditions. |

Limits are **illustrative only**; Kanban mandates no fixed numbers. Teams can limit individual columns, column pairs, the whole workflow, or use other controls as long as WIP restriction stays clear and effective.

An item **that has Started yet is blocked remains work in progress** until Finished. Do not arbitrarily exclude it from WIP to open new work and make reports look smooth. If a team adopts special rules for how blocked cards count in column slots, it must publish **actual total WIP** so started items are never lost.

### 5.3. When Everyone Is Busy Yet Little Reaches Done

If Developing keeps pulling new work while Review and Verify clog, unfinished items grow and cycle time stretches. A helpful rule of thumb:

> **Stop starting, start finishing** — curb new starts, prioritize finishing work in progress.

Teams can pair on reviews, help test, clear blockers, or slice items smaller. Helping must respect actual permissions and capabilities; someone lacking production access cannot bypass approvals just to push a card to Done.

## 6. Handling Blocked Cards and Waiting States

### 6.1. Blocked Is Flow Information, Not a "Hiding Spot"

A **blocker** stops work from advancing as expected. Examples:

- Partner API lacks a finalized contract or test environment.
- Pipeline lacks permissions for sandbox testing.
- Product Owner has not confirmed a mandatory rule.
- Integration tests fail and root cause remains unknown.
- A security/policy decision awaits approval.

Blocked cards should **stay visible in their current state**, showing an indicator and blocked start timestamp. Common practice flags the card as blocked and records the reason; teams may use a dedicated swimlane if useful. Crucially, preserve card history and age.

### 6.2. Recommended Blocked Policy

When flagging blocked, record at minimum:

| Field | Example |
| --- | --- |
| **Item / state** | KBN-17, in Verify. |
| **Specific reason** | Missing permission to run integration tests on sandbox. |
| **Impact** | Cannot verify integrated registration flow. |
| **Tried so far** | Local and contract tests pass; sandbox access denied. |
| **Collaborator / owner** | Integration engineer coordinating with sandbox owner. |
| **Next step** | Provision service account with proper role, re-run pipeline. |
| **Check-in time** | Upon reply or at the next flow review. |
| **Unblock condition** | CI executes mandatory integration tests on sandbox. |

Once the blocked flag clears, **the item is not automatically Done**. Remaining verification steps must still finish.

### 6.3. Blocked Differs from Intentional Waiting

Not every stationary period is a blocker. A card may be **waiting for review per policy** or **waiting for an agreed deployment window**. Still, wait time belongs to flow and may warrant improvement.

If waiting dominates, teams can separate **Ready for Review** and **In Review**, or add flags showing queue status. Splitting columns pays off only when it improves decisions, not merely to multiply states.

### 6.4. Can We Work on Something Else While Blocked?

Yes, if an independent piece advances goals without letting WIP spin out of control. Teams can prepare test scenarios, fix related tests, or assist another item near Done. Opening lots of extra items merely so "nobody sits idle" often lengthens completion times across the entire system.

A team facilitator or Scrum Master (in Scrum) can help coordinate across team boundaries. Kanban itself **does not mandate a Scrum Master role**.

## 7. Handling Rework, Backward Moves, and Post-Done Defects

### 7.1. Rework Is a Visible Part of Workflow

When Review or Verify finds defects, cards may return to Developing or traverse a rework path. Policies should clarify:

1. What conditions send an item backward?
2. Who confirms findings and severity?
3. Where are defect/test-failure details recorded?
4. After fixes, must review and verification repeat?
5. Do the item's ID and Started timestamp stay intact?

**Example policy:** "If integration tests fail acceptance criteria, keep the same item and Started timestamp, return it to Developing with reproducible failure details; after fixing, pass Review/Verify per policy. Never create a new item just so the old one counts as Done."

This ensures cycle time captures **the full effort and waiting required to finish**, rather than only the final forward pass.

### 7.2. Distinguishing Pre-Done Fixes from Post-Done Defects

| Scenario | Typical Sensible Handling | Metric Impact |
|---|---|---|
| Test fails while item sits in Verify | Return to fix under same item, not yet Done. | Cycle time keeps running from original Started. |
| Reviewer catches wrong API contract | Return to Developing or rework state per policy. | Does not increase throughput since Finished wasn't met. |
| Software shipped meeting Done, later shows a new bug | Log new incident/defect linked to original item; handle by severity. | Do not arbitrarily rewrite past Finished counts. |
| Item marked Done by mistake without meeting criteria | Correct data under explicit audit rule with stated reason. | Adjust affected metrics and document the correction. |

Kanban imposes no single rule for **reopening**; teams define what fits reality. Crucially, **never count one piece of work twice** or erase waiting time just to polish charts.

### 7.3. Never Call Quality Bugs "New Features"

If the original goal was "learners cannot register past capacity" yet tests catch a race condition on the final seat, that breaks committed behavior/standards. You cannot mark the item Done and defer a "fix overbooking" user story later just to protect velocity.

Conversely, a new request like **SMS reminders** may be an independent enhancement. Evaluate and order it separately rather than quietly bloating the current registration item.

## 8. Exceptions: Urgent Work, Deadlines, and Policy Changes

### 8.1. Why Exception Policies Matter

In reality, a data leak or production outage demands handling ahead of normal priority queues. Without clear operating rules, stakeholders may label everything **"urgent,"** shattering WIP limits and constantly interrupting ongoing work.

An exception policy can define:

- **Trigger criteria:** incident types, impact thresholds, or deadlines with genuine consequences.
- **Approving authority:** who may declare urgent priority?
- **WIP impact:** which work pauses or finishes first, and whether a specific limit may temporarily stretch when truly needed?
- **Visibility:** urgent swimlane, priority flag, and start timestamp.
- **Communication and closure:** stakeholder updates, recovery/verification criteria, and root-cause review.

For instance, an actively exploited security flaw must follow **appropriate incident response**, rather than waiting for WSJF scores or sitting in Backlog because Review already holds two cards.

### 8.2. Classes of Service Are Not Mandatory for Every Team

Some Kanban systems use **classes of service**, such as:

| Illustrative Class | Condition | Suggested Policy |
|---|---|---|
| **Standard** | Normal work without special hard deadlines. | Pulled in agreed order within capacity. |
| **Fixed date** | External milestone carrying real consequences if missed. | Clarify date, dependencies, and plan early enough. |
| **Expedite** | Critical incident requiring immediate response. | Authorized confirmation, urgent path handling, transparent impact on other work. |
| **Intangible** | Future-protecting value hard to see immediately. | Account for tech debt, maintenance, platform improvements. |

These classes are **optional policy tools**, not new roles in Scrum or Kanban. Avoid using "expedite" to bypass quality standards, security sign-offs, or all WIP controls.

### 8.3. Policy Changes Must Stay Transparent

When a transition rule creates congestion, teams can experiment with edits—for example, replacing a single fixed reviewer with trained backup reviewers. Log:

1. Problem and data motivating the change.
2. Old policy and new policy.
3. Effective start date.
4. Expected outcome and measurement approach.
5. Conditions to inspect or revert if risk rises.

Never change rules mid-flight just to retroactively validate an item that missed completion criteria.

## 9. Defining Completion Criteria Through Behavior and Quality

### 9.1. Workflow "Finished" vs. Definition of Done

In Kanban, the **finished point** is a Definition of Workflow milestone: it defines when an item leaves the measured flow. **Definition of Done (DoD)** describes quality standards for a completed product slice—formal in Scrum and a useful practice elsewhere.

They relate closely yet **are not identical**:

- **Finished point:** measurement and handoff boundary in the workflow.
- **DoD or equivalent quality policy:** standard required for work to count as complete.
- **Acceptance criteria:** item-specific conditions covering user or business behavior.
- **Release policy:** rollout or activation criteria for target users when release runs separately.

If Finished sits after pilot users can use the change, the Done policy must include deployment/verification in that environment. If Finished ends at awaiting release, that measures something else; never claim value reached users while changes wait to deploy.

### 9.2. Example Acceptance Criteria for Course Enrollment

**User story:**

> As a logged-in learner, I want to enroll in a free course with open seats so I can start learning without contacting support.

Acceptance scenarios expressed near Gherkin syntax:

~~~gherkin
Feature: Learner enrolls in a free course

  Scenario: Successful enrollment
    Given learner A is logged in and not enrolled in course X
    And course X has at least one seat available
    When A confirms enrollment in course X
    Then the system records exactly one active enrollment for A
    And A receives a confirmed status

  Scenario: Duplicate enrollment request
    Given learner A already has an active enrollment for course X
    When A resubmits an enrollment request for course X
    Then the system creates no second active enrollment
    And A sees the current enrollment status

  Scenario: Two learners race for the final seat
    Given course X has only one seat remaining
    When two valid learners simultaneously request enrollment
    Then at most one request is confirmed
    And total active enrollments do not exceed capacity

  Scenario: Unauthorized access
    Given user B lacks permission to view A's enrollment
    When B requests to view A's enrollment
    Then the system denies access
~~~

Gherkin examples describe expected behavior only; they are not executable tests until backed by code and environments. Confirm rules with the Product Owner/authorized owner and automate vital checks.

### 9.3. Illustrative Done Criteria for a Web Team

Suppose Finished is defined as **delivered to eligible pilot learners on the target environment**. Done policy may include:

- [ ] Business behavior and key error cases meet acceptance criteria.
- [ ] Code, UI, API, and data integrated into the delivery build.
- [ ] Build, automated tests, and necessary integration tests pass.
- [ ] Idempotency, concurrency, access control, and personal data verified per risk.
- [ ] No severe defects remain violating completion or security policies.
- [ ] Changes passed appropriate review with blocking comments resolved.
- [ ] Affected docs/API contracts/configs, logs, and runbooks updated when needed.
- [ ] Deployed to designated target environment with smoke tests or equivalent passing.
- [ ] Verification evidence linked and owner updated item status.

This is an **illustrative policy**, not a uniform Kanban checklist. Documentation updates or config changes may require different evidence than feature user stories; tailor rules by work type while upholding mandatory organizational standards.

### 9.4. "Done" and "Accepted" Need Not Be Two Columns

When a PO or user representative needs to confirm a business rule, confirm it at the right moment—not every item must stall awaiting a PO button-click before reaching Done. Distinguish:

- **Clarifying behavior before and during building**, when domain rules shape design.
- **Verifying behavior and quality** during review/verify steps.
- **Checking post-delivery value**, to guide future product improvements.

Changes with mandatory compliance sign-offs should define that approval step and owner clearly. Where optional, avoid turning a signature into a bottleneck adding zero quality.

## 10. End-to-End Scenario: Kanban Board for an E-Learning Platform

### 10.1. Context

A team handles continuous flow: enrollment bug fixes, feature stories, integration maintenance, and pilot support. They use Kanban to see work moving across development, review, testing, and delivery.

**Working goal:** finish reliable course-enrollment slices and put them in front of pilot users early, instead of opening many tasks with little usable output.

Team agreements:

| Policy | Illustrative Convention |
|---|---|
| **Intake** | Backlog ordered by value, risk, dependencies, and urgency. |
| **Ready** | Behavior and boundaries clear enough; major assumptions have clarification plans. |
| **Started** | When item is pulled into Developing. |
| **WIP** | Developing max 3, Review max 2, Verify max 2. |
| **Blocked** | Preserve ID and age; record reason, collaborator, and unblock condition. |
| **Rework** | Do not create new items to fix defects found before Finished. |
| **Finished/Done** | Meets acceptance criteria and mandatory quality; delivered and verified in target test env. |
| **Review cadence** | Daily check aging/blocked items; periodically review risks, policies, and flow data. |

### 10.2. Point-in-Time Board Snapshot

| Item | State | Age Since Started | Situation |
| --- | --- | ---: | --- |
| KBN-01 — Prevent duplicate enrollment | Verify | 7 days | Last-seat concurrency test still failing. |
| KBN-02 — Show courses with open seats | Review | 5 days | Waiting for specialist reviewer. |
| KBN-03 — Full-course error alert | Developing | 2 days | Development progressing normally. |
| KBN-04 — Capacity API contract test | Review | 4 days | Review feedback requires edits. |
| KBN-05 — Topic filter | Ready | Not started | Eligible to pull when capacity opens. |

**Flow notes:**

- Review sits at **2/2**; no new entries under normal policy.
- KBN-01 has been in Verify 7 days with failing tests; fix the defect properly, **do not move to Done**.
- KBN-05 is Ready, yet that doesn't force starting it now; consider helping finish KBN-01, KBN-02, and KBN-04 first.
- If KBN-01 returns to Developing for fixes, it keeps its original Started timestamp and counts toward Developing WIP.

Item ages are illustrative; in practice use consistent timestamps and calendars.

### 10.3. One Card Moving from Ready to Done

**KBN-03 — Alert when course just ran out of seats**

1. **Backlog → Ready:** Product Owner confirms behavior: if a course fills after the learner opens the page, the system blocks enrollment and displays a clear message. Examples exist to verify.
2. **Ready → Developing:** WIP capacity available; developer pulls card and logs Started.
3. **Developing → Review:** change pushed to review branch; preliminary checks and error scenarios documented for reviewer.
4. **Review → Verify:** blocking feedback resolved, review approved; integrated build ready for testing.
5. **Verify:** full-course case, data integrity, access control, and needed regressions pass.
6. **Verify → Done:** change delivered to target pilot environment, Done checks pass, Finished timestamp logged.

If pilot learners report the wording still feels confusing, add a **new improvement item** to the backlog. That need not mark the old item "not Done" if it met its agreed Done policy and acceptance criteria; distinguish **follow-up product feedback** from **defects violating committed behavior**.

### 10.4. A Card Forbidden from "Jumping" to Done

**KBN-01 — Prevent duplicate enrollment** passes unit tests, yet integration tests still create two records on concurrent requests.

The team must not:

- Mark Done because the single-user case works.
- Delete the card from Verify and open a new one to flatter cycle time.
- Temporarily disable concurrency tests without proper business/policy authorization.
- Push the bug to "fix later" and claim a safe Increment.

Instead, retain failure evidence, return to fix per policy, discuss impact with technical lead and Product Owner, add regression tests, and mark Done only after verifying conditions pass.

### 10.5. Sample Concise Policy Sheet Posted Next to the Board

~~~yaml
# Illustrative example, not a mandatory Kanban format.
workflow:
  item_types:
    - feature
    - defect
    - technical_improvement
  started_when: "Ready -> Developing"
  finished_when: "Verify -> Done"
  wip_limits:
    Developing: 3
    Review: 2
    Verify: 2
  entry_policies:
    Developing: "Ready, capacity open, collaborators clear"
    Review: "Inspectable change, preliminary checks pass"
    Verify: "Review approved, integrated build ready"
  done_policy:
    - "Acceptance criteria and mandatory controls satisfied"
    - "Appropriate tests executed"
    - "Delivered and verified on target environment"
  blocked_policy: "Keep Started, log reason and unblock step"
  rework_policy: "Keep same item before Done, re-verify"
  expedite_policy: "Use only under defined incident criteria and authority"
~~~

In real teams, post policies where everyone easily reads and proposes edits. YAML is just an example format; teams can keep policies right on the board, in a charter table, or in another short note.

## 11. Using Metrics to Test Whether Policies Improve Flow

In Kanban, four minimum flow metrics are typically highlighted: **WIP, throughput, work item age, and cycle time**. They show what is happening and test policy changes.

| Metric | Workflow Definition | Supporting Question |
| --- | --- | --- |
| **WIP** | Items Started and not Finished at a point in time. | Is too much work in progress or queuing? |
| **Throughput** | Items Finished over a period. | How many items is the team finishing under current policies? |
| **Work item age** | Elapsed time an active WIP item has spent since Started. | Which items are aging abnormally and need support? |
| **Cycle time** | Elapsed time from Started to Finished for a Done item. | How long do similar items typically take to finish? |

### 11.1. Simple Calculation Example

Suppose at end of day there are:

- **2** items in Developing.
- **2** items in Review.
- **1** item in Verify.
- No other Started items sitting in separate blocked states.

Then:

\[
\text{WIP} = 2+2+1=5\ \text{items}.
\]

Over one week, the team moves **4 genuinely Finished items** to Done, so weekly throughput is **4 items/week**. Never count rework loops or pull requests created.

An item Started at 09:00 Monday and Finished at 09:00 Thursday has **cycle time = 3 calendar days**. If still unfinished Wednesday morning, **work item age = 2 calendar days**. Calculations hold only under identical Started/Finished rules and time units.

### 11.2. SLE: Probabilistic Expectation, Not a Fixed Guarantee

**Service Level Expectation (SLE)** expresses how long an item takes from Started to Finished, usually stating **a time range and probability**.

Illustrative example:

> "Based on recent items of similar type and workflow, roughly **85%** Finished in **8 calendar days or less**."

That **does not mean every item must finish in 8 days**, nor prove the team can promise 8-day delivery to every customer. SLE is a forecasting tool helping the team manage work, spot items nearing or passing expectations, and improve flow.

When data are scarce or the workflow recently changed, state uncertainty explicitly, use provisional forecasts, and update as reliable data grow. Never borrow a small-bug SLE to promise dates for a complex integration.

### 11.3. Identifying Bottlenecks and Unstable Flow

Observations might include:

- **Review stays full** while Developers keep starting work: may need more review capacity or smaller slices.
- **Verify frequently blocked by environment:** improve permissions, test data, or pipelines.
- **Work item age climbs steadily for one work type:** inspect size, dependencies, rework, and intake quality.
- **Throughput rises while production bugs climb:** check if Done standards eroded or verification slipped.
- **Few items Done while everyone stays busy:** check WIP and ability to swarm toward completion.

Metrics should **question the system**, never punish individuals over tough items. Ticket counts can be gamed by artificially splitting cards if used as personal KPIs.

### 11.4. Little's Law Works Only When Assumptions Hold

A common relationship for reasoning about flow is:

\[
\text{Average WIP} \approx \text{Average Throughput}\times\text{Average Cycle Time}.
\]

This expresses **Little's Law** for a stable system with consistent boundaries, consistent units, and matching conditions. It **does not mean halving WIP automatically halves cycle time** in all cases. Shifts in work types, bottlenecks, urgent overrides, and quality can invalidate the assumptions.

Treat it as a **mental model showing how unfinished work affects completion times**, then verify against real data.

## 12. Operating Policies in Collaboration Cadences

Kanban does not mandate fixed, named, timeboxed meetings like Scrum. Teams choose suitable rhythms to **actively manage the workflow**.

### 12.1. Daily Flow Review

Instead of going round-robin asking "what did you do yesterday?", walk from **Done back toward waiting work**, focusing on near-finished items:

1. Are any items in Verify missing Done conditions?
2. Is any review near/past SLE or blocked?
3. Which items need coordination to clear dependencies?
4. Can we help finish items before pulling new work?
5. Has any genuine emergency triggered the exception policy?

These questions are **flow-management prompts**, not mandatory rituals. If a major blocker hits mid-day, address it right away rather than waiting for the next meeting.

### 12.2. Backlog Review and Replenishment

When refilling Ready, the team and priority owner (e.g., Product Owner in Scrum) weigh:

- Value, risk, cost of delay, and dependencies.
- Item type and readiness to start.
- Downstream stage capacity, not only coder availability.
- Mandatory obligations and deadlines with real consequences.
- Chances to slice big items into usable increments.

**Replenishment** does not mean "stuff Ready full"; it ensures the system has **eligible work ready to pull when capacity opens**.

### 12.3. System Review and Policy Improvement

Periodically inspect:

- Which column hits WIP limits most often and why?
- Which rework types repeat?
- Are any transitions adding zero control value?
- Does Done policy reflect real quality and what users experience?
- Does the SLE still match recent data?
- What small change should we trial and for how long?

For example, a team trials **involving reviewers early when a PBI nears completion** rather than waiting until the card hits Review. After a few weeks, they compare review wait times, rework counts, and post-release bugs. If it fails to help, adjust or revert the policy.

## 13. Combining Kanban with Scrum, XP, and Other Agile Approaches

### 13.1. Scrum and Kanban Complement Each Other

Scrum provides the **Sprint Goal, Sprint Backlog, Increment, Definition of Done, and events**. Kanban helps visualize workflow, control WIP, track work item age/cycle time, and manage state transitions.

A Scrum Team can place selected Product Backlog Items on a Kanban board inside a Sprint using policies such as:

- Move a PBI to Verify only when an integrated build is ready.
- Never call a PBI Done before the Scrum Team's **Definition of Done** is met.
- Cap WIP to focus on protecting the Sprint Goal.
- Surface blockers immediately instead of waiting for Sprint Review.

This **neither replaces** the Sprint Goal nor alters Product Owner/Developers/Scrum Master accountabilities. Conversely, non-Scrum Kanban teams **are not required** to create Sprints, Sprint Planning, or a Scrum Master.

### 13.2. XP Practices Make Done Achievable

Practices associated with **Extreme Programming (XP)** accelerate technical feedback:

| Practice | Supports Transition / Done Policy |
| --- | --- |
| **Continuous integration** | Catches build/integration breaks before Review/Verify. |
| **Test-driven development** | Clarifies rules and checks regressions during coding. |
| **Pair programming and code review** | Shares knowledge, delivers early feedback on changes. |
| **Test-backed refactoring** | Keeps design changeable without breaking committed behavior. |
| **Risk-based automated testing** | Supplies consistent evidence for Done criteria. |

Kanban does not create quality by itself; **good policies need engineering capability and sound collaboration**.

### 13.3. Quality and Value Are Not Opposing Choices

When backlogs grow, teams feel pressured to "push cards faster." Yet a Done card that users cannot use, that holds bad data, or leaves security gaps hurts long-term value.

Policies should help teams **deliver small, genuine increments**, gather early feedback, and reorder the backlog whenever evidence reveals higher-value options.

## 14. Anti-Patterns to Avoid

| Anti-Pattern | Consequence | Improvement |
| --- | --- | --- |
| **Everyone decides Done individually** | Metrics and expectations diverge. | Publish Finished point, acceptance criteria, and quality standards. |
| **Moving columns because "my part is done"** | Remaining work dumps onto others, raising waits. | Define entry/exit criteria using verifiable evidence. |
| **WIP limits exist only on paper** | Too much started, little finished. | Enforce pull, prioritize helping congested stages. |
| **Pulling blocked items out of WIP and forgetting them** | Hides waiting time, breaks forecasts. | Keep Started timestamp and show blocked transparently. |
| **Cards failing Verify still marked Done** | Broken software, bugs hit users. | Rework per policy; re-verify before Finished. |
| **Splitting one bug into multiple new tickets to inflate throughput** | Artificial Done counts, unchanged quality. | Keep items in flow before Finished; track post-Done bugs cleanly. |
| **Too many columns and unnecessary approvals** | Extra handoffs and wait times. | Keep only states supporting control or flow visibility. |
| **No urgent-priority policy** | Every "rush" request interrupts, breaking WIP control. | Define clear criteria, authority, and trade-offs. |
| **Bypassing review/security to hit SLE** | Degrades quality and risks breaches. | Preserve mandatory controls; improve coordination and tooling. |
| **Measuring cycle time without agreeing Started/Finished** | Comparisons become meaningless. | Publish boundaries, calendar units, and definition changes. |
| **Treating SLE as a 100% guarantee** | False expectations, pressure to close early. | Communicate probability and comparable work history. |
| **Never updating policies after seeing new data** | Bottlenecks recur despite a neat board. | Run small improvement trials tracking quality and flow. |
| **Using the board purely for individual monitoring** | Members hide blockers and defects. | Use the board to coordinate, finish work, and improve the system. |

## 15. Practice Exercises

### Exercise 1 — Rewriting Vague Transition Policies

A team currently uses:

> "When dev is done, move to Review; when QA says OK, move to Done."

**Task:** rewrite entry/exit criteria for Developing, Review, and Verify, and define the Finished milestone. List two forms of evidence needed before Done and one case requiring rework.

**Hint:**

- Developing → Review when inspectable changes, behavior notes, and preliminary checks pass.
- Review → Verify when blocking comments are resolved, review approved, and integrated build is ready.
- Verify → Done when acceptance criteria, quality controls, and target-environment delivery pass.
- If integration tests hit bad data, return to Developing within the same item keeping the original Started timestamp.

### Exercise 2 — Pull Decisions When WIP Is Full

A board has WIP limits **Developing = 3, Review = 2, Verify = 2**. Current status:

- Developing: 2 items.
- Review: 2 items.
- Verify: 1 item, and that lone item is blocked on sandbox access.
- Ready: 5 items.

**Questions:**

1. Should we immediately pull another item from Ready into Developing just because Developing has one spot?
2. Should a finished item in Developing push into Review while Review is full?
3. Does the blocked item still count as WIP?
4. Which actions should the team prioritize to improve flow?

**Hint:** Open WIP space does not force pulling. Check downstream capacity; with Review full, prioritize clearing reviews first. The blocked item stays in WIP if Started and unfinished. Coordinate sandbox permissions, clear reviews, assist completion, and pull new work only when capacity and policy align.

### Exercise 3 — Calculating Basic Metrics

Under **calendar days** and timestamp differences:

| Item | Started | Finished / Current State |
| --- | --- | --- |
| A | 01/07 | 06/07 — Done |
| B | 02/07 | 05/07 — Done |
| C | 03/07 | In Verify on 08/07 |
| D | 04/07 | In Review on 08/07 |

**Tasks:**

1. Calculate cycle time of A and B.
2. Calculate work item age of C and D on 08/07.
3. Calculate WIP across these four items on 08/07.
4. If only A and B reached Finished during the week, what is throughput in this dataset?

**Hint:** Cycle time A = **5 days**, B = **3 days**; work item age C = **5 days**, D = **4 days**; WIP on 08/07 = **2** (C and D); throughput for listed items Finished in the week = **2 items/week**. Consistent Started, Finished, snapshot timing, and calendar conventions must be used.

### Exercise 4 — Verifying Done Criteria

Item "Learner self-enrolls in free course" is in Verify. Current facts:

- Build and unit tests pass.
- One learner enrolled successfully in demo.
- Last-seat concurrency tests haven't run due to missing environment.
- One learner account can view another's enrollment.
- Not yet deployed to the target environment defined for Finished.

**Question:** Can the item move to Done? List unmet criteria, next steps, and who can help.

**Hint:** No. Fix the authorization flaw, obtain an environment to test concurrency, run mandatory checks, and confirm delivery per policy. The team drives resolution; environment owners and security leads assist within their authority.

### Exercise 5 — Drafting Policies for Rework and Production Bugs

Propose short policies for:

1. Reviewer catches wrong API error codes before Done.
2. Integration tests fail after an item moves to Verify.
3. One week after Done, production hits a new related bug.
4. An item is mistakenly marked Done during a status update.

**Hint:** (1)–(2) keep the item and Started timestamp, return to the right step, and re-verify. (3) create a separate incident/defect linked to the original item and handle per policy without arbitrarily altering historical metrics. (4) fix data with an audit note and adjust metrics if needed.

### Exercise 6 — Designing a Bottleneck Improvement Experiment

Data show Review dominates cycle time while post-release defects stay high. Design an improvement experiment:

- One hypothesis explaining the wait time.
- One small policy or collaboration change.
- Pre/post metrics: work item age, review wait time, rework, throughput, and defects.
- One criterion for keeping, adjusting, or reverting the new policy.

**Hint:** Trial pairing/early review on complex changes, cap change size, and designate backup reviewers. Do not optimize review speed alone; check post-integration quality alongside it.

## 16. Checklist for Applying Policies to a Kanban Workflow

### System Definition

- [ ] Team knows which item types flow through the workflow and its boundaries.
- [ ] **Started point** and **Finished point** are published clearly.
- [ ] Every state reflects real work reality, not just department names.
- [ ] Entry/exit criteria and verification owners are shared.
- [ ] Explicit **pull** policy and WIP controls exist.
- [ ] Blocked items, review waits, and rework stay visible.
- [ ] Urgent exceptions have explicit triggers and authorization.
- [ ] SLE or forecast expectation aligns with available data.

### Completion Verification and Improvement

- [ ] Done is verified by **evidence**, not merely "coding finished."
- [ ] Acceptance criteria and mandatory quality/security standards are satisfied.
- [ ] If Finished means delivered to users, deployment/verification conditions are explicit.
- [ ] Unfinished items keep original Started timestamps and WIP status during blocks/rework.
- [ ] Post-Done bugs follow rules preventing double counting and distorted history.
- [ ] Team measures WIP, throughput, work item age, and cycle time consistently.
- [ ] Policies are reviewed against bottlenecks, risks, quality, and feedback.
- [ ] Ultimate focus remains **delivering dependable value**, not dragging cards fast.

This checklist aids conversation; it does not force every system to adopt six columns or heavy approvals. A lean workflow with clear, verifiable policies outperforms a complex board full of ignored rules.

## 17. Key Takeaways

**Kanban is a strategy for managing and improving workflow.** For a trustworthy Kanban board, teams publish their **Definition of Workflow**, Started/Finished boundaries, pull rules, WIP limits, transition policies, blocked/rework rules, and Done criteria.

**Transitioning states** means evidence suffices for work to advance. **Finishing** means the item satisfies behavioral, quality, and delivery rules at the Finished point. **Blocked or reworked items stay work in progress** until genuinely Finished.

Metrics such as **WIP, work item age, cycle time, throughput**, and **SLE** help teams see waiting and verify improvements. Yet metrics carry meaning only when milestone definitions remain consistent and quality is never sacrificed for tidy charts.

In Agile software development, the goal is producing small, accurate, usable Increments, gathering early feedback, and continuously improving flow. **Good policies do not hinder adaptation; they clarify how the team adapts while preserving transparency and accountability.**

### Key Glossary

| Term | Meaning |
| --- | --- |
| **Kanban** | Strategy for optimizing value flow through a workflow via defining, managing, and improving flow. |
| **Definition of Workflow (DoW)** | Shared rules describing item types, Started/Finished boundaries, states, WIP controls, policies, and SLE. |
| **Workflow state** | A state describing work status within the flow. |
| **Explicit policy** | Publicly shared rule understood and applied uniformly. |
| **Entry/exit criteria** | Conditions required before accepting an item into or moving it out of a state. |
| **Pull system** | Receiving work based on downstream capacity and readiness conditions. |
| **WIP (Work in Progress)** | Count of items Started but not yet Finished. |
| **WIP limit** | Mechanism capping work in progress across the system or specific steps. |
| **Started point / Finished point** | Milestones defining workflow entry/exit for managing and measuring flow. |
| **Blocked item** | Item facing a condition preventing expected forward progress. |
| **Rework** | Work requiring fixes or repetition after checks uncover deviations. |
| **Cycle time** | Elapsed time from Started to Finished for a completed item. |
| **Work item age** | Elapsed time from Started to observation time for an unfinished item. |
| **Throughput** | Count of items Finished within a time interval. |
| **Service Level Expectation (SLE)** | Probabilistic expectation of completion time grounded in data or stated assumptions. |
| **Acceptance criteria** | Item-specific conditions describing expected behavior. |
| **Definition of Done (DoD)** | Quality standard for completed product work; formal Increment commitment in Scrum. |
| **Class of service** | Work categorization applying tailored handling policies when a team chooses to use it. |
| **Vertical slice** | Functional slice spanning necessary layers to deliver usable behavior. |
