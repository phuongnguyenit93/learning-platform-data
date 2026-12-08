# Defining Quality Targets From Needs and Risk Levels

## Learning Objectives

After this lesson, you will be able to:

1. Explain why **quality targets** must derive from user needs, product goals, obligations, and real risks, rather than a default testing checklist alone.
2. Distinguish **functional quality**, non-functional quality attributes, **acceptance criteria**, **Definition of Done**, service level indicators/objectives, and release criteria.
3. Identify **risk scenarios** including cause, unwanted event, impact, likelihood, evidence, and unknowns; and prioritize mitigation with clear rationale.
4. Translate vague demands like "fast", "secure", "stable", and "easy to use" into **verifiable conditions** with scope, thresholds, environments, data, and measurement methods.
5. Design a testing and quality-evidence strategy **proportional to risk**, while preserving mandatory security, legal, data, and quality requirements.
6. Collaborate with Product Owner, Developers, testers, operations, and stakeholders to decide whether to **proceed, narrow scope, run controlled experiments, or hold release**.

## 1. Quality Is Fitness for Purpose, Not Just "Fewer Bugs"

A product can pass every unit test and still fail to serve users: buttons are hard to find, responses are too slow, data belongs to the wrong account, or services break under peak demand. Conversely, a product promoted as "highest quality" that takes too long building unnecessary perfection can miss the window to create value.

In Agile development, quality should be understood through **outcomes the product must deliver** and **risks that must be controlled** at delivery time:

- **Right need:** Users solve a real problem, not merely receive coded functionality.
- **Right behavior:** Business outcomes and critical exception cases work as agreed.
- **Sufficiently safe:** Does not introduce unacceptable risk to access control, data, transactions, or mandatory obligations.
- **Sufficiently reliable and usable:** Users can complete tasks under confirmed operating conditions.
- **Operable and adaptable:** The team can observe errors, handle incidents, maintain, and adapt as new knowledge arrives.

> **Core principle:** Do not ask "How much quality is enough?" in isolation. Ask **"Who needs what, what harm occurs if it fails, and what evidence shows the quality level is met?"**

### Opening Example

An online learning platform has a **"Resume learning"** feature. Learners want to reopen their most recent lesson, the business wants higher return-to-study rates, and operations wants to avoid lost-progress bugs.

Writing only "Feature works well" invites conflicting interpretations:

- Learners: clicking the button opens the **right lesson** without searching.
- Support: when no progress exists, the system must **state so clearly** instead of returning misleading messages.
- Engineering: data must belong to the **right account**, access permissions are enforced server-side, and failed requests never drop progress.
- Operations: signals exist to detect progress read/write failures and assist affected users.

Quality targets must include conditions tailored to **each need and risk impact**, not a generic slogan.

## 2. Continuous Quality Is Not End-Loaded Testing

**Continuous quality** is how the entire team builds, verifies, and observes quality **throughout** requirements understanding, design, development, integration, release, and operations.

This aligns with Agile values:

- **Collaboration** to clarify needs and examples before writing too much code.
- **Incremental delivery** where every slice is usable and meets quality standards.
- **Early feedback** via tests, reviews, integration environments, and users.
- **Adaptation** of needed quality checks when new risks or knowledge emerge.
- **Continuous improvement** of the delivery system rather than merely adding test counts.

### Quality Feedback Loop

~~~mermaid
flowchart TD
    N["User needs + product goals"] --> R["Identify risks and constraints"]
    R --> Q["Express verifiable quality criteria"]
    Q --> P["Select design + fitting verification strategy"]
    P --> T["Build Increment and gather evidence"]
    T --> G{"Meets quality and usage conditions?"}
    G -- "Not yet" --> A["Fix bugs, reduce scope safely, or clarify requirements"]
    A --> Q
    G -- "Met" --> D["Deliver/deploy per policy"]
    D --> M["Observe operations and feedback"]
    M --> R
~~~

The diagram does not imply every change must pass through one manual approval chain. Steps can occur concurrently and iteratively. A security flaw found in production requires **immediate** response rather than waiting for Sprint end or a scheduled meeting.

## 3. Distinguishing Quality Requirement Layers and Evidence

The terms below are related but **cannot be used interchangeably**:

| Concept | Question Answered | Example for "Resume Learning" |
| --- | --- | --- |
| **Need / outcome** | What result does the user or organization want to achieve? | Learners quickly find their lesson again and trust progress is saved accurately. |
| **Functional requirement** | What behavior must the system perform? | Return the most recent eligible lesson for the logged-in account. |
| **Quality attribute** | How fast, secure, reliable, or usable must the behavior be? | Cannot read another account's data; responds quickly enough under defined conditions. |
| **Acceptance Criteria** | For a specific backlog item, what examples confirm expected behavior? | If the newest lesson's access expired, do not open it unauthorized. |
| **Definition of Done (DoD)** | What shared quality criteria qualify product work as a completed Increment? | Integrated, appropriate tests pass, complies with shared product standards. |
| **Service Level Indicator (SLI)** | What actual measurement reflects service quality? | Ratio of valid progress-read requests succeeding. |
| **Service Level Objective (SLO)** | What target level is desired for that indicator in a scope/window? | A target success ratio within a defined observation period. |
| **Service Level Agreement (SLA)** | Are there service obligations agreed with stakeholders? | Contractual commitments, if the organization genuinely has them. |
| **Release criteria** | Can this version go to users, under what conditions and scope? | DoD met, safe migration and recovery, monitoring ready, mandatory approvals obtained. |

**SLIs, SLOs, and SLAs** are helpful when a product requires service-level management; **Scrum does not require every backlog item to have its own SLO or SLA**. Never fabricate thresholds or contractual obligations without an authoritative source.

### Acceptance Criteria and Definition of Done Are Not Identical

Acceptance criteria describe **item-specific behavior**. DoD is **a shared description of the Increment's state when it meets product quality standards**.

A story may pass its main flow yet **fail DoD** if changes are unintegrated or miss mandatory security checks. Conversely, a green pipeline and DoD compliance do not automatically prove a feature solves **the right user problem**: feedback and outcome evaluation are still needed.

## 4. Finding Quality Needs From the Right Sources

To determine needed levels, the team should listen across **multiple perspectives**:

