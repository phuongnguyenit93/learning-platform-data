# Coordinating with Vendors Operating on a Different Cadence

## 1. When an Agile Team Moves Faster Than Its Vendor's Cadence

A team building an online learning platform plans in two-week Sprints, integrates code daily, and ships small Increments. Yet their product relies on an external identity service releasing new features quarterly, a notification provider taking days to approve config edits, or an enterprise partner scheduling integration testing only by appointment.

Suppose the current Product Goal is:

> Learners self-register for an open free course, see accurate status, and do not need staff intervention for routine cases.

The team can finish UI flows, capacity checks, registration tests, and deployment prep. Yet if the identity vendor has not confirmed a new token contract or the partner sandbox is unready, **learner outcomes remain blocked** despite strong internal progress.

The issue is rarely that the vendor is "not Agile." Multi-tenant platforms, operational SLAs, statutory duties, system-test schedules, or change-approval policies give vendors **valid reasons for running a different cadence**. Conversely, not every vendor delay is immutable; many queues stem from communication gaps, vague contracts, or tight architectural coupling.

**Coordinating with vendors on a different cadence** is the ability to define responsibility boundaries, contracts, verification conditions, uncertainty bounds, and integration designs so product teams **still deliver incremental value and gain early feedback** when part of the capability comes from an external partner.

Within **AGILE_DEVELOPMENT**, this topic connects:

- **Agile values and principles:** Collaboration, working software, responding to change, early feedback.
- **User stories, backlog, and ordering:** Value slicing anchored on deliverable outcomes rather than vendor calendars alone.
- **Scrum:** Product Goal, Sprint Goal, Increment, and Definition of Done keep full meaning despite external partners.
- **Kanban:** Exposing wait times, work item age, WIP, and dependency policies.
- **XP / CI:** API contracts, automated tests, frequent integration, cutting late-rework risk.
- **Governance and constraints:** Contracts, decision rights, quality, security, cost, support, and notification duties.

> **Core thesis:** Do not force every vendor into matching Sprints. Design **clear interfaces, verifiable integrations, conditional forecasts, and adaptable options** so external cadences never force every change into a giant, hard-to-reverse release.

### 1.1. Learning Outcomes

After this lesson, learners can:

1. Classify vendor cadences across development, release, support, and approvals.
2. Map dependencies and pinpoint **required outputs, decision authorities, need-by dates, and verification proof**.
3. Set contract and quality bounds, separating **vendor delivered** from **product Increment Done**.
4. Slice work, design contracts, and organize test environments so both sides advance **asynchronously yet compatibly**.
5. Coordinate releases, schema/API shifts, freeze windows, incident response, and security.
6. Use flow and outcome data to verify whether coordination improvements actually work.
7. Recognize when to **adjust scope, redesign integration, renegotiate terms, or evaluate switching vendors**.

## 2. What Does "Different Cadence" Actually Span?

### 2.1. More Than Two-Week Sprints vs. Quarterly Releases

| Cadence Type | Illustrative Example | Possible Impact |
| --- | --- | --- |
| **Discovery / intake** | Vendor accepts feature requests only at month start. | Intake timing misses when the team learns new facts. |
| **Planning / capacity** | Partner allocates engineers per fixed project; changes need booking. | Even small requests wait in priority queues. |
| **Development** | Vendor runs long sequential analysis → build → test cycles. | Early integrated builds are hard without slicing deliverables. |
| **Release** | Provider publishes new API versions on a periodic schedule. | Consumers must support current versions longer. |
| **Production deploy** | Maintenance windows or change advisory boards apply. | Product deploys and vendor deploys rarely align. |
| **Test environment** | Sandbox slots available only during scheduled windows. | Cross-system testing crowds toward the end. |
| **Security / legal review** | Data changes require separate review and sign-off. | Approvals cannot be treated as skippable tech tasks. |
| **Support & bug fixes** | Business-hours support; critical outages use separate lines. | Detection and recovery depend on matching channels. |
| **Commercial / contract** | Scope, budget, and changes follow contract milestones. | Product Backlog edits do not rewrite contract prices/terms. |

Before saying **"the vendor is slow,"** ask **which cadence lags, against what baseline, and whether it is an improvable queue or a hard constraint**. Two quarterly-releasing vendors can behave very differently: one supplies continuous contracts, sandboxes, and release candidates; the other blocks testing until general availability.

### 2.2. Product and Partner Cadences Can Overlap Partially

~~~mermaid
flowchart LR
    subgraph A["Product team — short feedback loops"]
        A1["Clarify slice"] --> A2["Code + CI"]
        A2 --> A3["Integration check"]
        A3 --> A4["Increment Done"]
    end
    subgraph B["Vendor — separate change cadence"]
        B1["Intake request"] --> B2["Analyze / approve"]
        B2 --> B3["Version / change"]
        B3 --> B4["Operations support"]
    end
    A1 -. "Contract / sample data" .-> B1
    A3 -. "Sandbox / compatibility" .-> B3
    A4 -. "Release policy / support" .-> B4
~~~

Teams accelerate internal feedback **without forcing vendors to reorganize governance** by clarifying contracts early, using sandboxes/contract tests, and building unblocked slices. Yet mocks only retire early uncertainty; **they never replace verifying real system integration** before marking dependent work ready.

### 2.3. Separate Negotiable Schedules from Mandatory Conditions

Examples:

- **Negotiable:** Communication channels, API spec format, frequency of test builds, sandbox booking times, backup contacts.
- **Improvable via tech:** Contract tests, self-service test setups, backward compatibility, automated version checks.
- **Needs contract decision:** Support hours, pre-release access rights, defect SLAs, dedicated test envs, cost.
- **Potentially mandatory:** Data privacy rules, production access limits, identity verification, audits, safety duties, or active contract clauses.

Never call dropping a security control **"cutting dependencies to be more Agile."**

## 3. Distinguishing Vendor Relationship Models

### 3.1. Not Every Vendor Carries the Same Scope of Responsibility

| Relationship Model | Example | What Product Team Controls | Hard Dependencies |
| --- | --- | --- | --- |
| **Shared SaaS / API** | Identity, email, maps services. | Consumer code, permitted config, integration, monitoring. | API/version schedule, availability, vendor-driven shifts. |
| **Contracted custom dev** | Vendor builds UI/ERP module. | Need specs, acceptance criteria, contract, own-side integration. | Vendor capacity, scope control, joint verification. |
| **COTS / packaged software** | Commercial platform with plugins and upgrade cycles. | Allowed configs/extensions, integration contracts. | Product limits, patch cadence, zero core-code access. |
| **System integration partner** | Data sync with another entity's training system. | Exchange contracts and own-side test setup. | Data rights, change calendars, schema sync. |
| **Infra / managed service** | Databases, cloud, monitoring. | Usage design, backups/recovery within rights. | Platform shifts, permissions, quotas, outage support. |
| **Independent assessor** | Security testing or compliance audits. | Evidence prep and fixing findings. | Assessment windows and independent conclusions. |

One vendor may wear multiple hats: supplying SaaS plus custom integration. **Code ownership, data ownership, live operations, and decision rights** follow real contracts and architecture, never the word "outsource."

### 3.2. Contractual Outputs Differ from Product Outcomes

Vendors may deliver:

- API endpoints matching specs.
- Versioned source code or binaries.
- Required test or security artifacts.
- Configs, operational docs, or runbooks.
- Test environment access.
- Live services meeting agreed metrics.

Product teams need **outcomes**: learners register smoothly with accurate records. A vendor reporting "API delivered" confirms one contractual output with right proof—not that web–API–database–permissions integrate end-to-end or that users get value.

### 3.3. Responsibility Boundaries Follow the Shared Responsibility Model

For an identity SaaS:

- Provider operates the identity platform and guaranteed capabilities.
- The product team remains accountable for **validating claims/tokens properly, authorizing internal resources, protecting secrets, and showing accurate user status**.
- Vendors do not automatically own vulnerabilities caused by consumers skipping authorization checks in internal APIs.

For cloud/managed services, shared duties shift by service and contract. Check **actual provider terms and docs**, never relying on generic diagrams as guarantees.

## 4. Mapping Dependencies Along the Value Stream

### 4.1. Start from the User Behavior Needed

Illustrative Product Backlog Item:

> As an eligible learner, I want to register for an open free course so I know I can attend without calling support.

Ask:

1. For this PBI to truly hit **Done**, which components/contracts must work?
2. Which pieces already exist vs. require vendor changes?
3. When is the **need-to-know date** to adjust the Sprint Goal or scope?
4. Which error or outage scenarios must be tested?
5. Who holds rights to request changes, provision test envs, accept outputs, or approve releases?
6. Can a **safe value slice** ship without skipping mandatory controls to avoid waiting?

Do not merely list "depends on Vendor A, Vendor B." Record **specifics**: contract version, guaranteed claims, sandbox, required proof, time window, and exposure if missed.

### 4.2. Illustrative Dependency Map

~~~mermaid
flowchart TD
    Goal["Learners register accurately and see status"]
    Goal --> Web["Web and learner journey"]
    Goal --> Enroll["Enrollment, capacity, data"]
    Goal --> Verify["Integrated verification"]
    Web -. "Current SSO / tokens" .-> IdP["Identity provider"]
    Enroll -. "Claims / permission contract" .-> IdP
    Enroll -. "DB runtime / sandbox" .-> Infra["Platform provider"]
    Verify -. "Sandbox & test accounts" .-> IdP
    Verify -. "Test env / synthetic data" .-> Infra
    Goal -. "External alerts if in scope" .-> Notify["Notification vendor"]
~~~

Dashed edges show **conditions or coordination points**—not automatic blockers. If IdP already exposes a stable contract, integrate against current capabilities while the vendor builds future versions separately.

### 4.3. Separate "Need New Version" from "Want New Version"

Teams often manufacture dependencies by tying the Product Goal to **unnecessary** vendor upgrades:

- **Need:** Authenticate identity and authorize enrollment status reads.
- **Want:** Redesigned vendor login UI coming next quarter.

If current capabilities meet safety criteria, split:

1. **Current value slice:** Use stable, verified contracts today.
2. **Later enhancement slice:** Adopt new UI once vendor ships and tests pass.

Conversely, if the new version **patches a severe flaw or satisfies a mandatory rule**, deferring it just to move faster is invalid. Follow authorized security/change rules.

### 4.4. Vendor Dependency Register

| Field | Question to Answer |
| --- | --- |
| **ID / linked PBI or goal** | Which dependency affects which outcome? |
| **Consumer / provider** | Who needs what from whom, and who are the contacts? |
| **Contract / version** | Which API, schema, spec, release line, or clause? |
| **Verifiable output** | Which env, build, test, decision, or proof is required? |
| **Vendor date & need-by date** | When can they supply it—confirmed commitment or rough target? |
| **Authority / cost limits** | Who requests changes; does it trigger contract amendments? |
| **Delay impact** | Blocks DoD, Sprint Goal, release, value, or safety—how badly? |
| **Adaptation options** | Legacy contract, verified mocks, scope shift, safe fallback? |
| **Owner & escalation** | Who tracks it and who holds decision authority? |
| **Status / evidence** | Unclarified, confirmed, waiting, integrated and verified? |

"Vendor marked complete" **differs from** "consumer verified compatibility" and "Increment meets DoD."

## 5. Designing Two Linked Plans: Product Cadence and Vendor Cadence

### 5.1. Do Not Merge Two Cadences into One Pretty False Schedule

Internal plans reflect **what the team builds, tests, and learns in short cycles**. Vendor plans reflect **external conditions, decision gates, test windows, and contract milestones**.

| Planning Layer | Purpose | Example |
| --- | --- | --- |
| **Product Goal / adaptive roadmap** | Learner value direction and major bets. | Reliable self-registration before new features. |
| **Ordered Product Backlog** | Product improvements, risks, needed work. | IdP integration, registration status, retry tests. |
| **Sprint Goal / short plan** | Usable Increment objective when using Scrum. | Complete registration flow on currently supported IdP. |
| **Dependency / release calendar** | External dates and need-to-know gates. | Vendor contract lock, sandbox slot, API deprecation. |
| **Integration / release readiness** | Conditions product must prove before opening. | Auth tests, contract tests, accurate data, runbooks. |

**Dependency calendars never replace the Product Backlog.** Conversely, Product Backlogs never override contracts, sign-offs, or real support calendars.

### 5.2. "Delivery Date" and "Need-to-Know Date" Differ

If an API update targets month end, the team may need:

- Earlier milestone: **minimum contract/schema locked** to design UI and tests.
- Middle milestone: **sandbox or pre-release build** to retire unknowns.
- Pre-launch milestone: **compatible GA provider, passing security checks, and support readiness**.

