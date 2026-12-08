# Recording Decisions on Boundaries, Invariants, and Consistency Choices

In Domain-Driven Design (DDD), development teams must make many decisions with long-term impact on how the domain model is structured and operated: where a Bounded Context begins and ends, which invariants an Aggregate protects, which data must be updated atomically, which parts can be eventually consistent, and how contexts coordinate via APIs, events, or Saga processes.

These decisions typically emerge from workshops, discussions with domain experts, code reviews, and technical experiments. If the outcomes exist only in participants’ heads or in a chat thread, newcomers struggle to understand why the system was designed that way. When a new requirement arrives, the team may repeat old debates or accidentally break a critical constraint.

**Architecture decision recording** is the practice of capturing context, choices, rationale, considered alternatives, and expected consequences so everyone can understand, verify, and revisit them. In DDD, decision records are especially valuable for Bounded Context boundaries, Aggregate boundaries, invariants, and consistency strategies.

The goal is not to produce lengthy documents for every change. The goal is for someone who did not attend the original discussion to still understand which decision is currently in effect, what it protects, and what conditions might require the team to reconsider it.

## 1. Why Record Decisions?

### 1.1. Outcomes Without Rationale Quickly Lose Context

Suppose a team agrees that Ordering and Inventory are two separate Bounded Contexts. Writing only “split Ordering from Inventory” leaves readers unsure:

- How do the two contexts differ in business responsibility?
- Why not share a single Product/Stock model?
- Who owns available stock quantity?
- When an order is confirmed, does stock reservation happen synchronously or asynchronously?
- If Inventory returns a failure, what must Ordering do?
- Is this decision based on current scale or a long-term requirement?

Without context and rationale, someone later might merge the two contexts to reduce module count, or introduce a new synchronous API without realizing the trade-offs already discussed.

### 1.2. Decisions Have Consequences Beyond a Single Class

A decision about an Aggregate boundary can affect:

- Transaction scope.
- Repository organization.
- Concurrency control and locking.
- API and event contracts.
- How invariants are tested.
- How work is divided across teams.

A decision about eventual consistency can affect:

- User experience while data has not yet updated.
- Retries and idempotency.
- Outbox/Inbox mechanisms.
- Monitoring and incident operations.
- Compensating processes when a step fails.

Therefore, these decisions must be explained at the business and architectural level, not merely via class names or database schemas.

### 1.3. Decision Records Prevent Repeated Debates

A good decision record allows the team to answer:

- What is the current decision?
- In what context was it made?
- Which alternatives were considered?
- Why is the chosen option a better fit?
- Which consequences were accepted?
- What would trigger revisiting the decision?

When context changes, the team can reopen the decision based on new evidence instead of debating as if there were no history.

## 2. Decision Records and Architecture Decision Records

### 2.1. What Is a Decision Record?

A Decision Record is a short, structured document describing an important decision and its rationale. An Architecture Decision Record (ADR) is a common format for recording architectural decisions in this way.

An ADR typically focuses on a clearly scoped decision, for example:

- Ordering and Inventory are two separate Bounded Contexts.
- The Order aggregate owns `OrderLine` but does not own `Payment`.
- Inventory stock is reserved via an asynchronous workflow.
- Each service uses a Transactional Outbox to publish integration events.
- Billing stores the applied contract version inside each invoice.

### 2.2. How ADRs Differ from Comprehensive Design Docs

| Document | Primary Question | Content |
|---|---|---|
| Domain glossary | What does a term mean? | Concept names and definitions |
| Context map | How do contexts relate? | Upstream/downstream, integration relationships |
| Model/design document | How is the model structured? | Entities, Value Objects, Aggregates, workflows |
| ADR | Why was this option chosen? | Context, choice, alternatives, consequences |
| Runbook | What to do during operations? | Checks, error handling, recovery |
| API/event contract | How do two sides exchange data? | Schema, semantics, versioning |

These documents complement one another. An ADR can link to the context map, model diagrams, code, and runbooks instead of duplicating all their content.

### 2.3. When Should an ADR Be Created?

Record a decision when it:

