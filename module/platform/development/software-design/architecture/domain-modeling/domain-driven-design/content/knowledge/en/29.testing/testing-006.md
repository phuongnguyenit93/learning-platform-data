# Testing Use Cases with Replaced Infrastructure Ports

In Domain-Driven Design (DDD), a use case orchestrates domain model behavior and the collaborators needed to fulfill a user goal. These collaborators typically include repositories, external service gateways, system clocks, message publishers, or Units of Work.

If every use case test runs against a real database, real message broker, and real HTTP service, tests become slow, hard to reproduce, and brittle due to environment issues. An effective approach is **replacing infrastructure ports with test doubles**: fakes, stubs, or spies with controlled in-memory behavior. This keeps tests focused on use case decisions and outcomes, while real adapters are tested separately at the integration layer.

This lesson explains how to design replaceable ports, build meaningful test doubles, test success and failure branches, control time, and determine what still requires integration testing.

After this lesson, learners can:

- Explain why use cases should depend on ports rather than concrete infrastructure classes.
- Distinguish fakes, stubs, spies, mocks, and dummies.
- Write tests for application services using in-memory repositories and gateways.
- Control time with a fixed `Clock` for deterministic tests.
- Verify business outcomes, aggregate states, and requests sent to ports.
- Avoid over-mocking and tests coupled to implementation details.
- Distinguish use case tests from domain unit tests, adapter integration tests, and end-to-end tests.
- Identify the limits of fakes and what must be verified against real databases, brokers, or external systems.

## 1. Why Replace Infrastructure Ports When Testing Use Cases?

A use case often coordinates multiple components. For instance, when staff view overdue invoices, an application service might:

1. Load customer invoices from the Invoice Repository.
2. Determine the current business date.
3. Ask the Payment Context which invoices have already been paid.
4. Exclude paid invoices.
5. Return the list of overdue invoices to the screen.

If a test hits a real database and real Payment API, it simultaneously tests use case logic, SQL queries, ORM mapping, networking, authentication, and external system state. When it fails, it is hard to tell where the fault lies.

Replacing ports with in-memory implementations isolates the orchestration logic:

~~~text
             Use Case Test
                  |
                  v
       FindOverdueInvoicesHandler
          /          |          \
         /           |           \
        v            v            v
  Fake Invoice   Fake Payment   Fixed Clock
  Repository     Status Port
        |            |
        v            v
   In-memory     Canned payment
   invoices      status result
~~~

The use case still executes through the exact interfaces used in production. Only the outer implementations are swapped for test doubles. This allows testing the application layer without booting the entire system.

### What Should Tests Prove?

A use case test should answer:

- Given these inputs and initial state, is the outcome right?
- Which business rules were applied?
- When a port returns a different outcome or error, how does the use case react?
- Is data saved or are external requests sent according to contract?
- Are critical branches handled safely?

Tests do not need to prove that a specific SQL query ran or an HTTP client called a specific library. Those are adapter test responsibilities.

## 2. Ports as Boundaries for Infrastructure Replacement

### Use Cases Depend on Meaningful Interfaces

In Ports and Adapters architecture, the application layer defines the capabilities a use case requires. Adapters in the infrastructure layer implement those interfaces.

Example:

~~~java
public interface InvoiceRepository {
    List<Invoice> findByCustomer(CustomerId customerId);
}

public interface PaymentStatusPort {
    Set<InvoiceId> findSettledInvoiceIds(Set<InvoiceId> invoiceIds);
}
~~~

The use case knows it can look up invoices and query payment status. It does not need to know whether data comes from PostgreSQL, a REST API, a message projection, or a test fake.

Production adapters might be `JpaInvoiceRepository` and `HttpPaymentStatusAdapter`. In tests, `InMemoryInvoiceRepository` and `FakePaymentStatusPort` can be used.

### Place Ports on the Side That Owns the Need

Port names and data types should reflect the use case or domain language. Avoid letting the application layer depend on framework types like `EntityManager`, `JpaRepository`, `RestTemplate`, or `KafkaTemplate`.

Do not let a use case take these directly:

~~~java
public class FindOverdueInvoicesHandler {
    private final EntityManager entityManager;
    private final RestTemplate restTemplate;
}
~~~

Instead, the use case accepts meaningful interfaces:

~~~java
public class FindOverdueInvoicesHandler {
    private final InvoiceRepository invoices;
    private final PaymentStatusPort payments;
}
~~~

