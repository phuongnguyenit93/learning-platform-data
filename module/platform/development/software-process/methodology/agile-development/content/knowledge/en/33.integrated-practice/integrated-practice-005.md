# Integrated Practice: Building a Backlog and Reprioritizing After Feedback

A product team is tasked with building a workshop registration portal. Initially, stakeholders claim "learners need a really pretty confirmation email," while the engineering group wants an admin dashboard showing the registration list. After the first Increment, however, some learners mistake the **PENDING** status for "seat already reserved"; Support receives many inquiries, and a timeout bug risks making the UI display stale state as a fresh result. If the team keeps executing tickets in the initial order simply because "the Sprint/roadmap was locked," they may follow the plan faithfully while **failing to fix the user's biggest problem**.

This practice simulates **the full cycle from Product Goal to an ordered Product Backlog, delivering a small software slice, collecting feedback, checking evidence, and reprioritizing**. Learners will produce concrete deliverables: Product Goal, user stories, acceptance criteria, an ordered backlog with rationale, testable hypotheses, a feedback log, a reprioritized backlog, a decision record with trade-offs, a next Increment plan, and effectiveness metrics.

This lesson belongs to the **Integrated Practice** chapter of the **AGILE_DEVELOPMENT** module. Its scope combines Agile values and principles—early feedback, incremental delivery, adaptation, and continuous improvement—with **user stories, Product Backlog, Scrum, Kanban, XP, and flow metrics**. The emphasis is not memorizing a prioritization formula, but **building a backlog transparent enough to change decisions when evidence changes**.

**Context note:** all characters, numbers, costs, values, hypotheses, and feedback in this lesson are hypothetical examples. Calculations illustrate decision-making, not exact forecasts for real projects. For products handling personal data, payments, or safety, never waive control requirements simply because a PBI scored low.

## 1. Learning Outcomes and Deliverables

After completing this lesson, you can:

1. Define **product boundaries, users, Product Goal**, and outcome evaluation criteria.
2. Interview or synthesize needs around **problems, context, evidence, and assumptions**, rather than copying every request into solution tickets.
3. Write user stories with **user – need – benefit**, acceptance criteria, and goal alignment.
4. Split large stories into **vertical slices** capable of verification, avoiding pure frontend/backend/test splits reported individually as delivered value.
5. Build a Product Backlog with ID, title, description, value/risk, Done criteria, dependencies, relative size, and a **unique ordering**.
6. Distinguish **Product Backlog ordering** from Sprint Backlog, Sprint Goal commitments, and fixed delivery dates.
7. Select a small Increment meeting Definition of Done and design **feedback channels before building**.
8. Classify post-delivery data into observations, hypotheses, incidents, opinions, and solution proposals.
9. **Reprioritize the backlog with rationale**: add, clarify, split, promote, demote, merge, or drop PBIs.
10. Communicate transparently **which PBIs moved, why, and what work waits**.
11. Handle new mid-Sprint priorities respecting Product Owner, Developers, and Sprint Goal accountabilities; apply Kanban when not using Sprints.
12. Evaluate reprioritization outcomes across user outcomes, quality, flow, uncertainty, and further learning.

**Final deliverable bundle** includes:
- Product Goal and value hypothesis sheet.
- Registration journey map and learning gaps.
- Product Backlog version V0.
- One sample PBI with user story, AC, and tests.
- Summary of first Increment and data collection setup.
- Feedback log F01–F04.
- Reprioritized Product Backlog version V1.
- Decision log, next Sprint/flow plan, and verification metrics.

## 2. Diagram of the Full Practice Cycle

~~~mermaid
flowchart TD
    A[1. Product Goal and user journey] --> B[2. Gather needs and write user stories]
    B --> C[3. Vertical slices and acceptance criteria]
    C --> D[4. Ordered Product Backlog V0 with rationale]
    D --> E[5. Select small Increment meeting DoD]
    E --> F[6. Controlled release/trial and gather feedback]
    F --> G{7. What does evidence say?}
    G -->|Critical bug| H[Mitigation / incident per policy]
    G -->|Hypothesis to test| I[Small experiment / PBI]
    G -->|Value or demand shifts| J[Reorder, merge, split, stop PBIs]
    G -->|Insufficient data| K[Ask questions and keep observing]
    H --> L[8. Product Backlog V1 and transparent decision]
    I --> L
    J --> L
    K --> L
    L --> M[9. Negotiate scope/capacity, execute]
    M --> N[10. Verify outcome / quality / flow]
    N --> A
~~~

**Every arrow should yield an observable output**, not merely a meeting held. The loop need not run rigidly sequentially: critical security bugs demand immediate action; the Product Backlog can be refined whenever new info surfaces; teams can track flow continuously without waiting for Sprint end.

## 3. Sample Project: Workshop Registration Portal

### 3.1. Business Context

An organization hosts online and in-person workshops. Currently learners submit a form; staff check capacity in spreadsheets and send manual confirmations. Consequences the team **assumes and must verify**:
- Learners do not know if they have a seat yet.
- Organizers waste time hunting for the latest status.
- Risk of two registrations taking the last seat.
- Support explains statuses repeatedly.
- Slow confirmation may cause learners to abandon.

The team is authorized to build a registration portal and trial it with a small group of learners and organizers. They must not collect excess personal data and must enforce proper access controls and incident procedures.

### 3.2. Roles and Needs

| Role | Job to Be Done | Worries / Risks | Evidence to Seek |
| --- | --- | --- | --- |
| **Learner** | Submit registration and grasp status | Mistaking PENDING for seated; late updates | Task observation, Support questions, comprehension rate |
| **Organizer** | Manage capacity and decide confirmations | Over-capacity confirmations, data mismatch | Business logs, concurrency tests, audit trails |
| **Support** | Explain and assist registrations | Unclear which status source is trustworthy | Ticket categories, handling time, repeat questions |
| **Product Owner** | Maximize value and order backlog | Focusing on flashy features over real issues | Product Goal, feedback, trade-offs |
| **Developers** | Build Done, safe, changeable Increments | Status contracts, timeouts, integration tests | AC, DoD, CI, telemetry, incidents |
| **Stakeholders / Leadership** | Sensible investment, lower risk, goal attainment | Late launch or untrustworthy data | Outcome/flow/quality and decision reports |

### 3.3. Unified Business Language

In this lesson, statuses mean:
- **PENDING:** system received the **registration request**, yet **has not reserved a seat**; never communicate as confirmed.
- **CONFIRMED:** request accepted and seat reserved via authoritative transaction; capacity checked and updated consistently.
- **CANCELLED:** registration cancelled per valid rules and permissions; seat count impact must be accurate.
- **UNKNOWN / ERROR on client:** latest status unverified; **not CONFIRMED**. This is a display/error state, not necessarily a stored business state.

Organizers, Product Owner, Developers, testers, and Support must share these definitions. If groups interpret PENDING differently, even a well-ordered backlog builds the wrong product.

### 3.4. Sample Product Goal

> **In the first phase, learners can submit workshop registrations, check accurate status themselves, and avoid misreading PENDING requests as reserved seats; organizers never confirm past capacity.**

This is **directional intent**, not yet a complete metric. The team can track:
- Share of learners interpreting statuses accurately in contextual tasks.
- Valid/completed registration rate per definition.
- Status inquiries to Support per unit of registrations.
- Zero capacity-rule breaches across required tests and monitoring.
- Resilience / zero false confirmation notices on network errors.

A sharp Product Goal justifies **picking and dropping** features. Pretty emails or admin charts hold only relative value against this goal.

## 4. Discovering Needs Before Writing the Backlog

### 4.1. Gathering Signals from Multiple Sources

Suppose the team conducts:
1. Interviews with several learners who recently submitted.
2. Shadowing Support answering common inquiries.
3. Mapping confirmation and capacity workflows with organizers.
4. Reviewing a sample of incidents and spreadsheet mismatches.
5. Analyzing differences between "submitted" and "accepted" registrations.
6. Identifying personal data needing protection.
7. Listing unknowns likely to affect work ordering.

Small interviews **do not represent all users as absolute truth**. They reveal questions to cross-check via other sources.

### 4.2. Separating Needs from Proposed Solutions

| Statement Heard | Possible Underlying Need | Verification Question |
| --- | --- | --- |
| "Send SMS immediately." | Wants timely status visibility | When do users need updates, and which channel truly helps? |
| "Build the dashboard first." | Organizers want faster decisions | Which info is missing, and how long does lookup take now? |
| "Confirm button must be green." | Wants unambiguous outcomes | Do learners understand what statuses mean? |
| "Allow registration even when full." | Doesn't want to lose interested users | Is there a waitlist process and clear expectation? |
| "Excel export is enough." | Needs reporting and reconciliation | Who uses it, what fields, any sensitive data? |

**Do not copy "Send SMS" straight into a user story** before knowing benefits and business states. Solutions could be a status page, conditional email, or CONFIRMED-only alert—each weighed on risk, cost, and value.

### 4.3. User Journey Map

~~~text
Browse workshops -> Pick session -> Submit request
    -> Receive safe lookup code -> See PENDING
    -> Wait for organizer action
    -> See CONFIRMED or other status
    -> Attend / cancel per policy
~~~

To each step, attach:
- **User goal.**
- **Risk if misunderstood.**
- **Authoritative data source.**
- **Testability / small sliceability.**
- **Assumptions to measure.**

### 4.4. Example Mapping for a Critical Point

