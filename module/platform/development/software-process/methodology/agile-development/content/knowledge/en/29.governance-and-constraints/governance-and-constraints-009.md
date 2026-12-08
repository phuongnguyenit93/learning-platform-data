# Adapting in Legacy Systems or Release-Constrained Environments

An online learning platform wants to add **"Resume Lesson in Progress."** Yet learning progress currently writes to a legacy learning management system (LMS): APIs are incomplete, data syncs via nightly batches, test environments lack representative data, and production permits deployments only during one approved change window per month. Certain edits must also meet access-control, audit, and data-recovery rules.

The Scrum Team still works in two-week Sprints. Developers push for Continuous Integration, the Product Owner wants early learner feedback, operations worries about migration risks, and stakeholders ask: "If we can't release weekly, does Agile even make sense?"

**Yes.** Agile never means *abandoning controls* or *shipping every commit straight to production*. Agile means **delivering incremental value, inspecting outcomes, and adapting from feedback**. In release-constrained settings, teams still accelerate learning loops, shrink changes, integrate continuously, build quality proof, and cut risk **even when live production deploys stay tied to fixed windows**.

The crux is separating:

- **Real constraints** to uphold: safety, law, privacy, data integrity, contracts, operational calendars.
- **Current technical limits** to understand and improve: legacy APIs, tight coupling, missing tests, env dependencies, manual deploys.
- **Mutable governance habits**: redundant approval layers, unused status reports, waiting until Sprint end to test integration.
- **Adaptability we can still build**: small slices, layered tests, crisp contracts, safe trials, transparent backlogs, evidence-driven improvement.

This lesson belongs to **Governance and Constraints** in **AGILE_DEVELOPMENT**. It ties Agile values and principles to **user stories, Product Backlog, Scrum, Kanban, XP, and flow metrics** so teams choose smart ways of working when **lacking full control over legacy systems or release calendars**.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **legacy systems**, **technical debt**, **operational constraints**, **compliance duties**, and **organizational habits**.
2. Separate **development, integration, verification, deployment, and release**; explain why Sprints and release windows need not coincide.
3. Clarify boundaries of **Definition of Done (DoD)**, **Increment**, and **release readiness**, never using production limits to excuse subpar quality.
4. Classify change risk across **impact, reversibility, data, security, dependencies, and observability**.
5. Gather **trustworthy verification proof** when legacy setups resist testing: characterization tests, unit tests, contract/integration tests, clean test data, and CI.
6. Apply **seams, adapters, anti-corruption layers, strangler-style migration, expand–migrate–contract**, and feature flags appropriately.
7. Design a **vertical slice** delivering user value without rewriting the entire legacy platform.
8. Plan around **change windows, approval gates, release trains, or freeze periods** while keeping short feedback loops alive.
9. Build realistic **rollback, roll-forward, migration, and data-recovery** plans, knowing toggling a flag never undoes persisted writes.
10. Surface dependencies and options transparently across **Product Backlog, Sprint Planning, Sprint Review, Retrospective, and Kanban**.
11. Measure **work item age, WIP, cycle time, approval wait time, escaped defects, and outcomes**, never grading individuals by deploy counts.
12. Present stakeholders with an adaptation proposal that **never trades away privacy, quality, or mandatory obligations**.

## 2. Legacy Does Not Mean "Worthless" or "Must Rewrite"

### 2.1. What Is a Legacy System?

A system is *legacy* when it already exists, serves active usage, and is hard to change safely today. It may:

- Run older languages or frameworks.
- Sit on hard-to-migrate schemas or APIs tied to many clients.
- Depend on batch jobs, maintenance outages, or rigid ops rules.
- Lack automated tests, current docs, or broad system knowledge.
- Encode years of accumulated business rules.
- Carry security, compliance, or partner-contract bindings.
- Support **real users and vital business workflows**.

**Code age is not the sole metric.** A brand-new app with high coupling, zero tests, and fragile deploys can be harder to change than an older, well-tested, clean-contract system.

### 2.2. Never Blame Predecessors for Old Code

Past design choices often fit their era's requirements, hardware limits, deadlines, or rules. Software still running in production **carries live business value and embedded domain knowledge**.

Better framing:

> "Adding one progress state currently touches three batch jobs and two APIs, with zero automated regressions covering completed courses. That structure makes new changes slow and risky."

That beats "this code is junk, rewrite it all," because it isolates **verifiable bottlenecks**.

### 2.3. Technical Debt Differs from Legacy Systems

- **Legacy system:** Existing software with live operational context and dependencies.
- **Technical debt:** Metaphor for design trade-offs or structures adding future change effort/risk.
- **Bug:** Behavior violating expected correctness.
- **Security / compliance duty:** Mandatory condition governed by risk and accountability.
- **Unbuilt feature:** Product scope simply not yet prioritized.

Not all old code is debt, and **never call an active harmful vulnerability "debt" to postpone protecting users**.

## 3. Classify Constraints Before Choosing How to Adapt

| Constraint Type | Legacy LMS Example | Questions to Clarify |
| --- | --- | --- |
| **Technical** | SOAP APIs, rigid schema, batch sync | Which contracts, adapters, tests, and safe migration steps work? |
| **Data** | Years of progress rows, inconsistent records | Source of truth, conversion rules, recovery, privacy? |
| **Operational** | Monthly production deploy window | Which windows, why, any low-risk or emergency lane? |
| **Safety / security** | Account access rules, sensitive learner records | Mandatory controls, proof, authorized owners? |
| **Legal / contractual** | Data retention or deletion mandates | Exact obligations, confirmers, applicable scope? |
| **Organizational** | Only one admin holds deploy rights | Can authority clarify, evidence automate, backups train? |
| **Resource / env** | Staging lacks production parity | Can synthetic data, contract tests, rehearsals fill gaps? |
| **Product** | Enterprise clients accept upgrades on fixed cycles | Can prototypes or other pilot groups validate early? |
| **Partner** | External API lacks rollback/old-version support | Compatibility rules and version-drift plans needed? |

### 3.1. "Mandatory" Claims Need Sources and Authorities

Hearing "compliance forbids releasing more than once a month," ask:

1. Is this a **law, contract clause, or internal policy**?
2. Which document defines its exact scope and terms?
3. Who holds authority to interpret or approve exceptions?
4. Are **emergency, standard, and low-risk** tiers defined?
5. Which exact evidence is needed before and after change?
6. Can evidence prep automate while still fulfilling rules?

Never dismiss rules as "pure bureaucracy," yet never treat an **unverified habit** as permanent law.

### 3.2. Map Constraints Instead of Listing "Impossibles"

Practical table:

| Current Limit | Confirmed Source | Impact | Non-Negotiable | What We Can Try Improving |
| --- | --- | --- | --- | --- |
| Monthly Saturday-night release | Approved ops calendar | Features wait for next slot | Zero unauthorized prod deploys | Stronger CI, rehearsals, smaller release bundles |
| Schema edits need DBA approval | Data policy | Waits for review/migration | Never alter live data ad hoc | Expand–contract design and early DBA review |
| No real data in dev | Security policy | Hard to repro rare bugs | Never load PII into dev | Synthetic data, valid masking, authorized replays |
| Legacy API lacks versioning | Partner contract | Hard to alter responses | Never break active clients | Adapters/compat layers, contract tests |
| Single expert knows batch job | Knowledge silo | Releases tied to one person | Never grant unauthorized access | Pairing, runbooks, rehearsals, trained backups |

Seeing both sides clarifies **bounds to honor** vs. **friction to fix**.

## 4. Agile Never Requires Every Cadence to Match

### 4.1. Six Distinct States Often Confused

| State | Question Answered | What Remains Unproven |
| --- | --- | --- |
| **Implemented** | Code written? | Not necessarily integrated or verified |
| **Integrated** | Merged into shared product branch? | Not necessarily meeting DoD |
| **Verified / Done** | Increment meets defined quality bar? | Not necessarily exposed to users |
| **Deployed** | Artifact/config placed into target env? | Feature may still sit dark/off |
| **Released** | Enabled for which user group? | Not necessarily producing desired outcome |
| **Validated** | Evidence shows users get benefit? | Does not guarantee zero long-term risks |

**Deployment** and **release** may coincide in simple setups or split via feature flags/entitlements. Even when dark, code deployed to production must be assessed for impact.

### 4.2. Sprints Are Not Mandatory Release Cycles

Per *Scrum Guide 2020*:

