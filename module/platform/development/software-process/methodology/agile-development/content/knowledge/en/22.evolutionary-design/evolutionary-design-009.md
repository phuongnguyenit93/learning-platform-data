# Evolutionary Design: Recording Architectural Decisions and Validating Key Assumptions

A team building a workshop registration app must handle many learners registering concurrently. One programmer suggests a message queue; another prefers database transactions; a third says "let's use microservices so it scales easily later." The team picks an option in a meeting without recording why. Three months later, a new teammate inspects the structure with no clue which risk it solved. When traffic surges, the team ends up guessing past assumptions while fearing edits because nobody knows what might break.

**Evolutionary design** does not treat architecture as a finished blueprint predicted accurately upfront. Design evolves as the team learns more about the product, quality, constraints, and technology. However, **controlled evolution does not mean ad-hoc decisions or missing records**. Teams need to know what was chosen, why, what is assumed, what evidence exists, and what events trigger a review.

Two mutually reinforcing practices:

1. **Record architectural decisions** in a concise note capturing context and consequences, commonly called an **Architecture Decision Record (ADR)**.
2. **Validate critical assumptions** through purposeful experiments, observation in real or staging systems, automated architectural checks, and user feedback.

This lesson belongs to the **AGILE_DEVELOPMENT** module: adaptive development through early feedback, incremental delivery, and continuous improvement; combining user stories, backlogs, Scrum, Kanban, XP, and workflow metrics. Here the focus is **making architectural decisions traceable, testable, and changeable as learning grows**, instead of turning ADRs into approval bureaucracy or treating unverified assumptions as facts.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain evolutionary design and distinguish it from **ad-hoc design** or **locking down the whole architecture upfront**.
2. Distinguish **problem, constraint, assumption, hypothesis, decision, evidence, and consequence**.
3. Write a concise **ADR** with enough context: status, options, rationale, trade-offs, and review triggers.
4. Manage decision lifecycles—**proposed, accepted, implemented, validated, superseded**—while preserving history.
5. Identify and prioritize **high-risk assumptions**, especially around data, security, performance, availability, and modifiability.
6. Design **spikes, prototypes, integration tests, performance tests, and architectural fitness functions** to gather matching evidence.
7. Distinguish what an experiment proves, what remains **inconclusive**, and when data must be revalidated.
8. Connect ADRs with code, tests, CI, the Product Backlog, Sprint Review/Retrospective, Kanban flow, and XP practices.
9. Plan replacing an old decision via incremental, data-safe changes with rollback options.
10. Practice an architectural case study on a workshop registration app from initial choice to validation and change.

## 2. What Is Evolutionary Design?

### 2.1. Design Is an Adaptable Chain of Decisions

In evolutionary design, the team builds a **simple structure meeting current needs**, protects critical properties, and keeps adapting as new evidence arrives. Design does not stop after a diagramming session.

A common loop:

~~~mermaid
flowchart TD
    A[Understand product goals and constraints] --> B[Identify architectural decision]
    B --> C[Record options, assumptions, risks in ADR]
    C --> D[Experiment or build a small slice]
    D --> E[Verify via tests, ops, feedback]
    E --> F{Do assumptions still hold?}
    F -->|Yes| G[Continue and watch change conditions]
    F -->|No| H[Propose replacement, write new ADR, migrate safely]
    G --> A
    H --> A
~~~

This is an **illustrative learning cycle**, not a mandatory architectural framework process. Small decisions can be made and verified fast; choices touching sensitive data or platform shifts warrant deeper evaluation.

### 2.2. Two Extremes to Avoid

| Extreme | Symptom | Consequence |
| --- | --- | --- |
| **Design everything before learning** | Pre-selects dozens of services, DBs, queues, scaling layers with no metrics | High build and maintenance costs; hard to undo bad choices |
| **No design, just hack until it runs** | Every story drops conditionals anywhere; lacks dependency boundaries or invariants | Technical debt, regressions, unrecoverable data, single-person silos |
| **Controlled evolutionary design** | Decides what must be settled, logs impactful choices, verifies risks, evolves via small slices | Sustains quality and learning capacity as context shifts |

**Simplicity** does not mean **lack of correctness**. Even small products must protect data rights, transactions, and key invariants; they just do not need distributed platforms built prematurely for hypothetical growth.

### 2.3. Architecture Also Shapes Options and Limits

An architectural choice can alter:

- Testability and integrability.
- How data is stored, synced, and recovered.
- Reliability and load capacity.
- Cost of adding new features.
- How teams deploy, monitor, and handle incidents.
- Dependence on a vendor or single expert.
- Cost of swapping components later.

Thus ADRs are not solely for "picking a programming language"; choices around **module boundaries, data ownership, transactions, events, third-party integrations, and safety requirements** are often well worth recording.

## 3. Distinguishing Problems, Assumptions, Decisions, and Evidence

Much architectural debate stems from conflating these concepts.

| Element | Question | Workshop app example |
| --- | --- | --- |
| **Problem** | What difficulty are users or the system facing? | Two learners might both confirm the last available seat |
| **Goal** | What outcomes and properties must hold? | Never exceed capacity; return consistent status |
| **Constraint** | What must be obeyed unconditionally? | Protect personal data; never record invalid confirmations |
| **Assumption** | What do we believe without sufficient proof yet? | Existing relational DB and transactions suffice for initial load |
| **Testable hypothesis** | What observable result follows if the assumption holds? | Under defined concurrent requests, total confirmed never exceeds capacity |
| **Options** | Which alternatives exist? | Conditional update in transaction; lock; queue |
| **Decision** | Which option is chosen in current context? | Use atomic update in existing database |
| **Evidence** | Which tests, metrics, research, or data support or refute it? | Integration tests with concurrent transactions and final DB state |
| **Consequences** | What benefits and costs follow this choice? | Simpler than dedicated queue, yet relies on DB capacity and retries |

An **assumption** does not become a **fact** merely by appearing in an ADR. Nor does a **decision** stay optimal forever simply because it was accepted today.

### 3.1. Facts, Assumptions, Inferences, and Commitments

Example:

- **Observed fact:** in trials, 18/20 requests received accurate status under the executed checks.
- **Assumption:** the current option handles 100 requests competing for the final seat safely.
- **Inference:** run concurrency tests and inspect retries before expanding live usage.
- **Decision:** select option A for the first version, subject to mandatory verification criteria.

Without separating these, teams write "DB easily handles 100 req/s" without ever measuring in a suitable environment.

### 3.2. Critical Assumptions Often Hide in Everyday Remarks

Every statement below embeds an assumption:

- "At launch there will probably only be a few concurrent users."
- "The provider will deliver events strictly once."
- "Nobody modifies registration status directly in the database."
- "We can always roll back schemas."
- "Service B will respond within 100 ms."
- "Just add caching and performance will be fine."
- "Ops will naturally monitor notification failures."

A short analysis session can ask: **"If this claim fails, what breaks, who pays the price, and how can we test before making a big commitment?"**

## 4. Architecture Decision Record (ADR): What to Store and Why

### 4.1. ADRs Capture Decision Rationale

An **ADR** is a short record describing a **meaningful architectural decision in its specific context**, along with options and consequences. It answers for future readers:

1. Which problem forced a decision?
2. What did the team know and not know at the time?
3. Which alternatives were weighed?
4. What was chosen, and why?
5. Which trade-offs were accepted?
6. What must be validated, and what triggers a review?
7. Is the decision still active or superseded?

Do not mistake an ADR for a dozens-of-pages system blueprint. Nor does it **replace code, tests, diagrams, operational runbooks, or contract docs**.