**Need-to-know dates** let teams pivot plans before getting blocked. Waiting until vendor target day to discover incompatibilities is far too late.

### 5.3. Fictionalized Two-Cadence Schedule

| Illustrative Timing | Agile Team | Vendor | Verification Question |
| --- | --- | --- | --- |
| **Week 1** | Clarify PBIs, auth tests, build adapter on current contract. | Confirm API scope and support terms. | Can initial value ship on current contract? |
| **Week 2** | End-to-end integration, timeout/retry tests, working demo. | Answer contract questions, grant proper sandbox. | Real integration proof or mocks only? |
| **Weeks 3–4** | Ship independent small improvements, prep verified rollout. | Assess/complete edits on own schedule. | Does vendor work actually block current slice? |
| **Vendor milestone** | Run contract/integration regressions; assess upgrade risk. | Publish build, changelog, deprecations. | Which consumers break; is recovery ready? |
| **Post-release** | Monitor outcomes, support learners, adapt backlog. | Run ops support and incidents per contract. | Are users succeeding and is data accurate? |

These milestones are **not real SLAs or commitments**; they illustrate coordination thinking. Under high uncertainty, state forecasts, assumptions, decision gates, and update owners clearly.

### 5.4. Planning Rules When a Vendor Slips

Instead of simply pushing out the whole release date:

1. Pinpoint **exact blocked behaviors**.
2. Protect non-negotiable quality and safety bars.
3. Ship independent value slices on current contracts where valid.
4. Pull contract checks, examples, adapters, and synthetic test prep forward.
5. Adapt the Sprint Goal/scope per Scrum accountabilities or active workflow.
6. Share updated forecasts and rationale with stakeholders—never pretend everything is on track.
7. Check whether risks shift onto support or operations.

**Never cite mocks and demos to declare an Increment Done** if vital integration criteria remain unverified.

## 6. Interface Contracts Over Verbal Promises

### 6.1. Contracts Span Multiple Layers

| Layer | What Needs Clarifying | Participants |
| --- | --- | --- |
| **Business** | Correct behavior, failure cases, limits. | Product Owner, user reps, vendor, Developers. |
| **Technical** | API/schema/events, versions, errors, timeouts, retries, auth. | Consumer/provider engineers, QA, security. |
| **Quality** | Acceptance criteria, tests, environments, completion proof. | Developers, QA, vendor test/eng per scope. |
| **Release** | Build/versioning, deploy calendars, compatibility, rollback/forward fix. | Release/on-call, vendor ops, service owners. |
| **Operations** | Monitoring, incidents, support, SLIs/SLOs/SLAs, escalation. | Service owners, support, vendor support. |
| **Commercial / legal** | Deliverables, CRs, data rights, licensing, liability. | Contract/procurement/legal authorities and vendor. |

An **OpenAPI** spec defines endpoints yet leaves **fault responsibility, version support windows, and production edit rights** unanswered. Connect technical specs to operational and commercial terms.

### 6.2. Minimum Contract Checklist for an Identity Provider

When Enrollment receives tokens from an IdP, clarify:

- Issuer, audience, verification channels/algorithms, and key-rotation lifecycles per policy.
- Stable learner identifier consumers may persist.
- Which claims are **guaranteed** vs. optional.
- Handling for expired tokens, revocations, key swaps, and sessions.
- Which errors are transient vs. unsafe to retry.
- Rules for adding/changing claims and deprecation notice windows.
- Sandbox/test accounts and compatibility test workflows.
- Duties around data protection, logging, support, and incident response.

Never treat arbitrary token claims alone as sufficient to **grant access to another learner's data**; consumers must enforce product-level authorization rules.

### 6.3. Testable Interface Agreements

Replace:

> "Vendor will support the new API next Sprint."

With:

> "Both sides confirm the registration-status lookup contract, including error codes and authorization rules. Provider publishes sandbox/version support on its confirmed schedule; consumer maintains contract tests and verifies against real provider builds. Without verified compatibility before release gating, the new capability stays excluded from Done Increments."

This defines **outputs, evidence, and fallback behavior** without pretending the vendor adopted Sprints.

### 6.4. Acceptance Criteria, DoD, and Contractual Acceptance Differ

| Concept | Purpose | Never Confuse With |
| --- | --- | --- |
| **Acceptance criteria** | Specific behavior/conditions for a PBI or deliverable. | Entire Definition of Done. |
| **Definition of Done (Scrum)** | Commitment to Increment quality; shared across one product. | Vendor sign-off form or demo applause. |
| **Vendor / contractual acceptance** | Confirms deliverable met agreed terms and triggers obligations. | Users receiving value or safe end-to-end integration. |
| **Release readiness** | Risk, permission, and ops checks before enabling users. | Merely receiving a vendor build. |
| **Outcome** | Real shift in user behavior or results. | Closed task counts or contract dates met. |

A vendor deliverable can pass contractual acceptance while **missing product Increment DoD** due to unverified system integration. Conversely, Scrum Done status never alters commercial billing terms.

## 7. Governing Scope, Changes, and Commercial Terms While Staying Adaptive

### 7.1. Agile Never Voids Contracts

Agile prioritizes **customer collaboration over contract negotiation** and **responding to change over following a plan**. Neither instructs teams to **ignore contracts, evade legal duties, or drop cost controls**.

Vendor models vary:

- **Fixed scope / fixed price:** Clear deliverables and fee; shifts often need change control.
- **Time and materials:** Billed by time/capacity; demands budget transparency, ordering, and quality checks.
- **Capacity-based engagement:** Dedicated capacity allowing flexible priorities within agreed bounds.
- **Managed service / SaaS:** Subscription service with defined support/availability; consumer rarely controls vendor roadmaps.
- **Outcome-oriented arrangements:** Ties compensation to measurable results, requiring clean boundaries for factors outside vendor control.

No model is automatically "more Agile." Backlog change rights, IP, data, acceptance, safety duties, and dispute terms depend on actual text. Involve commercial/legal owners when altering terms.

### 7.2. Use Small Value Slices as Contract Checkpoints Where Permitted

When negotiating new agreements, propose replacing one **giant end-of-quarter drop** with:

1. Business/technical contracts backed by concrete examples.
2. Sandboxes or pre-releases for early consumer testing.
3. **Small, integratable deliverables** with crisp quality bars.
4. Demos on integrated builds, not vendor slides or isolated setups.
5. Lightweight cadence for clarifying changes and risks.
6. Explicit IP, documentation, test, data, and post-acceptance support ownership.

Execution flexibility depends on real contracts. Under locked agreements, product teams **cannot rewrite clauses via internal working agreements**; use formal change channels.

### 7.3. Change Requests vs. Daily Refinement

| Scenario | Classification | Handling |
| --- | --- | --- |
| Vendor asks meaning of a committed status code | **Clarification** of existing scope. | Answer with examples, tests, doc updates. |
| Users request SMS alerts absent from scope | **Scope expansion** if pursued. | PO checks value; vendor contract likely needs CR. |
| Provider ships API violating signed contract | Likely **defect or non-conforming delivery**. | Gather proof; handle via warranty/contract and system risk. |
| API change driven by new security regulation | **Mandatory change** with tech/commercial impact. | Confirm authority, plan risk, amend contract if needed. |
| Consumer changes schema without telling vendor | **Self-inflicted dependency break**. | Repair contract, verify, own impact per agreement. |

Never dismiss genuine questions as **scope creep**, yet never promise new obligations are "tiny tweaks" when scope and cost shift.

### 7.4. Minimum Decision-Rights Model

| Decision | Appropriate Authority | Clarifications |
| --- | --- | --- |
| Product Backlog order and value scope in Scrum | **Product Owner** | Aligns to Product Goal; consults stakeholders and risk. |
| Integration design and tests inside bounds | **Developers and needed specialists** | Upholds DoD, data/architecture policies. |
| Amending price, dates, or contract rights | **Contract / procurement / legal authority** | Follows process and formal approvals. |
| Production / operational changes | **Release / on-call / service owner per policy** | Rollout halt, rollback, data, communications. |
| Security / privacy incident handling | **Authorized specialist response channel** | Containment, evidence preservation, reporting duties. |
| Vendor roadmap / version timing | **Vendor per ownership and contract** | Consumer receives notice and checks impact. |

**A Product Owner does not automatically hold power to rewrite contracts, waive security checks, or force vendor release calendars.** Conversely, procurement should not dictate Product Backlog order divorced from product value.

### 7.5. When to Write a Decision Record

Log durable choices like keeping an old provider version, managing long-term incompatibilities, or accepting operational trade-offs briefly:

~~~text
Decision ID: VND-EXAMPLE-04
Issue: New IdP API cannot be verified in current sandbox
Option A: Stay on supported legacy API contract
Option B: Defer launching feature until new API is verified
Option C: Switch providers if legal/technical/commercial terms fit
Criteria: learner value, security, cost, time, recoverability
Decision: [confirmed by authorized decider]
Bounds: [unknowns / conditions requiring verification]
Review date: [milestone once vendor supplies proof]
~~~

This is an **illustrative format**. Skip approval boards for trivial edits; log decisions needing traceability, cross-team alignment, or high reversal cost.

## 8. Reducing Coupling via Architecture and Slice Design

### 8.1. Isolate Cadence Differences Behind a Contract Boundary

Spreading vendor payloads across UI and backend forces cross-codebase edits whenever schemas shift. An **adapter / anti-corruption layer** translates external contracts into stable internal models:

~~~mermaid
flowchart LR
    UI["UI / learner journey"] --> APP["Registration app"]
    APP --> PORT["Internal identity interface / port"]
    PORT --> ADAPTER["Vendor adapter"]
    ADAPTER --> V["IdP API"]
    APP --> DB["Enrollment data"]
    V -. "Version / contract changes" .-> ADAPTER
~~~

**Potential gains:** Swapping versions/vendors centers on the adapter; business logic tests cleanly against stable interfaces. **Costs:** Extra code and maintenance; if the adapter passes raw vendor fields and exceptions straight through, coupling persists.

### 8.2. Contract-First and Consumer-Driven Contracts

Rather than waiting for finished vendor code:

- Lock request/response shapes, enums, error codes, and semantics.
- Check behavior against user examples.
- Write **contract tests** for critical expectations.
- Have providers verify against real or pre-release builds where possible.
- Publish breaking/compatible changes and enforce versioning.

**Consumer-driven contracts** shine when providers can run consumer tests across multiple clients; for closed SaaS, consumers write **compatibility checks** and track changelogs without assuming SaaS vendors will execute custom consumer suites.

### 8.3. Mocks and Sandboxes Cut Waiting, Not Final Proof

| Layer | Purpose | What Remains Unproven |
| --- | --- | --- |
| **Contract mock / stub** | Build UI/logic while service is unready. | Whether real provider handles all cases accurately. |
| **Contract test** | Verify interface agreement. | Full-flow correctness, concurrency, real latency. |
| **Sandbox integration** | Test against vendor test instance. | Sandbox may diverge from production config, load, scale. |
| **Pre-production E2E** | Test user journeys across integrated stack. | Does not guarantee zero production failures. |
| **Monitored rollout** | Spot live discrepancies and verify outcomes. | Never replaces DoD, safety controls, or mandatory acceptance. |

If the vendor sandbox **lags production versions**, track that gap explicitly. Passing contract tests against a fake proves **only mock/contract alignment**, never real integration.

### 8.4. Slice Around Currently Available Capabilities

Suppose the vendor's **custom-branded login UI** launches in two months, yet current standard auth protocols meet learner authentication safely. Split:

1. **First slice:** Use current protocols with solid authn/authz, data safeguards, and self-registration.
2. **Enhancement slice:** Trial the new login UX once vendor ships version and sandbox.

That reduces coupling **by value**, never cutting corners. If the upgrade is mandatory for security or legal compliance, do not defer it just to ship earlier.

### 8.5. Coupling-Reduction Tactics and Their Risks

| Tactic | Dependency Reduced | Risks to Weigh |
| --- | --- | --- |
| **Adapter / port** | Shields core logic from vendor churn. | Adapter complexity, test and upkeep cost. |
| **Backward-compatible edits** | Avoids forced synchronized upgrades. | Support windows, enum/schema drift, client parsing. |
| **Feature flags** | Separates deploy from user activation. | Never replaces authz; requires flag cleanup. |
| **Phased rollout / canary** | Bounds blast radius on activation. | Data writes and emitted alerts may not undo cleanly. |
| **Queue / event integration** | Decouples simultaneous uptime needs. | Idempotency, ordering, eventual consistency, DLQs, privacy. |
| **Circuit breakers / timeouts / bulkheads** | Stops vendor faults cascading downstream. | Fallbacks must never fake success or corrupt state. |
| **Bounded caching** | Cuts synchronous calls when staleness is safe. | Stale data unsafe for permissions, seat counts, payments. |
| **Self-service setups** | Cuts env/config waits on vendor ops. | Access limits, quotas, test data, auditing. |