- Sprints last **one month or less**, driving inspect-and-adapt cycles.
- A Sprint can yield **multiple Increments**.
- Increments can deliver before Sprint end.
- **Sprint Review is not a release gate** for delivering value.
- PBIs missing **Definition of Done** never count as Increments.

Thus, two-week Sprints alongside monthly production windows work cleanly in Scrum when teams **build usable Done Increments**, gather feedback, and release on verified criteria.

### 4.3. Separate Done from Release Readiness

- **Definition of Done:** Shared Increment quality commitment. Multiple Scrum Teams on one product share **one DoD**.
- **Release readiness:** Operational, commercial, and compliance readiness to expose a change—potentially covering deploy windows, control packets, on-call staffing, backups, or partner notices.
- **Validation:** Checking whether the solution helps users, before and after production, via fitting trials.

**Never lower DoD to mark work "Done before the approval cutoff."** Keep incomplete PBIs un-Done or trim scope; release calendars never redefine quality.

### 4.4. Example Three-Track Month

```text
Week                  1             2             3             4
Development       [ small PBIs+CI ] [ small PBIs+CI ] [ polish + CI ]
Scrum             |-- Sprint 1 --|  |-- Sprint 2 --|
Verification      unit/API/contract/CI per change; risk-based E2E
Validation        prototype/pilot trials         inspect outcomes
Release           prep packet         rehearsal   prod window
                                                      |
                                                  post-release watch
```

This illustrates **distinct rhythms**, not a rule forcing all teams into week-4 releases. Between windows, keep verifying and learning through authorized channels.

## 5. Agile Value Persists Even When Production Changes Infrequently

### 5.1. Early Feedback Rarely Requires Broad Production Releases

Teams test product hypotheses via:

- Learner interviews on locating lessons.
- Observing current journeys and drop-off points.
- Prototypes decoupled from production data.
- Task testing on synthetic data or authorized test accounts.
- Demoing Done Increments to stakeholders in safe envs.
- Early usability and accessibility reviews.
- Bounded pilots inside approved scope.

Separate **qualitative/prototype proof** from **live production outcomes**. Never claim "proven higher course completion" because five people liked a demo.

### 5.2. Incremental Delivery Differs from Continuous Release

A team can build sequential value slices:

1. Resolve exact latest lesson per authenticated account and permissions.
2. Place Resume action clearly in one primary screen.
3. Handle completed lessons/courses cleanly.
4. Handle expired course entitlements.
5. Add multi-device sync once evidence confirms demand.

Every slice meets quality, integrates cleanly, and delivers clear behavior. You can hold **Done Increments awaiting an approved production window**.

**Never stack months of unintegrated code and call it "incremental delivery"** just because components are coded.

### 5.3. Shrinking Change Batches Is Valuable on Its Own

Even on monthly windows:

- Integrate small commits/PRs daily.
- Avoid long-lived feature branches.
- Keep tests fast and dependable.
- Build release artifacts from verified mainline code.
- Decouple high-risk edits where feasible.
- Tier changes to streamline evidence reviews.
- Track clearly what rides which window.

**Infrequent release windows never force developing in one giant batch.**

## 6. Investment Strategy: Patch, Wrap, or Replace Legacy?

### 6.1. No Single Strategy Fits Every Legacy System

| Strategy | When Viable | Risks to Weigh |
| --- | --- | --- |
| **Keep and monitor** | Stable, low-change area with tolerable risk | Costs and security exposure evolve over time |
| **Add tests + small refactors** | Existing behavior useful, code fragile | Tests may lock in bugs; separate bugs from rules |
| **Adapter / anti-corruption layer** | Legacy API/data models clash with new needs | Adapters can bloat and hide defects |
| **Strangler-style migration** | Traffic/behaviors can route incrementally to new code | Dual paths raise temporary complexity |
| **Expand–migrate–contract** | Schemas/contracts must shift while legacy clients run | Compatibility, sync drift, hard rollbacks |
| **Large-scale rewrite** | Incremental fixes unsafe or platform obsolete | Repeats old bugs, loses domain lore, delays value |
| **Buy / swap service** | Commodity needs solved better off-the-shelf | Migration, lock-in, contracts, hidden rules |

**Never decide from tech age alone.** Weigh expected change rate, data risk, upkeep cost, testability, and product value.

### 6.2. Crucial Design Questions

- Which parts stay **quiet** vs. change constantly?
- Which legacy behaviors are real rules vs. historical bugs?
- Are reliable domain experts available to confirm behavior?
- Where can seams isolate edits without touching the whole system?
- Which legacy client versions stay active in the field?
- Can we measure side effects during transitions?
- Is reliable data recovery possible?
- Do end-of-support dates or vulnerabilities impose deadlines?
- Should we clear one small bottleneck before pitching a multi-year rewrite?

## 7. Building Verification When Legacy Code Lacks Tests

### 7.1. Current Behavior vs. Intended Behavior

Before editing legacy modules, clarify:

- What does code actually do today?
- Which contracts do users or external systems rely on?
- Which behaviors are defects needing fixes?
- Which historical data quirks and edge cases exist?

**Characterization tests** lock down existing behavior to make edits safer. Yet they can record **existing bugs** too; cross-check against business rules, security, and confirmed examples.

### 7.2. Purpose-Driven Test Layers

| Verification Layer | Evidence Gained | Limit |
| --- | --- | --- |
| **Unit tests** | State transitions, lesson selection, permission rules | Misses full API/DB wiring |
| **Characterization tests** | Preserves intended legacy behavior across refactors | Can accidentally preserve old bugs |
| **Contract tests** | Legacy/new API compatibility across consumers/providers | Never replaces E2E user journeys |
| **Integration tests** | Mapping, queries, transactions, batch import/export | Test env may diverge from production |
| **Targeted E2E tests** | Full learner journey from sign-in to opening right lesson | Slow, brittle; won't cover all variants |
| **Performance / soak tests** | Batch/DB latency under realistic load | Never identical to live traffic |
| **Security / privacy tests** | Cross-account isolation, clean data handling | Must pair with policy/access reviews |
| **Migration rehearsals** | Data conversion and restore tests on edge cases | Passing rehearsal doesn't prove zero prod issues |

### 7.3. When Representative Test Data Is Missing

Options:

- **Synthetic data** matching realistic distributions and edge cases.
- Properly **anonymized or masked** copies within policy, checked against re-identification.
- Contract datasets holding only target verification fields.
- Test fixtures encoding rare edge records.
- Snapshots used strictly under formal approval and access control.
- Safe bug repros using **error codes, correlation IDs, non-sensitive fields**—never pasting PII in chat.

**Never copy real learner data onto personal laptops or unapproved tools just for convenient testing.**

### 7.4. CI Adds Value Long Before CD Exists

Without automated production deploys, teams still:

1. Build reproducibly from exact revisions.
2. Run unit suites.
3. Run contract and targeted integration checks.
4. Run static and dependency checks per policy.
5. Produce versioned, traceable artifacts.
6. Archive test proof for approvals.
7. Halt on critical failures.

**Continuous Integration does not require Continuous Deployment.** CI pays off immediately by catching integration risk early.

## 8. Technical Pattern: Build Seams Before Touching Core Legacy

### 8.1. What Is a Seam?

A *seam* lets teams alter behavior or structure in one spot without rewriting the entire system at once.

Here, the legacy API returns `last_page_id` from a batch job while the new UI expects `resumeLessonId`. Rather than teaching every client legacy quirks, place an adapter **at a clean contract boundary**.

### 8.2. Anti-Corruption Layer Diagram

```mermaid
flowchart LR
    WEB["Learner UI"] --> APP["New application / domain model"]
    APP --> PORT["ProgressPort: stable contract"]
    PORT --> ADAPTER["Legacy adapter / mapping"]
    ADAPTER --> LMS["Legacy LMS: batch + progress data"]
    APP --> POLICY["Trusted access-policy check"]
    POLICY --> APP
    ADAPTER --> AUDIT["Safe logging / metrics"]
```

An *anti-corruption layer* stops legacy shapes from leaking across the new domain. Back it with **crisp contracts and tests**; naming a mapper "ACL" fixes nothing without boundaries.

### 8.3. Boundary Design Pseudocode

```text
interface ProgressPort:
    getRecentProgress(authenticatedLearnerId, courseId)
        -> ProgressRecord | NotFound | Unavailable

resume(verifiedSession, courseId):
    learnerId = verifiedSession.learnerId
    assertAccessRights(learnerId, courseId)

    result = progressPort.getRecentProgress(learnerId, courseId)

    if result == NotFound:
        return eligibleStartingLesson(courseId)
    if result == Unavailable:
        return controlledErrorAndRetryGuidance()

    return validateAndMapLesson(result, courseId)
```

