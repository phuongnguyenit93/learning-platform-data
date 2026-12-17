# Incrementally Extracting Logic from Hard-to-Test Code

Legacy code often packs multiple responsibilities into a single class: reading data, reading the system clock, computing business rules, writing to the database, and sending notifications. When dependencies are instantiated directly inside methods or called via `static` members, even a small rule becomes hard to test independently. To change it safely, you first need to understand current behavior, then create dependency seams and extract logic piece by piece in small steps.

In Test-Driven Development (TDD), you cannot always start with a clean unit test. For hard-to-test code, use **characterization tests** to record existing behavior through public interfaces, introduce **seams** to control dependencies, and extract pure calculations and rules. After each step, rerun the test suite to confirm behavior stays unchanged. Once the structure is controllable, continue developing with Red–Green–Refactor.

Java examples use JUnit Jupiter and Java 17 or newer to take advantage of `record`. If your project uses an older JDK, replace records with immutable classes having equivalent constructors and accessors.

## 1. Why Is Legacy Code Hard to Test?

A class can be hard to test because it both makes business decisions and directly drives infrastructure. Common signs include:

- Long methods that query the database, calculate, save records, and send emails all together.
- Calling `LocalDate.now()`, `System.currentTimeMillis()`, `new Random()`, or `UUID.randomUUID()` inside business logic.
- Instantiating `new HttpClient()`, `new File(...)`, DAOs, or SDKs directly instead of receiving dependencies from outside.
- Calling `static` methods that access singletons, registries, or global state.
- Reading environment variables, system properties, or default locale/timezone right inside business rules.
- Being able to exercise the behavior only by running a huge application or heavy production-like environment.
- Multiple tests sharing a database, files, caches, or mutable state so results depend on run order.

For example, an invoicing service might do everything in one method:

```java
public Invoice issue(String customerId, List<InvoiceLineInput> lines) {
    Customer customer = LegacyDatabase.findCustomer(customerId);
    LocalDate today = LocalDate.now();

    long subtotal = calculateSubtotal(lines);
    long discount = 0L;
    if (customer.isVip() && today.isBefore(LocalDate.of(2026, 12, 31))) {
        discount = subtotal / 10;
    }

    Invoice invoice = new Invoice(customerId, subtotal, discount);
    LegacyDatabase.save(invoice);
    LegacyMailer.send(customer.email(), "Invoice " + invoice.id());
    return invoice;
}
```

The snippet illustrates at least four hard-to-control sources: a static database, wall-clock time, sending email, and business calculation sitting between side effects. Tests calling the method may have to prepare a database and intercept real emails, while discount results change depending on the day the test runs.

Do not rush to rewrite the entire service. A huge change that moves logic and alters behavior at the same time makes it hard to pinpoint the cause when tests fail. Build a verifiable migration path instead.

## 2. Starting with Characterization Tests

A **characterization test** records what the current program actually does in a concrete situation. The first goal is to understand and protect observed behavior before modifying structure.

A good characterization test usually:

- Calls through the public interface that callers actually invoke.
- Prepares meaningful inputs and deterministic initial state.
- Verifies return values and key side effects.
- Captures edge cases, errors, and action ordering if they belong to the contract.
- Runs repeatably with controlled data and environment.

For example, for the invoicing service, create a VIP customer, a date within the promotion period, and line items with a deterministic total; then check the total amount, discount, saved record, and requested outgoing message. The first test can be an integration test using a test database and a fake mail server. You do not need to turn it into a unit test immediately.

```java
@Test
void recordsCurrentVipInvoiceBehavior() {
    // Fixture uses a test database and a controlled mail sink.
    testDatabase.insertCustomer("C-1", true, "learner@example.test");

    Invoice invoice = legacyInvoiceService.issue(
        "C-1",
        List.of(new InvoiceLineInput(10_000L, 1))
    );

    assertEquals(9_000L, invoice.totalCents());
    assertEquals(1, testDatabase.invoicesFor("C-1").size());
    assertEquals(1, mailSink.messages().size());
}
```

This is a sketch: `testDatabase` and `mailSink` represent the project's test fixtures. For legacy code calling a static database, you may need a dedicated test database or an existing adapter to seed data. If emails currently go straight to an external provider, set up a sandbox or local mail sink before running tests.

Because the old code calls `LocalDate.now()` directly, promotional-date tests are repeatable only if the environment can control the execution date. If no such mechanism exists yet, introduce a small time seam before locking expected values; do not rely on the real date of a developer machine or CI runner.

### Characterization Tests Do Not Mean Confirming Requirements Are Right

