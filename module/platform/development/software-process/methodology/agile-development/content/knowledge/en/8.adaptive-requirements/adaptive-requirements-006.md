# Building Quality, Security, and Operational Requirements into Plans

A product can tick every functional checkbox on paper and still be unready for users. A workshop registration feature might render an **Enroll** button and save a record properly, yet if two people grab the last spot at once, the system might confirm over capacity. A study progress page might look clean and intuitive, yet if a learner can view someone else’s data by changing an ID in the URL, the product carries a severe security flaw. A release might pass all tests in staging, yet without a way to detect and recover from incidents, live operations still carry major risk.

In **Agile**, needs and solutions are refined iteratively through feedback, incremental working software, and continuous improvement. That never means pushing quality, security, and operations to the end of a project. On the contrary, those requirements must appear **right when the team defines value, orders the backlog, slices user stories, builds Increments, and plans releases**.

This lesson belongs to the **Adaptive Requirements** chapter in **AGILE_DEVELOPMENT**. The goal is learning how to turn expectations like “fast,” “secure,” “maintainable,” or “operationally ready” into explicit requirements with clear owners and verifiable evidence—then integrating them into Scrum, Kanban, XP, and appropriate workflow metrics.

## 1. Functional Requirements Alone Do Not Create Value

Consider a learning platform needing a **capacity-limited workshop registration** feature.

An initial user story:

> **As a** learner, **I want** to pick a workshop with open spots and register, **so that** I know for sure I can attend.

This story describes user value, yet leaves crucial questions unanswered:

- If two learners submit nearly simultaneously when only one spot remains, what happens?
- If a learner alters a workshop ID or another user’s ID in the request, does the system check permissions?
- If the confirmation email service fails, do registration state and user status stay accurate?
- Under traffic spikes, what wait times and error rates are acceptable?
- When a new deployment triggers errors, who gets alerted, and how is it halted or rolled back?
- If data is lost or corrupted, what can be restored, and how quickly?

These questions **are not optional polish**. They decide whether the feature is genuinely usable, trustworthy, and sustainable at scale.

### Requirement Groups to View Together

| Requirement Group | Core Questions | Workshop Registration Example |
| --- | --- | --- |
| **Functional** (*functional requirements*) | What must the system do? | Browse workshops, check eligibility, register, cancel, view status |
| **Quality attributes** (*quality attributes*) | How well must it perform those actions, and under what conditions? | Never confirm over capacity; respond fast enough; usable; accessible on target devices |
| **Security and privacy** (*security and privacy*) | Who can do what, how is data protected, and how are invalid actions blocked? | Server-side authorization; hide other learners’ info; protect data and audit trails |
| **Operability** (*operability*) | How do we deploy, observe, support, recover, and sustain the service? | Track registration errors, alerts, incident runbooks, backups, restore drills |

Boundaries across groups **can overlap**: security is a quality dimension; operability affects reliability; reservation consistency is both a business rule and a quality attribute. Categorizing prevents blind spots; never use categories to pass accountability from one team to another.

## 2. Turning Vague Adjectives into Verifiable Criteria

Statements like “the system must be fast, highly secure, easy to use, and stable” are hard to plan, hard to test, and prone to disputes at acceptance. A useful requirement states **context, expected behavior, measurable limits or targets, and how evidence is collected**.

### Formula for Expressing a Quality Requirement

> **Under [usage conditions]**, when **[event occurs]**, the system must **[expected behavior]** within **[clear threshold/criteria]**, verified by **[method]**.

Examples:

| Vague Statement | Verifiable Statement | Expected Evidence |
| --- | --- | --- |
| “Registration must be fast” | Under the agreed representative load scenario, 95% of valid registration requests respond server-side within the approved target | Load test results with recorded dataset and configuration |
| “No double-booking” | When one spot remains and multiple concurrent requests arrive, total confirmed registrations never exceed capacity | Concurrency tests; database constraint checks |
| “Strong security” | Users can access and cancel only their own registrations; every mutating request enforces server-side authorization | Authorization tests across roles and resource IDs |
| “Easy recovery” | A practiced recovery procedure meets the organization’s maximum downtime and data-loss targets | Backup/restore drill results, issue logs, and improvements |
| “Easy to operate” | Registration errors exceeding agreed thresholds are logged, alerted to the right owner, and backed by a runbook | Event checks, alert routing, channels, and runbook |
| “Easy to use” | Target learners complete registration and clearly understand success/failure status | Task testing with target users, observing friction errors |

