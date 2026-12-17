# Creating Dependency Seams with Controlled Changes

When working with legacy code, a feature may directly call the database, read the system clock, instantiate an HTTP client, or initialize an external service right inside a method. Such tightly coupled dependencies make it hard for tests to control data, reproduce bugs, and verify behavior without running the entire system. Meanwhile, a massive change to "clean up" everything at once can introduce regressions because the team does not yet fully understand the old behavior.

A safe approach is to create a **seam (dependency separation point)**: a place in the program's structure where you can alter behavior without editing the code calling that behavior. You create a seam with a small change, keep the application running normally, and use test doubles to verify behavior through the new separation point. Once reliable feedback is in place, the team can continue expanding or improving the design.

This lesson belongs to the `SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT` module, chapter **Existing Code**. The module teaches practicing Test-Driven Development through the Red–Green–Refactor cycle, using JUnit, test doubles, edge-case testing, and dependency handling to get fast feedback and modify code safely.

## 1. What Is a Seam and What Problem Does It Solve?

In legacy-code techniques, a seam is a place where you can alter the behavior of a program without editing in that place—specifically without directly modifying the piece of code under test. An **enabling point** is the place where you decide which implementation to use at that seam.

For example, an order-creation service calls `new PaymentClient()` directly inside a method. Every time a test runs, it instantiates the real client and might send an external request. If the service receives a `PaymentPort` via its constructor, tests can pass a stub or fake, while the production application passes the real payment adapter. The interface and constructor form the seam; the application configuration choosing the real adapter or fake is the enabling point.

Seams are useful when you need to:

- Replace an external service with a stub, fake, or mock so tests do not depend on the network.
- Fix the clock or ID generator to test time and deterministic data.
- Replace a real repository with an in-memory repository to test business rules.
- Isolate a piece of legacy code when you cannot yet rewrite or re-architect the entire system.
- Migrate gradually from an old implementation to a new one while keeping the same usage contract.

A seam is not an end in itself. Do not create an interface for every class or wrap every call. Create separation points where dependencies are blocking behavioral testing or making changes high-risk.

## 2. Identifying Tightly Coupled Dependencies

Before modifying code, look for what a method instantiates, accesses directly, or reads from the environment. Common signs include:

| Code smell | Why it is hard to test | Seam you can create |
|---|---|---|
| `new HttpClient()` or `new PaymentClient()` inside a method | Tests cannot swap the external service response | Pass an interface/adapter via constructor |
| `DriverManager.getConnection(...)` or direct database calls | Tests require a real database and data | Extract a repository or gateway |
| `System.currentTimeMillis()` or `LocalDate.now()` | Tests depend on execution time | Pass `Clock` or a time source |
| `UUID.randomUUID()` or `new Random()` | Output changes between runs | Pass an ID generator or random source |
| Reading files via a hardcoded path | Tests depend on machine files and environment | Pass `Path`, a file-reading interface, or input content |
| Calling static methods with side effects | Hard to replace in tests | Wrap the call in an object adapter |
| Global singleton holding state | Tests interfere with each other | Move state and lifecycle into the composition root |

Not every `new` is a problem. Creating value objects, collections, or pure low-cost objects usually does not need a seam. Pay attention when the created object performs I/O, holds shared state, depends on time/environment, or communicates with another system.

## 3. Example: Legacy Service Instantiating Payment Dependencies Directly

Suppose the current system has an order-placement service like this:

```java
final class LegacyOrderService {
    Order placeOrder(OrderDraft draft) {
        InventoryClient inventory = new InventoryClient();
        if (!inventory.hasStock(draft.sku(), draft.quantity())) {
            throw new InsufficientStockException(draft.sku());
        }

        PaymentClient payment = new PaymentClient();
        PaymentResult result = payment.charge(draft.totalInVnd());
        if (!result.approved()) {
            throw new PaymentDeclinedException();
        }

        Order order = Order.from(draft);
        order.markPaid();
        new JdbcOrderRepository().save(order);
        return order;
    }
}
```

This method instantiates three dependencies with side effects: checking inventory, charging payment, and writing to the database. A test wanting to check "when stock is insufficient, do not send a payment request" must be able to invoke or replace those clients and repository. Because they are instantiated directly inside the method, tests have no place to supply controlled responses.

Rewriting the whole service or swapping frameworks right away could make the change scope too large. Instead, find the smallest seams for the dependencies that need to be controlled first.

## 4. Creating Seams with Interfaces and Constructor Injection