Adapters translate between the port contract and technical protocols. This keeps domain/application code testable independently of frameworks.

### Do Not Create Ports Just to Wrap a Library

Ports are valuable when they express a use case capability or a replaceable boundary. Do not create interfaces for every class or internal function. Too many meaningless abstractions make code harder to navigate without improving testability.

## 3. Distinguishing Types of Test Doubles

A test double is an object replacing a real collaborator in a test. Common types serve different purposes:

| Type | Purpose | Example |
|---|---|---|
| Dummy | Passed in but unused | An actor ID irrelevant to the branch under test |
| Stub | Returns predefined results | Payment port returns a set of settled invoices |
| Fake | Simple working implementation with real behavior | Repository storing entities in a Map |
| Spy | Records calls so tests can observe them | Publisher storing received events |
| Mock | Sets expectations and verifies interactions | Verifying port was called with the right command |

### Fakes Are Often Valuable for Use Case Tests

A fake has enough logic to behave like a miniature version of the port without real infrastructure. For example, an in-memory repository can store Invoices by ID, query by `CustomerId`, and return list copies.

Fakes make tests readable because input data and post-processing state can be observed directly.

### Stubs Fit When Only Controlling Answers Is Needed

If a use case only needs to know which invoices Payment Context reports as paid, a simple stub can return a configured ID set. There is no need to build a full Payment model.

### Spies Are Used When Outcomes Alone Cannot Confirm Behavior

Suppose a use case must request saving an aggregate or publishing a notification. A recording spy can capture received commands so tests can inspect payloads. However, if saved state can be observed via a fake repository, adding a spy for the same purpose is unnecessary.

### Mocks Should Not Mirror Implementation

Mocks are helpful when verifying an interaction is part of the contract—for example, never sending a charge command if the order is invalid. Yet tests that merely verify internal call sequences become brittle when refactoring.

Prefer checking observable outcomes and meaningful state. Verify interactions only when the interaction itself carries business significance or is a port commitment.

## 4. Running Example: Finding Overdue Invoices

Let us build a use case for the Accounts Receivable Context. The goal is listing open invoices that are overdue as of the current business date and have not yet been confirmed as paid by the Payment Context.

The use case needs three collaborators:

- `InvoiceRepository`: loads the customer's invoices.
- `PaymentStatusPort`: queries Payment Context for settled invoices.
- `Clock`: provides a test-controllable current instant.

The business date is computed in the organization's `ZoneId`. This example uses `Asia/Ho_Chi_Minh` to demonstrate that the calendar date in Vietnam can differ from the UTC date at the exact same `Instant`.

### Minimal Domain Types

~~~java
import java.time.LocalDate;
import java.util.UUID;

public record CustomerId(UUID value) {
}

public record InvoiceId(UUID value) {
}

public enum InvoiceStatus {
    OPEN,
    PAID,
    VOID
}

public record Invoice(
        InvoiceId id,
        CustomerId customerId,
        LocalDate dueDate,
        InvoiceStatus status
) {
    public boolean isOverdueOn(LocalDate businessDate) {
        return status == InvoiceStatus.OPEN
                && dueDate.isBefore(businessDate);
    }
}
~~~

In this example, `dueDate` is a `LocalDate` because payment due dates are defined by business calendar date, not a UTC instant. An invoice due today is not yet considered overdue; the condition uses `isBefore` rather than `isBefore` or `isEqual`.

### Use Case Ports

~~~java
import java.util.List;

public interface InvoiceRepository {
    List<Invoice> findByCustomer(CustomerId customerId);
}
~~~

~~~java
import java.util.Set;

public interface PaymentStatusPort {
    Set<InvoiceId> findSettledInvoiceIds(Set<InvoiceId> invoiceIds);
}
~~~

`PaymentStatusPort` returns only IDs confirmed settled within the requested ID set. It does not return Payment entities or HTTP client types. If Payment Context is unavailable, the adapter may throw a meaningful exception like `PaymentStatusUnavailable`; the use case should not assume zero payments occurred.

### Query and Result

~~~java
import java.util.UUID;

public record FindOverdueInvoices(CustomerId customerId) {
}

public record OverdueInvoiceSummary(
        InvoiceId invoiceId,
        LocalDate dueDate,
        long daysOverdue
) {
}
~~~

The result holds only the data needed by the screen. Do not return the entire aggregate if the use case only needs invoice ID, due date, and days overdue.