| Information Source | Practical Question | Artifacts / Traces Produced |
| --- | --- | --- |
| **End users** | When do they need the feature? What erodes their trust? | Usage scenarios, feedback, impact-based priorities. |
| **Product Owner / product management** | What is the Product Goal? Which value slice comes first? | Expected outcomes, Product Backlog, value hypotheses. |
| **Developers / architecture** | What current system constraints exist, what is hard to change? | Dependencies, assumptions, design and data risks. |
| **Testers / quality specialists** | What behaviors can fail, how to detect early? | Boundary examples, test strategy, evidence gaps. |
| **Operations / customer support** | When errors occur, who knows, who is affected, how to recover? | Runbooks, monitoring signals, recovery plans. |
| **Security / legal / compliance where applicable** | Which obligations and risks cannot be ignored? | Control requirements, needed reviews, and decision authorities. |
| **Product data / past incidents** | Which errors recur? Where do users drop off? | Evidence, baselines, root-cause groups to investigate. |
| **Partners or dependent systems** | What API contracts, limits, and failure modes are known? | Contract tests, compatibility mechanisms, fitting retries and timeouts. |

There is no need to invite everyone to every meeting. Use **short risk-focused discussions**, record needed decisions, and clarify accountability.

### Turning Vague Statements Into Useful Questions

| Initial Statement | Follow-Up Questions Needed |
| --- | --- |
| "The screen must be fast." | Which users, which action, which device/network, measured from where to where, what threshold is acceptable? |
| "It must be secure." | What assets need protection, who is allowed to do what, which specific threats and controls apply? |
| "Must never lose data." | Which data, and during network failure or retries what are the write/recovery rules? |
| "Available 24/7." | Service scope, support schedule, availability requirements, maintenance, and dependency outage behavior? |
| "Easy for everyone to use." | Which user groups, devices, accessibility aids, and tasks need measuring? |
| "Infinitely scalable." | Capacity, load, growth horizon, budget limits, and known risks? |

User demand is vital, yet **insufficient on its own to define minimum safety standards** where unacceptable obligations or risks exist. The team must combine both.

## 5. Quality Dimensions to Consider by Context

Not every system needs equal investment in every attribute. Use the following categories as a **map for asking questions**, not a mandatory checklist to generate 50 targets.

| Quality Dimension | Situations to Watch | Evidence Examples |
| --- | --- | --- |
| **Functional suitability / correctness** | Selecting right lesson, right enrollment rules, accurate calculations. | Acceptance tests, business examples, data reconciliation. |
| **Security / privacy** | Preventing cross-account reads, data leaks, privilege abuse. | Server-side authorization tests, design review, access controls, fitting audits. |
| **Reliability / resilience** | Flaky networks, partner outages, retry handling, recovery. | Timeout checks, appropriate failure injection, recovery capability. |
| **Performance efficiency** | Slow responses causing user abandonment. | Latency percentiles under defined load and environment. |
| **Usability / accessibility** | Learners cannot find button or operate via keyboard. | Usability tests, applicable accessibility criteria, testing with representative users. |
| **Compatibility / interoperability** | API changes breaking older clients. | Contract tests, version and integration environment tests. |
| **Maintainability / testability** | Slow bug fixes, duplicated rules, or single-person knowledge silos. | Useful unit/integration tests, code reviews, safe modifiability. |
| **Observability / operability** | Incidents happen without knowing who is impacted. | Metrics, secret-free logs, traces, runbook drills. |
| **Portability / deployability** | Environment shifts, risky rollbacks/migrations. | Config checks, migration tests, safe deployment procedures. |
| **Data integrity / consistency** | Duplicate, out-of-order, or lost progress writes. | Idempotency, concurrency, reconciliation, and data recovery tests. |

These categories overlap. **Data integrity** touches correctness, reliability, and security simultaneously. Do not create duplicate documents just because one risk wears three labels.

## 6. Risk Analysis: What Could Happen and With What Impact?

A **quality risk** is the possibility of an unwanted event or condition affecting users, the product, or the organization. A **risk scenario** can capture these elements:

1. **Asset or need to protect:** e.g., each account's learning progress.
2. **Cause / trigger condition:** unpartitioned session cache, two near-simultaneous write requests, partner API outage.
3. **Unwanted event:** returning wrong progress, overwriting valid data, or reporting saved when storage failed.
4. **Impact:** personal data exposure, lost learning effort, increased support load, breached obligations.
5. **Likelihood:** assessed from data, mechanisms, and uncertainty; not gut feeling alone.
6. **Detection and response:** tests, monitoring, alerts, recovery, blocking release, or limiting rollout.
7. **Residual risk:** after controls, what remains unknown or unverified?

### Example Initial Risk Table

| ID | Risk Scenario | Potential Impact | Signals / Evidence to Gather | Initial Control Direction |
| --- | --- | --- | --- | --- |
| R1 | Account B reads A's progress upon session switch | Privacy and trust breach | Authz, cache, late-request tests | Enforce permissions server-side; test session switching and direct API access |
| R2 | Resent progress-save request writes out of order | Lost/reverted learning progress | Retry, concurrency, and version-rule tests | Define idempotency/conflict rules per business logic; protect data |
| R3 | Home page loads slowly on weak networks | Learners struggle to find lessons, abandon flow | Observe on representative device/network, latency percentiles | Measured optimization, clear fallback, fitting payload sizes |
| R4 | Progress-read API stops responding | Learners cannot resume, support spikes | Error/timeout rates, dependency failure simulation | Timeouts, accurate messaging, recovery/monitoring |
| R5 | "Resume learning" button is keyboard-inaccessible | A user group is locked out of the flow | Accessibility, keyboard operation, user feedback checks | Confirmed accessibility criteria and tests |

These are **hypothetical risks in a learning example**. Do not treat the table as an audit finding or conclude real bugs exist in a specific system.

## 7. Prioritizing Risks: Impact, Likelihood, and Uncertainty

Not every risk needs the same testing volume, yet a **mandatory requirement** must never be "ranked low" to be ignored.

### 7.1. Illustrative Qualitative Scale

| Level | Impact | Likelihood |
| --- | --- | --- |
| **Low** | Minor inconvenience, easy workaround, few users affected | Rare given current mechanisms and evidence |
| **Medium** | Hinders a key task, requires support/recovery | Known trigger exists but is uncommon |
| **High** | May expose data, lose data, block usability, or violate key obligations | Signs of recurrence or mechanism makes error easy to trigger |

This is not an exact statistical probability scale. When data is missing, write **"unknown"** rather than forcing a fake precise number.

