# Protecting Legacy Behavior with Tests Before Refactoring

When migrating a running system toward a cleaner model, the greatest risk is usually not rewriting a class or changing a framework. The risk is accidentally changing behavior that users, data, or other systems depend on.

In a legacy system, many business rules may be scattered across services, SQL, mappers, batch jobs, controllers, or conditions that no documentation fully describes. Before refactoring, the development team needs to establish an evidence layer of existing behavior. Testing at this stage primarily aims to capture and protect observed behavior so that internal structure can later be changed with higher confidence.

In Domain-Driven Design, this work is especially valuable when the legacy system obscures the domain model. Tests help uncover the rules actually in force, implicit invariants, terms used in code, and points where bounded contexts interact. As the new model gradually emerges, the initial tests serve as evidence that the transition preserves the behaviors that must be kept.

## Learning Objectives

After this article, you will be able to:

- distinguish behavior that must be protected from implementation details that should remain free to change;
- write characterization tests for a system that lacks reliable test coverage;
- use Golden Master or Approval Tests when outputs have large structures;
- control time, randomness, and external dependencies so tests are stable;
- identify seams to introduce tests into a legacy system without rewriting everything;
- use tests to uncover invariants and domain rules before refactoring;
- break migration into small, verifiable steps;
- recognize when a test is locking down implementation rather than protecting behavior.

## Why Test Before Refactoring?

Refactoring changes a program's structure while intending to preserve its behavior. Without evidence of current behavior, "preserving behavior" is merely an assumption.

For example, an order pricing system might currently apply:

1. customer-tier discounts;
2. free shipping when the discounted total exceeds a threshold;
3. per-line rounding before summing;
4. skipping discontinued products;
5. recording the pricing timestamp in the store's timezone.

Business documentation might only state "calculate price and discount". The legacy code holds the details that actually determine the result. If logic is moved to `Order`, `Money`, `DiscountPolicy`, and `ShippingPolicy` without measuring old outputs, a small change in rounding order could miscalculate thousands of transactions.

Pre-migration testing creates a baseline:

~~~text
Observed behavior today
            |
            v
     Characterization tests
            |
            v
      Step-by-step refactor
            |
            v
  Tests still preserve behavior
~~~

This baseline does not assert that the legacy system is business-correct. It records what the system currently does. Deciding whether a behavior is right, wrong, or needs to change is a separate business decision.

## Behavior and Implementation Are Two Different Things

A good migration test usually describes what a caller can observe:

| Aspect | Should protect | Should not lock down |
|---|---|---|
| Result | return values, states, business errors | local variable names |
| Rules | conditions, limits, invariants | specific `if` structure |
| Side effects | created records, emitted events | private methods |
| Communication | HTTP/message contracts | internal frameworks |
| Data | fields meaningful to callers | meaningless field ordering |
| Time | observable business timestamps | how the system clock is retrieved |
| Persistence | data that must exist | exact SQL if SQL is not a contract |

For example, if the system returns `total = 900000`, the test should verify the total amount and related rules. A test relying on `LegacyOrderService` calling `calculateDiscount` before `calculateShipping` can become an obstacle when structure changes.

A useful rule of thumb is to ask:

> If we replaced the implementation with a completely different one while callers still receive the same results and side effects, would this test still need to change?

If the answer is yes, the test may be coupled too tightly to implementation.

## What Is a Characterization Test?

A Characterization Test is a test written to describe the actual behavior of the current system. It is typically used when it is not fully known what the system does or when documentation is unreliable.

Basic process:

1. pick a callable entry point;
2. provide realistic or representative inputs;
3. run the current code;
4. observe outputs and side effects;
5. record the results as assertions;
6. re-run to confirm stability;
7. only then begin refactoring.

Test names can reflect the observed behavior:

~~~java
@Test
void customerWithGoldTierReceivesTheExistingDiscount() {
    var order = orderOf(
        line("BOOK", 2, money("100000")),
        line("PEN", 1, money("20000"))
    );

    var result = legacyService.calculate(order, goldCustomer());

    assertThat(result.total()).isEqualByComparingTo(money("192000"));
}
~~~

Here, what matters is that `192000` was observed from the current system and confirmed as behavior to preserve. Do not invent expected values based on a new implementation and call that a characterization test.

## First Define the Behavior Scope

A large system should not be locked down all at once. Choose a valuable flow and limit its scope:

~~~text
HTTP / Message
      |
      v
Application entry point
      |
      +----> Domain logic
      |
      +----> Repository
      |
      +----> External service
      |
      v
Observable result
~~~

The initial scope should have:

- an important business capability;
- reproducible inputs;
- observable outputs;
- verifiable side effects;
- acceptable execution time;
- as few external dependencies as possible.

For example, in a billing system, you can start with "mark overdue invoice" rather than trying to test the entire billing module.

## Preflight Before Creating a Baseline

Before writing tests, answer a few questions:

| Question | Purpose |
|---|---|
| What is the entry point? | identify the seam |
| Where do inputs come from? | build fixtures |
| Which outputs are meaningful? | choose assertions |
| What side effects exist? | capture contracts |
| Does time affect behavior? | fix the clock |
| Does randomness affect output? | inject source |
| Is there a database? | decide test level |
| Are there HTTP/broker/files? | isolate or use real adapters |
| Are there special business errors? | create dedicated cases |
| Which behaviors are confirmed by business? | distinguish behavior to preserve |

You do not need to know the whole codebase before starting. However, you need to understand one use case's path well enough to know what assertions are measuring.

## Choose Seams to Introduce Tests into Legacy Systems

A seam is a point where you can alter inputs, dependencies, or invocation without editing too much code.

Common seams:

- public methods of an application service;
- HTTP endpoints;
- command handlers;
- message consumers;
- existing repository interfaces;
- gateways to external services;
- factories;
- clocks or time providers;
- file or database adapters.

For example, if legacy code accepts a `Clock`, fixing time is straightforward:

~~~java
var clock = Clock.fixed(
    Instant.parse("2026-01-15T10:00:00Z"),
    ZoneOffset.UTC
);

var service = new LegacyInvoiceService(repository, clock);
~~~

If the code does not yet have a seam, do not rush to rewrite everything. Create a small, purposeful seam, then record behavior across that seam.

## Example: Protecting Invoice Closing Behavior

Suppose the legacy system has this service:

~~~java
public final class LegacyInvoiceService {
    private final InvoiceRepository repository;
    private final Clock clock;

    public LegacyInvoiceService(
        InvoiceRepository repository,
        Clock clock
    ) {
        this.repository = repository;
        this.clock = clock;
    }

    public InvoiceResult close(String invoiceId) {
        var invoice = repository.find(invoiceId);

        if (invoice == null) {
            throw new InvoiceNotFound(invoiceId);
        }

        if (invoice.isClosed()) {
            return InvoiceResult.alreadyClosed(invoiceId);
        }

        var closedAt = LocalDateTime.now(clock);
        repository.markClosed(invoiceId, closedAt);

        return InvoiceResult.closed(invoiceId, closedAt);
    }
}
~~~

Before moving logic into an `Invoice` aggregate, lock down meaningful behaviors:

- missing invoice throws an error;
- already closed invoice is not closed again;
- open invoice is closed exactly once;
- closing timestamp comes from the application clock;
- repository receives the right identifier and timestamp.

A characterization test can start like this:

~~~java
@Test
void openInvoiceIsClosedAtTheCurrentBusinessTime() {
    var repository = new InMemoryInvoiceRepository(
        openInvoice("INV-001")
    );
    var clock = Clock.fixed(
        Instant.parse("2026-01-15T10:00:00Z"),
        ZoneOffset.UTC
    );
    var service = new LegacyInvoiceService(repository, clock);

    var result = service.close("INV-001");

    assertThat(result.status()).isEqualTo(CLOSED);
    assertThat(result.closedAt())
        .isEqualTo(LocalDateTime.of(2026, 1, 15, 10, 0));
    assertThat(repository.find("INV-001").isClosed()).isTrue();
}
~~~

This test protects the observable contract. Afterward, the invariant "an invoice can only be closed once" can be moved into the aggregate without having to keep the service's structure.

## Test Edge Branches Before Refactoring

A good baseline does not contain only the happy path. Edge branches often hold the most implicit rules.

Example:

~~~java
@Test
void missingInvoiceIsRejected() {
    var repository = new InMemoryInvoiceRepository();
    var service = new LegacyInvoiceService(repository, fixedClock());

    assertThatThrownBy(() -> service.close("MISSING"))
        .isInstanceOf(InvoiceNotFound.class);
}

@Test
void alreadyClosedInvoiceRemainsClosed() {
    var repository = new InMemoryInvoiceRepository(
        closedInvoice("INV-002", at("2026-01-10T09:00:00"))
    );
    var service = new LegacyInvoiceService(repository, fixedClock());

    var result = service.close("INV-002");

    assertThat(result.status()).isEqualTo(ALREADY_CLOSED);
    assertThat(repository.find("INV-002").closedAt())
        .isEqualTo(LocalDateTime.of(2026, 1, 10, 9, 0));
}
~~~

Such tests help uncover an invariant before it is brought into the domain model:

~~~text
Invoice
  |
  +-- status OPEN
  |      |
  |      +-- close() --> CLOSED
  |
  +-- status CLOSED
         |
         +-- close() --> unchanged / reports ALREADY_CLOSED
~~~

## When Outputs Are Large: Golden Master

Some systems produce very large outputs, for example:

- multi-thousand-line reports;
- complex JSON;
- calculation results with many fields;
- export files;
- HTML;
- responses from an old engine.

Writing individual assertions for each field can be laborious and miss changes. Golden Master is a technique of saving accepted output as a baseline and comparing new outputs against that baseline.

Example:

~~~java
@Test
void pricingOutputMatchesGoldenMaster() {
    var input = loadFixture("pricing-order.json");

    var actual = legacyPricingService.calculate(input);
    var expected = loadGoldenMaster("pricing-order.result.json");

    assertThat(normalize(actual))
        .isEqualTo(normalize(expected));
}
~~~