- Affects Bounded Context boundaries or data ownership.
- Defines Aggregate boundaries or critical invariants.
- Selects a consistency model, transaction boundary, or coordination mechanism.
- Creates a contract used by multiple modules/teams.
- Carries significant trade-offs in reliability, performance, cost, or operability.
- Is hard to reverse or expensive to change later.
- Resolves a recurring debate across teams.

You do not need an ADR for every method rename, minor bug fix, or easily reversible local implementation choice. Pull request descriptions or code comments work fine for small changes.

### 2.4. One ADR Should Capture One Decision

Avoid bundling unrelated decisions into one long document. For instance, “split Inventory into a separate service,” “use Kafka,” and “use PostgreSQL” may be three decisions with different rationales and lifecycles.

They can link to each other, but they should be separate if each decision can be reviewed or replaced independently.

## 3. Structure of a Good Decision

An ADR can use the following sections:

| Section | Question to Answer |
|---|---|
| Title/ID | What is the decision about? |
| Status | Is it proposed, accepted, or superseded? |
| Date/Owners | When was it made and who is accountable? |
| Context | What are the problem, business context, and constraints? |
| Decision drivers | Which criteria matter most? |
| Decision | Which option did the team choose? |
| Alternatives | Which options were considered? |
| Rationale | Why does this choice fit the context? |
| Consequences | What benefits, costs, and risks are accepted? |
| Validation | How do we know the decision is working properly? |
| Revisit conditions | What conditions require revisiting it? |
| Related records | Which related decisions and documents exist? |

Not every ADR needs every section. For smaller decisions, it can be trimmed down. For decisions involving financial data or consistency, the consequences, validation, and revisit conditions sections usually need more detail.

## 4. An ADR Template for Projects

A simple Markdown template:

~~~markdown
# ADR-NNN: <Decision Title>

- Status: Proposed | Accepted | Rejected | Superseded | Deprecated
- Date: YYYY-MM-DD
- Decision owners: <role/team>
- Review date: <if applicable>

## Context

<Business problem, system context, constraints, and what is driving the decision.>

## Decision drivers

- <Criterion 1>
- <Criterion 2>
- <Criterion 3>

## Decision

<Specific choice, applicability scope, and what is out of scope.>

## Alternatives considered

### Option A

- Description:
- Pros:
- Cons:
- Reason not chosen:

### Option B

- Description:
- Pros:
- Cons:
- Reason not chosen:

## Consequences

### Positive
- <Benefit>

### Negative / Trade-offs
- <Accepted cost, risk, or limitation>

### Operational impact
- <Monitoring, retry, recovery, ownership>

## Validation

- <Tests, metrics, reviews, or evidence>

## Revisit when

- <Specific conditions to reopen the decision>

## Related

- <ADRs, context map, contracts, code, issues>
~~~

A template is a thinking aid, not a mandatory form where every box must be filled. If a section does not apply, write “Not applicable” or omit it according to team convention.

## 5. Recording Decisions on Bounded Contexts

### 5.1. Questions to Answer

When defining a Bounded Context, an ADR should clarify:

- The business capability the context is responsible for.
- The core language and model.
- Which concepts the context owns.
- Which concepts are only referenced from other contexts.
- Upstream and downstream relationships.
- Exchange contracts.
- Data ownership and how changes are made.
- What lies outside the boundary.

### 5.2. Define Boundaries by Responsibility, Not Just Service Names

A service named `order-service` is not necessarily a single Bounded Context. One Bounded Context may be deployed in one module or across multiple services; conversely, one service may contain multiple modules or contexts if internal boundaries are kept clear.

An ADR must describe the context’s responsibilities and language. Deployment names are details that can change.

### 5.3. Context Maps Are Supporting Visual Evidence

A context map can show:

- Ordering is upstream of Inventory for `OrderSubmitted`.
- Inventory publishes `StockReserved` or `StockReservationRejected`.
- Billing consumes finalized events to create payment obligations.
- An ACL translates external carrier contracts into the Fulfillment model.

The ADR should link to the context map diagram and explain why those relationships were chosen.