### 7.2. Priority Discussion Matrix

| Likelihood \ Impact | Low | Medium | High |
| --- | --- | --- | --- |
| **Low** | Monitor within scope | Targeted checks | Thorough analysis and fitting safety measures |
| **Medium** | Proportional checks | Prioritize investigation/control | High priority, strong evidence pre-release |
| **High** | Improve detection and reduce defects | High priority | Control/block unacceptable risk |

**Matrix limitation:** "High/medium/low" are **qualitative ordinals**; multiplying two representative numbers does not create probability, monetary loss, or objective ranking. Two risks in the same cell may require very different handling.

### 7.3. Three Additional Factors to Include

- **Detectability:** Is the bug easily spotted before affecting users, or hidden for weeks?
- **Recoverability:** If it occurs, can the team roll back, reconcile, and restore data?
- **Assessment certainty:** Is the scenario reproduced or merely assumed, lacking telemetry or with unclear partner behavior?

A risk with **unknown likelihood but irreversible impact** may demand an immediate spike, test, or preventive control rather than being brushed off because logs show no errors yet.

### 7.4. Distinguishing Severity and Priority

**Severity** describes the consequence if the bug happens. **Priority** describes handling order given risk, obligations, affected users, and remediation feasibility. They relate but are not synonymous.

A visible UI flaw may be fixed early because it affects many users; a vulnerability with catastrophic consequences may block release even if rarely reproduced.

## 8. From Vague Requirements to Verifiable Quality Conditions

A useful quality target should specify:

1. **Object or flow** to protect.
2. **Usage conditions or failure scenarios** to examine.
3. **Observable behavior/outcome**.
4. **Threshold or acceptance criteria**, when grounded.
5. **Environment, data, and measurement/test method**.
6. **Mandatory exceptions or constraints**, including what disqualifies Done.
7. **Decision source and accountable person** confirming the target.

### Sentence Template

> **Under [representative conditions], when [user/system] performs [action], [required result] and [what must not happen]. Verified by [test/data/observation], in [scope or environment], against [agreed target].**

Not every requirement needs numbers. "Prevent account B from reading A's private data" is a security condition testable across defined scenarios, without inventing a "99.9% of requests do not leak data" target.

### Transforming Examples

| Vague Phrasing | More Verifiable Phrasing |
| --- | --- |
| "Open the right lesson." | For an authenticated account, consider only records belonging to that account and eligible courses; if no valid record exists, return a clear status without opening another user's data. |
| "Don't lose progress." | Under defined retry and network-drop cases, never confirm save success before server acceptance; confirmed records are never overwritten against rules. |
| "Fast UI." | Using agreed device, dataset, and network profiles, measure time from action to usable content display; evaluate latency percentiles against approved targets. |
| "Run reliably." | Under selected dependency failures, the service times out/falls back cleanly, avoids displaying wrong data, and emits signals for operations detection. |
| "Accessible." | Critical actions work via keyboard, control states are conveyed, and focus order is understandable per applicable standards. |
| "Maintainable." | Another developer can run tests, locate rules, and modify a slice with review without needing one lone expert for routine steps. |

**Acceptable** levels must stem from needs and risks, not arbitrary overly specific thresholds.

## 9. Quantitative Requirements: State Both Measurement Method and Numeric Limits

Attributes like latency, availability, or sync lag often require thresholds. A standalone number is not enough.

### 9.1. Conditional Performance Example

Instead of:

> "API returns results under 500 ms."

Propose a draft **needing confirmation**:

> "In measurements on a representative environment, with agreed production-scale data and normal progress-read load, **95% of valid requests** to the latest-lesson API have server response time no greater than **600 ms**, measured over a test window with sufficient samples. Error and retry cases are measured separately."

**600 ms and the 95th percentile are illustrative numbers only**, not standards of Scrum, Agile, or any specific platform. They must be evaluated from user needs, baselines, resource costs, and real operational goals.

Questions still to ask:

- Measuring **server latency** or **user-perceived content display time**, including network and rendering?
- Does the load reflect peak hours and realistic user distribution?
- Does the dataset include accounts taking many courses with long histories?
- What are the confidence level, sample size, and percentile calculation method?
- Are timeout failures separated from successful latency metrics to prevent artificially rosy numbers?

### 9.2. Reliability and Availability Example

Instead of:

> "The system must be online 100%."

Clarify which service, what time window, which request types count as successful, maintenance scope, and measurement method. If the organization uses SLOs, agree on corresponding **SLIs, measurement windows, and targets**.

Do not assume an availability level just because "big services have to be like that." A higher target can require redundant architecture and heavy cost; conversely, services handling critical data may demand stricter risk limits.

### 9.3. Distinguishing Targets From Evidence

A threshold written in a document is a **target**. Running a load test on an unrepresentative developer laptop does not prove the system meets the target in production. Be transparent about **environment, load, configuration, sample size, tools, and measurement limits**.

## 10. Functional Correctness and Data Integrity Requirements

Business quality often hinges on rules that cannot be verified just by a screen "looking right."

### Four Rule Layers for "Resume Learning"

1. **Identity:** Read data for the authenticated account, not a free-form `accountId` supplied by the client.
2. **Authorization:** Only allow opening lessons the user still has access to; re-checking permissions at open time may be required.
3. **Selection correctness:** Define "most recent" by which data, whose timestamp is authoritative, and tie-breaking rules.
4. **Write integrity:** Resent requests or near-simultaneous updates from two devices must follow confirmed rules.

### Questions That Must Be Verified

- A user is studying a lesson not yet synced: display **saved** or **unconfirmed**?
- Server receives an older request after a newer one: may progress roll backward?
- If access to a lesson expired, does the system pick the next eligible lesson or prompt re-selection?
- Records with identical save timestamps: does a precedence rule resolve them?
- If a dependent service fails, does the app show "never studied" or an unable-to-load state?

Teams **must not invent business rules** just to make tests pass. Present examples and confirm with the accountable decision-maker.

### Idempotency Does Not Mean Ignoring Every Duplicate Request

An operation is **idempotent** when repeating the same request under defined semantics causes no unintended state change. Yet using idempotency keys, version checks, or merge rules depends on the system.

For progress saving, check:

| Scenario | Quality Question |
| --- | --- |
| Client resends request after timeout | Does it create duplicate progress or misleading success messages? |
| Laptop and phone update simultaneously | Does old data overwrite newer data? |
| Request succeeds but response is lost | Can the client safely retry? |
| Lesson or course access was just revoked | Does the server still permit unauthorized updates? |
| Request contains malformed data or missing fields | Does the system reject safely and emit appropriate signals? |

These risks require explanation through **examples and tests**, not slogans like "never lose data."

## 11. Security and Privacy Are Non-Negotiable Quality Conditions

When a product handles learner or organizational information, access-control flaws can be severe even if probability across a few tests seems low.

### Conditions to Address From the Start

- **Authentication:** Authoritative identity source, session lifecycle, and appropriate access controls.
- **Authorization:** Not merely hiding UI buttons; server-side APIs and data layers must block unauthorized access.
- **Data isolation:** Prevent cross-account or cross-tenant reads/writes.
- **Data transit and storage:** Protect data per product/organizational rules and applicable obligations.
- **Logs and telemetry:** Never log tokens, secrets, or excessive personal data.
- **Abuse and failure:** Test tampered requests, expired sessions, late requests, replays, and anomalous inputs proportionally to risk.
- **Permission changes:** When course access is revoked or accounts switch, can caches/sessions serve stale data?

### "Zero Security Bugs in Testing" Is Not Absolute Proof

A test suite only covers paths someone anticipated. Teams need **proportional threat modeling, independent review when risk is high, authorized boundary testing, and monitoring**. When specialized assessments or approvals are required, never skip them because a Sprint is ending.

Never set a target like "accept 1% of requests reading the wrong account" to optimize speed. Risks violating rights and obligations carry **different acceptance thresholds** than low-impact UI glitches.

### Distinguishing Controls From Evidence

**Control:** API authenticates identity from session and checks permissions before returning progress.

**Evidence:** Integration/security tests for cross-account access, session switches, revoked access; design review and operational signals per policy.

Never claim "security is done" just because an `if` check was added without verifying real execution paths.

## 12. Reliability, Recovery, and Dependency Failures

A product must not only work when every service is healthy. Required quality also depends on **what users need when a component fails**.

### Four Failure Scenarios

| Event | Hazard | Potentially Required Behavior |
| --- | --- | --- |
| Progress-read API times out | Learners cannot resume; app may freeze | Wait limits, appropriate error feedback, and controlled retry |
| Progress save fails | Lost learning effort, false confirmation | Never report saved before confirmation; emit support signals |
| Flaky network | Duplicate requests or out-of-order responses | Retries and ordering handled per confirmed rules |
| Authorization service unavailable | Risk of granting wrongful lesson access | Never guess permissions from untrusted data; apply safe fail-closed behavior per policy |

**Fallback** does not always mean letting users proceed. When authorization cannot be verified, the app may need to **deny safely** instead of exposing sensitive data.

### Recovery Targets Must Reflect Consequences

Ask:

- How long an outage is tolerable before severe impact hits?
- Is any data loss tolerable, or which data **cannot** be lost?
- Which backup/restore, rollback, or reconciliation mechanisms have actually been rehearsed?
- Do dependent systems have timeout, retry, and load-shedding contracts?
- Can support identify affected users to reach out and recover?

Targets like **Recovery Time Objective (RTO)** or **Recovery Point Objective (RPO)** should only be defined when context warrants and someone validates them. An RPO of zero does not become feasible if architecture and operations do not support it.

## 13. Usability and Accessibility

A product with sound logic still fails its purpose if users cannot complete the task.

### Example Needing Clarification

> "Learners easily find the lesson they were studying."

To turn this into verifiable quality conditions, define:

- **User groups:** New learners, multi-course learners, assistive technology users.
- **Task:** Log in → find button → open the right eligible lesson.
- **Context:** Phone, desktop, network speed, screen sizes.
- **Success:** Users find the feature and understand empty-progress or error states.
- **Barriers:** Hidden buttons, unclear wording, wrong focus, confusing error messages.

### Fitting Verification Approaches

| Risk | Checks You Can Run |
| --- | --- |
| Cannot find "Resume learning" button | Usability testing with real tasks and representative users |
| Unusable via keyboard | Check focus order, control activation, and conveyed state |
| Screen reader misunderstands button name | Check labels, semantic structure, and assistive tools where appropriate |
| Users confuse "no progress yet" with "network error" | Test messages for both states with clear examples |
| Poor-network experience | Test loading, timeouts, and recovery under selected profiles |

When **mandatory accessibility standards** exist from organization, law, or contract, apply those exact standards and matching verification methods. Do not substitute an arbitrary check for an obligation.

## 14. Selecting a Risk-Based Testing Strategy

**Risk-based testing** uses risk information to decide **what to test first, how deeply, with which test types, and what evidence is needed**. It does not mean skipping mandatory checks on seemingly low-risk areas.

### Complementary Verification Levels

| Level or Form | Suits Which Risk Types | Limitations |
| --- | --- | --- |
| **Unit test** | Record selection rules, formatting, math, pure boundary logic | Does not prove API authz or real data contracts |
| **Contract test** | API callers and providers disagreeing on fields, errors, versions | Does not replace end-to-end behavior verification |
| **Integration test** | Auth–API–database–cache interaction, idempotency, transactions | Can be slower/complex; needs reliable data and environment |
| **End-to-end test** | A few critical business journeys across real boundaries | Easily slow or flaky if covering every edge case |
| **Exploratory testing** | Unanticipated cases, unusual sequences, usability | Relies on skill and clear evidence logging |
| **Security testing / review** | Permissions, sessions, sensitive data, attack-surface changes | No single technique covers every threat |
| **Performance/load testing** | Latency, high load, resource bottlenecks | Results only represent real usage if environment and profile match |
| **Resilience/recovery testing** | Network drops, retries, partner failures, rollback and recovery | Requires safe isolation of data and service side effects |
| **Usability/accessibility testing** | Task completion and accessibility | Cannot be fully inferred from automated logic tests |
| **Production monitoring/feedback** | Risks emerging only under real data, traffic, and usage | Never replaces pre-release checks, especially for high-harm defects |

### Risk → Evidence Matrix