**Do not invent numbers just to have metrics.** Latency, success rate, recovery time, or task completion must reflect real needs, risks, costs, and capacity. When baseline data is missing, state the requirement as a **target to calibrate** and add baseline measurement to the backlog.

### An Illustrative Threshold Example

Suppose a product targets **95% of registration requests responding within 800 ms** at 100 concurrent users on a representative environment and dataset. This is purely a **teaching assumption**, not a universal standard. Before accepting it, the team must clarify:

1. Where does the timer start and stop: browser, gateway, or inside the service?
2. Which requests count: successful registrations, valid business rejections, or infrastructure errors too?
3. Under what data volume, hardware, and user behavior is it tested?
4. Do error rates, data correctness, and tail latencies also need protection?
5. If results miss the target, who decides whether to shed load, optimize, scale, or revise expectations?

Thresholds may evolve as new evidence arrives, yet **never lower a threshold after a failure just to declare victory while ignoring user impact**.

## 3. Discovering Non-Functional Requirements with Stakeholders

In adaptive approaches, quality, security, and operational needs are not a static appendix written upfront by a separate department. They are discovered progressively from initial need analysis through real software usage.

### 3.1. Who Holds Essential Information?

| Person or Role | Knowledge to Elicit | Example Questions |
| --- | --- | --- |
| Learners and real users | Behaviors, waiting tolerance, usability, accessibility | When registration fails, what message helps you know what to do? |
| Product Owner or product lead | Value, priority, policies, trade-offs | What damage occurs if a registration is lost or overbooked? |
| Developers and QA | Data flows, failure modes, verification methods, integration risks | Which race conditions could corrupt spot counts? |
| Security and privacy leads | Access models, sensitive data, attack vectors, control requirements | Who may view registrant lists; what audit trail is needed? |
| Operations / SRE / support | Deployments, alerts, recovery, on-call, infra limits | When registration fails during peak traffic, who notices and acts? |
| Integration or platform teams | API contracts, dependencies, fault tolerance | May a slow email service delay registration confirmation? |
| Risk or legal owners when applicable | Contractual duties, data retention, approval flows | Which data must be deleted or retained per confirmed policy? |

A cross-functional group should collaborate when clarifying major risks. Consulting a specialist **does not mean offloading all quality or security onto that specialist alone**.

### 3.2. From User Journey to Failure Modes

For each key step in the journey, ask: **If this step fails to happen as intended, what breaks, who is affected, and how do we detect it?**

~~~mermaid
flowchart LR
    A["Browse workshop"] --> B["Select spot"]
    B --> C["Submit registration"]
    C --> D["Check access and eligibility"]
    D --> E["Persist registration consistently"]
    E --> F["Return clear status"]
    F --> G["Send notification"]
    C -.-> H["Connection drop or high load"]
    D -.-> I["Unauthorized access"]
    E -.-> J["Two requests compete for last spot"]
    G -.-> K["Email service unavailable"]
~~~

Each failure path generates backlog and testing questions. For instance, an email failure might require **queuing for retry**, while the registration transaction still completes and the learner sees accurate status. Exact choices depend on business needs, yet the team must **clearly define which state is committed**, never claiming “registered” before data is safely persisted.

## 4. Categorizing Requirements So the Team Can Plan

Rather than dumping every requirement into a hard-to-maintain “NFR” document, decide **which requirements attach directly to a story, which apply across every Increment, and which need dedicated enabling work**.

| Requirement Type | Appropriate Representation | Example |
| --- | --- | --- |
| **Condition of a specific behavior** | User story acceptance criteria | Registration never exceeds capacity; only registrant may cancel |
| **Cross-cutting quality standard** | Definition of Done (DoD), engineering standards, verification checklists | Code review, relevant automated tests, no secrets in code, no sensitive data in logs |
| **Foundational capability to build** | Technical Product Backlog Item or clear enabling slice | Add concurrency control, instrument metrics and alerts for registration API |
| **Unverified assumption** | Timeboxed spike/experiment with explicit learning goal | Test load handling with representative transaction patterns and dataset |
| **Release or operational constraint** | Release/operational readiness criteria, rollout and ops plan | Tested rollback, incident runbook, designated alert owner |
| **Discovered incident or gap** | Prioritized bug, risk, or improvement item | Other users’ data readable; missing backups; alerts missing failures |

A requirement can appear across **multiple complementary layers**, provided each layer has a distinct purpose. For example, cancellation authorization sits in story acceptance criteria; DoD requires authorization tests on relevant endpoints; and a system-wide access audit can be its own item. Avoid writing three conflicting descriptions.

