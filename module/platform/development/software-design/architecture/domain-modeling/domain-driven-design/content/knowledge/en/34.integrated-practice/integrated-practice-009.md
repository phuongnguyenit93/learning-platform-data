# Evaluating a Product with Business Examples, Tests, and Architectural Decisions

A software product can have many features, many services, and a large test suite yet still fail to solve the business's real problem. Conversely, a small change in the domain model can make a huge impact if it removes a critical bottleneck in a workflow. Therefore, evaluating a product through Domain-Driven Design (DDD) requires connecting three kinds of evidence: business examples showing what the system must do, tests proving whether that behavior runs reliably, and architectural decisions explaining why the system is organized the way it is.

Evaluation does not stop at confirming an endpoint returns HTTP 200 or a use case passes through. The team must know whether customers can complete their job, whether business rules are protected in boundary situations, whether data across Bounded Contexts stays consistent to the committed degree, and whether the system can change without introducing unacceptable risk.

This article establishes an integrated practice method. We will use an e-commerce example: a customer selects a product on promotion, places an order, the system reserves stock and processes payment; afterward, the customer may cancel the order or request a refund. From the same story, we identify outcomes, concrete examples, Ubiquitous Language, domain models, context boundaries, multi-layer tests, and architectural decisions. Finally, we assemble an evaluation record usable in product reviews, refinement, release readiness, and continuous improvement.

## 1. What Questions Must Product Evaluation Answer?

A useful evaluation inspects the product from user, business, and technical-system perspectives. These three views are tightly linked and cannot substitute for each other.

### 1.1. Does the Product Deliver Desired Business Outcomes?

Start with outcomes, not lists of screens or APIs. Examples:

- Customers can buy products at confirmed prices.
- The system never sells beyond allocatable stock.
- Customers know whether an order is received, confirmed, or awaiting payment.
- Cancellations do not lose financial trails or mis-release stock.
- Support staff can explain order status without manually querying multiple systems.

These outcomes should attach to observable metrics, such as checkout completion rate, reservation failure rate, refund turnaround time, manual intervention count, or misprocessed order rate.

### 1.2. Is Behavior Correct in Both Normal and Exceptional Cases?

The happy path is only part of the product. High-value evaluation scenarios often include:

- Two customers buying the last unit at the same time.
- Prices or promotions changing between adding to cart and placing an order.
- Payment gateway timing out when it may already have received the request.
- Customer submitting duplicate order requests due to a slow network.
- Reservation expiring while payment is still processing.
- Customer cancelling an order after the shipment was handed off.
- Part of an order delivered while the remainder is undelivered.

If the product only works properly when every system responds fast and in exact order, the design has not been evaluated thoroughly.

### 1.3. Does the Architecture Support Change and Operations?

A product must also be evaluated on evolvability:

- Can new pricing rules change without editing multiple contexts?
- Does Ordering depend directly on Inventory's internal schema?
- When messages are redelivered, do projectors or consumers handle them safely?
- When an external service goes down, does the system have clear recovery states?
- Can changes be deployed in narrow scopes and rolled back?
- Do tests verify real contracts or only current implementation details?

A good architecture is not the one with the most patterns. It is the one whose trade-offs match the product's outcomes, risks, and operational capabilities.

## 2. Selecting a Business Slice to Evaluate

Do not try to evaluate the entire product at once. Choose a vertical slice that is meaningful to users and passes through all necessary layers.

For example, the “place an order with a promotion” slice may pass through:

1. Checkout screen collects cart items and address.
2. Ordering intakes the order creation request.
3. Pricing confirms the quote and promotion eligibility.
4. Inventory verifies and reserves quantities.
5. Payment performs authorization or capture per policy.
6. Ordering records the outcome and publishes order status.
7. Notification sends details to the customer.

This slice carries enough business logic to evaluate the model while staying focused enough to test and measure.

### 2.1. Identify Actors and Goals

| Actor | Goal |
|---|---|
| Customer | Complete purchase with clear prices and terms |
| Ordering | Manage Order lifecycle |
| Pricing | Supply valid price quotes |
| Inventory | Protect reservable stock quantities |
| Payment | Confirm and refund per transaction state |
| Customer Support | Look up and explain order status |

Actors are not just humans. Another system or background process can also trigger behavior.

### 2.2. Write Outcomes and Observable Criteria

Example outcome:

“Customers can place an order at a confirmed price, and the system only confirms the order when mandatory inventory and payment conditions are satisfied per policy.”

Observable criteria can include:

- Order prices are snapshots accepted at placement time.
- Reservations belong to the right Order and have an expiration.
- Duplicate requests do not create two orders or two payments.
- Order status accurately reflects workflow outcomes.
- A request can be traced across contexts using a correlation ID.
- If a step fails, the system has explicit waiting, retry, or compensation states.

