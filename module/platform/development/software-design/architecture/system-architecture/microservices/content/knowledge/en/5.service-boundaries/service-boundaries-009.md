# Documenting and Managing Boundary Evolution Over Time

## 1. Service Boundaries Are Lifecycle Decisions

In Microservices architecture, a **service boundary** defines the business responsibilities, models, data, integration contracts, and operational ownership belonging to a service. Boundaries chosen at a point in time reflect current understanding of the business domain, pace of change, organizational structure, and non-functional requirements. Those factors change over time; therefore, initial boundaries should not be treated as immutable structures.

A service split that worked well at a few thousand orders per day can become awkward once installment payments, partner channels, multi-step refunds, or parallel release teams arrive. Conversely, two services once split for separate operations may become overly tiny and constantly change together when the product narrows.

**Managing boundary evolution** is an intentional process comprising:

1. **Documenting** existing boundaries, selection rationale, and design-time assumptions.
2. **Monitoring** real signals showing whether boundaries still fit or are obstructing change.
3. **Evaluating** options to keep, split, merge, transfer responsibility, or revise integration methods.
4. **Evolving safely** through compatible contracts, data ownership transitions, migration plans, and operational observability.
5. **Updating decisions and domain maps** so documentation accurately reflects the system post-change.

The goal is keeping business capabilities at **high cohesion** with **controlled low external coupling**, while ensuring the system can be released, tested, operated, and modified at a pace suited to the business.

### 1.1. Distinguish Boundary Layers

| Boundary Layer | Primary Question | Example |
| --- | --- | --- |
| Business | Which capabilities and rules belong to one responsibility? | Does shipping-fee calculation belong to Shipping or Checkout? |
| Domain model | Which terms, states, and invariants are consistent within a bounded context? | “Completed” in Order differs from “Settled” in Payment |
| Data | Who has write authority and certifies the source of truth? | Payment owns transaction outcomes; Order keeps only a projected status |
| Contract | Through which APIs/events do external parties interact? | Order sends stock-reservation requests to Inventory |
| Deployment | Which unit is built, released, scaled, and rolled back separately? | Refund has its own release pipeline |
| Organizational | Which team is accountable for decisions, quality, and incidents? | Payments team owns transactions and refunds |

These layers are related yet **do not always align one-to-one**. A bounded context can live inside a modular monolith module; a microservice can deploy several small models sharing one responsibility. Shifting a business boundary does not always require creating a new service. Before altering deployment topology, pinpoint **which boundary layer is actually causing the problem**.

### 1.2. Why Is a Change History Needed?

Looking only at a current diagram leaves newcomers unaware of why Payment owns a table, why Order emits an event, or why a translation layer sits between two contexts. When old assumptions are forgotten, teams can accidentally reintroduce reverse dependencies.

For example, an initial decision placed shipping-fee storage in Order because all fees were flat rates per region. Later, fees depend on parcel dimensions and per-carrier policies. Without recording the original assumption, new teams may keep adding rules inside Order simply because “that is how it was always done,” drifting business boundaries further off course.

Boundary history must explain **what decision was made, based on what evidence, the decision's limits, and what conditions trigger re-evaluation**.

## 2. Drivers of Boundary Evolution

Evolution usually starts from changes in the domain, organization, or operations—not merely a desire to modernize technology.

### 2.1. Business Capabilities Emerge or Diverge

An early commerce system had simple refund handling inside Payment. As the business expanded, Refunds gained:

- Partial refunds per order line, multi-stage approvals, and dispute workflows. **Refund** may now mature into a capability with its own lifecycle, policies, data, and owner.

The key signal is not endpoint count; it is that a **distinct set of rules, terminology, development cadence, and ownership** has become clear enough to warrant a boundary.

### 2.2. Previously Split Capabilities Start Changing Together

Pricing and Promotion may require joint code edits and deployments on every discount rule update. If their invariants and data always update in the same business transaction, ask whether they belong as two contexts, two modules in one deployable, or one consolidated capability.

Still, co-change frequency alone is inconclusive. Major initiatives create temporary waves; boundaries must be judged by **recurring change patterns and business structure**.

### 2.3. Changes in Scale, Latency, or Availability

A capability facing bursty load or vastly different latency needs may benefit from separate deployment and scaling. Conversely, tiny synchronous chains across many services can raise latency and failure points enough to revisit deployment boundaries.

Distinguish **resource bottlenecks** from **domain model flaws**. Query tuning, caching, queues, capacity, or communication contracts sometimes fix the issue without moving business responsibilities.

### 2.4. Team Ownership Changes

When the business forms a dedicated payments operations team, payment logic needs matching decision authority and release cadence. Yet never bake a transient org chart into permanent architecture. Consider long-term ownership sustainability, operational skills, and cross-team coordination paths.

### 2.5. Discovering Divergent Terms and Invariants

Initially “customer” may be a shared entity. When implementing invoicing, teams discover the “billed entity,” “ordering party,” and “product end-user” can be three distinct actors. Discovering new domain language alters models, sources of truth, and context boundaries.

### 2.6. Legacy Systems or Partner Integrations Shift

Switching logistics carriers, replacing an ERP, moving off a shared database, or changing integration protocols can require boundary adjustments. Never assume every external system maps to its own service. An **Anti-Corruption Layer** is often enough to shield the core domain from external changes.

## 3. Detecting Signals to Re-Examine Boundaries

To avoid intuition-driven refactoring, track signals alongside **evidence, recurrence, impact, and root-cause hypotheses**.