### Three Frequently Confused Levels

| Level | Question Answered | Example |
| --- | --- | --- |
| **Acceptance criteria** (*acceptance criteria*) | What behavior must this specific item exhibit? | Learner A cannot cancel Learner B’s registration |
| **Definition of Done** | What general quality bar must work meet to count as a complete Increment? | Relevant tests pass, integrated, reviewed, related ops docs updated |
| **Release readiness** (*release readiness / operational readiness*) | Can the complete Increment safely open to the target audience or environment? | Alerts and runbooks active, recovery plan ready, mandatory release checks passed |

In **Scrum**, an Increment must meet the Definition of Done to be considered complete; Sprint Review is not the sole release gate. An organization may apply risk-based release procedures, yet must never use release gates as an excuse to mark work **failing DoD** as Done.

## 5. Security Must Span from Design to Verification

Saying “security is important” does not protect a system. Security requirements must address **asset models, access rights, data flows, attack surfaces, and incident response**.

### 5.1. Identifying Assets, Actors, and Trust Boundaries

In workshop registration:

- **Assets to protect:** Accounts, registrant lists, schedules, contact info, spot counts, and audit trails.
- **Actors:** Learners, mentors, administrators, notification services, and integrated systems.
- **Valid behaviors:** Learners view/cancel their own registrations; admins view or adjust per policy; notification services read only needed fields.
- **Trust boundaries:** The browser cannot be trusted just because a button is hidden; external API inputs must be validated; server authorization never relies on client claims.

A simple threat prompt: **What could be read by the wrong person, modified by the wrong person, spoofed, disrupted, or logged inaccurately?** This starts *threat modeling* at a practical depth, without claiming to be a full security audit for every system.

### 5.2. Verifiable Security Requirement Patterns

| Risk | Requirement / Control | Evidence |
| --- | --- | --- |
| Altering registration ID in URL to access another’s data | All read/cancel actions enforce object-level authorization on backend | Tests with two distinct accounts verifying rejection status |
| Submitting malformed input | Server-side validation, business constraints, safe error handling | Tests for missing, wrong-type, out-of-range, and boundary inputs |
| Over-sharing data | API returns only fields needed for current role; logs/errors omit secrets | Field reviews, authorization tests, log sampling |
| Leaked keys or service passwords | Secrets managed via proper vaulting, never hardcoded or logged | Secret scanning, config and access audits |
| Dependencies with known vulnerabilities | Process to scan dependencies and remediate based on risk | Scan results, remediation decisions, or approved exceptions |
| Untraceable admin actions | Log key business events with actor and timestamp | Audit log verification and log-access controls |

Security activities must be **prioritized by impact and likelihood**, not by counting scanners run. Especially for flaws allowing reading or altering another user’s data, never wait until broad release to treat them as high priority.

### 5.3. Security in Every Development Loop

1. **Discovery:** Clarify protected data, actors, permissions, and key risks while writing stories.
2. **Design:** Choose boundary enforcement, authentication/authorization, consistency, and error-handling approaches.
3. **Implementation:** Implement input checks, authorization, configuration, and secret handling in trusted layers.
4. **Verification:** Apply automated tests, reviews, and risk-appropriate deeper checks.
5. **Release and operations:** Monitor abnormal behavior, maintain response procedures, and update as new threats appear.

**Shift left** means bringing relevant discussions and checks earlier; it does not mean security testing happens only at project start. Systems still need monitoring, verification, and improvement while running.

## 6. Operational Requirements Are Part of Product Behavior

Users do not distinguish whether a failure came from the UI, database, network, or deployment; they only experience a broken product. Teams must therefore treat **operability and recoverability** as part of service quality.

### 6.1. Core Operational Requirements

| Dimension | What to Clarify | Example Requirement or Work Output |
| --- | --- | --- |
| **Observability** (*observability*) | How do we detect errors or degradation? | Request volume, error rate, latency, overbooking counts; logs with correlation IDs |
| **Alerting** | What is severe enough to page a responder? | Alert when error rate crosses threshold over defined window or critical data mismatch occurs |
| **Deployment** | How are changes safely promoted to target environments? | Test pipeline; environment config; planned schema migrations |
| **Recovery** | How do we return to a stable state? | Rollback or feature kill-switch; rehearsed recovery procedure |
| **Backup and data restore** | How much data loss and downtime are tolerable? | Backup policy, tested restores, agreed recovery targets |
| **External dependencies** | How does the core flow react if a partner service fails? | Timeouts, controlled retries, clear user status, duplicate prevention |
| **Support and ownership** | Who receives, triages, and resolves incidents? | Runbooks, owners, contact channels, incident severity tiers |
| **Cost and capacity** | Does infra handle load within budget? | Load scenarios, resource tracking, scaling capacity |