Criteria must be confirmed with domain experts. Never assume whether payment captures before or after stock reservation; that sequence depends on actual policy.

## 3. Turning Stories into Concrete Business Examples

A concrete example specifies data, conditions, actions, and outcomes for a real situation. It helps experts and engineers discuss the exact same thing instead of using vague phrases like “the system must handle promotions properly”.

### 3.1. Happy Path Example

**Context:** Customer An orders two units of product A, each listed at 200,000 VND. A valid promotion grants 10% off. Delivery fee is 20,000 VND. Inventory has sufficient quantity and Payment accepts authorization.

**Action:** An confirms checkout with a valid quote.

**Expected Result:**

- Pricing confirms a discount of 40,000 VND.
- Pre-delivery subtotal is 360,000 VND.
- Total payable is 380,000 VND.
- Inventory reserves two units for the Order.
- Payment authorization succeeds.
- Ordering moves the order to confirmed status per policy.
- Customer receives order ID and status information.

These figures are illustrative data to clarify arithmetic. Rounding rules, tax calculations, delivery fees, and price-lock timing must come from product policy.

### 3.2. Exception Example: Only One Unit Remaining

**Context:** Two customers check out the last unit of a product in stock simultaneously.

**Action:** Both reservation requests are processed nearly concurrently.

**Expected Result:** Only one reservation is accepted. The other request receives an out-of-stock or insufficient-quantity outcome; the system never creates two confirmed orders backed by the same unit of inventory.

This example forces the team to determine who owns reservable quantities and where concurrency control lives. A stock check using `SELECT` followed by `INSERT` suffers from race conditions without suitable locking or constraints.

### 3.3. Exception Example: Payment Timeout

**Context:** The payment gateway receives an authorization request, but the system's client times out before receiving a response.

**Action:** The Application Service cannot know for sure whether the gateway processed it.

**Expected Result:** The system does not blindly send a new transaction with a different identity. It queries or retries using the idempotency key per provider contract, records an indeterminate state, and only transitions the Order based on confirmed outcomes.

A timeout does not equate to a failed transaction. This is a critical point to include in examples, tests, and architectural decisions.

### 3.4. Exception Example: Cancellation After Handoff

**Context:** Order is confirmed and Shipment has been handed off to the carrier.

**Action:** Customer requests order cancellation.

**Expected Result:** Ordering evaluates cancellation policy; Shipping may reject intercepting delivery or switch to a return workflow. Payment processes refunds according to actual conditions. The system does not pretend side effects were reversed instantaneously.

This example distinguishes Order cancellation, shipment interception, and returns. They may be distinct domain workflows.

### 3.5. Using an Example Table to Align Expectations

| Code | Situation | Key Conditions | Result to Verify |
|---|---|---|---|
| EX-01 | Successful order | Valid quote, stock reserved, payment succeeded | Order confirmed with accurate total |
| EX-02 | Two customers compete for last unit | Concurrent requests for final single unit | Only one reservation succeeds |
| EX-03 | Payment timeout | Provider outcome unknown | No duplicate transaction; pending state managed |
| EX-04 | Promotion expired | Quote expired before confirmation | Old price not applied against policy |
| EX-05 | Cancel after handoff | Shipment already dispatched | Transition to proper workflow, no fake rollback |
| EX-06 | Duplicate request sent | Same idempotency key | No duplicate Order or payment created |

Good examples become business documentation, acceptance criteria, and test data sources. When rules change, update examples before or alongside code.

## 4. Using Ubiquitous Language to Avoid Misevaluation

If stakeholders use the same word with different meanings, tests might verify an outcome the business did not want.

### 4.1. Distinguish Easily Conflated States

In the e-commerce example:

- Order received does not mean order confirmed.
- Payment authorized does not mean payment captured.
- Physical inventory on hand does not mean quantity available to sell.
- Reservation created does not mean goods have been packed.
- Shipment dispatched does not mean customer received goods.
- Order cancelled does not mean refund completed.

These distinctions must appear in the glossary, models, events, APIs, and tests.

### 4.2. Build a Context-Scoped Glossary

| Term | Ordering | Inventory | Payment | Shipping |
|---|---|---|---|---|
| Confirmed | Order meets confirmation conditions | Not necessarily equivalent meaning | Not a payment state | Not a shipment state |
| Reserved | References reservation outcome | Quantity held for a purpose | Not applicable | May be data needed for delivery |
| Authorized | Referenced payment status | Not applicable | Provider approved hold/authorization | Not applicable |
| Dispatched | May be an order milestone | Not an inventory state | Not applicable | Shipment handed off/departed per definition |