### Application Service

~~~java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;

public final class FindOverdueInvoicesHandler {
    private final InvoiceRepository invoices;
    private final PaymentStatusPort payments;
    private final Clock clock;
    private final ZoneId businessZone;

    public FindOverdueInvoicesHandler(
            InvoiceRepository invoices,
            PaymentStatusPort payments,
            Clock clock,
            ZoneId businessZone
    ) {
        this.invoices = invoices;
        this.payments = payments;
        this.clock = clock;
        this.businessZone = businessZone;
    }

    public List<OverdueInvoiceSummary> handle(
            FindOverdueInvoices query
    ) {
        LocalDate businessDate =
                LocalDate.now(clock.withZone(businessZone));

        List<Invoice> overdueCandidates =
                invoices.findByCustomer(query.customerId()).stream()
                        .filter(invoice -> invoice.isOverdueOn(businessDate))
                        .sorted(Comparator.comparing(Invoice::dueDate))
                        .toList();

        if (overdueCandidates.isEmpty()) {
            return List.of();
        }

        Set<InvoiceId> candidateIds = overdueCandidates.stream()
                .map(Invoice::id)
                .collect(Collectors.toSet());

        Set<InvoiceId> settledIds =
                payments.findSettledInvoiceIds(candidateIds);

        return overdueCandidates.stream()
                .filter(invoice -> !settledIds.contains(invoice.id()))
                .map(invoice -> new OverdueInvoiceSummary(
                        invoice.id(),
                        invoice.dueDate(),
                        ChronoUnit.DAYS.between(
                                invoice.dueDate(), businessDate
                        )
                ))
                .toList();
    }
}
~~~

The handler coordinates two ports and uses `Clock` to compute the business date. It filters overdue invoices before querying Payment Context, so only IDs actually needing verification are sent. If there are no candidates, it returns an empty list without calling the Payment port.

If the Payment port fails, the exception propagates for the caller to handle as a dependency error. The handler must not return an "unpaid" list by assuming all invoices are unpaid; doing so could surface false data.

This illustrates a query use case. A real system might use a read model with already synchronized payment status instead of querying Payment Context every time. That choice depends on freshness requirements; use case logic and test doubles can still be organized similarly.

## 5. Building an In-Memory Fake Repository

A fake repository should be simple enough that readers immediately grasp how it works. There is no need to simulate a transaction engine or optimize queries like a real database.

~~~java
import java.util.ArrayList;
import java.util.List;

final class InMemoryInvoiceRepository implements InvoiceRepository {
    private final List<Invoice> data = new ArrayList<>();
    private int findCalls;

    void add(Invoice invoice) {
        data.add(invoice);
    }

    @Override
    public List<Invoice> findByCustomer(CustomerId customerId) {
        findCalls++;

        return data.stream()
                .filter(invoice -> invoice.customerId().equals(customerId))
                .toList();
    }

    int findCalls() {
        return findCalls;
    }
}
~~~

This fake lets tests populate data via `add`, invoke the use case, and check outcomes. `findCalls` is needed only if tests have a specific contract requirement about avoiding unnecessary queries. Without such a requirement, remove the counter to keep the fake simpler.

## 6. Building a Fake Payment Port

The Payment port needs to return a set of settled IDs. The fake can preconfigure results and record received IDs:

~~~java
import java.util.HashSet;
import java.util.Set;

final class FakePaymentStatusPort implements PaymentStatusPort {
    private final Set<InvoiceId> settledIds = new HashSet<>();
    private Set<InvoiceId> lastRequestedIds = Set.of();
    private RuntimeException failure;

    void markSettled(InvoiceId invoiceId) {
        settledIds.add(invoiceId);
    }

    void failWith(RuntimeException exception) {
        failure = exception;
    }

    Set<InvoiceId> lastRequestedIds() {
        return lastRequestedIds;
    }

    @Override
    public Set<InvoiceId> findSettledInvoiceIds(
            Set<InvoiceId> invoiceIds
    ) {
        lastRequestedIds = Set.copyOf(invoiceIds);

        if (failure != null) {
            throw failure;
        }

        Set<InvoiceId> result = new HashSet<>(invoiceIds);
        result.retainAll(settledIds);
        return Set.copyOf(result);
    }
}
~~~

The fake simulates precisely the contract slice the use case needs: accepting an ID set and returning the settled subset or throwing a configured error. It does not simulate HTTP status codes, JSON serialization, or client retries. Those details belong in adapter integration tests.