A dashboard packed with charts does not prove operational readiness. Teams must show **problem-detection signals, designated responders, and feasible recovery actions**.

### 6.2. Where Do SLI, SLO, and SLA Differ?

- **SLI (Service Level Indicator):** A measured aspect of service, e.g., proportion of valid registration requests processed successfully.
- **SLO (Service Level Objective):** An internal target for an SLI over a time window, e.g., an availability goal agreed by team and stakeholders.
- **SLA (Service Level Agreement):** A service commitment with stakeholders or customers, often stating obligations and consequences of misses per contract.

Not every feature needs its own SLA. An SLO is meaningful only when the SLI, measurement scope, and user impact are clearly defined. For example, an aggregate error rate might mask a broken registration endpoint while low-importance pages stay up; measure **user-critical flows**.

### 6.3. RTO and RPO in Recovery Planning

- **RTO (Recovery Time Objective):** Maximum target time to restore operations after an incident within defined scope.
- **RPO (Recovery Point Objective):** Acceptable data-loss window measured back from the incident to the recovery point.

These two are often confused. Restoring service in 30 minutes says nothing on its own about how much data may be lost. For capacity-limited registration, both **downtime** and **post-recovery data accuracy** matter. Concrete targets must be set by the organization based on impact, capability, and cost, then verified through drills.

### 6.4. Recovery Is More Than a Rollback Button

If a new version altered data or schemas incompatibly, rolling back app code alone may leave data corrupted. A release plan should evaluate:

1. Are schema changes compatible with the prior version during transition?
2. Could retries trigger duplicate notifications or payments?
3. When toggling off a feature flag, what happens to data created while it was live?
4. Who authorizes rollback, on which signals, and who notifies affected users?

Clarifying these upfront cuts risk, especially when data is hard to reconstruct.

## 7. Prioritizing Quality, Security, and Operations in the Backlog

A Product Backlog holds more than user-facing screens and APIs. It must include work that **enables sustainable value delivery**.

### 7.1. Viewing Items Through Value, Risk, and Dependencies

When weighing a quality item, ask:

1. **If we skip this item, what could happen to users or the organization?**
2. **Could the risk hit in the upcoming slice, or only at larger scale?**
3. **Is this mandatory for safe delivery, or an optimization deferrable for later?**
4. **Can we test a small piece to cut uncertainty before full investment?**
5. **Will skipping it now create major dependencies or rework cost later?**

A flaw exposing other users’ data usually must be fixed before opening to real users. Conversely, shaving load time down further when targets are already met can wait behind more pressing needs. **No fixed ranking formula fits every product.**

### 7.2. Illustrative Balanced Backlog for Registration

| Backlog Item | Type | Expected Outcome | Completion Evidence |
| --- | --- | --- | --- |
| Learner registers for an open workshop | Functional slice | Learner completes main flow independently | End-to-end behavioral and data tests |
| Prevent overbooking under concurrent requests | Business/quality rule | Zero confirmed registrations beyond capacity | Concurrency tests, storage constraints |
| Only owner may cancel registration | Story-embedded security | Cannot alter another person’s records | Multi-account authorization tests |
| Add metrics and alerts for registration errors | Operational capability | Team detects and responds to incidents early | Event checks, alert routing, runbook |
| Peak-load capacity investigation | Spike | Understand latency limits and bottlenecks | Load test report, metrics, next decision |
| Test registration data restore | Operational capability | Proven accurate data restoration | Restore drill and consistency check |
| Improve workshop search filters | Functional/usability | Learners find relevant events faster | Usage observation, task testing |

If quality and operational items get hidden as “internal chores done in spare time,” product leads misjudge true delivery capacity. Explain **the value or risk each addresses** so they are prioritized alongside features.

### 7.3. Do Not Turn Every Small Check into a Separate Story

Some requirements belong straight inside the user story and DoD. If a team splits “authorization,” “testing,” “security,” and “logging” into tasks always done after marking a story Done, it creates many “finished” tickets without a usable-quality Increment.

Split out items only when work truly requires **independent planning**: building shared monitoring, upgrading load-testing infra, running restore drills, or fixing an existing flaw. For essential security and quality behavior of a new story, put it inside **that story’s own definition of completion**.

## 8. Slicing Functionally Without Dropping Quality