The same word can mean different things across contexts. Do not force every context to use one shared `Status` enum just for mapping convenience.

### 4.3. Use Examples to Expose Ambiguous Language

If an expert says “the order is paid”, ask:

- Has the gateway authorized or captured?
- Have funds settled yet?
- Can it be refunded?
- Can the order still be cancelled?
- Could payment still fail after the Order was confirmed?

The answers dictate which states the model and tests must include.

## 5. From Business Examples to the Domain Model

After aligning on examples and terminology, identify responsibilities, Entities, Value Objects, Aggregates, and Domain Events.

### 5.1. Partition Responsibilities by Bounded Context

An initial model might include:

- **Pricing Context:** `ProductOffer`, `PriceQuote`, `Promotion`, and price application rules.
- **Ordering Context:** `Order`, `OrderLine`, `OrderStatus`, and order lifecycle rules.
- **Inventory Context:** `StockItem`, `Reservation`, and quantity allocation rules.
- **Payment Context:** `Payment`, `Authorization`, `Capture`, `Refund`, and transaction states.
- **Shipping Context:** `Shipment`, `Tracking`, and delivery workflows.

These are boundary hypotheses, subject to confirmation via real ownership and language. Having a context does not mandate having a separate microservice or database.

### 5.2. Choose Aggregates by Invariant

For instance, the Order Aggregate can protect:

- Only orders in permitted states can be placed.
- Do not add or edit lines after an order is confirmed, except via actions allowed by policy.
- Total amount in Order matches lines and price snapshots per rules.
- Each `OrderLine` belongs to the right Order.
- Cancellation behavior records a valid reason and state.

Inventory can have its own Aggregate protecting allocatable quantities and Reservations. Never let Ordering directly edit stock counts in Inventory's database.

### 5.3. Use Value Objects for Meaningful Values

Types can include:

~~~java
public record OrderId(UUID value) {}
public record ProductId(UUID value) {}
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
public record Money(BigDecimal amount, Currency currency) {}
~~~

In production code, `Money` needs precision, rounding, and currency arithmetic rules. The short snippet simply illustrates how domain types express meaning and prevent certain mis-passed arguments.

### 5.4. Domain Events Record Facts That Occurred

Some events in the flow:

- `PriceQuoteAccepted`.
- `StockReserved`.
- `OrderPlaced`.
- `PaymentAuthorized`.
- `OrderConfirmed`.
- `OrderCancelled`.
- `RefundCompleted`.
- `ShipmentDispatched`.

Not every event needs to exist. Create events only when they express a meaningful domain or integration occurrence. Events need clear semantics for occurrence timestamp, identity, and version/schema if published outside the context.

## 6. Defining the Context Map and Integration Contracts

The Context Map describes relationships between Bounded Contexts: who supplies data, who consumes it, how contracts are governed, and what level of dependency is acceptable.

### 6.1. Preliminary Relationship Diagram

~~~mermaid
flowchart LR
    P["Pricing"] -->|"Price Quote"| O["Ordering"]
    O -->|"Reserve Stock command"| I["Inventory"]
    I -->|"StockReserved event"| O
    O -->|"Authorize Payment command"| Y["Payment"]
    Y -->|"PaymentAuthorized event"| O
    O -->|"Fulfillment request"| S["Shipping"]
    S -->|"Shipment status event"| O
~~~

This diagram does not assert every interaction must be asynchronous. A quote may be fetched synchronously; reservation and payment may use commands/events depending on latency and consistency requirements.

### 6.2. Evaluate Contracts Instead of Only Endpoints

For every boundary, ask:

- Who owns the data and rules?
- Does the consumer depend on the provider's internal classes?
- Does the schema have versions and compatibility policies?
- Are correlation IDs and idempotency keys present?
- How are timeouts or duplicate messages handled?
- Can the provider change without forcing consumers to rewrite their domain model?

A clear contract enables evaluating both behavior and evolvability.

### 6.3. Use Anti-Corruption Layers When Semantics Differ

Ordering might use internal Payment states like `AwaitingAuthorization`, `Authorized`, and `RefundPending`. A payment provider might return codes like `PENDING`, `APPROVED`, `DECLINED`, or `UNKNOWN`. An adapter translates external codes into the corresponding context's Payment concepts.

Never let provider enum codes leak into the Order Aggregate or other contexts.

## 7. Turning Examples into Acceptance Criteria

Acceptance Criteria describe conditions for a capability to be accepted from user and business perspectives. They should be concrete, observable, and avoid unnecessary implementation details.

### 7.1. Using Given–When–Then

Order placement example:

~~~gherkin
Feature: Place order with promotion

  Scenario: Place order while quote and stock remain valid
    Given the customer has a valid quote for 2 products
    And the quote includes an accepted promotion
    And Inventory can reserve sufficient quantities
    When the customer confirms placing the order
    Then the system creates an Order
    And the Order stores the accepted price snapshot
    And the Reservation is linked to the Order
    And the customer receives the order ID and appropriate status
~~~

Payment timeout example:

~~~gherkin
Scenario: Payment timeout after provider receives request
  Given the Order is awaiting payment outcome
  And the provider may have received the authorization request
  When the system receives no response before timeout
  Then Payment is recorded in an indeterminate or processing state
  And the system does not create a new transaction with a different identity
  And a lookup or retry runs per the idempotency contract
~~~

Acceptance Criteria should avoid vague words like “fast”, “correct”, or “user-friendly” without accompanying observable criteria.

### 7.2. Add Boundary Examples and Rejection Rules

Each major capability needs at least several rejection examples:

- Expired quote.
- Invalid quantity.
- Unauthorized customer action.
- Dispatched Order cannot be cancelled per policy.
- Reservation no longer valid.
- Payment declined.
- Idempotency key reused with a different payload.

Rejection examples clarify whether an error is a domain rejection, authorization failure, validation failure, or technical error.

### 7.3. Acceptance Criteria Do Not Replace Detailed Specifications for All Rules

Some complex rules require decision tables, state transition tables, or policy specifications. For instance, promotion calculation might depend on customer tier, time window, sales channel, and quantity. Use a format matching the complexity while keeping terminology and decisions consistent.

## 8. Building a Testing Strategy from Examples

No single test type can evaluate an entire product. Map each example to the appropriate test layer where behavior can be verified at reasonable cost.

### 8.1. Unit Tests for Value Objects and Aggregates

Verify pure domain rules:

~~~java
@Test
void cannotCancelDeliveredOrder() {
    Order order = TestOrders.delivered();

    assertThrows(
        OrderCannotBeCancelledException.class,
        () -> order.cancel(CancellationReason.customerRequest())
    );
}
~~~

Unit tests must be fast and independent of databases, HTTP, and brokers. They fit invariants, calculations, and state transitions.

### 8.2. Application Tests for Orchestration

Use fake Repositories and fake ports to test use cases:

- Load the right `Order`.
- Invoke domain behavior.
- Save the Aggregate on success.
- Do not emit integration commands when the domain rejects.
- Record commands/events per contract.
- Enforce authorization at boundaries.

These tests do not need to prove SQL correctness; Repository Integration Tests do that.

### 8.3. Repository Integration Tests for Persistence

Use an appropriate database engine to verify:

- Saving and reloading Aggregates.
- Preserving Identity and Value Objects.
- Reconstructing child entities and relationships.
- Constraints and transactions working properly.
- Optimistic locking detecting concurrent writes.
- Accurate queries, sorting, and pagination.

With ORMs, flush and clear the persistence context before verifying rehydration so you do not read cached in-memory objects.

### 8.4. Contract Tests for Context Boundaries

Verify consumers and providers agree on the same contract:

- Required and optional fields.
- Enums and schema versions.
- State semantics.
- Idempotency and correlation.
- Compatibility rules when adding or changing fields.

Contract Tests are especially valuable when two contexts deploy independently.

### 8.5. End-to-End Tests for Critical Flows

E2E tests verify paths through the system close to real users: from API/UI, application, database, and required integrations through to final outcomes.

Do not write E2E tests for every minor branch. Choose high-value flows like successful checkout, payment declined, order cancellation, and refunds. Detailed cases belong in unit, application, and integration tests so the E2E suite stays fast and reliable.

### 8.6. Tests Mapped by Risk and Example

| Example | Unit | Application | Integration | Contract/E2E |
|---|---|---|---|---|
| Total calculation | Money/Price policy | Use case picking quote | Snapshot mapping | Checkout E2E |
| Reserve last unit | Inventory invariant | Reservation workflow | Locks/constraints | Concurrent buying flow |
| Payment timeout | State transition | Retry/lookup policy | Provider adapter | Payment scenario |
| Cancel after dispatch | Cancellation policy | Saga orchestration | Outbox/inbox | Cancel and return flow |
| Duplicate request | Domain idempotency rule if any | Command deduplication | Unique key/store | API retry scenario |

Not every cell requires its own test. The table highlights necessary evidence and prevents blind spots at boundaries.

## 9. Evaluating Test Suite Quality

A large test suite is not automatically valuable if it only tests code structure or misses critical business decisions.

### 9.1. Evaluate Against Examples and Risk

For each critical example, record:

- Does an acceptance example exist?
- Which domain rules protect the outcome?
- Are there unit tests for invariants?
- Are there integration tests for persistence or transactions?
- Are there contract tests for boundaries?
- Are there E2E tests for key journeys?
- Are there metrics/logs to catch post-release defects?

Gaps in this matrix reveal where additional evidence is needed.

### 9.2. Avoid Testing Implementation Details

Tests should not break simply from renaming a private method or restructuring classes when behavior stays intact. Prefer observing via public contracts: return values, state, events, persisted data, and API responses.

Testing exact mock call order can help when ordering is part of the contract. When ordering is purely an internal detail, such assertions make tests brittle.

### 9.3. Use Mutation Testing Selectively

Mutation testing introduces small code changes to check whether tests catch regressions. If removing an important condition leaves every test green, the suite may not protect that rule.

Do not chase a 100% mutation score across the whole codebase. Focus this technique on domain policies, financial calculations, states, and high-impact rules.

### 9.4. Check Test Data and Fixtures

Fixtures need distinct data sufficient to test filters, boundaries, and ordering. Do not reuse a single `Order` for every query test. Fix `Clock` and timestamps when rules depend on time. Construct Aggregates via factories/domain APIs so fixtures do not bypass invariants.

### 9.5. Tests Must Be Repeatable

Verify stability:

- Independent of test execution order.
- No shared mutable state altered by other tests.
- No arbitrary sleeps for synchronization.
- Reasonable timeouts.
- Runnable in CI.
- Explicit management of containers and dependencies.
- Failures output enough context to diagnose.

## 10. Making Architectural Decisions from Evidence

Architectural decisions should address a specific problem, state considered options, trade-offs, and rationale. Never pick a pattern just because it is popular.

### 10.1. Architecture Decision Record Template

A minimal ADR may include:

- **Context:** Problem and business/technical background.
- **Decision:** Chosen option.
- **Alternatives:** Options evaluated.
- **Consequences:** Benefits, costs, risks, and operational obligations.
- **Evidence:** Supporting examples, tests, metrics, or assumptions.
- **Review trigger:** Conditions prompting re-evaluation of the decision.

An ADR is a record of a decision, not a lengthy design document substituting for code and tests.

### 10.2. Example ADR: Modular Monolith Before Microservices

**Context:** Ordering, Pricing, and Inventory currently sit inside one large application. Teams want independent change velocity, yet domain boundaries and data ownership are unverified.

**Decision:** Organize Bounded Contexts into modules with explicit contracts inside a modular monolith first; do not split deployments yet.

**Alternatives:** Keep existing package layout; split immediately into microservices; use modular monolith and re-evaluate after pilot.

**Consequences:**

- Ownership and boundary enforcement can be established without distributed operations overhead.
- Modules share a process and can use internal transactions where appropriate.
- Must prevent direct cross-module access to databases or internal classes.
- Future service extraction will still require clean contracts, data ownership, and consistency design.

**Evidence:** Many current changes touch the same tables and classes; scaling or independent deploy pressure is not yet strong; existing tests do not protect context boundaries.

This decision can be revisited when a context shows clear scaling, deployment, or independent ownership demands.

### 10.3. Example ADR: Outbox for Asynchronous Integration

**Context:** Ordering must publish `OrderPlaced`. If database commit succeeds while publishing fails, consumers miss the event; if published before commit, consumers may process a non-existent Order.

**Decision:** Persist Order and Outbox in the same database transaction; publisher dispatches messages after commit.

**Alternatives:** Publish directly inside transaction; distributed transactions; CDC; Outbox with polling worker.

**Consequences:**

- Eliminates the gap between database commit and publication intent.
- Messages can be sent more than once, so consumers must be idempotent.
- Requires monitoring backlog, retries, and dead-lettering.
- Adds an extra table, worker, and publisher operations.

**Evidence:** Rollback tests prove Order and Outbox commit/abort together; redelivery tests verify safe duplicate handling.

### 10.4. Example ADR: Inventory Consistency

**Context:** Two requests can attempt to buy the final inventory unit concurrently. An eventually consistent read projection is insufficient to decide reservations.

**Decision:** Inventory is the authoritative source for reservations; reserving uses transactions/locking or suitable atomic operations inside Inventory.

**Alternatives:** Ordering reads inventory tables directly; caching; asynchronous count updates without reservations; commanding Inventory.

**Consequences:**

- Ordering never directly edits stock quantities.
- Wait time may occur when calling Inventory.
- Requires idempotency for reservation requests and timeout handling.
- Read models may lag, never substituting for the authoritative source on reservation decisions.

**Evidence:** Concurrency tests confirm only one reservation succeeds for the last unit; contract tests verify reservation outcomes.

## 11. Evaluating Architectural Choices by Trade-Off

Every choice must be judged by outcomes and risks, not tech preferences.

