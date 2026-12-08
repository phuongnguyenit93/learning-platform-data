# Analyzing a Development Situation and Identifying Adaptation Needs

## 1. Integrated Practice: From Instability Signals to Evidence-Based Adaptation Decisions

Imagine a software development team building a seemingly simple feature: **learners self-enrolling in a free course with available seats**. At the first meeting, the requirement is briefly described as: "Add an Enroll button and save learner information." After several development cycles, the team runs into these issues:

- Learners do not know whether their request succeeded when the network is interrupted.
- Two learners simultaneously enrolling for the last seat occasionally cause the system to exceed capacity.
- The Product Owner receives proposals to add email notifications, a waitlist, and payments while the core functionality is not yet stable.
- Frontend, API, data, and testing complete many separate tasks, yet the integrated software does not meet the Definition of Done.
- An identity provider announces an upcoming token contract change; the change schedule does not align with the Sprint.
- The team starts adding new work to "maintain productivity," while in-progress items grow increasingly stale.

The appropriate response is not to immediately declare **"switch to Scrum,"** **"use Kanban,"** or **"write more unit tests."** First, it is necessary to understand **what is actually happening, who is affected, which assumptions remain unverified, which risks must be addressed, and which mechanisms prevent the team from delivering value**.

This is the **integrated practice** lesson of the **AGILE_DEVELOPMENT** module, connecting Agile value thinking and principles with user stories, Product Backlog, Scrum, Kanban, XP, Lean, and flow metrics. The focus is not on reciting frameworks, but on **analyzing a development situation to decide when, why, and how to adapt**.

All organizations, characters, figures, and events below are **hypothetical scenarios for learning purposes**, not reflecting any specific production system or enterprise. All calculations use illustrative data and must be re-verified when applied in practice.

### 1.1. Competencies to Achieve

After this lesson, learners can:

1. Reconstruct a development situation from **evidence, events, and data limitations**.
2. Distinguish **observed facts**, **interpretations**, **causal hypotheses**, **risks**, and **decisions**.
3. Identify adaptation needs across **value, requirements, scope, prioritization, workflow, engineering, coordination, and operations**.
4. Ask questions to protect the **Product Goal, Sprint Goal, Definition of Done**, data, and user permissions.
5. Select actions appropriate to the context, including **clarifying requirements, vertical slicing, limiting WIP, early integration, product experimentation, and adjusting plans**.
6. Specify **success measures, guardrails, decision-makers, and signals to revisit decisions**.
7. Discuss multiple reasonable options instead of seeking a "single Agile answer."

### 1.2. Final Output of the Practice

Learners will produce a concise yet verifiable **analysis sheet and adaptation plan**:

- A description of the problem and the user outcome to be achieved.
- A list of evidence, data gaps, and hypotheses.
- A dependency/value-stream map and key risks.
- Adaptation options, ordering rationale, and non-negotiable trade-offs.
- One or more value slices with clear acceptance criteria.
- A short-cycle experiment plan, primary metrics, and guardrails.
- Adjustment rules if new evidence emerges.

> **Analysis principle:** Only say "adaptation is needed" when you have identified **what change in reality makes the current assumptions/plan no longer suitable**, and know what must remain stable to protect value.

## 2. Case Profile: The Học Mở Online Learning Platform

### 2.1. Product, Users, and Goal

A hypothetical online learning product named **Học Mở** has a catalog of free and paid courses. Learners can currently view information, but must ask support staff when they want to enroll. The organization wants to reduce manual handling with a self-service flow.

**Illustrative Product Goal:**

> Eligible learners can independently choose and enroll in suitable courses, see a reliable status, and receive next-step guidance without needing staff to handle normal cases.

**Slice under consideration:** includes only **free courses with limited capacity**. Payments, refunds, and multi-channel notifications are not automatically part of this slice. If a real system has mandatory notification regulations, those must be verified and included in completion conditions, not arbitrarily omitted.

### 2.2. Stakeholders

| Stakeholder | Primary Need / Perspective | What They Can Decide or Provide |
| --- | --- | --- |
| **Learner** | Successfully enroll, see true status, no information leakage. | Experience feedback and usage behavior when collection is permitted. |
| **Support Staff** | Reduce unnecessary inquiries; look up safely during incidents. | Authorized support data, descriptions of common errors. |
| **Product Owner (PO)** | Maximize value and order the Product Backlog. | Product ordering/scope decisions within Scrum authority. |
| **Developers** | Create a usable Increment that meets DoD. | Technical design, Sprint Backlog, and execution plan. |
| **Scrum Master** | Support Scrum effectiveness, remove systemic impediments. | Facilitate improvement, not assign tasks for Developers. |
| **Quality & Security Specialists** | Verify permissions, data, and error behavior are correct. | Verification/recommendations according to capability, policy, and actual authority. |
| **Platform Team** | CI, test environments, operability. | Provide tools and controlled self-service. |
| **Identity Provider (IdP)** | Operate authentication and manage APIs/versions per agreement. | Contracts, support, sandbox, and changes within authorized scope. |
| **Management / Business Unit** | User outcomes, costs, milestones, risks. | Resources and decisions within authority, without replacing the PO. |

Role names describe **necessary capabilities**, without requiring a real organization to have separate departments for each. In Scrum, **Developers, Product Owner, and Scrum Master** are the three accountabilities; testing/security expertise may reside within Developers or act as external supporting capability depending on the organization.

### 2.3. Initial Technical and Process State

The product has:

- A web application displaying the course catalog and preliminary status.
- An enrollment API owned by the development team.
- A database storing learners, courses, and enrollments.
- An external identity service providing login tokens.
- CI running unit tests; integration tests against DB and IdP are unstable.
- Release schedule constrained by certain operational conditions.

The team uses **two-week Sprints** and holds Daily Scrum, Sprint Review, and Sprint Retrospective. However, work is split into layer-based tickets such as **"UI done,"** **"API done,"** **"DB done,"** and **"QA later."** Therefore, a list of closed tasks **does not automatically prove** that the learner enrollment Increment meets DoD.

### 2.4. Expected Business Outcomes

Not just "having an enroll button," but:

1. Authenticated and eligible learners see free courses with available seats.
2. Upon enrollment, the system verifies permissions and correctness **on the server**.
3. For a given learner–course pair, two active enrollments violating rules are not created.
4. Confirmations cannot exceed capacity under concurrent requests.
5. If a timeout occurs after data is saved, the learner has a way to know the **true final status**.
6. Learners cannot view other learners' private enrollments.
7. The system has the testing/integration and operational evidence required by DoD.

**Note:** Data and authorization checks must not be treated as "advanced parts for a later Sprint" if the feature is actually exposed to users. It can be broken into small technical steps integrated safely, but the capability declared **Done/usable** must satisfy mandatory conditions.

## 3. Case Data: Distinguishing What Is Measured from What Is Unknown

### 3.1. Hypothetical Support and Learner Behavior Statistics

During a limited trial, the team recorded the following aggregate data (completely **hypothetical**):

| Indicator | Observed in 4 Weeks | Interpretation Limits |
| --- | ---: | --- |
| Enrollment request attempts started | 200 | Does not mean 200 distinct people. |
| Attempts with confirmed successful enrollment status | 148 | No full analysis of the remaining requests yet. |
| Support tickets related to enrollment | 27 | One person may submit multiple tickets; may overlap with successful attempts. |
| Tickets asking "did my enrollment succeed?" | 12 | Subset of the 27 tickets; do not add as an independent category. |
| Instances of duplicate enrollment records flagged for investigation | 3 | Cause not yet concluded; impact must be verified. |
| Last-seat race condition test failures in integration environment | 2 times | Need version, test data, and reproducibility details. |
| Completion rate by started attempts (illustrative definition) | 148/200 = 74% | Does not mean unique-user conversion rate. |

Two notable signals are **data integrity risk** and **users lacking the ability to verify status**. Even so, **a test failure does not prove the bug has occurred in production**, and a record that "looks duplicate" is insufficient to attribute the root cause to a race condition.

**Safety priority:** If duplicate/over-capacity records or data exposure are verified to be affecting users, handle them immediately via incident response and data protection procedures without waiting for a Retrospective or a routine improvement experiment.

### 3.2. Hypothetical Development Statistics

From 24 PBIs reviewed over four weeks:

| Status at End-of-Period Snapshot | Number of PBIs | How to Interpret |
| --- | ---: | --- |
| Done according to published standard | 9 | Only items truly meeting DoD count; check standard quality. |
| Started but not yet Finished | 5 | End-of-period WIP under the chosen boundary. |
| Not Started | 10 | Not counted in WIP; may still belong to the backlog. |
| **Total** | **24** | **9 + 5 + 10 = 24**. |

Other measurements in the example:

- **Median cycle time** of the 9 Finished PBIs: 9 working days, using an agreed counting method.
- **Work item age** of the 5 in-progress PBIs: 3, 7, 10, 11, and 15 working days.
- **3 items** are noted waiting on the integration environment; **2 items** are waiting on API contract decisions. The two sets may overlap; do not automatically add them to five distinct items.
- Some PRs have long review wait times, but distribution data is insufficient to conclude reviewers are the main bottleneck.

Because cycle time is calculated only on **Finished items**, a 15-day-old PBI that is not yet Done **does not appear in the 9-day median**. Relying solely on the median of Done items can hide an accumulating queue.

### 3.3. Evidence Must Accompany Definitions

A useful metrics table needs to specify:

- **Time period** measured (calendar days, working days, timezone when needed).
- **Unit** (request attempt, learner, ticket, PBI, PR, or Increment).
- **Start/finish boundaries** of the flow metric.
- **Data source** and access permissions.
- **Duplicates/missing data** and inference limits.
- **What is verified** versus **what is suspected**.

Do not compare "200 enrollment attempts" against "27 tickets" and claim **13.5% of learners encountered errors**, because the two sets do not share the same unit and may not map one-to-one. You may calculate 27/200 as a **ticket-to-started-attempt ratio** for reference if the definition is published, but do not interpret it as the percentage of affected users.

## 4. Case Timeline and Signals Requiring Adaptation

### 4.1. Hypothetical Timeline Across Development Cycles

| Time | Event | Change Signal |
| --- | --- | --- |
| **Before Sprint 1** | Business requests "add an enroll button and save to DB." | Insufficient error behavior, authorization, and last-seat contention details. |
| **Sprint 1, Day 3** | Web and API implement in parallel without agreeing on full-capacity status. | Contract mismatch risk; can be clarified early with examples. |
| **Sprint 1, Day 8** | Three technical tasks report locally Done; integration tests not run. | No evidence of a usable Increment. |
| **Sprint Review 1** | Stakeholders want confirmation emails and a waitlist added. | New needs require triage, not automatic inclusion in the next Sprint. |
| **Sprint 2, Day 2** | Concurrency test shows capacity can be exceeded under test conditions. | Data risk requiring early verification and fixing. |
| **Sprint 2, Day 4** | Support logs questions following timeouts. | Signal that value is unmet; status path needs investigation. |
| **Sprint 2, Day 6** | IdP vendor announces upcoming changes to claims structure. | Dependency/compatibility risk; may not be an immediate blocker. |
| **Sprint 2, Day 8** | Shared test environment unavailable; in-progress items increase. | Need to adapt integration approach and WIP management. |
| **Sprint Review 2** | Management wants to keep the broad rollout date for all learners. | Need to present facts on DoD, risks, and release options. |

Days and Sprints are **illustrative time labels**. They do not prove that a piece of work must take an exact fixed duration.

### 4.2. Impact Pathway Diagram

~~~mermaid
flowchart TD
    A["Product Goal: reliable learner self-enrollment"] --> B["User story / acceptance criteria"]
    B --> C["UI + API + DB + permissions"]
    C --> D["Integration / concurrency tests"]
    D --> E{"Meets DoD?"}
    E -- "Not yet" --> F["Clarify, fix, reduce WIP, verify"]
    F --> D
    E -- "Yes" --> G["Usable Increment"]
    G --> H["Release per policy"]
    H --> I["Learner behavior / support / outcome"]
    I --> J["Learn from evidence, update backlog"]
    J --> B
    K["IdP / environment changes"] -. "Dependencies and uncertainty" .-> D
    L["Email / waitlist requests"] -. "Requires scope decision" .-> J
~~~

In the diagram, new events **do not share the same urgency**. An active data integrity risk requires different handling than a proposal to add emails for a future experience.

### 4.3. Questions Learners Must Answer Before Proposing Solutions

1. Is any event an **actual incident** requiring immediate response?
2. Is any issue merely **unclear requirements** that can be clarified within the current scope?
3. Which changes create **new product capabilities**?
4. Which parts are blocked by **external dependencies**, and which can proceed independently?
5. Is the team lacking **integration evidence** or actually lacking code?
6. Has the Product Goal changed, or does only **the plan to reach the goal** need to change?
7. Is there a way to deliver **part of the value safely** without waiting for all new ideas?
8. What **must not be traded off** even if stakeholders want a fast release?