A test recording current behavior can accidentally capture old bugs as well. For example, if the program currently calculates discounts wrongly on the exact final day, a characterization test may record that wrong outcome. Distinguish clearly:

- **Existing behavior:** what current code executes.
- **Desired behavior:** what confirmed business requirements mandate.

During structural extraction, preserve current behavior to avoid unintended changes. If you find a bug, record it as an intentional change with a test expressing desired behavior; implement it separately or mark it clearly in the same plan. Never silently turn a bug into a new contract just because a characterization test passes.

### Covering High-Risk Branches

You do not need to test every line of code immediately. Start with high-impact behaviors:

- Main happy path.
- Ineligible branches or invalid data.
- Values just below, right at, and just above thresholds.
- Read or write failures.
- Required or forbidden side effects.
- Time, retry, or state cases that can change outcomes.

If legacy code has too many branches to test at once, pick one valuable small flow and write characterization tests for it first.

## 3. Finding Seams to Control Dependencies

A **seam** is a place in the design where you can alter how a behavior is executed without rewriting the code calling it. Creating seams lets tests replace the database, clock, email, or data sources with fakes/stubs.

Common seams:

| Dependency source | Seam you can create | How to control in tests |
|---|---|---|
| Static database or DAO | Repository interface or wrapper | In-memory fake repository or dedicated test database |
| Email/SMS/HTTP | Gateway interface | Recording fake or mock HTTP server |
| System time | `Clock` or `TimeProvider` | `Clock.fixed(...)` |
| Random/UUID | `RandomGenerator`, `IdGenerator` | Fixed seed or fake returning predefined values |
| Files and directories | Pass `Path` or `FileStore` | JUnit `@TempDir` |
| Environment configuration | Immutable settings object | Construct settings directly in tests |
| Singleton or static registry | Constructor injection or adapter | Per-test separate instance |

You do not have to create an interface for every function. If you only need to swap a time value, injecting `Clock` suffices. If you need to swap an external system, a port describing the exact capability the application uses is usually more useful than a vague generic interface.

### Wrapping Static Calls Before Replacing the Whole Architecture

If legacy code calls `LegacyDatabase` directly in many places, you can create a small adapter around it:

```java
public interface CustomerReader {
    Optional<Customer> findById(String customerId);
}

public final class LegacyCustomerReader implements CustomerReader {
    @Override
    public Optional<Customer> findById(String customerId) {
        return Optional.ofNullable(
            LegacyDatabase.findCustomer(customerId)
        );
    }
}
```

Then pass `CustomerReader` into the class under test. The adapter still uses the old static API, yet business logic no longer calls that API directly. This is a safe intermediate step to migrate the system incrementally.

## 4. Extracting a Pure Calculation from a Large Method

One high-value step is finding logic that depends only on input data and returns a result, without querying databases, networks, or system clocks itself. That logic can become a pure function or a small policy.

In the invoice example, discount calculation only needs to know whether the customer is VIP, the subtotal, and the effective date. Pass those values in instead of having the calculation read the database or clock itself.

```java
import java.time.LocalDate;

public final class DiscountPolicy {
    private static final LocalDate PROMOTION_END = LocalDate.of(2026, 12, 31);

    public long discountCents(
        boolean vipCustomer,
        long subtotalCents,
        LocalDate today
    ) {
        if (vipCustomer && today.isBefore(PROMOTION_END)) {
            return subtotalCents / 10;
        }
        return 0L;
    }
}
```

The `isBefore` check preserves the exact semantics of the old code: Dec 30 still gets the discount, Dec 31 does not. During extraction, do not unilaterally change the condition to `!today.isAfter(...)` because that alters behavior on the boundary date. If the business wants to include Dec 31, change it afterward with a dedicated requirement and matching test.

Test the new policy with deterministic inputs:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.LocalDate;
import org.junit.jupiter.api.Test;

class DiscountPolicyTest {
    private final DiscountPolicy policy = new DiscountPolicy();

    @Test
    void appliesVipDiscountBeforePromotionEnd() {
        assertEquals(
            1_000L,
            policy.discountCents(
                true, 10_000L, LocalDate.of(2026, 12, 30)
            )
        );
    }

    @Test
    void doesNotApplyDiscountOnPromotionEndDate() {
        assertEquals(
            0L,
            policy.discountCents(
                true, 10_000L, LocalDate.of(2026, 12, 31)
            )
        );
    }