**Business question:** "Does a PENDING registration hold a seat?"

| Element | Content |
| --- | --- |
| **Rule** | PENDING confirms request receipt only, not a seat reservation |
| **Normal example** | Learner submits form, gets code, page displays PENDING |
| **Counter-example** | Two learners request last seat; only the validly CONFIRMED transaction claims it |
| **Error case** | API times out; UI does not guess CONFIRMED |
| **Open question** | When full, is status CANCELLED, REJECTED, or WAITLISTED? Are alert channels needed? |
| **Output** | Acceptance criteria/tests and PBIs needing clarification |

Leave unresolved questions as **open questions with owners**; never lock ACs around unagreed assumptions.

## 5. Writing Valuable, Verifiable User Stories

### 5.1. User Story Template

> As **[actor]**, I want **[capability or need]**, so that **[benefit/outcome]**.

This is **an expression tool**, not a Scrum mandate or replacement for dialogue and tests. A PBI can be a bug, experiment, technical debt, or risk item if it serves the Product Goal.

### 5.2. Four Initial User Stories

**US-01 – Submit Registration Request**

> As a learner, I want to submit a workshop registration request and receive a lookup code so that I know my request landed and can check progress without resending.

**US-02 – Confirm Seats Within Capacity**

> As an organizer, I want to confirm registrations against remaining seats so that capacity is never exceeded under concurrent requests.

**US-03 – View Trustworthy Status**

> As a learner, I want to see whether my request is PENDING or CONFIRMED so that I can plan attendance and never mistakenly assume my seat is held.

**US-04 – Receive Confirmation Alert**

> As a confirmed learner, I want to receive outcome notifications on a suitable channel so that I don't keep refreshing the status page.

### 5.3. Common Symptoms of Weak Stories

| Weak Story | Problem | How to Improve |
| --- | --- | --- |
| "Build registration database" | Technical task, states no direct value | Link to seat-confirmation rules and business tests |
| "As admin I want a pretty dashboard" | Vague outcome, unclear AC | Ask which decisions need support and required data |
| "As learner I want all features" | Oversized, not incrementally finishable | Slice by journey and risk |
| "Send SMS on every PENDING" | Locks solution before understanding need | Check timing needs and status comprehension |
| "Display accurate status" | Unclear what accurate means | Specify PENDING/CONFIRMED, timeout, permission rules |
| "API merged is Done" | Technical piece is not an Increment | Measure by DoD and user behavior |

### 5.4. Checking INVEST Pragmatically

INVEST suggests stories be **Independent, Negotiable, Valuable, Estimable, Small, Testable**. It is a heuristic, not a mandate making every PBI totally isolated. US-03 still depends on the status data source; the aim is **exposing and reducing wait-causing dependencies**, not pretending stories live outside a system.

When estimation fails due to vagueness, try a **timeboxed discovery activity** with clear decision outputs rather than slapping high points onto unknown risk.

## 6. Acceptance Criteria, Definition of Done, and Product Evidence

### 6.1. Acceptance Criteria for US-03

1. If business status is PENDING, UI shows PENDING consistently; initial copy may say "Đang chờ xác nhận" ("Awaiting confirmation").
2. If authoritatively CONFIRMED, UI shows "Đã xác nhận" ("Confirmed") and matching details.
3. If the API times out or errors, UI **does not guess** the new status as CONFIRMED.
4. Learners cannot view another person's registration data.
5. Messages never disclose sensitive information.
6. Relevant status, error-handling, access-control, and integration tests pass.

Initial ACs guard basic business logic yet **do not directly test learner comprehension**. Feedback later exposes that gap and drives backlog updates.

### 6.2. Verification Scenario Examples

~~~gherkin
Feature: Learner views registration status

  Scenario: Registration is PENDING
    Given a registration belonging to the current learner with status PENDING
    When the learner opens the status page
    Then the page displays "Đang chờ xác nhận"
    And does not display the label "Đã xác nhận"

  Scenario: Registration has been confirmed
    Given a registration belonging to the current learner with status CONFIRMED
    When the learner opens the status page
    Then the page displays "Đã xác nhận"

  Scenario: API returns temporary error
    Given the request to fetch latest status fails
    When the UI refreshes
    Then the UI states the latest status could not yet be verified
    And does not self-confirm a seat for the learner

  Scenario: Unauthorized access
    Given learner B does not own learner A's registration
    When B requests to view A's status
    Then the system does not leak A's registration data
~~~

These are **illustrative specs**, not proof the system is safely built. Concurrency, transactions, integration, environments, and data policies still need design and testing.

### 6.3. Acceptance Criteria Differ from Definition of Done

- **Acceptance criteria:** specific acceptance conditions for one PBI/user story.
- **Definition of Done:** shared quality commitment for an Increment to count as Done—typically integration, suitable testing, reviews, safety, and other product/org requirements.

A PBI passing word-for-word AC while leaking data permissions **is not Done**. A merged PBI with unit tests alone **is not Done** if Definition of Done demands integration verification.

### 6.4. Outcome Evidence Differs from Both

AC and DoD answer "did we build what was agreed right?" Outcome answers **"did users get expected value?"**

Status AC may pass all tests while learners still misread PENDING as reserved. That is **evidence to update product understanding**, not a reason to blame whoever implemented AC.

## 7. Slicing the Backlog to Deliver and Learn Early

### 7.1. Avoid Layer-Only Slicing

Risky split:
- Ticket A: create database.
- Ticket B: build REST API.
- Ticket C: build screens.
- Ticket D: write tests.
- Ticket E: integrate.

If each ticket hits local "Done" while users can do nothing, **product feedback arrives late**.

Slice-oriented split:
1. Submit registration request and get safe lookup code, with clear PENDING status per definition.
2. Organizers confirm seats per capacity rules, with concurrency tests.
3. Learners check status from authoritative source with protected permissions.
4. Clarify wait/timeout messaging from trial feedback.
5. Send CONFIRMED alerts via fitting channel once demand is learned.

A vertical slice still touches multiple layers; the difference is **outputs are testable end-to-end**.

### 7.2. Incremental Delivery Never Means Releasing Broken Business Logic

Teams can use:
- Demo environments with dummy data.
- Feature flags / controlled limited cohorts.
- Clearly scoped API mocks for UI feedback—never treating mock results as production correctness proof.
- Internal dogfooding before accepting real registrations.
- Releasing only for limited workshops once risks are guarded.

**Never ship a live registration flow while capacity transactions are unsafe.** Without guardrails, verify Increments internally rather than opening broadly.

### 7.3. Keep Dependencies Visible Without Turning Them into Excuses

US-03 needs a valid status source. Teams can:
- Align API contracts early.
- Use contract tests.
- Pair UI/API builders.
- Integrate frequently via CI.
- Expose blockers instead of starting more PBIs.
- Pick a Sprint Goal matching a complete slice.

Backlog updates must weigh **finishability** and risk; high-value items full of unknowns may need discovery first.

## 8. Creating Product Backlog V0: An Ordered Table, Not a Wish List

### 8.1. Minimum Fields for Decisions

A PBI can record:
- **ID** and short title.
- **Actor / value or risk addressed.**
- **Outcome/AC and Product Goal link.**
- **Status:** not started, in progress, Done—kept separate from ordering.
- **Clarity / main dependencies.**
- **Relative size or effort** (if forecasting requires it).
- **Order in Product Backlog** and **rationale**.
- **Evidence source, review date** as needed.

The Scrum Guide does not mandate these exact columns; fields are **practical aids for transparency**.

### 8.2. Product Backlog V0 (Pre-Feedback)

Product Goal: learners submit registrations, understand status, and never confirm past capacity.

| V0 Order | ID | PBI / Objective | Value or Risk | Key Dependencies | Initial Status |
| ---: | --- | --- | --- | --- | --- |
| **1** | PB-01 | Submit request, get lookup code, save PENDING | Entry point to journey | Permissions, request ID | Ready |
| **2** | PB-02 | Confirm seat with consistent capacity check | Prevent overbooking | Transactions and business rules | Ready |
| **3** | PB-03 | Authorized PENDING/CONFIRMED status page | Learners read truth from source | PB-01, PB-02, status API | Ready |
| **4** | PB-04 | Email after CONFIRMED | Cut manual checking need | PB-02, notification service | Refinement |
| **5** | PB-05 | Organizer view of roster and capacity | Support session management | Admin rights, registration data | Refinement |
| **6** | PB-06 | Filter and search workshops | Help pick matching session | Workshop data | Candidate |
| **7** | PB-07 | Learner cancellation request | Support plan changes | PB-01/02, seat-release rules | Candidate |
| **8** | PB-08 | Export registration list | Controlled reporting | PB-05, data permissions | Candidate |
| **9** | PB-09 | Track status errors and response latency | Reliability, error evidence | Logging/observability | Candidate |
| **10** | PB-10 | Full status-load error and timeout handling | Prevent wrong alerts on errors | PB-03, network-error tests | Candidate |

**V0 is a hypothetical ordering map, not proven optimal.** Placing PB-04 fairly high reflects an assumption that email cuts Support load; post-feedback that may no longer rank best.

### 8.3. Separate Status from Order

- **Order 1** does not mean work has started.
- **Ready** does not mean the Product Owner promised a launch date.
- **Candidate** does not mean permanently unimportant.
- **Done** is a DoD-compliant result, not re-ordered like undone tasks.
- Keep Done PBIs in history while keeping **active backlog** limited to selectable work.
- PBIs can **split, merge, drop, or rewrite** as learning happens.