## 5. The Most Important Technique: Facts, Interpretations, Hypotheses, Decisions

### 5.1. Four Layers of Information

| Layer | Example in the Case | How to Check |
| --- | --- | --- |
| **Observation / Fact** | In an integration test, two concurrent requests were confirmed despite only one seat remaining. | Record version/test data/steps and reproduce. |
| **Interpretation** | "The enrollment system may not be protecting capacity." | Reasonable as a warning, insufficient as a causal conclusion. |
| **Causal Hypothesis** | "Both requests read the seat count before writing, with no transaction synchronization mechanism." | Inspect transactions, constraints, isolation, logs, and concurrency tests. |
| **Decision / Action** | Pause feature expansion; verify the bug, fix the mechanism properly, and run regression tests. | Right decision authority, DoD evidence, and risk level. |

Distinguishing these four layers helps avoid **treating the wrong cause**. A failing test does not automatically prove a DB bug; test data might not be reset, a mock might return incorrect data, or actual logic might be wrong.

### 5.2. Evidence-Based Analysis Sentence Template

> "In test environment **version X**, the scenario of two learners competing for the last seat **failed twice**. We have not yet verified the root cause or production impact. The priority hypothesis is that the transaction/capacity write condition does not guarantee concurrency safety. The team will reproduce using isolated test data, inspect transactions, and review real data under authorized access; this enrollment behavior is not yet considered to meet DoD."

This phrasing is better than:

> "The database team messed up; we need to rewrite the entire API immediately."

The second version both **assigns blame without evidence** and chooses a massive solution before knowing the mechanism.

### 5.3. Do Not Use "Agile Adaptation" as an Excuse for Arbitrary Changes

Responsible adaptation requires:

1. **A new signal** or evidence that changes prior understanding.
2. **Impact** on value, risk, goal achievability, or Done conditions.
3. **Practical options** with their costs/trade-offs.
4. **Authorized decision-maker** and boundaries to uphold.
5. **A way to verify** whether the new action is helpful.

Not every new request needs immediate inclusion; not every old plan must be kept simply because it was "committed."

## 6. Classifying Change Signals to Know Where to Adapt

### 6.1. Do Not Equate Every Change with Scope Expansion

In the Học Mở case, each event demands a different type of decision:

| Signal | Primary Type | Adaptation Need | Non-Negotiable Boundary |
| --- | --- | --- | --- |
| "Enrollment succeeded" unclear on timeout | **Clarifying needed behavior** and improving experience | Agree on final status, result lookup mechanism, and retry handling. | Real data must be accurate; no false confirmations. |
| Last-seat race test fails | **Defect / quality risk** | Investigate, fix concurrency mechanism, regression test on suitable DB. | Do not exceed capacity; DoD must be met. |
| PO proposes adding email | **New capability need or unclarified condition** | Verify whether email is mandatory; if not, evaluate value and order in backlog. | If email is a real obligation, it cannot be arbitrarily dropped. |
| Stakeholder wants a waitlist | **Product expansion** | Explore ordering rules, notifications, expiration, and cancellation rights; split PBIs. | Do not conflate "waitlisted" with "enrolled." |
| IdP changing claims soon | **Dependency / versioning risk** | Verify current contract, consumer impact, contract/security tests. | Do not weaken token or permission checks. |
| Staging unavailable | **Flow / verification impediment** | Clarify owner, valid alternative environment, self-service, and Done forecast. | Do not call green mocks an integration PASS. |
| High WIP and waiting PRs | **Flow / collaboration issue** | Reduce batch size, pull by capacity, help finish, examine bottleneck. | Do not make metrics look good by hiding items. |
| Management demands full user launch on date | **Release pressure / decision-making** | Expose risks, evidence limits, release/no-go options. | Decision authority and mandatory controls. |

An event can belong to **multiple categories**. For instance, a timeout is both an acceptance criteria gap and an opportunity to reduce support tickets. Classify to **choose questions and actions**, not to argue over labels.

### 6.2. Changing Understanding Differs from Changing the Product Goal

The **Product Goal** can remain reliable self-enrollment while the team changes:

- How responses behave after timeouts.
- PBI ordering.
- How slices are split.
- The IdP integration plan.
- WIP policies and testing approach.
- Release milestones if standards are not met.

Do not conclude "the Product Goal must change" every time a test fails. Conversely, if evidence shows learners **do not need self-enrollment** or the real barrier is legal eligibility, the Product Owner and stakeholders may need to revisit product direction.

### 6.3. Adaptation Needs Exist at Multiple Layers

~~~mermaid
flowchart TD
    A["New signal / evidence"] --> B{"Where is the primary impact?"}
    B --> C["Value / user assumptions"]
    B --> D["Requirements / scope / order"]
    B --> E["Engineering / quality / operations"]
    B --> F["Flow / dependencies / coordination"]
    C --> G["Discover, measure outcomes, adjust goal if needed"]
    D --> H["Refine, slice, re-order backlog"]
    E --> I["Investigate bugs, tests, CI, architecture, safety gates"]
    F --> J["VSM, WIP, contracts, owners, escalation"]
    G --> K["Verify results and guardrails"]
    H --> K
    I --> K
    J --> K
~~~

The diagram is used to **pick a starting point**. In practice, a good adaptation plan coordinates multiple layers; for example, fixing a concurrency bug requires engineering work, but also backlog re-ordering and transparent communication about the release.

### 6.4. When Is Only Clarification Needed vs. a Scope Decision?

A useful criterion:

- If the answer defines **behavior necessary to meet the already chosen goal** without creating a new capability, it is usually **refinement/clarification**.
- If the answer adds significantly different behavior, channels, user groups, obligations, or costs, it may be a **scope change**.
- If implemented behavior **deviates from already confirmed criteria**, treat it as a **defect**, not automatically as a "new requirement for a future Sprint."
- If laws/regulations or severe risks emerge, handle them according to **authority and mandatory requirements**.

For example, clarifying that two concurrent requests must not exceed capacity is a **correctness condition** when the system allocates/holds finite seats; it should not be turned into a "nice-to-have." A waitlist when seats are full is a **different product capability**, requiring understanding of rules and value.

## 7. Analyzing Users and Defining Adaptive Outcomes

### 7.1. Learner Journey Over Time

A user journey can be broken down into:

1. **Discover:** learner views courses, schedules, and prerequisites.
2. **Authenticate:** system knows who is acting.
3. **Decide:** learner sees the course has open seats and necessary details.
4. **Request enrollment:** submits action to be processed accurately.
5. **Receive feedback:** succeeded, full, already enrolled, or status unknown.
6. **Self-verify:** views their course list or checks status after a network error.
7. **Participate:** receives next steps once confirmed.

If step 4 saves data but step 5 loses the response, from the learner's perspective **the task was not clearly explained**. This is an experience failure worth analyzing even if the server committed successfully.

### 7.2. Habit of Asking "What Happens Next?"

Ask these questions at each step:

- What does the learner see?
- What does the system know, and what **can it not yet know**?
- What is recorded as true data?
- What do the learner's permissions restrict viewing/changing?
- If an error happens here, does the learner have a recovery path?
- Does Support know how to inspect and explain safely?
- What proves this behavior is **useful**, rather than merely code running?

This connects **user stories** with **outcomes**, instead of turning them into a list of screens to build.

### 7.3. Distinguishing Output and Outcome

| Level | Example | How to Verify |
| --- | --- | --- |
| **Activity** | Refinement meeting, writing concurrency tests. | Work performed, artifacts created. |
| **Output** | Enrollment endpoint, status lookup page, integration pipeline. | Run/inspect integrated build, meets DoD. |
| **Outcome** | Learners complete independently and know true status, asking Support less. | Analyze authorized behavioral metrics and real feedback. |
| **Long-term Impact** | Reduced manual handling and increased learner trust. | Sustained tracking alongside context and other factors. |

Do not infer that **self-enrollment rate increased** solely from merged PR count. Conversely, a good outcome is sometimes achieved through a small **message and self-status lookup change** rather than building a large new subsystem.

### 7.4. Defining a Sufficiently Concrete Outcome

An outcome for testing improvement might be:

> "During a trial with eligible users and consistent measurement definitions, increase the proportion of enrollment attempts started that have a **clearly verified final status** without increasing data errors/permission violations; simultaneously reduce ambiguous-result inquiries calculated under the published metric."

**Do not set binding thresholds** from small illustrative data. You can state a target for learning, such as an experimental goal from 74% to **at least 85%** completion under the definition, but the target must be labeled a **hypothesis/desired goal** and observed alongside reliability, user-mix shifts, and support impact.

### 7.5. Where Is the Risk of "Building Things Nobody Needs"?

Stakeholders want email and a waitlist. Verify:

- Do learners really need email, or just a verifiable status after timeout?
- Are there mandatory notification requirements under contract/policy?
- When full, do learners want similar courses or truly want to wait in line?
- Does a waitlist require seat-holding rules, expiration, priority ordering, and cancellation rights?
- Does an email service introduce duplication/information disclosure risks?

Do not reject ideas simply because they are "not in the current Sprint"; nor should all ideas be pulled in immediately without knowing **value, cost, risk, and dependencies**.

## 8. Value Stream Analysis: Why Are Tasks Not Finishing?

### 8.1. Value Stream Mapping of the Enrollment Slice

Under a specific hypothesis, the flow from selected PBI to releasable Increment might include:

~~~mermaid
flowchart LR
    A["Refinement / business examples"] --> B["UI–API contract"]
    B --> C["Vertical slice development"]
    C --> D["Review / CI"]
    D --> E["Integration testing"]
    E --> F["Meets DoD"]
    F --> G["Release / observation"]
    E -. "Rework" .-> B
    G -. "Learner feedback" .-> A
~~~

Attach **waiting, active, blocker, and rework loop** data to the diagram. Do not automatically treat a "QA" step as waste merely because it sits at the end; the problem is **late verification due to work design**, missing environments, or contract mismatches.

### 8.2. Example Time for One Item — Not the Team Median

To practice analysis, examine **one completed PBI** passing through **non-overlapping** intervals, all in working days:

| Stage | Active Time | Waiting Time | Signal |
| --- | ---: | ---: | --- |
| Clarify behavior | 0.5 | 1.5 | Waiting on decision-maker for full-capacity case. |
| UI–API contract | 0.5 | 1 | Two teams interpret error codes differently. |
| Development | 2 | 1 | Context switching to another item. |
| Review and CI | 0.5 | 1.5 | PR waiting in review and CI queue. |
| Integration/verification | 1 | 2 | Staging lacks data and contention tests. |
| **Total** | **4.5** | **7** | **11.5 days** in sequential model. |

In the illustrative sample:

\[
\text{Elapsed time}=4.5+7=11.5\text{ days}.
\]

\[
\text{Flow efficiency}
=\frac{4.5}{11.5}\times100\%
\approx39.1\%.
\]

This metric **is not an individual productivity score**. If actual intervals overlap, person-days cannot be summed into elapsed time. And reducing active time by skipping mandatory verification may make the ratio look better while increasing risk.

### 8.3. Identifying Muda, Mura, and Muri

| Signal | Cause Group to Verify | Related Lean Concept |
| --- | --- | --- |
| Multiple tickets across UI → API → QA → DB | Layer-based splitting creates handoffs; incomplete info transfer. | **Muda: transportation**, potentially adding defects/rework. |
| WIP includes a 15-day unfinished item | Starting too much work and lacking verification conditions. | **Muda: inventory/waiting**; examine true wait levels. |
| PRs pile up on the last day of Sprint | Large batches; testing not shifted left. | **Mura** and waiting. |
| One reviewer handles all DB changes | Concentrated permissions/knowledge, finite capacity. | **Muri** on reviewer, waiting upstream. |
| CI reruns due to flakiness | Unstable environment/tests. | **Muda: defects/overprocessing/waiting**. |
| Waitlist built before needed | No outcome evidence, scope creep. | Risk of **overproduction**. |

Do not assume an activity is waste if it protects data or legal compliance. Lean emphasizes **eliminating unnecessary waiting and rework**, not removing quality.

### 8.4. The Bottleneck Is Systemic, Not Necessarily People

If all three items are waiting on the test DB, ask:

- Does the environment lack capacity or provisioning permissions?
- Is test data created manually or via safe self-service?
- Do tests depend on an unagreed API version?
- Could integration happen earlier with data fixtures and contract tests?
- Did those items need the test DB from the start, yet that was discovered too late?

The solution "hire another tester" **may not help** if the tester still has no environment to run against.

## 9. Quality Analysis and Selecting Which Risks to Address First

### 9.1. Three Categories of Risk in the Case

**Data correctness risks:**

- Duplicate enrollments.
- Exceeding capacity.
- Returning success before the transaction commits.
- Ambiguous state when retrying after timeout.

**Security and privacy risks:**

- Users reading other users' enrollment data.
- Trusting unverified claims.
- Expired or wrong-audience tokens still accepted.
- Sending personal info to a sandbox with improper permissions.