Golden Master is useful when the first goal is knowing "does the new system differ from the old system?". However, matching output alone does not prove the output is business-correct.

There should be a review step:

~~~text
Current output
      |
      v
Business review
      |
      +----> behavior to preserve
      |
      +----> behavior to change
~~~

If business confirms an old behavior is a bug and the migration intentionally fixes it, the baseline should not become a blocker. Tests must be updated alongside the business decision.

## Approval Tests and Snapshots

Approval Testing fits when you need to review a large output as a file or snapshot. For instance, a pricing result might be stored as:

~~~text
test-fixtures/
  pricing/
    order-001.input.json
    order-001.approved.json
~~~

When code changes:

1. the test generates new output;
2. the tool compares the new output against the approved file;
3. the diff shows the exact changes;
4. the team decides whether the changes are acceptable;
5. only after review is the approved file updated.

Do not automatically update snapshots in CI and treat tests as passing. If snapshots are always overwritten, they no longer protect behavior.

## Protect Side Effects

Return values are not the only behavior. A use case may:

- save an aggregate;
- emit a domain event;
- send a command;
- create an invoice;
- update state;
- call a payment gateway;
- write an audit log.

A migration test should identify which side effects are contracts.

Example:

~~~java
@Test
void closingInvoicePersistsTheNewStateAndPublishesEvent() {
    var repository = new RecordingInvoiceRepository(openInvoice("INV-003"));
    var events = new RecordingEventPublisher();
    var service = new LegacyCloseInvoiceService(
        repository,
        events,
        fixedClock()
    );

    service.close("INV-003");

    assertThat(repository.savedIds()).containsExactly("INV-003");
    assertThat(events.events())
        .extracting(DomainEvent::type)
        .containsExactly("InvoiceClosed");
}
~~~

If event ordering is not a contract, do not assert ordering. If downstream systems depend on order, ordering becomes a behavior that must be captured.

## Time Is a Dependency

Code calling `now` directly often produces flaky tests:

~~~java
var due = LocalDate.now().plusDays(30);
~~~

If migrated logic depends on the current date, inject `Clock` as a dependency:

~~~java
public final class DueDatePolicy {
    private final Clock clock;

    public DueDatePolicy(Clock clock) {
        this.clock = clock;
    }

    public LocalDate dueDate() {
        return LocalDate.now(clock).plusDays(30);
    }
}
~~~

Test:

~~~java
var clock = Clock.fixed(
    Instant.parse("2026-02-01T00:00:00Z"),
    ZoneOffset.UTC
);

assertThat(new DueDatePolicy(clock).dueDate())
    .isEqualTo(LocalDate.of(2026, 3, 3));
~~~

In migration, turning `Clock` into a dependency is a small structural change with high value: it creates a seam to capture time-dependent behavior.

## Timezones Are Also Behavior

Do not treat timezones as a technical detail if the business uses local dates.

Example:

~~~java
var zone = ZoneId.of("Asia/Ho_Chi_Minh");
var localDate = instant.atZone(zone).toLocalDate();
~~~

If the legacy system determines "business date" according to the branch's timezone, tests must lock down that timezone. Switching to UTC merely for convenience can alter business dates.

A good test makes both `instant` and `zone` explicit:

~~~java
@Test
void businessDateUsesBranchTimezone() {
    var instant = Instant.parse("2026-01-31T17:30:00Z");
    var zone = ZoneId.of("Asia/Ho_Chi_Minh");

    assertThat(instant.atZone(zone).toLocalDate())
        .isEqualTo(LocalDate.of(2026, 2, 1));
}
~~~

## Random Data

Randomness also needs a seam when system output depends on it.

Instead of:

~~~java
var token = UUID.randomUUID().toString();
~~~

wrap the dependency:

~~~java
public interface IdGenerator {
    UUID nextId();
}
~~~

In a characterization test:

~~~java
var ids = new FixedIdGenerator(
    UUID.fromString("00000000-0000-0000-0000-000000000001")
);
~~~

This does not mean all random values must be fixed in production. Only inputs that create differences in test behavior need to be controlled.

## Database: Choose the Right Testing Level

If application service tests always hit a real database, the baseline can become slow and hard to reproduce. Yet if the database is replaced with fakes in every case, SQL, transaction, or mapping behavior may be missed.

Split them:

~~~text
Application characterization
        |
        +--> fake/in-memory dependency
        |
        +--> adapter integration test
                    |
                    +--> real DB
                    +--> real schema
                    +--> real transaction
~~~

Characterization tests protect use case behavior. Integration tests protect adapters and database contracts.

A migration can start with an in-memory repository to understand service behavior, then add integration tests for important queries.

## HTTP and External Services

If the legacy system calls a payment gateway, shipping provider, or identity service, distinguish two types of behavior:

1. application behavior when the gateway returns a given result;
2. the actual contract between the adapter and the gateway.

For example, an application test can use a fake:

~~~java
var payment = new FakePaymentGateway(
    PaymentResult.approved("PAY-001")
);
~~~

Then the adapter has separate integration or contract tests verifying real requests/responses against the real system or a contract environment.

Do not turn the entire application characterization suite into tests depending on the public Internet. Tests will be unstable and failures hard to diagnose.

## Messages and Events

In event-driven systems, behavior can be the emitted messages.

Example:

~~~java
@Test
void approvingPaymentPublishesTheExistingEventContract() {
    var publisher = new RecordingPublisher();
    var service = new LegacyPaymentService(repository, publisher);

    service.approve("PAY-001");

    assertThat(publisher.messages())
        .singleElement()
        .satisfies(message -> {
            assertThat(message.type()).isEqualTo("PaymentApproved");
            assertThat(message.paymentId()).isEqualTo("PAY-001");
        });
}
~~~

If external consumers depend on the event's schema, fields, and semantics, that is a contract to protect during migration.

In DDD, domain events are usually part of the model. However, a legacy system may be publishing integration events directly from an application service. Do not assume the two event types share the same contract just because their names look similar.

## From Characterization Tests to the Domain Model

Once multiple tests are stable, read them as a source of domain insight.

Example:

~~~text
Test: closeOpenInvoice
Test: closeAlreadyClosedInvoice
Test: closeMissingInvoice
Test: closeInvoiceAtBranchLocalTime
~~~

From this you can recognize:

- `Invoice` has a lifecycle;
- `OPEN` and `CLOSED` are meaningful states;
- `close` is a domain operation;
- closing time belongs to behavior;
- missing invoice and already-closed invoice are two distinct cases.

This is where DDD gains concrete data to shape the model. Aggregates should not be designed merely from table names. Invariants observed in behavior help determine what belongs inside the aggregate boundary.

## An Example Moving from Procedural Service to Aggregate

Suppose the old service is:

~~~java
public void closeInvoice(String id) {
    var row = invoiceTable.find(id);

    if (row.status().equals("OPEN")) {
        invoiceTable.updateStatus(id, "CLOSED");
        eventBus.publish(new InvoiceClosedEvent(id));
    }
}
~~~

After characterization tests, it can be refactored incrementally into:

~~~java
public final class Invoice {
    private InvoiceStatus status;

    public void close() {
        if (status == InvoiceStatus.CLOSED) {
            throw new InvoiceAlreadyClosed();
        }
        status = InvoiceStatus.CLOSED;
    }
}
~~~

New application service:

~~~java
public void closeInvoice(InvoiceId id) {
    var invoice = repository.get(id);
    invoice.close();
    repository.save(invoice);
    publisher.publish(new InvoiceClosed(id));
}
~~~

Old characterization tests become a safety net while logic moves into the domain model.

Importantly, not every test has to stay in the exact same location. Once behavior has moved into the domain model, tests can be restructured to test the aggregate directly, provided behavior remains fully protected.

## Step-by-Step Refactoring

A safe sequence of changes can be:

~~~text
1. Characterize behavior
        |
2. Fix dependencies
        |
3. Create seams
        |
4. Extract pure logic
        |
5. Move invariants into domain objects
        |
6. Swap persistence adapters
        |
7. Verify integration contracts
        |
8. Remove legacy code
~~~

After each step, run baseline tests. If a test fails, first determine:

- whether the behavior changed intentionally;
- whether the test is wrong or the new implementation is wrong;
- whether an external dependency changed;
- whether the test depends on unstable time or data.

Do not edit expected values just to make tests green unless there is a decision that the new behavior is the desired behavior.

## When Baseline Tests Fail

A failure during migration is a signal to investigate.

~~~text
Test failed
   |
   +--> Different input?
   |
   +--> Different environment?
   |
   +--> Different external dependency?
   |
   +--> New implementation wrong?
   |
   +--> Old behavior redefined?
~~~

If the new behavior is approved by the business, update the test and document the reason in the change. If no decision has been made yet, keep the old baseline to avoid losing information.

## Do Not Blindly Turn Bugs into Contracts

Characterization tests record current behavior. That does not mean every current behavior must be kept.

Example:

~~~text
Legacy system:
  if amount is negative -> still saves transaction

Business:
  this is a bug and must be blocked

Migration:
  existing test records old behavior
  |
  +--> business decision confirms fix needed
  |
  +--> test is updated to the new expected behavior
~~~

Differences must be decided deliberately. The danger is an unintended behavior change that no one notices.

## Testing Critical Invariants

In DDD, an invariant is something that must always hold true within a model scope.

Examples for an order:

- total amount is non-negative;
- order lines must have positive quantities;
- a paid order cannot return to unpaid status;
- a payment cannot be captured twice;
- line currencies must match the order.

Characterization tests help locate existing invariants:

~~~java
@Test
void paidOrderCannotBePaidAgain() {
    var order = paidOrder("ORD-001");

    var result = legacyPaymentService.pay(order);

    assertThat(result.status()).isEqualTo(ALREADY_PAID);
}
~~~

Then the invariant can be moved into the aggregate:

~~~java
public void pay(Payment payment) {
    if (status == OrderStatus.PAID) {
        throw new OrderAlreadyPaid();
    }
    status = OrderStatus.PAID;
}
~~~

After refactoring, the test can sit closer to the domain model, while preserving business meaning.

## Tests and Bounded Contexts

A legacy system often uses the same word with different meanings in different areas.

For example, `Customer` may appear in:

~~~text
Sales Context
  Customer = buyer and commercial credit limit

Billing Context
  Customer = invoice recipient and tax info

Support Context
  Customer = contact person and support history
~~~

Characterization tests per use case help avoid creating a giant `Customer` model serving every context.

If Sales tests only need `customerId`, `creditLimit`, and `tier`, that is evidence for a concrete contract. Billing may have a different contract.

## Context Maps and Migration

When replacing a legacy context, integration tests can act as evidence for the relationship between the old context and the new context.

~~~mermaid
flowchart LR
    SalesOld[Legacy Sales] -->|CustomerId + OrderPlaced| Billing[Billing]
    SalesNew[New Sales] -->|CustomerId + OrderPlaced| Billing
    SalesNew -. contract tests .-> SalesOld
~~~

The goal is not to keep the old implementation forever. The goal is to know which contracts must be preserved during transition.

## Anti-Corruption Layer and Testing

When the new system has a different model from the old system, an Anti-Corruption Layer can translate between the two models.

~~~text
Legacy Model
    |
    v
Legacy Adapter
    |
    v
Anti-Corruption Layer
    |
    v
New Domain Model
~~~

ACL tests should focus on mapping:

~~~java
@Test
void legacyCustomerIsMappedToNewCustomerContract() {
    var legacy = new LegacyCustomer(
        "C-001",
        "GOLD",
        "ACTIVE"
    );

    var customer = mapper.map(legacy);

    assertThat(customer.id()).isEqualTo(new CustomerId("C-001"));
    assertThat(customer.tier()).isEqualTo(CustomerTier.GOLD);
    assertThat(customer.status()).isEqualTo(CustomerStatus.ACTIVE);
}
~~~

If mapping changes unintentionally, tests will detect it before bad data leaks into the new context.

## Contract Tests for Adapters

An adapter needs its own contract tests when communicating with another system.

Example:

~~~java
@Test
void paymentGatewaySendsTheRequiredContract() {
    var request = paymentAdapter.toRequest(
        new PaymentCommand("PAY-001", money("100000"))
    );

    assertThat(request.paymentId()).isEqualTo("PAY-001");
    assertThat(request.amount()).isEqualTo(100000);
    assertThat(request.currency()).isEqualTo("VND");
}
~~~

If the provider offers a contract testing environment, real request/response pairs can be tested at the adapter layer. Application characterization tests do not need to know the provider's exact JSON.

## Tests That Can Hurt During Migration

Some tests create a false sense of security while actually making refactoring harder.

### Testing Private Methods

~~~java
assertThat(service.calculateInternalDiscount(...))
    .isEqualTo(...);
~~~

If `calculateInternalDiscount` is only an implementation detail, this test locks down structure. Test the behavior of the public use case instead.

### Testing Internal Call Ordering

~~~java
inOrder.verify(service).stepA();
inOrder.verify(service).stepB();
~~~

Ordering should only be checked when callers genuinely care about that order.

### Mocking Every Dependency

A test with too many mocks may verify implementation rather than behavior:

~~~text
mock A
mock B
mock C
mock D
    |
    v
verify 17 calls
~~~

If a refactor changes structure without changing business results, tests of this kind often break in droves.

### Auto-Updating Snapshots

If a test fails and a tool automatically writes the new output as the snapshot, the baseline loses its purpose.

### Tests Depending on Real Time

Tests may pass when run normally yet fail across day, month, or timezone boundaries.

## Reducing Flakiness

A baseline must be stable enough for failures to be meaningful.

Common sources of flakiness include:

- current time;
- machine timezone;
- random UUIDs;
- `HashMap` iteration order;
- shared database data;
- network calls;
- retries;
- thread scheduling;
- temporary files;
- environment variables.

Mitigation strategies:

| Source | How to control |
|---|---|
| Clock | inject `Clock` |
| Random | inject generator |
| Timezone | pass `ZoneId` |
| UUID | fixed generator in tests |
| Database | isolated fixtures and transactions |
| HTTP | fake or contract test |
| Message broker | test adapter separately |
| Concurrency | test invariants at appropriate boundary |
| File | isolated temporary directory |

A migration test that fails randomly is not a reliable baseline.

## Test Fixtures

Fixtures should describe business scenarios:

~~~text
fixtures/
  invoice/
    open-invoice.json
    closed-invoice.json
    overdue-invoice.json
    missing-customer.json
~~~

Fixture names should help readers understand the scenario. Avoid giant fixtures where it is unclear which fields matter.

A good fixture can be reused across characterization tests and integration tests when both need the same business scenario.

## Golden Master for Batches

For batches processing many records, you can record:

~~~text
Input dataset
      |
      v