| Observed Signal | Investigation Question | Likely Action to Consider |
| --- | --- | --- |
| One feature repeatedly edits multiple services together | Do changes stem from the same domain rule? | Over-fragmented business boundary or overly tight contract |
| Multiple releases forced to deploy together | Caused by breaking APIs, shared libraries, or cross-service transactions? | Missing compatibility or unseparated ownership |
| Another service writes internal tables directly | Who truly protects invariants and source of truth? | Data boundary leakage |
| Small changes require multi-team approval | Mandated by policy or blurry ownership? | Unclear responsibility boundaries |
| One service holds distinct sets of domain rules | Do rule/term groups evolve independently? | Candidate for context or module extraction |
| Multiple services offer only CRUD on one model | Split by technical layer instead of capability? | Candidate for consolidation |
| Minor incident breaks unrelated capabilities | Are there call chains, retries, timeouts, or shared resources? | Reduce operational coupling; splitting not necessarily required |
| Same term carries conflicting meanings | Do teams apply identical rules and states? | Distinct bounded contexts needing clarification |
| New policies and lifecycles emerge | Do new rules belong to an existing capability or a new subdomain? | Consider shifting or extracting responsibility |

One signal can have multiple causes. Two services deploying together may reflect a planned coordinated campaign rather than flawed boundaries. Therefore, inspect **actual event chains, change history, dependencies, and business decisions**.

### 3.1. Evidence to Gather

- **Change history:** pull requests, tickets, commits, and releases traveling together.
- **Dependency graph:** synchronous calls, message flows, shared packages, database accesses, and batch jobs.
- **Data ownership:** which service creates/writes/edits each entity; which services only read projections or sync copies.
- **Incident evidence:** cascading failures, recovery times, manual interventions, and bottlenecks.
- **Domain examples:** success, failure, cancellation, reversal, delayed processing, reconciliation, and exception cases.
- **Stakeholder feedback:** whether business and operational owners can clearly explain current boundaries.
- **Release coordination:** how many changes require multi-team scheduling, and why.
- **Quality attributes:** latency, throughput, availability, transaction requirements, and deployment complexity.

Never rely on single thresholds like “split above 10 endpoints” or “split over 5,000 lines.” Those metrics do not reflect cohesion, autonomy, or domain knowledge.

## 4. Documenting the Baseline of Existing Boundaries

Before shifting boundaries, establish a **baseline** so you know exactly what is moving. A baseline need not be a massive document; it must be clear enough to trace business obligations and ownership.

### 4.1. Service Boundary Register

Each candidate or active boundary can maintain a record:

| Field | Meaning |
| --- | --- |
| Boundary ID | Stable identifier for the boundary, e.g., `BC-PAYMENT`; independent of repository names |
| Name and description | Business capability, outcomes, and scope of responsibility |
| Bounded context / subdomain | Applied domain model and key terminology |
| Owner | Accountable team, business-rule approver, and incident contact |
| In-scope | Decisions, use cases, and data inside the boundary |
| Out-of-scope | Easily confused responsibilities belonging elsewhere |
| Source of truth | Aggregates, tables, events, or data models owned by the context |
| Published contracts | APIs, commands, events, schemas, and compatibility commitments |
| Consumers / dependencies | Who relies on contracts and quality limits |
| Deployment | Release unit, pipelines, environments, and recovery methods |
| Decision history | Linked ADRs, open issues, and superseding decisions |
| Lifecycle | Proposed, Active, Transitioning, Deprecated, or Retired |
| Last review / next trigger | Most recent review date and re-evaluation triggers |

Short example:

~~~yaml
boundaryId: BC-PAYMENT
name: Payment
status: Active
businessCapability: Process payment transactions
ownerTeam: Payments
sourceOfTruth:
  - payment_attempt
  - transaction
publishedContracts:
  - POST /payments
  - PaymentCaptured.v1
dependencies:
  - PaymentProvider
relatedBoundaries:
  - BC-ORDER
  - BC-REFUND
decisionRecords:
  - ADR-012
lastReviewed: 2026-11-11
reviewTriggers:
  - Changes to collection and refund rules
  - Frequent changes forcing simultaneous releases with Order
~~~

The YAML snippet is only an **illustrative example of record contents**, not a prescription for exact field names or file formats. Use a format easy to maintain with your project's existing tooling.

### 4.2. Versioned Context Map

A **context map** depicts bounded contexts and their relationships: who supplies contracts, who consumes, where domain language must be translated, where data are replicated, and coupling levels. Good maps carry versions or effective dates.

Example:

~~~text
Before:
[Order Context]
   | calls /payments
   v
[Payment Context: Charge + Refund]
   | provider API
   v
[Payment Provider]

After:
[Order Context] ------> [Payment Context: Charge]
      |                       |
      | refund request        | transaction details
      v                       v
[Refund Context] <------------+
      |
      v
[Payment Provider]
~~~

A map merely depicts interactions; annotate contracts and actual ownership. When models change, preserve **before, target, and after** snapshots to explain the evolutionary path.

### 4.3. Difference Between Current State and Target State

A boundary transition can span many weeks. Do not edit current-state diagrams to look like the target on day one of a decision. Maintain three views:

- **Current:** what actually runs in production and where live data currently reside.
- **Target:** the accepted boundary once transition finishes.
- **Transition:** compatibility layers, bridges, synced data, and temporary traffic routes.

This prevents operators from mistaking a planned service on a diagram for one already holding authoritative ownership.

## 5. Recording Decisions with ADRs and Change Histories

An **Architecture Decision Record (ADR)** is a concise record explaining an architectural decision in context. For boundary evolution, an ADR should connect **problem → evidence → options → decision → review triggers → execution plan**.

### 5.1. ADR Template for Boundary Changes