**Flow and release risks:**

- Integration tests unable to run on time.
- A vendor dependency turning into a blocker.
- Schema changes breaking older consumers.
- Lacking monitoring/runbooks when opening to more users.

Risks can **intertwine**. A token flaw causing the system to misidentify a user is a security issue that can lead to enrolling the wrong person and corrupt data.

### 9.2. Example Action-Oriented Risk Table

| Risk | Current Evidence | What to Verify | Priority Action |
| --- | --- | --- | --- |
| Over-capacity under concurrency | Two failed tests. | DB schema/transaction, reproduction scenario; production impact if any. | Triage, prevent broader impact; fix and regression test. |
| Duplicate enrollment records | Three signs needing investigation. | Are they truly active duplicates, root cause, and impact scope? | Reconcile under authorization, fix/restore data safely. |
| Ambiguous status after timeout | 12 tickets on the same topic. | Did server commit? Does UI have a lookup path? | Clarify business logic, design idempotency/status lookup, test. |
| IdP claims changing | Advance notice received. | Does the new contract have breaking changes? Is v1 still supported? | Inventory consumers, contract/security tests, and versioning plan. |
| Staging unusable | Items blocked. | Capacity, permissions, version, test data? | Clear owner, fix bottleneck, and expose impact on DoD. |

**Handling order** is not based solely on ticket count: a serious permission or capacity bug may merit attention before a popular UI enhancement.

### 9.3. Do Not Turn Risk into an Excuse to Delay Everything

Distinguish between:

- **Mandatory conditions** for a feature slice to be considered Done/usable.
- **Known limitations** not affecting the delivered scope, which can go into the backlog with an owner.
- **Unverified hypotheses**, requiring a short spike/test.
- **Ongoing incidents**, requiring immediate response without waiting for regular backlog processes.

If enrollment writing currently risks exceeding capacity, you can temporarily **keep new write capabilities disabled** while still making safe changes that do not activate the feature. However, **self-enrollment** cannot be declared complete if this condition is unmet.

### 9.4. Appropriate Response to Concurrency Findings

One approach:

1. **Reproduce** with an appropriate DB and transaction logic, using isolated test data.
2. Examine DB constraints, isolation, locking, idempotency, and seat-holding mechanisms per design.
3. Determine a solution fitting business rules, rather than blindly adding retries.
4. Run sufficient concurrency tests to verify confirmations never exceed capacity under critical conditions.
5. Add regression tests and observability.
6. If corrupt data already exists, reconcile/restore under authority and user-protection plans.
7. Enable write capability only once required quality conditions are met.

No single line of SQL or single lock type **solves every form of seat contention**. Design must align with the DB, transactions, retry behavior, distributed services, and the actual definition of "active enrollment."

## 10. Clarifying Requirements with Examples, User Stories, and Acceptance Criteria

### 10.1. Isolating Unanswered Business Questions

Before picking a technical solution, clarify:

- Is "enrollment succeeded" **when the request is received** or **when data is committed**?
- If a learner is already enrolled, what should the UI show?
- If seats run out right when the user clicks, what is the result?
- If the network drops after commit, how can the learner **look up the true status**?
- If the same request is resent, what identifies it as a duplicate request?
- If temporary seat holding is needed, for how long and under what limits?
- How do access permissions differ across learners, support, and admins?
- Is email an **additional channel**, a mandatory requirement, or an unconfirmed guess?

These questions should be discussed among the PO, Developers, testing specialists, operations, and decision authorities if contracts/security are involved.

### 10.2. A Value-Focused User Story

> **As** an authenticated and eligible learner, **I want** to self-enroll in a free course with available seats and check the final status, **so that** I know for certain I can participate without asking support staff.

A user story is an **invitation to a conversation**, not a replacement for an entire specification. Key examples should be turned into verifiable acceptance criteria/tests.

### 10.3. Gherkin Examples for Success and Failure Paths

~~~gherkin
Feature: Safe self-enrollment in free courses

  Scenario: Enrolling in a course with available seats
    Given learner A is authenticated and eligible
    And course X is a free course with at least one seat available
    When A submits an enrollment request for course X
    Then the system saves exactly one active enrollment of A for X
    And A receives a confirmation status matching the committed data

  Scenario: Learner resends when already enrolled
    Given learner A already has an active enrollment for course X
    When A resends the enrollment request for X using the defined mechanism
    Then the system does not create a second active enrollment record
    And A can view the enrolled status

  Scenario: Seats run out before confirmation
    Given course X has no seats available for confirmation
    When an eligible learner submits an enrollment request for X
    Then the system does not confirm additional enrollments exceeding capacity
    And returns a clear out-of-seats message

  Scenario: Two learners compete for the last seat
    Given course X has exactly one seat left
    When two eligible learners submit requests concurrently
    Then at most one new enrollment is confirmed
    And the count of active enrollments does not exceed capacity

  Scenario: Response lost after data committed
    Given A's valid request was processed and committed successfully
    And the response was interrupted before reaching the browser
    When A checks status or resends via the designed idempotent mechanism
    Then there is no duplicate active enrollment of A for X
    And A can know their true status

  Scenario: Unauthorized access to another person's status
    Given B does not have permission to view A's private enrollment
    When B requests to read A's enrollment status via API
    Then the system denies access on the server side
    And does not disclose A's private data
~~~

Scenarios **illustrate behavior**. They must be implemented and executed at the appropriate layer; well-written Gherkin alone is not a **PASSing test** against the DB, IdP, or production.

### 10.4. Acceptance Criteria vs. Definition of Done

**Acceptance criteria** clarify what a specific item must satisfy, such as "do not create duplicate enrollments." **Definition of Done** is the quality commitment for the Increment, which may include testing, integration, security, support documentation, or related product conditions.

Do not add up a set of stories with passing acceptance criteria that are **not yet integrated** and call the entire Increment Done. Conversely, a technical change may pass local tests and merge safely while **the user feature is not yet considered complete** if mandatory business conditions remain unmet.

## 11. Missing Information: Planning to Learn Before Planning to Build

### 11.1. Current Data Is Insufficient to Decide Everything

A hasty team might say "the concurrency bug must be the DB" or "just adding email will reduce support tickets." Both are **unverified hypotheses**. Before committing to major changes, gather information proportional to impact.

| Unanswered Question | Why It Matters | How to Gather Valid Evidence |
| --- | --- | --- |
| Are the three suspected duplicate enrollments truly **active** records? | Determines data corruption level and learner impact. | Reconcile logs/DB under authorization; distinguish cancelled/draft/active statuses. |
| Is the last-seat race test reliably reproducible? | Separates business bug from test data/setup issues. | Re-run under controlled conditions, version, and isolated data. |
| How are learners interpreting timeout messages? | Identifies whether the issue is UI, network, or server state. | Consented task observation; classify anonymized tickets. |
| Which token contract does the IdP guarantee in the current version? | Assesses whether integration can safely proceed. | Read confirmed contract and run contract/security tests. |
| Is email a mandatory condition? | Determines scope, timeline, and notification risks. | PO checks with decision authorities, verifies policies/contracts. |
| Is staging blocked due to capacity, permissions, or configuration? | Chooses between self-service, scaling capacity, or fixing the pipeline. | Environment provisioning logs, incidents, permission checks, and wait schedules. |
| Are PRs waiting long due to size, reviewers, or CI? | Avoids picking the wrong fix. | PR history with ready/review/CI timestamps. |
| Why did the remaining attempts out of 148/200 not complete? | Identifies outcomes and target groups to improve. | Classify errors, intentional drop-offs, missing measurement data. |

### 11.2. Distinguishing Questions Needed Immediately vs. Answered Gradually

The team can use three buckets:

- **Needed immediately to protect users:** Is corrupt data or data leakage actively happening? Should feature expansion pause? Who has incident authority?
- **Needed before selecting PBIs / reaching Done:** required behavior, IdP contract, test environment, DoD conditions.
- **Learnable through small cycles:** whether users genuinely need a waitlist, clearest notification wording, value of email versus status lookup page.

Do not use regular product experiments to **learn by intentionally putting user data at unacceptable risk**. Mandatory controls must come first or run concurrently in a safe environment.

### 11.3. Timeboxing Exploration Activities

A short investigation (spike/discovery) might have the goal:

> "Verify conditions under which duplicate enrollments occur, outline a capacity-protection mechanism, and demonstrate a testable fix direction on a suitable DB."

The output **does not have to be a usable Increment**. It may be a reproduction test, conclusion on a hypothesis, technical ADR, and forecast updates. Record **what was learned**, rather than calling "researched for 3 days" user value delivered.

### 11.4. A Good Assumption Must Be Falsifiable

Hypothesis: "Many status-inquiry tickets happen because the frontend defaults to reporting failure after a timeout."

To verify:

1. Confirm whether the server request may have committed even if the client lost the response.
2. Check what message the UI actually returns and test network-loss scenarios.
3. Check whether support tickets correlate with unknown statuses.
4. Test a safe status-lookup mechanism on the integrated build.
5. If the UI does not misreport yet tickets remain high, investigate other causes like account access, permissions, or status naming.

A hypothesis must be **capable of being wrong**. "We definitely need to redesign the entire screen" is not a concrete enough hypothesis.

## 12. Determining Adaptation Needs with an Impact and Urgency Matrix

### 12.1. Do Not Assign Scores by Intuition and Treat Them as Fact

To discuss priorities, consider:

- **Value or harm to users** if no action is taken.
- **Risk severity** regarding data, security, and correctness.
- **Confidence level of evidence**.
- **Time sensitivity** and external dependencies.
- **Cost/effort and sliceability**.
- **Ability to learn more with a small experiment**.
- **Impact on the Product Goal or Sprint Goal**.

Qualitative ratings (**high/medium/low**) can help before sufficient data exists. Do not invent arbitrary weights and declare the result "objective," especially for severe data risks.

### 12.2. Illustrative Decision Table

| Issue / Proposal | Value / Consequence | Current Certainty | Priority Direction |
| --- | --- | --- | --- |
| Risk of exceeding capacity | High quality impact; possibly active. | Failing tests exist; cause unclear. | **Triage and safeguard immediately**; verify/fix before expanding. |
| Risk of duplicate records | Data and experience errors; scope needs assessment. | Signals require investigation. | **Investigate with priority**; fix data under authority and regression test. |
| Learners unaware of outcome after timeout | Direct user value; increases support load. | Tickets show signal; mechanism unclear. | Clarify/verify early; include in reliable slice. |
| IdP changing claims in the future | Could break integration and permissions. | Notice received; breaking change unclear. | Analyze contract, add tests/owner; do not panic-rewrite everything now. |
| Long staging waits | Blocks DoD evidence and increases cycle time. | Blocked items exist; cause unknown. | Investigate bottleneck, reduce dependency, make forecast transparent. |
| Confirmation email | Could improve experience; adds dependency. | Unclear if mandatory and relative value. | Clarify scope; consider in backlog after core flow. |
| Waitlist | Potential value, but new business logic. | No demand/rule research yet. | Discovery/refinement before committing to implementation. |
| Keep broad launch milestone for all | Business value, but increases risk. | Integration evidence unmet. | Base release decision on DoD and safety; may be No-go. |

**This ordering is a suggestion for the case**, not a standard prioritization algorithm for all organizations. When a real data hazard is active, **incident response** can bypass normal PBI ordering.

### 12.3. Do Not Count "How Many People Asked" as the Sole Metric

An executive wants email, while three tickets report duplicate data. **A data integrity bug** may take priority over repeated requests for UI changes. Conversely, if data is already safe and learners strongly need notifications under verified obligations, email can become important.

Focus on **consequences, value, and mandatory conditions**, not merely vote counts or the requester's seniority.

### 12.4. Using Cost of Delay / WSJF When Data Is Suitable

A team can apply **Cost of Delay (CoD)** thinking: what harm or lost opportunity happens over time by delaying an outcome? **WSJF** is often expressed as a relative ratio:

\[
\text{WSJF}\approx
\frac{\text{Relative Cost of Delay}}{\text{Relative Job Size}}.
\]

Here CoD can be estimated from components like business value, time criticality, and risk reduction/opportunity enablement, depending on organizational practice. This is a **conversation aid**, not an exact monetary measurement or substitute for quality controls.

**Purely hypothetical example**, after mandatory data risks are addressed:

| PBI | Relative CoD | Relative Size | Illustrative WSJF Ratio |
| --- | ---: | ---: | ---: |
| Add safe status lookup path | 12 | 3 | 4.0 |
| Improve internal dashboard | 5 | 5 | 1.0 |
| Optional notification email | 6 | 3 | 2.0 |

Based on these **hypothetical numbers**, the status lookup path has the highest ratio. However, do not use this table to argue **skipping the concurrency bug fix**, because that bug is not an optional feature weighed by arbitrary CoD scores. Data protection is a guardrail before delivering write capabilities.

### 12.5. When Data Is Insufficient, Use Small Experiments