### 4.2. Which Decisions Deserve an ADR?

Consider an ADR when a decision has one or more of these traits:

- Hard to reverse, high migration cost.
- Impacts correctness, security, data rights, or compliance.
- Establishes module/ownership boundaries or inter-component communication styles.
- Chooses how transactions, consistency, retries, or events work.
- Sets a constraint multiple teams must follow.
- Switches platforms, technologies, or vendors creating major coupling.
- Involves **multiple plausible options with non-obvious trade-offs**.
- Likely to prompt "why did we build it like this?" months later.

Skip ADRs for **variable renames, CSS tweaks, adding unit tests, or minor refactors** carrying no architectural impact. Code reviews and tests handle those nicely.

### 4.3. Core Sections of an ADR

| Field | Expected content | Pitfall to avoid |
| --- | --- | --- |
| **ID and title** | Unique name stating the decision clearly | Vague titles like "New design" |
| **Status** | Proposed, Accepted, Superseded… per convention | Unclear whether the choice is active |
| **Context** | Problem, Product Goal, constraints, current state | Listing only technology names |
| **Decision drivers** | Selection criteria and priorities | Inventing criteria afterward to justify a favorite |
| **Options** | Realistic alternatives weighed, including doing nothing if sensible | Fake list with only one real choice |
| **Decision** | What was chosen, scope, and effective timing | Vague statements like "use modern architecture" |
| **Rationale and trade-offs** | Benefits, costs, risks, sacrifices | Listing pros only |
| **Assumptions** | Unproven beliefs the choice rests on | Treating beliefs as facts |
| **Validation** | Tests, fitness functions, result links, pass conditions | "Test later" with no owner or deadline |
| **Review triggers** | Timeframes or data thresholds prompting revisit | Treating decisions as permanent forever |
| **Links** | User stories, spikes, issues, tests, superseding ADRs | Records disconnected from code and work |

There is **no single mandatory ADR template for every organization**. The best format is the one your team actually writes, reads, and maintains.

### 4.4. Practical Complete ADR Example

Below is an **illustrative document for a hypothetical product**, not a real production record:

~~~markdown
# ADR-007: Use DB conditional update to enforce workshop capacity

Status: Accepted (subject to validation conditions)
Date: 2026-11-23
Decision owner: Engineering team with Product Owner confirming business risk

## Context
Each workshop has limited seats. Two valid requests may arrive near
simultaneously; we must never create two confirmations for one final seat.
The first release uses the existing relational database.

## Decision drivers
- Never exceed capacity across any supported confirmation operation.
- Handle retries with the same request key without creating duplicates.
- Simple enough to operate and verify in the initial phase.
- Measurable and scalable as real demand grows.

## Options
A. Conditional UPDATE inside transaction + unique request key.
B. Queue with a single worker serializing all confirmations.
C. In-memory lock per application instance.

## Decision
Choose A for initial release. Seat count update and confirmation record
creation must share one transaction. Request keys must enforce uniqueness
per policy. Never rely on per-instance in-memory locks when scaling horizontally.

## Consequences
+ Avoids operating a separate queue upfront.
+ Capacity invariant enforced directly at the data boundary.
- May create row contention under heavy concurrent traffic.
- Requires designing retries, timeouts, idempotency, and error observability.

## Assumptions to validate
H1: With one seat left, 100 distinct competing requests produce
    at most one valid new confirmation in final stored data.
H2: Retrying the same request key creates zero extra confirmations.
H3: Latency under test load meets agreed targets.

## Evidence and checks
- Integration tests against DB type/config close to production.
- Multi-round concurrency tests checking final stored data.
- Load tests capturing p95 latency, errors, and transaction retries.
- Guardrail: block release if any capacity breach occurs.

## Review triggers
H1/H2 disproven; load or latency exceeds agreed thresholds;
data boundary shifts or service scaling requirements change.

## Links
Story WS-13; integration test WS-13-IT;
experiment EXP-04; new ADR if choice changes.
~~~

Some teams store Markdown ADRs right alongside code and discuss them in pull requests; others use versioned wikis. **What matters is discoverability, links to actual changes, and traceability when original authors move on.**

### 4.5. ADRs Do Not Prove a Solution Works

Status **Accepted** means the option was **chosen for the stated context**, not that hypotheses H1–H3 passed verification. Evidence may arrive after deciding. If a mandatory check fails, block risky release, revisit the decision, or fix implementation—never merely edit "passed" into the ADR.

## 5. ADR Lifecycle and Managing Superseded Decisions

### 5.1. Illustrative State Model

~~~mermaid
flowchart LR
    A[Proposed: under discussion] --> B[Accepted: selected]
    A --> R[Rejected: not selected]
    B --> C[Implemented: applied]
    B --> D[Superseded: replaced by newer decision]
    C --> D
    C --> E[Retired: no longer applicable]
~~~

This is an **optional team convention**. Many teams simply use **Proposed – Accepted – Superseded** and track implementation status in issues. Avoid inventing extra states that add no value.

### 5.2. Distinguish Accepted from Implemented

An ADR accepted today before code changes is an **intended decision**. Reporting "the system uses the new transaction flow" before migrations run misleads risk reviews.

You can track:

- **Decision status:** Accepted.
- **Implementation status:** not started / in progress / verified.
- **Evidence status:** experiment pending / passed within scope X / needs review.
- **Next review:** when load crosses threshold or write patterns shift.

Do not add four fields to every ADR if linked issues/tests already track them clearly. Just **never confuse paper decisions with running software**.

### 5.3. Preserve History When Decisions Change

Suppose the team moves from a single DB to an async queue as background load grows. Proper record-keeping:

1. Write a **new ADR** stating new context and evidence driving the shift.
2. Link the new ADR as **superseding** the old ADR.
3. Mark the old ADR **Superseded** and point to the replacement.
4. Keep **prior rationale and assumptions** intact so readers understand the journey.
5. Link migration plans, tests, and real cutover timing.

Never quietly edit an old ADR to pretend the team **"predicted everything right from day one."** Decision history fuels learning; overwriting old reasoning hides which assumptions changed.

### 5.4. Store ADRs Alongside Code or in Separate Tools?

| Option | Pros | Limitations |
| --- | --- | --- |
| **Markdown versioned in repository** | Reviewed with code, diffable, tied to commits | Needs naming, linking, and search conventions |
| **Wiki / product docs** | Accessible to non-technical stakeholders | Can drift from code; needs edit history and ownership |
| **Decision log in work tracker** | Linked to priorities, issues, and experiments | Context can vanish if tickets close or tools migrate |
| **Hybrid** | Authoritative ADR in one place, linked from backlog, code, wiki | Must prevent conflicting duplicate copies |

Pick **one authoritative source per decision**, leaving links or summaries elsewhere. Never maintain three independent ADR copies that drift out of sync.

## 6. Assumption Register: Document Unknowns Instead of Locking Design on Faith

An **assumption register** is an explicit list of assumptions affecting key decisions. It can be a small table, issue-tracker view, or embedded alongside ADRs.

### 6.1. Minimum Useful Fields

| Field | Meaning | Example |
| --- | --- | --- |
| **ID** | Linkable identifier | ASM-04 |
| **Assumption statement** | Testable true/false claim within clear bounds | Conditional update never confirms above capacity |
| **If wrong?** | Impact on users, data, ops | Possible overbooking / overselling seats |
| **Uncertainty level** | How reliable current evidence is | Not yet concurrency-tested against real DB |
| **Verification method** | Test, spike, measurement, or study | Integration/concurrency test |
| **Owner** | Who tracks until resolved | Developers owning transactions |
| **Validation deadline** | Before which event must we know | Before opening live registrations |
| **Status** | Unknown, supporting evidence, contradicted… | In validation |
| **Evidence link** | Test/report link, date, and scope | EXP-04, DB config X |