### 8.4. Why Is This the Product Backlog, Not the Sprint Backlog?

In Scrum:
- **Product Backlog** is the emergent, ordered list of what improves the product; Product Owner is accountable for effective management and ordering.
- **Sprint Backlog** comprises Sprint Goal, selected PBIs, and Developers' plan to deliver the Increment.
- Re-ordering the **Product Backlog** does not let outsiders drop/inject tasks in the **Sprint Backlog** without considering the Sprint Goal, accountabilities, and scope negotiation.

This distinction becomes critical when urgent feedback arrives **mid-Sprint**.

## 9. Ordering V0 by Value, Risk, Dependencies, and Learning

### 9.1. There Is No Mandatory Scoring Formula

Factors to weigh:
1. **Product Goal link:** how does it advance the goal?
2. **User value:** which real task or problem is solved?
3. **Harm / risk level:** bad data, security, mandatory obligations?
4. **Urgency / cost of delay:** what window closes if delayed?
5. **Learning opportunity:** which PBI tests high-impact assumptions?
6. **Size / effort:** can a smaller slice ship?
7. **Dependencies:** what prerequisites come first and how do we cut waits?
8. **Evidence reliability:** real observations or one person's request?
9. **Long-term cost:** operations, CI, data, change management.
10. **Guardrails:** requirements that scores cannot trade off?

### 9.2. Example Scoring for Discussion Only

Suppose the team temporarily uses a 1–5 scale for **Product Goal value, urgency, and risk reduction**, plus T-shirt sizes S/M/L for rough bulk. These are **illustrative local scales**, not quantitative forecasts.

| ID | Value 1–5 | Urgency 1–5 | Risk Reduction 1–5 | Size | Assessment |
| --- | ---: | ---: | ---: | --- | --- |
| PB-01 | 5 | 5 | 3 | M | Needed for learners to submit |
| PB-02 | 5 | 5 | 5 | M/L | Capacity guardrail; non-negotiable |
| PB-03 | 5 | 4 | 4 | M | Enables self-service status |
| PB-04 | 4 | 3 | 1 | M | Assumes email cuts inquiries; untested |
| PB-05 | 3 | 2 | 2 | L | Admin needs clear tasks first |
| PB-09 | 2 | 2 | 4 | S/M | May rise if real errors surface |
| PB-10 | 3 | 2 | 4 | S | Timeout risk under-tested |

**Never sum numbers blindly into "absolute priority."** PB-02 enforces safety invariants and cannot sink just for being Large. If using ratios (e.g., weighted score/size), state normalization rules, uncertainty, and mandatory overrides.

### 9.3. Distinguish Risk from Value

A technical PBI like "last-seat concurrency tests" creates no visible screen yet **protects user value and rights**. Link it to risks, DoD, and Product Goal rather than assigning "0 value" just because users see no new button.

### 9.4. V0 Ordering Rationale Must Be Traceable

| V0 Decision | Rationale | Assumption to Test |
| --- | --- | --- |
| PB-01/02/03 at top | Creates registration flow and reliable status | Users understand status via self-lookup page |
| PB-04 at 4 | Stakeholders believe email cuts inquiries | Do learners truly want email or clearer in-page copy? |
| PB-05 at 5 | Organizers want data visibility | Does a dashboard reduce errors/load more than UI clarity? |
| PB-09/10 lower | Insufficient data yet on error rates | Does the system struggle on network drops/timeouts? |

A solid initial order is a **transparent, changeable judgment**, never a claim "we predicted the future right."

## 10. Designing a Small Increment and Feedback Plan

### 10.1. What Should the First Increment Test?

In a hypothetical Sprint or delivery cycle, the team picks a finishable first slice from PB-01, PB-02, PB-03 rather than pulling all 10 PBIs to look busy.

**Sample Sprint Goal:**

> "Learners can submit registration requests and view accurate status from a trusted source, while organizers confirm seats without exceeding capacity in pilot scope."

Developers and Product Owner clarify scope; Developers plan. If PBIs prove too big or risky, trim scope or adjust observation windows—**never lower DoD**.

### 10.2. Technical Work Helping the Increment Reach Done

- Consistent seat-confirmation transaction design.
- Tests for PENDING/CONFIRMED states.
- Tests for two requests competing for last seat.
- Authentication and authorization for status reads.
- Timeout handling never self-claiming a seat.
- Automated CI running appropriate tests.
- Logging without unnecessary sensitive personal info.
- Rollback or feature-kill switch proportional to risk.
- Clear UI within V0 AC scope.

### 10.3. Preparing Feedback Before Shipping

Before opening to a small cohort, the team documents:

| Learning Question | Method | Metric or Evidence | Guardrail |
| --- | --- | --- | --- |
| Do learners grasp PENDING != reserved? | Observe 30 hypothetical users doing task; ask meaning | Comprehension rate per script | No false confirmations |
| Do learners need email or just lookup? | Interviews and channel choice observation | Situational need, not polls alone | Privacy, anti-spam |
| Any overbooking on concurrent confirm? | Concurrency tests + appropriate telemetry | Zero invariant breaches in tests/monitoring | Halt rollout on capacity breach signs |
| Does status break on timeout? | Fault-injection on safe environment | UI never guesses CONFIRMED | No false alerts |
| Where do PBIs stall? | Work item age, cycle time, blocked reasons | Queues and wait times | Don't game KPIs by skipping tests |

Do not collect real phone numbers merely to test status comprehension. If testing with real users, follow consent, data-protection, and rollout limits.

### 10.4. XP Practices for Early Feedback

- **Test-driven development (TDD):** test critical rules where fitting.
- **Pair programming:** pair on tricky seat-confirmation transactions/contracts.
- **Continuous integration:** small frequent integrations instead of Sprint-end merges.
- **Refactoring:** keep code easy to adjust when feedback shifts requirements.
- **Small releases:** shorten time to real evidence.
- **Appropriate collective ownership:** avoid single-person bottlenecks on critical code.

These practices do not guarantee product-market fit, yet let teams **adjust backlog and code faster and safer**.

## 11. End of First Increment: Delivered vs. Unknown

Suppose PB-01, PB-02, PB-03 **truly meet DoD** and run in a safe trial. They move to **Done** history, leaving the active prioritized backlog.

The team now has:
- Registration requests stored as PENDING without claiming a seat.
- Capacity-checked seat confirmation.
- Status page backed by properly authorized APIs.
- CI/technical tests covering described scenarios.
- User behavior observability on a small flow.

The team **still does not know for sure**:
- Do learners truly distinguish PENDING from CONFIRMED?
- Is email the best way to cut Support load?
- Does the UI explain timeout scenarios clearly?
- Does an admin dashboard beat fixing status comprehension?
- Is the initial cohort representative enough?

**Increment Done and Product Goal correctness are two distinct checks.** Next, feedback drives re-ordering open PBIs rather than rewriting history on Done items.

## 12. Gathering Actionable Feedback

### 12.1. Channels Fitting the First Increment

In the hypothetical pilot, the team uses:
- **Task observation:** have learners submit and state whether they think a seat is held before facilitators explain.
- **Support feedback:** log status-related inquiries against registration volume, separating repeat contacts.
- **Fault-injection tests:** simulate timeouts/network failures to verify UI responds safely and stays recoverable.
- **System logs:** verify statuses come from authoritative sources without dumping unneeded personal data in dashboards.
- **Organizer interviews:** identify one concrete decision lacking information today.
- **Sprint Review:** inspect the live Increment and observations with stakeholders, not just pretty slides.
- **Flow metrics:** check how long Done PBIs took and whether reviews blocked—never to rank people.

Each channel answers a different question. Never replace task tests with page-view charts, or behavior observation with "demo looked nice" praise.

### 12.2. Feedback Log F01–F05 (All Hypothetical Data)

| ID | Source & Observation | Type | Potential Impact | Current Confidence |
| --- | --- | --- | --- | --- |
| **F01** | Out of 30 trial runs, 20 grasped PENDING != reserved; 10 misread it | Outcome / UX | Learners form false expectations | Small sample; strong enough signal to probe |
| **F02** | 100 registrations generated 18 Support contacts asking status | Demand / Support | Raises support load and confusion | Unknown if contacts repeat by user |
| **F03** | In 20 simulated network failures, 3 stuck on long spinner without retry guidance | Quality / usability | Learners don't know latest status | Simulation may differ from production |
| **F04** | One organizer wants a multi-chart colorful dashboard | Stakeholder opinion | May aid management; unclear which decision | Single viewpoint, lacks task grounding |
| **F05** | Some learners want email or SMS right after submit | Need + solution pitch | Need to cut status uncertainty | Unclear if wanting receipt, PENDING, or CONFIRMED |

**Reading numbers accurately:** F02 is **18 contacts / 100 registrations**, never "18% of learners complained" when one person can ask multiple times. F03 occurred in **fault-injection testing**, not proving widespread production errors.

### 12.3. Separating Observations from Solutions

For F01:
- **Observation:** 10/30 answered wrongly whether PENDING holds a seat.
- **Hypothesis A:** label "Đang chờ xác nhận" ("Awaiting confirmation") isn't explicit enough.
- **Hypothesis B:** prior screen used "Đăng ký thành công" ("Submitted successfully"), misleading users.
- **Hypothesis C:** learners skipped explanatory text due to placement.
- **Proposed solution:** add "Chưa được giữ chỗ" ("Seat not yet reserved"), change button labels, highlight status and next steps.
- **Next action:** test comprehension and pinpoint confusion before picking a heavy overhaul.