An enrollment system **must never confirm seat availability from stale cache** if business rules demand exact capacity control. Match fallbacks to transaction semantics.

## 9. Testing Strategy Across Mismatched Cadences

### 9.1. Layered Verification with Clear Purposes

Effective suites combine:

1. **Unit tests:** Internal logic like duplicate-enrollment prevention.
2. **Contract tests:** IdP requests, responses, error codes, versions.
3. **Integration tests:** App + database + real vendor sandbox under valid access.
4. **Security tests:** Tokens, permissions, tenant isolation, denial paths.
5. **Failure-mode tests:** Timeouts, outages, expired tokens, retries, rate limits.
6. **End-to-end tests:** Full learner journeys as defined.
7. **Release smoke tests:** Post-deploy version/config and health checks.

Not every test runs everywhere on every edit, yet controls **mandatory for DoD and user safety** need proof before marking complete or opening access.

### 9.2. Illustrative Gherkin for Identity + Enrollment Integration

~~~gherkin
Feature: Free course registration via identity provider

  Scenario: Validly authenticated learner registers successfully
    Given learner A holds a valid session under the supported IdP contract
    And A is eligible for course X with open capacity
    When A submits a registration request for course X
    Then the system records exactly one active registration for A
    And A receives confirmation backed by persisted data

  Scenario: Session expired
    Given A's authentication session has expired
    When A submits a registration request for course X
    Then the system denies the privileged operation per policy
    And creates no new active registration
    And guides A to re-authenticate safely if appropriate

  Scenario: Unauthorized user cannot read another's status
    Given learner B lacks permission to read A's private registration
    When B queries registration status for A
    Then the system denies access server-side
    And does not disclose A's private details

  Scenario: IdP temporarily unresponsive
    Given an operation requiring IdP verification is temporarily unavailable
    When A performs an action needing fresh verification
    Then the system does not assume A is validly authenticated
    And returns a safe error status per contract
    And records no invalid registration transaction

  Scenario: Client loses response after registration commits
    Given A's initial valid registration request committed successfully
    And the browser response was interrupted
    When A checks status or retries via the idempotent design
    Then no second active registration exists for A on that course
    And A can confirm the accurate final state
~~~

These are **business examples**, not runnable tests yet. Verify token mechanics, retries, and stateless vs. server-validated token flows against actual IdP contracts.

### 9.3. Cross-System Test Matrix Template

| Condition | Consumer Unit / Contract | Vendor Sandbox | Integrated Build | Post-Release Monitoring |
| --- | --- | --- | --- | --- |
| Valid claims | Contract assertions | Role-matched test tokens | Accurate registration behavior | Authn/authz errors within safe bounds |
| Missing or out-of-contract claims | Denial tests | Specific edge fixtures | Never grants false permissions | Unusual access alerts |
| Provider timeout / rate limit | Stub failure payloads | Fault injection if permitted | Graceful failure / retry rules | Latency and failure spikes |
| Concurrent claim of last seat | DB unit/integration | Independent of IdP for DB check | Concurrency on real engine | Capacity mismatch checks |
| API version shift | Compatibility tests | New / pre-release build | Regression on target version | Correlation with rollout |
| Lost response post-commit | Idempotency tests | Vendor not strictly required | End-to-end + DB verification | Ambiguous-status support tickets |

Run tests strictly on **synthetic or authorized data**, never copying real records into sandboxes casually. Telemetry must likewise omit tokens, passwords, and unnecessary PII.

### 9.4. When the Vendor Lacks a Production-Like Sandbox

Options:

- Document **known gaps** between sandbox and production.
- Verify consumer logic via contract-driven simulators/mocks.
- Combine **contract verification** with permitted vendor proof.
- Run a tightly controlled integration trial with authorized test accounts.
- Cap rollout scope and monitor residual risk **only if mandatory bars pass**.
- Log unverified risks for decision authorities rather than claiming "fully tested."

If mandatory data or safety bars cannot be verified, **never declare dependent items Done/ready** simply because the vendor lacks a sandbox.

### 9.5. Cross-System Defect Feedback Loop

When tests fail, vendor tickets need:

- Environment, consumer/provider versions, timestamps with timezone.
- Scenario, contract-expected behavior, actual behavior.
- Correlation ID or **redacted** logs.
- Impact scope and reproducibility.
- Hypotheses ruled out and open unknowns.
- Contact owner and priority/impact per agreed rules.

Avoid vague tickets ("API broken, please fix") and never email live tokens across unapproved channels.

## 10. Versioning, Deprecation, and Staggered Releases

### 10.1. Products Often Run Multiple Versions Concurrently

During transitions:

- Parts of backend still talk to old API versions.
- Trial cohorts hit new paths.
- Legacy web/mobile clients linger until users upgrade.
- Vendors run dual contract generations across deprecation windows.
- Consumer rollbacks may rely on providers keeping prior versions alive.

Thus, **adding a new enum value** or altering a field's meaning can break consumers even on the exact same URL. Never assume **"same JSON schema means compatible"** when parsers or business logic reject new values.

### 10.2. Contract-Change Handling Flow

~~~mermaid
flowchart TD
    A["Receive version / deprecation notice"] --> B["Identify affected consumers, data, flows"]
    B --> C["Assess breaking vs. non-breaking by real behavior"]
    C --> D["Design compatibility / transition plan"]
    D --> E["Run contract + integration + security tests"]
    E --> F{"Verified and risk acceptable?"}
    F -- "Not yet" --> G["Fix, negotiate, defer, or run emergency policy"]
    G --> D
    F -- "Yes" --> H["Controlled rollout and monitoring"]
    H --> I["Confirm consumer migration and retire legacy on time"]
~~~

This models **routine changes**. Active exploited security flaws require authorized emergency patching rather than waiting on slow transition cycles.

### 10.3. Version Tracking Table Template

| Component | Current | Vendor Planned | Need-to-Know Gate | Consumer Readiness Criteria |
| --- | --- | --- | --- | --- |
| IdP token/claim contract | v1 per active contract | v2 adding claims | Before committing v2-dependent PBIs | Contract locked; missing/full claim tests; auth valid. |
| Notification API | Current API | Batch event schema shift | Before confirmation-send integration | Consumer compatible; duplicate events handled. |
| Sandbox | v1-equivalent | v2 pre-release | Before deciding version bump | Test accounts, synthetic data, logs, test slot. |
| Support policy | Current hours/SLAs | Proposed update | Before high-risk go-live | Valid on-call/escalation alignment. |

These are examples, **not live service versions or dates**. Pull actual details from confirmed contracts and changelogs.

### 10.4. Change-Freeze Windows and Exceptions

Organizations often freeze deploys during exams, audits, or peak seasons. Agile teams should:

- Learn freeze rules and scope early.
- Separate merge/code-complete from deploy/release.
- Finish checks and ready rollback/forward-fix plans under authority.
- Keep integrating small changes safely where permitted instead of hoarding giant branches.
- Confirm pre-authorized emergency security/incident paths.
- Avoid promising releases inside freeze windows without approved exceptions.

**Release freezes never stop all learning.** Teams still refine PBIs, run contract tests, inspect data, harden runbooks, and test non-production prototypes.

### 10.5. "Go/No-Go" Needs Criteria, Not Gut Feel

Vendor-involved release gates examine:

1. Does the Increment meet DoD?
2. Are running and target contracts/versions compatible?
3. Did end-to-end, authorization, data, and failure-mode tests pass?
4. Are change windows and mandatory sign-offs valid?
5. Are dashboards, alerts, and both sides' on-call responders ready?
6. Can rollout halt and recover **without corrupting data**?
7. Are remaining limits documented with owners and known to deciders?

A go/no-go meeting is not quality proof. **Proof comes from real verification**; meetings simply let authorized deciders act on that proof.

## 11. Security, Privacy, and Compliance at Vendor Boundaries

### 11.1. Never Relax Controls Just Because Vendors Move Slowly

Course registration handles learner IDs, enrollments, schedules, and histories. Using external vendors requires checking:

- Exact data fields truly needed by the vendor.
- Processing purpose, permissions, and legal/policy basis.
- Data storage/processing locations and contract clauses.
- Retention, deletion, export, and auditability rules.
- Who accesses logs, sandboxes, and dashboards.
- Secret/token issuance, rotation, and revocation.
- Incident detection, response, and notification duties.

Never deduce legal compliance solely from vendor country or cloud brand. Consult **legal, security, or privacy owners** in real contexts.

### 11.2. Bake Controls into Contracts and Early Tests

| Risk | Questions / Checks Required |
| --- | --- |
| **Excess data sharing** | Which fields does registration need? Can pseudonymous IDs replace full profiles? |
| **Wrong access control** | Server validates tokens, read/write rights, tenant isolation? |
| **Sandbox leaks** | Synthetic/authorized data only; secrets isolated per env? |
| **Schema transitions** | Plans preserving data consistency and audit trails? |
| **Key / version shifts** | Consumer tested on key rotation, expiry, revocation? |
| **Incident response** | Named security/tech leads, real response times, notice rules? |
| **Contract exit** | How are data, secrets, logs, docs, and access handled at wind-down? |
| **Subprocessors** | Visibility/control rights per contract and regulations? |

### 11.3. Never Trade Safety for "Higher Velocity"

Unacceptable shortcuts:

- Skipping token verification when IdP lags.
- Granting vendor admin production rights to "test faster."
- Copying real learner databases into unapproved sandboxes.
- Using feature flags instead of server-side authorization.
- Disabling audit logs to shave latency, blinding investigations.
- Disclosing incident causes or PII before verification/authorization.

If a vendor fails mandatory safety conditions, options are **hold the dependent feature, build a safe alternative, require vendor fixes, or evaluate another vendor**. No Sprint Goal excuses unsafe risk.

### 11.4. Security Can Improve Even on Staggered Schedules

Even when formal security reviews follow fixed calendars:

- Run threat modeling early on small slices.
- Pull security specialists into refinement on high-impact changes.
- Run static analysis, dependency scans, and unit/contract security tests continuously.
- Deliver crisp evidence packets and scope notes to avoid review back-and-forth.
- Separate routine safe changes from special-review changes per policy.

Automated checks **support** mandatory reviews without replacing authorized human judgment.

## 12. SLAs, SLOs, Support, and Incident Response Across Vendors

### 12.1. Distinguish Service Metrics from Contract Guarantees

- **SLI (Service Level Indicator):** Defined service measurement like availability or latency.
- **SLO (Service Level Objective):** Target for an SLI over a time window.
- **SLA (Service Level Agreement):** Contractual agreement carrying defined remedies/obligations.
- **SLE (Service Level Expectation) in Kanban:** Probabilistic expectation of item completion time; never replaces a vendor SLA.
- **Support response target:** Contractual/policy acknowledgment or initial reply window; not final resolution time.

A vendor advertising an **availability SLA** never automatically commits to "shipping your feature in two Sprints" or "fixing every bug in one hour." Read actual **scope, exclusions, math, and remedies**.

### 12.2. Support Details to Clarify

| Topic | Key Questions |
| --- | --- |
| **Service hours** | Business hours, 24/7, or 24/7 critical-only? |
| **Severity** | Shared impact classification across both sides? |
| **Acknowledgement / response** | Time to confirm receipt vs. deliver useful investigation? |
| **Restoration / resolution** | Are service restoration and permanent root-cause fix tracked separately? |
| **Escalation** | When tier-1 support stalls, what next path triggers? |
| **Observability / evidence** | Can consumer view status pages, correlation IDs, changelogs, logs? |
| **Incidents / privacy** | Who coordinates, notifies, preserves evidence, fulfills duties? |
| **Known limitations** | How are rate limits, maintenance windows, quotas, known bugs shared? |
| **Vendor-to-vendor** | When two vendors collide, who owns end-to-end restoration coordination? |
| **End of support** | When do legacy versions and contracts sunset? |

### 12.3. Illustrative Availability Formula

Suppose an SLI measures eligible healthy minutes over a window. With **43,200 eligible minutes** and **43,150 healthy minutes**:

\[
\text{Availability SLI}
=\frac{43,150}{43,200}\times100\%
\approx99.884\%.
\]