Incremental delivery brings a temptation: “This Sprint we build UI, next Sprint we add auth checks, end of project we add alerts.” That is deferring quality, not slicing value.

A **vertical slice** should cross enough layers for users to complete a meaningful action while keeping the mandatory quality conditions for that scope.

### Example Incremental Roadmap

The stages below illustrate a learning sequence; **they do not require every team to use one-week Sprints or release publicly after every slice**.

| Slice | Delivered Value | Accompanying Quality & Security | Operations & Learning |
| --- | --- | --- | --- |
| **1. Basic registration** | Eligible learner registers for an open workshop and sees clear outcome | Auth checks, no overbooking, data consistency, clear errors | Main-flow logs/metrics, incident disable switch, end-to-end tests |
| **2. View and cancel** | Learner manages their own registration | Cannot view/cancel others’; safe spot release; concurrency checks | Track cancellation error rate, verify audit trail |
| **3. Notifications & dependencies** | Send confirmations/reminders per policy | No data leaks; prevent duplicate/wrong sends; email failure keeps booking intact | Queue monitoring, controlled retries, alerts on sustained failure |
| **4. Scale load** | Serve larger learner cohorts | Verify latency, reliability, and agreed limits | Load testing, capacity review, recovery drill, controlled scaling |

Each slice carries **criteria matched to the risk of its exposed scope**. If cancellation and refunds open in slice one, their controls must live in slice one—never excuse it with “we’ll add security in slice three.”

### Combining All Three Dimensions in One Increment

~~~mermaid
flowchart TD
    A["Select valuable user outcome"] --> B["Identify quality, security, and ops risks"]
    B --> C["Write acceptance criteria + DoD + release conditions"]
    C --> D["Slice vertically and put needed work in backlog"]
    D --> E["Build, test, and integrate"]
    E --> F{"Does evidence meet agreed criteria?"}
    F -->|"No"| G["Fix defects or adjust unreleased scope"]
    G --> E
    F -->|"Yes"| H["Deliver/release commensurate with risk"]
    H --> I["Observe, gather feedback, update backlog"]
    I --> A
~~~

Agile allows **adapting solutions and work order** on new evidence. It never allows calling unsafe work complete simply because the Sprint clock ran out.

## 9. Example Acceptance Criteria Integrating Quality and Security

For the user story “As a learner, I want to register for an open workshop so I know I can attend,” the team can establish scenarios sufficient to begin implementation:

~~~gherkin
Feature: Workshop registration

  Scenario: Eligible learner books a spot successfully
    Given learner A is logged in and eligible to register
    And workshop W has open spots
    When learner A submits a valid registration request
    Then the system records a confirmed registration
    And learner A receives a clear confirmation status

  Scenario: Two requests compete for the last spot
    Given workshop W has only 1 spot left
    When two different learners submit requests near-simultaneously
    Then total confirmed registrations do not exceed capacity
    And the unsuccessful request receives an appropriate message

  Scenario: Cannot cancel another user's registration
    Given learner A owns registration R
    And learner B has no permission to manage registration R
    When learner B sends a request to cancel registration R
    Then the system rejects the action
    And registration R's status remains unchanged
~~~

These scenarios define **verifiable business behavior**; they do not exhaust all security threats, error modes, or operational needs. The team still needs tests for unauthenticated states, duplicate submissions, database errors, and integration failures.

### Quality of Acceptance Criteria

Strong criteria include:

1. **Clear preconditions:** Users, data state, permissions, environment conditions.
2. **Observable behavior:** Request sent, response returned, state persisted.
3. **Critical failure modes:** Missing permissions, full capacity, duplicates, unavailable dependencies.
4. **Verification evidence:** Appropriate automated/manual tests, logs/metrics, or user tests.

Not everything must be written in Gherkin. Example tables, state models, flowcharts, checklists, or crisp prose work just as well if all sides agree on meaning and verification.

## 10. Definition of Done Must Protect Increment Delivery

DoD is a transparent agreement on quality required before part of the product counts as complete. A pragmatic DoD for a development team can address:

| Check Group | Questions Before Marking Done |
| --- | --- |
| Behavior & data | Does the story meet acceptance criteria? Are data constraints and critical errors handled? |
| Integration | Is code integrated into the shared branch? Do dependencies follow agreed contracts? |
| Testing | Have risk-appropriate automated and manual checks passed? Any unresolved critical defects? |
| Security | Are access permissions and inputs checked? No exposed secrets? Relevant security requirements verified? |
| Usability | Are main flows and error messages clear and accessible to target users? |
| Operations | Are needed logs/metrics, error handling, and ops docs in place for the change? |
| Transparency | Are limitations, technical decisions, and handoff notes updated? |