For F05, "instant SMS" risks wrong expectations if wording implies confirmation before CONFIRMED occurs. Separate **receipt alerts (PENDING)** from **seat-reserved alerts (CONFIRMED)**.

### 12.4. Critical Risks Need Their Own Escalation Path

Suppose instead of a spinner, the team finds UI displaying "Đã xác nhận" ("Confirmed") on API timeout before authoritative confirmation. That is a **severe business hazard**; if hitting real users, trigger incident triage, mitigation, and verification per policy—never wait for a refinement meeting or priority scoring.

The main exercise treats **F03 as spinner and missing guidance**, keeping the "false confirmation" case as a **hypothetical escalation scenario** without inflating data.

## 13. Calculating and Interpreting Initial Signals Properly

### 13.1. PENDING Comprehension Rate

~~~text
Correctly understood: 20
Tested: 30

Comprehension rate = 20 / 30 × 100% ≈ 66.7%
Misunderstood rate = 10 / 30 × 100% ≈ 33.3%
~~~

In this small sample, roughly one-third misread it. That **directly affects the Product Goal**, justifying heightened priority and testing, yet **does not prove** 33.3% of all learners everywhere misunderstand.

### 13.2. Support Inquiry Rate

~~~text
Status-inquiry contacts: 18
Registrations in period: 100

Ratio = 18 / 100 = 0.18 contacts / registration
      = 18 contacts / 100 registrations
~~~

This is a **contact-to-registration ratio**, not the probability one learner hits an issue. Five people calling repeatedly means something different from 18 people calling once.

### 13.3. Network Fault-Injection Results

~~~text
3 / 20 fault simulations stuck on long spinner = 15% in test sample
~~~

This guides fixing error states and retry copy. Never cite 15% as real production failure rates; fault injection intentionally induces network errors.

### 13.4. A Formula Cannot Replace Decisions

If relying strictly on feature votes, email or dashboards might win more votes. Yet F01 speaks directly to **status comprehension**, and PB-02 protects **capacity invariants**. Good decisions weigh **goals, risk, reliability, and learning**, not vote counts alone.

## 14. Feedback Triage: The Bridge Before Editing the Backlog

### 14.1. A Transparent Triage Flow

~~~mermaid
flowchart TD
    A[Feedback F01-F05] --> B[Classify: incident, bug, outcome, need, proposal]
    B --> C{Active severe harm occurring?}
    C -->|Yes| D[Incident / mitigation per policy]
    C -->|No| E[Check against Product Goal and evidence]
    E --> F{What decision is needed?}
    F -->|Small trial| G[Create experiment PBI with hypothesis]
    F -->|Product tweak| H[Add / edit / split PBI and AC]
    F -->|Quality gap| I[Elevate / update tech & test PBI]
    F -->|Not fitting yet| J[Keep source, log rationale / revisit trigger]
    D --> K[Transparent backlog / incident record]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L[Product Owner weighs order of open items]
~~~

**Triage does not shove every comment to #1.** Feedback may turn into:
- A bug to fix.
- An improvement PBI.
- Clarified acceptance criteria on an existing PBI.
- A small experiment if evidence is thin.
- Merged with an existing duplicate request.
- Parked with rationale and revisit criteria.
- Routed to incident policy if actively causing harm.

### 14.2. Concrete Triage Decisions

| Feedback | Recommended Decision | Backlog Impact | Owner |
| --- | --- | --- | --- |
| **F01** PENDING misunderstood | Test and clarify copy stating "seat not reserved" | **Create PB-11** with tests/experiment | PO decides order; Developers implement |
| **F02** High Support questions | Pair with F01; find journey confusion point | Strengthens PB-11 priority; avoid duplicate PBI | PO + Support + Developers |
| **F03** Spinner on network error | Clarify error exit, retry, stale status | **Promote PB-10** and add ACs | Developers propose tech; PO orders backlog |
| **F04** Colorful dashboard request | Probe supported tasks and decisions | **Do not promote PB-05**; needs discovery | PO with organizers |
| **F05** Email/SMS wishes | Test channel and timing demand | **Create PB-12** discovery; don't build SMS yet | PO with users/Developers |

### 14.3. Why Not Create Five Tickets for Five Feedbacks?

F01 and F02 likely share a root cause; creating two matching tasks bloats the backlog without adding value. F04 is just a solution opinion lacking basis for big capacity. F05 must separate receipt alerts from confirmations. **Backlogs describe product-improvement choices**, not message copy-pastes.

### 14.4. Who Has Final Say?

In Scrum, the **Product Owner is accountable for effective Product Backlog management, including ordering and transparency**. They may delegate refinement or data gathering while retaining accountability. Developers supply estimates, dependency/risk analysis, and DoD; stakeholders supply needs and constraints. **Never force the PO to solve non-domain technical details**, nor let anyone create a shadow "Top Priority" list hidden from the team.

## 15. Refining New and Updated PBIs

### 15.1. PB-11 – Explaining PENDING to Prevent Misunderstanding

**User story PB-11:**

> As a learner who submitted a registration request, I want it clearly stated that PENDING **does not yet reserve a seat** and what happens next, so that I don't schedule around an unconfirmed spot.

**Proposed V1 Acceptance Criteria:**
1. On PENDING, UI shows wording equivalent to **"Awaiting confirmation – seat not yet reserved"**.
2. On CONFIRMED, show confirmed only when authoritative business data states a seat is validly held.
3. Copy distinguishes **"Request received"** from **"Seat confirmed"**, including right after form submission.
4. Messaging meets accessibility standards, not relying on color alone.
5. In a scripted trial, measure the share of users correctly answering "Do I have a seat yet?"
6. Never degrade access-control tests, data consistency, timeout handling, or DoD.

If best phrasing is unclear, PB-11 can **split into a tiny copy/flow trial** and an implementation PBI once evidence lands.

### 15.2. PB-10 – Status Error and Timeout Handling

PB-10 sat at rank 10 in V0, deprioritized earlier for lack of data.

After F03, add ACs:
1. When fetching status fails, display **"Unable to refresh status – please retry"** or equally clear message.
2. Never present stale state as freshly confirmed if the request failed.
3. If displaying cached data, explicitly mark it **stale/unverified latest status** per business policy.
4. Provide safe retry that refreshes status without re-submitting a new registration request.
5. Include network-error, timeout, and retry/idempotency tests.
6. Never log or expose excess personal data.

**Reason for promotion:** fault-injection proved broken error UX, tied directly to trustworthy status. If false confirmations occur in production, classify as an incident and intervene immediately rather than leaving it in regular backlog flow.

### 15.3. PB-09 – Meaningful Reliability Observability

PB-09 clarified:
- Log status-fetch success/failure events with safe fields.
- Distinguish timeouts, permission errors, server errors, and business outcomes.
- Define denominator-backed metrics (e.g., failed requests over valid requests).
- Set alerts proportional to risk.
- Enable post-rollout verification without collecting excess personal info.

**Never add telemetry just for "another dashboard."** It must surface wrong statuses, measure quality, or quantify user impact.

### 15.4. PB-12 – Finding the Right Notification Channel Before Building SMS

**Experiment PBI:**

> Test notification needs across PENDING/CONFIRMED states, timing, and self-lookup effectiveness; compare status page, email, and other channels under cost and privacy constraints.

**Output** is evidence and a decision:
- Research questions, user groups, scenarios.
- Rules for sending email after CONFIRMED.
- Risk that PENDING receipts get misread as seat holds.
- Channel cost estimates, accessibility, opt-out controls.
- Product Owner decides to keep, split, or demote PB-04 without rushing an SMS service.

### 15.5. PB-01/02/03 History Is Not Erased

PB-01/02/03 met DoD in the first Increment. They stay in **Done history**. PB-11 and PB-10 are **new improvements/fixes driven by feedback**—never pretend PB-03 "was never Done" just because the product needed more learning. If PB-03 actually **failed DoD when reported**, fix the status and quality gap honestly—that differs from iterating on new evidence.

## 16. Product Backlog V1: Reprioritized Table After Inspecting Feedback

### 16.1. Active Backlog Before and After

Right after the first Increment, PB-01/02/03 are Done. Remaining V0 items were **4 through 10**. Updating to V1, the Product Owner slots new PBIs by goal, risk, and clarity:

| V1 Active Order | ID | Initial V0 Order | What Changed | Rationale After Feedback |
| ---: | --- | ---: | --- | --- |
| **1** | **PB-11** | New | Clarify PENDING copy and test comprehension | F01 + F02 hit Product Goal directly |
| **2** | **PB-10** | 10 | Promoted; added error/retry ACs | F03 revealed confusing failure behavior |
| **3** | **PB-09** | 9 | Promoted; clarified risk telemetry | Need to detect and verify status impact |
| **4** | **PB-12** | New | Trial notification-channel demand | F05 lacks basis to build SMS yet |
| **5** | **PB-04** | 4 | Demoted behind status fixes | Email helps, yet doesn't fix PENDING confusion |
| **6** | **PB-07** | 7 | Relatively stable; added cancel rules | Real possible need, not top bottleneck yet |
| **7** | **PB-05** | 5 | Demoted; must define dashboard tasks | F04 is a solution wish lacking strong evidence |
| **8** | **PB-06** | 6 | Demoted via trade-off | Workshop search isn't top friction right now |
| **9** | **PB-08** | 8 | Demoted awaiting data-permission clarity | Exports need risk and real-user review |