Never record "DB is fast enough" as a testable claim. Specify **fast enough for which operation, under what load, in which environment, and under what threshold**.

### 6.2. Workshop App Assumption Register Example

| ID | Assumption to inspect | If wrong | Verification priority | How to learn |
| --- | --- | --- | --- | --- |
| **A-01** | Concurrent updates cannot overbook capacity | Corrupted data and severe trust loss | **Very high** | Contention tests on real data store |
| **A-02** | Retries with same request key cause no duplicates | Duplicate records requiring manual support | **Very high** | Idempotency and network-fault tests |
| **A-03** | First release handles projected load on existing DB | High latency, timeouts, bottlenecks | High approaching launch | Load test with representative scenarios |
| **A-04** | Users understand pending vs. confirmed states clearly | Support inquiries or mistaken belief of having a seat | High for Product Goal | Observe pilot users |
| **A-05** | Email provider can swap cheaply later | Vendor lock-in | Medium, depends on contract | Adapter/contract swap spike |
| **A-06** | Homepage needs elaborate animations | Building low-value polish | Usually lower than data risks | Quick user trials per priority |

Priorities are **suggestions within this hypothetical scenario**. New legal mandates, product types, or SLAs can change the order.

### 6.3. Evidence Confidence Is Not Binary

Useful statuses include:

- **Unknown:** no relevant data yet.
- **Evidence supporting:** evidence holds within tested scope.
- **Evidence contradicting:** observations disprove the assumption.
- **Not currently relevant:** context shifted so the assumption no longer decides anything.
- **Needs revalidation:** conditions changed, requiring fresh checks.

**"Evidence supporting" is not "proven forever."** A passing load test at small scale does not prove production survives 10x traffic.

### 6.4. Assumptions Need Expiration Dates

Business-logic invariants stay guarded long-term by tests and data constraints. Operational assumptions—traffic, infra pricing, user behavior, vendor behavior—**change over time**.

Record **date, scope, and re-measurement triggers**. Never treat old load tests on outdated configs as permanent proof for today's architecture.

## 7. Prioritize Assumptions by Risk, Not Order of Appearance

Teams rarely have capacity to verify every assumption. Pick those where **being wrong causes major damage**, especially when a low-cost test exists prior to commitment.

### 7.1. Three Screening Questions

1. **How bad if the assumption fails?** Data loss, leaks, outages, migration cost, or lost user value?
2. **How weak is current evidence?** Just opinions, a one-off demo, or representative testing?
3. **When must we know?** If discovered post-release, are consequences still acceptable?

You can factor in **verification cost** and **decision reversibility**, yet never use custom scorecards to ignore severe safety constraints.

### 7.2. Illustrative Risk Matrix

| Consequence if wrong | Relatively strong evidence | Weak or missing evidence |
| --- | --- | --- |
| **Very high** | Maintain automated checks, monitor shifts, re-verify when boundaries change | Prioritize validation and/or protective controls immediately |
| **Medium** | Watch signals; check at suitable milestones | Run small experiment before committing |
| **Low, easily reversible** | Keep process light once clear | Decide small, observe afterward, avoid over-analysis |

This matrix is a **practical sorting aid**, not a calibrated probability model. You cannot claim "risk equals 2" without reliable data.

### 7.3. Prioritize by Decision Timing

Assumption A-01 on duplicate confirmations must be verified **before accepting live registrations**, because fallout is hard to reverse. Assumption A-05 on swapping email providers can wait if switching costs are low and contracts avoid lock-in.

**Lean and evolutionary design align here:** test dangerous unknowns early, while avoiding complex commitments for unproven futures.

## 8. Turning Assumptions into Testable Hypotheses

### 8.1. Vague Assumptions Make Experiments Useless

Weak statements:

- "The system will be fast."
- "Queues will be safe."
- "Microservices scale easily."
- "Users like receiving emails."
- "The database will handle heavy load."

They lack **operations, conditions, thresholds, measurement methods, and scope**.

### 8.2. Useful Hypothesis Template

A helpful template:

> **Under** [context and load], **if we use** [option], **we expect** [measurable behavior] **within** [thresholds and guardrails]. **We will verify using** [method, data, environment], **before** [decision milestone].

Example:

> For a workshop with one seat left, when **100 distinct requests** attempt confirmation near-simultaneously across two app instances sharing one database, new successful confirmations **never exceed one**, final capacity is never exceeded, and retries with identical request keys create no duplicate records. The team verifies via integration tests running real transactions and inspecting stored state once all requests complete.

This is a **correctness hypothesis**, not sufficient measurement for performance or whole-system resilience.

### 8.3. Separate Business Correctness from Performance Criteria

| Dimension | Example hypothesis | How to check |
| --- | --- | --- |
| **Correctness** | Never confirm past seat limit | Check final DB state under contention |
| **Idempotency** | Retries with same key cause no duplicate side effects | Retry, timeout, duplicate-send tests |
| **Performance** | p95 latency stays below assumed target at defined load | Configured load tests with metrics |
| **Reliability** | When email gateway fails, saved confirmations remain intact | Fault injection/contract checks |
| **Authorization** | Users cannot read registrations outside their permissions | Security/authorization tests |
| **User value** | Most pilot users grasp "pending" status clearly | Observe behavior in trials |

Passing one row **never proves** the remaining rows.

### 8.4. Document Evidence Limits

If tests ran on an in-memory database, never claim you proved PostgreSQL or another RDBMS's locking behavior. If load tests ran from a laptop, record machine, network, dataset, and request counts. If feedback came solely from internal coworkers, do not generalize it to all learners.

**Good evidence is more than "PASS"; it states precisely what was tested under which conditions.**

## 9. Methods for Validating Architectural Assumptions

### 9.1. Match Test Method to Question Type

| Method | Questions answered well | Limitations |
| --- | --- | --- |
| **Timeboxed technical spike** | Can a tech solve a new or unclear task? | Exploratory code usually lacks production quality |
| **Prototype / proof of concept** | Is an option technically or experientially feasible? | One successful demo proves neither stability nor ops readiness |
| **Unit tests / TDD** | Are small rules right and easy to change? | Does not verify real transactions, networks, or load |
| **Integration/contract tests** | Do components and boundaries obey contracts? | Depends on how closely test setup mirrors reality |
| **Concurrency/fault tests** | Do data and systems stay sound under contention/faults? | Cannot cover every interleaving or failure mode |
| **Load/performance tests** | What are latency, throughput, and resource usage at defined load? | Results depend heavily on config, data, and load shape |
| **Security review / auth checks** | Are access rules and data risks protected? | Needs expertise and testing against realistic attack surfaces |
| **Migration rehearsal** | Can legacy data migrate/roll back or recover cleanly? | Needs representative data and safe environments |
| **Canary / incremental rollout** | How do changes behave live at small scale? | Requires observability, isolation, and rollback plans |
| **User observation** | Does the solution actually solve the user's problem? | Distinct from proving data-layer correctness |
| **Architectural fitness function** | Do architectural properties still satisfy chosen criteria? | Checks only what is specified and measured |

### 9.2. Spikes Must Have a Question and Stopping Criteria

A spike is not a license to "research until bored." Example:

~~~text
Spike: Verify DB conditional update mechanics

Question:
Can one workshop confirmation request protect capacity
using an atomic update on our existing database?