Legacy batch
      |
      v
Golden output
~~~

Once the new implementation exists:

~~~text
Input dataset
      |
      +----> Legacy batch ----> old output
      |
      +----> New batch -------> new output
                                   |
                                   v
                              diff report
~~~

Diffs should be normalized if there are fields without business meaning, such as generated timestamps or execution IDs.

Example:

~~~java
String normalize(BatchResult result) {
    return result.items().stream()
        .map(this::removeExecutionMetadata)
        .sorted(comparing(Item::businessId))
        .map(this::serialize)
        .collect(joining("\n"));
}
~~~

Sorting is reasonable if output ordering is not a contract. If order has meaning, do not normalize by sorting.

## Comparing Outputs Meaningfully

Not all differences carry the same severity.

~~~text
Difference
   |
   +--> business field changed
   |       -> investigate
   |
   +--> timestamp changed
   |       -> normalize if non-contract
   |
   +--> generated id changed
   |       -> deterministic generator
   |
   +--> field order changed
           -> ignore only if order is non-semantic
~~~

A good normalization layer needs clear rules. Do not normalize so broadly that business changes are masked.

## Tested Migration Process

A practical process:

### Step 1: Pick a use case

Choose a valuable flow and limit scope.

### Step 2: Record behavior

Run the current system with representative scenarios.

### Step 3: Confirm baseline

Review expected results with people who understand the business when needed.

### Step 4: Write characterization tests

Turn confirmed results into automated tests.

### Step 5: Stabilize dependencies

Fix clock, randomness, fixtures, and necessary external boundaries.

### Step 6: Create seams

Extract dependencies behind interfaces or adapters as needed for testability.

### Step 7: Refactor in small steps

Keep each change small enough that failures are easy to trace.

### Step 8: Run baseline

Confirm behavior remains unchanged.

### Step 9: Move domain behavior

Bring invariants and business rules into the appropriate entity, value object, or aggregate.

### Step 10: Verify integration

Verify database, HTTP, broker, and persistence contracts at the adapter layer.

### Step 11: Remove old code

Delete the legacy implementation only after the new path has sufficient evidence.

## Commit-by-Commit Migration Example

A reviewable commit sequence:

~~~text
commit 1: add characterization tests for closing invoices
commit 2: introduce Clock seam
commit 3: extract Invoice state transition
commit 4: introduce Invoice aggregate
commit 5: move repository mapping to adapter
commit 6: add integration test for persistence
commit 7: switch application service to new aggregate
commit 8: remove legacy close implementation
~~~

Each commit answers a concrete question. When a failure occurs, the investigation scope is smaller.

## Test Pyramid in System Migration

Do not use a single test type for every goal.

~~~text
              /\
             /  \
            / E2E \
           /------\
          / Adapter\
         / Contract \
        /-------------\
       / Use Case Tests \
      /-------------------\
     / Domain Unit Tests   \
    /_______________________\
~~~

Depending on the system, proportions may vary. The core idea is:

- domain logic should have fast tests;
- application behavior should have tests across use case boundaries;
- adapters need integration/contract tests;
- E2E covers only critical flows.

Characterization tests can sit at multiple layers. Place them at the layer that observes important behavior at reasonable cost.

## When Should E2E Be Used?

E2E is useful to verify a flow from entry point to real output:

~~~text
HTTP
  |
Application
  |
Domain
  |
DB
~~~

However, using E2E for all characterization makes the baseline slow and hard to diagnose. If an E2E test fails, you may not know whether the bug is in the controller, application service, domain logic, mapping, or database.

Use E2E for a few critical behaviors, while placing most of the baseline at boundaries with clearer signals.

## When Is Testing Against a Real Database Necessary?

If behavior depends on:

- unique constraints;
- transaction isolation;
- triggers;
- SQL aggregation;
- locking;
- database functions;
- ORM mapping;
- index-dependent queries;

then a fake repository is not enough evidence. Integration tests with an appropriate database are required.

For example, the invariant "two invoices cannot have the same external reference" may be enforced via a unique constraint. Domain tests can protect the business rule, while persistence tests must prove the real database also enforces the constraint.

## Transactions and Migration

A use case may require:

~~~text
save aggregate
   +
publish outbox event
~~~

If both actions must be atomic, characterization tests should check observable behavior at an appropriate level. Then integration tests verify the transaction boundary.

If the system uses Transactional Outbox:

~~~text
Application
    |
    v
Transaction
  +------------------+
  | aggregate update |
  | outbox insert    |
  +------------------+
            |
            v
      Outbox publisher
~~~

Tests should not merely verify that `publisher.publish` was called. Test the persistence contract that the event is stored in the same transaction if that is a system invariant.

## Testing Concurrency During Migration

Some behaviors only appear under concurrency:

- two concurrent payment requests;
- two workers picking up the same job;
- two transactions updating the same aggregate.

Example:

~~~text
Request A ----\
               +--> same Invoice --> only one capture succeeds
Request B ----/
~~~

If an invariant relies on database locking or optimistic versioning, single-threaded unit tests are insufficient. Integration or concurrency tests at the appropriate boundary are needed.