DoD is **not immutable**. Teams raise standards as they mature, products evolve, or new risks surface. If an organization sets a shared baseline DoD, the Scrum Team must meet at least that baseline; team additions must not drop below mandatory standards.

**Do not equate “ran all tools” with “safe enough.”** A clean static scan does not verify object-level endpoint authorization; passing load tests on tiny datasets does not prove production readiness; a green pipeline does not prove business requirements were understood correctly.

## 11. Planning by Risk and Evidence Rather Than Waiting Until the End

Uncertain requirements need **early validation**, especially when decisions are costly to reverse. A compact risk table helps:

| Assumption / Risk | Consequence If Wrong | Early Action | When Are We Confident Enough? |
| --- | --- | --- | --- |
| Spot deduction stays accurate under concurrency | Overbooking, user complaints | Design invariant and concurrent transaction tests | Key race scenarios pass; error handling is clear |
| Access can be enforced per registration | Data leak or tampering | Clarify policy, write auth tests from story one | Roles, objects, and actions verified |
| Email service is reliable | Learners miss confirmations | Test timeouts/errors, define states and retry logic | Registration succeeds even when email fails; alerts set |
| Peak load targets can be met | High latency, abandoned sign-ups | Measure baseline, run representative load sample | Agreed service target met or approved mitigation plan |
| Can recover from bad release | Extended outage, corrupted data | Rehearse rollback/restore on representative scenario | Drill meets relevant recovery targets |

Not every risk needs a huge research phase. Use **timeboxed spikes**, prototypes, small data models, automated tests, or isolated trials. A spike’s output should be **decisions and evidence**, not a vague promise that “it’ll probably work.”

### When Constraints Conflict

Sometimes “respond below a very low threshold” clashes with “run thorough validation and full audit logging”; or “log details for debugging” clashes with “never log sensitive data.”

The team should:

1. Clarify **the intent behind each requirement**, not just literal wording.
2. Distinguish **mandatory rules** (e.g., proper authorization) from **negotiable targets** (e.g., unvalidated latency goals).
3. Seek technical designs reducing conflict: log sanitized events; optimize auth checks; offload non-blocking work asynchronously.
4. Where trade-offs remain, present options, impacts, and evidence to **decision owners**; log the decision and review condition.

Agile enables adapting choices, yet **never grants license to silently drop security, privacy, or established commitments**.

## 12. Embedding Requirements into Sprint Plans, Flow, and Releases

### 12.1. With Scrum

The Product Owner clarifies value and orders the Product Backlog; Developers analyze feasibility, risks, and work needed to create an Increment meeting DoD. During Sprint Planning, the Scrum Team defines a Sprint Goal and picks an approach matching current capacity.

For example, if the Sprint Goal is **“Learners register for a workshop and see reliable status”**, Developers should not pull only UI and basic API into the Sprint Backlog while deferring concurrency control and authorization to next Sprint. Those controls are part of delivering the feature safely.

If severe new risks surface mid-Sprint, the team collaborates with the Product Owner on scope and plan while keeping the Sprint Goal as anchor. Work is inspected transparently; **never lower DoD just to make reports look good**.

### 12.2. With Kanban

Visualize every step required for an item to truly finish: clarification, implementation, review, appropriate testing, operational verification, delivery readiness. Define explicit entry/exit policies and WIP limits per state.

A board with just “Coding” and “Done” hides queues for security reviews or deployment approvals. Tracking **cycle time** and work item age reveals where work stalls. Lowering WIP creates capacity to finish quality items rather than starting too many half-baked features.

### 12.3. With XP and Engineering Practices

Automated testing, refactoring, continuous integration, simple design, and rapid feedback let teams introduce small changes safely while managing risk. Good engineering must pair with **the right test questions**. Happy-path tests never replace authorization, concurrency, or integration-failure checks.

### 12.4. With Release Planning

View planning as a chain of choices:

**Target user outcome → constraints and risks → slices and backlog → DoD → release conditions → live observation → reprioritization.**

Ending a Sprint does not automatically mean opening features to all users. A DoD-compliant Increment may be tested or released to a limited group, while public launch depends on readiness, policy, and risk.

## 13. Measuring Flow, Reliability, and Value Together

Tracking only completed stories or velocity lets teams speed up feature output while quality and operational debt pile up. Monitor a balanced set of indicators.