~~~mermaid
flowchart LR
    O["Ordering Context"] -->|"OrderSubmitted"| I["Inventory Context"]
    I -->|"StockReserved / Rejected"| O
    O -->|"OrderConfirmed"| B["Billing Context"]
    X["External Carrier"] -->|"Carrier Status"| A["Fulfillment ACL"]
    A --> F["Fulfillment Context"]
~~~

The diagram only illustrates exchange relationships. It does not replace defining event schemas, semantics, retries, or ownership.

### 5.4. ADR Example: Splitting Ordering and Inventory

~~~markdown
# ADR-014: Ordering and Inventory Are Separate Bounded Contexts

- Status: Accepted
- Date: 2026-11-18
- Decision owners: Ordering Team, Inventory Team

## Context

Ordering manages purchase intent, locked-in prices, and the order lifecycle.
Inventory manages physical stock counts, sellable quantities, reservations,
and reservation releases. Both groups use the word "quantity" but with different
meanings.

Ordering needs to know whether items can be fulfilled, but must not decide
inventory quantities itself. Inventory must handle multiple demand sources
and concurrent reservations.

## Decision drivers

- Each team must own its own invariants and data.
- Multiple orders may contend for the same stock.
- Ordering needs clear feedback when reservation fails.
- The two models can evolve at different cadences.

## Decision

Ordering and Inventory are two separate Bounded Contexts.
Ordering publishes OrderSubmitted once an order meets conditions.
Inventory decides reservations and publishes the outcome.
Ordering stores the corresponding process state.

## Alternatives considered

1. One shared Order/Stock model:
   - Less initial integration work.
   - Mixes the meanings of available quantity and ordered quantity.
   - Both teams modify the same model.
2. Ordering calls Inventory synchronously:
   - Immediate result within the request.
   - Increases runtime coupling and dependency on Inventory availability.
   - Requires handling timeouts when reservation success is unknown.

## Consequences

- The two contexts have separate models and persistence.
- Order submission can complete before reservation finishes.
- Requires pending states, timeouts, retries, and failure handling.
- Consumers must be idempotent.

## Validation

- Architecture tests forbid importing Inventory internal models from Ordering.
- Contract tests for OrderSubmitted and StockReservationResult.
- Metrics tracking age of incomplete reservation requests.

## Revisit when

- New business requirements demand synchronous stock confirmation.
- Domain discovery reveals both contexts actually share ownership and invariants.
~~~

This example shows how an ADR captures both the rationale and the costs of the decision. Writing only “split into two services” leaves readers unable to tell business reasons from implementation details.

## 6. Recording Decisions on Aggregate Boundaries and Invariants

### 6.1. Invariants Must Be Written as Verifiable Statements

A statement like “Order must be valid” is too vague. Express it concretely:

- An Order can be Submitted only when it has at least one OrderLine.
- Each OrderLine has a Quantity greater than 0.
- After Submit, line item prices and quantities cannot be altered via normal editing actions.
- An Order cannot transition from Cancelled to Confirmed.
- Line totals must use the same currency throughout summation.

A good invariant has a clear scope, condition, and enforcement point.

### 6.2. Record Who Owns Each Invariant

Example:

| Invariant | Owner |
|---|---|
| Order must have line items before Submit | Ordering / Order Aggregate |
| Reserved quantity must not exceed available capacity | Inventory / Stock Aggregate |
| Payment capture must not exceed authorized amount | Payment / Payment Aggregate |
| Invoice references valid incurred obligations | Billing / Invoice Aggregate |

If an invariant spans multiple aggregates or contexts, clarify whether it is a local invariant or a coordinated workflow. Never describe a cross-context rule as though a single aggregate can enforce it atomically.

### 6.3. Record Aggregate Boundary Decisions

An ADR should state:

- Aggregate Root.
- Internal Entities/Value Objects.
- Referenced IDs of other aggregates.
- Allowed state-changing behaviors.
- Invariants to protect.
- Expected transaction boundary.
- Concurrency handling strategy.

For example, Order owns `OrderLine` and protects submission. Payment has its own identity and lifecycle, so it is a separate aggregate. Order stores `PaymentId` or receives payment status via integration results; it does not hold the full Payment object to mutate directly.