~~~markdown
# ADR-027: Move Refund Rules to Refund Context

Status: Accepted
Decision date: YYYY-MM-DD
Owners: Payments Team, Order Team
Related boundaries: BC-PAYMENT, BC-ORDER, BC-REFUND
Supersedes: ADR-012 (refund responsibility allocation)

## Context
- Business outcomes to achieve
- New business rules
- Current behavior/dependencies and evidence
- Transaction, security, and operational constraints

## Problem
- Which changes are currently blocked?
- Which invariants are fragmented?

## Options
1. Keep as-is; improve contracts and internal modules
2. Extract Refund as a separate context in the same deployable
3. Extract Refund as an independently deployed service

## Decision
- Chosen option ...
- Responsibilities, data, and contracts under the new boundary
- Rationale and accepted trade-offs

## Transition Plan
- Expand contracts and schemas
- Migrate read/write ownership
- Shift traffic, monitor, handle rollbacks
- Deprecation schedule and retirement conditions for old paths

## Review Triggers
- Metrics / business triggers / risk thresholds
- Who decides at review time

## Completion Evidence
- Contract tests
- Data reconciliation
- Release history and observability
- Owner sign-off on handoff
~~~

You can use Markdown in repositories, an ADR management system, or versioned wikis; what matters is that ADRs are **searchable, linkable, and readable**.

### 5.2. Decision Lifecycle

| Status | Meaning |
| --- | --- |
| Proposed | Under exploration, not yet an adopted decision |
| Accepted | Agreed approach within the defined scope |
| Implementing | In transition; both old and new contracts may coexist |
| Implemented | Ownership and production behavior match the accepted target |
| Superseded | Replaced by a newer decision; maintain bidirectional links |
| Rejected | Option declined, with recorded rationale |
| Retired | Historical record only |

Never delete old ADRs when designs evolve. Mark them **Superseded** and link to the successor ADR. Preserving history explains why legacy contracts or migration artifacts exist.

### 5.3. Which Decisions Warrant an ADR?

Write an ADR when a change significantly impacts one or more of:

- Business ownership or data source of truth.
- Bounded contexts, context map relationships, or cross-domain communication.
- Independent deployability or multi-team coordination level.
- Public contracts, consistency mechanisms, compatibility, and deprecation windows.
- Risky or hard-to-reverse migration approaches.

Skip ADRs for renaming variables, moving classes within the same module without altering responsibilities, or minor tweaks leaving architectural decisions intact.

## 6. Process for Reviewing Boundaries Over Time

Teams can schedule reviews aligned with major product shifts or architectural improvement cycles. Pair them with **event-driven triggers** so risks are addressed without waiting for periodic meetings.

### 6.1. Triggers to Open a Boundary Review

- Launching a new business capability or policy shift spanning multiple contexts.
- Consecutive sprints witnessing services forced to deploy together.
- Data written by multiple services with no clear source of truth.
- Major incidents driven by cross-boundary dependencies, distributed transactions, or API compatibility.
- Formation, dissolution, or ownership transfer of a dedicated team.
- A context exhibiting markedly different operational or scaling demands.
- Upcoming database replacements, partner swaps, or legacy system retirements.

Tie triggers to an **assigned reviewer and decision deadline**. Avoid turning every minor tweak into a system-wide redesign.

### 6.2. Review Session Steps

**Step 1 — State the problem.** Write one measurable sentence—for example: “Over the past three months, most refund policy changes touched Payment and Order simultaneously; clarify why there is no single source of truth for refund requests.”

**Step 2 — Gather evidence.** Collect concrete cases, diffs, call graphs, incident data, and domain expert input.

**Step 3 — Isolate root causes.** Is a policy in the wrong context, is a contract incompatible, is a shared library at fault, are tests missing, or is an approval gate slowing things down?

**Step 4 — Propose options.** Always evaluate keeping and improving internals first; then compare splitting, merging, or transferring responsibility where evidence supports it.

**Step 5 — Weigh trade-offs.** Evaluate domain coherence, data integrity, team impact, operational overhead, coordination needs, latency, and reversibility.

**Step 6 — Record the decision.** Define target boundaries, owners, new contracts, migration order, and success criteria.

**Step 7 — Transition incrementally.** Execute compatibility phases, tests, and observability rather than switching everything at once unless forced.

**Step 8 — Wrap up.** Once stabilized, update the boundary register, context map, ADRs, and runbooks; verify whether the original problem was resolved.

## 7. Comparing Boundary Evolution Options

Not every signal leads to extracting a service. Place alternatives side by side.

| Option | When Suitable | Things to Consider |
| --- | --- | --- |
| Keep as-is and clarify modules | Issue lies in code structure, naming, ownership, or APIs | Can fix structure inside the same deployable first |
| Change integration contracts | Business boundaries are good yet consumers couple tightly | API versions, event schemas, consumer migrations |
| Transfer one capability | A capability truly belongs in another context | Move rules, data, owners, and failure flows |
| Split bounded contexts | Two vocabularies and invariants diverge | Context maps, contracts, data ownership |
| Split deployments | Independent releases, scaling, or operational isolation needed | CI/CD, observability, security, latency, distributed data |
| Merge services | Two services are overly granular and always change together | Migrate consumers, data, API routes, ownership |
| Introduce Anti-Corruption Layer | External model pollutes internal domain model | Translation overhead and adapter maintenance |
| Replace sync with async communication | Need to decouple timing and tolerate lag | Idempotency, eventual consistency, observability, compensation |

### 7.1. Splitting One Service into Two Responsibilities