**Read carefully:**
- PB-01/02/03 do not appear because they are **Done**, not deleted from history.
- Rank 10 for PB-10 was in **full V0**, while rank 2 is in **active V1**; do not subtract them to claim "jumped 8 spots" mathematically.
- PB-09 might fold **partly into PB-10 or DoD** if quality requires it; keeping it separate here models refinement discussion.
- Ordering reflects **contextual choice**, not a promise to deliver all nine items next cycle.

### 16.2. V0 vs V1: Explainable Decisions

~~~text
V0 after removing Done PBIs:
PB-04 -> PB-05 -> PB-06 -> PB-07 -> PB-08 -> PB-09 -> PB-10

V1 active:
PB-11 -> PB-10 -> PB-09 -> PB-12 -> PB-04 -> PB-07 -> PB-05 -> PB-06 -> PB-08
~~~

These are **deliberate shifts**:
- Added **PB-11** due to observed status misunderstanding.
- Promoted **PB-10** because timeout handling drives UX and reliability.
- Promoted **PB-09** to safely detect side effects and verify behavior.
- Added **PB-12** to learn before building new alert channels.
- Demoted **PB-04** rather than deleting, as post-confirmation email may remain valuable.
- Demoted **PB-05** because chart wishes lacked clear tasks.
- Deferred search, export, and cancellation where current risk/value trails; **if legal or operational rules mandate cancellation, revisit ordering immediately**.

### 16.3. Do Not "Score Away" Mandatory Obligations

Suppose PB-08 data export carries privacy risks. A subset of work covering data deletion/access rights may be **mandatory**, never demoted for "lacking revenue." Separate:
- Items **mandatory to operate legally/safely**.
- Items **investing in higher user value**.
- Items **experimenting to learn before scaling**.
- Items **unsuitable now, kept with rationale**.

Responsible reprioritization **never drops compliance, security, correctness, or DoD**.

## 17. Comparing Options While Weighing Evidence Confidence

### 17.1. V1 Decision Discussion Matrix

| Criterion | PB-11 Clear PENDING | PB-10 Timeout Errors | PB-04 Email | PB-05 Dashboard |
| --- | --- | --- | --- | --- |
| **Product Goal alignment** | Very direct | Very direct | Potentially supportive | Depends on org needs |
| **Current evidence** | F01/F02 | F03 simulation | F05 still vague | F04 single opinion |
| **Risk if ignored** | Learner false expectations | Unknown status on errors | Less convenience | Suboptimal management |
| **Small testable slice?** | Yes, copy/presentation | Yes, error state + retry | Yes, demand discovery | Yes, observe organizer tasks |
| **Dependencies** | UI/API, comprehension test | UI/network & error handling | Notification service, PB-02 | Permissions, data, UI |
| **Decision** | Build/test early | Build/test early | Await PB-12 discovery | Don't spend heavy capacity yet |

There is no magic "100-point" score. Matrices expose **rationale and unknowns**, especially when stakeholders disagree.

### 17.2. Cost of Delay Is Lost Value, Not Just Wait Days

Delaying PB-11 prolongs confusion, hurting experience and Support. Delaying PB-10 leaves network-error risk open. Delaying PB-04 hurts less if users can self-check status. Still, **never convert wait days into dollars** without behavioral and value data.

### 17.3. Keep Decision Rules Close to Information

- Product Owner owns **Product Backlog ordering** and decision transparency.
- Developers supply dependency analysis, effort, delivery feasibility, quality.
- Support brings real customer questions rather than demanding fixed solutions.
- Organizers identify impacted operational decisions.
- Safety/data owners define mandatory constraints.
- For conflicts exceeding team/product bounds, escalate cleanly—avoid "anyone edits backlog order."

### 17.4. Illustrative Decision Log

~~~text
Decision ID: D-2026-01 (hypothetical code)
Product Goal: Accurate registration and trustworthy status
Evidence: F01 20/30 understood; F02 18 inquiries/100 registrations;
          F03 3/20 fault-injections stuck on spinner lacking retry path
Assumptions: Page copy and error feedback drive misunderstanding
Options:
  A. Continue PB-04 email and PB-05 dashboard as in V0
  B. Prioritize PB-11/PB-10, then PB-09; test PB-12 before building new channels
Decision: Choose B within discussed scope and guardrails
Rationale: Stronger link to Product Goal backed by new evidence
Trade-off: Email/dashboard deferred; stakeholders must be informed
Ordering owner: Product Owner
Execution owners: Developers per Sprint/flow plan
Guardrails: No overbooking, no data leaks, uphold DoD
Review triggers: Next trial results, new bugs, business obligation shifts
Next checkpoint: Next Sprint Review / flow review per cadence
~~~

This is a **decision-logging template**; not every tiny PBI requires a long document.

## 18. What If Feedback Arrives Mid-Sprint?

### 18.1. The Product Backlog Can Change, Yet the Sprint Goal Is Not Arbitrary

Per Scrum Guide 2020:
- Product Owner continues managing and ordering the Product Backlog.
- Developers manage the Sprint Backlog and adapt daily toward the Sprint Goal.
- As new insight arrives, scope may be **clarified/negotiated with the Product Owner**, yet **never changed in ways endangering the Sprint Goal**.
- If the Sprint Goal becomes obsolete due to shifting context, **the Product Owner has authority to cancel the Sprint**—a conditional exception, not a knee-jerk reaction to every feedback item.

Suppose mid-Sprint the team works on PB-04 email and PB-05 dashboard when F01 arrives:
1. Product Owner triages F01 and updates Product Backlog ordering once grounded.
2. Developers inspect current work, Sprint Goal, and finishability.
3. If part of PB-11 supports the Sprint Goal, negotiate scope/execution together.
4. If unfitting and non-urgent, place PB-11 at the top **for next selection** without silently wiping Developers' plan.
5. If harmful data/false-confirmation risks emerge, run incident response per policy first, then expose Sprint impact transparently.

### 18.2. Example Mid-Sprint Decisions

**Current Sprint Goal:** "Learners see trustworthy registration status within trial scope."

- PB-11 clarifying PENDING likely **supports the Sprint Goal**, if capacity and team alignment fit.
- PB-05 admin charts can **wait** if unstarted, freeing capacity.
- PB-04 email if mid-build: weigh sunk effort, finishability, WIP, and abandonment risk—never assume "new feedback halts everything."
- PB-10 if exposing a critical business bug: handle by risk policy rather than just arguing priority points.

**Never let a stakeholder message alter the Sprint Backlog via one Developer privately.** Adjustments need context, authority, and transparent communication.

### 18.3. How to Reprioritize an In-Progress PBI

An active PBI carries:
- WIP consuming capacity.
- Accumulated context.
- Possible links to other tests/integrations.
- Risk if stopped mid-migration.
- Remaining value if finished cleanly and small.

Decide:
- Finish the tiny current slice or stop safely?
- Split unfinished parts back to backlog?
- If paused, are code and feature flags in a safe state?
- Does it threaten Sprint Goal attainment?
- Who communicates forecast impacts?

**Reprioritizing never justifies infinite WIP.**

## 19. If the Team Uses Kanban Instead of Sprints

### 19.1. Re-Order Ready and Protect Workflow Boundaries

Illustrative Definition of Workflow:

~~~text
Intake -> Ready -> Doing -> Review -> Verify -> Done
                   ^ STARTED                 ^ FINISHED
~~~

In a pull system:
- Product Owner / product lead keeps items **not yet Started** ordered per policy.
- Team pulls new items only when WIP slots allow.
- Started items do not vanish from WIP merely because priority fell.
- For urgent risks, expedite policies define who triggers them, which items pause, and guardrails.
- Watch **work item age**, throughput, cycle time distribution, and blocked reasons to judge impact.

### 19.2. WIP Limit Example

Suppose:
- Doing: 3 items.
- Review: 2 items.
- Verify: 1 item.
- Total WIP Started to Finished: **6 items**.

If max WIP is **6**, do not pull PB-11 into Doing right away just because it jumped to #1 while six items stay Started—unless justified exception rules and trade-offs apply. Instead, **help finish** an active item or safely pause one per policy. Feedback re-orders **upcoming work**; it does not magically create extra capacity.

### 19.3. Different Selection Cadence, Same Learning Loop

- Scrum uses Sprint Goals and inspect/adapt events within Sprints.
- Kanban visualizes/defines workflow, limits WIP, and tracks continuous flow.
- Both fold customer feedback into next priorities, guard quality, and run improvement experiments.
- Never force Kanban teams into fake Sprints just to "look Agile"; never call a column board mature Kanban without workflow policies.

## 20. Measuring Whether Reprioritization Actually Delivered Value

### 20.1. Outcomes, Quality, Flow, and Learning Together

| Perspective | Signals | Question to Ask |
| --- | --- | --- |
| **Outcome** | PENDING comprehension rate, Support inquiries per registration | Are learners less confused? |
| **Quality** | Seat-confirmation bugs, security, timeouts, incidents | Is it safe and business-accurate? |
| **Flow** | WIP, work item age, throughput, cycle time | Did new choices congest the system? |
| **Learning** | Tested hypotheses, decisions changed from feedback | Did key uncertainties shrink? |
| **Cost / capacity** | Build/maintenance effort, opportunity cost | Was deferring email/dashboard worthwhile? |
| **Sustainability** | Interruptions, single-expert bottlenecks, overtime | Can the team sustain this pace? |