| Perspective | Suggested Metric or Signal | Avoiding Misinterpretation |
| --- | --- | --- |
| **Workflow** | Lead time, cycle time, WIP, throughput, review/test wait time | Align start/end definitions; never use item counts to measure individual output |
| **Quality** | Escaped defects, data bugs, rework rate, flaky/broken tests | Look at impact and trends; low bug counts can reflect weak observation |
| **Security** | Auth flaws found, risk remediation time, relevant check coverage | Never treat “0 alerts” as proof of absolute security |
| **Operations** | Success rate, latency, incident detection and recovery times | Measure critical flows; separate alert noise from real issues |
| **Value** | Valid registration completion rate, reduced support load, user sentiment | Do not equate high clicks or deploys with real value |
| **Adaptability** | Time from spotting a risk to verification or decision | Speed without evidence is not better |

An interpretation example: if cycle time shrinks while escaped defects and recovery times rise, check whether quality steps are being bypassed or piling up in hidden queues. If incidents drop after adding tests and observability, that is encouraging, though traffic shifts, work mix, and reporting changes must also be weighed.

**Metrics serve learning and decisions**, never individual rankings. A team finding more vulnerabilities via better testing is not automatically less secure than one finding nothing.

## 14. Seven-Step Practical Workflow

### Step 1. Choose a Value Flow and Usage Conditions

Write a user story or concrete outcome description; identify user segments, devices, data, load, peak hours, and key dependencies. Example: an eligible learner registers for an open workshop and receives clear status.

### Step 2. Ask “What Must Stay True?” and “What Could Break?”

Identify data invariants, access permissions, usability needs, response times, integration failures, detection, and recovery. Bring the right experts together, especially when changes touch sensitive data or external teams.

### Step 3. Turn Requirements into Verifiable Conditions

For each requirement, record conditions, behavior, acceptance levels, evidence, and who confirms it. If data is lacking to set a threshold, create a baseline-measurement or experiment item rather than inventing numbers.

### Step 4. Allocate Across Story, DoD, Supporting Backlog, and Release Criteria

Behavior-specific rules go into acceptance criteria; shared standards go into DoD; foundational capabilities or unresolved risks become prioritized backlog items; rollout constraints enter release criteria and operational plans.

### Step 5. Slice Vertically for Usability and Verification

Pick the smallest scope creating value while preserving mandatory safety checks. If full capacity is not ready yet, **narrow the user or feature scope**, never strip essential controls.

### Step 6. Integrate, Test, Observe, and Rehearse Appropriately

Execute functional, security, load, or recovery checks commensurate with risk. For major changes, prepare alerts, runbooks, rollback, and data checks before expanding rollout. Record evidence and unverified limits.

### Step 7. Evaluate Outcomes and Adjust the Backlog

Once real users interact with it, observe performance, errors, behavior, and impact. Update priorities: add controls, refine UX, pay down technical debt, or drop low-value approaches. Keep updates anchored to clear owners and rationale.

## 15. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Writing “fast, secure, stable” with no further definition | Impossible to verify or agree on acceptance | Specify conditions, behavior, targets, and how evidence is collected |
| Waiting until project end to check security and load | Late discovery, costly fixes, delayed launches | Surface risks early, verify slice by slice |
| Burying all quality work in an unprioritized epic | Critical work delayed indefinitely | Embed into stories/DoD or backlog items with clear value and risk |
| Marking Done as soon as coding finishes | Unintegrated or unsafe Increment | Uphold clear, verifiable DoD |
| Claiming “Agile means no documentation” | Ops context, permissions, and decisions get lost | Record just enough: criteria, boundaries, decisions, runbooks, evidence |
| Forcing one uniform threshold on every risk | Ignores context, severity, and cost | Tailor thresholds by service, user segment, and impact |
| Relying solely on scan outputs as security proof | Misses business-logic and object-auth flaws | Combine threat analysis, reviews, and behavioral testing |
| Looking only at average latency | Hides slow tail requests and peak-hour failures | Inspect distributions, load, error rates, and representative scenarios |
| Building dashboards with no alert responder | Incidents get logged while nobody acts | Define owners, thresholds, alert channels, and runbooks |
| Having backups never tested via restore | Unknown if data actually recovers cleanly | Run drills and verify consistency by risk level |
| Forcing scheduled launch despite failing safety checks | User harm and costly cleanup increase | Negotiate reduced scope or delay launch; never hide risks |
| Treating quality as “QA’s job,” security as “security’s job,” ops as “ops’ job” | Fragmented decisions, slow response | Collaborate across roles with clear specialist boundaries |