If it is unclear whether email will reduce support tickets:

1. Verify whether email is mandatory.
2. Observe why "am I enrolled?" questions occur.
3. Try improving UI and the status lookup path if that fits the cause.
4. Measure outcomes and tickets under consistent definitions.
5. Then weigh email against remaining unmet value and notification risks.

This can **avoid overproduction**, reduce vendor dependencies, and keep focus on the Product Goal.

## 13. Splitting Work into Value Slices and Protecting Done Conditions

### 13.1. Why Layer-Based Splitting Derails Plans

A plan structured like:

~~~text
Story A: Complete enrollment UI
Story B: Complete entire REST API
Story C: Complete schema and stored procedures
Story D: QA tests everything at end of Sprint
Story E: Integrate and deploy once all teams finish
~~~

can produce local "Done" states with no usable **product increment**. When two layers interpret "full" differently, defects surface only at D/E. The system suffers from heavy **handoffs and rework**.

### 13.2. Vertical Slices — Where Engineering and Value Meet

PBIs can be organized as follows, depending on actual requirements:

| Slice | Value / Observability | Non-Negotiable Safety Conditions |
| --- | --- | --- |
| **A. View info and seat counts per rules** | Learners can pick a suitable course. | Display permissions and data accuracy at defined level. |
| **B. Free course enrollment** | Eligible learners self-enroll. | Authn, authz, no duplicates, no over-capacity, integration tests. |
| **C. Verify status after timeout** | Learners do not have to guess success/failure. | Status sourced from true data, idempotency, access control. |
| **D. Supplementary email notification** | Additional confirmation channel if valuable. | Right recipient, duplicate/failure handling, privacy and obligations. |
| **E. Waitlist** | Supports demand when full, if validated. | Priority rules, holding, cancellation, notifications, unambiguous status. |

**Important note:** Slice B must not be released as **complete enrollment** if concurrency and data bugs remain unprotected. The table shows **independently verifiable outcomes once standards are met**, not permission to ship a feature missing basic safeguards.

### 13.3. Safe Technical Steps Can Preceded Feature Activation

~~~mermaid
flowchart LR
    A["Contract + behavioral tests"] --> B["Compatible schema changes"]
    B --> C["Write API + transaction controls"]
    C --> D["UI and status lookup"]
    D --> E["Integration, security, concurrency"]
    E --> F{"Meets DoD?"}
    F -- "Not yet" --> G["Fix / re-verify"]
    G --> E
    F -- "Yes" --> H["Usable Increment"]
~~~

The team can merge small changes to mainline **if they do not break active behavior and are safely controlled**. That yields early technical feedback. However, **a disabled feature flag does not turn an unverified feature into a usable Increment**, and feature flags do not replace server-side authn/authz.

### 13.4. Split by Behavior, Not Fake Splitting to Inflate Counts

A slice may be small in functionality, yet must have:

- A clear user and purpose.
- Verifiable results.
- Necessary controls proportional to risk.
- Integration and observability paths.
- No reliance on promising "we'll fix that data bug later" if the capability is actually live.

Splitting a requirement into 20 "rename variable" tickets to boost throughput improves neither **value nor predictability**.

## 14. Comparing Three Right–Wrong Adaptation Directions in the Same Situation

### 14.1. Option 1: Stick to the Original Plan

One possible reaction:

> "All tasks were assigned at the start of the Sprint—just finish UI, API, email, then test at the end; the release date doesn't change."

**Risks:**

- Concurrency/permission bugs discovered late.
- WIP continues rising.
- Nobody addresses the staging dependency.
- Email work diverts capacity from core value.
- Holding the forecast date at all costs easily leads to false Done reporting or passing risks onto users.

This option is reasonable only if the plan **still aligns with evidence and DoD**, which is currently unestablished. "Steadfastness" does not mean ignoring new evidence.

### 14.2. Option 2: Switch the Entire Framework Immediately

Another reaction:

> "Scrum isn't working—drop Sprints tomorrow, build a 12-column Kanban board, buy a new tool, and require 4 updates/day."

**Risks:**

- Changes labels without fixing data bugs.
- Adds overhead/reporting and context switching.
- Fails to clarify Product Goal, API contracts, or test conditions.
- Lacks a baseline to tell whether the new tool/process helps.

Changing frameworks **can make sense in an appropriate context**, but is not an automatic remedy for an unanalyzed technical or queuing issue.

### 14.3. Option 3: Evidence-Based Adaptation at the Right Layers

A better course of action for the case:

1. **Triage data and permission defects**; stop expanding exposure if needed.
2. **Clarify user stories and Gherkin** for enrollment, full capacity, retries, and status.
3. **Select safe value slices**, separating unmandatory new capabilities.
4. **Review Sprint Goal/Product Backlog** per value goals and Scrum authorities.
5. **Limit WIP and integrate early**, clearing environment/contract blockers.
6. **Run real tests** across DB, IdP, and user journeys before declaring Done.
7. **Measure flow and outcomes**, updating forecasts/decision logs for stakeholders.
8. **Run small improvement experiments** on recurring issues, inspect results, and adjust.

This is not a checklist that must **all** happen in one day; prioritize safety and current capacity while communicating transparently.

### 14.4. Options and Trade-Offs Matrix

| Option | Potential Benefit | Cost / Risk | Condition to Choose |
| --- | --- | --- | --- |
| **Clarify contracts + acceptance examples** | Reduces misunderstanding, enables early testing. | Requires right decision-makers; discussion time. | UI–API mismatch is a source of rework. |
| **Reduce WIP, prioritize finishing** | Cuts context switching, exposes bottlenecks. | Requires changing pull behavior; perceived "busyness" may drop. | Many stale/blocked items and queues exist. |
| **Add unit tests alone** | Protects some local logic. | Does not prove concurrency/DB/IdP behavior. | Supplements risk-based testing; does not replace integration. |
| **Fix transactions + concurrency verification** | Protects core data. | Requires engineering, DB, and suitable test effort. | Evidence/symptoms of data risk exist. |
| **Separate email / waitlist** | Focuses goal, reduces dependencies. | Must clarify obligations and communicate. | Not mandatory for core slice. |
| **Self-service staging with guardrails** | Reduces repeated environment waits. | Platform, permission, and operational costs. | Environment wait is a recurring bottleneck without a simpler fix. |
| **Open to all learners immediately** | Captures full feedback/value if truly ready. | High user and data impact. | **Valid only once mandatory controls/release criteria pass**. |

A good decision addresses a **verified problem**, has measurable impact, and preserves guardrails.

## 15. If Using Scrum: How to Adjust Sprint Goal and Sprint Backlog

### 15.1. Right Roles, Right Authorities

Per the Scrum Guide 2020:

- **Product Owner** is accountable for maximizing product value and managing the Product Backlog.
- **Developers** create and adapt the Sprint Backlog, build an Increment meeting DoD, and uphold professional quality.
- **Scrum Master** supports Scrum effectiveness, helps remove impediments, and fosters improvement.

The team must not hand technical, scope, and contract decisions over to a "Scrum Project Manager" outside Scrum accountabilities.

### 15.2. Sprint Goal Before and After Clarification

**Weak wording:**

> "Finish all Web, API, DB, email, and reporting tickets by Friday."

**Value-oriented wording:**

> "Eligible learners can self-enroll in free courses with available seats, and receive and self-verify accurate status on an integrated Increment."

After concurrency tests fail, the Sprint Goal **does not need to change just because an impediment arose** if the team still has a safe path to achieve it. Developers can **adapt the Sprint Backlog**: focus on fixing the transaction bug, clearing the environment blocker, negotiating optional scope with the PO, and ensuring DoD.

If the goal becomes **unachievable** due to new evidence/constraints, be **transparent**. In Scrum, only **the Product Owner has authority to cancel a Sprint** if the Sprint Goal becomes obsolete; do not use "cancel Sprint" as a default reaction to a solvable blocker.

### 15.3. When to Negotiate Scope Within a Sprint

For example, email is proposed mid-Sprint:

1. Determine whether it is a **new request** or a previously missed mandatory condition.
2. Assess impact on the Sprint Goal and DoD.
3. **Developers and the Product Owner collaborate to clarify/negotiate Sprint Backlog scope** as more is learned.
4. If email is optional and endangers the core goal, keep it in the Product Backlog rather than sneaking it in.
5. If email is mandatory due to regulation/contract, adjust plans and forecasts under authority; do not lower standards.

Adapting the Sprint Backlog **does not mean changing the Sprint Goal daily to justify whatever got done**. The Sprint Goal is the commitment of purpose; how to reach it can adapt within quality and context bounds.

### 15.4. Daily Scrum Focused on Inspection and Adaptation

Instead of each person reporting "how much I coded yesterday" to a superior, Developers can ask:

- Is progress toward the Sprint Goal still realistic?
- Which PBIs are waiting for mandatory verification?
- Who can help clear the DB/staging blocker right now?
- Should we stop pulling new work to fix the data bug together?
- Did any assumption change that makes the current approach unsuitable?

The Daily Scrum is a **15-minute event for Developers** to inspect progress toward the Sprint Goal and adapt the Sprint Backlog; detailed cross-team coordination can continue **after** the meeting without forcing every vendor into Daily Scrum.

### 15.5. Sprint Review and Sprint Retrospective Ask Different Questions

| Event | Lessons from the Case |
| --- | --- |
| **Sprint Review** | Which Increment is integrated, usable, and meets DoD? What feedback do learners/stakeholders give? How should the Product Backlog adapt? |
| **Sprint Retrospective** | Why was integration late? Did WIP/handoffs/CI/flaky tests cause waits? What small improvement with owner and metrics should we try? |

Review is not just a task status presentation, and Retro is not for blaming "slow QA." Both must stick to **evidence** and aim for better value delivery.

## 16. If Using Kanban: Managing Work in Progress and Bottlenecks

### 16.1. Make the Definition of Workflow Transparent

To know what to adjust, the team can define:

- **Item types:** feature PBI, defect, operational request, or incident.
- **Started:** when work is actually pulled into processing.
- **Finished:** when published Finished/Done conditions are met.
- **States:** Ready, Developing, Review, Integrated Verify, Done.
- **Blocked policy:** when to flag, who updates, how to unblock, when to escalate.
- **WIP limits:** appropriate limits per zone, with exception rules.
- **Service Level Expectation (SLE):** probabilistic expectation for completion time based on appropriate data.

Avoid "Done = code written" when the goal is a **usable Increment**. If you need to track coding separately, use an intermediate state like **Code Complete**, keeping the main item in progress until conditions are met.

### 16.2. Example Flow Board

~~~mermaid
flowchart LR
    A["Ready"] --> B["Developing"]
    B --> C["Review / CI"]
    C --> D["Integrated Verify"]
    D --> E["Done / usable"]
    D -. "Rework" .-> B
    C -. "Contract mismatch" .-> B
    D -. "Blocked: staging / IdP" .-> D
~~~

An item **waiting on staging** is still WIP in the workflow if it has Started and not yet Finished. Do not move it to an "external" board to hide wait time or make median cycle time look artificially good.

### 16.3. Limiting WIP to Prioritize Finishing

Suppose the team tests a policy of **WIP across Development + Verify capped at 4 Standard PBIs**. This is an **experimental figure**, not a universal Kanban limit.

When the zone is full:

1. Check the oldest unfinished items, especially those risking the Sprint Goal.
2. Assist with reviews, testing, pairing, integration fixes, or unblocking.
3. Avoid starting more PBIs just to keep everyone "busy."
4. Maintain clear rules for urgent work/incidents so WIP limits never block safe response.
5. Watch whether the bottleneck shifts from Verify to API/Platform.
6. Evaluate effectiveness via cycle time, work item age, throughput, and quality.

WIP limits are used to **change collaboration and expose bottlenecks**, not as an individual disciplinary KPI.

### 16.4. Read In-Progress Work, Not Just Completed Work

From the case data:

- 9 Finished PBIs have a median cycle time of 9 days.
- 5 unfinished PBIs have ages of 3, 7, 10, 11, and 15 days.

**Safe conclusion:** at least one item is quite old relative to recent Finished items; investigate why, its impact, and how to unblock it. You cannot immediately conclude **all PBIs will take 15 days** or that WIP is too high without knowing historical distributions, item types, and Started/Finished policies.

### 16.5. What Can a Flow Review Ask?

| Question | Evidence Needed |
| --- | --- |
| Why is the 15-day item unfinished? | State history, blocker owner, version, and needed milestone. |
| Which step is accumulating items? | WIP/cumulative flow, queue time per step. |
| Is the team pushing more work into a congested spot? | Pull policies, arrival/departure rates, wait time. |
| Are WIP limits helping finish faster? | Cycle time and work item age across periods with same definition. |
| Is quality being pushed onto support? | Post-release defects, incidents, rework, outcomes. |

SLE helps gauge the risk of an item exceeding expectations; it is **not a rigid SLA** and never permits skipping tests when an item nears the age threshold.