### 11.1. Modular Monolith vs. Microservices?

| Criterion | Modular Monolith | Microservices |
|---|---|---|
| Domain boundaries | Logical separation within one app | Network contracts required |
| Transactions | Simple single-database transactions | Usually needs distributed consistency |
| Deployment | Single unit or a few large units | Independently deployable |
| Operations | Fewer distributed components | Needs observability, retries, service discovery, security |
| Fits when | Boundaries still stabilizing, small/medium teams | Clear ownership and independence needs |

Microservices do not automatically improve a domain model. With wrong boundaries, a system just turns code coupling into network calls.

### 11.2. Synchronous vs. Asynchronous?

| Criterion | Synchronous | Asynchronous |
|---|---|---|
| Response | Immediate result within request if successful | Usually returns accepted/pending |
| Temporal coupling | Caller depends on callee availability | Producer and consumer decoupled in time |
| Consistency | Can read immediate outcome per contract | Usually eventual consistency |
| Failures | Timeouts and errors propagate up call chains | Retries, duplicates, ordering, DLQ |
| Fits | Lookups/decisions needing immediate answers | Long-running workflows or background work |

Do not adopt asynchronous messaging merely to hide a slow API. You must still define pending states, idempotency, and how users observe results.

### 11.3. Single Write Model vs. CQRS Split?

CQRS helps when write and read demands differ substantially in structure, load, or consistency. For small products, one Repository and simple queries suffice. Splitting read models adds projectors, lag, replay, and operational overhead; adopt it only when read benefits outweigh those costs.

### 11.4. Shared Database vs. Separate Databases?

Separate databases per context strengthen ownership and lower coupling, yet complicate migrations, reporting, data replication, and operations. A shared database can still preserve module boundaries if table access is strictly controlled. Never treat database-per-service as a mandatory goal before domain boundaries are clear.

### 11.5. Choose Based on Evidence

For every decision, specify:

- Which outcome improves?
- Which business example proves the need?
- Which tests protect the choice?
- Which metrics demonstrate the system works?
- What new operational costs arise?
- What triggers reconsidering the decision?

If you cannot answer these, the decision may rest too heavily on trends or assumptions.

## 12. Checking Quality Attributes and Operability

Product evaluation checks more than functionality. Quality attributes must tie to concrete usage scenarios and acceptance thresholds.

### 12.1. Reliability

Example: when the Payment provider times out, does the system avoid creating duplicate transactions and still allow status lookup?

Evidence:

- Timeout and retry tests.
- Idempotency keys.
- Outbox/inbox.
- Metrics for retries and pending payments.
- Runbooks for indeterminate transactions.

### 12.2. Performance

Example: does the order history page with 20 rows per page respond within the product's acceptable limits?

Evidence:

- Load tests with representative data.
- Query plans and indexes.
- Projections or pagination if needed.
- p95/p99 latency.
- Query counts and payload sizes.

Do not apply one generic latency target to every endpoint. Set SLOs per journey and impact level.

### 12.3. Security and Privacy

Example: customer A cannot view or cancel customer B's Order simply by swapping Order IDs.

Evidence:

- Object-level authorization tests.
- Audit trails for sensitive actions.
- DTO allowlists.
- Checks for personal data in logs and events.
- Data retention/deletion policies.

### 12.4. Observability

Example: from a single checkout request, can operations trace the linked Order, Reservation, and Payment?

Evidence:

- Cross-context Correlation IDs.
- Structured logs.
- Traces of key calls.
- Workflow status metrics.
- SLO-driven dashboards and alerts.

### 12.5. Evolvability

Example: Pricing changes promotion calculations without Ordering needing to know the new internal structure.

Evidence:

- Contract tests.
- Module dependency rules.
- ADRs and migration plans.
- Tests protecting semantics.
- Number of modules/callers affected in real changes.

## 13. Using Architecture Fitness Functions to Protect Decisions

An architectural decision loses effectiveness if new code continually erodes boundaries. A Fitness Function is an automated check detecting violations of chosen architectural properties.

Examples:

- Ordering must not import Inventory's internal persistence packages.
- Domain modules must not depend on Spring Web or Payment provider SDKs.
- Every integration message must include an event ID and schema version.
- Consumers must have deduplication mechanisms.
- Public APIs must not return JPA Entities directly.
- Modules access data solely through published contracts.

Dependency checks can use ArchUnit:

~~~java
@AnalyzeClasses(packages = "com.example")
class DomainArchitectureTest {

    @ArchTest
    static final ArchRule domainMustNotDependOnSpring =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("org.springframework..");
}
~~~

This rule is illustrative; real packages and policies should be adjusted. Do not forbid dependencies merely for a “clean” diagram on paper. Every rule must protect a meaningful boundary and have a responsible owner.