## 7. Using a Fixed Clock to Test Time

Time tests should never depend on the actual date at run time. Do not use `Thread.sleep` to wait for midnight or mutate the machine's system clock.

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;

Clock fixedClock = Clock.fixed(
        Instant.parse("2026-11-18T00:30:00Z"),
        ZoneId.of("UTC")
);

ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
~~~

That instant corresponds to 07:30 on 2026-11-18 in Ho Chi Minh City, while the UTC date is still 2026-11-18 at that hour. To demonstrate a date boundary difference, pick an `Instant` near the UTC boundary:

~~~java
Clock fixedClock = Clock.fixed(
        Instant.parse("2026-11-17T18:00:00Z"),
        ZoneId.of("UTC")
);

// In Asia/Ho_Chi_Minh, this instant is 2026-11-18 01:00.
~~~

The test can verify that an invoice due on Nov 17 is already overdue on business date Nov 18, even though the UTC date for the same `Instant` is still Nov 17. This catches bugs using `LocalDate.now()` with the machine's default timezone.

## 8. Writing Use Case Tests

Example using JUnit 5. Each test creates fresh fakes so state does not leak across tests.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Clock;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.List;
import java.util.Set;
import java.util.UUID;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class FindOverdueInvoicesHandlerTest {
    private static final ZoneId BUSINESS_ZONE =
            ZoneId.of("Asia/Ho_Chi_Minh");

    private static final Clock FIXED_CLOCK = Clock.fixed(
            Instant.parse("2026-11-17T18:00:00Z"),
            ZoneId.of("UTC")
    );

    private CustomerId customerId;
    private InMemoryInvoiceRepository invoices;
    private FakePaymentStatusPort payments;
    private FindOverdueInvoicesHandler handler;

    @BeforeEach
    void setUp() {
        customerId = new CustomerId(UUID.randomUUID());
        invoices = new InMemoryInvoiceRepository();
        payments = new FakePaymentStatusPort();

        handler = new FindOverdueInvoicesHandler(
                invoices,
                payments,
                FIXED_CLOCK,
                BUSINESS_ZONE
        );
    }

    @Test
    void returnsOnlyOverdueInvoicesThatAreNotSettled() {
        Invoice overdueUnpaid = invoice("2026-11-15");
        Invoice overduePaid = invoice("2026-11-10");
        Invoice dueToday = invoice("2026-11-18");
        Invoice dueLater = invoice("2026-11-20");

        invoices.add(overdueUnpaid);
        invoices.add(overduePaid);
        invoices.add(dueToday);
        invoices.add(dueLater);

        payments.markSettled(overduePaid.id());

        List<OverdueInvoiceSummary> result =
                handler.handle(new FindOverdueInvoices(customerId));

        assertEquals(1, result.size());
        assertEquals(overdueUnpaid.id(), result.get(0).invoiceId());
        assertEquals(LocalDate.parse("2026-11-15"), result.get(0).dueDate());
        assertEquals(3, result.get(0).daysOverdue());

        assertEquals(
                Set.of(overdueUnpaid.id(), overduePaid.id()),
                payments.lastRequestedIds()
        );
    }

    @Test
    void usesBusinessZoneRatherThanUtcDate() {
        Invoice dueYesterdayInBusinessZone = invoice("2026-11-17");
        invoices.add(dueYesterdayInBusinessZone);

        List<OverdueInvoiceSummary> result =
                handler.handle(new FindOverdueInvoices(customerId));

        assertEquals(1, result.size());
        assertEquals(1, result.get(0).daysOverdue());
    }

    @Test
    void doesNotCallPaymentPortWhenThereAreNoOverdueCandidates() {
        invoices.add(invoice("2026-11-18"));
        invoices.add(invoice("2026-11-20"));

        List<OverdueInvoiceSummary> result =
                handler.handle(new FindOverdueInvoices(customerId));

        assertTrue(result.isEmpty());
        assertTrue(payments.lastRequestedIds().isEmpty());
    }

    @Test
    void returnsOverdueInvoicesInDueDateOrder() {
        Invoice later = invoice("2026-11-16");
        Invoice earlier = invoice("2026-11-12");

        invoices.add(later);
        invoices.add(earlier);

        List<OverdueInvoiceSummary> result =
                handler.handle(new FindOverdueInvoices(customerId));

        assertEquals(
                List.of(earlier.id(), later.id()),
                result.stream()
                        .map(OverdueInvoiceSummary::invoiceId)
                        .toList()
        );
    }

    @Test
    void propagatesPaymentStatusFailureInsteadOfAssumingUnpaid() {
        invoices.add(invoice("2026-11-15"));
        payments.failWith(new PaymentStatusUnavailable());

        assertThrows(
                PaymentStatusUnavailable.class,
                () -> handler.handle(new FindOverdueInvoices(customerId))
        );
    }

    private Invoice invoice(String dueDate) {
        return new Invoice(
                new InvoiceId(UUID.randomUUID()),
                customerId,
                LocalDate.parse(dueDate),
                InvoiceStatus.OPEN
        );
    }
}
~~~

