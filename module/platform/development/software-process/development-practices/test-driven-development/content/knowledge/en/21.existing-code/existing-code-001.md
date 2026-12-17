# Challenges of Applying TDD to Untested Code

In the **Existing Code** chapter of the **SOFTWARE_PROCESS_DEVELOPMENT_PRACTICES_TEST_DRIVEN_DEVELOPMENT** module, applying Test-Driven Development (TDD) to a system without tests is harder than developing a new feature. Existing code may have served users for years, yet its actual behavior is not fully documented. A small change can affect another flow, and writing tests right away can force developers to understand a large block of code with many dependencies and side effects.

A safe approach is to create a testable area around the part that needs to change, record current behavior with characterization tests, and then proceed in small slices following Red–Green–Refactor. You do not need to write tests for the entire system before making a change. Prioritize the behavior being changed, risky boundaries, and rules that can be confirmed with clear examples.

## Why Is Untested Code Hard to Apply TDD To?

In new code, developers can usually design APIs and dependencies to be testable. In legacy code, the design has been shaped by development history, changing requirements, infrastructure constraints, and earlier decisions. Some common challenges include:

- **Incomplete knowledge of current behavior:** documentation may be outdated, rules are scattered across conditionals, and people who understood the system are no longer involved.
- **Hidden dependencies:** methods open connections themselves, read the system clock, access static variables, or call external services.
- **Mixed responsibilities:** a single method reads data, performs calculations, writes to the database, sends emails, and handles errors.
- **Lack of dependency substitution points:** you cannot pass in a fake or stub because the code instantiates dependencies directly.
- **Global state:** singletons, static caches, or shared data make results depend on execution order.
- **Hard-to-undo side effects:** operations may send messages, create transactions, or update multiple tables.
- **Long run times and complex environments:** multiple services must be started just to execute one test.
- **Unclear contracts:** callers may be relying on accidental behavior that nobody wrote down as a requirement.

These problems do not mean you have to rewrite the system. A full rewrite usually creates a long period without test protection and can lose behaviors that are not yet fully understood. Instead, start from a specific change and build enough testability around that area.

## Distinguishing Characterization Tests from New Requirement Tests

When legacy code is not yet well understood, you need to distinguish between two kinds of tests.

A **characterization test** records what the program currently does for a specific input. The initial goal is to describe observed behavior, even if that behavior is undocumented.

An **acceptance or regression test for a requirement** verifies the behavior the product needs to have. The expected result is determined from the agreed business requirement, not merely from the code's current output.

The two types can overlap when current behavior matches the contract. However, if current code has a bug, you should not turn that bug into the desired rule just because a characterization test is green.

For example, a legacy system calculates shipping fees. A characterization test might record the current result for several addresses and weights. After verifying with the product owner, the team might discover that one group of postal codes is being calculated incorrectly. In that case:

- Keep the tests describing valid behavior that must be preserved.
- Write a new requirement test for the correct calculation.
- Clearly note which tests describe the current state and which protect the target behavior.
- Fix the code to meet the agreed contract.

Do not change the expected value just to make a test green before understanding why the old result differs from the desired result.

## Starting with a Small Change Area

Do not start with the goal of "covering the entire system." Choose a change with a clear scope, such as:

- Fixing a discount calculation for one customer type.
- Adding data validation before saving.
- Changing an order status transition rule.
- Fixing how responses from a payment gateway are handled.
- Adding a field to an API result.
- Fixing a bug in handling an edge case that has been reproduced.

Prioritize code areas with high business value, frequent changes, or high risk when modified. Identify the relevant inputs, outputs, state, and side effects. Then find the nearest public call site where behavior can be observed.

A large internal method may be difficult to test directly. However, if it is called through a service, API, or command handler, start at that boundary. Testing at the boundary records the behavior that callers actually use and enables refactoring the internals later.

## Recording Current Behavior with a Characterization Test

Suppose a system has a service that calculates an order total. Legacy code might read the customer from a static database class, obtain the current date directly, and compute the discount in the same method:

~~~java
final class LegacyOrderService {
    long totalFor(String customerId, List<OrderLine> lines) {
        Customer customer = LegacyDatabase.findCustomer(customerId);

        long subtotal = lines.stream()
            .mapToLong(line -> line.unitPrice() * line.quantity())
            .sum();

        if (customer.isVip()
                && LocalDate.now().isBefore(customer.vipUntil())) {
            subtotal = subtotal * 90 / 100;
        }

        return subtotal;
    }
}
~~~

This example illustrates a hard-to-test pattern: the method accesses the database and reads the system date itself. Before changing the structure, find out how to create customer data and invoke the service in the current environment.

A characterization test can use a test database fixture to record an existing behavior:

~~~java
@Test
void recordsCurrentTotalForVipCustomer() {
    TestDatabase.insertCustomer(
        "C-101",
        true,
        LocalDate.MAX
    );

    LegacyOrderService service = new LegacyOrderService();

    long total = service.totalFor(
        "C-101",
        List.of(new OrderLine(100_000, 2))
    );

    assertEquals(180_000, total);
}
~~~

This example assumes the execution date is before the expiration date and the VIP rule currently applies a 10% discount. In a real test, you need to fix the time or choose an appropriate date fixture to avoid depending on the run date. If you cannot control the clock yet, note this limitation and introduce a time seam in the next step.

The first test may be slow because it has to initialize the database. Even so, it provides an observation point for current behavior. Once a protective test is in place, you can extract the calculation logic from the database to create a faster test feedback loop.

## Creating Seams to Control Dependencies

A seam is a point in the design that lets you alter how a piece of code is called or what it depends on without rewriting the entire system. Seams can be created using constructor injection, interfaces, function parameters, wrappers, or method extraction.

The goal is not to add abstractions everywhere. Create a seam specifically at the dependency that is blocking behavioral testing.

Common seam types:

| Seam type | How to create | When useful |
|---|---|---|
| Object seam | Inject an interface or collaborator via constructor | Database, gateway, repository, clock |
| Function seam | Pass a function or callback | Reading time, generating IDs, replaceable calculations |
| Wrapper seam | Wrap a static API or external library in a small class | Legacy code calls a static API that is hard to mock |
| Branch seam | Gradually shift old calls to a new abstraction | Swapping an adapter or implementation without changing callers all at once |
| Data seam | Make input/output data explicit via DTOs or value objects | Separating pure logic from I/O |

A good seam has a small contract, a clear name, and wraps only what needs to be controlled. Avoid creating an interface for every class just to mock; plain, fast, deterministic objects should usually be used directly.

## Injecting Clock and Repository Without Changing Behavior

Continuing the example above, extract the database and time into two injectable dependencies. Keep the default constructor so existing callers continue working during the transition:

~~~java
import java.time.Clock;
import java.time.LocalDate;
import java.util.List;

interface CustomerReader {
    Customer findById(String customerId);
}

final class LegacyOrderService {
    private final CustomerReader customers;
    private final Clock clock;

    LegacyOrderService() {
        this(LegacyDatabase::findCustomer, Clock.systemDefaultZone());
    }

    LegacyOrderService(CustomerReader customers, Clock clock) {
        this.customers = customers;
        this.clock = clock;
    }

    long totalFor(String customerId, List<OrderLine> lines) {
        Customer customer = customers.findById(customerId);

        long subtotal = lines.stream()
            .mapToLong(line -> line.unitPrice() * line.quantity())
            .sum();

        LocalDate today = LocalDate.now(clock);

        if (customer.isVip() && today.isBefore(customer.vipUntil())) {
            subtotal = subtotal * 90 / 100;
        }

        return subtotal;
    }
}
~~~

The default constructor preserves the old way of instantiating the service for the application. The second constructor allows tests to supply a controllable `CustomerReader` and `Clock`.

Unit tests can use a fake reader and `Clock.fixed`:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LegacyOrderServiceUnitTest {
    @Test
    void appliesVipDiscountBeforeExpiry() {
        CustomerReader customers = id -> new Customer(
            id,
            true,
            LocalDate.of(2026, 12, 31)
        );
        Clock clock = Clock.fixed(
            Instant.parse("2026-06-01T00:00:00Z"),
            ZoneOffset.UTC
        );
        LegacyOrderService service =
            new LegacyOrderService(customers, clock);

        long total = service.totalFor(
            "C-101",
            List.of(new OrderLine(100_000, 2))
        );

        assertEquals(180_000, total);
    }
}
~~~