## 16. Reusable Slice Planning Template

This template helps teams place quality, security, and operational requirements **right beside user value**, instead of tacking them onto the end.

~~~text
SLICE NAME:
USERS / VALUE TO DELIVER:
USAGE CONDITIONS & SCOPE:

CORE BEHAVIOR & ACCEPTANCE CRITERIA:
- Success cases:
- Invalid / critical error cases:

QUALITY REQUIREMENTS:
- Correctness / consistency:
- Usability / accessibility:
- Load & response time:
- Verification evidence:

SECURITY & PRIVACY REQUIREMENTS:
- Data, actors, permitted access:
- Key risks & required controls:
- Verification evidence:

OPERATIONAL REQUIREMENTS:
- Events / metrics / alerts:
- Dependency failures & recovery:
- Runbook / owner:
- Release conditions:

UNVERIFIED ASSUMPTIONS:
- Smallest experiment to validate:

MANDATORY CONSTRAINTS TO PRESERVE:
BACKLOG ITEMS / DEPENDENCIES:
APPLICABLE DEFINITION OF DONE:
AUTHORIZED SIGN-OFF OWNER:
POST-DELIVERY OBSERVATIONS:
DECISION & NEXT REVIEW DATE:
~~~

Tailor the template **to risk level**. A low-impact UI label needs far less overhead than changing authorization or payments. Less paperwork, however, never justifies skipping necessary controls.

## 17. Applied Exercise

**Context:** A team is building a feature for learners to download course completion certificates. Stakeholders want to launch in two weeks. The first version lets users click **Download Certificate** to generate and return a PDF.

Plan the first slice using these questions:

1. **User value:** Who may download certificates, what makes them eligible, and what result should they see?
2. **Correctness:** Could a certificate be generated by mistake for an incomplete learner? How is input data verified?
3. **Security/privacy:** If a learner changes a certificate ID in the URL, can they download someone else’s PDF? Which data may appear in the file and logs?
4. **Quality:** If PDF generation takes too long or fails, what status does the user see? Which latency threshold must be measured before committing?
5. **Operations:** How does the team spot generation failure rates? Are there resource limits, retry mechanisms, and fallback handling if the PDF service goes down?
6. **Backlog:** What belongs in story acceptance criteria, what in DoD, and what needs a spike or separate enabling item?
7. **Release:** If PDFs generate cleanly yet authorization tests fail, should it open to all learners just to hit the date? How can scope or plans adjust?

### Suggested Approach

A valuable first slice is **a course-completing learner downloads their own certificate**, showing accurate data, safe delivery, and clear error status. Backend authorization and completion eligibility checks are essential in slice one—never defer them to a “later security phase.” If PDF generation performance is unknown, run a small load check to measure baseline first, then agree on targets; if async generation is needed, clarify readiness states and avoid sending wrong files. Error observability, resource caps, and incident response should match the exposed scope. If authorization controls fail, fix them or hold launch; continue testing in safe environments rather than exposing learners to risk.

## 18. Takeaways and Self-Check

**Key point:** In Agile development, quality, security, and operational requirements are part of product value, **not leftover chores after features are done**. Teams uncover them with stakeholders, convert vague ideas into verifiable conditions, and embed them in acceptance criteria, Definition of Done, backlogs, and release plans. Every Increment needs scope tight enough for early delivery **and** quality suited to the exposed scope.

Self-check:

1. Why is a user story “register for workshop successfully” incomplete without specifying what happens when two requests compete for the last spot?
2. Rewrite “the service must be fast and stable” into two verifiable requirements, specifying measurement conditions.
3. What distinguishes **acceptance criteria**, **Definition of Done**, and **release readiness**?
4. Where in a new story’s plan should a flaw allowing reading another user’s data be addressed?
5. Why does “having backups” fail to prove a system meets RTO and RPO?
6. When do you create a separate technical backlog item versus putting a quality requirement inside the current story?
7. Why can load testing on unrepresentative data lead to bad decisions?
8. Through what distinct mechanisms do Scrum, Kanban, and XP support these requirements?
9. If an Increment meets functional checks yet fails DoD, how should the team handle and report it?
10. What measurements distinguish “shipping code faster” from “users receiving more reliable value”?

Before declaring a slice ready, answer three questions: **“What can users do?”, “What evidence shows it is accurate and safe enough?”, “If an incident occurs post-delivery, who detects it and how is it recovered?”** Answering all three is the bedrock of responsible adaptive development.