    @Test
    void doesNotApplyDiscountToNonVipCustomer() {
        assertEquals(
            0L,
            policy.discountCents(
                false, 10_000L, LocalDate.of(2026, 12, 30)
            )
        );
    }
}
```

These tests are fast and need neither database fixtures nor wall-clock time. After adding them, rerun the old service's characterization test. Final results must remain unchanged for the recorded examples.

## 5. Replacing Hidden Dependencies with Constructor Injection

Once calculations are extracted, move external dependencies to the constructor. A transitional design can look like this:

```java
public interface InvoiceRepository {
    void save(Invoice invoice);
}

public interface NotificationGateway {
    void sendInvoiceIssued(String email, String invoiceId);
}

public interface CustomerReader {
    Optional<Customer> findById(String customerId);
}
```

In the following example, the application's data types are simplified as follows:

```java
public record Customer(String id, boolean isVip, String email) {}

public record IssueInvoiceCommand(
    String invoiceId,
    String customerId,
    long subtotalCents
) {}

public record Invoice(
    String id,
    String customerId,
    long subtotalCents,
    long discountCents
) {
    public long totalCents() {
        return Math.subtractExact(subtotalCents, discountCents);
    }
}

public final class CustomerNotFoundException extends RuntimeException {
    public CustomerNotFoundException(String customerId) {
        super("Customer not found: " + customerId);
    }
}
```

The application class receives these contracts via its constructor:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;

public final class IssueInvoiceHandler {
    private final CustomerReader customers;
    private final InvoiceRepository invoices;
    private final NotificationGateway notifications;
    private final DiscountPolicy discounts;
    private final Clock clock;

    public IssueInvoiceHandler(
        CustomerReader customers,
        InvoiceRepository invoices,
        NotificationGateway notifications,
        DiscountPolicy discounts,
        Clock clock
    ) {
        this.customers = Objects.requireNonNull(customers);
        this.invoices = Objects.requireNonNull(invoices);
        this.notifications = Objects.requireNonNull(notifications);
        this.discounts = Objects.requireNonNull(discounts);
        this.clock = Objects.requireNonNull(clock);
    }

    public Invoice issue(IssueInvoiceCommand command) {
        Customer customer = customers.findById(command.customerId())
            .orElseThrow(() -> new CustomerNotFoundException(command.customerId()));

        LocalDate today = LocalDate.now(clock);
        long discount = discounts.discountCents(
            customer.isVip(), command.subtotalCents(), today
        );

        Invoice invoice = new Invoice(
            command.invoiceId(),
            customer.id(),
            command.subtotalCents(),
            discount
        );

        invoices.save(invoice);
        notifications.sendInvoiceIssued(customer.email(), invoice.id());
        return invoice;
    }
}
```

The `Customer`, `Invoice`, `IssueInvoiceCommand`, and `CustomerNotFoundException` types are illustrative application models. What matters is that the handler no longer instantiates database clients, reads wall-clock dates, or calls mail SDKs. Those dependencies are supplied from outside.

The `save` then notify order in the example reflects the chosen behavior to illustrate. When migrating legacy code, preserve the exact observed order if it is part of the contract. If saving succeeds while sending email fails, the system might need an outbox or retry mechanism; do not introduce transaction changes during a purely structural extraction step.

## 6. Using Fakes to Test the Extracted Flow

Once dependencies are injected, you can create small fakes for each test. The fake repository keeps invoices in memory; the fake notification records send requests:

```java
import java.util.ArrayList;
import java.util.List;

final class InMemoryInvoiceRepository implements InvoiceRepository {
    private final List<Invoice> saved = new ArrayList<>();

    @Override
    public void save(Invoice invoice) {
        saved.add(invoice);
    }

    List<Invoice> savedInvoices() {
        return List.copyOf(saved);
    }
}

record SentNotification(String email, String invoiceId) {}

final class RecordingNotificationGateway implements NotificationGateway {
    private final List<SentNotification> sent = new ArrayList<>();

    @Override
    public void sendInvoiceIssued(String email, String invoiceId) {
        sent.add(new SentNotification(email, invoiceId));
    }

    List<SentNotification> sentMessages() {
        return List.copyOf(sent);
    }
}
```

A fake customer reader can provide fixed data:

```java
import java.util.Arrays;
import java.util.Map;
import java.util.Optional;
import java.util.stream.Collectors;

final class FixedCustomerReader implements CustomerReader {
    private final Map<String, Customer> customers;

    FixedCustomerReader(Customer... initialCustomers) {
        this.customers = Arrays.stream(initialCustomers)
            .collect(Collectors.toUnmodifiableMap(Customer::id, customer -> customer));
    }

    @Override
    public Optional<Customer> findById(String customerId) {
        return Optional.ofNullable(customers.get(customerId));
    }
}
```