Now the calculation rule can be tested quickly in memory. The initial database test remains valuable for verifying the default constructor and real adapter. The two kinds of tests provide different evidence.

When adding a seam, do not change the business formula, database structure, and API at the same time. First, only change how dependencies are obtained, rerun the characterization test, and only then proceed to change behavior.

## Separating Pure Logic from I/O

An old method may mix several tasks:

1. Reading data from the database.
2. Checking state.
3. Calculating.
4. Writing data.
5. Sending messages or emails.

Identify which part is a pure rule that can take data through parameters and return a result. That part is usually the easiest to test.

For example, extract the price calculation into a policy:

~~~java
final class OrderPricing {
    long total(Customer customer, List<OrderLine> lines, LocalDate today) {
        long subtotal = lines.stream()
            .mapToLong(line -> line.unitPrice() * line.quantity())
            .sum();

        if (customer.isVip() && today.isBefore(customer.vipUntil())) {
            return subtotal * 90 / 100;
        }

        return subtotal;
    }
}
~~~

The service orchestrates I/O and calls the policy:

~~~java
final class OrderService {
    private final CustomerReader customers;
    private final Clock clock;
    private final OrderPricing pricing;

    OrderService(
        CustomerReader customers,
        Clock clock,
        OrderPricing pricing
    ) {
        this.customers = customers;
        this.clock = clock;
        this.pricing = pricing;
    }

    long totalFor(String customerId, List<OrderLine> lines) {
        Customer customer = customers.findById(customerId);
        LocalDate today = LocalDate.now(clock);

        return pricing.total(customer, lines, today);
    }
}
~~~

You can test `OrderPricing` with real objects, without mocks:

~~~java
@Test
void doesNotApplyVipDiscountOnExpiryDate() {
    Customer customer = new Customer(
        "C-101",
        true,
        LocalDate.of(2026, 6, 1)
    );
    OrderPricing pricing = new OrderPricing();

    long total = pricing.total(
        customer,
        List.of(new OrderLine(100_000, 2)),
        LocalDate.of(2026, 6, 1)
    );

    assertEquals(200_000, total);
}
~~~

Extracting logic does not automatically guarantee the code is right. Characterization tests protect old behavior while extraction happens; new tests verify the rules once the contract has been clarified.

## When You Cannot Test the Entire Flow

Some systems can only be executed through the user interface, a batch job, or a heavy integration environment. If you cannot write a unit test yet, find a way to test a smaller slice:

- Call a public method with isolated test data.
- Extract a calculation or mapper into a small class.
- Wrap a static dependency with an adapter.
- Create a test harness or command specifically for the test environment.
- Record the output of a stable input with a characterization test.
- Use small fixture data instead of copying all of production.

If you cannot create a seam right away, a slow integration test can still be a first step. Once it protects the behavior, improve testability in subsequent changes. Do not let the lack of unit tests become a reason to postpone all testing.

## Golden Master and Snapshot Tests: Use Intentionally

For systems that produce large or complex output, it can be hard to write expected values manually. A golden master (or approval/snapshot test in some tools) saves the current output to compare against subsequent runs.

For example, a CSV report with hundreds of columns can be generated from a stable fixture and compared against a reviewed expected file. This is useful when you need to detect unintended changes in output.

However, golden masters carry risks:

- They record existing bugs as well if the content is not inspected before acceptance.
- A small unrelated change can create a large diff.
- Snapshots can obscure business meaning if you only look at a file without specific assertions.
- If the data contains timestamps, random IDs, or unstable ordering, snapshots will be flaky.

To use them responsibly:

1. Create small, deterministic fixtures.
2. Normalize unstable data such as timestamps or auto-generated IDs.
3. Review the initial snapshot with someone who understands the contract.
4. Add specific assertions for important rules.
5. Only update the golden master when an output change has been confirmed as intentional.