This is **illustrative pseudocode**, not production code. Key safeguards:

- Identity comes strictly from **verified sessions**.
- Authorization runs server-side.
- Separate **no progress yet** from **legacy service unavailable**.
- Never pick lessons from another account's or course's record.
- Log faults safely and bound retries.
- Never "pick a random recent lesson" to mask outages.

### 8.4. Do Not Turn Adapters into Giant New Monoliths

If one API needs a simple translation, skip ten layers of abstraction. Seams pay off when they **shrink change radius and future risk**. Watch that adapters don't duplicate domain rules or add excessive latency.

## 9. Step-by-Step Characterization Tests and Refactoring

### 9.1. Safe Flow for Fragile Legacy Logic

1. **Locate risk:** Which behaviors and users does old code govern?
2. **Inspect real data shapes:** Missing rows, duplicates, weird statuses?
3. **Write characterization tests** locking down current behaviors.
4. **Confirm expected behavior** with PO and specialists—especially permissions.
5. **Flag wrong behaviors** as defect/new-requirement tests to fix.
6. **Refactor in tiny steps**, re-verifying after each move.
7. **Integrate continuously**; avoid multi-month rewrite branches.
8. **Verify across layers**, beyond unit tests.
9. **Monitor post-release** matched to risk.
10. **Update docs/knowledge** to retire single-expert risk.

### 9.2. When Never to "Refactor in Production"

Changing primary keys, progress tables, or encryption formats **cannot be undone via `git revert`**. Treat them with migration plans, compatibility phases, backup/restore drills, and operational controls.

Code refactoring changes internals while preserving behavior; **live data migrations** mutate physical state with lasting consequences.

## 10. Strangler-Style Migration: Swap Slices, Not Everything at Once

### 10.1. Mindset

While the legacy system serves live traffic, **place routing/boundaries upfront and replace behaviors slice by slice**, retiring legacy paths once dependencies hit zero.

Illustrative steps:

1. Pick one small, valuable, verifiable flow.
2. Introduce a **routing boundary or adapter**.
3. Run the new path under compatible contracts and tests.
4. Shift an authorized cohort per policy.
5. Monitor errors and outcomes.
6. Expand scope as evidence holds.
7. Retire old code and flags gradually.
8. Clean up remaining legacy data dependencies.

### 10.2. Slice-by-Slice Diagram

```mermaid
flowchart TB
    CLIENT["Learners / API clients"] --> ROUTER["Routing / stable interface"]
    ROUTER --> OLD["Legacy LMS behavior"]
    ROUTER --> NEW["New progress behavior"]
    OLD --> DBOLD["Legacy data"]
    NEW --> DBNEW["New-contract data"]
    ROUTER --> CONTROL["Controlled rollout decisions"]
    CONTROL --> OBS["Monitor errors, permissions, consistency"]
```

This does not require two separate databases. Sharing one database during transition is fine if **data ownership, transactions, and compatibility** stay clear.

### 10.3. When Flows Resist Clean Splitting

Global transactions, tangled tables, or rigid UIs resist easy routing. Options:

- Untangle **data ownership or contracts** first.
- Upgrade platform baselines and add rehearsal tests.
- Weigh irreversibility against alternatives.
- Never assume strangler patterns always beat rewrites on cost.
- Never split into microservices merely to look "modern Agile."

**Choose techniques by system realities, not pattern buzzwords.**

## 11. Expand–Migrate–Contract for Data and APIs

### 11.1. Why Schema Edits Need Multiple Steps

Suppose legacy LMS stores `last_page_id`, while the new app needs `last_lesson_id` plus reliable timestamps.

Renaming or dropping columns immediately breaks nightly batches and active clients. Use:

- **Expand:** Add new structures compatibly alongside legacy consumers.
- **Migrate:** Transition data and read/write paths in verified steps.
- **Contract:** Drop old structures **only after** zero active consumers rely on them.

### 11.2. Example Migration Plan

| Step | Change | Proof & Guardrails |
| --- | --- | --- |
| **0. Inventory** | List tables, batch jobs, APIs, clients reading old column | Zero critical consumers missed |
| **1. Expand** | Add new fields without touching legacy fields | Repeatable migration script, valid backups |
| **2. Compatibility** | Adapters handle both old and new shapes where needed | Contract/integration tests across overlap |
| **3. Backfill** | Populate new fields via verifiable rules | Row-count reconciliation, anomaly checks, access rules |
| **4. Switch reads** | Route one read flow at a time to new fields | Compare outputs; watch errors and latency |
| **5. Switch writes** | Transition write authority cleanly | Clear source of truth and concurrency locks |
| **6. Observe** | Monitor across risk-matched window and cohorts | Zero unresolved errors or straggler consumers |
| **7. Contract** | Drop old columns/paths once proven safe | Required approvals and recovery plan ready |

**Dual-writes are not automatically safe.** Partial failures split state. Ensure transactions, idempotency, reconciliation, and authoritative ownership rather than dual-writing casually.

### 11.3. Why Rollbacks Are Often Incomplete

- New schemas already received reads/writes.
- Old columns lost information during transforms.
- User actions triggered irreversible external events.
- External systems ingested data or sent emails.
- Learners updated progress across devices.

Distinguish recovery moves:

- **Code rollback:** Revert compatible app artifacts/configs.
- **Disable feature:** Turn off user exposure to new flows.
- **Roll-forward:** Ship a rapid safe fix preserving new data state.
- **Data restore:** Recover from backups/point-in-time (may lose valid writes after snapshot).
- **Reconciliation:** Audit and repair state discrepancies under control.

No single "undo button" handles every failure.

## 12. Integrating Batch Jobs and Non-Real-Time Systems

### 12.1. Respect Data Freshness Limits

Suppose LMS runs a progress batch sync at 02:00 daily. A learner finishing a lesson at 18:00 won't appear updated in batch exports until 02:00.

Never design a Resume button and promise **"always opens your exact latest lesson in real time"** when underlying contracts lag.

Confirm:

- Authoritative source of progress.
- Sync frequency and schedules.
- Whether earlier event feeds exist.
- UI behavior when batches lag or fail.
- Whether stale data could leak wrong permissions.
- How **data freshness** is communicated honestly to users.

### 12.2. Match Product Behavior to Constraints

Options:

| Option | Value | Trade-Off |
| --- | --- | --- |
| Show latest synced progress with clear timestamp/label | Simple if UX permits | Visible lag; cannot promise real-time |
| Capture new progress via verified app service | Faster user feedback | Requires sync, ownership, and reconciliation |
| Run batches more frequently within ops limits | Cuts lag without full redesign | Higher load and lock contention risk |
| Use event integration where viable | Near real-time updates | Needs idempotency, ordering, DLQs |
| Defer multi-device sync | Trims early scope to test demand | Honest disclosure of current limits |

### 12.3. Idempotency and Duplicate Batch Runs

Re-running a failed batch can emit duplicate progress events. Design for:

- Stable record/event identifiers.
- Deduplication or deterministic upserts.
- Precedence rules by trusted timestamps or versions.
- Clock-skew handling across systems.
- Bounded retries avoiding infinite error storms.
- Reconciliation and privacy-safe logs.

**One clean test batch never proves safe re-runs**; test crashes, duplicates, and out-of-order arrivals.

## 13. Feature Flags and Cohort Releases: Useful, Not Magical

### 13.1. Decouple Deploy from Activation

Teams can deploy code inside monthly windows while keeping a feature off until enabled for an authorized pilot. **Feature flags** help separate those two calls.

Example:

```text
handleResumeRequest(request):
    identity = authentication.verifiedIdentity(request)
    requireCourseAccess(identity, request.courseId)

    if flags.enabledFor("resume-v2", identity):
        return resumeV2(identity, request.courseId)

    return resumeLegacy(identity, request.courseId)
```

Pseudocode only: **never accept client-passed IDs as verified identity**. Both branches must pass safety checks. If schema or background jobs changed, toggling a flag off may not isolate side effects.

### 13.2. Controlled Pilots Enable Safe Learning

Illustrative plan:

1. Complete mandatory quality checks in safe environments.
2. Secure deployment/release approvals per policy.
3. Enable for an eligible, supported pilot group.
4. Monitor errors, permissions, latency, and outcomes.
5. Expand, adjust, or halt per agreed criteria.
6. Clean up flags and legacy paths safely later.