Never measure success by how often the backlog changed. **Changing often isn't good by itself; changing right on evidence is.**

### 20.2. Simulating a Post-PB-11/PB-10 Check

Suppose after controlled rollout, the team tests **another sample of 30 learners** and observes the period:

| Signal | Before Change | Hypothetical After |
| --- | ---: | ---: |
| Understood PENDING in trial task | 20/30 | 26/30 |
| Comprehension rate | 66.7% | 86.7% |
| Status Support inquiries / 100 registrations | 18 | 10 |
| Fault-injections stuck on spinner / 20 tries | 3 | 0 |
| Observed capacity breaches in tests/monitoring | 0 | 0 |

Calculations:

~~~text
Comprehension before = 20/30 × 100% ≈ 66.7%
Comprehension after  = 26/30 × 100% ≈ 86.7%
Absolute gain = 86.7 − 66.7 = 20.0 percentage points
Relative gain = (26/20) − 1 = 30%

Support contact ratio:
Before = 18 contacts / 100 registrations
After  = 10 contacts / 100 registrations
Drop = 8 contacts / 100 registrations
Relative drop = (18−10)/18 ≈ 44.4% across two illustrative windows
~~~

**Never conclude PB-11/PB-10 alone caused exactly 20 percentage points improvement or 44.4% fewer Support contacts.** Learner samples differed, repeat visitors may have learned the old UI, Support may have improved scripts, workshop counts shifted, or ticket logging changed. Zero observed bugs **never proves zero risk**.

### 20.3. When Results Fall Short of Expectations

Suppose after PB-11, comprehension edges only to 21/30, or support inquiries stay flat. Sensible decisions:
- Interview people who answered wrongly; check screen sequence.
- Re-check trial conditions and phrasing of test questions.
- Trial smaller pre-submit page adjustments.
- Test another cohort.
- Pause expansion if side effects appear.
- Revisit the hypothesis rather than trying to "prove PB-11 worked."

**A disproven experiment still brings value if it prevents bad investment and sharpens understanding.**

### 20.4. Evaluating Flow Without Hiding Paused Work

If reprioritizing leaves mid-built PB-04 email sitting for weeks, Done items may look fast while **aging WIP worsens**. Do:
- Track Started, unfinished items.
- Log pause/split decisions in safe states.
- Keep Started/Finished boundaries fixed rather than gaming charts.
- Watch throughput, cycle time distributions, and blocked reasons.
- Log quality and integration bugs on newly promoted items.

### 20.5. When to Revisit Ordering

Triggers include:
- Users misunderstand or fail tasks.
- High-risk incidents, security, or compliance issues.
- A key PBI/theme finishes and yields fresh data.
- Business needs or market conditions shift.
- An experiment returns conclusive directional evidence.
- Technical dependencies break existing forecasts.
- Product Goal is met or invalidated.

No need to shuffle the backlog hourly or wait until quarter-end. **Cadence and triggers serve learning and decisions**, not another rigid ceremony.

## 21. Negotiating with Stakeholders When Priorities Shift

### 21.1. Why Backlog Changes Spark Friction

When PB-04 email drops from V0 top 4 to rank 5 in active V1, email proponents may worry:
- "We promised organizers."
- "The team is violating the roadmap."
- "If we keep changing, when will anything finish?"
- "Why do explanation copy tweaks beat a dashboard?"
- "Are Developers just picking easy work?"

A responsible Product Owner never answers merely "Agile means being flexible." Show **evidence, risks, opportunity costs, rationale, and the next decision checkpoint**.

### 21.2. Concise, Verifiable Communication Template

> "In our first trial, 10 of 30 learners mistook PENDING for a reserved seat, and 100 registrations generated 18 Support status inquiries. We lack evidence that emails would fix pre-confirmation confusion. Therefore, our updated backlog prioritizes PB-11 (clarify PENDING), PB-10 (network-error handling), and PB-09 (quality observability) ahead of PB-04. Email is not cancelled; we will test channel demand via PB-12 and revisit at next Sprint Review. Capacity protection, data permissions, and Definition of Done remain unchanged."

This states clearly:
- **Observations** with denominators.
- **Hypotheses** being tested.
- **Prioritized options** and trade-offs.
- **Non-negotiables**.
- **Review date/conditions**.
- **PO and Developer accountabilities**.

### 21.3. Handling Genuine Disagreements

| Viewpoint | Decision-Clarifying Questions |
| --- | --- |
| Sales needs email now to close deals | Is there a specific contract clause? Which email type and real deadline? |
| Support wants clear status now | How many inquiries, and how are users impacted? |
| Engineering wants timeout fixed first | Does it risk false confirmations, block retries, or merely spin? |
| Operations needs more observability | Which blind spots affect what risk level? |
| Organizers want a dashboard | Which operational decision is blocked; is there a safe interim workaround? |
| Leadership wants fixed launch date | Can scope narrow or Increments split while upholding DoD? |

When goals compete, name **what gets deferred** when promoting something else. Not everything can be Priority #1 without shifting capacity, scope, or dates.

### 21.4. Product Goal Is a Filter, Not a Shield Against Obligations

Some work must happen even without directly boosting comprehension:
- Patching security flaws.
- Meeting data or accessibility obligations.
- Fixing active harmful bugs.
- Maintaining operational health and recoverability.
- Fixing broken billing/capacity rules.

Never cite "unrelated to current Product Goal" to dodge mandatory duties. **Separate obligations from optional optimizations**, then manage capacity and expectations transparently.

## 22. Two-Cycle Feedback Simulation Exercise

### 22.1. Cycle 0: Build Initial Backlog

Study group roles:
- Product Owner.
- Developers: frontend, backend, test/ops (capabilities, not implying three separate teams).
- Learners.
- Organizers.
- Support.
- Observer logging evidence, assumptions, and decisions.

**Brief:**
- Workshops have finite capacity.
- Learners submit requests before organizer confirmation.
- API can timeout.
- Accurate status beats pretty notifications.
- Email and dashboard demand remain uncertain.

**Steps:**
1. Write one Product Goal and up to three key outcomes.
2. Draw a user journey marking PENDING/CONFIRMED.
3. Draft at least six PBIs, including goal-linked quality work.
4. Write ACs for the top three PBIs.
5. Order V0 with rationale, dependencies, and confidence levels.
6. Pick a DoD-achievable first slice, stating guardrails.
7. Set two feedback questions and observation methods before building.

**Submission:** Product Goal + V0 table + one detailed PBI + feedback plan.

### 22.2. Cycle 1: Team Receives Adverse Feedback

Instructor/observer feeds data F01–F05:
- F01: only 20/30 grasp PENDING.
- F02: 18 status contacts per 100 registrations.
- F03: 3/20 fault simulations stuck on spinner.
- F04: one stakeholder proposes a dashboard.
- F05: some users want alerts, timing unclear.

Learners must:
1. Classify **observations, opinions, hypotheses, and risks**.
2. Spot which feedback hits the Product Goal directly.
3. Merge duplicate feedback and list unknowns.
4. Create/edit PBIs with ACs.
5. Re-order active backlog uniquely.
6. State three PBIs promoted, two deferred, one tested before building.
7. Draft a decision log with trade-offs and authorities.
8. Send an explanatory stakeholder message.

**Submission:** feedback log + V1 + decision log + message.

### 22.3. Cycle 2: Verify Outcomes and Pick Next Steps

Instructor feeds post-fix data:
- 26/30 grasp PENDING.
- 10 Support inquiries per 100 registrations.
- 0/20 fault simulations stuck on spinner.
- Zero capacity breaches observed in sample, yet zero risk unproven.
- PB-04 still unbuilt.

Team must:
1. Calculate differences in **percentage points** and ratios.
2. List **at least three confounders**.
3. State which guardrails stay and what to monitor next.
4. Decide whether to continue PB-12 discovery or promote PB-04.
5. State triggers if post-fix numbers worsen.
6. Log one more learning item cutting remaining uncertainty.

**Submission:** V1 results report + reasoned V2 decision.

### 22.4. Role-Play to Practice Priority Conflicts

- **Product Owner:** orders by value, protects one Product Backlog.
- **Developers:** judge feasibility, AC/DoD, dependencies, tests, WIP.
- **Support:** brings real data without dictating features.
- **Stakeholder:** advocates business needs, clarifies constraints.
- **Observer:** flags which decisions rest on data vs. assumptions, and what slipped.
- **Facilitator / Scrum Master:** fosters effective dialogue without overriding the PO on backlog order.

**Passing standard:** total agreement isn't required, yet **clear decision rights, rationale, and next verification steps** are.