## 17. Applying XP/CI to Turn Technical Risks into Early Feedback

### 17.1. Choose Tests Based on Failure Mechanisms, Not Just Test Count

In the case, techniques may include:

| Risk | Appropriate Verification | Test Limitations |
| --- | --- | --- |
| No duplicate enrollment rule | Unit/service tests + data constraints + integration tests. | Unit tests do not guarantee concurrent seat contention safety. |
| Two learners compete for last seat | Concurrency/integration tests on suitable DB. | One passing run does not prove all execution schedules are safe. |
| Invalid token or claims | Authn/authz tests + IdP contract tests. | Mocks may differ from the real provider. |
| Timeout after commit | Failure mode, idempotency, and true status lookup tests. | Do not assume the client receives the response. |
| API field/error code changes | Consumer/provider contract tests. | A valid contract can still be business-wrong. |
| Deploying new version | Smoke/integration tests, logs/metrics, and rollback plan. | Code rollback does not automatically undo written data. |

A **test strategy** must serve the quality of delivered behavior, not a race for test case quantity.

### 17.2. TDD and Refactoring on Small Behaviors

A reference TDD cycle:

1. **Red:** write a test for a learner resending an enrollment when an active record already exists.
2. **Green:** implement just enough business logic to pass the test.
3. **Refactor:** clarify code/idempotency handling while keeping tests green.
4. **Integrate:** run against a real DB and necessary conditions; add contention tests.

Never assume **TDD alone makes concurrency safe**. Concurrency bugs may require database constraints, transaction isolation, locking, conditional updates, or other designs depending on the system.

### 17.3. Frequent Integration, Small Changes

The team can:

- Merge small, compatible, safe changes.
- Write contract tests before UI and API drift apart.
- Create authorized test data and reproducible environments.
- Run unit, static analysis, contract, and integration checks at an appropriate cadence.
- Monitor pipeline health; do not leave the main branch red for long.
- Clearly mark tests not run due to missing provider/staging—never call them PASS.

**A green pipeline** confirms only what it **actually executed and verified**. If concurrency tests on a real DB are skipped, there is no evidence covering that risk.

### 17.4. Feature Flags and Integrating Before Exposing to Users

Sometimes new code needs to merge before the UI is exposed. Feature flags decouple **deploy** from **release**, but require:

- Flag owner, scope, and removal plan.
- Authn/authz independent of the flag.
- Tests for critical enabled/disabled states.
- Compatible schema and data change handling.
- Recovery plan when side effects have occurred.

Do not assume "flag is off" means the whole feature **is an Increment Done** if it has not yet met quality/usability standards for its scope.

### 17.5. Post-Release Observability Does Not Replace Pre-Release Quality

Post-release metrics may include:

- Request failure rates by classified reason code.
- Count of requests with unknown status after timeout.
- Verified capacity inconsistencies or duplicate records.
- Token errors and abnormal permission denials.
- API latency affecting learners.
- Self-completion journey rates and support tickets.

Observability reveals issues missed in testing, but **does not justify shipping severe data bugs to users to "gather feedback."**

## 18. Dependency Analysis and Coordinating Multiple Teams or Vendors

### 18.1. Dependency Map for the Current Slice

~~~mermaid
flowchart TD
    Goal["Accurate free course self-enrollment"] --> Web["Web + user journey"]
    Goal --> Enroll["Enrollment API / DB"]
    Goal --> Verify["Cross-component verification"]
    Web -. "Response / error contract" .-> Enroll
    Enroll -. "Auth and claims" .-> IdP["Identity Provider"]
    Verify -. "Test DB / environment" .-> Platform["Platform"]
    Verify -. "Valid contract version" .-> IdP
~~~

Edges represent **prerequisites or communication interfaces**, not proof that everything is currently a blocker. Ask clearly **who needs what, who can provide it, when it is needed by, verification criteria, and wait-reduction options**.

### 18.2. Concise Dependency Register

| ID | Dependency | Current Status / Evidence | Adaptive Action |
| --- | --- | --- | --- |
| **D-01** | Web needs status and errors from Enrollment. | Mismatch found in testing. | Agree on examples, contract tests, and change owner. |
| **D-02** | Enrollment needs claims/permissions from IdP. | Current contract in use; vendor announced planned change. | Check supported versions, inventory consumers, run compatibility/security tests. |
| **D-03** | Verify needs usable DB/staging environment. | Three items flagged blocked; cause unverified. | Platform/Developers investigate together, self-service templates or valid provisioning schedule. |
| **D-04** | Release needs DoD evidence and suitable runbook. | No passing concurrency evidence yet. | Do not expand write behavior until standards are met. |

Each record should name a **tracking owner, need-by milestone, and exit criteria**, not just a team name to shift blame.

### 18.3. Vendor Cadence Differs from Scrum Team Cadence

The IdP changes claims on its own schedule. The team does not need to force the IdP into two-week Sprints. Instead:

- Verify **currently supported API/claims** and actual deprecation dates if any.
- Jointly lock contract examples and permission scenarios.
- Build **contract tests** and integration tests against the real provider version.
- Use adapters/compatibility layers when technically justified.
- Announce consumer-breaking changes early.
- Prepare rollback/forward-fix and support plans per contract.
- If the new version is unnecessary for the current goal and the old version remains safe, split the version upgrade into a later item based on facts.

Do not use an unsupported version or skip token verification simply to cut blocked time.

### 18.4. When Multiple Scrum Teams Share One Product

Per the Scrum Guide 2020, multiple Scrum Teams working on **one product** share **one Product Goal, one Product Backlog, one Product Owner, and one Definition of Done**. This differs from an IdP, which is an **independent SaaS product** serving many customers with its own backlog and goals.

If Web, Enrollment, and a Platform group all contribute to one product, do not assume each group can declare Done separately and staple reports together. Focus on an **integrated Increment**, shared standards, and professional accountability.

### 18.5. Escalating Impediments to the Right Authority

An escalation message could read:

> "The self-enrollment slice cannot meet DoD because the two-learners-competing-for-last-seat scenario has not been stably verified on the integrated DB. Existing tests failed twice; root cause still requires investigation. We need an isolated test environment and a support contact with configuration permissions before the next verification run. Our plan is to use the approved staging template and mock data, keeping the feature closed to users until mandatory tests pass."

This message provides clearer **evidence, conditions, impact, options, and authority** than "Platform team is delaying us."

## 19. Release Decisions: Adaptation Does Not Mean Lowering Standards

### 19.1. Three States to Distinguish

| State | What Can Be Done? | What Cannot Be Claimed? |
| --- | --- | --- |
| **Local code written** | Review, refactor, test, merge safely within appropriate scope. | "Users have received value" before integration. |
| **Increment meets Definition of Done** | Ready in terms of defined product quality; inspectable at Sprint Review. | "Released to everyone" if not yet released. |
| **Released / exposed for use** | Users can perform the behavior; monitor and support. | "Outcome improved" without real data. |

In Scrum, an Increment is born the moment a Product Backlog Item meets DoD; **an Increment may be delivered to stakeholders prior to the end of the Sprint**, and Sprint Review is not a mandatory release gate. However, actual release must still comply with applicable operational, permission, and safety conditions.

### 19.2. Example Go/No-Go Questions

Before opening broadly to all learners, authorized decision-makers must know:

1. Are there unresolved capacity or duplicate-data scenarios?
2. Have concurrency, idempotency, authorization, and end-to-end tests passed?
3. Is IdP/claims configuration verified on the target version?
4. Do staging and production differ in ways that affect verification?
5. Are monitoring, alerts, runbooks, and incident paths in place?
6. If rollout fails, is there a way to halt/recover without corrupting data?
7. What scope is actually open, and what limits are communicated to users/support?
8. Who holds release authority and accepts remaining risk per policy?

A "go/no-go" meeting does not replace **test evidence**. Decision-makers rule on evidence; do not declare success just because teams signed off on a slide.

### 19.3. Do Not Confuse Code Rollback with Data Repair

If invalid enrollments were already written:

- Reverting code to an earlier version does not delete bad records.
- Sent emails cannot be unsent.
- A course wrongly marked full can affect other learners.
- Data remediation requires **authorization, auditing, reconciliation, and an appropriate communication plan**.

Release/recovery plans must account for **data and side effects**, not merely switching an image tag in CI/CD.

### 19.4. What Productive Work Can Happen When Standards Are Unmet?

A **No-go** decision for unsafe enrollment writes does not mean the team stops working:

- Finish investigating and fixing defects.
- Build regression tests and verification environments.
- Refine the Product Backlog and upcoming slices.
- Improve support docs, monitoring, and contracts.
- Deliver another value slice that is **truly independent and meets DoD**, if one exists.
- Update forecasts and review criteria with stakeholders.

Do not "work around" this by opening the write path to a pilot user group if mandatory controls remain unmet; even a small group of real users can suffer data corruption or privacy breaches.

## 20. Choosing Metrics to See If Adaptation Is Working

### 20.1. Three Layers of Questions

**Value and outcomes:**

- Are learners completing self-enrollment and knowing true status better?
- Are ambiguous support tickets declining against an appropriate denominator?
- Is there any increase in data or permission incidents?

**Flow and delivery capability:**

- How long do PBIs take from Started to Done?
- How old are unfinished items?
- How long do items wait on staging, contracts, or reviews?
- Are WIP and throughput changing sustainably?

**Reliability and system protection:**

- Have critical tests actually run on an integrated system?
- Is there rework from contract mismatches or post-release bugs?
- Are CI/mainline and test environments more stable?
- Are support/on-call loads or overtime increasing?

Measuring only **coding speed** lets a team ship data bugs quickly. Measuring only **user outcomes** can overlook Developer overload building long-term costs. Enough metrics are needed to see **value, flow, and guardrails together**.

### 20.2. Compact Metric Set for the Case

| Metric | Illustrative Definition | Role |
| --- | --- | --- |
| **Enrollment attempt completion rate** | Started attempts reaching a verified final status / valid started attempts per event definition. | User outcome; separate confirmed vs. full. |
| **Status-inquiry tickets** | Tickets classified as "unclear if enrollment succeeded?" over a defined cohort/period. | Experience and support signal; not automatically % of affected users. |
| **Data-integrity incidents** | Verified duplicate active records / over-capacity incidents by severity. | **Critical guardrail**. |
| **Unauthorized access incidents** | Verified unauthorized access events. | **Security guardrail**. |
| **Cycle time** | Time from Started → Finished for Done PBIs under same DoW. | Measures flow completion. |
| **Work item age** | Time from Started to present for unfinished PBIs. | Detects stuck items. |
| **WIP** | PBIs Started but not yet Finished at measurement point. | Reflects in-progress load. |
| **Throughput** | PBIs Finished per period by work type. | Completion pace; does not replace value. |
| **Blocked time** | Duration unable to progress per blocker rules. | Locates queues and dependencies. |
| **Integration feedback time** | Time from change/merge to required integration verification result. | Checks whether technical feedback arrives earlier. |
| **Rework from contract mismatch** | Rework loops verified to stem from misaligned contracts. | Evaluates contract-first effectiveness. |
| **Team sustainability** | Overload indicators, on-call hours, context switching, team feedback. | Prevents optimizing speed by shifting cost onto people. |

**Never use a metric as an individual KPI.** Story points/velocity, if used, are context-specific planning tools—not measures for ranking Developers or comparing teams doing different kinds of work.

### 20.3. Combining Cycle Time and Work Item Age

A common mistake is looking only at **9 Finished PBIs, median cycle time 9 days** and declaring flow stable—while a **15-day** WIP item remains unfinished.

Useful analysis:

1. What type of item is the 15-day one? Is it larger than the Finished PBIs?
2. Why is it not Done? Blocker, technical issue, requirement change, or forgotten?
3. Does it impact the Product Goal, Sprint Goal, or current obligations?
4. Can we help finish it within current WIP instead of opening a new item?
5. If DoW/DoD changed, is historical data still comparable?

Normally you need the **cycle time distribution**, not just the median, and to inspect in-progress item statuses/ages to avoid "completed-only" survivorship bias.

### 20.4. A Flow Calculation Example and Little's Law Conditions

If a relatively stable workflow has:

- Average WIP: **6 PBIs**.
- Average throughput: **3 PBIs/week**.
- Consistent Started/Finished boundaries and item types.

Under Little's Law in appropriate conditions:

\[
\overline{\text{WIP}}\approx
\text{Throughput rate}\times\overline{\text{Cycle time}}.
\]

Average time in the system can be approximated as:

\[
\overline{\text{Cycle time}}\approx
\frac{6\text{ PBIs}}{3\text{ PBIs/week}}=2\text{ weeks}.
\]

This **is not a commitment** that every PBI will finish in two weeks, and may not hold for a four-week sample full of blockers/incidents. It requires stability, balanced arrival–departure flow, consistent scope, and clean data.

### 20.5. Do Not Confuse Low Reported Bugs with Proven Safety