### 6.4. ADR Example: Order Owns OrderLine, Not Payment

~~~markdown
# ADR-015: Order and Payment Have Separate Aggregate Boundaries

- Status: Accepted
- Decision owners: Ordering Team, Payment Team

## Context

OrderLine has meaning only within an order, and line changes must obey Order
state. Payment has transaction references, provider responses, retry attempts,
and authorization and capture lifecycles.

An Order can have multiple payment attempts. Payment needs reconciliation
independent of the Order editing lifecycle.

## Decision

The Order aggregate owns OrderLine.
Payment is a separate aggregate referencing OrderId.
Ordering does not mutate Payment state directly.
Payment publishes outcomes via integration events/contracts.

## Alternatives considered

- Put Payment inside the Order aggregate: simpler reads, but bloats Order
  and pulls payment retries/settlement into the order transaction.
- Store only PaymentStatus on Order: easy to display, but insufficient to
  represent multiple attempts and reconciliation.

## Consequences

- Two separate repositories and lifecycles.
- Idempotency required for payment commands and events.
- Order can display payment status via a projection.
- Must define state when payment succeeds but the event arrives late.

## Validation

- Independent unit tests for Order and Payment invariants.
- Integration tests for payment result handling.
- Architecture tests forbid Ordering from accessing internal Payment entities.
~~~

### 6.5. Do Not Treat Aggregate Boundaries as Eternal Rules

Boundaries can change when domain discovery reveals different invariants, when new processes appear, or when consistency guarantees need to shift.

An ADR records the decision at the time it was made; it does not declare the model immutable forever. If an old decision is replaced, keep its history and link to the new ADR.

## 7. Recording Decisions on Consistency and Transactions

### 7.1. Distinguish Intra-Aggregate and Cross-Context Consistency

Inside an aggregate, invariants usually must be enforced as soon as a command finishes. For example, an Order cannot be Submitted without line items.

Across Bounded Contexts, data may be synchronized via events and updated later. For example, Ordering has submitted an order while Inventory has not yet processed the reservation.

The ADR should specify:

- Which data must be immediately consistent?
- Which data can be eventually consistent?
- Which intermediate states do users see?
- How much lag is acceptable?
- When thresholds are exceeded, how does the system respond?

### 7.2. Do Not Use “Eventual Consistency” as a Complete Answer

Saying “the system uses eventual consistency” fails to explain:

- Which event triggers updates?
- Which consumer owns the change?
- Can messages be delivered more than once?
- Does event ordering matter?
- When a consumer fails, how long is it retried?
- Do users see a Pending status or stale data?
- When a process fails to complete, who intervenes?

The ADR must describe the necessary contracts and operational behavior.

### 7.3. Consistency Matrix

| Data/Rule | Required Consistency | Suggested Mechanism |
|---|---|---|
| Order status and OrderLine within the same Order | Immediate within aggregate | Single local transaction |
| Stock reservation and available quantity | Immediate within Inventory | Transaction + concurrency control |
| Ordering receiving reservation result | Can be eventual | Integration Event |
| Search index updated from Order | Can be eventual | Projection/consumer |
| Revenue summary reports | Can be eventual per SLA | Batch/stream projection |
| Saving Order and intent to emit event | Must be atomic at source service | Transactional Outbox |

Consistency levels should follow from the business consequences of temporary divergence. Do not pick synchronous merely because it feels simpler, or asynchronous merely to reduce coupling.

### 7.4. Specify Transaction Boundaries Explicitly

An ADR on transactions should state:

- Which changes sit inside the same local transaction?
- Which databases/resources participate?
- What is committed before calling external systems?
- When a step fails, which data rolls back?
- Are Outbox or Inbox patterns needed?
- Can retries produce duplicates?

Never write “the entire use case runs in a transaction” if it actually calls a message broker or HTTP service outside a distributed transaction.

### 7.5. Specify Concurrency Control Explicitly

If two requests can modify the same data, the ADR should determine:

- Optimistic locking or pessimistic locking?
- Which unique/exclusion constraints protect invariants?
- Can conflicts be retried?
- On conflict, which error does the caller receive?
- Is per-aggregate ordering required?