A controlled change is to define small contracts for dependencies and allow a constructor to accept implementations. A default constructor can still wire production adapters so existing callers continue working during the transition.

```java
import java.util.Objects;

interface InventoryPort {
    boolean hasStock(String sku, int quantity);
}

interface PaymentPort {
    PaymentResult charge(long amountInVnd);
}

interface OrderStore {
    void save(Order order);
}

final class OrderService {
    private final InventoryPort inventory;
    private final PaymentPort payment;
    private final OrderStore orders;

    // Legacy composition root can still use the default constructor.
    OrderService() {
        this(new InventoryClientAdapter(),
             new PaymentClientAdapter(),
             new JdbcOrderStore());
    }

    // Seam for tests and dependency injection configuration.
    OrderService(InventoryPort inventory,
                 PaymentPort payment,
                 OrderStore orders) {
        this.inventory = Objects.requireNonNull(inventory);
        this.payment = Objects.requireNonNull(payment);
        this.orders = Objects.requireNonNull(orders);
    }

    Order placeOrder(OrderDraft draft) {
        if (!inventory.hasStock(draft.sku(), draft.quantity())) {
            throw new InsufficientStockException(draft.sku());
        }

        PaymentResult result = payment.charge(draft.totalInVnd());
        if (!result.approved()) {
            throw new PaymentDeclinedException();
        }

        Order order = Order.from(draft);
        order.markPaid();
        orders.save(order);
        return order;
    }
}
```

The `InventoryClientAdapter`, `PaymentClientAdapter`, and `JdbcOrderStore` classes are production adapters implementing the respective interfaces. They can continue calling the legacy APIs; introducing seams does not require changing how external systems are contacted immediately.

The default constructor preserves the old way of creating the service during the transition. In a system that already has a composition root or dependency injection framework, real adapters can be configured at application startup and the default constructor removed once all callers are migrated. The dependency-accepting constructor should have visibility appropriate for the project structure—for example, package-private if only tests in the same package need it.

The key point is that the order-placement logic now depends on the `InventoryPort`, `PaymentPort`, and `OrderStore` contracts, rather than directly on client instantiation or persistence details. Tests can control each response via the constructor.

## 5. Using Test Doubles at the New Seam

Once seams exist, you can write tests focused on `OrderService` behavior. For example, using a stub for inventory, a simple spy for the payment gateway, and a fake for order storage:

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingPaymentPort implements PaymentPort {
    private int chargeCalls;

    @Override
    public PaymentResult charge(long amountInVnd) {
        chargeCalls++;
        return PaymentResult.approvedResult();
    }

    int chargeCalls() {
        return chargeCalls;
    }
}

final class InMemoryOrderStore implements OrderStore {
    private final List<Order> saved = new ArrayList<>();

    @Override
    public void save(Order order) {
        saved.add(order);
    }

    List<Order> savedOrders() {
        return List.copyOf(saved);
    }
}
```

Test checking insufficient stock:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void doesNotChargeOrSaveOrder_whenInventoryIsInsufficient() {
    InventoryPort noStock = (sku, quantity) -> false;
    RecordingPaymentPort payment = new RecordingPaymentPort();
    InMemoryOrderStore orders = new InMemoryOrderStore();
    OrderService service = new OrderService(noStock, payment, orders);

    assertThrows(InsufficientStockException.class,
            () -> service.placeOrder(validDraft()));

    assertEquals(0, payment.chargeCalls());
    assertTrue(orders.savedOrders().isEmpty());
}
```

The test calls no real warehouse, payment gateway, or database. It verifies an important contract: when stock is insufficient, the service throws the appropriate exception and triggers neither a payment charge nor an order save.

Another test can verify successful payment:

```java
@Test
void savesPaidOrder_whenInventoryAndPaymentAreApproved() {
    InventoryPort availableStock = (sku, quantity) -> true;
    RecordingPaymentPort payment = new RecordingPaymentPort();
    InMemoryOrderStore orders = new InMemoryOrderStore();
    OrderService service = new OrderService(availableStock, payment, orders);

    Order result = service.placeOrder(validDraft());

    assertEquals(OrderStatus.PAID, result.status());
    assertEquals(1, payment.chargeCalls());
    assertEquals(1, orders.savedOrders().size());
}
```

These tests verify behavior through the service's public API and observe meaningful interactions at the boundaries. If you only need to verify order status, asserting on the return value suffices; only add call counters or mock verification when not calling or calling exactly once is part of the contract.

## 6. Creating Seams for Clocks and Time Data