## 23. Common Mistakes When Building and Changing Backlogs

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Building backlog from one person's feature list | Misses real user problems | Discovery and Product Goal |
| No Product Goal | Every stakeholder applies different criteria | Measurable product goal |
| User stories are just tech tasks | Unclear delivered value | Vertical slices and outcomes |
| Stories too big | Feedback arrives late | Split by journey/risk |
| User story written without ACs | Divergent views, rework | Rules, examples, tests |
| Treating PENDING as seat reserved | Harms users | Unified business status meanings |
| Treating merged code as Done | No safe Increment | DoD and integration |
| Ordering by highest-paid opinion | Ignores user feedback | Transparent evidence and trade-offs |
| Scoring every PBI mechanically | Pushes mandatory risks downward | Separate safety/compliance duties |
| Ordering without rationale | Hard to explain changes post-feedback | Log rationale and assumptions |
| Freezing roadmap despite new evidence | Builds wrong product longer | Adaptive Product Backlog |
| Flipping backlog on every casual remark | Spikes WIP and thrashing | Triage and check reliability |
| Copying every message into a ticket | Duplicates and backlog bloat | Group by problem/hypothesis |
| Treating solution pitches as needs | Builds SMS without fixing status | Probe root need |
| Collecting only positive feedback | Bias | Observe tasks and failure scenarios |
| Measuring only ticket completion | Misses whether users understood | Outcomes/quality/flow |
| Counting Support contacts as broken users | Wrong denominator and meaning | Define contacts/unique users |
| Dropping AC tests when PBIs shift | Regressions slip through | Update tests and DoD |
| Reordering silently without noting deferrals | Erodes stakeholder trust | Communicate trade-offs |
| Outsiders secretly altering Sprint Backlog | Breaks Sprint Goal | Negotiate per accountabilities |
| PO forcing unlimited Developer commitments | Breaks feasibility and quality | Forecast by capacity/flow |
| Answering feedback by piling on WIP | Lengthens cycle time | Pull and WIP limits |
| Putting severe data bugs in slow refinement | Extends user harm | Incident/mitigation per policy |
| Assuming zero bugs in tiny sample = 100% safe | Leaves risks unguarded | Tests, monitoring, guardrails |
| Treating story points as money/value | Misorders priorities | Real value, risk, outcomes |
| Dumping sensitive data on public boards | Privacy risk | Access controls and minimization |
| Deleting Done PBI history | Loses traceability of decisions | Keep history; open new improvement PBIs |
| Keeping every idea forever in backlog | Loses focus | Merge, close, drop with rationale |
| Measuring Done items only | Ignores stale stuck work | Track aging WIP and blocked time |
| Never inspecting post-change outcomes | Missing learning loop | Trial, measure, keep/adjust/stop |
| Claiming causation from two 30-person samples | Overconfident decisions | Disclose confounders; keep testing |
| Turning refinement into long mandatory meetings | Wastes time without clear choices | Continuous targeted refinement |
| Shipping pretty dashboards before correctness | Delays real value | Tie to Product Goal and invariants |

## 24. Guided Practice Exercises

### Exercise A – Draft Product Goal and Outcomes (10 min)

A team gets only the request: "Build a workshop portal with login, email, dashboard, search, and export."

Write:
1. One user-centered Product Goal.
2. Two outcomes to measure.
3. Two guardrails.
4. One discovery question before picking solutions.

**Guided answer:** Goal may be valid registration and clear status without overbooking. Outcomes: PENDING comprehension and fewer Support status inquiries. Guardrails: data permissions and capacity consistency. Discovery: "When do learners need to know a seat is held?" rather than "Prefer SMS or email?"

### Exercise B – Write Useful Stories (15 min)

Convert three tasks:
- "Add status column to database."
- "Build status page."
- "Send automated email."

into user stories or PBIs tied to the Product Goal. For each, note:
- Who needs it?
- What task or problem?
- What benefit?
- How to verify?
- Any dependencies?

**Guided answer:** never treat a database column as complete value; anchor it in viewing accurate status, clarifying PENDING/CONFIRMED and email trigger conditions.

### Exercise C – Write Acceptance Criteria and Guardrails (15 min)

For PB-03 status display, add:
1. AC for PENDING.
2. AC for CONFIRMED.
3. AC for timeout.
4. AC for permissions.
5. A post-delivery way to test user comprehension.

**Answer:** PENDING never holds a seat; CONFIRMED requires authoritative source; network error never guesses confirmation; block viewing others' registrations; test real tasks with users.

### Exercise D – Build a Six-Item V0 Backlog (20 min)

Pick at least six items from:
- Submit registration.
- Confirm seat.
- View status.
- Email.
- Dashboard.
- Search.
- Capacity tests.
- Timeout handling.
- Error observability.
- Cancel registration.

Order 1–6 with **Product Goal, rationale, dependencies, and unknowns**. Never use a single score to demote capacity-invariant testing.

**Hint:** safe registration/status slice first; email/dashboard remain options needing proof.

### Exercise E – Classify Feedback (15 min)

Feedback:
- 10/30 misread PENDING.
- 18 Support contacts per 100 registrations.
- 3/20 fault tests stuck on spinner.
- One stakeholder wants a dashboard.
- Some learners want SMS.

Classify into **outcome, support, quality, opinion, proposal**; identify:
- Which are observations?
- Which need more evidence?
- Which may share a root cause?
- Which hazard needs immediate escalation if hitting production?

**Answer:** F01/F02 may share status comprehension; F03 needs error-handling fixes; F04/F05 don't prove solutions yet. Harmful "false CONFIRMED" demands immediate incident policy if live.

### Exercise F – Calculate Pre-Feedback Figures (10 min)

20/30 learners understood, 18 inquiries per 100 registrations, 3/20 fault tests hit spinner.

1. Comprehension rate?
2. Misunderstanding rate in sample?
3. Correct phrasing for Support contact ratio?
4. Spinner rate in fault tests?
5. What **cannot** be inferred?

**Answer:**
- **20/30 ≈ 66.7%** understood.
- **10/30 ≈ 33.3%** misunderstood.
- **18 contacts / 100 registrations**, not 18% of learners.
- **3/20 = 15%** in fault tests.
- Cannot infer production error rates, platform-wide probabilities, or certain causation.

### Exercise G – Build a Traceable V1 Backlog (20 min)

After PB-01/02/03 are Done, PB-04 through PB-10 remain. Add PB-11 and PB-12 from feedback.

Tasks:
1. Order V1 across the nine open items.
2. Name at least three rank shifts.
3. Draft AC for PB-11.
4. Add timeout ACs to PB-10.
5. Note one deferred PBI and rationale.
6. Protect mandatory obligations.

**Reference answer:** PB-11 → PB-10 → PB-09 → PB-12 → PB-04 → PB-07 → PB-05 → PB-06 → PB-08, varying if assumptions/constraints shift; **justify with evidence rather than copying the table**.

### Exercise H – Mid-Sprint Reprioritization (15 min)

Sprint Goal is "learners see trustworthy status," team works on PB-04 and PB-05. F01 lands mid-Sprint.

Identify:
- What the PO can change immediately.
- What Developers check in the Sprint Backlog.
- When to adjust scope.
- When to wait for next Sprint.
- When to trigger an incident.
- How to communicate trade-offs.

**Answer:** PO orders Product Backlog; Developers adapt plans toward Sprint Goal; negotiate scope without harming Sprint Goal. False production confirmations trigger incident response. Never let stakeholders slip PB-11 to one Developer while pretending prior commitments stay intact.

### Exercise I – Kanban and WIP (10 min)

Doing = 3, Review = 2, Verify = 1, total WIP limit = 6; PB-11 just jumped to #1 while unstarted.

1. Current WIP?
2. Auto-pull PB-11?
3. If a severe bug hits, how does policy adapt?
4. Does a blocked item count in WIP?
5. Which metrics evaluate improvement?

**Answer:** WIP = **6**; don't pull normally at limit 6. Bugs follow risk-based expedite/incident policy with explicit trade-offs; blocked post-Start stays in WIP; track age, throughput, cycle time, quality.

### Exercise J – Post-Change Results (10 min)

Before: 20/30 understood, 18 contacts/100 registrations. After: 26/30 understood, 10 contacts/100 registrations.

1. Before/after rates?
2. Percentage-point change?
3. Relative gain in comprehension?
4. Drop in contacts per 100 registrations?
5. Three reasons not to claim certain causation?

**Answer:** 66.7% → 86.7%, up **20 percentage points**, **30% relative increase** (20 → 26); 18 → 10 contacts/100, down **8 contacts/100**, or 44.4% relative to 18. Small differing samples, possible measurement shifts, concurrent interventions.

### Exercise K – Stating a "Not Doing" Decision (15 min)

Stakeholders ask for:
- PENDING emails reading "Registration successful."
- SMS on every status every five minutes.
- Dashboard with five charts.
- Full export of all learner emails/phones.

Choose:
1. One request to reject or reword because it misleads.
2. One request to validate demand first.
3. One request carrying data risks needing permission/policy review.
4. A blame-free explanation of refusal.

**Hint:** PENDING never holds a seat; high-frequency alerts cost money and spam users; personal exports need strict controls; dashboards must tie to operational decisions.

### Exercise L – Deciding V2 If Data Worsens (20 min)

After prioritizing PB-11, comprehension stalls, Support contacts rise, and PB-04 sits unfinished. Write a decision log:
- Knowns and unknowns.
- Data needing verification.
- Safe handling of Started work.
- Next option: keep, change, test, stop.
- Outcome/quality/flow measures.
- Decision authority and review date.

**Hint:** don't blindly bounce back to email just "to do something"; test hypotheses on where misunderstanding and risk lie. Never delete active WIP from flow charts to polish reports.

### Exercise M – PO and Stakeholder Role-Play (20 min)

One PO, one Support, one executive, two Developers.

Tasks:
- Support presents F01/F02.
- Executive demands email on original schedule.
- Developers note PB-10 bug risk and PB-11 small sliceability.
- PO chooses ordering, tests, and trade-offs.
- Observer flags evidence vs. assumptions.

**Passing standard:** clear decision, active listening, protected DoD, not treating every request as an order.

### Exercise N – Complete Artifact Set (30–45 min)