For example, Inventory may use an optimistic version to detect two concurrent reservations. If an update fails due to a version conflict, the use case reloads state and re-evaluates available quantity.

## 8. ADR Example: Choosing Transactional Outbox

~~~markdown
# ADR-016: Use Transactional Outbox for Integration Events

- Status: Accepted
- Date: 2026-11-18
- Decision owners: Platform Team, Ordering Team

## Context

When an Order is submitted, Ordering must persist state and publish
OrderSubmitted. If the database commits but publishing fails, Inventory never
receives the reservation request. If publishing happens first and the database
rolls back, Inventory may process an unsubmitted order.

## Decision drivers

- Never lose event publication intent after Order commits.
- Do not require the broker to join the database transaction.
- Support retries after process restarts.
- Consumers can handle duplicates safely.

## Decision

Ordering writes the Order and Outbox record in the same database transaction.
A relay publishes committed records. Consumers use eventId as an idempotency key.

## Alternatives considered

1. Publish directly inside the application transaction:
   - Easy to implement.
   - Has a dual-write failure window.
2. Publish after commit via in-memory callback:
   - Does not publish on transaction rollback.
   - Process may crash after commit before the callback sends.
3. Distributed transaction:
   - Can coordinate resources where supported.
   - Increases coupling and operational complexity.

## Consequences

- Requires relay, retries, monitoring, and Outbox retention.
- Messages can be delivered more than once.
- Consumers must be idempotent and ack after local transaction commit.
- Event schemas require versioning.

## Validation

- Test rollback when Outbox insert fails.
- Test relay retry after broker failure.
- Test consumer receiving the same eventId multiple times.
- Alert on age of unpublished Outbox events.

## Revisit when

- Platform supports another atomic publication mechanism with lower operational cost.
- Throughput or latency outgrows polling relay and requires CDC.
~~~

This example states both guarantees and limits. Outbox ensures business changes and publication intent are persisted in the same transaction; it does not by itself guarantee end-to-end exactly-once delivery.

## 9. Comparing Alternatives Responsibly

### 9.1. Do Not Paint Unchosen Options as Bad Options

A useful ADR records the strengths of rejected options too. That helps readers understand trade-offs and recognize when changed conditions might make an earlier option viable.

For example, synchronous calls between two contexts can fit when:

- The caller needs an immediate answer to proceed.
- Dependency availability is acceptable.
- Timeout and failure semantics are defined.
- The process requires an immediate decision.

Asynchronous events can fit when:

- Immediate response is not required.
- Consumers can process with lag.
- Runtime coupling needs to be reduced.
- Intermediate states and retries can be designed.

No single choice is right for every situation.

### 9.2. Record Criteria Before Choosing

Criteria may include:

- Business correctness.
- Latency.
- Availability.
- Retry/recovery capability.
- Operational complexity.
- Observability.
- Infrastructure cost.
- Evolvability and migration.
- Cross-team dependency level.

Define important criteria before evaluating options to avoid choosing based on technology preference.

### 9.3. Trade-Off Table

| Criterion | Synchronous API | Asynchronous Event |
|---|---|---|
| Immediate response | Possible | Typically no |
| Runtime coupling | Higher | Lower |
| Slow consumer handling | Caller waits or times out | Consumer processes later |
| Retries | Caller and server coordinate | Broker/consumer can retry |
| Duplicates | Possible via request retries | Possible via redelivery |
| Intermediate states | Usually fewer | Must be explicitly modeled |
| Observability | Request trace | Correlation/event trace and backlog |

The ADR should explain which criteria matter most in the specific context rather than just presenting a generic table.

## 10. Recording Consequences, Risks, and Assumptions

### 10.1. Positive Consequences

Record expected practical benefits:

- Ordering and Inventory can evolve models independently.
- Invariants in each context have clear owners.
- New consumers can be deployed without changing the producer’s domain model.
- Dependencies can be verified with architecture tests.

### 10.2. Negative Consequences and Trade-Offs

Record accepted costs:

- UI data may reflect updates with delay.
- Duplicate handling and event ordering must be addressed.
- Additional dashboards and alerts are needed.
- Harder to debug than a simple synchronous call.
- Event contracts and schema compatibility must be maintained.

Never write “no downsides.” Every architectural decision has scope and cost.

### 10.3. Assumptions

An assumption is an unproven premise that influences the decision.

Examples:

- Inventory can respond to reservations within a few seconds under normal load.
- An Order needs only one final reservation outcome per request version.
- The broker retains messages long enough for consumer recovery.
- Teams can operate relays and consumers on call.

Assumptions need a verification method or review point. If an assumption proves false, the decision may need to change.

### 10.4. Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Growing event backlog | Alert on oldest event age and throughput |
| Consumer receives duplicates | Inbox/idempotency key |
| Out-of-order events | Aggregate sequence/partition key |
| Incompatible schema | Versioning and contract tests |
| Context depends on internal model | Architecture tests and public contracts |
| Unclear team ownership | Record owner and escalation path |

An ADR does not replace a risk register or runbook, but it should link to them when risks are significant.

## 11. ADR Status and Lifecycle

A decision record should tell readers what state it is in.

Common statuses:

- Proposed: under discussion, not yet an active decision.
- Accepted: approved and ready for implementation.
- Rejected: reviewed and not selected.
- Superseded: replaced by a newer ADR.
- Deprecated: no longer recommended, though it may still exist in the system.

Status names may vary across organizations. What matters is defining semantics clearly so a proposal is not mistaken for an accepted decision.

### 11.1. Do Not Rewrite Accepted History as If It Never Existed

If an Accepted ADR is no longer suitable:

1. Create a new ADR describing the current context and choice.
2. Link the new ADR to the old ADR.
3. Mark the old ADR as Superseded.
4. Record a migration or transition plan if needed.

Preserving history helps teams understand why the system evolved as it did.

### 11.2. An ADR Can Be Edited Before Acceptance

While still Proposed, its content can be updated directly to reflect new discussion. Record who updated it and the review date according to team convention.

After Acceptance, changes to decision content should be recorded as a new ADR or an amendment with clear history.

### 11.3. Review Dates Are Not Automatic Expiration Dates

A decision may be reviewed after six months to verify assumptions. A review does not mean automatic invalidation.

Review outcomes can be:

- Keep as-is because context still holds.
- Add operational evidence.
- Propose a new ADR.
- Mark as Superseded once a replacement decision exists.

## 12. Ownership and Collaboration

### 12.1. Who Writes ADRs?

The decision proposer or the team responsible for that part of the architecture usually drafts it. The author is not necessarily the final approver.

For decisions spanning multiple contexts, representatives from owning teams are needed:

- Domain/business owner.
- Bounded Context owning teams.
- Platform/architecture when foundational systems are affected.
- Security, compliance, or operations when the decision impacts their responsibilities.

Do not invite everyone to every ADR. Invite only roles genuinely impacted.

### 12.2. Where Domain Experts Need to Participate

Domain experts help confirm:

- Terms and definitions.
- Invariants and exceptions.
- Processes when a step fails.
- Acceptable data latency.
- Consequences of rejection, cancellation, or compensation.
- Relevant legal or contractual rules.

The technical team is responsible for translating those commitments into models, consistency strategies, and implementation mechanisms.

### 12.3. Separate Business Questions from Technical Questions

Example:

| Question | Who Must Confirm |
|---|---|
| Can an order be confirmed before stock is reserved? | Ordering/Operations experts |
| How long before a reservation is considered timed out? | Business and Operations |
| Use Outbox polling or CDC? | Architecture/Platform |
| How are consumer duplicates handled? | Consumer-owning team |
| On out-of-stock, cancel or allow backorder? | Sales policy owner |

Never let a technology choice override a business rule in reverse.

### 12.4. Short, Focused Review Process

An ADR review session can follow this order:

1. Proposer presents the problem and context.
2. Domain experts confirm terms and invariants.
3. Team states the decision drivers.
4. Compare alternatives and trade-offs.
5. Identify consequences and operational risks.
6. Designate the decision maker or consensus mechanism.
7. Record status and owner.
8. Link related documents and implementation tickets.