Split when there are **distinct domain models, data, and accountable owners**, alongside cadence or operational benefits. Splitting just to trim line counts is insufficient.

For example, Payment currently handles **Charge** and **Refund**. Once Refund develops distinct approval workflows, fraud policies, and reconciliation schedules, a Refund Context can emerge. Initially this may be two cleanly interfaced modules in the same application, extracting to a separate deployable once ownership and contracts stabilize.

### 7.2. Merging Two Services

If Pricing and Promotion repeatedly update the same invariant, lack independent business meaning, and incur chatty network calls, merging can lower cost. Plan for legacy endpoints, external clients, event subscribers, data stores, and release history.

Merging **does not mean collapsing every model into one giant entity**. Internal modules can preserve clean boundaries while unifying deployment and ownership where appropriate.

### 7.3. Shifting a Capability Between Contexts

Sometimes you only need to shift fee calculation from Order to Shipping, or coupon eligibility rules from Checkout to Promotion. Define:

1. Which rules move and which invariants must be protected?
2. Which source-of-truth data move alongside?
3. Who owns APIs, commands, and events afterward?
4. Which consumers can keep using legacy contracts during transition?
5. Who orchestrates cross-domain flows and handles in-flight work?
6. When are legacy write rights and old code officially retired?

Service names may stay identical while boundary semantics shift. Record an ADR and update catalogs even when no new repository is created.

## 8. Safe Execution Model for Boundary Changes

Changing a boundary is **shifting behavior and ownership**, not merely moving files or copying a table. Manage it through gated phases with explicit exit criteria.

### Phase 0 — Bound the Scope of Change

- Lock business scope, data, APIs/events, and affected workflows.
- Pinpoint **invariants** to preserve, such as never refunding beyond collected amounts.
- List consumers, scheduled jobs, reporting, batch imports, and external integrations.
- Assign before/after owners, cutover decision makers, and incident responders.
- Capture baseline metrics, data states, and dependency graphs.
- Record target ADRs and rollback or roll-forward plans.

**Exit gate:** every migrating responsibility has a target owner and verification plan; zero ambiguity remains on sources of truth.

### Phase 1 — Establish the New Logical Boundary

Before routing traffic to a new service, separate internal modules, adapters, or new interfaces. Keep user-observable behavior stable. Write contract tests between old and new contexts.

For example, in Java, instead of Order calling Payment's repository directly, Order depends on a business port:

~~~java
public interface PaymentStatusPort {
    PaymentStatus currentStatus(String orderId);
}
~~~

Initially the adapter reads from the legacy system. Once Payment Context establishes its dedicated contract, swap in an API client or event consumer adapter. This illustrates **routing dependencies through contracts**, without mandating this exact interface shape for every project.

### Phase 2 — Expand Contracts and Data Models

Publish new APIs/events in a **backward-compatible** manner. Add target fields/structures without dropping old ones; follow expand–migrate–contract for breaking changes.

For data, create target schemas/partitions or stores; define copying, incremental change capture during migration, and consistency checks. Avoid “move tables and swap all endpoints in one deploy” when continuous availability is required.

### Phase 3 — Shift Reads Incrementally

Update consumers to read from new contracts. Run **shadow reads** or bounded comparisons to detect discrepancies, ensuring shadow paths never trigger real business side effects. Monitor latency, error rates, value mismatches, and access controls.

If the target lacks full history, establish rules for legacy records: backfills, archive queries, or temporary compatibility layers.

### Phase 4 — Transfer Data Write Authority

Often the most critical phase: **each business fact must have one clear write owner at any point in time**. Define the cutover moment and prevent concurrent requests from creating conflicting records.

Combinable techniques include:

- **Single writer:** official writes go through exactly one owner; others call contracts.
- **Outbox pattern:** write local state and event record in one DB transaction; publish events asynchronously afterward.
- **Change Data Capture (CDC):** stream changes from the source during transition, with ordering and error handling.
- **Idempotency:** retried commands or messages never duplicate business effects.
- **Reconciliation:** compare states and totals between old and new sources by key, timestamp, and validity rules.

If temporary **dual writes** are used, document why, how divergence is repaired, and which source is authoritative. Two independent writes to two databases do not form an atomic transaction; never assume “sending both and getting two successes” is safe.

### Phase 5 — Shift Traffic and Verify

Move a controlled slice of requests/consumers to new contracts (where business permits), expanding gradually while metrics stay within thresholds. Watch errors, p95/p99 latency, retries, backlogs, data drift, records needing compensation, and final business outcomes.

Assign a **cutover owner** with explicit decision rules: halt rollout, roll back read paths, or roll forward once past the point of safe return.

### Phase 6 — Contract Legacy Paths

Only after consumers have migrated and data are reconciled, remove legacy endpoints, events, tables, and privileges. Publish deprecation schedules, track usage, and verify no background jobs/consumers still depend on them.

**Completion criteria:** no competing sources of truth remain, no consumers rely on retired contracts, target owners hold operational accountability, and current-state diagrams are updated.

## 9. Managing Contracts While Boundaries Change

Services can deploy independently only when contracts allow old and new versions to coexist long enough across transition.

### 9.1. Synchronous APIs

Suppose Order previously read refund status directly from Payment. Once Refund Context exists, expose a business-meaningful API rather than letting Order query a `refund` table:

~~~http
GET /refunds/RF-1001

HTTP/1.1 200 OK
Content-Type: application/json

{
  "refundId": "RF-1001",
  "orderId": "ORD-1001",
  "status": "PENDING_APPROVAL",
  "requestedAmount": 150000,
  "currency": "VND"
}
~~~