In the test, instantiate fresh fakes and a fixed clock:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import org.junit.jupiter.api.Test;

class IssueInvoiceHandlerTest {
    @Test
    void calculatesSavesAndNotifiesForVipCustomer() {
        var customer = new Customer("C-1", true, "learner@example.test");
        var customers = new FixedCustomerReader(customer);
        var invoices = new InMemoryInvoiceRepository();
        var notifications = new RecordingNotificationGateway();
        var clock = Clock.fixed(
            Instant.parse("2026-12-30T10:00:00Z"), ZoneOffset.UTC
        );
        var handler = new IssueInvoiceHandler(
            customers, invoices, notifications, new DiscountPolicy(), clock
        );

        Invoice result = handler.issue(
            new IssueInvoiceCommand("INV-1", "C-1", 10_000L)
        );

        assertEquals(1_000L, result.discountCents());
        assertEquals(1, invoices.savedInvoices().size());
        assertEquals(result, invoices.savedInvoices().get(0));
        assertEquals(
            List.of(new SentNotification("learner@example.test", "INV-1")),
            notifications.sentMessages()
        );
    }
}
```

The test snippet assumes `Customer`, `Invoice`, and `IssueInvoiceCommand` records have accessors as used. It verifies the return value, saved state in the fake, and recorded message. Because fakes are created per test, data never leaks between cases.

## 7. Extracting Logic Piece by Piece, Not Moving Everything at Once

A practical roadmap usually consists of small steps:

1. **Record behavior:** write characterization tests for one valuable flow.
2. **Create seams:** wrap a static call or hard-to-swap dependency in a small interface/adapter.
3. **Control time and randomness:** inject `Clock`, ID generator, or random source when they affect outputs.
4. **Extract pure calculations:** move formulas or business decisions into functions/policies receiving explicit inputs.
5. **Write unit tests for the extracted part:** cover main branches and confirmed boundary values.
6. **Rerun characterization tests:** verify the public flow still preserves old behavior.
7. **Separate orchestration:** once dependencies are clear, move workflow logic to a handler/use case.
8. **Swap adapters gradually:** use real implementations in production and fakes in unit tests.
9. **Add integration tests:** verify mappings, queries, transactions, and real communication.

Change only one boundary or one related group of logic at a time. If a test fails, you can identify the exact recent step that caused the difference.

## 8. Working with Code That Has No Tests or Is Very Hard to Set Up

Sometimes characterization tests cannot be run immediately because a class depends heavily on external systems. You can proceed cautiously:

- Find a smaller public entry point or a flow with fewer dependencies to start.
- Run an integration test against a test database or sandbox seeded with dedicated data.
- Wrap static calls or constructors at the closest spot to create a seam.
- If dependencies cannot be swapped yet, use a temporary test harness to call the public API and record results.
- Record inputs, outputs, side effects, and environment required to reproduce.
- Once seams exist, add unit tests for extracted logic and keep a few integration tests protecting adapters.

You do not need a perfect test suite before editing a single line. However, before moving risky logic, have at least one way to observe current behavior so you know whether you altered it.

If a flow is too hard to test because dependencies cannot be instantiated, do not try to mock private methods or open up visibility just to test. Look for a meaningful boundary: an instantiated dependency, an I/O operation, an independent calculation, or a contract between two modules.

## 9. Preserving Behavior While Refactoring

Refactoring is changing structure without changing observable behavior. When extracting logic from hard-to-test code, watch out for details often changed accidentally:

- Order of querying, saving, and sending side effects.
- Rounding rules, numeric types, and overflow.
- Boundary conditions such as `<` versus `<=`, start dates, and end dates.
- Handling of `null`, empty collections, and missing data.
- Exception types, when they are thrown, and error mappings.
- Transaction boundaries, commit/rollback, and retries.
- Element order in outputs.
- Normalization of timezones, locales, encodings, and strings.

Do not arbitrarily "clean up" these behaviors while merely moving code. If a behavior looks wrong, capture it in a separate test and confirm requirements before changing it.

### Comparing Old and New Outputs

In some cases, you can run old and new logic on the same dataset in a test to compare results. This is helpful when an algorithm has many branches or diverse real-world data. However:

- Run both only if execution does not trigger duplicate side effects.
- Use copied data or pure inputs; never send two emails or record two real transactions.
- Document intentional differences and unintended differences.
- Do not use output comparison as an excuse to keep a bug already confirmed to need fixing.

For complex outputs, snapshots/golden masters can help get started, though fixtures must remain small, readable, and reviewable. Overly large snapshots or ones with random timestamps/IDs can make tests noisy and hide important diffs.

## 10. Handling Databases and Side Effects When Extracting Logic

When an old method both writes to a database and sends notifications, clarify ordering and error semantics. For example:

| Situation | Question to resolve |
|---|---|
| Database write fails | Is sending a notification allowed? Usually must be defined upfront: do not send if data was not committed. |
| Database write succeeds, email send fails | Does the invoice remain saved? Is there retry, an outbox, or a separate delivery status? |
| Email sends successfully but response times out | How to avoid duplicate sends on retry? |
| Two concurrent requests | Could two invoices be created or overwrite each other? |
| Transaction rollback | Are side effects outside the database rolled back? |

A fake repository can test orchestration flow and in-memory state, yet it does not prove real database transactions work properly. Keep integration tests for transactions, constraints, locking, and mappings. For asynchronous or high-reliability side effects, consider an outbox and idempotency per system requirements.

## 11. Harmful Ways of Extracting Logic

| Practice | Problem | Better approach |
|---|---|---|
| Rewriting the whole class before having tests | Hard to tell where discrepancies come from | Write characterization tests and change in small steps. |
| Testing only private methods | Tests couple to internal structure and do not protect contracts | Test via public behavior; extract meaningful logic into separate functions/classes. |
| Mocking everything | Tests mirror implementation and are brittle to maintain | Use real domain objects, fakes for ports, and mocks for key interactions. |
| Creating interfaces for every class | Adds complexity without useful seams | Separate truly varying dependencies or real side effects. |
| Fixing bugs simultaneously with refactoring without clear separation | Cannot tell if a red test is from structural change or requirement change | Record behavior, create bug test, and apply intentional edits. |
| Replacing `LocalDate.now()` with a fixed date in production | Breaks real runtime behavior | Inject `Clock`; production uses system clock, tests use fixed clock. |
| Treating an overly simplistic fake database as integration proof | Misses SQL, transactions, and constraints | Run integration tests with a compatible database. |
| Reordering side effects during extraction | Can alter data or send notifications at the wrong time | Record current order and test the contract. |

## 12. Checklist Before Extracting Logic

- [ ] Identified one concrete public flow to start with.
- [ ] Have characterization tests or a reliable way to observe current behavior.
- [ ] Expected values reflect existing behavior; known bugs are tracked separately.
- [ ] Listed hidden dependencies: database, clock, random, files, network, config, and singletons.
- [ ] Picked the smallest suitable seam for each dependency needing control.
- [ ] Extracted calculations or decisions accept explicit inputs and cause no side effects themselves.
- [ ] New unit tests check main branches and edge cases.
- [ ] Characterization tests still pass after every logic move.
- [ ] Side-effect ordering, exceptions, transactions, and rounding rules are preserved.
- [ ] Real adapters have integration tests for properties fakes cannot simulate.

## 13. Practice Exercise

A class `LegacySubscriptionService` has a `renew(subscriptionId)` method that does all of the following:

- Reads the subscription from a static DAO.
- Calls `LocalDate.now()` to check expiration date.
- Calculates renewal fee by plan tier.
- Writes the new expiration date to the database.
- Sends a confirmation email via a static mail client.

Proceed step by step:

1. Write characterization tests for BASIC and PREMIUM plans, including active and expired cases. Verify boundary dates according to current behavior.
2. List hidden dependencies and side effects; identify which outcomes need observation.
3. Create `SubscriptionReader`, `SubscriptionRepository`, `NotificationGateway`, and a time seam using `Clock` or an equivalent abstraction.
4. Extract fee calculation and expiration date rules into a `RenewalPolicy` taking explicit data.
5. Write unit tests for the policy using fixed dates and clear expected values.
6. Create a fake repository and a recording notification gateway to test the use case without calling the real database or email.
7. Keep integration tests verifying the database adapter updates properly and the email adapter maps requests correctly.
8. Add a test for the save-failure case to verify the notification policy is enforced properly.

When finished, explain at each step which seam was created, which logic was extracted, and which characterization tests prove old behavior remained intact.

## Conclusion

To extract logic from hard-to-test code, start by observing current behavior through characterization tests. Next, create seams for databases, time, randomness, and external services; extract pure calculations with explicit inputs; and move orchestration into a use case receiving dependencies via constructor. Each step must keep regression tests runnable and clearly separate refactoring from requirement changes. Fakes enable fast application-flow testing, while integration tests keep protecting details fakes cannot simulate. This incremental migration brings legacy code into the Red–Green–Refactor cycle while keeping risk under control.