You cannot tell whether this **meets or breaches an SLA** without knowing target thresholds, maintenance exclusions, formula rules, and terms. Moreover, a service with **high uptime can still corrupt registration records**; track business/integrity signals beyond uptime.

### 12.4. Incident Urgency Differs from Feature Priority

A vendor may ship features monthly yet handle critical production failures immediately under separate rules. Keep lanes distinct:

| Work Type | Handling Path |
| --- | --- |
| New capability integration | Product Backlog, change requests, vendor/contract schedule. |
| Non-outage defect | Risk triage, reproduction, fix schedule per contract. |
| Active transaction-impacting incident | Incident/recovery process by severity and authority. |
| Security / privacy concern | Dedicated security channel and duties—never wait for refinement. |
| Postmortem improvements | Product Backlog/experiments and joint vendor contacts. |

Never cite **"the vendor only releases month-end"** to avoid triggering incident response during live data exposure or core service failure.

### 12.5. Who Owns the End-to-End Incident Picture?

If learners cannot register because IdP fails:

1. **Product Support** intakes and verifies user impact.
2. **Product on-call / incident coordinator** classifies severity and holds the end-to-end picture.
3. **Developers** inspect consumer logic, fallbacks, logs, and versions.
4. **Vendor support** inspects provider health within scope and SLA.
5. **Security/data authorities** engage if permission or data integrity risks appear.
6. **Product Owner** tracks user impact and prioritizes follow-on improvements.

**Incident coordinator** is not a mandatory Scrum role. Small organizations may combine hats, yet never let tickets bounce between internal teams and vendors with **nobody owning user resolution**.

## 13. Async Communication, Sync Touchpoints, and Escalation

### 13.1. Match Communication Design to Cadence Differences

Never force daily calls with a vendor just because your Scrum Team holds Daily Scrum. Structure instead:

- **Async by default** for changelogs, minor questions, clear specs, test outputs, milestone notices.
- **Targeted short syncs** for tricky business rules, contract conflicts, or multi-party blockers.
- **Periodic governance reviews** for contract milestones, risks, version roadmaps, cross-system improvements.
- **Dedicated emergency channels** for severe incidents and security issues.

Success is measured by **detection speed and decision turnaround**, not meeting counts.

### 13.2. Joint Working Agreement

| Topic | Suggested Agreement |
| --- | --- |
| **Contacts** | Named product, technical, support owners plus backups. |
| **Request format** | Contract/version, scenario, expected behavior, impact, need-by date. |
| **Channels** | Trackable support tickets, shared contract repo, emergency line. |
| **Cadence** | Roadmap/change syncs, breaking-change notices, test slots. |
| **Responses** | Separate acknowledgment, useful answer, decision, and deliverable. |
| **Evidence** | Safe logs, correlation IDs, contract/integration test outputs. |
| **Authority** | Who approves edits, releases, data access, or env access. |
| **Escalation** | Triggers and thresholds for technical vs. commercial escalation. |
| **Adjustment** | Revisit agreement if dependency age or repeat bugs climb. |

A working agreement **never amends an SLA or contract**; route out-of-bounds shifts to contract signers.

### 13.3. Writing an Actionable Vendor Request

Instead of:

> "Please speed up the API; we're behind on our Sprint."

Send:

> "To finish verifying self-registration for free courses, we need contract confirmation on status responses from the supported Identity API for expired tokens and missing claims. Contract tests for those two cases cannot run in sandbox yet. This blocks Increment authorization proof—not just a UI task. Please confirm schema/test accounts or evidence delivery dates before our release decision gate; if unready, we will keep our current slice on the verified contract and decouple the upgrade."

This specifies **outputs, impact, requested timing, and fallback**, without assuming the vendor prioritizes your Sprint Goal over all clients.

### 13.4. Technical Escalation vs. Authority Escalation

| Type | When Used | Example |
| --- | --- | --- |
| **Specialist** | Need API, security, runtime, or data expertise. | Provider engineer explains signature failure. |
| **Decision authority** | Need budget, production, or risk sign-off beyond bounds. | Contract requires buying another sandbox or CR. |
| **Priority arbitration** | Two products compete for finite vendor capacity. | Order work by impact and confirmed obligations. |
| **Incident response** | Live service impact needs restoration. | Vendor incident support per severity and SLA. |

Strong escalations state **exact decision needed, options, delay impact, evidence, and decider**. Adding managers to CC without stating a decision only slows things down.

### 13.5. Handoff Context Across Cadence Gaps

Because vendors may sync infrequently, make packets **self-contained**:

- User behavior and business rationale.
- Exact contract/version.
- Safe reproduction steps and test data.
- Checks already run, results, and open unknowns.
- Risks, need-by dates, and fallback options.
- Final decision and where updates live.

A brief **Decision Log** or ADR helps multiple consumers recall why a contract held. Never write bloated memos just to prove "we communicated."

## 14. Applying Scrum with External Vendor Dependencies

### 14.1. Scrum Teams Do Not Control Vendor Sprints

In Scrum:

- **Product Owner** owns value maximization and Product Backlog management.
- **Developers** create DoD-compliant Increments and adapt Sprint Backlogs toward the Sprint Goal.
- **Scrum Master** enables Scrum Team and organizational effectiveness.
- **Sprint Goal** provides unified Sprint purpose.
- **Increments** must be usable and meet DoD; multiple Increments fit in one Sprint.

These accountabilities **grant zero unilateral power** to alter vendor contract dates, engineering cycles, or staffing. Design **internal adaptability** around external bounds.

### 14.2. Sprint Planning: Never Anchor Goals on Vague Vendor Conditions

Before pulling vendor-dependent PBIs:

1. Which parts already have **ready, verifiable contracts/versions**?
2. Which vendor conditions are confirmed vs. hopeful targets?
3. If the vendor slips, can **another safe value slice** advance the Product Goal?
4. Where do integration tests run, which env, and who grants access?
5. How big is the risk of blocking DoD—worth pulling into this Sprint?
6. Should we allocate time to **contract clarification** or a bounded spike before committing an Increment?

A **spike / technical discovery** cuts uncertainty yet never counts as a **releasable value Increment** if it yields only notes or prototypes.

### 14.3. Never Define a Sprint Goal as "Wait for Vendor Drop"

Weak Sprint Goal:

> "Finish new IdP integration as soon as vendor ships."

Without confirmed builds, sandboxes, contracts, or dates, the team lacks control to pursue it. Better, if aligned to Product Goal:

> "Learners signed in via the current IdP can self-register for open free courses on an integrated build meeting quality bars."

Future IdP upgrades can be refined/tested in parallel. **Valid only if current contracts satisfy mandatory rules**; never keep an insecure legacy version just to save a Sprint Goal.

### 14.4. Daily Scrum and Vendor Follow-Ups

**Daily Scrum** is a 15-minute event for Developers to inspect Sprint Goal progress and adapt the Sprint Backlog—not a vendor status meeting for managers.

Afterward, members can:

- Assign one informed engineer to clarify a contract mismatch.
- Follow up on an owned ticket.
- Run unblocked tests or pivot to another slice.
- Clear environment blockers with authorized contacts.
- Adapt Sprint plans as new facts arrive.

**Never wait for Sprint Review to surface production defects or major dependency risks.**

### 14.5. Sprint Review and Retrospective Inspect Distinct Things

| Event | Questions When Vendors Are Involved |
| --- | --- |
| **Sprint Review** | How much working Increment exists? What user value landed? What vendor conditions shifted? How should Product Backlog adapt? |
| **Sprint Retrospective** | Where did vendor waits occur? Were contracts clarified early? Did CI/sandbox/working agreements help or stall? What small fix can we try? |

Changing **meeting formats** does not remove dependencies. Retrospectives pay off via testable actions—adding contract tests, booking test access upfront, or slicing around stable versions.

### 14.6. One Product, Multiple Scrum Teams, and a Vendor

Per Scrum Guide 2020, multiple Scrum Teams on **one product** share **one Product Goal, one Product Backlog, one Product Owner, and one Definition of Done**. A vendor might deliver one subsystem within that product; never let each team adopt weaker local Done standards and sum incomplete pieces.

Conversely, if the vendor operates a **separate multi-tenant SaaS**, they hold their own product goals and governance. Coordinate via contracts rather than forcing their entire roadmap into your Product Backlog.

## 15. Using Kanban to Manage Vendor Queues and Uncertainty

### 15.1. Make Vendor-Waiting Work Visible in the Workflow

Example integration flow:

~~~mermaid
flowchart LR
    A["Clarify need"] --> B["Contract / ready"]
    B --> C["Consumer build"]
    C --> D["Wait vendor / verify provider"]
    D --> E["Integrate and verify"]
    E --> F["Done per policy"]
    D -. "Contract mismatch" .-> B
    E -. "Integration defect" .-> C
~~~

What matters is a clear **Definition of Workflow (DoW)** and policies: Started/Finished boundaries, WIP counting, blocked rules, update owners, and urgent lanes.

Once a PBI starts and waits on a vendor, it **remains WIP** inside that flow; moving it to a separate board or hiding it to show "low WIP" only hides the queue.

### 15.2. Metrics That Drive Improvement

| Metric | Meaning Under Vendor Dependencies |
| --- | --- |
| **WIP** | Started, unfinished items; reveals too many concurrent waits. |
| **Cycle time** | Elapsed time Started → Finished per policy, including waits. |
| **Work item age** | Age of active WIP; highlights cards aging while waiting on vendors. |
| **Throughput** | Finished items per period by consistent item class and policy. |
| **Blocked time** | Elapsed time blocked under confirmed criteria. |
| **Dependency age** | Age of unmet vendor requirements from agreed start gate. |

Measuring cycle time only after vendor delivery and hiding **vendor wait time** makes coding look fast while **customer wait times stay long**. Keep end-to-end boundaries honest.

### 15.3. Managing WIP Amid Vendor Delays

When multiple items sit in "Waiting on vendor":

1. Confirm whether truly blocked vs. awaiting internal pickup.
2. Escalate high-risk/high-impact blockers first.
3. Check if an **independent value slice** or contract test can finish meanwhile.
4. Curb starting new work when WIP runs high and people can help unblock.
5. Never let WIP limits delay incident response.
6. Keep waiting items visible without resetting age during handoffs.

Kanban can pair with Scrum to manage flow; **Kanban does not require Sprints**, Scrum Masters, or Product Owners.

### 15.4. SLE Differs from Vendor SLA

Kanban's **Service Level Expectation (SLE)** forecasts item completion probabilistically from historical flow data. It is **not a vendor SLA**.

For example, historical data may show most vendor-integrated PBIs finish within a given day range once sandboxes are ready. That guides risk spotting—yet **never guarantees every PBI hits a hard date** and imposes zero binding SLA on the vendor.

When vendor calendars shift or item complexity rises, re-segment data rather than clinging to stale optimistic numbers.

## 16. XP, CI, and Engineering Practices Align Mismatched Cadences

### 16.1. Get Fast Feedback Where You Hold Control

Even if a vendor ships infrequently, consumers can:

- Make small edits and integrate to mainline frequently when safe.
- Run unit and contract tests on every change.
- Isolate business logic from vendor APIs via adapters.
- Maintain regression suites against active provider versions.
- Automate code/security/config checks.
- Label checks awaiting real provider builds transparently.

These practices link to **Extreme Programming (XP)**—CI, TDD, refactoring, small changes. They slash late integration pain without magically forcing vendors to publish new contracts faster.

### 16.2. Red–Green–Refactor at the Contract Boundary

Illustrative TDD loop:

1. Write a test proving consumer handles **expired tokens** safely.
2. Test fails due to missing rejection/re-auth logic.
3. Implement minimal compliant behavior.
4. Refactor adapter while keeping tests green.

Then verify against the real IdP. Green stubbed unit tests never prove issuer/audience validation or vendor key rotation in the target environment.

### 16.3. Small Edits Cut Integration Batch Size

If a vendor grants one test slot weekly, never wait until slot day to merge **a month of unintegrated branches**. Instead:

- Lock contracts and produce small builds continuously.
- Run consumer mocks and compatibility checks early.
- Rank test cases by risk for limited live windows.
- Stay compatible with the vendor's active version.
- Spend precious live windows verifying hypotheses **only real builds can test**.
- Log results and repro evidence immediately for vendor follow-up.

External verification stays periodic while **piled-up integration risk** drops sharply.

### 16.4. Never Use Green CI to Mask Unverified Integrations

Split pipeline reporting honestly:

| Result | Honest Meaning |
| --- | --- |
| **Consumer unit/contract checks: PASS** | Internal code and contract assertions pass in test env. |
| **Vendor sandbox checks: NOT RUN** | Zero sandbox evidence yet; never count as PASS. |
| **End-to-end integration: BLOCKED** | Build misses mandatory Done criteria if required. |
| **Security/access checks: PASS or FAIL** | Real scoped assessment; FAIL blocks progress. |
| **Release readiness: PENDING** | Time or criteria not yet met. |

Never rename unrun jobs "success" for tidy dashboards. **Surfacing what remains unverified** is core Agile quality.

## 17. End-to-End Scenario: Online Learning Team with Two Vendors

### 17.1. Fictionalized Context

An organization builds **free course registration** with:

- **Product Scrum Team:** Owns learner web journey, enrollment records, completion rules.
- **Identity Provider (IdP):** Supplies auth/claims, periodic roadmaps, bounded sandboxes.
- **Notifications Vendor:** Sends confirmation emails on current API; alters event schemas periodically.
- **Support / Ops:** Assists learners, monitors health, handles integration incidents per mandate.

Here, **email is an optional enhancement** since learners verify accurate status directly in-app. If real products mandate email confirmations, adjust scope and DoD accordingly—never copy this assumption blindly.

### 17.2. Product Goal and Invariants

Product Goal:

> Eligible learners self-register for open classes and verify real status, even amid duplicate requests or routine network faults.

Invariants to hold:

1. Valid authentication and proper authorization.
2. Never create duplicate active enrollments per learner/course rules.
3. Never confirm beyond seat capacity.
4. Users read only enrollment records they own or are authorized for.
5. Confirmed status reflects truly persisted data.
6. Never fake success when dependencies fail.
7. Mandatory tests and DoD pass before calling an Increment Done.

### 17.3. Three Distinct Dependencies

| ID | Dependency | Vendor Cadence | Core Response |
| --- | --- | --- | --- |
| **V-01** | Verify claims from current IdP. | API supported; new versions quarterly. | Use stable contract, contract/auth tests, adapter; skip waiting on cosmetic UI updates. |
| **V-02** | Sandbox testing invalid/expired tokens. | Scheduled/limited access. | Book early, run consumer mocks/fixtures first, reserve sandbox for live verification. |
| **V-03** | Confirmation email via new Notifications API. | Batched change requests. | Keep as separate improvement PBI if optional; manage as Done gate if mandatory. |

This is an **illustrative org setup**, not a real vendor list or live schedule.

### 17.4. Avoiding Unnecessary Scope Coupling

Instead of setting Sprint Goal "registration + new IdP version + new email schema," Product Owner and Developers ask:

- Is current IdP safe and sufficient for identity and needed claims?
- If yes, does a **self-register + status lookup slice** stand alone valuably?
- What value does email add, and is it mandatory before launch?
- Which checks truly need the real sandbox, and are slots booked?
- Could upcoming IdP version shifts break active flows?

This trims scope coupling **around value**, not avoiding coordination.

### 17.5. Two-Cadence Strategy Diagram

~~~mermaid
flowchart TD
    A["Product Goal: reliable registration"] --> B{"Current IdP contract sufficient & safe?"}
    B -- "Yes" --> C["Integrate and test current value slice"]
    B -- "No" --> D["Depend on new version / safe alternative"]
    C --> E["Verify on sandbox and integrated build"]
    D --> F["Clarify vendor contract, need-by date, change call"]
    F --> E
    E --> G{"Meets DoD, security, data accuracy?"}
    G -- "No" --> H["Fix, adjust scope / halt rollout"]
    H --> E
    G -- "Yes" --> I["Eligible for policy-compliant release"]
    I --> J["Monitor users and operations"]
    J --> K["Improvement / version-upgrade backlog when beneficial"]
~~~

**"Sufficient and safe" requires verified proof**, never wishful thinking. If current contracts near end-of-support or hold critical security flaws, never stay on them merely to dodge dependencies.

### 17.6. Verification Checkpoints Along the Learner Journey

| Step | Evidence | Potential Collaborators |
| --- | --- | --- |
| Learner authenticates | Valid token checked per contract and permissions. | Developers, IdP, security. |
| Learner picks open course | Seat count and eligibility accurate per business rules. | Developers / data team. |
| Submits registration | Transactions, unique/idempotency rules, concurrency tests. | Developers, DB / platform. |
| Views confirmation | Accurate persisted state; zero false success. | Web + API / QA. |
| Network drop | Safe status lookup / retry path. | Web + API + support. |
| Vendor outage | Safe failure state; never auto-grants access. | Consumer on-call + vendor support. |
| Email notice (if any) | Accurate event, right recipient, zero unreasonable duplicates. | Notifications vendor, privacy owners. |

An isolated IdP test never verifies enrollment transactions. **Match evidence to real behavioral boundaries.**

## 18. Scenario A: Vendor Sandbox Arrives Late

### 18.1. Fictionalized Timeline

The team writes unit/contract tests for authentication yet needs the IdP sandbox. Vendor originally targets week two, then slips.

| Illustrative Milestone | Event | Knowns and Unknowns |
| --- | --- | --- |
| **Day 1** | PO clarifies registration PBI; Developers map auth contracts/tests. | Behaviors clear; v2 sandbox missing. |
| **Day 3** | Vendor confirms API v1 stays supported; v2 pending release. | Verify whether v1 stays safe and complete. |
| **Day 5** | Consumer unit/contract tests for v1 pass. | Internal proof exists; v2 integration unproven. |
| **Day 7** | Vendor announces v2 sandbox slips one cycle. | Zero proof for v2 on original schedule. |
| **Day 8** | Developers and PO inspect target slice. | Can ship on v1 if DoD/mandatory rules hold; else adapt. |
| **Day 10** | Team runs integration tests on supported contract; verifies data. | Only genuinely passing items count as Done. |
| **Next cycle** | Vendor delivers v2 / sandbox when ready. | Run compatibility/security checks before upgrading. |

All timelines here are **fictionalized**. Real v1 support deadlines and sandbox access must come from confirmed vendor agreements.

### 18.2. Four Options—Never Only "Sit and Wait"

| Option | When Viable | Non-Negotiables |
| --- | --- | --- |
| **Use current contract** | v1 covers needed scope and stays safe/supported. | Integration, access, and data tests pass. |
| **Decouple v2 parts** | v2 adds nice-to-have UX not mandatory today. | Transparent Product Backlog and acceptance criteria. |
| **Reorder work** | v2 truly mandatory, yet other unblocked high-value PBIs exist. | PO/Developers adapt per Scrum accountabilities. |
| **Hold dependent release** | No safe workaround or missing mandatory proof. | Communicate risk, update forecasts, never fake Done. |

Never "bypass sandboxes" by hitting live production with real accounts or unauthorized permissions. That creates **new risk**, not Agile dependency handling.

### 18.3. Illustrative Decision Record

~~~text
Decision: Proceed with registration slice on IdP v1 if all checks pass
Basis: Vendor confirms v1 remains supported for required scope
Unverified: v2 claims/behavior while sandbox stays unavailable
Current scope: Auth via v1 and free-course self-registration
Decoupled scope: New v2 login experience
Mandatory rules: Zero drop in authn/authz, DoD, data integrity, telemetry
Product decider: Product Owner
Release/security decider: per active organizational policy
Follow-up: When v2 arrives, run compatibility tests and decide upgrade
~~~

In live systems, if v1 **lacks safety or hits end-of-support**, never copy this template blindly—choose differently.

### 18.4. Stakeholder Message

Strong updates separate:

- **Verified:** v1 contract tests and active contract status.
- **Unverified:** v2 sandbox and behavior.
- **Impact:** Which slices are blocked vs. able to reach DoD.
- **Decision:** Whether scope, release forecast, or plan changes.
- **Risks & next review:** Exact checkpoint when new facts arrive.

Never report "95% finished" when the missing 5% holds **unverified authentication and authorization**.

## 19. Scenario B: Vendor Breaks API Contract Unexpectedly

### 19.1. Symptoms

One day, the provider announces altered learner claim formats, a new error state, and imminent removal of a legacy endpoint. Your consumer follows the old spec across multiple live app versions.

Common mistakes:

- Immediately rewriting everything and deleting old tests.
- Assuming new versions stay compatible because "we only added a field."
- Forcing simultaneous midnight deployments with the vendor.
- Ignoring older mobile/web clients users haven't updated.
- Deleting legacy paths before confirming consumers migrated.

### 19.2. Consumer-Side Impact Analysis

| Question | What to Verify |
| --- | --- |
| Which fields/enums changed? | Contract diff, real behavior, effective version. |
| Which consumers use it? | Web backend, mobile, batch jobs, support tools, sibling systems. |
| Truly breaking? | Parsers, validation, business mapping, permissions. |
| Can versions coexist? | Support bounds, routing, endpoints, adapters. |
| Which tests catch breaks? | Contract, integration, authn/authz, E2E. |
| If upgrade fails, how to recover? | Rollback/forward fix, data and session compatibility. |
| Urgent security patch? | Emergency policy, authority, notice duties. |

### 19.3. Compatible Transition Steps

Contract-dependent plan:

1. Keep parsers tolerant of supported valid values per policy.
2. Add adapter handling for the new format without breaking legacy paths.
3. Add tests covering both v1/v2 and key error cases.
4. Integrate against permitted sandbox/provider builds; verify permissions.
5. Roll out new path under monitoring and scoped cohorts.
6. Remove legacy support only once consumer migration proof and support windows clear.

**Never cling to a version carrying critical security flaws just to avoid edits.** Run urgent patching while keeping verification and data safeguards intact.

### 19.4. Accountability Trail When Contracts Break

When vendors break compatibility promises, bring **hard evidence** rather than accusations:

- Committed contract/version.
- Redacted live request/response traces.
- Failing verification tests.
- Affected user scope.
- Confirmed notice, test, and deploy timestamps.
- Proposed mitigation and vendor decision needed.

If your own consumer misread the spec or relied on undocumented fields, own that gap too and harden adapters and tests.

## 20. Scenario C: Live Production Incident Spanning Both Sides

### 20.1. Never Make Users Debug Responsibility Boundaries

Learners only know **registration fails**. They don't care whether tokens failed at the vendor or permissions failed in your app. During active impact, prioritize **user protection and restoring acceptable service**, not arguing blame.

Illustrative response flow:

~~~mermaid
flowchart TD
    A["User report / alert"] --> B["Triage impact and risk"]
    B --> C{"Active incident needing response?"}
    C -- "No" --> D["Support / defect / backlog per policy"]
    C -- "Yes" --> E["Coordinate and protect users"]
    E --> F["Inspect consumer, provider, recent changes"]
    F --> G["Vendor escalation with safe evidence"]
    F --> H["Consumer mitigation / safe scope reduction"]
    G --> I["Verify live behavior and data state"]
    H --> I
    I --> J{"Stabilized?"}
    J -- "No" --> F
    J -- "Yes" --> K["Communicate, monitor, postmortem"]
    K --> L["Fix root cause, contracts, tests, runbooks"]
~~~

Potential data leaks or broken access rules require security/privacy incident channels immediately—never wait for periodic vendor meetings.

### 20.2. When Providers Lag, Fallbacks Must Respect Business Rules

Valid options:

- **Halt new privileged writes** if permissions cannot be safely verified.
- **Serve read-only existing status** where data and permissions allow.
- **Show indeterminate status**—never say "failed" when a request might have committed.
- **Use cached data** only where staleness is permitted, never bypassing capacity or access checks.
- **Pause rollout** of a buggy integration without blindly rolling back data.

Never let registrations proceed as if authenticated without valid permission proof.

### 20.3. Distinguish Three Incident Milestones

| Milestone | Meaning | Example |
| --- | --- | --- |
| **Incident acknowledged** | Owner picks up signal and begins triage. | On-call gets alert and scores severity. |
| **Service restored** | Core service/behavior returns to acceptable state with proof. | Login and status checks work accurately. |
| **Root cause / permanent fix** | Verified fix addresses cause to stop recurrence. | Vendor fixes key rotation; consumer adds regression tests. |

Milestones rarely occur together. **Never rely solely on "vendor says API is back"** without verifying learner records aren't corrupted.

### 20.4. Sample Incident Timeline for Postmortem