A review should not turn into a debate over technology preferences before the business problem is clear.

## 13. Folder Structure and Document Linking

### 13.1. Store ADRs Near Code or in Version-Controlled Docs

A possible structure:

~~~text
docs/
  architecture/
    decisions/
      README.md
      ADR-001-context-boundaries.md
      ADR-002-order-aggregate.md
      ADR-003-outbox.md
    diagrams/
      context-map.md
      aggregate-model.md
    contracts/
      ordering/
      inventory/
~~~

If the organization uses a centralized documentation system, ensure version history, access permissions, and stable links. Storage location matters less than whether practitioners can find and understand the latest status.

### 13.2. Use Stable IDs

An ADR ID should not depend on a filename that might be renamed. An identifier like `ADR-016` can be referenced from:

- Pull requests.
- Issues.
- Code comments when genuinely needed.
- Context maps.
- Runbooks.
- Decision indexes.

### 13.3. Decision Index

An index file helps locate decisions by topic:

| ID | Decision | Status | Owner |
|---|---|---|---|
| ADR-014 | Ordering and Inventory are separate contexts | Accepted | Ordering/Inventory |
| ADR-015 | Order and Payment have separate aggregates | Accepted | Ordering/Payment |
| ADR-016 | Transactional Outbox for integration events | Accepted | Platform |

The index is just a directory. Official content stays inside individual ADRs to avoid one massive file that is hard to maintain.

### 13.4. Linking ADRs to Code and Tests

An ADR should point to:

- Modules/packages implementing the decision.
- Architecture tests enforcing boundaries.
- Relevant contract schemas.
- Dashboards or runbooks if there is operational impact.
- Implementation pull requests or issues.

Conversely, tests can mention the ADR ID in their descriptions so future maintainers understand why a rule exists.

Do not add ADR comments to every class. Link only where the rationale might not be obvious from code alone.

## 14. From Decisions to Verification

### 14.1. Decisions Need Evidence

An ADR does not end with “agreed.” Define how to verify it:

- Unit tests for invariants.
- Integration tests for transaction boundaries.
- Architecture tests for dependency direction.
- Contract tests for integration events.
- Load tests for throughput/latency.
- Dashboards for backlog and failure rates.
- Periodic reviews for assumptions.

### 14.2. Example Mapping Decisions to Verification

| Decision | Verification Evidence |
|---|---|
| Domain does not depend on Spring/JPA | ArchUnit rule |
| Order owns OrderLine | Unit tests and repository mapping tests |
| Payment is a separate aggregate | Dependency tests and integration tests |
| Ordering does not import Inventory internals | Architecture test |
| Outbox writes atomically with Order | Rollback integration test |
| Consumer is idempotent | Duplicate delivery test |
| Inventory reservation stays non-negative | Concurrency test + database constraint |

### 14.3. Metrics to Verify Post-Deployment Trade-Offs

If a decision selects eventual consistency, track:

- Event publication latency.
- Consumer processing latency.
- Oldest unprocessed event age.
- Retry count.
- Duplicate count.
- Rate of workflows entering manual-intervention states.

If actual SLAs fail to meet decision drivers, revisit the mechanism or initial assumptions.

### 14.4. Record Outcomes That Differ from Expectations

If a decision looked sound in theory but operations reveal excessive cost, update the evidence and create a new decision if necessary. Do not keep an ADR as promotional material for a past choice.

## 15. When to Revisit a Decision

An ADR can define reopening conditions:

- Transaction volume grows beyond design thresholds.
- SLAs or latency targets are no longer met.
- A Bounded Context takes on new business responsibilities.
- Invariants change due to new policies or regulations.
- Ownership shifts between teams.
- An integration contract has too many consumers that are hard to upgrade.
- Operational cost outweighs benefits.
- Current technology or platform is no longer supported.

Conditions should be observable or verifiable. “When needed” is not specific enough to tell operators when a review is due.

## 16. Common Mistakes

**Recording only outcomes without context.** Readers do not know what problem the decision solves. Describe the business situation and constraints.