If an observation window records zero unauthorized access bugs, there are at least three possibilities:

- The system truly protects permissions well.
- Tests/monitoring are missing, so bugs go undetected.
- Usage volume/observation sample is too small to surface them.

Thus **guardrails are not just low incident counts**, but also **test evidence and mandatory controls**. Never expose unsafe features just to gather more production data.

## 21. PDCA/PDSA Adaptation Plan

### 21.1. Observe Problem → Hypothesis → Experiment → Learn

~~~mermaid
flowchart LR
    A["Observation / evidence"] --> B["Problem definition"]
    B --> C["Mechanism hypothesis"]
    C --> D["Small improvement trial, with guardrails"]
    D --> E["Measure outcome + flow + quality"]
    E --> F{"Results support?"}
    F -- "Yes, sufficient evidence" --> G["Standardize and keep monitoring"]
    F -- "Unclear / no" --> H["Adjust or reject hypothesis"]
    H --> B
    G --> A
~~~

**PDCA** is Plan–Do–Check–Act; **PDSA** is Plan–Do–Study–Act. Both emphasize improvement based on **real observation and adjustment**, without requiring every experiment to succeed.

### 21.2. Experiment 1: Reducing UI–API Contract Mismatches

**Illustrative problem statement:**

> In several enrollment PBIs, error/full-capacity statuses were agreed upon only after both sides coded, creating rework loops and stretching Verify time. The exact team-wide rate is unknown because it was not fully measured.

**Hypothesis:**

> If PO, Developers, and testers align on acceptance/contract examples before starting enrollment PBIs and run contract tests early, rework loops from mismatches will decrease because differing expectations are caught before code is finalized.

**Trial scope:** two to four comparable PBIs when conditions allow, not applied indiscriminately to every item.

**Primary metric:** rework loops caused by contract mismatches per comparable PBI, or Verify blocked time due to contract bugs.

**Guardrails:** DoD unchanged; no increase in post-integration defects; no bloated meetings overloading participants.

**Confounders:** differing complexity, team members, environments, vendor versions, and test data availability.

### 21.3. Experiment 2: Reducing WIP to Prioritize Finishing

**Problem:** five in-progress PBIs including a 15-day item; the team often starts new work when Verify is blocked.

**Hypothesis:**

> If the team applies a suitable WIP limit and dedicates capacity to helping items in Verify, the work item age of stale items and review/integration wait times will fall because fewer parallel items are opened and bottlenecks receive support.

**Trial scope:** an observation cycle long enough to gather data, with an exception policy for incidents.

**Metrics:** work item age over time, WIP, and cycle time distribution for comparable PBIs.

**Guardrails:** no drop in quality, no increase in Developer overtime, no rise in incidents, no hiding blocked items off the board.

**No guarantee:** a WIP limit **does not build a staging environment**. If the bottleneck is infrastructure permissions and capacity, address that cause in parallel.

### 21.4. Experiment 3: Verifying Status Improvements After Timeout

**Product hypothesis:**

> If learners have a path to look up true enrollment status and messages distinguish "result not yet determined" from "failed," support inquiries about ambiguous results will drop because users can self-verify without staff.

**Mandatory conditions:** the server must handle idempotency, enforce permissions, and keep data accurate; do not just reword UI text while the backend still returns wrong results.

**Outcomes:** ratio of enrollment attempts with a verified final status, tickets using consistent denominators/definitions, user feedback.

**Guardrails:** no increase in duplicate/over-capacity enrollments, no data leaks, no false success messages.

**How to test:** verify technically on an integrated build first; if passed, trial within authorized usage scope and monitor accordingly. Never use real users to test an unsafe write path.

### 21.5. Post-Experiment Decisions

| Observation | Appropriate Action |
| --- | --- |
| Primary metric improves, guardrails hold, data trustworthy | Standardize the change appropriately and keep monitoring. |
| Metric improves but data/privacy defects rise | Prioritize risk handling; halt or adjust experiment under authority. |
| No improvement; data points to another bottleneck | Revise hypothesis; e.g., shift focus from review to staging capacity. |
| Too little data or measurement boundaries changed | Do not claim success; extend or refine observation. |
| Locally good metrics while support is overloaded | Re-examine whole-system impact; avoid local optimization. |

An improvement mindset is **continuous learning**, not guaranteeing every experiment hits a pre-selected percentage drop.

## 22. Six New Developments: Practicing Adaptation in Flight

### 22.1. Scenario A — A Stakeholder Demands Turning the Feature On Tomorrow

**New info:** business wants enrollment opened to all learners to support a campaign. However, last-seat race tests still do not pass reliably.

**Decision questions:**

1. Is there DoD and data-safety evidence yet?
2. Have release/risk authorities been given the true status?
3. Is another independent, Done value slice available to ship?
4. How should milestones, scope, or communications be kept or changed?

**Suggested response:** do not enable write capabilities that fail mandatory conditions. Triage the defect, verify data recovery capability, clarify forecasts, and offer options: release an independent Done slice if available; keep dates for risk-free activities; or adjust campaign plans.

**Invalid:** relabeling a failing test as a "known issue" and marking the Increment Done just to hit a date.

### 22.2. Scenario B — IdP Vendor Announces a Breaking Change in Two Weeks

**New info:** the learner claim used by the API will be renamed in the new version. Unclear how long the old version remains supported.

**Questions:**

1. Is there an official contract/notice and effective date?
2. Which consumers/versions are affected?
3. Can both contracts be supported temporarily and safely?
4. Is there a mandatory security risk requiring urgent change?
5. Does the current slice truly depend on the new capability?

**Suggested response:** analyze the contract, add compatibility/security tests, coordinate with the vendor and authorities; do not automatically delay every PBI if the current version remains safe. Conversely, if the old version is losing support or has a critical vulnerability, do not keep it just to meet the Sprint Goal.

### 22.3. Scenario C — Support Reports Fewer Tickets, Yet User Drop-Off Increases

**New info:** after a UI change, status-inquiry tickets dropped, but analytics show mid-flow abandonment rose. Cause unknown.

**Questions:**

- Are tickets down because the problem is solved, or because users **cannot find how to contact support**?
- Is abandonment measured with the same boundaries and user cohort?
- Did seasonality, network speeds, course policies, or other features change?
- Can consented user sessions be observed?

**Suggested response:** do not declare success just because tickets dropped. Check the funnel, completion/verified status, business errors, and feedback; run hypothesis-driven improvements while protecting permissions and privacy.

### 22.4. Scenario D — Staging Stabilizes, Yet PRs Still Pile Up at Sprint End

**New info:** the test environment no longer fails, yet PBIs still wait days because teams push code on the final day.

**Questions:**

1. Does the "staging is the single main cause" hypothesis still hold?
2. Are batch sizes, WIP, and ticket slicing causing buildup?
3. Can contract/CI checks run earlier?
4. Do ownership boundaries or working agreements need adjustment?

**Suggested response:** review an updated VSM; try vertical slicing, small PRs, pull policies, and swarming on unfinished items instead of reflexively buying more staging when the bottleneck has moved.

### 22.5. Scenario E — PO Discovers Confirmation Email Is a Mandatory Obligation

**New info:** a confirmed clause requires learners to receive notification via a specific channel when enrollment is accepted.

**Consequence:** the assumption "email is optional and can wait" **is no longer valid**. The team must:

- Verify clause scope, notification type, timing, evidence, and permissions.
- Clarify email provider failure behavior and retry cases.
- Adjust acceptance criteria, plans, and release/DoD conditions accordingly.
- Assess contracts, privacy, idempotent delivery, and support.
- Communicate scope/risk changes transparently instead of hiding the finding.

**Lesson:** adaptation does not always mean shrinking scope; sometimes new findings force the team to **add a mandatory condition** before calling behavior Done.

### 22.6. Scenario F — Confirmed Data Bug Actively Affecting Production

**New info:** investigation proves active enrollments exceeding capacity exist, causing some learners to receive false confirmations.

**Course of action:** trigger severity-based incident response; contain exposure under authority; scope impact, preserve evidence, reconcile/restore data per approval, notify affected parties per obligations, fix and regression test before reopening. Update the Product Backlog/roadmap, but **do not replace incident response with a regular PBI**.

**Lesson:** Agile frameworks support learning and adaptation, without removing the duty to **protect users and remediate real harm**.

## 23. Case Analysis Sheet and Decision Log

### 23.1. Reusable Analysis Sheet Template

~~~text
CASE ID:
Product / value slice:
Value recipients:
Related Product Goal or objective:
Case boundaries:

1. OBSERVATIONS / EVIDENCE
   - Events:
   - Source, time, version:
   - Unverified items:

2. PROBLEMS AND IMPACT
   - Unmet user behavior:
   - Impacted data / permissions / operations:
   - Waiting work, and where it waits:

3. CAUSAL HYPOTHESES
   - Priority hypothesis:
   - What evidence would disprove it?
   - Safe way to test:

4. ADAPTATION NEEDS
   - Value/demand:
   - Requirements/scope:
   - Engineering/quality:
   - Flow/dependencies:
   - Release/operations:

5. OPTIONS AND AUTHORITY
   - Options A/B/C:
   - Value, cost, and risk:
   - Mandatory conditions to keep:
   - Authorized decision-maker:

6. SHORT-TERM PLAN
   - Slice / PBI:
   - Done criteria and evidence:
   - Need-by dates / review checkpoints:
   - Owners and dependencies:

7. MEASUREMENT AND LEARNING
   - Baseline, denominator definitions:
   - Primary metric:
   - Guardrails:
   - Confounders / data limits:
   - Results, decision to keep/adjust/revert:
~~~

This template **does not need to become a new standalone form**. Teams can record it inside tickets, wikis, or existing discussion pages. The goal is maintaining **traceable decision context**, without adding unnecessary handoffs.

### 23.2. Use RACI / Decision Rights Only When Needed

| Decision Type | Who Should Participate | What Must Be Preserved |
| --- | --- | --- |
| Product Backlog ordering | Product Owner and info providers | Value, risk, and Product Goal. |
| Execution & verification in Sprint | Developers and relevant specialists | Sprint Goal, DoD, professional quality. |
| External contract changes | Commercial/legal authorities | Terms, costs, and signing authority. |
| Production release / deployment | Policy-authorized roles | Data, security, monitoring, recoverability. |
| Critical incident response | Authorized incident/security/service owners | User protection, evidence, notification duties. |
| Daily process improvement | Team and affected members | Ability to run small trials, effectiveness, sustainable load. |

**RACI or DACI** can clarify decision-makers across teams, but does not replace Scrum's three formal accountabilities and should not become a "committee approving every PR."

### 23.3. Example Decision Record

~~~text
DECISION: CAPSTONE-ENROLL-01
Problem: Free enrollment has not verified last-seat race protection
Known info: integration test failed twice; investigating DB transactions
Unknowns: root cause and production impact
Consequence: new write behavior cannot yet be considered Done/ready
Options:
  A. Open fully now and fix later -> rejected due to data risk
  B. Investigate, fix, test before opening -> selected
  C. Deliver read-only info slice already Done -> evaluate if independently valuable
Authority:
  - Developers decide technical solution/tests within policy
  - Product Owner adjusts Product Backlog ordering
  - Release/incident owner decides per response and operational authority
Next: reproduce bug on suitable DB; clarify capacity rules
Review condition: concurrency/idempotency/auth tests pass and DoD met
Guardrails: data, permissions, monitoring, no false confirmations
~~~

**This is a hypothetical record of direction**, not a claim that a specific technical fix is already verified.

### 23.4. Traceability from Signal to Decision

An adaptation decision should have an audit trail:

~~~mermaid
flowchart LR
    A["Evidence / signals"] --> B["Problem and consequences"]
    B --> C["Hypotheses to verify"]
    C --> D["Options and guardrails"]
    D --> E["Authorized decision"]
    E --> F["Small action + tests"]
    F --> G["Metrics / feedback"]
    G -. "Re-learn if wrong" .-> C
~~~

If a team only has **"manager tells us to do it" → "tasks assigned,"** learners struggle to see why plans change and have no way to tell whether an intervention fixed the issue.

## 24. Sample Solution: An Executable Adaptation Plan

### 24.1. Step 1 — Identify Priority Problems

**Urgent problem:** enrollment write behavior has not proven correctness under concurrent requests; duplicate-data indicators require investigation.

**Value problem:** learners do not always know final status after network errors, still requiring manual support.

**Flow problem:** many unfinished PBIs, late-Sprint integration, staging dependency lacks clear owner.

**External uncertainty:** IdP may change contract; impact scope, date, and version remain unconfirmed.

**New scope requests:** email and waitlist; not automatically needed for the current slice.

### 24.2. Step 2 — Order Actions by Risk Level

An illustrative sequence:

1. Triage data inconsistencies/over-capacity risk; protect users if impacted.
2. Clarify business rules and critical Gherkin scenarios.
3. Fix and prove transactions/idempotency/authn/authz on the integrated build.
4. Clear staging/contract blockers instead of waiting until Sprint end.
5. Complete the self-enrollment + status verification slice.
6. Review the Product Backlog with the PO regarding email/waitlist.
7. Monitor flow, quality, and outcomes; decide next-cycle improvements.

In practice, **safe parallel steps** can run concurrently. Do not treat this as a mini-waterfall: clarifying contracts, preparing tests, and investigating environments can proceed together when capable people are available.

### 24.3. Step 3 — PBI Plan and Evidence

| Item | Concrete Output | Mandatory / Risk-Based Evidence |
| --- | --- | --- |
| **PBI-1: Learner views open courses** | Info displayed accurately per clarified rules. | Read-data, permission, and update-case integration tests. |
| **PBI-2: Free course enrollment** | Saves one valid enrollment, never exceeds seats. | DB transaction/concurrency/idempotency/security/E2E per risk and DoD. |
| **PBI-3: Status lookup after timeout** | Learners independently verify committed result. | Interrupted-response, retry, permission, final-status, and UI message tests. |
| **ENABLER: test environment** | Reproducible integrated DB environment, permissions, safe test data. | Real test pipeline and version info; does not replace PBI DoD. |
| **DISCOVERY: email need** | Confirm value or obligation; sketch contract if needed. | Scope decision, evidence source, and next backlog steps. |
| **RISK: IdP change** | Know supported versions and what could break consumers. | Contract/security tests, migration/compatibility plan. |

An enabler or discovery activity **has technical/learning value** but does not automatically equal a completed user-facing Increment.

### 24.4. Step 4 — A Conditional Sample Sprint Goal

> "Eligible learners can self-enroll in free courses with open seats and verify final status on an integrated product increment meeting DoD."

**Before Sprint Planning, clarify** whether test capabilities/technical conditions suffice to make this goal a responsible forecast. If major unresolvable uncertainties remain within the Sprint, pick a **different valuable and feasible Sprint Goal** advancing the Product Goal alongside a clear risk-discovery activity.

Do not set a Sprint Goal assuming a vendor will definitely deliver an API or staging will definitely work without evidence.

### 24.5. Step 5 — Daily Flow-Oriented Coordination

One way of working:

- Keep unfinished PBIs within a team-manageable limit.
- When integration tests lack an environment, name the dependency owner and need-by date.
- Pair/swarm on core bugs rather than starting email/dashboard items.
- Establish UI–API contracts and shared tests during refinement.
- Adapt the Sprint Backlog based on progress toward the Sprint Goal.
- Notify the PO early if the goal is at risk.

### 24.6. Step 6 — Final Pre-Release Verification Gate

| Condition | Status to Prove |
| --- | --- |
| No over-capacity | Concurrent integration tests on suitable DB **pass**. |
| No duplicate enrollment | Rules, constraints/idempotency, and tests **pass**. |
| Correct permissions | Server API authn/authz **pass**; no data disclosure. |
| Post-timeout | True status lookup path **tested**. |
| IdP contract | Active version supported and properly verified. |
| UI–API–DB journey | End-to-end on integrated build **passes** per DoD. |
| Operations | Monitoring, runbooks, rollback/forward-fix, and release authority in place. |
| Value | Authorized completion/support tracking and feedback collection ready. |

If any **mandatory condition** is unmet, do not mark a fake "PASS" just because release day is near. A No-go for the affected scope may be required.

### 24.7. Step 7 — Evidence-Based Stakeholder Report

A sample message:

> "Our target outcome is learners self-enrolling in free courses and verifying final status. During verification, the last-seat contention test failed; we are reproducing the cause and do not yet consider write-enrollment ready to scale. Independently verifiable parts are continuing. Email and waitlist requests have been logged for the PO to clarify value/obligations. The next decision point is when data, permission, and integration tests meet DoD; at that point the team will update release options based on evidence rather than a closed-task percentage."

This message contains **facts, limits, next steps, and decision criteria**, avoiding blame or promising dates while dependencies remain unconfirmed.

### 24.8. Post-Result Review Cycle

If data tests pass, staging stabilizes, and learners verify status more easily:

- Inspect **outcomes**, not merely "passing test counts."
- Check whether work item age and cycle time truly improved.
- Track post-release defects and categorized tickets.
- Decide whether to standardize contract-first/WIP policies.
- Continue email/waitlist discovery based on newly learned value.

If there is no improvement, **reject or revise the hypothesis**. A good adaptation plan embraces learning that "the cause wasn't what we thought."

## 25. Self-Analysis Exercises and Suggested Solutions

These exercises can be done individually or in groups. Solutions offer **one reference direction based on hypothetical data**; not every organization must pick the exact same technique or schedule.

### Exercise 1 — Distinguishing Facts from Speculation

Given six statements:

1. "The last-seat race test failed twice."
2. "The DBA is slowing down the whole Sprint."
3. "There are 12 tickets asking about final status."
4. "Learners definitely want email notifications."
5. "The vendor announced claim-structure changes in the next version."
6. "Using Kanban will fix the duplicate enrollment bug."

**Task:** classify statements as **verifiable fact** or **unproven interpretation/hypothesis/solution**. Rewrite two evidence-lacking statements into better ones.

**Hint:** (1), (3), and (5) can be facts **if backed by real tests/tickets/notices**; version, definition, and source are still needed. (2), (4), (6) are speculation. Example rewrite of (2): "PBIs are waiting on the DB environment; cause and provisioning authority remain unverified. Need to check request logs and Platform contacts."

### Exercise 2 — Identifying Adaptation Needs

Classify each situation:

| Situation | Area to Examine |
| --- | --- |
| Permission tests for enrollment-lookup API do not exist yet. | ? |
| Stakeholders want to add a waitlist. | ? |
| CI is flaky and integration results appear too late. | ? |
| After a timeout, learners do not know whether the server committed. | ? |
| IdP vendor changes claims schema. | ? |
| Team has many WIP items 15 days old still not Done. | ? |

**Hint:** respectively quality/security; scope/value; engineering/flow; requirements clarification, value, and data; dependency/versioning; flow/WIP. Categories can overlap, but each needs **a verification condition and owner**, not just a framework name.

### Exercise 3 — Calculating with the Right Denominator

Illustrative data: 200 started attempts, 148 completed outcomes, 27 support tickets including 12 asking about ambiguous status.

**Questions:**

1. What is the completion rate of started attempts per definition?
2. Can we say "13.5% of learners had errors" from the 27 tickets?
3. Can we add 27 and 12 to get 39 tickets?
4. What extra data is needed to know whether learners truly struggle?

**Hint:** \(148/200=74\%\). Do not call 27/200 the percentage of **affected learners**, because 27 is tickets, 200 is attempts, and repeat people may exist. Do not add 27+12 since 12 is a subset of 27. Need authorized attempt–user–ticket mapping, drop-off reasons, business bugs, measurement sources, and data latency.

### Exercise 4 — Can Done Be Declared?

Frontend, backend, and database have green unit tests. The integration test for two learners competing for the last seat fails, cause undetermined. Someone says **"only QA is left, let's mark Done to stay on schedule."**

**Task:** answer yes/no with reasons per Increment/DoD. Propose three next actions.

**Hint:** **No** for enrollment behavior requiring capacity protection; mandatory quality evidence is missing. Actions: reproduce and investigate DB/transactions/fixtures; fix and add regression tests; resolve environment issues and update forecasts. If production is already impacted, trigger appropriate incident response.

### Exercise 5 — Clarification or Scope Expansion?

Given requirements:

- A. On duplicate submission, do not create an extra active enrollment.
- B. When full, report status accurately.
- C. Send SMS every time a learner enrolls.
- D. Automatically queue waitlists for full courses.
- E. Learners self-check status after timeout.
- F. Allow payment through a new provider.

**Task:** distinguish conditions likely **mandatory to satisfy the chosen behavior**, conditions **needing PO clarification**, and **new capabilities**.

**Hint:** A/B/E sit very close to correctness for reliable self-enrollment and must clarify acceptance criteria and DoD; C/D/F are usually new capabilities with separate rules/dependencies. Still, a notification channel might be a mandatory obligation; verify rather than guessing from the feature name.

### Exercise 6 — Writing a User Story and Gherkin

**Task:** from the goal "learners don't need support to know enrollment results," write:

1. One user story.
2. One scenario when commit succeeds but client times out.
3. One unauthorized-access scenario.
4. One condition that cannot be dropped when slicing.

**Hint:** user story similar to section 10. Gherkin uses **Given commit succeeded and response lost → When valid lookup/resend → Then no duplicate record and true status shown**. Unauthorized access must be denied server-side. Never drop data constraints and authn/authz to claim Done.

### Exercise 7 — Ordering PBIs

Four ideas:

1. Fix over-capacity enrollment risk.
2. Add unresearched optional email notifications.
3. Add post-timeout status lookup capability.
4. Build an analytics dashboard little used in observations.

**Task:** propose an ordering based on **consequence, value, uncertainty, and technical prerequisites**. Why shouldn't an arbitrary WSJF score push item 1 to the bottom?

**Hint:** (1) is a mandatory correctness risk that may need immediate response; (3) sits close to the Product Goal with experience evidence; (2) needs value/obligation verification; (4) may need reconsideration. Arbitrary scoring never overrides data-protection obligations or incident resolution.

### Exercise 8 — Analyzing Flow of an Illustrative Item

A PBI has **4.5 days** active time and **7 days** waiting time across **non-overlapping** intervals.

**Task:**

1. Calculate elapsed time and flow efficiency.
2. If waiting drops from 7 to 4 days while active stays unchanged, what is the new modeled flow efficiency?
3. Why shouldn't these two numbers be called Developer productivity?

**Answer:**

\[
\text{Elapsed}=4.5+7=11.5\text{ days};
\quad
\text{Flow efficiency}=\frac{4.5}{11.5}\times100\%\approx39.1\%.
\]

If waiting drops to 4 days:

\[
\frac{4.5}{4.5+4}\times100\%
=\frac{4.5}{8.5}\times100\%
\approx52.9\%.
\]

This is a **calculation model**, not proof of real improvement. Test and quality conditions must hold; ratios do not measure worker quality.

### Exercise 9 — Why Is Median Cycle Time Insufficient?

A team reports a median cycle time of **9 days** for 9 Finished PBIs. Five unfinished items have work item ages of **3, 7, 10, 11, and 15 days**.

**Task:** name at least three critical questions before concluding flow is healthy, and one practical action for the oldest item.

**Hint:** check work type/size, blockers and goal impact, Finished/DoD criteria, cycle time distribution, and missing data. For the 15-day item, find the owner/blocked condition, possibly swarm or safely adjust scope; do not fake Done or reset item age.

### Exercise 10 — Scrum: Adjusting a Sprint When Risk Emerges

Mid-Sprint, Developers discover the last-seat race test fails. The PO wants to add email, while the Sprint Goal is **reliable free enrollment**.

**Task:** describe what Developers and PO should adjust together; should the Sprint be cancelled immediately?

**Hint:** Developers adapt the Sprint Backlog and engineering approach, PO helps clarify scope/priority, Scrum Master helps remove impediments and uphold Scrum. Focus on goal and quality; do not arbitrarily add optional email. Do not reflexively cancel the Sprint; only the PO can cancel if the Sprint Goal becomes obsolete under Scrum.

### Exercise 11 — Kanban: Team Pulls More Work While Verify Is Congested

Verify has four items waiting on the environment; Developing has two people free. The team wants to open six new stories to "avoid wasting capacity."

**Task:** propose pull rules, ways to help finish, and metrics to track impact.

**Hint:** inspect WIP/age, clear the environment blocker with its owner, prepare tests/data, support reviews or improve CI per capacity, and avoid opening batches of new work. Use an experimental WIP limit with clear urgent exceptions. Measure blocked time, item age, throughput, cycle time, and quality.

### Exercise 12 — XP: Contract Tests Pass, Data Still Corrupt

Web and Enrollment have green contract tests. Under two concurrent requests, the DB still saves over capacity.

**Task:** explain why and propose test layers to add.

**Hint:** contract tests verify consumer/provider communication, not transactions/concurrency. Add integration tests with real DB and transactions, authn/authz, idempotency, failure modes, and behavioral E2E; keep CI and relevant data tests in DoD.

### Exercise 13 — IdP Dependency Analysis

The vendor announces a claims change in one month, breaking-change status unclear. A current version still works.

**Task:** classify as **risk** or **blocker**, and write three actions before demanding a full codebase rewrite.

**Hint:** primarily a **dependency risk**; can become a blocker if the current contract fails to meet needs, loses support, or the new version is mandatory. Verify notice/version and consumers, run compatibility/security tests, align timeline/support and adapter/migration plans. Do not drop permission checks or retain an insecure version.

### Exercise 14 — PDCA: Experiment to Cut Verify Wait Time

A team hypothetically measures median Verify wait time at **3 days** across similar PBIs. They want to reduce it by preparing test data/contracts during refinement.