| Illustrative Time (+07:00) | Event | Evidence / Open Unknowns |
| --- | --- | --- |
| **09:00** | Login error rate spikes. | Consumer alert; root cause unknown. |
| **09:06** | Support reports learners cannot finish registration. | User impact confirmed; exact count pending. |
| **09:10** | On-call opens incident channel, contacts vendor. | Correlation IDs and versions logged safely. |
| **09:18** | Vendor confirms recent config deploy. | Temporal correlation; causation not yet proven. |
| **09:26** | Both sides agree safe mitigation within authority. | Never disable authz; never edit live data ad hoc. |
| **09:47** | Core login/registration checks pass on live system. | Continue auditing impacted rows and watch regressions. |
| **Post-recovery** | Joint postmortem and backlog updates. | Avoid pinning 100% blame on one party prematurely. |

Data here is **fictionalized**. Real incidents require preserving timelines, evidence, access controls, and regulatory notices per process.

### 20.5. Joint Postmortems Prevent Repeat Outages

Strong postmortems go beyond "vendor messed up, promise not to repeat." Inspect:

- How changelogs and versions were published.
- Could contract tests have caught it earlier?
- Does telemetry distinguish provider vs. consumer errors?
- Do support/escalation SLAs match real business impact?
- Did consumer retries or fallbacks amplify load?
- Who owns preventive actions and proof of completion?

A **blameless postmortem** targets systemic fixes while preserving contractual accountability, data repair, and legal obligations.

## 21. Tracking Vendor Risks and Decision Gates

### 21.1. Risk Registers Are Not Predictions of Every Accident

Useful governance risk records include:

- **Potential event** and root condition/cause.
- **Impact** on users, data, Product Goal, releases, support, or cost.
- **Early signals** or trigger conditions.
- **Likelihood and severity** with grounded rationale—avoid fake mathematical precision.
- **Owner and decision authority**.
- **Prevention, mitigation, and recovery plans**.
- **Review dates** and triggers converting risks into actions or incidents.

Never hide risk behind pretty traffic-light colors. **Low-likelihood, catastrophic security flaws** demand immediate action.

### 21.2. Vendor Dependency Risk Register Template

| ID | Risk | Early Signal | Impact | Mitigation / Prevention | Owner |
| --- | --- | --- | --- | --- | --- |
| **R-01** | Vendor alters token claims unexpectedly. | Changelog, pre-release tests, partner notice. | Broken auth or wrong data access. | Adapter, contract/security tests, upgrade plan. | Tech/service owner & vendor counterpart. |
| **R-02** | Sandbox unready by test gate. | Unconfirmed slot, stalled provisioning. | Missing DoD evidence. | Book early, test consumer side first, re-scope safely. | Integration lead. |
| **R-03** | Provider API hits rate limits. | Rising 429s/latency in load tests. | Learners fail login/registration. | Capacity sizing, valid backoff, load shedding, alerts. | On-call / engineers. |
| **R-04** | Confirmation emails duplicate. | Replay tests and support reports. | User confusion or privacy risk. | Idempotency, deduplication, event contracts. | Consumer + Notifications vendor. |
| **R-05** | Provider v1 sunsets before upgrade. | Official deprecation notice. | Security and operational risk. | Migration plan, compatibility tests, contract calls. | Product + tech/vendor owners. |
| **R-06** | Vendor support lacks emergency line. | Vague terms, failed escalation drill. | Prolonged incident recovery. | Clarify contract, internal on-call and mitigation plan. | Service / commercial owners. |

Severities and owners are **illustrative**, never overriding real accountability. One owner tracks a risk while multiple roles execute mitigations.

### 21.3. Distinguish Risk, Issue, Incident, Defect, and Change Request

| Type | When Used | Example |
| --- | --- | --- |
| **Risk** | Future uncertainty that may hurt objectives. | Vendor plans token contract shift. |
| **Issue / blocker** | Current condition stalling work. | Missing sandbox blocks integration tests. |
| **Incident** | Live outage/impact requiring urgent response. | Widespread learner login failures. |
| **Defect** | Behavior failing verified correctness bars. | Consumer parser rejects valid status. |
| **Change request** | Formal scope/contract modification request. | Add custom API features outside agreement. |

One event can move across categories: compatibility risk → Sprint blocker → live incident → follow-on defect and CR. **Ticket labels never replace impact-matched handling.**

### 21.4. Decision Checkpoints Retire Uncertainty Early

Instead of asking "is the vendor ready?" on launch eve, run checkpoints:

1. **Contract checkpoint:** Behavior, version, permissions clarified?
2. **Test access checkpoint:** Real, permitted envs and test accounts ready?
3. **Integration checkpoint:** Real consumer/provider builds passed required tests?
4. **Security / release checkpoint:** Criteria met and deciders aligned?
5. **Operational checkpoint:** Monitoring, runbooks, support/escalation ready?
6. **Outcome checkpoint:** Are users actually receiving intended value?

These are **risk-based decision questions**, not six new approval boards. Automate or combine steps wherever sensible.

## 22. Measuring Vendor Coordination Effectiveness

### 22.1. Measure Whole-Flow Outcomes, Not Meeting and Ticket Counts

| Signal Group | Suggested Metric | Real Question |
| --- | --- | --- |
| **Flow** | Vendor-dependent PBI cycle time, work item age, WIP, blocked time. | Where and how long do vendors stall value flow? |
| **Dependency responsiveness** | Time from complete request to useful answer or verifiable output. | Which decision or delivery steps lag? |
| **Integration quality** | Contract defect rate, schema rework, re-test loops, contract-to-live lag. | Does cadence mismatch cause late integration breaks? |
| **Release reliability** | Post-upgrade bugs, recovery times, rollback/forward-fix readiness. | Does software stay safe across version shifts? |
| **Vendor operations** | Defined SLI/SLO/SLA, timeout rates, incident severity. | Does provider reliability match real needs? |
| **User outcome** | Registration completions, status errors, auth/status support tickets. | Is the learner journey improving? |
| **Cost / risk** | Rework cost, sandbox/CR fees, on-call load, data risk. | Is this coordination model sustainable? |
| **Learning** | Updated verifications/hypotheses, recurring waits eliminated. | What systemic waits did we permanently shrink? |

Never cite **emails sent, meetings held, tickets opened, or vendor task percentages** as proof that user outcomes improved.

### 22.2. Calculating Blocked Time and Wait Ratio

Illustrative non-overlapping PBI timeline:

| Activity | Duration |
| --- | ---: |
| Clarify and build consumer code | 2 days |
| Wait for vendor API contract | 3 days |
| Update adapter and verify locally | 1 day |
| Wait for testable sandbox | 4 days |
| Run integration tests, fix drift, hit DoD | 2 days |
| **Total cycle time** | **12 days** |

Counting the two direct waits and **assuming zero overlap**:

\[
\text{Blocked time}=3+4=7\text{ days}.
\]

\[
\text{Illustrative wait share}
=\frac{7}{12}\times100\%
\approx58.3\%.
\]

This suggests cutting queues and booking sandboxes early pays off far more than squeezing coding from two days to one. Real projects involve parallel work, shifting contexts, and unlogged waits; **define start/stop timestamps cleanly without double-counting**.

### 22.3. Read Before–After Data Without Jumping to Causality

Suppose the team trials **pre-refinement sandbox booking and automated contract checks**:

| Illustrative Metric | Before (4 weeks) | After (4 weeks) |
| --- | ---: | ---: |
| Comparable PBIs Finished | 10 | 11 |
| Median cycle time | 14 days | 9 days |
| Median vendor blocked time | 6 days | 3 days |
| Contract-mismatch integration bugs | 5 | 2 |
| Confirmed severe data incidents | 0 | 0 |

Cycle time, blocked time, and mismatches dropped. Yet check:

- Were PBIs comparable in type, scope, size, and risk?
- Did the vendor add staff or return from holidays?
- Did Started/Finished and blocked rules stay constant?
- Did vendor churn or test env stability differ?
- Is four weeks long enough to catch post-release escapes?
- Did the vendor push overtime or dump work onto support?

**Before–after correlation never proves absolute causality.** If data guardrails break, intervene immediately—never keep running a harmful trial just for clean sample sizes.

### 22.4. Measure Different Boundaries for Different Questions

Examples:

- **Vendor response time:** Complete request submitted → useful reply per agreement.
- **Vendor deliverable lead time:** Scope agreed → verifiable output delivered.
- **Consumer integration cycle time:** Integration started → Finished criteria met.
- **User value lead time:** Need selected → user capability live within bounds.

Intervals **overlap and start differently**. Never sum them blindly to promise delivery dates, nor compare vendor metrics to Developer metrics as if scopes matched.

### 22.5. Qualitative Feedback Explains the Numbers

Structured talks with engineers on the ground uncover:

- Contracts match, yet sandbox tokens constantly expire.
- Vendor engineers are sharp, yet tickets bounce through three helpdesk tiers.
- Consumers send incomplete questions causing ping-pong loops.
- Identical JSON field names mean different things in two systems.
- Contract support hours miss peak learner traffic.

Those insights inspire targeted tests—**working agreements, ticket templates, contract suites, or architecture shifts**—instead of reflexively buying pricier vendor tiers.

## 23. Deciding When a Vendor Cannot Match Desired Cadence

### 23.1. Practical Decision Tree

~~~mermaid
flowchart TD
    A["Vendor misses required condition by expected gate"] --> B{"Mandatory to deliver safe value?"}
    B -- "No" --> C["Decouple scope / shift PBI / use current capability"]
    B -- "Yes" --> D{"Safe alternative meets same rules?"}
    D -- "Yes" --> E["Assess authority, risk, cost, tests"]
    D -- "No" --> F["Never mark blocked items Done/ready"]
    E --> G{"Alternative fully verified?"}
    G -- "Yes" --> H["Build Increment, release per policy"]
    G -- "No" --> F
    F --> I["Escalate, renegotiate, or pivot plan"]
    I --> J["Update Product Backlog/forecasts, notify stakeholders"]
    H --> K["Monitor outcomes and risks"]
    C --> K
~~~

This tree guides thinking; it **never overrides mandatory governance** around data, safety, contracts, or laws.

### 23.2. Reduce Coupling Before Adding Management Layers

Before merely demanding "vendor, work faster," check:

1. Can we lock contracts earlier and run mocks/compatibility checks?
2. Can we ship safely on the **currently supported** version?
3. Can we slice smaller value that skips optional upgrades?
4. Can adapters, self-service sandboxes, or decoupled releases help?
5. Can env/test slots be booked against need-by dates rather than launch week?
6. Can non-mandatory approvals shrink via controlled automation?
7. If not, what capacity, contract terms, or rights require negotiation?

Never push vendors to drop testing or run chronic overtime just to hit an ungrounded Sprint Goal.

### 23.3. When to Evaluate Switching Vendors

Switching vendors is a strategic call when:

- Mandatory capabilities lose support or safety quality.
- Dependencies cause recurring harm with no credible vendor roadmap.
- Integration, change, ops, and risk costs outweigh value.
- Data, support, or control terms fail real obligations.
- Resilience and recovery fail service criticality.

Assess **total cost of ownership**, migration, contracts, data portability, licensing, IP, skills, and transition drag. New vendors don't automatically shrink dependencies—they often swap **one familiar queue** for fresh unknowns.

### 23.4. Illustrative Option Comparison

| Option | Early Value | Core Risk | When to Consider |
| --- | --- | --- | --- |
| Keep supported current version | Ships matching value fast | Upgrade debt and end-of-support date | Current features/safety already suffice. |
| Wait for new version | Full new capabilities | Slow feedback, vendor-calendar lock | New version is genuinely mandatory. |
| Adapter + compatibility contracts | Cuts codebase-wide churn | Abstraction/test upkeep cost | Contracts shift often or serve many consumers. |
| Buy extra capacity / test slots | Can shrink real queues | Cost, access, uncertain payoff | Capacity/slots are proven bottleneck. |
| Switch to alternative service | Lowers current provider risk | Migration, data, fresh contract | Holistic TCO/risk favors switching. |
| Skip tests and go live | Fake speed | Data corruption, breaches, broken DoD | **Never a valid option** to bypass dependencies. |

### 23.5. When to Hold or Stop

**No-go** is responsible governance when:

- Mandatory access or correctness proof is missing.
- No compatible build exists and no safe workaround works.
- Sunset versions fail operational or safety bars.
- Data recovery post-migration stays unverified.
- High-consequence products lack required incident channels.

Holding a launch isn't Agile failure when grounded in **risk, value, and transparency**. Yet treat repeated No-gos as a cue to fix root coupling rather than accepting passive delays.

## 24. Common Anti-Patterns