System time is a commonly hidden dependency. Legacy code may call `LocalDate.now()` or `Instant.now()` in many places. Tests run on different days can yield different results, especially for expiration dates, account lockouts, or token lifetimes.

In Java, `java.time.Clock` is a built-in seam:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

final class PasswordResetService {
    private final Clock clock;

    PasswordResetService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    Instant expiresAt() {
        return Instant.now(clock).plus(Duration.ofMinutes(15));
    }
}
```

Test passing a fixed clock:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void setsResetExpiryFifteenMinutesAfterCurrentTime() {
    Instant now = Instant.parse("2026-04-10T10:00:00Z");
    Clock clock = Clock.fixed(now, ZoneOffset.UTC);
    PasswordResetService service = new PasswordResetService(clock);

    assertEquals(now.plus(Duration.ofMinutes(15)), service.expiresAt());
}
```

In production, configure `Clock.systemUTC()` or a clock matching the application's time zone rule. Tests can check exact timestamps without waiting on the real clock. When creating a time seam, clarify whether the rule uses an instant, a local date, or a business time zone; do not convert time zones arbitrarily just to make tests easier to write.

If legacy code has many scattered time calls, you can start with a small wrapper or pass `Clock` into the component being changed. Avoid replacing every call across the whole system in a single commit if test coverage is not yet in place.

## 7. Common Types of Seams

There are multiple ways to create seams. Choose the least invasive option that still creates a clear control point.

| Seam type | How it works | Suitable example |
|---|---|---|
| Object seam | Swap implementation via polymorphism or interface | `PaymentPort` receives real adapter or stub |
| Constructor seam | Supply dependencies at object creation | Constructor accepts repository or `Clock` |
| Parameter seam | Pass value/strategy into a method | Pass current date or policy into a calculation |
| Factory seam | Replace where objects are created | Pass `PaymentClientFactory` instead of direct `new` |
| Wrapper/adapter seam | Wrap a static API or hard-to-replace library | Wrap `LegacyMailer.send(...)` behind `NotificationPort` |
| Link/build seam | Select implementation at link or build configuration | Choose adapter by profile or deployment module |

### Object Seam

An object calls an interface rather than a concrete class. This is usually the clearest option in Java when a dependency has a stable contract and needs substitution in tests.

### Parameter Seam

If behavior depends only on a single varying value, passing that value may suffice. For example, instead of calling `LocalDate.now()` inside `isExpired()`, the method can take a reference date. This approach is simple, though it should not make the production API awkward; an overload or a service accepting `Clock` may be better.

### Factory Seam

If you need to control creation of a complex object, passing a factory lets tests provide an alternative implementation. However, if there is only one dependency and constructor injection is enough, a factory may be an unnecessary layer of abstraction.

### Wrapper Seam for Static APIs

When you cannot change a legacy library or static method, create a thin object adapter wrapping the call. Tests swap the adapter; production adapter code continues calling the static API. This isolates the boundary without rewriting the library.

## 8. Controlled Changes in Existing Code

Creating a seam should be a series of small changes, each verifiable. A practical sequence:

1. **Choose one behavior with clear risk:** for example, payment timeout handling or token expiration calculation.
2. **Read callers and dependencies:** identify who calls the method, what objects are created, and what side effects occur.
3. **Record current behavior:** add characterization tests for outcomes the system currently uses, even imperfect behavior that must be understood before changing.
4. **Find the narrowest seam:** pick one dependency blocking the test; do not abstract the whole system.
5. **Create the substitution point:** add an interface, constructor parameter, factory, or wrapper while keeping current production wiring.
6. **Run existing tests:** confirm structural changes did not alter behavior.
7. **Write tests through the seam:** supply stubs/fakes to produce success, decline, timeout, or edge cases.
8. **Make the small change:** modify only the logic needed for the current test; run new tests and regression tests.
9. **Migrate callers incrementally:** when ready, move instantiation to the composition root or DI container.
10. **Remove transition paths:** delete old constructors or temporary adapters only when no callers depend on them and tests confirm behavior.

Not every project needs all ten steps or a separate test for each step. Adjust according to risk and familiarity with the code. For lightly tested code with many side effects, writing characterization tests before extracting seams usually reduces risk.

## 9. Characterization Tests Before Changing

Characterization tests (tests recording current behavior) help describe what legacy code does, especially when requirements documentation is incomplete. The initial goal is to capture observable behavior so developers understand the impact of introducing a seam.

For instance, an old function computes expiration by adding 30 local days. Before changing how time is handled, write a test capturing the outcome callers currently rely on. After introducing `Clock`, that test must keep passing if the only goal was to swap the time source.