During transition, an adapter inside Payment can keep serving legacy endpoints from data published by Refund, provided flows stay clean and avoid call loops. Once old consumers migrate, deprecate the adapter endpoint on schedule.

Changing the meaning of **status** from “request submitted” to “refund settled” is a semantic breaking change, even with identical string types and JSON schemas. Contract governance must control **semantics** alongside structure.

### 9.2. Asynchronous Event Contracts

Events must express facts that occurred, properly structured and versioned. Example:

~~~json
{
  "eventId": "evt-rf-1001-2",
  "eventType": "RefundApproved",
  "schemaVersion": 2,
  "occurredAt": "2026-11-11T08:30:00Z",
  "refundId": "RF-1001",
  "orderId": "ORD-1001",
  "approvedAmount": 150000,
  "currency": "VND"
}
~~~

Event versioning choices depend on consumer capabilities and contract rules. Schemas can evolve compatibly by adding optional fields; removing/redefining fields or restructuring payloads in ways that break old consumers generally requires a new version or transition window.

Every consumer must specify handling for:

- Late, duplicate, or out-of-order messages.
- Legacy-version events still sitting in queues.
- Replayed events used to rebuild projections.
- New schemas containing unknown fields.
- Business invariants checked across distributed states.

Avoid using events as backdoors into internal schemas. Events publish facts necessary for inter-context interaction; never automatically broadcast whole internal entities or tables to every consumer.

### 9.3. Consumer-Driven Contract Tests

When boundary changes affect multiple consumers, contract tests prove the new producer still honors essential expectations of known consumers. Producers must expose testable behavior: response/error codes, field semantics, event shapes, and retry conditions.

Tests do not replace business alignment. Even if schema allows `status = APPROVED`, if Order interprets it as money already transferred, a syntactically valid contract still fails semantically.

## 10. Migrating Data and Transferring Sources of Truth

Moving data ownership is typically harder than moving code. Address history, active queries, concurrency, cross-domain foreign keys, reference data, and transitional sources of truth.

### 10.1. Mapping Data

| Data | Before Owner | After Owner | Transfer Method | Verification |
| --- | --- | --- | --- | --- |
| Refund request | Payment | Refund | Backfill + incremental changes | Reconcile request counts by status |
| Refund approval | Payment | Refund | Move rules and decision history | Compare policy outcomes on real cases |
| Payment transaction | Payment | Payment | Unchanged | Refund references `transactionId` only |
| Order status | Order | Order | Unchanged | Order receives refund outcomes via contract |
| UI refund projection | Order/Payment | Appropriate read context | Subscribe to events or call API | Displayed within committed lag SLA |

This table clarifies what **moves**, what **stays in the old context**, and what is merely a **read replica**.

### 10.2. Choosing Data Strategies by Business Profile

**Snapshot + backfill:** fits when a point-in-time snapshot can copy historical data; requires capturing changes occurring during backfill.

**Snapshot + CDC/event replay:** fits when data receive continuous writes; requires managing change ordering, identity keys, duplicates, and replay start points.

**Lazy migration:** migrates records on access; lowers upfront migration cost yet complicates reads and prolongs legacy retention.

**Segmented migration:** e.g., by merchant, region, or refund type; fits when segments are independent enough to compare outcomes and steer traffic.

No single strategy fits every case. Decide based on write throughput, downtime constraints, consistency needs, history depth, and recoverability.

### 10.3. Managing IDs and Cross-Domain Links

Ownership transfers must not break identifiers referenced by other contexts. Preserve **stable business IDs** and maintain old/new ID mappings if needed. Never force consumers to know target internal keys or query target databases directly for lookups.

For example, Refund carries `refundId` and references `paymentId` and `orderId` via published IDs. Source verification, access permissions, and transaction status must be defined through contracts.

### 10.4. Data Reconciliation

Migration verification must check more than row counts:

- Count records grouped by business type and status.
- Compare monetary totals grouped by currency, never summing mixed currencies.
- Check missing, duplicate, and orphaned identifiers.
- Verify validity of state transitions.
- Verify records starting precisely from cutover time plus late arrivals.
- Test idempotency when backfills/replays rerun.

For financial data, avoid naive checks like “matching row counts” when an amount or status could silently drift. Reconciliation rules must be signed off by domain experts.

## 11. Preserving Invariants and Cross-Boundary Transactions

New boundaries change where local ACID transactions apply. A rule previously enforced inside one transaction may become an API or message workflow.

### 11.1. Pinpointing Local and Cross-Domain Invariants

Examples:

- **Payment invariant:** never collect the same payment attempt twice for one idempotency request.
- **Refund invariant:** total successful refunds must not exceed refundable amounts on collected transactions.
- **Order invariant:** order cancellation/closure states must reflect shipping, refund, and entitlement policies.

When Refund separates from Payment, do not casually let both edit refunded amounts. Designate **who guards the quota and makes final decisions**, or establish a sufficiently strict coordination protocol. If an invariant truly requires atomic single-transaction enforcement and coordination costs are prohibitive, that is serious grounds to keep shared data boundaries.

### 11.2. Eventual Consistency and Intermediate States

A Refund workflow may traverse:

~~~text
RefundRequested
      |
      v
PENDING_APPROVAL
      |
      +--> REJECTED
      |
      v
APPROVED
      |
      v
SUBMITTED_TO_PROVIDER
      |
      +--> FAILED / NEEDS_RECONCILIATION
      |
      v
SETTLED
~~~

States are illustrative; transition criteria belong to business rules. While Order receives updates with lag, the UI can display “refund in progress” instead of claiming funds already arrived. Brief state differences are not automatically errors, yet require **acceptable lag bounds, processing deadlines, and stuck-workflow detection**.