| Risk | Early Checks | Integration / Pre-Release Checks | Post-Release |
| --- | --- | --- | --- |
| Cross-account access | Clarify rules, test permission logic | Integration/security tests hitting API directly, session switch | Monitor anomalous signals and incident response |
| Wrong progress written on retry | Unit tests for versioning/idempotency policy | Concurrent/integration tests with DB and network faults | Reconciliation, write-error tracking, support reports |
| Slow under high load | Measure baseline, justified query tuning | Load test on representative profile | Latency percentiles, errors, real capacity |
| Unusable button | Prototype and early task trials | Accessibility checks, device trials | Feedback and task observation |
| Partner API change | Contract examples and tests | Version compatibility/integration tests | Communication error monitoring and coordination |

**Never push severe-impact bugs into production just to "measure in reality"** when safe pre-release testing options exist. Post-release observation is an **additional layer**, not permission to drop safeguards.

## 15. Choosing Test Depth and Priority Order

To allocate time wisely, the team can ask:

1. **If it fails, what is the consequence?** Data loss, unauthorized access, or blocked learning?
2. **Through what mechanism could the bug appear?** New data, race conditions, incompatible APIs, old devices?
3. **Are there fast, reliable checks that catch it early?** Unit tests, business examples, contract tests?
4. **Are checks needed at real boundaries?** Auth, database, network, older clients?
5. **If tests miss it, can we detect and recover when it happens?**
6. **What is strictly mandatory?** DoD, security, compliance, contractual commitments?

### Impact-Based Selection Examples

**Typo in a label not affecting interaction:** UI inspection and policy-appropriate review may suffice, without running a performance stress test just for a label fix.

**Changing authentication and course-access logic:** Requires design review, fitting integration/security tests, cross-account checks, and all mandatory approvals; never just unit tests on one filter function.

**Changing progress data migrations:** Requires checking old and new data, compatibility, rollback or recovery paths, and cutover conditions, since mistakes can be hard to reverse.

Quality should be managed by **what is needed to be usable and safe**, not equal test counts across every module.

## 16. Test Data, Environments, and Trustworthy Evidence

A syntactically valid test can still create a **false sense of security** if data or environment fail to reflect risk.

### Choosing Data by Scenario

For learning progress, consider a test dataset covering:

- Accounts A/B with different courses and lessons.
- Users with zero progress yet.
- Courses whose access expired after progress was saved.
- Two requests with near-identical or identical timestamps.
- Legacy migrated data alongside new data.
- Resent requests, late responses, and expired login sessions.
- Long-history data, heavy load, and dependency error states.

Never use **unauthorized** real personal data just because "testing is more accurate." Prefer synthetic or policy-compliant sanitized data; manage test accounts and environments appropriately.

### Evaluating the Environment

| Characteristic | Question to Record |
| --- | --- |
| Application versions | Are client/backend/schema compatible with production? |
| Data | Do volume and case distribution represent the risk? |
| Load | Are peaks, retries, and multi-device usage modeled as needed? |
| External services | Using mocks, sandboxes, or real partners; what does each prove? |
| Security | Are permissions, secrets, auditing, and access limits comparable? |
| CI | Are tests stable, guarded against flakiness, and tracking skipped cases? |

**Mocks are not bad**, yet all-mock tests cannot prove the system will integrate cleanly with a real API. Choose verification layers based on risk and cost, not merely which tests are easiest to write.

### A Minimal Evidence Record

~~~text
Quality concern: No cross-account progress leakage
Scenario: A logs out, B logs in on same device, stale response for A arrives late
Expected: B cannot see/read A's private progress
Verification: Auth + cache + API integration test; direct access check
Environment: Integration with production-equivalent session policy
Result: PASS/FAIL with build version and test conditions
Remaining risk: Behavior on older clients not yet checked (if applicable)
Decision owner: Quality/release authority per policy
~~~

Records should be concise and traceable. There is no need for a separate manual document per unit test; leverage existing test reports, PRs, pipelines, and decision logs.

## 17. Definition of Done and Risk-Based Release Criteria

In Scrum, the **Definition of Done (DoD)** describes the state of the Increment when it meets product quality standards. A Product Backlog Item failing DoD **cannot be considered part of a completed Increment**.

- If the organization has a mandatory DoD standard, the Scrum Team must adhere to it as a minimum.
- If none exists, the Scrum Team must define a DoD appropriate for the product.
- When multiple Scrum Teams work on one product, they must mutually define and adhere to one shared DoD.

**DoD is not a checklist relaxed arbitrarily on the last day of a Sprint.**

### Illustrative Product DoD Example

- Feature integrates with the existing product and acceptance criteria are verified.
- Mandatory tests and reviews for associated risks pass; critical failing tests are not hidden.
- Authorization, data protection, and quality obligations are satisfied.
- API/schema changes include compatibility, migration, or recovery evaluations where relevant.
- Required operational signals, docs, and support procedures are updated.

**This is only an example DoD**, not a standard checklist for every product.

### DoD and Release Criteria Are Not Synonymous

An Increment meeting DoD is a **usable product advancement**. Releasing to users may still depend on business timing, maintenance windows, contractual obligations, audits, or defined rollout conditions.

For example:

| Situation | Appropriate Status |
| --- | --- |
| Code merged yet critical authorization test fails | **Not Done**, not a completed Increment |
| Increment meets DoD, yet migration needs an approved deployment window | **Done but unreleased**, keep release criteria explicit |
| Increment meets DoD and release criteria, wants small user trial | Can release in a controlled manner per policy and monitoring |
| Feature leaks data despite a polished demo | Cannot be called quality-compliant; resolve risk before continuing |

Sprint Review **is not a mandatory gate to release an Increment** in Scrum. An Increment may be delivered before Sprint Review once it meets DoD and applicable criteria.

### Who Has Authority to Accept Residual Risk?

A single developer should not unilaterally declare "risk acceptable" for personal data or contractual obligations. The team must clarify **policy-based decision roles**: Product Owner for value/backlog order, Developers for building and meeting DoD, and security, operations, or release authorities when genuinely required.

**Internal sign-off cannot override legal mandates or mandatory standards.**

## 18. Traceability Table From Needs to Verification

A heavyweight traceability tool is rarely necessary. A small table helps the team see **why checks exist and where evidence is missing**.