Exception used in tests:

~~~java
public final class PaymentStatusUnavailable extends RuntimeException {
    public PaymentStatusUnavailable() {
        super("Payment status is temporarily unavailable");
    }
}
~~~

The first test verifies both the result and the data sent to the Payment port. It proves invoices due today and future invoices are not treated as overdue; settled invoices are filtered out even if the Invoice record still reads `OPEN` due to eventual consistency between contexts.

The second test confirms the business date uses the configured `ZoneId`. The third test checks orchestration optimization: no Payment call is needed when there are no candidates. The last test confirms failures from the payment context are not turned into false results.

## 9. Check Outcomes First, Interactions Second

A test is generally clearer when structured with Given–When–Then:

- **Given:** initial invoices, simulated payment status, and a fixed instant.
- **When:** invoke the use case with a customer ID.
- **Then:** receive the expected list, in the right order, excluding settled invoices.

Port interactions can be checked when part of the contract. For example, `PaymentStatusPort` should receive only overdue invoice IDs; there is no need to assert how many times the use case called a private helper.

Questions to evaluate assertions:

- If an internal method is renamed without changing public outcomes or behavior, does the test still pass?
- Is the assertion testing a business requirement or locking down code structure?
- Can state be observed through a fake repository instead of verifying every mock call?
- Does calling the port carry a significant side effect or cost that must be guarded?

The more a test relies on internal details, the more easily refactoring produces false failures.

## 10. Replacing Each Type of Infrastructure Port

Not every port needs the same kind of test double.

| Port | Usually Suitable Test Double | What to Verify |
|---|---|---|
| Repository | In-memory fake | Data retrieved/saved per contract |
| External query API | Stub or fake | Results, errors, and timeouts handled properly by use case |
| Command gateway | Spy/fake | Command sent with right data and only on valid branches |
| Clock | `Clock.fixed` | Time boundaries and business dates |
| ID generator | Deterministic generator | IDs do not make tests random and hard to read |
| Event publisher | Recording fake | Event has right type, payload, and correlation |
| Unit of Work | Fake or transaction test | Use case orchestration; atomicity must be checked with real adapter |
| File/object storage | Fake storage | Key, metadata, and content requested accurately |
| Email/SMS sender | Recording fake | Recipient, template, and requested content |

### Repository Fake

Fake repositories work well when preparing data and observing post-use-case state. For complex repositories with many queries, a fake can quickly grow into a miniature database hard to maintain. Keep fakes minimal to the use case contract and test real adapters separately.

### Event Publisher Fake

A recording fake can capture events:

~~~java
import java.util.ArrayList;
import java.util.List;

final class RecordingEventPublisher implements EventPublisher {
    private final List<DomainEvent> published = new ArrayList<>();

    @Override
    public void publish(List<DomainEvent> events) {
        published.addAll(events);
    }

    List<DomainEvent> publishedEvents() {
        return List.copyOf(published);
    }
}
~~~

Tests can verify events are published after valid behaviors and not published when the aggregate rejects an operation. If production uses a Transactional Outbox, this fake only verifies the use case requested writing events; it does not prove outbox and aggregate commit atomically. Integration tests are needed for that transaction.

### Unit of Work Fake

If a use case depends on `UnitOfWork`, a simple fake can execute the callback immediately. This verifies orchestration without simulating real rollbacks:

~~~java
import java.util.function.Supplier;

final class DirectUnitOfWork implements UnitOfWork {
    @Override
    public <T> T execute(Supplier<T> work) {
        return work.get();
    }
}
~~~

Do not use this fake to conclude production transactions guarantee atomicity. It only replaces the boundary to test use case logic.

## 11. Testing Command Use Cases and Aggregate Mutations