### 11.3. Sagas and Compensating Actions

When a workflow spans services without a shared distributed transaction, use a **Saga** of forward steps and compensating actions. Compensation is an independent business action: external effects cannot always be cleanly undone.

For example, if a refund succeeded at the payment provider yet Order missed the event, never “roll back” money by deleting rows. Continue syncing, reconciling, and bringing contexts into consistent, evidenced alignment.

### 11.4. Preventing Duplicate Processing

Messages, HTTP retries, and recovery jobs can execute multiple times. Use idempotency keys, version checks, and valid state-transition guards to prevent duplicate business execution. Relying solely on “the broker delivers exactly once” is insufficient when retries or mid-step failures occur.

## 12. Detailed Example: Evolving Payment and Refund

### 12.1. Current State and Signals

An e-commerce platform has Payment Service handling both charges and refunds. Order Service reads refund status through Payment's legacy API.

Initially, refunding was a simple operation. After business expansion, Refund gained:

- Partial refunds per order line item.
- Approval thresholds based on amount and reason.
- Multiple partial refunds under an aggregate cap.
- Distinction between approved requests and funds actually settled.
- Reconciliation across multiple payment providers.
- Reminder jobs and manual-review transaction queues.

Two development teams continually coordinate edits to the same rule set; Payment Service holds both charge states and refund approval workflows, blurring ownership. This justifies **evaluating a candidate Refund Context**, not yet forcing a separate deployable.

### 12.2. Proposed Before and After Boundaries

**Before:**

~~~text
Order Context
    |
    | refund status, payment status
    v
Payment Context
    | charge, refund request, refund approval
    | payment DB + refund tables
    v
Payment Provider
~~~

**Target:**

~~~text
Order Context -----> Refund Context
      |               | refund request, approval,
      |               | refund lifecycle / audit
      |               |
      v               v
Payment Context <-----+
      | charge/payment records
      v
Payment Provider
~~~

Arrows represent inter-context contracts, not necessarily synchronous HTTP calls. Workflows must specify who orchestrates, who receives final outcomes, and who handles exceptions.

**Payment Context** retains ownership of charge transactions and payment-provider evidence. **Refund Context** owns refund requests, approvals, eligibility rules, and refund lifecycles. Order owns its order states and keeps projections where needed. Actual payout execution must be agreed in contract; Payment can execute commands from Refund if Payment manages provider integrations.

### 12.3. Illustrative ADR

~~~markdown
# ADR-027: Create Separate Refund Context

Status: Accepted

Context:
- Refund has its own approval and reconciliation workflows
- Refund changes frequently touch Payment and Order
- No single owner exists for refund eligibility

Decision:
- Refund Context owns refund requests, approvals, and lifecycle
- Payment Context owns payment transactions and provider integration
- Refund requests execution via Payment's published contract
- Order receives refund statuses via published events/APIs
- Initially, Refund can live as a separate module in the same
  deployable; split deployment once contracts/on-call stabilize

Consequences:
- Fewer refund rule edits inside Payment
- Increased need for contracts, consistency, and reconciliation
- Must migrate legacy refund data and old consumers

Review triggers:
- Release coordination level between Payment and Refund
- Failures from distributed workflows and reconciliation times
- Independent Refund scaling and operational demands
~~~

Names and contents illustrate documentation format only. Never use an ADR as a substitute for clarifying invariants or data sources.

### 12.4. Phased Transition Plan

**Wave A — Clarify the domain.** Payment, Order, Refund teams, and business stakeholders agree on terms: Request, Approval, Submission, Settlement, Failed, Cancelled. They define refund caps, deduplication rules, and final evidence sources.

**Wave B — Build Refund module/contracts.** Separate approval rules from provider integration. Publish refund interfaces and contract tests while legacy paths stay running.

**Wave C — Build target store and migrate history.** Create Refund storage with stable IDs, backfill history, capture mid-flight updates, and reconcile by `transaction`/`paymentId`.

**Wave D — Migrate read consumers.** Order and customer-support tools gradually adopt new contracts. Measure state drift against the legacy system, keeping temporary adapters where needed.

**Wave E — Transfer write authority.** Refund becomes sole decider and writer for refund requests/approvals. Payment executes payout commands per contract and records transaction evidence. Clarify webhook/retry ownership.

**Wave F — Cutover and observe.** Roll out to bounded traffic, measuring valid refund rates, duplicates, items needing reconciliation, and end-to-end latency. Expand once metrics meet thresholds.

**Wave G — Clean up.** Retire legacy endpoints and write paths once no consumers depend on them; update docs and ownership.

### 12.5. Evolution Verification Criteria

- **Business:** Refund policies adjust inside Refund Context; caps and states have a clear source of truth.
- **Technical:** new contracts have tests, legacy consumers stay protected during transition; zero cross-DB writes.
- **Data:** amounts and reconciliation states match business rules; discrepancies are resolved or assigned to an owner.
- **Operations:** Refund dashboards, alerts, and on-call responders are clear; step-level failure tracing works.
- **Organization:** Refund team modifies rules independently without mandatory Order/Payment deployments for compatible changes.

If independent deployment goals are missed while complexity rises sharply, revert to modules inside one deployable or revise integration design. Boundary decisions must be validated by real results.

## 13. Rollback, Roll-Forward, and Points of No Simple Rollback

When shifting boundaries, “rolling back code” does not automatically restore data and business outcomes to prior states.

### 13.1. Types of Recovery