Pick another product (clinic booking, gear lending, room booking, or course enrollment) and submit:
- Product Goal and two outcomes.
- User/journey map.
- 8–12 ordered initial PBIs.
- Two user stories with ACs.
- First trial Increment and feedback method.
- Three multi-source feedback items.
- Reprioritized Backlog V1 (highlighting promotions/demotions).
- Decision log.
- Follow-up measurement trial and guardrails.
- 150–250 word stakeholder message.

V1 need not differ drastically from V0; **grading focuses on rationale and evidence**.

### 24.15. Self-Assessment Rubric

| Criterion | Not Yet | Meets | Strong |
| --- | --- | --- | --- |
| **Product Goal** | Feature list | User goal and constraints | Outcomes, uncertainty, guardrails |
| **Story / AC** | Vague tech tasks | Valuable story and testable AC | Vertical slice, errors/exceptions, DoD |
| **V0** | Unreasoned list | Ordered with trade-offs | Sourced assumptions, dependencies, risks |
| **Feedback** | Opinions only | Sourced observations, denominators | Separates causes, pitches, confidence |
| **V1** | Changed for loudest voice | New/edited/reordered PBIs | Traces F → PBI → Decision → Experiment |
| **Scrum / Kanban** | Reckless plan flips | Right authority, Sprint Goal/WIP | Manages capacity, risk, flow |
| **Measurement** | Done count only | Outcome + quality + flow | Grasps %-points, confounders, next learning |
| **Alignment** | Hides deferrals | Explains trade-offs | Clear owners, checkpoints, trust |

## 25. Project-Ready Templates

### 25.1. Product Goal and Hypothesis Sheet

~~~text
Product:
Primary users:
Observed problem:
Product Goal:
Current evidence:
Key assumptions:
Outcomes to measure (denominator, window):
Quality/security/business guardrails:
MVP / trial Increment bounds:
Unknowns:
Goal review checkpoint:
~~~

### 25.2. User Story and Acceptance Criteria Sheet

~~~text
PBI ID:
Title:
As [who], I want [need], so that [benefit]:
Product Goal link:
Business rules and examples:
Acceptance criteria:
- Given / When / Then:
- Error cases:
- Data-permission cases:
Applicable Definition of Done:
Dependencies / contracts:
Open assumptions:
Relative size if used:
Feedback source and owner:
~~~

### 25.3. Product Backlog V0/V1 Table

~~~text
Version:
Snapshot date / condition:
Product Goal:
Order | ID | PBI | Outcome/Risk | Evidence | Dependency | Size | Status | Rationale
...
Where Done PBIs keep history:
How merged/split/dropped items trace:
Ordering change authority:
Review trigger:
~~~

### 25.4. Categorized Feedback Log

~~~text
Feedback ID:
Source / channel:
Date and sample scope:
Verbatim observation (PII-protected):
Type: outcome / technical / flow / opinion / proposal / incident
Denominator / definition:
Known facts:
Hypotheses / possible causes:
Risk level and urgency:
What to verify next:
Related PBI / incident:
Decision owner:
Decision and review milestone:
Reply sent to submitter:
~~~

### 25.5. Post-Reprioritization Decision Log

~~~text
Decision ID:
Product Goal:
Prior version / New version:
Related feedback / evidence:
Remaining uncertainties:
Options:
Risks and cost of delay:
PBIs added/edited/merged/dropped:
PBIs promoted:
PBIs demoted and opportunity cost:
Decision:
Authorized decision-maker:
Developer / stakeholder input:
Guardrails and mandatory obligations:
Impact on Sprint Goal or WIP:
Implementers:
Evidence to collect:
Keep/adjust/stop conditions:
Review date:
~~~

### 25.6. Small Feedback / Experiment Plan

~~~text
Experiment ID and PBI:
Product Goal / hypothesis:
Target cohort and task:
Small intervention:
Sampling / cohort selection:
Primary metric, definition, denominator:
Baseline:
Target duration / sample size:
Supporting measures:
Quality, privacy, security guardrails:
Measurement owner and decision owner:
Confounders and interpretation risks:
Keep/adjust/stop criteria:
How results will be shared:
~~~

### 25.7. Post-Reprioritization Sprint / Flow Plan Sheet

~~~text
Product Backlog version:
Sprint Goal or flow goal:
Ready PBIs fitting the goal:
Capacity / WIP / measurement unit:
Started items and risks:
Dependencies to resolve:
Definition of Done:
Incident / expedite policy:
Who decides if new feedback lands:
What is deferred and needs communicating:
Checkpoints:
How throughput / cycle time / age / quality are tracked:
~~~

### 25.8. Learning and Next-Decision Report

~~~text
Product Goal:
New Increment truly Done:
New feedback and source:
Outcome before / after:
Quality and incidents:
WIP, throughput, cycle time, aging WIP:
Hypotheses supported / disproven / unclear:
Confounders and limits:
Cost / trade-offs:
Proposed Product Backlog V2:
Decision: keep / adjust / test more / stop
Owner and next checkpoint:
Stakeholders notified:
~~~

**Do not turn these templates into eight mandatory sign-off gates.** Store vital info inside existing backlog tools, issues, or decision logs. What matters is **traceability from feedback to rationale and action**, not extra paperwork.

## 26. Practice Completion Checklist

**Goals and Discovery**

- [ ] Defined product boundaries and target users.
- [ ] Product Goal states meaningful outcomes, not just a feature list.
- [ ] Separated user needs from stakeholder-proposed solutions.
- [ ] Logged critical assumptions and unknowns to test.
- [ ] Documented security, data, and business-correctness guardrails.
- [ ] Picked a small slice to ship and learn early.

**Backlog V0**

- [ ] Key PBIs hold ID, title, goal link, and source.
- [ ] At least one full user–need–benefit story exists.
- [ ] Acceptance criteria cover normal and error cases.
- [ ] Definition of Done separated from individual PBI ACs.
- [ ] Product Backlog has unique ordering, not everything "High."
- [ ] Ordering cites value, risk, dependencies, and learning.
- [ ] Large stories sliced into verifiable increments.
- [ ] Needed technical PBIs link to quality and Product Goal.

**Increment and Feedback**

- [ ] Increment truly met DoD before declaring Done.
- [ ] Feedback method designed before release/trial.
- [ ] User observation uses clear scripts and denominators.
- [ ] Business safety, timeout, and data-permission tests kept intact.
- [ ] Distinguished outcome, technical, and flow feedback.
- [ ] Key feedback cites source, timestamp, scope, and owner.
- [ ] Separated facts, hypotheses, opinions, and solutions.
- [ ] Avoided calling contact ratios affected-user rates without basis.

**Backlog V1 and Trade-Offs**

- [ ] Classified, merged, or split feedback to avoid duplicate PBIs.
- [ ] Added new PBIs or refined ACs from real evidence.
- [ ] Documented updated active backlog order post-feedback.
- [ ] Preserved Done PBIs in history rather than erasing on new learning.
- [ ] Stated which PBIs rose and why.
- [ ] Stated which PBIs deferred and their opportunity costs.
- [ ] Safety/compliance duties never ranked down by numeric scores.
- [ ] Product Owner or authorized role owns ordering.
- [ ] Stakeholders received rationale and next review checkpoint.

**Method-Appropriate Execution**

- [ ] In Scrum, Product Backlog changes never silently break the Sprint Goal.
- [ ] Developers engage in negotiating scope and plans.
- [ ] In Kanban, WIP limits and pull policies are honored.
- [ ] Started/blocked items never hidden to pretty up flow metrics.
- [ ] Severe risks follow dedicated incident/mitigation paths.
- [ ] CI, tests, and DoD keep guarding Increment quality.
- [ ] Explicit "not doing now" choices logged with reasons.

**Re-Measure, Learn, and Improve**

- [ ] Outcome metric has clean definition and denominator.
- [ ] Quality guardrails and side-effect checks active.
- [ ] WIP/age/throughput/cycle time monitor flow impact.
- [ ] Percentages and percentage points distinguished accurately.
- [ ] Conclusions avoid proving causation from small before/after samples.
- [ ] Clear triggers exist to keep, adjust, stop, or continue testing.
- [ ] V1/V2 decisions trace directly to feedback.
- [ ] Team can explain **what learning drove the priority shift**.

## 27. Summary: A Living Backlog Runs on Evidence and Decisions

This practice walked through a complete cycle:

1. **Start from the Product Goal**, not a wish list of features someone wants built.
2. **Frame needs into testable user stories and PBIs** with acceptance criteria, DoD, risks, and dependencies.
3. **Order Product Backlog V0** by value, safety, and learning while logging open assumptions.
4. **Ship a small Increment meeting Done** for early feedback instead of closing siloed tasks.
5. **Gather feedback with denominators and context**, separating user confusion, technical bugs, unclear demand, and solution pitches.
6. **Triage and update Backlog V1:** PB-11, PB-10, and PB-09 rose on fresh data; PB-04 and PB-05 deferred with reasons; PB-12 tests before investing in alert channels.
7. **Negotiate execution** within Sprint Goals or WIP without stuffing unlimited work or dropping guardrails.
8. **Re-measure outcomes, quality, and flow**, then keep, adjust, trial further, or stop based on evidence.

**A Product Backlog is not a frozen contract of work order; it is a transparent tool for product-improvement choices.** Responsible reprioritization is not changing for the sake of change, but helping teams deliver valuable, quality software—**spotting wrong assumptions early, cutting risk, and adapting to real feedback**.