Scope:
Minimal workshop table, one confirmation transaction,
concurrent requests from two test app instances.

Timebox:
Two working days (illustrative example).

Needed data:
Confirmed counts, final DB state, retries, deadlocks,
response times, and errors.

Stopping criteria:
Evidence on correctness and tested limits gathered;
or clear list of risks unverifiable within the timebox.

Output:
Test code, reproduction steps, results, limits,
recommendation to proceed or switch options.
~~~

Even if a spike yields inconclusive answers, the outcome helps: **document what remains unknown, consequences, and decision deadlines**. Never turn a running prototype directly into production code by default.

### 9.3. Set Guardrails Before Testing

Especially regarding data and safety:

- Never run destructive load tests directly on production without proper procedures and safe bounds.
- Use synthetic or privacy-sanitized data.
- Set resource limits, access bounds, and kill switches.
- Define severe failure conditions that halt release.
- Assign clear responsibility for evaluating results.

A test **must never create real risk merely to gather fast evidence**.

## 10. Technical Example: Validating the No-Overbooking Assumption

### 10.1. Distinguish Calculation Rules from Data Protection

A pure helper can answer:

~~~java
public boolean canConfirm(int confirmed, int capacity) {
    return confirmed >= 0
        && capacity >= 0
        && confirmed < capacity;
}
~~~

This works on consistent inputs, yet **does not stop two concurrent requests from both reading `confirmed = 9` on a capacity-10 workshop and both updating**.

The "never exceed capacity" invariant must be guarded at the **data-update boundary** and tested through the actual persistence mechanism.

### 10.2. An Atomic Update Idea

With **PostgreSQL** (exact syntax and behavior depend on DB engine and transaction settings), investigate a conditional update:

~~~sql
-- Illustrates conditional update idea, not a full
-- production registration transaction.
UPDATE workshop
SET confirmed_count = confirmed_count + 1
WHERE id = :workshop_id
  AND confirmed_count < capacity
RETURNING confirmed_count;
~~~

If no seats remain, the update returns zero rows. When concurrent transactions modify the same row, the database enforces locking and evaluates conditions appropriately—yet **you must test under target isolation levels, configurations, datasets, and real app flows**.

Complete registration handling likely also requires:

- Inserting the registration record in the **same transaction** as incrementing the seat count.
- A **unique request key** per idempotency rules.
- Handling retries from timeouts or client resends.
- Rolling back transactions if related writes fail.
- Policies distinguishing received, waiting, confirmed, and rejected states.
- Never sending confirmation notices before transaction outcome is reliably known.

The SQL snippet above is **not a complete production recipe**. Deploying only an UPDATE without atomic registration inserts and idempotency still risks corrupted data or false notifications.

### 10.3. Critical Integration Test Plan

~~~text
Experiment EXP-04: Confirming the final seat under contention

Setup:
- Workshop capacity = 10, confirmed_count = 9.
- 100 distinct requests attempt confirmation concurrently.
- Run across two instances if production runs multiple instances.
- Database and isolation level matching target config.

Execution:
1. Initialize clean data and distinct request keys.
2. Launch 100 requests near-simultaneously using synchronized barriers.
3. Wait for completion or timeout and categorize responses.
4. Read final state directly from the database.
5. Verify new confirmations, registration rows, and response statuses.
6. Repeat across varied timings and speeds.
7. Resend selected request keys to test idempotency.
8. Inject targeted faults and inspect rollback/retry behavior.

Assertions:
- confirmed_count never exceeds capacity.
- At most one new confirmation succeeds for the final seat.
- Registration rows match count per business rules.
- Retries with identical key create no extra confirmations or notifications.
- All outcomes carry clear business meaning and observability.

Evidence:
- App version, DB version, config, run counts, logs,
  final states, and untested edge cases.
~~~

If tests pass, the team holds evidence **under the tested conditions**. You cannot conclude every future interleaving, network partition, schema edit, or infra change is safe. Keep key regression suites running as code and architecture evolve.

### 10.4. Guarding Results When Sending Notifications Asynchronously

If the team emits notification events post-confirmation, a common assumption is **events may arrive late or duplicated**. Clarify:

- What happens if duplicates send?
- How is consumer idempotency implemented?
- If DB writes succeed yet event publishing fails, how do data and notices recover?
- Is a **transactional outbox** or equivalent consistency pattern needed?
- What status do users see while notifications lag?

Never claim **end-to-end exactly-once delivery** merely because a queue was added. State exact guarantees grounded in your broker, consumer, database, and external side effects.

## 11. Architectural Fitness Functions: Turning Quality into Repeatable Checks

### 11.1. What Is a Fitness Function?

An **architectural fitness function** is an objective or clear evaluation verifying whether architecture continues to satisfy a **chosen critical property** as the system evolves. It can be fully automated, semi-automated, or executed periodically under explicit criteria.

Examples:

- Business modules never import controller/web framework packages directly.
- Zero over-capacity confirmations occur under defined contention tests.
- Inter-service contracts stay compatible per policy.
- p95 latency at a meaningful load stays within defined targets.
- Schema migrations run cleanly on representative test datasets.
- Zero unauthorized data accesses pass key security tests.
- Operations recover cleanly after defined failure classes.

**No universal fitness function suite fits every system.** Select properties tied to Product Goals, constraints, and real risks.

### 11.2. Example Checks Linked to ADRs

| Decision/assumption | Property to protect | Fitness function or check | Cadence |
| --- | --- | --- | --- |
| ADR-007: confirm via DB transaction | Capacity consistency | Concurrent integration test; final DB never exceeds capacity | Related changes and pre-release |
| Domain boundary ignores HTTP | Module architecture | Package/module dependency ban check | In CI |
| Notification gateway behind adapter | Provider swappability | Contract tests on adapter and test doubles/real sandbox | On adapter edits |
| Response-time expectation | Performance at stated load | Load test tracking p95 and errors | Before scale milestones, infra changes |
| Registration data authorization | Data protection | Authorization tests and permission reviews | Related changes |
| Schema migration plan | Safe upgrades | Migration dry runs and data verification | Before each migration |

A red check should trigger action: determine whether **an architectural commitment broke**, the test is wrong, or context shifted. Never delete tests simply to keep pipelines green.

### 11.3. Automating Structural Checks

Example of a **dependency rule**:

~~~text
Rule ARCH-01:
Domain packages must not import controller,
HTTP transport, or persistence implementation packages.

Reason:
Business rules must remain testable and changeable independently
of transport and storage mechanisms.

Check:
Source dependency analysis in CI.

Failure:
Build fails or raises warning with owner and fix SLA per
agreed severity rules.
~~~

Never use such rules to force complex multi-tier architectures regardless of need. Rules add value when protecting **worthwhile boundaries** without unreasonable overhead.

### 11.4. Performance Needs Measurable Criteria and Conditions

Example **hypothetical** requirement:

> "In a staging environment matching operational specs under 200 confirmation requests per minute, p95 API latency must stay under 400 ms, non-full-capacity error rates stay below agreed thresholds, and count never exceeds capacity."

400 ms and 200/min are illustrative placeholders. Measuring p95 from 10 sequential laptop requests and claiming production readiness is untrustworthy.

Always record:

- Machine and DB specs, replica counts.
- Dataset sizes and access patterns.
- Warm-up duration, run duration, load shape.
- Latency calculation and error categorization.
- Caching, network, and downstream dependency impacts.
- Run counts and observed variance.

### 11.5. Fitness Functions Do Not Replace Value Thinking

A system with clean module boundaries, green tests, and low latency can still ship features **nobody wants**. Separate:

- **Architectural fitness:** does architecture hold vital properties?
- **Quality of delivery:** do Increments meet quality standards?
- **Product outcome:** do users receive real value?

Measure all three appropriately; never turn fitness function counts into Developer KPIs.

## 12. Experimenting with Architectural Options: Keeping Options Open, Converging on Evidence

### 12.1. Comparing Options Under Real Conditions

A team weighs how to send notifications after confirming registrations:

| Option | Upsides | Costs/risks | Assumptions to check |
| --- | --- | --- | --- |
| **A. Call gateway directly inside request** | Simple initially | Slows API when gateway lags; email failure risks API failure | Gateway has acceptable latency, reliability, and retry policy |
| **B. Persist send request in outbox/table, process async** | Decouples confirm from send; supports retries cleanly | Async lag; must run worker and track send state | Eventual consistency acceptable; reliable ops |
| **C. Dedicated broker/event bus** | Supports multiple consumers, event fan-out | Extra infra, event contracts, retries, observability | Real multi-consumer demand and ops capacity |
| **D. Skip proactive send; show clear UI status** | Minimal dependencies; fast user learning | Users leaving page may miss updates | Proactive alerts non-critical early on |

This table does not claim B or C is always better. Decisions hinge on **user value, timeliness constraints, correctness, and team capability**.

### 12.2. Keeping Limited Options Open

Design can separate **seat confirmation rules** from **notification channels**, enabling later provider swaps without changing core business logic—without building full email, SMS, and push adapters before evidence exists.

**Designing for adaptability ≠ building every option.** Keep valuable seams and test assumptions capable of changing the choice.

### 12.3. A Spike Comparing A and B

Goal:

> "When the email gateway times out or fails, can confirmed registrations remain intact while the system recovers notification delivery?"

Steps:

1. Stand up minimal versions of both approaches in a safe environment.
2. Inject timeouts and duplicate requests.
3. Record registration states, notification states, and delivery counts.
4. Inspect logs/metrics to see whether operators can diagnose failures.
5. Measure API latency and time-to-notification under test conditions.
6. Weigh build/ops cost against early-stage needs.
7. Record evidence and limits, then propose a choice before release milestones.

Never pick B merely because demos look "more architectural." If immediate emails add little user value yet, option D could be the right minimal first step.

## 13. Incremental Architectural Transitions with Rollback Capability

### 13.1. New Decisions Require Plans to Transition Running Systems

A new ADR **does not magically transform old code into new architecture**. When shifting data boundaries, transport styles, or vendors, the team must:

- Define **current state** and **target state**.
- Break work into small verifiable steps.
- Clarify dependencies and data owners.
- Maintain regression, contract, security, and data tests.
- Design monitoring and stop/rollback conditions.
- Record actual cutover dates—not just ADR approval dates.
- Define **when legacy paths retire** so dual systems do not linger forever.

### 13.2. Example: Moving Notifications to Background Processing

Suppose version 1 sends email synchronously; real metrics prompt moving to background processing. Illustrative progression:

~~~mermaid
flowchart TD
    A[Measure baseline: latency, errors, demand] --> B[New ADR: propose background processing]
    B --> C[Write contracts and idempotency tests]
    C --> D[Add outbox/worker in small scope]
    D --> E[Trial with limited data and users]
    E --> F{Guardrails and goals met?}
    F -->|Not yet| G[Halt expansion, analyze, fix, or roll back]
    F -->|Yes| H[Expand gradually and monitor]
    H --> I[Remove legacy path once verified]
    G --> C
~~~

Using an **outbox** is only one illustrative option. Evaluate transactions, schemas, retries, idempotency, and ops in your real product.

### 13.3. Expand – Migrate – Contract for Data

When changing schemas, consider:

1. **Expand:** add compatible read/write paths without breaking current callers.
2. **Migrate:** transition data and behavior incrementally while verifying consistency.
3. **Contract:** drop legacy data paths/columns once all parts migrated with verified safety.

Never drop legacy columns before all dependent apps deploy compatible builds. Code rollbacks **do not automatically roll back data safely** once irreversible schema shifts occur; prepare separate recovery plans and rehearse them.

### 13.4. When to Reverse a Decision

A new ADR may be needed when:

- Core assumptions are disproven.
- Product Goals or service scope change fundamentally.
- Operational costs become unsustainable.
- New security or data risks emerge.
- A vendor dependency alters contracts/capabilities.
- Scale and complexity outgrow what the solution was designed for.

Do not swap architecture every time a shiny tool appears. **Compare switching costs against the value and risk of staying put.**

## 14. Linking ADRs, Assumptions, Code, Tests, and Observability

### 14.1. Build a Simple "Traceability Thread"

A useful chain links user problems directly to code:

~~~text
Product Goal
  -> Product Backlog item WS-13
     -> Architectural risk A-01
        -> ADR-007 (Accepted)
           -> EXP-04 (concurrency test)
           -> integration tests
           -> database migration / implementation PR
           -> logs & metrics
           -> trigger to review ADR-007
~~~

You do not need specialized tooling to store every link. Reference IDs and URLs cleanly across ADRs, issues, and pull requests so future owners can **trace from rationale to evidence and implementation**.

### 14.2. Preserve Context, Not Just Tool Names

An ADR saying:

> "Decision: use Kafka because Kafka is great and scalable."

leaves unanswered:

- Which requirements demand a broker?
- How many producers/consumers exist now and soon?
- What ordering, delivery semantics, replay, and idempotency are required?
- Are operations and costs acceptable?
- Which simpler alternatives were rejected and by what evidence?
- Can the choice be re-evaluated if context shifts?

A strong record offers **evaluable reasoning**, not technology marketing copy.

### 14.3. Context Diagrams Support Yet Do Not Replace ADRs

System diagrams, C4 context/container/component views, or data-flow charts orient newcomers to current structure. Still:

- **Diagrams** depict structure or interactions.
- **ADRs** explain why that structure was chosen.
- **Tests/fitness functions** guard critical properties.
- **Observability** shows how the live system actually behaves.
- **Runbooks** guide incident response.

These artifacts complement each other. Even accurate diagrams go stale fast without update timestamps or code links.

### 14.4. Keep Records Synchronized with Code Changes

Add a review question:

> "Does this change alter an accepted architectural decision or key assumption?"

If **yes**, check:

- Which tests or guardrails must update?
- Should an old ADR change status or be superseded by a new one?
- Which operators and stakeholders need notice?
- Are migrations and rollback plans needed?

If **no**, skip writing new ADRs for ordinary pull requests. Keep **records trustworthy enough** without creating documentation bottlenecks.

## 15. Combining Architectural Decisions with Lean, XP, Scrum, and Kanban

### 15.1. Lean: Defer Hard-to-Reverse Commitments Until Sufficient Information Arrives

In Lean, keeping options open avoids waste when needs remain unclear. Yet **never delay validating safety risks** merely to "decide late."

For instance:

- Verify anti-overbooking transactions **early**, as failures directly harm users.
- Avoid buying expensive notification platforms before users prove demand.
- Time vendor decisions early enough to cover contracting, integration, testing, and release.

ADRs preserve choices; assumption registers and experiments supply evidence showing **when enough information exists to commit**.

### 15.2. XP: TDD, CI, Refactoring, and Simple Design

- **TDD** expresses rules and validates continuously.
- **Continuous integration** runs architecture/contract checks and regression suites automatically.
- **Refactoring** improves structure while tests guard behavior.
- **Simple design** avoids building oversized architectures beyond current needs.
- **Pair programming** and collective ownership spread boundary knowledge across teammates.
- **Small releases** test assumptions live before scaling up.