**Recording decisions without alternatives.** Trade-offs and reasons for rejecting other options are lost. Record at least the options genuinely considered.

**Bundling multiple independent decisions into one ADR.** When one part changes, the whole document becomes ambiguous. Split by independently reviewable decisions.

**Writing ADRs as technology advocacy.** An ADR must explain problems and consequences, not merely list pros of a framework or broker.

**Using “eventual consistency” without intermediate states.** Users and support do not know where a workflow stands. Define Pending, timeout, retry, and failure outcomes.

**Writing invariants without owners.** When violations occur, nobody knows which aggregate or context is accountable. Attach every invariant to an owner.

**Confusing Bounded Contexts with microservices.** Contexts are model and language boundaries. Deployment topology can change without necessarily changing contexts.

**Editing Accepted ADRs without keeping history.** Readers lose visibility into past system decisions. Create a new ADR and mark the old one Superseded.

**Documentation detached from code.** The ADR points one way while code has changed. Link ADRs to tests, modules, and contracts; review when implementation changes.

**Missing owners or revisit conditions.** Nobody monitors the decision and there is no signal to re-evaluate it. Record owners and review triggers.

**Including too many implementation details.** ADRs go stale quickly when class names or libraries change. Keep decisions at the architectural level; leave code details to technical docs or code.

## 17. Process for Recording a DDD Decision

1. Identify the business or architectural problem to solve.
2. Gather terminology, examples, and exceptions from domain experts.
3. Identify relevant Bounded Contexts, Aggregates, invariants, or consistency boundaries.
4. Write decision drivers and constraints before picking a solution.
5. List feasible alternatives.
6. Compare benefits, costs, risks, and reversibility.
7. Choose an option and clearly state its applicability scope.
8. Identify owners, status, and required reviewers.
9. Record consequences, assumptions, validation, and revisit conditions.
10. Link the ADR to the context map, model, contracts, code, and tests.
11. Implement in verifiable slices.
12. Monitor post-deployment evidence and reopen the ADR when conditions change.

~~~mermaid
flowchart TD
    A["Business problem / change"] --> B["Explore domain and invariants"]
    B --> C["Define boundaries and decision drivers"]
    C --> D["Compare alternatives"]
    D --> E["Write ADR: decision + rationale + consequences"]
    E --> F{"Accepted?"}
    F -->|Not yet| G["Gather more evidence / discuss"]
    G --> D
    F -->|Yes| H["Implement and link code/tests"]
    H --> I["Monitor metrics and assumptions"]
    I --> J{"Context still valid?"}
    J -->|Yes| K["Keep decision"]
    J -->|No| L["Create new ADR and supersede"]
~~~

## 18. ADR Review Checklist

**Context**

- Is the business problem described concretely?
- Have terms been confirmed by domain experts?
- Are constraints and assumptions stated clearly?
- Are scope and out-of-scope clear?

**Boundaries and invariants**

- Which Bounded Context owns the concept?
- Which Aggregate Roots and invariants are involved?
- Is data ownership clear?
- Which rules require local transactions versus cross-context workflows?

**Consistency**

- Which data must be immediately consistent?
- Which data can update with delay?
- Are intermediate states and SLAs clear?
- Have retries, duplicates, ordering, timeouts, and compensation been considered?
- Are transaction boundaries and participating resources accurate?

**Options**

- Are genuinely considered alternatives recorded?
- Are selection criteria tied to business needs?
- Are trade-offs and negative consequences acknowledged?
- Is there an explanation of why the choice fits the current context?

**Governance and verification**

- Are status, date, and owners clear?
- Are there tests, metrics, or evidence to verify it?
- Are there concrete conditions for revisiting?
- Does the ADR link to related context maps, contracts, code, and runbooks?
- Is the old ADR linked when superseded?

Recording decisions on boundaries, invariants, and consistency helps teams maintain shared understanding as multiple people evolve the system. Bounded Contexts state who owns the model; Aggregates state where invariants are protected; consistency decisions state how parts coordinate and update together. When context, options, trade-offs, and evidence are clearly recorded, decisions can be executed, verified, and responsibly evolved alongside the business.