**Task:** draft:

1. An **If… then… because…** hypothesis.
2. Small trial scope.
3. Primary metric and two guardrails.
4. Two confounding factors.
5. Keep/change/revert decision criteria.

**Hint:**

> "If we prepare contract examples and test data before coding enrollment PBIs, Verify wait time will drop because there will be fewer mismatches and missing environments at the end."

Metric: Verify blocked/waiting time under unchanged counting rules. Guardrails: DoD/mandatory tests and data bugs; add test/support load if relevant. Confounders: smaller later PBIs, staging recently fixed; do not claim definitive causation from one short period.

### Exercise 15 — Roles in a Release Decision Meeting

Split the study group into four roles: PO, Developers, release/security authority, support representative. There is pressure to open to all learners tomorrow; concurrent request tests are failing.

**Role-play task:**

- PO presents Product Goal, value, and scope options.
- Developers present evidence, risks, and verification conditions.
- Release/security owner states policy and decisions within authority.
- Support states impact and recovery/learner communication capabilities.

**Hint:** a good outcome is **No-go for unsafe write behavior**, a fix/test plan with owner and review point, clear communication; an independent Done slice can ship if suitable. The loudest voice should not decide everything.

### Exercise 16 — Reversal Event: Email Turns Out to Be Mandatory

The team prioritized status lookup and deferred email. A verified contract document shows confirmation email upon accepted enrollment is a **mandatory requirement**.

**Task:** update the analysis sheet across six areas: new evidence, impact, scope, dependencies, tests/DoD, and release milestone.

**Hint:** record the obligation and source, bring email back into mandatory scope, clarify delivery/failure conditions, Notification contract, idempotency/privacy, integration tests, and decision rights. Do not quietly cling to old assumptions just because plans were already made.

### Exercise 17 — Integrated Analysis Without a Single Answer

Another team reports:

- 70% of PBIs estimated in the original plan are complete.
- Two critical PBIs have failing data tests.
- Many completed stories are not yet released.
- Support reports users still cannot resolve errors themselves.
- A vendor API is soon dropping support for the old version.

**Task:** write a **1–2 page decision sheet**: user outcomes, facts–hypotheses, risk classification, stakeholders, a brief Value Stream Map, 3 adaptation options, priority PBIs, Done/release conditions, and measurement plan.

**Evaluation hints:**

- Do not treat "70% of tasks" as Increment Done evidence.
- Handle data safety and version deprecation under proper authority.
- Spot dependencies, release waits, and real support value.
- Include small improvement options, not just "change framework."
- Record assumptions and verification conditions; avoid promising fixed dates.

### Exercise 18 — Building a Critique of Your Own Decision

After writing your adaptation plan, pretend you are a reviewer uninvolved in the decision. Find **at least five points that could make the plan fail**:

- Which data points are actually assumptions?
- Which user/group was not consulted?
- Which test has not run against a real system?
- Was any mandatory control mislabeled as waste?
- Are there hidden dependencies or post-release support loads?
- If results deviate from predictions, will the team dare change the plan?

**Hint:** a good plan includes not only reasons **supporting** it, but also conditions **that could disprove it**. This underpins inspect–adapt and professional accountability.

## 26. Checklist for Analyzing Situations and Identifying Adaptation Needs

### A. Understanding Context and Value

- [ ] Identified **users/value recipients** and the behavior they need to perform.
- [ ] Have a **Product Goal** or related business goal, not just a task list.
- [ ] Described product boundaries, existing capabilities, and work in progress.
- [ ] Know stakeholders and decision authorities in the real context.
- [ ] Distinguished technical outputs from user outcomes.
- [ ] Did not infer user needs solely from one stakeholder's suggestion.
- [ ] Listed **mandatory** conditions for data, permissions, quality, and operations/contracts.

### B. Gathering and Assessing Evidence

- [ ] Separated **observed facts** from interpretations, hypotheses, and actions.
- [ ] Cited source, time, environment, version, and confidence level as needed.
- [ ] Distinguished attempts, users, tickets, PBIs, PRs, and Increments.
- [ ] Avoided adding overlapping datasets or using wrong denominators.
- [ ] Included data on **unfinished items**, not just Finished ones.
- [ ] Documented data gaps and assumptions clearly.
- [ ] Avoided blaming individuals/teams when root cause lacks evidence.
- [ ] Have a safe, risk-proportional plan to gather further information.

### C. Classifying Adaptation Needs

- [ ] Distinguished **requirement clarification**, **scope change**, **defect**, **risk**, **blocker**, and **incident**.
- [ ] Asked whether the Product Goal changed or only the path toward it.
- [ ] Identified impacts on user stories / acceptance criteria / DoD.
- [ ] Identified changes in backlog ordering, flow, engineering, and coordination.
- [ ] Assessed IdP/vendor, schema/version, environment, permissions, and constraints.
- [ ] Critical incidents are not queued behind routine Sprint/backlog schedules.
- [ ] Mandatory quality activities are not dismissed as waste.
- [ ] New requests without verified value do not automatically jump to the top of the backlog.

### D. Risk and Dependency Analysis

- [ ] Risk table includes consequences, evidence, unknowns, owners, and next steps.
- [ ] Data-corruption/unauthorized-access risks are prioritized by severity of impact.
- [ ] Dependencies specify **requester, provider, deliverable, and verification criteria**.
- [ ] High-risk dependencies have **need-by dates**, not just estimated delivery dates.
- [ ] Future vendor risk is distinguished from current blockers.
- [ ] Compatibility or fallback options exist **without dropping safety** when dependencies slip.
- [ ] Escalation paths target decision authorities, not just extra report recipients.
- [ ] Operational/recovery plans cover **data and side effects**, not just code.

### E. Reorganizing Value and Ways of Working

- [ ] Priority PBIs are written as **vertical slices with usable behavior**.
- [ ] Small technical steps can merge safely without being counted as fake Done.
- [ ] User stories include key success, error, risk, and permission examples.
- [ ] Sprint Goal (if using Scrum) expresses value, not a task-count KPI.
- [ ] Developers adapt the Sprint Backlog as they learn; PO manages the Product Backlog.
- [ ] Kanban DoW and WIP/blocked policies are clear if applied.
- [ ] Actions exist to help **finish in-progress items** instead of continually starting new ones.
- [ ] CI/contract/integration/security tests match risk levels.
- [ ] Mocks, stubs, prototypes, and spikes have clearly stated limits.
- [ ] The team knows **what evidence is still missing** to call an Increment Done.

### F. Release Decisions and Communication

- [ ] Distinguished code complete, Increment Done, and release/outcome.
- [ ] Mandatory checks passed on an appropriate environment.
- [ ] If unmet, a transparent No-go/scope-change decision is made under authority.
- [ ] Severe data/permission defects are not exposed to users just for feedback.
- [ ] Monitoring, runbooks, support contacts, and recovery match risks.
- [ ] Stakeholders know what is verified, what remains uncertain, risks, and review points.
- [ ] "X% of tasks Done" is not reported as proof of value or quality.
- [ ] When mandatory scope changes, backlog/acceptance/DoD and forecasts update accordingly.

### G. Measuring and Learning After Adaptation

- [ ] Have a concrete outcome/flow problem, not just "do Agile better."
- [ ] Wrote a falsifiable **If… then… because…** hypothesis.
- [ ] Have a baseline and consistent metric definitions.
- [ ] Defined **primary metric, guardrails, and review checkpoint**.
- [ ] Inspected WIP, cycle time, work item age, and blocked time/throughput as appropriate.
- [ ] Did not use any metric to rank individuals or game DoD.
- [ ] Accounted for confounders, work-mix shifts, holidays, and environment changes.
- [ ] Assessed impact on support/on-call, data, and workload.
- [ ] Made an evidence-based decision to keep, adjust, revert, or continue testing.
- [ ] Captured learnings in policies/tests/working agreements or backlog items, not just a meeting.

This checklist checks **completeness of reasoning**, not a rigid approval gate for every PBI. Low-risk cases can be recorded briefly; severe data bugs require immediate response and proper authority.

## 27. Summary: Adaptation Is an Evidence-Based Decision Capability

When analyzing the Học Mở case, we did not start with "pick Scrum or Kanban," but with **users and evidence**. Learners need reliable free course self-enrollment. Yet locally Done tasks, failing integration tests, high unfinished work, and vendor changes meant the initial plan **had to be re-examined**.

Core takeaways:

1. **Understand the real situation:** user outcomes, product boundaries, stakeholders, timeline, risks, and measured evidence.
2. **Separate what is known from what is guessed:** a failing test is a fact; "the DB must be the cause" is a hypothesis to test.
3. **Classify changes:** requirement clarification, scope expansion, defects, dependencies, blockers, and incidents each require different responses.
4. **Prioritize safety and value:** never skip data, permission, or Done checks to hold a release date.
5. **Slice vertically:** focus on usable user behavior rather than counting isolated UI/API/DB completions as Increments.
6. **Adapt roles and tools properly:** Scrum protects goals and Increment accountability; Kanban clarifies flow/WIP; XP/CI catches defects early; Lean spotlights waste and whole-system optimization.
7. **Manage dependencies conditionally:** contracts, providers, versions, environments, owners, need-by dates, and real verification.
8. **Measure the whole system:** user outcomes, flow, quality, and sustainable load—not just task counts, velocity, or a pretty median.
9. **Experiment small and learn continuously:** baseline, hypothesis, guardrails, confounders, and adjustment decisions.
10. **Communicate transparently:** state what is achieved, what remains unverified, and next decisions rather than promising results without sufficient evidence.

**Final message:** An Agile team succeeds neither by changing plans constantly nor by rigidly keeping them. They succeed by knowing **what to keep stable (value, safety, quality, true commitments)** and **what to change (assumptions, ordering, methods, architecture, coordination, scope)** when new evidence emerges.

### Key Glossary

| Term | Meaning in This Lesson |
| --- | --- |
| **Adaptation** | Adjusting decisions, plans, or methods based on reality checks and new conditions. |
| **Empiricism** | Transparency, inspection, and adaptation grounded in evidence rather than assumptions alone. |
| **Signal / evidence** | Indicators, data, or events helping verify what is occurring. |
| **Observation / interpretation / hypothesis** | Observed fact / way of reading it / testable explanation. |
| **Problem statement** | Contextual description of the gap between observed state and desired outcome. |
| **User outcome** | Actual change in user capability or behavior. |
| **Output** | Artifacts produced: features, code, APIs, tests, docs. |
| **Product Goal** | Long-term objective of the product in Scrum. |
| **Sprint Goal** | Commitment to a single unified purpose for the Sprint. |
| **Product Backlog / Sprint Backlog** | Ordered list of work needed for the product / goal, selected items, and Developers' plan in a Sprint. |
| **User story** | Short description of user need serving as a basis for conversation and value clarification. |
| **Acceptance criteria** | Concrete behavioral conditions to accept an item's result. |
| **Definition of Done (DoD)** | Quality standard commitment for the Increment. |
| **Increment** | Integrated, usable product addition meeting DoD. |
| **Vertical slice** | Slice cutting across necessary layers to deliver valuable, verifiable behavior. |
| **Scope clarification / scope change** | Clarifying meaning of existing scope / changing selected obligations or capabilities. |
| **Defect / blocker / risk / incident** | Incorrect behavior / active impediment / future hazard / event needing immediate response. |
| **Backlog refinement** | Breaking down and clarifying Product Backlog Items as more is learned about value and execution. |
| **Kanban / Definition of Workflow (DoW)** | Workflow management method / boundaries and policies governing flow. |
| **WIP / throughput** | Work in progress / items completed per period. |
| **Cycle time / work item age** | Started–Finished duration for completed items / age of unfinished items. |
| **Blocked time / flow efficiency** | Time spent blocked / ratio of active processing time to total measured time. |
| **Little's Law** | Average WIP–throughput–cycle time relationship under applicable conditions. |
| **Lean / Value Stream Mapping** | Value, flow, and improvement mindset / visualizing the end-to-end value stream. |
| **Muda / Mura / Muri** | Waste / unevenness / overburden. |
| **XP / TDD / CI** | Extreme Programming / test-driven development / continuous integration. |
| **Contract test / integration test** | Checking communication expectations between components / checking real component collaboration. |
| **Idempotency** | Ability to handle repeated requests without unintended duplicate business effects. |
| **Concurrency / data integrity** | Concurrent access requirements / data correctness and consistency. |
| **Provider / consumer dependency** | Dependency between a supplier of conditions/contracts and the party needing them. |
| **Guardrail metric** | Metric/condition protecting safety, quality, and side effects during improvement trials. |
| **Confounder** | Confounding factor that can distort before–after interpretations. |
| **PDCA/PDSA** | Plan–Do–Check/Study–Act: plan, trial, check/study, and adjust. |
| **No-go / release readiness** | Decision to withhold release / readiness level based on real conditions. |
| **Decision record** | Concise record of evidence, options, decision-maker, and review criteria. |