| Need / Goal | Risk | Quality Condition | Evidence | Status |
| --- | --- | --- | --- | --- |
| Learner opens right lesson | Selecting invalid record | Pick newest eligible lesson per confirmed rule | Acceptance/integration test | Pending verification |
| Protect privacy | B views A's data | Server prevents reading/showing unauthorized progress | Auth, cache, session-switch, direct API tests | Pending verification |
| Prevent progress loss | Retry writes duplicates/reverts | Update per confirmed versioning/idempotency rule | Concurrent test, network/DB fault tests | Rule needs confirmation |
| User understands state | API error shown as never studied | Distinguish no-data from unable-to-load | UI/acceptance/usability test | Pending verification |
| Operations reacts promptly | Silent progress-save failures | Error signals, impacted scope, and recovery steps | Logs/metrics, runbook trial | Needs confirmation |

Statuses in this table are illustrative, not results from an operating product.

### Bidirectional Traceability

- From **needs** to **risks, conditions, and tests**: ensures sufficient evidence.
- From **tests** back to **risks or requirements**: avoids maintaining costly test suites nobody understands.
- From **production defects** back to **missed conditions**: expands understanding, updates design/tests if needed.

Every test line need not be manually linked. The goal is **explainable decisions**, not multiplying paperwork.

## 19. End-to-End Case: Defining Quality for "Resume Learning"

### 19.1. Context

A Scrum Team builds an online learning platform with the **Product Goal**:

> "Learners can study seamlessly across regular devices without losing confirmed progress."

The Product Owner proposes a slice:

> "Logged-in learners can open their most recent lesson from the home page."

The team includes product ownership, Developers, testers, and appropriate operations/security expertise. They do not yet know if second-by-second video sync is required, but know progress is stored per account and course access can change.

### 19.2. Needs and Risk Analysis

| Perspective | Need / Concern | Initial Decision |
| --- | --- | --- |
| Learner | Find right lesson fast, understand state if no progress | Prioritize valid-lesson open flow and empty/error states |
| Product Owner | Reduce searching friction and gather early feedback | First slice needs no per-second video sync |
| Developers | Clear API and permissions; never trust client-sent accountId | Verify contracts and auth boundaries |
| Tester | Cross-account data, expired access, retries easily missed | Include negative cases and integration from the start |
| Operations | Progress read/save errors hard to spot | Signals and response steps per risk level |

### 19.3. Setting Acceptance Criteria Through Examples

~~~gherkin
Feature: Resume saved lesson

  Scenario: Open most recent eligible lesson
    Given learner A is authenticated and retains access to course X
    And A's newest valid record is lesson 4 in course X
    When A selects "Resume learning"
    Then the app opens lesson 4 in course X

  Scenario: No cross-account access
    Given account A has saved progress in course X
    And account B authenticates on a device previously used by A
    When B opens the home page or calls the progress-read API
    Then A's private data is never returned to B

  Scenario: Do not confuse network failure with never having studied
    Given learner A has confirmed progress
    And the progress-read service is temporarily unresponsive
    When A opens the home page
    Then the app shows an appropriate unable-to-load state
    And does not claim A has never studied any lesson
~~~

These scenarios illustrate behavior and **do not replace** server-side authentication/authorization tests or non-functional requirements.

### 19.4. Planning Evidence by Risk Level

| Discussion Priority | Scenario | Evidence to Gather |
| --- | --- | --- |
| **Mandatory safety** | No cross-account or unauthorized data exposure | Auth design review, integration/security tests, direct API tests |
| **High** | Duplicate or misordered progress writes | Concurrency/retry tests after locking data rules |
| **High** | Open-lesson flow returns wrong data when access changes | Acceptance + API integration tests |
| **Per confirmed threshold** | Home page loads slowly in target profile | Performance test/observation with representative environment |
| **Per user need** | Button hard to find or keyboard-unusable | Usability/accessibility tests |
| **Operationally fit** | Read/save failures go undetected | Metrics/logs/rehearsed runbook per scope |

This ordering is **illustrative for discussion**. As observed incidents, needs, or obligations evolve, the team must adapt rather than freeze the table.

### 19.5. Sprint Planning and Sprint Goal

The Scrum Team can establish the **Sprint Goal**:

> "Logged-in learners can reopen the right most recent eligible lesson from the home page without seeing another account's progress."

Developers select backlog items and plan around **capacity to finish to DoD**. If cross-device sync risk is poorly understood, it can wait for the next slice or receive a timeboxed spike to cut uncertainty.

**Never drop authorization** just to "hit" the Sprint Goal on time. Scope is negotiable, while mandatory quality and obligations are not.

### 19.6. Mid-Sprint: Transparency on Progress and Missing Evidence

On day four, integration testing reveals account A's late response overwrote cache after B logged in, showing wrong progress.

- Developers log status, impact, and a reproduction test.
- Daily Scrum inspects risk to the Sprint Goal and adjusts the Sprint Backlog to prioritize the fix.
- Product Owner is informed if lower-priority feature scope needs adjustment.
- Security/data specialists engage if policy requires.
- Tests are added and run on the integrated flow; not merely patched in UI display conditions.

### 19.7. End of Sprint: Speaking Truthfully About Status

Three situations:

| Reality | Responsible Conclusion |
| --- | --- |
| Feature works, authz and related quality tests meet DoD | Completed Increment exists; inspect at Review and check release criteria. |
| UI demos cleanly yet cross-account test fails | **No completed Increment** for this scope; do not call Done. |
| Increment meets DoD yet lacks proof of lifting return-to-study rate | Evidence of **product capability**, insufficient to claim **long-term outcome**. |

At Sprint Review, the Scrum Team and stakeholders inspect the Increment, feedback, and context. At Sprint Retrospective, the team can improve habits around testing account switches, cache contracts, or concurrency tests.

## 20. Continuous Quality Post-Release: Observing and Learning

Pre-release testing is necessary, yet production holds combinations of data, behaviors, and load that test environments may miss. Teams must **observe and respond**, never viewing release as the end of quality ownership.

### Useful Signals

- **Correctness:** Wrong lesson or account errors, volume of records needing reconciliation.
- **Security:** Anomalous access-denial signals, account/permission events per monitoring policy.
- **Reliability:** Read/write failure rates, timeouts, retries, and unconfirmed saves.
- **Performance:** Latency percentiles by profile, device, and impacted region.
- **Usability:** Do users find and complete the "Resume learning" flow?
- **Operations:** Time to detect, triage, recover, and incident blast radius.

Signals must be designed **not to leak personal data** or generate excessive telemetry without clear purpose.

### Risk-Based Deployment

A DoD-compliant capability may be released within controlled scope if product and organization permit:

1. Confirm technical readiness and necessary approvals.
2. Deploy with risk-matched strategy such as canary or feature flag when helpful.
3. Monitor error signals, latency, and user impact.
4. Have an evaluated rollback/recovery mechanism; take extra care with data migrations.
5. Decide to continue, expand, or pause based on evidence.

**Feature flags do not automatically turn non-DoD code into an Increment.** Restricted rollouts must never be used to bypass a known authorization vulnerability.

## 21. Balancing Quality, Time, Cost, and Scope

"Appropriate quality" does not mean choosing the lowest bar to ship fast. The team must distinguish:

- **Non-negotiable:** Access permissions, legal/security obligations, essential integrity, and applicable DoD standards.
- **Agreed target levels:** e.g., latency or resilience under confirmed conditions and needs.
- **Adjustable scope:** Animations, unconfirmed capabilities, lower-priority variants.
- **Missing knowledge:** May need a spike, safe prototype, or data experiment before locking in a solution.

### Decision Options Under Time Constraints

| Option | When Potentially Appropriate | Condition |
| --- | --- | --- |
| **Narrow the value slice** | Lacking capacity for all variants | Remaining slice stays usable, safe, and DoD-compliant. |
| **Defer optional capability** | Does not directly serve priority goal | Product Owner understands value impact; backlog stays transparent. |
| **Change technical approach** | Current design carries excess risk or cost | Re-verify behavior, operability, and quality. |
| **Exploratory spike** | Missing info for architecture or rules | Timeboxed, clear questions; never call unverified prototypes an Increment. |
| **Hold release** | Unresolved mandatory risk, missing key evidence | Transparent reasons and actions needed to meet criteria. |
| **Limit rollout** | Increment meets DoD and controlled release is approved | Clear monitoring goals and ability to respond to errors. |

Never pick "skip critical tests" as a scope-balancing trade-off. That **alters risk level and Done status**, rather than merely saving time.

## 22. Common Mistakes

| Mistake | Harm | Remedy |
| --- | --- | --- |
| **"High quality means zero bugs."** | Impossible goal that ignores usability, data, operations | Define relevant quality dimensions, risks, and evidence. |
| **Setting arbitrary latency thresholds** | Wastes cost or fails to solve user experience | Measure tasks, devices, load, and baseline before locking targets. |
| **Writing only happy-path criteria** | Misses permissions, retries, network drops, empty data | Add exception examples and risk-based negative scenarios. |
| **Treating AC as the entire DoD** | Item meets local behavior yet lacks shared quality | Separate AC and DoD; verify both. |
| **Counting tests as sole quality metric** | Duplicate, flaky, or low-risk tests | Prioritize meaningful evidence and scenario coverage. |
| **Treating risk matrices as exact math** | Creates false objectivity | Surface assumptions, unknowns, and mandatory constraints. |
| **Judging "never happened" as needing no check** | Misses severe, hard-to-detect consequences | Inspect mechanisms, impact, missing telemetry, and recoverability. |
| **Deferring authorization or data integrity** | Creates harm in early Increments | Build mandatory controls into every slice. |
| **Mocking everything and trusting green tests** | Broken contracts, sessions, schemas, or real dependencies | Combine contract/integration tests and representative environments. |
| **Measuring only average latency** | Hides slow tail affecting subsets of users | Inspect percentiles, errors, and per-profile distributions. |
| **Presenting SLOs as SLAs** | Overpromises and confuses obligations | Distinguish internal targets, measurements, and contracts. |
| **Calling Done to polish Sprint reports** | Shifts defects and quality debt onto users | Report only DoD-compliant Increments; be honest about unfinished work. |
| **Using feature flags to hide known critical flaws** | Risk persists in other configs or when toggled | Verify required states and maintain safety conditions. |
| **Asking testers about quality only at Sprint end** | Design flaws discovered late and hard to fix | Clarify risks and examples with product/dev/test from the start. |
| **Measuring everything without acting** | Dashboards add cost without lowering risk | Every signal should inform a decision or action. |
| **Skipping post-release follow-up** | Blind to real quality and recurring errors | Observe by risk, gather feedback, feed learning back into backlog/DoD. |

## 23. Practical Template: Quality Card by Needs and Risk

Teams can use a short card during refinement, Sprint Planning, or before taking on a high-risk item:

~~~text
Slice / change name:
User / product goal:
Required outcomes (behavior):
What must NOT happen:

Risks:
  - Trigger condition:
  - Impact / affected users:
  - Likelihood and assessment certainty:
  - Detectability / recoverability:
  - Mandatory obligations or policies:

Quality conditions:
  - Behavior and exceptions:
  - Relevant non-functional attributes:
  - Thresholds / environment / measurement if quantitative:
  - Done and release conditions:

Evidence to gather:
  - Before heavy coding:
  - In CI / integration:
  - Before release:
  - After release:

Decision owner:
Open assumptions / questions:
Residual risks:
Next actions and review date:
~~~

**Do not turn this card into heavy bureaucracy for minor tasks.** Its purpose is helping the team clearly see **what must be right, why, and how to know**. Details can live inside user stories, tests, pull requests, or existing risk systems.

## 24. Practice Exercises

### Exercise 1 — From Vague Needs to Verifiable Criteria

Given three statements:

1. "The home page must be fast."
2. "Learning progress must be secure."
3. "The feature is easy for all learners to use."

**Task:** For each statement, write at least two clarifying questions, one verifiable quality scenario, and a method to gather evidence.

**Hint:** For "fast", ask device/network/load and measurement points. For "secure", ask identity/permissions and data. For "easy to use", ask specific tasks and representative user groups. Never invent numbers without labeling them as assumptions.

### Exercise 2 — Building a Small Risk Register

The product features "Resume learning" and cross-device data. Draft at least five risk scenarios including:

- Cause or trigger condition.
- Failure event and impact.
- Evidence on likelihood, or mark "unknown."
- Detection/recovery approach.
- One priority control or test.

**Hint:** Do not forget cross-account access, duplicate write requests, expired access, timeouts, and mobile usability.

### Exercise 3 — Identifying AC, DoD, SLO, and Release Criteria

Classify:

A. "When no valid progress exists, display a start-learning state."

B. "Increment is integrated and meets shared testing/security standards."

C. "Within the chosen measurement window, progress-read request success meets the approved threshold."

D. "Migration is rehearsed; the authorized person confirms the release plan."