| Anti-Pattern | Consequence | Better Practice |
| --- | --- | --- |
| **Force vendor into Daily Scrum** | Wastes time without changing vendor roadmaps. | Design cadence-matched contracts and issue-based syncs. |
| **Batch every edit for next vendor release** | Huge batch sizes, long feedback loops. | Slice work, stay on safe active versions, use adapters/contract checks. |
| **Treat vendor roadmaps as hard dates** | Overpromises unready capabilities. | Log confidence, need-by gates, delay fallbacks. |
| **Request sandbox in the final week** | Zero time left to fix mismatches. | Book test slots and access during refinement. |
| **Green mocks = integration Done** | Hides missing proof on real provider. | Separate test layers; require DoD-grade proof. |
| **Vendor acceptance = product value delivered** | Users still fail end-to-end tasks. | Verify end-to-end journeys and monitor outcomes. |
| **Skip access checks when IdP lags** | Data exposure and unauthorized actions. | Enforce fail-safe errors, never auto-grant access. |
| **Treat feature flags as security** | Endpoints remain open to direct calls. | Enforce server authn/authz and run negative tests. |
| **Blame vendor for every bug** | Misses consumer bugs, bad fallbacks, retry loops. | Investigate on facts and shared accountability. |
| **Break contracts without notifying consumers** | Live production outages. | Versioning, changelogs, contract tests, deprecation policy. |
| **Demand simultaneous big-bang deploys** | Coupled releases, painful rollbacks. | Build compatibility for independent staged rollouts. |
| **Disable integration tests for fast CI** | Late escapes and rising risk. | Tier suites, parallelize, keep mandatory checks intact. |
| **Copy live PII into sandboxes** | Privacy, contract, and security breaches. | Authorized test data, strict access, audit trails. |
| **Hide vendor-blocked cards to shrink WIP** | Fake clean metrics; aging items vanish. | Keep workflows and item ages completely honest. |
| **Treat every question as a paid CR** | Blurs clarifications, defects, and scope growth. | Check contracts and evidence via clear triage rules. |
| **PO agrees to commercial shifts alone** | Oversteps authority, creates contract risk. | Partner with commercial/legal owners. |
| **Measure only vendor reply days** | Blind to output quality and user impact. | Combine flow, integration, severity, and outcomes. |
| **Confuse SLA with SLE** | False promises on obligations. | Keep definitions, sources, and terms exact. |
| **Escalate by CC'ing executives without options** | Adds noise and delays decisions. | State options, needed authority, impact, checkpoints. |
| **Release freeze = stop all work** | Wastes test and prep time. | Keep learning and safe integration moving in bounds. |
| **Assume code rollback undoes data edits** | Side effects persist, leaving corrupt state. | Build real data migration/recovery plans. |
| **Prioritize purely by vendor calendar** | Builds easy leftovers over user value. | PO orders by value/risk; adapt when facts shift. |
| **Blame-focused postmortems** | Both sides hide flaws; outages repeat. | Run evidence-based postmortems keeping accountability clear. |
| **No contract exit plan** | Severe lock-in on data, access, knowledge. | Maintain export, revocation, migration, verification exit plans. |

## 25. Adoption Roadmap for Vendor-Dependent Agile Teams

### Step 1 — Pick One Concrete Value Journey

E.g., **learners register for free courses**. State real scope, non-negotiable risks, and Product Goal. Avoid boiling the ocean across every company vendor before guiding real work.

### Step 2 — Observe Real Vendor Workflows and Cadences

Gather facts:

- Intake channels, responders, supported contracts?
- Release calendars, test windows, contractual support hours?
- Which approvals are mandatory vs. habit?
- Which past PBIs stalled, broke integration, or reworked?
- Are permissions, docs, changelogs, sandboxes, and escalation paths clear?

Never assume vendor Sprints or SLAs without confirmation.

### Step 3 — Map Top Dependencies and Decision Rights

For **highest-impact dependencies**, log:

1. Consumer/provider, owners, authorities.
2. **Verifiable** outputs or conditions.
3. Contract/version, schedule, need-by dates.
4. Impact on DoD, users, data, cost.
5. Mitigations, tests, escalation, recovery plans.

Separate **vendor-confirmed facts** from **internal guesses**.

### Step 4 — Select Coupling-Reduction Tactics

Check sequentially:

- Can safe slices ship on current capabilities?
- Do contract-first and adapters prevent widespread edits?
- Do tests/mocks/sandboxes verify early without faking proof?
- Can environments or routine requests go self-service safely?
- Do compatible transitions decouple deployment timing?
- Are negotiation paths clear for vendor limits?

### Step 5 — Build Linked Two-Cadence Plans and Checkpoints

Make explicit:

- What Agile teams deliver/learn in short loops.
- Which vendor dates are committed vs. unconfirmed.
- Need-by gates for contracts, sandboxes, live builds, release calls.
- Fallback plans if dates slip.

Schedules need not match; **prerequisites and verification proof must align**.

### Step 6 — Run One Small Improvement Trial

Pick a measurable snag, e.g.:

> "IdP-dependent PBIs wait too long for sandboxes; booking slots at refinement and writing compatibility tests upfront will cut blocked time without raising integration bugs."

Trial narrowly with baseline, primary metric, data/access guardrails, and review date.

### Step 7 — Measure End-to-End and Adjust

Track blocked time, cycle time, item age, contract defects, incidents, and user task completion. If consumer metrics lift while pushing unreasonable load onto vendor ops or support, **assess the whole system**, not local dashboards alone.

### Step 8 — Standardize What Works

With solid evidence:

- Update vendor ticket templates, working agreements, contacts.
- Expand contract/security/integration tests.
- Maintain adapters, versioning, migration rules.
- Embed release readiness and runbooks into normal flow.
- Renegotiate contracts or capacity under authority if warranted.
- Set triggers to re-inspect when vendor versions or Product Goals shift.

A disproven experiment still succeeds if it drops useless rituals; **never treat user-harming trials as acceptable "fast learning."**

## 26. Practice Exercises and Solution Guidance

### Exercise 1 — Classify Cadence Types

A team runs two-week Sprints. Partners exhibit:

1. IdP ships features quarterly, yet current APIs run 24/7.
2. Partner ops approves production configs only on scheduled days.
3. Email provider intakes CRs monthly.
4. Security mandates reviews for new data processing.
5. Vendor handles critical outages 24/7, routine requests business-hours only.

**Task:** Classify **development, release/deploy, contract/change, compliance, and support cadences**. Which ones vanish if the vendor joins Daily Scrum?

**Guidance:** (1) development/version cadence; (2) ops/deploy schedule; (3) commercial intake cadence; (4) safety/compliance control; (5) tiered support cadences. None vanish from daily meetings; address via contracts, evidence, authority, and decoupling.

### Exercise 2 — Separate Mandatory Conditions from Wishes

Team builds free-course self-registration. Current IdP supports needed auth and claims; a version launching in two months adds a nicer login UI. All current safety checks pass. Someone proposes delaying everything until the new UI arrives.

**Task:** Propose at least two value slices and what must be verified first.

**Guidance:** Ship the registration journey on the supported IdP if access, data, and DoD pass; queue the nicer login UX as a later improvement PBI. If the new version fixes mandatory safety flaws or v1 nears sunset, do not skip it. Verify versions, rights, and real scope.

### Exercise 3 — Vendor Acceptance vs. Increment Done

Vendor delivers an auth API with green unit tests and signed acceptance. Web team has not run real-token integration tests; the lookup API lacks checks restricting learners to their own records.

**Questions:**

1. Could the vendor deliverable validly meet contract acceptance?
2. Is the product registration Increment Done?
3. What extra evidence is needed?
4. Who must collaborate?

**Guidance:** Vendor acceptance follows contract terms and may be valid; yet the product Increment **fails safe DoD** without integration and authorization checks. Need contract/integration/security tests, user journey checks, and data validation across Developers, QA, security, and vendor contacts.

### Exercise 4 — Write an Actionable Dependency Entry

Vendor says v2 sandbox may open next week, unconfirmed. Registration status lookup depends on v2 token-expiry tests if upgrading.

**Task:** Draft an entry covering consumer/provider, condition, need-by gate, owner, risk, fallback, and verification criteria.

**Guidance:**

~~~text
ID: V-TEST-01
Consumer: Course registration team
Provider: Identity provider
Need: v2 sandbox and test accounts for token-expiry verification
Status: Tentative, slot/access unconfirmed
Need-by gate: Before pulling v2-upgrade PBIs into Sprint
Impact: Missing DoD proof if PBIs depend on v2
Owner: Integration lead & vendor technical contact
Decoupling: Continue safely on v1 if scope allows;
            test consumer mocks first without mistaking mock for E2E
Closure: Expiry/authn/authz tests pass against real provider build
~~~

### Exercise 5 — Craft a Strong Vendor Request

Current ticket: **"Vendor please rush the API, our Sprint is late."**

**Task:** Rewrite under 150 words covering business goal, contract/version, blocked case with proof, exact need, need-by gate and fallback, with zero leaked secrets/PII.

**Guidance:** Name exact endpoints/tests blocked, sanitized correlation IDs, DoD impact, and option to stay on current contracts if valid. Never use "urgent" instead of real impact and proof.

### Exercise 6 — Analyze a Change Request

A vendor builds notifications. After locking contractual email templates, the Product Owner wants SMS alerts plus opt-in history. Vendor quotes extra cost.

**Question:** What is clarification vs. scope growth? Who orders vs. approves terms?

**Guidance:** Clarifying existing template semantics is clarification; adding SMS/consent tracking is likely new capability. PO orders the Product Backlog by value in Scrum; contract owners approve terms and pricing. Confirm privacy and consent rules too.

### Exercise 7 — Pick a Test Strategy with Scarce Sandbox Slots

Team has unit/contract tests for current IdP, a fake token mock, one weekly v2 sandbox slot, and DoD requiring integrated system and permission proof.

**Task:** Assign tests to continuous runs vs. sandbox slots. Can items be marked Done before live provider checks pass?

**Guidance:** Run unit/contract/logic security tests continuously; prep data/scenarios so weekly sandbox runs verify issuer/audience/expiry/permissions live, followed by eligible integration/E2E. Never equate mocks with real builds; missing mandatory DoD proof means not Done.

### Exercise 8 — Interpret Blocked-Time Data

A PBI spends 2 days coding, 3 waiting on contract, 1 updating adapter, 4 waiting on sandbox, 2 integrating/verifying—**non-overlapping**.

**Task:** Calculate cycle time, vendor blocked time, and wait ratio. Propose one improvement trial and guardrails.

**Solution:**

\[
\text{Cycle time}=2+3+1+4+2=12\text{ days}.
\]

\[
\text{Blocked}=3+4=7\text{ days};\quad
\text{Share}=7/12\times100\%\approx58.3\%.
\]

Trial booking sandboxes during refinement and locking example-backed contracts pre-coding. Guardrails: keep access/integration tests intact; avoid raising post-release bugs. Watch overlapping times and item variation in real life.

### Exercise 9 — Breaking Change and Legacy Clients

IdP plans claim edits and retiring an old endpoint. New web runs alongside un-updated legacy clients.

**Task:** Plan 1) affected consumer inventory, 2) real behavioral breaking check, 3) dual-version contract tests, 4) transition and sunset dates, 5) rollback/forward-fix rules, 6) handling if legacy version holds a critical vulnerability.

**Guidance:** Keep compatible dual support while vendor permits and safety holds; use adapters/versioning, contract tests, client telemetry, and retire when safe. Never retain unsafe versions just to avoid edits. Govern releases by risk, authority, and policy.

### Exercise 10 — Design a Joint Incident Flow

Learners cannot log in. IdP status says healthy; consumer logs show signature validation errors. Both sides blame each other.

**Task:** Propose a five-step evidence-driven resolution flow.

**Guidance:**

1. Triage impact and trigger incident response if warranted.
2. Capture timestamps, versions, correlation IDs, and sanitized error signals safely.
3. Check consumer key rotation, issuer/audience config, caches, and provider settings.
4. Escalate to vendor with concrete comparison requests; mitigate user harm safely.
5. Verify live learner behavior and data post-fix; run postmortem and update contracts/tests/runbooks.

Never skip signature checks or email live private keys/tokens to debug quickly.

### Exercise 11 — Distinguish SLA, SLO, SLE, and Response Targets

Vendor advertises "99.9% uptime" and business-hours support reply. Scrum Team forecasts "90% of integration PBIs finish within 15 days" from history.

**Question:** Which is SLA, SLO, SLE? Can you infer max recovery time or vendor feature delivery dates?

**Guidance:** "99.9% uptime" is an **SLA** only inside a contract with terms/remedies; otherwise an **SLO** target. The PBI distribution forecast is an **SLE** if properly defined. Business-hours response target differs from resolution time. Neither uptime nor reply targets commit recovery caps or feature calendars.