Never treat ADRs as substitutes for TDD, or treat unit tests as sufficient verification for data, permission, and performance decisions.

### 15.3. Scrum: Using Events to Inspect and Adapt

| Scrum touchpoint | How ADRs and assumptions fit |
| --- | --- |
| **Product Backlog refinement** | Spot architectural risks in PBIs; propose needed spikes/checks |
| **Sprint Planning** | Pick value slices and top risks to reduce first; weigh capacity and DoD |
| **During Sprint** | Developers run tests, adapt plans, protect Sprint Goal |
| **Sprint Review** | Inspect Increments and product results; adapt Product Backlog as needed |
| **Sprint Retrospective** | Examine whether decision reviews, tests, or migrations create bottlenecks |

**Product Owner** owns maximizing value and Product Backlog management; **Developers** own technical choices and execution inside the Scrum Team; **Scrum Master** supports Scrum effectiveness. Decisions with security, legal, or operational impact engage appropriate specialists and authorities.

ADRs do not have to wait for Sprint Review to be accepted. Decide when sufficient data arrives at the right time, avoiding stalling work or incident fixes.

### 15.4. Kanban: Let Validation Flow Through the System

A Kanban team can track architectural work such as:

- Spikes needing answers and evidence.
- Performance experiments.
- Integration tests and fitness functions.
- Sliced migrations.
- Scoped risk-reducing refactors.

Define **Definition of Workflow**, WIP limits, started/finished states, and exit criteria. For example, a spike is **finished** once reproducible findings and next decisions are clear—**not** when production code ships. Migrations follow distinct completion criteria.

Watching **work item age, cycle time, throughput, and blocked items** reveals which assumptions linger too long—never equate spike throughput directly with user value or feature stories.

### 15.5. Evidence-Driven Continuous Improvement

In Retrospectives or flow reviews, ask:

- Which ADR couldn't we find when needed?
- Which assumption failed, and why wasn't it tested earlier?
- Which tests caught risks before release?
- Was any decision kept too long despite shifting evidence?
- Did ADR writing turn into red tape slowing minor choices?
- What parts of the Product Goal remain unmet despite "pretty" architecture?

These questions keep **architecture serving the product**, never the reverse.

## 16. End-to-End Scenario: From Assumptions to ADRs and Controlled Change

### 16.1. Context

A team builds a workshop app with the Product Goal:

> Learners pick open sessions, submit registrations, and clearly see outcomes; coordinators guarantee zero overbooking.

The team currently runs one app and one relational database. Two issues arise:

1. Two requests may race simultaneously for the final seat.
2. Users repeatedly ask about status because they confuse "submitted" with "confirmed."

One member proposes **routing all registrations through a message queue** to "solve both."

### 16.2. Ask Questions Before Picking Technology

The team separates concerns:

| Question | Type | Does a queue automatically solve it? |
| --- | --- | --- |
| Keep seats within capacity? | Business correctness | Not automatically; still needs transactions, consumers, retries |
| Do users understand status? | Outcome and UI | No; requires notification/UX design |
| When email service slows, do confirmations suffer? | Coupling and reliability | Async may help; must verify |
| Are multiple independent consumers needed? | Integration demand | No evidence yet |
| Can we operate a broker safely? | Operational readiness | Unverified |

The team realizes a queue addresses **selected communication mechanics**, never replacing business correctness rules or user research.

### 16.3. Two Focused ADRs Instead of One Giant Choice

**ADR-007:** protect seat capacity via conditional updates and transactions in the existing DB, backed by concurrency and idempotency tests.

**ADR-008 (Proposed):** decide post-confirmation notification dispatch—comparing synchronous calls, outbox/worker, and dedicated broker once evidence arrives.

Splitting ADRs lets one decision **protect data immediately**, while notification delivery **waits for user evidence** while continuing small experiments.

### 16.4. Assumption Register Tied to Decisions

| ID | Related decision | What we need to know | How to check | Deadline |
| --- | --- | --- | --- | --- |
| A-01 | ADR-007 | Zero overbooking under contention | Integration/concurrency tests | Before opening registration |
| A-02 | ADR-007 | Retries cause zero duplicate side effects | Idempotency tests | Before opening registration |
| A-03 | ADR-007 | Latency acceptable at initial load | Scenario load test | Before scaling up |
| A-04 | ADR-008 | Do users need proactive emails or just clear status? | Observed user trials | Before picking vendor |
| A-05 | ADR-008 | Do gateway failures harm confirmations? | Fault spike | Before picking integration |

The team does not try proving assumptions years ahead. They prioritize **what hurts most if wrong right before delivery**.

### 16.5. Illustrative Experiment Outcomes

Suppose:

- **EXP-04:** 30 contention runs, each firing 100 concurrent requests for one remaining seat; under tested setup, zero runs exceeded capacity. Duplicate-key retries created zero extra rows in tested scenarios.
- **EXP-05:** 25 fault-injection runs timing out the email gateway; some synchronous confirmations stalled or threw avoidable errors.
- **User test:** 20 users tested clear status UI; 15 understood "pending confirmation," while 5 remained unsure what to do next.

**These are purely hypothetical illustrative figures**, not actual test or research runs. From them you can state:

- Evidence **supports** the transaction choice within tested bounds.
- Signals suggest synchronous email delivery **harms UX and reliability** during gateway errors.
- Insufficient basis yet to claim the status Product Goal is fully met.
- Insufficient data yet to conclude a dedicated queue beats outbox/worker or UI tweaks.
- Data-integrity tests must stay active across future code, DB, and config edits.

Never extrapolate "30 passing test runs" into a guarantee of **zero** race conditions forever.

### 16.6. Next Decisions

The team can:

1. Put critical correctness tests into CI.
2. Release the registration slice within DoD and ops bounds.
3. Refine pending-status UX and track user confusion.
4. Continue assessing notification dispatch via fault spikes and ops costs.
5. Accept ADR-008 with clear bounds once sufficient evidence lands.
6. Use incremental migration and recovery tests if notification architecture changes.
7. Update ADRs with evidence links, versions, and review triggers.

### 16.7. An Assumption Disproven as the Product Scales

Months later, real load climbs and confirmation latency exceeds acceptable thresholds. That **does not mean ADR-007 was a bad decision in its original context**. Conditions shifted, triggering a planned review.

The team should:

- Collect live data and pinpoint bottlenecks.
- Check transaction/index/query optimizations first.
- Propose a new ADR with options and trade-offs if another architecture is warranted.
- Verify invariant preservation and retry handling for the new approach.
- Plan staged transitions with observability and stop rules.
- Mark the old ADR **Superseded** once the new solution actually replaces it.

Evolutionary design chooses **the best fit for current context and evidence**, then pivots responsibly when context changes.

## 17. Measuring Effectiveness: Are Decisions Used and Risks Reduced?

Never measure success by **ADR counts** or **experiment counts**. Those can climb while zero user value ships.

### 17.1. Four Signal Categories

| Category | Question | Example |
| --- | --- | --- |
| **Decision traceability** | When edits arrive, can newcomers find rationale and active status? | ADRs link to code/tests and superseding ADRs |
| **Uncertainty reduction** | Do high-risk assumptions hold matching evidence? | A-01 has real integration tests; A-03 has load data |
| **Architectural & delivery quality** | Do boundaries, data, and ops stay intact during changes? | CI fitness tests, data errors, migration rehearsals |
| **Product value** | Do users receive intended benefits? | Fewer wrong confirmations, fewer status inquiries |