A snapshot is a change-detection tool, not an automatic source of truth about requirements.

## Controlling Time, Randomness, and Global State

Legacy code often calls non-deterministic sources directly:

- **`LocalDate.now()`** or **`Instant.now()`**.
- **`UUID.randomUUID()`** or a shared random generator.
- Environment variables and system properties.
- Mutable singletons or static caches.
- Threads, executors, and asynchronous callbacks.
- Hardcoded file paths or network ports.

These sources make tests depend on the machine, time of execution, and run order. Create seams to pass in controllable data or adapters:

- Inject **`Clock`** to test expiration dates and business dates.
- Inject an ID generator or use stable fixture IDs.
- Pass configuration through constructors instead of reading globals in the middle of logic.
- Create separate instances or reset state between cases.
- Use a fake scheduler or wait for a condition with a timeout instead of fixed sleeps.
- Use temporary directories and dynamically allocated ports when testing I/O.

Do not remove the product's random behavior just to make tests easier. Check how the application uses the random source and control that source at the boundary.

## Handling Databases and Transactions in Legacy Code

The database is often the hardest dependency because a legacy service may open its own connection, commit, and write to multiple tables. A test wrapping the service cannot roll back if the service uses its own connection and commits on its own.

You can proceed gradually:

1. Create a test database or a dedicated schema.
2. Write a characterization test for an important read/write behavior.
3. Route database operations through a repository or gateway with a small contract.
4. Allow passing a connection or transaction from outside if the architecture permits.
5. Use a fake repository for unit tests of orchestration logic.
6. Keep integration tests against a real database to verify SQL, constraints, and transactions.
7. Ensure cleanup deletes only data created by the test.

Do not assume a wrapping test transaction will roll back every operation. Verify that the code uses the same connection and does not commit on its own. If that cannot be guaranteed, use unique IDs or separate schemas for isolation.

## Adding Tests Without Freezing Old Bugs

A long-lived system may have incorrect behavior that users have adapted to or another system relies on. When writing characterization tests, clearly mark behaviors that must be kept and behaviors under investigation.

You can create a decision table:

| Observed behavior | Confirmed as contract? | How to handle |
|---|---|---|
| Result matches current requirement | Yes | Protect with a regression test |
| Accidental behavior callers depend on | Unclear | Investigate callers and confirm before changing |
| Confirmed bug | No | Write a test for the right requirement, then fix the behavior |
| Undocumented legacy output | Unclear | Use a temporary characterization test and review the expected result |
| Behavior no longer in use | No | May be removed after confirming no callers remain |

Do not treat a green test as proof that the behavior is business-correct. A test only confirms that the code produces the result written in the expected value. The quality of the expected value depends on understanding the requirements and users.

## When Large API or Structural Changes Are Needed

If a class has many callers, changing its signature directly can cause widespread edits. You can use a gradual transition technique:

- Add a new constructor or overload that accepts dependencies.
- Keep the old API and delegate it to the new implementation.
- Migrate one group of callers to the new API.
- Add tests for both the old and new paths during the transition if needed.
- Only consider removing the old API once no callers use it anymore.

For replacing an adapter or storage system, Branch by Abstraction can help the transition: create a stable interface, place both old and new implementations behind it, migrate callers incrementally, and then remove the old implementation once verified.

Do not maintain two processing paths longer than necessary. Document clear completion criteria for the migration so a temporary compatibility layer does not become permanent architecture.

## Small-Slice Strategy for Untested Code

A practical plan can follow this sequence:

1. **Choose a specific change:** identify the behavior or bug to address.
2. **Find the entry point:** identify callers and externally observable flows.
3. **Run a baseline:** verify how the current build and tests run, recording known baseline failures.
4. **Create minimal fixtures:** prepare reproducible data.
5. **Write a characterization test:** capture one or a few current behaviors directly related to the edit area.
6. **Create a small seam:** control the dependency blocking the test.
7. **Rerun old tests:** ensure the seam refactoring did not change behavior.
8. **Write the new requirement test:** describe the desired change and observe Red.
9. **Implement minimally:** reach Green with a small change.
10. **Refactor:** clarify responsibilities, names, and boundaries while tests stay green.
11. **Run related tests:** unit, integration, and important regression flows.
12. **Expand selectively:** add tests when the next change touches an unprotected area.