The example above is a query use case. For command use cases, tests typically verify both aggregate state after the behavior and write requests sent to ports.

Suppose `CancelOrderHandler` loads an Order, invokes `order.cancel(reason, actor, now)`, saves the aggregate, and records a domain event via `OutboxPort`.

A good test can verify:

- An order in a cancellable status transitions to `CANCELLED`.
- Reason and actor are recorded accurately per model.
- The repository receives the modified aggregate.
- The `OrderCancelled` domain event is written to the outbox.
- A delivered order is not cancelled.
- When domain behavior rejects, no save or event publish request occurs.

Do not set up state by calling `Order` setters directly if those setters are not part of the domain API. Use factories or public behaviors to create valid fixtures.

If a command invokes an external service with side effects, clarify transaction boundaries and idempotency. Fakes can verify the command was dispatched properly; integration/contract tests must verify the adapter sends protocol-compliant requests and handles retries safely.

## 12. Test Fixtures and Readable Data

Good fixtures highlight business conditions. Factories can be used:

~~~java
final class InvoiceFixtures {
    static Invoice openInvoice(
            CustomerId customerId,
            LocalDate dueDate
    ) {
        return new Invoice(
                new InvoiceId(UUID.randomUUID()),
                customerId,
                dueDate,
                InvoiceStatus.OPEN
        );
    }
}
~~~

Or builders when objects have many attributes:

~~~java
Invoice invoice = anInvoice()
        .forCustomer(customerId)
        .dueOn(LocalDate.parse("2026-11-15"))
        .withStatus(InvoiceStatus.OPEN)
        .build();
~~~

Do not build a universal builder for every entity. If a factory makes tests harder to read than calling a constructor, use the constructor.

Data should convey meaning: `dueToday`, `overduePaid`, and `overdueUnpaid` read far better than `invoice1`, `invoice2`. Use fixed IDs in tests when exact comparisons are needed; random UUIDs are fine when IDs do not affect outcomes and tests do not rely on random ordering.

## 13. Testing Port Failures and Fail-Safe Behavior

Infrastructure ports can fail due to timeouts, dropped connections, permission denials, or invalid responses. The use case must decide how to react based on data criticality.

Options include:

- Propagating a meaningful error to the application boundary so the API returns a suitable error.
- Returning a `PENDING` status when business allows continuing later.
- Using cached data if within the freshness budget.
- Rejecting the decision if a mandatory condition cannot be confirmed.
- Routing to manual review when risk is high.

Do not default every failure to returning an empty list or fallback value. For example, Payment Context failing to respond does not mean an invoice is unpaid. There is a clear difference between "no data exists" and "data cannot be verified".

Tests should cover at least:

- Successful result.
- Empty or not-found result.
- Boundary data.
- Port returning a business rejection.
- Port unavailable or timed out.
- Returned data violating the contract.
- Retries or duplicate handling if the use case defines such policies.

Do not try to write every possible combination. Prioritize branches affecting decisions and data.

## 14. Contract Tests for Adapters and Fakes

Fakes written by the development team can accidentally diverge from production adapters. For example, a fake repository returns all expected records, while the SQL adapter filters statuses wrongly or handles nulls differently.

When a port has significant semantics, a shared contract test suite can run against multiple implementations:

~~~text
InvoiceRepositoryContract
    |
    +-- InMemoryInvoiceRepository
    |
    +-- JpaInvoiceRepository
~~~

Contract tests can verify:

- Querying by customer does not return another customer's records.
- Results comply with status rules.
- Sorting and pagination are consistent if part of the contract.
- Saving and reloading preserves domain values.
- Missing IDs are handled as specified.

The fake can run the fast suite in unit tests; the JPA adapter runs the same suite against a test database. Not every port needs a contract suite, but it is valuable when multiple adapters must adhere to a shared contract.

## 15. Which Parts Still Need Integration Tests?

Replacing ports in use case tests does not prove real adapters work correctly. Dedicated tests are needed:

| Test Layer | Real Components | Goal |
|---|---|---|
| Domain unit test | Real Entity/Value Object | Invariants and domain behavior |
| Use case test | Real handler, test doubles for ports | Orchestration and use case outcomes |
| Adapter integration test | Real repository/HTTP/broker adapter with test environment | SQL, mapping, serialization, protocol |
| Contract test | Provider/consumer contracts or port adapters | Schema and semantics compatibility |
| End-to-end test | Real or near-real system flow | Verify components collaborate end to end |