### 17.2. Track Decision Wait Times Too

Observe:

- Time from **spotting a risk** to an evidence-backed decision.
- Time spikes sit blocked awaiting findings.
- Repeated re-debates caused by **missing past rationale**.
- Rework costs from stale assumptions never revalidated.
- Stability of fitness functions and false-positive/flaky rates.
- Incidents and rework tied to data/contract boundaries.

Factor in **decision type and consequence severity** before comparing durations. Never enforce KPIs like "every ADR approved within 24 hours" when safety choices need serious scrutiny.

### 17.3. A Good ADR Need Not Be Long

If a newcomer reads it in minutes and grasps:

- What was chosen.
- Why.
- Which assumptions apply.
- Which tests or metrics back it.
- Costs and risks.
- When to revisit.

then the ADR is doing its job. Never enforce word-count minimums or elaborate diagrams for every choice.

### 17.4. Separate Architectural Improvement from Product Improvement

Suppose switching emails to background jobs cuts API p95 latency in benchmarks. That is **technical improvement evidence**. To verify **product value**, still track whether users receive accurate, timely statuses and understand outcomes.

Conversely, a UI copy improvement cutting confusion may deliver real value **without changing architecture**. Keep the Product Goal central; never equate extra infrastructure with product progress.

## 18. Common Mistakes with ADRs and Assumption Validation

| Mistake | Consequence | Adjustment |
| --- | --- | --- |
| ADR states only "pick tech X" | Hides problem and trade-offs | Document context, alternatives, drivers, consequences |
| Treating Accepted as all assumptions proven | False confidence | Separate decision status, implementation, and evidence |
| Omitting rejected alternatives | Newcomers re-argue old debates | Record 2–3 real options weighed and why rejected |
| Listing only pros | Masks costs and failure modes | Record downsides, risks, and limits |
| Overwriting old ADRs on pivots | Destroys learning history | Write a new ADR and link supersedes |
| One giant ADR covering everything | Unclear which assumption drives which choice | Split into independently evaluable decisions |
| Storing ADRs in multiple unlinked spots | Conflicting versions | Pick one authoritative home; link elsewhere |
| Assuming "DB will be fast" | Untestable claim | Specify load, operation, threshold, environment |
| Testing only mocks and declaring transactions safe | Misses races and real DB quirks | Run integration tests on realistic stores |
| Treating one passing run as permanent proof | Misses shifts under new load or configs | Record scope, versions, and revalidation triggers |
| Using load tests as proof of data correctness | Conflates distinct properties | Separate invariant, concurrency, performance, security tests |
| Spikes lacking questions or timeboxes | Endless research without decisions | Define target question, stop criteria, evidence |
| Shipping prototype code straight to production | Missing tests, security, ops | Enforce DoD, integration, quality, migrations |
| Writing fitness functions that never run | Boundaries erode unnoticed | Wire into CI or clear review cadences |
| Overly noisy/flaky checks | Teams ignore pipelines | Keep valuable checks; fix false positives |
| Abstracting ahead of every hypothetical tech | Bloated complexity | Keep needed optionality; skip speculative layers |
| Optimizing architecture while ignoring user value | Heavy infra yielding little benefit | Tie to Product Goals, outcomes, and guardrails |
| Skipping migration and rollback rehearsals | Transitions risk losing data | Rehearse, back up, use expand–migrate–contract |
| Missing validation owners/deadlines | Key assumptions slip past launch | Assign watchers, milestones, release gates |
| Treating ADRs as gates for every small refactor | Builds queues and red tape | Document only impactful, memorable choices |
| Reporting "tests green" without stating scope | Stakeholders overestimate certainty | Disclose data, environment, limits, remaining risks |

## 19. Practice Exercise: Recording Decisions and Validating Assumptions

### 19.1. Context

A team builds a workshop registration app where:

- Each session holds 10 seats.
- Concurrent requests may race for the last seat.
- Users need clear "received," "pending," or "confirmed" status.
- An external email service may lag or send duplicates.
- Relational DB exists; app can run across two instances.
- A stakeholder proposes switching immediately to microservices and a message queue.

This is a **hypothetical** scenario; no live production system is accessed or tested.

### 19.2. Task A — Separate Facts, Assumptions, and Decisions (15 min)

Classify:

1. "The product currently runs on a relational database."
2. "This database can handle 100 near-concurrent requests safely."
3. "Never confirm beyond seat capacity."
4. "We should adopt a queue because traffic will grow."
5. "Test 100 requests in a transactional environment to verify invariants."
6. "Choose conditional updates before considering a dedicated queue."

**Hint:** (1) stated context; (2) assumption needing measurement; (3) business constraint; (4) proposal built on growth speculation; (5) verification method; (6) decision acceptable **conditionally** after weighing options.

### 19.3. Task B — Write an ADR in 20 Minutes

Draft an ADR for "enforcing capacity via DB transactions in v1" covering:

- ID, title, date, status.
- Context and related Product Goal.
- At least three decision drivers.
- At least two real alternatives and selection rationale.
- Benefits, costs, risks.
- Two assumptions to validate.
- One experiment with clear PASS/FAIL criteria.
- Review triggers and work links.

A solid ADR **need not be long**, yet readers must understand why the team **did not adopt a queue upfront**.

### 19.4. Task C — Prioritize Assumptions (10 min)

Order verification priority:

- **A:** no overbooking under concurrent load.
- **B:** users understand status accurately.
- **C:** performance suffices at initial load.
- **D:** email provider can swap easily later.
- **E:** homepage animations raise registrations.

Justify using **consequences if wrong, current evidence, decision deadlines, and validation value**. No single fixed ordering fits every product, yet A is a critical data risk before accepting real confirmations.

### 19.5. Task D — Design an Invariant Experiment (20 min)

Design EXP-04 specifying:

1. Hypothesis and test conditions.
2. Workshop `capacity = 10`, `confirmed_count = 9`.
3. 100 **distinct** near-concurrent requests across two instances.
4. Checking confirmed count and final stored data.
5. Testing retries with the **same request key**.
6. Inspecting transaction failure/timeout cases.
7. PASS, FAIL, and **inconclusive** criteria.
8. DB config, isolation level, code version, and run counts.
9. Remaining risks after passing.
10. Actions if tests fail.

**Hint:** baseline invariants require stored count ≤ 10, at most one new valid confirmation, and zero duplicates from same-key retries. Passing in a test environment **never guarantees all failure modes are impossible**.

### 19.6. Task E — Define Fitness Functions (15 min)

Design at least:

- **One correctness check:** capacity invariant.
- **One structural check:** domain independent of HTTP frameworks.
- **One modifiability check:** notification gateway contract.
- **One thresholded performance check:** stated load assumption.
- **One security check:** prevent users from reading others' registrations.

For each check, state **how it runs, failure conditions, alert recipient, and cadence**.

### 19.7. Task F — Deciding When Evidence Shifts (15 min)

Suppose two months later:

- Capacity correctness still holds.
- Confirmation p95 climbs under real traffic.
- Requests stall contending on single workshop rows.
- Engineering proposes adding a queue.

Explain how you would:

1. Investigate and measure further to isolate causes.
2. Evaluate simpler steps before adding new infrastructure.
3. Write a new ADR versus overwriting the old ADR.
4. Define safety conditions during migration.
5. Retain critical tests so speed never compromises correctness.
6. Decide when legacy structures can be deleted.

**Hint:** write a new ADR backed by evidence, link supersession, measure, and trial the new path. Switch traffic fully only once data, ops, and guardrails verify cleanly. Never assume queues solve every bottleneck automatically.