- **Routing rollback:** direct traffic back to old adapters/endpoints; usually feasible before write authority moves or while contracts stay compatible.
- **Code rollback:** redeploy old software; safe only while schemas and data remain backward-compatible.
- **Data recovery:** restore or resync data from the source of truth; requires controlling changes created meanwhile.
- **Business compensation:** execute compensating business actions when external effects already occurred, such as handling an executed charge or refund.

Never assume a DB snapshot restore can erase financial events after interacting with external systems.

### 13.2. Defining Cutover Checkpoints

Before each step, specify:

1. **Starting point:** state of contracts, schemas, owners, and traffic at launch.
2. **Go criteria:** contract tests passing, data backfilled, compatible reads ready, monitoring live.
3. **Stop triggers:** error rates, data drift, backlogs, latency, or customer impact exceeding limits.
4. **Reversal path:** which actions can safely reverse, and which require roll-forward or reconciliation.
5. **Decision makers:** business owner, engineering owner, and incident lead.
6. **Completion evidence:** archived cutover log, timestamps, test runs, and live metrics.

A **point of no simple rollback** appears once the new context becomes the sole writer and generates transactions the legacy system cannot understand. Beyond that point, the primary strategy is fixing forward safely; document this clearly in advance.

## 14. Measuring Boundary Fit After Change

Successful evolution solves the original problem without introducing disproportionate overhead. Monitor business, software change, and operational dimensions.

### 14.1. Metric Categories

| Category | Example Metrics | What to Interpret |
| --- | --- | --- |
| Change velocity | Lead time, coordination steps, review wait time | Is the boundary slowing down business changes? |
| Deployment | Deployment frequency, lockstep release count | Can a capability release at its own cadence? |
| Quality | Change failure rate, contract bugs, migration errors | Did splitting raise release risk? |
| Availability | SLOs, recovery time, failure propagation | How do faults cross boundaries? |
| Data | Projection drift, replay backlog, reconciliation lag | Are owned data and replicas healthy? |
| Dependencies | Direct DB accesses, call chains, shared domain packages | Did tight coupling shrink or just change shape? |
| Organization | Unclear owners, team handoffs, approval steps | Is accountability clear and actionable? |
| Business value | Accurate refund rate, request processing time | Did the change improve business outcomes? |

Metrics like lead time and deployment frequency must be read by **trends and context**, not used to rank teams or claim microservices inherently beat modular monoliths.

### 14.2. Deciding to Keep or Adjust Further

Evaluate **before and after change** over enough time to cover real release cycles and incidents. If a new boundary multiplies messages, retry paths, and tracing difficulty without giving teams independent change, revisit scope, contracts, or deployment choices.

Signs of improvement:

- Refund features change within one clear context.
- Consumers rely on published contracts without knowing internal schemas.
- Compatible API updates release on their own cadence.
- Step failures have clear owners and defined recovery paths.
- Newcomers reading context maps, ADRs, and glossaries understand why boundaries exist.

## 15. Governing Ownership During Boundary Transitions

Service boundaries tie to people. Creating repositories or shifting routes without handing over ownership breeds “orphaned services.”

### 15.1. Responsibility Handover

Each transition must confirm:

- **Business owner:** who approves rules, exceptions, and business outcomes.
- **Engineering owner:** who owns design, tests, security, and code changes.
- **Data owner:** who manages schemas, migrations, retention, and access privileges.
- **Contract owner:** who publishes versions, deprecations, compatibility, and consumer notices.
- **Operational owner:** who receives alerts, holds dashboard access, and resolves incidents.
- **Cutover coordinator:** who calls go/no-go, keeps logs, and coordinates transition timing.

Multiple roles can belong to one team, yet every role must map to an explicitly accountable person or team.

### 15.2. Avoiding Governance Bottlenecks

Having ADRs does not mean every endpoint needs a heavy architecture board. Agree on shared principles and let teams decide freely inside their own boundaries, escalating only when changing external contracts or another party's data.

Organizations can hold lightweight **boundary reviews** before major shifts: producer/consumer reps, domain experts, and platform/security where relevant. Output should be clear decisions, timelines, and trackers—not a bureaucratic gate delaying minor edits.

### 15.3. Artifacts to Update After Every Change

| Artifact / Document | What to Update |
| --- | --- |
| Boundary register | Scope, owner, lifecycle status, newly owned data |
| Context map | Relationships between contexts and live contracts |
| ADR | New decision, superseded links, and outcomes |
| API/event docs | Schemas, examples, errors, versions, support windows |
| Data catalog | Sources of truth, projections, sync flows |
| Ownership/on-call | Release contacts, incident responders, runbooks |
| Architecture diagrams | Current, target, and transition views at accurate dates |
| Migration logs | Cutovers, backfill status, data reconciliation, legacy paths to remove |

Update documentation **as changes take effect**, preventing “target” maps from being mistaken for live reality.

## 16. Common Mistakes During Boundary Evolution

### 16.1. Splitting a Service Solely Due to High Class Count

A large service may hold closely coupled rules needing one consistent transaction. Splitting purely by size can turn internal calls into hard-to-control network chains.

**Remedy:** improve modules and dependencies within the same deployable first; extract boundaries only with domain, ownership, or separate deployment evidence.

### 16.2. Changing Diagrams Without Changing Data Ownership

If a new Refund Service exists while Payment and Order still write to the `refund` table, inconsistency persists or worsens.

**Remedy:** enforce single writers, sources of truth, access permissions, and authority-transfer criteria; retire cross-context direct DB access on schedule.

### 16.3. “Big Bang” Migration

Changing schemas, events, APIs, and deploying every consumer at once widens blast radius. One consumer unable to upgrade in time stalls the whole system.

**Remedy:** use expand–migrate–contract, compatible adapters, deprecation windows, and observable checkpoints.