**Never ship unsafe features to 1% of users as a "test" substitute.** Small cohorts limit blast radius—never waive safety duties.

### 13.3. Some Environments Govern Flag Toggles Like Releases

If policy classifies toggling flags as **governed production changes**, follow those rules. Never use flags to sneak past governance.

Check:

- Who is authorized to flip flags?
- Are changes audit-logged?
- Do toggles require risk checks or approvals?
- Is turning off genuinely safe?
- Who monitors post-toggle and holds kill authority?
- What triggers flag retirement?

### 13.4. Avoid Configuration Debt

Every flag doubles logic branches and test matrices. Adding flags without deleting old ones creates **compounding change drag**.

Every flag needs **purpose, scope, owner, review date, and removal criteria**.

## 14. Risk-Based Change Governance Instead of Blanket Sign-Off Counts

### 14.1. What Good Governance Answers

**Governance** defines accountability, decision rights, evidence, and risk safeguards. In release-constrained settings, it clarifies:

1. **What may change** and inside which windows?
2. **Who decides** on code, data, production, and business rules?
3. **How change risk** is understood and mitigated?
4. **Where evidence** of tests, controls, approvals, and deploys lives?
5. When defects hit, **who detects, responds, notifies, and recovers**?
6. Post-change, how do we **learn and improve** from outcomes?

Good governance never forces typos and destructive migrations through identical meeting chains. Where policies permit, **tier controls by impact**.

### 14.2. Pre-Change Risk Assessment Matrix

| Risk Dimension | Question | High-Risk Signal |
| --- | --- | --- |
| **Users** | How many affected, and how severely? | Access loss or progress corruption |
| **Data** | Edits/deletes live data; reversible? | Destructive schema migration |
| **Security** | Touches auth, permissions, or private data? | Tier-based content access changes |
| **Compatibility** | Do legacy clients/batches/partners keep working? | API shift breaks nightly batch |
| **Dependencies** | How many teams, envs, external partners align? | Simultaneous app + LMS cutover |
| **Observability** | Can failures be spotted fast? | Zero progress-reconciliation logs |
| **Recovery** | Safe plan tested, owner assigned? | No backups or restore drills |
| **Timing** | Peak season or freeze window? | Final exam / certificate week |

**Never sum scores mechanically to waive mandatory checks.** Security or privacy rules demand tailored safeguards regardless of low raw scores.

### 14.3. Illustrative Three-Tier Change Policy

Organizations often define:

- **Pre-approved standard changes (low risk):** Follow standardized, tested, auth-checked paths.
- **Normal changes (moderate/high risk):** Impact analysis, CI proof, deploy plan, matching approvers.
- **Emergency changes:** Mitigate active user harm or restore service via pre-authorized incident/emergency lanes, logged and reviewed afterward.

This is a **descriptive pattern**, not law or rigid ITIL orthodoxy. Follow exact local definitions, authorities, and records.

### 14.4. Automate Evidence, Never Forge Approvals

When policy demands proof that a build passed checks, pipelines can:

1. Capture **commit/revision and artifact version**.
2. Execute mandatory tests.
3. Archive results, environment, and timestamp.
4. Link to PBIs and change records.
5. Verify authorized human approvals where required.
6. Log deployed artifact and post-deploy verification.

Automation **cuts manual errors and copying** while keeping auditability intact. Where independent sign-off is required, pipelines **never fake human approval signatures**.

## 15. Change Records: Traceable Without Endless Paperwork

### 15.1. Useful Evidence Chain

```text
Product need / risk
        |
        v
PBI / acceptance criteria / Sprint Goal
        |
        v
PR / commit / test output / code review
        |
        v
Versioned artifact with provenance
        |
        v
Change request & policy approvals
        |
        v
Deployment record + migration execution
        |
        v
Monitoring, outcomes, incidents (if any)
```

Goal: **trace what changed, who decided, what quality proof ran, and how users were affected**.

### 15.2. Release / Change Record Template

```yaml
change_id: CHG-2026-042
service: learning-platform
release_artifact: learning-platform-2.6.0
# Illustrative: artifact ID must point to the exact verified build.
related_pbis:
  - LP-142
  - LP-155
scope: "Enable resume-lesson flow for eligible pilot cohort"
legacy_dependency: "LMS batch progress export"
risk_classification: "Per confirmed internal policy"
evidence:
  unit_tests: "CI run link"
  contract_tests: "CI run link"
  migration_rehearsal: "Record link"
  security_review: "Review link, if required"
release_window: "Approved slot with timezone"
approver: "Per organizational delegation"
operator: "Per assigned ops roster"
observability: "Dashboard link; alerts verified"
stop_conditions: "Safety checks fail or defined error threshold breached"
recovery_plan: "Runbook link including data steps if needed"
post_release_review: "Agreed milestone and owner"
```

This **educational YAML example** is not a live system config, nor guarantees meeting all audit or legal frameworks automatically.

### 15.3. Automated Proof vs. Human Accountability

Automate cleanly:

- Builds, revisions, test outputs, pipeline states.
- Approved dependency/supply-chain scans.
- Contract and schema compatibility checks.
- Artifact checksums and provenance.
- Rehearsal row reconciliation counts.

Keep human accountability for:

- Accepting material product risk.
- Interpreting legal/contract duties.
- Approving deployments when policy mandates.
- Choosing recovery options carrying potential data loss.
- Deciding whether to expand uncertain pilots.

**Automation aids decisions; it never replaces human accountability.**

## 16. Planning Around Fixed Release Windows

### 16.1. Questions Before Scheduling

- When do change windows start/end, and in **which timezone**?
- Do **freeze periods** apply before exams, billing, or grade releases?
- What are packet submission and approval cutoffs?
- Are deploys blocked during nightly batch windows?
- Which migration steps are irreversible?
- Can systems deploy automatically or require authorized operators?
- Which window fits post-deploy monitoring?
- What emergency change rules and limits apply?
- Must clients or partners prepare compatible versions first?

### 16.2. Run Three Tracks in Parallel

| Workstream | Candidate Cadence | Desired Evidence |
| --- | --- | --- |
| **Development** | Short Sprints or continuous flow; daily integration | Done Increments and matching tests |
| **Verification / release prep** | Per-change CI, pre-window rehearsals, risk checks | Trustworthy artifacts, migration/recovery plans |
| **Deployment / release** | Approved windows, policy-compliant pilots/rollouts | Logged deploy/release events, telemetry, outcomes |

Never defer **Product Backlog refinement, unit tests, or contract tests** until release week. Conversely, never break change windows merely because "Sprint ended."

### 16.3. Avoid Giant Batches Just Because Windows Are Rare

A classic monthly-release hazard is **bundling 40 unrelated changes together**. On failure:

- Hard to spot the culprit edit.
- Hard to roll back one item cleanly.
- Multiple teams burn overtime together.
- Huge test packets miss gaps.
- Recovery drags out.

Even without extra windows yet, **shrink individual changes and decouple rollouts**:

- Package Done Increments into cleanly versioned artifacts.
- Never force every PBI into the next train automatically.
- Isolate behind feature flags or modules where permitted and tested.
- Separate data migrations cleanly.
- Keep branches short via CI.
- Hold risky changes without blocking safe sibling changes where architecture and policy allow.

### 16.4. Release Trains Do Not Force Full-Backlog Cramming

Scheduled release trains aid operational predictability—especially with external partners or irreversible changes. Yet having a release date **never demands stuffing every backlog item onto that train**.

The Product Owner and Developers pick a **small, valuable, well-evidenced scope**. When risks flare, drop scope or hold a feature rather than dropping verification.

## 17. Branching, Artifacts, and Reproducible Deployments

### 17.1. Pain of Long-Lived Release Branches

Historically, teams kept long feature branches until release week and merged together, causing:

- Late code and contract conflicts.
- Difficulty testing exact release combinations.
- Crushed reviewer queues.
- Hard defect isolation.
- Sprints full of "coded" work with zero integrated Increments.

**Frequent small integrations** and early checks cut these costs even when production deploys stay scheduled and manual.

### 17.2. Ship the Exact Verified Artifact

Practical rule:

> **Build one deterministic artifact tagged with version/revision, verify it across target environments, and deploy that exact artifact**, rather than rebuilding an untracked binary right before production.

Manage environment configs, secrets, and data separately per policy. Never bake secrets into artifacts just to "keep environments identical."

### 17.3. If Release Branches Must Exist

Products supporting multiple live customer versions often need release branches. Keep them clean:

- Track which branch serves which users.
- Maintain clear backport/hotfix rules.
- Never drop tests during cherry-picks.
- Trace artifacts back to exact commits.
- Avoid unlogged live production hot-edits.
- Merge fixes back to mainline consistently.
- Budget multi-version maintenance inside the backlog.

Not every legacy setup switches to trunk-based flow overnight, yet cutting ambiguity and duplicate work pays off fast.

### 17.4. Configuration Edits Count as Changes Too

Identical code behaves differently across:

- Feature flags.
- Environment variables.
- Database connections and permissions.
- Job schedulers and batch configs.
- Partner endpoints.
- Dependent service versions.
- Cache and queue settings.

Release records must track **config changes** and their checks, not commit hashes alone.

## 18. Release Readiness and Rehearsals

### 18.1. Verify Rather Than "Assuming the Script Still Works"

A rehearsal checks:

- Running deploy scripts in a sufficiently parity-matched test env.
- Running migrations against synthetic edge-case data.
- Timing execution against change-window duration.
- Reconciling record counts and business rules post-migration.
- Verifying legacy clients/batches survive the overlap phase.
- Testing recovery within allowed scope.
- Confirming dashboards and alerts light up accurately.
- Logging defects, plan tweaks, and gaps rehearsals couldn't prove.

**Passing rehearsal never guarantees zero production bugs.** Live traffic differs in data, concurrency, permissions, and scale.

### 18.2. Four Choices When Unready

If defects or missing proof remain before the window:

1. **Narrow release scope** to fully verified items.
2. **Defer risky changes** to the next window.
3. **Complete missing checks** if time and authority permit.
4. **Use emergency lanes** only under genuine authorized emergencies.

Never let paperwork deadlines tempt marking **unrun tests as passing**.

### 18.3. Go/No-Go: Clear Ownership

**Go/no-go** decisions coordinate roles with distinct powers: Product Owner, operators, data/security specialists, change authorities. State:

- Mandatory evidence required.
- Residual risks and who holds acceptance authority.
- Fallback if unable to proceed.
- Who calls halt if guardrails breach.
- Exact change-window start and end.
- Stakeholder and support notices.

Trivial fixes need no formal go/no-go board; align formality to **policy and real risk**.

## 19. Observability and Recovery: Releases Do Not End at Deploy

### 19.1. What to Monitor After Production Edits

For Resume Learning:

| Signal | Risk Exposed |
| --- | --- |
| Wrong-lesson or failed-open rate | Broken product behavior |
| Cross-account / unauthorized errors | Security and privacy exposure |
| API errors, timeouts, latency | Usability and legacy dependency health |
| Failed or delayed batch jobs | Stale data breaking expectations |
| Legacy vs. new data mismatches | Migration or reconciliation flaws |
| Impacted learners by rollout cohort | Blast radius |
| Error detection and recovery times | Prolonged outage risk |
| Faster accurate lesson-open outcomes | Value hypothesis check |

Never log sensitive tokens, private learner content, or passwords just for easy debugging.

### 19.2. Actionable Guardrails

Every guardrail defines:

- Watched metric and baseline.
- Danger threshold.
- Active on-call watcher during the release window.
- When to halt rollout.
- When to degrade safely / narrow scope.
- When to trigger formal incident response.
- Which steps fix code vs. repair data.

Example:

> "If credible evidence shows account B's progress served to A, halt rollout immediately and trigger user-protection incident response."

For severe privacy flaws, **act on single confirmed cases—never wait for high error rates**.

### 19.3. Rollback Is Not Always Best

Once rows update under new schemas, old code may crash reading them. **Roll-forward fixes or controlled recovery** often beat mechanical code rollbacks.

Prepare a **recovery decision tree** matched to failure types, never promising "we have a rollback button so we're safe."

### 19.4. Learn from Live Reality Post-Release

Technically smooth releases can still deliver zero user value. Product Owner and Developers inspect:

- Do users notice and use the capability?
- Do tasks succeed faster?
- Are any vulnerable or edge user groups hurt unexpectedly?
- Did production expose gaps missed in test envs?
- How should the Product Backlog adapt?
- Which release steps warrant improvement?

This is **post-production validation**, not merely closing a change ticket.

## 20. Scrum in Legacy or Release-Constrained Settings

### 20.1. Sprint Goals Should Never Be "Deploy to Production at All Costs"

A strong Sprint Goal targets valuable outcomes **achievable under DoD** within Scrum Team control, e.g.:

> "Learners receive accurate resume-lesson positions from synced LMS data, with verified access enforcement."

Contrast with:

> "Release all tickets before the 30th regardless of test envs."

Under external change windows, Sprint Goals reflect **built, verifiable product value**, never turning external sign-off dates into reckless engineering promises.

### 20.2. Product Backlogs Hold Both Features and Risk Reduction

PBIs can include:

- User capability slices.
- LMS contract tests.
- Migration/reconciliation improvements.
- Authorization hardening.
- CI reliability upgrades.
- Real user pain-point fixes.
- Scoped value validation experiments.

**Not every PBI needs "As a user, I want..." phrasing.** State value, risk, and completion bars clearly enough to order work.

### 20.3. Sprint Planning Accounts for Real Constraints

Developers and PO check:

- Which items can reach **Done** inside the Sprint per DoD?
- Are specialist envs or reviewers constrained?
- When must partner/DBA contracts be locked?
- Which migrations or batch jobs need testing this cycle?
- Which behaviors rely on rehearsals?
- If a change window slips, what learning/integration value does a Done Increment still hold?
- Should PBIs split smaller instead of spanning multiple Sprints?

Avoid rigid velocity math under deep uncertainty.

### 20.4. Daily Scrum Clears Impediments

Developers inspect:

- Which PBIs sit closest to Done and need help?
- Which verification steps are waiting?
- Who needs sync time with legacy experts?
- Did any data contract shift threaten the Sprint Goal?
- How must the Sprint Backlog adapt to protect the goal?
- Can pairing or automated tests cut dependencies?

Daily Scrum is **not management reporting** and must not become a checklist of "how many change-board gates each ticket cleared" unless that informs Developers' daily plan.

### 20.5. Sprint Review Is Not a Release Board

Sprint Review inspects Increments and product state with stakeholders. When Done Increments await a production window, teams demo **working software in safe envs while transparently noting unverified live-user limits**.

**Never mark non-DoD PBIs Done just to show them in a demo.** Unfinished trials can be shared honestly as discoveries without pretending they are Done Increments.

### 20.6. Sprint Retrospective Fixes Systemic Friction

Target systemic bottlenecks:

- PRs stalling behind one sole reviewer.
- Multi-hour CI slowed by flaky tests.
- Change packets bouncing for missing automatable proof.
- DB migrations known to only one person.
- Release prep crammed into the final hour.
- Security questions missed until post-code.

Pick **one or two testable experiments** measured across future Sprints—not vague pledges to "collaborate better next month."

## 21. Kanban and Queue Management Amid Slow Releases

### 21.1. Map Flow from Start to Done Clearly

Illustrative workflow:

```text
Product Backlog -> Ready -> In Progress -> Review -> Verification -> Done
                             _______________ WIP ___________/

                                  |
                                  v
                        Release-ready queue
                                  |
                                  v
                         Approved release
```

**Done** to **Released** can form a downstream queue managing production windows. If local rules define Done only at live release, state boundaries consistently and never mix measurements. In Scrum, keep **Increment DoD** and **release readiness** distinct and consistent.

### 21.2. Never Hide Wait Times for Pretty Dashboards

If a PBI started and waits 12 days on legacy review, it stays WIP under defined bounds. Never drag it back to Backlog to shrink WIP counts.

Similarly, Done Increments waiting on release windows can track separately as **release queue age**—never mixing them invisibly into dev cycle time without clear labels.

### 21.3. Four Core Flow Metrics

Per *Kanban Guide*, baseline signals cover:

1. **WIP:** Started, unfinished items.
2. **Cycle time:** Start-to-Finish elapsed duration.
3. **Work item age:** Elapsed time of active WIP items.
4. **Throughput:** Finished items per unit time.

Under release constraints, add:

- **Release queue age:** Time Done items wait for release, per clear rules.
- **Approval waiting time:** Real wait time for sign-offs.
- **Rework after rehearsal:** Fixes triggered by release drills.
- **Failed change / incident signals:** Whether release quality holds.
- **Time to value:** Evidenced need to live user capability, within defined bounds.

### 21.4. Illustrative Metrics Problem

Over six weeks, a team shows:

- Average dev throughput: **5 Done PBIs/week**.
- Approved releases: **once every four weeks**.
- Waiting post-window: **12 Done, unreleased PBIs**.
- Most PBIs are independent yet require joint artifact compatibility checks.

Do not declare the team "slow" at 5/week. Separate:

- Is **dev flow** bottlenecked?
- How much inventory piles in the **release queue**?
- Should **coupled PBIs shrink** or split into safer release plans?
- Can some items **validate earlier** without live production deploy?
- Can release proof automate ahead of the next window?
- Is the backlog feeding low-value filler?

**Never treat every ticket as equal value**, and never equate scheduled release windows with a Scrum Team failing to build Increments.

## 22. XP: Tight Technical Feedback Loops Inside Legacy Code

### 22.1. Test-Driven Development (TDD)

TDD decouples new rules from hard-to-test legacy guts:

1. Write a test stating required behavior.
2. Make minimal code changes to pass.
3. Refactor while tests guard the contract.
4. Integrate changes.
5. Repeat with the next edge case.

For new rules, TDD drives **testable designs**. For untested legacy code, add characterization tests before refactoring; never assume TDD alone removes migration risk.

### 22.2. Pair Programming and Knowledge Sharing

When only one Developer knows batch jobs:

- Pair while mapping progress conversion rules.
- Document critical decisions and contracts.
- Have peers run and verify test suites safely.
- Standardize synthetic test-data generation.
- Cross-train backup reviewers.
- Document authorized runbooks.

**Never hand everyone production admin rights just for "collective ownership."** Sharing knowledge differs from granting unrestricted live access.

### 22.3. Refactoring and CI Cut Technical Debt Interest

Fragile modules force every small change through manual tests and anxious reviews. Adding checks, cutting coupling, and integrating daily shrinks:

- Comprehension and edit time.
- Duplicate edits per business rule change.
- Regression risk.
- Review and QA queues.
- Release prep effort.

Evaluate progress by **change lead time and sustained quality**, not lines refactored.

### 22.4. XP Cannot Bypass Mandatory Controls

XP practices build reliable software frequently, yet never erase **change windows, data laws, certifications, or production controls**. Maximize what the team controls while steadily improving changeable friction.

## 23. Case Study: Eight Weeks Modernizing a Legacy LMS Learning Flow

**All timelines, PBI names, and numbers here are fictionalized for study**, not real company records.

### 23.1. Context and Risks

System landscape:

- New web application.
- Legacy LMS syncing progress via 02:00 nightly batch.
- Approved production change window **once every four weeks**.
- Legacy API exposes `last_page_id` with unclear attempt ordering.
- Large learner base needing strict access isolation.
- One authorized sysadmin and DBA for deploys/migrations.
- Two-week Sprints.
- Zero automated contract tests for progress flows.

**Product Goal:** Help learners return to courses and open the right next lesson without exposing other accounts' progress.

### 23.2. First Scope: Publish Honest Boundaries

The team resists promising **real-time sync** immediately. First slice:

> "When an authenticated learner opens an authorized course, display Resume pointing to the latest valid LMS-synced progress record. If data is missing or lagged, explain status cleanly instead of guessing a random lesson."

Illustrative acceptance criteria:

1. Use authenticated session identity only.
2. Never return another account's progress.
3. Never open lessons beyond active entitlements.
4. Route to a valid starting lesson if no progress exists.
5. When LMS is unavailable, show controlled guidance—never fake "never studied."
6. State data freshness honestly; never promise real-time.
7. Cover duplicate/missing fields and batch lag in tests.
8. Meet DoD including contract/integration tests and product checks.

### 23.3. Sprint 1 (Weeks 1–2): Learn the System and Build a Seam

| Activity | Working Software / Evidence |
| --- | --- |
| Interview learners on finding lessons | Pain points mapped; no broad outcome claim yet |
| Inspect progress source and LMS contract | Field mapping table, batch assumptions |
| Write characterization tests | Legacy behavior locked; old bugs flagged |
| Build `ProgressPort` and thin adapter | Legacy contract isolated |
| Write unit/API tests for accounts A & B | Access isolation guarded |
| Wire into CI | Early per-change feedback |
| Sprint Review | Demo Done work; stay honest on data lag |

Teams **need not wait until week 4 to verify APIs**. Yet anything missing DoD stays un-marked as Done.

### 23.4. Sprint 2 (Weeks 3–4): Rehearse and Ship Through Approved Window

Developers:

- Finish UI slice and legacy-unavailable handling.
- Run contract/integration suites on realistic synthetic data.
- Test stale and duplicate batch records.
- Rehearse deployment and config edits.
- Assemble release artifacts, linked evidence, runbooks, monitoring.
- Confirm release authority, window, and on-call coverage.

Code Done in week 2 can deploy during **week 4's window** once all gates pass.

If rehearsal surfaces blocking flaws, **never bypass approvals**; ship only safe subsets or hold the flow.

### 23.5. Sprint 3 (Weeks 5–6): Monitor and Adapt from Live Feedback

Post-release:

- Watch wrong-lesson errors, batch lag, and access checks.
- Interview learners hitting stale or smooth states.
- Measure time to resume study.
- Verify data-freshness copy makes sense.
- PO adapts Product Backlog on evidence.
- Developers stabilize flaky tests or bottlenecks exposed at release.

Any severe access flaw triggers **immediate incident response** via emergency paths—never waiting for Sprint Review or monthly trains.

### 23.6. Sprint 4 (Weeks 7–8): Next Increment and Window

Suppose learners report batch lag hurts fast-paced courses. Options evaluated:

- Improve freshness copy to curb confusion.
- Raise batch frequency if operations supports it.
- Capture interim progress updates via trusted new designs.
- Tackle multi-device sync only with solid evidence and conflict rules.

Base choices on **value, impact, risk, and verifiability**—not "we're Agile so we must go real-time."

### 23.7. Illustrative Three-Lane Timeline

```text
Timeline                   W1  W2  W3  W4  W5  W6  W7  W8
Scrum / build             [Sprint 1][Sprint 2][Sprint 3][Sprint 4]
CI & verification         --------------------------------------> continuous
Discovery / validation    ====        ==        ======       ===
Rehearsal & approval                  [==]               [==]
Production window                      X                   X
Post-release watch                    ====                ===>
```

**Sprints are not forced to match release windows**, while product discovery, verification, and feedback flow continuously between deploys.

### 23.8. Illustrative Before–After Table

| Signal | Baseline | Post-Improvement |
| --- | ---: | ---: |
| Median PBI cycle time Start → Done | 11 calendar days | 8 calendar days |
| Average team WIP | 9 items | 6 items |
| Median PR review wait | 3 days | 1.5 days |
| Contract bugs caught pre-release / period | 1 | 4 |
| Recorded production regressions / period | 3 | 1 |
| Approved production releases | 1 per 4 weeks | 1 per 4 weeks |
| Learners opening right lesson in small task trials | 65% | 80% |

More contract bugs **caught pre-release** likely signals **better verification**, not worse code. Small-trial learner improvements are **suggestive only**—check sample size, confidence, and side effects.

**Faster deploy frequency is not the sole proof that teams learn better and ship safer value.**

## 24. Building Decision Dashboards in Constrained Environments

### 24.1. Separate Three Flows

| Flow | Sample Start–End Boundaries | Signals |
| --- | --- | --- |
| **Development flow** | PBI `In Progress` → Increment `Done` | WIP, age, cycle time, throughput |
| **Release flow** | `Release Ready` → `Released` | Queue age, approval wait, batch size, deferred items |
| **Value feedback** | User enablement → sufficient outcome proof | Task success, UX friction, outcome lag |

Lumping all three into one "lead time" obscures where bottlenecks live. If tracking end-to-end lead time, **define crisp boundaries and inspect each segment** too.

### 24.2. Keep Quality as a Guardrail

Pair flow signals with:

- Impactful regressions and incidents.
- Access-control and data integrity checks.
- CI flake rates.
- Skipped tests or DoD exceptions.
- Migration and reconciliation health.
- Error detection and recovery speed.
- Real user impact.

Cutting cycle time from 12 to 8 days by **deleting contract tests** and leaking permissions is regression, not improvement.

### 24.3. Interpret Metrics Conditionally

If a team simultaneously cuts WIP, adds CI, slices PBIs smaller, changes reviews, and pauses schema churn, falling cycle time **cannot be credited solely to WIP limits**. Inspect context, item mix, and DoD stability.

### 24.4. Never Weaponize Metrics Against Individuals

Avoid:

- Counting Developer "online" hours.
- Blaming coders for infrequent release windows.
- Ranking POs by Done ticket counts.
- Rewarding skipped tests to ship fast.
- Punishing staff who raise production risks before change windows.

**Flow metrics measure the collaboration system**, never individual worth.

## 25. 30-Day Improvement Experiment Plan

This roadmap is an **example for release-gated teams**, not an official Scrum, Kanban, ITIL, or DORA standard.

### Week 1 — Make the System Transparent

- Map **product, data, and release boundaries**.
- Review policies with authorities; confirm true mandates.
- Pick one clearly impacted user journey.
- Capture baseline cycle time, wait times, and defects.
- Lock DoD and quality guardrails.
- Log dependencies and owners; never assume everything shifts overnight.

### Week 2 — Build Technical Evidence

- Add characterization and contract tests around one seam.
- Keep PRs small with CI running on every edit.
- Capture unclear legacy behaviors for business confirmation.
- Establish shared decision logs instead of single-expert lore.
- Clarify required packets with ops/DBA/security early.

### Week 3 — Ship One Done Slice and Rehearse

- Complete one valuable slice meeting full DoD.
- Verify access controls and data integrity.
- Run risk-matched rehearsals.
- Bind evidence directly to artifacts.
- Check rollback, roll-forward, and recovery readiness.
- If gaps remain, trim scope rather than falsifying paperwork.

### Week 4 — Inspect and Adapt

- Deploy through approved window if ready and authorized.
- Monitor guardrails and outcomes within reach.
- Run Retrospective on blockers, wait times, and compliance friction.
- Pick one focused follow-on trial.
- Report transparently what is Done, Released, and unverified.

The goal is not **"turning legacy cloud-native in 30 days,"** but **establishing a safe, repeatable evidence-and-improvement loop**.

## 26. Common Myths and Anti-Patterns

| Myth | Why Wrong or Incomplete | Better Handling |
| --- | --- | --- |
| "Without daily deploys, it's not Agile." | Agile centers on adaptation and working software, not daily deploys. | Keep Increments small, verify early, release lawfully. |
| "Sprint end means deploy to production." | Sprints and releases are distinct cadences. | Separate Done, deploy, and release. |
| "Compliance forbids CI." | CI tests/integrates safely without touching live prod. | Confirm exact rules; automate safe evidence. |
| "All rules are bureaucracy; ignore them." | Real obligations protect users, data, safety. | Verify sources/conditions; streamline changeable friction. |
| "Every edit needs 12 signers." | Stalls low-risk work in long queues. | Tier changes by risk where policy permits. |
| "Legacy code must be rewritten from scratch." | Loses domain rules; carries huge cost/migration risk. | Build seams, slice carefully, compare options. |
| "Characterization tests prove old logic is right." | Tests lock in existing bugs too. | Cross-check expected behavior with domain and security. |
| "Adding an adapter decouples everything." | Adapters can mirror coupling or add latency. | Pair with contract tests and watch change cost. |
| "Feature flag off means production is safe." | Code, DB, or batch side effects may still fire. | Test both on and off states thoroughly. |
| "Flipping a flag isn't a release, skip approval." | Can breach change governance. | Classify by real impact and policy authority. |
| "1% canary tests untested code safely." | Data/security breaches stay unacceptable. | Meet mandatory quality first; use rollouts for residual unknowns. |
| "Code rollback always restores data." | Mutated rows rarely revert cleanly. | Build separate data, roll-forward, and recovery plans. |
| "Dual-write guarantees sync automatically." | Partial failures split truth. | Use idempotency, reconciliation, single source of truth. |
| "Nightly batch can promise real-time results." | Data freshness lags by hours. | Disclose limits honestly or evolve architecture if needed. |
| "Built code equals Done." | Unverified contracts, data, integration. | Uphold DoD and matching proof. |
| "Skip DoD to hit the change window." | Breaks quality commitments and raises outage risk. | Trim scope or defer unready work. |
| "Thick approval packets prove safe release." | Paperwork never replaces tests, telemetry, recovery. | Combine automated proof with accountable decisions. |
| "More CAB meetings cut defects." | Misses missing tests and batch size roots. | Shift risk review early, shrink batches, automate wisely. |
| "Green CI means zero risk." | Pipelines verify only configured checks. | Track residual risks and context limits. |
| "Successful pilot guarantees 100% rollout." | Pilots differ in mix and load. | Expand on signals with explicit stop conditions. |
| "Higher throughput means users gain value." | Done tickets may sit unreleased or unused. | Read dev, release, and outcome tracks together. |
| "Only legacy authors own old code." | Legacy lore is shared asset; requires collaboration. | Pair, write runbooks, establish shared ownership. |
| "If we can't change everything, change nothing." | We can improve tests, contracts, slicing, queues. | Tackle small verifiable improvements inside real bounds. |

## 27. Practical Checklist

### 27.1. Discovering Constraints

- [ ] Identified product, users, and affected journeys.
- [ ] Separated legacy, technical debt, bugs, and real constraints.
- [ ] Confirmed policy/change-window sources and decision authorities.
- [ ] Identified mandatory safety, data, and compliance items.
- [ ] Located review, CI, ops, and sign-off queues.
- [ ] Captured minimal baselines without pointless individual tracking.
- [ ] Mapped interdependent systems, clients, and batch jobs.

### 27.2. Designing a Slice

- [ ] Slice delivers clear user behavior and bounded scope.
- [ ] Acceptance criteria and uncompromised DoD defined.
- [ ] Characterization tests distinguish old rules from bugs to fix.
- [ ] Contract/integration tests cover legacy boundaries.
- [ ] Identity and permissions checked against trusted sources.
- [ ] Zero real-time claims over batch-lagged data.
- [ ] Seam/adapter stays lean enough to verify cleanly.
- [ ] Irreversible data edits evaluated upfront.

### 27.3. Preparing for Release

- [ ] Exact artifact/revision bound to verification proof.
- [ ] Change window, approvers, and operators clear.
- [ ] Rehearsal tested major reachable risks.
- [ ] Client and batch version compatibility verified.
- [ ] Feature flags carry owners and safe toggle checks.
- [ ] Backup, restore, migration, and reconciliation ready where needed.
- [ ] Observability, incident lines, and on-call owners staffed.
- [ ] Go/no-go criteria and stop triggers set.
- [ ] Zero unrun mandatory checks marked passing.
- [ ] Partial scope deferrals communicated honestly.

### 27.4. Post-Release and Retrospective

- [ ] Monitored defects, freshness, permissions, user impact.
- [ ] Scheduled outcome checks respecting lag windows.
- [ ] Fed learnings back into the Product Backlog.
- [ ] Inspected WIP, item age, cycle time, and release queue age.
- [ ] Reviewed early catches vs. production escapes.
- [ ] Audited approval waits against real control value.
- [ ] Picked one or two owned improvement trials.
- [ ] Retired obsolete flags and compatibility shims safely.
- [ ] Shared lore and runbooks beyond single experts.

## 28. Applied Exercises

### Exercise 1 — Which Constraints Are Real?

In a legacy LMS:

1. Monthly release due to customer contracts.
2. No real user data on Developer laptops.
3. Small PRs need four signatures "because we always did."
4. Live DB migrations require DBA privileges.
5. Tests run manually for lack of CI investment.
6. Partner API lacks new version support.
7. Team wants a full rewrite because the framework feels old.

Classify each as **mandatory, needs source verification, improvable tech limit, or product/architecture choice**, naming participants and one trial.

### Exercise 2 — Sprints and Release Windows

Two-week Sprints, production deploys in week four. PBI 1 hits DoD on day six of Sprint 1; PBI 2 fails contract tests on Sprint 2's final day.

Explain:

- Can PBI 1 count as a Done Increment?
- Must Sprint Review wait for production deploy?
- Can PBI 2 be marked Done just to make the release train?
- How should scope or backlog adapt?
- Which user signals remain unavailable pre-release?

### Exercise 3 — Characterization Tests

Legacy code leaks account A's progress to B in an error case. A Developer writes a characterization test asserting that leak.

Answer:

- Why doesn't a characterization test prove behavior is right?
- Where should expected behavior be confirmed?
- Which access tests must be added?
- How should severe bugs be triaged?
- How to avoid letting old characterization tests block bug fixes?

### Exercise 4 — Design a Safe Adapter

LMS returns `learner_code`, `course_code`, `last_page_id`, `synced_at`. New app needs `ProgressSnapshot` for authenticated accounts.

Describe:

1. Adapter contract.
2. Verification that data matches the authenticated learner/course.
3. Separating "no progress" from "LMS unavailable."
4. Handling stale data.
5. Required unit, contract, and integration tests.

### Exercise 5 — Migration That Cannot Simply Roll Back

Team updates progress schema, backfills 100,000 rows, and opens new UI. After writing live rows, UI fails. A manager orders "`git revert` and move on."

Analyze:

- Why code rollback may be unsafe.
- An expand–migrate–contract transition.
- Required rehearsals and reconciliation.
- When to choose roll-forward, flag disable, restore, or incident response.
- Mandatory safeguards never skipped even as the window closes.

### Exercise 6 — Batch Jobs and Product Promises

LMS syncs only at 02:00. Product Owner wants copy promising "Always resume your exact latest lesson across every device."

Task:

- Spot the data contradiction.
- Write honest acceptance criteria for slice one.
- Propose two tech options with distinct cost/risk profiles.
- State data needed to justify faster syncing.
- Explain why cross-device sync needn't launch day one.

### Exercise 7 — Are Feature Flags a Governance Bypass?

Team deploys code inside an approved window, then plans to flip the flag after-hours because "no new deploy happened, so it's not a release."

List questions needing confirmation across **change policy, toggle authority, data impact, dual-state tests, observability, and incident paths**. Never assume zero commits equals exempt governance.

### Exercise 8 — Classify Approval Evidence

Course-access edits need PRs, unit/API/contract tests, migration rehearsal, security sign-off, and on-call roster.

Design a **concise change record** binding proof to the right artifact. Separate automatable fields from human authority calls.

### Exercise 9 — Interpret Flow Data

Team shows WIP 10, throughput 5 Done PBIs/week, monthly releases, and 15 Done PBIs waiting in release queue.

Identify:

- Development-flow metrics.
- Release-flow metrics.
- Whether this proves the team "can't do Agile."
- Improvements cutting waits without violating change policy.
- Quality and outcome guardrails to keep.

### Exercise 10 — Choose a Legacy Modernization Strategy

A 12-year-old progress module rarely changes; a 3-year-old permissions module changes every Sprint and breaks constantly.

Analyze where to **refactor, test, wrap with adapters, or rewrite first** based on churn, user risk, debt, and cost—and why age alone misleads.

### Exercise 11 — Failed Rehearsal

A migration runs quickly in staging, yet production nightly batch jobs write the same table concurrently. 45 minutes remain in the window, untested for concurrent writes.

Write an evidence-backed go/no-go decision, missing checks, and scope-trim/deferral options. Why doesn't "passed staging" suffice?

### Exercise 12 — Sprint Retrospective Under Constraints

Over three Sprints, PRs stalled on DBAs, release packets bounced for missing test links, and three batch failures were caught late.

Design **two improvement trials** specifying hypothesis, small action, collaborators/authority, before–after metrics, quality/security guardrails, review gate, and stop rules.

### Exercise 13 — Build an Eight-Week Three-Lane Plan

From Section 23's case study, lay out:

- Scrum/Development: Sprint Goals and Done Increments.
- Verification/Validation: tests/CI, rehearsals, user research, outcomes.
- Release: approvals, change windows, monitoring, recovery.

Constraint: **never force every cadence onto Sprint end**, clearly marking Done-but-unreleased items.

### Exercise 14 — Respond to Stakeholders

Stakeholder says: "Legacy is too hard to change—stop Agile and run a one-year waterfall rewrite."

Write a structured reply covering observed real risks, safe early trials inside policy, incremental modernization vs. big rewrite, preserving DoD/data/access checks, and evidence gates before scaling investment.

## 29. Self-Check Guide and Key Questions

### 29.1. Core Takeaways to Master

| Question | Key Point |
| --- | --- |
| **Can we do Agile with monthly releases?** | Yes—build Done Increments, get early feedback, adapt; honor real release constraints. |
| **Does CI require live production deploy rights?** | No. CI integrates and verifies continuously; production retains separate release rules. |
| **Can an unreleased Increment still be Done?** | Yes, if it meets DoD; never mark Done if mandatory quality lags. |
| **Can feature flags bypass approvals?** | Never assume so; toggling flags may be governed changes per policy. |
| **Do characterization tests preserve only right behavior?** | They capture current state, bugs included; cross-check requirements and security. |
| **Does code rollback equal data rollback?** | No; evaluate migrations, recovery, and compatibility explicitly. |
| **Can nightly batches guarantee real-time freshness?** | Not without reliable supplemental mechanisms. |
| **What governance friction is valid to optimize?** | Wait steps adding no real decision/proof where policy permits improvement. |
| **Is deploy frequency the sole success metric?** | No; weigh flow, quality, recoverability, and outcomes together. |
| **Must every legacy system be rewritten?** | No. Weigh real churn, risks, and incremental alternatives. |

### 29.2. Five Reflection Questions

1. Do I know **what is truly forbidden by trusted sources** vs. hearsay?
2. Can I separate **Done Increment, deployed artifact, released feature, and validated outcome**?
3. Can I select **one safe, valuable slice** without replacing the whole legacy stack?
4. Do I know **what to test, rehearse, and monitor** ahead of data migrations?
5. Can I propose **one small, evidenced improvement** rather than demanding sweeping process or tech overhauls?

## 30. Summary of Core Knowledge

**Legacy systems and restricted release windows do not strip Agile of value.** They shift **how teams organize verification, manage dependencies, and govern releases**. Agile succeeds when teams keep producing quality Increments, learn early from users, surface real constraints, and improve adaptability continuously.

**Separate development, verification, deployment, release, and validation.** Scrum Sprints are not mandatory release calendars; Done Increments still honor **Definition of Done**. Kanban exposes WIP, aging, and release queues. XP practices—TDD, CI, pairing, refactoring—lower change cost even when production deploys rarely.

In legacy settings, start by **understanding behavior and data, adding risk-targeted tests, building seams/adapters, planning compatible migrations, and slicing small**. Apply **strangler-style migration or expand–migrate–contract** when they fit; never assume rewrites or flags are risk-free. For hard-to-reverse edits, pair **rehearsals, evidence, authority, observability, and recovery plans**.

Sound governance neither accepts needless queues forever nor drops protective controls. It separates **obligations to uphold** from **processes improvable with evidence**—delivering **adaptable software, protected users, and real value within practical bounds**.

## References

1. [The Scrum Guide](https://scrumguides.org/scrum-guide.html), November 2020 edition — Sprint, Increment, Definition of Done, Product Backlog, and delivering Increments within a Sprint.
2. [Manifesto for Agile Software Development](https://agilemanifesto.org/) and [Principles behind the Agile Manifesto](https://agilemanifesto.org/principles.html) — frequent valuable software, feedback, and continuous improvement.
3. Michael Feathers, *Working Effectively with Legacy Code* (2004) — managing dependencies, seams, and characterization tests in legacy codebases.
4. [Martin Fowler — Strangler Fig Application](https://martinfowler.com/bliki/StranglerFigApplication.html) — pattern for incrementally replacing system behavior.
5. [Martin Fowler — Feature Toggles](https://martinfowler.com/articles/feature-toggles.html) — decoupling deployment from release, toggle categories, and lifecycle management.
6. Martin Fowler & Pramod J. Sadalage, *Refactoring Databases: Evolutionary Database Design* (2006) — evolutionary schemas, migrations, and data compatibility.
7. Jez Humble & David Farley, *Continuous Delivery: Reliable Software Releases through Build, Test, and Deployment Automation* (2010) — release readiness, deployment pipelines, and automated verification.
8. [Martin Fowler — Continuous Integration](https://martinfowler.com/articles/continuousIntegration.html) — frequent integration and early defect detection.
9. [The Kanban Guide](https://kanbanguides.org/english/) — WIP, work item age, cycle time, throughput, and Definition of Workflow.
10. Kent Beck & Cynthia Andres, *Extreme Programming Explained: Embrace Change*, 2nd ed. (2004) — TDD, pairing, CI, refactoring, and technical feedback.
11. [DORA — DevOps Research and Assessment](https://dora.dev/) — research on software delivery performance, speed, reliability, and systemic improvement.
12. [NIST — Secure Software Development Framework (SSDF)](https://csrc.nist.gov/Projects/ssdf) — secure software development practices applied per organizational policy.
13. [OWASP — Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/) — application security verification requirements tailored by risk.
14. [Google — Site Reliability Engineering Books](https://sre.google/books/) — reliable operations, monitoring, incident response, and systemic learning.