You do not need a full-coverage effort before delivering the first change. Each edit can leave that area safer with a valuable test.

## Example Red–Green–Refactor Sequence in Legacy Code

Suppose a new requirement states: VIP customers only receive a discount when the current date is still before the offer's expiration date. Legacy code already has the calculation, but no tests.

**Step 1 — Record the current state.** Create characterization tests for a VIP customer before expiry and a regular customer. Run the tests in an environment with stable fixtures to understand current results.

**Step 2 — Create a time seam.** Inject **`Clock`** and use **`Clock.fixed`** to test before expiry, on the expiry date, and after expiry. Keep the old constructor for existing callers.

**Step 3 — Write a test for the new requirement.** For example, on the exact expiration date, the customer no longer receives a discount. Run the test and confirm it fails because the old condition does not handle the boundary properly.

**Step 4 — Make a small fix.** Adjust the date comparison condition to reach Green. Rerun the characterization tests to ensure other valid behaviors remain intact.

**Step 5 — Refactor.** If the method still mixes customer lookup and calculation, extract the pure policy out of the service. Keep unit tests for the policy and integration tests for the repository.

**Step 6 — Verify the flow.** Run service-level or API-level tests if the change can affect callers and order state.

This is how you grow TDD from an untested area without redesigning the entire system.

## When the First Test Is Too Hard to Write

Sometimes a test cannot be written immediately because setup requires many services or the code lacks clear boundaries. Instead of giving up or building a massive set of mocks, shrink the problem:

- Test a pure function called by the large method.
- Use small fixture data to exercise a specific branch.
- Wrap a static or hard-to-instantiate dependency.
- Create an integration-level characterization test first.
- Extract part of the processing into a new method/class without changing behavior.
- Use logs or traces to understand the path, then turn observations into meaningful assertions.

If you cannot control a dependency at the moment, note that boundary and avoid claiming the test verifies that dependency. You can test local logic first, then add integration tests when a suitable environment is available.

## Common Mistakes When Introducing TDD into Legacy Code

- **Rewriting before understanding behavior:** loses implicit rules and introduces many changes at once.
- **Trying to cover the whole system before editing:** delays value and creates a huge test project that is hard to finish.
- **Mocking all dependencies:** tests only verify mocked scenarios instead of real logic.
- **Recording every current behavior as a contract:** accidentally freezes existing bugs.
- **Changing structure and behavior at the same time:** when a test fails, it is hard to pinpoint the cause.
- **Creating overly general seams:** abstractions become more complex than needed and obscure the design.
- **Using sleep or system time:** tests depend on timing and machine load.
- **Having only unit tests with fake databases:** misses SQL, migration, and transaction bugs.
- **Having only slow E2E tests:** feedback loop is too long to support frequent development.
- **Ignoring callers:** internal changes can break another unobserved flow.
- **Letting compatibility paths live forever:** transition layers increase execution paths and maintenance costs.

## Review Checklist Before Completing a Change

- The change scope and behaviors to protect are clearly identified.
- Tests exist describing current behavior directly related to the edit area.
- Expected values have been checked against the contract, not just copied from old output.
- Hard-to-control dependencies have appropriate seams.
- Tests use reproducible data and time.
- Seam-creating refactorings did not change observable behavior.
- New tests express the requested change and have failed for the right reason.
- The new implementation changes only what is necessary.
- Related old tests remain green after the change.
- Integration tests verify risky I/O boundaries.
- Test data and resources are isolated and properly scoped for cleanup.
- Temporary compatibility paths or adapters have clear removal conditions.

Applying TDD to untested code is a step-by-step trust-building process. Start from a valuable behavior, record the current state, verify expected values against the contract, create seams for dependencies, and expand tests around the change. When each small slice has clear evidence, the team can modify legacy code more safely, reduce regression risk, and gradually improve the design without rewriting the entire system.