For example, use case tests cannot prove:

- JPA mapping saves enums and Value Objects properly.
- Database transactions roll back when outbox insertion fails.
- SQL queries use proper indexes or handle nulls accurately.
- HTTP adapters send proper headers, timeouts, and deserialize errors.
- Brokers preserve partition keys or consumers ack messages at the right time.
- Event schemas remain compatible with running consumers.

Those aspects require integration or contract tests with appropriate environments. Do not turn every test into an end-to-end test; pick test layers based on the risks needing verification.

## 16. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using a real DB for every use case test | Slow tests dependent on environment | Fake repositories for orchestration; integration tests for adapters |
| Mocking every method of every dependency | Tests tightly coupled to implementation and hard to read | Prefer fakes/stubs; mock only when interaction is contractual |
| Fake simulating a full database engine | Complex fake diverging from production behavior | Simulate only the semantics the use case needs |
| Using `Clock.systemDefaultZone` in tests | Results depend on machine and run date | Use `Clock.fixed` and explicit `ZoneId` |
| Using `sleep` to test time | Slow, flaky tests | Control `Clock` |
| Verifying every private/helper call | Refactors cause false test failures | Assert meaningful outcomes and side effects |
| Treating passing fakes as proof of production adapters | SQL, mapping, or protocols can still fail | Integration/contract test adapters |
| Ignoring port errors | Use case may assume unverified data | Test timeouts, unavailability, and fail-safes |
| Testing only the happy path | Misses boundary and invalid-state bugs | Cover critical branches and boundaries |
| Using invalid fixtures | Tests fail to reflect real domain states | Create data via valid factories/behaviors |
| Fakes sharing state across tests | Tests depend on run order | Instantiate fresh fakes per test |
| Verifying transactions via `DirectUnitOfWork` | Confuses orchestration with real atomicity | Test transactions on real adapters |

## 17. Process for Writing Use Case Tests

1. **Read the use case contract:** identify inputs, outputs, errors, and meaningful side effects.
2. **List used ports:** repositories, gateways, clock, publishers, unit of work.
3. **Select minimal test doubles:** fakes for state, stubs for results, spies for observable outputs.
4. **Build valid fixtures:** use factories or semantically named builders.
5. **Fix time and IDs when needed:** avoid environment dependencies.
6. **Write Given–When–Then:** focus each test on one decision or branch.
7. **Check outcomes and state:** verify returned data, persisted aggregates, or requested events.
8. **Check errors and boundaries:** not found, rejections, timeouts, stale data, or invalid inputs.
9. **Review assertions:** remove verifications of internal details outside the contract.
10. **Add adapter tests:** verify SQL, mapping, protocols, and transactions with real implementations.

## 18. Review Checklist

- [ ] Use cases depend on meaningful ports, not infrastructure frameworks.
- [ ] Ports sit on the application/domain side needing those capabilities.
- [ ] Test doubles simulate only the contract slice the use case requires.
- [ ] Fake repositories maintain isolated state per test.
- [ ] Stub/fake external gateways can simulate both results and failures.
- [ ] `Clock` is fixed; business `ZoneId` is explicitly specified.
- [ ] Tests cover happy paths, empty/not-found, boundaries, and key errors.
- [ ] Assertions focus on meaningful outcomes and side effects.
- [ ] No verification of private methods or non-contract call orders.
- [ ] Aggregates are prepared via valid factories/behaviors.
- [ ] Events or commands are recorded properly upon use case success.
- [ ] No side effects emitted when the domain rejects the operation.
- [ ] Port errors are not interpreted as valid default data.
- [ ] Fakes are not used to conclude SQL, mapping, protocol, or real atomicity.
- [ ] Adapters have integration/contract tests matching their risk.
- [ ] Transactional Outbox and rollbacks are tested against real infrastructure when needed.

## Conclusion

Testing use cases with replaced infrastructure ports verifies application layer orchestration logic quickly and reliably. Use cases depend on meaningful ports; tests supply fake repositories, stub gateways, recording spies, and a fixed `Clock` to control inputs, time, and external responses. Tests should focus on decisions, state, and contractual side effects. Fakes do not replace integration tests: SQL, ORM mapping, HTTP, brokers, transactions, and outboxes still require verification against real adapters. When both responsibilities are separated clearly, use case tests stay readable and support refactoring while preserving evidence for infrastructure boundaries.