Characterization here can start from an observed incident or scenario, then be turned into a reproducible test.

## From Tests to Ubiquitous Language

Test names can help uncover domain language:

~~~text
closeInvoice
markOverdue
capturePayment
reserveStock
releaseReservation
approveCredit
~~~

If the code has similar-sounding names with different semantics, tests help clarify them.

Example:

~~~text
cancelOrder != rejectOrder
expireReservation != releaseReservation
authorizePayment != capturePayment
~~~

Do not merge them just because they all modify a status field.

DDD requires language that reflects business behavior. Characterization tests are a practical source for discovering meaningful verbs and states.

## Test State Rather Than Fields

A legacy system may represent state with strings:

~~~java
status = "PAID";
~~~

Good tests should say:

~~~java
assertThat(order.isPaid()).isTrue();
~~~

or test behavior:

~~~java
assertThatThrownBy(order::pay)
    .isInstanceOf(OrderAlreadyPaid.class);
~~~

When refactoring to an enum or state object, tests suffer minimal impact as long as the contract holds.

## A Decision Table for the Baseline

Decision tables help avoid missing branches:

| Invoice exists | Status | Action | Outcome |
|---|---|---|---|
| No | - | close | `InvoiceNotFound` |
| Yes | OPEN | close | `CLOSED` |
| Yes | CLOSED | close | `ALREADY_CLOSED` |
| Yes | CANCELLED | close | per confirmed behavior |

If the last row is undefined, that is a business question to clarify before locking down expected behavior.

## Scenario-Based Tests

A scenario can be described as:

~~~text
Given invoice INV-001 is OPEN
And current business time is 2026-01-15 10:00
When the application closes INV-001
Then INV-001 becomes CLOSED
And closedAt is 2026-01-15 10:00
And InvoiceClosed is emitted
~~~

In code:

~~~java
@Test
void closingAnOpenInvoiceRecordsTimeAndPublishesEvent() {
    givenOpenInvoice("INV-001");
    givenBusinessTime("2026-01-15T10:00:00");

    closeInvoice("INV-001");

    thenInvoiceIsClosed("INV-001");
    thenClosedAtIs("2026-01-15T10:00:00");
    thenEventWasPublished("InvoiceClosed");
}
~~~

The Given–When–Then style is particularly helpful during migration because the test serves both as executable specification and as evidence of behavior.

## When Refactoring Breaks Tests Due to Structure

There are two kinds of failures:

~~~text
Failure A:
expected total = 100
actual total   = 120
~~~

This may be a behavior change.

~~~text
Failure B:
verify legacyHelper.calculateDiscount()
~~~

This may only be an implementation change.

Failure B is usually a signal that the test should be rewritten to check outputs or business side effects.

Not every test failure means the new implementation is wrong.

## Signs a Baseline Is Not Good Enough

A baseline needs improvement if:

- tests only check HTTP 200;
- expected values are generated by the same implementation under test;
- snapshots are updated automatically;
- tests are flaky;
- every dependency is mocked;
- there are no error cases;
- there are no boundary cases;
- important side effects are unchecked;
- tests know too many private methods;
- no one who understands the business reviewed important behaviors.

A test suite can pass 100% and still fail to protect useful behavior.

## Signs a Baseline Is Too Brittle

A baseline is too tight when:

- renaming a private method breaks dozens of tests;
- changing collection implementation breaks tests despite identical output;
- replacing the persistence framework breaks all unit tests;
- mock interactions must be updated after every refactor;
- tests depend on call ordering with no business meaning.

The goal is protecting behavior, not freezing code.

## Checklist Before Starting Refactoring

- [ ] Use case entry point identified.
- [ ] Observable inputs and outputs identified.
- [ ] Important side effects identified.
- [ ] Clock controlled if time affects behavior.
- [ ] Randomness controlled if randomness affects output.
- [ ] Reproducible fixtures available.
- [ ] Happy path covered.
- [ ] Key error branches covered.
- [ ] Boundary cases covered.
- [ ] Behaviors to preserve identified.
- [ ] Behaviors awaiting business decision identified.
- [ ] Baseline runs reliably.

## Checklist During Refactoring

- [ ] Each change has a small scope.
- [ ] Baseline runs after significant changes.
- [ ] Failures are classified before editing tests.
- [ ] Expected values are not changed just to make tests green.
- [ ] Invariants are moved gradually into the domain model.
- [ ] Adapter contracts are tested at appropriate boundaries.
- [ ] Persistence behavior has integration tests where needed.
- [ ] Event/message contracts are protected if downstream depends on them.

## Checklist Before Removing Legacy Code

- [ ] New use case achieves the same confirmed behavior.
- [ ] Domain invariants have appropriate tests.
- [ ] Persistence adapters have appropriate tests.
- [ ] External contracts have appropriate tests.
- [ ] Intentional behavior changes have clear business decisions.
- [ ] No callers remain that require the old implementation.
- [ ] Necessary monitoring or logging has been reviewed.

## Complete Example: From Baseline to Aggregate