### 19.8. Task G — Computing and Interpreting Experiment Rates (10 min)

In a **hypothetical** test, 40 automated runs tested one setup: 39 passed and one revealed an over-capacity state.

1. Compute pass rate: **39/40 = 97.5%**.
2. Should you say "97.5% safe, good to ship"?
3. What decision follows when one run breaks a critical invariant?
4. What artifacts must be kept to reproduce the bug?
5. After fixing, how should regression checks update?

**Hint:** breaking a critical invariant can be a **release blocker** regardless of high pass percentages; investigate root causes and verify the fix. Data integrity is not an acceptable-defect-rate game.

### 19.9. Task H — Discussing with Scrum or Kanban Teams (15 min)

In Scrum, outline how you present this at refinement/Sprint Planning:

- Which user value does the PBI serve?
- Which decisions must lock before picking a slice?
- Which assumptions need a short spike?
- Which DoD checks and fitness tests protect results?
- What evidence goes into Sprint Review?
- What belongs in Retrospective?

In Kanban, describe the work item "validate transaction option" with **started/finished**, WIP, completion criteria, and avoiding indefinite blocks. Distinguish completing a **research spike** from completing a **product Increment**.

### 19.10. Self-Assessment Rubric

| Criterion | Developing | Competent | Strong |
| --- | --- | --- | --- |
| **Classifying information** | Treats technical proposals as facts | Separates context, assumptions, decisions, evidence | States confidence, expiry, and decision-pivot triggers |
| **ADRs** | Records only "chose X" | Includes context, options, decision, consequences | Adds assumptions, evidence, triggers, supersession history |
| **Experiments** | Single demo treated as absolute proof | Defines hypotheses, conditions, test scope | Adds guardrails, inconclusive states, reproducibility, revalidation |
| **Fitness functions** | Vague "write more tests" | Proposes property-aligned checks | Wires into CI, ops, and clear check owners |
| **Safe transitions** | Overwrites history; big-bang cutover | Writes new ADRs and verified migrations | Addresses data rollback, observability, conditional legacy removal |
| **Agile alignment** | Architecture detached from user needs | Links Product Goal and Increments | Tracks flow, quality, outcomes, and evidence-based improvement |

## 20. Ready-to-Use Templates

### 20.1. Minimal ADR

~~~text
ADR ID and title:
Date:
Status: Proposed / Accepted / Superseded / ...
Decision owner and consulted roles:

Context / related Product Goal:
Decision to make:
Non-negotiable constraints:
Decision drivers:

Options considered:
A:
B:
C (if any):

Selected option and scope:
Rationale:
Positive consequences:
Costs, trade-offs, risks:

Key assumptions and IDs:
Current evidence (source, scope, date):
Checks needed and validation deadline:
Fitness functions / guardrails:
Review triggers:
Related issues / PRs / tests / migrations / ADRs:
If superseded, link new ADR:
~~~

### 20.2. Assumption Card

~~~text
Assumption ID:
Testable statement:
Related architectural decision:
What happens if assumption fails:
Current evidence:
Uncertainty and consequence level:
Observable conditions needed:
Test method:
Owner:
Deadline to know:
Results and limits:
Status: Unknown / Supporting / Contradicted / Revalidate:
Date, version, configuration:
Conditions triggering revalidation:
~~~

### 20.3. Technical Experiment Card

~~~text
Experiment ID:
Supported ADR/Assumption:
Question to answer:
Hypothesis:
Environment and versions:
Load/data/setup:
Reproduction steps:
Metrics and PASS criteria:
FAIL criteria:
INCONCLUSIVE criteria:
Guardrails and safe stop procedure:
Duration/timebox:
Logs, charts, results:
Limits and confounders:
Next decision:
Result reviewer/approver:
~~~

### 20.4. Fitness Function Card

~~~text
Fitness function name:
Architectural property protected:
Related ADR / risk:
Inputs and environment:
Check mechanism:
Threshold/failure condition:
Execution cadence:
Alert recipient:
Response when red:
Exception cases and approval criteria:
When thresholds or measures must be reviewed:
~~~

### 20.5. Decision Replacement & Migration Card

~~~text
Current ADR:
Evidence triggering review:
Proposed superseding ADR:
Code, data, and services affected:
Small incremental steps:
Regression / contract / security tests:
Migration and data verification plan:
Production monitoring / SLOs or guardrails:
Stop or rollback conditions:
Data rollback limitations:
Actual effective date:
Criteria to remove legacy path:
Accountable owner:
Links to PRs, tests, reports, and superseded ADR:
~~~

Templates are **practical suggestions**, not mandatory Scrum rituals or one universal ADR format. Match detail depth **proportionately to impact and change cost**. Small, easily reversible edits may need just a paragraph in code review.

## 21. Checklist: Recording Decisions and Validating Assumptions Before Scaling

**Context and Decisions:**

- [ ] Architectural decisions connect to specific Product Goals, needs, or risks.
- [ ] Facts, assumptions, hypotheses, decisions, and evidence are separated.
- [ ] ADRs include ID, title, status, context, and accountable owners.
- [ ] Real alternatives weighed and selection/rejection reasons are noted.
- [ ] Benefits, costs, unintended consequences, and limits are documented.
- [ ] No ADRs written for trivial edits lacking architectural impact.
- [ ] Pivots preserve history and link new superseding ADRs to old ones.

**Assumptions and Experiments:**

- [ ] High-consequence assumptions are explicitly tracked with owners.
- [ ] Every key assumption has an observable verification question.
- [ ] Checks match property types: correctness, concurrency, load, security, contract, or user outcome.
- [ ] Environments, datasets, versions, run counts, and conclusion limits are recorded.
- [ ] Spikes/experiments have timeboxes and stopping rules.
- [ ] PASS, FAIL, and INCONCLUSIVE states are clearly distinguished.
- [ ] Demos, mocked tests, or single green runs are never mistaken for production guarantees.
- [ ] Safety, data, and privacy risks are protected before testing or release.
- [ ] Revalidation triggers exist when load, configs, product, or vendors shift.

**Protecting Architecture and Change:**

- [ ] Key boundaries have fitness functions or repeatable checks.
- [ ] Suitable checks run inside CI or responsible operational cadences.
- [ ] Code/tests/issues/ADRs link cleanly for traceability.
- [ ] `Accepted` status is never confused with finished implementation/tests.
- [ ] Migrations proceed in steps with data validation and stop/rollback options.
- [ ] Legacy structures stay intact until clients and data migrate safely.
- [ ] Live post-change observations are saved alongside paper plans.
- [ ] Architectural consequences are evaluated alongside quality and user value.

**Agile Learning:**

- [ ] Product Backlog surfaces risk-reduction and validation tasks when needed.
- [ ] Scrum Teams or Kanban teams know which assumptions are blocked and when decisions lock.
- [ ] XP/TDD/refactoring/CI reduce change cost where applicable.
- [ ] Mechanisms exist to revisit architecture when new evidence contradicts old assumptions.
- [ ] ADR and test counts never replace measuring quality, flow, and outcomes.
- [ ] Teams pick **architecture good enough for current evidence**, neither chasing hype nor defending obsolete choices at all costs.

**Conclusion:** **Recording architectural decisions** prevents teams from forgetting **why** a structure exists. **Validating key assumptions** reveals **how far that choice holds**, under which conditions, and when it must evolve. Combining both with simple design, automated tests, incremental migrations, operational observability, and user feedback creates **responsible evolutionary design**: teams adapt structure to new understanding while preserving correctness, quality, and sustainable value delivery.