## 14. Product Evaluation Record and Release Decision

An evaluation session should produce a concise yet traceable record. This record can serve refinement, architecture review, or release readiness.

### 14.1. Product Evaluation Record Template

| Item | Content to Record |
|---|---|
| Capability | Business capability evaluated |
| Outcome | Desired result for users/business |
| Actors | Participating people or systems |
| Examples | Happy path, edge cases, failure cases |
| Domain model | Relevant Entities, Value Objects, Aggregates, Events |
| Context boundary | Contexts owning rules and data |
| Tests | Unit, application, integration, contract, E2E |
| Architecture decisions | ADRs and accepted options |
| Quality attributes | Performance, reliability, security, observability |
| Evidence | Test results, metrics, traces, demos, data |
| Risks | Remaining risks and mitigations |
| Decision | Accept, accept with conditions, defer, or reject |
| Owner | Responsible person and review timing |

### 14.2. Never Hide Critical Risks Behind One Overall Score

Rating scales help compare options, yet a critical security flaw or data loss risk cannot be offset by a high UX score. Separate:

- Mandatory conditions (release gates).
- Qualities improvable post-release.
- Accepted risks.
- Issues requiring release deferral.

### 14.3. Decision Types

- **Accept:** key examples verified with no blocking risks remaining.
- **Accept with conditions:** releasable with clear guardrails, monitoring, or limits.
- **Defer:** needs further evidence, tests, or business decisions.
- **Reject:** solution fails to deliver the outcome or creates unacceptable risk.

Explicitly record who holds authority to accept risk. Technical teams provide analysis, yet do not unilaterally accept business or legal liabilities.

## 15. End-to-End Evaluation Practice Process

A repeatable process for every capability:

1. **Choose outcome.** Describe what users or the business need to achieve.
2. **Select a business slice.** Scope actors, triggers, data, and participating systems.
3. **Write concrete examples.** Cover happy paths, edge cases, failures, and duplicate actions.
4. **Align Ubiquitous Language.** Clarify ambiguous terms and similar-looking states.
5. **Model the domain.** Identify Entities, Value Objects, Aggregates, invariants, and Domain Events.
6. **Define Bounded Contexts.** Document ownership, contracts, and the Context Map.
7. **Write Acceptance Criteria.** Use Given–When–Then or decision tables as appropriate.
8. **Map examples to tests.** Select unit, application, integration, contract, and E2E tests by risk.
9. **Produce ADRs.** Document context, decision, alternatives, consequences, and evidence.
10. **Evaluate quality attributes.** Reliability, performance, security, observability, and evolvability.
11. **Run tests and collect evidence.** Link test results, metrics, and traces to each example.
12. **Assess remaining risks.** Separate blockers, accepted risks, and follow-ups.
13. **Make a decision.** Accept, accept with conditions, defer, or reject.
14. **Monitor post-release.** Compare outcomes against baseline and revisit ADRs when triggers fire.

## 16. Comprehensive Example: Evaluating the Checkout Capability

Suppose the product is preparing to release a new checkout supporting promotions and asynchronous payments.

### 16.1. Outcome and Examples

Outcome: customers place orders with transparent pricing, without overselling inventory, and with visibility into payment status.

Examples to verify:

- Valid quote and successful reservation.
- Quote expires before confirmation.
- Two customers reserve the last unit simultaneously.
- Payment times out after provider received the request.
- Client retries with the same idempotency key.
- Order cancelled after reservation was created.
- Payment captured, yet notification to Ordering arrives late.

### 16.2. Domain and Contexts

- Pricing owns quotes and promotion policies.
- Inventory owns reservations.
- Payment owns transaction status.
- Ordering owns order lifecycle.
- Checkout Application Use Case orchestrates steps per agreed policies.

Each context keeps its own model and contracts. Ordering never directly edits Inventory or Payment tables.

### 16.3. Test Evidence

| Risk | Required Test | Result to Prove |
|---|---|---|
| Price miscalculation | Price Policy unit test | Accurate totals and rounding |
| Overselling stock | Inventory concurrency integration test | Only valid reservation created |
| Duplicate orders | Application/integration idempotency test | Same key creates no new transaction |
| Indeterminate payment | Adapter contract test | Retry/lookup obeys provider contract |
| Redelivered messages | Consumer integration test | Duplicates handled safely |
| Mid-workflow cancellation | Saga test | Correct state and compensating actions |
| Customer views order too early | E2E/UX test | Pending status communicated clearly |

### 16.4. Architectural Decisions

ADRs might choose:

- Modular boundaries between contexts before splitting deployments.
- Inventory holds reservations using atomic operations.
- Outbox for events from Ordering.
- Payment adapter uses idempotency keys and `UNKNOWN`/`PENDING` states.
- Saga tracks asynchronous steps.
- Query models may lag, yet checkout response returns clear command outcomes.

These choices must be validated through tests and operations. If traffic volume or independent deployment needs shift, ADRs can be revisited.

### 16.5. Release Decision

Do not look solely at all tests passing. Release review checks:

- Do high-risk examples have suitable tests?
- Are cross-context contracts compatible?
- Are metrics ready for reservations, pending payments, and duplicate requests?
- Is there a runbook for indeterminate payments?
- Is there a rollback plan or feature flag for the new checkout?
- Does the support team understand the new states?

If payment timeouts lack a status lookup path and can create duplicate transactions, that is a blocker to fix before scaling traffic—even if the happy path works smoothly.

## 17. Common Mistakes

**Evaluating by feature count.** Many features do not prove the product delivers outcomes. Evaluate by jobs users complete and measurable results.

**Writing only happy paths.** Concurrency bugs, timeouts, duplicates, and intermediate states often cause major impact. Add risk-based boundary examples.

**Writing tests after coding without business examples.** Tests easily confirm current implementation rather than true requirements. Use concrete examples as the source for acceptance criteria and tests.

**Sharing one Status enum across multiple contexts.** States carry different semantics and lifecycles. Define separate models and map via contracts.

**Using E2E for everything.** E2E tests are slow and hard to diagnose. Distribute testing by boundary and risk.

**Mocking every dependency in Integration Tests.** Tests stop verifying real persistence or contracts. Use suitable databases, brokers, or provider simulators where needed.

**Choosing microservices just to scale.** Split services when ownership, contracts, and independence are clear; otherwise, a modular monolith can be a sensible step.

**Using events for every interaction.** Eventual consistency and message operations carry costs. Choose synchronous or asynchronous based on business requirements.

**Writing ADRs without trade-offs.** Decisions lacking consequences and revisit triggers quickly lose meaning. Document alternatives and review triggers.

**Equating green tests with a safe release.** Tests cannot cover every risk. Combine tests with metrics, monitoring, runbooks, and remaining-risk assessment.

**Not measuring post-release outcomes.** Without comparing against a baseline, the team never knows whether architectural decisions improved the product. Track agreed indicators.

## 18. Integrated Evaluation Checklist

**Outcomes and Examples**

- Does the outcome describe value for users/business?
- Are actors and triggers clear?
- Are happy paths, edge cases, failure cases, and duplicate requests covered?
- Are results observable and measurable?
- Have domain experts confirmed semantics?

**Domain and Contexts**

- Is Ubiquitous Language aligned per context?
- Do Entities, Value Objects, and Aggregates have clear invariants?
- Do Domain Events describe facts that happened?
- Does each context own its data and rules?
- Does the Context Map show important contracts and dependencies?

**Testing**

- Do invariants have Unit Tests?
- Do use cases have Application Tests?
- Do persistence and transactions have Integration Tests?
- Do context boundaries have Contract Tests?
- Do critical flows have E2E tests?
- Do tests cover duplicates, concurrency, and timeouts where applicable?
- Are tests stable and runnable in CI?

**Architectural Decisions**

- Are problems and context clearly described?
- Have alternatives and trade-offs been weighed?
- Do decisions have evidence from examples/tests/metrics?
- Are consistency, transactions, and failure handling defined?
- Are review triggers and owners assigned?
- Do fitness functions guard critical boundaries?

**Release and Operations**

- Are release gates distinguished from accepted risks?
- Are baselines and outcome metrics in place?
- Are appropriate logs, traces, correlation IDs, and alerts ready?
- Are runbooks, retries, rollbacks, or feature flags prepared if needed?
- Do support teams and users understand new states?
- Is a post-release review scheduled?

## 19. Conclusion

Evaluating a product with DDD requires linking business examples, tests, and architectural decisions into one chain of evidence. Concrete examples clarify what users need and which rules must be protected. Ubiquitous Language and Bounded Contexts establish models and ownership. Multi-layered tests prove behaviors and contracts run accurately. ADRs explain trade-offs and why the system is structured as it is.

No single architecture or test suite fits every product. Modular monoliths, microservices, synchronous calls, event-driven workflows, CQRS, or a simple Repository can all be right if they solve confirmed problems at acceptable cost. What matters is tying every choice to outcomes, risk examples, test evidence, and operability.

A good evaluation session ends with a clear decision: what has been proven, what remains a hypothesis, which risks are accepted, who is accountable, and when to revisit. That turns DDD from mere class organization into a discipline helping teams understand products, protect rules, and make evidence-based architectural decisions.