### Exercise 12 — Product Owner Scope Prioritization

Product Goal: accurate free-course self-registration. Items: **A** duplicate-request protection (team-owned, needs integration test); **B** view own status (works on verified current IdP); **C** vendor's new login UI (no sandbox yet, non-mandatory); **D** new notification email template (awaiting CR, assumed optional).

**Task:** Order with rationale, name non-skippable risks, and reply to a stakeholder pushing C first.

**Guidance:** A guards data correctness and B directly fulfills Product Goal—tackle both first meeting DoD/value. C and D await vendor readiness or authority; re-evaluate only if authorities confirm they are mandatory. PO orders Scrum backlog yet never waives security or overrides contracts.

### Exercise 13 — Evaluate Before–After Results

After adopting contract-first and early sandbox booking, four weeks show 10 Done PBIs, 14-day median cycle time, 6-day median blocked time; next four weeks show 11 Done, 9-day cycle, 3-day blocked.

**Task:** Write an evidence-grounded conclusion noting two unknowns and why it cannot automatically generalize to every vendor.

**Guidance:**

> "Illustrative data shows median cycle and blocked times fell during observation—an encouraging signal. Yet PBI comparability and vendor staffing shifts remain unknown; track quality, escaped defects, and rework longer before generalizing broadly."

Never assume every vendor will speed up by exactly three days; vendors under stricter compliance or support models need tailored tactics.

### Exercise 14 — Choose Among Four Decoupling Options

Identity vendor lacks a capability needed for a new security mandate. Options: A) Stay on old version and disable control to finish Sprint; B) Wait for verified vendor build and defer dependent work; C) Switch to another qualified provider after tech/legal/commercial review; D) Re-scope behavior away from that capability if authorities confirm compliance holds.

**Task:** Which must be rejected, which considered, and who decides?

**Guidance:** Reject A (drops mandatory control). B stays safe pending proof. C and D are viable if truly compliant and authorized—weighing migration cost, data, contracts, DoD, and outcomes. Neither is a solo PO decision when security and contracts apply.

### Exercise 15 — Draft a Coordination Improvement Experiment Card

Pick one issue (late sandboxes, repeat contract mismatches, incomplete tickets, support ping-pong) and design a **PDCA** trial: 1) baseline, 2) If…then…because hypothesis, 3) small scoped tweak, 4) primary metric + two guardrails, 5) owners, authority, review schedule, 6) actions if better, flat, or harmful.

**Sample:**

> "If sandbox requests are logged during PBI refinement with standardized test-account/version specs and vendor contacts, sandbox blocked time will fall because both sides gain prep lead time before test slots."

Primary metric: PBI sandbox-need to **usable environment**. Guardrails: mandatory tests keep running; zero excess permissions/data; no unreasonable vendor overload. If flat, examine capacity or contract blocks instead of adding reflex meetings.

## 27. Checklist for Coordinating with Different-Cadence Vendors

### Before Selecting PBIs or Committing Scope

- [ ] Described **user outcomes**, not just vendor deliverables.
- [ ] Identified truly required vendors vs. optional capabilities.
- [ ] Separated active, planned, and end-of-support versions.
- [ ] Verified partner development, intake, release, test-access, support, and approval cadences.
- [ ] Named Product Owner plus commercial, technical, and operational authorities.
- [ ] Listed **non-negotiables**: data, security, DoD, statutory duties, recoverability.
- [ ] Checked for **safe independent value slices** not blocked on vendor upgrades.
- [ ] Recorded unverified vendor promises as **assumptions/risks**, not guarantees.

### Mapping Dependencies and Contracts

- [ ] Every dependency states **consumer, provider, output, version, owner, and verification bar**.
- [ ] **Need-by gates** precede release crunch to allow scope/plan shifts.
- [ ] Contracts/examples cover success, errors, permissions, and unknown states.
- [ ] Distinguished technical contracts, commercial acceptance, DoD, and release rules.
- [ ] Test environments, accounts, and authorized data sources confirmed.
- [ ] Schema/contract change and breaking-change notice rules agreed.
- [ ] Commercial change/spend authorities identified.
- [ ] Missed-milestone fallbacks ready, including **No-go**.

### Building and Integrating

- [ ] Consumer unit tests run continuously inside team control.
- [ ] Contract/compatibility checks cover target provider versions.
- [ ] Mocks/stubs labeled clearly, never mistaken for live integration.
- [ ] Required integration/security/E2E suites run in proper environments.
- [ ] Zero unauthorized copying of live PII or production secrets into sandboxes.
- [ ] Timeouts, invalid tokens, rate limits, retries, and failure modes tested.
- [ ] Schema/API updates carry compatibility transitions and safe sunsetting.
- [ ] Adapters/flags/fallbacks never replace authn/authz or data correctness.
- [ ] Unready provider checks stay **Not Run / Blocked**, never faked PASS.
- [ ] Consumer/provider versions and correlation IDs stay traceable per access policy.

### Managing Scrum and Kanban

- [ ] Product Backlog ordered by value and risk, not blindly chasing vendor calendars.
- [ ] Sprint Goals stay achievable within known external dependencies and uncertainty.
- [ ] Developers target DoD-compliant Increments, not isolated coding tasks.
- [ ] Multi-team single products share Product Goal, Product Backlog, Product Owner, and DoD.
- [ ] Vendor-waiting items stay visible in WIP and work item age per workflow.
- [ ] Track blocked time and dependency age rather than masking wait from cycle time.
- [ ] Use Kanban SLEs cleanly without confusing them with vendor SLAs.
- [ ] Keep technical/authority escalation fast; never stall urgent issues for weekly calls.
- [ ] Retrospectives/flow reviews target root causes of repeat waits with verifiable trials.

### Before Release

- [ ] Increment meets Definition of Done and mandatory checks.
- [ ] Vendor acceptance never substitutes for integrated product proof.
- [ ] Live contracts/versions match consumer scope.
- [ ] Deploy window, permissions, and required approvals confirmed.
- [ ] Rollout/stop/rollback/forward-fix plans cover **data and side effects**.
- [ ] Release notes, known limits, and Support impacts ready.
- [ ] SLIs/monitoring, alerts, and runbooks cover cross-system faults.
- [ ] On-call and vendor escalation lines staffed for target impact.
- [ ] Unverified limits resolved or dependent paths kept off.

### Support and Incident Response

- [ ] Support verifies user issues without requesting passwords/tokens or excess PII.
- [ ] Single incident owner tracks end-to-end state **across teams and vendors**.
- [ ] Proven causes separated from unconfirmed hypotheses.
- [ ] Inspect consumer logic, provider health, config, versions, and data impact.
- [ ] Fallbacks never grant access or fake success during outage.
- [ ] Communicate impact scope, status, and update cadence honestly.
- [ ] Recovery confirmed by **live user behavior and data**, not vendor green lights alone.
- [ ] Postmortems yield owned preventive actions with verification proof.

### Assessing and Improving the Relationship

- [ ] Inspect blocked time, cycle time, item age, quality, cost, and outcomes in context.
- [ ] Never compare metrics across mismatched measurement boundaries.
- [ ] Never trade user outcomes for email/meeting/ticket counts.
- [ ] Review before–after trends with confounders and guardrails.
- [ ] Reduce repeat waits via contracts, self-service, versioning, or slicing.
- [ ] Amend contracts or ownership via proper authority.
- [ ] Maintain upgrade, end-of-support, transition, and exit plans.
- [ ] Learners get reliable service despite differing development cadences.

This checklist is a **practical prompt set**, not a uniform approval form for all vendors. Low-risk integrations need lighter flows; sensitive data or regulated domains demand matching proof and authority.

## 28. Summary

Agile teams do not need to control every vendor's internal cadence to deliver adaptive products. You control **how needs are clarified, value is sliced, contracts are shaped, integrations are verified, risks are governed, and outcomes inform adaptation**.

Effective coordination requires:

1. **Knowing real vendor cadences:** Build, release, approval, support, security, and commercial cycles often differ.
2. **Centering user value:** Product Goals and usable behaviors order the work—not vendor calendars alone.
3. **Logging verifiable dependencies:** Who needs what, exact version, need-by gate, impact, and decider.
4. **Cutting coupling:** Lean on safe current capabilities, vertical slices, adapters, backward compatibility, contract tests, CI, and controlled test envs.
5. **Integrating early and honestly:** Mocks and contract suites cut waiting yet never replace live provider, data, and permission proof for DoD.
6. **Respecting decision rights:** PO orders value; Developers build Increments; commercial/security/ops owners decide within their mandates.
7. **Clear joint incident ops:** Escalation, runbooks, monitoring, cross-party recovery ownership, and evidence-backed postmortems.
8. **Measuring end-to-end flow:** Shrink wait times without inflating defects, data loss, security risk, or support overload.
9. **Adapting when facts shift:** Adjust scope, versions, priorities, or plans on evidence instead of clinging to broken dates.

In **Scrum**, vendor coordination preserves Product Goal, Sprint Goal, DoD, and integrated Increments. **Kanban** reveals waiting queues, WIP limits, and item/dependency aging. **XP / CI** brings technical feedback forward, while **Lean** cuts queues and avoids local optimizations that shift costs onto partners.

**The goal is never forcing vendors to look "Agile just like us." It is connecting differing cadences through crisp contracts, early verification, and transparent decisions to deliver trustworthy learner value.**

### Key Glossary

| Term | Meaning |
| --- | --- |
| **Vendor / supplier / provider** | External partner supplying capabilities, products, services, or deliverables to a consumer. |
| **Consumer** | System/team consuming a provider's contract or service. |
| **Cadence** | Recurring rhythm of development, decisions, releases, support, or approvals. |
| **Cross-team / external dependency** | Prerequisite or output from another party needed to finish an outcome. |
| **Dependency register** | Record tracking needed output, owner, version, gate, status, impact, and mitigation. |
| **Decision checkpoint** | Evidence-inspection point choosing continue, adjust, or stop. |
| **Contract** | Technical interface agreement or binding commercial obligation, by context. |
| **Change request** | Formal proposal to alter contractual scope or terms. |
| **Contractual acceptance** | Formal acceptance of a deliverable against contract criteria. |
| **Acceptance criteria** | Specific behavioral conditions required for a work item/capability. |
| **Definition of Done (DoD)** | Scrum commitment defining Increment quality state. |
| **Increment** | Integrated, usable product slice meeting DoD. |
| **Product Goal / Sprint Goal** | Long-term product objective / coherent Sprint objective in Scrum. |
| **API contract / schema** | Interface spec and data semantics between consumer and provider. |
| **Consumer-driven contract testing** | Consumers express expectations used to verify provider compatibility in agreed scope. |
| **Compatibility / breaking change** | Safe multi-version operation / edit breaking existing consumers. |
| **Deprecation / end-of-support** | Advance retirement notice / end date of policy-backed support. |
| **Adapter / anti-corruption layer** | Boundary translating external contracts into stable internal models. |
| **Mock / stub** | Simulated component aiding early dev/testing; never replaces live integration. |
| **Sandbox** | Vendor-provided test env with specific limits/configs potentially differing from production. |
| **Expand–migrate–contract** | Staged compatibility, transition, and legacy-removal pattern for schemas/APIs. |
| **Feature flag** | Runtime activation control; never substitutes for authentication/authorization. |
| **Canary / phased rollout** | Gradual activation in bounded scope to verify and cap blast radius. |
| **Circuit breaker / fallback** | Isolation stopping cascading dependency faults / safe degradation path. |
| **Idempotency** | Processing retried requests per rules without unintended duplicate side effects. |
| **CI / TDD / XP** | Continuous Integration / Test-Driven Development / Extreme Programming engineering practices. |
| **SLI / SLO / SLA** | Service Level Indicator / Objective / Agreement. |
| **SLE** | Kanban probabilistic completion-time expectation. |
| **WIP / cycle time / work item age / throughput** | Metrics for open work, elapsed finish time, active item age, and completion rate. |
| **Blocked time / dependency age** | Measured stalled duration / elapsed age of an unmet dependency. |
| **Go / No-go** | Authorized, evidence-based decision whether to proceed with release/deploy. |
| **Rollback / forward fix** | Reverting version/config vs. shipping a safe forward patch. |
| **Incident / severity / escalation** | Service disruption needing action / impact tier / routing to right authority or expertise. |
| **Blameless postmortem** | Systems-focused incident review avoiding blame as a substitute for root-cause analysis. |
| **RACI / ADR** | Responsibility-clarification matrix / Architecture Decision Record. |
| **PDCA** | Plan–Do–Check–Act: iterative improvement via hypothesis, trial, check, and adaptation. |