**Hint:** A is usually an **acceptance criterion**; B is part of **DoD**; C is an **SLO** with clear SLI and scope; D is a **release criterion**. One criterion may touch multiple layers without mixing names.

### Exercise 4 — Prioritizing by Risk, Not Test Counts

The team has little time before shipping two changes:

- Changing a button label from "Continue" to "Resume learning."
- Changing cache and access-control mechanics when users switch accounts.

**Task:** Propose different test strategies and explain why. If an authorization test fails, state the responsible Done/release decision.

**Hint:** Label changes still need usability checks; only the **depth and type of evidence** scale with risk. Never let a data-leakage bug pass quality gates.

### Exercise 5 — Designing a Conditional Performance Target

The Product Owner says: "Opening a lesson must respond under 300 ms." No baseline data exists, it is unclear whether measurement is server-side or on phones, and learner devices are unknown.

**Task:** Rewrite into a proposal **needing confirmation**, including measurement, environment, load profile, data, percentile, and decision source. List missing info before treating the target as a commitment.

**Hint:** Neither endorse nor reject 300 ms solely because it sounds clean; evaluate needs and technical conditions.

### Exercise 6 — Two Devices Sending Progress Simultaneously

Laptop A saves lesson 5 at 10:00; phone B was offline and sends an older record when back online. The team has not agreed on "which record wins."

**Task:** List at least three business-rule options to discuss, risks of each, and required tests. Never assume a mechanism like last-write-wins is always right.

**Hint:** Options include server versioning, confirmed timestamp rules, or content-type reconciliation. Each needs correctness, user data, and recoverability review.

### Exercise 7 — Checking Done Status

A story has a complete, demoable UI, yet:

- Cross-account integration test fails.
- How API timeouts display is unconfirmed.
- CI skipped an important data test.
- Operations lacks visibility into progress-save failures.

**Task:** Separate what is complete, what is missing per AC/DoD, and release criteria. Write a brief, honest Sprint Review status update.

**Hint:** A polished demo never creates a Done Increment when mandatory criteria fail. Clarify missing info with authorities without lowering quality.

### Exercise 8 — Designing a Risk-Based Test Matrix

Pick one small slice of "Resume learning." Build a table with **at least four risks**, fitting unit/contract/integration/E2E or exploratory tests, and post-release observation evidence.

**Stretch task:** Identify one low-value test to drop or deduplicate, **without removing mandatory obligations or controls**.

### Exercise 9 — Evaluating Before-and-After Metrics

After adding integration tests and error monitoring, the team sees logged production bugs **rise** over the first two weeks, while detection time drops and previously blind bugs now emit telemetry.

**Task:** Explain why higher logged bug counts do not automatically mean worsening quality; what extra data is needed on severity, impact, user ratio, detectability, and trends?

**Hint:** Changing observability changes how many bugs become **visible**. Distinguish a worse product from better measurement.

### Exercise 10 — Simulating a Release Decision

An Increment passed business tests and performance targets in staging. However, revoking user access was not fully tested; rollout could impact personal data.

Roleplay Product Owner, Developers, tester, security, and operations. **Task:** Make a justified decision: add tests, limit scope, hold release, or another safe path. State who holds authority, what evidence is missing, and review criteria.

**Criterion:** Never use deadline pressure to "accept" an unmitigated authorization risk, and never call missing evidence a success.

## 25. Checklist for Defining Quality Targets

Before starting a major slice or before declaring Done, the Scrum Team/Agile team can ask:

- [ ] Are user needs and **product outcomes** clearly articulated?
- [ ] Have key product, engineering, quality, and operations stakeholders been appropriately consulted?
- [ ] Are **functional requirements, quality attributes, acceptance criteria, and DoD** clearly distinguished?
- [ ] Are risks described via concrete scenarios rather than bare words like "security" or "performance"?
- [ ] Have impact, likelihood, uncertainty, and recoverability been considered?
- [ ] Is "unknown" recorded when evidence is lacking instead of inventing fake precise risk levels?
- [ ] Are mandatory safety, data, security, and compliance obligations preserved?
- [ ] Do terms like "fast", "stable", and "easy to use" have scope and verification methods?
- [ ] Do quantitative thresholds state decision source, environment, units, profile, and measurement method?
- [ ] Do tests cover high-impact failures, exceptions, and negative data?
- [ ] Are unit, contract, integration, E2E, security, performance, and usability tests chosen by risk?
- [ ] Do test data and environments represent the risks claimed verified?
- [ ] Are **tests executed**, **tests passed**, and **residual risks** distinguished?
- [ ] Are skipped, flaky, or unverified checks made transparent?
- [ ] Is an Increment called Done only when the **Definition of Done** is genuinely met?
- [ ] Are release, rollout, and recovery criteria evaluated by risk?
- [ ] Are SLO targets distinguished from SLA obligations without overpromising beyond evidence?
- [ ] Are residual-risk acceptance decisions made by authorized owners without violating mandatory duties?
- [ ] Post-release, do monitoring signals and failure-response mechanisms exist?
- [ ] Are product/incident feedbacks routed back to the backlog and improvement experiments?

This checklist is a tool for **focused discussion**, not a mandate that every story generate every document. Detail level should match **value, complexity, impact, and uncertainty**, while never dropping mandatory quality conditions.

## 26. Summary

- **Quality targets come from needs and risks**, not from test counts, "good enough" feelings, or checklists copied from another project.
- **Correct functionality and quality attributes travel together:** Usability, business accuracy, security, data integrity, reliability, performance, accessibility, and operability by context.
- **Risks should be expressed with scenarios and evidence:** Examine impact, likelihood, unknowns, and recoverability; never turn qualitative matrices into fake probabilities.
- **Quality requirements must be verifiable:** Specify subject, conditions, behavior, grounded thresholds, environment, and measurement method. Never invent arbitrary SLAs or SLOs.
- **Risk-based testing does not mean less safety:** Allocate the right test types while keeping every mandatory obligation, security control, quality standard, and Definition of Done intact.
- **Call an Increment Done only when DoD is met:** Demos, merged code, and single-flow tests never replace product integration and quality evidence.
- **Continuous quality extends past release:** Observe real experiences and incidents, learn, and adjust backlog, engineering, and standards as new knowledge emerges.

When someone says "This feature meets quality standards", the question should be: **"Which quality, for whom, under what conditions, controlling which risks, and what evidence gives us confidence in that claim?"**