Characterization tests do not by themselves prove old behavior is business-correct. If you discover the old behavior is wrong, separate two tasks:

- The first change introduces the seam and preserves current behavior to reduce structural risk.
- The next change fixes behavior according to confirmed requirements with a new test.

This separation helps reviewers see which change only enables control and which actually alters rules.

## 10. Preserving Production Behavior During the Transition

When adding constructors or interfaces, keep the production execution path working as before. Common ways include:

- Keep the old constructor and have it call the new constructor with production adapters.
- Use a default factory to create the current implementation.
- Configure real adapters at the composition root, where the application centralizes object-graph construction.
- Keep the order of side effects unchanged until tests and an explicit decision authorize changing it.
- Do not change timeouts, retries, transactions, or error handling in the same change just because you touched that dependency.

Compatibility constructors should only live during the transition. After callers are updated to constructor injection, the default constructor can be removed to force configuration sites to provide dependencies explicitly. When to remove it depends on application scope and deployment workflow.

Be careful with two constructors that could produce inconsistent configuration. If a dependency is required, check for `null` in the constructor and do not provide arbitrary public setters to mutate it mid-lifecycle.

## 11. Seam Approaches That Can Introduce Risk

Not every way of creating a substitution point is a good change. Some practices can increase risk:

| Approach | Risk | Safer approach |
|---|---|---|
| Changing the entire architecture to test a small branch | Large scope, hard to isolate regression causes | Extract one dependency at a time |
| Creating an interface for every class | Lots of abstractions with no value | Only create seams at boundaries with side effects or needing substitution |
| Using a global service locator | Dependencies are hidden and tests can interfere | Pass dependencies explicitly via constructor |
| Adding setters to swap every dependency | Object can enter an unconfigured state | Use constructors for required dependencies |
| Deeply mocking internal methods | Tests lock tightly to implementation | Verify behavior through public APIs and boundaries |
| Changing business logic at the same time as introducing seams | Hard to separate structural bugs from behavioral bugs | Preserve behavior first; change rules in a separate step |
| Using fakes incompatible with real adapters | Unit tests pass while production fails | Share contract tests and have integration tests |
| Removing old constructors or APIs too early | Unmigrated callers break | Migrate callers under control before removing old paths |

## 12. TDD After the Seam Is Created

Once a seam exists, tests can verify behavior with controlled dependencies. Continue the Red–Green–Refactor cycle:

1. **Red:** write a test for a confirmed rule, using a stub/fake at the seam to set up needed conditions. Run the test and verify it fails because the behavior is not yet supported.
2. **Green:** implement the minimal code to make the test pass. Do not change expected values just to make the test green.
3. **Refactor:** improve the structure of the SUT, adapters, or test doubles while keeping confirmed behavior intact.
4. **Integration verification:** run tests with the real adapter at the appropriate layer to confirm the seam and production implementation follow the same contract.

For example, stub `PaymentPort` to return a decline to test that an order does not transition to `PAID`. Once the test passes, refactoring can change how results are persisted or extract an adapter without altering expectations. Separate integration tests verify the payment adapter sends the right request and interprets provider responses properly.

Test doubles control responses, but they do not verify that a real provider works properly. Thus, seams enable unit tests, while contract tests and integration tests verify real boundaries.

## 13. Checklist Before Completing a Seam Change

- [ ] Identified the specific dependency blocking safe testing or modification.
- [ ] Read callers and understood related side effects.
- [ ] Have characterization tests or suitable evidence of current behavior when risk warrants it.
- [ ] The new seam is narrow enough and named to reflect the real contract.
- [ ] The current production implementation is still supplied via a clear configuration path.
- [ ] Tests can pass stubs, fakes, or mocks without calling real services.
- [ ] Tests check observable behavior, not internal details outside the contract.
- [ ] Structural changes did not accidentally alter timeouts, retries, side-effect ordering, or business rules.
- [ ] New tests and relevant regression tests all pass.
- [ ] Appropriate integration or contract tests exist for real adapters.
- [ ] Transition paths are removed only after callers are migrated and safety evidence exists.

Creating seams through controlled changes brings a piece of legacy code under test coverage without rewriting the entire system. When dependencies are supplied through a clear substitution point, JUnit can use test doubles to verify deterministic behavior while production adapters keep connecting to real systems. Combining characterization tests, small edits, and Red–Green–Refactor helps the team understand behavior before modifying it, catch regressions early, and gradually improve design with lower risk.