### 16.4. Prolonged Dual Sources of Truth

When multiple contexts assume write authority over the same data, record drift can stay hidden until an incident erupts.

**Remedy:** unify authority, bound transition periods, enforce reconciliation, and delete temporary write paths immediately after cutover.

### 16.5. Treating Renaming as Solving Domain Boundaries

Renaming Payment to Billing or moving packages never fixes a rule living in the wrong context. Language, policies, data, contracts, and ownership must genuinely relocate.

### 16.6. Failing to Track Legacy Consumers

A service may declare migration done while a month-end batch report or partner still calls the old contract.

**Remedy:** maintain consumer inventories, usage metrics, deprecation notices, contract tests, and retirement gates.

### 16.7. Checking Only Happy-Path Data

Normal outcomes may match while timeouts, duplicate callbacks, cancellations, partial refunds, or retries diverge severely.

**Remedy:** test against business invariants and failure branches; track reconcilable records throughout transition.

### 16.8. Deleting Old Decisions

Dropping ADRs and historical context causes newcomers to repeat previously failed choices.

**Remedy:** mark records Superseded/Retired and link successors; never erase history.

### 16.9. Turning Boundary Evolution into a Never-Ending Project

If every change piles on adapters and bridges with no sunset dates, operational overhead and confusion steadily mount.

**Remedy:** every transitional layer needs an owner, exit criteria, consumer-zero signals, and scheduled cleanup.

## 17. Practical Checklist for a Boundary Change

Before deciding:

- Described the **business problem** and evidence from real changes/incidents?
- Distinguished domain boundary issues from contract, code, or operational issues?
- Listed options to keep, split, merge, or transfer responsibility?
- Identified bounded contexts, language, invariants, and before/after owners?
- Identified sources of truth, read/write paths, and consumers?
- Recorded an ADR, context, trade-offs, and review triggers?

During transition:

- Designed compatible contracts and producer/consumer tests?
- Prepared data strategy, idempotency, backfills, CDC/replays, and reconciliation?
- Assigned cutover deciders, stop triggers, and safe rollback/roll-forward plans?
- Accounted for failure branches, batch jobs, late events, and access rights?
- Prepared dashboards, tracing, alerts, and runbooks?
- Set time limits on transitional adapters and legacy write paths?

After completion:

- Verified live write authority sits with the target owner?
- Removed obsolete forced dependencies and direct access privileges?
- Confirmed zero consumers remain on retired contracts?
- Reconciled data and resolved leftover discrepancies?
- Updated context maps, ADRs, boundary register, owners, and operational docs?
- Evaluated outcomes against the original problem and baseline metrics?

The checklist is a memory and coordination aid; evidence rigor scales with change risk and impact.

## 18. Practice Exercise: Evolving Cart and Promotion Boundaries

An e-commerce company runs two services:

- **Cart Service:** manages shopping carts, computes totals, and stores coupon codes.
- **Promotion Service:** stores campaign lists, eligibility conditions, and discount values.

Every new promotion campaign forces both teams to edit code because Cart embeds custom discount math. Both teams use the term “discounted price,” yet Cart and Promotion calculate it differently when coupons and vouchers stack. Operations faces total-amount mismatches and unclear ownership.

### Task A — Establish Current State

Draw the context map and list sources of truth and APIs/events between the two services. Separate data Cart truly owns from discount rules Promotion can own.

### Task B — Gather Signals

Select at least three pieces of evidence: co-change history, monetary discrepancies, shared library dependencies, or forced lockstep releases. Explain why each piece does or does not conclusively prove flawed boundaries.

### Task C — Compare Options

Compare:

1. Keep two services, move all discount algorithms to Promotion, and have Cart consume results.
2. Consolidate pricing and promotion logic into one suitable bounded context or deployable.
3. Extract pricing into a Pricing Context, keep Promotion managing campaigns, and define explicit contracts.

Evaluate against calculation invariants, dependencies, data, release cadence, and operational impact. Do not decide from endpoint counts alone.

### Task D — Write an ADR and Transition Plan

Write an ADR covering context, options, decision, responsibilities, and review triggers. Outline a compatible contract transition; describe a shadow comparison flow for price calculations without creating real orders twice.

### Task E — Define Completion Evidence

Specify metrics tracking total discrepancies, coordinated release frequency, contract errors, policy-change lead time, and ownership clarity. Define retirement criteria for the legacy calculation path.

The exercise is complete when readers can trace **why change was needed, what the target boundary is, how changes migrated safely, and what evidence proves effectiveness**.

## 19. Knowledge Summary

Microservice boundaries are **architectural hypotheses built on domain understanding at a point in time**. As domains, organizations, or operational demands shift, boundaries may need adjustment. Responsible evolution preserves **decision history, data sources of truth, compatible contracts, clear owners, and outcome verification**.

A typical evolution cycle is:

~~~text
Detect signals
       |
       v
Gather evidence + verify domain
       |
       v
Compare keep / split / merge / transfer options
       |
       v
Write ADR + target context map + ownership
       |
       v
Expand contract/schema -> migrate -> cutover
       |
       v
Reconcile, observe, clean up legacy paths
       |
       v
Update boundary register and re-evaluate
~~~

Three principles to remember:

1. **Boundaries change because domain knowledge and business needs change.** Service count is not a measure of success.
2. **Moving a boundary means moving accountability and sources of truth.** Code, databases, APIs, events, permissions, and operations must align semantically, even when releases roll out in phases.
3. **Good decisions carry history and review triggers.** ADRs, context maps, evidence, and metrics help future teams understand why boundaries exist and when they should evolve further.