Suppose the legacy behavior is:

~~~text
Given order ORD-001 is NEW
And it contains one item worth 100000 VND
When the order is paid
Then the status becomes PAID
And PaymentCaptured is emitted
And paying again is rejected
~~~

Baseline:

~~~java
@Test
void newOrderCanBePaid() {
    var repository = new InMemoryOrderRepository(newOrder("ORD-001"));
    var publisher = new RecordingPublisher();
    var service = new LegacyPaymentService(repository, publisher);

    service.pay("ORD-001");

    assertThat(repository.get("ORD-001").status())
        .isEqualTo(OrderStatus.PAID);
    assertThat(publisher.types())
        .containsExactly("PaymentCaptured");
}

@Test
void paidOrderCannotBePaidAgain() {
    var repository = new InMemoryOrderRepository(paidOrder("ORD-001"));
    var publisher = new RecordingPublisher();
    var service = new LegacyPaymentService(repository, publisher);

    assertThatThrownBy(() -> service.pay("ORD-001"))
        .isInstanceOf(OrderAlreadyPaid.class);

    assertThat(publisher.types()).isEmpty();
}
~~~

Then the model:

~~~java
public final class Order {
    private OrderStatus status;

    public void pay() {
        if (status == OrderStatus.PAID) {
            throw new OrderAlreadyPaid();
        }
        status = OrderStatus.PAID;
    }
}
~~~

Application service:

~~~java
public final class PayOrderHandler {
    private final OrderRepository repository;
    private final DomainEventPublisher publisher;

    public void handle(OrderId id) {
        var order = repository.get(id);
        order.pay();
        repository.save(order);
        publisher.publish(new PaymentCaptured(id));
    }
}
~~~

Baseline tests can gradually migrate from `LegacyPaymentService` to `PayOrderHandler` and `Order`. What must be protected is the scenario and invariant, not the old class name.

## Overall Migration Model

~~~mermaid
flowchart TD
    A[Legacy behavior] --> B[Characterization tests]
    B --> C[Stabilize clock / random / fixtures]
    C --> D[Define seams]
    D --> E[Small refactor]
    E --> F{Behavior still same?}
    F -->|Yes| E
    F -->|No| G[Investigate difference]
    G --> H{Intentional change?}
    H -->|No| E
    H -->|Yes| I[Update model and tests]
    I --> E
    E --> J[New domain model]
    J --> K[Integration / contract tests]
    K --> L[Remove legacy path]
~~~

The crucial step in this loop is investigating differences. A diff should neither be automatically treated as a regression nor automatically accepted. It is a signal to determine business meaning.

## Connecting to DDD Tactical Patterns

Testing before migration supports each pattern:

| Pattern | What tests help clarify |
|---|---|
| Entity | identity and lifecycle |
| Value Object | equality and invariants |
| Aggregate | boundaries and consistency rules |
| Repository | load/save aggregate contract |
| Domain Service | business rules not belonging to a single entity |
| Domain Event | facts that occurred and required payload |
| Application Service | orchestration and transaction boundaries |
| Factory | conditions to construct a valid object |

For example, a new `Money` can be designed from observed behavior:

~~~java
var total = money("100000");
var discount = money("10000");

assertThat(total.subtract(discount))
    .isEqualTo(money("90000"));
~~~

If the old system enforces matching currencies, characterization tests can point out the invariant to bring into the value object:

~~~java
assertThatThrownBy(() ->
    money("100000", "VND")
        .add(money("10", "USD"))
).isInstanceOf(CurrencyMismatch.class);
~~~

## Do Not Use Tests as a Substitute for Domain Discovery

Tests are technical evidence of behavior. They do not automatically answer every question:

- why the business wants this rule;
- whether the rule remains valid in the future;
- whether two contexts share the same meaning for a term;
- whether old behavior was intentional or a bug;
- which aggregate boundary fits best.

Those questions must be discussed with people who understand the business. Tests record the outcome of decisions and help protect those decisions during code changes.

## A Practical Principle

Before refactoring, try to turn the statement:

> "We think the system behaves this way."

into:

> "We have a test that reproduces this behavior."

After refactoring, the next goal is:

> "The new model expresses this rule in clear domain language."

When both exist together, migration has a clearer path: old behavior is observed and protected, while the new structure can move progressively toward the domain model without guessing what each change might have lost.

## Summary

Protecting legacy behavior with tests is an essential technical step before refactoring a system. Characterization tests create a baseline from actual behavior; Golden Master and Approval Tests help with large outputs; fakes, seams, and fixed clocks control dependencies; integration and contract tests protect behaviors relying on databases or external systems.

During a DDD migration, these tests also help uncover invariants, lifecycles, domain events, and context boundaries existing in the legacy system. Once behavior is confirmed, each rule can be placed into the appropriate entity, value object, aggregate, repository, or application service.

What must be preserved throughout the process is the meaning of confirmed behavior. When a behavior changes intentionally, that decision must be clearly reflected in the new tests and model. When a behavior changes unintentionally, the baseline must catch it.
